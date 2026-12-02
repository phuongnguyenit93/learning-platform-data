# Khả năng tiếp cận, độ tương phản và thông tin không chỉ dựa vào màu

## 1. Khi màu sắc không truyền tải đủ thông tin

Hãy tưởng tượng một hệ thống nộp bài tập trực tuyến. Sau khi học viên gửi bài, giao diện hiển thị:

- Một chấm **xanh lá** nếu bài đã nộp thành công.
- Một chấm **đỏ** nếu bài bị lỗi.
- Không có chữ, biểu tượng, mô tả hay thông báo nào khác.

Người dùng phân biệt màu kém, người nhìn màn hình dưới nắng, người dùng chế độ tương phản cao hoặc người truy cập bằng trình đọc màn hình có thể **không biết trạng thái thực sự**. Ngay cả người nhìn màu bình thường cũng có thể hiểu nhầm ý nghĩa khi bối cảnh thay đổi. Giao diện đã đặt thông tin quan trọng vào một kênh tín hiệu duy nhất: màu sắc.

Một thiết kế rõ ràng hơn:

| Trạng thái | Chỉ báo trực quan | Nội dung có thể đọc |
| --- | --- | --- |
| Nộp thành công | Màu xanh và biểu tượng dấu kiểm | **Đã nộp** — Bài được ghi nhận lúc 09:42 |
| Nộp thất bại | Màu đỏ và biểu tượng cảnh báo | **Nộp thất bại** — Không thể kết nối. Hãy thử lại |
| Đang xử lý | Màu trung tính và chỉ báo tiến trình | **Đang xử lý bài nộp** |

Màu vẫn có ích: nó giúp người dùng nhận biết nhanh ở cái nhìn đầu tiên. Nhưng ý nghĩa của trạng thái còn hiện diện qua **văn bản, biểu tượng có ngữ nghĩa, hình dạng hoặc cấu trúc**.

Chủ đề thuộc **tương tác người và máy** (*Human–Computer Interaction*, HCI): thiết kế cách con người cảm nhận, hiểu và điều khiển hệ thống. Nó đồng thời liên hệ với kiến thức khoa học máy tính về **biểu diễn thông tin**, **logic trạng thái**, **thuật toán kiểm tra độ tương phản** và **cách trình duyệt chuyển mã giao diện thành cây trợ năng** cho công nghệ hỗ trợ.

Mục tiêu sau bài học:

1. Giải thích vì sao khả năng tiếp cận là một phần của chất lượng tương tác.
2. Phân biệt độ tương phản văn bản, độ tương phản của thành phần giao diện và quy tắc không dùng màu làm phương tiện duy nhất.
3. Hiểu cách tính tỷ lệ tương phản và các ngưỡng WCAG thông dụng.
4. Thiết kế thông báo, biểu mẫu, biểu đồ và trạng thái có thể hiểu mà không cần phân biệt màu.
5. Thực hiện kiểm tra bằng công cụ tự động kết hợp thao tác thủ công và phản hồi người dùng.

## 2. Khả năng tiếp cận trong tương tác người và máy

**Khả năng tiếp cận** (*accessibility*, thường viết tắt là *a11y*) là việc thiết kế và xây dựng sản phẩm để người dùng có các khả năng, công cụ, môi trường và điều kiện sử dụng khác nhau đều có thể tiếp cận thông tin và thao tác cần thiết.

Những tình huống cần cân nhắc không chỉ gồm người có khiếm khuyết thị giác lâu dài:

- Người có thị lực thấp, khó phân biệt màu, giảm độ nhạy tương phản hoặc đang dùng kính phóng đại.
- Người dùng trình đọc màn hình, bàn phím, công cụ điều khiển bằng giọng nói.
- Người có hạn chế về vận động hoặc khả năng ghi nhớ, tập trung và xử lý thông tin.
- Người đang nhìn màn hình dưới ánh sáng mạnh, màn hình kém chất lượng hoặc ở chế độ tiết kiệm pin.
- Người bị hạn chế tạm thời như chấn thương tay hoặc nhìn không rõ do thiết bị rung lắc.

Những vấn đề này gợi ý một nguyên tắc thiết kế: **cùng một ý nghĩa quan trọng nên được trình bày theo nhiều dấu hiệu bổ trợ**, để việc mất một dấu hiệu không làm mất thông tin.

### 2.1. Bốn nguyên tắc POUR

Các nguyên tắc nền tảng của Web Content Accessibility Guidelines (WCAG) thường được gọi là **POUR**:

| Nguyên tắc | Câu hỏi thiết kế | Ví dụ |
| --- | --- | --- |
| **Perceivable** — Có thể nhận biết | Người dùng có tiếp nhận được thông tin không? | Văn bản đủ tương phản; ảnh có mô tả thay thế có ích |
| **Operable** — Có thể thao tác | Người dùng có thực hiện được chức năng không? | Điều hướng bằng bàn phím; chỉ báo focus rõ |
| **Understandable** — Có thể hiểu | Người dùng có hiểu ý nghĩa, kết quả và lỗi không? | Lỗi ghi rõ cách sửa, không chỉ tô ô màu đỏ |
| **Robust** — Vững chắc | Nội dung có được diễn giải đáng tin cậy bởi các tác nhân người dùng và công nghệ hỗ trợ không? | Dùng phần tử HTML đúng ngữ nghĩa, khai báo trạng thái hợp lệ |

Độ tương phản liên quan trực tiếp đến **nhận biết**. Trạng thái biểu mẫu có văn bản và liên kết đúng với trường nhập còn liên quan đến **có thể hiểu** và **vững chắc**. Một nút có màu rõ nhưng không thể thao tác qua bàn phím vẫn chưa tiếp cận tốt.

### 2.2. Tiêu chuẩn không thay thế hiểu người dùng thực

WCAG cung cấp tiêu chí có thể kiểm tra. Đạt một ngưỡng tương phản là điều kiện quan trọng cho nhiều tình huống, nhưng không tự bảo đảm toàn bộ sản phẩm dễ sử dụng. Cần xem thêm kích thước chữ, khoảng cách, bố cục, cách phản hồi lỗi, khả năng phóng to, ngữ cảnh sử dụng và khả năng hoàn thành tác vụ.

