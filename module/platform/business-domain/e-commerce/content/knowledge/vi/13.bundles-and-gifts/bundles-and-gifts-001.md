# Phân biệt bộ đóng sẵn, bộ tự chọn và ưu đãi mua kèm

> **Trọng tâm bài học:** Phân biệt khách đang mua một bộ cố định, một cấu hình tự chọn hay các phần mua có quan hệ ưu đãi, rồi theo đúng đối tượng đó để tính tiền, giữ hàng và xử lý trả một phần. **Nguyên tắc cốt lõi:** Cùng ảnh, cùng SKU thành phần hoặc cùng tổng phải trả không chứng minh cùng cam kết; mọi quyền lợi phải truy được về nhóm, dòng và phần lượng đã được khách xác nhận.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân loại một đề xuất bán vào bộ đóng sẵn, bộ tự chọn, mua kèm hoặc mô hình lai bằng quyền lựa chọn và đối tượng cam kết.
2. Xác định định danh nhóm bộ, vai trò thành phần và phần lượng tạo quyền hoặc hưởng quyền mua kèm mà không gộp mất khác biệt.
3. Tính tổng phải trả và phân bổ lịch sử cho từng thành phần qua giảm bộ, giá mua kèm và mã giỏ; đối chiếu được tổng phân rã.
4. Viết tiêu chí nghiệm thu khi hai khách tranh tài nguyên cuối, gửi lại yêu cầu hoặc thay cấu hình nhưng giữ nguyên tổng tiền.
5. Thiết kế kết quả trả một phần, theo dõi nghĩa vụ hoàn và xử lý hàng nhận lại mà không tính lại giỏ cũ hay tự tạo tồn bộ.

## 1. Cùng xuất hiện nhiều món nhưng khách đang mua ba loại cam kết khác nhau

Một trang bán hàng có thể đặt bình nước và túi đựng cạnh nhau dưới tên “combo”. Tuy nhiên, khách có thể đang mua một hộp đã đóng sẵn, tự chọn hai thành phần để tạo bộ, hoặc mua bình rồi được mua thêm túi với giá ưu đãi. Cách gọi trên giao diện giống nhau không làm ba giao dịch có cùng quy tắc giá, tồn kho, hủy hay hoàn tiền.

Người phân tích nghiệp vụ cần xác định **đối tượng được bán và quan hệ giữa các phần lượng**, trước khi quyết định bố trí nút chọn hoặc ghi một tổng giá. Nếu chỉ ghi “combo gồm A và B”, đội phát triển vẫn chưa biết cửa hàng giữ một hộp hay giữ hai SKU, khách có được đổi màu B không, bỏ A có làm B đổi giá không, và khi B bị lỗi phải hoàn bao nhiêu.

Bài học tập trung vào ba mô hình:

- **Bộ đóng sẵn:** một cấu hình cố định đã được cửa hàng chuẩn bị để bán như một đơn vị. Trong ví dụ chính, bộ có SKU riêng và tồn kho hộp riêng.
- **Bộ tự chọn:** khách chọn các thành phần trong những vai trò và giới hạn được phép; lựa chọn tạo ra một cấu hình mua cụ thể trước khi chấp nhận đơn.
- **Ưu đãi mua kèm:** món chính và món kèm vẫn là các phần mua riêng; một quan hệ đủ điều kiện làm phát sinh giá hoặc lợi ích cho đúng lượng món kèm.

Đây là các mô hình để phân tích, không phải khẳng định mọi nền tảng thương mại điện tử mặc định xử lý như nhau. Một doanh nghiệp có thể gọi tất cả là combo hoặc sử dụng cấu hình lai. Đặc tả cần gọi đúng cơ chế bên trong, ghi rõ chính sách mẫu và giữ nhất quán từ dòng giỏ tới xử lý sau mua.

Kết thúc bài, người học phải có thể phân loại một đề xuất bán, chỉ ra điều kiện cấu hình hợp lệ, xác định giá và tài nguyên phải giữ, rồi viết được kết quả hủy hoặc hoàn từng phần có thể kiểm chứng. Không cần nhắc lại các kỹ thuật BA chung; trọng tâm là quyết định nghiệp vụ riêng của việc bán nhiều thành phần liên quan.

## 2. Phân loại bằng đối tượng giao dịch, không bằng hình thức trình bày

### 2.1. Ma trận phân biệt nền tảng

| Câu hỏi | Bộ đóng sẵn | Bộ tự chọn | Ưu đãi mua kèm |
|---|---|---|---|
| Khách đang chọn gì? | Số bộ và các lựa chọn thực sự được cửa hàng cho phép ở cấp bộ | Một cấu hình gồm các lựa chọn theo từng vai trò | Món chính và quyết định có mua thêm món kèm hay không |
| Thành phần cố định ở đâu? | Phiên bản cấu hình bộ do cửa hàng công bố | Kết quả lựa chọn đã kiểm tra của từng bộ | Quan hệ điều kiện giữa lượng món chính và lượng được hưởng |
| Một dòng giao diện có đủ định danh không? | Cần mã bộ, phiên bản và quy cách | Cần mã nhóm bộ cùng các SKU, lượng và tùy chọn đã chọn | Cần dòng chính, dòng kèm và phần lượng được gắn quyền |
| Giá được xác định bằng gì? | Giá bộ hoặc một hợp đồng giá bộ đã chốt | Công thức theo các lựa chọn hoặc giá cố định của cấu hình hợp lệ | Giá riêng của từng món và lợi ích cho đúng lượng kèm |
| Tồn kho có thể nằm ở đâu? | Tồn SKU bộ riêng hoặc tồn thành phần theo mô hình được chọn | Thường cần kiểm từng thành phần; ví dụ bài này dùng tồn thành phần | Kiểm món chính và món kèm, đồng thời kiểm lượt/quỹ ưu đãi nếu có |
| Bỏ một món trước nhận đơn | Có thể là đổi sang một đề xuất bán khác, không còn đúng bộ | Có thể làm cấu hình thiếu vai trò hoặc cần tính lại giá | Có thể làm mất quyền mua kèm và cần báo giá mới |
| Hoàn sau mua | Theo chính sách bộ và phân bổ tiền lịch sử | Theo thành phần, cấu hình và chính sách đã cam kết | Theo tiền thực trả của lượng gốc và chính sách xử lý mất điều kiện sau mua |

Không dùng cột tồn kho như định nghĩa duy nhất. Một bộ cấu hình sẵn nhưng chỉ được lắp khi có đơn có thể trừ tồn thành phần, trong khi một bộ tự chọn có thể bị giới hạn thêm bởi năng lực đóng gói. Quy tắc phân loại vẫn bắt đầu từ quyền lựa chọn và đối tượng cam kết; mô hình tài nguyên là một trục cần ghi riêng.

### 2.2. Bốn dấu hiệu không đủ để kết luận

**Một thẻ sản phẩm không chứng minh một SKU tồn kho.** Thẻ “tạo bộ đi học” có thể đại diện cho nhiều cấu hình khách chưa chọn. Ngược lại, hộp có SKU riêng vẫn có thể hiển thị danh sách thành phần để khách hiểu hàng nhận được.

**Một giá gạch ngang không chứng minh bộ cố định.** Cửa hàng có thể so giá mua riêng của các lựa chọn hiện tại với giá của bộ tự chọn, hoặc nêu mức tiết kiệm khi mua kèm. Căn cứ so sánh phải đúng SKU, số lượng và điều kiện mua, không lấy giá của tổ hợp khác.

**Hai dòng trong giỏ không chứng minh mua độc lập.** Đó có thể là hai thành phần bắt buộc của cùng một bộ. Nếu xóa một dòng, toàn bộ cấu hình có thể mất tính hợp lệ dù dòng còn lại vẫn có giá.

**Một dòng có tiền 0đ không chứng minh là quà tặng.** Một nền tảng có thể dồn tiền lên dòng cha và để thành phần bằng không chỉ để trình bày. Quyền hoàn cần dựa vào mô hình tiền đã đặc tả, không suy từ vị trí hiển thị số tiền.

### 2.3. Trường hợp lai phải có tên rõ

Ví dụ, “chọn một trong ba hộp đóng sẵn rồi mua thêm túi với giá giảm” chứa cả bộ đóng sẵn và quan hệ mua kèm. Người học không cần ép toàn giỏ vào một nhãn duy nhất. Hãy mô hình hóa bộ là một đối tượng bán, rồi gắn một quan hệ mua kèm độc lập lên đối tượng đó nếu chương trình cho phép.

Tương tự, khách chọn màu cho SKU của **cả hộp** không mặc nhiên có quyền đổi riêng một món trong hộp. Nếu mỗi màu hộp tương ứng một cấu hình cố định khác nhau, đó vẫn có thể là những biến thể của bộ đóng sẵn. Phải chỉ ra đơn vị lựa chọn thật, không suy quyền từ ảnh minh họa.

## 3. Xác định định danh và quan hệ ở đúng cấp dòng, nhóm và phần lượng

### 3.1. Những định danh tối thiểu

| Đối tượng | Dữ kiện cần lưu | Lý do nghiệp vụ |
|---|---|---|
| Đề xuất bán | Mã bán, nhà bán, biến thể/quy cách, phiên bản chính sách | Cùng tên bộ nhưng khác nhà bán không phải cùng cam kết |
| Nhóm bộ trong giỏ | Mã nhóm, loại bộ, lượng bộ, các lựa chọn thuộc từng bộ | Không để thay đổi một cấu hình làm lẫn sang cấu hình khác |
| Thành phần | Mã vai trò, SKU, lượng theo một bộ, lựa chọn đã xác nhận | Biết đúng hàng cần giữ, giao và tiếp nhận trả |
| Quan hệ mua kèm | Dòng/nhóm làm điều kiện, lượng hỗ trợ, lượng kèm được hưởng | Tránh một món chính cấp quyền giảm vô hạn |
| Kết quả giá | Giá nền, lợi ích từng loại, phân bổ và phần dư | Tổng đúng nhưng phân bổ sai vẫn có thể hoàn sai |
| Quyền tài nguyên | Tài nguyên nào, lượng giữ, hạn, trạng thái | Tách quyền giữ tồn khỏi điều kiện xem trước |
| Dòng đơn đã nhận | Các định danh mua và chính sách, tiền lịch sử, lượng đã xử lý | Hủy/hoàn không phụ thuộc cấu hình đang bán hôm nay |

