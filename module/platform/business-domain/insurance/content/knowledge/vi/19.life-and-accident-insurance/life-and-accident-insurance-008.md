# Chi trả một quyền lợi làm giảm hoặc kết thúc quyền lợi khác

> **Trọng tâm:** Một quyết định chi trả có thể đồng thời tạo nghĩa vụ trả tiền, giảm số tiền còn được bảo hiểm và chấm dứt một quyền lợi liên quan. Người phân tích nghiệp vụ phải xác định đúng quan hệ giữa các quyền lợi, đúng đối tượng và đúng thời điểm có hiệu lực, thay vì coi mọi khoản chi là những giao dịch tiền độc lập.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt quyền lợi độc lập, quyền lợi ứng trước, giới hạn dùng chung và quyền lợi chấm dứt sau một sự kiện.
2. Chuyển điều khoản liên quan thành ma trận tác động có điều kiện, phạm vi và thời điểm hiệu lực rõ ràng.
3. Tách số tiền bảo hiểm còn lại, hạn mức khả dụng, nghĩa vụ đã được chấp thuận và dòng tiền thực chuyển.
4. Xử lý yêu cầu bổ sung, yêu cầu trùng và nhiều hồ sơ đồng thời sử dụng một hạn mức mà không ghi nhận hai lần.
5. Dùng phiên bản hợp đồng có hiệu lực tại ngày xảy ra sự kiện tương ứng, kể cả khi giải quyết hồ sơ sau ngày chấm dứt quyền lợi.
6. Giải thích số tiền trước và sau chi trả cho đúng bên mua bảo hiểm, người được bảo hiểm và người nhận tiền theo từng quyền lợi.
7. Xây dựng tiêu chí nghiệm thu cho thay đổi quyền lợi liên đới, điều chỉnh quyết định và đối soát chi trả.

## 1. Bối cảnh và phạm vi

Đây là nội dung phân tích nghiệp vụ bảo hiểm thuộc **BUSINESS_DOMAIN_INSURANCE**, không trình bày lại các kỹ thuật BA cơ bản. Phạm vi gồm quyền lợi nhân thọ, thương tật, tai nạn và một ví dụ quyền lợi y tế bổ trợ để làm rõ hạn mức chung; không suy rộng cách tính này sang mọi sản phẩm bảo hiểm.

Các ví dụ số, tên sản phẩm giả định, mã hồ sơ và quy tắc thiết kế trong bài là dữ liệu học tập tổng hợp. Chúng không phải báo giá, cam kết chi trả hay cách diễn giải mặc nhiên cho một hợp đồng đang lưu hành. Tất cả số tiền trong tình huống, trừ khi ghi khác, dùng đơn vị **triệu đồng**.

## 2. Bản chất của quan hệ giữa các quyền lợi

### 2.1. Một khoản trả tiền không đồng nghĩa một quyền lợi độc lập

Một hợp đồng có thể cho phép chi trả đồng thời quyền lợi tử vong của sản phẩm chính và quyền lợi tử vong do tai nạn của sản phẩm bổ trợ. Nhưng cũng có thể quy định quyền lợi bệnh nặng chỉ là một khoản nhận trước của quyền lợi tử vong; hoặc các khoản thương tật cùng một tai nạn dùng chung một giới hạn.

Từ câu “được chi trả 200 triệu đồng”, chưa thể kết luận hợp đồng sẽ còn nguyên, giảm 200 triệu đồng hay chấm dứt. Cần đọc phần ghi chú, định nghĩa, chấm dứt và quan hệ với quyền lợi khác, không chỉ đọc bảng tỷ lệ trả tiền.

| Quan hệ | Câu hỏi nghiệp vụ cốt lõi | Tác động thường cần mô hình hóa |
|---|---|---|
| Độc lập | Điều khoản có cho phép cộng thêm không? | Không giảm quyền lợi khác nếu không có căn cứ |
| Ứng trước | Khoản này được nhận trước từ quyền lợi nào? | Giảm cơ sở chi trả tương lai theo công thức xác định |
| Dùng chung hạn mức | Những quyền lợi nào tiêu thụ cùng một quỹ giới hạn? | Cập nhật số đã sử dụng và số đang giữ chỗ trong đúng phạm vi |
| Chỉ một quyền lợi cao nhất | Khi đồng thời đủ điều kiện, được chọn hay tự động áp dụng mức nào? | Không cộng các phương án loại trừ nhau |
| Chấm dứt sau quyền lợi cuối cùng | Quyền lợi hoặc sản phẩm nào kết thúc, từ mốc nào? | Đổi trạng thái phạm vi cụ thể và giữ lịch sử trước mốc đó |
| Kết hợp nhiều quan hệ | Một khoản vừa ứng trước vừa làm hết hiệu lực sản phẩm bổ trợ? | Ghi nhận nhiều tác động cùng quyết định, không thay thế tác động này bằng tác động kia |

Các tên trong bảng là cách phân loại phục vụ phân tích. Kết quả thực tế phải xuất phát từ điều khoản của sản phẩm và hồ sơ hợp đồng, không từ tên loại hình bảo hiểm.

### 2.2. Năm số tiền không được dùng thay cho nhau

- **Số tiền bảo hiểm danh nghĩa:** giá trị ghi nhận cho quyền lợi theo hợp đồng và các thay đổi có hiệu lực.
- **Cơ sở quyền lợi còn lại:** cơ sở sau các khoản ứng trước hoặc điều chỉnh mà điều khoản cho phép tác động.
- **Hạn mức còn khả dụng:** phần giới hạn còn có thể phân bổ sau khoản đã ghi nhận và khoản đang được giữ chỗ hợp lệ.
- **Nghĩa vụ đã được chấp thuận:** số doanh nghiệp đã quyết định phải trả theo hồ sơ, dù ngân hàng chưa chuyển thành công.
- **Tiền đã chuyển thành công:** dòng tiền đã đối soát; không nhất thiết bằng nghĩa vụ được chấp thuận trong cùng ngày.

Ví dụ, quyết định chấp thuận 200 làm giảm quyền lợi tử vong từ 1.000 xuống 800 ngay tại mốc chấp thuận nếu điều khoản giả định quy định như vậy. Lệnh chuyển tiền bị trả lại không tự làm cơ sở tử vong tăng về 1.000. Ngược lại, nếu điều khoản dùng mốc thực trả thì cần một mô hình khác, được phê duyệt riêng; không dùng kết luận của ví dụ này để thay nội dung điều khoản.

Một giá trị bằng 0 cũng chưa đủ mô tả trạng thái: quyền lợi có thể hết hạn mức của năm nhưng được tái lập năm sau, hết giới hạn suốt thời hạn và chấm dứt vĩnh viễn, hoặc đang bị giữ hết phần còn lại bởi hồ sơ chờ xử lý. Ba trạng thái này phải được giải thích khác nhau.

### 2.3. Bên mua, người được bảo hiểm và người thụ hưởng

