# Quản lý mốc thời gian bắt buộc và cam kết với khách hàng

> **Trọng tâm bài học:** Biến mốc bắt buộc và lời hứa với khách hàng thành phạm vi có thể kiểm chứng, kế hoạch có phụ thuộc rõ ràng và quyết định đúng thẩm quyền. **Nguyên tắc cốt lõi:** Không giữ ngày giao bằng cách âm thầm giảm chất lượng hoặc phạm vi đã hứa; khi bằng chứng thay đổi, phải đưa ra lựa chọn và cập nhật cam kết khi vẫn còn thời gian hành động.

## Mục tiêu học tập

- Phân biệt ngày mong muốn, dự báo, mốc bắt buộc và cam kết bằng nguồn xác nhận của từng loại.
- Thiết lập hồ sơ cam kết có phạm vi, tiêu chí chấp nhận, phụ thuộc, chủ sở hữu và người quyết định thay đổi.
- Tính đường găng và khoảng dự phòng trong một kế hoạch tuần tự để phát hiện phần vượt hạn.
- Thiết kế phương án giảm phạm vi hoặc xử lý đầu vào trễ mà vẫn bảo vệ luồng cốt lõi và điều kiện chất lượng.
- Viết cập nhật nguy cơ trễ, tách dữ kiện, dự báo và đề xuất chưa được phê duyệt.

## Bối cảnh

Một lộ trình sản phẩm thường thể hiện thứ tự vấn đề cần giải quyết và kết quả muốn đạt được. Tuy nhiên, một số công việc phải đáp ứng ngày đã thỏa thuận với khách hàng, thời điểm một hoạt động kinh doanh bắt đầu hoặc một yêu cầu bên ngoài. Khi đó, Product Manager cần biến ràng buộc thời gian thành quyết định rõ ràng về phạm vi, nguồn lực, mức rủi ro và cách thông báo thay đổi.

Mục đích không phải làm cho mọi ô trên roadmap đều có ngày giao cố định. Mục đích là giữ những lời hứa có cơ sở, bảo vệ giá trị sản phẩm và phát hiện đủ sớm khi một lời hứa không còn khả thi.

## 1. Hiểu đúng tính chất của một mốc thời gian

Không phải ngày nào được ghi trong email cũng là hạn chót bắt buộc. Cần tìm hiểu nguồn gốc của ngày đó trước khi đưa vào nhóm cam kết.

| Loại mốc | Ý nghĩa | Cách sử dụng trên roadmap |
|---|---|---|
| Ngày mong muốn | Một bên muốn có kết quả vào ngày đó nhưng chưa xác nhận điều kiện thực hiện | Ghi là mục tiêu hoặc yêu cầu đang đánh giá |
| Dự báo | Ước lượng thời điểm hoàn thành dựa trên thông tin hiện tại | Ghi khoảng thời gian, giả định và ngày cập nhật |
| Mốc bắt buộc | Việc giao sau mốc làm mất giá trị quan trọng hoặc không đáp ứng ràng buộc đã được xác minh | Ghi nguồn ràng buộc, hậu quả và người có quyền xác nhận thay đổi |
| Cam kết với khách hàng | Lời hứa cụ thể đã được người có thẩm quyền xác nhận với khách hàng | Theo dõi phạm vi, thời hạn, điều kiện và tiêu chí chấp nhận như một nghĩa vụ cần quản lý |

Một cam kết có thể liên quan đến hạn chót bắt buộc, nhưng hai khái niệm không đồng nhất. Đội có thể hứa một ngày chưa gắn với bất kỳ sự kiện bên ngoài nào. Ngược lại, một hạn chót bên ngoài có thể tồn tại dù đội chưa hứa cung cấp sản phẩm trước hạn đó.

Ví dụ:

- “Có trong quý tới” là định hướng nếu chưa được xác nhận như lời hứa với một khách hàng cụ thể.
- “Dự kiến sẵn sàng trong tuần thứ ba của tháng” là dự báo, không phải bảo đảm giao vào một ngày.
- “Khách hàng bắt đầu vận hành cơ sở mới vào ngày 1/10” là một sự kiện cần xác minh. Từ đó vẫn phải xác định họ cần sản phẩm sẵn sàng để làm gì, vào lúc nào.
- “Hai bên đã xác nhận chức năng A dùng được tại 12 cửa hàng trước 17:00 ngày 30/9” là một cam kết cần hồ sơ và người chịu trách nhiệm.

Các câu hỏi cần hỏi khi một bên nói “bắt buộc”:

1. Mốc này xuất phát từ đâu: thỏa thuận với khách hàng, sự kiện vận hành hay một yêu cầu bên ngoài?
2. Nếu giao muộn một ngày hoặc một tuần thì hậu quả cụ thể là gì?
3. Phần nào thật sự phải có trước mốc, phần nào chỉ đang được gộp vào cùng yêu cầu?
4. Ai xác nhận cách hiểu, và ai có quyền đồng ý thay đổi?
5. Bằng chứng nào cho thấy ngày này đã được thống nhất, thay vì mới được đề xuất?

Với ràng buộc liên quan hợp đồng hoặc tuân thủ, PM phối hợp với bộ phận phụ trách để xác nhận nghĩa vụ và cách diễn giải. Không tự coi trao đổi nội bộ là sự đồng ý thay đổi nghĩa vụ với bên ngoài.

## 2. Xác định khách hàng cần đạt điều gì trước hạn chót

Một ngày giao không có ý nghĩa nếu mọi người hiểu khác nhau về “xong”. PM cần chuyển yêu cầu từ tên tính năng sang khả năng sử dụng và kết quả vận hành.

“Có màn hình phân ca trước ngày khai trương” còn thiếu nhiều thông tin:

- Có thể tạo ca nhưng chưa phân quyền thì quản lý cửa hàng có dùng được không?
- Chỉ chạy trên môi trường thử nghiệm hay đã được mở trên môi trường thật?
- Áp dụng cho một cửa hàng thử nghiệm hay toàn bộ 12 cửa hàng?
- Khách hàng đã có dữ liệu, tài khoản và hướng dẫn chưa?
- Ai xác nhận kết quả nghiệm thu, bằng tình huống nào?

Có thể mô tả một cam kết theo cấu trúc:

> Đến **[thời điểm và múi giờ]**, **[nhóm người dùng]** có thể **[thực hiện công việc]** trong **[phạm vi triển khai]**, đáp ứng **[tiêu chí chấp nhận]**. Các điều kiện đầu vào gồm **[phụ thuộc đã thống nhất]**. Các phần không thuộc cam kết gồm **[loại trừ rõ ràng]**.

Tiêu chí chấp nhận cần kiểm chứng được. Ví dụ, “quản lý chỉ xem và duyệt lịch của cửa hàng mình phụ trách” rõ hơn “phân quyền đầy đủ”. Những chỉ tiêu hiệu năng, quy mô hoặc chất lượng phải được thống nhất theo nhu cầu và môi trường cụ thể, không sao chép một con số mẫu thành chuẩn chung.

Phân biệt ít nhất bốn trạng thái:

| Trạng thái | Điều đã được xác nhận | Điều chưa thể suy ra |
|---|---|---|
| Phát triển xong | Mã hoặc cấu hình đáp ứng kiểm tra của đội phát triển | Khách hàng đã có thể dùng |
| Kiểm thử tích hợp xong | Các thành phần hoạt động cùng nhau theo phạm vi kiểm thử | Quy trình vận hành của khách hàng đã sẵn sàng |
| Sẵn sàng triển khai | Có kế hoạch phát hành, giám sát, hỗ trợ và xử lý sự cố | Khách hàng đã nghiệm thu |
| Đã cung cấp theo cam kết | Đúng nhóm người dùng sử dụng được theo các điều kiện đã thống nhất | Sản phẩm đã đạt mọi kết quả kinh doanh dài hạn |

Nếu thỏa thuận yêu cầu khách hàng nghiệm thu, phải dành thời gian và người tham gia cho bước này. Không tự chuyển nghĩa “khách hàng dùng được” thành “đội đã đưa mã lên môi trường thật”.

