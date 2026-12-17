# Phân biệt đơn hàng, dòng đơn, kiện giao và giao dịch thu tiền

> **Trọng tâm bài học:** Phân biệt cam kết mua ở cấp đơn, tiền và lượng ở cấp dòng, lịch sử thực hiện ở cấp kiện và kết quả thu ở cấp giao dịch để giải thích đúng cùng một lần mua. **Nguyên tắc cốt lõi:** Mỗi lượng hàng, khoản thu và quyền hoàn phải nối được về nghĩa vụ gốc; chia kiện, gửi lại yêu cầu hoặc nhận thông báo lặp không được tự tạo thêm hàng bán, tiền thu hay quyền hoàn.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt đơn hàng, dòng đơn, đơn vị thuộc dòng, kiện giao và giao dịch thu tiền trong một ca tách giao.
2. Thiết kế các liên kết phân bổ lượng dòng vào kiện và phân bổ khoản thu vào nghĩa vụ, không đếm một giá trị nhiều lần.
3. Tính số phải thu, COD từng kiện và quyền hoàn từng đơn vị từ giá cùng phần giảm đã chốt.
4. Đối chiếu trạng thái giao, thu, nhận trả và hoàn tiền độc lập khi chỉ một phần nghĩa vụ đã hoàn thành.
5. Xây dựng tiêu chí nghiệm thu cho mua chiếc cuối, gửi lại yêu cầu đặt và nhận trả một phần có khoản hoàn chưa rõ kết quả.

## 1. Một lần khách mua hàng không phải là một bản ghi dùng cho mọi việc

Khách mua hai bình nước, một túi và hai cốc trong một lần xác nhận. Cửa hàng có thể nhận một đơn, lưu ba dòng hàng, đóng thành hai kiện và thu tiền qua ba giao dịch. Nếu nhìn mỗi kiện như một đơn mới hoặc nhìn mỗi lần thu như một lần bán, báo cáo sẽ nhân doanh số, nhân lượng phải giao hoặc cấp quyền hoàn không tồn tại. Ngược lại, nếu nhét tất cả vào một trạng thái chung “đã xong”, một kiện giao thiếu hay khoản tiền chưa rõ kết quả có thể bị che mất.

Bốn đối tượng trả lời bốn câu hỏi khác nhau:

| Đối tượng | Câu hỏi nghiệp vụ chính | Không tự chứng minh điều gì? |
|---|---|---|
| Đơn hàng | Cửa hàng đã chấp nhận cam kết mua nào, với ai và theo điều kiện nào? | Không tự chứng minh mọi món đã giao hoặc mọi khoản đã thu |
| Dòng đơn | Khách mua hàng gì, cấu hình nào, bao nhiêu và với phần tiền, quyền lợi nào? | Không tự xác định món đó nằm trong đúng một kiện |
| Kiện giao | Lần thực hiện vật lý này chứa những đơn vị nào và đang ở đâu? | Không tự chứng minh đã thu đúng số tiền khách phải trả |
| Giao dịch thu tiền | Khoản thu nào đã được thực hiện hoặc còn chưa rõ, bằng phương thức nào? | Không tự chứng minh có thêm một đơn hay một quyền giao hàng mới |

Điểm quan trọng không phải có bốn màn hình hoặc bốn bảng dữ liệu. Phải có bốn ý nghĩa tách biệt và các liên kết đủ chắc để giải thích cùng một giao dịch. Một hệ thống có thể lưu nhiều thông tin trong cùng một tài liệu, nhưng không được vì thế mà coi “đã giao” và “đã trả tiền” là cùng một sự kiện.

Bài này dùng dữ liệu nghiệp vụ thương mại điện tử, không bàn lại các kỹ thuật mô hình hóa BA cơ bản. Mục tiêu của việc phân biệt là tính được lượng còn phải giao, khoản còn phải thu và giới hạn được hoàn theo từng đơn vị mà khách thực sự mua.

## 2. Đơn hàng là cam kết thương mại được chấp nhận, không phải giỏ và không phải lần bấm nút

Giỏ hàng chứa ý định có thể sửa. Bản tổng kết ở checkout là nội dung khách sắp xác nhận. Đơn hàng xuất hiện khi cửa hàng chấp nhận theo quy tắc của mô hình kinh doanh: đúng tập hàng, đúng giá, đúng chủ thể, đủ điều kiện giao và đủ nguồn lực cần cam kết. Việc tạo một mã hiển thị để theo dõi đề nghị mua chưa chắc đồng nghĩa đã nhận đủ toàn bộ cam kết.

Đặc tả phải nói rõ ranh giới này. Nếu hệ thống tạo mã ngay khi nhận yêu cầu rồi mới kiểm tra hàng, cần phân biệt “đề nghị đang kiểm tra” với “đơn đã chấp nhận”. Không thể dùng sự tồn tại của mã để buộc kho giao lượng chưa từng giữ được.

Một đơn tối thiểu cần giải thích được:

- Người mua và bên bán chịu trách nhiệm thực hiện. Người nhận có thể khác người mua.
- Tập dòng cùng số lượng đã chấp nhận, phần chưa chấp nhận hoặc đã hủy có căn cứ.
- Đồng tiền, các lớp giá và giảm, phí, nghĩa vụ tiền cuối cùng.
- Địa chỉ hoặc điểm nhận, phương án thực hiện, thời điểm và phiên bản điều kiện đã chốt.
- Quyền dùng mã, điểm, quà, hỗ trợ giao và căn cứ xử lý khi hủy hoặc trả một phần.
- Liên kết đến ý định đặt đã được phân xử, để gửi lại không tạo đơn thứ hai.

Một lần checkout có thể tạo nhiều đơn nghiệp vụ khi có nhiều bên bán hoặc ranh giới trách nhiệm khác nhau. Ngược lại, một đơn có thể có nhiều kiện. Cần một mã lần mua hoặc ý định để nối các đơn cùng lần xác nhận nếu mô hình cho phép, nhưng không lấy mã lần mua thay cho mọi mã đơn.

Trong ca chính của bài, chỉ có **một bên bán và một đơn O-810**. Việc tách giao không tạo thêm đơn. Đây là giả định để làm rõ quan hệ, không phải quy tắc bắt buộc mọi sàn thương mại điện tử phải dùng.

## 3. Dòng đơn biểu diễn thứ đã mua và là điểm neo của tiền, lượng và quyền hoàn

Dòng đơn không chỉ là tên sản phẩm cộng số lượng. Hai món cùng mã danh mục vẫn có thể cần hai dòng nếu khác nhà bán, biến thể, cấu hình khắc tên, đơn vị bán hoặc điều kiện mua. Ngược lại, hai đơn vị giống hệt có thể nằm cùng một dòng nhưng được giao và trả ở hai thời điểm khác nhau.

Cần tách ba khái niệm:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Mã hàng | A750 | Nhận diện loại bình trong danh mục hoặc hệ thống hàng hóa |
| Mã dòng đơn | O810-L1 | Nhận diện cam kết mua A750 trong chính đơn O-810 |
| Đơn vị thuộc dòng | O810-L1-U1, O810-L1-U2 | Phân biệt hai chiếc khi cần phân bổ tiền, giao hoặc trả riêng |

Không nhất thiết mọi cửa hàng phải gắn số sê-ri vật lý cho từng cốc. Định danh đơn vị có thể là một phần số lượng được quản lý ổn định. Điều cần đạt là biết lần trả này nhắm phần nào, phần đó có từng được giao không và đã có hồ sơ khác chiếm quyền hoàn chưa.

Một bộ dữ liệu dòng có thể gồm:

| Nhóm thông tin | Nội dung cần giữ theo bản chấp nhận |
|---|---|
| Nhận diện | Mã dòng, mã hàng, nhà bán, cấu hình, đơn vị bán, vai trò hàng mua/bộ/quà |
| Lượng | Đã đặt, hủy trước giao, đã phân cho thực hiện, đã xuất, đã giao, được nhận trả |
| Giá | Giá trước các lớp giảm, giảm theo dòng, phần giảm cấp đơn, tiền ròng |
| Quan hệ | Dòng cha của combo, thành phần bắt buộc, nguồn quyền quà, dòng liên quan |
| Quyền | Điều kiện trả, căn cứ phân bổ, đơn vị đã được cấp quyền hoàn, phần đang xử lý |
| Dấu vết | Bản chấp nhận, lý do sửa đổi có phạm vi, liên kết phần kiện và khoản tiền |

Giá danh mục thay đổi sau khi nhận đơn không được tự thay giá lịch sử của dòng. Nếu khách trả một món, tiền hoàn phải xuất phát từ phần thực trả hoặc từ quyết định điều chỉnh nghĩa vụ đã được phép áp dụng, không từ giá hiện tại trên trang sản phẩm.

