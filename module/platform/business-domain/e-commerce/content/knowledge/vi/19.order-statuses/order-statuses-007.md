# Xử lý sự kiện đến muộn hoặc đến sai thứ tự trong vòng đời đơn

> **Trọng tâm bài học:** Quyết định thông tin đến muộn làm thay đổi hiện tại, bổ sung lịch sử hay mở ngoại lệ trên đúng kiện, phần số lượng và giao dịch. **Nguyên tắc cốt lõi:** Giữ sự thật có bằng chứng và quyền đã chốt; không dùng thứ tự tiếp nhận để ghi đè, cộng lại hàng hoặc tiền.

## Mục tiêu học tập

- Phân biệt thời điểm nguồn, thời điểm tiếp nhận, hiệu lực quyết định và quan hệ nhân quả khi phân loại một thông báo.
- Thiết kế ma trận áp dụng, bổ sung lịch sử, chờ xác minh và đính chính cho đúng đối tượng nghiệp vụ.
- Đối chiếu số lượng giao, nhận trả, quyền giữ hàng, số đã thu và số đã hoàn sau thông báo lặp hoặc đến sai thứ tự.
- Đặc tả cửa quyết định cho yêu cầu hủy và khoản thu muộn sau khi quyền giữ sản phẩm cuối hết hiệu lực.
- Viết tiêu chí nghiệm thu cho bản tin cũ, kết quả tiền chưa rõ và đính chính có thẩm quyền mà không xóa lịch sử.

## 1. Một thông báo mới đến chưa chắc mô tả sự thật mới nhất

Nhân viên đang nhìn một kiện ở trạng thái đã giao thì hệ thống nhận thông báo “đang vận chuyển”. Một khoản hoàn đã có kết quả thành công nhưng sau đó lại xuất hiện thông báo “đang xử lý”. Khách gửi yêu cầu hủy trước khi nhìn thấy thông báo bàn giao, trong khi kho thực tế đã giao kiện cho đơn vị vận chuyển. Những tình huống này không thể giải quyết bằng quy tắc “thông báo đến sau ghi đè thông báo đến trước”.

Trong thương mại điện tử, các bên tạo và truyền thông tin độc lập: người mua, kho, đơn vị vận chuyển, cổng thanh toán, bộ phận chăm sóc khách hàng. Mỗi bên có thời điểm ghi nhận, độ trễ và bằng chứng riêng. Màn hình của một bên có thể cập nhật chậm hơn sự kiện thực tế. Vì vậy, **thứ tự nhận thông báo không đồng nhất với thứ tự nghiệp vụ, còn một dấu thời gian không tự chứng minh quyền thay đổi đơn**.

Bài học tập trung vào sản phẩm phân tích nghiệp vụ: nhận diện đúng đối tượng, phân loại thông tin đến muộn, chốt điều kiện áp dụng và mô tả kết quả có thể nghiệm thu. Mục tiêu không phải thiết kế một nền tảng truyền sự kiện tổng quát mà là bảo vệ số lượng hàng, số tiền, quyền lợi và lịch sử của từng đơn.

Một đặc tả tốt phải trả lời được bốn câu hỏi:

- Thông báo này khẳng định điều gì đã xảy ra với đối tượng nào?
- Có đủ căn cứ để tin và áp dụng khẳng định đó không?
- Khẳng định ấy thay đổi sự thật nghiệp vụ, chỉ bổ sung lịch sử hay mâu thuẫn với bằng chứng đã có?
- Sau khi xử lý, đơn, dòng hàng, khoản tiền và người vận hành phải nhìn thấy kết quả gì?

## 2. Phân biệt yêu cầu, sự kiện và bản tổng hợp trạng thái

### 2.1. Không phải thông điệp nào cũng có cùng giá trị

| Loại thông tin | Điều nó thể hiện | Điều chưa được phép suy ra |
| :--- | :--- | :--- |
| Yêu cầu hủy của khách | Khách muốn hủy một phạm vi hàng | Phần hàng ấy đã được chấp thuận hủy |
| Quyết định chấp thuận hủy | Một chủ thể có quyền đã chốt điều kiện hủy | Tiền đã về khách hoặc kho đã nhận lại hàng |
| Xác nhận bàn giao của kho | Một phạm vi hàng đã được bàn giao theo bằng chứng | Khách đã nhận hoặc đơn đã thanh toán |
| Xác nhận giao thành công của hãng | Một lần giao hoặc kiện có kết quả được xác nhận | Mọi kiện của đơn đều hoàn tất |
| Kết quả thu thành công | Một giao dịch tiền đã thành công ở nguồn xác nhận | Đơn còn đủ hàng để thực hiện |
| Yêu cầu hoàn đã tiếp nhận | Một lệnh hoàn đã vào quá trình xử lý | Khoản hoàn đã thành công |
| Bản tổng hợp “đơn hoàn tất” | Kết quả áp dụng quy tắc tổng hợp của hệ thống | Mọi quyền hậu mãi đã hết hoặc mọi dữ kiện quá khứ đều đầy đủ |

Phân biệt này đặc biệt quan trọng khi nhận muộn. Một yêu cầu cũ có thể không còn được chấp thuận theo điều kiện hiện tại; ngược lại, bằng chứng một khoản tiền thực sự đã thu không được bỏ qua chỉ vì đơn hiện tại đã hủy.

Ví dụ: khách gửi hủy lúc điện thoại hiển thị “đang chuẩn bị”. Khi hệ thống chốt quyết định, kiện đã bàn giao theo sổ kho. Nếu chính sách chỉ cho hủy trước bàn giao, yêu cầu phải bị từ chối hoặc chuyển sang luồng hậu mãi phù hợp. Không được gán ngày khách bấm nút làm ngày hủy có hiệu lực rồi xóa lần bàn giao thực tế.

### 2.2. Giữ các trục trạng thái độc lập

Một sự kiện đến muộn thường chỉ thuộc một đối tượng và một trục:

| Trục | Đối tượng thường có bằng chứng riêng | Ví dụ thông tin đến muộn |
| :--- | :--- | :--- |
| Thương mại | Phiên bản cam kết, quyết định hủy theo dòng và lượng | Chấp thuận điều chỉnh một phần đơn |
| Thanh toán | Lần thử, khoản thu, nghĩa vụ hoàn, giao dịch hoàn | Thu thành công sau khi giữ hàng hết hạn |
| Thực hiện | Quyền giữ hàng, phiếu xuất, kiện, lần giao | Bàn giao hoặc giao thành công gửi chậm |
| Hậu mãi | Yêu cầu trả, lần nhận hàng, kết quả kiểm tra | Biên bản nhận hàng trả đồng bộ cuối ngày |

Không dùng thông báo giao hàng để ghi đã thu COD nếu chưa có căn cứ thu hộ theo chính sách. Không dùng kết quả hoàn tiền để xóa việc khách đã nhận hàng. Không lấy lần thử thanh toán thất bại đến muộn ghi đè một khoản thu thành công khác.

## 3. Những loại “thứ tự” cần giữ riêng

### 3.1. Thời điểm và thứ tự không thay thế nhau

Đối với một bản ghi nghiệp vụ quan trọng, cần thảo luận tối thiểu các ý nghĩa sau:

| Thông tin | Câu hỏi nó trả lời | Giới hạn sử dụng |
| :--- | :--- | :--- |
| Thời điểm nguồn nói sự việc xảy ra | Theo nguồn, việc xảy ra khi nào? | Đồng hồ nguồn có thể sai; không tự quyết định tranh chấp |
| Thời điểm hệ thống tiếp nhận | Hệ thống biết thông tin lúc nào? | Dùng đo độ trễ, không tự chứng minh thứ tự thực tế |
| Thời điểm ghi nhận quyết định | Quyết định được chốt ở hệ thống lúc nào? | Phải gắn với bằng chứng và điều kiện đã kiểm tra |
| Thời điểm hiệu lực nghiệp vụ | Kết quả được áp dụng từ mốc nào theo chính sách? | Không được tùy ý lùi ngày để hợp thức hóa vi phạm |
| Phiên bản hoặc số thứ tự của nguồn | Trong phạm vi nguồn cam kết, bản nào mới hơn? | Chỉ so sánh được trong đúng đối tượng và phạm vi bảo đảm |
| Quan hệ nhân quả | Việc này dựa trên hoặc điều chỉnh việc nào? | Cần liên kết đúng chứng từ, không suy chỉ từ gần giờ |

Không nhất thiết mọi tích hợp đều cung cấp đủ sáu loại thông tin. Đặc tả cần ghi rõ có gì, thiếu gì và khi thiếu thì được tự động kết luận đến đâu. “Không có số thứ tự nguồn” không phải lý do để tự phát sinh một số giả rồi coi nó là bằng chứng.

