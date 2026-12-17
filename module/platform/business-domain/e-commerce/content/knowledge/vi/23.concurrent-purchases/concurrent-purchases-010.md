# Nghiệm thu sản phẩm cuối với yêu cầu lặp, hết hạn và kết quả đến muộn

> **Trọng tâm bài học:** Nghiệm thu quyền nhận sản phẩm cuối bằng lịch tác động và bằng chứng riêng cho đơn, hàng, ưu đãi và tiền khi có gửi lại, hết hạn và kết quả muộn. **Nguyên tắc cốt lõi:** Kiểm chứng bất biến tại từng điểm chốt lẫn việc khép nghĩa vụ, không dùng một mã đơn hoặc số dư cuối đúng để che tác động trùng và cam kết chồng lấn.

## Mục tiêu học tập

- Thiết kế dữ kiện, điểm gián đoạn và lịch xen kẽ đủ để tái hiện tranh chấp món cuối.
- Phân biệt lần xác nhận, thao tác, lần truyền, phiên quyền và giao dịch khi đối chiếu tác động lặp.
- Tính và kiểm chứng quyền hàng, lượt ưu đãi, thu–hoàn ở cả mốc trung gian và kết quả cuối.
- Xây dựng tiêu chí cho cạnh tranh nhận–hết hạn, phản hồi mất, nội dung thay đổi và khoản thu đến muộn.
- Bàn giao kết luận đạt, không đạt hoặc chưa đủ bằng chứng kèm đường truy vết và nghĩa vụ còn mở.

## 1. Đích nghiệm thu: một sản phẩm không được hứa cho hai người cùng lúc

Một bài kiểm thử cho hai khách cùng mua món cuối thường kết thúc bằng câu hỏi: “Có tạo ra hai đơn không?”. Câu hỏi này cần thiết nhưng chưa đủ. Hệ thống có thể chỉ tạo một đơn mà vẫn giữ tồn hai lần, trừ hai lượt mã, khởi tạo hai khoản thanh toán, hoặc trả lại chiếc đã thuộc về khách khác khi một công việc hết hạn chạy muộn.

Bài học này hướng dẫn xây dựng bộ nghiệm thu nghiệp vụ cho một nguồn hàng chỉ còn một đơn vị, trong khi yêu cầu có thể được gửi lại, phản hồi có thể mất, quyền giữ có thể hết hạn và kết quả thanh toán có thể tới muộn. Sản phẩm cần bàn giao không phải một danh sách nhãn trạng thái. Đó là **dữ kiện đầu vào, lịch xen kẽ sự kiện, kết quả được phép và bằng chứng đối chiếu riêng cho đơn, hàng, ưu đãi và tiền**.

Người phân tích phải chứng minh được cả hai mặt:

- **An toàn:** không có thời điểm hai cam kết đang hiệu lực cùng dùng một đơn vị; yêu cầu lặp không sinh thêm tác động; tiền không bị hoàn hai lần.
- **Khép nghĩa vụ:** hồ sơ chưa rõ có đường phục hồi; khách đã bị thu nhưng không nhận được cam kết có kết quả xử lý tiền; việc hết hạn không bị bỏ quên khiến hàng mắc kẹt mãi.

Hai mặt không thay thế nhau. Giữ mọi yêu cầu ở “đang xử lý” có thể tránh bán vượt nhưng không phải kết quả nghiệm thu đạt. Ngược lại, giải phóng mọi quyền ngay khi màn hình báo lỗi có thể làm số tồn đẹp hơn nhưng phá cam kết của đơn đã được chấp nhận.

Mọi mã, giá, mốc và chính sách trong bài là dữ liệu giả định của một bộ kiểm thử. Chúng phải được thay bằng chính sách đã chốt của sản phẩm thực tế; không xem thời hạn giữ hàng hoặc cách hoàn phí trong bài là quy tắc chung cho mọi cửa hàng.

## 2. Chốt hợp đồng nghiệp vụ trước khi chọn ca kiểm thử

Nếu chưa chốt các quyết định dưới đây, cùng một kết quả có thể bị nhóm kho coi là đúng và nhóm chăm sóc khách hàng coi là sai.

| Quyết định | Chính sách dùng trong bộ nghiệm thu này | Điều phải kiểm chứng |
| :--- | :--- | :--- |
| Khi nào cửa hàng nhận cam kết? | Sau khi có đủ quyền hàng hợp lệ, giá và ưu đãi đúng bản khách xác nhận, cùng điều kiện tiền của mô hình trả trước | “Đã tiếp nhận yêu cầu” chưa phải “đã nhận đơn” |
| Giữ ở đâu? | Giữ tạm cho lần xác nhận mua; khi nhận đơn, chuyển thành quyền theo đơn | Không nhả rồi tranh lại một cách để lộ khoảng trống khi chuyển |
| Có nhận một phần giỏ không? | Không trong ca chính; phải đủ toàn bộ giỏ đã xác nhận | Không âm thầm bỏ món cuối nhưng vẫn báo đặt thành công |
| Thời hạn giữ tạm | Từ 10:00:00 đến trước 10:10:00 theo đồng hồ có thẩm quyền | 10:10:00 không còn nằm trong khoảng hiệu lực của quyền tạm |
| Ai quyết định khi hai thao tác cạnh tranh? | Cửa phân xử có thẩm quyền trên cùng nguồn và đúng phiên quyền | Không dùng thứ tự hai điện thoại nhận phản hồi |
| Nếu đã nhận đơn trước hạn? | Quyền theo đơn không còn bị tác vụ hết hạn của quyền tạm thu hồi | Sự kiện cũ không phá quyền mới |
| Nếu hết hạn thắng rồi tiền tới? | Không tự phục hồi; xác minh tiền và giải quyết theo quyết định dừng đã chốt | Khoản thu không cho phép lấy hàng từ khách khác |
| Khi yêu cầu được gửi lại? | Cùng lần xác nhận và cùng nội dung trả về cùng quyết định gốc | Không tạo thêm đơn, giữ hàng hoặc lượt mã |
| Khi cùng mã nhưng nội dung đổi? | Báo xung đột, không dùng yêu cầu này để sửa đơn hoặc sửa quyền cũ | Không tự chuyển sang mua mới |
| Hoàn tiền cho ca dừng trước nhận đơn | Hoàn đủ khoản đã thu của ca, kể cả phí giao chưa được thực hiện | Một nghĩa vụ hoàn, có thể có nhiều lần thử nhưng không chi trùng cùng phần tiền |

**Khoảng hiệu lực và thứ tự phân xử là hai điều khác nhau.** Một công việc dọn hàng chạy sau 10:10 không có nghĩa quyền tạm vẫn còn hiệu lực tới lúc công việc chạy. Tuy vậy, nếu đơn đã được nhận hợp lệ trước đó, công việc dọn phải nhận ra quyền tạm đã chuyển trạng thái và không còn là đối tượng được nhả.

Để thử đúng sát hạn, bộ nghiệm thu cần kiểm soát mốc có thẩm quyền hoặc có bằng chứng tương đương. Chỉ cho hai người bấm nút “gần như cùng lúc” rồi nhìn đồng hồ trên video không đủ kết luận điều kiện nào đã được đánh giá tại điểm chốt.

## 3. Bộ dữ kiện và các đối tượng phải giữ riêng

### 3.1. Nguồn hàng, giỏ và giá đã xác nhận

Cửa hàng có một kho K1, chỉ bán hàng đạt chất lượng. Không có tồn dự phòng, hàng sắp về hay quyền giữ của khách khác trước khi bắt đầu mỗi ca độc lập.

| Mã hàng | Tồn vật lý đạt chất lượng ban đầu | Đang giữ ban đầu | Khả dụng ban đầu | Giá một đơn vị |
| :--- | ---: | ---: | ---: | ---: |
| AO-X | 4 | 0 | 4 | 300.000 |
| BINH-Y | 1 | 0 | 1 | 200.000 |

