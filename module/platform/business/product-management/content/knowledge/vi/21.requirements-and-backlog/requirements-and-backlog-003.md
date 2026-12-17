# Viết user story kèm giá trị thay vì chỉ mô tả giao diện

> **Trọng tâm bài học:** Viết user story để nối người hưởng lợi, công việc và giá trị mong đợi, thay vì chỉ đổi tên màn hình thành yêu cầu. **Nguyên tắc cốt lõi:** Giữ giải pháp giao diện ở đúng mức cần thiết, xác nhận hành vi bằng tiêu chí chấp nhận và kiểm chứng giá trị bằng kết quả sử dụng sau khi bàn giao.

## Mục tiêu học tập

- Chuyển một yêu cầu thiên về giao diện thành story có người hưởng lợi và mục đích rõ ràng.
- Phân biệt giá trị cho người dùng, kết quả kinh doanh và phần mềm được bàn giao.
- Viết tiêu chí chấp nhận đủ cụ thể mà vẫn để nhóm lựa chọn cách thiết kế.
- Chia story theo giá trị có thể sử dụng, thay vì chia theo màn hình hoặc tầng kỹ thuật.
- Dùng story để trao đổi, ưu tiên backlog và kiểm tra kết quả sau khi ra mắt.

Một backlog có thể chứa đủ tên màn hình, nút bấm và trường nhập liệu nhưng vẫn khiến nhóm không biết mình đang giải quyết vấn đề gì. Khi cần cắt phạm vi, xử lý một tình huống ngoài dự kiến hoặc chọn giữa hai cách thiết kế, danh sách giao diện đó không cung cấp cơ sở quyết định.

User story hữu ích khi nối được ba điều: **một nhóm người cụ thể, việc họ cần làm trong một hoàn cảnh cụ thể và giá trị họ kỳ vọng nhận được**. Giao diện là một phần của giải pháp. Story giữ cho việc xây dựng giải pháp gắn với vấn đề đã chọn và giả thuyết sản phẩm cần kiểm chứng.

## 1. User story là lời nhắc cho một cuộc trao đổi có mục đích

User story là cách diễn đạt ngắn gọn một nhu cầu từ góc nhìn của người hưởng lợi. Nó thường được dùng như một phần của backlog để nhóm thảo luận và thống nhất một lát cắt sản phẩm có ý nghĩa.

Mẫu quen thuộc là:

> Là **[người dùng trong hoàn cảnh cụ thể]**, tôi muốn **[khả năng hoặc việc cần làm]**, để **[lợi ích có ý nghĩa]**.

Mẫu này giúp phát hiện chỗ thiếu, nhưng không bảo đảm story tốt. Bạn vẫn có thể viết một câu đúng mẫu mà không nói được điều gì hữu ích:

> Là người dùng, tôi muốn có một nút mua lại, để có thể mua lại.

Phần cuối chỉ lặp lại phần giữa. Nhóm chưa biết người đó mua gì, khi nào cần mua lại, hiện đang gặp khó khăn nào, và tại sao một nút mới là việc nên ưu tiên.

Một cách nghĩ thực dụng về story gồm ba thành phần:

1. **Thẻ ghi nhớ:** câu story ngắn, giúp nhận diện nhu cầu.
2. **Trao đổi:** bối cảnh, bằng chứng, lựa chọn thiết kế, ràng buộc và câu hỏi cần làm rõ.
3. **Xác nhận:** các ví dụ hoặc tiêu chí giúp biết giải pháp đã thực hiện đúng phần đã thống nhất hay chưa.

Câu story không cần chứa toàn bộ đặc tả. Ngược lại, để câu ngắn không có nghĩa là được bỏ qua những quyết định quan trọng. Bối cảnh và tiêu chí có thể nằm ở các trường riêng, nhưng phải đi cùng story hoặc được liên kết rõ ràng.

User story cũng không phải định dạng bắt buộc cho mọi loại công việc. Một lỗi mất dữ liệu, một đợt điều tra kỹ thuật hoặc một hoạt động chuẩn bị phát hành có thể cần cách mô tả khác. Đừng ép mọi công việc thành “Là người dùng…” chỉ để backlog trông đồng đều.

## 2. Đọc yêu cầu giao diện như một manh mối, không phải kết luận

Xét yêu cầu:

> “Thêm nút Mua lại ở màn hình lịch sử đơn hàng.”

Yêu cầu này cho biết một phương án triển khai, nhưng chưa đủ để quyết định xây gì. Trước khi viết story, hãy tìm câu trả lời cho các câu hỏi sau:

| Câu hỏi | Điều cần tìm | Vì sao ảnh hưởng đến story |
|---|---|---|
| Ai đang cần? | Vai trò, quyền hạn, tần suất thực hiện công việc | Tránh gom người mua một lần và người đặt hàng định kỳ vào cùng một nhu cầu |
| Khi nào nhu cầu xuất hiện? | Tác nhân kích hoạt, hoàn cảnh sử dụng | Xác định điểm bắt đầu và phạm vi |
| Họ đang cố hoàn thành việc gì? | Công việc thực tế, không chỉ thao tác trên ứng dụng | Giữ nhóm tập trung vào mục đích |
| Họ làm thế nào hiện nay? | Cách làm thay thế, bước nhập lại, công cụ khác | Nhận diện khó khăn có thật |
| Điều gì gây tốn công hoặc rủi ro? | Chờ đợi, sai sót, bỏ dở, thiếu thông tin | Giải thích giá trị của thay đổi |
| Có bằng chứng nào? | Quan sát, phỏng vấn, dữ liệu hành vi, yêu cầu hỗ trợ | Tách điều đã biết khỏi giả định |
| Có ràng buộc nào? | Quyền truy cập, quy tắc giá, khả năng vận hành | Tránh thiết kế một giải pháp không thể sử dụng |

Không cần tổ chức một nghiên cứu lớn cho mọi story. Mức độ kiểm chứng nên tương xứng với độ bất định và chi phí quyết định sai. Tuy nhiên, nếu chưa biết người hưởng lợi hoặc chưa biết vì sao họ cần, việc viết thêm tiêu chí cho chiếc nút sẽ không giải quyết được khoảng trống đó.

### Từ yêu cầu giao diện đến vòng học hỏi

```mermaid
flowchart TD
    A["Yêu cầu màn hình hoặc nút bấm"] --> B["Làm rõ vai trò, hoàn cảnh và công việc"]
    B --> C{"Đủ bằng chứng về vấn đề chưa?"}
    C -->|Chưa| D["Quan sát cách làm hiện tại và kiểm tra giả định"]
    D --> B
    C -->|Đủ để thử| E["Viết story với lợi ích mong đợi"]
    E --> F["Chốt lát cắt, tiêu chí và ngoại lệ"]
    F --> G["Thiết kế, xây dựng và xác nhận hành vi"]
    G --> H["Đo kết quả sử dụng và tác dụng phụ"]
    H --> I{"Giả thuyết giá trị được ủng hộ?"}
    I -->|Chưa| B
    I -->|Có| J["Cân nhắc mở rộng hoặc ưu tiên nhu cầu tiếp theo"]
```

Nhánh quay lại là quan trọng: story đạt kiểm thử vẫn có thể chưa giải quyết đúng vấn đề. Sơ đồ là cách làm việc gợi ý, không phải quy trình bắt buộc hay lời hứa rằng mọi nghiên cứu đều phải kết thúc bằng việc xây tính năng.

### Ví dụ xuyên suốt: đặt lại vật tư cho quán cà phê

Các dữ kiện dưới đây là **tình huống giả định để học**, không phải kết quả nghiên cứu thị trường thực tế.

Một sản phẩm cho phép quán cà phê đặt vật tư tiêu hao từ nhà cung cấp. Người phụ trách mua hàng thường đặt lại các mặt hàng tương tự theo tuần. Họ đang mở đơn cũ ở một chỗ, rồi tìm và thêm từng mặt hàng vào đơn mới. Giá, tình trạng bán và số lượng cần mua có thể thay đổi giữa hai lần đặt.

