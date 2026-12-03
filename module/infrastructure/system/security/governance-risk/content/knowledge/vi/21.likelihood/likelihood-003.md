# Khả năng khai thác

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích khả năng khai thác và phân biệt nó với khả năng xảy ra của sự kiện rủi ro, mức độ nghiêm trọng và tác động.
- Phân tích điều kiện kỹ thuật, mức độ phơi nhiễm, năng lực và cơ hội của tác nhân đe dọa để đánh giá khả năng khai thác.
- Sử dụng bằng chứng về lỗ hổng, mã khai thác, cấu hình và biện pháp kiểm soát khi đánh giá.
- Xác định mức đánh giá có căn cứ, ghi nhận độ tin cậy và các giả định còn thiếu.
- Cập nhật đánh giá khi bối cảnh kỹ thuật hoặc thông tin về mối đe dọa thay đổi.

## 1. Khả năng khai thác trong đánh giá rủi ro

Trong quản trị rủi ro an toàn thông tin, một lỗ hổng chỉ trở thành rủi ro thực tế khi có một kịch bản trong đó tác nhân hoặc sự kiện có thể tận dụng điểm yếu để gây ảnh hưởng đến tài sản, dịch vụ hay mục tiêu nghiệp vụ. **Khả năng khai thác** mô tả mức độ dễ hay khó để tận dụng một lỗ hổng hoặc điểm yếu trong điều kiện cụ thể.

Khả năng khai thác phụ thuộc vào nhiều yếu tố: hệ thống có thể bị tiếp cận từ đâu, lỗ hổng có tồn tại trong phiên bản đang dùng hay không, điều kiện kỹ thuật để khai thác, quyền cần có, mức độ tương tác của người dùng, công cụ khai thác sẵn có và các biện pháp kiểm soát đang hoạt động. Một lỗ hổng có thể dễ khai thác trong môi trường thử nghiệm nhưng khó khai thác trong hệ thống sản xuất đã được phân đoạn và hạn chế truy cập.

Khả năng khai thác là một đầu vào quan trọng khi ước lượng khả năng xảy ra của kịch bản rủi ro. Tuy nhiên, hai khái niệm không hoàn toàn giống nhau. Khả năng khai thác xem xét tính khả thi về kỹ thuật và điều kiện tiếp cận; khả năng xảy ra còn phải xét đến việc có tác nhân đủ năng lực, động cơ và cơ hội thực hiện hay không, cũng như hiệu lực của các kiểm soát và bối cảnh hoạt động.

Ví dụ, một dịch vụ quản trị đang mở ra Internet và có lỗ hổng đã được công bố kèm mã khai thác tự động có thể có khả năng khai thác cao. Nếu dịch vụ không chứa dữ liệu quan trọng, tác động có thể thấp. Ngược lại, một lỗ hổng khó khai thác trên hệ thống xử lý giao dịch trọng yếu vẫn có thể cần ưu tiên nếu tác nhân có mục tiêu rõ ràng và hậu quả tiềm tàng rất lớn.

## 2. Phân biệt các khái niệm liên quan

| Khái niệm | Ý nghĩa | Vai trò trong đánh giá |
|---|---|---|
| Lỗ hổng (vulnerability) | Điểm yếu trong phần mềm, phần cứng, cấu hình, quy trình hoặc con người có thể bị tận dụng | Mô tả điều kiện tạo cơ hội cho sự kiện bất lợi |
| Khả năng khai thác (exploitability) | Mức độ dễ hay khó để tận dụng lỗ hổng trong một bối cảnh cụ thể | Đánh giá tính khả thi kỹ thuật và các điều kiện cần thiết |
| Mối đe dọa (threat) | Tác nhân hoặc sự kiện có khả năng gây tác động bất lợi | Xác định ai hoặc điều gì có thể kích hoạt kịch bản |
| Khả năng xảy ra (likelihood) | Mức độ có thể xảy ra của toàn bộ kịch bản trong kỳ đánh giá | Kết hợp khả năng khai thác với tác nhân, cơ hội, kiểm soát và bối cảnh |
| Mức độ nghiêm trọng của lỗ hổng | Đánh giá mức độ nghiêm trọng kỹ thuật theo một phương pháp hoặc hệ thống chấm điểm | Hỗ trợ ưu tiên xử lý lỗ hổng, nhưng không tự quyết định khả năng xảy ra của rủi ro |
| Tác động (impact) | Hậu quả đối với tính bảo mật, toàn vẹn, sẵn sàng và mục tiêu nghiệp vụ | Đánh giá mức thiệt hại nếu kịch bản xảy ra |

