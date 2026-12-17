# Nghiệm thu đơn trả trước, đơn thu hộ và đơn thanh toán chưa rõ kết quả

> **Trọng tâm bài học:** Nghiệm thu quyền giao hàng, nghĩa vụ phải trả và quyền được hoàn của cùng một đơn qua ba nhánh trả trước, thu hộ và chưa rõ kết quả. **Nguyên tắc cốt lõi:** Chỉ kết luận từ chứng cứ tiền và phần hàng còn hiệu lực; việc gửi lại yêu cầu, hủy đơn hoặc nhận kết quả đến muộn không được làm khách bị thu, giữ hàng hay hoàn tiền hai lần.

## Mục tiêu học tập

- Phân biệt trạng thái đơn, kết quả từng lần thanh toán, chứng cứ thu hộ và đối soát tiền của đối tác.
- Tính nghĩa vụ hiện hành, khoản thu ròng và hạn mức hoàn khi hủy hoặc trả một phần theo giá đã phân bổ.
- Thiết kế tiêu chí bàn giao riêng cho trả trước và thu hộ, kèm bằng chứng về dòng hàng và số lượng.
- Kiểm chứng xử lý yêu cầu lặp, thu thật hai lần, kết quả chưa rõ và thu tiền sau khi đơn hết hạn.
- Lập phiếu nghiệm thu có kết quả tiền, hàng, thông tin khách và lý do đạt, không đạt hoặc chưa đủ bằng chứng.

## 1. Bài toán nghiệm thu: khách có bị thu sai hoặc mất quyền lợi không?

Một đơn hiện chữ “thành công” chưa chứng minh rằng toàn bộ quá trình thu tiền đúng. Khách có thể đã trả tiền nhưng đơn vẫn chờ, đơn thu hộ có thể đã giao nhưng chưa có chứng cứ thu tiền, hoặc yêu cầu thanh toán hết thời gian chờ trong khi bên thu tiền vẫn xử lý. Ngược lại, một thông báo thanh toán có thể đến nhiều lần mà chỉ có một khoản tiền thực tế.

Trong nghiệp vụ thương mại điện tử, nghiệm thu ba loại tình huống này phải trả lời được đồng thời:

- Đơn nào và dòng hàng nào đã được chấp nhận, với số lượng và giá phải trả nào?
- Bằng chứng nào xác nhận khách đã trả, chưa trả hoặc chưa thể kết luận?
- Hệ thống được phép giữ hàng, giao hàng, hủy hay hoàn tiền ở thời điểm đó không?
- Nếu khách gửi lại yêu cầu hoặc kết quả đến muộn, có phát sinh đơn, lần thu, lần giữ hàng hoặc khoản hoàn ngoài ý muốn không?
- Khách còn phải trả bao nhiêu, được hoàn bao nhiêu và nhận thông báo gì?

Bài này dùng góc nhìn nghiệm thu nghiệp vụ. Không thiết kế cổng thanh toán, giao thức ngân hàng hay hệ thống vận chuyển. Chỉ xem xét chúng tại những điểm làm thay đổi trạng thái đơn, số tiền phải trả, quyền giữ hàng và quyền được hoàn của khách.

### Tình huống xuyên suốt

Cửa hàng giả định **An Nhiên** bán hàng có sẵn, cho phép trả trước hoặc thu hộ khi giao hàng. Bài học tự quy định chính sách để người học có kết quả đối chiếu cụ thể. Đây không phải quy định chung của mọi cửa hàng hay mọi đơn vị thanh toán.

Mục tiêu cuối cùng là xây dựng được bộ nghiệm thu cho cùng một đơn hàng qua ba nhánh độc lập: trả trước có kết quả rõ ràng, thu hộ và chưa rõ kết quả thu tiền.

## 2. Chốt chính sách trước khi viết kết quả mong đợi

Không thể nghiệm thu “đúng số tiền” nếu chưa biết chính sách giá, ưu đãi và vận chuyển. Với cửa hàng An Nhiên, áp dụng các quy ước sau:

| Nội dung | Quy ước dùng trong bài |
|---|---|
| Tiền tệ | VND; mọi số tiền trong ví dụ là số nguyên đồng |
| Giá | Giá chốt tại thời điểm đơn được chấp nhận; ví dụ không phát sinh khoản thuế hay phụ phí nào khác |
| Ưu đãi | Giảm 100.000 đồng cho hàng hóa khi giỏ hợp lệ đạt 1.000.000 đồng; phí giao không được giảm |
| Phân bổ ưu đãi | Theo tỷ trọng giá hàng trước giảm; lưu đến từng đơn vị hàng để xử lý trả một phần |
| Sau khi chốt đơn | Không định giá lại hàng còn giữ và không thu hồi ưu đãi đã phân bổ chỉ vì hủy hoặc trả một phần theo chính sách của bài |
| Phí giao | 30.000 đồng cho một lần giao; hủy toàn bộ trước bàn giao vận chuyển thì phí bằng 0; giao được ít nhất một sản phẩm thì giữ phí 30.000 đồng |
| Trả trước | Chỉ cho bàn giao vận chuyển khi số tiền phải trả hiện hành đã được xác nhận thu đủ và hàng vẫn đủ điều kiện giao |
| Thu hộ | Cho bàn giao khi đơn đủ điều kiện thu hộ và số phải thu đã được đơn vị giao hàng xác nhận; chưa thu tiền không đồng nghĩa đơn thất bại |
| Hạn giữ hàng chờ trả trước | 15 phút kể từ lúc chấp nhận đơn; không tự kéo dài chỉ vì khách nhấn lại nút thanh toán |
| Chưa rõ kết quả | Không tự coi là thất bại, không tự tạo lần thu mới; tra soát theo cùng giao dịch và tạm chặn bàn giao trả trước |
| Hết hạn khi chưa rõ kết quả | Nếu chưa có bằng chứng thu thành công, cho hủy đơn và nhả hàng đúng một lần; kết quả thu thành công đến muộn được xử lý hoàn, không hồi sinh đơn |
| Đổi phương thức | Không cho chuyển từ một lần trả trước chưa rõ kết quả sang thu hộ cho đến khi giao dịch cũ được xác định không thu tiền hoặc đã được xử lý theo quyết định riêng có kiểm soát |
| Giao một phần | Chỉ thực hiện khi khách đồng ý và đối tác giao hàng xác nhận số tiền phải thu mới; nếu chưa xác nhận thì giữ kiện, không giao theo số thu cũ |
| Tiền thu hộ đã thu | Ghi nhận nghĩa vụ khách đã thanh toán khi có chứng cứ thu hợp lệ; không đợi đối tác chuyển tiền về cửa hàng |
| Hoàn tiền | Mỗi khoản hoàn có lý do, số tiền và trạng thái riêng; khoản đang xử lý hoặc chưa rõ kết quả phải được giữ chỗ trong hạn mức hoàn |

Mỗi dự án có thể chọn chính sách khác, chẳng hạn thu hồi ưu đãi khi trả hàng làm đơn xuống dưới ngưỡng. Khi đó phải chốt rõ cách tính trước và thông báo cho khách; không lấy kết quả số học của bài này áp dụng nguyên xi.

**Ranh giới quan trọng:** chính sách hết hạn đơn là quyết định về hàng và khả năng phục vụ, không phải bằng chứng giao dịch thanh toán đã thất bại. Một đơn đã hủy vẫn có thể cần tiếp nhận kết quả thu tiền đến muộn để bảo vệ quyền được hoàn của khách.

## 3. Một đơn hàng cần nhiều trạng thái độc lập

### 3.1. Tách các chiều để tránh một nhãn che mất sai sót

| Chiều theo dõi | Ví dụ trạng thái | Ý nghĩa nghiệm thu |
|---|---|---|
| Đơn hàng | Chờ trả trước, đã chấp nhận thu hộ, đang thực hiện, đã hủy, hoàn tất | Cửa hàng còn cam kết thực hiện phần nào của đơn? |
| Lần thanh toán | Chưa gửi, đang xử lý, thành công, thất bại xác định, chưa rõ kết quả | Lần thử cụ thể đã tạo ra khoản thu hay chưa? |
| Số tiền khách đã trả | Chưa trả, trả thiếu, trả đủ, trả thừa | Kết luận từ các khoản thu thực tế và nghĩa vụ hiện hành, không chỉ từ tên trạng thái |
| Tồn kho | Đã giữ, đã tiêu thụ quyền giữ để xuất, đã nhả | Số lượng nào còn khả dụng cho khách khác? |
| Giao nhận | Chưa bàn giao, đã bàn giao, giao một phần, đã giao, trả về | Hàng nào thực sự đến khách hoặc trở lại kho? |
| Thu hộ | Chưa thu, đã thu, chênh lệch cần xử lý | Khách đã đưa bao nhiêu tiền cho người thu hộ? |
| Đối soát thu hộ | Chưa đến kỳ chuyển, đã chuyển đủ, chuyển thiếu, tranh chấp | Cửa hàng đã nhận tiền từ đối tác chưa? |
| Hoàn tiền | Chưa yêu cầu, đã dành hạn mức, đang xử lý, thành công, thất bại xác định, chưa rõ kết quả | Quyền được hoàn đã thực hiện đến đâu? |

