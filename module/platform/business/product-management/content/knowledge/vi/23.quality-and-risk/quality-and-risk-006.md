# Đưa quyền riêng tư, bảo mật và tối thiểu hóa dữ liệu vào thiết kế

> **Trọng tâm bài học:** Chuyển quyền riêng tư, bảo mật phòng thủ và tối thiểu hóa dữ liệu thành quyết định về phạm vi, mặc định, quyền truy cập, thời hạn lưu và điều kiện ra mắt. **Nguyên tắc cốt lõi:** Chỉ xử lý dữ liệu đủ cho mục đích đã chứng minh, rồi kiểm chứng cả hành vi thực tế lẫn lời giải thích cho người dùng; không dùng một hộp kiểm hoặc nhãn “an toàn” thay cho bằng chứng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt quyền riêng tư, bảo mật và tối thiểu hóa dữ liệu qua các quyết định sản phẩm cụ thể.
- Lập bản đồ vòng đời dữ liệu có mục đích, người nhận, quyền truy cập, bản sao và mốc xóa rõ ràng.
- Loại bỏ hoặc giảm chi tiết các trường không cần thiết trong biểu mẫu, sự kiện phân tích và công cụ hỗ trợ.
- Viết tiêu chí chấp nhận kiểm chứng được cho mặc định chia sẻ, thu hồi quyền, xóa dữ liệu và lựa chọn của người dùng.
- Ưu tiên điều kiện chặn ra mắt dựa trên tác động, tính cần thiết và bằng chứng còn thiếu.
- Thiết kế chỉ số giá trị kèm hàng rào bảo vệ mà không thu thêm nội dung cá nhân không cần thiết.

Một sản phẩm có thể giúp người dùng hoàn thành công việc rất nhanh nhưng vẫn gây hại nếu thu thập quá nhiều thông tin, mở quyền xem quá rộng hoặc giữ dữ liệu lâu hơn mục đích ban đầu. Trong quản lý sản phẩm, chất lượng vì vậy bao gồm cả việc người dùng hiểu điều gì đang diễn ra với dữ liệu của họ và có thể kiểm soát những lựa chọn quan trọng.

Bài học thuộc chương **Chất lượng và rủi ro**, tập trung vào cách Product Manager (PM) biến quyền riêng tư, bảo mật phòng thủ và tối thiểu hóa dữ liệu thành quyết định sản phẩm cụ thể: xác định vấn đề, kiểm chứng giả thuyết, chọn phạm vi tính năng, ưu tiên công việc, đặt điều kiện ra mắt và theo dõi kết quả. Đây là hướng dẫn thiết kế và quản trị rủi ro sản phẩm, không thay thế đánh giá kỹ thuật chuyên sâu hoặc tư vấn pháp lý cho một trường hợp cụ thể.

## 1. Ba khái niệm liên quan nhưng không thể thay thế nhau

| Khái niệm | Câu hỏi trọng tâm | Ví dụ quyết định sản phẩm |
|---|---|---|
| Quyền riêng tư | Việc xử lý dữ liệu có phù hợp mục đích, bối cảnh và kỳ vọng hợp lý của người dùng không? | Người dùng có biết thông tin nào được chia sẻ với thành viên khác trong nhóm không? |
| Bảo mật | Dữ liệu và chức năng có được bảo vệ khỏi truy cập, thay đổi, tiết lộ hoặc gián đoạn trái phép không? | Chỉ đúng người được phép mới xem được tài liệu riêng của một nhóm. |
| Tối thiểu hóa dữ liệu | Có thể đạt cùng mục tiêu với ít dữ liệu hơn, ít chi tiết hơn, ít người truy cập hơn hoặc thời gian lưu ngắn hơn không? | Đo số lần hoàn thành thao tác thay vì ghi lại nội dung người dùng nhập. |

Một kho dữ liệu có thể được bảo vệ kỹ về mặt truy cập nhưng vẫn chứa thông tin không cần thiết cho sản phẩm. Ngược lại, một sản phẩm chỉ thu thập ít dữ liệu vẫn cần kiểm soát truy cập, khôi phục an toàn và bảo vệ tính toàn vẹn của dữ liệu đó.

### Phân biệt dữ liệu định danh và khả năng liên kết

Không có tên hoặc email chưa đủ để kết luận dữ liệu đã vô danh. Mã tài khoản, mã thiết bị, chuỗi sự kiện hành vi hoặc một tổ hợp thuộc tính hiếm vẫn có thể giúp liên kết thông tin về cùng một người.

- **Thay định danh bằng mã** giúp giảm việc lộ danh tính trực tiếp, nhưng dữ liệu vẫn có thể gắn lại với một cá nhân nếu còn bảng ánh xạ hoặc nguồn thông tin bổ sung.
- **Tổng hợp dữ liệu** có thể giảm rủi ro, nhưng các nhóm quá nhỏ hoặc nhiều bộ lọc kết hợp vẫn có thể làm lộ thông tin về một người.
- **Ẩn danh** là một kết luận cần đánh giá về khả năng nhận diện lại trong bối cảnh sử dụng và chia sẻ. PM không tự gắn nhãn “vô danh hoàn toàn” chỉ vì đã bỏ một vài trường.

Do đó, hãy mô tả chính xác điều đã làm: “không gửi nội dung ghi chú”, “thay mã tài khoản bằng mã phân tích riêng” hoặc “chỉ hiển thị kết quả tổng hợp khi nhóm đủ lớn theo ngưỡng được duyệt”. Không dùng một nhãn chung để thay cho thiết kế bảo vệ thực tế.

## 2. Bắt đầu từ vấn đề người dùng, không bắt đầu từ dữ liệu có sẵn

Một yêu cầu như “thu thập thêm dữ liệu để sau này cá nhân hóa” chưa xác định được giá trị đủ rõ. Nó làm tăng phạm vi xử lý trước khi nhóm biết thông tin đó có cần thiết hay không.

Với mỗi tính năng, PM nên hoàn thành chuỗi lập luận:

> Vấn đề người dùng → giả thuyết giá trị → quyết định cần đưa ra → bằng chứng tối thiểu → dữ liệu thực sự cần.

Ví dụ, nhóm muốn biết vì sao ít người hoàn thành bước tạo dự án. Quyết định trước mắt là có nên đơn giản hóa biểu mẫu hay không. Nhóm có thể bắt đầu bằng số lần bắt đầu và hoàn thành từng bước, mã lỗi đã giới hạn và nghiên cứu có sự tham gia tự nguyện. Chưa có lý do để thu toàn bộ nội dung biểu mẫu hoặc ghi hình mọi phiên sử dụng.

### Năm câu hỏi trước khi thêm một trường dữ liệu

1. Trường này phục vụ nhu cầu nào của người dùng hoặc quyết định nào của nhóm?
2. Điều gì sẽ không làm được nếu không có trường này?
3. Có thể thay bằng dữ liệu ít nhạy cảm hơn, ít chính xác hơn hoặc xử lý ngay trên thiết bị không?
4. Ai cần xem, dữ liệu đi qua đâu và khi nào không còn cần nữa?
5. Điều gì xảy ra nếu dữ liệu bị chia sẻ sai đối tượng, bị thay đổi hoặc không thể truy cập?

Nếu chưa trả lời được câu đầu và câu thứ hai, lựa chọn mặc định là chưa thu thập. Nếu dữ liệu chỉ phục vụ một thử nghiệm, phải có thời điểm xem lại hoặc kết thúc thu thập gắn với thử nghiệm đó.

### Nghiên cứu nhu cầu cũng cần tối thiểu hóa

Trong phỏng vấn và khảo sát, chỉ hỏi thông tin phù hợp câu hỏi nghiên cứu. Không mặc định phải ghi âm, xin toàn bộ hồ sơ hoặc sao chép dữ liệu thật vào tài liệu nội bộ. Khi cần ghi âm hay trích dẫn, giải thích phạm vi sử dụng và cách lưu giữ; hạn chế người truy cập và tránh đưa danh tính vào bản tổng hợp nếu không cần.

Ví dụ học tập và dữ liệu kiểm thử nên dùng dữ liệu tổng hợp. Dữ liệu tổng hợp vẫn cần được kiểm tra để không vô tình chứa nội dung sao chép từ người thật. Không dùng một bản chụp dữ liệu sản xuất chưa được đánh giá chỉ để tạo môi trường thử nghiệm tiện lợi.

## 3. Lập bản đồ dữ liệu theo hành trình và vòng đời

Một danh sách trường trong cơ sở dữ liệu chưa thể hiện toàn bộ phạm vi rủi ro. Dữ liệu còn xuất hiện trong bộ nhớ đệm, sự kiện phân tích, thông báo, báo cáo lỗi, yêu cầu hỗ trợ, bản xuất và dịch vụ bên ngoài.

