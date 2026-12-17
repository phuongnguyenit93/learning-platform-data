# Xác định nhóm khách và thời điểm kiểm tra quyền hưởng ưu đãi

> **Trọng tâm bài học:** Xác định đúng đối tượng hưởng, căn cứ nhóm và mốc xét để chuyển một quyền dự kiến trên giỏ thành cam kết có thể đối chiếu theo từng dòng đơn. **Nguyên tắc cốt lõi:** Trước cam kết, thay đổi quyền phải được phản ánh vào bản khách đồng ý; sau cam kết, hạng hiện tại không tự thay giá lịch sử, tăng lượt dùng hoặc làm phát sinh tiền hoàn lặp.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tài khoản hưởng quyền với người nhận và người thanh toán, đồng thời chỉ ra nguồn xác minh nhóm cần dùng.
- Đặc tả khoảng hiệu lực, múi giờ, phiên bản giỏ và mốc chốt cho quyền dự kiến, báo giá bảo đảm hoặc đơn đã chấp nhận.
- Tính khoản giảm, phân bổ theo dòng và quyền hoàn của hàng trả bằng bản giá đã chốt.
- Thiết kế kết quả xử lý khi tranh món cuối hoặc lượt cuối, yêu cầu đặt gửi lại, đổi tài khoản và thanh toán đến muộn.
- Kiểm chứng một chuỗi giỏ–chấp nhận–thu–giao–trả bằng sổ quyết định và tiêu chí Given–When–Then, không trộn các nhánh độc lập.

## 1. Vì sao biết hạng khách vẫn chưa đủ để tính ưu đãi?

Một khách được hiển thị nhãn Gold khi xem giỏ không có nghĩa mọi đơn của họ đều được giảm giá Gold. Quyền còn phụ thuộc chương trình nào áp dụng, dòng hàng nào được nhận giảm, nhóm còn hiệu lực tại mốc nào và kết quả ấy đã được cửa hàng cam kết hay mới chỉ là dự tính. Khách có thể hết hạng trong lúc thanh toán; người mua vãng lai có thể đăng nhập một tài khoản khác; hai cửa sổ có thể cùng cố dùng quyền dành cho đơn đầu tiên.

Bài học này tập trung vào việc xác định **ai được xét quyền, theo nhóm nào, tại thời điểm nào và kết quả đó ràng buộc giỏ hoặc đơn ra sao**. Phạm vi là nghiệp vụ thương mại điện tử: giá từng dòng, quyền dùng ưu đãi, giữ suất hoặc giữ hàng, hủy, trả và hoàn tiền. Không thiết kế thuật toán chấm điểm thành viên hay trình bày lại các kỹ thuật BA chung.

Cần phân biệt bốn câu hỏi:

| Câu hỏi | Ví dụ | Kết quả cần có |
|---|---|---|
| Người nào là đối tượng xét quyền? | Tài khoản đã xác minh đang đặt đơn | Một định danh xét quyền có nguồn tin cậy |
| Người ấy thuộc nhóm nào? | Gold có hiệu lực đến trước 14:00 | Tập nhóm và khoảng hiệu lực, không chỉ một nhãn |
| Nhóm đó tạo quyền gì trong giao dịch này? | Giảm 10% hàng hợp lệ, tối đa 100.000đ | Kết quả điều kiện và số tiền theo dòng |
| Quyền đã ở mức cam kết nào? | Giỏ dự kiến, quyền được giữ, đơn đã chấp nhận | Trạng thái để quyết định được tính lại hay phải bảo toàn |

Một đặc tả tốt phải trả lời được: khách nhìn thấy giá nào trước khi đồng ý, kho phải giữ bao nhiêu, lần gửi lại có làm dùng thêm quyền không, và tiền hoàn dựa trên bản giá nào.

## 2. Định nghĩa nhóm bằng tiêu chí có thể kiểm chứng

### 2.1. Nhóm khách là đầu vào, không phải quyền giảm trực tiếp

Nhóm khách là một tập đối tượng được xác định bằng tiêu chí cụ thể. Tiêu chí có thể dựa trên trạng thái thành viên, quan hệ hợp đồng, lịch sử mua đủ điều kiện hoặc việc được đưa vào một tập phục vụ chương trình. Cùng tên “khách mới” nhưng các cửa hàng có thể dùng định nghĩa khác nhau. Không suy diễn từ nhãn.

| Nhóm thường gặp | Tiêu chí cần chốt | Điều không được mặc định |
|---|---|---|
| Khách vãng lai | Chưa có tài khoản xác thực gắn với giao dịch | Mỗi trình duyệt là một khách mới |
| Thành viên | Tài khoản thỏa điều kiện kích hoạt/xác minh đã công bố | Có tài khoản là đủ cho mọi ưu đãi |
| Khách mới | Chưa có giao dịch đạt mốc được định nghĩa trong phạm vi xét | Chưa có đơn đang hiển thị nghĩa là chưa từng mua |
| Khách quay lại | Đã có giao dịch đủ điều kiện theo quy tắc chương trình | Một đơn đã hủy cũng luôn làm mất quyền khách mới |
| Hạng Silver/Gold | Hạng còn hiệu lực tại mốc xét, nguồn quản lý hạng rõ ràng | Hạng hiện tại luôn được dùng cho đơn cũ |
| Khách tổ chức/đối tác | Quan hệ mua hàng đã được xác nhận và đúng kênh | Địa chỉ email có tên công ty tự chứng minh quan hệ |
| Nhóm chiến dịch | Có tư cách trong tập được công nhận và đúng phiên bản | Link quảng cáo hay mã công khai chứng minh thuộc nhóm |

Tên nhóm chỉ có ý nghĩa khi gắn với định nghĩa. Ví dụ, quy tắc “khách mới là người chưa có đơn đã giao thành công” khác với “chưa có đơn đã được chấp nhận”. Với định nghĩa thứ nhất, hai đơn chưa giao có thể cùng nhìn thấy khách mới; cần thêm cơ chế giới hạn quyền nếu chương trình chỉ cho một lần hưởng.

### 2.2. Mô tả một nhóm như một bản ghi nghiệp vụ

Ví dụ cấu trúc mang tính minh họa, không bắt buộc cách triển khai:

```text
Mã nhóm: GOLD
Đối tượng: tài khoản thành viên đã xác minh
Nguồn xác nhận: hệ thống thành viên của cửa hàng
Hiệu lực: [thời điểm bắt đầu, thời điểm kết thúc)
Thời điểm xác lập dữ kiện: lúc nguồn quyết định hạng
Thời điểm hệ thống bán nhận dữ kiện: có thể đến sau
Phiên bản/định danh quyết định: dùng truy vết
Trạng thái: hợp lệ / hết hiệu lực / chưa xác minh / bị thu hồi
```

Khoảng `[bắt đầu, kết thúc)` nghĩa là gồm mốc bắt đầu, không gồm mốc kết thúc. Nếu quyền Gold hết lúc 14:00:00 thì chính 14:00:00 không còn nằm trong khoảng. Đây là quy ước của ví dụ và phải ghi rõ múi giờ; không coi đó là mặc định của mọi nền tảng.

### 2.3. Nhiều nhóm có thể cùng đúng

Một người có thể đồng thời là thành viên Gold, khách quay lại và nhân viên của đối tác. Đừng ép mọi nhóm vào một cột duy nhất nếu tiêu chí không loại trừ nhau. Ngược lại, trong cùng hệ hạng mà quy tắc chỉ cho một hạng hiệu lực, hai bản hạng chồng nhau phải có cách giải quyết hoặc báo chưa xác định, không tự chọn bản được nhận cuối.

Cần tách hai tầng:

1. **Xác nhận thuộc nhóm:** Gold và đối tác đều đúng.
2. **Giải quyết quyền trong giỏ:** hai ưu đãi có được cộng không, chọn một theo mức lợi, theo ưu tiên hay theo lựa chọn khách?

Đủ điều kiện nhiều nhóm không tự tạo quyền cộng mọi khoản giảm.

## 3. Xác định đúng người được xét quyền

### 3.1. Phân biệt người đặt, người nhận và đối tượng hưởng quyền

Địa chỉ nhận, người trả tiền và tài khoản đặt đơn có thể khác nhau. Với ưu đãi thành viên, ví dụ cửa hàng quy định đối tượng hưởng là **tài khoản đang đặt đơn đã xác minh**, không phải người nhận hàng. Khi khách mua tặng bạn, thay số điện thoại nhận không được tự đổi hạng của người mua.

Đối với đơn mua thay hoặc đơn tổ chức, chính sách có thể chọn một đối tượng khác. Cần ghi rõ quan hệ được phép đại diện và nguồn xác nhận; không đoán từ tên hoặc địa chỉ giao hàng.

| Dữ kiện | Vai trò có thể có | Cách dùng sai cần tránh |
|---|---|---|
| Tài khoản đang đặt | Chủ thể xét quyền thành viên | Dùng phiên đăng nhập đã hết hiệu lực |
| Người nhận hàng | Thực hiện giao nhận | Cho người nhận mượn quyền Gold chỉ vì trùng số điện thoại |
| Người thanh toán | Thực hiện nghĩa vụ tiền | Đổi chủ quyền ưu đãi chỉ vì đổi phương thức trả |
| Mã khách tổ chức | Quyền theo hợp đồng/kênh | Gán giá hợp đồng khi quan hệ mua chưa được xác nhận |
| Mã giỏ vãng lai | Theo dõi giỏ trước đăng nhập | Coi mỗi giỏ là một người độc lập để cấp quyền một lần |

### 3.2. Đăng nhập, đăng xuất và hợp nhất giỏ là mốc phải xét lại

Khi giỏ chuyển từ khách vãng lai sang tài khoản thành viên, dữ kiện xét quyền thay đổi. Cần tính lại trên phiên bản giỏ sau hợp nhất, vì số lượng, hàng đủ điều kiện và mã đã nhập có thể khác. Không cộng kết quả giảm của hai giỏ rồi giữ nguyên.

