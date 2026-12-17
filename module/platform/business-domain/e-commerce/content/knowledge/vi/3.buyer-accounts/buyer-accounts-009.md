# Xử lý thay đổi thông tin tài khoản sau khi đơn đã phát sinh

> Trọng tâm là xác định thông tin nào khách đang sửa cho những lần tương tác tiếp theo và cam kết nào đã thuộc về từng đơn đã chốt. Nguyên tắc cốt lõi: sửa hồ sơ tài khoản không tự sửa người mua của giao dịch cũ, nơi giao đã cam kết, giá và ưu đãi của dòng hàng, lượng đang giữ hoặc đích hoàn tiền.

## Mục tiêu học tập

- Phân biệt hồ sơ hiện tại, dấu thông tin đã chốt trong đơn, quan hệ được quyền xem đơn và thông tin liên hệ để thực hiện tác vụ đang mở.
- Lập quy tắc tác động của việc đổi tên, email, số điện thoại, địa chỉ mặc định và thuộc tính hưởng ưu đãi lên giao dịch đã phát sinh.
- Đặc tả một yêu cầu thay đổi sau đặt hàng có phạm vi, điều kiện chấp nhận, bằng chứng và kết quả riêng thay vì cập nhật hàng loạt mọi đơn từ hồ sơ mới.
- Kiểm chứng rằng thay đổi tài khoản và yêu cầu gửi lại không gây giữ tồn, thu tiền hoặc hoàn tiền trùng, kể cả khi đơn giao hoặc trả một phần.
- Xây dựng tiêu chí nghiệm thu cho thay đổi trong lúc có khoản tiền chưa rõ, yêu cầu hoàn đang xử lý hoặc xung đột giữa hai phiên truy cập.

## 1. Thay đổi hồ sơ và thay đổi giao dịch là hai quyết định khác nhau

Một khách vừa đặt đơn có thể sửa tên hiển thị, đổi email, đổi số điện thoại hay chọn địa chỉ mặc định mới. Động tác nhìn giống nhau trên màn hình “Tài khoản”, nhưng các tác động nghiệp vụ không giống nhau. Email đăng nhập là một quan hệ truy cập; email nhận thông báo là một kênh liên hệ; email ghi nhận khi đặt đơn là một dấu thông tin lịch sử. Chúng có thể cùng giá trị tại lúc đặt nhưng không vì thế trở thành một trường duy nhất.

Ví dụ, khách chuyển nhà sau khi đã mua:

- Sổ địa chỉ cần phản ánh nơi ở mới để gợi ý cho lần mua sau.
- Kiện đã bàn giao vận chuyển vẫn đi theo địa chỉ của yêu cầu giao đang có hiệu lực.
- Một đơn chưa bàn giao có thể đủ điều kiện xin đổi nơi nhận, nhưng phải qua quy tắc sửa đơn riêng.
- Đơn đã nhận và đang trả một phần cần giữ đúng lịch sử nơi giao, người nhận và căn cứ hoàn, không thay lịch sử thành địa chỉ vừa cập nhật.

Điểm BA phải chốt là **thay đổi có hiệu lực cho đối tượng nào, từ mốc nào và bằng quyết định nào**. Không dùng câu “đồng bộ thông tin khách hàng” để bỏ qua ba câu hỏi đó.

Bài học chỉ phân tích nghiệp vụ thương mại điện tử. Các tên, mã, số tiền và chính sách dưới đây là giả định phục vụ học tập, không phải quy định mặc định của mọi cửa hàng hay căn cứ pháp lý. Quy trình đổi chủ tài khoản, gộp tài khoản, sửa chứng từ hoặc xử lý tranh chấp danh tính phải được xác định riêng; không suy quyền thực hiện những việc đó từ quyền sửa hồ sơ thông thường.

## 2. Tách các lớp thông tin trước khi lập quy tắc cập nhật

### 2.1. Hồ sơ hiện tại không phải lịch sử của mọi đơn

| Lớp thông tin | Trả lời câu hỏi nào? | Cách dùng khi tài khoản thay đổi |
|---|---|---|
| Định danh tài khoản ổn định | Ai đang sở hữu hồ sơ và quan hệ truy cập được công nhận? | Không thay bằng email mới như thể tạo ra người mua khác; không chuyển đơn chỉ vì hai hồ sơ cùng giá trị liên hệ |
| Hồ sơ hiện tại | Khách muốn dùng tên, liên hệ và tùy chọn nào hiện nay? | Cập nhật theo phạm vi đã công bố, phục vụ lần mua và tương tác tiếp theo |
| Dấu thông tin lúc chốt đơn | Khách đã xác nhận thông tin và điều kiện nào cho giao dịch này? | Bảo toàn để giải thích cam kết, giá, phí, người nhận và xử lý hậu mãi |
| Yêu cầu thực hiện còn hiệu lực | Kho hoặc vận chuyển đang được yêu cầu giao phần hàng nào tới đâu? | Chỉ đổi bằng yêu cầu sửa đã được chấp nhận cho đúng phần đơn |
| Tuyến liên hệ cho tác vụ đang mở | Kênh nào đủ điều kiện nhận loại thông báo này tại thời điểm gửi? | Đánh giá quyền, trạng thái xác minh và chính sách liên hệ; không mặc định dùng mọi giá trị mới nhập |
| Dấu vết thay đổi | Ai đề nghị gì, được chấp nhận khi nào và tác động tới phạm vi nào? | Gắn với yêu cầu thay đổi, không xóa dấu cũ để che lịch sử |

Tài khoản `A17` có thể đổi email nhiều lần nhưng quan hệ tới đơn `O17` không vì thế được tạo lại sau mỗi lần đổi. Ngược lại, một người khác sử dụng lại số điện thoại cũ không tự có quyền thấy hoặc nhận tiền từ `O17`.

### 2.2. Đơn, dòng hàng và khoản tiền có phạm vi riêng

Thông tin trong đơn không chỉ phục vụ trang “Lịch sử mua”. Nó còn là căn cứ để thực hiện nghĩa vụ:

- Dòng hàng ghi biến thể, số lượng, giá và phân bổ ưu đãi đã chốt.
- Nhóm giao ghi phần lượng, nơi nhận, người nhận và điều kiện giao đang có hiệu lực.
- Khoản thu ghi giao dịch gốc, trạng thái và số tiền đã xác nhận.
- Yêu cầu trả ghi phần lượng được xét, đã dành cho xử lý hoặc đã nhận trả.
- Khoản hoàn ghi nghĩa vụ được duyệt, giao dịch thu liên quan và kết quả thực hiện.

Vì vậy, việc đổi email trong hồ sơ không được lan thành “tạo đơn mới cho email mới”. Việc đổi tên không tạo lại các dòng, việc đổi hạng thành viên không tự tính lại ưu đãi của đơn đã chốt, và việc đổi phương thức thanh toán ưa thích không đổi giao dịch nhận lại tiền của một khoản hoàn cũ.

### 2.3. Cùng một giá trị nhưng khác ý nghĩa vẫn phải phân biệt

Giả sử số điện thoại `P1` đồng thời là thông tin đăng nhập, liên hệ giao hàng và kênh nhận thông báo. Khi khách sửa thành `P2`, cần hỏi riêng:

1. Quyền truy cập bằng `P2` đã được xác minh và có hiệu lực chưa?
2. Khách có yêu cầu thay liên hệ nhận kiện của một đơn cụ thể không?
3. Những loại thông báo nào được chuyển sang `P2`, và từ thời điểm nào?
4. Thông báo đã gửi tới `P1` có cần sửa lại hay chỉ lưu bằng chứng đã gửi?
5. Tác vụ đang chờ gửi sẽ được đánh giá theo chính sách nào?

