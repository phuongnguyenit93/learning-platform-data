# Thiết lập tiêu chí go/no-go, chủ sở hữu và phương án rollback

> **Trọng tâm bài học:** Chuyển quyết định ra mắt thành bộ tiêu chí có bằng chứng, chủ sở hữu và phương án trở về trạng thái an toàn. **Nguyên tắc cốt lõi:** Chỉ cho phép đúng hành động, phạm vi và thời hạn đã được duyệt; tỷ lệ đẹp hay lịch công bố không bù được điều kiện bắt buộc chưa đạt.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chuyển rủi ro ra mắt thành tiêu chí go/no-go có thể kiểm chứng.
- Tách điều kiện bắt buộc, điều kiện tiếp tục quan sát và mục tiêu học hỏi sau ra mắt.
- Giao một người chịu trách nhiệm cuối cùng cho từng quyết định quan trọng, cùng người thực thi và người thay thế.
- Thiết kế phương án rollback bao gồm trải nghiệm, dữ liệu, tác vụ nền và thông tin đã gửi ra ngoài.
- Viết biên bản quyết định đủ rõ để người trực vận hành hành động mà không phải suy đoán ý định của nhóm.

## 1. Bối cảnh và phạm vi áp dụng

Một chiến dịch ra mắt có thể đúng lịch nhưng vẫn gây thiệt hại nếu người dùng không hoàn thành được việc chính, dữ liệu bị ghi sai hoặc đội hỗ trợ không biết xử lý sự cố. Người quản lý sản phẩm cần biến câu hỏi “đã sẵn sàng chưa?” thành một quyết định có phạm vi, bằng chứng, người chịu trách nhiệm và đường lui khả thi.

Bài học này hướng dẫn cách chuẩn bị quyết định ra mắt trong quản lý sản phẩm: xác định điều kiện được mở, điều kiện phải dừng, ai có quyền quyết định và cách thu hẹp hoặc thu hồi thay đổi khi thực tế không giống giả thuyết. Các ngưỡng và số liệu minh họa bên dưới là giả định học tập, không phải chuẩn chung cho mọi sản phẩm.

Đầu ra thực tế là một hồ sơ ra mắt ngắn, dùng được trong buổi chốt và trong lúc có sự cố. Không cần một tài liệu dài nếu đội không tìm được ngưỡng dừng hoặc người có quyền tắt tính năng trong đó.

## 2. Phân biệt các quyết định thường bị gộp vào một chữ “go”

### 2.1. Đưa mã lên hệ thống, mở tính năng và công bố là ba việc khác nhau

Một bản thay đổi có thể đã được triển khai nhưng chưa hiển thị với khách hàng. Một tính năng có thể đã mở cho nhóm thử nghiệm nhưng chưa được giới thiệu rộng rãi. Vì vậy, quyết định cần chỉ rõ hành động nào được cho phép.

| Quyết định | Câu hỏi cần trả lời | Ví dụ phạm vi |
|---|---|---|
| Triển khai kỹ thuật | Bản thay đổi có thể chạy an toàn trên hệ thống đích không? | Triển khai máy chủ nhưng cờ tính năng vẫn tắt |
| Mở tiếp cận | Ai được sử dụng và trong giới hạn nào? | Năm cửa hàng thử nghiệm, chưa thêm cửa hàng mới |
| Mở rộng | Có đủ bằng chứng để tăng tiếp cận không? | Từ năm lên hai mươi cửa hàng |
| Công bố | Có thể tạo thêm nhu cầu mà sản phẩm và vận hành đáp ứng được không? | Gửi email giới thiệu tới khách hàng đủ điều kiện |

“Go cho thử nghiệm giới hạn” không tự động cho phép “go cho toàn bộ khách hàng”. Mỗi lần mở rộng phải có điểm kiểm tra tương ứng. Việc đã đặt lịch công bố cũng không thay thế bằng chứng sẵn sàng.

### 2.2. Go, no-go, hold và rollback

- **Go:** Cho phép thực hiện đúng phạm vi đã duyệt, trong cửa sổ thời gian và các điều kiện kiểm soát đã nêu.
- **No-go:** Không thực hiện bước mở hoặc mở rộng đang xét vì một điều kiện bắt buộc không đạt. Phải nêu điều gì cần thay đổi để xét lại.
- **Hold:** Tạm giữ nguyên phạm vi đang an toàn để chờ thêm dữ liệu hoặc xác minh. Hold phải có thời hạn, người xử lý và điểm xét lại, không phải chờ vô thời hạn.
- **Rollback:** Đưa hệ thống hoặc trải nghiệm về trạng thái an toàn hơn sau khi thay đổi đã được áp dụng. Trạng thái đó có thể là tắt tính năng, chuyển về luồng cũ, chỉ cho phép đọc hoặc giảm phạm vi, không nhất thiết là quay lại toàn bộ mã cũ.

Nếu phạm vi hiện tại đang gây hại, không được dùng “hold để quan sát” thay cho hành động giảm hại. Ví dụ, phát hiện đặt trùng lịch thật phải kích hoạt biện pháp chặn ghi mới; chỉ trì hoãn mở rộng là chưa đủ.

Một **go có điều kiện** chỉ hợp lệ khi điều kiện giới hạn rõ quyền hành động. “Mở cho năm cửa hàng trong hai giờ, không gửi chiến dịch, không mở thêm trước khi kiểm tra lại” là khả thi. “Cứ mở, nếu có vấn đề thì xử lý” không phải một điều kiện kiểm soát.

### Sơ đồ vòng quyết định và phản ứng

```mermaid
flowchart TD
    A["Chốt hành động và phạm vi xin phép"] --> B["Thu bằng chứng đúng bản và cấu hình"]
    B --> C{"Đã chạm ngưỡng khẩn cấp?"}
    C -->|Có| D["Người có quyền chặn tác động mới"]
    D --> E["Đối soát và xác nhận trạng thái an toàn"]
    E --> F["Khắc phục và xin duyệt lại phạm vi"]
    F --> B
    C -->|Không| G{"Đủ bằng chứng và điều kiện được duyệt?"}
    G -->|Không| H["NO-GO cho bước mới hoặc HOLD có hạn"]
    H --> B
    G -->|Có| I["GO đúng phạm vi và thời hạn"]
    I --> J["Theo dõi ngưỡng bảo vệ và điểm kiểm tra"]
    J -->|Chạm ngưỡng| D
    J -->|Hết cửa sổ hoặc xin mở rộng| B
```

Sơ đồ tách hai câu hỏi: có được thực hiện bước mới và phạm vi hiện tại có còn an toàn không. Một điều kiện bắt buộc không đạt dẫn tới no-go cho bước đang xét; thiếu bằng chứng có thể dẫn tới hold chỉ khi phạm vi hiện tại vẫn đủ điều kiện an toàn. Nhánh khẩn cấp luôn được ưu tiên hơn việc đợi đủ mẫu hay hoàn tất họp xét mở rộng.

## 3. Thiết kế tiêu chí từ rủi ro và hành trình người dùng

### 3.1. Bắt đầu từ điều có thể gây hại

Không lập tiêu chí chỉ bằng cách hỏi từng phòng ban đã làm xong việc chưa. Hãy đi qua hành trình quan trọng và hỏi:

1. Người dùng đang cố hoàn thành công việc gì?
2. Thất bại nào khiến họ mất dữ liệu, tiền, thời gian hoặc niềm tin?
3. Nhóm sẽ phát hiện thất bại đó qua bằng chứng nào?
4. Nhóm có thể ngăn hoặc thu hẹp thiệt hại trong bao lâu?
5. Có hệ quả nào không thể thu hồi bằng cách tắt tính năng?

Với tính năng đặt lịch, hành trình chính không kết thúc ở việc người dùng nhấn nút. Nó gồm kiểm tra chỗ còn trống, tạo một lịch hợp lệ, hiển thị kết quả nhất quán và giúp cửa hàng nhận biết lịch mới. Nếu chỉ đo lượt nhấn nút hoặc trang cảm ơn, nhóm có thể bỏ sót bản ghi trùng hay yêu cầu không được lưu.

### 3.2. Bao phủ đủ các mặt sẵn sàng

