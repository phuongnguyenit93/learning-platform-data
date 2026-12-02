# Kết thúc bằng ký hiệu canh gác so với lưu độ dài tường minh

Giả sử một chương trình nhận dãy byte `A 00 B`. Đó là ba byte dữ liệu, hay chỉ là chuỗi một ký tự `A` theo sau bằng ký hiệu kết thúc? Câu trả lời phụ thuộc **quy ước biểu diễn**. Nếu `00` là dấu kết thúc chuỗi thì phần dữ liệu phía sau không còn thuộc chuỗi. Nếu độ dài được lưu riêng là `3` thì cả ba byte đều thuộc dữ liệu, kể cả byte bằng `0`.

Hai cách đánh dấu ranh giới này xuất hiện trong hầu hết hệ thống xử lý **chuỗi, bộ đệm, dãy bit và gói tin**. **Kết thúc bằng ký hiệu canh gác (sentinel-terminated)** dành một giá trị đặc biệt để báo “hết dữ liệu”; **lưu độ dài tường minh (explicit-length)** ghi trực tiếp số đơn vị dữ liệu hợp lệ. Chúng khác nhau ở dữ liệu có thể biểu diễn, chi phí xác định độ dài, lượng bộ nhớ bổ sung, cách kiểm tra an toàn và khả năng truyền nhận qua luồng.

Bài thuộc chương **Chuỗi và dãy bit** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; chú trọng bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Ở đây, ta khảo sát **hai cách biểu diễn độ dài**, cách chúng chi phối thuật toán thao tác trên chuỗi và dãy bit, cũng như những lỗi có thể xuất hiện khi trộn lẫn hai quy ước.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích ký hiệu canh gác và trường độ dài tường minh biểu diễn ranh giới của dãy dữ liệu như thế nào.
2. Phân biệt **byte NUL**, ký tự số `'0'`, độ dài theo **byte**, **điểm mã Unicode** và **ký tự người dùng nhìn thấy**.
3. Tính bộ nhớ lưu trữ và độ phức tạp của việc lấy độ dài, duyệt, nối, sao chép hoặc so sánh theo từng quy ước.
4. Chỉ ra vì sao dãy bit thuần túy không thể dùng một bit `0` hoặc `1` làm sentinel nếu cho phép cả hai giá trị xuất hiện tùy ý trong dữ liệu.
5. Đọc và viết bộ đệm nhị phân theo `pointer + length`, tiền tố độ dài hoặc giao thức phân cách có escape.
6. Áp dụng giới hạn độ dài và kiểm tra biên để tránh đọc vượt vùng nhớ, cắt cụt dữ liệu hoặc tin vào trường độ dài không hợp lệ.

## 2. Bài toán cốt lõi: nhận biết nơi dữ liệu kết thúc

Một **dãy (sequence)** là tập phần tử có thứ tự: dãy byte, dãy bit hoặc các phần tử văn bản. Để thuật toán duyệt đúng số phần tử, biểu diễn của dãy phải xác định được **ranh giới**.

Hãy hình dung một bộ đệm 8 byte nhưng chỉ có 5 byte đầu là dữ liệu hợp lệ:

```text
chỉ số byte:     0    1    2    3    4    5    6    7
               ┌────┬────┬────┬────┬────┬────┬────┐
bộ đệm:        │ A  │ B  │ C  │ D  │ E  │ ?? │ ?? │ ?? │
               └────┴────┴────┴────┴────┴────┴────┘
                 └──── 5 byte dữ liệu ────┘
```

Không thể chỉ nhìn dung lượng `8` để kết luận dữ liệu có tám phần tử. **Dung lượng cấp phát (capacity)** khác với **độ dài logic (length)**. Cần một quy tắc để biết dãy kết thúc tại đâu.

Hai quy tắc chính:

- **Sentinel-terminated:** đặt giá trị đặc biệt `S` sau phần tử cuối. Khi đọc từ đầu, thuật toán dừng ở lần gặp `S` đầu tiên.
- **Explicit-length:** lưu `n` ở trường riêng và xem đúng `n` phần tử đầu là dữ liệu; giá trị của từng phần tử không cần mang ý nghĩa kết thúc.

Một quy tắc khác là **độ dài cố định theo giao thức**, ví dụ bản ghi luôn chứa 16 byte; đây là trường hợp biết độ dài từ đặc tả bên ngoài, không cần dấu kết thúc hay trường độ dài trong từng bản ghi.

## 3. Biểu diễn bằng ký hiệu canh gác

**Sentinel** là giá trị được dành riêng để báo hết một dãy. Ví dụ điển hình là chuỗi C dùng byte **NUL = `0x00`**, thường viết là `'\0'`. Nếu dữ liệu văn bản là `"CAT"`, bộ nhớ chứa:

```text
chỉ số:            0       1       2       3
               ┌───────┬───────┬───────┬───────┐
byte:          │ 0x43  │ 0x41  │ 0x54  │ 0x00  │
               └───────┴───────┴───────┴───────┘
ký hiệu:          C       A       T       \0
                 └ 3 byte ┘     └ sentinel ┘
```

**Độ dài logic bằng 3**; số byte vùng nhớ tối thiểu để lưu chuỗi này bằng **4**. Khi dùng hàm `strlen` trên một chuỗi C hợp lệ, hàm đếm các byte **trước NUL đầu tiên**, không tính byte NUL kết thúc.