Không trả lời cả năm câu bằng một phép cập nhật trường. Một khách có thể chỉ muốn đổi số đăng nhập nhưng vẫn yêu cầu người thân ở số `P1` nhận kiện. Cũng có trường hợp `P2` mới nhập chưa đủ căn cứ để nhận nội dung nhạy cảm của giao dịch cũ.

## 3. Lập ma trận tác động cho từng loại thông tin

### 3.1. Quy tắc mặc định cần rõ, ngoại lệ phải có yêu cầu riêng

Trong bảng dưới, “không tự đổi” không có nghĩa là cửa hàng cấm mọi sửa đổi. Nó có nghĩa là **không lấy thao tác sửa hồ sơ làm bằng chứng đủ để thay giao dịch đã phát sinh**.

| Thay đổi khách thực hiện | Tác động phù hợp của thao tác hồ sơ | Không được tự suy ra cho đơn đã có | Nhánh cần tách nếu khách muốn đổi giao dịch |
|---|---|---|---|
| Sửa tên hiển thị | Tên hiện tại trên khu vực tài khoản thay đổi | Người mua ghi nhận lúc đặt đã đổi, hoặc người nhận trên kiện đã đổi | Xác định trường cần đính chính, bằng chứng và đối tượng được phép sửa |
| Đổi email | Địa chỉ mới có thể ở trạng thái chờ hoặc đã xác minh theo chính sách | Chuyển quyền sở hữu các đơn trùng email sang tài khoản khác | Yêu cầu liên kết hoặc chuyển quyền nếu có phải đi theo quy trình chuyên biệt |
| Đổi số điện thoại | Cập nhật kênh hồ sơ sau khi đủ điều kiện | Kho, hãng vận chuyển và mọi hồ sơ hậu mãi đã dùng số mới | Yêu cầu sửa liên hệ thực hiện của đúng phần giao hoặc tác vụ |
| Sửa địa chỉ đã lưu | Phiên bản sổ địa chỉ mới phục vụ lần chọn sau | Những đơn tham chiếu địa chỉ cũ bị sửa theo | Yêu cầu đổi nơi giao với kiểm tra phí, vùng phục vụ, nguồn hàng và mốc bàn giao |
| Đổi địa chỉ mặc định | Thay gợi ý cho lần mua mới | Giỏ đang chốt hoặc đơn đang giao âm thầm đổi nơi nhận | Xác nhận lại lựa chọn ở phiên hiện tại; sau chốt dùng quy trình sửa đơn |
| Thay hạng hoặc điều kiện thành viên | Cập nhật căn cứ đánh giá cho giao dịch mới hoặc cho phần chưa chốt theo chính sách | Đơn cũ được giảm thêm, bị thu hồi giảm hoặc thay quyền hoàn không có căn cứ | Điều chỉnh đơn có lý do và quy tắc đã công bố, không sửa bằng hồ sơ hiện tại |
| Đổi phương thức trả tiền ưa thích | Đề xuất lựa chọn cho lần thanh toán tiếp theo | Khoản đã thu được chuyển sang phương thức mới hoặc khoản hoàn được chuyển đích | Xử lý thay phương thức của giao dịch cụ thể theo trạng thái tiền và thẩm quyền |
| Thay tùy chọn nhận tin | Áp dụng cho nhóm thông tin được lựa chọn trong phạm vi chính sách | Dừng mọi thông tin thực hiện đơn, hoặc coi khách đã biết một thay đổi chưa được thông báo | Phân biệt thông tin thực hiện giao dịch với nhóm tin tùy chọn và giữ bằng chứng thích hợp |

Câu “thông tin được áp dụng cho tất cả đơn đang mở” quá rộng. Một tài khoản có thể có đơn chưa thanh toán, đơn đã đóng kiện, đơn đang giao và hồ sơ trả hàng. Cùng một thay đổi số điện thoại có thể được áp dụng cho liên hệ chăm sóc của hồ sơ trả, bị từ chối trên kiện đã giao và đang chờ cập nhật có xác nhận từ bên thực hiện ở kiện chưa giao. Những kết quả này phải hiển thị riêng.

### 3.2. Không dùng email hoặc số điện thoại làm phép chuyển quyền hàng loạt

Cần phân biệt:

- **Đổi giá trị liên hệ của cùng tài khoản:** vẫn là cùng quan hệ tài khoản đã được xác lập, với quy tắc xác minh thay đổi.
- **Liên kết một đơn vãng lai:** cần chứng minh quyền với giao dịch cụ thể; không chỉ tìm đơn có email khớp.
- **Gộp hai tài khoản:** có tác động tới quyền xem, giỏ, ưu đãi và lịch sử; không phải một sửa đổi email thông thường.
- **Chuyển quyền quản lý đơn:** nếu cửa hàng hỗ trợ, phải nêu rõ ai được chuyển, phần nào được chuyển và quyền gì không đi kèm.

Ví dụ, khách sửa email `E1` thành `E2`, trong khi `E2` đã thuộc hồ sơ khác. Kết quả cần là một nhánh xung đột theo chính sách tài khoản. Không được tự gộp hai lịch sử để “giúp khách đỡ mất đơn”. Cũng không trả chi tiết đơn của hồ sơ kia trong thông báo lỗi.

### 3.3. Thuộc tính ưu đãi có thời điểm hiệu lực

Một mã chỉ dành cho thành viên mới cần có phạm vi kiểm tra được chốt: theo tài khoản, chủ thể được công nhận hay phạm vi giao dịch khác đã công bố. Đổi email, số điện thoại hoặc tên không tự tạo lại quyền “khách mới”.

Ngược lại, một ưu đãi đã được chấp nhận trong giá của dòng đơn không tự mất vì hồ sơ hiện tại không còn thỏa điều kiện. Muốn điều chỉnh phải có quy tắc nghiệp vụ hợp lệ của giao dịch đó, không đọc hồ sơ hiện tại rồi viết lại giá lịch sử.

Khi trả một phần, căn cứ tính hoàn là phần tiền khách thực trả và các thành phần được phép hoàn theo chính sách đã chốt. Nếu ưu đãi cũ đã phân bổ 30.000 đồng cho mỗi chiếc bình, việc tài khoản vừa lên hạng không cho phép lấy mức giảm mới để tính lại chiếc bình đã mua.

## 4. Thiết kế yêu cầu thay đổi sau đặt hàng theo phạm vi và kết quả

### 4.1. Phân loại yêu cầu trước khi áp dụng

Một yêu cầu phải có ít nhất các ý nghĩa nghiệp vụ sau, không bắt buộc triển khai thành đúng một bảng dữ liệu:

| Nội dung cần xác định | Ví dụ |
|---|---|
| Chủ thể yêu cầu và căn cứ quyền | Tài khoản A17 đang có quyền yêu cầu sửa liên hệ của O17 |
| Đối tượng và phần bị ảnh hưởng | Hồ sơ A17; hoặc phần giao G17B của dòng L2; không ghi chung “khách hàng” |
| Giá trị hoặc lựa chọn đề nghị | Email E2; địa chỉ D2; người nhận mới cho phần lượng chưa giao |
| Thông tin/phiên bản làm căn cứ | Hồ sơ phiên bản 8; đơn phiên bản 3; kiện chưa được bàn giao tại lần kiểm tra |
| Điều kiện chấp nhận | Đủ quyền, thông tin mới hợp lệ, chưa vượt điểm dừng, khách chấp nhận phí mới nếu có |
| Tác động đi kèm | Tính lại đề nghị phí, cần xác nhận người thực hiện, không thay giá hàng đã chốt nếu chính sách không yêu cầu |
| Mã nhận diện yêu cầu | Liên kết lần gửi lại cùng nội dung với kết quả gốc |
| Kết quả và hiệu lực | Chỉ hồ sơ đã đổi; liên hệ kiện đang chờ; hoặc thay đổi giao đã chấp nhận có mốc hiệu lực |

