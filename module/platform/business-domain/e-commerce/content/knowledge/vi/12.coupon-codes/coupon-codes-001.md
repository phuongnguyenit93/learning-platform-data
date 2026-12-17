# Phân biệt mã công khai, mã cá nhân và mã được cấp theo sự kiện

> **Trọng tâm:** Phân loại mã theo quyền người dùng và căn cứ cấp, rồi nối từng quyền với lần mua và tiền của từng dòng. **Nguyên tắc cốt lõi:** Chuỗi mã hay thông báo sự kiện không tự tạo quyền; thay mã, gửi lại hoặc trả một phần không được nhân lượt hoặc viết lại thực trả lịch sử.

## Mục tiêu học tập

- Phân biệt phạm vi công khai/cá nhân với nguồn cấp theo sự kiện trên các trục độc lập.
- Thiết kế hồ sơ liên kết chương trình, mã, lần cấp, quyền, chủ thể và lần sử dụng.
- Kiểm chứng mốc cấp, thời hạn và chống cấp trùng khi nhiều thông báo phản ánh cùng một căn cứ.
- Tính tổng và phân bổ ưu đãi của từng loại mã, đối chiếu hoàn một phần với thực trả lịch sử.
- Viết tiêu chí nghiệm thu cho đổi chủ thể, thay mã, tranh lượt/tồn và kết quả tiền đến muộn.

## 1. Phân loại mã để xác định quyền, không chỉ để đặt nhãn

Một mã xuất hiện trên banner, một mã gửi riêng vào tài khoản và một mã được cấp sau khi khách nhận đơn thành công đều có thể dẫn tới cùng lời hứa “giảm 100.000đ”. Tuy nhiên, người biết chuỗi ký tự chưa chắc có quyền dùng mã. Khách được cấp quyền cũng chưa chắc có một giỏ đáp ứng điều kiện, còn một giỏ được báo giảm chưa có nghĩa lượt ưu đãi đã được giữ cho lần đặt hàng.

Bài học này tập trung vào cách phân tích ba cách gọi thường gặp: **mã công khai**, **mã cá nhân** và **mã được cấp theo sự kiện**. Kết quả cần bàn giao là hợp đồng xác định ai được dùng, quyền đến từ đâu, khi nào còn hiệu lực, quyền bị giữ hoặc tiêu thụ ở bước nào và tiền của từng dòng được bảo toàn ra sao sau mua. Các cửa hàng, chương trình, mức tiền và quy tắc trong bài đều là giả định học tập, không phải mặc định của một nền tảng hay quy định áp dụng cho mọi doanh nghiệp.

### 1.1. Ba tên gọi không nằm trên cùng một trục

Công khai/cá nhân chủ yếu nói về **đối tượng có quyền sử dụng**. Cấp theo sự kiện nói về **căn cứ phát sinh quyền**. Vì vậy, không nên bắt người vận hành chọn đúng một giá trị trong ba giá trị rồi suy ra mọi hành vi còn lại.

| Trục phân loại | Câu hỏi cần trả lời | Giá trị mẫu |
|---|---|---|
| Phạm vi người dùng | Ai được quyền yêu cầu áp dụng? | Bất kỳ khách đủ điều kiện; tài khoản được chỉ định; nhóm người nhận được xác minh |
| Cách phát sinh quyền | Vì sao quyền này được tạo? | Công bố chương trình; chăm sóc khách hàng cấp riêng; sự kiện giao đơn thành công |
| Cách biểu diễn | Khách dùng cùng hay khác chuỗi ký tự? | Một mã chung; mã riêng từng người; nhiều bí danh cho một quyền |
| Cách kích hoạt | Khách phải làm gì để lựa chọn ưu đãi? | Nhập mã; chọn mã trong ví ưu đãi; chấp thuận đề xuất áp dụng |
| Phạm vi giới hạn | Cái gì bị giới hạn? | Lượt mỗi tài khoản; lượt toàn chương trình; lượng hàng; quỹ giảm |

Một chương trình chào mừng có thể dùng cùng chuỗi `CHAO10` cho nhiều khách nhưng vẫn chỉ áp dụng cho từng tài khoản được xác minh là khách mới. Ngược lại, hệ thống có thể phát các chuỗi khác nhau để đo nguồn chiến dịch nhưng mọi người cầm mã đều được dùng. Chuỗi riêng không tự chứng minh quyền cá nhân; chuỗi chung không tự chứng minh quyền công khai.

### 1.2. Bốn kết luận phải tách

1. **Mã được nhận diện:** chuỗi nhập tương ứng với một mã đang được hệ thống quản lý.
2. **Người mua có quyền yêu cầu:** đúng chủ thể, nguồn cấp, thời hạn và điều kiện giữ quyền.
3. **Giỏ tạo được lợi ích:** đúng hàng, lượng, ngưỡng, kênh, địa bàn, phương thức trả tiền và quy tắc kết hợp.
4. **Lợi ích đã được cam kết:** hệ thống đã chấp nhận giao dịch cùng các nguồn lực cần thiết.

Một mã hết quỹ có thể vẫn được nhận diện và khách vẫn là người được cấp. Kết luận đúng là chưa thể cam kết lợi ích trong lần mua này, không phải “mã không tồn tại”. Sự phân biệt này quyết định thông báo, cách giải quyết khiếu nại và ca nghiệm thu.

## 2. Tách chương trình, mã, quyền được cấp và lần sử dụng

Nếu chỉ có một bản ghi chứa chuỗi mã cùng cờ “đã dùng”, doanh nghiệp sẽ khó giải thích vì sao khách có hai mã nhưng chỉ một quyền, vì sao mã công khai dùng được bởi nhiều người hoặc vì sao một yêu cầu thanh toán chưa rõ không được giải phóng lượt.

| Đối tượng nghiệp vụ | Ý nghĩa | Ví dụ |
|---|---|---|
| Chương trình ưu đãi | Quy tắc tham gia, lợi ích, phạm vi và giới hạn chung | PR-PER giảm 120.000đ cho hàng S1 đủ ngưỡng |
| Mã ưu đãi | Phương tiện nhận diện hoặc lựa chọn chương trình/quyền | `RIENG-K1` trong dữ liệu giả lập |
| Lần cấp | Quyết định cấp quyền có căn cứ và thời điểm | Cấp I-51 cho K1 bởi quyết định chăm sóc khách hàng |
| Quyền được cấp | Phần quyền còn dùng, gắn với chủ thể và giới hạn | K1 còn một lần dùng quyền EN-51 |
| Lần đánh giá giỏ | Kết quả xem trước cho một phiên bản mua | Giỏ G1-v3 được giảm dự tính 120.000đ |
| Quyền đang giữ | Phần lượt/quỹ dành cho giao dịch đang được xử lý | Giữ H-51 cho yêu cầu đặt R-51 |
| Lần sử dụng được chấp nhận | Giao dịch đã tiêu thụ quyền theo chính sách | D1 nhận PR-PER với phân bổ theo dòng |
| Nghĩa vụ và kết quả tiền | Khoản phải thu/hoàn và bằng chứng thực hiện | RF-51 phải hoàn 264.000đ, sau đó xác nhận thành công |

**Một mã không phải một khoản tiền đã nạp.** Mã giảm 120.000đ thường chỉ tạo mức giảm khi có một lần mua hợp lệ. Nó không tự trở thành số dư được rút, không được hoàn phần giá trị chưa dùng bằng tiền và không phải thẻ quà tặng dùng để thanh toán, trừ khi doanh nghiệp có một sản phẩm khác với hợp đồng riêng.

Có thể có nhiều mã thay thế cùng trỏ vào EN-51. Khi mã cũ bị lộ và được đổi, K1 không được có thêm một quyền dùng. Cũng có thể một chương trình có hàng nghìn quyền cá nhân, mỗi quyền còn lượt riêng nhưng cùng chịu quỹ toàn chương trình. Cần chỉ rõ giới hạn thuộc **chuỗi mã**, **quyền**, **người mua**, **sự kiện** hay **chương trình**; không suy phạm vi đếm từ nơi đặt nút nhập mã.

## 3. Hợp đồng tối thiểu cần chốt cho mỗi loại mã

Không cần bắt đầu bằng thiết kế bảng dữ liệu. Trước hết, phải viết được một hồ sơ mà vận hành, phát triển và kiểm thử cùng hiểu theo một nghĩa.