| Nhóm tiêu chí | Điều cần chứng minh | Ví dụ bằng chứng |
|---|---|---|
| Giá trị và phạm vi | Nhóm người dùng mục tiêu có thể hoàn thành việc cốt lõi; giới hạn được nói rõ | Kiểm thử hành trình, phản hồi thử nghiệm, danh sách trường hợp chưa hỗ trợ |
| Chức năng và tương thích | Luồng chính và các luồng lỗi đã được kiểm tra trên phạm vi hỗ trợ | Kết quả kiểm thử gắn với đúng bản phát hành và cấu hình |
| Dữ liệu và quyền truy cập | Không có rủi ro nghiêm trọng chưa xử lý về sai dữ liệu, lộ dữ liệu hoặc quyền vượt phạm vi | Đối soát bản ghi, kiểm tra quyền giữa các tài khoản, xác nhận của người phụ trách |
| Độ tin cậy và năng lực | Hệ thống chịu được mức tiếp cận dự kiến và phát hiện được suy giảm | Kiểm thử tải phù hợp, dashboard, cảnh báo đã thử |
| Đo lường | Chỉ số có định nghĩa, nguồn dữ liệu và độ trễ biết trước | Đối chiếu sự kiện với giao dịch thực, mẫu số và bộ lọc rõ |
| Vận hành và hỗ trợ | Có người trực, hướng dẫn xử lý, kênh tiếp nhận và khả năng giới hạn nhu cầu | Lịch trực, tài liệu hỗ trợ, diễn tập chuyển cấp |
| Khôi phục | Có thể trở về trạng thái an toàn, kể cả với dữ liệu mới tạo | Kết quả diễn tập rollback và đối soát sau diễn tập |
| Truyền thông và cam kết | Nội dung giới thiệu đúng khả năng và đúng đối tượng được mở | Bản thông điệp đã duyệt, danh sách nhận và cơ chế dừng chiến dịch |

Không phải sản phẩm nào cũng cần cùng lượng bằng chứng. Một thay đổi màu nút khác với chức năng chuyển tiền hoặc ghi dữ liệu dùng chung. Mức độ kiểm tra phải tương xứng với khả năng gây hại, khả năng phát hiện và khả năng đảo ngược.

### 3.3. Chia tiêu chí theo cách ra quyết định

**Điều kiện bắt buộc trước khi mở:** Không được thiếu ở phạm vi đang xét. Ví dụ: có người trực thực sự, kiểm soát quyền truy cập đạt yêu cầu, công cụ tắt tính năng hoạt động, không còn lỗi nghiêm trọng chưa xử lý trong luồng tạo lịch.

**Ngưỡng bảo vệ khi đã mở:** Dùng để quyết định giữ, mở rộng hoặc rollback trong vận hành. Ví dụ: tỷ lệ tạo lịch hợp lệ, độ trễ, số trường hợp ghi trùng và khối lượng yêu cầu hỗ trợ.

**Mục tiêu học hỏi hoặc kết quả sản phẩm:** Dùng để kiểm chứng giả thuyết giá trị. Ví dụ: người dùng có tự đặt lịch nhiều hơn không hoặc có quay lại sử dụng không. Một số mục tiêu cần nhiều ngày hoặc nhiều tuần mới đánh giá được.

Không ép một chỉ số dài hạn trở thành bằng chứng có sẵn ngay trước khi ra mắt. Ngược lại, cũng không để kỳ vọng tăng chuyển đổi bù trừ cho lỗi quyền truy cập hay dữ liệu sai. Các điều kiện an toàn bắt buộc không nên bị hòa tan trong một điểm “sẵn sàng tổng hợp”.

## 4. Viết tiêu chí đủ rõ để hai người đọc ra cùng một quyết định

### 4.1. Mỗi tiêu chí là một hợp đồng nhỏ

Một dòng tiêu chí nên có các thành phần sau:

- **Đối tượng và phạm vi:** Luồng nào, nhóm người dùng nào, phiên bản và cấu hình nào?
- **Chỉ số hoặc phép kiểm tra:** Định nghĩa đạt, thất bại và trường hợp chưa xác định.
- **Nguồn bằng chứng:** Dashboard, truy vấn, biên bản kiểm thử hoặc kết quả diễn tập nào?
- **Cửa sổ và độ mới:** Dữ liệu của khoảng thời gian nào, được cập nhật lúc nào?
- **Mức tiếp cận tối thiểu:** Cần bao nhiêu cơ hội sử dụng hoặc giao dịch để diễn giải chỉ số?
- **Quy tắc quyết định:** Ngưỡng đạt, ngưỡng dừng và cách xử lý thiếu dữ liệu.
- **Chủ sở hữu:** Ai xác nhận, ai phản ứng nếu không đạt?
- **Ngoại lệ:** Có được chấp nhận không, ai duyệt và hết hiệu lực khi nào?

Ví dụ yếu: “Không có lỗi lớn, hệ thống chạy ổn.”

Ví dụ rõ hơn: “Trước khi mở thêm cửa hàng, kỹ sư trực và QA xác nhận không có lỗi đặt trùng lịch còn mở trong phạm vi được hỗ trợ; kết quả kiểm thử và đối soát phải thuộc đúng bản phát hành đang xét. Một trường hợp đặt trùng đã xác nhận trong vận hành sẽ kích hoạt chặn ghi mới ở luồng mới và chuyển sang xử lý sự cố.”

Tiêu chí thứ hai vẫn cần điền tên người, bản phát hành, bằng chứng và thời điểm vào hồ sơ cụ thể, nhưng không buộc người trực tự định nghĩa lại từ ‘lỗi lớn’ khi sự cố xảy ra.

### 4.2. Định nghĩa mẫu số trước khi đặt ngưỡng

Giả sử theo dõi tỷ lệ tạo lịch hợp lệ:

> Tỷ lệ tạo lịch hợp lệ = số yêu cầu đủ điều kiện tạo được đúng một lịch hợp lệ trong thời hạn xử lý / tổng số yêu cầu tạo lịch đủ điều kiện.

Cần thống nhất thêm:

- Yêu cầu đủ điều kiện đã vượt qua kiểm tra dữ liệu đầu vào nào?
- Một người bấm lại có được tính là yêu cầu mới không? Dùng mã yêu cầu nghiệp vụ nào để chống đếm lặp?
- Thời hạn xử lý là bao lâu? Yêu cầu quá hạn nhưng sau đó thành công được báo riêng như thế nào?
- Một phản hồi thành công nhưng bản ghi bị trùng có bị loại khỏi tử số không?
- Yêu cầu thử của nhân viên và lưu lượng tự động được loại bằng cách nào?
- Yêu cầu chưa xác định kết quả nằm ở đâu? Không được âm thầm loại chúng để làm đẹp tỷ lệ.

Sự kiện giao diện hữu ích để hiểu hành vi, nhưng với thao tác ghi dữ liệu, kết quả phía hệ thống lưu trữ thường cần được đối soát. Nếu có sự kiện báo thành công nhưng không có bản ghi tương ứng, trạng thái không phải là “đạt vì dashboard xanh”.

### 4.3. Ghép ngưỡng tuyệt đối với mốc so sánh phù hợp

Ngưỡng tuyệt đối trả lời “mức này có chấp nhận được không?”. So sánh với mốc trước đó trả lời “thay đổi mới có làm tình hình xấu đi không?”. Có thể cần cả hai.

Ví dụ giả định: tỷ lệ hợp lệ phải ít nhất 99,0% và không thấp hơn mốc so sánh quá 0,5 **điểm phần trăm**. Từ 99,2% xuống 98,6% là giảm 0,6 điểm phần trăm, không phải giảm 0,6% theo nghĩa tương đối.

Mốc so sánh cần cùng cách đo và đủ tương đồng về nhóm người dùng, thời điểm, thiết bị, loại yêu cầu. Khi điều kiện khác biệt, phải ghi rõ giới hạn so sánh. Một nhóm khách thử nghiệm giàu kinh nghiệm không đại diện tự động cho mọi khách hàng.

### 4.4. Đặt quy tắc cho nhiễu và mẫu nhỏ

Một cửa sổ ngắn giúp phản ứng nhanh nhưng dễ dao động; một cửa sổ dài ổn định hơn nhưng có thể phản ứng chậm. Vì thế có thể kết hợp:

- Sự kiện nghiêm trọng riêng lẻ: phản ứng ngay khi xác nhận, không chờ đủ mẫu.
- Suy giảm tỷ lệ: xét trên cửa sổ có mẫu số tối thiểu và quy tắc duy trì đã chốt.
- Thiếu mẫu: không mở rộng; giữ phạm vi chỉ khi vẫn quan sát được và không có tín hiệu gây hại.
- Mất khả năng quan sát trọng yếu: áp dụng trạng thái an toàn đã định trước thay vì mặc định mọi thứ vẫn tốt.

Nếu muốn dùng “hai cửa sổ liên tiếp”, cần nói rõ là hai cửa sổ không chồng lấn hay hai lần đọc của cửa sổ trượt. Hai lần đọc gần nhau trên cùng dữ liệu không tạo ra hai bằng chứng độc lập.

Đạt ngưỡng trong vài trăm giao dịch chỉ là bằng chứng vận hành cho quyết định giới hạn. Nó không chứng minh một lỗi hiếm không thể xảy ra, cũng không đủ để kết luận tính năng đã nâng chuyển đổi. Với quyết định cần độ tin cậy thống kê, hãy định trước thiết kế đánh giá phù hợp; không chọn lại mẫu hoặc đổi ngưỡng sau khi thấy kết quả.