Mã nhóm bộ là quan hệ thương mại, không thay thế mã kiện giao. Một bộ có thể giao thành nhiều kiện theo chính sách cho phép; một kiện có thể chứa nhiều bộ. Không dùng mã kiện để suy cấu hình hoặc dùng mã bộ để kết luận đã giao đủ.

### 3.2. Khi nào được gộp dòng?

Hai bộ tự chọn cùng tên nhưng một bộ gồm bình đỏ và túi đen, bộ kia gồm bình xanh và nắp xanh, không nên bị gộp thành “hai bộ du lịch” rồi mất liên kết thành phần. Dù giao diện gọn lại, dữ liệu vẫn phải tái hiện được mỗi cấu hình và tiền của nó.

Với mua kèm, một khách mua ba túi, trong đó hai chiếc được hưởng giá kèm và một chiếc giá thường, cần phân biệt **phần lượng hai chiếc** với phần lượng còn lại. Có thể thể hiện bằng hai dòng hoặc bằng phân bổ có định danh phần lượng; không được chỉ lưu một đơn giá bình quân rồi xem mọi lần trả là tương đương nếu chính sách hoàn cần truy đúng quyền gốc.

Hai phần mua chỉ được gộp khi việc gộp không làm mất khác biệt về lựa chọn, quyền ưu đãi, giá đã nhận, điều kiện giao và quy tắc hủy/hoàn. Cùng SKU là điều kiện cần trong nhiều thiết kế, nhưng không phải điều kiện đủ.

### 3.3. Dòng cha và dòng con không được cộng tiền hai lần

Một cách trình bày có thể ghi bộ 350.000đ ở dòng cha và phân bổ 262.500đ cho A, 87.500đ cho B ở dòng con. Khi đó, hai con số con là phân rã của cùng 350.000đ, không phải khoản cộng thêm.

Đặc tả cần nêu dòng nào là nguồn tổng, dòng nào là phân rã và quy tắc đối chiếu. Tương tự, nếu dòng cha chỉ là nhãn còn tiền nằm ở các thành phần, không được cộng cả tổng dòng cha được suy ra vào tổng giỏ một lần nữa.

## 4. Bộ đóng sẵn: cố định thành phần, không cố định mọi cách vận hành

### 4.1. Hợp đồng của một bộ đóng sẵn

Trước khi nhận đơn, cần xác định:

1. Bộ gồm những SKU, biến thể và lượng nào; cấu hình có phiên bản hiệu lực nào.
2. Khách được chọn lựa gì ở cấp bộ; lựa chọn nào chỉ là mô tả, không phải quyền thay thế.
3. Giá bán của một bộ và quy tắc so sánh với mua lẻ.
4. Bộ được đáp ứng từ tồn hộp riêng hay được tạo từ tồn thành phần.
5. Có được mở hộp, thay thành phần, tách giao, hủy hoặc trả một phần không.
6. Cách phân bổ tiền nếu có một nghĩa vụ sau mua gắn với thành phần.

Trong ví dụ chính của bài, bộ đã đóng hộp có SKU P và tồn P riêng. Nếu tồn P bằng không nhưng kho còn A và B rời, cửa hàng **chưa có quyền nhận P** chỉ vì có đủ hai món, trừ khi tồn rời được chuyển thành bộ qua một quy trình đóng gói và ghi nhận tồn được phép. Tương tự, bán một P không tự trừ thêm A và B rời nếu chúng đã bị tiêu hao ở bước đóng hộp trước đó.

### 4.2. Không âm thầm thay thành phần

Giả sử P gồm bình đỏ và túi đen. Bình xanh còn hàng không cho phép nhân viên tự thay bình đỏ mà vẫn coi là giao đúng P. Nếu chính sách có phương án thay thế, phải xác định phạm vi khách đã đồng ý, tác động lên giá, quyền đổi trả và dữ liệu lưu lại.

Một thông báo “hàng tương đương” không đủ thay cho lựa chọn của khách. Khi phải thay cấu hình, cần một đề xuất mới được xác nhận hoặc một quyền thay thế đã có thật trong hợp đồng. Không sửa nội dung P trong danh mục rồi để đơn cũ tự đổi thành phần theo danh mục mới.

### 4.3. Bán nguyên bộ không có nghĩa nghĩa vụ sau mua luôn nguyên bộ

Doanh nghiệp có thể chỉ nhận trả tự nguyện nguyên bộ, nhưng vẫn có một quyết định khắc phục riêng cho thành phần lỗi. Bài học không đặt quy định pháp lý mặc định cho tình huống đó. Đặc tả phải phân biệt chính sách trả hàng đang áp dụng với quyết định khắc phục được phê duyệt cho đúng trường hợp.

Nếu chấp thuận hoàn tiền một thành phần, cần căn cứ tiền lịch sử hoặc công thức khắc phục đã được duyệt. Không tự lấy giá mua lẻ hôm nay để hoàn, cũng không mặc định thành phần có dòng hiển thị 0đ thì khách không có quyền lợi nào.

Hàng B được trả về từ một bộ đã mở không tự làm tồn P tăng một. Phải ghi nhận đúng đối tượng hàng nhận lại, trạng thái kiểm tra và khả năng tái đóng gói; quyền tiền của khách và quyền bán lại hàng là hai quyết định riêng.

## 5. Bộ tự chọn: sự tự do nằm trong một cấu hình có kiểm soát

### 5.1. Vai trò, lựa chọn và số bộ hoàn chỉnh

Một cấu hình mẫu yêu cầu:

- Vai trò **món chính**: chọn đúng một SKU từ A hoặc D.
- Vai trò **phụ kiện**: chọn đúng một SKU từ B hoặc C.
- Một đơn vị hàng không được dùng đồng thời để thỏa hai vai trò trong cùng một bộ.
- Mỗi bộ có một cấu hình cụ thể; mua hai bộ cho phép hai cấu hình khác nhau nếu cửa hàng đã công bố.

“Chọn hai món bất kỳ” khác với “chọn một chính, một phụ kiện”. Hai phụ kiện B và C có thể đủ số món nhưng không tạo một bộ hợp lệ theo cấu hình trên. Khi viết tiêu chí nghiệm thu, cần kiểm cả số lượng tổng và vai trò, thay vì chỉ đếm số lựa chọn đã bấm.

Nếu một SKU xuất hiện trong hai danh sách lựa chọn, phải xác định một đơn vị có được đảm nhận hai vai trò hay không. Không để bộ tự chọn tạo lợi ích hai lần chỉ vì cùng mã hàng thuộc hai tập dữ liệu.

### 5.2. Ba cách định giá không được pha lẫn

| Cách định giá | Cần chốt | Sai lầm cần tránh |
|---|---|---|
| Giá bộ cố định | Những cấu hình nào cùng giá; thành phần nào có phụ thu | Giữ giá thấp của cấu hình rẻ sau khi đổi sang lựa chọn có phụ thu |
| Tổng giá lựa chọn trừ lợi ích bộ | Giá nền từng lựa chọn; loại giảm; thứ tự; trần | Cộng thêm lợi ích bộ lần nữa ở dòng cha và dòng con |
| Giá theo cấu hình đã lập bảng | Mã cấu hình, hiệu lực và ngữ cảnh | Ghép giá của cấu hình không thực sự được chọn |

Ví dụ của bài dùng tổng giá hai lựa chọn rồi giảm 10% trên từng thành phần, không phụ thu khác. A+B có nền 400.000đ và giá bộ 360.000đ; D+C có nền 280.000đ và giá bộ 252.000đ. Nếu khách đổi A sang D, không được chỉ đổi ảnh mà giữ tổng 360.000đ hoặc giữ phân bổ của A.

### 5.3. Tồn và khả năng giao phải gặp nhau ở cùng cấu hình

Một bộ có đủ các thành phần trên toàn hệ thống chưa chắc có thể giao theo cam kết. Nếu A ở nơi có thể giao tới địa chỉ khách còn B chỉ có tại nơi không phục vụ địa chỉ đó, cửa hàng chưa chứng minh được cấu hình A+B có phương án đáp ứng hợp lệ.

Có thể cho tách giao nếu chính sách cho phép, nhưng phải tính tác động phí, thời hạn và sự đồng ý của khách. Không tự nâng phí hoặc biến một lần nhận thành hai lần mà vẫn coi báo giá cũ còn nguyên.

Trong lúc khách lựa chọn, danh sách “còn chọn được” chỉ là kết quả theo ngữ cảnh hiện tại. Nó chưa giữ tồn. Điểm nhận đơn phải kiểm và bảo vệ toàn bộ tài nguyên bắt buộc theo hợp đồng; nếu một thành phần thất bại, áp đúng chính sách toàn bộ hoặc mua phần còn lại sau xác nhận mới.

## 6. Ưu đãi mua kèm: quan hệ quyền lợi, không phải quyền mua vô hạn

### 6.1. Tách lượng tạo quyền và lượng được hưởng

Ví dụ, cứ một A hợp lệ được mua tối đa một B giá 60.000đ thay vì giá thường 100.000đ. Nếu khách mua hai A và ba B, chỉ hai B có thể hưởng giá kèm; B còn lại vẫn là mua thường nếu cửa hàng cho phép.