Giả sử nhóm đã quan sát được việc nhập lại này, nhưng chưa xác nhận một nút “Mua lại” là giải pháp tốt nhất. Khi đó:

- **Vấn đề đã nhận diện:** người mua phải dựng lại một danh sách quen thuộc, dễ bỏ sót hoặc giữ nhầm số lượng cũ.
- **Giá trị mong đợi:** chuẩn bị đơn định kỳ ít công hơn nhưng vẫn kiểm soát được những gì sẽ mua.
- **Giả thuyết giải pháp:** tạo bản nháp từ một đơn đã hoàn tất có thể hỗ trợ công việc đó.
- **Điều còn phải kiểm chứng:** người mua có thực sự dùng lại đơn cũ hay muốn một danh sách mẫu riêng; bản nháp có giúp nhanh hơn mà không làm tăng sai sót hay không.

Cách tách này giúp nhóm không biến yêu cầu của một bên liên quan thành một nhu cầu đã được xác thực chỉ bằng cách đổi câu chữ.

## 3. Viết ba thành phần sao cho mỗi phần đều mang thông tin

### 3.1. “Là ai”: chọn vai trò có liên quan đến quyết định

“Người dùng” thường quá rộng. Hãy cụ thể đủ để hiểu mục tiêu và khác biệt quan trọng:

- Người phụ trách mua vật tư định kỳ cho quán, không chỉ “khách hàng”.
- Nhân viên hỗ trợ đang xử lý một yêu cầu hoàn tiền, không chỉ “nhân viên”.
- Chủ tài khoản cần thu hồi quyền của một thành viên đã rời nhóm, không chỉ “quản trị viên”.

Không cần thêm đặc điểm nhân khẩu học không liên quan. Tuổi, giới tính hoặc sở thích chỉ có ích nếu chúng thực sự ảnh hưởng đến nhu cầu hoặc cách sử dụng đang xét.

Một story có thể phục vụ nhiều người, nhưng cần biết ai là người hưởng lợi chính. Nếu người tạo thao tác và người nhận lợi ích khác nhau, hãy ghi rõ trong bối cảnh thay vì gộp mọi vai trò thành một câu dài.

### 3.2. “Tôi muốn”: mô tả khả năng cần có ở mức đủ rõ

Mô tả quá thiên về triển khai:

> Tôi muốn có nút màu xanh ở góc phải, mở một hộp thoại gồm ba ô nhập.

Mô tả quá mơ hồ:

> Tôi muốn mua hàng tốt hơn.

Mức hữu ích hơn:

> Tôi muốn dùng một đơn đã hoàn tất làm điểm bắt đầu cho đơn vật tư tiếp theo và điều chỉnh trước khi gửi.

Câu này đủ rõ để trao đổi phạm vi nhưng không khóa vị trí nút, màu sắc hoặc bố cục. Nếu nhóm đã kiểm chứng và chọn giải pháp tạo bản nháp, story có thể gọi đúng tên khả năng đó. Không cần cố viết trừu tượng đến mức nhóm không biết sẽ cung cấp điều gì.

### 3.3. “Để”: nêu thay đổi có ý nghĩa đối với công việc

Giá trị nên giải thích được tại sao khả năng đó đáng có:

> …để bớt nhập lại danh sách quen thuộc mà vẫn kiểm tra được giá và số lượng trước khi đặt.

Giá trị này bao gồm cả hiệu quả và khả năng kiểm soát. Nó ảnh hưởng trực tiếp đến thiết kế: một giải pháp tự gửi đơn ngay sau khi chạm có thể giảm thao tác, nhưng lại làm mất bước kiểm tra mà người mua cần.

Phép thử đơn giản cho phần “để”:

> Nếu bỏ tên màn hình, nút và tính năng, phần lợi ích còn mô tả một cải thiện dễ hiểu trong công việc của người đó không?

“Để xem màn hình mới” không vượt qua phép thử. “Để biết đơn nào cần xử lý trước khi hết ca” thường có ý nghĩa hơn, dù giải pháp cuối cùng có thể là bộ lọc, danh sách ưu tiên hoặc cảnh báo.

### Story cho tình huống xuyên suốt

> **Là người phụ trách mua vật tư định kỳ cho quán cà phê, tôi muốn tạo bản nháp đơn hàng từ một đơn đã hoàn tất và chỉnh sửa trước khi gửi, để giảm việc nhập lại danh sách quen thuộc mà vẫn kiểm soát giá và số lượng của lần đặt mới.**

Đây là story ở giai đoạn nhóm đã chọn thử khả năng tạo bản nháp. Nó không tuyên bố giả thuyết đã thành công và cũng chưa phải toàn bộ đặc tả.

## 4. Phân biệt giá trị người dùng, đầu ra và kết quả kinh doanh

Ba lớp này liên quan nhưng không thay thế cho nhau:

| Lớp | Ví dụ trong tình huống | Câu hỏi kiểm tra |
|---|---|---|
| Đầu ra của nhóm | Khả năng tạo bản nháp từ đơn cũ được phát hành | Nhóm đã bàn giao gì? |
| Giá trị kỳ vọng cho người dùng | Chuẩn bị đơn định kỳ ít công hơn, vẫn kiểm soát được thay đổi | Công việc của người dùng được cải thiện thế nào? |
| Kết quả sản phẩm hoặc kinh doanh | Nhiều quán quay lại đặt hàng hơn | Thay đổi đó có hỗ trợ mục tiêu sản phẩm không? |

Một story chỉ viết “để tăng doanh thu” không giải thích được vì sao người dùng muốn thực hiện hành vi đó. Hãy giữ mục tiêu kinh doanh ở phần liên kết mục tiêu sản phẩm và viết lợi ích gần với công việc người dùng trong phần story.

Có thể biểu diễn chuỗi giả thuyết như sau:

> Giảm công nhập lại và giúp kiểm tra đơn rõ ràng → người mua hoàn tất việc chuẩn bị đơn thuận lợi hơn → một phần trong số họ có thể quay lại đặt định kỳ thường xuyên hơn.

Mỗi mũi tên đều cần bằng chứng. Phát hành tính năng chưa chứng minh được người dùng nhận giá trị; tỷ lệ dùng tính năng cao cũng chưa tự chứng minh được hiệu quả kinh doanh.

### Giá trị không chỉ là tiết kiệm thời gian

Tùy sản phẩm, giá trị có thể nằm ở:

- **Giảm rủi ro:** biết một thao tác sắp có tác động không thể hoàn tác.
- **Tăng khả năng kiểm soát:** có thể xem và thu hồi quyền truy cập.
- **Giảm bất định:** biết tình trạng xử lý của một yêu cầu.
- **Tăng khả năng tiếp cận:** hoàn thành công việc bằng công nghệ hỗ trợ.
- **Cải thiện phối hợp:** biết người nào đang chịu trách nhiệm cho bước tiếp theo.
- **Tăng độ tin cậy:** tiếp tục công việc mà không mất dữ liệu khi kết nối gián đoạn.

Không phải lợi ích nào cũng cần gắn một con số trong câu story. Khi chưa có dữ liệu nền, hãy ghi rõ giả thuyết và cách tìm bằng chứng thay vì tự thêm một mức giảm phần trăm để câu chuyện trông thuyết phục.

## 5. Để giao diện ở đúng chỗ trong đặc tả

Viết story theo giá trị không có nghĩa là loại bỏ giao diện. Nhóm vẫn cần thống nhất trải nghiệm, nội dung hiển thị, trạng thái lỗi và những ràng buộc đã biết. Điều quan trọng là mỗi thông tin có vai trò rõ ràng.