Một mã giảm ở cấp đơn cũng không thể chỉ lưu dưới dạng tổng nếu hệ thống cho phép trả từng món. Phải có cách xác định phần giảm của đúng đơn vị. Khi làm tròn đến đồng, đơn vị nhận phần dư cần được giữ ổn định; thay thứ tự dòng trên màn hình không làm thay hạn mức hoàn.

## 4. Kiện giao là một lần thực hiện vật lý, không phải bản sao đơn hàng

Kiện cho biết hàng được đóng và bàn giao thế nào. Một dòng hai chiếc có thể chia sang hai kiện; một kiện có thể chứa nhiều dòng. Bởi vậy, cần một **phân bổ lượng dòng vào kiện** thay vì chỉ gắn mỗi dòng một mã kiện duy nhất.

Ví dụ, O810-L1 có hai bình, một chiếc ở K-1 và một chiếc ở K-2. Lưu “dòng L1 thuộc K-1” rồi khi tách giao đổi thành K-2 sẽ làm mất dấu chiếc đầu. Cách đúng là giữ hai phần lượng: L1-U1 → K-1 và L1-U2 → K-2.

Thông tin kiện thường cần có:

- Mã kiện nội bộ; mã vận đơn của đơn vị giao là một định danh bên ngoài, không thay mã đơn.
- Các dòng và lượng thật sự nằm trong kiện, đơn vị quy đổi, quan hệ bộ/quà nếu có.
- Điểm xuất, nơi nhận, phương án giao và lần thực hiện.
- Các mốc đóng gói, bàn giao, đang giao, giao thành công, giao thất bại, hoàn về.
- Khoản COD dự kiến của kiện nếu có, kèm căn cứ và lịch sử điều chỉnh trước bàn giao.
- Liên kết với kiện hoặc lần thực hiện cũ khi giao lại, thay thế hay chia tách.

Trạng thái “đã đóng gói” không phải “đã giao”. Mã vận đơn được tạo không chứng minh hàng đã rời kho. “Đã giao” phải dựa trên bằng chứng có thẩm quyền trong quy trình, không chỉ việc nhãn đã in.

Cũng cần phân biệt **kiện giao ra** và **hồ sơ hàng trả về**. Khi khách trả B từng nằm trong K-1, K-1 vẫn có lịch sử đã giao. Hồ sơ nhận lại B được nối về phần lượng đã giao, không sửa K-1 thành chưa từng giao để bù số. Sửa ngược như vậy sẽ làm mất cơ sở kiểm tra giao đúng và hoàn đúng.

Với giao thất bại rồi đóng kiện mới để giao lại, tổng lượng đi qua mọi kiện lịch sử có thể lớn hơn lượng mua. Không suy ra cửa hàng đã bán thêm hàng. Cần nối các lần thực hiện vào cùng nghĩa vụ và chỉ tính lượng đã giao không trùng. Quy tắc “tổng các lượng kiện bằng lượng đặt” chỉ dùng cho một phương án phân bổ hiện hành, không dùng để cộng mù mọi lần thử và kiện đã hủy.

## 5. Giao dịch thu tiền ghi nhận việc thu, còn nghĩa vụ phải thu là một sổ khác

Nghĩa vụ tiền của đơn trả lời “khách cần trả bao nhiêu theo cam kết”. Giao dịch trả lời “khoản nào đã thu được hoặc chưa có kết quả cuối”. Hai số có thể chưa bằng nhau trong một thời gian dài, nhất là trả trước một phần rồi COD phần còn lại.

| Sự kiện hoặc đối tượng | Có được tính ngay là tiền thu thành công? | Căn cứ phân biệt |
|---|---|---|
| Khách chọn chuyển khoản | Không | Mới chọn phương thức |
| Tạo yêu cầu thanh toán | Không | Chưa có kết quả thu |
| Khách quay về trang cảm ơn | Không tự động | Có thể mất hoặc giả lập phản hồi ở phía trình duyệt |
| Ủy quyền thẻ | Không mặc định | Có thể mới giữ hạn mức, chưa thu theo nghĩa nghiệp vụ đã chọn |
| Khoản thu được xác nhận thành công | Có, một lần | Theo giao dịch và nguồn xác nhận đủ thẩm quyền |
| Thông báo của cùng khoản thu đến lại | Không cộng thêm | Cùng một sự kiện kinh tế |
| Khởi tạo hoàn tiền | Không làm giảm tiền thu lịch sử | Đây là nghĩa vụ hoàn đang xử lý |

Một lần thử thu thất bại rồi thử lại thành công có thể là hai lần thử nhưng chỉ một khoản thành công. Ngược lại, nếu thực sự có hai khoản tiền khác nhau đều đã thu, không được xóa khoản thứ hai chỉ vì nó không mong muốn. Phải ghi đủ tiền thực nhận, nhận diện thu thừa và xử lý nghĩa vụ hoàn hoặc phân bổ hợp lệ.

**COD cần hai góc nhìn:** khách đã giao tiền cho bên được phép thu hộ và bên giao đã chuyển tiền về người bán. Nếu bằng chứng thu hộ đã được chấp nhận, việc chưa đến kỳ chuyển tiền của đơn vị giao không làm khách phải trả lần nữa. Khoản chuyển tiền thu hộ về người bán là đối soát/chuyển giao tiền giữa các bên, không phải một lần thu thêm từ khách. Nếu bằng chứng khách đã trả còn bị tranh chấp, trạng thái cần phản ánh đúng tranh chấp, không tự nhận đủ hoặc tự yêu cầu thu lại.

Một giao dịch có thể thanh toán một đơn, hoặc được phân bổ cho nhiều đơn của một lần mua nếu nền tảng cho phép. Khi đó phải có bản phân bổ, chẳng hạn giao dịch P chung 260.000đ trả 100.000đ cho O-A và 160.000đ cho O-B. Không gắn 260.000đ nguyên vẹn vào cả hai rồi báo mỗi đơn đã nhận đủ phần tiền đó.

## 6. Ví dụ hoàn chỉnh: O-810 với một đơn, ba dòng, hai kiện và ba khoản thu

Ca này giả định một bên bán, một đơn đã được chấp nhận đủ. Mỗi đơn vị là một chiếc. Mã M120 giảm 120.000đ cho hàng mua, phân bổ theo tỷ trọng tiền trước mã. Phí giao toàn đơn 40.000đ không nhận mã. Không có điểm, số dư, thuế tách riêng hoặc quà trong ca chính; mọi số là đồng Việt Nam.

### 6.1. Sổ dòng được chốt

| Dòng | Hàng và lượng | Tiền trước mã | Phần M120 | Tiền hàng ròng | Ròng mỗi đơn vị |
|---|---|---:|---:|---:|---:|
| L1 | A750, hai bình | 600.000 | 60.000 | 540.000 | U1: 270.000; U2: 270.000 |
| L2 | B01, một túi | 400.000 | 40.000 | 360.000 | U1: 360.000 |
| L3 | C01, hai cốc | 200.000 | 20.000 | 180.000 | U1: 90.000; U2: 90.000 |
| Tổng hàng | Năm đơn vị | 1.200.000 | 120.000 | 1.080.000 | — |

Nghĩa vụ toàn đơn: **1.080.000 + 40.000 = 1.120.000đ**. Không cộng 120.000đ mã lần nữa vào nguồn thanh toán; đó là khoản giảm nghĩa vụ, không phải tiền khách đã trả.

### 6.2. Phương án kiện và lịch thu đã được thỏa thuận

Cửa hàng tách thành K-1 và K-2 vì thời điểm sẵn sàng đóng gói. Phí giao đã chốt vẫn chỉ 40.000đ. Phân 20.000đ phí cho mỗi kiện để đối chiếu là lựa chọn của ca này, không làm phát sinh thêm phí với khách.

Khách trả trước 400.000đ và sẽ trả COD 720.000đ. Chính sách phân khoản trả trước trong ca mẫu là 200.000đ cho mỗi phần thực hiện. Đây là một quyết định được lưu, không phải công thức tỷ lệ mặc định.

| Kiện | Phần lượng thuộc kiện | Giá trị hàng ròng | Phí được phân | Nghĩa vụ được phân | Trả trước được phân | COD dự kiến |
|---|---|---:|---:|---:|---:|---:|
| K-1 | L1-U1 và L2-U1 | 630.000 | 20.000 | 650.000 | 200.000 | 450.000 |
| K-2 | L1-U2, L3-U1 và L3-U2 | 450.000 | 20.000 | 470.000 | 200.000 | 270.000 |
| Tổng | Đúng năm đơn vị, không trùng | 1.080.000 | 40.000 | 1.120.000 | 400.000 | 720.000 |

Giá trị 650.000đ và 470.000đ không phải hai doanh số cộng thêm vào 1.120.000đ. Chúng là cách phân cùng nghĩa vụ để thực hiện và đối chiếu. COD 450.000đ và 270.000đ cũng không phải giá hàng đầy đủ của hai kiện vì đã có trả trước.

