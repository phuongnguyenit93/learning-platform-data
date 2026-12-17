# Phân biệt tiền tệ niêm yết với tiền tệ thu tiền và hoàn tiền

> **Trọng tâm:** Phân biệt đồng định giá, đồng khách chấp thuận, đồng thu và đồng hoàn trên đúng dòng hàng và giao dịch. **Nguyên tắc cốt lõi:** Bảo toàn quyền thực trả lịch sử bằng nguyên tệ của từng nguồn tiền; đổi cách hiển thị, tỷ giá mua mới hoặc tiền quyết toán không tự sửa nghĩa vụ hoàn.

## Mục tiêu học tập

- Phân loại từng giá trị tiền theo vai trò, đồng tiền, đơn vị và phạm vi dòng/đơn/lần thu.
- Thiết kế hợp đồng báo giá quy đổi có chiều tỷ giá, phiên bản, hạn dùng và điểm chấp nhận rõ ràng.
- Tính và đối chiếu tiền thực trả, phần giảm giá phân bổ và quyền hoàn của một phần số lượng bằng đồng thu gốc.
- Đặc tả ngoại lệ khi đổi đồng, báo giá hết hạn, tranh chiếc cuối hoặc yêu cầu thu/hoàn được gửi lại.
- Kiểm chứng thông điệp và bằng chứng thu–hoàn mà không đánh đồng tiền tài khoản khách với quyết toán nhà bán.

Một cửa hàng có thể niêm yết chiếc áo bằng đồng Việt Nam, cho khách xác nhận tổng đơn bằng đô la Mỹ, rồi nhận tiền về tài khoản vận hành bằng một đồng tiền khác. Khi khách trả một chiếc trong dòng mua hai chiếc, câu hỏi không phải chỉ là “nhân với tỷ giá nào”. Trước hết phải biết cửa hàng đã cam kết khoản tiền nào, đã thu khoản tiền nào và nghĩa vụ hoàn đang gắn với phần hàng nào. Lấy giá niêm yết hiện tại để tính lại khoản hoàn có thể làm khách nhận thiếu, hoàn vượt thu hoặc khiến báo cáo trông cân bằng trong khi quyền lợi thực tế đã sai.

Bài học tập trung vào quyết định nghiệp vụ ở giỏ, dòng đơn, lần thu và lần hoàn của thương mại điện tử. Các tỷ giá, phí và chính sách dưới đây đều là **giả định học tập**, không phải tỷ giá thị trường, điều kiện mặc định của một cổng thanh toán hay tư vấn pháp lý. Nhóm phân tích phải xác nhận khả năng thực tế của phương thức thanh toán trước khi đưa chính sách vào vận hành.

## 1. Bốn lớp tiền cần gọi đúng tên

Không dùng một trường `currency` duy nhất cho mọi số tiền xuất hiện trong hành trình mua. Ít nhất cần tách các lớp sau:

| Lớp tiền | Câu hỏi nghiệp vụ | Đối tượng giữ căn cứ | Không được suy ra điều gì? |
|---|---|---|---|
| Tiền tệ niêm yết/định giá | Giá hàng và quy tắc giảm giá được xây dựng bằng đồng nào? | Bảng giá, chào bán, phiên bản giá | Không tự chứng minh đây là đồng thực tế sẽ thu |
| Tiền tệ khách xác nhận để thu | Khách chấp thuận trả tổng bao nhiêu, bằng đồng nào? | Báo giá cuối, bản xác nhận của khách, dòng đơn | Không đồng nghĩa ngân hàng phát hành ghi nợ cùng đồng đó |
| Tiền tệ giao dịch thu thực tế | Lần thanh toán thành công có số tiền và đồng nào? | Lần thu có tham chiếu, kết quả được xác nhận | Không lấy số hiển thị trên giỏ làm bằng chứng đã thu |
| Tiền tệ hoàn | Nghĩa vụ và giao dịch hoàn cho lần thu đang xét được ghi bằng đồng nào? | Dòng/lượng được trả, lần thu gốc, nghĩa vụ và kết quả hoàn | Không mặc định dùng đồng đang hiển thị lúc khách mở trang trả hàng |

Ngoài bốn lớp trực tiếp này còn hai lớp quan trọng để giải thích, nhưng không được trộn vào quyền lợi tiền hàng:

- **Tiền tệ quyết toán của nhà bán:** đồng tiền trung gian thanh toán hoặc đối tác chuyển về tài khoản nhà bán. Số quyết toán có thể đã trừ phí, có điều chỉnh tỷ giá hoặc thuộc một lô nhiều giao dịch.
- **Tiền tệ tài khoản của khách:** đồng tiền mà ngân hàng hoặc đơn vị cung cấp phương thức thanh toán dùng để ghi nợ/ghi có cho khách. Cửa hàng không được tự khẳng định số ghi có cuối cùng nếu không kiểm soát quy đổi ở lớp này.

Một ví dụ ngắn: giá gốc là 900.000đ sau ưu đãi; khách xác nhận và được thu **36,00 USD**. Đối với giao dịch này, 900.000đ là căn cứ định giá và 36,00 USD là khoản tiền được thu. Nếu khách dùng thẻ có tài khoản VND, số ngân hàng ghi nợ có thể khác 900.000đ. Điều đó không tự làm lần thu 36,00 USD thành một giao dịch thu VND.

## 2. Đặt tiền vào đúng sản phẩm, dòng đơn và giao dịch

### 2.1. Mã đồng tiền là một phần của giá trị

`36,00 USD` và `36,00 EUR` không phải hai cách viết của cùng một khoản. `900000 VND` cũng không thể cộng trực tiếp với `36 USD` rồi gọi là tổng đơn. Mỗi giá trị tiền cần ít nhất:

- Số tiền chính xác theo quy ước đơn vị đã công bố.
- Mã tiền tệ rõ ràng, không chỉ ký hiệu `$` hoặc một hình cờ.
- Vai trò của số tiền: đơn giá niêm yết, tiền hàng, tổng khách trả, đã thu, phải hoàn hay đã hoàn.
- Phạm vi: một đơn vị, một dòng, toàn đơn, một lần thu hoặc một lần hoàn.
- Căn cứ tạo ra số tiền: giá, ưu đãi, phí, thuế, quy đổi và quy tắc làm tròn tương ứng.

Trong bài này, mọi số USD đều được ghi tới hai chữ số thập phân; ví dụ `10,80 USD` tương ứng `1.080` đơn vị nhỏ nhất của USD theo quy ước dữ liệu trong bài. Mọi số VND trong ví dụ là số nguyên đồng. Không áp dụng máy móc “hai chữ số sau dấu phẩy” cho mọi đồng tiền mà hệ thống dự kiến hỗ trợ. Hợp đồng dữ liệu phải quy định đơn vị của từng đồng và kiểm tra đúng đơn vị mà đối tác nhận.

### 2.2. Không lấy giá của chào bán khác để đổi tiền

Một biến thể có hai nhà bán, hai giá và hai chính sách nhận tiền là hai chào bán khác nhau. Quy đổi giá rẻ của nhà bán S1 sang đồng tiền mà S2 hỗ trợ không làm khách có quyền mua ở S2 với giá đó.

Cần xác định đối tượng bán trước: biến thể nào, nhà bán nào, số lượng, kênh, nhóm khách và nơi nhận. Chỉ sau đó mới biết bảng giá nào hợp lệ, có được chuyển đồng hiển thị/thu hay không và ai chịu trách nhiệm cho nghĩa vụ hoàn.

Nếu một đơn gom nhiều nhà bán nhưng nền tảng thu hộ bằng một đồng, quyết định phân bổ nội bộ vẫn không được làm mất liên hệ giữa dòng hàng, lần thu và phần tiền có thể hoàn. Nếu phải thu riêng theo nhà bán bằng nhiều đồng, giao diện cần trình bày các khoản riêng; không dùng một con số “tổng” thiếu đồng tiền để che sự khác biệt.

## 3. Phân biệt đổi đồng hiển thị với đổi đồng thực thu