### 3.2. Chỉ so phiên bản trong đúng phạm vi

Phiên bản `12` của kiện K1 không mới hơn hay cũ hơn phiên bản `7` của kiện K2 theo một ý nghĩa nghiệp vụ chung. Hai kiện có vòng đời riêng. Tương tự, số thứ tự thông báo của cổng thanh toán không nhất thiết sắp được chung với số phiếu kho.

Ngay trong một đơn, các dòng có thể được thực hiện song song. Kiện thứ hai được giao trước kiện thứ nhất không phải lỗi thứ tự. Lỗi xuất hiện khi hệ thống lấy kết quả của một kiện áp lên toàn bộ đơn hoặc cho rằng mỗi bản tin phải tiến lên một “bậc trạng thái” duy nhất.

### 3.3. Sự kiện quá khứ và đính chính quá khứ là hai việc khác nhau

Một thông báo “đang vận chuyển” tạo trước kết quả giao thành công thường chỉ bổ sung lịch sử. Một biên bản xác minh “kết quả giao thành công trước đó được gán nhầm kiện” là đính chính có thể ảnh hưởng trạng thái hiện tại.

Đính chính phải có đối tượng gốc, căn cứ, người hoặc nguồn có quyền và kết quả điều chỉnh. Không được nhận mọi bản tin có trạng thái khác là một bản đính chính. Cũng không được cấm mọi thay đổi với lý do “trạng thái đã đi tới bước cuối”.

## 4. Dữ liệu tối thiểu để quyết định áp dụng hay không

### 4.1. Tách định danh thông báo khỏi định danh tác động nghiệp vụ

Một giao dịch hoàn có thể phát nhiều thông báo với các mã thông báo khác nhau. Ngược lại, hai khoản thu thật có thể cùng số tiền và gần thời gian nhưng vẫn là hai giao dịch khác nhau. Vì vậy, chỉ chống lặp theo mã thông báo hoặc theo số tiền đều chưa đủ.

| Nhóm dữ liệu | Nội dung cần xác định theo hợp đồng tích hợp/nghiệp vụ |
| :--- | :--- |
| Nguồn và phạm vi | Hệ thống gửi, tài khoản người bán, cửa hàng, kho hoặc hãng liên quan |
| Đối tượng đích | Mã đơn, dòng, phần số lượng, kiện, khoản thu, giao dịch hoàn, hồ sơ trả |
| Danh tính thông báo | Mã thông báo trong phạm vi nguồn và bằng chứng nhận |
| Danh tính nghiệp vụ | Mã giao dịch/phiếu/biên bản mà thông báo đang mô tả |
| Loại khẳng định | Đã yêu cầu, đã tiếp nhận, đã thực hiện, thất bại, hủy bỏ hay đính chính |
| Giá trị tác động | Dòng và lượng, số tiền và tiền tệ, phiên bản giá hoặc nghĩa vụ liên quan |
| Thứ tự có ý nghĩa | Thời điểm nguồn, tiếp nhận, phiên bản nguồn nếu được bảo đảm |
| Tham chiếu nhân quả | Quyết định, yêu cầu, giao dịch hoặc phiên bản mà bản ghi này thực hiện/đính chính |
| Kết quả xử lý nội bộ | Đã áp dụng, bổ sung lịch sử, chờ bằng chứng, trùng, bị từ chối hoặc cần đối soát |

Đây là danh mục câu hỏi để làm rõ dữ liệu, không phải yêu cầu nhét mọi thông tin cá nhân hoặc dữ liệu thanh toán nhạy cảm vào nhật ký. Người đối soát cần tham chiếu giao dịch và số tiền, không cần số thẻ đầy đủ hay thông tin đăng nhập.

### 4.2. Liên kết đến đúng hạt dữ liệu

Với thực hiện một phần, sự kiện “giao thành công một sản phẩm A” phải liên kết được ít nhất đến dòng nguồn và phạm vi giao. Nếu dòng A có ba đơn vị nằm ở hai kiện, chỉ mã SKU không đủ để xác định phần nào đã giao hoặc được trả.

Với tiền, bản ghi hoàn phải liên kết tới nghĩa vụ hoàn, khoản thu gốc và thành phần được duyệt. Gắn khoản hoàn vào đơn nhưng không giữ nguồn thu có thể làm một thông báo muộn khiến hệ thống hoàn sai phương thức hoặc sử dụng lại quyền hoàn đã hết.

Với tồn, sự kiện xuất hoặc nhận trả phải gắn chứng từ và lượng. Không cộng tồn mỗi lần nhận thông báo. Không coi một thông báo giao thất bại là bằng chứng hàng đã quay về kho và đủ điều kiện bán lại.

## 5. Ma trận quyết định cho thông tin đến muộn

### 5.1. Không chỉ có hai lựa chọn “áp dụng” và “bỏ”

| Tình huống sau xác minh | Cách xử lý nghiệp vụ | Ảnh hưởng tới trạng thái hiện tại |
| :--- | :--- | :--- |
| Cùng tác động đã được ghi nhận | Ghi nhận nhận lại, liên kết kết quả cũ | Không cộng tiền/lượng, không tạo chứng từ mới |
| Bước trung gian cũ của cùng đối tượng | Bổ sung lịch sử nếu còn hữu ích | Không làm lùi kết quả mới hơn đã được chứng minh |
| Sự thật mới hợp lệ dù nhận muộn | Áp dụng đúng đối tượng và đánh giá nghĩa vụ phát sinh | Có thể thay số tiền/lượng hoặc mở việc đối soát |
| Thiếu liên kết hoặc bằng chứng tiền đề | Giữ chờ có lý do và chủ thể xử lý | Không suy đoán để đánh dấu hoàn tất |
| Mâu thuẫn với bằng chứng hiệu lực | Chặn tác động tự động, mở ngoại lệ | Không xóa cả hai bằng chứng để ép một nhãn |
| Đính chính hợp lệ đã được xác minh | Ghi điều chỉnh liên kết bản gốc | Có thể thay kết quả theo thẩm quyền và giữ lịch sử |
| Yêu cầu cũ nhưng điều kiện quyết định không còn | Đánh giá ở cửa quyết định theo chính sách | Có thể từ chối, không giả vờ chấp thuận trong quá khứ |
| Không xác thực được nguồn/phạm vi | Từ chối áp dụng, xử lý theo kiểm soát liên quan | Không tiết lộ hoặc sửa đơn ngoài quyền |

“Bổ sung lịch sử” không có nghĩa sao chép vô hạn các bản tin lặp. Cần đủ khả năng chứng minh lần đầu đã áp dụng gì, lần nhận lại liên quan đến đâu và vì sao không sinh tác động mới. Thời hạn lưu là một yêu cầu riêng theo chính sách của tổ chức.

### 5.2. Luồng xử lý ở mức nghiệp vụ

```mermaid
flowchart TD
    A["Nhận thông tin và xác định nguồn"] --> B{"Đúng đối tượng và đủ căn cứ?"}
    B -- Chưa đủ --> C["Giữ chờ hoặc từ chối có lý do"]
    B -- Đủ --> D{"Tác động nghiệp vụ đã có?"}
    D -- Có --> E["Liên kết kết quả cũ không cộng lại"]
    D -- Chưa --> F{"Khẳng định mới hay bước cũ?"}
    F -- Bước cũ --> G["Bổ sung lịch sử không làm lùi kết quả"]
    F -- Mới hoặc đính chính --> H{"Phù hợp bằng chứng và điều kiện?"}
    H -- Không --> I["Mở ngoại lệ và giao người đối soát"]
    H -- Có --> J["Ghi quyết định và tác động đúng phạm vi"]
    J --> K["Tổng hợp lại đơn và kiểm tra nghĩa vụ còn mở"]
```

Sơ đồ không quy định tự động chấp nhận một thông báo chỉ vì nó mang nhãn “mới”. Bước kiểm tra cuối phải xem cả trạng thái, số lượng, tiền, quyền và quan hệ với quyết định đang hiệu lực.

## 6. Quy tắc bảo vệ hàng, tiền và quyền lợi

### 6.1. Giữ lịch sử, không nhân đôi tác động

Các bất biến cần được phát biểu theo đúng phạm vi:

