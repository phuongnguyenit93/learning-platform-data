# Áp dụng số lượng mua tối thiểu và tối đa theo từng chính sách

> **Trọng tâm:** Xác định số lượng được mua bằng cách gom đúng SKU, sản phẩm và hạn mức khách, rồi kiểm tra đồng thời chính sách với tồn khả dụng tại lúc chấp nhận đơn. **Nguyên tắc cốt lõi:** Một lần đặt hàng chỉ tạo một cam kết giữ tồn và quyền mua; sửa lượng trước thanh toán phải xét lại giá, còn trả hàng sau mua phải theo quyền hoàn trên từng dòng đã chốt, không tự áp lại mức mua tối thiểu.

Một khách đặt hai dòng cùng mã hàng, mỗi dòng ba sản phẩm. Nếu chính sách ghi “tối đa bốn sản phẩm mỗi đơn”, hệ thống phải thấy tổng là sáu, không được cho qua chỉ vì từng dòng chưa vượt bốn. Ngược lại, quy định “mỗi lần mua ít nhất hai sản phẩm” không có nghĩa khách trả lại một sản phẩm bị lỗi thì mất quyền hoàn tiền vì đơn còn một sản phẩm.

Trong thương mại điện tử, điều kiện số lượng là quy tắc quyết định **được mua bao nhiêu, được chấp nhận vào thời điểm nào và tính trên tập hàng nào**. Muốn phân tích đúng phải nối giỏ hàng, dòng đơn, phần giữ chỗ, quyền dùng ưu đãi và cách xử lý hủy/trả. Bài học này tập trung vào các quyết định nghiệp vụ đó; không yêu cầu thiết kế cơ sở dữ liệu hay học lại quy trình BA cơ bản.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Chuyển câu “mua ít nhất/tối đa bao nhiêu” thành chính sách có đối tượng, đơn vị, phạm vi cộng dồn và thời điểm kiểm tra rõ ràng.
- Phân biệt giới hạn mỗi đơn với giới hạn của khách trong chiến dịch, đồng thời tránh lách giới hạn bằng cách tách dòng hoặc tách biến thể.
- Xác định số lượng hợp lệ khi có đồng thời mức tối thiểu, mức tối đa, bội số mua và lượng tồn khả dụng.
- Mô tả kết quả khi nhiều khách cùng mua lượng hàng cuối hoặc khách gửi lại yêu cầu đặt hàng.
- Phân tích ảnh hưởng của điều chỉnh số lượng đến giá phải trả, ưu đãi, phần giữ chỗ và số tiền hoàn ở từng dòng đơn.
- Viết tiêu chí nghiệm thu đủ rõ để các bên phân biệt lỗi chính sách với lỗi hết hàng.

## 1. Một con số cần đi cùng một phạm vi

### 1.1. Các loại điều kiện thường gặp

| Loại chính sách | Ví dụ giả định | Đối tượng thực sự được kiểm tra |
|---|---|---|
| Tối thiểu theo SKU | Mỗi màu của hộp thực phẩm phải mua ít nhất hai chiếc | Tổng số chiếc của đúng SKU đó trong đơn |
| Tối thiểu theo sản phẩm | Chọn ít nhất ba chiếc, được trộn màu | Tổng các SKU thuộc cùng sản phẩm |
| Tối thiểu theo nhóm chọn | Chọn ít nhất hai món trong nhóm phụ kiện A | Tổng hoặc số loại trong nhóm, tùy cách viết chính sách |
| Tối đa theo đơn | Mỗi đơn tối đa tám chiếc của sản phẩm | Tổng sản phẩm trong một đơn, không phải từng dòng |
| Tối đa theo khách và chiến dịch | Một tài khoản được mua tối đa mười chiếc trong đợt mở bán | Số đã tính hạn mức và số đang giữ quyền mua của khách |
| Tối đa hưởng ưu đãi | Chỉ hai chiếc đầu được giảm giá | Phần số lượng được giảm; chưa chắc giới hạn tổng được mua |
| Bội số mua | Mỗi lần chọn một số lượng chẵn | Số chiếc quy đổi về đơn vị chuẩn |
| Giới hạn theo gói | Mỗi đơn từ một đến ba hộp, mỗi hộp sáu chiếc | Số hộp để chọn; số chiếc để giữ tồn nếu tồn quản lý theo chiếc |

“Tối đa hai sản phẩm giảm giá” khác với “chỉ được mua tối đa hai sản phẩm”. Với cách thứ nhất, khách có thể mua năm, trong đó hai sản phẩm được giảm và ba sản phẩm dùng giá thường nếu chính sách cho phép. Với cách thứ hai, số lượng năm phải bị từ chối, dù khách sẵn sàng trả giá thường.

Cũng phải phân biệt **số lượng sản phẩm** với **số lượng loại sản phẩm**. “Mua ít nhất ba chiếc” có thể được đáp ứng bằng ba chiếc cùng SKU. “Mua ít nhất ba SKU khác nhau” thì không. Không dùng chung tên trường “số lượng tối thiểu” cho hai ý nghĩa này mà không giải thích.

### 1.2. Không nhầm điều kiện số lượng với tồn kho

Một SKU có mức mua tối đa sáu không có nghĩa luôn có sáu sản phẩm sẵn để bán. Nếu tồn khả dụng là ba, khách chọn bốn vẫn không được chấp nhận dù chưa chạm trần chính sách.

Ngược lại, tồn kho còn một trăm không cho phép khách mua bảy nếu chính sách mỗi đơn tối đa sáu. Hai ràng buộc có nguồn và cách xử lý khác nhau:

- **Chính sách mua:** hạn chế hoặc định hình cách đặt hàng, thường do ngành hàng, chương trình bán hay loại khách quyết định.
- **Tồn khả dụng:** xác định lượng có thể cam kết ở thời điểm kiểm tra, sau các khoản giữ chỗ liên quan.
- **Hạn mức còn lại của khách:** phần quyền mua còn có thể phân bổ trong một cửa sổ chính sách.

Khi chỉ còn một chiếc nhưng mức tối thiểu là hai, tập số lượng mua hợp lệ có thể rỗng. Không tự giảm mức tối thiểu xuống một, không tự tạo đặt trước và không hiển thị “còn một, mua ngay” như thể có thể hoàn tất đơn thông thường.

### 1.3. Số lượng bằng không là trường hợp riêng

Với chính sách “nếu mua SKU này thì phải mua từ hai chiếc”, giỏ không có SKU đó vẫn hợp lệ. Số không có nghĩa **không chọn SKU**, không phải vi phạm tối thiểu hai.

Tuy nhiên, nếu chương trình bắt buộc chọn ít nhất một món thuộc một nhóm để được mua combo, số không của cả nhóm có thể làm combo không hợp lệ. Cần nói rõ điều kiện là:

1. Bắt buộc chọn một đối tượng; hay
2. Khi đã chọn, số lượng của đối tượng phải đạt tối thiểu.

Không tự suy ra nghĩa thứ nhất từ một giá trị tối thiểu lớn hơn không.

## 2. Đặc tả chính sách đủ để tính và giải thích

### 2.1. Các thuộc tính cần chốt

Một chính sách số lượng nên trả lời được các câu hỏi sau. Đây là danh sách quyết định nghiệp vụ, không phải bắt buộc một cấu trúc triển khai cụ thể.

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ rõ nghĩa |
|---|---|---|
| Định danh và phiên bản | Chính sách nào đã được dùng để xét đơn? | `SL-SKU`, phiên bản 3 |
| Đối tượng áp dụng | Theo SKU, sản phẩm, nhóm hàng, combo hay toàn đơn? | Tất cả màu thuộc sản phẩm HOP-01 |
| Đối tượng khách | Ai được xét theo điều kiện này? | Khách lẻ đã đăng nhập |
| Kênh và phạm vi bán | App, website, cửa hàng hoặc toàn kênh? | Web và app dùng chung hạn mức chiến dịch |
| Đơn vị đếm | Chiếc, bộ, hộp, trọng lượng hay số SKU khác nhau? | Đếm theo chiếc sau quy đổi |
| Mức tối thiểu/tối đa | Biên có được lấy bằng không? Có trần không? | Có mua thì từ 2 đến 6 chiếc, bao gồm cả 2 và 6 |
| Bước số lượng | Cho phép mọi số nguyên hay chỉ một dãy giá trị? | Chỉ 2, 4, 6 chiếc |
| Phạm vi cộng dồn | Cộng các dòng nào với nhau? | Cùng SKU trong cùng đơn, kể cả tách dòng ưu đãi |
| Cửa sổ hạn mức | Theo đơn, ngày, chiến dịch hay khoảng thời gian trượt? | Chiến dịch X từ mốc bắt đầu đến trước mốc kết thúc |
| Mốc phân bổ quyền mua | Khi nào yêu cầu thực sự chiếm hạn mức? | Khi đơn được chấp nhận và giữ quyền chờ thanh toán |
| Mốc ghi nhận đã dùng | Trạng thái nào chuyển phần đang giữ sang đã dùng? | Thanh toán thành công được hệ thống đơn hàng xác nhận |
| Điều kiện giải phóng | Hủy, hết hạn hoặc trả hàng có trả lại quyền mua không? | Hết hạn chưa trả tiền thì trả; trả sau mua thì không |
| Giai đoạn kiểm tra | Kiểm tra khi thêm giỏ, xác nhận đơn hay sửa đơn? | Thêm giỏ để hướng dẫn; xác nhận đơn để quyết định cuối |
| Cách báo lỗi | Chặn hành động nào, gợi ý số lượng nào? | Chặn xác nhận, nêu SKU và lượng hợp lệ gần nhất |
| Hiệu lực thay đổi | Chính sách mới có tác động giỏ cũ, đơn cũ không? | Giỏ phải xét lại; đơn đã chấp nhận giữ điều kiện đã chốt |