“Giao thành công” không tự chứng minh “thu hộ đủ tiền”. “Đối tác chưa chuyển tiền về” không tự chứng minh “khách chưa trả”. “Đã cho phép thanh toán” cũng không nhất thiết là “đã thu tiền”: nếu phương thức có bước cho phép thu và bước thu thực tế riêng, phải nghiệm thu theo bằng chứng của đúng bước.

### 3.2. Ba cửa kiểm soát nghiệp vụ

1. **Cửa chấp nhận đơn:** giỏ hợp lệ, giá và ưu đãi được chốt, quyền giữ hàng được cấp và không bị cấp trùng cho một ý định đặt hàng.
2. **Cửa bàn giao hàng:** trả trước phải xác nhận thu đủ; thu hộ phải có số phải thu đã được xác nhận. Cả hai đều phải kiểm tra phần hàng còn được phép giao.
3. **Cửa đóng nghĩa vụ tiền:** khoản thu, giảm nghĩa vụ, hoàn tiền và chênh lệch đều có thể đối chiếu. Không đóng bằng việc đổi nhãn hiển thị trong khi khoản tiền chưa rõ kết quả vẫn bị bỏ quên.

Ví dụ hợp lệ: đơn thu hộ đã giao và khách đã trả đủ, nhưng đối soát chuyển tiền của đối tác còn mở. Đơn hoàn tất với khách không có nghĩa nghiệp vụ công nợ đối tác cũng đã hoàn tất.

### 3.3. Sơ đồ quyết định cần quan sát khi nghiệm thu

```mermaid
flowchart TD
    A["Đơn được chấp nhận với giá và quyền giữ hợp lệ"] --> B{"Phương thức đang có hiệu lực?"}
    B -->|Trả trước| C{"Có chứng cứ kết quả thu hợp lệ?"}
    C -->|Chưa rõ| D["Chặn giao và thu lại; tra cứu cùng lần thanh toán"]
    D --> E{"Đơn còn hiệu lực khi có kết quả?"}
    E -->|Không và đã thu| F["Giữ đơn hủy; ghi nhận thu và quyền hoàn"]
    E -->|Có| C
    C -->|Không thu xác định| G["Chỉ cho thử lại nếu đơn và quyền giữ còn hiệu lực"]
    C -->|Đã thu| H["Ghi khoản thu một lần; tính đủ, thiếu hoặc thừa"]
    H --> I{"Đủ tiền và phần hàng vẫn được phép giao?"}
    I -->|Không| J["Chặn giao; xử lý thiếu tiền, hoàn dư hoặc quyền hàng"]
    I -->|Có| K["Bàn giao đúng số lượng; không xuất và nhả cùng quyền giữ"]
    B -->|Thu hộ| L{"Đối tác đã xác nhận số phải thu hiện hành?"}
    L -->|Chưa| M["Giữ kiện; không dùng lệnh thu cũ"]
    L -->|Rồi và hàng hợp lệ| K
    K --> N["Theo dõi giao nhận, chứng cứ khách trả và đối soát riêng"]
    N --> O["Đối chiếu nghĩa vụ, khoản thu, khoản hoàn và thông tin khách"]
    F --> O
```

Nhánh “đã thu” không mặc nhiên đi tới giao hàng: tiền có thể đến sau hủy hoặc phần hàng đã không còn được phép giao. Nhánh thu hộ không đòi khoản trả trước, nhưng vẫn đòi đúng lệnh thu và quyền hàng. Sơ đồ chỉ mô tả kết quả nghiệp vụ cần kiểm tra, không thay thế cơ chế phối hợp quyết định trên hệ thống.

## 4. Bộ số liệu gốc và cách xác định quyền lợi theo dòng hàng

### 4.1. Giỏ được chấp nhận

| Dòng | Sản phẩm | Số lượng | Đơn giá | Thành tiền trước giảm | Giảm được phân bổ | Hàng phải trả |
|---|---|---:|---:|---:|---:|---:|
| L1 | Bình giữ nhiệt A | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2 | Túi giữ nhiệt B | 1 | 400.000 | 400.000 | 40.000 | 360.000 |
| Tổng hàng | | 3 | | 1.000.000 | 100.000 | 900.000 |
| Phí giao | | | | | | 30.000 |
| **Tổng phải trả ban đầu** | | | | | | **930.000** |

Mỗi đơn vị A mang 30.000 đồng giảm giá nên giá trị hàng được hoàn cho một A đủ điều kiện là **270.000 đồng**. Một B là **360.000 đồng**. Không lấy 300.000 đồng giá niêm yết để hoàn cho A, vì khách không trả số đó cho phần hàng này.

Trong ví dụ, phân bổ chia hết nên không có chênh lệch làm tròn. Với dữ liệu khác, tiêu chí nghiệm thu phải quy định cách phân bổ đồng dư và xác nhận tổng giảm từng đơn vị đúng bằng tổng giảm của đơn. Nếu hoàn hai lần cho hai đơn vị cùng dòng, tổng hoàn không được vượt phần khách đã trả cho dòng đó.

### 4.2. Phân biệt giảm nghĩa vụ và trả lại tiền

Khi cửa hàng chấp nhận hủy một A trước khi giao, nghĩa vụ hàng giảm 270.000 đồng, còn:

```text
Một A còn giữ:             270.000
Một B còn giữ:             360.000
Phí giao còn áp dụng:       30.000
Nghĩa vụ sau thay đổi:     660.000 đồng
```

Nếu chưa thu tiền, đây là điều chỉnh số phải thu xuống 660.000 đồng, không phải một khoản hoàn 270.000 đồng. Nếu đã thu đủ 930.000 đồng thì phát sinh quyền được hoàn 270.000 đồng. Nếu kết quả thu chưa rõ, ghi nhận nghĩa vụ mới nhưng chưa được kết luận “không cần hoàn” hay lập lại một lần thu khác.

Không cộng các nhánh ví dụ trong bài thành lịch sử của một đơn. Trừ khi được nói rõ là diễn biến liên tiếp, mỗi nhánh bắt đầu từ bản chốt 930.000 đồng này.

### 4.3. Các đại lượng để kiểm tra hạn mức

Đặt:

- **D:** nghĩa vụ phải trả hiện hành sau những thay đổi đã được chấp nhận, gồm phí còn áp dụng.
- **C:** tổng tiền thực tế xác nhận đã thu từ khách, kể cả tiền thu hộ có chứng cứ hợp lệ.
- **F:** tổng tiền đã xác nhận hoàn thành công cho khách.
- **P:** tổng tiền đang được dành cho các khoản hoàn còn xử lý hoặc chưa rõ kết quả; không bao gồm khoản đã tính trong F.

```text
Khách đã trả ròng       = C − F
Còn phải thu theo số đã biết = max(0, D − (C − F))
Quyền hoàn còn lại      = max(0, C − F − D)
Có thể lập khoản hoàn mới = max(0, C − F − D − P)
```

Các công thức tính **quyền lợi tiền**, không thay thế bằng chứng hoặc chính sách chấp nhận trả hàng. Chỉ giảm D khi yêu cầu thay đổi đủ điều kiện và đã được chấp nhận. Khi còn khoản thu chưa rõ kết quả, “còn phải thu theo số đã biết” chưa đủ để cho phép thu lại: phải giải quyết sự chưa chắc chắn để tránh thu trùng.

Ví dụ sau khi trả một A đã được chấp nhận: D = 660.000, C = 930.000, F = 0, P = 270.000. Quyền hoàn còn lại là 270.000 nhưng có thể lập khoản hoàn mới bằng 0. Nếu khoản hoàn đó thành công, F = 270.000 và P = 0, quyền hoàn còn lại cũng bằng 0. Không cộng khoản đang chờ vào F rồi lại giữ trong P.

## 5. Chứng cứ nào đủ để kết luận đã thu tiền?

### 5.1. Không dựa vào màn hình khách quay lại

Một trang quay lại có chữ “thanh toán thành công”, ảnh chụp chuyển khoản hoặc thông báo do khách tự cung cấp là thông tin hỗ trợ tra cứu. Trong chính sách của bài, chúng chưa đủ để mở cửa bàn giao trả trước. Kết luận thu thành công cần chứng cứ từ nguồn thu tiền được cửa hàng chấp nhận và liên kết được với đúng giao dịch.

Bộ chứng cứ cần đủ để kiểm tra:

- Mã đơn và mã lần thanh toán, tránh gán tiền của đơn khác.
- Định danh giao dịch thực tế, tránh ghi nhận nhiều lần cùng một khoản tiền.
- Số tiền, tiền tệ và bên nhận tiền tương ứng.
- Kết quả là thu thực tế, không chỉ tiếp nhận yêu cầu hoặc cho phép thu.
- Phiên bản số phải trả của đơn mà lần thanh toán dùng để thu.
- Thời điểm sự kiện thực tế và thời điểm cửa hàng nhận được kết quả, phục vụ tình huống đến muộn.

