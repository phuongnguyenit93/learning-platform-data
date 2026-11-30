# Kiểm thử theo thuộc tính, quan hệ biến đổi và kiểm thử ngẫu nhiên

Trong kiểm thử phần mềm, cách quen thuộc là đưa một đầu vào cụ thể và so sánh kết quả thực tế với kết quả mong đợi. Chẳng hạn, kiểm tra hàm sắp xếp với đầu vào `[3, 1, 2]` và đầu ra `[1, 2, 3]`. Cách này cần thiết nhưng chưa đủ: một chương trình có thể vượt qua hàng chục ví dụ được chọn thủ công mà vẫn sai khi gặp giá trị trùng, danh sách rỗng, số âm, ký tự Unicode hoặc dữ liệu quá lớn.

Ba cách tiếp cận bổ sung cho nhau là **kiểm thử theo thuộc tính (property-based testing)**, **kiểm thử quan hệ biến đổi (metamorphic testing)** và **kiểm thử ngẫu nhiên/fuzzing (randomized testing/fuzz testing)**. Chúng giúp khảo sát nhiều đầu vào, khám phá trường hợp biên và kiểm tra các quy luật tổng quát của chương trình. Chúng đặc biệt hữu ích khi kết hợp kiến thức về **logic, thuật toán, cấu trúc dữ liệu, biểu diễn dữ liệu, cơ sở dữ liệu và hệ thống mạng** để phát biểu điều gì luôn phải đúng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt kiểm thử theo ví dụ, kiểm thử theo thuộc tính, kiểm thử quan hệ biến đổi và fuzzing.
- Viết các **bất biến, tiền điều kiện và hậu điều kiện** có thể tự động kiểm tra cho một chức năng.
- Xây dựng bộ sinh dữ liệu đại diện gồm trường hợp thường gặp, biên và dữ liệu không hợp lệ.
- Hiểu cách **thu nhỏ phản ví dụ (shrinking)**, lưu seed và tái hiện lỗi.
- Thiết kế quan hệ biến đổi khi khó tính chính xác kết quả đúng cho từng đầu vào.
- Dùng dữ liệu ngẫu nhiên để kiểm tra parser hoặc API mà không vô tình che giấu lỗi.
- Đánh giá giới hạn của các kỹ thuật và kết hợp chúng với kiểm thử đơn vị, tích hợp, hiệu năng, bảo mật.

## 2. Vấn đề của kiểm thử theo ví dụ: không gian đầu vào rất lớn

Giả sử hàm `sort_numbers(xs)` cần sắp xếp danh sách số nguyên tăng dần và **giữ nguyên các phần tử, kể cả phần tử lặp**.

Một kiểm thử theo ví dụ:

```python
assert sort_numbers([3, 1, 2]) == [1, 2, 3]
```

cho biết chương trình xử lý đúng **một trường hợp**. Nhưng hàm vẫn có thể mắc lỗi:

- Bỏ mất phần tử trùng khi người lập trình vô tình chuyển danh sách sang `set`.
- Trả sai với danh sách rỗng hoặc danh sách chỉ có một phần tử.
- Sắp xếp số âm sai vì so sánh chuỗi thay vì so sánh số.
- Hoạt động với dữ liệu nhỏ nhưng vượt bộ nhớ hoặc thời gian cho dữ liệu lớn.
- Làm thay đổi danh sách đầu vào dù hợp đồng yêu cầu không sửa trực tiếp.

Nếu phần tử chỉ là số nguyên và độ dài danh sách không bị giới hạn, số đầu vào khả dĩ là vô hạn. Ngay cả khi giới hạn, thử hết tổ hợp thường không khả thi.

**Bài toán tiên đoán kết quả (test oracle problem):** Với mỗi đầu vào mới, làm sao biết kết quả đúng? Một số hàm có đáp án dễ tính, chẳng hạn phép cộng hai số nhỏ. Với thuật toán tối ưu đường đi, mô hình học máy, bộ lập lịch hoặc hệ thống phân tán, tính đáp án đúng cho hàng nghìn trường hợp có thể tốn kém hoặc không có một kết quả duy nhất. Từ đây, các kỹ thuật dựa trên **quy luật phải thỏa** trở nên quan trọng.

### 2.1. Nhìn nhanh các kỹ thuật

| Kỹ thuật | Ta tạo gì? | Ta kiểm tra gì? | Tình huống nổi bật |
| --- | --- | --- | --- |
| **Theo ví dụ** | Một đầu vào và kết quả mong đợi đã biết | Đầu ra đúng chính xác với ví dụ | Quy tắc nghiệp vụ và lỗi hồi quy đã xác định |
| **Theo thuộc tính** | Nhiều đầu vào thuộc miền hợp lệ | Bất biến/hậu điều kiện đúng với mọi đầu vào được thử | Thuật toán, cấu trúc dữ liệu, ràng buộc chung |
| **Quan hệ biến đổi** | Đầu vào gốc và đầu vào được biến đổi theo quy tắc | Mối quan hệ giữa các kết quả được giữ đúng | Khi khó biết kết quả đúng độc lập |
| **Ngẫu nhiên/fuzzing** | Nhiều đầu vào sinh ngẫu nhiên, biến đổi hoặc theo phản hồi chương trình | Crash, bất biến, hành vi an toàn và/hoặc độ bao phủ | Parser, giao thức, bộ giải mã, API có nhiều trường hợp biên |

Các cách này **không loại trừ nhau**. Một bài kiểm thử thuộc tính có thể dùng bộ sinh ngẫu nhiên; một bộ fuzz có thể kiểm tra quan hệ biến đổi; cùng một lỗi thu được cần được lưu thành kiểm thử hồi quy cố định.

