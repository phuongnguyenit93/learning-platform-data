# Xác định xử lý quà đã giao khi khách trả lại hàng mua

> **Trọng tâm bài học:** Xác định quyền quà còn lại, hiện vật đã giao và phần tiền thực sự cần điều chỉnh khi khách trả hàng mua. **Nguyên tắc cốt lõi:** Mỗi suất quà chỉ được giải quyết một lần theo cam kết có căn cứ; không lấy giá tham khảo của quà làm khoản khấu trừ hay khoản hoàn tự động.

## Mục tiêu học tập

- Phân biệt tiền hàng thực trả, nền xét quyền quà, hiện vật quà và giá trị xử lý khi giữ quà.
- Tính số suất còn được giữ và số suất phải giải quyết qua nhiều lần trả một phần.
- Thiết kế bảng quyết định thu hồi, miễn, giữ quà hoặc chuyển ngoại lệ, có căn cứ áp dụng rõ ràng.
- Đối chiếu quyết toán với từng lệnh hoàn, khoản đang chờ và khoản đảo để ngăn xử lý trùng.
- Viết tiêu chí nghiệm thu cho hai hồ sơ đồng thời, nhận khác kho và thông báo đến muộn.

## 1. Quà đã giao làm thay đổi bài toán trả hàng như thế nào?

Một đơn có dòng quà 0 đồng vẫn có một nghĩa vụ giao hàng thật và một quyền lợi thương mại thật. Khi khách trả lại hàng mua, không thể chỉ lấy số tiền dòng trả nhân với số lượng rồi kết thúc. Cần xác định quyền nhận quà có còn tồn tại, món quà nào đã được giao theo quyền đó, cửa hàng muốn thu hồi hiện vật hay giải quyết bằng một phương án khác, và phương án ấy làm thay đổi tiền hoàn ra sao.

Cũng không thể suy ngược rằng quà mất điều kiện thì khách đương nhiên mắc một khoản nợ bằng giá niêm yết của quà. Giá tham khảo trên danh mục, giá vốn của cửa hàng, giá bán lẻ và giá trị xử lý khi giữ quà là các đại lượng khác nhau. Quy tắc về quyền dùng ưu đãi phải được xác lập và giải thích riêng, thay vì để hệ thống tự lấy một giá bất kỳ để khấu trừ.

Bài học tập trung vào **quà đã giao gắn với một giao dịch mua**. Quà còn ở kho, quà mới được đề xuất trên giỏ, hàng mua kèm có thu tiền và thành phần của một combo có giá phân bổ là những đối tượng liên quan nhưng không được tự động áp cùng một cách hoàn tiền.

Các chính sách và con số trong bài là **giả định nghiệp vụ để học và thiết kế yêu cầu**, không phải kết luận về quyền pháp lý của khách hoặc quyền khấu trừ của cửa hàng. Khi triển khai thật, phương án thu hồi, thu phí hoặc giảm tiền hoàn phải được bên có thẩm quyền xác nhận là hợp lệ và phù hợp với cam kết đã công bố. Bài không lấy sự tồn tại của một ô cấu hình làm bằng chứng rằng chính sách đó được phép áp dụng.

### Một tình huống mở đầu

Khách mua hàng thực trả 900.000 đồng và nhận một túi quà miễn phí. Chương trình yêu cầu giữ lại ít nhất 800.000 đồng hàng đủ điều kiện. Khách trả một sản phẩm đã thực trả 270.000 đồng, trong khi túi quà đã được giao từ tuần trước.

Bốn kết quả dưới đây là bốn chính sách khác nhau, không phải bốn bước được cộng liên tiếp:

- Khách gửi lại túi quà cùng hàng mua và nhận tiền hoàn của sản phẩm trả.
- Cửa hàng cho khách giữ quà, không giảm tiền hoàn.
- Hai bên áp dụng phương án giữ quà có giá trị xử lý đã xác định và đủ điều kiện áp dụng.
- Hồ sơ được chuyển xử lý ngoại lệ vì quà không còn, chính sách thiếu hoặc đang có tranh chấp.

Yêu cầu nghiệp vụ phải chỉ ra khi nào chọn từng kết quả. Không được để nhân viên kho, màn hình hoàn tiền và bộ máy khuyến mãi tự chọn ba kết quả khác nhau cho cùng một lần trả.

## 2. Tách hàng mua, quyền nhận quà và món quà đã giao

### 2.1. Ba đối tượng và các khóa liên kết

| Đối tượng | Điều cần biết | Khóa liên kết gợi ý |
| --- | --- | --- |
| Dòng hàng mua | Mã hàng, số lượng đã giao, số lượng đã được nhận trả, tiền thực trả đã phân bổ | Mã đơn, mã dòng đơn, phiên bản giá đã chốt |
| Quyền nhận quà | Điều kiện đạt quyền, phạm vi tính điều kiện, số suất, phiên bản chính sách | Mã quyền lợi, mã chương trình, nhóm điều kiện |
| Dòng quà thực hiện | Quà đã chọn hoặc đã thay, số lượng cam kết, đã giao, đã nhận lại | Mã dòng quà, mã suất quà, mã giao hàng |

Một quyền có thể được thực hiện bằng món quà thay thế đã được khách chấp nhận. Khi đó cần thu hồi đúng nghĩa vụ đã được thực hiện, không yêu cầu cả món quà ban đầu lẫn món thay thế. Ngược lại, hai suất quà khác nhau cùng dùng một SKU vẫn là hai đơn vị hiện vật, không phải một suất chỉ vì tên hàng giống nhau.

Dòng trả hàng phải tham chiếu dòng đơn gốc. Không dùng riêng mã sản phẩm vì khách có thể mua cùng SKU ở hai dòng, có giá hoặc quyền ưu đãi khác nhau. Với quà, mã suất hoặc liên kết về quyền lợi giúp tránh việc một món đã nhận lại bị yêu cầu trả lần nữa trong hồ sơ sau.

### 2.2. Bốn loại giá trị không được trộn

1. **Tiền thực trả của hàng mua:** nguồn chính để tính tiền hoàn cho lượng hàng được chấp nhận trả.
2. **Giá trị xét điều kiện nhận quà:** nền tiền hoặc số lượng mà chính sách dùng để xác định quyền; có thể khác tiền thực trả.
3. **Tiền đã thu cho dòng quà:** trong ví dụ quà miễn phí là 0 đồng; trả quà riêng không tự sinh tiền hoàn theo giá tham khảo.
4. **Giá trị xử lý khi không thu hồi quà:** chỉ tồn tại nếu có một phương án được xác định, hợp lệ và áp dụng được cho trường hợp cụ thể; không tự lấy từ ba giá trị trên.

Nếu một “quà tặng” đã nhận phân bổ một phần tiền khách thực trả vì thực chất được bán trong bộ có giá chung, cần nhận diện lại mô hình. Không được vừa tính nó là hàng 0 đồng để giảm nghĩa vụ hoàn, vừa tính nó là hàng có giá để tăng số tiền bị giữ lại.

### 2.3. Trả quà không đồng nghĩa hoàn tồn bán được

Nhận lại hiện vật, công nhận nghĩa vụ trả quà đã hoàn tất và cho hàng quay lại tồn có thể bán là ba quyết định khác nhau. Quà đã mở bao bì có thể vẫn được chấp nhận thu hồi theo chính sách nhưng phải đi vào khu kiểm tra, không quay thẳng vào lượng có thể hứa bán. Một món không đủ điều kiện bán lại cũng không mặc nhiên làm mất toàn bộ quyền hoàn tiền của dòng hàng mua.

## 3. Xác định quyền nhận quà sau khi trả hàng

### 3.1. Chốt nền xét điều kiện

Phải biết chương trình xét theo điều gì trước khi tính lại:

- Tổng tiền hàng đủ điều kiện trước hay sau từng loại giảm giá.
- Số lượng hàng mua còn giữ, số bộ hoàn chỉnh hoặc số nhóm hàng đạt điều kiện.
- Từng dòng, một nhóm dòng trong đơn hay toàn bộ đơn gốc.
- Một lần nhận duy nhất, mỗi bội số ngưỡng hay bậc cao nhất.
- Cùng một đơn hay một tập giao dịch đã được chương trình xác định sẵn.

Ví dụ, “mua đủ 800.000 đồng được quà” không trả lời được liệu phí giao hàng 30.000 đồng hoặc hàng nằm ngoài chương trình có giúp đạt ngưỡng không. Nếu không làm rõ, cùng một lần trả có thể bị xem là mất quyền ở trang đơn nhưng vẫn đủ quyền ở màn hình chăm sóc khách hàng.

Trong các công thức của bài, phạm vi là **một đơn gốc và một nhóm quyền quà đã chốt**. Không tự cộng đơn khác để bù ngưỡng, trừ khi chương trình thực sự có quy tắc gộp và dữ liệu theo dõi tương ứng.

### 3.2. Dùng hàng còn giữ và giá trị lịch sử

Với một dòng hàng `i`, xét lượng đã được giao và các lần trả đã được chấp nhận ghi nhận:

```text
Lượng còn giữ i
= Lượng đã giao i − Lượng đã chấp nhận trả lũy kế i

Giá trị còn giữ đủ điều kiện
= Tổng giá trị lịch sử của lượng còn giữ thuộc phạm vi chương trình
```

“Giá trị lịch sử” được lấy theo nền của chính sách đã chốt. Nếu nền là tiền sau voucher, cần dùng phần voucher gắn với đơn vị hoặc phần lượng tương ứng của đơn gốc. Không lấy giá hiện tại của danh mục hoặc chương trình đang chạy hôm nay.

Nếu hàng chưa giao đã được hủy, phần đó không được xuất hiện như hàng khách đang giữ. Khi một quy trình dùng lượng đã xác nhận để xét quyền trước giao, phải có bước chuyển rõ sang lượng thực hiện khi đối soát giao và trả. Không đếm cùng một đơn vị vừa là hủy chưa giao, vừa là trả sau giao.

### 3.3. Thời điểm yêu cầu và thời điểm quyết toán khác nhau

Một yêu cầu trả chưa được tiếp nhận không đủ để kết luận khách đã trả hàng. Có thể cần hai kết quả:

