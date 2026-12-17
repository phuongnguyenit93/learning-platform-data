# Nhận diện khác biệt nghiệp vụ giữa hàng vật lý và hàng số

> Trọng tâm bài học là xác định cửa hàng đang cam kết giao một vật phẩm, cấp một quyền sử dụng hay thực hiện cả hai trên từng dòng đơn hàng. Nguyên tắc cốt lõi là tách tiền, giữ chỗ, giao hàng và quyền truy cập: thu tiền thành công không tự chứng minh rằng khách đã nhận đủ thứ họ mua.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại một dòng hàng theo đối tượng được bán và bằng chứng hoàn tất cam kết với khách.
- Xác định khi nào cần giữ tồn kho vật lý, giữ mã kích hoạt hoặc giữ suất sử dụng hữu hạn.
- Thiết kế cách tính giá, phân bổ ưu đãi và hoàn tiền cho giỏ hàng trộn hàng vật lý với hàng số.
- Viết tiêu chí nghiệm thu cho giao hàng một phần, cấp quyền thất bại, mua đơn vị cuối và gửi lại yêu cầu.

## 1. Phân loại theo cam kết, không chỉ theo cách quảng cáo

**Hàng vật lý** có một vật phẩm cần được giao hoặc bàn giao cho khách. Ví dụ: tai nghe, sách in, thẻ quà tặng có vật mang tin. Nghiệp vụ thường phải quản lý số lượng có thể bán, vị trí hàng, lấy hàng, đóng gói, vận chuyển, giao nhận và hàng trả về.

**Hàng số** được đáp ứng bằng nội dung, mã hoặc quyền sử dụng được cung cấp điện tử. Ví dụ: tệp sách điện tử, giấy phép phần mềm, quyền tham gia khóa học hoặc mã kích hoạt. Nghiệp vụ phải xác định người được hưởng quyền, phạm vi sử dụng, điều kiện kích hoạt, thời hạn và bằng chứng cấp quyền thành công.

Hai định nghĩa này không tạo thành một bộ quy tắc hoàn tiền chung. Chính sách sử dụng, điều kiện đổi trả và nghĩa vụ pháp lý phụ thuộc sản phẩm, thị trường và hợp đồng cụ thể. Bài học dùng các chính sách giả định được công bố rõ trong ví dụ, không coi chúng là quy định pháp luật.

| Sản phẩm chào bán | Cam kết phải phân tích | Sai lầm khi phân loại vội |
| --- | --- | --- |
| Sách in | Giao đúng cuốn, phiên bản, số lượng và địa chỉ | Cho rằng gửi mã vận đơn là đã hoàn thành giao hàng |
| Sách điện tử | Cấp quyền tải hoặc đọc đúng nội dung cho đúng người | Cho rằng gửi email là khách chắc chắn truy cập được |
| Thẻ chứa mã phần mềm giao qua bưu điện | Giao vật mang tin và xác định điều kiện sử dụng mã | Chỉ xử lý kiện hàng, bỏ quên mã đã dùng khi trả thẻ |
| Khóa học trực tuyến giới hạn 20 học viên | Cấp một suất học cho người được chỉ định trong thời gian quy định | Cho rằng hàng số luôn có số lượng vô hạn |
| Bộ thiết bị kèm bản quyền phần mềm | Giao thiết bị và cấp quyền phần mềm có quan hệ ràng buộc | Coi cả bộ chỉ có một trạng thái “đã giao” |

Cách phân tích đáng tin cậy là hỏi: **khách mua quyền lợi gì, hệ thống phải tạo ra bằng chứng nào và điều gì còn thiếu nếu một bước thất bại?** Một món hàng có thể đồng thời có thành phần vật lý và thành phần số. Khi đó, không ép nó vào một nhãn duy nhất rồi dùng nhãn đó để suy mọi nghiệp vụ còn lại.

## 2. Khác biệt xuyên suốt hành trình mua hàng

| Điểm nghiệp vụ | Hàng vật lý | Hàng số | Điều BA cần chốt |
| --- | --- | --- | --- |
| Danh mục | Biến thể kích thước, màu, trọng lượng, điều kiện bảo quản | Phiên bản, định dạng, hệ điều hành, phạm vi giấy phép, thời hạn quyền | Thuộc tính nào ảnh hưởng quyền mua và khả năng đáp ứng |
| Giá phải trả | Giá sản phẩm và các khoản được công bố như vận chuyển | Giá quyền hoặc nội dung; không tự phát sinh phí giao kiện hàng | Đơn giá áp dụng theo sản phẩm, thiết bị, tài khoản hay số suất |
| Ưu đãi | Có thể giới hạn theo nhóm hàng, tuyến giao hoặc số lượng | Có thể giới hạn theo giấy phép, người dùng mới hoặc loại quyền | Dòng nào đủ điều kiện, mức giảm phân bổ và giá trị được hoàn |
| Giữ chỗ | Giữ số lượng tại kho hoặc nguồn cung xác định | Không cần giữ bản sao vô hạn, nhưng có thể cần giữ mã hoặc suất hữu hạn | Tài nguyên nào khan hiếm; thời điểm giữ, hết hạn và nhả |
| Thực hiện đơn | Lấy hàng, đóng gói, giao hãng vận chuyển, nhận bằng chứng giao | Tạo quyền, cấp mã, mở truy cập hoặc cung cấp liên kết tải | Bằng chứng hoàn tất và cách phát hiện đáp ứng thất bại |
| Sau bán | Hủy, đổi hàng, nhận hàng trả, kiểm định và nhập kho phù hợp | Hủy quyền, thu hồi quyền nếu được phép, kiểm tra sử dụng hoặc cấp lại | Điều kiện chấp nhận, tác động quyền và giới hạn số tiền hoàn |
| Gian lận và sai sót | Sai địa chỉ, thiếu kiện, giao nhầm, khai báo mất hàng | Chia sẻ mã, gửi nhầm người, cấp trùng, tải nội dung rồi tranh chấp | Bằng chứng nghiệp vụ cần lưu, quyền xử lý và luồng ngoại lệ |

