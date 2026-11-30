# Miền khóa hữu hạn và kích thước từ máy

Khi khóa là số nguyên và miền giá trị của khóa được giới hạn, ta có thể khai thác chính giới hạn đó để chọn cấu trúc dữ liệu. Nếu mọi khóa chỉ nằm trong một khoảng nhỏ, một mảng đánh địa chỉ trực tiếp có thể lưu giá trị tại vị trí tương ứng với khóa. Nếu chỉ cần biết một khóa đã xuất hiện hay chưa, một bitset có thể biểu diễn trạng thái của nhiều khóa bằng rất ít bộ nhớ.

Tuy nhiên, cần phân biệt **số phần tử đang lưu** với **kích thước miền khóa**. Một tập có 100 khóa nằm rải rác trong khoảng từ 0 đến một tỷ có số phần tử nhỏ nhưng miền đánh địa chỉ rất lớn; cấp phát một ô cho mọi khóa sẽ lãng phí. Ngược lại, nếu miền chỉ có vài nghìn giá trị, direct addressing hoặc bitset có thể đơn giản và nhanh hơn hash table.

Kích thước từ máy (*machine word size*) cũng ảnh hưởng cách biểu diễn và thao tác số nguyên. Một từ w bit có thể biểu diễn \(2^w\) mẫu bit; số nguyên không dấu và có dấu diễn giải các mẫu đó khác nhau. Phép cộng, dịch bit, tạo mask và tính chỉ số đều cần tôn trọng độ rộng kiểu dữ liệu để tránh tràn số hoặc truy cập sai bộ nhớ.

Bài thuộc chương **Khóa số nguyên** của học phần cấu trúc dữ liệu. Ta sẽ xác định miền khóa hữu hạn, xây dựng direct addressing và bitset, hiểu độ rộng từ máy cùng miền biểu diễn số nguyên, phân tích chi phí bộ nhớ và nhận biết khi nào nên chuyển sang hash table, cây tìm kiếm hoặc nén tọa độ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt tập khóa hợp lệ, số phần tử n và kích thước miền khóa U.
- Tính số vị trí cần thiết cho một miền số nguyên liên tiếp.
- Ánh xạ khóa trong [L,H] sang chỉ số mảng bằng phép trừ offset.
- Giải thích direct addressing và bitset.
- So sánh bộ nhớ O(U), O(U/w) và O(n).
- Diễn giải miền giá trị của số nguyên w-bit có dấu và không dấu.
- Giải thích tràn số, phép modulo và rủi ro khi tính độ dài miền hoặc offset.
- Dùng mask, shift và bit operation an toàn theo độ rộng từ.
- Chọn cấu trúc phù hợp với miền khóa dày, thưa hoặc chưa biết trước.
- Nhận biết khi nào cần coordinate compression hoặc cấu trúc dữ liệu khác.

## 1. Miền khóa hữu hạn là gì?

**Miền khóa** (*key universe*) là tập tất cả giá trị khóa mà bài toán cho phép. Ký hiệu U là số lượng giá trị hợp lệ trong miền, còn n là số phần tử thực tế đang được lưu.

Nếu khóa là số nguyên trong đoạn đóng:

\[
L\le key\le H,
\]

thì số giá trị có thể có là:

\[
U=H-L+1.
\]

Ví dụ, khóa từ −20 đến 35 có:

\[
U=35-(-20)+1=56
\]

giá trị khác nhau. Nếu hiện chỉ có 8 khóa được dùng, ta có n=8 nhưng U=56.

### Đừng nhầm n với U

| Đại lượng | Ý nghĩa | Ví dụ |
|---|---|---:|
| n | Số khóa đang có | 8 |
| L | Khóa nhỏ nhất được phép | −20 |
| H | Khóa lớn nhất được phép | 35 |
| U | Số khóa có thể có | 56 |

Khi chọn cấu trúc, U thường quyết định chi phí của cách đánh địa chỉ trực tiếp; n thường quyết định chi phí của hash table hoặc cây cân bằng.

### Miền liên tiếp và miền rời rạc

Miền khóa có thể là:

- **Liên tiếp:** mọi số nguyên từ L đến H đều hợp lệ.
- **Rời rạc:** chỉ một số giá trị cụ thể hợp lệ, ví dụ {2, 7, 100, 9000}.
- **Bị chặn bởi kiểu số:** khóa có thể là bất kỳ giá trị nào của một kiểu số nguyên cố định, ví dụ uint16.

