# Bitset, bitmap nén và phân bố khóa

Khi khóa là số nguyên, một tập hợp có thể được biểu diễn bằng một dãy bit: bit thứ x bật nếu khóa x đang có mặt và tắt nếu khóa đó vắng mặt. Cách biểu diễn này gọi là **bitset** hoặc **bitmap**. Nó lưu trạng thái rất gọn, hỗ trợ kiểm tra và cập nhật một khóa nhanh, đồng thời cho phép thực hiện hợp, giao và hiệu của hai tập bằng các phép toán bit.

Một bitmap dày cần một bit cho mọi giá trị trong miền khóa, kể cả những giá trị chưa xuất hiện. Nếu miền rất rộng nhưng chỉ có ít khóa, bitmap dày có thể tốn bộ nhớ hơn danh sách khóa. **Bitmap nén** giải quyết vấn đề bằng cách thay đổi cách lưu theo mật độ và hình dạng phân bố của khóa: vùng thưa có thể lưu danh sách số nguyên, vùng dày dùng mảng bit, còn các đoạn liên tiếp có thể được lưu bằng các khoảng chạy (runs).

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp. Bitset là cách tổ chức mảng ở mức bit; bitmap nén mở rộng ý tưởng đó để thích nghi với miền khóa lớn và phân bố không đồng đều.

## 1. Bitset biểu diễn tập khóa như thế nào?

Giả sử khóa hợp lệ là số nguyên trong đoạn từ 0 đến U - 1. Ta cấp phát U bit:

- Bit thứ x bằng 1: khóa x có trong tập.
- Bit thứ x bằng 0: khóa x không có trong tập.

Ví dụ, tập khóa {1, 4, 6} trong miền từ 0 đến 7 có biểu diễn:

~~~text
Khóa:  7 6 5 4 3 2 1 0
Bit:   0 1 0 1 0 0 1 0
~~~

Bitset không cần lưu lại giá trị khóa trong từng ô vì vị trí bit đã thể hiện khóa. Không có va chạm giữa hai khóa khác nhau trong miền: mỗi khóa có đúng một vị trí bit.

### 1.1. Miền khóa không bắt đầu từ 0

Nếu khóa nằm trong đoạn nguyên đóng [L, H], số bit cần thiết là:

~~~text
U = H - L + 1
index(x) = x - L
~~~

Ví dụ, miền khóa từ -10 đến 10 có 21 bit. Khóa -10 ánh xạ tới bit 0, khóa 0 tới bit 10 và khóa 10 tới bit 20. Trước khi truy cập phải kiểm tra L <= x <= H, đồng thời tính U và chỉ số bằng kiểu số đủ rộng để tránh tràn số.

## 2. Lưu bitset bằng các từ máy

Máy tính không nhất thiết truy cập từng bit riêng lẻ. Một cách cài đặt phổ biến gom 64 bit vào một số nguyên 64 bit. Với chỉ số bit i:

~~~text
word_index = i // 64
bit_offset = i % 64
mask = 1 << bit_offset
~~~

Mảng words có ceil(U / 64) phần tử. Bitset dùng các phép toán trên từ máy để bật, tắt và kiểm tra một bit.

### 2.1. Các thao tác cơ bản

~~~text
contains(x):
    require L <= x <= H
    i = x - L
    word = i // 64
    offset = i % 64
    return (words[word] AND (1 << offset)) != 0

add(x):
    require L <= x <= H
    i = x - L
    word = i // 64
    offset = i % 64
    words[word] = words[word] OR (1 << offset)

remove(x):
    require L <= x <= H
    i = x - L
    word = i // 64
    offset = i % 64
    words[word] = words[word] AND NOT (1 << offset)
~~~

Phép OR bật bit mà không ảnh hưởng các bit khác. Phép AND với NOT của mask tắt đúng bit được chọn. Phép AND với mask kiểm tra bit có đang bật hay không.

### 2.2. Ví dụ trên một từ 8 bit

