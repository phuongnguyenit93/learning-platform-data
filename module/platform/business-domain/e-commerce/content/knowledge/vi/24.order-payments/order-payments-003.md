# Xác định ảnh hưởng của từng phương thức trả tiền đến trạng thái đơn

> **Trọng tâm bài học:** xác định bằng chứng và điều kiện mà từng phương thức trả tiền tạo ra cho việc nhận đơn, thực hiện hàng và kết thúc nghĩa vụ tiền. **Nguyên tắc cốt lõi:** tách lựa chọn phương thức, quyền thu, thực thu, thu hộ và hoàn; chỉ đổi trạng thái trong đúng phạm vi nghĩa vụ, không suy tiền hoặc quyền hàng từ một nhãn đơn.

## Mục tiêu học tập

- Phân biệt lựa chọn phương thức, quyền thu, khoản thu, thu hộ và tiền đối tác chuyển về bằng loại bằng chứng tương ứng.
- Thiết kế ba cửa nhận đơn, bàn giao và kết thúc tiền cho thẻ, chuyển khoản và COD mà không gộp các trục trạng thái.
- Tính toán nghĩa vụ theo dòng hàng, chỉ dẫn thu theo kiện và tiền hoàn một phần từ giá, ưu đãi đã phân bổ.
- Xử lý lần thử chưa rõ, đổi phương thức và khoản thu muộn mà không thu lặp hoặc lấy quyền hàng đã cấp cho khách khác.
- Viết tiêu chí nghiệm thu kiểm chứng đồng thời trạng thái, tác động tích lũy và lịch sử khi gửi lại yêu cầu hoặc thông báo.

## 1. Không thiết kế trạng thái bằng cách gắn tên phương thức vào kết quả

Một khách chọn thẻ, một khách chọn chuyển khoản và một khách chọn thu tiền khi giao có thể cùng mua hai chiếc áo và một chiếc bình. Ba đơn có giá trị giống nhau nhưng căn cứ cho phép nhận đơn, chuẩn bị hàng, bàn giao và kết thúc nghĩa vụ tiền có thể khác nhau. Điểm khác không chỉ là nhãn phương thức mà là **thời điểm có bằng chứng, loại quyền hoặc khoản tiền đã hình thành và chính sách chấp nhận của nhà bán**.

Một thiết kế như `chọn COD → xác nhận`, `chọn thẻ → đã thanh toán`, `chuyển khoản → chờ xử lý` bỏ qua gần như toàn bộ điều cần phân tích:

- Chọn thẻ mới mở một lần thử hay đã thu được tiền?
- Nhà bán nhận đơn khi được bảo đảm khả năng thu hay chỉ sau khi thực thu?
- Giao hàng COD thành công đã có bằng chứng thu hộ chưa?
- Tiền chuyển khoản đến sau khi quyền giữ hàng hết hạn thì đơn có được phục hồi không?
- Khách đổi phương thức trong khi lần thử cũ chưa rõ kết quả thì ai ngăn thu hai lần?
- Một phần tiền đến từ số dư đã nạp, phần còn lại từ thẻ: trạng thái tiền tổng hợp theo tiêu chuẩn nào?

Bài học dùng các phương thức như những **mẫu hành vi nghiệp vụ**, không khẳng định mọi cổng thanh toán hoặc mọi hợp đồng có cùng trạng thái. Các thời hạn, cửa nhận đơn, điều kiện thu và chính sách hoàn trong ví dụ đều là giả định của nhà bán. Khi phân tích một triển khai thật, phải xác nhận hợp đồng của từng nguồn bằng chứng thay vì suy từ tên phương thức.

Phạm vi là các điểm thanh toán làm thay đổi cam kết đơn, quyền giữ tồn, quyền dùng ưu đãi và điều kiện thực hiện. Không thiết kế giao thức ngân hàng, không lưu thông tin thẻ nhạy cảm và không thay bài này thành hướng dẫn tích hợp kỹ thuật một nhà cung cấp.

## 2. Tách bốn trục trước khi nói một đơn đã xong

### 2.1. Bốn sự thật có thể cùng tồn tại

| Trục | Câu hỏi nghiệp vụ | Ví dụ trạng thái hoặc kết quả |
| :--- | :--- | :--- |
| Thương mại | Nhà bán đã chấp nhận bán phần nào, còn nghĩa vụ gì? | Đã tiếp nhận, chờ điều kiện, đã chấp nhận, hủy một phần, kết thúc cam kết gốc |
| Thanh toán | Có quyền thu, đã thu và còn nghĩa vụ tiền nào? | Chưa khởi tạo, đang thử, có quyền thu, đã thu một phần, đủ tiền, hoàn đang chờ |
| Thực hiện | Phần hàng nào đã giữ, chuẩn bị, bàn giao, giao hoặc nhận trả? | Giữ tạm, phân bổ thực hiện, bàn giao một phần, giao đủ, có hàng trả |
| Hậu mãi | Hồ sơ trả, đổi, khiếu nại và quyền lợi nào còn mở? | Đề nghị trả, được gửi trả, đã kiểm tra, duyệt hoàn, còn nghĩa vụ chưa giải quyết |

Đơn COD có thể đã chấp nhận, mới bàn giao một kiện, chưa có bằng chứng thu hộ và chưa có hậu mãi. Đơn trả trước có thể đã giao đủ, đã thu đủ nhưng còn một khoản hoàn đang chờ. Không nhãn đơn duy nhất nào nên làm mất các sự thật đó.

“Đơn đã hoàn tất” cũng cần hợp đồng ý nghĩa. Có nơi kết thúc cam kết giao gốc khi mọi phần hàng đã giao hoặc hủy, trong khi theo dõi tiền và hậu mãi riêng. Có nơi yêu cầu đủ điều kiện tiền mới hiện nhãn hoàn tất. Cả hai cách đều cần tiêu chí rõ, không để màn hình kho và báo cáo tiền tự suy theo hai cách khác nhau.

### 2.2. Đối tượng tiền không được gộp

| Đối tượng | Ý nghĩa | Điều chưa được kết luận |
| :--- | :--- | :--- |
| Lựa chọn phương thức | Khách bày tỏ cách muốn trả | Chưa có lần thử thành công, chưa có tiền |
| Lần thử trả tiền | Một lần thực hiện theo phương thức đã chọn | Thất bại của lần này chưa chứng minh toàn đơn chưa có tiền |
| Quyền thu hoặc bảo đảm | Bằng chứng cho phép một hành động thu trong phạm vi, hạn và điều kiện xác định | Không mặc nhiên là tiền đã thu |
| Khoản thu thành công | Sự kiện tiền được nguồn có thẩm quyền xác nhận theo quy ước của hợp đồng | Chưa chứng minh có hàng hoặc đơn đã được chấp nhận |
| Phân bổ khoản thu | Khoản thu đáp ứng phần nghĩa vụ nào | Không tạo thêm tiền ngoài nguồn thu |
| Nghĩa vụ hoàn | Nhà bán phải trả lại bao nhiêu theo quyết định hợp lệ | Không chứng minh khách đã nhận lại tiền |
| Lần thử hoàn | Một lần thực hiện nghĩa vụ hoàn | Một lần thử thất bại không xóa nghĩa vụ |
| Đối soát/chuyển tiền | Bằng chứng kiểm tra, quyết toán hoặc tiền về tài khoản nhà bán | Không nhất thiết là sự kiện đầu tiên công nhận khách đã trả |

Đối soát vẫn quan trọng, nhưng cần phân biệt việc đối soát chưa xong với việc khách chưa trả. Nếu hợp đồng đã có xác nhận thu hộ hợp lệ, chậm chuyển tiền từ đối tác không nên tự biến thành khoản khách phải trả lần hai.

## 3. Lập hồ sơ hành vi cho từng phương thức

Trước khi vẽ trạng thái, BA lập một hồ sơ có thể kiểm chứng. Một tên gọi như “thanh toán online” quá rộng để làm đầu vào.

