# Lưu điều kiện ưu đãi và cách phân bổ đã dùng khi chốt đơn

> **Trọng tâm bài học:** Lưu được điều kiện đã xét, khoản giảm thực áp dụng và phân bổ tới từng dòng, đơn vị hàng hoặc phí để giải thích số phải trả và quyền hoàn sau mua. **Nguyên tắc cốt lõi:** Bản chốt của đơn đã được chấp nhận phải bất biến; mọi điều chỉnh và lần xử lý lại phải tham chiếu bản gốc, không chạy luật hiện tại để viết lại quyền lợi cũ.

## Mục tiêu học tập

- Phân biệt điều kiện đủ ưu đãi, kết quả áp dụng, phân bổ và trạng thái giữ/tiêu thụ lượt dùng của cùng một đơn.
- Đặc tả bản chốt có phiên bản luật, tập xét ngưỡng, tập nhận giảm, đầu vào đã xét và chính sách sau mua đủ để kiểm chứng.
- Tính phân bổ tiền nguyên theo phần dư lớn nhất từ cấp đơn xuống dòng và đơn vị, đồng thời kiểm tra các tổng tiền liên quan.
- Tính quyền hoàn khi trả một phần theo phân bổ gốc, tách trường hợp giữ nguyên ưu đãi với xét lại ngưỡng đã được chấp thuận.
- Viết tiêu chí nghiệm thu cho thay đổi cấu hình sau chốt, tranh suất cuối, gửi lại đặt hàng và hoàn trùng mà không tạo tác động lặp.

## 1. Vì sao đơn hàng phải giữ lại cách tính ưu đãi?

Một tháng sau ngày mua, khách trả lại một chiếc áo trong đơn có ba loại hàng. Mã giảm giá đã hết hạn, sản phẩm đã đổi giá, khách không còn thuộc hạng thành viên cũ. Nếu hệ thống mở cấu hình khuyến mãi hiện tại để tính lại đơn, số tiền hoàn có thể khác số tiền khách thực trả. Một thay đổi vô hại ở màn hình quản trị khuyến mãi khi đó lại làm thay đổi quyền lợi của một đơn đã chốt.

Bài học thuộc phần **Dữ liệu đơn hàng** trong nghiệp vụ thương mại điện tử. Trọng tâm là xác định đơn cần lưu bằng chứng nào về ưu đãi và phân bổ số tiền giảm xuống dòng hàng, đơn vị hàng, phí vận chuyển để sử dụng nhất quán sau khi đặt hàng. Đây không phải bài hướng dẫn xây một bộ máy khuyến mãi tổng quát hay học lại các kỹ thuật phân tích nghiệp vụ cơ bản.

Sau bài học, người học cần làm được ba việc:

- Chỉ ra điều kiện nào đã giúp khách được giảm giá, điều kiện ấy được xét trên giá trị nào và tại thời điểm nào.
- Theo dõi một khoản ưu đãi từ kết quả ở giỏ hàng đến phân bổ cố định trong đơn, kể cả phần làm tròn và nguồn tài trợ.
- Dùng dữ liệu đã chốt để kiểm tra hủy một dòng, trả một phần, gửi lại yêu cầu đặt hàng và tranh chấp suất ưu đãi cuối cùng.

**Nguyên tắc xuyên suốt:** đơn hàng đã chốt giữ lại kết quả và căn cứ ưu đãi đã thực sự dùng. Cấu hình khuyến mãi mới không được âm thầm sửa lịch sử của đơn cũ. Nếu có điều chỉnh hợp lệ sau đó, phải lưu một sự kiện hoặc phiên bản điều chỉnh có liên hệ với bản gốc.

Các số tiền trong bài là dữ liệu học tập, đơn vị VND, biểu diễn bằng số nguyên đồng. Giá hàng đã bao gồm thành phần thuế trong giá niêm yết; bài không tách thuế, không hướng dẫn xử lý hóa đơn. Phí vận chuyển là khoản riêng. Mọi chính sách hủy, trả, hoàn trong ví dụ đều được nêu rõ, không mặc định áp dụng cho mọi cửa hàng.

## 2. Phân biệt điều kiện, kết quả áp dụng và phân bổ

### 2.1. Ba lớp dữ liệu không thay thế cho nhau

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Điều kiện đã xét | Vì sao đơn hoặc dòng này đủ điều kiện? | Mã MAY100 yêu cầu tổng giá trị đủ điều kiện sau giảm trực tiếp từ 1.000.000 đồng; chỉ áo và túi được tham gia |
| Kết quả áp dụng | Khách thực sự được hưởng bao nhiêu, theo luật nào? | Áp dụng phiên bản MAY100-v3, giảm 100.000 đồng cho đơn này |
| Phân bổ đã dùng | Khoản giảm được gán vào đâu và làm tròn thế nào? | Dòng áo nhận 54.545 đồng, dòng túi nhận 45.455 đồng |

Chỉ lưu `promotion_id` không đủ: cấu hình mang mã đó có thể thay đổi. Chỉ lưu biểu thức điều kiện không đủ: thiếu giá trị thực tế đã dùng để xét. Chỉ lưu `discount_total` cũng không đủ: không biết hoàn bao nhiêu khi trả riêng một phần.

Một bản chốt ưu đãi hữu ích cần nối được cả chuỗi:

```text
Điều kiện + đầu vào đã xét
          ↓
Ưu đãi được chọn + thứ tự tính + số tiền thực áp dụng
          ↓
Tập đối tượng nhận giảm + tỷ trọng + quy tắc làm tròn
          ↓
Số tiền ở từng dòng/đơn vị/phí + chính sách xử lý sau mua
```

### 2.2. “Có mã”, “đủ điều kiện” và “đã sử dụng” là các trạng thái khác nhau

- **Khách nhập mã:** mới là yêu cầu của khách, chưa chứng minh được quyền hưởng.
- **Giỏ hàng đủ điều kiện:** kết quả dự kiến theo một phiên bản giỏ hàng và thời điểm đánh giá.
- **Đã giữ suất ưu đãi:** một quyền dùng hoặc ngân sách được giữ tạm; có hạn giữ và mã giữ riêng.
- **Đã áp dụng vào đơn:** đơn chốt ghi nhận khoản giảm và các phân bổ của nó.
- **Đã tiêu thụ lượt dùng:** mốc ghi nhận lượt dùng theo chính sách đã định, có thể là lúc đơn được nhận hoặc lúc thanh toán thành công.
- **Đã giải phóng hoặc đảo:** một sự kiện sau đó xử lý lượt dùng/ngân sách; không phải xóa ưu đãi khỏi lịch sử.

Không phải ưu đãi nào cũng cần giữ suất, nhưng nếu có giới hạn tổng lượt dùng hoặc ngân sách thì cần phân biệt các trạng thái trên. Một đơn đang chờ thanh toán có thể đã có bản chốt ưu đãi nhưng lượt dùng vẫn ở trạng thái giữ tạm. Trạng thái đó phải đọc được từ dữ liệu, không suy ra chỉ vì tồn tại đơn.

### 2.3. Mốc chốt phải có nghĩa nghiệp vụ cụ thể

Trong ví dụ chính, **chốt đơn** là khi hệ thống chấp nhận tạo đơn với giá, số lượng giữ tồn và quyền ưu đãi đã được xác nhận. Giỏ hàng trước đó chỉ là báo giá. Tại mốc chốt, hệ thống tạo `pricing_snapshot_id` bất biến và liên kết với phiên bản đơn.

Cửa hàng có thể chọn mốc khác, nhưng cần trả lời rõ: trước mốc ấy khách nhìn thấy giá dự kiến hay đã được cam kết; sau mốc ấy thay đổi nào cần khách đồng ý lại? Không được dùng cùng một nhãn “đã áp dụng” cho cả báo giá giỏ hàng và quyền lợi đã cam kết trong đơn.

## 3. Lưu đủ điều kiện đã dùng, không lưu tràn lan dữ liệu khách

### 3.1. Những nhóm điều kiện cần có dấu vết

| Nhóm | Nội dung cần giữ trong bản chốt | Sai lệch nếu bỏ sót |
|---|---|---|
| Phiên bản ưu đãi | Mã chương trình, mã lần áp dụng, phiên bản hoặc bản băm cấu hình bất biến | Không biết đơn dùng luật trước hay sau lần sửa |
| Hiệu lực | Mốc xét điều kiện, khoảng hiệu lực, múi giờ và quy tắc áp dụng biên thời gian | Không giải thích được đơn sát thời điểm kết thúc |
| Phạm vi hàng hóa | Danh sách dòng đủ điều kiện đã được giải quyết tại mốc chốt; dòng không tham gia và lý do cần thiết | Danh mục thay đổi làm dòng cũ bị xét lại |
| Giá trị tối thiểu | Ngưỡng, dấu so sánh, tập dòng và cơ sở tính trước/sau các giảm giá khác | Hai bộ phận cùng đọc “đơn từ một triệu” nhưng ra hai kết quả |
| Đối tượng khách | Kết quả đủ điều kiện và tham chiếu bằng chứng tối thiểu, chẳng hạn hạng thành viên tại mốc xét | Hạng khách hiện tại phủ nhận quyền lợi cũ |
| Kênh và khu vực | Kênh đặt hàng, nhóm địa chỉ/khu vực có ảnh hưởng đến luật | Không phân biệt ưu đãi ứng dụng và ưu đãi website |
| Giới hạn | Trần giảm, lượt dùng, ngân sách, phạm vi giới hạn và bằng chứng giữ/xác nhận nếu có | Khó phân biệt hết lượt với không đủ giỏ hàng |
| Kết hợp | Nhóm loại trừ, thứ tự ưu tiên và thứ tự áp dụng các ưu đãi đã được chọn | Tính phần trăm trên sai cơ sở |
| Sau mua | Cách xét lại điều kiện khi hủy/trả, xử lý phí và quyền dùng mã | Hoàn theo luật mới hoặc trừ lại ưu đãi hai lần |

“Lưu điều kiện” không nhất thiết là sao chép toàn bộ bộ luật toàn doanh nghiệp vào từng đơn. Có thể giữ một bản cấu hình bất biến dùng chung và tham chiếu nó. Tuy nhiên, tham chiếu phải còn đọc được trong thời gian cần tra cứu; một ID trỏ vào cấu hình được sửa trực tiếp không phải bằng chứng đủ mạnh.

