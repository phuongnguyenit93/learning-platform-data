# Phân tích tồn kho giảm khiến số lượng trong giỏ không còn mua được

> **Trọng tâm bài học:** Phân tích phần lượng không còn đáp ứng được trên đúng nguồn, chuyển thành lựa chọn mới có số tiền và quyền lợi được khách xác nhận. **Nguyên tắc cốt lõi:** Giữ nguyên ý định chưa mua nhưng không hứa vượt nguồn; báo giá, chỗ giữ, đơn và các khoản thu hoặc hoàn phải được đối chiếu riêng để một yêu cầu chỉ tạo một kết quả.

## Mục tiêu học tập

- Phân biệt lượng lưu, lượng chọn, lượng đề xuất, lượng giữ và nghĩa vụ đã chấp nhận theo đúng đơn vị và phương án giao.
- Thiết kế kết quả thiếu một phần, hết lượng và chưa xác minh mà không tự sửa nhu cầu hoặc nhận thiếu ngầm.
- Tính lại tiền, ngưỡng mã, hỗ trợ giao và quà trên phần khách thực sự đồng ý mua; giải thích chênh lệch với báo giá trước.
- Lập bộ quyết định và tiêu chí Given–When–Then cho món cuối, yêu cầu gửi lại, giữ chưa rõ và thu tiền sau hết hạn.
- Đối soát phần giỏ còn lại, tiền hoàn từng đơn vị và lượng nhận trả mà không viết lại cam kết hoặc tự mua hộ khách.

## 1. Một số lượng được lưu trong giỏ không phải là một lời hứa giao hàng

Khách thêm ba bình nước và hai túi giữ nhiệt vào giỏ khi màn hình báo đủ hàng. Một lúc sau, người khác mua trước một bình và một túi. Giỏ vẫn lưu đúng ý định ban đầu, nhưng cửa hàng không còn đủ lượng để nhận toàn bộ lần mua đó. Nếu hệ thống chỉ đổi nhãn “còn hàng” thành “hết hàng”, khách không biết thiếu bao nhiêu. Nếu tự giảm số lượng rồi tiếp tục thanh toán, hệ thống lại nhận một giao dịch mà khách chưa đồng ý.

Bài toán cần phân tích là **chuyển từ ý định còn được lưu sang một phương án mua hiện có thể được chấp nhận**, đồng thời giải thích tác động đến tiền, ưu đãi, quà và phần chưa mua. Không phải mọi lần giảm tồn đều cần sửa giỏ; không phải mọi lần sửa giỏ đều tạo hoặc giải phóng một chỗ giữ.

Một yêu cầu đủ rõ phải trả lời được:

- Đang thiếu so với số khách muốn lưu, số khách chọn mua hay số đã được cửa hàng cam kết?
- Con số “có thể mua” ứng với nhà bán, cấu hình, đơn vị hàng, địa điểm phục vụ và phương án giao nào?
- Khách được chờ, giảm lượng, mua phần đủ, chọn phương án giao khác hay bỏ món? Quyết định nào cần xác nhận lại?
- Khi phần mua thay đổi, nền xét mã và số tiền của từng dòng thay đổi thế nào?
- Nếu hai khách cùng nhìn thấy đơn vị cuối, bằng chứng nào xác định ai thực sự được nhận đơn?
- Nếu đã có tiền hoặc đã có đơn, xử lý thiếu hàng thuộc về giỏ, đơn hay một nghĩa vụ hoàn riêng?

Phạm vi bài là phân tích nghiệp vụ cập nhật giỏ trong thương mại điện tử. Các ví dụ dùng chính sách giả định được nêu đầy đủ để có thể tính lại và nghiệm thu; không coi đó là chính sách bắt buộc của mọi cửa hàng.

## 2. Tách các số lượng và phạm vi trước khi so sánh “đủ” hay “thiếu”

### 2.1. Những số lượng không được dùng thay nhau

| Khái niệm | Ý nghĩa trong một dòng | Không được suy ra |
|---|---|---|
| Lượng mong muốn lưu | Số khách vẫn muốn mua, kể cả chưa mua được ở lượt này | Đã chọn thanh toán hoặc đã giữ hàng |
| Lượng chọn cho lượt mua | Số được đưa vào phương án tính tiền hiện tại | Đã có đơn hoặc chắc chắn nhận được hàng |
| Lượng có thể đề xuất mua | Kết quả đánh giá tại một mốc, với phạm vi nguồn và điều kiện cụ thể | Cam kết giữ tồn đến lúc khách bấm đặt |
| Lượng đã giữ cho ý định này | Chỗ giữ còn hiệu lực và gắn đúng chủ thể, mục đích, nguồn | Một lượng khả dụng mới để cộng thêm lần nữa |
| Lượng đã cam kết theo đơn | Nghĩa vụ cửa hàng đã chấp nhận cho từng dòng | Đã xuất kho hoặc đã giao |
| Lượng đã xuất, giao, hủy, nhận trả | Các diễn biến thực hiện sau cam kết | Một nhãn trạng thái duy nhất của toàn đơn |

Ví dụ, dòng A đang lưu 3 chiếc, chọn mua 2, được đề xuất đủ 2 và chưa có giữ. Cách đọc đúng là “khách muốn lưu 3, đang xin mua 2”. Không được hiển thị “đã giữ 2”. Sau khi chấp nhận mua 2, phần còn lại 1 có thể tiếp tục nằm trong giỏ theo lựa chọn của khách; không biến thành một đơn đặt trước.

### 2.2. Một cách tính khả dụng có điều kiện

Trong ví dụ đơn giản của bài, ý định hiện tại chưa có chỗ giữ. Một nguồn có số lượng vật lý đã đối soát là `P`, phần không được bán là `U`, lượng đã giữ hợp lệ cho giao dịch khác là `H_khac`. Lượng mới có thể xem xét cấp là:

```text
K_moi = max(0, P - U - H_khac)
```

Công thức này chỉ áp dụng khi các số cùng đơn vị và các nhóm trừ không bị đếm trùng. Nếu `P` đã là số sau khi loại `U`, không được trừ `U` lần nữa. Nếu nguồn trả về “khả dụng” đã trừ mọi giữ, không tiếp tục coi nó là tồn vật lý để trừ thêm.

Nếu ý định hiện tại có chỗ giữ riêng còn hợp lệ, lượng có thể bảo đảm cho ý định ấy phải được xác định từ **chỗ giữ riêng cộng với phần có thể xin thêm**, theo cùng phạm vi nguồn. Không cộng lại giữ riêng nếu con số nguồn đã bao gồm nó. Chỗ giữ 2 còn hiệu lực giúp bảo toàn 2, không mặc nhiên giúp tăng thành 3.

Đầu ra còn chịu ràng buộc khác ngoài tồn: bước lượng, bán theo hộp, giới hạn khách, giới hạn chương trình và khả năng giao. Một nguồn còn 5 chiếc nhưng chỉ bán hộp 2 chiếc không có nghĩa được chọn mua 5. Trong chính sách chỉ nhận số hộp nguyên, giới hạn đề xuất theo chiếc là 4; vẫn phải diễn đạt cho khách bằng đơn vị họ thực sự mua.

### 2.3. Khả dụng phải có tọa độ nghiệp vụ

Ít nhất cần xác định đúng biến thể hoặc cấu hình hàng, nhà bán chịu trách nhiệm, đơn vị mua, nguồn đáp ứng được phép và thời điểm đánh giá. Với một phương án giao đã chọn, cần biết các nguồn nào có thể phối hợp thực hiện phương án đó.

- Kho Bắc còn 2 chiếc không bù được kho Nam thiếu 1 chiếc nếu đơn chỉ được giao từ kho Nam và không cho đổi nguồn.
- Hai nhà bán cùng có sản phẩm nhìn giống nhau không có nghĩa được tự lấy hàng của bên còn lại.
- Hai biến thể đỏ và đen không tạo thành tồn chung cho một dòng đã chọn màu đen, trừ khi khách chủ động đổi cấu hình và đồng ý phương án mới.
- Tồn quà hoặc thành phần của bộ có thể là ràng buộc thật sự dù dòng hàng mua còn đủ.
- Hàng nhận trả đang chờ kiểm tra không tự trở thành lượng có thể hứa bán.

Vì vậy, yêu cầu “so sánh số lượng trong giỏ với tồn kho” phải được thay bằng “đánh giá lượng được chọn trên nguồn và điều kiện phục vụ hợp lệ”.

## 3. Vì sao lượng có thể mua giảm mà ý định trong giỏ vẫn đúng?

Không nên mặc định khách đã thao tác sai hoặc phải nhập lại mọi lựa chọn. Ý định mua và dữ liệu đáp ứng có vòng đời khác nhau.

| Nguyên nhân | Điều cần phân biệt | Hướng tác động lên giỏ |
|---|---|---|
| Giao dịch khác vừa được giữ hoặc nhận đơn | Giảm khả dụng mới, chưa chắc giảm tồn vật lý | Báo thiếu theo lượng hiện tại; không giành lại cam kết của giao dịch kia |
| Kiểm kê hoặc hàng hỏng làm giảm nguồn bán | Số vật lý và số được bán có thể khác | Tính lại khả năng đáp ứng; nếu ảnh hưởng đơn đã nhận thì chuyển xử lý ở đơn |
| Chỗ giữ của giỏ hết hạn | Giỏ còn lưu nhưng bảo đảm trước đó đã kết thúc | Bỏ diễn đạt “đã giữ”; đánh giá lại trước khi nhận một lần mua mới |
| Khách đổi địa chỉ hoặc phương án giao | Phạm vi nguồn hợp lệ thay đổi | Tính lại cả lượng và phí, không kết luận toàn hệ thống hết hàng |
| Một phần hàng bị khóa cho mục đích khác | Chưa chắc là đã bán | Chỉ dùng phần được phép bán; không cộng hàng khóa vào đề xuất |
| Dữ liệu trên màn hình cũ | Thông tin cũ không phải bằng chứng cam kết | Nêu mốc mới, giữ lựa chọn để khách sửa mà không tự nhận đơn |
| Cùng nguồn phục vụ nhiều dòng | Mỗi dòng nhìn riêng có vẻ đủ | Đánh giá nhu cầu cộng gộp, tránh một đơn vị được hứa ở hai vai trò |

Cần phân loại cả mức thiếu:

1. **Giảm nhưng vẫn đủ:** khách chọn 2, lượng đề xuất từ 10 xuống 4; không cần giảm phần chọn, nhưng việc chấp nhận vẫn cần đánh giá hợp lệ.
2. **Thiếu một phần:** khách chọn 3, chỉ có thể đề xuất 2; cần quyết định về 1 đơn vị còn lại và tính lại phương án nếu khách chọn mua 2.
3. **Không có lượng hợp lệ nào:** lượng đề xuất bằng 0 hoặc nhỏ hơn mức bán tối thiểu; giữ nội dung để giải thích, nhưng chặn phần mua đó.
4. **Chưa biết kết quả đánh giá:** nguồn chưa phản hồi hoặc có giao dịch đang phân xử; không hiển thị “0” như một sự thật đã xác nhận.
5. **Thiếu sau cam kết:** đã có đơn hoặc chỗ giữ hợp lệ bị ảnh hưởng; không được hạ xuống một thông báo sửa giỏ thông thường.

