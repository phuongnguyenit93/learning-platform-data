# Xác định yêu cầu phi chức năng về hiệu năng, an toàn và khả dụng

> **Trọng tâm bài học:** Biến yêu cầu “nhanh, an toàn, luôn hoạt động” thành điều kiện chất lượng có phạm vi, ngưỡng đo và bằng chứng nghiệm thu rõ ràng. **Nguyên tắc cốt lõi:** Đánh giá trên hành trình có ý nghĩa với người dùng, không để số trung bình, thử lại hoặc giới hạn phép đo che mất lỗi; điều kiện bảo vệ dữ liệu không được bù bằng điểm hiệu năng tốt.

## Mục tiêu học tập

- Phân biệt yêu cầu chức năng, yêu cầu phi chức năng và ràng buộc giải pháp.
- Viết yêu cầu về hiệu năng, bảo vệ dữ liệu và tính sẵn sàng có phạm vi đo rõ ràng.
- Đọc đúng chỉ số phân vị, SLI, SLO, thời gian phục hồi và mức mất dữ liệu cho phép.
- Đưa yêu cầu chất lượng vào backlog, tiêu chí nghiệm thu và quyết định phát hành.
- Xử lý đánh đổi bằng tác động đến người dùng và bằng chứng thay vì các từ “nhanh”, “an toàn”, “ổn định”.

Một tính năng có thể làm đúng phép tính nhưng vẫn không tạo ra giá trị: người dùng chờ quá lâu, thấy dữ liệu không thuộc quyền của mình hoặc không gửi được công việc khi cần. Vì vậy, backlog cần mô tả cả chức năng và mức chất lượng mà sản phẩm phải duy trì trong những điều kiện cụ thể.

Trong quản lý sản phẩm, yêu cầu phi chức năng giúp chuyển lời hứa về trải nghiệm và mức rủi ro chấp nhận được thành điều kiện có thể thiết kế, kiểm chứng và theo dõi. Product Manager (PM) không tự chọn mọi giải pháp kỹ thuật. PM làm rõ điều gì quan trọng với người dùng, thống nhất ngưỡng với những người chịu trách nhiệm và bảo đảm các ngưỡng đó có chỗ trong quyết định ưu tiên, lộ trình, ra mắt và đo lường sau ra mắt.

## 1. Hiểu đúng yêu cầu phi chức năng

### 1.1. Chức năng và chất lượng luôn đi cùng nhau

Yêu cầu chức năng mô tả sản phẩm làm gì. Yêu cầu phi chức năng, thường viết tắt là NFR (*non-functional requirement*), mô tả chất lượng, giới hạn hoặc điều kiện mà sản phẩm phải đáp ứng khi thực hiện công việc đó.

| Loại phát biểu | Ví dụ | Điều còn phải làm rõ |
|---|---|---|
| Chức năng | Thành viên gửi được một phiếu công việc | Ai được gửi, dữ liệu nào hợp lệ, thế nào là gửi thành công? |
| Phi chức năng | 95% thao tác gửi hợp lệ hoàn tất trong 2 giây dưới tải đã thỏa thuận | Đo từ đâu đến đâu, tải bao nhiêu, đo trên môi trường nào? |
| Ràng buộc | Phải tích hợp hệ thống đăng nhập hiện có của doanh nghiệp | Vì sao đây là ràng buộc bắt buộc, ai xác nhận và ảnh hưởng đến phạm vi nào? |
| Giải pháp đề xuất | Dùng bộ nhớ đệm để giảm thời gian tải | Đây là một phương án, chưa phải kết quả chất lượng cần đạt |

Ranh giới không phải lúc nào cũng tuyệt đối. “Chủ sở hữu có thể thu hồi quyền truy cập” là một chức năng; yêu cầu việc thu hồi có hiệu lực trong thời hạn xác định là một thuộc tính chất lượng. Điều quan trọng hơn việc đặt nhãn là có người chịu trách nhiệm, có tiêu chí kiểm chứng và không bỏ sót hành vi cần xây dựng.

### 1.2. Ba nhóm chất lượng trong bài

- **Hiệu năng:** tốc độ phản hồi, lượng công việc xử lý được và tài nguyên sử dụng trong một điều kiện vận hành xác định.
- **An toàn và bảo mật:** ngăn truy cập hoặc thay đổi trái phép, giảm lộ lọt dữ liệu, tránh hành vi sản phẩm gây hại và hỗ trợ phát hiện, phục hồi khi có sự cố. Với sản phẩm liên quan đến sức khỏe, thiết bị vật lý hoặc quyết định rủi ro cao, an toàn còn cần quy trình chuyên môn riêng; các ví dụ phần mềm thông thường trong bài không thay thế việc đánh giá đó.
- **Khả dụng theo nghĩa tính sẵn sàng:** khả năng cung cấp hành trình cốt lõi khi người dùng cần. Trong bài, từ “khả dụng” dùng theo nghĩa này. Tính dễ sử dụng và khả năng tiếp cận là các thuộc tính quan trọng khác, nhưng không thể suy ra từ một chỉ số thời gian hoạt động.

Một dịch vụ trả lời nhanh bằng dữ liệu sai không đạt chất lượng. Một trang trạng thái báo máy chủ hoạt động cũng chưa chứng minh người dùng gửi phiếu thành công. Mọi chỉ số phải gắn với kết quả có ý nghĩa trong hành trình sử dụng.

### 1.3. Không đặt cùng một mức cho mọi phần của sản phẩm

Mức yêu cầu phụ thuộc vào hậu quả khi thất bại. Tải chậm một báo cáo tháng có thể chấp nhận được nếu người dùng nhận kết quả sau đó. Mất một phiếu vừa được báo là “đã lưu” có thể khiến họ bỏ sót công việc. Hiển thị nhầm tệp của doanh nghiệp khác là rủi ro không nên đánh đổi chỉ để tăng tốc.

Vì thế, hãy phân biệt:

1. **Điều kiện bắt buộc để phát hành:** không cho phép vượt qua chỉ bằng cách lấy điểm tốt của chỉ số khác bù vào.
2. **Mục tiêu chất lượng vận hành:** theo dõi trong một cửa sổ thời gian, có cách phản ứng khi không đạt.
3. **Mục tiêu cải thiện:** có thể phân kỳ theo giá trị tăng thêm và chi phí.

Đây là quyết định cần được thống nhất, không phải cách PM tự miễn trừ các rủi ro khó xử lý.

## 2. Khai thác yêu cầu từ vấn đề người dùng

### 2.1. Bắt đầu từ một tình huống thất bại cụ thể

Thay vì hỏi “hệ thống cần nhanh đến mức nào?”, hãy đi qua hành trình:

1. Người dùng đang làm việc gì, vào thời điểm nào?
2. Nếu phải chờ, họ bỏ cuộc sau bao lâu hoặc chuyển sang cách làm nào?
3. Nếu thao tác thất bại, họ có biết dữ liệu đã được lưu hay chưa?
4. Ai bị ảnh hưởng nếu dữ liệu bị xem, sửa hoặc xóa nhầm?
5. Khi một phụ thuộc ngừng hoạt động, công việc nào vẫn phải tiếp tục?
6. Cần bao lâu để phát hiện vấn đề, thông báo và khôi phục?
7. Dữ liệu có thể tạo lại được không, và mất bao nhiêu là không chấp nhận được?

Câu trả lời “không được mất dữ liệu” cần được phân tích tiếp. Dữ liệu người dùng vừa nhập nhưng chưa gửi khác với dữ liệu hệ thống đã xác nhận lưu thành công. Mỗi loại cần hành vi hiển thị, cam kết lưu trữ và cách kiểm chứng tương ứng.

### 2.2. Kết hợp các nguồn bằng chứng

| Nguồn | Tìm điều gì? | Tránh kết luận vội |
|---|---|---|
| Phỏng vấn, quan sát sử dụng | Điểm chờ gây gián đoạn, hậu quả của việc phải thử lại | Một ý kiến không đại diện cho mọi phân khúc |
| Phản hồi hỗ trợ | Dữ liệu mất, lỗi phân quyền, công việc không hoàn thành | Số vé ít chưa chắc lỗi ít; người dùng có thể bỏ đi |
| Dữ liệu vận hành hiện có | Phân bố độ trễ, lỗi theo tải, thời gian phục hồi | Số trung bình có thể che trải nghiệm xấu của một nhóm |
| Kế hoạch kinh doanh, ra mắt | Quy mô dự kiến, giờ cao điểm, nhóm khách hàng mới | Dự báo là giả định cần kiểm tra, không phải tải thực tế đã đo |
| Kỹ thuật, vận hành, bảo mật | Khả năng hiện có, phụ thuộc, rủi ro và giới hạn đo | Một giải pháp đang dùng chưa tự động trở thành yêu cầu |
| Người chịu trách nhiệm dữ liệu | Loại dữ liệu, quyền sử dụng, thời hạn giữ và xóa | Không suy ra nghĩa vụ pháp lý chỉ từ tên ngành |

Nếu chưa có dữ liệu, ghi rõ đây là **ngưỡng đề xuất để kiểm chứng**, kèm lý do, người cần xác nhận và thời điểm xem lại. Không biến con số được chọn cho bài tập thành chuẩn chung của thị trường.