| Phần lượng | Nền tiền | Kết quả theo chính sách mẫu |
|---|---:|---:|
| Hai A | 2 × 300.000đ | 600.000đ |
| Hai B được gắn quyền kèm | 2 × 100.000đ | 120.000đ |
| Một B mua thường | 1 × 100.000đ | 100.000đ |
| Tổng trước ưu đãi giỏ khác | 900.000đ | 820.000đ |

Khoản lợi ích mua kèm là 80.000đ, không phải 120.000đ: mỗi B trong hai chiếc được giảm 40.000đ. Cần phân biệt giá phải trả của món kèm với tiền được giảm cho món đó.

Nếu có nhiều món kèm ứng viên, phải chốt khách chọn món nào, chọn rẻ nhất hay theo ưu tiên nào, tối đa bao nhiêu quyền và xử lý đồng hạng. Không tự thay món khách đã chọn chỉ để tạo tổng giảm lớn hơn nếu điều đó không nằm trong quyền lựa chọn đã công bố.

### 6.2. Món kèm không phải món bắt buộc nếu chính sách không nói vậy

Bỏ lời gợi ý mua B không được ngăn khách mua A khi A vẫn đủ điều kiện mua riêng. Nếu A chỉ được bán trong một bộ không tách, đó không còn là cùng quan hệ mua kèm tự nguyện trong ví dụ này.

Món kèm có thể là SKU cũng đang bán thường. Dữ liệu phải giữ vai trò của **lần xuất hiện hoặc phần lượng** trong giao dịch, không đổi toàn bộ SKU B thành “phụ kiện giá 60.000đ” cho mọi khách.

### 6.3. Khi món chính thay đổi

Trước nhận đơn, giảm hai A xuống một A làm số quyền kèm giảm từ hai xuống một. Khách cần thấy B nào mất lợi ích, tổng mới và lựa chọn bỏ B, mua B giá thường hoặc thay đổi giỏ. Chính sách xác định có giữ mã ứng viên để áp lại khi thêm A hay không; giữ ý định không đồng nghĩa giữ tài nguyên.

Sau khi đơn đã nhận và trả tiền, khách trả một A không được xử lý bằng cách mở giỏ hiện tại rồi tính lại mọi B như mua mới. Phải áp chính sách sau mua đã được cam kết: có bảo lưu ưu đãi phần giữ lại không, có yêu cầu trả cùng món kèm không, hay có điều chỉnh được phép theo cách nào. Bài mẫu chọn bảo lưu lợi ích trên phần hàng giữ lại; vì vậy tiền hoàn bám phân bổ gốc.

## 7. Tính giá và phân bổ: tổng bằng nhau vẫn có thể tạo quyền hoàn khác nhau

### 7.1. Đặt thứ tự các lớp tiền

Một hợp đồng mẫu có thể đi theo thứ tự:

1. Xác nhận cấu hình hoặc quan hệ mua kèm hợp lệ.
2. Chọn giá nền đúng SKU, nhà bán, kênh và lượng.
3. Tính lợi ích riêng của bộ hoặc mua kèm theo đúng phạm vi.
4. Xét điều kiện ưu đãi giỏ trên cơ sở đã quy định.
5. Phân bổ giảm giỏ về các đối tượng và thành phần đủ quyền.
6. Tính thuế/phí nếu thuộc tình huống, đối chiếu tổng và xác nhận với khách.
7. Lưu kết quả tiền đã nhận để dùng cho hủy, trả và hoàn sau mua.

Không coi đây là thứ tự chung bắt buộc cho mọi cửa hàng. Nếu ngưỡng ưu đãi dùng tiền trước giảm bộ, phải ghi đúng điều đó; nếu không được kết hợp, phải loại kế hoạch không hợp lệ trước khi hứa tổng.

Ví dụ xuyên suốt bên dưới giả định giá đều là số phải trả cho tiền hàng, không cộng thêm thuế, không có phí giao hoặc nguồn thanh toán khác. Đây là giả định tính toán để tách tác động của ba mô hình, không phải khẳng định thuế suất hoặc nghĩa vụ pháp lý ngoài đời.

### 7.2. Phân bổ tiền bộ đóng sẵn cần căn cứ đã công bố

Cửa hàng có thể quản trị tiền bộ ở cấp SKU P nhưng vẫn cần phân bổ nội bộ khi có nghĩa vụ theo thành phần. Bài mẫu dùng tỷ trọng giá mua riêng tại thời điểm nhận đơn: A 300.000đ và B 100.000đ, tức 75% và 25%.

Với P bán 350.000đ, phân bổ trước mã giỏ là A 262.500đ và B 87.500đ. Đây là cách phân bổ được chọn cho ví dụ, không phải một chuẩn duy nhất. Nếu giá tham chiếu không có căn cứ, không được tự sáng tác tỷ trọng để phục vụ hoàn tiền sau đó. Doanh nghiệp cần chọn và lưu căn cứ phù hợp trước khi nhận giao dịch.

### 7.3. Phân bổ lượng và phần dư

Nếu một bộ chứa hai đơn vị cùng SKU nhưng tiền phân bổ không chia hết, cần lưu quy tắc chia dư ổn định hoặc quyền hoàn lũy kế được xác định rõ. Không lấy vị trí dòng cuối trên màn hình để nhận phần dư, vì việc sắp xếp lại giỏ không được đổi tiền của khách.

Tổng tiền thành phần phải bằng tiền của bộ ở cùng lớp tính. Tổng tiền các dòng sau giảm phải bằng tổng tiền hàng của giỏ. Khi hoàn từng phần, tổng đã hoàn cộng quyền tiền còn lại và phần đang xử lý phải đối chiếu với phân bổ gốc, không tạo thêm một vòng phân bổ mới cho toàn bộ số đã dùng.

## 8. Sản phẩm mẫu: cùng bình và túi, ba đơn độc lập

### 8.1. Dữ kiện và chính sách cố định

Cửa hàng Mộc có một nhà bán S1 và bốn SKU mua lẻ:

| SKU | Mặt hàng | Giá mua lẻ mẫu |
|---|---|---:|
| A | Bình 500 ml, đỏ | 300.000đ |
| B | Túi đựng tương thích A, đen | 100.000đ |
| C | Nắp thay tương thích A | 80.000đ |
| D | Cốc 350 ml | 200.000đ |

Ba đề xuất được định nghĩa riêng:

- **P – bộ đóng sẵn:** một A và một B trong hộp cố định; bán 350.000đ; có tồn P riêng. Thành phần không được thay trước nhận đơn. Phân bổ tiền P theo tỷ trọng A:B bằng 75:25.
- **S – bộ tự chọn:** chọn đúng một món chính từ A/D và một phụ kiện từ B/C; giá bằng tổng giá mua lẻ các lựa chọn giảm 10%; dùng tồn từng thành phần. Cấu hình không chứng minh tương thích công năng ngoài dữ kiện đã nêu: nếu doanh nghiệp cần “mọi phụ kiện dùng được với mọi món chính”, phải bổ sung ràng buộc tương thích chứ không suy từ vai trò.
- **K – mua kèm:** một A cho phép tối đa một B giá 60.000đ; A vẫn 300.000đ; khách có thể mua A mà không mua B. D hoặc B không tự tạo thêm quyền kèm.

Mã GIAM10 giảm thêm 10% trên tiền hàng sau lợi ích bộ/mua kèm khi cơ sở đạt ít nhất 500.000đ; không có trần thấp hơn khoản giảm trong các giỏ mẫu; cho phép kết hợp cả ba loại đề xuất. Mọi tiền hàng trong ba giỏ đều góp ngưỡng và nhận mã. Với P, tính ở cấp bộ rồi phân bổ vào thành phần; không đưa cả P lẫn thành phần vào ngưỡng hai lần.

Cả ba đơn độc lập đều đã được khách xác nhận, giữ đủ tài nguyên, thu đúng tổng và giao đủ trước khi xét nhánh trả hàng. Chính sách mẫu bảo lưu các lợi ích đã nhận cho phần hàng giữ lại khi một phần trả được chấp thuận. Cho phép trả thành phần đối với S và K. Riêng P vốn bán nguyên hộp, tình huống giả định có một quyết định khắc phục được duyệt cho B lỗi, dùng đúng phân bổ gốc, không tự tạo quyền trả rời phổ quát.

Không cộng ba đơn để kiểm ngưỡng, tài nguyên hoặc tiền. Mỗi đơn là một phương án độc lập để người học so sánh mô hình.

### 8.2. Đơn P1: một P và một D

| Khoản | Tiền trước mã | Mã giỏ phân bổ | Thực trả |
|---|---:|---:|---:|
| Bộ P | 350.000đ | 35.000đ | 315.000đ |
| D mua riêng | 200.000đ | 20.000đ | 180.000đ |
| **Tổng** | **550.000đ** | **55.000đ** | **495.000đ** |

Phân rã 315.000đ của P sau mã:

- A: 315.000 × 75% = **236.250đ**.
- B: 315.000 × 25% = **78.750đ**.
- 236.250 + 78.750 = 315.000đ; không cộng lại phân rã vào tổng 495.000đ.

Nhận P1 cần giữ một P và một D. Không giữ thêm một A và một B rời trong mô hình tồn hộp của bài. Nếu P hết nhưng A/B rời còn, P1 chưa thể được nhận theo cùng đề xuất mà không có phương án đóng bộ hợp lệ.

Khi quyết định khắc phục B lỗi được duyệt, nghĩa vụ hoàn tiền hàng cho B là **78.750đ**. Sau kết quả hoàn thành công, tiền đã hoàn cộng phần giữ bằng 78.750 + 416.250 = 495.000đ. Tồn B nhận lại phải qua quy trình kiểm tra; không tự tăng P.