Không nên dùng điểm nghiêm trọng của lỗ hổng để thay thế đánh giá khả năng xảy ra. Một lỗ hổng có điểm kỹ thuật cao có thể khó khai thác trong môi trường cụ thể; một lỗ hổng có điểm thấp hơn vẫn có thể bị khai thác thường xuyên nếu dịch vụ phơi nhiễm rộng và có công cụ tự động. Tương tự, khả năng khai thác cao không đồng nghĩa tác động cao. Hai trục cần được đánh giá riêng rồi kết hợp theo phương pháp quản trị rủi ro của tổ chức.

## 3. Những yếu tố quyết định khả năng khai thác

### 3.1. Mức độ phơi nhiễm và khả năng tiếp cận

Tác nhân có thể tiếp cận thành phần dễ đến đâu là yếu tố quan trọng. Cần xác định dịch vụ có được công khai trên Internet, chỉ truy cập được từ mạng nội bộ, yêu cầu kết nối VPN, nằm trong vùng mạng hạn chế hay chỉ tồn tại trong môi trường thử nghiệm.

Các câu hỏi cần xem xét:

- Thành phần có địa chỉ hoặc giao diện truy cập công khai không?
- Tác nhân cần ở gần thiết bị, trong cùng mạng hay có thể khai thác từ xa?
- Có yêu cầu xác thực trước khi tiếp cận chức năng bị lỗi không?
- Tường lửa, cổng truy cập, phân đoạn mạng hoặc danh sách cho phép có giới hạn được đường tiếp cận không?
- Có hệ thống hoặc tài khoản khác có thể tạo đường đi gián tiếp đến thành phần này không?

Không chỉ kiểm tra sơ đồ mạng trên tài liệu. Cần đối chiếu cấu hình thực tế, luật tường lửa, cổng đang mở, đường truy cập từ xa, kết quả quét và các kết nối phụ thuộc. Một hệ thống được mô tả là nội bộ vẫn có thể bị tiếp cận qua VPN, máy chủ trung gian, tài khoản nhà cung cấp hoặc thiết bị đầu cuối đã bị xâm nhập.

### 3.2. Điều kiện kỹ thuật và độ phức tạp

Một số lỗ hổng có thể bị khai thác bằng một yêu cầu mạng đơn giản; một số khác đòi hỏi nhiều bước, điều kiện hiếm, quyền cao hoặc thao tác chính xác. Cần xác định:

- Kẻ tấn công có cần quyền truy cập hoặc xác thực trước không?
- Có cần người dùng mở tệp, nhấp liên kết hoặc thực hiện thao tác cụ thể không?
- Khai thác có phụ thuộc vào cấu hình đặc biệt, trạng thái hệ thống hoặc phiên bản cụ thể không?
- Có cần kết hợp nhiều lỗ hổng hoặc vượt qua nhiều lớp kiểm soát không?
- Khả năng khai thác có ổn định trên môi trường và phiên bản đang vận hành không?

Độ phức tạp kỹ thuật cao có thể làm giảm khả năng khai thác, nhưng không nên mặc định nó loại bỏ rủi ro. Tác nhân có năng lực cao, có thời gian chuẩn bị hoặc có quyền truy cập ban đầu có thể đáp ứng những điều kiện khó hơn.

### 3.3. Mức độ sẵn có và trưởng thành của mã khai thác

Thông tin về mã khai thác ảnh hưởng đến mức độ dễ dàng mà nhiều tác nhân có thể tận dụng lỗ hổng. Có thể xem xét các trạng thái:

| Trạng thái bằng chứng | Ý nghĩa tham khảo |
|---|---|
| Chưa có bằng chứng khai thác | Chưa tìm thấy mã khai thác hoặc hoạt động khai thác được xác nhận; vẫn cần xem xét điều kiện kỹ thuật và thông tin mới |
| Có mô tả kỹ thuật hoặc thử nghiệm khái niệm | Có thông tin cho thấy lỗ hổng có thể khai thác, nhưng cần kiến thức hoặc điều kiện cụ thể để tái hiện |
| Có mã khai thác công khai | Mã hoặc hướng dẫn đã được công bố; cần kiểm tra độ tin cậy, phạm vi phiên bản và khả năng sử dụng thực tế |
| Có công cụ khai thác ổn định hoặc tích hợp tự động | Việc khai thác có thể được lặp lại với ít công sức hơn, làm tăng mức độ phơi nhiễm |
| Có hoạt động khai thác thực tế được xác nhận | Có bằng chứng về việc lỗ hổng đang bị khai thác trong môi trường thực tế hoặc nhắm đến nhóm mục tiêu liên quan |

Không phải mọi mã khai thác công khai đều hoạt động trên hệ thống đang đánh giá. Cần kiểm tra phiên bản, cấu hình, điều kiện tiền đề và độ tin cậy của nguồn. Ngược lại, chưa thấy mã công khai không chứng minh không có khả năng khai thác: tác nhân có thể sử dụng công cụ riêng hoặc kỹ thuật chưa được công bố.