- Một quyết định hủy hợp lệ chỉ làm giảm nghĩa vụ giao đúng lượng đã chấp thuận một lần.
- Một lần bàn giao có chứng từ chỉ làm tăng lượng bàn giao của các phân bổ đó một lần.
- Một khoản thu thành công chỉ vào tổng đã thu một lần, dù có nhiều thông báo.
- Một giao dịch hoàn thành công chỉ vào tổng đã hoàn một lần; các giao dịch thật khác nhau vẫn phải được tính riêng.
- Nhận hàng trả, xác nhận chất lượng và nhập bán lại là các sự thật khác nhau, không suy diễn lẫn nhau.
- Đổi giá danh mục hoặc điều kiện ưu đãi hiện tại không làm thay căn cứ hoàn của một phần đơn cũ.

Ví dụ, một áo giá 300.000 đồng đã được phân bổ giảm 30.000 đồng có giá trị hàng thực trả 270.000 đồng. Thông báo trả hàng gửi muộn không làm quyền hoàn thành 300.000 đồng chỉ vì chương trình giảm đã kết thúc. Chính sách phí, thuế và thu hồi ưu đãi phải được chốt riêng; không được ngầm thay đổi giữa các lần nhận.

### 6.2. Không dùng một bảng thứ hạng trạng thái cho mọi trường hợp

Quy tắc “chỉ nhận trạng thái có thứ hạng cao hơn” có thể chống một số bước lùi giả nhưng không đủ để xử lý nghiệp vụ:

| Cách xếp đơn giản | Sai ở đâu? | Cách đặc tả phù hợp hơn |
| :--- | :--- | :--- |
| Đã giao luôn cao hơn giao thất bại | Có thể gán nhầm kiện hoặc có đính chính hợp lệ | Kiểm chứng cùng lần giao, nguồn và quan hệ đính chính |
| Thành công luôn cao hơn thất bại | Hai kết quả có thể thuộc hai lần thử khác nhau | Giữ kết quả từng lần thử, tổng hợp khoản tiền thật |
| Đã hủy là cuối, bỏ mọi tin sau đó | Tiền vẫn có thể thực sự đến hoặc hàng thực tế đã rời kho | Giữ quyết định hủy và mở nghĩa vụ/ngoại lệ liên quan |
| Đơn hoàn tất thì đóng mọi cập nhật | Hậu mãi có thể phát sinh hợp lệ sau giao | Giữ lịch sử hoàn tất, xử lý hồ sơ trả và khoản hoàn riêng |

### 6.3. Khi chưa biết kết quả tiền, không coi là thất bại

Mất kết nối sau khi gửi lệnh hoàn không chứng minh bên thanh toán chưa thực hiện. Trước khi tạo một lần thử khác, phải xác minh kết quả và quyền hạn mức theo quy trình đã định. Trong lúc chờ, phần tiền đang xử lý phải tiếp tục được giữ trong kiểm soát quyền hoàn, không trở thành “tiền còn được hoàn” chỉ vì chưa nhận được tin thành công.

Với một nghĩa vụ hoàn 180.000 đồng, nếu giao dịch RF1 đang chưa rõ kết quả thì không được mở một giao dịch độc lập RF2 180.000 đồng mà không có kiểm soát liên kết. Nhận muộn kết quả thành công của RF1 sau đó có thể tạo tổng hoàn 360.000 đồng, dù mỗi bản tin riêng lẻ đều hợp lệ.

### 6.4. Phân biệt số thực tế và nghĩa vụ đang mở

Một mô hình đối chiếu có thể dùng các chỉ tiêu sau, với điều kiện nêu rõ trạng thái nào được tính:

```text
Đã thu thực tế = tổng các khoản thu thành công duy nhất.
Đã hoàn thực tế = tổng các giao dịch hoàn thành công duy nhất.
Thu ròng thực tế = đã thu thực tế - đã hoàn thực tế.

Quyền hoàn đã duyệt phải tách:
  phần đã hoàn thành công;
  phần đang có giao dịch xử lý hoặc chưa rõ kết quả;
  phần còn được lập lệnh theo kiểm soát hiện hành.
```

Không cộng “quyền hoàn” vào “đã hoàn thực tế”. Không loại khoản tiền đã thu thật chỉ vì nó đến sau khi đơn hết khả năng giao. Sự thật dòng tiền và quyết định sử dụng tiền cho đơn cần hai bản ghi có liên kết.

## 7. Ví dụ hoàn chỉnh: một đơn, hai lần giao và một thông báo hoàn đến chậm

### 7.1. Dữ kiện và chính sách giả định

Đơn `EC-701` có hai dòng. Mọi số tiền dưới đây là đồng; ví dụ không phát sinh thuế hay phụ phí ngoài khoản phí giao đã nêu.

| Dòng | Hàng | Lượng | Đơn giá | Thành tiền trước giảm | Giảm phân bổ | Tiền hàng thực trả |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| L1 | Áo A | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2 | Bình B | 1 | 200.000 | 200.000 | 20.000 | 180.000 |
| Tổng | Hai dòng | 3 | Không áp dụng | 800.000 | 80.000 | 720.000 |

Phí giao toàn đơn là 20.000 đồng, không tăng khi tách kiện. Tổng phải trả là 740.000 đồng. Mỗi áo A có phần giảm 30.000 và giá trị hàng thực trả 270.000 đồng. Giả định trả hàng hợp lệ giữ nguyên ưu đãi của phần còn lại, không hoàn phí giao.

- `PAY-701` là khoản thu trả trước 740.000 đồng đã thành công.
- `F1` gồm một A và một B, tiền hàng thực trả 450.000 đồng.
- `F2` gồm một A, tiền hàng thực trả 270.000 đồng.
- Hủy trước giao chỉ được chấp thuận khi chưa bàn giao phần hàng tương ứng và còn đủ điều kiện tại thời điểm quyết định.
- Bằng chứng bàn giao được ghi tại kho khi giao thực tế; thời điểm khách gửi yêu cầu không tự giữ quyền hủy.
- Trả hàng sau giao là luồng riêng; chỉ phần được duyệt mới tạo nghĩa vụ hoàn.

### 7.2. Diễn tiến thực tế và thứ tự tiếp nhận

Các mốc T1–T12 chỉ mô tả thứ tự trong ca giả định, không phải cam kết độ trễ của một nhà cung cấp.

| Sự việc | Mốc thực tế/nguồn | Mốc hệ thống nhận | Cách hiểu đúng |
| :--- | :--- | :--- | :--- |
| PAY-701 thu thành công | T1 | T1 | Tổng đã thu 740.000 |
| F1 bàn giao | T2 | T2 | Một A và một B đã rời kho |
| F1 giao thành công | T3 | T5 | Chưa thể hiện ngay ở hệ thống trung tâm |
| Bản tin F1 đang vận chuyển | Trước T3 | T6 | Bước cũ đến sau kết quả giao |
| F2 bàn giao, phiếu H2 được chốt | T4 | T4 | Áo còn lại không còn đủ điều kiện hủy trước giao |
| Khách gửi hủy F2 theo màn hình cũ | Trước lúc khách thấy H2 | Sau T4 | Là yêu cầu cần quyết định, không phải hủy đã có hiệu lực |
| F2 giao thành công | T7 | T7 | Tổng đã giao đủ ba đơn vị |
| Nhận và duyệt trả một B từ F1 | T8 | T8 | Nghĩa vụ hoàn 180.000; không xóa lịch sử giao F1 |
| RF-701 hoàn thành công | T9 | T11 | Tiền hoàn đã thực hiện nhưng kết quả đến chậm |
| Bản tin RF-701 đang xử lý | Trước T9 | T12 | Trạng thái cũ đến sau kết quả cuối |

Ở mốc T5, khi nhận xác nhận giao F1, hệ thống cần kiểm tra nó đúng F1, đúng lần giao và không phải một thông báo trùng. Kết quả đủ căn cứ làm lượng giao của F1 tăng đến phạm vi đã xác nhận. Không cần chờ bản tin “đang vận chuyển” đến đủ mới công nhận việc giao nếu hợp đồng nghiệp vụ cho phép xác minh trực tiếp kết quả cuối.

Ở T6, bản tin trung gian bổ sung lịch sử hành trình. Trạng thái thực hiện F1 vẫn là đã giao. Không gửi thông báo cho khách rằng kiện quay lại đang vận chuyển. Không tính thêm lượng xuất hoặc lượng giao.

### 7.3. Cửa quyết định của yêu cầu hủy F2

Tại lúc chốt yêu cầu hủy, phiếu bàn giao H2 đã có hiệu lực. Trong chính sách của ca, hệ thống trả kết quả không thể hủy trước giao cho một A ở F2. Kết quả phải nêu rõ phạm vi và phương án tiếp theo phù hợp, không chỉ báo lỗi kỹ thuật.