### 6.3. Lịch sử tiền và giao nhận

| Mốc | Sự kiện thực tế | Thu thành công lũy kế | Chưa thu theo nghĩa vụ gốc | Điều không được suy ra |
|---|---|---:|---:|---|
| T0 | Chấp nhận O-810, giữ đủ năm đơn vị | 0 | 1.120.000 | Không coi đã thu vì đã có đơn |
| T1 | P-BANK xác nhận 400.000đ | 400.000 | 720.000 | Không coi cả hai kiện đã giao |
| T2 | K-1 giao đúng; P-COD1 được xác nhận thu 450.000đ | 850.000 | 270.000 | Không đánh dấu mọi dòng đã giao đủ |
| T3 | K-2 giao đúng; P-COD2 được xác nhận thu 270.000đ | 1.120.000 | 0 | Không tạo đơn mới từ kiện thứ hai |
| T4 | Người vận chuyển chuyển khoản thu hộ về người bán | Vẫn 1.120.000 | 0 | Không cộng khoản chuyển thu hộ vào thu từ khách |

Nếu P-COD2 đang chưa rõ kết quả tại T3, chỉ ghi thu thành công 850.000đ, kèm khoản COD2 cần đối chiếu. Không kết luận khách chưa trả chỉ từ việc hệ thống chưa nhận kết quả; cũng không kết luận đã thu chỉ từ kiện đã giao. Trạng thái “chưa xác định” có ý nghĩa riêng và cần ngăn lệnh thu lặp thiếu kiểm soát.

### 6.4. Sản phẩm mẫu bàn giao từ nhận đơn đến trả một phần

Bộ hồ sơ dưới đây dùng đúng dữ kiện mục 6.1–6.3 và chốt thêm chính sách cuối ca: B đã được giao, nhận trả và kiểm nhận hợp lệ; giữ nguyên giá của hàng khách giữ, không thu hồi thêm M120, không hoàn phí giao đã thực hiện. Phần trả trước phân cho B là 200.000đ, phần COD1 phân cho B là 160.000đ. Hai khoản hoàn này đều có xác nhận thành công ở kết quả cuối. Đây là chính sách được chọn để tính được đầu ra, không suy ra từ việc B ở K-1.

| Hồ sơ đầu ra | Nội dung đã chốt và phép kiểm đi kèm |
|---|---|
| Bản chấp nhận O-810 | Một bên bán, L1 × 2/L2 × 1/L3 × 2; hàng ròng 1.080.000đ, phí 40.000đ; nghĩa vụ gốc 1.120.000đ; giữ đủ năm đơn vị đúng một lần |
| Bản phân thực hiện | K-1 nhận L1-U1/L2-U1; K-2 nhận L1-U2/L3-U1/L3-U2; mỗi đơn vị xuất hiện một lần trong phương án hiện hành; tổng phí vẫn 40.000đ |
| Lịch thu có phân bổ | P-BANK 400.000đ, P-COD1 450.000đ, P-COD2 270.000đ; tổng 1.120.000đ; chuyển tiền thu hộ về người bán không tạo giao dịch thu khách mới |
| Hồ sơ trả RET-B810 | Chỉ L2-U1, truy về lần giao K-1; lượng từng giao của L2 vẫn là một, lượng được nhận trả là một; không xóa lịch sử K-1 |
| Nghĩa vụ hoàn R-B810 | Quyền 360.000đ; RF-BANK 200.000đ và RF-COD 160.000đ; mỗi khoản nối phần thực thu gốc của B, ghi trạng thái riêng |
| Kết quả cuối để nghiệm thu | Thu gộp 1.120.000đ, hoàn thành công 360.000đ, hoàn chờ 0, ròng giữ 760.000đ; khớp A còn giữ 540.000đ + C 180.000đ + phí 40.000đ |

Ba quyết định thiết kế cần giải thích trong hồ sơ:

1. **Phân đơn vị của L1 vào hai kiện thay vì nhân bản dòng bán:** lượng bán vẫn là hai và có thể chỉ rõ chiếc nào đã giao; đổi cách đóng gói không tạo thêm cam kết thương mại.
2. **Lưu lịch thu riêng với phần nghĩa vụ kiện:** trả trước đã bao phủ 400.000đ nên hai COD chỉ còn 720.000đ. Giá trị K-1 không phải số tiền được phép yêu cầu khách trả thêm tại cửa.
3. **Neo quyền hoàn vào B rồi mới phân về nguồn thu:** B thực trả 360.000đ dù COD1 là 450.000đ. Tách quyền, nghĩa vụ hoàn và kết quả giao dịch giúp khóa phần đang xử lý, không vừa bỏ sót khách vừa cấp hoàn hai lần.

**Nhánh biên của chính sản phẩm mẫu:** RF-BANK đã thành công 200.000đ nhưng RF-COD 160.000đ chưa rõ kết quả. Hồ sơ phải hiển thị hoàn thành công 200.000đ, đang xử lý 160.000đ và ròng hiện tại 920.000đ; mục tiêu sau hoàn đủ vẫn 760.000đ. Nếu khách gửi hồ sơ khác cho cùng L2-U1, không cấp thêm 160.000đ vì quyền đã được dành cho R-B810. Chỉ chuyển sang kết quả cuối trong bảng khi có bằng chứng xác nhận RF-COD; phân tích chi tiết ở mục 9.

## 7. Các liên kết cần lưu để một giao dịch không bị cộng nhiều lần

Bốn đối tượng có quan hệ nhưng không thay thế nhau. Một cách nhìn nghiệp vụ cho O-810:

```mermaid
flowchart LR
    O["O-810: một cam kết 1.120.000đ"] --> L1["L1: A750 × 2; ròng 540.000đ"]
    O --> L2["L2: B01 × 1; ròng 360.000đ"]
    O --> L3["L3: C01 × 2; ròng 180.000đ"]
    L1 --> X1["Phần L1-U1"]
    L1 --> X2["Phần L1-U2"]
    X1 --> K1["K-1: A-U1 và B-U1"]
    L2 --> K1
    X2 --> K2["K-2: A-U2 và hai C"]
    L3 --> K2
    B["P-BANK: thu 400.000đ"] --> A["Phân bổ thu cho O-810"]
    C1["P-COD1: thu 450.000đ"] --> A
    C2["P-COD2: thu 270.000đ"] --> A
    A --> O
    C1 -. "thu hộ gắn lần giao" .-> K1
    C2 -. "thu hộ gắn lần giao" .-> K2
```

Mũi tên từ tiền về đơn có nghĩa phân bổ tiền đã thu, không có nghĩa mỗi giao dịch tạo đơn. Đường nối COD đến kiện cho biết căn cứ thu hộ; giao dịch chuyển khoản trả trước vẫn có thể trả cho nhiều phần giao mà không cần giả một kiện riêng.

Các liên kết quan trọng gồm:

| Liên kết | Nội dung cần xác định | Lỗi nếu chỉ giữ một mã tham chiếu chung |
|---|---|---|
| Đơn → dòng | Dòng thuộc đơn và bản chấp nhận nào | Lấy giá hiện tại thay giá đã bán |
| Dòng → phần kiện | Lượng/đơn vị nào đi ở lần thực hiện nào | Giao hai lần hoặc không biết còn thiếu chiếc nào |
| Giao dịch → phân bổ đơn | Bao nhiêu của khoản thu được dùng cho từng nghĩa vụ | Một khoản chung bị tính đủ ở nhiều đơn |
| COD → lần thu hộ/kiện | Khoản phải thu, đã thu, bằng chứng và thay đổi có thẩm quyền | Thu nguyên tổng đơn ở mọi kiện |
| Hồ sơ trả → phần dòng đã giao | Đơn vị nào đủ điều kiện được nhận trả | Hai hồ sơ cùng hoàn một chiếc |
| Nghĩa vụ hoàn → nguồn thu gốc | Số tiền cần đảo và phần đã/đang thực hiện | Hoàn quá thực thu hoặc nhân khoản hoàn chưa rõ |

Không dùng mã vận đơn làm mã giao dịch thu. Một kiện có thể không có COD; một mã vận đơn có thể có nhiều lần giao hoặc điều chỉnh thu hộ. Cũng không dùng mã giao dịch bên ngoài một mình nếu nhà cung cấp có phạm vi tài khoản hoặc môi trường khác nhau; cần định danh đủ để không nhận nhầm một sự kiện kinh tế khác là bản lặp.

## 8. Đối soát trạng thái và số lượng mà không gom thành một nhãn “hoàn thành”

Một trạng thái đơn tổng hợp giúp khách dễ đọc, nhưng các trục bên dưới phải còn độc lập. Sau T2 của O-810, có thể hiển thị “đã giao một phần, còn một kiện”, đồng thời ghi “đã thu 850.000đ, còn 270.000đ theo lịch COD”. Không thể chỉ dùng một nhãn “đã thanh toán” để ngầm cho rằng K-2 đã giao hoặc “đã giao” để ngầm xóa COD2.