Một cửa hàng có thể dùng cùng trang thanh toán cho cả hai loại nhưng không có nghĩa là mọi dòng đi qua cùng một quy trình giao hàng. Việc bắt khách mua tệp tải xuống nhập địa chỉ giao kiện có thể là yêu cầu thừa; ngược lại, bỏ địa chỉ khi giỏ có một món vật lý làm đơn không thể giao. Các dữ liệu về địa chỉ thanh toán hoặc phục vụ nghĩa vụ tại từng thị trường phải được đánh giá riêng, không đánh đồng với địa chỉ vận chuyển.

### 2.1. Hàng số không đồng nghĩa với thuê bao

“Vật lý hay số” mô tả đối tượng được đáp ứng; “mua một lần hay định kỳ” mô tả cơ chế thương mại. Phần mềm có thể bán quyền một lần, nội dung có thể bán theo tháng, còn một hộp sản phẩm vật lý cũng có thể được giao định kỳ. Khi phân tích, ghi riêng:

- Đối tượng được giao hoặc quyền được cấp.
- Cơ sở tính số lượng và giá.
- Thời hạn quyền hoặc lịch giao.
- Điều kiện gia hạn, hủy và kết thúc cam kết.

Không suy ra quyền vĩnh viễn chỉ từ câu “đã thanh toán”, cũng không suy ra được phép chia sẻ cho nhiều người chỉ vì khách nhận một tệp.

## 3. Xác định đơn vị bán và tài nguyên cần giữ

### 3.1. Đơn vị bán quyết định số lượng có ý nghĩa gì

Một dòng “số lượng 2” có thể là hai chiếc tai nghe, hai mã độc lập hoặc hai chỗ trong một khóa học. Nếu bán gói cho năm người dùng, “số lượng 1” có thể đại diện cho một gói năm quyền, không phải một người. Hệ thống phải giữ mối liên hệ giữa đơn vị bán, lượng tài nguyên bị chiếm và số quyền phải cấp.

Ví dụ, một đơn mua hai gói, mỗi gói ba giấy phép, có số lượng bán là 2 nhưng nghĩa vụ cấp là 6 giấy phép. Hoàn một gói phải chỉ ra ba quyền nào bị ảnh hưởng; không thể chỉ trừ một khỏi bộ đếm quyền.

### 3.2. Phân biệt khả năng sao chép và khả năng bán

Tệp có thể được sao chép không làm mất bản gốc, nhưng quyền bán vẫn có thể bị giới hạn. Một khóa có giảng viên hỗ trợ, một đợt thi trực tuyến hoặc một kho mã mua từ nhà cung cấp đều có sức chứa hữu hạn. Hàng số vì vậy có thể thuộc một trong các trường hợp:

| Loại đáp ứng | Tài nguyên hữu hạn | Quy tắc giữ chỗ cần có |
| --- | --- | --- |
| Tệp do cửa hàng cung cấp, không giới hạn số người mua theo chính sách | Không có số bản sao hữu hạn để giữ | Không trừ “tồn kho tệp” giả; kiểm tra quyền mua và khả năng cung cấp |
| Kho mã kích hoạt có sẵn | Mã chưa được phân bổ | Mỗi mã chỉ giữ hoặc cấp cho một cam kết hợp lệ |
| Khóa học giới hạn học viên | Suất trong đợt học | Giữ suất trong thời gian thanh toán; chống vượt sức chứa |
| Thiết bị kèm phần mềm | Vật phẩm và có thể cả mã hoặc suất | Kiểm tra đồng thời điều kiện của từng thành phần |

Đối với tài nguyên hữu hạn, BA cần chốt rõ thời điểm giảm số có thể bán, thời hạn giữ, sự kiện nhả và cách xử lý thanh toán đến sau khi hết giữ chỗ. Không dùng một con số “tồn kho” duy nhất để thay cho cả hàng thật, mã và quyền đã cấp.

### 3.3. Hai khách cùng mua đơn vị cuối

Giả sử chỉ còn một tai nghe hoặc một suất học. Hai khách có thể cùng nhìn thấy còn hàng trước khi đặt. Quy tắc nghiệm thu phải bảo vệ tại điểm cam kết giữ chỗ, không chỉ tại màn hình hiển thị:

- Nếu cả hai yêu cầu tranh cùng tài nguyên, tối đa một yêu cầu được xác nhận giữ thành công.
- Yêu cầu còn lại nhận kết quả không đủ tài nguyên hoặc lựa chọn thay thế đã được cho phép; không nhận lời hứa chắc chắn rồi âm thầm hủy.
- Khách gửi lại cùng yêu cầu không tạo thêm giữ chỗ, đơn hoặc giấy phép.
- Khi giữ chỗ hết hạn, việc giải phóng phải xảy ra một lần theo nghĩa nghiệp vụ. Thanh toán đến muộn phải đi qua nhánh xác minh lại khả năng đáp ứng, không cấp quyền hoặc hứa giao một cách mù quáng.

## 4. Tách trạng thái tiền, giao hàng và quyền sử dụng

Một trạng thái tổng “thành công” che mất khác biệt quan trọng. Tối thiểu, cần nhìn được bốn chiều:

| Chiều trạng thái | Câu hỏi trả lời | Ví dụ trạng thái nghiệp vụ |
| --- | --- | --- |
| Tiền | Đã được phép thu, đã thu hay đã hoàn bao nhiêu? | Chờ thanh toán, đã thu, hoàn một phần, đã hoàn |
| Tài nguyên | Đã giữ, đã phân bổ hay đã nhả tài nguyên nào? | Chưa giữ, đang giữ, đã phân bổ, đã nhả |
| Thực hiện nghĩa vụ | Dòng hàng đang được đáp ứng đến đâu? | Đang chuẩn bị, đang giao, đã giao; hoặc chờ cấp, cấp lỗi, đã cấp |
| Quyền sử dụng số | Ai có thể sử dụng cái gì, trong bao lâu? | Chưa có quyền, đang hiệu lực, hết hạn, đã thu hồi |

Các tên trên là ví dụ để phân tích, không phải một sơ đồ trạng thái duy nhất áp đặt cho mọi cửa hàng. Điều cần bảo đảm là các câu hỏi khác nhau không bị gộp đến mức mất thông tin.

```mermaid
flowchart TD
    A["Giỏ có dòng vật lý và dòng số"] --> B["Kiểm tra giá và điều kiện ưu đãi từng dòng"]
    B --> C["Giữ hàng hoặc suất hữu hạn"]
    C --> D["Xác nhận kết quả thanh toán"]
    D --> E["Thực hiện dòng vật lý"]
    D --> F["Thực hiện dòng số"]
    E --> G["Theo dõi giao nhận vật phẩm"]
    F --> H["Xác nhận quyền đã được cấp đúng người"]
    G --> I["Tổng hợp phần đã hoàn tất và phần còn thiếu"]
    H --> I
    F --> J["Xử lý cấp quyền lỗi mà không cấp trùng"]
    J --> H
```

Nếu tai nghe đang vận chuyển nhưng khóa học đã mở, đơn ở trạng thái đáp ứng một phần. Hoàn tiền tai nghe không tự động thu hồi khóa học. Nếu quyền khóa học bị cấp lỗi sau khi đã thu đủ tiền, đơn vẫn có nghĩa vụ chưa hoàn tất dù báo cáo thanh toán không có lỗi.

“Email đã gửi” chỉ chứng minh hệ thống đã thực hiện bước thông báo theo bằng chứng hiện có. Nó không tự chứng minh mã còn dùng được, quyền đúng tài khoản hay tài liệu có thể tải. Tương tự, “đã tạo vận đơn” khác với “đã bàn giao” và “đã giao đến khách”.

## 5. Giỏ hàng hỗn hợp: giá, ưu đãi và số tiền được hoàn

### 5.1. Lưu căn cứ tính tiền trên từng dòng

Mỗi dòng cần có dấu vết đủ để giải thích lại giao dịch: sản phẩm và phiên bản đã mua, đơn vị bán, số lượng, đơn giá tại lúc chốt, giảm giá phân bổ, khoản tiền phải trả và các khoản phí liên quan. Với hàng số, bổ sung đối tượng hưởng quyền và phạm vi quyền; với hàng vật lý, bổ sung nghĩa vụ giao nhận thích hợp.

Không lấy giá danh mục hiện tại để tính lại tiền hoàn cho giao dịch cũ. Không lấy tổng giảm giá ở cấp đơn rồi bỏ qua việc phân bổ: khi khách chỉ trả một phần, cửa hàng phải biết phần tiền nào thuộc dòng được trả.

### 5.2. Chốt rõ phạm vi được dùng ưu đãi

Một mã giảm 200.000 đồng cho giỏ không tự nói được mọi thứ cần thiết. Phải xác định:

1. Hàng số có đủ điều kiện không, hay chỉ hàng vật lý?
2. Mức tối thiểu được tính trên nhóm hàng nào và trước hay sau khoản giảm nào?
3. Phân bổ giảm giá theo tỷ lệ giá trị, ưu tiên dòng hay quy tắc khác?
4. Khi hủy một dòng, có thu hồi ưu đãi của dòng còn lại không?
5. Làm tròn và xử lý phần chênh lệch nhỏ ra sao để tổng các dòng bằng tổng đơn?

Nếu chính sách thu hồi ưu đãi khi trả hàng làm thay đổi tiền của dòng khách vẫn giữ, đó là tác động đến quyền lợi cần được công bố và kiểm thử. Không tự thêm quy tắc này chỉ vì một phép tính ở cấp giỏ thuận tiện hơn.