Bản đồ tối thiểu cần thể hiện:

```mermaid
flowchart TD
    A["Nhu cầu và quyết định sản phẩm"] --> B{"Dữ liệu có cần thiết không?"}
    B -->|Không| C["Không thu hoặc bỏ trường"]
    B -->|Có| D["Giải thích mục đích và lựa chọn tại điểm thu"]
    D --> E["Xử lý với mức chi tiết tối thiểu"]
    E --> F["Nơi lưu chính với quyền theo vai trò"]
    F --> G["Bản sao vận hành và sao lưu được lập danh mục"]
    F --> H["Người nhận hoặc dịch vụ đã được duyệt"]
    G --> I{"Hết mục đích hoặc đến hạn?"}
    H --> I
    I -->|Chưa| J["Rà lại mục đích và quyền còn cần"]
    J --> F
    I -->|Rồi| K["Xóa hoặc giảm chi tiết theo chính sách"]
    K --> L["Đối soát các đích và lưu bằng chứng tối thiểu"]
```

Với mỗi luồng, ghi lại cả đường đi trực tiếp và các bản sao phát sinh. Một tệp đã xóa khỏi màn hình chưa chắc đã được xử lý trong bản xuất, hệ thống hỗ trợ hoặc dữ liệu của nhà cung cấp.

### Sổ dữ liệu tối thiểu trong tài liệu yêu cầu

| Thành phần | Nội dung cần ghi rõ |
|---|---|
| Mục đích | Nhu cầu hoặc quyết định cụ thể; tránh ghi “cải thiện sản phẩm” chung chung. |
| Dữ liệu | Tên trường hoặc nhóm dữ liệu, nguồn, mức chi tiết và tần suất. |
| Tính cần thiết | Bắt buộc cho chức năng cốt lõi, tùy chọn cho một tính năng hay chỉ dùng tạm cho nghiên cứu. |
| Nơi xử lý và lưu | Thiết bị, máy chủ, hệ thống phân tích, hệ thống hỗ trợ, dịch vụ ngoài. |
| Người nhận | Vai trò nội bộ, thành viên nhóm của người dùng và nhà cung cấp liên quan. |
| Truy cập | Ai được quyền gì, trong hoàn cảnh nào, quyền đó kết thúc lúc nào. |
| Thời hạn | Mốc bắt đầu tính, thời gian lưu, cách thực thi và người chịu trách nhiệm. |
| Kiểm soát của người dùng | Từ chối, đổi lựa chọn, giới hạn chia sẻ, yêu cầu xuất hoặc xóa theo phạm vi được hỗ trợ. |
| Bằng chứng | Cách kiểm tra dữ liệu thực tế phù hợp với thiết kế và thông tin đã công bố. |

Thời hạn phải gắn với một điểm bắt đầu rõ ràng. “Lưu 30 ngày từ khi sự kiện phát sinh” và “lưu 30 ngày từ khi tài khoản đóng” là hai chính sách khác nhau. Các con số trong bài là giả định minh họa, không phải thời hạn mặc định cho mọi sản phẩm.

### Đánh giá độ nhạy theo bối cảnh

Một ghi chú ngắn có thể chứa thông tin sức khỏe, tài chính hoặc nội dung cá nhân mà nhóm không dự kiến. Nội dung tự do và tệp đính kèm vì vậy không nên được đối xử như một trường thống kê thông thường. Cũng cần xem xét:

- Người dùng có đang ở trong hoàn cảnh dễ bị tổn thương hay quan hệ quyền lực không cân bằng không?
- Dữ liệu có liên quan người khác ngoài chủ tài khoản không?
- Một bản tổng hợp có thể làm lộ thông tin khi nhóm rất nhỏ không?
- Việc ghép dữ liệu từ nhiều nguồn có làm tăng độ nhạy không?
- Thông báo trên màn hình khóa hoặc tiêu đề email có thể tiết lộ điều gì?

Khi phạm vi liên quan dữ liệu rất nhạy cảm, trẻ em, yêu cầu đặc thù theo thị trường hoặc hoạt động xử lý có tác động lớn, PM phải mời người có chuyên môn phù hợp tham gia đánh giá trước khi chốt thiết kế.

## 4. Thiết kế theo các lớp tối thiểu hóa

Tối thiểu hóa là một chuỗi lựa chọn, không chỉ là xóa dữ liệu sau cùng.

### 4.1. Giảm mục đích và phạm vi ngay từ đầu

Không gom mọi mục đích vào cùng một yêu cầu. Cần email để khôi phục tài khoản không tự tạo ra lý do sử dụng email cho mọi hoạt động tiếp thị hoặc ghép dữ liệu với nguồn khác. Khi phát sinh mục đích mới, nhóm phải đánh giá lại sự phù hợp, thông tin cần cung cấp và lựa chọn cần thiết cho người dùng.

### 4.2. Giảm số trường và độ chi tiết

- Dùng nhóm tuổi thay vì ngày sinh đầy đủ nếu quyết định sản phẩm chỉ cần nhóm tuổi và việc thu thập tuổi đã được chứng minh là cần thiết.
- Dùng khu vực do người dùng chọn thay vì vị trí chính xác nếu chỉ cần nội dung theo vùng.
- Dùng mã lỗi có kiểm soát thay vì ghi nguyên nội dung nhập liệu.
- Chỉ lấy trường phục vụ tính năng từ nhà cung cấp, không nhập toàn bộ hồ sơ vì giao diện tích hợp cho phép.

Độ chi tiết thấp hơn không tự động khiến dữ liệu an toàn. Vẫn phải xem xét khả năng liên kết và tác động trong bối cảnh sử dụng.

### 4.3. Giảm tần suất và đường truyền

Nếu một lần xác nhận đủ cho chức năng, không thu liên tục. Nếu xử lý trên thiết bị đáp ứng nhu cầu, xem xét giữ dữ liệu tại đó và chỉ gửi kết quả tối thiểu. Tuy nhiên, dữ liệu trên thiết bị vẫn cần được bảo vệ, có hành vi xóa rõ ràng và được xem xét khi thiết bị dùng chung hoặc bị mất.

### 4.4. Giảm người nhận và quyền truy cập

Mỗi dịch vụ mới tạo thêm một nơi cần quản lý dữ liệu. Khi đánh giá một bộ công cụ phát triển phần mềm (SDK) hoặc nền tảng phân tích, nhóm phải biết nó thực sự gửi trường nào, có thu tự động không, ai quản lý cấu hình và cách dừng thu thập. Không chỉ dựa vào tên gói hoặc mô tả bán hàng.

### 4.5. Giảm thời gian lưu và số bản sao

Đặt thời hạn theo mục đích, áp dụng cho cả nơi lưu chính và các bản sao liên quan. Nếu cần số liệu dài hạn, đánh giá khả năng giữ kết quả tổng hợp thay cho sự kiện cấp cá nhân. Không coi việc chuyển dữ liệu sang một kho khác là đã hoàn tất xóa.

### 4.6. Giảm khả năng liên kết không cần thiết

Không dùng cùng một mã nhận diện ở mọi hệ thống chỉ để thuận tiện phân tích. Nếu cần mã riêng cho phân tích, bảo vệ thông tin ánh xạ, hạn chế người truy cập và quy định việc liên kết được phép. Biện pháp này giảm một số rủi ro, nhưng không biến dữ liệu thành vô danh.

## 5. Đưa quyền riêng tư vào giao diện và lựa chọn mặc định

Thiết kế giao diện quyết định người dùng có hiểu và thực hiện được quyền kiểm soát hay không. Một chính sách dài ở cuối trang không bù được cho một nút chia sẻ gây hiểu nhầm.

### Giải thích ngay tại thời điểm có ý nghĩa

Một lời giải thích tốt cho biết:

- Dữ liệu nào sẽ được sử dụng.
- Để làm việc gì và ai sẽ nhìn thấy.
- Điều gì xảy ra nếu không cung cấp.
- Người dùng đổi lựa chọn ở đâu.

Ví dụ minh họa cho một ứng dụng làm việc nhóm:

> “Thêm số điện thoại là tùy chọn để bạn nhận nhắc việc qua tin nhắn. Nếu bỏ qua, bạn vẫn dùng được nhắc việc trong ứng dụng. Bạn có thể tắt nhắc qua tin nhắn trong Cài đặt.”

Chỉ dùng lời này khi sản phẩm thực sự có đúng hành vi đó. Nếu số điện thoại còn được dùng cho mục đích khác, lời giải thích phải phản ánh đầy đủ phạm vi liên quan.

### Mặc định bảo vệ hơn, lựa chọn vẫn rõ ràng

