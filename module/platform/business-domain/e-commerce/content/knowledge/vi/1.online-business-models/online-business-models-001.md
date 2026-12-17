# Phân biệt bán lẻ trực tiếp, bán sỉ và sàn nhiều nhà bán

> Mô hình kinh doanh không chỉ quyết định giao diện bán hàng. Nó quyết định ai đưa ra cam kết bán, quy tắc giá nào áp dụng, tồn kho nào được giữ và giao dịch nào phải xử lý khi khách hủy hoặc trả một phần đơn hàng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt bán lẻ trực tiếp, bán sỉ và sàn nhiều nhà bán bằng quyền quyết định nghiệp vụ, không chỉ bằng số lượng sản phẩm mua.
- Chuyển khác biệt giữa ba mô hình thành quy tắc cho giỏ hàng, dòng đơn hàng, ưu đãi, giữ tồn và hoàn tiền.
- Viết tiêu chí nghiệm thu cho một giao dịch có nhiều nhà bán, yêu cầu đặt hàng gửi lại và tranh chấp sản phẩm cuối.
- Tính số tiền phải trả và được hoàn ở từng dòng sau khi phân bổ đúng ưu đãi, tách riêng phí giao.
- Kiểm chứng sự nhất quán giữa cam kết bán, số lượng giữ tồn, trạng thái thanh toán và trạng thái giao hàng trong từng mô hình.

## 1. Bối cảnh và phạm vi

Bài học tập trung vào phân tích nghiệp vụ thương mại điện tử. Các công cụ BA chung như kỹ thuật phỏng vấn, biểu đồ bên liên quan hay cách quản lý yêu cầu không được trình bày lại. Các con số, tên cửa hàng và chính sách trong ví dụ là giả định phục vụ học tập, không phải quy định mặc định của thị trường.

## 2. Nhận diện mô hình bằng các quyết định nghiệp vụ

### 2.1. Bán lẻ trực tiếp: một bên bán chịu cam kết với khách

Trong mô hình của bài này, cửa hàng trực tiếp nhận cam kết bán cho khách cuối. Cửa hàng có thể bán hàng tự sản xuất hoặc mua lại để bán; “trực tiếp” không đồng nghĩa chỉ có nhà sản xuất bán thẳng cho người tiêu dùng.

Đặc điểm quan trọng là cửa hàng kiểm soát bộ quy tắc bán lẻ của giao dịch: sản phẩm có được mua hay không, giá khách phải trả, ưu đãi có hiệu lực, hàng có đủ để giữ, và chính sách xử lý hủy/trả. Khách thường không phải lựa chọn giữa nhiều nhà bán độc lập cho cùng một mặt hàng trong giỏ.

Ví dụ: khách mua một máy xay từ cửa hàng An Gia. Một kho đối tác giao hàng giúp An Gia không tự làm giao dịch trở thành sàn. Cần phân biệt **bên thực hiện giao hàng** với **bên nhận cam kết bán**.

### 2.2. Bán sỉ: điều kiện thương mại theo quan hệ hoặc cam kết mua

Bán sỉ thường phục vụ khách mua để bán lại hoặc sử dụng cho hoạt động kinh doanh. Trong hệ thống, khác biệt có thể nằm ở tài khoản được duyệt, hợp đồng giá, bậc số lượng, quy cách đóng gói, số lượng đặt tối thiểu, lịch giao và điều kiện thanh toán.

Không được phân loại bán sỉ chỉ vì giỏ hàng có nhiều sản phẩm. Một khách lẻ mua 20 món quà vẫn có thể dùng giá bán lẻ; một đại lý mua 5 thiết bị theo hợp đồng có thể dùng quy tắc bán sỉ. Phải xác định **điều kiện đủ để giao dịch được hưởng chính sách sỉ**.

Ví dụ: đại lý đã duyệt mua theo thùng 10 chai, tối thiểu 5 thùng. Giá hợp đồng khác giá công khai và không cộng dồn mã giảm giá bán lẻ. Những điều kiện này cần được kiểm tra tại lúc chốt đơn, không chỉ khi hiển thị sản phẩm.

### 2.3. Sàn nhiều nhà bán: một trải nghiệm mua, nhiều phạm vi cam kết

Sàn kết nối khách với nhiều nhà bán. Một giỏ hàng và một thao tác thanh toán có thể bao gồm các dòng hàng thuộc nhiều nhà bán độc lập. Nhà bán có thể khác nhau về giá chào bán, khả năng giữ tồn, điều kiện hủy/trả và cách thực hiện giao hàng.

Trong mô hình giả định của bài, nền tảng tổ chức trải nghiệm đặt hàng và có thể thu tiền hộ; mỗi dòng hàng vẫn gắn với một nhà bán đã được xác định. **Một lần thu tiền không làm các dòng hàng có cùng chủ thể bán hoặc cùng vòng đời giao nhận.** Vai trò cụ thể phải được xác nhận theo mô hình vận hành và điều khoản thực tế, không suy từ tên “sàn”.

Ví dụ: khách mua áo từ nhà bán A và sách từ nhà bán B. Đơn của A đã giao không có nghĩa đơn của B cũng đã hoàn tất. Khi sách bị hủy, hệ thống không được hủy cả áo chỉ vì chúng cùng xuất hiện trong một giỏ ban đầu.

### 2.4. Bộ câu hỏi phân loại nhanh

