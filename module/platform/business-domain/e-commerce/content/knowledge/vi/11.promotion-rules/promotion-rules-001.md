# Phân biệt điều kiện tham gia, phạm vi hàng áp dụng và quyền lợi nhận được

> **Trọng tâm:** Tách quyền tham gia, hàng đóng góp điều kiện và hàng nhận quyền lợi để giải thích đúng ưu đãi của từng dòng mua. **Nguyên tắc cốt lõi:** Đúng người chưa đủ để giảm mọi hàng; quyền lợi chỉ được cam kết khi đúng phạm vi, công thức và tài nguyên, còn hoàn sau mua phải bám phân bổ lịch sử.

## Mục tiêu học tập

- Phân biệt điều kiện khách/kênh/thời gian với điều kiện của tập hàng trong một chương trình.
- Thiết kế riêng tập góp ngưỡng và tập nhận quyền lợi tới chào bán, dòng và phần lượng.
- Tính cơ sở ngưỡng, mức giảm có trần, phân bổ và tổng phải trả mà không trộn phí hoặc nguồn thanh toán.
- Kiểm chứng điểm giữ hàng/suất, cuộc đua tài nguyên cuối và yêu cầu đặt lại cùng ý định.
- Xác định tiền của phần trả từ thực trả lịch sử, đồng thời ngăn hoàn trùng hoặc tự khôi phục lượt.

## 1. Một câu quảng cáo có thể chứa ba quyết định khác nhau

“Thành viên mua đơn từ một triệu được giảm 10%” nghe như một quy tắc duy nhất. Nhưng để tính tiền, cửa hàng phải trả lời ít nhất ba câu hỏi: người này và lần mua này có được tham gia không; những dòng và phần số lượng nào trong giỏ được dùng để xét hoặc nhận ưu đãi; cuối cùng khách được giảm khoản nào, bao nhiêu, dưới hình thức gì. Nếu cả ba bị gộp vào một cờ `promotionEligible`, hệ thống có thể báo khách đủ điều kiện nhưng giảm nhầm hàng, hoặc tính đúng phần trăm trên một cơ sở không được phép dùng.

Bài học tập trung vào ba lớp của luật khuyến mãi trong thương mại điện tử:

1. **Điều kiện tham gia:** ai, trên kênh nào, trong thời gian nào và với giới hạn nào được quyền yêu cầu xét chương trình.
2. **Phạm vi hàng áp dụng:** dòng, biến thể, chào bán và lượng nào có vai trò trong luật. Bên trong lớp này cần phân biệt hàng **đóng góp điều kiện** với hàng **nhận quyền lợi**.
3. **Quyền lợi nhận được:** phép biến đổi tiền, phí hoặc lượng quà sau khi các điều kiện liên quan đã đạt và quyền tài nguyên đã được xác nhận.

Đây không phải ba màn hình quản trị bắt buộc phải tách riêng. Chúng là ba ý nghĩa nghiệp vụ cần đặc tả riêng dù được cấu hình trong cùng một chương trình. Đầu ra cần có là một hợp đồng quyết định đủ rõ để nhóm phát triển, vận hành và kiểm thử cùng giải thích được số tiền ở từng dòng giỏ và dòng đơn.

Các chính sách và số liệu trong bài là giả định phục vụ học tập. Không xem chúng là quy định pháp luật hay cách hoạt động mặc định của một nền tảng cụ thể. Kiến thức phân tích nghiệp vụ chung không được nhắc lại; trọng tâm là quyền mua, quyền hưởng ưu đãi và tiền của giao dịch thương mại điện tử.

## 2. Đặt tên đúng cho từng lớp của luật

### 2.1. Điều kiện tham gia không phải công thức giảm

Điều kiện tham gia có thể gồm trạng thái thành viên đã xác thực, kênh ứng dụng, thời gian bắt đầu và kết thúc, thị trường, quyền của một nhóm khách hoặc số lần được dùng. Có chương trình mở cho mọi khách nhưng chỉ còn một suất; có chương trình còn ngân sách nhưng khách đã dùng hết lượt riêng. Hai kết quả này cần được phân biệt trong đặc tả và dấu vết vận hành.

Các điều kiện về giá trị hoặc lượng hàng là điều kiện giao dịch. Chúng cần được kiểm bằng tập hàng cụ thể, không chỉ đặt một câu “đơn đạt ngưỡng” trong điều kiện tham gia. Việc tách riêng giúp thấy rõ một khách đúng nhóm nhưng giỏ chưa đạt vẫn không được giảm, trong khi khách sai nhóm không được hưởng dù giỏ lớn hơn nhiều lần ngưỡng.

### 2.2. Phạm vi hàng không chỉ là một danh sách sản phẩm

Một luật có thể gắn theo danh mục, sản phẩm, biến thể, nhà bán, chào bán, lô, kênh hoặc tổ hợp của các cấp đó. Danh sách mã sản phẩm cha thường không đủ để xác định giá trị nhận ưu đãi. Hai biến thể của cùng sản phẩm có thể thuộc hai chào bán khác nhau; một nhà bán tham gia và nhà bán kia không tham gia.

Trong một chương trình, nên đặt tên hai tập:

- **Tập đóng góp điều kiện:** hàng dùng để tính ngưỡng tiền, lượng mua, cơ cấu giỏ hoặc điều kiện “mua X”.
- **Tập nhận quyền lợi:** hàng được giảm tiền, nhận giá đặc biệt hoặc được phát kèm theo điều kiện “tặng Y”.

Hai tập có thể bằng nhau, giao nhau một phần hoặc hoàn toàn khác nhau. Không được mặc định chúng giống nhau chỉ vì giao diện quản trị có một trường “sản phẩm áp dụng”.

### 2.3. Quyền lợi là một kết quả có đơn vị và giới hạn

“Giảm 10%”, “bớt 100.000đ”, “miễn phí giao” và “tặng một chiếc” không thể dùng chung một phép tính. Mỗi quyền lợi cần nêu thành phần chịu tác động, cơ sở tính, tỷ lệ hoặc số tiền, mức tối đa, đơn vị lượng và giới hạn lặp lại. Một mã giảm 100.000đ không tạo ra nghĩa vụ trả tiền mặt cho khách khi giá trị hàng được hưởng chỉ có 70.000đ, trừ khi chương trình có một quyền lợi hoàn tiền riêng được đặc tả rõ.

| Lớp | Câu hỏi phải trả lời | Ví dụ kết quả | Không được suy ra |
|---|---|---|---|
| Tham gia | Khách và lần mua có được xét chương trình không? | Thành viên còn một lượt, mua trên ứng dụng trong hạn | Được giảm trên mọi hàng trong giỏ |
| Đóng góp điều kiện | Dòng/lượng nào làm cơ sở xét ngưỡng? | A và B của S1 góp 1.000.000đ | Cả A và B cùng nhận giảm |
| Nhận quyền lợi | Dòng/lượng nào chịu phép giảm hoặc nhận quà? | Chỉ A của S1 được giảm | Bị loại khỏi tập nhận thì cũng không được góp ngưỡng |
| Quyền lợi | Giảm thành phần nào, bao nhiêu, theo trần nào? | Giảm A 10%, tối đa 50.000đ cho chương trình trong đơn | Trừ thêm 50.000đ cho mỗi chiếc hoặc mỗi lần gửi lại |
| Cam kết | Quyền lợi đã được giữ hoặc tiêu dùng chưa? | Một suất được giữ cùng đơn trong mười phút | Chỉ xem giỏ đã chiếm một lượt |

Một thiết kế tốt cho phép giải thích cả kết quả đạt và không đạt. “Không áp dụng” chỉ là nhãn cuối; phía sau cần có căn cứ thuộc đúng lớp và đúng phiên bản dữ liệu.

## 3. Mô hình hóa điều kiện tham gia theo đúng ngữ cảnh

### 3.1. Xác định chủ thể và nguồn xác thực

Nếu luật dành cho thành viên, cần biết thành viên là tài khoản đã xác thực, nhóm do cửa hàng duyệt hay chỉ là người đã đăng ký nhận tin. Không dùng một cờ do trình duyệt gửi lên làm bằng chứng cuối cùng về quyền nhóm. Nếu giới hạn theo người, phải định nghĩa đơn vị nhận diện mà cửa hàng có thể kiểm soát và được phép sử dụng; không mặc định mỗi giỏ, mỗi email hoặc mỗi thiết bị tương đương một người.

Phân tích cần chỉ rõ khi nào kiểm lại quyền. Khách có thể đăng xuất sau khi xem giỏ hoặc đổi tài khoản trước lúc đặt. Kết quả tính xem trước của tài khoản cũ không được mang sang tài khoản mới. Với đơn đã được chấp nhận hợp lệ, việc khách đổi màn hình hay tài khoản xem không tự viết lại quyền lợi lịch sử của đơn.

### 3.2. Thời gian và giới hạn cần có điểm quyết định