### 3.2. Lưu điều kiện đã giải quyết cho chính đơn này

Giả sử luật ghi “áp dụng cho nhóm hàng thời trang”. Tại lúc chốt, dòng A và B nằm trong nhóm, dòng C không nằm trong nhóm. Sau này nhân viên đổi nhóm của C. Đơn vẫn cần giữ:

- Dòng A, B là tập nhận giảm của lần áp dụng đó.
- Giá trị đủ điều kiện của từng dòng ở thời điểm xét.
- Tham chiếu phiên bản phạm vi hàng hóa hoặc kết quả đánh giá có thể truy vết.

Tương tự, điều kiện “khách lần đầu” nên lưu kết quả đủ điều kiện theo định nghĩa của chương trình và thời điểm xét, cùng tham chiếu bằng chứng cần thiết. Không cần sao chép toàn bộ lịch sử mua hàng, số điện thoại hoặc hồ sơ khách vào bản chốt ưu đãi. Dữ liệu phục vụ quyết định phải đủ kiểm chứng nhưng không mở rộng sang dữ liệu riêng tư không liên quan.

### 3.3. Biểu đạt chính xác cơ sở tính ngưỡng

Không dùng một trường mơ hồ như `min_order_value` mà không mô tả cơ sở. Với mã MAY100 trong bài:

```text
Tập đủ điều kiện: các dòng áo và túi được đánh dấu đủ điều kiện tại lúc chốt.
Cơ sở xét: tiền hàng của tập đó sau giảm trực tiếp từng sản phẩm,
           trước mã giảm cấp đơn; không gồm phí vận chuyển và bình nước.
Điều kiện: cơ sở xét >= 1.000.000 VND.
Lợi ích: giảm cố định 100.000 VND, không vượt cơ sở còn được giảm.
Kết hợp: được cộng với giảm trực tiếp sản phẩm và miễn/giảm phí vận chuyển.
Sau trả hàng: không xét lại ngưỡng cho phần giữ lại trong ví dụ chính.
```

Tên cơ sở tính có thể được mã hóa để các hệ thống dùng chung, nhưng mô tả nghiệp vụ và phiên bản ý nghĩa của mã đó phải truy vết được. “Giá trị đơn” hiển thị trên trang chi tiết không mặc nhiên là cơ sở xét ưu đãi.

## 4. Mô hình bản chốt ưu đãi của đơn

### 4.1. Cấp đơn: một điểm neo cho các kết quả liên quan

Bản chốt cần liên kết với phiên bản đơn đã được chấp nhận, không chỉ với giỏ hàng đang thay đổi. Những thuộc tính chính gồm:

| Nhóm | Dữ liệu tối thiểu nên đặc tả |
|---|---|
| Định danh | Mã đơn, phiên bản đơn, mã bản chốt giá, phiên bản báo giá nguồn |
| Quy ước tiền | Đồng tiền, đơn vị biểu diễn, quy tắc làm tròn, phạm vi giá/thuế trong bài toán |
| Mốc thời gian | Lúc đánh giá, lúc hết hiệu lực báo giá, lúc cam kết đơn |
| Dòng hàng | Mã dòng bền vững, SKU/biến thể tại lúc mua, số lượng, đơn giá đã chốt |
| Ưu đãi | Mã lần áp dụng, mã/phiên bản luật, cơ sở xét và kết quả, số tiền thực áp dụng |
| Phân bổ | Đối tượng nhận, trọng số, số tiền nguyên cuối cùng, thứ tự xử lý phần dư |
| Tổng cộng | Tiền hàng gốc, từng nhóm giảm, tiền hàng sau giảm, phí gốc, giảm phí, số phải trả |
| Liên hệ cam kết | Tham chiếu giữ tồn, giữ/xác nhận lượt ưu đãi khi có; trạng thái của từng quyền |
| Sau mua | Phiên bản chính sách hủy/trả/hoàn áp dụng; tham chiếu bản điều chỉnh nếu phát sinh |

Mã dòng hàng cần ổn định khi giao diện sắp xếp lại dòng. Không dùng vị trí hiện tại trên màn hình làm khóa phân bổ. Cùng một SKU có thể xuất hiện ở hai dòng vì khác giá, thuộc tính cá nhân hóa hoặc quyền lợi; không được gộp chỉ vì trùng SKU rồi làm mất dấu vết.

### 4.2. Cấp lần áp dụng: một khoản giảm, một nguồn gốc rõ ràng

Một chương trình có thể tạo nhiều lợi ích. Ví dụ mã giảm tiền hàng và giảm phí vận chuyển cùng xuất hiện trong một chiến dịch. Mỗi khoản nên có định danh lần áp dụng và loại lợi ích rõ ràng để không cộng nhầm vào cùng một nhóm.

Các trường đáng chú ý:

- **Loại:** giảm trực tiếp sản phẩm, giảm tiền hàng cấp đơn, giảm phí vận chuyển, quà tặng hoặc loại được định nghĩa riêng.
- **Cơ sở và tập đích:** tập dòng tính ngưỡng có thể khác tập dòng được nhận giảm; nếu khác phải lưu cả hai.
- **Số tiền lý thuyết và thực áp dụng:** lợi ích phần trăm có thể bị chặn bởi trần hoặc giá trị còn được giảm. Chỉ số thực áp dụng đi vào tổng đơn.
- **Thứ tự:** khoản nào đã giảm trước khi tính cơ sở của khoản tiếp theo.
- **Nguồn tài trợ:** cửa hàng, người bán, nền tảng hoặc bên khác, kèm phần tiền đã chốt nếu cần đối soát.
- **Chính sách sau mua:** giữ nguyên phân bổ, xét lại có điều kiện, hoặc cách xử lý riêng được công bố và chấp thuận.

Không lưu điểm thưởng đã dùng như một khoản giảm tiền hàng nếu nghiệp vụ coi đó là phương tiện thanh toán. Giảm giá làm thay đổi giá phải trả; phương tiện thanh toán trả cho số phải trả ấy. Trộn hai khái niệm dễ khiến hoàn tiền vượt số thực thanh toán hoặc hoàn điểm thành tiền không đúng quyền lợi.

### 4.3. Cấp dòng và đơn vị hàng

Phân bổ cấp dòng đủ cho hủy cả dòng, nhưng chưa chắc đủ cho trả một phần số lượng. Có hai lựa chọn cần đặc tả:

1. Lưu phân bổ xuống đơn vị hàng logic ngay lúc chốt.
2. Lưu số tiền cấp dòng cùng thuật toán chia đơn vị bất biến, thứ tự ổn định và dữ liệu đủ để tái tạo chính xác.

Ví dụ trong bài dùng lựa chọn thứ nhất. `A-1`, `A-2` là các đơn vị hàng **logic**, không phải số sê-ri vật lý. Khi nhận trả, hệ thống phải chỉ rõ đang tiêu thụ đơn vị logic chưa hoàn nào. Khách không cần chọn chiếc áo nào nhận thêm một đồng giảm giá; hệ thống ánh xạ nhất quán theo quy tắc đã định.

Nếu phát sinh chia kiện giao hàng, chỉ liên kết các đơn vị đã có với kiện. Không chia lại toàn bộ mã giảm theo số kiện hoặc phí vận chuyển mới rồi làm thay đổi giá trị hoàn của đơn vị.

## 5. Ví dụ hoàn chỉnh: một mã cấp đơn không áp dụng cho toàn giỏ

### 5.1. Dữ kiện và chính sách giả định

Đơn DH-26001 có các dòng sau:

| Dòng | Hàng | Số lượng | Đơn giá gốc | Thành tiền gốc | Giảm trực tiếp | Sau giảm trực tiếp | Được nhận MAY100? |
|---|---|---:|---:|---:|---:|---:|---|
| A | Áo AO-X | 2 | 350.000 | 700.000 | 100.000 | 600.000 | Có |
| B | Túi TUI-Y | 1 | 500.000 | 500.000 | 0 | 500.000 | Có |
| C | Bình BINH-Z | 1 | 200.000 | 200.000 | 0 | 200.000 | Không |
| Tổng | | 4 | | 1.400.000 | 100.000 | 1.300.000 | |

Giảm trực tiếp áo là 50.000 đồng mỗi chiếc. MAY100 giảm cố định 100.000 đồng nếu cơ sở đủ điều kiện từ 1.000.000 đồng. Cơ sở ở đây là A + B sau giảm trực tiếp: `600.000 + 500.000 = 1.100.000` đồng. C không góp ngưỡng và không nhận giảm. Phí vận chuyển gốc 40.000 đồng được hưởng một khoản giảm phí riêng 30.000 đồng.

Chính sách giả định của đơn:

- Thứ tự: giảm trực tiếp sản phẩm → MAY100 → giảm phí vận chuyển.
- MAY100 được phân bổ theo giá trị còn lại của các dòng đủ điều kiện.
- Làm tròn theo phần dư lớn nhất, đơn vị một đồng; hòa phần dư thì ưu tiên mã dòng, sau đó chỉ số đơn vị tăng dần.
- Khi trả một phần, không xét lại ngưỡng MAY100 cho hàng giữ lại.
- Trả một phần không tự hoàn phí vận chuyển đã thu và không tự khôi phục lượt mã.
- Đơn đã được thanh toán đầy đủ trước các tình huống hoàn tiền minh họa.

### 5.2. Phân bổ mã xuống dòng

| Dòng | Trọng số | Giảm chưa làm tròn | Phần nguyên | Phần dư | Giảm cuối cùng |
|---|---:|---:|---:|---:|---:|
| A | 600.000 / 1.100.000 | 54.545,4545… | 54.545 | 0,4545… | 54.545 |
| B | 500.000 / 1.100.000 | 45.454,5454… | 45.454 | 0,5454… | 45.455 |
| C | Không tham gia | 0 | 0 | 0 | 0 |
| Tổng | | 100.000 | 99.999 | Còn 1 đồng | 100.000 |

Một đồng còn lại được giao cho B vì B có phần dư lớn hơn. Không được làm tròn cả A và B xuống rồi bỏ mất một đồng, cũng không gán phần dư theo thứ tự truy vấn cơ sở dữ liệu không ổn định.

### 5.3. Phân bổ xuống đơn vị và tổng phải trả