### 8.1. Các số lượng cần đọc đúng

Trong ca không thay thế hoặc giao lại, có thể đối chiếu theo từng dòng:

- Lượng đã chấp nhận bằng lượng hủy trước xuất cộng lượng chưa xuất cộng lượng đã xuất của nghĩa vụ đó.
- Lượng đã giao thành công không lớn hơn lượng đã xuất cho lần thực hiện hợp lệ, sau khi loại phần ghi nhận trùng.
- Lượng được nhận trả không lớn hơn lượng đã giao tương ứng và còn quyền trả.
- Lượng đã trả là một phần của lịch sử đã giao, không phải một lượng cộng thêm ngang hàng để tính tổng đã mua.

Ví dụ T2, L1 đặt hai bình nhưng mới giao U1. L1 không được đánh dấu giao đủ chỉ vì K-1 có trạng thái đã giao. L2 đã giao đủ; L3 chưa giao. Khi B được trả về sau T3, lịch sử L2 đã giao một và được nhận trả một vẫn đúng; không sửa lượng đã giao thành không.

Nếu có giao lại, mất kiện hoặc thay thế, cần thêm quan hệ lần thực hiện và lý do bù hàng. Không áp dụng đẳng thức của ca đơn giản lên tổng mọi lần xuất lịch sử. Số lần kho xuất có thể khác số đơn vị bán, nhưng mỗi lượng giao hợp lệ phải được giải thích bằng một nghĩa vụ gốc hoặc một quyết định thay thế đã phê duyệt.

### 8.2. Các số tiền cần đọc đúng

| Số tiền | Cách hiểu trong phạm vi bài | Ví dụ O-810 sau thu đủ |
|---|---|---:|
| Nghĩa vụ gốc | Hàng ròng và phí đã chấp nhận | 1.120.000 |
| Thu thành công gộp | Các khoản khách đã trả không trùng | 1.120.000 |
| Hoàn thành công | Các nghĩa vụ hoàn đã có kết quả cuối thành công | 0 trước trả hàng |
| Hoàn đang xử lý | Phần quyền đã được dành cho khoản chưa biết kết quả cuối | Tách riêng, không cộng như tiền đã về khách |
| Tiền ròng giữ lại | Thu thành công gộp trừ hoàn thành công | 1.120.000 trước trả |

Ở mô hình có điều chỉnh nghĩa vụ, phải lưu bản mới hoặc phần chênh lệch có căn cứ. “Đơn 1.120.000đ” có thể là giá trị gốc còn nguyên lịch sử, trong khi nghĩa vụ sau trả giảm còn 760.000đ. Báo cáo phải đặt tên rõ “gốc”, “điều chỉnh” và “ròng”, không đổi lặng con số rồi làm mất dấu lý do.

## 9. Trả một phần chứng minh vì sao phải nối đúng dòng, kiện và nguồn tiền

Tiếp nối T3, khách trả B của L2. Ca chính quy định: B đủ điều kiện, đã được nhận và kiểm nhận trả; bảo lưu giá các món khách giữ; mã không bị thu hồi thêm; phí giao 40.000đ đã thực hiện không hoàn. Đây là chính sách tình huống, không phải kết luận áp dụng cho mọi giao dịch thực tế.

Quyền hoàn hàng B là **360.000đ**, không phải giá trước mã 400.000đ, không phải nghĩa vụ K-1 650.000đ và không phải COD K-1 450.000đ. B từng ở K-1 chỉ giúp truy vết giao, không quyết định một mình số được hoàn.

Để xác định nguồn, ca mẫu đã lưu phân bổ tiền vào B: 200.000đ từ trả trước ngân hàng và 160.000đ từ thu hộ K-1. Phần còn lại của K-1 được trả bằng COD gồm A-U1 270.000đ và phí 20.000đ. Như vậy 200.000 + 160.000 + 270.000 + 20.000 = 650.000đ đúng nghĩa vụ phần K-1.

| Nghĩa vụ hoàn R-B810 | Nguồn thu gốc | Giá trị | Khi đang chờ | Khi thành công |
|---|---|---:|---|---|
| RF-BANK | Phần P-BANK đã phân cho B | 200.000 | Chiếm 200.000đ quyền, chưa nói khách đã nhận | Ghi hoàn thành công 200.000đ một lần |
| RF-COD | Phần P-COD1 đã phân cho B | 160.000 | Chiếm 160.000đ quyền còn lại | Ghi hoàn thành công 160.000đ một lần |

Phương thức chuyển tiền hoàn cho khoản gốc COD có thể là chuyển khoản theo chính sách và thông tin khách đã được xác minh. **Nguồn tiền gốc** và **kênh trả lại cho khách** là hai thông tin khác nhau; chuyển khoản hoàn COD không biến giao dịch thu gốc thành chuyển khoản.

Sau khi RF-BANK thành công còn RF-COD đang xử lý:

- Thu gộp lịch sử vẫn 1.120.000đ.
- Hoàn thành công 200.000đ, đang xử lý 160.000đ.
- Tiền ròng thực giữ hiện tại là 920.000đ; mục tiêu sau hoàn đủ là 760.000đ.
- Quyền còn để **tạo một nghĩa vụ hoàn mới cho cùng B** là 0, vì 200.000đ đã hoàn và 160.000đ đã có nghĩa vụ đang xử lý.

Sau cả hai thành công: **1.120.000 − 360.000 = 760.000đ**. Số này khớp A còn giữ 540.000đ + hai C 180.000đ + phí 40.000đ. Không giảm thu gốc thành 760.000đ rồi lại trừ hoàn 360.000đ thêm một lần.

Nhận B về chưa đồng nghĩa B lập tức được hứa bán lại. Phải có kết quả kiểm tra và quyết định nhập nguồn bán được. Tương tự, việc hoàn tiền thành công không chứng minh đã nhận B; hai hành vi phải có bằng chứng riêng dù ca chính yêu cầu nhận trả trước hoàn.

## 10. Các ngoại lệ phải giữ được ý nghĩa của bốn đối tượng

### 10.1. Hai khách cùng mua chiếc cuối

Hai giỏ có thể cùng hiển thị một B còn mua được. Khi nhận đơn, chỉ một ý định được cam kết B cuối theo nguồn hàng thật. Giỏ còn lại không được tạo thêm quyền giao chỉ vì đã có bản tổng kết đúng tiền hoặc một yêu cầu thanh toán đã được lập.

Nếu nhận toàn bộ giỏ là chính sách, thiếu B phải không nhận phần đơn giả đủ A/B/C. Nếu cho phép mua phần đủ, cần khách chọn và đồng ý lại tập cùng giá mới. Không tự bỏ B, giữ nguyên mã hoặc thu tiền như ca đủ hàng.

### 10.2. Khách gửi lại yêu cầu đặt vì chưa thấy kết quả

Cùng ý định, cùng nội dung phải đọc lại kết quả đã có hoặc trạng thái cần đối chiếu. Không tạo thêm đơn, thêm phần kiện hay thêm yêu cầu thu độc lập chỉ để có một phản hồi nhanh.

Cùng mã ý định nhưng khác nội dung cần kết quả xung đột rõ ràng. Không trả đơn cũ như thể đã chấp nhận phần sửa. Nếu bản cũ đã nhận O-810, đổi địa chỉ hoặc lượng là một nghiệp vụ thay đổi có phạm vi, không phải ghi đè đơn gốc qua yêu cầu lặp.

### 10.3. Tiền thực nhận đến sau khi hết giữ

Nhánh này độc lập, thay cho ca thu và giao thành công. Giả định O-810 chưa chuyển sang thực hiện, giữ hết hạn hợp lệ, hàng đã giải phóng và B đã cam kết cho người khác. Sau đó một khoản trả trước thực nhận 400.000đ mới được xác nhận. Chính sách của nhánh là không tiếp tục đơn khi thiếu B.

Kết quả phải ghi một khoản thực nhận 400.000đ và một nghĩa vụ trả lại đúng khoản đó; không tự hồi sinh tồn hoặc nhận thêm đơn. Nếu thông báo tiền đến hai lần, vẫn một khoản thu và một nghĩa vụ hoàn. Không hoàn 1.120.000đ tổng đơn khi thực tế chỉ nhận 400.000đ và chưa có COD.

Ngược lại, nếu tiền đã thu thành công trong hạn và đơn đã chuyển phục vụ, tác vụ hạn chờ thu cũ không được giải phóng hàng bằng dữ liệu cũ. Hạn báo giá, hạn chờ trả và thời hạn của nghĩa vụ sau chấp nhận không phải một đồng hồ.

### 10.4. Một kiện thất bại nhưng giao dịch tiền đã thành công