Để dễ quan sát, giả sử một từ chỉ có 8 bit và ban đầu bằng:

~~~text
00000000
~~~

Thêm khóa 1 và 4:

~~~text
00000010
OR 00010000
-----------
  00010010
~~~

Kiểm tra khóa 4 bằng phép AND với 00010000 cho kết quả khác 0, nên khóa có mặt. Xóa khóa 1 bằng AND với 11111101 cho kết quả 00010000; bit của khóa 4 vẫn được giữ.

### 2.3. Bất biến cuối từ

Nếu U không chia hết cho 64, từ cuối chỉ sử dụng một phần số bit. Những bit ngoài miền phải luôn được xem là không hợp lệ và không được tính vào số phần tử. Khi dùng phép NOT hoặc phép toán trên toàn từ, cần che các bit dư ở cuối để chúng không bị hiểu nhầm là khóa hợp lệ.

## 3. Phép toán tập hợp bằng phép toán bit

Giả sử hai bitset A và B dùng cùng miền khóa, cùng độ dài và cùng ánh xạ chỉ số. Ta có thể thực hiện các phép toán tập hợp theo từng từ máy:

| Phép toán | Biểu thức bit | Ý nghĩa |
|---|---|---|
| Hợp | A OR B | Có trong A hoặc B |
| Giao | A AND B | Có trong cả A và B |
| Hiệu A trừ B | A AND NOT B | Có trong A nhưng không có trong B |
| Hiệu đối xứng | A XOR B | Có đúng một trong hai tập |

Ví dụ:

~~~text
A = 00101100
B = 00011010

A OR B  = 00111110
A AND B = 00001000
A AND NOT B = 00100100
A XOR B = 00110110
~~~

Các phép toán này đặc biệt hữu ích khi cần lọc hoặc kết hợp nhiều nhóm mã số nguyên, chẳng hạn quyền truy cập, trạng thái thiết bị, ngày hoạt động hoặc tập ID đã xử lý.

### 3.1. Đếm số phần tử

Số bit đang bật là số phần tử trong tập. Nhiều CPU hỗ trợ lệnh population count (popcount) để đếm số bit 1 trong một từ máy:

~~~text
cardinality(bitset):
    total = 0
    for word in words:
        total = total + popcount(word)
    return total
~~~

Nếu có W từ máy, việc đếm cần O(W) thời gian. Khi thêm hoặc xóa, có thể duy trì một biến cardinality để trả lời số phần tử trong O(1); chỉ tăng biến khi bit chuyển từ 0 sang 1 và chỉ giảm khi bit chuyển từ 1 sang 0.

### 3.2. Duyệt các khóa đang có

Có thể quét từng từ và lặp qua các bit 1 bằng thao tác tìm bit 1 thấp nhất, sau đó xóa bit đó khỏi bản sao từ đang xét:

~~~text
for each word_index, word in words:
    while word != 0:
        offset = index_of_lowest_set_bit(word)
        key = L + word_index * 64 + offset
        emit(key)
        word = word AND (word - 1)
~~~

Phép word AND (word - 1) xóa bit 1 thấp nhất. Cách duyệt này tốn khoảng O(W + n) với n bit đang bật, tùy chi phí tìm bit và cách bỏ qua các từ bằng 0. Nếu quét từng chỉ số trong toàn miền, chi phí là O(U), kể cả khi tập rất thưa.

## 4. Chi phí bộ nhớ của bitmap dày

Bitmap dày cần U bit, tương đương:

~~~text
memory_bytes = ceil(U / 8)
~~~

Ví dụ, miền có 1.000.000 khóa cần:

~~~text
1,000,000 / 8 = 125,000 bytes
~~~

Tức khoảng 122,1 KiB theo cách quy đổi 1 KiB = 1.024 byte, chưa tính phần quản lý mảng. Dung lượng này không phụ thuộc có bao nhiêu khóa đang bật.

Để so sánh, một danh sách khóa số nguyên 32 bit cần xấp xỉ 4n byte nếu chỉ lưu n khóa và chưa tính metadata. Bỏ qua chi phí phụ, bitmap dày dùng ít bộ nhớ hơn danh sách này khi:

~~~text
U / 8 < 4n
density = n / U > 1 / 32
~~~

Ngưỡng 1/32, tương đương khoảng 3,125%, chỉ là điểm hòa vốn đơn giản giữa bitmap dày và mảng số nguyên 32 bit. Kết quả thực tế thay đổi theo kích thước khóa, metadata, căn chỉnh bộ nhớ, cách nén và chi phí của cấu trúc thay thế.

## 5. Phân bố khóa quyết định cách biểu diễn

Không chỉ số lượng khóa mà vị trí của chúng trong miền cũng ảnh hưởng đến khả năng nén. Ba dạng phân bố thường gặp:

### 5.1. Thưa và rải đều

Ví dụ miền có hàng tỷ giá trị nhưng chỉ vài nghìn khóa nằm rải rác. Bitmap dày phải dành một bit cho từng giá trị trong miền, phần lớn bit bằng 0. Danh sách số nguyên đã sắp xếp hoặc hash set có thể tiết kiệm bộ nhớ hơn.

### 5.2. Dày hoặc gần như đầy đủ

Nếu phần lớn giá trị trong miền đều có mặt, bitmap dày thường rất hiệu quả. Nó không cần lưu từng khóa riêng lẻ; một bit đại diện cho một khóa và phép hợp/giao được thực hiện bằng các phép toán từ máy.

### 5.3. Có các đoạn liên tiếp hoặc cụm dày

Một tập có thể thưa trên toàn miền nhưng lại tập trung thành các đoạn dài. Ví dụ, các ID 100.000 đến 199.999 đều có mặt, trong khi các vùng khác gần như rỗng. Lưu từng ID tốn nhiều phần tử; lưu một cặp đầu-cuối cho mỗi đoạn có thể gọn hơn.

Phân bố cụm cũng có thể xuất hiện theo từng vùng của miền. Một vùng chứa nhiều khóa nên dùng bitmap; vùng chỉ có vài khóa nên dùng danh sách; vùng có các đoạn dài nên dùng run encoding. Bitmap nén có thể lựa chọn cách lưu khác nhau cho từng vùng để phù hợp với mật độ cục bộ.

## 6. Bitmap nén

Bitmap nén vẫn biểu diễn một tập số nguyên, nhưng không bắt buộc cấp phát một bit cho mọi giá trị của toàn miền. Thay vào đó, nó chia miền thành các vùng nhỏ và chọn biểu diễn cho mỗi vùng theo dữ liệu đang có.

Một định dạng phổ biến là **Roaring Bitmap**. Với khóa 32 bit, Roaring chia khóa thành hai phần:

~~~text
high = x >> 16
low  = x AND 0xFFFF
~~~

Phần high xác định vùng 16 bit; phần low là giá trị trong vùng đó. Mỗi vùng có thể dùng một trong các kiểu container:

- **Array container:** lưu các giá trị 16 bit đang có theo thứ tự tăng dần. Phù hợp khi vùng thưa.
- **Bitmap container:** lưu đủ 65.536 bit cho vùng. Phù hợp khi vùng dày.
- **Run container:** lưu các đoạn liên tiếp bằng vị trí bắt đầu và độ dài. Phù hợp khi có nhiều chuỗi giá trị liên tục.

Các container cho phép một bitmap thích nghi với mật độ khác nhau ở từng vùng. Một tập toàn cục có thể rất thưa nhưng có vài vùng dày; hoặc có nhiều khoảng liên tiếp dù tổng số khóa không lớn.

### 6.1. Array container và bitmap container

Một vùng 16 bit có 65.536 giá trị. Nếu lưu giá trị 16 bit trực tiếp, mỗi phần tử dùng 2 byte. Nếu vùng có tối đa 4.096 giá trị, danh sách cần tối đa:

~~~text
4,096 × 2 = 8,192 bytes
~~~

Bitmap cho toàn vùng cần:

~~~text
65,536 bits / 8 = 8,192 bytes
~~~

Vì vậy, mốc 4.096 phần tử là điểm cân bằng dung lượng thô giữa array container và bitmap container trong mô hình Roaring 16 bit. Triển khai Roaring phổ biến chuyển sang bitmap container khi số phần tử vượt mốc này; metadata và chi tiết thư viện có thể ảnh hưởng cách tính thực tế.

### 6.2. Run container

Nếu vùng chứa các đoạn dài, lưu cặp (start, length) có thể gọn hơn lưu từng giá trị hoặc toàn bộ bitmap. Ví dụ:

~~~text
{100, 101, 102, 103, 104, 900, 901, 902}
~~~

có thể biểu diễn bằng hai đoạn:

~~~text
(start=100, length=5)
(start=900, length=3)
~~~

Run encoding đặc biệt hiệu quả khi dữ liệu liên tiếp hoặc có ít đoạn. Nếu các khóa rải rác, số đoạn có thể gần bằng số khóa và metadata của từng đoạn khiến cách lưu này không còn lợi thế.

### 6.3. Ví dụ chọn container theo vùng

Giả sử một miền 32 bit được chia thành các vùng 16 bit:

| Vùng high | Dữ liệu trong vùng | Biểu diễn phù hợp |
|---:|---|---|
| 2 | Chỉ có 7 khóa rời rạc | Array container |
| 3 | Có 30.000 khóa phân bố dày | Bitmap container |
| 4 | Có các đoạn dài như 100–50.000 và 60.000–65.000 | Run container |
| 5 | Không có khóa | Không cần container |

Việc lựa chọn được thực hiện theo phân bố cục bộ. Vì vậy, bitmap nén không cần quyết định một kiểu lưu duy nhất cho toàn bộ tập.

## 7. Thao tác trên bitmap nén

Bitmap nén thường hỗ trợ các thao tác tập hợp:

- **Add / remove:** thêm hoặc xóa một số nguyên.
- **Contains:** kiểm tra một số nguyên có trong tập.
- **Union:** hợp hai tập.
- **Intersection:** giao hai tập.
- **Difference:** lấy các phần tử chỉ có trong tập thứ nhất.
- **Cardinality:** đếm số phần tử.
- **Iteration:** duyệt các phần tử đang có.

Hiệu quả phụ thuộc vào loại container và mật độ dữ liệu:

| Cặp container | Cách xử lý điển hình |
|---|---|
| Array – Array | Trộn hai danh sách đã sắp xếp để tìm hợp hoặc giao |
| Bitmap – Bitmap | Thực hiện OR, AND hoặc AND NOT trên các từ bit |
| Array – Bitmap | Duyệt các giá trị của array và kiểm tra bit tương ứng, hoặc dùng chiến lược tối ưu theo thư viện |
| Run – Run | Kết hợp hoặc giao các khoảng |
| Các vùng khác nhau | Hợp nhất theo khóa vùng high; vùng chỉ xuất hiện ở một bên có thể được xử lý riêng |

Không nên gán một độ phức tạp duy nhất cho mọi thao tác Roaring mà không nói rõ kiểu container. Hợp của hai bitmap dày có chi phí theo số từ bit; giao của hai danh sách thưa có thể được xử lý theo tổng kích thước danh sách; các đoạn liên tiếp có thể làm run encoding rất hiệu quả.

## 8. Độ phức tạp và so sánh cấu trúc

Gọi U là kích thước miền, W = ceil(U / 64) là số từ 64 bit, n là số khóa đang có:

| Cấu trúc / thao tác | Thời gian điển hình | Bộ nhớ |
|---|---:|---:|
| Bitset dày: contains / add / remove | O(1) | O(U) bit |
| Bitset dày: union / intersection / difference | O(W) | O(W) từ cho kết quả mới; có thể tại chỗ |
| Bitset dày: cardinality | O(W) | O(U) bit |
| Danh sách số nguyên đã sắp xếp: tìm kiếm | O(log n) | O(n) khóa |
| Hash set: contains / add / remove | O(1) kỳ vọng | O(n) khóa và metadata |
| Bitmap nén | Phụ thuộc container và phân bố | Thường nhỏ hơn bitmap dày trên tập thưa hoặc có đoạn |