Dòng A nhận giảm mã 54.545 đồng cho hai chiếc cùng cơ sở 300.000 đồng. Mỗi chiếc có phần nguyên 27.272 đồng, còn một đồng. Theo thứ tự ổn định, A-1 nhận 27.273 đồng, A-2 nhận 27.272 đồng.

| Đơn vị | Giá gốc | Giảm trực tiếp | Giảm MAY100 | Tiền hàng thực trả |
|---|---:|---:|---:|---:|
| A-1 | 350.000 | 50.000 | 27.273 | 272.727 |
| A-2 | 350.000 | 50.000 | 27.272 | 272.728 |
| B-1 | 500.000 | 0 | 45.455 | 454.545 |
| C-1 | 200.000 | 0 | 0 | 200.000 |
| Tổng | 1.400.000 | 100.000 | 100.000 | 1.200.000 |

```text
Tiền hàng sau giảm = 1.400.000 - 100.000 - 100.000 = 1.200.000
Phí phải trả       =    40.000 -  30.000           =    10.000
Tổng phải trả      = 1.200.000 +  10.000           = 1.210.000 VND
```

Hai chiếc áo cùng SKU có thể lệch nhau một đồng thực trả vì làm tròn. Đây là kết quả hợp lệ nếu thuật toán rõ ràng, tổng luôn khớp và cùng một đơn vị không bị hoàn lặp. Đừng sửa hai chiếc thành 272.728 đồng chỉ để giao diện trông đều nhau, vì khi ấy tổng tăng thêm một đồng.

### 5.4. Sản phẩm mẫu đầu-cuối: từ báo giá đến một lần trả hợp lệ

Dùng nguyên DH-26001 và các chính sách ở mục 5.1, không thêm lượt mã giới hạn. Sản phẩm đầu ra là bộ quyết định và dấu vết dưới đây, đi cùng bảng phân bổ 5.2–5.3 và hợp đồng dữ liệu hoàn chỉnh ở mục 7. Các trạng thái là **kết quả mong đợi của tình huống học tập**, không phải xác nhận đã thực hiện thu/hoàn tiền trên hệ thống thật.

| Bước | Đầu vào / sự kiện | Kết quả nghiệp vụ và dữ liệu cần giữ |
|---:|---|---|
| 1 | Giỏ A/B/C theo báo giá Q-26001-7 | Cơ sở MAY100-v3 là 1.100.000; nhận giảm A/B, loại C; báo tổng 1.210.000 theo RETURN-KEEP-v2 |
| 2 | Khách xác nhận đúng phiên bản báo giá; số lượng và quyền liên quan còn hợp lệ | Tạo DH-26001 phiên bản 1, PS-26001-1, APP-MAY100 và các phân bổ đã tính; liên kết ý định đặt hàng OI-26001-1 với cùng kết quả |
| 3 | Phản hồi đặt hàng bị mất; cùng OI-26001-1 và cùng đầu vào được gửi lại | Trả DH-26001 / PS-26001-1; không tạo lần áp dụng, đơn vị hay quyền giữ thứ hai |
| 4 | Thu đủ 1.210.000, sau đó giao đủ; quản trị đổi cấu hình MAY100 hiện tại | Tham chiếu khoản thu PAY-26001-1; PS-26001-1 vẫn giữ MAY100-v3 và số tiền gốc, không phân bổ lại theo cấu hình mới |
| 5 | Khách yêu cầu trả A-1 và C-1; đủ điều kiện; chưa có quyền hoàn đang giữ/đã dùng | R-26001-1 giữ quyền hai đơn vị, tham chiếu PS-26001-1 và RETURN-KEEP-v2; số được hoàn là 472.727, phí hoàn 0; A-2/B-1 không bị xét lại ngưỡng |
| 6 | Khoản hoàn RF-26001-1 được xác nhận thành công cho R-26001-1 | Ghi kết quả tài chính liên kết PAY-26001-1; đánh dấu quyền hai đơn vị đã dùng, tổng đã hoàn 472.727, số tiền còn giữ 737.273; không sửa tổng gốc 1.210.000 |

Bộ tiêu chí Given–When–Then ngắn để kiểm tra sản phẩm mẫu:

| Given | When | Then |
|---|---|---|
| Q-26001-7 còn hiệu lực, khách xác nhận 1.210.000, hàng và quyền hợp lệ | Chốt OI-26001-1 | Lưu đúng PS-26001-1 và các tổng ở mục 5.3; mọi phân bổ trỏ về đúng lần áp dụng |
| OI-26001-1 đã được chấp nhận | Gửi lại cùng khóa nhưng thay số lượng A | Báo xung đột, giữ nguyên đơn cũ; ý định thay đổi cần được báo giá và xác nhận riêng |
| R-26001-1 đã giữ quyền A-1/C-1 | Một yêu cầu khác cùng nhắm A-1 đến trước khi có kết quả hoàn | Không cấp quyền chi trùng A-1; trả trạng thái đang xử lý hoặc từ chối trùng theo hợp đồng |
| RF-26001-1 đã thành công | Phát lại thông báo thành công của chính khoản hoàn | Tổng đã hoàn vẫn 472.727, không thành 945.454; các đơn vị còn lại giữ nguyên giá trị ròng |

**Nhánh ngoại lệ trước chốt:** nếu Q-26001-7 hết hiệu lực và cửa hàng không bảo đảm giá, phải đánh giá lại. Nếu kết quả mới khác 1.210.000 hoặc khác quyền lợi khách đã chấp nhận, chưa tạo đơn theo giá mới; yêu cầu khách xác nhận báo giá mới rồi mới cam kết. Đây không phải lý do sửa PS-26001-1 sau khi đơn đã được chấp nhận.

**Nhánh ngoại lệ khi hoàn:** nếu nhà cung cấp thanh toán chưa trả kết quả rõ ràng, R-26001-1 vẫn giữ quyền hoàn, RF-26001-1 ở trạng thái chờ xác minh và chưa ghi là thành công. Tra cứu/đối soát cùng ý định trước khi gửi yêu cầu chi khác; chỉ giải phóng quyền theo kết quả và chính sách xử lý thất bại đã định, tránh vừa giữ treo vĩnh viễn vừa mở đường chi hai lần.

### 5.5. Vì sao chọn thiết kế này?

1. **Neo bằng PS-26001-1 thay vì mã MAY100 hiện tại:** một mã có thể được sửa nhiều lần. Phiên bản luật, kết quả đã xét và phân bổ của đơn cho phép giải thích lịch sử mà không dựa vào giá hoặc nhóm hàng mới.
2. **Cố định phần dư ở đơn vị logic:** A-1 và A-2 chênh một đồng nhưng cộng khớp. Mã đơn vị ổn định bảo toàn quyền hoàn qua nhiều đợt trả, kể cả khi màn hình đổi thứ tự hoặc hàng được chia kiện.
3. **Tách quyền hoàn khỏi kết quả hoàn tài chính:** tính đúng 472.727 không có nghĩa đã chi tiền. Liên kết yêu cầu, quyền giữ và khoản thu/hoàn cho phép xử lý trạng thái chưa rõ mà không hoàn lặp cùng đơn vị.
4. **Tách giảm hàng, giảm phí và chính sách sau mua:** MAY100 và SHIP30 tác động hai cơ sở khác nhau. Giữ riêng giúp không hoàn nhầm phí, không thu hồi hai lần phần mã của hàng trả và không áp một luật trả mới lên đơn đã chốt.

## 6. Quy tắc phân bổ phải có thể tái lập

### 6.1. Tính tiền giảm trước, phân bổ sau

Với một ưu đãi giảm tiền hàng, cần xác định số giảm thực tế `D` trước khi chia:

```text
B = tổng cơ sở còn được giảm trên các đối tượng nhận
D = số giảm theo luật, sau khi áp dụng trần và giới hạn không vượt B
w[i] = cơ sở còn được giảm của đối tượng i
x[i] = D × w[i] / tổng w
```

Nếu `B = 0` hoặc không còn đối tượng nhận hợp lệ, không chia cho không và không tạo khoản giảm âm. Kết quả phải là không áp dụng với lý do rõ ràng, hoặc bằng không nếu mô hình sản phẩm yêu cầu giữ dấu vết đánh giá. Một mã nhập thành công về mặt định dạng không đồng nghĩa với có tiền được giảm.

Với phần trăm, phải nêu mốc làm tròn tiền giảm ở cấp ưu đãi trước khi phân bổ. Trong ví dụ MAY100, D là số tiền cố định nên không có mơ hồ này. Không được vừa làm tròn ở từng dòng vừa mặc định tổng bằng kết quả tính phần trăm cấp đơn.

### 6.2. Phần dư lớn nhất

Một thuật toán có thể được mô tả độc lập với ngôn ngữ lập trình:

```text
Đầu vào: D nguyên không âm; các trọng số nguyên không âm; khóa ổn định.
1. Loại các đối tượng không được nhận giảm.
2. Nếu D = 0: phân bổ 0. Nếu tổng trọng số = 0 mà D > 0: báo lỗi đầu vào.
3. Với từng đối tượng:
   q[i] = phần nguyên của D × w[i] / tổng trọng số
   r[i] = phần dư chính xác của phép chia trên
4. Số đồng chưa chia R = D - tổng q[i].
5. Sắp theo r[i] giảm dần; hòa thì theo khóa ổn định đã công bố.
6. Cộng 1 đồng cho R đối tượng đầu tiên còn khả năng nhận giảm.
7. Kiểm tra tổng phân bổ = D và không đối tượng nào vượt trần của nó.
```

Trong trường hợp tỷ lệ thuần túy mà `D <= B` và `w[i]` chính là số tiền còn được giảm, trần tự nhiên của mỗi đối tượng là `w[i]`. Nếu có thêm trần riêng theo dòng, không thể chỉ chạy thuật toán một lần rồi cắt bỏ phần vượt trần. Cần chốt quy tắc phân bổ lại phần thừa cho các đối tượng còn khả năng nhận, hoặc giảm tổng lợi ích nếu luật quy định như vậy. Quy tắc đó phải có phiên bản và được lưu cùng kết quả.

Nên so sánh phần dư bằng số nguyên/phân số chính xác thay vì số thực nhị phân. Chuỗi hiển thị `0,4545…` chỉ dùng để người đọc hiểu, không phải dữ liệu duy nhất để tái tính. Thuật toán ở đây là hợp đồng nghiệp vụ về tiền, không phải một lựa chọn giao diện.

### 6.3. Nhiều lớp ưu đãi