### 8.3. Đơn S1: một cấu hình A+B và một D mua riêng

| Thành phần | Giá nền | Giảm bộ | Sau giảm bộ | Mã giỏ phân bổ | Thực trả |
|---|---:|---:|---:|---:|---:|
| A trong bộ S | 300.000đ | 30.000đ | 270.000đ | 27.000đ | 243.000đ |
| B trong bộ S | 100.000đ | 10.000đ | 90.000đ | 9.000đ | 81.000đ |
| D mua riêng | 200.000đ | 0đ | 200.000đ | 20.000đ | 180.000đ |
| **Tổng** | **600.000đ** | **40.000đ** | **560.000đ** | **56.000đ** | **504.000đ** |

Nhận S1 cần giữ một A, một B và một D. D mua riêng không đồng thời làm món chính của bộ S đã chứa A. Nếu khách muốn D thay A trong bộ, đó là cấu hình khác cần đánh giá lại; không tái sử dụng cùng một đơn vị D cho hai phần mua.

Khi B trong bộ được chấp thuận trả, nghĩa vụ hoàn là **81.000đ**, không phải 100.000đ hay 90.000đ. Sau kết quả hoàn thành công, 81.000 + 423.000 = 504.000đ. Phần giữ được bảo lưu lợi ích theo chính sách mẫu, không bị tính lại thành giỏ chỉ còn A và D ở giá hiện tại.

### 8.4. Đơn K1: A, B mua kèm và D mua riêng

| Dòng | Giá mua lẻ | Lợi ích mua kèm | Sau mua kèm | Mã giỏ phân bổ | Thực trả |
|---|---:|---:|---:|---:|---:|
| A | 300.000đ | 0đ | 300.000đ | 30.000đ | 270.000đ |
| B kèm A | 100.000đ | 40.000đ | 60.000đ | 6.000đ | 54.000đ |
| D | 200.000đ | 0đ | 200.000đ | 20.000đ | 180.000đ |
| **Tổng** | **600.000đ** | **40.000đ** | **560.000đ** | **56.000đ** | **504.000đ** |

K1 và S1 cùng phải trả 504.000đ nhưng B của K1 có thực trả 54.000đ, còn B của S1 là 81.000đ. Vì vậy, không thể dùng tổng đơn giống nhau để kết luận hai cấu hình có cùng quyền hoàn.

Nếu khách trả B của K1 và được chấp thuận, nghĩa vụ hoàn **54.000đ**, còn giữ 450.000đ. Nếu xét một nhánh độc lập trả A, nghĩa vụ hoàn **270.000đ**, còn giữ 234.000đ; B vẫn giữ thực trả 54.000đ theo chính sách bảo lưu. Không cộng hai nhánh này như hai lần đã xảy ra trên cùng hồ sơ nếu đề bài chưa chỉ định chuỗi tiếp nối.

### 8.5. Thay giỏ trước nhận đơn là bài toán khác

Từ giỏ K ban đầu, nếu khách bỏ A **trước khi nhận đơn**, B mất giá kèm và về 100.000đ; D vẫn 200.000đ. Cơ sở mã chỉ còn 300.000đ, dưới ngưỡng 500.000đ, nên tổng mới là **300.000đ**, không phải 234.000đ của phần giữ sau khi trả A trong K1.

Khách phải được thấy chênh lệch giá và quyền mã trước khi chọn mua B+D. Hệ thống không tự tạo đơn mới thay khách chỉ vì các món còn lại vẫn bán được.

Nếu từ giỏ S khách bỏ B, cấu hình A một mình không còn là bộ S hợp lệ. Cửa hàng có thể đề xuất mua A riêng cùng D: nền 500.000đ, đủ dấu bằng của mã GIAM10, giảm 50.000đ, còn **450.000đ** theo các giả định mẫu. Nhưng đây là đề xuất mua riêng cần xác nhận mới, không phải tự giữ giảm bộ cho A.

### 8.6. Sản phẩm bàn giao đầu-cuối cho nhánh K1

Bảng dưới là bản đặc tả kết quả nghiệp vụ có thể dùng trực tiếp để thiết kế ca kiểm thử cho **riêng đơn K1**, không cộng tài nguyên hay tiền của P1 và S1. Giữ nguyên toàn bộ giá, GIAM10 và chính sách bảo lưu đã nêu ở 8.1; bổ sung trạng thái khởi đầu cho nhánh này: A khả dụng hai chiếc, B một chiếc, D hai chiếc và còn một suất mua kèm B. Hai khách cùng muốn mua một A, một B kèm và một D; cửa hàng chỉ nhận nguyên phương án đã xác nhận, không tự nhận A+D nếu B thất bại. Giả định điểm phân xử chọn yêu cầu R-K1 làm bên thắng; không quy định khách bấm trước chắc chắn thắng.

**Đầu ra giao dịch cần lưu:** mã đơn K1 liên kết R-K1 và phiên bản giỏ; ba dòng A một chiếc, B một chiếc hưởng quyền của A, D một chiếc mua riêng; phiên bản chính sách; tiền sau lợi ích 300.000/60.000/200.000đ; phân bổ GIAM10 30.000/6.000/20.000đ; thực trả 270.000/54.000/180.000đ; tham chiếu giữ một A, một B, một D và một suất kèm; tham chiếu khoản thu, lượng giao, hồ sơ trả và nghĩa vụ hoàn. Tổng tiền hàng được nhận là 504.000đ, không có dòng tổng nào được cộng thêm lần nữa.

| Mã | Given — Dữ kiện trước sự kiện | When — Sự kiện | Then — Kết quả và bằng chứng phải có |
|---|---|---|---|
| K-G01 | Giỏ K hợp lệ về cấu hình, mới được xem trước | Hiển thị báo giá 504.000đ | Lưu được căn cứ tính giá, nhưng không tuyên bố đã giữ B hoặc suất kèm; báo giá xem trước không tạo đơn hay khoản thu |
| K-G02 | R-K1 và yêu cầu khác R-K2 cùng tranh B cuối và suất kèm cuối; đều có xác nhận đúng báo giá | Điểm nhận đơn phân xử và chọn R-K1 | Chỉ K1 nhận cam kết A+B+D ở giá 504.000đ, bảo vệ một bộ tài nguyên của phương án K; A/D còn khả dụng mỗi loại một, B và suất kèm còn không. R-K2 không có đơn được nhận, nghĩa vụ thu hoặc giữ tạm còn treo; nếu muốn A+D phải báo phương án mới và có xác nhận |
| K-G03 | K1 đã nhận, phản hồi bị mất | R-K1 cùng nội dung được gửi lại | Trả đúng K1 với trạng thái hiện hành; vẫn một đơn, một tập quyền tài nguyên, một nghĩa vụ thu 504.000đ; không cấp thêm suất kèm hoặc gia hạn giữ ngoài cam kết |
| K-G04 | K1 đã nhận, quyền tài nguyên còn hiệu lực, chưa thu tiền | Khoản thu 504.000đ thành công rồi A, B và D lần lượt được giao đủ | Liên kết đúng khoản thu một lần; chứng cứ giao đủ từng dòng mới làm đơn giao đủ. Quyền giữ chuyển sang thực hiện không làm trừ tồn lần hai; phân bổ lịch sử vẫn 270.000/54.000/180.000đ |
| K-G05 | K1 đã thu và giao đủ; chưa hoàn; khách giữ A và D | Duyệt trả đúng một B mua kèm theo chính sách bảo lưu | Lập hồ sơ trả B và nghĩa vụ hoàn 54.000đ từ dòng gốc; phần giữ 450.000đ; chưa báo đã hoàn. Ghi nhận B nhận lại vào luồng kiểm tra riêng, không tự tạo suất mua kèm mới |
| K-G06 | Nghĩa vụ hoàn B 54.000đ đang chờ kết quả | Nhận kết quả hoàn thành công rồi nhận lặp chính kết quả đó | Chỉ một khoản hoàn thành công, hoàn lũy kế 54.000đ và lượng đã xử lý một B; 54.000 + 450.000 = 504.000đ. Kết quả lặp không tăng tiền hoàn, hàng trả hay quyền kèm |

**Nhánh ngoại lệ ngoài đường thành công:** Nếu R-K1 chưa được nhận mà B hoặc suất kèm đã bị một giao dịch khác chiếm, kết quả là không nhận nguyên phương án K, không thu 504.000đ và kết thúc giữ tạm đúng quy tắc. Không biến B thành giá thường rồi âm thầm nhận đơn. Nếu sau khi K1 đã nhận, khách dùng lại R-K1 nhưng thay SKU hoặc quan hệ dòng, phải báo xung đột nội dung; không dùng giá tổng bằng nhau để sửa K1. Tình huống tiền đến sau hủy phải theo nhánh ở mục 9.4, không được áp bước K-G04 như thể quyền giữ vẫn còn.

Bốn lựa chọn thiết kế và lý do:

1. **Lưu quan hệ mua kèm riêng với dòng hàng:** B giá 54.000đ sau mã phải truy được quyền gốc từ A. Nhờ vậy, hoàn B không bị lấy nhầm giá thường hoặc phân bổ 81.000đ của bộ S dù hai đơn cùng tổng.
2. **Bảo vệ đồng thời hàng và suất kèm ở điểm nhận:** Chỉ đủ tồn B chưa đủ căn cứ hứa giá kèm khi quyền chương trình đã hết. Một yêu cầu thua không để lại A/D giữ vô ích hoặc khoản phải thu cho phương án khách chưa chọn.
3. **Tách lần gửi khỏi ý định mua:** R-K1 là đường tra lại cùng giao dịch, không phải lệnh tạo một bộ quyền mới. Cấu hình và quan hệ dòng là một phần nội dung cần so sánh, tránh nhầm hai giao dịch chỉ vì tổng trùng nhau.
4. **Tách sự kiện hàng, nghĩa vụ tiền và kết quả hoàn:** Duyệt trả chứng minh quyền được hoàn, không chứng minh tiền đã về; B nhận lại cũng chưa chứng minh có thể bán lại. Đối chiếu các trạng thái riêng giúp xử lý phản hồi lặp mà không tăng tài nguyên hoặc tiền của khách lần hai.