Đối với hạn mức theo ngày hoặc chiến dịch, cần xác định múi giờ và biên thời gian. “Trong ngày” không đủ rõ nếu hai kênh dùng ngày khác nhau. Với cửa sổ trượt, phải biết mốc thời gian của giao dịch nào được dùng để đưa lượng mua vào hoặc ra khỏi cửa sổ.

### 2.2. Bước số lượng không được diễn đạt mơ hồ

“Mua tối thiểu năm, bước bốn” có ít nhất hai cách hiểu:

- Chấp nhận `5, 9, 13, …`, tức mỗi lần tăng thêm bốn từ mốc năm.
- Chấp nhận các bội của bốn nhưng không dưới năm, tức `8, 12, 16, …`.

Hai cách có đơn đầu tiên hợp lệ khác nhau. Chính sách phải ghi rõ dãy hoặc công thức. Với bài học này, khi ví dụ nói “số chẵn, tối thiểu hai, tối đa sáu”, dãy hợp lệ là **2, 4, 6**, không cần suy đoán gốc của bước tăng.

Đơn vị cũng không được bỏ qua. Nếu một hộp có sáu chiếc và trần là mười hai chiếc, khách mua ba hộp là mười tám chiếc, không phải ba. Nếu kho dùng chiếc nhưng giỏ dùng hộp, phải chốt hệ số quy đổi và cách làm tròn trước khi kiểm tra. Không tự tách một hộp thành lẻ nếu hàng chỉ bán nguyên hộp.

## 3. Cách xét số lượng trên giỏ và dòng đơn

### 3.1. Xây dựng lượng xét thay vì chỉ đọc từng dòng

Ký hiệu `q(s, O)` là tổng số lượng của SKU `s` trong phạm vi đơn `O`, đã quy về đúng đơn vị của chính sách. Các dòng cùng SKU phải được cộng lại nếu chính sách áp dụng theo SKU và đơn.

```text
q(SKU-A, đơn) = tổng lượng SKU-A trên mọi dòng thuộc phạm vi xét
q(sản phẩm P, đơn) = tổng lượng của các SKU thuộc P trong phạm vi xét
```

Việc tách một dòng thành “hai chiếc giảm giá” và “hai chiếc giá thường” không tạo thêm quyền mua. Tương tự, thêm cùng mã hàng từ hai màn hình khác nhau không làm mới giới hạn.

Đối với sàn nhiều nhà bán, một mã hiển thị có thể tương ứng các chào bán khác nhau. Cần chốt chính sách theo SKU của từng nhà bán hay theo sản phẩm chung của nền tảng. Không tùy tiện cộng hoặc tách chỉ vì các dòng đang có tên giống nhau.

### 3.2. Xét theo các lớp ràng buộc

Nếu có mua SKU `s`, điều kiện mỗi đơn có thể là:

```text
q(s, O) >= mức tối thiểu
q(s, O) <= mức tối đa, nếu chính sách có trần
q(s, O) thuộc dãy số lượng được phép
```

Sau đó xét các tổng ở cấp cao hơn, chẳng hạn tổng sản phẩm và hạn mức khách. “Không có trần” nên được diễn đạt là không áp dụng trần ở lớp đó; không dùng giá trị 0 rồi khiến hệ thống hiểu là cấm mua.

Với hạn mức chiến dịch, dùng mô hình nghiệp vụ đơn giản:

```text
C = lượng đã dùng hạn mức trong chiến dịch
R = lượng đang được giữ quyền mua còn hiệu lực
L = hạn mức chiến dịch của khách
N = lượng mới yêu cầu phân bổ

Được phân bổ thêm khi C + R + N <= L
Hạn mức còn lại trước yêu cầu mới = max(0, L - C - R)
```

`C` và `R` phải là hai tập không chồng nhau. Một đơn đã chuyển sang đã dùng không được tiếp tục nằm trong lượng đang giữ. Khi xét lại chính đơn đang có phần giữ chỗ, không cộng toàn bộ lượng cũ lần thứ hai. Có thể xét mức tăng thêm hoặc xét tổng mới sau khi loại đúng phần giữ cũ của chính đơn, tùy cách đặc tả.

Ví dụ, đơn đã giữ bốn chiếc và khách sửa lên sáu: lượng mới cần phân bổ thêm là hai. Không tính thành đã giữ bốn cộng yêu cầu mới sáu, và cũng không bỏ qua hai chiếc tăng thêm.

### 3.3. Giao của nhiều chính sách

Với cùng một phạm vi và cùng đơn vị:

- Tối thiểu hiệu lực là mức tối thiểu lớn nhất.
- Tối đa hiệu lực là trần nhỏ nhất trong các trần áp dụng.
- Dãy lượng hợp lệ phải thỏa tất cả các yêu cầu về bước/gói.

Nếu chính sách thường cho 2–10 chiếc, còn sự kiện mở bán cho 1–4 chiếc, kết quả không tự động là 1–4. Nếu cả hai cùng có hiệu lực, lượng hợp lệ là 2–4, sau đó còn phải xét bước số lượng. Nếu quy định sự kiện **thay thế** chính sách thường, phải ghi rõ quan hệ thay thế, phạm vi và phiên bản. Độ mới của chính sách không mặc nhiên tạo quyền ưu tiên.

Không lấy trần SKU sáu, trần sản phẩm tám và trần khách mười rồi gộp thành một trần duy nhất trên từng dòng. Chúng đo các tổng khác nhau. Một giỏ có SKU đỏ sáu và SKU xanh bốn đều đạt trần SKU nhưng tổng mười lại vượt trần sản phẩm tám.

Nếu giao ràng buộc rỗng, ví dụ tối thiểu sáu nhưng trần sự kiện bốn, cần ngừng chấp nhận mua trong phạm vi đó và báo vấn đề cấu hình để xử lý. Không âm thầm chọn một bên. Thông điệp cho khách nên nói sản phẩm chưa thể đặt theo điều kiện hiện tại, không yêu cầu khách thử vô hạn các số đều thất bại.

## 4. Ví dụ hoàn chỉnh: mua hộp thực phẩm nhiều màu

Tất cả mã, số lượng và số tiền trong tình huống này là **dữ liệu giả định để học**, không phải chính sách của một nhà bán thực tế.

### 4.1. Bộ chính sách và dữ kiện

Cửa hàng bán sản phẩm HOP-01 có hai SKU: HOP-DO và HOP-XANH. Đơn vị quản lý là chiếc. Áp dụng đồng thời:

| Mã | Nội dung đã chốt |
|---|---|
| SL-SKU | Nếu chọn một SKU, tổng lượng SKU đó trong mỗi đơn phải là 2, 4 hoặc 6 chiếc |
| SL-SP | Tổng hai màu của HOP-01 trong mỗi đơn không quá 8 chiếc |
| SL-CD | Một tài khoản được phân bổ tối đa 10 chiếc HOP-01 trong chiến dịch, dùng chung web và app |
| DT-CD | Đơn được chấp nhận giữ cả tồn và quyền mua chờ thanh toán; thời hạn giữ được hiển thị rõ trên đơn |
| SD-CD | Khi thanh toán thành công được xác nhận, lượng đang giữ chuyển sang đã dùng; không cộng hai lần |
| HT-CD | Hủy/hết hạn trước thanh toán giải phóng phần đang giữ; trả hàng sau mua không khôi phục hạn mức chiến dịch |
| KM-4 | Trong đơn được chấp nhận, mua tổng từ 4 chiếc HOP-01 thì mọi chiếc của sản phẩm này giảm 10% |
| TL-SAUMUA | Trả một phần sau mua không xét lại tối thiểu hay thu hồi KM-4 trên phần giữ lại; hoàn theo tiền hàng ròng đã phân bổ cho đơn vị trả |

Trước yêu cầu mới của khách An:

- Lượng đã dùng `C = 4` chiếc trong chiến dịch.
- Một đơn khác của An còn hiệu lực giữ `R = 2` chiếc.
- Hạn mức có thể phân bổ thêm là `10 - 4 - 2 = 4` chiếc.
- Tồn khả dụng cho yêu cầu mới: HOP-DO còn 3, HOP-XANH còn 7. Đây là lượng đã loại các giữ chỗ có trước, không trừ lại đơn khác lần nữa.
- Giá trước giảm: HOP-DO 120.000 đồng/chiếc, HOP-XANH 100.000 đồng/chiếc.
- Phí giao của đơn mới là 20.000 đồng, không giảm và không hoàn khi chỉ trả một phần. Ví dụ không xét thêm thuế, phí hay ưu đãi khác.

Chính sách thực tế có thể chọn khôi phục hạn mức sau một số loại trả hàng. Bài này chọn không khôi phục chỉ để tính tình huống nhất quán, không coi đó là mặc định cho mọi cửa hàng.

### 4.2. Giỏ hai đỏ, hai xanh

| Phạm vi | Phép kiểm tra | Kết quả |
|---|---|---|
| SKU HOP-DO | 2 thuộc {2, 4, 6} | Đạt |
| SKU HOP-XANH | 2 thuộc {2, 4, 6} | Đạt |
| Sản phẩm trong đơn | 2 + 2 = 4 ≤ 8 | Đạt |
| Hạn mức chiến dịch | 4 đã dùng + 2 đang giữ + 4 mới = 10 | Đạt sát trần |
| Tồn HOP-DO | Cần 2, khả dụng 3 | Đạt tại lúc xét |
| Tồn HOP-XANH | Cần 2, khả dụng 7 | Đạt tại lúc xét |
| Ưu đãi KM-4 | Tổng 4 ≥ 4 | Được giảm 10% |

Khi đơn mới thực sự được chấp nhận, nó giữ hai đỏ và hai xanh. Tồn khả dụng tương ứng còn một đỏ và năm xanh nếu không có biến động khác. Quyền mua của An trở thành `C = 4`, `R = 6`, trong đó hai đang giữ ở đơn cũ và bốn ở đơn mới. Không thay đổi `C` ngay chỉ vì màn hình giỏ đã hiển thị “đủ điều kiện”.

Tiền hàng ở đơn mới:

| Dòng đơn | Lượng | Tiền trước giảm | Giảm giá | Tiền hàng ròng | Tiền ròng một chiếc |
|---|---:|---:|---:|---:|---:|
| HOP-DO | 2 | 240.000 | 24.000 | 216.000 | 108.000 |
| HOP-XANH | 2 | 200.000 | 20.000 | 180.000 | 90.000 |
| Tổng | 4 | 440.000 | 44.000 | 396.000 | Không áp dụng |

**Số tiền phải trả = 396.000 + 20.000 = 416.000 đồng.** Không chia đều tổng tiền hàng cho bốn chiếc khi xác định quyền hoàn: hai màu có giá ròng khác nhau.

Khi xác nhận thanh toán thành công, bốn chiếc của đơn mới chuyển từ đang giữ sang đã dùng. An có `C = 8`, `R = 2`, tổng vẫn là mười. Việc chuyển trạng thái không tiêu thêm bốn quyền mua.

### 4.3. Các giỏ khác không được đánh đồng

Các ca sau độc lập, đều bắt đầu từ trạng thái ban đầu `C = 4`, `R = 2`, tồn đỏ ba, xanh bảy; không cộng dồn kết quả giữa các hàng.

| Giỏ đề nghị | Kết luận | Lý do chính |
|---|---|---|
| 1 đỏ + 2 xanh | Không đạt | Đỏ dưới tối thiểu và không thuộc dãy hợp lệ |
| 4 đỏ | Chưa thể nhận đơn | Đạt chính sách lượng nhưng tồn đỏ chỉ có 3 |
| 2 đỏ + 4 xanh | Không đạt | Lượng mới 6 vượt quyền mua còn lại 4, dù từng SKU đạt |
| 2 đỏ + 2 xanh | Có thể nhận nếu cam kết đồng thời thành công | Đạt các lớp chính sách và tồn tại thời điểm xét |
| 0 đỏ + 2 xanh | Có thể nhận nếu cam kết thành công | Không chọn đỏ không vi phạm SL-SKU; chưa đủ KM-4 |
| Hai dòng đỏ, mỗi dòng 2 | Chưa thể nhận đơn | Tổng đỏ là 4, không phải hai yêu cầu độc lập; tồn đỏ chỉ 3 |

Câu “có thể nhận” chưa phải xác nhận đặt hàng. Giữa lúc xem giỏ và lúc chấp nhận, khách khác có thể đã chiếm tồn hoặc một yêu cầu khác của An đã chiếm hạn mức.

### 4.4. Sản phẩm mẫu đầu-cuối và lý do thiết kế

Bộ chính sách ở 4.1, bảng kiểm ở 4.2–4.3 và bảng kết quả sau tạo thành sản phẩm phân tích có thể dùng để nghiệm thu. Nhánh chính đi lần lượt từ giỏ đến đặt hàng, thanh toán và trả một phần; nhánh ngoại lệ khởi tạo lại dữ kiện ban đầu, không cộng vào nhánh chính.

| Bước / điều kiện | Kết quả quan sát phải có | Số lượng và tiền cần đối chiếu |
|---|---|---|
| An soạn giỏ 2 đỏ + 2 xanh | Hiển thị đủ điều kiện tại thời điểm xét, chưa tạo phần giữ | Giá dự tính 416.000 đồng; `C=4, R=2` chưa đổi |
| Yêu cầu Q-AN-01 được chấp nhận | Một đơn mới giữ đúng hai màu và bốn quyền mua; lưu phiên bản chính sách và phân bổ giá | Giữ 2 đỏ + 2 xanh; `C=4, R=6`; phải trả 416.000 đồng |
| Q-AN-01 cùng nội dung được gửi lại | Trả tham chiếu cùng đơn, không có cam kết mới | Phần giữ và tiền giữ nguyên, không tạo thêm bốn quyền |
| Thanh toán đủ của đơn được xác nhận | Chuyển bốn quyền từ đang giữ sang đã dùng một lần | `C=8, R=2`; đỏ ròng 108.000 đồng/chiếc, xanh ròng 90.000 đồng/chiếc |
| Sau mua, duyệt trả một đỏ và hoàn thành hoàn tiền | Giữ nguyên điều kiện lịch sử; ghi nhận một đơn vị đã hoàn, không trả lại hạn mức chiến dịch | Hoàn 108.000 đồng; còn chi ròng 308.000 đồng; phí giao không hoàn; `C=8, R=2` |
| Ngoại lệ độc lập: từ dữ kiện ban đầu An yêu cầu 4 đỏ | Từ chối cam kết vì tồn đỏ chỉ ba, dù bốn thuộc dãy mua hợp lệ | Không có đơn được chấp nhận, không giữ quyền mới; không tự giảm còn ba hoặc nâng tồn |

Ba điểm thiết kế cần giải thích được khi bàn giao:

1. **Gom theo phạm vi trước khi xét biên:** trần SKU, tổng sản phẩm và trần chiến dịch kiểm tra các tổng khác nhau. Vì vậy tách dòng giảm giá không tạo quyền mới, nhưng hai màu không bị gộp nhầm thành một SKU.
2. **Chốt tồn và quyền mua thành một kết quả nghiệp vụ thống nhất:** giá ở giỏ chỉ là dự tính. Điều này ngăn nhận đơn khi hết tồn giữa chừng hoặc một kênh khác của An vừa dùng hết hạn mức; phần giữ thất bại phải không để lại quyền mua bị chiếm.
3. **Lưu tiền ròng theo từng dòng và phân biệt trước/sau mua:** đỏ và xanh có mức tiền ròng khác nhau, nên hoàn đúng đơn vị trả thay vì chia đều 396.000 đồng cho bốn. Tối thiểu và KM-4 dùng lúc mua không trở thành điều kiện tước quyền trả hợp lệ.

Nếu hai đỏ bị bỏ trước thanh toán thay vì trả sau mua, đó là nhánh sửa đơn: xét lại KM-4 và tổng mới 220.000 đồng như mục 7.2, không dùng phép hoàn 108.000 đồng của nhánh sau mua.

## 5. Khi nào kiểm tra, khi nào thực sự chiếm quyền mua?

### 5.1. Luồng quyết định