- **Dự kiến:** nếu yêu cầu hiện tại được chấp nhận toàn bộ, khách còn đủ điều kiện hay không; dùng để thông báo phương án gửi kèm quà.
- **Đã chốt:** dựa trên lượng thực nhận và được chấp nhận sau kiểm tra; dùng để quyết toán tiền và đóng nghĩa vụ.

Nếu khách yêu cầu trả hai đơn vị nhưng kho chỉ nhận một, kết quả dự kiến không được dùng nguyên trạng để hoàn tiền cả hai. Nếu hồ sơ bị rút, phần ảnh hưởng đang giữ cho hồ sơ đó phải được giải phóng, không để quyền quà mắc ở trạng thái mất điều kiện vĩnh viễn.

Với nhiều hồ sơ đang mở, hệ thống cần nhìn được **tập thay đổi đang dự kiến** để không đưa ra các cam kết mâu thuẫn. Tuy nhiên, mỗi khoản ghi nhận cuối cùng vẫn phải dựa trên sự kiện đã xác nhận và có cơ chế xử lý khi một hồ sơ thất bại.

### 3.4. Tính quyền còn lại rồi mới tính phần cần thu hồi

```text
Số suất vượt quyền sau trả
= max(0, Số suất đã giao thuộc nhóm − Số suất còn được phép giữ)

Số suất còn phải giải quyết
= Số suất vượt quyền sau trả
  − Số suất đã giải quyết hợp lệ cho cùng nhóm quyền
```

“Số suất đã giải quyết” gồm hiện vật được chấp nhận thu hồi, suất được miễn thu hồi hoặc suất đã giải quyết bằng phương án giữ quà, theo chính sách của nhóm. Không trộn số lượng hiện vật với tiền mà không có liên kết về đúng suất.

Nếu chương trình chỉ tặng một quà khi đủ ngưỡng, lần trả đầu làm mất quyền thì các lần trả tiếp theo không tạo ra thêm một món quà phải thu hồi. Nếu chương trình theo bội số, phải tính lại số suất cụ thể, không coi quyền quà chỉ có hai trạng thái có hoặc không.

## 4. Ma trận chính sách xử lý quà đã giao

### 4.1. Các nhánh phải có quyết định rõ

| Tình huống sau nhận trả | Quyền quà còn lại | Quyết định nghiệp vụ cần có | Không được suy ngầm |
| --- | --- | --- | --- |
| Hàng còn giữ vẫn đạt điều kiện | Giữ nguyên đủ suất | Giữ quà, hoàn tiền hàng theo lượng được chấp nhận | Không thu hồi vì cứ có trả hàng là phải trả quà |
| Mất một phần suất trong chương trình nhiều suất | Ít hơn số đã giao | Xác định đúng số suất vượt và món gắn với suất đó | Không thu hồi toàn bộ quà nếu chỉ vượt một suất |
| Mất quyền; khách gửi quà về đủ điều kiện tiếp nhận | Không còn suất cần giữ | Ghi nhận thu hồi hiện vật một lần | Không giảm tiền hoàn thêm vì cùng suất đã thu hồi |
| Mất quyền; có phương án cho giữ không thu tiền | Không còn điều kiện nhưng có miễn xử lý | Lưu quyết định miễn và người/phạm vi phê duyệt | Không phát sinh công nợ tự động |
| Mất quyền; có phương án giữ quà được áp dụng | Suất được giải quyết theo thỏa thuận phù hợp | Tính đúng giá trị xử lý, ghi nhận một lần và giải thích | Không dùng giá niêm yết hiện tại thay giá trị đã xác định |
| Quà hỏng, mất hoặc không thể gửi lại | Cần xử lý ngoại lệ | Xác minh nguyên nhân, chính sách và phương án được chấp thuận | Không tự từ chối tiếp nhận hàng mua |
| Thiếu chính sách hoặc khách không đồng ý kết quả | Chưa đủ căn cứ quyết toán phần quà | Chuyển giải quyết ngoại lệ, giữ rõ phần đang tranh luận | Không âm thầm khấu trừ rồi đánh dấu hồ sơ hoàn tất |

### 4.2. Nguyên nhân trả ảnh hưởng chính sách, không sửa lịch sử

Cửa hàng có thể chọn cách xử lý khác nhau giữa đổi ý, giao sai hàng, hàng lỗi, hoặc chính quà bị giao sai. Đây phải là một bảng chính sách được xác nhận, không phải quyết định ngẫu hứng của nhân viên.

Ví dụ học tập: với hàng lỗi thuộc trách nhiệm cửa hàng, chính sách mẫu cho khách giữ quà và không xử lý giá trị quà; với trả vì không còn nhu cầu, chính sách mẫu yêu cầu giải quyết suất quà vượt quyền. Hai nhánh này độc lập. Không chuyển nhánh từ “đổi ý” sang “hàng lỗi” chỉ để làm khớp số tiền đã hoàn, cũng không dùng nhánh đổi ý để mặc định giảm tiền hoàn của hàng lỗi.

Lý do khách khai, lý do kho xác nhận và lý do cuối cùng được dùng cho quyết định phải phân biệt được. Khi thay đổi lý do sau xác minh, cần tính lại phần chênh lệch chính sách và lưu vết, thay vì sửa đè số tiền đã thực trả hoặc xóa sự kiện hoàn trước đó.

### 4.3. Thông tin phải cho khách biết

Trước khi khách quyết định gửi hàng, cần thể hiện:

1. Những dòng và số lượng dự kiến được nhận trả.
2. Giá trị hàng còn giữ và kết quả quyền quà sau lần trả dự kiến.
3. Món quà nào cần gửi kèm, nếu có, với dấu hiệu nhận diện phù hợp.
4. Các phương án khác đang thực sự áp dụng được, không chỉ là lựa chọn trang trí.
5. Tiền hoàn dự kiến theo từng phương án; phí giao hàng và khoản xử lý quà phải tách riêng.
6. Điều gì còn phải chờ kiểm tra và lúc nào kết quả được chốt.

Không nên chỉ hiển thị “hoàn 190.000 đồng” nếu tiền hàng trả là 270.000 đồng. Khách cần hiểu 80.000 đồng chênh lệch là gì, thuộc suất nào, được quyết định theo căn cứ nào và có đang là con số dự kiến hay không.

## 5. Ví dụ hoàn chỉnh: trả một phần đơn có quà đã nhận

### 5.1. Dữ kiện gốc và chính sách mẫu

Đơn `DH-QUA-01` đã được giao đủ, tiền khách đã trả gồm:

| Dòng | Lượng mua | Giá trước voucher | Voucher được phân bổ | Tiền hàng thực trả |
| --- | --- | --- | --- | --- |
| A | 2 | 600.000đ | 60.000đ | 540.000đ, tức 270.000đ mỗi đơn vị |
| B | 1 | 400.000đ | 40.000đ | 360.000đ |
| G, quà | 1 | Không dùng làm giá tính hoàn | 0đ | 0đ |
| Tổng hàng mua | 3 | 1.000.000đ | 100.000đ | 900.000đ |

Phí giao hàng gốc là 30.000 đồng. Tổng tiền đã thu là **930.000 đồng**.

Chương trình tặng một G nếu tiền hàng mua còn giữ sau các ưu đãi đạt ít nhất **800.000 đồng**. Không tính phí giao hàng hoặc quà vào ngưỡng. Voucher 100.000 đồng của đơn này đã chốt và **không bị thu hồi khi trả hàng** theo giả định riêng của ví dụ; chỉ hoàn theo số tiền thực trả đã phân bổ. Không lấy quy tắc về quà để tự thêm một khoản thu hồi voucher khác.

Chính sách mẫu cho trả vì không còn nhu cầu:

- Nếu còn đạt ngưỡng, khách giữ G, không có khoản xử lý quà.
- Nếu mất ngưỡng, khách có thể gửi lại G theo điều kiện tiếp nhận đã công bố.
- Một phương án giữ G với giá trị xử lý **80.000 đồng cho đúng một suất** đã được xác định từ giao dịch và chỉ áp dụng khi đủ căn cứ, có xác nhận phù hợp; đây không phải giá bán mặc định của quà.
- Nếu không đủ căn cứ cho phương án đó, hồ sơ chuyển xử lý ngoại lệ; không tự trừ 80.000 đồng.
- Phí giao hàng gốc không được hoàn trong nhánh đổi ý của ví dụ. Không có phí trả hàng trong các phép tính dưới đây.

Quà G có thể có giá tham khảo 120.000 đồng trên danh mục, nhưng **120.000 đồng không tham gia bất kỳ phép hoàn nào ở đây**.

### 5.2. Trả một A và gửi lại G

Khách yêu cầu trả một A. Sau kiểm tra, kho chấp nhận một A và một G:

```text
Hàng còn giữ = một A + một B
Giá trị còn giữ = 270.000 + 360.000 = 630.000đ
630.000 < 800.000 → không còn quyền giữ G theo ngưỡng

Tiền hoàn hàng mua = 270.000đ
Khoản xử lý giữ quà = 0đ, vì G đã được chấp nhận thu hồi
Tiền hoàn lần này = 270.000đ
```

Sau hoàn, tổng tiền khách đã trả ròng là 930.000 − 270.000 = **660.000 đồng**, gồm hàng giữ 630.000 đồng và phí giao hàng gốc 30.000 đồng. G đã được tiếp nhận, không còn nghĩa vụ thu hồi mở cho suất này.

Quà có thể đi vào khu kiểm tra hoặc xử lý không bán lại. Quyết định tồn kho không làm tiền hoàn tự chuyển từ 270.000 xuống 190.000 đồng sau khi cửa hàng đã công nhận nghĩa vụ trả quà được hoàn tất, trừ khi có một quyết định khác có căn cứ và quy trình xử lý riêng. Không dùng chất lượng bán lại như một khoản trừ ngầm.

### 5.3. Trả một A và giữ G theo phương án được áp dụng

Đây là nhánh **thay thế** nhánh 5.2, bắt đầu từ cùng đơn gốc, không phải lần trả tiếp theo:

```text
Tiền hàng được hoàn = 270.000đ
Giá trị xử lý đúng một suất G = 80.000đ
Tiền hoàn lần này = 270.000 − 80.000 = 190.000đ
```

Sau hoàn, tiền đã trả ròng là 930.000 − 190.000 = **740.000 đồng**, được giải thích bởi hàng giữ 630.000 đồng, phí giao hàng 30.000 đồng và phương án giữ G 80.000 đồng.