Một bộ chọn tiền tệ trên đầu trang có thể có ít nhất ba ý nghĩa. Nếu không chốt ý nghĩa, nhóm giao diện và nhóm thanh toán rất dễ xây hai hành vi khác nhau dưới cùng một nhãn.

| Hành vi | Điều thực sự thay đổi | Điều khách cần thấy | Khi nào cần xác nhận lại? |
|---|---|---|---|
| Chỉ quy đổi tham khảo | Cách trình bày giá ước tính | Đồng và tổng thực thu vẫn được nêu nổi bật; số tham khảo được gắn nhãn | Khi tổng thực thu hoặc điều kiện giao dịch thay đổi, không chỉ vì cách định dạng |
| Chọn bảng giá riêng theo thị trường/đồng | Nguồn giá áp dụng cho đúng chào bán | Giá mới, quyền ưu đãi, điều kiện và đồng thực thu | Trước đặt hàng nếu giá hoặc quyền lợi đã khác |
| Đổi đồng thực thu theo báo giá quy đổi | Khoản khách cam kết trả | Tổng chính xác bằng đồng mới, phạm vi giữ giá, phí thuộc cửa hàng nếu có | Trước lần chấp nhận giao dịch dùng đồng mới |

Không mặc định mọi bảng giá USD đều là giá VND chia tỷ giá. Nhà bán có thể thiết kế bảng giá riêng, bậc số lượng riêng hoặc làm tròn thương mại theo thị trường. Khi đó phải lưu nguồn giá USD được chọn, không tạo một tỷ giá giả để giải thích mọi chênh lệch.

Ngược lại, nếu hệ thống thực sự quy đổi từ bảng giá gốc, phải xác định rõ báo giá quy đổi có hiệu lực bao lâu, có áp dụng cho giỏ và lượng hiện tại hay không. Cụm “giá khoảng 36 USD” không đủ làm căn cứ thu chính xác 36 USD nếu khách chưa xác nhận tổng cuối.

**Ví dụ đối chứng:** khách xem một mặt hàng có giá tham khảo 12 USD nhưng trang thanh toán chỉ hỗ trợ thu 300.000 VND. Không được tạo đơn ghi đã xác nhận 12 USD rồi gửi yêu cầu thu 300.000 VND mà không thể hiện sự khác biệt. Hoặc giữ VND làm tiền giao dịch và ghi nhãn 12 USD là tham khảo, hoặc cung cấp luồng thu USD thực sự có xác nhận thích hợp.

## 4. Chốt hợp đồng quy đổi trước khi viết công thức

### 4.1. Tỷ giá phải có chiều và phạm vi

Giả định **1 USD = 25.000 VND**. Chuyển 900.000 VND sang USD trong ví dụ là:

`900.000 VND ÷ 25.000 VND/USD = 36,00 USD`.

Chiều ngược lại là `36,00 USD × 25.000 VND/USD`. Một trường `rate = 25000` không nói rõ chiều, đồng cơ sở và đồng đích nên chưa đủ để bàn giao. Cũng không được sử dụng tỷ giá của ngày hoàn để thay thế tỷ giá đã dùng khi khách chấp nhận trả 36,00 USD.

Hồ sơ quy đổi nên trả lời được:

| Thành phần | Ví dụ trong bài | Mục đích kiểm chứng |
|---|---|---|
| Đồng nguồn, đồng đích | VND → USD | Chặn đổi ngược chiều hoặc lẫn hai báo giá |
| Tỷ giá và chiều biểu diễn | 25.000 VND cho 1 USD | Tái hiện phép tính |
| Nguồn/phiên bản báo giá | Q-USD-101 của cửa hàng | Phân biệt hai báo giá cùng có số 25.000 |
| Phạm vi | Giỏ G1, phiên bản 7, hai A và một B | Không tái dùng cho lượng hoặc nội dung khác ngoài chính sách |
| Khoảng hiệu lực | Từ 09:00 tới trước 09:10, giờ Việt Nam, trong ca giả định | Có kết quả rõ ở biên đúng 09:10 |
| Chính sách sau chấp nhận | D1 chấp nhận trước hết hạn giữ nguyên 36,00 USD theo điều kiện đơn | Không định giá lại đơn chỉ vì đồng hồ vượt hạn báo giá |
| Đơn vị/làm tròn/phân bổ | USD tới cent, phân bổ để tổng dòng bằng tổng thu | Không lệch khoản hoàn từng phần |

### 4.2. Giá khóa không phải tồn đã giữ

Báo giá 36,00 USD còn hạn không chứng minh hai chiếc A vẫn còn. Ngược lại, đã giữ hai A không mặc nhiên khóa một tỷ giá nếu chính sách không có cam kết đó. Đặc tả cần tách bốn câu hỏi:

1. Giá và báo giá quy đổi còn được phép dùng không?
2. Tồn có thể giữ cho đúng dòng/lượng không?
3. Cửa hàng đã chấp nhận đơn và khóa điều kiện tiền ở điểm nào?
4. Kết quả thanh toán đã được xác nhận hay mới đang chờ?

Ví dụ một báo giá hết hạn đúng 09:10, đơn D1 đã được chấp nhận 09:09 và có hạn thanh toán 09:14: theo chính sách giả định của bài, khách có thể hoàn tất đúng 36,00 USD trong quyền đã nhận đến trước 09:14. Giỏ G2 chưa được chấp nhận lúc 09:10 phải lấy báo giá mới. Không lấy hạn báo giá để tự hủy D1 lúc 09:10, cũng không lấy D1 để bảo đảm tỷ giá cũ cho mọi giỏ khác.

Nếu tiền đến sau khi D1 hết quyền và đã hủy, ghi nhận tiền thực tế theo tham chiếu; không tự phục hồi đơn hoặc giữ thêm hàng. Quy trình xử lý tiền đến muộn cần xác định nghĩa vụ trả lại và theo dõi tới kết quả. Số tiền gắn lần thu đến muộn vẫn có đồng tiền cụ thể, không đổi sang đồng niêm yết cho dễ đối chiếu.

## 5. Tính giỏ nhiều dòng mà không mất khả năng hoàn một phần

### 5.1. Chốt thứ tự tính và phạm vi ưu đãi

Trong một chính sách mẫu, cửa hàng thực hiện:

1. Chọn giá hợp lệ của từng dòng bằng VND.
2. Tính tiền hàng trước ưu đãi theo lượng.
3. Xét quyền dùng ưu đãi trên đúng giỏ, phân bổ giảm giá về dòng/lượng.
4. Tính phí và thuế theo chính sách đã xác nhận; trong ca chính của bài, cả hai bằng không.
5. Quy đổi tổng và phân bổ tiền thực thu USD cho các dòng/lượng.
6. Cho khách xác nhận tổng USD và các điều kiện, rồi mới chấp nhận giao dịch.

Đó là **chính sách mẫu**, không phải mọi cửa hàng đều phải tính theo thứ tự này. Có nơi định giá trực tiếp bằng đồng thu, có ưu đãi ghi bằng đồng đó, có khoản phí tính sau chuyển đổi. Điều bắt buộc là thứ tự phải duy nhất, có thể giải thích và tái hiện; không dùng thứ tự này để hiển thị nhưng dùng thứ tự khác để thu.

Nếu ưu đãi là “giảm 100.000 VND”, cần chốt nó là một quyền giảm ở bảng giá VND được quy đổi cùng giỏ, hay là chiến dịch có giá trị riêng cho mỗi đồng thực thu. Không tự hiểu thành “giảm 100.000 USD” hoặc lấy con số `100000` rồi gắn đồng hiện tại.

### 5.2. Tổng dòng phải đối chiếu được với tổng thu

Không chỉ lưu giá trị VND rồi hy vọng lần hoàn sau chia lại sẽ cho đúng USD. Ít nhất phải bảo toàn phân bổ thực trả bằng đồng thu cho từng dòng và phần lượng có thể trả. Các bất biến trong bài gồm:

- Tổng tiền thực trả của các dòng và khoản phí/thuế thuộc phạm vi bằng tổng khách được thu, cùng đồng tiền.
- Tổng tiền hoàn thành công của một phần lượng không vượt quyền thực trả còn có thể hoàn của phần đó theo chính sách.
- Một lượng được trả không được sử dụng lại để lập hai nghĩa vụ hoàn độc lập.
- Một kết quả hoàn lặp không làm tăng tổng tiền đã hoàn.
- Phần tiền đang chờ kết quả phải được xét khi bảo vệ hạn mức hoàn; không chỉ trừ các khoản đã thành công rồi gửi khoản khác cho cùng nghĩa vụ.

Trường hợp đơn có nhiều lần thu, cần xác định phần thực trả được gắn với lần thu nào để hoàn đúng. Nếu một phương thức không hỗ trợ hoàn trực tiếp theo chính sách mong muốn, phải đi vào nhánh ngoại lệ đã được phê duyệt, không đổi đồng và gửi một chuyển khoản khác rồi gọi đó là hoàn của lần thu cũ mà không có liên hệ chứng từ.

### 5.3. Quy tắc làm tròn là một phần của quyền lợi

Giả định một tổng đã chốt là **1,00 USD**, phân bổ đều cho ba phần lượng có quyền lợi bằng nhau. Không thể ghi ba phần đều 0,33 USD rồi bỏ quên 0,01 USD. Một quy tắc mẫu là phân bổ 0,34 USD, 0,33 USD, 0,33 USD theo thứ tự lượng ổn định, lưu kết quả và dùng lại khi trả từng phần.

Nếu khách trả hai phần, cần biết cụ thể phần lượng/đơn vị nào thuộc hồ sơ hoàn, hoặc áp một thứ tự trích lượng đã được chốt và lưu. Sau khi phần 0,34 USD đã hoàn, hai phần còn lại tổng cộng chỉ có 0,66 USD tiền hàng có thể hoàn theo ví dụ. Không làm tròn lại cả hai thành 0,34 USD chỉ vì đã tạo hai yêu cầu riêng. Nếu loại hàng không theo dõi từng đơn vị, hệ thống vẫn cần cách phân bổ phần dư ổn định và truy vết được theo lượng đã trả.

## 6. Sản phẩm mẫu: niêm yết VND, thu USD, trả một trong hai chiếc

### 6.1. Dữ kiện độc lập của ca

Cửa hàng Mộc định giá bằng VND và hỗ trợ khách chọn thu USD. Giỏ G1 gồm:

| Dòng | Hàng và lượng | Đơn giá niêm yết áp dụng | Tiền hàng VND |
|---|---|---:|---:|
| D1-A | Hai áo A cùng biến thể, cùng chào bán | 300.000đ/chiếc | 600.000đ |
| D1-B | Một túi B | 400.000đ/chiếc | 400.000đ |
| Tổng | Ba đơn vị hàng | | 1.000.000đ |

Khách đủ quyền mã giảm 100.000đ cho giỏ có tiền hàng từ 900.000đ, phân bổ theo giá trị hàng trước giảm. Cả A và B đủ điều kiện; không có giảm giá dòng khác. Không có phí giao, thuế tính thêm, điểm thưởng, ví hoặc nhiều lần thu. Khi cửa hàng chấp thuận trả một phần sau giao, ưu đãi của lượng giữ lại được bảo lưu, không đánh giá lại ngưỡng mã.

Báo giá Q-USD-101 dùng **1 USD = 25.000 VND**, hiệu lực từ 09:00 tới trước 09:10. Khách chấp nhận tổng lúc 09:08; cửa hàng chấp nhận D1 và giữ đủ tồn lúc 09:09 với quyền thanh toán tới trước 09:14. Một lần thu P1 **36,00 USD** được xác nhận thành công lúc 09:11, trong quyền của D1. Hàng được giao đủ. Sau đó cửa hàng chấp thuận khách trả đúng **một A**; B và một A vẫn được giữ lại. Các nhánh được mô tả là độc lập nếu có ghi rõ, không cộng dồn sang ca này.

### 6.2. Từ tiền hàng VND tới số thực thu USD

| Khoản | Dòng A, lượng hai | Dòng B, lượng một | Toàn đơn |
|---|---:|---:|---:|
| Tiền hàng trước giảm | 600.000đ | 400.000đ | 1.000.000đ |
| Tỷ trọng phân bổ | 60% | 40% | 100% |
| Giảm giá phân bổ | 60.000đ | 40.000đ | 100.000đ |
| Thực trả theo giá gốc | 540.000đ | 360.000đ | 900.000đ |
| Thực trả USD tại báo giá gốc | 21,60 USD | 14,40 USD | 36,00 USD |
| Thực trả một đơn vị | 10,80 USD/A | 14,40 USD/B | Không cộng đơn giá để thay tổng |

Bằng chứng cần đủ để trả lời: P1 thu cho D1, bằng USD; D1 đã dùng báo giá nào; A nhận 60.000đ ưu đãi và 21,60 USD tiền thực trả; một A có quyền tiền hàng 10,80 USD theo chính sách mẫu.

Giá 300.000đ của A không phải khoản phải hoàn nguyên chiếc sau khi khách đã nhận giảm giá. 270.000đ là phần thực trả của một A trong căn cứ định giá, nhưng **không phải một lần hoàn VND** trong luồng đang xét. Nghĩa vụ hoàn của phần trả liên kết P1 là **10,80 USD**.

### 6.3. Tách nghĩa vụ hoàn, lệnh hoàn và kết quả hoàn

| Mốc | Bằng chứng đầu vào | Kết quả phải lưu/hiển thị |
|---|---|---|
| Chấp thuận trả một A | D1-A, lượng trả một, chính sách bảo lưu ưu đãi | Tạo quyền hoàn tiền hàng 10,80 USD; một A và B tiếp tục giữ quyền thực trả |
| Gửi yêu cầu RF1 | Liên kết P1, nghĩa vụ trả một A, số 10,80 USD | Trạng thái đang xử lý/chờ kết quả, không nói đã có tiền |
| Kết quả RF1 chưa rõ | Chưa có xác nhận thành công hoặc thất bại cuối | Giữ tham chiếu, đối soát trước khi gửi thao tác có thể tạo khoản hoàn thứ hai |
| RF1 được xác nhận thành công | Tham chiếu giao dịch hoàn thực tế | Ghi một khoản đã hoàn 10,80 USD, lượng đã hoàn tiền tương ứng một A |
| Kết quả thành công gửi lại | Cùng tham chiếu RF1 | Không tăng hoàn lũy kế và không mở thêm quyền hoàn cho cùng A |

Sau RF1 thành công, tổng còn giữ theo tiền hàng là **25,20 USD = 10,80 USD của một A + 14,40 USD của B**. Kiểm tra đối chiếu: **10,80 USD đã hoàn + 25,20 USD còn giữ = 36,00 USD đã thu**. Tồn của A được trả chỉ trở thành khả dụng sau đánh giá hàng trả theo chính sách kho; việc hoàn tiền không tự biến hàng thành có thể bán.

Nếu về sau khách trả B và cũng được chấp thuận theo đúng giả định trên, nghĩa vụ bổ sung cho B là 14,40 USD. Sau cả hai khoản hoàn thành công, hoàn lũy kế 25,20 USD, tiền hàng giữ lại 10,80 USD của một A. Đây là chuỗi tiếp theo được nêu rõ, không phải hai lần hoàn thay thế cho cùng một A.

### 6.4. Vì sao không dùng tỷ giá ngày trả?

Giả định ngày trả, một báo giá mua mới dùng **1 USD = 27.000 VND**. Lấy 270.000đ chia tỷ giá mới sẽ ra 10,00 USD, thiếu 0,80 USD so với quyền thực trả 10,80 USD của A trong D1. Giá mua mới của cửa hàng và khoản khách đã trả là hai căn cứ khác nhau.

Cũng không lấy 300.000đ chia 27.000 để ra một số rồi coi đó là tiền hoàn. Cách đó vừa bỏ giảm giá đã phân bổ vừa đổi tỷ giá, nên không tái hiện giao dịch nào khách đã chấp thuận. Quy tắc cốt lõi của ca là dùng phân bổ tiền thu gốc, không giải quyết sai lệch bằng cách chọn tỷ giá “có lợi hơn” tùy từng lần.

