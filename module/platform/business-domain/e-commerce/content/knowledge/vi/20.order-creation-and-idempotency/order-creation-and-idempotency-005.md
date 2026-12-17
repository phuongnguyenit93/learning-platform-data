# Phân biệt khách bấm lại, mạng gửi lại và khách chủ động mua lần nữa

> **Trọng tâm bài học:** Phân loại bản gửi lại theo danh tính và nội dung của lần xác nhận, đồng thời nhận diện cam kết mua thêm có chủ ý dù giỏ giống nhau. **Nguyên tắc cốt lõi:** Một lần truyền mới không tự tạo nghĩa vụ mới; bảo vệ riêng số đơn, quyền giữ hàng, lượt ưu đãi và tiền, còn một lần mua thêm phải được khách xác nhận theo điều kiện hiện tại.

## Mục tiêu học tập

- Phân biệt cú bấm, bản truyền, lần xác nhận mua, đơn và lần thử thanh toán bằng ý nghĩa nghiệp vụ của từng đối tượng.
- Thiết kế ma trận phát lại khớp, xung đột nội dung, kết quả chưa rõ và mua thêm có xác nhận mới.
- Đối chiếu riêng đơn, số lượng giữ, lượt ưu đãi, thu và hoàn khi nhận nhiều bản của cùng lần mua.
- Tính tổng tiền và quyền hoàn theo đúng đơn nguồn khi khách mua thêm cùng mặt hàng nhưng khác quyền ưu đãi.
- Viết tiêu chí nghiệm thu cho hai ý định tranh sản phẩm cuối, tiền đến muộn và phục hồi mà không đổi nghĩa nút thử lại.

## 1. Cùng một giỏ hàng có thể đại diện cho những ý định khác nhau

Khách bấm nút “Đặt hàng”, chờ vài giây rồi bấm thêm một lần. Ứng dụng nhận lỗi kết nối và tự truyền lại yêu cầu. Một giờ sau, khách mở đơn vừa mua, chọn “Mua thêm một đơn giống vậy” rồi xác nhận lại. Cả ba trường hợp đều có thể mang cùng danh sách sản phẩm, số lượng và địa chỉ, nhưng không được tạo ra cùng một cách xử lý nghiệp vụ.

Trong hai trường hợp đầu, khách thường đang tìm kết quả của **một lần xác nhận mua đã có**. Trường hợp cuối là **một lần xác nhận mua mới**, có thể tạo thêm đơn và nghĩa vụ thanh toán mới. Nếu chỉ nhìn “nội dung giống nhau”, hệ thống sẽ chặn nhầm lần mua thật. Nếu cứ có yêu cầu mới là tạo đơn mới, hệ thống sẽ giữ hàng, dùng ưu đãi hoặc thu tiền hai lần cho một ý định.

Đối tượng cần nhận diện không phải là cú nhấp chuột, gói tin hay giỏ hàng. Đó là **lần xác nhận mua của một chủ thể trong một phạm vi giao dịch**. Mỗi lần xác nhận cần gắn với một nội dung đã chốt, một danh tính ổn định và một kết quả có thể tìm lại.

Bài này tập trung vào các quyết định thương mại điện tử: khi nào giữ nguyên đơn cũ, khi nào từ chối dữ liệu không khớp, khi nào chờ đối chiếu và khi nào cho phép tạo một đơn mới. Cơ chế giao tiếp chỉ có ý nghĩa ở những điểm nó bảo vệ được hàng, tiền và quyền lợi của khách.

### 1.1. Ba câu hỏi mở đầu buổi phân tích

1. Khách đang hỏi lại kết quả của lần mua trước hay đang cam kết mua thêm?
2. Bằng chứng nào nối yêu cầu hiện tại với đúng lần xác nhận và nội dung khách đã đồng ý?
3. Nếu chưa biết lần trước thành công hay chưa, hành động nào không làm phát sinh thêm nghĩa vụ ngoài ý muốn?

Không trả lời được ba câu này thì chưa nên thiết kế quy tắc “chống trùng trong 30 giây”. Khoảng thời gian có thể giúp phát hiện tình huống đáng nghi, nhưng không chứng minh ý định.

## 2. Phân biệt hành vi quan sát được với ý định nghiệp vụ

### 2.1. Khách bấm lại không phải lúc nào cũng là mua lần nữa

Có ít nhất bốn nghĩa của một cú bấm tiếp theo:

| Hành vi khách nhìn thấy | Ý nghĩa có thể có | Cách xử lý cần thiết |
| :--- | :--- | :--- |
| Bấm tiếp nút đặt hàng khi màn hình còn xoay | Muốn biết lần xác nhận vừa rồi đã được nhận chưa | Tra hoặc tiếp tục đúng lần xác nhận đang có |
| Bấm “Thử lại” sau lỗi mạng chưa rõ kết quả | Muốn hoàn tất hoặc tìm lại kết quả của lần trước | Dùng lại danh tính lần xác nhận, không mở đơn mới tùy tiện |
| Bấm “Thanh toán lại” trên một đơn đã có | Muốn đáp ứng nghĩa vụ tiền của đơn đó | Tạo hoặc tiếp tục lần thử thanh toán theo chính sách của đơn, không tạo đơn mua mới |
| Bấm “Mua thêm một đơn giống vậy” rồi xác nhận lại | Chấp nhận một cam kết mua mới | Tạo lần xác nhận mới sau khi kiểm tra điều kiện hiện tại |

Tên nút không đủ nếu hành vi thực tế trái nghĩa. Một nút ghi “Thử lại” nhưng âm thầm cấp danh tính mua mới sẽ làm người dùng tưởng đang phục hồi thao tác trong khi thực tế đang mua thêm.

### 2.2. Mạng gửi lại không phải một ý định mới

Mạng hoặc ứng dụng có thể truyền nhiều bản của cùng một yêu cầu do chưa nhận được phản hồi, mất kết nối hoặc khôi phục sau khi ứng dụng đóng. Từ góc nhìn nghiệp vụ, số lần truyền không tăng số lần khách đồng ý mua.

Không cần biết chắc bản truyền thứ hai do khách bấm, ứng dụng tự gửi hay một tầng trung gian gửi lại mới áp dụng được quy tắc. Khi yêu cầu mang cùng danh tính xác nhận và cùng nội dung đã chốt, nó phải được đối xử như việc hỏi lại hoặc tiếp tục **cùng một lần mua**.

Ngược lại, không nên dựa vào một cờ do phía gửi tự khai như `is_retry = false` để cho phép tạo đơn thứ hai. Cờ mô tả cách gửi không thay thế được bằng chứng xác nhận mua mới.

### 2.3. Mua lần nữa phải có một lần xác nhận mới

Một lần mua mới có thể giống hệt lần trước về hàng và địa chỉ. Khách có thể chủ động mua hai đơn riêng để gửi quà vào hai dịp, dùng hai phương thức thanh toán hoặc tách theo nhu cầu cá nhân. Không thể coi mọi giỏ giống nhau trong ngày là trùng.

Điều cần có là một bước xác nhận mới đủ rõ:

- Khách biết thao tác này tạo **đơn khác**, không phải mở lại đơn trước.
- Hệ thống trình bày lại điều kiện hiện tại cần khách chấp nhận: sản phẩm, số lượng, giá, ưu đãi, phí và thông tin thực hiện.
- Danh tính lần xác nhận mới khác danh tính của lần cũ.
- Quy tắc hàng, ưu đãi và thanh toán được kiểm tra cho lần mua mới, không sao chép quyền đã dùng của đơn trước.

Danh tính mới là điều kiện kỹ thuật cần để phân biệt, nhưng **chỉ có một khóa khác chưa chứng minh khách muốn mua thêm**. Luồng giao diện và hành động xác nhận phải tạo được ý nghĩa đó; nếu ứng dụng tự đổi khóa mỗi lần gặp lỗi thì hệ thống vẫn tạo trùng dưới những khóa hợp lệ khác nhau.

## 3. Đặt đúng đơn vị nhận diện: một lần xác nhận mua

### 3.1. Các danh tính không thay thế nhau

| Danh tính | Trả lời câu hỏi nào? | Có thay đổi khi gửi lại cùng lần mua không? |
| :--- | :--- | :--- |
| Mã giỏ và phiên bản giỏ | Khách đang xem tập hàng, số lượng nào? | Có thể giữ nguyên, nhưng chưa đủ nhận diện lần mua |
| Mã lần xác nhận mua | Khách đã xác nhận cam kết nào? | Không |
| Mã lần truyền | Bản yêu cầu nào đang được xử lý hoặc điều tra? | Có thể thay đổi |
| Mã đơn | Cam kết bán nào đã được tạo? | Không tạo mã đơn thứ hai chỉ vì gửi lại |
| Mã lần thử thanh toán | Lần tương tác nào nhằm trả tiền cho nghĩa vụ của đơn? | Có thể có lần thử khác theo quy tắc tiền riêng |
| Mã giao dịch thu | Khoản tiền thực tế nào đã được ghi nhận? | Không nhân bản theo số bản tin nhận |
| Mã yêu cầu hoàn | Nghĩa vụ hoàn nào đang được thực hiện? | Không đổi chỉ để vượt qua kết quả chưa rõ |