```mermaid
flowchart TD
    A["Khách chọn số lượng"] --> B["Quy đổi đơn vị và gom đúng phạm vi"]
    B --> C{"Đạt tối thiểu, tối đa và bước mua?"}
    C -- Không --> D["Báo điều kiện và gợi ý lượng phù hợp"]
    C -- Có --> E["Tính thử giá và quyền dùng ưu đãi"]
    E --> F["Khách xác nhận đặt hàng"]
    F --> G{"Xét lại chính sách, tồn và hạn mức hiện hành"}
    G -- Không đạt --> H["Không tạo cam kết mới; trả lý do cụ thể"]
    G -- Đạt --> I["Cam kết giữ tồn và quyền mua cho đơn"]
    I --> J{"Kết quả thanh toán"}
    J -- Thành công được xác nhận --> K["Chuyển quyền đang giữ sang đã dùng"]
    J -- Hủy hoặc hết hạn hợp lệ --> L["Giải phóng đúng phần giữ của đơn"]
    J -- Chưa rõ --> M["Giữ trạng thái chờ xử lý theo chính sách"]
```

Sơ đồ thể hiện thứ tự nghiệp vụ, không yêu cầu một công nghệ triển khai cụ thể. Điểm bắt buộc là khách không được nhận thông báo đặt thành công nếu một phần cam kết cần thiết chưa đạt mà cũng không có trạng thái bù trừ minh bạch.

### 5.2. Giỏ hàng không mặc nhiên là phần giữ chỗ

Nên phân biệt ít nhất:

1. **Giỏ đang soạn:** số lượng là ý định mua. Có thể hiển thị lượng hợp lệ và giá ước tính nhưng chưa chắc giữ tồn hoặc quyền mua.
2. **Đơn đã được chấp nhận, chờ thanh toán:** có phần giữ rõ ràng, thời hạn và nguyên tắc hết hạn.
3. **Đơn đã xác nhận thanh toán:** chuyển cách ghi nhận hạn mức theo chính sách; không giữ thêm lần thứ hai.
4. **Đơn bị hủy/hết hạn trước thanh toán:** giải phóng đúng phần giữ còn hiệu lực của đơn.
5. **Đơn đã mua rồi trả:** xử lý tồn vật lý, tiền hoàn và hạn mức theo ba quyết định riêng biệt.

Nếu cửa hàng chọn giữ ngay từ bước thêm giỏ, phải đặc tả thời hạn và chống chiếm giữ kéo dài. Không mang giả định của mô hình này sang mô hình chỉ giữ khi tạo đơn.

Thông tin “bạn còn mua được bốn chiếc” ở giỏ có thể thay đổi nếu khách đang đặt ở kênh khác. Thời điểm quyết định cuối cần là điểm chấp nhận đã chốt của nghiệp vụ, không phải kết quả kiểm tra cũ lưu trên trình duyệt.

### 5.3. Thanh toán và giao hàng chỉ ảnh hưởng khi chính sách nói rõ

- Thanh toán bị từ chối nhưng đơn vẫn trong thời hạn giữ chưa chắc phải giải phóng ngay. Cần biết khách có được thử lại trong cùng đơn không.
- Kết quả thanh toán chưa rõ không đồng nghĩa thất bại. Nếu vừa trả quyền mua vừa coi thanh toán thành công, có thể nhận vượt hạn mức hoặc nhận tiền cho đơn không còn khả năng đáp ứng.
- Giao một đơn thành hai kiện không làm thành hai lần mua và không tạo thêm hạn mức.
- Giao thiếu, hủy phần chưa giao hoặc hoàn hàng có thể làm thay đổi lượng còn thực hiện và tiền hoàn. Không tự sửa lại lượng lịch sử đã dùng hạn mức nếu chính sách không cho phép.
- Hàng trả về kho chưa chắc được bán lại ngay. Kiểm định tồn vật lý và khôi phục quyền mua của khách là hai sự kiện khác nhau.

## 6. Cạnh tranh đồng thời và yêu cầu gửi lại

### 6.1. Hai người cùng muốn mua lượng cuối

Xét một ca độc lập: HOP-DO còn ba chiếc, mỗi đơn phải mua hai chiếc, hai khách khác nhau cùng xác nhận mua hai. Cả hai có đủ hạn mức cá nhân.

Kết quả được phép là một yêu cầu giữ được hai chiếc; yêu cầu còn lại không được cam kết hai chiếc nữa. Một chiếc còn lại không đủ để tự động giao một chiếc cho người thua vì sẽ phá mức tối thiểu.

Điều cần nghiệm thu không phải “màn hình nào bấm nhanh hơn”, mà là:

- Tổng số lượng được cam kết không vượt lượng có thể bán.
- Mỗi đơn được chấp nhận thỏa đúng điều kiện số lượng.
- Yêu cầu không thành công không để sót quyền mua bị giữ.
- Khách nhận thông báo số lượng không còn đủ theo điều kiện hiện tại, không bị báo đã đặt thành công rồi âm thầm đổi lượng.

Với một SKU khác có tối thiểu một, tối đa một và chỉ còn một chiếc, hai khách đồng thời mua thì tối đa một đơn được nhận. Đây là ca độc lập dùng để kiểm tra “sản phẩm cuối”; không được áp dụng mức tối thiểu một của ca này cho HOP-DO.

### 6.2. Một khách mở hai kênh cùng lúc

Giả sử khách còn quyền mua bốn chiếc trong chiến dịch, web và app đều gửi yêu cầu mới bốn chiếc. Hai giỏ đều có thể hiển thị đủ điều kiện trước đó, nhưng tổng cam kết mới không được là tám.

Việc kiểm tra và phân bổ hạn mức phải tạo một kết quả nhất quán theo cùng danh tính và cùng phạm vi chiến dịch. Nếu một yêu cầu đã chiếm bốn, yêu cầu còn lại phải được xét trên phần còn lại là không. Không chấp nhận cách mỗi kênh tự lưu “đã mua” riêng khi chính sách nói dùng chung.

Danh tính cần dựa vào quy tắc đã công bố của nền tảng, ví dụ tài khoản đăng nhập. Không hứa “mỗi người thật chỉ mua một lần” nếu hệ thống chỉ kiểm soát tài khoản. Thay đổi email, gộp tài khoản hoặc mua khách vãng lai cần quyết định riêng; không tự gắn nhiều người dùng chung địa chỉ thành một người để tính hạn mức.

### 6.3. Gửi lại không phải một lần mua mới

Khách bấm xác nhận, mạng chậm rồi gửi lại cùng yêu cầu. Yêu cầu lặp cùng định danh và cùng nội dung phải trả về cùng kết quả nghiệp vụ, không tạo đơn thứ hai, không giữ tồn hoặc hạn mức lần thứ hai.

Cần phân biệt:

| Trường hợp | Kết quả cần xác định |
|---|---|
| Cùng định danh yêu cầu, cùng nội dung, lần đầu đã thành công | Trả lại đơn/kết quả đã có; không phân bổ thêm |
| Cùng định danh, cùng nội dung, lần đầu còn đang xử lý | Báo trạng thái đang xử lý hoặc trả kết quả khi xác định được; không xử lý như đơn mới |
| Cùng định danh nhưng đổi từ 2 lên 4 chiếc | Không âm thầm coi là lặp hợp lệ; yêu cầu thao tác sửa hoặc yêu cầu mới theo hợp đồng đã chốt |
| Yêu cầu mới có định danh khác | Xét trên tồn và hạn mức hiện tại, gồm cả phần đã giữ bởi yêu cầu trước |
| Thông báo thanh toán thành công được gửi lại | Không chuyển đang giữ sang đã dùng thêm lần nữa |
| Sự kiện hết hạn/hủy được gửi lại | Không giải phóng thêm và không làm số đang giữ thành âm |

Định danh chống lặp là cách gọi trong tiêu chí nghiệp vụ, không buộc người học tự thiết kế một giao thức kỹ thuật. BA cần nêu rõ phạm vi một lần mua và kết quả phải quan sát được.

## 7. Sửa lượng, hủy một phần và trả một phần

### 7.1. Sửa khi chưa chấp nhận đơn

Khi khách đổi lượng trong giỏ, tính lại cả tập điều kiện, giá và ưu đãi. Nếu giảm từ bốn chiếc xuống hai, ưu đãi yêu cầu ít nhất bốn có thể mất. Không giữ nguyên giá giảm rồi chỉ nhân số lượng mới, trừ khi chính sách ưu đãi cho phép.

Có thể giữ tạm giỏ ở trạng thái chưa hợp lệ để khách tiếp tục chỉnh, nhưng phải chỉ rõ chưa thể đặt. Không nhất thiết chặn mọi thao tác nhập số trung gian; nút xác nhận cuối phải chặn lượng không hợp lệ.

Không tự nâng từ một lên hai hoặc giảm từ sáu xuống bốn rồi chốt đơn mà khách chưa biết. Gợi ý chỉnh lượng là một hỗ trợ; thay đổi cam kết mua và tiền trả cần được khách nhìn thấy trước khi xác nhận.

### 7.2. Sửa đơn đang giữ chỗ, chưa thanh toán

Quay lại đơn mới của An gồm hai đỏ và hai xanh, giá phải trả 416.000 đồng. Các phương án sau độc lập:

- **Bỏ một đỏ:** còn một đỏ và hai xanh. Nếu sửa đơn trước thanh toán phải thỏa lại SL-SKU, thay đổi này không được chấp nhận vì một đỏ không hợp lệ. Giữ nguyên đơn cũ đến khi khách chọn phương án khác hoặc hủy theo chính sách.
- **Bỏ cả hai đỏ:** còn hai xanh. SKU xanh vẫn hợp lệ nhưng tổng hai không đạt KM-4. Nếu cho sửa, tiền hàng xanh mới là 200.000 đồng, cộng phí 20.000, thành **220.000 đồng**. Phải giải phóng hai đỏ và hai quyền mua tương ứng, cập nhật phiên bản giá và để khách xác nhận tiền mới trước khi thanh toán.
- **Thêm hai xanh:** tổng mới là sáu. Khách đang chạm trần chiến dịch nên không còn quyền tăng thêm hai. Không được báo tăng thành công rồi đợi thanh toán mới từ chối.

Ở phương án bỏ cả hai đỏ, trước sửa `C = 4`, `R = 6`. Sau sửa thành công, `R = 4`: hai chiếc đơn khác và hai xanh của đơn hiện tại. Không xóa phần giữ của đơn khác.

Phiên thanh toán cũ gắn với 416.000 đồng cần được xử lý theo quy tắc phiên bản đơn. Không để kết quả cũ được áp vào đơn giá mới 220.000 đồng mà không đối soát. Nếu kết quả thanh toán đã không còn chắc chắn, không coi đây là thao tác sửa giỏ bình thường.

### 7.3. Trả một đỏ sau khi mua thành công

Ở nhánh gốc, đơn bốn chiếc đã trả đủ 416.000 đồng. An trả một HOP-DO và được chấp nhận theo điều kiện trả hàng của tình huống.

Theo TL-SAUMUA:

- Không áp dụng lại mức tối thiểu hai để từ chối quyền trả hợp lệ.
- Không tính lại giá ba chiếc còn giữ để truy thu phần giảm KM-4.
- Hoàn tiền hàng theo chiếc đỏ đã trả: **108.000 đồng**.
- Không hoàn phí giao 20.000 đồng cho trường hợp trả một phần này.
- Tiền khách còn chi ròng sau hoàn: `416.000 - 108.000 = 308.000 đồng`.
- Hạn mức chiến dịch không khôi phục, nên `C = 8`, `R = 2` vẫn bằng tổng mười nếu đơn khác còn giữ.

Một đỏ còn lại trên đơn lịch sử không làm lần mua trước trở thành trái chính sách. Chính sách tối thiểu dùng tại lúc chấp nhận mua; chính sách trả hàng quyết định quyền trả sau mua.

Số lượng có thể hoàn tiếp phải trừ những đơn vị đã hoàn hoặc đang được xử lý hoàn theo quy tắc của cửa hàng. Gửi lại yêu cầu hoàn một chiếc đã hoàn không tạo thêm 108.000 đồng. Nếu các đơn vị cùng dòng có phân bổ ưu đãi khác nhau hoặc có sai số làm tròn, phải dùng phân bổ đã chốt thay vì giả định luôn có một giá bình quân chung.

### 7.4. Bốn sổ theo dõi không nên bị nhập thành một

| Thông tin cần theo dõi | Câu hỏi nó trả lời | Vì sao không thay cho sổ khác? |
|---|---|---|
| Lượng cam kết trên dòng đơn | Khách và cửa hàng đã thống nhất mua gì? | Không tự biến thành lượng được hoàn hoặc lượng bán lại |
| Lượng giữ tồn / lượng thực hiện | Còn phải dành hoặc giao bao nhiêu? | Giải phóng tồn không mặc nhiên trả quyền mua chiến dịch |
| Lượng đang giữ / đã dùng hạn mức | Khách còn được phân bổ thêm bao nhiêu? | Không phải số hàng còn nằm trong tay khách |
| Lượng và tiền đã hoàn | Đã trả lại quyền lợi nào cho khách? | Không quyết định tồn đủ chất lượng nhập bán trở lại |

Không nhất thiết phải triển khai bốn hệ thống riêng; điều quan trọng là bốn ý nghĩa và sự kiện thay đổi của chúng không bị trộn lẫn.

## 8. Những quyết định thường bị bỏ sót

| Tình huống | Quyết định cần ghi rõ | Rủi ro nếu để ngầm |
|---|---|---|
| Giỏ được tạo trước lúc đổi chính sách | Xét theo phiên bản lúc nào; có thông báo xét lại không? | Khách thấy được mua ở giỏ nhưng bị từ chối không giải thích |
| Đơn đã chấp nhận khi chính sách đổi | Có giữ điều kiện đã chốt không; xử lý ngoại lệ ra sao? | Tự thay lượng hoặc tiền của đơn đang thực hiện |
| Tách đơn theo kho/nhà bán | Trần áp trước hay sau tách, phạm vi là đơn mua hay đơn giao? | Tách đơn làm nhân đôi quyền mua hoặc làm rơi dưới mức tối thiểu |
| Đổi biến thể trong đơn | Có xét lại từng SKU, giá, tồn và phần giữ không? | Coi đổi màu chỉ là đổi nhãn, bỏ qua mức tối thiểu mới |
| Sản phẩm tặng kèm | Có tính vào mức tối thiểu, tối đa và hạn mức không? | Tặng một chiếc vô tình chặn khách hoặc tạo đủ điều kiện giả |
| Combo chứa nhiều SKU | Đếm bộ hay đếm từng thành phần ở chính sách nào? | Một bộ bị tính như một chiếc khi trần thực tế theo chiếc |
| Mua nguyên hộp nhưng hiển thị chiếc | Các bước nhập và giữ tồn có cùng quy đổi không? | Số lượng được chấp nhận không giao được thành gói nguyên |
| Cửa sổ thời gian kết thúc trong lúc thanh toán | Dùng mốc nhận đơn, giữ quyền hay xác nhận thanh toán? | Mỗi kênh hiểu một mốc, mất quyền hoặc vượt trần |
| Hết hạn giữ đồng thời có thanh toán | Trạng thái nào được xác nhận, đối soát và bù trừ thế nào? | Nhận tiền sau khi đã trả tồn mà không có cách xử lý |
| Trả hàng do lỗi nhà bán | Có khôi phục quyền mua theo ngoại lệ đã công bố không? | Khách bị mất cơ hội mua lại dù lỗi không thuộc khách |

Nếu một thay đổi có thể làm đơn vượt trần hoặc giảm dưới tối thiểu, cần chốt có cho thực hiện, từ chối hay chuyển sang quy trình ngoại lệ có thẩm quyền. Không dùng ghi chú nội bộ để ngầm bỏ qua điều kiện mà các kênh khác vẫn áp dụng.

## 9. Tiêu chí nghiệm thu theo kết quả nghiệp vụ

Các tiêu chí dưới đây dùng bộ chính sách tình huống, trừ các ca ghi rõ độc lập. Mỗi ca phải khởi tạo lại dữ kiện, không dùng số lượng còn lại của ca trước.

### AC1 — Các biên hợp lệ và không hợp lệ của SKU

**Cho trước** chỉ xét SL-SKU, tồn và hạn mức đủ, không có giới hạn khác chặn. **Khi** chọn lần lượt 1, 2, 3, 4, 6, 7 chiếc của cùng SKU. **Thì** các lượng 2, 4, 6 đạt; 1, 3, 7 không đạt. Lượng 0 được hiểu là không chọn SKU, không bắt khách mua thêm chỉ vì mức tối thiểu bằng hai.

### AC2 — Không lách bằng tách dòng

**Cho trước** SL-SKU áp theo tổng SKU trong đơn, tồn và hạn mức đủ. **Khi** cùng SKU xuất hiện ở hai dòng, mỗi dòng bốn chiếc. **Thì** tổng tám bị chặn vì vượt tối đa sáu. Tách dòng theo nguồn thêm giỏ hay theo ưu đãi không đổi kết luận.

### AC3 — Trần sản phẩm được xét sau khi gom biến thể

**Cho trước** tồn và hạn mức đủ, mỗi SKU chấp nhận 2, 4, 6; trần sản phẩm là tám. **Khi** mua sáu đỏ và bốn xanh. **Thì** cả hai SKU riêng lẻ đạt nhưng tổng mười không đạt. Không được xác nhận đơn chỉ dựa vào kiểm tra từng dòng.

### AC4 — Cộng phần đang giữ vào hạn mức khách

**Cho trước** An đã dùng bốn và đang giữ hai chiếc, trần mười. **Khi** đề nghị thêm hai đỏ và bốn xanh. **Thì** không được phân bổ thêm sáu vì tổng sẽ là mười hai. Phản hồi nêu quyền mua còn lại bốn, không báo là hết tồn xanh.