### 5.3. Công thức đối soát cho hoàn một phần

Với một dòng đủ điều kiện hoàn trong chính sách đã chốt:

**Tiền hàng còn có thể hoàn = tiền hàng thực thu của phần được chấp nhận − tiền hàng đã hoàn trước đó cho cùng phần.**

Phí vận chuyển, phí dịch vụ và thuế nếu áp dụng phải có quy tắc riêng. Công thức không quyết định thay điều kiện chấp nhận trả hàng hoặc thu hồi quyền. Cũng không cho phép hoàn vượt thực thu vì một yêu cầu lặp lại, hai nhân viên xử lý đồng thời hay giá bán hiện tại tăng lên.

## 6. Ví dụ hoàn chỉnh: tai nghe kèm quyền khóa học

### 6.1. Bối cảnh và chính sách giả định

Cửa hàng bán trong cùng giỏ:

- Dòng A: một tai nghe, giá 1.200.000 đồng; kho còn đúng một chiếc.
- Dòng B: một suất khóa học trực tuyến, giá 800.000 đồng; đợt học còn đúng một suất. Quyền dành cho tài khoản khách đã xác nhận.
- Ưu đãi: giảm 200.000 đồng, áp dụng cả hai dòng, phân bổ theo tỷ lệ giá trước giảm. Không có mức tối thiểu và không tính lại ưu đãi của dòng còn lại khi một dòng được hoàn.
- Phí giao tai nghe: 30.000 đồng. Dòng số không có phí vận chuyển kiện hàng.
- Các mức giá trên đã là giá người mua phải trả cho ví dụ, không tính thêm thuế hay khoản phí khác.
- Cửa hàng giữ chiếc tai nghe và suất học trong 15 phút. Đơn chỉ được chốt khi giữ được cả hai. Đây là lựa chọn thương mại của ví dụ, không phải quy tắc bắt buộc cho mọi giỏ hỗn hợp.
- Quyền học chỉ được cấp sau khi xác nhận đã thu tiền và chỉ cấp một lần cho một nghĩa vụ hợp lệ.
- Theo chính sách giả định: tai nghe đủ điều kiện trả được hoàn tiền hàng thực trả; phí giao không hoàn khi việc giao đã hoàn tất. Nếu cửa hàng không cấp được suất học và hai bên chọn hoàn tiền, hoàn đúng tiền thực trả của dòng B. Mọi điều kiện chấp nhận khác được coi đã thỏa mãn trong các nhánh tính toán dưới đây.

### 6.2. Bảng tính tiền đã chốt

| Thành phần | Giá trước giảm | Giảm phân bổ | Tiền phải trả |
| --- | ---: | ---: | ---: |
| A: tai nghe | 1.200.000 | 120.000 | 1.080.000 |
| B: suất học | 800.000 | 80.000 | 720.000 |
| Phí giao tai nghe | 30.000 | 0 | 30.000 |
| **Tổng** | **2.030.000** | **200.000** | **1.830.000** |

Tỷ trọng của tai nghe trong phần tiền hàng đủ điều kiện là 1.200.000 / 2.000.000 = 60%; của suất học là 40%. Phí giao không tham gia phân bổ theo chính sách này. Tổng giảm 120.000 + 80.000 = 200.000, và tổng thu 1.080.000 + 720.000 + 30.000 = 1.830.000 đồng.

### 6.3. Diễn tiến đầu-cuối

1. Khách xác nhận giỏ, tài khoản nhận quyền và địa chỉ giao tai nghe.
2. Hệ thống kiểm tra điều kiện ưu đãi, chốt bảng tính trên và giữ đúng một tai nghe cùng một suất học.
3. Hệ thống tạo một đơn với hai dòng đáp ứng độc lập. Gửi lại cùng ý định đặt hàng nhận lại đơn đó, không tạo đơn thứ hai.
4. Thanh toán được xác nhận đã thu 1.830.000 đồng. Thông báo thanh toán lặp lại không làm thu thêm, giữ thêm hoặc cấp thêm.
5. Dòng A chuyển sang chuẩn bị và giao kiện; dòng B tạo quyền học cho tài khoản đã xác nhận. Nếu tác vụ cấp quyền bị gửi lại, kết quả vẫn là một quyền học.
6. Khi bằng chứng giao tai nghe và bằng chứng cấp quyền đều đạt điều kiện, cả hai nghĩa vụ đáp ứng mới được coi hoàn tất.
7. Các phát sinh sau bán được xử lý theo dòng, giữ nguyên căn cứ tính tiền đã chốt và lịch sử đáp ứng.

### 6.4. Các nhánh độc lập để kiểm tra quyền lợi

Các nhánh dưới đây là những tình huống độc lập từ giao dịch gốc, không cộng dồn với nhau.