Một lần xác nhận có thể được truyền ba lần, tạo một đơn và sau đó có hai lần thử thanh toán vì lần thử đầu thất bại đã được xác minh. Điều này không có nghĩa có ba đơn hoặc hai ý định mua.

### 3.2. Phạm vi danh tính phải đủ rõ

Quy ước minh họa của bài là nhận diện một lần xác nhận bằng bộ:

```text
phạm vi cửa hàng + chủ thể được phép + loại thao tác + mã lần xác nhận
```

Đây là một mô hình nghiệp vụ để thảo luận, không phải yêu cầu mọi hệ thống phải dùng đúng bốn cột như trên. Điểm bắt buộc là không nhầm yêu cầu của cửa hàng khác, người mua khác hoặc loại thao tác khác thành cùng một lần mua.

Với khách chưa đăng nhập, cần một cách nối lần xác nhận với phiên hoặc bằng chứng sở hữu được phép sử dụng. Biết một mã lần xác nhận không mặc nhiên cho quyền xem đơn, địa chỉ hay kết quả thanh toán của người khác. Tính duy nhất và kiểm soát truy cập là hai yêu cầu độc lập.

### 3.3. Mã giỏ không phải mã lần xác nhận

Một giỏ có thể được mua nhiều lần nếu sản phẩm được giữ lại để mua định kỳ hoặc được sao chép từ đơn cũ. Cùng một phiên bản giỏ cũng không tự nói khách muốn mua thêm hay đang hỏi lại lần trước.

Theo chiều ngược lại, khách có thể sửa giỏ đang dùng sau khi đã đặt xong. Thay đổi giỏ hiện hành không được làm nội dung của lần xác nhận cũ tự đổi. Lần xác nhận phải nối với bản dữ kiện đã chốt, không chỉ trỏ tới một giỏ còn có thể chỉnh sửa.

## 4. Chốt nội dung nào phải giống khi gửi lại

### 4.1. Bản xác nhận phải mang ý nghĩa kinh tế rõ ràng

Để so sánh một yêu cầu gửi lại, BA cần chốt tập dữ kiện có ý nghĩa đối với cam kết mua. Ví dụ:

- Cửa hàng hoặc người bán và loại luồng đặt hàng.
- Các dòng, biến thể, số lượng và đơn vị tính được khách xác nhận.
- Bản báo giá hoặc bản tính tiền cùng điều kiện hiệu lực được áp dụng.
- Mã hoặc quyền ưu đãi được đề nghị và kết quả áp dụng đã xác nhận.
- Nhóm nhận hàng, phương thức giao và bản dữ kiện địa chỉ cần thiết.
- Phương án thanh toán nếu nó làm thay đổi điều kiện chấp nhận đơn.
- Những lựa chọn như xuất hóa đơn, gói quà hoặc lịch giao nếu chúng làm thay đổi cam kết.

Tập này phụ thuộc mô hình bán. Không cần đưa mọi dữ liệu kỹ thuật vào điều kiện “giống nhau”, cũng không được chỉ so tổng tiền rồi kết luận hai lần xác nhận là một.

### 4.2. Tránh coi chi tiết truyền tin là nội dung mua mới

| Thay đổi giữa hai bản truyền | Có phải thay đổi cam kết mua không? | Quy tắc minh họa |
| :--- | :--- | :--- |
| Mã theo dõi bản truyền khác | Không | Vẫn cùng lần xác nhận |
| Thời điểm gửi lại khác | Không | Không sinh đơn mới vì đồng hồ khác |
| Thứ tự trình bày hai dòng tương đương đổi | Không nhất thiết | So theo biểu diễn nghiệp vụ chuẩn đã quy định |
| Số lượng áo từ 2 thành 3 | Có | Cùng mã xác nhận thì báo không khớp, không âm thầm sửa |
| Đổi sang giao nhanh có phí cao hơn | Có | Cần nội dung xác nhận mới hoặc luồng sửa đơn được phép |
| Giá danh mục hiện tại đã đổi nhưng yêu cầu vẫn tham chiếu đúng bản được chấp nhận | Không làm đổi đơn cũ | Tìm lại kết quả cũ, không tính lại đơn đã chốt |
| Thông tin kỹ thuật phục vụ xác thực được làm mới | Không mặc nhiên | Kiểm tra quyền lại nhưng không coi làm mới xác thực là mua mới |

Không nên lưu thông tin nhạy cảm không cần thiết chỉ để so sánh. Bản dữ kiện chuẩn, dấu vết phiên bản hoặc biểu diễn bất biến có thể phục vụ đối chiếu; cách triển khai cần bảo vệ dữ liệu và đủ giải thích vì sao yêu cầu được coi là khớp hoặc không khớp.

### 4.3. Cùng mã nhưng nội dung khác phải có kết quả riêng

Giả sử mã `CONF-825-1` đã gắn với hai áo. Bản gửi sau vẫn mang mã này nhưng yêu cầu ba áo. Có ba việc không được làm:

1. Ghi đè bản đầu thành ba áo rồi nói đây vẫn là cùng đơn.
2. Tạo đơn thứ hai bằng cùng mã mà không thông báo xung đột.
3. Trả mã đơn cũ như thể ba áo đã được chấp nhận, trong khi đơn cũ chỉ có hai.

Kết quả đúng phải cho người dùng biết dữ liệu không còn khớp với lần xác nhận đó. Nếu khách thực sự muốn mua thêm hoặc thay đổi đơn, luồng tiếp theo phải nói rõ lựa chọn nào đang được thực hiện và kiểm tra quyền hiện tại tương ứng.

## 5. Ma trận quyết định cho yêu cầu đến sau

Bảng dưới dùng quy ước: **khớp** nghĩa là cùng phạm vi, cùng chủ thể có quyền, cùng danh tính xác nhận và cùng nội dung nghiệp vụ bất biến. “Chưa thấy kết quả” không đồng nghĩa “chưa từng xảy ra”.

| Yêu cầu hiện tại | Kết quả đã biết của lần trước | Quyết định nghiệp vụ | Điều tuyệt đối không suy ra |
| :--- | :--- | :--- | :--- |
| Cùng lần xác nhận, nội dung khớp | Đã chấp nhận, có đơn | Trả hoặc tìm lại đúng đơn và kết quả của lần đó | Không tạo đơn khác vì phản hồi trước bị mất |
| Cùng lần xác nhận, nội dung khớp | Đang xử lý, chưa có kết quả cuối | Trả trạng thái đang xử lý hoặc tiếp tục theo cùng luồng được kiểm soát | Không chạy thêm luồng đặt độc lập |
| Cùng lần xác nhận, nội dung khớp | Đã từ chối cuối cùng theo chính sách của luồng | Tìm lại kết quả từ chối; muốn thử một lần mua mới phải xác nhận lại | Không tự đổi quyết định cũ khi tồn hoặc giá thay đổi |
| Cùng lần xác nhận, nội dung khác | Bất kỳ trạng thái đã ghi nhận nào | Báo nội dung không khớp; bảo toàn bản trước | Không âm thầm gộp hai cam kết |
| Danh tính mới, xác nhận mua thêm hợp lệ | Đơn cũ đã được nhận diện | Đánh giá một lần mua mới theo điều kiện hiện tại | Không cấp lại mã ưu đãi đã hết quyền |
| Danh tính mới nhưng do luồng thử lại tự tạo | Lần trước còn chưa rõ | Điều tra/khôi phục ý định cũ; không xem khóa mới là đủ bằng chứng mua thêm | Không dồn rủi ro tạo hai đơn sang khách |
| Không còn bản tra cứu ngắn hạn nhưng có dấu vết đơn cũ | Có thể đã chấp nhận | Dùng cơ chế phục hồi/đối chiếu được phép | Không coi mất bộ nhớ chống lặp là quyền tạo mới |
| Không có bằng chứng hợp lệ về lần cũ và khách muốn mua tiếp | Chưa xác định được | Trình bày rủi ro, tìm lại đơn theo quyền và đưa ra quyết định rõ trước cam kết mới | Không khẳng định “đặt thất bại” chỉ từ một màn hình lỗi |

Sơ đồ sau phân loại **quyền xử lý**, không dùng việc nhận một bản truyền mới làm bằng chứng khách đã mua thêm:

```mermaid
flowchart TD
    A["Nhận bản yêu cầu và ngữ cảnh hành động"] --> B{"Chủ thể có quyền trong đúng phạm vi?"}
    B -- "Không" --> X["Từ chối truy cập, không lộ đơn cũ"]
    B -- "Có" --> C{"Nối được với lần xác nhận đã có?"}
    C -- "Có" --> D{"Nội dung khớp bản đã chốt?"}
    D -- "Không" --> Y["Báo xung đột, không sửa hoặc tạo đơn"]
    D -- "Có" --> E{"Có kết quả đặt cuối cùng?"}
    E -- "Có" --> F["Tìm lại đơn hoặc kết quả từ chối của lần đó"]
    E -- "Chưa" --> G["Tiếp tục hoặc đối chiếu cùng công việc, không nhân tác động"]
    C -- "Không" --> H{"Có xác nhận mua mới rõ và điều kiện hiện tại?"}
    H -- "Không" --> I["Phục hồi lần cũ hoặc làm rõ, chưa mở cam kết mới"]
    H -- "Có" --> J["Kiểm tra tồn, ưu đãi và điều kiện chấp nhận mới"]
    J --> K["Chốt một kết quả cho lần mua mới, giữ riêng lịch sử cũ"]
```