## 3. Kiểm thử theo thuộc tính: diễn đạt quy luật thay vì vài kết quả

**Kiểm thử theo thuộc tính (PBT)** chọn hoặc sinh nhiều đầu vào rồi kiểm tra rằng một mệnh đề tổng quát về hành vi chương trình vẫn đúng. Một thuộc tính thường có dạng:

```text
Với mọi x thỏa tiền điều kiện P(x):
    kết quả y = f(x) phải thỏa hậu điều kiện Q(x, y)
```

Cần phân biệt:

- **Tiền điều kiện:** điều gì được phép giả định về đầu vào, ví dụ “danh sách chỉ chứa số nguyên”.
- **Hậu điều kiện:** điều gì phải đúng sau khi chạy, ví dụ “đầu ra được sắp xếp và bảo toàn số lần xuất hiện”.
- **Bất biến:** quy luật được duy trì xuyên suốt các trạng thái hoặc thao tác, ví dụ “số lượng tồn kho không âm” trong những điều kiện hệ thống cho phép.

Thuộc tính phải xuất phát từ **đặc tả nghiệp vụ hoặc đặc tả thuật toán**. Một thuộc tính sai sẽ tạo cảnh báo giả; một thuộc tính quá yếu có thể bỏ lọt lỗi thực.

### 3.1. Ví dụ: ba thuộc tính của thuật toán sắp xếp

Hàm sắp xếp đúng đối với danh sách số nguyên cần:

1. **Có thứ tự:** phần tử trước không lớn hơn phần tử sau.
2. **Bảo toàn đa tập (multiset):** mỗi giá trị xuất hiện đúng số lần như trong đầu vào.
3. **Không sửa đầu vào:** nếu đó là hợp đồng của hàm.

Lưu ý: chỉ kiểm tra đầu ra có thứ tự **chưa đủ**. Hàm luôn trả về `[]` cũng cho kết quả có thứ tự, nhưng làm mất dữ liệu.

Ví dụ với Python và thư viện **Hypothesis** (cần cài riêng, chẳng hạn `pip install hypothesis`):

```python
from collections import Counter
from hypothesis import given, strategies as st

# Có thể thay hàm này bằng thuật toán cần kiểm thử của dự án.
def sort_numbers(values):
    return sorted(values)

@given(st.lists(st.integers(min_value=-100_000,
                            max_value=100_000), max_size=200))
def test_sort_numbers_properties(values):
    before = values.copy()
    result = sort_numbers(values)

    # 1. Không bị đảo thứ tự tăng dần.
    assert all(a <= b for a, b in zip(result, result[1:]))

    # 2. Không mất, thêm hoặc làm thay đổi số lần xuất hiện.
    assert Counter(result) == Counter(before)

    # 3. Hàm không thay đổi đầu vào.
    assert values == before
```

`Counter` đếm số lần xuất hiện của từng giá trị. Dùng `set` để so sánh sẽ bỏ sót lỗi xóa phần tử lặp. Bộ sinh `st.lists(st.integers(...))` tạo nhiều danh sách có độ dài và giá trị khác nhau, có thể bao gồm danh sách rỗng, phần tử trùng, số âm và giá trị biên.

### 3.2. Phản ví dụ nhỏ tiết lộ lỗi thật

Xem một phiên bản cố ý sai:

```python
def sort_numbers(values):
    return sorted(set(values))  # Sai: loại bỏ phần tử lặp.
```

Kiểm thử `[3, 1, 2]` vẫn qua, nhưng `[2, 2]` phải cho `[2, 2]` chứ không phải `[2]`. Thuộc tính bảo toàn đa tập phát hiện lỗi. Công cụ PBT như Hypothesis thường cố **thu nhỏ trường hợp gây lỗi** về một ví dụ đơn giản hơn, chẳng hạn danh sách chứa hai phần tử giống nhau.

**Shrinking không có nghĩa mọi lần chạy sẽ đưa ra đúng cùng một phản ví dụ**. Trường hợp cuối phụ thuộc chiến lược sinh, phiên bản thư viện, cách kiểm thử và điều kiện ràng buộc. Điều cốt yếu là đầu vào nhỏ giúp con người hiểu nguyên nhân nhanh hơn.

### 3.3. Những dạng thuộc tính thường gặp

| Dạng | Ví dụ | Lưu ý |
| --- | --- | --- |
| **Giới hạn miền giá trị** | Tỷ lệ hoàn thành nằm trong `[0, 1]` | Chỉ áp dụng khi nghiệp vụ định nghĩa tỷ lệ trong khoảng đó. |
| **Bảo toàn** | Sắp xếp không thêm, bớt phần tử | Với dữ liệu trùng, dùng đa tập thay vì tập hợp. |
| **Idempotency** | `normalize(normalize(x)) == normalize(x)` | Chỉ đúng nếu chuẩn hóa thực sự có tính idempotent. |
| **Round trip** | `decode(encode(x)) == x` | Xác định rõ kiểu dữ liệu và điều kiện bảo toàn. |
| **Tính đơn điệu** | Thêm một đáp án đúng không làm giảm tổng điểm | Chỉ đúng nếu không có phạt, giới hạn hoặc quy tắc mới làm giảm điểm. |
| **Bất biến cấu trúc** | Mọi nút của cây nhị phân tìm kiếm thỏa quan hệ khóa | Xác định chính sách cho khóa trùng và bộ so sánh. |
| **Mô hình tham chiếu** | Kết quả thuật toán tối ưu bằng thuật toán đơn giản với dữ liệu nhỏ | Hai bản cài đặt có thể cùng sai nếu dùng cùng giả định sai. |

