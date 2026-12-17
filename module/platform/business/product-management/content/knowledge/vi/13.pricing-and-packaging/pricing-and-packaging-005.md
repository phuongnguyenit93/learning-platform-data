# Thiết kế gói dịch vụ, giới hạn tính năng và lộ trình nâng cấp

> **Trọng tâm bài học:** Thiết kế gói dịch vụ là nối nhu cầu của từng phân khúc với quyền sử dụng, hạn mức và đường mở rộng có thể kiểm chứng. **Nguyên tắc cốt lõi:** Khách hàng phải hoàn thành được công việc cốt lõi ở gói phù hợp, dự báo được chi phí và không bị mất dữ liệu hoặc thu phí ngoài ý muốn khi chạm giới hạn hay chuyển gói.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chọn các trục đóng gói dựa trên giá trị thay vì chia đều danh sách tính năng.
- Phân biệt giới hạn theo quy mô, theo tiêu thụ và theo năng lực sản phẩm.
- Viết chính sách quyền sử dụng đủ rõ để thiết kế, kỹ thuật, bán hàng và hỗ trợ cùng thực thi.
- Thiết kế hành trình nâng cấp và hạ cấp không gây mất dữ liệu bất ngờ.
- Đề xuất một thử nghiệm gói dịch vụ có giả thuyết, chỉ số thành công và điều kiện dừng.

Một sản phẩm có thể có mức giá hợp lý nhưng vẫn khó bán nếu khách hàng không biết chọn gói nào, liên tục chạm giới hạn bất ngờ hoặc phải nâng lên một gói quá lớn chỉ để làm tiếp công việc đang dang dở. Ngược lại, một danh sách tính năng dài không tự tạo ra các gói có ý nghĩa.

Trong quản lý sản phẩm, thiết kế gói dịch vụ là chuyển hiểu biết về vấn đề, phân khúc khách hàng và giá trị sản phẩm thành những lựa chọn dễ hiểu, có thể vận hành và kiểm chứng. Công việc không dừng ở bảng giá: Product Manager cần xác định quyền sử dụng, giới hạn, thời điểm gợi ý nâng cấp, trải nghiệm khi vượt ngưỡng và cách đánh giá tác động sau khi ra mắt.

## 1. Gói dịch vụ thực sự đóng gói điều gì?

Cần phân biệt bốn khái niệm liên quan nhưng không thay thế cho nhau:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Đóng gói, hay packaging | Khách hàng nhận được những nhóm giá trị nào? | Công việc cá nhân, cộng tác nhóm, quản trị nhiều nhóm |
| Giá | Khách hàng trả bao nhiêu, theo cách tính nào? | Thuê bao theo tháng, theo số người có quyền biên tập |
| Quyền sử dụng, hay entitlement | Hệ thống cho phép tài khoản thực hiện điều gì? | Có thể bật quy trình phê duyệt; có tối đa năm người biên tập trong gói cơ sở |
| Giới hạn sử dụng | Được dùng bao nhiêu, trong khoảng thời gian nào? | Xử lý tối đa 5.000 phản hồi mới trong mỗi kỳ tháng |

Một gói không chỉ là một mức giá cộng một tập tính năng. Nó là một lời hứa về **kết quả phù hợp với một kiểu khách hàng**, cùng các điều kiện sử dụng rõ ràng.

Ví dụ, một nhóm nhỏ cần gom phản hồi khách hàng và cùng chọn việc ưu tiên. Một tổ chức nhiều phòng ban còn cần phân quyền chi tiết, phê duyệt và khả năng truy vết quyết định. Hai nhóm này có thể sử dụng cùng chức năng thu thập phản hồi nhưng khác nhau về độ phức tạp của công việc, rủi ro vận hành và giá trị cần mua.

## 2. Bắt đầu từ phân khúc và công việc cần hoàn thành

Sai lầm phổ biến là liệt kê tất cả tính năng rồi đánh dấu vào ba cột giá. Cách này thường tạo ra gói thấp thiếu khả năng hoàn thành công việc, gói cao gồm nhiều chức năng không liên quan và khoảng cách giá không có lý do rõ ràng.

Một trình tự tốt hơn là:

1. Xác định ai sử dụng, ai quyết định mua và ai chịu trách nhiệm thanh toán.
2. Mô tả công việc mỗi phân khúc muốn hoàn thành.
3. Tìm điều kiện khiến công việc trở nên phức tạp hoặc có giá trị hơn.
4. Chọn các nhóm giá trị tương ứng với những điều kiện đó.
5. Mới quyết định chức năng, dung lượng và giá của từng nhóm.

### Ví dụ phân khúc theo mức trưởng thành của công việc

| Phân khúc | Công việc chính | Dấu hiệu nhu cầu tăng | Hướng đóng gói |
|---|---|---|---|
| Người khám phá | Tự gom và phân loại phản hồi | Muốn mời đồng đội cùng làm | Gói đủ để hoàn thành một vòng sử dụng cá nhân |
| Nhóm sản phẩm nhỏ | Cùng tổng hợp phản hồi và chọn ưu tiên | Nhiều nguồn dữ liệu, nhiều người cộng tác | Gói cộng tác với quy mô vừa phải |
| Tổ chức nhiều nhóm | Thống nhất cách duyệt và theo dõi quyết định | Phân quyền phức tạp, trách nhiệm giải trình cao | Gói vận hành và quản trị |

Đây là ví dụ phân khúc, không phải quy luật rằng doanh nghiệp lớn luôn cần gói cao. Một công ty lớn có thể chỉ thử nghiệm ở một nhóm nhỏ; một công ty nhỏ có thể cần kiểm soát phê duyệt chặt chẽ. Cần nhận diện nhu cầu thực thay vì dùng quy mô công ty như đại diện duy nhất.

Bằng chứng có thể đến từ phỏng vấn, quan sát hành vi, yêu cầu hỗ trợ và dữ liệu sử dụng. Đặc biệt nên hỏi về tình huống gần nhất: “Khi cần mời thêm người để xử lý phản hồi, nhóm đã làm gì?” thường cung cấp thông tin đáng tin hơn câu hỏi giả định “Bạn có thích gói cao cấp không?”.

**Đầu ra của bước này:** một câu mô tả cho mỗi gói: “Dành cho [khách hàng] cần [kết quả] trong điều kiện [độ phức tạp hoặc quy mô]”. Nếu không viết được câu này mà không kể tên tính năng, cấu trúc gói có thể chưa rõ.

## 3. Chọn trục giá trị và hàng rào giữa các gói

### 3.1. Trục giá trị khác với mọi thứ có thể đếm

Một trục tốt cần trả lời được: khi đại lượng này tăng, khách hàng có thường nhận thêm giá trị và thấy việc trả thêm tiền là hợp lý không?

Có thể đánh giá từng đại lượng theo năm tiêu chí:

| Tiêu chí | Câu hỏi kiểm tra |
|---|---|
| Gắn với giá trị | Đại lượng tăng có đi cùng kết quả mà khách hàng coi trọng không? |
| Dễ hiểu | Khách hàng có giải thích được mình đang trả cho điều gì không? |
| Dự đoán được | Người mua có ước lượng hóa đơn và ngân sách trước khi dùng không? |
| Đo lường được | Sản phẩm có đo nhất quán, giải thích và đối soát được không? |
| Khuyến khích đúng hành vi | Cách tính có cản việc mời đồng đội, khám phá sản phẩm hoặc chia sẻ kết quả không? |

Ví dụ, thu tiền theo tất cả người được mời có thể khiến khách hàng ngại mời người chỉ xem báo cáo. Chỉ tính người có quyền biên tập có thể phù hợp hơn nếu giá trị trả phí nằm ở cộng tác chủ động. Tuy nhiên, cần định nghĩa quyền biên tập là quyền được cấp hay hành động thực sự trong kỳ; hai cách này tạo mức độ dự đoán hóa đơn và cách vận hành khác nhau.

Đếm số thao tác nhấp chuột thường không phù hợp: đại lượng dễ đo nhưng ít phản ánh giá trị và có thể khuyến khích khách hàng tránh sử dụng sản phẩm.