Xét độc lập một món giá 1.000.000 đồng: giảm trực tiếp 100.000 đồng, sau đó mã giảm 10% trên phần còn lại. Giảm mã là 90.000 đồng, giá thực trả 810.000 đồng. Nếu tính mã trên giá gốc thì giảm mã thành 100.000 đồng, giá thực trả 800.000 đồng. Chênh 10.000 đồng không phải lỗi làm tròn mà là lỗi thứ tự/cơ sở tính.

Bản chốt phải chỉ ra mỗi khoản tính trên cơ sở nào. Không cần lưu vô hạn các giá trị tạm không dùng đến, nhưng không được chỉ giữ tổng 190.000 đồng rồi mất cấu trúc hai lớp giảm.

### 6.4. Nguồn tài trợ là một chiều phân bổ khác

Giả sử MAY100 được cửa hàng tài trợ 60.000 đồng, nền tảng tài trợ 40.000 đồng. Trong ví dụ chính có thể lưu:

| Dòng | Cửa hàng tài trợ | Nền tảng tài trợ | Tổng giảm MAY100 |
|---|---:|---:|---:|
| A | 32.727 | 21.818 | 54.545 |
| B | 27.273 | 18.182 | 45.455 |
| Tổng | 60.000 | 40.000 | 100.000 |

Nguồn tài trợ không thay đổi số tiền giảm khách nhìn thấy. Khi chia sâu xuống đơn vị, phải bảo đảm đồng thời tổng theo đơn vị và tổng theo nguồn. Ví dụ A-1 có thể nhận 16.364 đồng từ cửa hàng và 10.909 đồng từ nền tảng; A-2 nhận 16.363 đồng và 10.909 đồng. Tổng vẫn khớp dòng A.

Không làm tròn hai chiều độc lập rồi mặc định các tổng sẽ tự khớp. Nếu cần ma trận phân bổ, hệ thống phải có quy tắc xử lý phần dư có ràng buộc để giữ cả tổng hàng và tổng cột. Với cửa hàng không cần đối soát nguồn tài trợ, không tự thêm mô hình phức tạp; nhưng một khi dữ liệu đó quyết định khoản phải thu của các bên thì nó phải được cố định như các phân bổ khác.

## 7. Một hợp đồng dữ liệu minh họa

Dưới đây là bản ghi rút gọn nhưng nhất quán của ví dụ. Nó minh họa hình dạng dữ liệu nghiệp vụ, không áp đặt cấu trúc API hoặc cơ sở dữ liệu. Các bản cấu hình được tham chiếu như `MAY100-v3` và `RETURN-KEEP-v2` phải là bản bất biến, còn truy cập được; nếu không bảo đảm điều đó thì cần nhúng đủ nội dung đã dùng vào bản chốt.

```json
{
  "orderId": "DH-26001",
  "orderRevision": 1,
  "pricingSnapshotId": "PS-26001-1",
  "sourceQuoteId": "Q-26001-7",
  "currency": "VND",
  "minorUnitExponent": 0,
  "priceConvention": "TAX_INCLUDED_NO_SEPARATE_TAX_IN_EXAMPLE",
  "evaluatedAt": "2026-12-01T10:00:00+07:00",
  "committedAt": "2026-12-01T10:00:03+07:00",
  "allocationPolicy": "LARGEST_REMAINDER_LINE_THEN_UNIT-v1",
  "tieBreak": "LINE_ID_THEN_UNIT_INDEX_ASC",
  "postPurchasePolicyRef": "RETURN-KEEP-v2",
  "applications": [
    {
      "applicationId": "APP-DIRECT-A",
      "ruleRef": "AO-X-DIRECT-v1",
      "type": "PRODUCT_DISCOUNT",
      "targetLineIds": ["A"],
      "unitDiscount": 50000,
      "quantity": 2,
      "appliedAmount": 100000
    },
    {
      "applicationId": "APP-MAY100",
      "ruleRef": "MAY100-v3",
      "type": "ORDER_MERCHANDISE_DISCOUNT",
      "code": "MAY100",
      "basisType": "ELIGIBLE_MERCH_AFTER_PRODUCT_BEFORE_ORDER",
      "thresholdOperator": "GTE",
      "thresholdAmount": 1000000,
      "observedBasis": 1100000,
      "conditionPassed": true,
      "qualifyingLineIds": ["A", "B"],
      "recipientLineIds": ["A", "B"],
      "excludedLines": [{"lineId": "C", "reason": "OUT_OF_SCOPE"}],
      "benefitType": "FIXED_AMOUNT",
      "benefitAmount": 100000,
      "appliedAmount": 100000,
      "stackedAfter": ["APP-DIRECT-A"],
      "postReturnThresholdPolicy": "KEEP_ORIGINAL_ALLOCATION",
      "lineAllocations": [
        {"lineId": "A", "weight": 600000, "amount": 54545},
        {"lineId": "B", "weight": 500000, "amount": 45455}
      ],
      "fundingTotals": {"merchant": 60000, "platform": 40000}
    },
    {
      "applicationId": "APP-SHIP30",
      "ruleRef": "SHIP30-v2",
      "type": "SHIPPING_DISCOUNT",
      "chargeId": "SHIP-1",
      "originalCharge": 40000,
      "appliedAmount": 30000,
      "customerCharge": 10000
    }
  ],
  "units": [
    {"lineId": "A", "unitId": "A-1", "sku": "AO-X", "gross": 350000,
     "productDiscount": 50000, "orderDiscount": 27273, "net": 272727},
    {"lineId": "A", "unitId": "A-2", "sku": "AO-X", "gross": 350000,
     "productDiscount": 50000, "orderDiscount": 27272, "net": 272728},
    {"lineId": "B", "unitId": "B-1", "sku": "TUI-Y", "gross": 500000,
     "productDiscount": 0, "orderDiscount": 45455, "net": 454545},
    {"lineId": "C", "unitId": "C-1", "sku": "BINH-Z", "gross": 200000,
     "productDiscount": 0, "orderDiscount": 0, "net": 200000}
  ],
  "totals": {
    "merchandiseGross": 1400000,
    "productDiscount": 100000,
    "orderMerchandiseDiscount": 100000,
    "merchandiseNet": 1200000,
    "shippingGross": 40000,
    "shippingDiscount": 30000,
    "shippingNet": 10000,
    "amountDue": 1210000
  }
}
```

Ví dụ không bật giới hạn lượt dùng cho MAY100 nên không có bản giữ suất trong bản ghi này. Khi có giới hạn, phải thêm liên hệ đến bản giữ/xác nhận phù hợp; không lấy việc ví dụ thiếu trường đó làm lý do bỏ qua kiểm soát ở chương trình có hạn mức.

Trong triển khai thực tế, nếu nhiều ưu đãi cùng loại có thể áp dụng cho một đơn vị, trường gộp `orderDiscount` chỉ nên là tổng tiện đọc. Cần giữ các khoản chi tiết theo `applicationId` để đảo, giải thích hoặc đối soát đúng chương trình. Tương tự, bảng nguồn tài trợ chi tiết ở mục trước phải có nơi lưu hoặc tham chiếu bất biến nếu nghiệp vụ thực sự dùng nó. Hợp đồng rút gọn không cho phép bỏ mất chi tiết bắt buộc của một trường hợp phức tạp hơn.

## 8. Từ báo giá đến chốt đơn: không để kết quả tạm trở thành lịch sử sai

### 8.1. Giỏ hàng thay đổi phải được đánh giá lại đúng phạm vi

Báo giá nên gắn với phiên bản giỏ hàng, địa chỉ/kênh có liên quan và hạn hiệu lực. Những thay đổi sau có thể làm mất hiệu lực kết quả cũ:

- Tăng/giảm số lượng hoặc thay biến thể làm thay đổi cơ sở ngưỡng và số lượng nhận giảm.
- Đổi địa chỉ khiến ưu đãi phí vận chuyển không còn áp dụng.
- Mã hết hiệu lực hoặc hết suất trước khi có cam kết hợp lệ.
- Khách đổi phương thức thanh toán trong chương trình yêu cầu một phương thức cụ thể.

Nếu cửa hàng bảo đảm giá trong thời hạn báo giá thì cần cơ chế và chính sách bảo đảm đó; không được vừa hứa giữ giá vừa lấy cấu hình mới để từ chối âm thầm. Nếu báo giá chỉ là dự kiến, thay đổi tổng phải trả hoặc quyền lợi cần được hiển thị để khách xác nhận trước khi tạo đơn theo giá mới.

### 8.2. Dòng chảy cam kết

```mermaid
flowchart TD
    A[Giỏ hàng và phiên bản đầu vào] --> B[Báo giá cùng kết quả ưu đãi dự kiến]
    B --> C[Khách xác nhận đặt hàng]
    C --> D{Đầu vào và quyền giữ còn hợp lệ?}
    D -->|Không| E[Báo lại giá hoặc từ chối có lý do]
    D -->|Có| F[Xác nhận số lượng và quyền ưu đãi cần thiết]
    F --> G{Cam kết nghiệp vụ thành công?}
    G -->|Không| H[Không tạo quyền lợi cuối cùng; xử lý giải phóng giữ]
    G -->|Có| I[Tạo đơn và bản chốt phân bổ bất biến]
    I --> J[Thanh toán và thực hiện đơn theo chính sách đã chốt]
    J --> K[Hủy hoặc trả tạo sự kiện điều chỉnh có tham chiếu]
```

Sơ đồ không yêu cầu mọi hệ thống nằm trong một giao dịch cơ sở dữ liệu. Nó yêu cầu **tính nhất quán nghiệp vụ**: không được có hai đơn đều hưởng một quyền chỉ dành cho một đơn, không để giữ suất mồ côi kéo dài, và không công bố đơn đã chốt trong khi thiếu phân bổ cần thiết. Nếu dùng nhiều dịch vụ, cần trạng thái trung gian, cách xử lý thất bại và đối soát theo đúng cam kết đã định.

### 8.3. Hai khách cùng mua sản phẩm cuối

Giả sử chỉ còn một chiếc túi và còn một suất mã. Hai khách cùng nhận báo giá có túi và mã hợp lệ. Báo giá không phải bằng chứng rằng cả hai đã sở hữu hàng hoặc suất mã.

Tiêu chí nghiệp vụ cần phân biệt:

1. Khách nào giữ được tồn kho của chiếc cuối?
2. Khách ấy có đồng thời nhận được quyền ưu đãi theo chính sách không?
3. Nếu giữ được hàng nhưng không giữ được suất mã, hệ thống từ chối đơn hay yêu cầu chấp thuận giá mới?
4. Khách thua tranh chấp có được giải phóng mọi khoản giữ đã lấy trước đó không?

Không tạo một đơn giá đầy đủ khi khách chỉ xác nhận tổng đã giảm. Cũng không cho cả hai đơn cùng dùng mã rồi kỳ vọng hoàn tiền sau sẽ tự sửa sai. Khi điều kiện thay đổi trước mốc chốt, phải có kết quả rõ ràng trước khi cam kết với khách.

### 8.4. Khách bấm đặt hàng nhiều lần

Một lần gửi lại do mất mạng không được tạo thêm mã lần áp dụng, tiêu thêm lượt dùng, giữ thêm hàng hoặc đổi một đồng phần dư sang đơn vị khác.

Cần thống nhất khóa chống xử lý lặp cho **cùng ý định đặt hàng**, liên kết với phiên bản đầu vào và kết quả đã chấp nhận. Cùng khóa và cùng nội dung phải trả lại cùng đơn/bản chốt. Cùng khóa nhưng đổi số lượng, mã ưu đãi hoặc nội dung có ảnh hưởng đến giá phải bị từ chối do xung đột, hoặc yêu cầu ý định mới theo hợp đồng đã định; không âm thầm ghi đè kết quả cũ.

Khóa chống lặp không phải khóa cho mọi lần mua của một khách. Một lần mua thực sự mới cần định danh ý định mới để không bị nhầm với lần gửi lại. Khi hệ thống chưa biết lần trước đã cam kết hay chưa, cần tra cứu/khôi phục kết quả theo khóa trước khi tính lại như đơn mới.

### 8.5. Thanh toán và vận chuyển chỉ được tác động đúng quyền

- Nếu ưu đãi được xác nhận ở lúc thanh toán thành công, bản chốt lúc tạo đơn phải thể hiện đang có quyền giữ tạm và hạn giữ. Thanh toán đến muộn sau khi hết giữ cần nhánh xử lý rõ, không tự nhận vẫn còn quyền.
- Nếu cửa hàng cam kết giá ngay khi tạo đơn, thanh toán chậm không được tự thay giá theo cấu hình mới; xử lý hết hạn đơn phải theo chính sách đã chốt.
- Thay phương thức thanh toán có thể làm mất điều kiện ưu đãi thanh toán. Không sửa số tiền sau khi khách đã thanh toán mà không có quy trình điều chỉnh được chấp thuận.
- Chia kiện, đổi hãng vận chuyển hoặc giao một phần không được tự chia lại giảm tiền hàng. Chỉ các khoản phí/ưu đãi phí bị ảnh hưởng mới đi theo chính sách điều chỉnh liên quan.

Các điểm này cần hiện diện trong đặc tả vì chúng làm thay đổi trạng thái đơn hoặc quyền lợi khách, không phải để mở rộng bài thành thiết kế cổng thanh toán hay điều phối giao nhận.

## 9. Dùng bản chốt khi hủy và trả một phần

### 9.1. Không hoàn giá niêm yết thay cho số tiền đã trả

Với chính sách giữ nguyên phân bổ của DH-26001, khách trả A-1 và C-1 sau khi đủ điều kiện trả:

| Đơn vị trả | Giá gốc | Tổng giảm đã hưởng | Tiền hàng được hoàn |
|---|---:|---:|---:|
| A-1 | 350.000 | 50.000 + 27.273 | 272.727 |
| C-1 | 200.000 | 0 | 200.000 |
| Tổng | 550.000 | 77.273 | 472.727 |

Giảm trực tiếp và giảm mã không phải khoản khách đã trả nên không cộng chúng vào tiền hoàn. Cửa hàng trong ví dụ không hoàn phí vận chuyển khi trả một phần, nên tổng hoàn là **472.727 đồng**. Giá trị còn giữ là A-2 + B-1 = `272.728 + 454.545 = 727.273` đồng; cộng phí đã thu 10.000 đồng bằng 737.273 đồng. Kiểm tra: `1.210.000 - 472.727 = 737.273`.

Cơ sở MAY100 của phần giữ lại còn 800.000 đồng, thấp hơn ngưỡng ban đầu. Chính sách giữ nguyên phân bổ đã chốt quy định **không xét lại**, vì vậy không tự thu hồi giảm của A-2 và B-1.

### 9.2. Một chính sách xét lại ngưỡng sẽ cho kết quả khác

Để so sánh, xét một nhánh độc lập: chỉ trả A-1, các hàng khác giữ nguyên, và đơn ngay từ đầu đã chấp thuận chính sách xét lại ngưỡng sau trả. Khi đó:

```text
Cơ sở đủ điều kiện còn lại = 300.000 + 500.000 = 800.000 < 1.000.000
Giảm MAY100 đang gắn với hàng giữ lại = 27.272 + 45.455 = 72.727
Tiền hoàn theo phân bổ của A-1 = 272.727
Điều chỉnh thu hồi trên hàng giữ lại = 72.727
Tiền hoàn ròng = 272.727 - 72.727 = 200.000 VND
```

Khách giữ hàng có giá sau giảm trực tiếp là 1.000.000 đồng và phí 10.000 đồng; `1.210.000 - 200.000 = 1.010.000` đồng, khớp. Không trừ lại toàn bộ mã 100.000 đồng khỏi 272.727 đồng: phần mã 27.273 đồng của A-1 đã được loại trong giá thực trả của A-1, trừ thêm sẽ thu hồi hai lần phần ấy.

Nhánh so sánh không sửa chính sách của DH-26001. Nó cho thấy vì sao phải lưu chính sách sau mua: cùng giỏ hàng ban đầu nhưng hai chính sách hợp lệ có thể dẫn đến hai kết quả hoàn khác nhau. Quyền áp dụng chính sách nào phải được xác định trước, không do nhân viên chọn tùy kết quả có lợi cho bên nào.

Nếu phép điều chỉnh cho tiền hoàn âm hoặc đòi thu thêm từ khách, không tự tạo khoản thu chỉ vì công thức cho ra số âm. Cần nhánh chính sách riêng đã được chấp thuận, giới hạn quyền lợi và cách xử lý ngoại lệ; nếu chưa có thì dừng quyết định tự động và nêu rõ thiếu quy tắc.

### 9.3. Không phân bổ lại hàng còn lại theo từng yêu cầu trả

Nếu A-1 đã hoàn 272.727 đồng, sau đó A-2 được trả trong một lần khác, tiền hàng của A-2 vẫn là 272.728 đồng theo chính sách giữ nguyên. Không chia lại 54.545 đồng cho số lượng còn một rồi hoàn A-2 theo giá thấp hơn.

Hệ thống cần theo dõi đơn vị hoặc số lượng đã tiêu thụ quyền hoàn; số đang chờ xử lý cũng phải được giữ quyền để hai yêu cầu song song không cùng nhận tiền cho một chiếc áo. Các giới hạn cần tách:

- Số lượng đủ điều kiện trả và số lượng đã trả/đang xử lý.
- Tiền được hoàn theo đơn vị và chính sách.
- Tiền đã hoàn hoặc đang giữ để hoàn.
- Khoản thanh toán thực sự đã thu và còn có thể hoàn qua từng phương thức.

Kết quả tính quyền hoàn không phải bằng chứng cổng thanh toán đã hoàn thành. Lưu yêu cầu hoàn, kết quả tài chính và bản chốt nguồn riêng nhưng liên kết được, tránh cập nhật một trạng thái “đã hoàn” cho cả quá trình khi mới tính xong số tiền.

### 9.4. Hủy trước giao và trả sau giao không tự có cùng chính sách

Hủy khi chưa thu tiền có thể chỉ giảm nghĩa vụ thanh toán và giải phóng giữ, không phát sinh giao dịch hoàn tiền. Hủy sau thu tiền có thể cần hoàn. Lượt mã có được khôi phục, phần ngân sách nào được trả lại và lúc nào giải phóng tồn là các quyết định riêng.

Nếu hủy toàn bộ trước giao được khôi phục lượt mã, cần một sự kiện khôi phục tham chiếu đến lượt đã tiêu thụ/giữ. Không xóa bản chốt để mã “trông như chưa dùng”. Một lần gửi lại sự kiện hủy không được khôi phục lượt hai lần. Trả một phần cũng không tự giải phóng toàn bộ mã vốn đã mang lại quyền lợi cho phần hàng khách giữ.

## 10. Những đẳng thức và bất biến cần kiểm tra

### 10.1. Đúng theo tiền

Với phạm vi giá đã nêu trong bài, các đẳng thức sau phải cùng đúng:

```text
Tổng phân bổ của một lần áp dụng = số tiền thực áp dụng của lần ấy.
Tổng giảm cấp đơn trên đơn vị = tổng giảm cấp đơn trên dòng = giảm cấp đơn toàn đơn.
Tiền hàng sau giảm = tiền hàng gốc - giảm sản phẩm - giảm tiền hàng cấp đơn.
Phí sau giảm = phí gốc - giảm phí.
Số phải trả = tiền hàng sau giảm + phí sau giảm.
Tổng tài trợ chi tiết = tổng tiền giảm được tài trợ tương ứng.
```

Khoản giảm không được làm số tiền của đối tượng nhận thành âm trừ khi một loại quyền lợi riêng được đặc tả rõ là khoản ghi có ngoài giá hàng. Trong bài này không có loại ghi có đó. Miễn phí vận chuyển làm phí về 0, không làm phí âm để chuyển thành tiền giảm hàng.

Không dùng tổng các khoản giảm thuộc hai phạm vi khác nhau để kiểm tra một vế sai: giảm phí phải so với phí, giảm hàng phải so với hàng. Không cộng điểm thanh toán vào “tổng giảm” nếu điểm là phương tiện thanh toán trong mô hình đã chọn.

### 10.2. Đúng theo nguồn gốc

- Mọi phân bổ phải thuộc một lần áp dụng trong đúng bản chốt.
- Mọi dòng/đơn vị được nhận giảm phải tồn tại trong phiên bản đơn tương ứng.
- Cơ sở đã xét phải có thể đối chiếu với đầu vào được chốt, không đọc giá sản phẩm hiện tại.
- Mã cấu hình, chính sách và thuật toán phải dẫn đến bản bất biến hoặc có đủ nội dung nhúng để kiểm chứng.
- Bản điều chỉnh phải tham chiếu bản gốc và nêu lý do, không ghi đè các khoản cũ.