#### Ví dụ: mã hóa và giải mã

Một thuộc tính tự nhiên cho bộ mã hóa là:

```python
from hypothesis import given, strategies as st

@given(st.text())
def test_utf8_round_trip(text):
    data = text.encode("utf-8")
    assert data.decode("utf-8") == text
```

Ví dụ này kiểm tra hợp đồng round trip của Unicode qua UTF-8 đối với chuỗi Python có thể mã hóa hợp lệ. Tuy nhiên, Python `st.text()` có khả năng sinh các ký tự surrogate nếu không giới hạn bảng chữ; surrogate đơn lẻ không được UTF-8 chuẩn mã hóa theo chế độ nghiêm ngặt. **Bộ sinh phải khớp tiền điều kiện**. Cách đúng hơn cho bài kiểm thử này là giới hạn các ký tự hợp lệ:

```python
from hypothesis import given, strategies as st

valid_scalar = st.characters(
    blacklist_categories=("Cs",)  # Loại mã surrogate.
)

@given(st.text(alphabet=valid_scalar))
def test_utf8_round_trip(text):
    assert text.encode("utf-8").decode("utf-8") == text
```

Điều này cho thấy **thiết kế miền dữ liệu** quan trọng không kém viết câu `assert`. Trong một API chấp nhận dữ liệu không hợp lệ, những trường hợp có surrogate cần được kiểm thử riêng với kỳ vọng báo lỗi rõ ràng, thay vì âm thầm loại hết khỏi mọi kiểm thử.

### 3.4. Sinh dữ liệu hiệu quả

Một bộ sinh tốt bao phủ cả điều kiện thông thường lẫn những phần chương trình dễ lỗi:

- **Biên:** rỗng, một phần tử, cực tiểu/cực đại, độ dài gần giới hạn, số 0, số âm.
- **Lặp lại:** khóa trùng, giá trị trùng, sự kiện gửi lại.
- **Cấu trúc hợp lệ:** cây, đồ thị, JSON, thông điệp API tuân schema.
- **Không hợp lệ:** thiếu trường bắt buộc, sai kiểu, chuỗi cắt cụt, mã hóa lỗi, số vượt giới hạn.
- **Tương quan giữa các trường:** tổng tiền bằng số lượng nhân đơn giá, `start <= end`, khóa ngoại trỏ đến bản ghi có thật.

Nếu dùng `assume(...)` để loại quá nhiều dữ liệu, phần lớn mẫu sinh ra sẽ bị bỏ đi, làm bài kiểm thử chậm và mất khả năng khám phá. Hãy tạo dữ liệu đúng ràng buộc ngay từ chiến lược sinh khi có thể.

### 3.5. Chống các thuộc tính quá yếu hoặc tự xác nhận chính mình

Ví dụ `assert sort_numbers(xs) == sort_numbers(xs)` luôn đúng với hàm thuần xác định và không chứng minh điều gì về sắp xếp. Tương tự, so sánh hai phương án dùng chung đoạn mã sai có thể bỏ lọt lỗi. Hãy kết hợp nhiều thuộc tính **độc lập**: tính thứ tự, bảo toàn đa tập và không sửa đầu vào.

PBT chứng minh được rằng **các mẫu được thử** thỏa thuộc tính, không tự động chứng minh “mọi đầu vào trong toán học” đều đúng. Trừ khi có thêm chứng minh hình thức hoặc kiểm tra vét cạn trên miền hữu hạn, kết quả qua kiểm thử vẫn là bằng chứng thực nghiệm.

## 4. Kiểm thử quan hệ biến đổi: khi không biết sẵn câu trả lời chính xác

**Kiểm thử quan hệ biến đổi (metamorphic testing)** dùng một hoặc nhiều **phép biến đổi đầu vào** và kiểm tra một **quan hệ kỳ vọng giữa các đầu ra**. Ta không nhất thiết phải biết `f(x)` bằng bao nhiêu; chỉ cần biết việc thay đổi `x` theo cách xác định phải ảnh hưởng kết quả ra sao.

Viết dưới dạng tổng quát:

```text
Có phép biến đổi T và quan hệ kỳ vọng R.
Từ x hợp lệ, tạo x' = T(x).
Hệ thống cho y = f(x), y' = f(x').
Kiểm tra R(x, x', y, y') là đúng.
```

**Quan hệ biến đổi phải có cơ sở từ đặc tả**, không được đoán theo trực giác. Nếu chương trình có hiệu ứng phụ, dữ liệu thay đổi theo thời gian hoặc đầu ra không xác định, phải mô tả trạng thái và điều kiện thử cụ thể.

### 4.1. Ví dụ 1: Đổi thứ tự dữ liệu không đổi kết quả đếm

Giả sử `count_occurrences(items, target)` trả về số lần `target` xuất hiện trong danh sách. Số lần xuất hiện không được phụ thuộc thứ tự của danh sách.

```python
from hypothesis import given, strategies as st

def count_occurrences(items, target):
    return sum(item == target for item in items)

@given(st.lists(st.integers(), max_size=100), st.integers())
def test_count_ignores_input_order(items, target):
    original = count_occurrences(items, target)
    reversed_order = count_occurrences(list(reversed(items)), target)

    assert reversed_order == original
```

Ta không cần tự tính trước con số chính xác; chỉ cần quan hệ **đảo thứ tự đầu vào → kết quả đếm không đổi**. Để tăng sức mạnh, có thể kết hợp một quan hệ khác: thêm một phần tử đúng bằng `target` phải tăng kết quả đếm đúng một đơn vị.