## 9. Giữ tài nguyên, gửi lại và vận chuyển ở các điểm làm thay đổi quyền lợi

### 9.1. Một điểm chấp nhận phải bảo vệ đúng tập tài nguyên

```mermaid
flowchart TD
    A["Nhận ý định mua và phiên bản giỏ"] --> B{"Cùng mã yêu cầu đã có kết quả?"}
    B -->|"Cùng nội dung"| C["Trả kết quả của đúng giao dịch; không tạo giữ mới"]
    B -->|"Khác nội dung"| D["Báo xung đột; yêu cầu ý định hoặc phiên bản phù hợp"]
    B -->|"Chưa có"| E["Xác định loại đề xuất và cấu hình hoặc quan hệ kèm"]
    E --> F{"Cấu hình và quyền lợi hợp lệ?"}
    F -->|"Không hoặc chưa rõ"| G["Giải thích; không nhận theo tổng chưa có căn cứ"]
    F -->|"Có"| H["Tính tiền, kiểm phiên bản và xác nhận của khách"]
    H --> I{"Giữ đủ bộ hoặc từng thành phần cùng quyền ưu đãi?"}
    I -->|"Không"| J["Không tạo cam kết thiếu; kết thúc giữ tạm đúng chính sách"]
    I -->|"Có"| K["Nhận đơn, lưu lựa chọn, tiền và quyền lịch sử"]
    K --> L["Theo dõi thanh toán và phần hàng thực hiện"]
    L --> M["Hủy hoặc trả theo dòng, lượng và chính sách đã nhận"]
    M --> N["Theo dõi nghĩa vụ và kết quả hoàn; không hoàn lặp"]
```

Sơ đồ biểu diễn kết quả nghiệp vụ, không yêu cầu một cơ chế kỹ thuật cụ thể. “Giữ đủ” nghĩa là không để hai yêu cầu cùng được cam kết trên một tài nguyên duy nhất, không có nghĩa mọi kho, mọi phương thức tiền đều chạy trong một thao tác cơ sở dữ liệu.

Nếu triển khai cần nhiều bước phối hợp, phải có trạng thái trung gian, thời hạn và kết quả khi một bước không thành công. Không được trả “đơn đã nhận đủ ưu đãi” khi quyền mã hoặc một thành phần bắt buộc còn chưa rõ.

### 9.2. Hai khách cùng nhìn chiếc cuối

Giả sử P còn một hộp; A/B rời còn nhiều. Hai khách cùng đặt P. Kết quả phải có tối đa một hộp P được giữ hoặc phân bổ hợp lệ. Không chuyển khách thua sang A+B rời rồi thu giá khác mà không được khách xác nhận.

Với S, giả sử A còn một, B còn hai. Hai khách chọn A+B. Chỉ một cấu hình được chấp nhận với A cuối. Nếu người thua đổi sang D+B, đó là lựa chọn mới có thể đánh giá, không phải tự thay A bằng D.

Với K, có thể A còn nhưng B cuối hết hoặc quyền ưu đãi kèm hết. Khi đó phải phân biệt “không thể mua A” với “không thể thực hiện phương án kèm B”. Nếu khách vẫn muốn A riêng, báo lại tổng và xin lựa chọn theo luồng đã cho phép, không nói toàn bộ giỏ hết hàng.

### 9.3. Gửi lại và nội dung thay đổi

Một yêu cầu đã nhận K1 bị mất phản hồi, rồi khách bấm lại cùng mã và cùng nội dung: trả lại K1 cùng trạng thái hiện tại, không giữ thêm A/B, không tạo thêm quyền mua kèm, không thu lần hai.

Cùng mã yêu cầu nhưng đổi B thành C không còn là cùng nội dung. Cần nhận diện xung đột và đi qua một thay đổi được kiểm soát, không lấy kết quả cũ cho cấu hình mới hoặc âm thầm sửa K1.

Với bộ tự chọn, nội dung so sánh phải bao gồm từng lựa chọn và quan hệ nhóm, không chỉ tổng tiền. Hai cấu hình khác nhau có thể cùng tổng. Với mua kèm, cũng cần bảo toàn việc B nào được gắn quyền của A nào hoặc nhóm lượng tương ứng.

### 9.4. Thanh toán và vận chuyển không tự định nghĩa lại bộ

Giữ giá, giữ tồn, nhận đơn, thu tiền và giao đủ là các mốc khác nhau. Một khoản tiền đến không đủ căn cứ chứng minh bộ có thể giao; một nhãn “đang giao” không chứng minh mọi thành phần đã được khách nhận.

Nếu được phép tách giao S thành hai kiện, việc một kiện hoàn tất không làm kiện còn lại hoàn tất. Khi một thành phần chưa thể giao, xử lý đúng lượng bị ảnh hưởng và chính sách bộ: chờ, thay thế có xác nhận, hủy nhóm hoặc xử lý từng phần theo quyền đã cam kết.

Nếu quyền giữ đã kết thúc và đơn bị hủy trước khi tiền đến, ghi nhận tiền thực đến nhưng không tự khôi phục bộ, giữ lại chiếc cuối hay nhận ưu đãi đã hết. Theo dõi nghĩa vụ trả tiền phù hợp với khoản thu không còn giao dịch được thực hiện; chỉ báo đã hoàn sau khi có kết quả thực tế.

## 10. Tiêu chí nghiệm thu và bảng quyết định bàn giao

### 10.1. Bảng quyết định rút gọn

| Mã | Dữ kiện tại điểm quyết định | Kết quả phải quan sát được |
|---|---|---|
| Q01 | P đúng cấu hình, đủ tồn P | Đánh giá một đơn vị P; không giữ trùng A/B rời |
| Q02 | P hết, A/B rời đủ | Không coi P sẵn bán nếu chưa có quy trình chuyển thành bộ hợp lệ |
| Q03 | S đủ một món chính và một phụ kiện hợp lệ | Tạo cấu hình có định danh và tính tiền từ đúng lựa chọn |
| Q04 | S có hai phụ kiện nhưng thiếu món chính | Không nhận như bộ hoàn chỉnh |
| Q05 | S đổi lựa chọn, tổng có thể không đổi | Kiểm lại định danh, quan hệ, tồn, giá và xác nhận cần thiết |
| Q06 | K có hai A và ba B | Tối đa hai B hưởng giá kèm; phần còn lại có quyền/giá riêng |
| Q07 | B bị bỏ khỏi K trước nhận | A vẫn có thể mua riêng theo chính sách; tính lại tổng và mã |
| Q08 | A bị bỏ khỏi K trước nhận | B mất quyền kèm; không giữ ưu đãi như khi trả sau mua |
| Q09 | Một thành phần bắt buộc mất tồn ở điểm nhận | Không nhận cấu hình thiếu; không âm thầm thay hàng |
| Q10 | Yêu cầu cùng mã, cùng nội dung được gửi lại | Trả giao dịch cũ; không thêm đơn, giữ, ưu đãi hoặc thu tiền |
| Q11 | Cùng mã nhưng khác lựa chọn hoặc quan hệ nhóm | Phát hiện xung đột; không sửa cam kết cũ như một lần gửi lại |
| Q12 | Sau mua được duyệt trả một phần | Tính từ dòng/lượng và phân bổ lịch sử; xử lý quyền, tiền và hàng riêng |

### 10.2. Bộ tiêu chí kiểm chứng