Một khoảng hiệu lực phải có thời điểm bắt đầu, kết thúc, múi giờ và quy tắc tại dấu bằng. Ví dụ `[09:00, 10:00)` theo UTC+7 nghĩa là đúng 09:00 được xét, đúng 10:00 không nhận một quyền mới. Thời gian hiển thị trên máy khách chỉ có tác dụng thông tin; kết quả phải dựa vào mốc quyết định có thẩm quyền của cửa hàng.

Giới hạn cũng phải có đơn vị: một lần cho mỗi khách trong toàn chương trình, ba chiếc mỗi đơn, ngân sách 20 triệu cho toàn đợt hay một suất cuối dùng chung nhiều kênh. Không thể kiểm đúng bằng một bộ đếm “đã dùng” nếu không phân biệt lượng đang giữ, đã dùng và đã được giải phóng có căn cứ.

### 3.3. Thiếu dữ kiện không đồng nghĩa không đủ hoặc đã đủ

Khách chưa đăng nhập thì quyền thành viên có thể chưa xác định, không phải đã được xác nhận là khách thường. Chưa biết địa chỉ có thể chưa xác định thị trường và khả năng dùng ưu đãi phí giao. Nếu dữ liệu quyền nhóm đang lỗi, hệ thống không được lấy kết quả cũ không rõ hiệu lực để cam kết giá thấp.

Trong hợp đồng quyết định, tối thiểu nên phân biệt:

- **Đạt:** có đủ bằng chứng cho lần xét này.
- **Không đạt:** có bằng chứng một điều kiện không thỏa.
- **Chưa xác định:** còn thiếu dữ kiện hoặc nguồn kiểm tra chưa trả kết quả đáng tin.
- **Không còn quyền mới:** hết lượt, hết suất hoặc chương trình đã đóng tại điểm nhận mới.

Thông điệp có thể gọn hơn các mã vận hành, nhưng không được làm khách hiểu rằng nhập thêm địa chỉ chắc chắn sẽ được giảm khi các điều kiện khác vẫn chưa đạt.

## 4. Thiết kế tập hàng đóng góp điều kiện

### 4.1. Chọn đúng dòng, chào bán và lượng

Giả sử giỏ chứa hai áo A của S1, một túi B của S1 và một thẻ quà tặng E. Luật chỉ nhận A và B của S1 làm hàng đóng góp. E có giá trị tiền nhưng không được cộng ngưỡng. Một áo cùng mẫu do S2 bán cũng không được góp nếu S2 ngoài phạm vi. Không lấy tổng giỏ đã có sẵn làm cơ sở ngưỡng rồi cố trừ ngoại lệ sau khi đã tính ưu đãi.

Một dòng có thể chứa lượng lớn hơn lượng được đóng góp. Ví dụ chương trình chỉ tính tối đa ba đơn vị mỗi khách hoặc chỉ nhận lượng mua bình thường, không tính lượng quà. Khi đó cần tách số lượng dòng, lượng đóng góp, lượng nhận giảm và lượng đã giữ quyền. Chúng không phải những tên khác nhau cho cùng một số.

### 4.2. Chốt lớp tiền của ngưỡng

“Đơn từ một triệu” cần được viết lại thành cơ sở cụ thể: tiền hàng nào, trước hay sau giảm trực tiếp, trước hay sau chính chương trình đang xét, đã gồm thuế theo cơ sở giá nào, có tính phí giao không. Trong bài mẫu, ngưỡng tính trên tiền hàng A/B của S1 trước giảm của chương trình, không tính E và phí giao; giá hàng đã bao gồm các thành phần được cửa hàng dùng trong cơ sở tiền mẫu, không cộng thuế riêng.

Nếu dùng tiền sau giảm của chính chương trình để xét lại ngưỡng, có thể tạo vòng lặp: đạt ngưỡng nên giảm, giảm xong lại dưới ngưỡng nên mất giảm, bỏ giảm lại đạt. Phải định nghĩa một cơ sở không tự mâu thuẫn hoặc một chính sách lựa chọn kết quả rõ ràng, không để phần mềm tự lặp đến lúc “ổn”.

### 4.3. Biến động giỏ làm thay đổi tập đóng góp

Bỏ dòng, giảm lượng, đổi biến thể, đổi nhà bán hoặc chọn chỉ mua một phần đều có thể thay tập. Một món không giao được không được tiếp tục góp ngưỡng cho phần giỏ khách thực sự xác nhận mua, trừ khi chương trình có một căn cứ cam kết khác đã được định nghĩa. Hàng ở mục “để mua sau” không tự thuộc giỏ đang xét.

Việc cộng ngưỡng ở giỏ và việc bảo lưu quyền sau khi nhận đơn là hai chính sách khác nhau. Không dùng luật bảo lưu của đơn cũ để cho giỏ mới góp hàng đã bỏ. Cũng không dùng giỏ mới sau trả hàng để tự thu hồi ưu đãi đã cam kết trong đơn lịch sử.

## 5. Thiết kế tập nhận quyền lợi mà không gộp sai phạm vi

### 5.1. Một hàng có thể góp ngưỡng nhưng không được giảm

Trong chương trình mẫu, A và B cùng góp ngưỡng, nhưng chỉ A nhận giảm. B không “bị bỏ quên”; B có vai trò kích hoạt điều kiện. Bảng giải thích tiền cần cho thấy A giảm 50.000đ, B giảm 0đ và lý do phạm vi. Nếu chia tiền giảm theo tỷ trọng toàn giỏ, cả B lẫn E sẽ nhận một phần không đúng hợp đồng.

Ngược lại, trong chương trình “mua hai A được giảm một B”, A có thể chỉ đóng góp lượng còn B mới là hàng nhận quyền lợi. Nếu không có B trong giỏ, đủ lượng A chưa chắc tạo được một khoản giảm. Cần chốt hệ thống gợi ý thêm B, cho khách tự chọn B hay tự thêm một quà đã được khách chấp thuận; không lấy việc đủ điều kiện làm quyền thêm hàng hoặc thu tiền thay khách.

### 5.2. Phạm vi phải gắn với biến thể và chào bán thật

Một ưu đãi cho áo đỏ cỡ M không tự áp cho áo đỏ cỡ L. Một giá do S1 tài trợ không tự chuyển cho S2 khi cửa hàng đề xuất thay thế. Dòng đơn phải giữ định danh biến thể/chào bán được chấp nhận, nguồn chương trình và phần lượng được hưởng để vận hành biết đang hoàn cho phần nào.

Nếu chương trình cho khách chọn một món trong nhiều món được tặng, phải tách **tập có thể chọn** khỏi **món đã chọn và giữ được**. Quà hết tồn có thể khiến quyền quà chưa thực hiện được, không có nghĩa được thay bằng món khác hoặc quy thành tiền mặt ngoài chính sách.

### 5.3. Chốt quy tắc chọn khi chỉ một phần được hưởng

“Giảm cho một món rẻ nhất” cần định nghĩa rẻ theo giá nào, trước hay sau giảm dòng, có tính nhiều chiếc trong cùng dòng không, đồng hạng chọn theo khóa nào và có cho lặp theo từng nhóm mua không. Thứ tự sắp xếp giao diện không được làm đổi chiếc được giảm hoặc phần tiền sau này được hoàn.

| Tình huống | Điều phải chốt | Sai sót cần ngăn |
|---|---|---|
| Một dòng hai chiếc, chỉ một chiếc nhận giảm | Đơn vị nhận, khóa lượng và phần tiền từng chiếc | Hoàn chiếc không hưởng giảm theo giá của chiếc có giảm |
| Hai nhà bán cùng SKU | Chủ thể tài trợ và chào bán được tham gia | Lấy tiền của chương trình S1 giảm cho S2 |
| Quà có nhiều màu | Tập được chọn, lựa chọn khách xác nhận và tồn quà | Đổi màu quà âm thầm khi hết tồn |
| Món rẻ nhất đồng giá | Giá so sánh và khóa đồng hạng ổn định | Đổi thứ tự dòng làm đổi quyền lợi |
| Một phần lượng bị hủy trước nhận | Tập và tổng mới cần khách xác nhận | Giữ ngưỡng của lượng không còn mua |
| Một phần lượng được trả sau mua | Phân bổ lịch sử, chính sách thu hồi/bảo lưu đã chốt | Chạy lại luật khuyến mãi hiện tại |

## 6. Định nghĩa quyền lợi bằng phép tính và vòng đời

### 6.1. Quyền lợi tiền hàng

Với quyền giảm phần trăm có trần, có thể diễn đạt:

```text
Cơ sở nhận giảm = tổng giá trị của lượng thuộc tập nhận quyền lợi
Giảm tính theo tỷ lệ = cơ sở nhận giảm × tỷ lệ
Giảm chương trình = min(giảm tính theo tỷ lệ, trần chương trình,
                        khả năng nhận giảm còn lại của tập được hưởng)
Tiền hàng sau chương trình = tiền hàng trước chương trình − giảm phân bổ
```

Đây là dạng công thức của giả định đang xét, không thay cho chính sách kết hợp nhiều chương trình. Nếu cửa hàng đã áp một giảm trực tiếp, phải chỉ rõ phần trăm mới nhân trên tiền trước hay sau giảm đó. Cùng tỷ lệ 10% có thể cho hai kết quả khác khi thứ tự thay đổi.