### Bất biến của biểu diễn sentinel

Nếu bộ đệm có sức chứa `C` và chuỗi dài `n` byte, cần:

\[
0 \le n < C,\qquad \text{data}[n]=S,
\]

và mọi vị trí `0 ≤ i < n` **không chứa sentinel `S`** nếu quy ước hiểu rằng sentinel đầu tiên là điểm kết thúc. Phần sau sentinel, nếu có, không thuộc dãy theo cách diễn giải này.

Từ đó phát sinh điều kiện bắt buộc: **sentinel phải được loại khỏi miền dữ liệu hợp lệ, hoặc mọi lần xuất hiện của nó trong dữ liệu phải được mã hóa/escape**. Nếu một giá trị vừa được phép xuất hiện trong dữ liệu, vừa được hiểu là dấu kết thúc mà không có cơ chế phân biệt, biểu diễn trở nên mơ hồ.

### NUL khác với ký tự số 0

- `'\0'` trong C là ký tự có giá trị số **0**, thường biểu diễn bằng byte `0x00`.
- `'0'` là ký tự số không; trong ASCII/UTF-8, byte của nó là **`0x30`**.
- `"0"` là chuỗi gồm một byte `0x30` và một byte `0x00` kết thúc.

Do đó, ký tự `'0'` thông thường **không** kết thúc một C string.

## 4. Biểu diễn bằng độ dài tường minh

Thay vì dành riêng một giá trị, ta lưu **độ dài `n`** ở metadata. Có hai dạng thường gặp:

1. **`pointer + length` / slice / view:** một cặp gồm địa chỉ bắt đầu và số phần tử hợp lệ. Metadata có thể nằm ngoài bộ đệm.
2. **Length-prefixed record:** một trường độ dài được ghi ngay trước payload trong bản ghi hoặc gói tin.

Ví dụ ba byte `41 00 42` (theo hệ thập lục phân):

```text
Trường độ dài nằm cạnh dữ liệu:
        length = 3           payload (3 byte)
       ┌──────────┐      ┌──────┬──────┬──────┐
       │    3     │  +   │ 0x41 │ 0x00 │ 0x42 │
       └──────────┘      └──────┴──────┴──────┘
                              A    NUL    B

Diễn giải: byte NUL ở giữa vẫn là dữ liệu hợp lệ.
```

Một bất biến thường dùng:

\[
0 \le \text{length} \le \text{capacity}.
\]

Với bộ đệm dài `C` và metadata `n`, thao tác đọc `data[i]` cần kiểm tra `0 ≤ i < n`. Không cần tìm dấu kết thúc trong payload. Ngay cả dãy rỗng (`n = 0`) cũng có thể biểu diễn rõ ràng, với điều kiện API chấp nhận con trỏ rỗng hoặc bộ đệm trống theo quy tắc của nó.

**Độ dài luôn phải có đơn vị.** Đối với chuỗi UTF-8 hoặc dữ liệu nhị phân, trường độ dài thường chỉ **số byte**. Đối với bộ bit đóng gói, có thể lưu **số bit**, khác với số byte của vùng chứa. Đối với một cấu trúc gồm nhiều đối tượng, trường length có thể chỉ **số phần tử**.

## 5. So sánh trực tiếp hai quy ước

| Tiêu chí | Ký hiệu canh gác | Độ dài tường minh |
|---|---|---|
| Ranh giới dãy | Gặp sentinel đầu tiên | Đọc đúng `n` phần tử |
| Metadata tối thiểu | Một ô/chỗ cho dấu kết thúc; vị trí cuối được xác định khi quét | Trường độ dài hoặc cặp `pointer + length` |
| Giá trị payload hợp lệ | Không được trùng sentinel nếu chưa escape | Có thể chứa mọi giá trị của loại phần tử |
| Lấy độ dài khi **chỉ biết con trỏ đầu** | Thường `O(n)` vì phải tìm sentinel | `O(1)` nếu trường độ dài đã sẵn có |
| Duyệt đủ dãy | `O(n)`, kiểm tra sentinel mỗi bước | `O(n)`, dùng số lần lặp đã biết |
| Ghép thêm ở cuối | Có thể phải quét đến sentinel: `O(n)` | Biết offset cuối: `O(1)` để xác định vị trí |
| Gửi qua kênh truyền | Có thể đọc đến dấu phân cách | Cần gửi hoặc biết độ dài trước khi đọc payload |
| Rủi ro chính | Thiếu sentinel; sentinel nằm giữa payload | Trường length sai, quá lớn hoặc không khớp bộ đệm |
| Dữ liệu nhị phân tùy ý | Cần escape hoặc giao thức khác | Biểu diễn trực tiếp dễ hơn |

Những chi phí `O(1)` ở bảng **chỉ liên quan đến xác định độ dài hoặc vị trí**, chưa tính sao chép dữ liệu, mở rộng bộ đệm hay cấp phát. Nếu đã lưu sẵn con trỏ đến cuối chuỗi sentinel, việc nối có thể tránh lần quét `O(n)`; khi đó cấu trúc đã có thêm metadata tương đương một dạng ghi nhớ vị trí/độ dài.

### Bộ nhớ có thật sự ít hơn không?

Giả sử payload gồm `n` byte và sentinel chiếm một byte, biểu diễn sentinel cơ bản cần ít nhất **`n + 1` byte**. Nếu dùng length-prefixed với trường dài `b` byte, bản ghi cần **`b + n` byte** (chưa tính căn chỉnh, cấp phát hoặc dung lượng dự phòng).