### 3.4. Năng lực, động cơ và cơ hội của tác nhân

Khả năng khai thác kỹ thuật chỉ có ý nghĩa trong bối cảnh tác nhân có thể và muốn thực hiện hành động. Cần xác định nhóm tác nhân phù hợp với tài sản và mục tiêu, chẳng hạn tội phạm mạng tìm kiếm lợi ích tài chính, đối thủ cạnh tranh, nhóm có chủ đích, người nội bộ hoặc người dùng vô tình gây ra sự kiện.

Đánh giá các yếu tố:

- Năng lực và công cụ mà nhóm tác nhân có thể sử dụng.
- Động cơ tài chính, chính trị, cạnh tranh, phá hoại hoặc tò mò.
- Mức độ quan tâm của tác nhân đối với tổ chức, ngành hoặc loại dữ liệu.
- Thời gian, nguồn lực và khả năng duy trì hoạt động.
- Cơ hội tiếp cận thông qua Internet, đối tác, nhà cung cấp hoặc người dùng nội bộ.

Không nên suy luận động cơ chỉ từ danh tính hoặc quốc gia của tác nhân. Hãy dựa trên thông tin tình báo, sự kiện đã quan sát, mô hình tấn công phù hợp và bối cảnh của tổ chức. Nếu không có bằng chứng cụ thể, ghi rõ đây là giả định đánh giá.

### 3.5. Hiệu lực của biện pháp kiểm soát

Kiểm soát có thể làm giảm cơ hội tiếp cận, tăng độ khó, phát hiện hành vi hoặc hạn chế khả năng thành công của khai thác. Ví dụ:

- Vá lỗi hoặc nâng cấp lên phiên bản không còn lỗ hổng.
- Tắt chức năng, cổng hoặc dịch vụ không cần thiết.
- Giới hạn truy cập theo mạng, thiết bị, danh tính hoặc vị trí.
- Áp dụng xác thực mạnh và quyền tối thiểu.
- Phân đoạn mạng, cô lập vùng chứa thành phần dễ bị tổn thương.
- Dùng cơ chế bảo vệ ứng dụng, lọc lưu lượng hoặc cấu hình gia cố.
- Giám sát, phát hiện và phản ứng kịp thời với hành vi khai thác.

Phải đánh giá hiệu lực thực tế của kiểm soát. Có quy trình vá lỗi không có nghĩa bản vá đã được triển khai; có tường lửa không có nghĩa đường truy cập bị chặn; có giám sát không có nghĩa cảnh báo được xem xét đúng hạn. Khi thiếu bằng chứng vận hành, cần ghi nhận sự bất định và không tự động giảm mức đánh giá.

### 3.6. Khả năng phát hiện và ứng phó

Phát hiện và ứng phó thường ảnh hưởng đến thời gian tồn tại, phạm vi và hậu quả của sự kiện. Chúng có thể làm giảm khả năng một lần khai thác thành công dẫn đến tổn thất kéo dài, nhưng không nhất thiết ngăn được bước khai thác ban đầu.

Ví dụ, hệ thống giám sát có thể phát hiện hành vi bất thường và cô lập máy chủ nhanh chóng. Điều đó có thể giảm tác động hoặc thời gian phơi nhiễm. Khi đánh giá khả năng khai thác, cần tách riêng biện pháp ngăn chặn trước sự kiện với năng lực phát hiện và hạn chế hậu quả sau khi sự kiện bắt đầu.

## 4. Sử dụng thông tin kỹ thuật một cách phù hợp

### 4.1. Các thuộc tính thường được xem xét

Khi đánh giá lỗ hổng phần mềm hoặc dịch vụ, một số thuộc tính kỹ thuật giúp làm rõ khả năng khai thác:

| Thuộc tính | Câu hỏi đánh giá |
|---|---|
| Véc-tơ tấn công | Tác nhân có thể khai thác từ xa qua mạng, qua mạng lân cận hay cần truy cập cục bộ? |
| Độ phức tạp tấn công | Khai thác có cần điều kiện khó, trạng thái đặc biệt hoặc thao tác tinh vi không? |
| Quyền cần có | Tác nhân cần quyền nào trước khi khai thác? |
| Tương tác người dùng | Có cần người dùng thực hiện thao tác để kích hoạt lỗ hổng không? |
| Phạm vi thành phần | Khai thác có ảnh hưởng vượt khỏi thành phần dễ bị tổn thương hoặc ranh giới bảo mật không? |
| Phiên bản và cấu hình | Hệ thống đang chạy có đúng phiên bản và điều kiện bị ảnh hưởng không? |