Không đảo tiền chỉ vì đổi nhãn giao. Cần quyết định giao lại, đổi phương án, hủy phần còn lại hay hoàn theo chính sách. Khoản đã thu giữ nguyên lịch sử cho tới khi có giao dịch hoàn/đảo thực sự. Kiện mới phải nối nghĩa vụ cũ, không tạo lượng bán và phí mới một cách ngầm định.

### 10.5. Hai nhân viên cùng nhận trả một chiếc

Cùng hồ sơ gửi lại phải trả trạng thái cũ. Hai hồ sơ khác mã nhưng cùng nhắm B-U1 cũng không được cấp hai quyền 360.000đ. Phần đang chờ cần chiếm quyền ở cấp đơn vị và nguồn thu, không chỉ kiểm tổng hoàn thành công.

Nếu một khoản hoàn bị thất bại xác định, được phép xử lý lại theo quy tắc chứ không mặc định mọi lần chưa thấy kết quả đều thất bại. Nếu kết quả cũ đến muộn, cần đối chiếu đúng giao dịch, tránh vừa hoàn bằng lần mới vừa chấp nhận lần cũ thành hai khoản cho cùng nghĩa vụ.

## 11. Dữ liệu bàn giao và 24 tiêu chí nghiệm thu

Một đặc tả đủ dùng cần cho người thực hiện trả lời được: xem đơn nào, dòng và phần lượng nào, kiện hiện hành hay lịch sử nào, giao dịch nào và khoản phân bổ bao nhiêu. Đừng giao một sơ đồ quan hệ nhưng để trống nghĩa của “đã thu”, “đã giao” và “được hoàn”.

Bộ đầu ra có thể gồm: từ điển bốn đối tượng; quy tắc định danh; ma trận trạng thái theo trục; bảng phân lượng dòng vào kiện; bảng phân thu vào đơn/nguồn; sổ quyền hoàn; các bất biến và ví dụ có số. Mỗi phép cộng cần có phạm vi: một đơn, một lần thực hiện hay một khoản tiền, không cộng chéo các cách nhìn của cùng giá trị.

| Mã | Điều kiện và sự kiện | Kết quả có thể đối chiếu |
|---|---|---|
| OD01 | Nhận đủ giỏ O-810 một lần | Một đơn, ba dòng, năm đơn vị; không dùng số dòng làm số món |
| OD02 | Áp M120 theo dữ kiện gốc | Giảm L1/L2/L3 là 60.000/40.000/20.000đ; hàng ròng 1.080.000đ |
| OD03 | Chốt phí giao 40.000đ | Nghĩa vụ gốc 1.120.000đ; mã không ghi như một khoản thu |
| OD04 | Chia L1 sang K-1 và K-2 | U1 và U2 được nối riêng; không tạo L1 bán mới hoặc nhân lượng |
| OD05 | Đối chiếu phương án kiện hiện hành | Năm đơn vị xuất hiện đúng một lần; phí phân 20.000/20.000đ |
| OD06 | Khách trả trước 400.000đ | Ghi P-BANK một lần, còn 720.000đ theo lịch; chưa suy ra đã giao |
| OD07 | Lập COD cho hai kiện | K-1 450.000đ, K-2 270.000đ; không thu 1.120.000đ ở từng kiện |
| OD08 | K-1 giao và COD1 được xác nhận | L1 giao một, L2 giao một, L3 chưa giao; thu gộp 850.000đ |
| OD09 | K-2 giao nhưng kết quả COD2 chưa rõ | Trạng thái giao và tiền độc lập; không cộng tiền chưa xác nhận hay thu lại ngay |
| OD10 | COD2 thành công, cùng thông báo đến hai lần | Chỉ thu thêm 270.000đ; tổng 1.120.000đ, chưa thu 0 |
| OD11 | Đơn vị giao chuyển tiền thu hộ về người bán | Không thêm một lần thu từ khách; khoản đối soát nối đúng nguồn |
| OD12 | Cùng ý định đặt được gửi lại | Trả cùng O-810 hoặc kết quả chưa rõ; không nhân giữ, kiện hay lệnh thu |
| OD13 | Cùng ý định nhưng đổi lượng hoặc nơi nhận | Không coi nội dung mới đã được chấp nhận; trả xung đột hoặc quy trình sửa có phạm vi |
| OD14 | Hai ý định cùng tranh B cuối | Chỉ một cam kết dùng B; ý định thiếu không tự chấp nhận giỏ cắt bớt |
| OD15 | Giao thất bại rồi tạo kiện thực hiện mới | Giữ lịch sử, nối nghĩa vụ cũ; không đếm hai lần lượng bán hoặc tự thu thêm phí |
| OD16 | Giá danh mục B tăng sau chấp nhận | B của O-810 vẫn ròng 360.000đ; giá mới không ghi đè quyền hoàn |
| OD17 | Nhận trả B hợp lệ theo ca chính | Một quyền 360.000đ, tách khỏi K-1 650.000đ và COD1 450.000đ |
| OD18 | Phân hoàn B theo nguồn đã chốt | RF-BANK 200.000đ và RF-COD 160.000đ; không vượt phần tiền của B |
| OD19 | Ngân hàng hoàn 200.000đ, COD hoàn còn chờ | Thu gộp 1.120.000đ, hoàn thành công 200.000đ, chờ 160.000đ, ròng hiện tại 920.000đ |
| OD20 | Hồ sơ khác xin hoàn cùng B khi OD19 | Không cấp thêm quyền; phần đã thành công và đang xử lý đã chiếm đủ 360.000đ |
| OD21 | Hai khoản hoàn thành công, thông báo lặp | Hoàn lũy kế 360.000đ một lần; ròng 760.000đ khớp A/C/phí |
| OD22 | Nhận B về khu kiểm tra | Chưa tăng lượng hứa bán; hoàn tiền không thay bằng chứng nhập và kiểm nhận |
| OD23 | Nhánh hết giữ, thiếu B, thực nhận muộn 400.000đ | Không hồi sinh hàng; ghi thu 400.000đ và một nghĩa vụ hoàn 400.000đ, không hoàn tổng chưa thu |
| OD24 | Một khoản thu chung được phân cho hai đơn trong biến thể cho phép | Tổng phân bổ không vượt khoản thu, mỗi đơn chỉ cộng phần thuộc mình |

Các ca của nhánh tiền muộn và ca trả B sau giao là độc lập. Không cộng khoản hoàn 400.000đ của OD23 vào lịch sử thành công của O-810 rồi kết luận ca chính được hoàn 760.000đ.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả hoặc dấu hiệu dễ thấy | Cách sửa |
|---|---|---|
| Gọi mỗi kiện là một đơn | Một lần mua xuất hiện hai doanh số; hủy kiện bị hiểu là hủy toàn bộ cam kết | Định nghĩa ranh giới đơn theo trách nhiệm thương mại, nối nhiều kiện về đúng đơn |
| Gọi một dòng là một món | Dòng hai bình bị giao hoặc hoàn chỉ một chiếc | Tách số dòng, lượng bán và đơn vị nhận diện khi cần |
| Khóa dòng trực tiếp vào một kiện duy nhất | Tách giao làm mất vị trí chiếc đã xuất hoặc ghi đè lịch sử | Lưu phân bổ lượng/đơn vị dòng vào từng lần thực hiện |
| Dùng mã vận đơn thay mọi khóa | Không nối được trả trước hoặc hai lần giao lại; dễ nhận nhầm sự kiện | Giữ mã riêng theo đối tượng, liên kết có phạm vi và nguồn ngoài đầy đủ |
| Cộng tiền đơn và tiền các kiện | O-810 bị báo ít nhất gấp đôi giá trị | Chọn số ở đúng cấp; tiền kiện là phân bổ cùng nghĩa vụ, không khoản bán mới |
| Cho mỗi kiện thu toàn bộ phần chưa trả của đơn tại lúc in nhãn | Hai nhãn cùng thu 720.000đ thay vì chia 450.000/270.000đ | Lưu lịch thu và phần đã phân; kiểm tổng khi lập hoặc thay nhãn |
| Xem giao thành công là thu thành công | Che khoản COD chưa rõ hoặc đánh dấu đã trả sai | Giữ bằng chứng và trạng thái tiền riêng; đối chiếu sự kiện có thẩm quyền |
| Cộng chuyển tiền thu hộ lần nữa | Báo thu tiền vượt số khách trả dù không có thu thừa thực | Phân biệt khách trả với người vận chuyển quyết toán cho người bán |
| Coi thông báo lặp là giao dịch mới | Thu, hoàn hoặc giao được nhân đôi | Nhận diện cùng sự kiện kinh tế và đọc lại kết quả; xử lý riêng xung đột nội dung |
| Xóa khoản thực thu thứ hai vì cho là lỗi | Mất dấu tiền thật, không có căn cứ hoàn khoản thừa | Ghi đủ khoản thực nhận khác nhau và tạo quyết định thu thừa/phân bổ phù hợp |
| Hoàn theo giá niêm yết hoặc COD của kiện | B được hoàn 400.000 hoặc 450.000đ thay vì 360.000đ | Dùng phân bổ lịch sử của đúng đơn vị và chính sách điều chỉnh có căn cứ |
| Chỉ trừ quyền khi hoàn thành công | Hai nhân viên cùng cấp hết quyền trong lúc khoản đầu còn chờ | Tính cả phần quyền đã dành cho nghĩa vụ đang xử lý, phân biệt thất bại xác định với chưa rõ |
| Sửa kiện đã giao thành chưa giao khi khách trả | Mất dấu giao hàng và làm lệch lượng được quyền trả | Giữ lịch sử ra, tạo hồ sơ nhận trả và nối đúng phần lượng |
| Hoàn tiền đồng nghĩa nhập hàng bán được | Hàng lỗi được hứa bán trước kiểm tra hoặc tồn bị nhân | Tách tiền, nhận vật lý, kiểm nhận và quyết định tăng nguồn bán |