## 5. Giao quyền sở hữu để quyết định không bị mắc kẹt

### 5.1. Các vai trò tối thiểu

- **Người chịu trách nhiệm quyết định ra mắt:** Một cá nhân có quyền chấp nhận phạm vi và rủi ro kinh doanh trong giới hạn tổ chức cho phép. Có thể là trưởng sản phẩm hoặc người phụ trách đơn vị, không mặc định luôn là PM.
- **PM điều phối ra mắt:** Tổng hợp bằng chứng, làm rõ đánh đổi, cập nhật phạm vi, tổ chức buổi chốt và lưu quyết định. PM không tự ký thay cho chuyên môn chưa được xác nhận.
- **Chủ sở hữu từng tiêu chí:** Chịu trách nhiệm về định nghĩa và bằng chứng của tiêu chí đó, chẳng hạn kỹ thuật, QA, dữ liệu, bảo mật hoặc hỗ trợ.
- **Người chỉ huy sự cố:** Điều phối khi có sự cố, phân công xử lý, quyết định giảm phạm vi trong thẩm quyền đã được giao và giữ một dòng thông tin thống nhất.
- **Người thực thi rollback:** Có quyền truy cập thực tế, hiểu thao tác và có người thay thế nếu vắng mặt.
- **Người phụ trách truyền thông:** Dừng thông báo chưa gửi, điều chỉnh nội dung và thông tin cho đối tượng bị ảnh hưởng theo quy trình đã duyệt.

Tên một phòng ban không thay thế tên người. “Kỹ thuật xử lý” chưa cho biết ai đang trực, có quyền gì và liên lạc qua đâu.

### 5.2. Ma trận trách nhiệm minh họa

Trong bảng sau, A là người chịu trách nhiệm cuối cùng cho hoạt động; R là người thực hiện; C là người cần tham vấn. Một người có thể kiêm nhiều vai trò nếu thực sự đủ quyền và năng lực.

| Hoạt động | A | R | C |
|---|---|---|---|
| Chốt phạm vi và quyết định go/no-go | Người quyết định ra mắt | PM điều phối | Chủ sở hữu các tiêu chí |
| Xác nhận kiểm thử và lỗi còn mở | Phụ trách QA | Người kiểm thử được giao | Kỹ thuật, PM |
| Xác nhận vận hành và đường lui kỹ thuật | Phụ trách kỹ thuật | Kỹ sư trực | QA, chủ dữ liệu |
| Thực hiện giảm hại khi chạm ngưỡng khẩn cấp | Người chỉ huy sự cố | Kỹ sư trực | PM, chuyên gia liên quan |
| Xử lý dữ liệu và giao dịch bị ảnh hưởng | Chủ dữ liệu nghiệp vụ | Nhóm được giao đối soát | Kỹ thuật, hỗ trợ |
| Gửi thông tin về sự cố | Người phụ trách truyền thông sự cố | Người soạn/gửi được giao | Chỉ huy sự cố, PM, hỗ trợ |

Ở hồ sơ thật, thay chức danh bằng tên, kênh liên hệ, giờ trực và người dự phòng. Phân biệt người xác nhận chuyên môn với người chấp nhận rủi ro còn lại.

### 5.3. Quyền dừng phải được giao trước

Không nên đợi cuộc họp lãnh đạo khi một ngưỡng khẩn cấp đã được thỏa thuận. Hồ sơ cần nói rõ:

- Ai được tạm dừng mở rộng?
- Ai được tắt tính năng hoặc chặn ghi ngay khi điều kiện kích hoạt xảy ra?
- Ai phải được báo ngay sau hành động đó?
- Nếu người chính không phản hồi, sau bao lâu chuyển cho ai?
- Khi nào phải gọi chuyên gia bảo mật, dữ liệu hoặc pháp chế theo quy trình nội bộ?

Người quyết định ra mắt không được tự miễn các yêu cầu bắt buộc ngoài thẩm quyền, chẳng hạn nghĩa vụ pháp lý hoặc kiểm soát an toàn mà tổ chức quy định không được bỏ qua. Một ngoại lệ kinh doanh hợp lệ phải nêu rủi ro, biện pháp giảm hại, người chấp nhận, phạm vi và hạn hết hiệu lực; không được viết chung chung “lãnh đạo đã đồng ý”.

## 6. Thiết kế rollback như một phần của sản phẩm

### 6.1. Xác định trạng thái an toàn trước khi nói đến thao tác

Câu hỏi đầu tiên không phải “quay về bản nào?” mà là “người dùng và dữ liệu cần ở trạng thái nào để ngừng phát sinh thiệt hại?”.

Một số lựa chọn:

- Tắt giao diện hoặc cờ tính năng cho nhóm tiếp cận mới.
- Chặn yêu cầu ghi mới của luồng lỗi nhưng vẫn cho xem và quản lý dữ liệu đã tạo.
- Chuyển sang luồng cũ đã được kiểm tra tương thích.
- Giảm số khách hàng hoặc khu vực được phục vụ.
- Tạm dùng chế độ chỉ đọc hoặc quy trình hỗ trợ thủ công đã được chuẩn bị.

Tắt nút trên giao diện có thể chưa đủ nếu phiên đang mở, ứng dụng đã lưu cấu hình hoặc tích hợp khác vẫn gọi được thao tác. Phương án giảm hại phải bao phủ điểm thực thi có thể chặn hành động gây lỗi, không chỉ phần người dùng nhìn thấy.

### 6.2. Kiểm kê mọi thứ thay đổi và khả năng đảo ngược

| Lớp thay đổi | Rủi ro khi “quay lại” | Điều cần chuẩn bị |
|---|---|---|
| Giao diện và cấu hình | Phiên cũ vẫn tiếp tục; cấu hình đến các thiết bị không đồng thời | Kiểm tra hiệu lực tắt, thông báo phù hợp, xác nhận các phiên đang mở |
| Máy chủ và hợp đồng dữ liệu | Bản cũ không hiểu dữ liệu hoặc yêu cầu mới | Kiểm tra tương thích, giới hạn chức năng ở điểm xử lý an toàn |
| Cơ sở dữ liệu | Xóa cột hoặc đổi ý nghĩa dữ liệu khiến bản cũ không chạy được | Thiết kế chuyển đổi từng bước, trì hoãn phá bỏ cấu trúc cũ, kế hoạch đối soát |
| Tác vụ nền và hàng đợi | Công việc đã xếp vẫn chạy sau khi tắt tính năng | Quy tắc tạm dừng, phân loại, xử lý lại an toàn và tránh lặp |
| Dịch vụ ngoài | Thông báo hoặc giao dịch đã gửi không tự biến mất | Mã đối soát, quy trình bù trừ hoặc đính chính phù hợp |
| Truyền thông ra mắt | Email đã đến người nhận; lời hứa vẫn tạo nhu cầu | Dừng lượt gửi còn lại, sửa trang giới thiệu, thông báo điều chỉnh |
| Dữ liệu người dùng vừa tạo | Khôi phục bản sao cũ có thể làm mất dữ liệu mới | Bảo toàn bản ghi, sao lưu phù hợp, phục hồi có kiểm soát và kiểm tra sau phục hồi |

Đối với ứng dụng đã cài trên thiết bị, không thể giả định mọi người dùng sẽ lập tức quay về một phiên bản cũ. Phương án kiểm soát phía hệ thống và tương thích cần được cân nhắc từ trước.

### 6.3. Phân biệt rollback, phục hồi dữ liệu và sửa tiến

- **Rollback thay đổi:** Thu hồi mã, cấu hình hoặc khả năng truy cập mới.
- **Phục hồi dữ liệu:** Đưa dữ liệu về trạng thái đúng. Có thể cần đối soát từng giao dịch; không tự động đạt được khi quay lại mã cũ.
- **Sửa tiến:** Sửa lỗi trên trạng thái hiện tại thay vì quay lui, thường cần khi dữ liệu mới không tương thích với bản cũ.
- **Hành động bù trừ:** Xử lý hệ quả đã phát sinh, như xác minh và điều chỉnh lịch bị trùng hoặc gửi đính chính. Không được tự xóa dữ liệu chỉ để làm dashboard hết lỗi.

Khôi phục toàn bộ bản sao cơ sở dữ liệu là một hành động có thể gây mất các thay đổi hợp lệ sau thời điểm sao lưu. Không dùng nó như lựa chọn mặc định cho mọi sự cố ra mắt. Nếu cần phục hồi, phải hiểu phạm vi mất dữ liệu, thẩm quyền và cách bảo toàn các giao dịch hợp lệ.