| Thuộc tính cần chốt | Câu hỏi phải trả lời |
| :--- | :--- |
| Phạm vi hỗ trợ | Đơn vị bán, tiền tệ, loại hàng, khách và địa bàn nào được dùng? |
| Thời điểm hình thành nghĩa vụ | Khi nào giá được khách chấp thuận, khi nào nhà bán chấp nhận đơn? |
| Loại bằng chứng | Xác nhận quyền thu, khoản thu, biên nhận thu hộ hay ghi nhận thủ công nào được công nhận? |
| Nguồn có thẩm quyền | Ai hoặc hệ thống nào xác nhận; phạm vi tài khoản/người bán nào? |
| Cửa nhận đơn | Có phải có quyền hàng và quyền tiền cùng lúc không? Có được nhận khi tiền chưa thu không? |
| Cửa thực hiện | Điều kiện chuẩn bị, xuất và bàn giao khác điều kiện nhận đơn ở đâu? |
| Hiệu lực | Hạn giữ hàng, hạn của quyền tiền và hạn xác nhận giá được quản lý ra sao? |
| Số tiền và phạm vi | Thu toàn đơn, theo đợt, theo kiện hay cho phần hàng cụ thể? |
| Không rõ kết quả | Chờ nguồn nào, ai được xử lý và không được tạo tác động nào trong lúc chờ? |
| Hủy và hoàn | Hủy quyền chưa dùng khác hoàn khoản đã thu như thế nào? |
| Đổi phương thức | Điều kiện dừng hoặc khép phạm vi cũ trước khi mở phạm vi mới? |
| Ngoại lệ | Tiền thiếu, thừa, sai tham chiếu, đến muộn và giao dịch thật thứ hai được xử lý ở đâu? |

Mỗi phương thức cần một phiên bản chính sách. Đơn cũ giữ căn cứ đã chấp nhận; thay cấu hình hôm nay không tự đổi cách giải thích tiền hoặc quyền lợi của đơn hôm qua.

Một đơn có nhiều phần thanh toán có thể cần nhiều hồ sơ. Phần dùng số dư và phần thẻ có định danh riêng nhưng cùng đáp ứng một nghĩa vụ đơn. Tương tự, hai kiện COD có thể có hai chỉ dẫn thu hộ, không vì vậy mà có hai khoản phí giao ban đầu nếu nhà bán chỉ cam kết một phí.

## 4. Ma trận ảnh hưởng của các nhóm phương thức

### 4.1. Nhìn theo bằng chứng, không nhìn theo tốc độ cảm nhận

| Mẫu phương thức | Trước khi được coi là đáp ứng cửa tiền | Sự thật có thể có sau đó | Rủi ro suy luận sai |
| :--- | :--- | :--- | :--- |
| Thu trực tuyến trước khi nhận đơn | Xác nhận thu thành công hoặc loại bằng chứng đã được chính sách chỉ rõ | Có tiền nhưng còn phải kiểm quyền hàng và kết quả nhận đơn | Màn hình quay về thành công bị coi là đủ chứng cứ |
| Cho phép thu trước, thực thu sau | Quyền thu hợp lệ, còn hạn, đủ phạm vi | Được nhận đơn nhưng chưa được ghi đã thu | Có quyền thu bị ghi thành đã thanh toán |
| Chuyển khoản có tham chiếu | Khoản tiền vào được xác nhận và gắn đúng nghĩa vụ | Tiền thiếu, thừa hoặc chưa xác định đơn | Ảnh chụp chuyển tiền bị coi là tiền đã vào |
| Thu tiền khi giao | Điều kiện cho phép nhận COD và quyền hàng | Được nhận/giao dù chưa thu; phải theo dõi thu hộ | Đã giao bị đồng nhất đã thu hoặc đã đối soát |
| Số dư đã nạp dùng như nguồn tiền | Xác nhận sử dụng số dư theo giao dịch có định danh | Nguồn tiền đáp ứng một phần hoặc toàn bộ nghĩa vụ | Số dư vừa bị trừ như giảm giá vừa được tính là trả tiền |
| Bên thứ ba trả cho nhà bán theo thỏa thuận | Quyết định hợp lệ của bên thứ ba đáp ứng đúng cửa đã chốt | Khách có lịch trả riêng; tiền nhà bán còn theo hợp đồng | Khách chọn hình thức trả góp bị coi là nhà bán chắc chắn được trả |

Đây là phân loại để hỏi yêu cầu. Một sản phẩm dịch vụ có thể phối hợp nhiều mẫu: xác nhận quyền trước, thu khi bàn giao từng phần, rồi đối soát sau. Tên thương mại của phương thức không thay được các cột bằng chứng.

### 4.2. Ba cửa tiền khác nhau

Ví dụ một nhà bán định nghĩa:

1. **Cửa nhận đơn:** có quyền hàng còn hiệu lực và một trong các căn cứ tiền được phép cho phương thức.
2. **Cửa bàn giao:** phần hàng đã được phân bổ và đủ căn cứ tiền dành cho chính phần đó, hoặc thuộc nhánh COD hợp lệ.
3. **Cửa kết thúc tiền:** không còn khoản phải thu hoặc hoàn chưa giải quyết trong phạm vi được xét, theo bằng chứng thực tế.

Một quyền thu có thể mở cửa 1 nhưng không mở cửa 3. Một chỉ dẫn COD hợp lệ mở cửa 2 nhưng không tạo khoản thu. Một khoản thu đến muộn có thể không mở lại cửa 1 nếu quyền hàng đã được cấp cho người khác.

Cần chỉ rõ hành động nào được làm trong khi chờ. Cho phép kho chuẩn bị nhưng không bàn giao khác cho phép bàn giao trước thu. Nếu không tách, một thay đổi cấu hình thanh toán dễ vô tình trở thành thay đổi rủi ro giao hàng.

## 5. Thu trực tuyến: lựa chọn, quyền thu và thực thu

### 5.1. Lần thử đang diễn ra chưa phải kết quả của đơn

Luồng nghiệp vụ tham chiếu:

```mermaid
flowchart TD
    A["Khách xác nhận một phiên bản mua"] --> B{"Cùng yêu cầu đã có quyết định?"}
    B -->|Có| C["Trả kết quả gốc và tình hình hiện tại đúng phạm vi"]
    B -->|Chưa| D{"Phương thức, giá và quyền sơ bộ hợp lệ?"}
    D -->|Có| E["Khởi tạo hoặc tiếp tục đúng lần thử tiền"]
    D -->|Không| L["Chờ điều kiện hoặc mở ngoại lệ phục hồi, hủy, hoàn"]
    E --> F["Nhận và xác minh bằng chứng nguồn"]
    F --> G{"Kết quả đã rõ?"}
    G -->|Chưa| H["Theo dõi cùng lần thử, không thu thêm cho chắc"]
    H --> F
    G -->|Rồi| I["Gắn sự thật tiền vào đúng phần nghĩa vụ"]
    I --> J{"Đạt cửa nhận hoặc thực hiện tương ứng?"}
    J -->|Đạt| K["Lưu quyết định và tác động quyền hàng, ưu đãi một lần"]
    J -->|Chưa đạt| L
    K --> C
    L --> C
```

Sơ đồ mô tả cửa nghiệp vụ, không bắt buộc mọi phương thức đi qua một khoản thu trước nhận đơn. Ở mỗi cửa, áp dụng đúng chính sách đã chốt: quyền thu có thể đủ để nhận thẻ, còn COD có thể được nhận khi thực thu bằng 0. Khi kiểm tra điều kiện thất bại trước lần thử, trả lý do hoặc mở ngoại lệ theo chính sách, không tiếp tục tạo tác động tiền.

Khách đóng trang, mất mạng hoặc không thấy phản hồi không chứng minh thất bại. Ngược lại, một trang hiện “thành công” không tự có quyền xác nhận tiền cho nhà bán. BA phải chỉ ra nguồn có thẩm quyền và cách phục hồi khi nguồn đó chưa trả kết quả.

