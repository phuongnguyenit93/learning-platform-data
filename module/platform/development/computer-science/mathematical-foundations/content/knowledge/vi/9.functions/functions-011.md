# Đặc tả phép biến đổi dữ liệu bằng hàm

Trong module **Computer Science Mathematical Foundations**, hàm số cung cấp mô hình toán học để mô tả cách một giá trị đầu vào được ánh xạ thành một giá trị đầu ra. Khi xây dựng chương trình xử lý dữ liệu, ta cần nói rõ hàm nhận loại dữ liệu nào, chấp nhận những giá trị nào, trả về kết quả gì và phải bảo toàn những tính chất nào. **Đặc tả phép biến đổi dữ liệu bằng hàm** giúp chuyển yêu cầu nghiệp vụ thành một ánh xạ có miền xác định, đối miền, điều kiện và kết quả có thể kiểm tra.

## 1. Mô hình phép biến đổi bằng hàm

Một hàm `f` từ tập `D` sang tập `C` được ký hiệu:

```text
f: D → C
```

Trong đó:

- `D` là **miền xác định** (domain): tập các đầu vào mà hàm được định nghĩa.
- `C` là **đối miền** (codomain): tập giá trị mà kết quả được quy định sẽ thuộc về.
- Với mỗi `x ∈ D`, hàm gán đúng một giá trị `f(x) ∈ C`.

Điều kiện “đúng một giá trị” là điểm quan trọng: cùng một đầu vào không thể cho hai đầu ra khác nhau trong cùng một hàm toán học. Nhiều đầu vào khác nhau có thể cho cùng một đầu ra.

Ví dụ, phép đổi nhiệt độ từ độ C sang độ F có thể mô tả:

```text
f: ℝ → ℝ
f(c) = 9c/5 + 32
```

Với mỗi giá trị Celsius `c`, hàm trả về đúng một giá trị Fahrenheit. Ở đây cả miền xác định và đối miền đều là tập số thực.

Trong phần mềm, một phép biến đổi dữ liệu thường nhận một bản ghi, một đối tượng hoặc một cấu trúc dữ liệu và trả về một giá trị đã chuyển đổi. Có thể mô hình hóa nó bằng hàm từ tập các bản ghi đầu vào sang tập các bản ghi đầu ra.

## 2. Xác định miền và đối miền

Đặc tả tốt phải nêu rõ miền và đối miền, thay vì chỉ mô tả chung rằng hàm “xử lý dữ liệu”.

Ví dụ, xét phép tính giá sau giảm giá. Ta dùng số nguyên biểu diễn tiền theo đơn vị xu để tránh sai số số thực trong phép tính tiền:

```text
D = {(p, d) ∈ ℤ × ℤ | p ≥ 0 và 0 ≤ d ≤ 100}
C = ℤ≥0

discount: D → C
discount(p, d) = floor(p × (100 - d) / 100)
```

`p` là giá ban đầu theo xu, `d` là phần trăm giảm giá nguyên từ `0` đến `100`. Đối miền là các số nguyên không âm.

Ví dụ với `p = 10_001` xu và `d = 15`, kết quả là:

```text
floor(10_001 × 85 / 100) = 8_500 xu
```

Đặc tả cũng quy định rõ cách làm tròn xuống. Nếu nghiệp vụ yêu cầu làm tròn gần nhất hoặc một quy tắc tiền tệ khác, phải thay đổi công thức và ghi rõ quy tắc đó.

### 2.1. Miền xác định không nhất thiết là mọi giá trị của kiểu dữ liệu

Một hàm trong chương trình có thể nhận tham số kiểu `int`, nhưng không phải mọi số nguyên đều là đầu vào hợp lệ. Chẳng hạn, phần trăm giảm giá có kiểu `int` nhưng chỉ chấp nhận từ `0` đến `100`.

Vì vậy cần phân biệt:

- **Kiểu dữ liệu của tham số:** giới hạn biểu diễn do ngôn ngữ lập trình quy định.
- **Miền hợp lệ theo đặc tả:** tập con các giá trị thỏa điều kiện nghiệp vụ.

Viết rõ miền hợp lệ giúp tránh hiểu nhầm rằng hàm phải xử lý mọi giá trị mà kiểu dữ liệu có thể biểu diễn.

## 3. Đặc tả bằng tiền điều kiện và hậu điều kiện