## Bài thực hành

### Bài 1. Đếm đúng đối tượng trước khi cộng tiền

Một bên bán chấp nhận O-91 gồm X × 2, mỗi X 250.000đ, và Y × 1 giá 150.000đ. Mã giảm 65.000đ phân theo tiền trước mã cho toàn bộ hàng. Phí giao 20.000đ không giảm. Hai X tương đương, chia phần giảm của dòng đều cho từng chiếc.

K-91A chứa X-U1 và Y; K-91B chứa X-U2. Phân 10.000đ phí cho mỗi kiện. Khách trả trước P0 105.000đ, được phân 70.000đ cho phần K-91A và 35.000đ cho phần K-91B; COD dự kiến mỗi kiện bằng nghĩa vụ phần đó trừ trả trước được phân. Cả hai kiện đã giao và ba khoản thu đều có xác nhận thành công không tranh chấp.

1. Có bao nhiêu đơn, dòng, đơn vị, kiện và khoản thu thành công?
2. Tính tiền hàng ròng mỗi đơn vị, nghĩa vụ toàn đơn, nghĩa vụ từng phần kiện và COD từng kiện.
3. Báo cáo lấy tổng đơn cộng tổng hai phần kiện cộng tổng ba khoản thu. Kết quả ấy là bao nhiêu và sai ở đâu?
4. Khách trả một X hợp lệ; bảo lưu giá món giữ, không hoàn phí. Tính quyền hoàn và tiền ròng sau hoàn đủ. Có thể lấy COD của kiện chứa X làm tiền hoàn luôn không?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Một đơn, hai dòng, ba đơn vị, hai kiện và ba khoản thu: P0 cùng hai COD. Số lượng hai X không biến thành hai dòng nếu cam kết của chúng tương đương; tách kiện không tạo thêm đơn.
2. Tổng trước mã 650.000đ. X nhận giảm 50.000đ cho hai chiếc, ròng 450.000đ, mỗi X 225.000đ; Y nhận giảm 15.000đ, ròng 135.000đ. Hàng ròng 585.000đ, phí 20.000đ, toàn đơn 605.000đ. K-91A có 225.000 + 135.000 + 10.000 = 370.000đ, COD 300.000đ sau trả trước 70.000đ. K-91B có 225.000 + 10.000 = 235.000đ, COD 200.000đ sau trả trước 35.000đ. Thu gộp 105.000 + 300.000 + 200.000 = 605.000đ.
3. Báo cáo ra 605.000 + 605.000 + 605.000 = 1.815.000đ. Ba nhóm số là ba cách nhìn cùng một cam kết, không ba nguồn doanh số độc lập. Báo cáo nghĩa vụ gốc dùng 605.000đ; báo cáo thu dùng tổng giao dịch 605.000đ; phần kiện chỉ giúp phân và đối chiếu.
4. Quyền hoàn một X 225.000đ, ròng sau hoàn 605.000 − 225.000 = 380.000đ = X còn lại 225.000 + Y 135.000 + phí 20.000. Không lấy COD 300.000 hoặc 200.000đ làm quyền hoàn; COD phụ thuộc phần trả trước và phí của kiện, không trùng giá ròng X.

</details>

### Bài 2. Món cuối, kiện giao lại và khoản tiền chưa rõ

Giỏ chỉ có Z × 1 giá 500.000đ, mã giảm 50.000đ, phí giao 30.000đ. Kho phục vụ có đúng một Z bán được. Hai khách K1 và K2 cùng thấy còn một. Chính sách nhận toàn bộ hoặc không nhận, không tự thay thế.

K1 gửi I1 với nội dung đúng, được chấp nhận thành O1 và giữ Z một lần. Trình duyệt mất phản hồi nên K1 gửi lại I1 cùng nội dung. K2 gửi I2 riêng. K1 có khoản trả trước P1 180.000đ đã xác nhận thành công; COD còn lại theo phần nghĩa vụ. Kiện K-A của O1 giao thất bại, được hoàn về và kiểm nhận đủ điều kiện. Cửa hàng đóng kiện mới K-B để thực hiện lại cùng nghĩa vụ, không thu phí thêm. K-B giao thành công; tại lúc đó kết quả COD chưa rõ. Sau đối chiếu, C1 được xác nhận thu đúng phần COD; cùng xác nhận C1 đến hai lần.

Nhánh L độc lập: thay cho lịch thu và giao trên, giữ của O1 đã hết hợp lệ trước khi có tiền, Z đã cam kết cho đơn khác, chính sách không tiếp tục O1. Sau đó thực nhận P-L 180.000đ được xác nhận hai lần.

1. Kết quả I1 gửi lại và I2 phải khác nhau thế nào? Số Z đã cam kết tổng cộng cho hai khách có thể là hai không?
2. K-A và K-B có tạo hai đơn hoặc hai đơn vị bán không? Cần nối chúng thế nào để không đếm hai lần giao đúng?
3. Khi K-B đã giao nhưng COD chưa rõ, tính được thu thành công bao nhiêu, phần tiền cần đối chiếu bao nhiêu? Có được lập COD mới chỉ vì chưa thấy kết quả không?
4. Sau xác nhận C1 lặp, thu gộp và nghĩa vụ còn phải thu là bao nhiêu? Việc vận chuyển chuyển tiền thu hộ sau đó có thay thu gộp không?
5. Trong riêng nhánh L, ghi thu và nghĩa vụ hoàn bao nhiêu? Có thể hoàn toàn bộ giá trị đơn gốc không?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. I1 lặp trả cùng O1 hoặc trạng thái đúng của O1, không tạo thêm giữ. I2 là ý định cạnh tranh, thiếu Z thì không nhận theo chính sách toàn bộ. Tổng Z cam kết từ nguồn một chiếc không được thành hai. Hai giỏ lưu ý định vẫn có thể cùng chứa Z trước ranh giới cam kết.
2. Một đơn O1, một dòng, một đơn vị bán và hai kiện lịch sử ở hai lần thực hiện. K-A thất bại/hoàn về; K-B nối nghĩa vụ chưa hoàn thành của K-A/O1. Lượng xuất thực tế có thể có hai lượt, nhưng khách chỉ nhận một Z, không hai món bán. Phần hàng hoàn về phải qua kiểm nhận trước khi dùng cho K-B.
3. Nghĩa vụ 500.000 − 50.000 + 30.000 = 480.000đ. Thu chắc chắn 180.000đ, COD 300.000đ cần đối chiếu. Giao thành công không tự chứng minh đã thu. Không phát hành một lần thu độc lập 300.000đ khi chưa làm rõ C1; phải tránh buộc khách trả hai lần nếu khoản đầu thực ra đã được nhận.
4. C1 chỉ góp 300.000đ một lần. Thu gộp 480.000đ, chưa thu 0. Khoản chuyển thu hộ về người bán là đối soát, không làm thu từ khách thành 780.000đ.
5. Nhánh L có một khoản thực thu 180.000đ và một nghĩa vụ hoàn 180.000đ; không có giao hoặc COD của ca chính. Không hoàn 480.000đ vì chưa thu 300.000đ còn lại; cũng không lấy Z của đơn khác để làm như giữ cũ vẫn tồn tại.

</details>

### Bài 3. Một khoản thu chung, hai đơn và hai lần trả

Nền tảng cho phép một lần checkout X-22 tạo O-A của nhà bán An và O-B của nhà bán Bình. Đồng tiền là đồng Việt Nam; không có điểm, số dư hoặc quà. Chính sách thu chung đã được hai bên nghiệp vụ xác nhận, được lưu theo từng đơn.