Các thuộc tính tương tự được dùng trong phương pháp chấm điểm lỗ hổng như CVSS. Điểm hoặc chỉ số khai thác kỹ thuật có thể giúp sàng lọc, nhưng không thay thế đánh giá bối cảnh thực tế. CVSS không phải xác suất một hệ thống cụ thể sẽ bị tấn công. Cần kết hợp thông tin về mức độ phơi nhiễm, tác nhân, kiểm soát và giá trị tài sản.

### 4.2. Nguồn bằng chứng

Nguồn thông tin có thể gồm:

- Kết quả quét lỗ hổng và kiểm kê phiên bản phần mềm.
- Thông báo bảo mật của nhà cung cấp và cơ sở dữ liệu lỗ hổng được tổ chức tin cậy.
- Báo cáo kiểm thử xâm nhập, kiểm tra cấu hình và đánh giá kiến trúc.
- Nhật ký truy cập, cảnh báo bảo mật, sự kiện phát hiện và báo cáo sự cố.
- Thông tin tình báo về mối đe dọa, hoạt động khai thác và nhóm tác nhân.
- Hồ sơ thay đổi, bằng chứng vá lỗi, cấu hình tường lửa và kết quả kiểm thử kiểm soát.
- Thông tin từ đơn vị vận hành, chủ sở hữu tài sản và nhà cung cấp.

Mỗi bằng chứng cần có nguồn, thời điểm, phạm vi và mức độ tin cậy. Thông tin về lỗ hổng có thể thay đổi nhanh; cần kiểm tra ngày công bố, ngày cập nhật và phiên bản bị ảnh hưởng. Không dùng một bài đăng chưa xác minh làm căn cứ duy nhất để kết luận lỗ hổng đang bị khai thác rộng rãi.

### 4.3. Chỉ số dự báo khai thác

Một số nguồn cung cấp chỉ số dự báo khả năng khai thác trong thực tế, ví dụ EPSS. Chỉ số loại này ước lượng xác suất hoặc xu hướng khai thác dựa trên dữ liệu và mô hình của nguồn cung cấp trong một kỳ xác định. Chúng hữu ích để ưu tiên rà soát số lượng lớn lỗ hổng, nhưng không phải xác suất chính xác cho một tài sản cụ thể trong tổ chức.

Khi sử dụng chỉ số dự báo, cần ghi rõ ngày lấy dữ liệu, phiên bản hoặc kỳ dự báo, phạm vi và giới hạn của mô hình. Đối chiếu với việc tài sản có bị ảnh hưởng hay không, mức độ phơi nhiễm, giá trị nghiệp vụ và kiểm soát đang hoạt động. Không lấy chỉ số dự báo làm quyết định tự động mà không xem xét bối cảnh.

## 5. Thang đánh giá khả năng khai thác

Tổ chức có thể xây dựng thang định tính từ ba đến năm mức. Ví dụ dưới đây dùng năm mức để hỗ trợ trao đổi nhất quán. Đây là thang minh họa, cần được điều chỉnh theo môi trường, ngành và phương pháp đánh giá đã phê duyệt.

| Mức | Tên mức | Đặc điểm tham khảo |
|---:|---|---|
| 1 | Rất khó | Chưa có đường tiếp cận khả thi; lỗ hổng không hiện diện trong cấu hình đang dùng hoặc cần nhiều điều kiện đặc biệt chưa được đáp ứng |
| 2 | Khó | Có thể khai thác về lý thuyết nhưng cần quyền hoặc điều kiện hạn chế; chưa có công cụ đáng tin cậy và kiểm soát hiện tại làm giảm đáng kể cơ hội |
| 3 | Trung bình | Có đường tiếp cận và điều kiện khai thác tương đối khả thi; cần một số thao tác hoặc năng lực chuyên môn; mức độ hiệu lực của kiểm soát còn phụ thuộc bối cảnh |
| 4 | Dễ | Lỗ hổng hiện diện trong thành phần có thể tiếp cận; điều kiện khai thác phổ biến, có mã hoặc công cụ đáng tin cậy, kiểm soát ngăn chặn chưa đủ mạnh |
| 5 | Rất dễ | Có khai thác tự động hoặc hoạt động thực tế được xác nhận; thành phần phơi nhiễm rộng và có ít rào cản kỹ thuật đáng kể |

Thang này mô tả tính khả thi khai thác trong bối cảnh đã xác định. Khi chuyển thành mức khả năng xảy ra của kịch bản, cần xem xét thêm tác nhân, động cơ, cơ hội và các điều kiện khác. Nếu tổ chức dùng một thang khả năng xảy ra tổng thể, có thể dùng khả năng khai thác làm một tiêu chí đầu vào và ghi rõ cách tổng hợp.