Mã nhận diện chỉ giúp không làm lặp cùng yêu cầu. Nó không thay thế kiểm tra quyền và phiên bản. Cùng mã nhưng nội dung khác phải thành xung đột; khác mã nhưng cùng tác động đã hoàn tất cũng cần đối chiếu trạng thái thực tế để không lặp việc thu bổ sung hay tạo hoàn mới.

### 4.2. Đừng báo thành công toàn bộ khi mới sửa được một phần

Có thể tách kết quả dễ hiểu thành:

- **Đã lưu hồ sơ:** giá trị mới đã có hiệu lực cho phạm vi hồ sơ được xác định.
- **Đang xác minh liên hệ mới:** chưa đủ điều kiện sử dụng kênh đó theo chính sách.
- **Yêu cầu sửa đơn đang xét:** chưa có cam kết nơi giao hoặc liên hệ thực hiện đã đổi.
- **Đã chấp nhận sửa phần đơn:** ghi rõ phần nào, điều kiện mới và từ mốc nào.
- **Không áp dụng được:** nêu phạm vi và lý do nghiệp vụ, không che việc hồ sơ vẫn có thể đã lưu.

Không gộp “đã tiếp nhận đề nghị đổi nơi nhận” thành “đã đổi nơi nhận” khi kiện còn phải chờ bên thực hiện xác nhận. Nếu địa chỉ hồ sơ đã sửa nhưng yêu cầu đổi kiện bị từ chối, màn hình cần nói được cả hai kết quả thay vì hoàn tác hồ sơ một cách mù quáng hoặc giả vờ kiện đã đổi theo.

### 4.3. Thứ tự ra quyết định mẫu

```mermaid
flowchart TD
    A["Khách gửi yêu cầu thay đổi"] --> B["Kiểm tra quyền và phạm vi cụ thể"]
    B --> C{"Chỉ sửa hồ sơ hiện tại?"}
    C -->|Có| D["Xác minh giá trị mới theo loại thông tin"]
    D --> E["Lưu phiên bản hồ sơ và hiệu lực riêng"]
    E --> F["Thông báo đơn cũ không tự thay đổi"]
    C -->|Không| G["Đọc trạng thái phần đơn và tiền liên quan"]
    G --> H{"Còn được sửa theo chính sách?"}
    H -->|Không| I["Trả kết quả không áp dụng và hướng xử lý"]
    H -->|Có| J["Lập đề nghị mới với tác động hàng và tiền"]
    J --> K["Khách xác nhận điều kiện thay đổi"]
    K --> L["Chấp nhận đúng phần đơn và theo dõi thực hiện"]
    L --> M["Ghi kết quả cùng giao dịch gốc, không lặp tác động"]
```

Sơ đồ thể hiện quyết định nghiệp vụ, không quy định mọi hệ thống phải cập nhật cùng một thời điểm hay cùng một giao dịch kỹ thuật. Khi hành động gồm nhiều hệ thống, phải có trạng thái đang xử lý và đầu mối theo dõi; không coi một hệ thống đã nhận lệnh là toàn bộ tác động đã hoàn thành.

### 4.4. Xung đột giữa hai phiên phải dựa vào đối tượng đang sửa

Khách mở hai tab cùng hồ sơ phiên bản 8. Tab A đổi số liên hệ thành P2; tab B còn bản cũ và đổi tên. Nếu hệ thống nhận toàn bộ hồ sơ cũ từ tab B rồi ghi đè, số P2 có thể bị mất mà khách không biết.

Quy tắc phải nêu cách phát hiện và xử lý xung đột: chẳng hạn kiểm tra phiên bản và yêu cầu tải lại, hoặc chấp nhận trường không xung đột theo một cơ chế được đặc tả rõ. Không tự chọn chính sách kỹ thuật trong tài liệu yêu cầu bằng một câu “dữ liệu mới nhất thắng”.

Phiên bản hồ sơ và phiên bản đơn là hai căn cứ riêng. Hồ sơ đã lên phiên bản 9 không làm đề nghị sửa đơn phiên bản 3 trở thành hợp lệ nếu kiện vừa được bàn giao ở phiên bản đơn mới hơn. Trước khi chấp nhận tác động khó đảo, phải kiểm tra lại trạng thái của đúng phần giao dịch.

## 5. Giữ nhất quán hàng, tiền và thông báo khi thông tin đổi

### 5.1. Giữ hàng không chuyển theo email

Giữ chỗ gắn với ý định mua hoặc dòng đơn và nguồn hàng được xác định, không gắn đơn giản với một chuỗi email. Khi A17 đổi liên hệ trong lúc đã giữ chiếc cuối:

- Không tạo một giữ chỗ mới cho “khách mang email mới”.
- Không nhả giữ cũ chỉ vì email đã thay đổi.
- Không dành lại cùng chiếc cho yêu cầu gửi lại của chính khách rồi tăng tổng giữ lên hai.
- Không hủy cam kết của người đang giữ hợp lệ để chuyển chiếc cho một hồ sơ khác trùng thông tin.

Nếu tài khoản bị hạn chế do sự cố truy cập, trạng thái đó có thể chặn một số thao tác rủi ro theo chính sách. Nó không tự chứng minh đơn đã bị hủy hoặc tiền đã được hoàn. Phải xử lý nghĩa vụ hàng và tiền của đơn bằng quyết định có căn cứ, tách khỏi việc khách tạm không dùng được một kênh truy cập.

### 5.2. Khoản thu và hoàn tiếp tục theo giao dịch gốc

Đổi phương thức thanh toán ưa thích không thực hiện việc chuyển khoản tiền đã thu. Đổi email không làm mã khoản thu trở thành mã mới. Đổi tài khoản ngân hàng do khách nhập cũng không tự có hiệu lực làm đích hoàn cho một giao dịch cũ; nếu có ngoại lệ hoàn khác phương thức, đó phải là quy trình riêng với quyền, chứng cứ và kết quả cụ thể.

Khi hoàn một phần đang xử lý, cần tách:

1. **Quyền được hoàn:** phần tiền được chấp nhận theo căn cứ của đơn.
2. **Khoản đã dành cho xử lý:** nghĩa vụ đang được thực hiện, chưa được coi là tiền khách đã nhận.
3. **Khoản hoàn đã xác nhận thành công:** bằng chứng tiền đã thực hiện theo trạng thái có ý nghĩa của phương thức.
4. **Phần còn có thể hoàn:** tính cả lượng và tiền đang xử lý để không duyệt chồng cùng nghĩa vụ.

Khách đổi số điện thoại rồi gửi một yêu cầu hoàn mới không tạo lại quyền trả chính chiếc đã dành cho yêu cầu trước. Nếu lần hoàn đang chờ kết quả, phải theo dõi cùng giao dịch thay vì “hoàn lại vào thông tin mới cho chắc”.

### 5.3. Địa chỉ mới có thể kéo theo thay đổi thương mại, nhưng phải được khách chấp nhận

Một nơi giao khác có thể làm thay đổi vùng phục vụ, kho đáp ứng, phí giao, miễn phí giao hoặc điều kiện thu hộ. Vì vậy, nếu cửa hàng cho đổi nơi nhận sau đặt, cần chỉ rõ:

- Phần lượng nào chưa vượt mốc cho phép sửa.
- Điều kiện hàng và ưu đãi nào được giữ nguyên, điều kiện nào cần đánh giá lại.
- Phí mới là một đề nghị hay đã trở thành khoản phải thu hợp lệ.
- Khách đã xác nhận chênh lệch chưa; thu bổ sung đã có kết quả chưa.
- Khi sửa thất bại thì nơi giao và phân bổ hàng nào vẫn có hiệu lực.

Không được tự thu thêm chỉ vì địa chỉ mặc định mới có phí cao hơn. Cũng không được tự nhả toàn bộ hàng cũ trước khi biết phần thay đổi có được chấp nhận và đáp ứng theo chính sách; việc hoàn tác khi không đủ điều kiện phải được mô tả rõ.

### 5.4. Kênh nhận tin thay đổi không làm nghiệp vụ thay đổi

Một thông báo đã xếp hàng chờ gửi cần được đánh giá theo quy tắc có hiệu lực cho loại tin và tác vụ, không chỉ lấy email gần nhất trong hồ sơ. Có thể cần kiểm tra lại quyền nhận thông tin tại lúc gửi, nhất là khi liên hệ mới chưa xác minh hoặc quyền truy cập đã bị thu hồi.

Cần tách hai việc chống lặp:

- Gửi lại thông báo không lặp giao dịch thu, giao, trả hay hoàn.
- Thay tuyến gửi không tự biến một sự kiện cũ thành sự kiện nghiệp vụ mới.

Nếu cửa hàng quyết định gửi lại một thông báo vì khách đã đổi kênh hợp lệ, bản gửi lại phải nối tới cùng kết quả gốc. Không viết “đã hoàn tiền” chỉ vì hệ thống gửi tin thành công; trạng thái hoàn phải có bằng chứng riêng. Nội dung gửi tới kênh không còn phù hợp cũng không được sửa chữa bằng cách gửi kèm toàn bộ dữ liệu đơn sang mọi liên hệ cũ và mới.

## 6. Ví dụ hoàn chỉnh: đổi hồ sơ khi đơn đang thực hiện rồi trả một phần

### 6.1. Dữ kiện và chính sách giả định

Cửa hàng Mộc có tài khoản A17 của An. Tại lúc đặt O17, hồ sơ phiên bản 8 có tên hiển thị N1, email E1 và địa chỉ mặc định D1. Người nhận kiện của đơn là Mai, liên hệ P1 tại D1. Email và điện thoại trong ví dụ chỉ là mã dữ liệu, không phải thông tin thật.

| Dòng | Mặt hàng | Số lượng | Đơn giá | Thành tiền trước giảm |
|---|---|---:|---:|---:|
| L1 | Bình xanh đúng biến thể | 2 | 300.000 đồng | 600.000 đồng |
| L2 | Túi vải đúng biến thể | 1 | 400.000 đồng | 400.000 đồng |
| **Tổng tiền hàng** | | **3** | | **1.000.000 đồng** |

Các chính sách được chốt cho ca này:

- Giảm 10% tiền hàng cho hai dòng, phân bổ theo giá trị trước giảm; không giảm phí giao.
- Giảm L1 là 60.000 đồng, tương đương 30.000 đồng mỗi bình; giảm L2 là 40.000 đồng.
- Phí giao tới D1 là 30.000 đồng. Không có thuế hoặc khoản phải cộng thêm trong ví dụ.
- Giá đã chốt không tính lại khi hồ sơ lên hạng. Trả một phần không thu hồi ưu đãi của hàng giữ lại.
- Nếu đã giao xong, ca trả một bình đủ điều kiện được hoàn đúng tiền hàng thực trả, không hoàn phí giao.
- Sửa hồ sơ không tự sửa đơn. Đổi nơi nhận của đơn chỉ được xét trước bàn giao và cần yêu cầu riêng.
- Kho đã giữ 2 bình và 1 túi cho O17. Trong nguồn đang dùng, chiếc túi này là chiếc khả dụng cuối cùng.

Bản tiền được chấp nhận:

| Thành phần | Trước giảm | Giảm | Khách phải trả |
|---|---:|---:|---:|
| L1: 2 bình | 600.000 | 60.000 | 540.000 |
| L2: 1 túi | 400.000 | 40.000 | 360.000 |
| Phí giao D1 | 30.000 | 0 | 30.000 |
| **Tổng** | **1.030.000** | **100.000** | **930.000 đồng** |

### 6.2. Nhật ký đầu-cuối của luồng chính

| Mốc | Bằng chứng hoặc yêu cầu | Kết quả đúng và điều không được suy ra |
|---|---|---|
| E1 | An xác nhận O17 theo bản tiền trên; giữ hàng thành công | L1 giữ 2 bình, L2 giữ chiếc túi cuối; giá và người nhận của đơn có dấu thông tin riêng |
| E2 | Khoản thu T17 được xác nhận thành công 930.000 đồng | Đã thu đúng một lần; chưa chứng minh đã giao |
| E3 | A17 đề nghị sửa tên N2, email E2 và mặc định D2 | Mới là yêu cầu hồ sơ; không thay Mai/P1/D1 trên phần giao của O17 |
| E4 | Tên và mặc định D2 được lưu, E2 còn chờ xác minh | Hồ sơ có kết quả từng phần rõ; E2 chưa tự thành kênh hợp lệ nhận mọi nội dung đơn |
| E5 | E2 được xác minh và việc thay liên hệ đủ điều kiện theo chính sách | Từ mốc này áp tuyến liên hệ đã được chấp nhận cho phạm vi tương ứng; không tạo đơn hoặc khoản thu mới |
| E6 | A17 được ghi nhận hạng thành viên mới cho lần mua sau | O17 vẫn có giá dòng 540.000/360.000 và phí 30.000; không cấp lại lượt ưu đãi của đơn |
| E7 | Khách chỉ sửa hồ sơ, không gửi yêu cầu đổi nơi giao của O17 | Kho thực hiện O17 tới Mai/P1/D1; mặc định D2 chỉ là gợi ý cho lần chọn tiếp theo |
| E8 | Có bằng chứng khách nhận đủ 2 bình và 1 túi theo cam kết | Cả ba phần lượng đã giao; việc đổi tên hồ sơ không xóa dấu người nhận thực tế |
| E9 | Khách được quyền yêu cầu và được chấp nhận trả 1 bình; mở R17 | Dành đúng 1/2 bình của L1 cho xử lý, tính quyền hoàn 270.000; không đụng L2 |
| E10 | R17 khởi tạo hoàn 270.000 từ giao dịch T17, chưa có kết quả cuối | Thể hiện đang hoàn, tính khoản đang xử lý khi xét yêu cầu khác; không coi tiền đã về chỉ vì gửi thông báo tới E2 |
| E11 | Có xác nhận hoàn 270.000 thành công; sự kiện được gửi lại | Ghi kết quả một lần, không tạo khoản hoàn mới; tổng thực chi của khách còn 660.000 đồng |

Đối soát sau E11:

- Thu thành công: **930.000 đồng**.
- Hoàn thành công: **270.000 đồng**.
- Thu ròng: `930.000 − 270.000 = 660.000 đồng`.
- Kiểm tra từ phần còn giữ: `270.000 tiền bình còn lại + 360.000 tiền túi + 30.000 phí giao = 660.000 đồng`.
- L1 đặt 2, giao 2, trả được chấp nhận và hoàn cho 1; không sửa lượng đặt gốc thành 1.
- L2 vẫn đặt và giao 1, không bị hủy do khách sửa hồ sơ hay trả một bình.

Đối soát tiền này không phải phép tính doanh thu kế toán hoặc quyết toán nhà bán. Bài chỉ chứng minh quyền lợi và tiền thực chi của giao dịch giả định được giữ nhất quán khi thông tin tài khoản đổi.

