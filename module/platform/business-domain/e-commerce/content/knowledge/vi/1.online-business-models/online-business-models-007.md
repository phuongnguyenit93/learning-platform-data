# Xác định cam kết với khách tại từng điểm chốt giao dịch

> Trọng tâm của bài là xác định điều gì khách đã được hứa, cho đúng dòng hàng, tại đúng thời điểm. Nguyên tắc cốt lõi: một thông báo thành công chỉ có ý nghĩa khi chỉ rõ thành công của việc gì; nhận yêu cầu, giữ hàng, thu tiền, chấp nhận đơn, giao hàng và hoàn tiền không thay thế cho nhau.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt thông tin tham khảo, báo giá, yêu cầu của khách, cam kết có điều kiện và xác nhận thực hiện cam kết.
- Lập bảng điểm chốt với điều kiện đầu vào, nội dung phải lưu và thông điệp phù hợp cho khách.
- Xác định phạm vi cam kết của từng dòng hàng về giá, ưu đãi, số lượng, phương thức đáp ứng và hậu mãi.
- Viết tiêu chí nghiệm thu cho tranh mua tồn cuối, gửi lại yêu cầu và trả một phần đơn.
- Đối chiếu trạng thái đơn, trạng thái tiền và bằng chứng giao hàng để phát hiện thông báo gây hiểu nhầm.

## 1. Điểm chốt giao dịch là điểm chốt điều gì?

Trong một hành trình mua hàng, khách liên tục nhìn thấy giá, số lượng, khuyến mãi và thời gian giao dự kiến. Không phải mọi thông tin xuất hiện trên giao diện đều đã trở thành một cam kết có cùng mức độ chắc chắn.

**Điểm chốt nghiệp vụ** là thời điểm hệ thống và các bên xác định một kết quả có thể kiểm chứng: khách đã chấp nhận phiên bản giỏ nào; cửa hàng đã chấp nhận bán lượng nào; khoản tiền nào đã được thu; yêu cầu trả nào đã được duyệt. Sau điểm đó, thay đổi tiếp theo phải được nhận diện như một sự kiện có quy tắc, không được âm thầm sửa quá khứ.

Bài này dùng từ “cam kết” theo nghĩa phân tích yêu cầu và vận hành. **Điểm chấp nhận đơn trong hệ thống không tự xác định thời điểm giao kết hợp đồng theo pháp luật.** Khi triển khai thật, nội dung điều khoản, quyền của người tiêu dùng và hiệu lực thông báo cần được người có thẩm quyền pháp lý rà soát. Các số tiền, mốc hạn và chính sách dưới đây đều là giả định học tập; không phải quyền mặc định áp dụng cho mọi cửa hàng.

### 1.1. Năm mức thông tin cần tách biệt

| Mức | Ví dụ khách nhìn thấy | Ý nghĩa cần đặc tả | Không được suy ra |
|---|---|---|---|
| Thông tin tham khảo | “Dự kiến giao trong 2–3 ngày” | Ước tính theo địa chỉ và dữ kiện đang biết | Chắc chắn nhận hàng đúng một ngày cụ thể |
| Báo giá có phạm vi | “Giỏ V7: tổng 930.000 đồng” | Kết quả tính cho đúng dòng, lượng, ưu đãi và phí của V7 | Giá đó áp dụng mãi dù khách đổi giỏ |
| Tiếp nhận yêu cầu | “Đã nhận yêu cầu đặt hàng R1” | Hệ thống có thể tra cứu yêu cầu của khách | Cửa hàng đã giữ đủ hàng hoặc đã chấp nhận bán |
| Cam kết có điều kiện | “Giữ 2 sản phẩm đến hạn T để chờ thanh toán” | Có lượng giữ, phạm vi và điều kiện hết hiệu lực rõ | Hàng đã giao hoặc đã thu đủ tiền |
| Xác nhận đã thực hiện | “Đã hoàn 270.000 đồng theo giao dịch F1” | Có kết quả hoàn thành đã được xác minh cho F1 | Mọi phương thức thanh toán đều hiển thị tiền ngay lập tức |

Tên nút hoặc màu xanh của màn hình không phải bằng chứng nghiệp vụ. Cần biết hệ thống đã thực sự ghi nhận điều gì và dựa vào bằng chứng nào.

### 1.2. Một điểm chốt không nhất thiết khóa mọi thành phần

Giả sử cửa hàng đã chấp nhận bán 2 bình nước, nhưng hãng vận chuyển chưa được chọn. Giá tiền hàng có thể đã được chốt trong khi tuyến giao chưa chốt, **nếu khách đã được biết và đồng ý với cơ chế xác định phí còn lại**. Ngược lại, nếu màn hình cuối đã ghi “Tổng thanh toán 930.000 đồng gồm phí giao”, không được coi phí giao là trường tùy ý để cộng thêm sau đó.

BA cần xác định rõ thành phần nào đã khóa, thành phần nào còn điều kiện và bên nào có quyền quyết định thay đổi. Không dùng một cờ `isConfirmed` để diễn đạt tất cả những điều này.

## 2. Mô tả cam kết bằng sáu câu hỏi trên từng dòng hàng

Một cam kết có thể kiểm thử phải trả lời được sáu câu hỏi:

1. **Ai cam kết với ai?** Cửa hàng, nhà bán trên sàn hay đơn vị dịch vụ nào chịu trách nhiệm cho dòng này? Ai là đầu mối khách liên hệ?
2. **Cam kết cái gì?** Biến thể, chào bán, số lượng, chất lượng hoặc quyền sử dụng nào được xác định? Không chỉ lưu tên sản phẩm dễ đổi.
3. **Đổi lấy bao nhiêu tiền?** Giá đơn vị, giảm giá được phân bổ, phí và tổng tiền tương ứng của đúng phạm vi giao dịch.
4. **Có điều kiện nào?** Thời hạn thanh toán, giới hạn giữ chỗ, điều kiện địa chỉ, quyền ưu đãi và điều kiện được thay đổi.
5. **Có hiệu lực hoặc kết thúc khi nào?** Sự kiện làm cam kết có hiệu lực, hết hạn, được hoàn thành, bị hủy hoặc chuyển sang một nghĩa vụ khác.
6. **Bằng chứng và cách xử lý nếu không thực hiện được?** Mã giao dịch, kết quả hệ thống, xác nhận giao/nhận, kết quả hoàn; khách nhận phương án nào khi thất bại?

Thông tin tối thiểu để phân tích một dòng đã chốt có thể trình bày như sau. Đây là hợp đồng dữ liệu nghiệp vụ minh họa, không phải yêu cầu mọi hệ thống dùng đúng tên trường.