Ví dụ, nút màu đen trên nền trắng có tỷ lệ tương phản rất cao, nhưng nếu chữ ghi "OK" mà không cho biết sẽ xóa dữ liệu hay lưu thay đổi, người dùng vẫn có thể thao tác sai.

## 3. Vì sao không được chỉ dựa vào màu?

Trong WCAG, tiêu chí **1.4.1 Use of Color** (Mức A) yêu cầu màu không phải phương tiện thị giác **duy nhất** để truyền đạt thông tin, chỉ ra thao tác, gợi phản hồi hoặc phân biệt một thành phần trực quan.

Đây là **quy tắc về mã hóa ý nghĩa**, khác với quy tắc về tỷ lệ tương phản. Một nút đỏ có thể rất tương phản với nền trắng nhưng vẫn sai nếu **chỉ** màu đỏ biểu thị "Xóa". Ngược lại, một thông báo lỗi có chữ "Lỗi" vẫn khó đọc nếu chữ và nền có tương phản thấp.

### 3.1. Các trường hợp chỉ dùng màu dễ gây mất thông tin

| Tình huống | Cách thiếu thông tin | Cách cải thiện |
| --- | --- | --- |
| Biểu mẫu | Chỉ tô đường viền trường sai thành đỏ | Thêm thông báo lỗi cụ thể, liên kết với trường sai |
| Bảng trạng thái | Ô xanh/đỏ, không có nhãn | Dùng **Đạt/Không đạt**, có thể kèm biểu tượng |
| Đường liên kết | Chỉ khác màu so với văn bản bên cạnh | Dùng gạch chân hoặc dấu hiệu nhận diện liên kết rõ |
| Biểu đồ đường | Năm đường chỉ phân biệt bằng màu | Khác kiểu nét/marker, nhãn trực tiếp, mô tả số liệu |
| Bản đồ | Các khu vực chỉ có thang xanh–đỏ | Có chú giải có nhãn, họa tiết/ký hiệu và bảng dữ liệu |
| Lịch đặt chỗ | Chỉ nền xanh/đỏ cho ngày còn/hết chỗ | Thêm "Còn chỗ"/"Hết chỗ", mẫu họa tiết hoặc biểu tượng |
| Kiểm tra mã | Chỉ tô dòng đỏ cho lỗi | Thêm ký hiệu lỗi, thông báo và vị trí dòng |

**Không phải mọi chỗ dùng màu đều bị cấm.** Màu có thể tăng tốc độ nhận biết, xây dựng hệ phân cấp thị giác và biểu đạt thương hiệu. Vấn đề là màu không được là **căn cứ duy nhất** để quyết định một thông tin quan trọng có ý nghĩa gì.

### 3.2. Độ bão hòa màu và tên gọi màu không giải quyết vấn đề

Một thiết kế cho lỗi màu **đỏ tươi hơn** chưa giúp người dùng không nhận diện được đỏ–xanh. Việc hướng dẫn "Bấm nút màu xanh" cũng không bền vững khi chủ đề giao diện, màn hình hoặc chế độ tương phản thay đổi. Thay vào đó, viết **"Chọn nút Lưu"** và bảo đảm nút có tên truy cập được.

### 3.3. Giải pháp đa kênh có thể rất đơn giản

Để thể hiện:

- **Trạng thái:** màu + từ ngữ như `Đang chờ`, `Đã hoàn tất`, `Lỗi`.
- **Mức độ:** màu + mức số hoặc chữ như `Cao`, `Trung bình`, `Thấp`.
- **Vị trí:** màu + viền/kiểu nét/hình dạng/nhãn.
- **Đường liên kết:** màu + gạch chân; khi focus phải có dấu hiệu rõ.
- **Sự kiện trong tương tác:** thay đổi hiển thị + thông báo có thể được công nghệ hỗ trợ nhận biết khi cần.

Biểu tượng **không có nhãn** cũng có thể bị hiểu sai; nên kết hợp biểu tượng và văn bản, đặc biệt ở các hành động có hậu quả như xóa dữ liệu hoặc thanh toán.

## 4. Độ tương phản là gì?

**Độ tương phản** mô tả mức chênh lệch giữa hai giá trị sáng tối của màu. Trong đánh giá nội dung web theo WCAG, **contrast ratio** là tỷ lệ tính từ **độ chói tương đối** (*relative luminance*) của hai màu, từ **1:1** (không chênh lệch) đến **21:1** (đen thuần so với trắng thuần).

Đừng nhầm:

- **Chênh lệch sắc độ**: hai màu có tên/sắc khác nhau, chẳng hạn đỏ và xanh.
- **Chênh lệch độ chói**: mức sáng của hai màu khác nhau đến đâu theo công thức tính.
- **Chênh lệch hình dạng/độ dày/đường nét**: một kênh thị giác khác màu, hữu ích khi cần phân biệt trạng thái.

Hai màu khác sắc nhưng độ chói gần nhau có thể tạo tỷ lệ tương phản thấp. Ngược lại, chữ đen trên nền trắng có tương phản rất cao dù không dùng màu sắc rực rỡ.

### 4.1. Những ngưỡng WCAG thường dùng

Các mức dưới đây là yêu cầu về tỷ lệ tương phản trong WCAG cho nội dung web thông thường:

| Đối tượng | Mức AA | Mức AAA |
| --- | ---: | ---: |
| Văn bản thông thường và hình ảnh chứa văn bản (trừ ngoại lệ) | **Ít nhất 4,5:1** | **Ít nhất 7:1** |
| Văn bản lớn (large-scale text) | **Ít nhất 3:1** | **Ít nhất 4,5:1** |
| Phần hình ảnh của thành phần giao diện, trạng thái và đối tượng đồ họa **cần thiết để hiểu/sử dụng** | **Ít nhất 3:1** theo tiêu chí 1.4.11 ở AA | Không có ngưỡng AAA chung tương đương áp dụng tự động cho mọi đồ họa |

Trong WCAG, **large-scale text** thường là chữ **18 pt trở lên** (xấp xỉ 24 CSS px), hoặc chữ **14 pt đậm trở lên** (xấp xỉ 18,7 CSS px), với các lưu ý của tiêu chuẩn về phông và tương đương kích thước.

Những điểm cần nhớ:

1. **4,5:1** là mức AA cho **văn bản thường**, bao gồm nhãn và nhiều nội dung chữ trong nút hay biểu mẫu.
2. **3:1** dành cho chữ lớn theo định nghĩa trên, và dùng ở tiêu chí **non-text contrast** cho thông tin hình ảnh cần thiết; **không phải** mọi chữ trong thành phần giao diện đều chỉ cần 3:1.
3. Có **ngoại lệ** trong tiêu chuẩn, ví dụ văn bản ngẫu nhiên/thuần trang trí, văn bản trong một thành phần đang bất hoạt theo định nghĩa và chữ trong logo. Ngoại lệ không phải lý do để đưa thông tin cần đọc vào vùng tương phản thấp.
4. Với ô nhập liệu có đường viền là dấu hiệu duy nhất giúp nhận ra vùng nhập, tương phản của đường viền với màu liền kề cũng có thể là yếu tố cần kiểm tra.
5. Tương phản không phụ thuộc vào việc đang dùng chế độ sáng hay tối: phải kiểm tra **màu chữ trên đúng màu nền cuối cùng** ở từng trạng thái.

Các tỷ lệ trên không thay thế các yêu cầu khác như không chỉ dùng màu, khả năng thao tác bàn phím, nội dung trợ năng hoặc thứ tự đọc.

### 4.2. Ví dụ so sánh màu

Các ví dụ xấp xỉ theo cách tính WCAG với nền trắng:

| Chữ | Nền | Tỷ lệ xấp xỉ | Nhận xét cho chữ thông thường |
| --- | --- | ---: | --- |
| `#000000` | `#FFFFFF` | **21:1** | Đạt AA và AAA |
| `#666666` | `#FFFFFF` | **5,74:1** | Đạt AA; chưa đạt AAA 7:1 |
| `#777777` | `#FFFFFF` | **4,48:1** | Thấp hơn 4,5:1, không đạt AA cho chữ thường |
| `#999999` | `#FFFFFF` | **2,85:1** | Không đạt AA cho chữ thường |

Ngưỡng là **giá trị cần đạt**, không nên làm tròn tỷ lệ 4,48:1 thành 4,5:1 rồi coi là đạt. Trong thực hành, hãy chọn cặp màu có **khoảng dự phòng**, vì trạng thái tương tác, độ trong suốt và nền thực tế có thể làm tương phản giảm.

## 5. Công thức tính tương phản và liên hệ với biểu diễn thông tin

Máy tính thường biểu diễn màu sRGB bằng ba kênh **đỏ, xanh lá, xanh dương**. Ví dụ màu `#666666` có giá trị R = G = B = 102 trong khoảng từ 0 đến 255.

Theo công thức WCAG, trước hết chuẩn hóa mỗi kênh:

```text
c_srgb = channel / 255
```

Sau đó chuyển sang giá trị tuyến tính:

```text
c_linear = c_srgb / 12.92                         nếu c_srgb <= 0.04045
         = ((c_srgb + 0.055) / 1.055) ^ 2.4       nếu c_srgb > 0.04045
```

Tính độ chói tương đối:

```text
L = 0.2126 * R_linear
  + 0.7152 * G_linear
  + 0.0722 * B_linear
```

Tỷ lệ tương phản giữa độ chói sáng hơn `L_light` và tối hơn `L_dark` là:

```text
contrast = (L_light + 0.05) / (L_dark + 0.05)
```

Đối với đen `#000000`, `L = 0`; với trắng `#FFFFFF`, `L = 1`. Do đó:

```text
contrast = (1 + 0.05) / (0 + 0.05) = 21:1
```

Nếu một nền có ảnh, gradient hoặc độ trong suốt, màu cuối cùng mà người dùng nhìn thấy có thể **khác màu CSS ban đầu**. Phải xét màu đã hòa trộn và các vị trí nền khác nhau, đặc biệt ở vị trí chữ có tương phản thấp nhất.

### 5.1. Ví dụ hiện thực hàm tính trên màu sRGB

Đoạn Python dưới đây minh họa thuật toán cho **hai màu HEX sáu chữ số, không có alpha**:

```python
def relative_luminance(hex_color: str) -> float:
    if len(hex_color) != 7 or not hex_color.startswith("#"):
        raise ValueError("Cần màu dạng #RRGGBB")

    try:
        channels = [
            int(hex_color[i:i + 2], 16) / 255
            for i in (1, 3, 5)
        ]
    except ValueError as exc:
        raise ValueError("Mã màu HEX không hợp lệ") from exc

    def linearize(c: float) -> float:
        if c <= 0.04045:
            return c / 12.92
        return ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (linearize(c) for c in channels)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(foreground: str, background: str) -> float:
    first = relative_luminance(foreground)
    second = relative_luminance(background)
    lighter, darker = max(first, second), min(first, second)
    return (lighter + 0.05) / (darker + 0.05)


print(f"{contrast_ratio('#000000', '#FFFFFF'):.2f}:1")  # 21.00:1
print(f"{contrast_ratio('#777777', '#FFFFFF'):.2f}:1")  # ~4.48:1
```

Hàm này nhằm giúp hiểu cách làm, không phải thay công cụ đánh giá hoàn chỉnh. Nó chưa xử lý màu có alpha, gradient, ảnh nền, hệ màu khác sRGB hoặc việc trình duyệt thực sự pha trộn màu trong từng trạng thái.

### 5.2. Vì sao phép đo chỉ là một phần của bài toán?

Tỷ lệ tương phản là **số đo định lượng** giúp kiểm tra một khía cạnh của khả năng nhận biết. Trải nghiệm thật còn chịu ảnh hưởng của phông chữ, nét mảnh/đậm, độ phân giải, hiển thị, điều kiện ánh sáng và các đặc điểm thị giác của người dùng. Đạt 4,5:1 không có nghĩa mọi người đều đọc dễ như nhau.

Đây là ví dụ điển hình về việc kết nối **công thức tính toán** với **quyết định thiết kế HCI**: con số giúp giảm tính chủ quan, còn đánh giá tác vụ và người dùng quyết định liệu giải pháp có hữu ích.

## 6. Thiết kế văn bản và thành phần có độ tương phản tốt

### 6.1. Văn bản thường, chú thích và placeholder

Một giao diện có thể có chữ chính rất rõ nhưng phụ đề, gợi ý dưới trường nhập, thông báo hoặc placeholder mờ đến mức khó đọc. Những nội dung **cần đọc để hoàn thành tác vụ** vẫn phải được đánh giá tương phản phù hợp.