Nhánh F trả kết quả đặt có căn cứ, không khẳng định trạng thái tiền hay giao hàng chưa được xác minh. Nhánh G có thể tiếp tục phần việc còn thiếu theo hợp đồng, nhưng không cấp thêm quyền giữ, lượt mã hoặc khoản thu cho cùng nghĩa vụ. Nhánh K vẫn có thể bị từ chối vì hết hàng; có ý định mới hợp lệ không có nghĩa luôn được chấp nhận.

### 5.1. Kết quả của lần xác nhận và tình trạng hiện tại của đơn

Gửi lại lần xác nhận đã thành công phải chỉ về cùng đơn. Tuy nhiên, đơn đó có thể hiện đã giao, đã hủy một phần hoặc đã hoàn tiền. Vì vậy nên phân biệt:

- **Kết quả đặt hàng:** lần xác nhận đã được chấp nhận và tạo `O-825`.
- **Tình trạng hiện tại:** đơn `O-825` đang có nghĩa vụ nào, dòng nào còn giao, tiền nào đã thu hoặc hoàn.

Có thể trả lại biên nhận ban đầu và kèm đường dẫn tới tình trạng hiện tại, hoặc trình bày cả hai theo hợp đồng luồng. Không được vì đơn đã hủy mà gửi lại mã cũ lại tạo đơn thay thế. Khách phải xác nhận một lần mua mới nếu muốn mua lại sau hủy.

### 5.2. Từ chối cuối cùng khác kết quả chưa rõ

Bài này giả định một lần xác nhận đã được từ chối cuối cùng thì kết quả đó được giữ cho lần xác nhận ấy. Nếu khách muốn đặt lại sau khi điều kiện thay đổi, hệ thống cho họ xem và xác nhận một lần mới.

Một lỗi kết nối trước khi biết kết quả không phải từ chối cuối cùng. Giao diện không nên biến lỗi kỹ thuật đó thành thông điệp “đơn chắc chắn chưa được tạo”. Cần giữ danh tính cũ để truy vấn hoặc phục hồi, kể cả khi khách đóng ứng dụng rồi quay lại.

## 6. Thiết kế trải nghiệm để ý định không bị đổi nghĩa

### 6.1. Tách các hành động theo câu hỏi của khách

```text
Tôi vừa đặt, kết quả ở đâu?
    → Xem kết quả lần xác nhận hiện tại.

Tôi có đơn rồi nhưng chưa trả tiền thành công.
    → Thanh toán cho chính đơn đó.

Tôi muốn đổi số lượng hoặc địa chỉ của đơn đã đặt.
    → Yêu cầu sửa đúng đơn, trong phạm vi còn cho phép.

Tôi muốn có thêm một đơn giống đơn trước.
    → Tạo nội dung mua mới, kiểm tra lại và xác nhận mua thêm.
```

Bốn nhánh này không nên cùng gọi một thao tác “tạo đơn” mà không phân biệt ranh giới. Chúng làm thay đổi các nghĩa vụ khác nhau.

### 6.2. Những thông điệp có thể dùng trong đặc tả

| Tình huống đã xác minh | Thông điệp gợi ý | Hành động tiếp theo |
| :--- | :--- | :--- |
| Đang xử lý cùng lần xác nhận | “Yêu cầu mua của bạn đang được xử lý. Chưa cần đặt lại.” | Xem tiến độ hoặc tìm lại kết quả |
| Đã tìm thấy đơn cũ | “Lần đặt này đã tạo đơn O-825.” | Xem đơn O-825 |
| Nội dung cùng mã bị thay đổi | “Thông tin vừa gửi khác lần xác nhận trước. Đơn cũ chưa được thay đổi.” | Xem lại đơn hoặc xác nhận một lần mua mới |
| Khách chọn mua thêm sau khi đã biết đơn trước | “Bạn đang tạo thêm một đơn, không thay thế đơn O-825.” | Xem giá hiện tại và xác nhận |
| Kết quả tiền còn chưa rõ | “Đang đối chiếu thanh toán của đơn O-825.” | Không đề nghị trả tiền mới cho một đơn mua mới |

Thông điệp cần dựa trên bằng chứng thật. Nếu mới thấy một bản yêu cầu nhưng chưa biết có đơn hay chưa, không được ghi “đã tạo đơn O-825”. Nếu biết đơn đã tạo nhưng thanh toán còn chờ, không nên dùng một câu mơ hồ “giao dịch thất bại” cho cả hai.

### 6.3. Chặn bấm nhiều lần chỉ là hỗ trợ trải nghiệm

Vô hiệu hóa nút sau lần bấm đầu giúp giảm nhầm lẫn. Nó không bảo vệ đủ vì khách có thể tải lại trang, mở hai tab, dùng thiết bị khác hoặc bản truyền cũ còn đang trên đường.

Yêu cầu nghiệp vụ cần được kiểm chứng tại điểm chấp nhận, nơi các luồng cạnh tranh có thể cùng tác động tới hàng, ưu đãi và đơn. Không để màn hình “đã khóa nút” trở thành bằng chứng duy nhất rằng không thể có hai tác động.

Với hai tab cùng chứa **một lần xác nhận đã phát hành**, cùng mã và nội dung phải cùng về một kết quả. Với hai tab độc lập đã được khách chủ động xác nhận là **hai lần mua**, có thể có hai đơn nếu đủ điều kiện. Nếu sản phẩm chỉ còn một, hai ý định thật vẫn phải cạnh tranh hàng theo chính sách, chứ không vì là hai khóa khác nhau mà cả hai đều được giữ hàng.

## 7. Bảo vệ riêng đơn, tồn, ưu đãi và tiền

Một lần mua chỉ tạo một đơn là chưa đủ. Có thể chỉ thấy một đơn trên màn hình nhưng hai lần giữ tồn, hai lượt dùng mã hoặc hai khoản thu đã phát sinh ở các nhánh khác.

### 7.1. Bảng tác động cần đối chiếu

| Đối tượng | Bất biến khi gửi lại cùng lần xác nhận | Cách phát hiện sai |
| :--- | :--- | :--- |
| Đơn | Tối đa một cam kết đơn được chấp nhận cho lần xác nhận trong phạm vi đã định | Cùng xác nhận nối với hai đơn hiệu lực |
| Giữ hàng | Không có thêm quyền giữ độc lập cho cùng lượng của đơn | Tổng giữ vượt lượng còn phải cấp cho đơn |
| Ưu đãi | Không trừ thêm lượt dùng hoặc điểm cho cùng quyền lợi của đơn | Đơn giảm một lần nhưng sổ quyền lợi trừ hai lần |
| Nghĩa vụ tiền | Không tăng số tiền phải trả vì số bản truyền tăng | Một đơn có hai nghĩa vụ thu độc lập cho cùng giá trị |
| Thu tiền | Kết quả chưa rõ không tự cho phép thu mới; cùng giao dịch không cộng lại | Thu thành công vượt nghĩa vụ hợp lệ mà chưa có ngoại lệ được giải quyết |
| Thông báo | Không phát hành lại như hai lần mua khác nhau | Khách nhận hai xác nhận với hai ý nghĩa cam kết |
| Hoàn tiền về sau | Cùng quyền trả không tạo thêm quyền hoàn vì lần đặt bị phát lại | Tiền hoàn vượt nguồn thu và quyền hoàn của đúng phạm vi |

### 7.2. Một lần thử mới không phải một nghĩa vụ mới

Ví dụ, đơn `O-825` phải trả 750.000 đồng. Lần thử thanh toán `PAY-1` thất bại đã được xác minh, không có tiền thu thành công. Khách có thể thực hiện `PAY-2` cho **cùng nghĩa vụ 750.000 đồng** nếu quy trình cho phép.

Nếu `PAY-1` chỉ đang chờ kết quả, không được kết luận nó thất bại để cho một luồng khác thu thêm 750.000 đồng mà không kiểm soát. Trước hết cần biết hợp đồng xử lý kết quả chưa rõ, khả năng đối chiếu và cách xử lý khi có tiền đến muộn.

Cũng không được tạo `O-826` chỉ để “thanh toán lại” cho `O-825`. Khi đó việc phục hồi tiền bị biến thành thêm một cam kết hàng, có thể trừ thêm ưu đãi và giữ hàng lần nữa.

### 7.3. Luồng nhiều bước phải có kết quả giải thích được

Một yêu cầu có thể đi qua quyết định giá, cấp quyền ưu đãi, giữ tồn và khởi tạo thanh toán. Bài không giả định các hệ thống luôn cùng hoàn tất trong một khoảnh khắc. Yêu cầu cần đặc tả là:

- Bước nào chứng minh đơn đã được chấp nhận?
- Bước nào còn có thể chờ mà không làm khách hiểu nhầm?
- Nếu một tác động đã thành công và tác động khác chưa rõ, ai sở hữu việc phục hồi?
- Một bản gửi lại nối lại công việc cũ như thế nào thay vì làm lại toàn bộ từ đầu?
- Nếu không thể chấp nhận đơn, quyền giữ hàng, lượt dùng ưu đãi và tiền đã ghi nhận được giải quyết bằng bằng chứng nào?