Với cùng lần xác nhận mua và cùng nội dung, gửi lại phải quay về cùng kết quả nghiệp vụ, không tạo thêm đơn, quyền hàng, lượt mã hoặc khoản thu. Tuy nhiên, hai giao dịch thu thật khác nhau không được xóa thành một “bản tin trùng” chỉ vì cùng đơn và số tiền. Trường hợp đó là tiền thừa hoặc tác động sai cần giải quyết.

### 5.2. Nếu dùng quyền thu trước

Giả định nhà bán cho phép nhận đơn dựa trên quyền thu hợp lệ. Trạng thái tại thời điểm nhận có thể là:

- Thương mại: đã chấp nhận.
- Tiền: có quyền thu 750.000, thực thu 0.
- Hàng: đã chuyển giữ tạm thành quyền theo đơn.
- Thực hiện: được chuẩn bị, bàn giao chỉ khi có xác nhận thu cho phần cần giao theo chính sách ca.

Khi quyền thu hết hạn hoặc không còn đủ phạm vi trước lúc thực thu, không tự đổi thành “đã thanh toán”. Phải xác định cửa hàng sẽ xin căn cứ mới, đề nghị khách xác nhận lại, tạm dừng phần chưa giao hay hủy theo điều kiện đã công bố. Quyền hàng đã cam kết cũng không được tác vụ dọn giữ tạm cũ giải phóng nhầm.

Nếu hủy trước khi thu, xử lý phần quyền chưa dùng theo hợp đồng, không dựng giao dịch hoàn cho số tiền chưa từng thu. Nếu đã thu một phần, cần tách hủy phần chưa thu và hoàn phần đã thu theo đúng phạm vi. Một nhãn `CANCELLED` trên quyền hoặc lần thử không đủ giải thích tổng tiền của đơn.

## 6. Chuyển khoản: xác định tiền đến cho nghĩa vụ nào

### 6.1. Ba kiểm tra trước khi thay trạng thái

Một khoản tiền đến cần trả lời tối thiểu:

1. Có bằng chứng nguồn tiền hợp lệ theo quy trình của nhà bán chưa?
2. Khoản đó thuộc đúng tài khoản/đơn vị bán, tiền tệ và giao dịch nào?
3. Đã gắn được với đúng khách, lần xác nhận, đơn hoặc phần nghĩa vụ chưa?

Một mã đơn trong nội dung chuyển khoản là dấu hiệu đối chiếu, không phải lý do bỏ qua số tiền, nguồn nhận hoặc giao dịch gốc. Tiền không gắn được đích cần có hàng đợi xử lý rõ. Không phân bổ tùy tiện cho đơn gần nhất để ép báo cáo khớp.

### 6.2. Ma trận trường hợp

| Tình huống | Trạng thái tiền cần phản ánh | Tác động lên đơn và hàng |
| :--- | :--- | :--- |
| Chưa có tiền, chỉ có ảnh chụp | Chưa có căn cứ thu được công nhận | Giữ/chờ theo chính sách; không tự nhận đơn trả trước |
| Đến đủ và đúng tham chiếu, quyền hàng còn hợp lệ | Đủ tiền cho nghĩa vụ được gắn | Có thể chốt nhận sau khi mọi cửa khác đạt |
| Đến thiếu | Thu một phần, còn thiếu có số lượng tiền rõ | Không tự nhận như đủ; áp dụng nhánh bổ sung hoặc phương án đã công bố |
| Đến thừa | Nghĩa vụ được đáp ứng và có tiền thừa riêng nếu đã xác định | Không tăng lượng hàng; xử lý tiền thừa theo quyết định có bằng chứng |
| Đến đủ sau khi giữ hết và đã từ chối | Có khoản thu chưa đáp ứng được đơn đã dừng | Không lấy lại hàng của người khác; xét phục hồi bằng quyền mới hoặc hoàn |
| Cùng giao dịch được nhập lại | Vẫn một khoản thu | Không tăng số đã thu hoặc mở cửa lần hai |
| Hai giao dịch thật cùng tham chiếu | Hai khoản tiền thật cần đối chiếu | Không gộp bằng mã đơn; nhận diện phần thừa và nghĩa vụ xử lý |

Nếu quy trình có nhân viên xác nhận thủ công, phải ghi nguồn chứng từ, người xác nhận, phạm vi quyền và lịch sử chỉnh. Ghi chú “đã chuyển rồi” không tự thay bằng chứng nguồn. Mục tiêu là BA đặc tả căn cứ và trách nhiệm, không mặc định mọi thao tác thủ công đều sai hoặc mọi thông báo tự động đều đúng.

## 7. Thu tiền khi giao: hàng, thu hộ và chuyển tiền là các mốc riêng

### 7.1. Được nhận COD không có nghĩa được bỏ kiểm tra

Nhánh COD có thể cho phép chấp nhận đơn trước khi thu tiền, nhưng vẫn cần:

- Sản phẩm, khách, địa bàn và phương án giao thuộc phạm vi COD được phép.
- Có quyền hàng phù hợp với lượng được chấp nhận.
- Phí, ưu đãi, số tiền phải thu và điều kiện giao đã được khách xác nhận.
- Chỉ dẫn thu hộ gắn đúng kiện, người thu và phiên bản có hiệu lực.
- Quy tắc hủy, giao thiếu, từ chối nhận và thu sai có kết quả rõ.

“COD” không phải một miễn trừ chung cho mọi cửa nghiệp vụ. Một đơn không đủ hàng không được nhận chỉ vì không cần thu trước; một đơn COD bị chặn địa bàn không được nhân viên lách bằng ghi chú.

### 7.2. Khi giao tách

Giả định nhà bán quyết định chia số tiền phải thu theo từng kiện và giữ một phí giao toàn đơn. Cần lưu chỉ dẫn cụ thể, không để mỗi kiện đọc lại tổng 750.000 ở đầu đơn rồi cùng thu.

Ví dụ kiện F1 giao một áo và bình; F2 giao áo còn lại. Nhà bán phân bổ phí 30.000 cho F1:

| Kiện | Tiền hàng sau giảm | Phí được thu ở kiện | Chỉ dẫn thu hộ |
| :--- | ---: | ---: | ---: |
| F1 | 270.000 + 180.000 = 450.000 | 30.000 | 480.000 |
| F2 | 270.000 | 0 | 270.000 |
| Tổng | 720.000 | 30.000 | 750.000 |

Nếu F2 chưa giao thì chưa có căn cứ ghi đã thu 270.000 của F2. Nếu F1 có xác nhận giao nhưng chưa có xác nhận thu, hai thông tin cần thể hiện riêng. Một lệch như “giao thành công, thu hộ chưa rõ” phải mở ngoại lệ đối chiếu, không tự điền tiền để làm đẹp trạng thái.

Sau khi xác nhận thu hợp lệ, đối tác chưa chuyển tiền cho nhà bán là một nghĩa vụ khác. Báo cáo phải phân biệt tiền khách đã trả, tiền đối tác còn phải chuyển và sai lệch chưa giải thích. Không đưa cả ba vào một nhãn “chưa thanh toán”.

### 7.3. Hậu mãi của COD

Nếu khách trả một áo trị giá 270.000 sau khi đã thu đủ, nghĩa vụ hoàn có thể tồn tại dù phương thức thu ban đầu là tiền mặt. Cần chốt kênh hoàn được phép, chủ thể nhận, bằng chứng xác minh và kết quả thực hiện. Không mặc định người giao hàng là người hoàn, hoặc người nhận kiện đương nhiên là người có quyền quyết định tài chính.

Hàng trả về kho chưa chứng minh đã hoàn; đã hoàn cũng chưa chứng minh hàng đạt để bán lại. Cùng một hồ sơ có thể hoàn xong nhưng hàng cách ly, hoặc đã nhận hàng nhưng hoàn đang chờ. Phải giữ các mốc riêng.