Một bản ghi quyết định có thể được bàn giao dưới dạng nghiệp vụ:

| Trường | Giá trị minh họa |
| :--- | :--- |
| Yêu cầu | CXL-701-1 |
| Phạm vi | L1, một A thuộc F2 |
| Mong muốn | Hủy trước giao |
| Căn cứ được kiểm tra | H2 đã xác nhận bàn giao đúng phần hàng |
| Kết quả | Từ chối hủy trước giao theo chính sách của ca |
| Tác động lượng | Không tăng lượng hủy; không giảm lượng bàn giao |
| Tác động tiền | Không tạo quyền hoàn do hủy |
| Thông tin cho khách | F2 đã bàn giao; hướng dẫn luồng sau giao nếu đủ điều kiện |
| Gửi lại cùng yêu cầu | Trả cùng quyết định, không tạo tác động mới |

Nếu bằng chứng cho thấy kho đã bàn giao sau khi một quyết định hủy hợp lệ chốt trước đó, đó là **một ca khác**. Không dùng quy tắc từ chối ở trên để che lỗi kho. Phải giữ quyết định hủy, ghi nhận hàng thực tế rời kho và mở xử lý thu hồi/đối soát theo trách nhiệm. Quyết định có hiệu lực và sự thật vật lý đều cần được giữ.

### 7.4. Khoản hoàn thành công nhưng bản tin đến chậm

Tại T8, hồ sơ trả `RET-701` liên kết B ở L2 với lần giao F1. Sau kiểm tra, quyết định `APR-701` duyệt giá trị hàng 180.000 đồng. Lệnh `RF-701` liên kết PAY-701 và APR-701.

Trong khoảng chưa biết kết quả RF-701, màn hình hiển thị đã duyệt hoàn 180.000, đang xử lý/chưa xác minh kết quả 180.000, chưa ghi đã hoàn thành công. Phần quyền này không được lập một lệnh độc lập khác chỉ vì khách nhắc lại hoặc nhân viên bấm gửi lại.

Khi nhận kết quả thành công tại T11, hệ thống ghi đúng một giao dịch hoàn 180.000. Bản tin trung gian nhận ở T12 không đưa RF-701 về trạng thái chờ. Nếu có một mã thông báo mới nhưng cùng giao dịch RF-701 và cùng kết quả cuối, nó vẫn không làm tổng hoàn tăng lần hai.

| Chỉ tiêu cuối ca | Giá trị | Căn cứ |
| :--- | ---: | :--- |
| Lượng đặt ban đầu | 3 | Hai A, một B |
| Lượng hủy hợp lệ | 0 | Yêu cầu hủy F2 bị từ chối |
| Lượng giao lịch sử | 3 | F1 giao hai đơn vị, F2 giao một |
| Lượng nhận trả | 1 | Một B nguồn F1 |
| Lượng khách còn giữ | 2 | Hai A |
| Đã thu thực tế | 740.000 | PAY-701 thành công một lần |
| Đã hoàn thực tế | 180.000 | RF-701 thành công một lần |
| Thu ròng | 560.000 | 740.000 − 180.000 |
| Tiền hàng khách giữ | 540.000 | Hai A × 270.000 |
| Phí giao giữ lại | 20.000 | Theo giả định chính sách |

Đối chiếu cuối: 540.000 + 20.000 = 560.000 đồng, khớp thu ròng. Không lấy lượng giao lịch sử 3 trừ đi một cách ghi đè thành “đã giao 2”; số 2 là lượng còn giữ, có ý nghĩa khác.

### 7.5. Vì sao chọn cách biểu diễn này?

1. **Giữ F1 và F2 độc lập:** tin cũ của F1 không được làm lùi F2 hoặc cả đơn. Phạm vi kiện và dòng giúp xác định đúng phần hàng bị ảnh hưởng.
2. **Giữ quyết định hủy riêng khỏi thao tác khách:** hệ thống có thể giải thích vì sao khách đã bấm hủy nhưng lượng hủy vẫn bằng 0, thay vì tạo mâu thuẫn giữa kho và tiền.
3. **Giữ nghĩa vụ hoàn riêng khỏi giao dịch hoàn:** trạng thái chưa rõ không giải phóng quyền để hoàn lần hai; khi thành công muộn vẫn đối chiếu được.
4. **Giữ căn cứ giá và lượng lịch sử:** tin trả hàng đến sau không làm tính lại ưu đãi, phí hoặc số đã giao trong quá khứ.

### 7.6. Bộ quyết định đầu ra để bàn giao

Bên cạnh số cuối ca, đội triển khai cần một bộ quyết định có thể kiểm tra độc lập. Các hàng sau nối dữ kiện đầu vào ở trên với tác động đã chấp nhận; đây là kết quả bàn giao của chính ca EC-701, không phải một chính sách mặc định cho mọi hãng giao hoặc cổng tiền.

| Bản ghi quyết định | Phạm vi và căn cứ | Kết quả hiệu lực | Tác động bị cấm | Dấu hiệu nghiệm thu |
| :--- | :--- | :--- | :--- | :--- |
| D-F1-T5 | F1, một A và một B, bằng chứng giao tại T3 được xác minh ở T5 | Ghi nhận giao đúng hai đơn vị; F2 vẫn theo bằng chứng riêng | Suy cả đơn giao đủ hoặc tự xác nhận tiền COD | Tổng giao sau T5 là 2, không phải 3 |
| D-F1-T6 | Bước vận chuyển của cùng F1 xảy ra trước T3 | Chỉ liên kết lịch sử với D-F1-T5 | Lùi F1, cộng thêm lượng hoặc gửi lại thông báo giao | Lượng giao vẫn 2; F1 vẫn đã giao |
| D-CXL-701-1 | L1, một A ở F2; H2 đã hiệu lực trước cửa quyết định | Từ chối hủy trước giao, giữ khả năng hậu mãi theo chính sách | Tăng lượng hủy hay tạo quyền hoàn do lần bấm này | Gửi lại CXL-701-1 trả cùng kết quả; lượng hủy bằng 0 |
| D-APR-701 | RET-701, một B từ F1, phân bổ gốc 180.000 | Duyệt một nghĩa vụ hoàn và dành toàn bộ quyền cho RF-701 khi chưa rõ kết quả | Lập lệnh độc lập sử dụng cùng quyền hoặc lấy giá hiện tại | Khi RF-701 đang chờ, quyền chưa dùng để lập lệnh khác bằng 0 |
| D-RF-701-T11 | PAY-701, APR-701 và kết quả thành công duy nhất của RF-701 | Ghi hoàn 180.000, kết thúc phần đang xử lý của nghĩa vụ | Tính hai lần vì có mã thông báo mới | Đã hoàn 180.000; thu ròng 560.000 |
| D-RF-701-T12 | Bước trung gian cũ của đúng RF-701 | Bổ sung lịch sử, giữ quyết định thành công | Chuyển về chờ hoặc phát sinh quyền hoàn lần nữa | Đã hoàn, thu ròng và quyền còn mở không đổi |

Nếu nhận hai kết quả cuối mâu thuẫn cho chính RF-701 mà chưa xác minh được, không áp dụng hàng D-RF-701-T11 bằng cách chọn bản tin đến sau. Phải đưa về ngoại lệ, giữ bằng chứng, chặn lệnh độc lập cho phần quyền đang tranh chấp và giao người đối soát tại nguồn. Đây là nhánh thiếu bằng chứng, khác với bước trung gian cũ tại T12 đã xác định rõ.

## 8. Ca độc lập: thu thành công sau khi quyền giữ sản phẩm cuối đã hết

### 8.1. Dữ kiện

Sản phẩm C chỉ còn một đơn vị bán được. Giá đã chốt cho mỗi yêu cầu thành công là 400.000 đồng, giảm 40.000, không có phí giao; số phải trả 360.000 đồng. Đây là ca độc lập với EC-701, không cộng tiền hoặc tồn giữa hai ca.

- Yêu cầu mua `BUY-801` được giữ một C cho đơn O-801 với hạn rõ ràng.
- Đến mốc hết hạn, chưa có bằng chứng đủ điều kiện tiếp tục giữ theo chính sách; quyền giữ được giải phóng và O-801 chuyển kết quả không thực hiện theo cửa hết hạn đã công bố.
- Sau đó O-802 nhận quyền giữ còn một C, thanh toán thành công và được xác nhận thực hiện.
- Tiếp đó hệ thống mới biết PAY-801 thực sự thu thành công 360.000 cho O-801.