### 6.5. Gói đầu ra có thể bàn giao và chạy nghiệm thu

Bộ quy tắc dưới đây hoàn thiện hồ sơ ca D1 ở mục 6.1–6.4. Quy tắc thu/hoàn nói tới kết quả đã được đối tác xác nhận, không coi thao tác gửi yêu cầu là bằng chứng tiền đã chạy.

| Quy tắc | Cho trước | Khi | Kết quả và bằng chứng phải có |
|---|---|---|---|
| QT-01 — Chọn giá và đồng | G1 hai A, một B đủ điều kiện giảm; Q-USD-101 còn hạn | Khách xác nhận tổng và gửi R1 | Lưu G1 phiên bản 7, giảm A 60.000đ/B 40.000đ, tổng 900.000đ tương ứng 36,00 USD; khách thấy đồng thực thu USD, không chỉ một ký hiệu $ |
| QT-02 — Điểm chấp nhận | R1 tới lúc 09:09, đủ lượng và điều kiện | Cửa hàng nhận D1 và giữ hai A/một B | Chấp nhận một lần, lưu báo giá gốc, A 21,60 USD/B 14,40 USD và quyền thanh toán tới trước 09:14; không coi chỉ có báo giá là đã có tồn |
| QT-03 — Gửi lại và xung đột | D1 đã được tạo bởi R1 | R1 cùng nội dung đến lại; hoặc R1 đổi USD thành VND | Trường hợp đầu trả lại đúng D1/trạng thái hiện tại, không giữ hay thu thêm; trường hợp đổi đồng ghi xung đột nội dung, không tạo giao dịch mới dưới khóa cũ |
| QT-04 — Kết quả thu | D1 còn quyền thanh toán dù báo giá mua mới đã hết | Nhận P1 thành công 36,00 USD lúc 09:11 | Ghi một lần thu đúng D1, đồng, số và tham chiếu; dữ liệu 36,00 EUR không vượt kiểm tra chỉ vì bằng số; không sửa giá D1 theo báo giá mới |
| QT-05 — Quyền hoàn theo lượng | D1 giao đủ, cửa hàng chấp thuận trả một A; chưa có hoàn | Lập nghĩa vụ và gửi RF1 | Chỉ 10,80 USD gắn D1-A/lượng một/P1; tạm tính quyền còn lại 25,20 USD; RF1 chưa rõ kết quả thì giữ trạng thái chờ và chặn thao tác có thể hoàn trùng |
| QT-06 — Kết quả hoàn và đối chiếu | RF1 đang chờ, sau đó được xác nhận thành công | Nhận kết quả thành công RF1 hai lần | Một khoản đã hoàn 10,80 USD; giữ tiền hàng một A và B là 25,20 USD; tổng 36,00 USD khớp P1. Lần nhận thứ hai không tăng lượng trả, hoàn lũy kế hoặc tồn khả dụng |

Hồ sơ bàn giao gồm từ điển vai trò tiền ở mục 1–2, hợp đồng báo giá ở mục 4, bảng phân bổ ở mục 6.2, chuỗi trạng thái RF1 ở mục 6.3 và QT-01–QT-06. Nhóm kiểm thử dùng đúng một chuỗi D1 cho các chuyển tiếp trên; ca đối chứng sai đồng hoặc tranh tồn phải dùng dữ liệu độc lập, không cộng thêm tiền vào D1.

**Bốn điểm phân tích thiết kế:**

1. **Gắn đồng với vai trò và chủ thể:** 900.000 VND giải thích nguồn giá; P1 36,00 USD chứng minh tiền thu. Tách chúng ngăn giao diện tham khảo hoặc báo cáo EUR vô tình trở thành yêu cầu thu/hoàn.
2. **Khóa phân bổ tại cam kết:** A có hai đơn vị nhưng mỗi đơn vị đã mang quyền 10,80 USD. Lưu tiền dòng/lượng giúp trả một A mà không tính lại ngưỡng mã hoặc chọn tỷ giá ngày trả có lợi cho một bên.
3. **Tách quyền giá, tồn và thanh toán:** hạn Q-USD-101 là hạn tạo quyền mới; D1 có quyền riêng sau nhận. Tách hai mốc tránh vừa hủy sai đơn đã nhận, vừa nhận quá tồn chỉ vì báo giá còn hiệu lực.
4. **Tách nghĩa vụ với kết quả tiền:** RF1 có số phải hoàn trước khi có kết quả, nhưng chỉ được ghi đã hoàn sau xác nhận. Dấu vết cùng nghĩa vụ/tham chiếu ngăn nhấn lại ở màn hình khác tạo tiền hoàn lần hai.

**Nhánh ngoại lệ độc lập — tiền tới sau khi mất quyền:** tạo D-LATE với dữ kiện tiền giống D1 nhưng chưa có P1; quyền thanh toán kết thúc, đơn đã hủy hợp lệ rồi một khoản 36,00 USD tới muộn. Hệ thống ghi nhận đúng một khoản tiền thực đến, không phục hồi đơn, không giữ thêm hàng và không chuyển thành 900.000 VND chỉ để dễ đối chiếu. Trong chính sách mẫu, toàn bộ 36,00 USD không có hàng thực hiện phải được theo dõi thành một nghĩa vụ trả lại gắn khoản thu muộn; nếu chưa rõ kết quả trả lại thì đối soát tham chiếu trước thao tác tiếp theo. Khi thành công ghi hoàn 36,00 USD một lần; nhánh này không làm tổng hoàn của ca D1 tăng từ 10,80 lên 46,80 USD.

## 7. Đồng tiền của khách và của nhà bán không sửa nghĩa vụ hoàn

### 7.1. Khách có thể thấy số ghi có khác số tham khảo VND

Tiếp tục D1, giả định đơn vị phát hành phương thức thanh toán quy đổi lần thu 36,00 USD thành VND ở mức **26.000 VND/USD** và không có phí trong ví dụ: tài khoản khách bị ghi nợ **936.000đ**. Khi RF1 hoàn 10,80 USD, giả định nơi phát hành quy đổi ở mức **25.400 VND/USD**: số ghi có minh họa là **274.320đ**.

Cửa hàng vẫn ghi P1 = 36,00 USD và RF1 = 10,80 USD. Không sửa hoàn thành 270.000đ chỉ để khớp giá quy đổi trên trang trước mua, cũng không cam kết khách chắc chắn được ghi có 280.800đ vì đó là 10,80 × 26.000. Ví dụ chỉ minh họa có thể tồn tại hai lần quy đổi độc lập; nhóm phải xác nhận cách phương thức thanh toán thực tế xử lý tỷ giá và phí.

Thông điệp phù hợp với phạm vi cửa hàng kiểm soát: “Đã hoàn 10,80 USD cho giao dịch P1; tham chiếu RF1. Số tiền ghi có bằng đồng tiền tài khoản và phí quy đổi, nếu có, do đơn vị cung cấp phương thức thanh toán xử lý.” Nếu chính sách của cửa hàng hoặc nghĩa vụ áp dụng có bảo đảm riêng, phải thực hiện bảo đảm đó thay vì dùng câu giải thích để né trách nhiệm.

### 7.2. Phí và lỗ/lãi quy đổi của nhà bán là lớp riêng

Nhánh minh họa quyết toán cho P1, độc lập với cách tài khoản khách quy đổi:

- Đối tác quyết toán 36,00 USD sang EUR với mức giả định 0,92 EUR/USD: giá trị gộp 33,12 EUR.
- Phí đối tác giả định 0,72 EUR: số ròng về nhà bán 32,40 EUR.
- Khi hoàn 10,80 USD, giả định đối tác ghi nợ quy đổi 0,90 EUR/USD: 9,72 EUR; phí xử lý hoàn giả định 0,20 EUR làm tổng ghi nợ nhà bán 9,92 EUR.

Các con số EUR giúp đối soát vận hành, không đổi quyền hoàn của khách từ 10,80 USD thành 9,92 EUR hay 9,72 EUR. Không lấy tiền ròng nhà bán nhận được chia theo dòng để giảm nghĩa vụ hoàn, trừ khi đó là khoản khách thực sự phải chịu theo chính sách có căn cứ và đã được chấp thuận phù hợp. Trong ca này, khách không chịu các phí quyết toán đó.