Ví dụ CSS minh họa các màu có khoảng dự phòng so với nền trắng:

```css
:root {
  --surface: #ffffff;
  --text: #1f2937;
  --text-secondary: #374151;
  --border: #4b5563;
  --focus: #1d4ed8;
}

body {
  background: var(--surface);
  color: var(--text);
}

.help-text {
  color: var(--text-secondary);
}

input {
  color: var(--text);
  background: var(--surface);
  border: 2px solid var(--border);
}
```

Những màu này là ví dụ của bảng màu, không phải chứng nhận toàn bộ giao diện đạt WCAG: vẫn cần kiểm tra tương phản thực tế khi màu được kết hợp, khi phần tử bị vô hiệu, khi có hiệu ứng opacity và khi thay theme.

**Placeholder không phải nhãn thay thế.** Khi người dùng bắt đầu nhập, placeholder biến mất; người dùng có thể quên ý nghĩa trường hoặc công nghệ hỗ trợ có thể không nhận được hướng dẫn ổn định. Hãy dùng phần tử `label` có tên rõ và văn bản hướng dẫn riêng nếu cần.

### 6.2. Chữ trên ảnh và gradient

Khi đặt chữ lên ảnh, nền có nhiều vùng sáng tối. Chữ trắng có thể rõ ở góc tối nhưng khó nhìn khi ảnh đổi hoặc bố cục thay đổi trên màn hình nhỏ. Cách xử lý:

- Đặt chữ trên lớp nền đơn sắc đủ tương phản.
- Dùng lớp phủ thích hợp rồi kiểm tra vị trí có tương phản thấp nhất.
- Chọn ảnh và vùng hiển thị có kiểm soát.
- Cho nội dung quan trọng một vùng chữ độc lập với ảnh.

`text-shadow` có thể cải thiện cảm nhận trong một vài trường hợp nhưng **không tự chứng minh** cặp màu đạt ngưỡng. Cần đánh giá trên ảnh thật và các trạng thái hiển thị.

### 6.3. Viền và hình dạng có ý nghĩa

Một nút chỉ có đường viền rất nhạt có thể khó nhận diện là phần tử tương tác; một ô nhập liệu chỉ khác nền rất nhẹ cũng vậy. Với phần thị giác **cần thiết để nhận ra hoặc hiểu trạng thái** của thành phần, tiêu chí non-text contrast ở mức AA thường đòi hỏi tỷ lệ ít nhất **3:1 với màu liền kề**.

Không phải mọi nét trang trí đều phải đạt 3:1. Cần phân biệt nét **cần cho hiểu và thao tác** với nét mang tính trang trí hoặc thông tin đã được thể hiện bằng cách đủ rõ khác.

## 7. Biểu mẫu: báo lỗi bằng chữ, không chỉ viền đỏ

Một ví dụ thiếu khả năng tiếp cận:

```html
<!-- Ví dụ chưa tốt: chỉ có màu đỏ, thiếu nhãn và lý do lỗi -->
<input class="has-error" type="email" placeholder="Email">
```

Người dùng nhìn màu kém không biết tại sao không thể nộp. Trình đọc màn hình có thể không được cung cấp tên trường, dấu hiệu lỗi hoặc hướng dẫn sửa.

Phiên bản có thông tin rõ hơn, biểu diễn **trạng thái sau khi người dùng gửi một địa chỉ email không hợp lệ**:

```html
<form>
  <label for="email">Địa chỉ email (bắt buộc)</label>
  <p id="email-help">Ví dụ: ban@example.com</p>

  <input
    id="email"
    name="email"
    type="email"
    required
    value="dia-chi-sai"
    aria-invalid="true"
    aria-describedby="email-help email-error"
  >

  <p id="email-error" class="field-error">
    <span aria-hidden="true">⚠</span>
    <strong>Lỗi:</strong> Nhập địa chỉ email hợp lệ, ví dụ ban@example.com.
  </p>

  <button type="submit">Gửi đăng ký</button>
</form>
```

```css
.field-error {
  color: #991b1b;
  font-weight: 600;
}

input[aria-invalid="true"] {
  border: 3px solid #991b1b;
}

input:focus-visible,
button:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}
```

Những điểm đáng chú ý:

1. `label` liên kết với `input` qua `for`/`id`, cung cấp tên có thể sử dụng bởi công nghệ hỗ trợ.
2. `required` cho biết trường bắt buộc theo ngữ nghĩa HTML, không cần chỉ dùng dấu sao màu đỏ.
3. `aria-invalid="true"` biểu thị rằng giá trị hiện tại được đánh giá không hợp lệ.
4. `aria-describedby` liên kết trường với hướng dẫn và mô tả lỗi.
5. Có chữ **Lỗi** và câu hướng dẫn cụ thể; biểu tượng cảnh báo chỉ bổ trợ.
6. Viền đỏ và văn bản lỗi cùng truyền tải trạng thái, giúp người dùng nhận biết bằng nhiều cách.

**Lưu ý triển khai:** Ví dụ trên chỉ là markup của **trạng thái đã lỗi**, chưa có logic kiểm tra biểu mẫu. Ứng dụng phải cập nhật `aria-invalid` và nội dung lỗi theo kết quả xác thực, tránh gắn "không hợp lệ" ngay từ đầu khi chưa phù hợp với trải nghiệm. Với lỗi cập nhật động, cân nhắc vùng thông báo trực tiếp (*live region*) hoặc chuyển focus hợp lý đến bảng tóm tắt lỗi; tránh thông báo lặp liên tục mỗi lần gõ.

### 7.1. Thông báo nên mô tả nguyên nhân và cách sửa

So sánh:

| Thông báo | Vấn đề | Thông báo hữu ích hơn |
| --- | --- | --- |
| "Sai" | Không biết sai ở đâu | "Mật khẩu phải có ít nhất 12 ký tự" |
| "Hãy sửa các ô đỏ" | Chỉ dựa vào màu | "Trường Email và Ngày sinh cần được kiểm tra" |
| "Có lỗi xảy ra" | Không biết hành động tiếp theo | "Không lưu được do mất kết nối. Kiểm tra mạng rồi thử lại" |

Hướng dẫn cần **đúng với quy tắc thực tế**: không yêu cầu độ dài hay định dạng dữ liệu khác với kiểm tra của hệ thống.

