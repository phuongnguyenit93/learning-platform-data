# Hạt giống ngẫu nhiên, khả năng tái hiện lỗi và dữ liệu bất lợi

Một cấu trúc dữ liệu ngẫu nhiên có thể chạy tốt hàng nghìn lần rồi bất ngờ chậm hoặc trả kết quả sai ở một lần chạy khác. Khi lỗi phụ thuộc vào cách cây treap được tạo, chiều cao các tầng của skip list, pivot quicksort hoặc chuỗi va chạm trong bảng băm, việc chỉ lưu đầu vào thường chưa đủ để tái hiện sự cố. Ta cần kiểm soát và ghi lại nguồn ngẫu nhiên.

**Hạt giống ngẫu nhiên (random seed)** xác định trạng thái khởi đầu của một bộ sinh số giả ngẫu nhiên. Khi dùng cùng seed, cùng thuật toán sinh và cùng chuỗi lời gọi, chương trình có thể tái tạo cùng chuỗi giá trị ngẫu nhiên. Điều này biến một lỗi khó lặp lại thành một trường hợp kiểm thử có thể chạy lại. Tuy nhiên, seed không tự bảo đảm toàn bộ chương trình luôn xác định: phiên bản thư viện, thứ tự gọi RNG, môi trường chạy, song song hóa và những nguồn ngẫu nhiên khác cũng có thể ảnh hưởng kết quả.

Bài này giải thích cách quản lý seed và trạng thái RNG, cách ghi nhận một lỗi trong cấu trúc ngẫu nhiên, cách tạo dữ liệu bất lợi để kiểm thử, và giới hạn của tính tái hiện. Các ví dụ dùng Python với đối tượng random.Random được truyền tường minh vào thuật toán; nhờ đó mỗi cấu trúc có luồng ngẫu nhiên riêng, dễ kiểm soát và dễ phát lại.

Bài thuộc chương **Cấu trúc ngẫu nhiên** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, tập trung vào bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào seed, khả năng tái hiện lỗi và dữ liệu bất lợi khi dùng cấu trúc hoặc thuật toán có yếu tố ngẫu nhiên.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa số ngẫu nhiên thật, số giả ngẫu nhiên, seed và trạng thái RNG.
2. Tạo bộ sinh cục bộ bằng random.Random(seed) thay vì phụ thuộc RNG toàn cục.
3. Tái tạo một chuỗi thao tác ngẫu nhiên bằng seed và thứ tự lời gọi giống nhau.
4. Giải thích vì sao cùng seed chưa chắc tái hiện được toàn bộ lỗi trong mọi môi trường.
5. Ghi lại seed, đầu vào, thao tác, phiên bản và thông tin môi trường khi phát hiện lỗi.
6. Thu nhỏ đầu vào lỗi và biến nó thành regression test.
7. Tạo dữ liệu bất lợi cho treap, skip list, quicksort, quickselect và bảng băm.
8. Phân biệt độ phức tạp worst-case với expected time của thuật toán ngẫu nhiên.
9. Chọn seed cố định cho kiểm thử và seed khó đoán cho tình huống cần chống đối thủ.
10. Phân biệt PRNG dùng trong thuật toán với nguồn ngẫu nhiên mật mã.
11. Thiết kế kiểm thử property-based, differential và fuzz testing có thể tái hiện.
12. Xây dựng quy trình phát lại lỗi mà không phụ thuộc vào may rủi.

## 2. Nguồn ngẫu nhiên và seed

### 2.1. Số ngẫu nhiên thật và số giả ngẫu nhiên

Máy tính thường không tạo ra một chuỗi số ngẫu nhiên độc lập tuyệt đối bằng phép tính thông thường. Một **bộ sinh số giả ngẫu nhiên (PRNG — Pseudorandom Number Generator)** bắt đầu từ trạng thái nội bộ rồi tính ra chuỗi giá trị có vẻ ngẫu nhiên.

Một PRNG có thể được mô hình hóa:

\[
state_{t+1}=F(state_t)
\]

\[
output_t=G(state_t).
\]

Hàm F cập nhật trạng thái; hàm G chuyển trạng thái thành giá trị đầu ra. Khi trạng thái ban đầu giống nhau và các lời gọi giống nhau, chuỗi đầu ra sẽ giống nhau.

Nguồn entropy từ hệ điều hành có thể được dùng để khởi tạo một bộ sinh, nhưng sau khi khởi tạo, PRNG vẫn tiếp tục sinh giá trị bằng thuật toán xác định.

### 2.2. Seed là gì?

Seed là dữ liệu dùng để khởi tạo trạng thái ban đầu của PRNG. Với cùng loại PRNG và cùng quy tắc khởi tạo:

- Cùng seed thường tạo cùng trạng thái ban đầu.
- Cùng trạng thái và cùng chuỗi lời gọi tạo cùng chuỗi đầu ra.
- Seed khác nhau thường tạo chuỗi khác nhau, nhưng không có nghĩa mỗi seed ánh xạ duy nhất tới một chuỗi vô hạn.

Seed không phải là bản thân chuỗi số ngẫu nhiên. Nó là đầu vào khởi tạo bộ sinh.

### 2.3. Ví dụ với Python

~~~python
import random

rng_a = random.Random(20261130)
rng_b = random.Random(20261130)

sequence_a = [rng_a.randrange(100) for _ in range(5)]
sequence_b = [rng_b.randrange(100) for _ in range(5)]

assert sequence_a == sequence_b
~~~