| Thành phần | Nên chứa gì | Ví dụ |
|---|---|---|
| Story | Người hưởng lợi, khả năng, lợi ích | Tạo nháp từ đơn đã hoàn tất để giảm nhập lại và vẫn kiểm soát lần mua mới |
| Bối cảnh | Vấn đề, bằng chứng, giả định, tình huống sử dụng | Người mua đang đối chiếu đơn cũ với danh mục hiện tại |
| Phạm vi | Những gì có và chưa có trong lát cắt này | Có chỉnh số lượng; chưa có tự đặt hàng định kỳ |
| Thiết kế | Luồng, bố cục, nội dung, tương tác và trạng thái | Bản mẫu cho bước xem lại giá và số lượng |
| Tiêu chí chấp nhận | Hành vi và quy tắc có thể xác minh | Không gửi đơn khi mới tạo nháp |
| Nhiệm vụ triển khai | Công việc chuyên môn để thực hiện story | Xây dịch vụ tạo nháp, giao diện xem lại, kiểm thử quyền truy cập |
| Kế hoạch đo | Bằng chứng để kiểm tra giả thuyết giá trị | Thời gian chuẩn bị đơn và tỷ lệ sửa sai sau khi gửi |

Các chi tiết giao diện có thể là bắt buộc khi có lý do: nhất quán với hệ thống thiết kế, đáp ứng nhu cầu tiếp cận, bảo đảm thông tin quan trọng không bị bỏ qua hoặc giữ một luồng đã được kiểm chứng. Ghi lại lý do và ràng buộc đó, thay vì trình bày mọi sở thích thiết kế như một nhu cầu người dùng.

Ngược lại, các mô tả như “gọi API thành công”, “ghi dữ liệu vào bảng” hoặc “dùng một thư viện cụ thể” thường là nhiệm vụ hoặc điều kiện kỹ thuật. Chúng có thể cần thiết, nhưng không tự mô tả một lát cắt giá trị mà người dùng sử dụng được.

## 6. Từ story đến tiêu chí chấp nhận

**Tiêu chí chấp nhận** mô tả các điều kiện cụ thể để xác nhận story đã làm đúng phạm vi đã thống nhất. Chúng không nên chỉ nhắc lại câu story, và cũng không cần mô tả mọi chi tiết triển khai.

Một bộ tiêu chí tốt cần giúp nhóm trả lời:

- Người dùng bắt đầu trong trạng thái nào?
- Họ thực hiện hành động nào?
- Hệ thống tạo ra kết quả quan sát được nào?
- Những quy tắc nào phải được giữ, kể cả khi dữ liệu không thuận lợi?
- Có hành vi nào tuyệt đối không được xảy ra?

### Ví dụ tiêu chí cho khả năng tạo bản nháp

Giả sử phạm vi lần này chỉ hỗ trợ tạo nháp từ đơn đã hoàn tất thuộc quán mà người mua có quyền đặt hàng.

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| AC1 | Người có quyền đặt hàng chọn dùng lại một đơn đã hoàn tất của quán | Tạo một bản nháp mới để xem và chỉnh sửa; đơn gốc không thay đổi |
| AC2 | Một mặt hàng của đơn cũ vẫn đang được bán và có thể đặt theo chính sách hiện hành | Bản nháp gợi ý số lượng từ đơn cũ và dùng giá hiện hành cho lần mua mới; người mua thấy rõ số lượng và giá trước khi gửi |
| AC3 | Một mặt hàng trong đơn cũ đã ngừng bán | Người mua được thông báo mặt hàng đó không thể đặt; nó không được tính vào tổng tiền có thể gửi; không tự thay bằng mặt hàng khác |
| AC4 | Có ít nhất một mặt hàng có thể đặt | Người mua có thể đổi số lượng hoặc bỏ mặt hàng khỏi bản nháp trước bước xác nhận gửi đơn |
| AC5 | Tất cả mặt hàng của đơn cũ đều không thể đặt | Không cho gửi một đơn rỗng; giải thích tình trạng và cung cấp đường quay lại chọn hàng |
| AC6 | Người dùng không có quyền đặt hàng cho quán sở hữu đơn gốc | Không tạo bản nháp từ đơn đó và không tiết lộ dữ liệu đơn cho người không có quyền |
| AC7 | Người mua chỉ mới tạo bản nháp | Chưa phát sinh đơn đã gửi hoặc thanh toán; phải có hành động xác nhận riêng để gửi đơn |

AC3 là một quyết định sản phẩm trong ví dụ, không phải quy tắc chung cho mọi hệ thống mua hàng. Nếu doanh nghiệp cho phép hàng đặt trước hoặc mặt hàng thay thế, nhóm phải thống nhất quy tắc tương ứng trước khi triển khai.

Một tiêu chí có thể viết theo cấu trúc **Cho trước / Khi / Thì**:

```text
Cho trước:
- Tôi có quyền đặt vật tư cho quán A.
- Tôi đang xem một đơn đã hoàn tất của quán A.
- Một mặt hàng trong đơn cũ đã ngừng bán.

Khi:
- Tôi tạo bản nháp để đặt lại từ đơn đó.

Thì:
- Tôi biết rõ mặt hàng nào không thể đặt trong lần mua mới.
- Mặt hàng đã ngừng bán không được tính vào tổng tiền có thể gửi.
- Không có mặt hàng thay thế nào được thêm mà không có lựa chọn của tôi.
- Đơn gốc không bị sửa và chưa có đơn mới nào được gửi.
```

Không bắt buộc dùng cấu trúc này cho mọi tiêu chí. Một bảng quyết định hoặc tập ví dụ đầu vào, đầu ra có thể dễ đọc hơn khi có nhiều quy tắc kết hợp.

### Ba thứ cần tách biệt

- **Tiêu chí chấp nhận:** xác nhận hành vi riêng của story, chẳng hạn không gửi đơn khi mới tạo nháp.
- **Chuẩn hoàn thành chung của nhóm:** những yêu cầu áp dụng rộng, chẳng hạn kiểm thử, rà soát và tài liệu vận hành theo chuẩn nhóm đã thống nhất.
- **Tiêu chí đánh giá giá trị:** xem sau khi dùng, người mua có chuẩn bị đơn ít công hơn và ít sai sót hơn không.

Đạt tiêu chí chấp nhận là cần thiết nhưng chưa đủ để kết luận sản phẩm tạo ra giá trị như kỳ vọng.

## 7. Chia nhỏ theo kết quả sử dụng, không chia theo lớp xây dựng

Story quá lớn làm tăng thời gian chờ phản hồi và khó ưu tiên. Tuy nhiên, chia nhỏ sai cách có thể tạo ra nhiều mục “xong” mà người dùng vẫn không hoàn thành được việc nào.

### Cách chia thiếu giá trị độc lập

1. Xây bảng lưu bản nháp.
2. Xây dịch vụ sao chép đơn.
3. Vẽ nút Mua lại.
4. Nối nút với dịch vụ.

Đây là các nhiệm vụ triển khai hợp lệ, nhưng từng mục không phải một story người dùng hoàn chỉnh. Nếu cần, hãy đặt chúng dưới một story hoặc một cấu trúc công việc liên kết, để nhóm vẫn nhìn thấy kết quả cuối cùng.

### Cách tìm một lát cắt có ý nghĩa

Hãy hỏi: **một nhóm người dùng xác định có thể hoàn thành một phiên bản hữu ích của công việc từ đầu đến cuối sau lát cắt này không?**

Trong ví dụ, có thể xem xét:

- Lát cắt đầu: người có quyền dùng lại một đơn đã hoàn tất để tạo bản nháp, xem giá hiện hành, chỉnh số lượng và đi tiếp theo luồng gửi đơn hiện có. Các trường hợp hàng ngừng bán và quyền truy cập vẫn phải được xử lý rõ ràng.
- Lát cắt sau: lưu một danh sách vật tư thường mua không phụ thuộc vào một đơn cụ thể.
- Lát cắt tiếp theo: gợi ý danh sách theo chu kỳ mua, nếu dữ liệu và nghiên cứu cho thấy nhu cầu đó đáng giải quyết.