Mỗi loại cần thông báo và hành động khác nhau. “Tạm thời chưa kiểm tra được” không phải “hết hàng”, và “chỉ nhận được 2” không phải “đã tự sửa còn 2”.

## 4. Chọn chính sách thiếu hàng và giữ các điều kiện bất biến

### 4.1. Không để giao diện tự quyết định chính sách

| Phương án nghiệp vụ | Cần khách quyết định điều gì? | Kết quả phải rõ |
|---|---|---|
| Mua toàn bộ hoặc không nhận lượt này | Có tiếp tục chờ hay đổi lựa chọn không? | Không tạo đơn thiếu và không giữ dở một phần ngoài chính sách |
| Giảm lượng mong muốn | Khách có thực sự bỏ bớt nhu cầu không? | Lượng lưu được sửa; báo giá và quyền được tính lại |
| Mua phần đủ, để phần thiếu trong giỏ | Mua bao nhiêu ở lượt này, phần nào để lại? | Chỉ phần được chọn chuyển sang đơn; phần còn lại chưa có cam kết |
| Bỏ chọn cả dòng thiếu | Có đặt những dòng khác không? | Dòng vẫn lưu, nhưng không tham gia nền tiền hay quyền của lượt mua |
| Đổi phương án nguồn hoặc giao | Có chấp nhận thay phí, thời gian, số kiện không? | Một bản phương án mới được xác nhận; không cộng đồng thời hai phương án |
| Chờ hàng hoặc đặt trước | Có một dịch vụ chờ được cửa hàng cung cấp hay không? | Chỉ có đơn chờ nếu chính sách cho phép; không suy từ một giỏ còn lưu |
| Đổi sản phẩm hoặc nhà bán | Khách có chấp thuận một chào bán khác không? | Một lựa chọn và cam kết mới, không “sửa tồn” của dòng cũ |

Không được biến phương án dự phòng thành mặc định ngầm. Nếu cửa hàng cho phép nhận thiếu từ trước, bản chấp thuận vẫn phải nêu phạm vi, cách tính lại tiền và cách xử lý phần chưa đáp ứng. Một ô đồng ý mơ hồ không giải quyết được việc mất mã hay thay điều kiện giao.

### 4.2. Các điều kiện phải giữ trong mọi phương án

- Một đơn vị nguồn chỉ được cam kết một lần trong cùng phạm vi đáp ứng.
- Lượng đã được chấp nhận không lớn hơn lượng đủ điều kiện tại quyết định nhận cam kết; kiểm tra trước đó chỉ là dữ kiện đầu vào.
- Một ý định đặt được gửi lại không tạo thêm đơn, thêm giữ, thêm lượt mã hoặc thêm nghĩa vụ thu.
- Phần thiếu không được tự chuyển sang nhà bán, màu, cấu hình hay ngày giao khác.
- Nền xét mã, ngưỡng quà và phí chỉ dựa trên tập được mua của bản phương án đang xác nhận.
- Mọi lớp phân bổ phải cộng đúng về tổng; giá trị một đơn vị được lưu đủ để hủy hoặc hoàn sau này.
- Giỏ vẫn chứa hàng không được chọn không có nghĩa hàng ấy tham gia điều kiện ưu đãi của đơn mới.
- Khi chưa rõ kết quả nhận đơn, tra cứu cùng ý định trước khi xin giữ hoặc tạo đơn khác.
- Tiền đã thu là một sự thật riêng; không bỏ qua chỉ vì lượt mua không được thực hiện.
- Đơn đã chấp nhận phải được xử lý bằng nghĩa vụ của đơn, không tự viết lại theo tồn hiện tại của giỏ.

## 5. Bộ dữ kiện: giỏ G-72 bị thiếu một bình và một túi

Các ca tiếp theo dùng dữ kiện cố định dưới đây. Những nhánh được ghi là độc lập không cộng tiếp vào lịch sử ca chính.

### 5.1. Dòng hàng và phương án giao ban đầu

| Dòng | Hàng của nhà bán An | Lượng mong muốn và được chọn lúc đầu | Đơn giá hàng | Thành tiền trước giảm |
|---|---|---:|---:|---:|
| L-A | Bình A màu đen, bán từng chiếc | 3 | 300.000đ | 900.000đ |
| L-B | Túi B tiêu chuẩn, bán từng chiếc | 2 | 400.000đ | 800.000đ |
| L-C | Hộp C, bán từng hộp | 1 | 200.000đ | 200.000đ |
| Tổng | | 6 đơn vị mua | | 1.900.000đ |

Phương án P1 giao từ nguồn W1, phí chuẩn 30.000đ. Chưa có chỗ giữ cho G-72. Thời điểm xem giỏ đầu tiên, W1 có thể đề xuất A:3, B:2 và C:4 theo các ràng buộc của phương án.

Chính sách giả định:

1. Mã GIO10 giảm 10% tiền hàng được chọn, tối đa 200.000đ, khi tiền hàng trước mã từ 1.500.000đ trở lên. Tất cả A, B, C được nhận giảm; quà không được tính vào nền.
2. Hỗ trợ phí giao tối đa 30.000đ cho một lượt mua khi tiền hàng sau mã từ 1.500.000đ trở lên. Không nhân trần theo số kiện. Phần phí vượt trần do khách trả.
3. Một quà G giá 0đ được đề xuất khi tiền hàng trước mã từ 1.600.000đ trở lên. Ca chính có đủ G ở mốc xem đầu, nhưng chưa giữ G.
4. Chỉ nhận đơn khi giữ đủ tất cả hàng thuộc phần khách đã xác nhận và đủ quyền hữu hạn liên quan. Không cho phép tự nhận thiếu hoặc tự tạo đơn chờ.
5. Có lựa chọn “mua phần đủ và để lại phần thiếu”. Phần để lại không tính vào tiền, ngưỡng hoặc số quà của lượt mua hiện tại.
6. Bản tiền cần được xác nhận lại khi lượng mua, phạm vi hàng, phí hay quyền làm thay đổi cam kết. Báo giá chưa phải giữ hàng.
7. Nếu đã thu/giao và sau đó trả một phần hợp lệ, ca chính bảo lưu tiền ròng các món giữ, không xét lại quyền từ dữ liệu chương trình hiện tại. Phí giao 30.000đ đã thực hiện không hoàn trong ca trả B. Đây là giả định riêng của ví dụ hoàn, không phải mặc định cho mọi nguyên nhân trả.

### 5.2. Báo giá Q1 trước khi giảm khả dụng

```text
Tiền hàng trước mã                         1.900.000đ
Giảm GIO10 10%                              190.000đ
Tiền hàng sau mã                          1.710.000đ
Phí giao chuẩn                               30.000đ
Hỗ trợ giao                                  30.000đ
Phí khách trả                                     0đ
Quà G                                             0đ
Tổng khách phải trả                       1.710.000đ
```

Phân bổ mã của Q1 rất rõ: mỗi A giảm 30.000đ, mỗi B giảm 40.000đ, C giảm 20.000đ; tổng 90.000 + 80.000 + 20.000 = 190.000đ. Đó là phân bổ **dự kiến của Q1**, không phải lịch sử tiền của một đơn đã được tạo.

### 5.3. Biến động sau khi khách xem

Giao dịch khác được chấp nhận, sử dụng một A và một B trong phạm vi nguồn W1. Kết quả mới cho G-72 là A:2, B:1, C:4. Không có quyền lấy lại các đơn vị đã cam kết cho giao dịch kia.

So với phần chọn cũ, L-A thiếu 1, L-B thiếu 1, L-C vẫn đủ. Khách cần thấy cả ba thông tin: lượng đã chọn, lượng hiện có thể đề xuất và phần chênh. Không đổi âm thầm L-A từ 3 xuống 2 hoặc xóa L-B khỏi giỏ.

## 6. Ví dụ hoàn chỉnh: từ thiếu lượng đến phương án được chấp nhận

### 6.1. Lần phát hiện không tự tạo đơn và không tự sửa nhu cầu

Khi mở lại giỏ hoặc bắt đầu kiểm tra trước đặt, hệ thống gắn kết quả mới với G-72 và phiên bản lựa chọn. Mẫu thông tin nghiệp vụ có thể là:

| Dòng | Khách muốn mua theo bản cũ | Hiện đề xuất tối đa trong P1 | Cần khách quyết định |
|---|---:|---:|---|
| L-A | 3 | 2 | Mua 2 và để lại 1, giảm nhu cầu xuống 2, hoặc chờ |
| L-B | 2 | 1 | Mua 1 và để lại 1, bỏ chọn, hoặc chọn phương án khác |
| L-C | 1 | 4 | Vẫn đáp ứng 1; không tự tăng lên 4 |

Thông báo nên nói: “Phương án giao hiện tại chỉ còn có thể đề xuất 2 bình A và 1 túi B. Phần chọn cũ chưa thể đặt đủ. Bạn có thể chọn lại số lượng; tiền và quyền lợi sẽ được tính lại trước khi xác nhận.” Nếu không có giữ thì không thêm câu “chúng tôi giữ số này cho bạn”.

### 6.2. Ca chính: khách mua phần đủ, để lại phần thiếu

Khách chọn mua 2 A, 1 B, 1 C; giữ nhu cầu còn lại 1 A và 1 B trong giỏ. Tập mua của Q2 có tiền hàng 600.000 + 400.000 + 200.000 = 1.200.000đ.

| Thành phần | Q1 cũ | Q2 mới | Giải thích |
|---|---:|---:|---|
| Tiền hàng trước mã | 1.900.000đ | 1.200.000đ | Không tính 1 A và 1 B để lại |
| Giảm GIO10 | 190.000đ | 0đ | Q2 không đạt ngưỡng 1.500.000đ |
| Tiền hàng sau mã | 1.710.000đ | 1.200.000đ | Không giữ tỷ lệ giảm của Q1 |
| Phí chuẩn | 30.000đ | 30.000đ | Cùng phương án P1 |
| Hỗ trợ giao | 30.000đ | 0đ | Q2 không đạt nền sau mã |
| Quà G | 1 quà dự kiến | Không còn quyền dự kiến | Q2 dưới ngưỡng 1.600.000đ |
| Tổng phải trả | 1.710.000đ | 1.230.000đ | Khách cần đồng ý bản Q2 |

Số tiền giảm giữa hai báo giá là 480.000đ, không phải 700.000đ tiền hàng bị bỏ khỏi lượt mua. Chênh lệch được giải thích:

```text
Bớt tiền hàng                   -700.000đ
Mất khoản mã cũ                  +190.000đ
Phí giao khách phải trả thêm      +30.000đ
Chênh tổng                       -480.000đ
```

Đây là **chênh báo giá**, chưa phải số tiền phải hoàn vì ca này chưa thu tiền. Quà G không có một khoản tiền khách đã trả để hoàn hoặc trừ thêm. Lượt dùng mã không bị tiêu chỉ vì khách từng nhìn thấy Q1 có mã.

Phân bổ Q2 theo hàng mua là A-U1:300.000đ, A-U2:300.000đ, B-U1:400.000đ, C-U1:200.000đ. Không sao chép các số 270.000/360.000/180.000đ của Q1 vào đơn Q2.