Hai đối tượng RNG độc lập được khởi tạo cùng seed. Vì chúng nhận cùng loại lời gọi theo cùng thứ tự, hai chuỗi kết quả khớp nhau.

### 2.4. Seed mặc định

Nếu không truyền seed, Python thường khởi tạo bộ sinh từ nguồn entropy của hệ điều hành hoặc nguồn thay thế phù hợp. Hai lần chạy riêng biệt vì vậy thường tạo chuỗi khác nhau.

~~~python
import random

rng = random.Random()
print(rng.randrange(1_000_000))
~~~

Cách này hữu ích khi muốn các lần chạy có tính đa dạng. Nó không phù hợp nếu ta cần tái hiện một lỗi mà không lưu lại seed hoặc trạng thái.

### 2.5. Seed không bảo đảm tính ngẫu nhiên tốt

Seed chỉ chọn trạng thái ban đầu. Một PRNG có chất lượng kém vẫn có thể tạo chuỗi có tương quan, chu kỳ ngắn hoặc phân bố không phù hợp dù seed được chọn tốt.

Đối với thuật toán ngẫu nhiên thông thường, hãy dùng PRNG thư viện đáng tin cậy và API đúng mục đích. Không tự thiết kế bộ sinh bằng cách lấy thời gian hệ thống, cộng một hằng số hoặc dùng vài phép modulo nếu chưa hiểu đặc tính thống kê của nó.

## 3. Trạng thái RNG và khả năng phát lại

### 3.1. Seed và trạng thái là hai khái niệm khác nhau

Seed khởi tạo bộ sinh. Trạng thái RNG là toàn bộ thông tin nội bộ cần thiết để tiếp tục sinh từ đúng điểm hiện tại.

~~~python
import random

rng = random.Random(314159)

first = [rng.randrange(10) for _ in range(3)]
saved_state = rng.getstate()

next_values = [rng.randrange(10) for _ in range(4)]

rng.setstate(saved_state)
replayed = [rng.randrange(10) for _ in range(4)]

assert replayed == next_values
~~~

getstate() lấy trạng thái hiện tại; setstate() khôi phục trạng thái đó. Cách này hữu ích khi muốn tái hiện từ giữa một phiên chạy mà không cần chạy lại mọi thao tác trước đó.

Trạng thái thường gắn với cách triển khai và phiên bản của thư viện. Khi lưu lâu dài, hãy lưu cả phiên bản runtime; đừng mặc định một state object có thể chuyển nguyên vẹn giữa mọi phiên bản Python.

### 3.2. Vì sao cùng seed nhưng kết quả có thể khác?

Giả sử hai phiên bản chương trình dùng cùng seed:

~~~python
import random

rng = random.Random(12345)
pivot = rng.randrange(100)
~~~

Nếu một phiên bản mới thêm lời gọi ngẫu nhiên trước khi chọn pivot, giá trị pivot sẽ dịch sang vị trí tiếp theo trong luồng RNG.

Các nguyên nhân phổ biến:

- Thêm hoặc xóa một lời gọi random.
- Thay randrange bằng choice, shuffle hoặc một API khác.
- Thay đổi thứ tự duyệt dữ liệu.
- Chạy nhiều luồng cùng chia sẻ một RNG.
- Thay đổi thuật toán hoặc phiên bản thư viện.
- Một thư viện khác cũng dùng RNG toàn cục.
- Đầu vào được tạo khác, khiến số lần gọi ngẫu nhiên thay đổi.
- Kết quả phụ thuộc hash randomization, thứ tự set hoặc lịch chạy song song.

Do đó, seed tái hiện luồng ngẫu nhiên khi các điều kiện liên quan cũng được giữ nguyên; nó không phải bản ghi đầy đủ của chương trình.

### 3.3. Truyền RNG tường minh

Một hàm tự gọi RNG toàn cục sẽ khó kiểm soát hơn:

~~~python
import random

def random_priority():
    return random.randrange(1 << 30)
~~~

Phiên bản nhận RNG từ bên ngoài dễ kiểm thử hơn:

~~~python
def random_priority(rng):
    return rng.randrange(1 << 30)
~~~

Caller quyết định seed, vòng đời và phạm vi sử dụng của bộ sinh. Một cấu trúc có thể nhận một RNG riêng, không vô tình tiêu thụ số ngẫu nhiên của cấu trúc khác.

### 3.4. Mỗi thành phần dùng RNG riêng

~~~python
import random

seed = 20261130
treap_rng = random.Random(seed)
test_data_rng = random.Random(seed + 1)
skip_list_rng = random.Random(seed + 2)
~~~

Nếu treap thêm một lời gọi ngẫu nhiên, luồng của skip list không đổi. Dùng seed riêng cũng giúp báo cáo rõ thành phần nào tạo ra lỗi.

Không nên chỉ cộng seed một cách tùy tiện trong hệ thống lớn nếu cần đảm bảo các luồng độc lập về thống kê. Với ứng dụng phức tạp, dùng cơ chế tạo stream/substream được thiết kế cho thư viện PRNG đang sử dụng hoặc quản lý seed riêng có quy ước rõ ràng.

## 4. Tái hiện lỗi trong cấu trúc dữ liệu ngẫu nhiên

### 4.1. Lỗi có thể phụ thuộc vào hình dạng cấu trúc

Một treap dùng priority ngẫu nhiên để quyết định hình dạng cây. Cùng một tập khóa có thể tạo ra các cây khác nhau ở các lần chạy.