Màn hình đối soát cần cho thấy cả 270.000 và 80.000 đồng, không ghi lại đơn giá A thành 190.000 đồng. A vẫn có tiền thực trả gốc là 270.000 đồng; 80.000 đồng là cách xử lý một quyền lợi khác. Liên kết khoản xử lý với suất G giúp lần trả sau không bị trừ lần nữa.

### 5.4. Trả tiếp B sau nhánh giữ G

Sau nhánh 5.3, khách trả tiếp B, được chấp nhận trả 360.000 đồng. Suất G đã được giải quyết 80.000 đồng ở lần đầu:

```text
Tiền hàng hoàn lần hai = 360.000đ
Khoản xử lý quà tăng thêm = 0đ
Tiền hoàn lần hai = 360.000đ

Tổng hoàn lũy kế = 190.000 + 360.000 = 550.000đ
Tiền trả ròng còn lại = 930.000 − 550.000 = 380.000đ
                     = một A 270.000 + phí giao 30.000 + giữ G 80.000
```

Nếu hệ thống trừ thêm 80.000 đồng lần hai, phép cộng tiền vẫn có thể không âm, nhưng khách bị xử lý **hai lần cho một suất quà**. Vì vậy, kiểm tra giới hạn tổng tiền hoàn chưa đủ; phải kiểm tra sổ xử lý quyền lợi.

Nếu sau đó trả nốt A còn lại trong cùng giả định, tiền hoàn hàng mua cộng dồn trước xử lý quà là 900.000 đồng. Giữ G theo phương án 80.000 đồng dẫn đến tổng hoàn hàng mua ròng **820.000 đồng**, không phải 660.000 đồng do trừ 80.000 ba lần. Phí giao hàng 30.000 đồng vẫn nằm ngoài khoản hoàn của nhánh này.

### 5.5. Gửi lại quà sau khi đã giải quyết giữ quà

Chính sách mẫu chỉ cho mở lại việc xử lý G nếu điều kiện và thời hạn cho phép. Nếu cửa hàng chấp nhận G về sau và chấp thuận đảo khoản giữ quà 80.000 đồng, cần một khoản điều chỉnh có tham chiếu về lần xử lý trước.

Không tạo “hoàn giá quà 120.000 đồng”. Dòng G chưa từng thu 120.000 đồng. Khoản cần đảo là **80.000 đồng đã thực sự làm giảm tiền hoàn**. Phải kiểm tra khoản 80.000 đó đã được đảo trước chưa và tổng tiền ra có còn trong giới hạn tiền đã thu cùng các điều chỉnh được duyệt hay không.

Nếu giữ nhánh 5.4 rồi nhận lại G hợp lệ, tổng hoàn trở thành 550.000 + 80.000 = **630.000 đồng**; khách giữ một A 270.000 đồng và đã chịu phí giao 30.000 đồng, tổng trả ròng 300.000 đồng. G không còn ở khách và khoản xử lý quà cũng không còn hiệu lực.

### 5.6. Sản phẩm đặc tả đầu-cuối: sổ quyết định và tiêu chí chuyển trạng thái

Đầu ra dưới đây triển khai **nhánh giữ G của mục 5.3, tiếp mục 5.4 rồi mục 5.5**, không cộng nhánh thu hồi G ngay ở mục 5.2. Bổ sung định danh để kiểm chứng: nhóm quyền `QUYEN-G-01`, suất `SUAT-G-01`, dòng quà thực giao `DG-01`. Những mã này chỉ đặt tên cho đúng một quyền và một G đã có, không tạo quà hoặc khoản thu mới.

Tại giỏ gốc, hai A và một B có tiền hàng sau voucher 900.000đ, đạt ngưỡng 800.000đ. Phí 30.000đ không giúp đạt ngưỡng; G nhận quyền giá 0đ. Khi đơn được chấp nhận, phải giữ được hàng mua và một G, chốt phiên bản quy tắc và phân bổ của mục 5.1. Nếu quà chưa giữ được thì đây chưa phải cam kết giao G đã hoàn tất. Sổ mẫu bắt đầu với trường hợp đã giữ, đã thu đủ 930.000đ và giao đủ hai A, một B, một G; chỉ từ đó mới mở luồng **quà đã giao** của bài.

| Mốc | Sự kiện đã được xác nhận | Kết quả quyền/hiện vật | Quyết toán và tiền quan sát được |
| --- | --- | --- | --- |
| CS00 | Chấp nhận giỏ gốc và giữ đủ hàng | Một suất G được cam kết theo `QUYEN-G-01`; chưa phải đã giao | Tiền phải thu 930.000đ; chưa suy ra đã thu |
| CS01 | Thu 930.000đ thành công, giao đủ các dòng | Hai A, một B và `DG-01` đã đến khách; không còn giữ kho cho lượng đã xuất | Hoàn thành công 0đ; tiền đã thu ròng 930.000đ |
| CS02 | R-A yêu cầu trả một A và chọn phương án giữ G đủ căn cứ | Dự kiến còn 630.000đ, mất quyền theo ngưỡng; `SUAT-G-01` dự kiến giải quyết bằng giữ quà | Dự kiến hoàn 190.000đ; chưa giảm lượng hàng còn giữ đã chốt hoặc ghi tiền đã ra |
| CS03 | Chấp nhận nhận trả đúng một A; quyết định giữ G 80.000đ được xác nhận | Hàng còn giữ A + B = 630.000đ; một suất đã giải quyết theo giữ G, G vẫn ở khách | Duyệt 270.000 − 80.000 = 190.000đ; lệnh `HT-A` chờ, giữ hạn mức 190.000đ; thành công vẫn 0đ |
| CS04 | `HT-A` thành công, cùng kết quả đến lại | Không thêm suất, không xử lý G lần hai | Chỉ ghi thành công 190.000đ một lần; chờ 0đ; tiền ròng 740.000đ |
| CS05 | R-B chấp nhận trả B, lệnh `HT-B` chờ | Hàng còn giữ một A = 270.000đ; `SUAT-G-01` đã giải quyết, tăng thêm 0đ | Duyệt hoàn B 360.000đ; thành công 190.000đ và chờ 360.000đ, không gộp thành đã hoàn 550.000đ |
| CS06 | `HT-B` thành công | G vẫn ở khách theo cùng phương án giữ quà | Hoàn thành công lũy kế 550.000đ; tiền ròng 380.000đ = A 270.000 + phí 30.000 + giữ G 80.000 |
| CS07 | G được nhận về và chấp nhận; có quyết định cho đảo khoản 80.000đ | `DG-01` nhận một lần, vào khu kiểm tra; suất đổi sang thu hồi hiện vật có lịch sử, không thành suất mới | Lệnh điều chỉnh `DC-G` tham chiếu khoản 80.000đ trước; chờ 80.000đ, thành công vẫn 550.000đ |
| CS08 | `DC-G` thành công | Khoản giữ G còn hiệu lực 0đ; không còn nghĩa vụ thu hồi mở | Tổng hoàn 630.000đ; tiền ròng 300.000đ = A 270.000 + phí 30.000; không hoàn giá tham khảo 120.000đ |

**Bốn lựa chọn thiết kế và lý do:**

1. **Khóa theo nhóm quyền và suất, không chỉ SKU.** SKU G có thể xuất hiện ở nhiều đơn; `SUAT-G-01` cho biết đúng suất nào đã thu hồi hoặc đã xử lý tiền, giúp R-B không trừ 80.000đ lần nữa.
2. **Giữ nguyên phân bổ hàng mua.** A vẫn thực trả 270.000đ và B 360.000đ. Tách khoản 80.000đ giúp giải thích tiền hoàn và đảo chính xác mà không viết lại lịch sử giá của A.
3. **Tách quyết định, tiền chờ và tiền thành công.** CS03 không chứng minh 190.000đ đã đến khách. Khóa hạn mức và mã lệnh ngăn một lần nhấn lại dùng lại cùng nguồn tiền; nếu chưa rõ kết quả phải tra soát lệnh cũ.
4. **Tách chấp nhận thu hồi khỏi khả dụng bán.** CS07 kết thúc nghĩa vụ hiện vật theo quyết định tiếp nhận, nhưng G vẫn phải qua kiểm tra. Không tăng tồn hứa bán hoặc giữ khoản tiền quà chỉ vì chưa bán lại được.

**Bộ tiêu chí Given–When–Then cho sản phẩm mẫu:**

| Mã | Given — dữ kiện | When — sự kiện | Then — kết quả phải kiểm chứng |
| --- | --- | --- | --- |
| GWT01 | CS01, có một G đã giao, hàng sau voucher 900.000đ | R-A chỉ mới được tạo | Báo dự kiến còn 630.000đ; chưa ghi hàng đã trả hoặc tiền đã hoàn |
| GWT02 | R-A được nhận đúng một A, phương án giữ G 80.000đ đã được xác nhận đủ căn cứ | Chốt quyết toán | Hoàn được duyệt 190.000đ, phần hàng 270.000đ và xử lý G 80.000đ hiển thị tách; lưu đúng suất |
| GWT03 | `HT-A` đã gửi, kết quả chưa rõ | Nhân viên gửi lại cùng ý định và nội dung | Trả trạng thái của `HT-A`, không lập thêm lệnh và không trừ thêm G |
| GWT04 | CS04 và suất đã giải quyết giữ G | R-B được nhận và chốt | Khoản quà tăng thêm 0đ; chỉ lập hoàn B 360.000đ, tổng thành công chưa tăng khi lệnh còn chờ |
| GWT05 | CS06, G được tiếp nhận hợp lệ, được duyệt đảo | Lập `DC-G`, sau đó kết quả thành công đến hai lần | Đảo đúng 80.000đ một lần, tổng hoàn 630.000đ; cộng nhận G một lần, không mặc định cộng tồn bán được |
| GWT06 | Nhánh độc lập từ CS02: chưa có căn cứ cho giữ G 80.000đ | Nhân viên chốt phương án giữ quà | Không tự khấu trừ; lưu ngoại lệ và phần đủ căn cứ theo quy tắc đã duyệt, không giả báo đã hoàn 190.000đ |
| GWT07 | Nhánh độc lập từ CS01: hai hồ sơ đồng thời trả A và B, đều đang nhìn suất chưa giải quyết | Một hồ sơ chốt trước, hồ sơ kia chốt trên dữ liệu cũ | Hồ sơ sau phải đọc lại nhóm quyền; tổng chỉ một suất được giải quyết, không có hai khoản 80.000đ |
| GWT08 | `DC-G` đang chờ kết quả, sự kiện kho nhận G đã ghi | Kho khác gửi lại thông báo của cùng hiện vật, hoặc thanh toán gốc báo muộn | Không nhận thêm G, cấp quà thêm hoặc hoàn thêm; giữ `DC-G` cho tới kết quả/đối soát tương ứng |