Ví dụ giỏ vãng lai có A 300.000đ, giỏ đã lưu của thành viên có B 250.000đ. Quy tắc thành viên giảm 5% từ 500.000đ hàng hợp lệ. Hai giỏ riêng chưa đủ ngưỡng; giỏ sau hợp nhất 550.000đ có thể đủ. Ngược lại, hai giỏ riêng cùng áp dụng một quyền một lần không có nghĩa giỏ gộp được hưởng hai lần.

Nếu đăng xuất trước khi chấp nhận đơn và quyền yêu cầu thành viên đang xác thực, quyền dự kiến phải được bỏ hoặc đánh dấu cần đăng nhập lại. Sau khi đơn đã chấp nhận hợp lệ, việc khách đăng xuất khỏi website không phải sự kiện nghiệp vụ làm đổi cam kết của đơn.

### 3.3. Định danh thống nhất không đồng nghĩa tự suy đoán nhiều tài khoản là một người

Nếu chương trình giới hạn trên một người thay vì một tài khoản, yêu cầu phải xác định được định danh xét quyền và mức xác minh được chấp nhận. Không viết chung chung “chống tạo tài khoản trùng” rồi để hệ thống tự suy từ thiết bị, họ tên hoặc địa chỉ chung. Một gia đình có thể dùng cùng địa chỉ; một công ty có nhiều người nhận.

Trong bài này, các ca thành viên xét theo tài khoản đã xác minh. Ca quyền một lần dùng một **mã đối tượng hưởng quyền đã được nguồn nghiệp vụ xác lập**. Nếu chưa có quan hệ đáng tin giữa hai tài khoản thì kết luận chỉ giới hạn ở dữ kiện đã biết, không tuyên bố bảo đảm một lần trên mọi con người thực.

## 4. Tách điều kiện nhóm, điều kiện giỏ và điều kiện sử dụng

Công thức diễn giải:

```text
Được áp dụng vào giao dịch =
  xác định được đúng đối tượng
  VÀ thuộc nhóm đủ điều kiện ở mốc xét
  VÀ chương trình có hiệu lực
  VÀ giỏ/dòng/kênh đáp ứng điều kiện
  VÀ còn quyền sử dụng hoặc còn suất theo chính sách
  VÀ không bị loại bởi quy tắc kết hợp
```

Không nên gộp mọi lần từ chối thành “không thuộc nhóm”. Khách vẫn Gold nhưng mua dòng không được giảm cần một lời giải thích khác với khách hết hạng. Khách đủ nhóm nhưng quyền đơn đầu tiên đang được giữ cho một đơn khác cũng không phải “đã mua trước đây”.

### 4.1. Tập xét ngưỡng và tập nhận giảm có thể khác nhau

Chương trình có thể cho mọi hàng mua đóng góp ngưỡng nhưng chỉ một số hàng nhận giảm. Khi ấy phải mô tả riêng hai tập. Ví dụ trong phần xuyên suốt của bài, để dễ đối chiếu, **hai tập trùng nhau**: chỉ A và B. C không góp ngưỡng và không nhận giảm; phí giao không thuộc nền xét quyền.

Với chương trình khác, nếu quà 0đ hoặc dòng đã hủy được đưa vào nền xét ngưỡng thì quyền có thể bị phát sinh sai. Mỗi điều kiện cần chỉ ra nền tiền, nền số lượng, xử lý thuế và phí trong phạm vi của chính chương trình. Không dùng từ “tổng đơn” thay cho định nghĩa nền.

### 4.2. Nhóm đủ điều kiện không bảo đảm còn tồn hoặc còn suất

Ba tài nguyên có thể độc lập:

- Tồn hàng để thực hiện dòng mua hoặc quà.
- Suất sử dụng ưu đãi của chương trình.
- Lượt hưởng của đối tượng, chẳng hạn một lần cho đơn đầu tiên.

Xác nhận Gold chỉ giải quyết điều kiện nhóm. Nếu món cuối đã được người khác giữ, phải xử lý thiếu hàng. Nếu quà tặng hết, phải áp dụng chính sách thiếu quà. Không xác nhận đơn ở giá giảm rồi âm thầm bỏ quà hoặc đổi số lượng hàng mà khách chưa đồng ý.

## 5. Chọn mốc kiểm tra theo mức độ cam kết

### 5.1. Một giao dịch có nhiều lần đánh giá nhưng không phải lần nào cũng chốt quyền

| Mốc | Mục đích kiểm tra | Mức ràng buộc của kết quả |
|---|---|---|
| Xem sản phẩm/danh sách | Gợi ý quyền có thể có | Chưa giữ giá, suất hay tồn nếu không có quy định riêng |
| Mở giỏ/nhập mã | Tính quyền trên giỏ hiện tại | Dự kiến, cần gắn phiên bản giỏ |
| Đăng nhập/hợp nhất/sửa giỏ | Loại kết quả dự kiến đã cũ | Tính lại trên người và giỏ mới |
| Bắt đầu checkout | Giảm bất ngờ trước khi khách xác nhận | Có thể tạo báo giá có hạn, phải nói rõ |
| Chấp nhận đơn | Chốt điều kiện và cam kết thương mại theo chính sách | Lưu bản quyết định, khoản tiền và quyền theo dòng |
| Nhận kết quả thanh toán | Xác nhận tiền và nhánh thực hiện | Không tự xét lại nhóm nếu quyền đã chốt trước đó |
| Giao hàng/hoàn tất | Ghi nhận thực hiện, có thể phát sinh quyền tích lũy khác | Không dùng để đổi ngược giá đã chấp nhận nếu không có quy tắc |
| Hủy/trả/hoàn | Xác định nghĩa vụ còn lại và quyền hoàn | Theo bản chốt và chính sách điều chỉnh, không theo nhãn hạng hiện tại |

Đặc tả phải chọn một mốc chốt cho từng quyền, không để tùy bước nào được triển khai trước. Nếu giá được bảo đảm trong báo giá có hạn trước chấp nhận đơn, phải nêu thời hạn, điều kiện vô hiệu và cách khách được thông báo.

### 5.2. Ba mô hình chính sách phải phân biệt

**Mô hình A — kiểm tra tại chấp nhận đơn.** Giá ở giỏ là dự kiến; lúc chấp nhận phải kiểm tra lại nhóm và điều kiện. Nếu đổi giá, cần trả kết quả mới để khách đồng ý. Đây là mô hình dùng trong ví dụ chính.

**Mô hình B — giữ quyền bằng báo giá.** Khi phát hành báo giá hợp lệ, cửa hàng hứa giữ quyền trong một khoảng. Chấp nhận đơn đúng hạn với cùng đối tượng và cùng nội dung được hưởng theo báo giá, dù hạng vừa hết trong khoảng bảo đảm. Cần định danh báo giá, hạn dùng, điều kiện nội dung không đổi và cách ngăn dùng hai lần nếu báo giá chỉ cho một đơn.

**Mô hình C — quyền phụ thuộc một mốc sau đó.** Ví dụ quyền nhận điểm chỉ được xác lập sau giao thành công. Phải phân biệt khoản điểm dự kiến với quyền đã có. Không dùng mô hình điểm sau giao để mặc định rằng giá tiền mua hàng cũng có thể đổi sau giao.

Không mô hình nào đúng cho mọi chương trình. Điểm cần tránh là giao diện hứa theo B, bộ tính giá xử lý theo A, còn thanh toán lại thu theo C.

### 5.3. Có thay đổi giá trước cam kết phải có vòng đồng ý mới

Nếu kết quả mới từ 1.130.000đ lên 1.180.000đ, không chấp nhận đơn theo số mới chỉ vì khách từng nhấn đặt ở giá cũ. Kết quả cần nói rõ ưu đãi thay đổi, số phải trả mới và hành động xác nhận lại. Mọi thông tin giữ hàng tạm thời phải cho biết trạng thái, tránh làm khách hiểu đơn đã chấp nhận.

Đổi sang giá thấp hơn cũng phải bảo đảm cùng đối tượng, cùng giỏ và cùng điều kiện. Không lấy việc giảm có lợi làm cớ gắn một đơn không đúng ý định mua.

## 6. Mô hình hóa thời gian, phiên bản và dữ liệu đến muộn

### 6.1. Dùng thời gian của quyết định nghiệp vụ

Trong ví dụ, mọi giờ là giờ Việt Nam UTC+07:00 ngày 18/12/2026. Quy tắc Gold hiệu lực đến trước 14:00:00. Mốc xét là thời điểm cửa hàng thực hiện quyết định chấp nhận đơn, không phải thời gian trên máy khách hoặc lúc trang checkout được mở.

Gửi yêu cầu lúc 13:59:59 không tự chứng minh được Gold nếu việc chấp nhận xảy ra sau 14:00:00 và chính sách dùng mốc chấp nhận. Nếu cửa hàng muốn bảo đảm theo lúc nhận yêu cầu, phải định nghĩa rõ mốc nhận tin cậy, thời hạn xử lý và điều kiện yêu cầu hợp lệ. Không thay mốc ngầm để giải quyết một ca biên.

### 6.2. “Hiệu lực từ” và “nhận được lúc” là hai dữ kiện khác

Một thay đổi hạng có thể hiệu lực lúc 14:00 nhưng hệ thống bán nhận lúc 14:02. Vì vậy cần biết nguồn nào có quyền xác nhận và yêu cầu độ mới tại mốc chốt. Chỉ lưu thời điểm nhận tin không đủ để giải thích vì sao ưu đãi đã được cấp.

Các cách xử lý nghiệp vụ có thể chọn:

