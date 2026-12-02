# Khảo sát tràn số, sai số dấu phẩy động và mã hóa Unicode

Một chương trình có thể **không báo lỗi cú pháp, vẫn chạy bình thường, nhưng tạo ra dữ liệu sai**. Số nguyên vượt phạm vi biểu diễn có thể đổi thành giá trị khác; phép cộng thập phân đơn giản có thể không cho kết quả đúng tuyệt đối; hai chuỗi nhìn giống nhau có thể có các byte và mã Unicode khác nhau. Những tình huống này đều bắt nguồn từ cách máy tính **biểu diễn thông tin bằng bit**.

Trong chương **Thực hành nền tảng** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**, bài này khảo sát ba nhóm hiện tượng: **tràn số nguyên**, **sai số dấu phẩy động** và **mã hóa Unicode**. Người học sẽ tự dự đoán kết quả, chạy thí nghiệm nhỏ, giải thích bằng mô hình biểu diễn dữ liệu, rồi chọn cách xử lý phù hợp với thuật toán, hệ điều hành, tệp, mạng và cơ sở dữ liệu.

Các mã mẫu dùng **Python 3** và chỉ dùng thư viện chuẩn. Kết quả được nêu theo ngữ nghĩa Python 3; khi so sánh với C, Java hoặc JavaScript phải chú ý quy tắc kiểu dữ liệu của từng ngôn ngữ. Ký hiệu **`0b`**, **`0x`** lần lượt chỉ số nhị phân và thập lục phân; **`U+...`** chỉ mã điểm Unicode.

## 1. Mục tiêu và nguyên tắc khảo sát

Sau bài này, bạn cần làm được những việc sau:

1. Xác định phạm vi biểu diễn của số nguyên **có dấu** và **không dấu** với độ rộng bit cố định, dự đoán giá trị khi tính toán vượt phạm vi theo quy tắc đã cho.
2. Phân biệt tràn số ở kiểu số nguyên cố định với số nguyên `int` của Python; nhận ra chỗ cần kiểm tra giới hạn hoặc dùng kiểu số thích hợp.
3. Giải thích tại sao một số giá trị thập phân không biểu diễn chính xác bằng số dấu phẩy động nhị phân; phân biệt sai số biểu diễn, sai số làm tròn và mất độ chính xác trong phép tính.
4. Chọn cách so sánh số gần đúng, tính tổng và lưu giá trị tiền tệ tùy theo yêu cầu chính xác.
5. Phân biệt **ký tự nhìn thấy**, **mã điểm Unicode**, **đơn vị mã UTF-16** và **byte UTF-8**; giải thích vì sao độ dài chuỗi có thể khác nhau.
6. Thực hiện mã hóa/giải mã UTF-8, chuẩn hóa Unicode và thiết kế ca thử cho dữ liệu tiếng Việt.
7. Liên hệ lỗi biểu diễn với đầu vào từ tệp, JSON/API, cơ sở dữ liệu và kiểm thử phần mềm.

**Phương pháp xuyên suốt:** ghi **kết quả dự kiến trước khi chạy**, sau đó so sánh với kết quả thực thi và tìm nguyên nhân dựa trên biểu diễn bit hoặc quy tắc mã hóa. Không suy từ một hiện tượng trong Python rằng tất cả ngôn ngữ đều xử lý giống nhau.

## 2. Từ bit đến dữ liệu: cùng bit, nhiều cách hiểu

Một **bit** có hai trạng thái 0 và 1. Với **n bit**, ta có tối đa `2^n` mẫu bit khác nhau. Tuy nhiên, **mẫu bit tự nó không cho biết ý nghĩa**: cùng chuỗi `11111111` có thể là số không dấu 255, số có dấu −1 theo bù hai, hoặc một phần của dữ liệu nhị phân khác.

| Cách diễn giải | Câu hỏi quan trọng | Ví dụ |
|---|---|---|
| Số nguyên không dấu n bit | Phạm vi từ đâu đến đâu? | 8 bit: 0 đến 255 |
| Số nguyên có dấu n bit theo bù hai | Bit cao nhất ảnh hưởng dấu ra sao? | 8 bit: −128 đến 127 |
| Số dấu phẩy động | Bao nhiêu bit dành cho dấu, số mũ và phần trị? | binary64 thường dùng 64 bit |
| Dãy byte văn bản | Byte được giải mã theo bảng mã nào? | UTF-8 mã hóa `é` bằng hai byte |

Khi dữ liệu đi qua mạng hoặc được lưu vào tệp, chương trình cần thống nhất **kiểu số, độ rộng, thứ tự byte nếu có, bảng mã và quy tắc kiểm tra**. Nếu thiếu một trong các quy ước này, đọc đúng dữ liệu có thể trở thành đọc sai ý nghĩa.

## 3. Thí nghiệm A — Tràn số nguyên với 8 bit

### 3.1. Phạm vi biểu diễn

Với số nguyên **không dấu n bit**, phạm vi là:

\[
0 \le x \le 2^n - 1.
\]