| Câu hỏi cần trả lời | Bán lẻ trực tiếp | Bán sỉ | Sàn nhiều nhà bán |
|---|---|---|---|
| Ai quyết định điều kiện bán? | Cửa hàng theo chính sách bán lẻ | Bên bán theo tài khoản, hợp đồng và điều kiện mua | Có thể gồm quy tắc nền tảng và quy tắc từng nhà bán |
| Giá phụ thuộc chủ yếu vào gì? | Mặt hàng, thời điểm, ưu đãi đủ điều kiện | Thêm nhóm khách, hợp đồng, bậc số lượng, quy cách | Thêm nhà bán hoặc chào bán được chọn |
| Một giỏ cần tách phạm vi xử lý không? | Có thể tách theo kho/giao hàng, dù cùng bên bán | Có thể tách lịch giao hoặc lô cam kết | Thường cần ít nhất phạm vi từng nhà bán và từng dòng |
| Điều gì làm số lượng không hợp lệ? | Giới hạn mua, hàng khả dụng | Thêm MOQ và bội số đóng gói | Thêm hàng khả dụng của đúng chào bán/nhà bán |
| Trả một phần đơn cần dựa vào đâu? | Giá và ưu đãi đã chốt của dòng được trả | Thêm điều kiện giá sỉ hoặc hợp đồng đã chốt | Thêm nhà bán, nguồn tài trợ ưu đãi và phạm vi đơn con |

MOQ là số lượng đặt tối thiểu. Ví dụ, MOQ 50 chiếc khác với bội số đóng gói 10 chiếc: 50 chiếc thỏa cả hai; 55 chiếc đạt MOQ nhưng sai bội số. Không gộp hai kiểm tra thành một thông báo chung “số lượng không hợp lệ”.

## 3. Đơn vị phân tích: giỏ hàng, chào bán và dòng đơn hàng

Một mã sản phẩm không đủ để xác định giá phải trả. Cùng một sản phẩm có thể có nhiều biến thể, nhiều nhà bán hoặc nhiều điều kiện bán. BA cần xác định ít nhất:

| Khái niệm | Ý nghĩa trong giao dịch | Hậu quả nếu bỏ qua |
|---|---|---|
| Sản phẩm/biến thể | Khách chọn loại hàng nào, ví dụ màu và dung lượng | Giữ nhầm tồn của biến thể khác |
| Chào bán | Bên nào bán biến thể đó theo điều kiện nào | Dùng giá nhà bán A cho hàng của B |
| Dòng giỏ hàng | Chào bán, số lượng và lựa chọn đang được xem xét | Tính ưu đãi hoặc MOQ sai phạm vi |
| Dòng đơn hàng | Bản ghi các điều kiện đã chốt cho phần mua đó | Hoàn tiền theo giá hiện tại thay vì giá đã trả |
| Phạm vi xử lý | Nhóm dòng được xác nhận, giao hoặc hủy cùng nhau | Một lỗi của B làm đổi trạng thái hàng đã giao của A |

Ở bán sỉ, giỏ hàng của đại lý cũng cần biết tài khoản/hợp đồng áp dụng. Ở sàn, cần biết nhà bán của từng dòng. Ở cả ba mô hình, khi chuyển sang đơn hàng, phải lưu ảnh chụp điều kiện giao dịch cần dùng về sau, chẳng hạn:

- Chào bán và nhà bán của dòng, biến thể, số lượng, đơn vị tính.
- Đơn giá được chấp nhận và phiên bản/quy tắc giá tương ứng khi cần truy vết.
- Phần ưu đãi thực sự phân bổ cho dòng, điều kiện sử dụng và bên tài trợ.
- Số lượng đã giữ, đã xác nhận, đã giao, đã hủy và đã chấp nhận trả.
- Chính sách phí giao và hoàn tiền đã được khách chấp nhận.

Không nhất thiết phải dùng đúng các tên trường trên trong thiết kế kỹ thuật. Mục tiêu là bảo đảm trả lời được: **khách đã mua cái gì, từ ai, theo điều kiện nào, đã trả bao nhiêu cho phần được xử lý**.

## 4. Từ mô hình sang quy tắc giá và ưu đãi

### 4.1. Giá niêm yết không phải luôn là giá giao dịch

Với một dòng hàng, có thể biểu diễn phép tính nghiệp vụ đơn giản:

**Giá trị hàng trước giảm = số lượng × đơn giá áp dụng.**

**Giá trị hàng phải trả = giá trị trước giảm − các khoản giảm hợp lệ đã phân bổ.**

Tổng tiền khách phải trả còn có thể gồm phí giao và các khoản hợp lệ khác. Trong các ví dụ dưới đây, mọi số tiền là số tiền giả định cuối cùng theo chính sách đã nêu; không phân tích hay tính thêm thuế.

Trình tự xác định đơn giá và ưu đãi phải rõ. Nếu giá sỉ là giá hợp đồng cuối cùng, hệ thống không được tự tiếp tục trừ mã bán lẻ. Nếu nền tảng cho phép cộng mã nhà bán với mã sàn, phải nói rõ mã nào tính trước, nền tính là gì, mức trần và quy tắc làm tròn.

### 4.2. Quyền dùng ưu đãi phải có phạm vi

Một ưu đãi có thể áp dụng cho toàn giỏ, một nhà bán, một nhóm sản phẩm hoặc một dòng. Điều kiện “đơn từ 500.000 đồng” vẫn chưa đủ, vì cần hỏi:

1. “Đơn” là toàn bộ giỏ hay chỉ phần hàng của nhà bán tài trợ?
2. Ngưỡng được tính trước hay sau ưu đãi khác? Có tính phí giao không?
3. Tài khoản sỉ có được dùng mã công khai không?
4. Khi hủy hoặc trả một phần, quyền lợi đã chốt có bị tính lại không?
5. Phần tiền giảm được phân bổ và làm tròn về từng dòng như thế nào?

Không có một câu trả lời chung cho mọi cửa hàng. BA phải chốt chính sách của hệ thống đang phân tích và viết ví dụ có kết quả kiểm chứng được.

### 4.3. Phân bổ để không hoàn vượt tiền thực trả