## 3. Thiết lập sổ theo dõi cam kết và quyền quyết định

Roadmap giúp nhìn tổng thể; một sổ theo dõi cam kết giúp giữ đủ chi tiết để thực hiện. Có thể dùng bảng hoặc công cụ đang có, miễn là mọi bên tra cứu cùng một bản có người chịu trách nhiệm cập nhật.

Mỗi cam kết nên có:

| Trường | Nội dung cần ghi |
|---|---|
| Mã và đối tượng | Mã cam kết, khách hàng, nhóm người dùng bị ảnh hưởng |
| Kết quả cần có | Công việc người dùng phải thực hiện được, không chỉ tên tính năng |
| Nguồn và trạng thái xác nhận | Đề xuất, đang đánh giá, đã duyệt nội bộ, đã thống nhất với khách hàng hoặc đã hoàn tất |
| Mốc thời gian | Ngày, giờ, múi giờ; phân biệt ngày giao và ngày nghiệm thu nếu khác nhau |
| Phạm vi và loại trừ | Những gì nằm trong lời hứa, những gì không nằm trong lời hứa |
| Tiêu chí chấp nhận | Kịch bản kiểm chứng, môi trường và người xác nhận |
| Phụ thuộc | Đầu vào cần có, bên cung cấp, hạn cung cấp và tác động nếu thiếu |
| Người chịu trách nhiệm | Một đầu mối theo dõi tổng thể cùng chủ sở hữu từng phụ thuộc |
| Rủi ro và phương án | Tín hiệu cảnh báo, phương án thay thế và hạn quyết định |
| Lịch sử thay đổi | Bản gốc, đề xuất thay đổi, người phê duyệt và thời điểm thông báo |
| Nhịp cập nhật | Lần kiểm tra gần nhất, lần cập nhật tiếp theo và kênh trao đổi |

Không nên gộp “đã được đội kỹ thuật xem xét” với “đã được phép hứa với khách hàng”. Có thể phân công như sau, rồi điều chỉnh theo tổ chức:

- **PM:** làm rõ giá trị, phạm vi, tác động tới roadmap và các lựa chọn đánh đổi.
- **Đầu mối kỹ thuật:** đánh giá khả thi, nêu bất định và cập nhật dự báo kỹ thuật.
- **Thiết kế, kiểm thử, vận hành và bảo mật:** xác nhận các điều kiện thuộc trách nhiệm của mình.
- **Kinh doanh hoặc quản lý khách hàng:** làm rõ nhu cầu và điều phối trao đổi với khách hàng.
- **Người có thẩm quyền cam kết:** chấp thuận lời hứa và thay đổi theo quy định của tổ chức.
- **Đầu mối khách hàng:** cung cấp đầu vào và xác nhận phạm vi, điều kiện nghiệm thu theo thỏa thuận.

Một người theo dõi không có nghĩa người đó được quyền tự thay đổi mọi điều kiện. Quyền quyết định cần rõ trước khi phát sinh áp lực.

## 4. Đánh giá tính khả thi trước khi xác nhận ngày giao

Trước khi cam kết, cần xem cả công việc xây dựng lẫn các hoạt động làm cho khách hàng sử dụng được.

### 4.1. Phân rã thành các phần có thể kiểm chứng

Thay “hoàn thành phân ca” bằng những kết quả nhỏ hơn:

1. Luồng tạo, sửa và duyệt lịch được thống nhất.
2. Quyền truy cập được kiểm chứng theo vai trò.
3. Dữ liệu cửa hàng, nhân viên và tài khoản đã sẵn sàng.
4. Các luồng chính được kiểm thử với dữ liệu đại diện.
5. Nhóm dùng thử hoàn thành quy trình thực tế.
6. Có hướng dẫn, hỗ trợ và kế hoạch triển khai.
7. Hoàn tất nghiệm thu theo điều kiện đã thống nhất.

Mỗi phần cần có người phụ trách, phụ thuộc và bằng chứng hoàn thành. “Đang làm 80%” không cho biết 20% còn lại có chứa một vấn đề tích hợp chưa được kiểm chứng hay không.

### 4.2. Kiểm tra năng lực thực tế

Năng lực dành cho cam kết mới là phần còn lại sau khi tính các công việc đã được xác nhận: vận hành, bảo trì, xử lý sự cố, hỗ trợ và những cam kết khác. Không coi toàn bộ thời gian của đội là thời gian phát triển tính năng mới.

Cũng không cộng số người rồi mặc định thời gian giảm tương ứng. Một nút thắt chuyên môn, quyền truy cập hoặc phụ thuộc bên ngoài có thể không cải thiện khi bổ sung người. Nhân sự mới còn cần thời gian tiếp nhận và phối hợp.

### 4.3. Tách điều đã biết khỏi bất định

Với từng phần lớn, nêu:

- Điều đã có bằng chứng: một tích hợp tương tự đã hoạt động, dữ liệu mẫu đã kiểm tra.
- Điều đang giả định: khách hàng gửi dữ liệu đúng cấu trúc và đúng hạn.
- Điều chưa biết: hệ thống bên ngoài có đáp ứng luồng xử lý cần thiết hay không.
- Hoạt động giảm bất định: thử tích hợp sớm, kiểm tra dữ liệu, chạy một luồng đầu cuối.

Nếu một bất định có thể làm thay đổi mạnh phạm vi hoặc thời gian, nên kiểm chứng nó trước khi xác nhận ngày giao. Một cuộc thử nghiệm kỹ thuật có thời lượng giới hạn có thể hữu ích hơn việc chi tiết hóa lịch của phần việc chưa hiểu.

### 4.4. Trình bày dự báo trung thực

Có thể dùng khoảng thời gian và các kịch bản thay vì một ngày duy nhất. Khi có dữ liệu lịch sử đủ phù hợp, đội có thể dùng phân bố thời gian hoàn thành để hỗ trợ dự báo. Không gắn nhãn “90% chắc chắn” chỉ vì đội cảm thấy khá tự tin.

Tỷ lệ tin cậy của dự báo cũng không tự chuyển thành cam kết. Quyết định cam kết còn phụ thuộc hậu quả nếu không đạt, mức rủi ro được chấp nhận và phương án dự phòng.

## 5. Lập kế hoạch ngược từ hạn chót

Lập kế hoạch ngược bắt đầu từ trạng thái khách hàng phải đạt được, rồi xác định những điều phải xảy ra trước đó. Cách này giúp phát hiện các công việc thường bị bỏ quên như nghiệm thu, đào tạo, chuyển dữ liệu hoặc mở quyền truy cập.

Ví dụ một chuỗi phụ thuộc:

```mermaid
flowchart TD
    A["Khách hàng xác nhận dữ liệu và quyền truy cập"] --> B["Luồng cốt lõi chạy với dữ liệu đại diện"]
    B --> C["Kiểm thử tích hợp và sửa lỗi chặn sử dụng"]
    C --> D["Dùng thử cùng đầu mối khách hàng"]
    D --> E{"Đạt tiêu chí chấp nhận và điều kiện triển khai?"}
    E -->|Có| F["Mở sử dụng trong phạm vi cam kết"]
    F --> G["Giám sát, hỗ trợ và đóng hồ sơ bằng chứng"]
    E -->|Chưa| H["Đánh giá tác động và xin quyết định trước hạn"]
    H --> I["Phê duyệt phương án hoặc thay đổi cam kết"]
    I --> B
```

Các công việc như soạn hướng dẫn có thể chạy song song khi luồng đã tương đối ổn định. Tuy nhiên, không xếp một bước kiểm chứng trước khi đầu vào cần thiết của nó tồn tại chỉ để lịch trông vừa hạn.

### Đường găng và khoảng dự phòng

Đường găng là chuỗi công việc phụ thuộc nhau đang quyết định thời điểm hoàn thành. Chậm trên chuỗi này sẽ ảnh hưởng ngày kết thúc nếu không có biện pháp bù hoặc điều chỉnh. Đường găng có thể thay đổi khi kế hoạch thay đổi.

Ví dụ đơn giản, giả định các bước sau phải nối tiếp nhau và cùng dùng ngày làm việc:

| Công việc trên chuỗi quyết định ngày giao | Thời lượng giả định |
|---|---:|
| Chốt dữ liệu và cấu hình | 3 ngày |
| Hoàn thiện luồng cốt lõi | 6 ngày |
| Kiểm thử tích hợp, sửa lỗi | 4 ngày |
| Dùng thử và nghiệm thu | 3 ngày |
| Triển khai theo đợt, kiểm tra sau mở | 2 ngày |
| **Tổng chuỗi công việc** | **18 ngày** |

Nếu cửa sổ còn lại là 20 ngày làm việc, khoảng dự phòng theo kế hoạch này là 2 ngày. Khi bước đầu chậm 3 ngày và không có cách thay đổi chuỗi công việc, thời gian cần thiết trở thành 21 ngày. Kế hoạch đã vượt cửa sổ 1 ngày; không thể tiếp tục báo “vẫn trong hạn” chỉ vì còn nhiều ngày trên lịch.

Đây là ví dụ xác định đơn giản, không phải phương pháp tính xác suất hoàn thành. Trong thực tế, phải tính lịch nghỉ, mức sẵn sàng của khách hàng, giới hạn triển khai và bất định của từng bước. Dự phòng nên dựa vào những rủi ro đã nhận diện, không phải phần trống để tự động thêm tính năng.

### Đặt hạn cho quyết định, không chỉ cho việc giao

Mỗi phương án dự phòng có một thời điểm cuối còn hiệu lực. Nếu phải chuyển sang nhập dữ liệu bằng mẫu đã kiểm tra, cần thời gian chuẩn bị và hướng dẫn; không thể chờ đến ngày triển khai mới quyết định.

Mốc quyết định nên trả lời:

> Nếu đến ngày X chưa có bằng chứng Y, ai phải chọn giữa phương án A và B, để vẫn còn đủ thời gian thực hiện lựa chọn?

## 6. Đưa cam kết vào roadmap mà không biến mọi thứ thành lời hứa

Roadmap và kế hoạch giao hàng có liên quan nhưng khác mức chi tiết. Roadmap thể hiện giá trị và ưu tiên; kế hoạch giao hàng giải thích cách thực hiện một phạm vi cụ thể.

Một mục roadmap có mốc bắt buộc nên thể hiện:

- Kết quả cho người dùng hoặc hoạt động kinh doanh cần được hỗ trợ.
- Mốc bên ngoài và nguồn của ràng buộc.
- Phạm vi đã cam kết, khác với phần đang khám phá.
- Chủ sở hữu, phụ thuộc quan trọng và tình trạng hiện tại.
- Liên kết tới hồ sơ cam kết, tiêu chí chấp nhận và kế hoạch triển khai.

Ví dụ cách hiển thị:

| Thành phần | Nội dung minh họa |
|---|---|
| Kết quả | Quản lý 12 cửa hàng có thể tự tạo, duyệt và xem lịch làm việc trước kỳ vận hành mới |
| Mốc đã cam kết | Sẵn sàng sử dụng trước 17:00 ngày 30/9, UTC+7 |
| Phạm vi | Tạo lịch, phân quyền, duyệt lịch, xuất CSV và hướng dẫn vận hành |
| Ngoài phạm vi | Tự tối ưu lịch và dự báo nhu cầu nhân sự |
| Phụ thuộc chính | Dữ liệu nhân viên và đầu mối nghiệm thu từ khách hàng |
| Tình trạng | Có rủi ro do dữ liệu đầu vào; có phương án nhập theo mẫu cần quyết định trước mốc đã đặt |

Các nội dung trong ví dụ này là giả định học tập, không phải một lời hứa thực tế.

Với các cơ hội chưa đủ bằng chứng, tiếp tục dùng khoảng thời gian hoặc các nhóm “hiện tại, tiếp theo, sau đó”. Không gắn ngày giao chi tiết chỉ để chúng trông đồng nhất với mục đã cam kết.

Khi bổ sung một cam kết mới, cần chỉ ra công việc nào bị dời hoặc dừng. Nếu không có phần nào thay đổi trong khi năng lực không tăng, rất có thể đội đang nhận thêm việc mà chưa phản ánh chi phí cơ hội.

## 7. Thương lượng phạm vi khi thời gian không thể thay đổi

Nếu hạn chót đã được xác minh là cố định, PM cần tìm phạm vi nhỏ nhất vẫn giúp khách hàng hoàn thành công việc quan trọng. Không đồng nhất phạm vi nhỏ với sản phẩm thiếu an toàn hoặc chưa sử dụng được.

Có thể phân loại:

| Nhóm | Câu hỏi kiểm tra | Hướng xử lý |
|---|---|---|
| Điều kiện bắt buộc để dùng | Thiếu phần này thì người dùng có hoàn thành được công việc không? | Giữ trong phạm vi hoặc thừa nhận mục tiêu chưa thể đáp ứng |
| Điều kiện chất lượng không thể bỏ | Thiếu phần này có tạo rủi ro không chấp nhận được không? | Giữ và xác nhận tiêu chí phát hành |
| Phần nâng cao | Có thể giao sau mà luồng cốt lõi vẫn hoàn chỉnh không? | Cân nhắc tách khỏi đợt bắt buộc |
| Giả thuyết chưa được kiểm chứng | Đã có bằng chứng cần nó ngay trước hạn chưa? | Kiểm chứng hoặc đưa ra khỏi cam kết ban đầu |

Những lựa chọn thường cần xem xét:

- **Giảm phạm vi chức năng:** giữ luồng cốt lõi, dời tiện ích nâng cao.
- **Triển khai theo đợt:** mở cho nhóm nhỏ rồi mở rộng, nếu vẫn phù hợp với thỏa thuận và mục tiêu kinh doanh.
- **Giải pháp vận hành tạm thời:** một bước thủ công có kiểm soát khi khối lượng, thời gian và rủi ro cho phép.
- **Điều chỉnh nguồn lực đúng nút thắt:** chỉ hữu ích khi công việc có thể phân chia và người bổ sung kịp đóng góp.
- **Thương lượng lại mốc hoặc điều kiện:** cần khi không có phương án giữ nguyên cả ngày, phạm vi và điều kiện chất lượng.

Mỗi lựa chọn cần nêu lợi ích, chi phí, rủi ro và người phải chấp thuận. Nếu khách hàng đã được hứa triển khai cho 12 cửa hàng, mở cho 3 cửa hàng là thay đổi cam kết, dù đội gọi đó là “triển khai theo đợt”. Phải thống nhất thay đổi trước, không đổi tên để coi là đã hoàn thành.

Một phương án tạm thời cần có chủ sở hữu, giới hạn tải, thời điểm dừng, cách đối soát và kế hoạch thay thế. Nếu không có các điều kiện này, đội có thể giữ được ngày giao nhưng tạo ra gánh nặng vận hành kéo dài.

## 8. Quản lý yêu cầu thay đổi sau khi đã cam kết

Khách hàng có thể phát hiện nhu cầu mới trong quá trình triển khai. PM cần tiếp nhận và đánh giá tác động, thay vì đồng ý ngay hoặc từ chối chỉ vì “đã chốt”.

Quy trình tối thiểu:

1. **Ghi nhận yêu cầu:** ai cần, cần để làm gì, tại sao phải có trước mốc.
2. **Phân loại:** làm rõ yêu cầu đã thống nhất, sửa lỗi so với tiêu chí chấp nhận hay bổ sung phạm vi thực sự?
3. **Đánh giá tác động:** thời gian, kiểm thử lại, phụ thuộc, vận hành và công việc bị dịch chuyển.
4. **Đưa lựa chọn:** thay thế một phần khác, giao sau, đổi mốc hoặc không thực hiện.
5. **Xin quyết định đúng thẩm quyền:** gồm sự đồng ý từ khách hàng khi điều kiện đã thống nhất bị thay đổi.
6. **Cập nhật hồ sơ:** giữ bản gốc và ghi rõ thay đổi có hiệu lực từ khi nào.