Không hứa “xử lý đúng một lần” chỉ vì có mã chống trùng ở cửa nhận yêu cầu. Điều cần nghiệm thu là **hiệu ứng nghiệp vụ được bảo toàn qua mọi lần truyền và mọi điểm gián đoạn**.

## 8. Ví dụ hoàn chỉnh: ba lần truyền, một lần mua và một lần mua thêm

### 8.1. Dữ kiện và chính sách giả định

Cửa hàng S1 bán hai mặt hàng, tất cả số tiền dưới đây tính bằng đồng Việt Nam. Ví dụ không xét thuế tách riêng.

| Dòng | Sản phẩm | Số lượng | Đơn giá | Tiền trước giảm |
| :--- | :--- | ---: | ---: | ---: |
| L1 | Áo A | 2 | 300.000 | 600.000 |
| L2 | Bình B | 1 | 200.000 | 200.000 |
| **Tổng** | | **3** | | **800.000** |

Lần xác nhận `CONF-825-1` thuộc khách U1 và bản giỏ V7. Chính sách của ca:

- Mã `NEW80` giảm 80.000 đồng cho đơn đủ điều kiện, tối đa một lần cho U1.
- Phân bổ giảm theo giá trị dòng đã chốt: L1 nhận 60.000, L2 nhận 20.000. Trong L1, mỗi áo nhận 30.000.
- Phí giao tiêu chuẩn 30.000 đồng cho toàn đơn. Tách giao do vận hành không làm tăng phí khách phải trả.
- Lần xác nhận được chấp nhận khi nội dung báo giá còn hợp lệ, cửa hàng chốt được lượng hàng và quyền dùng mã theo quy tắc của ca. Thanh toán được theo dõi riêng nhưng đơn không bàn giao trước khi đủ điều kiện tiền đã công bố.
- Khách có thể trả một áo đủ điều kiện sau giao. Tiền hoàn dựa trên phân bổ gốc; không hoàn phí giao và không xét lại mã cho phần giữ trong tình huống này.
- Một lần mua thêm sau đó phải xét điều kiện hiện tại. Mã `NEW80` đã dùng thành công không được cấp lại chỉ vì giỏ giống đơn trước.

Tại lần mua đầu, cửa hàng đủ hàng. Bản xác nhận ghi nhận hai áo và một bình, địa chỉ D1, giao tiêu chuẩn, tổng phải trả 750.000 đồng:

```text
Tiền hàng sau giảm = 800.000 − 80.000 = 720.000
Tổng đơn          = 720.000 + 30.000 = 750.000
Mỗi áo thực trả   = 300.000 − 30.000 = 270.000
Bình thực trả     = 200.000 − 20.000 = 180.000
```

### 8.2. Lần bấm đầu đã thành công nhưng phản hồi bị mất

| Mốc | Việc xảy ra | Kết quả có bằng chứng |
| :--- | :--- | :--- |
| T0 | U1 xem bản V7 và xác nhận lần mua `CONF-825-1` | Nội dung xác nhận được gắn với danh tính này |
| T1 | Bản truyền `REQ-A` được nhận | Cửa hàng xử lý cùng lần xác nhận |
| T2 | Điều kiện chấp nhận đạt | Đơn `O-825` được tạo; giữ 2 A và 1 B; dùng mã một lượt |
| T3 | Khoản thu `CHG-825` thành công 750.000 | Một khoản thu cho nghĩa vụ của O-825 |
| T4 | Phản hồi tới ứng dụng bị mất | U1 chưa nhìn thấy kết quả; không làm T2 hoặc T3 biến mất |
| T5 | U1 bấm lại, bản `REQ-B` mang cùng xác nhận và nội dung | Tìm lại O-825, không giữ thêm hàng hoặc trừ thêm mã |
| T6 | Ứng dụng tự gửi bản `REQ-C` vì còn cơ chế khôi phục | Vẫn cùng kết quả O-825 và các tác động đã có |

Sau T6, số đúng phải là:

| Chỉ tiêu | Giá trị đúng | Không được biến thành |
| :--- | ---: | :--- |
| Lần xác nhận mua có ý nghĩa | 1 | 3 vì có ba bản truyền |
| Đơn được chấp nhận | 1 | 2 hoặc 3 |
| Áo giữ cho O-825 trước xuất | 2 | 4 hoặc 6 |
| Bình giữ cho O-825 trước xuất | 1 | 2 hoặc 3 |
| Lượt dùng NEW80 của U1 | 1 | 2 hoặc 3 |
| Tiền thu thành công | 750.000 | 1.500.000 hoặc 2.250.000 |

Việc trả lại O-825 phải kiểm tra U1 có quyền xem kết quả. Không lấy danh tính lần xác nhận làm đường vòng bỏ qua quyền truy cập.

### 8.3. Cùng mã nhưng đổi số lượng không phải bản phát lại hợp lệ

Ở T7, một tab cũ bị sửa thành ba áo rồi gửi vẫn với `CONF-825-1`. Nội dung mua lúc này khác V7 đã chốt.

Kết quả cần trả là xung đột nội dung. O-825 vẫn gồm hai áo và một bình, không tự đổi thành ba áo. Hệ thống phải hướng U1 tới một trong các lựa chọn có ý nghĩa:

- Xem O-825 để xác nhận họ đã mua gì.
- Yêu cầu sửa O-825 nếu chính sách và trạng thái hiện tại cho phép; đây là một quy trình riêng.
- Bắt đầu một lần mua mới nếu họ muốn có thêm hàng, sau khi được thông báo rõ đó là đơn khác.

Không được tự tạo một đơn mới từ bản T7 rồi dựa vào việc “khóa khác có thể đã được cấp” để nói rằng U1 đã đồng ý trả thêm.

### 8.4. Khách chủ động mua thêm một đơn giống trước

U1 mở O-825 và chọn “Mua thêm một đơn giống vậy”. Luồng mới sao chép mặt hàng để tiện nhập, nhưng không sao chép kết quả chấp nhận hay quyền ưu đãi.

Giả sử tại T8 giá hai mặt hàng và phí giao chưa đổi, cửa hàng đủ hàng, mã `NEW80` không còn quyền dùng cho U1. Trước khi xác nhận, hệ thống cho thấy:

```text
Hàng: 2 áo A và 1 bình B                800.000
NEW80: không còn đủ quyền dùng               0
Phí giao tiêu chuẩn                     30.000
Tổng phải trả cho ĐƠN MỚI               830.000
Đơn này không thay thế O-825.
```

U1 xác nhận lần mua mới `CONF-825-2`. Cửa hàng chấp nhận tạo O-826 và sau đó thu thành công 830.000 đồng. Đây không phải tạo trùng, dù hàng và địa chỉ giống O-825.

Bảng liên kết sau hai lần mua:

| Lần xác nhận | Nội dung đã chấp nhận | Đơn | Giảm giá | Khoản thu thành công |
| :--- | :--- | :--- | ---: | ---: |
| CONF-825-1 | V7: 2 A, 1 B, mã NEW80, giao thường | O-825 | 80.000 | 750.000 |
| CONF-825-2 | Bản xác nhận mới: 2 A, 1 B, không mã, giao thường | O-826 | 0 | 830.000 |
| **Tổng** | Hai lần xác nhận có chủ ý | **2 đơn** | **80.000** | **1.580.000** |

Nếu bản của `CONF-825-1` lại đến sau T8, nó vẫn chỉ về O-825. Nó không được sử dụng việc hiện nay U1 có thêm O-826 để thay thế liên kết cũ.

### 8.5. Trả một áo của đơn đầu không được lẫn với đơn mua thêm

Sau khi giao, U1 trả một áo của O-825 đủ điều kiện. Quyền hoàn là 270.000 đồng theo thực trả của áo ở O-825. Áo tương tự ở O-826 có giá khác vì không có mã; không lấy 300.000 đồng từ đơn sau để hoàn cho đơn trước.

Khi khoản hoàn RF-825-1 thành công:

```text
Thu O-825                 750.000
Hoàn một áo O-825          270.000
Thu ròng O-825             480.000

Hàng U1 giữ của O-825: một áo 270.000 + một bình 180.000 = 450.000
Cộng phí giao không hoàn                                      30.000
Đối chiếu thu ròng O-825                                     480.000

Thu O-826                 830.000
Tổng thu hai đơn         1.580.000
Tổng hoàn                 270.000
Thu ròng hai đơn         1.310.000
```

Nhận lại thông báo hoàn RF-825-1 không tạo thêm 270.000 đồng hoàn. Tương tự, phát lại lần xác nhận mua ban đầu không khôi phục quyền đã dùng của mã hoặc xóa lịch sử trả hàng.

### 8.6. Vì sao chọn thiết kế này?