Với số nguyên **có dấu n bit theo bù hai** (two's complement), phạm vi là:

\[
-2^{n-1} \le x \le 2^{n-1} - 1.
\]

Ví dụ n = 8:

| Kiểu biểu diễn | Giá trị nhỏ nhất | Giá trị lớn nhất | Số lượng giá trị |
|---|---:|---:|---:|
| Không dấu 8 bit | 0 | 255 | 256 |
| Có dấu 8 bit, bù hai | −128 | 127 | 256 |
| Không dấu 16 bit | 0 | 65.535 | 65.536 |
| Có dấu 16 bit, bù hai | −32.768 | 32.767 | 65.536 |

Chú ý: đây là các **phạm vi toán học của cách biểu diễn**, chưa quy định chương trình làm gì khi phép toán vượt phạm vi. Một số môi trường báo lỗi, một số kiểm tra rồi bão hòa ở giới hạn, một số dùng kết quả theo modulo, và có ngôn ngữ mà một số kiểu tràn là hành vi không được bảo đảm.

### 3.2. Hai tình huống chạm ranh giới

Trong mô hình **không dấu 8 bit, phép cộng lấy modulo 256**, ta có:

~~~text
  11111111     (255)
+ 00000001     (  1)
-----------
1 00000000     (256 nếu giữ 9 bit)
  00000000     (  0 nếu chỉ giữ 8 bit thấp)
~~~

Vì `256 mod 256 = 0`, kết quả 8 bit là **0**. Đây là **quay vòng** (wraparound). Với 250 + 10, kết quả toán học 260, còn giá trị lưu 8 bit là `260 mod 256 = 4`.

Với số nguyên **có dấu 8 bit theo bù hai**, mẫu bit `01111111` đại diện cho 127. Nếu hệ thống quy định **quay vòng trên 8 bit**, cộng 1 tạo ra `10000000`, tức **−128**:

~~~text
01111111  =  127
00000001  =    1
----------------
10000000  = -128 (theo bù hai 8 bit)
~~~

Tương tự, 120 + 15 = 135 vượt mức 127. Tám bit thấp của 135 là `10000111`; diễn giải theo bù hai là **−121** (135 − 256).

**Không nhầm kết quả mô phỏng này với quy tắc mọi ngôn ngữ:** số nguyên có dấu tràn trong C có thể dẫn đến *undefined behavior*; số nguyên `int` 32 bit trong Java có quy tắc quay vòng; `int` của Python tự tăng số bit sử dụng khi cần nên không tự quay vòng ở 8 bit.

### 3.3. Mô phỏng có kiểm soát bằng Python

Python không có kiểu `uint8` tích hợp dùng trực tiếp cho phép cộng thông thường. Ta có thể **mô phỏng rõ ràng** phép toán modulo và cách diễn giải bù hai:

~~~python
WIDTH = 8
MOD = 1 << WIDTH          # 256
MASK = MOD - 1            # 255


def unsigned8(value: int) -> int:
    return value & MASK


def signed8(value: int) -> int:
    bits = value & MASK
    return bits if bits < 128 else bits - MOD


print(255 + 1)            # 256: số nguyên Python thông thường
print(unsigned8(255 + 1)) # 0: mô phỏng quay vòng không dấu 8 bit
print(signed8(127 + 1))   # -128: mô phỏng bù hai 8 bit
print(signed8(120 + 15))  # -121

assert unsigned8(250 + 10) == 4
assert signed8(-128 - 1) == 127
~~~

Phép **`& MASK`** giữ 8 bit thấp của giá trị nguyên. Hàm `signed8` lấy cùng mẫu bit rồi chuyển các mẫu từ 128 đến 255 sang miền âm. Đây là **mô hình học tập**, không phải minh chứng rằng phép cộng số nguyên Python đã tràn.

### 3.4. Kiểm tra lỗi thay vì cho phép quay vòng

Với hệ thống đếm số lượng, tính tiền, quản lý tài khoản hoặc cấp phát tài nguyên, một giá trị quay vòng có thể làm thay đổi ý nghĩa nghiệp vụ. Chẳng hạn, số lượng 255 mà tăng thành 0 có thể bị hiểu nhầm là không còn yêu cầu.

Một chính sách khác là **phát hiện tràn và từ chối**:

~~~python
UINT8_MIN = 0
UINT8_MAX = 255


def checked_add_u8(a: int, b: int) -> int:
    if not (UINT8_MIN <= a <= UINT8_MAX):
        raise ValueError("a nam ngoai mien uint8")
    if not (UINT8_MIN <= b <= UINT8_MAX):
        raise ValueError("b nam ngoai mien uint8")

    result = a + b
    if result > UINT8_MAX:
        raise OverflowError("Tong vuot qua gioi han uint8")
    return result


assert checked_add_u8(100, 150) == 250
# checked_add_u8(250, 10) se phat sinh OverflowError
~~~

Khi sử dụng kiểu số độ rộng cố định trong ngôn ngữ khác, cần kiểm tra quy tắc tràn theo **kiểu và phép toán cụ thể**. Ở cấp giao thức, giới hạn phải được nêu rõ: một trường dữ liệu rộng 8 bit không thể lưu trực tiếp giá trị 256 nếu không đổi định dạng.

### 3.5. Bộ ca biên cho số nguyên

| Đầu vào | Kết quả toán học | Không dấu 8 bit quay vòng | Có dấu 8 bit quay vòng |
|---|---:|---:|---:|
| 127 + 0 | 127 | 127 | 127 |
| 127 + 1 | 128 | 128 | −128 |
| 255 + 1 | 256 | 0 | 0 |
| 250 + 10 | 260 | 4 | 4 |
| 0 − 1 | −1 | 255 | −1 |
| −128 − 1 | −129 | 127 | 127 |

**Cách đọc bảng:** hai cột quay vòng cho biết cách diễn giải **8 bit thấp** của kết quả toán học. Một số đầu vào ở bảng vượt miền giá trị ban đầu của `uint8` hoặc `int8` (ví dụ 255 đối với `int8`, −128 đối với `uint8`), nên đây là bảng **mô phỏng mẫu bit**; một API kiểm tra phạm vi đầu vào như `checked_add_u8` sẽ từ chối giá trị ngoài miền trước khi thực hiện phép cộng.

### 3.6. Liên hệ với kiểu số của ngôn ngữ

| Môi trường | Điều cần nhớ |
|---|---|
| Python 3 `int` | Độ chính xác nguyên tùy ý theo tài nguyên bộ nhớ; không có tràn 8/32/64 bit khi cộng số nguyên thông thường |
| Java `int` | 32 bit có dấu; phép cộng thông thường quay vòng theo hai bù |
| C `unsigned` | Phép toán số nguyên không dấu có kết quả theo modulo `2^n` của kiểu tương ứng |
| C `signed int` | Tràn số có dấu là *undefined behavior* trong trường hợp thông thường; không được mặc định quay vòng |
| JavaScript `Number` | Dùng số dấu phẩy động binary64; không bảo đảm mọi số nguyên lớn đều chính xác; chỉ nên coi các số nguyên trong phạm vi an toàn là chính xác |
| JavaScript `BigInt` | Hỗ trợ số nguyên có độ chính xác tùy ý theo tài nguyên; quy tắc chuyển kiểu và kết hợp với `Number` cần xử lý riêng |

Ví dụ, trong JavaScript, **`Number.MAX_SAFE_INTEGER = 2^53 - 1`**; đây là giới hạn **độ chính xác nguyên**, không phải giới hạn lớn nhất mà `Number` có thể biểu diễn. Bài học về sai số tiếp theo giải thích lý do.

## 4. Thí nghiệm B — Vì sao 0,1 + 0,2 khác 0,3?

### 4.1. Cách biểu diễn dấu phẩy động

Số dấu phẩy động nhị phân lưu một số gần đúng dưới dạng **dấu, phần trị và số mũ**. Kiểu **IEEE 754 binary64** thường có 1 bit dấu, 11 bit số mũ và 52 bit phần phân số của phần trị (độ chính xác phần trị hiệu dụng khoảng 53 bit với số chuẩn hóa).

Nhiều phân số thập phân có biểu diễn nhị phân **vô hạn tuần hoàn**. Ví dụ **0,1** không biểu diễn được chính xác bằng một số hữu hạn bit theo cơ số 2. Vì vậy `0.1` trong Python là giá trị binary64 **gần 0,1 nhất theo quy tắc làm tròn**, chứ không phải phân số toán học 1/10 chính xác.

~~~python
print(0.1 + 0.2)          # 0.30000000000000004
print(0.1 + 0.2 == 0.3)   # False
print(0.3)                # 0.3 (cách hiển thị ngắn gọn)
print(format(0.1, ".17g")) # 0.10000000000000001
~~~

Hình thức in `0.3` là cách Python hiển thị số gần đúng bằng chuỗi ngắn dễ đọc. Nó **không có nghĩa** giá trị được lưu đúng tuyệt đối bằng 3/10.

### 4.2. Sai số biểu diễn, sai số làm tròn và mất chữ số có nghĩa

Ba hiện tượng liên quan nhưng khác nhau:

- **Sai số biểu diễn:** giá trị đầu vào không nằm chính xác trong tập số nhị phân hữu hạn có thể lưu; ví dụ 0,1.
- **Sai số làm tròn khi tính:** kết quả của phép toán phải làm tròn về một giá trị binary64 có thể biểu diễn; sai số có thể tích lũy.
- **Mất độ chính xác trong phép tính:** khi cộng các số chênh lệch quá lớn hoặc trừ các số gần bằng nhau, thông tin nhỏ có thể không được giữ lại.

~~~python
print(sum([0.1] * 10))          # 0.9999999999999999

large = 1e16
print((large + 1.0) - large)    # 0.0, khong phai 1.0
print(float(2**53) == float(2**53 + 1))  # True
~~~

Khi cộng 1.0 vào `1e16`, độ chính xác của binary64 ở độ lớn đó không đủ để giữ mức thay đổi 1; phép cộng bị làm tròn về chính `1e16`, nên phép trừ tiếp theo trả 0.0. Đó là ví dụ quan trọng về **mất thông tin trước khi ta thực hiện phép trừ**.

### 4.3. So sánh gần đúng đúng ngữ cảnh

Thay vì hỏi hai kết quả tính toán gần đúng có **bằng nhau tuyệt đối** không, ta thường hỏi độ chênh lệch có nằm trong **ngưỡng chấp nhận** không.

~~~python
import math

actual = 0.1 + 0.2
expected = 0.3

print(actual == expected)  # False
print(math.isclose(actual, expected,
                   rel_tol=1e-9, abs_tol=1e-12))  # True

assert math.isclose(actual, expected,
                    rel_tol=1e-9, abs_tol=1e-12)
~~~

`rel_tol` kiểm soát sai số tương đối theo độ lớn của số; `abs_tol` cho phép ngưỡng tuyệt đối, đặc biệt quan trọng khi so với **0**. Không có một cặp ngưỡng phù hợp cho mọi bài toán: độ chính xác cần có trong đồ họa, cảm biến, kế toán và tính toán khoa học rất khác nhau.

**Không dùng `math.isclose` để thay thế các quy tắc nghiệp vụ cần bằng nhau chính xác**, như kiểm tra số lượng hàng, mã định danh hay số tiền tính theo đơn vị nhỏ nhất.

### 4.4. Tính tổng ổn định hơn và tiền tệ chính xác

Với các số dấu phẩy động, thứ tự cộng và cách tích lũy ảnh hưởng sai số:

~~~python
import math
from decimal import Decimal

values = [0.1] * 10
print(sum(values))                   # 0.9999999999999999
print(math.fsum(values))             # 1.0

price_a = Decimal("0.1")
price_b = Decimal("0.2")
print(price_a + price_b)             # Decimal('0.3')

# Khong nen dung Decimal(0.1) neu muon dung gia tri 0,1 thap phan:
# no chuyen gia tri nhi phan da duoc lam tron vao Decimal.
~~~

`math.fsum` thường cho tổng chính xác hơn so với `sum` khi cộng nhiều số thực, nhưng **không biến binary64 thành biểu diễn thập phân chính xác cho mọi phép tính**. Với số tiền, có thể chọn số nguyên đơn vị nhỏ nhất (ví dụ đơn vị đồng nếu nghiệp vụ chỉ dùng số nguyên đồng) hoặc `decimal.Decimal` tạo từ **chuỗi thập phân**, đồng thời quy định số chữ số thập phân và cách làm tròn.

`Decimal` có độ chính xác hữu hạn theo ngữ cảnh tính toán; phép chia như 1/3 vẫn cần làm tròn. Vì vậy “dùng Decimal” không thay thế việc **đặc tả quy tắc làm tròn**.

### 4.5. Những giá trị đặc biệt

IEEE 754 còn có **vô cực** (`inf`), **không phải số** (`NaN`) và **số không mang dấu** (+0.0, −0.0).

~~~python
import math

nan = float("nan")
infinity = float("inf")

assert nan != nan
assert math.isnan(nan)
assert math.isinf(infinity)
assert not math.isfinite(infinity)
assert 0.0 == -0.0
~~~

`NaN` không bằng chính nó, nên dùng `math.isnan` để kiểm tra. Một giá trị `inf` hoặc `NaN` có thể lan truyền qua phép tính mà không cho đáp án hữu ích. Nếu một API chỉ cho phép số hữu hạn, hãy kiểm tra bằng `math.isfinite` trước khi chấp nhận.

### 4.6. Ma trận ca thử cho số thực

| Thí nghiệm | Điều cần quan sát | Kết luận |
|---|---|---|
| `0.1 + 0.2 == 0.3` | `False` | Bằng nhau tuyệt đối không phù hợp với mọi phép tính binary64 |
| `math.isclose(0.1 + 0.2, 0.3)` | `True` với ngưỡng mặc định | Có thể so sánh xấp xỉ khi ngưỡng hợp lý |
| `sum([0.1] * 10)` | `0.9999999999999999` | Sai số làm tròn có thể tích lũy |
| `math.fsum([0.1] * 10)` | `1.0` | Thuật toán tích lũy ảnh hưởng sai số |
| `(1e16 + 1.0) - 1e16` | `0.0` | Thay đổi nhỏ có thể bị mất |
| `Decimal("0.1") + Decimal("0.2")` | `Decimal('0.3')` | Biểu diễn thập phân thích hợp hơn cho một số nghiệp vụ |
| `float("nan") == float("nan")` | `False` | NaN cần được xử lý riêng |

## 5. Thí nghiệm C — Unicode, UTF-8 và độ dài chuỗi

### 5.1. Unicode không đồng nghĩa với UTF-8

**Unicode** là hệ thống mã hóa trừu tượng gán **mã điểm** (code point) như `U+0041`, `U+00E9` hoặc `U+1F642` cho các ký tự và thành phần văn bản. **UTF-8** là một **dạng mã hóa** (encoding) chuyển chuỗi mã điểm Unicode thành dãy byte.

Một ký tự có thể được diễn đạt bằng **một mã điểm**, nhưng một ký tự người dùng cảm nhận được cũng có thể gồm **nhiều mã điểm** (ví dụ chữ cái cộng dấu, emoji ghép hoặc cờ quốc gia). Đó là khái niệm **cụm ký tự dạng đồ hình** (grapheme cluster).

Các đơn vị cần phân biệt:

| Đơn vị | Ý nghĩa | Ví dụ dễ nhầm |
|---|---|---|
| Byte | Đơn vị lưu trữ/truyền tải gồm 8 bit | `é` trong UTF-8 dùng 2 byte |
| Mã điểm Unicode | Giá trị kiểu `U+00E9` | `é` dạng dựng sẵn là 1 mã điểm |
| Đơn vị mã UTF-16 | Đơn vị 16 bit trong UTF-16 | `🙂` cần 2 đơn vị mã (surrogate pair) |
| Cụm ký tự dạng đồ hình | Một đơn vị hiển thị/người đọc thường coi là một ký tự | `e` + dấu sắc kết hợp thường hiển thị thành `é` |
| Glyph | Hình dạng cụ thể do phông chữ và bộ kết xuất chọn | Một cụm có thể thành một hoặc nhiều glyph |

**`len(str)` trong Python đếm số mã điểm của chuỗi**, không đếm số byte UTF-8 và cũng không đếm số cụm ký tự dạng đồ hình. Ngược lại, `length` của chuỗi JavaScript đếm **đơn vị mã UTF-16**, nên cùng một emoji có thể có độ dài 1 trong Python nhưng 2 trong JavaScript.

### 5.2. UTF-8: số byte thay đổi theo mã điểm

UTF-8 dùng từ **1 đến 4 byte** cho mỗi mã điểm Unicode hợp lệ (Unicode scalar value). Ký tự ASCII trong khoảng 0–127 có cùng byte với ASCII, nên văn bản ASCII là một tập con tương thích của UTF-8.

| Văn bản | Mã điểm | Byte UTF-8 (hex) | Số byte UTF-8 |
|---|---|---|---:|
| `A` | U+0041 | `41` | 1 |
| `é` | U+00E9 | `c3 a9` | 2 |
| `ế` | U+1EBF | `e1 ba bf` | 3 |
| `🙂` | U+1F642 | `f0 9f 99 82` | 4 |

Thử trong Python:

~~~python
samples = ["A", "é", "ế", "🙂"]

for text in samples:
    print(repr(text), len(text), len(text.encode("utf-8")),
          text.encode("utf-8").hex())

# 'A' 1 1 41
# 'é' 1 2 c3a9
# 'ế' 1 3 e1babf
# '🙂' 1 4 f09f9982
~~~

Việc chỉ giới hạn “tối đa 20 ký tự” trong giao diện không đồng nghĩa giới hạn “tối đa 20 byte” trong bộ nhớ lưu trữ hoặc giao thức. Quy tắc giới hạn cần chỉ rõ **đơn vị được đếm**.

### 5.3. Hai cách tạo cùng hình ảnh chữ có dấu

Văn bản nhìn giống nhau có thể có **hai biểu diễn mã điểm**:

- **Dựng sẵn (precomposed):** `é` là U+00E9.
- **Tổ hợp (decomposed):** chữ `e` U+0065 cộng dấu sắc U+0301.

Trong Python, một chuỗi có thể chứa mã điểm kết hợp dù trên màn hình chỉ thấy một chữ có dấu.

~~~python
import unicodedata

composed = "café"
decomposed = "cafe\u0301"

print(composed == decomposed)  # False (chua chuan hoa)
print(len(composed))           # 4 ma diem
print(len(decomposed))         # 5 ma diem

print(composed.encode("utf-8").hex())   # 636166c3a9
print(decomposed.encode("utf-8").hex()) # 63616665cc81

normalized = unicodedata.normalize("NFC", decomposed)
print(normalized == composed)  # True
~~~

**NFC** (Normalization Form C) chuẩn hóa theo dạng kết hợp chuẩn, thường tạo biểu diễn dựng sẵn khi có thể. **NFD** phân rã theo dạng tương đương chuẩn. Chuẩn hóa rất hữu ích khi lưu và so sánh tên, văn bản tìm kiếm hoặc khóa từ các nguồn nhập liệu khác nhau.

**Không phải mọi cặp văn bản nhìn giống nhau đều trở thành bằng nhau sau NFC.** Một số trường hợp liên quan ký tự tương tự hình dạng, viết hoa/thường, biến thể ký tự hoặc khác biệt có ý nghĩa ngôn ngữ cần chính sách so sánh riêng. `NFKC` có thể gộp cả một số khác biệt tương thích; không nên dùng tùy tiện nếu cần bảo toàn nguyên văn.

### 5.4. Ký tự hiển thị có thể gồm nhiều mã điểm

Ví dụ `👩‍💻` thường được hiển thị thành một emoji “người làm việc với máy tính”, nhưng được tạo bởi **ba mã điểm**: người phụ nữ, dấu nối không ngắt (zero-width joiner) và máy tính.

~~~python
emoji = "👩‍💻"

print(len(emoji))                  # 3 ma diem
print(len(emoji.encode("utf-8")))  # 11 byte
~~~

Để đếm **cụm ký tự người dùng nhìn thấy** một cách tổng quát, cần thuật toán phân đoạn grapheme cluster theo Unicode và thư viện/khả năng hỗ trợ phù hợp. `len()` trong Python không thực hiện việc phân đoạn này. Hơn nữa, cách hiển thị tổ hợp emoji có thể khác nhau giữa các thiết bị và phông chữ.

### 5.5. Mã hóa và giải mã qua tệp hoặc mạng

Trong mô hình xử lý văn bản:

~~~text
Chuoi Unicode trong chuong trinh
     |
     | encode("utf-8")
     v
Day byte luu vao tep / truyen qua mang
     |
     | decode("utf-8")
     v
Chuoi Unicode trong chuong trinh
~~~

Thử vòng chuyển đổi:

~~~python
message = "Xin chào, Việt Nam 🙂"

encoded = message.encode("utf-8")
decoded = encoded.decode("utf-8")

assert decoded == message
print(len(message))   # so ma diem Unicode
print(len(encoded))   # so byte UTF-8

try:
    encoded.decode("ascii")
except UnicodeDecodeError:
    print("Khong the giai ma day byte UTF-8 nay bang ASCII")
~~~

Nếu ghi UTF-8 mà đọc với bảng mã khác, chương trình có thể ném `UnicodeDecodeError` hoặc tạo **mojibake** (văn bản bị lỗi hiển thị). Với dữ liệu byte không hợp lệ, một số bộ giải mã cho phép chính sách thay thế bằng **U+FFFD**; chính sách đó giúp tiếp tục hiển thị nhưng có thể làm **mất thông tin gốc**. Trong xử lý dữ liệu quan trọng, nên quy định xử lý lỗi giải mã thay vì âm thầm thay ký tự.

Khi làm việc với tệp văn bản Python, nên khai báo rõ `encoding="utf-8"` trong `open()`. Khi làm việc với API, HTTP hoặc cơ sở dữ liệu, cần thống nhất bảng mã giữa bên gửi, nơi lưu và bên nhận. Khi so sánh chuỗi để định danh người dùng, hãy xác định một chính sách chuẩn hóa ổn định ngay từ đầu; với **mật khẩu và dữ liệu xác thực**, thay đổi quy tắc chuẩn hóa có thể ảnh hưởng khả năng xác minh nên phải thiết kế riêng và nhất quán.

## 6. Cùng một ứng dụng, ba dạng lỗi biểu diễn

Hãy tưởng tượng ứng dụng nhận đơn hàng qua API, lưu dữ liệu trong cơ sở dữ liệu và gửi thông báo qua mạng. Ba lớp lỗi có thể xuất hiện đồng thời:

| Dữ liệu | Lỗi tiềm ẩn | Ví dụ | Hướng phòng tránh |
|---|---|---|---|
| Số lượng hoặc bộ đếm | Tràn miền biểu diễn | Số lượng 255 tăng thêm 1 bị lưu thành 0 nếu dùng `uint8` quay vòng | Chọn miền đủ lớn; kiểm tra vượt phạm vi; quy định hành vi khi vượt giới hạn |
| Giá tiền/tổng tiền | Sai số số thực nhị phân | 0,1 + 0,2 có thể khác 0,3 khi so sánh tuyệt đối | Dùng số nguyên đơn vị nhỏ nhất hoặc `Decimal` có quy tắc làm tròn |
| Tên khách hàng, từ khóa | Byte và biểu diễn Unicode khác nhau | `café` và `cafe` + U+0301 không bằng nhau nếu so sánh trực tiếp | Mã hóa UTF-8 nhất quán; chuẩn hóa theo chính sách tìm kiếm/lưu trữ |

Ba vấn đề này có **nguyên nhân khác nhau**. Tràn số là vượt miền giá trị cho phép; sai số dấu phẩy động là giới hạn độ chính xác của biểu diễn và phép toán; khác biệt Unicode là sự khác nhau giữa **ý nghĩa văn bản, mã điểm và byte**. Vì vậy không có một thao tác “làm tròn” hoặc “đổi bảng mã” nào giải quyết được cả ba.

Một thiết kế dữ liệu có thể ghi rõ:

~~~text
order_quantity: integer, 0 <= value <= 1_000_000
unit_price_minor: integer, gia theo don vi nho nhat duoc quy dinh
customer_name: chuoi Unicode, nhan/tra qua UTF-8, chuan hoa NFC
~~~

Đây là **hợp đồng dữ liệu**, không chỉ là kiểu của biến. Hợp đồng cần được kiểm tra tại biên hệ thống, đặc biệt khi dữ liệu đến từ form, API, tệp nhập khẩu hoặc bản ghi cũ.

## 7. Cách tổ chức một buổi thực hành tái lập được

Với mỗi hiện tượng, hãy làm theo trình tự:

1. **Đặt giả thuyết:** viết kết quả toán học hoặc kết quả nghiệp vụ mong đợi, kèm kiểu dữ liệu và phạm vi được giả định.
2. **Chuẩn bị đầu vào biên:** chọn giá trị ngay dưới, đúng bằng và ngay trên giới hạn; với văn bản, chọn cả dạng dựng sẵn và dạng tổ hợp.
3. **Quan sát ba thứ tách biệt:** giá trị nguồn, biểu diễn lưu trữ (bit hoặc byte) và giá trị sau khi đọc/tính toán.
4. **Giải thích sai khác:** đó là quay vòng, làm tròn binary64 hay diễn giải/chuẩn hóa chuỗi?
5. **Đề xuất chính sách:** từ chối, dùng kiểu rộng hơn, so sánh theo ngưỡng, dùng số nguyên cho tiền, chuẩn hóa NFC hoặc xác định bảng mã rõ ràng.
6. **Thử lại:** cùng ca biên phải cho ra kết quả theo hợp đồng mới, và các ca thông thường không bị thay đổi ngoài ý muốn.

Mẫu nhật ký ghi tay:

| Đầu vào | Giả định ban đầu | Biểu diễn/kiểu | Kết quả quan sát | Giải thích và cách xử lý |
|---|---|---|---|---|
| 255 + 1 | 256 | `uint8` quay vòng | 0 | Vượt 255; dùng kiểm tra giới hạn nếu không cho phép quay vòng |
| 0,1 + 0,2 | 0,3 chính xác | binary64 | 0,30000000000000004 | Số gần đúng; chọn Decimal khi cần thập phân chính xác |
| `"café"` và `"cafe\u0301"` | Hai chuỗi bằng nhau | Mã điểm chưa chuẩn hóa | Khác nhau | NFC trước khi so sánh nếu chính sách cho phép |

**Phân biệt kết quả toán học và kết quả máy tính:** một kết quả quan sát lệch giá trị toán học không nhất thiết là “bug” của ngôn ngữ. Nhưng nếu phần mềm không xử lý hiện tượng đó theo yêu cầu nghiệp vụ thì **đó là lỗi thiết kế hoặc lỗi sử dụng kiểu dữ liệu**.

## 8. Bài tập tự luyện

### Bài 1 — Vượt giới hạn số nguyên

Giả sử một thanh ghi giữ **8 bit thấp** của kết quả, rồi diễn giải theo hai dạng không dấu và có dấu bù hai. Điền giá trị cho ba phép toán: (a) 254 + 3, (b) 120 + 10, (c) 0 − 2. Với (b), nếu yêu cầu nghiệp vụ không cho phép số âm, phải làm gì để tránh kết quả sai?

### Bài 2 — Điều kiện kiểm tra miền giá trị

Một trường số lượng có phạm vi từ 0 đến 255. Viết mã giả hàm `safe_add(quantity, extra)` trả về tổng nếu cả hai đầu vào hợp lệ và tổng không vượt 255; ngược lại báo lỗi. Tại sao chỉ kiểm tra tổng sau khi ghi vào một trường `uint8` quay vòng có thể không đủ?

### Bài 3 — Dự đoán số thực

Dự đoán kết quả hoặc tính chất của những biểu thức Python sau:

~~~python
0.1 + 0.2 == 0.3
math.isclose(0.1 + 0.2, 0.3, rel_tol=1e-9, abs_tol=1e-12)
(1e16 + 1.0) - 1e16
Decimal("0.1") + Decimal("0.2")
~~~

Giả sử đã `import math` và `from decimal import Decimal`. Đề xuất cách lưu chính xác một số tiền có tối đa hai chữ số thập phân.

### Bài 4 — Độ dài chuỗi tiếng Việt

Xét các chuỗi Python:

~~~python
a = "A"
b = "ế"
c = "é"
d = "e\u0301"
e = "🙂"
~~~

Điền `len(text)` và `len(text.encode("utf-8"))` cho mỗi chuỗi. Giải thích vì sao `c` và `d` có thể nhìn giống nhau nhưng không bằng nhau trước khi chuẩn hóa.

### Bài 5 — Tìm lỗi tại ranh giới hệ thống

Một ứng dụng nhận chuỗi UTF-8 từ mạng, chuyển thành chuỗi Python và lưu vào cơ sở dữ liệu. Người dùng nhập `"café"` ở thiết bị A và một dạng tương đương đã phân rã ở thiết bị B. Tìm kiếm bằng so sánh chuỗi trực tiếp cho kết quả khác nhau. Hãy nêu một **quy tắc chuẩn hóa nhất quán** khi nhập và khi tra cứu, đồng thời giải thích tại sao chỉ “đọc UTF-8” không tự giải quyết khác biệt mã điểm.

### Bài 6 — Thiết kế ca kiểm thử

Lập ba nhóm ca thử, mỗi nhóm ít nhất ba trường hợp: (i) giá trị số nguyên quanh biên 8 bit; (ii) kết quả số thực gần 0 và gần giá trị rất lớn; (iii) tên tiếng Việt/emoji với ký tự dựng sẵn, tổ hợp và nhiều byte. Mỗi ca phải có đầu vào, kết quả mong đợi và điều kiện kiểm tra.

## 9. Đáp án và giải thích

**Bài 1:**

| Phép toán | Giá trị toán học | Tám bit thấp (không dấu) | Diễn giải bù hai 8 bit |
|---|---:|---:|---:|
| 254 + 3 | 257 | 1 | 1 |
| 120 + 10 | 130 | 130 | −126 |
| 0 − 2 | −2 | 254 | −2 |

Để không chấp nhận số âm ngoài ý muốn trong (b), cần chọn miền biểu diễn đúng với nghiệp vụ, **kiểm tra tổng trước khi chuyển sang kiểu số 8 bit có dấu**, hoặc dùng kiểu đủ rộng và từ chối kết quả vượt giới hạn.

**Bài 2:** Kiểm tra `0 <= quantity <= 255`, `0 <= extra <= 255`, tính tổng bằng kiểu đủ rộng, rồi từ chối nếu `quantity + extra > 255`. Nếu đã lưu kết quả tràn vào `uint8`, ví dụ 255 + 1 thành 0, việc kiểm tra `0 <= result <= 255` sau đó vẫn thấy “hợp lệ” và không phát hiện phép cộng đã vượt miền.

**Bài 3:** Kết quả lần lượt là `False`, `True`, `0.0` và `Decimal('0.3')`. Có thể lưu tiền bằng **số nguyên đơn vị nhỏ nhất** (ví dụ 12,34 đơn vị lớn lưu thành 1234 đơn vị nhỏ nếu định nghĩa tiền tệ cho phép) hoặc dùng `Decimal` từ chuỗi và chính sách làm tròn xác định.

**Bài 4:**

| Chuỗi | `len` mã điểm | Số byte UTF-8 |
|---|---:|---:|
| `"A"` | 1 | 1 |
| `"ế"` | 1 | 3 |
| `"é"` | 1 | 2 |
| `"e\u0301"` | 2 | 3 |
| `"🙂"` | 1 | 4 |

`"é"` là một mã điểm dựng sẵn; `"e\u0301"` gồm hai mã điểm. `unicodedata.normalize("NFC", text)` đưa hai chuỗi này về cùng biểu diễn chuẩn trước khi so sánh.

**Bài 5:** Khi nhận dữ liệu, giải mã byte bằng UTF-8, sau đó chuẩn hóa chuỗi bằng NFC theo chính sách đã chọn trước khi lưu và tra cứu. Khi truy vấn, áp dụng **cùng quy tắc chuẩn hóa** lên đầu vào tìm kiếm. UTF-8 quy định cách đổi mã điểm thành byte, không tự ép các chuỗi mã điểm tương đương về cùng dạng chuẩn.

**Bài 6:** Một bộ ca thử tối thiểu có thể bao gồm `127 + 0`, `127 + 1`, `255 + 1`; `0.1 + 0.2`, `1e16 + 1.0`, `math.isclose(0.0, 1e-13, abs_tol=1e-12)`; và `"é"`, `"e\u0301"`, `"🙂"`. Với từng ca, cần ghi **kiểu dữ liệu, phép đo, quy tắc so sánh** và lý do kết quả được chấp nhận. Với `math.isclose`, ví dụ trên cho `True` vì độ chênh lệch `1e-13` nhỏ hơn `abs_tol=1e-12`.

## 10. Bảng tự kiểm khi xử lý dữ liệu trong chương trình

| Câu hỏi | Kiểm tra cần làm |
|---|---|
| Giá trị số nguyên lớn nhất/nhỏ nhất là gì? | Ghi miền giá trị của từng trường; kiểm tra đúng kiểu và độ rộng |
| Tràn số được xử lý ra sao? | Xác định báo lỗi, quay vòng, bão hòa hay dùng kiểu rộng hơn |
| Đây là số đếm, số tiền hay phép đo gần đúng? | Chọn `int`, số nguyên đơn vị nhỏ nhất, `Decimal` hoặc `float` cho phù hợp |
| Có đang so sánh hai `float` bằng `==` không? | Nếu dữ liệu xấp xỉ, định nghĩa sai số tương đối/tuyệt đối chấp nhận được |
| Kết quả có thể là NaN hoặc vô cực không? | Kiểm tra `math.isfinite` nếu hợp đồng không cho giá trị đặc biệt |
| Độ dài chuỗi nghĩa là gì? | Phân biệt byte, mã điểm, đơn vị mã và cụm ký tự dạng đồ hình |
| Văn bản được gửi/nhận bằng bảng mã nào? | Chỉ định rõ UTF-8 và chính sách xử lý lỗi giải mã |
| Các chuỗi tương đương Unicode có được so sánh thống nhất không? | Xác định chính sách chuẩn hóa và áp dụng cùng cách ở các điểm nhập/truy vấn |
| Đã thử trường hợp biên chưa? | Có sát giới hạn số, số rất lớn/rất nhỏ, dấu tổ hợp và emoji |
| Đã kiểm tra khi dữ liệu đi qua tệp/API/DB chưa? | Xác minh vẫn giữ đúng ý nghĩa, giá trị và văn bản sau vòng ghi–đọc |

**Bài học cốt lõi:** máy tính thao tác trên **biểu diễn hữu hạn**, không trực tiếp thao tác trên mọi số và mọi chuỗi như ta hình dung trong toán học hoặc ngôn ngữ tự nhiên. Khi biết một giá trị được lưu thành bao nhiêu bit, số thực được làm tròn ra sao và văn bản được chuyển thành byte thế nào, bạn có thể **dự đoán trường hợp lỗi, viết kiểm thử sát ranh giới và chọn cách xử lý đúng trước khi lỗi xuất hiện ở hệ thống thật**.