GWT06 và GWT07 là **nhánh thay thế độc lập**, không cộng các khoản dự kiến của chúng vào CS00–CS08. Nếu hai hồ sơ đồng thời chọn hai cách giải quyết khác nhau cho cùng suất, phải dừng chốt trên bản cũ và xác nhận lại kết quả mới; không lấy việc “tổng hoàn vẫn dưới 930.000đ” để cho phép cả hai quyết định cùng tồn tại.

## 6. Nhiều quà, nhiều bậc và quà thay thế

### 6.1. Không phải trả một món hàng là trả một món quà

Giả sử chương trình khác tặng một G cho mỗi 500.000 đồng hàng còn giữ đủ điều kiện, tối đa hai G. Đơn đã chốt tiền hàng 1.200.000 đồng và giao hai G. Khách trả lượng hàng có giá trị lịch sử 500.000 đồng:

```text
Giá trị còn giữ = 1.200.000 − 500.000 = 700.000đ
Số suất còn được giữ = min(2, floor(700.000 / 500.000)) = 1
Đã giao 2 suất → chỉ có 1 suất vượt quyền cần giải quyết
```

Nếu một G đã được nhận lại trong hồ sơ này, lần trả tiếp theo giảm giá trị còn giữ từ 700.000 xuống 400.000 đồng mới làm mất suất còn lại. Không được yêu cầu hai quà ở lần đầu rồi lại một quà ở lần sau.

Ví dụ này độc lập với `DH-QUA-01`. Không áp giá trị xử lý 80.000 đồng hoặc ngưỡng 800.000 đồng của đơn trước vào đây nếu chưa được cung cấp chính sách tương ứng.

### 6.2. Bậc cao nhất và bậc cộng dồn cho kết quả khác nhau

- Với chính sách **chọn một quà theo bậc cao nhất**, mất bậc cao không tự tạo ra việc đã giao thêm một quà ở bậc thấp. Cần quy tắc đổi về quà bậc thấp, giữ quà cũ hoặc giải quyết chênh lệch nếu có.
- Với chính sách **cộng dồn quà các bậc**, phải tính từng suất gắn với bậc và xác định bậc nào còn hiệu lực.
- Với chương trình **khách tự chọn một trong nhiều món**, nghĩa vụ thu hồi bám món thực giao theo lựa chọn đã chốt, không phải món mặc định trên banner.

Nếu cho đổi quà khi tụt bậc, đó là một quá trình có hàng nhận vào, hàng gửi ra và chấp thuận của khách. Không chỉ đổi mã quà trên đơn đã giao rồi xem như kho đã nhận đủ quà cũ.

### 6.3. Món thay thế và quà nhận khác kiện

Đơn ban đầu chọn G1 nhưng cửa hàng giao G2 thay thế theo chấp thuận. Hồ sơ trả phải hiển thị G2 đã giao và nguồn liên kết về cùng suất. G1 chưa xuất không được xuất hiện như một hiện vật còn phải thu hồi.

Nếu hàng mua và quà giao tách kiện, kiểm tra giao quà thực tế trước khi yêu cầu khách gửi lại. Một đơn có dòng G nhưng chưa giao G cần hủy hoặc điều chỉnh nghĩa vụ giao còn mở, không tạo phiếu nhận lại cho món khách chưa từng nhận.

Nếu quà được giao sau khi hệ thống đã nhận yêu cầu trả hàng mua, cần đối soát mốc quyết định và trạng thái thực hiện. Việc gửi yêu cầu trả không tự chứng minh món quà đã bị chặn ở kho. Khi quà vẫn bị giao, hồ sơ ngoại lệ phải giải quyết phần hiện vật ấy, tránh để hệ thống vừa báo “đã hủy giao quà” vừa đòi khách trả quà.

## 7. Quy trình đầu cuối và trạng thái cần tách

### 7.1. Luồng nghiệp vụ đề xuất

1. **Tiếp nhận yêu cầu:** xác định đơn, dòng, lượng, lý do, các hồ sơ trả trước và quyền quà liên quan.
2. **Tính kết quả dự kiến:** tính hàng còn giữ nếu chấp nhận yêu cầu; cho biết suất quà nào có thể vượt quyền.
3. **Chọn cách xử lý:** thông báo phương án áp dụng; ghi nhận điều kiện và xác nhận cần thiết, hoặc chuyển ngoại lệ.
4. **Hướng dẫn gửi hàng:** phân biệt hàng mua và quà; nếu khác kiện vẫn phải có liên kết về cùng hồ sơ hoặc nhóm hồ sơ.
5. **Nhận và kiểm tra:** ghi nhận lượng hàng mua được chấp nhận, quà thực nhận và kết quả tiếp nhận quà; không dùng mỗi nhãn vận đơn làm bằng chứng đủ.
6. **Chốt lại quyền:** dùng kết quả thực tế và các quyết định cùng nhóm quyền để xác định phần phải giải quyết cuối cùng.
7. **Lập quyết toán:** tách tiền hàng, phí, khoản xử lý quà, khoản điều chỉnh trước và số tiền còn có thể hoàn.
8. **Thực hiện hoàn:** gửi lệnh có định danh nhất quán, theo dõi kết quả; chưa coi tiền đã ra chỉ vì đã bấm nút.
9. **Đóng nghĩa vụ:** cập nhật sổ quyền lợi và đối soát tồn; nếu còn nhánh tranh chấp, giữ trạng thái tương ứng thay vì đóng sạch toàn hồ sơ.

```mermaid
flowchart TD
    A["Yêu cầu trả hàng mua"] --> B["Đọc đơn gốc và các hồ sơ liên quan"]
    B --> C["Tính dự kiến quyền quà sau trả"]
    C --> D{"Còn đủ số suất quà?"}
    D -->|"Có"| E["Không yêu cầu thu hồi quà"]
    D -->|"Không"| F["Xác định suất vượt và phương án hợp lệ"]
    F --> G{"Đã có phương án áp dụng?"}
    G -->|"Chưa"| H["Chuyển xử lý ngoại lệ phần quà"]
    G -->|"Có"| I["Ghi nhận gửi quà, giữ quà hoặc miễn xử lý"]
    E --> J["Nhận và kiểm tra hàng thực tế"]
    I --> J
    H --> J
    J --> K["Chốt lượng nhận trả và quyền còn lại"]
    K --> L["Đối chiếu suất đã giải quyết và tiền đã hoàn"]
    L --> M["Quyết toán phần đủ căn cứ và theo dõi hoàn tiền"]
    M --> N["Đóng phần đã xong, giữ rõ ngoại lệ còn mở"]
```

Nhánh ngoại lệ không có nghĩa bắt buộc hoàn một khoản chưa đủ căn cứ. Nó cũng không có nghĩa được tự động chặn mọi phần công việc khác. Phạm vi nào được nhận hàng, được hoàn trước hoặc phải chờ cần được quy định rõ và thể hiện đúng cho khách.

### 7.2. Không gom mọi trạng thái thành “đã hoàn tất”

| Trục trạng thái | Các giá trị ví dụ | Câu hỏi được trả lời |
| --- | --- | --- |
| Hàng mua trả lại | Yêu cầu, đang vận chuyển, đã nhận, chấp nhận một phần, từ chối có lý do | Cửa hàng thực sự nhận trả lượng nào? |
| Quyền quà | Còn đủ, dự kiến thiếu, thiếu đã chốt, được miễn xử lý | Khách còn được giữ bao nhiêu suất? |
| Thu hồi quà | Chưa yêu cầu, chờ gửi, đã nhận chờ kiểm, chấp nhận, ngoại lệ | Hiện vật quà đã được giải quyết đến đâu? |
| Phương án giữ quà | Chưa áp dụng, chờ xác nhận, đã áp dụng, đã đảo | Có khoản giá trị nào đã được ghi nhận? |
| Hoàn tiền | Chưa lập, chờ kết quả, thành công, thất bại, cần đối soát | Tiền đã thực sự hoàn hay mới đang xử lý? |
| Tồn nhận lại | Chờ kiểm, bán được, không bán được, chuyển xử lý | Hàng đã có thể hứa bán tiếp chưa? |

Các trục phải có quan hệ ràng buộc nhưng không được dùng thay nhau. “Đã nhận quà” không phải “đã hoàn tiền”; “hoàn tiền thất bại” không làm quà tự rời kho và quay về khách.

## 8. Công thức quyết toán và giới hạn cần bảo toàn

### 8.1. Tách số phải hoàn và số thực tế đã hoàn

Một mô hình quyết toán cho phạm vi hồ sơ có thể biểu diễn:

```text
Tiền hoàn dự kiến của hồ sơ
= Tiền thực trả của lượng hàng được chấp nhận trả
  + Phí được chấp thuận hoàn trong hồ sơ
  + Điều chỉnh tăng tiền hoàn được duyệt
  − Khoản xử lý quà tăng thêm được áp dụng
  − Khoản khác được phép áp dụng, nếu thật sự có
```

Các thành phần cần có nguồn và phạm vi rõ ràng. Không điền một khoản “khác” để ép kết quả khớp số mà nhân viên muốn trả.

Sau khi lập quyết toán, còn phải phân biệt số tiền được duyệt, số tiền đang yêu cầu hoàn và số tiền đã thành công. Một lệnh đang chờ có thể phải giữ phần hạn mức hoàn để yêu cầu thứ hai không sử dụng lại cùng nguồn tiền. Khi lệnh thất bại chắc chắn và được kết thúc, phần hạn mức đó mới được giải phóng hoặc dùng cho một lần thử tiếp có kiểm soát.

### 8.2. Chỉ tính phần xử lý quà tăng thêm