- Tài liệu mới nên có phạm vi chia sẻ hẹp phù hợp nhu cầu thay vì công khai ngoài dự kiến.
- Hiển thị rõ đối tượng trước khi người dùng mở rộng chia sẻ.
- Không bật sẵn lựa chọn tùy chọn chỉ vì nhóm muốn tăng tỷ lệ chấp nhận.
- Không làm nút từ chối khó thấy hoặc buộc người dùng đi vòng nhiều bước hơn một cách không cần thiết.
- Tách lựa chọn theo mục đích khi người dùng cần quyết định độc lập.
- Cho phép thay đổi lựa chọn ở nơi dễ tìm; giải thích tác động đến chức năng.

Sự đồng ý của người dùng, khi là cơ chế phù hợp cho hoạt động cụ thể, không thay thế việc chứng minh tính cần thiết và thiết kế bảo vệ dữ liệu. Cơ chế áp dụng phải được xác định theo bối cảnh cùng người phụ trách chuyên môn, không mặc định một hộp kiểm giải quyết mọi nghĩa vụ.

### Kiểm tra bằng nghiên cứu trải nghiệm

Đừng chỉ hỏi “Bạn có hiểu không?”. Hãy yêu cầu người thử nghiệm mô tả ai có thể xem tài liệu, tìm cách tắt một tùy chọn hoặc thu hồi chia sẻ. Đo mức hiểu đúng và khả năng hoàn thành, không xem tỷ lệ bấm “đồng ý” cao là thước đo duy nhất của thiết kế tốt.

## 6. Đặt yêu cầu bảo mật theo hành vi sản phẩm

PM không cần tự quyết định mọi cấu hình kỹ thuật. PM cần bảo đảm các ranh giới sản phẩm được mô tả đủ rõ để đội kỹ thuật thiết kế, triển khai và kiểm chứng.

| Ranh giới | Câu hỏi PM phải làm rõ | Bằng chứng chấp nhận ở mức sản phẩm |
|---|---|---|
| Danh tính | Làm sao xác nhận đúng chủ tài khoản, kể cả khi khôi phục? | Các luồng đăng nhập, đổi thông tin và khôi phục có thiết kế được chuyên gia duyệt. |
| Quyền truy cập | Vai trò nào xem, sửa, xuất, chia sẻ hoặc xóa được gì? | Ma trận quyền có các trường hợp được phép và không được phép, đã kiểm thử. |
| Phạm vi nhóm | Dữ liệu của tổ chức hoặc nhóm nào thuộc về ai? | Không hiển thị dữ liệu ngoài phạm vi được cấp quyền trong các hành trình đã xác định. |
| Thu hồi quyền | Điều gì xảy ra khi thành viên rời nhóm hoặc liên kết bị thu hồi? | Quyền có hiệu lực được cập nhật theo cam kết; giới hạn với bản sao đã tải được giải thích. |
| Dữ liệu khi truyền và lưu | Dữ liệu được bảo vệ ở đâu, ai chịu trách nhiệm? | Đội kỹ thuật cung cấp bằng chứng về cơ chế bảo vệ phù hợp và quản lý bí mật truy cập. |
| Vận hành và hỗ trợ | Nhân viên có cần xem nội dung người dùng không? | Truy cập theo vai trò, chỉ khi có nhu cầu công việc, có dấu vết kiểm tra phù hợp. |
| Khả dụng và khôi phục | Người dùng có lấy lại dữ liệu khi gặp sự cố không? | Kịch bản khôi phục đã được diễn tập theo mục tiêu được thống nhất. |

Ẩn nút trên giao diện không phải bằng chứng rằng quyền đã được kiểm soát. Các điểm cung cấp dữ liệu và thực hiện hành động phải thực thi quyền theo thiết kế. PM yêu cầu đội kỹ thuật chứng minh hành vi đúng mà không tự biến bài toán thành hướng dẫn thử xâm nhập.

### Quyền tối thiểu cho nhân viên và hệ thống

Cấp quyền theo nhu cầu công việc, phân biệt quyền xem với quyền xuất hoặc xóa, xem lại khi đổi vai trò và thu hồi khi không còn nhu cầu. Tránh tài khoản dùng chung vì khó quy trách nhiệm. Quyền hỗ trợ đặc biệt cần có điều kiện sử dụng, giới hạn thời gian và khả năng kiểm tra.

Nhật ký kiểm tra cũng có thể chứa dữ liệu cá nhân. Chỉ ghi sự kiện cần thiết để truy vết, hạn chế nội dung nhạy cảm, bảo vệ quyền xem và đặt thời hạn riêng. Không giải quyết thiếu khả năng quan sát bằng cách ghi toàn bộ yêu cầu, phản hồi hoặc nội dung người dùng.

## 7. Viết yêu cầu có thể kiểm chứng

Yêu cầu “đảm bảo an toàn và tuân thủ” quá rộng để nghiệm thu. Hãy chuyển thành hành vi, phạm vi và bằng chứng cụ thể.

### Ví dụ yêu cầu cho tính năng ghi chú nhóm

**Nhu cầu:** Thành viên tạo ghi chú trong không gian làm việc và biết ai có thể đọc.

**Quyết định thiết kế:** Ghi chú mặc định chỉ thuộc phạm vi được xác định rõ trong không gian hiện tại. Mở rộng chia sẻ là hành động riêng, có hiển thị đối tượng nhận. Nội dung ghi chú không được đưa vào sự kiện phân tích sản phẩm.

**Tiêu chí chấp nhận minh họa:**

1. Trước khi xác nhận tạo hoặc chia sẻ, người dùng nhìn thấy nhãn phạm vi truy cập đúng với trạng thái thực tế.
2. Người không có quyền trong không gian không xem hoặc sửa được ghi chú qua các điểm truy cập do sản phẩm cung cấp.
3. Chuyển thành viên sang vai trò chỉ đọc làm mất khả năng sửa theo ma trận quyền đã duyệt.
4. Thu hồi chia sẻ cập nhật quyền đối với các lần truy cập tiếp theo trong thời gian mục tiêu đã thống nhất. Tài liệu sản phẩm nêu rõ không thể thu hồi mọi bản sao người nhận đã tải hoặc chụp trước đó.
5. Sự kiện phân tích tạo ghi chú chỉ chứa các trường được duyệt, không chứa tiêu đề, nội dung hoặc dữ liệu nhập tự do.
6. Thông báo không hiển thị nội dung ghi chú theo mặc định nếu bối cảnh sử dụng yêu cầu bảo vệ nội dung; người dùng nhìn thấy và hiểu lựa chọn liên quan.
7. Yêu cầu xóa có trạng thái xử lý và kết quả rõ ràng; chính sách áp dụng cho bản sao và các ngoại lệ được ghi cụ thể, không hứa xóa tức thì nếu hệ thống chưa hỗ trợ.

Nhóm phải thay các cụm “thời gian mục tiêu” và “phạm vi đã duyệt” bằng quyết định thực tế trước khi coi yêu cầu sẵn sàng triển khai. Ví dụ trên là khung lập yêu cầu, không phải lời chứng nhận một sản phẩm đã an toàn.

### Mẫu thẻ quyết định dữ liệu

```text
Tính năng / người chịu trách nhiệm:
Vấn đề và giả thuyết giá trị:
Mục đích xử lý cụ thể:
Trường dữ liệu và lý do cần từng trường:
Phương án ít dữ liệu hơn đã xem xét:
Phạm vi truy cập, chia sẻ và nhà cung cấp:
Mặc định, lời giải thích và cách đổi lựa chọn:
Thời hạn lưu, mốc tính và xử lý bản sao:
Rủi ro, biện pháp giảm thiểu, rủi ro còn lại:
Bằng chứng nghiệm thu và người phê duyệt:
Ngày hoặc điều kiện xem lại quyết định:
```

Thẻ này nối lý do chọn thiết kế với backlog và bằng chứng. Nó giúp nhóm tránh thu thêm dữ liệu ở một lần sửa nhỏ mà không nhận ra phạm vi ban đầu đã thay đổi.

## 8. Ưu tiên rủi ro cùng giá trị sản phẩm

Không nên để mọi công việc bảo vệ dữ liệu ở cuối backlog vì khó gắn trực tiếp với doanh thu. Cũng không nên coi mọi rủi ro có cùng mức khẩn cấp.

Đánh giá tối thiểu theo các chiều:

- **Tác động:** Người dùng có thể bị lộ thông tin, mất quyền kiểm soát, mất dữ liệu hay không hoàn thành công việc như thế nào?
- **Phạm vi:** Bao nhiêu người và nhóm người nào có thể bị ảnh hưởng? Nhóm nhỏ nhưng dễ bị tổn thương vẫn có thể cần ưu tiên cao.
- **Khả năng xảy ra:** Thiết kế hiện tại và bằng chứng vận hành cho thấy điều gì? Chưa từng ghi nhận sự cố không đồng nghĩa khả năng thấp.
- **Khả năng phát hiện và khắc phục:** Có biết khi nào xảy ra không? Có thu hồi quyền, dừng xử lý và phục hồi được không?
- **Mức cần thiết:** Dữ liệu hoặc quyền đang tạo rủi ro có thực sự cần cho giá trị cốt lõi không?

