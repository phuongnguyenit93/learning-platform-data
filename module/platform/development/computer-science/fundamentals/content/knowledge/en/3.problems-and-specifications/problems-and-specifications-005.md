# Ví dụ chuẩn, trường hợp biên và đầu vào không hợp lệ

> **Chương:** Bài toán và đặc tả  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; liên hệ đến cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

Giả sử một hàm tính phí giao hàng trả về **15.000 đồng** cho kiện hàng nặng 500 gram. Kết quả đó có đúng không? Nếu đúng, liệu hàm có đúng với kiện nặng 1.000 gram, 1.001 gram, 0 gram hay giá trị đầu vào là chuỗi \`"500"\`? Một kết quả đúng ở trường hợp quen thuộc chưa cho ta câu trả lời.

Khi biến yêu cầu thành chương trình, chúng ta cần xác định rõ **đầu vào nào được chấp nhận**, **kết quả nào là đúng** và **hệ thống phải phản ứng ra sao với đầu vào ngoài phạm vi**. Ba nhóm ca thử — *ví dụ chuẩn*, *trường hợp biên* và *đầu vào không hợp lệ* — giúp kiểm tra ba khía cạnh khác nhau của đặc tả.

Sau bài này, bạn có thể:

1. Viết đặc tả đầu vào, đầu ra, tiền điều kiện, quy tắc xử lý và hành vi lỗi của một chức năng.
2. Phân biệt ví dụ chuẩn, trường hợp biên, đầu vào không hợp lệ và trường hợp hợp lệ nhưng cho kết quả “không tìm thấy”.
3. Chọn ca thử bằng **phân hoạch lớp tương đương** và **phân tích giá trị biên**.
4. Xây dựng bảng kiểm thử với kết quả kỳ vọng được suy ra **độc lập từ đặc tả**.
5. Viết kiểm thử tự động và giải thích giới hạn bằng chứng mà các bài kiểm thử cung cấp.
6. Áp dụng cách chọn ca thử khi học thuật toán, cấu trúc dữ liệu, biểu diễn thông tin, hệ điều hành, mạng và cơ sở dữ liệu.

## 1. Từ bài toán tự nhiên đến đặc tả có thể kiểm tra

Yêu cầu “Tính phí giao hàng theo cân nặng” chưa đủ để lập trình nhất quán. Người viết mã có thể hiểu rằng 1 kg được miễn phí, người khác tính phí cố định; một người cho phép cân nặng 0, người khác từ chối. Nếu không có quy tắc được thống nhất, rất khó phân biệt **lỗi lập trình** với **yêu cầu chưa được làm rõ**.

Một đặc tả tốt cần trả lời:

| Thành phần | Câu hỏi | Ví dụ cần làm rõ |
|---|---|---|
| Đầu vào | Có những tham số nào, kiểu dữ liệu và đơn vị là gì? | Số nguyên gram, không phải số thực kilogram |
| Miền hợp lệ | Giá trị nào có ý nghĩa đối với chức năng? | Từ 1 đến 50.000 gram, bao gồm hai đầu mút |
| Đầu ra | Hàm trả về gì, đơn vị nào? | Một số nguyên biểu diễn số đồng Việt Nam |
| Quy tắc | Các ngưỡng được tính như thế nào? | 1.000 gram thuộc mức phí thứ nhất |
| Hành vi lỗi | Đầu vào sai kiểu hoặc ngoài miền xử lý thế nào? | Từ chối bằng loại ngoại lệ đã quy định |
| Phạm vi | Có điều gì chưa được tính đến? | Chưa có khuyến mại, vùng giao hàng, bảo hiểm |

Đặc tả cần nhất quán giữa **tiền điều kiện** (điều kiện đối với đầu vào), **hậu điều kiện** (cam kết về đầu ra khi xử lý thành công) và **hợp đồng lỗi** (điều xảy ra khi đầu vào không đáp ứng điều kiện).

Trong thực hành có hai lựa chọn thiết kế phổ biến:

- **Hàm chỉ hoạt động trên miền hợp lệ:** người gọi phải bảo đảm tiền điều kiện; hành vi ngoài miền có thể không được quy định. Đừng suy diễn rằng hàm bắt buộc kiểm tra và báo lỗi.
- **Hàm kiểm tra đầu vào tại ranh giới:** hợp đồng quy định cả lỗi trả về hoặc ngoại lệ khi gặp dữ liệu không hợp lệ.

Bài này chọn lựa chọn thứ hai để kiểm tra được cả hành vi thành công và từ chối. Trong một hệ thống thực, API có thể chuyển ngoại lệ thành phản hồi HTTP; quy tắc chuyển đổi đó thuộc **đặc tả lớp API**, không tự nhiên suy ra từ một hàm Python.

### 1.1. Đặc tả mẫu: \`shipping_fee(weight_grams)\`

Giả sử một cửa hàng dùng quy tắc **minh họa** sau, chưa xét địa điểm giao hàng:

- Đầu vào \`weight_grams\` phải là **số nguyên Python đúng kiểu \`int\`**, từ **1** đến **50.000** gram (bao gồm hai đầu mút). Đặc tả cố ý không chấp nhận \`bool\`, dù trong Python \`bool\` là kiểu con của \`int\`.
- Nếu **1 ≤ cân nặng ≤ 1.000**, phí là **15.000 đồng**.
- Nếu **1.001 ≤ cân nặng ≤ 5.000**, phí là **25.000 đồng**.
- Nếu **5.001 ≤ cân nặng ≤ 50.000**, phí là **45.000 đồng**.
- Nếu sai kiểu dữ liệu, hàm phải phát sinh **\`TypeError\`**; nếu đúng kiểu số nguyên nhưng ngoài khoảng hợp lệ, hàm phải phát sinh **\`ValueError\`**.
- Khi thành công, trả về một số nguyên không âm theo đơn vị **đồng**. Không có bước làm tròn, cộng thuế, giảm giá hoặc quy đổi đơn vị.

Trong ký hiệu toán học, với miền đầu vào hợp lệ \(D=\{w\in\mathbb{Z}\mid 1\leq w\leq 50000\}\):

\[
f(w)=
\begin{cases}
15000 & \text{khi } 1\leq w\leq 1000,\\
25000 & \text{khi } 1000<w\leq 5000,\\
45000 & \text{khi } 5000<w\leq 50000.
\end{cases}
\]

Lưu ý biểu thức \(f(w)\) **chỉ mô tả kết quả của đầu vào hợp lệ**; phần ngoài miền được xử lý theo hợp đồng lỗi ở trên. Việc ghi cụ thể dấu \(\leq\) và \(<\) ngăn tranh cãi về 1.000 và 5.000 gram.

## 2. Ba nhóm ca kiểm tra và mục đích của mỗi nhóm

### 2.1. Ví dụ chuẩn: xác nhận luồng xử lý thông thường

**Ví dụ chuẩn** là trường hợp hợp lệ, đại diện cho hành vi bình thường của chức năng. Nó giúp người đọc hiểu quy tắc được áp dụng ra sao và cung cấp “mốc” để đối chiếu kết quả.

Với đặc tả tính phí:

| Ví dụ chuẩn | Vì sao chọn | Kết quả kỳ vọng |
|---|---|---|
| 350 gram | Đại diện bậc phí nhẹ | 15.000 đồng |
| 2.400 gram | Đại diện bậc phí trung bình | 25.000 đồng |
| 12.000 gram | Đại diện bậc phí nặng | 45.000 đồng |

Nếu chỉ kiểm tra 350 gram, ta chưa có bằng chứng rằng hai mức phí còn lại được cài đặt đúng. Nếu chỉ kiểm tra cả ba giá trị này, ta vẫn chưa biết hàm xử lý đúng **ngay tại các ngưỡng** hay không.

Một ví dụ chuẩn được chọn có chủ đích, không nhất thiết là giá trị bất kỳ ngẫu nhiên. Nó cần đại diện cho **một quy tắc hoặc một nhánh xử lý có ý nghĩa**.

### 2.2. Trường hợp biên: nơi điều kiện dễ bị lệch một đơn vị

**Trường hợp biên** nằm tại hoặc sát ranh giới của miền đầu vào, một nhóm, một giới hạn tài nguyên hoặc một điều kiện chuyển nhánh. Lỗi ở đây thường do dùng \`<\` thay vì \`<=\`, quên dãy rỗng, tính nhầm chỉ số cuối, hoặc bỏ sót chuyển trạng thái.

Với đơn vị gram là số nguyên, quanh ngưỡng 1.000 nên thử **999, 1.000, 1.001**; quanh 5.000 nên thử **4.999, 5.000, 5.001**. Hai ranh giới miền toàn cục cần có **0, 1, 2** và **49.999, 50.000, 50.001**. Nếu dữ liệu liên tục, cách chọn “sát biên” phải tính đến độ chính xác đo và quy định làm tròn; không thể máy móc cộng/trừ 1 đối với mọi kiểu dữ liệu.

Ví dụ:

| Điểm kiểm tra | Đầu vào | Kết quả kỳ vọng | Lý do |
|---|---:|---|---|
| Dưới miền hợp lệ | 0 | \`ValueError\` | Không có kiện 0 gram theo hợp đồng này |
| Bắt đầu miền hợp lệ | 1 | 15.000 | Kiểm tra bao gồm đầu mút dưới |
| Sát ngưỡng thứ nhất | 999 | 15.000 | Kiểm tra phía trước ngưỡng |
| Đúng ngưỡng thứ nhất | 1.000 | 15.000 | Đầu mút vẫn thuộc bậc nhẹ |
| Ngay sau ngưỡng thứ nhất | 1.001 | 25.000 | Chuyển sang bậc trung bình |
| Sát ngưỡng thứ hai | 4.999 | 25.000 | Kiểm tra phía trước ngưỡng |
| Đúng ngưỡng thứ hai | 5.000 | 25.000 | Đầu mút vẫn thuộc bậc trung bình |
| Ngay sau ngưỡng thứ hai | 5.001 | 45.000 | Chuyển sang bậc nặng |
| Đầu mút trên | 50.000 | 45.000 | Giá trị lớn nhất được chấp nhận |
| Ngay ngoài đầu mút trên | 50.001 | \`ValueError\` | Phải bị từ chối |

Một **giá trị biên có thể hợp lệ hoặc không hợp lệ**. “Biên” mô tả *vị trí của ca thử*, còn “hợp lệ” mô tả *quan hệ của đầu vào với đặc tả*; đó là hai trục phân loại khác nhau.

### 2.3. Đầu vào không hợp lệ: kiểm tra hành vi từ chối

**Đầu vào không hợp lệ** vi phạm kiểu dữ liệu, miền giá trị, định dạng, quan hệ giữa các trường hoặc một tiền điều kiện được quy định. Điều cần kiểm tra không chỉ là “hàm không tính ra phí”, mà là **nó từ chối theo cách đã định**, không im lặng tự diễn giải dữ liệu.

| Đầu vào | Điều kiện bị vi phạm | Kết quả kỳ vọng |
|---|---|---|
| \`-2\` | Số nguyên âm, ngoài miền | \`ValueError\` |
| \`0\` | Dưới giá trị nhỏ nhất | \`ValueError\` |
| \`50001\` | Vượt giá trị lớn nhất | \`ValueError\` |
| \`"1000"\` | Chuỗi thay vì số nguyên | \`TypeError\` |
| \`1000.0\` | Số thực thay vì số nguyên | \`TypeError\` |
| \`None\` | Không có giá trị số nguyên | \`TypeError\` |
| \`True\` | Boolean bị loại trừ rõ trong đặc tả | \`TypeError\` |

Đặc biệt, \`"1000"\` **có thể là chuỗi hợp lệ ở một lớp giao diện cho phép nhập văn bản**, nhưng không hợp lệ với **hàm lõi** đang nhận số nguyên. Lớp chuyển đổi chuỗi thành số cần có hợp đồng riêng: chấp nhận dấu cách hay không, dấu phẩy hay dấu chấm, cho phép “1e3” hay không, xử lý tràn và ký tự lạ thế nào. Không được âm thầm chuyển chuỗi tại hàm lõi nếu đặc tả không cho phép.

Tương tự, đầu vào **hợp lệ nhưng cho kết quả “không tìm thấy”** không nhất thiết là đầu vào không hợp lệ. Ví dụ, tìm khóa 27 trong danh sách hợp lệ nhưng không có khóa 27 có thể trả \`-1\` theo hợp đồng tìm kiếm; đó là **kết quả hợp lệ**, không phải lỗi kiểu dữ liệu.

## 3. Phân hoạch lớp tương đương: chọn ít nhưng đúng chỗ

Thử mọi số nguyên từ 1 đến 50.000 có thể thực hiện được ở ví dụ nhỏ, nhưng với hệ thống thực, miền đầu vào thường vô cùng lớn hoặc có nhiều chiều. Thay vì chọn ca thử theo cảm tính, ta **phân hoạch thành các lớp** mà trong mô hình đặc tả, những phần tử của cùng lớp được kỳ vọng có hành vi giống nhau.

Với hàm tính phí:

| Lớp | Điều kiện | Đại diện | Đầu ra/hành vi |
|---|---|---|---|
| V1 | Số nguyên từ 1 đến 1.000 | 350 | 15.000 |
| V2 | Số nguyên từ 1.001 đến 5.000 | 2.400 | 25.000 |
| V3 | Số nguyên từ 5.001 đến 50.000 | 12.000 | 45.000 |
| I1 | Số nguyên nhỏ hơn 1 | −2 | \`ValueError\` |
| I2 | Số nguyên lớn hơn 50.000 | 50.001 | \`ValueError\` |
| I3 | Kiểu không phải \`int\` đúng nghĩa | \`"1000"\`, \`None\`, \`True\` | \`TypeError\` |

**V** là lớp hợp lệ (*valid*), **I** là lớp không hợp lệ (*invalid*). Việc gộp nhiều loại sai kiểu vào I3 phù hợp với hợp đồng “đều phát sinh \`TypeError\`”; ta vẫn có thể tách nhỏ để phát hiện lỗi cài đặt riêng của Boolean, chuỗi hay số thực. Một phân hoạch tốt cần đáp ứng:

1. **Bao phủ:** mọi đầu vào trong phạm vi xem xét thuộc ít nhất một lớp.
2. **Không chồng lấn:** các lớp trong cùng một phân hoạch không chứa trùng một đầu vào.
3. **Cùng hành vi dự kiến:** các phần tử được gộp thật sự đi qua cùng quy tắc quan trọng đối với mục tiêu kiểm tra.

Phân hoạch lớp tương đương **không bảo đảm mọi phần tử trong lớp đều hoạt động đúng**; nó là kỹ thuật chọn mẫu dựa trên giả thuyết hành vi tương đồng. Vì thế ta thường kết hợp thêm phân tích giá trị biên. Nếu việc triển khai có thêm nhánh ẩn ở 20.000 gram, ba đại diện trên có thể chưa phát hiện được.

### 3.1. Đặc tả nhiều trường: lớp còn phụ thuộc quan hệ

Xét chức năng đặt lịch nhận hàng có \`start\` và \`end\`. Cả hai đều có thể là thời điểm hợp lệ, nhưng cặp \`start > end\` vi phạm quy tắc “bắt đầu không muộn hơn kết thúc”. Vì vậy, chỉ kiểm tra từng trường **riêng lẻ** chưa đủ.

Với quy tắc **\`start <= end\`**:

- \`start < end\`: cặp hợp lệ với khoảng thời gian dương.
- \`start == end\`: trường hợp biên; có hợp lệ hay không phải được quy định.
- \`start > end\`: không hợp lệ theo hợp đồng này.

Nếu một API yêu cầu khoảng thời gian dương (**\`start < end\`**), cặp bằng nhau chuyển thành không hợp lệ. Từ “biên” không tự quyết định câu trả lời; **đặc tả** quyết định.

## 4. Phân tích giá trị biên: kiểm tra trước, tại và sau ngưỡng

Khi một quy tắc dạng \`x <= T\`, \`x < T\`, \`x >= T\` hoặc \`x > T\` xuất hiện, lập trình viên dễ dùng nhầm dấu. Với đầu vào nguyên và bước giá trị nhỏ nhất là 1, bộ ba **\`T−1, T, T+1\`** giúp phát hiện nhiều lỗi dạng này.

Ví dụ nếu người viết mã nhầm:

~~~python
# Sai với đặc tả: 1000 gram phải chịu phí 15000.
if weight_grams < 1000:
    return 15000
~~~

Ca 350 gram vẫn đúng, nhưng **1.000 gram** chuyển nhầm sang bậc thứ hai. Do đó, kiểm tra đại diện mỗi lớp không thể thay thế kiểm tra ngay tại ngưỡng.

### 4.1. Cần biết kiểu dữ liệu có tính rời rạc hay liên tục

| Kiểu ranh giới | Chọn giá trị sát biên | Lưu ý |
|---|---|---|
| Số nguyên đếm được | \`T−1, T, T+1\` | Phù hợp khi đơn vị nhỏ nhất là 1 |
| Chỉ số mảng | \`0, 1, n−2, n−1, n\` nếu có ý nghĩa | Phân biệt phần tử cuối và chỉ số ngoài mảng |
| Độ dài chuỗi | Rỗng, 1 ký tự, tối đa, vượt tối đa | “Ký tự” cần xác định là byte, điểm mã hay cụm ký tự hiển thị |
| Số thực | Giá trị gần ngưỡng theo độ chính xác/quy tắc làm tròn | Không mặc định dùng \`T±1\` |
| Ngày và giờ | Ngay trước, đúng tại, ngay sau mốc | Xác định múi giờ và quy tắc tính khoảng |
| Dung lượng/giới hạn | Thiếu một đơn vị, đúng mức, vượt một đơn vị | Đơn vị là byte, bản ghi hay yêu cầu/giây? |

Nếu một giá trị ngoài miền được kỳ vọng phát sinh lỗi, cần kiểm tra **đúng loại lỗi** và trạng thái hệ thống sau khi từ chối, không chỉ kiểm tra một biểu thức Boolean chung chung kiểu “không trả về phí”.

### 4.2. Các ranh giới không chỉ là giá trị cực đại/cực tiểu

Ngoài hai đầu của miền, ranh giới còn xuất hiện khi:

- Chương trình **chuyển nhánh**, ví dụ bậc phí 1.000/1.001 gram.
- Một tập hợp chuyển từ **rỗng sang có phần tử** hoặc từ một phần tử sang nhiều phần tử.
- Một bộ đệm vừa đầy hoặc vừa vượt sức chứa; một trang kết quả vừa đủ số phần tử.
- Một trạng thái chuyển từ **chưa xác thực sang đã xác thực** hoặc từ **còn hạn sang hết hạn**.
- Hai sự kiện diễn ra cùng lúc, đúng thứ tự hoặc đảo thứ tự, chẳng hạn hủy yêu cầu ngay lúc nhận phản hồi.

Do đó, “phân tích biên” không phải chỉ chọn số âm, số 0 và số rất lớn; nó đòi hỏi nhận diện **điểm thay đổi quy tắc** của hệ thống.

## 5. Cài đặt ví dụ dựa đúng trên đặc tả

Mã Python 3 sau đủ để kiểm tra thủ công hoặc bằng \`unittest\`. Các điều kiện đi theo thứ tự: xác minh kiểu, xác minh miền giá trị, rồi xác định bậc phí.

~~~python
def shipping_fee(weight_grams: int) -> int:
    """Tính phí (VND) cho số gram nguyên trong [1, 50_000].

    TypeError: đầu vào không có kiểu chính xác là int.
    ValueError: số nguyên ở ngoài khoảng hợp lệ.
    """
    if type(weight_grams) is not int:
        raise TypeError("weight_grams must be an integer number of grams")
    if not (1 <= weight_grams <= 50_000):
        raise ValueError("weight_grams must be in [1, 50000]")

    if weight_grams <= 1_000:
        return 15_000
    if weight_grams <= 5_000:
        return 25_000
    return 45_000


print(shipping_fee(350))    # 15000
print(shipping_fee(1_000))  # 15000
print(shipping_fee(1_001))  # 25000
print(shipping_fee(5_001))  # 45000
~~~

Vì kiểm tra \`type(weight_grams) is not int\`, các giá trị \`True\` và \`1000.0\` bị loại, dù \`True == 1\` và \`1000.0 == 1000\` trong một số phép so sánh Python. Đây là **quyết định trong đặc tả mẫu**: một hệ thống khác có thể cho phép số thực hoặc chuyển đổi chuỗi, nhưng phải mô tả rõ điều đó rồi thay đổi cả code và ca kiểm tra.

### 5.1. Xác định kết quả kỳ vọng trước khi chạy chương trình

Để kiểm tra có ý nghĩa, ta cần một **oracle kiểm thử**: nguồn xác định kết quả đúng. Ở ví dụ này, oracle là **bảng quy tắc phí** đã được thống nhất, không phải giá trị trả về của chính hàm đang kiểm tra.

Nếu ta viết:

~~~python
# Ví dụ kiểm thử thiếu giá trị: chỉ đối chiếu hàm với chính nó.
assert shipping_fee(1000) == shipping_fee(1000)
~~~

thì một hàm tính sai ở 1.000 gram vẫn dễ vượt qua. Ca kiểm thử có ích phải đối chiếu với **15.000** từ đặc tả hoặc với một phép tính độc lập đáng tin cậy.

## 6. Biến bảng ca thử thành kiểm thử tự động

Bộ kiểm thử dưới đây bao phủ ví dụ chuẩn, biên chuyển bậc, biên miền hợp lệ và các nhóm đầu vào bị từ chối. Đặt hàm \`shipping_fee\` ở phần trên và đoạn sau trong cùng một tệp Python 3 nếu muốn tự thực hành. Mỗi dữ liệu kỳ vọng được ghi rõ để người đọc tự đối chiếu.

~~~python
import unittest


class TestShippingFee(unittest.TestCase):
    def test_representative_valid_cases(self):
        cases = [
            (350, 15_000),
            (2_400, 25_000),
            (12_000, 45_000),
        ]
        for weight, expected in cases:
            with self.subTest(weight=weight):
                self.assertEqual(shipping_fee(weight), expected)

    def test_threshold_boundaries(self):
        cases = [
            (999, 15_000),
            (1_000, 15_000),
            (1_001, 25_000),
            (4_999, 25_000),
            (5_000, 25_000),
            (5_001, 45_000),
        ]
        for weight, expected in cases:
            with self.subTest(weight=weight):
                self.assertEqual(shipping_fee(weight), expected)

    def test_domain_boundaries(self):
        self.assertEqual(shipping_fee(1), 15_000)
        self.assertEqual(shipping_fee(2), 15_000)
        self.assertEqual(shipping_fee(49_999), 45_000)
        self.assertEqual(shipping_fee(50_000), 45_000)

    def test_integer_out_of_range(self):
        for weight in (-2, -1, 0, 50_001, 70_000):
            with self.subTest(weight=weight):
                with self.assertRaises(ValueError):
                    shipping_fee(weight)

    def test_wrong_input_type(self):
        for weight in ("1000", 1000.0, None, True, False):
            with self.subTest(weight=repr(weight)):
                with self.assertRaises(TypeError):
                    shipping_fee(weight)

    def test_fee_never_decreases_on_selected_valid_inputs(self):
        samples = [1, 999, 1000, 1001, 5000, 5001, 50_000]
        fees = [shipping_fee(weight) for weight in samples]
        self.assertEqual(fees, sorted(fees))


if __name__ == "__main__":
    unittest.main()
~~~

Những câu lệnh kiểm thử này là ví dụ mã có thể chạy, không phải báo cáo đã thực thi. Khi đặt trong một tệp, đoạn \`if __name__ == "__main__": unittest.main()\` sẽ kích hoạt các kiểm thử. \`subTest\` giúp biết ca nào sai khi nhiều dữ liệu cùng nằm trong một phương thức kiểm thử.

Kiểm tra “phí không giảm” là một **tính chất** hữu ích: khi cân nặng tăng trong miền hợp lệ, phí của bảng mẫu không nên giảm. Tuy vậy, việc chỉ kiểm tra tính chất đó chưa đủ: hàm luôn trả 45.000 cũng không giảm, nhưng sai hai bậc phí đầu. Vì vậy, cần kết hợp **tính chất** với **giá trị kỳ vọng cụ thể**.

### 6.1. Vì sao “kiểm tra có phát sinh ngoại lệ” vẫn chưa đủ?

Nếu hợp đồng yêu cầu \`TypeError\` cho sai kiểu nhưng chương trình phát sinh \`ValueError\`, kiểm thử phải báo sai. Nếu API yêu cầu thông báo lỗi có cấu trúc, kiểm thử còn cần xác nhận mã lỗi, trường \`field\` hoặc nội dung trả về theo hợp đồng.

Chẳng hạn, khi lớp HTTP quy định đầu vào sai phải trả mã **400** và JSON có \`error_code\`, đó là **hợp đồng riêng cần xác nhận**. Không được tự suy ra “cứ có ngoại lệ là HTTP 400”; hệ thống có thể quy định 422 hoặc cấu trúc lỗi khác.

## 7. Thiết kế ma trận kiểm tra từ đặc tả

Trước khi viết code, hãy lập một ma trận bao gồm điều kiện, dữ liệu cụ thể và kết quả kỳ vọng:

| ID | Nhóm | Đầu vào | Kỳ vọng | Ý đồ |
|---|---|---|---|---|
| N01 | Chuẩn | 350 | 15.000 | Quy tắc bậc nhẹ |
| N02 | Chuẩn | 2.400 | 25.000 | Quy tắc bậc trung |
| N03 | Chuẩn | 12.000 | 45.000 | Quy tắc bậc nặng |
| B01 | Biên dưới | 1 | 15.000 | Mức nhỏ nhất hợp lệ |
| B02 | Biên chuyển bậc | 1.000 | 15.000 | Bao gồm đầu mút trên bậc nhẹ |
| B03 | Biên chuyển bậc | 1.001 | 25.000 | Bắt đầu bậc trung |
| B04 | Biên chuyển bậc | 5.000 | 25.000 | Bao gồm đầu mút trên bậc trung |
| B05 | Biên chuyển bậc | 5.001 | 45.000 | Bắt đầu bậc nặng |
| B06 | Biên trên | 50.000 | 45.000 | Mức lớn nhất hợp lệ |
| I01 | Sai miền | 0 | \`ValueError\` | Dưới giới hạn |
| I02 | Sai miền | 50.001 | \`ValueError\` | Trên giới hạn |
| I03 | Sai kiểu | \`"1000"\` | \`TypeError\` | Không tự ép kiểu chuỗi |
| I04 | Sai kiểu | \`True\` | \`TypeError\` | Không nhầm Boolean với số gram |

Một ma trận tốt giúp truy vết hai chiều: **mỗi quy tắc quan trọng có ca thử nào?** và **mỗi ca thử kiểm tra quy tắc nào?**. Nếu không trả lời được, bạn có thể viết nhiều kiểm thử nhưng vẫn bỏ sót phần đặc tả cốt lõi.

### 7.1. Kiểm tra độ bao phủ khác với đếm số lượng ca

100 ca ngẫu nhiên trong khoảng 100–900 gram có thể đều chạy qua cùng một nhánh. Ngược lại, vài ca được chọn đúng ngưỡng có thể phát hiện lỗi \`<\`/\`<=\`. Những thước đo bổ trợ thường gặp:

- **Bao phủ yêu cầu:** các điều khoản nào của đặc tả đã có ca kiểm tra?
- **Bao phủ lớp tương đương:** có đại diện cho từng lớp quan trọng chưa?
- **Bao phủ ranh giới:** đã thử trước, đúng tại và sau mỗi ngưỡng chưa?
- **Bao phủ nhánh mã:** các nhánh trong triển khai đã được thực thi chưa?

Bao phủ cao **không đồng nghĩa với đúng hoàn toàn**. Thậm chí 100% bao phủ nhánh vẫn không bảo đảm chương trình xử lý đúng mọi tổ hợp dữ liệu hoặc trạng thái.

### 7.2. Khi có nhiều tham số, ưu tiên tương tác quan trọng

Với chức năng giao hàng thực tế, phí có thể còn phụ thuộc khu vực, phương thức giao, hạng khách hàng và mã giảm giá. Tất cả tổ hợp có thể tăng rất nhanh. Có thể bắt đầu từ:

1. Kiểm tra riêng từng tham số theo lớp hợp lệ và không hợp lệ.
2. Kiểm tra các ranh giới của từng tham số.
3. Thử **tổ hợp có rủi ro cao**, ví dụ khối lượng sát ngưỡng và mã giảm giá hết hạn, hoặc chuyển vùng giao và đổi bậc phí.
4. Nếu cần, dùng kiểm thử theo cặp (*pairwise*) để bao phủ các cặp giá trị giữa nhiều tham số, nhưng không xem đây là bảo đảm cho mọi tương tác ba chiều trở lên.

Đừng tạo đầu vào có quá nhiều vi phạm trong một ca rồi đoán lỗi nào “phải” xuất hiện, trừ khi đặc tả quy định **thứ tự ưu tiên kiểm tra lỗi**. Ví dụ, \`shipping_fee("50001")\` sai kiểu trước khi bàn đến vượt miền số nguyên; kết quả đúng là \`TypeError\` theo hợp đồng mẫu.

## 8. Phân biệt trường hợp biên, đầu vào sai và lỗi môi trường

Ba nhóm này đôi khi dễ bị trộn lẫn trong báo cáo thử nghiệm:

| Tình huống | Phân loại thích hợp | Ý nghĩa kiểm tra |
|---|---|---|
| Danh sách hợp lệ nhưng rỗng | Có thể là **ca biên hợp lệ** | Thuật toán có xử lý kích thước 0 đúng không? |
| Danh sách phải không rỗng theo hợp đồng nhưng lại rỗng | **Đầu vào không hợp lệ**, đồng thời ở biên | Có bị từ chối đúng không? |
| Khóa cần tìm không có trong danh sách hợp lệ | **Kết quả hợp lệ dạng không tìm thấy** | Có trả về quy ước “không có” không? |
| Dãy không được sắp xếp đưa vào tìm kiếm nhị phân yêu cầu dãy tăng dần | **Vi phạm tiền điều kiện** | Người gọi có đáp ứng hợp đồng không? |
| Cơ sở dữ liệu ngắt kết nối trong lúc tra cứu | **Lỗi môi trường/phụ thuộc** | Hệ thống có phản ứng đúng theo chính sách lỗi không? |
| Phản hồi mạng về trễ hơn thời hạn timeout | **Ca biên thời gian hoặc lỗi phụ thuộc** | Hệ thống có kết thúc/chạy lại theo hợp đồng không? |

Những trường hợp trên có thể cùng xuất hiện, nhưng mỗi ca cần một **mục tiêu kiểm tra rõ ràng**.

### 8.1. Ví dụ với thuật toán tìm kiếm

Giả sử đặc tả của hàm \`binary_search(items, target)\` yêu cầu \`items\` đã sắp xếp tăng dần, và trả về vị trí bất kỳ chứa \`target\` hoặc \`-1\` khi không tìm thấy:

- \`items=[]\`: nếu đặc tả cho phép, đây là **ca biên hợp lệ** và kết quả là \`-1\`.
- \`items=[3]\`, tìm 3: ca hợp lệ ở kích thước 1, trả về chỉ số 0.
- \`items=[1, 2, 4]\`, tìm 3: ca hợp lệ có **kết quả âm tính**, trả \`-1\`.
- \`items=[2, 1, 4]\`, tìm 2: dữ liệu **không đáp ứng tiền điều kiện**; không được dùng kết quả làm bằng chứng rằng thuật toán sai trên miền đã cam kết.
- \`items=[1, 3, 3, 3, 5]\`, tìm 3: nếu đặc tả chỉ yêu cầu **một vị trí đúng**, kiểm thử nên xác nhận chỉ số thuộc \`1, 2, 3\` và giá trị tại vị trí đó bằng 3; không đòi vị trí đầu tiên nếu chưa được quy định.

Ví dụ về phần tử trùng lặp cho thấy **kết quả kỳ vọng phải bám sát đặc tả**. Kiểm thử vô tình đòi một quy tắc mà đặc tả chưa hứa có thể báo lỗi giả.

### 8.2. Ví dụ với cấu trúc dữ liệu

Với ngăn xếp (*stack*) có hai thao tác \`push\` và \`pop\`, hãy xác định rõ:

- \`pop\` trên stack rỗng: có được gọi không, và nếu có thì trả \`None\`, trả mã lỗi hay phát sinh ngoại lệ?
- \`push\` khi đầy: stack có giới hạn dung lượng không? Nếu có, phản ứng gì khi đạt/vượt giới hạn?
- Thứ tự LIFO: sau khi \`push(A)\`, \`push(B)\`, \`pop()\` phải lấy **B**, trong khi dữ liệu rỗng có thể cần quy tắc khác.

Đây đều là vấn đề đặc tả; không tồn tại một hành vi duy nhất đúng cho mọi loại stack và mọi API.

## 9. Liên hệ tới biểu diễn dữ liệu, hệ điều hành, mạng và cơ sở dữ liệu

### 9.1. Biểu diễn thông tin: độ dài văn bản phải nói rõ đơn vị

Yêu cầu “Tên tối đa 20 ký tự” không đủ chính xác nếu chưa định nghĩa “ký tự” là **byte UTF-8**, **điểm mã Unicode**, hay **cụm ký tự được người dùng nhìn nhận**.

Trong Python 3:

~~~python
text = "á"
print(len(text))                  # 1 điểm mã Unicode
print(len(text.encode("utf-8")))  # 2 byte
~~~

Với chuỗi dùng ký tự kết hợp (chữ cái + dấu), số điểm mã cũng có thể khác số ký tự nhìn thấy. Khi kiểm tra ranh giới 20, trước tiên phải chốt đơn vị và quy tắc chuẩn hóa. Nếu không, hai chương trình có thể đều làm “đúng” theo hai cách hiểu khác nhau.

### 9.2. Biểu diễn số và tính toán

Với số nguyên trong một kiểu có giới hạn độ rộng, cần kiểm tra giá trị lớn nhất, nhỏ nhất và phép toán có nguy cơ tràn theo hợp đồng. Với số thực dấu phẩy động, không nên dùng \`0.1 + 0.2 == 0.3\` làm điều kiện bất biến tổng quát vì biểu diễn nhị phân có sai số. Khi đặc tả quy định độ chính xác tài chính, có thể cần lưu số nguyên ở đơn vị nhỏ nhất hoặc dùng kiểu thập phân phù hợp.

Từ “không hợp lệ” phụ thuộc vào hợp đồng: số thực \`1000.0\` là sai kiểu với hàm tính phí mẫu, nhưng hoàn toàn hợp lệ với một hàm khác nhận số thực.

### 9.3. Hệ điều hành và chương trình đồng thời

Với bộ đệm dung lượng \`N\`, các ranh giới điển hình là **0**, **1**, **N−1**, **N** và thao tác cố thêm phần tử thứ **N+1**. Tuy nhiên, điều gì xảy ra khi đầy phải được quy định: chặn chờ, bỏ dữ liệu, trả lỗi hay ghi đè phần tử cũ?

Trong chương trình nhiều luồng, ca thử còn phải xét **thứ tự sự kiện**: một luồng kiểm tra “bộ đệm còn chỗ” trong khi luồng khác ghi thêm có thể làm giả định ban đầu không còn đúng. Kiểm thử đồng thời không thể suy ra chỉ từ bảng giá trị đầu vào; cần mô hình hóa trạng thái và đồng bộ.

### 9.4. Mạng và API

Hệ thống nhận gói tin hay HTTP request có thể phân biệt:

- **Yêu cầu hợp lệ:** đủ trường, đúng kiểu, đúng quy tắc nghiệp vụ.
- **Yêu cầu thiếu/sai trường:** ví dụ thiếu \`weight_grams\`, gửi chuỗi thay vì số theo JSON schema.
- **Yêu cầu vượt giới hạn:** số byte payload vượt kích thước tối đa đã công bố.
- **Lỗi trong khi xử lý:** kết nối bị ngắt, dịch vụ phụ thuộc phản hồi chậm hoặc đã ngừng hoạt động.

Thành công, lỗi xác thực, lỗi dữ liệu và timeout có thể dẫn đến các mã phản hồi khác nhau. Kiểm thử phải dựa trên **hợp đồng API cụ thể**, bao gồm liệu thao tác có được thử lại hay không và thử lại có gây lặp tác động không.

Ví dụ nếu API tạo đơn hàng nhận cùng một yêu cầu hai lần do gửi lại sau timeout, kết quả mong muốn phụ thuộc vào chính sách **idempotency**. Bỏ qua chính sách này sẽ khiến ca thử “gửi trùng” không có kết quả kỳ vọng đáng tin cậy.

### 9.5. Cơ sở dữ liệu

Khi lưu \`weight_grams\` trong cơ sở dữ liệu, cần phân biệt **ràng buộc tại lớp chương trình** với **ràng buộc trong cơ sở dữ liệu**. Nếu một giao diện chặn \`0\` nhưng truy cập trực tiếp DB vẫn ghi được \`0\`, tính toàn vẹn dữ liệu có thể bị phá vỡ.

Những ca thường kiểm tra:

- Trường **NOT NULL** có cho phép \`NULL\` không?
- Cột có **CHECK(weight_grams BETWEEN 1 AND 50000)** có từ chối 0 và 50.001 không?
- Khóa **UNIQUE** có từ chối bản ghi trùng theo chính sách đã khai báo không?
- **FOREIGN KEY** có ngăn tham chiếu đến bản ghi cha không tồn tại không, nếu ràng buộc được bật?

Hãy định nghĩa kỳ vọng theo hệ quản trị và cấu hình đang dùng. Một ngoại lệ từ SQL, một lỗi validation từ API và một thông báo trên giao diện người dùng có thể biểu diễn **cùng một vi phạm**, nhưng phải kiểm tra tại đúng lớp.

## 10. Các lỗi thường gặp khi thiết kế ca thử

| Sai lầm | Vì sao gây vấn đề | Cách khắc phục |
|---|---|---|
| Chỉ thử một ví dụ dễ | Bỏ qua nhánh khác và ngưỡng chuyển bậc | Chọn đại diện cho từng lớp tương đương |
| Chỉ thử số lớn/nhỏ mà quên ngưỡng nội bộ | Không thấy lỗi \`<\`/\`<=\` tại điểm chuyển quy tắc | Liệt kê mọi điểm đổi quy tắc, thử trước/tại/sau |
| Tự coi đầu vào rỗng là sai | Nhiều hàm có rỗng là miền hợp lệ | Xác định miền đầu vào trước khi phân loại |
| Ép kiểu dữ liệu ngầm | Che giấu hợp đồng mơ hồ và lỗi nguồn dữ liệu | Quy định rõ lớp nào chuyển đổi, lớp nào từ chối |
| Gắn nhãn mọi \`-1\` hoặc \`None\` là lỗi | Nhầm kết quả “không tìm thấy” với dữ liệu không hợp lệ | Định nghĩa rõ trạng thái kết quả và lỗi |
| Lấy kết quả từ chính hàm làm kết quả kỳ vọng | Hành vi sai có thể tự xác nhận lẫn nhau | Suy ra kỳ vọng từ yêu cầu độc lập |
| Kiểm tra “có lỗi” mà không kiểm tra loại lỗi | Có thể che nhánh xử lý sai | Xác minh loại/mã lỗi và trạng thái liên quan |
| Đưa quá nhiều đầu vào sai trong một ca | Khó xác định ràng buộc nào cần được kiểm tra | Tách ca theo mục tiêu hoặc quy định thứ tự ưu tiên lỗi |
| Kết luận “đã thử đủ” vì có bao phủ nhánh cao | Bao phủ không chứng minh tính đúng của mọi giá trị | Kết hợp yêu cầu, biên, dữ liệu đối kháng và tính chất |

### 10.1. Tránh viết kiểm thử phụ thuộc vào chi tiết cài đặt không được hứa

Giả sử đặc tả của chức năng tìm kiếm nói “trả về **một** vị trí chứa phần tử”. Nếu kiểm thử bắt buộc trả về **vị trí xuất hiện đầu tiên**, nó khóa chặt một chi tiết không thuộc hợp đồng. Khi triển khai hợp lệ thay đổi, kiểm thử sẽ báo sai dù người dùng không bị ảnh hưởng.

Tương tự, nếu API chỉ quy định mã lỗi, đừng cố so sánh chính xác từng dấu câu trong một chuỗi thông báo có thể thay đổi, trừ khi định dạng thông báo là thành phần của hợp đồng công khai.

### 10.2. Kiểm thử thông thường chưa phải bằng chứng tổng quát

Dù mọi ca trên chạy thành công, một lỗi chỉ xuất hiện ở 17.777 gram hoặc khi có hai yêu cầu đồng thời vẫn có thể bị bỏ sót. Để tăng độ tin cậy, có thể bổ sung:

- **Kiểm thử theo tính chất (*property-based testing*):** sinh nhiều đầu vào hợp lệ và xác nhận các bất biến, ví dụ phí luôn thuộc tập \`{15000, 25000, 45000}\` và không giảm khi tăng cân nặng.
- **Kiểm thử biến hình (*metamorphic testing*):** khi không dễ biết kết quả chính xác, xác minh quan hệ giữa các đầu vào/đầu ra; ví dụ, với cùng bậc phí, tăng vài gram mà không vượt ngưỡng không được đổi phí.
- **Kiểm thử hồi quy:** lưu một trường hợp đã từng gây lỗi để bảo đảm các sửa đổi sau này không tái tạo lỗi.
- **Lập luận và chứng minh:** với thuật toán đòi tính đúng đắn cho toàn bộ miền hợp lệ, dùng tiền điều kiện, bất biến và hậu điều kiện để bổ sung bằng chứng mà vài ca thử không thể cung cấp.

Cần nhớ các tính chất trên cũng phải bắt nguồn từ đặc tả: **tính đơn điệu** đúng với bảng phí minh họa, nhưng có thể không đúng trong một hệ thống dùng khuyến mãi theo bậc hoặc nhiều quy tắc khác.

## 11. Bài tập vận dụng

**Bài 1 — Phân loại đầu vào.** Hàm \`shipping_fee\` ở mục 1 nhận từng giá trị \`1\`, \`1000\`, \`1001\`, \`0\`, \`"500"\` và \`True\`. Hãy xác định ca nào là ví dụ chuẩn, ca nào ở biên, ca nào không hợp lệ; cho biết hành vi kỳ vọng. Một ca có thể vừa “ở biên” vừa “không hợp lệ” hay không?

**Bài 2 — Tìm lỗi tại ngưỡng.** Lập trình viên viết:

~~~python
if weight_grams <= 1000:
    return 15_000
if weight_grams < 5000:
    return 25_000
return 45_000
~~~

Giả sử đầu vào đã được kiểm tra hợp lệ. Giá trị nào cho thấy lỗi? Sửa đoạn mã theo đặc tả.

**Bài 3 — Viết đặc tả trang kết quả.** Một API có \`page_size\` chỉ nhận số nguyên từ 1 đến 100, hai đầu bao gồm. Hãy đưa ra ba lớp đầu vào hợp lệ/không hợp lệ và ít nhất sáu ca thử có kết quả kỳ vọng phù hợp. Có nên coi chuỗi \`"10"\` là hợp lệ không?

**Bài 4 — Tìm kiếm trong dãy.** Hàm tìm kiếm nhận một danh sách **đã sắp xếp**, có thể rỗng. Với \`items=[]\`, \`items=[7]\`, \`items=[1, 3, 3, 5]\`, hãy thiết kế các ca chuẩn, biên và ca không tìm thấy. Có nên bắt buộc trả về vị trí đầu tiên của số 3 không nếu đặc tả chỉ nói “một vị trí”?

**Bài 5 — Quan hệ giữa nhiều trường.** Form đặt phòng yêu cầu \`check_in < check_out\` theo cùng múi giờ, ngày hợp lệ theo lịch và không được đặt thời điểm đã qua. Hãy nêu ví dụ chuẩn, một ca tại biên của bất đẳng thức và ba ca không hợp lệ khác nhau. Cần làm rõ thêm những thông tin gì để có kết quả kỳ vọng nhất quán?

**Bài 6 — Đánh giá một bộ kiểm thử.** Có 500 ca đều thử kiện hàng ngẫu nhiên từ 100 đến 900 gram; tất cả trả 15.000. Bộ kiểm thử này đã đủ để xác nhận tính phí đúng chưa? Hãy đề xuất một tập ca ngắn hơn nhưng có giá trị phát hiện lỗi tốt hơn.

### Gợi ý và đáp án đối chiếu

1. \`1\` là biên hợp lệ, trả 15.000; \`1000\` là biên hợp lệ, trả 15.000; \`1001\` là biên hợp lệ, trả 25.000; \`0\` vừa sát biên miền vừa không hợp lệ, phát sinh \`ValueError\`; \`"500"\` và \`True\` sai kiểu, phát sinh \`TypeError\`. Ví dụ chuẩn nên chọn như 350 hoặc 2.400 thay vì các giá trị sát ngưỡng.
2. \`5000\` bị tính thành 45.000 dù đúng phải là 25.000. Sửa điều kiện thứ hai thành \`weight_grams <= 5000\`.
3. Các lớp có thể là \`1..100\` (hợp lệ), số nguyên \`<= 0\` (không hợp lệ), số nguyên \`>100\` (không hợp lệ), thêm lớp sai kiểu. Ca tiêu biểu: \`0, 1, 2, 99, 100, 101\`; bổ sung \`"10"\` để xác định quy tắc ép kiểu. Chuỗi hợp lệ hay không phụ thuộc hợp đồng API.
4. Rỗng và một phần tử là các ca biên hợp lệ nếu đã được cho phép; tìm giá trị không xuất hiện cho kết quả “không tìm thấy” bình thường; số 3 trùng lặp có thể trả **bất kỳ vị trí** nào chứa 3 theo hợp đồng này.
5. Ví dụ: nhận phòng ngày 10, trả phòng ngày 12 cùng tháng và năm trong tương lai; bằng nhau là ca biên nhưng **không hợp lệ** nếu điều kiện là \`<\`. Các ca khác: ngày không tồn tại, ngày trả phòng sớm hơn ngày nhận, ngày nhận đã qua. Phải thống nhất múi giờ, độ chính xác (ngày hay thời điểm), quy tắc xác định “hiện tại” và cách xử lý thay đổi giờ nếu có.
6. Chưa đủ: bộ thử chỉ bao phủ một phần của bậc phí nhẹ. Một tập tốt hơn gồm đại diện ba bậc, các ngưỡng \`999/1000/1001\`, \`4999/5000/5001\`, đầu mút \`1/50000\`, hai giá trị ngoài miền \`0/50001\` và các ca sai kiểu.

## 12. Mẫu checklist khi nhận một bài toán mới

Trước khi bắt đầu cài đặt hoặc khẳng định chức năng đã đúng, hãy tự kiểm tra:

- [ ] Tôi đã ghi được **đầu vào, kiểu, đơn vị, miền hợp lệ** và **đầu ra**.
- [ ] Tôi phân biệt được **tiền điều kiện**, **kết quả bình thường** và **hành vi lỗi**.
- [ ] Tôi đã hỏi rõ các dấu **\`<\`, \`<=\`, \`>\`, \`>=\`** và các giá trị đúng tại ngưỡng.
- [ ] Mỗi quy tắc quan trọng có ít nhất một **ví dụ chuẩn** để đối chiếu.
- [ ] Tôi đã tìm **điểm chuyển quy tắc**, biên nhỏ nhất/lớn nhất và thử trước/tại/sau nếu phù hợp.
- [ ] Tôi đã thử **sai kiểu, thiếu dữ liệu, ngoài miền** và **ràng buộc giữa các trường** khi có.
- [ ] Tôi không đánh đồng **“không tìm thấy”** với **“đầu vào không hợp lệ”**.
- [ ] Kết quả kỳ vọng đến từ **đặc tả hoặc oracle độc lập**, không từ chính hàm đang thử.
- [ ] Tôi đã mô tả phạm vi bằng chứng và biết loại lỗi nào bộ thử hiện tại còn có thể bỏ sót.

**Ghi nhớ:** ví dụ chuẩn cho biết quy tắc thông thường có được áp dụng; trường hợp biên kiểm tra điểm bắt đầu, kết thúc và chuyển nhánh; đầu vào không hợp lệ kiểm tra ranh giới của **hợp đồng chấp nhận dữ liệu**. Khi được thiết kế từ một đặc tả rõ ràng, ba nhóm ca này biến bài toán bằng lời thành các tiêu chí kiểm tra cụ thể, giúp giảm hiểu nhầm từ lúc học thuật toán cho đến khi xây dựng chương trình tương tác với hệ điều hành, mạng và cơ sở dữ liệu.