Không gán thành công cho đơn 930.000 đồng chỉ vì nhận được thông báo thu 900.000 đồng. Khoản 900.000 đồng có thật vẫn phải được lưu để xử lý, nhưng đơn đang trả thiếu và chưa được bàn giao theo chính sách trả trước của bài.

### 5.2. Ba kết luận khác nhau

| Kết luận | Điều đã biết | Hành vi được chấp nhận |
|---|---|---|
| Thành công xác định | Có bằng chứng thu thực tế hợp lệ | Ghi nhận một khoản thu; đánh giá đủ tiền và điều kiện giao |
| Thất bại xác định | Có bằng chứng đủ tin cậy rằng lần này không thu tiền | Có thể cho thử lại theo chính sách nếu đơn và quyền giữ hàng còn hiệu lực |
| Chưa rõ kết quả | Chưa nhận được kết quả, kết nối bị gián đoạn hoặc dữ liệu mâu thuẫn chưa được xử lý | Không tự thu lại; tiếp tục tra soát, giữ hoặc hủy đơn theo chính sách riêng |

Một thời gian chờ kết thúc chỉ chứng minh phía đang chờ chưa có câu trả lời. Nó không chứng minh tiền chưa bị thu. Tương tự, không được để một thông báo “thất bại” đến sau ghi đè khoản thu đã xác nhận mà không kiểm tra cùng giao dịch và bản chất của sự kiện.

### 5.3. Khi chứng cứ mâu thuẫn

Giữ dấu vết cả hai nguồn và đưa vào diện xử lý chênh lệch. Nếu chưa xác định được kết quả tiền thực tế, tạm chặn các hành động có thể làm khách bị thu thêm hoặc mất hàng. Nhân viên cần thấy đúng câu hỏi đang mở, chẳng hạn “đã có thông báo thu 930.000 nhưng chưa khớp mã đơn”, thay vì một nhãn “lỗi” không thể hành động.

## 6. Nghiệm thu nhánh trả trước

### 6.1. Luồng thuận

1. Khách gửi giỏ hợp lệ. Cửa hàng chấp nhận đúng một đơn, chốt tổng 930.000 đồng và giữ 2 A, 1 B trong 15 phút.
2. Một lần thanh toán 930.000 đồng được tạo gắn với đơn và bản chốt này.
3. Khi chưa có kết quả xác định, đơn chưa được bàn giao. Khách thấy trạng thái đang xác nhận, không bị hướng sang thanh toán lần nữa.
4. Chứng cứ thu thực tế 930.000 đồng hợp lệ được tiếp nhận. C = 930.000, D = 930.000, khách trả đủ.
5. Nếu đơn vẫn hiệu lực và hàng vẫn đủ điều kiện giao, cửa bàn giao được mở. Quyền giữ chuyển sang thực hiện xuất hàng, không vừa xuất vừa nhả lại số hàng đó cho người khác.
6. Thông báo kết quả hoặc yêu cầu tra soát lặp lại không làm tăng C, không tạo lần giữ hàng mới và không lặp quyền dùng ưu đãi.

Chỉ bước 4 chưa đủ để nói hàng đã giao. Ngược lại, việc đã đóng gói cũng không thay thế bước 4.

### 6.2. Thu thiếu, thu thừa và số phải trả đã thay đổi

- **Thu thiếu:** xác nhận thực thu 900.000 đồng cho nghĩa vụ 930.000 đồng. Còn 30.000 đồng theo số đã biết; chặn giao. Nếu cho phép thanh toán bổ sung thì phải có chính sách và giao dịch riêng rõ ràng, không tự coi khoản đầu là thất bại để thu lại cả 930.000 đồng.
- **Thu thừa:** xác nhận thực thu 1.000.000 đồng cho nghĩa vụ 930.000 đồng. Ghi nhận đúng 1.000.000 đã thu và quyền hoàn thừa 70.000 đồng. Không “sửa” C xuống 930.000 để số liệu nhìn khớp.
- **Thu theo bản cũ:** trước khi có kết quả, khách hủy một A hợp lệ làm D còn 660.000 đồng; kết quả thu 930.000 đồng đến khi đơn còn hiệu lực. C = 930.000, phát sinh quyền hoàn 270.000 đồng. Không đòi thêm 660.000 và không coi đơn trả thiếu chỉ vì mã số tiền thuộc bản cũ.

Việc có thể tiếp tục giao phần còn lại phụ thuộc đơn đó có giữ hàng và còn hiệu lực hay không. Hoàn tiền dư và cho phép giao là hai quyết định cần kiểm tra riêng.

### 6.3. Hủy sau khi đã thu

Với nhánh độc lập đã thu đủ 930.000 đồng nhưng chưa bàn giao, khách hủy toàn bộ theo chính sách. D trở thành 0 vì không giữ phí giao. Quyền hoàn là 930.000 đồng, không phải chỉ 900.000 đồng tiền hàng. Nhả quyền giữ một lần; chuyển đơn sang đã hủy và theo dõi hoàn riêng cho đến khi có kết quả xác định.

Nếu hoàn chưa xong, giao diện không được nói “đã nhận lại tiền”. Thông tin đúng là đơn đã hủy và khoản hoàn 930.000 đồng đang xử lý, kèm kênh tra cứu và mốc cập nhật đã được cửa hàng cam kết.

## 7. Nghiệm thu nhánh thu hộ khi giao hàng

### 7.1. Chưa thu tiền là trạng thái bình thường trước khi giao

Một đơn thu hộ hợp lệ có thể được bàn giao với C = 0. Điều cần chứng minh không phải “đã trả đủ”, mà là:

- Khách, địa chỉ, mặt hàng và tổng thu hộ đủ điều kiện của chính sách.
- Quyền giữ hàng đang hợp lệ.
- Kiện giao tham chiếu đúng đơn và số thu hộ **930.000 đồng**.
- Đơn vị giao hàng đã xác nhận số phải thu hiện hành trước khi nhận kiện.
- Thông tin khách nhìn thấy cùng một số tiền, không có phí khác chưa được chấp nhận.

Dấu hiệu cần chặn là “đơn thu hộ chưa xác nhận số phải thu”, không phải “đơn chưa có giao dịch trả trước”.

### 7.2. Giao hàng và thu tiền là hai bằng chứng

Giả sử đối tác thông báo đã giao đủ hàng nhưng thiếu thông tin thu tiền. Ghi nhận sự kiện giao hàng nếu hợp lệ, song chưa tự đặt C = 930.000. Cần xác minh chứng cứ thu hộ. Không gửi ngay yêu cầu khách trả lại toàn bộ, vì có khả năng khách đã trả nhưng thông tin chưa đến.

Khi chứng cứ xác nhận đã thu 930.000 đồng xuất hiện, nghĩa vụ khách đã được thanh toán đủ dù đối tác chưa chuyển khoản về cửa hàng. Nếu đối tác chuyển 910.000 đồng và giữ 20.000 đồng phí dịch vụ được thỏa thuận, thì:

```text
Khách đã trả:                 930.000
Phí dịch vụ đối tác:            20.000
Cửa hàng nhận qua đối soát:    910.000 đồng
```

Không biến 20.000 đồng phí đối tác thành khoản khách còn nợ. Nếu khoản khấu trừ không đúng thỏa thuận, mở chênh lệch với đối tác, không tự thu thêm khách.

### 7.3. Giao một phần được phép

Trong nhánh độc lập, B không giao được, khách đồng ý chỉ nhận hai A, và cửa hàng chấp nhận điều chỉnh. Không thu hồi ưu đãi đã phân bổ; có hàng được giao nên phí vẫn 30.000 đồng:

```text
Hai A:                       540.000
B đã bỏ khỏi nghĩa vụ:              0
Phí giao:                     30.000
Số phải thu mới:              570.000 đồng
```

Trước khi giao, đơn vị giao hàng phải xác nhận số thu mới 570.000 đồng. Nếu hệ thống đã đổi D xuống 570.000 nhưng phía giao hàng vẫn cầm lệnh thu 930.000, đó là trạng thái **chưa đủ điều kiện giao**, không phải đã nghiệm thu xong.

Sau khi có chứng cứ đã thu 570.000, C = D = 570.000. Nếu chứng cứ cho thấy thực tế vẫn thu 930.000 thì phải ghi C = 930.000 và xử lý thừa 360.000 đồng. Không yêu cầu đối tác sửa báo cáo thành 570.000 trong khi khách đã đưa 930.000.

### 7.4. Khách trả lại hàng sau khi đã trả thu hộ

Tiếp tục đúng nhánh đã nhận hai A và trả 570.000 đồng: nếu sau đó một A được chấp nhận trả, phí giao vẫn giữ 30.000 đồng. D mới = 270.000 + 30.000 = 300.000; quyền hoàn = 570.000 − 300.000 = 270.000 đồng.

Khách được hoàn theo khoản đã trả cho phần hàng đó, không phụ thuộc cửa hàng đã nhận tiền từ đối tác hay chưa. Khi chỉ mới có yêu cầu trả, chưa được chấp nhận theo chính sách, chưa tự giảm D hoặc tuyên bố khoản hoàn đã được duyệt.