### 6.4. Viết runbook đủ để thực thi và xác nhận

Runbook là hướng dẫn hành động khi điều kiện cụ thể xảy ra. Nó tối thiểu gồm:

1. Dấu hiệu kích hoạt và cách xác nhận nhanh, gồm cả hành động phòng ngừa khi nghi ngờ sự cố nghiêm trọng.
2. Người chỉ huy, người thực thi, người dự phòng và nơi ghi diễn biến.
3. Phạm vi cần dừng: mở rộng, ghi mới, tác vụ nền, chiến dịch hoặc toàn bộ tính năng.
4. Thứ tự thao tác theo các công cụ thực tế đã kiểm tra; không đưa lệnh chưa thử vào ca trực.
5. Xử lý giao dịch đang chạy, dữ liệu mới và công việc chờ xử lý.
6. Phép kiểm tra sau thao tác để chứng minh trạng thái an toàn đã đạt.
7. Điều kiện chuyển sang phương án khác nếu rollback không có hiệu lực.
8. Nội dung cần báo, người nhận và mốc cập nhật tiếp theo.
9. Điều kiện được đề nghị mở lại và người phê duyệt.

Có thể đặt mục tiêu giả định “chặn ghi mới trong năm phút từ lúc xác nhận sự cố”. Đây là mục tiêu phải được diễn tập và đo lại, không phải lời đảm bảo chỉ vì được ghi trong tài liệu. Thời gian đạt trạng thái an toàn khác với thời gian xử lý hết dữ liệu bị ảnh hưởng; cả hai đều cần người theo dõi.

### 6.5. Diễn tập trước ngày ra mắt

Diễn tập cần kiểm tra cả thao tác, quyền truy cập và kết quả. Một lần bấm cờ tính năng thành công chưa chứng minh rollback hoàn tất.

- Thử trên môi trường và phạm vi kiểm soát phù hợp, không tạo rủi ro không cần thiết cho khách hàng thật.
- Xác nhận luồng cũ vẫn đọc được dữ liệu do luồng mới tạo.
- Kiểm tra phiên đang mở và tác vụ đã nằm trong hàng đợi.
- Đo thời gian phát hiện, liên lạc và chặn tác động mới.
- Kiểm tra dashboard hoặc truy vấn sau thao tác cho thấy điều gì.
- Lưu giới hạn của cuộc diễn tập: phần nào chưa được kiểm tra, ai phải xác nhận tiếp.

Nếu phương án dự phòng cũng dùng đúng thành phần đang gây lỗi, nó có thể không phải đường lui độc lập. Cần ghi rõ phụ thuộc dùng chung để không hứa “chuyển về luồng cũ là hết lỗi” khi chưa có bằng chứng.

## 7. Tổ chức điểm chốt go/no-go

### Trước buổi chốt

PM gửi hồ sơ theo một thời hạn đã thống nhất, gồm phạm vi, phiên bản, các tiêu chí, bằng chứng mới nhất, rủi ro còn lại và đề xuất quyết định. Chủ sở hữu cập nhật trạng thái của mình bằng **đạt / không đạt / chưa đủ bằng chứng**, không chỉ đánh dấu đã đọc tài liệu.

Các thay đổi quan trọng sau khi kiểm thử, như sửa cách ghi dữ liệu hoặc đổi cấu hình quyền, có thể làm bằng chứng cũ hết giá trị. Phải xác định phần nào cần xác nhận lại. “Đã test tuần trước” không đủ nếu bản đang mở khác bản đã kiểm tra.

### Trong buổi chốt

1. Nhắc lại hành động đang xin phép và phạm vi tối đa.
2. Đi qua từng điều kiện bắt buộc chưa đạt hoặc chưa có bằng chứng trước.
3. Xem rủi ro còn lại, giới hạn quan sát và khả năng xử lý khi tăng tiếp cận.
4. Xác nhận người trực, người có quyền dừng và đường lui đã thử.
5. Ra quyết định, ghi điều kiện, hạn hiệu lực và điểm kiểm tra kế tiếp.

Không biểu quyết lấy đa số để lấn át một lỗi dữ liệu nghiêm trọng. Khi bất đồng, ghi rõ sự kiện, giả định và quyền quyết định; tránh biến việc bất đồng thành tranh luận ai “tự tin hơn”.

### Sau buổi chốt

Người thực thi chỉ mở đúng phạm vi được duyệt và xác nhận trạng thái thực tế. Nếu trễ quá cửa sổ, thay bản phát hành hoặc xuất hiện rủi ro mới, áp dụng quy tắc xét lại. Biên bản không phải giấy phép vô thời hạn.

Một biên bản tối thiểu có thể viết như sau:

```text
Quyết định: GO GIỚI HẠN / HOLD / NO-GO
Hành động và phạm vi được phép:
Phiên bản, cấu hình, nhóm tiếp cận:
Bằng chứng và thời điểm chốt:
Điều kiện chưa đạt hoặc ngoại lệ đã duyệt:
Người quyết định và người xác nhận chuyên môn:
Người trực, người dự phòng, quyền dừng:
Ngưỡng kích hoạt giảm phạm vi hoặc rollback:
Thời điểm hết hiệu lực và lần kiểm tra tiếp theo:
Điều kiện cần đạt để xét lại hoặc mở rộng:
```

## 8. Sản phẩm mẫu: hồ sơ go/no-go của Hẹn Gọn

### 8.1. Bối cảnh và giả định

Hẹn Gọn là sản phẩm giả định hỗ trợ cửa hàng dịch vụ quản lý lịch. Đội chuẩn bị mở trang đặt lịch mới nhằm giảm số bước khách phải thao tác. Luồng cũ vẫn hoạt động và dùng cùng kho lịch với luồng mới.

Phạm vi đang xin duyệt là mở cho **hai mươi cửa hàng**, sau một đợt thử với **năm cửa hàng**. Chưa gửi email quảng bá rộng. Mỗi cửa hàng chỉ thuộc một nhóm tiếp cận trong đợt này.

Để hồ sơ mẫu có thể đối chiếu đầu-cuối, đặt **T0** là thời điểm chốt bằng chứng, **HG-L1** là nhãn bản phát hành và **C1** là nhãn cấu hình đang xét. Các nhãn này chỉ dùng trong tình huống giả định; mọi bằng chứng ở mục 8.3 và diễn tập ở mục 8.4 đều gắn với HG-L1/C1, không phải một bản khác.

Các quy ước đo đã được chốt trước khi thử:

- Mỗi yêu cầu đủ điều kiện có một mã nghiệp vụ duy nhất; lần gửi lại cùng mã không tăng mẫu số.
- Yêu cầu có dữ liệu đầu vào hợp lệ và thuộc cửa hàng đang được mở mới được tính.
- Thành công là tạo đúng một lịch hợp lệ trong vòng ba mươi giây, xác nhận bằng dữ liệu máy chủ. Hết hạn vẫn chưa rõ kết quả thì không tính vào tử số, phải đối soát riêng.
- Mốc so sánh là 99,2% trên cùng định nghĩa đo của luồng cũ ở nhóm cửa hàng tương đồng. Đây là mốc vận hành tham khảo, không phải bằng chứng ngẫu nhiên hóa.
- Chỉ số thông báo xác nhận được đo riêng vì tạo lịch thành công chưa bảo đảm khách đã nhận thông báo.

### 8.2. Bộ tiêu chí đã thống nhất

| Mã | Điều kiện | Quy tắc quyết định | Chủ sở hữu |
|---|---|---|---|
| G1 | Kiểm thử và quyền truy cập | Luồng chính, lỗi và kiểm tra cách ly dữ liệu cửa hàng đạt trên đúng bản đang xét; không còn lỗi nghiêm trọng chưa xử lý | Mai, phụ trách QA |
| G2 | Dữ liệu lịch | Không có đặt trùng do hệ thống hoặc truy cập nhầm dữ liệu cửa hàng đã xác nhận | An, phụ trách kỹ thuật |
| G3 | Chất lượng tạo lịch | Trong hai giờ gần nhất phải có ít nhất 200 yêu cầu đủ điều kiện; tỷ lệ hợp lệ ít nhất 99,0% và không thấp hơn mốc 99,2% quá 0,5 điểm phần trăm | Dũng, phụ trách dữ liệu |
| G4 | Khả năng quan sát | Dashboard giao dịch và cảnh báo trọng yếu hoạt động; đối soát không có chênh lệch chưa giải thích | Dũng và kỹ sư trực xác nhận |
| G5 | Vận hành và đường lui | Có người trực, người dự phòng; diễn tập tắt ghi mới và đọc dữ liệu bằng luồng cũ đạt; hàng đợi có quy tắc xử lý | An và Hòa, phụ trách hỗ trợ |
| G6 | Thông báo xác nhận | Tỷ lệ yêu cầu gửi được nhà cung cấp chấp nhận ít nhất 99,0% trong cùng cửa sổ; không có lặp gửi chưa xử lý; chưa được gọi đây là tỷ lệ người nhận thực sự đọc hoặc nhận tin | Hòa |