Không cộng 10,80 USD và 9,92 EUR vào một cột tổng hoàn. Báo cáo cần các cột nguyên tệ và, nếu cần một đồng báo cáo chung, có quy tắc quy đổi báo cáo riêng, ghi rõ căn cứ và thời điểm. Số báo cáo không phải bằng chứng thay cho tiền giao dịch gốc.

## 8. Luồng quyết định từ giỏ tới hoàn

```mermaid
flowchart TD
    A["Chọn đúng dòng, chào bán và lượng"] --> B["Xác định bảng giá và đồng định giá"]
    B --> C{"Đổi đồng thực thu hay chỉ hiển thị?"}
    C -->|"Chỉ tham khảo"| D["Giữ đồng thực thu và gắn nhãn tham khảo"]
    C -->|"Đổi thực thu"| E["Lấy báo giá và kiểm quyền phương thức"]
    D --> F["Tính ưu đãi, phí, thuế và phân bổ tiền dòng"]
    E --> F
    F --> G{"Khách xác nhận tổng và còn đủ quyền?"}
    G -->|"Không"| H["Báo thay đổi, không tạo cam kết mới"]
    G -->|"Có"| I["Chấp nhận đơn và giữ tồn đúng một lần"]
    I --> J["Gắn kết quả thu với số tiền, đồng và tham chiếu gốc"]
    J --> K{"Có lượng được chấp thuận trả hoặc hủy?"}
    K -->|"Chưa"| L["Tiếp tục thực hiện và theo dõi trạng thái"]
    K -->|"Có"| M["Tính quyền hoàn từ phân bổ thực trả lịch sử"]
    M --> N["Hoàn theo giao dịch gốc; xử lý lặp và kết quả chưa rõ"]
    N --> O["Đối chiếu tiền đã thu, đã hoàn và quyền còn lại"]
```

Sơ đồ không nói rằng cứ khách xác nhận là chắc chắn giữ được tồn. Bước chấp nhận phải bảo vệ đồng thời điều kiện tiền và lượng tồn theo quy tắc đã chốt. Nếu không giữ được A cuối, kết quả của yêu cầu đó phải rõ: không tạo đơn được chấp nhận cho A, không thu thêm, không tự đổi nhà bán hoặc đồng tiền.

## 9. Bảng quyết định cho những thay đổi dễ gây sai tiền

| Tình huống | Quyết định nghiệp vụ cần chốt | Kết quả trong chính sách mẫu |
|---|---|---|
| Khách đổi từ USD sang VND khi chỉ đang xem | Chỉ đổi cách xem hay đổi khoản sẽ thu? | Hiển thị đúng nhãn; nếu đổi thực thu, tạo phiên bản báo giá/xác nhận mới |
| Báo giá USD hết hạn trước khi đơn được nhận | Có bảo lưu hay bắt buộc lấy lại giá? | Không nhận theo báo giá hết hạn; lấy lại và yêu cầu xác nhận khi tiền đổi |
| D1 đã nhận trong hạn, tiền tới lúc 09:11 | Quyền thanh toán nào đang có hiệu lực? | Thu 36,00 USD đúng điều kiện D1; không dùng báo giá mua mới |
| Hai khách tranh A cuối cùng với hai báo giá còn hạn | Ai thực sự nhận được cam kết tồn? | Tối đa một A được giữ/chấp nhận; báo giá không tăng tồn |
| Yêu cầu đặt lại cùng mã và cùng nội dung | Là gửi lại hay mua mới? | Trả kết quả giao dịch đã có, không tạo giữ hoặc thu lần hai |
| Cùng mã nhưng đổi đồng từ USD sang VND | Nội dung có còn là yêu cầu cũ không? | Xử lý xung đột; thay đổi cần giao dịch/xác nhận mới theo chính sách |
| Đối tác báo thành công 36,00 nhưng bằng EUR | Có khớp khoản phải thu của D1 không? | Không đánh dấu D1 đã trả đủ USD chỉ vì bằng số; đối soát ngoại lệ |
| Trả một A sau khi tỷ giá mua mới đổi | Có định giá lại giao dịch cũ không? | Hoàn 10,80 USD theo phân bổ gốc, không chia lại tỷ giá mới |
| Khách đang xem đơn bằng VND lúc yêu cầu trả | Đồng hiển thị có sửa đồng giao dịch gốc không? | Không; cho thấy khoản hoàn 10,80 USD và số tham khảo được gắn nhãn nếu có |
| Kết quả RF1 chưa rõ, nhân viên nhấn hoàn lại | Có nguy cơ hai khoản thực chạy không? | Tra cứu/đối soát đúng nghĩa vụ và tham chiếu; không tạo hoàn thứ hai thiếu căn cứ |
| Khách đề nghị nhận bằng đồng khác | Có đang là hoàn trực tiếp hay trả tiền thay thế? | Theo nhánh ngoại lệ được phê duyệt, xác nhận đồng/tỷ giá/phí và liên kết nghĩa vụ; không tự đổi |
| Nhà bán nhận ít tiền ròng do phí quyết toán | Phí này thuộc ai và đã được chốt ở đâu? | Trong ca mẫu nhà bán chịu; không khấu trừ vào 10,80 USD của khách |

Nếu hỗ trợ nhiều nguồn trả tiền như ví và thẻ, thêm chiều nguồn tiền vào bảng quyết định. Đơn có tổng 36,00 USD không tự cho phép hoàn toàn bộ qua thẻ nếu chỉ 30,00 USD được thu qua thẻ. Nhóm phải xác định quyền hoàn của từng nguồn và tổng hạn mức của giao dịch, tránh hoàn tiền mặt cho quyền lợi vốn không được rút tiền. Không mở rộng ca D1 sang nhiều nguồn khi chưa bổ sung dữ kiện.

## 10. Tiêu chí nghiệm thu có thể kiểm chứng

Các ca dưới đây dùng dữ kiện ca D1 trừ khi nêu khác. Mỗi ca độc lập cần đặt lại dữ liệu; các ca mô tả RF1 nối tiếp nhau thì phải ghi rõ trạng thái đầu vào.