## 8. Nghiệm thu nhánh chưa rõ kết quả thanh toán

### 8.1. Mất phản hồi không đồng nghĩa được trả lại từ đầu

Khách xác nhận trả 930.000 đồng. Kết nối gián đoạn trước khi cửa hàng biết kết quả. Tại thời điểm đó:

- Đơn và lần thanh toán cũ vẫn có định danh để tra cứu.
- Kết quả lần thanh toán là chưa rõ, không bị đổi thành thất bại chỉ vì hết thời gian chờ trên màn hình.
- C chưa tăng nếu chưa có chứng cứ xác định, nhưng cũng không suy ra chắc chắn chưa thu.
- Khách được xem lại cùng đơn, không tạo một đơn mới khi tải lại trang.
- Cửa bàn giao trả trước bị chặn; hành động thu mới và chuyển thu hộ cũng bị chặn theo chính sách bài.
- Việc tra soát có người hoặc bộ phận chịu trách nhiệm và thời điểm cập nhật tiếp theo. Không để trạng thái chờ trở thành nơi cất lỗi vô thời hạn.

Nội dung phù hợp với khách: “Đang xác nhận kết quả thanh toán 930.000 đồng cho đơn này. Bạn chưa cần thanh toán lại. Đơn chưa được bàn giao trong lúc xác nhận.” Chỉ hứa thời hạn xác nhận khi đó là cam kết thực của cửa hàng, không tự gắn thời gian hoàn tiền của mọi ngân hàng.

### 8.2. Có kết quả trước khi hết hạn giữ hàng

Hai nhánh độc lập:

- **Kết quả thành công:** đơn còn hiệu lực, tiền và mã giao dịch khớp. Ghi C = 930.000 đúng một lần, khách trả đủ; kiểm tra hàng để tiếp tục giao.
- **Kết quả không thu tiền xác định:** cho phép thử lại trên cùng đơn nếu quyền giữ còn hiệu lực. Lần thử mới được phân biệt với lần cũ đã kết thúc; không tạo thêm một đơn hay hưởng thêm ưu đãi.

Nếu lần thử cũ chỉ “không tìm thấy tại lần tra cứu này” mà chưa đủ kết luận không thu tiền theo nguồn được chấp nhận, không được tự nâng thành thất bại xác định.

### 8.3. Hết hạn giữ hàng mà chưa có kết quả

Theo chính sách đã chốt:

1. Hết phút thứ 15, nếu vẫn chưa có bằng chứng thu thành công và đơn chưa chuyển sang thực hiện, hủy do quá hạn và nhả quyền giữ đúng một lần.
2. Thông báo đơn đã hủy vì chưa xác nhận được thanh toán; kết quả giao dịch vẫn đang được tra soát. Không khẳng định khách chưa bị trừ tiền.
3. Tiếp tục tiếp nhận kết quả của giao dịch cũ. Không xóa quan hệ giữa giao dịch với đơn đã hủy.
4. Nếu sau đó xác nhận thực thu 930.000 đồng, D của đơn hủy = 0, C = 930.000. Lập hoặc tiếp tục quy trình hoàn tối đa 930.000, có giữ hạn mức để tránh hoàn trùng.
5. Không mở lại đơn, tự giữ lại hàng hay ép khách nhận một đơn thay thế. Nếu khách muốn mua lại, đó là một ý định đặt hàng mới với giá và tồn hiện hành được chấp nhận lại.

### 8.4. Ranh giới hết hạn và thành công xảy ra gần nhau

Nghiệm thu không thể chỉ kiểm tra theo thứ tự màn hình nhận thông báo. Cần chứng minh đơn có một kết quả nghiệp vụ nhất quán:

- Nếu quyết định tiếp tục thực hiện đã thắng khi đơn và quyền giữ còn hiệu lực: chỉ một quyền xuất cho đơn đó, không đồng thời nhả hàng để bán cho người khác.
- Nếu quyết định hủy và nhả hàng đã có hiệu lực trước: kết quả thu đến sau được xử lý như tiền của đơn đã hủy, không tự khôi phục đơn.

Hai nhánh phải để lại dấu vết quyết định. Không chấp nhận kết cục vừa hủy/nhả hàng vừa cho xuất cùng số lượng, hoặc đã thu nhưng mất dấu nghĩa vụ hoàn.

## 9. Gửi lại yêu cầu, thông báo lặp và hai khoản thu thật

### 9.1. Phân biệt ba hiện tượng

| Hiện tượng | Dấu hiệu nghiệp vụ | Kết quả đúng |
|---|---|---|
| Khách gửi lại cùng ý định đặt hàng | Cùng tham chiếu gửi lại, cùng giỏ và dữ kiện đã chấp nhận | Trả về cùng đơn; không giữ thêm hàng hoặc dùng ưu đãi lần nữa |
| Nguồn thu gửi lại cùng kết quả | Cùng định danh giao dịch thực tế, cùng khoản thu | C chỉ tăng một lần; giữ lịch sử nhận kết quả mà không tạo khoản tiền mới |
| Có hai khoản thu thực tế khác nhau | Hai định danh thu độc lập và đủ chứng cứ tiền thực | Ghi nhận cả hai; kiểm tra trả thừa và hoàn phần dư, không che khoản thứ hai dưới nhãn “thông báo lặp” |

Nếu khách cố ý mua thêm và xác nhận một ý định mới, đó không phải yêu cầu lặp. Hệ thống cần phân biệt được trường hợp này, không chặn mọi giao dịch chỉ vì cùng khách và cùng mặt hàng.

### 9.2. Ví dụ hai khoản thu thật

Đơn D = 930.000 đồng có hai khoản thực thu hợp lệ, mỗi khoản 930.000 đồng. C = 1.860.000, không phải 930.000. Quyền hoàn dư = 930.000 đồng nếu chưa có F và P. Chỉ một đơn và một lượng hàng được thực hiện; số tiền trả thừa không tự biến thành đơn thứ hai.

Sau khi lập khoản hoàn 930.000 đồng, P = 930.000 nên không được lập khoản hoàn mới cho cùng phần dư. Nếu khoản hoàn chưa rõ kết quả, phải tra soát chính khoản đó. Chỉ bỏ giữ hạn mức khi có bằng chứng thất bại xác định hoặc quyết định nghiệp vụ được kiểm soát chứng minh không còn nguy cơ khách nhận trùng tiền.

### 9.3. Gửi lại nhưng nội dung thay đổi

Nếu tham chiếu gửi lại giống nhau nhưng số lượng hoặc số phải trả khác bản đã chấp nhận, không âm thầm thay thế đơn cũ và không tự tạo lần thu mới. Phải cho khách thấy dữ kiện không còn khớp, yêu cầu xác nhận thay đổi như một thao tác nghiệp vụ riêng. Tiêu chí kiểm tra là bản chốt, quyền giữ và khoản thu vẫn liên kết đúng, không phải chỉ “không báo lỗi”.

## 10. Nhiều người cùng mua sản phẩm cuối

Thanh toán không tạo thêm hàng. Dùng tình huống độc lập: tồn khả dụng chỉ còn **một A**, chưa có ai giữ. Hai khách gửi hai ý định đặt hàng khác nhau gần như cùng lúc.

Nghiệm thu cần chứng minh:

1. Chỉ một đơn được cấp quyền giữ một A; tổng quyền giữ hợp lệ không vượt một.
2. Khách không được cấp hàng không nhận thông báo chắc chắn mua thành công và không được mở một lần thu tiền mới cho đơn không còn đủ điều kiện.
3. Nếu một khoản thu đã thực sự phát sinh trong tình huống cạnh tranh nhưng đơn không được thực hiện, khoản tiền không bị bỏ mất: ghi nhận và xử lý hoàn theo D của nhánh không thực hiện.
4. Gửi lại yêu cầu của người thắng không giữ thêm một A. Gửi lại yêu cầu của người thua không làm tồn âm.
5. Nếu đơn thắng hết hạn và nhả hàng, một khách khác có thể được cấp quyền giữ mới. Kết quả thu muộn của đơn đã hủy không được giành lại sản phẩm từ người giữ mới.

Trọng tâm là kết quả kinh doanh có thể quan sát và đối chiếu. Không cần người học chọn công nghệ khóa dữ liệu để chứng minh tiêu chí này.

## 11. Bộ tiêu chí nghiệm thu cho ba nhánh

Mỗi ca phải kiểm tra cả tiền, hàng, trạng thái và thông tin cho khách. “Hiển thị thành công” một mình không phải kết quả đủ. Các ca dưới đây độc lập trừ khi ghi rõ tiếp nối.