Đây là các khả năng khác nhau, không phải mặc định phải đưa hết vào lộ trình. Sau lát cắt đầu, nhóm có thể học được rằng người mua cần mẫu theo từng mùa thay vì sao chép đơn.

Có thể thu hẹp story theo một luồng nghiệp vụ, một nhóm người có nhu cầu rõ hoặc một loại dữ liệu đã được xác định. Khi giới hạn phạm vi, phải làm rõ trải nghiệm của người ngoài phạm vi. Không được “chia nhỏ” bằng cách bỏ kiểm tra quyền, bỏ cảnh báo quan trọng hoặc để hệ thống âm thầm xử lý sai dữ liệu.

## 8. Dùng INVEST như một bộ câu hỏi, không phải con dấu chất lượng

INVEST là một cách gợi nhớ thường dùng để thảo luận chất lượng story:

| Thuộc tính | Câu hỏi thực dụng |
|---|---|
| Independent: tương đối độc lập | Có thể sắp thứ tự và bàn giao story mà không bị buộc chặt không cần thiết với hàng loạt story khác không? |
| Negotiable: có thể thương lượng | Nhóm còn không gian chọn giải pháp, hay câu story đã khóa mọi chi tiết mà không nêu lý do? |
| Valuable: có giá trị | Có thể nói rõ ai được lợi và công việc nào được cải thiện không? |
| Estimable: có thể ước lượng | Nhóm hiểu đủ phạm vi và rủi ro để trao đổi độ lớn chưa? |
| Small: đủ nhỏ | Có thể hoàn thành và nhận phản hồi trong nhịp làm việc phù hợp không? |
| Testable: có thể kiểm chứng | Có ví dụ hoặc điều kiện quan sát được để xác nhận hành vi không? |

Không phải story nào cũng độc lập hoàn toàn. Một số phụ thuộc vào hạ tầng hoặc quy tắc dữ liệu chung. Mục đích là nhận diện phụ thuộc và giảm ghép nối không cần thiết, không phải che giấu chúng để đạt một bảng điểm.

Nếu chưa thể ước lượng vì chưa biết dữ liệu đơn cũ có đủ dùng hay không, đừng mở rộng câu story bằng hàng loạt phỏng đoán. Hãy tạo một công việc khảo sát có câu hỏi, giới hạn và đầu ra rõ, chẳng hạn xác định trường dữ liệu nào có thể dùng để khởi tạo bản nháp và những giới hạn nào phải thông báo cho người mua.

## 9. Sản phẩm mẫu: từ mục backlog đến kịch bản đặt lại hoàn chỉnh

Mẫu sau minh họa cách đặt story trong ngữ cảnh đủ dùng. Đây là mẫu làm việc, không phải danh sách trường bắt buộc cho mọi nhóm.

### Tên ngắn

**Tạo bản nháp đơn vật tư từ đơn đã hoàn tất.**

### Người dùng và nhu cầu

Là người phụ trách mua vật tư định kỳ cho quán cà phê, tôi muốn tạo bản nháp đơn hàng từ một đơn đã hoàn tất và chỉnh sửa trước khi gửi, để giảm việc nhập lại danh sách quen thuộc mà vẫn kiểm soát giá và số lượng của lần đặt mới.

### Bối cảnh và giả thuyết

Trong tình huống giả định của bài, người mua đang dùng đơn cũ làm tài liệu tham chiếu rồi tìm lại từng mặt hàng. Nhóm kỳ vọng dùng đơn cũ làm điểm bắt đầu sẽ giảm công chuẩn bị. Chưa được coi đây là cách tốt nhất cho mọi người mua hoặc là bằng chứng rằng tần suất đặt hàng sẽ tăng.

### Trong phạm vi

- Đơn nguồn đã hoàn tất và thuộc quán mà người mua có quyền đặt hàng.
- Tạo một bản nháp mới, không sửa đơn nguồn.
- Xem lại giá hiện hành, số lượng và mặt hàng không thể đặt.
- Chỉnh bản nháp trước khi dùng luồng gửi đơn hiện có.

### Ngoài phạm vi

- Tự gửi đơn theo lịch hoặc tự thanh toán.
- Tự chọn mặt hàng thay thế.
- So sánh các nhà cung cấp.
- Tối ưu lượng mua theo dự báo tồn kho.

### Điều kiện chấp nhận

Áp dụng các tình huống AC1 đến AC7 ở phần trên. Thiết kế cần biểu đạt rõ sự khác nhau giữa bản nháp và đơn đã gửi; cách thể hiện cụ thể sẽ được thống nhất với người thiết kế và người dùng thử.

### Câu hỏi cần đóng trước khi triển khai

- Với một mặt hàng vẫn được bán nhưng tạm thời hết hàng, hệ thống hiện có cho đặt trước hay chặn đặt? Story phải sử dụng chính sách nào?
- Giá được kiểm tra lại ở bước gửi đơn như thế nào nếu thay đổi sau khi tạo nháp?
- Nếu tạo nháp thất bại hoặc người mua thử lại, cách khôi phục nào giúp họ biết nháp đã được tạo hay chưa?

Các câu hỏi này là ví dụ về phần còn mở. Mục backlog chưa nên được coi là sẵn sàng triển khai nếu câu trả lời có thể làm thay đổi đáng kể phạm vi hoặc tính an toàn của luồng mua hàng.

### Kiểm tra giá trị sau ra mắt

Đánh giá thời gian chuẩn bị đơn, khả năng hoàn thành công việc và các lỗi đặt nhầm. Không chỉ đếm số lượt chạm vào điểm bắt đầu tạo nháp.

### Phiên bản chốt để kiểm thử trong ca minh họa

Các câu hỏi mở ở mẫu trên cần được giải quyết trước khi triển khai. Với **riêng ca giả định này**, nhóm chọn các quy tắc dưới đây để tạo một đầu ra đầy đủ, không coi đó là chính sách chung của mọi sản phẩm. Lan có quyền đặt hàng cho quán A và muốn chuẩn bị đơn tuần mới từ đơn đã hoàn tất C-1048. Đơn cũ vẫn được giữ nguyên như lịch sử mua hàng.

| Mặt hàng trong C-1048 | Số lượng cũ | Đơn giá cũ | Dữ liệu danh mục khi tạo nháp |
|---|---:|---:|---|
| Ống hút giấy | 10 túi | 28.000 đồng/túi | Còn hàng, 30.000 đồng/túi |
| Sữa | 2 hộp | 45.000 đồng/hộp | Còn hàng, 50.000 đồng/hộp |
| Siro | 1 chai | 100.000 đồng/chai | Đã ngừng bán |

Trong ca này không có thuế, phí hay ưu đãi bổ sung; tổng tiền bằng tổng số lượng nhân đơn giá của các dòng được phép đặt. Sản phẩm thực tế phải bổ sung quy tắc thuế, phí và làm tròn nếu áp dụng.

**Bộ quy tắc bổ sung cho AC1–AC7:**

| Mã | Điều kiện | Kết quả phải quan sát được |
|---|---|---|
| AC8 | Mặt hàng tạm hết hàng khi tạo nháp hoặc gửi đơn | Không cho đặt trước trong lát cắt này; nêu rõ dòng không thể đặt, loại khỏi tổng có thể gửi, không tự thay thế |
| AC9 | Giá hoặc khả năng đặt thay đổi sau khi tạo nháp | Kiểm tra lại ở bước gửi; hiển thị thay đổi và yêu cầu người mua xác nhận lại nội dung mới trước khi tạo đơn đã gửi |
| AC10 | Người mua chưa biết lần tạo nháp trước thành công hay chưa và thử lại cùng yêu cầu | Cho phép kiểm tra trạng thái và quay lại đúng bản nháp nếu đã tạo; không tạo nhiều bản nháp cho cùng lần thử lại; nếu xác định thất bại thì cho thử lại rõ ràng, không báo thành công giả |
| AC11 | Quyền của người mua bị thu hồi sau khi tạo nháp | Kiểm tra lại trước khi hiển thị dữ liệu cần quyền hoặc gửi đơn; từ chối thao tác không còn quyền và không tạo đơn mới |