Một khoản giảm tiền hàng không tự giảm phí giao. Một phiếu giảm phí giao không tự giảm tiền hàng để làm đạt một ngưỡng khác. Số dư dùng để thanh toán không phải giảm giá: nghĩa vụ tiền của đơn vẫn giữ, chỉ nguồn dùng để trả thay đổi.

### 6.2. Quyền quà và quyền phí

Với quà tặng, kết quả cần nêu mã hàng, lượng, giá phải trả cho quà, tồn quà được giữ và cách xử lý thiếu quà. Với giảm phí, cần nêu nhóm giao, dịch vụ, địa chỉ, mức phí gốc và trần giảm. Nhãn “miễn phí giao” không được dùng nếu khách vẫn phải trả phụ phí ngoài phạm vi mà nhãn che đi.

Có thể tồn tại quyền lợi dự kiến nhưng chưa giữ được tài nguyên. Ví dụ hệ thống tính được giảm 50.000đ nhưng chưa xác nhận suất còn; hoặc biết khách được chọn quà nhưng chưa xác định màu còn tồn. Nên trình bày đúng mức chắc chắn thay vì gọi mọi kết quả tính xem trước là “đã nhận”.

### 6.3. Phân bổ, làm tròn và giới hạn quyền hoàn

Khoản giảm cấp chương trình cần phân bổ xuống đúng tập nhận và phần lượng. Nếu kết quả có phần lẻ, phải có bước tiền và quy tắc chia dư ổn định. Tổng giảm các dòng phải bằng giảm chương trình; mỗi lượng không được giảm vượt thành phần tiền được phép giảm. Không đẩy phần dư vào một dòng bị loại chỉ để tổng cộng đẹp.

Sau nhận đơn, phân bổ đã chấp nhận trở thành căn cứ cho tiền của phần hủy/trả theo chính sách giao dịch. Việc một khách còn quyền dùng chương trình hôm nay không quyết định số tiền được hoàn cho chiếc đã mua hôm qua. Nghĩa vụ hoàn, yêu cầu xử lý hoàn và kết quả tiền thành công là ba trạng thái riêng; gửi yêu cầu chưa có nghĩa tiền đã được trả lại.

## 7. Sản phẩm mẫu: một khách đúng nhóm, hai tập hàng khác nhau

### 7.1. Dữ kiện độc lập của chương trình PM-A

Cửa hàng S1 bán qua ứng dụng với các giá sau. Tất cả số tiền là VND, không có giảm dòng khác hoặc khoản thuế cộng riêng trong ca mẫu. Phí giao cho giỏ cơ sở là 30.000đ và không nhận giảm từ PM-A.

| Dòng | Biến thể/chào bán | Lượng | Đơn giá | Tiền trước PM-A | Góp ngưỡng? | Nhận giảm PM-A? |
|---|---|---:|---:|---:|---|---|
| L-A | Áo A đen M, S1 | 2 | 300.000đ | 600.000đ | Có | Có |
| L-B | Túi B, S1 | 1 | 400.000đ | 400.000đ | Có | Không |
| L-E | Thẻ quà tặng E bán như một mặt hàng | 1 | 200.000đ | 200.000đ | Không | Không |

E trong bảng là hàng khách mua, không phải số dư dùng trả tiền cho đơn. Không đánh đồng hai vai trò chỉ vì đều mang tên thẻ quà tặng.

Hợp đồng PM-A:

- Khách phải là thành viên đã xác thực tại điểm nhận quyền mới và đặt trên ứng dụng.
- Cửa sổ nhận mới là `[09:00, 10:00)` theo UTC+7 của ngày bán giả định.
- Một lần dùng cho mỗi khách trong toàn chương trình. Tại đầu ca còn đúng một suất chung; A còn đúng hai chiếc có thể cam kết, B và E đủ tồn.
- Ngưỡng từ 1.000.000đ, tính trên A/B của S1 trước giảm PM-A. Không tính E, phí giao hoặc giỏ “để mua sau”.
- Chỉ A của S1 nhận giảm 10%, tối đa 50.000đ cho PM-A trong một đơn. Không có chương trình khác kết hợp trong ca.
- Xem giỏ không chiếm suất. Khi chấp nhận đơn, cửa hàng phải xác nhận đồng thời lượng hàng và một suất chương trình; một điều kiện không đạt thì không chấp nhận toàn bộ giỏ trong ca này.
- Đơn được nhận trong hạn giữ quyền mười phút kể từ thời điểm nhận, dù cửa sổ nhận mới kết thúc trước đó. Thanh toán thành công trong hạn chuyển quyền đang giữ sang đã dùng, không trừ thêm suất.
- Hết hạn chỉ kết thúc quyền khi trạng thái tiền đã được xử lý theo quyết định có thẩm quyền. Tiền đến sau khi đơn đã kết thúc không tự phục hồi đơn.
- Khi trả hàng sau giao, ca mẫu bảo lưu ưu đãi phần giữ lại, không phục hồi lượt khách hoặc suất chương trình. Phí giao không hoàn trong nhánh trả một chiếc A. Chính sách này là giả định đã chấp nhận, không phải kết luận chung cho mọi cửa hàng.

### 7.2. Tính đúng ba lớp trước khi nhận đơn

Khách K1 đã xác thực là thành viên, mua trên ứng dụng và được xét lúc 09:59. Quyền tham gia đạt; quyền mới còn có thể được yêu cầu nhưng chưa bị chiếm chỉ vì hệ thống đang tính giỏ.

```text
Tiền hàng toàn giỏ trước PM-A = 600.000 + 400.000 + 200.000
                             = 1.200.000đ
Cơ sở ngưỡng = L-A + L-B = 1.000.000đ → đạt ngưỡng
Cơ sở nhận giảm = L-A = 600.000đ
Giảm tỷ lệ = 600.000 × 10% = 60.000đ
Giảm sau trần = min(60.000, 50.000) = 50.000đ
```

Giảm 50.000đ phân bổ hết vào L-A. Hai chiếc A đồng giá cùng được hưởng nên mỗi chiếc nhận 25.000đ giảm và có thực trả 275.000đ. L-B và L-E không nhận phần giảm nào.

| Thành phần | Trước PM-A | Giảm PM-A | Sau PM-A |
|---|---:|---:|---:|
| L-A, hai chiếc | 600.000đ | 50.000đ | 550.000đ |
| L-B | 400.000đ | 0đ | 400.000đ |
| L-E | 200.000đ | 0đ | 200.000đ |
| Tổng tiền hàng | 1.200.000đ | 50.000đ | 1.150.000đ |
| Phí giao | 30.000đ | 0đ | 30.000đ |
| Tổng cần trả | 1.230.000đ | 50.000đ | 1.180.000đ |

Nhìn tổng giỏ 1.200.000đ không đủ để tái hiện kết quả. Phải biết 1.000.000đ nào đóng góp ngưỡng và 600.000đ nào được hưởng. Cũng không lấy mức giảm trước trần 60.000đ làm số tiền đã cấp.

### 7.3. Một thay đổi giỏ có thể tác động khác nhau lên ba lớp

Các nhánh sau độc lập, đều bắt đầu từ giỏ cơ sở trước khi được nhận. Ngoài thay đổi nêu trong từng hàng, chính sách, đơn giá và phí giao 30.000đ giữ nguyên; nhánh đổi địa chỉ quy định riêng phí mới.

| Thay đổi | Cơ sở ngưỡng | Cơ sở nhận giảm | Giảm PM-A | Tổng mới cần xác nhận |
|---|---:|---:|---:|---:|
| Không đổi | 1.000.000đ | 600.000đ | 50.000đ | 1.180.000đ |
| Bỏ E | 1.000.000đ | 600.000đ | 50.000đ | 980.000đ |
| Bỏ B | 600.000đ | 600.000đ | 0đ, chưa đạt ngưỡng | 830.000đ |
| Giảm A còn một chiếc | 700.000đ | 300.000đ | 0đ, chưa đạt ngưỡng | 930.000đ |
| Đổi địa chỉ, phí giao thành 50.000đ, các điều kiện khác vẫn đạt | 1.000.000đ | 600.000đ | 50.000đ | 1.200.000đ |
| Đăng xuất, chưa xác định lại quyền khách | 1.000.000đ | 600.000đ dự kiến | Chưa được cam kết | Không nhận bằng tổng có PM-A cũ |

Bỏ E làm tổng phải trả giảm nhưng không làm đổi kết quả ngưỡng hay quyền lợi. Bỏ B làm mất giảm dù B trước đó không nhận giảm. Đổi phí giao không đổi ngưỡng trong chính sách này. Đó là giá trị thực tế của việc không dùng một “tập hàng áp dụng” cho mọi phép tính.

### 7.4. Sản phẩm bàn giao đầu-cuối cho phát triển và kiểm thử