### 6.3. Bộ quy tắc BA bàn giao từ ví dụ

| Mã | Quy tắc nghiệp vụ | Dấu hiệu kiểm chứng |
|---|---|---|
| BR1 | Giữ định danh A17 và quan hệ được công nhận tới O17 qua thay đổi tên/email | Không có bản ghi đơn mới chỉ vì hồ sơ lên phiên bản |
| BR2 | Dấu người nhận và nơi giao O17 độc lập với mặc định hiện tại | E7 vẫn dùng Mai/P1/D1 khi chưa có thay đổi đơn được chấp nhận |
| BR3 | Giá, nguồn ưu đãi và phân bổ theo đơn vị dựa vào điều kiện đã chốt | Hoàn 1 bình là 270.000, không lấy giá niêm yết 300.000 hay mức giảm hạng mới |
| BR4 | Thay đổi liên hệ không tạo thêm hoặc nhả giữ hàng của O17 | L2 giữ đúng chiếc túi cuối; không tăng lượng khả dụng do đổi email |
| BR5 | Liên hệ nhận tin có hiệu lực riêng, không làm thay đổi trạng thái tiền | E2 chưa đủ điều kiện thì không tự nhận toàn bộ nội dung; E10 vẫn đang hoàn |
| BR6 | Cùng tác động hoàn luôn nối tới nghĩa vụ gốc | Tin lặp hoặc yêu cầu đổi kênh không làm tổng hoàn vượt 270.000 trong luồng chính |

Bốn lựa chọn phân tích quan trọng:

1. **Tách hồ sơ khỏi dấu giao dịch** để một lần đổi mặc định không làm đổi cam kết khách chưa yêu cầu sửa.
2. **Chốt tiền ở cấp đơn vị của dòng** để việc sửa hạng thành viên không khiến hoàn một bình thiếu hoặc thừa tiền.
3. **Tách hiệu lực liên hệ khỏi hiệu lực giao/hoàn** để gửi tin và xác minh email không giả lập việc thực hiện nghĩa vụ.
4. **Giữ quyền và phạm vi yêu cầu riêng** để người có email mới không tự nhận quyền sở hữu các đơn khác hoặc đổi đích nhận lại tiền.

### 6.4. Các nhánh ngoại lệ độc lập, không cộng dồn với luồng chính

**Nhánh A — Khách thật sự muốn đổi O17 sang D2 trước bàn giao.** Giả định D2 phục vụ được, hàng và ưu đãi giữ nguyên, phí giao mới là 50.000 đồng. Đề nghị sửa đơn có chênh lệch `50.000 − 30.000 = 20.000 đồng`. Khi khách chưa chấp nhận, O17 vẫn có điều kiện D1; sửa mặc định không tạo khoản phải thu 20.000. Chỉ sau khi thay đổi được chấp nhận và khoản bổ sung được xác nhận theo luồng của cửa hàng mới ghi tổng thu 950.000 đồng. Không dùng số 950.000 cho luồng chính E1–E11, vì luồng chính không đổi nơi giao.

**Nhánh B — E2 trùng thông tin đang thuộc hồ sơ khác.** Không gộp lịch sử và không chuyển O17 sang hồ sơ đó. Tên hoặc mặc định đã lưu có thể vẫn có hiệu lực, còn phần đổi email nhận kết quả xung đột riêng. Không lộ lịch sử của hồ sơ khác trong thông báo.

**Nhánh C — Hai khách tranh chiếc túi cuối khi A17 đổi email.** Giữ hợp lệ của O17 không tự mất hiệu lực vì hồ sơ đổi liên hệ. Yêu cầu mua của khách khác phải xét lượng thực tế; không cộng lại chiếc túi vào khả dụng rồi bán lần hai. Nếu giữ O17 thật sự hết hạn theo điều kiện riêng thì xử lý hết hạn bằng đúng sự kiện đó, không lấy đổi email làm nguyên nhân giả.

**Nhánh D — Khách sửa liên hệ và gửi yêu cầu trả khác mã trong lúc R17 đang hoàn.** Nếu yêu cầu mới nhằm chính chiếc đã thuộc R17, không dành và hoàn thêm 270.000 đồng. Nếu nhằm chiếc bình còn lại, cần căn cứ phân biệt phần lượng và kiểm tra điều kiện trả riêng; không chặn mọi yêu cầu chỉ vì cùng L1. Kênh mới không tạo lại hạn mức trả hàng.

**Nhánh E — Nghi ngờ quyền truy cập trong lúc đơn còn nghĩa vụ.** Có thể tạm chặn một thao tác sửa rủi ro và đưa vào xác minh theo chính sách, nhưng vẫn giữ hồ sơ hàng/tiền đúng bằng chứng. Không báo “đã hủy và hoàn” chỉ vì tài khoản bị hạn chế; các kết quả đó phải được xử lý và kiểm chứng riêng.

## 7. Tiêu chí nghiệm thu theo kết quả quan sát được

### AC1 — Sửa mặc định không sửa đơn

**Given** A17 đã có O17 với nơi giao D1, **When** khách lưu mặc định D2 mà không có yêu cầu sửa O17, **Then** hồ sơ hiển thị D2 còn O17 và yêu cầu thực hiện của nó giữ D1. Không phát sinh phí mới, giữ mới hoặc thông báo khẳng định kiện đã đổi nơi giao.

### AC2 — Email mới không chuyển quyền hàng loạt

**Given** A17 được phép đổi liên hệ nhưng E2 trùng thông tin của hồ sơ khác, **When** yêu cầu được xử lý, **Then** hệ thống xử lý xung đột theo chính sách và không gộp đơn, không chuyển quyền O17 hay tiết lộ chi tiết giao dịch của hồ sơ kia.

### AC3 — Chưa xác minh không đồng nghĩa đã dùng kênh mới

**Given** E2 đang chờ xác minh theo chính sách, **When** phát sinh thông báo hậu mãi, **Then** tuyến gửi được chọn theo trạng thái và quyền hợp lệ đã đặc tả, không mặc định lấy chuỗi E2 mới nhập. Kết quả gửi không thay bằng chứng đã hoàn thành hậu mãi.

### AC4 — Hồ sơ đổi không tính lại tiền lịch sử

**Given** O17 đã chốt giảm 10% và thu 930.000 đồng, **When** A17 thay đổi hạng thành viên sau đó, **Then** giá và phân bổ của O17 không tự đổi. Khi trả đủ điều kiện 1 bình theo ca chính, tiền hoàn được duyệt là 270.000 đồng.

### AC5 — Giữ chiếc cuối không lặp hoặc bị nhả vì sửa hồ sơ

**Given** O17 đang giữ hợp lệ chiếc túi cuối, **When** yêu cầu đổi email được gửi lại hoặc tài khoản lên phiên bản, **Then** lượng giữ của O17 không tăng và lượng khả dụng không tăng do sự kiện hồ sơ. Khách khác không được nhận cam kết vượt lượng.

### AC6 — Yêu cầu đổi nơi giao phải chấp nhận điều kiện riêng

**Given** O17 chưa bàn giao và khách đề nghị đổi D1 sang D2 của nhánh A, **When** cửa hàng tính phí chênh 20.000 đồng nhưng khách chưa chấp nhận, **Then** không tự thu bổ sung hoặc báo nơi giao mới đã có hiệu lực. Sau chấp nhận, kết quả sửa và khoản thu phải theo dõi độc lập tới bằng chứng hoàn tất.

### AC7 — Thay liên hệ không hoàn trùng