Không nên cộng cơ học điểm của các yếu tố thành một con số nếu chưa có phương pháp đã được kiểm chứng. Một yếu tố có thể mang tính quyết định: nếu phiên bản đang vận hành không bị ảnh hưởng thì khả năng khai thác lỗ hổng đó trên tài sản gần như không có; nếu dịch vụ phơi nhiễm trực tiếp và có mã khai thác đang hoạt động thì mức độ cần chú ý tăng mạnh. Hãy dùng tiêu chí và quy tắc đã thống nhất, đồng thời ghi lại lý do chọn mức cuối cùng.

## 6. Quy trình đánh giá khả năng khai thác

### Bước 1: Xác định tài sản và kịch bản

Ghi rõ tài sản, chủ sở hữu, chức năng, môi trường, dữ liệu và dịch vụ phụ thuộc. Mô tả kịch bản theo cấu trúc nguyên nhân, sự kiện và hậu quả. Tránh chỉ ghi tên mã lỗ hổng hoặc tiêu đề cảnh báo mà không xác định tài sản và đường khai thác.

Ví dụ: “Do máy chủ cổng truy cập từ xa đang dùng phiên bản có lỗ hổng xác thực, tác nhân bên ngoài có thể gửi yêu cầu được tạo đặc biệt để chiếm quyền trên máy chủ, sau đó truy cập mạng nội bộ và dữ liệu vận hành.”

### Bước 2: Xác nhận lỗ hổng có áp dụng

Kiểm tra phiên bản, cấu hình, thành phần phụ thuộc và điều kiện bị ảnh hưởng. Xác định lỗ hổng có tồn tại trên tài sản đang đánh giá hay chỉ xuất hiện trong một phiên bản khác. Xem xét bản vá, cấu hình giảm thiểu hoặc thay đổi kiến trúc đã được triển khai.

Nếu không thể xác nhận phiên bản hoặc cấu hình, ghi nhận đây là khoảng trống thông tin. Có thể cần kiểm kê bổ sung hoặc kiểm tra kỹ thuật có kiểm soát. Không giả định mọi tài sản cùng tên sản phẩm đều chịu ảnh hưởng giống nhau.

### Bước 3: Xác định đường tiếp cận và điều kiện khai thác

Mô tả vị trí của tác nhân, điểm vào, quyền cần có, tương tác người dùng và các điều kiện kỹ thuật. Xác định liệu tác nhân có thể tiếp cận trực tiếp hay cần xâm nhập một thành phần trung gian trước. Đánh giá cả đường đi thực tế qua tài khoản nhà cung cấp, VPN, máy trạm hoặc kết nối giữa các vùng mạng.

### Bước 4: Đánh giá bằng chứng về mã khai thác và tác nhân

Kiểm tra thông tin về mã khai thác, công cụ tự động, hoạt động khai thác thực tế và mức độ quan tâm của tác nhân đối với tổ chức hoặc ngành. Xác định nguồn nào đáng tin cậy, thông tin còn mới hay đã lỗi thời, và bằng chứng có áp dụng cho phiên bản đang vận hành hay không.

### Bước 5: Đánh giá kiểm soát và điều kiện bù trừ

Xác minh bản vá, cấu hình gia cố, giới hạn truy cập, phân đoạn mạng, xác thực, bảo vệ ứng dụng và giám sát. Kiểm tra bằng chứng vận hành, phạm vi bao phủ và các ngoại lệ. Một kiểm soát bù trừ chỉ được tính khi nó thực sự giảm khả năng tiếp cận hoặc khai thác trong kịch bản cụ thể.

### Bước 6: Chọn mức và giải thích

Đối chiếu kết quả với thang đánh giá đã phê duyệt. Ghi rõ yếu tố làm tăng hoặc giảm khả năng khai thác, mức độ tin cậy và dữ liệu chưa có. Nếu đánh giá nhiều chuyên gia, yêu cầu họ nêu căn cứ khi có mức khác nhau.

### Bước 7: Liên kết với đánh giá khả năng xảy ra và xử lý

Kết hợp mức khai thác với thông tin về tác nhân, cơ hội, động cơ và bối cảnh để ước lượng khả năng xảy ra của kịch bản trong kỳ đánh giá. Sau đó đánh giá tác động riêng, đối chiếu khẩu vị và quyết định ưu tiên xử lý. Ghi rõ biện pháp, chủ sở hữu, thời hạn và điều kiện đánh giá lại.

## 7. Ví dụ thực hành: lỗ hổng trên cổng truy cập từ xa