Tuy nhiên, so sánh `1` với `b` không phản ánh đầy đủ trường hợp metadata nằm trong một đối tượng, một cặp con trỏ/độ dài hay một mảng đã có `size` và `capacity`. Nhiều thư viện lưu **cả độ dài lẫn dấu NUL** để hỗ trợ thao tác nhanh và tương thích C. Hãy phân tích **biểu diễn cụ thể** thay vì giả định mọi chuỗi có một layout cố định.

## 6. Độ phức tạp các thao tác

Đặt `n` là độ dài dãy và giả định mỗi phần tử có kích thước cố định, phép kiểm tra/so sánh một phần tử có chi phí `O(1)`.

| Thao tác | Sentinel khi chỉ có con trỏ đầu | Explicit length |
|---|---|---|
| Lấy độ dài | `O(n)` | `O(1)` |
| Tìm kiếm một phần tử hoặc mẫu ngắn | Thường quét `O(n)` | Thường quét `O(n)` nếu không có chỉ mục |
| So sánh hai dãy độ dài `n` và `m` | Tối đa `O(\min(n,m)+1)` phép kiểm tra để xác định khác nhau hoặc dừng | Tối đa `O(\min(n,m))` so sánh dữ liệu, cộng kiểm tra độ dài |
| Sao chép toàn bộ `n` phần tử | `\Theta(n)` | `\Theta(n)` |
| Tìm vị trí nối vào cuối | `O(n)` nếu phải tìm sentinel | `O(1)` nếu length sẵn có |
| Nối `m` phần tử khi đã có đủ sức chứa | `O(n+m)` nếu phải quét tìm cuối trước | `O(m)` để chép dữ liệu mới |
| Truy cập phần tử thứ `i` đã biết và hợp lệ | `O(1)` với dãy lưu liên tiếp | `O(1)` với dãy lưu liên tiếp |

**Chi phí kiểm tra hợp lệ của `i`** cần tách riêng: với sentinel và chỉ con trỏ đầu, để chứng minh `i` nằm **trước sentinel** có thể phải quét đến `i` hoặc đến sentinel; truy cập trực tiếp khi chưa biết giới hạn có nguy cơ đọc vượt vùng nhớ. Với explicit length, có thể so sánh `i < n` trong `O(1)`.

Việc cộng hai chuỗi nhiều lần cũng phụ thuộc chiến lược bộ nhớ. Nếu mỗi lần nối lại cấp phát và sao chép toàn bộ kết quả cũ, tổng công việc có thể tăng thành `O(n^2)`. Sử dụng bộ đệm có `capacity` và tăng dung lượng theo cấp số nhân giúp giảm chi phí cấp phát lại, bất kể đang lưu độ dài bằng cách nào.

## 7. Ví dụ C: chuỗi kết thúc NUL và vùng byte tùy ý

Trong C, thư viện chuẩn cung cấp các hàm chuỗi như `strlen` và `strcmp` cho **chuỗi kết thúc bằng NUL**. Chúng không nhận riêng độ dài và dựa vào việc gặp byte NUL hợp lệ. Ngược lại, các thao tác như `memcpy`, `memcmp` và `fwrite` nhận **độ dài byte rõ ràng**; lập trình viên phải cung cấp đúng số byte và vùng nhớ hợp lệ.

```c
#include <stdio.h>
#include <string.h>
#include <stddef.h>

typedef struct {
    const unsigned char *data;
    size_t length;
} ByteView;

size_t count_zero_bytes(ByteView view) {
    size_t count = 0;
    for (size_t i = 0; i < view.length; ++i) {
        if (view.data[i] == 0) {
            ++count;
        }
    }
    return count;
}

int main(void) {
    const char text[] = "CAT";
    const unsigned char binary[] = { 'A', 0x00, 'B' };

    printf("sizeof(text) = %zu\n", sizeof text);   // 4: gồm NUL
    printf("strlen(text) = %zu\n", strlen(text));  // 3: không tính NUL

    ByteView view = { binary, sizeof binary };
    printf("binary bytes = %zu\n", view.length);  // 3
    printf("zero bytes = %zu\n", count_zero_bytes(view)); // 1

    // Bộ đệm binary vẫn chứa byte 'B' sau số 0.
    printf("last = %c\n", view.data[2]);          // B
    return 0;
}
```

Nếu cố dùng `strlen((const char *)binary)` trên mảng ở ví dụ này, kết quả là **1**, vì byte thứ hai bằng `0`; `strlen` không nhận biết ba byte payload. Trong trường hợp mảng `binary` không hề chứa NUL trong vùng hợp lệ, dùng `strlen` để quét nó là **không an toàn**: hàm có thể tiếp tục đọc ra ngoài vùng đã cấp phát.

### Tìm NUL trong giới hạn đã biết

Khi nhận một vùng byte chỉ biết `capacity`, muốn tìm sentinel mà **không đọc ra ngoài vùng này**, có thể dùng `memchr`:

```c
#include <stdbool.h>
#include <stddef.h>
#include <string.h>

bool terminated_length(const char *buffer,
                       size_t capacity,
                       size_t *out_length) {
    // Tiền điều kiện: buffer trỏ tới capacity byte đọc được;
    // out_length là con trỏ hợp lệ.
    const char *end = memchr(buffer, '\0', capacity);
    if (end == NULL) {
        return false;  // Không có terminator trong vùng cho phép.
    }
    *out_length = (size_t)(end - buffer);
    return true;
}
```