| Nhóm | Thông tin cần giữ | Tác dụng khi có tranh chấp hoặc thay đổi |
|---|---|---|
| Nhận diện | Đơn, dòng, sản phẩm/biến thể, chào bán, bên bán | Xác định đúng món và đúng bên đã nhận cam kết |
| Phiên bản | Phiên bản giỏ/báo giá và điều kiện khách chấp nhận | Không lấy giá hiện tại để giải thích đơn cũ |
| Lượng | Số lượng yêu cầu, được giữ, được chấp nhận, đã giao, đã trả và đang được xử lý trả | Không hoàn hoặc trả vượt lượng thực tế có quyền xử lý, kể cả khi hai yêu cầu cùng đang mở |
| Giá và ưu đãi | Đơn giá đã chốt, giảm trên dòng/đơn vị, nguồn ưu đãi, quy tắc phân bổ | Tính tiền trả một phần và tránh tính lại sai chính sách |
| Phí | Phí giao và khoản phí riêng theo phạm vi | Không mặc định mọi khoản phí chia đều theo số sản phẩm |
| Đáp ứng | Hình thức giao/cấp quyền, địa chỉ hoặc phạm vi cung cấp, mốc dự kiến/cam kết | Phân biệt “đã chuẩn bị” với “đã bàn giao” |
| Tiền và hậu mãi | Tham chiếu thanh toán, yêu cầu trả/hoàn và kết quả từng sự kiện | Tách quyết định được hoàn khỏi thực tế tiền đã hoàn |

Trong sàn nhiều nhà bán, một lần khách xác nhận giỏ có thể tạo nhiều phạm vi thực hiện. Chấp nhận được hàng của A không tự tạo quyền thay hàng của B bằng hàng của một bên bán khác. Nếu khách chỉ đồng ý chốt toàn giỏ, hệ thống không được tự chốt phần còn hàng chỉ vì làm như vậy dễ hơn.

## 3. Bản đồ điểm chốt từ giỏ hàng đến hậu mãi

Trước khi viết chi tiết trạng thái, hãy xác định bộ mốc có ý nghĩa với khách. Bảng dưới là một khung phân tích; chính sách cụ thể phải được chốt theo mô hình kinh doanh.

| Mốc | Quyết định hoặc bằng chứng cần có | Nội dung phải nói rõ với khách | Rủi ro nếu gọi nhầm là “thành công” |
|---|---|---|---|
| Xem sản phẩm | Giá hiển thị, biến thể, điều kiện ưu đãi và độ sẵn có theo dữ kiện hiện có | Giá và ưu đãi có điều kiện nào; thông tin tồn là tham khảo hay đã giữ | Khách tưởng việc xem trang đã giữ được hàng |
| Xem giỏ/báo giá | Số lượng, dòng đủ ưu đãi, phí theo địa chỉ, phiên bản tính giá | Tổng nào là tạm tính, tổng nào được dùng để khách xác nhận | Hai màn hình tổng tiền khác nhau mà không giải thích |
| Khách gửi yêu cầu | Khách chấp nhận phiên bản giỏ và điều kiện tương ứng; có nhận diện chống trùng | “Đã nhận yêu cầu” nếu còn bước phải xác minh | Khách tin rằng có hàng trong khi chỉ mới tạo yêu cầu |
| Giữ tài nguyên | Giữ đúng lượng tại đúng nguồn; biết hạn và điều kiện giải phóng | Lượng nào đang giữ và cần làm gì để tiếp tục | Bán vượt tồn hoặc hứa giữ hàng vô hạn |
| Chấp nhận đơn | Đạt đủ điều kiện chấp nhận theo chính sách đã công bố | Dòng nào được chấp nhận, tiền nào đã chốt, việc nào còn chờ | Coi việc thu tiền là đủ bằng chứng có thể thực hiện đơn |
| Chuẩn bị/bàn giao giao hàng | Lượng thực tế đã đóng gói hoặc đã bàn giao theo bằng chứng tương ứng | Phân biệt “đang chuẩn bị” với “đã giao đơn vị vận chuyển” | Khách tưởng hàng đã rời kho dù mới in nhãn |
| Giao/cấp quyền | Bằng chứng hoàn thành của từng phần | Dòng/lượng nào đã giao hoặc quyền nào đã cấp; cách báo thiếu/sai | Một kiện đến nơi bị dùng làm bằng chứng mọi dòng đã đủ |
| Chấp nhận hủy/trả | Đúng đối tượng, lượng còn được xử lý, chính sách phù hợp | Đã nhận yêu cầu hay đã duyệt; khoản tiền dự kiến và điều kiện còn lại | Hứa hoàn tiền trước khi biết yêu cầu có hợp lệ không |
| Hoàn tiền và đóng xử lý | Kết quả hoàn đúng tham chiếu; việc còn mở đã được giải quyết | Số tiền đã hoàn, phương thức, phần còn chờ; không dùng lời hứa vô căn cứ về hiển thị tiền | Đóng hồ sơ trong khi khách vẫn đang chờ tiền hoặc một dòng khác |

Không bắt buộc mọi mốc tương ứng với một trang hoặc một bảng dữ liệu. Một trang có thể hiển thị nhiều trạng thái, nhưng ý nghĩa của từng trạng thái phải tách được.

## 4. Thiết kế mốc chấp nhận đơn và xử lý kết quả chưa rõ

### 4.1. Điều kiện chấp nhận phải là quy tắc cụ thể

Ví dụ một cửa hàng bán lẻ trả trước chọn chính sách học tập sau:

- Khách xác nhận đúng phiên bản giá của giỏ.
- Cửa hàng giữ đủ lượng của toàn bộ các dòng. Chính sách là **chốt toàn giỏ**, không tự tách nhận một phần.
- Cửa hàng xác minh đã thu thành công đúng số tiền của yêu cầu đó.
- Kết quả chấp nhận đơn được lưu để có thể tra cứu; sau đó mới gửi xác nhận chấp nhận cho khách.

Chỉ khi các điều kiện này đủ, hệ thống phát hành thông điệp “Đơn đã được chấp nhận”. Trước đó có thể có mã theo dõi yêu cầu, nhưng mã này không được trình bày như bằng chứng đơn chắc chắn được thực hiện.

Đây là một lựa chọn, không phải chuẩn duy nhất. Với COD, thanh toán sau hoặc đơn phải duyệt thủ công, mốc chấp nhận có thể khác. Điều cần giữ là **quy tắc rõ và thông báo nhất quán**, không phải bắt mọi phương thức thu tiền đi qua cùng một điều kiện đã thu tiền.