## 8. Ví dụ hoàn chỉnh: cùng giá trị, ba phương thức, ba đường trạng thái

### 8.1. Dữ kiện chung và sản phẩm đầu ra

Dùng ba đơn độc lập để so sánh, **không cộng các nhánh thành một đơn hoặc một khách trả ba lần**. Mỗi đơn có cùng giỏ và chính sách:

| Dòng | Số lượng | Đơn giá | Tiền trước giảm | Giảm cấp đơn đã phân bổ | Tiền hàng thực trả |
| :--- | ---: | ---: | ---: | ---: | ---: |
| L1: áo | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2: bình | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng hàng | 3 | | 800.000 | 80.000 | 720.000 |

Phí giao toàn đơn là 30.000. Tổng nghĩa vụ được chấp nhận là 750.000. Mỗi áo có giá trị thực trả 270.000. Chính sách ca cho phép trả từng áo đủ điều kiện, hoàn theo phân bổ gốc, không xét lại ưu đãi phần giữ và không hoàn phí giao ở lần trả này.

Nhà bán có hai lần giao: F1 gồm một áo và bình, F2 gồm áo còn lại. Sau khi nhận đủ, khách trả áo thuộc F2; hàng được kiểm tra đạt và nhập lại bán. Nghĩa vụ hoàn là 270.000. Sau hoàn thành công, tiền giữ lại là 480.000, bằng áo còn giữ 270.000 + bình 180.000 + phí 30.000.

Bản bàn giao BA cần có bốn phần: bảng cửa trạng thái theo phương thức; lịch sử bằng chứng tiền; liên kết hàng theo dòng/kiện; các tiêu chí nghiệm thu gửi lại, muộn và hậu mãi. Chỉ chép ba nhãn “chờ/đủ/hoàn” không đủ làm sản phẩm đầu ra.

### 8.2. Nhánh A: đơn A-2403 dùng thẻ, nhận khi có quyền thu

Chính sách giả định: nhận đơn sau khi quyền hàng và quyền thu 750.000 cùng hợp lệ; chỉ bàn giao sau khi thu đủ 750.000. Không khẳng định nhà cung cấp nào bắt buộc dùng chính sách này.

| Mốc | Bằng chứng | Thương mại | Tiền | Hàng và điều kiện tiếp theo |
| :--- | :--- | :--- | :--- | :--- |
| A0 | Khách chọn thẻ | Chưa chấp nhận | Chưa có thu | Không phát sinh quyền chỉ từ lựa chọn |
| A1 | Cấp quyền hàng H-A; quyền thu AU-A hợp lệ 750.000 | Đủ căn cứ chấp nhận, chưa chốt nhận | Có quyền thu; thực thu 0 | H-A vẫn bảo vệ lần xác nhận theo phạm vi còn hiệu lực |
| A2 | Quyết định nhận A-2403 được lưu; phản hồi tới khách mất | Đã chấp nhận | Chưa thu | Chuyển H-A sang bảo vệ đơn, không giữ lần hai; gửi lại trả cùng A-2403 |
| A3 | Khoản thu P-A thành công 750.000 | Không đổi cam kết gốc | Đủ tiền đã thu | Được bàn giao các phần theo chính sách |
| A4 | F1, F2 giao thành công | Cam kết giao gốc kết thúc theo cửa hàng | Vẫn đã thu 750.000 | Giữ lịch sử hai lần giao |
| A5 | Duyệt trả một áo; hoàn RF-A đang chờ | Không xóa lịch sử đã nhận/giao | Hoàn nghĩa vụ 270.000 đang chờ | Không cộng tồn bán trước kiểm tra |
| A6 | RF-A thành công; nhập lại một áo đạt | Hậu mãi hoàn thành trong phạm vi ca | Đã hoàn 270.000; thu ròng 480.000 | Hàng bán lại tăng một lần theo chứng từ kho |

Tại A1/A2, giao diện không được hiện “đã thu 750.000”. Tại A5, không được nói “đã hoàn” như một kết quả tiền đã xong. Khi thông báo P-A hoặc RF-A gửi lại, tổng tiền không tăng.

Nhánh biên độc lập: nếu AU-A không còn hiệu lực trước A3, chặn bàn giao và xác định phương án theo chính sách. Không tự mở một lần thu mới trong khi kết quả P-A chưa rõ. Nếu nguồn sau đó xác nhận đã thu thật thì đi đối chiếu cùng khoản, không thu thêm cho chắc.

### 8.3. Nhánh B: đơn B-2403 chuyển khoản, nhận khi tiền đến đủ

Chính sách giả định: giữ tạm trong khoảng được thông báo; chỉ nhận khi có khoản thu đã xác minh đủ 750.000 và quyền hàng còn hợp lệ.

| Mốc | Bằng chứng | Kết quả đúng |
| :--- | :--- | :--- |
| B0 | Có lựa chọn chuyển khoản và tham chiếu PI-B | Chờ điều kiện; chưa được ghi đã thu |
| B1 | Khách gửi ảnh chụp | Gắn tài liệu hỗ trợ đối chiếu, không coi là căn cứ thu cuối |
| B2 | Nguồn tiền xác nhận TR-B 750.000, đối chiếu đúng PI-B | Ghi một khoản thu, kiểm quyền hàng và chốt B-2403 |
| B3 | Cùng TR-B được nhập lại | Vẫn một khoản thu 750.000; không thêm quyền hàng hoặc lượt mã |
| B4 | Hai lần giao xong; duyệt trả một áo | Nghĩa vụ hoàn 270.000 theo phân bổ gốc |
| B5 | Kênh hoàn được phép xác nhận thành công 270.000 | Thu ròng 480.000, hồ sơ tiền khép trong phạm vi ca |

Nhánh biên độc lập với B2: giữ của PI-B đã hết, nhà bán từ chối lần mua và bình cuối được cấp cho khách khác trước khi TR-B tới. Khi đó không báo B-2403 được nhận theo nhánh chính. Lập hồ sơ thu muộn 750.000: hoặc phục hồi bằng quyền mới và điều kiện khách chấp thuận, hoặc dừng và hoàn. Nếu chọn dừng, hoàn đủ 750.000 thành công thì thu ròng của nhánh biên bằng 0, không phải 480.000 và không có nghiệp vụ trả áo.

### 8.4. Nhánh C: đơn C-2403 COD, nhận trước thu

Chính sách giả định: COD được phép với giỏ, địa bàn và khách của ca; nhận sau khi quyền hàng hợp lệ. F1 thu 480.000, F2 thu 270.000 như bảng chia kiện.

| Mốc | Bằng chứng | Tiền | Thương mại và thực hiện |
| :--- | :--- | :--- | :--- |
| C0 | COD hợp lệ, quyền hàng được cấp | Thực thu 0 | Chấp nhận C-2403; được chuẩn bị và bàn giao theo cửa COD |
| C1 | F1 đã giao, chưa có xác nhận thu | Chưa tự ghi thu 480.000 | Giữ sự thật giao; mở theo dõi thu hộ nếu cần |
| C2 | Thu hộ COL-C1 được xác nhận 480.000 | Thu 480.000, còn phải thu 270.000 | Không gán đã trả đủ toàn đơn |
| C3 | F2 giao và thu hộ COL-C2 270.000 | Tổng thu 750.000 | Có thể kết thúc giao gốc nếu không còn phần khác |
| C4 | Đối tác chưa chuyển đủ tiền nhà bán | Không tạo thêm nghĩa vụ khách | Theo dõi khoản đối tác phải chuyển riêng |
| C5 | Khách trả một áo; quyết định hoàn 270.000 | Hoàn đang chờ | Hậu mãi chưa khép chỉ vì hàng đã về |
| C6 | Bằng chứng hoàn thành công 270.000 | Thu ròng 480.000 | Nhập lại áo đạt một lần theo luồng kho |