| Khả năng xác minh | Kết quả được phép theo chính sách đã chốt |
|---|---|
| Có dữ kiện đủ mới từ nguồn được công nhận | Xét nhóm, ghi nguồn và phiên bản đã dùng |
| Chỉ có bản cũ nhưng còn nằm trong thời hạn tin cậy được quy định | Dùng nếu chính sách cho phép, lưu rõ cơ sở bảo đảm |
| Không xác minh được và không có bảo đảm | Chờ/thử lại hoặc cho khách chọn đặt không dùng ưu đãi |
| Kết quả mâu thuẫn giữa hai nguồn | Đưa vào nhánh chưa xác định hoặc áp dụng quy tắc nguồn ưu tiên đã có |

Không mặc định mọi sự cố xác minh thành “không đủ điều kiện”. “Chưa xác minh được” khác “đã xác nhận không thuộc nhóm”. Nếu cho đặt không ưu đãi, phải được khách đồng ý với giá đó, không coi việc chờ quá lâu là đồng ý.

### 6.3. Kết quả xét quyền phải gắn với phiên bản giao dịch

Bộ dữ kiện tối thiểu để nhận ra kết quả cũ gồm đối tượng hưởng, phiên bản giỏ, định danh/phiên bản quy tắc, mốc xét, dữ kiện nhóm và kết quả. Nếu khách tăng số lượng hoặc đổi tài khoản, kết quả tính cũ không được tái dùng chỉ vì vẫn cùng mã giỏ.

Đối với thay đổi hạng đến muộn sau khi đơn đã chấp nhận, cần phân biệt:

- Thay đổi có hiệu lực cho các giao dịch mới: không tự đổi đơn cũ.
- Phát hiện dữ kiện sai tại mốc chốt: cần một quy trình xử lý ngoại lệ có quyền quyết định và dấu vết; không âm thầm tăng khoản phải thu.
- Quyền tích lũy được sửa do đơn sau đó bị hủy/trả: áp dụng vào việc xét quyền tương lai theo chính sách riêng, không suy ra tiền hoàn của đơn trước bằng giá mới.

## 7. Ví dụ hoàn chỉnh: Gold hết hiệu lực trong lúc checkout

### 7.1. Chính sách và dữ kiện đầy đủ

Cửa hàng có hai quyền không cộng dồn:

| Quyền | Nhóm | Ngưỡng hàng hợp lệ | Mức giảm | Trần giảm |
|---|---|---:|---:|---:|
| GOLD10 | Gold có hiệu lực | Từ 500.000đ | 10% | 100.000đ |
| SILVER5 | Silver có hiệu lực | Từ 500.000đ | 5% | 50.000đ |

Tài khoản KH-18 đã xác minh có Gold trong khoảng kết thúc trước 14:00:00 và được xác nhận có Silver dự phòng từ đúng 14:00:00. Đây là dữ kiện riêng của ví dụ; không giả định mọi người hết Gold đều tự thành Silver. Chỉ A, B được xét ngưỡng và nhận giảm. C, phí giao không thuộc hai tập. Giá dưới đây là số tiền khách phải trả theo chính sách ví dụ, không phát sinh khoản thuế bổ sung. Đơn chỉ có một loại tiền đồng Việt Nam.

Cửa hàng dùng mô hình A: kiểm tra nhóm tại chấp nhận đơn. Trước đó chỉ dự tính. Khi chấp nhận, lưu bản quyền và phân bổ giảm theo giá trị các dòng hợp lệ. Sau chấp nhận, hạng hết không làm đổi giá đơn. Tiền trả hàng đủ điều kiện dựa trên phần đã trả của hàng trả; ca này bảo toàn ưu đãi các dòng khách giữ và không hoàn phí giao. Những chính sách này phải được nêu trước khi người học tính, không tự suy ra từ nhóm Gold.

Giỏ G-18 phiên bản 7 lúc 13:58:

| Dòng | Hàng | Số lượng | Đơn giá trước quyền nhóm | Thành tiền | Hợp lệ |
|---|---|---:|---:|---:|---|
| L1 | A | 2 | 300.000đ | 600.000đ | Có |
| L2 | B | 1 | 400.000đ | 400.000đ | Có |
| L3 | C | 1 | 200.000đ | 200.000đ | Không |

Phí giao là 30.000đ. Không có mã khác, quà, điểm hoặc khoản trả trước. Tồn trước quyết định: A còn khả dụng 2, B còn 1, C còn 3 tại kho phục vụ. B là món cuối.

### 7.2. Nhánh chính: đơn được chấp nhận lúc 13:59:30

Nguồn thành viên xác nhận Gold còn hiệu lực ở mốc này. Quyền GOLD10 đủ ngưỡng vì A+B = 1.000.000đ. Giảm 10% là 100.000đ, bằng trần.

```text
Nền nhận giảm:               600.000 + 400.000 = 1.000.000đ
Giảm GOLD10:                min(1.000.000 × 10%, 100.000) = 100.000đ
Phân bổ L1:                 100.000 × 600.000 / 1.000.000 = 60.000đ
Phân bổ L2:                 100.000 × 400.000 / 1.000.000 = 40.000đ
Tiền hàng sau giảm:         540.000 + 360.000 + 200.000 = 1.100.000đ
Tổng phải trả có phí giao:  1.100.000 + 30.000 = 1.130.000đ
```

| Dòng | Trước giảm | Giảm nhóm | Khách trả cho hàng | Trả từng đơn vị |
|---|---:|---:|---:|---:|
| L1 — 2 A | 600.000đ | 60.000đ | 540.000đ | 270.000đ/A |
| L2 — 1 B | 400.000đ | 40.000đ | 360.000đ | 360.000đ/B |
| L3 — 1 C | 200.000đ | 0đ | 200.000đ | 200.000đ/C |

Khi chấp nhận O-18, cửa hàng giữ A:2, B:1, C:1 và gắn quyền GOLD10 vào đúng bản giá. Khả dụng còn lại A:0, B:0, C:2. Giữ có hạn đến 14:09:30 trong ví dụ. Yêu cầu đặt được gửi lại cùng mã ý định I-18 lúc 14:01 phải dẫn về O-18, không tạo O-19, không giữ thêm và không xét Silver để thay giá của O-18.

Thanh toán thành công được xác nhận lúc 14:03. Vì O-18 đã chấp nhận Gold hợp lệ và giữ còn hiệu lực, hệ thống xác nhận đã nhận 1.130.000đ, tiếp tục thực hiện. Việc Gold hết lúc 14:00 không biến khoản thiếu 50.000đ thành nợ khách.

### 7.3. Nhánh độc lập: chỉ chấp nhận sau khi Gold hết

Thay nhánh chính bằng ca khác: khách vẫn ở giỏ phiên bản 7, nhưng chưa có đơn nào chấp nhận; mốc chấp nhận dự kiến là 14:00:00. Khi kiểm tra lại, nguồn xác nhận Silver và không còn Gold. Quyền dự kiến trở thành SILVER5:

```text
Giảm Silver:                 min(1.000.000 × 5%, 50.000) = 50.000đ
L1 nhận giảm:                30.000đ; còn 570.000đ
L2 nhận giảm:                20.000đ; còn 380.000đ
L3:                         200.000đ
Tổng mới có phí giao:        570.000 + 380.000 + 200.000 + 30.000 = 1.180.000đ
Chênh so với giá dự kiến cũ: 50.000đ
```

Cửa hàng phải báo giá mới, lý do quyền Gold không còn tại mốc chốt và yêu cầu khách xác nhận lại. Chưa được chấp nhận đơn/thu 1.180.000đ chỉ từ lần bấm đồng ý với 1.130.000đ. Nhánh này không cộng vào số tiền hay tồn của O-18 ở nhánh chính.

### 7.4. Trả một phần sau khi đã hết Gold

Quay lại nhánh chính O-18: đơn đã thanh toán và giao đủ. Ngày sau khách được duyệt trả B, hàng trả được tiếp nhận theo quy trình. Quyền hoàn cho B là 360.000đ theo bản phân bổ đã chốt. Cửa hàng không tính lại B ở giá Silver hiện tại rồi hoàn 380.000đ, cũng không hoàn giá trước giảm 400.000đ.

```text
Tổng đã nhận:                    1.130.000đ
Hoàn B sau khi xử lý thành công:   360.000đ
Tiền ròng còn lại:                 770.000đ
Đối chiếu: A 540.000 + C 200.000 + phí giao 30.000 = 770.000đ
```

Trong chính sách đã cho, A và C giữ nguyên giá; phí giao không hoàn. Việc nhận lại B để kiểm tra không tự làm B bán được ngay. Tiền hoàn đã duyệt, lệnh hoàn đang chờ và tiền hoàn thành công là ba trạng thái khác nhau. Gửi lại cùng hồ sơ trả R-18 chỉ cập nhật hoặc trả về kết quả hồ sơ đó, không hoàn thêm 360.000đ.

### 7.5. Sản phẩm mẫu: sổ quyết định đầu-cuối của O-18

Để đặc tả có đầu ra kiểm chứng được, ghép chính sách, phân bổ và các sự kiện thành một sổ thống nhất. Nhánh thành công dưới đây không có giao dịch khác dùng tồn sau khi O-18 đã giữ đủ; hàng mua được giao đủ sau khi thu đủ. Không có lần hoàn trước R-18. Hạn 14:09:30 là hạn chờ xác nhận tiền: khi thu đủ tại CS03, lượng đã giữ chuyển sang chờ thực hiện và không bị giải phóng bởi bộ hạn chờ tiền cũ; đến CS04 mới xuất đúng lượng đó. “Đã nhận tiền”, “đang chờ hoàn” và “hoàn thành” đều chỉ số tiền đã được xác nhận ở trạng thái tương ứng, không suy từ thao tác bấm trên giao diện.