Với một nhóm quyền lợi, đặt:

- `D_muc_tieu`: tổng giá trị xử lý quà phải ghi nhận sau các kết quả đã chốt, theo phương án áp dụng.
- `D_da_ghi`: tổng giá trị còn hiệu lực đã ghi nhận cho chính nhóm đó.

```text
Chênh lệch cần xử lý = D_muc_tieu − D_da_ghi
```

Nếu chênh lệch dương, đó là giá trị tăng thêm cần xem xét áp dụng. Nếu bằng 0, không xử lý lại. Nếu âm, cần xem xét điều chỉnh đảo theo chính sách; không tự biến số âm thành một khoản thu mới hoặc âm thầm sửa giao dịch cũ.

Công thức không thay thế quyết định hợp lệ về `D_muc_tieu`. Khi căn cứ xử lý quà còn thiếu, không được gán giá niêm yết vào biến này rồi coi kết quả tính toán là đủ thẩm quyền khấu trừ.

### 8.3. Các bất biến nên kiểm thử

1. Lượng hàng mua trả lũy kế không vượt lượng đã giao và được phép nhận trả.
2. Cùng một suất quà không đồng thời có kết quả cuối cùng là thu hồi đủ hiện vật và giữ nguyên toàn bộ khoản giữ quà chưa được đảo.
3. Quà 0 đồng được trả riêng không tự sinh tiền hoàn bằng giá danh mục.
4. Mỗi lần hoàn có nguồn từ lượng, phí hoặc điều chỉnh cụ thể; không hoàn trùng một lượng hàng.
5. Tổng tiền hoàn thành công cộng phần đang giữ cho lệnh chờ không vượt nguồn tiền còn có thể hoàn theo phạm vi được duyệt.
6. Số suất quà cần giải quyết được tính trên cùng nhóm quyền qua nhiều hồ sơ, không khởi tạo lại từ đầu ở mỗi hồ sơ.
7. Một lần thu hồi hiện vật chỉ cộng tồn nhận lại một lần; hàng chờ kiểm chưa được cộng vào tồn bán được.
8. Mỗi giá trị lịch sử và quyết định thay đổi đều có thể truy vết; cập nhật chương trình hiện tại không sửa cam kết cũ.

### 8.4. Khi khoản xử lý quà lớn hơn tiền hàng trả lần này

Không được tự tạo tiền hoàn âm rồi báo “khách nợ” chỉ vì một phép trừ cho kết quả nhỏ hơn 0. Cần xác định cách xử lý được phép: giải quyết quà bằng hiện vật, giới hạn phần áp dụng theo quyết định đã xác nhận, kết hợp các hồ sơ trong phạm vi được phê duyệt hoặc chuyển ngoại lệ.

Ví dụ một dòng chỉ có 50.000 đồng được hoàn, còn phương án xử lý quà dự kiến là 80.000 đồng. Kết quả −30.000 đồng không tự cho phép thu thêm 30.000 đồng từ phương tiện thanh toán cũ. Mọi yêu cầu thu mới là một hành động riêng, có thẩm quyền và quy trình chấp thuận riêng; bài này không suy quyền thu tiền từ quyền xử lý hồ sơ trả hàng.

## 9. Ngoại lệ quan trọng trong thương mại điện tử

### 9.1. Hai hồ sơ trả đồng thời cùng tác động một suất quà

Từ `DH-QUA-01`, khách mở hồ sơ R1 trả một A và R2 trả B. Mỗi hồ sơ nếu xét độc lập đều làm tiền còn giữ dưới 800.000 đồng. Tuy nhiên, cả hai cùng trỏ tới **một G đã giao**.

Nếu G được nhận và chấp nhận trong R1, R2 không được yêu cầu thêm G hoặc trừ 80.000 đồng. Nếu phương án giữ G được áp dụng một lần ở R1, R2 cũng chỉ hoàn 360.000 đồng cho B. Kết quả cuối cùng phải tương đương tính trên tập lượng trả đã chốt, không phụ thuộc hai nhân viên bấm lưu cùng lúc.

Yêu cầu nghiệp vụ cần nêu rõ: trước khi quyết toán, phải kiểm tra phiên bản nhóm quyền lợi và phần đã được hồ sơ khác giữ hoặc giải quyết. Nếu dữ liệu thay đổi, tính lại và trình kết quả mới cần thiết, không ghi đè quyết định vừa được chốt ở hồ sơ kia.

### 9.2. Khách hoặc nhân viên gửi lại yêu cầu

Một lần gửi lại cùng mã yêu cầu và cùng nội dung phải trả lại kết quả hoặc trạng thái của yêu cầu gốc. Không tạo phiếu nhận quà thứ hai, không tạo khoản giữ quà thứ hai và không gửi lệnh hoàn mới chỉ vì mạng bị ngắt sau lần đầu.

Cùng mã yêu cầu nhưng đổi số lượng hoặc phương án không còn là nội dung tương đương. Hệ thống phải từ chối nhập nhằng hoặc tạo phiên bản điều chỉnh theo quy trình, không vừa coi là gửi lại vừa cập nhật số tiền mà không lưu vết.

Cần kiểm soát thêm ở mức sự kiện nghiệp vụ: một món quà đã được quét nhận ở kho khác không được cộng lại chỉ vì thông báo đến qua một kênh mới với mã thông báo khác.

### 9.3. Hàng mua và quà về hai kho, hai thời điểm

Kho A nhận hàng mua, kho B nhận quà. Hồ sơ cần thể hiện rõ mỗi phần đã được nhận và chấp nhận chưa. Không yêu cầu khách gửi lại quà lần nữa chỉ vì nhân viên kho A không thấy hiện vật cạnh sản phẩm trả.

Nếu cho hoàn phần tiền hàng trước khi quà về, cần chính sách xác định phần nào được giải quyết trước và phần nào còn mở. Nếu phải chờ kết quả quà, thông báo đúng lý do, không ghi “chưa nhận hàng” trong khi hàng mua đã được nhận.

Khi hai lần nhận cùng cập nhật một hồ sơ, việc hoàn tiền chỉ xảy ra theo một quyết toán đã xác định. Thông báo từ kho B không tự chạy lại toàn bộ lệnh hoàn từng thực hiện khi kho A nhận hàng.

### 9.4. Quà bị hỏng, mất hoặc không còn nguyên trạng

Cần phân biệt quà lỗi lúc giao, hỏng do vận chuyển trả, khách đã sử dụng, và không xác định được nguyên nhân. Dữ liệu cần đủ cho quyết định nhưng không nên bắt khách cung cấp thông tin không liên quan.

Nếu cửa hàng chấp nhận thu hồi quà đã dùng theo chính sách, trạng thái không bán lại không được biến thành một khoản trừ khác không công bố. Nếu chính sách yêu cầu điều kiện tiếp nhận mà món quà không đáp ứng, cần quyết định ngoại lệ và thông báo phương án, không tự ghi nhận “đã thu hồi hoàn tất” rồi vẫn giữ khoản xử lý như chưa thu hồi mà không giải thích.

### 9.5. Đổi hàng thay vì trả hoàn tiền

Đổi sang sản phẩm khác có thể giữ nguyên, làm tăng hoặc làm giảm nền xét quyền. Cần biết việc đổi có thuộc cùng giao dịch và có cập nhật nhóm điều kiện theo chính sách gốc hay không.

Nếu đổi có bù tiền hoặc hoàn chênh lệch, phải tách tiền đổi hàng khỏi xử lý quà. Một lần trả hoàn rồi khách mua đơn mới không tự được xem là đổi cùng đơn để giữ quà, trừ khi chương trình có quy tắc liên kết được xác nhận. Không gộp hai đơn chỉ vì cùng số điện thoại.

### 9.6. Thông báo thanh toán hoặc hoàn tiền đến muộn

Sự kiện đến muộn phải tham chiếu giao dịch gốc. Thông báo xác nhận thanh toán muộn không được phát lại việc cấp quà cho một suất đã giao và đang được xử lý trả. Thông báo hoàn thành công đến sau khi nhân viên đã tra soát không được tạo thêm một lần hoàn mới.

Nếu trước đó chưa biết lệnh hoàn thành công hay thất bại, cần trạng thái cần đối soát. Không dùng sự chậm trễ để tự hoàn lần hai rồi hy vọng thu lại sau. Quà và tiền có hai sổ liên kết nhưng không được suy ngược trạng thái của nhau.

### 9.7. Cấp quà thay thế liên quan tồn cuối

Có trường hợp cửa hàng đề nghị đổi quà cũ sang quà khác thay vì xử lý giữ quà. Nếu chỉ còn một món thay thế và hai khách cùng đồng ý, chỉ một cam kết có thể được xác nhận trên cùng đơn vị tồn. Khách còn lại phải được thông báo phương án chưa thực hiện được; không đánh dấu đã giao đủ chỉ vì đã chọn phương án.

Yêu cầu gửi lại việc xác nhận thay quà không được giữ thêm món thứ hai. Khi quà thay thế đã giữ nhưng phương án bị hủy, giải phóng đúng lượng chưa thực hiện một lần. Việc nhận lại quà cũ không tự chứng minh quà mới đã có sẵn để giao.

## 10. Dữ liệu, màn hình và quyền thao tác

### 10.1. Dữ liệu tối thiểu để giải thích kết quả

| Nhóm dữ liệu | Nội dung cần lưu theo giao dịch | Mục đích |
| --- | --- | --- |
| Cam kết gốc | Phiên bản chương trình, nền xét điều kiện, bậc/suất, điều kiện xử lý quà sau trả | Tái hiện quyền ban đầu mà không dùng cấu hình hôm nay |
| Phân bổ giá | Tiền trước giảm, phần giảm, tiền thực trả theo dòng và lượng | Tính đúng tiền hoàn hàng mua |
| Thực hiện quà | Suất, mã quà thực giao, thay thế đã chấp nhận, lượng và sự kiện giao | Biết món nào thực sự cần xem xét thu hồi |
| Yêu cầu trả | Dòng gốc, lượng, lý do khai báo và xác nhận, hồ sơ liên quan | Tính lại đúng phạm vi và tránh nhận trùng |
| Kết quả nhận | Lượng hàng mua chấp nhận, lượng quà, kết quả kiểm tra, kho và sự kiện | Phân biệt đề nghị với sự thật đã xác nhận |
| Quyết định quà | Còn quyền, thu hồi, miễn, giữ quà, ngoại lệ; căn cứ và phiên bản | Một suất được giải quyết theo một kết quả có thể truy vết |
| Quyết toán | Tiền hàng, phí, xử lý quà tăng thêm, đảo trước đó, số được duyệt | Giải thích chính xác từng đồng chênh lệch |
| Kết quả tiền | Mã lệnh, số tiền, trạng thái, giao dịch gốc, lần đối soát | Chống hoàn trùng và theo dõi tiền thật |