Không thể giải quyết bằng cách bỏ bản tin PAY-801 vì O-801 đã hết hạn. Tiền của khách là sự thật cần ghi nhận. Cũng không được tự phục hồi O-801 và lấy quyền giữ đã cấp hợp lệ cho O-802.

### 8.2. Kết quả theo chính sách giả định

Chính sách của ca quy định: sau khi quyền giữ hết hiệu lực và không còn hàng, khoản thu muộn được ghi nhận và xử lý hoàn, không tự tạo hàng chờ hoặc đơn thay thế. Khi đó:

| Đối tượng | Kết quả |
| :--- | :--- |
| Quyền giữ của O-801 | Vẫn đã hết hiệu lực; không hồi sinh ngầm |
| Quyền giữ của O-802 | Giữ nguyên nếu hợp lệ; không bị tước bởi bản tin thu muộn |
| PAY-801 | Ghi thành công 360.000 duy nhất, liên kết O-801 |
| Nghĩa vụ xử lý O-801 | Duyệt hoàn 360.000 theo chính sách ca |
| Khoản hoàn O-801 | Theo dõi giao dịch riêng; không báo khách đã nhận trước thành công |
| Gửi lại BUY-801/PAY-801 | Không tạo đơn mới, quyền giữ mới, khoản thu hoặc nghĩa vụ hoàn trùng |

Khi khoản hoàn thành công, thu ròng của O-801 là 0. Trước đó, thu ròng thực tế vẫn là 360.000 nhưng có nghĩa vụ hoàn tương ứng chưa hoàn tất. Không được báo “không có tiền” để làm sổ nhìn cân.

Nếu nguồn thanh toán cho biết giao dịch thực tế thành công trước mốc hết hạn nhưng thông báo gửi chậm, phải áp dụng đúng quy tắc tranh chấp đã được đặc tả. Không tự mặc định quyền giữ của O-802 mất hiệu lực. Cần làm rõ cửa quyết định dùng bằng chứng nào, có thời gian xác minh không, ai có quyền giải quyết và cam kết nào đã được phát hành cho mỗi khách. Trong đặc tả của ca hiện tại, quyết định hết hạn đã có hiệu lực và không cho tự động tái cấp hàng sau đó; việc chứng minh độ trễ thuộc luồng đối soát và xử lý khách hàng, không phải một phép ghi đè tồn.

## 9. Thiếu tiền đề, mâu thuẫn và đính chính

### 9.1. Nhận “đã giao” trước khi thấy bản bàn giao

Đây có thể là thiếu dữ liệu đồng bộ chứ không nhất thiết giao hàng giả. Cần phân biệt:

- Có thể xác minh trực tiếp kết quả giao đúng kiện và phạm vi từ nguồn có thẩm quyền: áp dụng theo quy tắc chấp nhận bằng chứng cuối, đồng thời theo dõi chứng từ tiền đề còn thiếu nếu cần.
- Không xác định được kiện, lượng hoặc nguồn hợp lệ: giữ chờ; không tự đoán rằng toàn bộ lượng đặt đã giao.
- Kết quả giao mâu thuẫn với quyết định hủy hoặc chứng từ khác: mở ngoại lệ, không tự xóa quyết định bất tiện.

Nếu sự thật giao đã được xác minh, không bịa một phiếu xuất trong quá khứ để điền đủ chuỗi. Có thể ghi rõ bằng chứng giao nhận trước, chứng từ kho cần đối soát sau, kèm người chịu trách nhiệm. Lịch sử thiếu được phản ánh trung thực thay vì che bằng dữ liệu giả.

### 9.2. Nhận “thất bại” sau “thành công” của tiền

Trước tiên phải xác định cùng giao dịch hay khác giao dịch:

| Trường hợp | Hành động |
| :--- | :--- |
| Một lần thử A thất bại đến muộn; lần thử B đã thu thành công | Giữ A thất bại, B thành công; không cho A xóa tổng thu của B |
| Cùng giao dịch, bản tin thất bại thuộc phiên bản cũ hơn có căn cứ | Lưu lịch sử phù hợp, không làm lùi kết quả cuối đã xác minh |
| Cùng giao dịch, hai kết quả cuối mâu thuẫn chưa phân giải được | Chặn kết luận tự động và đối soát tại nguồn có thẩm quyền |
| Nguồn phát hành đính chính hợp lệ sau đối soát | Ghi điều chỉnh có liên kết, không sửa lặng bản gốc |

Không dùng việc so chuỗi tên trạng thái để kết luận tiền đã mất hay đã về. Nếu có hoàn đảo, thu hồi hoặc điều chỉnh tiền khác trong phạm vi hệ thống, chúng phải được mô tả là nghiệp vụ có bằng chứng riêng theo hợp đồng tương ứng, không tự diễn giải mọi “failed” thành một khoản tiền đảo.

### 9.3. Giải quyết mâu thuẫn hủy và bàn giao

Với cùng một đơn vị, quyết định hủy trước giao và quyết định bàn giao không thể cùng được chấp thuận như hai tác động độc lập mà không có quy tắc phối hợp. Đặc tả phải nêu điểm chốt và ai được phép làm gì sau đó.

Nếu hủy thắng, phần hàng phải bị chặn bàn giao theo quyết định. Nếu bằng chứng cho thấy hàng vẫn rời kho, ghi ngoại lệ thực tế và tổ chức thu hồi hoặc hậu mãi, không gán đơn vị đó vừa “chưa xuất” vừa “đã giao” trong cùng một chỉ tiêu.

Nếu bàn giao thắng, yêu cầu hủy được từ chối hoặc xử lý bằng luồng được chính sách cho phép. Không áp dụng lại yêu cầu hủy cũ sau khi khách nhận hàng chỉ vì thông báo yêu cầu đến chậm.

### 9.4. Thời hạn chờ phải có kết quả

Giữ một bản tin ở “chờ” không phải lời giải cuối. Đặc tả cần xác định:

| Cần làm rõ | Ví dụ nội dung cần chốt |
| :--- | :--- |
| Lý do chờ | Chưa nhận diện được kiện; chưa biết kết quả giao dịch hoàn |
| Nguồn xác minh | Người đối soát tra đúng giao dịch nguồn hoặc chứng từ kho |
| Người chịu trách nhiệm | Nhóm thanh toán, vận hành kho hoặc chăm sóc khách hàng |
| Mốc xử lý | Theo mức dịch vụ nội bộ và ảnh hưởng đến khách; không bịa một thời hạn chung |
| Tác động bị khóa | Chưa lập lệnh hoàn khác; chưa cộng tồn bán; chưa báo đã hoàn tất |
| Điều kiện thoát chờ | Đủ bằng chứng để áp dụng, từ chối hoặc phát hành điều chỉnh |
| Cách khách được thông tin | Nêu điều đã xác nhận và việc còn xác minh, không hứa kết quả chưa có |

## 10. Màn hình, báo cáo và bản đặc tả bàn giao

### 10.1. Hiển thị hai câu chuyện mà không gây hiểu nhầm

Người dùng thường cần kết quả hiện tại, còn người đối soát cần hiểu vì sao kết quả đó đúng. Có thể tách:

- **Tóm tắt hiện tại:** F1 đã giao; khoản hoàn 180.000 thành công; không còn nghĩa vụ hoàn đang xử lý cho lần trả này.
- **Lịch sử sự việc:** sự việc xảy ra trước, thông tin nhận muộn; bản tin đang vận chuyển chỉ được bổ sung lịch sử.
- **Ngoại lệ:** sự kiện nào thiếu bằng chứng hoặc mâu thuẫn, việc gì bị khóa và ai xử lý.

Không làm khách nhận lần lượt các thông báo “đã giao”, “đang vận chuyển”, “đã giao” chỉ theo thứ tự tiếp nhận. Quy tắc thông báo phải dựa trên thay đổi có ý nghĩa đã được chấp nhận, có kiểm soát lặp và đúng đối tượng.

Nhân viên có thể cần thấy “nguồn báo xảy ra T3, tiếp nhận T5”. Khách không nhất thiết cần toàn bộ dữ liệu kỹ thuật. Mọi giao diện vẫn phải tôn trọng phạm vi đơn và quyền xem, kể cả nhật ký tải xuống.

### 10.2. Báo cáo không được sửa quá khứ mà không lưu dấu

Thông tin đến muộn có thể ảnh hưởng báo cáo kỳ trước. Cần làm rõ báo cáo theo ngày sự việc, ngày ghi nhận hay ngày hiệu lực; số đã chốt có được trình bày lại hay phải qua dòng điều chỉnh. Đây là quyết định của chính sách báo cáo/kế toán liên quan, không suy từ thời gian nhận bản tin.