Gói mẫu dùng đúng PM-A, giỏ L-A/L-B/L-E và chính sách mục 7.1. Nhánh chính có K1 xác nhận V5 và 1.180.000đ, R1 được nhận thành O1 lúc 09:59:50, tiền được xác nhận thành công lúc 10:03, sau đó giao đủ. Một A được chấp thuận trả; nghĩa vụ RF1 gắn với lượng đó và có xác nhận hoàn thành công 275.000đ. Các lần thử lại trong bảng không tạo thêm đơn hay khoản tiền.

| Quy tắc | Given — căn cứ | When — sự kiện | Then — kết quả và bằng chứng |
|---|---|---|---|
| PM-01 — Xét ba lớp | K1 là thành viên trên ứng dụng, còn trong hạn, giỏ V5 như mục 7.1 | Tính xem trước | Lưu quyền tham gia đạt, cơ sở ngưỡng 1.000.000đ, cơ sở giảm 600.000đ, giảm sau trần 50.000đ; B/E không nhận giảm. Chưa giữ hàng hoặc suất chỉ vì xem giỏ |
| PM-02 — Nhận giao dịch | K1 xác nhận V5/tổng 1.180.000đ; R1 chưa có kết quả | Quyết định nhận lúc 09:59:50 khi đủ hai A và một suất | Tạo một O1, giữ hai A và một suất tới 10:09:50; lưu phiên bản PM-A, chào bán, lượng và phân bổ A275.000đ/chiếc, B400.000đ, E200.000đ, phí30.000đ. Nếu không giữ đủ thì không nhận toàn giỏ |
| PM-03 — Nối ý định | R1 đã tạo O1, phản hồi bị mất | Gửi lại R1 cùng nội dung sau 10:00; hoặc gửi R1 với A còn một | Cùng nội dung trả O1 và trạng thái hiện có, không tăng đơn/giữ/lượt/thu. Khác nội dung trả xung đột; không mượn quyền V5 cho một giỏ mới |
| PM-04 — Thu và thực hiện | O1 còn quyền theo hạn riêng, tổng được chấp nhận 1.180.000đ | Xác nhận thu thành công lúc 10:03 rồi giao đủ | Một khoản thu thực 1.180.000đ; suất đang giữ chuyển đã dùng đúng một lần, không trừ thêm suất, không hủy chỉ vì cửa sổ nhận mới đóng |
| PM-05 — Trả đúng phần | O1 đã giao đủ; một A được chấp thuận trả, chưa có hoàn | Lập RF1 cho lượng trả một A | Một nghĩa vụ 275.000đ theo phân bổ gốc; không hoàn giá300.000đ, không tính lại ngưỡng, không tự trả lượt; trước kết quả tiền chỉ ghi phải hoàn/đang xử lý |
| PM-06 — Khép và chống lặp | RF1 đang xử lý cho đúng một A | Nhận xác nhận hoàn thành công rồi nhận lại cùng kết quả | Một khoản hoàn thành công275.000đ, phần giữ905.000đ; đối chiếu với thu1.180.000đ. Lượng trả, hoàn lũy kế và quyền chương trình không tăng lần hai |

**Vì sao chọn thiết kế này?**

1. **Lưu ba lớp thay vì một cờ:** khi bỏ B, chỉ cần lần theo vai trò góp ngưỡng để giải thích mất giảm; không kết luận sai rằng B được hưởng ưu đãi.
2. **Gắn quyền lợi tới lượng A:** trần50.000đ áp một lần rồi phân bổ25.000đ/chiếc làm căn cứ cho trả một chiếc; chỉ lưu tổng đơn không đủ.
3. **Giữ hàng và suất tại cùng quyết định nhận:** giỏ xem trước không chiếm quyền, còn O1 không thể thành công với hàng hoặc suất mới chỉ được xác nhận một nửa.
4. **Tách nhận mới, quyền cũ và kết quả tiền:** đóng cửa sổ lúc10:00 không xóa O1 hợp lệ; gửi lại hoặc thông báo tiền lặp cũng không trở thành một giao dịch mới.

**Nhánh ngoại lệ độc lập — chưa xác minh được quyền thành viên:** bắt đầu lại từ V5 trước nhận, không tiếp nối O1 đã giao. Nếu nguồn kiểm quyền K1 chưa trả được bằng chứng đáng tin, kết quả là chưa xác định; không nhận theo tổng1.180.000đ và không chiếm suất như đã đủ quyền. Giữ giỏ, giải thích phần cần kiểm tra và cho thử lại cùng ngữ cảnh. Nếu khách chủ động chọn mua không dùng PM-A, hiển thị tổng1.230.000đ và chỉ nhận sau xác nhận mới cùng kiểm tra tồn hiện hành; không tự đổi sang giá cao rồi thu. Khi có bằng chứng quyền về sau, phản hồi cũ không được ghi đè phiên bản giỏ khách đã đổi.

## 8. Từ kết quả xem trước đến quyền đã được cam kết

### 8.1. Chấp nhận phải bảo vệ cả hàng lẫn suất

Hai khách đều có thể nhìn thấy giỏ hợp lệ trước khi một người chốt trước. Trong ca PM-A, K1 và K2 cùng muốn hai chiếc A và cùng có quyền nhóm; chỉ còn hai A và một suất. Hệ thống phải có một thứ tự quyết định có thẩm quyền. Tối đa một đơn được chấp nhận với hai A và một suất; người còn lại không được nhận đơn với giá đã giảm rồi chờ xử lý thiếu tồn sau đó.

Điều này không bắt buộc phân tích nghiệp vụ phải chọn công nghệ khóa cụ thể. Đặc tả cần nêu bất biến và kết quả kiểm chứng: không vượt tổng tồn cam kết, không vượt suất, không để giữ một nửa tài nguyên rồi báo thành công. Nếu chấp nhận toàn giỏ thất bại, các giữ tạm của chính lần thử phải được xử lý đúng vòng đời; không giữ treo một suất khiến khách khác không thể mua.

```mermaid
flowchart TD
    A["Nhận phiên bản giỏ và ý định đặt"] --> B{"Đã có kết quả cho cùng ý định?"}
    B -->|"Có, cùng nội dung"| C["Trả kết quả đã có, không tạo tác động mới"]
    B -->|"Có, khác nội dung"| D["Báo xung đột, không dùng lại quyền cũ"]
    B -->|"Chưa"| E{"Đủ bằng chứng tham gia?"}
    E -->|"Thiếu hoặc không đạt"| F["Giải thích và yêu cầu dữ kiện hoặc lựa chọn mới"]
    E -->|"Đạt"| G["Xác định tập góp ngưỡng và tập nhận quyền lợi"]
    G --> H{"Đạt điều kiện giỏ và có quyền lợi hợp lệ?"}
    H -->|"Không"| F
    H -->|"Có"| I["Tính giảm, trần và phân bổ theo đúng dòng lượng"]
    I --> J{"Khách đã xác nhận tổng và phạm vi hiện tại?"}
    J -->|"Chưa"| F
    J -->|"Rồi"| K{"Nhận đồng thời được hàng và suất?"}
    K -->|"Không"| L["Không nhận toàn giỏ, xử lý giữ tạm và báo kết quả mới"]
    K -->|"Có"| M["Lưu đơn, phân bổ và quyền có hạn"]
    M --> N["Theo dõi thanh toán, thực hiện và quyền sau mua"]
```

### 8.2. Gửi lại yêu cầu không phải một lần dùng mới

K1 gửi yêu cầu R1 với phiên bản giỏ V5 và tổng 1.180.000đ. Sau khi đơn O1 đã được nhận, đường truyền mất phản hồi. R1 được gửi lại sau 10:00. Nếu cùng ý định và cùng nội dung, hệ thống nối tới O1 và trả trạng thái hiện có; không xét như một đơn mới rồi báo chương trình hết hạn, cũng không tạo thêm O2 hoặc trừ thêm lượt.

Nếu R1 được gửi lại với lượng A đổi từ hai xuống một, đó là xung đột nội dung. Không được dùng quyền đã giữ cho giỏ V5 để chấp nhận giỏ khác. Một ý định đặt mới cần được xác định rõ và qua chính sách hiện hành; không âm thầm đổi mã rồi tiếp tục thu tiền khi khách chưa chấp thuận tổng mới.

### 8.3. Hạn chương trình khác hạn quyền của đơn đã nhận

Giả sử O1 được nhận lúc 09:59:50, giữ đến 10:09:50. Thanh toán xác nhận thành công lúc 10:03 vẫn có thể dùng quyền O1 theo hợp đồng mẫu dù chương trình không nhận mới sau 10:00. Quyền đang giữ chuyển sang đã dùng một lần; không giải phóng suất lúc 10:00 rồi cho người khác dùng cùng suất.

Trong nhánh độc lập, O1 đã hết hạn, được kết thúc có căn cứ và giải phóng đúng quyền trước khi phát hiện tiền đến muộn. Cửa hàng ghi khoản tiền thực đến, không tự sống lại O1, không tái giữ hai A hoặc suất đã có chủ khác. Nghĩa vụ xử lý tiền thừa/hoàn toàn bộ được theo dõi đến kết quả thực. Nếu tiền chưa rõ, cần đối soát theo cùng tham chiếu thay vì tạo nhiều yêu cầu thu hoặc hoàn mới.

## 9. Quyền lợi sau mua không được tính lại như giỏ mới