Giả sử một dòng có 2 sản phẩm giống nhau, giá gốc mỗi sản phẩm 400.000 đồng. Tổng ưu đãi phân bổ cho dòng là 80.000 đồng. Nếu chính sách chia đều vì các đơn vị có cùng điều kiện, giá trị hàng thực trả của dòng là 720.000 đồng, tương ứng 360.000 đồng mỗi sản phẩm.

Nếu chấp nhận trả lại 1 sản phẩm, hoàn giá gốc 400.000 đồng là sai so với chính sách hoàn theo tiền hàng thực trả. Cần lưu hoặc tính lại được phần 360.000 đồng đã chốt cho đơn vị được trả. Trường hợp chia không tròn, cần quy tắc phân bổ phần dư và bảo đảm tổng các phần bằng đúng tổng đã giảm; không để mỗi lần hoàn tự làm tròn độc lập rồi cộng vượt số đã thu.

## 5. Giữ tồn kho: số lượng được hứa phải thuộc đúng phạm vi

Trong bán lẻ trực tiếp, tồn khả dụng có thể được quản lý theo biến thể và kho. Trong bán sỉ, thêm điều kiện MOQ, bội số hoặc lịch cung ứng được cam kết. Trong sàn, cần biết tồn của đúng chào bán và nhà bán, không cộng tồn của các nhà bán khác rồi nhận cam kết thay họ.

Luồng giả định sau minh họa việc kiểm tra trước khi chốt đơn:

```mermaid
flowchart TD
    A["Khách gửi yêu cầu chốt giỏ"] --> B["Nhận diện mô hình và phạm vi bán"]
    B --> C["Kiểm tra tài khoản, giá, ưu đãi và số lượng"]
    C --> D{"Điều kiện còn hợp lệ?"}
    D -- "Không" --> E["Báo thay đổi và yêu cầu khách xác nhận lại"]
    D -- "Có" --> F["Giữ tồn đúng chào bán trong thao tác có kiểm soát"]
    F --> G{"Giữ đủ theo chính sách chốt đơn?"}
    G -- "Không" --> H["Xử lý phần thất bại và giải phóng phần giữ cần hoàn tác"]
    G -- "Có" --> I["Chốt dòng đơn và số tiền phải trả"]
    I --> J["Thực hiện thanh toán theo vòng đời đơn"]
```

Sơ đồ không quy định mọi hệ thống phải giữ tồn trước khi khởi tạo thanh toán. Nếu lựa chọn thứ tự khác, vẫn phải mô tả được kết quả khi thanh toán thành công nhưng giữ hàng thất bại, hoặc khi giữ hàng thành công nhưng thanh toán không hoàn tất.

### 5.1. Hai khách cùng mua sản phẩm cuối

Với tồn khả dụng 1 chiếc, hai lượt đọc đều thấy còn hàng không phải bằng chứng có thể xác nhận cả hai đơn. Kiểm tra và giữ tồn phải bảo đảm chỉ một yêu cầu giành được quyền giữ chiếc đó. Yêu cầu còn lại nhận kết quả không đủ hàng theo chính sách; hệ thống không được nhận tiền và báo thành công cho cả hai chỉ vì hai bước kiểm tra diễn ra gần nhau.

Ở sàn, chiếc cuối của A không thể được thay bằng chiếc của B mà giữ nguyên mọi cam kết cũ. Nếu cho phép đổi nhà bán, cần báo rõ thay đổi giá, phí, ưu đãi và điều kiện giao/trả, rồi lấy lại xác nhận của khách trước khi chốt.

### 5.2. Chốt toàn giỏ hay cho phép một phần

Giỏ có hàng của A và B. A còn hàng nhưng B hết hàng. Có ít nhất hai chính sách hợp lý, nhưng không được để hệ thống tự chọn tùy tình huống:

- **Toàn giỏ hoặc không:** chỉ xác nhận khi mọi phạm vi đều giữ được hàng; nếu thất bại phải xử lý giải phóng phần đã giữ và vô hiệu hóa phần thu tiền không còn cần thiết theo thiết kế thanh toán.
- **Chốt phần được khách chấp nhận:** cho khách xác nhận mua phần còn hàng, tính lại số tiền và quyền ưu đãi theo chính sách trước khi hoàn tất. Không âm thầm bỏ dòng B nhưng giữ nguyên thông báo “đã mua toàn bộ giỏ”.

Với bán sỉ, việc bỏ bớt dòng có thể làm mất điều kiện tổng lượng hoặc giá hợp đồng. Vì vậy “còn gì bán nấy” không được xem là giải pháp mặc định khi thiếu hàng.

## 6. Thanh toán và giao hàng không đồng nghĩa với toàn bộ trạng thái đơn

Cần tách ba câu hỏi: **đã chấp nhận bán chưa, đã thu bao nhiêu, đã thực hiện giao bao nhiêu**. Các trạng thái có liên hệ nhưng không thay thế nhau.

| Tình huống | Điều cần xác định | Điều không được suy diễn |
|---|---|---|
| Bán lẻ nhận thanh toán thành công | Giao dịch nào được xác nhận, hàng nào đã giữ và đủ điều kiện xử lý | Thanh toán xong nghĩa là hàng đã giao |
| Bán sỉ nhận tiền đặt cọc | Mức cọc đáp ứng điều kiện nào, còn phải thu bao nhiêu, điều kiện xuất hàng là gì | Có cọc nghĩa là đã thanh toán toàn bộ |
| Sàn thu tiền một lần | Số tiền thuộc dòng/đơn con nào, phạm vi nào được thực hiện | Mọi nhà bán có cùng trạng thái |
| Khách trả một phần | Dòng, số lượng và số tiền đủ điều kiện hoàn | Phải đưa toàn đơn về trạng thái chưa mua |