| Mốc | Quyền và bản giao dịch | Tồn hoặc thực hiện | Sổ tiền cần đối chiếu |
|---|---|---|---|
| CS00 — giỏ lúc 13:58 | G-18 v7, KH-18; Gold dự kiến, chưa có quyết định chấp nhận | Chưa giữ; khả dụng A:2, B:1, C:3 | Giá dự kiến 1.130.000đ; chưa thu |
| CS01 — chấp nhận lúc 13:59:30 | ED-18 chốt GOLD10 P3 và O-18/I-18; giảm L1/L2/L3 là 60.000/40.000/0đ | Giữ A:2, B:1, C:1 đến 14:09:30; khả dụng A:0, B:0, C:2 | Nghĩa vụ thu 1.130.000đ; đã thu 0đ |
| CS02 — gửi lại I-18 lúc 14:01 | Trả O-18 với bản Gold cũ; không xét lại theo Silver | Không thêm giữ | Không thêm nghĩa vụ hoặc giao dịch thu |
| CS03 — tiền thành công lúc 14:03 | Đủ tiền cho O-18 trong hạn giữ; không đổi ED-18 | Lượng giữ không đổi chỉ vì nhận tiền | Đã thu 1.130.000đ; không có nợ 50.000đ |
| CS04 — xuất và giao đủ | Cam kết Gold được thực hiện; hồ sơ hiện tại có thể đã là Silver | Xuất A:2, B:1, C:1 và kết thúc đúng lượng giữ; khả dụng A:0, B:0, C:2 | Đã thu 1.130.000đ; chưa hoàn |
| CS05 — R-18 nhận và duyệt trả B | Dùng phân bổ 360.000đ của L2; bảo toàn giá A/C theo chính sách | Nhận B vào khu kiểm tra; B chưa thành khả dụng bán lại | Duyệt hoàn 360.000đ; lệnh HT-18 đang chờ; đã hoàn thành 0đ |
| CS06 — HT-18 thành công, kết quả đến lại | Một hồ sơ R-18 và một nghĩa vụ hoàn, không đổi quyền lần nữa | Không tự tăng khả dụng B khi nhận thông báo tiền | Hoàn thành lũy kế 360.000đ; đang chờ 0đ; tiền ròng 770.000đ |

Trong CS05, lệnh hoàn đang chờ vẫn chiếm đúng phần nghĩa vụ đã gửi xử lý. Không lấy “đã hoàn thành 0đ” để gửi thêm một lệnh 360.000đ. Nếu chưa biết kết quả HT-18 thì tra cứu và đối chiếu chính HT-18; không coi mất phản hồi là bằng chứng thất bại. Nếu lần hoàn thật sự thất bại được xác minh, có thể xử lý lại nghĩa vụ còn mở theo quy trình nhưng tổng thành công không vượt 360.000đ của B và không đồng thời để hai lần chi không được kiểm soát.

**Nhánh biên độc lập — hết giữ rồi mới nhận tiền:** từ CS01, thay cho CS02–CS06, giả sử chưa nhận xác nhận tiền đến 14:09:30. O-18 hết giữ; A:2, B:1, C:1 được giải phóng đúng một lần. Khả dụng trở lại A:2, B:1, C:3 nếu chưa có giao dịch khác. Một đơn khác sau đó giữ B cuối, nên khả dụng B trở về 0. Khi nhận tiền 1.130.000đ của O-18 lúc 14:12, không được lấy lại B đã thuộc cam kết kia hoặc thu thêm 50.000đ. Trong phương án vận hành được chọn riêng cho nhánh này, cửa hàng không thể cung cấp đúng hàng và không có phương án thay thế được khách đồng ý: ghi nhận tiền đến muộn, đóng nghĩa vụ giao theo quy trình hủy và duyệt hoàn toàn bộ 1.130.000đ về nguồn đã thu. Chỉ khi khoản hoàn được xác nhận thành công mới ghi tiền ròng bằng 0đ. Một thông báo tiền hoặc hoàn gửi lại không tạo khoản chi thứ hai. Đây không phải quy tắc buộc mọi cửa hàng phải chọn hủy; là một kết quả hoàn chỉnh cho giả định không thể thực hiện đã nêu, không cộng vào sổ nhánh thành công.

### 7.6. Vì sao chọn bốn ranh giới thiết kế này?

1. **Chốt theo sự kiện chấp nhận, không theo lúc mở trang:** mô hình A cho phép tính lại trước cam kết nhưng tránh định giá lại đơn đã chấp nhận khi hạng thay đổi. ED-18 phải chứng minh Gold đúng ở 13:59:30, không chỉ ghi “Gold” ở hồ sơ hiện tại.
2. **Gắn quyết định với người và giỏ cụ thể:** KH-18, G-18 v7 và I-18 tạo căn cứ nhận ra bản cũ. Đổi số lượng hoặc tài khoản là thay đổi điều kiện, không phải lý do dùng kết quả cũ cho giao dịch mới.
3. **Tách chứng cứ quyền khỏi chứng cứ tồn:** Gold hợp lệ không tạo thêm B. Việc giữ đúng lượng và xử lý hết hạn độc lập ngăn trạng thái có ưu đãi đúng nhưng lời hứa giao hàng sai.
4. **Lưu giảm theo dòng và theo dõi riêng từng nghĩa vụ tiền:** 40.000đ giảm của B giải thích vì sao hoàn 360.000đ, còn 60.000đ của A không bị xét lại. Định danh R-18/HT-18 và trạng thái chờ giúp chống hoàn lặp khi thông báo mất hoặc đến lại.

### 7.7. Bộ tiêu chí Given–When–Then cho sản phẩm mẫu

| Mã | Given — dữ kiện trước hành động | When — hành động hoặc sự kiện | Then — kết quả nghiệm thu |
|---|---|---|---|
| GWT01 | KH-18, G-18 v7; Gold còn hiệu lực; đủ tồn, khách đồng ý 1.130.000đ | Chấp nhận lúc 13:59:30 | Lưu ED-18, giảm 100.000đ đúng phân bổ; một O-18; giữ A:2/B:1/C:1 |
| GWT02 | Đã có O-18 và ED-18 từ GWT01 | Gửi lại I-18 sau 14:00 với cùng nội dung | Trả cùng kết quả hoặc trạng thái hiện tại; không thêm đơn, giữ hay chuyển giá sang Silver |
| GWT03 | Chưa chấp nhận đơn; Gold kết thúc trước 14:00, Silver bắt đầu 14:00 | Xét lúc đúng 14:00:00 | Báo 1.180.000đ, giảm 50.000đ; chưa chấp nhận hoặc thu theo giá mới khi chưa có đồng ý |
| GWT04 | Đã chấp nhận O-18 hợp lệ, giữ còn hạn | Xác nhận thu 1.130.000đ lúc 14:03 | Đánh dấu đủ tiền theo bản Gold, không tạo nợ 50.000đ |
| GWT05 | Chưa chấp nhận, B cuối đã được đơn khác giữ | Cố chấp nhận nguyên giỏ | Không hứa đủ A/B/C; báo thiếu B, tính lại nếu khách đồng ý giỏ bỏ B |
| GWT06 | Nhánh chính đã thu và giao đủ; R-18 được duyệt trả B | Gửi HT-18 và chưa có kết quả cuối | Duyệt 360.000đ, ghi đang chờ; không gửi khoản thứ hai do số hoàn thành còn 0 |
| GWT07 | HT-18 của R-18 đã thành công | Nhận lại cùng kết quả hoàn hoặc cùng yêu cầu trả | Tổng hoàn giữ ở 360.000đ, tiền ròng 770.000đ; không tự cấp Gold hay đưa B vào tồn bán |
| GWT08 | Nhánh biên: giữ O-18 hết, B đã có cam kết khác, không phương án thay thế được đồng ý | Nhận 1.130.000đ muộn và xử lý hủy/hoàn theo phương án đã chọn | Không phục hồi B; một nghĩa vụ hoàn toàn bộ; chỉ ghi ròng 0đ sau khi hoàn thành công |

GWT03, GWT05 và GWT08 là các nhánh thay thế, không nối tiếp vào lịch sử thành công của GWT01/02/04/06/07. Bảng này cùng dữ liệu mục 7.1–7.4 và sổ CS00–CS06 là đầu ra mẫu của bài, không phải tuyên bố đã chạy nghiệm thu một hệ thống bán hàng thật.

## 8. Giữ quyền, giữ hàng và xử lý cạnh tranh

### 8.1. Quyền một lần cần trạng thái riêng

Với ưu đãi một lần cho đối tượng, chỉ hỏi “đã từng dùng chưa?” là chưa đủ khi hai đơn cùng chạy. Mô hình nghiệp vụ tối thiểu có thể gồm:

| Trạng thái quyền | Ý nghĩa | Chuyển tiếp cần quy định |
|---|---|---|
| Chưa dùng | Có thể tham gia xét quyền | Có thể được giữ cho một giao dịch |
| Đang giữ | Một giao dịch có ưu tiên dùng trong khoảng xác định | Tiêu thụ, giải phóng hoặc hết hạn |
| Đã dùng | Đã đạt mốc tiêu thụ được chính sách chọn | Có hoặc không phục hồi khi hủy/trả |
| Chờ xử lý ngoại lệ | Chưa xác minh được kết quả cuối | Không được cấp lặp trong lúc kết quả cũ chưa rõ |

Đây không phải toàn bộ vòng đời nhóm Gold. Gold có thể còn hiệu lực nhưng lượt của một chiến dịch đã dùng; ngược lại, lượt chưa dùng không làm Gold hết hạn trở lại hợp lệ.

### 8.2. Hai yêu cầu cùng tranh quyền hoặc hàng cuối

Giả sử quyền WELCOME chỉ dùng một lần cho mã đối tượng KH-X. Hai giỏ đều đủ điều kiện và gần như đồng thời chấp nhận. Quy tắc phải đảm bảo **tối đa một cam kết sử dụng cùng lượt**. Giỏ còn lại nhận kết quả quyền đang được dùng hoặc đã dùng; nếu giá tăng, khách phải xác nhận giá mới. Không chấp nhận cả hai rồi đến lúc giao mới thu hồi một ưu đãi.