### 10.3. Đúng theo vòng đời

- Gửi lại cùng ý định không tăng số lần áp dụng hoặc tổng lượt sử dụng.
- Xử lý hủy/hoàn lặp không giải phóng cùng một quyền hoặc chi tiền lần thứ hai.
- Tổng số lượng đã hoàn và đang giữ quyền hoàn không vượt số lượng hợp lệ đã mua.
- Các quyền giữ hết hạn được giải phóng theo chính sách; trạng thái trung gian phải được đối soát.
- Khi có điều chỉnh, màn hình phải phân biệt tổng lúc mua, các điều chỉnh và số tiền còn lại, thay vì hiển thị một tổng mới như thể đó là lịch sử ban đầu.

Bất biến là điều phải được hệ thống bảo vệ, không chỉ là phép thử chạy một lần khi phát hành. Sai một đồng vẫn là sai nếu làm tổng phân bổ lệch với cam kết, và có thể nhân lên thành chênh lệch lớn khi đối soát nhiều đơn.

## 11. Tiêu chí nghiệm thu theo tình huống

Các tiêu chí dưới đây bám theo chính sách và dữ kiện đã nêu. Khi dùng cho cửa hàng khác cần thay dữ kiện, không giữ lại các con số trong khi đã đổi cơ sở tính.

| # | Tình huống | Kết quả cần quan sát |
|---:|---|---|
| 1 | Chốt giỏ A, B, C như ví dụ | Cơ sở MAY100 là 1.100.000, không phải 1.300.000 hoặc 1.400.000 |
| 2 | Phân bổ MAY100 ở giỏ đó | A nhận 54.545; B nhận 45.455; C nhận 0; tổng bằng 100.000 |
| 3 | Chia dòng A thành hai đơn vị logic | A-1 nhận giảm mã 27.273; A-2 nhận 27.272 theo khóa ổn định |
| 4 | Đảo thứ tự hiển thị A và B sau chốt | Các phân bổ và số phải trả không đổi |
| 5 | Xem tổng của đơn đã chốt | Tiền hàng 1.200.000; phí 10.000; phải trả 1.210.000 |
| 6 | Sửa MAY100 thành mã chỉ giảm 80.000 sau khi đơn chốt | Đơn cũ vẫn giữ lợi ích 100.000 và tham chiếu v3 |
| 7 | Chuyển C vào nhóm được giảm sau khi chốt | Đơn cũ không tự nhận thêm giảm, C vẫn có phân bổ 0 |
| 8 | Cơ sở đủ điều kiện đúng 1.000.000 theo luật GTE | Đạt ngưỡng; ở 999.999 thì không đạt |
| 9 | Dòng không thuộc phạm vi làm tổng giỏ vượt ngưỡng | Không được dùng giá trị dòng đó để đạt ngưỡng MAY100 |
| 10 | Khoản giảm lý thuyết vượt giá trị còn được giảm | Tiền giảm thực tế bị giới hạn theo luật, không tạo giá âm |
| 11 | Không còn đối tượng nhận hoặc tổng trọng số bằng 0 | Không chia cho 0, không ghi phân bổ tùy ý cho dòng ngoài phạm vi |
| 12 | Gửi lại yêu cầu đặt cùng khóa, cùng nội dung | Trả lại cùng đơn và bản chốt, không tiêu thêm hàng/lượt mã |
| 13 | Cùng khóa nhưng đổi số lượng | Báo xung đột theo hợp đồng; không sửa bản chốt đã chấp nhận |
| 14 | Hai khách tranh chiếc hàng cuối | Không có hai đơn cam kết cùng một lượng tồn khả dụng |
| 15 | Hai đơn tranh suất mã cuối | Không cả hai cùng tiêu suất; bên không có quyền được báo lại trước cam kết giá mới |
| 16 | Giữ hàng thành công nhưng giữ ưu đãi thất bại | Không âm thầm tạo đơn giá cao hơn; quyền giữ không còn cần phải được xử lý giải phóng |
| 17 | Báo giá hết hạn trước khi chốt, không có bảo đảm giá | Đánh giá lại và yêu cầu xác nhận nếu tổng/quyền lợi thay đổi |
| 18 | Thanh toán đến sau hạn giữ ưu đãi | Đi theo nhánh hết hạn đã định, không tự lấy cấu hình hiện tại gắn vào đơn cũ |
| 19 | Trả A-1 và C-1 theo chính sách giữ nguyên | Quyền hoàn tiền hàng là 472.727; không tự hoàn phí hay khôi phục mã |
| 20 | Sau đó trả A-2 trong một lần hợp lệ khác | Đơn vị A-2 vẫn có giá trị tiền hàng 272.728, không chia lại giảm của A |
| 21 | Hai yêu cầu hoàn cùng nhắm A-1 | Chỉ một quyền hoàn được tiêu thụ; yêu cầu còn lại không chi trùng |
| 22 | Phát lại sự kiện hủy đã xử lý | Không giải phóng lượt dùng hoặc ngân sách lần hai |
| 23 | Chia đơn thành hai kiện nhưng không đổi quyền lợi phí | Không thay phân bổ giảm tiền hàng của từng đơn vị |
| 24 | Đối soát tài trợ MAY100 | Tổng cửa hàng 60.000, nền tảng 40.000; tổng từng dòng khớp tiền giảm dòng |

Tình huống cạnh tranh phải được thử bằng các yêu cầu thực sự chồng lấp hoặc mô phỏng tương đương có kiểm soát. Thử tuần tự hai lần rồi thấy lần hai bị từ chối chưa chứng minh xử lý đúng cuộc đua ở suất cuối.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách khắc phục |
|---|---|---|
| Chỉ lưu mã ưu đãi | Không giải thích được đơn sau khi luật đổi | Lưu phiên bản bất biến, kết quả đánh giá và số giảm thực áp dụng |
| Chỉ lưu tổng giảm toàn đơn | Không tính được trả một phần một cách nhất quán | Có chi tiết theo lần áp dụng, dòng và đơn vị hoặc quy tắc tái tạo bất biến |
| Dùng giá trị cả giỏ để xét mã chỉ dành cho một nhóm hàng | Dòng ngoài phạm vi giúp đơn đạt ngưỡng sai | Tách tập xét ngưỡng, tập nhận giảm và cơ sở đã dùng |
| Tính mã sau mua bằng bộ máy luật hiện tại | Quyền lợi đơn cũ thay đổi theo cấu hình mới | Tra bản chốt và chính sách sau mua của chính đơn |
| Làm tròn từng dòng độc lập | Tổng dòng lệch tổng ưu đãi | Có thuật toán phần dư và khóa hòa ổn định |
| Dùng thứ tự mảng hiện tại để gán phần dư | Cùng đơn nhưng số hoàn khác khi sắp xếp lại | Dùng mã dòng/đơn vị bền vững |
| Chia lại mã theo phần hàng còn lại sau mỗi lần trả | Lần trả sau chịu mất hoặc được thêm tiền vô cớ | Giữ phân bổ gốc; điều chỉnh chính sách tách riêng |
| Thu hồi cả mã sau khi đã hoàn theo giá ròng | Trừ hai lần phần ưu đãi của hàng trả | Tách giảm gắn với hàng trả và giảm cần thu hồi trên hàng giữ |
| Gộp giảm phí vào giảm tiền hàng | Hoàn phí thành tiền hàng hoặc vượt phí đã thu | Tách đối tượng phí và quyền hoàn phí |
| Xem giữ suất là đã tiêu thụ lượt cuối cùng | Khách bỏ giỏ làm hết mã vĩnh viễn | Quản lý trạng thái giữ, xác nhận, hết hạn và đảo |
| Gửi lại yêu cầu tạo một lần áp dụng mới | Tiêu hai lượt mã, giữ hàng thừa hoặc tạo hai đơn | Liên kết khóa chống lặp với ý định và kết quả đã chấp nhận |
| Xóa ưu đãi khi hủy để “khôi phục” mã | Mất lịch sử và dễ khôi phục lặp | Ghi sự kiện đảo/khôi phục tham chiếu bản gốc |
| Lưu toàn bộ hồ sơ khách để chứng minh đủ điều kiện | Tăng dữ liệu riêng tư mà không tăng khả năng giải thích cần thiết | Chỉ lưu kết quả và bằng chứng tối thiểu liên quan đến luật |
| Chỉ kiểm tra tổng khách trả, bỏ qua nguồn tài trợ | Giá khách đúng nhưng đối soát các bên sai | Kiểm tra cả tổng phân bổ theo đối tượng và theo nguồn |

Câu hỏi kiểm tra nhanh cho một thiết kế: **nếu mọi cấu hình khuyến mãi hiện tại đều khác ngày mua, hệ thống có còn giải thích được đúng một đồng của đơn đã chốt không?** Nếu câu trả lời phụ thuộc vào việc “chạy lại luật mới rồi đoán”, bản chốt chưa đủ.

## Bài thực hành

Bốn bài dưới đây được sắp từ tính phân bổ cơ bản, xét biên phạm vi, xử lý cạnh tranh đến thiết kế tổng hợp; các bài độc lập với nhau. Không cộng dồn số lượng, tiền giảm hoặc kết quả hoàn giữa các bài. Mỗi bài cung cấp đủ dữ kiện và chính sách để tự giải; hãy làm trước khi mở phần đối chiếu.

### Bài 1 — Làm tròn đến đơn vị và hoàn nhiều lần

Đơn T1 chỉ có một dòng D gồm 3 sản phẩm giống nhau. Đơn giá gốc 100.000 đồng, không có giảm trực tiếp. Một ưu đãi cố định giảm 10.000 đồng cho cả dòng, không có phí vận chuyển và không có thuế tách riêng. Dùng phân bổ tỷ lệ theo giá, phần dư lớn nhất; hòa thì D-1, D-2, D-3 theo thứ tự. Chính sách trả giữ nguyên phân bổ, hoàn theo tiền thực trả của đơn vị. Đơn đã thanh toán đầy đủ.

Yêu cầu:

1. Chia 10.000 đồng xuống ba đơn vị và tính tổng phải trả.
2. Tính tiền hoàn khi lần đầu trả D-1, lần sau trả D-2 và D-3.
3. Nêu dữ liệu cần giữ để một lần gửi lại yêu cầu hoàn lần đầu không làm chi thêm tiền.

<details>
<summary>Đối chiếu bài 1</summary>

Mỗi đơn vị có phần giảm chưa làm tròn 3.333,333… đồng. Phần nguyên cộng lại 9.999 đồng, một đồng còn lại thuộc D-1 theo khóa hòa. Giảm cuối cùng: D-1 = 3.334; D-2 = 3.333; D-3 = 3.333. Tiền thực trả lần lượt 96.666; 96.667; 96.667, tổng **290.000 đồng**.

Lần đầu hoàn 96.666 đồng. Lần sau hoàn `96.667 + 96.667 = 193.334` đồng. Tổng hai lần là 290.000 đồng, bằng tiền hàng thực thu. Không chia lại 10.000 đồng cho hai đơn vị còn lại sau lần trả đầu.

Cần liên kết yêu cầu hoàn với đơn vị D-1, bản chốt nguồn, khóa chống lặp của ý định hoàn, số tiền đã xác định và trạng thái xử lý/giữ quyền. Cùng yêu cầu phát lại trả lại cùng kết quả thay vì tạo khoản hoàn mới. Một yêu cầu khác nhắm D-1 cũng bị chặn vì quyền của D-1 đã được sử dụng hoặc đang được giữ.

</details>

### Bài 2 — Tổng giỏ đủ lớn nhưng ngưỡng ưu đãi chưa đạt

Đơn dự kiến T2 có E là một sản phẩm đủ điều kiện, giá gốc 700.000 đồng và giảm trực tiếp 100.000 đồng; F cũng đủ điều kiện, giá 300.000 đồng, không giảm trực tiếp; G không thuộc phạm vi, giá 400.000 đồng. Mã N50 giảm 50.000 đồng nếu tổng các dòng đủ điều kiện **sau giảm trực tiếp, trước mã cấp đơn** từ 1.000.000 đồng. Không có ưu đãi khác. Phí vận chuyển thu đủ 20.000 đồng, không tham gia ngưỡng.

Yêu cầu:

1. Tính cơ sở ngưỡng và kết luận có áp dụng N50 không.
2. Tính số phải trả và nêu kết quả đánh giá cần lưu nếu đơn được chốt không có N50.
3. Nếu một tháng sau E tăng giá hoặc G được đưa vào nhóm tham gia, có thay kết quả đơn cũ không?

<details>
<summary>Đối chiếu bài 2</summary>

Cơ sở đúng là `(700.000 - 100.000) + 300.000 = 900.000` đồng, chưa đạt 1.000.000 đồng. Không dùng giá trước giảm của E, không cộng G và không cộng phí để làm đạt ngưỡng. N50 không được áp dụng.

Tiền hàng sau giảm trực tiếp là `600.000 + 300.000 + 400.000 = 1.300.000` đồng. Cộng phí 20.000 đồng, số phải trả là **1.320.000 đồng**.

Bản chốt không được ghi N50 là lợi ích đã hưởng. Khi cần giải thích mã khách đã nhập, lưu dấu vết đánh giá với cơ sở 900.000, ngưỡng 1.000.000, phạm vi E/F, phiên bản luật và lý do không đạt; số thực áp dụng là 0, không tạo phân bổ có tiền. Dấu vết mã bị từ chối là dữ liệu giải thích, phải tách khỏi danh sách khoản giảm đã áp dụng để không tính nhầm lượt dùng hoặc tổng giảm.

Thay giá E hoặc phân loại lại G sau ngày mua không làm thay đổi số phải trả và kết quả của đơn cũ. Chỉ một ý định mua mới hoặc điều chỉnh hợp lệ có quy trình riêng mới sử dụng điều kiện mới.

</details>

### Bài 3 — Suất cuối, giữ tạm và lần gửi lại

Chương trình LAST có đúng một suất còn lại, giảm 30.000 đồng. Trong tình huống này cửa hàng giữ suất trong 10 phút khi bắt đầu cam kết đơn, tiêu thụ khi đơn được chấp nhận; không cần chờ thanh toán. Chỉ còn một sản phẩm H giá 200.000 đồng và không có phí. Hai khách K và L cùng có báo giá 170.000 đồng. Báo giá không giữ suất và không giữ tồn. Khách chỉ chấp nhận tổng 170.000 đồng, chưa chấp nhận giá 200.000 đồng.

K thành công giữ cả chiếc H và suất LAST, đơn được chấp nhận. Phản hồi mạng đến K bị mất, K gửi lại cùng khóa đặt hàng, cùng nội dung. L cũng cố đặt. Sau đó K hủy toàn bộ trước thu tiền; chính sách đã chốt cho phép trả hàng vào tồn và khôi phục suất, mỗi quyền chỉ một lần. Sự kiện hủy được gửi đến hệ thống hai lần.

Yêu cầu:

1. Xác định kết quả với lần gửi lại của K và yêu cầu của L trong lúc đơn K còn hiệu lực.
2. Nêu các bằng chứng cần nối với bản chốt của K.
3. Xác định trạng thái tồn, suất ưu đãi và việc hoàn tiền sau khi cả hai bản sao sự kiện hủy được xử lý.

<details>
<summary>Đối chiếu bài 3</summary>

K phải nhận lại cùng đơn, cùng bản chốt 170.000 đồng và cùng lần áp dụng LAST. Không tạo đơn thứ hai, không giữ thêm sản phẩm hoặc tiêu thêm lượt. L không thể có đơn cam kết cho chiếc H hoặc suất LAST đang thuộc đơn K. Không được tự tạo cho L đơn 200.000 đồng vì L chưa chấp nhận số đó; hệ thống trả kết quả không thể chốt theo báo giá và lý do phù hợp.

Bản chốt K cần nối với báo giá/phiên bản đầu vào, khóa ý định đặt hàng, phiên bản LAST, khoản giảm 30.000 đồng cho đơn vị H, số phải trả 170.000 đồng, quyền giữ/xác nhận tồn, quyền giữ/tiêu thụ suất và chính sách hủy cho phép khôi phục. Các quyền có định danh riêng và liên hệ rõ để biết quyền nào đã được tiêu thụ hay đảo.

K chưa bị thu tiền nên hủy không sinh giao dịch hoàn tiền. Sau hủy hợp lệ, có một chiếc H khả dụng và một suất LAST được khôi phục. Bản sao sự kiện hủy thứ hai không tăng tồn lên hai hoặc suất lên hai. Đơn và bản chốt gốc vẫn tồn tại để giải thích quyền lợi đã được cam kết rồi bị hủy; sự kiện đảo lưu liên hệ nguồn. L chỉ có thể thử một ý định đặt hàng mới sau khi quyền đã thực sự khả dụng trở lại, không được mặc định đơn cũ của L tự chốt thành công.

</details>

### Bài 4 — Thiết kế bản chốt và quyền hoàn khi luật hiện tại đã đổi

Đơn T4 có dòng I gồm 2 sản phẩm, mỗi sản phẩm giá gốc 180.000 đồng và giảm trực tiếp 20.000 đồng; J gồm 1 sản phẩm giá 240.000 đồng, không giảm trực tiếp; K gồm 1 sản phẩm giá 90.000 đồng, không thuộc phạm vi mã. Mọi tiền là VND nguyên đồng, giá đã gồm thuế, không có thuế tách riêng.

Báo giá Q-T4-9 dùng SAVE56-v2: chỉ I/J góp ngưỡng và nhận giảm; cơ sở sau giảm trực tiếp, trước mã cấp đơn phải từ 500.000 đồng; giảm cố định 56.000 đồng. Phân bổ theo tỷ lệ cơ sở còn lại, phần dư lớn nhất, hòa theo mã dòng rồi chỉ số đơn vị tăng dần. Thứ tự là giảm trực tiếp → SAVE56 → giảm phí. Phí gốc 30.000 đồng hưởng giảm phí độc lập 20.000 đồng, không góp ngưỡng mã. Không có ưu đãi khác hoặc giới hạn lượt dùng. RETURN-T4-v1 giữ nguyên phân bổ, không xét lại ngưỡng khi trả một phần, không hoàn phí và không khôi phục mã cho lần trả này.

Khách xác nhận Q-T4-9 bằng ý định OI-T4-1; tồn được xác nhận đủ và đơn T4 đã chốt PS-T4-1. Khách gửi lại đúng OI-T4-1, cùng đầu vào vì mất phản hồi. Đơn được thu đủ và giao đủ. Sau đó quản trị sửa mã hiện tại thành SAVE56-v3, ngưỡng 700.000 đồng và đưa K vào nhóm tham gia. Khách yêu cầu trả I-1 và K-1 bằng R-T4-1, đủ điều kiện; chưa đơn vị nào được hoàn hoặc đang giữ quyền hoàn. Yêu cầu R-T4-1 cũng bị gửi lại trước khi nhà cung cấp trả kết quả hoàn rõ ràng.

Yêu cầu:

1. Lập bảng cơ sở, phân bổ SAVE56 và giá ròng của I-1, I-2, J-1, K-1; tính tiền hàng và tổng phải trả.
2. Đề xuất một bộ trường dữ liệu tối thiểu đủ chứng minh điều kiện, phân bổ và chính sách sau mua của T4; không cần viết API hay mã chương trình.
3. Tính quyền hoàn R-T4-1, số tiền cửa hàng còn giữ khi hoàn thành công, và giải thích vai trò của SAVE56-v3.
4. Viết ba tiêu chí Given–When–Then cho gửi lại đặt hàng, gửi lại hoàn trong lúc chưa rõ kết quả và yêu cầu hoàn mới cùng nhắm I-1.

<details>
<summary>Đáp án gợi ý bài 4</summary>

**1. Tiền đã chốt.** I sau giảm trực tiếp là 320.000, J là 240.000; cơ sở 560.000 đạt ngưỡng 500.000. K không góp ngưỡng, không nhận giảm. SAVE56 phân bổ I = 32.000 và J = 24.000, không có phần dư. Hai đơn vị I nhận 16.000 mỗi đơn vị.