### 6.3. Chấp nhận đúng một lần và xử lý phần giỏ còn lại

Sau khi khách đồng ý Q2, ý định I-72 xin đặt đúng phần trên. Nếu tại quyết định chấp nhận vẫn đủ lượng và điều kiện, cửa hàng nhận O-72, giữ A:2/B:1/C:1 theo P1 và ghi tổng 1.230.000đ. Cùng I-72 gửi lại phải dẫn về O-72 hoặc kết quả đang xử lý của chính nó.

Phần chưa mua là A:1/B:1 tiếp tục được lưu trong giỏ, chưa có chỗ giữ và chưa có đơn. Chỉ trừ khỏi nhu cầu giỏ phần đã chuyển thành công sang O-72; không xóa cả dòng A vì đã mua hai chiếc. Nếu cửa hàng chọn cấu trúc dòng khác, đầu ra vẫn phải chứng minh không mất một A và một B còn lại.

Nếu phản hồi chấp nhận bị mất, giao diện không được khẳng định toàn bộ phần chọn vẫn chưa mua rồi gửi một I mới. Tra cứu I-72 trước; một giỏ đã đổi phiên bản vì đơn được nhận cũng không là lý do phủ nhận kết quả cũ của I-72.

### 6.4. Nhánh độc lập: B cuối cùng thuộc giao dịch khác trước chấp nhận

Nhánh này thay thế phần chấp nhận thành công ở mục 6.3. Khách đã nhìn Q2 hợp lệ và đồng ý, nhưng trước quyết định nhận O-72, một giao dịch khác giữ B cuối.

Chính sách của ca là đủ toàn phần hoặc không nhận. Vì vậy:

- Không nhận một O-72 thiếu B rồi báo “đã đặt thành công” 1.230.000đ.
- Không thu tiền trên giả định đã bảo đảm B; nếu có khoản thực thu ngoài dự kiến, chuyển xử lý nghĩa vụ tiền rõ ràng như mục 10.
- Không để giữ dở A:2/C:1 làm kẹt nguồn sau khi ý định bị từ chối cuối cùng. Một trạng thái đang phân xử có thể có giữ tạm theo chính sách, nhưng phải có kết thúc và đối soát; không gọi nó là thất bại đã kết thúc khi giữ vẫn mồ côi.
- Trả kết quả thiếu B theo phạm vi P1 và phiên bản mới. Khách có thể bỏ B, chọn phương án khác hoặc chờ; mỗi phương án cần báo giá tương ứng.
- Không tự nhận lại cùng yêu cầu thất bại như một giao dịch mới khi B có hàng trở lại. Muốn thử lại sau sửa lựa chọn, dùng ý định mới liên kết với lần cũ; lần cũ vẫn có kết quả ổn định.

### 6.5. Nhánh độc lập: đổi nguồn để mua đủ lượng ban đầu

Giả sử một phương án P2 được phép lấy A:1/B:1 từ W2, phần còn lại từ W1; các nguồn tương thích, có đủ hàng và quà G. P2 đề xuất đủ phần chọn A:3/B:2/C:1, nhưng phí chuẩn là 80.000đ và giao hai đợt. Ngưỡng mã và quà vẫn xét **một lượt mua**, không cấp lại mỗi kiện.

```text
Hàng 1.900.000 - mã 190.000                 1.710.000đ
Phí chuẩn P2 80.000 - hỗ trợ tối đa 30.000      50.000đ
Tổng P2                                   1.760.000đ
```

P2 không phải Q2 cộng thêm hai món. Nó là một phương án thay thế cho toàn tập lượng đang xét. Khách phải thấy phí tăng, lịch giao khác và đủ danh tính hàng trước khi đồng ý. Không vừa giữ toàn bộ P1 vừa giữ toàn bộ P2 cho cùng một cam kết; nếu có giữ tạm phục vụ chuyển phương án, điều kiện chuyển và giải phóng phải ngăn nhân đôi lượng cam kết.

### 6.6. Sản phẩm bàn giao TH-G72 và sổ đầu-cuối của ca chính

Bộ dữ kiện mục 5 và các lựa chọn mục 6.1–6.3 đủ để chuyển thành một **hợp đồng thiếu hàng TH-G72**, thay vì chỉ bàn giao câu cảnh báo. Trong ca chính, chọn các mốc minh họa: 10:00 ghi nhận thiếu; 10:01 khách đồng ý Q2; 10:02 chấp nhận I-72 thành O-72; hạn chờ thu là 10:17. Các giờ cùng ngày, cùng múi giờ của cửa hàng. Không bổ sung một thời hạn bảo lưu giá vào Q2 chỉ vì đơn có hạn giữ.

| Thành phần quyết định | Giá trị phải có trong sản phẩm bàn giao |
|---|---|
| Phạm vi và căn cứ | G-72, chủ thể đã xác minh, nhà bán An, phương án P1/W1, phiên bản lựa chọn và kết quả nguồn được dùng tại lúc nhận |
| Chênh lượng | Mong muốn A:3/B:2/C:1; đề xuất mới A:2/B:1/C:4; thiếu so phần chọn A:1/B:1, C không thiếu |
| Lựa chọn được đồng ý | Q2 mua A:2/B:1/C:1; giữ A:1/B:1 trong giỏ chưa mua; không đổi nhà bán hoặc tự nhận chờ |
| Bản tiền và quyền | Nền 1.200.000đ; GIO10 không đạt, giảm 0đ; hỗ trợ giao 0đ; không còn quà theo ngưỡng; phí 30.000đ; thu 1.230.000đ |
| Phân bổ cố định của O-72 | A-U1/A-U2 mỗi đơn vị 300.000đ, B-U1 400.000đ, C-U1 200.000đ; phí độc lập 30.000đ |
| Điều kiện nhận và định danh | Chỉ nhận toàn bộ Q2 sau đối chiếu đồng ý còn hợp lệ và cấp đủ nguồn; I-72 gắn một nội dung, một O-72 và kết quả nhận có thể tra cứu |
| Hạn và chuyển tiếp | Chờ thu đến 10:17; thu đủ hợp lệ trước hạn thì chuyển giữ sang phục vụ đơn, không trừ thêm một lần; quá hạn chưa thu phải phân xử trước khi giải phóng |
| Đầu ra phần giỏ | Chỉ loại lượng đã chuyển thành công khỏi tập chưa mua; còn A:1/B:1 chưa có giữ, không còn C thuộc lượt này trong phần giỏ chưa mua |
| Hủy/trả và tiền muộn | Dùng chính sách cùng phân bổ lịch sử; R-B72 chỉ hoàn B-U1 một lần; khoản thực nhận khi nhánh không tiếp tục phải có nghĩa vụ hoàn riêng |

Sổ dưới đây theo **một lịch sử thành công duy nhất**. Gọi T là thực thu lũy kế, H là hoàn thành công lũy kế, P là tiền hoàn đang xử lý. T − H là tiền ròng đã thực hiện; P chưa phải khoản hoàn thành công nhưng phải chiếm phần hạn mức tương ứng.

| Mốc | Kết quả lượng và quyền | T / H / P và đối chiếu |
|---|---|---|
| CS00 — 10:00 phát hiện thiếu | Giỏ vẫn muốn A:3/B:2/C:1; W1 mới đề xuất A:2/B:1/C:4; chưa giữ | T=0đ, H=0đ, P=0đ; Q1 1.710.000đ chưa phải tiền đã thu |
| CS01 — 10:01 đồng ý Q2 | Khách chọn A:2/B:1/C:1; sẽ để A:1/B:1; mất mã, hỗ trợ giao và ngưỡng quà được giải thích | Nghĩa vụ dự kiến 1.230.000đ; chưa thu, chưa khẳng định giữ |
| CS02 — 10:02 nhận I-72 | Một O-72 giữ A:2/B:1/C:1; không giữ G; phần giỏ còn A:1/B:1 chưa giữ; W1 còn mới tự do A:0/B:0/C:3 nếu không có biến động khác | Nghĩa vụ O-72 1.230.000đ, T=0đ; các đơn vị A/B không bị giữ thêm cho phần giỏ còn lại |
| CS03 — 10:03 gửi lại I-72 | Trả O-72 hoặc trạng thái của chính nó; không chuyển lượng giỏ lần thứ hai | Không thêm đơn, giữ, nghĩa vụ thu hoặc lượt mã; T/H/P vẫn 0đ |
| CS04 — 10:05 thu đủ, sau đó tác vụ 10:17 chạy | Giữ được chuyển tiếp phục vụ O-72, không hết chỉ vì đồng hồ chờ thu cũ tới; chưa coi thu tiền là đã giao | T=1.230.000đ, H=P=0đ; nghĩa vụ đã được thu đủ |
| CS05 — 11:00 xuất/giao đủ | Xuất đúng A:2/B:1/C:1, giảm nghĩa vụ chưa thực hiện tương ứng; không đếm một lần xuất thành giữ mới; phần giỏ A:1/B:1 vẫn chưa mua | T−H=1.230.000đ; khớp hàng 1.200.000đ + giao 30.000đ |
| CS06 — nhận trả B-U1, duyệt R-B72 | B về khu kiểm tra; chưa tăng B bán được, không tự đặt lại B cho giỏ; giữ giá A/C và phí theo chính sách | T=1.230.000đ, H=0đ, P=400.000đ; hạn mức B đã được dùng cho đúng hồ sơ này |
| CS07 — RF-B72 thành công, xác nhận đến lại | Chỉ một lần nhận trả và một nghĩa vụ tiền; phần giỏ không bị xóa hoặc khôi phục tự động | T=1.230.000đ, H=400.000đ, P=0đ; ròng 830.000đ = A:2 600.000đ + C 200.000đ + giao 30.000đ |

Việc C còn tự do 3 ở CS02 là kết quả riêng từ nguồn C:4 đã nêu; không có nghĩa mọi cửa hàng phải hiển thị số đó hoặc mọi kho đều có thể giao. CS05 chỉ nói xuất/giao đúng lượng của O-72, không suy toàn hệ thống hết A hoặc B. Phần nguồn của giao dịch đã thắng trước G-72 luôn nằm ngoài quyền sử dụng của O-72.

**Bốn lý do chọn thiết kế này:**

1. **Giữ hai lượng mong muốn và mua riêng:** thao tác mua phần đủ không phải từ bỏ vĩnh viễn phần thiếu; nếu chỉ lưu lượng sau cắt, không thể chứng minh còn một A và một B cho lần sau.
2. **Gắn Q2 với quyết định đồng ý và phân bổ theo đơn vị:** mất mã, phí và quà là thay đổi cam kết, không chỉ giảm số lượng. Bản O-72 phải giữ 400.000đ của B, nếu không bước hoàn dễ lấy nhầm 360.000đ từ Q1.
3. **Cấp đủ nguồn và nhận diện I-72 trước khi tạo hiệu ứng mới:** lần đọc “còn 1” không phân xử được hai khách; cùng ý định sau khi giỏ đã đổi bản vẫn phải dẫn về kết quả cũ, không chạy lại như đơn mới.
4. **Tách sổ giữ, thực hiện hàng và thu/hoàn:** thu trước hạn chuyển mức nghĩa vụ nhưng không tạo thêm tồn; hoàn đang chờ vẫn chiếm hạn mức, còn hàng nhận kiểm tra không mặc nhiên là hàng bán được.

