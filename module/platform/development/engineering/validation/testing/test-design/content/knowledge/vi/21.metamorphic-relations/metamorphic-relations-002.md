# Thiết kế quan hệ giữa đầu vào gốc và đầu vào đã biến đổi

Trong nhiều hệ thống, rất khó biết chính xác đầu ra đúng của một đầu vào phức tạp. Một phép tính có nhiều quy tắc, một mô hình dự báo hoặc một luồng xử lý phụ thuộc nhiều dịch vụ có thể không có oracle đơn giản để xác định từng giá trị đầu ra. Tuy vậy, ta thường biết **mối quan hệ mà đầu ra phải giữ** khi đầu vào được biến đổi theo một cách có kiểm soát.

Kiểm thử dựa trên quan hệ biến đổi (Metamorphic Testing) khai thác chính mối quan hệ đó. Người kiểm thử chọn một đầu vào gốc, tạo một hoặc nhiều đầu vào mới bằng phép biến đổi đã xác định, chạy cùng hệ thống và kiểm tra quan hệ giữa các kết quả. Thay vì phải biết toàn bộ đầu ra chính xác, test xác minh một thuộc tính như tính bất biến, tính đơn điệu, tính cộng gộp, tính đối xứng hoặc tính idempotent.

Trong **VALIDATION_TESTING_TEST_DESIGN**, một test vẫn cần đầu vào, điều kiện áp dụng, kết quả kỳ vọng và khả năng truy vết tới yêu cầu. Vì vậy, quan hệ biến đổi phải được thiết kế như một quy tắc kiểm thử có thể giải thích và tái lập, không phải một phỏng đoán sau khi quan sát kết quả. Bài viết này hướng dẫn cách thiết kế quan hệ giữa đầu vào gốc và đầu vào đã biến đổi, xác định miền áp dụng, chọn phần đầu ra cần so sánh và chuyển quan hệ thành test case.

## 1. Ba thành phần của một quan hệ biến đổi

Một metamorphic test cơ bản có ba thành phần:

1. **Đầu vào gốc (source input):** dữ liệu ban đầu thuộc miền mà hệ thống hỗ trợ.
2. **Phép biến đổi đầu vào (input transformation):** quy tắc tạo đầu vào mới từ đầu vào gốc, ví dụ đổi thứ tự phần tử, tăng một giá trị hoặc lặp lại cùng yêu cầu.
3. **Quan hệ biến đổi (metamorphic relation):** điều kiện mà đầu ra gốc và đầu ra sau biến đổi phải thỏa mãn.

Gọi hệ thống được kiểm thử là `f`, đầu vào gốc là `x`, phép biến đổi là `T`, ta có hai lần xử lý:

\[
y = f(x), \qquad y' = f(T(x))
\]

Quan hệ biến đổi được viết tổng quát:

\[
R(y, y') = R(f(x), f(T(x)))
\]

Trong trường hợp đơn giản, quan hệ có thể yêu cầu hai đầu ra bằng nhau. Nhưng nhiều quan hệ khác yêu cầu đầu ra tăng theo một tỷ lệ, giữ nguyên một thuộc tính, hoặc có thứ tự nhất định. Vì vậy, không nên mặc định mọi phép biến đổi đều phải cho cùng kết quả.

### 1.1. Phân biệt phép biến đổi và quan hệ kỳ vọng

Phép biến đổi mô tả cách thay đầu vào. Quan hệ kỳ vọng mô tả điều gì phải đúng giữa các kết quả. Hai phần này phải được ghi riêng.

Ví dụ với chức năng tính tổng tiền hàng:

- Đầu vào gốc: giỏ hàng có hai dòng hàng.
- Phép biến đổi: hoán đổi thứ tự hai dòng hàng.
- Quan hệ kỳ vọng: tổng tiền hàng không thay đổi nếu chính sách không phụ thuộc thứ tự dòng.

Phép biến đổi là “hoán đổi thứ tự”; quan hệ là “tổng tiền bằng nhau”. Nếu chỉ ghi “test hoán đổi danh sách” mà không nói kết quả nào phải bất biến, test chưa có oracle rõ ràng.

### 1.2. Quan hệ không nhất thiết là bằng nhau

Một số ví dụ:

| Phép biến đổi đầu vào | Quan hệ kỳ vọng giữa đầu ra |
|---|---|
| Hoán đổi thứ tự các dòng hàng | Tổng tiền không đổi nếu thứ tự không có ý nghĩa |
| Tăng số lượng từ `q` lên `2q` | Thành tiền trước ưu đãi tăng gấp đôi nếu đơn giá và biểu giá không đổi |
| Tăng trọng lượng trong biểu phí đơn điệu | Phí không giảm nếu các điều kiện khác giữ nguyên |
| Lặp lại yêu cầu với cùng idempotency key | Chỉ có một giao dịch nghiệp vụ và không phát sinh side effect trùng |
| Chuẩn hóa khoảng trắng không có ý nghĩa trong truy vấn | Kết quả tìm kiếm tương đương theo chính sách chuẩn hóa |

Quan hệ phải xuất phát từ yêu cầu, hợp đồng hoặc bất biến đã được xác nhận. Không tự suy ra rằng hai đầu vào “trông giống nhau” thì hệ thống phải cho kết quả giống nhau.

## 2. Chọn đầu vào gốc phù hợp

Đầu vào gốc là nền để tạo đầu vào biến đổi và so sánh kết quả. Nếu đầu vào gốc không hợp lệ, không ổn định hoặc chứa trạng thái không rõ nguồn gốc, quan hệ kiểm tra có thể không còn ý nghĩa.

Một đầu vào gốc tốt nên:

- Thuộc miền dữ liệu và cấu trúc được hỗ trợ.
- Có tiền điều kiện rõ ràng, bao gồm actor, quyền và trạng thái hiện tại.
- Có dữ liệu đủ nhỏ để dễ hiểu nhưng vẫn kích hoạt đúng chức năng cần kiểm tra.
- Không chứa các yếu tố không liên quan làm thay đổi kết quả.
- Có thể tái tạo bằng fixture hoặc dữ liệu chuẩn bị được ghi lại.
- Có đầu ra quan sát được và phần dữ liệu cần so sánh xác định trước.

### 2.1. Tránh đầu vào gốc ở vùng chuyển tiếp nếu chưa kiểm soát

Giá trị ngay tại biên, trạng thái gần hạn chót hoặc giao dịch đang xử lý bất đồng bộ có thể hữu ích, nhưng dễ làm quan hệ biến đổi khó diễn giải. Nếu phép biến đổi làm đầu vào đi qua một biên nghiệp vụ, đầu ra có thể thay đổi đúng theo chính sách và không còn thỏa quan hệ bất biến dự kiến.

Ví dụ, nếu giỏ hàng được giảm giá khi tổng tiền đạt từ 500.000 đồng, việc nhân đôi số lượng có thể làm giỏ hàng đi từ dưới ngưỡng sang trên ngưỡng. Khi đó tổng tiền cuối cùng không nhất thiết tăng gấp đôi vì ưu đãi được kích hoạt. Nếu muốn kiểm tra quan hệ tuyến tính, hãy chọn đầu vào sao cho cả đầu vào gốc và đầu vào biến đổi vẫn ở cùng một vùng giá, hoặc chỉ so sánh thành tiền trước ưu đãi.

### 2.2. Ghi lại trạng thái và lịch sử ban đầu

Với hệ thống có trạng thái, đầu vào không chỉ là request. Nó còn bao gồm trạng thái dữ liệu, lịch sử giao dịch, đồng hồ, cấu hình và trạng thái của dịch vụ phụ thuộc.

Khi chạy hai nhánh của một metamorphic test, hãy dùng hai fixture độc lập nhưng tương đương hoặc khôi phục cả hai về cùng baseline. Nếu lần chạy đầu làm thay đổi tồn kho hoặc bộ đếm, lần chạy thứ hai không được dùng trạng thái đã bị thay đổi ngoài dự kiến.

## 3. Thiết kế phép biến đổi đầu vào

Phép biến đổi nên đủ cụ thể để tạo đầu vào mới một cách có thể lặp lại. Mỗi phép biến đổi cần nêu:

- Phần nào của đầu vào được thay đổi.
- Phần nào phải giữ nguyên.
- Điều kiện để đầu vào sau biến đổi vẫn hợp lệ.
- Biên hoặc giới hạn không được vượt qua.
- Phần đầu ra nào sẽ được so sánh.

### 3.1. Hoán vị (permutation)

Hoán vị thay đổi thứ tự phần tử trong một tập hoặc danh sách, trong khi giữ nguyên các phần tử và giá trị của chúng.

Ví dụ: đổi thứ tự các dòng hàng trong một đơn. Nếu quy tắc tính tổng không phụ thuộc thứ tự dòng, tổng tiền trước và sau hoán vị phải bằng nhau. Có thể so sánh tổng tiền, thuế và tổng số lượng; nếu hệ thống giữ thứ tự hiển thị, không yêu cầu toàn bộ response phải giống nhau.

Điều kiện áp dụng:

- Thứ tự không có ý nghĩa nghiệp vụ.
- Không có quy tắc ưu tiên, khuyến mãi theo vị trí hoặc xử lý “dòng đầu tiên”.
- Các dòng hàng được định danh ổn định để đối chiếu.

### 3.2. Tăng hoặc giảm theo tỷ lệ (scaling)

Phép biến đổi tỷ lệ thay một giá trị số theo hệ số, ví dụ tăng số lượng từ `q` lên `kq`. Quan hệ đầu ra có thể là tuyến tính hoặc đơn điệu, tùy quy tắc.

Ví dụ, thành tiền trước thuế của một dòng hàng bằng đơn giá nhân số lượng. Nếu đơn giá cố định và không có bậc giá, tăng số lượng gấp đôi phải làm thành tiền trước thuế tăng gấp đôi.

Điều kiện áp dụng:

- Số lượng sau biến đổi vẫn nằm trong giới hạn.
- Không vượt tồn kho hoặc hạn mức làm thay đổi hành vi.
- Không kích hoạt chiết khấu theo bậc hoặc phí cố định.
- So sánh đúng đại lượng có quan hệ tuyến tính, không so sánh một tổng đã chịu các chính sách phi tuyến.

### 3.3. Tăng/giảm đơn điệu

Phép biến đổi làm tăng hoặc giảm một yếu tố có thứ tự, chẳng hạn trọng lượng, khoảng cách hoặc mức sử dụng. Quan hệ có thể chỉ yêu cầu đầu ra không giảm hoặc không tăng.

Ví dụ, nếu biểu phí giao hàng quy định phí không giảm khi khoảng cách tăng trong cùng một vùng và cùng phương thức, có thể chọn hai khoảng cách `d1 < d2` và xác minh `fee(d1) <= fee(d2)`. Nếu biểu phí chia vùng hoặc có trần phí, cần giới hạn test trong cùng vùng và xem xét điều kiện áp dụng trần.

### 3.4. Bổ sung hoặc loại bỏ phần tử

Phép biến đổi thêm hoặc bỏ một phần tử trong danh sách. Quan hệ đầu ra có thể là tổng tăng theo đóng góp của phần tử mới, số lượng phần tử thay đổi đúng một đơn vị hoặc một thuộc tính không liên quan được giữ nguyên.

Ví dụ, thêm một dòng hàng có giá trị xác định vào giỏ hàng. Nếu không có phí cố định, khuyến mãi theo tổng đơn hoặc giới hạn số lượng, tổng tiền trước thuế phải tăng đúng bằng thành tiền của dòng mới.

### 3.5. Chuẩn hóa biểu diễn

Phép biến đổi thay đổi cách biểu diễn nhưng giữ nguyên ý nghĩa theo hợp đồng, ví dụ khoảng trắng đầu/cuối, chữ hoa/chữ thường hoặc dạng Unicode tương đương.

Ví dụ, nếu API tìm kiếm quy định từ khóa được chuẩn hóa bằng cách trim khoảng trắng ở hai đầu, truy vấn `"laptop"` và `" laptop "` phải cho cùng tập kết quả sau khi chuẩn hóa. Không áp dụng quan hệ này nếu khoảng trắng là một phần có ý nghĩa hoặc chính sách tìm kiếm chưa quy định.

### 3.6. Lặp lại cùng yêu cầu (repetition)

Phép biến đổi lặp lại cùng request hoặc gửi lại request với cùng khóa idempotency. Quan hệ thường áp dụng cho thao tác được thiết kế idempotent: trạng thái nghiệp vụ cuối cùng và số side effect không được nhân đôi.

Ví dụ, gửi hai lần yêu cầu tạo thanh toán với cùng idempotency key phải tạo tối đa một giao dịch thanh toán. Cần xác minh cả kết quả trả về, số giao dịch lưu và số lần gọi dịch vụ ngoài theo hợp đồng.

## 4. Xác định quan hệ đầu ra

Quan hệ đầu ra là phần quan trọng nhất của test. Hãy xác định dữ liệu nào phải bằng nhau, dữ liệu nào được phép thay đổi và cách so sánh.

### 4.1. Quan hệ bất biến (invariance)

Một thuộc tính không đổi sau phép biến đổi:

\[
g(f(x)) = g(f(T(x)))
\]

Trong đó `g` chọn phần đầu ra cần quan sát. Ví dụ, sau khi hoán vị dòng hàng, tổng tiền không đổi dù thứ tự danh sách trả về có thể khác.

### 4.2. Quan hệ tuyến tính hoặc tỷ lệ

Đầu ra biến đổi theo một hệ số đã biết:

\[
g(f(T_k(x))) = k \cdot g(f(x))
\]

Chỉ dùng khi quy tắc thực sự tuyến tính trong miền đang xét. Phí cố định, làm tròn, thuế theo bậc và chiết khấu có thể làm quan hệ không còn đúng.

### 4.3. Quan hệ đơn điệu

Nếu đầu vào tăng theo một thứ tự, đầu ra phải không giảm hoặc không tăng:

\[
x_1 \leq x_2 \Rightarrow g(f(x_1)) \leq g(f(x_2))
\]

Quan hệ này không yêu cầu biết chính xác đầu ra. Cần xác định rõ miền, đại lượng so sánh và ngoại lệ như trần, sàn hoặc vùng giá.

### 4.4. Quan hệ cộng gộp

Đầu ra của dữ liệu kết hợp có quan hệ với kết quả từng phần. Ví dụ, tổng trước thuế của giỏ hàng bằng tổng thành tiền trước thuế của các dòng nếu không có khoản điều chỉnh cấp đơn hàng.

Không mặc định `f(A + B) = f(A) + f(B)`. Quan hệ này có thể sai khi có phí cố định, chiết khấu theo tổng, giới hạn, thuế theo ngưỡng hoặc làm tròn ở cấp đơn hàng. Hãy xác định chính xác phần đầu ra và thứ tự áp dụng quy tắc.

### 4.5. Quan hệ idempotent

Lặp lại một thao tác với cùng định danh idempotency không làm tăng số lần tác động nghiệp vụ:

```text
state_after(first_request) = state_after(replay_same_request_with_same_key)
```

Đây là quan hệ về trạng thái và side effect, không chỉ về response. Hai response có thể khác metadata như thời điểm hoặc cờ “đã xử lý trước đó”, trong khi chỉ có một giao dịch được tạo.

### 4.6. Quan hệ tương đương sau chuẩn hóa

Nếu hai đầu vào được quy định là tương đương sau chuẩn hóa `N`, thì:

\[
N(x) = N(T(x)) \Rightarrow g(f(x)) = g(f(T(x)))
\]

Phải xác định rõ hàm chuẩn hóa và phần đầu ra được so sánh. Không xóa khác biệt có ý nghĩa như số 0 đầu trong mã định danh hoặc khoảng trắng bên trong chuỗi nếu hợp đồng yêu cầu giữ nguyên.

## 5. Điều kiện và giới hạn của quan hệ biến đổi

Một quan hệ thường chỉ đúng trong một miền xác định. Nếu không ghi điều kiện áp dụng, test có thể báo lỗi giả hoặc bỏ qua lỗi thật.

Với mỗi quan hệ, ghi rõ:

- **Domain:** tập đầu vào mà quan hệ được kỳ vọng đúng.
- **Preconditions:** trạng thái, actor, cấu hình và lịch sử cần có.
- **Transformation validity:** đầu vào sau biến đổi có còn hợp lệ không.
- **Exclusions:** điều kiện khiến quan hệ không áp dụng, như khuyến mãi theo bậc hoặc giới hạn tồn kho.
- **Output projection:** trường hoặc thuộc tính đầu ra được so sánh.
- **Tolerance:** sai số cho phép nếu đầu ra số có làm tròn hoặc tính gần đúng.
- **Side effects:** dữ liệu hoặc hành động ngoài đầu ra chính cần kiểm tra.

### 5.1. Không để phép biến đổi đi qua một ranh giới nghiệp vụ ngoài dự kiến

Giả sử phí giao hàng tăng theo khoảng cách trong cùng một vùng. Nếu phép biến đổi làm khoảng cách chuyển từ vùng nội thành sang vùng ngoại thành, biểu phí có thể đổi công thức. Quan hệ đơn điệu toàn cục chưa chắc còn đúng. Có hai lựa chọn:

1. Giới hạn đầu vào gốc và đầu vào biến đổi trong cùng một vùng để kiểm tra quy tắc nội vùng.
2. Thiết kế một quan hệ khác cho chuyển vùng, dựa trên chính sách giữa các vùng.

Không giữ nguyên quan hệ cũ rồi áp dụng ngoài miền đã xác nhận.

### 5.2. Xử lý số thực và làm tròn

Với đầu ra số, quan hệ bằng nhau tuyệt đối có thể không phù hợp do sai số biểu diễn hoặc quy tắc làm tròn. Cần chọn cách so sánh:

- So sánh số nguyên theo đơn vị nhỏ nhất, ví dụ đồng hoặc xu, nếu hệ thống quy định như vậy.
- So sánh với tolerance tuyệt đối hoặc tương đối nếu thuật toán dùng số thực gần đúng.
- So sánh sau khi áp dụng cùng quy tắc làm tròn nghiệp vụ.
- Không dùng tolerance tùy ý lớn đến mức che khuất sai lệch có ý nghĩa.

Với tiền tệ, nên xác định rõ đơn vị lưu, độ chính xác và thời điểm làm tròn. Nếu yêu cầu quy định làm tròn ở từng dòng rồi cộng tổng, không thể thay bằng cộng số thực chính xác rồi chỉ làm tròn một lần ở cuối.

## 6. Ví dụ thiết kế quan hệ cho chức năng tính giỏ hàng

Giả sử hệ thống tính thành tiền dòng hàng bằng đơn giá nhân số lượng, sau đó tính thuế theo chính sách. Trong phạm vi ví dụ, không có chiết khấu theo bậc, phí cố định hoặc giới hạn tồn kho.

### 6.1. Quan hệ hoán vị dòng hàng

**Đầu vào gốc:**

```json
{
  "items": [
    { "sku": "A", "unitPrice": 10000, "quantity": 2 },
    { "sku": "B", "unitPrice": 15000, "quantity": 1 }
  ]
}
```

**Phép biến đổi:** hoán đổi thứ tự hai phần tử trong `items`.

**Quan hệ kỳ vọng:** tổng tiền trước thuế và tổng số lượng theo SKU không đổi. Nếu API trả danh sách theo thứ tự nhập, thứ tự response có thể đổi; không so sánh toàn bộ JSON bằng phép so sánh chuỗi.

| Test ID | Đầu vào | Quan hệ kiểm tra |
|---|---|---|
| MR-CART-01A | A rồi B | Lưu tổng tiền và số lượng theo SKU làm kết quả gốc |
| MR-CART-01B | B rồi A | Tổng tiền và số lượng theo SKU phải giống 01A |

### 6.2. Quan hệ tỷ lệ số lượng

**Đầu vào gốc:** SKU A có đơn giá 10.000 đồng, số lượng 2.

**Phép biến đổi:** tăng số lượng lên 4, giữ nguyên đơn giá và các điều kiện khác.

**Quan hệ kỳ vọng:** thành tiền trước thuế của dòng hàng tăng gấp đôi. Không yêu cầu tổng thanh toán cuối cùng tăng gấp đôi nếu có thuế làm tròn hoặc ưu đãi cấp đơn hàng ngoài phạm vi giả định.

### 6.3. Quan hệ cộng gộp có điều kiện

Nếu tổng tiền trước thuế được định nghĩa là tổng thành tiền từng dòng và không có khoản điều chỉnh cấp đơn, có thể so sánh:

\[
subtotal(cart) = \sum_{i=1}^{n} lineSubtotal(item_i)
\]

Phép biến đổi thêm một dòng hàng mới có thành tiền `v` phải làm subtotal tăng đúng `v`. Nếu hệ thống có phí cố định hoặc giảm giá theo tổng đơn, chỉ áp dụng quan hệ này cho trường `subtotal` trước các khoản đó.

## 7. Ví dụ quan hệ cho tìm kiếm và xử lý văn bản

Giả sử hợp đồng tìm kiếm quy định từ khóa được trim khoảng trắng ở đầu/cuối và tìm kiếm không phân biệt chữ hoa/thường.

| Thành phần | Nội dung |
|---|---|
| Đầu vào gốc | `query = "Laptop"` |
| Biến đổi T1 | `query = " laptop "` |
| Biến đổi T2 | `query = "LAPTOP"` |
| Tiền điều kiện | Cùng người dùng, bộ lọc, dữ liệu chỉ mục và thời điểm snapshot |
| Quan hệ | Tập ID kết quả sau chuẩn hóa giống nhau |
| Bằng chứng | Danh sách ID, tổng số kết quả và bộ lọc áp dụng |

Nếu hệ thống có tìm kiếm theo cụm từ, dấu tiếng Việt hoặc phân biệt dấu, những phép biến đổi đó cần quy tắc riêng. Không suy rộng rằng mọi biến đổi về hoa/thường, dấu hoặc khoảng trắng đều phải bảo toàn kết quả.

## 8. Ví dụ quan hệ idempotent cho thao tác nghiệp vụ

Giả sử API tạo yêu cầu thanh toán hỗ trợ `Idempotency-Key`. Đầu vào gốc là request hợp lệ với khóa `PAY-REQ-1001`. Phép biến đổi là gửi lại cùng request với cùng khóa trong khoảng thời gian và điều kiện mà hợp đồng quy định.

Quan hệ cần kiểm tra:

- Chỉ có một giao dịch nghiệp vụ được tạo.
- Cùng một yêu cầu không tạo thêm lệnh thu tiền ở nhà cung cấp.
- Trạng thái đơn cuối cùng giống trạng thái sau lần xử lý đầu tiên.
- Response lần sau có thể cho biết kết quả đã được xử lý trước đó, nhưng phải trỏ tới cùng kết quả giao dịch theo hợp đồng.

Test phải dùng một fixture độc lập và kiểm tra số giao dịch, transaction reference, số lần gọi tích hợp và trạng thái đơn. Nếu gửi cùng payload nhưng dùng khóa idempotency khác, đó là một tình huống khác; không áp dụng quan hệ “chỉ một giao dịch” nếu hợp đồng cho phép mỗi khóa tạo một yêu cầu riêng.

## 9. Tổ chức một metamorphic test case

Một test case có thể được trình bày theo mẫu sau:

| Trường | Nội dung cần ghi |
|---|---|
| Test ID | Mã duy nhất, ví dụ `MR-CART-01` |
| Requirement ID | Yêu cầu hoặc bất biến làm cơ sở |
| Source input | Đầu vào gốc đầy đủ hoặc fixture ID |
| Transformation ID | Tên và phiên bản phép biến đổi |
| Transformation rule | Quy tắc tạo đầu vào biến đổi |
| Preconditions/domain | Miền, trạng thái, actor, cấu hình và giới hạn |
| Transformed input | Đầu vào sau biến đổi |
| Output projection | Trường hoặc thuộc tính lấy ra từ hai đầu ra |
| Metamorphic relation | Quan hệ cần đúng giữa hai kết quả |
| Tolerance | Quy tắc so sánh số hoặc kết quả gần đúng |
| Side-effect checks | Các tác động cần xác minh thêm |
| Evidence | Request, response, fixture, log, correlation ID và kết quả so sánh |
| Conclusion | Pass, fail hoặc inconclusive; ghi nguyên nhân |

### 9.1. Mẫu biểu diễn bằng cấu trúc dữ liệu

```yaml
test_id: MR-CART-01
requirement_id: REQ-CART-012
source:
  fixture_id: CART_TWO_LINES
transformation:
  id: TRANSFORM_ITEM_ORDER
  rule: Reverse the order of items; preserve every item field
preconditions:
  - Item order does not affect pricing policy
  - Same catalog and tax configuration
outputs:
  projection:
    - subtotal
    - quantities_by_sku
relation:
  type: invariant
  assertion: source.subtotal == transformed.subtotal AND source.quantities_by_sku == transformed.quantities_by_sku
evidence:
  - source_response
  - transformed_response
  - comparison_report
```

Ví dụ chỉ minh họa cách mô tả. Trong test thực tế, biểu thức so sánh cần dùng cú pháp của framework và phải xử lý đúng kiểu dữ liệu, thứ tự, làm tròn cũng như định dạng đầu ra.

## 10. Thiết kế nhiều phép biến đổi từ cùng đầu vào gốc

Một đầu vào gốc có thể tạo ra nhiều biến thể. Mỗi biến thể nên được nhận diện riêng để khi quan hệ thất bại, nhóm biết phép biến đổi nào làm lộ lỗi.

Ví dụ với một truy vấn tìm kiếm:

| Transformation ID | Thay đổi | Quan hệ dự kiến | Điều kiện |
|---|---|---|---|
| T-TRIM | Thêm khoảng trắng đầu/cuối | Tập kết quả không đổi | API quy định trim |
| T-CASE | Đổi chữ thường/thường hoa | Tập kết quả không đổi | Tìm kiếm không phân biệt hoa/thường |
| T-REPEAT | Lặp ký tự cuối | Không có quan hệ bất biến mặc định | Chỉ dùng để khảo sát phản ứng, không khẳng định kết quả giống |
| T-FILTER | Thêm bộ lọc đã xác định | Tập kết quả sau lọc là tập con của kết quả gốc | Bộ lọc chỉ loại kết quả |

Không phải mọi thay đổi đều cần một quan hệ bất biến. Với T-REPEAT, có thể chỉ kiểm tra hệ thống xử lý hợp lệ, không lỗi hoặc trả kết quả theo hợp đồng. Đừng ép một quan hệ metamorphic khi đặc tả không hỗ trợ.

### 10.1. Quan hệ giữa nhiều lần biến đổi

Nếu hai phép biến đổi độc lập và miền áp dụng cho phép, có thể kiểm tra từng phép riêng hoặc kết hợp chúng. Ví dụ, trim khoảng trắng và đổi chữ hoa/thường có thể được áp dụng theo hai thứ tự. Nếu chính sách chuẩn hóa quy định hai phép này giao hoán, kết quả sau `T_case(T_trim(x))` và `T_trim(T_case(x))` phải tương đương sau chuẩn hóa.

Tuy nhiên, không mặc định mọi phép biến đổi giao hoán hoặc có thể kết hợp. Một phép chuẩn hóa có thể làm mất thông tin mà phép sau cần. Hãy mô tả thứ tự và quan hệ hợp thành như một quy tắc riêng nếu đó là yêu cầu cần kiểm tra.

## 11. Kiểm soát trạng thái, tính ngẫu nhiên và thực thi bất đồng bộ

Metamorphic testing thường cần ít nhất hai lần chạy để so sánh. Nếu môi trường hoặc trạng thái thay đổi giữa hai lần, khác biệt đầu ra có thể không đến từ phép biến đổi.

### 11.1. Dùng fixture tương đương

Với hệ thống có trạng thái, tạo hai bản sao dữ liệu có cùng baseline. Chạy đầu vào gốc trên fixture A và đầu vào biến đổi trên fixture B. Không chạy tuần tự trên cùng một đối tượng nếu lần đầu đã thay đổi trạng thái làm ảnh hưởng lần sau, trừ khi chính sự thay đổi đó là một phần của quan hệ đang kiểm tra.

### 11.2. Cố định nguồn biến động

- Cố định đồng hồ hoặc dùng thời gian giả lập.
- Cố định seed nếu hệ thống có ngẫu nhiên.
- Dùng cùng phiên bản cấu hình, feature flag và dữ liệu tham chiếu.
- Stub hoặc sandbox dịch vụ ngoài nếu cần so sánh xác định.
- Chờ điều kiện hoàn tất bằng trạng thái hoặc sự kiện có thể quan sát, với timeout hữu hạn.
- Lưu build, môi trường, request, response và định danh tương quan.

### 11.3. Khi đầu ra có tính ngẫu nhiên

Một số hệ thống sinh gợi ý, xếp hạng hoặc kết quả gần đúng có tính ngẫu nhiên. Không nên đòi hỏi hai lần chạy cho đầu ra giống hệt nếu hợp đồng không bảo đảm tính xác định. Có thể thiết kế quan hệ trên thuộc tính thống kê hoặc giới hạn đã được đặc tả, chẳng hạn tỷ lệ lỗi dưới ngưỡng trong một số lần chạy, hoặc tập kết quả nằm trong một miền cho phép.

Khi dùng quan hệ thống kê, phải ghi số lần lặp, seed, mức tin cậy hoặc tiêu chí chấp nhận theo phương pháp đã chọn. Một lần chạy đơn lẻ không đủ để kết luận một phân phối xác suất đã thay đổi.

## 12. Phân tích thất bại của quan hệ biến đổi

Khi quan hệ không được thỏa mãn, không nên lập tức kết luận sản phẩm có lỗi. Trước hết xác định nguyên nhân:

1. Phép biến đổi có giữ đầu vào trong miền hợp lệ không?
2. Tiền điều kiện của quan hệ có được thỏa mãn ở cả hai lần chạy không?
3. Có yếu tố ẩn nào thay đổi như dữ liệu, thời gian, cache hoặc dịch vụ ngoài không?
4. Phần đầu ra được so sánh có đúng với quan hệ không?
5. Có sai số làm tròn, thứ tự hoặc metadata không liên quan làm phép so sánh thất bại không?
6. Quan hệ có thực sự được yêu cầu hoặc phê duyệt không?

Nếu quan hệ được xác nhận và các điều kiện đều đúng, lưu cặp đầu vào, hai đầu ra, fixture, cấu hình và bằng chứng. Sau đó thu nhỏ đầu vào hoặc phép biến đổi để tìm trường hợp tối thiểu vẫn làm quan hệ thất bại.

### 12.1. Phân loại kết quả

| Kết quả | Ý nghĩa | Hành động |
|---|---|---|
| Pass | Quan hệ được thỏa mãn trong lần chạy | Lưu bằng chứng và baseline |
| Fail | Quan hệ được xác nhận nhưng đầu ra vi phạm | Tạo defect và regression test |
| Invalid transformation | Đầu vào sau biến đổi vi phạm schema hoặc miền | Sửa phép biến đổi hoặc chuyển thành negative test riêng |
| Preconditions not met | Trạng thái hoặc điều kiện áp dụng không đúng | Sửa fixture hoặc đánh dấu lần chạy không hợp lệ |
| Inconclusive | Nhiễu, ngẫu nhiên hoặc bằng chứng chưa đủ | Lặp lại có kiểm soát hoặc thiết kế quan hệ phù hợp hơn |
| Specification gap | Không có căn cứ để xác định quan hệ kỳ vọng | Làm rõ yêu cầu trước khi kết luận |

## 13. Kết hợp quan hệ biến đổi với kỹ thuật thiết kế test khác

Metamorphic testing có thể bổ sung cho các kỹ thuật khác:

- **Phân lớp tương đương:** chọn đầu vào gốc đại diện trong một lớp, sau đó biến đổi để kiểm tra tính tương đương theo chính sách.
- **Giá trị biên:** chọn đầu vào gần biên và kiểm tra quan hệ chỉ trong miền mà quy tắc còn hiệu lực.
- **Bảng quyết định:** xác định điều kiện nào phải giữ cố định và điều kiện nào được biến đổi để kiểm tra quan hệ.
- **Chuyển trạng thái:** tạo hai lịch sử tương đương hoặc thay đổi một sự kiện để xác minh quan hệ trạng thái.
- **Kiểm thử theo rủi ro:** ưu tiên quan hệ liên quan đến tiền, quyền, dữ liệu quan trọng, tính duy nhất và tích hợp.
- **Property-based testing:** sinh nhiều đầu vào gốc và áp dụng các phép biến đổi đã định nghĩa; mỗi vi phạm cần được thu nhỏ và lưu lại.

Ví dụ, với quy tắc “mỗi idempotency key chỉ tạo một giao dịch”, property-based testing có thể sinh nhiều request hợp lệ, sau đó áp dụng phép biến đổi gửi lặp với cùng key. Kết quả cần kiểm tra số giao dịch và side effect, không chỉ so sánh response.

## 14. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Không tách phép biến đổi và quan hệ kỳ vọng | Không rõ test đang chứng minh điều gì | Ghi transformation và relation thành hai trường riêng |
| Tự giả định hai đầu vào phải cho cùng đầu ra | Báo lỗi giả khi quy tắc cho phép kết quả thay đổi | Xác định đúng quan hệ: bất biến, tỷ lệ, đơn điệu hoặc idempotent |
| Không ghi miền áp dụng | Phép biến đổi đi qua ngưỡng hoặc chính sách khác | Ghi domain, preconditions và exclusions |
| So sánh toàn bộ response | Metadata hoặc thứ tự không liên quan làm test thất bại | Chọn output projection và chuẩn hóa trước khi so sánh |
| Dùng đầu vào gốc không ổn định | Khác biệt không đến từ phép biến đổi | Dùng fixture, clock, seed và cấu hình cố định |
| Chạy hai nhánh trên cùng trạng thái đã bị thay đổi | Kết quả bị ảnh hưởng bởi lần chạy trước | Dùng fixture độc lập hoặc reset baseline |
| Bỏ qua làm tròn và sai số số học | Quan hệ số học thất bại giả hoặc che lỗi | Xác định đơn vị, tolerance và quy tắc làm tròn |
| Áp dụng quan hệ tuyến tính ngoài miền | Bỏ qua phí cố định, chiết khấu bậc hoặc giới hạn | Giới hạn miền hoặc thiết kế quan hệ khác |
| Xem mọi thất bại là defect | Không phân biệt lỗi sản phẩm, fixture và đặc tả | Phân loại invalid transformation, precondition và specification gap |
| Không chuyển phát hiện thành regression test | Lỗi có thể tái xuất hiện | Lưu cặp đầu vào, quan hệ, bằng chứng và test ID |

## 15. Quy trình thiết kế và checklist

1. **Chọn quy tắc hoặc yêu cầu:** xác định thuộc tính cần xác minh và nguồn phê duyệt.
2. **Chọn đầu vào gốc:** bảo đảm hợp lệ, đại diện và có thể tái lập.
3. **Định nghĩa miền:** ghi tiền điều kiện, trạng thái, giới hạn và ngoại lệ.
4. **Chọn phép biến đổi:** nêu rõ trường thay đổi, giá trị mới và phần được giữ nguyên.
5. **Xác định quan hệ đầu ra:** chọn thuộc tính so sánh và loại quan hệ phù hợp.
6. **Xác định phép chiếu và tolerance:** bỏ qua metadata không liên quan, áp dụng đúng quy tắc số học.
7. **Chuẩn bị hai lần chạy:** dùng fixture tương đương, cùng build, cấu hình và môi trường.
8. **Thực thi và so sánh:** ghi kết quả, side effect và bằng chứng tương quan.
9. **Phân tích sai lệch:** phân biệt defect, phép biến đổi không hợp lệ, thiếu tiền điều kiện và khoảng trống đặc tả.
10. **Truy vết và duy trì:** liên kết test với requirement, transformation ID, relation ID và lưu trường hợp hồi quy.

Trước khi hoàn tất thiết kế, hãy kiểm tra:

- Đầu vào gốc có hợp lệ và đại diện không?
- Phép biến đổi có thể tái lập và vẫn nằm trong miền được hỗ trợ không?
- Các điều kiện không liên quan có được giữ nguyên không?
- Quan hệ đầu ra có nguồn từ yêu cầu hoặc bất biến được xác nhận không?
- Đã xác định chính xác phần đầu ra cần so sánh chưa?
- Có xử lý đúng làm tròn, sai số và metadata không liên quan không?
- Hai lần chạy có dùng trạng thái và cấu hình tương đương không?
- Side effect và dữ liệu lưu có được kiểm tra khi cần không?
- Thất bại có thể được phân loại và thu nhỏ không?
- Test có ID, bằng chứng và liên kết truy vết đầy đủ không?

## 16. Kết luận

Thiết kế quan hệ giữa đầu vào gốc và đầu vào đã biến đổi cần xác định rõ ba thành phần: source input, transformation và metamorphic relation. Phép biến đổi tạo ra một đầu vào mới trong miền được hỗ trợ; quan hệ mô tả cách đầu ra phải giữ nguyên hoặc thay đổi theo quy tắc đã xác nhận.

Hãy chọn đầu vào gốc ổn định, ghi rõ miền và tiền điều kiện, xác định phần đầu ra cần so sánh và kiểm soát trạng thái giữa các lần chạy. Quan hệ có thể là bất biến, tuyến tính, đơn điệu, cộng gộp, idempotent hoặc tương đương sau chuẩn hóa; mỗi loại đều có giới hạn riêng. Khi một quan hệ thất bại, phân tích điều kiện, thu nhỏ trường hợp và chuyển phát hiện thành test hồi quy có khả năng tái lập và truy vết tới yêu cầu.