1. **Phân loại đề xuất:** Cho ba trang có cùng ảnh A+B nhưng lần lượt là P, S và K. Khi mở giỏ, hệ thống lưu đúng đối tượng và quan hệ của từng loại, không chỉ lưu nhãn “combo”.
2. **Bất biến của P:** Cho P gồm A đỏ và B đen. Khi khách hoặc nhân viên đổi một thành phần ngoài quyền đã công bố, P cũ không bị chấp nhận như không có thay đổi.
3. **Tồn hộp riêng:** Cho P bằng không, A/B rời đều lớn hơn không. Khi đặt P, không nhận đơn từ tồn rời nếu chưa có chuyển đổi bộ được phép.
4. **Không trừ hai lần:** Cho một P được nhận theo mô hình tồn hộp. Khi giữ/phân bổ, P giảm quyền khả dụng một lần; A/B rời không bị giữ thêm cho cùng hộp.
5. **Vai trò S:** Cho cấu hình đòi một chính, một phụ kiện. Khi chọn B+C, không được coi là hợp lệ chỉ vì đã có hai món.
6. **Không gộp mất cấu hình:** Cho hai bộ S khác lựa chọn. Khi thay một lựa chọn của bộ thứ nhất, bộ thứ hai không đổi định danh, giá hay lượng giữ.
7. **Phạm vi K:** Cho hai A và ba B theo chính sách mẫu. Khi tính trước mã giỏ, tổng là 820.000đ và chỉ hai B có giá kèm.
8. **Tự nguyện mua thêm:** Cho A được bán riêng và K là đề xuất tự nguyện. Khi bỏ B, không chặn A với lý do thiếu bộ; báo tổng mới theo ngữ cảnh.
9. **Ngưỡng không đếm kép:** Cho giỏ P+D. Khi xét GIAM10, cơ sở là 550.000đ, không cộng thêm 400.000đ giá mua riêng của thành phần P.
10. **Đối chiếu ba đơn:** Theo dữ kiện mẫu, P1 bằng 495.000đ; S1 và K1 cùng bằng 504.000đ nhưng tiền B lần lượt là 78.750đ, 81.000đ và 54.000đ.
11. **Trước và sau cam kết:** Cho K bỏ A trước nhận, B+D có tổng mới 300.000đ. Với nhánh độc lập K1 trả A sau mua theo chính sách bảo lưu, hoàn 270.000đ và phần giữ 234.000đ.
12. **Chiếc cuối:** Cho hai yêu cầu cùng tranh A cuối cho S. Khi phân xử xong, tổng lượng A cam kết không quá một; bên thua không bị tự đổi sang D hoặc thu theo phương án mới.
13. **Quyền kèm và hàng:** Cho A đủ nhưng B hoặc suất ưu đãi không đủ. Khi nhận đơn, không cam kết giá kèm chưa giữ được; phương án mua A riêng cần tuân lựa chọn khách.
14. **Gửi lại:** Cho K1 đã nhận, phản hồi bị mất. Khi nhận lại cùng mã/nội dung, không tăng đơn, lượng giữ, lượt ưu đãi hoặc tiền thu.
15. **Xung đột cùng tổng:** Cho một mã yêu cầu cũ nhưng cấu hình khác có cùng tổng. Khi gửi lại, hệ thống phát hiện khác nội dung thay vì coi số tiền bằng nhau là cùng giao dịch.
16. **Hoàn lịch sử:** Cho S1 trả B được chấp thuận, sau đó giá B hiện tại đổi. Khi tính hoàn, nghĩa vụ vẫn 81.000đ theo dữ kiện gốc; không lấy giá mới hoặc dựng giỏ còn lại.
17. **Phản hồi hoàn lặp:** Cho một nghĩa vụ hoàn thành công rồi nhận cùng kết quả lần nữa. Hoàn lũy kế không tăng, lượng đã xử lý không tăng và không tự cấp quyền kèm mới.
18. **Nhận lại hàng và giao đủ:** Cho P1 được khắc phục B và B trở về kho kiểm tra. Khi ghi nhận, không tự tăng tồn P; nếu đơn khác tách giao, nhận một kiện không tự đánh dấu mọi thành phần đã giao.

Các tiêu chí cần bằng chứng ở mức dòng, nhóm và phần lượng, không chỉ ảnh chụp tổng. Phải biết bộ nào, SKU nào, lượng nào và phiên bản nào tạo ra kết quả.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hậu quả | Cách sửa đặc tả |
|---|---|---|
| Nhìn nhãn combo rồi dùng một cơ chế chung | Quyền chọn, giữ tồn và hoàn bị trộn | Phân loại theo cấu hình, đối tượng bán và quan hệ điều kiện |
| Mọi bộ cố định đều có tồn hộp riêng | Không bán được hàng có thể lắp, hoặc bán vượt tài nguyên | Ghi riêng mô hình tồn và bước tạo/đóng bộ |
| Có tồn thành phần thì tự hứa bộ đóng sẵn | Khách mua một hộp nhưng kho chưa có hộp hợp lệ | Chỉ dùng nguồn đáp ứng được phép và có bằng chứng |
| Chỉ kiểm đủ số món của S | Bộ thiếu vai trò hoặc không tương thích vẫn được nhận | Kiểm vai trò, lượng, tổ hợp và ràng buộc tương thích cần thiết |
| Một đơn vị hàng thỏa nhiều vai trò | Tạo nhiều bộ/quyền hơn lượng thật | Gắn vai trò vào phần lượng, chốt quy tắc tái sử dụng |
| Một món chính cấp giá kèm cho mọi B | Vượt quyền chương trình và mất tiền | Giới hạn lượng tạo quyền và lượng được hưởng |
| Dòng cha và dòng con đều được cộng | Tổng bị nhân đôi và ngưỡng sai | Chọn nguồn tổng, đánh dấu phân rã, kiểm bất biến cộng |
| Cùng tổng nghĩa là cùng cấu hình | Giao sai hàng, giữ sai tồn hoặc hoàn sai dòng | So định danh mua, vai trò, quyền và phân bổ, không chỉ số cuối |
| Giá 0đ ở thành phần nghĩa là không có quyền hoàn | Xóa nghĩa vụ của hàng đã được phân bổ tiền | Tách trình bày khỏi mô hình tiền và quyết định sau mua |
| Trả hàng thì dựng lại giỏ hôm nay | Thu hồi ưu đãi ngoài chính sách hoặc hoàn sai thực trả | Dùng dòng/lượng và chính sách lịch sử, tách thay giỏ trước nhận |
| Gửi lại tạo bộ hoặc lượt mã mới | Trùng giữ, đơn, quyền kèm hoặc khoản thu | Nối cùng ý định/nội dung với kết quả gốc và xử lý xung đột |
| Nhận lại một phụ kiện tự tăng một bộ hoàn chỉnh | Tồn bộ ảo và nhận đơn không thể giao | Kiểm hàng nhận lại, điều kiện tái bán và quy trình tái đóng bộ riêng |

## Bài thực hành

Các bài dưới đây độc lập với ba đơn P1, S1 và K1. Không dùng tồn hoặc tiền của một bài để cộng sang bài khác. Mọi giá là tiền hàng theo giả định của đề, không có thuế/phí hoặc nguồn tiền khác nếu chưa nêu.

### Bài 1. Phân loại cùng một trang “bộ học tập”

Có ba đề xuất:

- X bán hộp H gồm một bút xanh và hai vở ô ly; khách chỉ chọn số hộp; kho có tồn H riêng.
- Y cho khách chọn một bút từ ba màu và hai vở từ danh sách được phép; chỉ nhận khi đủ cấu hình; trừ tồn các lựa chọn.
- Z bán một bút riêng giá 30.000đ; mỗi bút cho phép mua tối đa hai vở giá 12.000đ/quyển thay vì 15.000đ; khách được bỏ qua vở.

Hãy trả lời:

1. Phân loại X, Y, Z và chỉ ra thông tin nào chứng minh phân loại.
2. X có tồn H bằng không nhưng bút/vở rời đủ. Có được nhận H ngay không theo dữ kiện hiện có?
3. Y có hai vở nhưng chưa chọn bút. Vì sao không thể coi cấu hình đủ?
4. Z có hai bút và năm vở. Tính tiền trước mọi ưu đãi khác, nêu lượng vở giá kèm và giá thường.
5. Nếu giao diện X hiện tiền ở dòng hộp và tiền phân rã ở thành phần, cần kiểm bất biến nào?

<details>
<summary>Tự đối chiếu Bài 1</summary>

1. X là bộ đóng sẵn vì cấu hình cố định, không có quyền chọn thành phần và có tồn H riêng. Y là bộ tự chọn vì khách hoàn thiện lựa chọn theo vai trò. Z là mua kèm vì bút bán riêng, vở là lựa chọn thêm có lượng hưởng phụ thuộc bút.
2. Chưa được nhận H từ tồn rời. Đề chưa cho quy trình chuyển tồn và đóng hộp; cần giữ đúng đề xuất H chứ không tự thay bằng hàng lẻ.
3. Y yêu cầu một bút và hai vở. Đủ hai vở chỉ thỏa vai trò vở, chưa thỏa cấu hình hoàn chỉnh. Nếu đề có ràng buộc màu/loại hoặc khả năng giao thì cũng phải kiểm đúng cấu hình.
4. Hai bút tạo tối đa bốn quyền vở giá kèm. Tiền bút 60.000đ; bốn vở kèm 48.000đ; một vở thường 15.000đ. Tổng **123.000đ**. Lợi ích so giá vở thường là bốn nhân 3.000đ = 12.000đ.
5. Tiền các thành phần ở cùng lớp phải bằng tiền hộp; tổng giỏ chỉ lấy một nguồn. Không cộng cả dòng hộp và các khoản phân rã như những khoản mua độc lập.

</details>

### Bài 2. Cùng tổng, khác phân bổ và khác thời điểm

Hai phương án độc lập dùng cùng A giá thường 300.000đ, B giá thường 100.000đ và D giá thường 200.000đ:

- S: A+B thành bộ tự chọn được giảm 10% cho hai thành phần; D mua riêng.
- K: A mua thường, B mua kèm giá 60.000đ; D mua riêng.

Mã M giảm 10% trên tiền sau lợi ích S/K nếu cơ sở đạt ít nhất 500.000đ, được kết hợp, không có trần thấp hơn khoản giảm. Phân bổ mã theo tỷ trọng tiền sau lợi ích trước mã. Hai đơn đã thu/giao đủ; chính sách bảo lưu ưu đãi phần giữ khi trả được duyệt. Không có hoàn trước đó.

1. Tính tổng phải trả của S và K; tính thực trả A, B, D của từng đơn.
2. Nếu B được duyệt trả, hai đơn có cùng nghĩa vụ hoàn không? Tính rõ.
3. Trong nhánh độc lập của K, trả A sau mua được duyệt. Tính khoản hoàn và tiền phần giữ.
4. Nếu bỏ A khỏi giỏ K trước nhận đơn, B về giá thường và điều kiện mã được xét lại. Tính tổng B+D mới và giải thích vì sao khác phần giữ ở câu 3.
5. Nếu giá B hiện tại tăng lên 120.000đ sau khi hai đơn đã nhận, kết quả câu 2 có đổi không?

<details>
<summary>Tự đối chiếu Bài 2</summary>