### 6.7. Bộ Given–When–Then cho hợp đồng TH-G72

Các dòng G1–G6 kiểm chứng chuỗi chính. G7 và G8 là các nhánh độc lập thay cho bước thành công tương ứng, không cộng tiền hoặc lượng của chúng vào CS00–CS07.

| Mã | Given — dữ kiện đã có | When — sự kiện cần phân xử | Then — đầu ra phải quan sát được |
|---|---|---|---|
| G1 | CS00, phần chọn cũ A:3/B:2/C:1 và W1 mới A:2/B:1/C:4 | Khách mở lại giỏ | Nêu thiếu A:1/B:1; giữ nguyên nhu cầu, chưa giữ hàng hoặc nhận thiếu ngầm |
| G2 | Khách chọn mua A:2/B:1/C:1, để A:1/B:1 | Lập Q2 để xác nhận | Nền 1.200.000đ, giảm/hỗ trợ/quà theo ngưỡng đều 0; phí 30.000đ, tổng 1.230.000đ; không ghi hoàn 480.000đ |
| G3 | Đã đồng ý Q2, đủ nguồn và quyền khi nhận | I-72 được nhận rồi gửi lại đúng nội dung | Một O-72, giữ A:2/B:1/C:1 một lần; còn giỏ A:1/B:1 chưa giữ; không tiêu lượt GIO10 không đủ điều kiện |
| G4 | O-72 thu đủ 10:05 trước hạn 10:17 | Tác vụ hết chờ thu cũ chạy và khách xem phần giỏ còn lại | Không giải phóng nghĩa vụ đang phục vụ O-72, không giữ thêm phần còn lại và không coi giỏ còn lại là đơn chờ |
| G5 | CS05, B-U1 chưa bị nhận trả; R-B72 hợp lệ | Duyệt hoàn rồi gửi lại khi RF-B72 chưa có kết quả | Một quyền 400.000đ, P=400.000đ; hồ sơ khác cùng B bị đối soát, không cấp thêm 400.000đ |
| G6 | RF-B72 đang chờ 400.000đ | Cùng xác nhận hoàn thành công tới hai lần | H=400.000đ, P=0đ; ròng 830.000đ; không tăng B bán được chỉ vì tiền đã hoàn |
| G7 | Nhánh độc lập trước CS02, B cuối đã thuộc khách khác | Nhận yêu cầu toàn Q2 | Không nhận thiếu hoặc đổi B; sau từ chối cuối không giữ mồ côi A/C; đề xuất mới cần đồng ý và ý định mới |
| G8 | Nhánh độc lập: O-72 chưa thu, đã hết giữ/giải phóng, B thuộc đơn khác, không tiếp tục | Thực nhận muộn 1.230.000đ và thông báo thu bị lặp | Ghi T=1.230.000đ một lần, P=1.230.000đ cho nghĩa vụ hoàn toàn bộ; khi hoàn thành H=1.230.000đ/P=0đ/ròng 0; không lấy lại B |

Ở G8, nếu đang phân xử kết quả giữ hoặc tiền chưa được xác nhận thì chưa có đủ căn cứ để kết luận đã giải phóng hay đã thu. Bảng chỉ bắt đầu khi các tiền đề của nhánh đã được xác minh. Không dùng “gửi lại” để cho phép một tác động tài chính thứ hai trong bất kỳ bước nào.

## 7. Thiết kế điểm phát hiện và trải nghiệm cập nhật có thể giải thích

### 7.1. Kiểm tra ở nhiều mốc nhưng không nhầm mức bảo đảm

| Mốc | Mục đích | Kết quả được phép nói |
|---|---|---|
| Thêm hàng | Phát hiện sớm lượng vượt khả năng hiện biết | “Đã thêm vào giỏ” hoặc “chỉ có thể chọn tối đa…”, tùy chính sách |
| Mở giỏ, đổi địa chỉ, đổi lượng | Cập nhật điều kiện của đúng phần mua | Đủ/thiếu/chưa kiểm tra được theo phương án, có mốc và phạm vi |
| Khách chọn mua phần đủ | Tính lại tiền và các phụ thuộc | Báo giá mới cần xác nhận, không giả là đã giữ |
| Trước chấp nhận | Xác minh đúng bản khách đồng ý và quyết định cấp nguồn | Chấp nhận đủ, từ chối có lý do hoặc đang phân xử |
| Sau chấp nhận | Theo dõi cam kết và chỗ giữ của chính đơn | Trạng thái đơn, không chỉ “tồn hiện tại trong giỏ” |

Không cần hứa cập nhật mọi mili giây mới giải quyết được nghiệp vụ. Cần chỉ rõ mốc thông tin cuối và mốc nào quyết định cam kết, rồi nghiệm thu ở các khoảng giữa hai mốc.

### 7.2. Thông tin tối thiểu của một kết quả thiếu

Một dòng thiếu cần có danh tính hàng, lượng khách đã chọn, lượng có thể đề xuất hợp lệ, phần thiếu và hành động có thể làm. Nếu số tối đa phụ thuộc phương án giao, nêu rõ phương án. Nếu có chỗ giữ, nói đúng lượng và hiệu lực của chỗ giữ, không gắn nhãn giữ lên toàn bộ dòng.

Với G-72, có thể hiển thị “đã chọn 3, hiện có thể đề xuất 2, thiếu 1”. Khách phải chủ động chọn “mua 2, để lại 1”. Sau tính lại, hiển thị mất mã 190.000đ, mất hỗ trợ giao 30.000đ và không còn quà G; không chỉ hiện tổng mới 1.230.000đ mà che các quyền đã thay đổi.

Nếu khách không sửa dòng thiếu, chặn việc chấp nhận phần không hợp lệ; vẫn cho xem hoặc sửa các dòng khác. Nếu chính sách cho mua phần hợp lệ, phải có tập chọn cụ thể, không suy rằng “dòng không báo lỗi đều được đặt” khi khách chỉ chọn một số dòng.

### 7.3. Trường hợp nguồn chưa có kết quả

Chưa nhận được kết quả đánh giá không có nghĩa lượng bằng 0. Có thể giữ thông tin lần trước để tham khảo nhưng phải đánh dấu chưa được xác minh, tránh khiến khách hiểu vẫn được cam kết. Nếu không có căn cứ để nhận đơn, không nhận theo số cũ.

Nếu yêu cầu tạo giữ/nhận đơn đã đi nhưng kết quả chưa rõ, đó là trạng thái khác với chỉ đọc tồn không thành công. Không gửi một lần xin giữ mới và không giải phóng theo suy đoán trước khi đối soát cùng ý định. Cần một kết quả cuối đủ để khách biết tiếp tục chờ, sửa phương án hay đã có đơn.

## 8. Đồng thời, gửi lại và hết hạn: kiểm thử vào nơi cam kết được quyết định

### 8.1. Hai khách nhìn thấy cùng một đơn vị cuối

Hai giỏ cùng đọc B có thể mua 1. Không có mâu thuẫn ở việc cả hai màn hình tạm hiển thị 1; mâu thuẫn xuất hiện nếu cả hai đều được chấp nhận cam kết vượt nguồn.

Tiêu chí phải chỉ ra kết quả quan sát được: tối đa một giao dịch nhận được B, giao dịch còn lại biết không đủ hoặc chọn lại; không có hai giữ hợp lệ cho cùng một đơn vị. Không chỉ kiểm tra một nhãn “hết hàng” ở màn hình thua cuộc rồi bỏ qua đơn và giữ đã tạo phía sau.

### 8.2. Yêu cầu lặp khác với lựa chọn mới

| Tình huống | Cách hiểu nghiệp vụ | Kết quả cần có |
|---|---|---|
| Gửi lại I-72 cùng tập A:2/B:1/C:1 | Cùng ý định, có thể mất phản hồi | Một kết quả và tối đa một cam kết |
| Cùng mã I-72 nhưng đổi B từ 1 thành 0 | Nội dung không còn là ý định ban đầu | Báo xung đột; không áp một phần thay đổi ngầm |
| Khách đã nhận kết quả thiếu và chọn bỏ B | Một phương án mua mới | Tính tiền mới và nhận một ý định mới có liên kết lịch sử |
| Hai tab sửa cùng phiên bản | Hai thay đổi cạnh tranh | Có thứ tự hoặc xung đột rõ; không trộn hai bản lượng/tiền |
| Phản hồi cũ về sau phản hồi mới | Thứ tự mạng khác thứ tự nghiệp vụ | Không quay màn hình về khả dụng hay tổng cũ |

Việc nhận diện cùng ý định cần được đánh giá ngay cả khi giỏ hiện tại đã chốt hoặc đã hết hiệu lực. Nếu O-72 đã nhận, gửi lại I-72 không bị biến thành “giỏ hết hạn nên chưa từng đặt”.

### 8.3. Giảm lượng đang giữ và tăng thêm lượng có quy tắc khác

Một ý định đang giữ A:2, khách muốn tăng lên A:3. Giữ cũ bảo đảm 2 nhưng chưa bảo đảm thêm 1. Nếu xin thêm thất bại, chính sách phải chọn giữ nguyên phương án cũ hoặc hủy toàn bộ theo chấp thuận; không thả 2 cũ trước rồi mới báo không còn chiếc thứ ba mà không có quy tắc.

Ngược lại, khi khách đồng ý giảm từ 2 xuống 1, lượng dư 1 chỉ được giải phóng đúng một lần và không được làm mất giữ của phần còn chọn. Tiền và ưu đãi phải gắn với cùng bản lượng sau sửa. Một thông báo cũ yêu cầu giải phóng 2 không được xóa giữ mới 1 đã thay thế hợp lệ.

### 8.4. Hết giữ, thu tiền và sự kiện muộn

Ca chính G-72 chưa giữ khi chỉ xem giỏ. Khi đã nhận O-72, giả sử chính sách chờ thu cho phép giữ 15 phút từ mốc chấp nhận. Cần xác định rõ tại biên hết hạn, sự kiện thu thành công và sự kiện giải phóng được phân xử theo quy tắc nào; không cho hai kết quả mâu thuẫn cùng có hiệu lực.

Nếu xác nhận thu đủ hợp lệ trước hạn và đơn được tiếp tục, tác vụ hết hạn cũ không tự giải phóng hàng đang phục vụ O-72. Nếu đã hết giữ hợp lệ và hàng thuộc khách khác, một xác nhận tiền muộn không tự tái tạo chỗ giữ. Phải ghi tiền thực nhận và chọn quy trình không thực hiện, chờ đối soát hoặc xin lại nguồn theo chính sách và chấp thuận cần thiết. Không gọi một đơn “đã giao được” chỉ vì có tiền.

## 9. Đừng đánh giá từng dòng độc lập khi chúng dùng chung điều kiện

### 9.1. Cùng nguồn, khác dòng

Một chiếc bình trống có thể được bán thường và bán kèm khắc tên. Hai dòng riêng không tạo hai nguồn riêng. Nếu một giỏ chọn 2 bình thường và 1 bình khắc tên, nguồn chung còn 2, tổng nhu cầu là 3 nên thiếu 1. Không nhận cả hai dòng chỉ vì từng dòng riêng không lớn hơn 2.