Không coi một lỗi khiến chức năng không đáp ứng tiêu chí đã hứa là “yêu cầu mới” để đẩy sang đợt sau. Ngược lại, không tự hấp thụ mọi tiện ích bổ sung vào phạm vi cũ.

Có thể dùng một bản ghi ngắn:

```text
Yêu cầu thay đổi:
Lý do cần trước hạn:
So với phạm vi đã xác nhận:
Tác động tới đường găng và kiểm thử:
Các lựa chọn và hệ quả:
Đề xuất của đội:
Người quyết định và hạn quyết định:
Trạng thái chấp thuận:
Các hồ sơ, bên liên quan cần được cập nhật:
```

Mức độ đóng phạm vi nên tương xứng với rủi ro và thời gian còn lại. Một thay đổi rất nhỏ trên giao diện vẫn có thể gây ảnh hưởng lớn nếu nó làm đổi quyền truy cập hoặc dữ liệu. Không đánh giá tác động chỉ bằng số dòng mã.

## 9. Theo dõi tín hiệu sớm và thông báo nguy cơ trễ

Theo dõi tốt tập trung vào bằng chứng còn thiếu và thời gian hành động còn lại. Các tín hiệu hữu ích gồm:

- Phụ thuộc quan trọng chưa có người chịu trách nhiệm hoặc đã qua hạn.
- Chưa chạy được luồng đầu cuối trong môi trường đủ đại diện.
- Lỗi chặn luồng cốt lõi chưa có cách xử lý đáng tin cậy.
- Khách hàng chưa bố trí người hoặc thời gian nghiệm thu.
- Dự phòng trên chuỗi quyết định ngày giao đang bị dùng hết.
- Khối lượng công việc còn lại tăng sau khi làm rõ yêu cầu.
- Các điều kiện triển khai, hỗ trợ hoặc quay lại trạng thái ổn định chưa sẵn sàng.

Có thể dùng ba trạng thái, nhưng phải thống nhất cách hiểu:

- **Trong kiểm soát:** dự báo hiện tại còn nằm trong điều kiện đã thống nhất; có bằng chứng cho các giả định quan trọng.
- **Có rủi ro:** một điều kiện quan trọng có thể làm lỡ mốc; vẫn còn lựa chọn cụ thể nếu quyết định đúng lúc.
- **Không khả thi theo kế hoạch hiện tại:** dự báo đã vượt hạn hoặc thiếu điều kiện bắt buộc; cần thay đổi được phê duyệt.

Trạng thái cần đi cùng ngày cập nhật, lý do, chủ sở hữu và hành động tiếp theo. Màu sắc đơn lẻ không đủ để khách hàng hay lãnh đạo đưa quyết định.

### Nội dung của một cập nhật có ích

Một cập nhật nguy cơ trễ nên có năm phần:

1. Cam kết đang bị ảnh hưởng.
2. Dữ kiện mới và tác động dự kiến, tách khỏi suy đoán.
3. Việc đã thực hiện để giảm ảnh hưởng.
4. Các lựa chọn và quyết định cần trước thời điểm nào.
5. Thời điểm cập nhật tiếp theo, kể cả khi chưa có kết luận cuối cùng.

Không cần đợi chắc chắn sẽ trễ mới trao đổi. Nếu chờ đến lúc mọi phương án đã hết hiệu lực, người nhận không còn cơ hội cùng xử lý.

Không đổ trách nhiệm cho khách hàng trong thông báo. Có thể nêu dữ liệu đầu vào chưa sẵn sàng như một sự kiện và giải thích tác động. Việc xác định trách nhiệm theo thỏa thuận cần được xử lý đúng kênh, không thay thế cho kế hoạch khắc phục.

## 10. Sản phẩm mẫu: hồ sơ cam kết cho sản phẩm phân ca

Toàn bộ dữ kiện sau là ví dụ giả định để thực hành quyết định sản phẩm.

Một đội xây dựng công cụ phân ca cho chuỗi 12 cửa hàng. Khách hàng bắt đầu kỳ vận hành mới vào ngày 1/10. Hai bên đã xác nhận phạm vi phải dùng được trước 17:00 ngày 30/9, UTC+7:

- Quản lý tạo, sửa và gửi duyệt lịch.
- Người có quyền duyệt xem và duyệt lịch đúng phạm vi cửa hàng.
- Nhân viên xem lịch đã duyệt; có xuất CSV để hỗ trợ vận hành.
- Có tài khoản, dữ liệu và hướng dẫn cho 12 cửa hàng, tổng cộng 120 người dùng.
- Hoàn tất các kịch bản chấp nhận đã thống nhất, gồm kiểm tra phân quyền; không còn lỗi chặn luồng cốt lõi.

Tự tối ưu lịch, dự báo nhu cầu nhân sự và bộ báo cáo nâng cao không thuộc đợt này. Khách hàng chịu trách nhiệm cung cấp dữ liệu nhân viên đúng mẫu vào ngày 5/9 và bố trí đầu mối nghiệm thu. Phương án nhập bằng mẫu CSV đã kiểm tra được phép xem xét nhưng chưa tự động có hiệu lực.

### Diễn biến 1: dữ liệu có nguy cơ đến muộn

Đến lần kiểm tra ngày 3/9, đầu mối khách hàng cho biết dữ liệu có thể trễ ba ngày làm việc so với hạn 5/9. Đội xác nhận phụ thuộc này đang nằm trên chuỗi quyết định ngày giao; kế hoạch chỉ còn hai ngày làm việc dự phòng.

Cách xử lý phù hợp:

1. Ghi nhận đây là nguy cơ có căn cứ, không báo việc giao muộn như sự thật đã xảy ra.
2. Xác định phần nào vẫn làm được với dữ liệu mẫu và phần nào bắt buộc chờ dữ liệu thật.
3. Đánh giá lại kế hoạch nhập CSV, gồm nhân sự, kiểm tra định dạng, đối soát và bảo vệ dữ liệu.
4. Đặt hạn quyết định đủ sớm để phương án thay thế còn thực hiện được.
5. Thông báo tác động và lựa chọn cho các bên có thẩm quyền, thay vì chỉ cập nhật màu trên roadmap.

Nếu cuối cùng đầu vào trễ ba ngày, không có bước nào có thể rút ngắn hoặc chạy song song, thì hai ngày dự phòng không hấp thụ hết tác động. Đội phải trình bày phần vượt còn lại và xin quyết định, không tự chuyển toàn bộ rủi ro sang giai đoạn nghiệm thu.

### Diễn biến 2: có yêu cầu thêm báo cáo

Khách hàng muốn bổ sung năm báo cáo trước ngày 30/9. Lý do đưa ra là đội quản lý quen sử dụng báo cáo trong công cụ cũ.

PM cần kiểm tra:

- Báo cáo nào thật sự cần để vận hành ngay từ ngày 1/10?
- Dữ liệu có thể lấy từ bản xuất CSV đã cam kết hay không?
- Đây có phải một phần tiêu chí chấp nhận đã thống nhất nhưng đang bị bỏ sót?
- Nếu là phạm vi mới, phần nào phải đổi hoặc mốc nào bị ảnh hưởng?

Giả sử đánh giá cho thấy chỉ một bảng tổng hợp là cần ngay, bản xuất CSV đáp ứng được với hướng dẫn ngắn và không làm thay đổi tiêu chí chấp nhận. PM có thể đề xuất hướng dẫn cách sử dụng CSV cho nhu cầu trước mắt; bốn báo cáo còn lại được ghi nhận để khám phá và ưu tiên sau. Đề xuất cần được người có thẩm quyền và khách hàng xác nhận khi liên quan đến thay đổi điều kiện đã thống nhất.

Không hứa ngày làm bốn báo cáo còn lại chỉ để kết thúc cuộc trao đổi. Việc ghi nhận nhu cầu không đồng nghĩa đã cam kết triển khai.

### Ví dụ cập nhật gửi khách hàng