### 4.2. Không dùng lỗi mạng để kết luận kết quả nghiệp vụ

Sau khi gửi yêu cầu thu tiền, ứng dụng không nhận phản hồi chưa chứng minh rằng tiền chưa bị thu. Tương tự, gửi thông báo chấp nhận đơn thất bại không có nghĩa đơn chưa được chấp nhận trong hệ thống.

| Dữ kiện biết được | Cách biểu diễn phù hợp | Hành động cần kiểm soát |
|---|---|---|
| Yêu cầu đã tiếp nhận nhưng chưa đủ điều kiện | Đang xử lý yêu cầu | Cho phép tra cứu, không tạo yêu cầu nghiệp vụ mới chỉ vì tải lại |
| Kết quả thu chưa rõ | Đang xác minh thanh toán | Đối chiếu giao dịch gốc; không mời khách trả lại như thể chắc chắn chưa thu |
| Đã thu nhưng không thể giữ đủ hàng | Chưa chấp nhận đơn; đang xử lý tiền theo nhánh thất bại | Hủy phần giữ phù hợp và khởi tạo hoàn đúng khoản đã thu, có theo dõi đến kết quả |
| Đơn đã chấp nhận, thông báo gửi thất bại | Đơn vẫn đã chấp nhận khi tra cứu | Gửi lại thông báo không tạo lại đơn hoặc thu lại tiền |
| Đã gửi yêu cầu hoàn nhưng chưa có kết quả cuối | Đang hoàn/đang xác minh hoàn | Không báo “đã hoàn” và không gửi một lần hoàn độc lập để thử lại |

Hệ thống cần quy định thời hạn vận hành để điều tra trạng thái chưa rõ, cách bảo vệ hoặc giải phóng phần giữ hàng và người xử lý khi quá hạn. Không được giữ tài nguyên vô hạn, nhưng cũng không được giải phóng thiếu kiểm soát trong lúc một khoản thu có thể đang hoàn tất. Bài toán phân tích là xác định kết quả và quyền lợi cần bảo toàn; cơ chế kỹ thuật thực hiện phải được thiết kế tương ứng.

### 4.3. Sơ đồ quyết định cho một yêu cầu trả trước

```mermaid
flowchart TD
    A["Khách gửi yêu cầu với phiên bản giỏ"] --> B["Tra cứu nhận diện chống trùng"]
    B --> C{"Đã có yêu cầu tương ứng?"}
    C -->|Có, cùng nội dung| D["Trả kết quả hoặc tiến độ hiện có"]
    C -->|Cùng mã, khác nội dung| E["Báo xung đột, không sửa yêu cầu gốc"]
    C -->|Chưa có| F["Kiểm tra giá, ưu đãi và giữ đủ hàng"]
    F --> G{"Đủ điều kiện toàn giỏ?"}
    G -->|Không| H["Từ chối, xử lý phần giữ và tiền nếu có"]
    G -->|Có| I["Xác minh kết quả thu theo giao dịch gốc"]
    I --> J{"Kết quả tiền?"}
    J -->|Chưa rõ| K["Chờ đối soát, cho tra cứu yêu cầu"]
    J -->|Thất bại đã xác minh| H
    J -->|Thành công| L["Kiểm tra phần giữ còn hợp lệ, lưu chấp nhận đơn"]
    L --> M{"Chấp nhận đã được xác nhận?"}
    M -->|Có| N["Thông báo đơn đã chấp nhận"]
    M -->|Chưa rõ| O["Tra cứu kết quả lưu, không tạo đơn mới"]
    M -->|Không thể chấp nhận| H
```

Sơ đồ là luồng nghiệp vụ minh họa, không khẳng định các hệ thống tiền và tồn có thể cập nhật trong một giao dịch kỹ thuật duy nhất. Nhánh thất bại phải nói rõ tiền chưa thu, đã thu cần hoàn hay đang xác minh; không gom cả ba thành một thông báo “Thanh toán thất bại”.

## 5. Chốt giá và quyền ưu đãi không chỉ là chốt tổng tiền

Một tổng tiền đúng ở thời điểm đặt hàng chưa đủ để xử lý đúng về sau. Khi khách chỉ hủy hoặc trả một phần, hệ thống cần biết tiền thực trả của đúng đơn vị hàng đó.

Với mỗi dòng, cần xác định:

- Giá trước ưu đãi của phiên bản đã chấp nhận.
- Các ưu đãi được hưởng và phạm vi xét điều kiện: một dòng, một nhà bán hay toàn giỏ.
- Thứ tự áp dụng, giới hạn, nguồn tài trợ và phương pháp phân bổ phần giảm chung.
- Tiền thực trả của dòng và của đơn vị khi cần xử lý một phần; quy tắc làm tròn và bảo toàn tổng.
- Phí nào tách riêng, điều kiện hoàn của từng phí.
- Chính sách khi giảm số lượng: giữ nguyên ưu đãi của hàng còn lại hay phải điều chỉnh có điều kiện.

**Không tự suy một chính sách từ phép tính.** “Mã có ngưỡng 800.000 đồng” không tự trả lời được khi trả hàng khiến phần giữ lại thấp hơn ngưỡng thì có thu hồi mã hay không. Quy tắc đó cần được xác định, thông báo phù hợp và rà soát theo yêu cầu áp dụng thực tế. Ví dụ trong bài sẽ dùng chính sách không tính lại ưu đãi của phần giữ lại.

Nếu giá hoặc ưu đãi thay đổi **trước** khi chấp nhận đơn, phải quyết định báo giá cũ còn hiệu lực không. Nếu không còn, đưa kết quả mới cho khách xác nhận, không âm thầm thu số tiền mới. Sau khi chấp nhận, thay đổi thông tin giá đã chốt không còn là “cập nhật giỏ” thông thường: cần có căn cứ, điều kiện và quy trình xử lý rõ, không ghi đè dữ kiện khách đã đồng ý.

## 6. Ví dụ hoàn chỉnh: từ giỏ đã xác nhận đến hoàn một phần

### 6.1. Dữ kiện và chính sách giả định

Cửa hàng bán trực tiếp hai mặt hàng trong giỏ V7 của khách Lan:

| Dòng | Mặt hàng | Số lượng | Đơn giá | Tiền trước giảm |
|---|---|---:|---:|---:|
| L1 | Bình P, đúng biến thể khách chọn | 2 | 300.000 đồng | 600.000 đồng |
| L2 | Túi Q, đúng biến thể khách chọn | 1 | 400.000 đồng | 400.000 đồng |
| **Tổng tiền hàng** | | | | **1.000.000 đồng** |