- O-A: M × 2, mỗi M 200.000đ, giảm cấp đơn 40.000đ chia đều; phí giao 20.000đ. Hai M đi hai kiện riêng, mỗi kiện được phân 10.000đ phí.
- O-B: N × 1 giá 300.000đ, giảm 30.000đ; phí giao 10.000đ, một kiện.
- Giao dịch ngân hàng P-COMMON thực thu 260.000đ; bản phân bổ cho O-A là 100.000đ và O-B là 160.000đ. Với O-A, chia phần trả trước đều 50.000đ cho mỗi M/kiện; với O-B, phần trả trước 160.000đ gắn N.
- Phần còn lại thu COD ở từng kiện. Mọi hàng đã giao và mọi khoản tiền đã được xác nhận thành công.
- Sau đó nhận trả M-U1 và N hợp lệ ở hai hồ sơ khác nhau. Bảo lưu giá món giữ, không hoàn bất cứ phí giao nào. Phân hoàn M-U1: 50.000đ từ tiền ngân hàng và 130.000đ từ COD; phân hoàn N: 160.000đ từ ngân hàng và 110.000đ từ COD. Các khoản hoàn đều thành công, không có giao dịch khác.

1. Đếm lần checkout, đơn, dòng, đơn vị và kiện. Một giao dịch P-COMMON có buộc phải biến hai đơn thành một không?
2. Tính nghĩa vụ mỗi đơn, tổng lần mua và COD của từng kiện. Kiểm tổng phân P-COMMON.
3. Nêu các liên kết cần có để hoàn M-U1 không làm giảm sai tiền O-B và để N không bị hoàn quá phần thực trả.
4. Tính hoàn theo từng nguồn, tiền ròng từng đơn và toàn lần mua. Kiểm số ròng bằng hàng còn giữ cộng phí.
5. Nếu RF-N ngân hàng còn chờ thay vì thành công, phần quyền 160.000đ ấy có được dùng để lập một nghĩa vụ mới cho cùng N không? Con số “đã hoàn” toàn lần mua thay đổi ra sao so với ca đã hoàn hết?

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Một checkout, hai đơn, hai dòng, ba đơn vị và ba kiện. Mỗi đơn có một dòng nhưng dòng M chứa hai chiếc ở hai kiện. Giao dịch chung không xóa ranh giới trách nhiệm của hai nhà bán; cần bản phân bổ tiền thay vì cưỡng ép thành một đơn.
2. O-A có hàng ròng 360.000đ, mỗi M 180.000đ, phí 20.000đ, nghĩa vụ 380.000đ. Mỗi kiện M có nghĩa vụ 190.000đ và trả trước 50.000đ, nên COD 140.000đ mỗi kiện. O-B có N ròng 270.000đ cộng phí 10.000đ thành 280.000đ, COD 120.000đ. Tổng nghĩa vụ 660.000đ; COD 140.000 + 140.000 + 120.000 = 400.000đ. P-COMMON phân 100.000 + 160.000 = 260.000đ đúng một lần; tổng thu 660.000đ, không phải 920.000đ vì gắn cả 260.000đ vào mỗi đơn.
3. Cần X-22 → O-A/O-B; dòng và đơn vị thuộc từng đơn; phần đơn vị vào kiện; P-COMMON → hai phần phân bổ; các COD → phần nghĩa vụ; hồ sơ trả → M-U1 hoặc N; nghĩa vụ hoàn → phần thu gốc và trạng thái. Một ô “mã lần mua X-22” không đủ để quyết định khoản hoàn thuộc nhà bán và nguồn nào.
4. M-U1 hoàn 180.000đ, N hoàn 270.000đ, tổng 450.000đ. Theo nguồn gốc: ngân hàng hoàn 50.000 + 160.000 = 210.000đ, không vượt thực thu 260.000đ; COD hoàn 130.000 + 110.000 = 240.000đ, không vượt 400.000đ thực thu hộ. O-A ròng 380.000 − 180.000 = 200.000đ = M-U2 180.000 + phí 20.000. O-B ròng 280.000 − 270.000 = 10.000đ phí. Toàn lần mua ròng 210.000đ = M giữ 180.000 + tổng phí 30.000đ.
5. Không. Khoản đang chờ vẫn chiếm phần quyền N 160.000đ, chỉ không được nói đã về khách. Khi các khoản còn lại thành công, hoàn thành công toàn lần mua là 450.000 − 160.000 = 290.000đ; đang xử lý 160.000đ; tiền ròng hiện tại 660.000 − 290.000 = 370.000đ, mục tiêu sau hoàn đủ 210.000đ. Không cấp lại 160.000đ chỉ vì chỉ báo “đã hoàn” chưa gồm khoản ấy.

</details>

### Bài 4. Làm tròn theo đơn vị và hai hồ sơ hoàn chạy đồng thời

Một bên bán chấp nhận O-93 có một dòng W × 3, mỗi chiếc 100.001đ, giảm cấp đơn 30.001đ, không có phí, thuế tách riêng hay quyền lợi khác. Ba chiếc tương đương; phân tiền ròng theo quy tắc làm tròn xuống đến đồng rồi phân phần dư theo thứ tự định danh U1, U2, U3 đã chốt. Đổi thứ tự hiển thị sau mua không đổi thứ tự phân dư.

K-93A chứa U1/U3 và được thanh toán đủ bằng P-A; K-93B chứa U2, được thanh toán đủ bằng COD P-B. Hai kiện đã giao đúng, hai khoản thu đã xác nhận thành công. Giá danh mục sau đó tăng lên 120.000đ nhưng không có sửa đổi cam kết O-93.

Khách trả U1 và U2 hợp lệ qua R1 và R2; bảo lưu giá U3, không thu hồi giảm thêm. Nhận đủ hàng, nhưng U1 hỏng nên không đạt điều kiện bán lại; U2 đạt kiểm nhận và đã có quyết định nhập nguồn bán. R1 tạo hoàn theo đúng phần thực trả U1, kết quả chuyển tiền hiện chưa rõ. R2 hoàn đủ phần thực trả U2 và đã có xác nhận thành công. Nhân viên khác gửi R1B, mã hồ sơ mới nhưng nhắm chính U1. Sau đó khoản hoàn của R1 được xác nhận thành công; thông báo xác nhận đến hai lần. Không có khoản thu hoặc hoàn nào khác.

1. Lập bảng tiền ròng và phần giảm của từng U1/U2/U3, kiểm tổng; tính P-A/P-B và nêu kết quả nếu màn hình đổi thứ tự thành U3/U2/U1.
2. Liệt kê tối thiểu các liên kết cần lưu từ R1/R2 về đơn vị, kiện đã giao và phần khoản thu gốc. Tại sao chỉ kiểm hạn mức hoàn tổng của dòng W chưa đủ để xử lý R1B?
3. Lập sổ tại thời điểm R1 chưa rõ nhưng R2 thành công: thu gộp, hoàn thành công, hoàn đang xử lý, ròng thực giữ và quyền còn được cấp thêm cho U1/U2. Có chấp nhận R1B như một nghĩa vụ hoàn mới không?
4. Viết bốn tiêu chí Given–When–Then cho thứ tự hiển thị thay đổi, R1B, kết quả R1 đến lặp và quyết định nhập nguồn bán. Mỗi tiêu chí phải nêu đối tượng cùng kết quả kiểm được.
5. Tính kết quả cuối về thu/hoàn/ròng và lượng đặt/đã giao/được nhận trả/còn giữ. Nêu lượng được bổ sung vào nguồn bán và giải thích vì sao không bằng số lượng đã hoàn tiền.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Trước giảm 300.003đ; ròng 270.002đ. Làm tròn xuống chia ba được 90.000đ mỗi chiếc, dư hai đồng phân cho U1/U2. U1 ròng 90.001đ và giảm 10.000đ; U2 tương tự; U3 ròng 90.000đ và giảm 10.001đ. Tổng giảm 30.001đ, tổng ròng 270.002đ. P-A = 90.001 + 90.000 = 180.001đ; P-B = 90.001đ. Đổi thứ tự màn hình không thay phần tiền đã chốt; nếu phân lại dư cho U3 thì quyền hoàn lịch sử sẽ lệch một đồng.
2. R1 → O-93/dòng W/U1 → phần giao trong K-93A → phần 90.001đ của P-A; R2 → O-93/dòng W/U2 → K-93B → 90.001đ của P-B. Mỗi nghĩa vụ hoàn có các lần thực hiện và trạng thái riêng, liên kết định danh ngoài đủ phạm vi. Hạn mức toàn dòng còn chứa tiền U3 nên một hồ sơ mới cho U1 vẫn có thể lọt nếu chỉ kiểm tổng; phải khóa phần quyền của đúng U1, không mượn quyền U3 để hoàn lại chiếc U1 lần nữa.
3. Thu gộp 270.002đ; hoàn thành công 90.001đ của R2; đang xử lý 90.001đ của R1; ròng thực giữ 180.001đ. Quyền cấp thêm cho U1 bằng 0 vì đang có nghĩa vụ chiếm đủ; U2 bằng 0 vì đã hoàn đủ. Không tạo nghĩa vụ mới cho R1B. Phải nối đến hồ sơ đang xử lý hoặc đưa về đối chiếu, không gọi R1 thất bại chỉ vì chưa rõ kết quả.
4. Một bộ tiêu chí đủ cụ thể:

   | Given | When | Then |
   |---|---|---|
   | O-93 đã chốt phân dư U1/U2 | Đổi màn hình sang U3/U2/U1 | Ròng U1/U2/U3 vẫn 90.001/90.001/90.000đ; tổng 270.002đ |
   | R1 đang chiếm 90.001đ quyền U1 | R1B khác mã xin hoàn U1 | Không cấp nghĩa vụ hay lệnh chuyển tiền độc lập mới; giữ tham chiếu R1 cần đối chiếu |
   | Khoản hoàn R1 có định danh đã được ghi thành công | Cùng kết quả thành công đến lại | Chỉ cộng R1 90.001đ một lần; tổng hoàn R1/R2 là 180.002đ |
   | Hai đơn vị đã nhận lại nhưng chỉ U2 đạt và được duyệt bán lại | Cập nhật nguồn bán từ kiểm nhận | Chỉ cộng một W bán được từ U2; U1 không tăng nguồn bán dù được hoàn tiền |