Một tổ chức vận hành thiết bị cổng truy cập từ xa cho nhân viên và nhà cung cấp. Công cụ quét phát hiện phiên bản đang dùng có lỗ hổng cho phép tác nhân chưa xác thực thực hiện hành động từ xa trong một số điều kiện cấu hình. Nhà cung cấp đã công bố bản vá; mã khai thác đáng tin cậy đã xuất hiện công khai. Thiết bị được công khai trên Internet và có kết nối đến một số vùng mạng nội bộ.

**Thông tin thu thập được:**

- Phiên bản thực tế nằm trong phạm vi bị ảnh hưởng.
- Thiết bị có giao diện quản trị và dịch vụ truy cập từ xa công khai.
- Không cần tài khoản hợp lệ cho đường khai thác được mô tả.
- Có mã khai thác công khai, nhưng cần xác minh khả năng hoạt động với cấu hình cụ thể.
- Bản vá chưa được triển khai do đơn vị đang chờ cửa sổ bảo trì.
- Có giám sát nhật ký, nhưng cảnh báo khai thác chưa được kiểm thử và xác nhận hoạt động.

**Đánh giá khả năng khai thác:** mức 4 - Dễ là lựa chọn có căn cứ ban đầu vì phiên bản bị ảnh hưởng, đường tiếp cận công khai và mã khai thác đã có. Nếu kiểm thử an toàn xác nhận công cụ hoạt động ổn định với cấu hình hiện tại hoặc có bằng chứng khai thác thực tế nhắm vào hệ thống tương tự, có thể xem xét mức 5. Nếu xác minh được dịch vụ bị chặn khỏi Internet bằng kiểm soát đang vận hành và chỉ một nhóm quản trị hạn chế mới có thể tiếp cận, mức đánh giá có thể giảm, tùy các đường truy cập gián tiếp.

**Đánh giá khả năng xảy ra:** cần xem xét thêm mức độ hoạt động của tác nhân, mức độ phổ biến của thiết bị, thời gian từ khi công bố đến khi vá, dữ liệu tình báo và các hệ thống tương tự đã bị tấn công. Không thể kết luận xác suất chính xác chỉ từ mã khai thác công khai.

**Đánh giá tác động:** vì thiết bị kết nối với mạng nội bộ, cần đánh giá khả năng chiếm quyền, di chuyển ngang, truy cập dữ liệu và gián đoạn dịch vụ. Tác động phụ thuộc vào quyền kết nối thực tế, phân đoạn mạng và tài sản phía sau.

**Hành động ưu tiên:** xác minh phạm vi thiết bị bị ảnh hưởng; áp dụng biện pháp giảm thiểu tạm thời đã được phê duyệt; giới hạn nguồn truy cập, tắt chức năng không cần thiết nếu phù hợp; tăng giám sát; lập kế hoạch vá khẩn cấp; kiểm tra dấu hiệu xâm nhập và rà soát các kết nối liên quan. Sau khi vá, cần xác minh phiên bản, kiểm tra cấu hình và theo dõi để đánh giá lại rủi ro còn lại.

Ví dụ này cho thấy việc có mã khai thác là tín hiệu quan trọng, nhưng kết luận vẫn phải dựa trên việc lỗ hổng có áp dụng, đường tiếp cận có tồn tại và kiểm soát có hiệu lực trong môi trường cụ thể.

## 8. Ghi nhận độ tin cậy và bất định

Một đánh giá có thể có mức khai thác cao nhưng độ tin cậy thấp nếu chưa xác minh phiên bản, hoặc mức trung bình với độ tin cậy cao nhờ kết quả kiểm thử và cấu hình đã được xác nhận. Hai thông tin này cần được ghi riêng.

Có thể dùng ba mức tin cậy tham khảo:

| Mức tin cậy | Đặc điểm |
|---|---|
| Cao | Có bằng chứng trực tiếp, cập nhật và phù hợp với tài sản; phiên bản, cấu hình và kiểm soát đã được xác minh |
| Trung bình | Có một số bằng chứng phù hợp nhưng còn giả định hoặc thiếu xác nhận ở một vài điều kiện quan trọng |
| Thấp | Dựa nhiều vào suy luận, thông tin cũ hoặc nguồn chưa xác minh; thiếu dữ liệu về tài sản, đường tiếp cận hay kiểm soát |

Khi độ tin cậy thấp, cần ghi rõ việc cần xác minh, người phụ trách và thời hạn. Với tài sản trọng yếu hoặc kịch bản có hậu quả nghiêm trọng, có thể áp dụng biện pháp tạm thời trong khi thu thập bằng chứng. Không nên tự động giảm mức rủi ro vì thiếu dữ liệu.

## 9. Theo dõi và cập nhật đánh giá