Bitmap nén có thêm chi phí metadata và chuyển đổi container. Khi dữ liệu dày, bitmap container thường đơn giản và nhanh; khi dữ liệu thưa, array container giảm dung lượng; khi dữ liệu có nhiều đoạn, run container khai thác tính liên tiếp. Nếu phân bố thay đổi theo thời gian, thư viện có thể cần chuyển kiểu container để giữ hiệu quả.

### 8.1. Chọn theo hình dạng dữ liệu

| Phân bố khóa | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Miền nhỏ, mật độ cao | Bitset dày | Một bit cho mỗi khóa, thao tác bit nhanh |
| Miền lớn, rất thưa và rải rác | Hash set hoặc danh sách khóa | Không phải dành bit cho toàn miền |
| Miền lớn, thưa theo vùng nhưng có vùng dày | Roaring Bitmap | Chọn container riêng cho từng vùng |
| Nhiều đoạn số nguyên liên tiếp | Run-length bitmap / run container | Lưu đoạn thay vì từng giá trị |
| Cần thứ tự và truy vấn theo khoảng | Cây hoặc mảng đã sắp xếp | Hỗ trợ thứ tự, cận dưới và duyệt khoảng |

## 9. Ví dụ ứng dụng

### 9.1. Tập quyền truy cập

Một hệ thống có các mã quyền nguyên trong miền nhỏ. Mỗi người dùng có một bitset quyền. Kiểm tra quyền chỉ cần đọc một bit; hai nhóm quyền có thể được hợp hoặc giao bằng phép OR và AND. Khi một vai trò bị thu hồi, phép AND NOT có thể loại các quyền tương ứng.

### 9.2. Phân tích sự kiện theo ID

Một hệ thống ghi nhận ID thiết bị đã hoạt động trong ngày. Nếu ID nằm trong miền nhỏ, bitmap dày giúp kiểm tra và đếm số thiết bị nhanh. Nếu ID là số 32 bit với số lượng thưa, Roaring Bitmap có thể giảm bộ nhớ và vẫn hỗ trợ giao hai tập ngày để tìm thiết bị hoạt động ở cả hai ngày.

### 9.3. Giao tập dữ liệu

Hai máy xử lý hai tập ID. Khi gửi bitmap nén về một nút tổng hợp, hệ thống có thể lấy hợp để biết tất cả ID đã xử lý hoặc lấy giao để tìm ID được cả hai máy ghi nhận. Việc hợp nhất chỉ có ý nghĩa khi hai bitmap dùng cùng cách diễn giải ID và cùng quy tắc chuẩn hóa.

### 9.4. Loại bỏ bản ghi trùng

Trong một pipeline, bitmap có thể lưu các ID đã xử lý. Nếu ID đã bật, pipeline nhận biết bản ghi có thể trùng; nếu chưa bật, pipeline xử lý rồi thêm ID. Cần lưu ý rằng bitmap chỉ phù hợp nếu miền ID và dung lượng đã được tính trước. Nếu ID có miền rất lớn hoặc cần xác minh bản ghi chính xác, có thể dùng hash set hoặc bitmap nén kết hợp kho dữ liệu chính.

## 10. Bất biến và lỗi triển khai thường gặp

### Cùng miền và cùng ánh xạ

Hai bitmap chỉ có thể thực hiện phép hợp, giao hoặc hiệu trực tiếp khi chúng biểu diễn cùng miền và cùng quy tắc ánh xạ. Nếu một bitmap dùng chỉ số x còn bitmap khác dùng x - L, phép AND có thể tạo kết quả sai dù thao tác bit hoàn toàn hợp lệ.

### Không để bit ngoài miền tham gia kết quả