Tương tự với B cuối ở ví dụ Gold: nếu người khác đã giữ B trước khi O-18 chấp nhận, nhóm Gold vẫn đúng nhưng giỏ không còn đủ điều kiện thực hiện nguyên trạng. Cần trả nhánh thiếu B. Nếu khách chọn bỏ B, đó là giỏ mới: A 600.000đ vẫn đạt ngưỡng 500.000đ, Gold giảm 60.000đ trước khi hết hiệu lực, C không giảm; tổng có phí là 540.000 + 200.000 + 30.000 = 770.000đ. Nếu chấp nhận sau 14:00 theo Silver thì A giảm 30.000đ và tổng là 800.000đ. Không giữ kết quả Gold 100.000đ của giỏ trước.

### 8.3. Tính nhất quán ở mức cam kết, không quy định sẵn một công nghệ

Yêu cầu nghiệp vụ là không xuất hiện trạng thái đơn đã chấp nhận ưu đãi nhưng lượt đã thuộc đơn khác, hoặc đã hứa đủ hàng trong khi chưa còn khả năng giữ. Cách phối hợp kỹ thuật có thể khác nhau, nhưng phải chỉ ra kết quả khi một bước thất bại:

1. Chưa chấp nhận đơn: giải phóng giữ tạm không còn cần, đưa khách về kết quả có thể quyết định.
2. Đã chấp nhận nhưng chưa chắc bước sau: biểu thị trạng thái đang xử lý, không tạo ý định đặt mới do thử lại.
3. Không biết kết quả của lần trước: tra cứu cùng định danh giao dịch, không mặc định thất bại rồi cấp quyền lần nữa.
4. Thực sự thất bại và được hủy: giải phóng tồn/lượt theo đúng chính sách, ghi sự kiện đối soát.

## 9. Thanh toán muộn, hủy và trả không được xét quyền tùy tiện

### 9.1. Thanh toán đến sau hạn giữ

Một nhánh độc lập của O-18: đến 14:09:30 chưa nhận xác nhận tiền, giữ hết hạn và B được giải phóng. Lúc 14:12 nhận thông báo đã thanh toán. Không được tự phục hồi B nếu một khách khác đã giữ món cuối. Cũng không tự đổi giá từ Gold sang Silver và coi phần tiền đã trả là thiếu.

Cần có kết quả nghiệp vụ được định nghĩa: kiểm tra khả năng tiếp tục thực hiện cam kết cũ; nếu không thể, xử lý thiếu hàng, thay phương án có khách đồng ý hoặc hoàn theo chính sách. Trong thời gian chờ, đơn và tiền phải có trạng thái rõ ràng. Một thông báo tiền đến muộn không chứng minh lại được hàng hay lượt ưu đãi.

### 9.2. Hủy đơn không tự làm khách trở lại “mới”

Phải định nghĩa cả hai chiều:

- Đơn đạt mốc nào làm một người không còn là khách mới?
- Hủy trước hoặc sau mốc nào có phục hồi lượt ưu đãi không?

Ví dụ chính sách có thể phục hồi lượt đang giữ khi hủy trước chấp nhận, nhưng không tự phục hồi lượt đã tiêu thụ sau giao. Chính sách khác có thể cho phục hồi với hủy do cửa hàng. Cần chỉ rõ nguyên nhân và trạng thái, không viết “hủy đơn thì hoàn quyền” cho mọi trường hợp.

Nếu một đơn hủy được phục hồi quyền nhưng tồn hoặc thanh toán chưa xử lý xong, trạng thái phục hồi phải tránh cho một thông báo hủy lặp cấp thêm nhiều lượt. Lượt phục hồi quay về cùng đối tượng và cùng chương trình, không sinh một quyền mới không truy vết.

### 9.3. Trả một phần cần sổ tiền gốc và chính sách điều chỉnh

Ở O-18, bảo toàn giá các dòng còn giữ là một lựa chọn chính sách đã nêu. Một chương trình khác có thể yêu cầu tính lại ngưỡng trên phần hàng giữ, nhưng phải công bố cơ sở, cách phân bổ điều chỉnh và giới hạn khấu trừ. Không được lấy nhãn thành viên hiện tại thay cho chính sách trả hàng.

Bản đặc tả phải tách:

| Thành phần | Câu hỏi |
|---|---|
| Giá gốc đã chấp nhận | Dòng nào được giảm bao nhiêu, đã thực trả bao nhiêu? |
| Điều chỉnh do trả | Có mất ngưỡng hay mất quyền theo chính sách bản chốt không? |
| Số được duyệt hoàn | Phần tiền còn được hoàn sau các điều chỉnh hợp lệ là bao nhiêu? |
| Số đang chờ/đã hoàn | Còn nghĩa vụ nào chưa hoàn thành, có yêu cầu trùng không? |
| Quyền tương lai | Lịch sử mua/hạng/lượt sau trả thay đổi thế nào? |

Sửa quyền tương lai không phải đồng nghĩa sửa giá quá khứ. Một lần trả B của O-18 không được vừa hoàn 360.000đ vừa ngầm tạo thêm quyền sử dụng Gold đã hết hiệu lực.

## 10. Sổ quyết định và cách giải thích cho khách

### 10.1. Lưu đủ căn cứ để tái hiện, không chỉ lưu nhãn nhóm

Một bản quyết định có thể mô tả như sau:

```text
Quyết định: ED-18
Đơn/ý định: O-18 / I-18
Đối tượng hưởng: KH-18, trạng thái xác minh đủ điều kiện
Giỏ: G-18, phiên bản 7
Mốc xét: 18/12/2026 13:59:30 UTC+07:00
Nguồn nhóm: hệ thống thành viên; quyết định nhóm M-927
Nhóm được xác nhận ở mốc xét: GOLD
Quy tắc áp dụng: GOLD10, phiên bản P3
Nền xét ngưỡng: L1 600.000đ + L2 400.000đ
Kết quả: đủ điều kiện; giảm 100.000đ
Phân bổ: L1 60.000đ, L2 40.000đ, L3 0đ
Mốc chốt: chấp nhận O-18
Giữ hàng: A:2, B:1, C:1; hạn 14:09:30
Lượt chiến dịch: không giới hạn một lần trong ví dụ GOLD10
Chính sách trả: bảo toàn giá dòng giữ, không hoàn phí giao trong ca đã cho
```

Không cần sao chép toàn bộ hồ sơ thành viên vào đơn. Chỉ giữ các căn cứ cần thiết để giải thích và đối soát quyền, kèm tham chiếu đến quyết định có thẩm quyền. Chi tiết kỹ thuật lưu trữ và thời hạn lưu phải theo yêu cầu của hệ thống, không phát minh trong bài này.

### 10.2. Trạng thái giải thích phải phân biệt nguyên nhân

| Kết quả | Thông tin cần thể hiện |
|---|---|
| Dự kiến đủ | Quyền đang dự tính và mốc sẽ kiểm tra lại |
| Không thuộc nhóm | Nhóm yêu cầu và điều kiện chưa đáp ứng trong phạm vi cho phép giải thích |
| Nhóm hết hiệu lực | Mốc hết và thời điểm xét có liên quan |
| Chưa xác minh | Chưa thể kết luận, lựa chọn chờ hoặc mua theo giá khác nếu được phép |
| Không đạt ngưỡng | Nền tiền đang được xét và mức còn thiếu |
| Quyền đang giữ ở đơn khác | Tham chiếu giao dịch phù hợp, không tự công bố thông tin người khác |
| Hết suất/thiếu hàng | Nguyên nhân tài nguyên, không đánh đồng với nhóm |
| Đơn đã chốt | Khoản giảm và tiền phải trả theo quyết định đã lưu |

Các thông báo phải nhất quán giữa giỏ, xác nhận đơn và kênh hỗ trợ. Nếu hỗ trợ chỉ nhìn hạng hiện tại Silver trong khi đơn lưu Gold hợp lệ, họ phải truy được lý do giá cũ đúng, thay vì sửa đơn theo hồ sơ hiện tại.

## 11. Luồng quyết định và các tiêu chí nghiệm thu

### 11.1. Luồng minh họa cho mô hình chốt tại chấp nhận đơn

```mermaid
flowchart TD
    A["Nhận ý định đặt và phiên bản giỏ"] --> B{"Ý định đã có kết quả?"}
    B -- "Có" --> C["Trả lại đơn hoặc trạng thái cũ"]
    B -- "Chưa" --> D["Xác định đối tượng và lấy dữ kiện nhóm"]
    D --> E{"Dữ kiện đủ tin cậy ở mốc chốt?"}
    E -- "Chưa" --> F["Chờ hoặc mời khách chọn phương án khác"]
    E -- "Có" --> G["Xét nhóm, điều kiện giỏ và kết hợp quyền"]
    G --> H{"Giá và nội dung còn đúng bản khách đồng ý?"}
    H -- "Không" --> I["Báo kết quả mới và yêu cầu xác nhận lại"]
    H -- "Có" --> J["Kiểm tra khả năng cam kết tồn và lượt quyền"]
    J --> K{"Cam kết đồng thời hợp lệ?"}
    K -- "Không" --> L["Xử lý thiếu hàng hoặc xung đột quyền"]
    K -- "Có" --> M["Chấp nhận đơn, lưu quyết định và phân bổ"]
    M --> N["Theo dõi tiền và thực hiện theo bản chốt"]
```

Sơ đồ không có nghĩa mọi quyền đều phải giảm giá: nhóm có thể hợp lệ nhưng không có quyền nào phù hợp giỏ. Nếu khách đã đồng ý với giá không giảm, đơn vẫn có thể được chấp nhận theo kết quả đó. Sơ đồ cũng không quy định cách khóa hoặc công nghệ xử lý đồng thời; các tiêu chí dưới đây quy định kết quả quan sát được.

### 11.2. Ma trận nghiệm thu