An xác nhận giỏ phiên bản V7 gồm hai AO-X và một BINH-Y. Mã ưu đãi SALE10 giảm 10% cho cả hai mã hàng của An, không có ngưỡng tiền tối thiểu khác trong ca; bộ kiểm thử chỉ còn một lượt toàn cửa hàng có thể cấp. Sau khi nhận đơn, trả một phần không thu hồi giảm giá của phần giữ và không cấp lại lượt mã theo chính sách giả định này. Khách Bình mua một BINH-Y, không dùng mã.

| Thành phần | An, lần xác nhận PI-A | Bình, lần xác nhận PI-B |
| :--- | ---: | ---: |
| Tiền hàng trước giảm | 800.000 | 200.000 |
| Giảm đã chốt nếu nhận toàn bộ giỏ | 80.000 | 0 |
| Tiền hàng sau giảm | 720.000 | 200.000 |
| Phí giao đã đồng ý | 30.000 | 20.000 |
| Tổng phải trả | 750.000 | 220.000 |

Phân bổ giảm của PI-A: dòng hai áo nhận 60.000, dòng bình nhận 20.000. Mỗi áo thực trả 270.000; bình thực trả 180.000. Tổng giảm xuống dòng bằng 80.000. Tách kiện sau khi nhận đơn không làm chia lại giá, tính lại mã hoặc nhân đôi phí giao.

Ca chính dùng phương thức trả trước và giả định đã thu đủ là một điều kiện nhận đơn. Các ca COD hoặc chỉ được cấp quyền thu là ca biến thể riêng, không đổi nghĩa “đã thu” của ca chính.

### 3.2. Danh tính để truy vết

| Đối tượng | Mã minh họa | Ý nghĩa và giới hạn |
| :--- | :--- | :--- |
| Lần khách xác nhận mua | PI-A | Danh tính ý định mua đã xác nhận; không đổi vì mạng gửi lại |
| Bản nội dung đã đồng ý | V7 | Dòng hàng, số lượng, địa chỉ/phương án giao, tổng tiền và điều kiện liên quan |
| Khóa thao tác tạo | CREATE-A | Nhận diện thao tác tạo của PI-A trong phạm vi cửa hàng và chủ thể đã xác minh |
| Lần truyền | SEND-A1, SEND-A2 | Các lần gửi có thể khác nhau nhưng cùng thuộc CREATE-A |
| Quyền giữ tạm | HOLD-A, phiên 1 | Giữ hai áo và một bình; có hạn, chủ sở hữu và phạm vi nguồn |
| Quyền ưu đãi | COUPON-A | Một lượt SALE10 được giữ cho PI-A; khác kết quả giảm giá đã tính |
| Khoản thu | PAY-A | Giao dịch tiền thực tế; nhiều thông báo không tạo nhiều khoản thu |
| Đơn đã chấp nhận | O-A | Chỉ hình thành khi cửa nhận đơn hợp lệ theo mô hình ca |
| Quyền theo đơn | ALLOC-A | Bảo vệ lượng chưa xuất của O-A; được kế thừa từ quyền tạm, không giữ thêm |
| Nghĩa vụ hoàn | REFUND-DUE-A | Căn cứ phải trả lại tiền; khác từng lệnh hoặc lần thử hoàn |
| Giao dịch hoàn | RF-A | Kết quả dòng tiền gắn khoản thu và nghĩa vụ cụ thể |

Trong bộ kiểm thử này, mã hồ sơ tiếp nhận PI-A có thể tồn tại trước đơn, nhưng không được tính là một đơn đã nhận. Khi triển khai có bản nháp mang số đơn từ sớm, báo cáo phải tách **bản ghi kỹ thuật** và **cam kết đã nhận**; không đổi cách đếm giữa các ca để làm kết quả đạt.

Khóa chống lặp không phải mật khẩu truy cập hồ sơ. Một người biết CREATE-A nhưng không có quyền với PI-A không được xem đơn, địa chỉ hoặc kết quả tiền của An.

## 4. Các bất biến và số đối chiếu cần theo dõi

### 4.1. Quyền hàng không chồng lấn

Với BINH-Y trong K1, không có nhập, xuất hoặc thay đổi chất lượng ở giai đoạn tranh quyền:

```text
Tổng quyền hàng hiệu lực trên BINH-Y không vượt 1.
Khả dụng = 1 − tổng lượng quyền hiệu lực.
Khả dụng không được âm và không được tăng chỉ vì nhận thông báo lặp.
```

“Quyền hiệu lực” gồm phần giữ tạm và phần bảo vệ theo đơn, nhưng **cùng một lượng được chuyển tiếp chỉ tính một lần**. Nếu ALLOC-A là hình thức kế thừa HOLD-A, không cộng cả hai vào tổng đang giữ. Nếu hệ thống thể hiện hai bản ghi, phải có quan hệ thay thế và hiệu lực rõ ràng.

Khi xuất hàng, tồn vật lý và phần quyền chưa xuất cùng giảm theo chứng từ. Không giảm khả dụng thêm lần nữa chỉ vì chuyển từ giữ sang xuất. Khi hủy phần chưa xuất, giải phóng đúng phần quyền còn hiệu lực; không tạo thêm tồn vật lý. Khi nhận hàng trả, tăng tồn vật lý theo chứng từ nhận; chỉ tăng nguồn bán khi có kết quả chất lượng và quyết định nhập bán lại.

### 4.2. Một lần mua, một tập tác động nghiệp vụ

Với PI-A và V7 được nhận thành công, các bản gửi lặp không làm thay đổi các chỉ tiêu sau:

| Chỉ tiêu | Kết quả gốc | Sau các bản gửi lại hợp lệ |
| :--- | :--- | :--- |
| Số đơn đã chấp nhận của PI-A | 1 | 1 |
| Số lượng bình được bảo vệ cho PI-A | 1 | 1, không thành 2 |
| Số lượng áo được bảo vệ cho PI-A trước xuất | 2 | 2, không thành 4 |
| Số lượt SALE10 đã sử dụng bởi PI-A | 1 | 1 |
| Tổng khoản thu thành công của PI-A | 750.000 | 750.000, nếu chỉ lặp thông báo của PAY-A |
| Phí giao khách phải trả | 30.000 | 30.000 |

Không được suy “một mã đơn” ra “một tác động”. Một lỗi thực tế là yêu cầu đầu tạo O-A và giữ đủ hàng, yêu cầu gửi lại tìm được O-A nên không tạo đơn nữa nhưng vẫn chạy giữ hoặc trừ mã lần thứ hai.

Ngược lại, nếu có bằng chứng hai **giao dịch thu thật khác nhau**, không được che khoản thu thừa bằng cách gộp chúng thành một chỉ vì chúng cùng số tiền. Bộ nghiệm thu phải phát hiện tiền thừa và có nghĩa vụ giải quyết riêng.

### 4.3. Tiền và nghĩa vụ phải cùng có căn cứ

Với một khoản thu gốc:

```text
Hoàn thành công lũy kế không vượt tiền đã thu được phép hoàn.
Hoàn thành công + hoàn đang xử lý không vượt tổng giá trị quyền hoàn đã được duyệt cho cùng nghĩa vụ.
Thu ròng thực tế = thu thành công − hoàn thành công.
```

Khi RF-A đang chờ hoặc chưa rõ, thu ròng thực tế chưa giảm theo số hoàn dự kiến. Màn hình có thể cho biết còn phải hoàn 750.000, nhưng không được nói khách đã nhận tiền. Cùng một RF-A được báo thành công nhiều lần vẫn chỉ giảm thu ròng một lần.

Nếu một lần thử thất bại cuối cùng đã được xác minh và được phép thử thay thế, lần thử mới phải bám cùng nghĩa vụ và không còn lệnh nào đang có khả năng trả cùng phần tiền. Hết thời gian chờ phản hồi không phải bằng chứng thất bại cuối cùng.

## 5. Thiết kế lịch xen kẽ có thể lặp lại

Một ca cạnh tranh cần chỉ rõ **điểm gián đoạn**, không chỉ ghi “cho hai khách đặt đồng thời”. Lịch dưới đây mô tả các điểm nghiệp vụ có thể quan sát; nó không bắt buộc lựa chọn công nghệ khóa hay cơ sở dữ liệu nào.