Hàm trả về `false` khi không tìm thấy NUL trong phạm vi hợp lệ thay vì tiếp tục quét vô giới hạn. Đây là **quét có giới hạn (bounded scan)**, có độ phức tạp trường hợp xấu `O(capacity)`. Hàm giả định `buffer` là vùng nhớ thực sự đọc được với kích thước đã cung cấp; bản thân `memchr` không thể xác minh rằng con trỏ từ bên ngoài là hợp lệ.

## 8. Ký hiệu canh gác không phải một giá trị dữ liệu thông thường

Giả sử dữ liệu là dãy byte tùy ý:

```text
payload: 0x41 0x00 0x42   (3 byte)
           A    0    B
```

Nếu `0x00` được dùng làm sentinel, bộ giải mã dừng sau `0x41` và không thể biết `0x42` là phần tiếp theo. Đây **không phải lỗi của dữ liệu**; nó là sự không tương thích của **quy ước biểu diễn** với miền dữ liệu.

Có ba hướng thiết kế:

1. **Cấm sentinel xuất hiện trong payload.** Phù hợp nếu miền dữ liệu vốn loại trừ giá trị đó.
2. **Escape/biến đổi payload.** Khi gặp byte dành riêng, mã hóa bằng một chuỗi khác có thể phân biệt; bộ giải mã phải khôi phục lại giá trị ban đầu.
3. **Lưu độ dài tường minh.** Không cần dành riêng một giá trị payload cho điểm kết thúc; phải xác thực trường độ dài.

Ví dụ giao thức dùng ký tự xuống dòng làm dấu kết thúc một bản ghi văn bản phải có quy tắc nếu nội dung bản ghi cũng chứa xuống dòng: cấm, escape, trích dẫn, hoặc cho phép dữ liệu ở dạng khác. Các kỹ thuật như **byte stuffing**, **bit stuffing** hay **COBS** giải quyết bài toán phân cách trong những giao thức tương ứng; bản thân chúng cũng có chi phí mã hóa/giải mã và overhead.

### Vì sao thêm một terminator không “mở rộng” được tập byte hợp lệ?

Một byte có 256 giá trị từ `0x00` đến `0xFF`. Nếu **mọi** giá trị đều có thể xuất hiện trong payload, không còn giá trị byte nào chưa được dùng để làm sentinel. Muốn vừa lưu mọi byte vừa phân cách bằng dấu đặc biệt, phải dùng thêm metadata hoặc quy tắc mã hóa (ví dụ escape) khiến dữ liệu được truyền có thể dài hơn dữ liệu gốc.

Nếu chỉ cần lưu dãy văn bản mà dữ liệu được đảm bảo không có NUL, quy ước NUL-terminated vẫn có thể hoàn toàn hợp lý. Lựa chọn phụ thuộc **miền dữ liệu hợp lệ**, không chỉ sở thích thiết kế.

## 9. Dãy bit: tại sao lưu độ dài đặc biệt quan trọng?

Một **bit** chỉ có hai giá trị `0` và `1`. Dãy bit bất kỳ có thể chứa cả hai giá trị ở mọi vị trí, kể cả cuối dãy.

Giả sử người gửi muốn truyền:

```text
dãy A = 1
dãy B = 10
dãy C = 100
```

Nếu chọn bit `0` làm sentinel, dãy B và C đều có bit `0` là **dữ liệu hợp lệ**, vì vậy bộ nhận không phân biệt được “bit 0 của payload” và “kết thúc”. Nếu chọn `1`, vấn đề tương tự với dãy chứa `1`. **Không tồn tại một giá trị bit đơn lẻ nằm ngoài tập dữ liệu `{0,1}`**.

Để biểu diễn dãy bit tùy ý, ta có thể:

- Lưu **số bit hợp lệ `n`** bên cạnh bộ đệm chứa các byte đóng gói.
- Dùng **độ dài cố định** đã thống nhất từ trước.
- Dùng cơ chế framing có **dấu phân cách nhiều bit**, kết hợp **bit stuffing hoặc escape** để dấu đó không xuất hiện ngoài ý muốn trong payload đã mã hóa.

Chỉ đặt một hoặc nhiều bit `0` ở cuối để “đệm cho đủ byte” **không phải là một cách tự xác định độ dài** khi payload thật có thể kết thúc bằng các bit `0`.

### Đóng gói 10 bit vào 2 byte

Giả sử dãy bit logic có độ dài `n = 10`:

```text
payload 10 bit:       1 0 1 1 0 0 1 0  1 1
byte 0:             [1 0 1 1 0 0 1 0] = 0xB2
byte 1:             [1 1 0 0 0 0 0 0] = 0xC0
                         └── 6 bit padding ──┘

buffer = B2 C0, bit_length = 10
```

Số byte cần cấp phát là:

\[
\boxed{\text{byte_count}=\left\lceil\frac{n}{8}\right\rceil}.
\]

Khi `n = 10`, số byte là `2`; có `16 - 10 = 6` bit không thuộc payload. Nếu không lưu độ dài `10` hoặc không có quy ước khác xác định nó, người đọc không thể biết sáu bit `0` sau cùng chỉ là padding.