Các ngưỡng này được chọn riêng cho bài tập. Khi áp dụng thật, cần căn cứ mức độ chấp nhận lỗi của khách hàng, năng lực hệ thống và dữ liệu lịch sử của sản phẩm.

Quy tắc đang vận hành cũng được định trước:

- Một trường hợp G2 vi phạm đã xác nhận: chặn ghi mới ở luồng mới ngay theo runbook, không chờ đủ 200 yêu cầu.
- Nếu nghi ngờ đáng tin cậy về lỗi G2 nhưng chưa xác nhận: tạm dừng mở rộng và áp dụng biện pháp phòng ngừa theo mức độ rủi ro do người chỉ huy sự cố quyết định, đồng thời xác minh khẩn cấp.
- G3 không đạt ở một cửa sổ đủ mẫu: không mở rộng và bắt đầu điều tra. Nếu không đạt ở hai cửa sổ mười lăm phút không chồng lấn liên tiếp, mỗi cửa sổ ít nhất 50 yêu cầu, chặn ghi mới và chuyển về trạng thái dự phòng. Quy tắc ngắn hạn này có ngưỡng tỷ lệ giống G3 nhưng không thay cửa sổ hai giờ dùng để xét mở rộng.
- Thiếu mẫu nhưng vẫn quan sát được: không mở rộng, hẹn lại điểm kiểm tra. Có thể tiếp tục nhóm nhỏ trong thời hạn được duyệt nếu không có tín hiệu gây hại.
- Mất đối soát trọng yếu quá mười phút: chặn ghi mới của luồng mới theo runbook. Đây là quy tắc giả định nhằm tránh vận hành mù, không phải ngưỡng dùng chung.

### 8.3. Bằng chứng tại điểm xét mở rộng

Trong hai giờ cuối của đợt thử:

- Có 240 yêu cầu đủ điều kiện, 238 yêu cầu tạo đúng một lịch hợp lệ trong hạn; hai yêu cầu thất bại đã được đối soát, không tạo bản ghi.
- Không có trường hợp đặt trùng hoặc truy cập sai cửa hàng được phát hiện qua các phép kiểm đã định; G1, G2 và G4 đạt theo bằng chứng hiện có.
- Nhà cung cấp chấp nhận 235 trên 238 yêu cầu gửi thông báo tương ứng với lịch hợp lệ; ba yêu cầu bị từ chối, không có gửi lặp.
- Lịch trực, thao tác tắt và kiểm tra luồng cũ đều đã được xác nhận; G5 đạt.

Tính G3:

> 238 / 240 × 100% ≈ 99,17%.
>
> Chênh so với mốc: 99,17% − 99,2% ≈ −0,03 điểm phần trăm.

G3 đạt ngưỡng vận hành của quyết định này và đủ 200 yêu cầu tối thiểu. Điều đó không cho phép kết luận luồng mới tốt hơn luồng cũ.

Tính G6:

> 235 / 238 × 100% ≈ 98,74%.

G6 không đạt mức 99,0%. Không dùng mẫu số 240 cho chỉ số này vì định nghĩa đang xét các yêu cầu thông báo gắn với 238 lịch hợp lệ; cũng không dùng tỷ lệ tạo lịch để che đi vấn đề gửi xác nhận.

**Quyết định phù hợp: NO-GO cho việc mở lên hai mươi cửa hàng.** Chủ sở hữu phải xử lý nguyên nhân từ chối thông báo và cung cấp bằng chứng mới theo tiêu chí đã chốt, không hạ ngưỡng sau khi thấy kết quả.

Việc tiếp tục năm cửa hàng là một quyết định riêng. Chỉ có thể GO GIỚI HẠN nếu người có thẩm quyền phê duyệt ngoại lệ G6 cho phạm vi đó, cửa hàng được thông tin về giới hạn, có cách xác nhận thay thế đã kiểm tra, hỗ trợ đủ năng lực và ngoại lệ có thời hạn. Nếu không bảo đảm các điều kiện này, phải ngừng nhận lịch mới qua luồng mới. Không được tự suy ra “chưa mở rộng” nghĩa là “cứ để nhóm cũ chạy”.

### 8.4. Phân công và đường lui của tình huống

Ví dụ phân công giả định:

- Lan là người quyết định phạm vi ra mắt; Nam là PM giữ hồ sơ và tổ chức điểm xét lại.
- An là người chỉ huy sự cố kỹ thuật, được giao quyền chặn ghi mới ngay khi ngưỡng khẩn cấp xảy ra.
- Bình là kỹ sư thực thi, Chi là người dự phòng; cả hai đã kiểm tra quyền thao tác.
- Dũng kiểm tra dữ liệu và phạm vi ảnh hưởng; Hòa điều phối hỗ trợ và thông tin tới cửa hàng.

Runbook ở mức sản phẩm:

1. Dừng mọi mở rộng và thông báo chưa gửi. Ghi thời điểm bắt đầu xử lý cùng nhóm cửa hàng chịu ảnh hưởng.
2. Chặn tạo lịch mới ở luồng mới tại điểm xử lý máy chủ; xác nhận cả phiên đang mở không tạo thêm lịch qua đường này.
3. Cho phép truy cập lịch đã tạo. Chỉ chuyển người dùng sang luồng cũ sau khi xác nhận luồng đó vẫn an toàn; nếu lỗi nằm ở thành phần chung, dùng phương án hạn chế ghi hoặc hỗ trợ thủ công đã chuẩn bị.
4. Phân loại các yêu cầu đang xử lý theo mã nghiệp vụ. Không cho người dùng gửi lại mù vì có thể tạo hai lịch cho cùng một nhu cầu.
5. Tạm dừng tác vụ liên quan có thể gây lỗi lặp; đối soát thông báo đã gửi, bị từ chối và chưa xử lý trước khi cho chạy lại.
6. Xác minh không còn ghi mới qua luồng bị tắt, các lịch hợp lệ vẫn xem được và không phát sinh thêm đặt trùng. Bảo toàn bằng chứng để điều tra.
7. Lập danh sách lịch cần xử lý nghiệp vụ. Nhóm hỗ trợ liên hệ theo quy trình đã duyệt; không xóa hàng loạt lịch hợp lệ.
8. Chỉ đề nghị mở lại sau khi xác định nguyên nhân, kiểm thử bản sửa, diễn tập lại phần đường lui bị tác động và được duyệt một phạm vi mới.

Runbook thật phải bổ sung các bước thao tác chính xác trong công cụ của đội. PM không cần tự viết mọi lệnh kỹ thuật nhưng phải kiểm tra rằng người thực thi đã có hướng dẫn, quyền truy cập và bằng chứng diễn tập.

### 8.5. Đầu ra hoàn chỉnh: biên bản và điều kiện xét lại

Bổ sung một giả định để chốt được quyết định cho cả phạm vi hiện tại: tại T0, hồ sơ **chưa có ngoại lệ G6 được Lan duyệt và chưa xác nhận cách thông báo thay thế**. Vì vậy, sản phẩm đầu ra không chỉ là câu “không mở rộng”, mà là biên bản quyết định mẫu sau:

```text
Hồ sơ: HG-L1/C1, bằng chứng chốt tại T0 cho cửa sổ hai giờ kết thúc ở T0.
Phạm vi xin mở: từ năm lên hai mươi cửa hàng; chưa gửi chiến dịch rộng.
Quyết định: NO-GO mở lên hai mươi cửa hàng vì G6 không đạt.
Kết quả: G1, G2, G4, G5 đạt theo bằng chứng; G3 = 238/240 = 99,17%; G6 = 235/238 = 98,74%.
Phạm vi năm cửa hàng: chưa đủ điều kiện tiếp tục nhận lịch mới do chưa có ngoại lệ G6.
Hành động: Bình chặn ghi mới qua luồng mới theo mục 8.4; Chi dự phòng; An điều phối.
Trạng thái đích: vẫn xem được lịch hợp lệ; chỉ dùng luồng cũ sau khi xác nhận an toàn.
Bảo toàn: Dũng đối soát lịch và mã yêu cầu; Hòa xử lý ba thông báo bị từ chối, không gửi lại mù.
Chủ quyết định mẫu: Lan; Nam lưu hồ sơ; Hòa chịu trách nhiệm khắc phục G6, phối hợp kỹ thuật.
Xác nhận sau thao tác: Bình kiểm tra cả phiên đang mở; Dũng kiểm tra không còn ghi qua luồng mới.
Điểm xét lại giả định: T0 cộng ba mươi phút để cập nhật tiến độ; không phải cam kết sửa xong.
Mở lại: chỉ sau bằng chứng mới đạt tiêu chí hoặc ngoại lệ hợp lệ cho nhóm giới hạn và quyết định mới của Lan.
```