| Thành phần | Nội dung phải xác định | Câu hỏi bắt lỗi |
|---|---|---|
| Phạm vi người mua | Công khai hay gắn với chủ thể được cấp; vai trò người đặt/người thanh toán/người nhận | Người trả hộ có được dùng quyền của người nhận không? |
| Nguồn cấp | Công bố; quyết định cấp riêng; sự kiện đủ điều kiện | Một email thông báo có phải bằng chứng cấp quyền không? |
| Căn cứ định danh | Tài khoản hoặc đối tượng đã xác minh theo chính sách | Thay email hiển thị có tạo khách mới không? |
| Chuyển nhượng | Được chuyển hay không; cách ghi nhận người nhận mới nếu cho phép | Chuyển tiếp tin nhắn có chuyển quyền không? |
| Hiệu lực | Mốc bắt đầu/kết thúc, múi giờ, dấu bằng, sự kiện tính hạn | Bảy ngày tính từ sự kiện xảy ra hay từ lúc phát hành? |
| Tập hàng góp điều kiện | SKU, chào bán, nhà bán, lượng, lớp tiền được cộng | Hàng ngoài chương trình có góp đủ ngưỡng không? |
| Tập nhận giảm | Những dòng/lượng thực sự nhận lợi ích | Đạt ngưỡng có làm mọi dòng được giảm không? |
| Công thức và trần | Số tiền/tỷ lệ, mức tối đa, giới hạn theo đơn vị | Một trần được dùng một lần hay từng dòng? |
| Kết hợp | Mã nào được cộng, mã nào phải lựa chọn, thứ tự tính | Có được ghép mã công khai với mã cá nhân không? |
| Nguồn lực | Lượt cá nhân, lượt chung, quỹ, tồn hoặc quà nếu có | Mã còn hạn nhưng lượt cuối bị người khác giữ thì sao? |
| Điểm cam kết | Khi nào giữ; khi nào dùng; khi nào kết thúc giữ | Chỉ nhập mã có chiếm lượt không? |
| Gửi lại | Nhận diện cùng ý định, cùng nội dung và xung đột | Cùng mã yêu cầu nhưng đổi giỏ có được coi là lần cũ? |
| Hủy/đổi/trả | Khôi phục quyền trong sự kiện nào; cách bảo toàn tiền gốc | Trả một chiếc có cấp lại toàn bộ mã không? |
| Công bố và hỗ trợ | Khách thấy gì, người hỗ trợ thấy gì theo vai trò | Thông báo có làm lộ chủ mã khác không? |

Có thể mô tả ngắn một quyền như sau, nhưng từng trường phải có ngữ nghĩa thống nhất:

```text
Quyền EN-51
Chủ thể: người mua K1 đã xác minh
Nguồn: lần cấp I-51 của quyết định chăm sóc khách hàng CS-51
Chương trình: PR-PER, phiên bản 3
Số lần hưởng: 1; không chuyển nhượng; không cộng với mã khác
Giỏ đủ điều kiện: hàng S1 sau giảm trực tiếp, trước mã, từ 900.000đ
Lợi ích: giảm 120.000đ trên hàng S1 đủ quyền, phân bổ theo tỷ trọng
Hiệu lực: [T0, T1); quyền đang giữ phải hoàn tất theo hạn riêng
Sau mua: bảo lưu phân bổ gốc; trả một phần không cấp lại lượt
```

T0 và T1 trong mẫu là các mốc đã được cửa hàng xác định cùng múi giờ. Không dùng đồng hồ của màn hình khách để giải quyết yêu cầu tại biên. Đặc tả phải nêu điểm quyết định có thẩm quyền và cách xử lý khi chưa xác định được dữ kiện.

## 4. Mã công khai: ai cũng biết không đồng nghĩa ai cũng được hưởng

Mã công khai được công bố cho một tập người rộng, thường cùng dùng một chuỗi ký tự. Điều này chỉ giảm yêu cầu chứng minh **được cấp riêng**, không xóa các điều kiện khác.

### 4.1. Xác định nghĩa của “công khai”

Một banner có thể ghi “mã cho mọi khách”, nhưng chương trình chỉ phục vụ một kênh, một vùng hoặc một nhóm hàng. Cần phân biệt:

- **Được xem:** mã được xuất hiện trên trang hoặc tài liệu tiếp thị nào.
- **Được yêu cầu:** nhóm người mua nào được nhập/chọn mã.
- **Được hưởng:** giỏ nào đáp ứng đầy đủ điều kiện và còn quyền tài nguyên.

Ví dụ, `MO10` được công bố trên website cho mọi khách đã xác minh, mỗi người hưởng một lần, giới hạn 100 đơn được chấp nhận. Một khách có thể gửi mã cho bạn. Người bạn vẫn phải qua điều kiện riêng và chỉ hưởng nếu còn lượt chương trình. Việc chuyển tiếp không tiêu thụ lượt của người gửi và cũng không bảo đảm lượt cho người nhận.

### 4.2. Quy tắc nhận diện khách phải đủ rõ

Nếu chương trình giới hạn theo tài khoản thì phải nói rõ đó là giới hạn theo tài khoản, không quảng bá thành “mỗi người một lần” rồi chỉ dựa vào tên đăng nhập. Nếu doanh nghiệp muốn quản lý theo một chủ thể đã xác minh, phải chốt nguồn đối chiếu phù hợp và cách xử lý khi chưa đủ căn cứ, không tự mở rộng thu thập dữ liệu cá nhân.

Với khách chưa đăng nhập, có ba chính sách khác nhau: không tham gia; được tính dự kiến rồi xác minh trước cam kết; hoặc được hưởng theo một cơ chế khách vãng lai được doanh nghiệp phê duyệt. Không được để mỗi màn hình tự chọn một chính sách. Khi cần xác minh, phản hồi phải chỉ rõ bước khách có thể thực hiện, thay vì im lặng coi điều kiện là đạt.

### 4.3. Chuỗi mã chung vẫn cần nhiều lớp giới hạn

Một yêu cầu có thể đồng thời cần một lượt của K1, một lượt toàn chương trình, 100.000đ quỹ giảm và hai chiếc hàng. Các nguồn lực phải nhất quán tại điểm chấp nhận. Số lượt hiển thị trên trang chỉ là thông tin tham khảo, không phải giấy bảo đảm giữ quyền.

Không nên giữ lượt dài chỉ vì khách mở giỏ hoặc nhập mã, trừ khi đó là chính sách đã xác định với hạn và cách giải phóng. Một giỏ bị bỏ quên không được làm mã công khai hết lượt vô thời hạn.

## 5. Mã cá nhân: quyền gắn với chủ thể, không gắn với người biết mã

Mã cá nhân được cấp cho một chủ thể được chỉ định. Theo chính sách mẫu của bài, mã không được chuyển nhượng và chỉ người mua sở hữu quyền được dùng. Người nhận hàng hoặc người trả hộ không tự trở thành chủ quyền.

### 5.1. Kiểm tra tại điểm nào?

Khi khách nhập mã, hệ thống có thể báo cần đăng nhập hoặc xác minh thêm. Trước khi chấp nhận đơn, phải đối chiếu quyền của người mua hiện hành. Khi K1 đăng xuất và K2 đăng nhập trên cùng thiết bị, mã đã lưu trong giỏ không được tiếp tục giảm cho K2 chỉ vì giao diện chưa đổi.

Đối chiếu phải dùng định danh có thẩm quyền, không chỉ so tên, email hay số điện thoại đang gõ trong địa chỉ giao. Khi doanh nghiệp cho phép hợp nhất tài khoản, cần quy tắc riêng cho quyền trùng và lượt đã dùng. Hợp nhất không được tự tạo hai lần hưởng từ một quyền đã tiêu thụ, nhưng cũng không được xóa quyền hợp lệ không liên quan mà không có căn cứ.

### 5.2. Gửi riêng khác với cấp riêng

Một chiến dịch gửi cùng mã công khai qua tin nhắn riêng vẫn là mã công khai nếu quyền dùng không gắn người nhận. Ngược lại, một mã chung chỉ được tài khoản trong danh sách cấp dùng là cơ chế quyền cá nhân, dù không có chuỗi khác nhau cho từng người.

Các câu cần kiểm chứng trong hồ sơ:

- Danh sách người nhận thông báo có phải danh sách người được cấp không?
- Người được cấp có phải bấm nhận quyền không, và thao tác đó có hạn riêng không?
- Quyền được cấp cho tài khoản mua, tổ chức mua hay người nhận cuối?
- Đổi chuỗi mã có giữ cùng quyền gốc và giới hạn cũ không?
- Thu hồi mã cũ có ảnh hưởng tới đơn đã chấp nhận hay chỉ lần mua mới?

### 5.3. Không giải thích bằng cách tiết lộ chủ sở hữu khác

Với một người không có quyền, thông báo “Mã này chưa áp dụng được cho tài khoản hiện tại” cùng hướng dẫn xem ưu đãi của mình thường đủ để tiếp tục. Không cần công bố tên, email, điện thoại, đơn đã mua hoặc lý do chăm sóc của chủ mã.

Người hỗ trợ có quyền phù hợp có thể kiểm tra lần cấp và lịch sử dùng. Tuy nhiên, trong trao đổi với khách vẫn chỉ cung cấp dữ kiện cần thiết. Các mã cá nhân có thể có giá trị sử dụng nên không mặc nhiên sao chép nguyên chuỗi vào báo cáo công khai hoặc ảnh chụp nghiệm thu dùng chung.

## 6. Mã cấp theo sự kiện: chứng minh điều kiện phát sinh quyền

Một sự kiện có thể làm phát sinh quyền, nhưng **nhận thông báo sự kiện** không đồng nghĩa **đã đủ điều kiện cấp**. Sự kiện cần có nguồn đáng tin cậy, đối tượng, mốc có thẩm quyền và quy tắc chống cấp lặp.

### 6.1. Viết rõ sự kiện nghiệp vụ

“Khách mua thành công” có thể được hiểu là đã tạo đơn, đã ủy quyền tiền, đã thu tiền, đã giao một kiện hoặc đã hoàn tất giao toàn đơn. Các mốc này không thay thế nhau. Nếu chương trình thưởng sau đơn đầu giao đủ, thông báo thanh toán thành công chưa đủ để cấp.