Chính sách của riêng tình huống:

- Mã giảm 100.000 đồng cho giỏ đủ điều kiện từ 800.000 đồng tiền hàng trước giảm; cả hai dòng đều đủ điều kiện.
- Phân bổ mức giảm theo tỷ lệ tiền trước giảm của các dòng. Hai đơn vị Bình P giống nhau chia đều phần giảm của L1; không có số lẻ trong ví dụ.
- Phí giao cả đơn là 30.000 đồng, không nằm trong nền tính ưu đãi.
- Không có khoản phải cộng thêm ngoài các khoản đã nêu. Tổng cuối hiển thị để khách chấp nhận là tổng phải trả của ca học tập.
- Chốt toàn giỏ; cửa hàng chỉ chấp nhận đơn khi giữ đủ hàng và xác minh thu đúng tổng tiền. Phần giữ có hạn, được hệ thống theo dõi.
- Khách được xem chính sách hậu mãi trước khi xác nhận. Khi đúng một Bình P được duyệt trả trong ca này, không tính lại ưu đãi của hàng giữ lại, không hoàn phí giao ban đầu và không cấp lại mã giảm.

### 6.2. Sản phẩm đầu ra: bản ghi giá đã chốt

| Thành phần | L1: 2 Bình P | L2: 1 Túi Q | Tổng |
|---|---:|---:|---:|
| Tiền trước giảm | 600.000 | 400.000 | 1.000.000 |
| Giảm phân bổ | 60.000 | 40.000 | 100.000 |
| Tiền hàng thực trả | 540.000 | 360.000 | 900.000 |
| Phí giao tách riêng | Không gán mặc định cho một đơn vị | Không gán mặc định cho một đơn vị | 30.000 |
| **Tổng phải trả** | | | **930.000 đồng** |

Tiền hàng thực trả của một Bình P là **270.000 đồng** = (600.000 − 60.000) / 2. Hệ thống phải giữ được cơ sở tính này khi đơn đã chấp nhận, kể cả hôm trả hàng giá niêm yết Bình P đã đổi.

### 6.3. Sản phẩm đầu ra: bảng điểm chốt và thông điệp

| Điểm chốt của ca | Bằng chứng/kết quả bắt buộc | Nội dung phù hợp với khách | Điều chưa được hứa |
|---|---|---|---|
| Lan xem màn hình cuối V7 | Đúng L1/L2, ưu đãi, phí và chính sách | “Tổng thanh toán 930.000 đồng cho giỏ V7” | Chưa nói đã giữ được hàng |
| Lan gửi R1 | Nhận diện R1 gắn với Lan và nội dung V7 | “Đã nhận yêu cầu R1, đang xác minh” | Chưa xác nhận chấp nhận đơn |
| Giữ đủ hàng | L1 giữ 2 Bình P, L2 giữ 1 Túi Q, đúng nguồn và còn hiệu lực | “Đang giữ hàng để hoàn tất thanh toán” nếu cần hiển thị bước này | Chưa coi khoản thu đang xử lý là đã thành công |
| Chấp nhận đơn O1 | Thu 930.000 đồng đã xác minh; phần giữ hợp lệ; kết quả chấp nhận và giá V7 được lưu | “Đơn O1 đã được chấp nhận, đã thu 930.000 đồng” | Không đồng nghĩa hàng đã giao |
| Bàn giao vận chuyển | Có bằng chứng bàn giao đúng lượng cho đơn vị vận chuyển | “Đã bàn giao kiện chứa 2 Bình P và 1 Túi Q” nếu bằng chứng đúng là như vậy | Chưa xác nhận khách đã nhận |
| Khách nhận đủ hàng | Có dữ kiện giao nhận phù hợp cho L1/L2 | “Đã ghi nhận giao đủ các dòng” và chỉ dẫn báo thiếu/sai | Không tự kết luận khách đã mất mọi quyền hậu mãi |
| Duyệt trả 1 Bình P | Yêu cầu T1 thuộc L1, lượng được duyệt 1, theo chính sách ca | “Đã duyệt trả 1 Bình P; số tiền hoàn của yêu cầu này là 270.000 đồng” | Chưa nói tiền đã được hoàn nếu mới duyệt |
| Hoàn F1 thành công | F1 tham chiếu khoản thu gốc và T1; kết quả hoàn 270.000 đồng đã xác minh | “Đã xử lý hoàn 270.000 đồng theo F1” kèm thông tin theo dõi phù hợp | Không hứa thời điểm tiền hiển thị nếu chưa có căn cứ |

Sau hoàn, tổng tiền khách còn thực chi là **660.000 đồng** = 930.000 − 270.000. Đối chiếu theo thành phần: 1 Bình P còn giữ 270.000 + 1 Túi Q 360.000 + phí giao 30.000 = 660.000 đồng.

L1 không được sửa thành “đã giao 1 Bình P” như thể Bình thứ hai chưa từng được giao. Cần giữ lịch sử đã giao 2, đã trả được chấp nhận 1, đã hoàn tiền cho lượng 1. Nhờ vậy vẫn tính đúng quyền xử lý đối với Bình P còn lại và không tác động nhầm Túi Q.

### 6.4. Vì sao chọn cách chốt này?

1. **Giữ phiên bản khách đã đồng ý:** R1 và O1 tham chiếu V7 giúp giải thích đúng số tiền 930.000 đồng, không lẫn với giỏ sau khi khách thêm sản phẩm hoặc sửa địa chỉ.
2. **Chấp nhận toàn giỏ có căn cứ:** giữ đủ lượng và xác minh khoản thu là điều kiện đã chọn của mô hình trả trước này. Mã tiếp nhận R1 không bị dùng thay bằng chứng chấp nhận O1.
3. **Phân bổ ưu đãi trước khi có hậu mãi:** 270.000 đồng là phần tiền thực trả có thể truy vết của đơn vị được duyệt trả. Không lấy giá hiện tại 300.000 đồng hoặc chia đôi tổng đơn để hoàn.
4. **Tách quyết định và thực hiện:** duyệt T1 tạo kết quả được hoàn theo chính sách, còn F1 xác nhận việc hoàn tiền đã thực sự hoàn thành. Hai mốc cần thông điệp khác nhau.

### 6.5. Nhánh ngoại lệ độc lập của cùng giỏ

Các nhánh sau là biến thể kiểm thử độc lập, **không cộng dồn vào luồng thành công** ở bảng 6.3.