Biên bản này là phương án quyết định dùng để học, không phải ghi nhận một hành động vận hành đã xảy ra. Nếu đến điểm xét lại mà G6 chưa được xử lý, trạng thái an toàn được duy trì; mốc cập nhật không tự tạo quyền mở lại. Nếu Lan duyệt ngoại lệ cho năm cửa hàng, phải điền đủ phiếu ở mục 9.2, xác nhận cách thông báo thay thế và hạn hiệu lực **trước** khi cho phép ghi mới; ngoại lệ đó vẫn không cho mở lên hai mươi cửa hàng.

### 8.6. Phân tích thiết kế và nhánh biên

1. **Tách G3 khỏi G6:** Một lịch hợp lệ và một thông báo được nhà cung cấp chấp nhận là hai kết quả khác nhau. Dùng hai mẫu số 240 và 238 giúp nhìn đúng điểm gãy, thay vì công nhận toàn bộ hành trình chỉ vì thao tác tạo lịch đạt ngưỡng.
2. **Tách quyền mở rộng khỏi quyền tiếp tục nhóm cũ:** No-go cho hai mươi cửa hàng không chứng minh năm cửa hàng an toàn. Biên bản ghi riêng phạm vi hiện tại để không vô tình kéo dài một ngoại lệ chưa được duyệt.
3. **Ưu tiên trạng thái dữ liệu thay cho quay mã:** Chặn ghi mới nhưng bảo toàn 238 lịch hợp lệ, phân loại yêu cầu đang dở và đối soát thông báo giúp tránh mất dữ liệu hoặc tạo lịch lặp. Đường lui bao gồm cả hậu quả đã ra ngoài hệ thống.
4. **Gắn bằng chứng và thẩm quyền với thời điểm:** HG-L1/C1 và T0 cho phép nhận biết khi thay đổi mới làm kết luận cũ hết hiệu lực. Bình thực thi trong quyền đã giao, còn Lan quyết định phạm vi mở lại; hai quyền không bị gộp.

**Trường hợp biên:** Nếu sau T0 phát hiện một lịch bị trùng do hệ thống, G2 kích hoạt xử lý sự cố ngay, kể cả tỷ lệ G3 vẫn trên 99,0%. Nếu luồng cũ cùng dùng thành phần gây lỗi, không chuyển ghi sang luồng cũ theo thói quen; giữ đọc dữ liệu an toàn và áp dụng phương án hạn chế ghi hoặc hỗ trợ thủ công đã được kiểm tra, rồi xác minh trạng thái đích. Nếu chưa xác nhận được nghi ngờ, dừng mở rộng và để An quyết định biện pháp phòng ngừa theo quy tắc ở mục 8.2, không kết luận “không có lỗi” vì thiếu xác nhận.

## 9. Mẫu hồ sơ có thể dùng lại

### 9.1. Bảng tiêu chí

| Mã | Rủi ro cần kiểm soát | Phạm vi, định nghĩa đo | Ngưỡng và cửa sổ | Bằng chứng, thời điểm | Chủ sở hữu | Đạt / không đạt / chưa đủ |
|---|---|---|---|---|---|---|
| G3 | Luồng mới làm giảm tỷ lệ tạo lịch hợp lệ | HG-L1/C1; yêu cầu nghiệp vụ duy nhất, đúng một lịch trong ba mươi giây | Hai giờ, ít nhất 200 yêu cầu; ít nhất 99,0%, giảm không quá 0,5 điểm phần trăm | Snapshot tại T0: 238/240 = 99,17%, mốc 99,2% | Dũng xác nhận; kỹ sư trực thực hiện khi cần giảm hại | Đạt cho tiêu chí này; không thay quyết định G6 |

Với mỗi dòng, ghi thêm hành động khi không đạt. Nếu hành động là rollback, dẫn tới đúng mục trong runbook thay vì chỉ ghi “báo kỹ thuật”.

### 9.2. Phiếu ngoại lệ

```text
Điều kiện xin ngoại lệ:
Rủi ro và nhóm người dùng có thể bị ảnh hưởng:
Lý do không xử lý xong trước khi mở:
Phạm vi tối đa và thời điểm hết hiệu lực:
Biện pháp giảm hại đã được kiểm tra:
Chỉ số theo dõi, chủ sở hữu và quyền dừng:
Người có thẩm quyền chấp nhận:
Điều kiện kết thúc ngoại lệ hoặc buộc dừng sớm:
```

Ngoại lệ phải được chấp nhận trước hành động liên quan. Không dùng phiếu để hợp thức hóa một lần mở ngoài phạm vi đã xảy ra.

### 9.3. Thẻ rollback ngắn cho ca trực

- **Khi nào kích hoạt:** Điều kiện cụ thể và nguồn kiểm tra.
- **Ai điều phối, ai làm, ai dự phòng:** Tên và kênh liên hệ.
- **Dừng điều gì trước:** Ghi mới, mở rộng, tác vụ hoặc chiến dịch nào.
- **Trở về đâu:** Trạng thái an toàn và giới hạn của trạng thái đó.
- **Dữ liệu, tác vụ đang dở xử lý thế nào:** Nơi đối soát và người chịu trách nhiệm.
- **Biết đã an toàn bằng cách nào:** Phép kiểm sau thao tác, không chỉ thông báo “đã tắt”.
- **Nếu không thành công:** Điểm chuyển cấp và phương án tiếp theo.
- **Ai được cho mở lại:** Điều kiện và thẩm quyền mới.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Dùng “đã hoàn thành” thay cho bằng chứng | Không biết làm xong có đáp ứng yêu cầu không | Gắn tiêu chí với kết quả kiểm tra và bản phát hành cụ thể |
| Gom mọi tiêu chí thành một điểm trung bình | Một lỗi dữ liệu nghiêm trọng bị che bởi nhiều hạng mục đạt | Giữ điều kiện bắt buộc riêng, không cho bù trừ |
| Chọn ngưỡng sau khi nhìn kết quả | Quyết định thiên về hợp thức hóa kế hoạch | Chốt trước và ghi lý do nếu thay đổi chính sách cho lần sau |
| Không định nghĩa thiếu dữ liệu | Dashboard trống bị hiểu nhầm là không có lỗi | Có trạng thái chưa đủ bằng chứng và hành động tương ứng |
| Bỏ qua phân đoạn | Chỉ số chung đẹp nhưng một nhóm bị hỏng luồng | Kiểm tra các nhóm quan trọng đã xác định trước |
| Nêu tên đội thay vì tên người | Không ai hành động hoặc hai người cùng ra lệnh | Giao cá nhân, người dự phòng và giới hạn thẩm quyền |
| Chỉ chuẩn bị quay lại mã cũ | Dữ liệu mới, hàng đợi và thông báo vẫn gây hại | Lập đường lui theo từng lớp tác động |
| Không thử quyền tắt tính năng | Kế hoạch không thực thi được trong ca trực | Kiểm tra quyền và diễn tập thực tế trong phạm vi an toàn |
| Để marketing tự mở lại chiến dịch | Nhu cầu tăng trước khi vận hành sẵn sàng | Tách quyền công bố và quyền mở tiếp cận, đồng bộ trạng thái |
| Mở lại vì “hết cảnh báo” | Chưa rõ nguyên nhân, lỗi tái diễn | Yêu cầu bằng chứng khắc phục, đối soát và duyệt lại phạm vi |

## Bài thực hành

Các bài là những đợt đánh giá độc lập, không cộng dồn mẫu giữa bài hoặc lấy dữ liệu từ sản phẩm mẫu để lấp chỗ thiếu. Tất cả số liệu và tên người bên dưới đều là giả định học tập.

### Bài 1. Kiểm tra một tiêu chí định lượng

Một luồng đăng ký có 400 yêu cầu đủ điều kiện trong hai giờ, trong đó 396 yêu cầu tạo đúng một tài khoản trong thời hạn. Bốn yêu cầu còn lại đã đối soát và không tạo bản ghi. Mốc so sánh cùng định nghĩa đo là 99,4%. Tiêu chí đã chốt là ít nhất 300 yêu cầu, tỷ lệ hợp lệ ít nhất 99,0% và không giảm quá 0,5 điểm phần trăm so với mốc. Hà là chủ dữ liệu; Minh là người quyết định ra mắt.

**Đầu ra:** Tính tỷ lệ và chênh lệch theo điểm phần trăm; kết luận riêng cho tiêu chí này; viết một câu giao trách nhiệm xác nhận. Nêu rõ có thể suy ra go cho toàn bộ đợt ra mắt từ tiêu chí này hay không.