Một phép biến đổi có thể được mô tả bằng cặp điều kiện:

- **Tiền điều kiện** `P(x)`: điều kiện đầu vào phải thỏa trước khi gọi hàm.
- **Hậu điều kiện** `Q(x, y)`: điều kiện kết quả `y` phải thỏa sau khi hàm xử lý đầu vào `x` thành công.

Ta có thể viết hợp đồng của hàm dưới dạng:

```text
{P(x)}  y = f(x)  {Q(x, y)}
```

Đối với hàm giảm giá ở trên:

```text
P(p, d): p ≥ 0 và 0 ≤ d ≤ 100
Q(p, d, y):
    y = floor(p × (100 - d) / 100)
    và 0 ≤ y ≤ p
```

Tiền điều kiện xác định những đầu vào được phép. Hậu điều kiện vừa mô tả chính xác công thức, vừa nêu một tính chất có thể kiểm tra của kết quả.

### 3.1. Hậu điều kiện nên đủ cụ thể

Phát biểu “hàm trả về giá sau giảm giá” chưa đủ để kiểm tra tính đúng. Ta cần biết:

- Phần trăm giảm được hiểu theo đơn vị nào.
- Giá đầu vào và đầu ra dùng đơn vị gì.
- Kết quả được làm tròn theo quy tắc nào.
- Có cho phép giá âm hoặc mức giảm ngoài khoảng `0` đến `100` không.

Càng nêu rõ những điểm có thể gây nhiều cách hiểu, đặc tả càng hữu ích cho người cài đặt và người kiểm thử.

## 4. Hàm toàn phần, hàm bộ phận và xử lý đầu vào sai

**Hàm toàn phần** trên miền `D` là hàm có kết quả được xác định cho mọi phần tử thuộc `D`.

```text
∀x ∈ D, tồn tại duy nhất y ∈ C sao cho f(x) = y
```

**Hàm bộ phận** chỉ được xác định trên một phần của tập đầu vào dự kiến. Ví dụ, phép chia `f(a, b) = a / b` trên số thực không xác định khi `b = 0`.

Trong thiết kế phần mềm, có hai cách phổ biến để xử lý đầu vào ngoài miền:

1. Quy định rõ hàm chỉ được gọi khi tiền điều kiện đúng; vi phạm tiền điều kiện là lỗi của bên gọi.
2. Mở rộng kiểu đầu ra để biểu diễn trường hợp thất bại, chẳng hạn `Option`, `Maybe`, `Result` hoặc `Either`.

Ví dụ, thay vì mô tả phép chia là hàm không xác định khi mẫu số bằng `0`, ta có thể đặc tả một hàm toàn phần:

```text
safeDivide: ℝ × ℝ → Result(ℝ, DivisionError)

safeDivide(a, b) =
    Ok(a / b),       nếu b ≠ 0
    Error(DivisionError), nếu b = 0
```

Trong mô hình này, mọi cặp số thực đều có một kết quả thuộc kiểu `Result`. Hàm không che giấu trường hợp lỗi và không cần giả định mẫu số luôn khác `0`.

## 5. Tính xác định và tính thuần

Đặc tả còn có thể quy định cách hàm phụ thuộc vào đầu vào và trạng thái bên ngoài.

**Tính xác định (deterministic):** cùng một đầu vào trong cùng điều kiện thực thi luôn tạo ra cùng một đầu ra. Hàm toán học vốn có tính chất này; chương trình sử dụng thời gian hiện tại, số ngẫu nhiên hoặc dữ liệu bên ngoài cần ghi rõ những giá trị đó là đầu vào hoặc trạng thái môi trường.

**Hàm thuần (pure function):** kết quả chỉ phụ thuộc vào các tham số đầu vào và hàm không gây tác dụng phụ quan sát được. Hàm thuần không sửa dữ liệu bên ngoài, không ghi file, không gửi mạng và không thay đổi trạng thái dùng chung.

Ví dụ, phép tính giảm giá theo `p` và `d` là hàm thuần nếu chỉ tính và trả về kết quả. Một hàm vừa tính giá vừa ghi giao dịch vào cơ sở dữ liệu có thêm tác dụng phụ; nên đặc tả riêng phần tính toán và phần lưu dữ liệu để mỗi trách nhiệm dễ kiểm tra.