### 2.3. Chốt phạm vi trước khi chốt con số

Những điều cần mô tả gồm:

- Vai trò người dùng và hành trình quan trọng.
- Khu vực, thiết bị, kết nối hoặc môi trường triển khai được hỗ trợ.
- Khối lượng dữ liệu: số bản ghi, kích thước tệp, số thành viên mỗi tổ chức.
- Tải: số phiên hoạt động, số thao tác mỗi giây, cơ cấu thao tác, thời gian cao điểm.
- Phụ thuộc: đăng nhập, lưu trữ, thông báo và các dịch vụ liên quan.
- Điều kiện bình thường, tải cao, gián đoạn và phục hồi.

“Sản phẩm phục vụ 100.000 tài khoản” chưa nói được tải xử lý. Số tài khoản đăng ký khác số người cùng hoạt động, và số người hoạt động khác số yêu cầu gửi đến trong một giây.

## 3. Một khuôn viết yêu cầu có thể nghiệm thu

Có thể dùng khung tình huống chất lượng sau:

> **Khi** một tác nhân thực hiện một hành động, **trong điều kiện** tải và môi trường đã xác định, **thành phần hoặc hành trình** phải tạo ra **phản hồi quan sát được**, đạt **ngưỡng đo** bằng **phương pháp kiểm chứng** đã thống nhất.

Một bản ghi nên đủ các thông tin sau, dù nằm trong công cụ backlog hay tài liệu đặc tả:

| Trường | Câu hỏi cần trả lời |
|---|---|
| Mã và tên | Yêu cầu nào đang được nói đến? |
| Lý do, giá trị | Người dùng hoặc hoạt động kinh doanh được bảo vệ như thế nào? |
| Phạm vi | Áp dụng cho hành trình, dữ liệu, vai trò và phiên bản nào? |
| Điều kiện | Tải, dữ liệu, thiết bị và phụ thuộc ở trạng thái nào? |
| Hành vi mong đợi | Người dùng quan sát thấy gì, hệ thống bảo đảm điều gì? |
| Chỉ số và ngưỡng | Đơn vị, phân vị hoặc tỷ lệ, mẫu số và cửa sổ đo là gì? |
| Khi không đạt | Chặn thao tác, báo lỗi, hoạt động giới hạn hay dừng phát hành? |
| Kiểm chứng | Dùng kiểm thử, phép đo hoặc diễn tập nào; bằng chứng nằm ở đâu? |
| Trách nhiệm | Ai quyết định ngưỡng, ai thực hiện, ai xác nhận và theo dõi? |
| Giả định và ngày xem lại | Điều gì chưa biết, sự kiện nào làm yêu cầu cần thay đổi? |

**Phát biểu yếu:** “Trang danh sách phải tải nhanh và an toàn.”

**Phát biểu tốt hơn:** “Với bộ dữ liệu 10.000 phiếu mỗi tổ chức trong môi trường kiểm thử đã ghi cấu hình, khi thành viên mở trang danh sách qua cấu hình kết nối thử nghiệm đã thống nhất, thời gian từ thao tác mở đến khi thấy 20 dòng đầu có thể tương tác phải có p95 không quá 2 giây. Các dòng và số đếm chỉ bao gồm dữ liệu vai trò đó được phép xem. Kết quả độ trễ và kết quả kiểm thử quyền được nghiệm thu riêng.”

Hai ý cuối nên có mã yêu cầu khác nhau để dễ sửa, phân công và xác định nguyên nhân không đạt. Không gộp mọi thuộc tính vào một tiêu chí dài đến mức một phần thất bại nhưng cả câu vẫn được đánh dấu hoàn tất.

## 4. Viết yêu cầu hiệu năng

### 4.1. Chọn điểm bắt đầu và kết thúc của phép đo

Một thao tác có thể có nhiều đồng hồ:

- **Từ góc nhìn người dùng:** từ khi nhấn “Gửi” đến khi thấy xác nhận và dữ liệu được hiển thị nhất quán.
- **Tại biên dịch vụ:** từ khi nhận yêu cầu hợp lệ đến khi trả phản hồi.
- **Bên trong dịch vụ:** thời gian truy vấn, xử lý hoặc chờ một phụ thuộc.

Đồng hồ bên trong hữu ích để tìm nguyên nhân, nhưng không thay thế đồng hồ trải nghiệm. “Máy chủ xử lý trong 300 ms” không có nghĩa người dùng nhận kết quả trong 300 ms.

Nếu hệ thống chỉ nhận việc vào hàng đợi, phản hồi “đã tiếp nhận” cần khác “đã xử lý xong”. Đo cả thời gian tiếp nhận và thời gian công việc thực sự hoàn tất khi người dùng quan tâm đến cả hai.

### 4.2. Dùng phân vị, không chỉ số trung bình

p95 là giá trị tại phân vị thứ 95 của các quan sát: khoảng 95% giá trị nằm tại hoặc dưới ngưỡng này. p99 cho thấy phần đuôi chậm hơn. Cách nội suy phân vị có thể khác giữa các công cụ, vì vậy nên dùng nhất quán một cách tính trong báo cáo nghiệm thu và theo dõi.

Ví dụ: trong 1.000 lượt gửi, có 950 lượt mất 1 giây và 50 lượt mất 10 giây. Trung bình là:

```text
(950 × 1 + 50 × 10) / 1.000 = 1,45 giây
```

Số trung bình dưới 2 giây che đi 50 trải nghiệm chờ 10 giây. Theo cách lấy hạng gần nhất trong tập đã sắp xếp, p95 là 1 giây nhưng p99 là 10 giây. Vì vậy, ngay cả p95 tốt cũng chưa đủ nếu phần đuôi còn lại gây tổn hại đáng kể.

Không tính lỗi thành “nhanh”: một phản hồi lỗi sau 50 ms không phải là giao dịch thành công trong 50 ms. Nếu báo cáo độ trễ chỉ trên giao dịch thành công, phải ghi rõ phạm vi và báo cáo tỷ lệ lỗi riêng trên toàn bộ giao dịch hợp lệ. Nếu không, hệ thống có thể trông nhanh hơn khi nó làm thất bại các yêu cầu chậm.

### 4.3. Đặc tả tải thay vì chỉ ghi “nhiều người dùng”

Một hồ sơ tải cần nêu:

- Tần suất thao tác theo thời gian, gồm tăng tải đột ngột nếu có.
- Loại thao tác, kích thước dữ liệu, tỷ lệ đọc và ghi.
- Thời gian làm nóng, thời gian đo, trạng thái bộ nhớ đệm.
- Cách tạo tải và giới hạn của công cụ phát tải.
- Điều kiện môi trường, dữ liệu và các phụ thuộc.
- Cách xử lý timeout, hủy yêu cầu, thử lại và mẫu thiếu.

Tải kiểm thử quá nhẹ không chứng minh khả năng chịu tải dự kiến. Ngược lại, kết quả trên một môi trường nhỏ hơn môi trường thật phải được giải thích, không nhân tỷ lệ tuyến tính rồi coi đó là bằng chứng chắc chắn.

### 4.4. Ví dụ tiêu chí hiệu năng

> **PERF-01, ngưỡng giả định cho bài học:** trong môi trường kiểm thử được ghi cấu hình, với bộ dữ liệu đại diện và 300 phiên hợp lệ, duy trì 30 thao tác gửi phiếu mỗi giây trong 30 phút sau 10 phút làm nóng. Với các thao tác thành công, thời gian từ nhấn “Gửi” đến xác nhận đã lưu có p95 ≤ 2 giây và p99 ≤ 4 giây. Tỷ lệ thao tác hợp lệ không hoàn tất thành công trong 5 giây ≤ 0,1% trên toàn bộ thao tác hợp lệ. Báo cáo đầy đủ số mẫu, timeout, lỗi và mức tài nguyên để nhóm kỹ thuật đánh giá dư địa tải.

Đây là ví dụ cách viết, không phải ngưỡng áp dụng cho mọi sản phẩm. Nếu bộ phát tải không thực sự tạo tương tác giao diện, nó không chứng minh được thời gian từ thao tác người dùng; cần phép đo giao diện tương ứng hoặc phải đổi tên chỉ số thành độ trễ tại biên dịch vụ.

## 5. Viết yêu cầu an toàn và bảo mật theo hướng phòng vệ

### 5.1. Bắt đầu từ tài sản và hậu quả

PM phối hợp với kỹ thuật và người phụ trách bảo mật để xác định:

- **Tài sản:** nội dung phiếu, tệp đính kèm, thông tin tài khoản, dữ liệu cấu hình, nhật ký.
- **Chủ thể:** thành viên, quản trị tổ chức, nhân sự vận hành, dịch vụ tích hợp.
- **Ranh giới quyền:** cá nhân nào, nhóm nào, tổ chức nào được thực hiện hành động nào.
- **Hậu quả:** xem sai dữ liệu, sửa sai nội dung, mất quyền truy cập, mất dấu thay đổi hoặc khôi phục không được.