| Nội dung sự kiện | Quy tắc phải chốt |
|---|---|
| Loại sự kiện | Ví dụ đơn đầu được xác nhận giao đủ, không chỉ bắt đầu giao |
| Đối tượng đủ điều kiện | Người mua của đơn gốc; không tự lấy người trả hộ hoặc người nhận |
| Đơn vị cấp | Một quyền cho mỗi đơn đủ điều kiện, mỗi người hay mỗi chương trình |
| Khóa nghiệp vụ | Sự kiện/đơn gốc được liên kết để nhận diện cùng một căn cứ |
| Xử lý chậm | Cấp theo thời gian sự kiện hay thời gian xử lý; hạn bắt đầu từ đâu |
| Sự kiện bị sửa | Khi hủy xác nhận hoặc trả lại hàng, quyền chưa dùng bị xử lý thế nào |
| Sự kiện lặp | Cùng căn cứ không cấp thêm quyền hoặc kéo dài hạn cũ |

Nếu các thông báo khác nhau cùng phản ánh một đơn giao đủ, khóa cấp theo **đơn đủ điều kiện và chương trình** có thể quan trọng hơn mã thông báo riêng lẻ. Chỉ chống trùng mã thông báo mà mỗi lần phát lại có một mã mới vẫn có thể cấp hai quyền cho cùng một căn cứ.

### 6.2. Cấp theo sự kiện vẫn có thể là mã cá nhân

Trong ví dụ mẫu, sự kiện E-700 của đơn O-700 tạo EN-E1 cho người mua K1. Đây là **quyền cá nhân có nguồn cấp theo sự kiện**, không phải nhóm loại trừ với mã cá nhân. K2 biết mã không được dùng. Một chương trình khác có thể phát mã người cầm được chuyển nhượng sau sự kiện; khi đó phải ghi rõ chính sách chuyển quyền, không suy từ chữ “sự kiện”.

Thời hạn mẫu của EN-E1 là bảy ngày kể từ thời điểm phát hành có thẩm quyền, khoảng hiệu lực có đầu đóng và cuối mở. Thông báo đến muộn không được tự ý kéo dài hoặc rút ngắn hạn mà hệ thống đã chấp nhận. Nếu doanh nghiệp chọn tính từ lúc sự kiện xảy ra thì phải nói rõ và kiểm riêng trường hợp khách nhận mã khi gần hết hạn.

### 6.3. Khi căn cứ cấp bị thay đổi

Chính sách giả định trong ca mẫu:

- Đơn gốc trả một phần sau giao không thu hồi quyền đã cấp.
- Đơn gốc được chấp thuận trả toàn bộ thì quyền thưởng **chưa dùng và không đang giữ** bị thu hồi cho lần mua mới.
- Quyền đang giữ phải được giải quyết theo hợp đồng cam kết của lần mua, không bị tác vụ thu hồi xóa dấu vết.
- Quyền đã dùng không làm đơn sau tự tăng giá hay tự phát sinh thu thêm; trường hợp cần khắc phục đi theo quyết định riêng có thẩm quyền.

Đây là lựa chọn của cửa hàng mẫu, không phải kết luận rằng mọi chương trình phải có cùng chính sách. Điểm bắt buộc là giữ quan hệ giữa căn cứ cấp, quyền và giao dịch sử dụng, để vận hành không thu hồi nhầm hoặc sửa hồi tố tiền của khách.

## 7. Vòng đời đánh giá và sử dụng: cùng một khung cho ba loại mã

### 7.1. Luồng quyết định

```mermaid
flowchart TD
    A["Khách chọn mã trên phiên bản giỏ hiện hành"] --> B["Nhận diện mã và chương trình"]
    B --> C{"Mã còn được phép yêu cầu?"}
    C -->|"Không"| X["Trả lý do phù hợp, không tạo cam kết"]
    C -->|"Có"| D["Xác minh chủ thể và căn cứ cấp nếu cần"]
    D --> E{"Đủ bằng chứng quyền sử dụng?"}
    E -->|"Không hoặc chưa rõ"| X
    E -->|"Có"| F["Đánh giá hàng, ngưỡng và quyền kết hợp"]
    F --> G["Trình bày tổng và phân bổ dự kiến"]
    G --> H["Khách xác nhận nội dung và tổng hiện hành"]
    H --> I{"Cùng lúc giữ được hàng, lượt và quỹ?"}
    I -->|"Không"| X
    I -->|"Có"| J["Chấp nhận đơn và lưu căn cứ ưu đãi"]
    J --> K["Theo dõi tiền và thực hiện từng dòng"]
    K --> L["Hủy, trả và hoàn theo lịch sử, không nhân quyền"]
```

Sơ đồ không yêu cầu một giải pháp kỹ thuật cụ thể. Nó thể hiện những quyết định phải được quan sát cùng một ngữ nghĩa. Nếu giao dịch là nguyên giỏ, thất bại giữ một dòng phải kết thúc hoặc hoàn tác các quyền tạm đã giữ cho giao dịch đó theo chính sách; không để lượt mã bị treo. Nếu cho mua phần còn lại, phải tính lại, trình bày và được khách xác nhận trước khi nhận nội dung mới.

### 7.2. Trạng thái mã không thay thế trạng thái lần sử dụng

| Sự kiện | Trạng thái/quyền cần theo dõi | Không được suy ra |
|---|---|---|
| Công bố hoặc cấp mã | Quyền sẵn dùng nếu đáp ứng điều kiện | Đã có đơn hoặc đã chi ngân sách |
| Khách nhập mã | Một kết quả đánh giá giỏ | Đã tiêu thụ lượt |
| Yêu cầu đặt được giữ quyền | Hạn giữ, giao dịch sở hữu, lượng/quỹ giữ | Đã thu tiền |
| Đơn được nhận | Căn cứ ưu đãi và tiền từng dòng được lưu | Đã giao hàng |
| Thanh toán chưa rõ | Quyền đang bị ràng buộc được theo dõi | Thất bại chắc chắn để cấp lại lượt ngay |
| Hủy hoặc hết hạn | Kết thúc quyền giữ đúng một lần theo chính sách | Mọi khoản tiền đã tự hoàn |
| Trả một phần | Quyền hoàn của lượng gốc và lịch sử sử dụng mã | Tự động có lại toàn bộ lượt mã |

Hạn nhận mã, hạn dùng mã và hạn hoàn tất quyền giữ có thể khác nhau. Một mã hết thời gian nhận mới không nhất thiết làm mất quyền của đơn đã được nhận trước đó. Ngược lại, còn chuỗi mã trong ví không cho phép bỏ qua hạn của quyền giữ đã kết thúc.

## 8. Sản phẩm mẫu: cùng một giỏ, ba nguồn quyền và một khoản hoàn

### 8.1. Dữ kiện cố định

Cửa hàng mẫu có người mua K1 đã xác minh. Giỏ G1 gồm ba dòng, các giá đã bao gồm mọi khoản thuế tiền hàng trong giả định; không cộng thuế riêng:

| Dòng | Chào bán | Lượng | Đơn giá | Tiền hàng trước mã | Nhà bán |
|---|---|---:|---:|---:|---|
| A | Áo A-đen-M | 2 chiếc | 300.000đ | 600.000đ | S1 |
| B | Túi B | 1 chiếc | 400.000đ | 400.000đ | S1 |
| C | Bình C | 1 chiếc | 200.000đ | 200.000đ | S2 |
| Tổng | | | | 1.200.000đ | |

Không có giảm trực tiếp trước mã. Phí giao cho toàn ca là 30.000đ, không đổi theo mã và không hoàn khi khách trả một phần sau giao. Chỉ được chọn một trong ba mã, không cộng dồn. Những mức giảm đều không vượt giá trị hàng nhận giảm. Các ca thay giỏ ở mục 8.4 độc lập, không nối tiếp nhau.

| Chương trình/mã mẫu | Phạm vi người dùng và nguồn | Điều kiện, lợi ích |
|---|---|---|
| PR-PUB / `MO10` | Công khai cho khách đã xác minh, K1 chưa dùng | Hàng S1 góp từ 900.000đ; giảm 10% trên hàng S1, tối đa 100.000đ; mỗi chủ thể một lần |
| PR-PER / `RIENG-K1` | EN-51 cấp riêng cho K1 theo CS-51, một lượt, không chuyển nhượng | Hàng S1 góp từ 900.000đ; giảm cố định 120.000đ trên chính hàng S1 |
| PR-EVT / `SAUGIAO-K1` | EN-E1 cấp riêng cho K1 từ đơn đầu O-700 giao đủ, một lượt | Riêng A góp từ 500.000đ; giảm 15% trên A, tối đa 90.000đ |

Các quyền, thời hạn, ngân sách và tồn đều còn đủ tại lần đánh giá cơ sở. Dữ kiện “đã cấp theo E-700” của EN-E1 không thay thế việc kiểm lại hạn và trạng thái quyền lúc đặt đơn mới. Những chuỗi mã trên chỉ là nhãn dữ liệu giả lập, không phải mã thật của một nhà bán.

### 8.2. So sánh ba kết quả trên cùng giỏ

- PR-PUB: cơ sở S1 bằng 1.000.000đ, đạt ngưỡng. Giảm 10% bằng 100.000đ, đúng trần. Tiền hàng sau giảm là 1.100.000đ; cộng phí 30.000đ, nghĩa vụ phải trả **1.130.000đ**.
- PR-PER: cùng cơ sở đạt ngưỡng, giảm 120.000đ. Tiền hàng sau giảm là 1.080.000đ; cộng phí, nghĩa vụ **1.110.000đ**.
- PR-EVT: cơ sở A bằng 600.000đ, đạt ngưỡng; 15% bằng 90.000đ, đúng trần. Tiền hàng sau giảm 1.110.000đ; cộng phí, nghĩa vụ **1.140.000đ**.