Nhóm có thể dùng thang định tính thấp, vừa, cao để trao đổi, nhưng phải ghi căn cứ và phần chưa biết. Không dùng một điểm số tổng hợp để hợp thức hóa việc bỏ qua một ranh giới an toàn quan trọng.

### Bốn cách xử lý rủi ro ở mức sản phẩm

1. **Tránh:** Bỏ trường dữ liệu hoặc tính năng chia sẻ không cần thiết.
2. **Giảm:** Thu hẹp đối tượng, giảm thời hạn lưu, thêm kiểm soát và bằng chứng kiểm thử.
3. **Giới hạn phạm vi ra mắt:** Chưa mở cho một bối cảnh chưa có biện pháp bảo vệ thích hợp. Phạm vi nhỏ không thay thế yêu cầu bảo vệ cơ bản.
4. **Chấp nhận có kiểm soát:** Người có thẩm quyền ghi nhận rủi ro còn lại, lý do, điều kiện theo dõi và thời điểm xem lại. PM không tự nhận quyền chấp nhận mọi rủi ro thay cho tổ chức hoặc người dùng.

Ví dụ, hoãn một bảng phân tích có dữ liệu cấp cá nhân để ra mắt báo cáo tổng hợp thường là một lựa chọn phạm vi tốt hơn việc triển khai vội rồi hẹn bổ sung kiểm soát sau. Ngược lại, thiếu cơ chế ngăn người ngoài nhóm đọc nội dung riêng là điều kiện chặn ra mắt, không phải hạng mục trang trí có thể đánh đổi lấy giao diện đẹp hơn.

### Phân công trách nhiệm

PM chịu trách nhiệm làm rõ giá trị, phạm vi, tiêu chí chấp nhận và đánh đổi sản phẩm. Thiết kế chịu trách nhiệm làm rõ lựa chọn và khả năng sử dụng. Kỹ thuật và bảo mật xác định, triển khai, xác minh biện pháp bảo vệ. Người phụ trách pháp lý hoặc quyền riêng tư đánh giá các yêu cầu áp dụng trong bối cảnh cụ thể. Vận hành và hỗ trợ bảo đảm quy trình thực tế khớp với điều sản phẩm hứa.

Mỗi rủi ro cần một chủ sở hữu, ngày xử lý dự kiến và bằng chứng đóng. Một cuộc họp “đã trao đổi với bảo mật” chưa phải bằng chứng hoàn tất.

## 9. Thiết kế đo lường mà không tạo thêm kho dữ liệu dư thừa

Số liệu giúp kiểm chứng giả thuyết, nhưng bản thân hệ thống đo lường cũng là một luồng dữ liệu cần thiết kế.

### Ví dụ sự kiện giới hạn trường

```json
{
  "event_name": "workspace_note_created",
  "schema_version": 1,
  "entry_point": "workspace_home",
  "result": "success"
}
```

Đây là hợp đồng sự kiện giả định, không phải cấu hình có thể đưa thẳng vào mọi hệ thống. Nếu mục tiêu chỉ là đếm lượt tạo thành công, chưa có lý do tự động thêm nội dung ghi chú hoặc hồ sơ người dùng. Nếu cần tính số người dùng duy nhất, nhóm phải bổ sung một thiết kế định danh tối thiểu được đánh giá riêng, cùng mục đích và thời hạn lưu.

Cần kiểm tra cả các trường mà SDK tự bổ sung, chẳng hạn định danh, thông tin thiết bị hoặc dữ liệu về kết nối. Việc nhóm không viết các trường đó trong mẫu JSON không chứng minh chúng không được gửi. Có thể dùng danh sách trường được phép để giới hạn payload, kết hợp kiểm tra dữ liệu thực tế trong môi trường được phê duyệt.

### Kết hợp chỉ số giá trị với chỉ số bảo vệ

| Chỉ số | Định nghĩa minh họa | Cách đọc và giới hạn |
|---|---|---|
| Tỷ lệ hoàn thành tạo ghi chú | Số phiên hoàn thành / số phiên bắt đầu trong cùng cửa sổ đo. | Phải định nghĩa phiên và xử lý sự kiện trùng; không tự diễn giải là tỷ lệ người dùng. |
| Mức hiểu đúng phạm vi chia sẻ | Số người thử nghiệm trả lời đúng / số người có trả lời hợp lệ. | Dùng trong nghiên cứu có thiết kế; chú ý tính đại diện của mẫu. |
| Tỷ lệ xử lý xóa đúng hạn | Số yêu cầu đến hạn trong kỳ được hoàn tất đúng cam kết / tổng số yêu cầu đến hạn trong kỳ. | Không loại yêu cầu tồn đọng để làm đẹp tỷ lệ; công bố riêng trạng thái ngoại lệ được chấp thuận. |
| Mức giảm dữ liệu | Số trường không cần thiết đã bỏ, số luồng đã ngừng, hoặc lượng dữ liệu chi tiết đã giảm theo cùng cách đo. | Không cộng các đơn vị khác nhau thành một tỷ lệ không có ý nghĩa. |
| Chất lượng kiểm soát truy cập | Số trường hợp kiểm thử quyền đạt / tổng trường hợp trong phạm vi đã duyệt. | Phải nêu độ bao phủ; tỷ lệ đạt cao không chứng minh không còn rủi ro ngoài phạm vi kiểm thử. |

Một “hàng rào” đo lường là điều kiện không được xấu đi trong khi tối ưu mục tiêu khác. Ví dụ: tăng tỷ lệ hoàn thành biểu mẫu nhưng không làm giảm khả năng từ chối mục đích tùy chọn hoặc mức hiểu đúng về chia sẻ.

Không tối ưu tỷ lệ đồng ý bằng cách gây khó từ chối. Không xóa dấu vết vận hành cần thiết chỉ để báo cáo ít sự cố hơn. Ít sự cố được ghi nhận có thể phản ánh bảo vệ tốt hơn, nhưng cũng có thể phản ánh thiếu khả năng phát hiện; cần đọc cùng bằng chứng khác.

## 10. Sản phẩm mẫu: quyết định MVP cho một công cụ ghi chú nhóm

Đây là tình huống giả định độc lập để luyện cách ra quyết định, không phải dữ kiện của một sản phẩm đang vận hành.

### Bối cảnh và đề bài

Một nhóm chuẩn bị ra mắt công cụ ghi chú cho các nhóm dự án nhỏ. Nhu cầu được ưu tiên là tạo ghi chú nhanh, biết ai có thể đọc và tìm lại nội dung đã tạo. Nhóm đề xuất:

- Tài khoản bắt buộc có email, tên hiển thị, số điện thoại và ngày sinh đầy đủ.
- Ghi chú mới có liên kết chia sẻ rộng để dễ cộng tác.
- Sự kiện phân tích chứa tiêu đề và 200 ký tự đầu của ghi chú để “hiểu nhu cầu”.
- Nhân viên hỗ trợ đều được xem nội dung của mọi không gian làm việc.
- Lưu mọi sự kiện chi tiết vô thời hạn để tiện xây báo cáo sau này.

Giả định MVP không có tính năng nhắc việc qua tin nhắn và không có yêu cầu nghiệp vụ đã được xác nhận về ngày sinh. Nhóm cần số liệu đánh giá tỷ lệ hoàn thành tạo ghi chú, chưa cần phân tích nội dung. Đây là các giả định của bài tập; không tự suy rộng sang sản phẩm khác.

**Nhiệm vụ:** Đề xuất dữ liệu cần giữ, dữ liệu nên bỏ, mặc định chia sẻ, quyền hỗ trợ và điều kiện ra mắt. Nêu ít nhất một đánh đổi về giá trị, chi phí hoặc khả năng đo lường.

### Phần tự đối chiếu

**Quyết định 1: Thu hẹp dữ liệu tài khoản.** Giữ email nếu thiết kế đăng nhập và khôi phục tài khoản thực sự cần. Xem xét tên hiển thị ở mức phục vụ cộng tác. Bỏ yêu cầu số điện thoại và ngày sinh vì chưa có mục đích được chứng minh trong MVP. Không gọi email là bắt buộc cho mọi sản phẩm; đây là quyết định phụ thuộc phương án tài khoản đã chọn.

**Quyết định 2: Mặc định phạm vi hẹp và dễ hiểu.** Dùng phạm vi truy cập phù hợp không gian làm việc đã xác định, hiển thị rõ ai được đọc. Nếu có chia sẻ ngoài không gian, biến nó thành hành động riêng và kiểm chứng cơ chế thu hồi trước khi mở. Khi chưa đủ khả năng kiểm soát, hoãn chia sẻ ngoài thay vì mặc định mở rộng.