Một skip list chọn chiều cao tầng của mỗi nút bằng các lần tung ngẫu nhiên. Một lần chạy có thể tạo tầng trên thưa hợp lý; lần khác có thể tạo cấu trúc rất lệch.

Một thuật toán quicksort ngẫu nhiên chọn pivot khác nhau. Với một chuỗi pivot, phân hoạch cân bằng; với chuỗi khác, phân hoạch có thể rất lệch.

Khi lỗi xuất hiện, cần ghi nhận cả dữ liệu và các lựa chọn ngẫu nhiên có liên quan.

### 4.2. Tạo treap với RNG được tiêm vào

Ví dụ dưới đây chỉ minh họa cách sinh priority ổn định theo seed; nó chưa phải cài đặt đầy đủ của treap.

~~~python
class PrioritySource:
    def __init__(self, seed):
        import random
        self.rng = random.Random(seed)

    def next_priority(self):
        return self.rng.getrandbits(64)


source = PrioritySource(seed=424242)
priorities = [source.next_priority() for _ in range(5)]
~~~

Khi cần phát lại, tạo lại PrioritySource với seed đó và gọi next_priority() theo đúng thứ tự.

### 4.3. Ghi lại thao tác, không chỉ dữ liệu cuối

Với cấu trúc dữ liệu có cập nhật, lỗi có thể phụ thuộc vào thứ tự thao tác:

~~~text
insert(8)
insert(3)
erase(8)
insert(12)
find(3)
range_query(0, 10)
~~~

Chỉ ghi tập khóa cuối cùng có thể làm mất nguyên nhân. Hãy lưu chuỗi thao tác, bao gồm cả thao tác xóa, truy vấn và các lần khởi tạo lại cấu trúc.

Một trace tốt nên có:

- Seed và tên RNG.
- Dữ liệu đầu vào ban đầu.
- Chuỗi thao tác theo thứ tự.
- Phiên bản code hoặc commit.
- Phiên bản ngôn ngữ và thư viện.
- Các tham số cấu hình ảnh hưởng tới ngẫu nhiên.
- Kết quả mong đợi và kết quả thực tế.
- State RNG tại checkpoint nếu cần phát lại từ giữa.

### 4.4. Ví dụ ghi seed cùng trace

~~~python
import random

def make_operations(seed, count, limit):
    rng = random.Random(seed)
    operations = []

    for _ in range(count):
        kind = rng.choice(("insert", "erase", "find"))
        key = rng.randrange(limit)
        operations.append((kind, key))

    return operations


seed = 918273
operations = make_operations(seed, count=20, limit=50)

print("seed:", seed)
print("operations:", operations)
~~~

Nếu test thất bại, lưu cả seed và danh sách operations. Khi phát lại, có thể chạy trực tiếp trace đã lưu thay vì phụ thuộc việc bộ sinh có tiếp tục tạo cùng dãy hay không.

## 5. Quy trình xử lý một lỗi ngẫu nhiên

### 5.1. Bước 1: Đóng băng sự cố

Ngay khi phát hiện lỗi:

1. Lưu seed.
2. Lưu đầu vào.
3. Lưu chuỗi thao tác.
4. Lưu thông tin phiên bản và cấu hình.
5. Lưu thông báo lỗi, stack trace hoặc sai khác kết quả.

Đừng chỉ ghi “lỗi xảy ra với seed 123”. Một seed không nói được cấu trúc đã nhận những thao tác nào nếu chương trình còn nhiều RNG hoặc thứ tự gọi thay đổi.

### 5.2. Bước 2: Phát lại chính xác

Tạo một test nhỏ chỉ chạy trace gây lỗi. Nếu test không tái hiện, kiểm tra:

- Có dùng cùng seed ở đúng thời điểm khởi tạo không?
- Có thành phần nào gọi RNG toàn cục không?
- Có thêm lời gọi ngẫu nhiên trong quá trình setup không?
- Có khác thứ tự thao tác hoặc thứ tự duyệt không?
- Có khác hash seed, phiên bản thư viện hoặc lịch chạy song song không?

### 5.3. Bước 3: Thu nhỏ đầu vào

Một trace có hàng triệu thao tác thường khó hiểu. Hãy thử bỏ một phần thao tác, rồi kiểm tra lỗi còn xảy ra không. Lặp lại để tìm trace ngắn nhất hoặc đủ nhỏ để giải thích.

Có thể thu nhỏ:

- Số phần tử.
- Số khóa phân biệt.
- Số thao tác.
- Miền giá trị.
- Độ dài chuỗi.
- Số cạnh hoặc số đỉnh.
- Số truy vấn.

Khi thu nhỏ, phải giữ nguyên seed hoặc lưu các quyết định ngẫu nhiên đã phát sinh. Nếu thay đổi đầu vào khiến số lần gọi RNG thay đổi, hình dạng cấu trúc cũng có thể thay đổi và lỗi biến mất.

### 5.4. Bước 4: Chuyển thành regression test

Sau khi tìm được trường hợp nhỏ:

- Ghi trace tối thiểu thành fixture.
- Giữ seed nếu lỗi phụ thuộc vào luồng RNG.
- Thêm assertion cho bất biến bị vi phạm.
- Chạy test trong mọi lần thay đổi code.
- Giữ test độc lập với những test ngẫu nhiên khác.

Một regression test tốt không chỉ xác nhận lỗi đã biến mất; nó còn nói rõ bất biến nào cần được bảo vệ.

## 6. Dữ liệu bất lợi là gì?