Trong AC10, “cùng yêu cầu” là thử lại cùng lần khởi tạo chưa có kết quả, không phải hai lần người mua chủ động tạo hai bản nháp riêng. Nhóm kỹ thuật chọn cách bảo đảm hành vi này; story không quy định một công nghệ cụ thể.

**Kịch bản đầu-cuối và đầu ra nghiệm thu:**

1. Lan chọn C-1048. Hệ thống xác minh quyền và tạo nháp D-208, chưa gửi đơn hay thanh toán. D-208 có 10 túi ống hút và 2 hộp sữa; dòng siro được thông báo là không thể đặt, không được thay thế. Tổng có thể gửi là `10 × 30.000 + 2 × 50.000 = 400.000 đồng`.
2. Lan đổi ống hút còn 8 túi. Nháp thể hiện 8 túi ống hút, 2 hộp sữa và tổng `8 × 30.000 + 2 × 50.000 = 340.000 đồng`. C-1048 vẫn có số lượng, giá và tổng cũ là 470.000 đồng.
3. Trước lúc gửi, giá ống hút đổi thành 32.000 đồng/túi. Theo AC9, lần xác nhận theo giá cũ chưa tạo đơn. Lan được thấy chênh lệch 16.000 đồng và tổng mới `8 × 32.000 + 2 × 50.000 = 356.000 đồng`.
4. Lan kiểm tra và xác nhận lại; quyền cùng dữ liệu giá không đổi ở lần kiểm tra này. Luồng gửi đơn hiện có tạo đúng một đơn N-305 từ D-208, gồm 8 túi ống hút và 2 hộp sữa, tổng 356.000 đồng, không có siro. Lan thấy xác nhận gửi và mã N-305; C-1048 không bị sửa. Bước thanh toán vẫn theo luồng riêng, không được coi là tự hoàn thành vì đã gửi đơn.
5. Khi thử nghiệm với người dùng, nhóm quan sát việc chuẩn bị cùng một danh sách và kiểm tra lỗi số lượng. Đạt các kết quả AC trên chỉ xác nhận hành vi đúng; chưa có dữ liệu để tuyên bố giảm thời gian hay tăng tần suất mua.

**Nhánh biên cần nghiệm thu riêng:** Nếu mọi dòng đều ngừng bán hoặc hết hàng, tổng có thể gửi bằng 0; giữ thông tin giải thích trong nháp, chặn gửi và cung cấp đường chọn hàng khác. Nếu người không có quyền mở C-1048, dừng trước khi tiết lộ nội dung đơn, không tạo D-208. Nếu kết nối gián đoạn sau bước tạo nháp, áp dụng AC10 thay vì yêu cầu người mua tạo liên tục các bản nháp mới.

**Vì sao chọn thiết kế này:**

- Tách nháp khỏi đơn đã gửi giúp giảm nhập lại mà vẫn giữ quyền kiểm soát, đúng với phần “để” của story. Một thao tác tự gửi ngay sẽ mâu thuẫn với giá trị đó.
- Dùng giá hiện hành và xác nhận lại khi thay đổi giúp người mua quyết định theo chi phí thật; sửa giá lịch sử của C-1048 sẽ phá hỏng ngữ cảnh đối chiếu.
- Giải thích dòng không thể đặt thay vì âm thầm bỏ hoặc tự thay thế giúp người mua phát hiện thiếu vật tư. Chặn đơn rỗng bảo đảm lát cắt nhỏ vẫn có kết quả dùng được.
- Kiểm tra quyền và xử lý thử lại là điều kiện bảo vệ dữ liệu, không phải phần có thể loại bỏ để story trông nhỏ hơn. Vị trí nút và bố cục vẫn có thể đổi khi thử bản mẫu.

## 10. Nối story với ưu tiên và phép đo

Một story viết rõ giá trị giúp ưu tiên tốt hơn vì nhóm có thể so sánh vấn đề, thay vì tranh luận xem màn hình nào nên xuất hiện trước.

Khi cân nhắc đưa story lên cao trong backlog, hãy xem:

1. **Mức ảnh hưởng:** khó khăn này cản trở công việc đến đâu và xảy ra thường xuyên thế nào?
2. **Người được hưởng lợi:** có phù hợp với phân khúc và định vị sản phẩm đang chọn không?
3. **Mức tin cậy:** điều gì đã quan sát được, điều gì vẫn là giả thuyết?
4. **Chi phí và phụ thuộc:** có cách nhỏ hơn để học hoặc tạo giá trị không?
5. **Rủi ro không làm:** trì hoãn có gây thiệt hại hoặc làm tắc một hướng đi quan trọng không?

Không nên tăng điểm ưu tiên chỉ vì câu “để” nghe hấp dẫn. Giá trị cần được nối với bằng chứng và mục tiêu, kể cả khi quyết định hiện tại là chưa xây.

### Thiết kế cách đo cho ví dụ mua lại

| Câu hỏi | Cách quan sát gợi ý | Điều cần lưu ý |
|---|---|---|
| Người mua có dùng khả năng mới không? | Tỷ lệ người đủ điều kiện bắt đầu tạo nháp trong nhóm có nhu cầu đặt lặp lại | Người mua mới hoặc không có đơn cũ không phải mẫu so sánh phù hợp |
| Công chuẩn bị có giảm không? | Quan sát thời gian hoàn thành cùng một nhiệm vụ; bổ sung thời gian từ bắt đầu chuẩn bị đến gửi đơn trong dữ liệu sử dụng | Dữ liệu sự kiện không ghi hết thời gian làm ở ngoài ứng dụng |
| Người mua có hoàn thành được không? | Tỷ lệ bắt đầu tạo nháp rồi gửi được đơn trong một cửa sổ quan sát đã thống nhất | Gửi đơn chưa chắc là kết quả đúng nếu người mua đặt nhầm |
| Có tác dụng phụ không? | Đơn phải sửa hoặc hủy do nhầm số lượng, sai mặt hàng; yêu cầu hỗ trợ liên quan | Phân biệt lỗi do luồng mới với thay đổi nhu cầu ngoài sản phẩm |
| Có tiến gần mục tiêu sản phẩm không? | Theo dõi hành vi quay lại đặt trong nhóm phù hợp | Cần lưu ý mùa vụ, ưu đãi và khác biệt giữa các nhóm |

Nếu dùng một tỷ lệ, hãy định nghĩa cả tử số, mẫu số và khoảng thời gian. Ví dụ, tỷ lệ hoàn tất nháp không phải “số đơn gửi chia cho tổng số tài khoản”. Có thể định nghĩa ở mức bản nháp: số bản nháp tạo bằng khả năng dùng lại và được gửi trong cửa sổ đã chọn, chia cho số bản nháp hợp lệ tạo bằng khả năng đó trong cùng nhóm quan sát.

Chọn cửa sổ quan sát theo chu kỳ mua và mục đích phân tích; không mặc định mọi nháp đều phải gửi trong một phiên. Loại các bản nháp kiểm thử theo quy tắc đã thống nhất. Đặt ngưỡng thành công sau khi có dữ liệu nền hoặc một cơ sở ước lượng rõ ràng.