| Nhánh | Kết quả nghiệp vụ | Tiền hoàn và trạng thái còn lại |
| --- | --- | --- |
| A: trả tai nghe sau giao, yêu cầu đã được chấp nhận | Xử lý nhận và kiểm tra hàng trả; không đụng quyền học | Hoàn 1.080.000; giữ nguyên quyền học; phí giao 30.000 không hoàn theo chính sách ví dụ |
| B: tai nghe đã giao nhưng cấp suất học thất bại, khách chọn hoàn dòng B | Xác nhận chưa có quyền hiệu lực; giải phóng suất nếu còn giữ hoặc phân bổ theo cơ chế của hệ thống | Hoàn 720.000; tai nghe vẫn đã giao; không hoàn phí giao tai nghe |
| C: thanh toán đến sau 15 phút và suất cuối đã bán cho người khác | Không tự cấp quá sức chứa; xác minh khả năng đáp ứng và thực hiện luồng đã công bố cho khoản tiền đã nhận | Không tự báo hoàn tất; việc hoàn hay đáp ứng thay thế phải có kết quả xử lý rõ ràng |
| D: người dùng nhấn lại yêu cầu hoàn tai nghe đã hoàn đủ | Nhận diện cùng yêu cầu và trả lại kết quả cũ | Không hoàn thêm 1.080.000 lần nữa |

Ở nhánh A, số tiền cửa hàng giữ lại là 1.830.000 − 1.080.000 = 750.000 đồng, tương ứng suất học 720.000 và phí giao 30.000. Ở nhánh B, số tiền còn lại là 1.110.000 đồng, tương ứng tai nghe 1.080.000 và phí giao 30.000.

### 6.5. Vì sao thiết kế như vậy?

- **Phân bổ giảm giá trước khi xử lý hậu mãi** giúp giải thích tiền hoàn của từng dòng, không hoàn theo giá niêm yết và không làm dòng giữ lại bị tính lại ngoài chính sách.
- **Giữ riêng hai tài nguyên hữu hạn** ngăn tư duy “hàng số không cần tồn kho” làm bán quá suất; đồng thời không tạo tồn kho bản sao giả cho những tệp thực sự không giới hạn.
- **Theo dõi hai bằng chứng đáp ứng** giúp phát hiện đơn đã thu đủ nhưng chỉ giao được tai nghe hoặc chỉ cấp được quyền.
- **Phân biệt yêu cầu gửi lại với giao dịch mới** bảo vệ chiếc cuối, suất cuối và hạn mức hoàn tiền. Việc gửi lại không tự tạo thêm nghĩa vụ với khách.

## 7. Tiêu chí nghiệm thu cần khác nhau ở đâu?

Các tiêu chí sau dùng dữ kiện của ví dụ trên. “Given–When–Then” được viết thành Điều kiện – Hành động – Kết quả để người nghiệp vụ có thể đối chiếu trực tiếp.

| Mã | Điều kiện | Hành động | Kết quả phải quan sát |
| --- | --- | --- | --- |
| AC-01 | Giỏ chỉ có quyền học, không có món vật lý | Khách kiểm tra phí vận chuyển | Không thu phí giao kiện; không bắt khai địa chỉ giao kiện chỉ để đáp ứng dòng số |
| AC-02 | Giỏ có cả A và B, hai dòng đủ ưu đãi | Khách chốt mua | Hiển thị tổng 1.830.000; lưu giảm 120.000 cho A và 80.000 cho B |
| AC-03 | Hai yêu cầu khác nhau tranh suất học cuối | Cả hai yêu cầu giữ suất | Tối đa một yêu cầu giữ thành công; yêu cầu còn lại không được cam kết đã có suất |
| AC-04 | Đơn đã được tạo từ một yêu cầu đặt hàng | Khách gửi lại chính yêu cầu đó | Nhận lại cùng đơn; không giữ thêm tai nghe hoặc suất |
| AC-05 | Đã thu tiền, quyền học đã được cấp | Tác vụ cấp quyền được xử lý lại | Không có quyền thứ hai hoặc thời hạn được kéo dài ngoài chính sách |
| AC-06 | A đã giao, B cấp quyền lỗi | Nhân viên xem tiến độ đơn | Thấy dòng B chưa hoàn tất và hành động xử lý; không chỉ thấy đơn “thành công” |
| AC-07 | Chấp nhận hoàn A, chưa hoàn trước đó | Thực hiện hoàn dòng A | Hoàn 1.080.000; quyền học giữ nguyên; phí giao xử lý đúng chính sách đã chốt |
| AC-08 | Đã hoàn đủ tiền hàng của A | Cùng yêu cầu hoàn đến lần nữa | Trả kết quả cũ; tổng hoàn cho A không vượt 1.080.000 |