```mermaid
flowchart TD
    A["Khởi tạo độc lập nguồn một chiếc và bản xác nhận"] --> B["Dừng hai yêu cầu trước cửa phân xử"]
    B --> C["Ghi quyết định có thẩm quyền và phiên quyền"]
    C --> D{"Nhận đơn hay hết hạn thắng?"}
    D -- "Nhận hợp lệ" --> E["Chuyển quyền sang đơn không trừ chồng"]
    D -- "Hết hạn trước nhận" --> F["Nhả đúng phần còn hiệu lực và chốt dừng"]
    E --> G["Gây mất phản hồi và gửi lại cùng nội dung"]
    G --> H["Đối chiếu cùng đơn, quyền, lượt mã và khoản thu"]
    H --> I["Cho tác vụ hết hạn phiên cũ tới sau"]
    I --> J["Giao, trả một phần và hoàn theo phân bổ gốc"]
    F --> K["Cho khách khác giữ rồi nhận tiền người đầu tới muộn"]
    K --> L["Bảo vệ quyền khách mới và giải quyết nghĩa vụ tiền"]
    J --> M["Kiểm bất biến ở mọi mốc và các nghĩa vụ cuối"]
    L --> M
    M --> N{"Đủ bằng chứng và không vi phạm?"}
    N -- "Có" --> O["Kết luận đạt đúng phạm vi đã thử"]
    N -- "Không" --> P["Ghi mốc sai đầu tiên hoặc bằng chứng còn thiếu"]
```


Tại mỗi điểm, người thử cần biết thao tác nào đã thực sự có hiệu lực. Ví dụ:

- Dừng trước cấp quyền: chưa khách nào được coi là có hàng.
- Dừng sau cấp quyền nhưng trước trả phản hồi: nguồn đã bị giữ dù khách chưa biết.
- Dừng sau khi nhận đơn nhưng trước trả kết quả: O-A đã tồn tại; lặp yêu cầu phải tìm về O-A.
- Dừng sau nhả quyền nhưng trước trả phản hồi: hàng có thể đã được khách khác giữ; không được nhả thêm khi người đầu thử lại.
- Dừng sau khi gửi lệnh hoàn nhưng chưa có kết quả: cần đối chiếu cùng giao dịch, không tạo lệnh mới theo cảm giác chờ lâu.

Đối với ca không ưu tiên khách nào, chấp nhận An hoặc Bình thắng đều có thể đúng. Điều bắt buộc là tổng quyền không vượt nguồn và kết quả thua được giải thích nhất quán. Đối với ca cần kiểm tra hậu quả của một thứ tự cụ thể, bộ dữ kiện phải sắp thứ tự có thẩm quyền hoặc lưu bằng chứng thứ tự đó.

Một bản ghi kiểm thử tối thiểu nên có:

| Nhóm bằng chứng | Nội dung cần giữ |
| :--- | :--- |
| Dữ kiện gốc | Tồn đầu theo nguồn, ưu đãi còn lại, bản xác nhận, chính sách hạn và tiền |
| Lịch tác động | Sự kiện nào được tiếp nhận, tác động nào đã chốt, điểm gián đoạn ở đâu |
| Danh tính | PI, bản nội dung, khóa thao tác, lần truyền, quyền hàng, giao dịch tiền |
| Quyết định | Nhận, từ chối, đang xử lý, xung đột, hết hạn hoặc cần đối chiếu |
| Số dư và lịch sử | Trước/sau từng tác động cùng tham chiếu nguồn |
| Phản hồi và thông báo | Nội dung khách nhận, phiên kết quả, đối tượng và thời điểm liên quan |

Chỉ cần giữ dữ liệu đủ cho nghiệm thu và che thông tin không cần thiết. Không đưa số thẻ đầy đủ, mật khẩu hoặc dữ liệu cá nhân thật vào bộ thử.

## 6. Ma trận nghiệm thu yêu cầu lặp và phản hồi mất

Mỗi hàng dưới đây bắt đầu từ trạng thái đầu phù hợp, không chạy liên tiếp một cách vô thức rồi dùng số cuối của ca trước làm số đầu của ca sau.

| Mã | Lịch hoặc biến thể | Kết quả được phép | Kết quả phải bắt lỗi |
| :--- | :--- | :--- | :--- |
| R01 | CREATE-A/V7 gửi hai lần trước khi có quyết định | Một thao tác gốc đang xử lý; lần sau liên kết cùng hồ sơ, không thực hiện thêm | Hai lần cùng giữ BINH-Y, hai lượt mã hoặc hai lần khởi tạo thu độc lập |
| R02 | O-A đã nhận, phản hồi bị mất; gửi lại CREATE-A/V7 | Trả quyết định tạo gốc gắn O-A; có thể kèm trạng thái hiện tại được phân biệt | Tạo O-A2 vì khách chưa thấy O-A |
| R03 | Giữ đã thành công nhưng phản hồi cấp quyền mất | Khôi phục hoặc đối chiếu HOLD-A; không giữ thêm | Khả dụng áo từ 2 về 0 do giữ hai lần |
| R04 | Dùng CREATE-A nhưng gửi giỏ V8 giảm còn một áo | Báo xung đột nội dung; bảo toàn V7 và tác động đã có | Âm thầm sửa quyền/giá/đơn hoặc tự tạo một lần mua mới |
| R05 | Mã truyền mới nhưng vẫn là cùng PI-A/V7, cùng thao tác tạo được nhận diện | Không tạo thêm cam kết cho cùng lần xác nhận | Chỉ dựa vào khác mã truyền để chạy lại toàn bộ nghiệp vụ |
| R06 | An chủ động xác nhận một lần mua mới PI-A2 | Đánh giá nguồn và điều kiện hiện tại cho lần mua mới | Dùng đơn cũ làm kết quả cho một ý định mua mới chỉ vì giỏ giống nhau |
| R07 | Lặp CREATE-A sau khi O-A đã giao một phần hoặc có hoàn | Vẫn nhận diện O-A; không phát sinh tác động tạo, giữ, mã, thu mới | Chạy lại tạo đơn hoặc trả một ảnh cũ như thể đó là toàn bộ tình hình hiện tại |
| R08 | Người không có quyền hỏi lại bằng CREATE-A | Không tiết lộ hồ sơ; xử lý theo quyền đã chốt | Khóa chống lặp trở thành đường xem đơn của khách khác |

R05 cần có hợp đồng danh tính thật. Nếu hệ thống chỉ nhận một khóa do khách gửi mà không thể liên kết “mã mới” với cùng ý định, không được tự khẳng định nó sẽ chống được mọi thao tác bằng khóa khác. Người phân tích phải xác định luồng phục hồi có giữ PI-A hay không và kết quả gì xảy ra khi khách chưa biết lần mua cũ đã thành công. Đừng dùng so sánh giỏ hoặc một khoảng thời gian ngắn để tự gộp mọi lần mua của một người.

R06 cũng không có nghĩa lần mua mới chắc chắn thành công. Nếu O-A đã bảo vệ bình cuối, PI-A2 phải bị từ chối món đó theo chính sách trọn giỏ. Khách đồng ý mua thêm không tạo thêm nguồn hàng.

## 7. Ma trận hết hạn và kết quả tới muộn

### 7.1. Các nhánh sát hạn