So sánh trước và sau có thể gợi ý thay đổi nhưng không tự chứng minh quan hệ nhân quả. Khi cần kết luận chắc hơn, nhóm phải chọn thiết kế đánh giá phù hợp với quy mô, dữ liệu và điều kiện triển khai. Không tuyên bố “story tạo ra tăng trưởng” chỉ vì tính năng được ra mắt trước một đợt tăng đơn hàng.

## Lỗi thường gặp và cách sửa

| Lỗi | Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|---|
| Chỉ đổi tên yêu cầu giao diện | “Là người dùng, tôi muốn màn hình X để dùng màn hình X” | Phần lợi ích lặp tên giải pháp nên nhóm không có căn cứ khi cắt phạm vi | Tìm công việc, hoàn cảnh và khó khăn; đổi thành “trưởng ca cần tìm yêu cầu chưa phân công để tránh bỏ sót khi bàn giao” |
| Dùng lợi ích quá rộng | “Để có trải nghiệm tốt hơn” | Không xác định được thay đổi nào cần kiểm chứng | Nêu cải thiện cụ thể, chẳng hạn “bớt nhập lại nhưng vẫn kiểm tra giá và số lượng” |
| Chỉ nói mục tiêu doanh nghiệp | “Để tăng doanh thu cho công ty” | Chưa giải thích vì sao người dùng muốn thực hiện hành vi | Viết lợi ích gần với công việc người dùng; giữ doanh thu ở phần liên kết mục tiêu kinh doanh |
| Khóa giải pháp quá sớm | Gắn sẵn màu, bố cục và số bước dù chưa kiểm chứng | Nhóm có thể xây đúng sở thích nhưng không giải quyết khó khăn | Giữ ràng buộc có lý do; thay “nút đỏ” bằng kết quả nhận diện được trạng thái, rồi thử các phương án thiết kế |
| Bỏ hết chi tiết để giữ câu ngắn | Không biết đơn nào được dùng lại hoặc khi nào giá thay đổi | Mỗi người hiểu phạm vi một cách, phát hiện thiếu quy tắc khi gần bàn giao | Đưa điều kiện đơn đã hoàn tất, quyền và kiểm tra lại giá vào phạm vi cùng tiêu chí chấp nhận |
| Viết nhiệm vụ kỹ thuật thành giá trị giả | “Là cơ sở dữ liệu, tôi muốn có chỉ mục” | Nhân vật giả che mất lý do đầu tư và cách xác minh công việc kỹ thuật | Ghi đúng loại công việc, tác động mong đợi và phép kiểm tra; liên kết với story tìm kiếm cần cải thiện nếu có |
| Coi tiêu chí đạt là giá trị đã được chứng minh | Kiểm thử đúng nút rồi kết luận người dùng tiết kiệm thời gian | Xác nhận hành vi phần mềm bị nhầm với bằng chứng về công việc người dùng | Tách kiểm thử AC khỏi đánh giá kết quả; quan sát thời gian chuẩn bị và lỗi đặt nhầm sau khi dùng |
| Gộp nhiều mục đích | Sao chép đơn, dự báo tồn kho, thanh toán tự động trong một story | Phạm vi lớn làm chậm phản hồi và không biết phần nào tạo giá trị | Chọn lát cắt nháp có thể dùng từ đầu đến cuối; đưa dự báo và tự động hóa thành các nhu cầu cân nhắc riêng |
| Bịa con số lợi ích | “Giảm 50% thao tác” nhưng không có dữ liệu nền | Tạo cam kết không có căn cứ và dễ ưu tiên sai | Bỏ tỷ lệ chưa có cơ sở hoặc ghi rõ giả thuyết; xác định dữ liệu nền, mẫu quan sát và cách đo trước khi hứa mức cải thiện |

Với công việc kỹ thuật hoặc vận hành, điều quan trọng vẫn là hiểu vì sao phải làm. Một mục “khôi phục khả năng phục hồi bản sao lưu” có thể trình bày rủi ro, hệ thống chịu tác động, điều kiện thử phục hồi và phạm vi triển khai. Không cần tạo ra một nhân vật người dùng giả để hợp thức hóa nó.

## Bài thực hành

Mọi dữ kiện trong bốn bài dưới đây đều là giả định phục vụ tự luyện; các bài độc lập với nhau và tăng dần từ viết câu story đến thiết kế lát cắt cùng cách kiểm chứng.

### Bài 1. Tách giá trị khỏi đề nghị xuất tệp

Đầu vào: quản lý kho đề nghị “thêm nút xuất Excel”. Cuối mỗi ca, họ đang chép tay danh sách mặt hàng còn dưới mức tồn tối thiểu đã cấu hình để bàn giao cho ca sau. Nhóm chưa biết một tệp hay một danh sách chia sẻ trong sản phẩm thuận tiện hơn. Mục tiêu kinh doanh được nêu là giữ chân các kho đang dùng dịch vụ.

Đầu ra cần nộp: một story không khóa định dạng tệp; phân loại ba ý “nút xuất Excel”, “bàn giao đúng mặt hàng cần bổ sung”, “giữ chân kho” thành đầu ra, giá trị người dùng và kết quả kinh doanh; nêu một câu hỏi kiểm chứng giải pháp trước khi xây.

### Bài 2. Làm rõ trạng thái trước khi viết tiêu chí

Một công cụ quản lý yêu cầu hỗ trợ nhận được đề nghị:

> “Thêm bộ lọc màu đỏ cho các yêu cầu chưa được xử lý.”

Dữ kiện giả định dành riêng cho bài tập:

- Trưởng ca có trách nhiệm phân công các yêu cầu mới trước khi bàn giao ca.
- Danh sách hiện tại trộn yêu cầu chưa có người phụ trách với yêu cầu đã có người xử lý.
- “Chưa được xử lý” đang được các bên dùng với hai nghĩa khác nhau: chưa được phân công và đã được phân công nhưng chưa trả lời khách hàng.
- Chưa có bằng chứng màu đỏ là cách biểu đạt phù hợp nhất.

Hãy thực hiện:

1. Chỉ ra điểm cần làm rõ trước khi chốt phạm vi.
2. Chọn nhu cầu “tìm yêu cầu chưa được phân công” và viết một story có người hưởng lợi, khả năng và giá trị.
3. Viết ít nhất ba tiêu chí chấp nhận, gồm một trường hợp không có yêu cầu phù hợp.
4. Nêu một chi tiết giao diện chưa nên khóa và một chỉ số hỗ trợ kiểm tra giá trị.
5. Chỉ ra điều gì cần nghiên cứu thêm trước khi đưa ra cam kết về mức cải thiện.

### Bài 3. Viết tiêu chí cho tình huống mất quyền

Đầu vào: chủ không gian làm việc muốn thu hồi quyền của thành viên đã rời nhóm để ngăn truy cập dữ liệu về sau. Chỉ chủ không gian được thu hồi; quản trị viên thường chỉ xem danh sách thành viên. Quyền của người thao tác có thể bị thay đổi sau khi mở danh sách. Có lúc không còn thành viên nào cần thu hồi, hoặc danh sách tải thất bại. Không xét thu hồi quyền của chính chủ trong bài này.

Đầu ra cần nộp: một story, ít nhất bốn tiêu chí quan sát được phủ thao tác hợp lệ, không có quyền ngay từ đầu, mất quyền giữa chừng và phân biệt tập rỗng với lỗi tải; chỉ ra một nhiệm vụ kỹ thuật hỗ trợ nhưng không phải story độc lập cho người dùng.

### Bài 4. Thiết kế lát cắt và kế hoạch kiểm chứng

Đầu vào: một trung tâm đào tạo đề nghị “làm bảng điều khiển nhắc lịch màu cam để giảm vắng học”. Học viên đã xác nhận chỗ nhưng đôi khi quên giờ học; nhân viên đang gửi thư nhắc thủ công. Trong 120 lượt đăng ký hợp lệ đã xác nhận và chưa hủy trước khi lớp bắt đầu của một đợt quan sát, có 24 lượt vắng. Chưa có bằng chứng mọi lượt vắng đều do quên. Hệ thống có giờ học, trạng thái hủy và lựa chọn nhận thư nhắc của học viên; không phải ai cũng đồng ý nhận. Giờ học có thể đổi sau khi chuẩn bị thông báo. Chỉ xét nhắc lịch cho một buổi học đã đặt, không xét quảng cáo hay đặt lại tự động.