**Nhánh A — Hai khách tranh lượng Bình P cuối:** tồn khả dụng chỉ còn 2 Bình P; Lan và Minh đều yêu cầu 2, không có lượng giữ trước. Chỉ một yêu cầu được giữ đủ 2. Yêu cầu còn lại không được chấp nhận toàn giỏ theo chính sách này. Nếu không giữ được Bình P, không tự bán riêng Túi Q cho khách mà chưa có sự đồng ý phù hợp.

**Nhánh B — R1 được gửi lại sau khi O1 đã chấp nhận:** cùng khách và cùng nội dung V7 trả lại O1/kết quả hiện có, không tạo thêm đơn, giữ thêm 2 Bình P hoặc thu thêm 930.000 đồng. Nếu R1 vẫn đang xử lý, trả tiến độ của R1. Nếu khách dùng cùng R1 nhưng đổi thành 3 Bình P, trả xung đột nội dung; không lặng lẽ sửa O1.

**Nhánh C — Khoản thu thành công nhưng phần giữ không còn hợp lệ:** không hứa có hàng chỉ vì đã thu. Phải xác định không thể chấp nhận theo chính sách, xử lý phần giữ còn lại và hoàn khoản đã thu theo luồng có theo dõi. Trong lúc hoàn chưa xong, khách cần thấy đúng rằng tiền đang được xử lý, không phải “đặt hàng thất bại, không có gì phát sinh”.

**Nhánh D — Kết quả F1 chưa rõ và khách gửi lại T1:** giữ nguyên liên hệ với T1/F1 để xác minh. Không tạo F2 độc lập cho cùng một Bình P. Khi F1 thành công, quyền hoàn của lượng đã xử lý bị tiêu thụ; Bình P còn lại vẫn có thể được xét bằng yêu cầu mới theo chính sách và lượng còn đủ điều kiện.

## 7. Khi phải thay đổi một cam kết đã chốt

Không phải mọi thay đổi đều bị cấm. Vấn đề là **thay đổi phải có điều kiện, thẩm quyền, dấu vết và thông báo tương ứng**.

| Đề nghị thay đổi | Câu hỏi cần trả lời trước khi thiết kế |
|---|---|
| Đổi địa chỉ sau khi chấp nhận | Có làm thay đổi phí hoặc khả năng giao không? Khách đã chấp nhận phần thay đổi chưa? Nếu không đồng ý, phương án nào được áp dụng? |
| Thiếu một dòng sau khi đã nhận đơn | Có được đề nghị giao một phần không? Ai xác nhận? Giá, ưu đãi, phí và tiền phải xử lý thế nào? Không xem thiếu hàng là quyền tự động sửa đơn. |
| Giao chậm so với mốc đã hứa | Mốc trước đó là ước tính hay cam kết cụ thể? Có phải đưa lựa chọn tiếp tục/hủy theo chính sách và yêu cầu áp dụng không? |
| Thay sản phẩm hoặc nhà bán | Khách có được đề nghị lựa chọn mới không? Có thay đổi thuộc tính, giá, bảo hành hoặc đầu mối chịu trách nhiệm không? |
| Hủy/trả một phần | Lượng nào còn có quyền xử lý, ưu đãi nào giữ nguyên hoặc điều chỉnh, tiền nào phải hoàn, phí nào được xử lý riêng? |

Đối với khách, câu “hệ thống đã cập nhật đơn” không giải thích được ai đồng ý và quyền lợi đổi ra sao. Sản phẩm đầu ra của BA cần chỉ rõ **đề nghị thay đổi**, **quyết định chấp nhận/từ chối**, **kết quả mới** và **cách bảo toàn lịch sử cũ**. Không yêu cầu khách tự suy các hệ quả tài chính từ một trạng thái ngắn.

## 8. Tiêu chí nghiệm thu theo điểm chốt

Các tiêu chí dưới đây dùng chính sách của ví dụ, không áp đặt mốc thu tiền cho COD hoặc mô hình khác.

### AC1 — Không thông báo chấp nhận chỉ vì đã nhận yêu cầu

**Given** R1 đã được nhận nhưng chưa xác minh đủ hàng và tiền, **When** khách mở trang kết quả, **Then** trang ghi rõ R1 đang xử lý và cho phép tra cứu; không hiển thị rằng cửa hàng đã chấp nhận O1.

### AC2 — Khách phải xác nhận số tiền khi điều kiện trước chốt đã thay đổi

**Given** V7 được tính 930.000 đồng, giỏ chưa được chấp nhận và việc đổi địa chỉ làm phát sinh báo giá khác, **When** khách tiếp tục đặt hàng, **Then** hệ thống thể hiện kết quả mới để khách xác nhận theo chính sách; không thu số tiền khác với phiên bản khách đã đồng ý.

### AC3 — Lượng cuối không được cam kết hai lần

**Given** còn 2 Bình P khả dụng và hai khách độc lập cùng mua 2, **When** hai yêu cầu được xử lý, **Then** tổng lượng giữ hợp lệ không vượt 2 và không có hai đơn cùng được chấp nhận cho tổng 4 Bình P. Không giả định người được nhắc trước trong kịch bản luôn thắng.

### AC4 — Gửi lại trả cùng giao dịch, không lặp nghĩa vụ

**Given** R1 gắn với Lan và V7 đã được tiếp nhận, **When** cùng nội dung được gửi lại, **Then** hệ thống trả giao dịch/kết quả của R1, không tạo thêm đơn, giữ thêm hàng hoặc thu thêm tiền. Cùng mã nhưng khác nội dung phải được nhận diện là xung đột.

### AC5 — Thu tiền chưa rõ không bị gọi là chắc chắn thất bại

**Given** đã gửi yêu cầu thu nhưng chưa xác minh được kết quả, **When** ứng dụng hết thời gian chờ, **Then** khách nhận trạng thái đang xác minh với thông tin tra cứu; không bị yêu cầu trả lại như một giao dịch mới mà không kiểm soát giao dịch gốc.

### AC6 — Một dòng giao xong không đại diện toàn đơn

**Given** Bình P đã giao nhưng Túi Q vẫn chờ giao trong phương án được khách chấp nhận, **When** xem trạng thái đơn, **Then** thể hiện đúng từng dòng và phần còn chờ; không thông báo đã giao đủ toàn bộ chỉ từ bằng chứng giao Bình P.

### AC7 — Duyệt trả chưa phải đã hoàn tiền

**Given** T1 duyệt trả 1 Bình P nhưng F1 chưa có kết quả thành công, **When** khách xem hậu mãi, **Then** thông tin thể hiện số tiền được duyệt 270.000 đồng và trạng thái hoàn đang xử lý; không ghi “đã hoàn 270.000 đồng”.