Nếu xác nhận COL-C1 tới muộn sau C3, phải gắn về đúng thu hộ F1 và không cộng 480.000 thêm lần nữa. Nếu thực tế có hai khoản thu hộ thật, giữ cả hai bằng chứng và giải quyết sai thu, không loại một khoản bằng việc gọi là trùng.

### 8.5. Vì sao chọn cách thiết kế này?

1. **Giữ cùng một giá đã chốt:** phương thức thay đổi đường tiền, không tự làm mất phân bổ 60.000/20.000 hoặc đổi tiền hoàn mỗi áo. Phụ phí phương thức chỉ được thêm nếu là chính sách rõ và đã được xác nhận trong đúng phiên bản.
2. **Đặt cửa theo bằng chứng:** A có thể nhận trước thực thu nhờ AU-A; B cần TR-B; C nhận theo chính sách tín nhiệm/thu hộ của nhà bán. Không ép ba đường vào một điều kiện “đã trả”.
3. **Theo dõi nghĩa vụ ở đúng phần:** COD chia F1/F2 không chia nhân đôi tổng đơn. Một phần đã giao, phần chưa thu và phần trả được giải thích riêng.
4. **Không cho tiền đảo ngược quyền hàng:** một khoản đến muộn không có quyền lấy bình đã được cấp hợp lệ cho người khác. Phục hồi là quyết định mới với nguồn còn khả dụng, không sửa quá khứ.
5. **Khép hậu mãi theo cả hàng và tiền:** nhận trả, chất lượng và hoàn có chứng từ riêng; một sự kiện không làm thay nhiệm vụ của hai luồng còn lại.

## 9. Nguồn số dư, trả nhiều nguồn và bên thứ ba

### 9.1. Số dư đã nạp không mặc nhiên là giảm giá

Giả định số dư W là tiền khách đã nạp, được dùng như một nguồn trả tiền, không phải điểm tặng. Với nghĩa vụ 750.000, khách dùng W 100.000 và thẻ 650.000. Tổng giá đơn vẫn 750.000; phần còn phải trả chỉ giảm khi từng nguồn được xác nhận theo quy ước.

| Nguồn | Nghĩa vụ được giao | Đã xác nhận sử dụng/thu | Còn thiếu |
| :--- | ---: | ---: | ---: |
| Số dư W | 100.000 | 100.000 | 0 |
| Thẻ P | 650.000 | 0, lần thử chưa rõ | 650.000 |
| Tổng | 750.000 | 100.000 | 650.000 |

Không được coi “một nguồn thành công” là đủ tiền, cũng không tự trừ lại W khi thử lại thẻ. Nếu phải dừng mua, theo dõi nghĩa vụ giải tỏa hoặc hoàn từng nguồn theo trạng thái thực tế và quy định đã chốt. Không hoàn thẻ cho 100.000 chưa từng thu từ thẻ chỉ vì đó là phương thức hiện đang hiển thị.

Chính sách chia hoàn về nguồn có thể khác nhau. BA cần xác định và lưu căn cứ phân bổ trước khi xử lý trả một phần, bảo đảm tổng hoàn không vượt quyền được duyệt và giới hạn từng nguồn thu. Không lấy tỷ lệ tùy thời điểm làm mất khả năng giải thích lại một lần trả cũ.

### 9.2. Điểm, phiếu và tiền không cùng bản chất

Một phiếu khuyến mại có thể giảm giá; một phiếu giá trị đã trả trước có thể là nguồn thanh toán; điểm có thể được mô hình hóa theo một trong các cách tùy chương trình. Phải nêu bản chất và quy tắc trước khi đưa vào công thức. Cùng tên “ví” hoặc “voucher” không đủ kết luận.

Quy tắc hoàn điểm, phục hồi lượt mã và tiền hoàn là ba quyết định khác nhau. Trả một áo 270.000 không mặc định khôi phục toàn bộ mã đã dùng hoặc mở lại hạn mức mua. Nếu có thu hồi ưu đãi thì phải xác định chính sách và cấu phần điều chỉnh rõ, không âm thầm tính lại giỏ bằng chương trình hiện hành.

### 9.3. Bên thứ ba và lịch khách trả sau

Giả định một bên tài trợ có quyết định chấp thuận trả cho nhà bán theo hợp đồng. Cần phân biệt:

- Khách đã chọn hình thức hay bên thứ ba đã chấp thuận đúng giao dịch?
- Quyết định đó còn hiệu lực và đủ số tiền không?
- Điều kiện nhà bán được thực hiện hàng là gì?
- Sự kiện nào công nhận khoản phải thu/đã thu trong mô hình nghiệp vụ đang dùng?
- Khi hủy hoặc trả, ai điều chỉnh nghĩa vụ với khách, ai trả tiền cho ai và bằng chứng nào khép hồ sơ?

Lịch khách trả cho bên tài trợ không nên được nhập thành nhiều lần thu của nhà bán nếu đó không phải quan hệ hợp đồng thực tế. Một thông báo khách trễ một kỳ cũng không tự xóa lịch sử giao hàng của đơn. Đây là yêu cầu phân tích đối tượng và căn cứ, không phải khuyến nghị tài chính hay mô tả chung cho mọi sản phẩm trả sau.

## 10. Đổi phương thức, sự kiện đến muộn và tác động cạnh tranh

### 10.1. Không chỉ sửa trường phương thức ở đầu đơn

Khách chuyển từ chuyển khoản sang thẻ, hoặc từ thẻ sang COD, trong khi lần cũ chưa rõ có thể dẫn đến hai nguồn tiền cùng tới. Cần một yêu cầu đổi có phiên bản và phạm vi:

| Thành phần | Nội dung phải xác định |
| :--- | :--- |
| Nguồn | Phần thanh toán/phương thức/lần thử cũ nào bị thay? |
| Đích | Phương thức mới có được phép với giỏ, địa bàn và giai đoạn này không? |
| Số tiền | Phần nghĩa vụ chưa đáp ứng là bao nhiêu; có giá/phí thay đổi cần xác nhận không? |
| Điều kiện cũ | Đã dừng chắc, còn quyền thu, đã thu hay chưa rõ? |
| Điểm chốt | Quyết định nào công nhận phương thức mới cho phần nghĩa vụ? |
| Kết quả muộn | Nếu nguồn cũ thu thật sau đó thì phân bổ hoặc hoàn tiền thừa ra sao? |
| Chống lặp | Gửi lại cùng yêu cầu đổi trả cùng quyết định, không mở thêm lần thu |

Nếu nguồn cũ chưa rõ, việc cho phép nguồn mới chạy hay phải chờ là chính sách rủi ro cần chốt. Dù cho phép, vẫn phải nhận diện khả năng tiền thừa và kiểm soát cả hai nguồn. Không được dùng “đã đổi phương thức” để bỏ qua khoản thu thật từ nguồn cũ.

### 10.2. Ba kiểu đến muộn cần phân biệt

1. **Bản sao sự kiện đã biết:** cùng khoản thu/hoàn đã được áp dụng; không tạo tác động mới.
2. **Bằng chứng mới về một sự thật cũ:** lần trước chưa rõ nay xác nhận đã thu; cập nhật đúng giao dịch và mở quyết định liên quan.
3. **Đính chính có thẩm quyền:** nguồn sửa kết quả trước; cần quy trình xác minh, dấu vết và xử lý sai lệch, không ghi đè tùy tiện.

Đến muộn không có nghĩa được bỏ; đến sau cũng không có nghĩa có quyền thắng quyết định trước. Ví dụ xác nhận thu có thời điểm nguồn trước hạn giữ nhưng tới sau khi hệ thống đã giải phóng và cấp lại hàng: nhà bán phải xử lý theo chính sách cửa chấp nhận đã công bố, không tự tước quyền của người mua khác dựa trên một đồng hồ ngoài cửa phân xử.

### 10.3. Cạnh tranh hủy, bàn giao và hoàn