Khả năng khai thác có thể thay đổi nhanh khi xuất hiện mã khai thác mới, công cụ tự động, cảnh báo của nhà cung cấp hoặc hoạt động tấn công được xác nhận. Đánh giá cần được xem xét lại khi:

- Phát hiện lỗ hổng mới hoặc có thay đổi về mức độ nghiêm trọng và điều kiện khai thác.
- Mã khai thác được công bố, tích hợp vào công cụ phổ biến hoặc có bằng chứng khai thác thực tế.
- Tài sản được đưa ra Internet, thay đổi kết nối hoặc mở rộng phạm vi truy cập.
- Phiên bản phần mềm, cấu hình, bản vá hoặc biện pháp kiểm soát thay đổi.
- Có sự cố, cảnh báo, dấu hiệu xâm nhập hoặc thông tin tình báo mới.
- Nhà cung cấp thay đổi trạng thái hỗ trợ, phát hành bản vá hoặc công bố biện pháp giảm thiểu.

Đơn vị có thể theo dõi các chỉ số như số tài sản phơi nhiễm có lỗ hổng đang bị khai thác, thời gian trung bình từ khi nhận cảnh báo đến khi xác minh, tỷ lệ tài sản trọng yếu được vá trong thời hạn, số ngoại lệ vá lỗi quá hạn và số đường truy cập từ xa chưa được rà soát. Chỉ số cần có định nghĩa, nguồn dữ liệu, chủ sở hữu và tần suất báo cáo.

Không nên chỉ dựa vào lịch quét định kỳ nếu mối đe dọa thay đổi nhanh. Các cảnh báo nghiêm trọng và thông tin khai thác đang diễn ra cần có cơ chế tiếp nhận, xác minh và chuyển cấp kịp thời.

## 10. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu rủi ro | Xác nhận kịch bản, mức đánh giá, kế hoạch xử lý và đề xuất chấp nhận rủi ro theo thẩm quyền |
| Chủ sở hữu tài sản | Cung cấp bối cảnh nghiệp vụ, mức độ trọng yếu, phạm vi sử dụng và tác động |
| Nhóm an toàn thông tin/quản lý lỗ hổng | Theo dõi thông tin lỗ hổng, hỗ trợ phân tích khả năng khai thác, hướng dẫn tiêu chí và tổng hợp mức ưu tiên |
| Nhóm kỹ thuật/vận hành | Xác minh phiên bản, cấu hình, đường truy cập, bản vá và hiệu lực kiểm soát; thực hiện biện pháp được phê duyệt |
| Nhóm giám sát và ứng phó sự cố | Cung cấp bằng chứng phát hiện, dấu hiệu khai thác, thời gian phản ứng và kết quả điều tra |
| Lãnh đạo có thẩm quyền | Phê duyệt kế hoạch, nguồn lực, ngoại lệ và quyết định chấp nhận rủi ro theo giới hạn được giao |
| Kiểm toán nội bộ | Đánh giá độc lập về quy trình, bằng chứng và việc tuân thủ yêu cầu quản trị |

Một nhóm kỹ thuật có thể xác nhận lỗ hổng và điều kiện khai thác, nhưng chủ sở hữu rủi ro vẫn cần chịu trách nhiệm về quyết định xử lý trong phạm vi được giao. Nhóm an toàn thông tin hỗ trợ phương pháp và thách thức giả định; quyền chấp nhận rủi ro phải theo cơ chế phê duyệt của tổ chức.

## 11. Hồ sơ đánh giá cần lưu

Để kết quả có thể được kiểm tra và cập nhật, hồ sơ nên ghi:

| Trường | Nội dung |
|---|---|
| Mã và tên tài sản | Định danh tài sản, hệ thống, dịch vụ và môi trường |
| Kịch bản rủi ro | Nguyên nhân, sự kiện khai thác và hậu quả dự kiến |
| Lỗ hổng/điểm yếu | Mã định danh, phiên bản, cấu hình và thành phần bị ảnh hưởng |
| Đường tiếp cận | Internet, mạng nội bộ, tài khoản, thiết bị trung gian hoặc tương tác người dùng |
| Bằng chứng khai thác | Trạng thái mã khai thác, nguồn, ngày cập nhật và mức tin cậy |
| Tác nhân và cơ hội | Nhóm tác nhân phù hợp, năng lực, động cơ và thông tin hỗ trợ |
| Kiểm soát hiện có | Bản vá, phân đoạn, xác thực, giám sát và bằng chứng hiệu lực |
| Mức khả năng khai thác | Điểm, tiêu chí và giải thích |
| Khả năng xảy ra tổng thể | Mức đánh giá trong kỳ và cách kết hợp các yếu tố |
| Độ tin cậy và giả định | Dữ liệu thiếu, giả định và việc cần xác minh |
| Quyết định và hành động | Chủ sở hữu, người phê duyệt, biện pháp, thời hạn và ngày rà soát |