### AC8 — Hoàn một phần đúng cơ sở đã chốt và không lặp

**Given** O1 đã thu 930.000 đồng và T1 duyệt trả 1 Bình P theo chính sách giữ ưu đãi phần còn lại, **When** F1 hoàn thành, **Then** tiền hoàn là 270.000 đồng, thực chi còn 660.000 đồng và Túi Q không bị hủy; cùng T1 gửi lại không phát sinh lần hoàn thứ hai. Một yêu cầu mới cho Bình P còn lại vẫn phải được xét riêng, không bị chặn chỉ vì L1 từng có hoàn tiền.

## Lỗi thường gặp và cách sửa

| Cách làm dễ sai | Hệ quả nghiệp vụ | Cách sửa |
|---|---|---|
| Dùng “Đặt hàng thành công” ngay khi lưu yêu cầu vào hàng chờ | Khách tưởng cửa hàng chắc chắn nhận bán dù tồn và tiền chưa được xác minh | Tách “đã nhận yêu cầu” và “đã chấp nhận đơn”; chỉ rõ điều kiện chuyển |
| Chỉ lưu tổng tiền, không giữ phân bổ ưu đãi | Không tính được phần được hoàn của đúng đơn vị đã trả | Giữ giá/ưu đãi theo dòng và quy tắc phân bổ của phiên bản được chấp nhận |
| Trang đang lỗi nên tạo lại đơn mới cho dễ | Lặp giữ tồn, thu tiền hoặc tạo hai cam kết bán cho cùng ý định mua | Tra cứu theo nhận diện của yêu cầu gốc, phân biệt gửi lại và yêu cầu mới |
| Mọi trạng thái đều nằm trong một trường “hoàn tất” | Thu tiền, giao hàng và hậu mãi bị suy diễn lẫn nhau | Tách các kết quả cần bằng chứng riêng; trạng thái tổng chỉ tổng hợp có quy tắc |
| Thiếu hàng sau chấp nhận thì tự bỏ dòng thiếu | Khách bị đổi phạm vi mua, ngưỡng ưu đãi hoặc phí mà không biết | Thiết kế nhánh đề nghị và quyết định thay đổi, tính lại quyền lợi đúng chính sách |
| Duyệt hoàn hoặc gọi cổng hoàn là báo ngay “đã hoàn” | Khách ngừng theo dõi trong khi việc trả tiền còn lỗi | Thông báo theo kết quả thực tế; giữ tham chiếu và xử lý trạng thái chưa rõ |
| Đã giao hàng thì đóng mọi việc còn mở | Khiếu nại thiếu hàng, yêu cầu trả hoặc khoản hoàn bị bỏ quên | Xét hoàn thành theo đúng phạm vi; việc tiền/hậu mãi còn mở phải tiếp tục có chủ thể xử lý |

## Bài thực hành

### Bài 1 — Sửa nội dung thông báo theo bằng chứng

Một hệ thống trả trước đang có ba yêu cầu độc lập:

- R-A đã ghi nhận giỏ và tạo mã theo dõi, chưa kiểm tra tồn.
- R-B đã giữ đủ hàng nhưng kết quả thu đang cần xác minh.
- R-C đã giữ đủ hàng, xác minh thu đúng tiền và lưu kết quả chấp nhận; email xác nhận chưa gửi được.

Chính sách chấp nhận giống mục 4.1. Hãy viết một câu thông báo cho mỗi trường hợp và nêu một hành động mà hệ thống không được làm lại một cách độc lập khi khách tải lại trang.

### Bài 2 — Chốt tiền hoàn của một dòng

Một giỏ gồm 3 sản phẩm M cùng loại, mỗi sản phẩm 200.000 đồng, và 1 sản phẩm N giá 400.000 đồng. Giảm chung 100.000 đồng được phân bổ tỷ lệ tiền hàng trước giảm; mọi dòng đủ điều kiện. Phí giao 25.000 đồng tách riêng. Giả định không có khoản cộng thêm; khi duyệt trả 1 sản phẩm M thì giữ nguyên ưu đãi của phần còn lại và không hoàn phí giao.

Hãy tính tổng phải trả ban đầu, số tiền của một sản phẩm M sau phân bổ, số tiền hoàn cho 1 M và thực chi còn lại. Viết hai thông điệp khác nhau cho lúc duyệt trả và lúc hoàn tiền đã xác minh thành công.

### Bài 3 — Viết ranh giới thay đổi và gửi lại

Khách gửi R9 mua 1 sản phẩm T giá 500.000 đồng, không giảm giá, không phí giao. Chính sách chốt toàn yêu cầu; chỉ chấp nhận khi có hàng và thu thành công. Tồn khả dụng còn 1, một khách khác cũng đang yêu cầu mua. R9 hiện chưa nhận kết quả cuối; khách bấm lại và sau đó dùng cùng mã R9 đổi số lượng thành 2.

Hãy viết bốn tiêu chí nghiệm thu: tranh tồn cuối; gửi lại cùng nội dung; dùng lại mã nhưng thay nội dung; ứng dụng hết thời gian chờ trong khi kết quả thu chưa rõ. Chỉ rõ thông điệp nào chưa được phát hành và vì sao.

### Bài 4 — Lập bảng cam kết qua giao một phần và hoàn đang xử lý

Đơn O20 đã được chấp nhận theo giỏ V4 gồm 1 sản phẩm K giá 600.000 đồng và 2 sản phẩm L giá 200.000 đồng/chiếc. Giảm chung 100.000 đồng phân bổ tỷ lệ tiền hàng trước giảm; cả hai dòng đều đủ điều kiện, hai chiếc L chia đều phần giảm của dòng. Phí giao là 20.000 đồng, tách riêng. Không có khoản phải cộng thêm. Cửa hàng đã giữ đủ hàng, xác minh thu đúng tổng phải trả và lưu kết quả chấp nhận. Chính sách giả định: không tính lại ưu đãi khi trả một phần; không hoàn phí giao trong ca này; mỗi chiếc chỉ được dành cho một yêu cầu trả đang xử lý hoặc đã hoàn tất.

Diễn biến theo thứ tự:

1. Email báo chấp nhận O20 gửi lỗi; khách tải lại trang và hệ thống nhận thêm thông báo lặp của chính khoản thu đã xác minh.
2. Có bằng chứng giao K nhưng L chưa được giao; sau đó bằng chứng giao đủ cả 2 L được ghi nhận.
3. T20 được duyệt trả 1 L, đã đủ điều kiện để gửi khoản hoàn F20 nhưng F20 chưa có kết quả cuối. Khách gửi lại cùng T20, cùng nội dung; đồng thời tạo T21 yêu cầu trả 2 L của O20. T20 không bị hủy và không có yêu cầu trả nào khác.
4. Sau đó F20 có kết quả hoàn thành hợp lệ, được xác minh đúng tham chiếu và số tiền; thông báo kết quả ấy tiếp tục đến lặp lại. T21 chưa được duyệt.

Hãy tính tổng thu và số tiền hoàn của T20; lập bảng cho bốn mốc trên gồm **cam kết/kết quả đã có**, **thông điệp được phép hiển thị**, **việc không được tạo lặp**. Nêu vì sao không thể duyệt T21 với lượng 2, lượng tối đa còn có thể xét cho một yêu cầu mới theo dữ kiện này, và tiền thu ròng sau khi F20 hoàn thành. Không tự giảm lượng T21 rồi coi như khách đã đồng ý một yêu cầu khác.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1:** R-A có thể ghi “Đã nhận yêu cầu R-A, đang kiểm tra khả năng đáp ứng”. R-B ghi “Đang xác minh thanh toán cho R-B”; không khẳng định đã chấp nhận hay chắc chắn thu thất bại. R-C khi tra cứu phải thể hiện đơn đã chấp nhận, đồng thời có thể gửi lại thông báo, vì email lỗi không đảo ngược kết quả đơn đã lưu. Ở cả ba, tải lại không được tạo thêm một yêu cầu nghiệp vụ độc lập hoặc thu lại tiền; phải trở về kết quả/tiến độ của giao dịch gốc.

**Bài 2:** Tiền hàng trước giảm 1.000.000 đồng, giảm 100.000 đồng, còn 900.000 đồng; cộng phí giao thành **925.000 đồng**. Dòng M được phân bổ giảm 60.000 đồng, còn 540.000 đồng cho 3 sản phẩm, tức **180.000 đồng/M**. Dòng N còn 360.000 đồng. Hoàn cho 1 M là **180.000 đồng**, thực chi còn **745.000 đồng** = 2 × 180.000 + 360.000 + 25.000. Lúc duyệt: “Đã duyệt trả 1 M, số tiền được hoàn 180.000 đồng; đang xử lý hoàn”. Khi có kết quả thành công: “Đã xử lý hoàn 180.000 đồng theo giao dịch hoàn tương ứng”, kèm thông tin theo dõi phù hợp. Không hoàn 200.000 đồng theo giá gốc và không gọi việc duyệt là đã hoàn.

**Bài 3:** Tổng lượng giữ hợp lệ cho T không vượt 1 và không có hai đơn cùng được chấp nhận bán chiếc cuối. R9 cùng khách/cùng nội dung trả lại tiến độ hoặc kết quả hiện có, không tạo đơn/thu tiền mới. R9 đổi lượng thành 2 phải nhận xung đột nội dung, không sửa yêu cầu gốc. Hết thời gian chờ không chứng minh tiền chưa bị thu: trạng thái là cần xác minh với tham chiếu gốc, không tự thu lại. Chưa đủ điều kiện thì không phát hành “Đơn đã được chấp nhận”; khi chưa biết kết quả tiền cũng không phát hành “Thanh toán chắc chắn thất bại”.

**Bài 4:** Tiền hàng trước giảm là `600.000 + 2 × 200.000 = 1.000.000 đồng`. K nhận giảm 60.000 đồng, còn 540.000 đồng; dòng 2 L nhận giảm 40.000 đồng, còn 360.000 đồng, tức **180.000 đồng/L**. Tổng đã thu là `540.000 + 360.000 + 20.000 = 920.000 đồng`. T20 được hoàn **180.000 đồng**, không gồm phí giao.

| Mốc | Cam kết/kết quả đã có | Thông điệp phù hợp | Không được tạo lặp |
|---|---|---|---|
| 1 | O20 đã chấp nhận, đã thu 920.000 đồng; lỗi nằm ở email | “Đơn O20 đã được chấp nhận, đã thu 920.000 đồng”; có thể gửi lại email của chính O20 | Không tạo đơn, giữ hàng hoặc thu tiền lần nữa từ thao tác tải lại và thông báo tiền lặp |
| 2 | Ban đầu chỉ K có bằng chứng giao; sau đó mới đủ bằng chứng cho K và 2 L | Ban đầu báo K đã giao, 2 L chưa giao; chỉ sau bằng chứng tiếp theo mới báo đã giao đủ | Không lấy bằng chứng K để ghi L đã giao; không tính thông báo giao lặp thành lượng giao thêm |
| 3 | T20 đã duyệt lượng 1, F20 đang xử lý; còn tối đa 1 L chưa bị dành cho yêu cầu trả | “T20 được hoàn 180.000 đồng, đang xử lý”; T21 lượng 2 chưa thể được duyệt vì vượt lượng còn đủ điều kiện | Không tạo thêm nghĩa vụ hoàn cho bản gửi lại T20; không coi cả 2 L vẫn chưa bị yêu cầu nào chiếm dụng |
| 4 | F20 đã hoàn đúng 180.000 đồng; T20 tiêu thụ quyền xử lý 1 L | “Đã xử lý hoàn 180.000 đồng theo F20”; thông tin theo dõi phải dựa trên bằng chứng thực tế | Không cộng hoàn thêm khi thông báo F20 đến lặp; không dùng kết quả F20 để chấp nhận T21 |