## 6. Bảo toàn tính chất của dữ liệu

Một phép biến đổi thường phải giữ lại một số tính chất của đầu vào hoặc tạo ra một cấu trúc đầu ra hợp lệ. Những tính chất này có thể được viết thành điều kiện trong hậu điều kiện.

Ví dụ, hàm chuẩn hóa mã định danh theo một quy ước cụ thể:

```text
normalize: Identifier → Identifier
```

Gọi `CanonicalIdentifier` là tập con của `Identifier` gồm các mã đã ở dạng chuẩn. Nếu quy ước là loại bỏ khoảng trắng ở hai đầu và chuyển chữ cái ASCII thành chữ thường, ta có thể đặc tả rằng đầu ra luôn thuộc `CanonicalIdentifier`:

- Kết quả không chứa khoảng trắng ASCII ở đầu hoặc cuối.
- Các chữ cái ASCII trong kết quả đều là chữ thường.
- Các ký tự ở giữa được giữ nguyên theo quy tắc đã nêu.
- Chuẩn hóa hai lần không làm thay đổi kết quả: `normalize(normalize(x)) = normalize(x)`.

Thuộc tính cuối được gọi là **lũy đẳng (idempotence)**. Vì `CanonicalIdentifier ⊆ Identifier`, kết quả của lần gọi đầu vẫn là đầu vào hợp lệ cho lần gọi tiếp theo. Tính chất này thường hữu ích với các phép chuẩn hóa: áp dụng một lần hay nhiều lần đều cho cùng kết quả. Đặc tả phải định nghĩa chính xác `Identifier` và cách xử lý Unicode nếu chương trình hỗ trợ nhiều bảng chữ cái; không nên tự suy ra quy tắc từ tên hàm.

### 6.1. Một số tính chất có thể đặc tả

| Tính chất | Biểu thức minh họa | Ý nghĩa |
|---|---|---|
| Miền đầu ra | `f(x) ∈ C` | Kết quả luôn thuộc đối miền |
| Bảo toàn thứ tự | `x₁ ≤ x₂ ⇒ f(x₁) ≤ f(x₂)` | Đầu vào tăng thì đầu ra không giảm |
| Lũy đẳng | `f(f(x)) = f(x)` | Áp dụng lại không đổi kết quả |
| Bảo toàn khóa | `key(f(x)) = key(x)` | Phép biến đổi không làm đổi khóa |
| Bảo toàn số lượng | `|f(X)| = |X|` | Số phần tử được giữ nguyên, khi điều kiện phù hợp |

Không phải phép biến đổi nào cũng cần các tính chất này. Chỉ đưa vào đặc tả những yêu cầu thực sự thuộc nghiệp vụ hoặc mục tiêu toán học của bài toán.

## 7. Biến đổi một tập hoặc một danh sách dữ liệu

Khi áp dụng một hàm `f` cho từng phần tử của tập `X`, ta nhận được ảnh của tập qua hàm:

```text
f[X] = {f(x) | x ∈ X}
```

Đây là tập các kết quả khác nhau. Nếu hai đầu vào cho cùng đầu ra, tập kết quả chỉ chứa giá trị đó một lần.

Với danh sách, phép `map` giữ thứ tự và số lượng phần tử theo vị trí:

```text
map(f, [x₁, x₂, ..., xₙ])
= [f(x₁), f(x₂), ..., f(xₙ)]
```

Ví dụ:

```java
List<Integer> doubled = values.stream()
    .map(x -> 2 * x)
    .toList();
```

Đặc tả của phép biến đổi này có thể nói: danh sách đầu ra có cùng độ dài với đầu vào; phần tử ở vị trí `i` bằng hai lần phần tử đầu vào ở vị trí `i`; thứ tự phần tử được giữ nguyên.

### 7.1. Phân biệt `map`, `filter` và `reduce`

Ba phép xử lý danh sách thường được kết hợp, nhưng có ý nghĩa khác nhau:

- `map(f)`: biến đổi từng phần tử bằng một hàm `f`.
- `filter(P)`: giữ lại các phần tử thỏa vị từ `P`.
- `reduce` hoặc `fold`: kết hợp các phần tử thành một kết quả bằng một phép gộp.