**Dữ liệu bất lợi (adversarial input)** là dữ liệu được chọn có chủ đích để làm lộ điểm yếu của cấu trúc hoặc thuật toán: thời gian chạy xấu, bộ nhớ tăng nhanh, nhiều va chạm, cây mất cân bằng hoặc sai sót ở biên.

Dữ liệu bất lợi không nhất thiết là dữ liệu độc hại. Trong kiểm thử, ta chủ động tạo những trường hợp cực đoan để đánh giá giới hạn của thiết kế.

### 6.1. Các nhóm dữ liệu nên thử

- Dữ liệu đã sắp xếp tăng dần.
- Dữ liệu sắp xếp giảm dần.
- Tất cả phần tử bằng nhau.
- Rất nhiều phần tử trùng lặp.
- Giá trị cực nhỏ và cực lớn.
- Khóa âm, khóa 0 và khóa sát biên miền.
- Đầu vào rỗng và chỉ có một phần tử.
- Kích thước ngay dưới, đúng và ngay trên lũy thừa của hai.
- Chuỗi có ký tự lặp dài.
- Đồ thị dạng đường thẳng, hình sao hoặc clique.
- Nhiều khóa có cùng hash trong bảng băm tự cài đặt.
- Chuỗi thao tác xen kẽ insert/erase/query làm cấu trúc liên tục thay đổi.

Không có một bộ dữ liệu bất lợi chung cho mọi cấu trúc. Cần chọn theo bất biến và cơ chế ngẫu nhiên mà cấu trúc dùng.

## 7. Dữ liệu bất lợi cho các cấu trúc ngẫu nhiên

### 7.1. Treap

Treap kết hợp thứ tự tìm kiếm theo khóa với thứ tự heap theo priority. Nếu priority được sinh độc lập và phân bố phù hợp, chiều cao kỳ vọng của treap với một tập khóa cố định là O(log n).

Các trường hợp nên kiểm thử:

- Khóa tăng dần.
- Khóa giảm dần.
- Khóa chèn theo thứ tự ngẫu nhiên.
- Nhiều khóa trùng lặp nếu API cho phép.
- Priority trùng nhau nếu miền priority hữu hạn.
- Seed tạo ra cây có chiều cao lớn bất thường.

Khóa tăng dần không tự động làm treap ngẫu nhiên mất cân bằng nếu priority độc lập với khóa. Tuy vậy, nó vẫn là trường hợp tốt để phát hiện lỗi so sánh, xử lý biên và giả định sai về thứ tự chèn.

Nếu priority có thể bị dự đoán và đối thủ được quyền chọn khóa sau khi biết priority, giả định độc lập giữa dữ liệu và ngẫu nhiên có thể không còn đúng. Với hệ thống có đối thủ chủ động, cần xem xét khả năng dự đoán, thay đổi seed và giới hạn tài nguyên.

### 7.2. Skip list

Skip list dùng chiều cao ngẫu nhiên của nút để tạo các tầng tìm kiếm. Chiều cao thường được sinh theo phân bố hình học với xác suất p để đi lên tầng tiếp theo.

Nên thử:

- Chỉ một phần tử.
- Tăng dần và giảm dần.
- Nhiều khóa trùng nhau theo chính sách của API.
- Seed tạo ra nhiều nút có chiều cao thấp.
- Một số nút có chiều cao lớn bất thường.
- Xóa liên tiếp nút ở tầng cao.
- Chèn và xóa xen kẽ tại cùng khóa.

Độ phức tạp tìm kiếm là O(log n) kỳ vọng dưới giả định chiều cao được lấy ngẫu nhiên đúng cách; worst-case vẫn có thể là O(n).

### 7.3. Quicksort và quickselect ngẫu nhiên

Randomized quicksort chọn pivot ngẫu nhiên. Với đầu vào cố định và pivot được chọn độc lập, thời gian kỳ vọng là O(n log n). Worst-case vẫn là O(n²) nếu phân hoạch liên tục lệch cực độ.

Nên thử:

- Mảng tăng dần.
- Mảng giảm dần.
- Tất cả phần tử bằng nhau.
- Nhiều phần tử trùng.
- Mảng gần như đã sắp xếp.
- Mảng có một phần tử cực lớn hoặc cực nhỏ.
- Seed khiến chuỗi pivot tạo phân hoạch xấu.

Quicksort dùng partition ba chiều hoặc xử lý riêng vùng bằng pivot thường phù hợp hơn khi có nhiều giá trị trùng. Với quickselect, hãy kiểm thử cả trường hợp tìm phần tử nhỏ nhất, lớn nhất và median; thời gian kỳ vọng là O(n), nhưng worst-case vẫn có thể là O(n²).

### 7.4. Bảng băm

Bảng băm có thể suy giảm khi nhiều khóa rơi vào cùng bucket hoặc cùng cụm probe. Những trường hợp nên thử:

- Khóa có hash giống nhau.
- Khóa tuần tự.
- Khóa có mẫu bit giống nhau.
- Tải bảng gần ngưỡng resize.
- Chèn rồi xóa nhiều lần.
- Các đối tượng khóa khác nhau nhưng được `__eq__` xem là bằng nhau; kiểm tra hợp đồng giữa equality và hash.
- Hash function tự cài đặt có phân bố kém.

Randomized hashing hoặc keyed hashing có thể làm đối thủ khó tạo va chạm có chủ đích, nhưng không thay thế kiểm tra chất lượng hash, resize và giới hạn tài nguyên.

### 7.5. Bảng tổng hợp