Đầu ra cần nêu dòng nào bị ảnh hưởng hoặc yêu cầu khách chọn ưu tiên. Nếu chính sách cửa hàng có ưu tiên, chính sách phải được công bố trong quyết định, không phụ thuộc ngẫu nhiên vào thứ tự hiển thị.

### 9.2. Bộ sản phẩm và định mức thành phần

Giả sử một bộ K cần 2 A và 1 B, khách chọn 2 bộ. Nhu cầu là A:4/B:2. Nguồn A:5/B:1 chỉ đủ tối đa 1 bộ K theo định mức, dù tổng số hiện vật là 6. Không lấy phép cộng A+B rồi chia cho 3 để khẳng định đủ hai bộ.

Nếu khách chấp nhận 1 bộ, tính lại giá bộ, ngưỡng mã và quà theo 1 bộ được chọn. Không tự nhận một bộ đủ và một bộ thiếu B trừ khi có sản phẩm/chính sách đặt thiếu riêng. Nếu bộ có cấu hình thay thế được, phải có cấu hình mới khách đồng ý, không sửa định mức cũ trong im lặng.

### 9.3. Bội số lượng và mức tối thiểu

Hàng bán gói 6 nhưng khả dụng còn 8 chiếc: nếu chỉ bán nguyên gói, chỉ có thể đề xuất 1 gói, không phải 8 chiếc. Nếu khách chọn tối thiểu 2 gói theo chào bán hiện tại, 1 gói còn lại chưa đủ điều kiện đặt. “Còn một ít” không đồng nghĩa tồn tại một phương án mua hợp lệ.

Khi giảm lượng làm mất mức giá bậc, dùng mức mới để lập báo giá. Không giữ giá của bậc 10 chiếc khi khách chỉ còn xin mua 8, trừ khi chính sách bảo lưu giá cho trường hợp thiếu có căn cứ riêng.

### 9.4. Quà là một ràng buộc của cam kết

Cần tách mất ngưỡng quà vì phần mua giảm với thiếu hiện vật quà khi khách vẫn đủ ngưỡng. Ở Q2, G bị bỏ khỏi đề xuất vì không còn quyền theo ngưỡng. Ở P2, khách vẫn đủ ngưỡng nhưng G có thể hết; khi đó xử lý theo chính sách thiếu quà hoặc đề xuất thay có đồng ý, không lấy lý do tồn A/B giảm để xóa cam kết quà.

Cũng không biến giá tham khảo của G thành một khoản phải thu để “bù thiếu”. Quà giá 0 có lượng vật lý và nghĩa vụ giao, nhưng không tự có tiền thực trả.

## 10. Chuyển sang đơn, thu tiền và hoàn một phần mà không viết lại lịch sử

### 10.1. Dữ liệu cần bàn giao từ quyết định thiếu hàng

| Nhóm dữ liệu | Nội dung cần giữ | Mục đích |
|---|---|---|
| Ý định và phiên bản | Giỏ, chủ thể, bản lượng, phần chọn, ý định đặt, quan hệ thay thế | Phân biệt sửa mới với gửi lại |
| Hàng và nguồn | Dòng, đơn vị mua, cấu hình, nhà bán, phương án, nhu cầu theo nguồn | Không gộp nhầm và không nhân tồn |
| Kết quả thiếu | Mốc đánh giá, phạm vi, lượng cũ/mới, thiếu bao nhiêu, chưa rõ hay đã xác nhận | Giải thích vì sao cần lựa chọn lại |
| Quyết định của khách | Giảm nhu cầu, mua một phần, để lại, đổi phương án; bản tiền được đồng ý | Không suy ý định từ một thay đổi số lượng tự động |
| Quyền và tiền | Nền xét, mức giảm, phân bổ từng đơn vị, hỗ trợ phí, quà, tổng | Tái hiện Q1/Q2 và tiền đã chốt |
| Cam kết nguồn | Lượng giữ, nguồn, hiệu lực, mốc chuyển sang đơn, mốc giải phóng | Chứng minh không bán vượt và không giữ mồ côi |
| Thực hiện tiền | Thực thu, hoàn đã duyệt/đang xử lý/thành công, liên kết khoản gốc | Không hoàn trùng hoặc bỏ quên tiền muộn |
| Phần giỏ còn lại | Đúng đơn vị/lượng chưa chuyển sang đơn và trạng thái chọn | Không làm mất nhu cầu chưa mua |

Không cần đưa mọi dữ liệu vận hành lên màn hình khách. Nhưng các đầu ra khác nhau phải lần về cùng một quyết định, không có màn hình giỏ ghi đã mua A:3 trong khi O-72 chỉ nhận A:2.

### 10.2. Hoàn B của O-72 thành công trong ca chính

Sau chấp nhận Q2, giả sử O-72 thu đủ 1.230.000đ và giao đủ A:2/B:1/C:1. Khách trả B-U1, hồ sơ được chấp nhận theo chính sách bảo lưu đã nêu. Quyền hoàn tiền hàng B là 400.000đ, không phải 360.000đ của Q1 cũ và không phải 480.000đ chênh tổng hai báo giá.

```text
Thực thu O-72                            1.230.000đ
Hoàn B-U1 thành công                       400.000đ
Tiền ròng còn giữ                          830.000đ
Đối chiếu: A:2 600.000 + C 200.000 + giao 30.000 = 830.000đ
```

Khi lệnh hoàn 400.000đ đang chờ kết quả, phần đó phải chiếm hạn mức hoàn của B-U1. Gửi lại hồ sơ hoặc người khác cùng xử lý B-U1 không được phát sinh khoản hoàn mới. Hai thông báo hoàn thành công cùng khoản chỉ ghi một lần; không vừa giữ một khoản đang xử lý vừa cộng cùng khoản ấy vào dư địa hoàn mới.

B được nhận trả vào khu kiểm tra chưa chắc bán được. Sau khi được xác nhận đủ điều kiện bán lại mới có thể tham gia đề xuất cho giỏ còn A:1/B:1. Việc O-72 hoàn B không tự tạo đơn cho phần giỏ còn lại, và không có nghĩa khách đã đồng ý mua lại B.

### 10.3. COD hoặc thu một phần không có cùng kết quả tiền mặt

Nếu Q2 được chấp nhận theo COD nhưng chưa thu đồng nào, việc hủy B trước giao có thể làm nghĩa vụ cần thu giảm theo chính sách của đơn; không ghi “đã hoàn 400.000đ” khi chưa từng nhận số tiền ấy.

Nếu mới thực thu 500.000đ, không lấy chênh nghĩa vụ làm lệnh hoàn ngay. Cần so tiền thực thu ròng với nghĩa vụ mới và các khoản đang xử lý. Với nhánh độc lập bảo lưu A/C, bỏ B và giữ phí 30.000đ, nghĩa vụ còn 830.000đ; đã thu 500.000đ vẫn còn thiếu 330.000đ, không phát sinh hoàn 400.000đ.

Một đơn có thu nhiều nguồn cần phân bổ hoàn theo chính sách từng nguồn và giới hạn thực thu. Không hoàn toàn bộ bằng tiền mặt khi một phần nghĩa vụ ban đầu được trả bằng quyền khác. Ca chính không dùng điểm hoặc số dư, nên không tự thêm quy tắc hoàn điểm vào số 400.000đ.

### 10.4. Tiền đến sau khi hàng đã giải phóng

Nhánh độc lập: O-72 chưa thu, hết giữ hợp lệ, A/B/C được giải phóng và B cuối đã thuộc một đơn khác. Sau đó có khoản thực nhận 1.230.000đ của O-72. Chính sách của nhánh là không tiếp tục đơn thiếu và không đổi hàng thay thế.

Kết quả cần có: ghi nhận thực thu đúng một lần; mở nghĩa vụ hoàn 1.230.000đ; không lấy lại B; không tự giữ A/C rồi báo chờ B. Khi hoàn đang xử lý, chưa tuyên bố khách đã nhận lại tiền. Khi thành công, tiền ròng của nhánh bằng 0. Kết quả tiền gửi lặp không tạo thêm thực thu, và yêu cầu hoàn lặp không thêm nghĩa vụ hoàn thứ hai.

Đây không phải nhánh trả B sau giao ở mục 10.2. Không cộng 1.230.000đ hoàn tiền muộn với 400.000đ hoàn B của ca chính.

### 10.5. Luồng quyết định tổng quát

```mermaid
flowchart TD
    A["Nhận thao tác theo giỏ và ý định"] --> B{"Đã có kết quả cho cùng ý định?"}
    B -- "Có" --> C["Trả kết quả cũ hoặc trạng thái hiện tại của cùng giao dịch"]
    B -- "Chưa" --> D["Xác định phần chọn, nhà bán và phương án giao"]
    D --> E["Đánh giá lượng và các nguồn quyền hợp lệ"]
    E --> F{"Đủ toàn phần đang xin mua?"}
    F -- "Không hoặc chưa rõ" --> G["Giải thích thiếu hoặc đang xác minh; chưa nhận thiếu ngầm"]
    G --> H["Khách chọn giảm, mua một phần, đổi phương án hoặc chờ"]
    H --> I["Tính tiền, mã, quà, phí và xác nhận bản mới"]
    I --> D
    F -- "Đủ" --> J["Đối chiếu bản khách đồng ý và quyết định giữ đủ"]
    J --> K{"Chấp nhận cam kết thành công?"}
    K -- "Không" --> G
    K -- "Có" --> L["Một đơn; chuyển đúng phần mua, lưu phần giỏ còn lại"]
    L --> M["Theo dõi thu, giao, hết giữ, hủy và hoàn theo lịch sử đơn"]
```

Sơ đồ mô tả ranh giới quyết định, không khẳng định mỗi ô là một màn hình hay một lệnh kỹ thuật. Nhánh chưa rõ của một giao dịch đã bắt đầu phải quay về đối soát cùng ý định, không được lặp vô hạn việc xin giữ mới.

## 11. Ma trận 24 tiêu chí nghiệm thu theo kết quả quan sát được

Các tình huống dùng bộ dữ kiện G-72; nhánh ghi rõ độc lập được khởi tạo riêng. Bằng chứng phải gồm lượng, tiền, quyền và liên kết giao dịch cần thiết, không chỉ ảnh chụp thông báo.