5. Cuối ca thu gộp 270.002đ, hoàn thành công 180.002đ, đang xử lý 0, ròng 90.000đ đúng U3 còn giữ. Một đơn, một dòng; đặt ba, đã giao ba, được nhận trả hai, khách giữ một. Không đổi đã giao thành một vì lịch sử giao ba vẫn đúng. Chỉ một chiếc U2 được bổ sung vào nguồn bán theo quyết định đã cho; hai chiếc được hoàn tiền không đồng nghĩa hai chiếc đủ chất lượng bán lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có mã đơn chưa đủ chứng minh đã chấp nhận đủ cam kết mua, và có mã vận đơn chưa đủ chứng minh hàng đã giao?
2. Hai đơn vị cùng mã hàng khi nào cần tách dòng, và khi nào chỉ cần tách phần lượng trong cùng một dòng?
3. Một dòng xuất hiện trong hai kiện có làm số lượng bán tăng không? Cần biết gì trước khi cộng lượng từ các kiện lịch sử?
4. Tại sao khách trả COD cho người thu hộ và người thu hộ chuyển tiền về người bán không phải hai khoản thu từ khách?
5. Hồ sơ hoàn đã tồn tại nhưng giao dịch hoàn còn chờ có ý nghĩa gì đối với số “đã hoàn” và quyền hoàn mới của cùng đơn vị?
6. Nếu một khoản tiền thực nhận thứ hai là thật chứ không phải thông báo lặp, vì sao không được xóa nó để báo cáo khớp tổng đơn?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Mã có thể được cấp ở bước tiếp nhận đề nghị hoặc tạo nhãn. Cam kết đủ hàng cần kết quả chấp nhận cùng nguồn lực hợp lệ; giao thành công cần bằng chứng giao đúng có thẩm quyền. Sự tồn tại của định danh không thay thế các sự kiện nghiệp vụ ấy.
2. Khác nhà bán, biến thể, cấu hình hoặc điều kiện mua có thể là các cam kết khác nhau nên cần dòng riêng. Các chiếc tương đương trong một cam kết có thể chung dòng và tách phần lượng/đơn vị khi giao hay trả khác nhau; tách kiện không tự buộc tách dòng bán mới.
3. Không. Cần xác định phần lượng thuộc nghĩa vụ nào, kiện nào là hiện hành, lần nào bị hủy/thất bại/giao lại và phần nào trùng. Tổng lượt xuất lịch sử có thể lớn hơn lượng bán nhưng lượng thực hiện nghĩa vụ không được cộng trùng.
4. Lần đầu là thực hiện nghĩa vụ trả của khách theo bằng chứng được chấp nhận; lần sau là chuyển giao tiền giữa các bên thu hộ và người bán. Cộng cả hai vào thu từ khách sẽ nhân tiền dù khách chỉ trả một lần.
5. Chưa được tính là tiền hoàn thành công chỉ vì đã tạo hồ sơ. Tuy nhiên, phần quyền đã dành cho nghĩa vụ đang xử lý vẫn phải được giữ; cấp thêm cho cùng đơn vị có thể dẫn đến hoàn đôi khi kết quả đầu đến muộn.
6. Xóa sẽ che tiền khách thực sự đã trả, làm mất căn cứ xử lý thu thừa và sai đối soát. Phải ghi hai khoản thực nhận riêng, phân bổ hợp lệ hoặc lập nghĩa vụ trả lại phần thừa; chỉ gộp thông báo của cùng một sự kiện kinh tế.

</details>

## Checklist nghiệm thu

- [ ] Nêu rõ ranh giới chấp nhận đơn và phân biệt mã đề nghị/mã lần mua với đơn đã nhận cam kết.
- [ ] Phân biệt số dòng với số đơn vị bán; giữ định danh đủ để trả đúng từng phần của dòng.
- [ ] Giữ giá, giảm và quy tắc chia dư theo bản chấp nhận; đổi giá danh mục hay thứ tự hiển thị không thay quyền lịch sử.
- [ ] Kiểm phương án kiện hiện hành phủ đúng lượng được thực hiện, không trùng; giữ quan hệ lần giao lại thay vì xóa lịch sử.
- [ ] Đối chiếu tổng nghĩa vụ phân cho các phần với tổng đơn; không cộng tiền kiện như doanh số mới.
- [ ] Đối chiếu trả trước cộng COD đúng nghĩa vụ còn thu; tách bằng chứng khách trả khỏi chuyển tiền thu hộ về người bán.
- [ ] Kiểm tổng phân bổ một khoản thu không vượt thực nhận; khoản chung cho nhiều đơn chỉ góp đúng phần của từng đơn.
- [ ] Đọc độc lập trạng thái giao, thu, nhận trả và hoàn; trường hợp chưa rõ không bị ép thành thành công hay thất bại.
- [ ] Chứng minh hai ý định mua chiếc cuối không cùng nhận một đơn vị giữ; gửi lại cùng ý định không tăng giữ, đơn hoặc yêu cầu thu.
- [ ] Tính quyền trả/hoàn theo đúng đơn vị đã giao, chính sách và phần thực trả; giữ cả phần quyền đang xử lý để chặn cấp trùng.
- [ ] Kiểm một xác nhận thu/hoàn lặp không tăng tiền; một khoản thực nhận khác có thật vẫn được ghi và xử lý thu thừa.
- [ ] Đối chiếu ròng sau hoàn với hàng còn giữ cùng phí/điều chỉnh hợp lệ; chỉ tăng nguồn bán khi nhận hàng, kiểm nhận và quyết định nhập đạt điều kiện.

## Ghi nhớ

Đơn giữ cam kết mua, dòng giữ bản chất món và tiền theo đơn vị, kiện giữ lịch sử thực hiện vật lý, còn giao dịch giữ lịch sử tiền. Khi các liên kết và phạm vi cộng đúng, người mua, kho và đối soát có thể đọc những trạng thái khác nhau mà vẫn giải thích được cùng một lần mua, không nhân hàng, nhân thu hoặc nhân quyền hoàn.

## Tài liệu tham khảo

Các nguồn sau giúp đối chiếu cách phân tách và liên kết dữ liệu. Chúng không thay thế việc chốt chính sách của doanh nghiệp về COD, phân phí, làm tròn hay điều kiện trả trong từng ca; đặc biệt, đối tượng `Fulfillment` của nền tảng không mặc nhiên đồng nhất một-một với kiện vật lý của mọi hệ thống.

1. [Shopify — FulfillmentLineItem, GraphQL Admin API](https://shopify.dev/docs/api/admin-graphql/latest/objects/FulfillmentLineItem): Tra mối nối từ thực hiện về dòng đơn và số lượng được thực hiện, hữu ích khi một dòng được chia ra nhiều phần giao.
2. [Shopify — OrderTransaction, GraphQL Admin API](https://shopify.dev/docs/api/admin-graphql/latest/objects/OrderTransaction): Tra loại giao dịch, trạng thái, số tiền và giao dịch gốc để tách vòng đời thanh toán khỏi trạng thái thực hiện đơn.
3. [Shopify — Refund, GraphQL Admin API](https://shopify.dev/docs/api/admin-graphql/latest/objects/Refund): Tra quan hệ hồ sơ hoàn với đơn, dòng và giao dịch; tài liệu lưu ý có hồ sơ hoàn chưa bảo đảm tiền đã được trả về khách.
4. [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cách nhận diện yêu cầu gửi lại và phát hiện khác biệt tham số. Cơ chế có phạm vi và thời gian lưu riêng, nên không thay thế việc giữ định danh ý định mua và nghĩa vụ hoàn trong toàn bộ vòng đời đơn.