**Quyết định 3: Không đưa nội dung vào phân tích.** Bỏ tiêu đề và đoạn trích khỏi sự kiện. Đo bắt đầu, kết quả và lỗi đã giới hạn. Nếu cần hiểu nhu cầu sâu hơn, thực hiện nghiên cứu riêng có phạm vi, tuyển chọn người tham gia và thời hạn dữ liệu rõ ràng.

**Quyết định 4: Giới hạn hỗ trợ.** Cung cấp thông tin trạng thái đủ để hỗ trợ trước, không mặc định cấp quyền đọc nội dung. Nếu một ca cụ thể thực sự cần tiếp cận nội dung, có quy trình được duyệt, đúng thẩm quyền, giới hạn quyền, thời gian và lưu dấu vết phù hợp.

**Quyết định 5: Đặt thời hạn và phân lớp dữ liệu.** Giả sử nhóm chọn lưu sự kiện phân tích chi tiết trong 30 ngày tính từ lúc phát sinh để phục vụ cửa sổ đánh giá MVP. Đây là đề xuất học tập cần được đánh giá và kiểm chứng, không phải thời hạn theo luật. Báo cáo dài hạn chỉ giữ dữ liệu tổng hợp đủ mục đích sau khi đánh giá khả năng nhận diện lại. Dữ liệu vận hành, nhật ký kiểm tra và sao lưu có chính sách riêng, không tự động dùng cùng một thời hạn.

**Đánh đổi:** Nhóm giảm khả năng phân tích nội dung theo từng tài khoản và cần đầu tư vào nghiên cứu có chủ đích. Bù lại, MVP có ít dữ liệu nhạy cảm hơn, thông điệp sản phẩm dễ giải thích hơn và phạm vi bảo vệ, xử lý xóa nhỏ hơn. Việc đánh đổi được ghi lại để tránh bổ sung âm thầm các trường đã bỏ trong một lần nâng cấp sau.

**Điều kiện ra mắt:** Chứng minh ranh giới quyền hoạt động đúng, dữ liệu phân tích không mang nội dung ngoài danh sách cho phép, luồng xóa và thời hạn lưu được thực thi, hỗ trợ hiểu phạm vi được phép, lời giải thích trên sản phẩm khớp với hành vi thực tế. Nếu các điều kiện này chưa đạt, giảm phạm vi hoặc lùi phần tính năng liên quan.

### Bộ quyết định đầu ra để đưa vào backlog và nghiệm thu

Dưới đây là bản điền hoàn chỉnh cho tình huống trên, không phải chính sách áp dụng chung. Các thời hạn là **lựa chọn thiết kế giả định để kiểm thử**; trước khi triển khai thật, người phụ trách quyền riêng tư, bảo mật và kỹ thuật phải đánh giá khả năng thực hiện cùng các yêu cầu áp dụng.

**Thẻ NOTE-MVP-01:** PM sở hữu quyết định phạm vi; trưởng kỹ thuật sở hữu thực thi và bằng chứng; người phụ trách quyền riêng tư/bảo mật rà soát rủi ro còn lại. Giá trị cần kiểm chứng là tạo ghi chú nhanh và nhận biết đúng người được đọc. MVP không có chia sẻ công khai, không tiếp thị qua điện thoại và không phân tích nội dung. Quyết định được xem lại sau cửa sổ đánh giá MVP 30 ngày hoặc ngay khi thêm người nhận dữ liệu, SDK hay mục đích mới, tùy điều kiện nào đến trước.

| Hạng mục | Quyết định đã chốt cho bản mẫu | Bằng chứng cần đính kèm trước khi ra mắt |
|---|---|---|
| Tài khoản | Email phục vụ đăng nhập/khôi phục; tên hiển thị phục vụ cộng tác. Không hỏi điện thoại và ngày sinh. | Biểu mẫu, hợp đồng dữ liệu và luồng khôi phục khớp nhau; không có trường bị bỏ trong luồng thu tự động. |
| Ghi chú | Tiêu đề và nội dung chỉ phục vụ lưu/tìm lại trong không gian có quyền; không gửi sang phân tích hoặc báo cáo lỗi. | Mẫu dữ liệu thử tại từng đích và kiểm thử quyền theo không gian. |
| Chia sẻ | Thành viên đang có quyền của không gian mới được xem; nhãn ghi “Thành viên không gian này”. Không tạo liên kết công khai. | Ma trận quyền và các ca đúng/sai quyền, đổi vai trò, rời nhóm đều đạt. |
| Hỗ trợ | Mặc định chỉ xem trạng thái chức năng, không xem nội dung. Mọi truy cập nội dung ngoại lệ phải có phê duyệt đúng thẩm quyền cho ca hỗ trợ, tự hết hạn sau tối đa 1 giờ, được ghi nhận và rà soát. | Kiểm thử quyền mặc định, hết hạn và nhật ký tối thiểu; không ghi chính nội dung được hỗ trợ vào nhật ký. |
| Phân tích | Chỉ nhận tên sự kiện, phiên bản lược đồ, điểm vào và kết quả theo danh sách giá trị định trước ở mục 9. Không có tiêu đề, nội dung, email hay định danh người dùng trong luồng này. | Kiểm tra cả payload ứng dụng lẫn trường SDK/dịch vụ tự thêm; cấu hình mặc định không tự thu ngoài danh sách. |
| Đo giá trị | Theo dõi số sự kiện tạo thành công nhận được trong vận hành; chưa coi là số lượt duy nhất khi chưa xử lý gửi lại. Đo tỷ lệ hoàn thành nhiệm vụ bằng nghiên cứu dùng dữ liệu giả, chỉ lưu tổng số bắt đầu/hoàn thành của nhóm thử. | Báo cáo phân biệt sự kiện, nhiệm vụ và người dùng; không suy ra tỷ lệ theo phiên từ sự kiện chưa có cơ chế phiên. |

Việc tách cách đo là một giới hạn có chủ đích: nhóm vẫn kiểm chứng được giả thuyết hoàn thành thao tác nhưng chưa có tỷ lệ hoàn thành theo phiên ngoài thực tế. Nếu sau MVP thật sự cần chỉ số đó, phải thiết kế riêng cơ chế liên kết tối thiểu, khử trùng lặp, thời hạn và đánh giá lại rủi ro trước khi thu thêm dữ liệu.

**Chính sách vòng đời của bản mẫu:**

| Nhóm dữ liệu | Mốc và thời hạn giả định | Chủ sở hữu thực thi |
|---|---|---|
| Tài khoản và nội dung thuộc phạm vi yêu cầu xóa hợp lệ | Vô hiệu hóa truy cập liên quan khi xác nhận yêu cầu; xóa khỏi nơi lưu chính và bản sao vận hành trong tối đa 7 ngày kể từ xác nhận. | Kỹ thuật vận hành; PM theo dõi trạng thái và lời hứa trên sản phẩm. |
| Sự kiện phân tích không chứa nội dung | Xóa khi đủ 30 ngày từ lúc phát sinh; chỉ giữ báo cáo tổng theo tuần tối đa 90 ngày từ cuối tuần báo cáo, không chia nhóm nhỏ hoặc ghép bộ lọc để truy cá nhân. | Người phụ trách phân tích. |
| Nhật ký kiểm tra quyền và thao tác hỗ trợ | Chỉ giữ chủ thể thực hiện, loại thao tác, đối tượng tham chiếu cần thiết và thời điểm; xóa khi đủ 90 ngày từ thao tác, không chứa nội dung ghi chú. | Người phụ trách bảo mật/vận hành. |
| Sao lưu | Bản sao hết hạn khi đủ 35 ngày từ lúc tạo; không phục vụ truy cập thông thường. Khi phục hồi phải áp lại danh sách xóa trước khi mở truy cập, không làm sống lại nội dung đã xóa. | Kỹ thuật vận hành. |

Danh sách đối soát xóa chỉ giữ tham chiếu tối thiểu, có quyền riêng và được xóa khi không còn bản sao cần đối soát. Nếu có yêu cầu giữ lại được người có thẩm quyền xác nhận, phải ghi phạm vi, lý do, quyền truy cập và ngày xem lại ngoại lệ; không âm thầm đổi trạng thái thành “đã xóa mọi nơi”. Không thu thêm dữ liệu định danh chỉ để phục vụ bằng chứng đóng yêu cầu.

**Tiêu chí chấp nhận Given–When–Then cho bản mẫu:**