Không cần mô tả cách tấn công để viết một yêu cầu phòng vệ tốt. Có thể dùng các tình huống được phép kiểm thử trong môi trường cô lập, với tài khoản và dữ liệu tổng hợp.

### 5.2. Chuyển “an toàn” thành các yêu cầu cụ thể

| Khía cạnh | Câu hỏi sản phẩm | Ví dụ yêu cầu hoặc bằng chứng |
|---|---|---|
| Bảo mật thông tin | Ai được thấy trường dữ liệu nào? | Ma trận vai trò, hành động và dữ liệu; kiểm thử mọi ô liên quan |
| Toàn vẹn | Ai được sửa, thay đổi có truy vết được không? | Chỉ vai trò được phép mới sửa trạng thái; lưu dấu thay đổi cần thiết |
| Bảo vệ dữ liệu | Thu thập và lưu bao nhiêu là đủ? | Danh mục dữ liệu, mục đích, thời hạn giữ và cách xóa đã được xác nhận |
| Bảo vệ phiên truy cập | Khi mất quyền thì bao lâu không còn truy cập? | Yêu cầu hiệu lực thu hồi ở phía dịch vụ, gồm cả giao diện và truy cập trực tiếp |
| Khả năng điều tra | Có nhận biết hành vi quản trị quan trọng không? | Sự kiện gồm người thực hiện, tổ chức, hành động, thời điểm và kết quả; quyền đọc log bị giới hạn |
| Giảm sai sót gây hại | Người dùng có thể vô tình làm mất nhiều dữ liệu không? | Luồng xác nhận rõ đối tượng và tác động; phục hồi nếu sản phẩm cam kết hỗ trợ |

Việc mã hóa, quản lý khóa và giao thức bảo vệ là phần phải được người có chuyên môn thiết kế, đánh giá. Yêu cầu sản phẩm cần nói rõ loại dữ liệu, phạm vi bảo vệ và bằng chứng cần có; không dùng một câu “đã mã hóa” để thay cho kiểm soát quyền hoặc quản lý dữ liệu.

### 5.3. Một yêu cầu phân quyền có thể kiểm chứng

> **SEC-01:** dữ liệu phiếu, tệp, số đếm và kết quả tìm kiếm của tổ chức A không được hiển thị cho tài khoản chỉ có quyền ở tổ chức B. Quyền phải được kiểm tra tại dịch vụ, không chỉ bằng việc ẩn nút trên giao diện. Ma trận kiểm thử dùng hai tổ chức và các vai trò đã định nghĩa, gồm trường hợp được phép và bị từ chối, được chạy trong môi trường thử nghiệm với dữ liệu tổng hợp. Mọi trường hợp trong ma trận phải đạt; phát hiện truy cập chéo tổ chức là điều kiện dừng phát hành.

Nêu rõ mã lỗi hoặc hành vi giao diện nếu chúng ảnh hưởng đến trải nghiệm hoặc tiết lộ thông tin. Ví dụ, khi bị từ chối, phản hồi không được chứa nội dung phiếu hoặc tên tệp ngoài phạm vi quyền. Không cần chỉ dẫn khai thác hệ thống thật để chứng minh tiêu chí này.

**Phạm vi của bằng chứng:** tất cả ca trong ma trận vượt qua không chứng minh sản phẩm không còn bất kỳ lỗ hổng nào. Nó chỉ chứng minh các tình huống đã định nghĩa đạt trên phiên bản và môi trường đã kiểm tra. Rủi ro còn lại, phạm vi đánh giá chuyên sâu và người chấp nhận rủi ro phải được ghi riêng.

### 5.4. Không dùng tỷ lệ để hợp thức hóa lộ dữ liệu

“99,9% lượt truy cập tuân thủ phân quyền” là cách đặt mục tiêu sai nếu ngụ ý một phần truy cập trái phép được xem là chấp nhận được. Với một bất biến như cách ly tổ chức, yêu cầu là không cho phép truy cập ngoài quyền; bằng chứng kiểm thử có phạm vi và sự cố thực tế phải được xử lý theo mức rủi ro.

Tương tự, không đánh đổi ghi log có kiểm soát thành ghi toàn bộ nội dung người dùng. Một yêu cầu quan sát tốt xác định thông tin cần thiết để điều tra và cấm đưa bí mật xác thực hoặc nội dung nhạy cảm không cần thiết vào log. Quyền truy cập và thời hạn lưu log cũng thuộc phạm vi cần làm rõ.

## 6. Viết yêu cầu khả dụng và phục hồi

### 6.1. Đo hành trình, không chỉ đo máy chủ

Một định nghĩa thực dụng về chỉ số tính sẵn sàng dựa trên thao tác là:

```text
SLI thành công = số thao tác hợp lệ đạt định nghĩa “tốt”
                / tổng số thao tác hợp lệ trong phạm vi đo
```

Cần định nghĩa “hợp lệ”, “tốt”, nguồn đo và cách xử lý thao tác thử lại. Không được loại lỗi hệ thống hoặc lỗi phụ thuộc chỉ vì chúng làm chỉ số xấu đi.

Ví dụ, thao tác gửi phiếu chỉ “tốt” nếu dữ liệu được lưu bền vững và người dùng nhận xác nhận trong 5 giây. Thao tác sai định dạng bị từ chối đúng quy tắc không nhất thiết là lỗi tính sẵn sàng; nhưng tỷ lệ bị từ chối cao vẫn có thể chỉ ra vấn đề thiết kế biểu mẫu và cần chỉ số trải nghiệm riêng.

### 6.2. Phân biệt SLI, SLO và SLA

| Thuật ngữ | Vai trò | Ví dụ trong bài |
|---|---|---|
| SLI, chỉ số mức dịch vụ | Đại lượng đang đo | Tỷ lệ thao tác gửi hợp lệ được lưu và xác nhận trong 5 giây |
| SLO, mục tiêu mức dịch vụ | Ngưỡng nội bộ của chỉ số trong cửa sổ xác định | SLI trên đạt ít nhất 99,9% trong mỗi cửa sổ 30 ngày liên tiếp |
| SLA, thỏa thuận mức dịch vụ | Cam kết với bên nhận dịch vụ, có phạm vi và hệ quả đã thỏa thuận | Chỉ đưa ra khi người có thẩm quyền duyệt nội dung và khả năng thực hiện |

Không tự chép SLO thử nghiệm thành cam kết thương mại. Mẫu số, thời gian bảo trì, ngoại lệ và cách xác nhận vi phạm cần nhất quán giữa điều được đo và điều được hứa.

### 6.3. Hiểu đúng ngân sách lỗi

Với SLO 99,9%, phần không đạt cho phép trong cách tính đã chọn là 0,1%. Nếu dùng SLI theo thao tác và có 200.000 thao tác hợp lệ trong cửa sổ đo, ngân sách là:

```text
200.000 × (1 − 0,999) = 200 thao tác không tốt
```

Nếu đã có 150 thao tác không tốt thì đã sử dụng 75% ngân sách. Đây là căn cứ để cân nhắc giảm tốc độ thay đổi và ưu tiên độ tin cậy theo chính sách đã thống nhất, không phải giấy phép cố ý làm lỗi thêm 50 thao tác.

Nếu đo theo **thời gian**, 0,1% của 30 ngày tương đương:

```text
30 × 24 × 60 × 0,001 = 43,2 phút
```

Không chuyển 200 thao tác lỗi thành 43,2 phút gián đoạn. Hai phép tính dùng hai mẫu số khác nhau; lỗi lúc tải cao và lỗi lúc ít người dùng có tác động khác nhau. Cũng không chia ngân sách 30 ngày thành một khoản được phép gián đoạn liên tục cho từng sự cố nếu chưa đánh giá hậu quả.

### 6.4. Đặc tả phục hồi bằng RTO và RPO

- **RTO, mục tiêu thời gian khôi phục:** thời gian tối đa mục tiêu để đưa dịch vụ trở lại mức hoạt động xác định sau một sự cố trong phạm vi.
- **RPO, mục tiêu điểm khôi phục:** mức mất dữ liệu tối đa mục tiêu, thường biểu diễn bằng khoảng thời gian giữa điểm dữ liệu khôi phục được và lúc sự cố xảy ra.

Ví dụ: RTO 60 phút và RPO 5 phút không có nghĩa “cho phép hệ thống hỏng 60 phút mỗi ngày”. Cần xác định loại sự cố, mốc bắt đầu tính, dịch vụ tối thiểu phải phục hồi và cách đối soát dữ liệu sau khôi phục.

Lịch sao lưu mỗi 5 phút chưa đủ để chứng minh RPO 5 phút. Bản sao phải sử dụng được, quá trình khôi phục phải được kiểm tra và các phần dữ liệu liên quan phải nhất quán. Đội vận hành cần cung cấp bằng chứng diễn tập phù hợp với kịch bản đã chọn.

### 6.5. Thiết kế hoạt động giới hạn và truyền đạt trung thực

Khi một phụ thuộc ngừng hoạt động, yêu cầu nên phân biệt:

- Phần bắt buộc dừng để bảo vệ dữ liệu hoặc an toàn.
- Phần có thể tiếp tục ở chế độ chỉ đọc.
- Dữ liệu cũ nào có thể hiển thị, cùng mốc cập nhật và cảnh báo phù hợp.
- Công việc nào có thể xếp hàng, thời hạn xử lý và cách người dùng theo dõi.
- Thông báo nào nói rõ trạng thái thực tế, không báo thành công khi mới nhận cục bộ.

Ví dụ, gián đoạn dịch vụ gửi thông báo có thể không cần chặn việc lưu phiếu. Tuy nhiên, nếu thông báo là phần thiết yếu để người nhận xử lý đúng hạn thì phải có chỉ số riêng về độ trễ gửi và cơ chế cảnh báo; không âm thầm coi toàn bộ hành trình đã đạt.

## 7. Sản phẩm mẫu: bộ yêu cầu cho cổng tiếp nhận phiếu công việc

### 7.1. Bối cảnh và các giả định học tập

Một nhóm phát triển sản phẩm B2B cho phép nhân viên gửi phiếu công việc đến bộ phận nội bộ. Mỗi doanh nghiệp là một tổ chức tách biệt. Người gửi cần biết chắc phiếu đã lưu; người xử lý không được thấy dữ liệu của tổ chức khác.

Các dữ kiện sau là **giả định của bài học**, không phải số liệu thị trường hoặc cam kết với khách hàng:

- Bản thử nghiệm phục vụ 20 tổ chức; hồ sơ dữ liệu kiểm thử có tối đa 10.000 phiếu mỗi tổ chức.
- Tải mục tiêu để kiểm chứng thao tác gửi: 300 phiên hợp lệ, tổng 30 thao tác gửi mỗi giây trong giai đoạn đo. Phiếu trong bài kiểm thử này không gồm tải tệp; tải tệp cần yêu cầu riêng theo kích thước và kết nối.
- Môi trường đo, trình duyệt và cấu hình kết nối được đóng băng trong kế hoạch kiểm thử; không suy rộng kết quả sang mọi thiết bị hoặc mạng.
- Thao tác gửi phiếu là hành trình cốt lõi. Email thông báo được xử lý riêng và không thay đổi trạng thái “phiếu đã lưu”.
- Ngưỡng trong bảng dưới là đề xuất để nhóm sản phẩm, kỹ thuật, vận hành và bảo mật xác nhận trước khi áp dụng.

### 7.2. Bộ yêu cầu mẫu

| Mã | Yêu cầu đề xuất | Cách kiểm chứng và cách xử lý khi không đạt |
|---|---|---|
| PERF-01 | Theo hồ sơ tải mục tiêu, độ trễ gửi thành công có p95 ≤ 2 giây, p99 ≤ 4 giây; tỷ lệ không thành công trong 5 giây ≤ 0,1% | Đo sau 10 phút làm nóng, trong 30 phút; tách giao diện, dịch vụ và lỗi. Chưa đạt thì chưa mở rộng tải lên mức công bố |
| SEC-01 | Không cho tài khoản chỉ thuộc tổ chức B xem, sửa hoặc suy ra nội dung phiếu và tệp của tổ chức A qua các bề mặt trong phạm vi | Ma trận quyền tại giao diện và dịch vụ với dữ liệu tổng hợp. Bất kỳ truy cập chéo tổ chức nào được phát hiện đều chặn phát hành |
| SEC-02 | Sau khi quản trị viên nhận xác nhận thu hồi quyền, các yêu cầu truy cập mới của tài khoản đó phải bị từ chối trong tối đa 60 giây; xử lý yêu cầu đang diễn ra phải được quy định riêng | Kiểm thử theo mốc thời gian ở các bề mặt liên quan. Không xem việc ẩn nút là bằng chứng đủ |
| DATA-01 | Log ứng dụng không chứa mật khẩu, mã xác thực hoặc nội dung phiếu; các sự kiện quản trị cần điều tra chỉ ghi trường đã được duyệt | Kiểm tra cấu hình và log từ các luồng thử nghiệm, gồm trường hợp lỗi; phát hiện dữ liệu cấm phải được xử lý trước phát hành |
| AVAIL-01 | Ít nhất 99,9% thao tác gửi hợp lệ được lưu bền vững và xác nhận trong 5 giây, trong mỗi cửa sổ 30 ngày liên tiếp; tính cả bảo trì ảnh hưởng hành trình | Theo dõi dữ liệu vận hành theo định nghĩa bên dưới. Trước đủ 30 ngày chỉ báo cáo số liệu quan sát được, không tuyên bố đã chứng minh SLO 30 ngày |
| REC-01 | Với kịch bản mất môi trường lưu trữ chính trong phạm vi diễn tập, khôi phục dịch vụ tạo và đọc phiếu trong 60 phút từ lúc sự cố bắt đầu; điểm dữ liệu khôi phục cách sự cố không quá 5 phút | Diễn tập trong môi trường được phép, đối soát phiếu và liên kết cần thiết. Nếu chưa đạt, giảm phạm vi cam kết hoặc hoàn thiện khả năng phục hồi trước khi hứa với khách hàng |
| DEG-01 | Khi email gián đoạn, phiếu vẫn được lưu nếu dịch vụ cốt lõi hoạt động; giao diện không nói email đã gửi khi chưa có bằng chứng gửi | Kiểm thử phụ thuộc gián đoạn trong môi trường thử nghiệm. Theo dõi riêng tình trạng gửi, hiển thị trung thực và tránh tạo phiếu trùng khi người dùng thử lại |

**Định nghĩa bổ sung cho AVAIL-01:** một thao tác hợp lệ là một lần gửi từ tài khoản có quyền, dữ liệu đầu vào đúng quy tắc và đi vào điểm tiếp nhận đã chọn. Dùng mã thao tác để gắn các lần thử lại tự động vào cùng một thao tác logic; mốc 5 giây tính từ lần tiếp nhận đầu tiên, không khởi động lại đồng hồ khi thử lại. Lỗi và timeout của dịch vụ hoặc phụ thuộc làm hỏng việc lưu vẫn nằm trong mẫu số. Không đo được vì thiếu dữ liệu thì phải công bố phần thiếu và điều tra, không tự coi đó là thành công. Phép đo từ giao diện và kiểm tra tổng hợp bổ sung giúp nhận biết lỗi xảy ra trước điểm tiếp nhận.

Các giá trị 60 giây, 60 phút, 5 phút và 99,9% không tự có cùng một mức rủi ro. Nếu dữ liệu đặc biệt nhạy cảm hoặc mất 5 phút dữ liệu không thể chấp nhận, nhóm phải điều chỉnh yêu cầu và phương án, không viện dẫn bảng mẫu để giữ nguyên.

### 7.3. Phân tích ba quyết định thiết kế

**Tốc độ và quyền truy cập.** Giả sử đề xuất lưu kết quả tìm kiếm để giảm thời gian phản hồi. PM giữ nguyên yêu cầu cách ly tổ chức và hiệu lực thu hồi quyền; nhóm kỹ thuật lựa chọn cách đạt đồng thời các ngưỡng. Nếu không đủ thời gian, có thể giảm phạm vi tìm kiếm hoặc quy mô ra mắt, thay vì bỏ kiểm tra quyền để đạt p95.

**Khả năng phục hồi và chi phí.** Nếu phương án đáp ứng RPO 5 phút có chi phí vượt ngân sách, cần lượng hóa dữ liệu có thể mất, người dùng bị ảnh hưởng và phương án vận hành thay thế. Người chịu trách nhiệm quyết định trên rủi ro được nêu rõ. Nếu đổi RPO thì phải cập nhật yêu cầu, kế hoạch nghiệm thu và nội dung cam kết liên quan trước khi phát hành.

**Phạm vi đo và tính trung thực của lời hứa.** PERF-01 kiểm chứng trải nghiệm từ nhấn “Gửi” đến xác nhận trên giao diện trong hồ sơ tải đã chọn; AVAIL-01 theo dõi thao tác từ điểm tiếp nhận trong vận hành. Hai phép đo bổ trợ nhau nhưng không thay thế nhau: lỗi trước điểm tiếp nhận cần được phát hiện qua đo giao diện và kiểm tra tổng hợp. Chọn ranh giới rõ giúp tránh báo độ tin cậy cao trong khi người dùng không tiếp cận được dịch vụ.

Một mục tiêu chất lượng có thể thay đổi khi hiểu biết tốt hơn. Điều không được làm là hạ ngưỡng sau khi kiểm thử thất bại rồi giữ nguyên lời hứa cũ với người dùng.

### 7.4. Đầu ra nghiệm thu có thể dùng ngay để thảo luận

Bộ yêu cầu ở mục 7.2 được nối với các tiêu chí dưới đây. Đây là **bản mẫu học tập**, chỉ sẵn sàng chạy sau khi nhóm xác nhận cấu hình môi trường, bộ dữ liệu, trình duyệt, kết nối và phiên bản trong kế hoạch thử; không mặc nhiên coi các đầu vào đó đã được phê duyệt.