Trong ca này, nếu chính sách cho khách chọn tổng phải trả thấp nhất thì PR-PER có lợi nhất. Không chọn dựa trên tên “mã sự kiện” hoặc tỷ lệ 15% nhìn lớn hơn 10%. C không góp vào ngưỡng và không nhận giảm trong cả ba chương trình, dù nằm trong tổng tiền khách nhìn thấy.

K1 chọn PR-PER. Phân bổ theo tỷ trọng tiền S1:

```text
Giảm cho A = 120.000 × 600.000 / 1.000.000 = 72.000đ
Giảm cho B = 120.000 × 400.000 / 1.000.000 = 48.000đ
Thực trả A = 528.000đ, tương ứng 264.000đ mỗi chiếc
Thực trả B = 352.000đ
Thực trả C = 200.000đ
Tổng tiền hàng = 1.080.000đ
Phí giao = 30.000đ
Tổng nghĩa vụ = 1.110.000đ
```

D1 chỉ được nhận sau khi K1 xác nhận tổng 1.110.000đ và giao dịch giữ được toàn bộ lượng hàng cùng quyền EN-51. Lịch sử D1 lưu nguồn cấp CS-51, quyền EN-51, phiên bản PR-PER, người mua K1, từng dòng/lượng và phân bổ trên. EN-E1 chưa được chọn không tự bị tiêu thụ chỉ vì đã xuất hiện trong danh sách mã.

### 8.3. Khi biết mã nhưng không có quyền

K2 sao chép `RIENG-K1` và có một giỏ cùng cấu trúc. K2 không được PR-PER vì không phải chủ EN-51. Phản hồi không tiết lộ hồ sơ K1. K2 có thể được đề nghị xem các ưu đãi của chính mình hoặc dùng PR-PUB nếu đủ điều kiện và còn lượt. Không tự đặt đơn theo mã khác chỉ để giữ nguyên con số quảng bá.

K1 mở lại một liên kết mã sự kiện nhưng EN-E1 đã bị thu hồi hợp lệ trước khi có giữ quyền. Nhận diện được chuỗi không làm EN-E1 sống lại. Một sự kiện E-700 gửi lặp cũng không cấp EN-E2 mới để vượt quyết định thu hồi.

### 8.4. Hai nhánh đổi giỏ trước cam kết

**Nhánh độc lập A:** K1 bớt một A trước khi nhận đơn. Cơ sở S1 còn 700.000đ, không đủ ngưỡng PR-PER hoặc PR-PUB. Cơ sở riêng A chỉ còn 300.000đ, không đủ PR-EVT. Không áp mã nào, tiền hàng 900.000đ, phí 30.000đ, tổng mới **930.000đ**. Giao diện phải giải thích mất quyền theo ngưỡng; không dùng tổng cả giỏ 900.000đ để kết luận PR-PER còn đạt. Chỉ nhận đơn nếu khách xác nhận tổng và nội dung mới.

**Nhánh độc lập B:** K1 chỉ bỏ C. S1 vẫn 1.000.000đ, PR-PER vẫn giảm 120.000đ. Tiền hàng 880.000đ, phí 30.000đ, tổng mới **910.000đ**. Không thu hồi giảm chỉ vì số dòng giỏ thay đổi.

Hai nhánh là giỏ mới trước cam kết, không phải công thức tính tiền hoàn của D1 đã được thu tiền.

### 8.5. Trả một phần của D1

D1 đã thu đủ 1.110.000đ, giao đủ và theo chính sách mẫu cho phép K1 trả một A. Phần hàng giữ lại bảo lưu ưu đãi gốc; chưa có hoàn trước đó. Quyền hoàn tiền hàng của một A là **264.000đ**, không phải 300.000đ và không phải số tính từ giỏ mới có tổng 930.000đ.

Lập nghĩa vụ RF-51 cho đúng một chiếc của dòng A. Trước khi có kết quả thành công, chỉ thông báo đang xử lý hoặc trạng thái có thật. Sau xác nhận thành công:

```text
Đã thu ban đầu: 1.110.000đ
Hoàn thành công: 264.000đ
Phần tiền còn giữ: 846.000đ
Đối chiếu: A còn 264.000 + B 352.000 + C 200.000 + phí 30.000 = 846.000đ
```

Sự kiện kết quả hoàn gửi hai lần vẫn chỉ ghi 264.000đ một lần. PR-PER vẫn là quyền đã dùng theo chính sách mẫu; không cấp lại mã 120.000đ hoặc khôi phục cả một lượt khi chỉ trả một chiếc. Việc nhận lại chiếc A cũng không tự làm hàng sẵn bán nếu chưa hoàn tất đánh giá vận hành.

### 8.6. Sản phẩm bàn giao đầu-cuối cho D1

Bộ quy tắc dưới đây sử dụng đúng dữ kiện G1 và chính sách đã nêu, không thêm một lần sử dụng vào các nhánh độc lập. Để kiểm chứng hết vòng đời, cho RF-51 nhận một xác nhận thành công 264.000đ rồi cùng xác nhận được gửi lại.

| Quy tắc chuyển tiếp | Given — tiền đề | When — sự kiện | Then — kết quả và bằng chứng |
|---|---|---|---|
| MA-01 — Căn cứ cấp | O-700 đã được nguồn có thẩm quyền xác nhận là đơn đầu giao đủ; đơn vị cấp đã chốt | Hai thông báo khác mã cùng phản ánh căn cứ này | Chỉ một EN-E1; lưu người mua, O-700 và chương trình; không kéo dài hạn khi phát lại |
| MA-02 — Xem trước | G1 của K1, mọi quyền còn đủ; chưa có cam kết | Đánh giá ba lựa chọn | Trả ba tổng 1.130.000đ, 1.110.000đ, 1.140.000đ; C không góp ngưỡng/nhận giảm, chưa tiêu thụ EN chưa chọn |
| MA-03 — Chấp nhận | K1 chọn PR-PER và xác nhận 1.110.000đ; toàn bộ hàng và EN-51 giữ được | Quyết định nhận R-51 | Một D1 gắn CS-51/EN-51 và bản luật; A 528.000đ, B 352.000đ, C 200.000đ, phí 30.000đ; có hạn và trạng thái quyền theo hợp đồng |
| MA-04 — Gửi lại | R-51 đã được quyết định | Nhận cùng mã/cùng nội dung; hoặc cùng mã/khác lượng | Cùng nội dung nối đúng D1/trạng thái hiện tại, không thêm đơn, giữ, thu hay gia hạn; khác nội dung báo xung đột, không kế thừa quyền cũ |
| MA-05 — Trả một chiếc | D1 đã thu/giao đủ; chấp thuận trả một A; chưa có hoàn | Lập RF-51 | Một nghĩa vụ 264.000đ từ phân bổ gốc; giữ quyền tiền đang xử lý để không cấp lại cùng phần hoàn, không cấp lại lượt PR-PER |
| MA-06 — Kết quả hoàn | RF-51 đang xử lý cùng tham chiếu | Nhận thành công rồi nhận lặp | Chỉ một khoản hoàn thành công 264.000đ; còn giữ 846.000đ, đối chiếu đúng các dòng/phí; nhận lại hàng không tự là tồn bán được |

**Vì sao chọn thiết kế này?**

1. **Đơn vị cấp theo căn cứ, không theo tin nhắn:** MA-01 ngăn hai thông báo hợp lệ khác mã tạo hai quyền cho một sự kiện nghiệp vụ. Lịch sử vẫn giữ được liên kết để giải thích cấp hoặc thu hồi.
2. **Mã là phương tiện, EN là quyền:** MA-03 giúp thay chuỗi mà không nhân lượt; tên “cá nhân” được bảo vệ bằng chủ thể và trạng thái quyền thật, không bằng việc giấu chuỗi.
3. **Lưu phân bổ ngay khi nhận:** MA-03 và MA-05 bảo toàn phần giảm 36.000đ trên mỗi A. Không cần dựng lại giỏ mới hoặc chọn lại mã để biết hoàn 264.000đ.
4. **Quyền ưu đãi và dòng tiền có vòng đời riêng:** MA-04/06 không coi gửi lệnh là tiền đã xong; hoàn tiền một chiếc không tự khôi phục toàn bộ mã hoặc nguồn cấp sự kiện.

**Ngoại lệ kiểm chứng riêng:** Giả sử K1 đúng chủ EN-51 nhưng nguồn kiểm tra quyền tạm không trả được trạng thái còn lượt. Kết quả là **chưa xác định**, không phải mã công khai, không phải đã hết lượt và không phải được áp vì từng có trong ví. Giữ lựa chọn của khách để thử kiểm tra lại theo chính sách; chưa nhận đơn hay tạo khoản thu mới bằng giảm chưa chứng minh. Nếu cho chọn PR-PUB thay thế, phải đánh giá đúng G1 hiện tại, trình bày tổng 1.130.000đ và lấy xác nhận mới, không đổi mã âm thầm. Một phản hồi cũ của lần kiểm EN-51 tới sau không được ghi đè lựa chọn mới.

## 9. Các cuộc đua và giới hạn dễ bị nhầm giữa ba loại mã

### 9.1. Cấp trùng khác dùng trùng

Có ít nhất ba rủi ro riêng:

1. **Cấp trùng:** cùng căn cứ E-700 tạo hai quyền sự kiện. Phải chặn ở đơn vị cấp mà chương trình xác định.
2. **Dùng trùng:** cùng EN-51 bị hai yêu cầu mua cùng lúc tiêu thụ. Phải có một kết quả cam kết nhất quán trên lượng quyền còn lại.
3. **Tiền trùng:** một đơn bị thu hoặc một nghĩa vụ bị hoàn thêm lần nữa khi thông báo gửi lại. Phải liên kết đúng nghĩa vụ và kết quả thực tế.

Chặn cấp trùng không đủ để chặn dùng trùng. Giữ đúng lượt mã cũng không đủ nếu cùng một A cuối được hai đơn hứa giao.

### 9.2. Hai khách dùng mã công khai mua chiếc cuối

Ca này độc lập với G1. PR-PUB còn hai lượt hợp lệ, A khả dụng chỉ còn một chiếc. K1 và K2 cùng có giỏ đủ điều kiện, cùng xác nhận. Tối đa một chiếc được chấp nhận. Yêu cầu thua không được có đơn thành công, không có khoản thu mới và không mất vĩnh viễn lượt mã do một giữ tạm cần hoàn tác. Nếu có tiền đến trong khi kết quả đơn chưa rõ, phải đối soát thay vì khẳng định thất bại rồi cho mua lần hai.

Nếu khách vẫn muốn mua hàng khác, hệ thống có thể đề xuất giỏ mới nhưng phải đánh giá lại mã và tổng. Mã công khai không làm một giao dịch không đủ tồn trở nên hợp lệ.

### 9.3. Hai yêu cầu cùng dùng mã cá nhân cuối

K1 gửi R1 và R2 khác nhau cho hai giỏ độc lập, EN-51 chỉ còn một lượt. Không được để cả hai cùng nhận giảm chỉ vì mỗi lần kiểm riêng đều thấy chưa dùng. Nếu R1 đã sở hữu giữ quyền còn hạn thì R2 phải được giải thích theo kết quả hiện hành. R1 hết hạn hợp lệ có thể giải phóng quyền đúng một lần nếu chính sách cho phép; sự kiện hết hạn lặp không làm số lượt còn tăng thành hai.

Gửi lại R1 cùng nội dung phải nối đúng giao dịch R1 đã được quyết định, không gia hạn giữ quyền. Dùng lại R1 nhưng đổi số lượng hoặc mã khác là xung đột nội dung cần xử lý rõ, không phải cách “tiếp tục” giao dịch cũ.

### 9.4. Sự kiện cấp tới muộn và phản hồi giỏ cũ

K1 được cấp EN-E1 khi đang mở giỏ, nhưng giỏ cũ chưa có quyền này. Việc phát hành có thể làm khách thấy thêm lựa chọn sau khi làm mới, không tự thay mã đã chọn hoặc tự tạo đơn. Nếu phản hồi áp PR-PUB cho giỏ v1 đến sau phản hồi PR-PER của v2, không được ghi đè tổng của v2.

Với đơn đã nhận, một quyền được cấp sau đó không tự áp hồi tố. Nếu doanh nghiệp muốn bù ưu đãi cho đơn cũ, đó là một chính sách điều chỉnh khác, cần quyết định riêng; không sửa phân bổ lịch sử bằng cách chạy lại mọi mã hiện có.

## 10. Bảng quyết định và tiêu chí nghiệm thu

### 10.1. Bảng quyết định rút gọn

| Tình huống | Quyết định | Bằng chứng cần giữ |
|---|---|---|
| Mã công khai, khách đủ điều kiện, còn mọi nguồn lực | Được đề xuất; chỉ cam kết sau xác nhận và giữ quyền thành công | Chủ thể, bản giỏ, luật và tổng đã dùng |
| Mã công khai nhưng chưa đủ dữ kiện định danh bắt buộc | Yêu cầu bước xác minh phù hợp, chưa kết luận được hưởng | Điều kiện thiếu, không thay bằng đạt |
| Chuỗi riêng nhưng chính sách cho người cầm chuyển nhượng | Theo hợp đồng người cầm, không tự gọi là không chuyển nhượng | Chính sách chuyển quyền |
| Mã cá nhân thuộc tài khoản khác | Không áp cho người mua hiện tại | Kết quả đối chiếu; không công bố dữ kiện chủ khác |
| Một quyền có mã cũ và mã thay thế | Chỉ còn cùng số quyền gốc | Liên kết EN, mã bị thay và mã hiện hành |
| Sự kiện chưa tới mốc cấp | Chưa phát sinh quyền từ căn cứ đó | Trạng thái nguồn có thẩm quyền |
| Cùng đơn đủ điều kiện được thông báo nhiều lần | Một lần cấp theo đơn vị đã chọn | Chương trình, căn cứ cấp và EN hiện có |
| Quyền còn hiệu lực nhưng giỏ thiếu ngưỡng | Không giảm cho giỏ hiện tại; không tự tiêu thụ lượt | Tập góp và cơ sở tiền thực tế |
| Đủ quyền và giỏ nhưng quỹ/lượt cuối không giữ được | Không cam kết lợi ích; trình bày lựa chọn mới nếu có | Kết quả tranh quyền, kết thúc giữ tạm |
| Mã hết nhận mới nhưng đơn cũ có quyền hợp lệ | Thực hiện hợp đồng của đơn, không tự tăng tổng | Mốc nhận đơn và căn cứ giá gốc |
| Trả một phần sau thu/giao | Hoàn theo lượng và thực trả lịch sử | Phân bổ, hoàn lũy kế và nghĩa vụ đang chờ |
| Căn cứ cấp bị sửa sau khi quyền đã dùng | Không tự ghi lại đơn hoặc thu thêm | Quyết định xử lý riêng nếu có |

### 10.2. Mười tám tiêu chí nghiệm thu có thể quan sát

1. **Hai trục phân loại:** Một quyền cấp sau giao đơn có thể đồng thời được ghi là cá nhân và có nguồn sự kiện; không mất một trong hai đặc tính do một danh sách loại trừ nhau.
2. **Công bố khác cấp:** Gửi PR-PUB qua tin riêng không biến nó thành quyền của riêng người nhận nếu hợp đồng vẫn công khai.
3. **Chuỗi chung có quyền riêng:** Hai người nhập cùng chuỗi nhưng chỉ người có EN hợp lệ được dùng khi chương trình là cấp riêng.
4. **Chủ thể hiện hành:** Giỏ từng áp mã của K1 phải đánh giá lại khi chuyển sang người mua K2, trước cam kết không giữ giảm trái quyền.
5. **Khách vãng lai:** Nếu mẫu yêu cầu chủ thể đã xác minh, dữ kiện chưa đủ không được coi là đã thỏa; giao diện có hành động tiếp tục rõ ràng.
6. **Bảo mật lời giải thích:** Người không có quyền không nhận tên, địa chỉ liên lạc hoặc hồ sơ đơn gốc của chủ mã khác.
7. **Đổi mã không nhân quyền:** Mã thay thế và mã cũ cùng EN không tạo hai lượt; mã cũ bị ngừng theo quyết định chỉ không còn dùng cho lần mới.
8. **Đúng sự kiện cấp:** Chương trình yêu cầu giao đủ không cấp chỉ vì có thông báo thu tiền hoặc giao một kiện.
9. **Chống cấp lặp:** Nhiều thông báo cùng căn cứ đơn/chương trình tạo đúng một quyền theo đơn vị cấp, không kéo dài hạn ngoài chính sách.
10. **Biên thời hạn:** Tại T1 của khoảng [T0, T1), yêu cầu mới không dùng quyền đã hết hạn; đơn đã nhận trước đó được xử lý theo hạn giữ/cam kết riêng.
11. **Đúng tập góp và hưởng:** Với G1, C không góp ngưỡng S1 và không nhận phần giảm của ba mã; tổng hiển thị toàn giỏ không thay cơ sở chương trình.
12. **Đúng phép tính:** G1 cho ba tổng 1.130.000đ, 1.110.000đ và 1.140.000đ theo mã tương ứng; không cộng cả ba.
13. **Đổi giỏ trước nhận:** Bớt một A của G1 đưa các chương trình mẫu về không đủ ngưỡng, tổng 930.000đ và cần xác nhận mới; bỏ C cho tổng PR-PER 910.000đ.
14. **Tranh quyền và tồn:** Hai yêu cầu đồng thời không vượt lượt/quỹ/tồn; khi giao dịch nguyên giỏ không được nhận, quyền tạm của giao dịch đó được giải quyết đúng chính sách, không treo vô hạn.
15. **Gửi lại:** Cùng mã yêu cầu và nội dung không tạo thêm đơn, lượt, giữ tồn hoặc khoản thu; đổi nội dung với mã cũ được nhận diện xung đột.
16. **Chưa rõ tiền:** Không cấp lại lượt chỉ vì hết chờ phản hồi tiền; kết quả tới muộn được nối đúng giao dịch, không phục hồi đơn đã kết thúc trái chính sách.
17. **Trả từng phần:** D1 trả một A được chấp thuận tạo quyền hoàn 264.000đ từ phân bổ gốc; kết quả thành công lặp không tăng hoàn, phần giữ đối chiếu 846.000đ.
18. **Sửa căn cứ cấp:** Thu hồi quyền sự kiện chưa dùng và xử lý quyền đã dùng là hai nhánh khác nhau; không tự sửa giá hoặc thu thêm tiền của đơn đã nhận.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả | Cách sửa |
|---|---|---|
| Bắt chọn đúng một trong công khai/cá nhân/sự kiện | Không biểu diễn được quyền cá nhân phát sinh từ sự kiện | Tách phạm vi người dùng, nguồn cấp và cách biểu diễn |
| Thấy chuỗi riêng nên mặc định cá nhân | Mã người cầm bị chặn sai hoặc quyền cá nhân không thực sự được bảo vệ | Viết quy tắc chủ thể và chuyển quyền riêng |
| Mã công khai nghĩa là không cần giới hạn | Vượt quỹ, vượt lượt hoặc hứa hai lần chiếc cuối | Chốt từng giới hạn và điểm cam kết |
| Email gửi đi được coi là đã cấp | Khách nhận tin nhưng không có quyền; phát lại tin tạo quyền mới | Phân biệt lần cấp với thông báo |
| Đối chiếu chủ mã bằng dữ liệu địa chỉ đang nhập | Người nhận hoặc người trả hộ dùng được quyền không thuộc mình | Dùng chủ thể mua và nguồn xác minh theo hợp đồng |
| Cấp mã sự kiện ngay khi có bất kỳ trạng thái thành công | Thưởng khi giao dịch chưa đạt mốc điều kiện | Đặt tên rõ sự kiện nghiệp vụ đủ điều kiện |
| Mỗi lần nhận sự kiện tạo mã mới | Một đơn sinh nhiều quyền hoặc hạn được kéo dài | Nhận diện cùng căn cứ và đơn vị cấp |
| Nhập mã là tiêu thụ lượt vĩnh viễn | Giỏ bỏ quên khóa quyền hợp lệ | Tách xem trước, giữ có hạn và dùng được chấp nhận |
| Timeout là thất bại chắc chắn | Giải phóng lượt rồi thu tiền muộn, hoặc thu hai lần | Theo dõi kết quả chưa rõ và đối soát đúng tham chiếu |
| Trả một phần thì cấp lại nguyên mã | Khách có thêm quyền và có thể hưởng vượt giới hạn | Quy tắc khôi phục độc lập với tiền hoàn, ghi rõ theo sự kiện |
| Hoàn theo giá chưa giảm hoặc theo giỏ hiện tại | Hoàn thừa, hoàn thiếu hoặc thu hồi ưu đãi ngoài chính sách | Lưu phân bổ gốc theo dòng/lượng và hoàn lũy kế |
| Báo rõ chủ mã khác để “giải thích minh bạch” | Lộ dữ liệu hoặc quyền lợi cá nhân không cần thiết | Phân tầng thông tin theo đối tượng và vai trò |