| Mã | Điều kiện và hành động | Kết quả mong đợi |
|---|---|---|
| TK01 | Giỏ chọn A:3/B:2/C:1, W1 mới A:2/B:1/C:4 | Báo thiếu A:1/B:1; C vẫn chọn 1; không tự sửa nhu cầu |
| TK02 | Lượng nguồn giảm nhưng vẫn lớn hơn phần chọn | Phần chọn không bị hạ không cần thiết; không gọi là đã giữ |
| TK03 | Dòng chọn 1, nguồn xác nhận 0 | Dòng được giữ để giải thích nhưng không được nhận trong lượt mua đó |
| TK04 | Nguồn đánh giá chưa phản hồi | Hiển thị chưa xác minh, không thay kết quả bằng “hết hàng 0” |
| TK05 | Khách chưa xử lý A/B thiếu, bấm đặt toàn phần cũ | Không nhận đơn thiếu hoặc thu theo giả định đủ hàng |
| TK06 | Khách chọn mua A:2/B:1/C:1 và để lại phần thiếu | Tập Q2 đúng lượng; chưa tạo giữ chỉ vì có báo giá |
| TK07 | Tính GIO10 cho Q2 | Nền 1.200.000đ; không đủ ngưỡng, giảm 0; không sao chép giảm Q1 |
| TK08 | Tính phí và quà Q2 | Phí khách trả 30.000đ, không hỗ trợ; không còn G vì mất ngưỡng |
| TK09 | So Q1 với Q2 | Hiển thị 1.710.000đ → 1.230.000đ; giải thích chênh 480.000đ, không ghi hoàn tiền |
| TK10 | Khách đồng ý Q2, nguồn vẫn đủ, nhận I-72 | Một O-72; giữ A:2/B:1/C:1; tổng 1.230.000đ, phân bổ đúng từng đơn vị |
| TK11 | I-72 thành công nhưng phản hồi mất, gửi lại cùng nội dung | Trả O-72 hoặc trạng thái của chính nó; không thêm giữ/đơn/lượt/thu |
| TK12 | Gửi cùng I-72 nhưng đổi B:1 thành B:0 | Báo xung đột nội dung; không sửa đơn hoặc nhận thêm giao dịch ngầm |
| TK13 | O-72 được nhận từ phần mua, cập nhật giỏ | Còn nhu cầu A:1/B:1 chưa giữ; không xóa cả dòng hoặc giữ lại phần đã mua như chưa chuyển |
| TK14 | Nhánh độc lập: giao dịch khác lấy B cuối trước nhận I-72 | Không nhận thiếu; không giữ mồ côi A/C sau kết quả từ chối cuối; có lựa chọn lại |
| TK15 | Hai khách đồng thời xin B cuối và đều đọc thấy 1 | Tối đa một cam kết hợp lệ nhận B; bên còn lại có kết quả rõ |
| TK16 | Hai dòng cấu hình dùng chung 2 bình, tổng xin 3 | Phát hiện thiếu tổng 1; tách dòng không nhân khả dụng |
| TK17 | Bộ K cần A:2/B:1; xin 2 bộ, nguồn A:5/B:1 | Chỉ đề xuất tối đa 1 bộ nếu chính sách cho; không nhận bộ thiếu linh kiện |
| TK18 | Bán gói 6, nguồn 8 chiếc, không bán lẻ | Đề xuất 1 gói, không cho chọn 8 chiếc; nếu tối thiểu 2 gói thì chưa đủ điều kiện mua |
| TK19 | Chọn P2 đủ lượng ban đầu, phí 80.000đ, lịch giao khác | Một phương án thay thế tổng 1.760.000đ; hỗ trợ một trần 30.000đ; cần đồng ý mới |
| TK20 | Giữ cũ A:2, xin tăng 1 nhưng không còn nguồn mới | Không giả thành giữ 3; bảo toàn hoặc kết thúc giữ cũ theo chính sách rõ; không mất giữ vì thao tác nửa vời |
| TK21 | Nhánh O-72 đã thu đủ hợp lệ trước hạn, tác vụ hết giữ cũ tới | Không tự giải phóng hàng đang phục vụ đơn; giữ và tiền có kết quả nhất quán |
| TK22 | Ca chính thu/giao đủ, nhận trả B-U1, hoàn đang chờ rồi kết quả lặp | Quyền hoàn 400.000đ một lần; sau thành công ròng 830.000đ; không dùng giá Q1 360.000đ |
| TK23 | Nhánh độc lập thu 500.000đ, hủy B còn nghĩa vụ 830.000đ | Còn phải thu 330.000đ; không ghi hoặc gửi hoàn 400.000đ |
| TK24 | Nhánh hết giữ, B thuộc khách khác, thực nhận muộn 1.230.000đ | Không lấy lại B; ghi thu một lần, hoàn toàn bộ một lần theo nghĩa vụ; ròng 0 khi hoàn thành công |

Với TK14/TK15, cần đối chiếu nguồn sau khi giao dịch thua kết thúc và nguồn của giao dịch thắng. Với TK22/TK24, cần phân biệt đã duyệt hoàn, đang xử lý và đã hoàn thành công. Không tính một thông báo trùng như một giao dịch tiền mới.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả quan sát được | Cách sửa yêu cầu |
|---|---|---|
| So giỏ với tồn vật lý toàn hệ thống | Nhận hàng không thể phục vụ địa chỉ/phương án đã chọn | Gắn khả dụng với nguồn, nhà bán, cấu hình, đơn vị và phạm vi giao |
| Coi đã thêm giỏ là đã giữ | Khách được hứa hàng không có cam kết; tranh món cuối không có kết quả đúng | Tách lưu ý định, đề xuất hiện tại và chỗ giữ có hiệu lực |
| Tự hạ lượng xuống số còn lại | Khách trả cho lượng hoặc điều kiện chưa đồng ý | Nêu thiếu, cho lựa chọn và xác nhận bản tiền mới |
| Xóa dòng hết hàng khỏi giỏ | Mất ý định, cấu hình và khả năng tự chọn phương án khác | Giữ nội dung với trạng thái phù hợp; chỉ xóa theo quy tắc đã chọn |
| Lấy từng dòng so riêng với cùng một nguồn | Hai dòng cùng tiêu một đơn vị cuối | Cộng nhu cầu theo nguồn trước khi quyết định cam kết |
| Giữ nguyên mã/quà sau khi phần mua giảm | Q2 vẫn hưởng quyền không đủ ngưỡng | Tính lại trên tập chọn thực sự; phân biệt mất quyền với hết hiện vật quà |
| Giữ nguyên giá bậc cao khi giảm lượng | Tổng phải thu sai theo chào bán | Tái xác định bậc hoặc nêu chính sách bảo lưu có căn cứ |
| Coi kiểm tra trước nút Đặt là đủ chống bán vượt | Hai khách kiểm tra xong đều được nhận món cuối | Nghiệm thu kết quả cấp nguồn và chấp nhận, không chỉ lần đọc |
| Tạo mã đặt mới khi chưa biết lần trước | Nhân đơn, nhân giữ hoặc thu hai lần | Đối soát cùng ý định, phân biệt kết quả chưa rõ với từ chối cuối |
| Coi phản hồi chậm là 0 hàng | Khách bị buộc bỏ một món chưa xác nhận thiếu | Có trạng thái chưa xác minh và hành động phù hợp |
| Tách kiện để cộng nhiều trần hỗ trợ | Phí thu thiếu hoặc cấp quyền lặp | Dùng một phạm vi quyền cho cam kết tương ứng, chỉ chia lượng thực hiện |
| Lấy chênh hai báo giá làm tiền hoàn | Hoàn tiền chưa thu hoặc hoàn sai đơn vị trả | Dùng thực thu và lịch sử đơn đã chốt; chênh báo giá chỉ để so sánh |
| Tiền muộn tự khôi phục giữ đã hết | Giành hàng của đơn khác hoặc bán vượt | Ghi nhận tiền riêng, quyết định thực hiện/hoàn theo chính sách và nguồn hiện có |
| Nhận trả là tự tăng khả dụng cho giỏ còn lại | Bán lại hàng chưa kiểm tra hoặc tự mua hộ khách | Tách nhập kiểm tra, xác nhận bán được và một ý định mua mới |

Một đặc tả chỉ ghi “hiện cảnh báo nếu tồn nhỏ hơn số lượng” chưa ngăn được phần lớn sai lầm trên. Cần có số lượng, phạm vi, mốc cam kết và kết quả tiền đủ rõ để đối chiếu.

## Bài thực hành

Các bài độc lập với G-72 và với nhau. Hãy giải trước khi mở đáp án; không cộng tồn, tiền hoặc khoản hoàn của bài này sang bài khác.

### Bài 1. Mua phần còn hàng nhưng mất ưu đãi theo ngưỡng

Giỏ H-1 chọn X:3 giá 200.000đ/chiếc và Y:2 giá 300.000đ/chiếc. Mã M10 giảm 10% toàn bộ tiền hàng được chọn nếu nền trước mã từ 1.000.000đ; không có trần ảnh hưởng các số trong bài. Phí chuẩn 40.000đ, hỗ trợ tối đa 40.000đ nếu nền sau mã từ 1.000.000đ. Không có quà. Giỏ chưa giữ và chưa thu.

Khi đánh giá mới, cùng phương án chỉ đề xuất được X:2/Y:1. Khách chọn mua đúng phần này và để lại phần thiếu. Cửa hàng chỉ nhận toàn bộ phần mới đã xác nhận; sau khi nhận, thu và giao đủ. Một lần trả X được chấp nhận với chính sách bảo lưu giá ròng món giữ và không hoàn phí giao đã thực hiện.

Yêu cầu:

1. Tính báo giá cũ và báo giá mới, giải thích chênh tổng thay vì chỉ bớt giá hàng thiếu.
2. Xác định phần còn lại trong giỏ sau chấp nhận thành công và trạng thái cam kết của nó.
3. Tính quyền hoàn một X và tiền ròng sau hoàn thành công. Chỉ ra vì sao không dùng giá ròng cũ của X.
4. Viết kết quả nếu yêu cầu nhận phần mới bị gửi lại sau khi đã thành công nhưng giao diện chưa nhận phản hồi.

<details>
<summary>Đáp án và cách đối chiếu bài 1</summary>

1. Giỏ cũ có 3 × 200.000 + 2 × 300.000 = 1.200.000đ. Mã giảm 120.000đ, tiền sau mã 1.080.000đ đủ hỗ trợ toàn phí 40.000đ; tổng cũ 1.080.000đ. Phần mới X:2/Y:1 có 700.000đ, không đạt ngưỡng mã; không đủ hỗ trợ giao nên tổng mới 740.000đ. Chênh tổng giảm 340.000đ: bớt 500.000đ hàng, mất 120.000đ giảm, tăng 40.000đ phí. Chưa thu nên không có khoản hoàn 340.000đ.
2. Còn nhu cầu X:1/Y:1 trong giỏ. Chúng không tham gia nền 700.000đ và chưa có giữ hoặc đơn riêng. Phải chuyển đúng X:2/Y:1 sang đơn, không xóa cả nhu cầu ban đầu.
3. X của đơn mới có tiền ròng 200.000đ/chiếc vì không dùng mã; quyền hoàn một X là 200.000đ. Sau thành công ròng 740.000 − 200.000 = 540.000đ = X còn lại 200.000 + Y 300.000 + phí 40.000. Giá ròng cũ 180.000đ/chiếc chỉ là dự kiến của báo giá bị thay, không phải lịch sử của đơn đã nhận.
4. Cùng ý định và cùng nội dung phải trả cùng đơn hoặc trạng thái hiện tại của đơn đó. Không thêm giữ, không thêm đơn, không trừ phần giỏ còn lại lần nữa, không thu thêm 740.000đ. Nếu nội dung đã đổi phải báo xung đột và yêu cầu một ý định mới rõ ràng.

</details>

### Bài 2. Tồn chung của hàng lẻ và bộ, kèm phương án đổi kho