### 9.1. Trả một chiếc trong dòng đã nhận giảm

Tiếp tục nhánh O1 đã được nhận hợp lệ, thu thành công 1.180.000đ và giao đủ. Sau đó một chiếc A được chấp thuận trả theo chính sách mẫu. Cửa hàng đã bảo lưu ưu đãi phần giữ lại, không hoàn phí giao và không có khoản hoàn trước đó.

```text
Thực trả lịch sử của một A = 300.000 − 25.000 = 275.000đ
Nghĩa vụ hoàn tiền hàng cho một A = 275.000đ
Phần tiền giữ lại sau khi khoản hoàn thành công:
  A còn một chiếc             275.000đ
  B                          400.000đ
  E                          200.000đ
  Phí giao                    30.000đ
  Tổng giữ                   905.000đ
Đối chiếu: 275.000 + 905.000 = 1.180.000đ đã thu
```

Không hoàn 300.000đ theo đơn giá trước giảm. Không tính lại ngưỡng còn 700.000đ rồi truy thu 25.000đ giảm của chiếc A còn giữ, vì điều đó trái chính sách đã nêu. Không phục hồi lượt khách hay suất PM-A chỉ vì khách trả một phần; giả định phục hồi cần được đặc tả riêng nếu cửa hàng muốn áp dụng.

Một dòng bị loại khỏi tập nhận như B vẫn có quyền trả hàng của giao dịch theo chính sách riêng. “Không nhận giảm PM-A” không có nghĩa “không được trả”. Ngược lại, quyền được trả hàng không có nghĩa sẽ nhận lại giá niêm yết hoặc giá đang bán hiện tại.

### 9.2. Bỏ hàng trước nhận là một nhánh khác

Nếu khách bỏ một A trước khi có O1, giỏ chỉ còn một A, B và E. Cơ sở ngưỡng là 700.000đ, không đủ, tổng mới 930.000đ. Cửa hàng trình bày lại tổng và chỉ nhận sau khi khách đồng ý với giao dịch đó. Đây là tính lại giỏ, không phải hoàn 250.000đ hay 275.000đ, vì chưa có khoản thu lịch sử để hoàn.

Nếu cửa hàng buộc hủy một phần đơn đã trả tiền do sự cố hàng, cần nêu chính sách cho nguyên nhân đó. Không tự dùng cùng một quy tắc cho khách đổi ý, cửa hàng thiếu hàng và hàng bị chặn chất lượng. Từng nguyên nhân có thể có cam kết khác nhau về phí, bảo lưu ưu đãi và bồi hoàn. Chỉ sau khi chính sách đã rõ mới xác định nghĩa vụ tiền.

### 9.3. Không để nhiều yêu cầu sử dụng lại cùng quyền tiền

Một nghĩa vụ hoàn đang chờ cho chiếc A đã chiếm quyền xử lý 275.000đ của phần lượng đó. Timeout không chứng minh khoản hoàn thất bại. Khi thông báo thành công đến hai lần, chỉ ghi một kết quả cho cùng nghĩa vụ; không tăng hoàn lũy kế hoặc lượng đã trả lần hai.

Nếu khách tiếp tục trả chiếc A thứ hai trong một nhánh được chấp thuận, phải kiểm phần lượng còn quyền, khoản đang xử lý và khoản đã hoàn trước khi lập nghĩa vụ bổ sung. Không chia lại 50.000đ giảm cho một chiếc còn lại rồi làm biến mất căn cứ của chiếc đã trả. Phân bổ lịch sử và số lượng được xử lý phải đi cùng nhau.

## 10. Hồ sơ quyết định và bảng phân xử để bàn giao

### 10.1. Dữ liệu tối thiểu giúp tái hiện kết quả

Không cần ghi toàn bộ dữ liệu cá nhân của khách vào nhật ký khuyến mãi. Cần lưu các tham chiếu và bằng chứng đủ phục vụ quyết định trong phạm vi được phép: chương trình/phiên bản, ngữ cảnh đã xác thực, lần xét, phiên bản giỏ, dòng/chào bán, lượng đóng góp/nhận, các cơ sở tiền và kết quả.

| Nhóm thông tin | Nội dung nên xác định | Câu hỏi được trả lời |
|---|---|---|
| Chương trình | ID, phiên bản, cửa sổ nhận mới, chính sách kết hợp, trần | Luật nào đã được dùng? |
| Tham gia | Tham chiếu quyền nhóm, kênh, mốc quyết định, giới hạn | Vì sao khách được hoặc không được xét? |
| Hàng đóng góp | ID dòng/chào bán, lượng, cơ sở tiền và lý do loại | Ngưỡng một triệu gồm những gì? |
| Hàng nhận | Dòng/lượng, giá cơ sở, phạm vi tài trợ | Vì sao A giảm còn B không giảm? |
| Tính quyền lợi | Tỷ lệ, giảm trước trần, trần thực dùng, phân bổ và dư | 50.000đ đến từ phép tính nào? |
| Quyền tài nguyên | Mã giữ hàng, mã giữ suất, hạn và trạng thái chuyển | Có dùng hai lần suất cuối không? |
| Giao dịch | Ý định đặt, nội dung, đơn, tổng khách xác nhận | Gửi lại có nhân đôi đơn không? |
| Sau mua | Lượng lịch sử, thực trả, nghĩa vụ hoàn, kết quả và lũy kế | Đã hoặc còn được hoàn bao nhiêu? |

Một mã lý do cần chỉ được phạm vi và hành động kế tiếp phù hợp. Kết quả `MISSING_CUSTOMER_CONTEXT` không nên được trình bày thành “mã không tồn tại”; kết quả hết suất không nên hướng dẫn khách tăng thêm tiền hàng như thể chỉ thiếu ngưỡng. Chi tiết vận hành hoặc chống lạm dụng không cần công bố toàn bộ cho khách.

### 10.2. Bảng quyết định rút gọn của PM-A

Mỗi hàng dưới đây là một lần xét độc lập, trừ hàng gửi lại nêu rõ đã có O1. Không cộng dồn số lần hoặc lượng giữa các hàng kiểm thử.

| Mã | Đầu vào đáng chú ý | Lớp quyết định | Kết quả bắt buộc |
|---|---|---|---|
| D01 | Khách chưa xác thực; giỏ cơ sở | Tham gia chưa xác định | Có thể giải thích điều kiện, không cam kết PM-A như đã đạt |
| D02 | Khách thường đã xác thực; giỏ cơ sở | Tham gia không đạt | Không cấp PM-A; không đổi nhóm dựa vào giá trị giỏ |
| D03 | Thành viên mua qua website; chương trình chỉ cho ứng dụng | Kênh không đạt | Không cấp PM-A trên website |
| D04 | Thành viên trên ứng dụng, đúng 10:00, chưa có đơn | Hết nhận mới | Không giữ suất mới bằng kết quả xem trước trước 10:00 |
| D05 | Thành viên hợp lệ, A600.000đ và E500.000đ, không B | Phạm vi ngưỡng | Cơ sở chỉ 600.000đ, không đạt dù tổng hàng 1.100.000đ |
| D06 | Giỏ cơ sở, đủ tài nguyên | Ngưỡng và tập nhận | Ngưỡng 1.000.000đ; giảm A50.000đ; B/E0đ |
| D07 | Giỏ cơ sở nhưng suất đã được đơn khác giữ hợp lệ | Quyền tài nguyên | Không nhận toàn giỏ bằng PM-A; không trừ thêm suất |
| D08 | Giỏ cơ sở nhưng A chỉ còn một chiếc | Tồn và phạm vi giỏ | Không nhận toàn giỏ; mua một chiếc cần giỏ và tổng mới |
| D09 | R1 cùng nội dung đã tạo O1, gửi lại sau 10:00 | Chống lặp | Nối O1, không tạo đơn/giữ/thu mới hoặc từ chối như lần đặt mới |
| D10 | R1 cũ nhưng nội dung đổi lượng A | Xung đột ý định | Không dùng quyền của O1 cho nội dung khác |
| D11 | O1 trả một A theo chính sách mẫu | Sau mua | Nghĩa vụ 275.000đ, không tính lại luật hiện tại |
| D12 | Kết quả hoàn D11 đến hai lần | Kết quả tiền | Một khoản hoàn 275.000đ cho nghĩa vụ, không hoàn trùng |

## 11. Tiêu chí nghiệm thu có thể quan sát

Các tiêu chí dưới đây gắn kết quả trên màn hình với tác động lên dòng, tồn, lượt và tiền. Một thông báo đúng không bù được việc đã giữ thừa tài nguyên ở phía sau.