Ví dụ bán sỉ yêu cầu cọc 30% không có nghĩa mọi hệ thống bán sỉ đều phải có cọc hoặc bán chịu. Đó là điều kiện thương mại cần được mô hình hóa nếu nghiệp vụ thực tế sử dụng.

Khi một dòng được chấp nhận trả, quyền hoàn tiền phát sinh theo chính sách đã chốt; trạng thái “đã giao” trước đó không tự biến mất. Khi hoàn tiền đang xử lý, không nên thông báo “đã hoàn” chỉ dựa vào việc tạo yêu cầu hoàn. Sự kiện trả hàng, quyết định chấp nhận và kết quả hoàn cần truy vết được với cùng dòng giao dịch.

## 7. Ví dụ hoàn chỉnh: cùng bán hàng nhưng khác bộ quy tắc

Ba tình huống dưới đây độc lập, không cộng số lượng hoặc tiền giữa các tình huống.

### 7.1. Tình huống A: cửa hàng bán lẻ trực tiếp

Cửa hàng An Gia bán cho khách cuối:

| Dòng | Số lượng | Đơn giá | Giá trị trước giảm | Ưu đãi của dòng | Tiền hàng thực trả |
|---|---:|---:|---:|---:|---:|
| Bình P | 2 | 400.000 | 800.000 | 80.000 | 720.000 |
| Máy Q | 1 | 600.000 | 600.000 | 60.000 | 540.000 |
| **Tổng hàng** | | | **1.400.000** | **140.000** | **1.260.000** |

Phí giao của đơn là 30.000 đồng; tổng phải trả **1.290.000 đồng**. Giả định không có khoản phải cộng thêm.

Chính sách của ví dụ: ưu đãi đã chốt không bị thu hồi khi trả một phần; phí giao ban đầu không được hoàn trong trường hợp khách tự trả một phần hàng; mỗi Bình P có cùng điều kiện phân bổ. Khi chấp nhận trả 1 Bình P, tiền hàng được hoàn là **360.000 đồng**. Phần tiền hàng còn lại là **900.000 đồng**, còn tổng tiền khách thực chi sau hoàn là **930.000 đồng** gồm 30.000 đồng phí giao.

Phân tích thiết kế:

1. Một bên bán kiểm soát cam kết nhưng vẫn phải theo dõi từng dòng để hoàn đúng tiền.
2. Giá trị hoàn dựa trên ưu đãi của dòng đã chốt, không dựa trên giá đang hiển thị hôm trả hàng.
3. Phí giao là thành phần riêng. Không phân bổ lại hoặc hoàn theo tiền hàng nếu chính sách chưa quy định như vậy.

### 7.2. Tình huống B: đại lý mua sỉ

Đại lý Hòa Bình đã được duyệt dùng giá hợp đồng cho sản phẩm R:

- Đơn giá hợp đồng: 180.000 đồng/chiếc.
- MOQ: 50 chiếc; phải mua theo bội số 10 chiếc.
- Giảm theo hợp đồng: 5% tiền hàng; không cộng mã bán lẻ.
- Phí giao: 150.000 đồng; đặt cọc 30% tổng phải trả trước khi xử lý giao.
- Đơn thử nghiệm mua 50 chiếc, không có khoản phải cộng thêm.

Kết quả: tiền hàng trước giảm là **9.000.000 đồng**, giảm hợp đồng **450.000 đồng**, tiền hàng còn **8.550.000 đồng**. Tổng phải trả là **8.700.000 đồng**; mức cọc là **2.610.000 đồng**, còn phải thu **6.090.000 đồng**.

Các quyết định cần ghi trong bộ quy tắc:

| Điều kiện | Kết quả |
|---|---|
| Tài khoản chưa được duyệt dùng hợp đồng | Không áp giá hợp đồng; phải đi theo luồng khách đủ điều kiện hoặc xác nhận lại giá khác |
| Mua 40 chiếc | Từ chối vì chưa đạt MOQ 50 |
| Mua 55 chiếc | Từ chối vì không đúng bội số 10, dù đã đạt MOQ |
| Mua 50 chiếc và nhập mã giảm bán lẻ | Không cộng thêm mã; hiển thị lý do theo chính sách hợp đồng |
| Nhận cọc 2.610.000 đồng | Ghi nhận đủ điều kiện cọc của ví dụ, không đánh dấu đã thu đủ 8.700.000 đồng |

Nếu đại lý chỉ muốn giữ 40 chiếc sau khi đã đặt 50, không được tự áp lại công thức bán lẻ. Phải có quy tắc hợp đồng cho hủy/trả một phần: có chấp nhận không, số lượng còn lại có làm thay đổi giá hay không, khoản nào được hoàn và cần xác nhận gì. Khi chưa có chính sách này, kết quả nghiệp vụ là **chưa đủ điều kiện quyết định**, không phải tự động thu hồi mọi ưu đãi.

### 7.3. Tình huống C: sàn có hai nhà bán

Giả định nền tảng cho phép mã nhà bán tính trước, rồi mã sàn giảm 10% phần tiền hàng còn đủ điều kiện. Không có mức trần; tất cả hàng trong ví dụ đều đủ điều kiện. Phí giao không nằm trong nền tính ưu đãi.

| Phạm vi | Dòng hàng | Trước giảm | Giảm nhà bán | Sau giảm nhà bán | Giảm sàn phân bổ | Tiền hàng khách trả |
|---|---|---:|---:|---:|---:|---:|
| Nhà bán A | 2 Bình P × 400.000 | 800.000 | 80.000 | 720.000 | 72.000 | 648.000 |
| Nhà bán B | 1 Máy Q × 600.000 | 600.000 | 120.000 | 480.000 | 48.000 | 432.000 |
| **Tổng** | | **1.400.000** | **200.000** | **1.200.000** | **120.000** | **1.080.000** |