Hủy đơn trả trước phải xét phần chưa bàn giao, phần đã thu và phần đã/đang hoàn. Hủy COD phải xét cả chỉ dẫn thu đang trên đường, không chỉ số đã thu bằng 0. Cùng một đơn vị hàng không được đồng thời hủy trước giao thành công và bàn giao hợp lệ nếu hai quyết định loại trừ nhau theo mô hình.

Nếu bằng chứng vận hành thực tế mâu thuẫn với quyết định hiệu lực, ghi ngoại lệ và trách nhiệm giải quyết. Không sửa trạng thái hủy thành chưa hủy để che lỗi, hoặc sửa giao thành chưa giao để khớp tiền. Mục tiêu là giữ sự thật và khép nghĩa vụ còn lại bằng quyết định có căn cứ.

## 11. Đặc tả đầu ra và tiêu chí nghiệm thu

### 11.1. Thông tin tối thiểu trên bản bàn giao

Một kết quả đơn cần phân biệt được:

```text
order_id và phiên bản cam kết
commercial_state + phần hàng còn nghĩa vụ
payment_policy_version
payment_parts[]:
  method, amount, currency, obligation_scope
  attempt_id, evidence_reference, evidence_state
  authorized_amount, captured_or_collected_amount
  refund_due, refund_pending, refund_succeeded
fulfillment_parts[]:
  line, quantity, source, shipment, collection_instruction
exceptions[] + người chịu trách nhiệm + trạng thái xử lý
```

Đây là danh mục khái niệm để bàn giao BA, không phải yêu cầu mọi hệ thống lưu đúng tên trường này. Không thêm số thẻ đầy đủ, mật khẩu, mã xác thực hoặc dữ liệu nhạy cảm chỉ để chứng minh đã thanh toán. Tham chiếu được phép và quyền truy cập theo vai trò thường phù hợp hơn cho vận hành.

`authorized_amount` không cộng vào `captured_or_collected_amount` để thành tổng khách trả. `refund_pending` không vừa tính là đã hoàn vừa giữ hạn mức lần thứ hai. Nếu nhiều nguồn tiền hoặc tiền tệ, phải đối chiếu trong từng phạm vi và quy ước đơn vị; không cộng con số khác đơn vị rồi chọn trạng thái tổng.

### 11.2. Bộ tiêu chí Given–When–Then

| # | Cho trước | Khi | Kết quả cần nghiệm thu |
| ---: | :--- | :--- | :--- |
| 1 | Khách chỉ chọn thẻ | Lưu lựa chọn | Chưa có khoản thu và chưa tự nhận đơn |
| 2 | Chính sách nhận dựa quyền thu; hàng và quyền tiền đều hợp lệ | Chốt nhận | Đơn nhận, thực thu vẫn 0; quyền hàng không bị trừ lần hai |
| 3 | Cửa bàn giao đòi thực thu | Chỉ có quyền thu | Không bàn giao, nêu điều kiện còn thiếu |
| 4 | Khoản thu xác nhận đủ, nhưng quyền hàng đã mất | Xử lý kết quả | Không tự nhận đơn; mở nhánh phục hồi hoặc hoàn theo chính sách |
| 5 | Lần thử thẻ chưa rõ | Khách bấm lại | Không khởi tạo tác động độc lập mù quáng; trả đúng trạng thái phục hồi |
| 6 | Cùng khoản thu nhận hai bản tin | Áp dụng bản thứ hai | Tổng thu và phân bổ không tăng |
| 7 | Hai giao dịch thu thật khác nhau | Cùng gắn một đơn | Giữ cả bằng chứng, nhận diện tiền thừa, không xóa thành bản tin trùng |
| 8 | Chỉ có ảnh chuyển khoản | Nhân viên mở đơn | Chưa ghi thu nếu thiếu căn cứ được công nhận |
| 9 | Chuyển khoản đến thiếu | Đối chiếu | Có phần thu và còn thiếu; cửa đủ tiền chưa đạt |
| 10 | COD hợp lệ và có quyền hàng | Nhận đơn | Được nhận theo chính sách COD, thực thu 0 |
| 11 | F1 COD đã giao nhưng chưa rõ thu | Tổng hợp | Giữ giao và thu là hai trục, không mặc định đã thu |
| 12 | COL-C1/2 đã xác nhận; đối tác chưa chuyển tiền | Hiển thị khách | Không đòi khách trả lần hai; theo dõi đối tác riêng |
| 13 | Dùng W 100.000, thẻ còn chờ 650.000 | Tổng hợp đơn 750.000 | Giá không giảm vì W; còn thiếu đúng 650.000 |
| 14 | Đã thu đủ và duyệt trả một áo theo ca | Tạo nghĩa vụ hoàn | Đúng 270.000, chưa gọi hoàn thành công khi lệnh còn chờ |
| 15 | Đã đổi phương thức; nguồn cũ có khoản thu thật tới muộn | Đối chiếu | Không bỏ tiền thật hoặc tăng hàng; gắn nghĩa vụ và xử lý thừa |
| 16 | Mã mua và cùng nội dung đã chốt | Gửi lại sau hậu mãi | Trả cùng danh tính đơn, tách kết quả tạo gốc khỏi trạng thái tiền/hàng hiện tại |

Mỗi ca kiểm tra phải quan sát cả tác động tích lũy lẫn lịch sử. Một số dư cuối đúng không loại trừ việc từng thu trùng rồi hoàn bù hoặc từng giải phóng nhầm hàng của khách khác.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa có thể bàn giao |
| :--- | :--- | :--- |
| Chọn thẻ là ghi đã thanh toán | Có đơn không có tiền vẫn qua cửa giao | Tách lựa chọn, lần thử, quyền thu và khoản thu có bằng chứng |
| Mọi phương thức dùng chung một cửa nhận đơn | COD bị chặn sai hoặc trả trước nhận khi chưa đủ căn cứ | Lập hồ sơ cửa theo phương thức và phiên chính sách |
| Đếm quyền thu như tiền đã thu | Báo cáo sai; hủy tạo hoàn cho tiền chưa thu | Theo dõi hai đại lượng và thao tác hủy/hoàn riêng |
| Giao COD xong tự ghi thu | Không thấy thiếu thu hộ hoặc thu sai | Giữ sự kiện giao, thu hộ và chuyển tiền đối tác riêng |
| Đối tác chưa chuyển tiền thì đòi khách trả lại | Thu lần hai dù khách có biên nhận hợp lệ | Phân loại nghĩa vụ khách và nghĩa vụ đối tác theo hợp đồng |
| Hai kiện cùng nhận tổng phải thu ở đầu đơn | Khách bị thu 750.000 hai lần | Gắn chỉ dẫn thu hộ theo kiện, kiểm tổng bằng nghĩa vụ |
| Ảnh chuyển khoản thay căn cứ tiền vào | Dễ công nhận sai nguồn/số tiền | Chốt nguồn có thẩm quyền và quy trình xác minh |
| Đổi phương thức bằng sửa một nhãn | Bỏ quên lần cũ đang chạy, phát sinh thu thừa | Yêu cầu đổi có phiên, phạm vi, điểm chốt và nhánh kết quả muộn |
| Gộp mọi khoản cùng đơn thành trùng | Mất dấu tiền thật thứ hai | Chống lặp theo giao dịch/tác động, không chỉ mã đơn và số tiền |
| Dùng số dư như giảm giá rồi lại coi là trả tiền | Nghĩa vụ bị giảm hai lần | Phân loại tiền đã nạp, điểm tặng và ưu đãi trước khi tính |
| Thu muộn là hồi sinh đơn và giữ hàng lại | Lấy quyền của người đã mua hợp lệ sau đó | Phục hồi cần quyền mới; nếu không đạt thì theo dõi hoàn |
| Trạng thái hoàn xong kéo theo nhập hàng bán được | Hàng hỏng được bán lại hoặc hoàn bị chặn sai | Tách quyền hoàn, giao dịch hoàn, nhận trả và kết quả chất lượng |

## Bài thực hành

Các bài sau là các ca riêng. Không mang tiền, quyền hàng hoặc ưu đãi của bài trước sang bài sau.