**Given** R17 đã dành 1 bình và 270.000 đồng đang được hoàn, **When** khách đổi số điện thoại rồi gửi lại yêu cầu hoặc gửi yêu cầu khác mã cho chính phần lượng đó, **Then** hệ thống không tạo nghĩa vụ hoàn thứ hai. Phần bình còn lại được xét riêng nếu có yêu cầu hợp lệ.

### AC8 — Tin đến muộn không ghi lùi trạng thái

**Given** R17 đã có bằng chứng hoàn thành, **When** thông báo cũ “đang xử lý” được nhận hoặc gửi lại sau thay kênh, **Then** trạng thái tiền không bị ghi lùi và không tạo hoàn mới. Trang theo dõi thể hiện kết quả theo bằng chứng hiện có.

### AC9 — Phiên cũ không ghi đè hoặc vượt mốc sửa

**Given** tab A đã lưu hồ sơ phiên bản mới và kiện O17 vừa được bàn giao, **When** tab B gửi dữ liệu hồ sơ/đề nghị đổi đơn từ phiên bản cũ, **Then** hệ thống phát hiện xung đột theo quy tắc tương ứng cho từng đối tượng. Không ghi mất liên hệ mới hoặc chấp nhận đổi kiện dựa vào trạng thái trước bàn giao đã lỗi thời.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa trong đặc tả |
|---|---|---|
| Mọi đơn đọc trực tiếp tên và địa chỉ hiện tại từ hồ sơ | Lịch sử nơi giao thay đổi, không giải thích được cam kết và người đã nhận | Tách dấu lúc chốt khỏi hồ sơ; yêu cầu thực hiện dùng phiên bản đã được chấp nhận |
| Dùng email làm chủ sở hữu duy nhất của đơn | Đổi hoặc tái sử dụng email có thể nối nhầm giao dịch | Dùng quan hệ được công nhận và kiểm tra quyền; trùng giá trị chỉ là dấu hiệu cần xét |
| Đổi hạng rồi chạy lại giá mọi đơn mở | Đổi số phải trả và quyền hoàn ngoài điều khách đã chấp nhận | Xác định thời điểm chốt điều kiện; điều chỉnh đơn là quy trình có căn cứ riêng |
| Sửa mặc định là báo mọi kiện đã đổi nơi giao | Hứa việc kho/vận chuyển chưa thể thực hiện, phát sinh chênh phí không được chấp nhận | Tách lưu sổ địa chỉ, đề nghị sửa đơn và xác nhận kết quả thực hiện |
| Đổi liên hệ là hủy giữ cũ rồi giữ lại dưới thông tin mới | Có thể bán chiếc cuối hai lần hoặc làm mất hàng đang giữ của khách | Giữ liên kết với yêu cầu/dòng gốc; chỉ nhả theo sự kiện nghiệp vụ đủ điều kiện |
| Hoàn đang chờ thì tạo lại vào phương thức vừa nhập | Hoàn trùng hoặc chuyển tiền sai phạm vi được phép | Theo dõi nghĩa vụ và giao dịch hoàn gốc; ngoại lệ đổi đích cần quy trình riêng |
| Chỉ trừ tiền đã hoàn, bỏ lượng và tiền đang xử lý | Hai yêu cầu khác mã cùng được duyệt cho một phần hàng | Tính cả phần đã dành cho xử lý; phân biệt yêu cầu cho đơn vị còn lại |
| Gửi lại mọi thông báo cũ tới mọi liên hệ cũ/mới | Lộ thông tin và khiến khách hiểu có giao dịch mới | Xác định quyền, tuyến và loại tin; bản gửi lại nối cùng sự kiện gốc |
| Hạn chế đăng nhập là tự coi đơn đã hủy | Bỏ rơi giao hàng, tiền chưa rõ hoặc hoàn đang xử lý | Tách trạng thái truy cập khỏi nghĩa vụ đơn; xử lý từng nghĩa vụ tới kết quả |

## Bài thực hành

### Bài 1 — Phân loại phạm vi thay đổi

A8 có một đơn và một phiên chốt: O8 đã bàn giao vận chuyển tới người nhận H tại địa chỉ D1; O9 là mã phiên chốt có gợi ý D1, chưa gửi yêu cầu chấp nhận mua và chưa tạo đơn. Khách đổi tên hiển thị N1 thành N2 và đổi mặc định hồ sơ thành D2. Chính sách giả định: lưu hồ sơ không tự sửa đơn hoặc lựa chọn đã xác nhận ở phiên đang mở; phiên phải cho khách xác nhận lại khi họ chọn địa chỉ khác.

Hãy lập bảng cho hồ sơ, O8 và phiên chốt O9: thông tin nào được đổi ngay, thông tin nào không được tự đổi và cần hành động riêng nào. Nêu vì sao đổi tên không chứng minh người nhận H trên kiện đã đổi.

### Bài 2 — Tính hoàn sau khi hạng thành viên thay đổi

Một đơn đã được chấp nhận có 3 cốc cùng loại, giá 200.000 đồng/cốc; giảm 60.000 đồng cho cả dòng và phí giao 25.000 đồng. Giảm chia đều theo đơn vị. Khách đã thanh toán đủ, nhận đủ hàng, sau đó hồ sơ lên hạng có mức giảm 15% cho giao dịch mới. Chính sách đơn cũ giữ nguyên ưu đãi khi trả một phần, không hoàn phí giao của nhánh này.

Khách được chấp nhận trả 1 cốc. Hãy tính: tiền đã thu, quyền hoàn, thu ròng sau hoàn thành và tiền hàng còn giữ. Giải thích vì sao không tính hoàn theo giá niêm yết hoặc mức giảm hạng mới. Nếu khoản hoàn đã khởi tạo nhưng còn chờ kết quả, phải thể hiện khác gì với lúc đã hoàn thành?

### Bài 3 — Sửa hồ sơ khi đang giữ chiếc cuối và tiền chưa rõ

O42 của tài khoản A42 đã được chấp nhận, giữ hợp lệ đúng chiếc đèn cuối có giá phải trả 450.000 đồng, không giảm hoặc phí khác. Khoản thu T42 đã gửi nhưng mất phản hồi, chưa có bằng chứng kết quả cuối. Khách sửa email E1 thành E2, trạng thái E2 còn chờ xác minh, rồi tải lại trang và gửi lại cùng yêu cầu đặt R42 với nội dung không đổi. Một khách khác gửi yêu cầu mua chiếc đèn này.

Chính sách: giữ O42 còn hiệu lực trong suốt ca; không cho bán vượt tồn; thay email không đổi giao dịch; kết quả tiền chưa rõ phải tra theo khoản thu gốc, không khởi tạo khoản thu mới chỉ vì tải lại trang. Hãy viết bốn tiêu chí Given–When–Then bao phủ giữ hàng, gửi lại, tiền chưa rõ và liên hệ mới. Đừng giả định T42 thất bại hoặc thành công khi dữ kiện chưa cho biết.

### Bài 4 — Thiết kế thay đổi hồ sơ khi giao và hoàn cùng đang mở

Tài khoản A60 có đơn O60 đã thu đủ: L1 gồm 2 bát, giá 240.000 đồng/bát; L2 gồm 1 sách, giá 300.000 đồng. Cả hai dòng được giảm 10%, chia đều trong từng dòng; phí giao 25.000 đồng không được giảm. Đơn không có khoản khác. Hai bát đã được nhận đủ tại D1; kiện sách đã bàn giao vận chuyển tới D1 nhưng khách chưa nhận. R60 đã được duyệt cho **bát thứ nhất**, hoàn tiền hàng thực trả, không hoàn phí giao; khoản hoàn F60 đang xử lý, chưa có kết quả cuối.