1. **Nhận diện theo lần xác nhận, không theo giỏ:** cho phép tìm lại cùng kết quả khi mất phản hồi nhưng vẫn cho mua thêm có chủ ý.
2. **Giữ nội dung xác nhận bất biến:** cùng mã mà đổi số lượng trở thành tình huống không khớp có thể giải thích, thay vì đơn bị sửa lén.
3. **Đối chiếu từng hiệu ứng:** một mã đơn không che được hai lần giữ tồn hoặc hai lần thu. Hàng, mã và tiền đều có bằng chứng liên kết riêng.
4. **Tạo lần mua mới qua bước xác nhận mới:** không dùng khóa mới do ứng dụng tự cấp như bằng chứng thay cho sự đồng ý mua thêm của khách.
5. **Giữ tiền và quyền trả theo đúng đơn nguồn:** sản phẩm giống nhau giữa hai đơn không làm quyền hoàn hoặc ưu đãi chuyển từ đơn này sang đơn khác.

### 8.7. Bản bàn giao quyết định của ca

Đầu ra dưới đây nối hành vi quan sát được với kết quả và bằng chứng cần nghiệm thu. Các giá trị thuộc ca giả định trên, không phải giá hoặc chính sách chung của nền tảng.

| Đầu vào hoặc sự kiện | Kết quả phải trả hoặc ghi nhận | Bằng chứng kiểm chứng và tác động không được lặp |
| :--- | :--- | :--- |
| REQ-A, CONF-825-1/V7 đủ điều kiện | Chấp nhận O-825 với tổng 750.000 | Một đơn; giữ 2 A và 1 B trước xuất; một lượt NEW80; CHG-825 thu một lần |
| REQ-B và REQ-C khớp CONF-825-1/V7 | Tìm lại O-825; chỉ rõ đây là kết quả lần mua đã xác nhận | Số đơn, lượng giữ, lượt mã và tổng thu không tăng theo hai bản truyền thêm |
| T7 cùng CONF-825-1 nhưng ba áo | Xung đột nội dung; O-825 không đổi | Bản V7 vẫn hai áo; không có đơn hoặc quyền giữ mới do bản xung đột |
| CONF-825-2 sau khi U1 biết rõ đang mua thêm | Chấp nhận O-826 nếu đủ điều kiện, tổng 830.000 đã được xác nhận | NEW80 không áp dụng lại; khoản thu mới gắn nghĩa vụ của O-826, không ghi đè CHG-825 |
| Bản cũ CONF-825-1 đến sau khi có O-826 | Vẫn tìm lại O-825 | Không trỏ sang đơn mới nhất hoặc phát hành lần mua thứ ba |
| Trả một áo nguồn O-825, RF-825-1 thành công rồi nhận lại thông báo | Hoàn lũy kế đúng 270.000 cho O-825; thu ròng chung 1.310.000 | Liên kết đúng áo thực trả 270.000 và nguồn thu; không hoàn theo áo 300.000 của O-826, không hoàn lần hai |

Ba tiêu chí bàn giao có thể chạy trực tiếp từ bảng:

- **Cho trước** REQ-A đã tạo O-825 và CHG-825 thành công, **khi** REQ-B/REQ-C khớp đến đồng thời, **thì** kết quả của cả hai vẫn nối O-825; các sổ đơn, giữ, mã và thu đều giữ nguyên tác động đã chốt.
- **Cho trước** T7 mang ba áo dưới danh tính cũ, **khi** phát hiện khác V7, **thì** trả xung đột và hướng khách xem/sửa đúng đơn hoặc xác nhận mua mới; không coi phản hồi xung đột là đã chấp nhận ba áo.
- **Cho trước** RF-825-1 đã thành công 270.000, **khi** nhận lại cùng giao dịch và bản tạo đơn cũ, **thì** tổng hai đơn vẫn thu 1.580.000, hoàn 270.000, ròng 1.310.000 và không cấp lại NEW80.

## 9. Các trường hợp biên dễ bị phân loại sai

### 9.1. Hai ý định thật cùng tranh sản phẩm cuối

Cửa hàng chỉ còn một chiếc C dành cho bán. U1 xác nhận một lần mua và U2 cũng xác nhận một lần mua độc lập. Hai mã khác nhau là hợp lệ về danh tính, nhưng tổng lượng giữ hợp lệ vẫn không được vượt một.

Giả sử U1 giành quyền giữ theo quy tắc của ca, U2 không được chấp nhận vì thiếu hàng. Việc U2 bấm lại với cùng xác nhận không biến số tồn từ 0 thành 1. Nếu sau đó hàng được bổ sung, U2 cần đi qua chính sách thử một lần mua mới đã công bố, không để bản phát lại cũ tự tạo một cam kết khác mà họ chưa xem lại điều kiện.

Nếu khoản thu cho lần của U2 đến muộn, phải ghi nhận sự thật tiền và giải quyết theo luồng ngoại lệ. Không cướp quyền giữ hợp lệ của U1 để che lỗi tiền, không tự tạo một đơn mới chỉ vì đã thấy tiền, và không nói “không có đơn nên không có tiền” khi nguồn thu đã có bằng chứng.

### 9.2. Khách đổi thiết bị hoặc mất dữ liệu trình duyệt

Khách có thể không còn biết mã lần xác nhận khi đổi điện thoại. Đây là nhu cầu phục hồi kết quả, không tự động là một lần mua mới.

Luồng cần cho phép tìm đơn theo bằng chứng và quyền phù hợp. Có thể dùng lịch sử đơn đã xác thực hoặc cơ chế tra cứu được thiết kế cho khách vãng lai. Không đưa ra yêu cầu người dùng phải biết một chuỗi kỹ thuật mới được tránh mua trùng.

Nếu tìm được đơn cũ, chỉ rõ đơn đó trước khi mời mua thêm. Nếu chưa tìm được, nói rõ giới hạn của kết quả tra cứu; đừng khẳng định chắc chắn chưa có đơn chỉ vì một thiết bị không còn dữ liệu.

### 9.3. Khách chuyển tài khoản giữa chừng

Cùng một mã lần xác nhận nhưng người gọi hiện tại khác chủ thể trước đó có thể là lỗi phiên hoặc truy cập không hợp lệ. Không trả lại dữ liệu đơn cũ chỉ vì khóa trùng.

Cần xác minh chủ thể và quyền trong phạm vi đã định. Kết quả từ chối truy cập không nên tiết lộ đơn của người khác. Sau khi sửa phiên, hệ thống phải khôi phục đúng lần xác nhận hoặc bắt đầu lại theo luồng rõ ràng, không gán đơn cũ cho tài khoản mới.

### 9.4. “Đặt lại đơn đã hủy” là mua mới, không sống lại bản cũ

Một đơn đã hủy có thể đã trả quyền giữ hàng, giải phóng ưu đãi theo chính sách hoặc hoàn tiền. Gửi lại yêu cầu tạo đơn ban đầu không được tự đảo tất cả các tác động này.

Nếu khách chọn mua lại, tạo nội dung và lần xác nhận mới; kiểm tra giá, tồn và quyền mã hiện tại. Đơn mới có thể liên kết nguồn “mua lại từ O-825” để tiện tra cứu, nhưng quan hệ đó không biến hai cam kết thành một hoặc cấp lại ưu đãi trái chính sách.

### 9.5. Thay đổi trước chấp nhận và thay đổi sau chấp nhận

Trước khi chốt cam kết, khách có thể quay lại sửa giỏ rồi xác nhận nội dung mới. Phải quy định rõ lần xác nhận cũ đã được rút, đã bị từ chối hay còn đang xử lý. Nếu còn chưa rõ, việc tạo khóa mới không được âm thầm coi như đã hủy lần cũ.

Sau khi có đơn, sửa giỏ không sửa đơn đó. Nhu cầu thay đổi phải đi qua luồng sửa/hủy đơn được phép, hoặc một lần mua thêm được xác nhận. Nhập nhằng hai giai đoạn làm người dùng tưởng đã sửa đơn trong khi thực tế đặt thêm.

### 9.6. Quyền lợi có hạn mức theo khách không đi theo số bản truyền

Một mã chỉ được dùng một lần có thể cần phân biệt giữ quyền, dùng thành công, trả lại quyền khi không chấp nhận và xử lý khi đơn bị hủy. Bài không mặc định mọi hủy đơn đều trả lại mã.

Điểm cần bảo vệ là: cùng một lần mua gửi lại không trừ nhiều lượt; lần mua mới phải kiểm tra quyền còn lại; việc khôi phục quyền phải có căn cứ theo chính sách, không dựa vào việc khách đổi mã yêu cầu.

### 9.7. Không gom hai giao dịch tiền thật vì giống số tiền

Một lần mua mới hợp lệ có thể tạo thêm khoản thu cùng giá trị với đơn trước. Hai khoản thu thành công khác nhau cho hai nghĩa vụ hợp lệ không phải bản tin trùng chỉ vì cùng 750.000 đồng.

Theo chiều ngược lại, hai thông báo khác nhau về cùng một giao dịch thu không phải hai khoản tiền thật. Phải giữ tham chiếu nguồn và nghĩa vụ được trả, không dùng nội dung gần giống hoặc khác mã thông báo để quyết định cộng tiền.

## 10. Thời hạn nhận diện và phục hồi sau gián đoạn

### 10.1. Hết thời gian lưu nhanh không làm mất cam kết

Hệ thống có thể lưu kết quả của yêu cầu trong một cơ chế tra cứu nhanh có thời hạn. Nhưng đơn, quyền giữ tồn, lịch sử dùng mã và tiền đã thu có vòng đời riêng. Không thể lấy việc bản ghi tra cứu nhanh đã hết hạn làm bằng chứng rằng lần mua chưa xảy ra.