Không cần biến mọi trường trên thành một màn hình nhập tay. Nhiều dữ liệu phải được lấy từ đơn gốc và sự kiện đã có để tránh nhân viên chép lại sai.

### 10.2. Màn hình theo vai trò nhưng chung kết quả

- **Khách hàng:** thấy món phải gửi, phương án thực hiện được, tiền dự kiến và tiền chốt; không cần thấy mã kỹ thuật nội bộ.
- **Nhân viên tiếp nhận:** thấy toàn bộ hồ sơ cùng nhóm quyền, kết quả dự kiến và phần đang chờ hồ sơ khác.
- **Kho:** thấy đúng hiện vật cần nhận và kết quả kiểm tra; không tự sửa tiền hàng đã trả hoặc giá trị xử lý quà.
- **Người duyệt ngoại lệ:** thấy căn cứ, phương án đang tranh luận, tác động tiền và các quyết định trước; mọi miễn/đảo có lý do.
- **Đối soát:** thấy mối nối giữa lượng trả, suất quà, quyết toán và từng lệnh hoàn, không chỉ một tổng tiền cuối.

Một người có quyền nhận hàng không đương nhiên có quyền đặt giá trị giữ quà tùy ý. Thay đổi quyết định sau khi tiền đã ra phải tạo sự kiện điều chỉnh và đúng thẩm quyền; không sửa đè lịch sử để làm báo cáo trông cân.

## 11. Tiêu chí nghiệm thu theo tình huống

Các ca dưới đây kiểm tra quy tắc và kết quả quan sát được. Khi dùng số của `DH-QUA-01`, mặc định bắt đầu từ đơn gốc, trừ khi ghi rõ là ca tiếp nối.

| Mã | Dữ kiện và hành động | Kết quả cần quan sát |
| --- | --- | --- |
| AC01 | Đơn đạt ngưỡng sau trả theo chính sách tương ứng | Không tạo nghĩa vụ thu hồi chỉ vì phát sinh một lần trả |
| AC02 | `DH-QUA-01` trả một A, nhận lại G hợp lệ | Hoàn 270.000đ; G được giải quyết một lần; không có khoản 80.000đ |
| AC03 | Cùng đơn, trả một A và áp dụng phương án giữ G đủ căn cứ | Hoàn 190.000đ; thể hiện riêng tiền hàng 270.000đ và xử lý G 80.000đ |
| AC04 | Không đủ căn cứ áp dụng giữ G 80.000đ | Không tự khấu trừ; phần quà chuyển ngoại lệ với lý do và bước tiếp theo |
| AC05 | Tiếp AC03, trả B | Hoàn thêm 360.000đ; tổng 550.000đ, không trừ G lần hai |
| AC06 | Tiếp AC05, G được nhận lại và được duyệt đảo | Điều chỉnh đúng 80.000đ một lần; tổng hoàn 630.000đ |
| AC07 | G có giá tham khảo đổi từ 120.000đ sang 150.000đ | Không đổi tiền thực trả gốc hoặc giá trị xử lý đã chốt của đơn mẫu |
| AC08 | Khách trả riêng G 0đ, không có khoản xử lý trước cần đảo | Không hoàn theo giá tham khảo của G |
| AC09 | Yêu cầu trả hai A nhưng chỉ một A được chấp nhận | Hoàn theo một A và tính lại quyền từ kết quả thực tế, không lấy nguyên số dự kiến |
| AC10 | Hai hồ sơ trả cùng nhóm quyền được quyết toán gần đồng thời | Chỉ giải quyết đúng một suất G của đơn mẫu; không ghi trùng khoản xử lý |
| AC11 | G đã được nhận trong R1, R2 mở sau đó | R2 nhìn thấy kết quả đã thu hồi; không đòi cùng quà lần nữa |
| AC12 | Gửi lại cùng mã yêu cầu và cùng nội dung | Không tạo hồ sơ, phiếu nhận, khoản xử lý hoặc lệnh hoàn mới |
| AC13 | Cùng mã yêu cầu nhưng đổi lượng hàng trả | Bị nhận diện không tương đương; dùng quy trình điều chỉnh có vết thay vì sửa âm thầm |
| AC14 | Hàng mua về kho A, quà về kho B | Kết quả nhận được liên kết đúng; không cộng tồn hoặc hoàn tiền hai lần |
| AC15 | Quà được chấp nhận thu hồi nhưng không bán lại được | Đóng nghĩa vụ theo quyết định tiếp nhận; tồn vào luồng kiểm/xử lý phù hợp, không tăng tồn bán được |
| AC16 | Dòng quà có trên đơn nhưng thực tế chưa giao | Không yêu cầu khách trả hiện vật chưa nhận; điều chỉnh nghĩa vụ giao còn mở |
| AC17 | G2 đã giao thay G1 theo cùng suất | Chỉ xem xét G2 thực giao, không phát sinh thu hồi cả hai |
| AC18 | Chương trình hai suất trên 1.200.000đ, sau trả còn 700.000đ | Chỉ một suất vượt quyền theo ngưỡng 500.000đ; không thu hồi cả hai |
| AC19 | Lệnh hoàn đang chờ kết quả, nhân viên nhấn lại | Không tạo thêm tiền ra; hiển thị trạng thái hiện tại và phần hạn mức đang giữ |
| AC20 | Thông báo hoàn thành công đến muộn và được gửi lặp | Chỉ ghi nhận một lần, không mở lại hoặc phát lại tiền hoàn |
| AC21 | Hồ sơ dự kiến trả bị hủy trước chốt | Giải phóng phần ảnh hưởng dự kiến đúng hồ sơ; không giữ trạng thái mất quà vô thời hạn |
| AC22 | Tiền hàng trả 50.000đ, xử lý quà dự kiến 80.000đ | Không tự thu 30.000đ hoặc tạo hoàn âm; xử lý theo phương án được duyệt/ngoại lệ |
| AC23 | Hàng lỗi theo nhánh mẫu được miễn xử lý quà | Không áp nhánh đổi ý để trừ 80.000đ; lưu căn cứ miễn đúng phạm vi |
| AC24 | Hai khách cùng chọn quà thay thế cuối cùng | Chỉ một khách được xác nhận giữ đúng đơn vị tồn; người còn lại nhận kết quả và phương án rõ ràng |

Đối với các ca có số, cần kiểm tra cả sổ tiền và sổ suất quà. Một tổng tiền không vượt số đã thu vẫn có thể che giấu việc xử lý cùng suất nhiều lần hoặc hoàn thiếu tiền hàng.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa yêu cầu |
| --- | --- | --- |
| Có trả hàng là thu hồi mọi quà | Thu hồi cả suất vẫn còn điều kiện | Tính số suất còn được giữ theo phạm vi và nền đã chốt |
| Lấy giá niêm yết quà trừ vào tiền hoàn | Tạo khoản xử lý không có căn cứ giao dịch | Tách giá tham khảo khỏi phương án xử lý quà, xác nhận điều kiện áp dụng |
| Trừ quà lại ở mỗi hồ sơ | Một suất bị xử lý nhiều lần | Có sổ quyết định theo nhóm quyền và chỉ tính chênh lệch tăng thêm |
| Vừa thu hiện vật vừa giữ toàn bộ khoản giữ quà | Khách chịu hai cách xử lý cho cùng nghĩa vụ | Khi đổi kết quả cuối, xác định và ghi nhận khoản cần đảo có kiểm soát |
| Hoàn hàng theo giá trước voucher | Hoàn nhiều hơn số hàng đã thực trả | Dùng tiền thực trả phân bổ của đúng lượng hàng gốc |
| Thu hồi voucher mặc dù ví dụ/chính sách chỉ xét lại quà | Tăng khoản khấu trừ ngoài phạm vi | Tách quy tắc từng ưu đãi, không suy từ quy tắc này sang quy tắc khác |
| Tính từ hàng khách yêu cầu trả thay vì lượng nhận chấp nhận | Quyền quà và tiền hoàn lệch sự thật | Phân biệt dự kiến với chốt sau kiểm tra |
| Dùng cấu hình chương trình hiện tại | Đơn cũ chịu điều kiện mới | Lưu và dùng phiên bản cam kết theo giao dịch |
| Nhập quà trả về thẳng tồn bán được | Hứa bán món chưa kiểm tra hoặc không đủ điều kiện | Tách nhận hiện vật, hoàn tất nghĩa vụ và quyết định khả dụng |
| Coi lệnh hoàn gửi đi là tiền đã hoàn | Hoàn trùng khi kết quả đến muộn | Theo dõi trạng thái và giữ hạn mức cho lệnh đang chờ |
| Bắt kho chọn tiền khấu trừ tùy ý | Quyết định khó kiểm soát và không nhất quán | Kho ghi nhận hiện vật; giá trị xử lý theo chính sách, quyền duyệt và quyết toán |
| Chặn toàn bộ hồ sơ bằng nhãn “thiếu quà” | Không biết phần nào đã xong, phần nào còn tranh luận | Chia trạng thái, nghĩa vụ và phần tiền đủ căn cứ; nêu rõ quy tắc chờ |
| Cộng dồn ví dụ độc lập như cùng một đơn | Tiền hoàn và lượng thu hồi bị nhân lên | Mỗi ca có điểm bắt đầu, nhánh thay thế và ca tiếp nối ghi rõ |

## Bài thực hành

### Bài 1: Một suất quà qua ba lần xử lý

Dùng đúng đơn `DH-QUA-01` và chính sách mẫu của mục 5. Mỗi A thực trả 270.000 đồng, B thực trả 360.000 đồng, phí giao gốc 30.000 đồng; ngưỡng quà 800.000 đồng; chỉ một G đã giao. Phương án giữ G 80.000 đồng đủ căn cứ và được áp dụng ở lần trả đầu.