| Cấu trúc | Yếu tố ngẫu nhiên | Dữ liệu/trace nên thử | Chỉ số cần quan sát |
| --- | --- | --- | --- |
| Treap | Priority | Khóa tăng/giảm, seed khác nhau, priority trùng | Chiều cao, số phép so sánh |
| Skip list | Chiều cao tầng | Thứ tự chèn, xóa nút tầng cao, seed | Số tầng, số bước tìm |
| Randomized quicksort | Pivot | Đã sắp xếp, đảo ngược, nhiều phần tử bằng nhau | Số phép so sánh, độ sâu đệ quy |
| Quickselect | Pivot | k ở hai đầu, k ở giữa, nhiều phần tử trùng | Số lần partition |
| Hash table | Hash seed hoặc salt | Va chạm, cụm probe, tải cao | Số probe, chiều dài bucket |

## 8. Expected time không phải worst-case guarantee

### 8.1. Ba loại cận cần phân biệt

- **Worst-case:** thời gian lớn nhất trên mọi đầu vào và mọi lựa chọn ngẫu nhiên có thể xảy ra.
- **Expected time:** trung bình theo phân bố ngẫu nhiên của thuật toán, với đầu vào được giữ cố định trong mô hình phân tích.
- **Amortized time:** trung bình trên một chuỗi thao tác theo phân tích chi phí, không nhất thiết dùng xác suất.

Ví dụ randomized quicksort có expected time O(n log n), nhưng vẫn có worst-case O(n²). Treap với priority ngẫu nhiên có chiều cao kỳ vọng O(log n), nhưng vẫn tồn tại hình dạng cây cao O(n).

### 8.2. Đầu vào cố định và đối thủ thích nghi

Nhiều chứng minh expected time giả định đầu vào được cố định trước khi thuật toán rút thăm ngẫu nhiên. Nếu đối thủ quan sát được lựa chọn ngẫu nhiên rồi mới chọn đầu vào tiếp theo, giả định này có thể bị phá vỡ.

Ví dụ, nếu priority treap bị lộ trước khi đối thủ chọn khóa, họ có thể tìm cách chọn khóa tương quan với priority để tạo cấu trúc xấu. Nếu seed bí mật và priority độc lập với khóa, việc tạo đầu vào bất lợi khó hơn, nhưng vẫn cần giới hạn tài nguyên và kiểm thử.

### 8.3. Seed cố định có thể làm lộ một cấu hình xấu

Seed cố định rất hữu ích cho kiểm thử và tái hiện. Nhưng nếu triển khai production dùng một seed cố định đã biết, cùng một chuỗi lựa chọn sẽ lặp lại qua mọi lần chạy.

Điều này có thể tạo một mục tiêu ổn định cho đối thủ biết thuật toán. Đối với cấu trúc trong môi trường không tin cậy, cân nhắc nguồn seed khó đoán và thuật toán hash có bảo vệ phù hợp; không dựa vào việc seed bí mật như biện pháp bảo mật duy nhất.

## 9. Quản lý seed trong kiểm thử

### 9.1. Seed cố định cho test hồi quy

~~~python
import random

def build_test_data(seed, size):
    rng = random.Random(seed)
    return [rng.randrange(-1000, 1001) for _ in range(size)]


def test_repeatable_input():
    first = build_test_data(2026, 100)
    second = build_test_data(2026, 100)

    assert first == second
~~~

Test cố định giúp kết quả ổn định giữa các lần chạy trong cùng môi trường tương thích. Khi thư viện hoặc thuật toán thay đổi, nếu chuỗi cụ thể không còn giống, test có thể cần cập nhật; điều quan trọng là kiểm tra thuộc tính và kết quả đúng.

### 9.2. Nhiều seed cố định để tăng độ bao phủ

~~~python
import random

SEEDS = [7, 19, 101, 2026, 918273]

def test_many_seeds():
    for seed in SEEDS:
        rng = random.Random(seed)
        values = [rng.randrange(1000) for _ in range(200)]

        assert all(0 <= value < 1000 for value in values)
~~~

Trong test cấu trúc dữ liệu, thay assertion minh họa bằng các bất biến thực tế: thứ tự duyệt, kết quả truy vấn, số phần tử, tính chất heap hoặc thứ tự inorder.

### 9.3. Fuzz test có thể tái hiện

~~~python
import random

def run_random_trace(seed, operation_count):
    rng = random.Random(seed)
    operations = []

    for _ in range(operation_count):
        operation = rng.choice(("insert", "erase", "query"))
        key = rng.randrange(-20, 21)
        operations.append((operation, key))

    return operations


seed = 13579
trace = run_random_trace(seed, 500)

# Nếu test thất bại, lưu seed và trace này thành regression fixture.
~~~

Fuzz test nên kết hợp:

- Generator có seed.
- Oracle đơn giản, dễ tin cậy.
- Kiểm tra bất biến sau từng thao tác hoặc theo checkpoint.
- Giới hạn kích thước để lỗi có thể thu nhỏ.
- Lưu trace khi thất bại.

### 9.4. Differential testing

So sánh cấu trúc tối ưu với một mô hình tham chiếu đơn giản. Ví dụ treap có thể được so sánh với Python list đã sắp xếp hoặc multiset giả lập bằng list; hash table tự cài đặt có thể so với dict.

~~~python
def check_sorted_structure(structure, reference):
    actual = list(structure.inorder())
    expected = sorted(reference)

    assert actual == expected
~~~

Sau mỗi thao tác ngẫu nhiên, cập nhật cả cấu trúc và mô hình tham chiếu, rồi so sánh kết quả. Nếu có sai khác, seed và trace cho phép tái hiện.