| Mã | Cho trước | Khi | Kết quả quan sát được |
|---|---|---|---|
| FX-01 | Giá VND, chỉ bật hiển thị tham khảo USD | Khách tới xác nhận | Tổng và đồng thực thu nổi bật; không coi số tham khảo là khoản cam kết |
| FX-02 | G1 đủ mã, Q-USD-101 hợp lệ | Tính giỏ | A 21,60 USD, B 14,40 USD, tổng 36,00 USD; phân bổ gốc truy vết được |
| FX-03 | Giỏ chưa nhận, đồng hồ đúng 09:10 | Đặt theo Q-USD-101 | Không chấp nhận quyền mới bằng báo giá đã hết hạn; không giữ/thu mới trước xác nhận hợp lệ |
| FX-04 | D1 nhận 09:09, quyền thanh toán còn tới trước 09:14 | P1 thành công 09:11 | Ghi đúng 36,00 USD cho D1; không hủy chỉ vì Q hết hạn lúc 09:10 |
| FX-05 | Giá/báo giá thay đổi trước điểm chấp nhận | Khách dùng màn hình cũ | Hiển thị thay đổi, giữ liên hệ phiên bản; không âm thầm thu tổng khác |
| FX-06 | Một A còn khả dụng, hai yêu cầu độc lập còn báo giá | Chấp nhận song song | Tổng A được nhận/giữ không vượt một; yêu cầu thua không được thu cho A |
| FX-07 | R1 đã tạo D1 | Gửi lại cùng mã, nội dung, đồng tiền | Cùng kết quả, không thêm đơn, giữ tồn hoặc khoản thu |
| FX-08 | R1 đã dùng với USD | Gửi lại R1 nhưng đổi thành VND | Nhận diện khác nội dung; không dùng kết quả cũ để hợp thức hóa lần thu mới |
| FX-09 | D1 cần 36,00 USD | Nhận thông báo 36,00 EUR hoặc 35,99 USD | Không đánh dấu đã trả đủ theo phép so sánh chỉ số tiền; đưa vào quy trình sai lệch |
| FX-10 | D1 đã giao, một A đủ điều kiện trả | Tính quyền hoàn | Nghĩa vụ 10,80 USD gắn D1-A, lượng một, P1; B không bị định giá lại |
| FX-11 | Tỷ giá mua mới 27.000 VND/USD | Yêu cầu trả A của FX-10 | Vẫn 10,80 USD; không đổi thành 10,00 USD |
| FX-12 | RF1 vừa gửi, chưa xác nhận | Khách xem lịch sử | Thể hiện đang xử lý/chờ kết quả, không ghi đã hoàn thành công |
| FX-13 | RF1 thành công 10,80 USD | Callback/thông báo kết quả gửi hai lần | Một khoản hoàn và một lượng được tính; lũy kế chỉ 10,80 USD |
| FX-14 | RF1 thành công, một A và B giữ lại | Đối chiếu đơn | 10,80 hoàn + 25,20 giữ = 36,00 thu; không hoàn quá phần lượng còn quyền |
| FX-15 | RF1 chưa rõ kết quả | Gửi một thao tác hoàn cùng nghĩa vụ từ kênh vận hành khác | Không tạo hai khoản hoàn thực; giữ cùng dấu vết và có đường đối soát |
| FX-16 | Tài khoản khách VND, quyết toán nhà bán EUR | Đọc chi tiết RF1 | Thấy nguyên tệ 10,80 USD; tiền tham khảo, ghi có khách và quyết toán không bị gộp thành một số |
| FX-17 | Ca riêng tổng 1,00 USD chia ba phần, đã lưu 0,34/0,33/0,33 | Hoàn lần lượt cả ba phần | Hoàn đúng phân bổ từng phần, tổng 1,00 USD; không mất hoặc tạo thêm cent |
| FX-18 | D1 đã hết quyền, hủy hợp lệ; sau đó tiền tới | Nhận kết quả thu và kết quả lặp | Ghi nhận một khoản tiền thực; không phục hồi đơn, giữ thêm tồn hoặc tạo hai nghĩa vụ trả lại |

Bằng chứng không chỉ là ảnh tổng trên giao diện. Cần đối chiếu phiên bản giỏ/đơn, đồng và số của giao dịch, phân bổ từng dòng/lượng, tham chiếu lần thu/hoàn, thời điểm được xác nhận và kết quả người dùng nhìn thấy. Không đưa dữ liệu thẻ nhạy cảm vào bằng chứng nghiệm thu; tham chiếu giao dịch đủ phục vụ truy vết trong phạm vi được phép.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả cụ thể | Cách sửa đặc tả |
|---|---|---|
| Một trường tiền tệ cho giá, thu, hoàn và quyết toán | Đổi USD sang EUR hoặc VND ngoài ý định khi xử lý tiền | Đặt tên và liên hệ rõ cho từng vai trò tiền |
| Ký hiệu `$` đủ xác định đồng | Khách không biết đồng thực thu; nhóm tích hợp có thể chọn sai mã | Hiện mã tiền tệ tại điểm ra quyết định và lưu trong giao dịch |
| Đổi đồng hiển thị là đã đổi đồng thanh toán | Giao diện hứa USD nhưng đối tác thực thu VND | Phân loại bộ chọn tiền tệ, công bố tổng thực thu và kiểm trước gửi |
| Hoàn theo giá niêm yết hiện tại | Bỏ giảm giá, thay đổi tỷ giá và hoàn sai phần thực trả | Dùng phân bổ lịch sử của dòng/lượng và lần thu gốc |
| Phí nhà bán làm giảm số phải hoàn của khách | Nhà bán nhận ít ròng rồi chuyển chi phí không có căn cứ sang khách | Tách phí quyết toán khỏi quyền tiền hàng, chỉ áp khoản khách chịu khi có chính sách hợp lệ |
| Có báo giá còn hạn là chắc chắn còn hàng | Hai khách đều được nhận chiếc cuối | Bảo vệ tồn tại điểm chấp nhận, tách hạn giá khỏi hạn giữ |
| Chỉ so số tiền, bỏ mã đồng và đơn vị | Coi 36 EUR là đã trả 36 USD hoặc nhầm 1.080 cent thành 1.080 USD | Kiểm đồng, đơn vị, số tiền và tham chiếu cùng nhau |
| Chia lại và làm tròn mỗi lần hoàn | Hoàn ba lần thành 0,99 hoặc 1,02 USD cho tổng 1,00 USD | Lưu phân bổ phần dư ổn định, trừ quyền của lượng đã hoàn |
| Gửi lệnh hoàn là khách đã nhận tiền | Khách bị báo sai khi giao dịch chưa có kết quả | Tách nghĩa vụ, yêu cầu, kết quả; xử lý trạng thái chưa rõ |
| Cùng khóa nhưng đổi đồng vẫn là retry | Nhân đôi hoặc liên kết sai giao dịch | Đưa đồng tiền vào nội dung kiểm tra xung đột của yêu cầu |
| Gộp các đồng trong báo cáo rồi dùng số đó giải quyết trả hàng | Báo cáo cân nhưng hoàn nguyên tệ sai | Bảo toàn nguyên tệ, dùng quy đổi báo cáo chỉ cho mục đích đã định |
| Hứa số VND ghi có mà cửa hàng không kiểm soát | Phát sinh khiếu nại do tỷ giá/phí bên phát hành khác | Nêu khoản hoàn nguyên tệ được kiểm chứng, giải thích đúng phạm vi kiểm soát |

## Bài thực hành

### Bài 1. Xác định từng lớp tiền

Một cửa hàng niêm yết G1 sau giảm là 900.000 VND. Khách xác nhận được thu 36,00 USD. Giao dịch P1 xác nhận thành công 36,00 USD. Đối tác quyết toán ròng 32,40 EUR cho nhà bán. Khi trả một A, cửa hàng gửi RF1 10,80 USD nhưng chưa nhận kết quả. Tài khoản khách đang dùng VND.

1. Gắn vai trò cho năm số tiền xuất hiện; số nào chứng minh đã thu?
2. Cửa hàng có được báo “đã hoàn 270.000 VND” không? Nêu thông điệp trạng thái hợp lý.
3. Có thể dùng 32,40 EUR chia theo tỷ trọng A để tính quyền hoàn không? Giải thích.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. 900.000 VND là căn cứ định giá sau giảm; 36,00 USD trong xác nhận là cam kết của khách; P1 thành công 36,00 USD là tiền thu có bằng chứng; 32,40 EUR là quyết toán ròng nhà bán; RF1 10,80 USD mới là yêu cầu hoàn cho nghĩa vụ liên quan. Tài khoản VND không cung cấp một số ghi nợ/ghi có cụ thể khi đề chưa cho kết quả của nơi phát hành.
2. Không. Giao dịch hoàn đang dùng USD và chưa xác nhận thành công. Có thể hiển thị “Đang xử lý hoàn 10,80 USD cho một A, tham chiếu RF1”. Không gọi 270.000 VND là khoản đã hoàn và không đoán thời gian tiền về.
3. Không trong chính sách đề. Tiền ròng quyết toán chịu phí/quy đổi của nhà bán, không thay phân bổ tiền thực trả gốc 10,80 USD/A. Dùng EUR sẽ trộn nghĩa vụ khách với chi phí vận hành.

</details>

### Bài 2. Tính hoàn từ giá lịch sử

Ca độc lập: hai C giá 500.000 VND/chiếc và một D giá 250.000 VND. Khách đủ quyền ưu đãi toàn giỏ 10%, phân bổ theo tiền hàng. Không có thuế/phí hay nguồn tiền khác. Tỷ giá được xác nhận là 25.000 VND/USD; một lần thu USD thành công đủ tổng. Sau giao, khách trả một C, cửa hàng chấp thuận hoàn tiền hàng và bảo lưu ưu đãi của phần giữ. Tỷ giá mua mới ngày trả là 27.000 VND/USD.