Thực hiện theo thứ tự:

1. Khách trả một A và giữ G.
2. Khách trả tiếp B.
3. Sau đó, G được nhận lại và được duyệt đảo khoản xử lý trước. Khách vẫn giữ A còn lại.

**Yêu cầu:** Tính tiền hoàn từng lần, tổng hoàn lũy kế, số tiền khách còn trả ròng và cách phân rã số ấy. Nêu các liên kết dữ liệu ngăn lần hai trừ tiếp 80.000 đồng và lần ba hoàn nhầm giá tham khảo 120.000 đồng.

<details>
<summary>Đối chiếu bài 1</summary>

- Lần một: tiền A 270.000đ trừ xử lý một G 80.000đ, hoàn **190.000đ**. Tiền hàng còn giữ 630.000đ dưới ngưỡng; suất G đã có kết quả giữ quà được áp dụng.
- Lần hai: B được hoàn **360.000đ**, khoản xử lý quà tăng thêm bằng 0. Tổng hoàn 550.000đ.
- Lần ba: điều chỉnh đảo **80.000đ**, không phải 120.000đ; tổng hoàn **630.000đ**.
- Trả ròng: 930.000 − 630.000 = **300.000đ**, bằng một A 270.000đ và phí giao gốc 30.000đ. Khách không còn G, cũng không còn khoản xử lý giữ G hiệu lực.
- Cần nối quyết định giữ quà với đúng nhóm quyền và suất G; khoản đảo tham chiếu quyết định và giao dịch ảnh hưởng tiền trước đó; hồ sơ sau đọc phần đã giải quyết lũy kế. Số tiền hàng A gốc không bị sửa thành 190.000đ.
- G về kho chỉ được cộng nhận một lần và phải qua quyết định tồn phù hợp. Kết quả tiền không chứng minh món quà có thể bán lại.

</details>

### Bài 2: Hai quà theo bội số và nhận trả khác kiện

Đây là đơn khác, độc lập bài 1. Cửa hàng tặng một quà Q cho mỗi 500.000 đồng tiền hàng còn giữ đủ điều kiện, tối đa hai quà. Đơn có tiền hàng thực trả **1.200.000 đồng**, đã giao **hai Q**, không có phí hoặc ưu đãi khác trong bài. Chính sách yêu cầu giải quyết đúng số suất vượt; khách chọn gửi lại hiện vật, không có phương án xử lý bằng tiền.

Kho A chấp nhận hàng mua trả trị giá **500.000 đồng**. Q gửi về kho B một ngày sau và được chấp nhận một đơn vị. Sau khi hồ sơ đầu hoàn tất, khách trả tiếp hàng mua thực trả **300.000 đồng**; lúc này chưa gửi Q còn lại.

**Yêu cầu:** Xác định số suất còn được giữ và còn phải giải quyết ở mỗi giai đoạn. Tính tổng tiền hàng được nhận trả sau hai lần. Chỉ ra vì sao không thể kết luận tiền đã hoàn thành công hoặc tự trừ một giá trị quà từ những dữ kiện này.

<details>
<summary>Đối chiếu bài 2</summary>

- Sau lần nhận hàng đầu: còn 1.200.000 − 500.000 = **700.000đ**, đủ giữ **một suất**. Đã giao hai, nên có **một suất vượt**. Khi Q chưa về, suất ấy còn chờ xử lý; không phải cả hai Q đều phải thu hồi.
- Khi kho B chấp nhận một Q: suất vượt đầu tiên được giải quyết bằng hiện vật. Phải nối đúng về cùng quyền và hồ sơ, không tạo lại lần hoàn chỉ vì có sự kiện kho B.
- Sau lần nhận trả thứ hai: còn 700.000 − 300.000 = **400.000đ**, không còn suất đủ điều kiện. Tổng suất vượt là hai nhưng một đã thu hồi; chỉ **một Q còn phải giải quyết**.
- Tổng tiền hàng được chấp nhận trả là **800.000đ**. Đây chưa chứng minh tiền đã hoàn thành công: còn cần quy tắc chờ quyết toán và kết quả lệnh tiền.
- Bài không cung cấp phương án giá trị xử lý quà. Không được mượn 80.000đ, giá danh mục hoặc giá vốn từ nơi khác để tự trừ. Việc hoàn trước phần nào khi còn chờ Q là điểm chính sách cần xác định rõ, không được bịa thành dữ kiện.

</details>

### Bài 3: Sửa một đặc tả có lỗi liên kết và tiền hoàn

Một đặc tả nháp mô tả đơn đã mua X thực trả **450.000 đồng**, Y thực trả **350.000 đồng**, nhận một quà Z 0 đồng khi hàng còn giữ đạt **700.000 đồng**. Tổng đã thu 800.000 đồng, không có phí. Z có giá tham khảo 150.000 đồng. Chính sách gốc chỉ nói “liên hệ hỗ trợ khi trả hàng làm mất điều kiện quà”, chưa cung cấp quyền khấu trừ hoặc phương án giữ Z.

Khách được chấp nhận trả X nhưng chưa thống nhất cách xử lý Z. Đặc tả nháp viết:

> Tự hoàn 300.000 đồng, lấy 450.000 trừ giá quà 150.000; nếu khách gửi lại quà thì kho tự cộng 150.000 vào lần hoàn. Khi khách gửi lại yêu cầu hoàn, tạo lệnh mới để chắc chắn thành công. Quà nhập về được bán ngay vì giá vốn bằng 0.

**Yêu cầu:** Chỉ ra ít nhất bốn lỗi. Nêu kết quả quyền quà sau trả, phần tiền hàng đã có căn cứ và những quyết định còn thiếu. Đề xuất cách mô tả trạng thái để vẫn tiếp nhận được tiến độ thực tế mà không tự khấu trừ hoặc báo hoàn thành công.

<details>
<summary>Đối chiếu bài 3</summary>

- Hàng còn giữ chỉ có Y **350.000đ**, thấp hơn 700.000đ; quyền theo ngưỡng không còn. Điều này không tự tạo khoản nợ 150.000đ.
- Tiền thực trả của X được chấp nhận trả là **450.000đ**. Phần ảnh hưởng quà chưa đủ căn cứ để quyết toán theo phương án giữ tiền; phải xử lý ngoại lệ theo phạm vi được duyệt. Không thể khẳng định 300.000đ là số hoàn đúng.
- Lỗi thứ nhất: lấy giá tham khảo Z làm khoản khấu trừ khi chưa có phương án áp dụng. Lỗi thứ hai: cho kho tự cộng tiền theo giá tham khảo khi nhận quà mà không đối chiếu khoản thực sự đã xử lý. Lỗi thứ ba: yêu cầu gửi lại làm phát lệnh tiền mới, có nguy cơ hoàn trùng. Lỗi thứ tư: đánh đồng quà 0đ với giá vốn bằng 0 và với khả năng bán lại; cả hai suy luận đều không có căn cứ.
- Cần quyết định về tiếp nhận/quà, khả năng cho giữ hoặc thu hồi, căn cứ và thẩm quyền của mọi điều chỉnh tiền, quy tắc hoàn phần đã đủ căn cứ trong lúc ngoại lệ còn mở.
- Có thể ghi hàng X đã nhận và chấp nhận; quyền Z thiếu đã xác định; phương án Z đang ngoại lệ; tiền hoàn chưa lập hoặc đang chờ quyết toán theo quyết định cụ thể. Nếu đã có lệnh hoàn, hiển thị trạng thái và tra soát lệnh ấy, không tạo mới chỉ vì nhấn lại.
- Khi Z được nhận, cần kết quả tiếp nhận và luồng kiểm tra tồn riêng. Nếu có khoản đã ghi nhận hợp lệ trước đó, đảo đúng khoản đó một lần; nếu chưa từng ghi nhận khoản giữ quà, không có 150.000đ mặc định để “hoàn thêm”.

</details>

### Bài 4: Thiết kế hai hồ sơ đồng thời và một lần trả nối tiếp

Đơn độc lập `DH-NHIEU-02` có P gồm hai đơn vị thực trả 300.000đ mỗi đơn vị, Q thực trả 400.000đ, R thực trả 250.000đ; phí giao 40.000đ không được hoàn trong bài. Đã thu đủ **1.290.000đ**, giao đủ hàng và hai quà V giá 0đ. Hai V là quà thay thế đã được khách chấp nhận cho hai suất ban đầu, có liên kết riêng `S1`, `S2`; quà U ban đầu chưa giao. Nền xét quà là tiền hàng sau ưu đãi: mỗi 500.000đ hàng còn giữ được một suất, tối đa hai. Không có thu hồi voucher hay phí khác.

R1 trả một P và R2 trả Q gần đồng thời. Mỗi hồ sơ ban đầu đều tính trên đơn gốc và đề nghị thu hồi một quà. Kho đã chấp nhận một V về `S1` trong R1, nhưng V chưa đủ điều kiện bán lại; R2 không nhận thêm V. Sau khi xác định lại đúng quyền chung, hệ thống được phép lập hoàn tiền hàng cho hai hồ sơ này. `HT1` 300.000đ đang chờ kết quả, `HT2` 400.000đ sau đó được gửi; dữ kiện chưa xác nhận lệnh nào thành công. Tiếp theo cả hai lệnh đều được xác nhận thành công.

Sau đó R3 trả P thứ hai. Chính sách đã xác nhận cho giải quyết suất V còn lại bằng phương án giữ quà **70.000đ một suất**, đủ căn cứ và được khách chấp nhận trong R3; không áp khoản đó cho suất đã thu hồi. Lệnh R3 hoàn thành công. Cuối cùng V còn lại được nhận về và được duyệt đảo đúng khoản giữ quà trước; lệnh đảo cũng thành công. Mọi nhánh đều chỉ nhận đúng lượng hàng được nêu.

**Yêu cầu đầu ra:**

