# Thiết kế vật liệu, màu sắc và chế độ hòa trộn

> **Trọng tâm bài học:** thiết kế hợp đồng vật liệu 2D nối dữ liệu màu, biểu diễn alpha, chế độ hòa trộn và thứ tự vẽ thành một kết quả kiểm chứng được. **Nguyên tắc cốt lõi:** chỉ so sánh hay sửa màu sau khi xác định cùng không gian RGB, đúng quy ước alpha và đúng backdrop tại từng bước ghép lớp.

## Mục tiêu học tập

- Phân biệt texture, shader, material và tham số riêng của một đối tượng 2D.
- Phân loại một giá trị RGBA theo RGB mã hóa sRGB hoặc RGB tuyến tính; tách vai trò alpha khỏi độ sáng.
- Tính source-over cho nền đục và nền bán trong suốt, chuyển đổi chính xác giữa straight alpha và premultiplied alpha.
- Chọn source-over, cộng sáng, multiply hoặc screen và giải thích lựa chọn theo vai trò hình ảnh.
- Dự đoán ảnh hưởng của thứ tự vẽ, nhóm trung gian và opacity nhóm bằng kết quả số cụ thể.
- Dựng một thử nghiệm tái hiện được, kiểm tra dữ liệu biên và lập tiêu chí nghiệm thu trước khi đưa vật liệu vào cảnh đông đối tượng.

Một sprite khói có thể đẹp trên nền tối nhưng tạo viền đen trên nền sáng. Một vòng sáng có thể làm cảnh sống động, hoặc che mất tín hiệu nguy hiểm khi nhiều hiệu ứng chồng lên nhau. Những vấn đề này không chỉ thuộc về hình vẽ gốc: kết quả còn phụ thuộc vào cách biểu diễn màu, alpha, vật liệu và thứ tự vẽ.

Bài học xây dựng một mô hình đủ nhỏ để tự tính và kiểm tra, sau đó dùng một phòng thử Canvas 2D không cần tài nguyên bên ngoài. Mục tiêu là lựa chọn có lý do, không phải thử ngẫu nhiên các tên blend mode cho đến khi thấy đẹp.

## 1. Bối cảnh, phạm vi và kiến thức cần có

Bạn cần biết biến, hàm, mảng và vòng lặp JavaScript; hiểu pixel, sprite và vòng lặp dựng hình ở mức cơ bản. Không cần biết viết shader hay dùng một engine cụ thể. Các giá trị màu trong phần toán học được chuẩn hóa về `[0, 1]`; các phép nhân RGB thực hiện riêng trên từng kênh.

**Phạm vi:** vật liệu cho đồ họa 2D và nguyên mẫu trò chơi. Bài không thiết kế mô hình phản xạ vật lý đầy đủ, hệ ánh sáng HDR hay công cụ quản lý màu cho sản xuất phim. Các chi phí hiệu năng được nêu dưới dạng điều cần đo, không phải kết quả benchmark của một thiết bị.

## 2. Vật liệu là một hợp đồng dựng hình

### 2.1. Bốn thứ thường bị gọi chung là “màu của sprite”

| Thành phần | Trả lời câu hỏi gì? | Ví dụ |
|---|---|---|
| Texture | Hình ảnh nguồn chứa dữ liệu nào? | Ảnh chiếc lá và đường biên alpha |
| Shader | Mỗi fragment/pixel được tính như thế nào? | Lấy mẫu texture, nhân tint, tạo viền |
| Material | Bộ shader và trạng thái/tham số nào được dùng? | Shader sprite không nhận sáng, nguồn alpha chuẩn, blend source-over |
| Tham số đối tượng | Đối tượng này khác đối tượng khác ở đâu? | Tint tím, opacity 0,6, vùng UV của một frame |

Tùy engine, blend state, sampler và ánh sáng có thể nằm ở material, renderer hoặc pipeline. Vì vậy, “material” ở đây là hợp đồng logic, không phải lời hứa rằng mọi API có cùng một lớp hay cùng tên thuộc tính.

Có thể mô tả hợp đồng của một sprite như sau:

```text
Vật liệu lá cây:
  dữ liệu màu nguồn: ảnh màu sRGB
  alpha đưa ra khỏi shader: premultiplied
  shader: sprite không nhận sáng
  tint: nhân RGB, trắng là trung tính
  opacity: nhân vào cả RGB đã premultiply và alpha
  blend: source-over khớp đầu ra premultiplied
  lọc texture: tuyến tính; atlas có vùng đệm phù hợp
  thứ tự: lớp thế giới, sắp theo chân đối tượng
```

Đây là ví dụ thiết kế, không phải cú pháp cấu hình của một engine. Hợp đồng cần được thống nhất giữa người tạo ảnh, bước import và mã dựng hình. Đổi riêng blend state không đảm bảo sửa được ảnh đã xử lý sai ở bước trước.

### 2.2. Tách vật liệu dùng chung và trạng thái riêng

Giả sử có 200 viên đá dùng cùng shader, atlas và blend mode. Không cần tạo 200 bản vật liệu chỉ vì mỗi viên có tint khác nhau, nếu renderer hỗ trợ màu theo đỉnh hoặc tham số theo đối tượng. Ngược lại, sửa trực tiếp một material dùng chung để làm một viên đá nhấp nháy có thể khiến tất cả viên đá cùng đổi màu.

Quy tắc thiết kế hữu ích:

1. Chia sẻ phần bất biến: shader, quy ước alpha, texture và cấu hình nền tảng.
2. Tách phần biến thiên: tint, opacity, giá trị hiệu ứng và dữ liệu hoạt ảnh.
3. Kiểm tra cách engine truyền tham số riêng; không mặc định rằng mọi tham số shader đều là riêng từng sprite.
4. Chỉ tạo biến thể vật liệu khi hành vi dựng hình thực sự khác, chẳng hạn một nhóm phát sáng bằng phép cộng thay vì source-over.

Số lượng material không tự quyết định số draw call. Thứ tự vẽ, atlas, clipping, số pass và cách batching của renderer cũng tham gia. Đừng đổi cấu trúc dữ liệu chỉ dựa trên một con số trong bảng tài nguyên.

## 3. Màu sắc: phải biết mình đang tính trong không gian nào

### 3.1. RGB chưa đủ mô tả ý nghĩa

`(0.5, 0.5, 0.5)` có thể là một bộ số đã mã hóa sRGB, hoặc một bộ số tuyến tính tỷ lệ với cường độ ánh sáng. Hai cách hiểu không cho cùng màu hiển thị. Khi cộng hoặc nội suy các đại lượng ánh sáng, một pipeline tuyến tính giúp phép toán phù hợp với ý nghĩa đó. Khi phối màu mang tính mỹ thuật, một số công cụ hoặc API lại quy định không gian tính riêng.

Với kênh sRGB chuẩn hóa `u` trong `[0, 1]`, phép giải mã và mã hóa dùng trong ví dụ của bài là:

```text
Giải mã sRGB -> tuyến tính:
  u <= 0.04045 : u / 12.92
  còn lại     : ((u + 0.055) / 1.055) ^ 2.4

Mã hóa tuyến tính -> sRGB:
  l <= 0.0031308 : 12.92 * l
  còn lại       : 1.055 * l ^ (1 / 2.4) - 0.055
```