> Chào anh/chị, dữ liệu nhân viên cho 12 cửa hàng hiện có nguy cơ trễ ba ngày làm việc so với mốc 5/9. Nếu xảy ra và giữ nguyên cách triển khai hiện tại, hai ngày dự phòng sẽ không đủ để bảo vệ mốc sử dụng 30/9. Nhóm đang tiếp tục các phần dùng được dữ liệu mẫu và đánh giá phương án nhập bằng CSV đã kiểm tra. Đề xuất của nhóm là hai bên chốt phương án dữ liệu cùng đầu mối đối soát tại buổi trao đổi ngày 4/9, để còn thời gian chuẩn bị. Đây là phương án đề xuất, chưa thay đổi phạm vi hoặc mốc đã thống nhất. Nhóm sẽ gửi dự báo cập nhật sau buổi trao đổi.

Trong ví dụ, ngày 4/9 là mốc quyết định do đội đề xuất. Chỉ ghi là lịch đã chốt khi người tham gia đã xác nhận. Nội dung thực tế cần thay bằng dữ kiện đã kiểm tra và đi qua quy trình duyệt thông tin của tổ chức.

### Bộ đầu ra hoàn chỉnh của PM

Bộ đầu ra dưới đây áp dụng cho chính tình huống giả định 12 cửa hàng ở trên. Mã hồ sơ và phân công theo vai trò là thiết kế minh họa; không phải bằng chứng về một thỏa thuận có thật.

| Trường hồ sơ | Giá trị mẫu để các bên ra quyết định |
|---|---|
| Mã và phiên bản | CK-12, phiên bản gốc V1; giữ nguyên bản gốc khi có thay đổi |
| Kết quả và phạm vi | 120 người dùng tại 12 cửa hàng dùng luồng tạo, gửi duyệt, duyệt và xem lịch đã duyệt; có xuất CSV, tài khoản, dữ liệu và hướng dẫn |
| Mốc và cơ sở | Trước 17:00 ngày 30/9, UTC+7, để vận hành từ 1/10; ví dụ giả định đã được hai bên xác nhận |
| Loại trừ | Tự tối ưu lịch, dự báo nhân sự và báo cáo nâng cao; yêu cầu mới không tự vào V1 |
| Đầu vào | Dữ liệu nhân viên đúng mẫu trước 5/9 và đầu mối nghiệm thu do khách hàng cung cấp |
| Phân công | PM giữ hồ sơ; đầu mối kỹ thuật cập nhật đường găng; kiểm thử giữ bằng chứng; đầu mối khách hàng xác nhận dữ liệu và nghiệm thu |
| Tình trạng tại 3/9 | Có rủi ro: dữ liệu có thể trễ 3 ngày làm việc, trong khi dự phòng chỉ 2 ngày; chưa kết luận đã trễ |
| Quyết định cần có | Đề xuất chốt hướng xử lý dữ liệu vào 4/9; quản lý có thẩm quyền của đội duyệt khả thi/nguồn lực, khách hàng xác nhận phần thay đổi điều kiện của mình |
| Cập nhật tiếp theo | Sau buổi trao đổi 4/9 nếu được xác nhận; nếu chưa chốt được buổi trao đổi, PM vẫn gửi trạng thái và hạn cuối còn dùng được phương án thay thế |
| Điều kiện đóng | Bằng chứng đạt các tiêu chí bên dưới, xác nhận nghiệm thu theo thỏa thuận, mở đủ 12 cửa hàng và bàn giao hỗ trợ; không chỉ ghi “đã triển khai” |

**Tiêu chí chấp nhận mẫu (Given–When–Then):**

| Mã | Given — Điều kiện | When — Hành động | Then — Kết quả kiểm chứng |
|---|---|---|---|
| AC1 | Quản lý có quyền tạo lịch tại cửa hàng A, dữ liệu nhân viên A đã đối soát | Tạo, sửa và gửi duyệt một lịch có đủ thông tin hợp lệ | Lịch được lưu, có đúng trạng thái chờ duyệt và người duyệt được xem nội dung vừa gửi |
| AC2 | Người duyệt được phân công cho A, không được phân công cho B | Duyệt lịch A và thử mở hoặc duyệt lịch B bằng cả giao diện lẫn yêu cầu trực tiếp | Duyệt A thành công; truy cập trái quyền vào B bị từ chối, không tiết lộ nội dung hoặc thay đổi lịch B |
| AC3 | Nhân viên A đã đăng nhập, có cả lịch nháp và lịch được duyệt | Xem lịch làm việc | Chỉ thấy lịch đã duyệt thuộc phạm vi được phép; thay đổi ở bản nháp không xuất hiện như lịch chính thức |
| AC4 | Người xuất có quyền với cửa hàng A và một lịch đã duyệt | Xuất CSV | Tệp khớp lịch đã duyệt về nhân viên, ngày và ca; không chứa dữ liệu cửa hàng ngoài quyền |
| AC5 | Dữ liệu, tài khoản và hướng dẫn đã được chuẩn bị cho 12 cửa hàng, 120 người dùng | Đối soát danh sách triển khai và chạy kịch bản nghiệm thu đã thống nhất | Không thiếu cửa hàng hoặc tài khoản theo danh sách; bằng chứng AC1–AC4 được lưu, không còn lỗi chặn; đầu mối khách hàng xác nhận nghiệm thu theo thỏa thuận |

AC1–AC5 là tập mẫu cho ví dụ, không thay cho bộ tiêu chí đầy đủ của một sản phẩm thực tế. Các ngưỡng hiệu năng, môi trường và danh sách kiểm tra chi tiết phải được các bên xác nhận riêng.

**Bảng quyết định khi đầu vào thay đổi:**

| Điều kiện quan sát | Hành động và quyền quyết định | Ghi trên roadmap/hồ sơ |
|---|---|---|
| Dữ liệu đúng mẫu, đúng hạn; kiểm chứng còn trong cửa sổ | Tiếp tục V1, PM cập nhật bằng chứng với đầu mối kỹ thuật và kiểm thử | Trong kiểm soát kèm ngày cập nhật; vẫn chưa đóng cam kết trước nghiệm thu |
| Có nguy cơ trễ 3 ngày; CSV chưa kiểm chứng | Tiếp tục phần dùng dữ liệu mẫu; thử và đối soát CSV, xin quyết định khi phương án còn hiệu lực | Có rủi ro; nêu thiếu bằng chứng nào, ai bổ sung và hạn quyết định; không ghi CSV là đã được duyệt |
| CSV đã kiểm chứng đủ khối lượng, bảo vệ dữ liệu và rút ngắn đủ phần vượt; các bên đã chấp thuận | Dùng CSV với người nhập, người đối soát, giới hạn 120 người dùng và kiểm tra lại trước mở đủ 12 cửa hàng | Ghi phiên bản kế hoạch mới, người chấp thuận và điều kiện dừng; giữ mốc/phạm vi V1 nếu thực sự không đổi |
| CSV sai đối soát, không đủ tải hoặc không được chấp thuận | Không tự mở cho 3 cửa hàng rồi báo xong; trình thay đổi phạm vi hoặc ngày theo thẩm quyền | Không khả thi theo kế hoạch hiện tại nếu dữ liệu thực sự trễ và không còn phương án bù; lưu cả mốc gốc và thay đổi được chấp thuận |

**Khép kín kịch bản:** giả sử riêng cho nhánh minh họa, kiểm chứng CSV cho thấy có thể bù đủ một ngày vượt cửa sổ mà không cắt nghiệm thu; các bên đã chấp thuận phương án khi còn thời gian thực hiện. Người nhập và người đối soát tách vai trò, mọi dòng lỗi phải sửa trước khi mở tài khoản; sau nhập chỉ dùng dữ liệu đã xác nhận. Đội hoàn tất AC1–AC5, mở đủ 12 cửa hàng trước mốc gốc và lưu xác nhận nghiệm thu cùng nhật ký triển khai. PM mới chuyển CK-12 sang “đã cung cấp theo cam kết”, giữ biên bản chấp thuận CSV, bàn giao đầu mối hỗ trợ và đánh dấu quy trình nhập tạm đã kết thúc. Đây là kết quả của nhánh giả định, không phải lời khẳng định CSV luôn cứu được tiến độ.