### 3.2. Ba kiểu giới hạn thường gặp

**Giới hạn theo quy mô:** số người biên tập, số chi nhánh hoặc số không gian làm việc. Kiểu này thường dễ dự toán nếu quy mô ổn định, nhưng có thể cản sự lan rộng trong tổ chức.

**Giới hạn theo tiêu thụ:** dung lượng, số phản hồi được xử lý hoặc lượt thực hiện một tác vụ có chi phí. Kiểu này giúp phản ánh chi phí phục vụ nhưng cần đồng hồ đo, thông báo và chính sách vượt mức rõ ràng.

**Giới hạn theo năng lực:** quy trình phê duyệt, quản trị nâng cao hoặc khả năng tích hợp chuyên sâu. Kiểu này phân biệt mức độ phức tạp công việc, nhưng dễ biến thành cắt vụn tính năng nếu thiếu một câu chuyện giá trị thống nhất.

Một cấu trúc có thể kết hợp các kiểu trên, song mỗi trục mới làm việc lựa chọn và dự toán khó hơn. Không cần biến mọi thứ thành một hạn mức. Chẳng hạn, nếu số bảng công việc không phải yếu tố chi phí hay giá trị quyết định, có thể không dùng nó làm trục phân gói.

### 3.3. Hàng rào phải tạo lựa chọn hợp lý

Hàng rào giữa các gói là điều kiện phân biệt khách hàng nên chọn gói nào. Hàng rào tốt giúp người có nhu cầu nhỏ dùng gói nhỏ và người có nhu cầu phức tạp nhận đủ giá trị ở gói cao.

Hàng rào kém thường có một trong các dấu hiệu:

- Khách hàng chưa hoàn thành công việc cốt lõi đã bị chặn.
- Khách hàng phải trả cao hơn nhiều chỉ để đáp ứng một nhu cầu nhỏ.
- Tính năng phụ thuộc lẫn nhau nằm ở các gói khiến chức năng đã mua không sử dụng được.
- Tính năng giúp tin tưởng sản phẩm, chẳng hạn xem và xuất dữ liệu của mình, bị dùng để gây áp lực nâng cấp.
- Gói cao hấp dẫn chủ yếu vì gói thấp bị làm cho khó chịu, không phải vì có giá trị bổ sung.

Cần phân biệt bảo vệ dữ liệu cơ bản với quản trị tổ chức nâng cao. Không nên cắt giảm mức bảo vệ cơ bản của người dùng gói thấp để tạo động lực mua. Các khả năng như luồng phê duyệt phức tạp hoặc báo cáo quản trị có thể phân gói nếu phù hợp nhu cầu, nhưng tên gọi và lời hứa phải chính xác.

## 4. Xây dựng kiến trúc gói: từ lời hứa đến bảng quyền

Một cấu trúc đơn giản có thể gồm:

- **Gói khởi đầu:** giúp khách hàng trải nghiệm trọn vẹn giá trị cốt lõi ở quy mô nhỏ.
- **Gói cộng tác:** mở rộng cùng công việc đó cho một nhóm làm việc thường xuyên.
- **Gói quản trị:** giải quyết sự phức tạp của nhiều người, nhiều trách nhiệm và quy trình kiểm soát.

Đây là mẫu để suy nghĩ, không phải yêu cầu phải có ba gói. Nếu dữ liệu chỉ cho thấy hai nhóm nhu cầu rõ rệt, hai gói có thể tốt hơn. Nếu các phân khúc có quy trình rất khác nhau, cần xem xét các sản phẩm hoặc cấu hình riêng thay vì ép vào một thang nâng cấp duy nhất.

### 4.1. Khi nào dùng tiện ích mua thêm?

Tiện ích mua thêm, hay add-on, phù hợp với nhu cầu tương đối độc lập: một nhóm cần thêm dung lượng nhưng chưa cần toàn bộ khả năng quản trị của gói cao.

Add-on có thể giảm bước nhảy nâng cấp, nhưng quá nhiều add-on làm tổng chi phí khó hiểu. Trước khi thêm, hãy kiểm tra:

- Nhu cầu này xuất hiện ở nhiều phân khúc hay tập trung vào một gói?
- Có thể giải thích giá trị và đơn vị tính trong một câu không?
- Tổng tiền sau khi mua thêm có minh bạch và có thể dự báo không?
- Có tạo ra cấu hình rẻ hơn nhưng nhận nhiều quyền hơn gói cao một cách vô lý không?
- Nếu add-on hết hạn, sản phẩm sẽ xử lý dữ liệu và quyền như thế nào?

Không nên mặc định dùng add-on để sửa mọi vấn đề của bảng gói. Nếu hầu hết khách hàng đều phải mua cùng một tiện ích, có thể nó cần nằm trong gói cơ sở.

### 4.2. Phân biệt bảng tiếp thị với nguồn quyền chuẩn

Bảng giá là cách trình bày cho người mua. Bảng quyền là mô tả chính xác để vận hành sản phẩm. Một ô “Có” trên bảng giá chưa đủ cho kỹ thuật biết quyền có áp dụng với thành viên hiện có, dữ liệu lịch sử hay từng không gian làm việc hay không.

Mỗi quyền nên có tối thiểu:

- Tên và ý nghĩa nghiệp vụ.
- Đối tượng áp dụng: cá nhân, nhóm, không gian làm việc hay toàn tổ chức.
- Gói được dùng, giới hạn và đơn vị đếm.
- Kỳ tính, thời điểm đặt lại và múi giờ nếu liên quan.
- Quy tắc khi nâng cấp, hạ cấp, hết dùng thử hoặc thanh toán có vấn đề.
- Hành động được phép khi vượt ngưỡng.
- Người chịu trách nhiệm giải đáp và xử lý ngoại lệ.

## 5. Ví dụ hoàn chỉnh: đóng gói sản phẩm Phản Hồi

Toàn bộ sản phẩm, mức giá, chi phí và hạn mức dưới đây là **giả định phục vụ học tập**, không phải dữ liệu thị trường hoặc đề xuất giá sẵn dùng cho một doanh nghiệp thực.

### 5.1. Bối cảnh và giả thuyết

Phản Hồi giúp nhóm sản phẩm nhập phản hồi từ nhiều nguồn, phân loại và cùng chọn vấn đề cần ưu tiên. Nhóm muốn kiểm chứng hai giả thuyết:

1. Nhóm nhỏ sẵn sàng trả cho cộng tác và khối lượng xử lý cao hơn sau khi đã hoàn thành một vòng tổng hợp phản hồi.
2. Tổ chức nhiều nhóm cần trả thêm chủ yếu vì quy trình phê duyệt và quản trị, không chỉ vì số phản hồi tăng.

Gói được tính cho **một không gian làm việc**. Giá niêm yết trong bài là theo tháng; các phép tính chưa xét thuế, chiết khấu hay phí thanh toán.

| Thành phần | Khám phá | Nhóm | Vận hành |
|---|---:|---:|---:|
| Giá cơ sở mỗi tháng | 0 đồng | 590.000 đồng | 1.490.000 đồng |
| Chỗ biên tập đi kèm | 1 | 5 | 15 |
| Người chỉ xem | Không thu thêm theo người | Không thu thêm theo người | Không thu thêm theo người |
| Phản hồi mới được xử lý mỗi tháng | 500 | 5.000 | 20.000 |
| Thu thập, phân loại và ưu tiên cơ bản | Có | Có | Có |
| Cộng tác biên tập | Trong phạm vi một người | Có | Có |
| Quy trình phê duyệt nhiều bước | Không | Không | Có |
| Phân quyền theo nhóm và báo cáo quản trị | Không | Không | Có |
| Xem và xuất dữ liệu đã có | Có | Có | Có |

Trong ví dụ này, số bảng công việc không phải trục phân gói. Cụm “người chỉ xem không thu thêm theo người” cũng không có nghĩa là cam kết mọi tài nguyên kỹ thuật đều vô hạn; chính sách sử dụng hợp lệ và giới hạn kỹ thuật cần được diễn đạt riêng, không che giấu một hạn mức thương mại trong điều khoản mơ hồ.