### AC5 — Một cam kết thống nhất

**Cho trước** giỏ hai đỏ, hai xanh, dữ kiện đúng tình huống. **Khi** đơn mới được chấp nhận. **Thì** phần giữ tồn mới là hai đỏ, hai xanh; phần giữ quyền mua mới là bốn; tổng `C + R = 10`; số tiền phải trả 416.000 đồng. Không ghi nhận thành công nếu chỉ một trong hai loại giữ được đáp ứng.

### AC6 — Cạnh tranh lượng cuối

**Cho trước** ca độc lập đỏ còn ba, hai khách đều có quyền mua ít nhất hai và mỗi đơn cần hai. **Khi** cả hai cùng xác nhận. **Thì** tối đa một đơn được nhận hai; tổng cam kết không quá ba; đơn không thành công không chiếm quyền mua và không bị tự đổi thành một chiếc.

### AC7 — Yêu cầu đặt hàng gửi lại

**Cho trước** yêu cầu mua hai đỏ, hai xanh đã tạo một đơn chờ thanh toán. **Khi** cùng yêu cầu, cùng nội dung được gửi lại. **Thì** phản hồi tham chiếu cùng đơn; tồn, phần giữ quyền mua và tiền phải trả không được tạo thêm. Thử lại nhiều lần vẫn chỉ có một tác động nghiệp vụ.

### AC8 — Chuyển trạng thái không đếm hai lần

**Cho trước** sau nhận đơn mới, An có `C = 4`, `R = 6`. **Khi** bốn chiếc của đơn mới được xác nhận thanh toán thành công, rồi nhận lại cùng thông báo thành công. **Thì** kết quả cuối vẫn là `C = 8`, `R = 2`, không phải `C = 12` hoặc `R` âm.

### AC9 — Hủy/hết hạn giải phóng đúng chủ sở hữu

**Cho trước** đơn mới bốn chiếc chưa thanh toán, `C = 4`, `R = 6`. **Khi** đơn mới hết hạn hợp lệ. **Thì** trả đúng bốn quyền mua và phần tồn của đơn đó; `C = 4`, `R = 2`. Nhận lại cùng sự kiện không trả thêm và không ảnh hưởng phần giữ hai chiếc của đơn khác.

### AC10 — Sửa trước thanh toán làm mất ưu đãi

**Cho trước** đơn gốc bốn chiếc còn được phép sửa, chưa có thanh toán không rõ kết quả. **Khi** bỏ cả hai đỏ. **Thì** đơn còn hai xanh, giữ hai xanh, số tiền mới 220.000 đồng; hai đỏ và hai quyền mua được giải phóng; khách thấy giá mới trước xác nhận. Không giữ tổng 200.000 đồng gồm 180.000 tiền xanh đã giảm và 20.000 phí vì KM-4 không còn đạt.

### AC11 — Trả một phần không tái áp mức mua tối thiểu

**Cho trước** đơn gốc đã trả 416.000 đồng, việc trả một đỏ được chấp nhận. **Khi** hoàn tiền. **Thì** hoàn đúng 108.000 đồng, không hoàn phí giao của ca này, không chặn vì còn một đỏ, không tính lại KM-4 và không khôi phục hạn mức chiến dịch. Gửi lại cùng yêu cầu hoàn không trả tiền lần thứ hai.

### AC12 — Tồn còn nhưng không có lượng mua khả thi

**Cho trước** chỉ còn một chiếc của SKU có dãy mua 2, 4, 6; không cho đặt trước. **Khi** khách mở mua hoặc xác nhận lượng hai. **Thì** không được cam kết đơn một hay hai chiếc. Giao diện giải thích không đủ lượng tối thiểu và không gợi ý một chiếc như phương án hợp lệ.

Các ca thời hạn giữ, thay đổi chính sách, gói hàng và ưu đãi tặng kèm cần bổ sung theo quyết định của cửa hàng cụ thể. Không coi danh sách trên thay cho quyết định còn thiếu về phạm vi hoặc thời điểm.

## 10. Cách trình bày thông báo để khách tự sửa được

Thông báo nên gắn với phạm vi bị lỗi và phương án thực sự khả thi:

- “Màu đỏ bán theo số lượng 2, 4 hoặc 6 chiếc. Bạn đang chọn 3.”
- “Tổng các màu trong một đơn không quá 8 chiếc. Giỏ hiện có 10.”
- “Bạn còn quyền mua 4 chiếc trong chiến dịch, đã tính cả đơn đang chờ thanh toán.”
- “Không đủ 2 chiếc màu đỏ để hoàn tất đơn theo số lượng tối thiểu.”
- “Giảm đơn còn 2 chiếc sẽ không còn ưu đãi mua từ 4 chiếc. Tổng mới: 220.000 đồng.”

Nếu số lượng gần nhất là bốn nhưng tồn chỉ còn ba, không gợi ý “đổi thành bốn” chỉ vì công thức bước số lượng cho ra bốn. Gợi ý phải xét toàn bộ ràng buộc đã biết. Khi không có lượng hợp lệ, nói rõ chưa thể mua theo điều kiện hiện tại.

Có thể cho khách xem chi tiết hạn mức của chính họ để hiểu đơn nào còn đang giữ, nhưng không công bố danh tính hoặc lượng mua của người khác để giải thích hết hàng. Hệ thống nội bộ cần truy vết được chính sách, phiên bản, phạm vi tổng và trạng thái đã dùng để đội vận hành giải quyết khiếu nại mà không sửa bừa con số.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ ghi “tối đa ba” | Không rõ ba theo SKU, sản phẩm hay khách nên mỗi kênh xét một kiểu | Ghi đơn vị, tập cộng, cửa sổ và đối tượng; ví dụ “tổng SKU A trong một đơn tối đa ba chiếc” |
| Dùng trần hưởng giảm giá thành trần bán | Khách bị chặn mua phần giá thường dù chính sách cho phép | Tách lượng được mua khỏi lượng được giảm; kiểm thử mua năm, chỉ hai được giảm |
| Chỉ kiểm tra từng dòng | Tách dòng hoặc đơn giao lách trần SKU/sản phẩm | Gom theo định danh và phạm vi chính sách trước xét; hai dòng bốn của cùng SKU phải xét tổng tám |
| Bỏ qua lượng đang giữ | Hai yêu cầu đồng thời cùng dùng một hạn mức trống | Xét `C+R+N≤L` tại điểm cam kết; kiểm thử web và app cùng đặt |
| Cộng vào đã dùng nhưng không trừ đang giữ | Thanh toán làm khách mất gấp đôi quyền mua | Chuyển đúng lượng giữa hai tập không chồng nhau và kiểm thử thông báo thanh toán lặp |
| Coi kiểm tra ở giỏ là cam kết chắc chắn | Tồn, hạn mức hoặc phiên bản thay đổi nhưng đơn vẫn được nhận | Phân biệt giá dự tính với chấp nhận đơn; xét lại ở điểm cam kết cuối và trả lý do đúng |
| Giải phóng mọi phần giữ theo tài khoản | Hủy một đơn làm mất phần giữ của đơn khác hoặc tạo hạn mức giả | Gắn giải phóng với đúng đơn/phần giữ và lượng còn hiệu lực; hủy lặp không trả thêm |
| Tự tăng hoặc giảm lượng để hợp lệ | Thay đổi tiền, ưu đãi và ý định mua khi khách chưa biết | Đưa gợi ý khả thi, tính lại giá và yêu cầu xác nhận thay đổi trước chốt đơn |
| Áp lại tối thiểu khi trả hàng | Tước quyền trả một phần dù đã đáp ứng chính sách trả | Tách quy tắc lúc mua khỏi quy tắc trả; ca trả một đỏ vẫn được hoàn 108.000 đồng |
| Hoàn theo niêm yết hoặc bình quân toàn đơn | Bỏ qua phân bổ giảm, có thể hoàn quá tiền của đơn vị trả | Dùng phân bổ tiền ròng đã chốt ở dòng/đơn vị, trừ lượng đã hoàn và kiểm thử yêu cầu hoàn lặp |

## Bài thực hành

### Bài 1 — Gom đúng phạm vi và tìm lượng hợp lệ

Một sản phẩm có hai SKU A và B. Mỗi SKU nếu chọn phải có lượng 2, 4 hoặc 6. Tổng sản phẩm trong một đơn tối đa tám. Khách còn quyền mua sáu chiếc trong chiến dịch. Tồn khả dụng A là năm, B là ba. Không cho mua trước, không có ưu đãi hay chính sách khác.

Xét độc lập các giỏ sau:

1. Hai dòng A, mỗi dòng hai chiếc; không có B.
2. Bốn A và hai B.
3. Hai A và bốn B.
4. Sáu A, không có B.
5. Hai A và một B.