## Bài thực hành

Các bài dưới đây có dữ kiện riêng, không nối số lượt, ngân sách hoặc tiền từ G1. Hãy viết kết quả trước khi mở phần đối chiếu.

### Bài 1. Phân loại đúng trên nhiều trục

Cửa hàng có sáu mô tả sau:

1. Mã `CHUNG10` được đặt trên banner, mọi khách đã xác minh có một lần dùng nếu giỏ đạt điều kiện.
2. Cùng mã `NHAN10` được gửi cho 50 tài khoản, chỉ 50 tài khoản đó có quyền dùng, không chuyển nhượng.
3. Mỗi người đăng ký chiến dịch được một chuỗi khác nhau; quy tắc cho phép chuyển mã cho bất kỳ người cầm và mỗi mã dùng một lần.
4. Sau khi đơn đầu giao đủ, người mua được một quyền riêng; thông báo sự kiện có thể được phát lại.
5. Bộ phận chăm sóc gửi email chứa `CHUNG10` tới K5, nhưng không có quyết định cấp quyền riêng khác.
6. K6 được đổi chuỗi mã bị lộ; mã thay thế cùng trỏ vào một quyền đã cấp và chưa dùng.

Yêu cầu: (a) phân loại phạm vi người dùng, nguồn cấp và biểu diễn của từng mô tả; (b) chỉ ra trường hợp không thể kết luận là mã cá nhân chỉ từ chuỗi; (c) xác định đơn vị chống lặp cần làm rõ ở mục 4; (d) giải thích mục 6 có làm tăng lượt không.

<details>
<summary>Tự đối chiếu Bài 1</summary>

1. **Câu a:** Mục 1 là công khai theo điều kiện chủ thể đã xác minh, nguồn công bố, chuỗi chung. Mục 2 là quyền cá nhân cho danh sách được cấp, chuỗi chung; việc gửi danh sách phải gắn với quyết định cấp có thẩm quyền, không chỉ danh sách gửi tin. Mục 3 là quyền cho người cầm được chuyển theo hợp đồng chiến dịch, nguồn đăng ký sự kiện, chuỗi riêng. Mục 4 là cá nhân theo người mua, nguồn sự kiện giao đủ, biểu diễn chưa được cho biết. Mục 5 vẫn là mã công khai của chương trình đầu, chỉ kênh thông báo là email riêng. Mục 6 vẫn là quyền cá nhân hoặc phạm vi gốc của EN, nguồn cấp gốc được giữ; lần thay mã là thay phương tiện sử dụng.
2. **Câu b:** Mục 3 có chuỗi riêng nhưng không phải quyền cá nhân không chuyển nhượng. Mục 2 có chuỗi chung nhưng quyền lại gắn từng tài khoản. Không dùng hình dạng chuỗi làm tiêu chí quyết định quyền.
3. **Câu c:** Cần chốt một quyền cho mỗi người/chương trình hay mỗi đơn đủ điều kiện/chương trình. Nếu thưởng sau đơn đầu, phải nhận diện cùng căn cứ đơn đầu và cùng người theo chính sách, không chỉ dựa mã thông báo có thể thay khi phát lại. Giao một kiện chưa đủ điều kiện giao đủ.
4. **Câu d:** Không tăng lượt nếu mã thay thế trỏ cùng quyền. Phải ngừng mã cũ theo quyết định và giữ cùng lịch sử tiêu thụ/giữ quyền; không tạo một quyền mới chỉ để đổi chuỗi.

</details>

### Bài 2. Chọn mã và bảo toàn tiền của một chiếc trả lại

Giỏ độc lập G2 của K77 gồm A hai chiếc, 250.000đ/chiếc và B một chiếc 500.000đ, đều của S1; C một chiếc 200.000đ của S2. Không có giảm trước mã, các giá đã bao gồm mọi thuế giả định; phí giao cố định 20.000đ, không hoàn khi trả một phần. Ba mã không cộng dồn và đều còn hạn, đủ nguồn lực:

- U: công khai, giảm 10% trên hàng S1 nếu S1 từ 1.000.000đ, tối đa 100.000đ.
- P: quyền cá nhân của K77, giảm 150.000đ trên S1 nếu S1 từ 1.000.000đ.
- E: quyền cá nhân cấp cho K77 sau một đơn giao đủ, giảm cố định 50.000đ riêng A nếu A từ 500.000đ.

Mọi mã phân bổ theo tỷ trọng tiền của tập hưởng; P bảo lưu ưu đãi cho phần giữ khi trả sau mua, không cấp lại lượt từ trả một phần. Đơn D2 dùng P, đã thu/giao đủ. Khách được chấp thuận trả một A, chưa có hoàn trước đó.

Yêu cầu: (a) tính tổng cần trả theo từng mã và chọn phương án thấp nhất; (b) tính phân bổ của P và tiền hoàn một A, cùng số còn giữ; (c) ở nhánh độc lập trước nhận đơn, K77 bớt một A thì cả ba mã còn đủ điều kiện không, tổng là bao nhiêu; (d) nêu kết quả khi K88 nhập P hoặc kết quả hoàn cho D2 được gửi hai lần.

<details>
<summary>Tự đối chiếu Bài 2</summary>

1. **Câu a:** S1 bằng 1.000.000đ, A bằng 500.000đ, toàn bộ tiền hàng 1.200.000đ. U giảm 100.000đ, tổng 1.120.000đ. P giảm 150.000đ, tổng 1.070.000đ. E giảm 50.000đ, tổng 1.170.000đ. P có tổng thấp nhất nếu K77 chọn và mọi quyền được giữ thành công. Không cộng các mức giảm.
2. **Câu b:** A và B cùng có tiền nền 500.000đ nên nhận mỗi dòng 75.000đ giảm. A thực trả 425.000đ cho hai chiếc, mỗi chiếc 212.500đ; B 425.000đ, C 200.000đ, phí 20.000đ. Hoàn một A là 212.500đ. Số còn giữ là 857.500đ, bằng A còn 212.500 + B 425.000 + C 200.000 + phí 20.000. Không xét lại ngưỡng để giảm tiền hoàn của D2.
3. **Câu c:** Trước nhận, S1 còn 750.000đ, A còn 250.000đ, không mã nào đạt ngưỡng riêng. Toàn giỏ tiền hàng 950.000đ, cộng phí 20.000đ thành 970.000đ, cần khách xác nhận. Đây là giỏ mới, không phải khoản còn giữ của D2.
4. **Câu d:** K88 không có quyền cá nhân P nên không được áp, không nhận thông tin chủ sở hữu K77. Kết quả hoàn lặp vẫn một khoản thành công 212.500đ cho cùng nghĩa vụ. Không cấp lại lượt P hoặc làm tăng lượng hàng trả thêm chỉ vì thông báo lặp.

</details>