Phí giao A là 30.000 đồng, B là 20.000 đồng. Tổng phải trả là **1.130.000 đồng**. Phần tổng hợp của A là **678.000 đồng**, của B là **452.000 đồng**.

Chính sách giả định khi trả một phần: không tính lại quyền ưu đãi của những hàng giữ lại; không hoàn phí giao ban đầu cho ca này; không phát hành lại mã. Mỗi Bình P có 40.000 đồng giảm nhà bán và 36.000 đồng giảm sàn, nên tiền hàng thực trả mỗi bình là **324.000 đồng**. Nếu chấp nhận trả 1 Bình P:

- Tiền khách được hoàn là **324.000 đồng**, không phải 400.000 đồng.
- Bản ghi xử lý gắn với dòng của A; dòng Máy Q của B không bị thay đổi số lượng hoặc trạng thái trả hàng.
- Phần ưu đãi gắn với đơn vị được trả phải được theo dõi riêng theo nguồn tài trợ; không coi toàn bộ giảm giá là tiền nhà bán đã thu.
- Tổng thực chi sau hoàn là **806.000 đồng**. Kiểm tra độc lập: 324.000 tiền bình còn giữ + 432.000 tiền máy + 50.000 phí giao = 806.000 đồng.

Đây là phép tính số tiền khách trả và được hoàn, **không phải công thức quyết toán cho nhà bán**. Quyết toán còn có thể phụ thuộc phí nền tảng, trách nhiệm tài trợ và các khoản khác nằm ngoài phạm vi bài.

Ba lựa chọn thiết kế đáng chú ý:

1. **Định danh chào bán trên từng dòng:** giúp giữ đúng tồn của A/B và không tráo nhà bán sau khi khách chấp nhận.
2. **Phân bổ ưu đãi trước khi hoàn:** giữ được dấu vết tiền thực trả của từng đơn vị khi chỉ trả một phần.
3. **Tách phạm vi thực hiện:** A và B có thể giao, hủy hoặc xử lý trả vào những lúc khác nhau; đơn tổng chỉ tổng hợp, không ép mọi dòng theo một trạng thái đơn giản.

Trường hợp biên: B hết hàng trước khi chốt. Nếu mã sàn yêu cầu ngưỡng mà phần còn lại của A không đạt, không được vừa xóa B vừa giữ nguyên ưu đãi cũ. Phải áp dụng chính sách chốt toàn giỏ hoặc đưa giỏ sau thay đổi cho khách xác nhận, kèm số tiền mới. Không sử dụng bảng tính ở trên cho giỏ đã thay đổi mà không kiểm tra lại điều kiện.

### 7.4. Sản phẩm mẫu bàn giao cho tình huống C

Bảng dưới hoàn thiện luồng đầu-cuối của tình huống C, với giả định cả A và B đều giữ đủ hàng, khách thanh toán một lần thành công, sau đó nhận đủ hàng và trả một Bình P. Đây là bộ kết quả nghiệp vụ có thể dùng để xây dựng kiểm thử; không phải thiết kế cơ sở dữ liệu bắt buộc.

| Điểm chốt | Dữ kiện/kết quả bắt buộc lưu và thể hiện | Điều kiện chuyển tiếp |
|---|---|---|
| Khách xác nhận giỏ | Hai Bình P của A, một Máy Q của B; ưu đãi và phí giao đúng bảng 7.3; tổng 1.130.000 đồng | Khách chấp nhận giá và chính sách chốt toàn giỏ |
| Chấp nhận đặt hàng | Mỗi dòng giữ đúng chào bán; A giữ 2 Bình P, B giữ 1 Máy Q; mã yêu cầu đặt hàng gắn với khách và nội dung đã chốt | Chỉ một đơn nghiệp vụ được tạo cho cùng mã và nội dung gửi lại |
| Thanh toán thành công | Đã thu 1.130.000 đồng, gắn kết quả thu với đơn gốc; phần tổng hợp A 678.000 đồng, B 452.000 đồng | Không suy diễn rằng hàng đã giao từ kết quả thu tiền |
| Giao hàng | A giao 2 Bình P, B giao 1 Máy Q; có thể cập nhật vào những thời điểm khác nhau | Chỉ phần có bằng chứng giao phù hợp mới chuyển sang đã giao |
| Chấp nhận trả một phần | Đúng 1 Bình P của A đủ điều kiện; số lượng còn có thể trả của dòng A giảm tương ứng | Không sửa số lượng đã giao trong lịch sử thành chưa từng giao; không tác động dòng B |
| Gửi yêu cầu hoàn | 324.000 đồng từ phần tiền hàng đã phân bổ của 1 Bình P; phí giao không hoàn theo chính sách ví dụ | Chưa thông báo đã hoàn trước khi có kết quả hoàn thành |
| Hoàn thành hoàn tiền | Đã hoàn 324.000 đồng một lần, khách thực chi còn 806.000 đồng; bình còn lại vẫn có thể được xét trả riêng | Yêu cầu hoàn gửi lại trả kết quả cũ; không hoàn trùng và không khóa sai quyền trả bình còn lại |

**Ngoại lệ đối chiếu:** nếu giữ tồn B thất bại trước khi chấp nhận toàn giỏ, không áp bảng luồng thành công này. Theo chính sách chốt toàn giỏ, không tạo cam kết mua thành công cho A/B; phải giải phóng phần A đã giữ, đồng thời xử lý đúng trạng thái tiền nếu đã phát sinh. Nếu kết quả thu hoặc hoàn chưa rõ do mất kết nối, giữ trạng thái chờ đối soát theo giao dịch gốc thay vì gửi lại một khoản thu/hoàn mới không kiểm soát.