1. **Cho trước** người dùng đang ở không gian A, **khi** tạo ghi chú, **thì** phạm vi hiển thị là thành viên A và không tự sinh liên kết công khai.
2. **Cho trước** một thành viên chỉ thuộc B, **khi** dùng chức năng xem/sửa ghi chú A do sản phẩm cung cấp, **thì** không nhận nội dung hoặc thực hiện được thay đổi; kiểm tra bằng tài khoản thử đã được phê duyệt.
3. **Cho trước** một thành viên A vừa bị thu hồi quyền, **khi** có lần truy cập trực tuyến tiếp theo sau khi thao tác thu hồi được xác nhận, **thì** người đó không còn nhận nội dung mới. Giao diện giải thích rằng bản đã tải hoặc chụp trước đó không thể bị thu hồi bằng chức năng này.
4. **Cho trước** một lượt tạo ghi chú, **khi** kiểm tra dữ liệu thử tại đích phân tích, **thì** chỉ có trường/giá trị được duyệt và không có nội dung trong cả thuộc tính tự động; thiếu bằng chứng này thì chưa đạt.
5. **Cho trước** yêu cầu xóa hợp lệ đã xác nhận ở D0, **khi** đến D+7, **thì** nơi lưu chính và bản sao vận hành không còn dữ liệu thuộc phạm vi đó; bản sao lưu còn tồn tại được giới hạn và đối soát đến hết chu kỳ 35 ngày từ lúc tạo từng bản. Trạng thái người dùng phải phân biệt hai giai đoạn.
6. **Cho trước** bản sao lưu cần phục hồi, **khi** diễn tập bằng dữ liệu giả có yêu cầu xóa trước đó, **thì** danh sách xóa được áp lại trước khi mở truy cập; nếu nội dung xuất hiện lại thì ca kiểm thử thất bại và chặn ra mắt luồng liên quan.

**Ba lý do thiết kế:** (1) Bỏ điện thoại/ngày sinh giảm phạm vi rủi ro mà không mất giá trị MVP đã xác nhận. (2) Không chia sẻ công khai và không cấp quyền nội dung mặc định cho hỗ trợ giảm số ranh giới phải bảo vệ, nhưng vẫn giữ cộng tác trong nhóm. (3) Tách dữ liệu phân tích, dữ liệu vận hành và sao lưu giúp mỗi loại có đúng thời hạn và bằng chứng, thay vì dùng một lời hứa xóa chung không thực hiện được.

**Nhánh ngoại lệ:** Nếu diễn tập cho thấy phục hồi sao lưu làm hiện lại ghi chú đã xóa, trưởng kỹ thuật ghi lỗi chặn ra mắt, vận hành dừng việc mở bản phục hồi cho người dùng và áp lại đối soát xóa rồi kiểm thử lại. PM không đổi câu chữ thành “đã xóa” để vượt cổng nghiệm thu. Nếu cần hỗ trợ trường hợp người dùng đã tải bản sao trước lúc thu hồi quyền, giải thích giới hạn đã công bố; không hứa xóa từ xa các bản nằm ngoài quyền kiểm soát sản phẩm.

## 11. Từ điều kiện ra mắt đến vận hành liên tục

### Trước khi ra mắt

- Xác nhận mục đích, dữ liệu, nơi nhận và thời hạn của từng luồng quan trọng.
- Hoàn tất đánh giá cần thiết với các chuyên gia và ghi các điểm còn chưa chắc chắn.
- Kiểm tra quyền theo vai trò và theo phạm vi nhóm, gồm cả đổi vai trò và thu hồi.
- Kiểm chứng payload phân tích, báo cáo lỗi, thông báo và công cụ hỗ trợ bằng dữ liệu thử phù hợp.
- Kiểm thử hành trình đổi lựa chọn, xuất và xóa trong phạm vi tính năng đã cam kết.
- Đối chiếu lời giới thiệu, nội dung bán hàng, giao diện và hướng dẫn hỗ trợ với sản phẩm thực tế.
- Xác định người trực xử lý rủi ro, đường liên hệ nội bộ, điều kiện tạm dừng tính năng và quyền quyết định.

Không dùng “an toàn tuyệt đối”, “không lưu dữ liệu” hoặc “xóa ngay mọi nơi” làm thông điệp định vị nếu không có bằng chứng phù hợp cho đúng phạm vi tuyên bố. Khả năng bảo vệ dữ liệu có thể tạo niềm tin, nhưng thông điệp phải dựa trên hành vi đã kiểm chứng.

### Sau khi ra mắt

Theo dõi cả chỉ số giá trị và hàng rào bảo vệ. Kiểm tra thay đổi SDK, quyền nhân viên, phạm vi nhà cung cấp và dữ liệu thực thu có còn đúng thiết kế không. Mỗi tính năng mới, nhóm người dùng mới hoặc cách sử dụng dữ liệu mới là một lý do xem lại bản đồ dữ liệu.

Định kỳ dọn luồng thu thập đã hết mục đích, quyền không còn cần và dữ liệu quá hạn. Khi khôi phục từ sao lưu, có quy trình tránh làm sống lại dữ liệu đã được xử lý xóa ngoài chính sách. Giải thích rõ giới hạn của hệ thống sao lưu, thời điểm xử lý và ngoại lệ chính đáng thay vì hứa quá khả năng.

Nếu phát hiện dữ liệu bị xử lý sai phạm vi, nhóm cần báo đúng đầu mối, giới hạn ảnh hưởng, giữ bằng chứng cần thiết với quyền truy cập phù hợp và làm rõ sự việc. Việc thông báo cho người bị ảnh hưởng hoặc cơ quan liên quan cần người có thẩm quyền xác định nội dung và yêu cầu áp dụng. Không suy đoán nguyên nhân, không che giấu và không công bố dữ liệu nhạy cảm trong quá trình xử lý.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “Có mã hóa là đã giải quyết quyền riêng tư.” | Mã hóa không chứng minh tính cần thiết hoặc đúng mục đích; kho được bảo vệ vẫn có thể giữ ngày sinh dư thừa. | Xét tính cần thiết trước: bỏ ngày sinh chưa có mục đích, rồi bảo vệ dữ liệu còn lại. |
| “Có nút đồng ý thì có thể thu mọi thứ.” | Lựa chọn có thể thiếu hiểu biết, bị ép hoặc không phù hợp bối cảnh; người dùng không kiểm soát được mục đích tùy chọn. | Tách mục đích, giải thích hệ quả từ chối và kiểm tra người dùng vẫn dùng được phần chức năng không phụ thuộc lựa chọn đó. |
| “Bỏ tên là vô danh.” | Định danh khác và tổ hợp hành vi vẫn liên kết được; nhóm có thể chia sẻ dữ liệu với cảm giác an toàn sai. | Ghi đúng là thay định danh, giới hạn bảng ánh xạ và đánh giá khả năng nhận diện lại trước khi chia sẻ. |
| “Thu trước, biết đâu sau này cần.” | Mở rộng rủi ro và chi phí trước khi có giá trị được chứng minh. | Gắn mỗi trường với quyết định, chủ sở hữu và thời hạn; không thêm trường nếu chưa chỉ ra được quyết định cần phục vụ. |
| “Xóa khỏi giao diện là đã xóa.” | Dữ liệu còn ở bản sao, báo cáo hoặc nhà cung cấp, có thể tái xuất hiện khi khôi phục. | Đối soát từng đích trong bản đồ vòng đời, diễn tập khôi phục và tách trạng thái xóa nơi lưu chính với hết hạn sao lưu. |
| “Chỉ nội bộ xem thì không đáng lo.” | Quyền quá rộng vẫn dẫn đến lộ nội dung hoặc dùng sai mục đích; tài khoản dùng chung còn làm mất khả năng quy trách nhiệm. | Tách quyền theo vai trò và cá nhân; hỗ trợ không xem nội dung mặc định, quyền ngoại lệ có phê duyệt, hết hạn và kiểm tra. |
| “Ra mắt nhỏ thì có thể bỏ qua kiểm soát.” | Ít người dùng không loại bỏ tác động nghiêm trọng với từng người nếu ranh giới quyền bị sai. | Đặt kiểm thử ranh giới quyền làm cổng ra mắt; hoãn chia sẻ ngoài nhóm nếu chưa chứng minh kiểm soát đạt. |
| “Bảo mật là việc riêng của kỹ thuật.” | Phạm vi, mặc định, thông điệp và chỉ số liên quan nhiều vai trò; giao khoán khiến lời hứa sản phẩm không được đối chiếu với hành vi. | PM ghi chủ sở hữu từng điều kiện và yêu cầu bằng chứng cùng thiết kế/kỹ thuật/vận hành trước khi duyệt thông điệp ra mắt. |

## Bài thực hành

Các bài độc lập, dùng dữ kiện giả định riêng. Không cộng dữ liệu hoặc thời hạn giữa các bài và không sử dụng dữ liệu người thật khi thực hành.

### Bài 1. Rút gọn biểu mẫu trước khi xây dựng