Tham chiếu đến báo cáo quét, hồ sơ cấu hình, thông báo nhà cung cấp, kết quả kiểm thử và nhật ký liên quan. Bảo vệ hồ sơ theo mức độ nhạy cảm vì thông tin chi tiết về lỗ hổng và đường tiếp cận có thể hỗ trợ người không có thẩm quyền khai thác hệ thống.

## 12. Những sai lầm thường gặp

- **Đồng nhất điểm nghiêm trọng với khả năng khai thác:** không xem xét phiên bản, cấu hình và đường tiếp cận thực tế.
- **Đồng nhất khả năng khai thác với khả năng xảy ra:** bỏ qua động cơ, năng lực, cơ hội và bối cảnh của tác nhân.
- **Cho rằng chưa có mã khai thác nghĩa là an toàn:** bỏ qua khả năng có công cụ riêng hoặc kỹ thuật chưa công bố.
- **Cho rằng mã khai thác công khai chắc chắn hoạt động:** không kiểm tra phiên bản, điều kiện tiền đề và độ tin cậy của mã.
- **Tính kiểm soát trên giấy là kiểm soát hiệu lực:** giảm mức đánh giá mà không có bằng chứng vận hành.
- **Bỏ qua đường truy cập gián tiếp:** chỉ xem xét Internet mà quên VPN, tài khoản nhà cung cấp, máy trạm hoặc kết nối nội bộ.
- **Dùng một điểm dự báo làm kết luận:** không xem xét phạm vi và giới hạn của mô hình hoặc nguồn dữ liệu.
- **Không ghi nhận độ tin cậy:** khiến người đọc không biết kết luận dựa trên bằng chứng trực tiếp hay giả định.
- **Không cập nhật khi có thông tin mới:** tiếp tục dùng đánh giá cũ dù mã khai thác, cấu hình hoặc mối đe dọa đã thay đổi.
- **Chia sẻ quá rộng hồ sơ kỹ thuật nhạy cảm:** làm lộ chi tiết về điểm yếu và đường tiếp cận cho người không cần biết.

## 13. Bài tập tự kiểm tra

**Tình huống:** Một ứng dụng quản lý đơn hàng chạy trên máy chủ nội bộ. Công cụ quét phát hiện thư viện web có lỗ hổng đã được công bố. Nhà cung cấp cho biết lỗ hổng ảnh hưởng đến một số phiên bản; mã khai thác thử nghiệm xuất hiện trên diễn đàn kỹ thuật. Ứng dụng không mở trực tiếp ra Internet, nhưng nhân viên truy cập qua VPN. Bản vá chưa được triển khai vì lo ngại ảnh hưởng đến tích hợp với hệ thống kho.

Hãy trả lời:

1. Cần thu thập thông tin gì để xác nhận ứng dụng và phiên bản thư viện có thực sự bị ảnh hưởng?
2. Những đường tiếp cận nào cần được kiểm tra ngoài kết nối Internet trực tiếp?
3. Mã khai thác thử nghiệm ảnh hưởng thế nào đến đánh giá và cần xác minh điều gì?
4. Những kiểm soát nào có thể làm giảm khả năng khai thác trong thời gian chờ bản vá?
5. Cần phân biệt mức khả năng khai thác với khả năng xảy ra tổng thể và tác động của sự cố như thế nào?
6. Bằng chứng và quyết định nào cần được lưu lại?

Một phương án tốt cần xác minh phiên bản thư viện, cấu hình ứng dụng và điều kiện khai thác; rà soát quyền VPN, thiết bị đầu cuối, phân đoạn mạng và đường kết nối đến máy chủ; kiểm tra chất lượng mã khai thác; đánh giá kiểm soát bù trừ có hiệu lực; đồng thời xem xét tác động nếu ứng dụng đơn hàng bị chiếm quyền hoặc gián đoạn. Việc trì hoãn bản vá cần có đánh giá rủi ro, người phê duyệt, biện pháp tạm thời và thời hạn rõ ràng.

## Kết luận

Khả năng khai thác phản ánh mức độ dễ hay khó để tận dụng một điểm yếu trong điều kiện cụ thể. Đánh giá đáng tin cậy cần kết hợp việc xác minh lỗ hổng, đường tiếp cận, điều kiện kỹ thuật, bằng chứng về mã khai thác, năng lực và cơ hội của tác nhân cùng hiệu lực của kiểm soát. Kết quả này là một đầu vào để ước lượng khả năng xảy ra của kịch bản; tổ chức vẫn cần đánh giá tác động, đối chiếu khẩu vị, ghi nhận độ tin cậy và cập nhật khi bối cảnh thay đổi.