## 10. Ví dụ Python: đóng gói bit và lưu bit_length

Đoạn mã dưới đây quy ước **bit đầu tiên nằm ở vị trí có trọng số cao nhất (MSB-first)** trong mỗi byte. Thứ tự này phải được cả người ghi và người đọc thống nhất.

```python
def pack_bits(bit_string):
    if any(bit not in "01" for bit in bit_string):
        raise ValueError("Dãy chỉ được chứa ký tự '0' và '1'")

    bit_length = len(bit_string)
    buffer = bytearray((bit_length + 7) // 8)

    for i, bit in enumerate(bit_string):
        if bit == "1":
            buffer[i // 8] |= 1 << (7 - (i % 8))

    return bytes(buffer), bit_length


def unpack_bits(buffer, bit_length):
    if not (0 <= bit_length <= 8 * len(buffer)):
        raise ValueError("Độ dài bit không hợp lệ")

    return "".join(
        "1" if buffer[i // 8] & (1 << (7 - (i % 8))) else "0"
        for i in range(bit_length)
    )


packed, count = pack_bits("1011001011")
print(packed.hex(), count)          # b2c0 10
print(unpack_bits(packed, count))    # 1011001011

empty, empty_length = pack_bits("")
print(empty, empty_length)          # b'' 0
```

Khi biết `bit_length`, truy cập bit thứ `i` cần:

1. Kiểm tra `0 ≤ i < bit_length`.
2. Tìm byte tương ứng tại `i // 8`.
3. Lấy bit có vị trí `7 - (i % 8)` theo quy ước MSB-first.

Trong mô hình số nguyên có kích thước máy, các bước này có chi phí `O(1)`. Đóng gói hoặc giải nén tất cả `n` bit lần lượt thực hiện `\Theta(n)` thao tác bit. Nếu phải chuyển toàn bộ bit thành chuỗi ký tự `'0'`/`'1'`, kết quả có `n` ký tự nên tốn thêm bộ nhớ `\Theta(n)`; bộ đệm bit đóng gói chỉ cần khoảng `n/8` byte, cộng metadata.

**Bất biến:** mọi bit từ vị trí `0` đến `bit_length - 1` là payload; các bit còn lại trong byte cuối không được tự động xem là dữ liệu. Bài này chọn điền padding bằng `0` để đầu ra dễ tái tạo, nhưng một giao thức khác có thể quy định giá trị padding khác hoặc không yêu cầu nội dung cụ thể.

## 11. Độ dài theo byte khác độ dài ký tự

Khi làm việc với **chuỗi văn bản**, một từ “độ dài” có thể chỉ nhiều đại lượng:

| Đơn vị | Đếm gì? | Ví dụ liên quan |
|---|---|---|
| **Byte** | Số byte của vùng dữ liệu được mã hóa | `strlen` đếm byte trước NUL trong chuỗi C |
| **Code unit** | Đơn vị lưu trữ của một dạng mã hóa như UTF-16 | `String.length` của Java đếm đơn vị mã UTF-16 |
| **Unicode code point** | Một giá trị vô hướng/mã Unicode | `len` của chuỗi `str` trong Python thường được hiểu là số code point |
| **Grapheme cluster** | Cụm ký tự mà người dùng thường nhìn như một ký tự | Một chữ có dấu tổ hợp có thể gồm nhiều code point |

Ví dụ chuỗi văn bản `"é"` có thể được biểu diễn theo hai cách Unicode:

- Ký tự dựng sẵn `U+00E9`: một code point, mã hóa UTF-8 thành **2 byte**.
- Chữ `e` (U+0065) cộng dấu sắc tổ hợp (U+0301): hai code point, mã hóa UTF-8 thành **3 byte**, nhưng thường hiển thị như một ký tự người dùng.

Với C string dùng UTF-8, `strlen` đếm **byte trước NUL**, không đếm code point hay grapheme cluster. Một dãy UTF-8 hợp lệ có thể dùng NUL làm ký hiệu kết thúc nếu dữ liệu không cho phép code point U+0000 xuất hiện như một phần của chuỗi cần giữ; nhưng khái niệm “chuỗi văn bản có độ dài `n`” phải luôn nói rõ `n` là byte hay đơn vị nào.

### Đối chiếu một số hệ sinh thái

| API/kiểu dữ liệu | Cách biểu diễn/ràng buộc cần nhớ |
|---|---|
| C `char*` dùng như C string | Cần NUL trong vùng nhớ hợp lệ; `strlen` duyệt đến NUL, `O(n)` theo số byte |
| C++ `std::string` | Có `size()` và `length()` trả độ dài byte/ký tự `char` đã lưu trong `O(1)`; có thể chứa NUL bên trong; `c_str()` cung cấp dạng kết thúc NUL cho API C |
| Rust `&str` và `String` | Chứa UTF-8 hợp lệ; `len()` trả **số byte**, không phải số code point |
| Python `str` | Đối tượng văn bản Unicode; `len()` cho số code point, không nhất thiết số ký tự hiển thị |
| Python `bytes` | Dãy byte có độ dài riêng, có thể chứa `0x00` ở bất kỳ vị trí nào |
| Go `string` | Chuỗi byte bất biến; `len(s)` là số byte, số rune cần duyệt/giải mã riêng |