## 8. Bộ tiêu chí nghiệm thu tối thiểu theo rủi ro nghiệp vụ

Các tiêu chí sau áp dụng theo chính sách giả định đã nêu, không thay cho việc chốt chính sách thực tế.

### AC1 — Không phân loại sỉ bằng số lượng đơn thuần

**Given** khách chưa được duyệt giá hợp đồng và giỏ có 50 sản phẩm, **When** khách chốt đơn, **Then** hệ thống không tự áp giá hợp đồng chỉ vì đạt số lượng. Nếu có thể mua theo giá công khai, khách phải thấy và chấp nhận đúng giá đó trước khi chốt.

### AC2 — Tồn cuối chỉ được cam kết một lần

**Given** chào bán của A còn 1 chiếc khả dụng, hai khách cùng gửi yêu cầu mua 1 chiếc và không có giữ chỗ trước, **When** cả hai yêu cầu được xử lý, **Then** chỉ một yêu cầu có thể giữ chiếc đó; yêu cầu kia nhận kết quả thiếu hàng. Tổng số lượng giữ hợp lệ không vượt quá 1.

### AC3 — Gửi lại không sinh đơn và giữ tồn trùng

**Given** một yêu cầu chốt giỏ đã được tiếp nhận với mã nhận diện chống trùng thuộc đúng khách và phạm vi giao dịch, **When** khách gửi lại cùng yêu cầu và cùng nội dung do mất kết nối, **Then** hệ thống trả lại kết quả/tiến độ của giao dịch ban đầu, không tạo thêm đơn, giữ thêm hàng hoặc thu thêm tiền.

Nếu cùng mã nhận diện nhưng nội dung giỏ khác, không được xử lý như giao dịch cũ hoặc âm thầm tạo giao dịch mới. Phải trả kết quả xung đột theo thiết kế để khách xác nhận một yêu cầu mới. Việc tải lại trang không phải một quy tắc chống trùng đủ tin cậy.

### AC4 — Hoàn đúng một phần của đúng nhà bán

**Given** giao dịch ở tình huống C đã chốt, **When** yêu cầu trả 1 Bình P của A được chấp nhận, **Then** số tiền hoàn của ca này là 324.000 đồng; dòng Q của B không bị hủy hoặc ghi nhận đã trả; phí giao 50.000 đồng không được hoàn theo chính sách ca này.

### AC5 — Không hoàn trùng một lượng hàng

**Given** 1 trong 2 Bình P đã được chấp nhận trả và đã hoàn 324.000 đồng, **When** cùng yêu cầu hoàn được gửi lại, **Then** không phát sinh khoản hoàn thứ hai. Nếu khách yêu cầu trả bình còn lại bằng một yêu cầu mới, hệ thống kiểm tra số lượng còn đủ điều kiện và số tiền còn có thể hoàn, thay vì chặn mọi hoàn tiền tiếp theo của dòng.

### AC6 — Hết hàng làm thay đổi điều kiện chốt giỏ

**Given** giỏ có hàng của A và B nhưng B không thể giữ tồn, **When** chính sách là chốt toàn giỏ hoặc không, **Then** hệ thống không báo thành công toàn giỏ; phần giữ của A được xử lý hoàn tác đúng quy trình và không bị treo vô hạn. Nếu đã phát sinh trạng thái tiền, hệ thống phải xử lý theo nhánh thất bại thanh toán tương ứng và cung cấp kết quả rõ cho khách.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Rủi ro thực tế | Cách phân tích đúng |
|---|---|---|
| Mua nhiều luôn là bán sỉ | Khách không đủ điều kiện vẫn nhận giá hợp đồng | Xác minh tài khoản, hợp đồng, MOQ và quy cách riêng |
| Có nhiều thương hiệu nghĩa là có nhiều nhà bán | Tách đơn và trách nhiệm sai | Xác định bên nhận cam kết bán, không đếm nhãn hiệu |
| Một lần thanh toán nghĩa là một vòng đời hàng hóa | Hủy/trả của B làm sai trạng thái hàng của A | Theo dõi từng dòng và phạm vi thực hiện |
| Lấy giá hiện tại để hoàn đơn cũ | Hoàn thiếu hoặc vượt tiền hàng khách thực trả | Dùng điều kiện giá và phân bổ ưu đãi đã chốt |
| Số tồn tổng của sàn đủ là có thể nhận đơn | Cam kết thay nhà bán không có hàng | Giữ tồn đúng chào bán, biến thể và phạm vi nguồn hàng |
| Lỗi mạng thì cứ tạo lại đơn mới | Trùng đơn, trùng giữ tồn, trùng thu tiền | Định danh yêu cầu nghiệp vụ và xử lý gửi lại nhất quán |

## Bài thực hành

### Bài 1 — Chọn tiêu chí phân loại

Một website bán sản phẩm của 30 thương hiệu nhưng mọi giao dịch do cùng cửa hàng nhận cam kết bán, dùng cùng chính sách giá bán lẻ và xử lý trả hàng. Một khách mua 60 sản phẩm làm quà. Hãy xác định có đủ căn cứ gọi website là sàn nhiều nhà bán hoặc giao dịch là bán sỉ chưa, và nêu hai thông tin cần kiểm tra thêm nếu cửa hàng muốn mở luồng đại lý.

### Bài 2 — Kiểm tra giỏ bán sỉ

Sản phẩm S chỉ bán cho đại lý đã duyệt, MOQ 24 chiếc, đóng hộp 6 chiếc; giá hợp đồng 150.000 đồng/chiếc, không có giảm thêm hay phí giao trong bài. Một đại lý gửi ba giỏ độc lập: 18, 25 và 30 chiếc. Hãy xác định giỏ nào hợp lệ, lý do cho từng giỏ và tổng tiền của giỏ hợp lệ.