Các ca dùng chính sách của bài hoặc dữ kiện riêng ghi ở từng dòng; ca thay thế không cộng dồn tiền hay tồn với nhánh khác.

| Mã | Bối cảnh và hành động | Kết quả cần quan sát |
|---|---|---|
| AC01 | KH-18 chấp nhận giỏ phiên bản 7 lúc 13:59:30 | GOLD10 giảm 100.000đ; tổng 1.130.000đ; lưu căn cứ nhóm |
| AC02 | Chưa có đơn, kiểm tra chấp nhận lúc đúng 14:00:00 | Gold hết; Silver dự kiến giảm 50.000đ; phải xin xác nhận 1.180.000đ |
| AC03 | Mở checkout trước 14:00 nhưng chấp nhận sau 14:00 | Không coi lúc mở trang là mốc bảo đảm Gold trong mô hình A |
| AC04 | Đã chấp nhận O-18, nhận tiền lúc 14:03 | Nhận đúng 1.130.000đ, không phát sinh nợ 50.000đ vì hết Gold |
| AC05 | Gửi lại I-18 sau 14:00 | Trả về O-18/kết quả cũ; không thêm đơn, giữ tồn hoặc đổi quyền |
| AC06 | Cùng mã I-18 nhưng payload đổi số lượng hoặc tài khoản | Không coi nội dung mới là retry hợp lệ; yêu cầu ý định/phiên bản phù hợp |
| AC07 | Khách đổi từ tài khoản Gold sang tài khoản không có Gold trước chấp nhận | Bỏ kết quả Gold cũ, tính lại và cho khách đồng ý giá mới |
| AC08 | Đổi người nhận nhưng tài khoản hưởng quyền không đổi | Không đổi nhóm chỉ vì người nhận thay đổi |
| AC09 | Gộp hai giỏ 300.000đ và 250.000đ theo điều kiện mục 3 | Tính một lần trên giỏ sau gộp 550.000đ, không cộng hai lượt |
| AC10 | Gold hợp lệ nhưng toàn giỏ chỉ có hàng bị loại | Không giảm GOLD10; lý do là phạm vi hàng, không phải mất hạng |
| AC11 | Nguồn thành viên không trả lời, không có bản đủ độ mới | “Chưa xác minh”, không tự coi đủ/không đủ; không thu giá cao hơn khi chưa đồng ý |
| AC12 | Thay đổi hạng nhận muộn nhưng hiệu lực trước mốc chốt | Dùng quy tắc nguồn/độ mới đã định nghĩa; có dấu vết để xử lý sai lệch |
| AC13 | Hai nhóm hợp lệ, hai chương trình cấm cộng | Chọn đúng cơ chế ưu tiên đã công bố; không giảm hai lần |
| AC14 | Hai đơn cùng tranh một lượt WELCOME | Tối đa một đơn cam kết lượt; đơn còn lại được kết quả rõ ràng |
| AC15 | B cuối bị giỏ khác giữ trước chấp nhận | Không chấp nhận đủ A/B/C; nhóm Gold vẫn có thể đúng, xử lý thiếu B |
| AC16 | B bị bỏ, chấp nhận trước 14:00 theo dữ kiện mục 8 | Tính lại giảm 60.000đ trên A, tổng có phí 770.000đ |
| AC17 | B bị bỏ, chấp nhận từ 14:00 theo Silver | Tính lại giảm 30.000đ trên A, tổng có phí 800.000đ |
| AC18 | Giữ O-18 hết hạn, thanh toán đến muộn sau khi B đã được giữ cho đơn khác | Không tự khôi phục tồn hoặc tăng tiền; có nhánh xử lý cam kết và tiền |
| AC19 | Trả B của O-18 theo chính sách nhánh chính | Quyền hoàn 360.000đ; sau hoàn thành tiền ròng 770.000đ |
| AC20 | Gửi lại hồ sơ trả R-18 hoặc thông báo hoàn thành hoàn | Không tăng khoản hoàn hay điều chỉnh quyền tương lai thêm lần nữa |
| AC21 | O-18 hiện có khách Silver trong hồ sơ | Đơn vẫn giải thích được Gold tại mốc chấp nhận, không tính lại giá |
| AC22 | Lượt ưu đãi chỉ đang giữ, đơn hủy trước mốc tiêu thụ theo chính sách được phục hồi | Giải phóng đúng một lượt, không cấp thêm lượt do thông báo hủy lặp |
| AC23 | Khách đăng xuất sau khi O-18 được chấp nhận | Không đổi cam kết O-18; vẫn bảo vệ quyền xem đơn theo quy tắc truy cập riêng |
| AC24 | Có báo giá mô hình B còn hạn, đúng người/giỏ và điều kiện bảo đảm | Xử lý theo báo giá đã cam kết, không áp quy tắc A trái lời hứa |

Đối với AC06, “không coi là retry hợp lệ” có thể thể hiện bằng thông báo xung đột, yêu cầu tạo ý định mới hoặc quay về giỏ để xác nhận lại. Điều cần chốt là không âm thầm nhận nội dung khác dưới cùng kết quả cũ.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong e-commerce | Cách sửa yêu cầu |
|---|---|---|
| Chỉ lưu chuỗi “Gold” | Không biết Gold có hiệu lực lúc nào, từ nguồn nào | Lưu mốc xét, khoảng hiệu lực, nguồn và quyết định dùng |
| Kiểm tra duy nhất khi đăng nhập | Quyền còn trên giỏ sau hết hạng hoặc đổi hàng | Xác định sự kiện xét lại và mốc chốt |
| Dùng người nhận làm chủ quyền thành viên | Đổi địa chỉ làm đổi giá bất ngờ | Chọn đối tượng hưởng và quan hệ đại diện rõ ràng |
| Hiểu không gọi được nguồn là không đủ nhóm | Khách mất quyền do lỗi xác minh | Tách chưa xác minh với kết luận không đủ, có lựa chọn được đồng ý |
| Lấy nhãn hiện tại để tính hoàn đơn cũ | Hoàn 380.000đ thay vì 360.000đ trong O-18 | Dùng bản giá và phân bổ đã chốt, chính sách trả tương ứng |
| Cho mọi hàng góp “tổng đơn” | C hoặc phí giao làm đạt ngưỡng sai | Định nghĩa tập xét ngưỡng và tập nhận giảm |
| Cộng giảm từ hai giỏ trước gộp | Hai lượt hoặc vượt trần | Tính lại trên giỏ hợp nhất với đúng đối tượng |
| Coi gửi lại là lần mua mới | Tạo đơn, giữ hàng, dùng lượt hai lần | Gắn ý định đặt và kết quả ổn định, kiểm tra nội dung nhất quán |
| Chỉ kiểm tra “chưa dùng” mà không giữ lượt | Hai đơn cùng được ưu đãi một lần | Quy định tối đa một cam kết và trạng thái đang giữ |
| Kiểm tra lại nhóm ở mọi sự kiện sau chấp nhận | Giá đơn thay đổi khi trả tiền hoặc giao hàng | Chốt rõ ranh giới bảo toàn và ngoại lệ có quy trình |
| Cứ hủy là phục hồi khách mới | Có thể nhận lại quyền nhiều lần trái chính sách | Tách lịch sử phân nhóm, lượt đang giữ, lượt tiêu thụ và lý do phục hồi |
| Coi nhóm hợp lệ là đủ hàng | Hứa món cuối cho nhiều khách | Xét riêng tồn, suất chương trình và lượt đối tượng |
| Thu giá mới từ lần bấm ở giá cũ | Khách bị thu thêm ngoài bản đã đồng ý | Vòng báo giá và đồng ý mới khi thay đổi trọng yếu |
| Xem yêu cầu hoàn là tiền đã hoàn | Đối soát sai, có thể hoàn lặp | Tách duyệt, đang chờ và hoàn thành, gắn cùng hồ sơ |

## Bài thực hành

### Bài 1. Chọn đúng đối tượng và mốc xét

Một cửa hàng quy định quyền MEMBER5 dành cho tài khoản thành viên đã xác minh còn hiệu lực tại chấp nhận đơn. Người đặt là tài khoản T1, người nhận là T2. T1 hợp lệ đến trước 18:00; T2 không phải thành viên. Giỏ hiển thị giá dự kiến lúc 17:55, chưa có báo giá bảo đảm.

1. Quyền xét theo T1 hay T2? Việc đổi số điện thoại nhận sang T3 có tự đổi quyền không?
2. Đơn được chấp nhận lúc 17:59:59 thì dùng kết quả nào?
3. Nếu chưa chấp nhận đến 18:00:00 thì phải xử lý gì trước khi thu giá không có MEMBER5?
4. Nếu đơn đã chấp nhận hợp lệ lúc 17:59:59 và trả tiền lúc 18:02, có tự bỏ giảm không?

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

1. Xét T1 theo định nghĩa đối tượng hưởng. T2/T3 là người nhận, thay thông tin nhận không tự đổi nhóm; vẫn có thể cần kiểm tra quy tắc giao nhận riêng.
2. Nếu các điều kiện còn lại thỏa, T1 còn hiệu lực trước 18:00 nên quyền được xét tại 17:59:59 và chốt cùng đơn.
3. Tại 18:00:00 đã hết hiệu lực theo khoảng thời gian đã nêu. Tính lại, báo quyền thay đổi và số phải trả mới, xin đồng ý trước khi chấp nhận/thu theo giá mới. Lúc xem giỏ không bảo đảm quyền.
4. Không bỏ chỉ vì trả tiền sau. Mốc chốt là chấp nhận đơn; theo dõi hạn giữ/khả năng thực hiện riêng, không xét lại hạng tùy tiện.

</details>

### Bài 2. Tính giảm theo dòng và tiền hoàn