1. Tính tổng thu USD và phân bổ USD của hai dòng.
2. Tính quyền hoàn một C và số tiền hàng còn giữ sau khi hoàn thành công.
3. Vì sao không lấy 450.000 VND chia 27.000 để hoàn? Nếu sự kiện xác nhận khoản hoàn được gửi lại, lũy kế là bao nhiêu?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Tiền hàng 1.250.000 VND, giảm 125.000 VND, thực trả 1.125.000 VND = 45,00 USD. Dòng hai C nhận giảm 100.000 VND, thực trả 900.000 VND = 36,00 USD; D nhận giảm 25.000 VND, thực trả 225.000 VND = 9,00 USD. Một C thực trả 18,00 USD.
2. Hoàn một C là 18,00 USD. Một C và một D còn giữ 27,00 USD. Kiểm tra: 18,00 + 27,00 = 45,00 USD. Dòng D không bị thu hồi ưu đãi sau trả theo chính sách đề.
3. 450.000 VND là căn cứ thực trả một C tại giao dịch cũ, đã chuyển thành 18,00 USD ở lần thu gốc. Chia lại theo tỷ giá mua mới sẽ thay quyền đã cam kết. Kết quả hoàn lặp vẫn chỉ làm lũy kế 18,00 USD, không phải 36,00 USD.

</details>

### Bài 3. Giá còn hiệu lực nhưng chiếc cuối đã hết

Ca độc lập: chỉ còn một E, giá thu hợp lệ 12,00 USD, không có ưu đãi/phí/thuế. Báo giá của khách K1 và K2 cùng còn hạn. K1 gửi R1 và được chấp nhận trước, giữ E theo chính sách; K2 gửi R2 sau đó. K1 gửi lại R1 cùng nội dung vì chưa thấy màn hình xác nhận. Sau đó một yêu cầu khác mang mã R1 nhưng đổi đồng thành VND tới hệ thống. Chưa có khoản thu thành công ở đầu ca.

1. Nêu kết quả tồn, đơn và tiền của R2; vì sao báo giá còn hạn không đủ để nhận đơn?
2. Nêu kết quả của hai biến thể gửi lại R1.
3. Nếu bên thanh toán trả thông báo đã thu 12,00 EUR cho D1 đang cần USD, nhóm được tự đánh dấu đã trả đủ không? Cần bảo toàn những bằng chứng nào?

<details>
<summary>Tự đối chiếu bài 3</summary>

1. R2 không được cam kết chiếc E đã giữ cho K1; không tạo giữ/thu mới cho E. Báo giá xác định điều kiện tiền, không tạo thêm tồn. Nếu có phương án chờ hoặc đổi hàng, phải là lựa chọn riêng có dữ kiện và xác nhận, không tự thay R2.
2. Cùng mã/cùng nội dung trả lại kết quả gắn D1, không thêm đơn hay giữ tồn. Cùng mã nhưng đổi đồng là xung đột nội dung, không được coi là quyền mua đã có và không tự gửi thêm lần thu. Khách muốn đổi thật cần đi qua quy trình sửa/hủy/tạo xác nhận mới theo chính sách.
3. Không. Bằng số 12,00 không có nghĩa bằng nghĩa vụ 12,00 USD. Giữ tham chiếu D1, báo giá và đồng/số phải thu, tham chiếu giao dịch thực tế, đồng/số đã thu, thời điểm và nội dung kết quả; đưa vào đối soát sai lệch, không xóa kết quả EUR để làm cho dữ liệu trông khớp. Mọi xử lý tiền tiếp theo phải theo nhánh ngoại lệ được phê duyệt.

</details>

### Bài 4. Thiết kế hoàn một phần với hai nguồn tiền

Ca độc lập: đơn X đã giao gồm hai F và một G. Giá niêm yết VND lần lượt 300.000đ/F và 400.000đ/G; giảm toàn giỏ 100.000đ được phân bổ 60.000đ cho dòng F và 40.000đ cho G. Báo giá cũ 25.000 VND/USD đã dùng để chấp nhận 36,00 USD; không có phí hoặc thuế. Khách thanh toán 30,00 USD qua thẻ C và 6,00 USD bằng số dư quà tặng Q. Chính sách mẫu đã chốt: hoàn đúng nguồn gốc; Q chỉ khôi phục số dư, không quy thành tiền mặt. Phân bổ nguồn đã lưu: dòng hai F là 18,00 USD thẻ + 3,60 USD quà tặng; dòng G là 12,00 USD thẻ + 2,40 USD quà tặng. Hai F có quyền ngang nhau. Không có khoản hoàn trước đó.

Cửa hàng chấp thuận trả một F. Khách đang xem đơn bằng VND và yêu cầu nhận toàn bộ bằng EUR. Hệ thống đã gửi yêu cầu hoàn thẻ RC1 nhưng chưa rõ kết quả, còn khôi phục Q bằng RQ1 đã xác nhận thành công. Sau đó thông báo thành công RQ1 đến lại; tỷ giá mua mới đã đổi thành 27.000 VND/USD.