Với mỗi giỏ, kết luận đạt hay không tại thời điểm xét, nêu mọi ràng buộc không đạt có thể xác định được. Sau đó nêu ít nhất hai phương án giỏ hợp lệ có cả A và B, hoặc chứng minh chỉ có một nếu dữ kiện dẫn đến như vậy.

### Bài 2 — Gửi lại và giải phóng phần giữ

Một khách có trần sáu chiếc trong chiến dịch, đã dùng hai, chưa có phần giữ. Mỗi đơn chỉ mua SKU X, tối thiểu hai, tối đa bốn, lượng chẵn; tồn đủ. Giỏ không giữ quyền mua. Đơn được chấp nhận thì giữ quyền; thanh toán thành công chuyển giữ sang đã dùng; hủy trước thanh toán trả phần giữ.

Diễn biến:

1. Yêu cầu R1 mua hai chiếc được chấp nhận thành đơn O1.
2. Khách gửi lại R1 với đúng nội dung cũ.
3. Một yêu cầu mới R2 mua bốn chiếc được gửi khi O1 còn giữ.
4. O1 bị hủy hợp lệ trước thanh toán.
5. Sự kiện hủy O1 được gửi lại.
6. Khách gửi một yêu cầu mới R3 mua bốn chiếc và được chấp nhận.

Hãy ghi `C`, `R` và quyền còn lại sau từng bước; xác định R2 có được nhận hay không. Phân biệt yêu cầu mới R3 với việc gửi lại yêu cầu đã có kết quả R2.

### Bài 3 — Hoàn tiền và hạn mức không cùng một phép tính

Một đơn đã thanh toán gồm hai đỏ, hai xanh. Khi mua, mỗi SKU được chọn phải có lượng 2, 4 hoặc 6; tổng từ bốn chiếc được giảm 10%. Tiền ròng đã phân bổ từng chiếc đỏ là 108.000 đồng, xanh là 90.000 đồng; phí giao 20.000 đồng; tổng đã trả 416.000 đồng. Khách có hạn mức chiến dịch 10, sau thanh toán đã dùng `C = 8` và còn đơn khác giữ `R = 2`. Quy định sau mua: trả hợp lệ không xét lại tối thiểu, không thu hồi giảm trên phần giữ lại, hoàn theo tiền ròng đơn vị trả, không hoàn phí giao khi trả một phần và không khôi phục hạn mức chiến dịch. Không có lần hoàn nào trước đó.

An trả một đỏ và hai xanh trong một yêu cầu hợp lệ. Hãy xác định:

1. Số lượng còn giữ của từng màu và tiền hàng được hoàn.
2. Phí giao được hoàn, tiền còn chi ròng sau hoàn.
3. Có xét lại tối thiểu và KM-4 không?
4. Hạn mức chiến dịch còn lại nếu đơn khác vẫn giữ hai chiếc; sau đó đơn khác hết hạn thì thay đổi thế nào?
5. Vì sao tồn bán lại không thể kết luận chỉ từ việc đã duyệt hoàn tiền?

### Bài 4 — Thiết kế bộ nghiệm thu khi tranh chấp tồn và gửi lại

Cửa hàng bán SKU LY, đơn vị chiếc, dãy mua mỗi đơn là 2 hoặc 4. Mỗi tài khoản có trần chiến dịch bốn chiếc dùng chung web và app; ban đầu khách Lan và khách Minh đều `C=0, R=0`. Tồn khả dụng LY là ba chiếc. Giỏ không giữ chỗ; khi đơn được chấp nhận phải giữ đồng thời tồn và quyền mua. Không có đặt trước. Giá 50.000 đồng/chiếc, không giảm, không phí hoặc thuế. Thanh toán thành công chuyển giữ sang đã dùng. Hủy trước thanh toán trả phần giữ một lần. Trả hợp lệ sau mua hoàn theo tiền ròng, không tái áp tối thiểu, không khôi phục hạn mức; hàng trả chờ kiểm định chưa được đưa vào tồn bán.

Lan gửi yêu cầu L1 mua hai qua web và đồng thời gửi lại L1 cùng nội dung. Minh gửi M1 mua hai. Giả sử L1 là cam kết thắng, M1 thất bại vì tồn không đủ; sau đó Lan thanh toán thành công rồi trả hợp lệ một chiếc, yêu cầu hoàn đó cũng được gửi lại cùng định danh.

Yêu cầu đầu ra:

1. Lập bảng trạng thái sau chấp nhận L1, gửi lại L1, từ chối M1, xác nhận thanh toán và hoàn một chiếc; ghi số đơn được chấp nhận, tồn khả dụng, `C/R` từng khách và tổng tiền hoàn.
2. Viết bốn tiêu chí Cho trước–Khi–Thì kiểm chứng tranh chấp tồn, đặt hàng lặp, chuyển hạn mức và hoàn lặp.
3. Nêu phản hồi cho Minh và giải thích vì sao không tự giao một chiếc; phân biệt khả năng Lan mua thêm với lượng có thể cam kết từ tồn còn lại.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1**

- Giỏ 1: tổng A là bốn, đạt dãy, trần sản phẩm, quyền còn sáu và tồn A năm. Có thể nhận nếu cam kết cuối vẫn đủ.
- Giỏ 2: A bốn, B hai, tổng sáu. Mỗi SKU đúng dãy; tổng không quá tám, vừa đủ quyền sáu; tồn A năm, B ba đều đủ. Có thể nhận.
- Giỏ 3: A hai, B bốn, tổng sáu. B bốn đúng dãy chính sách nhưng vượt tồn B ba, nên không thể nhận như đề nghị.
- Giỏ 4: A sáu đúng dãy, tổng sáu trong hai trần, nhưng vượt tồn A năm, nên không thể nhận.
- Giỏ 5: B một dưới tối thiểu và không thuộc dãy. Không được tự bỏ B hoặc nâng B thành hai khi chốt đơn.
- Các giỏ có cả hai SKU hợp lệ: A hai + B hai, A bốn + B hai. B không thể là bốn do tồn; A không thể là sáu do tồn, nên chỉ có hai phương án nếu không phân biệt cách tách dòng.

**Bài 2**

| Sau bước | C đã dùng | R đang giữ | Quyền còn lại | Giải thích |
|---|---:|---:|---:|---|
| Ban đầu | 2 | 0 | 4 | Trần 6 |
| 1 | 2 | 2 | 2 | O1 chiếm hai quyền |
| 2 | 2 | 2 | 2 | Gửi lại không tạo thêm cam kết |
| 3 | 2 | 2 | 2 | R2 bốn vượt quyền còn hai, không được nhận |
| 4 | 2 | 0 | 4 | Hủy O1 trả đúng hai quyền |
| 5 | 2 | 0 | 4 | Lặp sự kiện hủy không trả thêm |
| 6 | 2 | 4 | 0 | R3 mới xét lại dữ kiện hiện tại và được nhận |

R3 là ý định mua mới với định danh mới sau khi hạn mức đã thay đổi. Không mặc nhiên biến gửi lại R2 thành một lần xử lý mới thành công: cần tuân theo hợp đồng kết quả lặp của R2. Bài tập đã dùng R3 để không nhập nhằng hai thao tác này.

**Bài 3**

- Trả một đỏ và hai xanh là ba chiếc; còn một đỏ, không còn xanh.
- Tiền hàng hoàn: `108.000 + 2 × 90.000 = 288.000 đồng`.
- Đây vẫn là trả một phần đơn, nên phí giao hoàn bằng không theo tình huống. Tiền còn chi ròng: `416.000 - 288.000 = 128.000 đồng`, gồm một đỏ ròng 108.000 và phí 20.000.
- Không xét lại tối thiểu hoặc KM-4 sau mua theo TL-SAUMUA. Không dùng giá niêm yết 120.000 để hoàn cho đỏ.
- Không khôi phục hạn mức do trả, nên khi đơn khác còn giữ: `C = 8`, `R = 2`, còn không quyền. Khi đơn khác hết hạn hợp lệ: `C = 8`, `R = 0`, còn hai quyền. Hai quyền được mở lại do hết hạn của đơn khác, không phải do trả ba chiếc.
- Hàng phải qua quy trình tiếp nhận và đánh giá tình trạng. Phê duyệt tiền hoàn không chứng minh hàng đã về kho hoặc đạt điều kiện để đưa lại vào tồn bán.

**Bài 4**

| Sau sự kiện | Số đơn được chấp nhận | Tồn khả dụng LY | Lan: C / R | Minh: C / R | Lũy kế tiền hoàn |
|---|---:|---:|---|---|---:|
| L1 thắng cam kết | 1 | 1 | 0 / 2 | 0 / 0 | 0 đồng |
| Gửi lại L1 | 1 | 1 | 0 / 2 | 0 / 0 | 0 đồng |
| M1 bị từ chối | 1 | 1 | 0 / 2 | 0 / 0 | 0 đồng |
| Xác nhận Lan trả đủ 100.000 đồng | 1 | 1 | 2 / 0 | 0 / 0 | 0 đồng |
| Hoàn thành hoàn một chiếc của Lan | 1 | 1 | 2 / 0 | 0 / 0 | 50.000 đồng |
| Gửi lại cùng yêu cầu hoàn | 1 | 1 | 2 / 0 | 0 / 0 | 50.000 đồng |