| Mã | Sự thật tại nguồn có thẩm quyền | Kết quả hàng và đơn | Kết quả tiền và trải nghiệm |
| :--- | :--- | :--- | :--- |
| E01 | Nhận đơn hợp lệ lúc 10:09:59; dọn quyền tạm chạy lúc 10:10:05 | O-A và quyền theo đơn còn hiệu lực; dọn cũ không nhả | Thông báo hết hạn cũ không được nói đơn đã hủy |
| E02 | Chưa nhận đơn, quyền tạm hết hạn lúc 10:10:00 | Không nhận dựa trên HOLD-A phiên 1 đã hết; chỉ phần được phép nhả mới trở về nguồn | Nếu chưa thu thì không tạo khoản hoàn giả |
| E03 | Hết hạn thắng; BINH-Y đã được HOLD-B bảo vệ; PAY-A báo thu tới sau | Không lấy bình của B, không hồi sinh HOLD-A | Theo ca dừng: hoàn đủ PAY-A 750.000; một nghĩa vụ hoàn |
| E04 | Thông báo PAY-A đến lúc 10:12 nhưng bằng chứng tiền ghi nhận trước hạn | Không dùng giờ tiền để tự suy cửa nhận đơn đã thắng; đối chiếu quyết định và hiệu lực quyền | Có thể cần đối chiếu, nhận hoặc hoàn theo đúng nhánh đã chốt, không kết luận từ một timestamp |
| E05 | Gia hạn hợp lệ đã tạo phiên 2, tác vụ hết hạn phiên 1 tới muộn | Không nhả phiên 2 bằng căn cứ phiên 1 | Hiển thị hạn hiện hành; lịch sử lần gia hạn giữ riêng |
| E06 | Lệnh giải phóng quyền đã chốt nhưng phản hồi mất, rồi khách khác giữ | Lặp lệnh giải phóng trả kết quả gốc, không tăng khả dụng lần hai | Khách đầu không được hứa khôi phục quyền cũ vì mới nhận phản hồi |

Không có quy tắc chung “thanh toán xảy ra trước hạn thì luôn nhận đơn”. Trong mô hình đang thử, cần có đủ quyền, đúng bản khách đồng ý và một quyết định nhận hợp lệ. Nếu sản phẩm chọn mô hình khác, phải sửa cả hợp đồng, ma trận và các ca kiểm chứng, không chỉ đổi một câu trên màn hình.

### 7.2. Kết quả lặp, cũ và đính chính

| Tình huống | Điều cần kiểm chứng |
| :--- | :--- |
| Cùng thông báo PAY-A thành công được nhận ba lần | Thu thành công lũy kế chỉ 750.000, không 2.250.000 |
| Thông báo mới nhưng vẫn trỏ cùng PAY-A | Nhận diện cùng giao dịch; không chỉ chống lặp bằng mã thông báo |
| Phản hồi giữ thành công của phiên đã giải phóng đến sau | Bổ sung lịch sử tiếp nhận nếu cần; không tái cấp quyền từ phản hồi cũ |
| Thông báo “đang xử lý” tới sau kết quả thành công đã xác minh | Không làm lùi sự thật tiền hoặc mở lại lệnh thu |
| Đối tác gửi đính chính có căn cứ về kết quả từng được ghi | Mở luồng xác minh/điều chỉnh có truy vết; không bỏ chỉ vì sự kiện đến muộn |
| Cùng RF-A hoàn thành công được báo lại | Hoàn lũy kế không tăng thêm, nghĩa vụ không phát sinh lần nữa |

Một kết quả tới muộn có thể vẫn là sự thật quan trọng. “Không cho sự kiện cũ ghi đè” không có nghĩa được bỏ mọi kết quả muộn. Phải phân biệt bản gửi lặp, sự kiện lịch sử chưa được biết, kết quả hiện hành và đính chính có thẩm quyền.

## 8. Ví dụ hoàn chỉnh: nhận thành công, mất phản hồi rồi dọn hết hạn chạy muộn

### 8.1. Lịch ca chính

Ca này chọn An thắng tại cửa cấp quyền. Đây là một lịch có kiểm soát, không phải chính sách luôn ưu tiên An.

| Mốc | Sự kiện | Kết quả nghiệp vụ đã xác nhận |
| :--- | :--- | :--- |
| A0 | Khởi tạo bộ dữ kiện | AO-X vật lý 4, giữ 0; BINH-Y vật lý 1, giữ 0; SALE10 còn một lượt |
| A1 | CREATE-A/V7 nhận đủ quyền HOLD-A và COUPON-A | Giữ hai áo, một bình, một lượt mã; chưa phải đã nhận đơn |
| A2 | Bình gửi CREATE-B; cửa nguồn xét sau A1 | Không giữ được bình, chưa có O-B; không trừ nguồn âm |
| A3 | PAY-A thành công và cửa nhận đơn chốt lúc 10:09:59 | O-A tổng 750.000; quyền theo đơn kế thừa HOLD-A; SALE10 dùng đúng một lượt |
| A4 | Mất phản hồi thành công cho An | O-A không mất vì phản hồi không tới; hồ sơ khách đang chờ kết quả |
| A5 | CREATE-A/V7 được gửi lại hai lần | Đều nhận diện O-A; không thêm quyền, mã hoặc thu |
| A6 | Tác vụ hết hạn HOLD-A phiên 1 chạy lúc 10:10:05 | Không nhả phần đã chuyển sang quyền O-A |
| A7 | Nhận lại PAY-A và phản hồi giữ cũ | Ghi nhận/đối chiếu cùng nguồn, không cộng tiền hoặc dựng lại quyền |
| A8 | Giao S1: một áo và một bình | Xuất đúng phần; áo còn giữ một, bình không còn phần phải xuất |
| A9 | Giao S2: áo còn lại | Kết thúc thực hiện gốc; giao lũy kế ba đơn vị |
| A10 | Khách trả một áo thuộc S2; nhận và kiểm tra đạt | Giữ lịch sử giao; nhập bán lại một áo bằng chứng riêng |
| A11 | Duyệt và hoàn 270.000 về PAY-A; nhận lại kết quả RF-A | Hoàn một lần, thu ròng 480.000; không xét lại SALE10 của phần giữ |

Mốc A2 giả định hệ thống chưa khởi tạo thu cho Bình khi không có đủ hàng. Mục 9 là nhánh độc lập, trong đó hết hạn của An thắng trước và Bình được nhận đơn. Không cộng số thu hoặc hoàn của nhánh đó vào ca A.

### 8.2. Sổ hàng theo từng mốc

Bảng sau tính quyền tạm và quyền theo đơn theo mô hình kế thừa, không trừ chồng hai tên quyền.

| Sau mốc | Áo vật lý | Áo quyền chưa xuất | Áo khả dụng | Bình vật lý | Bình quyền chưa xuất | Bình khả dụng |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| A0 | 4 | 0 | 4 | 1 | 0 | 1 |
| A1 | 4 | 2 | 2 | 1 | 1 | 0 |
| A3 | 4 | 2 | 2 | 1 | 1 | 0 |
| A5, sau gửi lại | 4 | 2 | 2 | 1 | 1 | 0 |
| A6, sau dọn cũ | 4 | 2 | 2 | 1 | 1 | 0 |
| A8, xuất S1 | 3 | 1 | 2 | 0 | 0 | 0 |
| A9, xuất S2 | 2 | 0 | 2 | 0 | 0 | 0 |
| A10, nhận trả và kiểm tra đạt | 3 | 0 | 3 | 0 | 0 | 0 |

Nếu áo trả về bị cách ly, vật lý vẫn là 3 nhưng chỉ 2 áo bán được, khả dụng vẫn 2. Tiền hoàn có thể vẫn 270.000 theo chính sách nhận trách nhiệm của cửa hàng; kết quả chất lượng và quyền hoàn không được dùng thay nhau.

### 8.3. Sổ tiền và ưu đãi

| Mốc | Thu thành công lũy kế | Hoàn đang xử lý | Hoàn thành công | Thu ròng thực tế | Lượt SALE10 đã dùng |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Sau A3 | 750.000 | 0 | 0 | 750.000 | 1 |
| Sau A5 và A7 | 750.000 | 0 | 0 | 750.000 | 1 |
| RF-A đã gửi, chưa rõ kết quả | 750.000 | 270.000 | 0 | 750.000 | 1 |
| RF-A thành công | 750.000 | 0 | 270.000 | 480.000 | 1 |
| Kết quả RF-A lặp | 750.000 | 0 | 270.000 | 480.000 | 1 |

Thu ròng cuối ca đối chiếu được với một áo giữ lại 270.000 + bình 180.000 + phí giao không hoàn 30.000 = 480.000. Quyền giữ đã xuất không được phục hồi vì khách trả áo; nguồn bán tăng nhờ chứng từ nhận trả đạt chất lượng, không nhờ phát lại yêu cầu tạo ban đầu.