Nhà bán bán lẻ bình P giá 200.000đ/chiếc và bộ K gồm 2 bình P + 1 cọ Q, giá bộ cố định 450.000đ. K là bộ ảo lấy từ cùng nguồn bình bán lẻ. Giỏ J-2 chọn 2 bộ K và 1 bình P lẻ. Không mã, không quà, không điểm; phí phương án W1 là 30.000đ. W1 chỉ còn P:4/Q:1 có thể cấp, chưa có giữ nào cho J-2.

Chính sách cho mua phần đủ và để lại phần thiếu, nhưng không tự chọn ưu tiên giữa bộ và hàng lẻ. Khách chọn mua 1 bộ K và 1 P lẻ ở W1. Để phục vụ hoàn từng thành phần, giá 450.000đ của một K được phân bổ theo trọng số giá tham chiếu: hai P có tổng 400.000đ và một Q 100.000đ; tổng trọng số 500.000đ. Khi trả thành phần, ca này bảo lưu phần còn lại và không hoàn phí giao.

Một nhánh độc lập: phương án W1+W2 được phép bổ sung P:1/Q:1 từ W2 để nhận đủ 2 K + 1 P lẻ; phí tổng 70.000đ, giao hai đợt. Nguồn W2 là cùng nhà bán và cấu hình, nhưng vẫn chỉ là đề xuất trước chấp nhận.

Yêu cầu:

1. Tính nhu cầu nguồn của giỏ ban đầu. Giải thích vì sao kiểm tra riêng từng dòng có thể bỏ sót thiếu.
2. Tính nguồn cần giữ, tiền phải thu và lượng giỏ còn lại của phần khách chọn mua ở W1. Bao nhiêu P/Q còn tự do ở W1 ngay sau giữ, nếu không có giao dịch khác?
3. Tính phân bổ từng P/Q của K và tiền hoàn khi trả đúng một P thuộc bộ đã mua. Đối chiếu tiền ròng với giá trị còn giữ.
4. Tính báo giá của phương án đổi kho và nêu điều kiện để được nhận nó thay phương án cũ mà không nhân chỗ giữ.

<details>
<summary>Đáp án và cách đối chiếu bài 2</summary>

1. Hai K cần P:4/Q:2, cộng P lẻ:1 thành P:5/Q:2. W1 thiếu P:1/Q:1. Nếu nhìn dòng K với nguồn P:4 sẽ dễ kết luận đủ về P cho K, rồi lại cấp thêm P lẻ từ cùng bốn bình. Việc Q thiếu vẫn phải được phát hiện, nhưng không được để nó che lỗi cộng trùng nguồn P. Cần đánh giá cả định mức bộ lẫn nhu cầu tổng theo nguồn.
2. Một K + một P lẻ cần giữ P:3/Q:1, đúng bằng K P:2/Q:1 cộng hàng lẻ P:1. Tiền hàng 450.000 + 200.000 = 650.000đ, phí 30.000đ, tổng 680.000đ. Còn một K chưa mua trong giỏ, không giữ và không trở thành bộ chờ. W1 còn tự do P:1/Q:0 nếu không có khóa hay giao dịch khác; đó chưa đủ để đề xuất thêm một K.
3. K phân bổ cho hai P:450.000 × 400.000 / 500.000 = 360.000đ, mỗi P 180.000đ; Q nhận 90.000đ. Tổng 180.000 + 180.000 + 90.000 = 450.000đ. Trả một P trong K được hoàn 180.000đ, không phải giá hàng lẻ 200.000đ. Ròng 680.000 − 180.000 = 500.000đ = P bộ còn 180.000 + Q 90.000 + P lẻ 200.000 + phí 30.000. Định danh P trả phải trỏ đúng thành phần của bộ, không lấy một bình bất kỳ cùng SKU.
4. Phương án đủ ban đầu có tiền hàng 2 × 450.000 + 200.000 = 1.100.000đ, phí 70.000đ, tổng 1.170.000đ. Nhu cầu gộp vẫn P:5/Q:2, với W1 và W2 cấp đúng phần của mình; không cộng thêm một giỏ W1 đã nhận thành công. Khách cần đồng ý phí và hai đợt giao. Nếu chỉ là thay đề xuất trước nhận, chọn một bản mới rồi giữ đủ theo bản đó. Nếu đã có giữ tạm, cần chuyển/giải phóng có kết quả đối soát, không để cả hai phương án cùng giữ toàn bộ. Nếu đã có đơn mua một phần, muốn mua thêm là giao dịch mới cho phần còn lại, không “đổi phương án” để tạo trùng đơn cũ.

</details>

### Bài 3. Món cuối, kết quả chưa rõ và tiền sau hết giữ

Giỏ T-3 chọn 2 sổ S giá 180.000đ/cuốn và 1 đèn D giá 400.000đ. Mã T10 giảm 10% tiền hàng nếu nền trước mã từ 700.000đ; phí 20.000đ, không hỗ trợ, không quà. Đơn vị mua đều là từng chiếc/cuốn. Nguồn có S:2/D:1 và chưa giữ cho giỏ. Chính sách không nhận thiếu; giữ chờ thu 10 phút từ khi chấp nhận. Đủ tiền trước hạn thì chuyển tiếp phục vụ đơn, không bị tác vụ hết giữ cũ giải phóng.

Khách chấp nhận báo giá, gửi ý định I-T3 lúc 09:00 và mất phản hồi. Hệ thống đã nhận O-T3 lúc 09:00, giữ đủ S:2/D:1. Ba nhánh dưới đây độc lập:

- Nhánh A: gửi lại I-T3 lúc 09:01 với nội dung không đổi; thực thu thành công lúc 09:04; thu/giao đủ; nhận trả một S, bảo lưu giá các món còn lại và không hoàn phí.
- Nhánh B: chưa thu, hết giữ hợp lệ lúc 09:10; toàn bộ giữ được giải phóng, D được cam kết cho khách khác; khoản thực nhận của O-T3 được xác nhận lúc 09:12. Chính sách không tiếp tục khi thiếu D, không đổi hàng.
- Nhánh C: đây là lần thử đặt khác, chưa từng được nhận; sau lần đọc tồn nhưng trước quyết định nhận, khách khác lấy D cuối.

Yêu cầu:

1. Tính tổng báo giá và phân bổ tiền hàng ròng từng S/D.
2. Nêu kết quả gửi lại, kết quả tác vụ hết giữ cũ và quyền hoàn một S trong nhánh A. Khi hoàn đang xử lý và nhận hai thông báo thành công, hạn mức và tiền ròng phải thế nào?
3. Nêu diễn biến tiền và nguồn trong nhánh B đến khi hoàn thành công. Có được tự hồi sinh đơn hay chỉ ghi “hết hàng” rồi bỏ khoản tiền không?
4. Nêu kết quả chấp nhận và giữ trong nhánh C; viết một tiêu chí phân biệt nhánh C với kết quả chưa rõ của I-T3.

<details>
<summary>Đáp án và cách đối chiếu bài 3</summary>

1. Tiền hàng 2 × 180.000 + 400.000 = 760.000đ, đủ ngưỡng mã. Giảm 76.000đ, sau mã 684.000đ, phí 20.000đ; tổng 704.000đ. Mỗi S giảm 18.000đ, tiền ròng 162.000đ; D giảm 40.000đ, tiền ròng 360.000đ. Hai S 324.000 + D 360.000 = 684.000đ.
2. Gửi lại cùng I-T3 trả O-T3 hoặc trạng thái của chính O-T3, không tạo đơn/giữ/thu mới. Thu đủ lúc 09:04 trước hạn làm đơn tiếp tục phục vụ; tác vụ hết giữ lúc 09:10 không tự thả hàng đã được chuyển tiếp hợp lệ. Trả một S được hoàn 162.000đ. Khi đang xử lý, khoản ấy chiếm hạn mức của đúng đơn vị S; không mở một khoản 162.000đ nữa. Hai thông báo thành công cùng giao dịch chỉ ghi một lần; tổng hoàn 162.000đ, ròng 704.000 − 162.000 = 542.000đ = S còn 162.000 + D 360.000 + phí 20.000. Hàng trả chỉ tăng khả dụng bán sau quyết định kiểm tra phù hợp.
3. 09:10 giữ kết thúc hợp lệ và D thuộc giao dịch khác; tiền muộn không lấy lại D. Ghi thực thu 704.000đ một lần và mở nghĩa vụ hoàn 704.000đ theo nhánh không tiếp tục. Trong lúc hoàn chờ, hiển thị đúng trạng thái chờ; khi thành công, hoàn lũy kế 704.000đ, ròng 0. Không cộng khoản hoàn S của nhánh A. Không được bỏ qua tiền chỉ bằng thông báo hết hàng, cũng không tự nhận thiếu S:2 mà chưa có chấp thuận.
4. Không nhận một đơn mới có D khi D đã được cam kết cho khách khác. Sau kết quả từ chối cuối, không để giữ mồ côi S:2; khách có thể chọn bỏ D và nhận báo giá mới bằng ý định mới. Tiêu chí phân biệt: “Cho I-T3 đã được nhận O-T3 nhưng mất phản hồi, khi gửi lại đúng nội dung thì trả O-T3 và không đánh giá như một giao dịch đặt mới; cho lần thử nhánh C chưa có cam kết và D không còn, khi yêu cầu nhận toàn phần thì trả thiếu D, không tạo đơn thiếu và không để giữ dư sau kết thúc.”

</details>

### Bài 4. Thiết kế phương án mua phần đủ và hai khoản hoàn cùng đang mở

Ca độc lập: giỏ Z-4 lưu và chọn ba sổ P, giá 333.333đ/cuốn, cùng hai túi Q, giá 200.001đ/chiếc; cùng nhà bán, từng đơn vị, không điểm hoặc số dư. Mã Z10 giảm 10% toàn tiền hàng trước mã từ 1.000.000đ, tối đa 100.000đ. Phí P1 là 25.000đ; hỗ trợ tối đa 25.000đ nếu nền sau mã từ 1.300.000đ. Không có quà. Mọi đề xuất chưa giữ. Nguồn W1 mới chỉ đủ P:2/Q:1; khách muốn mua phần đó và để một P/một Q trong giỏ. Chỉ nhận đủ phần được đồng ý, giữ chờ thu 12 phút từ lúc chấp nhận.

Ca chính nhận lúc 16:00, thu đủ lúc 16:05 rồi giao đủ. Chính sách trả bảo lưu tiền từng món giữ, không hoàn phí giao. Hai hồ sơ khác nhau R-P cho một P và R-Q cho Q lần lượt được chấp nhận; tiền của cả hai có thể cùng đang chờ. Một nhân viên khác mở thêm hồ sơ cho chính đơn vị P đã thuộc R-P.

Hai nhánh độc lập: (a) trước chấp nhận, phương án P2 được phép bổ sung đúng P:1/Q:1 từ W2 để mua đủ lượng ban đầu, phí toàn phương án 65.000đ, hai đợt giao, một trần hỗ trợ; (b) đã nhận phần đủ như ca chính nhưng chưa thu, hết giữ lúc 16:12 và Q đã thuộc giao dịch khác, thực nhận đủ tiền muộn lúc 16:14; chính sách không tiếp tục hoặc đổi hàng.