```python
@given(st.lists(st.integers(), max_size=100), st.integers())
def test_adding_match_adds_one(items, target):
    before = count_occurrences(items, target)
    after = count_occurrences(items + [target], target)

    assert after == before + 1
```

Cả hai quan hệ giúp phát hiện lỗi khác nhau, nhưng không bảo đảm bắt được mọi dạng sai.

### 4.2. Ví dụ 2: Biến đổi trọng số đồ thị trong bài toán đường đi ngắn nhất

Giả sử đồ thị có trọng số cạnh **không âm**, thuật toán trả về tổng trọng số đường đi ngắn nhất từ `s` đến `t`. Nếu nhân **tất cả trọng số** với cùng hệ số dương `k > 0`, thì độ dài đường đi ngắn nhất cũng nhân `k`:

```text
distance(scale_all_edges(G, k), s, t)
    == k * distance(G, s, t)
```

Điều này đúng vì mọi đường đi đều có tổng trọng số được nhân với `k`, nên thứ tự so sánh các đường đi được giữ nguyên. Chọn trọng số nguyên, hệ số nguyên dương giúp tránh vấn đề so sánh số thực. Nếu dùng số thực, cần cân nhắc sai số làm tròn; nếu không có đường đi, quan hệ phải xử lý giá trị “không tới được” riêng.

Ta không cần biết trước đường đi ngắn nhất cụ thể của một đồ thị lớn để kiểm tra quan hệ này. Tuy nhiên, **không yêu cầu chuỗi các đỉnh của đường đi trả về giống hệt**, vì có thể tồn tại nhiều đường đi đồng hạng và thuật toán chọn cách rẽ khác nhau.

### 4.3. Ví dụ 3: Xử lý ảnh, văn bản và nghiệp vụ

Một số quan hệ biến đổi khác, **chỉ dùng khi hợp đồng đảm bảo**:

| Hệ thống | Biến đổi đầu vào | Quan hệ đầu ra có thể kiểm tra | Điều kiện |
| --- | --- | --- | --- |
| Sắp xếp | Đảo ngược thứ tự đầu vào | Danh sách kết quả không đổi | Cùng bộ so sánh, thuật toán trả về danh sách giá trị |
| Hàm chuẩn hóa | Chuẩn hóa dữ liệu đã được chuẩn hóa | Kết quả không đổi | Đặc tả quy định chuẩn hóa idempotent |
| Chuyển đổi đơn vị | Đổi mét → centimet → mét | Kết quả gần bằng giá trị đầu | Sai số cho phép nếu dùng số thực |
| Thống kê tổng | Hoán vị tập dữ liệu | Tổng không đổi về mặt toán học | Với số thực, thứ tự cộng có thể gây sai số |
| Đếm bản ghi phù hợp | Thêm bản ghi không phù hợp bộ lọc | Số bản ghi phù hợp giữ nguyên | Không có giới hạn trang hoặc cập nhật đồng thời |
| Tìm kiếm văn bản | Đổi hoa/thường của từ khóa | Tập kết quả không đổi | Chỉ khi tìm kiếm được đặc tả là không phân biệt hoa/thường |

Một phép biến đổi **không nhất thiết giữ nguyên đầu ra**: nhiều quan hệ mô tả đầu ra phải tăng, giảm hoặc đổi theo công thức. Việc ghi rõ miền áp dụng giúp tránh cảnh báo giả, ví dụ “thêm một sản phẩm không làm giảm tổng tiền” không còn đúng nếu hệ thống có chiết khấu theo giỏ hàng.

### 4.4. Cách thiết kế kiểm thử biến đổi

1. Chọn một **hành vi có quy luật** từ yêu cầu hoặc toán học.
2. Xác định miền hợp lệ của đầu vào và các giả định về trạng thái.
3. Chọn phép biến đổi `T` không làm dữ liệu rời miền hợp lệ.
4. Viết quan hệ kiểm tra `R` giữa kết quả trước và sau biến đổi.
5. Thử các biến thể đầu vào; ghi lại cả mẫu gốc và mẫu sau biến đổi khi lỗi xuất hiện.
6. Kết hợp với kiểm thử kết quả chính xác ở các ví dụ nhỏ để phát hiện lỗi mà quan hệ có thể bỏ sót.

Một chương trình sai có thể vẫn thỏa một quan hệ: hàm luôn trả `0` thỏa tính bất biến theo hoán vị dữ liệu, nhưng không đếm đúng. Vì vậy nên sử dụng **nhiều quan hệ khác nhau và các trường hợp có đáp án đã biết**.

## 5. Kiểm thử ngẫu nhiên và fuzzing

**Kiểm thử ngẫu nhiên (randomized testing)** sử dụng ngẫu nhiên để chọn đầu vào, chuỗi thao tác hoặc điều kiện thực thi. **Fuzzing** thường tập trung gửi một lượng lớn đầu vào được sinh hoặc biến đổi để tìm lỗi, nhất là crash, lỗi parser, hành vi không mong muốn và vấn đề an toàn. Fuzzing có thể kết hợp nhiều chiến lược, chứ không đơn thuần là chuỗi byte ngẫu nhiên.

### 5.1. Ba chiến lược sinh đầu vào