1. Tính quyền còn lại và số suất còn phải giải quyết khi R1/R2 cùng được nhận; xác định đúng hiện vật cần thu hồi và vì sao không đòi U.
2. Lập sổ tiền ở mốc hai lệnh còn chờ, sau khi cả hai thành công, sau R3 và sau đảo; nêu tiền hàng còn giữ, khoản quà còn hiệu lực và phí.
3. Đề xuất tối thiểu các khóa/liên kết và năm tiêu chí nghiệm thu cho chốt đồng thời, gửi lại cùng yêu cầu, đổi nội dung cùng mã, sự kiện kho lặp, kết quả hoàn muộn. Không biến thông báo muộn thành lệnh tiền mới.
4. Nêu quy tắc xử lý khi R2 cố chốt khoản giữ quà trên bản cũ dù R1 đã nhận V, và khi lệnh R3 chưa rõ thành công mà khách yêu cầu lại. Không giả định được tự hủy lệnh tiền đã gửi.

<details>
<summary>Đối chiếu bài 4</summary>

1. Tiền hàng gốc 1.250.000đ, quyền gốc hai suất. Sau R1 và R2, hàng còn giữ P 300.000 + R 250.000 = **550.000đ**, quyền còn một suất. Tổng vượt một, `S1` đã giải quyết bằng một V nên **còn phải giải quyết 0 suất** tại mốc này. Không đòi V thứ hai chỉ vì có hai hồ sơ; U chưa giao nên không có U cần thu hồi. Nhận V về khu kiểm tra không tăng tồn bán được.
2. Khi hai lệnh cùng chờ: số được duyệt 700.000đ, chờ 700.000đ, thành công 0đ; tiền thực thu trừ hoàn thành công vẫn 1.290.000đ, trong đó có nghĩa vụ đang hoàn 700.000đ, không được báo khách đã nhận tiền. Sau cả hai thành công: hoàn lũy kế **700.000đ**, ròng **590.000đ** = hàng giữ 550.000 + phí 40.000. Sau R3: hàng giữ chỉ R **250.000đ**, quyền còn 0; hai suất vượt nhưng `S1` đã thu hồi, chỉ `S2` mới cần giải quyết. R3 hoàn **300.000 − 70.000 = 230.000đ**; tổng hoàn **930.000đ**, ròng **360.000đ** = R 250.000 + phí 40.000 + giữ V 70.000. Khi V cuối được nhận và được duyệt đảo: hoàn thêm **70.000đ**, tổng **1.000.000đ**, ròng **290.000đ** = R 250.000 + phí 40.000. Không dùng giá U/V hiện tại để thay 70.000đ.
3. Cần mã đơn/dòng và đơn vị P; nhóm quyền có phiên bản; `S1`/`S2`; liên kết U dự kiến → V thực giao; hồ sơ R1/R2/R3; sự kiện nhận từng V; quyết định quà; mã ý định và dấu nhận diện nội dung; mã lệnh/giao dịch tiền; khoản đảo tham chiếu quyết định giữ 70.000đ. Năm AC tối thiểu: (a) hai hồ sơ chốt cạnh nhau phải đọc lại quyền chung và chỉ một suất vượt ở mốc 550.000đ; (b) cùng ý định, cùng nội dung trả lại kết quả cũ; (c) cùng mã nhưng đổi lượng/phương án bị nhận diện xung đột và đi luồng điều chỉnh; (d) sự kiện cùng V lặp không cộng nhận hoặc đảo tiền thêm; (e) kết quả muộn chỉ cập nhật đúng lệnh gốc, không phát lệnh mới. Mỗi AC phải kiểm cả lượng, quyền và số tiền theo mốc tương ứng.
4. R2 trên bản cũ không được chốt thêm giữ quà: đọc lại phiên bản đã có thu hồi `S1`, tính lại và giải thích số mới trước khi xác nhận nếu phương án thay đổi. Với R3 chưa rõ kết quả, giữ trạng thái chờ/đối soát và hạn mức cho đúng lệnh 230.000đ; không hoàn lần hai hoặc giải phóng hạn mức chỉ vì hết thời gian chờ giao diện. Chỉ khi xác nhận trạng thái cuối mới xử lý bước tiếp theo phù hợp, có lịch sử thay vì sửa đè tiền đã ra.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao quà có giá tham khảo 120.000đ nhưng được giao giá 0đ không tự tạo khoản nợ 120.000đ khi khách mất ngưỡng?
2. Vì sao phải tính quyền trên lượng nhận trả được chấp nhận thay vì chỉ dùng yêu cầu khách gửi?
3. Một suất đã giải quyết giữ quà 80.000đ ở hồ sơ trước, hồ sơ sau tiếp tục làm đơn dưới ngưỡng: vì sao không trừ 80.000đ lần nữa?
4. Khi cửa hàng chấp nhận quà về nhưng món đó chưa bán lại được, những trạng thái nào có thể đã xong và trạng thái nào chưa?
5. Vì sao cùng mã yêu cầu nhưng đổi phương án giữ quà không còn là một lần gửi lại tương đương?
6. Vì sao báo hoàn thành công đến muộn không nên làm phát thêm lệnh tiền, ngay cả khi người dùng đã bấm thử lại?

<details>
<summary>Đáp án gợi ý tự kiểm tra</summary>

1. Giá tham khảo không phải tiền đã thu cho dòng quà hay một phương án xử lý đã có căn cứ. Mất ngưỡng chỉ xác định phần quyền cần giải quyết; quyết định thu hồi, miễn, giữ hoặc ngoại lệ phải được chốt riêng trước khi tác động tiền.
2. Yêu cầu có thể bị rút hoặc chỉ được chấp nhận một phần. Dùng nó làm sự thật cuối sẽ làm giảm sai hàng còn giữ, thay sai quyền quà và hoàn cả lượng chưa được nhận trả; chỉ dùng cho tính dự kiến trước kiểm tra.
3. Đó vẫn là cùng suất, không phải quà mới. Hồ sơ sau đọc sổ quyết định của nhóm quyền và chỉ tính chênh lệch tăng thêm; nếu mục tiêu vẫn 80.000đ và đã ghi còn hiệu lực 80.000đ thì tăng thêm 0đ.
4. Nghĩa vụ thu hồi hiện vật có thể đã hoàn tất theo quyết định tiếp nhận, nhưng tồn bán được vẫn chờ kiểm tra. Nếu có khoản giữ quà trước đó, bước đảo và kết quả tiền còn theo trạng thái riêng; nhận quà không chứng minh tiền đã hoàn.
5. Phương án mới có thể đổi quyết toán và nghĩa vụ hiện vật. Cần nhận diện nội dung khác, dùng phiên bản điều chỉnh và các chấp thuận cần thiết, không vừa nhận là yêu cầu cũ vừa âm thầm thay số tiền.
6. Lệnh gốc có thể đã thành công dù phản hồi chậm. Dùng đúng mã lệnh, giữ hạn mức và tra soát kết quả tránh trả hai lần; thông báo lặp chỉ cập nhật một sự kiện đã có, không phải căn cứ cho hành động tiền mới.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt hàng mua có tiền thực trả, nền xét quyền và dòng quà giá 0đ trong dữ liệu mẫu.
- [ ] Tái hiện quyền gốc từ phiên bản cam kết, không lấy giá hoặc chương trình hiện tại thay lịch sử.
- [ ] Tính số suất còn được giữ trên lượng chấp nhận trả lũy kế, tách kết quả dự kiến trước nhận.
- [ ] Gắn từng quà thực giao/thay thế với suất; không yêu cầu thu hồi món chưa giao hoặc cùng suất hai lần.
- [ ] Mỗi nhánh thu hồi, giữ, miễn hay ngoại lệ có căn cứ, người/phạm vi quyết định và thông tin cho khách.
- [ ] Tiền hoàn từng lượng hàng dùng đúng phân bổ sau ưu đãi; khoản giữ quà và phí không sửa đè giá hàng.
- [ ] Hồ sơ nối tiếp chỉ áp phần xử lý quà tăng thêm; đảo đúng khoản còn hiệu lực đã tác động tiền.
- [ ] Tách nhận hiện vật, hoàn tất nghĩa vụ và tồn bán được; sự kiện kho lặp không cộng lượng thêm.
- [ ] Hai hồ sơ đồng thời đọc lại nhóm quyền và hạn mức tiền trước chốt, không cùng giải quyết một suất.
- [ ] Cùng mã/cùng nội dung không tạo hồ sơ hay lệnh mới; cùng mã/khác nội dung đi luồng xung đột/điều chỉnh.
- [ ] Phân biệt tiền duyệt, chờ và thành công; kết quả muộn hoặc chưa rõ không gây hoàn lần hai.
- [ ] Đối chiếu tổng tiền ròng với hàng còn giữ, phí và khoản quà còn hiệu lực ở từng nhánh, không cộng ca độc lập.

## Ghi nhớ


Xử lý quà đã giao khi trả hàng mua là bài toán liên kết **lượng hàng còn giữ, quyền quà còn lại, hiện vật đã thực hiện và tiền thật đã thu/hoàn**. Bắt đầu bằng cam kết gốc, tính lại đúng phạm vi, giải quyết mỗi suất một lần và chỉ đưa phương án có căn cứ vào quyết toán. Khi thiếu chính sách, cần làm rõ quyết định còn thiếu, không dùng giá quà hoặc một phép trừ để che khoảng trống đó.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu mô hình chức năng của một nền tảng thực tế, **không phải căn cứ pháp lý cho việc thu hồi quà hoặc giảm tiền hoàn**. Quy tắc ngưỡng sau ưu đãi, 80.000đ và các nhánh của bài là giả định nghiệp vụ riêng; không khẳng định Shopify mặc định áp đúng các giá trị ấy.

1. [Shopify Help Center — Buy X get Y discounts](https://help.shopify.com/en/manual/discounts/discount-types/buy-x-get-y). Tra cứu tách nhóm hàng tạo điều kiện, nhóm hàng nhận ưu đãi, số lượng và giới hạn áp dụng; dùng để đặt câu hỏi về nền và số suất, không suy ngầm chính sách sau trả của bài.
2. [Shopify Help Center — Processing and managing returns](https://help.shopify.com/en/manual/fulfillment/managing-orders/returns/processing-returns). Tra cứu tiếp nhận/kiểm tra, xử lý từng phần và việc có thể hoàn tiền ở bước sau, giúp phân biệt trạng thái hàng với trạng thái tiền.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn một phần, hoàn phí giao và lựa chọn nhập lại tồn; dùng đối chiếu ba quyết định riêng thay vì coi hoàn tiền là đã nhận quà và đã tăng tồn bán được.