### Bài 3 — Trả một phần trên sàn

Nhà bán M bán 2 sản phẩm cùng loại, giá 250.000 đồng/chiếc. Giảm của M là 50.000 đồng cho cả dòng; mã sàn giảm thêm 10% tiền hàng sau giảm của M, không tính phí giao 20.000 đồng. Giả định chia đều cho hai đơn vị, không thu hồi ưu đãi của hàng còn lại và không hoàn phí giao khi trả một phần. Hãy tính tổng phải trả ban đầu, tiền hoàn khi trả 1 sản phẩm và tổng thực chi còn lại. Nêu vì sao trả một sản phẩm không đồng nghĩa được hoàn một nửa mọi thành phần của giao dịch.

### Bài 4 — Đặc tả tranh chấp tồn cuối và yêu cầu gửi lại

Chào bán T của nhà bán A còn đúng 1 chiếc khả dụng, giá 300.000 đồng, không có giảm giá hoặc phí giao. Khách K1 gửi yêu cầu mua 1 chiếc với mã R1; khách K2 gửi yêu cầu độc lập R2 cũng mua 1 chiếc. Sau đó K1 gửi lại R1 với nội dung không đổi vì chưa nhận được phản hồi. Chính sách: không bán vượt tồn; chỉ khởi tạo thu tiền khi đã giữ hàng thành công; mỗi mã yêu cầu thuộc một khách và một nội dung giao dịch; chưa có yêu cầu nào giữ hàng trước ca này.

Hãy viết: (a) hai nhánh kết quả hợp lệ tùy yêu cầu thắng quyền giữ; (b) ba bất biến về số đơn thành công, lượng giữ và khoản thu; (c) tiêu chí Given–When–Then khi gửi lại R1; (d) kết quả nếu K1 dùng lại R1 nhưng đổi số lượng thành 2. Không giả định K1 luôn thắng chỉ vì đề bài nhắc K1 trước.

<details>
<summary>Gợi ý đối chiếu bài tập</summary>

**Bài 1:** Chưa đủ căn cứ gọi là sàn: nhiều thương hiệu không chứng minh có nhiều nhà bán độc lập trong giao dịch. Cũng chưa đủ căn cứ gọi là bán sỉ: số lượng 60 chỉ là số lượng mua. Hai thông tin cần làm rõ cho luồng đại lý gồm điều kiện tài khoản/hợp đồng được hưởng giá sỉ và quy tắc số lượng/quy cách cùng điều kiện giá tương ứng.

**Bài 2:** Giỏ 18 không đạt MOQ 24, dù là bội số của 6. Giỏ 25 đạt MOQ nhưng không đúng bội số của 6. Giỏ 30 thỏa cả hai; tổng phải trả là 30 × 150.000 = **4.500.000 đồng** theo dữ kiện đã cho. Không áp một quy tắc thay cho quy tắc còn lại.

**Bài 3:** Tiền trước giảm 500.000 đồng; sau giảm của M còn 450.000 đồng. Mã sàn giảm 45.000 đồng, tiền hàng thực trả là 405.000 đồng. Cộng phí giao 20.000 đồng, tổng phải trả ban đầu là **425.000 đồng**. Mỗi đơn vị có tiền hàng thực trả 202.500 đồng, nên hoàn **202.500 đồng** cho 1 sản phẩm. Tổng thực chi còn lại là **222.500 đồng** = 202.500 tiền hàng giữ lại + 20.000 phí giao. Không lấy một nửa 425.000 đồng vì chính sách ca này không hoàn phí giao.

**Bài 4:**

- (a) R1 giữ được chiếc cuối thì R2 bị từ chối vì hết hàng; hoặc R2 giữ được thì R1 bị từ chối. Không có nhánh cả hai đều giữ thành công. Thứ tự nêu tên khách trong đề không chứng minh thứ tự xử lý thực tế.
- (b) Số đơn được chấp nhận thành công **không vượt 1**; tổng lượng giữ hợp lệ **không vượt 1 chiếc**; chỉ yêu cầu thắng được phép khởi tạo thu **300.000 đồng một lần**. Nếu thu tiền chưa thành công thì chưa được ghi nhận đã thu. Mọi lần gửi lại không tạo thêm khoản thu độc lập.
- (c) **Given** R1 đã được hệ thống tiếp nhận cho K1 với nội dung mua 1 chiếc, **When** K1 gửi lại R1 cùng nội dung, **Then** trả cùng giao dịch/kết quả hiện có (hoặc tiến độ xử lý của nó), không tạo đơn, giữ chỗ hay khoản thu mới. Điều này đúng cả khi R1 thành công lẫn đã bị từ chối; nếu đang xử lý phải tiếp tục theo dõi giao dịch ban đầu.
- (d) Trả xung đột vì cùng mã nhưng khác nội dung, không coi số lượng 2 là bản gửi lại hợp lệ và không âm thầm đổi yêu cầu gốc. Khách cần nhận thông tin để gửi một yêu cầu mới nếu muốn đổi giỏ; yêu cầu mới vẫn phải kiểm tra lượng khả dụng thực tế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một cửa hàng bán nhiều thương hiệu chưa đủ căn cứ được phân loại là sàn nhiều nhà bán?
2. MOQ và bội số đóng gói khác nhau thế nào? Vì sao cần giữ hai lý do từ chối riêng?
3. Khi sàn thu tiền một lần cho hàng của A và B, có thể suy ra hai bên có cùng trạng thái giao hàng không? Vì sao?
4. Vì sao cần giữ thông tin nguồn tài trợ ưu đãi trên dòng ngay cả khi bài toán trước mắt chỉ tính tiền khách được hoàn?
5. Nếu thanh toán thành công nhưng giữ hàng thất bại, mô hình nghiệp vụ còn thiếu điều gì khi chỉ có hai trạng thái “chưa thanh toán” và “đã thanh toán”?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. **Số thương hiệu là thuộc tính danh mục, không phải số bên cam kết bán.** Cần xác định bên bán/chào bán của từng dòng và phạm vi trách nhiệm thực tế. Một cửa hàng có thể mua hàng của nhiều thương hiệu rồi tự bán lẻ toàn bộ.
2. **MOQ đặt ngưỡng thấp nhất; bội số quy định bước số lượng được đặt.** Lượng mua có thể đạt ngưỡng nhưng sai quy cách, hoặc đúng quy cách nhưng chưa đạt ngưỡng. Hai lý do riêng giúp khách sửa đúng lượng và giúp kiểm thử không bỏ sót một điều kiện.
3. **Không.** Thu tiền là trạng thái tài chính; thực hiện đơn là trạng thái hàng hóa theo từng phạm vi. A có thể đã giao còn B chưa giao hoặc đã hủy, nên đơn tổng phải tổng hợp được sự khác nhau đó.
4. **Để truy vết giảm giá nào đã hình thành tiền thực trả và thuộc trách nhiệm của bên nào.** Khách có thể nhận một con số hoàn duy nhất, nhưng xử lý sau đó không được quy mọi ưu đãi thành tiền nhà bán đã nhận. Thông tin này hỗ trợ đối soát mà không biến phép tính hoàn khách thành công thức quyết toán nhà bán.
5. **Thiếu nhánh xử lý cam kết hàng không thực hiện được và kết quả tiền tương ứng.** Phải phân biệt đơn được chấp nhận hay thất bại, trạng thái giữ/giải phóng hàng, việc vô hiệu hóa hoặc hoàn khoản tiền theo phương thức thanh toán, và kết quả chờ xác minh nếu phản hồi chưa rõ. Không thể chuyển toàn bộ đơn thành “thành công” chỉ vì thu tiền thành công.