### Bài 3. Thiết kế ca cấp theo sự kiện, tranh quyền và tiền đến muộn

Chương trình độc lập PR3 thưởng một quyền cá nhân không chuyển nhượng cho người mua sau **đơn đầu giao đủ**, một quyền cho mỗi người/chương trình. Hạn dùng tính từ thời điểm cấp có thẩm quyền. Quyền có một lượt. Mã không giữ khi chỉ xem giỏ; quyền được giữ có hạn khi yêu cầu đặt đơn được chấp nhận xử lý. Trong ca này, đơn được nhận phải đồng thời giữ được toàn bộ hàng và lượt; quyền đã nhận được tiêu thụ khi xác nhận thu tiền thành công trong hạn. Nếu giữ đã kết thúc trước khi có tiền, không tự phục hồi đơn; mọi khoản thực thu tới muộn được ghi nhận để xử lý nghĩa vụ hoàn một lần. Hủy xác nhận giao đủ của đơn gốc chỉ thu hồi quyền chưa dùng, không đang giữ; quyền đã cam kết được xử lý riêng, không sửa hồi tố tiền.

Các sự kiện:

- N1 thông báo đơn O3 của người mua K3 đã thu tiền, chưa giao đủ.
- N2 và N3 là hai thông báo khác mã, cùng xác nhận O3 là đơn đầu giao đủ.
- Sau cấp EN3, K3 có hai yêu cầu mua R3/R4 khác nhau cùng tranh một lượt; mỗi giỏ riêng đều đủ điều kiện.
- R3 thắng, R4 không giữ được quyền. R3 sau đó hết hạn giữ và được xác nhận kết thúc đúng chính sách. Một khoản thực thu 450.000đ của R3 tới sau khi kết thúc; cùng kết quả tiền được gửi lại. Không có khoản thu hoặc hoàn nào khác cho R3 trong ca này.

Yêu cầu: (a) xác định N1/N2/N3 tạo mấy quyền; (b) viết kết quả cho R3/R4 và yêu cầu gửi lại R3 cùng nội dung so với đổi nội dung; (c) mô tả tiền đến muộn, số lần hoàn và việc không tự phục hồi đơn; (d) thêm hai ca cho người khác biết chuỗi và cho căn cứ giao đủ bị sửa ở hai trạng thái quyền khác nhau.

<details>
<summary>Tự đối chiếu Bài 3</summary>

1. **Câu a:** N1 chưa đủ mốc cấp, không tạo quyền. N2 xác nhận căn cứ đủ thì tạo EN3 nếu K3 chưa có quyền của PR3; N3 không tạo quyền thứ hai dù mã thông báo khác. Vì đơn vị cấp là người/chương trình và gắn căn cứ O3, hệ thống phải đối chiếu cả chính sách này, không chỉ mã thông báo.
2. **Câu b:** Một lượt chỉ có một giao dịch giữ hợp lệ. R3 có giữ và hạn; R4 không được giảm theo quyền đã bị giữ, không bị gọi thành một đơn thành công. Gửi lại R3 cùng nội dung nối kết quả R3, không tạo giữ mới hoặc gia hạn. Đổi giỏ/nội dung với R3 phải bị nhận diện xung đột, không được kế thừa quyền của nội dung cũ. Khi R3 kết thúc, quyền được giải quyết một lần theo chính sách; ca không cho phép nhân lượt do sự kiện hết hạn lặp.
3. **Câu c:** Tiền tới muộn được ghi là một khoản thực thu của giao dịch đã kết thúc, không làm đơn hoặc tồn sống lại. Theo chính sách đã cho, có một nghĩa vụ hoàn đúng khoản thực thu cần hoàn, liên kết cùng tham chiếu; thông báo lặp không thu/hoàn lần hai. Chỉ báo đã hoàn sau bằng chứng thành công; không tạo lệnh hoàn mới khi một lần xử lý chưa rõ. Nghĩa vụ hoàn của ca này là 450.000đ, đúng khoản thực thu tới muộn; trước xác nhận thành công chưa ghi đã hoàn, sau kết quả lặp lũy kế hoàn vẫn chỉ 450.000đ.
4. **Câu d:** Ca thứ nhất: K4 biết chuỗi EN3 nhưng không phải K3, bị từ chối áp theo quyền cá nhân mà không được thấy hồ sơ K3. Ca thứ hai tách hai nhánh độc lập: khi quyền chưa dùng/không giữ và xác nhận giao đủ bị hủy, thu hồi quyền cho lần mới; khi quyền đã cam kết cho một giao dịch, không tự sửa tổng hoặc thu thêm, chuyển sang quy trình xử lý có thẩm quyền và giữ lịch sử liên kết. Không ghép hai nhánh thành một chuỗi trạng thái để vừa thu hồi vừa tiêu thụ cùng quyền.

</details>

### Bài 4. Thiết kế quyền theo sự kiện khi đổi chuỗi và người trả hộ

Bộ dữ kiện độc lập: chương trình PR4 cấp một quyền cá nhân EN9 cho **người mua K9** sau đơn đầu O9 được xác nhận giao đủ. Hai thông báo N9a/N9b có mã khác nhau nhưng cùng căn cứ O9. Đơn vị cấp là một quyền cho mỗi người/chương trình. EN9 không chuyển nhượng, có một lượt; hiệu lực từ 09:00 ngày 01/12 đến trước 09:00 ngày 08/12, cùng múi giờ Asia/Ho_Chi_Minh. Mã A9 bị lộ được thay bằng B9 trỏ cùng EN9; A9 ngừng dùng cho yêu cầu mới. Hạn của EN9 không thay đổi khi đổi mã hoặc nhận thông báo lặp. Người trả hộ không phải chủ quyền: K10 có thể trả hộ đơn của người mua K9 theo chính sách mẫu, nhưng không được dùng EN9 khi K10 trở thành người mua.

PR4 giảm 100.000đ trên hàng S1 nếu hàng S1 từ 800.000đ, không cộng mã khác. Giỏ G4 gồm A hai chiếc giá 300.000đ/chiếc, B một chiếc 400.000đ, đều S1; C một chiếc 200.000đ của S2. Không có giảm trước mã hay thuế cộng riêng. Phí giao cố định 20.000đ, không hoàn khi trả một phần. Giảm phân bổ theo tỷ trọng tiền S1. Mọi tài nguyên đủ ở ca cơ sở; chấp nhận nguyên giỏ phải đồng thời giữ đủ hàng và EN9, xem trước không chiếm lượt. D4 dùng B9 đã thu/giao đủ; chấp thuận trả một A, bảo lưu ưu đãi gốc, chưa có hoàn; trả một phần không cấp lại lượt.

Nếu căn cứ O9 bị hủy xác nhận giao đủ, thu hồi EN9 khi chưa dùng và không đang giữ. Quyền đã cam kết cho D4 được xử lý riêng, không tự sửa tiền D4. Các nhánh dưới đây độc lập.

Yêu cầu:

1. Viết hồ sơ quyền ngắn gắn nguồn cấp, chủ thể, mã thay thế, hạn và đơn vị chống cấp lặp.
2. Tính tổng G4, phân bổ xuống dòng/lượng; tính hoàn một A và phần tiền giữ lại. Ở nhánh trước nhận đơn, bỏ một A thì kết quả mã/tổng mới là gì?
3. Lập bảng quyết định ít nhất sáu dòng cho N9a/N9b; A9/B9; K10 biết B9; người trả hộ; đổi người mua; đúng mốc hết hạn; thu hồi trước dùng và sau cam kết.
4. Viết hai tiêu chí Given–When–Then cho gửi lại yêu cầu nhận D4 và kết quả hoàn D4; phân biệt chưa rõ kết quả với thành công.

<details>
<summary>Tự đối chiếu Bài 4</summary>

1. **Yêu cầu 1:** Hồ sơ ghi PR4, EN9, chủ thể mua K9, căn cứ O9 giao đủ, đơn vị cấp người/chương trình, một lượt và không chuyển nhượng; khoảng hiệu lực đầu đóng/cuối mở theo múi giờ đã cho. A9 và B9 là hai phương tiện của cùng EN9, A9 không còn dùng cho lần mới. N9a/N9b phải nối cùng căn cứ/quyền; đổi chuỗi hoặc phát lại không sinh EN mới, không làm mới hạn. Người trả hộ là vai trò thanh toán riêng, không phải phép chuyển quyền.
2. **Yêu cầu 2:** S1 bằng 1.000.000đ, đạt ngưỡng; giảm 100.000đ chia A 60.000đ và B 40.000đ. A thực trả 540.000đ, mỗi chiếc 270.000đ; B 360.000đ, C 200.000đ, phí 20.000đ; tổng 1.120.000đ. Hoàn một A theo D4 là 270.000đ, phần giữ 850.000đ = A còn 270.000 + B 360.000 + C 200.000 + phí 20.000. Nhánh bỏ A trước nhận có S1 700.000đ dưới ngưỡng, không giảm; tiền hàng 900.000đ cộng phí thành 920.000đ và cần xác nhận mới. Không dùng 920.000đ để suy khoản hoàn của D4.
3. **Yêu cầu 3 — bảng quyết định mẫu:**