| Mã | Điều kiện và hành động | Kết quả quan sát bắt buộc |
|---|---|---|
| NT01 | Giỏ gốc hợp lệ được chấp nhận | Một đơn 930.000; L1 ròng 540.000, L2 ròng 360.000, giao 30.000; giữ đúng 2 A, 1 B |
| NT02 | Gửi lại cùng ý định đặt hàng gốc ba lần | Cùng một đơn; một lần cấp quyền giữ; một quyền sử dụng ưu đãi theo chính sách, không phải ba |
| NT03 | Cùng tham chiếu gửi lại nhưng sửa số lượng | Không ghi đè bản đã chấp nhận; không tự thu lại; người dùng nhận hướng xử lý thay đổi rõ ràng |
| NT04 | Trả trước thu thực tế đủ 930.000 khi đơn còn hiệu lực | C = D = 930.000; được xét bàn giao; không coi hàng đã giao chỉ từ kết quả thu |
| NT05 | Chỉ có kết quả cho phép thu, chưa thu thực tế | Không coi đã trả đủ; cửa bàn giao trả trước vẫn đóng |
| NT06 | Có trang quay lại “thành công” nhưng chưa có chứng cứ thu hợp lệ | Không tăng C chỉ từ trang quay lại; khách được hướng xem trạng thái xác nhận |
| NT07 | Thực thu 900.000 cho đơn D = 930.000 | Ghi nhận C = 900.000; thiếu 30.000; chưa giao; không thu lại nguyên 930.000 dưới danh nghĩa lần cũ thất bại |
| NT08 | Thực thu 1.000.000 cho đơn D = 930.000 | Ghi đủ C = 1.000.000; quyền hoàn dư 70.000; không giấu chênh lệch |
| NT09 | Kết quả một khoản thu 930.000 được gửi lại nhiều lần | C vẫn 930.000; không thêm đơn, quyền giữ, ưu đãi hoặc thông báo thu mới sai nghĩa |
| NT10 | Hai khoản thu thật khác nhau cùng về một đơn 930.000 | C = 1.860.000; quyền hoàn dư 930.000; chỉ thực hiện một đơn |
| NT11 | Đã thu đủ, chấp nhận hủy toàn bộ trước bàn giao | D = 0; nhả quyền giữ một lần; quyền hoàn 930.000 gồm phí giao; đơn hủy và hoàn theo dõi riêng |
| NT12 | Nhánh độc lập đã thu đủ, chấp nhận bỏ một A nhưng vẫn giao phần còn lại | D = 660.000; quyền hoàn 270.000; phần còn lại đúng một A và một B |
| NT13 | NT12 đã có khoản hoàn 270.000 đang xử lý, gửi lại yêu cầu hoàn | Không lập khoản hoàn mới; P = 270.000; khách thấy đang xử lý, chưa phải đã hoàn thành |
| NT14 | Khoản hoàn NT13 mất phản hồi, yêu cầu thử hoàn lại | Giữ hạn mức P cho khoản chưa rõ; tra soát khoản cũ; không trả trùng |
| NT15 | Đơn thu hộ gốc chưa thu, đối tác xác nhận thu 930.000 | Có thể bàn giao nếu các điều kiện hàng khác đạt; không đòi có thanh toán trả trước |
| NT16 | Thu hộ báo giao đủ nhưng chưa có bằng chứng đã thu | Ghi nhận giao nhận riêng; chưa kết luận C = 930.000; không tự nhắc khách trả lại tiền |
| NT17 | Có chứng cứ thu hộ 930.000, đối tác chưa chuyển về | Khách trả đủ; công nợ đối tác còn mở; không hiển thị khách còn nợ |
| NT18 | NT17 đối soát chuyển 910.000, phí đúng thỏa thuận 20.000 | C của khách vẫn 930.000; phí và tiền đối tác chuyển tách riêng |
| NT19 | Thu hộ chỉ giao hai A; khách đồng ý, đối tác xác nhận điều chỉnh | D và lệnh thu cùng bằng 570.000; B không được coi là đã giao |
| NT20 | Nhánh chỉ giao hai A nhưng đối tác chưa xác nhận giảm số thu | Chặn giao; không phát kiện với lệnh thu cũ 930.000 |
| NT21 | NT19 thực tế vẫn thu 930.000 | Ghi C = 930.000, D = 570.000; quyền hoàn 360.000; không sửa số thực thu để khớp lệnh |
| NT22 | Nhánh chỉ nhận hai A, thu đúng 570.000, sau đó chấp nhận trả một A | D = 300.000, quyền hoàn 270.000; không hoàn phí giao theo chính sách bài |
| NT23 | Lần trả trước mất phản hồi, khách nhấn lại và xin chuyển thu hộ | Cùng đơn/lần tra cứu; chưa kết luận thất bại; chặn thu mới và chuyển thu hộ khi kết quả cũ còn mở |
| NT24 | Tra soát xác nhận không thu tiền khi đơn còn quyền giữ | Cho phép lần thử mới trên cùng đơn; không nhân đôi giữ hàng hoặc ưu đãi |
| NT25 | Hết 15 phút vẫn chưa rõ, đơn bị hủy; sau đó xác nhận thu 930.000 | D = 0, C = 930.000; hoàn theo hạn mức; không hồi sinh đơn hoặc lấy lại hàng đã nhả |
| NT26 | Thu thành công và hết hạn được xử lý gần nhau | Chỉ một kết cục thực hiện hoặc hủy có dấu vết; không vừa xuất vừa nhả cùng hàng |
| NT27 | Hai khách cùng tranh một A cuối; người thắng gửi lại yêu cầu | Tối đa một quyền giữ A; yêu cầu lặp không thêm quyền; bên không thực hiện không mất dấu tiền đã thực thu nếu có |
| NT28 | Đơn đã chốt, giá bán hiện hành thay đổi rồi khách trả một A | Quyền hoàn theo giá ròng 270.000 của đơn đã chốt, không theo giá mới hoặc giá niêm yết 300.000 |
| NT29 | Thông báo thu khớp số tiền nhưng sai đơn hoặc tiền tệ | Không ghi đơn này trả đủ; giữ chứng cứ để xử lý khoản thu chưa khớp, không làm mất tiền thực |
| NT30 | Đã xác nhận thu, sau đó nhận thông báo cũ “thất bại” | Không xóa khoản thu hợp lệ bằng thứ tự thông báo đến; tra cứu bản chất sự kiện và xử lý mâu thuẫn nếu cần |

### Viết chi tiết một ca theo điều kiện, hành động, kết quả

**NT25 — Thu thành công đến sau hủy vì hết hạn:**

- **Cho trước:** đơn trả trước 930.000 đồng; một lần thanh toán chưa rõ kết quả; chưa bàn giao; hết thời hạn giữ hàng; chưa có khoản hoàn nào.
- **Khi:** quyết định hủy quá hạn có hiệu lực, hàng được nhả, rồi nhận chứng cứ hợp lệ xác nhận lần thanh toán cũ đã thu 930.000 đồng.
- **Thì:** đơn vẫn hủy; không giữ lại hay xuất hàng; D = 0, C = 930.000, F = 0; quyền hoàn 930.000; khi khoản hoàn được dành hạn mức thì P = 930.000; gửi lại cùng kết quả thu không làm tăng C hoặc tạo thêm khoản hoàn.
- **Thông tin khách:** đã ghi nhận thu tiền cho đơn bị hủy, khoản hoàn đang được xử lý; không nói đơn được phục hồi và không nói đã hoàn thành khi chưa có xác nhận.
- **Bằng chứng nghiệm thu:** lịch sử hủy/nhả hàng, giao dịch thu gốc, khoản hoàn và liên kết giữa chúng đủ để đối chiếu cùng một nghĩa vụ.

## 12. Chuẩn bị dữ liệu, quan sát và kết luận nghiệm thu

### 12.1. Dữ liệu cần chủ động tạo

Tối thiểu phải có giỏ gốc, giỏ chỉ một A cuối, đơn có khoản thu đủ, khoản thu thiếu/thừa, khoản thu lặp thông báo và hai khoản thu thật. Với thu hộ, cần tách sự kiện giao hàng, sự kiện thu tiền và đợt chuyển tiền của đối tác. Với hoàn tiền, cần có trạng thái đang xử lý, thành công, thất bại xác định và chưa rõ kết quả.

Để kiểm tra kết quả đến muộn, môi trường nghiệm thu phải cho phép người kiểm tra chủ động quyết định khi nào gửi kết quả. Không dùng thao tác nhấn ngẫu nhiên rồi hy vọng tình huống mất phản hồi sẽ xảy ra. Có thể dùng nguồn kết quả giả lập đã thống nhất với đội dự án; dữ liệu và bằng chứng là dữ liệu thử, không yêu cầu khách thật phát sinh thu/hoàn.

### 12.2. Phiếu kết quả một ca

| Trường cần lưu | Mục đích |
|---|---|
| Mã ca và chính sách áp dụng | Chứng minh kết quả mong đợi được chốt theo quy tắc nào |
| Mã đơn, dòng và số lượng | Tránh nghiệm thu đúng số tiền nhưng sai hàng |
| Bản chốt giá/ưu đãi/phí | Tái lập được D tại từng lần thay đổi |
| Mã lần thanh toán và giao dịch thực | Phân biệt gửi lại thông báo với thu hai lần thật |
| C, F, P, D tại các mốc | Chứng minh còn phải thu hoặc được hoàn, không chỉ nhìn nhãn |
| Lịch sử giữ, nhả, xuất | Chứng minh quyền giữ hàng không bị dùng hai lần |
| Sự kiện giao, thu hộ, đối soát | Không gộp nghĩa vụ khách với công nợ đối tác |
| Thông tin khách nhận được | Kiểm tra khách có bị hướng trả lại hoặc hiểu sai đã hoàn tiền không |
| Kết quả thực tế và sai lệch | Xác định đạt, không đạt hoặc chưa đủ bằng chứng |