Với miền rời rạc, số giá trị hợp lệ có thể nhỏ hơn nhiều so với khoảng cách giữa giá trị nhỏ nhất và lớn nhất. Nếu chỉ có các khóa {2, 7, 100, 9000}, số phần tử miền là 4 nhưng span từ 2 đến 9000 là 8999. Đánh địa chỉ theo span sẽ tạo nhiều ô không dùng; có thể dùng bảng ánh xạ hoặc nén tọa độ để ánh xạ bốn khóa này thành các chỉ số 0..3.

## 2. Direct addressing: dùng khóa làm chỉ số

Nếu miền khóa liên tiếp và đủ nhỏ, ta có thể tạo một mảng có U ô. Mỗi khóa ánh xạ đến đúng một vị trí:

\[
index(key)=key-L.
\]

Với khóa từ L đến H, chỉ số nằm trong [0,U−1].

Ví dụ L=−20, H=35:

| key | index = key − L |
|---:|---:|
| −20 | 0 |
| −19 | 1 |
| 0 | 20 |
| 7 | 27 |
| 35 | 55 |

Mảng có 56 vị trí; khóa −20 nằm ở ô 0 và khóa 35 nằm ở ô 55.

~~~text
Miền khóa:  -20  -19  ...  -1   0   1   ...  34  35
Chỉ số:       0    1  ...  19  20  21   ...  54  55
              |    |         |   |         |    |
              +----+---------+---+---------+----+
                         mảng U ô
~~~

### Các thao tác cơ bản

Giả sử mỗi ô lưu một giá trị hoặc một dấu hiệu “đang có”:

- Tìm khóa: kiểm tra ô `key - L`.
- Thêm khóa: ghi vào ô đó.
- Xóa khóa: đặt ô về trạng thái rỗng.
- Cập nhật giá trị: ghi đè ô tương ứng.

Nếu kiểm tra khóa nằm trong miền trước khi truy cập mảng, mỗi thao tác là O(1) worst-case.

### Ví dụ ánh xạ

Nếu L=100 và key=103, chỉ số là 3. Không cần tìm kiếm tuần tự hoặc tính hash để xác định vị trí. Vị trí của khóa đã được quyết định trực tiếp bởi giá trị khóa.

### Điều kiện phải kiểm tra

Trước khi tính chỉ số và truy cập mảng, cần bảo đảm:

\[
L\le key\le H.
\]

Nếu key ngoài miền, `key - L` có thể âm hoặc vượt số ô. Trong ngôn ngữ có kiểm tra biên, thao tác có thể báo lỗi; trong C/C++ truy cập ngoài mảng có thể dẫn đến hành vi không xác định.

Đừng dựa vào việc chỉ số “có vẻ hợp lý”. Kiểm tra miền là một phần của hợp đồng dữ liệu.

## 3. Kích thước miền và chi phí bộ nhớ

Direct addressing cấp phát U ô dù hiện tại chỉ có n khóa. Nếu mỗi ô chiếm b byte, bộ nhớ cho mảng xấp xỉ:

\[
Memory\approx U\cdot b.
\]

Chi phí không phụ thuộc trực tiếp vào n. Vì vậy, direct addressing hấp dẫn khi U vừa phải và phần lớn miền có khả năng được dùng; nó kém phù hợp khi U rất lớn nhưng n nhỏ.

Ví dụ:

| n | U | Nhận xét |
|---:|---:|---|
| 8.000 | 10.000 | Mảng trực tiếp có thể hợp lý |
| 8.000 | 1.000.000.000 | Mảng trực tiếp rất lãng phí |
| 100 | 1.000 | Mảng trực tiếp đơn giản |
| 1.000.000 | 1.000.000 | Miền dày, direct addressing có thể hiệu quả |

Đây chỉ là so sánh định tính; quyết định cuối còn phụ thuộc kích thước mỗi ô, overhead của hash table, yêu cầu thứ tự và dung lượng bộ nhớ thực tế.

### Direct-address map và direct-address set

- **Set:** mỗi ô lưu một bit hoặc trạng thái có/không.
- **Map:** mỗi ô lưu giá trị gắn với khóa; cần một sentinel hoặc mảng phụ để phân biệt khóa chưa có với giá trị hợp lệ như 0 hoặc `None`.

Nếu chỉ cần membership, lưu một bit cho mỗi khóa thường tiết kiệm hơn nhiều so với một con trỏ hoặc một object cho mỗi ô.

## 4. Bitset: nhiều khóa trong một từ bit