C++ `std::string` là ví dụ **kết hợp** hai ý tưởng: đối tượng biết độ dài nên lấy `size()` nhanh, nhưng vẫn có ký hiệu NUL sau nội dung để tương tác với nhiều API C. Nếu dữ liệu chứa NUL ở giữa, `size()` vẫn tính các byte phía sau, còn hàm C chỉ đọc đến NUL đầu tiên. Đừng dùng `strlen(s.c_str())` thay cho `s.size()` khi cần bảo toàn dữ liệu có NUL bên trong.

## 12. Gói tin và bản ghi: tiền tố độ dài so với dấu phân cách

Giả sử gửi nhiều bản ghi qua một **luồng byte**. Luồng chỉ đảm bảo thứ tự byte; bên nhận phải có **quy tắc phân khung (framing)** để biết bản ghi nào kết thúc.

Hai cách tổ chức đơn giản:

```text
Length-prefixed:
[len=3][A][0][B] [len=2][C][D]
   │    └ 3 byte ┘   │    └ 2 byte ┘
   └── đọc trường độ dài trước, rồi đọc đúng payload

Sentinel-delimited:
[A][B][DELIM] [C][D][DELIM]
         │              │
         └ dấu kết thúc └ dấu kết thúc
```

Với **length-prefix**, bộ nhận thường cần đọc đủ số byte của trường độ dài rồi mới biết bao nhiêu byte payload phải đọc. Với **delimiter**, bộ nhận quét đến dấu phân cách đã chọn, nhưng phải có quy tắc khi dấu ấy cũng xuất hiện trong dữ liệu.

**Luồng có thể trả dữ liệu theo từng mảnh.** Một lần `read` không nhất thiết nhận đủ toàn bộ header hoặc payload. Khi triển khai trên socket hoặc pipe, chương trình phải tích lũy dữ liệu cho đến khi có đủ byte theo giao thức, đồng thời giới hạn kích thước bản ghi để tránh dùng tài nguyên quá mức.

### Ví dụ Python: bản ghi có tiền tố độ dài 4 byte

Mẫu dưới đây định nghĩa định dạng: **4 byte số nguyên không dấu theo thứ tự byte lớn trước (big-endian)**, theo sau là đúng từng ấy byte payload. Nó xử lý **một frame hoàn chỉnh** đã nằm trong `bytes`, không tự thực hiện đọc từ socket.

```python
import struct

MAX_PAYLOAD = 1_000_000


def encode_frame(payload: bytes) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("Payload vượt giới hạn")
    return struct.pack(">I", len(payload)) + payload


def decode_frame(frame: bytes) -> bytes:
    if len(frame) < 4:
        raise ValueError("Thiếu trường độ dài 4 byte")

    payload_length = struct.unpack(">I", frame[:4])[0]
    if payload_length > MAX_PAYLOAD:
        raise ValueError("Độ dài payload vượt giới hạn")
    if payload_length != len(frame) - 4:
        raise ValueError("Độ dài không khớp kích thước frame")

    return frame[4:]


raw = b"A\x00B"
frame = encode_frame(raw)
print(frame.hex())            # 00000003410042
print(decode_frame(frame))    # b'A\x00B'
```

Trường độ dài là dữ liệu từ nguồn ngoài nên phải **kiểm tra độ hợp lệ trước khi cấp phát hoặc đọc lượng lớn**. Trong ngôn ngữ số nguyên cố định, còn phải kiểm tra tràn khi tính `header_length + payload_length` hoặc `element_count × element_size`. Nếu bản ghi cho phép nhiều frame nối tiếp, bộ giải mã luồng phải giữ phần byte dư lại làm đầu frame kế tiếp thay vì coi đó luôn là dữ liệu lỗi.

### Ký hiệu phân cách và escape

Một định dạng có delimiter có thể chọn `0x00` làm dấu kết thúc bản ghi nếu payload đã được **biến đổi sao cho byte `0x00` không xuất hiện trong phần mã hóa**. Bộ giải mã sẽ đảo phép biến đổi để khôi phục payload gốc. Đây là ý tưởng của một số kỹ thuật byte stuffing như COBS.

Khi dùng escaping, cần đặc tả rõ: byte escape là gì, sau escape có những giá trị hợp lệ nào, xử lý escape còn dang dở ra sao, giới hạn kích thước mã hóa và payload là bao nhiêu. **Sentinel + escape** có thể biểu diễn dữ liệu nhị phân tùy ý, nhưng trả thêm chi phí chuyển đổi và dung lượng mã hóa. **Explicit length** cũng không tự đảm bảo toàn vẹn: thiếu byte, length giả hoặc cắt frame giữa chừng vẫn phải được xử lý.