1. Lập bảng nghĩa vụ của một F theo dòng, lượng, nguồn và đồng tiền; đối chiếu tổng thực trả của F và G trước/sau hoàn thành công.
2. Nêu trạng thái phải hiển thị và quyền đang chờ khi RC1 chưa rõ nhưng RQ1 đã thành công. Có được gửi một khoản thẻ khác cho toàn bộ một F không?
3. Thiết kế bốn ca Given–When–Then cho đổi đồng yêu cầu, kết quả RQ1 lặp, kết quả RC1 tới muộn và tỷ giá mua mới thay đổi. Nêu bằng chứng nào ngăn hoàn vượt nguồn.
4. Đề xuất thông điệp cho khách phân biệt hoàn thẻ, khôi phục số dư và số tham khảo VND/EUR; không hứa tiền ghi có chưa được xác nhận.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Một F thực trả 10,80 USD, gồm 9,00 USD của thẻ C và 1,80 USD quà tặng Q. Hai nghĩa vụ cùng gắn X/dòng F/lượng một, liên kết đúng hai giao dịch nguồn, không phải hai lần trả hàng. Trước trả: F 21,60 USD + G 14,40 USD = 36,00 USD. Khi cả hai kết quả thành công, trả lại tổng quyền 10,80 USD; một F và G giữ 25,20 USD, trong đó thẻ giữ 21,00 USD và Q giữ 4,20 USD. Kiểm riêng từng nguồn: 9,00 + 21,00 = 30,00 USD thẻ; 1,80 + 4,20 = 6,00 USD Q.
2. Đã khôi phục 1,80 USD vào Q; RC1 đang chờ xác nhận cho 9,00 USD thẻ. Không ghi “đã hoàn đủ 10,80 USD qua thẻ” và không gửi 10,80 USD khác qua thẻ. Nghĩa vụ 9,00 USD đang xử lý phải được giữ chỗ trong hạn mức nguồn để thao tác khác không dùng lại; kết quả chưa rõ cần đối soát RC1, không được suy thành thất bại.
3. Bốn ca kiểm chứng: (a) Cho khoản gốc USD có chính sách hoàn đúng nguồn, khi khách yêu cầu EUR, không tự đổi; giải thích luồng hiện hành và chỉ mở ngoại lệ nếu có chính sách/phê duyệt riêng với đồng, phí và liên hệ nghĩa vụ rõ. (b) Cho RQ1 thành công, khi nhận lại cùng tham chiếu, số dư Q chỉ được cộng 1,80 USD một lần. (c) Cho RC1 chưa rõ, khi nhận thành công 9,00 USD, cập nhật đúng nghĩa vụ RC1 và tổng trả lại 10,80 USD; callback tiếp theo không tăng số. (d) Cho tỷ giá mua mới 27.000, khi tính hoặc tra cứu khoản của X, vẫn dùng phân bổ gốc USD, không chia lại 270.000 VND để giảm quyền xuống 10,00 USD. Bằng chứng gồm dòng/lượng, số đã thu mỗi nguồn, phân bổ nguồn theo lượng, nghĩa vụ đã/đang xử lý và tham chiếu kết quả. Tổng quyền đã giải quyết cộng phần đang giữ cho xử lý không vượt thực trả phân bổ của từng nguồn cho lượng được chấp thuận trả; hạn mức chưa dùng phải trừ cả hai phần đó.
4. Có thể viết: “Đã khôi phục 1,80 USD vào số dư quà tặng Q. Khoản hoàn 9,00 USD về thẻ C đang chờ xác nhận, tham chiếu RC1. Đơn này giao dịch bằng USD; VND/EUR, nếu hiển thị, chỉ là số tham khảo có căn cứ quy đổi riêng.” Khi RC1 thành công, cập nhật phần đã kiểm chứng; không cam kết số EUR hoặc thời gian ghi có mà hệ thống không nắm được.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mã tiền tệ duy nhất trên đơn không đủ giải thích cả giá niêm yết, thanh toán và quyết toán?
2. Chọn USD trên bộ chọn đầu trang có nhất thiết tạo quyền được thu bằng USD không? Cần tìm bằng chứng nào?
3. Khi nào báo giá hết hạn không làm thay đổi giá của đơn đã nhận, và vì sao điều đó không bảo đảm tồn cho giỏ khác?
4. Tại sao khoản hoàn 10,80 USD có thể không xuất hiện thành 270.000 VND trên tài khoản khách?
5. Nếu giao dịch hoàn chưa rõ kết quả, vì sao chỉ trừ các khoản đã hoàn thành công khỏi hạn mức là chưa đủ an toàn?
6. Điều gì sai khi làm tròn lại số tiền của mỗi lần trả mà không lưu phần dư theo lượng gốc?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Các số thuộc những vai trò và chủ thể khác nhau. Giá nguồn dùng định giá; lần thu chứng minh số khách trả; quyết toán còn có phí/quy đổi phía nhà bán. Lưu chung một mã sẽ làm mất khả năng giải thích và dễ đổi nghĩa vụ của khách khi báo cáo đổi đồng.
2. Không. Bộ chọn có thể chỉ đổi cách hiển thị hoặc chọn bảng giá khác. Cần báo giá cuối, đồng/số khách đã xác nhận, khả năng của phương thức và kết quả thu thực tế; một số USD tham khảo không phải bằng chứng đã thu USD.
3. Khi chính sách tách hạn dùng báo giá để nhận đơn mới với quyền thanh toán của đơn đã nhận hợp lệ. D1 nhận trước hạn có thể giữ giá tới hạn riêng; quyền đó chỉ gắn dòng/lượng của D1, không tạo thêm hàng cho giỏ khác.
4. 270.000 VND là căn cứ định giá lịch sử của một A, còn RF1 dùng nguyên tệ USD. Nơi phát hành có thể có lần quy đổi và phí riêng cho giao dịch ghi có. Cửa hàng phải thông báo khoản gốc đã kiểm chứng và thực hiện bảo đảm riêng nếu có, không tự thay số hoàn USD.
5. Một khoản đang chờ có thể đã được thực hiện ở phía đối tác nhưng chưa phản hồi. Nếu mở lại cùng hạn mức và gửi khoản khác, cả hai có thể thành công. Cần giữ tham chiếu và bảo vệ nghĩa vụ/hạn mức của phần đang xử lý cho tới kết quả hoặc đối soát rõ ràng.
6. Tổng hoàn có thể mất hoặc tạo thêm đơn vị nhỏ nhất; cùng lượng trả nhận quyền khác nhau tùy cách chia yêu cầu. Phân bổ phần dư ổn định và lưu lượng đã dùng giúp tổng mọi lần hoàn đúng nguyên tệ thực trả gốc.

</details>

## Checklist nghiệm thu

- [ ] Mỗi số tiền chỉ rõ vai trò, đồng tiền, đơn vị và phạm vi; không dùng ký hiệu $ thay mã đồng tại điểm xác nhận.
- [ ] Phân biệt bộ chọn hiển thị tham khảo, bảng giá riêng và đổi đồng thực thu; nhãn và lần thu thật khớp chính sách đã chọn.
- [ ] Báo giá lưu chiều tỷ giá, nguồn/phiên bản, nội dung giỏ, hạn hiệu lực và biên thời gian có kiểm thử.
- [ ] Tách hạn báo giá, quyền thanh toán và quyền giữ tồn; có ca hết hạn trước nhận và sau nhận.
- [ ] Tổng phân bổ dòng/lượng cùng nguyên tệ bằng tổng thu; quy tắc làm tròn và phần dư có kết quả ổn định.
- [ ] Kiểm thử sai mã đồng, sai đơn vị hoặc thiếu tiền; không đánh dấu trả đủ chỉ vì phần số bằng nhau.
- [ ] Ca tranh chiếc cuối không giữ hoặc chấp nhận vượt tồn; yêu cầu thua không tự đổi chào bán hay đồng thực thu.
- [ ] Cùng mã/cùng nội dung không nhân đôi đơn, giữ hay thu; cùng mã nhưng đổi đồng được nhận diện xung đột.
- [ ] Quyền hoàn một phần truy được dòng/lượng, phân bổ gốc, lần thu và nguồn tiền; đổi tỷ giá mua mới không tính lại quyền đó.
- [ ] Nghĩa vụ, yêu cầu đang chờ và kết quả hoàn được tách; thao tác lặp hoặc kết quả chưa rõ không tạo khoản thực thứ hai.
- [ ] Tiền đến muộn sau hủy có đường ghi nhận/đối soát/trả lại; không tự phục hồi đơn hoặc giữ thêm hàng.
- [ ] Quyết toán nhà bán, nguồn tiền quà tặng và ghi có tài khoản khách không bị gọi chung là hoàn tiền mặt; thông điệp chỉ hứa điều có bằng chứng.

## Kết luận và gói bàn giao

Một đặc tả hoàn chỉnh không chỉ nói “hỗ trợ đa tiền tệ”. Nó chỉ rõ đồng tiền của giá nào, đồng tiền khách xác nhận ở thời điểm nào, lần thu nào đã thành công, phần tiền lịch sử nào thuộc từng dòng/lượng và nguyên tệ nào được dùng để giải quyết nghĩa vụ hoàn. Quyết toán của nhà bán và ghi nợ/ghi có của tài khoản khách là các lớp cần giải thích riêng, không phải lý do để thay số tiền khách đã chấp thuận.

Gói bàn giao nên gồm từ điển vai trò tiền, hợp đồng báo giá/quy đổi, chính sách chốt giá và giữ tồn, bộ dữ liệu giỏ có phân bổ, bảng quyết định cho thay đổi đồng/giá và tiền đến muộn, cùng bằng chứng nghiệm thu thu–hoàn. Khi người khác có thể tái hiện từ một dòng trả hàng tới đúng lần thu gốc, tính đúng phần có quyền hoàn, gửi lại mà không tạo giao dịch trùng và đối chiếu nguyên tệ tới kết quả cuối, ranh giới giữa niêm yết, thu tiền và hoàn tiền mới thực sự được bảo vệ.

## Tài liệu tham khảo

Các nguồn sau cung cấp mô hình và hành vi của Stripe để đối chiếu ranh giới tiền tệ, đơn vị và trạng thái. Các tỷ giá, thời hạn và chính sách phân bổ trong bài là giả định thiết kế, không được suy thành mặc định của nền tảng hoặc quy định cho mọi thị trường.

- [Stripe — Supported currencies](https://docs.stripe.com/currencies): Tra cứu đồng thu, đồng quyết toán, đồng của phương thức khách và quy ước đơn vị nhỏ nhất, gồm ngoại lệ theo đồng tiền.
- [Stripe — Localize prices](https://docs.stripe.com/payments/currencies/localize-prices): Đối chiếu các cách định giá theo tiền tệ và phân biệt ảnh hưởng quy đổi trên số dư nhà bán với nguyên tệ khách được hoàn.
- [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn một phần, giới hạn tổng hoàn, phương thức nhận lại và cách xử lý trạng thái chờ/thất bại.
- [Stripe — The Refund object](https://docs.stripe.com/api/refunds/object): Đối chiếu các trường số tiền, đồng tiền, liên hệ khoản thu, trạng thái và tham chiếu kết quả dùng cho truy vết.