**Đầu vào:** Một ứng dụng cộng tác dùng email để đăng nhập/khôi phục và dùng tên hiển thị để phân biệt thành viên trong nhóm. Biểu mẫu đề xuất có năm trường: email, tên hiển thị, số điện thoại, ngày sinh đầy đủ, thành phố. MVP không gửi tin nhắn, không có chức năng theo độ tuổi hoặc theo khu vực và chưa có yêu cầu nghiệp vụ khác cho ba trường cuối.

**Đầu ra:** Lập bảng đủ năm trường gồm mục đích, giữ/bỏ và lý do. Viết một câu giải thích tại biểu mẫu phản ánh đúng những gì MVP thực sự làm. Nêu điều kiện cần trước khi bổ sung lại một trường đã bỏ.

### Bài 2. Kiểm tra ranh giới quyền và ngoại lệ bản sao

**Đầu vào:** Ghi chú chỉ thuộc không gian A. Linh là biên tập viên A; An chỉ thuộc B; Bình vừa rời A và việc thu hồi đã được hệ thống xác nhận; Chi đã tải một bản được phép lúc còn là thành viên A rồi mới rời nhóm. Bản tải xuống của Chi nằm ngoài quyền kiểm soát của ứng dụng. Chính sách yêu cầu không cấp nội dung mới qua truy cập trực tuyến sau xác nhận thu hồi.

**Đầu ra:** Viết bốn tiêu chí Given–When–Then, mỗi người một tiêu chí, có kết quả mong đợi rõ ràng. Thêm một câu giao diện giải thích trung thực giới hạn thu hồi; không dùng việc ẩn nút làm bằng chứng duy nhất.

### Bài 3. Sửa hợp đồng sự kiện đo lường

**Đầu vào:** PM chỉ cần đếm lượt tạo ghi chú thành công theo điểm vào; không cần số người dùng duy nhất. Payload thử đang có dạng sau; mọi chuỗi nội dung đều là dữ liệu giả:

```json
{
  "event_name": "workspace_note_created",
  "schema_version": 1,
  "entry_point": "workspace_home",
  "result": "success",
  "email": "member@example.invalid",
  "title": "Ghi chú giả định",
  "preview": "Nội dung giả định dùng để kiểm thử"
}
```

SDK còn tự thêm mã thiết bị và văn bản chẩn đoán tự do. Chưa có đánh giá chứng minh hai thuộc tính đó cần cho mục đích này.

**Đầu ra:** Viết JSON tối thiểu và danh sách trường/giá trị được phép. Nêu hai điểm kiểm chứng để xác nhận dữ liệu tới đích đúng hợp đồng, bao gồm phần tự thu của SDK. Giải thích vì sao số sự kiện chưa phải số người dùng hoặc tỷ lệ hoàn thành theo phiên.

### Bài 4. Ra quyết định khi thiếu bằng chứng và giới hạn năng lực

**Đầu vào:** D0 là thời điểm xác nhận một yêu cầu xóa hợp lệ. Bản mẫu cam kết vô hiệu hóa truy cập dữ liệu liên quan khi xác nhận và xóa nơi lưu chính trong tối đa 7 ngày từ D0; sao lưu hết hạn khi đủ 35 ngày từ lúc tạo. Bài này chỉ có một bản sao lưu chứa dữ liệu liên quan, tạo ở D−5 và không phát sinh thêm bản sao chứa dữ liệu đó. Kiểm thử quyền 8/8 đạt; SDK vẫn gửi thuộc tính chưa duyệt; chưa kiểm chứng xóa nơi lưu chính hoặc phục hồi không làm sống lại dữ liệu. Thông điệp ra mắt đang ghi “Xóa ngay lập tức ở mọi nơi”. Nhóm chỉ xử lý được hai hạng mục trước buổi xét duyệt tới.

**Đầu ra:** Tính hai hạn xử lý từ các mốc đã cho. Liệt kê ba điều kiện chưa đạt, chọn hai hạng mục ưu tiên kèm lý do và ghi rõ go/no-go nếu hạng mục còn lại chưa xong. Viết thông điệp xóa thay thế đúng giới hạn của bài và nêu một bằng chứng cần có trước khi dùng thông điệp đó.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án bốn bài thực hành</summary>

**Bài 1.**

| Trường | Mục đích đã có | Quyết định và lý do |
|---|---|---|
| Email | Đăng nhập và khôi phục | Giữ vì phương án tài khoản của bài thực sự cần; không tự thêm mục đích tiếp thị. |
| Tên hiển thị | Phân biệt thành viên | Giữ ở mức đủ cho cộng tác; không buộc cung cấp họ tên pháp lý nếu không có nhu cầu khác. |
| Số điện thoại | Chưa có | Bỏ; MVP không có chức năng cần trường này. |
| Ngày sinh đầy đủ | Chưa có | Bỏ; không có mục đích theo độ tuổi đã được xác nhận. |
| Thành phố | Chưa có | Bỏ; sản phẩm không có chức năng theo khu vực. |

Câu tại biểu mẫu có thể là: “Email dùng để đăng nhập và khôi phục tài khoản; tên hiển thị giúp thành viên trong không gian nhận ra bạn.” Chỉ sử dụng sau khi xác nhận hành vi thực tế đúng như vậy. Trước khi thêm lại trường đã bỏ, nhóm phải xác định vấn đề cụ thể, chứng minh tính cần thiết so với phương án ít dữ liệu hơn, quyết định quyền/thời hạn và kiểm chứng lời giải thích. “Sau này có thể cần” chưa đáp ứng điều kiện đó.

**Bài 2.**

1. Cho trước Linh là biên tập viên A, khi xem và sửa ghi chú A qua chức năng được cấp, thì thao tác được chấp nhận theo ma trận quyền; đây là ca được phép, tránh kiểm soát quá mức làm hỏng cộng tác.
2. Cho trước An chỉ thuộc B, khi yêu cầu xem ghi chú A qua điểm truy cập sản phẩm, thì không nhận nội dung và không sửa được; ranh giới phải dựa vào phạm vi được cấp chứ không phải nút đang hiển thị.
3. Cho trước thu hồi quyền Bình đã được xác nhận, khi Bình có lần truy cập trực tuyến tiếp theo, thì không nhận nội dung mới hay thực hiện sửa; kiểm tra cả quyền có hiệu lực sau thay đổi.
4. Cho trước Chi có bản tải hợp lệ từ trước, khi quyền trực tuyến bị thu hồi, thì Chi không lấy thêm nội dung qua sản phẩm nhưng ứng dụng không tuyên bố đã xóa bản ngoại tuyến đó; không thể chứng minh thu hồi một bản ngoài quyền kiểm soát bằng kiểm thử máy chủ.

Câu giao diện: “Thu hồi sẽ chặn truy cập trực tuyến tiếp theo sau khi xác nhận; bản đã tải hoặc chụp trước đó có thể vẫn còn ở người nhận.” Câu này nêu cả hiệu lực lẫn giới hạn thay vì tạo kỳ vọng xóa từ xa.

**Bài 3.** JSON tối thiểu:

```json
{
  "event_name": "workspace_note_created",
  "schema_version": 1,
  "entry_point": "workspace_home",
  "result": "success"
}
```

Trong phạm vi bài, chỉ cho phép bốn khóa trên với đúng các giá trị mẫu đã nêu; thêm điểm vào khác phải cập nhật danh sách giá trị trước. Không chuyển email, tiêu đề hay đoạn trích sang trường chẩn đoán để lách hợp đồng. Kiểm chứng (1) cấu hình/lược đồ SDK và payload thực gửi trong môi trường thử được duyệt, bao gồm thuộc tính tự động; (2) bản ghi tại nơi nhận cùng báo cáo lỗi liên quan để bảo đảm không xuất hiện trường ngoài danh sách. Nếu SDK không tắt được phần thu không cần thiết, thay công cụ hoặc chưa bật luồng đó; chỉ lọc sau khi đã gửi cho bên ngoài không giải quyết được lần tiết lộ ban đầu.

Một người có thể tạo nhiều ghi chú và một sự kiện có thể được gửi lại. Vì chưa có thiết kế định danh, phiên và xử lý trùng, số bản ghi không tự trở thành số người dùng duy nhất hay tỷ lệ hoàn thành. Nhóm phải ghi rõ đơn vị là sự kiện nhận được và giới hạn đếm trùng trước khi công bố số lượt thành công tin cậy.

**Bài 4.** Hạn xóa nơi lưu chính là chậm nhất D+7; bản sao lưu cụ thể hết hạn ở D+30 vì đã tồn tại 5 trong tổng 35 ngày. D+30 không phải hạn sao lưu chung cho mọi sản phẩm; kết quả dựa vào giả định chỉ có bản D−5 và không phát sinh bản chứa dữ liệu mới. Khi khôi phục trước hạn, vẫn phải áp lại danh sách xóa trước khi mở truy cập.