**Ba điểm phân tích thiết kế:**

1. **Tách hồ sơ cam kết khỏi roadmap:** roadmap giữ giá trị, phạm vi và rủi ro; CK-12 giữ phiên bản, tiêu chí và thẩm quyền. Nhờ vậy một thay đổi màu không bị hiểu là đã thay đổi lời hứa.
2. **Nghiệm thu theo hành vi và phạm vi:** AC2, AC4 kiểm tra cả truy cập trái quyền; AC5 kiểm tra đủ 12 cửa hàng thay vì suy từ một lần dùng thử. Ngày giao không được bảo vệ bằng cách bỏ kiểm soát dữ liệu.
3. **Phương án tạm có điều kiện vào và ra:** CSV chỉ được dùng sau kiểm chứng và chấp thuận, rồi kết thúc sau đối soát. Điều này ngăn công việc thủ công vô chủ trở thành chi phí vận hành kéo dài.

**Ngoại lệ phải dừng:** nếu đến lúc đối soát cuối vẫn có dữ liệu sai hoặc AC2 thất bại, nhánh “đã hoàn tất” không có hiệu lực dù sắp tới hạn. PM ghi nhận bằng chứng lỗi, nêu phạm vi bị ảnh hưởng và trình lựa chọn; không tự bỏ cửa hàng, bỏ kiểm tra quyền hoặc lùi ngày trong hồ sơ gốc. Chỉ phiên bản được phê duyệt mới thay đổi cam kết.

## 11. Hoàn tất cam kết và học từ kết quả

Giao đúng ngày chưa đủ để kết luận quản lý cam kết tốt. Cần kiểm tra khách hàng đã nhận đúng khả năng sử dụng và đội có tạo thêm rủi ro hoặc chi phí vận hành không.

Trước khi đóng cam kết, xác nhận:

- Chức năng được cung cấp cho đúng phạm vi người dùng và môi trường đã thỏa thuận.
- Tiêu chí chấp nhận có bằng chứng; phần nghiệm thu của khách hàng đã hoàn tất nếu được yêu cầu.
- Hướng dẫn và đầu mối hỗ trợ đã sẵn sàng.
- Những phần bị loại trừ, việc tồn đọng và phương án tạm thời được ghi rõ.
- Mọi cam kết tiếp theo đã được tách riêng, không tự phát sinh từ cách diễn đạt mơ hồ.
- Hồ sơ cam kết và roadmap thể hiện kết quả thực tế, không chỉ ngày dự kiến cũ.

Có thể xem một số chỉ số để cải thiện quy trình:

| Chỉ số | Cách đọc có ích | Cảnh báo khi sử dụng |
|---|---|---|
| Tỷ lệ cam kết hoàn tất đúng hạn | Số cam kết đáp ứng đầy đủ điều kiện trước hạn chia cho số cam kết đến hạn trong kỳ | Phải định nghĩa thế nào là hoàn tất; không tính phần giao thiếu như thành công |
| Số lần đổi phạm vi hoặc mốc | Giúp tìm nguồn bất định và điểm yếu khi xác nhận lời hứa | Không phạt mọi thay đổi; có thay đổi là quyết định hợp lý để bảo vệ giá trị |
| Thời gian báo trước nguy cơ | Khoảng từ lúc thông báo nguy cơ đến hạn cam kết | Xem cùng bằng chứng phát hiện rủi ro, không khuyến khích cảnh báo chung chung |
| Lỗi và chi phí hỗ trợ sau giao | Cho thấy liệu việc giữ ngày có làm giảm chất lượng hoặc tăng việc thủ công | Cần quy tắc gắn lỗi, thời gian theo dõi và bối cảnh sử dụng |
| Mức sử dụng và hoàn thành công việc | Kiểm tra khách hàng có đạt mục đích của lần giao không | Giao đúng hạn không chứng minh quan hệ nhân quả với kết quả kinh doanh |

Giữ cả mốc ban đầu lẫn mốc sửa đổi đã được chấp thuận. Ví dụ, nếu một cam kết được thương lượng dời trước hạn, hãy báo rõ “đạt mốc sửa đổi” thay vì xóa mốc gốc để tạo cảm giác chưa từng thay đổi.

Sau lần giao, trao đổi ngắn về ba điều: giả định nào sai, tín hiệu nào xuất hiện sớm nhưng bị bỏ qua và thay đổi nào sẽ giúp lần cam kết sau tốt hơn. Ưu tiên sửa cơ chế làm việc, chẳng hạn yêu cầu dữ liệu mẫu trước khi chốt ngày, thay vì chỉ yêu cầu mọi người “ước lượng cẩn thận hơn”.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Biến câu “mong có trong tháng” thành hạn đã cam kết | Nhầm mong muốn với lời hứa; bán hàng và kỹ thuật dùng hai cơ sở khác nhau | Ghi “mục tiêu đang đánh giá”, xác minh người có thẩm quyền, phạm vi và bằng chứng xác nhận trước khi ghi “cam kết” |
| Báo hoàn thành vì đã đưa mã lên môi trường thật | Thiếu dữ liệu, tài khoản hoặc nghiệm thu nên khách hàng vẫn chưa dùng được | Thay “đã triển khai = xong” bằng tiêu chí người dùng, phạm vi, dữ liệu và xác nhận nghiệm thu theo thỏa thuận |
| Thêm báo cáo mới vào mốc cũ mà không thay việc nào | Không tính chi phí cơ hội; công việc tăng nhưng năng lực không đổi | Lập đánh giá tác động, nêu phần bị dời và xin quyết định; nếu chưa duyệt thì giữ yêu cầu ở trạng thái đề xuất |
| Lấy 2 ngày dự phòng bù độ trễ 3 ngày rồi vẫn báo trong hạn | Không cộng lại đường găng; phần vượt 1 ngày bị che giấu | Tính lại 18 + 3 = 21 ngày so với cửa sổ 20 ngày; chỉ đổi dự báo khi có biện pháp bù đã kiểm chứng |
| Chỉ đổi màu vàng trên roadmap và nói “đang theo dõi sát” | Không ai biết cần làm gì trước khi phương án hết hiệu lực | Ghi dữ kiện, phần cam kết bị ảnh hưởng, lựa chọn, người quyết định và hạn ra quyết định; hẹn lần cập nhật tiếp theo |
| Mở 3/12 cửa hàng rồi gọi là giao theo đợt và đóng cam kết | Đổi tên không làm thay đổi phạm vi đã thống nhất; 9 cửa hàng vẫn thiếu khả năng sử dụng | Tiếp tục ghi chưa hoàn thành V1; nếu muốn đổi phạm vi phải xin chấp thuận và lưu phiên bản mới trước khi coi đó là chuẩn nghiệm thu |
| Bỏ kiểm tra quyền hoặc dùng nhập thủ công không đối soát để kịp ngày | Chuyển rủi ro tiến độ thành rủi ro dữ liệu và hỗ trợ | Giữ điều kiện chất lượng; phương án thủ công phải có giới hạn, chủ sở hữu, đối soát, quyền truy cập và thời điểm dừng |

## Bài thực hành

Các bài độc lập dưới đây dùng dữ liệu giả định. Các thời lượng tính bằng ngày làm việc; không cần suy lịch nghỉ từ các mốc ngày/tháng.

### Bài 1. Phân loại trước khi đưa lên roadmap

**Đầu vào:** Bốn thông tin: (a) kinh doanh mong tính năng xuất hóa đơn có trong quý tới, chưa được đội đánh giá; (b) đội dự báo hoàn thành trong 4–6 tuần với giả định API đối tác ổn định; (c) khách hàng khai trương ngày 1/11, hoạt động mới không thể bắt đầu nếu thiếu kiểm kê và mốc này đã được xác minh; (d) người có thẩm quyền của hai bên đã xác nhận luồng nhập, kiểm kê và xuất báo cáo cho 5 kho dùng được trước 17:00 ngày 31/10, UTC+7.

**Đầu ra:** Lập bảng phân loại a–d, chỉ ra bằng chứng cần giữ, cách ghi trên roadmap và một điều chưa thể kết luận từ từng thông tin.