| Chiến lược | Cách hoạt động | Điểm mạnh và giới hạn |
| --- | --- | --- |
| **Sinh ngẫu nhiên theo cấu trúc (generation-based)** | Tạo dữ liệu theo grammar, schema hoặc quy tắc sinh | Dễ đi sâu vào xử lý dữ liệu hợp lệ; cần mô hình miền dữ liệu tốt |
| **Đột biến dữ liệu mẫu (mutation-based)** | Lấy đầu vào hợp lệ đã biết rồi xóa, lặp, thay byte/trường, cắt ngắn | Gần dữ liệu thật; phụ thuộc chất lượng mẫu gốc |
| **Theo độ bao phủ (coverage-guided)** | Ưu tiên đầu vào kích hoạt nhánh/đường chạy chưa gặp | Có thể khám phá mã khó chạm; cần công cụ và tín hiệu coverage thích hợp |

Ví dụ, nếu fuzzing API JSON chỉ bằng chuỗi ký tự hoàn toàn ngẫu nhiên, phần lớn đầu vào bị từ chối ngay tại bước phân tích cú pháp. Điều này hữu ích để tìm lỗi parser, nhưng **ít kiểm tra được quy tắc nghiệp vụ sâu bên trong**. Do đó nên sinh cả JSON hợp lệ có trường hợp biên, thông điệp gần hợp lệ bị biến đổi, và thông điệp hoàn toàn không hợp lệ.

### 5.2. Ví dụ: fuzz parser của thông điệp tiến độ học tập

Giả sử API nhận chuỗi JSON, yêu cầu đối tượng có `lesson_id` là số nguyên dương và `completed` là boolean. Chương trình phải:

- Trả về cặp dữ liệu hợp lệ khi đầu vào đúng hợp đồng.
- Từ chối đầu vào sai bằng ngoại lệ `InvalidPayload` được định nghĩa rõ.
- Không để lỗi lập trình không mong đợi (như `TypeError`, `KeyError` hay `AttributeError`) thoát ra vì một thông điệp bất thường.

Một bộ xử lý đơn giản để minh họa:

```python
import json

class InvalidPayload(Exception):
    pass

def parse_progress(raw):
    try:
        value = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        raise InvalidPayload("Invalid JSON") from exc

    if not isinstance(value, dict):
        raise InvalidPayload("JSON object required")

    lesson_id = value.get("lesson_id")
    completed = value.get("completed")

    # type(x) is int để loại trường hợp True/False, vì bool kế thừa int.
    if type(lesson_id) is not int or lesson_id <= 0:
        raise InvalidPayload("Invalid lesson_id")
    if type(completed) is not bool:
        raise InvalidPayload("Invalid completed")

    return lesson_id, completed
```

Một vòng fuzz ngẫu nhiên có thể dùng bộ sinh số giả ngẫu nhiên với **seed cố định** để tái hiện:

```python
import random

rng = random.Random(20261129)
alphabet = '{}[]:,"\\ abcXYZ0123456789'

for _ in range(5_000):
    size = rng.randrange(0, 120)
    raw = "".join(rng.choice(alphabet) for _ in range(size))

    try:
        lesson_id, completed = parse_progress(raw)
    except InvalidPayload:
        continue  # Đây là từ chối đầu vào theo hợp đồng.

    assert type(lesson_id) is int and lesson_id > 0
    assert type(completed) is bool
```

Bài kiểm thử này bảo vệ một phần thuộc tính “đầu vào rác không tạo dữ liệu trả về sai và không gây lỗi bất ngờ”. **Không bắt mọi ngoại lệ rồi bỏ qua**: nếu `IndexError` hoặc lỗi không mong đợi xảy ra, bài kiểm thử cần thất bại để nhóm điều tra.

Vì dữ liệu ở ví dụ đa phần là JSON không hợp lệ, nên bổ sung một bộ sinh chuyên tạo **đối tượng JSON hợp lệ** rồi thay đổi `lesson_id`, `completed`, thiếu trường, kiểu `null`, giá trị số cực lớn hoặc cấu trúc lồng nhau. Điều này giúp kiểm tra được nhiều nhánh xác thực hơn.

### 5.3. Ngẫu nhiên có kiểm soát khác với kiểm thử thiếu kiểm soát

Số giả ngẫu nhiên tạo chuỗi đầu vào từ seed. Cố định seed và phiên bản công cụ có thể giúp tái hiện, nhưng trình tự còn phụ thuộc mã sinh, chiến lược và môi trường. Khi phát hiện lỗi nên lưu **đầu vào gây lỗi cụ thể**, seed, phiên bản ứng dụng, tham số sinh và điều kiện chạy; đừng chỉ ghi “lỗi ngẫu nhiên”.

Một bộ kiểm thử tốt thường có:

- **Tập dữ liệu hồi quy cố định:** mọi lỗi từng được tìm ra được giữ thành một trường hợp lặp lại.
- **Ngân sách thực thi:** số lần sinh, giới hạn kích thước, thời gian chạy cho CI và fuzzing dài hơn ngoài CI.
- **Phân loại lỗi:** crash, timeout, vi phạm bất biến, lỗi logic, từ chối hợp lệ và chấp nhận không hợp lệ.
- **Giới hạn tài nguyên:** chặn trường hợp dữ liệu sinh quá lớn làm kiểm thử vô tình tiêu hết RAM, CPU hoặc lưu trữ.
- **Báo cáo tái hiện:** in hoặc lưu đầu vào tối giản, seed và ngữ cảnh cần thiết; không ghi dữ liệu bí mật.

### 5.4. Fuzzing không đồng nghĩa đã kiểm thử an toàn toàn diện

Fuzzer có thể phát hiện crash và một số lỗi bộ nhớ, nhưng chương trình **không crash** vẫn có thể trả sai, rò rỉ dữ liệu, vi phạm phân quyền hoặc cho phép thao tác bất hợp pháp. Với các hệ thống liên quan quyền truy cập, phải có thuộc tính và kiểm thử kiểm soát riêng, ví dụ “người học A không thể cập nhật tiến độ của B nếu không được cấp quyền”.