T21 không thể được duyệt nguyên lượng 2: tại mốc 3, 1 L đã dành cho T20; tại mốc 4, 1 L ấy đã được xử lý. Trong cả hai mốc chỉ còn tối đa **1 L** có thể được xét theo các điều kiện còn lại. Hệ thống cần phản hồi vượt lượng và hướng dẫn khách gửi hoặc xác nhận yêu cầu đúng phạm vi, không tự sửa T21. Khi F20 chưa xác minh hoàn thành thì chỉ biết khoản phải xử lý 180.000 đồng; chưa ghi như tiền đã hoàn. Sau khi F20 hoàn thành, tiền thu ròng là **740.000 đồng** = 920.000 − 180.000, khớp 540.000 tiền K + 180.000 tiền L còn lại + 20.000 phí giao. Đây chưa phải căn cứ để đóng mọi quyền hậu mãi của hàng khách còn giữ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mã tiếp nhận yêu cầu không tự chứng minh cửa hàng đã chấp nhận bán? Cần tra cứu thêm loại điều kiện nào?
2. Nếu giá tiền hàng đã chốt nhưng phí giao còn điều kiện, thông tin nào phải rõ với khách để tránh một cam kết tổng tiền gây hiểu nhầm?
3. Vì sao “email chấp nhận gửi thất bại” và “lưu chấp nhận đơn thất bại” cần hai nhánh xử lý khác nhau?
4. Vì sao phải tách số lượng đã giao, đang yêu cầu trả và đã trả, thay vì giảm trực tiếp số lượng đã giao sau mỗi lần duyệt trả?
5. Nếu một nhà cung cấp thanh toán trả lời đã tiếp nhận yêu cầu hoàn, có đủ căn cứ báo khách đã nhận tiền và đóng hồ sơ không? Cần xác định thêm điều gì?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Mã tiếp nhận chứng minh khả năng tra cứu yêu cầu, không chứng minh mọi điều kiện chấp nhận đã đạt.** Cần kiểm tra quy tắc của mô hình: phiên bản giá khách đồng ý, khả năng đáp ứng, điều kiện tiền hoặc phê duyệt, cùng kết quả chấp nhận đã lưu. Không bắt mô hình COD phải thu trước chỉ vì ví dụ trả trước làm như vậy.
2. **Phải chỉ rõ thành phần nào đã khóa, điều kiện và cách xác định phí còn lại, cùng mốc khách xác nhận phần đó.** Nếu khách chỉ thấy một tổng được trình bày như đã cuối cùng thì việc cộng thêm phí về sau trái với kỳ vọng do chính thông điệp tạo ra. Bản đặc tả cần giữ dấu vết phiên bản và sự chấp nhận tương ứng.
3. **Email là kênh truyền thông, còn lưu chấp nhận là kết quả nghiệp vụ.** Với đơn đã chấp nhận nhưng email lỗi, tra cứu vẫn trả đơn đó và gửi lại thông báo không tạo đơn mới. Nếu chưa rõ lưu chấp nhận có thành công không, phải tra cứu kết quả gốc; không tự coi chưa có đơn rồi tạo lại.
4. **Các lượng thuộc những sự kiện khác nhau và cần cùng tồn tại để đối chiếu.** Đã giao 2 rồi trả 1 không phải chưa từng giao chiếc thứ hai. Theo dõi cả lượng đang được dành cho yêu cầu trả giúp ngăn hai yêu cầu cùng dùng một quyền xử lý trong lúc chưa hoàn tất, đồng thời giữ đúng quyền đối với chiếc còn lại.
5. **Chưa đủ.** Tiếp nhận chỉ cho biết yêu cầu đã vào tiến trình; phải xác định ý nghĩa của từng kết quả theo nhà cung cấp và phương thức, tham chiếu đúng khoản hoàn, mức tiền, nhánh lỗi hoặc đảo kết quả và việc còn mở. Không suy thời điểm tiền xuất hiện ở phía khách từ một thông báo tiếp nhận; thông điệp và điều kiện đóng phải dựa trên bằng chứng đã định nghĩa.

</details>

## Checklist nghiệm thu

- [ ] Mỗi điểm chốt nêu rõ điều kiện, kết quả được lưu và điều chưa được hứa với khách.
- [ ] Phân biệt mã tiếp nhận yêu cầu với kết quả chấp nhận đơn; quy tắc chấp nhận phù hợp từng phương thức thanh toán.
- [ ] Giữ được phiên bản giỏ, bên bán, biến thể, lượng và điều kiện khách đã chấp nhận trên từng dòng.
- [ ] Xác định thành phần giá/phí đã chốt, thành phần còn điều kiện và mốc cần khách xác nhận thay đổi.
- [ ] Kiểm chứng phân bổ ưu đãi bảo toàn tổng và tính hoàn một phần theo đơn vị thực trả, đúng chính sách đã nêu.
- [ ] Có tiêu chí tranh lượng cuối bảo đảm tổng lượng giữ hợp lệ không vượt lượng khả dụng.
- [ ] Gửi lại cùng mã/cùng nội dung trả về giao dịch gốc; cùng mã/khác nội dung có kết quả xung đột rõ ràng.
- [ ] Kết quả tiền chưa rõ có luồng tra cứu/đối soát và chủ thể xử lý; không tự thu lại hoặc hoàn thêm để thử.
- [ ] Thông điệp giao, duyệt trả và hoàn tiền dựa trên bằng chứng riêng; kiểm cả lượng/tiền đang xử lý để tránh vượt quyền.
- [ ] Không đóng việc còn mở chỉ vì đã gửi thông báo, giao một phần hoặc duyệt hoàn; giữ liên kết tới lịch sử và tác vụ còn lại.

## Ghi nhớ khi bàn giao yêu cầu

Bản đặc tả có ích không chỉ liệt kê các trạng thái. Nó phải chỉ ra **mỗi trạng thái chứng minh điều gì**, **khách được hứa gì**, **các dòng và khoản tiền nào nằm trong phạm vi đó** và **làm sao xử lý khi kết quả chưa rõ hoặc không thực hiện được**.

Trước khi bàn giao, hãy thử truy một đơn có trả một phần: từ phiên bản khách đồng ý, lượng được giữ, tổng đã thu, lượng đã giao đến lượng được trả và tiền đã hoàn. Nếu không giải thích được từng số liệu bằng đúng sự kiện của nó, hệ thống vẫn có nguy cơ đưa ra những lời hứa mà không thể đối chiếu.

## Tài liệu tham khảo

1. [Stripe API Reference — Idempotent requests](https://docs.stripe.com/api/idempotent_requests) — Tra cứu cách nhận diện lần gửi lại và kiểm tra nội dung của yêu cầu theo phiên bản API. Dùng để đối chiếu yêu cầu chống tác động trùng; cơ chế của nhà cung cấp không thay thế toàn bộ nhận diện giao dịch và chính sách chấp nhận đơn của cửa hàng.
2. [Shopify Help Center — How order statuses work](https://help.shopify.com/en/manual/fulfillment/managing-orders/order-status) — Tra cứu các chiều trạng thái đơn, tiền, đáp ứng và trả hàng. Dùng để rà soát việc tổng hợp trạng thái; không mặc định tên trạng thái của một nền tảng là bằng chứng giao nhận phù hợp cho mọi mô hình.
3. [Adyen Docs — Refund](https://docs.adyen.com/online-payments/refund/) — Tra cứu hoàn một phần, thông báo kết quả và các nhánh hoàn thất bại hoặc bị đảo. Dùng để định nghĩa bằng chứng cho thông điệp hậu mãi, không suy rằng tiếp nhận yêu cầu hay một thông báo kiểm tra thành công luôn đồng nghĩa tiền đã tới khách.