Ngoài số tiền đúng, phải kiểm tra thông báo cho khách. Nếu một dòng thất bại, khách cần biết dòng nào đang chờ xử lý, quyền nào đã có và tiền nào đã hoặc chưa hoàn. Một email “đơn hoàn tất” cho toàn bộ giỏ trong khi suất học chưa cấp là sai cam kết dù tổng tiền trong cơ sở dữ liệu đúng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Mọi hàng số đều có tồn kho vô hạn | Bán quá mã hoặc quá suất học | Xác định tài nguyên hữu hạn theo loại đáp ứng, không theo nhãn “số” |
| Thu tiền xong thì đánh dấu mọi dòng đã giao | Không phát hiện quyền lỗi hoặc kiện chưa giao | Tách kết quả tiền khỏi kết quả đáp ứng từng dòng |
| Hoàn hàng số bằng quy trình “nhập lại kho” của vật phẩm | Có thể tăng số có thể bán trong khi mã vẫn dùng được | Chốt quy tắc cho quyền, mã và khả năng tái bán; chỉ nhả khi điều kiện thực sự đạt |
| Hoàn tiền theo giá niêm yết | Hoàn vượt tiền thực trả hoặc làm mất dấu ưu đãi | Dùng giá đã chốt và giảm giá phân bổ trên dòng |
| Hủy một dòng là hủy toàn bộ quyền và giao hàng | Khách mất phần đã mua hợp lệ hoặc hàng đang giao bị xử lý sai | Xác định phạm vi hủy, các phụ thuộc của gói và tác động từng dòng |
| Đếm email hoặc liên kết đã gửi như quyền đã cấp thành công | Khách vẫn không sử dụng được nhưng đơn đã đóng | Định nghĩa bằng chứng đáp ứng phù hợp: quyền đúng tài khoản, mã hợp lệ hoặc khả năng truy cập theo cam kết |

Với sản phẩm gói, có thể tồn tại quy tắc phải trả cả gói hoặc thu hồi quyền đi kèm khi trả thiết bị. Nhưng đó phải là điều khoản được xác định và công bố cho đúng gói, không phải hành vi mặc định cho mọi giỏ có nhiều dòng.

## Bài thực hành

### Bài 1. Xác định tài nguyên và bằng chứng hoàn tất

Cửa hàng có ba dòng sản phẩm độc lập: một áo khoác, một tệp thiết kế bán không giới hạn số người mua theo chính sách và một suất hội thảo trực tuyến chỉ còn hai chỗ. Với mỗi dòng, ghi đơn vị bán, tài nguyên cần giữ nếu có và bằng chứng đáp ứng. Nêu một lý do khiến “đã gửi email” chưa đủ để kết luận hoàn tất.

### Bài 2. Tính tiền hoàn một dòng trong giỏ hỗn hợp

Một giỏ gồm chuột máy tính giá 600.000 đồng và một quyền nội dung giá 400.000 đồng. Mã giảm 100.000 áp dụng cả hai, phân bổ theo tỷ lệ tiền hàng; phí giao chuột 20.000 không tham gia phân bổ. Giá trên là giá cuối, không có khoản thu khác. Sau giao, cửa hàng chấp nhận trả chuột và không hoàn phí giao; không tính lại ưu đãi dòng còn lại. Tính số thu ban đầu, tiền hoàn và số tiền còn giữ lại. Hai lần gửi cùng yêu cầu hoàn có làm thay đổi kết quả không?

### Bài 3. Nhận diện đơn chưa hoàn tất

Một đơn gồm sách in và giấy phép phần mềm. Tiền đã thu đủ; sách đã giao; nhà cung cấp cấp giấy phép báo lỗi. Nhân viên nhận được thông báo thanh toán lặp lại. Viết ba tiêu chí nghiệm thu để không cấp trùng, không báo sai hoàn tất và vẫn xử lý được nghĩa vụ giấy phép còn thiếu.

### Bài 4. Thiết kế nghiệm thu cho gói có suất cuối và thanh toán muộn

Cửa hàng bán một gói 900.000 đồng gồm một bộ dụng cụ vật lý và một suất hướng dẫn trực tuyến. Kho có ba bộ dụng cụ nhưng buổi hướng dẫn chỉ còn một suất. Giá gói là giá cuối, không có khoản thu khác. Chính sách giả định yêu cầu giữ được cả hai thành phần mới xác nhận gói; thời hạn giữ là 10 phút. Nếu không giữ được cả hai, không giữ riêng một thành phần. Giữ chỗ hết hạn phải được nhả; khoản tiền nhận sau hết hạn chỉ được dùng để đáp ứng nếu kiểm tra lại còn đủ tài nguyên. Nếu không đủ, phải hoàn toàn bộ 900.000 đồng, không có danh sách chờ hay phương án thay thế.

Khách A giữ gói lúc 09:00 nhưng hết hạn lúc 09:10 mà chưa có xác nhận đã thu tiền. Khách B giữ gói thành công lúc 09:11. Đến 09:12, hệ thống mới xác nhận đã thu 900.000 đồng của A; thông báo này được gửi hai lần. B vẫn đang giữ hợp lệ, chưa được giao dụng cụ hoặc cấp quyền.

Hãy lập bảng kết quả cho A và B tại 09:12, chỉ rõ số bộ dụng cụ và số suất còn có thể bán. Viết ít nhất bốn tiêu chí Điều kiện – Hành động – Kết quả để bảo vệ suất cuối, giải phóng đúng tài nguyên, xử lý tiền A và chống hoàn hoặc cấp quyền trùng. Phân biệt rõ số tiền đã có nghĩa vụ hoàn với số tiền đã thực sự hoàn thành công.

<details>
<summary>Gợi ý đối chiếu bài thực hành</summary>

**Bài 1.** Áo giữ số chiếc có thể bán và cần bằng chứng giao theo điều kiện cửa hàng; tệp không cần giữ số bản sao hữu hạn nhưng cần cấp đúng quyền tải hoặc đọc; hội thảo giữ số suất và cần xác nhận người tham gia có quyền vào đúng buổi. Email có thể gửi sai người hoặc chứa quyền chưa hoạt động, nên chỉ là một bước thông báo.