Khi xác định chính sách lưu, cần hỏi:

- Khách có thể quay lại tra kết quả sau bao lâu và bằng cách nào?
- Một bản gửi lại hợp lệ có thể xuất hiện sau thời gian khôi phục nào của ứng dụng hoặc hàng đợi?
- Bằng chứng nối lần xác nhận với đơn được giữ ở đâu sau khi lớp tra cứu nhanh hết hạn?
- Với kết quả chưa rõ còn mở, có được xóa khả năng đối chiếu không?
- Khi nhận một mã cũ không còn đủ bằng chứng để xử lý tự động, hệ thống từ chối an toàn hay chuyển ngoại lệ như thế nào?

Không có một số giờ chung đúng cho mọi mô hình. Thời hạn phải phù hợp vòng đời giao dịch, cách khôi phục và chính sách dữ liệu của hệ thống đang phân tích.

### 10.2. Phục hồi phải nối đúng công việc cũ

Một quy trình khôi phục có thể đọc kết quả đã ghi nhận, kiểm tra các tác động liên quan và tiếp tục phần còn thiếu. Nó không nên xóa dấu vết cũ rồi chạy lại như chưa từng có gì.

Ví dụ trong một luồng độc lập, đã có hồ sơ xử lý yêu cầu và quyền ưu đãi đang giữ, nhưng chưa nhận được kết quả giữ tồn từ kho. Hồ sơ này chưa đủ bằng chứng để tuyên bố đơn đã được chấp nhận. Bản gửi lại cần tìm đúng công việc và đối chiếu kết quả giữ, không yêu cầu kho giữ thêm lượng như một lần mua mới. Nếu chưa thể biết, kết quả phải là đang đối chiếu, có chủ thể xử lý và đường kết thúc, không treo vô thời hạn mà không ai chịu trách nhiệm.

### 10.3. Nhật ký tối thiểu phục vụ giải thích

| Nhóm bằng chứng | Nội dung cần trả lời được |
| :--- | :--- |
| Xác nhận | Ai xác nhận, phạm vi nào, nội dung hoặc phiên bản nào, lúc nào |
| Các lần truyền | Bản nào nối với xác nhận đó, nhận khi nào, xử lý ra sao |
| Kết quả đặt | Đã chấp nhận/từ chối/chưa rõ, đơn nào nếu có, bằng chứng quyết định |
| Hiệu ứng hàng | Lượng nào đã giữ, giải phóng hoặc xuất; tham chiếu đúng đơn/phần lượng |
| Hiệu ứng ưu đãi | Quyền nào đã giữ/dùng/trả; căn cứ chính sách và đơn nguồn |
| Hiệu ứng tiền | Nghĩa vụ, lần thử, giao dịch thành công, khoản đang chờ và ngoại lệ |
| Phục hồi | Ai hoặc cơ chế nào đối chiếu, kết luận nào, việc gì còn mở |

Không cần cho mọi người xem toàn bộ nhật ký. Nhân viên hỗ trợ cần thấy đủ để hướng khách, trong khi dữ liệu tiền và thông tin cá nhân cần giới hạn theo nhiệm vụ. Nhật ký phục vụ giải thích không phải lý do để ghi toàn bộ dữ liệu nhạy cảm của yêu cầu.

## 11. Tiêu chí nghiệm thu phải kiểm tra ý nghĩa và từng tác động

Các ca dưới đây dùng giả định đã nêu. Khi áp dụng cho sản phẩm thật, thay bằng cửa chấp nhận, trạng thái tiền và chính sách quyền lợi của sản phẩm đó.

### 11.1. Nhận diện cùng lần mua

1. **Cho trước** CONF-825-1 đã tạo O-825, **khi** nhận thêm bản khớp, **thì** kết quả vẫn tham chiếu O-825 và không có thêm đơn.
2. **Cho trước** phản hồi bị mất sau khi đơn được chấp nhận, **khi** khách bấm lại với cùng xác nhận, **thì** màn hình tìm lại được kết quả, không báo “đặt thất bại” chỉ từ lỗi mạng.
3. **Cho trước** hai bản khớp đến đồng thời, **khi** cả hai cạnh tranh xử lý, **thì** chỉ có một kết quả chấp nhận hiệu lực và cả hai nối được tới kết quả ấy hoặc trạng thái xử lý tạm thời có thể tra lại.
4. **Cho trước** cùng mã xác nhận nhưng số lượng khác, **khi** nhận bản sau, **thì** trả không khớp nội dung; đơn cũ và tác động cũ không đổi.

### 11.2. Bảo vệ hàng, ưu đãi và tiền

5. **Cho trước** O-825 đã giữ 2 A và 1 B, **khi** nhận hai bản phát lại, **thì** lượng giữ cho cùng phạm vi không tăng thành 4 A và 2 B hoặc cao hơn.
6. **Cho trước** NEW80 đã được dùng cho O-825, **khi** nhận lại cùng lần xác nhận, **thì** sổ quyền lợi vẫn chỉ ghi một lượt dùng hiệu lực.
7. **Cho trước** CHG-825 đã thành công, **khi** bản tạo đơn cũ được gửi lại, **thì** không khởi tạo thêm khoản thu cho cùng nghĩa vụ.
8. **Cho trước** kết quả PAY-1 còn chưa rõ, **khi** khách chọn thử lại, **thì** quy trình đối chiếu/tiếp tục cùng nghĩa vụ được áp dụng; không tự tạo đơn mua mới.
9. **Cho trước** hai thông báo khác nhau cùng chỉ tới CHG-825, **khi** ghi nhận cả hai, **thì** tổng thu vẫn 750.000 đồng.

### 11.3. Phân biệt mua thêm có chủ ý

10. **Cho trước** U1 đã biết O-825 và chọn mua thêm, **khi** xem điều kiện hiện tại rồi xác nhận CONF-825-2, **thì** có thể tạo O-826 nếu đủ điều kiện, dù hàng giống O-825.
11. **Cho trước** NEW80 đã hết quyền dùng của U1, **khi** tính đơn mua thêm trong ca, **thì** tổng hiện tại là 830.000 đồng và phải được U1 xác nhận trước chấp nhận.
12. **Cho trước** O-826 đã được tạo, **khi** bản cũ của CONF-825-1 đến, **thì** nó vẫn chỉ về O-825, không đổi sang đơn gần nhất.
13. **Cho trước** hai lần mua thật tranh chiếc C cuối, **khi** chốt giữ hàng, **thì** tổng quyền giữ hiệu lực không vượt một; mã khác nhau không bỏ qua kiểm tra tồn.

### 11.4. Phục hồi và quyền truy cập

14. **Cho trước** bản tra cứu nhanh hết hạn nhưng đơn cũ có bằng chứng, **khi** nhận lại mã cũ, **thì** không mặc định tạo đơn mới; dùng đường phục hồi hoặc kết quả không thể tự động xử lý đã đặc tả.
15. **Cho trước** người gọi không có quyền với lần xác nhận của U1, **khi** họ đưa ra mã đó, **thì** không lộ kết quả đơn, địa chỉ hoặc tiền của U1.
16. **Cho trước** một áo O-825 được trả đúng quyền, **khi** hoàn thành công và nhận thông báo lặp, **thì** tổng hoàn vẫn 270.000; O-826 không bị giảm quyền hoặc tiền do nhầm sản phẩm giống nhau.

Mỗi ca nên đối chiếu cả đầu ra cho khách lẫn sổ tác động liên quan. “Màn hình chỉ có một đơn” là bằng chứng chưa đủ cho ca chống tạo trùng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Mỗi cú bấm tạo một mã xác nhận mới | Một ý định có thể tạo nhiều đơn hợp lệ về hình thức | Giữ danh tính của lần xác nhận cho mọi lần hỏi lại; chỉ phát hành lần mới qua luồng xác nhận mua mới |
| So mã giỏ rồi chặn mọi đơn thứ hai | Chặn nhầm nhu cầu mua thêm thật | Phân biệt giỏ, nội dung đã chốt và lần xác nhận |
| Chỉ chặn yêu cầu giống trong một khoảng giây cố định | Bản đến muộn tạo trùng; hai lần mua thật gần nhau bị chặn | Dùng bằng chứng danh tính và nội dung, thời gian chỉ hỗ trợ cảnh báo |
| Chỉ vô hiệu hóa nút trên giao diện | Tải lại trang hoặc hai tab vẫn có thể tạo nhiều tác động | Nghiệm thu tại cửa chấp nhận và từng hiệu ứng phía sau |
| Cùng mã nhưng số lượng khác vẫn trả “thành công” | Khách tưởng mua 3 nhưng đơn chỉ có 2, hoặc đơn bị sửa ngoài ý muốn | Trả kết quả không khớp, giữ bản cũ và hướng tới luồng thay đổi rõ ràng |
| Lỗi mạng được hiển thị là đơn chắc chắn chưa tạo | Khách tự đặt thêm để rồi có hai nghĩa vụ | Phân biệt từ chối cuối cùng và kết quả chưa rõ; cung cấp đường tìm lại |
| Chỉ bảo vệ bảng đơn | Vẫn có thể giữ hàng, trừ điểm hoặc thu tiền hai lần | Đối chiếu tác động độc lập theo đơn và phạm vi lượng/tiền |
| “Thanh toán lại” gọi lại toàn bộ tạo đơn | Tạo thêm cam kết hàng khi chỉ cần trả tiền | Thanh toán đúng đơn và nghĩa vụ đã có; giữ ranh giới lần thử tiền |
| Hết thời hạn tra cứu là cho tạo lại | Đơn cũ còn hiệu lực nhưng đơn mới được mở từ bản cũ | Có chính sách phục hồi và xử lý mã cũ không đủ bằng chứng |
| “Mua lại” sao chép cả ưu đãi đã được chấp nhận | Cấp lại quyền mã/điểm dù đã hết hạn mức | Sao chép hàng để chuẩn bị; xét lại điều kiện rồi xin xác nhận mới |
| Cùng số tiền thì gộp hai khoản thu | Mất dấu hai lần mua thật hoặc giấu khoản thu dư | Nhận diện giao dịch nguồn và nghĩa vụ được thanh toán |
| Biết mã chống lặp là được xem đơn | Lộ thông tin cá nhân hoặc tiền của người khác | Kiểm tra quyền và phạm vi chủ thể độc lập với danh tính yêu cầu |