## 8. Trạng thái và điều khiển: thể hiện bằng màu, nhãn và ngữ nghĩa

### 8.1. Nút bật/tắt và lựa chọn

Một nút toggle chỉ đổi từ xám sang xanh khi được bật khiến người dùng phải dựa vào màu để biết trạng thái. Có thể dùng checkbox có nhãn hoặc một nút có trạng thái truy cập được.

Ví dụ cấu trúc dùng nút khi ứng dụng có hành vi bật/tắt:

```html
<!-- Trạng thái hiện tại: đã bật -->
<button
  type="button"
  aria-pressed="true"
  class="toggle-button is-active"
>
  Thông báo: Đang bật
</button>
```

Nếu ứng dụng dùng JavaScript để đổi trạng thái, nó phải cập nhật **đồng bộ** văn bản, `aria-pressed` và cách trình bày. Nếu thiết kế là một ô lựa chọn thông thường trong biểu mẫu, phần tử `input type="checkbox"` có nhãn thường đơn giản và phù hợp hơn.

Một dấu kiểm trên lựa chọn được chọn, một khung viền khác hoặc nhãn "Đã chọn" đều có thể bổ trợ màu. Trong bảng hay danh sách, phải bảo đảm thông tin trạng thái có thể đến được người dùng dùng công nghệ hỗ trợ.

### 8.2. Đường liên kết

Trong đoạn văn, liên kết có thể khó phân biệt nếu chỉ thay màu chữ, nhất là khi màu gần với văn bản thường. Cách dễ hiểu và bền vững là **gạch chân liên kết**:

```css
a {
  color: #1d4ed8;
  text-decoration: underline;
  text-underline-offset: 0.16em;
}

a:hover {
  text-decoration-thickness: 2px;
}

a:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 2px;
}
```

Màu liên kết vẫn phải có tương phản thích hợp với nền. Trạng thái **focus** của người dùng bàn phím không thể chỉ được thể hiện bằng hiệu ứng `:hover` dành cho con trỏ chuột.

### 8.3. Nút bị vô hiệu và trạng thái đang xử lý

Màu xám nhạt thường dùng cho thành phần bị vô hiệu, nhưng có thể khiến nhãn của nó quá khó đọc. WCAG có một số ngoại lệ cho thành phần bất hoạt, song thiết kế thực tế vẫn nên giúp người dùng hiểu **tại sao** và **khi nào** hành động được phép.

Ví dụ: khi chưa chọn tệp, gần nút "Tải lên" có hướng dẫn "Chọn một tệp trước khi tải lên". Khi đang tải, hiển thị **"Đang tải lên 40%"** hoặc "Đang tải lên…" chứ không chỉ xoay một vòng màu. Nếu dùng chỉ báo tiến trình có thể đo được, cân nhắc dùng `<progress>` hoặc ngữ nghĩa ARIA phù hợp.

## 9. Biểu đồ và trực quan hóa dữ liệu không chỉ dựa vào màu

Biểu đồ thường là nơi thông tin bị mã hóa thành các màu gần nhau. Khi đổi sang in đen trắng hoặc dùng chế độ lọc màu, nhiều đường biểu diễn có thể hòa vào nhau.

Ví dụ một biểu đồ doanh thu ba loại sản phẩm:

| Nhóm | Màu minh họa | Dấu hiệu bổ sung | Giá trị ví dụ |
| --- | --- | --- | ---: |
| A | Xanh dương | Đường **liền**, điểm **tròn** | 120 |
| B | Cam | Đường **gạch**, điểm **vuông** | 96 |
| C | Tím | Đường **chấm**, điểm **tam giác** | 75 |

Nếu giao diện chỉ dùng ba đường có màu khác nhau và một chú giải cũng chỉ có ô màu, nhiều người sẽ khó đối chiếu. Nên dùng **nhãn đặt gần đường biểu diễn**, marker/kiểu nét khác nhau và cung cấp số liệu bằng bảng khi phù hợp.

### 9.1. Ví dụ tư duy thiết kế biểu đồ

```text
Doanh thu (đơn vị minh họa)
120 | A ●─────●─────●  A — nét liền
100 | B ■- - -■- - -■  B — nét gạch
 80 | C ▲· · ·▲· · ·▲  C — nét chấm
    +----------------
        T1    T2   T3
```

Hình ASCII trên chỉ minh họa **mã hóa bằng hình dạng và kiểu nét**, không nhằm biểu diễn chính xác chuỗi số liệu ba tháng. Biểu đồ thực tế cần thang trục, đơn vị, nhãn dữ liệu và mô tả chính xác.

### 9.2. Màu không phải giải pháp cho mọi loại biểu đồ

Với bản đồ nhiệt (*heatmap*) hoặc bản đồ theo vùng (*choropleth*), hàng trăm ô có thể dùng một thang màu liên tục. Không nhất thiết phải ghi tất cả số lên từng ô nếu gây quá tải; có thể:

- Dùng thang màu có độ chói thay đổi hợp lý và chú giải ghi giá trị.
- Cung cấp bảng dữ liệu hoặc danh sách tương đương, có thể tìm kiếm.
- Hiển thị trị số khi focus/hover, nhưng thông tin quan trọng phải có cách tiếp cận bằng bàn phím và công nghệ hỗ trợ.
- Tránh chỉ sử dụng hai màu đỏ và xanh lá để thể hiện mức tốt/xấu.
- Với nhãn hoặc dấu vẽ cần thiết, kiểm tra tương phản theo tiêu chí non-text.

Biểu đồ có dữ liệu đúng nhưng không thể diễn giải vẫn không đạt mục đích **truyền đạt thông tin**.

## 10. Xây dựng hệ thống màu và trạng thái nhất quán

Trong dự án có nhiều màn hình, việc chọn màu tùy hứng cho từng nút dễ gây bất nhất. Nên đặt **design token** cho vai trò màu thay vì đặt tên màu theo cảm tính:

```css
:root {
  --surface: #ffffff;
  --text-primary: #111827;
  --text-secondary: #374151;

  --success-text: #166534;
  --error-text: #991b1b;
  --warning-text: #854d0e;

  --border-input: #4b5563;
  --focus-ring: #1d4ed8;
}

.message {
  background: var(--surface);
  color: var(--text-primary);
  border: 2px solid var(--border-input);
  padding: 0.75rem 1rem;
}

.message--success { border-left: 6px solid var(--success-text); }
.message--error   { border-left: 6px solid var(--error-text); }
.message--warning { border-left: 6px solid var(--warning-text); }
```