| Đơn vị | Giá gốc | Giảm trực tiếp | Giảm SAVE56 | Giá ròng |
|---|---:|---:|---:|---:|
| I-1 | 180.000 | 20.000 | 16.000 | 144.000 |
| I-2 | 180.000 | 20.000 | 16.000 | 144.000 |
| J-1 | 240.000 | 0 | 24.000 | 216.000 |
| K-1 | 90.000 | 0 | 0 | 90.000 |
| Tổng | 690.000 | 40.000 | 56.000 | 594.000 |

Phí còn 10.000, tổng phải trả **604.000 đồng**. Dòng I giảm 32.000 không phải mỗi chiếc giảm 32.000; cần phân biệt số tiền cấp dòng và cấp đơn vị.

**2. Bản chốt tối thiểu.** Giữ T4/phiên bản đơn, PS-T4-1, Q-T4-9, thời điểm xét/chốt, VND nguyên đồng và quy ước giá; mã dòng/đơn vị, số lượng, giá gốc và giảm trực tiếp. Lần áp dụng SAVE56 phải tham chiếu bản bất biến v2, cơ sở 560.000, ngưỡng GTE 500.000, tập xét/nhận I/J, K bị loại, thứ tự áp dụng, lợi ích thực 56.000, phương pháp/khóa hòa và các phân bổ trong bảng. Khoản giảm phí riêng giữ phí gốc 30.000, giảm 20.000, phí ròng 10.000. Lưu tổng tiền, RETURN-T4-v1 và liên kết ý định OI-T4-1, xác nhận tồn, khoản thu. R-T4-1 tham chiếu bản chốt, I-1/K-1, số tiền, quyền đang giữ/đã dùng, định danh ý định hoàn và trạng thái kết quả tài chính. Các tham chiếu luật/chính sách phải đọc được và bất biến; không sao chép hồ sơ khách không cần thiết.

**3. Quyền hoàn.** I-1 là 144.000 và K-1 là 90.000 nên hoàn **234.000 đồng**, không hoàn phí. Số tiền còn giữ sau hoàn thành công là `604.000 - 234.000 = 370.000`, bằng I-2 144.000 + J-1 216.000 + phí 10.000. Cơ sở đủ điều kiện của hàng giữ chỉ còn 400.000 nhưng RETURN-T4-v1 không xét lại ngưỡng. SAVE56-v3 không làm thay đổi đơn cũ; cũng không cấp giảm mới cho K chỉ vì K vừa được đưa vào nhóm.

**4. Tiêu chí hành vi.**

| Given | When | Then |
|---|---|---|
| OI-T4-1 đã chốt T4/PS-T4-1 với tổng 604.000 | Gửi lại cùng ý định, cùng nội dung | Trả đúng T4/PS-T4-1 và phân bổ cũ, không thêm đơn hay lần áp dụng |
| R-T4-1 đã giữ quyền I-1/K-1, kết quả tài chính chưa rõ | Gửi lại R-T4-1 | Trả cùng yêu cầu/trạng thái chờ xác minh với quyền 234.000; không tạo khoản chi độc lập hoặc ghi đã hoàn thành công |
| I-1 đang giữ quyền trong R-T4-1 hoặc đã được hoàn | Một ý định hoàn khác cùng nhắm I-1 | Không cấp quyền chi trùng I-1; trả lý do đang xử lý/đã sử dụng và tham chiếu yêu cầu liên quan theo hợp đồng |

Các tiêu chí giữ cùng định danh cho lần thử lại vì lỗi mạng không tạo thêm quyền lợi. Nếu nội dung thay đổi trên cùng khóa, phải báo xung đột thay vì ghi đè dữ liệu đã chấp nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lưu đúng mã chương trình nhưng không có phiên bản luật vẫn chưa đủ chứng minh ưu đãi của đơn?
2. Tập góp ngưỡng và tập nhận giảm có bắt buộc luôn giống nhau không? Cần lưu gì nếu chúng khác nhau?
3. Vì sao số tiền của một lần áp dụng phải được xác định trước khi chia phần dư xuống dòng?
4. Khi chia đơn thành hai kiện giao hàng, điều gì được giữ nguyên và điều gì có thể cần điều chỉnh?
5. Vì sao cùng SKU có thể có hai giá trị tiền hàng được hoàn lệch một đồng mà vẫn đúng?
6. Vì sao một khoản hoàn đang chờ kết quả phải được phân biệt với khoản hoàn thất bại đã xác định?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. **Mã không đóng băng nội dung.** Quản trị có thể sửa ngưỡng, phạm vi, thứ tự và lợi ích trên cùng mã. Cần phiên bản/bản băm trỏ tới cấu hình bất biến hoặc nội dung đã dùng được nhúng đủ, cộng đầu vào và kết quả của chính đơn để không diễn giải bằng luật mới.
2. **Không bắt buộc.** Một chương trình có thể dùng giá trị một nhóm để mở quyền giảm cho nhóm khác. Phải lưu riêng tập xét, cơ sở đã quan sát, tập nhận và kết quả phân bổ; chỉ lưu một danh sách sẽ khiến vừa xét ngưỡng sai vừa trả nhầm tiền.
3. **Tổng lợi ích là ràng buộc của phép chia.** Trần chương trình và giá trị còn được giảm quyết định D thực áp dụng; sau đó các phân bổ nguyên phải cộng đúng D. Chia trước rồi cắt/làm tròn tùy từng dòng có thể làm tổng sai hoặc vượt giá trị nhận.
4. **Phân bổ giảm tiền hàng theo đơn vị đã chốt giữ nguyên.** Phí vận chuyển/giảm phí chỉ thay nếu chính sách điều chỉnh đã chấp thuận cho phép và có bản ghi liên kết nguồn. Số kiện thay đổi không tự tạo một cơ sở mới để chia lại mã hàng.
5. **Phần dư nguyên đồng phải có nơi nhận xác định.** Hai đơn vị cùng giá có thể được gán giảm lệch một đồng theo khóa hòa bền vững. Đúng khi tổng khớp, không phân bổ lại sau mua và mỗi quyền hoàn chỉ được dùng một lần, không phải khi giao diện ép mọi đơn vị có cùng số tiền.
6. **Chưa rõ kết quả không chứng minh chưa chi tiền.** Cần giữ quyền, tra cứu/đối soát cùng ý định trước khi thử lại. Chỉ khi thất bại đã được xác định mới áp dụng nhánh thử lại/giải phóng quyền theo chính sách, nếu không có thể vừa chi hai lần vừa ghi nhận sai trạng thái.

</details>

## Checklist nghiệm thu

- [ ] Xác định được mốc chốt và ý nghĩa giá dự kiến so với quyền lợi đã cam kết cho khách.
- [ ] Truy xuất được phiên bản luật/chính sách bất biến hoặc nội dung đã nhúng đủ, không phụ thuộc cấu hình hiện tại.
- [ ] Tách tập xét ngưỡng và tập nhận giảm; ghi rõ cơ sở trước/sau từng lớp ưu đãi, dấu so sánh và trường hợp đúng ngưỡng.
- [ ] Mọi phân bổ trỏ tới đúng lần áp dụng và mã dòng/đơn vị ổn định trong phiên bản đơn tương ứng.
- [ ] Tổng phân bổ theo dòng, đơn vị và nguồn tài trợ cần thiết khớp lợi ích thực; phần dư có khóa hòa xác định.
- [ ] Không tạo giá âm, chia cho không hoặc phân bổ cho dòng ngoài phạm vi khi không còn cơ sở hợp lệ.
- [ ] Tổng hàng, giảm hàng, phí, giảm phí và số phải trả được đối chiếu riêng, không gộp sai phạm vi.
- [ ] Tranh hàng hoặc suất mã cuối không tạo hai cam kết trên một quyền; thất bại từng phần có nhánh xử lý quyền giữ.
- [ ] Cùng ý định đặt hàng và cùng nội dung trả đúng kết quả cũ; cùng khóa khác nội dung không ghi đè bản chốt.
- [ ] Tính hoàn từng đơn vị theo chính sách sau mua đã chốt, không thu hồi hai lần ưu đãi hoặc hoàn phí ngoài quyền.
- [ ] Yêu cầu hoàn, quyền đang giữ/đã dùng và kết quả tài chính được liên kết; gửi lại, cạnh tranh và kết quả chưa rõ không chi trùng.
- [ ] Thay cấu hình, đổi hạng khách, đổi nhóm hàng hoặc chia kiện sau chốt không sửa lịch sử; điều chỉnh hợp lệ có tham chiếu và lý do riêng.

## Kết luận

Lưu ưu đãi đã chốt không chỉ là ghi một mã giảm giá cạnh tổng tiền đơn. Đó là giữ lại **điều kiện đã xét, kết quả đã được cam kết, cách phân bổ đến đúng đối tượng và chính sách xử lý phần sau mua**. Khi bốn phần này nối được với nhau, hệ thống có thể giải thích giá phải trả, bảo vệ suất ưu đãi cuối cùng, xử lý gửi lại không tạo tác động lặp và hoàn đúng tiền cho từng phần đơn mà không viết lại lịch sử.

## Tài liệu tham khảo

1. [Shopify GraphQL Admin API — DiscountApplication](https://shopify.dev/docs/api/admin-graphql/latest/interfaces/DiscountApplication): Tra cách tách ý định/quy tắc áp dụng, thứ tự tính, phương pháp phân bổ và đối tượng tiền hàng hay phí vận chuyển; không đồng nhất chúng với số giảm cuối cùng trên từng dòng.
2. [Shopify GraphQL Admin API — DiscountAllocation](https://shopify.dev/docs/api/admin-graphql/latest/objects/DiscountAllocation): Tra số tiền phân bổ thực tế trên dòng hàng hoặc phí và liên hệ tới lần áp dụng nguồn, phục vụ thiết kế dấu vết từ ưu đãi tới đối tượng nhận.
3. [commercetools HTTP API — Orders](https://docs.commercetools.com/api/projects/orders): Tra mô hình Order, thông tin dòng hàng, giảm trên tổng giá, chế độ làm tròn, trạng thái thanh toán/vận chuyển và thông tin trả hàng để đối chiếu các nhóm dữ liệu cần tách.

Các tài liệu trên là mô hình tham khảo chính thức của từng nền tảng, không thay thế chính sách cửa hàng. Thuật toán phần dư, đơn vị logic, mốc cam kết và chính sách hoàn trong bài là lựa chọn thiết kế đã nêu cho tình huống học tập, không phải tuyên bố mọi nền tảng mặc định xử lý giống nhau.