## Bài thực hành

Bốn bài dưới là các ca độc lập, từ nhận diện cơ bản đến thiết kế ngoại lệ. Không cộng số tiền hoặc số đơn giữa các bài.

### Bài 1. Ba bản truyền có phải ba lần mua?

Khách K xem bản giỏ G4 gồm 1 đèn giá 400.000 đồng, không giảm và phí giao 20.000 đồng. Lần xác nhận C1 được gửi qua bản R1. Cửa hàng đã tạo O1, giữ 1 đèn và thu thành công 420.000 đồng, nhưng phản hồi bị mất. Khách bấm lại tạo R2 với cùng C1 và nội dung; ứng dụng gửi thêm R3 cũng khớp. Đèn còn một chiếc khác dành cho bán sau khi O1 giữ thành công.

Yêu cầu:

1. Phân loại R1, R2, R3 theo số lần mua, số bản truyền và số đơn hiệu lực.
2. Nêu số lượng giữ và tiền thu đúng sau R3.
3. Giải thích vì sao còn hàng không phải lý do để R2 được tạo đơn mới.
4. Viết kết quả cho khách đang thấy màn hình lỗi sau R1.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

R1, R2, R3 là ba bản truyền cho một lần xác nhận C1. Có một đơn O1, giữ 1 đèn và thu 420.000 đồng. Việc còn hàng chỉ nói cửa hàng có khả năng đáp ứng một nhu cầu khác, không chứng minh khách đã xác nhận mua thêm.

R2 và R3 phải tìm lại hoặc nối về kết quả C1 đã có, không mở thêm quyền giữ hay khoản thu. Thông điệp có căn cứ là “Lần đặt này đã tạo đơn O1” kèm cách xem đơn. Không nói R1 thất bại vì lỗi hiển thị, cũng không gộp lỗi phản hồi với kết quả đặt hàng.

</details>

### Bài 2. Cùng mã đổi hàng và khóa mới do ứng dụng tự cấp

Lần xác nhận C2 gắn với 2 cốc giá 120.000 đồng/cốc, không giảm, phí giao 20.000; trạng thái còn đang đối chiếu, chưa có kết luận cuối. Có hai bản sau:

- R2-A giữ C2 nhưng đổi thành 3 cốc.
- R2-B dùng C3 do ứng dụng tự tạo sau lỗi mạng, giữ nội dung 2 cốc. Khách chỉ bấm nút ghi “Thử lại”, chưa thấy thông báo tạo thêm đơn.

Yêu cầu:

1. Quyết định cho từng bản: phát lại khớp, xung đột nội dung hay dấu hiệu mất danh tính ý định.
2. Có được nhận ngay C3 là một lần mua mới không? Nêu bằng chứng còn thiếu.
3. Nêu đầu ra và việc cần đối chiếu trước khi khách xác nhận một nội dung khác.
4. Nếu sau đó tìm thấy C2 đã tạo O2 và thu 260.000, kết quả cần bảo vệ là gì?

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

R2-A không khớp nội dung C2: 2 cốc và 3 cốc là cam kết khác. Phải giữ bản C2, trả không khớp và không tự sửa đơn hoặc tạo thêm đơn từ bản này.

R2-B cho thấy luồng thử lại đã làm mất danh tính ổn định. C3 mới không đủ chứng minh khách chủ động mua thêm, vì họ chỉ muốn phục hồi thao tác. Cần tìm lại kết quả C2 và các tác động hàng, quyền lợi, tiền; không thực thi C3 như một lần mua mới chỉ vì khóa khác.

Nếu tìm thấy O2, giữ một đơn 2 cốc, tiền hàng 240.000 cộng phí 20.000 bằng thu 260.000. Khách cần thấy O2 trước khi được mời sửa hoặc mua thêm. Muốn mua một nội dung mới phải có luồng xác nhận rõ và kiểm tra điều kiện hiện tại; không được giả định việc cấp C3 đã hoàn tất bước đó.

</details>

### Bài 3. Một đơn mới giống hàng nhưng khác quyền ưu đãi

Khách M đã mua O3 qua xác nhận C4: 2 hộp giá 250.000 đồng/hộp; mã W50 giảm 50.000 cho toàn đơn, chia đều 25.000 mỗi hộp; phí giao 30.000. Đã thu thành công. Mã chỉ dùng một lần cho M và trong ca này không được trả lại sau khi mua thành công.

Sau đó M đã xem O3, chọn mua thêm hai hộp, thấy lại giá hiện tại không đổi và phí 30.000, không được dùng W50. M xác nhận C5 và cửa hàng đủ hàng, tạo O4 và thu thành công. Sau khi giao, M trả một hộp của O3. Chính sách ca hoàn thực trả của hộp nguồn, không hoàn phí giao, không tính lại ưu đãi phần giữ. Cùng lúc một bản cũ C4 đến lại.

Yêu cầu:

1. Tính tổng O3 và O4, tổng tiền thu hai đơn.
2. Giải thích vì sao O4 không phải đơn trùng và C4 phát lại vẫn phải về O3.
3. Tính tiền hoàn và thu ròng của O3, rồi thu ròng chung sau hoàn.
4. Nêu quyền ưu đãi nào không được tự cấp lại.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

O3 có tiền hàng 500.000 − 50.000 = 450.000, cộng phí 30.000 bằng 480.000 đồng. O4 không có mã nên 500.000 + 30.000 = 530.000. Tổng thu thành công hai đơn là 1.010.000 đồng.

O4 có xác nhận mua thêm rõ C5 và nội dung hiện tại được M chấp nhận, nên là một cam kết mới. Bản cũ C4 không phụ thuộc việc O4 xuất hiện; liên kết bất biến của nó vẫn là O3. Không tạo thêm đơn, giữ hàng hoặc khoản thu cho C4.

Một hộp O3 thực trả 250.000 − 25.000 = 225.000. Hoàn đúng 225.000; thu ròng O3 là 480.000 − 225.000 = 255.000, gồm hộp còn giữ 225.000 và phí 30.000. Thu ròng chung là 1.010.000 − 225.000 = 785.000 đồng. W50 không được cấp lại do phát lại C4, tạo C5 hay trả một hộp nếu chính sách ca không cho phép.

</details>

### Bài 4. Hai lần mua thật và một khoản thu đến muộn

Chỉ có một máy X dành cho bán, giá 900.000 đồng, không giảm, phí giao 30.000. U và V có hai lần xác nhận độc lập CU và CV, đều thể hiện ý định mua thật. Quy tắc ca là chỉ chấp nhận đơn khi đã cấp được quyền giữ 1 X; bên không giữ được bị từ chối cuối cùng, không tự đặt chờ. U giữ được, có OU và thu thành công 930.000. V không giữ được, CV bị từ chối. Sau đó nguồn tiền xác nhận đã thu 930.000 cho lần của V do một luồng xử lý lỗi. V đồng thời bấm lại với CV; thông báo thu của V cũng được gửi lại một lần.

Chính sách ngoại lệ của ca: không tước quyền giữ của U; khoản thu không có đơn được chấp nhận phải được đối chiếu và hoàn đầy đủ sau khi xác minh nguồn, không thu phí. Tạo một nghĩa vụ hoàn 930.000 cho nguồn thu đó, không tạo quyền giao X. Chưa có kết quả hoàn tại lúc đánh giá.

Yêu cầu:

1. Có bao nhiêu ý định mua thật, bao nhiêu đơn được chấp nhận và bao nhiêu quyền giữ X?
2. Phân loại bản CV đến lại và khoản tiền của V; vì sao không được xử lý chúng bằng cùng một nhãn “trùng”?
3. Nêu tổng thu đã biết, tiền hoàn đang xử lý và tiền hoàn thành công tại thời điểm đánh giá.
4. Viết ba tiêu chí nghiệm thu cho giữ hàng, tiền đến muộn và bản tin lặp.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

Có hai ý định mua thật, nhưng chỉ một đơn OU được chấp nhận và một quyền giữ X cho U. Thiếu hàng chặn chấp nhận CV theo chính sách của ca. CV đến lại phải tìm lại kết quả từ chối, không mở đơn và không lấy quyền giữ từ U.