Token màu giúp tái sử dụng, nhưng **không tự tạo khả năng tiếp cận**. Mỗi thành phần vẫn cần nhãn hoặc nội dung có nghĩa:

```html
<p class="message message--success">
  <strong>Đã lưu.</strong> Thay đổi của bạn đã được ghi nhận.
</p>

<p class="message message--error">
  <strong>Không lưu được.</strong> Hãy thử lại sau khi kiểm tra kết nối.
</p>
```

Ở ví dụ này, màu viền làm thông điệp dễ nhận ra, còn nội dung chữ cung cấp trạng thái. Khi theme đổi sang nền tối, không nên giữ nguyên toàn bộ màu chữ mặc định từ theme sáng mà không đo lại cặp màu. Tốt hơn là định nghĩa token theo **vai trò** cho mỗi theme rồi kiểm tra tất cả tổ hợp thực tế.

### 10.1. Trạng thái có thể thay đổi theo thời gian

Một trường nhập có thể ở các trạng thái **mặc định → focus → nhập dữ liệu → lỗi → sửa đúng → thành công**. Nếu chỉ thiết kế ảnh tĩnh của trạng thái mặc định, giao diện vẫn có thể mất khả năng tiếp cận lúc hoạt động.

```mermaid
flowchart TD
  A[Chưa nhập] --> B[Đang nhập]
  B --> C{Dữ liệu hợp lệ?}
  C -->|Không| D[Hiển thị lỗi có chữ và liên kết với trường]
  D --> B
  C -->|Có| E[Cho phép gửi]
  E --> F[Thông báo kết quả có nội dung]
```

Đây là một **máy trạng thái đơn giản**. Lập trình viên có thể kiểm thử từng chuyển trạng thái và sự nhất quán giữa trạng thái nội bộ, nhãn hiển thị, màu sắc và thuộc tính trợ năng.

## 11. Chế độ tương phản cao, zoom và tùy chọn hiển thị

Người dùng có thể bật **chế độ màu tương phản cao** (*forced colors* trên một số trình duyệt/hệ điều hành), phóng to nội dung hoặc thay đổi thiết lập hiển thị. Những thay đổi này có thể làm màu CSS bị thay thế hoặc bố cục đổi kích thước.

Một số lưu ý kỹ thuật:

- Không dùng hình nền hoặc màu nền làm nơi **duy nhất** chứa thông tin trạng thái.
- Tránh chỉ dựa vào `box-shadow` cho đường viền focus; trong forced-colors, shadow có thể không được hiển thị như kỳ vọng.
- Dùng `outline` rõ cho focus và kiểm tra nó có xuất hiện khi điều hướng bằng phím Tab.
- Dùng văn bản thật thay cho chữ vẽ thành hình khi có thể để hỗ trợ phóng to và đọc bằng công nghệ hỗ trợ.
- Kiểm tra bố cục khi zoom, tăng kích thước chữ và khi nội dung có chuỗi dài; không để nhãn lỗi bị cắt hoặc che mất.

Ví dụ:

```css
.action:focus-visible {
  outline: 3px solid currentColor;
  outline-offset: 3px;
}

@media (forced-colors: active) {
  .action:focus-visible {
    outline: 3px solid Highlight;
  }
}
```

`Highlight` là tên màu hệ thống có thể giúp giữ chỉ báo trong chế độ forced-colors; kết quả cụ thể vẫn phải thử trong môi trường mục tiêu. Không nên vô hiệu chế độ forced-colors trên diện rộng chỉ để giữ màu thương hiệu.

## 12. Mã HTML có ngữ nghĩa quan trọng như màu sắc

Một đoạn giao diện có thể trông giống nút nhưng không thật sự là nút:

```html
<!-- Khó thao tác với bàn phím và thiếu ngữ nghĩa tương tác -->
<div class="button-looking">Lưu</div>
```

Dù nền xanh và chữ trắng đạt tương phản, đoạn HTML này không có sẵn hành vi bàn phím và ngữ nghĩa của nút:

```html
<button type="button">Lưu thay đổi</button>
```

Phần tử `button` có vai trò và hỗ trợ thao tác mặc định rõ ràng hơn. Tương tự, nên dùng `label` cho trường nhập, `a href` cho liên kết, heading có cấp hợp lý, bảng có tiêu đề khi dữ liệu là bảng.

### 12.1. Cây trợ năng và thông tin trạng thái

Trình duyệt chuyển các phần tử giao diện thành thông tin mà công nghệ hỗ trợ có thể sử dụng, thường gồm:

- **Vai trò** (*role*): nút, liên kết, trường nhập, checkbox, thông báo.
- **Tên truy cập được** (*accessible name*): nút "Lưu thay đổi", trường "Địa chỉ email".
- **Trạng thái/giá trị**: đã chọn, mở/đóng, không hợp lệ, đang tải, giá trị nhập.
- **Mô tả**: hướng dẫn liên quan hoặc lý do xảy ra lỗi.

Một chấm xanh vẽ bằng CSS không tự thêm thông tin "đã hoàn tất" vào cây trợ năng. Phải bổ sung văn bản và ngữ nghĩa thích hợp. **ARIA** hỗ trợ bổ sung khi HTML gốc chưa đủ, nhưng không thay thế hành vi của phần tử gốc; sử dụng sai ARIA có thể khiến trạng thái được đọc khác với giao diện thật.

## 13. Quy trình đánh giá khả năng tiếp cận

Một nhóm phát triển nên kiểm tra từ khi thiết kế đến lúc triển khai, thay vì chờ sản phẩm hoàn thiện mới đo màu.

### Bước 1 — Liệt kê thông tin quan trọng và hành động

Chọn một màn hình và xác định thông tin quyết định: trạng thái hoàn tất/thất bại, vị trí cần nhập, mức ưu tiên, câu trả lời đúng/sai, nút quan trọng, chỉ số biểu đồ.

Với mỗi thông tin, hãy hỏi: **Nếu người dùng không phân biệt được màu đang dùng, họ còn biết điều này bằng cách nào?**

### Bước 2 — Kiểm tra tỷ lệ tương phản ở từng trạng thái