### Bài 2. Tính phần vượt và hạn quyết định

**Đầu vào:** Cửa sổ còn 22 ngày làm việc. Chuỗi bắt buộc tuần tự gồm cấu hình 4 ngày, tích hợp 7 ngày, kiểm thử 5 ngày, nghiệm thu 3 ngày và mở sử dụng 1 ngày. Đầu vào cấu hình có thể chậm 4 ngày; không thể chạy song song các bước này. Phương án thay thế phải chuẩn bị xong trước khi cấu hình bắt đầu và cần 3 ngày làm việc chuẩn bị. Gọi thời điểm dự kiến bắt đầu cấu hình là T0.

**Đầu ra:** Tính tổng chuỗi, dự phòng, phần vượt nếu độ trễ xảy ra; nêu trạng thái hiện tại và trạng thái khi độ trễ được xác nhận. Đặt hạn quyết định muộn nhất theo T0 và giải thích vì sao cần hành động trước khi có kết luận trễ chắc chắn.

### Bài 3. Xử lý yêu cầu và lỗi ở sát hạn

**Đầu vào:** V1 đã thống nhất mở cho 6 chi nhánh với nhập đơn, duyệt theo vai trò và nhật ký thao tác. Còn 6 ngày, kế hoạch hiện tại cần 5 ngày. Khách hàng muốn thêm biểu đồ doanh thu cần 3 ngày nối tiếp, chưa gồm trong tiêu chí. Đồng thời kiểm thử phát hiện người duyệt chi nhánh A xem được đơn B trái quyền. Chưa có đánh giá thời gian sửa lỗi. Kinh doanh đề nghị mở cho 2 chi nhánh và bỏ kiểm tra quyền để giữ ngày.

**Đầu ra:** Phân loại biểu đồ và lỗi; tính tác động riêng của biểu đồ khi chưa có lỗi; viết quyết định tạm thời cho cả hai đề xuất của kinh doanh và ba dữ kiện cần bổ sung. Nêu ai cần chấp thuận nếu đổi phạm vi và điều kiện nào không được bỏ.

### Bài 4. Tổng hợp bản quyết định và cập nhật khách hàng

Một đội đã cam kết cung cấp luồng phê duyệt đơn hàng cho tám khách hàng doanh nghiệp trước một ngày cố định. Phạm vi gồm tạo đơn, phê duyệt theo vai trò và nhật ký thao tác. Sau khi cam kết, bên cung cấp dịch vụ xác thực thông báo đầu vào tích hợp có thể chậm. Đồng thời, một khách hàng muốn thêm bảng điều khiển quản trị trước ngày giao.

**Dữ kiện bổ sung:** Mốc đã xác nhận là trước 17:00 ngày 20/12, UTC+7. Tại lần kiểm tra 10/12, chuỗi còn lại cần 7 ngày làm việc trong cửa sổ 8 ngày; độ trễ xác thực có thể thêm 2 ngày vào đường găng. Bảng điều khiển mới cần 3 ngày nối tiếp và không nằm trong tiêu chí gốc. Giải pháp xác thực thay thế chưa kiểm chứng, cần quyết định hướng xử lý trước 12:00 ngày 11/12 để còn thời gian đánh giá. PM đề xuất gửi cập nhật tiếp theo lúc 16:00 ngày 11/12. Chưa có thay đổi nào được phê duyệt.

**Đầu ra:** Chuẩn bị bản quyết định ngắn gồm:

1. Những thông tin cần xác minh để phân loại hạn chót và hiểu đúng trạng thái cam kết.
2. Những điều cần bổ sung để “cung cấp luồng phê duyệt” thành tiêu chí kiểm chứng được.
3. Tác động phụ thuộc xác thực tới chuỗi công việc, tín hiệu và hạn quyết định.
4. Cách đánh giá bảng điều khiển mới và người cần chấp thuận khi đổi phạm vi.
5. Hai lựa chọn kèm tác động tới khách hàng, chất lượng và roadmap.
6. Một cập nhật 100–150 từ, tách dữ kiện đã biết, dự báo và đề xuất chưa được xác nhận.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.**

| Thông tin | Phân loại và cách ghi | Bằng chứng cần giữ / điều chưa thể kết luận |
|---|---|---|
| a | Ngày mong muốn: “quý tới — đang đánh giá” | Giữ nhu cầu và nguồn đề xuất; chưa biết đội có khả năng thực hiện hay đã nhận lời |
| b | Dự báo: “4–6 tuần, phụ thuộc API” kèm ngày cập nhật | Giữ cơ sở ước lượng và kiểm chứng API; dự báo không phải bảo đảm chắc chắn |
| c | Mốc bắt buộc đã xác minh cho hoạt động của khách hàng | Giữ nguồn xác nhận khai trương và hậu quả; chưa suy ra đội đã hứa một phạm vi cụ thể |
| d | Cam kết đã xác nhận: phạm vi 5 kho, mốc giờ và múi giờ rõ | Giữ phiên bản xác nhận và người có thẩm quyền; vẫn cần tiêu chí nghiệm thu, đầu vào và kế hoạch khả thi |

Phân loại theo bằng chứng giúp tránh biến mong muốn thành nghĩa vụ hoặc nhầm sự kiện của khách hàng với một lời hứa của đội.

**Bài 2.** Tổng chuỗi = 4 + 7 + 5 + 3 + 1 = **20 ngày**; dự phòng = 22 − 20 = **2 ngày**. Nếu chậm 4 ngày thì cần 24 ngày, vượt cửa sổ **2 ngày**. Hiện tại ghi “có rủi ro” vì độ trễ chưa chắc xảy ra; khi trễ được xác nhận và không có phương án bù đã kiểm chứng, ghi “không khả thi theo kế hoạch hiện tại”. Muộn nhất phải quyết định tại **T0 trừ 3 ngày làm việc**, với giả định có thể bắt đầu chuẩn bị ngay sau quyết định; nếu cần thời gian duyệt hoặc huy động thì phải quyết định sớm hơn. Đợi đến T0 mới biết chắc sẽ làm mất phương án thay thế.

**Bài 3.** Biểu đồ là phạm vi mới; lỗi xem đơn trái quyền là lỗi so với tiêu chí đã cam kết, không được đẩy thành “yêu cầu thêm”. Chưa xét lỗi, thêm biểu đồ khiến 5 + 3 = **8 ngày**, vượt 6 ngày còn lại **2 ngày**. Tạm thời không nhận biểu đồ vào V1, không chấp nhận bỏ kiểm tra quyền, không coi mở 2/6 chi nhánh là hoàn thành. Cần bổ sung: (1) phạm vi dữ liệu/luồng bị lỗi và phương án cô lập; (2) thời lượng sửa và kiểm thử hồi quy; (3) khả năng mở đủ 6 chi nhánh cùng dự báo sau sửa. Người có quyền của tổ chức và đại diện khách hàng phải chấp thuận đổi ngày/phạm vi; bộ phận phụ trách chất lượng/bảo mật xác nhận điều kiện an toàn. Một phạm vi mới nhỏ hơn cũng phải đáp ứng kiểm soát quyền, không thể xin đổi phạm vi để hợp thức hóa lỗi dữ liệu.

**Bài 4.** Bản quyết định tham khảo:

1. Giữ bằng chứng xác nhận mốc 20/12 và phạm vi tám khách hàng; xác minh lý do ngày cố định, điều kiện đầu vào và ai có quyền duyệt thay đổi. Không tự suy từ “có thể chậm” thành “đã trễ”.
2. Ghi môi trường thật, tài khoản/dữ liệu, kịch bản tạo–duyệt đúng vai trò–xem nhật ký cho đủ tám khách hàng, người nghiệm thu và bằng chứng đạt; không chỉ ghi đã đưa mã lên máy chủ.
3. Dự phòng hiện tại = 8 − 7 = 1 ngày. Nếu xác thực trễ 2 ngày trên đường găng, cần 9 ngày và vượt 1 ngày. Theo dõi bằng chứng tích hợp, đặt quyết định trước 12:00 ngày 11/12; không coi giải pháp khác là khả thi trước kiểm chứng.
4. Bảng điều khiển là phạm vi mới. Ngay khi xác thực đúng hạn, thêm 3 ngày làm tổng thành 10 ngày, vượt cửa sổ 2 ngày; nếu cả hai rủi ro xảy ra thì thành 12 ngày, vượt 4 ngày. PM nêu chi phí cơ hội, đầu mối kỹ thuật kiểm chứng, người có thẩm quyền và khách hàng duyệt nếu đổi điều kiện đã thống nhất.
5. Lựa chọn A: giữ V1, chưa nhận bảng điều khiển; kiểm chứng phương án xác thực trước hạn quyết định, giữ toàn bộ kiểm tra vai trò/nhật ký. Lựa chọn B: nếu không có phương án an toàn, trình dời ngày hoặc thu hẹp phạm vi có chấp thuận, giữ lịch sử gốc. A còn cơ hội bảo vệ mục tiêu nhưng chưa chắc đạt; B tác động khách hàng và roadmap rõ ràng, không được tự gọi là giao đủ V1.
6. Cập nhật mẫu:

> Chào anh/chị, mốc đã thống nhất là trước 17:00 ngày 20/12, UTC+7, cho tám khách hàng. Ngày 10/12, đối tác báo đầu vào xác thực có thể chậm hai ngày làm việc; kế hoạch chỉ còn một ngày dự phòng. Nếu xảy ra, kế hoạch hiện tại vượt cửa sổ một ngày. Nhóm tiếp tục phần không bị chặn và kiểm chứng phương án thay thế, chưa xác nhận phương án này khả thi. Bảng điều khiển cần thêm ba ngày và chưa thuộc cam kết. Nhóm đề xuất giữ phạm vi gốc, quyết định hướng xử lý trước 12:00 ngày 11/12 và cập nhật lúc 16:00 cùng ngày. Chưa có thay đổi nào được phê duyệt.

Gợi ý tự đối chiếu: không bỏ vai trò hoặc nhật ký để bù thời gian; không mặc định mở cho một khách hàng là hoàn tất với tám khách hàng. Một phương án đáng tin cần chủ sở hữu, bằng chứng, hạn quyết định và cách thông báo, thay vì chỉ “cố gắng thêm” hoặc “theo dõi sát”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “mốc bắt buộc” và “cam kết với khách hàng” không đồng nghĩa?
2. Dự báo có độ tin cậy cao có tự trở thành lời hứa được phép gửi khách hàng không? Vì sao?
3. Vì sao đưa mã lên môi trường thật có thể chưa đáp ứng cam kết?
4. Khi một hạng mục ngoài đường găng chậm, ngày giao có luôn chậm tương ứng không?
5. Vì sao phương án thủ công cần cả giới hạn tải và thời điểm kết thúc?
6. Nếu hai bên đã chấp thuận lùi ngày, có nên xóa mốc gốc khỏi hồ sơ và báo “đúng hạn” không?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Mốc bắt buộc mô tả ràng buộc về thời gian và hậu quả; cam kết là lời hứa về phạm vi, điều kiện, thời hạn đã được xác nhận. Có thể tồn tại ràng buộc bên ngoài khi đội chưa hứa cung cấp gì, hoặc đội hứa một ngày không gắn sự kiện bắt buộc.
2. Không. Độ tin cậy hỗ trợ dự báo, còn quyền cam kết cần đánh giá rủi ro, điều kiện, phạm vi và phê duyệt đúng thẩm quyền; một con số tự tin không thay thế các bước này.
3. Người dùng có thể còn thiếu tài khoản, dữ liệu, hướng dẫn, kiểm tra quyền hoặc nghiệm thu. Cam kết phải đo khả năng sử dụng đã thống nhất, không chỉ hoạt động kỹ thuật.
4. Không nhất thiết. Phần việc đó có thể còn dự trữ thời gian và không chặn bước cuối; cần tính lại mạng phụ thuộc, vì khi dùng hết dự trữ nó có thể trở thành đường găng mới.
5. Giới hạn tải chứng minh phương án phù hợp khối lượng; thời điểm kết thúc và người chịu trách nhiệm tránh biến giải pháp tạm thành nợ vận hành vô hạn. Vẫn cần kiểm soát quyền và đối soát dữ liệu.
6. Không. Giữ cả mốc gốc, mốc sửa đổi, lý do và người chấp thuận; báo rõ “đạt mốc sửa đổi” để đo độ tin cậy của cam kết trung thực và học từ nguyên nhân thay đổi.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi ngày trên roadmap được gắn đúng loại: mong muốn, dự báo, mốc bắt buộc hoặc cam kết.
- [ ] Mốc cam kết có ngày, giờ, múi giờ, nguồn xác nhận và người có quyền chấp thuận.
- [ ] Phạm vi nêu đúng nhóm người dùng, số đơn vị triển khai, môi trường và phần loại trừ.
- [ ] Tiêu chí chấp nhận kiểm chứng được luồng đầu cuối, quyền truy cập và trạng thái khách hàng dùng được.
- [ ] Kế hoạch tính cả dữ liệu, tài khoản, kiểm thử, nghiệm thu, hỗ trợ và lịch sẵn sàng của các bên.
- [ ] Đường găng, đơn vị ngày làm việc và dự phòng được tính lại khi đầu vào hoặc phạm vi đổi.
- [ ] Mỗi phụ thuộc rủi ro có chủ sở hữu, bằng chứng phải đạt và hạn quyết định khi phương án còn hiệu lực.
- [ ] Yêu cầu mới được phân biệt với lỗi vi phạm tiêu chí gốc; tác động và công việc bị dời được ghi trước phê duyệt.
- [ ] Phương án tạm có kiểm chứng tải, đối soát, quyền truy cập, người vận hành và điều kiện kết thúc.
- [ ] Cập nhật nguy cơ tách dữ kiện, dự báo, lựa chọn, thẩm quyền và thời điểm cập nhật tiếp theo.
- [ ] Mọi thay đổi cam kết có xác nhận đúng thẩm quyền, giữ phiên bản gốc và cập nhật nhất quán hồ sơ/roadmap.
- [ ] Chỉ đóng cam kết sau khi có bằng chứng đúng phạm vi, tiêu chí và nghiệm thu; giao một phần không được ghi là hoàn tất.

## Kết luận

Quản lý mốc bắt buộc bắt đầu bằng việc xác minh điều gì thật sự cố định và khách hàng cần sử dụng được điều gì. Một cam kết đáng tin kết hợp phạm vi rõ, tiêu chí kiểm chứng, năng lực thực tế, phụ thuộc có chủ sở hữu và quyền quyết định minh bạch. Khi xuất hiện rủi ro, PM cần đưa ra lựa chọn khi vẫn còn thời gian hành động, đồng thời giữ lịch sử thay đổi và cập nhật trung thực cho khách hàng. Roadmap nhờ đó trở thành công cụ phối hợp quyết định, thay vì danh sách những ngày đội hy vọng sẽ đạt.

## Tài liệu tham khảo

- [Project Management Institute — Practice Standard for Scheduling](https://www.pmi.org/): Tra cứu tài liệu chuẩn lập lịch của PMI về quan hệ phụ thuộc, đường găng và phân tích thay đổi lịch; dùng cho phần tính khả thi và bảo vệ mốc bắt buộc. Tìm theo tên tài liệu tại trang chính thức.
- [Scrum Guides — The Scrum Guide](https://scrumguides.org/): Tra cứu các mục Sprint, Sprint Goal và Definition of Done để phân biệt đích cam kết, điều chỉnh phạm vi và điều kiện chất lượng; không dùng Sprint Goal như sự thay thế cho thỏa thuận với khách hàng.
- [Atlassian — Agile Coach, Product roadmaps](https://www.atlassian.com/): Tra cứu hướng dẫn chính thức về roadmap sản phẩm và truyền đạt ưu tiên/kỳ vọng với bên liên quan; dùng để tách roadmap định hướng khỏi kế hoạch giao hàng chi tiết. Tìm “Product roadmaps” trong Agile Coach.