| Mã ca | Given — Điều kiện | When — Hành động | Then — Kết quả phải quan sát |
|---|---|---|---|
| AC-01 | Hồ sơ 20 tổ chức, tối đa 10.000 phiếu/tổ chức; 300 phiên hợp lệ, 30 lượt gửi/giây, không tải tệp; cấu hình đo đã xác nhận | Đo gửi từ giao diện trong 30 phút sau 10 phút làm nóng | Báo cáo số mẫu và lỗi; p95 lượt thành công ≤ 2 giây, p99 ≤ 4 giây; tỷ lệ không hoàn tất thành công trong 5 giây ≤ 0,1% |
| AC-02 | Hai tổ chức A/B có tài khoản và phiếu tổng hợp trong môi trường được phép | Chạy ma trận đọc/sửa/đọc tệp/tìm kiếm theo từng vai trò tại giao diện và dịch vụ | Ca đúng quyền trả dữ liệu đúng; ca ngoài quyền bị từ chối và không trả nội dung, tên tệp hoặc số đếm ngoài quyền; một ca vi phạm cũng chặn phát hành |
| AC-03 | Quản trị đã nhận xác nhận thu hồi, ghi mốc T0; không có yêu cầu đang diễn ra trong ca này | Kiểm tra các yêu cầu truy cập mới sau thu hồi trên những bề mặt thuộc phạm vi | Muộn nhất T0 + 60 giây, mọi yêu cầu mới thuộc quyền đã thu hồi bị từ chối; ca yêu cầu đang diễn ra được đặc tả và kiểm tra riêng |
| AC-04 | Dịch vụ lưu cốt lõi hoạt động, phụ thuộc email gián đoạn trong môi trường thử | Người dùng gửi phiếu rồi thử lại cùng mã thao tác | Chỉ một phiếu được lưu; giao diện xác nhận đã lưu và ghi email chưa gửi; theo dõi email riêng, không khởi động lại đồng hồ 5 giây của thao tác logic |
| AC-05 | Kịch bản mất lưu trữ chính được duyệt cho môi trường diễn tập; có dữ liệu đối soát và mốc sự cố | Đội vận hành thực hiện khôi phục trong phạm vi được phép | Tạo/đọc phiếu hoạt động trở lại trong 60 phút từ mốc sự cố; điểm dữ liệu phục hồi không cũ quá 5 phút; đối soát dữ liệu liên quan có kết quả ghi nhận |

Hồ sơ bằng chứng đi kèm phải ghi mã yêu cầu/ca, phiên bản sản phẩm và yêu cầu, cấu hình thử, nguồn đo, thời gian đo, kết quả đạt/chưa đạt, phần dữ liệu thiếu, người xác nhận và quyết định tiếp theo. DATA-01 có bằng chứng kiểm tra log ở cả luồng thành công lẫn luồng lỗi; không đưa nội dung phiếu hoặc bí mật xác thực vào chính hồ sơ báo cáo. AVAIL-01 có báo cáo vận hành riêng theo cửa sổ 30 ngày, không lấy số mẫu AC-01 thay cho dữ liệu đó.

### 7.5. Từ phát hiện thiếu hụt đến quyết định ra mắt

Một chuỗi xử lý **minh họa, không phải kết quả kiểm thử đã xảy ra**:

1. PM và các vai trò ở mục 8 xác nhận bộ yêu cầu, chốt hồ sơ đo và liên kết từng yêu cầu vào mục backlog tạo phiếu, phân quyền, quan sát và phục hồi.
2. Giả sử vòng nghiệm thu đầu đạt độ trễ nhưng AC-03 chưa có bằng chứng đủ trên một bề mặt dịch vụ. Kết luận là chưa đủ điều kiện phát hành, không phải “đa số tiêu chí đã đạt”. Tạo việc hoàn thiện kiểm soát hoặc bằng chứng đúng với nguyên nhân.
3. Sau sửa, chạy lại các ca bị ảnh hưởng và hồi quy phạm vi liên quan, gồm truy cập đúng quyền để tránh sửa bằng cách chặn tất cả. Chỉ khi điều kiện tiền phát hành đạt và có kế hoạch theo dõi mới xem xét thử nghiệm giới hạn.
4. Khi email gián đoạn, áp dụng nhánh AC-04 thay vì báo gửi email thành công. Nếu lưu phiếu cũng timeout, hiển thị trạng thái chưa xác định và đối soát theo mã thao tác; không tự coi thành công hoặc tạo một thao tác logic mới để làm đẹp tỷ lệ.
5. Trong thử nghiệm giới hạn, theo dõi AVAIL-01, lỗi quyền, gửi trùng và phục hồi; người trực vận hành xử lý theo điều kiện dừng đã duyệt. Chưa đủ 30 ngày thì báo rõ thời lượng quan sát. Chỉ xem xét mở rộng khi bằng chứng hiện có, giới hạn tải và các điều kiện bảo vệ tương ứng đã đạt.

Như vậy đầu ra không chỉ là một bảng NFR: đó là bộ yêu cầu, tiêu chí nghiệm thu, hồ sơ bằng chứng và quy tắc quyết định nhất quán từ backlog tới theo dõi sau ra mắt.

## 8. Đưa yêu cầu vào backlog và quyết định ra mắt

### 8.1. Gắn ba lớp công việc

Yêu cầu xuyên suốt không nên bị giấu trong một thẻ “tối ưu hệ thống”. Có thể tổ chức theo ba lớp:

```mermaid
flowchart TD
    A["Kết quả: biết phiếu đã lưu và chỉ đúng người được xem"] --> B["Hành trình: tạo phiếu, xem, thu hồi, theo dõi"]
    B --> C["NFR: PERF-01, SEC-01, SEC-02, AVAIL-01, REC-01"]
    C --> D["Backlog: triển khai, đo, kiểm thử tải, quyền và phục hồi"]
    D --> E["Bằng chứng gắn phiên bản và điều kiện thử"]
    E --> F{"Đạt điều kiện tiền phát hành?"}
    F -- "Chưa đạt hoặc thiếu bằng chứng" --> G["Bổ sung việc, sửa và kiểm tra lại"]
    G --> D
    F -- "Đạt" --> H["Thử nghiệm giới hạn với điều kiện dừng đã duyệt"]
    H --> I["Đo vận hành theo cửa sổ và rà lại rủi ro"]
    I -- "Thay đổi tải, dữ liệu hoặc mục tiêu" --> C
```

Nhánh chưa đạt quay về backlog, không chuyển thẳng sang mở rộng. Nhánh đạt tiền phát hành vẫn phải theo dõi vận hành: kiểm thử tải và ma trận quyền không thay thế bằng chứng SLO dài hạn.

- Với một tính năng cụ thể, liên kết các NFR áp dụng vào tiêu chí nghiệm thu của tính năng.
- Với chất lượng xuyên suốt, duy trì bản yêu cầu có phiên bản và liên kết từ các mục backlog liên quan.
- Với năng lực còn thiếu, tạo công việc thực hiện hoặc khảo sát riêng: bổ sung phép đo, kiểm thử phục hồi, làm rõ mô hình quyền.

Không cần sao chép toàn bộ yêu cầu vào mọi user story. Sao chép làm tăng nguy cơ các ngưỡng lệch nhau. Cần một định nghĩa được quản lý và các liên kết rõ ràng đến phạm vi áp dụng.

### 8.2. Phân công trách nhiệm

| Vai trò | Trách nhiệm chính |
|---|---|
| PM | Nêu tác động người dùng, phân khúc, ưu tiên, phạm vi và quyết định sản phẩm cần đạt |
| Kỹ thuật | Đánh giá tính khả thi, thiết kế phương án, ước lượng chi phí và xác định giới hạn kỹ thuật |
| Kiểm thử | Cùng xác định ca, môi trường, dữ liệu và bằng chứng nghiệm thu |
| Vận hành | Xác nhận khả năng đo, cảnh báo, phục hồi và xử lý khi mục tiêu không đạt |
| Bảo mật, người phụ trách dữ liệu | Xác nhận rủi ro, phạm vi đánh giá và kiểm soát cần thiết theo trách nhiệm |
| Người có thẩm quyền phát hành hoặc chấp nhận rủi ro | Phê duyệt quyết định còn rủi ro, không để mặc định cho người đóng thẻ backlog |

Một người có thể đảm nhiệm nhiều vai trong nhóm nhỏ. Vẫn cần ghi rõ trách nhiệm; không để “cả nhóm chịu trách nhiệm” thành không ai ra quyết định.

### 8.3. Điều kiện sẵn sàng và hoàn tất

**Trước khi bắt đầu thực hiện:**

- Đã nêu hành trình, tải, dữ liệu, phép đo và mức mục tiêu đủ để ước lượng.
- Những giả định lớn đã có công việc xác minh hoặc người xác nhận.
- Đã xác định phụ thuộc và chi phí làm môi trường kiểm thử đại diện.
- Đã biết yêu cầu nào chặn phát hành, yêu cầu nào được theo dõi trong giai đoạn thử nghiệm có giới hạn.

**Trước khi đánh dấu hoàn tất:**

- Có bằng chứng gắn với phiên bản sản phẩm, môi trường, hồ sơ dữ liệu và thời điểm kiểm tra.
- Các tiêu chí phù hợp đã đạt; mọi ngoại lệ có người phê duyệt, phạm vi, ngày hết hạn và điều kiện dừng.
- Có phép đo sau ra mắt, người theo dõi và hướng xử lý khi xấu đi.
- Nội dung hướng dẫn và cam kết không vượt quá khả năng đã xác minh.