| Điều kiện/sự kiện | Kết quả quan sát được |
|---|---|
| N9a/N9b cùng xác nhận O9 đủ mốc | Một EN9 của K9; giữ đúng hạn gốc, không cấp hai lần |
| A9 sau thay mã | Không dùng cho yêu cầu mới; hỗ trợ thay mã không cấp thêm lượt |
| K9 chọn B9 trước hạn, đúng giỏ, đủ tài nguyên | Đề xuất giảm; chỉ cam kết khi giữ và nhận thành công; không còn lượt độc lập ở A9 |
| K10 biết B9 và là người mua | Không áp quyền K9, không tiết lộ hồ sơ K9 hoặc O9 |
| K9 là người mua, K10 chỉ trả hộ | Không chuyển EN9 cho K10; tiếp tục xét quyền K9 và chính sách thanh toán đã cho |
| Đổi người mua từ K9 sang K10 trước nhận | Đánh giá lại, bỏ giảm trái quyền; trình bày tổng mới và yêu cầu xác nhận |
| Yêu cầu mới đúng 09:00 ngày 08/12 | EN9 hết hiệu lực theo đầu đóng/cuối mở; thông báo lặp không cứu hạn |
| O9 bị hủy xác nhận, EN9 chưa dùng/không giữ | Thu hồi cho lần mua mới; B9 không làm sống lại quyền |
| O9 bị sửa sau EN9 đã cam kết cho D4 | Giữ lịch sử D4; xử lý có thẩm quyền riêng, không tự tăng giá/thu thêm |
| D4 trả một A và nhận kết quả hoàn lặp | Quyền hoàn 270.000đ; một kết quả thành công, không cấp lại lượt EN9 |

4. **Yêu cầu 4:** **GWT nhận đơn:** Given R4 đã nhận D4 cùng G4 và tổng 1.120.000đ; When gửi lại R4 cùng nội dung; Then nối đúng D4 và trạng thái hiện hành, không tạo giữ, đơn hoặc thu mới; đổi lượng với cùng R4 phải báo xung đột. **GWT hoàn:** Given RF4 là nghĩa vụ 270.000đ cho một A và lần xử lý chưa rõ kết quả; When chưa có xác nhận thì chỉ ghi đang xử lý, không tạo nghĩa vụ mới cho cùng phần tiền; When nhận thành công rồi lặp cùng kết quả thì chỉ ghi một khoản thành công 270.000đ, còn giữ 850.000đ. Chưa rõ không phải thất bại chắc chắn, còn gửi lệnh không phải đã hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã cá nhân cấp sau một sự kiện không cần bị ép chọn giữa “cá nhân” và “sự kiện”?
2. Một mã có chuỗi riêng và được gửi bằng email riêng đã đủ chứng minh chỉ người nhận có quyền chưa?
3. Vì sao chống trùng theo mã thông báo có thể vẫn cấp hai quyền cho một đơn giao đủ?
4. Khi cùng EN có mã cũ và mã thay thế, giới hạn lượt và hạn dùng phải bám đối tượng nào?
5. Người dùng đúng chủ quyền nhưng trạng thái lượt chưa kiểm được nên nhận kết luận gì, và vì sao?
6. Vì sao hoàn một phần theo thực trả không đồng nghĩa khôi phục mã hoặc chạy lại mọi ưu đãi hiện tại?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Hai tên gọi trả lời hai câu hỏi khác nhau: người nào có quyền và căn cứ nào làm phát sinh quyền. Giữ cả hai giúp kiểm chủ thể mà vẫn chứng minh được mốc cấp, không làm mất điều kiện.
2. Chưa đủ. Chuỗi riêng có thể là mã cho người cầm được chuyển nhượng; gửi riêng có thể chỉ phát một mã công khai. Cần hợp đồng chủ thể/chuyển quyền và quyết định cấp thật, không suy từ kênh thông báo.
3. Cùng căn cứ có thể được gửi qua hai thông báo khác mã. Phải nhận diện đơn vị cấp mà chương trình đã chọn, chẳng hạn người/chương trình hoặc đơn đủ điều kiện/chương trình, cùng liên kết nguồn; khóa tin nhắn riêng không bảo vệ đủ phạm vi đó.
4. Bám cùng quyền gốc và giới hạn chương trình/chủ thể đã chốt, không mỗi chuỗi một lượt/hạn mới. Thay mã chỉ đổi phương tiện sử dụng, nếu không sẽ nhân quyền khi mã bị lộ.
5. Chưa xác định, không mặc định đạt hoặc hết lượt. Hệ thống còn thiếu bằng chứng để cam kết; khách có thể kiểm tra lại hoặc chủ động chọn phương án khác với tổng được xác nhận mới.
6. Hoàn xử lý tiền của đúng dòng/lượng đã mua và phân bổ gốc; khôi phục quyền là quyết định riêng theo sự kiện và chính sách. Chạy lại giỏ mới có thể thu hồi lợi ích ngoài cam kết, còn cấp lại cả lượt có thể làm hưởng lặp.

</details>

## Checklist nghiệm thu

- [ ] Ma trận phân loại giữ riêng phạm vi người dùng, nguồn cấp, chuỗi và cách kích hoạt; có ca sự kiện đồng thời là quyền cá nhân.
- [ ] Hồ sơ phân biệt chương trình, mã, lần cấp, quyền, đánh giá giỏ và lần sử dụng; đổi chuỗi không tạo thêm quyền.
- [ ] Chủ thể được kiểm từ nguồn có thẩm quyền; người nhận hàng/người trả hộ không tự thay chủ quyền.
- [ ] Có ca đổi tài khoản trên giỏ cũ và ca người không được cấp biết chuỗi; không rò hồ sơ của chủ khác.
- [ ] Mốc sự kiện cấp và đơn vị chống lặp rõ ràng; nhiều thông báo khác mã cùng căn cứ không cấp lặp hay kéo dài hạn.
- [ ] Hạn nhận, hạn dùng và hạn hoàn tất giữ được phân biệt; kiểm đúng dấu bằng và múi giờ ở biên.
- [ ] Tập góp ngưỡng, tập nhận giảm và trần được tính đúng dòng/nhà bán/lượng; mã chưa chọn không bị tiêu thụ.
- [ ] Xem trước, giữ có hạn và dùng được chấp nhận có trạng thái riêng; tranh lượt/quỹ/tồn không tạo hai cam kết vượt quyền.
- [ ] Gửi lại cùng mã/nội dung nối kết quả cũ; thay nội dung bị phát hiện, không thêm giữ, thu hoặc gia hạn.
- [ ] Kết quả tiền chưa rõ giữ cùng nghĩa vụ/tham chiếu để đối soát; không ghi thành công hoặc giải phóng quyền chỉ vì timeout.
- [ ] Hoàn một phần đối chiếu thực trả lịch sử và hoàn lũy kế; khôi phục lượt/căn cứ cấp không bị suy từ số tiền hoàn.
- [ ] Có hai ca độc lập cho sửa căn cứ cấp trước dùng và sau cam kết; không tự tăng giá đơn đã nhận.

## 11. Kết luận và gói bàn giao

Một bộ phân tích hoàn chỉnh không dừng ở việc gắn nhãn “public”, “private” hay “event”. Nó cần chứng minh được ba tầng: **căn cứ được cấp**, **quyền dùng trong lần mua hiện tại** và **quyền lợi đã được cam kết ở từng dòng đơn**.

Gói bàn giao nên chứa ma trận phân loại nhiều trục; hồ sơ chương trình/mã/quyền; chính sách chủ thể và chuyển nhượng; định nghĩa sự kiện cấp cùng đơn vị chống lặp; thời hạn và vòng đời giữ/dùng/khôi phục; bảng quyết định cho giỏ; bản tính phân bổ; ca tranh quyền, gửi lại và tiền tới muộn; cùng bằng chứng hoàn một phần từ lịch sử. Những dữ kiện chưa xác định phải được chỉ tên thay vì điền ngầm một chính sách thuận tiện.

Nhờ tách rõ các lớp này, cửa hàng có thể đổi cách phát mã mà không vô tình nhân quyền, giải thích điều kiện mà không lộ chủ mã khác và xử lý trả từng phần mà vẫn đối chiếu được tiền của khách.

## Tài liệu tham khảo

Các nguồn dưới đây dùng đối chiếu khái niệm và lựa chọn cấu hình; mô hình EN, chính sách giữ/thu hồi cùng các phép tính trong bài là thiết kế của cửa hàng giả định, không phải toàn bộ mặc định Shopify.

1. [Shopify Help Center — Amount off discounts](https://help.shopify.com/en/manual/discounts/discount-types/percentage-fixed-amount): Tra cứu điều kiện khách hàng, phạm vi hàng, giới hạn sử dụng và quyền kết hợp khi cấu hình giảm tiền/tỷ lệ.
2. [Shopify Help Center — Managing and editing discounts](https://help.shopify.com/en/manual/discounts/managing-discounts): Đối chiếu việc quản lý mã và liên kết chia sẻ; kênh phát mã cần được phân biệt với điều kiện người được hưởng.
3. [Shopify Help Center — Triggers in Shopify Flow](https://help.shopify.com/en/manual/shopify-flow/reference/triggers): Tra cứu danh mục sự kiện khởi phát để phân biệt tên sự kiện nền tảng với mốc nghiệp vụ đủ điều kiện cấp.
4. [Shopify Help Center — Creating and managing marketing automations](https://help.shopify.com/en/manual/promoting-marketing/create-marketing/shopify-messaging/marketing-automations/create): Đối chiếu thông điệp ưu đãi được gửi theo hành động của khách; thiết kế vẫn phải tách gửi tin khỏi việc cấp và sử dụng quyền.