### 5.2. Hai lựa chọn mua thêm

- Gói Nhóm cho mua thêm chỗ biên tập với giá 90.000 đồng/chỗ/tháng, tối đa tổng cộng 10 chỗ. Gói Vận hành cho mua thêm với giá 80.000 đồng/chỗ/tháng, tối đa tổng cộng 30 chỗ. Vượt phạm vi này chưa nằm trong thử nghiệm và cần đánh giá nhu cầu riêng, không hiển thị như một lựa chọn đã hỗ trợ.
- Hai gói trả phí có thể chủ động mua thêm một khối 1.000 phản hồi mới với giá 60.000 đồng. Không tự động bán thêm hoặc tự động thu phí vượt mức. Khối mua thêm chỉ có hiệu lực trong kỳ tháng hiện tại; thời điểm hết hạn phải hiện trước khi xác nhận.

Gói Khám phá không có tiện ích mua thêm trong thử nghiệm này. Nếu cần cộng tác biên tập hoặc xử lý nhiều hơn, khách hàng được giới thiệu gói Nhóm.

Với sáu người biên tập, khách hàng có thể chọn gói Nhóm cộng một chỗ, tổng 680.000 đồng/tháng, thay vì buộc phải lên 1.490.000 đồng. Với mười người biên tập, tổng tiền là 1.040.000 đồng/tháng. Chênh lệch lên Vận hành khi đó là 450.000 đồng/tháng, đổi lại hạn mức xử lý cao hơn và năng lực quản trị bổ sung. Không được gọi Vận hành là “rẻ hơn” trong mọi trường hợp.

Đây là lựa chọn có đánh đổi: add-on làm gói Nhóm linh hoạt hơn nhưng có thể làm giảm số khách nâng lên Vận hành. Cần đánh giá doanh thu và mức phù hợp của lựa chọn, không chỉ tối đa hóa tỷ lệ nâng cấp.

### 5.3. Kiểm tra chi phí phục vụ ở sát giới hạn

Giả sử chi phí phục vụ một không gian làm việc mỗi tháng gồm:

- Hạ tầng nền: 40.000 đồng.
- Mỗi chỗ biên tập đã cấp quyền: 10.000 đồng.
- Mỗi phản hồi mới được xử lý: 15 đồng.
- Chi phí hỗ trợ quy đổi: 50.000 đồng cho gói Nhóm; 150.000 đồng cho gói Vận hành.

Xét đúng số chỗ và phản hồi đi kèm gói, chưa mua thêm:

```text
Chi phí Nhóm
= 40.000 + 5 × 10.000 + 5.000 × 15 + 50.000
= 215.000 đồng/tháng

Chi phí Vận hành
= 40.000 + 15 × 10.000 + 20.000 × 15 + 150.000
= 640.000 đồng/tháng

Biên đóng góp giản lược
= (Doanh thu - Chi phí phục vụ trong giả định) / Doanh thu

Nhóm:      (590.000 - 215.000) / 590.000 ≈ 63,6%
Vận hành:  (1.490.000 - 640.000) / 1.490.000 ≈ 57,0%
```

Gói cao có phần đóng góp tuyệt đối lớn hơn nhưng tỷ lệ đóng góp trong tình huống dùng hết phần đi kèm lại thấp hơn. Đây không phải lợi nhuận ròng: phép tính chưa bao gồm chi phí phát triển, bán hàng, thu hút khách hàng, thuế và các chi phí khác. Nó cũng chưa phản ánh phân bố sử dụng thực tế hoặc chi phí gói miễn phí.

PM cần kiểm tra thêm mức dùng thông thường, nhóm dùng rất nhiều, chi phí tăng khi tải cao và mức hỗ trợ cần thiết. Không nên kết luận giá tốt chỉ vì một kịch bản trung bình có phần đóng góp dương. Ngược lại, chi phí chỉ là một ràng buộc; không thay thế nghiên cứu giá trị và mức sẵn sàng trả của khách hàng.

### 5.4. Sản phẩm bàn giao và hành trình đầu-cuối

Một nhóm đã hoàn thành vòng nhập, phân loại và chọn ưu tiên trên Phản Hồi, nay cần **7 người biên tập, 6.800 phản hồi trong kỳ đầu**, không cần phê duyệt. Trong 6.800 phản hồi, 2.000 là dữ liệu lịch sử nhập một lần; kỳ sau dự kiến 4.800. Nhóm bắt đầu kỳ trả phí mới, chưa tiêu thụ hạn mức. Các phép tính vẫn dùng bảng giá giả định, chưa xét thuế và không có phân bổ giữa kỳ.

**Quyết định đề xuất:** Nhóm cộng 2 chỗ biên tập, cộng 2 khối 1.000 phản hồi cho kỳ đầu. Tiền kỳ đầu là **590.000 + 2 × 90.000 + 2 × 60.000 = 890.000 đồng**; kỳ sau là **770.000 đồng/tháng** nếu giữ 7 chỗ và không mua thêm khối. Phương án Vận hành là 1.490.000 đồng/tháng, có năng lực quản trị chưa cần đến. Đây là lựa chọn cho dữ kiện này, không phải kết luận mọi khách hàng đều nên ở gói Nhóm.

Bảng sau là đầu ra nghiệp vụ có thể dùng để bàn giao thiết kế, kỹ thuật và hỗ trợ; bảng gói ở mục 5.1 là danh mục quyền chuẩn đi kèm.

| Bước | Quyết định và đầu ra cần có |
|---|---|
| Xác định nhu cầu | Ghi 7 chỗ theo quyền đã cấp, 6.800 phản hồi thành công trong một không gian, không cần phê duyệt; tách đột biến kỳ đầu khỏi nhu cầu lặp lại |
| So sánh lựa chọn | Hiển thị Nhóm cấu hình trên với 890.000 đồng kỳ đầu, 770.000 đồng kỳ sau và Vận hành 1.490.000 đồng; không gắn nhãn gói cao là rẻ nhất |
| Xác nhận mua | Chỉ người có quyền thanh toán xác nhận; hiện giá từng dòng, tổng tiền, kỳ hiệu lực và thời điểm 2 khối mua thêm hết hạn; không tự gia hạn khối phản hồi |
| Xác minh và cấp quyền | Sau khi giao dịch được xác nhận, ghi cấu hình gói Nhóm, 7 chỗ, 5.000 phản hồi đi kèm và 2.000 mua thêm; lưu mã giao dịch để đối soát |
| Nhận giá trị | 7 thành viên được biên tập; nhập 6.800 bản ghi hợp lệ làm mức dùng thành 6.800/7.000, còn 200 lượt trong kỳ; theo dõi nhóm hoàn thành một phiên tổng hợp cùng nhau |
| Chuyển kỳ | Hết kỳ, 200 lượt còn lại không cộng dồn; quyền 7 chỗ giữ nguyên nếu thuê bao tiếp tục; hạn mức kỳ mới là 5.000 và không tự mua lại 2 khối |

**Ba điểm phân tích thiết kế:**

1. Tách số chỗ lặp lại khỏi lượng nhập lịch sử giúp khách hàng mua đúng nhu cầu, thay vì trả lâu dài cho một đột biến một lần.
2. Tách bản ghi thanh toán khỏi mức dùng giúp giải thích được vì sao tổng quyền là 7.000 nhưng còn 200; xóa dữ liệu không cấp lại lượt và không gây sai lệch đối soát.
3. Đo phiên cộng tác hoàn tất sau mua giúp kiểm tra giá trị của 2 chỗ mới; chỉ đếm giao dịch sẽ bỏ qua trường hợp thành viên không tham gia được.

**Nhánh ngoại lệ và tiêu chí chấp nhận Given–When–Then:**