Đầu ra cần nộp: một story với học viên là người hưởng lợi chính; phạm vi và ngoài phạm vi; ít nhất bốn AC gồm một ngoại lệ đổi/hủy lịch; một cách chia lát cắt hữu ích thay cho việc chia thành màn hình, cơ sở dữ liệu và gửi thư. Tính tỷ lệ vắng nền, định nghĩa tử số/mẫu số/kỳ quan sát cho phép đo tiếp theo, nêu một chỉ số bảo vệ và một giới hạn khi so sánh trước–sau.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

#### Bài 1

Story gợi ý: “Là quản lý kho khi kết thúc ca, tôi muốn tổng hợp và bàn giao danh sách mặt hàng dưới mức tồn tối thiểu cho ca sau, để họ nhận diện đúng những mặt hàng cần bổ sung mà không phải chép lại.” Câu này giữ công việc và lợi ích nhưng chưa khóa Excel, vì định dạng tối ưu chưa được kiểm chứng.

- Nút xuất Excel là **đầu ra/giải pháp dự kiến**, chưa phải giá trị đã nhận.
- Bàn giao đúng mặt hàng cần bổ sung là **giá trị người dùng**, gắn với công việc cuối ca.
- Giữ chân kho là **kết quả kinh doanh kỳ vọng**, có thể chịu tác động của nhiều yếu tố khác.
- Câu hỏi nghiên cứu: ca sau dùng danh sách ở đâu và có cần làm ngoại tuyến không? Câu trả lời giúp so sánh tệp với danh sách chia sẻ thay vì chọn tệp chỉ vì đã được yêu cầu.

#### Bài 2

**Điểm cần làm rõ:** phải phân biệt chưa phân công với chưa phản hồi. Hai trạng thái dẫn đến cách xử lý và người chịu trách nhiệm khác nhau. Không nên dùng một nhãn chung để xây một bộ lọc rồi kỳ vọng cả hai nhu cầu đều được giải quyết.

**Một story phù hợp:**

> Là trưởng ca chuẩn bị bàn giao, tôi muốn nhận diện các yêu cầu chưa có người phụ trách để phân công, nhằm hạn chế yêu cầu bị bỏ sót giữa hai ca.

**Ví dụ tiêu chí:**

- Với phạm vi yêu cầu mà trưởng ca được quyền xem, chỉ những yêu cầu chưa có người phụ trách mới thuộc tập “chưa phân công”, theo quy tắc trạng thái đã thống nhất.
- Yêu cầu đã có người phụ trách không xuất hiện trong tập này chỉ vì chưa trả lời khách hàng.
- Khi không có yêu cầu phù hợp, hệ thống thể hiện trạng thái không có kết quả, phân biệt được với lỗi tải dữ liệu.
- Sau khi một yêu cầu được phân công thành công và dữ liệu được cập nhật, nó không còn được thể hiện là chưa phân công.

**Điều chưa khóa:** không mặc định màu đỏ hoặc một bố cục bộ lọc cụ thể. Giải pháp phải truyền đạt trạng thái rõ ràng và không chỉ dựa vào màu sắc.

**Cách kiểm tra giá trị:** quan sát trưởng ca tìm và phân công yêu cầu còn bỏ trống; theo dõi tỷ lệ yêu cầu còn chưa phân công tại thời điểm bàn giao trong phạm vi đã định nghĩa. Cần có dữ liệu nền và tìm hiểu các nguyên nhân khác như thiếu người trực trước khi hứa giảm một tỷ lệ cụ thể.

Có thể có nhiều cách viết tốt khác. Hãy kiểm tra xem story có giúp nhóm đưa ra quyết định về nhu cầu, phạm vi và kết quả hay chỉ thay một câu giao diện bằng một câu dài hơn.

#### Bài 3

Story gợi ý: “Là chủ không gian làm việc khi một thành viên rời nhóm, tôi muốn thu hồi quyền truy cập của người đó để dữ liệu nhóm không tiếp tục bị truy cập bằng quyền đã cấp.” Lợi ích là kiểm soát truy cập, không phải chỉ có một nút xóa.

1. Chủ có quyền chọn một thành viên không phải chủ và xác nhận thu hồi: quyền của thành viên bị thu hồi, trạng thái kết quả được hiển thị và những lần truy cập tiếp theo bằng quyền đó bị từ chối.
2. Quản trị viên thường hoặc người không có quyền thu hồi thử thao tác: không thay đổi quyền thành viên; chỉ dữ liệu họ được phép xem mới được hiển thị. Ẩn nút không thay thế việc kiểm tra quyền khi thực hiện.
3. Người vừa mất quyền chủ xác nhận trên danh sách đã mở: kiểm tra quyền hiện tại, từ chối thu hồi và báo không còn quyền thực hiện; danh sách cũ không cấp lại quyền.
4. Danh sách tải thành công nhưng không có thành viên thuộc phạm vi cần thu hồi: hiển thị trạng thái rỗng và không thực hiện thay đổi. Nếu tải lỗi, hiển thị lỗi cùng cách thử lại, không khẳng định “không còn ai”.

Nhiệm vụ kỹ thuật có thể là bổ sung kiểm tra quyền phía dịch vụ khi thu hồi. Đây là một phần giúp story an toàn, không phải một công việc người dùng có thể sử dụng trọn vẹn nếu đứng riêng.

#### Bài 4

Story gợi ý: “Là học viên đã xác nhận tham dự một buổi học, tôi muốn nhận lời nhắc theo lựa chọn liên lạc của mình với giờ học hiện hành để chủ động tham dự đúng giờ.” Lợi ích là chuẩn bị và nhớ lịch; giảm vắng là kết quả cần kiểm chứng, không phải lời hứa trong câu story.

Trong phạm vi: một thư nhắc cho một buổi đã đặt, dùng lựa chọn nhận thư, giờ và trạng thái hiện hành. Ngoài phạm vi: bảng điều khiển phân tích lớn, quảng cáo, tự đặt lại lớp và nhiều kênh nhắc. Thời điểm nhắc cần được thống nhất qua nghiên cứu và vận hành trước khi triển khai; đáp án này không tự gán một giờ gửi cố định.

| AC | Điều kiện và kết quả |
|---|---|
| 1 | Đến thời điểm nhắc đã thống nhất, lượt đặt còn xác nhận và học viên đã chọn nhận: gửi lời nhắc có tên buổi và giờ hiện hành qua địa chỉ hợp lệ |
| 2 | Học viên không chọn nhận hoặc đã tắt nhận trước lúc gửi: không gửi thư nhắc; không tự chuyển lựa chọn sang đồng ý |
| 3 | Lượt đặt hoặc buổi học đã hủy trước lúc gửi: không gửi lời nhắc tham dự từ dữ liệu cũ |
| 4 | Giờ đổi sau khi chuẩn bị nhưng trước khi gửi: kiểm tra lại, loại nội dung cũ và chuẩn bị lời nhắc theo giờ mới; không đồng thời gửi hai lời nhắc mâu thuẫn |
| 5 | Gửi thất bại hoặc chưa biết kết quả: phân biệt trạng thái với đã gửi thành công; xử lý thử lại mà không làm học viên nhận trùng cùng lời nhắc |

Lát cắt đầu có thể là nhắc một buổi qua thư cho nhóm học viên tự nguyện, từ kiểm tra điều kiện đến nhận nội dung đúng. Nó vẫn cần xử lý đổi/hủy lịch và lỗi gửi. Cơ sở dữ liệu, tác vụ gửi và giao diện lựa chọn là nhiệm vụ bên dưới lát cắt, không phải ba story giá trị độc lập.