</details>

## Checklist nghiệm thu

- [ ] Xác định bên cam kết bán trên từng dòng, không suy từ số lượng thương hiệu hoặc hình thức giao diện.
- [ ] Tách điều kiện tài khoản/hợp đồng sỉ khỏi kiểm tra MOQ và bội số đóng gói.
- [ ] Gắn dòng với đúng chào bán, biến thể và nhà bán tại thời điểm khách chấp nhận.
- [ ] Mô tả thứ tự tính ưu đãi, phạm vi ngưỡng, nguồn tài trợ và quy tắc phân bổ/làm tròn.
- [ ] Kiểm chứng tổng tiền của các dòng và phí riêng bằng đúng tổng phải trả của giao dịch.
- [ ] Có tiêu chí hai khách tranh chấp tồn cuối mà tổng lượng giữ hợp lệ không vượt tồn khả dụng.
- [ ] Có kết quả rõ khi một nhà bán giữ hàng thất bại, phù hợp chính sách chốt toàn giỏ hoặc chốt một phần.
- [ ] Kiểm chứng gửi lại cùng mã/cùng nội dung không sinh đơn, giữ tồn hoặc thu tiền trùng; cùng mã/khác nội dung bị phát hiện xung đột.
- [ ] Tách trạng thái thu tiền, giao hàng, chấp nhận trả và hoàn tiền; không dùng trạng thái này thay bằng chứng cho trạng thái kia.
- [ ] Tính hoàn một phần theo điều kiện đã chốt, kiểm tra lượng và tiền còn có thể hoàn, không tác động nhầm dòng khác hoặc hoàn trùng.

## Kết luận

Phân loại mô hình đúng giúp BA tìm đúng nơi đặt quy tắc: bán lẻ trực tiếp nhấn mạnh bộ cam kết của cửa hàng; bán sỉ bổ sung điều kiện quan hệ thương mại và lượng mua; sàn nhiều nhà bán bổ sung nhiều phạm vi chào bán, thực hiện và ưu đãi trong cùng trải nghiệm mua.

Kết quả phân tích phải đi xa hơn nhãn “B2C”, “B2B” hay “marketplace”. Với mỗi dòng hàng, cần xác định được giá đã chốt, quyền ưu đãi, số lượng được cam kết và phần tiền có thể hoàn. Một thiết kế chỉ xử lý được tổng tiền toàn đơn nhưng không xử lý được dòng bị hủy, yêu cầu gửi lại hoặc sản phẩm cuối vẫn chưa thể hiện đầy đủ mô hình nghiệp vụ.

## Tài liệu tham khảo

1. [OECD](https://www.oecd.org/) — Tra cứu tài liệu phương pháp đo lường thương mại điện tử và khái niệm giao dịch được đặt qua mạng. Dùng để phân biệt cách thức đặt hàng với các trục phân loại bên mua/bên bán; không dùng định nghĩa thống kê thay cho chính sách vận hành của từng mô hình.
2. [Shopify Help Center](https://help.shopify.com/) — Tra cứu các mục **B2B**, **Catalogs** và **Quantity rules** về danh mục/giá theo công ty, số lượng tối thiểu và bước số lượng. Đây là ví dụ triển khai chính thức cho khác biệt nghiệp vụ bán sỉ, không phải quy tắc bắt buộc cho mọi hệ thống.
3. [Stripe Connect documentation](https://docs.stripe.com/connect) — Tra cứu mô hình nền tảng/sàn, luồng thu tiền và chuyển tiền cho tài khoản kết nối, cùng xử lý hoàn tiền. Dùng để đối chiếu vì sao một trải nghiệm thanh toán không xóa các phạm vi tài chính của từng bên; lựa chọn luồng cụ thể vẫn cần được chốt trong thiết kế thực tế.