### Bài 2. Không có mẫu nhưng dashboard xanh

Đội được phép thử cho năm cửa hàng đến 16:00. Tại 15:30, trong cửa sổ hai giờ vừa qua có 0 yêu cầu đủ điều kiện và 0 lịch được tạo; dashboard hiển thị màu xanh do không ghi nhận lỗi. Hệ thống thu thập dữ liệu đã được kiểm tra hoạt động, không có tín hiệu gây hại, người trực và đường lui đều sẵn sàng. Điều kiện mở thêm cửa hàng là ít nhất 200 yêu cầu và tỷ lệ hợp lệ ít nhất 99,0%; chưa có phê duyệt gia hạn sau 16:00.

**Đầu ra:** Phân loại tiêu chí, đề xuất hành động trước và tại 16:00, chỉ rõ người cần quyết định gia hạn và ba thông tin bắt buộc ghi trong bản cập nhật. Không tự thay tỷ lệ chưa xác định bằng 100%.

### Bài 3. Sự cố nhỏ về số lượng nhưng nghiêm trọng về dữ liệu

Một nhóm thử có 22 yêu cầu; đối soát xác nhận một yêu cầu đã tạo hai lịch. Quy tắc đã duyệt quy định một trường hợp đặt trùng do hệ thống phải chặn ghi mới ngay. Sơn là chỉ huy sự cố được quyền ra lệnh dừng; Vy thực thi; Lâm dự phòng. Luồng cũ dùng cùng bộ phận ghi đang bị nghi ngờ. Có hai yêu cầu còn đang xử lý và ba thông báo chưa gửi. Đội đã diễn tập trạng thái chỉ đọc bảo toàn lịch, nhưng chưa có bằng chứng luồng cũ an toàn trong sự cố này.

**Đầu ra:** Viết thứ tự 5–7 bước xử lý ở mức sản phẩm, nêu ai làm gì, trạng thái an toàn, cách xử lý yêu cầu/thông báo đang dở, phép kiểm sau thao tác và điều kiện mở lại. Giải thích vì sao không đợi đủ mẫu và không tự chuyển ghi sang luồng cũ.

### Bài 4. Tổng hợp hồ sơ xét mở rộng

Tiếp tục dùng sản phẩm giả định Hẹn Gọn. Trong một đợt thử khác, độc lập với số liệu ở mục 8, đội đang mở cho tám cửa hàng và xin tăng lên ba mươi cửa hàng.

Các điều kiện đã chốt:

- Không được có đặt trùng do hệ thống đã xác nhận. Nếu có một trường hợp, chặn ghi mới ở luồng mới ngay và mở xử lý sự cố.
- Trong hai giờ gần nhất phải có ít nhất 300 yêu cầu đủ điều kiện. Tỷ lệ tạo lịch hợp lệ tối thiểu 99,0%.
- Phải có kỹ sư trực và người dự phòng thực sự có quyền tắt.
- Luồng cũ đọc được dữ liệu mới trong diễn tập hôm trước, nhưng thay đổi máy chủ sau đó chưa được xác nhận lại.

Bằng chứng hiện tại:

- Có 250 yêu cầu đủ điều kiện, 249 yêu cầu tạo lịch hợp lệ; một yêu cầu thất bại, đã xác nhận không tạo bản ghi.
- Chưa phát hiện đặt trùng theo các phép kiểm hiện có.
- Kỹ sư chính đang trực; người dự phòng có tên trong lịch nhưng quyền thao tác đã hết hạn.
- Tỷ lệ được báo trên dashboard là 99,6%.

Hãy trả lời:

1. Có được mở lên ba mươi cửa hàng không? Nêu từng điều kiện đạt, không đạt hoặc chưa đủ bằng chứng.
2. Có thể kết luận rollback hiện đã sẵn sàng chỉ vì hôm trước diễn tập đạt không?
3. Ai cần chịu trách nhiệm cung cấp bằng chứng nào trước lần xét lại?
4. Viết một biên bản quyết định tối đa tám dòng, không tự bịa thời điểm xử lý xong.
5. Nếu ngay sau đó xác nhận một lịch trùng do hệ thống, hành động có phải đợi đủ 300 yêu cầu không?

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

Tỷ lệ hợp lệ = 396 / 400 × 100% = **99,0%**. Chênh lệch = 99,0% − 99,4% = **−0,4 điểm phần trăm**. Tiêu chí này đạt vì mẫu 400 ≥ 300, tỷ lệ bằng ngưỡng tối thiểu và mức giảm không vượt 0,5 điểm phần trăm; dấu bằng được chấp nhận bởi cụm “ít nhất”. Hà phải xác nhận nguồn đo, cửa sổ và kết quả đối soát cho Minh. Chưa thể kết luận go toàn bộ: còn phải xét các tiêu chí bắt buộc khác và đúng phạm vi xin duyệt, không được suy rộng một tỷ lệ đạt thành toàn bộ sản phẩm sẵn sàng.

### Bài 2

Tỷ lệ 0/0 **chưa xác định**, không phải 0% hay 100%; tiêu chí mở rộng **chưa đủ bằng chứng** vì chưa có 200 yêu cầu. Có thể hold trong phạm vi năm cửa hàng đến 16:00 theo phê duyệt hiện có, do khả năng quan sát và điều kiện an toàn vẫn đạt. PM ghi: (1) cửa sổ đo, mẫu 0 và định nghĩa tỷ lệ; (2) trạng thái năm cửa hàng cùng hạn 16:00; (3) chủ sở hữu thu thêm bằng chứng, điểm xét lại và yêu cầu gia hạn. Người có thẩm quyền quyết định ra mắt phải duyệt việc gia hạn. Nếu đến 16:00 chưa có quyết định mới, không tự kéo dài thử nghiệm: dừng tiếp nhận mới qua luồng thử theo đường lui đã duyệt, bảo toàn và cho xem lịch hiện có. Không bịa một mốc sửa xong hay ép tạo lưu lượng giả để đạt mẫu.

### Bài 3

1. Sơn kích hoạt xử lý sự cố và dừng mọi mở rộng; Vy là người thao tác, Lâm sẵn sàng thay thế. Một lỗi đặt trùng đã xác nhận đủ kích hoạt, không phụ thuộc mẫu tỷ lệ.
2. Vy chặn ghi mới tại điểm xử lý có hiệu lực với cả phiên đang mở; giữ trạng thái chỉ đọc đã diễn tập. Không chuyển ghi sang luồng cũ vì nó có thể dùng chung nguyên nhân lỗi.
3. Ghi mã và trạng thái hai yêu cầu đang xử lý, giữ bằng chứng lịch đã tạo; đối soát trước khi cho gửi lại để không tạo thêm lịch trùng.
4. Tạm giữ ba thông báo chưa gửi; phân loại thông báo gắn với lịch hợp lệ và lịch nghi trùng trước khi có phương án xử lý, không phát lại toàn bộ hàng đợi.
5. Vy kiểm tra không còn ghi mới qua luồng bị dừng, lịch hợp lệ vẫn đọc được; người được Sơn giao đối soát xác định phạm vi đặt trùng và các yêu cầu chưa rõ kết quả.
6. Sơn giao đầu mối hỗ trợ xử lý lịch ảnh hưởng theo quy trình được duyệt, không xóa hàng loạt để che lỗi. Chỉ xin mở lại sau khi xác định nguyên nhân, kiểm thử bản sửa, kiểm tra lại đường lui và có quyết định phạm vi mới từ người có thẩm quyền.

Thứ tự ưu tiên là chặn tác động mới rồi bảo toàn, đối soát và xác minh an toàn. Việc chỉ trì hoãn mở rộng không đủ giảm hại vì nhóm hiện tại đã có lỗi dữ liệu.

### Bài 4

1. **Không mở rộng.** Phép tính 249 / 250 = 99,6% là đúng, nhưng chưa đạt mẫu số tối thiểu 300. Ghi “chưa đủ bằng chứng cho quyết định mở rộng”, không ghi tiêu chí đã đạt chỉ vì tỷ lệ cao. Quyền của người dự phòng không đạt. Bằng chứng tương thích của đường lui chưa còn đủ giá trị cho bản máy chủ hiện tại.
2. Không. Cần xác định thay đổi mới có ảnh hưởng đường lui không và kiểm tra lại phần liên quan trên đúng cấu hình. Đồng thời phải khôi phục quyền dự phòng và xác nhận quyền đó hoạt động.
3. Chủ dữ liệu cung cấp cửa sổ đo và đối soát; phụ trách kỹ thuật xác nhận bản hiện tại, đường lui và quyền thực thi; QA cung cấp kết quả kiểm tra liên quan; PM tổng hợp; người có thẩm quyền quyết định lại phạm vi. Không chuyển trách nhiệm chuyên môn sang PM bằng một ô “đã theo dõi”.
4. Một câu trả lời phù hợp phải ghi no-go cho mở rộng, các blocker, người xử lý và điều kiện xét lại. Việc giữ tám cửa hàng cần được xét riêng: nếu chưa bảo đảm đường lui và người dự phòng, không tự mặc định tiếp tục; áp dụng phương án an toàn đã được phê duyệt trong lúc khắc phục.
5. Không chờ mẫu. Ngưỡng sự cố dữ liệu riêng lẻ đã bị chạm; người được giao quyền thực hiện chặn ghi và xử lý theo runbook. Ngưỡng 300 là điều kiện đánh giá tỷ lệ trước khi mở rộng, không phải điều kiện cho phép phản ứng với sự cố.