| Given: điều kiện trước | When: sự kiện | Then: kết quả phải đạt |
|---|---|---|
| Trang thanh toán đã quay về nhưng giao dịch chưa xác minh | Chủ sở hữu mở lại trang gói | Hiện đang xử lý, giữ quyền hiện có và không mời mua lại như thể giao dịch thất bại |
| Giao dịch 890.000 đồng đã được xử lý và cấp quyền | Cùng mã xác nhận được gửi lại | Vẫn chỉ có 7 chỗ và tổng 7.000 lượt cho kỳ đầu, không tăng gấp đôi chỗ hoặc khối phản hồi |
| Đã dùng đủ 7.000 lượt | Có thêm một bản ghi mới hợp lệ | Không ghi nhận nhập thành công hoặc tự thu 60.000 đồng; báo rõ giới hạn, thời điểm đặt lại và lựa chọn mua; đọc, xuất dữ liệu cũ vẫn được phép |

Chính sách cấp và thu hồi quyền có thể đối chiếu với [Stripe Billing: Entitlements](https://docs.stripe.com/billing/entitlements). Cấu hình số chỗ, cách đếm và bảo vệ dữ liệu ở đây vẫn là quyết định của sản phẩm Phản Hồi, không phải mặc định do cổng thanh toán bảo đảm.

## 6. Thiết kế giới hạn để khách hàng có thể hiểu và dự báo

Một con số như “5.000 phản hồi/tháng” vẫn còn nhiều khoảng trống. Nếu không làm rõ, nhóm sản phẩm sẽ có các cách hiểu khác nhau khi thiết kế, lập trình, bán hàng và giải quyết khiếu nại.

### 6.1. Định nghĩa đơn vị đếm

Trong ví dụ Phản Hồi, có thể chốt như sau:

| Quy tắc | Định nghĩa trong thử nghiệm |
|---|---|
| Phản hồi được tính | Một bản ghi mới được nhập và xử lý thành công lần đầu trong không gian làm việc |
| Thử lại yêu cầu | Thử lại cùng một thao tác nhập có mã nhận diện ổn định không tính thêm bản ghi đã xử lý |
| Bản ghi trùng | Bản ghi được hệ thống xác định là trùng theo quy tắc đã công bố không bị tính như bản ghi mới |
| Nhập lỗi | Bản ghi bị từ chối hoặc xử lý thất bại không tiêu thụ hạn mức thành công |
| Xóa dữ liệu | Xóa một bản ghi đã xử lý không hoàn lại lượt đã tiêu thụ trong kỳ |
| Phạm vi đếm | Tổng của một không gian làm việc, không phải riêng từng thành viên hoặc từng nguồn |
| Kỳ tháng | Từ thời điểm bắt đầu kỳ thuê bao đến cùng mốc ngày của tháng tiếp theo; tháng thiếu ngày tương ứng dùng ngày cuối tháng |
| Múi giờ hiển thị | Asia/Ho_Chi_Minh; giao diện luôn hiện thời điểm đặt lại cụ thể |
| Chuyển kỳ | Phần đi kèm chưa dùng không cộng dồn; khối mua thêm cũng hết hiệu lực tại cuối kỳ |

Quy tắc nhận diện trùng và thử lại cần có tiêu chí rõ để kỹ thuật triển khai nhất quán; không thể chỉ ghi “không tính trùng” mà bỏ trống phạm vi nhận diện. Ví dụ, mã nhập từ cùng một nguồn và mã phản hồi bên nguồn có thể giúp phân biệt thử lại với phản hồi thực sự mới. Nếu chưa bảo đảm được quy tắc đếm, chưa nên bán một lời hứa dựa trên quy tắc đó.

Gói Khám phá có kỳ cấp hạn mức tháng theo ngày tạo không gian làm việc, với cùng quy tắc ngày cuối tháng. Khi chuyển sang trả phí lần đầu, kỳ thuê bao mới được bắt đầu và phải được thông báo trước khi xác nhận. Không tự áp quy tắc “mỗi tháng” thành “mỗi 30 ngày” nếu hai cách này tạo thời điểm đặt lại khác nhau.

### 6.2. Định nghĩa chỗ biên tập

Trong bài này, chỗ biên tập được tính theo **quyền đã cấp**, không theo số ngày có hoạt động. Chủ sở hữu có quyền biên tập cũng chiếm một chỗ. Người chỉ xem không chiếm chỗ.

- Lời mời biên tập chưa được chấp nhận không chiếm chỗ; tại thời điểm chấp nhận phải kiểm tra lại chỗ trống.
- Nếu không còn chỗ, không âm thầm mua thêm. Người nhận được thông báo rõ và chủ sở hữu có thể giải phóng chỗ hoặc xác nhận mua.
- Chuyển một thành viên sang chỉ xem giải phóng quyền sử dụng chỗ ngay, nhưng không tự tạo khoản hoàn tiền.
- Số chỗ đã mua và số chỗ đang được cấp quyền phải được hiển thị riêng.

Các quy tắc này ngăn việc thông báo “đã mời thành công” nhưng người được mời không thể tham gia, hoặc phát sinh tiền chỉ vì một thành viên gửi lời mời.

### 6.3. Chọn phản ứng khi gần và vượt giới hạn

| Tình huống | Phản ứng sản phẩm dự kiến |
|---|---|
| Dùng 80% hạn mức xử lý | Hiện cảnh báo nhẹ trong trang sử dụng, dự báo khả năng chạm ngưỡng nếu có đủ dữ liệu |
| Dùng hết 100% | Thông báo cho người quản trị; nêu thời điểm đặt lại và các lựa chọn có giá rõ ràng |
| Tiếp tục nhập dữ liệu mới khi đã hết | Tạm ngừng phần nhập mới; không xác nhận thành công rồi bỏ dữ liệu |
| Xem, tìm kiếm, phân loại dữ liệu cũ | Tiếp tục sử dụng được |
| Xuất dữ liệu cũ | Tiếp tục sử dụng được |
| Người không có quyền thanh toán chạm ngưỡng | Có thể báo cho người quản trị, không thấy nút thanh toán như thể mình có quyền mua |

Với tác vụ nhập qua tích hợp, không chỉ cần thông báo trên giao diện. Cần phản hồi lỗi có thể hiểu và xử lý được, lưu trạng thái lần nhập, cho biết nguồn nào đang ngừng cập nhật và hướng dẫn thử lại sau khi có hạn mức. Nếu hệ thống giữ hàng chờ, phải công bố thời gian giữ và cách phục hồi; không hứa giữ vô thời hạn khi chưa có khả năng vận hành đó.

Giới hạn cứng phù hợp hơn khi cần kiểm soát chi phí hoặc không được phát sinh hóa đơn bất ngờ. Giới hạn mềm, như cho dùng thêm trong khoảng ân hạn, có thể tránh gián đoạn nhưng cần định nghĩa rõ dung lượng, thời gian, đối tượng và cách kết thúc. “Linh động tùy trường hợp” không phải một chính sách sản phẩm đủ để triển khai.

## 7. Thiết kế lộ trình nâng cấp theo thời điểm nhận ra giá trị

Nâng cấp là một hành trình, không chỉ là nút thanh toán:

```mermaid
flowchart TD
    A["Hoàn thành công việc cốt lõi"] --> B["Xuất hiện nhu cầu mới hoặc quy mô tăng"]
    B --> C["Hiểu giới hạn và so sánh các lựa chọn"]
    C --> D{"Người thao tác có quyền mua?"}
    D -->|Không| E["Gửi yêu cầu cho quản trị, giữ quyền hiện có"]
    E --> F["Người có quyền xem tổng chi phí, quyền mới và ngày hiệu lực"]
    D -->|Có| F
    F --> G["Xác nhận thanh toán"]
    G --> H{"Giao dịch đã được xác minh?"}
    H -->|Chưa| I["Hiện trạng thái chờ và đối soát, chưa cấp thêm quyền"]
    I --> H
    H -->|Có| J["Cấp quyền nhất quán, không xử lý trùng giao dịch"]
    J --> K["Khách hàng sử dụng được giá trị vừa mua"]
```

### 7.1. Chọn tác nhân gợi ý nâng cấp

Các tác nhân có thể gồm:

- Người dùng chủ động chọn một chức năng quản trị chưa thuộc gói.
- Số người biên tập sắp vượt phần đã mua.
- Mức xử lý sắp hết trong khi tốc độ sử dụng cho thấy còn nhiều nhu cầu.
- Người quản trị chủ động xem trang gói và thanh toán.

Không nên dùng tất cả tín hiệu để mở hộp thoại chặn. Cần cân nhắc độ tin cậy của tín hiệu và tính khẩn cấp. Khi mức sử dụng tăng đột biến do nhập dữ liệu lịch sử một lần, đề xuất mua khối bổ sung có thể phù hợp hơn nâng toàn bộ gói dài hạn.

### 7.2. Thông điệp tốt phải giúp lựa chọn

Ví dụ thông báo cho chủ sở hữu gói Nhóm:

> Không gian làm việc đã xử lý 4.200/5.000 phản hồi trong kỳ này. Hạn mức đặt lại lúc 00:00 ngày 18/07 theo giờ Việt Nam. Bạn có thể mua thêm 1.000 phản hồi cho kỳ hiện tại với giá 60.000 đồng, hoặc xem gói Vận hành nếu thường xuyên cần khối lượng cao hơn. Không có khoản phí vượt mức tự động.

Mốc thời gian trong thông báo chỉ là dữ liệu minh họa; sản phẩm phải lấy mốc thực từ kỳ của tài khoản. Trước khi mua khối bổ sung, cần hiện lại chính xác ngày hết hiệu lực và số tiền khách hàng sẽ trả.

Một thông điệp tốt có bốn phần: hiện trạng, ảnh hưởng, lựa chọn và chi phí. Câu “Mở khóa sức mạnh không giới hạn ngay!” không giải thích người dùng đang gặp vấn đề gì hoặc sẽ trả cho điều gì.

### 7.3. Đo giá trị sau khi nâng cấp

Thanh toán thành công chưa phải kết thúc. Với nâng cấp vì phê duyệt, kết quả cần theo dõi là khách hàng thiết lập và hoàn thành được một quy trình phê duyệt thật. Với mua thêm chỗ, cần theo dõi người mới tham gia và cộng tác được.

Nếu nhiều người nâng cấp nhưng không dùng quyền mới, có thể thông điệp đã gây hiểu lầm, tính năng khó thiết lập hoặc người mua chỉ muốn thoát khỏi một điểm chặn. Tăng doanh thu ngắn hạn trong tình huống này có thể đi kèm hạ cấp hoặc rời bỏ sau đó.

## 8. Quy định chuyển gói, dùng thử và hạ cấp trước khi ra mắt

### 8.1. Nâng cấp giữa kỳ

PM cần phối hợp tài chính, vận hành và kỹ thuật để chọn chính sách có thể thực thi. Với ví dụ này, giả định:

- Nâng gói trả phí hoặc mua thêm chỗ có hiệu lực ngay sau khi việc mua được xác nhận thành công.
- Phần giá chênh lệch và chỗ bổ sung được tính theo phần kỳ còn lại; số tiền chính xác phải được hiển thị trước khi khách hàng xác nhận.
- Khi đổi từ Nhóm sang Vận hành, tổng phần phản hồi đi kèm kỳ hiện tại tăng từ 5.000 lên 20.000; lượng đã dùng không bị đặt lại về không.
- Khối phản hồi đã mua riêng vẫn được giữ đến hết kỳ hiện tại.
- Ngày kết thúc kỳ không tự thay đổi khi chuyển giữa hai gói trả phí.

Ví dụ, nếu đã dùng 4.200 phản hồi rồi nâng lên Vận hành, phần còn lại từ hạn mức đi kèm là 15.800, không phải 20.000 mới hoàn toàn. Không được biến thao tác đổi gói qua lại thành cách cấp lại hạn mức nhiều lần.

### 8.2. Dùng thử năng lực cao hơn

Có thể cho thử quy trình phê duyệt để người dùng hiểu giá trị trước khi mua. Nếu áp dụng dùng thử, cần chốt riêng:

- Ai đủ điều kiện và một không gian làm việc được thử bao nhiêu lần.
- Thời lượng, ngày kết thúc, quyền được mở và những hạn mức không thay đổi.
- Có cần phương thức thanh toán không; có tự chuyển trả phí không.
- Người dùng sẽ mất quyền nào khi hết thử và cấu hình đã tạo được giữ ra sao.

Ví dụ chính sách thử có thể là: mở chức năng quản trị trong 14 ngày nhưng không tăng hạn mức xử lý, không yêu cầu thẻ và không tự chuyển sang trả phí. Đây chỉ là phương án cần kiểm chứng, không phải một phần đã có trong bảng gói minh họa. Thời gian thử cần đủ để người dùng gặp được tình huống sử dụng thật, thay vì chọn tùy ý vì một con số quen thuộc.

### 8.3. Hạ cấp là một phần của trải nghiệm sản phẩm

Trong ví dụ, hạ gói hoặc giảm số chỗ mua thêm có hiệu lực từ kỳ kế tiếp. Màn hình xác nhận phải nêu gói hiện tại còn hiệu lực đến khi nào và chuẩn bị những gì.

Nếu một không gian làm việc có 12 người biên tập muốn về Nhóm với 5 chỗ, hệ thống cần cho người quản trị chọn cấu hình hợp lệ trước ngày chuyển. Không tùy tiện loại 7 người hoặc tự bán thêm chỗ để hoàn tất hạ cấp. Nếu chưa chọn, yêu cầu hạ cấp ở trạng thái chưa hoàn tất và phải hiện rõ điều này; quy trình hủy thuê bao cần được xử lý riêng, không bị buộc phải giữ một gói trả phí chỉ vì vượt hạn mức.

Với chức năng quản trị chỉ có ở gói Vận hành:

- Nêu rõ cấu hình nào không còn chạy sau ngày hạ cấp.
- Yêu cầu xử lý các quy trình phê duyệt đang mở theo chính sách đã xác định trước.
- Giữ lịch sử và khả năng đọc, xuất dữ liệu theo cam kết.
- Không xóa cấu hình hoặc dữ liệu bất ngờ chỉ để ép giữ gói.

Hủy thuê bao, hạ cấp và tạm ngưng do thanh toán thất bại là các trạng thái khác nhau. Cần có chính sách riêng về ngày hiệu lực, khoảng khắc phục và quyền còn lại, thay vì gộp tất cả thành “tài khoản bị khóa”.

## 9. Chuyển thiết kế thương mại thành yêu cầu triển khai

Một tài liệu bàn giao tốt không yêu cầu kỹ thuật tự suy diễn chính sách thương mại. Có thể mô tả bằng ba lớp:

1. **Danh mục gói và phiên bản:** quyền đi kèm của từng gói tại một thời điểm.
2. **Hợp đồng của tài khoản:** gói đã mua, số chỗ, add-on, thời điểm hiệu lực và ngoại lệ đã được phê duyệt.
3. **Mức dùng:** lượng đã tiêu thụ trong kỳ theo quy tắc đếm.

Quyền hiện tại phải được xác định từ các lớp này, không chỉ từ một nhãn gói trên giao diện. Trạng thái thanh toán và quyền sử dụng phải liên kết nhưng không được cập nhật một cách rời rạc khiến tài khoản đã trả tiền vẫn bị chặn.

### Ví dụ tiêu chí chấp nhận

| Tình huống | Kết quả cần xác minh |
|---|---|
| Hai người đồng thời chấp nhận lời mời khi chỉ còn một chỗ | Chỉ một quyền biên tập mới được cấp; người còn lại nhận giải thích rõ, không phát sinh mua ngoài ý muốn |
| Hai nguồn đồng thời nhập khi chỉ còn một đơn vị xử lý | Tổng lượng được chấp nhận tuân thủ cùng hạn mức, không phụ thuộc màn hình nào cập nhật trước |
| Tín hiệu thanh toán thành công được gửi lại | Không cấp thêm cùng một add-on hoặc tăng hạn mức hai lần |
| Trang thanh toán trả về nhưng trạng thái còn đang xử lý | Hiện trạng thái chờ; không khẳng định nâng cấp đã xong và không yêu cầu mua lần nữa |
| Mua thành công nhưng cấp quyền chậm | Có cách phát hiện, đối soát và phục hồi; hỗ trợ tìm được giao dịch liên quan |
| Đổi gói giữa kỳ | Giữ đúng ngày kỳ, lượng dùng và khối bổ sung; không cấp lại hạn mức do đổi gói |
| Hết hạn mức | Không chặn xem và xuất dữ liệu đã có; phần nhập mới không bị thất lạc âm thầm |
| Một tài khoản có nhiều không gian làm việc | Quyền và mức dùng không bị áp nhầm giữa các không gian |

Giới hạn phải được thực thi tại nơi xử lý nghiệp vụ, không chỉ bằng cách ẩn nút trên giao diện. Cần có một cách xác định quyền nhất quán cho web, ứng dụng, tác vụ nền và tích hợp. PM không cần chọn toàn bộ kỹ thuật triển khai, nhưng phải chỉ ra kết quả nghiệp vụ và các tình huống đồng thời dễ gây sai lệch.

Ngoại lệ của bán hàng hoặc hỗ trợ cần có phạm vi, người phê duyệt và ngày kết thúc. Một chuỗi ngoại lệ vĩnh viễn không được ghi nhận sẽ làm bảng gói mất ý nghĩa và khiến nhóm không thể phân tích gói nào thực sự có hiệu quả.

## 10. Ra mắt và kiểm chứng cấu trúc gói

### 10.1. Tách các giả thuyết cần kiểm tra

Một thay đổi gói có thể đồng thời làm đổi giá, hạn mức, thông điệp và luồng thanh toán. Nếu thay tất cả rồi chỉ nhìn doanh thu, khó biết nguyên nhân.

Ví dụ giả thuyết có thể kiểm chứng:

> Với các không gian làm việc đã hoàn thành một vòng tổng hợp phản hồi và cần từ sáu đến mười người biên tập, cho phép mua thêm chỗ trên gói Nhóm sẽ tăng số nhóm tiếp tục cộng tác sau khi chạm giới hạn, mà không làm giảm phần đóng góp và mức duy trì của nhóm khách hàng này dưới ngưỡng đã thống nhất.

Giả thuyết này nêu rõ đối tượng, thay đổi, hành vi mong muốn và ràng buộc. Nó tốt hơn phát biểu “Thêm gói linh hoạt sẽ tăng chuyển đổi”.

### 10.2. Chọn chỉ số theo hành trình

| Nhóm chỉ số | Ví dụ | Lưu ý diễn giải |
|---|---|---|
| Hiểu lựa chọn | Người thử có chọn được gói phù hợp từ tình huống mô tả không? | Bài kiểm tra hiểu không thay thế hành vi mua thật |
| Tiếp cận giới hạn | Tỷ lệ không gian đủ điều kiện chạm giới hạn | Cao có thể do tăng trưởng, cũng có thể do hạn mức quá thấp |
| Nâng cấp | Số không gian nâng cấp / số không gian đủ điều kiện đã thấy đề xuất | Cần định nghĩa sự kiện đủ điều kiện và khoảng thời gian quy đổi |
| Nhận giá trị | Tỷ lệ người mua sử dụng thành công quyền mới | Đo sự kiện hoàn thành công việc, không chỉ mở trang tính năng |
| Kinh tế | Doanh thu và phần đóng góp trên mỗi không gian đủ điều kiện | Không chỉ đo trên người đã mua vì có thiên lệch lựa chọn |
| Bảo vệ trải nghiệm | Gián đoạn nhập liệu, yêu cầu hỗ trợ, hoàn tiền, hạ cấp và rời bỏ | Phân biệt theo gói, nhóm nhu cầu và thời gian kể từ thay đổi |

Tỷ lệ nâng cấp tăng không tự chứng minh phương án tốt. Nếu hạn mức giảm khiến nhiều người bị chặn, số lượt mua có thể tăng trong lúc tổng số nhóm tiếp tục sử dụng giảm.

### 10.3. Thiết kế thử nghiệm và ngưỡng quyết định

Nếu có đủ điều kiện thử nghiệm ngẫu nhiên, đơn vị phân nhóm nên là không gian làm việc để các thành viên cộng tác không nhìn thấy chính sách mâu thuẫn trong cùng nhóm. Cần xác định trước:

- Nhóm nào được tham gia, có loại khách hàng có hợp đồng riêng hay không.
- Chính sách nào thay đổi; biến nào giữ nguyên.
- Chỉ số chính, cửa sổ quan sát và cách xử lý nhóm chưa đủ thời gian theo dõi.
- Mức cải thiện có ý nghĩa kinh doanh và mức suy giảm tối đa chấp nhận được ở chỉ số bảo vệ.
- Điều kiện dừng sớm, chẳng hạn phát sinh thu phí sai hoặc lỗi mất dữ liệu.

Không tự chọn cỡ mẫu hoặc thời gian chỉ vì thuận tiện. Cần dựa vào tỷ lệ nền, độ biến động, chu kỳ quyết định mua và độ lớn thay đổi cần phát hiện. Nếu dữ liệu ít, có thể thử với một nhóm khách hàng nhỏ, phỏng vấn sâu và theo dõi hành vi, nhưng phải nói rõ bằng chứng chưa đủ để khẳng định quan hệ nhân quả.

Khi không thể chia thử nghiệm, so sánh trước và sau cần xem xét các thay đổi đồng thời như chiến dịch thu hút khách hàng, mùa vụ hoặc thay đổi sản phẩm. Không gán mọi biến động doanh thu cho bảng gói mới.

### 10.4. Khách hàng hiện hữu và phiên bản gói

Không nên âm thầm áp bảng gói mới lên mọi tài khoản. Kế hoạch ra mắt phải nêu rõ:

- Áp dụng cho khách mới, khách hiện hữu hay cả hai.
- Quyền theo gói cũ có được giữ không, đến khi nào.
- Thời gian thông báo và các lựa chọn của khách hàng.
- Cách hỗ trợ tra cứu một tài khoản đang ở phiên bản gói nào.
- Cách quay lại phương án cũ nếu phát hiện lỗi thương mại hoặc quyền sử dụng.

Thay đổi bảng giá trên trang giới thiệu không đồng nghĩa đã thay đổi mọi hợp đồng đang tồn tại. Nội dung bán hàng, trang thanh toán, trung tâm trợ giúp và quyền thực thi cần cùng nói một chính sách.

## 11. Mẫu quyết định dành cho Product Manager

Có thể dùng mẫu ngắn sau khi chuẩn bị một phương án gói cho nhóm thảo luận:

```text
Tên quyết định:
Phân khúc và công việc cần hoàn thành:
Vấn đề của cấu trúc hiện tại:
Bằng chứng đã có và giả định còn thiếu:

Lời hứa của từng gói:
Trục giá trị chính:
Giới hạn sử dụng và lý do chọn ngưỡng:
Tính năng phân biệt theo mức phức tạp:
Tiện ích mua thêm, nếu có:

Phạm vi quyền và quy tắc đếm:
Chính sách khi gần ngưỡng và vượt ngưỡng:
Nâng cấp, hạ cấp, hết dùng thử:
Ảnh hưởng với khách hàng hiện hữu:

Giả thuyết kiểm chứng:
Chỉ số chính và chỉ số bảo vệ:
Điều kiện dừng hoặc quay lại:
Người chịu trách nhiệm triển khai và theo dõi:
```

Giá trị của mẫu không nằm ở việc điền kín mọi ô, mà ở việc làm lộ ra chỗ cả nhóm đang hiểu khác nhau. Một quyết định chưa rõ cách đếm, cách thu phí hoặc cách xử lý khi khách hàng hạ cấp chưa sẵn sàng trở thành cam kết bán hàng.

## Lỗi thường gặp và cách sửa

| Lỗi | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|---|
| 1. Cắt gói thấp quá sâu | Cho nhập phản hồi nhưng không cho xem hoặc chia sẻ kết quả | Chia đều danh sách tính năng thay vì nhìn công việc; người dùng không hoàn thành được vòng giá trị tối thiểu để quyết định mua | Chặn trước khi thấy kết quả → cho hoàn thành nhập, phân loại và chia sẻ ở quy mô nhỏ; kiểm thử vòng đó bằng một nhiệm vụ đầu-cuối |
| 2. Đặt ngưỡng theo số tròn | Lấy 500 hay 5.000 trong ví dụ làm chuẩn cho mọi phân khúc | Chọn theo cảm tính hoặc chỉ dùng mức trung bình; có thể chặn nhóm chưa thấy giá trị và bỏ sót nhóm có chi phí rất cao | Chốt ngưỡng vì dễ nhớ → xem phân bố sử dụng theo phân khúc, mốc đạt kết quả và chi phí phục vụ, rồi ghi bằng chứng cho ngưỡng thử nghiệm |
| 3. Giấu tổng tiền sau nhiều đơn vị | Quảng cáo 590.000 đồng nhưng không báo phần chỗ và khối xử lý cần thêm | Tối ưu giá đầu trang; người mua không dự toán được và mất niềm tin khi thanh toán | Chỉ hiện giá cơ sở → hiện cấu hình, giá từng dòng, tổng kỳ đầu, tổng lặp lại và ngày khối mua thêm hết hạn trước khi xác nhận |
| 4. Chỉ tối ưu nút nâng cấp | Tuyên bố thành công vì lượt bấm tăng | Nhầm tương tác với kết quả; nút nổi bật không bảo đảm mua đúng gói hoặc dùng được quyền mới | Chỉ đo nhấp nút → nối các bước thanh toán xác nhận, cấp quyền, sử dụng giá trị mới và duy trì; theo dõi hoàn tiền, gián đoạn và phần đóng góp |
| 5. Dùng mất dữ liệu làm áp lực | Dọa xóa ngay dữ liệu khi hết thử hoặc hạ gói | Gộp quyền tạo mới với quyền dữ liệu lịch sử; có thể tăng mua ngắn hạn nhưng tăng rủi ro và phá hủy niềm tin | Xóa để ép nâng cấp → tách quyền tạo mới, chạy quy trình và đọc/xuất lịch sử; công bố ngày hiệu lực, giữ dữ liệu đúng cam kết và kiểm thử hạ cấp |
| 6. Không quản lý thay đổi gói | Hoặc giữ cấu trúc mãi dù nhu cầu đổi, hoặc sửa quyền tùy từng cuộc đàm phán | Không coi gói là giả thuyết có phiên bản; bảng giá, hợp đồng và quyền thực tế dễ mâu thuẫn | Sửa gói cũ trực tiếp → tạo phiên bản, chốt nhóm áp dụng, thông báo khách hiện hữu, ghi ngoại lệ có hạn và chuẩn bị cách quay lại nếu sai |

## Bài thực hành

Dùng bảng gói và chính sách giả định Phản Hồi trong bài. Mỗi bài là một trường hợp độc lập, không cộng gộp người hoặc phản hồi. Chưa xét thuế; bài 1–3 coi lựa chọn có hiệu lực từ đầu kỳ nên không cần phân bổ theo thời gian. Mỗi bài phải nộp đầu ra riêng.

1. **Chọn cấu hình cơ bản (trường hợp A).** Một nhóm cần 6 người biên tập, 4.000 phản hồi mới mỗi tháng, không cần phê duyệt nhiều bước. Đầu ra: ghi gói, số chỗ/khối mua thêm, tổng chi phí thường xuyên thấp nhất trong các lựa chọn được hỗ trợ và lý do loại gói cao hơn.
2. **So sánh đột biến sử dụng (trường hợp B).** Một nhóm cần 8 người biên tập, 7.000 phản hồi trong kỳ, không cần quản trị; vượt mức chỉ vì nhập lịch sử một lần và chưa dùng hạn mức trước khi nhập. Đầu ra: tính tổng Nhóm kèm tiện ích và Vận hành, chênh lệch giữa hai lựa chọn và một thông báo về thời hạn khối phản hồi phải hiện trước mua.
3. **Xử lý nhu cầu giao cắt (trường hợp C).** Một tổ chức có 4 người biên tập, 3.000 phản hồi mỗi tháng, cần phê duyệt nhiều bước nhưng cho rằng ít người thì phải chọn gói nhỏ. Đầu ra: đề xuất trong danh mục hiện có, giải thích hàng rào quyết định và ghi một giả thuyết nghiên cứu nếu nhiều khách hàng cùng gặp tình huống này; không tự tạo một gói chưa được phê duyệt.
4. **Kiểm thử chuyển gói giữa kỳ (trường hợp D).** Một khách hàng đã dùng 4.200 phản hồi trên Nhóm, chưa mua khối bổ sung, nâng lên Vận hành và nhận hai lần cùng một tín hiệu xác nhận mua. Đầu ra: tính phần đi kèm còn lại; liệt kê thông tin phải hiện trước thanh toán; viết hai tiêu chí Given–When–Then để ngăn đặt lại lượng dùng và cấp quyền trùng. Không tự tính số tiền giữa kỳ khi chưa có ngày giờ chuyển cụ thể.
5. **Thiết kế đề xuất và kiểm chứng.** Trong một bộ dữ liệu giả định riêng, 12/20 không gian được phỏng vấn có 4–5 biên tập viên, cần phê duyệt nhiều bước và đang dùng Nhóm; chưa có dữ liệu mua thật hoặc chi phí hỗ trợ cho tiện ích quản trị. Đầu ra: một đề xuất thay đổi duy nhất, bằng chứng còn thiếu, đối tượng thử, chỉ số chính có mẫu số, hai chỉ số bảo vệ và điều kiện dừng/quay lại. Không suy tỷ lệ 12/20 thành nhu cầu của toàn thị trường và không kết luận bảng gói tối ưu từ các ví dụ trong bài.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** Nhóm cộng 1 chỗ, không mua khối phản hồi: **590.000 + 90.000 = 680.000 đồng/tháng**. 4.000 nằm trong 5.000 lượt; Khám phá không hỗ trợ 6 biên tập viên và Vận hành đắt hơn dù năng lực quản trị chưa cần. Chọn theo công việc và tổng cấu hình, không chỉ nhãn gói.
2. **Bài 2:** Nhóm cần 3 chỗ và 2 khối: **590.000 + 3 × 90.000 + 2 × 60.000 = 980.000 đồng**. Vận hành là **1.490.000 đồng**, nhiều hơn **510.000 đồng**. Add-on phù hợp dữ liệu lịch sử một lần, không buộc tăng thuê bao dài hạn. Thông báo phải nêu: “2 khối chỉ dùng trong kỳ hiện tại, hết hiệu lực vào thời điểm kết thúc kỳ hiển thị; không tự mua lại kỳ sau.” Khi triển khai phải thay lời mô tả thời điểm bằng ngày giờ thật của tài khoản.
3. **Bài 3:** Trong danh mục hiện tại, chọn **Vận hành 1.490.000 đồng/tháng** vì chỉ gói này có phê duyệt nhiều bước; ít người không loại bỏ nhu cầu quản trị. Có thể nghiên cứu giả thuyết một tiện ích quản trị cho nhóm ít người sẽ giúp mua đúng nhu cầu. Chưa bán ngoại lệ ngay, vì cần kiểm chứng mức sẵn sàng trả, chi phí hỗ trợ và tác động lên gói cao.
4. **Bài 4:** Còn **20.000 − 4.200 = 15.800 phản hồi**, không phải 20.000 lượt mới. Trước thanh toán phải có tiền chênh lệch chính xác, ngày hiệu lực, kết thúc kỳ và quyền mới; số tiền không suy được chỉ từ giá tháng khi thiếu thời điểm nâng cấp. **Tiêu chí 1:** Given đã dùng 4.200 và giữ nguyên kỳ, When nâng cấp được xác nhận, Then tổng phần đi kèm là 20.000, đã dùng vẫn 4.200. **Tiêu chí 2:** Given giao dịch đã cấp quyền, When cùng mã xác nhận được gửi lần nữa, Then hợp đồng và hạn mức không tăng thêm. Hai tiêu chí tách lỗi đặt lại đồng hồ khỏi lỗi xử lý lặp.
5. **Bài 5:** Một phương án là thử **tiện ích phê duyệt nhiều bước trên Nhóm**, không đồng thời đổi giá cơ sở hoặc hạn mức. Cần bổ sung bằng chứng về tần suất công việc, mức sẵn sàng trả, hành vi sử dụng thật, chi phí hỗ trợ và khả năng khách đang ở Vận hành chuyển xuống. Đối tượng thử là không gian Nhóm có 4–5 biên tập viên và nhu cầu phê duyệt được xác nhận; nếu đủ điều kiện, phân nhóm theo không gian. Chỉ số chính: số không gian đủ điều kiện đã mua và hoàn tất một quy trình phê duyệt trong cửa sổ quan sát / toàn bộ không gian đủ điều kiện được phân vào mỗi nhánh. Theo dõi phần đóng góp trên mỗi không gian đủ điều kiện và tỷ lệ giữ thuê bao sau một kỳ đầy đủ làm hai chỉ số bảo vệ. Chốt trước mức cải thiện, độ giảm tối đa và thời gian quan sát dựa trên dữ liệu nền, chưa thể bịa ngưỡng số từ 20 cuộc phỏng vấn. Dừng ngay nếu thu sai hoặc mất dữ liệu; không mở rộng và quay lại khi chỉ số bảo vệ vi phạm ngưỡng đã chốt. Đề xuất này chỉ ra phân khúc và cơ chế cần kiểm chứng, không khẳng định tiện ích chắc chắn hiệu quả.

</details>

## Câu hỏi tự kiểm tra

1. Giá, đóng gói và quyền sử dụng khác nhau ở quyết định nào?
2. Vì sao chỗ theo quyền đã cấp khác với chỗ theo số người có hoạt động trong kỳ?
3. Khi nào mua thêm khối xử lý hợp lý hơn nâng toàn bộ gói, và khi nào nó chưa giải quyết nhu cầu?
4. Điều gì xảy ra nếu mỗi lần đổi gói đều đặt lượng đã dùng về không?
5. Vì sao cảnh báo mức dùng không thể thay thế kiểm tra hạn mức tại nơi xử lý nghiệp vụ?
6. Tại sao tỷ lệ nâng cấp tăng chưa đủ chứng minh bảng gói tốt hơn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Đóng gói xác định nhóm giá trị dành cho khách hàng nào; giá xác định cách tính và số tiền; quyền sử dụng xác định tài khoản thực sự được làm gì. Một bảng giá đẹp không thay được quy tắc quyền vì kỹ thuật vẫn cần phạm vi và điều kiện thực thi.
2. **Câu 2:** Theo quyền đã cấp, thành viên có quyền biên tập vẫn chiếm chỗ dù không hoạt động. Theo hoạt động, phải định nghĩa hành vi và cửa sổ đếm nên hóa đơn có thể khó dự báo hơn. Phản Hồi chọn quyền đã cấp để quản trị biết số chỗ trước khi mời người tham gia.
3. **Câu 3:** Khối xử lý phù hợp nhu cầu dung lượng tạm thời, tương đối độc lập với quản trị. Nó không mở quy trình phê duyệt, không tăng số chỗ và không xử lý được nhu cầu ngoài phạm vi gói; phải đối chiếu đủ các trục thay vì chỉ so số phản hồi.
4. **Câu 4:** Khách có thể đổi qua lại để nhận lại hạn mức nhiều lần trong cùng kỳ, làm tăng chi phí và sai báo cáo. Giữ lượng đã dùng, chỉ thay tổng quyền theo chính sách giúp bảo toàn đồng hồ đo và tính nhất quán.
5. **Câu 5:** Cảnh báo giúp dự báo nhưng có thể đến chậm hoặc không xuất hiện ở tích hợp và tác vụ nền. Kiểm tra nhất quán tại xử lý nghiệp vụ mới ngăn hai yêu cầu đồng thời vượt hạn mức; ẩn nút trên một màn hình không bảo vệ được các kênh khác.
6. **Câu 6:** Tỷ lệ có thể tăng do siết hạn mức hoặc chỉ quan sát người mua, trong khi người khác bị chặn và rời bỏ. Cần đo giá trị nhận được, phần đóng góp trên nhóm đủ điều kiện, duy trì, hoàn tiền và gián đoạn để biết lợi ích có bền vững không.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi gói có câu lời hứa nêu phân khúc, công việc và mức phức tạp; gói khởi đầu hoàn thành được một vòng giá trị cốt lõi.
- [ ] Bảng quyền ghi phạm vi áp dụng, đơn vị đếm, kỳ và múi giờ; quy tắc thử lại, trùng, nhập lỗi và xóa dữ liệu có kết quả kiểm thử.
- [ ] Cấu hình số chỗ phân biệt phần đã mua với quyền đã cấp; lời mời đồng thời khi chỉ còn một chỗ không cấp vượt và không tự mua thêm.
- [ ] Trang chọn gói và xác nhận hiển thị tổng từng kỳ, phần lặp lại, phần mua một lần, tiền chênh lệch và ngày hết hạn add-on.
- [ ] Trường hợp hết 100% hạn mức không thu phí vượt mức ngoài ý muốn, không báo nhập thành công giả và vẫn cho đọc/xuất dữ liệu cũ.
- [ ] Quyền thanh toán được kiểm tra; người không có quyền mua được hướng dẫn báo quản trị thay vì thấy thao tác như đã được phép mua.
- [ ] Giao dịch còn xử lý có trạng thái chờ; gửi lại cùng mã xác nhận không cấp chỗ hoặc hạn mức hai lần và có cách đối soát quyền cấp chậm.
- [ ] Nâng cấp giữa kỳ giữ lượng đã dùng và ngày kỳ theo chính sách; hạ cấp, hết thử và hủy thuê bao có quy tắc riêng, không xóa dữ liệu bất ngờ.
- [ ] Khách hiện hữu tra được phiên bản gói và ngày hiệu lực; ngoại lệ có người phê duyệt, phạm vi và ngày kết thúc.
- [ ] Kế hoạch ra mắt có giả thuyết, đối tượng, mẫu số chỉ số, cửa sổ quan sát, kiểm tra phần đóng góp và điều kiện dừng/quay lại đã thống nhất.

## Kết luận

Gói dịch vụ tốt tạo ra một lộ trình hợp lý: khách hàng đạt giá trị cốt lõi, mở rộng khi nhu cầu tăng và trả thêm cho giá trị bổ sung mà họ hiểu. Giới hạn cần dự báo được, đo được và thực thi nhất quán; nâng cấp cần giải thích lựa chọn thay vì chỉ tạo áp lực.

Đối với Product Manager, đầu ra quan trọng không phải bảng so sánh đẹp nhất. Đó là một hệ thống lựa chọn có căn cứ: đúng phân khúc, rõ quyền, kiểm soát chi phí, bảo vệ trải nghiệm và có dữ liệu để tiếp tục điều chỉnh hướng phát triển sản phẩm.

## Tài liệu tham khảo

Các tài liệu chính thức dưới đây giúp đối chiếu khả năng vận hành. Không sao chép mặc định kỹ thuật thành chính sách thương mại; bảng gói và con số Phản Hồi trong bài vẫn là giả định học tập.

1. [Stripe Billing: Entitlements](https://docs.stripe.com/billing/entitlements) — Tra cách ánh xạ tính năng với sản phẩm và đồng bộ quyền đang có khi thuê bao thay đổi; dùng để phân biệt nhãn gói tiếp thị với quyền được thực thi.
2. [Stripe Billing: Monitor usage with alerts](https://docs.stripe.com/billing/subscriptions/usage-based/monitor) — Tra cảnh báo theo ngưỡng sử dụng và các giới hạn đánh giá cảnh báo; đối chiếu mục 6, không coi cảnh báo là hàng rào cứng chống vượt mức.
3. [Stripe Billing: Prorations](https://docs.stripe.com/billing/subscriptions/prorations) — Tra phân bổ tiền khi thay đổi thuê bao và xem trước tiền chênh lệch; đối chiếu mục 8 để tách thời điểm đổi quyền, kỳ sử dụng và tiền thực trả.