Chạy kiểm thử tải một lần không chứng minh được SLO 30 ngày. Ngược lại, chờ đủ 30 ngày trong thực tế không thay thế kiểm thử an toàn trước phát hành. Cần phân biệt bằng chứng tiền phát hành, dữ liệu thử nghiệm giới hạn và dữ liệu vận hành dài hạn.

### 8.4. Ưu tiên và lộ trình dựa trên rủi ro

So sánh các công việc chất lượng bằng tác động khi thất bại, mức tiếp xúc thực tế, độ bất định, phụ thuộc và chi phí làm lại. Không áp dụng máy móc một điểm ưu tiên tính năng để đẩy điều kiện bảo vệ dữ liệu xuống cuối backlog.

Ví dụ cách phân kỳ có thể là:

1. Xác minh cách ly tổ chức và khả năng quan sát thao tác lưu trước bản thử nghiệm có người dùng thật.
2. Ra mắt giới hạn với quy mô tải được kiểm chứng, theo dõi phần đuôi độ trễ và tỷ lệ lỗi.
3. Chỉ tăng số tổ chức sau khi đạt bằng chứng tải và điều kiện phục hồi tương ứng.
4. Xem lại ngưỡng khi tăng quy mô, tăng kích thước dữ liệu, thêm vùng triển khai hoặc thay đổi phụ thuộc.

Khi ra mắt giới hạn, phải có giới hạn thực sự được thực thi hoặc kiểm soát vận hành, không chỉ ghi “pilot” trong kế hoạch. Rủi ro lộ dữ liệu không trở nên chấp nhận được chỉ vì số người dùng ít.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Ghi “nhanh, bảo mật tuyệt đối, luôn hoạt động” | Không có phạm vi hay phép đo nên hai nhóm có thể nghiệm thu trái ngược; lời hứa vượt bằng chứng | Thay bằng hành trình, điều kiện, chỉ số/ngưỡng, bằng chứng và cách xử lý khi không đạt như PERF-01; bỏ lời hứa tuyệt đối |
| Chỉ báo độ trễ trung bình hoặc gộp lỗi nhanh vào kết quả | Phần đuôi chậm và lượt thất bại bị che; báo cáo trông tốt hơn khi hệ thống trả lỗi | Báo p95/p99 trên thành công cùng tỷ lệ không tốt trên toàn bộ thao tác hợp lệ; ghi số mẫu, timeout và phương pháp tính phân vị |
| Dùng bộ phát tải tại dịch vụ rồi gọi đó là thời gian trải nghiệm | Bỏ qua mạng và xử lý giao diện, dẫn tới công bố sai phạm vi | Ghi đúng tên độ trễ tại biên dịch vụ; bổ sung đo từ thao tác đến xác nhận trên giao diện trước khi kết luận về trải nghiệm |
| Kiểm tra quyền chỉ bằng việc nút đã bị ẩn | Giao diện không chứng minh dịch vụ kiểm soát dữ liệu; dễ bỏ sót tệp, tìm kiếm và số đếm | Nghiệm thu ma trận quyền trên cả giao diện và dịch vụ bằng dữ liệu tổng hợp, gồm ca được phép và bị từ chối; vi phạm cách ly thì chặn phát hành |
| Loại lỗi phụ thuộc, bảo trì hoặc tính mỗi lần thử lại thành thao tác mới | Mẫu số đổi theo cách làm đẹp chỉ số; không phản ánh việc người dùng phải chờ | Giữ định nghĩa phạm vi đã duyệt, gắn lần thử lại vào thao tác logic, tính từ lần tiếp nhận đầu; công bố rõ dữ liệu thiếu thay vì giả định tốt |
| Đồng nhất lịch sao lưu với RPO, hoặc đo RTO từ lúc bắt đầu khôi phục dù đã quy định từ lúc sự cố | Bỏ qua bản sao hỏng, thiếu dữ liệu và thời gian phát hiện/ra quyết định; kết luận phục hồi sai | Diễn tập có đối soát, ghi mốc sự cố, mốc phục hồi và điểm dữ liệu khôi phục; so với đúng RTO/RPO của kịch bản |
| Lấy kiểm thử 30 phút chứng minh SLO 30 ngày, hoặc hạ ngưỡng sau lỗi mà không đổi cam kết | Hai cửa sổ không tương đương; thay đổi nội bộ không tự sửa lời hứa với khách hàng | Tách bằng chứng tiền phát hành và vận hành; nếu sửa mục tiêu, quản lý phiên bản, xin người có thẩm quyền duyệt và cập nhật mọi cam kết liên quan trước áp dụng |

## Bài thực hành

Năm bài dưới đây dùng **dữ liệu giả định độc lập**, tăng dần từ viết tiêu chí đến quyết định tổng hợp. Không ghép số mẫu, tải hoặc ngưỡng giữa các bài; mọi kiểm tra bảo mật chỉ dùng tài khoản, dữ liệu tổng hợp trong môi trường được phép.

### Bài 1. Phân loại và viết lại một yêu cầu

**Đầu vào:** Nhóm có bốn thẻ: (A) “Người xử lý lọc phiếu theo trạng thái”; (B) “Danh sách phải nhanh”; (C) “Bắt buộc dùng đăng nhập doanh nghiệp hiện có”; (D) “Dùng bộ nhớ đệm”. Với B, các bên đã thống nhất bộ 5.000 phiếu/tổ chức, 50 phiên hợp lệ đồng thời; trên trình duyệt và cấu hình mạng thử đã ghi nhận, p95 từ nhấn Lọc đến 20 dòng đầu tương tác được ≤ 1,5 giây trên lượt thành công; tỷ lệ thao tác lọc lỗi hoặc không hoàn tất trong 4 giây ≤ 1%.

**Đầu ra:** Bảng phân loại bốn thẻ và một bản viết lại B. Giữ nguyên số liệu; ghi ít nhất ba thông tin còn phải chốt trước nghiệm thu, không tự coi chúng đã được phê duyệt.

### Bài 2. Tính ngân sách và xử lý thiếu dữ liệu

**Đầu vào:** Trong cửa sổ 7 ngày có 20.000 thao tác hợp lệ. Mục tiêu là ≥ 99,5% được lưu và xác nhận trong 5 giây. Có 19.850 lượt chắc chắn tốt, 120 lượt chắc chắn không tốt và 30 lượt thiếu kết quả đo. Mọi lượt đều đã được gộp thử lại đúng quy tắc; không có loại trừ thêm.

**Đầu ra:** Tính ngân sách không tốt, cận dưới/cận trên tỷ lệ tốt và khoảng số lượt vượt ngân sách. Quyết định đã đủ căn cứ kết luận đạt hay chưa; nêu việc phải làm với 30 lượt thiếu. Không đổi số thao tác thành phút gián đoạn.

### Bài 3. Thiết kế nhánh biên quyền truy cập

**Đầu vào:** Hai tổ chức A/B và hai vai trò tổng hợp trong môi trường kiểm thử được phép: người xử lý chỉ đọc phiếu của tổ chức mình; quản trị tổ chức đọc và sửa phiếu của tổ chức mình. Các bề mặt là chi tiết phiếu, tệp và kết quả tìm kiếm; quyền sửa chỉ áp dụng nội dung phiếu, không sửa tệp qua ca này. Sau xác nhận thu hồi, yêu cầu mới thuộc quyền đó phải bị từ chối trong tối đa 60 giây; hành vi yêu cầu đang diễn ra chưa được thống nhất.

**Đầu ra:** Một bảng quy tắc được phép/từ chối bao phủ hai vai trò và ranh giới tổ chức, ít nhất bốn tiêu chí Given–When–Then gồm ca đúng quyền, khác tổ chức, sai vai trò và thu hồi quyền. Nêu dữ liệu bằng chứng tối thiểu, cách xử lý khoảng trống yêu cầu đang diễn ra và điều kiện dừng phát hành; không mô tả khai thác hệ thống thật.

### Bài 4. Quyết định phục hồi và chế độ giới hạn

**Đầu vào:** Trong kịch bản mất lưu trữ chính ở môi trường diễn tập được phép, RTO là 60 phút tính từ mốc sự cố; RPO là 5 phút. Báo cáo ghi: phát hiện sau 12 phút, bắt đầu khôi phục sau 20 phút, tạo/đọc phiếu hoạt động và đối soát xong ở phút 68. Điểm dữ liệu khôi phục cách mốc sự cố 4 phút. Chỉ có một số bản sao đã kiểm tra; email vẫn gián đoạn sau phục hồi.

**Đầu ra:** Kết luận riêng RTO/RPO của lần diễn tập, nêu giới hạn bằng chứng; viết thông báo giao diện sau khi lưu cốt lõi đã phục hồi nhưng email chưa hoạt động; đề xuất ba mục backlog có người phụ trách theo vai trò và điều kiện hoàn tất. Không nới RTO chỉ để báo cáo đạt.

### Bài 5. Tổng hợp bộ yêu cầu và quyết định backlog