Trong phạm vi BA đơn hàng, bản bàn giao cần đánh dấu: khoản tiền nào đã được biết muộn, ảnh hưởng số tổng nào, kỳ nào cần xem lại và bằng chứng liên quan. Không tự lùi ngày hoặc thay số đã phát hành mà không có quy trình đã được chấp thuận.

### 10.3. Mẫu hàng đặc tả quyết định

| Nội dung | Ví dụ cho RF-701 |
| :--- | :--- |
| Sự kiện nhận | Kết quả đang xử lý của RF-701 |
| Tiền đề và bằng chứng hiện có | Cùng giao dịch đã được xác minh thành công 180.000 |
| Phạm vi so sánh | Đúng nguồn, tài khoản người bán, giao dịch RF-701 |
| Phân loại | Bước trung gian cũ đến sau |
| Quyết định | Không áp dụng lại vào kết quả hiện tại; liên kết lịch sử |
| Tác động tiền | Đã hoàn vẫn 180.000; chờ vẫn 0 cho nghĩa vụ đã xong |
| Tác động quyền | Không tạo quyền hoàn mới |
| Tác động thông báo | Không gửi “đang hoàn” sau thông báo hoàn thành |
| Bằng chứng nghiệm thu | Nhật ký xử lý và tổng tiền trước/sau không đổi |

Mẫu này cần được điều chỉnh cho từng loại sự kiện. Không dùng một hàng “tin cũ thì bỏ” thay cho toàn bộ phân tích.

## 11. Tiêu chí nghiệm thu theo tình huống

Các tiêu chí dưới đây sử dụng giả định đã nêu, không tự mở rộng thành chính sách chung của mọi cửa hàng.

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC-01 | F1 đã giao theo bằng chứng hợp lệ | Nhận bản tin đang vận chuyển được xác định là bước cũ của F1 | F1 vẫn đã giao; không tăng số lượng; lịch sử chỉ bổ sung nếu cần |
| AC-02 | F1 đã giao, F2 chưa có kết quả | Nhận lại kết quả F1 dưới mã thông báo mới nhưng cùng tác động | Không đánh dấu cả đơn giao đủ; không đếm F1 lần hai |
| AC-03 | PAY-701 thành công 740.000 | Nhận lại thông báo cùng khoản thu | Tổng đã thu vẫn 740.000 |
| AC-04 | Một lần thử khác đã thất bại, PAY-701 thành công | Tin thất bại của lần thử kia đến muộn | Không đổi PAY-701 hoặc tổng thu theo thất bại của đối tượng khác |
| AC-05 | H2 đã chốt bàn giao một A | Yêu cầu hủy CXL-701-1 được quyết định theo chính sách ca | Từ chối hủy trước giao; không tạo lượng hủy hoặc quyền hoàn do hủy |
| AC-06 | CXL-701-1 đã có quyết định | Khách gửi lại cùng yêu cầu | Trả kết quả liên kết cũ, không tạo quyết định tài chính mới |
| AC-07 | Nghĩa vụ hoàn 180.000 đang có RF-701 chưa rõ kết quả | Nhân viên định tạo lệnh độc lập cho cùng quyền | Chặn dùng lại quyền và đưa về xác minh kết quả |
| AC-08 | RF-701 thành công đã được ghi nhận | Nhận bước đang xử lý cũ của RF-701 | Đã hoàn vẫn 180.000, không đưa về chờ hoặc giải phóng quyền lần nữa |
| AC-09 | PAY-801 thu muộn khi O-801 không còn hàng và quyền giữ hết hiệu lực | Xác minh khoản thu thật 360.000 | Ghi tiền thật, không lấy giữ của O-802, mở nghĩa vụ hoàn theo ca |
| AC-10 | Thông báo giao không xác định được kiện hoặc lượng | Hệ thống tiếp nhận | Giữ chờ có lý do; không suy toàn bộ lượng đặt đã giao |
| AC-11 | Hai bằng chứng cuối mâu thuẫn cùng giao dịch | Chưa có kết quả xác minh tại nguồn | Không tự chọn theo giờ nhận; có ngoại lệ, chủ thể và tác động bị khóa |
| AC-12 | Đính chính đúng thẩm quyền được duyệt và liên kết bản gốc | Áp dụng điều chỉnh | Kết quả thay đổi có dấu vết; không xóa lịch sử cũ hoặc nhân đôi tiền/lượng |

Khi kiểm thử, cần kiểm tra cả số trước và sau, không chỉ nhãn màn hình. Một màn hình vẫn ghi “đã giao” nhưng hậu trường cộng lượng lần hai vẫn là không đạt.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả có thể thấy | Hướng sửa trong đặc tả |
| :--- | :--- | :--- |
| Ghi đè theo thời điểm tiếp nhận | Đã giao quay về đang vận chuyển; đã hoàn quay về chờ | Phân loại tác động, đối tượng và bằng chứng trước khi áp dụng |
| Sắp mọi bản tin theo thời gian nguồn | Đồng hồ sai hoặc nguồn khác nhau làm sai cửa hủy/bàn giao | Chốt quan hệ nhân quả, phạm vi phiên bản và cửa quyết định |
| Chỉ chống trùng mã bản tin | Một giao dịch phát hai mã làm cộng tiền hai lần | Giữ danh tính thông báo và danh tính nghiệp vụ riêng |
| Chống trùng theo số tiền và giờ | Hai khoản thu thật cùng giá bị nhập nhầm làm một | Phân biệt theo giao dịch nguồn và phạm vi tài khoản |
| Bỏ mọi tin của đơn đã hủy | Bỏ sót tiền thu muộn hoặc hàng thực tế đã rời kho | Giữ quyết định hủy, ghi sự thật mới và giải nghĩa vụ phát sinh |
| Nhận trả thì trừ lượng giao lịch sử | Mất căn cứ đối chiếu lần giao và nguồn quyền trả | Giữ giao, nhận trả, còn giữ và nhập bán lại thành các chỉ tiêu riêng |
| Chưa biết hoàn thành công thì tạo lệnh khác | Hai giao dịch có thể cùng thành công, hoàn vượt quyền | Giữ hạn mức khi chưa rõ; xác minh và liên kết lần thử đúng nghĩa vụ |
| Ép mọi mâu thuẫn vào một nhãn cuối | Che sai lệch, không ai chịu trách nhiệm | Tạo ngoại lệ có bằng chứng, tác động khóa và chủ thể xử lý |

## Bài thực hành

### Bài 1. Một kiện đến ba bản tin

Kiện K9 chứa một dòng L9, lượng 2, đã có xác nhận giao thành công hợp lệ. Sau đó nhận hai thông báo: một bản đang vận chuyển được tạo trước giao, và một bản giao thành công có mã thông báo khác nhưng cùng mã lần giao. Không có đính chính.

Yêu cầu:

1. Phân loại hai bản nhận sau và nêu tác động đến lịch sử/trạng thái.
2. Ghi lượng giao sau từng lần xử lý.
3. Nêu dữ liệu cần để tránh coi bản giao lần hai là một lần giao thật khác.
4. Viết một tiêu chí kiểm tra thông báo gửi khách.

<details>
<summary>Phần tự đối chiếu bài 1</summary>

Bản đang vận chuyển là bước trung gian cũ nếu cùng kiện, lần giao và nguồn đã được xác minh; chỉ bổ sung lịch sử phù hợp, không làm lùi đã giao. Bản giao thành công thứ hai là nhận lại cùng tác động nghiệp vụ dù mã thông báo khác; liên kết kết quả cũ.

Lượng giao trước nhận là 2, sau bản trung gian vẫn 2, sau bản thành công lặp vẫn 2. Cần mã kiện, phân bổ dòng/lượng, mã lần giao/chứng từ và phạm vi nguồn, không chỉ trạng thái hay mã thông báo.

Một tiêu chí: cho trước K9 đã giao 2 theo lần giao D9, khi nhận bước trung gian cũ hoặc bản tin lặp của D9, thì khách không nhận một thông báo mới rằng K9 quay lại đang vận chuyển hay vừa giao thêm hàng.

</details>

### Bài 2. Quyền hoàn và kết quả chưa rõ

Đơn O-R đã thu thành công 620.000 đồng. Một hồ sơ trả được duyệt hoàn 200.000, không còn nghĩa vụ hoàn khác. RF-R đã được gửi nhưng chưa xác minh được kết quả. Nhân viên định tạo RF-R2 200.000 độc lập vì khách gọi lại. Sau đó nguồn xác nhận RF-R thành công; một bản tin đang xử lý cũ của RF-R đến sau xác nhận ấy.

Yêu cầu:

1. Phân biệt số đã hoàn thực tế, nghĩa vụ hoàn và phần quyền đang bị giữ trước khi có kết quả.
2. Quyết định có cho tạo RF-R2 độc lập không và vì sao.
3. Tính tổng thu, tổng hoàn, thu ròng sau kết quả thành công.
4. Nêu cách xử lý bản đang xử lý đến sau.

<details>
<summary>Phần tự đối chiếu bài 2</summary>

Trước khi xác minh thành công, số đã hoàn thực tế chưa được ghi tăng từ RF-R; nghĩa vụ được duyệt vẫn 200.000 và toàn bộ 200.000 đang bị giữ cho lệnh chưa rõ. Không được coi đó là quyền trống để lập lệnh độc lập RF-R2. Cần xác minh RF-R theo quy trình, không lấy cuộc gọi nhắc của khách làm một nghĩa vụ mới.

Sau xác nhận thành công: đã thu 620.000, đã hoàn 200.000, thu ròng 420.000. Phần đang xử lý của nghĩa vụ này về 0. Bản tin trung gian cũ được liên kết lịch sử, không làm giảm tổng đã hoàn, không đưa quyền về trạng thái có thể lập lệnh mới và không gửi thông báo “đang xử lý” làm khách hiểu ngược.

</details>

### Bài 3. Thu muộn, sản phẩm cuối và yêu cầu mua gửi lại

Đây là ca độc lập. Chỉ còn một tai nghe D. Giá 500.000, giảm phân bổ 50.000, phí giao 0; phải trả 450.000 đồng. O-D1 giữ hết hạn theo chính sách, chưa được xác nhận tiếp tục thực hiện. Sau đó O-D2 nhận giữ hợp lệ và thu 450.000 thành công. Tiếp theo hệ thống xác minh PAY-D1 cũng đã thu 450.000 nhưng nhận muộn. Chính sách quy định trường hợp O-D1 không còn hàng thì hoàn đủ, không chuyển sang đặt trước. Bản yêu cầu mua O-D1 và thông báo PAY-D1 được gửi lại thêm một lần.

Yêu cầu:

1. Lập kết quả cho quyền giữ, cam kết thực hiện, tiền và nghĩa vụ của từng đơn.
2. Nêu tác động của các lần gửi lại.
3. Tính thu ròng riêng O-D1 trước và sau khi hoàn thành công; không cộng hai đơn thành một sổ.
4. Viết bốn tiêu chí nghiệm thu bao phủ hàng cuối, thu muộn, hoàn đang chờ và thông báo lặp.

<details>
<summary>Phần tự đối chiếu bài 3</summary>

O-D2 giữ quyền hợp lệ trên một D và tiếp tục theo cam kết của nó. O-D1 không được hồi sinh quyền giữ hoặc lấy hàng của O-D2. PAY-D1 vẫn phải ghi là khoản thu thật duy nhất 450.000; O-D1 có nghĩa vụ hoàn đủ 450.000 theo chính sách được cho. Không tự tạo đơn đặt trước hoặc phương án khác ngoài giả định.

Gửi lại yêu cầu mua không tạo đơn mới hay giữ hàng mới; gửi lại thông báo khoản thu không tăng tổng thu và không tạo nghĩa vụ hoàn thứ hai. Trước khi hoàn thành công, thu ròng thực tế của O-D1 là 450.000 với nghĩa vụ hoàn còn mở; sau thành công là 0. Sổ O-D2 vẫn có khoản thu 450.000 riêng.

Bốn tiêu chí mẫu:

- Cho trước O-D2 đã có quyền giữ hợp lệ, khi PAY-D1 đến muộn, thì tổng giữ bán được không vượt một và quyền O-D2 không bị lấy ngầm.
- Cho trước PAY-D1 đã xác minh thành công, khi xử lý O-D1 hết khả năng giao, thì ghi thu thật 450.000 cùng nghĩa vụ hoàn 450.000, không bỏ sự kiện để giữ nhãn đã hủy đơn giản.
- Cho trước lệnh hoàn O-D1 chưa rõ kết quả, khi nhận nhắc lại yêu cầu hoàn, thì không lập lệnh độc lập sử dụng lại cùng quyền.
- Cho trước một khoản thu và một nghĩa vụ hoàn đã được ghi, khi nhận lại các bản tin tương ứng, thì không tăng tiền hoặc lượng; kết quả trả về liên kết bản gốc.

</details>

### Bài 4. Bàn giao đính chính có thẩm quyền cho một phần đơn

Đây là ca độc lập `O-Z`. Đơn có LZ1 gồm hai A, đơn giá 300.000, giảm phân bổ cả dòng 60.000; LZ2 gồm một B, đơn giá 300.000, giảm phân bổ 40.000. Phí giao toàn đơn là 20.000, không có thuế hoặc phụ phí khác. `PAY-Z` đã thu thành công toàn bộ một lần. KZ1 chứa một A và một B; KZ2 chứa một A. Hai kiện đều đã bàn giao. Không có yêu cầu hủy, trả hay quyền hoàn được duyệt.

KZ2 có bằng chứng giao thành công hợp lệ một A. Nguồn có thẩm quyền của KZ1 từng phát phiên bản 5 báo giao thành công hai đơn vị và hệ thống đã ghi nhận. Sau đối soát, chính nguồn này phát bản đính chính phiên bản 6: phiên bản 5 gán nhầm kết quả, hai đơn vị KZ1 thực tế vẫn do hãng giữ để tiếp tục giao. Người có quyền đã xác minh và chấp thuận đính chính, liên kết rõ bản gốc. Phiên bản của KZ1 chỉ so trong KZ1; không so với KZ2.

Sau đính chính, hệ thống nhận một bản đang giao phiên bản 4 của KZ1, một lần gửi lại bản đính chính 6 với mã thông báo mới, và một thông báo lặp của PAY-Z. Chưa có kết quả giao mới hay thay đổi tiền khác.

Yêu cầu đầu ra:

1. Tính tổng phải trả, đã thu, đã hoàn và thu ròng; lập bảng lượng giao theo từng kiện trước/sau đính chính và sau các bản nhận lại.
2. Bàn giao một hàng đặc tả cho đính chính 6 có đối tượng gốc, căn cứ, kết quả hiệu lực, tác động lượng/tiền và thông tin cho người dùng.
3. Nêu phần lịch sử phải giữ, tác động bị cấm và chủ thể chịu trách nhiệm nếu sau đó xuất hiện hai kết quả cuối không phân giải được.
4. Viết bốn tiêu chí Given–When–Then bảo vệ phạm vi kiện, chống áp dụng đính chính hai lần, tiền và thông báo cho khách.

<details>
<summary>Phần tự đối chiếu bài 4</summary>

1. Tiền hàng LZ1 là 600.000 − 60.000 = 540.000, mỗi A thực trả 270.000; LZ2 là 300.000 − 40.000 = 260.000. Tổng hàng 800.000 cộng phí 20.000 bằng 820.000. PAY-Z chỉ ghi thu 820.000, đã hoàn 0 và thu ròng 820.000; sửa kết quả giao không tự phát sinh quyền hoàn.

   | Thời điểm xử lý | KZ1 được công nhận đã giao | KZ2 được công nhận đã giao | Tổng giao hiện tại | Hàng còn do hãng giữ theo bằng chứng |
   | :--- | ---: | ---: | ---: | ---: |
   | Trước đính chính, theo kết quả 5 chưa bị bác bỏ | 2 | 1 | 3 | 0 theo dữ liệu lúc đó |
   | Sau đính chính 6 đã được chấp thuận | 0 | 1 | 1 | 2 ở KZ1 |
   | Sau bản trung gian 4, đính chính 6 lặp và PAY-Z lặp | 0 | 1 | 1 | 2 ở KZ1 |

   Bảng phân biệt điều từng được ghi nhận với kết quả đã được sửa có căn cứ. Không xóa bản 5; ghi rằng kết quả đó đã bị đính chính, khác với việc có hàng giao thật rồi khách trả.

2. Một hàng đặc tả hợp lệ: `CORR-KZ1-6` → bản gốc kết quả 5 của KZ1 → nguồn và người duyệt đã xác minh gán nhầm → thay kết quả hiện tại của đúng hai đơn vị KZ1 từ đã giao sang còn do hãng giữ. Liên kết quyết định, bằng chứng đối soát và hai phân bổ hàng; giữ KZ2 đã giao một. Tác động tiền bằng 0, không tăng tồn bán được, không tạo hồ sơ nhận trả. Người xem được thông báo đây là sửa kết quả giao trước đó và KZ1 đang tiếp tục được giao, không nói khách đã trả hàng hoặc đã được hoàn tiền.