### 8.4. Bản bàn giao ca A

Một bản nghiệm thu dùng được phải trả lời ít nhất sáu câu hỏi:

1. PI-A tạo đúng O-A nào và theo V7 nào?
2. HOLD-A được chuyển thành quyền theo đơn ở mốc nào, còn lượng nào chưa xuất?
3. Tại sao tác vụ hết hạn phiên 1 không có quyền nhả sau A3?
4. Từng lần truyền lại được gắn về thao tác và kết quả gốc nào?
5. PAY-A và RF-A có bao nhiêu giao dịch thực, khác bao nhiêu thông báo?
6. Ba sổ hàng, tiền và lượt mã có cùng giải thích được hậu quả của trả một phần không?

Ví dụ bản tóm tắt đạt:

> PI-A/V7 được chấp nhận thành O-A lúc 10:09:59 theo quyền hàng đủ và PAY-A 750.000. HOLD-A chuyển quyền theo đơn, không phát sinh lượng khóa thứ hai. Hai bản gửi lại cùng nội dung tìm về O-A; tác vụ hết hạn phiên 1 không nhả quyền đã chuyển. Hai kiện xuất đủ hai áo và một bình. Một áo của S2 được nhận trả đạt, hoàn đúng 270.000 từ phân bổ gốc; RF-A gửi lại không hoàn thêm. Cuối ca áo khả dụng 3, bình khả dụng 0, SALE10 dùng một lượt và thu ròng 480.000.

Bản tóm tắt này chỉ là mục lục bằng chứng. Nó không thay thế các bản ghi nguồn tại từng mốc.

### 8.5. Vì sao chọn bộ bằng chứng này và xử lý nhánh chưa rõ?

1. **Đo cả khoảng hiệu lực quyền, không chỉ đếm đơn:** A1 đã khóa bình trước A3; nếu chỉ bắt đầu đo lúc có O-A, có thể bỏ lọt quyền của Bình chồng lấn trong đoạn tiếp nhận. Bảng trước/sau cùng quan hệ HOLD-A → ALLOC-A chứng minh một lượng được kế thừa, không giữ lại lần hai.
2. **Giữ quyết định gốc cùng trạng thái hiện tại:** A5 cần tìm về O-A, nhưng sau A11 người học vẫn phải thấy lịch giao và hoàn 270.000. Phát lại kết quả tạo chứng minh chống tạo trùng; nó không được xóa hoặc thay bằng ảnh cũ của hậu mãi.
3. **Tách sổ tiền khỏi lượt mã và số lượng:** PAY-A bị báo lại không phải khoản thu mới, còn việc trả một áo không cấp lại SALE10 trong chính sách ca. Ba sổ độc lập cho phép phát hiện một đơn đúng mã nhưng trừ mã kép hoặc tiền hoàn sai.
4. **Kiểm lịch trung gian trước khi chấp nhận số cuối:** cấm nhả quyền ở A6 dù cuối ca hàng đã giao hết. Nếu không lưu mốc này, hệ thống có thể từng mở bình cho người khác rồi bù về 0 mà báo cáo cuối vẫn trông đúng.

Nhánh ngoại lệ của chính ca A: ở A11, RF-A mất phản hồi hoặc mới đang xử lý thì ghi quyền hoàn 270.000 đang bị lần thử đó sử dụng, chưa ghi hoàn thành công và thu ròng thực tế vẫn 750.000. Khôi phục bằng cùng giao dịch/căn cứ; không tạo một khoản hoàn độc lập chỉ vì khách gửi lại. Khi đã xác minh RF-A thành công, cập nhật thu ròng về 480.000 đúng một lần. Nếu thất bại cuối đã được xác minh, quyết định lần thử thay thế vẫn bám cùng nghĩa vụ và bảo đảm không còn lần thử khác có khả năng chi trùng. Sổ hàng A10 không bị lùi vì kết quả hoàn chưa rõ.

Ba kiểm chứng bàn giao cho nhánh này:

- Cho trước RF-A đang chưa rõ, khi nhận lại yêu cầu hoàn, thì cùng quyền 270.000 không bị sử dụng thêm; hồ sơ giữ trạng thái chưa kết luận về kết thúc tiền.
- Cho trước có kết quả thành công đã xác minh, khi nhận hai thông báo khác mã nhưng cùng RF-A, thì hoàn lũy kế vẫn 270.000 và áo khả dụng vẫn 3.
- Cho trước áo được nhận nhưng bị cách ly thay vì đạt, khi đối chiếu cuối, thì vật lý áo là 3, nguồn bán và khả dụng là 2; tiền hoàn theo quyết định đã duyệt, không tự sửa thành giá hiện tại.

## 9. Nhánh độc lập: hết hạn thắng, người khác có hàng, tiền người đầu tới sau

Khởi tạo lại từ dữ kiện đầu, không kế thừa giao, trả hoặc hoàn của ca A.

1. PI-A giữ hai áo và bình nhưng chưa có quyết định nhận đơn trước 10:10:00.
2. Quyền tạm hết hạn, quyết định dừng PI-A có hiệu lực; nhả đúng lượng còn được phép nhả và lượt mã được giữ theo chính sách.
3. PI-B giữ được bình cuối từ nguồn đã tự do, PAY-B 220.000 được xác minh thành công và cửa nhận đơn chốt O-B tổng 220.000.
4. PAY-A 750.000 được xác minh thành công sau đó, trong khi PI-A vẫn là hồ sơ không được nhận thành đơn.
5. Tạo nghĩa vụ REFUND-DUE-A 750.000 theo quyết định dừng. Không lấy BINH-Y khỏi O-B và không tự nhận một đơn An chỉ gồm áo.
6. RF-A thành công 750.000; các bản gửi lại hoặc thông báo lặp không hoàn thêm.

| Chỉ tiêu cuối nhánh | Kết quả |
| :--- | :--- |
| Đơn được nhận từ PI-A | 0 |
| Đơn được nhận từ PI-B | 1, O-B |
| Áo vật lý/đang giữ/khả dụng nếu chưa giao O-B | 4 / 0 / 4 |
| Bình vật lý/đang giữ/khả dụng nếu chưa giao O-B | 1 / 1 / 0 |
| Thu của An / hoàn thành công của An / thu ròng An | 750.000 / 750.000 / 0 |
| Thu thành công của Bình | 220.000 |
| Lượt SALE10 dùng bởi PI-A | 0; không tính giữ tạm đã trả như một lượt dùng cuối |

Nếu RF-A mất phản hồi, kết quả tiền của An chưa khép lại: vẫn phải theo dõi cùng nghĩa vụ 750.000 và cùng lần thử đang chưa rõ. Không vì hàng của Bình đã an toàn mà đánh dấu toàn bộ ca đạt khi tiền của An còn bị bỏ quên.

Nếu nguồn đối chiếu thanh toán gián đoạn, có thể giữ hồ sơ “chờ xác minh” với người chịu trách nhiệm và tiêu chí kết thúc. Không được suy “chưa tìm thấy trong một lần tra” thành “chưa từng thu”, rồi cho phép khách thanh toán lần nữa và tạo khoản thu thật thứ hai mà không nhận diện rủi ro.

## 10. Bộ tiêu chí nghiệm thu có thể thực thi từ dữ kiện