Một biên bản tám dòng có thể dùng để đối chiếu câu 4:

```text
Quyết định: NO-GO mở từ tám lên ba mươi cửa hàng trong đợt này.
Tỷ lệ: 249/250 = 99,6%; chưa đủ mẫu 300 yêu cầu trong hai giờ.
Dữ liệu: chưa phát hiện đặt trùng theo phép kiểm; tiếp tục đối soát.
Blocker: quyền người dự phòng hết hạn; đường lui chưa xác nhận lại sau thay đổi máy chủ.
Chủ dữ liệu bổ sung mẫu và đối soát; kỹ thuật khôi phục quyền, xác nhận bản và đường lui; QA kiểm tra phần liên quan.
Phạm vi tám cửa hàng: xét riêng, không tự coi được tiếp tục; áp dụng trạng thái an toàn đã được phê duyệt.
PM lưu hồ sơ, thu bằng chứng và tổ chức xét lại; không cam kết thời điểm khắc phục khi chưa biết.
Chỉ mở rộng sau đủ điều kiện và được người có thẩm quyền duyệt lại; lỗi đặt trùng kích hoạt chặn ghi ngay.
```

</details>

## Câu hỏi tự kiểm tra

1. Go cho triển khai máy chủ có tự cho phép mở tính năng và gửi chiến dịch quảng bá không? Vì sao?
2. Chủ sở hữu bằng chứng chuyên môn khác gì người quyết định chấp nhận rủi ro ra mắt?
3. Vì sao hai lần đọc gần nhau của cùng một cửa sổ trượt không tương đương hai cửa sổ không chồng lấn?
4. Dashboard xanh nhưng nguồn giao dịch chậm cập nhật có cho phép kết luận không có lỗi không? Điều gì cần được kiểm tra?
5. Tắt cờ tính năng có tự sửa lịch đã ghi sai hoặc thu hồi thông báo đã gửi không? Phân biệt hành động cần làm.
6. Đạt ngưỡng vận hành trước mở rộng có chứng minh tính năng làm tăng giá trị sản phẩm hay không? Cần loại bằng chứng nào khác?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không.** Triển khai, mở tiếp cận và công bố tạo ra những mức phơi nhiễm khác nhau. Quyết định phải ghi đúng hành động và nhóm được phép; mã đã chạy không tự cho phép tạo thêm nhu cầu.
2. Chủ chuyên môn xác nhận định nghĩa, chất lượng và giới hạn bằng chứng trong lĩnh vực của mình. Người quyết định chọn phạm vi và chấp nhận rủi ro còn lại trong thẩm quyền; họ không được biến một bằng chứng thiếu thành đạt hoặc tự miễn kiểm soát không được phép miễn.
3. Các lần đọc có thể dùng gần như cùng tập giao dịch nên không tạo ra hai quan sát độc lập. Quy tắc phải chỉ rõ ranh giới cửa sổ, mẫu số tối thiểu và tính chồng lấn để không kích hoạt hoặc bỏ qua dừng một cách tùy tiện.
4. **Không.** Màu xanh có thể chỉ phản ánh dữ liệu chưa tới. Cần kiểm tra độ trễ nguồn, lần cập nhật cuối, cảnh báo và đối soát giao dịch; nếu mất khả năng quan sát vượt ngưỡng đã chốt thì áp dụng trạng thái an toàn, không vận hành mù.
5. **Không.** Tắt tính năng chỉ thu hồi khả năng hoặc thay đổi mới trong phạm vi nó kiểm soát. Dữ liệu sai cần đối soát và phục hồi có kiểm soát; thông báo đã gửi cần hành động bù trừ hoặc đính chính phù hợp. Các việc này có chủ sở hữu riêng và phải bảo toàn giao dịch hợp lệ.
6. **Không.** Ngưỡng vận hành trả lời có đủ điều kiện cho một phạm vi tiếp cận, không đo đầy đủ tác động giá trị. Cần bằng chứng về hoàn thành công việc, sử dụng lại hoặc kết quả sản phẩm theo thời gian, với thiết kế so sánh phù hợp và giả thuyết chốt trước; không kết luận nhân quả từ một nhóm thử thuận tiện.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ nêu đúng hành động, nhóm tiếp cận tối đa, bản phát hành, cấu hình và thời hạn được xin duyệt; không gộp triển khai với công bố.
- [ ] Mỗi điều kiện bắt buộc có quy tắc đạt, không đạt, chưa đủ bằng chứng và hành động tương ứng; không bù trừ bằng điểm tổng hợp.
- [ ] Chỉ số có tử số, mẫu số, quy tắc loại trùng, thời hạn xử lý, nguồn đo, cửa sổ, mẫu tối thiểu và ngưỡng được chốt trước khi xem kết quả.
- [ ] Bằng chứng chỉ tới đúng bản/cấu hình, có thời điểm xác nhận; các thay đổi sau kiểm thử đã được đánh giá và kiểm tra lại phần bị ảnh hưởng.
- [ ] Có tên người quyết định, chủ từng tiêu chí, chỉ huy sự cố, người thực thi và dự phòng; quyền thao tác của người chính và dự phòng đã kiểm tra.
- [ ] Runbook có dấu hiệu kích hoạt, thứ tự thao tác, giới hạn thời gian, phương án khi đường lui thất bại và phép kiểm trạng thái an toàn sau thao tác.
- [ ] Diễn tập bao phủ dữ liệu mới, phiên đang mở, yêu cầu đang chạy và hàng đợi; không giả định tắt giao diện là đã chặn được mọi ghi mới.
- [ ] Dashboard, cảnh báo và đối soát trọng yếu đã được kiểm tra; mất quan sát hoặc thiếu mẫu có hành động rõ thay vì được coi là không có lỗi.
- [ ] Mọi ngoại lệ có người đủ thẩm quyền duyệt, phạm vi, giảm hại đã thử, hạn hiệu lực và quyền dừng; không miễn yêu cầu ngoài thẩm quyền.
- [ ] Biên bản tách quyết định mở rộng khỏi giữ nhóm hiện tại, ghi ai xử lý dữ liệu/thông báo, điểm xét lại và điều kiện duyệt mở lại; chiến dịch chưa gửi có cơ chế dừng.

## 10. Điều cần nhớ khi mang vào một lần ra mắt thật

Một quyết định go/no-go có chất lượng phải trả lời được năm câu hỏi: **mở điều gì, dựa trên bằng chứng nào, ai chịu trách nhiệm, khi nào phải dừng và trở về trạng thái nào**.

Định nghĩa tiêu chí trước khi thấy kết quả. Giao quyền dừng trước khi có sự cố. Kiểm tra đường lui trước khi mở rộng. Sau khi mở, theo dõi cả giá trị sản phẩm lẫn các ngưỡng bảo vệ; thành công của chiến dịch không thể thay thế việc người dùng hoàn thành công việc an toàn và đáng tin cậy.

## Tài liệu tham khảo

1. [Google SRE Book — Reliable Product Launches at Scale](https://sre.google/sre-book/reliable-product-launches/). Tra cứu cách tổ chức điều phối ra mắt, kiểm tra mức sẵn sàng và sử dụng checklist liên nhóm trước khi tăng tiếp cận.
2. [Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/). Tra cứu đánh giá một thay đổi trên phạm vi giới hạn, lựa chọn tín hiệu quan sát và quyết định có tiếp tục mở rộng hay không.
3. [Amazon Builders’ Library — Ensuring rollback safety during deployments](https://aws.amazon.com/builders-library/ensuring-rollback-safety-during-deployments/). Tra cứu rủi ro tương thích giữa phiên bản, dữ liệu đọc/ghi và cách kiểm tra khả năng quay lui trước triển khai.

Các nguồn trên cung cấp nguyên tắc vận hành; ngưỡng, tên người, nhãn bản và cửa sổ của Hẹn Gọn trong bài là quy ước học tập, không phải tiêu chuẩn do Google hoặc Amazon ban hành cho mọi sản phẩm.