Một **bitset** (bitmap) biểu diễn trạng thái của U khóa bằng U bit. Mỗi bit ứng với một khóa:

- 0: khóa chưa có.
- 1: khóa đã có.

Với khóa trong [L,H], offset là:

\[
offset=key-L.
\]

Nếu một từ máy có w bit, vị trí bit được chia thành:

\[
wordIndex=\left\lfloor\frac{offset}{w}\right\rfloor,\qquad
bitIndex=offset\bmod w.
\]

Bitset cần:

\[
\left\lceil\frac{U}{w}\right\rceil
\]

từ máy, tương đương xấp xỉ U bit. Nếu w=64 và U=1.000.000, số từ là 15.625; dung lượng bit thô khoảng 125.000 byte, gần 122.1 KiB.

### Bật, kiểm tra và tắt một bit

Với bitIndex=b:

- Bật: `word |= (1 << b)`.
- Kiểm tra: `word & (1 << b)`.
- Tắt: `word &= ~(1 << b)`.

Phép OR đặt bit thành 1; AND với mask đảo đặt bit thành 0; AND kiểm tra bit có đang bật không.

~~~text
word 8 bit (minh họa):

bitIndex: 7 6 5 4 3 2 1 0
word:     0 1 0 0 1 0 0 1
mask b=3: 0 0 0 0 1 0 0 0
AND:      0 0 0 0 1 0 0 0

Bit 3 đang bật.
~~~

### Độ phức tạp

Với một bitset có kích thước cố định:

- Kiểm tra một khóa: O(1).
- Bật hoặc tắt một khóa: O(1).
- Duyệt tất cả khóa đang bật: O(U/w + r), tùy cách quét từ và số bit 1 r.
- Bộ nhớ: O(U) bit, hay O(U/w) từ máy.

Bitset đặc biệt hữu ích khi cần membership, giao, hợp, hiệu hoặc đếm tập hợp trong miền nhỏ/vừa. Các phép AND/OR/XOR có thể xử lý w khóa trong một thao tác từ máy.

## 5. Ví dụ: giao và hợp hai tập bằng bitset

Giả sử miền khóa là các số từ 0 đến 7. Hai tập:

- A={0, 2, 3, 6}
- B={1, 2, 3, 7}

Biểu diễn 8 bit, với bit i ứng với khóa i:

~~~text
A = 0 1 0 0 1 1 0 1  (đọc từ bit 7 về bit 0)
B = 1 0 0 0 1 1 1 0

A AND B -> bit 2 và 3: giao {2, 3}
A OR  B -> bit 0,1,2,3,6,7: hợp {0,1,2,3,6,7}
A XOR B -> bit chỉ có ở một tập: {0,1,6,7}
~~~

Nếu bitset được lưu bằng nhiều từ, thực hiện phép AND/OR/XOR theo từng cặp từ tương ứng. Chi phí cho một phép tập hợp là O(ceil(U/w)) từ máy, thay vì O(U) phép kiểm tra từng khóa.

## 6. Khi nào dùng mảng, bitset hay hash table?

Lựa chọn phụ thuộc vào cả U, n và thao tác cần hỗ trợ.

| Cấu trúc | Bộ nhớ chính | Membership | Lưu giá trị | Điểm mạnh |
|---|---:|---:|---:|---|
| Direct-address array | O(U) ô | O(1) | Có | Truy cập trực tiếp, worst-case O(1) |
| Bitset | O(U) bit | O(1) | Không, chỉ trạng thái | Rất gọn; thao tác tập hợp theo từ |
| Hash table | O(n) kỳ vọng | O(1) kỳ vọng | Có | Hợp với miền lớn/thưa |
| Cây tìm kiếm cân bằng | O(n) | O(log n) worst-case | Có | Có thứ tự, truy vấn min/max/range |

### Quy tắc chọn nhanh

- U nhỏ, dày và cần truy cập trực tiếp: dùng direct-address array.
- U vừa phải và chỉ cần membership hoặc phép toán tập hợp: dùng bitset.
- U rất lớn hoặc chưa biết trước, n nhỏ: dùng hash table.
- Cần duyệt theo thứ tự hoặc truy vấn khoảng: dùng cây tìm kiếm cân bằng.
- Miền rời rạc đã biết trước: cân nhắc nén tọa độ để biến các khóa thành chỉ số dày đặc.

Không nên chọn direct addressing chỉ vì khóa là số nguyên. Điều quyết định là span của miền khóa có đủ nhỏ so với số phần tử và ngân sách bộ nhớ hay không.