## 10. Ghi nhận môi trường và các nguồn không xác định khác

### 10.1. Những thông tin nên lưu

Một báo cáo lỗi nên có tối thiểu:

| Trường | Ví dụ |
| --- | --- |
| Seed | 20261130 |
| RNG | Python random.Random |
| Phiên bản ngôn ngữ | Python 3.x.y |
| Phiên bản thư viện | Tên và phiên bản package liên quan |
| Commit | Mã commit hoặc phiên bản build |
| Input | File hoặc dữ liệu tối thiểu |
| Operation trace | Danh sách thao tác theo thứ tự |
| Hash seed | Giá trị PYTHONHASHSEED nếu có liên quan |
| Parallelism | Số worker/thread và cách chia việc |
| Kết quả | Expected và actual |
| Checkpoint | RNG state nếu phát lại từ giữa |

Không cần ghi thông tin không liên quan vào mọi log. Hãy ghi đủ để một người khác có thể dựng lại cùng điều kiện chạy.

### 10.2. Hash randomization trong Python

Python có thể dùng hash randomization cho một số kiểu dữ liệu như chuỗi và bytes. Seed hash của tiến trình có thể ảnh hưởng kết quả hash và thứ tự duyệt một số cấu trúc dựa trên hash.

PYTHONHASHSEED được thiết lập trước khi khởi chạy tiến trình. Nó không phải seed của random.Random và không được thay đổi bằng cách gán biến trong chương trình sau khi interpreter đã khởi động.

Nếu lỗi phụ thuộc thứ tự duyệt set hoặc hash của khóa chuỗi, hãy ghi nhận hash seed và chạy lại với cùng cấu hình. Tuy nhiên, đừng dựa vào thứ tự set như một hợp đồng ổn định của chương trình.

### 10.3. Song song hóa

Khi nhiều luồng cùng dùng một RNG, thứ tự các luồng lấy số có thể phụ thuộc lịch chạy. Dù seed giống nhau, một luồng có thể lấy số trước trong lần chạy này nhưng lấy sau ở lần khác.

Cách giảm phụ thuộc:

- Dùng RNG riêng cho từng worker.
- Gán seed/substream theo ID worker ổn định.
- Ghi lại phân công công việc và trace.
- Tránh để kết quả đúng/sai phụ thuộc thứ tự hoàn thành tác vụ.
- Khi cần tái hiện tuyệt đối, lưu các lựa chọn ngẫu nhiên hoặc trace đã phát sinh.

## 11. Seed cho kiểm thử và seed cho bảo mật

### 11.1. PRNG thông thường

random.Random trong Python phù hợp cho mô phỏng, thuật toán ngẫu nhiên và test có thể tái hiện. Nó không được thiết kế để bảo vệ bí mật trước người quan sát chủ động.

Không dùng nó để tạo:

- Mật khẩu tạm thời.
- Token đăng nhập.
- Khóa mã hóa.
- Nonce cần tính không thể đoán.
- Seed bảo mật cho giao thức.

### 11.2. Nguồn ngẫu nhiên mật mã

Khi cần giá trị khó đoán, dùng secrets hoặc nguồn CSPRNG của hệ điều hành.

~~~python
import secrets

token = secrets.token_urlsafe(32)
random_value = secrets.randbits(128)
~~~

Nếu một cấu trúc cần các lựa chọn ngẫu nhiên không thể đoán trong môi trường có đối thủ, hãy dùng trực tiếp nguồn CSPRNG phù hợp, chẳng hạn `random.SystemRandom()` hoặc API `secrets` tương ứng. Không nên lấy một seed bí mật rồi dùng `random.Random(seed)` với kỳ vọng bộ sinh trở thành an toàn mật mã; random.Random là PRNG xác định và không được thiết kế cho mục đích đó.

Cần phân biệt mục tiêu:

- Test tái hiện: seed cố định, lưu trong fixture.
- Production chống dự đoán: dùng CSPRNG cho các lựa chọn cần khó đoán; nếu chỉ dùng seed để khởi tạo thuật toán, đánh giá riêng khả năng dự đoán của PRNG được chọn.
- Điều tra lỗi production: lưu trace/đầu vào và thông tin có thể ghi an toàn; tránh ghi bí mật nhạy cảm vào log.

Một seed khó đoán không thay thế việc thiết kế cấu trúc an toàn, giới hạn kích thước đầu vào, giới hạn thời gian và xử lý va chạm.

### 11.3. Không biến seed thành dữ liệu bí mật trong log

Nếu seed được dùng để bảo vệ trước đối thủ, ghi seed vào log có thể làm mất lợi ích khó đoán. Cần cân nhắc:

- Môi trường test có thể lưu seed rõ.
- Production có thể lưu ID sự kiện, trace đã lọc hoặc trạng thái được bảo vệ.
- Nếu cần phát lại nội bộ, lưu seed trong kho log có kiểm soát truy cập.
- Không đưa seed nhạy cảm vào thông báo lỗi công khai.

## 12. Một mẫu báo cáo lỗi có thể phát lại

Mẫu dưới đây đủ ngắn để đính kèm issue hoặc regression test:

~~~text
Tên lỗi:
Cấu trúc/thuật toán:
Seed:
RNG và phiên bản:
Phiên bản ngôn ngữ:
Commit:
Hash seed (nếu liên quan):
Cấu hình song song:
Đầu vào tối thiểu:
Chuỗi thao tác:
Kết quả mong đợi:
Kết quả thực tế:
Bất biến bị vi phạm:
Lệnh hoặc test để phát lại:
~~~