Yêu cầu sản phẩm bàn giao:

1. Tính báo giá ban đầu, báo giá mua phần đủ, chênh lệch và lượng giỏ còn lại; phân biệt chênh báo giá với hoàn.
2. Tính báo giá P2 và mô tả quyết định đồng ý cần có; giải thích vì sao không cộng P2 vào phần đủ đã đặt.
3. Lập sổ nhận–thu–giao–trả của ca chính: tiền từng đơn vị, P đang chờ, H hoàn thành và tiền ròng khi hai thông báo thành công đến lặp, lần lượt cho R-P rồi R-Q.
4. Viết kết quả cho hồ sơ P thứ hai cùng đơn vị và cho nhánh tiền muộn, bao gồm hạn mức tiền/giữ và phần giỏ chưa mua.
5. Viết tối thiểu bốn GWT kiểm chứng tập mua, nguồn chung, yêu cầu lặp và hoàn nối tiếp; nêu bằng chứng cần giữ để không dựa riêng vào ảnh cảnh báo.

<details>
<summary>Đáp án và cách đối chiếu bài 4</summary>

1. Hàng ban đầu 3 × 333.333 + 2 × 200.001 = 1.400.001đ; 10% vượt trần nên giảm 100.000đ, sau mã 1.300.001đ đạt ngưỡng hỗ trợ. Phí khách trả 0đ, tổng 1.300.001đ. Phần đủ P:2/Q:1 có hàng 866.667đ, mất ngưỡng mã và hỗ trợ; tổng 891.667đ. Chênh giảm 408.334đ = bớt hàng 533.334đ − mất mã 100.000đ − thêm phí 25.000đ. Còn một P/một Q chưa mua, chưa giữ; không tính chúng vào 866.667đ, không hoàn 408.334đ khi chưa thu.
2. P2 có cùng hàng ban đầu 1.400.001đ và giảm 100.000đ, sau mã 1.300.001đ. Phí 65.000đ trừ một trần hỗ trợ 25.000đ còn 40.000đ, tổng 1.340.001đ. Phải đồng ý tập đủ, nguồn hợp lệ, phí và hai đợt giao rồi xin giữ đúng P:3/Q:2; đây là phương án thay thế trước nhận. Nếu phần đủ đã thành đơn, muốn mua phần còn lại phải theo giao dịch mới hoặc quy trình sửa đơn được cho phép, không chồng toàn P2 lên đơn đó.
3. Đơn ca chính lưu mỗi P 333.333đ, Q 200.001đ và phí 25.000đ. Nhận lúc 16:00 tạo một cam kết P:2/Q:1 đến 16:12; thu đủ 16:05 làm nó chuyển phục vụ, tác vụ chờ thu cũ không thả hàng. Sau thu/giao T=891.667đ. Duyệt R-P khiến P=333.333đ; thêm R-Q làm P=533.334đ, H=0đ. Khi R-P thành công: H=333.333đ, P=200.001đ, ròng thực hiện 558.334đ. R-Q thành công: H=533.334đ, P=0đ, ròng 358.333đ = một P 333.333đ + giao 25.000đ. Lặp xác nhận không đổi các tổng. Ở bước H=333.333đ, tiền 200.001đ còn chờ không được coi là đã trả khách hoặc mở lại dư địa của Q.
4. Đơn vị P đã thuộc R-P không được nhận trả/hoàn lần nữa bằng hồ sơ khác; đối soát định danh đơn vị và nghĩa vụ, không chỉ trùng mã hồ sơ. Nhánh tiền muộn có T=891.667đ một lần, nghĩa vụ hoàn toàn bộ 891.667đ; trong lúc chờ P bằng số ấy, khi thành công H=891.667đ/P=0đ/ròng 0. Không lấy lại Q của người khác, không cộng 533.334đ của ca trả sau giao vào nhánh này. Phần một P/một Q chưa mua không tự thành đơn hoặc bị xóa vì hoàn; lượng đã chuyển sang đơn hết giữ được xử lý theo vòng đời đơn và chính sách giỏ rõ ràng, không tự giả là một lần mua mới.
5. Bộ GWT có thể gồm: (a) W1 chỉ P:2/Q:1, khi khách chưa chọn lại thì giữ nhu cầu P:3/Q:2 nhưng chặn nhận toàn phần; (b) đồng ý phần đủ, khi nhận thành công rồi gửi lại cùng ý định thì chỉ một đơn/giữ và còn một P/một Q; (c) cả R-P/R-Q đang chờ, khi mở hồ sơ khác cùng P thì không thêm quyền ngoài 533.334đ; (d) cả hai hoàn lần lượt thành công và lặp kết quả thì H chỉ 533.334đ/ròng 358.333đ; (e) hết giữ và Q thuộc người khác, khi thu muộn thì chỉ một nghĩa vụ hoàn toàn bộ. Bằng chứng gồm tập lượng được đồng ý, bản tiền/nguồn, kết quả nhận, chuyển lượng giỏ, đơn vị trả và trạng thái từng khoản tiền. Nếu có dòng cấu hình khác dùng chung P, phải cộng nhu cầu lên cùng nguồn trước cấp, không cộng hai lần số khả dụng W1.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khả dụng giảm nhưng vẫn lớn hơn phần chọn không phải lý do tự hạ lượng trong giỏ?
2. Cùng một sản phẩm còn ở kho khác có đủ căn cứ để nhận lượt mua hiện tại không?
3. Vì sao có báo giá được khách đồng ý vẫn cần phân xử nguồn tại quyết định chấp nhận?
4. Kết quả đọc tồn chưa rõ khác gì kết quả tạo giữ hoặc nhận đơn chưa rõ?
5. Tại sao B của O-72 hoàn 400.000đ thay vì 360.000đ của Q1 hoặc 480.000đ chênh báo giá?
6. Khi tiền hoàn thành công nhưng hàng trả chưa kiểm tra, giỏ còn lại được quyền gì?

<details>
<summary>Đáp án gợi ý tự kiểm tra</summary>

1. Phần chọn là ý định khách đang xin thực hiện; nếu vẫn đủ trên đúng phạm vi thì không có chênh lượng cần ép sửa. Kết quả đề xuất vẫn chưa là giữ và cần kiểm tra ở mốc cam kết.
2. Chưa đủ. Kho khác phải được phép phục vụ đúng nhà bán, cấu hình và địa chỉ; nếu đổi phí, lịch hoặc tập hàng thì cần một phương án mới có chấp thuận, không tự bù kho.
3. Đồng ý xác định nội dung khách muốn mua, không cấp quyền lên đơn vị cuối. Nguồn có thể đổi sau báo giá; chỉ kết quả cấp đủ và nhận cam kết mới quyết định giao dịch được thực hiện.
4. Đọc tồn chưa rõ chỉ chưa có căn cứ đề xuất mới, không nên ghi thành 0. Nhận đơn/giữ chưa rõ có thể đã tạo hiệu ứng, nên phải tra cứu cùng ý định trước mọi lần xin giữ hay giải phóng khác.
5. O-72 chấp nhận Q2, không đủ ngưỡng mã; B có thực trả 400.000đ. 360.000đ chỉ thuộc báo giá Q1 bị thay, còn 480.000đ gồm thay lượng và quyền/phí, không phải giá trị của B đã mua.
6. Tiền thành công chỉ kết thúc nghĩa vụ hoàn đã duyệt. Hàng vẫn chưa có căn cứ bán lại; phần giỏ còn A:1/B:1 chưa giữ, chỉ được đánh giá lại nếu khách tiếp tục một ý định mới, không tự nhận đơn.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu riêng lượng lưu, phần chọn, đề xuất, giữ và nghĩa vụ theo đơn; không dùng một số cho tất cả.
- [ ] Mỗi kết quả thiếu có nhà bán, cấu hình, đơn vị, nguồn/phương án và mốc đánh giá xác định.
- [ ] Phân biệt đủ sau giảm, thiếu một phần, bằng 0 và chưa xác minh; không xóa lựa chọn hoặc hạ lượng ngầm.
- [ ] Mua phần đủ chỉ chuyển lượng đã nhận; kiểm tra phần giỏ còn lại không mất và chưa bị giữ ngoài ý muốn.
- [ ] Tính Q2 ra 1.230.000đ, nêu mất mã/hỗ trợ/quà và giải thích 480.000đ là chênh báo giá, không là hoàn.
- [ ] Cộng nhu cầu chung của bộ, hàng lẻ, cấu hình và quà; quy đổi đúng gói/hộp, mức tối thiểu và bước lượng.
- [ ] Kiểm chứng B cuối chỉ có một cam kết hợp lệ; giao dịch thua không nhận thiếu hoặc để giữ mồ côi sau kết thúc.
- [ ] Gửi lại cùng ý định trả cùng kết quả; cùng mã khác nội dung bị đối soát xung đột, kể cả giỏ đã đổi bản.
- [ ] Thu hợp lệ trước hạn chuyển giữ đúng một lần; tác vụ cũ không giải phóng nghĩa vụ đang phục vụ.
- [ ] Nhánh thu muộn không tiếp tục ghi thu/hoàn 1.230.000đ một lần, ròng 0 sau hoàn, không giành hàng của người khác.
- [ ] Ca trả B dùng 400.000đ lịch sử; hoàn đang chờ chiếm hạn mức và lặp kết quả chỉ cho ròng 830.000đ.
- [ ] Hàng trả chỉ tăng lượng bán được sau kiểm tra đạt; có bằng chứng liên kết lượng, tiền, quyền và phần giỏ chưa mua.

## Kết luận

Khi tồn giảm, điều cần bảo vệ không chỉ là một con số không âm. Phải giữ đúng ý định của khách, giới hạn nguồn có thể cam kết, tập lượng được tính tiền và lịch sử của phần đã chuyển sang đơn. Bài phân tích đạt yêu cầu khi có thể trả lời bằng dữ liệu: thiếu ở đâu, ai quyết định mua bớt, bản tiền nào được đồng ý, đơn nào thực sự được nhận, phần nào còn trong giỏ và mọi khoản thu/hoàn được đối chiếu đúng một lần.

## Tài liệu tham khảo

1. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states). Tra cứu cách tách hàng tại địa điểm, phần có thể bán, phần đã cam kết và phần không được bán; dùng để đối chiếu ý nghĩa con số, không chép nguyên chính sách của nền tảng vào ví dụ.
2. [commercetools — Manage inventory with the Cart](https://docs.commercetools.com/learning-model-your-product-catalog/inventory-modeling/cart-inventory). Tra cứu các cách chọn mốc kiểm tra hoặc giữ tồn và phạm vi nguồn theo dòng giỏ; giúp đặt câu hỏi vì sao thêm giỏ và nhận đơn có mức cam kết khác nhau.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn toàn bộ, hoàn một phần và lựa chọn nhập lại hàng; dùng để phân biệt sự kiện tiền với sự kiện hàng khi nghiệm thu nhánh thiếu/nhận trả.

Các nguồn là tài liệu nền tảng để so sánh mô hình và thuật ngữ, không phải quy định bắt buộc cho G-72. Số tiền, ngưỡng, thời hạn và cách bảo lưu của bài là bộ chính sách giả định đã nêu, cần được chốt riêng cho hệ thống triển khai.