Ví dụ, từ danh sách điểm số, có thể dùng `filter` để giữ điểm hợp lệ, `map` để đổi thang điểm, rồi `reduce` để tính tổng. Mỗi bước có một đặc tả riêng; kết hợp chúng giúp xác định rõ luồng biến đổi dữ liệu.

## 8. Hợp thành các phép biến đổi

Cho hai hàm:

```text
f: A → B
g: B → C
```

Ta có thể hợp thành chúng thành hàm:

```text
g ∘ f: A → C
(g ∘ f)(x) = g(f(x))
```

Thứ tự thực hiện là `f` trước, sau đó `g`. Miền đầu ra của `f` phải phù hợp với miền đầu vào của `g`.

Ví dụ, một quy trình nhập dữ liệu có thể gồm:

1. `parse`: chuyển chuỗi thành cấu trúc dữ liệu có kiểu.
2. `validate`: kiểm tra các trường bắt buộc và ràng buộc miền.
3. `transform`: chuyển dữ liệu hợp lệ sang mô hình nội bộ.

Nếu mỗi hàm có miền và đối miền rõ ràng, ta kiểm tra được các đầu ra của bước trước có thể đưa vào bước sau hay không. Với hàm trả về `Result`, bước tiếp theo cần xử lý cả trường hợp thành công và lỗi.

Phép hợp thành có tính kết hợp:

```text
h ∘ (g ∘ f) = (h ∘ g) ∘ f
```

với điều kiện các miền và đối miền tương thích. Tính chất này cho phép nhóm các bước biến đổi mà không làm thay đổi hàm tổng thể.

## 9. Ví dụ đặc tả đầy đủ bằng mã

Xét phép biến đổi giá sau giảm giá, với đầu vào là số xu và phần trăm nguyên. Một phiên bản Java có thể biểu diễn rõ hợp đồng bằng kiểm tra đầu vào:

```java
long discountedPrice(long priceCents, int percent) {
    if (priceCents < 0 || percent < 0 || percent > 100) {
        throw new IllegalArgumentException("Invalid price or discount");
    }
    return priceCents * (100L - percent) / 100L;
}
```

Đặc tả toán học tương ứng:

```text
Đầu vào:
    priceCents ∈ ℤ, priceCents ≥ 0
    percent ∈ ℤ, 0 ≤ percent ≤ 100

Đầu ra:
    result ∈ ℤ
    result = floor(priceCents × (100 - percent) / 100)
    0 ≤ result ≤ priceCents
```

Trong mã trên, phép nhân dùng `long`; nếu giá trị có thể lớn đến mức tích `priceCents × (100 - percent)` vượt giới hạn `long`, cần bổ sung tiền điều kiện về giới hạn hoặc dùng kiểu số lớn/chiến lược tính toán tránh tràn. Đặc tả toán học trên số nguyên không tự động bảo đảm mọi phép tính máy đều không tràn.

Ví dụ này cho thấy đặc tả cần xét cả mô hình toán học lẫn giới hạn biểu diễn của môi trường cài đặt.

## 10. Đặc tả hàm bằng bảng

Với một hàm xử lý dữ liệu, bảng sau giúp người đọc nhanh chóng xác định hợp đồng:

| Thành phần | Câu hỏi cần trả lời | Ví dụ với hàm giảm giá |
|---|---|---|
| Tên và mục đích | Hàm thực hiện việc gì? | Tính giá sau giảm |
| Đầu vào | Có tham số nào? | `priceCents`, `percent` |
| Miền hợp lệ | Giá trị nào được chấp nhận? | `priceCents ≥ 0`, `0 ≤ percent ≤ 100` |
| Đối miền | Kết quả thuộc kiểu/tập nào? | Số nguyên không âm |
| Hậu điều kiện | Kết quả phải thỏa điều gì? | Công thức làm tròn xuống và `result ≤ priceCents` |
| Lỗi | Khi đầu vào sai thì sao? | Ném lỗi hoặc trả `Result` lỗi |
| Tác dụng phụ | Có sửa trạng thái bên ngoài không? | Không, nếu là hàm thuần |

Không phải mọi hàm đều cần bảng dài như vậy. Với phép biến đổi đơn giản, một định nghĩa toán học và một câu về miền đầu vào có thể đủ; với nghiệp vụ phức tạp, bảng giúp tránh bỏ sót điều kiện.

## 11. Kiểm tra một đặc tả