Fuzzing cũng không tự động tạo các tình huống đua tranh hoặc lỗi mạng. Cần thiết kế chuỗi thao tác, giả lập lỗi, điều khiển lịch trình hoặc kiểm thử tích hợp phù hợp.

## 6. So sánh: thuộc tính, quan hệ biến đổi và fuzzing có liên quan thế nào?

Ba kỹ thuật thường được kết hợp trong một bài kiểm thử:

```mermaid
flowchart TD
    A[Đặc tả và các bất biến] --> B[Chọn miền đầu vào]
    B --> C[Sinh dữ liệu có cấu trúc hoặc ngẫu nhiên]
    C --> D[Chạy hệ thống được kiểm thử]
    D --> E{Kiểm tra điều gì?}
    E --> F[Thuộc tính của kết quả]
    E --> G[Quan hệ giữa các lần chạy]
    E --> H[Crash, timeout, lỗi bất thường]
    F --> I{Phát hiện vi phạm?}
    G --> I
    H --> I
    I -- Có --> J[Thu nhỏ và tái hiện đầu vào]
    J --> K[Sửa lỗi và lưu kiểm thử hồi quy]
    I -- Chưa --> L[Mở rộng bộ sinh hoặc điều kiện thử]
```

Ví dụ một hệ thống nhận danh sách các bài học, tính số bài đã hoàn thành:

- **Thuộc tính:** số bài đã hoàn thành không âm và không vượt tổng số bài *nếu mỗi bài có một trạng thái hoàn thành duy nhất*.
- **Quan hệ biến đổi:** đổi thứ tự danh sách bài không làm đổi số bài hoàn thành; thêm một bài chưa hoàn thành không làm tăng số bài hoàn thành.
- **Fuzzing:** sinh danh sách dài, giá trị trùng, trạng thái lạ, trường thiếu, dữ liệu JSON hỏng hoặc chuỗi thao tác cập nhật bất thường để tìm crash và vi phạm thuộc tính.
- **Theo ví dụ:** với ba bài và hai bài hoàn thành, kết quả phải bằng 2.

Không nên xem một kỹ thuật là “cấp cao hơn” thay thế các kỹ thuật còn lại. Kết quả kiểm thử tốt phụ thuộc **đặc tả đúng, dữ liệu đại diện và khả năng quan sát lỗi**.

## 7. Mở rộng sang các bài toán khoa học máy tính

### 7.1. Cấu trúc dữ liệu: hàng đợi và ngăn xếp

Với ngăn xếp `push`/`pop`, có thể kiểm tra một chuỗi thao tác được sinh ra, so sánh với mô hình đơn giản là danh sách. Sau khi `push(x)` rồi `pop()` ngay, kết quả phải là `x` khi không có thao tác khác xen vào. Nhưng thuộc tính “push rồi pop trả lại toàn bộ trạng thái cũ” cần xét các hiệu ứng phụ như bộ đếm thao tác, log hoặc phiên bản dữ liệu; chỉ áp dụng cho **trạng thái logic** được mô tả trong hợp đồng.

Với hàng đợi FIFO, sinh chuỗi thêm và lấy phần tử nhưng phải quản lý trường hợp hàng đợi rỗng. Kiểm thử **stateful/model-based** thường phù hợp hơn việc sinh một danh sách đầu vào đơn giản.

### 7.2. Thuật toán: tổng tiền tố (prefix sum)

Cho dãy `a` gồm các số nguyên, định nghĩa `prefix[0] = 0` và `prefix[i+1] = prefix[i] + a[i]`. Các thuộc tính là:

- Độ dài mảng kết quả bằng độ dài đầu vào cộng một.
- Phần tử đầu tiên bằng 0.
- Với mọi `i` hợp lệ, `prefix[i+1] - prefix[i] == a[i]`.
- Phần tử cuối bằng tổng tất cả phần tử đầu vào.

**Không được tự thêm thuộc tính “mảng prefix tăng dần”** khi đầu vào có số âm: thuộc tính đó chỉ đúng nếu mọi `a[i] >= 0`. Điều kiện toán học là một phần của đặc tả kiểm thử.

### 7.3. Cơ sở dữ liệu: bất biến, ràng buộc và giao dịch

Hệ thống lưu tiến độ có thể yêu cầu mỗi cặp `(learner_id, lesson_id)` chỉ xuất hiện một lần. Thử sinh nhiều thao tác lưu lặp và xác nhận **ràng buộc duy nhất** được giữ sau mỗi giao dịch. Nếu hệ thống hỗ trợ retry, kiểm tra tác động idempotent theo ngữ nghĩa nghiệp vụ.

PBT thuần túy chỉ chạy trong bộ nhớ **không đủ** để chứng minh hành vi giao dịch khi nhiều tiến trình tranh chấp. Cần thêm kiểm thử tích hợp trên cơ sở dữ liệu thật hoặc môi trường đại diện, với cạnh tranh, rollback và lỗi kết nối.

### 7.4. Mạng và hệ phân tán: thứ tự, trùng lặp và thời điểm

Một dịch vụ nhận sự kiện qua mạng có thể gặp gửi lặp, trễ, đảo thứ tự hoặc mất kết nối. Bộ sinh trạng thái có thể tạo chuỗi sự kiện `create → update → retry → delete` rồi kiểm tra bất biến, chẳng hạn “không xác nhận một tiến độ thuộc tài khoản khác” và “gửi lại cùng khóa idempotency không tạo hai thao tác nghiệp vụ”.