**Bài 2.** Chuột nhận giảm 60.000, trả 540.000; quyền nội dung nhận giảm 40.000, trả 360.000. Thu ban đầu 540.000 + 360.000 + 20.000 = 920.000 đồng. Hoàn chuột 540.000, giữ lại 380.000 gồm quyền nội dung và phí giao. Yêu cầu hoàn lặp lại phải trả kết quả cũ, không hoàn thêm; nếu không, tổng hoàn có thể vượt tiền hàng đã thu.

**Bài 3.** Có thể viết: (1) thông báo thanh toán lặp không tạo một nghĩa vụ cấp giấy phép mới; (2) đơn thể hiện sách hoàn tất nhưng giấy phép lỗi, không báo hoàn tất cả hai; (3) xử lý lại nghĩa vụ cấp giấy phép phải kiểm tra kết quả trước đó, chỉ tạo một quyền hợp lệ và cập nhật bằng chứng cấp hoặc chuyển sang phương án hậu mãi được chấp thuận. Không mặc định rằng khách đã có giấy phép chỉ vì tiền đã thu.

**Bài 4.** Sau khi nhả giữ của A lúc 09:10, cả ba bộ dụng cụ và một suất trở lại khả dụng. Giữ hợp lệ của B chiếm một bộ và suất cuối; tại 09:12 còn hai bộ dụng cụ chưa bị giữ nhưng không còn suất, vì vậy không còn gói hoàn chỉnh có thể bán.

| Khách tại 09:12 | Tài nguyên đang giữ | Tiền và nghĩa vụ hoàn | Đáp ứng |
| --- | --- | --- | --- |
| A | Không giữ bộ dụng cụ hoặc suất nào; giữ cũ đã hết hạn | Đã xác nhận thu 900.000 đồng; phải hoàn 900.000 đồng. Chưa có bằng chứng hoàn thành thì ghi chờ hoàn, không báo khách đã nhận tiền | Chưa giao dụng cụ, chưa cấp quyền; không được lấy suất của B |
| B | Một bộ dụng cụ và một suất đang giữ hợp lệ | Đề không nêu kết quả thanh toán của B; không suy ra đã thu hoặc phải hoàn | Chưa giao dụng cụ hoặc cấp quyền; chưa hoàn tất đáp ứng |

Bốn tiêu chí mẫu:

1. **Điều kiện:** giữ của A đến hạn mà chưa xác nhận tiền. **Hành động:** xử lý hết hạn, kể cả sự kiện hết hạn được gửi lại. **Kết quả:** nhả đúng một bộ và một suất của A, không tăng khả dụng lần thứ hai; một phần tài nguyên không bị treo riêng.
2. **Điều kiện:** B giữ hợp lệ suất cuối cùng một bộ dụng cụ. **Hành động:** xử lý xác nhận tiền đến muộn của A. **Kết quả:** kiểm tra lại thấy không còn suất; không lấy suất của B, không cấp quyền cho A và không tạo một giữ chỗ mới chỉ cho bộ dụng cụ.
3. **Điều kiện:** đã xác nhận thu 900.000 đồng của A nhưng không thể đáp ứng gói. **Hành động:** tiếp nhận thông báo thanh toán lặp. **Kết quả:** chỉ tồn tại một nghĩa vụ hoàn 900.000 đồng cho khoản thu đó; theo dõi đến khi có kết quả hoàn, không thu hoặc hoàn thêm do thông báo lặp.
4. **Điều kiện:** gói B chưa được đáp ứng. **Hành động:** tổng hợp trạng thái hai giao dịch. **Kết quả:** B vẫn hiện đang giữ cả hai thành phần, A hiện hết giữ và chờ hoàn hoặc đã hoàn theo bằng chứng thực tế; không dùng chung một nhãn “đã thanh toán = đã giao” để đóng nghĩa vụ.

</details>

## Câu hỏi tự kiểm tra