Không chép thông tin thẻ, mã bảo mật, mật khẩu hoặc dữ liệu cá nhân không cần thiết vào bằng chứng nghiệm thu. Dùng mã tham chiếu và dữ liệu thử đủ để truy vết nghiệp vụ.

### 12.3. Điều kiện kết luận

**Đạt** khi số tiền và số lượng đối chiếu được, mọi hành động bị chặn hoặc cho phép đúng chính sách, tác động lặp không nhân đôi và khách nhận thông tin đúng mức chắc chắn.

**Không đạt** khi có thể thu/hoàn thừa, xuất hàng khi chưa đủ điều kiện, bán trùng quyền giữ, làm mất khoản thu đến muộn hoặc đổ khoản nợ đối tác sang khách.

**Chưa đủ bằng chứng** khi người kiểm tra chỉ có màn hình tổng hợp mà không xác định được giao dịch thực, D/C/F/P hay số lượng giữ. Không đổi thành “đạt có điều kiện” chỉ để đóng ca. Với tình huống chưa rõ kết quả, có thể nghiệm thu việc xử lý trạng thái chưa rõ nếu đã chứng minh đầy đủ hành vi chặn/tra soát/thông báo; không cần giả vờ rằng giao dịch đã có kết luận cuối cùng.

## 13. Ví dụ hoàn chỉnh: nghiệm thu thu muộn và trả lại một phần tiền

### 13.1. Bối cảnh và đầu vào

Đơn mẫu độc lập `AN-NT-012` dùng đúng giỏ và chính sách An Nhiên ở mục 2–4: 2 A ròng 540.000, 1 B ròng 360.000, phí giao 30.000; tổng ban đầu 930.000 đồng. Đơn giữ đủ hàng trong hạn; chưa có thu hoặc hoàn nào khác. Đây là sản phẩm mẫu, không nối tiếp các nhánh NT01–NT30 hoặc bài thực hành.

Khách trả trước qua lần `TT-012` nhưng màn hình mất phản hồi. Khi đơn vẫn còn hiệu lực, khách được chấp nhận hủy 1 A; nghĩa vụ còn 660.000. Trước khi hết hạn giữ, nguồn thu xác nhận giao dịch `TH-012` đã thu theo tổng cũ 930.000. Cửa hàng hoàn phần dư, đồng thời tiếp tục thực hiện đúng 1 A và 1 B.

### 13.2. Sản phẩm đầu ra: phiếu diễn biến và kết quả nghiệm thu

Số tiền đều là VND. Bảng mô tả một chuỗi liên tiếp; `P` dành cho đúng khoản hoàn `HT-012`, không phải tiền đã về khách. Ký hiệu A2, A1, B1 chỉ loại hàng kèm số lượng, không phải mã định danh đơn vị; đơn vị A bị hủy và đơn vị A được giao là hai đơn vị khác nhau.

| Mốc và bằng chứng | D | C | F | P | Kết quả tiền, hàng và thông tin khách |
|---|---:|---:|---:|---:|---|
| M1: đơn được chấp nhận, TT-012 chưa rõ kết quả | 930.000 | 0 | 0 | 0 | Giữ A2, B1 trong hạn; chưa giao, chưa cho thu lại; báo đang xác nhận chứ không báo thất bại |
| M2: hủy A1 được chấp nhận trước giao | 660.000 | 0 | 0 | 0 | Nhả đúng A1; còn quyền A1, B1. Giá ròng còn 270.000 + 360.000, phí 30.000; chưa lập khoản hoàn khi chưa có chứng cứ thu |
| M3: TH-012 xác nhận thu 930.000 khi đơn còn hiệu lực | 660.000 | 930.000 | 0 | 0 | Quyền hoàn 270.000; không thu lại 660.000. Kiểm tra quyền hàng còn lại trước khi cho giao |
| M4: dành hạn mức và gửi HT-012 270.000 | 660.000 | 930.000 | 0 | 270.000 | Hạn mức lập thêm bằng 0; báo hoàn đang xử lý. Phần tiền giữ lại cho nghĩa vụ còn thực hiện là 660.000 |
| M5: kiểm tra hiện hành và bàn giao A1, B1 | 660.000 | 930.000 | 0 | 270.000 | Tiêu thụ đúng quyền giữ còn lại; A1 đã hủy không được xuất. Không cần coi HT-012 đã thành công để giao phần hợp lệ |
| M6: nguồn hoàn xác nhận HT-012 thành công | 660.000 | 930.000 | 270.000 | 0 | Trả ròng 660.000, quyền hoàn còn lại 0; D vẫn là nghĩa vụ của phần đơn đã thực hiện, không tự về 0 vì đã giao |
| M7: TH-012, HT-012 và yêu cầu hủy M2 được gửi lại | 660.000 | 930.000 | 270.000 | 0 | Cùng kết quả cũ; không thêm đơn, hủy, thu, hoàn hoặc quyền giữ |

**Kết luận:** chỉ A1 bị hủy; A1 và B1 còn lại được giao; thu 930.000, hoàn 270.000, giữ lại đúng 660.000. Phiếu nghiệm thu chỉ kết luận đạt khi có tham chiếu chốt giá, quyết định hủy, TH-012, HT-012 và lịch sử quyền hàng khớp với bảng, không chỉ vì màn hình cuối có nhãn “hoàn tất”.

| Mã | Cho trước – Khi | Thì: đầu ra nghiệm thu hoàn chỉnh |
|---|---|---|
| VM1 | M2 đã chấp nhận; TH-012 đến hợp lệ trước hết hạn | C ghi một lần 930.000; D = 660.000; quyền hoàn 270.000; chỉ đánh giá giao A1, B1 còn hiệu lực |
| VM2 | HT-012 còn chưa rõ kết quả; khách gửi lại yêu cầu hoàn | P vẫn 270.000, hạn mức lập mới 0; tra cứu HT-012 và báo đang xử lý, không tạo một khoản 270.000 độc lập |
| VM3 | HT-012 thành công; thông báo thu và hoàn cùng đến lặp | C = 930.000, F = 270.000, P = 0; không tăng tiền hoặc số hàng đã bàn giao |
| VM4 | Nhánh thay thế: đơn đã hủy toàn bộ do hết hạn trước khi TH-012 được xác nhận | D = 0, C = 930.000; quyền hoàn 930.000; không giao hoặc lấy lại hàng đã nhả. P chỉ tăng khi dành hạn mức hoàn của nhánh này |

### 13.3. Ba quyết định thiết kế và nhánh biên

1. **Đối chiếu theo giá ròng của đơn đã chốt:** A1 có giá trị 270.000, không phải 300.000. D giảm đúng 270.000 và ưu đãi phần còn lại được giữ theo chính sách; nhờ đó khoản hoàn không trả lại cả phần khách chưa từng trả.
2. **Tách nghĩa vụ, thực thu và tiến độ hoàn:** thay đổi D không sửa TH-012; P chuyển sang F khi có xác nhận thành công. Cách tách này vừa giữ sự thật thu 930.000 vừa ngăn khoản hoàn đang chờ bị thực hiện lại.
3. **Quyết định tiền không thay thế quyết định hàng:** M3 cho biết đã thu đủ cho phần còn lại, nhưng M5 vẫn phải kiểm tra quyền A1, B1 hiện hành. Tiền đến muộn không có quyền khôi phục một đơn đã hủy và không giành lại tồn của người mua khác.

**Nhánh biên VM4 thay thế M3–M7, không cộng vào chuỗi chính:** sau M2, đơn hết hạn khi chưa xác nhận được thu; cửa hàng hủy toàn bộ và nhả A1, B1 còn lại, nên cả phí giao cũng được bỏ và D = 0. TH-012 sau đó xác nhận 930.000 thì quyền hoàn là toàn bộ 930.000, không phải 270.000. Chỉ tạo/dành hạn mức theo tình trạng hoàn thực tế của nhánh này. Khách nhận thông tin “đơn đã hủy, đã ghi nhận khoản thu và đang xử lý hoàn” khi khoản hoàn thực sự được mở; không được báo đã hoàn thành trước chứng cứ.

## 14. Lỗi thường gặp và cách sửa