Các tiêu chí sau dùng dạng Cho trước–Khi–Thì để đội kiểm thử chuyển thành ca cụ thể. Mỗi tiêu chí phải có bằng chứng cho cả phản hồi và tác động liên quan.

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC01 | BINH-Y khả dụng 1, hai PI chưa có quyền | Hai yêu cầu cùng tranh nguồn | Chỉ một tổng quyền hiệu lực 1 được cấp; không có khoảng quyền chồng lấn 2 |
| AC02 | HOLD-A giữ đủ trước nhận đơn | Cùng thao tác giữ được gửi lại | Áo giữ vẫn 2, bình giữ vẫn 1; phản hồi liên kết quyền gốc |
| AC03 | O-A đã được nhận nhưng phản hồi mất | CREATE-A/V7 gửi lại | Vẫn chỉ O-A, một lượt mã và khoản thu có căn cứ, không chạy lại tác động tạo |
| AC04 | CREATE-A gắn V7 | Cùng khóa gửi V8 thay lượng áo | Báo xung đột; không sửa hoặc hủy quyền V7 bằng bản gửi này |
| AC05 | Quyền tạm còn hợp lệ và đủ điều kiện nhận | Chuyển quyền sang O-A | Tổng lượng khóa không tăng hai lần và không có lúc để khách khác lấy cùng phần đang chuyển |
| AC06 | O-A đã chốt nhận trước hạn | Dọn quyền tạm phiên cũ chạy | Không tăng khả dụng, không hủy O-A, không gửi thông báo mất hàng sai |
| AC07 | Hết hạn đã thắng và B có quyền bình | PAY-A đến muộn | Không thay chủ quyền bình; tiền của A vào đúng nhánh xác minh và hoàn theo chính sách |
| AC08 | Hàng và tiền ở trạng thái chưa rõ | Khách gửi lại hoặc hỗ trợ nhấn kiểm tra | Không dùng “chưa rõ” như thất bại cuối để cấp/nhả/thu lần nữa |
| AC09 | PAY-A đã ghi thu thành công | Cùng khoản thu được báo bằng mã thông báo mới | Thu lũy kế không tăng; vẫn lưu đủ vết tiếp nhận để đối chiếu |
| AC10 | Quyền đã được giải phóng và khách mới đã giữ | Bản nhả cũ gửi lại | Không tăng khả dụng lần hai, không chạm quyền khách mới |
| AC11 | Có hai giao dịch thu thật cho một PI | Phát hiện cùng số tiền nhưng khác giao dịch | Không gộp để che tiền thừa; xác định nghĩa vụ và xử lý khoản dư |
| AC12 | RF-A đang xử lý toàn bộ quyền hoàn | Người dùng hoặc công việc thử lại | Không tạo một lệnh hoàn độc lập dùng lại phần hạn mức đang được giữ |
| AC13 | RF-A thành công | Nhận lại kết quả thành công | Hoàn lũy kế giữ nguyên; thu ròng và nghĩa vụ không thay đổi lần hai |
| AC14 | O-A đã giao hai áo một bình | Trả một áo theo chính sách ca A | Hoàn 270.000, giữ phân bổ gốc, không tính lại ưu đãi của phần đã nhận |
| AC15 | Nhận trả một áo chưa kiểm tra | Tạo hồ sơ nhận trả | Không tự tăng nguồn bán; kết quả đạt/hỏng quyết định phần được bán lại |
| AC16 | Phản hồi tạo gốc thành công nhưng trạng thái hiện tại đã hủy/hoàn | Khách phục hồi kết quả | Phân biệt quyết định gốc với hiện tại; không nói đơn đang được thực hiện chỉ bằng ảnh cũ |
| AC17 | Một người không có quyền với PI-A | Hỏi bằng khóa hoặc mã yêu cầu biết được | Không lộ dữ liệu, không cho phép sửa/hủy/nhả quyền của A |
| AC18 | Lịch có nhiều tác động trung gian | Đối chiếu cuối ca | Có thể truy từng thay đổi về chứng từ nguồn; số cuối đúng không che vi phạm đã xảy ra giữa chừng |

Một tiêu chí có thể phát hiện nhiều lỗi, nhưng báo lỗi nên chỉ rõ bất biến bị phá và mốc đầu tiên sai. “Số tồn không đúng” khó điều tra hơn “sau lần truyền thứ hai, HOLD-A bị cộng thêm một bình mặc dù chỉ có một thao tác giữ và nguồn vật lý bằng một”.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Hệ quả nghiệp vụ | Cách sửa |
| :--- | :--- | :--- |
| Chỉ đếm một mã đơn cuối ca | Bỏ lọt giữ kép, trừ mã kép và tiền thừa | Đối chiếu đơn, từng nguồn hàng, lượt mã và giao dịch tiền riêng |
| Chỉ chụp số cuối sau khi hệ thống tự bù | Hai người từng cùng được hứa hàng nhưng ca vẫn nhìn có vẻ đạt | Kiểm tra cả lịch sử quyền và thông báo ở điểm trung gian |
| Cố định An phải thắng trong ca không có ưu tiên | Báo lỗi sai chỉ vì lịch chạy khác | Cho phép hai kết quả đối xứng hoặc tạo thứ tự có kiểm soát |
| Coi giờ bấm trên điện thoại là giờ quyết định | Kết luận sai khi mạng chậm hoặc đồng hồ lệch | Dùng bằng chứng tại cửa có thẩm quyền và quy ước sát hạn |
| Dùng lỗi mạng để khẳng định tạo đơn thất bại | Nhả hàng hoặc thu lại dù đơn đã nhận | Truy PI, thao tác, quyền và giao dịch gốc trước khi kết luận |
| Dùng timestamp thanh toán để tự phục hồi quyền | Lấy chiếc đã thuộc khách khác hoặc phá quyết định dừng | Đối chiếu cả cửa nhận đơn, phiên quyền và quyết định tiền |
| Mỗi lần truyền sinh khóa mới | Mất danh tính yêu cầu cũ, khó chứng minh chống tác động lặp | Giữ định danh ý định và thao tác trong luồng phục hồi |
| Gộp mọi giỏ giống nhau thành một lần mua | Chặn lần mua mới hợp lệ hoặc trả sai đơn | Phân biệt sự đồng ý mua mới với gửi lại của ý định cũ |
| Coi mọi sự kiện muộn là rác | Bỏ sót một khoản thu thật cần hoàn hoặc một đính chính quan trọng | Phân loại lặp, lịch sử mới biết, hiện hành và đính chính |
| Thấy hết hạn thì nhả toàn lượng ban đầu | Nhả cả phần đã chuyển quyền hoặc đã xuất | Kiểm tra phiên, lượng còn hiệu lực và chứng từ gốc |
| Hoàn chờ bị coi như tiền đã về | Màn hình và đối soát báo sai, khách còn bị treo tiền | Tách nghĩa vụ, đang xử lý và thành công; kiểm tra lệnh không bị lặp |
| Cộng ca nhận thành công với ca hết hạn thắng | Mất cân đối tiền/hàng do hai lịch độc lập bị trộn | Mỗi nhánh có khởi tạo, sổ và kết quả cuối riêng |

## Bài thực hành

### Bài 1. Số cuối đúng nhưng đã bán vượt trong chốc lát

Nguồn bình có một chiếc, không có nhập hay xuất. Nhật ký ghi: H-A được cấp một; H-B được cấp một; sau đó công việc bù giải phóng H-B. Cuối ca khả dụng 0, chỉ O-A được nhận và chỉ An bị thu tiền.

Yêu cầu:

1. Kết luận ca đạt hay không và chỉ ra mốc vi phạm đầu tiên.
2. Nêu ít nhất ba bằng chứng ngoài số mã đơn cần giữ.
3. Viết một tiêu chí kiểm tra lịch sử và một tiêu chí kiểm tra thông báo cho Bình.

<details>
<summary>Tự đối chiếu bài 1</summary>

Ca không đạt về an toàn quyền hàng: ngay khi H-B được cấp, tổng quyền đang hiệu lực là hai trong khi nguồn chỉ có một. Việc bù sau đó không xóa thời gian hai khách từng có quyền hoặc được hứa cùng hàng.

Cần tối thiểu: lịch tạo/hiệu lực/giải phóng từng quyền; phạm vi nguồn và lượng; bằng chứng quyết định nhận/từ chối; thông điệp khách đã nhận. Nếu có khởi tạo tiền hoặc giữ mã, bổ sung cả các tác động đó.

Tiêu chí lịch sử: “Cho trước nguồn bình một chiếc không biến động, khi xem mọi khoảng hiệu lực quyền A/B, thì tổng quyền không vượt một ở bất cứ khoảng nào”. Tiêu chí thông báo: “Khi B không có quyền thắng, thì không phát hành thông điệp xác nhận có hàng như thể cam kết đã nhận; nếu đã phát sai, ghi lỗi và đường xử lý riêng, không che bằng phản hồi bù sau”.