Một số kết quả phụ thuộc thứ tự hoặc thời gian theo chủ đích. Vì thế **không giả định hoán vị mọi sự kiện đều giữ nguyên trạng thái**. Chỉ sử dụng quan hệ đổi thứ tự khi các thao tác thực sự giao hoán hoặc đặc tả cho phép.

### 7.5. Số thực và biểu diễn thông tin

Với số thực dấu phẩy động, tính kết hợp có thể không giữ chính xác:
`(a + b) + c` có thể khác `a + (b + c)` do làm tròn. Khi kiểm thử công thức, nên xác định sai số tuyệt đối/tương đối, phạm vi số, cách xử lý `NaN`, vô cực và giá trị âm 0. Không áp dụng `math.isclose` tùy tiện cho tiền tệ nếu yêu cầu nghiệp vụ sử dụng số thập phân cố định và quy tắc làm tròn cụ thể.

## 8. Quy trình thực hành từ đặc tả đến lỗi hồi quy

Một nhóm phát triển có thể tổ chức hoạt động như sau:

**Bước 1 — Chọn một hợp đồng quan trọng.** Ví dụ “hàm tính kết quả không làm mất phần tử”, “mã hóa giải mã được dữ liệu hợp lệ”, “API không cho phép truy cập tài nguyên không có quyền”.

**Bước 2 — Chia miền đầu vào.** Ghi rõ đầu vào hợp lệ, không hợp lệ, trường hợp biên và trạng thái hệ thống. Phân biệt lỗi cần trả về với hành vi không xác định theo đặc tả.

**Bước 3 — Viết thuộc tính và quan hệ biến đổi.** Dùng công thức, ví dụ nhỏ và giải thích vì sao chúng đúng. Tìm ít nhất một lỗi giả định mà mỗi câu `assert` có thể bắt.

**Bước 4 — Thiết kế bộ sinh.** Trộn dữ liệu ngẫu nhiên, dữ liệu cấu trúc và trường hợp biên cố định; chú ý các trường tương quan và dữ liệu có tính lịch sử.

**Bước 5 — Chạy ở nhiều quy mô.** Kiểm thử ngắn trong quá trình phát triển; số mẫu lớn hơn hoặc fuzzing theo thời gian trong pipeline riêng. Giới hạn tài nguyên, ghi thông tin tái hiện và bảo vệ môi trường thử.

**Bước 6 — Điều tra khi thất bại.** Thu nhỏ đầu vào, tái hiện trên đúng phiên bản, phân biệt lỗi chương trình với thuộc tính/quan hệ bị phát biểu sai. Khi lỗi liên quan trạng thái ngoài, ghi cả trình tự thao tác và cấu hình.

**Bước 7 — Sửa và lưu hồi quy.** Thêm trường hợp tối giản vào bộ kiểm thử cố định; giữ kiểm thử thuộc tính để ngăn các biến thể tương tự. Chỉ tăng số mẫu khi bộ sinh và kiểm tra thực sự giúp phát hiện lỗi.

### 8.1. Những chỉ số nên theo dõi

| Chỉ số | Có ích để biết | Không chứng minh được |
| --- | --- | --- |
| Số mẫu đã chạy | Ngân sách kiểm thử được dùng bao nhiêu | Mọi trường hợp đều đã được khám phá |
| Độ bao phủ dòng/nhánh | Phần mã nào đã được thực thi | Mọi kết quả ở phần mã đó đều đúng |
| Số lỗi độc lập tìm được | Có bao nhiêu nhóm lỗi được phát hiện | Hệ thống không còn lỗi khi chỉ số về 0 |
| Tỷ lệ dữ liệu hợp lệ được chấp nhận | Bộ sinh có tới được nghiệp vụ sâu không | Các đường xử lý sâu có logic đúng |
| Thời gian tái hiện và đầu vào tối giản | Mức độ dễ điều tra lỗi | Bản sửa đã bao phủ mọi biến thể |
| Tỷ lệ thất bại không ổn định | Tính lặp lại của bộ kiểm thử | Lỗi không ổn định là vô hại |

Một bộ fuzz sinh hàng triệu chuỗi không hợp lệ nhưng chỉ chạm một nhánh từ chối chưa chắc giá trị hơn một bộ sinh cấu trúc chạm được những kiểm tra sâu nhất. Khi xem chỉ số, luôn gắn với **phần hệ thống và rủi ro đang muốn kiểm tra**.

## 9. Sai lầm thường gặp

| Sai lầm | Vì sao có hại | Cách cải thiện |
| --- | --- | --- |
| Kiểm tra thuộc tính quá hiển nhiên | Hàm sai vẫn dễ vượt qua | Dùng nhiều thuộc tính độc lập và một vài kết quả đúng đã biết |
| Thuộc tính không có tiền điều kiện | Tạo thất bại giả với dữ liệu ngoài đặc tả | Ghi rõ miền hợp lệ; tạo dữ liệu đúng ràng buộc |
| Sinh dữ liệu hoàn toàn ngẫu nhiên | Phần lớn mẫu không tới được nhánh xử lý quan trọng | Kết hợp sinh cấu trúc, mutation và biên |
| Bắt mọi ngoại lệ rồi `pass` | Che giấu crash và lỗi logic | Chỉ bắt lỗi đầu vào được đặc tả; cho lỗi bất thường làm test fail |
| Không lưu seed hoặc đầu vào gây lỗi | Lỗi khó tái hiện | Lưu dữ liệu gây lỗi, seed, phiên bản và môi trường |
| Chỉ tăng số mẫu thay vì cải thiện oracle | Chạy lâu nhưng không phát hiện sai kết quả | Cải thiện thuộc tính và quan hệ có thể kiểm tra |
| So sánh số thực bằng `==` bất chấp làm tròn | Báo lỗi giả hoặc phụ thuộc môi trường | Dùng tiêu chí sai số phù hợp với miền bài toán |
| Coi coverage cao là chứng minh đúng | Có thể thực thi mọi nhánh mà không kiểm tra hành vi | Kết hợp coverage với bất biến và kết quả đúng |
| Không thử dữ liệu lặp, Unicode, giới hạn | Bỏ qua các lỗi rất thường gặp | Khai báo và sinh có chủ ý các lớp biên |
| Bỏ qua trạng thái và hiệu ứng phụ | Quan hệ biến đổi có thể sai do lịch sử thao tác | Xác định trạng thái ban đầu, thứ tự và ngữ nghĩa retry |