Khoản thu của V là sự thật tiền mới được xác minh dù không có đơn bán được chấp nhận. Không được bỏ nó như một bản tạo đơn trùng. Bản thông báo thu thứ hai chỉ lặp cùng nguồn giao dịch, nên không cộng khoản thu thêm lần nữa. Phải theo dõi ngoại lệ và một nghĩa vụ hoàn cho nguồn đó.

Tổng tiền đã thu ở hai nguồn là 930.000 + 930.000 = 1.860.000. Tiền cần hoàn đang xử lý là 930.000; hoàn thành công hiện tại bằng 0. Không báo khách đã nhận tiền hoặc giảm số thu thực tế ngay khi mới tạo nghĩa vụ hoàn. Khi sau này hoàn thành công đúng một lần, tổng thu ròng sẽ còn 930.000, tương ứng OU.

Ba tiêu chí có thể viết:

- Cho trước U đã giữ X và CV bị từ chối, khi CV được gửi lại, thì tổng giữ hiệu lực vẫn 1 cho OU và không có đơn mới cho CV.
- Cho trước khoản thu của V đã xác minh, khi xử lý ngoại lệ, thì tạo đúng một nghĩa vụ hoàn 930.000 gắn nguồn thu, không tạo quyền giao X.
- Cho trước đã ghi nhận giao dịch thu của V và nghĩa vụ hoàn của nó, khi nhận lại cùng giao dịch qua bản thông báo khác, thì tổng thu và số nghĩa vụ hoàn không tăng; kết quả hoàn chỉ đổi khi có bằng chứng tương ứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai bản có sản phẩm và số tiền giống hệt nhau vẫn có thể là hai lần mua thật?
2. Mã lần truyền khác với mã lần xác nhận ở điểm nào, và vì sao không dùng mã lần truyền để quyết định số đơn?
3. Một khóa mới do ứng dụng tự tạo sau lỗi mạng có đủ chứng minh khách đồng ý mua thêm không? Vì sao?
4. Gửi lại một lần xác nhận đã thành công sau khi đơn bị hủy có được tự tạo đơn thay thế không?
5. Vì sao chỉ kiểm tra màn hình có một đơn vẫn có thể bỏ sót lỗi chống lặp?
6. Khách chọn thanh toán lại khác chọn mua thêm ở nghĩa vụ nào? Cần làm gì nếu kết quả lần thử tiền trước chưa rõ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Nội dung kinh tế giống nhau không đồng nghĩa cùng ý định. Nếu khách biết rõ đang tạo thêm đơn, xem lại điều kiện hiện tại và xác nhận một lần mua mới hợp lệ thì hai cam kết độc lập được phép tồn tại; dùng độ giống của giỏ để gộp sẽ chặn sai nhu cầu thật.
2. Mã lần truyền nhận diện một lần gửi để truy vết; mã lần xác nhận nối các bản gửi với cam kết mà khách đã đồng ý. Một xác nhận có thể có nhiều lần truyền, nên đếm theo mã truyền sẽ nhân đơn ngoài ý muốn.
3. Không. Khóa mới có thể do thiết kế phục hồi sai, trong khi khách chỉ bấm “Thử lại”. Cần giữ hoặc tìm lại danh tính ý định cũ, rồi chỉ mở lần mua mới qua thông điệp và hành động xác nhận đúng nghĩa.
4. Không. Kết quả tạo ban đầu vẫn nối đơn cũ; hủy là một sự kiện sau đó và có thể đã giải phóng hàng, quyền lợi hoặc phát sinh hoàn. Mua lại cần xác nhận mới và kiểm tra điều kiện hiện tại, không đảo ngầm lịch sử cũ.
5. Vì các nhánh kho, ưu đãi và tiền có thể đã ghi tác động hai lần dù chỉ có một mã đơn. Phải đối chiếu lượng giữ, lượt mã/điểm, nghĩa vụ và giao dịch nguồn, không chỉ số dòng trên màn hình.
6. Thanh toán lại nhằm đáp ứng cùng nghĩa vụ của đơn đã có; mua thêm tạo cam kết và nghĩa vụ mới nếu được chấp nhận. Nếu lần thử trước chưa rõ, phải đối chiếu hoặc tiếp tục trong cùng luồng tiền có kiểm soát; không tạo đơn mới hay tự kết luận thất bại để thu thêm.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được danh tính lần xác nhận, lần truyền, đơn, lần thử tiền và giao dịch nguồn trong hồ sơ mẫu.
- [ ] Mọi bản gửi lại khớp giữ cùng chủ thể, phạm vi và nội dung bất biến; đổi chi tiết truyền tin không bị coi là mua mới.
- [ ] Cùng mã nhưng khác số lượng/phương thức làm thay đổi cam kết có kết quả xung đột rõ; đơn cũ không bị sửa hoặc thay ngầm.
- [ ] Phản hồi mất sau chấp nhận vẫn tìm lại đúng đơn, không hiển thị từ chối cuối cùng chỉ từ lỗi kết nối.
- [ ] Hai bản đến đồng thời cho cùng xác nhận không tạo thêm cam kết hiệu lực hoặc nhân công việc chưa rõ.
- [ ] Đối chiếu riêng số đơn, lượng giữ, lượt mã/điểm và giao dịch thu; một mã đơn không che tác động trùng ở sổ khác.
- [ ] Luồng mua thêm nói rõ tạo đơn khác, trình điều kiện hiện tại và có xác nhận mới; không sao chép quyền mã đã dùng.
- [ ] Hai ý định thật tranh sản phẩm cuối chỉ tạo tổng lượng giữ hợp lệ không vượt một trong ca tồn một.
- [ ] Thu đến muộn cho lần bị từ chối được ghi nhận và giải quyết một nghĩa vụ đúng nguồn; không tước hàng của bên giữ hợp lệ.
- [ ] Thanh toán lại không tạo đơn mua mới; kết quả tiền chưa rõ và thông báo lặp không làm thu hoặc hoàn thêm.
- [ ] Trả một phần dùng đúng dòng và phân bổ đơn nguồn; phát lại đơn cũ không thay quyền hoàn hoặc cấp lại ưu đãi.
- [ ] Hết lớp tra cứu nhanh có đường phục hồi an toàn, và biết mã xác nhận không thay thế quyền xem dữ liệu đơn.

## 12. Bản bàn giao cần chốt trước khi phát triển

Một đặc tả tốt không chỉ viết “API phải idempotent” hoặc “không cho đặt trùng”. Nó phải khiến đội giao diện, đơn hàng, kho, ưu đãi, thanh toán và hỗ trợ hiểu cùng một ranh giới.

Có thể chốt bằng sáu quyết định:

1. **Một lần mua là gì:** danh tính lần xác nhận được phát hành ở đâu, gắn với ai và nội dung nào, được giữ qua những lần truyền nào.
2. **Phát lại được trả gì:** đã chấp nhận thì tìm lại đơn nào; đang xử lý thì tra thế nào; từ chối cuối cùng khác chưa rõ ra sao; cùng mã khác nội dung trả kết quả gì.
3. **Mua thêm được xác nhận thế nào:** thông điệp nêu rõ đơn mới, kiểm tra lại giá/tồn/quyền lợi và không âm thầm đổi ý nghĩa của nút thử lại.
4. **Từng hiệu ứng được bảo vệ thế nào:** ngoài số đơn còn có lượng giữ, lượt mã/điểm, nghĩa vụ thu, giao dịch thu và thông báo liên quan.
5. **Mất dấu hoặc gián đoạn được phục hồi thế nào:** bằng chứng cần tìm, người chịu trách nhiệm, trạng thái chờ và điều kiện kết thúc, kể cả tiền đến sau từ chối.
6. **Kiểm chứng bằng ca nào:** bấm hai lần, mạng gửi lại, hai tab, cùng mã khác dữ liệu, mua thêm giống giỏ, hàng cuối, kết quả tiền chưa rõ, hết thời hạn nhận diện và trả một phần đúng đơn nguồn.

Khách bấm lại và mạng gửi lại khác nhau về nguồn phát sinh thao tác, nhưng có thể cùng thuộc một lần xác nhận. Khách mua thêm khác ở một cam kết được xác nhận mới, không nhất thiết khác mặt hàng. Giữ đúng phân biệt này giúp hệ thống vừa không bán trùng ngoài ý muốn, vừa không ngăn nhu cầu mua thật, đồng thời bảo toàn hàng, tiền và quyền lợi sau mọi lần gửi lại.

## Tài liệu tham khảo

1. [Amazon Builders’ Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/): Tra cách biểu đạt ý định bằng danh tính yêu cầu, phân biệt hai thao tác giống tham số và xử lý bản đến muộn; không dùng ví dụ hạ tầng làm chính sách bán hàng.
2. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra ràng buộc khóa, tham số và hợp đồng phát lại theo phiên bản API; thời hạn hoặc cách trả phản hồi của nhà cung cấp không thay thế vòng đời lần xác nhận mua của cửa hàng.
3. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds): Tra liên kết hoàn với khoản thu gốc, hoàn từng phần và phân biệt kết quả chờ/thành công/thất bại; quyền hoàn theo phân bổ và chính sách ưu đãi trong bài vẫn là giả định ca.