1. **Đúng nhóm nhưng chưa đủ giỏ:** Cho thành viên trên ứng dụng trong hạn, A600.000đ và E500.000đ. Khi xét PM-A, cơ sở ngưỡng là 600.000đ và không cấp giảm; E không được cộng để vượt ngưỡng.
2. **Đủ giỏ nhưng sai người:** Cho khách thường đã xác thực có giỏ cơ sở. Khi tính giỏ, không cam kết PM-A dù A/B đủ một triệu; hệ thống không tự gán quyền thành viên.
3. **Thiếu quyền nhóm:** Cho khách chưa đăng nhập. Khi xem giỏ, nhãn nếu có phải nói rõ điều kiện còn thiếu; số tiền giảm dự kiến không được dùng để thu như một kết quả đã xác nhận.
4. **Biên thời gian:** Với cùng giỏ hợp lệ và chưa có quyền cũ, quyết định đúng 09:00 được xét, đúng 10:00 không nhận mới theo UTC+7. Đồng hồ máy khách không thay mốc cửa hàng.
5. **Hai tập khác nhau:** Với giỏ cơ sở, cơ sở ngưỡng bằng 1.000.000đ và cơ sở giảm bằng 600.000đ. Tiền giảm chỉ xuất hiện trên A, không phân bổ sang B hoặc E.
6. **Trần đúng cấp:** A có hai chiếc. Khi tính 10% từ 600.000đ, chỉ cấp 50.000đ cho cả PM-A trong đơn, không cấp 50.000đ cho từng chiếc.
7. **Bỏ hàng không góp:** Khi khách bỏ E trước nhận, giảm PM-A vẫn 50.000đ và tổng mới 980.000đ được trình bày trước xác nhận.
8. **Bỏ hàng kích hoạt:** Khi khách bỏ B trước nhận, PM-A không còn đạt; tổng mới 830.000đ được xác nhận lại, không giữ quyền từ giỏ cũ.
9. **Đổi phạm vi chào bán:** Khi A được đổi sang chào bán không tham gia, hàng đó không còn tự đóng góp hoặc nhận PM-A. Hệ thống không âm thầm dùng S1 để tính giá nhưng tạo đơn cho chủ thể khác.
10. **Tranh suất và hàng cuối:** Với hai A và một suất còn lại, hai khách đồng thời đặt giỏ cơ sở. Tối đa một đơn nhận hai A và một suất; không tồn tại hai quyền đang hiệu lực cho cùng tài nguyên cuối.
11. **Không chấp nhận nửa vời:** Nếu không giữ được suất hoặc hàng ở điểm nhận toàn giỏ, kết quả không là đã nhận đơn; giữ tạm của lần thất bại được xử lý, không treo suất vô thời hạn.
12. **Gửi lại cùng nội dung:** Khi R1 đã được nhận nhưng phản hồi mất, gửi lại R1 cùng nội dung nối O1, không thêm đơn, giữ hàng, giữ suất, lượt hoặc khoản thu.
13. **Gửi lại khác nội dung:** Khi R1 đổi lượng, hệ thống phát hiện xung đột và không dùng quyền của giỏ cũ để thu tổng mới.
14. **Bảo lưu quyền có hạn:** O1 nhận 09:59:50, quyền giữ tới 10:09:50. Tiền thành công 10:03 chuyển quyền đang giữ thành đã dùng một lần, không từ chối chỉ vì cửa sổ nhận mới kết thúc.
15. **Tiền sau kết thúc:** Trong nhánh đơn đã kết thúc hợp lệ rồi tiền mới đến, hệ thống ghi khoản thu thực, không tự phục hồi O1 và theo dõi nghĩa vụ xử lý tiền đến kết quả.
16. **Hoàn đúng lượng:** O1 đã thu/giao đủ, một A được chấp thuận trả, chưa có hoàn trước. Nghĩa vụ là 275.000đ, phần giữ 905.000đ; tổng đối chiếu 1.180.000đ.
17. **Không hoàn trùng:** Nếu kết quả hoàn chiếc A đến hai lần, chỉ ghi một khoản 275.000đ; lũy kế, lượng đã trả và lượt chương trình không bị thay đổi lần hai.
18. **Giá lịch sử không bị thay:** Sau nhận O1, đổi giá A hoặc luật PM-A rồi xử lý trả một A. Căn cứ hoàn vẫn là phân bổ của O1 và chính sách đã chấp nhận, không phải luật hiện hành.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả cụ thể | Cách sửa |
|---|---|---|
| Dùng một cờ “đủ khuyến mãi” cho mọi lớp | Không biết vì sao người đúng nhóm nhận sai tiền | Lưu kết quả theo quyền tham gia, tập đóng góp, tập nhận và phép giảm |
| Cộng tổng giỏ làm ngưỡng | Thẻ E hoặc phí giao giúp đạt chương trình vốn loại chúng | Đặt tên cơ sở tiền và liệt kê thành phần góp ngưỡng |
| Cho tập đóng góp bằng tập nhận mặc định | Giảm cho B trong khi B chỉ kích hoạt ngưỡng | Đặc tả hai tập và ca chúng khác nhau |
| Lọc ở sản phẩm cha nhưng bán biến thể/chào bán khác | Quyền tài trợ và giá áp dụng không thuộc hàng khách mua | Giữ phạm vi tới biến thể, nhà bán, chào bán và lượng |
| Trần cấp đơn bị áp mỗi chiếc | Hai chiếc cùng nhận 50.000đ thay vì cả đơn 50.000đ | Ghi rõ cấp trần, đơn vị và thứ tự trước phân bổ |
| Giảm phí bị trộn thành giảm tiền hàng | Sai ngưỡng, sai số tiền hoàn khi trả hàng | Tách thành phần và nhóm giao nhận quyền lợi |
| Xem giỏ là đã dùng suất, hoặc không tính suất đang giữ | Khách bị mất lượt vì xem; hai đơn nhận cùng suất cuối | Chốt điểm giữ, tiêu dùng và giải phóng với trạng thái rõ |
| Cùng yêu cầu gửi lại được xét như đơn mới | Nhân đôi đơn hoặc báo sai hết hạn cho giao dịch đã nhận | Nối ý định và nội dung với kết quả đã có |
| Cho gửi lại mã cũ với lượng khác | Giỏ mới sử dụng quyền và tổng cũ | Phát hiện xung đột, yêu cầu một quyết định mới phù hợp |
| Trả hàng làm tính lại toàn bộ giỏ hiện tại | Thu hồi ưu đãi hoặc hoàn sai thực trả | Dùng phân bổ lịch sử, lượng và chính sách sau mua đã chốt |
| Timeout tiền được coi là đã thất bại | Tạo khoản thu/hoàn mới khi lần cũ có thể thành công | Giữ tham chiếu, đối soát kết quả, không dùng lại quyền tiền |
| Số dư trả tiền được gọi là ưu đãi | Thổi phồng tiền tiết kiệm và làm mất căn cứ hoàn nguồn | Tách nghĩa vụ đơn khỏi nguồn thanh toán và quyền khuyến mãi |

Một bộ kiểm thử chỉ nhìn tổng cuối có thể bỏ lọt hai sai sót bù nhau. Ví dụ giảm nhầm 20.000đ cho B và giảm thiếu 20.000đ cho A vẫn ra tổng 50.000đ. Sai phạm vi chỉ lộ khi khách trả một phần. Vì vậy cần kiểm cả tổng và từng dòng/lượng, không chỉ nhãn chương trình đã áp dụng.

## Bài thực hành

### Bài 1. Phân vai hàng đóng góp và hàng nhận giảm

Chương trình Q1 dành cho thành viên trên ứng dụng trong thời gian còn hiệu lực. Chỉ hàng A và B của S1 góp vào ngưỡng từ 900.000đ trước giảm Q1; chỉ B của S1 nhận giảm 20%, tối đa 60.000đ mỗi đơn. E không góp và không nhận. Không có giảm khác, thuế cộng riêng hoặc phí giao trong bài. Mỗi ca độc lập, đủ tồn và đủ suất.

| Ca | Người mua và giỏ |
|---|---|
| X | Thành viên; A600.000đ, B400.000đ, E200.000đ |
| Y | Thành viên; A600.000đ, E500.000đ |
| Z | Khách thường đã xác thực; A600.000đ, B400.000đ |

Yêu cầu:

1. Với mỗi ca, xác định kết quả tham gia, cơ sở ngưỡng và tập nhận.
2. Tính giảm Q1 và tổng phải trả cho mỗi ca. Với ca sai nhóm, vẫn tính tổng mua bình thường không có Q1 theo giả định khách đã chọn tiếp tục.
3. Giải thích vì sao không thể dùng cùng một tổng giỏ để tính ngưỡng và tiền giảm.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. X đạt điều kiện khách/kênh; ngưỡng A+B là 1.000.000đ, tập nhận chỉ B400.000đ. Y đúng nhóm nhưng cơ sở ngưỡng chỉ A600.000đ, không đạt; không có B nhận giảm. Z sai nhóm dù ngưỡng hàng là 1.000.000đ; không được cấp quyền Q1.
2. X giảm `min(400.000 × 20%, 60.000) = 60.000đ`, tổng `1.200.000 − 60.000 = 1.140.000đ`. Y không giảm, trả 1.100.000đ. Z không giảm, trả 1.000.000đ theo lựa chọn tiếp tục đã giả định. Không cộng dồn quyền giữa ba ca.
3. E thuộc tổng mua nhưng không góp ngưỡng; A góp ngưỡng nhưng không nhận giảm. Ở X, tổng giỏ 1.200.000đ, cơ sở ngưỡng 1.000.000đ và cơ sở giảm 400.000đ là ba số khác nhau. Nhân 20% lên bất kỳ hai số đầu đều sai phạm vi dù trần đôi khi có thể che kết quả sai đó.