### Bài 1. Có quyền thu nhưng chưa có tiền

Nhà bán nhận đơn khi có quyền hàng và quyền thu đủ. Bàn giao chỉ khi thực thu đủ. Đơn D1 có nghĩa vụ 620.000; nguồn xác nhận quyền thu 620.000, chưa có khoản thu. Kho đã cấp quyền cho toàn bộ hàng. Phản hồi nhận đơn đến khách bị mất.

Yêu cầu: nêu trạng thái thương mại, tiền, hàng; hành động được và chưa được làm; kết quả khi khách gửi lại cùng lần mua; cách xử lý nếu tác vụ hết hạn giữ tạm cũ chạy sau khi đơn đã nhận.

<details>
<summary>Tự đối chiếu bài 1</summary>

D1 có thể đã được chấp nhận nếu quyết định nhận được lưu với đủ căn cứ. Tiền là có quyền thu 620.000, thực thu 0, không phải đã thanh toán. Quyền hàng chuyển sang bảo vệ cam kết theo mô hình, không giữ thêm. Kho được chuẩn bị nếu chính sách cho phép, chưa được bàn giao vì thiếu thực thu. Gửi lại cùng lần mua trả cùng D1/kết quả gốc, không tạo đơn hoặc lần thu độc lập. Tác vụ dọn giữ tạm cũ phải nhận ra quyền đã chuyển/phiên đã thay, không giải phóng quyền của đơn. Nếu chưa xác định được quyết định nhận đã lưu hay chưa thì trước hết phục hồi bằng chứng, không tự suy từ việc khách không thấy phản hồi.

</details>

### Bài 2. Giao COD tách và báo cáo chuyển tiền

Đơn D2 có hai kiện. Chỉ dẫn F1 thu 380.000, F2 thu 220.000. Có xác nhận giao cả hai kiện. Thu hộ F1 được xác nhận 380.000; thu hộ F2 chưa rõ. Đối tác đã chuyển về nhà bán 300.000 của F1, chưa giải thích phần còn lại. Một bản tin F1 cùng giao dịch được gửi lại.

Yêu cầu: tính tiền đã thu có bằng chứng, phần chưa xác định và khoản đối tác còn phải chuyển theo dữ kiện; nêu điều không được kết luận; tác động của bản tin lặp; đề xuất hai ngoại lệ phải theo dõi riêng.

<details>
<summary>Tự đối chiếu bài 2</summary>

Có bằng chứng thu khách 380.000, không phải 600.000. F2 còn 220.000 chưa rõ thu; không kết luận khách chưa trả hay đã trả nếu chưa có nguồn. Với 380.000 đã được xác nhận ở F1 và chuyển về 300.000, còn 80.000 cần theo dõi theo hợp đồng và đối chiếu, không tự suy là một khoản phí vì đề chưa cho căn cứ phí. Bản tin lặp không tăng thu F1. Theo dõi ngoại lệ F2 giao nhưng thu chưa rõ và sai lệch/chưa chuyển 80.000 của F1 riêng. Không đòi khách F1 trả thêm 80.000 chỉ do đối tác chuyển thiếu. Trạng thái giao đủ được giữ như bằng chứng vận hành; trạng thái tiền vẫn chưa đủ thông tin để khép.

</details>

### Bài 3. Hai nguồn và trả một phần

Đơn D3 gồm hai áo giá 250.000 mỗi chiếc, giảm đã chốt tổng 50.000 chia đều hai áo, phí giao không hoàn 20.000. Dùng số dư tiền đã nạp 100.000 và thẻ cho phần còn lại. Cả hai nguồn đã xác nhận đủ. Khách trả một áo đủ điều kiện; chính sách ca phân bổ khoản hoàn này 50.000 về số dư, phần còn lại về thẻ. Cả hai lệnh hoàn đang chờ, chưa thành công.

Yêu cầu: tính nghĩa vụ đơn, phần thẻ ban đầu, tiền hoàn mỗi nguồn và thu ròng thực tế tại lúc đang chờ so với sau khi cả hai hoàn thành; phân biệt quyền hoàn còn có thể tạo mới với số tiền còn chưa trả xong.

<details>
<summary>Tự đối chiếu bài 3</summary>

Tiền hàng thực trả là 500.000 − 50.000 = 450.000; nghĩa vụ đơn 470.000. Số dư đáp ứng 100.000, thẻ thu 370.000. Mỗi áo thực trả 225.000. Nghĩa vụ hoàn là 225.000, chia số dư 50.000 và thẻ 175.000 theo chính sách đã cho. Khi cả hai lệnh đang chờ, số đã hoàn thành công vẫn 0, nên thu ròng theo dòng tiền thành công còn 470.000; có 225.000 nghĩa vụ đang xử lý, không coi là tiền nhà bán được giữ cuối cùng. Sau khi hoàn thành cả hai, tổng hoàn 225.000, thu ròng 245.000 = áo còn giữ 225.000 + phí 20.000. Không tạo thêm 225.000 nghĩa vụ hoàn độc lập chỉ vì tiền chưa xong: quyền đã được dành cho hai lệnh đang chờ. Phải trừ cả phần hoàn thành công và phần đang giữ hạn mức khi xét lệnh mới cho cùng quyền.

</details>

### Bài 4. Đổi phương thức trong khi nguồn cũ chưa rõ

Đơn D4 chưa được nhận. Nhà bán chỉ nhận khi có quyền hàng và khoản thu đủ 730.000. Chuyển khoản TR4 chưa rõ, khách yêu cầu chuyển sang thẻ. Chính sách cho phép thử thẻ mới nhưng cảnh báo có thể cần xử lý tiền thừa; nội dung mua và giá không đổi. Thẻ P4 thu 730.000 và đơn được nhận, giữ đúng một quyền hàng. Sau đó nguồn xác nhận TR4 thực sự đã thu thêm 730.000. Khách chưa nhận hàng, không yêu cầu mua thêm. Phương án đã duyệt là hoàn khoản thừa từ TR4, giữ đơn thực hiện theo P4.

Yêu cầu: lập bảng nghĩa vụ/thu/phân bổ/thừa/hoàn đang chờ; xác định số đơn và số quyền hàng; viết bốn tiêu chí nghiệm thu cho bằng chứng TR4 muộn, bản tin P4 lặp, hoàn TR4 chưa rõ và phản hồi đổi phương thức cũ đến sau.

<details>
<summary>Tự đối chiếu bài 4</summary>

| Chỉ tiêu | Giá trị sau khi xác nhận cả hai khoản thu |
| :--- | ---: |
| Nghĩa vụ đơn được chấp nhận | 730.000 |
| Thu thật P4 | 730.000 |
| Thu thật TR4 | 730.000 |
| Tổng đã thu | 1.460.000 |
| Phân bổ đáp ứng nghĩa vụ đơn | 730.000 từ P4 |
| Tiền thừa phải xử lý | 730.000 từ TR4 |
| Hoàn thành công trước khi có kết quả | 0 |
| Nghĩa vụ/lệnh hoàn đang xử lý theo phương án | 730.000 |