Ví dụ minh họa:

~~~text
Tên lỗi: Treap inorder bị thiếu khóa sau chuỗi erase/insert
Cấu trúc: Randomized treap
Seed: 424242
RNG: random.Random
Đầu vào: keys = [8, 3, 12, 5]
Chuỗi thao tác:
  insert(8), insert(3), insert(12), erase(8), insert(5)
Kết quả mong đợi: [3, 5, 12]
Kết quả thực tế: [3, 12]
Bất biến: inorder phải chứa đúng multiset khóa hiện hành
~~~

Ví dụ này minh họa định dạng báo cáo, không khẳng định một seed cụ thể gây lỗi trong một cài đặt treap nào.

## 13. Những lỗi thường gặp

**Lỗi 1 — Chỉ ghi seed mà không ghi đầu vào.** Cùng seed nhưng dữ liệu khác có thể làm thuật toán gọi RNG khác số lần hoặc theo thứ tự khác.

**Lỗi 2 — Ghi đầu vào nhưng không ghi chuỗi thao tác.** Với cấu trúc mutable, thứ tự insert, erase và query có thể quyết định hình dạng và trạng thái lỗi.

**Lỗi 3 — Dùng RNG toàn cục trong nhiều thành phần.** Một thành phần thêm lời gọi random có thể làm thay đổi chuỗi ngẫu nhiên của thành phần khác.

**Lỗi 4 — Cho rằng seed bảo đảm kết quả giống nhau qua mọi phiên bản.** API, thuật toán nội bộ hoặc thứ tự lời gọi có thể thay đổi; cần ghi phiên bản runtime và thư viện.

**Lỗi 5 — Dùng một seed duy nhất để kiểm thử.** Một luồng không đại diện cho mọi hình dạng cấu trúc; cần nhiều seed và dữ liệu biên.

**Lỗi 6 — Thu nhỏ đầu vào nhưng không giữ luồng ngẫu nhiên.** Bớt thao tác có thể làm RNG lệch vị trí và thay đổi lỗi; lưu trace hoặc checkpoint state.

**Lỗi 7 — Chỉ kiểm tra thời gian chạy trung bình.** Expected time tốt không loại bỏ trường hợp worst-case; hãy đo phân vị cao, chiều cao cây, số phép so sánh và số probe.

**Lỗi 8 — Nghĩ dữ liệu đã sắp xếp luôn làm hỏng cấu trúc ngẫu nhiên.** Với pivot hoặc priority độc lập, dữ liệu cố định đã sắp xếp không tự động tạo worst-case; cần xét cơ chế ngẫu nhiên và khả năng đối thủ thích nghi.

**Lỗi 9 — Dùng random.Random cho bí mật.** PRNG này phục vụ mô phỏng và test, không phải nguồn mật mã.

**Lỗi 10 — Nhầm PYTHONHASHSEED với seed của random module.** Hai cơ chế độc lập và được cấu hình theo cách khác nhau.

**Lỗi 11 — Dùng chung RNG giữa các thread rồi kỳ vọng trace luôn giống nhau.** Lịch chạy có thể thay đổi thứ tự tiêu thụ số.

**Lỗi 12 — Không lưu phiên bản và commit.** Một lỗi có thể biến mất hoặc thay đổi sau khi thuật toán, dependency hay runtime được nâng cấp.

**Lỗi 13 — Không kiểm tra bất biến sau từng thao tác.** Chỉ kiểm tra kết quả cuối khiến trace dài và khó xác định thao tác đầu tiên làm hỏng cấu trúc.

**Lỗi 14 — Coi seed bí mật là lớp bảo vệ duy nhất.** Hệ thống vẫn cần hash phù hợp, giới hạn tài nguyên, kiểm tra đầu vào và khả năng phục hồi.

## 14. Bài tập vận dụng có đáp án

### Bài 1 — Hai RNG cùng seed

Hai đối tượng random.Random(42) nhận cùng năm lời gọi randrange(100). Điều gì được kỳ vọng trong cùng môi trường tương thích?

**Đáp án:** Hai chuỗi đầu ra giống nhau vì trạng thái ban đầu và thứ tự lời gọi giống nhau.

### Bài 2 — Thêm một lời gọi

Một chương trình thêm một lần gọi RNG trước khi tạo priority treap. Vì sao hình dạng cây có thể thay đổi dù seed không đổi?

**Đáp án:** Lời gọi mới tiêu thụ một giá trị trong luồng, làm các lần gọi sau nhận giá trị ở vị trí khác.

### Bài 3 — Seed và state

Seed khác gì trạng thái trả về bởi getstate()?

**Đáp án:** Seed dùng khởi tạo RNG; state mô tả trạng thái hiện tại để tiếp tục hoặc phát lại từ một checkpoint.

### Bài 4 — Test hồi quy

Một lỗi chỉ xuất hiện với seed 918273. Nên lưu những gì ngoài seed?

**Đáp án:** Đầu vào, chuỗi thao tác, RNG, phiên bản runtime/dependency, commit và kết quả mong đợi/thực tế.

### Bài 5 — Treap

Nếu priority độc lập với khóa, chèn khóa tăng dần có tự động làm treap lệch như BST thường không?

**Đáp án:** Không. Hình dạng còn phụ thuộc priority ngẫu nhiên; khóa tăng dần vẫn nên được thử để kiểm tra logic và giả định.

### Bài 6 — Skip list

Skip list có worst-case O(log n) cho tìm kiếm không?