Một đề xuất backlog đang ghi:

> “Làm cổng phiếu nhanh, bảo mật tuyệt đối và luôn hoạt động. Có backup. Ra mắt khi kiểm thử xong.”

Trong buổi làm rõ, nhóm cung cấp **dữ liệu giả định cho bài tập**:

- Hành trình quan trọng nhất là gửi phiếu; dữ liệu phải được lưu trước khi báo thành công.
- Hồ sơ tải thử là 100 phiên hợp lệ, tổng 10 lượt gửi mỗi giây; dữ liệu thử không có tệp đính kèm.
- Cần p95 không quá 2 giây trên lượt gửi thành công và tỷ lệ không tốt không quá 0,5%; một lượt tốt phải được lưu và xác nhận trong 5 giây.
- Tài khoản chỉ thuộc tổ chức A không được đọc hoặc sửa phiếu của tổ chức B.
- Cửa sổ theo dõi tính sẵn sàng là 30 ngày liên tiếp. Có 80.000 thao tác hợp lệ, trong đó 500 thao tác không tốt.
- Với kịch bản phục hồi đã chọn, mục tiêu là RTO 90 phút, RPO 10 phút. Nhóm mới xác nhận có lịch sao lưu, chưa từng diễn tập khôi phục.

Hãy làm năm việc:

1. Viết một yêu cầu hiệu năng, ghi rõ thông tin nào còn thiếu để nghiệm thu.
2. Viết một yêu cầu phân quyền phòng vệ và mô tả bằng chứng cần có.
3. Tính tỷ lệ thành công thực tế, ngân sách thao tác không tốt và phần vượt nếu có.
4. Giải thích vì sao “có backup” chưa đủ để đạt yêu cầu phục hồi.
5. Đề xuất các mục backlog cần làm trước khi tuyên bố đáp ứng những yêu cầu trên.

Các dữ kiện của bài tập độc lập với tình huống ở mục 7; không cộng số thao tác hoặc ghép hồ sơ tải của hai tình huống.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

A là chức năng, B là yêu cầu chất lượng còn mơ hồ, C là ràng buộc được nêu bắt buộc, D là phương án kỹ thuật chưa phải kết quả chất lượng. Phân biệt như vậy giúp PM không chốt bộ nhớ đệm trước khi biết trải nghiệm cần đạt.

B có thể viết: “Với 5.000 phiếu/tổ chức và 50 phiên hợp lệ đồng thời trên trình duyệt/mạng thử đã ghi nhận, thao tác lọc có p95 từ nhấn Lọc tới 20 dòng đầu tương tác được ≤ 1,5 giây trên lượt thành công; tỷ lệ thao tác lỗi hoặc không hoàn tất trong 4 giây ≤ 1% trên toàn bộ thao tác hợp lệ.” Còn phải chốt tần suất và cơ cấu thao tác, thời gian làm nóng/đo, cách tính thử lại và mẫu thiếu, phiên bản/cấu hình dịch vụ cùng người nghiệm thu. Số phiên chưa xác định được tần suất; những phần còn thiếu là công việc làm rõ, không phải kết quả đã đạt.

### Bài 2

Ngân sách = 20.000 × 0,005 = 100 lượt. Cận dưới tỷ lệ tốt là 19.850 / 20.000 = 99,25%; cận trên khi cả 30 lượt thiếu đều tốt là 19.880 / 20.000 = 99,4%. Lượt không tốt nằm trong [120; 150], vượt ngân sách trong [20; 50]. Ngay cả cận trên cũng dưới 99,5%, nên **đã đủ căn cứ kết luận chưa đạt**; chưa thể công bố một tỷ lệ chính xác duy nhất. Cần khôi phục hoặc đối chiếu dữ liệu đo để phân loại 30 lượt, ghi rõ độ phủ và sửa thiếu hụt quan sát, không xóa chúng khỏi mẫu số.

### Bài 3

Bảng quy tắc tối thiểu:

| Chủ thể | Đọc phiếu/tệp/tìm kiếm trong tổ chức mình | Sửa nội dung phiếu trong tổ chức mình | Đọc/sửa ngoài tổ chức |
|---|---|---|---|
| Người xử lý | Cho phép trong phạm vi vai trò | Từ chối | Từ chối |
| Quản trị tổ chức | Cho phép | Cho phép | Từ chối |
| Tài khoản sau thời hạn thu hồi quyền tương ứng | Từ chối phần quyền đã thu hồi | Từ chối phần quyền đã thu hồi | Từ chối |

Bốn tiêu chí mẫu:

1. **Given** quản trị A có quyền và phiếu tổng hợp A; **When** đọc rồi sửa nội dung phiếu A; **Then** thao tác đúng quyền thành công, dữ liệu đọc lại nhất quán, có dấu thay đổi theo quy định. Đây là ca đối chứng để không nhầm “chặn tất cả” với phân quyền đúng.
2. **Given** tài khoản chỉ thuộc B và dữ liệu tổng hợp A; **When** kiểm tra đọc phiếu, tệp, kết quả tìm kiếm A tại giao diện và dịch vụ trong phạm vi được phép; **Then** bị từ chối hoặc không xuất hiện kết quả ngoài quyền, không trả nội dung/tên tệp/số đếm A. Mọi bề mặt cần phủ cùng ranh giới tổ chức.
3. **Given** người xử lý A có quyền đọc nhưng không sửa; **When** đọc rồi yêu cầu sửa nội dung phiếu A trong kiểm thử; **Then** đọc được nhưng sửa bị từ chối và dữ liệu không đổi. Vì cách ly tổ chức đúng chưa chứng minh vai trò đúng.
4. **Given** mốc T0 là lúc nhận xác nhận thu hồi; **When** kiểm tra yêu cầu mới thuộc quyền đã thu hồi tại T0 + 60 giây và sau đó trên các bề mặt trong phạm vi; **Then** bị từ chối, không trả dữ liệu ngoài quyền. Ghi thêm các quan sát trước hạn để thấy độ trễ có hiệu lực, không tự đặt tiêu chí cấm mọi truy cập ngay ở T0 nếu chưa được thống nhất.

Mỗi ca cần phiên bản, vai trò/tổ chức tổng hợp, bề mặt, hành động, kết quả mong đợi/thực tế và mốc đo; log không chứa bí mật hoặc nội dung phiếu không cần thiết. Yêu cầu đang diễn ra là khoảng trống phải được PM, kỹ thuật và bảo mật thống nhất theo rủi ro trước khi nghiệm thu phần đó. Thiếu định nghĩa/bằng chứng thì chưa đủ điều kiện; phát hiện truy cập trái quyền chặn phát hành, không lấy tỷ lệ ca đúng bù vào.

### Bài 4

RTO thực tế là 68 phút tính từ sự cố, nên vượt mục tiêu 8 phút; không lấy 68 − 20 = 48 phút để kết luận đạt vì đã đổi mốc tính. RPO quan sát là 4 phút, đạt mục tiêu 5 phút trong lần này nếu đối soát dữ liệu liên quan đã đúng. Một lần diễn tập và một số bản sao không chứng minh mọi kịch bản hoặc mọi bản sao đều đáp ứng.

Thông báo mẫu khi thao tác mới đã lưu bền vững: “Phiếu đã được lưu. Email thông báo chưa gửi do dịch vụ email đang gián đoạn. Bạn có thể xem trạng thái gửi tại phiếu; không cần gửi lại phiếu.” Không dùng thông báo này cho thao tác timeout chưa xác minh đã lưu.

| Mục backlog | Vai trò phụ trách | Điều kiện hoàn tất |
|---|---|---|
| Rà nguyên nhân và rút ngắn phát hiện/quyết định/khôi phục | Vận hành phối hợp kỹ thuật | Có mốc đo thống nhất và diễn tập lại kịch bản đã chọn đạt RTO 60 phút cùng RPO 5 phút, kèm đối soát |
| Mở rộng xác minh bản sao theo danh mục và rủi ro | Kỹ thuật dữ liệu/vận hành | Chốt phạm vi lấy mẫu, kiểm tra khả năng đọc/khôi phục và dữ liệu liên quan; ghi rõ phần chưa phủ và xử lý bản sao lỗi |
| Hoàn thiện chế độ email gián đoạn và theo dõi gửi | Kỹ thuật phối hợp PM/kiểm thử | Phiếu lưu đúng một lần, trạng thái email trung thực, có người xử lý tồn đọng và bằng chứng ca phục hồi phụ thuộc |

PM và người có thẩm quyền phát hành giữ trạng thái chưa đạt điều kiện phục hồi đã cam kết; không giải quyết bằng cách đổi nhãn báo cáo.

### Bài 5

**Yêu cầu hiệu năng:** có thể viết “Với 100 phiên hợp lệ và tổng 10 lượt gửi mỗi giây, không có tệp đính kèm, thao tác gửi thành công có p95 ≤ 2 giây; không quá 0,5% toàn bộ thao tác hợp lệ không được lưu và xác nhận trong 5 giây.” Đây là bản yêu cầu cần làm rõ trước nghiệm thu, giữ tách p95 trên lượt thành công khỏi tỷ lệ không tốt trên toàn bộ lượt hợp lệ. Còn phải xác định môi trường, kết nối, điểm bắt đầu và kết thúc đo, bộ dữ liệu, thời gian làm nóng, thời gian đo và cách tính thử lại. Không tự điền các thông số chưa được cung cấp rồi coi đã được chấp thuận.