Ghi lại các cặp màu chữ/nền và thành phần cần thiết. Đo tại trạng thái mặc định, focus, hover, error, success, dark mode, overlay và biểu đồ. Kiểm tra hình ảnh và độ trong suốt trên nền thực tế.

Cần ghi rõ:

- Vai trò thành phần và màu chữ/nền.
- Kích thước, độ đậm chữ để xác định ngưỡng thường hay chữ lớn.
- Tỷ lệ đo được và mức mục tiêu.
- Cách thành phần thay đổi khi tương tác.

### Bước 3 — Thử bỏ kênh màu

Có thể kiểm tra bằng chế độ thang xám, bộ lọc mô phỏng các dạng khó phân biệt màu hoặc bản in đen trắng. Công cụ mô phỏng chỉ là **gợi ý phát hiện vấn đề**, không tái tạo đầy đủ trải nghiệm của mọi người.

Kiểm tra xem người dùng vẫn xác định được **liên kết, trạng thái, nhóm dữ liệu, thông báo lỗi và lựa chọn đang được chọn** khi không dựa vào màu.

### Bước 4 — Điều hướng bằng bàn phím và công nghệ hỗ trợ

Dùng Tab/Shift+Tab để tới trường và nút, Enter/Space để kích hoạt phần tử tương ứng, theo dõi thứ tự focus và chỉ báo focus. Thử với trình đọc màn hình trên ít nhất môi trường thực tế mà sản phẩm hỗ trợ:

- Tên trường có được đọc rõ?
- Khi có lỗi, trường sai và hướng dẫn sửa có được liên kết?
- Tình trạng bật/tắt được báo bằng trạng thái có thể truy cập?
- Dữ liệu trong biểu đồ hoặc bảng có cách đọc phù hợp?
- Nội dung cập nhật động có được thông báo đúng thời điểm?

### Bước 5 — Kiểm thử tự động, kiểm thử thủ công và người dùng thật

Các công cụ như **axe DevTools**, **Lighthouse** hoặc bộ kiểm tra tương phản có thể hỗ trợ tìm lỗi phổ biến. Nhưng công cụ tự động không biết đầy đủ **ý định nghiệp vụ** của từng màu, có thể không thấy trạng thái tương tác chưa mở và không thay thế đánh giá thủ công.

Nếu có điều kiện, kiểm thử cùng người dùng có nhu cầu tiếp cận khác nhau, với tác vụ thực tế thay vì chỉ hỏi cảm nhận về màu sắc. Ghi nhận nơi họ mắc kẹt, nguyên nhân và thay đổi cần thiết.

### Bước 6 — Đưa vào quy trình phát triển

Định nghĩa token màu đã kiểm tra, tái sử dụng component có ngữ nghĩa, thêm kiểm thử cho trạng thái lỗi và focus, rồi kiểm tra lại khi đổi theme hoặc thiết kế. Các chỉ số như "100% nút có màu đúng" không thay thế việc xác nhận **người dùng có thể hoàn thành tác vụ**.

## 14. Tình huống áp dụng: một bảng điểm học tập

Một ứng dụng học tập hiển thị kết quả bài tập:

| Học viên | Điểm | Trạng thái |
| --- | ---: | --- |
| An | 9,0 | Đạt |
| Bình | 4,0 | Cần cải thiện |
| Chi | — | Chưa chấm |

Nếu chỉ dùng nền xanh cho An, đỏ cho Bình và xám cho Chi, học viên và giáo viên có thể bỏ lỡ trạng thái. Một thiết kế rõ hơn:

- Giữ **điểm số** dưới dạng văn bản với tương phản tốt.
- Hiển thị **Đạt**, **Cần cải thiện**, **Chưa chấm** như nội dung đọc được.
- Có thể dùng biểu tượng kèm theo, nhưng tránh biến biểu tượng thành dấu hiệu duy nhất.
- Trong biểu đồ tiến bộ, nhãn trực tiếp hoặc bảng dữ liệu giúp xác định từng học viên mà không chỉ dựa vào màu đường.
- Khi dữ liệu chưa được chấm, dùng dấu `—` kèm trạng thái rõ ràng; không tự diễn giải thành điểm 0.

### 14.1. Biến quy tắc thiết kế thành kiểm thử

Từ bảng điểm, có thể nêu các bất biến của giao diện:

1. Mỗi dòng kết quả phải có **trạng thái bằng chữ** trong dữ liệu hiển thị hoặc cấu trúc tương đương có thể truy cập.
2. Nếu một kết quả đổi từ "Chưa chấm" sang "Đạt", giao diện và tên/trạng thái được công nghệ hỗ trợ nhận diện phải cùng được cập nhật.
3. Đổi theme không được làm biến mất nội dung trạng thái hoặc làm mất khả năng nhận diện focus.
4. Người dùng có thể hoàn thành tác vụ "Tìm học viên cần cải thiện" mà không cần phân biệt màu.

Đây là cách đưa khái niệm HCI thành **yêu cầu hành vi có thể kiểm tra**. Thuật toán phân loại kết quả có thể hoàn toàn chính xác trong phần mềm nhưng giao diện vẫn thất bại nếu người dùng không thể đọc hoặc nhận biết kết quả.

## 15. Các hiểu nhầm thường gặp

| Nhận định | Vấn đề | Cách hiểu đúng |
| --- | --- | --- |
| "Đã dùng màu đỏ rất đậm nên thông báo lỗi đủ tiếp cận" | Người dùng vẫn có thể không biết đỏ nghĩa là gì | Thêm chữ "Lỗi", nội dung rõ và mối liên hệ với thành phần |
| "Bất kỳ chữ nào 3:1 đều đạt AA" | Chữ thường thường cần ít nhất 4,5:1 | Xác định loại và kích thước chữ trước khi đánh giá |
| "4,48:1 gần bằng 4,5:1 nên chấp nhận" | Ngưỡng là điều kiện phải đạt | Chọn cặp màu có khoảng dự phòng |
| "Có biểu tượng là đủ, không cần chữ" | Biểu tượng có thể mơ hồ và không có tên truy cập được | Dùng nhãn/mô tả và ngữ nghĩa phù hợp |
| "Kiểm tra trên một ảnh chụp là xong" | Hover, focus, dark mode, lỗi, overlay có thể khác | Kiểm tra từng trạng thái và môi trường thực |
| "Quét tự động không báo lỗi tức là mọi người dùng đều truy cập được" | Công cụ không xác định đầy đủ ý nghĩa và luồng tác vụ | Kết hợp kiểm thử bàn phím, công nghệ hỗ trợ và người dùng |
| "Văn bản lỗi trong placeholder là đủ" | Placeholder biến mất khi nhập, khó phát hiện lỗi | Giữ label ổn định và thông báo lỗi liên kết với trường |
| "Cứ thêm ARIA là đạt" | ARIA sai làm tăng nhầm lẫn; HTML thiếu tương tác vẫn thiếu thao tác | Ưu tiên phần tử HTML đúng ngữ nghĩa và kiểm thử hành vi |
| "Chế độ dark mode chỉ cần đảo nền và chữ" | Màu trạng thái, viền, biểu đồ có thể mất tương phản | Đo các cặp màu và dấu hiệu trạng thái trong từng theme |