Sau đó A60 đổi email từ E1 sang E2, đổi điện thoại từ P1 sang P2, đổi mặc định D1 sang D2 và được nâng hạng giảm 20% cho lần mua mới. E2 đã xác minh và được chấp nhận làm tuyến liên hệ cho tác vụ O60; P2 còn chờ xác minh. Khách gửi đề nghị đổi nơi nhận kiện sách sang D2 rồi gửi R61, khác mã nhưng nhắm **chính bát thứ nhất** đã thuộc R60.

Chính sách giả định: chỉ sửa nơi giao trước bàn giao vận chuyển; sửa hồ sơ không tự sửa đơn; giá đơn cũ giữ nguyên; không cho hai yêu cầu trả/hoàn cùng chiếm một đơn vị; không chuyển đích hoàn chỉ vì sửa hồ sơ; thông báo chỉ đi tới tuyến đủ quyền và đủ điều kiện hiện hành. Cuối ca, có bằng chứng F60 hoàn thành, sau đó tin cũ “đang xử lý” của F60 đến muộn.

Hãy bàn giao: (a) bảng kết quả cho hồ sơ, kiện sách, quyền nhận thông báo và R60/R61; (b) tiền đã thu, quyền hoàn, hoàn thành công và thu ròng **trước lẫn sau** bằng chứng cuối; (c) ba tiêu chí Given–When–Then cho đổi địa chỉ, yêu cầu trả khác mã và tin hoàn đến muộn. Giữ riêng phần sách chưa nhận; không tự kết luận sách đã giao hoặc phải hoàn.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1:** Bảng phạm vi:

| Đối tượng | Được đổi ngay theo dữ kiện | Không tự đổi và hành động riêng cần có |
|---|---|---|
| Hồ sơ A8 | Tên N2 và mặc định D2 theo điều kiện sửa hồ sơ | Không coi lưu hồ sơ là đã sửa mọi giao dịch |
| Đơn O8 | Không có thay đổi đơn được chấp nhận trong đề | Giữ người nhận H và D1 của yêu cầu giao đang hiệu lực; muốn sửa phần thực hiện phải đề nghị riêng và kiểm tra còn được phép không |
| Phiên chốt O9 | Không âm thầm thay lựa chọn đã xác nhận | Nếu khách chủ động chọn D2 thì đánh giá lại điều kiện và cho xác nhận bản mới theo chính sách |

Tên hiển thị của tài khoản mô tả hồ sơ hiện tại, còn H là người nhận của giao dịch; hai vai trò và bằng chứng khác nhau. Lưu tên N2 không chứng minh hãng vận chuyển đã nhận thay đổi người nhận.

**Bài 2:** Tiền hàng trước giảm `3 × 200.000 = 600.000 đồng`; sau giảm còn 540.000 đồng. Thu ban đầu là **565.000 đồng**, gồm phí giao 25.000. Mỗi cốc chịu 20.000 giảm và thực trả **180.000 đồng**, nên quyền hoàn một cốc là 180.000. Sau hoàn thành, thu ròng là **385.000 đồng**, gồm **360.000 tiền hai cốc còn giữ + 25.000 phí giao**. Không hoàn 200.000 vì khách chưa trả giá đó; cũng không dùng 15% của hồ sơ mới vì điều kiện của đơn cũ vẫn là khoản giảm đã chốt. Khi khoản hoàn mới khởi tạo, ghi quyền hoàn/đang hoàn 180.000 và dành phần lượng/tiền tương ứng, chưa ghi khách đã nhận tiền; chỉ khi có bằng chứng cuối mới cộng vào tổng hoàn thành công.

**Bài 3:** Có thể viết bốn tiêu chí:

1. **Given** O42 còn giữ hợp lệ chiếc cuối, **When** A42 đổi email và khách khác yêu cầu mua, **Then** việc sửa email không nhả giữ hoặc tạo khả dụng mới; yêu cầu của khách kia không được nhận cam kết chiếc đã giữ.
2. **Given** R42 đã được tiếp nhận cho nội dung không đổi, **When** khách gửi lại R42 sau tải trang, **Then** nối đúng O42 và tiến độ gốc, không tạo đơn, giữ mới hoặc khoản thu mới.
3. **Given** T42 chưa rõ kết quả, **When** khách quay lại xem đơn, **Then** thể hiện đang xác minh theo T42 và tiếp tục đối chiếu cùng giao dịch; chưa ghi đã thu hoặc thất bại và không tự thu lại 450.000 đồng.
4. **Given** E2 còn chờ xác minh, **When** phát sinh thông tin về O42, **Then** kênh nhận tin theo chính sách quyền/hiệu lực đã đặc tả, không tự dùng E2 như bằng chứng quyền sở hữu mới hoặc thay đổi trạng thái tiền. Liên hệ mới không khiến yêu cầu giữ hàng, thanh toán hoặc hoàn được thực hiện thêm lần nữa.

**Bài 4:** Bản chốt tiền vẫn là `480.000 − 48.000 = 432.000 đồng` cho L1, `300.000 − 30.000 = 270.000 đồng` cho L2 và 25.000 đồng phí giao. Thu ban đầu **727.000 đồng**; mỗi bát thực trả **216.000 đồng**. Hạng 20% của hồ sơ mới không làm đổi các số này.

| Phạm vi | Kết quả cần bàn giao | Vì sao |
|---|---|---|
| Hồ sơ A60 | Lưu các giá trị đã được chấp nhận với hiệu lực riêng; E2 hợp lệ, P2 còn chờ xác minh, D2 là mặc định mới | Không gộp việc lưu một trường với xác minh mọi kênh |
| Kiện sách | Đề nghị đổi D2 không được chấp nhận theo chính sách ca; yêu cầu giao đang có hiệu lực vẫn tới D1; sách vẫn đang vận chuyển/chưa có bằng chứng nhận | Mốc bàn giao đã vượt điểm cho phép sửa; mặc định hồ sơ không thay thế quyết định sửa kiện |
| Tuyến thông báo | E2 được dùng cho đúng tác vụ và loại tin đã được chấp nhận; không tự dùng P2 còn chờ xác minh | Quyền và hiệu lực liên hệ phải được kiểm tra, không lấy giá trị mới nhất làm đủ căn cứ |
| R60 và R61 | R60 vẫn chiếm bát thứ nhất và quyền hoàn 216.000 đồng; R61 không tạo một nghĩa vụ thứ hai cho đơn vị đó | Khác mã không chứng minh khác phần hàng hoặc khác quyền lợi |
| Bát còn lại | Không sửa lượng đặt/giao gốc; bát thứ hai chưa thuộc yêu cầu trả của ca này | Không dùng một yêu cầu chồng nhau để chặn hoặc tự trả luôn đơn vị khác |

| Thời điểm | Thu thành công | Quyền hoàn đang xét trong ca | Hoàn đang xử lý | Hoàn thành công | Thu ròng theo kết quả tiền đã xác nhận |
|---|---:|---:|---:|---:|---:|
| Trước bằng chứng F60 hoàn thành | 727.000 | 216.000 | 216.000 | 0 | 727.000 |
| Sau bằng chứng F60 hoàn thành | 727.000 | 216.000 đã được thực hiện | 0 | 216.000 | 511.000 |

Trước kết quả cuối, không gọi 511.000 đồng là tiền thu ròng đã xảy ra; đó chỉ là mức dự kiến nếu hoàn thành công. Sau kết quả cuối, kiểm tra `216.000 bát giữ lại + 270.000 sách theo cam kết + 25.000 phí giao = 511.000 đồng`. Việc đối soát tiền không biến sách thành đã nhận. Tin “đang xử lý” đến muộn chỉ là tin cũ về cùng F60, không phục hồi hạn mức hoàn và không ghi lùi kết quả thành công.