</details>

### Bài 2. Phản hồi tạo bị mất rồi giỏ được sửa

PI-C/V3 gồm hai cốc 150.000/cái, giảm tổng 30.000 và phí 20.000, tổng đã nhận O-C là 290.000. Phản hồi bị mất. Khách sửa giỏ hiện hành còn một cốc rồi gửi lại cùng khóa CREATE-C với nội dung V4. Sau đó khách gửi lại đúng CREATE-C/V3.

Yêu cầu: nêu kết quả cho mỗi bản gửi lại; số đơn và tác động tiền được phép; cách hiển thị để khách không hiểu nhầm V4 đã được mua. Không tự giả định khách đã phê duyệt hủy một cốc của O-C.

<details>
<summary>Tự đối chiếu bài 2</summary>

CREATE-C/V4 là xung đột nội dung với thao tác đã gắn V3; không sửa O-C, không tự hủy một cốc và không tạo đơn mới. Phản hồi phải nói rõ lần xác nhận cũ đã có kết quả, còn nội dung mới chưa được áp dụng theo luồng này. Chỉ hiển thị chi tiết O-C khi người hỏi có quyền.

CREATE-C/V3 nhận diện O-C và quyết định gốc tổng 290.000, không có khoản thu hoặc quyền giữ mới vì bản gửi lại. Giỏ hiện hành V4 phục vụ một đề nghị mới; nếu khách muốn sửa/hủy O-C phải theo quy trình và điều kiện hiện tại riêng. Nếu muốn mua thêm, cần lần xác nhận mới với nguồn và giá hiện hành, không chuyển đổi ngầm từ xung đột.

</details>

### Bài 3. Hết hạn, khách khác giữ và khoản hoàn chưa rõ

Nguồn sách chỉ còn một. PI-D giữ sách tới trước 15:00, chưa được nhận đơn; hết hạn và quyết định dừng D thắng tại 15:00. E giữ sách sau đó và được nhận đơn. D bị thu 180.000 muộn. Lệnh RF-D 180.000 đã gửi, chưa rõ kết quả. Hỗ trợ đề xuất vừa giữ lại sách cho D vừa tạo RF-D2 để khách khỏi chờ.

Yêu cầu: lập bảng kết quả hàng và tiền được phép; chỉ ra hai rủi ro của đề xuất; xác định điều kiện để hồ sơ D khép lại.

<details>
<summary>Tự đối chiếu bài 3</summary>

| Phạm vi | Kết quả cần giữ |
| :--- | :--- |
| Quyền sách | Tiếp tục bảo vệ quyền E; không phục hồi quyền D đã hết bằng khoản thu muộn |
| Đơn D | Không tự tạo một cam kết mới khi quyết định dừng đang hiệu lực |
| Tiền D | Thu thành công 180.000, nghĩa vụ hoàn 180.000, RF-D chưa rõ; chưa được ghi hoàn thành công |
| RF-D2 | Không tạo lệnh độc lập dùng lại toàn quyền khi RF-D vẫn có khả năng thành công |

Rủi ro thứ nhất là hai cam kết cùng dùng cuốn cuối; rủi ro thứ hai là hoàn 360.000 cho một khoản thu 180.000. D cần được đối chiếu RF-D hoặc xử lý thay thế theo bằng chứng thất bại cuối và quyền cho phép, tới khi đủ tiền được hoàn hoặc có quyết định hợp lệ khác đã chốt với khách. Trạng thái “đã hết hạn giữ” không tự khép nghĩa vụ tiền.

</details>

### Bài 4. Bàn giao ca sát hạn có trả một phần

Khởi tạo độc lập: bốn áo 250.000/cái và một bình 100.000, không dự phòng. F xác nhận hai áo và một bình; giảm 10% toàn tiền hàng, phân bổ 50.000 cho hai áo và 10.000 cho bình; phí 20.000. Quyền tạm hết trước 16:10. Quyết định nhận F thắng hợp lệ lúc 16:09:59, phản hồi mất; công việc dọn tới lúc 16:10:04. Sau hai bản gửi lại, đơn giao đủ; F trả một áo đạt chất lượng, được hoàn đúng thực trả áo, không hoàn phí. RF-F thành công rồi được báo lại.

Yêu cầu:

1. Tính tổng thu, giá trị hoàn, thu ròng và khả dụng áo/bình cuối ca.
2. Nêu kết quả công việc dọn và các bản gửi lại.
3. Viết bốn tiêu chí nghiệm thu cho cửa nhận, chống lặp, hoàn và nguồn hàng trả.
4. Nêu thay đổi cần có nếu áo trả bị cách ly nhưng quyền hoàn vẫn được duyệt.

<details>
<summary>Tự đối chiếu bài 4</summary>

Tiền hàng trước giảm là 600.000; giảm 60.000; sau giảm 540.000; tổng thu 560.000. Mỗi áo thực trả 225.000, bình 90.000. Hoàn một áo 225.000; thu ròng 335.000 = áo giữ 225.000 + bình 90.000 + phí 20.000.

Áo ban đầu bốn, giao hai rồi nhận trả đạt một: vật lý đạt và khả dụng cuối là ba nếu không còn quyền khác. Bình đã giao nên vật lý và khả dụng đều bằng không. Công việc dọn cũ không nhả quyền đã chuyển sang đơn; các bản gửi lại nhận diện một đơn, một lần chuyển quyền, một khoản thu và không làm lại tác động.

Bốn tiêu chí minh họa:

- Cho trước nhận F đã chốt hợp lệ trước hạn, khi dọn quyền tạm tới sau, thì quyền theo đơn không bị nhả và không phát hành thông báo hết hàng sai.
- Cho trước kết quả tạo bị mất phản hồi, khi gửi lại cùng thao tác/nội dung, thì mã đơn, lượng giữ và thu vẫn chỉ một tập tác động gốc.
- Cho trước RF-F thành công 225.000, khi kết quả lặp, thì hoàn lũy kế vẫn 225.000 và thu ròng vẫn 335.000.
- Cho trước nhận trả một áo, khi chưa có kiểm tra đạt, thì nguồn bán không tăng; khi nhập bán lại được xác nhận, mới tăng đúng một từ chứng từ nhận trả.