3. Giữ bản gốc, nội dung đính chính, căn cứ, người có quyền, thời điểm ghi nhận/hiệu lực và liên kết tác động; thông báo lặp trỏ cùng quyết định. Bản 4 chỉ bổ sung lịch sử cũ, không vô hiệu bản 6. Nếu có mâu thuẫn cuối chưa giải quyết, nhóm đối soát vận chuyển chịu trách nhiệm xác minh đúng KZ1; khóa kết luận giao mới đang tranh chấp và thông báo kết quả chưa có căn cứ, không tự chọn theo giờ nhận. Khóa không được xóa giao thật của KZ2 hoặc tiền thật của PAY-Z.

4. Bốn tiêu chí mẫu:
   - **Given** bản 6 được xác minh và duyệt cho KZ1, **When** áp dụng đính chính, **Then** tổng giao hiện tại là 1 từ KZ2, hai đơn vị KZ1 chưa được công nhận giao, còn bản 5 được giữ với liên kết bị đính chính.
   - **Given** CORR-KZ1-6 đã áp dụng, **When** nhận lại dưới mã thông báo khác, **Then** lượng không giảm thêm, không thay KZ2 và không tạo một đính chính nghiệp vụ thứ hai.
   - **Given** PAY-Z thành công 820.000, chưa có quyền hoàn, **When** nhận đính chính giao và thông báo thu lặp, **Then** đã thu vẫn 820.000, đã hoàn 0, không tự hoàn hay cộng tồn bán lại.
   - **Given** khách đã được thông tin về bản sửa 6, **When** nhận bước trung gian 4 hoặc bản sửa lặp, **Then** không phát lại thông báo mâu thuẫn; lịch sử thể hiện bản tin cũ và kết quả hiện tại đã có căn cứ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thời điểm hệ thống nhận bản tin không đủ để chọn kết quả có hiệu lực?
2. Mã thông báo khác nhau có chứng minh có hai khoản thu hoặc hai lần giao thật không?
3. So phiên bản 12 của K1 với phiên bản 7 của K2 có thể kết luận K1 mới hơn cho cả đơn không?
4. Khi nào thông tin đến sau chỉ bổ sung lịch sử, và khi nào có thể thay kết quả đã công nhận?
5. Vì sao đơn đã hết khả năng giao vẫn phải ghi nhận một khoản thu muộn đã được xác minh?
6. Chưa biết kết quả giao dịch hoàn có đồng nghĩa còn toàn bộ quyền để tạo lệnh độc lập khác không?
7. Công nhận giao một phần, nhận trả và nhập bán lại khác nhau thế nào khi các chứng từ đến sai thứ tự?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–7</summary>

1. Thời điểm nhận chỉ cho biết hệ thống biết lúc nào; nguồn có thể gửi chậm hoặc gửi lại. Cần đối tượng, phạm vi, căn cứ, quan hệ với quyết định và bảo đảm thứ tự của nguồn để xác định tác động.
2. Không. Một nghiệp vụ có thể phát nhiều thông báo. Phải nhận diện giao dịch hoặc lần giao và phạm vi nguồn; ngược lại, hai giao dịch thật khác nhau không được gộp chỉ vì trùng tiền và giờ.
3. Không. Phiên bản chỉ có nghĩa trong phạm vi mà nguồn cam kết, ở đây là từng kiện. Mỗi kiện có lượng và bằng chứng riêng; tổng đơn phải tổng hợp chứ không chọn số phiên bản lớn nhất.
4. Bước trung gian cũ của cùng đối tượng chỉ bổ sung lịch sử khi kết quả mới hơn đã được chứng minh. Sự thật mới hợp lệ hoặc đính chính đúng thẩm quyền có thể đổi kết quả, nhưng phải qua kiểm tra điều kiện và liên kết bằng chứng gốc.
5. Vì tiền thực tế của khách vẫn tồn tại dù cam kết thực hiện không còn. Bỏ khoản thu làm mất nghĩa vụ xử lý; cần ghi thu thật rồi hoàn hoặc xử lý theo chính sách đã nêu, không chiếm quyền giữ hàng đã cấp cho đơn khác.
6. Không. Phần quyền đang được một lệnh xử lý hoặc chưa rõ kết quả phải tiếp tục được kiểm soát; nếu cấp lại, lệnh cũ thành công muộn có thể làm hoàn hai lần. Cần xác minh và quản lý các lần thử theo cùng nghĩa vụ.
7. Giao là sự thật giao tới khách; nhận trả là sự thật hàng quay về; nhập bán lại còn cần điều kiện chất lượng. Đến sai thứ tự không cho phép một bằng chứng thay cả ba hoặc tự cộng tồn khả dụng; phải nối đúng dòng, lượng và chứng từ nguồn.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt thời điểm nguồn, tiếp nhận, quyết định và hiệu lực; không dùng một dấu thời gian thay mọi căn cứ.
- [ ] Mỗi bản tin xác định đúng nguồn, phạm vi tài khoản, đơn, kiện/phần lượng hoặc giao dịch tiền liên quan.
- [ ] Lưu danh tính thông báo riêng với danh tính tác động; thử cả nhận trùng cùng mã và khác mã nhưng cùng nghiệp vụ.
- [ ] Chỉ so phiên bản trong phạm vi được bảo đảm; các kiện và các lần thử độc lập không ghi đè nhau.
- [ ] Bản tin trung gian cũ không làm lùi kết quả đã chứng minh, không cộng lượng/tiền hoặc thông báo khách lần nữa.
- [ ] Khoản thu muộn được ghi nhận đúng một lần; không hồi sinh quyền giữ đã hết hoặc lấy sản phẩm cuối của đơn khác.
- [ ] Yêu cầu hủy được kiểm tra ở cửa quyết định; lưu cả kết quả và bằng chứng bàn giao/hủy đang hiệu lực.
- [ ] Khoản hoàn dùng phân bổ giá gốc, đúng quyền và nguồn thu; lệnh chưa rõ giữ hạn mức, không tạo hoàn độc lập trùng.
- [ ] Giao lịch sử, nhận trả và nhập bán lại có chỉ tiêu riêng; thông báo thất bại không tự tăng tồn bán.
- [ ] Đính chính liên kết bản gốc, căn cứ và người có quyền; áp dụng lại không tạo tác động lần hai.
- [ ] Chờ xác minh và mâu thuẫn có lý do, chủ thể, tác động khóa và điều kiện thoát; không bịa chứng từ để điền chuỗi.
- [ ] Readback màn hình, lịch sử, số lượng, tiền và thông báo cùng khớp; bản xuất chỉ chứa thông tin cần theo quyền người xem.

## Kết luận sử dụng khi phân tích một tích hợp đơn hàng

Thông tin đến muộn không đồng nghĩa thông tin sai. Thông tin đến sau cũng không mặc nhiên có quyền ghi đè. Cần bắt đầu từ đối tượng và sự thật nghiệp vụ mà thông tin khẳng định, sau đó kiểm chứng nguồn, phạm vi, quan hệ với bằng chứng và điều kiện quyết định.

Khi bàn giao, người phân tích phải chỉ ra được: **giữ gì trong lịch sử, áp dụng gì vào hiện tại, điều gì không được cộng lại và mâu thuẫn nào cần người xử lý**. Nếu câu trả lời chỉ là “sắp theo thời gian” hoặc “chỉ cho trạng thái tăng”, đặc tả vẫn thiếu các ca làm mất hàng và mất tiền nhất.

Kết quả đáng tin cậy là kết quả vừa giải thích được trạng thái hiện tại, vừa truy được mọi đơn vị hàng và mọi khoản tiền về đúng bằng chứng, kể cả khi các bên không kể câu chuyện theo cùng một thứ tự.

## Tài liệu tham khảo

1. [Stripe — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra phần thứ tự và thông báo lặp để làm rõ bảo đảm của nguồn; dùng làm căn cứ hỏi hợp đồng tiếp nhận, không thay chính sách hủy/giao của nhà bán.
2. [Shopify Developers — Verify webhook deliveries](https://shopify.dev/docs/apps/build/webhooks/verify-deliveries): Tra xác minh nguồn và nhận diện lần gửi trùng; phân biệt an toàn tiếp nhận thông báo với quyết định áp dụng tác động nghiệp vụ.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn một phần, trạng thái xử lý và giới hạn theo khoản thu gốc để phân biệt nghĩa vụ hoàn với tiền đã hoàn thực tế. Giá, phân bổ ưu đãi và chính sách giữ hàng trong bài là giả định ca.