Tỷ lệ vắng nền là `24 / 120 = 20%`. Đơn vị là **lượt đăng ký**, không phải người duy nhất. Trong đợt đánh giá kế tiếp, chốt trước tập buổi học và ngày bắt đầu/kết thúc: tử số là lượt đăng ký hợp lệ đã xác nhận, chưa hủy trước giờ bắt đầu nhưng vắng; mẫu số là toàn bộ lượt đăng ký hợp lệ đã xác nhận và chưa hủy trước giờ bắt đầu của tập buổi đó. Mỗi lượt chỉ tính một lần và đợi buổi kết thúc để có trạng thái tham dự. Tách nhóm đủ điều kiện nhận nhắc, nhóm thực nhận và nhóm không chọn nhận; không dùng số thư gửi làm mẫu số của tỷ lệ vắng.

Chỉ số bảo vệ có thể là tỷ lệ lượt đặt nhận trùng cùng lời nhắc trong số lượt đặt đã nhận ít nhất một thư nhắc của đợt; giảm vắng không biện minh cho thư gây phiền. So sánh trước–sau chưa chứng minh tác động vì lịch học, nhóm học viên và lý do vắng có thể đổi. Nhóm tự chọn nhận cũng có thể vốn chủ động hơn; cần thiết kế đánh giá phù hợp và tìm hiểu nguyên nhân trước khi hứa giảm một mức cụ thể.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một câu đúng mẫu “Là… tôi muốn… để…” vẫn có thể là story kém?
2. Khi nào chi tiết giao diện là ràng buộc hợp lý thay vì khóa giải pháp quá sớm?
3. Tiêu chí chấp nhận, chuẩn hoàn thành chung và phép đo giá trị khác nhau thế nào?
4. Nếu story khó ước lượng do chưa biết cấu trúc dữ liệu cũ, nên xử lý ra sao thay vì giả vờ đạt INVEST?
5. Vì sao chia theo cơ sở dữ liệu, dịch vụ và màn hình thường chưa tạo các lát cắt giá trị độc lập?
6. Tỷ lệ nhấp “tạo nháp” tăng có đủ chứng minh người mua được lợi và doanh thu tăng không? Vì sao?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. Mẫu câu chỉ là khung. Vai trò “người dùng” quá rộng hoặc lợi ích lặp tên nút không giải thích được công việc và lý do cần làm; cần bổ sung hoàn cảnh cùng thay đổi có ý nghĩa.
2. Khi có căn cứ như khả năng tiếp cận, hệ thống thiết kế hoặc trải nghiệm đã kiểm chứng. Phải ghi lý do để nhóm biết phần nào bắt buộc, phần nào còn thử; sở thích màu sắc đơn thuần không tự thành ràng buộc.
3. Tiêu chí chấp nhận xác nhận hành vi riêng của story; chuẩn hoàn thành chung bảo đảm yêu cầu chất lượng xuyên công việc; phép đo giá trị kiểm tra cải thiện khi sử dụng. Đạt hai phần đầu chưa chứng minh phần thứ ba.
4. Tạo công việc khảo sát có câu hỏi, giới hạn thời gian và đầu ra như các trường dữ liệu dùng được cùng hạn chế. Kết quả giúp chốt phạm vi rồi ước lượng, thay vì giấu bất định bằng một con số tùy ý.
5. Một tầng riêng thường chưa cho người dùng hoàn thành công việc. Giữ các nhiệm vụ tầng dưới một lát cắt đầu-cuối, chỉ chia thành các story riêng khi mỗi phần có kết quả dùng được và cách kiểm chứng phù hợp.
6. Không. Nhấp chỉ phản ánh bắt đầu tương tác; có thể nhấp nhiều vì tạo nháp thất bại hoặc đặt nhầm. Cần xem hoàn tất công việc, công chuẩn bị, lỗi và kết quả kinh doanh, đồng thời xét yếu tố gây nhiễu trước khi kết luận nhân quả.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ vai trò hưởng lợi chính và hoàn cảnh làm phát sinh nhu cầu, không chỉ ghi “người dùng”.
- [ ] Phần “tôi muốn” mô tả khả năng hỗ trợ công việc, không mặc định vị trí hoặc màu nút chưa có căn cứ.
- [ ] Phần “để” nêu cải thiện cụ thể, không lặp tên tính năng hay chỉ nêu doanh thu.
- [ ] Tách điều đã quan sát, giả thuyết giải pháp và điều còn cần kiểm chứng trong bối cảnh story.
- [ ] Ghi trong/ngoài phạm vi của một lát cắt người dùng sử dụng được từ đầu đến cuối.
- [ ] Có tiêu chí với đầu vào, hành động và kết quả quan sát được cho luồng thành công.
- [ ] Có tiêu chí cho tập rỗng, dữ liệu thay đổi, lỗi hoặc thử lại phù hợp với story đang xét.
- [ ] Xác định quyền truy cập và hành vi bị cấm; không cắt bỏ kiểm tra quyền để thu nhỏ story.
- [ ] Phân biệt bản nháp với hành động đã cam kết và xác định bước xác nhận cần thiết nếu có.
- [ ] Tách AC, chuẩn hoàn thành chung và phép đo kết quả; không dùng kiểm thử đạt để kết luận giá trị đã có.
- [ ] Định nghĩa phép đo theo đơn vị quan sát, tử số, mẫu số và kỳ đo; theo dõi tác dụng phụ và không bịa mức cải thiện.
- [ ] Đóng các câu hỏi có thể làm đổi phạm vi hoặc an toàn trước khi coi story sẵn sàng triển khai.

## Kết luận

Một user story hữu ích giúp nhóm hiểu **ai cần làm gì, trong hoàn cảnh nào và để đạt lợi ích gì**. Câu story giữ hướng; bối cảnh và bằng chứng giải thích tại sao; tiêu chí chấp nhận làm rõ phạm vi; quan sát sau ra mắt kiểm tra giá trị thực tế.

Trước khi đưa một story vào trao đổi backlog, hãy tự hỏi:

- Người hưởng lợi có đủ cụ thể không?
- Phần “để” có nói được một cải thiện trong công việc không?
- Điều gì đã được kiểm chứng và điều gì vẫn là giả thuyết?
- Nhóm có đủ không gian lựa chọn giải pháp trong các ràng buộc đã biết không?
- Tiêu chí có phân biệt được làm đúng với làm sai không?
- Sau khi bàn giao, nhóm sẽ tìm bằng chứng nào để biết thay đổi có đáng giá?

Khi trả lời được các câu hỏi đó, story trở thành công cụ kết nối vấn đề người dùng với quyết định sản phẩm, thay vì chỉ là một cách đặt tên khác cho màn hình cần xây.

## Tài liệu tham khảo

- [Agile Alliance: User Stories](https://agilealliance.org/glossary/user-stories/): Tra cứu vai trò của story trong trao đổi nhu cầu, giá trị sử dụng và những nhầm lẫn khi coi story chỉ là câu văn hoặc tài liệu yêu cầu.
- [Bill Wake: INVEST in Good Stories, and SMART Tasks](https://xp123.com/invest-in-good-stories-and-smart-tasks/): Nguồn của tác giả đề xuất INVEST; dùng để rà giá trị, tính thương lượng, kích thước, khả năng kiểm chứng và sự khác nhau giữa story với nhiệm vụ.
- [Schwaber và Sutherland: The Scrum Guide 2020](https://scrumguides.org/scrum-guide.html): Tra phần Product Backlog, Product Goal và Definition of Done để đặt story trong quản lý công việc và phân biệt tiêu chí riêng với chuẩn chất lượng chung; Scrum Guide không bắt buộc định dạng user story.