## 10. Bài tập thực hành

### Bài tập A — Bộ xử lý danh sách bài học

Một hàm `unique_lessons(ids)` nhận danh sách mã bài học nguyên dương, trả danh sách **không trùng và giữ thứ tự xuất hiện lần đầu**.

1. Viết ít nhất bốn ví dụ cố định: danh sách rỗng, chỉ một mã, hai mã giống nhau, nhiều mã khác nhau xen lẫn trùng.
2. Đề xuất ít nhất ba thuộc tính có thể chạy với nhiều danh sách được sinh. Hãy suy nghĩ về tính duy nhất, tập phần tử và thứ tự xuất hiện lần đầu.
3. Đề xuất quan hệ biến đổi khi thêm vào cuối danh sách một mã **đã có trong danh sách**. Khi nào quan hệ đó đúng?
4. Thử tạo một bản cài đặt sai bằng cách chuyển sang `set` rồi trả danh sách: thuộc tính nào phát hiện sai thứ tự?

**Gợi ý:** Nếu `ids = [4, 7, 4, 3]` thì kết quả phải là `[4, 7, 3]`. Chỉ kiểm tra độ dài và tập phần tử không bắt được lỗi đổi thứ tự.

### Bài tập B — Bộ giải mã thông điệp

Một API nhận JSON chứa `student_id` nguyên dương, `lesson_id` nguyên dương và `completed` boolean.

1. Chia đầu vào thành lớp hợp lệ, thiếu trường, sai kiểu, giá trị biên và JSON lỗi cú pháp.
2. Viết một vòng fuzz có seed cố định; chỉ bỏ qua **ngoại lệ từ chối dữ liệu có chủ đích**.
3. Thiết kế bộ sinh có cấu trúc để đi sâu vào nhánh xác thực thay vì chỉ sinh chuỗi rác.
4. Nêu cách lưu một mẫu lỗi tối giản và bổ sung nó vào bộ kiểm thử hồi quy.
5. Tách hai mệnh đề: “không crash với dữ liệu không hợp lệ” và “không chấp nhận dữ liệu không hợp lệ”; giải thích vì sao cả hai đều quan trọng.

### Bài tập C — Bài toán đường đi

Cho thuật toán đường đi ngắn nhất trong đồ thị có trọng số nguyên không âm.

1. Thiết kế một quan hệ biến đổi khi nhân mọi trọng số với số nguyên dương.
2. Nêu cách xử lý trường hợp không có đường đi.
3. Vì sao không nên so sánh chính xác **chuỗi đỉnh của đường đi** khi có hai đường đi cùng độ dài?
4. Với đồ thị rất nhỏ, hãy so sánh kết quả với một thuật toán tham chiếu độc lập để kiểm tra bổ sung.

## 11. Danh sách kiểm tra trước khi hoàn thành kiểm thử

- [ ] Thuộc tính, quan hệ biến đổi và điều kiện đầu vào được rút ra từ đặc tả.
- [ ] Có ví dụ cố định để xác nhận những hành vi quan trọng.
- [ ] Bộ sinh bao phủ giá trị thường gặp, biên, trùng lặp và dữ liệu lỗi.
- [ ] Dữ liệu được sinh thỏa các ràng buộc liên quan hoặc kiểm thử có chủ đích trường hợp vi phạm.
- [ ] Có nhiều thuộc tính độc lập; không chỉ kiểm tra chương trình nhất quán với chính nó.
- [ ] Khi gặp lỗi, công cụ báo được đầu vào, seed hoặc chuỗi thao tác để tái hiện.
- [ ] Chỉ chấp nhận những ngoại lệ đã được hợp đồng quy định.
- [ ] Có kiểm tra trạng thái, quyền truy cập và tính đúng đắn khi chức năng cần đến.
- [ ] Có kiểm thử riêng cho những hành vi mà PBT hoặc fuzzing trong bộ nhớ không thể bao phủ.
- [ ] Phản ví dụ tối giản đã trở thành kiểm thử hồi quy sau khi sửa lỗi.

**Ghi nhớ:** Kiểm thử theo thuộc tính hỏi **“điều gì phải đúng với rất nhiều đầu vào?”**; kiểm thử quan hệ biến đổi hỏi **“khi thay đổi đầu vào một cách có quy tắc, đầu ra phải liên hệ thế nào?”**; fuzzing hỏi **“những đầu vào hay chuỗi thao tác nào có thể làm hệ thống gặp lỗi?”**. Kết hợp cả ba với đặc tả rõ ràng và kiểm thử theo ví dụ giúp khám phá những lỗi khó thấy, đồng thời khiến kết quả kiểm thử có thể giải thích và tái hiện.