Ba điều kiện chưa đạt là: SDK gửi ngoài danh sách; thiếu bằng chứng cho xóa/khôi phục; thông điệp hứa vượt hành vi đã thiết kế. Có thể ưu tiên **ngừng SDK chưa duyệt và kiểm tra luồng không còn phát sinh** cùng **kiểm chứng xóa/khôi phục, khắc phục nếu không đạt** vì chúng liên quan trực tiếp phạm vi dữ liệu và nguy cơ tái xuất hiện. Hai ưu tiên đó không xóa bỏ điều kiện thứ ba: nếu thông điệp chưa được sửa/kiểm tra, quyết định vẫn **no-go** cho phạm vi ra mắt này. Tám ca quyền đạt không bù được ba khoảng trống thuộc loại khác; nếu hai hạng mục ưu tiên chưa hoàn thành thì càng chưa đủ điều kiện.

Thông điệp thay thế cho đúng bài: “Sau khi yêu cầu xóa được xác nhận, truy cập liên quan bị vô hiệu hóa; dữ liệu được xóa khỏi nơi lưu chính trong tối đa 7 ngày. Bản sao lưu đã nêu hết hạn sau 35 ngày từ lúc tạo, tương ứng D+30 với yêu cầu này, và dữ liệu đã xóa phải được loại lại trước khi mở truy cập từ bản phục hồi.” Cần có bằng chứng vô hiệu hóa, hoàn tất xóa và diễn tập phục hồi phù hợp trước khi coi đây là cam kết có thể cung cấp. Không công bố thông điệp như sự thật vận hành khi các phép kiểm chứng vẫn đang chờ.

</details>

## Câu hỏi tự kiểm tra

1. Một cơ sở dữ liệu được mã hóa tốt có thể vẫn vi phạm nguyên tắc tối thiểu hóa không? Vì sao?
2. Vì sao thay email bằng một mã ổn định chưa đủ để gọi dữ liệu là vô danh?
3. Mặc định bảo vệ dữ liệu và lời giải thích tại điểm thu khác nhau như thế nào? Có thể bỏ một trong hai không?
4. Điều gì có thể xảy ra nếu nhóm chỉ kiểm tra payload do ứng dụng tự khai báo mà không kiểm tra SDK và nơi nhận?
5. Khi nào có thể kết luận một yêu cầu xóa đã hoàn tất, và tại sao mốc bắt đầu thời hạn quan trọng?
6. Vì sao PM không nên dùng điểm rủi ro trung bình hoặc kết quả kiểm thử đạt cao để bỏ qua một điều kiện chặn ra mắt?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án sáu câu hỏi tự kiểm tra</summary>

1. **Có.** Mã hóa bảo vệ dữ liệu trong những điều kiện nhất định, không chứng minh từng trường có cần thiết, đúng mục đích hoặc lưu đủ ngắn. Vẫn phải loại dữ liệu không có lý do sử dụng.
2. Mã ổn định vẫn nối được hoạt động của cùng một người; bảng ánh xạ hoặc dữ liệu bổ sung có thể giúp nhận diện lại. Cần mô tả đúng biện pháp thay định danh và kiểm soát khả năng liên kết, không hứa ẩn danh tuyệt đối.
3. Mặc định quyết định trạng thái khi người dùng chưa chủ động đổi; lời giải thích giúp họ hiểu dữ liệu, mục đích và hệ quả lựa chọn. Mặc định tốt mà lời giải thích sai vẫn gây hiểu nhầm; lời giải thích rõ cũng không bù được việc tự bật chia sẻ quá rộng.
4. Dịch vụ có thể tự thêm định danh, dữ liệu thiết bị hoặc nội dung chẩn đoán; phép kiểm tra thiếu phạm vi sẽ bỏ sót dữ liệu thật được gửi. Phải đối chiếu cấu hình, luồng thực tế và đích nhận bằng dữ liệu thử được duyệt.
5. Khi các đích thuộc phạm vi đã được xử lý và có bằng chứng phù hợp chính sách, gồm bản sao/ngoại lệ được giải thích đúng. “Đã xóa nơi lưu chính” và “đã hết mọi bản sao lưu liên quan” là trạng thái khác nhau. Mốc phát sinh, xác nhận yêu cầu hay tạo sao lưu cho ra hạn khác nhau nên không thể chỉ ghi “30 ngày”.
6. Các kiểm soát không thay thế lẫn nhau: đạt nhiều ca quyền không chứng minh SDK không tiết lộ dữ liệu. Một ranh giới nghiêm trọng chưa đạt phải có chủ sở hữu và xử lý riêng; chỉ số tổng hợp dễ che mất điều đó, đặc biệt khi còn phần chưa được kiểm tra.

</details>

## Checklist nghiệm thu

- [ ] Mỗi trường dữ liệu có mục đích và quyết định cần phục vụ; trường chưa chứng minh cần thiết đã được loại khỏi cả luồng tự thu.
- [ ] Bản đồ bao phủ nơi lưu chính, phân tích, báo cáo lỗi, hỗ trợ, nhà cung cấp, xuất dữ liệu và sao lưu có liên quan.
- [ ] Mặc định và nhãn chia sẻ phản ánh đúng người nhận; nghiên cứu trải nghiệm đã kiểm tra người dùng nhận biết được đối tượng xem.
- [ ] Ma trận quyền tách xem, sửa, xuất, chia sẻ và xóa; có kết quả cho ca được phép, sai phạm vi, đổi vai trò và thu hồi.
- [ ] Quyền hỗ trợ không mở nội dung mặc định; quyền ngoại lệ có phê duyệt, hết hạn và dấu vết tối thiểu kiểm tra được.
- [ ] Danh sách trường sự kiện được đối chiếu với dữ liệu thực tới đích, cả thuộc tính SDK tự thêm; không có nội dung ngoài phạm vi.
- [ ] Thời hạn từng nhóm dữ liệu ghi rõ mốc bắt đầu, cách thực thi, chủ sở hữu và cách phát hiện xử lý quá hạn.
- [ ] Luồng xóa thể hiện đúng trạng thái nơi lưu chính/bản sao/ngoại lệ; diễn tập phục hồi không làm dữ liệu đã xóa xuất hiện lại.
- [ ] Chỉ số phân biệt lượt, phiên và người; có giới hạn đo lường, hàng rào bảo vệ và điều kiện tạm dừng khi không đạt.
- [ ] Lời giới thiệu, giao diện và hướng dẫn hỗ trợ không hứa vượt bằng chứng; rủi ro còn lại có người đúng thẩm quyền phê duyệt và lịch xem lại.

## Kết luận

Đưa quyền riêng tư và bảo mật vào thiết kế bắt đầu bằng câu hỏi: **Có cần dữ liệu này để giải quyết đúng vấn đề người dùng không?** Sau đó là chọn mức chi tiết thấp nhất đủ dùng, giới hạn đường đi và quyền truy cập, đặt thời hạn, cho người dùng lựa chọn dễ hiểu và kiểm chứng hành vi thực tế.

Với PM, đầu ra cần có là một chuỗi quyết định truy được từ nhu cầu đến dữ liệu, từ rủi ro đến biện pháp và từ lời hứa đến bằng chứng. Khi chuỗi đó rõ ràng, nhóm có thể ưu tiên, ra mắt và điều chỉnh sản phẩm mà không phải đánh đổi quyền kiểm soát dữ liệu của người dùng một cách vô thức.

## Tài liệu tham khảo

Các nguồn dưới đây là khung tham chiếu chính thống để đội sản phẩm trao đổi với chuyên gia; không phải bằng chứng một thiết kế cụ thể đã được chứng nhận hoặc đáp ứng mọi yêu cầu pháp lý. Với nguồn dẫn trang gốc, tra theo đúng tên tài liệu nêu trong mục tương ứng.

1. [NIST — Privacy Framework](https://www.nist.gov/privacy-framework): Tra cách tổ chức nhận diện, quản trị và kiểm soát rủi ro quyền riêng tư trong hoạt động xử lý dữ liệu, nối quyết định thiết kế với tác động tới cá nhân.
2. [OWASP — Application Security Verification Standard (ASVS)](https://owasp.org/): Tra tài liệu ASVS về yêu cầu xác minh bảo mật ứng dụng, đặc biệt các nội dung kiểm soát truy cập, bảo vệ dữ liệu và ghi nhật ký; dùng để cùng đội kỹ thuật xác định bằng chứng nghiệm thu phòng thủ.
3. [W3C — Privacy Principles](https://www.w3.org/): Tra tài liệu Privacy Principles về tối thiểu hóa dữ liệu, giới hạn mục đích và thiết kế tôn trọng quyền riêng tư; dùng để rà lại lựa chọn mặc định, người nhận và cách giải thích cho người dùng.