Ba tiêu chí nghiệm thu mẫu:

1. **Given** kiện sách đã bàn giao và D2 mới được lưu ở hồ sơ, **When** khách yêu cầu đổi nơi nhận sang D2, **Then** từ chối áp dụng cho kiện theo chính sách, giữ D1 và trạng thái thực hiện hiện có; không thu thêm, nhả hàng hay tạo đơn mới.
2. **Given** bát thứ nhất đã thuộc R60 với F60 đang xử lý 216.000 đồng, **When** R61 yêu cầu trả chính đơn vị đó, **Then** phát hiện phạm vi chồng nhau và không duyệt/khởi tạo hoàn thêm; bát thứ hai vẫn được phân biệt nếu sau này có yêu cầu hợp lệ riêng.
3. **Given** F60 đã có bằng chứng hoàn thành 216.000 đồng, **When** nhận tin “đang xử lý” cũ hoặc gửi lại yêu cầu sau đổi liên hệ, **Then** giữ tổng hoàn thành công 216.000 đồng, thu ròng 511.000 đồng và theo dõi cùng F60; không tạo hoàn mới hay báo sách đã nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một địa chỉ email tại thời điểm đặt đơn có thể mang ba ý nghĩa: đăng nhập, liên hệ nhận tin và dấu thông tin lịch sử?
2. Việc đổi số điện thoại có đủ căn cứ cấp lại ưu đãi “khách mới” không? BA phải chốt điều gì để trả lời nhất quán?
3. Vì sao sửa hồ sơ thành công nhưng đề nghị sửa đơn thất bại không nhất thiết là lỗi cần hoàn tác toàn bộ?
4. Một mã yêu cầu chống lặp có thay thế được kiểm tra quyền và phiên bản không? Điều gì xảy ra nếu cùng mã có nội dung khác?
5. Khi tài khoản bị hạn chế truy cập, vì sao vẫn phải giữ các nghĩa vụ giao hàng và hoàn tiền riêng thay vì tự đánh dấu đơn đã hủy?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Giá trị giống nhau không làm vai trò giống nhau.** Đăng nhập xác lập kênh truy cập, liên hệ xác định nơi được nhận một loại thông tin, còn dấu lịch sử giải thích điều đã chốt. Mỗi vai trò có quyền và thời điểm hiệu lực riêng; sửa một vai trò không tự sửa hai vai trò còn lại.
2. **Không.** BA phải xác định chủ thể được hưởng, phạm vi tính lượt và thời điểm chốt của chương trình. Đổi chuỗi liên hệ không tự biến cùng chủ thể thành khách mới; đơn đã chốt cũng không tự mất hay nhận thêm ưu đãi từ hồ sơ vừa đổi.
3. **Đó có thể là hai kết quả đúng của hai phạm vi khác nhau.** Khách được lưu địa chỉ dùng lần sau nhưng kiện đã bàn giao không còn sửa được theo chính sách. Cần hiển thị rõ hồ sơ đã lưu và kiện không đổi; hoàn tác hồ sơ mù quáng sẽ làm mất một yêu cầu hợp lệ mà vẫn không sửa được kiện.
4. **Không.** Mã chống lặp chỉ nối lần gửi lại tới một yêu cầu gốc. Cần kiểm tra quyền và trạng thái/phiên bản của đúng đối tượng trước khi chấp nhận tác động mới. Cùng mã nhưng nội dung khác phải được xử lý như xung đột theo hợp đồng yêu cầu, không âm thầm sửa giao dịch gốc hoặc lặp tác động.
5. **Trạng thái truy cập không phải bằng chứng về hàng và tiền.** Tạm chặn một thao tác rủi ro có thể cần thiết, nhưng không chứng minh kho đã dừng giao hay khoản hoàn đã thành công. Mỗi nghĩa vụ phải có đầu mối và kết quả riêng để khách không bị mất quyền lợi hoặc hệ thống phát sinh hoàn/giao trùng.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt hồ sơ hiện tại, dấu lúc chốt đơn và yêu cầu thực hiện đang có hiệu lực.
- [ ] Mỗi trường thay đổi có phạm vi, điều kiện xác minh và thời điểm hiệu lực rõ ràng.
- [ ] Đổi email/số điện thoại không tự chuyển quyền xem đơn hoặc gộp lịch sử của hồ sơ khác.
- [ ] Địa chỉ mặc định mới không đổi nơi giao của đơn khi chưa có yêu cầu sửa được chấp nhận.
- [ ] Kiểm tra lại mốc bàn giao và điều kiện thương mại trước khi chấp nhận sửa phần đơn.
- [ ] Giá, nguồn ưu đãi và phân bổ theo đơn vị của đơn cũ không bị tính lại chỉ vì hồ sơ đổi hạng.
- [ ] Đổi liên hệ hoặc gửi lại yêu cầu không làm giữ thêm, nhả sai hay bán trùng chiếc cuối.
- [ ] Kiểm tra quyền và phiên bản riêng của hồ sơ, đơn và tác vụ; không coi mã chống lặp là đủ quyền.
- [ ] Hạn mức trả/hoàn tính cả phần lượng và tiền đã dành cho yêu cầu đang xử lý, không chỉ phần đã hoàn thành.
- [ ] Khoản hoàn tiếp tục theo nghĩa vụ và giao dịch thu gốc; thay phương thức ưa thích không tự đổi đích hoàn.
- [ ] Thông báo dùng tuyến đủ quyền/điều kiện, tin muộn không ghi lùi kết quả hàng hoặc tiền và hạn chế truy cập không tự hủy nghĩa vụ.

## 8. Ghi nhớ khi bàn giao yêu cầu

Thay đổi thông tin tài khoản phải được mô tả bằng **phạm vi và hiệu lực**, không bằng ý tưởng sao chép dữ liệu mới tới mọi nơi. Hồ sơ hiện tại giúp tiếp tục tương tác; dấu thông tin của đơn giúp giải thích cam kết đã có; yêu cầu sửa giao dịch quyết định khi nào một cam kết mới thay thế phần cũ.

Một bộ yêu cầu đủ dùng phải chỉ ra được: định danh và quyền nào vẫn giữ, trường nào chỉ đổi cho lần mua sau, phần đơn nào cần xác nhận riêng, giá/ưu đãi nào đã chốt và tác vụ hàng/tiền nào còn mở. Các ca đổi email, đổi địa chỉ hoặc lên hạng chỉ được coi là xử lý tốt khi hệ thống vẫn giữ đúng chiếc cuối, không tạo giao dịch trùng, hoàn đúng phần tiền đã trả và không chuyển quyền chỉ vì thông tin liên hệ giống nhau.

## Tài liệu tham khảo

1. [Shopify Help Center — Editing customer details on an order](https://help.shopify.com/en/manual/fulfillment/managing-orders/editing-orders/customer-details). Đối chiếu việc sửa liên hệ hoặc địa chỉ của đơn sau đặt, quyền thao tác và lựa chọn cập nhật riêng trên đơn hoặc cùng hồ sơ. Đây là ví dụ nền tảng cụ thể, không thay cho chính sách giả định trong bài.
2. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html). Tra cứu kiểm tra quyền trên mỗi yêu cầu, giới hạn quyền và quan hệ với tài nguyên để đặc tả đổi liên hệ mà không trao nhầm quyền với đơn cũ.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds). Tra cứu hoàn một phần, giới hạn tổng hoàn và trạng thái hoàn đang chờ/thất bại; dùng để phân biệt sửa hồ sơ, yêu cầu hoàn và bằng chứng thực hiện tiền.