## 13. Lỗi thường gặp và quy tắc an toàn

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Đọc vượt cuối bộ đệm với `strlen` | Không có NUL trong vùng nhớ đọc được | Duy trì bất biến NUL-terminated; khi độ dài vùng đã biết, dùng quét có giới hạn |
| Cắt cụt dữ liệu nhị phân | Truyền byte `0x00` qua API hiểu nó là terminator | Dùng API `pointer + length`, hoặc giao thức escape rõ ràng |
| Nhầm `'0'` với `'\0'` | Không phân biệt ký tự số không và byte NUL | Kiểm tra byte `0x30` so với `0x00` |
| Lưu length nhưng quên capacity | Length có thể lớn hơn vùng cấp phát | Bảo đảm `0 ≤ length ≤ capacity`; kiểm tra trước khi truy cập |
| Tin length từ đầu vào mạng | Có thể đọc/cấp phát quá lớn hoặc tràn số | Đặt giới hạn, kiểm tra cộng/nhân, xác thực frame đủ byte |
| Đếm nhầm ký tự Unicode | Byte, code point và grapheme không tương đương | Nêu rõ đơn vị độ dài; dùng bộ giải mã/thuật toán Unicode phù hợp |
| Hiểu padding bit thành payload | Không biết độ dài bit chính xác | Lưu `bit_length` hoặc framing xác định số bit hữu ích |
| So sánh nhầm hai dãy có NUL | `strcmp` dừng ở NUL đầu tiên | Dùng so sánh theo length và nội dung, kiểm tra cả hai length |
| Dùng dấu phân cách nhưng không escape | Dấu xuất hiện ngay trong dữ liệu | Cấm giá trị đó, escape hoặc chọn length-prefix |
| Con trỏ đúng nhưng đã hết vòng đời | Vùng nhớ bị giải phóng/đổi vị trí | Theo dõi ownership, lifetime và hiệu lực của tham chiếu |

### Lưu ý khi kiểm tra đầu vào văn bản

Không nên **kiểm tra một đường dẫn/tên/ID dưới dạng dãy byte có độ dài riêng**, rồi **đưa nguyên bộ đệm** sang API hiểu là C string, nếu bộ đệm có thể chứa NUL bên trong. Hai API có thể nhìn thấy **hai chuỗi khác nhau**. Ví dụ bộ kiểm tra xét đủ `b"safe\x00extra"` trong khi API C chỉ thấy `"safe"`. Quy tắc an toàn là **thống nhất định dạng và cách hiểu độ dài giữa các lớp**, đồng thời từ chối hoặc mã hóa các giá trị không hợp lệ trước khi chuyển đổi.

## 14. Chọn cách biểu diễn trong bài toán thực tế

Khi thiết kế một kiểu chuỗi/bộ đệm, trả lời theo thứ tự:

**Bước 1 — Dữ liệu có thể chứa mọi giá trị không?** Nếu payload là byte/bit tùy ý, việc dành riêng `0` hoặc `1` làm dấu kết thúc không phù hợp nếu chưa có escaping. Nếu miền dữ liệu đã loại trừ sentinel, phương án sentinel có thể đơn giản.

**Bước 2 — Người đọc có cần biết độ dài nhanh không?** Nếu thường xuyên hỏi `length`, cắt lát theo chỉ số, kiểm tra biên hoặc nối nhiều lần, lưu độ dài sẵn giúp tránh quét toàn dãy. Nếu chỉ cần đọc tuần tự đến dấu cuối, sentinel có thể đủ.

**Bước 3 — Dãy được lưu ở đâu?** Một C string ở bộ nhớ trong, bản ghi độ dài cố định, gói tin có length-prefix và luồng delimiter là những hợp đồng biểu diễn khác nhau. Đừng coi chúng tương đương chỉ vì cùng chứa chữ cái.

**Bước 4 — Chi phí bộ nhớ có đáng kể không?** Với hàng triệu chuỗi rất ngắn, overhead metadata, con trỏ, căn chỉnh và bộ cấp phát có thể lớn hơn bản thân payload. Với một bộ đệm lớn, một trường độ dài thêm vài byte thường không phải yếu tố chi phối.

**Bước 5 — Độ dài theo đơn vị gì?** Byte, bit, code unit, code point và grapheme có ý nghĩa khác nhau. Khi truyền dữ liệu, phải cố định quy ước mã hóa và thứ tự bit/byte nếu cần.

**Bước 6 — Kiểm tra lỗi ở biên giới giao tiếp.** Xác nhận sentinel xuất hiện trước khi hết vùng nhớ, hoặc length nằm trong giới hạn cho phép, payload đủ byte, không tràn số và không còn tham chiếu đã mất hiệu lực.

### Một vài lựa chọn thường hợp lý

| Bài toán | Biểu diễn đề xuất | Lý do |
|---|---|---|
| Truyền chuỗi sang API C yêu cầu `const char *` | C string có NUL hợp lệ | Phù hợp hợp đồng API; phải bảo đảm không có NUL giữa nội dung cần giữ |
| Xử lý ảnh, file nhị phân, dữ liệu nén | Byte buffer + byte length | Mọi giá trị byte, kể cả `0x00`, đều có thể là payload |
| Dãy bit nén, bitmap có số bit không chia hết cho 8 | Byte buffer + `bit_length` | Xác định rõ số bit hữu ích và padding |
| Bản ghi trên socket | Length-prefix có giới hạn hoặc delimiter + escape | Xác định ranh giới frame và xử lý truyền từng phần |
| Chuỗi thường xuyên hỏi kích thước và nối | Kiểu chuỗi lưu `size`/`capacity` | Truy cập độ dài nhanh, hỗ trợ tăng dung lượng có kiểm soát |
| Dữ liệu theo bản ghi cố định 16 byte | Độ dài cố định từ đặc tả | Không cần metadata độ dài trên từng bản ghi nếu hợp đồng rõ |

Một biểu diễn **lai (hybrid)** có thể là lựa chọn tốt: giữ `length` và `capacity` để thao tác nhanh, đồng thời duy trì NUL ở cuối để tương tác với API C. Cái giá là thêm metadata và bất biến phải bảo toàn sau mọi thao tác cập nhật. Không có phương án nào thắng ở mọi mặt.