Nếu U không chia hết cho kích thước từ máy, các bit dư cuối cùng không đại diện cho khóa hợp lệ. Cần mask chúng sau khi dùng NOT hoặc các phép toán có thể bật bit dư. Khi tính cardinality, không được đếm các bit đó.

### Xử lý khóa ngoài miền và số nguyên âm

Phải kiểm tra miền trước khi tính chỉ số. Với khóa âm hoặc cận lớn, cần tính x - L và H - L + 1 bằng kiểu số đủ rộng. Không để phép trừ tràn rồi mới kiểm tra chỉ số.

### Đồng bộ khi cập nhật đồng thời

Hai luồng cùng bật hoặc tắt các bit trong một từ có thể gây mất cập nhật nếu thao tác đọc-sửa-ghi không nguyên tử. Dùng thao tác nguyên tử, khóa hoặc phân vùng dữ liệu phù hợp. Khi xóa, cần tránh để thao tác tắt bit của một khóa làm ảnh hưởng bit khác trong cùng từ.

### Không giả định bitmap nén luôn nhỏ hơn

Với tập dày, bitmap dày có thể chiếm ít bộ nhớ và chạy nhanh hơn bitmap nén do không cần metadata hoặc chuyển đổi container. Với tập thưa, array container hoặc danh sách khóa có thể tiết kiệm hơn. Cần đo trên phân bố thực tế thay vì chọn định dạng chỉ dựa vào tên “nén”.

### Quản lý chuyển đổi container

Khi một vùng chuyển từ thưa sang dày hoặc ngược lại, bitmap nén có thể chuyển container. Việc chuyển đổi phải giữ nguyên tập khóa, cardinality và thứ tự duyệt. Đây là bất biến cần được thư viện bảo vệ; người dùng thư viện nên kiểm tra hành vi cập nhật, xóa và hợp nhất theo phiên bản đang dùng.

## 11. Quy trình lựa chọn

Trước khi chọn bitset dày hay bitmap nén, hãy xác định:

1. Miền khóa U rộng bao nhiêu và có cố định không?
2. Có bao nhiêu khóa khác nhau đang hoạt động, tức mật độ n/U là bao nhiêu?
3. Khóa phân bố rải đều, tập trung thành cụm hay tạo thành các đoạn liên tiếp?
4. Ứng dụng chủ yếu kiểm tra từng khóa, đếm số phần tử, duyệt hay hợp/giao nhiều tập?
5. Tập dữ liệu có cập nhật thường xuyên không, và chi phí chuyển đổi container có đáng kể không?

Nếu U nhỏ và mật độ cao, bitset dày thường là lựa chọn đơn giản. Nếu miền lớn, hãy xem mật độ cục bộ và độ liên tiếp của khóa: Roaring Bitmap hoặc cấu trúc thưa có thể tiết kiệm bộ nhớ. Nếu cần thứ tự, truy vấn theo khoảng hoặc dữ liệu không thể ánh xạ thành miền số nguyên hợp lý, cân nhắc cây hoặc bảng băm.

## 12. Ghi nhớ

Bitset dùng một bit cho mỗi khóa trong miền, giúp kiểm tra, thêm, xóa và thực hiện các phép toán tập hợp rất nhanh. Bitmap dày có bộ nhớ O(U) bit và phù hợp khi miền nhỏ hoặc mật độ cao. Với miền lớn và phân bố thưa, nó có thể lãng phí bộ nhớ; bitmap nén như Roaring chia miền thành vùng và dùng array, bitmap hoặc run container theo mật độ và hình dạng dữ liệu cục bộ.

Quyết định chọn cấu trúc phải dựa trên cả kích thước miền lẫn phân bố khóa. Hãy giữ nhất quán ánh xạ, xử lý đúng bit dư, kiểm soát cập nhật đồng thời và đo chi phí trên dữ liệu đại diện. Như vậy, bitset và bitmap nén có thể cung cấp thao tác tập hợp nhanh mà vẫn dùng bộ nhớ phù hợp với bài toán.