Bên mua giao kết và đóng phí; người được bảo hiểm là người có tính mạng hoặc sức khỏe được bảo hiểm; người thụ hưởng là người được chỉ định nhận tiền theo thỏa thuận. Đây là các vai trò khác nhau trong Luật Kinh doanh bảo hiểm, không phải ba tên của cùng một người. [Luật Kinh doanh bảo hiểm hợp nhất, Điều 4 khoản 24–26](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

Trong phân tích liên đới, cần thêm **người nhận của từng khoản chi**. Quyền lợi thương tật còn sống và quyền lợi tử vong có thể có người nhận khác nhau. Việc một khoản trước đó làm giảm khoản sau không cho phép chuyển khoản trước sang tài khoản của người nhận khoản sau hoặc tự bù trừ giữa hai người.

Một hợp đồng gia đình có nhiều người được bảo hiểm càng cần tách vai trò và mã định danh. Chi trả cho người A không được làm giảm hạn mức của người B chỉ vì cùng bên mua hoặc cùng số hợp đồng, trừ khi điều khoản quy định giới hạn gia đình và phạm vi đó đã được xác nhận.

## 3. Từ điều khoản đến ma trận tác động

### 3.1. Bằng chứng phải đủ cho từng kết luận

Điều 17 của Luật Kinh doanh bảo hiểm yêu cầu nội dung hợp đồng thể hiện các bên, phạm vi quyền lợi, giới hạn, thời hạn và phương thức trả tiền; Điều 18 quy định về hình thức và bằng chứng giao kết. Vì vậy, một màn hình tóm tắt quyền lợi không thay thế được bộ bằng chứng hợp đồng áp dụng cho hồ sơ. [Luật hợp nhất, Điều 17–18](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf).

Với mỗi cạnh tác động từ quyền lợi nguồn sang quyền lợi đích, hồ sơ phân tích cần chứa:

| Thuộc tính | Nội dung phải chốt |
|---|---|
| Nguồn căn cứ | Tên tài liệu, phiên bản, điều khoản, trang hoặc mục, phụ lục cá biệt liên quan |
| Quyền lợi nguồn | Khoản chi hoặc sự kiện nào khởi phát tác động |
| Quyền lợi đích | Một quyền lợi, một sản phẩm bổ trợ, sản phẩm chính hay toàn bộ hợp đồng |
| Loại tác động | Trừ số tiền, trừ tỷ lệ, thay thế mức cao nhất, dùng chung giới hạn, chấm dứt |
| Điều kiện | Cùng người, cùng tai nạn, cùng kỳ hạn, cùng bệnh hoặc một điều kiện cụ thể khác |
| Mốc khởi phát | Xảy ra sự kiện, đủ định nghĩa thương tật, chấp thuận, thực trả hoặc mốc được quy định |
| Cơ sở tính | Số tiền gốc hay số còn lại; tỷ lệ trên đại lượng nào; trước hay sau khấu trừ |
| Xử lý hồ sơ cũ | Những sự kiện đã phát sinh trước khi kết thúc có còn được xem xét không |
| Tính đảo được | Khi nào được điều chỉnh và ai có thẩm quyền; không mặc định đảo vì chuyển tiền lỗi |
| Người nhận và thông báo | Ai nhận tiền; ai được biết thay đổi và phần thông tin được phép hiển thị |

Nếu tài liệu mâu thuẫn hoặc không nói rõ quan hệ, phải ghi nhận vấn đề diễn giải và chuyển đúng bộ phận sản phẩm/pháp chế có thẩm quyền. Không mã hóa một giả định có lợi cho vận hành như thể đó là điều khoản. Cũng không dùng “hệ thống cũ đang làm vậy” làm căn cứ duy nhất.

### 3.2. Hai ví dụ chính thức cho thấy mốc chấm dứt không giống nhau

Trong quy tắc SUN–Khí Chất ngày 25/02/2025, phần quyền lợi thương tật toàn bộ vĩnh viễn gắn chấm dứt hợp đồng với việc quyền lợi được chấp thuận chi trả. Đó không phải lời xác nhận rằng phải chờ ngân hàng chuyển tiền thành công. [Quy tắc SUN–Khí Chất, mục 1.2.2 và Điều 30](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-va-dieu-khoan-SUN-KhiChat_25%20Feb%202025.pdf).

Trong quy tắc SUN–Vững Bước điều chỉnh ngày 22/04/2026, mục 1.2 chọn mức tỷ lệ cao nhất khi đồng thời thỏa nhiều trường hợp tử vong trong một tai nạn; mục 1.3 có mốc chấm dứt khi người được bảo hiểm thỏa điều kiện suy giảm chức năng vĩnh viễn. Mốc xác định ở đây cần được phân tích theo định nghĩa trong chính tài liệu đó. [Quy tắc SUN–Vững Bước, mục 1.2–1.3](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-va-dieu-khoan-sun-vung-buoc-22042026.pdf).

Hai ví dụ chỉ minh họa rằng quy tắc sản phẩm có thể khác nhau. Không ghép tỷ lệ của sản phẩm này với mốc chấm dứt của sản phẩm kia thành một bộ quy tắc chung; không mặc định bản PDF mới nhất chính là bản của hợp đồng khách hàng.

### 3.3. Ma trận phải có chiều, không chỉ có nhóm

Giả sử quyền lợi A ứng trước từ quyền lợi B: A → B. Chi trả A làm giảm B không có nghĩa chi trả B phải “trừ lại” A lần nữa. Cũng không có nghĩa cả hai cùng tác động quyền lợi C.

Một hàng ví dụ cho sản phẩm giả định:

| Nguồn | Đích | Quy tắc | Phạm vi | Mốc |
|---|---|---|---|---|
| ADV | LIFE | Giảm cơ sở tử vong bằng số ADV được chấp thuận | Cùng người được bảo hiểm, cùng hợp đồng | Ngày chấp thuận ADV |
| ADV | ADV | Kết thúc quyền được yêu cầu ADV lần tiếp theo | Chính quyền lợi ADV | Ngày chấp thuận ADV |
| ACC-INJ | ACC-DEATH | Khấu trừ nghĩa vụ thương tật đã ghi nhận | Cùng người và cùng tai nạn | Tại quyết định cuối của ACC-DEATH |
| ACC-INJ | LIFE | Không có tác động | Không có cạnh quan hệ | Không áp dụng |

Cạnh “không có tác động” là một kiểm soát quan trọng khi triển khai sản phẩm mới: không được suy ra từ việc các quyền lợi nằm chung một hợp đồng. Mỗi cạnh thật cần đi kèm điều khoản và ca kiểm thử; một đồ thị quan hệ không có căn cứ chỉ là hình vẽ.

## 4. Thời điểm, phiên bản và trạng thái

### 4.1. Tách ít nhất năm mốc

1. Ngày xảy ra sự kiện bảo hiểm tương ứng với định nghĩa quyền lợi đang xét.
2. Ngày tiếp nhận hoặc bổ sung hồ sơ.
3. Ngày ra quyết định chấp thuận, từ chối hoặc điều chỉnh.
4. Ngày tác động lên quyền lợi có hiệu lực.
5. Ngày lệnh chi được thực hiện và đối soát thành công.

Ngày đủ định nghĩa thương tật không nhất thiết trùng ngày tai nạn. Ngày chẩn đoán không nhất thiết là ngày nộp bệnh án. Với chuỗi tai nạn, thương tật rồi tử vong, cần xác định sự kiện của từng quyền lợi và mối quan hệ nhân quả, không lấy ngày tai nạn điền vào mọi trường ngày.

**Quy tắc phân tích:** chọn phiên bản hợp đồng, quyền lợi, hạn mức và điều kiện có hiệu lực tại ngày sự kiện tương ứng; sau đó áp dụng đúng các quy định chuyển tiếp, bảo lưu và cơ sở xác định quyền lợi của hợp đồng đó. Không chọn theo ngày người xử lý mở màn hình.

### 4.2. Ví dụ phiên bản độc lập

Hợp đồng giả định có V1 đến hết 30/06 và V2 từ 01/07. V1 có hạn mức tai nạn 300; V2 có 400 cho sự kiện thuộc V2. Một sự kiện thuộc V1 xảy ra 10/06, hồ sơ được chấp thuận 12/07 thì vẫn dùng 300, không dùng 400 vì hệ thống hiện hiển thị V2.

Nếu sự kiện quyền lợi tử vong xảy ra trong V2 nhưng bắt nguồn từ tai nạn ở V1, không tự chọn một trong hai hạn mức. Phải đọc quy tắc xác định cơ sở và chuyển tiếp của sản phẩm: điều khoản có thể gắn cơ sở với tai nạn gốc hoặc với sự kiện tử vong. Bài không đặt một quy tắc phổ quát cho tình huống đó.

Trong hồ sơ tính toán phải lưu cả phiên bản được chọn lẫn lý do chọn. Lưu số “300” mà không có phiên bản và khóa phạm vi sẽ không đủ để giải thích khiếu nại về sau.

### 4.3. Hai trục thời gian của một quyết định muộn

Giả sử ngày 20/07 hệ thống mới nhận bằng chứng cho biết quyền lợi đã kết thúc từ 28/06. Cần thể hiện được:

- Tại ngày 10/07, doanh nghiệp đã biết gì và đã quyết định điều gì?
- Sau khi có bằng chứng ngày 20/07, trạng thái nghiệp vụ có hiệu lực từ 28/06 là gì?

Không sửa đè lịch sử để tạo cảm giác thông tin luôn được biết từ đầu. Giữ ngày hiệu lực nghiệp vụ và ngày ghi nhận riêng giúp truy vết quyết định cũ, nhận diện khoản cần rà soát và tránh thu hồi máy móc những khoản vốn đúng theo phạm vi được bảo lưu.

### 4.4. Chấm dứt không phải xóa trách nhiệm cũ

Một quyền lợi kết thúc từ ngày D có thể không nhận sự kiện mới sau D, nhưng hồ sơ cho sự kiện trước D còn được xem xét theo điều khoản và thời hạn áp dụng. Vì vậy, “trạng thái hiện tại = kết thúc” không đủ làm lý do từ chối hồ sơ đến muộn.

Cần phân biệt: chấm dứt phát sinh sự kiện mới; đóng tiếp nhận yêu cầu mới; đóng bổ sung chứng từ; đóng thanh toán nghĩa vụ đã duyệt. Chỉ điều khoản và quy trình được xác nhận mới cho phép gộp các trạng thái này.

Cũng phải mô tả ranh giới D là đầu ngày, cuối ngày hay thời điểm cụ thể; sự kiện đúng D xử lý thế nào. Không tự thêm quy tắc “sau 23:59” nếu tài liệu không quy định và chưa có diễn giải nghiệp vụ được phê duyệt.

## 5. Cách tính số còn lại và tránh trừ hai lần

### 5.1. Khoản ứng trước

Với mô hình giả định chỉ có một cơ sở ban đầu và không có tăng giảm khác:

```text
Cơ sở tử vong còn lại
  = max(0, cơ sở tử vong trước tác động - tổng khoản ứng trước có hiệu lực)
```

Chỉ dùng công thức này nếu điều khoản xác định khấu trừ theo số tiền tuyệt đối. Có sản phẩm dùng tỷ lệ, thay đổi cả giá trị bảo hiểm hoặc có cơ sở khác; không ép về công thức trên.

Khi tính khoản tử vong, phải biết đầu vào đã là cơ sở ròng hay chưa. Nếu hệ thống hợp đồng đã trả về 800 sau khi trừ ADV 200, bộ máy tính hồ sơ không được lấy 800 trừ thêm 200. Cần một mã tác động và tham chiếu quyết định nguồn để kiểm tra khoản đã được áp dụng.

### 5.2. Các quyền lợi cùng một giới hạn

Tại một thời điểm kiểm soát phê duyệt:

```text
Khả dụng = max(0, giới hạn áp dụng - nghĩa vụ đã ghi nhận - giữ chỗ hợp lệ khác)
```

Trong đó, mỗi khoản chỉ nằm ở một nhóm: giữ chỗ hoặc đã ghi nhận. Khi chuyển giữ chỗ 30 sang nghĩa vụ được chấp thuận 30, số dùng chung không tăng thêm 30 lần nữa.

Phải xác định khóa của giới hạn: hợp đồng, người được bảo hiểm, mã sản phẩm/quyền lợi, loại giới hạn, kỳ áp dụng, và mã sự kiện nếu giới hạn theo tai nạn hoặc bệnh. Giới hạn năm và giới hạn suốt thời hạn không dùng chung một bộ đếm; tổng số tiền có thể đồng thời chịu nhiều giới hạn lồng nhau.

Một giới hạn 300 mỗi tai nạn khác 300 cho mọi tai nạn trong năm. Mã hồ sơ hành chính không thay thế mã tai nạn: hai hồ sơ có thể cùng một tai nạn, còn một bộ hồ sơ có thể yêu cầu nhiều quyền lợi.

### 5.3. Hạn mức dùng chung không đồng nghĩa phương thức khấu trừ giống nhau

Nếu quyền lợi tử vong là quyền lợi cuối cùng của cùng một tai nạn, điều khoản giả định có thể quy định:

```text
ACC-DEATH còn phải ghi nhận
  = max(0, quyền lợi tử vong tai nạn theo điều kiện đã xác định
           - nghĩa vụ thương tật cùng tai nạn thuộc diện khấu trừ)
```

Phải kiểm tra phần thương tật nào thuộc diện khấu trừ, mốc ghi nhận, trường hợp trả cao nhất và giới hạn tối đa. Không lấy mọi khoản chi từng trả cho người này, như y tế hoặc ADV, trừ khỏi tai nạn nếu chúng không thuộc cùng cơ chế.

Không cộng hai lần tác động “khấu trừ quyền lợi trước” và “giảm quỹ chung” nếu chúng chỉ là hai cách biểu diễn cùng một giới hạn. Ví dụ đã tính tử vong còn 210 từ 300 trừ thương tật 90 thì không tiếp tục trừ 90 lần nữa để còn 120.

### 5.4. Khấu trừ, đồng chi trả và giới hạn phải có thứ tự

Với quyền lợi hoàn trả chi phí giả định, thứ tự có thể là xác định chi phí hợp lệ → trừ mức khấu trừ → áp tỷ lệ chi trả → giới hạn mỗi đợt → giới hạn năm. Đó là thứ tự của ví dụ, không phải quy tắc mọi sản phẩm.

Nếu chi phí hợp lệ lũy kế 35, mức khấu trừ 5 mỗi đợt, doanh nghiệp trả 80% phần còn lại, quyền lợi trước giới hạn năm là `(35 - 5) × 80% = 24`. Không tính `35 × 80% - 5 = 23` và không coi 20% đồng chi trả là một mức khấu trừ thứ hai.

Đối với quyền lợi khoán theo số tiền bảo hiểm hoặc bảng tỷ lệ thương tật, không tự áp khấu trừ y tế. Mỗi khoản khấu trừ cần có loại, cơ sở và căn cứ riêng; khoản nợ hợp đồng hoặc khoản ứng trước cũng không được đổi tên thành khấu trừ y tế cho tiện xử lý.

## 6. Hồ sơ bổ sung, yêu cầu trùng và nhiều hồ sơ đồng thời

### 6.1. Bổ sung là tính lại lũy kế, không nhất thiết là quyền lợi mới

Cùng một thương tật đã được chấp thuận 60, chứng cứ bổ sung đưa tổng quyền lợi đúng lên 90. Nếu quy tắc cho phép bổ sung, phần tăng nghĩa vụ là 30. Không mở một hồ sơ mới để trả đủ 90 rồi giữ nguyên khoản 60 trước.

```text
Tăng nghĩa vụ kỳ này = tổng quyền lợi đúng sau đánh giá lại - nghĩa vụ đã ghi nhận
Tiền còn phải chuyển = nghĩa vụ ròng được chấp thuận - tiền đã chuyển ròng thành công
```

Hai công thức trả lời hai câu hỏi khác nhau. Khi tổng đúng giảm, không tự tạo lệnh chi âm hay trừ vào quyền lợi khác của người nhận khác. Cần quy trình điều chỉnh quyết định, thông báo, xử lý khoản trả thừa nếu có và căn cứ bù trừ được chấp thuận.

Bộ chứng từ bổ sung phải liên kết lần đánh giá trước, nêu bằng chứng mới, thời điểm bằng chứng liên quan và lý do thay đổi. “Có thêm tệp” không tự chứng minh có thêm tổn thất hay đủ điều kiện tăng quyền lợi.

### 6.2. Yêu cầu trùng không chỉ là hai tên tệp giống nhau

Kiểm tra ít nhất ba tầng:

- **Trùng yêu cầu truyền lại:** cùng mã thao tác, quyết định hoặc lệnh chi được gửi nhiều lần do lỗi kết nối.
- **Trùng hồ sơ nghiệp vụ:** cùng người, sự kiện và quyền lợi nhưng đi qua ứng dụng, đại lý và quầy với các mã tiếp nhận khác nhau.
- **Trùng dòng chi phí/chứng từ:** cùng một hóa đơn hoặc dòng dịch vụ xuất hiện trong nhiều hồ sơ; có thể là bổ sung hợp lệ, không mặc nhiên gian lận.

Dấu hiệu tương đồng là căn cứ rà soát, không phải bằng chứng từ chối tự động. Một tai nạn có thể tạo cả thương tật và tử vong hợp lệ; một hóa đơn có thể gồm các dòng cần phân bổ theo quy tắc của từng quyền lợi. Cần xác định trùng đối tượng hưởng hay chỉ trùng chứng từ dẫn chiếu.

Mỗi quyết định hợp lệ phải có dấu vết áp dụng một lần đối với từng tác động: ghi nghĩa vụ, giảm quyền lợi, kết thúc quyền lợi và tạo lệnh chi. Chống trùng lệnh chi nhưng để tác động giảm quyền lợi chạy hai lần vẫn là lỗi nghiêm trọng.

### 6.3. Nhiều hồ sơ cùng nhìn thấy một số dư

Giới hạn còn 50, hồ sơ A xin 40 và B xin 30. Nếu hai người xử lý đều đọc số 50 rồi cùng duyệt, tổng nghĩa vụ 70 sẽ vượt giới hạn 20.

Yêu cầu nghiệp vụ cần chốt:

1. Khi nào có quyền giữ chỗ và giữ bao nhiêu; dự toán ban đầu không mặc nhiên là nghĩa vụ được duyệt.
2. Tiêu chí thứ tự phân bổ khi tổng đủ điều kiện vượt giới hạn: theo điều khoản và quy trình được phê duyệt, không theo tốc độ phản hồi màn hình.
3. Kiểm tra lại số dư nào tại thời điểm chấp thuận cuối.
4. Thao tác chuyển giữ chỗ thành nghĩa vụ phải bảo toàn tổng phân bổ.
5. Giữ chỗ được giải phóng khi nào, bởi ai, và khi nào cần đánh giá lại hồ sơ khác.

Tính toán lại không đồng nghĩa tự lấy bớt quyền lợi đã được chấp thuận của hồ sơ trước. Những thay đổi đó cần đúng thẩm quyền, căn cứ và thông báo; hệ thống phải phát hiện xung đột thay vì sửa âm thầm.

### 6.4. Quyết định, tác động quyền lợi và chuyển tiền

Không nhất thiết mọi hệ thống thực hiện trong một giao dịch kỹ thuật. Nhưng về nghiệp vụ, quyết định cuối cần bảo đảm không có trạng thái lâu dài “tiền đã trả nhưng quyền lợi chưa giảm” hoặc “quyền lợi đã giảm hai lần vì gửi lại quyết định”.

Một giao thức xử lý có kiểm soát có thể tách: phê duyệt → ghi nhận tác động → xác nhận đủ điều kiện phát lệnh chi → đối soát. Nếu lỗi giữa các bước, đưa vào hàng chờ khôi phục với cùng mã quyết định, không tạo quyết định kinh tế mới.

Khi không thể cập nhật phần quyền lợi liên đới, phải có trạng thái ngoại lệ có chủ sở hữu xử lý. Việc giữ hoặc cho phát lệnh trong ngoại lệ phải được doanh nghiệp xác nhận theo rủi ro và nghĩa vụ áp dụng; người phân tích không tự đặt quy tắc trì hoãn thanh toán vô thời hạn.

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu"] --> B["Nhận diện người và sự kiện"]
    B --> C["Liên kết hồ sơ gốc và bổ sung"]
    C --> D{"Có dấu hiệu trùng?"}
    D -->|Có| E["Đối chiếu trùng hoặc hợp lệ nhiều quyền lợi"]
    E --> F["Chọn phiên bản tại sự kiện"]
    D -->|Không| F
    F --> G["Kiểm tra phạm vi và điều kiện"]
    G --> H["Tính tổng quyền lợi đúng"]
    H --> I["Lập các tác động liên đới"]
    I --> J["Kiểm tra quỹ và giữ chỗ"]
    J --> K{"Đủ căn cứ và không xung đột?"}
    K -->|Không| L["Xử lý ngoại lệ có lý do"]
    L --> G
    K -->|Có| M["Chấp thuận có mã quyết định"]
    M --> N["Ghi nghĩa vụ và tác động một lần"]
    N --> O["Chuyển giữ chỗ thành ghi nhận"]
    O --> P["Thông báo quyền lợi sau quyết định"]
    P --> Q["Phát lệnh và đối soát chi"]
    Q --> R{"Chuyển tiền thành công?"}
    R -->|Có| S["Đối soát kết thúc"]
    R -->|Không| T["Xử lý thanh toán lại cùng nghĩa vụ"]
```

Sơ đồ chỉ mô tả luồng nghiệp vụ điển hình. Nhánh từ chối, yêu cầu bổ sung và điều chỉnh quyết định cần trạng thái, lý do và thẩm quyền cụ thể trong sản phẩm thực tế; không gộp tất cả thành một nút “lỗi”.

## 7. Ví dụ hoàn chỉnh: một hợp đồng, nhiều tác động khác nhau

### 7.1. Quy tắc học tập được cho trước

Sản phẩm giả định **Gia An–Học Tập**, hợp đồng P-HL01, bảo hiểm cho anh Lâm. Chị Hạnh là bên mua. Chị Mai là người thụ hưởng 100% hai khoản tử vong LIFE và ACC-DEATH. Trong tình huống này, ADV và thương tật khi còn sống trả cho anh Lâm; việc xử lý một nghĩa vụ còn tồn sau khi anh Lâm mất cần xác minh tư cách nhận khoản đó theo hồ sơ và căn cứ áp dụng, không tự chuyển cho chị Mai.

Bản V1 có hiệu lực cho các sự kiện đang xét đến hết 30/06. V2 từ 01/07 tăng giới hạn tai nạn cho sự kiện thuộc V2 nhưng không hồi tố các sự kiện V1. Mọi sự kiện ở tình huống chính đều thuộc V1; quy tắc này loại bỏ tranh luận chuyển tiếp để tập trung vào tác động giữa quyền lợi.

| Mã | Quy tắc V1 của sản phẩm giả định |
|---|---|
| LIFE | Quyền lợi tử vong cơ sở 1.000; khoản ADV được chấp thuận làm giảm cơ sở theo số tuyệt đối |
| ADV | Một lần 200 khi đủ điều kiện; tại ngày chấp thuận giảm LIFE 200 và kết thúc ADV; không giảm ACC hoặc MED |
| ACC-INJ | Thương tật do tai nạn theo bảng giả định; được bổ sung có căn cứ; cùng ACC-DEATH chịu tối đa 300 cho cùng một tai nạn |
| ACC-DEATH | Tử vong do tai nạn đủ điều kiện: tổng tối đa 300, trừ nghĩa vụ ACC-INJ đã ghi nhận của cùng tai nạn; được cộng với LIFE |
| MED | Hoàn trả chi phí y tế hợp lệ; khấu trừ 5 mỗi đợt, doanh nghiệp trả 80% phần còn lại, tối đa 120 mỗi năm bảo hiểm; không dùng quỹ ACC |

Quy tắc bổ sung của tình huống:

- Quỹ ACC tính theo nghĩa vụ được chấp thuận, không theo tiền đã đối soát; giới hạn 300 không tái lập sau lỗi chuyển tiền.
- Tử vong ngày 28/06 kết thúc khả năng phát sinh sự kiện mới cho các quyền lợi này từ mốc quy định trong giả định; không xóa yêu cầu hợp lệ đã phát sinh trước đó.
- Quyền yêu cầu MED cho chi phí đủ điều kiện phát sinh trước tử vong được bảo lưu để thẩm định sau đó; người nhận phải được kiểm tra riêng.
- Không có nợ hợp đồng, khấu trừ khác, điều kiện loại trừ chưa xử lý, lãi chậm trả hoặc thay đổi số tiền bảo hiểm trong tình huống chính.
- Không dùng quy tắc giả định này để kết luận người thật có quyền được nhận tiền hoặc áp dụng sản phẩm thật.

### 7.2. Dòng sự kiện và quyết định

| Ngày | Dữ kiện | Ý nghĩa cần giữ |
|---|---|---|
| 10/05 | Anh Lâm phát sinh sự kiện đủ điều kiện ADV | Chọn V1 cho ADV |
| 20/05 | ADV được chấp thuận 200, đã chuyển thành công | LIFE còn 800; ADV kết thúc từ mốc chấp thuận |
| 10/06 | Tai nạn E17 xảy ra | Khóa liên kết E17 của các hồ sơ tai nạn |
| 18/06 | ACC-INJ được chấp thuận 60, đã chuyển thành công | Quỹ E17 ghi nhận 60 |
| 25/06 | Có chứng cứ bổ sung thương tật, tổng đúng được đánh giá là 90 | Chưa tự tăng quỹ cho đến quyết định bổ sung |
| 28/06 | Anh Lâm tử vong, được xác nhận do E17 và đủ điều kiện giả định | LIFE và ACC-DEATH xét sự kiện thuộc V1 |
| 05/07 | Chấp thuận bổ sung ACC-INJ từ tổng 60 lên tổng 90 | Tăng nghĩa vụ 30; V2 không được dùng hồi tố |
| 06/07 | Lệnh chuyển 30 bị ngân hàng trả lại | Vẫn có nghĩa vụ chưa thanh toán 30 |
| 08/07 | Quyết định LIFE và ACC-DEATH được chấp thuận | Dùng LIFE còn 800 và ACC còn 210 |

Việc xác nhận tử vong do cùng E17 là một dữ kiện đã cho để tính bài, không phải suy đoán chỉ từ việc hai ngày gần nhau. Trong vận hành, liên kết nhân quả cần căn cứ y khoa và hồ sơ tai nạn phù hợp với định nghĩa sản phẩm.

### 7.3. Tính ba sổ riêng

**Sổ quyền lợi:**

```text
LIFE sau ADV:                    1.000 - 200 = 800
ADV:                            đã dùng một lần, kết thúc
ACC-INJ tổng sau bổ sung:        90
ACC-DEATH còn được ghi nhận:     300 - 90 = 210
ACC E17 còn sau hai khoản:       300 - 90 - 210 = 0
```

**Sổ nghĩa vụ cho nhóm ADV, LIFE và ACC:**

```text
ADV                                  200
ACC-INJ (tổng, không phải 60 + 90)      90
LIFE                                 800
ACC-DEATH                            210
Tổng nghĩa vụ nhóm này              1.300
```

**Sổ tiền**, giả sử LIFE 800 và ACC-DEATH 210 sau đó chuyển thành công:

```text
Tiền đã chuyển ròng: 200 + 60 + 800 + 210 = 1.270
Nghĩa vụ còn chưa chuyển: 30
Đối chiếu: 1.270 + 30 = 1.300
```

Số 1.300 không bao gồm MED. Đó là tổng kiểm soát của đúng nhóm quyền lợi đã nêu, không phải “tổng mọi quyền lợi hợp đồng”. Không cộng thêm 200 lần nữa vào LIFE 800, cũng không trừ 90 khỏi LIFE.

### 7.4. Tại sao khoản 30 chuyển lỗi không mở lại 30 hạn mức?

Giả định quy định quỹ tiêu thụ tại chấp thuận. Quyết định bổ sung ngày 05/07 còn hiệu lực; lỗi ngày 06/07 là lỗi thực hiện nghĩa vụ. Nếu hệ thống tự giải phóng 30, một hồ sơ khác có thể dùng phần đó trong khi doanh nghiệp vẫn nợ anh Lâm 30.

Biện pháp đúng là kiểm tra lý do trả lại, xác minh người có quyền nhận khoản chưa trả sau tử vong, cập nhật thông tin thanh toán có kiểm soát và phát lại theo cùng nghĩa vụ. Không ghi lại một quyết định thương tật 30 mới và không khấu trừ ACC-DEATH thêm 30 lần nữa.

Nếu doanh nghiệp điều chỉnh hoặc hủy quyết định chuyên môn có căn cứ, đó là một luồng khác. Phải xác định tác động tới ACC-DEATH đã duyệt, quyền nhận tiền và thông báo, không suy ra chỉ từ mã lỗi ngân hàng.

### 7.5. Hai hồ sơ MED và một quỹ năm

Giữ nguyên cùng sản phẩm giả định, nhưng tính MED độc lập với quỹ ACC. Quỹ MED năm của anh Lâm đã ghi nhận 45 từ các đợt trước, không bao gồm đợt M1 và M2 bên dưới.

- M1 phát sinh trước 28/06: chi phí hợp lệ ban đầu 25, nghĩa vụ ban đầu `(25 - 5) × 80% = 16`.
- Hồ sơ bổ sung M1 đưa chi phí hợp lệ **lũy kế** lên 35: tổng đúng `(35 - 5) × 80% = 24`, tăng nghĩa vụ 8.
- Sau bổ sung M1, quỹ đã ghi nhận `45 + 24 = 69`, còn 51.
- M2 là đợt độc lập phát sinh trước 28/06: chi phí hợp lệ 80, quyền lợi trước giới hạn năm `(80 - 5) × 80% = 60`.
- Theo thứ tự phân bổ được giả định phê duyệt M1 trước M2, M2 được ghi nhận 51 do phần giới hạn năm còn lại; 9 bị giới hạn, không phải chi phí không hợp lệ.

Kiểm soát: `45 + 24 + 51 = 120`. Không tính `45 + 16 + 24 + 51`; khoản 16 đã nằm trong tổng lũy kế 24. Không áp mức khấu trừ 5 thêm một lần lên chứng từ bổ sung của cùng M1.

Các hồ sơ MED có thể được tiếp tục xử lý sau 28/06 theo giả định bảo lưu. Điều đó không có nghĩa phát sinh một đợt điều trị mới sau mốc kết thúc cũng được bảo hiểm. Tư cách người nhận khoản còn tồn cần xác minh, không sao chép người thụ hưởng tử vong vào mọi lệnh chi.

### 7.6. Ba quyết định thiết kế và lý do

1. **Tách quỹ E17 khỏi quỹ MED năm.** Tai nạn và y tế có cơ sở, phạm vi và chu kỳ giới hạn khác nhau; dùng một số dư chung sẽ làm chi y tế giảm sai quyền lợi tử vong tai nạn.
2. **Lưu tổng lũy kế và phần tăng kỳ này.** Tổng cho biết quyền lợi đúng của sự kiện; phần tăng cho biết nghĩa vụ mới cần xử lý. Lưu chỉ một trong hai dễ trả lại toàn bộ hoặc mất khả năng tái hiện quyết định.
3. **Ghi mốc kết thúc và lý do theo từng quyền lợi.** ADV kết thúc khi chấp thuận, còn các sự kiện tai nạn và tử vong có mốc riêng trong giả định; một cờ “hợp đồng đã đóng” không đủ bảo vệ hồ sơ phát sinh trước mốc kết thúc.

## 8. Ba biến thể độc lập để tránh học thuộc một kết quả

Các biến thể sau **không cộng dồn** vào P-HL01 và không được dùng thay quy tắc của tình huống chính.

### 8.1. Biến thể A: bệnh nặng là quyền lợi cộng thêm

Hợp đồng độc lập P-A có tử vong cơ sở 1.000 và quyền lợi bệnh nặng 200 được điều khoản ghi rõ là cộng thêm, không ứng trước. Bệnh nặng được chi 200; tử vong sau đó nếu đủ điều kiện vẫn có cơ sở 1.000, trước các điều chỉnh khác nếu có.

Kết luận phân tích: không được tái sử dụng cạnh ADV → LIFE của P-HL01 chỉ vì cùng tên thương mại “bệnh nặng”. Cần chỉ ra điều khoản cho phép cộng thêm và kiểm thử LIFE không giảm sau quyết định bệnh nặng.

### 8.2. Biến thể B: quyền lợi cuối cùng đóng một sản phẩm bổ trợ

P-B có sản phẩm chính LIFE và bổ trợ ACC. Điều khoản giả định ghi ACC kết thúc khi quyền lợi thương tật toàn bộ vĩnh viễn của ACC được chấp thuận; LIFE không bị giảm hoặc kết thúc bởi khoản này.

Kết quả: đổi trạng thái đúng sản phẩm bổ trợ ACC, không đóng LIFE. Cũng phải đánh giá các yêu cầu ACC đã phát sinh trước mốc đó theo điều khoản, thay vì từ chối chỉ vì trạng thái hiện tại của ACC đã kết thúc.

### 8.3. Biến thể C: chọn mức cao nhất thay vì cộng các nhãn sự kiện

P-C quy định cùng một tai nạn, nếu đồng thời đủ nhiều loại tử vong thì chỉ trả một loại có tỷ lệ cao nhất; cơ sở là 100, các tỷ lệ đủ điều kiện lần lượt 100% và 200%. Kết quả theo giả định là 200, không phải 300.

Đây là quan hệ giữa các phương án trong cùng một cơ chế, khác với LIFE và ACC-DEATH được cộng trong P-HL01. Phải phân biệt “hai quyền lợi độc lập” với “hai nhãn phân loại cho cùng quyền lợi”; nếu không, hệ thống cộng nhầm dù mỗi nhánh riêng đều tính đúng.

## 9. Bộ dữ liệu và yêu cầu nghiệp vụ tối thiểu

### 9.1. Các bản ghi phải liên kết được

| Nhóm | Trường nghiệp vụ tối thiểu |
|---|---|
| Hợp đồng | Mã hợp đồng, bên mua, người được bảo hiểm, phiên bản và khoảng hiệu lực |
| Quyền lợi | Mã sản phẩm, mã quyền lợi, người được bảo hiểm, số tiền/cơ sở, trạng thái, mốc kết thúc, lý do |
| Sự kiện | Mã sự kiện, loại, ngày sự kiện theo định nghĩa, tai nạn/bệnh gốc liên quan, chứng cứ xác nhận |
| Hồ sơ | Mã yêu cầu, quyền lợi yêu cầu, hồ sơ gốc/bổ sung, phiên đánh giá, tình trạng trùng cần rà soát |
| Quyết định | Mã quyết định, căn cứ điều khoản, tổng lũy kế, phần tăng/giảm, người duyệt và thời điểm |
| Tác động liên đới | Mã tác động, quyết định nguồn, quyền lợi/quỹ đích, số trước/sau, mốc hiệu lực, trạng thái áp dụng |
| Quỹ giới hạn | Loại giới hạn, khóa phạm vi, kỳ, số đã ghi nhận, giữ chỗ, khả dụng và lịch sử biến động |
| Thanh toán | Nghĩa vụ nguồn, người có quyền nhận, lệnh chi, lần thử, tiền thành công ròng, trả lại/hoàn trả |

Không bắt buộc dùng đúng tên trường hay cấu trúc bảng kỹ thuật trên. Điều bắt buộc là tái hiện được quyền lợi trước và sau quyết định, đúng người, đúng phạm vi, không nhầm một sự kiện với một hồ sơ.

### 9.2. Quy tắc đầu ra phải đủ để vận hành

Mỗi kết quả xét quyền lợi nên phân biệt:

- Số tiền khách hàng yêu cầu và số quyền lợi đủ điều kiện trước giới hạn.
- Phần bị loại do không thuộc phạm vi hoặc thiếu điều kiện, với căn cứ riêng.
- Khấu trừ/đồng chi trả nếu quyền lợi có áp dụng.
- Phần giảm do quyền lợi trước hoặc giới hạn dùng chung, chỉ rõ quyết định nguồn.
- Tổng nghĩa vụ sau đánh giá và phần thay đổi so với lần trước.
- Người có quyền nhận và tình trạng xác minh khoản chi.
- Các quyền lợi bị giảm, hết hạn mức, kết thúc hoặc không bị ảnh hưởng.

Giải thích “chỉ được trả 210 vì đã thanh toán 90” chưa đủ nếu 30 trong 90 chưa chuyển thành công. Với P-HL01, phải nói rõ 90 là nghĩa vụ ACC-INJ đã được chấp thuận; trong đó 30 còn chờ thanh toán. Dùng đúng từ giúp người nhận không hiểu rằng doanh nghiệp đã chuyển số tiền chưa đến tài khoản.

### 9.3. Mẫu thông báo kết quả trong tình huống giả định

> Theo quyết định của hồ sơ E17, tổng quyền lợi thương tật được chấp thuận là 90, gồm 60 đã chuyển thành công và 30 đang xử lý thanh toán lại. Giới hạn tai nạn E17 là 300; quyền lợi tử vong tai nạn còn được chấp thuận là 210. Quyền lợi tử vong LIFE là 800 sau khoản ADV 200 đã được chấp thuận trước đó; MED được xét theo giới hạn riêng.

Đây là mẫu giải thích nghiệp vụ, không phải mẫu thư sử dụng trực tiếp cho khách hàng. Trước khi gửi thực tế phải xác nhận người nhận được phép biết các chi tiết liên quan và người có quyền nhận từng khoản tiền, đặc biệt khi các khoản có người nhận khác nhau.

## 10. Kiểm thử chấp nhận theo rủi ro liên đới

| Mã | Dữ kiện và thao tác | Kết quả phải kiểm chứng |
|---|---|---|
| AT01 | ADV 200 được chấp thuận hợp lệ | LIFE từ 1.000 xuống 800; ADV kết thúc đúng mốc; ACC/MED không đổi |
| AT02 | Gửi lại cùng quyết định ADV | Không tạo nghĩa vụ hoặc tác động giảm lần hai |
| AT03 | Lệnh chi ADV bị trả lại | Trạng thái thanh toán đổi; không tự tăng LIFE hoặc mở ADV |
| AT04 | Tai nạn V1 được giải quyết khi V2 hiện hành | Dùng căn cứ V1 đã chọn, không tự nâng giới hạn lên V2 |
| AT05 | Bổ sung ACC-INJ tổng 60 → 90 | Chỉ tăng nghĩa vụ 30; quỹ E17 ghi tổng 90 |
| AT06 | Cùng E17 có ACC-DEATH sau tổng ACC-INJ 90 | ACC-DEATH 210; không trừ 90 hai lần |
| AT07 | Tai nạn E18 độc lập, có giới hạn mỗi tai nạn | Không lấy bộ đếm E17 dùng cho E18; vẫn xét các giới hạn khác nếu có |
| AT08 | Hai hồ sơ tranh cùng số dư 50 | Không duyệt tổng vượt 50; giữ chỗ và quy tắc phân bổ có dấu vết |
| AT09 | Chuyển giữ chỗ 30 thành chấp thuận 30 | Tổng phân bổ không tăng thành 60 |
| AT10 | MED bổ sung M1 lũy kế 35 | Tổng 24, phần tăng 8; không trừ khấu trừ lần hai |
| AT11 | Trạng thái hiện tại đã kết thúc, sự kiện trước mốc | Tiếp tục xét căn cứ bảo lưu, không từ chối chỉ vì trạng thái hiện tại |
| AT12 | Sự kiện mới sau mốc kết thúc | Không coi là hồ sơ cũ chỉ vì dùng lại mã yêu cầu |
| AT13 | Bên mua thay đổi tài khoản nhận tiền | Không tự chuyển khoản tử vong từ người thụ hưởng sang bên mua |
| AT14 | Lỗi sau ghi quyết định nhưng trước ghi tác động | Có ngoại lệ và khôi phục cùng mã; không tạo nghĩa vụ hoặc lệnh chi trùng |
| AT15 | Điều chỉnh giảm quyết định đã tác động hồ sơ khác | Có phân tích phụ thuộc, thẩm quyền và lịch sử; không xóa bút toán cũ |
| AT16 | Cùng hợp đồng nhưng khác người được bảo hiểm | Không giảm nhầm quyền lợi hoặc quỹ của người còn lại |

Ngoài ca đúng thông thường, cần thử số bằng đúng giới hạn, phần vượt nhỏ nhất, số dư bằng 0, sự kiện sát mốc đổi phiên bản và hồ sơ đến không theo thứ tự thời gian. Kiểm tra cả kết quả tài chính lẫn trạng thái quyền lợi và nội dung giải thích.

## 11. Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả nghiệp vụ | Cách phòng tránh |
|---|---|---|
| Chỉ đọc bảng quyền lợi, bỏ phần ghi chú | Trả cộng các quyền lợi vốn loại trừ nhau | Truy vết điều khoản quan hệ và định nghĩa trước khi chốt công thức |
| Gọi mọi quyền lợi bệnh nặng là ứng trước | Giảm sai quyền lợi tử vong | Phân loại quan hệ theo từng sản phẩm, không theo tên quyền lợi |
| Dùng phiên bản hiện tại khi giải quyết | Dùng sai hạn mức hoặc mốc kết thúc | Lưu phiên bản tại sự kiện và lý do áp dụng |
| Đồng nhất ngày tai nạn với ngày đủ định nghĩa thương tật | Chọn sai điều kiện, tuổi hoặc hiệu lực | Mỗi quyền lợi có loại ngày sự kiện và bằng chứng tương ứng |
| Trừ khoản ứng trước ở cả hợp đồng và bộ máy hồ sơ | Chi thiếu gấp đôi khoản ứng trước | Xác định đầu vào gộp/ròng; đánh dấu tác động đã áp dụng |
| Hoàn lại hạn mức khi ngân hàng chuyển lỗi | Vượt cam kết do nghĩa vụ cũ vẫn còn | Tách quỹ quyền lợi với sổ tiền và quy tắc đảo quyết định |
| Bổ sung được coi là hồ sơ mới hoàn toàn | Trả lại cả phần đã chấp thuận trước | Tính tổng lũy kế và chỉ ghi phần thay đổi |
| Cùng tai nạn đồng nghĩa yêu cầu trùng | Từ chối sai quyền lợi độc lập | Tách sự kiện, quyền lợi và đối tượng yêu cầu |
| Một số dư dùng cho mọi người trong hợp đồng | Người này làm giảm sai quyền lợi người khác | Khóa quỹ có mã người và phạm vi theo điều khoản |
| Chỉ khóa theo mã hồ sơ | Hai hồ sơ cùng hạn mức vượt quỹ | Kiểm soát tại khóa giới hạn dùng chung |
| Chấm dứt một bổ trợ thành đóng cả hợp đồng | Mất sai quyền lợi còn độc lập | Tác động ở đúng cấp và kiểm thử các cạnh không ảnh hưởng |
| Xóa mọi hồ sơ chờ khi hợp đồng kết thúc | Mất dấu trách nhiệm trước mốc kết thúc | Giữ sự kiện, bảo lưu và luồng xử lý nghĩa vụ cũ |
| Sửa đè quyết định cũ khi có chứng cứ mới | Không giải thích được khoản đã trả hoặc thay đổi | Ghi phiên điều chỉnh và bút toán tham chiếu thay vì xóa lịch sử |
| Sao chép người thụ hưởng cho mọi khoản chi | Chi sai người, lộ dữ liệu của người khác | Kiểm tra tư cách nhận từng quyền lợi và từng thời điểm |

## 12. Bài thực hành

Mỗi bài dưới đây là một tình huống **độc lập**, không lấy số dư của bài khác. Mọi quy tắc đều là giả định đã cho để luyện phân tích.

### Bài 1. Khoản ứng trước và lệnh chuyển lỗi

Hợp đồng có LIFE 800. Quyền lợi EARLY 150 được chấp thuận ngày 12/08; điều khoản giả định quy định EARLY giảm LIFE tại ngày chấp thuận và chỉ được hưởng một lần. Ngày 13/08 ngân hàng trả lại lệnh 150. Ngày 20/08 người được bảo hiểm tử vong, không có điều chỉnh khác.

Hãy xác định cơ sở LIFE, nghĩa vụ EARLY còn tồn, trạng thái EARLY và hai kiểm soát để không chi trùng. Có được mặc định trả cả hai khoản cho cùng một người không?

<details>
<summary>Đáp án và diễn giải</summary>

LIFE còn `800 - 150 = 650`. Nghĩa vụ EARLY 150 vẫn tồn nếu quyết định không bị điều chỉnh hợp lệ; EARLY đã kết thúc theo mốc chấp thuận, không mở lại vì lỗi ngân hàng. Nếu LIFE đủ điều kiện thì tổng nghĩa vụ của hai nhóm là 800, nhưng không được mô tả 800 đã chuyển thành công.

Kiểm soát thứ nhất: phát lại thanh toán liên kết nghĩa vụ EARLY cũ, không tạo quyết định hưởng mới. Kiểm soát thứ hai: tác động giảm LIFE có mã duy nhất, gửi lại thông điệp không trừ lần hai. Tư cách nhận EARLY chưa trả và tư cách nhận LIFE phải xác minh riêng; không mặc định cùng người, đặc biệt khi sự kiện tử vong xảy ra giữa hai lần thanh toán.

</details>

### Bài 2. Bổ sung thương tật trước quyết định tử vong

Giới hạn cùng tai nạn E9 là 500. Nghĩa vụ thương tật đã ghi nhận 120. Chứng cứ mới đưa tổng thương tật đúng lên 170, được chấp thuận bổ sung trước khi duyệt tử vong. Quyền lợi tử vong theo giả định là 500 trừ nghĩa vụ thương tật cùng tai nạn. Có 20 trong khoản thương tật chưa chuyển thành công.

Tính phần tăng thương tật, quyền lợi tử vong còn lại và tổng nghĩa vụ của E9. Vì sao lấy 500 trừ tiền đã chuyển là sai trong giả định này?

<details>
<summary>Đáp án và diễn giải</summary>

Phần tăng là `170 - 120 = 50`; tổng thương tật 170, không phải 290. Tử vong còn `500 - 170 = 330`; tổng nghĩa vụ E9 là 500. Khoản chưa chuyển 20 nằm trong nghĩa vụ 170, không mở thêm hạn mức.

Lấy tiền đã chuyển 150 để trừ sẽ cho tử vong 350, trong khi doanh nghiệp còn nợ thương tật 20. Tổng nghĩa vụ lúc đó thành 520 và vượt giới hạn. Kết luận phụ thuộc quy tắc giả định dùng nghĩa vụ được chấp thuận; sản phẩm dùng khái niệm khác phải được phân tích theo điều khoản của nó.

</details>

### Bài 3. Hai hồ sơ tranh số dư năm

Một quỹ năm còn 50 sau mọi nghĩa vụ đã ghi nhận và chưa có giữ chỗ. Hồ sơ A đủ điều kiện 40; B đủ điều kiện 30. Quy trình giả định đã được phê duyệt là phân bổ A trước, B sau. Hai cán bộ cùng mở màn hình khi số dư hiển thị 50.

Hãy nêu số được phân bổ cho A/B, cách chuyển giữ chỗ và tình huống phải đánh giá lại nếu A rút hồ sơ trước khi chấp thuận cuối.

<details>
<summary>Đáp án và diễn giải</summary>

A được phân bổ 40, B tối đa 10; phần B bị giới hạn là 20. Phải giữ chỗ hoặc xác nhận phân bổ theo cùng khóa quỹ, kiểm tra lại ở bước duyệt cuối. Không để mỗi màn hình dùng độc lập ảnh chụp số dư 50.

Khi A được chấp thuận, chuyển 40 từ giữ chỗ sang đã ghi nhận; tổng sử dụng vẫn 40. Nếu A rút trước quyết định cuối theo giả định, giải phóng giữ chỗ 40 có lý do rồi đánh giá lại B theo quy trình: B có thể được 30 nếu vẫn đủ điều kiện và không có nghĩa vụ khác. Không tự sửa quyết định B đã ban hành nếu chưa qua luồng điều chỉnh và thông báo tương ứng.

</details>

### Bài 4. Hợp đồng kết thúc nhưng hồ sơ đến sau

V1 bảo hiểm đến mốc 30/09, V2 cho hợp đồng khác không liên quan có giới hạn cao hơn. Một đợt điều trị phát sinh 20/09 và thuộc điều kiện bảo lưu của V1. Hồ sơ đến 10/10, trong thời hạn nộp theo giả định. Đợt mới thứ hai phát sinh 05/10 sau mốc kết thúc và không có điều khoản mở rộng.

Hãy xác định cách xét hai đợt và ba dữ kiện cần giữ để giải thích kết quả.

<details>
<summary>Đáp án và diễn giải</summary>

Đợt 20/09 tiếp tục được xét theo V1, điều kiện bảo lưu và các giới hạn thực còn của V1; không từ chối chỉ vì hiện tại đã kết thúc. Đợt 05/10 không được gộp vào đợt cũ để né mốc kết thúc; phải đánh giá theo điều kiện thực tế đã cho, không có căn cứ mở rộng ở bài này.

Cần giữ ngày sự kiện/đợt điều trị và chứng cứ; phiên bản V1 cùng khoảng hiệu lực, điều khoản bảo lưu; lịch sử hạn mức đã sử dụng và quyết định. V2 của hợp đồng khác hoàn toàn không phải căn cứ nâng quyền lợi. Kết luận chưa thay cho các kiểm tra loại trừ, chứng từ và tư cách người nhận còn cần thiết.

</details>

### Bài 5. Sửa yêu cầu liên đới sai phạm vi

Một bản đặc tả ghi: “Khi nhận thông báo đã chi thương tật, trừ số tiền đó khỏi mọi quyền lợi còn lại của hợp đồng và đóng hợp đồng nếu tổng đã trả bằng số tiền bảo hiểm”. Tài liệu sản phẩm giả định chỉ quy định thương tật tai nạn và tử vong tai nạn cùng giới hạn 300 cho **cùng người và cùng tai nạn**; LIFE và MED độc lập.

Hãy viết lại yêu cầu nghiệp vụ đủ kiểm chứng và nêu bốn trường hợp không được tác động.

<details>
<summary>Đáp án và diễn giải</summary>

Yêu cầu nên xác định rằng sau quyết định ACC-INJ hợp lệ, hệ thống ghi nhận một lần tác động lên quỹ ACC của đúng người và tai nạn, theo mốc ghi nhận đã được điều khoản/quy trình xác định. Khi tính ACC-DEATH cùng phạm vi, trừ đúng nghĩa vụ ACC-INJ thuộc diện khấu trừ và không trừ thêm lần nữa qua một bộ đếm khác. Đóng quyền lợi nào chỉ khi có điều khoản chấm dứt tương ứng; không suy ra đóng hợp đồng từ một phép cộng tiền.

Bốn trường hợp không tác động: LIFE độc lập; MED độc lập; quyền lợi của người khác cùng hợp đồng; quỹ của tai nạn khác nếu sản phẩm chỉ giới hạn mỗi tai nạn và không có giới hạn chung khác. Cần bổ sung ca gửi lại quyết định, bổ sung hồ sơ và lỗi chuyển tiền, vì “đã chi” trong câu gốc chưa rõ là chấp thuận hay chuyển thành công.

</details>

## 13. Câu hỏi tự kiểm tra

1. Quyền lợi có số dư 0 có luôn đồng nghĩa chấm dứt vĩnh viễn không?
2. Vì sao trạng thái “đã thanh toán” không đủ làm đầu vào duy nhất cho giảm quyền lợi?
3. Hai hồ sơ cùng một tai nạn có phải luôn trùng nhau không?
4. Khi nào cần phân biệt cơ sở quyền lợi gộp và cơ sở đã giảm?
5. Vì sao ngày đủ định nghĩa thương tật có thể quan trọng hơn ngày nộp hồ sơ?
6. Bổ sung đưa tổng quyền lợi từ 60 lên 90 thì nghĩa vụ mới luôn là 90 không?
7. Tại sao không được lấy quyền lợi độc lập của người thụ hưởng để tự thu hồi khoản trả thừa cho người khác?
8. Cần gì ngoài kết quả số để nghiệm thu thay đổi quyền lợi liên đới?

<details>
<summary>Gợi ý trả lời</summary>

1. Không. Có thể hết quỹ năm, hết quỹ suốt thời hạn hoặc đang giữ chỗ; trạng thái và khả năng tái lập phụ thuộc điều khoản.
2. Cần biết tác động phát sinh tại sự kiện, chấp thuận hay thực trả. Một quyết định còn hiệu lực có thể tạo nghĩa vụ dù lệnh chi thất bại; trạng thái tiền không thay thế trạng thái quyền lợi.
3. Không. Cùng tai nạn có thể có nhiều quyền lợi hợp lệ và hồ sơ bổ sung. Phải đối chiếu người, quyền lợi, chứng từ và phần quyền lợi đã ghi nhận.
4. Trước mọi phép trừ khoản ứng trước hoặc khoản đã chi có liên đới. Đầu vào đã ròng mà tiếp tục trừ sẽ làm chi thiếu.
5. Vì đó có thể là ngày sự kiện theo định nghĩa và mốc kết thúc theo sản phẩm; nó ảnh hưởng phiên bản, hiệu lực và quyền lợi liên quan. Không áp mặc định cho mọi sản phẩm.
6. Không. Nếu 60 đã được ghi nhận hợp lệ và không có thay đổi khác, tăng nghĩa vụ là 30; số tiền cần chuyển còn tùy tiền đã thực chuyển ròng.
7. Hai quyền nhận tiền và cơ sở nghĩa vụ khác nhau. Điều chỉnh, bù trừ hoặc thu hồi cần căn cứ và thẩm quyền, không được tự cấn trừ chỉ để cân sổ.
8. Cần trạng thái trước/sau, mốc hiệu lực, phiên bản áp dụng, phạm vi người/quỹ, tính một lần của tác động, người nhận, giải thích kết quả và dấu vết ngoại lệ/điều chỉnh.

</details>

## 14. Checklist nghiệm thu

- [ ] Đã chỉ ra điều khoản và phiên bản làm căn cứ cho từng quan hệ quyền lợi.
- [ ] Đã phân biệt khoản cộng thêm, khoản ứng trước, mức cao nhất và hạn mức chung.
- [ ] Đã xác định quyền lợi nguồn, đích và chiều tác động.
- [ ] Đã xác định bên mua, người được bảo hiểm và người nhận từng khoản chi.
- [ ] Đã xác định sự kiện theo đúng định nghĩa của từng quyền lợi.
- [ ] Đã dùng phiên bản có hiệu lực tại ngày sự kiện và kiểm tra chuyển tiếp nếu có.
- [ ] Đã tách ngày chấp thuận, ngày hiệu lực tác động và ngày chuyển tiền.
- [ ] Đã ghi rõ mốc chấm dứt và cách xử lý sự kiện đúng ranh giới thời gian.
- [ ] Đã tách trạng thái kết thúc khỏi khả năng xét trách nhiệm phát sinh trước đó.
- [ ] Đã xác định đầu vào tính toán là gộp hay đã giảm để tránh trừ hai lần.
- [ ] Đã xác định khóa, chu kỳ và các giới hạn lồng nhau.
- [ ] Đã xác định thứ tự khấu trừ, đồng chi trả và áp giới hạn nếu có.
- [ ] Đã tính hồ sơ bổ sung theo lũy kế và phần thay đổi.
- [ ] Đã phân biệt yêu cầu trùng với nhiều quyền lợi hợp lệ cùng sự kiện.
- [ ] Đã có giữ chỗ và kiểm tra lại số dư khi nhiều hồ sơ cùng dùng một quỹ.
- [ ] Đã chống áp dụng lặp cho cả nghĩa vụ, tác động quyền lợi và lệnh chi.
- [ ] Đã tách lỗi chuyển tiền khỏi điều chỉnh quyết định hưởng.
- [ ] Đã có luồng điều chỉnh ảnh hưởng hồ sơ khác mà không xóa lịch sử.
- [ ] Đã kiểm thử các quyền lợi, người và quỹ không được phép bị ảnh hưởng.
- [ ] Đã có giải thích số trước/sau, người nhận thông báo phù hợp và đối soát ba sổ.

**Kết luận:** Khi một quyền lợi tác động quyền lợi khác, đầu ra đúng không chỉ là một con số chi trả. Đó là một quyết định có căn cứ, cập nhật đúng phạm vi vào đúng thời điểm, bảo toàn các trách nhiệm không bị chấm dứt, và giải thích được chênh lệch giữa quyền lợi còn lại, nghĩa vụ đã chấp thuận và tiền đã chuyển.

## 15. Tài liệu tham khảo

Các nguồn chính thức dưới đây được đọc để đối chiếu vào ngày **17/12/2026**. Mốc này là ngày kiểm tra tài liệu tham khảo, không phải xác nhận rằng mọi hợp đồng đang hiệu lực dùng cùng phiên bản.

1. [Cổng thông tin Chính phủ: Luật Kinh doanh bảo hiểm hợp nhất, 31/VBHN-VPQH năm 2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Đối chiếu vai trò tại Điều 4 và nội dung/bằng chứng hợp đồng tại Điều 17–18; bài không sử dụng luật để tự đặt công thức trừ quyền lợi cho một sản phẩm.
2. [Sun Life Việt Nam: Quy tắc và Điều khoản SUN–Khí Chất ngày 25/02/2025](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-va-dieu-khoan-SUN-KhiChat_25%20Feb%202025.pdf). Đối chiếu mốc chấp thuận chi trả thương tật toàn bộ vĩnh viễn tại mục 1.2.2 và quy định chấm dứt liên quan; không suy rộng sang quyền lợi của sản phẩm khác.
3. [Sun Life Việt Nam: Quy tắc và Điều khoản SUN–Vững Bước, điều chỉnh 22/04/2026](https://www.sunlife.com.vn/content/dam/sunlife/regional/vietnam/documents/quy-tac-va-dieu-khoan-sun-vung-buoc-22042026.pdf). Đối chiếu cơ chế chọn tỷ lệ cao nhất và mốc kết thúc tại mục 1.2–1.3; không sao chép cơ chế này thành giới hạn giả định 300 của bài tập.