1. S: sau giảm bộ A 270.000đ, B 90.000đ, D 200.000đ; cơ sở 560.000đ; mã giảm 56.000đ, phân bổ 27.000/9.000/20.000đ. Thực trả **243.000/81.000/180.000đ**, tổng **504.000đ**. K: sau mua kèm A 300.000đ, B 60.000đ, D 200.000đ; mã phân bổ 30.000/6.000/20.000đ. Thực trả **270.000/54.000/180.000đ**, tổng cũng **504.000đ**.
2. Không cùng. Hoàn B của S là **81.000đ**, của K là **54.000đ**. Cùng tổng không làm tiền từng dòng giống nhau.
3. Hoàn A của K **270.000đ**. B và D giữ tổng 54.000 + 180.000 = **234.000đ** theo chính sách bảo lưu. Đây không phải một giỏ mới chỉ còn B+D.
4. Trước nhận đơn, B không còn điều kiện giá kèm, về 100.000đ; cộng D 200.000đ thành 300.000đ, không đạt mã M. Tổng mới **300.000đ** cần khách xác nhận. Khác câu 3 vì một bên là báo giá mới, một bên là quyền tiền của đơn đã nhận.
5. Không đổi. Quyền hoàn của hai đơn bám thực trả và chính sách lịch sử. Giá mới chỉ có thể tác động lần mua mới, không tự sửa phân bổ của đơn cũ.

</details>

### Bài 3. Chiếc cuối, yêu cầu lặp và hàng trả về

Một bộ tự chọn S yêu cầu một A và một B, không cho tự thay SKU. Tại điểm nhận đơn, A khả dụng một chiếc, B hai chiếc. Không có ưu đãi có giới hạn khác. Giá sau mọi giảm được khách xác nhận là A 240.000đ và B 80.000đ, tổng 320.000đ. Cửa hàng chỉ nhận cả cấu hình; nếu không đủ một thành phần thì không nhận phần còn lại. Quyền giữ khi chưa thanh toán có hạn được lưu; hết hạn sẽ kết thúc giữ và hủy đơn chờ theo quyết định có thẩm quyền. Chính sách sau mua cho phép trả B nếu được duyệt, bảo lưu giá phần giữ. Các nhánh dưới đây độc lập trừ khi câu hỏi nói tiếp nối.

1. Hai khách gửi hai yêu cầu khác nhau cùng tranh A cuối. Nêu kết quả tồn và giao dịch phải chứng minh, không chỉ thông báo trên màn hình.
2. Khách thắng mất phản hồi rồi gửi lại cùng mã/cùng nội dung. Có bao nhiêu bộ, giữ tồn và tổng nghĩa vụ thu?
3. Khách dùng lại mã đó nhưng đổi lựa chọn B sang một SKU C. Xử lý thế nào dù tổng mới cũng có thể là 320.000đ?
4. Ở nhánh đơn thắng đã thu 320.000đ và giao đủ, B được duyệt trả; chưa có khoản hoàn trước đó. Tính nghĩa vụ hoàn, tiền giữ và cách xử lý kết quả hoàn lặp.
5. Ở nhánh độc lập, đơn chờ đã hết hạn và hủy trước khi tiền 320.000đ tới. Có được khôi phục bộ tự động không? Phải theo dõi khoản tiền thế nào?
6. Ở một ca độc lập khác, một hộp P có tồn riêng được bán, sau đó chỉ B trong hộp được nhận lại kiểm tra. Có được tăng tồn P một hộp ngay không?

<details>
<summary>Tự đối chiếu Bài 3</summary>

1. Tối đa một cấu hình được nhận với A cuối. Khách thắng giữ một A và một B; bên thua không có cam kết bộ hoặc nghĩa vụ thu cho cấu hình chưa đủ, không còn giữ tạm treo trái chính sách. Cần bằng chứng tổng A giữ/phân bổ không vượt một, cùng liên kết đơn và phản hồi của từng yêu cầu.
2. Một bộ của cùng giao dịch, một lượng giữ cho A/B và một tổng nghĩa vụ 320.000đ. Gửi lại trả kết quả của đơn gốc cùng trạng thái hiện hành, không nhân đôi thu hoặc gia hạn giữ ngoài hợp đồng.
3. Đây là khác nội dung và có thể khác cả cấu hình hợp lệ; báo xung đột, không tự sửa đơn gốc hoặc dùng kết quả cũ. Muốn đổi phải qua luồng thay đổi phù hợp và đánh giá lại quyền, tiền, tài nguyên. Tổng bằng nhau không đủ chứng minh cùng ý định.
4. Nghĩa vụ hoàn B **80.000đ**, phần giữ A **240.000đ**. Trước kết quả thực tế chưa báo đã hoàn. Sau thành công, nhận lại cùng kết quả không làm hoàn lũy kế vượt 80.000đ hay tăng lượng trả. Hàng B cần được kiểm tra riêng trước tái bán.
5. Không tự khôi phục bộ, tự giữ lại A hoặc thu thêm theo một đơn mới. Ghi một khoản tiền thực tới, nối tới đơn đã hủy, theo dõi nghĩa vụ trả lại phù hợp và tham chiếu xử lý; chỉ báo hoàn thành sau kết quả xác nhận. Không mặc định A cuối còn sẵn cho một giao dịch mới.
6. Không. Một B kiểm tra không phải một bộ P hoàn chỉnh. Cần quyết định tình trạng B và nếu có, quy trình tái đóng bộ cùng toàn bộ thành phần; quyền hoàn của khách không trực tiếp tạo tồn P.

</details>

### Bài 4. Thiết kế mô hình lai: hộp cố định và ba món mua thêm

Cửa hàng bán hộp T gồm một U và hai V cố định, không cho đổi thành phần. T có tồn hộp riêng, giá bán 180.000đ; giá tham chiếu lúc nhận đơn là U 100.000đ, mỗi V 50.000đ, dùng làm căn cứ phân bổ theo tỷ trọng. Một T cho phép mua tối đa hai W với giá 25.000đ/chiếc thay vì 40.000đ; W là món thêm tự nguyện, lượng vượt quyền được mua giá thường. Tồn khả dụng trước nhận: T một hộp, U rời mười chiếc, V rời hai mươi chiếc, W bốn chiếc; không có giới hạn suất ưu đãi riêng ngoài lượng T tạo quyền.

Khách chọn một T và ba W. Mã N giảm 10% trên toàn bộ tiền hàng **sau giá mua kèm** khi cơ sở đạt ít nhất 250.000đ, được kết hợp và không có trần thấp hơn khoản giảm; phân bổ theo tỷ trọng tiền ở lớp ngay trước mã. Không có thuế, phí hay nguồn thanh toán khác. Đơn đã được khách xác nhận, giữ đủ, thu/giao đủ. Chính sách mẫu bảo lưu lợi ích phần giữ; một quyết định khắc phục riêng đã duyệt việc trả **một V lỗi trong T** và **một W thuộc phần lượng mua kèm**; chưa hoàn trước đó. Không suy từ quyết định này rằng mọi khách đều được trả rời T.

1. Vẽ hoặc liệt kê đối tượng bán, thành phần phân rã và hai phần lượng W. Nêu tài nguyên phải giữ cho đơn, không dùng hàng rời để giữ trùng cho hộp.
2. Tính cơ sở mã N, tổng phải trả, tiền T, từng U/V trong phân rã và từng phần lượng W sau mã. Viết phép đối chiếu bảo đảm không cộng cả cha lẫn con.
3. Tính nghĩa vụ hoàn của lần trả được duyệt và tiền phần giữ. Nêu vì sao chỉ ghi “trả một W” mà không xác định phần lượng gốc là chưa đủ; hàng V nhận lại có tự làm T tăng một hộp không?
4. Viết bốn tiêu chí Given–When–Then cho: T hết nhưng U/V rời còn; yêu cầu nhận đơn gửi lại cùng nội dung; khoản hoàn còn chờ kết quả; kết quả hoàn thành công được gửi lại. Mỗi tiêu chí phải nêu một bằng chứng ở dòng hoặc tài nguyên, không chỉ thông báo thành công.

<details>
<summary>Tự đối chiếu Bài 4</summary>

1. Có đối tượng bán T với phân rã một U, hai V; một quan hệ mua kèm từ lượng T sang **hai W được hưởng**, còn **một W thường** là phần lượng khác. Các định danh phải phân biệt hai quyền tiền của cùng SKU W. Đơn giữ **một T và ba W**, không giữ thêm U/V rời vì hàng đã nằm trong tồn hộp; tồn khả dụng sau giữ là T không và W một chiếc, U/V rời không đổi.
2. Sau mua kèm: T 180.000đ + hai W × 25.000đ + một W × 40.000đ = **270.000đ**, đạt ngưỡng. Mã N giảm **27.000đ**, tổng **243.000đ**. T chịu giảm 18.000đ, còn **162.000đ**; hai W kèm chịu giảm tổng 5.000đ, còn **45.000đ**, tức **22.500đ/chiếc**; W thường chịu giảm 4.000đ, còn **36.000đ**. Tỷ trọng U:V thứ nhất:V thứ hai là 50:25:25, nên phân rã T thành **81.000/40.500/40.500đ**. Kiểm 81.000 + 40.500 + 40.500 = 162.000đ; tổng đơn lấy 162.000 + 45.000 + 36.000 = 243.000đ, không cộng thêm 162.000đ phân rã lần nữa.
3. Một V được duyệt có quyền tiền **40.500đ**, một W kèm **22.500đ**; tổng nghĩa vụ hoàn **63.000đ**; phần giữ **180.000đ**. Đối chiếu 63.000 + 180.000 = 243.000đ. Nếu W trả thuộc phần mua thường, tiền của nó là 36.000đ chứ không phải 22.500đ; vì vậy cần truy đúng phần lượng đã bán, không lấy bình quân của ba W. V nhận lại đi qua kiểm tra, không tự tăng T; vẫn thiếu căn cứ rằng đã có một hộp hoàn chỉnh hợp lệ.
4. Có thể dùng bốn tiêu chí sau, với từng nhánh là một lần kiểm độc lập:
   - **Given** T khả dụng không, U/V rời vẫn đủ, chưa có chuyển đổi đóng hộp được phép; **When** đặt T; **Then** không nhận T từ tồn rời, không sinh giữ U/V để giả lập hộp hay nghĩa vụ thu cho T chưa đáp ứng.
   - **Given** đơn đã nhận đủ một T, ba W theo yêu cầu gốc; **When** cùng mã/cùng nội dung gửi lại; **Then** trả cùng đơn, lượng cam kết vẫn một T và ba W, một tổng nghĩa vụ thu 243.000đ, không cấp thêm hai quyền W.
   - **Given** quyết định trả một V và một W kèm đã duyệt, nghĩa vụ 63.000đ chưa có kết quả; **When** xem hồ sơ; **Then** hiển thị nghĩa vụ đang chờ, chưa cộng vào tiền đã hoàn thành công và không dựng lại giỏ giữ để đòi thêm tiền.
   - **Given** hoàn 63.000đ đã thành công cho đúng hồ sơ; **When** cùng kết quả đến lần nữa; **Then** tiền hoàn lũy kế vẫn 63.000đ, lượng đã xử lý vẫn một V và một W kèm, không tự tăng T hay tạo thêm quyền mua kèm.