Khách K thuộc nhóm Plus tại mốc chấp nhận. Quyền Plus giảm 8% hàng hợp lệ từ 600.000đ, tối đa 80.000đ, không cộng quyền khác. Đơn gồm D: 2 × 250.000đ, E: 1 × 500.000đ, F: 1 × 150.000đ. Chỉ D, E góp ngưỡng và nhận giảm; phí giao 25.000đ. Mọi giá là số phải trả trước quyền này, không có khoản thu thêm khác. Giảm phân bổ theo tỷ trọng giá trị hàng hợp lệ; mỗi đơn vị D giống nhau. Đơn đã trả đủ. Chính sách bài tập bảo toàn giá hàng giữ, không hoàn phí giao.

1. Tính nền hợp lệ, khoản giảm và tổng phải trả.
2. Phân bổ giảm và tiền thực trả cho D/E/F; tính giá thực trả một D.
3. Sau đó K mất nhóm Plus; khách được duyệt trả một D. Tính tiền được hoàn và tiền ròng còn lại sau hoàn thành.
4. Thông báo hoàn thành được gửi hai lần có làm tiền ròng thay đổi thêm không? Giải thích dữ kiện cần đối chiếu.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

1. Nền D+E = 500.000 + 500.000 = 1.000.000đ, đạt ngưỡng. Giảm min(80.000, 80.000) = 80.000đ. Tổng = 1.150.000 − 80.000 + 25.000 = 1.095.000đ.
2. D giảm 40.000đ còn 460.000đ, mỗi D 230.000đ. E giảm 40.000đ còn 460.000đ. F không giảm, 150.000đ. Tổng tiền hàng 1.070.000đ, cộng phí 25.000đ đúng 1.095.000đ.
3. D được trả có phần thực trả 230.000đ. Hoàn theo bản chốt, không theo nhóm hiện tại. Tiền ròng = 1.095.000 − 230.000 = 865.000đ; đối chiếu một D giữ 230.000 + E 460.000 + F 150.000 + phí 25.000 = 865.000đ.
4. Không. Hai thông báo cùng lần hoàn/hồ sơ không tạo lần hoàn mới. Cần nhận ra định danh lần hoàn, trạng thái, số đã hoàn và giới hạn phần còn có thể hoàn; quyền được duyệt khác với hoàn thành.

</details>

### Bài 3. Hai cửa sổ cùng dùng quyền một lần

Quyền NEW60 chỉ dùng một lần cho mã đối tượng KH-N đã được nguồn nghiệp vụ xác lập, giảm cố định 60.000đ cho hàng đủ điều kiện từ 500.000đ. Lượt được giữ tại chấp nhận đơn và tiêu thụ khi thanh toán thành công; hủy do hết hạn trước thanh toán giải phóng lượt một lần. Mỗi đơn không dùng quyền có tiền hàng 600.000đ, phí giao 20.000đ; đủ tồn cho cả hai để bài tập chỉ tập trung vào quyền. Khách mở hai giỏ G1/G2, cùng nhìn thấy giá 560.000đ. Hai yêu cầu chấp nhận đến gần như đồng thời.

1. Những kết quả nào được phép với lượt NEW60? Có thể chấp nhận cả hai ở giá 560.000đ không?
2. Giả sử O1 giữ được lượt, G2 chưa được chấp nhận. Muốn đặt G2 không dùng NEW60 cần khách đồng ý số tiền nào?
3. Khách gửi lại ý định của O1 sau khi giao diện bị mất phản hồi. Cần trả về gì và không được phát sinh gì?
4. O1 hết hạn trước thanh toán, sau đó có thông báo thanh toán muộn; trong lúc đó một giao dịch khác đã giữ lại lượt. Mô tả điểm cần kiểm tra và cách tránh cấp quyền lặp. Không cần chọn một phương án vận hành duy nhất.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

1. Tối đa một đơn cam kết cùng lượt; một giỏ giữ được, giỏ kia nhận trạng thái lượt đang được dùng hoặc kết quả chưa xác định để chờ. Không được chấp nhận cả hai ở giá có giảm chỉ vì cả hai từng thấy “chưa dùng”.
2. Giá không giảm là 600.000 + 20.000 = 620.000đ. G2 cần được báo mất quyền trong giao dịch này và xác nhận 620.000đ; không tự dùng lần bấm ở giá 560.000đ để thu 620.000đ.
3. Trả O1 hoặc trạng thái hiện tại của đúng ý định. Không thêm đơn, thêm giữ lượt, giữ tồn hay tiêu thụ quyền lần nữa. Nếu nội dung thay đổi, không giả làm retry cùng payload.
4. Phải nhận ra O1 đã hết hạn, tiền đến muộn là sự kiện của O1, lượt đã có cam kết mới. Không tự lấy lại lượt của đơn khác hay tạo thêm lượt. Kiểm tra khả năng thực hiện theo cam kết cũ và trạng thái tiền, đưa vào nhánh xử lý ngoại lệ/hoàn hoặc phương án mới có đồng ý theo chính sách. Sự kiện hết hạn, giải phóng, nhận tiền và tiêu thụ phải truy vết và chống xử lý lặp; không coi “tiền đến” là bằng chứng quyền vẫn được giữ.

</details>

### Bài 4. Thiết kế bản chốt khi cùng tranh lượt cuối và món cuối

Ngày 20/12/2026, mọi giờ UTC+07:00. Hai giỏ V1/V2 của cùng mã đối tượng đã xác minh KH-V có cùng nội dung: M:2 × 300.000đ, N:1 × 400.000đ, Q:1 × 100.000đ, phí giao 20.000đ. Chỉ M/N góp ngưỡng và nhận giảm. Không có thuế bổ sung, quyền khác hay khoản thu trước; các giá đã cho là số tiền dùng cho bài toán. Tồn khả dụng đầu ca M:4, N:1, Q:2; hai giỏ chưa giữ gì.

Chính sách đã chốt:

- VIP15 dành cho nhóm VIP, giảm 15% trên M/N từ 800.000đ, trần 120.000đ; VIP hiệu lực đến trước 10:00:00. Quyền này có đúng một lượt của KH-V; giữ lượt và hàng tại chấp nhận, tiêu thụ lượt khi tiền thành công. Đơn hết hạn trước trả tiền giải phóng lượt và lượng giữ một lần.
- MEMBER5 dành cho nhóm Member từ đúng 10:00:00, giảm 5% M/N từ 800.000đ, trần 60.000đ, không giới hạn một lượt trong ca. Hai quyền không cộng. Không có báo giá bảo đảm trước chấp nhận.
- Giảm phân bổ theo tỷ trọng trước giảm trên M/N, các đơn vị M giống nhau. Sau chấp nhận bảo toàn bản giá; trả một phần bảo toàn giá hàng giữ và không hoàn phí giao. Lượng giữ chờ tiền có hạn 5 phút từ chấp nhận; khi thu đủ trong hạn thì chuyển sang chờ thực hiện, không bị giải phóng bởi hạn chờ tiền cũ.

Giả sử V1 được chấp nhận hợp lệ thành O-V1 lúc 09:59:59, khách đồng ý số phải trả theo VIP15; V2 còn chưa chấp nhận. O-V1 nhận xác nhận trả đủ lúc 10:02, sau đó giao đủ. Một hồ sơ R-M được duyệt trả đúng một M; không có hồ sơ trả hoặc hoàn nào trước đó. Không có giao dịch khác sử dụng phần tồn ngoài điều đã mô tả.

1. Tính giá, giảm theo dòng và thực trả mỗi M của O-V1. Trong ca độc lập **chưa đơn nào chấp nhận trước 10:00**, tính giá MEMBER5 của cùng giỏ và chênh lệch cần khách xác nhận.
2. Đặc tả kết quả cho V2 và lần gửi lại O-V1 cùng ý định. Tách nhánh ngoại lệ độc lập khi O-V1 hết giữ chưa trả, một đơn khác đã giữ N rồi tiền O-V1 mới đến; nêu điều không được tự động làm.
3. Tính hoàn R-M, số ròng sau hoàn thành và giới hạn trong lúc lệnh hoàn đang chờ. Giải thích tác động của nhóm Member hiện tại và kết quả hoàn gửi hai lần.
4. Viết tối thiểu sáu tiêu chí Given–When–Then phủ mốc nhóm, lời hứa tồn/lượt, giá phải đồng ý, gửi lại, trả một phần và thanh toán muộn. Mỗi tiêu chí phải có số hoặc trạng thái có thể đối chiếu.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

1. Nền M/N = 600.000 + 400.000 = 1.000.000đ. VIP15 giảm min(150.000, 120.000) = 120.000đ. M nhận giảm 72.000đ còn 528.000đ, tức 264.000đ/M; N giảm 48.000đ còn 352.000đ; Q giữ 100.000đ. Tổng thu = 528.000 + 352.000 + 100.000 + 20.000 = **1.000.000đ**. Trong nhánh độc lập MEMBER5 giảm 50.000đ: M giảm 30.000đ còn 570.000đ, tức 285.000đ/M; N giảm 20.000đ còn 380.000đ. Tổng 1.070.000đ, cao hơn 70.000đ. Không dùng lần đồng ý 1.000.000đ để thu 1.070.000đ.
2. O-V1 giữ M:2, N:1, Q:1 và một lượt VIP15; khả dụng còn M:2, N:0, Q:1. V2 không thể được chấp nhận nguyên trạng dù xét nhóm nào vì N không còn; trước 10:00 còn có xung đột cùng lượt VIP15. Phải trả rõ nguyên nhân và các lựa chọn được phép, không tự bỏ N hoặc tăng giá. Gửi lại cùng ý định/nội dung của O-V1 trả đúng O-V1/trạng thái của nó, không thêm giữ. Ở nhánh hết hạn, 10:04:59 là mốc hết giữ theo giả định; giải phóng một lần. Tiền đến sau khi N có cam kết khác không tự giành lại N, cấp thêm lượt VIP15, chuyển giá đơn sang Member hoặc thu thêm 70.000đ. Phải xác minh trạng thái tiền/quyền/tồn và xử lý tiếp tục/đổi phương án có đồng ý hoặc hủy/hoàn theo chính sách. Nhánh này thay nhánh thanh toán 10:02, không cộng tồn hay tiền vào nhánh chính.
3. Hoàn đúng **264.000đ** của một M. Sau hoàn thành, tiền ròng 1.000.000 − 264.000 = **736.000đ**, bằng M giữ 264.000 + N 352.000 + Q 100.000 + phí 20.000. Khi lệnh đang chờ, đã hoàn thành có thể vẫn 0 nhưng 264.000đ đó đã được gửi xử lý cho cùng nghĩa vụ; không gửi thêm lệnh đầy đủ chỉ vì chưa thấy thành công. Cần nhận diện một đơn vị M, R-M, lần hoàn, số chờ và số thành công; nếu có yêu cầu khác nhắm cùng đơn vị thì không được duyệt vượt phần còn lại của nó. Member hiện tại không thay phân bổ VIP15 cũ. Hai lần báo cùng kết quả chỉ ghi một khoản hoàn; không tính hoàn 285.000đ/M theo giá mới và không phục hồi VIP đã hết hiệu lực.
4. Một bộ tiêu chí mẫu đáp ứng yêu cầu thiết kế:

| Mã | Given | When | Then |
|---|---|---|---|
| V-G1 | KH-V, V1 nguyên trạng, đủ tồn và lượt, chưa 10:00, đồng ý 1.000.000đ | Chấp nhận 09:59:59 | O-V1 chốt VIP15 giảm 120.000đ, giữ M:2/N:1/Q:1 và một lượt |
| V-G2 | Chưa có đơn, cùng giỏ, đúng 10:00, nguồn xác nhận Member | Xét quyền trước chấp nhận | MEMBER5 giảm 50.000đ, giá 1.070.000đ; cần đồng ý mới so với giá VIP |
| V-G3 | O-V1 đã giữ N cuối, V2 chưa chấp nhận | V2 cố đặt nguyên giỏ | Không chấp nhận đủ N, không âm tồn; nếu trước 10:00 thì cùng lượt VIP cũng không được cam kết lần hai |
| V-G4 | O-V1 đã chấp nhận hợp lệ theo VIP | Gửi lại ý định cùng nội dung hoặc nhận tiền lúc 10:02 | Vẫn một O-V1, không giữ lặp; đủ tiền ở 1.000.000đ dù hồ sơ đã là Member |
| V-G5 | Đã giao đủ; R-M duyệt trả một M, chưa có hoàn trước | Gửi hoàn rồi nhận thành công hai lần | Một nghĩa vụ 264.000đ; tổng hoàn thành 264.000đ, tiền ròng 736.000đ |
| V-G6 | Nhánh độc lập: O-V1 hết giữ 10:04:59, N đã thuộc đơn khác | Tiền O-V1 được xác nhận muộn | Không lấy lại N hay tăng giá; ghi trạng thái ngoại lệ và phương án có căn cứ, chưa tự báo đã hoàn |

Các tiêu chí có thể tách nhỏ hơn, nhưng không được thay số hoặc nối hai nhánh độc lập vào cùng một sổ tiền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao nhãn “Gold” trên hồ sơ hiện tại không đủ để giải thích khoản giảm của một đơn cũ?
2. Điều gì phân biệt “không thuộc nhóm” với “chưa xác minh được nhóm”, và vì sao không nên dùng chung một kết quả từ chối?
3. Nếu tập hàng xét ngưỡng khác tập nhận giảm, cần lưu và kiểm tra hai tập thế nào?
4. Khi nào báo giá có hạn có thể bảo đảm quyền dù hạng đã hết, và vì sao không được tự áp cách đó cho mô hình chốt tại chấp nhận?
5. Vì sao hủy một đơn có thể giải phóng lượt nhưng không làm mọi tài khoản liên quan tự trở thành khách mới?
6. Một khoản hoàn đã duyệt, đang chờ phản hồi có cho phép lấy số “đã hoàn thành 0đ” để gửi lại khoản chi mới không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Nhãn hiện tại không chứng minh đối tượng, khoảng hiệu lực và phiên bản quy tắc ở mốc chốt. Cần bản quyết định của giao dịch, phân bổ từng dòng và nguồn xác nhận; thay đổi nhóm sau chấp nhận không tự viết lại lịch sử giá.
2. Không thuộc nhóm là kết luận trên dữ kiện đủ tin cậy; chưa xác minh là thiếu căn cứ kết luận. Gộp hai trạng thái làm mất quyền do sự cố hoặc che giấu việc cửa hàng chưa thể cam kết; phải có nhánh chờ hay phương án giá khác được đồng ý.
3. Lưu định nghĩa nền tiền/số lượng và các dòng đóng góp của từng tập trên bản giao dịch. Kiểm tra đạt ngưỡng trên tập xét, rồi phân bổ chỉ trên tập nhận; hàng bị loại hoặc phí không tự được thêm vào một tập chỉ vì nằm trong tổng thanh toán.
4. Chỉ khi chính sách thực sự hứa giữ quyền trên báo giá còn hạn, đúng người, đúng giỏ và đủ các điều kiện bảo đảm. Mô hình A chưa đưa ra lời hứa đó, nên giờ mở checkout hoặc giá tạm không thể thay cho mốc chấp nhận.
5. Giải phóng lượt là sự kiện vòng đời quyền theo trạng thái và nguyên nhân hủy; phân loại khách mới dùng lịch sử và phạm vi đối tượng riêng. Một lượt được trả lại không xóa mọi giao dịch quá khứ hay chứng minh nhiều tài khoản cùng một người.
6. Không. Nghĩa vụ đang xử lý chưa biến mất chỉ vì số thành công bằng 0; cần đối chiếu chính lệnh cũ, số đang chờ và số hoàn thành trước khi xử lý tiếp. Lặp sự kiện không sinh nghĩa vụ mới, còn retry sau thất bại phải dựa trên kết quả đã xác minh.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ đối tượng hưởng, tài khoản đã xác minh và vai trò người nhận/người trả tiền; không suy quyền từ địa chỉ giao.
- [ ] Mỗi nhóm có tiêu chí, nguồn có thẩm quyền, khoảng hiệu lực và quy tắc giải quyết dữ kiện xung đột.
- [ ] Có múi giờ và kết quả tại trước, đúng, sau mốc hết hiệu lực; không dùng đồng hồ máy khách làm căn cứ chốt.
- [ ] Phân biệt xem giỏ, báo giá bảo đảm và đơn đã chấp nhận; kiểm tra đúng lời hứa của mô hình đã chọn.
- [ ] Kết quả xét quyền gắn với đối tượng, phiên bản giỏ và phiên bản quy tắc; đổi tài khoản hoặc hợp nhất giỏ làm mất kết quả dự kiến cũ.
- [ ] Tập xét ngưỡng, tập nhận giảm, trần và quy tắc kết hợp tạo được tổng tiền và giảm theo dòng khớp nhau.
- [ ] Giá hoặc nội dung thay đổi trước chấp nhận phải có kết quả để khách xác nhận lại, không thu từ đồng ý cũ.
- [ ] Hai yêu cầu tranh cùng lượt hoặc món cuối không tạo hai cam kết trái nhau; thất bại giải phóng đúng phần giữ.
- [ ] Gửi lại cùng ý định trả cùng đơn/trạng thái; nội dung khác dưới mã cũ không bị coi là retry hợp lệ.
- [ ] Thanh toán muộn sau hết giữ có nhánh tiền/quyền/tồn rõ ràng, không tự giành hàng hoặc định giá lại đơn cũ.
- [ ] Trả từng phần dùng phân bổ và chính sách lịch sử; sổ duyệt/chờ/thành công chống hoàn vượt và hoàn lặp.
- [ ] Sổ quyết định tái hiện được lý do đủ/không đủ/chưa xác minh với dữ kiện tối thiểu, không sao chép hồ sơ không cần thiết.

## Kết luận

Xác định nhóm chỉ là bước đầu của quyết định quyền lợi. Một yêu cầu đủ chặt cần kết nối đúng đối tượng, nguồn nhóm, khoảng hiệu lực, phiên bản giỏ, mốc chốt và trạng thái sử dụng quyền với số tiền từng dòng. Trước cam kết, thay đổi dữ kiện có thể làm đổi giá nhưng phải cho khách quyết định lại; sau cam kết, thay đổi nhãn hạng không tự làm đổi giá hoặc tiền hoàn. Giữ riêng sổ quyền, tồn và tiền giúp xử lý đúng món cuối, đơn gửi lại và trả một phần mà vẫn giải thích được quyền lợi khách hàng.

## Tài liệu tham khảo

Ba tài liệu chính thức dưới đây dùng để đối chiếu cách nền tảng biểu diễn nhóm và điều kiện ưu đãi. Các mốc chốt, cách bảo lưu giá, hết giữ và hoàn tiền trong bài là chính sách minh họa đã nêu, không phải mặc định được suy ra từ các tài liệu này.

1. [Shopify Help Center — Customer segmentation](https://help.shopify.com/en/manual/customers/customer-segmentation). Tra cứu khái niệm phân khúc động dựa trên quy tắc và việc thành viên nhóm thay đổi khi dữ kiện khách hàng thay đổi.
2. [Shopify Help Center — Managing and editing discounts](https://help.shopify.com/en/manual/discounts/managing-discounts). Tra cứu phạm vi khách đủ điều kiện theo phân khúc hoặc khách cụ thể, tách điều kiện đối tượng khỏi việc chỉ có mã giảm.
3. [commercetools — Discount Predicate Field Identifiers](https://docs.commercetools.com/api/projects/predicates). Tra cứu các dữ kiện khách, nhóm và dòng giỏ có thể dùng làm điều kiện giảm, cùng yêu cầu định danh khách/nhóm tương ứng trên giỏ.