</details>

### Bài 2. Phân biệt thay giỏ với trả hàng sau mua

Cửa hàng có chương trình Q2: khách đủ quyền, hàng A/B cùng góp ngưỡng từ 1.000.000đ trước Q2, chỉ A nhận giảm 10%, tối đa 50.000đ mỗi đơn. Giỏ cơ sở gồm hai A giá 300.000đ/chiếc và một B giá 400.000đ; phí giao 30.000đ không góp ngưỡng và không được giảm. Không có thuế cộng riêng hoặc chương trình khác. Hai chiếc A cùng nhận giảm như nhau. Khi trả sau giao, bảo lưu ưu đãi phần giữ, phí giao không hoàn, không phục hồi lượt chương trình.

Hai nhánh độc lập:

- Nhánh M: trước nhận đơn và chưa thu tiền, khách bỏ một A. Phí giao vẫn 30.000đ.
- Nhánh N: đơn cơ sở đã được nhận, thu đủ và giao đủ; khách được chấp thuận trả một A, chưa có hoàn trước đó. Sau lập nghĩa vụ hoàn, thông báo thành công được gửi hai lần.

Yêu cầu:

1. Tính giỏ cơ sở, phân bổ giảm cho từng chiếc A và tổng cần trả.
2. Tính tổng mới của M và nêu thao tác xác nhận cần có; có khoản hoàn nào không?
3. Tính nghĩa vụ hoàn và phần tiền giữ lại của N; giải thích cách xử lý thông báo lặp và lượt chương trình.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Tiền hàng cơ sở 1.000.000đ đạt ngưỡng. Cơ sở giảm A600.000đ, giảm tỷ lệ60.000đ bị chặn còn50.000đ; mỗi A giảm25.000đ, thực trả275.000đ. B400.000đ; hàng sau giảm950.000đ; cộng phí30.000đ thành980.000đ.
2. M chỉ còn A300.000đ+B400.000đ, cơ sở700.000đ không đạt; tổng730.000đ. Phải trình bày việc mất Q2 và tổng mới để khách xác nhận trước nhận giao dịch. Chưa thu tiền nên không có khoản hoàn lịch sử; chênh250.000đ giữa hai tổng không phải nghĩa vụ hoàn.
3. N hoàn275.000đ cho một A. Phần giữ gồm A275.000đ+B400.000đ+phí30.000đ=705.000đ; `275.000+705.000=980.000đ`. Một nghĩa vụ nhận hai thông báo thành công vẫn chỉ có một khoản hoàn275.000đ; không tăng lượng trả hoặc hoàn lũy kế lần hai. Theo chính sách bài, không phục hồi lượt và không truy thu25.000đ giảm của A còn giữ.

</details>

### Bài 3. Thiết kế bằng chứng cho suất cuối và yêu cầu gửi lại

Chương trình Q3 nhận mới trong `[14:00, 15:00)` UTC+7, dành cho thành viên trên ứng dụng, một lần mỗi khách. Giỏ duy nhất của mỗi khách gồm hai A giá300.000đ/chiếc và một B giá400.000đ; A/B góp ngưỡng1.000.000đ trước Q3, chỉ A giảm10% tối đa50.000đ. Phí giao30.000đ không giảm; không có chương trình hay thuế cộng riêng khác. Kho còn hai A và một suất Q3, B đủ tồn. Chấp nhận toàn giỏ phải giữ đồng thời hàng và suất; quyền có hạn mười phút từ nhận. Tiền trong hạn chuyển quyền sang đã dùng; tiền sau khi đơn đã kết thúc hợp lệ không phục hồi đơn.

Lúc14:59:50, K1 và K2 đều đã đủ quyền và cùng gửi ý định đặt riêng cho cùng loại giỏ. Một giỏ thắng được nhận, nhưng phản hồi về thiết bị khách bị mất. Ý định thắng được gửi lại cùng nội dung lúc15:00:05, rồi cùng mã nhưng giảm A còn một chiếc lúc15:00:10. Trong nhánh độc lập về thanh toán, đơn thắng đã kết thúc hợp lệ sau hết hạn, sau đó khoản tiền980.000đ mới được phát hiện đến.

Yêu cầu:

1. Nêu kết quả tiền và tài nguyên tối đa được phép có sau hai yêu cầu ban đầu; không cần giả định K1 hay K2 thắng.
2. Viết kết quả mong đợi cho hai lần gửi lại, gồm tác động lên đơn, hàng, suất và tiền.
3. Nêu kết quả của nhánh tiền đến muộn và ít nhất bốn bằng chứng cần lưu để kiểm tra không cấp hoặc thu/hoàn trùng.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Mỗi giỏ nếu được nhận có cơ sở ngưỡng1.000.000đ, giảm A50.000đ, tổng980.000đ. Chỉ tối đa một đơn được nhận với hai A và một suất đang giữ; yêu cầu còn lại không được nhận bằng tổng có Q3. Không bắt buộc danh tính người thắng, nhưng tổng quyền hàng/suất đang hiệu lực không được vượt tồn/suất cuối và không để lần thất bại giữ treo quyền.
2. Lần15:00:05 cùng ý định/nội dung nối đơn đã có và trả trạng thái hiện tại. Không tạo đơn khác, không giữ thêm hàng/suất, không gia hạn vô cớ và không thu lần hai; cửa sổ nhận mới hết không xóa kết quả nhận trước đó. Lần15:00:10 khác nội dung phải được phát hiện xung đột; không mang quyền của giỏ hai A sang giỏ một A, không thu tổng tự tính lại bằng mã cũ. Muốn giao dịch mới cần quyết định và lựa chọn mới theo chính sách hiện hành.
3. Nhánh muộn ghi đúng980.000đ tiền thực đến và gắn tham chiếu đơn/ý định. Không phục hồi đơn, giữ lại hai A hoặc tái chiếm suất đã được giải phóng hợp lệ. Theo dõi nghĩa vụ xử lý/hoàn tiền980.000đ tới bằng chứng kết quả, không báo đã hoàn khi chỉ lập yêu cầu. Bằng chứng gồm: mã ý định và nội dung; mốc/phiên bản quyết định chương trình; mã đơn và phân bổ dòng; mã giữ hàng/suất, hạn và chuyển trạng thái; tham chiếu thu thực; mã nghĩa vụ hoàn và tham chiếu xử lý/kết quả. Các bằng chứng này phải cho thấy cùng việc gửi lại không tạo thêm tác động mới, kể cả khi kết quả thanh toán đến chậm hoặc lặp.

</details>

### Bài 4. Thiết kế phạm vi theo lượng và lựa chọn rẻ nhất

Chương trình Q4 chỉ cho thành viên đã xác thực trên ứng dụng trong hạn; các nguồn kiểm tra quyền đang hoạt động. Hàng A/B của S1 góp vào ngưỡng từ900.000đ trước Q4. Chỉ **một chiếc B của S1 có giá thấp nhất** nhận giảm50%, tối đa80.000đ cho chương trình trong đơn. Đồng giá chọn theo khóa lượng B-1 trước B-2, không theo thứ tự giao diện. Không có ưu đãi khác hay thuế cộng riêng. Của cùng nhà bán nhưng khác chương trình không tự được tham gia.

Giỏ gồm hai A250.000đ/chiếc của S1, hai B220.000đ/chiếc của S1 và một C300.000đ của S2. C không góp ngưỡng và không nhận Q4. Phí giao30.000đ không góp và không giảm. Đủ hàng, đủ suất; khách xác nhận toàn giỏ nếu tổng đúng. Khi trả sau giao, bảo lưu ưu đãi phần giữ, không hoàn phí và không phục hồi lượt. Quy tắc lượng ở đơn được lưu ổn định; trong nhánh trả, yêu cầu đã xác định rõ B-2 là lượng được chấp thuận xử lý, không tự suy chọn B-2 chỉ từ ảnh món hàng.

Yêu cầu:

1. Lập ba kết quả tham gia, tập góp ngưỡng và lượng nhận; tính giảm, tiền mỗi lượng B và tổng cần trả.
2. Trong nhánh độc lập trước nhận/chưa thu, bỏ một A, giữ nguyên phí. Tính lại và nêu điều khách cần xác nhận.
3. Trong nhánh giỏ gốc đã thu/giao đủ, trả B-2 được chấp thuận. Tính nghĩa vụ hoàn và phần giữ; giải thích vì sao không chia bình quân mức giảm cho hai B ở thời điểm trả.
4. Trong nhánh trước nhận khác, khách đổi chào bán cả hai B sang S2 cùng đơn giá. Nêu quyết định về ngưỡng/quyền lợi và tổng không dùng Q4 nếu khách chọn tiếp tục; không mang quyền của S1 sang S2.
5. Nêu ít nhất bốn trường bằng chứng giúp lần gửi lại R4 hoặc kết quả hoàn lặp không tạo thêm quyền lợi hay tiền.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Khách đạt tham gia theo giả định. Tập góp gồm A500.000đ+B440.000đ=940.000đ, đạt ngưỡng900.000đ; C/phí bị loại. Lượng nhận chỉ B-1 giá220.000đ. Giảm trước trần110.000đ, cấp80.000đ; B-1 thực trả140.000đ, B-2 thực trả220.000đ. Tổng hàng1.240.000đ, sau giảm1.160.000đ, cộng phí30.000đ thành1.190.000đ. Khóa đồng hạng bảo đảm đảo dòng trên màn hình không đổi người hưởng.
2. Cơ sở góp mới A250.000đ+B440.000đ=690.000đ, không đạt; không còn giảm Q4. Hàng990.000đ, cộng phí thành1.020.000đ. Phải báo mất quyền lợi và tổng mới, nhận sau lựa chọn của khách; chưa thu nên không có nghĩa vụ hoàn từ chênh hai tổng.
3. B-2 có thực trả lịch sử220.000đ nên nghĩa vụ hoàn220.000đ. Sau xác nhận hoàn thành công, phần giữ970.000đ gồm A500.000đ+B-1 140.000đ+C300.000đ+phí30.000đ. `220.000+970.000=1.190.000đ`. Chia lại giảm40.000đ cho mỗi B sẽ ghi sai căn cứ đã chốt và chỉ hoàn180.000đ cho B-2. Nếu RF4 chưa rõ kết quả, quyền220.000đ đang xử lý không được dùng để tạo nghĩa vụ thứ hai.
4. Chỉ A500.000đ của S1 còn góp, nên không đạt ngưỡng. Hai B của S2 không thuộc tập nhận; cùng tên và giá không chuyển quyền tài trợ. Nếu khách chọn mua giỏ mới không Q4, tổng là1.240.000đ hàng+30.000đ phí=1.270.000đ, cần xác nhận và kiểm tra tồn của chào bán S2 trước nhận.
5. Lưu mã ý định/nội dung, phiên bản giỏ và ngữ cảnh đã xác thực, phiên bản Q4, dòng/chào bán/khóa lượng, tập góp và nhận, mức giảm/phân bổ, mã giữ hàng/suất và hạn, đơn/tham chiếu thu, mã nghĩa vụ hoàn và trạng thái/kết quả. Cùng ý định/nội dung nối kết quả cũ, khác nội dung không mượn quyền cũ; cùng nghĩa vụ/kết quả hoàn không tăng tiền hoặc lượng lần hai. Bằng chứng chỉ cần dữ liệu được phép, không lưu dư thông tin cá nhân.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một khách đủ quyền thành viên vẫn có thể không nhận được khoản giảm nào?
2. Một dòng góp ngưỡng nhưng không nhận giảm có phải là cấu hình mâu thuẫn không?
3. Vì sao trần chương trình cần được kiểm trước khi phân bổ xuống các chiếc?
4. Khi chưa xác thực được nhóm khách, tại sao không nên báo ngay “mã sai” hoặc hứa tổng có giảm?
5. Cửa sổ nhận mới đã đóng có làm mọi yêu cầu gửi lại của đơn cũ trở thành không hợp lệ không?
6. Vì sao hết thời gian ưu đãi hôm nay không đủ để quyết định tiền hoàn của một chiếc mua hôm qua?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Quyền khách chỉ là lớp tham gia. Tập góp có thể chưa đạt ngưỡng, không có hàng thuộc tập nhận, chưa giữ được suất hoặc lượng; vì vậy phải giải thích đúng lớp chưa đạt thay vì suy từ nhóm sang tiền.
2. Không. Chương trình có thể dùng A để kích hoạt giảm cho B, hoặc dùng cả A/B để xét nhưng chỉ giảm A như PM-A; đặc tả cần chỉ rõ hai vai trò và kết quả từng dòng.
3. Trần giới hạn tổng quyền lợi được cấp, còn phân bổ giải thích quyền đó nằm ở đâu. Áp trần lại trên từng chiếc có thể tăng tổng giảm vượt hợp đồng và làm sai quyền hoàn.
4. Thiếu bằng chứng là chưa xác định, không phải đã chứng minh mã không tồn tại hay khách không đạt. Nhãn phải nói phần cần xác minh; tổng thấp chưa được cam kết không thể làm căn cứ thu tiền.
5. Không. Gửi lại cùng ý định/nội dung đã tạo đơn nối tới kết quả cũ và trạng thái hiện tại, không cấp quyền mới. Đổi nội dung hoặc ý định đặt mới lại cần quyết định riêng theo điều kiện hiện hành.
6. Hoàn sau mua dựa trên dòng/lượng, phân bổ thực trả, chính sách đã chấp nhận và quyền còn được xử lý. Thời hạn mới không tự viết lại giá cũ; cũng phải trừ khoản đang chờ/đã hoàn để tránh lặp nghĩa vụ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kết quả tách được quyền tham gia, tập góp, tập nhận và phép tính quyền lợi, không chỉ có một cờ chung.
- [ ] Điều kiện nhóm/kênh/thời gian dùng nguồn có thẩm quyền; kiểm thử thiếu dữ kiện và dấu bằng đầu/cuối cửa sổ.
- [ ] Phạm vi gắn đúng biến thể, chào bán, nhà bán và phần lượng; đổi chào bán không mang quyền ngoài phạm vi sang.
- [ ] Cơ sở ngưỡng ghi rõ lớp tiền, khoản bị loại và thứ tự, có ca tổng giỏ lớn nhưng ngưỡng không đạt.
- [ ] Có ca hàng chỉ góp, hàng chỉ nhận và hàng bị loại khỏi cả hai; kết quả từng vai trò được giải thích riêng.
- [ ] Tỷ lệ/số tiền, trần và giới hạn lặp có đơn vị rõ; giảm không vượt khả năng của tập nhận và không lan sang dòng bị loại.
- [ ] Đồng hạng và phần dư dùng khóa ổn định; tổng phân bổ bằng quyền lợi đã cấp, lượng đã trả truy được căn cứ tiền.
- [ ] Xem giỏ không vô cớ chiếm lượt; điểm nhận bảo vệ đủ hàng và suất, lần thất bại không để quyền treo.
- [ ] Gửi lại cùng ý định/nội dung không thêm đơn, giữ, lượt hoặc thu; cùng mã khác nội dung bị nhận diện xung đột.
- [ ] Đổi giỏ trước nhận hiển thị tổng/phạm vi mới để xác nhận; phản hồi cũ không ghi đè lựa chọn mới.
- [ ] Hoàn từng phần bám thực trả và chính sách lịch sử; tiền đang chờ xử lý và tiền đã hoàn cùng giới hạn quyền còn lại.
- [ ] Thông báo tiền thành công có bằng chứng; đóng nhận mới, hết hạn giữ và trả hàng không tự biến thành cùng một quyết định phục hồi lượt.

## Kết luận và gói bàn giao

Một luật khuyến mãi đủ rõ không chỉ ghi ai được giảm và tỷ lệ bao nhiêu. Nó phải chỉ ra người và giao dịch được xét, hàng dùng để đạt điều kiện, hàng hoặc phí nhận quyền lợi, công thức có trần và phân bổ, điểm quyền được giữ, cùng cách bảo toàn tiền khi giao dịch thay đổi. Bảng vai trò hàng, hợp đồng ngưỡng, bảng quyết định, dữ liệu kiểm thử và căn cứ hoàn theo lượng là các phần nối liền nhau.

Khi rà một chương trình, hãy thử bỏ đúng món chỉ góp ngưỡng, đổi đúng chào bán nhận giảm, gửi lại cùng yêu cầu sau khi đợt bán kết thúc và trả một phần dòng đã được hưởng. Nếu không giải thích được tiền, hàng và suất ở các nhánh đó, một nhãn “áp dụng thành công” chưa chứng minh luật đã được đặc tả xong.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu mô hình và câu hỏi cần đặc tả, không thay thế giả định PM-A/Q1–Q4. Phạm vi ngưỡng, cách giữ suất và chính sách bảo lưu khi trả trong bài là hợp đồng mẫu, không phải mặc định của Shopify hay Stripe.

1. [Shopify Help Center — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount): Tra cứu các trường quyền khách, phạm vi hàng, ngưỡng, mức giảm và giới hạn sử dụng cần phân biệt khi cấu hình ưu đãi.
2. [Shopify Help Center — Buy X get Y discounts](https://help.shopify.com/en/manual/discounts/discount-types/buy-x-get-y): Đối chiếu vai trò hàng dùng để thỏa điều kiện và hàng nhận giảm/quà, cùng phạm vi lựa chọn lượng.
3. [Shopify Help Center — Discounts](https://help.shopify.com/en/manual/discounts): Tra cứu cách phân loại quyền lợi tiền hàng, tiền phí hoặc quà để không gộp chúng thành một phép giảm chung.
4. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tham khảo nguyên tắc nối lần thử lại của cùng yêu cầu; không suy rằng một khóa thanh toán tự bảo vệ luôn tồn hoặc suất khuyến mãi.