1. **Dùng “đã thanh toán” làm trạng thái cho mọi phương thức.** Đơn thu hộ bị chặn vô lý hoặc đơn trả trước được giao quá sớm. Kiểm tra riêng điều kiện bàn giao của từng phương thức.
2. **Hết thời gian chờ là thất bại.** Khách được mời trả lại trong khi khoản cũ có thể đã thu. Kiểm tra bằng tình huống kết quả đến muộn, không chỉ giao dịch thất bại rõ ràng.
3. **Chỉ chống thông báo lặp, bỏ qua yêu cầu đặt hàng lặp.** C không tăng nhưng tồn và ưu đãi vẫn bị dùng hai lần. Đối chiếu cả đơn, giữ hàng và quyền ưu đãi.
4. **Gộp hai khoản thu thật thành một.** Nhìn như không thu trùng nhưng khách mất tiền dư. Dựa vào định danh giao dịch thực thay vì chỉ số tiền và mã đơn.
5. **Thu theo số mới nhưng giao hàng cầm lệnh thu cũ.** Đơn hiển thị đúng 570.000 mà khách vẫn bị thu 930.000. Cần bằng chứng đối tác xác nhận điều chỉnh trước giao.
6. **Hoàn theo giá niêm yết.** Một A được hoàn 300.000 thay vì 270.000. Kiểm tra phân bổ ưu đãi đến đơn vị hàng.
7. **Tự thu hồi ưu đãi mà chưa có chính sách.** Hủy một dòng làm số tiền bất ngờ thay đổi. Chốt quy tắc và số mong đợi trước khi nghiệm thu.
8. **Trừ phí đối tác vào số tiền khách đã trả.** Cửa hàng nhận 910.000 rồi đòi khách thêm 20.000. Tách thu hộ khách và đối soát đối tác.
9. **Hoàn đang xử lý không giữ hạn mức.** Mỗi lần khách nhấn lại sinh một khoản hoàn mới. Theo dõi P riêng và kiểm tra gửi lại yêu cầu.
10. **Đơn đã hủy thì bỏ mọi kết quả thanh toán.** Không giao hàng nhưng cũng không hoàn khoản thu muộn. Đơn hủy vẫn phải truy vết được giao dịch và quyền hoàn.
11. **Thanh toán thành công tự phục hồi đơn hết hạn.** Hàng đã được bán cho khách khác nhưng đơn cũ vẫn xuất. Kiểm tra tranh chấp quyền giữ ở ranh giới thời hạn.
12. **Chỉ kiểm tra luồng thuận.** Không phát hiện sai khi giao một phần, trả một phần hoặc xử lý thông báo trái thứ tự. Phải có ma trận kết quả, thời điểm và tác động lặp.
13. **Ghi “đã hoàn” ngay khi gửi yêu cầu.** Khách tưởng tiền đã về. Tách chấp nhận hoàn, đang xử lý và hoàn thành công.
14. **Đổi dữ liệu thực tế để khớp kỳ vọng.** Sửa thực thu 930.000 xuống 570.000 thay vì xử lý thu thừa. Giữ sự thật tiền thực tế và ghi riêng nghĩa vụ điều chỉnh.

## 15. Bài thực hành

Các bài độc lập. Không chuyển số tiền, quyền giữ hoặc khoản hoàn từ bài trước sang bài sau. Tất cả dùng chính sách An Nhiên ở mục 2.

### Bài 1 — Trả trước, trả một phần và hoàn đang chờ

Một đơn giỏ gốc đã được thu 930.000 đồng và đã giao đủ. Khách trả một A, cửa hàng chấp nhận yêu cầu. Phí giao không hoàn. Một khoản hoàn 270.000 đồng đã được gửi nhưng chưa có kết quả. Khách gửi lại yêu cầu hoàn, sau đó thông báo thu tiền ban đầu cũng được gửi lại.

Hãy xác định D, C, F, P và hạn mức lập khoản hoàn mới. Viết hai điều không được xảy ra và thông tin đúng cần báo cho khách. Nếu khoản hoàn sau đó được xác nhận thành công, các đại lượng thay đổi thế nào?

<details>
<summary>Tự đối chiếu bài 1</summary>

D = 660.000, C = 930.000, F = 0, P = 270.000. Quyền hoàn còn lại 270.000 nhưng hạn mức lập mới bằng 0. Không tăng C vì gửi lại cùng khoản thu và không tạo khoản hoàn 270.000 thứ hai. Khách được thông báo đã chấp nhận trả hàng, khoản hoàn đang xử lý, không phải đã nhận lại tiền.

Khi xác nhận hoàn thành công: F = 270.000, P = 0, C vẫn 930.000, D vẫn 660.000. Khách đã trả ròng 660.000, không còn phải thu hay phải hoàn. Không tính khoản 270.000 đồng thời trong F và P.

</details>

### Bài 2 — Thu hộ một phần nhưng thu theo lệnh cũ

Khách chỉ đồng ý nhận hai A, bỏ B. Cửa hàng đã chấp nhận điều chỉnh; hàng thực tế giao đúng hai A. Do quy trình sai, đối tác vẫn thu khách 930.000 đồng. Đối tác chuyển về cửa hàng 910.000 đồng sau khi trừ phí 20.000 đúng thỏa thuận. Chưa có khoản hoàn nào.

Tính D, C, quyền hoàn. Chỉ ra lỗi trước giao và giải thích tại sao không thể lấy 910.000 làm số khách đã trả. Khách có được hoàn phí giao 30.000 đồng trong bài này không?

<details>
<summary>Tự đối chiếu bài 2</summary>

D = 540.000 + 30.000 = 570.000. C = 930.000 vì đó là thực thu từ khách; F = P = 0 nên quyền hoàn là 360.000. Phí đối tác 20.000 thuộc quan hệ với cửa hàng, không làm khách trả thiếu hoặc làm mất một phần quyền hoàn.

Lỗi trước giao là phát kiện khi chưa bảo đảm lệnh thu hộ đã được đối tác xác nhận theo nghĩa vụ 570.000. Sau khi phát hiện, giữ đúng số thực thu và xử lý hoàn thừa, không sửa báo cáo giả thành thu 570.000. Không hoàn phí giao 30.000 theo chính sách bài vì có hàng được giao.

</details>

### Bài 3 — Hết hạn, nhả hàng rồi thu thành công

Một đơn trả trước giỏ gốc chưa rõ kết quả. Hết 15 phút, đơn bị hủy, hàng được nhả. Khách khác đã có quyền giữ hợp lệ với hàng vừa nhả. Sau đó có bằng chứng xác nhận đơn đầu đã bị thu 930.000 đồng. Khách đầu tải lại trang ba lần.

Viết kết quả mong đợi về đơn, hàng, tiền và thông tin khách. Có được lấy lại hàng của khách thứ hai để phục hồi đơn đầu không? Tải lại trang có tạo khoản hoàn mới mỗi lần không?

<details>
<summary>Tự đối chiếu bài 3</summary>

Đơn đầu vẫn hủy, không phục hồi hay lấy lại quyền giữ của khách thứ hai. D = 0, C = 930.000; chưa hoàn thì quyền hoàn 930.000. Khi lập khoản hoàn đầu tiên, dành P tương ứng; tải lại trang hoặc nhận lại thông báo thu không làm tăng C hay sinh thêm khoản hoàn. Khách đầu thấy khoản thu đã được ghi nhận cho đơn đã hủy và trạng thái xử lý hoàn thực tế.

Không được nói khách chưa bị thu tiền chỉ vì đơn đã hết hạn; cũng không được nói tiền đã về khi mới lập yêu cầu hoàn.

</details>

### Bài 4 — Hai khoản thu thật và hủy toàn bộ

Đơn giỏ gốc còn chưa bàn giao. Xác nhận có hai khoản thu độc lập, mỗi khoản 930.000 đồng. Cửa hàng đã dành 930.000 đồng để hoàn khoản trả thừa, khoản hoàn chưa có kết quả. Sau đó khách được chấp nhận hủy toàn bộ trước bàn giao.

Xác định D, C, F, P ngay sau hủy. Quyền hoàn còn lại bao nhiêu và có thể lập thêm khoản hoàn tối đa bao nhiêu? Vì sao không chỉ hoàn 930.000 cho toàn bộ tình huống này?

<details>
<summary>Tự đối chiếu bài 4</summary>

D = 0, C = 1.860.000, F = 0, P = 930.000. Quyền hoàn còn lại = 1.860.000; hạn mức lập thêm = 930.000. Khoản hoàn đang chờ 930.000 đã giữ chỗ cho một nửa nghĩa vụ, chưa phải đã hoàn thành. Tổng F cộng các khoản hoàn được dành hạn mức không được vượt 1.860.000 tại nghĩa vụ D = 0.

Chỉ hoàn tổng 930.000 sẽ để khách còn trả ròng 930.000 cho một đơn đã hủy hoàn toàn. Không xóa khoản thu thứ hai dưới tên “trùng thông báo” vì đề đã xác nhận đây là hai khoản tiền thực tế.

</details>

### Bài 5 — Không đủ thông tin để kết luận đã trả

Đơn thu hộ được báo giao đủ. Khách nói đã trả, nhưng chứng cứ thu hộ chưa có. Đối tác chưa chuyển tiền. Nhân viên muốn gửi tin nhắc khách trả 930.000 đồng và đổi đơn sang “chưa thanh toán quá hạn”.