**Yêu cầu phân quyền:** có thể viết “Tài khoản chỉ thuộc tổ chức A không được đọc hoặc sửa phiếu của tổ chức B; hành động ngoài quyền bị từ chối tại dịch vụ, không trả nội dung phiếu và không làm đổi dữ liệu.” Kiểm tra ở dịch vụ và giao diện với tổ chức, vai trò và dữ liệu tổng hợp; gồm cả hành động đọc lẫn sửa, trường hợp được phép và bị từ chối. Bằng chứng cần ghi phiên bản, ma trận ca và kết quả. Không dùng câu “bảo mật tuyệt đối”, cũng không coi việc ẩn nút sửa là đủ.

**Tỷ lệ và ngân sách:**

```text
Số thao tác tốt = 80.000 − 500 = 79.500
Tỷ lệ tốt = 79.500 / 80.000 = 99,375%
Ngân sách không tốt ở mức 0,5% = 80.000 × 0,005 = 400
Phần vượt = 500 − 400 = 100 thao tác
```

Mục tiêu tương ứng là 99,5%; kết quả 99,375% chưa đạt. Đã dùng 125% ngân sách không tốt trong cửa sổ đo. Không đổi kết quả này thành số phút ngừng dịch vụ vì dữ kiện là số thao tác, không phải thời gian.

**Phục hồi:** lịch sao lưu chưa chứng minh đọc được bản sao, khôi phục đúng dữ liệu liên quan, đạt RPO 10 phút hay hoàn tất trong RTO 90 phút. Cần kế hoạch diễn tập có phạm vi và mốc đo rõ, chạy trong môi trường được phép, có đối soát kết quả và xử lý điểm không đạt.

**Backlog tối thiểu:** làm rõ hồ sơ đo; triển khai phép đo đáng tin; thực hiện và kiểm tra ma trận quyền; chạy kiểm thử tải; diễn tập khôi phục; thống nhất điều kiện phát hành và người theo dõi sau ra mắt. Nếu có giới hạn hoặc ngoại lệ, phải ghi rõ và cập nhật lời hứa với người dùng, không chỉ đóng các thẻ công việc kỹ thuật.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “dùng bộ nhớ đệm” không tương đương với yêu cầu “p95 của hành trình đạt ngưỡng đã chọn”?
2. Một hệ thống có p95 tốt có thể vẫn gây trải nghiệm rất chậm cho một nhóm người dùng không? Vì sao?
3. SLI, SLO và SLA khác nhau ở điểm nào? Có thể tự biến SLO thử nghiệm thành lời hứa hợp đồng không?
4. Tại sao không được đổi ngân sách lỗi theo thao tác sang số phút gián đoạn khi chưa có dữ liệu thời gian tương ứng?
5. Nếu dịch vụ email lỗi nhưng phiếu được lưu và xác nhận đúng hạn, có mặc nhiên coi mọi chỉ số đều đạt không?
6. Vì sao 100% ca trong ma trận quyền đạt không có nghĩa sản phẩm “bảo mật tuyệt đối”?
7. Khi số lượt gửi hợp lệ bằng 0 trong cửa sổ đo, tỷ lệ thành công là 100% hay cần báo cáo thế nào?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Bộ nhớ đệm là phương án giải pháp; p95 là kết quả đo trong điều kiện cụ thể. Phương án có thể không đủ nhanh hoặc làm dữ liệu/quyền truy cập cũ, nên vẫn phải kiểm chứng từng ngưỡng chất lượng.
2. Có. Phân vị 95 không mô tả hết nhóm chậm hơn, cũng không thay tỷ lệ lỗi; cần p99 hoặc phân tích phân khúc và hậu quả của phần đuôi theo nhu cầu, không chỉ nhìn trung bình.
3. SLI là đại lượng đo; SLO là mục tiêu trong cửa sổ; SLA là thỏa thuận với hệ quả đã thống nhất. Không tự chuyển SLO thành cam kết vì còn phạm vi, khả năng cung cấp, ngoại lệ và thẩm quyền duyệt.
4. Mẫu số thao tác khác mẫu số thời gian; cùng thời lượng gián đoạn ở tải cao và thấp có số lượt lỗi khác nhau. Không có ánh xạ đủ thì phép đổi sẽ tạo độ chính xác giả.
5. Không. Theo AVAIL-01 của sản phẩm mẫu, thao tác có thể tốt nếu đạt định nghĩa lưu/xác nhận, nhưng chỉ số gửi email và tác động người nhận vẫn phải theo dõi riêng. Nếu hành trình được định nghĩa bắt buộc email thì cần định nghĩa/chỉ số khác đã duyệt, không loại email sau khi lỗi.
6. Bằng chứng chỉ phủ ca, phiên bản, môi trường và phạm vi đã kiểm tra; vẫn có rủi ro chưa phủ hoặc thay đổi sau đó. Giữ điều kiện cấm truy cập ngoài quyền, quản lý phạm vi đánh giá và phản ứng sự cố, không tuyên bố an toàn tuyệt đối.
7. Tỷ lệ 0/0 không xác định; ghi “không có mẫu hợp lệ” cùng cửa sổ và nguyên nhân, kiểm tra việc thu thập dữ liệu. Kiểm tra tổng hợp có thể bổ sung tín hiệu nhưng phải tách nguồn, không tự gán 100% hay âm thầm kéo dài cửa sổ đã chọn.

</details>

## Checklist nghiệm thu

- [ ] Đọc yêu cầu độc lập và xác nhận chỉ có một cách hiểu về hành trình, kết quả người dùng và phạm vi áp dụng.
- [ ] Ghi rõ chỉ số, đơn vị, ngưỡng và điều kiện đạt/chưa đạt để người nghiệm thu không phải hỏi lại tác giả.
- [ ] Định nghĩa mẫu số, cửa sổ đo, điểm bắt đầu/kết thúc và mọi trường hợp loại trừ; không loại lỗi hệ thống tùy ý.
- [ ] Xác định tải, cơ cấu thao tác, bộ dữ liệu, môi trường, kết nối, thời gian làm nóng và đo tương ứng với lời hứa.
- [ ] Gắn thử lại vào thao tác logic, ghi cách tính timeout/mẫu thiếu/không có mẫu; không để lỗi nhanh làm đẹp độ trễ.
- [ ] Kiểm tra chỉ số đại diện đúng hành trình, nêu phần phép đo tại dịch vụ không bao phủ ở giao diện hoặc phụ thuộc.
- [ ] Có ma trận quyền phòng vệ cho đúng/sai vai trò, khác tổ chức và thu hồi; dữ liệu tổng hợp, môi trường được phép, không có bí mật trong bằng chứng.
- [ ] Có bằng chứng phục hồi gắn kịch bản, mốc sự cố, RTO/RPO và đối soát; không dùng lịch sao lưu thay diễn tập.
- [ ] Kiểm tra nhánh gián đoạn, thử lại và trạng thái chưa xác định; giao diện không báo thành công khi chưa có bằng chứng.
- [ ] Liên kết yêu cầu với backlog, bằng chứng có phiên bản, người quyết định khi không đạt và người theo dõi sau ra mắt; tách bằng chứng tiền phát hành khỏi SLO vận hành.
- [ ] Đặt sự kiện xem lại khi quy mô, dữ liệu, phụ thuộc hoặc rủi ro thay đổi; cập nhật phiên bản yêu cầu và cam kết liên quan trước khi đổi ngưỡng.

## Tổng kết

Yêu cầu phi chức năng tốt giúp nhóm biết chất lượng nào phải bảo vệ, ở mức nào, trong điều kiện nào và chứng minh ra sao. Với PM, giá trị của chúng nằm ở việc làm cho các quyết định ưu tiên và ra mắt có cơ sở, đồng thời giữ cho điều sản phẩm thực hiện nhất quán với điều người dùng được hứa.

## Tài liệu tham khảo

- [Google SRE — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/)
  Tra định nghĩa SLI/SLO/SLA, lựa chọn chỉ số độ trễ và mối liên hệ giữa phép đo với trải nghiệm người dùng.
- [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/)
  Tra cách xác định sự kiện tốt/tổng sự kiện, ngân sách lỗi và dùng mục tiêu độ tin cậy để quyết định ưu tiên công việc.
- [OWASP — Application Security Verification Standard](https://asvs.owasp.org/)
  Tra bộ yêu cầu kiểm chứng an toàn ứng dụng để xây dựng phạm vi kiểm tra phòng vệ; chọn phiên bản và mã yêu cầu rõ ràng khi dẫn vào đặc tả.
- [NIST SP 800-34 Rev. 1 — Contingency Planning Guide for Federal Information Systems, bản cập nhật](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final)
  Tra hướng dẫn lập kế hoạch dự phòng, xác định ưu tiên và kiểm chứng khả năng phục hồi; đây không phải căn cứ tự suy ra nghĩa vụ pháp lý cho sản phẩm trong bài.