**Đáp án:** Không. O(log n) là kỳ vọng theo phân bố chiều cao; worst-case vẫn có thể O(n).

### Bài 7 — Quicksort

Randomized quicksort có worst-case O(n log n) không?

**Đáp án:** Không. Expected time O(n log n), worst-case O(n²).

### Bài 8 — Hash table

Tại sao cần tạo khóa va chạm khi kiểm thử bảng băm tự cài đặt?

**Đáp án:** Để kiểm tra xử lý bucket/probing, hiệu năng suy giảm, resize và tính đúng khi nhiều khóa chia sẻ hash.

### Bài 9 — RNG riêng

Vì sao nên truyền RNG vào constructor của treap?

**Đáp án:** Để kiểm soát seed, cô lập luồng ngẫu nhiên và tái hiện lỗi mà không phụ thuộc RNG toàn cục.

### Bài 10 — Fuzz testing

Fuzz test tạo 1.000 thao tác rồi thất bại. Thông tin nào giúp phát lại?

**Đáp án:** Seed cùng trace thao tác; nếu có nguồn không xác định khác thì ghi thêm state/checkpoint và môi trường.

### Bài 11 — Thu nhỏ lỗi

Vì sao bỏ bớt thao tác có thể làm lỗi biến mất dù seed giữ nguyên?

**Đáp án:** Số lần gọi RNG hoặc trạng thái cấu trúc thay đổi, nên luồng priority/pivot/level không còn giống.

### Bài 12 — Security

Có nên dùng random.Random để tạo token reset mật khẩu không?

**Đáp án:** Không. Dùng secrets hoặc nguồn CSPRNG của hệ điều hành.

### Bài 13 — Hash seed

PYTHONHASHSEED có phải seed của random.Random không?

**Đáp án:** Không. Nó điều khiển hash randomization ở cấp tiến trình cho những kiểu dữ liệu liên quan.

### Bài 14 — Đối thủ thích nghi

Vì sao chứng minh expected time trên đầu vào cố định có thể không áp dụng trực tiếp khi đối thủ quan sát được các lựa chọn ngẫu nhiên?

**Đáp án:** Đối thủ có thể chọn đầu vào tiếp theo dựa trên thông tin ngẫu nhiên đã lộ, làm mất giả định độc lập giữa input và random choices.

## 15. Quy trình kiểm thử và tái hiện lỗi

Khi kiểm thử một cấu trúc dữ liệu ngẫu nhiên, hãy thực hiện theo trình tự:

1. **Chọn RNG:** dùng bộ sinh phù hợp và tạo đối tượng RNG riêng cho từng thành phần.
2. **Chọn seed:** dùng seed cố định cho test hồi quy; dùng nhiều seed cho fuzz/property tests.
3. **Tạo trace:** lưu dữ liệu đầu vào và toàn bộ thao tác theo thứ tự.
4. **Kiểm tra bất biến:** xác nhận cấu trúc sau mỗi thao tác hoặc checkpoint.
5. **So với oracle:** dùng cấu trúc đơn giản làm mô hình tham chiếu.
6. **Theo dõi hiệu năng:** ghi chiều cao cây, số phép so sánh, số probe, số lần partition hoặc số tầng.
7. **Lưu môi trường:** phiên bản runtime, dependency, commit, hash seed và cấu hình song song khi có liên quan.
8. **Phát lại:** chạy lại bằng seed và trace đã lưu; nếu cần, khôi phục RNG state tại checkpoint.
9. **Thu nhỏ:** loại bỏ thao tác và dữ liệu không cần thiết nhưng giữ nguyên điều kiện làm lỗi xuất hiện.
10. **Regression:** thêm test tối thiểu vào bộ kiểm thử cố định.
11. **Mở rộng seed:** chạy thêm các seed cố định và dữ liệu biên để tìm lỗi tương tự.
12. **Đánh giá đối thủ:** nếu input không đáng tin cậy, kiểm tra khả năng dự đoán seed, tạo va chạm và khai thác worst-case.

Một bộ kiểm thử tốt kết hợp test xác định với test ngẫu nhiên có thể tái hiện. Test xác định bảo vệ lỗi đã biết; fuzz test tìm trường hợp mới; trace và seed biến phát hiện mới thành regression test.

## 16. Tổng kết

**Seed** khởi tạo trạng thái của PRNG; **RNG state** cho phép tiếp tục hoặc phát lại từ một thời điểm cụ thể. Cùng seed chỉ tái tạo cùng chuỗi lựa chọn khi thuật toán sinh, thứ tự lời gọi và các điều kiện liên quan được giữ tương thích. Vì vậy, một báo cáo lỗi tốt phải lưu cả đầu vào, trace thao tác, phiên bản và cấu hình môi trường.

Với treap, skip list, randomized quicksort, quickselect và bảng băm, dữ liệu bất lợi cần bám theo cơ chế của từng cấu trúc. Hãy thử dữ liệu tăng/giảm, trùng lặp, va chạm, kích thước biên và nhiều seed; đồng thời theo dõi bất biến và chỉ số hiệu năng thay vì chỉ đo thời gian trung bình.

Dùng seed cố định để tái hiện lỗi và xây regression test. Dùng RNG riêng để cô lập thành phần. Khi cần chống dự đoán, dùng nguồn ngẫu nhiên mật mã phù hợp và thiết kế phòng vệ nhiều lớp. **Khả năng tái hiện giúp sửa lỗi; kiểm thử dữ liệu bất lợi giúp hiểu giới hạn; cả hai cần đi cùng phân tích expected và worst-case.**