1. Một thẻ chứa mã phần mềm được gửi qua bưu điện nên được phân tích như vật phẩm, quyền số hay cả hai? Vì sao một nhãn sản phẩm duy nhất chưa đủ?
2. Vì sao hàng số có thể cần giữ chỗ dù không bị hao hụt bản gốc khi sao chép?
3. “Không cần địa chỉ giao kiện” có đồng nghĩa với “không cần bất kỳ thông tin địa chỉ nào” trong mọi giao dịch số không?
4. Vì sao chấp nhận hoàn tiền một mã đã cấp không tự chứng minh mã đó có thể bán lại?
5. Với gói hai giấy phép cho mỗi đơn vị bán, vì sao số lượng dòng đơn bằng 2 không thể dùng trực tiếp làm số quyền phải cấp hoặc thu hồi?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. **Phân tích cả hai thành phần.** Phải biết vật mang tin đã giao đến đâu và mã đã cấp, đã kích hoạt hay có thể thu hồi không. Chỉ xác nhận giao thẻ có thể bỏ sót mã không dùng được; chỉ xác nhận mã lại bỏ sót kiện hàng chưa đến khách.
2. **Khả năng sao chép không phải khả năng cam kết bán.** Kho mã, số người được phép dùng hoặc sức chứa buổi học vẫn có thể hữu hạn. Giữ chỗ bảo vệ tài nguyên khan hiếm đó, không phải trừ số bản sao giả của một tệp.
3. **Không.** Địa chỉ vận chuyển vật phẩm là một nhu cầu riêng; thông tin địa chỉ thanh toán hoặc thông tin phục vụ nghĩa vụ của giao dịch phải được xác định theo bối cảnh. Không tự bắt địa chỉ giao kiện cho dòng số, nhưng cũng không tự loại bỏ mọi dữ liệu địa chỉ chỉ vì sản phẩm được cấp điện tử.
4. **Hoàn tiền là thay đổi ở chiều tiền; khả năng tái bán phụ thuộc tình trạng mã và quyền.** Mã vẫn có thể đang sử dụng hoặc không thể vô hiệu hóa. Chỉ tăng khả dụng khi cơ chế và chính sách xác nhận tài nguyên đã thực sự có thể phân bổ lại, nếu không có nguy cơ bán hai lần cùng một quyền.
5. **Phải chuyển từ đơn vị bán sang đơn vị quyền.** Hai đơn vị, mỗi đơn vị gồm hai giấy phép, tạo nghĩa vụ cấp bốn quyền. Khi hoàn một đơn vị phải xác định đúng hai quyền liên quan; trừ một khỏi bộ đếm quyền sẽ để lại quyền dư hoặc thu hồi nhầm người.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng chào bán xác định rõ vật phẩm, nội dung hoặc quyền sử dụng phải đáp ứng; gói hỗn hợp liệt kê đủ các thành phần.
- [ ] Đơn vị bán được quy đổi thành đúng số vật phẩm, mã và quyền; có thể truy vết quyền thuộc dòng và người hưởng nào.
- [ ] Tài nguyên hữu hạn được chỉ rõ; tệp không giới hạn không bị trừ tồn kho bản sao giả, mã hoặc suất hữu hạn không bị coi là vô hạn.
- [ ] Giữ chỗ có điểm xác nhận, thời hạn, điều kiện nhả và tiêu chí cho hai khách tranh tài nguyên cuối; yêu cầu lặp không tăng lượng giữ.
- [ ] Phí giao kiện chỉ tính cho nghĩa vụ vật lý thích hợp; nhu cầu địa chỉ thanh toán được đánh giá riêng với địa chỉ vận chuyển.
- [ ] Giá đã chốt, phạm vi ưu đãi, giảm phân bổ và quy tắc làm tròn được lưu trên dòng; tổng các dòng và phí khớp tổng thu.
- [ ] Tiền, tài nguyên, giao nhận và quyền sử dụng có trạng thái hoặc bằng chứng riêng; thu tiền hay gửi email không tự đóng nghĩa vụ đáp ứng.
- [ ] Giỏ hoàn tất một phần nêu rõ dòng còn thiếu và hành động xử lý; cấp lại không tạo thêm quyền hoặc kéo dài quyền trái chính sách.
- [ ] Hoàn một phần dùng tiền thực trả của phần được chấp nhận, trừ phần đã hoàn; không thu hồi quyền của dòng khách vẫn giữ ngoài điều khoản đã chốt.
- [ ] Thanh toán đến muộn và thông báo hoàn lặp có kết quả nghiệm thu rõ; không chiếm tài nguyên của đơn khác, không báo “đã hoàn” khi mới chờ xử lý.

## Ghi nhớ

Khác biệt quan trọng không nằm ở chỗ vật phẩm có thể cầm được hay nội dung đi qua mạng. Nó nằm ở **đơn vị bán, tài nguyên phải cam kết, bằng chứng đáp ứng và quyền lợi cần giữ đúng sau bán**. Với một giỏ hỗn hợp, tính tiền trên từng dòng và theo dõi nghĩa vụ từng dòng là nền tảng để xử lý mua đơn vị cuối, gửi lại yêu cầu, giao một phần và hoàn một phần mà không làm sai phần khách vẫn được hưởng.

## Tài liệu tham khảo

Các tài liệu dưới đây minh họa cách một nền tảng thương mại điện tử tách sản phẩm số, đáp ứng và hoàn tiền. Chúng là nguồn đối chiếu nghiệp vụ, không thay thế chính sách của cửa hàng hoặc quy định áp dụng tại thị trường cụ thể. Các con số, thời hạn và chính sách trong bài là giả định học tập, không trích từ các nguồn này.

1. [Shopify Help Center: Selling services or digital products](https://help.shopify.com/en/manual/products/digital-service-product/selling-services-or-digital-products). Tra cứu phân biệt sản phẩm không cần giao vật lý, cấu hình không tính phí giao kiện và nhu cầu cung cấp nội dung số cho khách.
2. [Shopify Help Center: Digital Products app](https://help.shopify.com/en/manual/products/digital-service-product/digital-downloads). Đối chiếu cơ chế cung cấp tệp, thông báo tải và quan hệ giữa đáp ứng thành phần vật lý với thành phần số; không đồng nhất email tải với mọi nghĩa vụ giao hàng.
3. [Shopify Help Center: Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn toàn bộ hoặc một phần, hoàn phí giao và lựa chọn nhập lại tồn; giúp phân biệt thay đổi tiền với thay đổi khả năng bán lại tài nguyên.