Quyết định nào cần chặn? Cần xác minh thêm điều gì? Vì sao chưa chuyển tiền về cửa hàng không giải quyết được câu hỏi khách đã trả hay chưa? Bổ sung ba tiêu chí nghiệm thu độc lập cho: thiếu chứng cứ thu, xác nhận đã thu và gửi lại cùng chứng cứ; nêu thông tin khách được thấy ở mỗi ca.

<details>
<summary>Tự đối chiếu bài 5</summary>

Chặn việc tự kết luận khách chưa trả và gửi yêu cầu trả lại toàn bộ. Ghi nhận giao nhận riêng; mở xác minh với dữ kiện đơn, số phải thu, người nhận và chứng cứ thu hộ được chấp nhận. Phát biểu của khách là đầu mối tra soát, không phải tự động đủ bằng chứng ghi C, nhưng cũng không được bỏ qua để đòi tiền ngay.

Đối tác có thể đã thu nhưng chưa đến kỳ chuyển hoặc đang có chênh lệch. Cần phân biệt chứng cứ thu từ khách với chứng cứ đối soát chuyển cho cửa hàng. Chỉ sau khi xác định sự thật mới quyết định còn phải thu, thu thiếu hay xử lý công nợ đối tác.

Bộ tiêu chí tham khảo: (1) khi chỉ biết đã giao nhưng chưa có chứng cứ thu hợp lệ, không tự kết luận C = 930.000 và không gửi yêu cầu khách trả lại; trạng thái cần xác minh được giữ rõ. (2) Khi có chứng cứ đã thu đủ 930.000 đúng đơn, ghi C = 930.000 và báo khách trả đủ dù đối tác chưa chuyển tiền; theo dõi công nợ đối tác riêng. (3) Khi cùng chứng cứ đến lại, C vẫn 930.000, không thu hoặc yêu cầu trả thêm; khách vẫn thấy cùng kết quả đã xác nhận. Ba ca phân biệt trạng thái chưa biết, đã biết và tác động lặp, không dựa vào việc tiền đối tác đã về cửa hàng hay chưa.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao một lần thanh toán chưa rõ kết quả không được đổi thành thất bại chỉ vì đơn đã hết hạn giữ hàng?
2. Hai thông báo thành công giống số tiền có đủ để kết luận khách bị thu hai lần không? Cần phân biệt điều gì?
3. Vì sao giảm D khi chấp nhận trả hàng khác với ghi tăng F? Khi nào P chuyển sang F?
4. Với thu hộ, vì sao “đối tác chưa chuyển tiền” không đủ để nói “khách còn nợ”?
5. Một kết quả thu hợp lệ đến sau khi đơn hủy có cho phép bỏ qua vì đơn không còn giao được không? Vì sao?
6. Người kiểm tra có thể nghiệm thu đạt hành vi xử lý “chưa rõ kết quả” khi giao dịch thử chưa có kết luận cuối cùng không? Điều kiện là gì?

<details>
<summary>Đáp án gợi ý 6 câu hỏi tự kiểm tra</summary>

1. Hết hạn là quyết định về quyền thực hiện đơn và hàng, không phải chứng cứ không thu tiền. Giao dịch cũ vẫn cần được tra soát; nếu đã thu, phải ghi khoản thu và xử lý quyền hoàn của đơn hủy.
2. Chưa đủ. Cần phân biệt bản tin gửi lại của cùng giao dịch thực với hai giao dịch thu độc lập; chỉ trường hợp thứ hai làm C tăng hai lần và có thể phát sinh trả thừa.
3. D giảm do cửa hàng chấp nhận thay đổi nghĩa vụ; F chỉ tăng khi đã xác nhận hoàn thành công. Khoản còn xử lý được dành trong P; khi cùng khoản thành công thì giảm P và tăng F tương ứng, không tính ở cả hai nơi.
4. Có thể khách đã trả người thu hộ nhưng đối tác chưa đến kỳ chuyển hoặc đang chênh lệch. Phải xác minh chứng cứ khách trả, còn chuyển tiền và phí đối tác thuộc đối soát riêng; không tự đổ công nợ đối tác sang khách.
5. Không. Đơn hủy không xóa sự thật khách đã bị thu; vẫn cần liên kết giao dịch, tính D của đơn hủy và quyền hoàn. Đồng thời không tự khôi phục quyền hàng đã nhả cho người khác.
6. Có, nếu mục tiêu ca là kiểm tra trạng thái chưa rõ và đã chứng minh chặn thu lại/giao không an toàn, tra soát đúng giao dịch, theo dõi hạn giữ và thông tin khách đúng. Không được kết luận giao dịch thu cuối cùng thành công hoặc thất bại khi chưa có chứng cứ tương ứng.

</details>

## 17. Checklist nghiệm thu

- [ ] Chốt phương thức, chính sách hết hạn, phí giao và cách xử lý ưu đãi trước khi xác định kết quả mong đợi.
- [ ] Đối chiếu giá ròng đến từng đơn vị hàng; tổng phân bổ giảm bằng giảm của đơn và khoản hoàn không theo giá niêm yết.
- [ ] Lưu riêng D, C, F và P tại từng mốc; khoản hoàn đang chờ không vừa nằm trong P vừa nằm trong F.
- [ ] Chỉ ghi thu khi chứng cứ khớp giao dịch, đơn, số tiền và tiền tệ; trang khách quay lại không tự mở quyền giao.
- [ ] Chứng minh trả trước chỉ bàn giao khi đủ điều kiện tiền và hàng; thu hộ dùng đúng lệnh thu hiện hành đã được xác nhận.
- [ ] Kiểm tra gửi lại ý định đặt hàng, thông báo thu và yêu cầu hoàn không nhân đôi đơn, tồn, ưu đãi hoặc tiền.
- [ ] Phân biệt hai khoản thu thật với thông báo lặp và xử lý đủ quyền hoàn dư mà không xóa khoản thu thực tế.
- [ ] Giữ hạn mức hoàn đang xử lý/chưa rõ; khi nhận lại kết quả không phát sinh khoản hoàn độc lập ngoài quyền còn lại.
- [ ] Kiểm tra thu đến sau hủy, tranh chấp sản phẩm cuối và ranh giới hết hạn; không vừa xuất vừa nhả cùng quyền giữ.
- [ ] Tách chứng cứ thu hộ, giao nhận và đối soát; khoản phí đối tác không bị biến thành tiền khách còn nợ.
- [ ] Đối chiếu thông tin khách với mức chắc chắn thực tế; chưa xác nhận thu/hoàn thì không báo đã hoàn tất hoặc yêu cầu trả lại tùy tiện.
- [ ] Lưu bằng chứng thử vừa đủ để kết luận đạt, không đạt hoặc chưa đủ bằng chứng; không chứa dữ liệu thẻ, mật khẩu hoặc dữ liệu cá nhân thừa.

## 18. Kết luận nghiệp vụ

Bộ nghiệm thu tốt không hỏi duy nhất “đơn đã thanh toán chưa”. Nó kiểm tra **nghĩa vụ hiện hành của từng dòng hàng**, **khoản tiền thực tế**, **quyền giữ và giao hàng**, cùng **quyền được hoàn** qua các mốc thay đổi.

Với trả trước, thu đủ là một điều kiện bàn giao, không thay cho điều kiện hàng. Với thu hộ, khách trả tiền và đối tác chuyển tiền là hai việc khác nhau. Với kết quả chưa rõ, hành vi đúng là giữ được sự thật chưa chắc chắn, chặn thu lại không an toàn và bảo đảm kết quả muộn không làm mất tiền hoặc bán trùng hàng.

Điểm chung của cả ba nhánh là: cùng một tác động nghiệp vụ không bị nhân đôi vì gửi lại, và mọi đồng đã thu đều có thể đối chiếu với phần khách còn phải trả hoặc được hoàn.

## 19. Tài liệu tham khảo

Các tài liệu dưới đây dùng để tra cứu hành vi của nền tảng tham chiếu, không biến chính sách An Nhiên thành quy định chung. Thời hạn giữ 15 phút, phí giao và phân bổ ưu đãi trong bài là giả định nghiệp vụ đã chốt, không phải cam kết của các nhà cung cấp.

1. [Stripe Documentation — The Payment Intents API](https://docs.stripe.com/payments/payment-intents): Tra cứu vòng đời một lần thanh toán, liên kết với giỏ/phiên mua và việc tiếp tục cùng giao dịch khi quá trình bị gián đoạn.
2. [Stripe Documentation — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra cứu sự kiện bất đồng bộ, khả năng gửi lặp hoặc khác thứ tự và xác minh nguồn; dùng để xây tình huống nghiệm thu chứ không suy sự thật từ thứ tự nhận bản tin.
3. [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn toàn phần/một phần, giới hạn tổng hoàn và trạng thái hoàn chưa xong hoặc thất bại để phân biệt yêu cầu hoàn với hoàn thành công.
4. [Shopify Help Center — Manual payment methods](https://help.shopify.com/en/manual/payments/manual-payments): Tra cứu thu hộ như một phương thức thanh toán thủ công và việc xác nhận đã trả sau khi nhận tiền; chính sách bàn giao, giao một phần và đối soát cụ thể vẫn phải chốt riêng với đối tác.