Đây không phải phép lũy thừa gamma 2,2 duy nhất trên toàn miền. Alpha không đi qua hai hàm chuyển đổi RGB này. Tham khảo định nghĩa và mã chuyển đổi trong [CSS Color Module Level 4](https://www.w3.org/TR/css-color-4/#color-conversion-code).

**Ví dụ tự tính:** trắng phủ đen với alpha 0,5, nếu trộn trong RGB tuyến tính, cho cường độ `0.5`. Mã hóa sRGB của kết quả xấp xỉ `0.73536`. Nếu nội suy trực tiếp hai mã sRGB 0 và 1, kết quả mã là `0.5`. Sự khác biệt này không chứng minh một trình duyệt hay engine bị lỗi: trước hết phải xác định quy ước của pipeline đang kiểm tra.

Trong phòng thử bên dưới, các màu CSS được giao cho Canvas xử lý theo API của trình duyệt. Chúng **không** được dùng làm ảnh chuẩn pixel-perfect cho bộ tính tuyến tính của bài. Muốn đối chiếu số, phải kiểm soát cả color space, alpha representation, làm tròn và định dạng đích.

### 3.2. Màu hình ảnh khác dữ liệu số

Một ảnh dùng để biểu diễn màu lá không cùng ý nghĩa với một ảnh lưu mask độ ướt. Nếu giải mã sRGB cho dữ liệu mask `0.5`, nó thành khoảng `0.214`, khiến ngưỡng hoặc mức ảnh hưởng thay đổi. Vì vậy, khi import, hãy ghi rõ:

- **Ảnh màu:** thường cần diễn giải màu theo metadata/cấu hình màu của dự án.
- **Dữ liệu số:** mask, độ cao hoặc các tham số đóng gói cần cách đọc đúng dữ liệu, không tự coi là màu hiển thị.
- **Alpha:** theo quy ước của pipeline, không được “sửa gamma” cùng RGB chỉ vì nằm trong ảnh RGBA.

Đây là lý do tên file đẹp hay xấu không đủ làm hợp đồng tài nguyên. Cần ghi ý nghĩa của từng kênh.

### 3.3. Tint không phải thao tác thay màu tùy ý

Với texture straight alpha, một mô hình tint đơn giản là:

```text
Cs = textureRGB * tintRGB
as = textureAlpha * opacity
```

Tint trắng `(1, 1, 1)` giữ RGB. Tint `(1, 0.5, 0.5)` giảm hai kênh xanh lục và xanh lam; nó không tự biến mọi pixel thành đỏ. Một pixel xanh lam thuần nhân tint đỏ thuần sẽ thành đen, không thành đỏ. Muốn thay toàn bộ màu của hình mà giữ silhouette, có thể dùng RGB cố định với alpha nguồn. Muốn nháy trắng khi nhận tác động, có thể nội suy RGB về trắng. Đó là các hành vi shader khác nhau, không nên cùng đặt tên “tint”.

Khi thiết kế API của trò chơi, đặt tên theo ý nghĩa như `multiplyTint`, `flashAmount`, `opacity`, thay vì một trường `color` gánh tất cả. Việc tách này cũng giúp hoạt ảnh không vô tình ghi đè trạng thái màu của gameplay.

## 4. Alpha: độ phủ, độ mờ và biểu diễn dữ liệu

### 4.1. Alpha không phải kênh độ sáng

Trong mô hình compositing đơn giản, alpha mô tả mức đóng góp/độ che phủ của lớp. Một pixel đen có alpha 1 vẫn che hoàn toàn nền. Một pixel trắng có alpha 0 không đóng góp hình ảnh trong source-over. Vùng biên được khử răng cưa thường chứa alpha trung gian ngay cả khi phần bên trong vật thể là đục.

Một giá trị alpha có thể gom cả độ phủ hình học và opacity của chất liệu thành một hệ số. Mô hình này tiện cho sprite, nhưng không mô phỏng đầy đủ mọi hiện tượng truyền sáng qua kính hoặc nhiều lớp vật liệu thực. Đừng suy ra độ dày vật lý từ alpha của một PNG.

### 4.2. Straight và premultiplied alpha

Đặt `C` là RGB chưa nhân alpha và `a` là alpha:

```text
straight:       [C.r, C.g, C.b, a]
premultiplied:  [C.r*a, C.g*a, C.b*a, a] = [p.r, p.g, p.b, a]
```

Màu cam `(1, 0.4, 0)` với alpha `0.25` có:

```text
straight       = [1,    0.4, 0, 0.25]
premultiplied  = [0.25, 0.1, 0, 0.25]
```

Đó là hai cách biểu diễn cùng một đóng góp màu, không phải hai hiệu ứng hình ảnh khác nhau. Khi alpha bằng 0, việc chia để lấy lại RGB không xác định; bài chọn trả RGB 0 để có biểu diễn chuẩn hóa `[0, 0, 0, 0]`.

Hai lỗi đối xứng thường gặp:

- Dữ liệu **đã premultiply**, nhưng blend lại nhân alpha một lần nữa: biên mềm bị tối do alpha bị tính hai lần vào đóng góp RGB.
- Dữ liệu **straight**, nhưng blend coi RGB đã premultiply: biên có thể quá sáng, thậm chí vùng alpha thấp còn đóng góp RGB quá lớn.

Nếu đầu vào shader đã premultiplied và bạn muốn giảm opacity còn hệ số `k`, phải giảm cả `p` lẫn `a`:

```text
p_mới = p_cũ * tintRGB * k
a_mới = a_cũ * k
```

Chỉ sửa alpha nhưng giữ nguyên `p` không phải fade đúng của biểu diễn này. Ngược lại, nếu shader tạo straight RGB, hãy áp dụng đúng hợp đồng straight và chỉ premultiply ở bước đã quy định. Không đoán trạng thái bằng đuôi `.png`: cách nạp và xử lý trong runtime mới quyết định dữ liệu tại điểm hòa trộn.

### 4.3. Vì sao biên dễ lộ lỗi hơn phần giữa?

Ở vùng giữa sprite đục, `a = 1`, nên straight và premultiplied có RGB bằng nhau. Ở biên `a = 0.1`, một lần nhân thừa biến đóng góp màu từ hệ số `0.1` thành `0.01`. Lỗi gần như bị khuếch đại theo cảm nhận ở vùng mảnh và mềm.

Ngoài mismatch alpha, còn có nguyên nhân khác:

- RGB của texel trong suốt bị nội suy vào vùng nhìn thấy khi lọc.
- Mipmap hoặc ảnh xuất được tạo trên nền matte đen/trắng không phù hợp.
- Atlas thiếu khoảng đệm, lấy mẫu lẫn sprite bên cạnh.
- Tọa độ UV, clamp/wrap hoặc nén texture làm mép bị nhiễm màu.

Đừng dùng “tăng alpha lên một chút” để che tất cả lỗi viền. Hãy thử sprite trên nền đen, trắng, xám và màu bão hòa; sau đó kiểm tra từng khâu từ ảnh nguồn đến blend state.

## 5. Tính source-over cho đúng cả RGB lẫn alpha

### 5.1. Ký hiệu

Trong một lần vẽ:

- `s` là **source**, lớp mới đang vẽ.
- `b` là **backdrop**, nội dung đã có ở vị trí đó.
- `Cs`, `Cb` là RGB straight trong **cùng không gian tính**.
- `as`, `ab` là alpha tương ứng.
- `ps = as*Cs`, `pb = ab*Cb` là RGB premultiplied.

Source-over cho đầu ra premultiplied:

```text
ao = as + ab * (1 - as)
po = ps + pb * (1 - as)

nếu ao > 0: Co = po / ao
nếu ao = 0: chọn Co = (0, 0, 0)
```

Phân biệt `po` và `Co` rất quan trọng. Không được trả `po` vào một API đang chờ straight RGB rồi lại nhân alpha. Mô hình source-over và các ký hiệu liên quan được mô tả trong [W3C Compositing and Blending](https://www.w3.org/TR/compositing-1/#simplealphacompositing).

### 5.2. Ví dụ nền đục

Lớp mới màu đỏ `(1, 0, 0)`, alpha `0.25`; nền xanh lam đục `(0, 0, 1)`:

```text
ao = 0.25 + 1 * 0.75 = 1
po = 0.25*(1,0,0) + 1*(0,0,1)*0.75
   = (0.25, 0, 0.75)
Co = (0.25, 0, 0.75)
```

Công thức hay gặp `Cout = Cs*as + Cb*(1-as)` đúng cho màu khi nền đục. Nó không phải công thức straight RGB tổng quát khi nền cũng có alpha.

### 5.3. Ví dụ hai lớp bán trong suốt

Đỏ alpha `0.5` phủ xanh lam alpha `0.5` trên một đích trong suốt:

```text
ao = 0.5 + 0.5*0.5 = 0.75
po = (0.5,0,0) + (0,0,0.5)*0.5 = (0.5,0,0.25)
Co = (2/3, 0, 1/3)
```

Nếu sau đó đặt kết quả lên nền đen đục, đóng góp RGB nhìn thấy là `(0.5, 0, 0.25)`. Con số `(2/3, 0, 1/3)` là màu straight của lớp kết quả, không phải màu đã hiển thị lên nền đen.

Đảo thứ tự hai lớp cho `Co = (1/3, 0, 2/3)` với cùng alpha `0.75`. Do đó, source-over nói chung **không giao hoán**. Nếu batching đổi thứ tự mà không giữ quan hệ che phủ, đổi màu là kết quả toán học, không phải lỗi làm tròn.

### 5.4. Blend factor phải khớp đầu ra shader

Trong API đồ họa cấp thấp dùng phép cộng, có thể biểu diễn source-over như sau:

| RGB do shader xuất | Hệ số RGB nguồn | Hệ số RGB đích | Hệ số alpha nguồn | Hệ số alpha đích |
|---|---|---|---|---|
| Straight RGB | `as` | `1-as` | `1` | `1-as` |
| Premultiplied RGB | `1` | `1-as` | `1` | `1-as` |

Bảng giả định RGB trong đích được tích lũy theo biểu diễn premultiplied phù hợp. Điểm dễ bỏ sót là **phương trình alpha có hệ số riêng**. Dùng `as` cho cả kênh alpha sẽ tạo `as²` ở hạng nguồn thay vì `as`.

Đây là mô hình giải thích, không phải lệnh gọi trực tiếp cho mọi engine. Khi dùng engine, ưu tiên chế độ blend đã tài liệu hóa; khi dùng API thấp, đọc tài liệu về blend RGB/alpha riêng và định dạng render target. Không dán một cặp hằng số từ engine này sang engine khác chỉ vì tên chế độ giống nhau.

## 6. Chọn chế độ hòa trộn theo vai trò

### 6.1. Đừng lẫn hàm trộn màu với phép ghép lớp

Với source-over kết hợp một hàm blend `B(Cb, Cs)`, ta có thể viết:

```text
ao = as + ab*(1-as)
po = as*(1-ab)*Cs
   + as*ab*B(Cb, Cs)
   + (1-as)*ab*Cb
```

Ba hạng RGB tương ứng với phần chỉ có nguồn, phần giao nhau và phần nền còn lộ. Sau đó chia `po` cho `ao` nếu cần straight RGB. Công thức này giúp tránh lỗi “multiply cả RGB lẫn alpha của hai pixel” một cách tùy tiện.

Các hàm theo từng kênh dùng trong bài:

```text
normal:    B(b, s) = s
multiply:  B(b, s) = b*s
screen:    B(b, s) = 1 - (1-b)*(1-s)
```

Hàm `B` xử lý RGB straight; alpha và phần không giao nhau vẫn cần được ghép đúng. Tên và định nghĩa được đối chiếu với [các chế độ blend của W3C](https://www.w3.org/TR/compositing-1/#blending).

### 6.2. Bảng lựa chọn ban đầu cho nguyên mẫu

| Cần biểu đạt | Lựa chọn thử trước | Điều phải kiểm tra |
|---|---|---|
| Nhân vật, cây cối, UI thông thường | Source-over | Thứ tự vẽ, biên alpha, độ tương phản |
| Khói, bụi có màu và có khả năng che cảnh | Source-over | Chồng nhiều lớp có làm mất thông tin chơi không? |
| Điểm sáng, hạt phát sáng cách điệu | Cộng sáng | Có cháy trắng, mất hình hoặc quá mạnh trên nền sáng không? |
| Bóng đổ phẳng, vùng nhuộm tối | Multiply | Phạm vi áp dụng, màu trung tính, nền bị tác động |
| Quầng sáng mềm mang tính mỹ thuật | Screen | Sắc độ trên các nền và tương tác với nhóm |
| Hình pixel art chỉ đục hoặc trong suốt | Cutout nếu pipeline phù hợp | Ngưỡng cắt, răng cưa và hành vi khi thu nhỏ |

Đây là điểm khởi đầu của thiết kế, không phải luật rằng khói luôn dùng một mode hay mọi ánh sáng đều phải cộng.

### 6.3. Multiply và screen: màu trung tính hữu ích hơn tên gọi

Trong miền RGB `[0,1]`, xét riêng hàm blend ở vùng giao:

- Multiply với trắng giữ màu nền; với đen cho đen.
- Screen với đen giữ màu nền; với trắng cho trắng.

Với backdrop đục, nguồn alpha `a`, công thức rút gọn là:

```text
Cout = (1-a)*Cb + a*B(Cb,Cs)
```

Ví dụ `Cb=(0.5,0.6,0.7)`, `Cs=(0.8,0.2,0.4)`, `a=0.5`:

```text
multiply: B=(0.4,0.12,0.28) -> Cout=(0.45,0.36,0.49)
screen:   B=(0.9,0.68,0.82) -> Cout=(0.70,0.64,0.76)
```

Những số này được tính trong không gian đã chọn, chưa tự mang ý nghĩa “màu CSS cuối cùng”. Với nền trong suốt, không được bỏ các hạng alpha nền của công thức tổng quát.

### 6.4. Cộng sáng không phải source-over “mạnh hơn”

Trong mô hình cộng LDR có chặn miền của bài:

```text
po = min(1, ps + pb)       // từng kênh
ao = min(1, as + ab)
```

Đóng góp nền không bị nhân `(1-as)`. Vẽ nhiều lớp có thể nhanh chóng đạt trần 1 và mất khác biệt. Trong HDR, có thể giữ giá trị lớn hơn 1 rồi tone-map; đó là pipeline khác, không được áp dụng phép chặn này như một quy luật phổ quát.

Tên `add`, `additive` hoặc `lighter` giữa các API không đủ để suy ra cách dùng alpha. Cần xác định RGB nguồn đã được nhân alpha chưa, hệ số RGB thực tế và cách ghi alpha đích. Phòng thử Canvas dùng `lighter` của Canvas; bộ tính minh họa bên dưới ghi rõ mô hình LDR của nó.

### 6.5. Cutout không đồng nghĩa alpha blending

Một vật liệu cutout đơn giản bỏ pixel khi alpha dưới ngưỡng, giữ pixel còn lại như đục. Nó không tạo ra lớp kính alpha 0,4. Dùng ngưỡng có thể phù hợp với một số hình cắt cứng, nhưng làm lá nhỏ hoặc nét mảnh biến mất khi mipmap/thu nhỏ. Muốn chuyển sang cutout, phải thử kích thước hiển thị thật thay vì chỉ nhìn ảnh phóng lớn.

## 7. Thứ tự, nhóm và tính nhất quán của cảnh

### 7.1. Thứ tự là một phần của thiết kế

Một thứ tự hợp lý cho trò chơi 2D góc nhìn từ trên xuống có thể là:

```text
nền -> nền trang trí -> vật thể thế giới -> hiệu ứng -> UI
```

Trong lớp vật thể thế giới, nếu trục Y tăng xuống và muốn vật gần đáy màn hình che vật phía trên, có thể vẽ theo tọa độ **chân** tăng dần. Tọa độ tâm của cây cao thường không phải tiêu chí đúng. Dùng thêm khóa ổn định khi hai đối tượng cùng Y để tránh đảo thứ tự giữa các frame.

```text
khóa vẽ minh họa = (lớp, y_chân, id_ổn_định)
```

Quy tắc này phụ thuộc góc nhìn và hệ trục, không phải sắp xếp bắt buộc của mọi game. Khi có mái nhà, cầu vượt hoặc nhiều cao độ, cần thêm mô hình lớp hợp lý thay vì tiếp tục chèn các offset Y khó giải thích.

### 7.2. Nhóm trung gian tạo một backdrop khác

Vẽ một ngọn đèn multiply trực tiếp lên cảnh cho nó tương tác với màu cảnh. Vẽ nó vào một render target trong suốt cùng các thành phần khác rồi đặt cả nhóm lên cảnh có thể cho kết quả khác, vì backdrop tại thời điểm blend bên trong nhóm khác với backdrop của cảnh.

```mermaid
flowchart LR
    A["Hình A và hình B"] --> D["Vẽ trực tiếp lên cảnh"]
    A --> G["Vẽ vào nhóm trong suốt"]
    G --> C["Ghép cả nhóm lên cảnh"]
    D --> R1["Kết quả trực tiếp"]
    C --> R2["Kết quả cô lập"]
```

Trong phòng thử, hai hình source-over thông thường, opacity nhóm bằng 1, cho hai cách ghép tương đương về mô hình, ngoại trừ sai số làm tròn có thể có. Chuyển sang multiply hoặc screen, khác biệt xuất hiện vì blend nhìn thấy backdrop khác nhau. Đây là một thí nghiệm có kiểm soát về phạm vi tác động của vật liệu.

### 7.3. Opacity nhóm không phải opacity từng thành phần

Hai hình đục chồng nhau được vẽ vào nhóm, rồi cả nhóm fade với opacity `0.5`: alpha vùng chồng sau fade là `0.5`.

Nếu thay bằng vẽ từng hình alpha `0.5`, vùng chồng có alpha:

```text
0.5 + 0.5*(1-0.5) = 0.75
```

Do đó, “fade cửa sổ UI” bằng cách giảm riêng alpha của nền, icon và chữ có thể làm các vùng giao không đồng đều. Nếu yêu cầu là toàn bộ UI mờ như một tấm ảnh, hãy đánh giá cách fade theo nhóm. Đổi lại, nhóm trung gian có chi phí bộ nhớ, vẽ và giới hạn độ phân giải cần đo.

### 7.4. Không đổi thứ tự chỉ để giảm số lần đổi material

Sắp tất cả sprite cùng material sát nhau có thể phá quan hệ che phủ của các lớp trong suốt. Chỉ gộp khi renderer chứng minh được việc gộp không thay đổi kết quả, hoặc khi thứ tự trong phạm vi đó đã được thiết kế là không quan trọng.

Ngay cả khi phép cộng có tính giao hoán trong mô hình số thực đơn giản, toàn bộ pipeline còn có bước chặn, tone-map, mask, render target và phép làm tròn. Tối ưu cần dựa trên pipeline thật và kiểm tra hình ảnh, không chỉ một phương trình được tách khỏi cảnh.

## 8. Thiết kế bảng màu phục vụ việc chơi

Giả sử đang dựng nguyên mẫu vườn giải đố. Nhân vật, ô có thể tương tác, vùng nguy hiểm và hiệu ứng hoàn thành phải đọc được trước khi thêm trang trí.

Một bảng vai trò nhỏ có thể là:

| Vai trò | Quy ước đề xuất cho nguyên mẫu | Tín hiệu bổ sung |
|---|---|---|
| Nhân vật | Màu sáng, tương phản với nền quanh chân | Silhouette riêng, bóng tiếp đất |
| Ô tương tác | Viền xanh lam dịu | Biểu tượng bàn tay hoặc đường nét riêng |
| Nguy hiểm | Màu ấm, không trùng nền trang trí | Họa tiết chéo, chuyển động cảnh báo vừa phải |
| Vật không hoạt động | Giảm bão hòa | Biểu tượng khóa hoặc thay hình |
| Hoàn thành | Quầng sáng ngắn, có giới hạn cường độ | Dấu kiểm, âm thanh phù hợp |

Điểm quan trọng không phải các màu cụ thể, mà là **mỗi màu có công việc**. Không dùng cùng một quầng vàng cho đồ nhặt, đèn trang trí và nguy hiểm chỉ vì tất cả đều đẹp với blend cộng.

Một quy trình chọn màu thực dụng:

1. Dựng cảnh xám để kiểm tra hình dạng và thứ bậc sáng tối.
2. Gán màu theo vai trò, giới hạn số màu nhấn xuất hiện đồng thời.
3. Thử nhân vật trên vùng sáng nhất và tối nhất của màn chơi.
4. Thử hiệu ứng ở mật độ cao dự kiến, không chỉ từng hạt riêng lẻ.
5. Kiểm tra không chỉ bằng màu: biểu tượng, hình dạng, nhãn và chuyển động phải còn truyền được thông tin.
6. Giảm hiệu ứng hoặc thêm tùy chọn nếu cảnh gây khó theo dõi. Không dùng nhấp nháy mạnh làm tín hiệu duy nhất.

Tint là công cụ rẻ và tiện để tạo biến thể, nhưng không thay thế bước kiểm tra khả năng đọc. Một tint giữ đủ sáng trên cỏ có thể chìm trên đá cùng tông.

## 9. Ví dụ hoàn chỉnh: phòng thử vật liệu 2D

### 9.1. Cách chạy và giới hạn

**Kịch bản đầu-cuối:** nhóm làm game cần phân biệt lỗi màu với thay đổi backdrop khi đưa hiệu ứng vào một nhóm. Sản phẩm là một tệp HTML độc lập có hai canvas 480 × 280, bộ điều khiển và 23 nhóm kiểm thử số. Đầu vào mặc định là A hình tròn tại `(285,140)`, bán kính 86, màu `#e76a38`, alpha `0.55`; B hình chữ nhật tại `(90,75)`, kích thước 205 × 130, màu `#3175bf`, alpha `0.65`; thứ tự B rồi A, mode source-over.

Đầu ra cần kiểm tra gồm hai ảnh trực tiếp/cô lập, nhãn thứ tự và mode thật đang dùng, cùng dòng trạng thái `Kiểm thử mô hình số: PASS 23.` khi toàn bộ kiểm thử thành công. Dòng PASS không phải chứng nhận ảnh hiển thị đã đúng; các ca quan sát ở mục 9.3 vẫn là bước nghiệm thu riêng. Nếu không lấy được Canvas 2D context, mã dừng với lỗi rõ ràng thay vì tiếp tục như thể đã dựng hình.

Lưu toàn bộ đoạn dưới vào `blend-lab.html`, mở bằng trình duyệt hiện đại có Canvas 2D, rồi mở Console để xem kiểm thử số. Không cần mạng, engine hoặc ảnh tải ngoài. Đoạn mã có hai phần:

- `math`: các hàm thuần nhận RGBA straight trong cùng không gian số do người gọi chọn. Kiểm thử kiểm tra mô hình này, không lấy mẫu pixel của trình duyệt.
- `view`: vẽ hai cảnh bằng Canvas. Bảng trái vẽ trực tiếp lên nền ô; bảng phải vẽ hai hình trong một nhóm trong suốt rồi ghép lên nền. Hình B luôn màu xanh lam, alpha 0,65; hình A có màu và alpha do bạn chọn. Mode được áp dụng cho **hình vẽ thứ hai**, bất kể tên hình.

`globalAlpha` của Canvas ảnh hưởng đến thao tác vẽ và `globalCompositeOperation` chọn cách ghép; mode mặc định là `source-over`. Giá trị không hợp lệ có thể bị bỏ qua, nên mã kiểm tra lại mode vừa gán thay vì giả định đã thành công. Xem [quy định compositing của HTML Standard](https://html.spec.whatwg.org/multipage/canvas.html#compositing).

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử màu và hòa trộn 2D</title>
  <style>
    body { font: 16px/1.5 system-ui, sans-serif; margin: 24px; color: #182536; }
    h1 { font-size: 1.5rem; }
    .controls { display: flex; flex-wrap: wrap; gap: 16px; align-items: center; }
    .panels { display: flex; flex-wrap: wrap; gap: 20px; margin-top: 18px; }
    figure { margin: 0; max-width: 480px; }
    canvas { display: block; width: 100%; height: auto; border: 1px solid #526477; }
    figcaption { margin-top: 6px; }
    #status { min-height: 1.5em; }
    label { display: inline-flex; align-items: center; gap: 6px; }
  </style>
</head>
<body>
  <h1>Phòng thử vật liệu 2D</h1>
  <p>A là hình tròn, B là hình chữ nhật. Mode áp dụng cho hình vẽ sau.</p>
  <div class="controls">
    <label>Mode
      <select id="mode">
        <option value="source-over">source-over</option>
        <option value="lighter">lighter (cộng)</option>
        <option value="multiply">multiply</option>
        <option value="screen">screen</option>
      </select>
    </label>
    <label>Màu A <input id="color" type="color" value="#e76a38"></label>
    <label>Alpha A
      <input id="alpha" type="range" min="0" max="1" step="0.01" value="0.55">
      <output id="alphaText">0.55</output>
    </label>
    <label><input id="reverse" type="checkbox">Đảo thứ tự</label>
    <button id="reset" type="button">Đặt lại</button>
  </div>
  <div class="panels">
    <figure>
      <canvas id="direct" width="480" height="280">
        Hai hình được hòa trộn trực tiếp trên nền ô vuông.
      </canvas>
      <figcaption>Trực tiếp: nền ô là một phần backdrop khi vẽ từng hình.</figcaption>
    </figure>
    <figure>
      <canvas id="isolated" width="480" height="280">
        Hai hình được ghép trong một nhóm trong suốt trước khi đặt lên nền ô.
      </canvas>
      <figcaption>Cô lập: blend trong nhóm không nhìn thấy nền ô bên ngoài.</figcaption>
    </figure>
  </div>
  <p id="status" role="status"></p>
  <p id="testStatus"></p>

<script id="math">
"use strict";

function unit(x, label) {
  if (!Number.isFinite(x) || x < 0 || x > 1) {
    throw new RangeError(label + " phải hữu hạn trong [0,1]");
  }
  return x;
}

function rgba(p) {
  if (!Array.isArray(p) || p.length !== 4) {
    throw new TypeError("Cần mảng RGBA bốn phần tử");
  }
  return p.map((x, i) => unit(x, "kênh " + i));
}

function premultiply(straight) {
  const [r, g, b, a] = rgba(straight);
  return [r * a, g * a, b * a, a];
}

function unpremultiply(premultiplied) {
  const p = rgba(premultiplied);
  const a = p[3];
  if (p.slice(0, 3).some(x => x > a + 1e-12)) {
    throw new RangeError("RGB premultiplied LDR không được lớn hơn alpha");
  }
  return a === 0 ? [0, 0, 0, 0] : [p[0] / a, p[1] / a, p[2] / a, a];
}

// Đầu vào và đầu ra straight; không tự đổi color space.
function blendOver(source, backdrop, mode = "normal") {
  const s = rgba(source);
  const b = rgba(backdrop);
  const mix = {
    normal: (cb, cs) => cs,
    multiply: (cb, cs) => cb * cs,
    screen: (cb, cs) => 1 - (1 - cb) * (1 - cs)
  };
  if (!Object.hasOwn(mix, mode)) throw new RangeError("Mode không hỗ trợ");
  const as = s[3];
  const ab = b[3];
  const ao = as + ab * (1 - as);
  if (ao === 0) return [0, 0, 0, 0];
  const rgb = [0, 1, 2].map(i => {
    const po = as * (1 - ab) * s[i]
      + as * ab * mix[mode](b[i], s[i])
      + (1 - as) * ab * b[i];
    return po / ao;
  });
  return [...rgb, ao];
}

// Mô hình plus LDR có chặn; không phải bộ cộng HDR.
function plusLdr(source, backdrop) {
  const s = premultiply(source);
  const b = premultiply(backdrop);
  const out = [0, 1, 2, 3].map(i => Math.min(1, s[i] + b[i]));
  return unpremultiply(out);
}

function srgbToLinear(u) {
  unit(u, "sRGB");
  return u <= 0.04045 ? u / 12.92 : ((u + 0.055) / 1.055) ** 2.4;
}

function linearToSrgb(l) {
  unit(l, "linear RGB");
  return l <= 0.0031308 ? 12.92 * l : 1.055 * l ** (1 / 2.4) - 0.055;
}

function close(actual, expected, name) {
  const a = Array.isArray(actual) ? actual : [actual];
  const e = Array.isArray(expected) ? expected : [expected];
  if (a.length !== e.length || a.some((v, i) =>
    !Number.isFinite(v) || Math.abs(v - e[i]) > 1e-7)) {
    throw new Error(name + ": " + JSON.stringify(actual));
  }
}

function mustThrow(action, name) {
  let rejected = false;
  try { action(); } catch { rejected = true; }
  if (!rejected) throw new Error(name + ": chưa từ chối dữ liệu sai");
}

function runMathTests() {
  const b = [0.2, 0.4, 0.6, 0.4];
  const opaque = [0.5, 0.6, 0.7, 1];
  const red = [1, 0, 0, 0.5];
  const blue = [0, 0, 1, 0.5];
  const tests = [
    ["premultiply", () => close(premultiply([1, 0.4, 0, 0.25]),
      [0.25, 0.1, 0, 0.25], "premultiply")],
    ["round trip alpha", () => close(unpremultiply(premultiply(b)), b, "round trip")],
    ["alpha bằng 0", () => close(unpremultiply([0, 0, 0, 0]), [0, 0, 0, 0], "zero")],
    ["nguồn vô hình", () => close(blendOver([1, 0, 1, 0], b), b, "source zero")],
    ["nền vô hình", () => {
      for (const m of ["normal", "multiply", "screen"]) {
        close(blendOver(red, [0, 1, 0, 0], m), red, "backdrop zero " + m);
      }
    }],
    ["nguồn đục", () => close(blendOver([1, 0, 0, 1], b), [1, 0, 0, 1], "opaque")],
    ["đỏ phủ lam", () => close(blendOver(red, blue), [2 / 3, 0, 1 / 3, 0.75], "red")],
    ["lam phủ đỏ", () => close(blendOver(blue, red), [1 / 3, 0, 2 / 3, 0.75], "blue")],
    ["multiply trắng", () => close(blendOver([1, 1, 1, 1], opaque, "multiply"),
      opaque, "multiply white")],
    ["multiply đen", () => close(blendOver([0, 0, 0, 1], opaque, "multiply"),
      [0, 0, 0, 1], "multiply black")],
    ["screen đen", () => close(blendOver([0, 0, 0, 1], opaque, "screen"),
      opaque, "screen black")],
    ["screen trắng", () => close(blendOver([1, 1, 1, 1], opaque, "screen"),
      [1, 1, 1, 1], "screen white")],
    ["multiply alpha 0.5", () => close(blendOver([0.8, 0.2, 0.4, 0.5], opaque,
      "multiply"), [0.45, 0.36, 0.49, 1], "multiply half")],
    ["screen alpha 0.5", () => close(blendOver([0.8, 0.2, 0.4, 0.5], opaque,
      "screen"), [0.70, 0.64, 0.76, 1], "screen half")],
    ["cộng premultiplied", () => close(plusLdr([1, 0.2, 0, 0.6], [0.5, 0, 1, 0.7]),
      [0.95, 0.12, 0.7, 1], "plus")],
    ["cộng có chặn", () => close(plusLdr([1, 1, 1, 0.8], [1, 1, 1, 0.7]),
      [1, 1, 1, 1], "plus clamp")],
    ["giải mã sRGB", () => close(srgbToLinear(0.5), 0.21404114048223255, "decode")],
    ["mã hóa sRGB", () => close(linearToSrgb(0.5), 0.7353569830524495, "encode")],
    ["round trip màu", () => {
      const values = [0, 0.02, 0.3, 0.8, 1];
      close(values.map(v => linearToSrgb(srgbToLinear(v))), values, "color round trip");
    }],
    ["từ chối NaN", () => mustThrow(() => rgba([NaN, 0, 0, 1]), "NaN")],
    ["từ chối alpha sai", () => mustThrow(() => rgba([0, 0, 0, -0.1]), "alpha")],
    ["từ chối mode sai", () => mustThrow(() => blendOver(red, blue, "unknown"), "mode")],
    ["kết hợp source-over", () => {
      const c = [0.2, 0.7, 0.1, 0.3];
      close(blendOver(blendOver(red, blue), c),
        blendOver(red, blendOver(blue, c)), "associative over");
    }]
  ];
  for (const [name, test] of tests) {
    test();
    console.log("PASS:", name);
  }
  return tests.length;
}
</script>

<script id="view">
"use strict";
const element = id => document.getElementById(id);
const controls = ["mode", "color", "alpha", "reverse"].map(element);
const direct = element("direct").getContext("2d");
const isolated = element("isolated").getContext("2d");
const groupCanvas = document.createElement("canvas");
groupCanvas.width = 480;
groupCanvas.height = 280;
const group = groupCanvas.getContext("2d");

if (!direct || !isolated || !group) {
  throw new Error("Không lấy được Canvas 2D context");
}

function clear(ctx) {
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = "source-over";
  ctx.clearRect(0, 0, 480, 280);
}

function checker(ctx) {
  clear(ctx);
  for (let y = 0; y < 280; y += 20) {
    for (let x = 0; x < 480; x += 20) {
      ctx.fillStyle = ((x / 20 + y / 20) % 2 === 0) ? "#e7edf2" : "#a4b2bf";
      ctx.fillRect(x, y, 20, 20);
    }
  }
}

function shape(ctx, name, colorA, alphaA, mode) {
  ctx.save();
  try {
    ctx.globalCompositeOperation = mode;
    if (ctx.globalCompositeOperation !== mode) {
      throw new Error("Trình duyệt chưa nhận mode: " + mode);
    }
    ctx.globalAlpha = name === "A" ? alphaA : 0.65;
    ctx.fillStyle = name === "A" ? colorA : "#3175bf";
    if (name === "A") {
      ctx.beginPath();
      ctx.arc(285, 140, 86, 0, Math.PI * 2);
      ctx.fill();
    } else {
      ctx.fillRect(90, 75, 205, 130);
    }
  } finally {
    ctx.restore();
  }
}

function drawPair(ctx, state) {
  const order = state.reverse ? ["A", "B"] : ["B", "A"];
  shape(ctx, order[0], state.color, state.alpha, "source-over");
  shape(ctx, order[1], state.color, state.alpha, state.mode);
  return order;
}

function render() {
  const state = {
    mode: element("mode").value,
    color: element("color").value,
    alpha: unit(Number(element("alpha").value), "Alpha A"),
    reverse: element("reverse").checked
  };
  element("alphaText").value = state.alpha.toFixed(2);
  try {
    checker(direct);
    checker(isolated);
    clear(group);
    const order = drawPair(direct, state);
    drawPair(group, state);
    isolated.save();
    try {
      isolated.globalAlpha = 1;
      isolated.globalCompositeOperation = "source-over";
      isolated.drawImage(groupCanvas, 0, 0);
    } finally {
      isolated.restore();
    }
    element("status").textContent = "Thứ tự: " + order.join(" rồi ")
      + ". Mode của hình thứ hai: " + state.mode + ".";
  } catch (error) {
    element("status").textContent = error.message;
  }
}

for (const control of controls) control.addEventListener("input", render);
element("reset").addEventListener("click", () => {
  element("mode").value = "source-over";
  element("color").value = "#e76a38";
  element("alpha").value = "0.55";
  element("reverse").checked = false;
  render();
});

try {
  element("testStatus").textContent = "Kiểm thử mô hình số: PASS " + runMathTests() + ".";
} catch (error) {
  element("testStatus").textContent = "Kiểm thử mô hình số: FAIL. " + error.message;
  console.error(error);
}
render();
</script>
</body>
</html>
```

### 9.2. Những quyết định quan trọng trong mã

**Một mô hình alpha duy nhất ở ranh giới hàm.** `blendOver` nhận và trả straight RGBA, còn các biểu thức nội bộ tính đóng góp premultiplied. `plusLdr` chuyển sang premultiplied trước khi cộng. Người gọi không phải đoán kết quả thuộc kiểu nào.

**Không sửa gamma âm thầm.** Hàm hòa trộn không gọi `srgbToLinear` hay `linearToSrgb`. Nếu dùng dữ liệu sRGB cho bài toán tuyến tính, người gọi phải giải mã RGB trước và mã hóa RGB sau. Alpha đi xuyên qua mà không chuyển đổi màu.

**Kiểm tra nguồn và nền trong suốt.** Một bộ kiểm thử chỉ có nền đục không phát hiện được việc quên chia `ao` hoặc dùng alpha sai. Trường hợp nền alpha 0 còn kiểm tra rằng RGB ẩn của nền không làm nhiễm kết quả.

**Khôi phục trạng thái vẽ.** `save/restore` bảo vệ code gọi khỏi `globalAlpha` và mode bị rò. `clear` đưa các trạng thái mà demo sử dụng về giá trị xác định trước mỗi lần dựng lại. Demo không dùng clip; nếu thêm clipping, cần quản lý nó theo cặp `save/restore`, không mặc định rằng `clearRect` hủy clip.

**Không tích lũy ngoài ý muốn.** Mỗi lần sửa control, nền và nhóm được xóa rồi dựng lại. Vì thế kéo thanh alpha tới lui không tự làm hình ngày càng đậm. Đây là khác biệt giữa tái dựng frame và một hiệu ứng cố ý lưu dấu vết.

**Giới hạn rõ ràng.** `unpremultiply` ở đây chỉ nhận premultiplied LDR hợp lệ với RGB không lớn hơn alpha. Quy tắc đó không bao quát các biểu diễn phát xạ/HDR có RGB lớn hơn alpha. Không dùng hàm này như thư viện màu tổng quát.

### 9.3. Kịch bản quan sát và kết quả mong đợi

1. **Đặt lại, source-over.** Hai bảng trông tương đương theo mô hình ghép thông thường. Nếu lấy mẫu tự động, phải cho phép sai số lượng tử hóa thay vì yêu cầu byte giống tuyệt đối qua mọi đường dựng.
2. **Giữ thứ tự B rồi A, đổi multiply.** Hình A tương tác cả với nền ô ở bảng trái. Ở bảng phải, phần A ngoài B được đặt lên vùng trong suốt của nhóm trước khi cả nhóm ghép lên nền ô. Hai bảng không còn bắt buộc giống nhau.
3. **Đổi screen, thử A màu đen rồi trắng.** Xem cả phần chồng lẫn phần chỉ có A. Đừng chỉ suy luận từ vùng giao rồi áp dụng cho mọi pixel của hình.
4. **Lighter và alpha A tăng dần.** Vùng giao sáng lên, có thể chạm trần hiển thị. Đây không phải thí nghiệm đo năng lượng ánh sáng vật lý.
5. **Đảo thứ tự.** Nhãn mode theo hình vẽ thứ hai cập nhật. Source-over thường đổi sắc vùng giao; với một số mode, màu RGB vùng giao có thể đối xứng, nhưng backdrop của toàn cảnh và alpha vẫn phải được xét đúng.
6. **Alpha A bằng 0.** Với source-over, multiply, screen và lighter trong demo, A không được để lại đóng góp nhìn thấy. B vẫn xuất hiện; nếu A vẽ trước, B vẫn là hình nhận mode được chọn.
7. **Kéo alpha nhiều lần rồi đặt lại.** Cảnh phải trở lại trạng thái đầu, không giữ dư màu từ các lần vẽ trước.

Bộ số có 23 nhóm kiểm thử. PASS chỉ chứng minh các tính chất đã nêu trong mô hình của mã; nó không chứng minh việc quản lý màu, precision GPU, texture import và giao diện tương tác đều đúng trên mọi thiết bị. Khi chuyển sang engine, cần lặp lại các phép quan sát bằng chính tài nguyên và pipeline đích.

## 10. Đưa hợp đồng sang engine mà không bê nguyên giả định

Trong Godot, `CanvasItemMaterial` có các chế độ mix, add, multiply và premultiplied alpha; tài liệu phân biệt rõ mix dùng màu độc lập với alpha, còn chế độ premultiplied giả định màu đã nhân alpha. Các vật liệu tùy biến sâu hơn dùng `ShaderMaterial`. Xem [tài liệu chính thức CanvasItemMaterial](https://docs.godotengine.org/en/stable/classes/class_canvasitemmaterial.html).

Điều cần mang từ bài sang engine không phải chỉ số enum hay tên menu, mà là một bảng đối chiếu:

| Câu hỏi | Bằng chứng cần tìm |
|---|---|
| Dữ liệu RGB từ texture đang ở dạng nào? | Thiết lập import, loại sampler, tài liệu pipeline |
| Shader xuất straight hay premultiplied? | Mã shader hoặc hợp đồng của shader dựng sẵn |
| RGB và alpha đích ghép thế nào? | Định nghĩa blend mode và render target |
| Ánh sáng có tác động không? | Chế độ lit/unlit và hệ ánh sáng đang bật |
| Tint/opacity là riêng hay dùng chung? | Phạm vi tham số renderer/material |
| Ai quyết định thứ tự? | Sorting layer, order, depth hoặc Y-sort của cảnh |
| Có pass trung gian không? | Camera, viewport, mask, post-process và UI group |

Ví dụ, một sprite trông nhạt có thể do tint nhân RGB, ánh sáng trong cảnh yếu, texture bị diễn giải màu sai hoặc alpha bị nhân thừa. Tăng cường độ shader ngay lập tức có thể khiến nó đúng ở một cảnh nhưng hỏng ở cảnh khác. Hãy cô lập nguyên nhân bằng một cảnh kiểm tra tối giản trước.

## 11. Hiệu năng: giảm công việc mà không phá hình ảnh

### 11.1. Overdraw thường quan trọng với lớp trong suốt

Một hạt nhỏ trong texture nhưng được vẽ bằng quad phủ nửa màn hình vẫn có vùng raster lớn. Nhiều lớp khói chồng nhau có thể tốn công việc đọc/ghi và hòa trộn dù sprite count không cao.

Các biện pháp nên thử và đo:

- Cắt bỏ khoảng trống quá lớn trong quad hoặc dùng mesh phù hợp khi renderer hỗ trợ.
- Giới hạn số lớp hiệu ứng chồng dày ở cùng vùng màn hình.
- Dùng texture/atlas và cấu hình tương thích để giảm đổi trạng thái ở nơi không phá thứ tự.
- Chỉ tạo nhóm trung gian khi lợi ích thị giác/chức năng xứng đáng.
- Đánh giá render target độ phân giải thấp hơn cho hiệu ứng mềm, đồng thời kiểm tra viền và khả năng đọc.
- Cắt hiệu ứng ngoài camera hoặc kết thúc sớm hiệu ứng không còn đóng góp đáng kể.

Không được kết luận “premultiplied luôn nhanh hơn straight” từ vài phép nhân trong công thức. Trên hệ thống thật, băng thông, shader, driver, batching, định dạng texture và nhiều yếu tố khác có thể chi phối.

### 11.2. Kế hoạch đo có thể lặp lại

Tạo ba cấu hình cùng một camera và cùng đầu vào cố định:

```text
A: cảnh nền + vật thể, không hiệu ứng
B: như A + mật độ hiệu ứng thông thường
C: như A + mật độ hiệu ứng lớn nhất dự kiến trong gameplay
```

Với mỗi cấu hình, ghi thiết bị, độ phân giải, render scale, pipeline, số frame lấy mẫu và chỉ số CPU/GPU đang dùng. So sánh thời gian frame, vùng overdraw hoặc số pass nếu công cụ cung cấp. Thử từng thay đổi một; ví dụ giảm kích thước quad trước khi đồng thời đổi shader và atlas.

Giữ ảnh/đoạn ghi cùng thời điểm gameplay để đối chiếu chất lượng. Một tối ưu giảm chi phí nhưng làm mất cảnh báo nguy hiểm không đạt mục tiêu của module: trò chơi phải vừa chạy được vừa đọc được.

## Lỗi thường gặp và cách sửa

Bảng dưới ghép mỗi biểu hiện với nguyên nhân/hệ quả và một phép thử trước khi sửa; không coi mọi viền tối hay màu nhạt là cùng một lỗi alpha.

| Triệu chứng | Giả thuyết đầu tiên | Thí nghiệm phân biệt | Hướng xử lý sau khi xác nhận |
|---|---|---|---|
| Viền tối chỉ ở vùng alpha mềm | Premultiplied bị nhân alpha lần nữa | Dùng nguồn màu phẳng, đổi đúng một quy ước alpha | Đồng bộ asset, shader và blend; không tăng sáng bù |
| Viền sáng hoặc RGB ở alpha rất thấp quá mạnh | Straight bị coi là premultiplied | Kiểm tra đầu ra shader và blend RGB | Với RGB straight, dùng hệ số nguồn `as`; hoặc premultiply đúng một lần rồi dùng hệ số nguồn `1` |
| Viền có màu sprite bên cạnh | Atlas bleed | Thử texture riêng với cùng shader | Sửa padding/extrusion, mipmap và UV |
| Một đối tượng đổi màu làm nhiều đối tượng đổi theo | Material/tham số dùng chung | Tắt hiệu ứng, quan sát phạm vi thay đổi | Dùng tham số theo đối tượng hoặc biến thể có chủ ý |
| Khói làm cảnh trắng bệch | Cộng sáng hoặc quá nhiều lớp | So sánh source-over, giảm mật độ có kiểm soát | Nếu khói phải che nền, chuyển sang source-over; giới hạn opacity và số lớp theo ca mật độ cao |
| Fade UI làm vùng giao đậm hơn | Fade từng phần thay vì cả nhóm | So sánh alpha 0,75 và 0,5 ở vùng giao | Fade nhóm nếu đúng yêu cầu |
| Màu đổi khi bật render target phụ | Backdrop hoặc color/alpha contract đổi | Vẽ cùng hai hình trên đích trong suốt | Giữ lại backdrop cần tương tác hoặc blend ở pass cuối; đồng bộ color space và biểu diễn alpha của đích phụ |
| Sprite A đôi lúc che B, đôi lúc ngược lại | Khóa sort không ổn định | Khóa camera, cho A/B cùng giá trị sort | Thêm tiêu chí tie-break ổn định |
| Càng đổi control càng đậm | Không xóa đích hoặc state rò | Vẽ lại hai lần cùng đầu vào | Trước mỗi frame đặt transform, alpha, mode xác định rồi xóa target; dùng `save/restore` quanh thao tác tạm |
| Alpha gán ngoài miền nhưng hình không đổi như mong muốn | API bỏ qua giá trị | Đọc lại state, log đầu vào trước khi gán | Validate/clamp tại ranh giới dữ liệu phù hợp |

Thứ tự điều tra nên là: tạo ca nhỏ tái hiện được → xác định biểu diễn dữ liệu → kiểm tra trạng thái vẽ → kiểm tra thứ tự/nhóm → kiểm tra lọc/import → mới điều chỉnh mỹ thuật. Làm như vậy tránh việc sửa màu nguồn để bù một lỗi pipeline.

## Bài thực hành

### Bài 1 — Tự tính một lớp bán trong suốt

Trong cùng một không gian RGB đã chọn, nguồn `Cs=(0.8,0.2,0.1)`, `as=0.4` phủ nền `Cb=(0.1,0.6,0.9)`, `ab=0.5` bằng source-over.

1. Tính `ao`, `po` và `Co`.
2. Tính màu khi đặt lớp kết quả lên nền đen đục.
3. Nêu lỗi nếu trả `po` như thể nó là straight RGB và tiếp tục source-over.

<details>
<summary>Đáp án Bài 1 — Tự tính một lớp bán trong suốt</summary>

**1. Tính ba đại lượng đầu ra:** đóng góp premultiplied của nguồn cộng với phần nền còn lộ cho:

```text
ps = (0.32, 0.08, 0.04)
pb = (0.05, 0.30, 0.45)
ao = 0.4 + 0.5*0.6 = 0.7
po = ps + pb*0.6 = (0.35, 0.26, 0.31)
Co = po/0.7 ≈ (0.5, 0.37142857, 0.44285714)
```

**2. Đặt lên nền đen:** RGB cuối là `po=(0.35,0.26,0.31)` và alpha bằng 1, vì nền đen không thêm đóng góp RGB.

**3. Nhầm biểu diễn:** nếu nhầm `po` là straight rồi ghép tiếp với alpha `0.7`, đóng góp bị nhân thêm `0.7`, làm lớp tối hơn. Đây là lỗi biểu diễn, không phải độ sáng của ảnh nguồn.

</details>

### Bài 2 — Chẩn đoán fade và viền

Một sprite có mẫu straight `(0.9,0.6,0.3,0.2)`. Bước import đã premultiply. Shader muốn fade thêm `k=0.5` nhưng chỉ giảm alpha; blend RGB lại dùng hệ số alpha nguồn như với straight.

1. Viết RGBA ngay sau import.
2. Viết đóng góp RGB đúng của sprite sau fade trước khi cộng nền.
3. Viết đóng góp RGB thực tế của chuỗi lỗi đã mô tả.
4. Vì sao không thể chỉ nói “hai lỗi chắc chắn tự triệt tiêu”?

<details>
<summary>Đáp án Bài 2 — Chẩn đoán fade và viền</summary>

1. Sau import: `(0.18,0.12,0.06,0.2)` vì từng kênh RGB được nhân alpha `0.2`, còn alpha giữ nguyên.
2. Fade premultiplied đúng cho `(0.09,0.06,0.03,0.1)`; khi dùng blend premultiplied source-over, đóng góp RGB nguồn là `(0.09,0.06,0.03)`.
3. Chuỗi lỗi giữ RGB `(0.18,0.12,0.06)` nhưng giảm alpha còn `0.1`, rồi blend nhân alpha nguồn thêm một lần, nên đóng góp RGB thực tế là `(0.018,0.012,0.006)`. Nó bằng 0,2 lần giá trị đúng trong ví dụ, không bằng nhau.
4. Mỗi lỗi tác động khác nhau lên RGB và alpha, còn hệ số phụ thuộc alpha texel và opacity. Một pixel giữa đục có thể tình cờ trông đúng trong một cấu hình nhưng biên mềm vẫn sai. Cần sửa hợp đồng thay vì dựa vào sự bù trừ tình cờ.

</details>

### Bài 3 — So sánh hai cách fade một bảng UI

Xét đúng một pixel thuộc vùng icon đè lên nền bảng. Nền bảng trắng straight RGBA `(1,1,1,1)`, icon đen `(0,0,0,1)`, thứ tự nền bảng rồi icon, target ban đầu trong suốt. Mọi phép tính dùng cùng không gian RGB tuyến tính, source-over và số thực; hệ số fade `k=0.4`.

1. Cách A: ghép nền bảng và icon ở alpha gốc vào nhóm, rồi nhân opacity cả nhóm với `k`. Xuất RGBA straight và premultiplied của pixel kết quả trước khi đặt lên cảnh.
2. Cách B: không dùng nhóm; nhân alpha từng thành phần với `k` trước khi ghép. Xuất hai biểu diễn RGBA ở cùng pixel.
3. Đặt riêng kết quả A và B lên nền cảnh xám đục `(0.5,0.5,0.5,1)`. Tính RGB cuối của mỗi cách, rồi chọn cách phù hợp yêu cầu “fade bảng như một tấm ảnh duy nhất”.

<details>
<summary>Đáp án Bài 3 — So sánh hai cách fade một bảng UI</summary>

1. Icon đen đục che nền bảng trong nhóm, nên trước fade pixel là `(0,0,0,1)`. Sau fade, straight và premultiplied đều là `(0,0,0,0.4)` vì RGB đen bằng 0; đóng góp và alpha cùng được giảm một lần.
2. Nền trắng alpha `0.4` cho premultiplied RGB `(0.4,0.4,0.4)`. Icon đen alpha `0.4` giữ lại `0.6` phần đóng góp đó: RGB premultiplied thành `(0.24,0.24,0.24)` và alpha `0.4 + 0.4×0.6 = 0.64`. Vì vậy RGBA premultiplied là `(0.24,0.24,0.24,0.64)`, straight là `(0.375,0.375,0.375,0.64)`.
3. A trên cảnh xám cho RGB `(0.3,0.3,0.3)` vì `0 + 0.5×0.6 = 0.3`. B cho RGB `(0.42,0.42,0.42)` vì `0.24 + 0.5×0.36 = 0.42`; alpha cuối đều bằng 1. Chọn A: màu nội bộ đã được quyết định trước fade, nên nền bảng không hiện xuyên qua icon do giảm riêng alpha từng lớp. Không suy rằng hai cách luôn giống nhau chỉ vì cùng dùng hệ số `0.4`.

</details>

### Bài 4 — Thiết kế bộ vật liệu cho một cảnh nhỏ

Cảnh vườn giải đố có nhân vật, 30 bụi cỏ, 8 vùng tương tác, khói môi trường, quầng hoàn thành và một bảng UI có chữ đè lên nền. Đề xuất:

1. Những nhóm nào nên dùng source-over, multiply hoặc cộng sáng trong bản thử đầu tiên?
2. Tham số nào dùng chung, tham số nào theo đối tượng?
3. Một ca kiểm tra thứ tự, một ca kiểm tra alpha và một ca kiểm tra khả năng đọc.
4. Cách fade cả bảng UI mà không làm vùng chữ/nền chồng nhau đậm hơn phần khác.

<details>
<summary>Đáp án Bài 4 — Một phương án thiết kế bộ vật liệu</summary>

1. Nhân vật, cỏ, vùng tương tác và khói bắt đầu bằng source-over; bóng phẳng có thể thử multiply; quầng hoàn thành thử cộng sáng với cường độ và thời lượng giới hạn. Không bắt buộc ép ba mode vào cảnh nếu source-over đã đáp ứng mục tiêu.
2. Chia sẻ shader, atlas và quy ước alpha theo nhóm tương thích. Tint, opacity và trạng thái tương tác là dữ liệu từng đối tượng nếu renderer hỗ trợ; tách như vậy tránh một tint làm cả nhóm đổi màu.
3. Thứ tự: cho nhân vật đi trước/sau bụi cỏ và qua hai vật có cùng tọa độ chân. Alpha: thử biên mềm trên nền đen, trắng và màu bão hòa; alpha 0 phải biến mất đúng hợp đồng. Khả năng đọc: bật quầng và khói ở mật độ tối đa trong khi vùng tương tác nằm trên nền sáng.
4. Vẽ bảng UI vào một nhóm rồi áp dụng opacity cho nhóm nếu yêu cầu là mờ đồng nhất như một tấm ảnh. Đo chi phí và kiểm tra độ nét của render target; không mặc định mọi UI đều cần nhóm riêng.

</details>

## Câu hỏi tự kiểm tra

Bạn đã hiểu bài nếu có thể trả lời mà không mở danh sách tên mode:

1. Vì sao tint đỏ không biến pixel xanh lam thuần thành đỏ?
2. Vì sao công thức source-over trên nền đục chưa đủ kiểm tra render target trong suốt?
3. Biên alpha `0.1` bị nhân alpha hai lần sẽ đóng góp theo hệ số nào?
4. Cần biết gì trước khi đổi từ “mix” sang “premultiplied alpha” trong engine?
5. Tại sao một hiệu ứng multiply giống nhau có thể đổi kết quả khi đưa vào nhóm?
6. Vì sao giảm draw call bằng cách đổi thứ tự có thể là một tối ưu sai?

<details>
<summary>Đáp án Câu hỏi tự kiểm tra — Câu 1 đến Câu 6</summary>

1. Tint nhân từng kênh chứ không tạo kênh mới: `(0,0,1) × (1,0,0) = (0,0,0)`. Muốn đổi silhouette sang đỏ phải dùng phép thay RGB hoặc một shader có chủ đích khác.
2. Nền đục có `ao=1`, nên RGB straight và premultiplied đầu ra trùng nhau, che giấu lỗi thiếu phép chia hoặc phương trình alpha sai. Đích trong suốt cần tính `ao`, giữ đúng biểu diễn RGB và xử lý riêng `ao=0`.
3. Hệ số đóng góp trở thành `0.1×0.1=0.01` thay vì `0.1`, nên biên mềm thường bị tối. Phần đục có alpha 1 không làm lộ sai biệt này.
4. Phải xác định RGB tại đầu ra shader đã nhân alpha hay chưa, import đã biến đổi dữ liệu gì, opacity được áp dụng ở đâu và blend RGB/alpha thực tế là gì. Đổi tên mode mà không khớp hợp đồng có thể tạo viền sáng hoặc tối.
5. Hàm multiply nhận màu backdrop tại thời điểm vẽ. Nhóm cô lập bắt đầu trên target trong suốt, không nhìn thấy nền cảnh bên ngoài; ghép nhóm về sau không khôi phục phép tương tác đã bị thay đổi đó.
6. Source-over nói chung không giao hoán: A phủ B khác B phủ A. Gom material bằng cách tráo thứ tự có thể tiết kiệm đổi trạng thái nhưng làm sai che phủ và màu, nên phải bảo toàn quan hệ thị giác trước khi tối ưu.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ ý nghĩa từng kênh texture: ảnh màu, dữ liệu số hay alpha; không giải mã sRGB cho mask ngoài ý muốn.
- [ ] Xác nhận không gian RGB của dữ liệu đầu vào, phép blend và đích xuất; không dùng ảnh Canvas làm chuẩn cho bộ tính tuyến tính khi chưa đối chiếu pipeline.
- [ ] Đối chiếu straight/premultiplied ở import, đầu ra shader và blend state; không nhân alpha nguồn thêm một lần.
- [ ] Khi fade dữ liệu premultiplied, kiểm tra cả RGB đã nhân alpha và alpha đều giảm theo cùng hệ số opacity.
- [ ] Chạy ca nguồn alpha 0, nền alpha 0 và cả hai alpha 0; kết quả không chứa NaN hoặc đóng góp màu ẩn ngoài hợp đồng.
- [ ] Kiểm tra riêng phương trình alpha trên render target bán trong suốt, không chỉ kiểm tra RGB trên nền đục.
- [ ] Thử mép sprite trên nền đen, trắng và màu bão hòa ở kích thước thật; loại trừ atlas bleed và lỗi lọc trước khi sửa màu gốc.
- [ ] Kiểm chứng thứ tự vẽ và khóa tie-break ổn định; thao tác batching không làm đổi quan hệ che phủ đã yêu cầu.
- [ ] So sánh trực tiếp/cô lập và fade nhóm/fade từng phần bằng ca đầu vào cố định; chọn theo yêu cầu ảnh đầu ra.
- [ ] Khôi phục `globalAlpha`, mode và trạng thái vẽ sau mỗi thao tác; dựng lại cùng đầu vào không tích lũy màu ngoài ý muốn.
- [ ] Thử cảnh hiệu ứng dày nhất trên nền sáng/tối, giữ tín hiệu gameplay bằng hình dạng hoặc biểu tượng ngoài màu và ghi số đo hiệu năng trên thiết bị đích.

## 12. Tổng kết

Một quyết định vật liệu tốt nối được ba việc: dữ liệu được diễn giải đúng, phép toán phù hợp với vai trò hình ảnh, và kết quả vẫn dễ đọc trong gameplay thật. Bắt đầu bằng hợp đồng RGB/alpha rõ ràng, kiểm tra nền trong suốt và thứ tự vẽ, rồi mới tinh chỉnh màu hoặc tối ưu.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây dùng để đối chiếu định nghĩa và hợp đồng API, không thay thế việc kiểm tra trên pipeline đích:

- [W3C Compositing and Blending Level 1](https://www.w3.org/TR/compositing-1/): ký hiệu, source-over, hàm blend và nhóm compositing.
- [HTML Standard: compositing trong Canvas](https://html.spec.whatwg.org/multipage/canvas.html#compositing): hành vi của `globalAlpha` và `globalCompositeOperation`.
- [HTML Standard: premultiplied alpha và Canvas 2D](https://html.spec.whatwg.org/multipage/canvas.html#premultiplied-alpha-and-the-2d-rendering-context): giới hạn biểu diễn và chuyển đổi alpha của Canvas.
- [CSS Color Module Level 4: mã chuyển đổi màu](https://www.w3.org/TR/css-color-4/#color-conversion-code): chuyển đổi sRGB và RGB tuyến tính.
- [Godot: CanvasItemMaterial](https://docs.godotengine.org/en/stable/classes/class_canvasitemmaterial.html): một ví dụ engine cụ thể về vật liệu và quy ước blend.