## 7. Kích thước từ máy là gì?

**Từ máy** (*machine word*) là đơn vị dữ liệu mà kiến trúc xử lý có thể thao tác tự nhiên trong một số phép toán. Độ rộng thường được nói bằng số bit w. Các hệ thống hiện đại phổ biến kiến trúc 32-bit hoặc 64-bit, nhưng không được mặc định rằng mọi kiểu số nguyên trong chương trình đều có độ rộng đúng bằng từ máy.

Cần phân biệt:

- Độ rộng từ của CPU/kiến trúc.
- Độ rộng của một kiểu số nguyên cụ thể như int, long, uint32_t hoặc uint64_t.
- Độ rộng con trỏ và kiểu dùng để biểu diễn kích thước như size_t.

Chúng có thể liên quan nhưng không nhất thiết bằng nhau. Ví dụ, trên một hệ thống 64-bit, kiểu int trong C/C++ thường vẫn là 32 bit, còn con trỏ thường là 64 bit. Muốn biết độ rộng của kiểu cụ thể, hãy kiểm tra đặc tả kiểu hoặc dùng `sizeof(T) * CHAR_BIT` trong C/C++.

### Một từ w bit biểu diễn bao nhiêu mẫu?

Mỗi bit có hai trạng thái 0 hoặc 1. Vì thế w bit có:

\[
2^w
\]

mẫu bit khác nhau.

Ví dụ:

| Độ rộng | Số mẫu bit |
|---:|---:|
| 8 bit | 256 |
| 16 bit | 65.536 |
| 32 bit | 4.294.967.296 |
| 64 bit | \(2^{64}\) |

Các mẫu bit chưa tự nói đó là số âm hay số không âm. Cách diễn giải phụ thuộc kiểu dữ liệu.

## 8. Số nguyên không dấu và có dấu

### Unsigned w-bit

Số nguyên không dấu dùng toàn bộ mẫu bit để biểu diễn các số từ 0 đến:

\[
0\ldots 2^w-1.
\]

Với uint8, miền là 0..255. Với uint16, miền là 0..65.535.

### Signed w-bit theo bù hai