Tồn khả dụng không giảm lần nữa khi thanh toán vì hai chiếc đã được cam kết cho đơn; không tăng khi hoàn tiền vì hàng chưa được kiểm định nhập bán. Số tiền Lan còn chi ròng là 50.000 đồng cho một chiếc còn giữ.

- **Tranh chấp tồn:** Cho trước tồn ba và hai khách đủ hạn mức cùng mua hai; khi hai yêu cầu tranh chấp cam kết, thì tối đa một đơn hai chiếc được chấp nhận, còn một chiếc, khách thua không giữ quyền mua. Theo giả định đề, khách thắng là Lan, không phải quy tắc ưu tiên cố định cho mọi lần chạy.
- **Đặt hàng lặp:** Cho trước L1 đã tạo đơn giữ hai; khi cùng L1 cùng nội dung gửi lại, thì trả cùng đơn và `R` Lan vẫn bằng hai, không tạo đơn thứ hai.
- **Chuyển hạn mức:** Cho trước Lan `C=0,R=2`; khi xác nhận thanh toán đủ rồi nhận lại cùng thông báo, thì `C=2,R=0`, tổng vẫn hai, không tăng thành bốn.
- **Hoàn lặp:** Cho trước chưa hoàn và một chiếc được duyệt trả; khi cùng yêu cầu hoàn được hoàn thành rồi gửi lại, thì tổng hoàn chỉ 50.000 đồng, còn một chiếc không bị xét lại tối thiểu và hạn mức đã dùng vẫn hai.

Phản hồi cho Minh: “Hiện không đủ hai chiếc để đặt theo mức mua tối thiểu; yêu cầu chưa được chấp nhận và chưa giữ quyền mua.” Không tự giao một vì dãy chỉ cho 2 hoặc 4 và Minh chưa xác nhận thay đổi nào. Lan còn quyền mua hai (`4−2−0`), nhưng tồn bán chỉ một nên chưa có lượng đặt thêm khả thi; quyền mua còn không phải cam kết còn hàng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “tối đa hai chiếc được giảm giá” không đủ để kết luận khách chỉ được mua hai chiếc?
2. Khi nào số lượng bằng không được coi là không chọn SKU thay vì vi phạm mức tối thiểu?
3. Vì sao không lấy trần SKU, sản phẩm và chiến dịch rồi dùng trần nhỏ nhất cho từng dòng?
4. Một lần thanh toán thành công cần làm thay đổi `C` và `R` thế nào để không tiêu hạn mức hai lần?
5. Nếu giỏ đạt dãy 2, 4, 6 nhưng tồn còn một, vì sao gợi ý mua một hoặc bốn đều không phù hợp?
6. Vì sao hoàn tiền một chiếc không tự chứng minh đã có thêm một chiếc bán được hoặc một quyền mua chiến dịch?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Trần hưởng ưu đãi giới hạn phần lượng được giảm, không nhất thiết giới hạn quyền mua. Nếu quy định cho phép, khách mua năm thì hai được giảm và ba trả giá thường; phải có chính sách trần bán riêng mới chặn tổng năm.
2. Khi chính sách có điều kiện “nếu chọn SKU thì phải đạt tối thiểu”, số không nghĩa không chọn. Chỉ chặn số không nếu có quy định riêng bắt buộc chọn đối tượng/nhóm, ví dụ điều kiện cấu thành combo.
3. Ba trần đo ba tập khác nhau: tổng SKU trong đơn, tổng các SKU của sản phẩm và lượng khách trong chiến dịch. Dùng một trần cho từng dòng bỏ sót cộng dồn hoặc chặn nhầm, nên cần đánh giá từng phạm vi trên đúng tổng của nó.
4. Chuyển đúng lượng đơn đã giữ từ `R` sang `C`, ví dụ giữ bốn thì `C` tăng bốn và `R` giảm bốn. Hai tập không chồng nhau, tổng `C+R` không tăng; thông báo cùng kết quả gửi lại không chuyển thêm lần nữa.
5. Một không thuộc dãy chính sách, bốn vượt tồn; tập khả thi hiện rỗng. Phải báo không đủ lượng tối thiểu, không tự phá quy tắc hoặc gợi ý một lượng vẫn không thể cam kết.
6. Tiền hoàn, tồn đủ điều kiện bán lại và hạn mức là ba quyết định độc lập. Hàng có thể chưa về hoặc chưa đạt kiểm định; việc khôi phục quyền mua chỉ có nếu chính sách quy định, không phải hệ quả mặc định của hoàn tiền.

</details>

## Checklist nghiệm thu

- [ ] Ghi được phạm vi, đơn vị, danh tính khách, cửa sổ và phiên bản cho từng chính sách số lượng.
- [ ] Nêu chính xác dãy lượng hợp lệ, biên lấy bằng và nghĩa của số không; kiểm thử lượng ngay dưới/trên biên.
- [ ] Gom các dòng cùng SKU và các biến thể đúng phạm vi trước xét trần, kể cả khi tách dòng ưu đãi hoặc đơn giao.
- [ ] Phân biệt lượng được mua với lượng được hưởng ưu đãi; kiểm thử phần mua giá thường nếu được phép.
- [ ] Xét giao các chính sách cùng áp dụng; trường hợp giao rỗng hoặc tồn dưới tối thiểu không tạo cam kết sai.
- [ ] Đối chiếu `C+R+N≤L` gồm phần giữ còn hiệu lực của mọi kênh trong cùng phạm vi, không đếm lại phần giữ của chính đơn khi sửa.
- [ ] Xác định điểm giữ tồn và quyền mua, thời hạn giữ và điều kiện giải phóng theo đúng đơn.
- [ ] Chạy ca hai khách mua lượng cuối và một khách đặt hai kênh; tổng cam kết không vượt tồn hoặc hạn mức.
- [ ] Gửi lại yêu cầu đặt hàng, thanh toán, hủy và hoàn; mỗi ý định/sự kiện hợp lệ chỉ có một tác động nghiệp vụ.
- [ ] Khi sửa lượng trước thanh toán, đối chiếu lại giá, KM-4, phần giữ và phiên thanh toán, rồi để khách xác nhận tiền mới.
- [ ] Khi trả một phần sau mua, dùng tiền ròng đơn vị đã chốt, trừ phần đã/đang hoàn và không tự tái áp tối thiểu hay khôi phục hạn mức.
- [ ] Thông báo lỗi nêu đúng phạm vi và chỉ gợi ý lượng thỏa toàn bộ điều kiện đã biết, không lộ dữ liệu khách khác.

## Kết luận

Số lượng mua hợp lệ không phải một phép so sánh duy nhất trên một dòng. Đó là kết quả của việc gom đúng đối tượng, dùng đúng đơn vị, xét các chính sách cùng áp dụng và cam kết phần tồn cùng quyền mua tại đúng thời điểm. Khi lượng thay đổi, phải theo đến giá, ưu đãi, phần giữ và quyền hoàn trên từng dòng đơn. Khi khách gửi lại yêu cầu hoặc nhiều người cùng mua lượng cuối, điều kiện phải vẫn đúng ở cấp cam kết, không chỉ đúng trên màn hình giỏ hàng.

## Tài liệu tham khảo

- [Shopify Help Center — Setting up quantity rules and volume pricing in B2B](https://help.shopify.com/en/manual/b2b/catalogs/quantity-pricing): Tra cứu sự khác nhau giữa mức tối thiểu, tối đa, bước số lượng theo biến thể và bậc giá; không mặc nhiên áp dụng cấu hình B2B của Shopify cho mọi nền tảng.
- [Adobe Commerce — Configure Inventory Management product options](https://experienceleague.adobe.com/en/docs/commerce-admin/inventory/configuration/product-options): Đối chiếu các cấu hình số lượng tối thiểu/tối đa trong giỏ, bước mua và lựa chọn cho phép đặt trước để không nhầm giới hạn mua với tồn.
- [commercetools — Reserve stock on Cart](https://docs.commercetools.com/guides/reserve-stock-on-cart): Tham khảo thời hạn giữ tồn và kết quả khi không giữ đủ lượng; đây là mô hình giữ ở giỏ, khác giả định chỉ giữ khi chấp nhận đơn trong ví dụ của bài.

Các nguồn là ví dụ chính thức về năng lực nền tảng; các trần chiến dịch, KM-4 và điều kiện trả hàng trong bài là quy tắc giả định đã công bố riêng, không phải mặc định do những nguồn này áp đặt.