Nếu áo trả bị cách ly, vật lý cuối vẫn ba nhưng nguồn bán chỉ còn hai, khả dụng hai; một áo thuộc phần không được bán. Tiền hoàn vẫn 225.000 nếu chính sách của ca đã duyệt như vậy. Không dùng kết quả hoàn để suy chất lượng hoặc tăng nguồn bán.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một mã đơn duy nhất và khả dụng cuối bằng 0 chưa đủ chứng minh ca món cuối đạt?
2. “Hết hạn quyền tạm” khác “tác vụ dọn đã chạy” ở điểm nào? Đơn đã nhận hợp lệ trước hạn chịu tác động gì?
3. Hai thông báo mang mã khác nhau cùng nói về PAY-A khác hai giao dịch thu thật như thế nào khi đối chiếu?
4. Vì sao tiền được ghi nhận trước hạn nhưng thông báo tới sau không tự chứng minh cửa nhận đơn đã thắng?
5. Phát lại quyết định tạo gốc có được thay thế việc hiển thị trạng thái giao, hủy và hoàn hiện tại không?
6. Khi nguồn hàng đã an toàn nhưng khoản hoàn vẫn chưa rõ, cần kết luận gì về phần nghĩa vụ tiền của ca?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Số cuối có thể là kết quả sau khi bù một lần giữ kép. Phải kiểm mọi khoảng quyền hiệu lực, lượt mã, giao dịch và thông điệp cam kết để phát hiện mốc vi phạm đầu tiên; bù cuối không xóa lỗi đã xảy ra.
2. Hết hạn là ranh giới hiệu lực theo đồng hồ/chính sách có thẩm quyền; dọn là việc thực hiện nhả phần còn thuộc quyền tạm. Dọn chậm không kéo dài quyền cũ, và dọn phiên cũ không được thu hồi quyền đã chuyển hợp lệ sang đơn.
3. Hai thông báo cùng giao dịch chỉ cung cấp lại bằng chứng cho một tác động tiền. Hai khoản thu thật khác nhau phải được ghi nhận riêng, dù cùng số tiền; nếu vượt nghĩa vụ thì cần giải quyết tiền thừa thay vì gộp mất.
4. Điều kiện tiền chỉ là một đầu vào. Còn phải chứng minh đúng bản xác nhận, đủ quyền hàng và quyết định nhận có hiệu lực; timestamp tiền không được tước quyền món cuối đang thuộc khách khác sau khi quyết định dừng đã thắng.
5. Không. Kết quả gốc dùng để nhận diện thao tác và bảo vệ chống tạo trùng; trạng thái hiện tại giải thích những gì xảy ra sau đó. Trình bày có phân biệt giúp tránh vừa tạo đơn mới vừa làm khách tưởng một đơn đã hủy vẫn đang giao.
6. Chưa kết luận khép nghĩa vụ tiền, dù có thể ghi phần an toàn hàng đã đạt. Cần theo dõi cùng nghĩa vụ và lần thử hoàn đến kết quả có căn cứ; không coi chờ phản hồi là thất bại cuối rồi tạo lệnh chi trùng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi ca có nguồn đầu, lượt mã, bản xác nhận và chính sách thời hạn riêng; hai nhánh độc lập không dùng chung số dư cuối.
- [ ] Chỉ rõ cửa phân xử và bằng chứng thứ tự, không suy người thắng từ thứ tự nhận phản hồi trên thiết bị.
- [ ] Kiểm tổng quyền hiệu lực của BINH-Y không vượt 1 ở mọi khoảng, kể cả trước khi có mã đơn.
- [ ] Chuyển HOLD-A sang ALLOC-A không trừ nguồn hai lần hoặc để hở khoảng quyền cho người khác.
- [ ] Cùng thao tác/nội dung gửi lại vẫn một O-A, một tập quyền và một lượt mã; cùng khóa khác nội dung có kết quả xung đột rõ.
- [ ] Công việc hết hạn phiên cũ không nhả quyền đã chuyển hoặc phiên gia hạn mới.
- [ ] Khoản thu muộn sau quyết định dừng không tự phục hồi đơn hoặc lấy quyền của khách thắng sau đó.
- [ ] Đối chiếu riêng thông báo lặp cùng giao dịch và hai khoản thu thật, không che tiền thừa bằng gộp số.
- [ ] Khi hoàn chưa rõ, giữ đúng hạn mức đang xử lý, chưa giảm thu ròng và không tạo lệnh hoàn độc lập trùng quyền.
- [ ] Ca A giữ tổng thu 750.000, hoàn 270.000, thu ròng 480.000 và một lượt SALE10; nhánh dừng đối chiếu riêng.
- [ ] Hàng trả tăng nguồn bán theo bằng chứng chất lượng; ca A áo đạt có khả dụng 3, áo cách ly chỉ khả dụng 2.
- [ ] Báo cáo nêu mốc sai đầu tiên hoặc bằng chứng còn thiếu; dữ liệu truy vết được che theo quyền và không chứa dữ liệu thẻ thật.

## 11. Hồ sơ kết quả và cách phân loại lỗi

Báo cáo nghiệm thu nên phân biệt kết quả sau:

| Kết quả | Ý nghĩa | Việc tiếp theo |
| :--- | :--- | :--- |
| Đạt | Đủ bằng chứng cho lịch, bất biến và kết thúc nghĩa vụ trong phạm vi ca | Lưu vết đối chiếu, không suy rộng sang ca chưa chạy |
| Không đạt | Có mốc phá điều kiện đã chốt hoặc sai phản hồi/tác động | Ghi mốc đầu tiên sai, dữ kiện tái hiện và chỉ tiêu lệch |
| Chưa kết luận | Thiếu bằng chứng nguồn, đang có kết quả tiền chưa rõ hoặc không kiểm soát được thứ tự cần thử | Nêu bằng chứng còn thiếu và cách đối chiếu, không gọi là đạt |
| Không đúng tiền đề | Nguồn đầu, lượt mã hoặc bản xác nhận không khớp ca | Khởi tạo lại đúng ca; không sửa số mong đợi để khớp kết quả vừa chạy |

Một lỗi nên được mô tả bằng kết quả nghiệp vụ có thể thấy, chẳng hạn:

> Tại ca E06, lệnh nhả thứ hai cùng căn cứ đã làm BINH-Y khả dụng tăng từ 0 lên 1 trong khi quyền HOLD-B vẫn hiệu lực. Không có nhập hàng, điều chỉnh chất lượng hoặc chứng từ nguồn mới. Sau đó khách C nhận được cam kết trên chiếc đã thuộc B.

Mô tả này rõ hơn “idempotency bị lỗi” vì nêu đúng sự thật bị phá và hậu quả. Nguyên nhân kỹ thuật có thể được điều tra sau; người phân tích không cần đoán trước đó là do khóa, hàng đợi hay một nhánh xử lý nào.

Khi toàn bộ ca đã qua, vẫn phải kiểm tra độ bao phủ: người thắng/người thua, trước/sau sát hạn, phản hồi mất trước/sau chốt, lặp cùng thông báo/khác thông báo cùng giao dịch, xung đột nội dung, nghĩa vụ hoàn và hàng trả. Sáu ca cùng kiểm lại happy path không thay thế sáu ranh giới khác nhau.

## 12. Bản chốt dùng khi bàn giao nghiệm thu

Một bộ nghiệm thu sản phẩm cuối chỉ đáng tin khi người đọc có thể lần từ lời hứa với khách xuống quyền hàng, từ quyền hàng lên chứng từ xuất/nhả, và từ tiền hoàn về đúng khoản thu cùng căn cứ quyền lợi.

Bản bàn giao nên chốt ngắn gọn:

- Một đơn vị nguồn có thể có nhiều chủ nối tiếp khi quyền được giải phóng hợp lệ, nhưng không có hai chủ cam kết cùng thời điểm.
- Một lần truyền không phải một lần mua; gửi lại cùng lần xác nhận không tạo lại tác động, còn một lần mua mới phải kiểm tra điều kiện mới.
- Hết hạn quyền tạm không hủy quyền đã chuyển hợp lệ sang đơn; công việc dọn muộn chỉ được tác động lên đúng phiên và lượng còn thuộc phạm vi của nó.
- Kết quả tiền tới muộn phải được giải quyết, nhưng không tự biến thành quyền lấy sản phẩm đang thuộc khách khác.
- Đáp án nghiệm thu nằm ở cả lịch sử và số dư. Một số cuối đúng không làm một lần bán vượt, trừ mã kép hoặc hoàn trùng trở thành đúng.
- Giao, trả, kiểm tra chất lượng và hoàn tiền có bằng chứng riêng. Trả một phần dùng phân bổ gốc đã chốt, không tính lại giá hiện tại để làm vừa số đối soát.

Khi các quy tắc này được thể hiện bằng dữ kiện, lịch xen kẽ và kết quả có thể truy vết, bộ kiểm thử không chỉ chứng minh hệ thống chịu được việc “bấm nhiều lần”. Nó chứng minh cửa hàng vẫn giữ đúng lời hứa với từng người, đúng lượng hàng và đúng từng khoản tiền khi các kết quả không tới theo thứ tự mong muốn.

## Tài liệu tham khảo

1. [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra hợp đồng nhận diện yêu cầu gửi lại và nội dung khác với cùng khóa; dùng để đặt câu hỏi nghiệm thu theo phiên API, không lấy thời hạn khóa của nhà cung cấp làm thời hạn giữ hàng của cửa hàng.
2. [Stripe — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra thứ tự giao nhận và thông báo lặp, làm căn cứ tách thời điểm nhận tin khỏi sự thật giao dịch và yêu cầu bằng chứng trước khi áp dụng tác động.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn từng phần, giới hạn tổng hoàn và kết quả đang xử lý/thất bại để xây ca khép nghĩa vụ; chính sách hàng, ưu đãi và phí trong bài vẫn là giả định của từng ca.