Trước khi cài đặt hoặc đánh giá hàm, hãy kiểm tra các điểm sau:

1. **Miền xác định rõ ràng:** có nêu mọi ràng buộc của đầu vào không?
2. **Đối miền rõ ràng:** kết quả thuộc kiểu hoặc tập giá trị nào?
3. **Tính duy nhất:** mỗi đầu vào hợp lệ có đúng một kết quả theo đặc tả không?
4. **Hậu điều kiện có thể kiểm tra:** có mô tả kết quả bằng công thức hoặc tính chất cụ thể không?
5. **Trường hợp biên:** đầu vào rỗng, bằng `0`, ở giới hạn hoặc có giá trị cực lớn được xử lý thế nào?
6. **Lỗi được mô hình hóa:** hàm từ chối đầu vào sai hay trả về kiểu kết quả có thể chứa lỗi?
7. **Tác dụng phụ:** hàm có sửa dữ liệu gốc hoặc trạng thái bên ngoài không?
8. **Tính tương thích khi hợp thành:** đầu ra của bước trước có thuộc miền đầu vào bước sau không?

## 12. Những lỗi thường gặp

1. **Chỉ nêu kiểu dữ liệu mà không nêu miền hợp lệ:** kiểu `int` không nói phần trăm giảm phải nằm trong `0..100`.
2. **Không phân biệt miền và đối miền:** miền mô tả đầu vào; đối miền mô tả nơi kết quả được phép thuộc về.
3. **Đặc tả mơ hồ về làm tròn và đơn vị:** tiền, thời gian và kích thước cần đơn vị cùng quy tắc làm tròn rõ ràng.
4. **Bỏ qua trường hợp lỗi:** nếu phép toán không xác định trên một số đầu vào, cần giới hạn miền hoặc mở rộng kiểu kết quả.
5. **Cho rằng hàm trong chương trình luôn thuần:** hàm có thể đọc đồng hồ, truy cập mạng hoặc thay đổi trạng thái; phải ghi rõ nếu điều đó ảnh hưởng kết quả.
6. **Đặc tả hậu điều kiện quá yếu:** nói “trả về dữ liệu đã xử lý” không đủ để xác nhận kết quả đúng.
7. **Bỏ qua tràn số và giới hạn biểu diễn:** công thức đúng trên số nguyên toán học có thể không đúng với số nguyên máy.
8. **Hợp thành hàm không tương thích:** kiểu đầu ra của hàm trước phải phù hợp với miền của hàm sau.

## 13. Tự kiểm tra

1. Trong ký hiệu `f: D → C`, `D` và `C` có ý nghĩa gì? Đáp án: `D` là miền xác định, `C` là đối miền.
2. Tại sao một hàm phải gán đúng một đầu ra cho mỗi đầu vào trong miền? Vì đó là điều kiện để quan hệ ánh xạ là một hàm.
3. Tiền điều kiện và hậu điều kiện khác nhau thế nào? Tiền điều kiện ràng buộc đầu vào; hậu điều kiện mô tả kết quả khi xử lý thành công.
4. Làm thế nào biểu diễn đầu vào không hợp lệ mà không để hàm bộ phận? Có thể mở rộng đối miền bằng `Option` hoặc `Result` để mọi đầu vào đều có kết quả được mô tả.
5. Hàm thuần có đặc điểm gì? Kết quả chỉ phụ thuộc tham số và hàm không tạo tác dụng phụ quan sát được.
6. `map` khác `filter` thế nào? `map` biến đổi từng phần tử; `filter` chọn phần tử thỏa điều kiện.
7. Khi hợp thành `g ∘ f`, hàm nào chạy trước? `f` chạy trước, rồi đến `g`.
8. Vì sao cần xét tràn số khi chuyển đặc tả toán học thành mã? Vì kiểu số máy có giới hạn biểu diễn, nên phép tính có thể vượt miền dù công thức toán học vẫn xác định.

Đặc tả phép biến đổi dữ liệu bằng hàm bắt đầu từ việc xác định chính xác đầu vào và đầu ra, sau đó bổ sung tiền điều kiện, hậu điều kiện và các tính chất cần bảo toàn. Khi mỗi bước biến đổi có hợp đồng rõ ràng, ta có thể cài đặt, kiểm thử, chứng minh và hợp thành chúng thành một quy trình xử lý dữ liệu đáng tin cậy.