## 16. Bài tập tự kiểm tra

**Câu 1.** Một biểu mẫu tô viền đỏ quanh ô nhập số điện thoại nhưng không có thông báo. Người dùng nhập sai vẫn không biết phải làm gì. Hai vấn đề chính là gì?

**Trả lời:** Thông tin lỗi chỉ dựa vào màu, và giao diện không cung cấp thông điệp giải thích lỗi/cách sửa. Cần liên kết nhãn, trạng thái lỗi và thông báo rõ với trường nhập.

**Câu 2.** Một đoạn chữ `#777777` trên nền `#FFFFFF` có tương phản khoảng 4,48:1. Có đạt AA cho chữ cỡ 16 CSS px, không đậm không?

**Trả lời:** **Không.** Chữ này thuộc nhóm thông thường và cần ít nhất 4,5:1. Phải đổi màu/độ tương phản thực tế để đạt ngưỡng; không làm tròn 4,48 lên 4,5.

**Câu 3.** Một đồ thị gồm ba đường đỏ, xanh lá và xanh dương. Có những cách bổ sung nào để người dùng phân biệt?

**Trả lời:** Dùng kiểu nét khác nhau (liền, gạch, chấm), marker khác hình dạng, nhãn trực tiếp và bảng dữ liệu tương đương khi thích hợp. Đừng chỉ đổi sang ba màu khác.

**Câu 4.** Vì sao nút `<div class="button">Lưu</div>` có chữ đủ tương phản vẫn có vấn đề?

**Trả lời:** `div` không có ngữ nghĩa và tương tác bàn phím của nút theo mặc định. Nên dùng `<button>` để cung cấp vai trò, tên và hành vi phù hợp.

**Câu 5.** Một thông báo thành công có chữ "Đã lưu" và viền xanh, nhưng chữ xám nhạt trên nền trắng chỉ đạt 2,8:1. Nó đã đáp ứng đầy đủ yêu cầu ở bài chưa?

**Trả lời:** Chưa. Nó không chỉ dựa vào màu nhưng **tương phản chữ thường vẫn không đạt** mức AA 4,5:1. Hai yêu cầu phải được đánh giá riêng.

**Câu 6.** Một nhóm dùng CSS `opacity: 0.5` cho nội dung hướng dẫn quan trọng. Khi nào cần đo lại?

**Trả lời:** Cần tính màu thực được pha với nền sau opacity và đo tại các trạng thái liên quan. Độ tương phản của màu nguồn không bảo đảm màu cuối cùng đạt yêu cầu.

**Câu 7.** Một nút bật/tắt đổi màu khi kích hoạt nhưng trạng thái `aria-pressed` không cập nhật. Sai ở tầng nào?

**Trả lời:** Trạng thái trực quan và trạng thái cung cấp cho công nghệ hỗ trợ **không nhất quán**. Cần đồng bộ trạng thái logic, văn bản và ngữ nghĩa truy cập.

**Câu 8.** Một hệ thống đã dùng bộ lọc mô phỏng mù màu và công cụ quét tự động. Còn việc gì đáng làm?

**Trả lời:** Thử thao tác bàn phím, trình đọc màn hình, phóng to/chế độ tương phản cao, kiểm tra các trạng thái động, và quan sát người dùng thực hiện tác vụ quan trọng trong bối cảnh thực tế.

## 17. Checklist ứng dụng ngay

Trước khi chấp nhận một màn hình hoặc thành phần mới, hãy xác nhận:

- [ ] Thông tin quan trọng vẫn hiểu được khi bỏ qua màu sắc.
- [ ] Văn bản thường và văn bản lớn đạt ngưỡng tương phản thích hợp ở mọi theme quan trọng.
- [ ] Viền, biểu tượng và đồ họa cần thiết có tương phản đủ với màu liền kề.
- [ ] Thông báo lỗi có chữ rõ và mô tả cách xử lý; không chỉ có viền đỏ.
- [ ] Trường nhập có label ổn định, mô tả lỗi được liên kết và trạng thái trợ năng đúng.
- [ ] Liên kết và điều khiển có dấu hiệu nhận diện ngoài màu.
- [ ] Focus có thể nhận biết khi thao tác bàn phím.
- [ ] Biểu đồ có nhãn, kiểu nét/hình dạng hoặc cách đọc dữ liệu thay thế phù hợp.
- [ ] Giao diện giữ được ý nghĩa khi zoom, đổi theme hoặc bật chế độ tương phản cao.
- [ ] Kiểm thử tự động được bổ sung bằng đánh giá thủ công và tác vụ thực tế.

## 18. Ghi nhớ

**Độ tương phản** trả lời câu hỏi *hai màu có đủ khác nhau về độ chói để nhận biết nội dung không?*; còn **không chỉ dùng màu** trả lời câu hỏi *nếu không phân biệt màu, người dùng có còn hiểu thông tin và thao tác được không?* Hai câu hỏi bổ sung cho nhau và cần được kiểm tra riêng.

Hãy dùng ngưỡng WCAG như một công cụ đo có căn cứ, kết hợp **văn bản, cấu trúc, hình dạng, kiểu nét và ngữ nghĩa HTML** để truyền đạt ý nghĩa. Khi thiết kế các trạng thái và kiểm thử tác vụ bằng nhiều phương thức tương tác, chúng ta biến yêu cầu tiếp cận từ một chi tiết thẩm mỹ thành một phần của **tính đúng đắn trong giao tiếp giữa con người và hệ thống máy tính**.