</details>

## Câu hỏi tự kiểm tra

1. Một bộ có SKU riêng nhưng khách được chọn màu của từng thành phần có nhất thiết là bộ đóng sẵn không? Cần kiểm chứng quyền nào?
2. Vì sao không dùng mô hình tồn hộp hay tồn thành phần làm dấu hiệu duy nhất để phân biệt bộ đóng sẵn và bộ tự chọn?
3. Nếu cùng một SKU xuất hiện hai lần với hai quyền ưu đãi khác nhau, khi nào việc gộp dòng trở thành sai nghiệp vụ?
4. Tại sao lưu tổng phải trả của đơn không đủ để tính quyền hoàn một phụ kiện?
5. Điều gì xảy ra nếu một thành phần bị thiếu khi cửa hàng chỉ cho nhận cả bộ, nhưng tiền thanh toán đã đến?
6. Trả lại một món chính sau mua có luôn làm món kèm còn lại trở về giá thường không? Cần tìm căn cứ ở đâu?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Không thể kết luận chỉ từ SKU riêng. Cần kiểm khách chọn biến thể nằm trong cấu hình cố định của đề xuất, hay tự thay các sản phẩm để tạo cấu hình mới; quyền chọn thật và phiên bản cấu hình mới quyết định cách phân loại, không phải mã bán riêng lẻ.
2. Cấu hình cố định vẫn có thể lắp từ hàng rời khi có đơn, còn cấu hình tự chọn có thể bị ràng buộc bởi năng lực đóng gói. Tồn là trục đáp ứng; quyền lựa chọn và đối tượng cam kết là trục thương mại. Hai trục cần đặc tả riêng để không trừ thiếu hoặc trừ hai lần.
3. Gộp sai khi làm mất phần lượng có giá, quyền hoàn, quan hệ tạo quyền hoặc điều kiện giao khác nhau. Có thể gộp cách nhìn nếu vẫn lưu đủ phân rã; không thể chỉ giữ một đơn giá bình quân khi hồ sơ sau mua cần truy từng quyền gốc.
4. Tổng chỉ chứng minh nghĩa vụ ở cấp đơn, không chỉ ra tiền thuộc từng dòng. S1 và K1 cùng 504.000đ nhưng B có thực trả 81.000đ và 54.000đ; phải lưu lựa chọn, ưu đãi và phân bổ lịch sử để hoàn đúng.
5. Tiền đến không tự hợp thức hóa bộ thiếu. Cần xác định đơn đang chờ, bị hủy hay được phép khắc phục; bảo vệ phần tài nguyên hợp lệ, không tự thay hàng hoặc nhận bộ thiếu. Nếu không thể thực hiện theo cam kết, ghi nhận khoản thu và nghĩa vụ trả lại đúng luồng, chỉ báo đã hoàn khi có kết quả.
6. Không luôn như vậy. Phải theo phiên bản chính sách sau mua đã cam kết và quyết định trả được duyệt, không tái dùng quy tắc xét lại giỏ trước nhận đơn. Ví dụ bài bảo lưu lợi ích trên phần giữ; chính sách khác cần nêu rõ quyền và cách điều chỉnh trước khi nhận giao dịch.

</details>

## Checklist nghiệm thu

- [ ] Phân loại được từng đề xuất theo quyền lựa chọn và đối tượng cam kết; mô hình lai tách từng quan hệ thay vì gắn chung nhãn combo.
- [ ] Mỗi bộ và cấu hình có định danh, phiên bản, thành phần, vai trò và lượng; thay đổi bộ thứ nhất không làm bộ thứ hai bị đổi theo.
- [ ] Tập cấu hình hợp lệ kiểm đủ vai trò, lượng, biến thể và ràng buộc tương thích được công bố; không dùng một đơn vị cho hai vai trò trái quy tắc.
- [ ] Mua kèm lưu được lượng tạo quyền, lượng hưởng và lượng thường; trường hợp vượt quyền có giá/kết quả riêng đã được xác nhận.
- [ ] Mô hình tài nguyên ghi rõ tồn hộp, tồn thành phần và suất ưu đãi; không cam kết P từ tồn rời trái phép hoặc giữ cả cha lẫn con hai lần.
- [ ] Tái hiện được thứ tự giảm, cơ sở ngưỡng và phạm vi kết hợp; dấu bằng tại ngưỡng được kiểm, không cộng giá tham chiếu thành phần vào tổng hai lần.
- [ ] Phân bổ từng dòng/phần lượng đối chiếu đúng tổng ở từng lớp; quy tắc phần dư ổn định và quyền hoàn không phụ thuộc thứ tự hiển thị.
- [ ] Ca hai yêu cầu tranh chiếc hoặc suất cuối chứng minh tổng cam kết không vượt tài nguyên, đồng thời kết thúc giữ tạm của bên thua đúng chính sách.
- [ ] Gửi lại cùng nội dung trả cùng giao dịch không nhân giữ, đơn, quyền hoặc thu; cùng mã nhưng đổi lựa chọn/quan hệ được phát hiện dù tổng không đổi.
- [ ] Phân biệt thay giỏ trước nhận với trả sau mua; tiền hoàn tính từ dòng/lượng và chính sách lịch sử, không tự định giá lại phần giữ.
- [ ] Trạng thái thu, giao từng thành phần, duyệt trả và hoàn có bằng chứng riêng; tiền đến sau hủy và kết quả hoàn lặp không làm phát sinh cam kết hoặc hoàn trùng.
- [ ] Hàng nhận lại đi qua kiểm tra và quy trình tái bán/tái đóng bộ riêng; nhận một phụ kiện không tự tạo một bộ tồn hoàn chỉnh hay một suất ưu đãi mới.

## Kết luận và gói bàn giao

Bộ đóng sẵn, bộ tự chọn và ưu đãi mua kèm khác nhau ở **quyền lựa chọn, cấu trúc cam kết và quan hệ tạo lợi ích**. Chúng có thể giống ảnh, cùng tên combo hoặc thậm chí cùng tổng phải trả mà vẫn cần những cách giữ tồn và hoàn tiền khác nhau.

Một gói phân tích dùng được cần có: định danh đề xuất và phiên bản; cấu hình hoặc quan hệ theo phần lượng; chính sách giá và kết hợp; mô hình tài nguyên; điểm nhận đơn; phân bổ tiền lịch sử; chính sách thay đổi trước nhận và xử lý sau mua; bộ ca tranh tài nguyên, gửi lại và trả một phần.

Câu hỏi kiểm tra cuối không phải “giỏ có hiện đúng combo không”, mà là: **khách đã đồng ý mua những phần nào, cửa hàng đã giữ đúng quyền gì, và nếu chỉ một phần được xử lý sau mua thì số tiền nào còn thuộc quyền của khách?**

## Tài liệu tham khảo

Các nguồn sau minh họa mô hình triển khai thực tế, không thay thế chính sách mẫu của cửa hàng Mộc. Thuật ngữ và khả năng cấu hình của từng nền tảng có thể khác cách phân loại nghiệp vụ trong bài; đặc biệt, tồn P riêng, GIAM10 và bảo lưu ưu đãi khi trả là giả định đã chọn, không phải mặc định chung của các nguồn.

1. [Shopify Help Center — Eligibility and considerations for using product bundles](https://help.shopify.com/en/manual/products/bundles/eligibility-and-considerations). Tra cứu sự khác nhau giữa fixed, multipack và mix-and-match, cùng các lưu ý về tồn và xử lý thành phần khi giao/trả.
2. [Adobe Commerce — Bundle product](https://experienceleague.adobe.com/en/docs/commerce-admin/catalog/products/types/product-create-bundle). Tra cứu cấu hình khách tự chọn, lựa chọn bắt buộc, giá cố định/động và khả năng giao thành phần cùng hoặc riêng; giúp tách cấu trúc bán khỏi cách đáp ứng.
3. [Shopify Help Center — Buy X get Y discounts](https://help.shopify.com/en/manual/discounts/discount-types/buy-x-get-y). Tra cứu phần hàng tạo điều kiện, phần hàng hưởng lợi và cách khách thêm hàng vào giỏ; đối chiếu quyền ưu đãi với quyền mua riêng thay vì mặc định tự thêm món kèm.
4. [Shopify Help Center — Shopify Bundles](https://help.shopify.com/en/manual/products/bundles/shopify-bundles). Tra cứu mục Product bundles and discounts và Allocating discounts by weighted price để đối chiếu giảm ở cấp bộ với phân bổ về thành phần, không suy tiền hoàn từ cách hiển thị dòng cha/con.