## 15. Bài tập vận dụng

**Bài 1 — C string.** Vùng nhớ chứa bốn byte `0x41, 0x00, 0x42, 0x00`. Nếu xem từ byte đầu là C string hợp lệ, `strlen` trả bao nhiêu? Nếu xem là một bộ đệm nhị phân dài bốn byte thì có bao nhiêu byte payload?

**Gợi ý:** `strlen` trả **1** vì dừng ở `0x00` đầu tiên. Nếu người gọi xác định length bằng **4**, cả bốn byte là payload theo quy ước bộ đệm nhị phân.

**Bài 2 — Bộ nhớ lưu chuỗi.** Cần lưu `n = 100` byte không chứa NUL. Biểu diễn NUL-terminated tối thiểu cần bao nhiêu byte? Nếu dùng tiền tố độ dài 4 byte theo giao thức và không lưu terminator, bản ghi cần bao nhiêu byte?

**Gợi ý:** `100 + 1 = 101` byte với NUL; `4 + 100 = 104` byte với length-prefix 4 byte, chưa tính overhead bên ngoài.

**Bài 3 — Chi phí nối.** Một C string có `n` byte, chỉ biết con trỏ đầu và còn đủ chỗ. Muốn nối thêm `m` byte, phải làm công việc gì? Nếu đối tượng đã lưu `length = n` thì có thể tránh bước nào?

**Gợi ý:** Cần tìm NUL ở cuối (`O(n)`), rồi ghi `m` byte và NUL mới (`O(m)`). Có length lưu sẵn, biết ngay vị trí `n` nên bỏ được phép quét `O(n)`; vẫn phải sao chép `m` byte.

**Bài 4 — Dãy bit.** Dãy `1011001011` có bao nhiêu bit và cần bao nhiêu byte khi đóng gói? Nếu điền 0 ở các bit chưa dùng trong byte cuối, ghi hai byte dưới dạng hex. Có thể bỏ `bit_length` được không?

**Gợi ý:** `10` bit, `ceil(10/8)=2` byte, dữ liệu `B2 C0`; có sáu bit padding. Nếu không có thỏa thuận khác về độ dài, không thể tự suy ra payload có 10 bit từ hai byte đó.

**Bài 5 — Framing.** Gói tin bắt đầu bằng bốn byte `00 00 00 03` (big-endian) rồi theo sau `41 00 42`. Payload dài bao nhiêu? Byte `00` ở giữa có làm kết thúc gói không?

**Gợi ý:** Trường độ dài cho biết có **3 byte** payload; NUL ở giữa chỉ là dữ liệu. Gói đầy đủ dài `4 + 3 = 7` byte.

**Bài 6 — An toàn.** Hàm C nhận `char *` và gọi `strlen`; phía gọi chỉ bảo đảm một vùng 512 byte có dữ liệu bất kỳ. Có thể gọi trực tiếp không? Làm sao sửa hợp đồng API?

**Gợi ý:** Không thể mặc định 512 byte đó có NUL hợp lệ. Nên truyền kèm length, hoặc tìm NUL bằng phép quét giới hạn trong 512 byte và xử lý lỗi nếu không thấy sentinel.

**Bài 7 — Unicode.** Vì sao một chuỗi nhìn thấy hai ký tự trên màn hình có thể chiếm nhiều hơn hai byte UTF-8? `strlen`, `len` của Python và số grapheme có nhất thiết bằng nhau không?

**Gợi ý:** Unicode có nhiều code point cần nhiều byte UTF-8, đồng thời một grapheme có thể gồm nhiều code point. Ba phép đếm có đơn vị khác nhau, nên không nhất thiết bằng nhau.

## 16. Tổng kết

**Ký hiệu canh gác** báo kết thúc bằng một giá trị đặc biệt xuất hiện sau dữ liệu. Cách này đơn giản cho những miền dữ liệu không chứa sentinel, nhưng việc lấy độ dài thường phải quét `O(n)` và thiếu sentinel có thể gây đọc ngoài vùng nhớ. **Lưu độ dài tường minh** cho phép chứa mọi giá trị dữ liệu và lấy độ dài trong `O(1)` khi metadata có sẵn, đổi lại phải lưu/duy trì length chính xác và kiểm tra mọi phép truy cập theo giới hạn thực tế.

Với **dãy bit tùy ý**, không thể chọn một trong hai giá trị `0` hay `1` làm sentinel mà không có cơ chế escape hoặc framing; cần lưu số bit hữu ích hay quy ước độ dài từ bên ngoài. Với **chuỗi văn bản**, còn phải làm rõ byte, code point hay grapheme là đơn vị của “độ dài”. Trong truyền tin, một trường length không loại bỏ yêu cầu kiểm tra kích thước và đọc đủ byte; một delimiter cũng không loại bỏ yêu cầu escape và kiểm tra biên.

Khi chọn biểu diễn chuỗi và dãy bit, hãy bắt đầu từ **miền giá trị hợp lệ, thao tác thường xuyên, yêu cầu hiệu năng, giới hạn bộ nhớ và hợp đồng an toàn**. Một cấu trúc dữ liệu tốt phải giữ nhất quán **ranh giới dữ liệu và bất biến biểu diễn**, để thuật toán đọc đúng phần tử, không bỏ sót dữ liệu và không vượt quá tài nguyên được cấp phát.