Trên các nền tảng dùng biểu diễn bù hai (*two's complement*), số nguyên có dấu w-bit biểu diễn:

\[
-2^{w-1}\ldots 2^{w-1}-1.
\]

Với int8, miền là −128..127. Với int32, miền là −2.147.483.648..2.147.483.647.

| Kiểu minh họa | Miền giá trị |
|---|---|
| unsigned 8-bit | 0..255 |
| signed 8-bit | −128..127 |
| unsigned 16-bit | 0..65.535 |
| signed 16-bit | −32.768..32.767 |
| unsigned 32-bit | 0..4.294.967.295 |
| signed 32-bit | −2.147.483.648..2.147.483.647 |

Đây là miền cho kiểu có đúng độ rộng đã nêu. Không nên suy ra độ rộng từ tên int nếu ngôn ngữ hoặc nền tảng không cam kết.

### Ví dụ đọc một mẫu bit

Với 8 bit:

~~~text
Mẫu bit:       1111 1111

Unsigned:      255
Signed bù hai: -1
~~~

Cùng một mẫu bit có giá trị khác nhau tùy kiểu diễn giải.

## 9. Tràn số và phép toán modulo

Với số nguyên không dấu w-bit, kết quả phép cộng được giữ trong w bit, tương đương lấy modulo \(2^w\):

\[
(a+b)\bmod 2^w.
\]

Ví dụ với uint8:

\[
250+10=260\equiv4\pmod{256}.
\]

Kết quả lưu trong uint8 là 4.

Với số nguyên có dấu, không được giả định phép toán tràn sẽ quay vòng như unsigned. Trong C và C++, tràn số nguyên có dấu là hành vi không xác định (*undefined behavior*). Trình biên dịch có thể tối ưu dựa trên giả định rằng tràn signed không xảy ra. Một số ngôn ngữ khác có quy tắc riêng; hãy theo đặc tả của ngôn ngữ.

### Vì sao điều này liên quan đến miền khóa?

Giả sử cần tính:

\[
U=H-L+1.
\]

Nếu L là số âm rất nhỏ và H là số dương rất lớn, phép H−L có thể vượt miền biểu diễn của kiểu đang dùng. Khi đó U có thể thành số âm, số nhỏ bất thường hoặc gây hành vi không xác định, dẫn tới cấp phát mảng sai.

Tương tự, offset:

\[
offset=key-L
\]

cũng có thể tràn trước khi được dùng làm chỉ số, ngay cả khi key nằm trong miền hợp lệ.

### Ví dụ nguy hiểm với int64

Nếu L là giá trị nhỏ nhất của int64 và H là giá trị lớn nhất của int64, span cần biểu diễn là \(2^{64}\) vị trí. Giá trị này không thể chứa trong int64, và một mảng có từng ấy ô cũng không thể cấp phát thực tế trên hệ thống thông thường.

Vì vậy, kiểm tra miền không chỉ là so sánh key. Cần tính U và offset bằng kiểu đủ rộng hoặc phép toán có kiểm tra tràn, sau đó kiểm tra U phù hợp với giới hạn cấp phát và kiểu chỉ số.

## 10. Tính offset và kích thước miền an toàn

Một trình tự an toàn khi ánh xạ khóa vào mảng:

1. Xác thực key thuộc [L,H].
2. Tính U=H−L+1 bằng kiểu đủ rộng hoặc phép toán checked arithmetic.
3. Kiểm tra U dương và không vượt giới hạn cấp phát.
4. Tính offset=key−L bằng kiểu đủ rộng.
5. Kiểm tra \(0\le offset<U\).
6. Chuyển offset sang kiểu chỉ số mảng sau khi đã xác minh có thể biểu diễn.

Trong C/C++, có thể dùng kiểu rộng hơn khi nền tảng hỗ trợ, chẳng hạn `__int128` trên một số compiler, hoặc dùng hàm kiểm tra tràn/kiểm tra giới hạn trước phép tính. Không nên mặc định `long` luôn rộng hơn `int`; độ rộng các kiểu này phụ thuộc ABI và nền tảng.

### Quy tắc thực hành

- Không tính H−L trước khi xác minh phép trừ có thể biểu diễn.
- Không chuyển số âm sang kiểu unsigned để “sửa” chỉ số; phép chuyển đổi có thể tạo một giá trị unsigned rất lớn.
- Không cấp phát theo U trước khi kiểm tra U và phép nhân U×sizeof(T).
- Nếu miền quá rộng để đánh địa chỉ trực tiếp, đổi cấu trúc thay vì cố cấp phát.

## 11. Phép dịch bit và mask theo độ rộng từ

Bitset thường dùng các phép dịch và mask để thao tác với một bit. Với từ w bit, chỉ số bit hợp lệ là:

\[
0\le b<w.
\]

Mask có bit b được bật:

\[
mask=1\ll b.
\]

Khi kiểm tra, bật hoặc tắt bit:

- Kiểm tra: `word & mask`.
- Bật: `word |= mask`.
- Tắt: `word &= ~mask`.

### Những lỗi khi shift

Trong C/C++:

- Số bit dịch phải nhỏ hơn độ rộng kiểu bên trái.
- Dịch một literal kiểu int có thể không đủ rộng cho bit cao.
- Dịch vào bit dấu của số nguyên có dấu có thể dẫn đến hành vi không xác định.
- Dùng sai kiểu mask có thể làm mất bit cao hoặc tạo kết quả khác mong muốn.

Ví dụ nếu cần bit thứ 40 của một từ 64-bit, biểu thức dùng literal 1 kiểu int có thể sai hoặc không hợp lệ. Dùng kiểu không dấu đủ rộng, ví dụ `UINT64_C(1) << b`, và bảo đảm b<64.

### Bitset cuối có thể chưa dùng hết bit

Nếu U không chia hết cho w, từ cuối chỉ có U mod w bit hợp lệ. Những bit dư phải được giữ bằng 0 hoặc bỏ qua khi duyệt. Nếu không, các bit ngoài miền có thể bị hiểu nhầm là khóa hợp lệ.

Ví dụ U=70, w=64 cần hai từ. Từ đầu dùng đủ 64 bit; từ thứ hai chỉ dùng 6 bit thấp. Sáu bit cao còn lại không đại diện cho khóa nào.

## 12. Cài đặt direct-address map trong Python

Python có số nguyên độ chính xác tùy ý, nên phép tính key−lower không bị tràn theo độ rộng cố định như int32 hoặc int64. Ví dụ sau vẫn kiểm tra miền trước khi truy cập mảng, và dùng sentinel riêng để phân biệt ô rỗng với giá trị None hợp lệ.

~~~python
_MISSING = object()


class DirectAddressMap:
    def __init__(self, lower, upper):
        if not isinstance(lower, int) or isinstance(lower, bool):
            raise TypeError("lower must be an integer")
        if not isinstance(upper, int) or isinstance(upper, bool):
            raise TypeError("upper must be an integer")
        if upper < lower:
            raise ValueError("upper must be >= lower")

        self.lower = lower
        self.upper = upper
        self.size = upper - lower + 1
        self.values = [_MISSING] * self.size

    def _index(self, key):
        if not isinstance(key, int) or isinstance(key, bool):
            raise TypeError("key must be an integer")
        if key < self.lower or key > self.upper:
            raise KeyError("key outside the configured universe")
        return key - self.lower

    def set(self, key, value):
        self.values[self._index(key)] = value

    def get(self, key, default=_MISSING):
        value = self.values[self._index(key)]
        if value is _MISSING:
            if default is _MISSING:
                raise KeyError(key)
            return default
        return value

    def contains(self, key):
        return self.values[self._index(key)] is not _MISSING

    def delete(self, key):
        index = self._index(key)
        if self.values[index] is _MISSING:
            return False
        self.values[index] = _MISSING
        return True


table = DirectAddressMap(lower=-20, upper=35)
table.set(-20, "first")
table.set(7, None)

assert table.get(-20) == "first"
assert table.contains(7) is True
assert table.get(7) is None
assert table.contains(8) is False
assert table.delete(-20) is True
assert table.delete(-20) is False
~~~

### Giới hạn của ví dụ

Mảng `values` có đúng U vị trí. Nếu U rất lớn, khởi tạo và bộ nhớ sẽ rất tốn kém ngay cả khi chỉ thêm vài khóa. Python không bị tràn số nguyên trong phép trừ, nhưng giới hạn bộ nhớ và giới hạn kích thước container vẫn tồn tại.

## 13. Cài đặt bitset theo các từ w-bit

Ví dụ sau mô phỏng một bitset gồm các từ có độ rộng cấu hình. Mỗi phần tử trong danh sách Python là một số nguyên, nhưng ta luôn giới hạn giá trị của nó trong word_mask để mô phỏng w bit.

~~~python
class IntegerUniverseBitSet:
    def __init__(self, lower, upper, word_bits=64):
        if not isinstance(lower, int) or isinstance(lower, bool):
            raise TypeError("lower must be an integer")
        if not isinstance(upper, int) or isinstance(upper, bool):
            raise TypeError("upper must be an integer")
        if upper < lower:
            raise ValueError("upper must be >= lower")
        if not isinstance(word_bits, int) or isinstance(word_bits, bool):
            raise TypeError("word_bits must be an integer")
        if word_bits <= 0:
            raise ValueError("word_bits must be positive")

        self.lower = lower
        self.upper = upper
        self.size = upper - lower + 1
        self.word_bits = word_bits
        self.word_mask = (1 << word_bits) - 1
        word_count = (self.size + word_bits - 1) // word_bits
        self.words = [0] * word_count

    def _location(self, key):
        if not isinstance(key, int) or isinstance(key, bool):
            raise TypeError("key must be an integer")
        if key < self.lower or key > self.upper:
            raise KeyError("key outside the configured universe")

        offset = key - self.lower
        word_index, bit_index = divmod(offset, self.word_bits)
        return word_index, bit_index

    def add(self, key):
        word_index, bit_index = self._location(key)
        mask = 1 << bit_index
        self.words[word_index] = (
            self.words[word_index] | mask
        ) & self.word_mask

    def contains(self, key):
        word_index, bit_index = self._location(key)
        mask = 1 << bit_index
        return bool(self.words[word_index] & mask)

    def discard(self, key):
        word_index, bit_index = self._location(key)
        mask = 1 << bit_index
        self.words[word_index] &= self.word_mask ^ mask


bits = IntegerUniverseBitSet(lower=-10, upper=80, word_bits=64)
bits.add(-10)
bits.add(0)
bits.add(80)

assert bits.contains(-10)
assert bits.contains(0)
assert bits.contains(80)
assert not bits.contains(1)

bits.discard(0)
assert not bits.contains(0)
assert bits.contains(-10)
~~~

Danh sách có \(\lceil U/w\rceil\) phần tử. Về mặt thuật toán, mỗi từ chỉ giữ tối đa w bit. Tuy nhiên, Python int là object số nguyên tùy độ lớn và list lưu tham chiếu cùng overhead object; đây là ví dụ minh họa cách chia từ, không phải cam kết rằng bộ nhớ vật lý đúng bằng U bit. Trong chương trình cần bitmap đóng gói thật, có thể dùng bytearray hoặc mảng kiểu số nguyên cố định phù hợp nền tảng.

## 14. Nén tọa độ cho miền rời rạc

Nếu các khóa hợp lệ đã biết trước nhưng nằm rải rác, có thể sắp xếp các khóa phân biệt và ánh xạ mỗi khóa sang thứ hạng:

~~~text
Khóa gốc:       2      7      100      9000
Chỉ số nén:     0      1       2         3
~~~

Khi đó, thay vì cấp phát theo span 8999, ta chỉ cần bốn vị trí. Đây là **coordinate compression** (nén tọa độ).

Nén tọa độ hữu ích khi:

- Tập khóa rời rạc đã biết trước hoặc có thể thu thập trước.
- Muốn dùng mảng, Fenwick tree hoặc segment tree trên các khóa đó.
- Cần giữ thứ tự khóa sau khi nén.

Ánh xạ nén giữ thứ tự nhưng không giữ khoảng cách số học. Ví dụ khóa 7 và 100 trở thành hai chỉ số liên tiếp dù hiệu gốc là 93. Vì vậy, không thể dùng hiệu chỉ số nén để thay cho hiệu khóa gốc trong phép tính khoảng cách hoặc độ dài đoạn.

Nếu khóa mới xuất hiện ngoài danh sách đã nén, cần xây lại ánh xạ hoặc dùng cấu trúc động khác.

## 15. Khi nào miền khóa hữu hạn không còn hữu ích?

Miền hữu hạn về mặt toán học không đồng nghĩa có thể cấp phát trực tiếp. Một miền 64-bit là hữu hạn nhưng có tới \(2^{64}\) mẫu unsigned; không thể tạo mảng với từng ấy vị trí.

Hãy chọn cấu trúc theo các câu hỏi:

1. U có đủ nhỏ để cấp phát U ô hoặc U bit không?
2. n có gần bằng U hay chỉ chiếm một phần rất nhỏ?
3. Tập khóa có thay đổi động hay biết trước toàn bộ?
4. Có cần lưu giá trị theo khóa hay chỉ cần membership?
5. Có cần thứ tự, min/max hoặc truy vấn khoảng?
6. Kiểu số nguyên dùng để tính offset và kích thước có thể biểu diễn kết quả không?

| Tình huống | Cấu trúc thường phù hợp |
|---|---|
| Miền nhỏ, gần như mọi khóa có thể xuất hiện | Direct addressing |
| Miền vừa, membership hoặc tập hợp | Bitset |
| Miền cực lớn, dữ liệu thưa | Hash table |
| Cần thứ tự và range query | Cây tìm kiếm cân bằng |
| Khóa rời rạc đã biết trước | Coordinate compression + mảng/cây |
| Miền số nguyên rất rộng nhưng thao tác theo từng chữ số/byte | Radix-based structure, nếu workload phù hợp |

## 16. Các lỗi thường gặp

1. **Nhầm n với U:** số khóa đang lưu nhỏ không có nghĩa span miền nhỏ.
2. **Quên trừ L:** khóa âm hoặc miền bắt đầu khác 0 có thể tạo chỉ số sai.
3. **Không kiểm tra key ngoài miền:** có thể truy cập ngoài mảng.
4. **Tính H−L+1 bằng kiểu quá hẹp:** phép tính kích thước miền có thể tràn trước khi cấp phát.
5. **Tính key−L bằng kiểu có dấu không đủ rộng:** offset có thể tràn dù key hợp lệ.
6. **Cho rằng int luôn là 32 bit hoặc 64 bit:** độ rộng phụ thuộc ngôn ngữ và nền tảng.
7. **Nhầm độ rộng con trỏ với độ rộng int:** hai kiểu có thể khác nhau.
8. **Giả định signed overflow quay vòng:** trong C/C++, signed overflow là undefined behavior.
9. **Dùng literal 1 kiểu int để tạo bit cao:** shift có thể vượt độ rộng kiểu hoặc chạm bit dấu.
10. **Dịch với số bit lớn hơn hoặc bằng độ rộng từ:** hành vi không hợp lệ trong C/C++.
11. **Quên bit dư ở từ cuối:** có thể coi bit ngoài miền là khóa hợp lệ.
12. **Dùng bitset để lưu nhiều giá trị cho một khóa:** bitset chỉ biểu diễn trạng thái, không lưu payload.
13. **Dùng direct addressing cho miền cực thưa:** bộ nhớ tỷ lệ với U, không phải n.
14. **Nén tọa độ rồi dùng hiệu chỉ số như hiệu khóa:** nén chỉ giữ thứ tự, không giữ khoảng cách.
15. **Coi ví dụ Python là biểu diễn máy cố định:** Python int có độ chính xác tùy ý; phải mô phỏng mask nếu cần w bit.

## 17. Bài tập tự kiểm tra

**Câu 1.** Miền khóa nguyên đóng từ −15 đến 24 có bao nhiêu giá trị?

**Câu 2.** Với L=−15, khóa key=6 ánh xạ đến chỉ số nào trong direct-address array?

**Câu 3.** Một tập có n=100 khóa trong miền [0, 10⁹]. Vì sao direct addressing thường không phù hợp?

**Câu 4.** Bitset cho U=1000 khóa với w=64 cần bao nhiêu từ?

**Câu 5.** Với w=8, miền unsigned có những giá trị nào? Miền signed bù hai có những giá trị nào?

**Câu 6.** Cùng mẫu bit 11111111 biểu diễn bao nhiêu dưới unsigned 8-bit và signed 8-bit bù hai?

**Câu 7.** Vì sao không nên giả định signed overflow có modulo \(2^w\) trong C/C++?

**Câu 8.** Vì sao tính H−L+1 có thể nguy hiểm ngay cả khi cả L và H đều là số nguyên hợp lệ?

**Câu 9.** Nếu U=70 và w=64, từ cuối có bao nhiêu bit thuộc miền?

**Câu 10.** Khi nào bitset tiết kiệm bộ nhớ hơn direct-address array?

**Câu 11.** Nén tọa độ giữ lại tính chất nào của thứ tự khóa, và không giữ lại tính chất nào về khoảng cách?

**Câu 12.** Một kiểu int trên máy 64-bit có nhất thiết phải là 64-bit không? Giải thích.

### Gợi ý đáp án

1. \(24-(-15)+1=40\).
2. \(6-(-15)=21\).
3. U hơn một tỷ trong khi chỉ có 100 khóa; mảng phải cấp phát hơn một tỷ ô.
4. \(\lceil1000/64\rceil=16\) từ.
5. Unsigned 8-bit: 0..255; signed bù hai 8-bit: −128..127.
6. Unsigned là 255; signed bù hai là −1.
7. C/C++ quy định signed overflow là undefined behavior; không được dựa vào wraparound.
8. Hiệu H−L hoặc phép cộng 1 có thể vượt miền kiểu lưu kết quả và tràn trước khi tạo kích thước mảng.
9. 6 bit thấp của từ thứ hai; 58 bit còn lại không thuộc miền.
10. Khi chỉ cần trạng thái có/không; bitset dùng xấp xỉ U bit, còn mảng giá trị cần một ô/payload cho mỗi khóa.
11. Giữ thứ tự tương đối của các khóa đã nén; không giữ khoảng cách số học giữa chúng.
12. Không. Trên nhiều ABI 64-bit, int vẫn là 32-bit; cần kiểm tra độ rộng kiểu cụ thể.

## Ghi nhớ

Miền khóa hữu hạn là tập giá trị khóa hợp lệ. Với miền số nguyên liên tiếp [L,H], kích thước U=H−L+1; direct addressing ánh xạ key thành index=key−L và cần O(U) ô. Cần kiểm tra biên và tính U/offset bằng kiểu đủ rộng trước khi cấp phát hoặc truy cập.

Bitset dùng U bit, tương đương \(\lceil U/w\rceil\) từ w-bit. Nó phù hợp cho membership và phép toán tập hợp; direct-address array phù hợp khi cần lưu giá trị theo khóa. Hash table phù hợp miền lớn/thưa, cây cân bằng phù hợp truy vấn có thứ tự, còn nén tọa độ giúp biến tập khóa rời rạc đã biết thành chỉ số dày đặc.

Một từ w bit có \(2^w\) mẫu. Unsigned biểu diễn 0..\(2^w-1\); signed bù hai biểu diễn −\(2^{w-1}\)..\(2^{w-1}-1\). Độ rộng kiểu int không nhất thiết bằng độ rộng kiến trúc. Trong C/C++, unsigned wrap theo modulo \(2^w\), còn signed overflow là undefined behavior; shift phải nằm trong giới hạn độ rộng kiểu.