Chỉ một đơn và một quyền hàng cho lần mua này; tiền thừa không tạo ý định mua hoặc cấp thêm hàng. Bốn tiêu chí có thể là: (1) khi TR4 muộn có bằng chứng thật, ghi thêm khoản thu và hồ sơ thừa, không loại thành bản sao P4; (2) khi P4 lặp cùng giao dịch, tổng thu vẫn 1.460.000, không thêm quyền hàng; (3) khi hoàn TR4 chưa rõ, giữ một nghĩa vụ 730.000 và đối chiếu, không dùng mã hoàn mới để trả lại lần nữa; (4) khi phản hồi đổi phương thức cũ tới sau quyết định mới, giữ lịch sử và không ghi đè phần P4 đã chốt. Khi hoàn TR4 thành công, tổng hoàn 730.000, thu ròng thực tế còn 730.000. Nếu thất bại cuối đã xác minh thì nghĩa vụ vẫn tồn tại và lần thay thế phải gắn cùng nghĩa vụ, không coi thất bại là hết nợ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một nhãn “đã xác nhận” không đủ chứng minh cả đơn đã được chấp nhận và tiền đã thu?
2. Khi quyền thu hết hiệu lực mà chưa có khoản thu, có phải tạo nghĩa vụ hoàn tiền không?
3. Bằng chứng giao COD và bằng chứng thu hộ trả lời hai câu hỏi nào khác nhau?
4. Vì sao không thể chống lặp chỉ bằng cặp mã đơn và số tiền?
5. Khi trả một phần đơn sau khi chương trình ưu đãi đã đổi, phải dựa vào dữ liệu nào để tính hoàn?
6. Vì sao khoản hoàn đang chờ vẫn chiếm quyền hoàn nhưng chưa làm giảm thu ròng theo dòng tiền thành công?

<details>
<summary>Đáp án câu 1</summary>

Nhãn đó có thể chỉ nói yêu cầu đã được tiếp nhận hoặc cam kết bán đã được lưu. Cần bằng chứng riêng về quyết định nhận và khoản thu: thẻ có quyền thu nhưng thực thu 0 hoặc COD đã nhận trước thu đều là các trạng thái hợp lệ theo chính sách, không phải đã có tiền.

</details>

<details>
<summary>Đáp án câu 2</summary>

Không. Chỉ riêng việc quyền thu hết hiệu lực không tạo nghĩa vụ hoàn. Chưa có khoản thu thì chưa có tiền đã thu để hoàn; cần xử lý quyền chưa dùng và điều kiện tiếp tục đơn. Nếu kết quả một lần thu còn chưa rõ, phải đối chiếu trước khi kết luận không có tiền hoặc mở lần thu mới.

</details>

<details>
<summary>Đáp án câu 3</summary>

Bằng chứng giao cho biết phần hàng nào đã đến người nhận theo quy ước; bằng chứng thu hộ cho biết đối tác đã thu bao nhiêu cho chỉ dẫn nào. Một kiện giao xong có thể chưa rõ thu, còn khoản đối tác chuyển tiền về nhà bán là mốc thứ ba, không xóa bằng chứng khách đã trả.

</details>

<details>
<summary>Đáp án câu 4</summary>

Hai giao dịch thật có thể cùng mã đơn và cùng số tiền, đặc biệt khi đổi phương thức trong lúc nguồn cũ chưa rõ. Cần nhận diện bằng chứng giao dịch và tác động đã áp dụng: bản tin lặp không cộng thêm, nhưng khoản thu thật thứ hai phải được ghi nhận và xử lý tiền thừa.

</details>

<details>
<summary>Đáp án câu 5</summary>

Dựa vào phiên bản cam kết mua, phân bổ giá/giảm giá gốc đến đơn vị hàng, chính sách hoàn đã chấp nhận và các quyền hoàn đã dùng hoặc đang xử lý. Chương trình hiện hành không tự thay giá trị chiếc áo đã mua; phục hồi lượt ưu đãi là quyết định riêng với hoàn tiền.

</details>

<details>
<summary>Đáp án câu 6</summary>

Lệnh đang chờ đã dành một phần nghĩa vụ cho xử lý nên không được tạo thêm lệnh độc lập cho cùng quyền. Nhưng chưa có bằng chứng hoàn thành công thì chưa có dòng tiền ra thành công để trừ khỏi thu ròng; báo cáo phải hiển thị khoản đang chờ và số đã hoàn riêng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phương thức có điều kiện hỗ trợ, nguồn bằng chứng, hiệu lực và phiên bản chính sách xác định được.
- [ ] Cửa nhận đơn, chuẩn bị/bàn giao và kết thúc tiền có điều kiện riêng; thử được ca nhận trước thu hợp lệ.
- [ ] Lựa chọn, quyền thu, thực thu, thu hộ, tiền đối tác chuyển và hoàn được ghi nhận thành các sự thật phân biệt.
- [ ] Nghĩa vụ toàn đơn khớp tổng tiền hàng sau phân bổ ưu đãi cộng phí đã chốt; tách kiện không nhân đôi phí hoặc tiền thu.
- [ ] Mỗi khoản thu và chỉ dẫn thu hộ truy được về đúng đơn, dòng/kiện hoặc phần nghĩa vụ, người bán và tiền tệ.
- [ ] Gửi lại cùng yêu cầu và bản tin cùng giao dịch không tăng số đơn, quyền hàng, lượt ưu đãi hoặc dòng tiền.
- [ ] Hai khoản thu thật cùng giá trị vẫn được giữ riêng, phát hiện phần thừa và gắn một phương án giải quyết có người phụ trách.
- [ ] Khoản thu tới khi giữ tạm đã hết không tự lấy tồn đã cấp cho người khác; có nhánh phục hồi bằng quyền mới hoặc hoàn.
- [ ] Đổi phương thức khi nguồn cũ chưa rõ có chính sách rủi ro, phạm vi chốt và cách xử lý bằng chứng cũ tới muộn.
- [ ] COD giao nhưng chưa rõ thu và đối tác chậm chuyển tiền là hai ngoại lệ; không tự đòi khách đã trả phải trả lần nữa.
- [ ] Trả một phần tính theo đơn vị hàng và phân bổ gốc; tổng hoàn thành công cộng phần đang dành quyền không vượt quyền được duyệt.
- [ ] Mỗi ca nghiệm thu kiểm cả lịch sử lẫn số dư cuối; quyền hoàn, kết quả hoàn và chất lượng hàng trả không kéo trạng thái thay nhau.

## 12. Cách sử dụng kết quả phân tích trong một yêu cầu mới

Khi có đề nghị thêm phương thức trả tiền, đừng chỉ thêm một lựa chọn trên màn hình. Hãy đi từ hồ sơ hành vi đến các cửa trạng thái:

1. Xác định chính xác nguồn nào chứng minh quyền thu, thu thật, thu hộ và hoàn.
2. Chốt điều kiện nhận đơn, điều kiện chuẩn bị/bàn giao và điều kiện kết thúc tiền riêng.
3. Liên kết từng nguồn tiền với nghĩa vụ, từng chỉ dẫn thu với phần hàng và phiên bản cam kết.
4. Đặc tả thiếu, thừa, chưa rõ, đổi phương thức và kết quả muộn trước khi chọn nhãn.
5. Kiểm chứng đơn, quyền hàng, lượt ưu đãi và dòng tiền riêng khi yêu cầu hoặc thông báo lặp.
6. Dựng được đường đi từ một áo được trả đến phân bổ gốc, quyền hoàn, nguồn hoàn và kết quả cuối.

Một trạng thái hữu ích không chỉ cho biết “đang chờ”. Nó phải nói được **đang chờ bằng chứng hoặc quyết định nào, điều gì đã chắc chắn, ai còn nghĩa vụ và thao tác nào hiện được phép**. Phương thức trả tiền tác động đến vòng đời đơn qua các điều kiện đó, không qua một phép đổi tên trạng thái giản đơn.

## Tài liệu tham khảo

Các tài liệu sau minh họa hành vi của sản phẩm cụ thể, không thay hợp đồng cửa trạng thái, COD hoặc chính sách hoàn của nhà bán trong bài.

1. [Stripe Docs — Place a hold on a payment method](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method): tra cứu sự khác nhau giữa cấp quyền và thu tiền, hiệu lực quyền thu và giới hạn hỗ trợ theo phương thức.
2. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds): tra cứu hủy trước khi hoàn tất, hoàn toàn bộ/một phần, giới hạn hoàn và các kết quả hoàn đang chờ hoặc thất bại.
3. [Shopify Help Center — Manual payment methods](https://help.shopify.com/en/manual/payments/manual-payments): đối chiếu phương thức thủ công như chuyển khoản/COD và việc phân biệt đặt đơn với ghi nhận đã nhận tiền trong Shopify.
