# Ghi câu hỏi cần làm rõ thay vì tự sáng tác kết quả mong đợi

## Mục tiêu học tập

Sau bài học, bạn có thể nhận diện phần yêu cầu chưa đủ rõ để thiết kế kiểm thử, viết câu hỏi làm rõ trung lập và có thể trả lời, xác định người cần đưa ra quyết định, ghi nhận câu trả lời cùng tác động tới test case, và xử lý đúng các điểm chưa được xác nhận. Mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kết quả mong đợi và khả năng truy vết rõ ràng mà không biến suy đoán của người kiểm thử thành tiêu chí nghiệm thu.

## 1. Vì sao không được tự sáng tác kết quả mong đợi?

Một test case chỉ có giá trị khi kết quả mong đợi phản ánh yêu cầu, quy tắc nghiệp vụ, thiết kế được phê duyệt hoặc một quyết định có thẩm quyền. Nếu yêu cầu chưa nói rõ hệ thống phải làm gì trong một trường hợp, người thiết kế không thể tự chọn một hành vi rồi ghi nó thành expected result.

Ví dụ, yêu cầu ghi: “Mỗi khách hàng được sử dụng một mã giảm giá cho đơn hàng đủ điều kiện.” Câu này chưa trả lời:

- “Một mã” là một mã trên mỗi đơn hàng, mỗi tài khoản hay trong toàn bộ thời gian chương trình?
- Khi khách hàng nhập mã thứ hai, hệ thống từ chối mã mới, thay thế mã cũ hay cho phép kết hợp?
- Đơn hàng bị hủy có làm mã đã dùng trở lại trạng thái có thể sử dụng không?
- Hệ thống xác định khách hàng theo tài khoản, số điện thoại hay một định danh khác?

Nếu người kiểm thử tự giả định rằng mã mới luôn thay thế mã cũ, ca kiểm thử có thể đánh dấu một hành vi đúng theo nghiệp vụ là lỗi, hoặc bỏ qua một lỗi thật. Nếu mỗi thành viên trong nhóm tự đưa ra một giả định khác nhau, cùng một yêu cầu sẽ dẫn tới các tiêu chí kiểm thử mâu thuẫn.

Vì vậy, khi chưa có căn cứ, đầu ra đúng là **một câu hỏi cần làm rõ và trạng thái chưa được xác nhận**, không phải một kết quả mong đợi do người kiểm thử tự tạo. Câu hỏi được ghi nhận cũng là một phần của hoạt động phân tích yêu cầu và giúp chủ sở hữu nghiệp vụ đưa ra quyết định có thể truy vết.

## 2. Nhận diện dấu hiệu yêu cầu chưa đủ rõ

Một yêu cầu có thể thiếu thông tin dù câu văn trông có vẻ hoàn chỉnh. Hãy kiểm tra xem yêu cầu có xác định được điều kiện, dữ liệu, hành vi và kết quả cần quan sát hay không.

### 2.1. Từ ngữ định tính hoặc có nhiều cách hiểu

Các từ như “nhanh”, “dễ dùng”, “hợp lệ”, “thông thường”, “phù hợp”, “tối đa”, “ngay lập tức” hoặc “một lần” có thể cần định nghĩa cụ thể.

Ví dụ:

- “Trang kết quả phải tải nhanh.” Chưa có ngưỡng thời gian, điều kiện mạng, kích thước dữ liệu hoặc điểm bắt đầu/kết thúc phép đo.
- “Mật khẩu phải đủ mạnh.” Chưa xác định độ dài, nhóm ký tự, danh sách mật khẩu bị cấm hoặc cách xử lý mật khẩu đã lộ.
- “Người dùng chỉ được đăng nhập một lần.” Chưa rõ giới hạn áp dụng cho một phiên, một thiết bị hay toàn bộ tài khoản.

Không nên tự gán ngưỡng như 2 giây, 12 ký tự hoặc một thiết bị nếu yêu cầu chưa xác nhận những giá trị đó.

### 2.2. Thiếu điều kiện hoặc phạm vi áp dụng

Yêu cầu có thể mô tả hành vi nhưng bỏ qua vai trò, trạng thái, thời điểm hoặc phạm vi.

Ví dụ: “Người dùng được sửa hồ sơ” cần làm rõ người dùng có thể sửa hồ sơ của chính mình hay của người khác; trường nào được sửa; trạng thái tài khoản nào được phép; và thao tác có cần xác minh lại hay không.

### 2.3. Thiếu quy tắc khi xảy ra ngoại lệ

Luồng thành công thường được mô tả rõ hơn luồng lỗi. Hãy chú ý những trường hợp như:

- Dữ liệu thiếu, sai định dạng, trùng lặp hoặc vượt giới hạn.
- Mất kết nối giữa chừng, hết thời gian chờ hoặc gửi lại yêu cầu.
- Hai người dùng cập nhật cùng một bản ghi.
- Giao dịch bị hủy, hoàn tiền hoặc thử lại.
- Một dịch vụ phụ thuộc không phản hồi.
- Người dùng thay đổi trạng thái hoặc quyền trong lúc đang thao tác.

Không thể suy ra hành vi ngoại lệ chỉ từ mô tả luồng bình thường.

### 2.4. Có mâu thuẫn hoặc thiếu nhất quán

Hai phần tài liệu có thể đưa ra quy tắc khác nhau, chẳng hạn một phần nói thời hạn tính theo ngày lịch, phần khác nói theo 24 giờ kể từ lúc tạo. Cũng có thể giao diện, tài liệu API và quy tắc nghiệp vụ dùng tên hoặc giá trị khác nhau.

Hãy ghi lại chính xác hai nguồn và vị trí mâu thuẫn. Không tự chọn nguồn thuận tiện hơn khi chưa biết thứ tự ưu tiên chính thức.

### 2.5. Thiếu tiêu chí đo lường hoặc xác nhận

Các câu như “hiển thị chính xác”, “xử lý thành công”, “bảo mật tốt” hoặc “thống kê đúng” chưa đủ để đánh giá đạt hay không đạt. Cần xác định giá trị, trạng thái, công thức, nguồn dữ liệu, độ chính xác, thông báo hoặc bằng chứng nào được dùng để xác nhận.

### 2.6. Có quy tắc phụ thuộc vào chính sách hoặc quyết định bên ngoài

Một số hành vi phải được xác nhận bởi chủ sản phẩm, nghiệp vụ, pháp chế, vận hành, bảo mật hoặc chủ sở hữu dữ liệu. Ví dụ, thời gian lưu thông tin, quyền truy cập, cách xử lý yêu cầu xóa dữ liệu hoặc hạn mức giao dịch có thể chịu ràng buộc từ chính sách. Người kiểm thử cần chỉ ra điểm cần quyết định và người có thẩm quyền xác nhận, thay vì tự diễn giải chính sách.

## 3. Phân biệt điều đã xác nhận, giả định và câu hỏi mở

Trước khi viết expected result, hãy phân loại căn cứ đang có. Có thể dùng ba trạng thái sau:

| Trạng thái | Ý nghĩa | Cách sử dụng khi thiết kế test |
|---|---|---|
| **Đã xác nhận (Confirmed)** | Có yêu cầu, quy tắc, quyết định hoặc nguồn được phê duyệt làm căn cứ. | Có thể dùng làm điều kiện và kết quả mong đợi; lưu nguồn và phiên bản. |
| **Giả định tạm thời (Assumption)** | Một cách hiểu được đề xuất để tiếp tục phân tích, chưa được người có thẩm quyền xác nhận. | Ghi rõ người đề xuất, lý do và người cần xác nhận; không coi là expected result đã chốt. |
| **Câu hỏi mở (Open)** | Thiếu thông tin, có mâu thuẫn hoặc chưa có quyết định. | Ghi câu hỏi, tác động và trạng thái chờ; chưa chốt tiêu chí liên quan. |

Giả định có thể hữu ích để thảo luận hoặc tạo một bản nháp thiết kế. Tuy nhiên, phải gắn nhãn rõ ràng và không để nó âm thầm trở thành yêu cầu. Khi giả định được xác nhận, hãy lưu quyết định và cập nhật các test case chịu ảnh hưởng. Nếu giả định bị bác bỏ, xóa hoặc thay thế nội dung nháp có liên quan để tránh dùng nhầm.

Một câu trả lời trong cuộc họp hoặc tin nhắn cũng chưa chắc là quyết định chính thức. Hãy ghi nhận người xác nhận, vai trò, ngày, nguồn và trạng thái phê duyệt theo quy trình của nhóm.

## 4. Cách viết một câu hỏi làm rõ tốt

Một câu hỏi tốt giúp người có thẩm quyền hiểu chính xác điều đang thiếu và đưa ra câu trả lời có thể chuyển thành quy tắc kiểm thử. Câu hỏi nên ngắn gọn, trung lập, có ngữ cảnh và tập trung vào một quyết định.

### 4.1. Nêu ngữ cảnh và phần chưa rõ

Bắt đầu bằng yêu cầu hoặc quy tắc liên quan, sau đó chỉ ra chính xác phần còn thiếu. Tránh câu chung chung như “Chỗ này xử lý thế nào?” vì người nhận phải tự tìm lại ngữ cảnh.

Ví dụ:

- Chưa rõ: “Mã giảm giá dùng một lần là sao?”
- Rõ hơn: “Quy tắc ghi mỗi khách hàng chỉ được sử dụng mã một lần. Phạm vi giới hạn này được tính theo tài khoản, theo đơn hàng hay theo toàn bộ chương trình?”

### 4.2. Hỏi một quyết định tại một thời điểm

Nếu một câu hỏi chứa nhiều vấn đề độc lập, người trả lời có thể chỉ giải đáp một phần. Hãy tách câu hỏi về phạm vi giới hạn, thời điểm ghi nhận lượt sử dụng và cách hoàn lại lượt thành các mục riêng. Có thể nhóm chúng dưới cùng một chủ đề để người nhận dễ theo dõi.

### 4.3. Đưa ra lựa chọn khi chúng giúp làm rõ

Có thể nêu các cách hiểu khả dĩ để người nhận so sánh, nhưng phải tránh dẫn dắt họ về một lựa chọn. Luôn cho phép trả lời “khác” và yêu cầu mô tả quy tắc nếu các lựa chọn chưa đầy đủ.

Ví dụ:

“Sau khi người dùng nhập mã thứ hai, hệ thống cần:
- Từ chối mã thứ hai và giữ mã hiện tại;
- Thay mã hiện tại bằng mã mới;
- Cho phép kết hợp nếu cả hai mã đáp ứng điều kiện;
- Hay áp dụng một quy tắc khác?”

Danh sách này chỉ là các khả năng cần xác nhận, không phải kết quả mong đợi đã được chốt.

### 4.4. Hỏi về dữ liệu, thời điểm và ngoại lệ

Một quy tắc thường cần làm rõ nhiều chiều:

- Đối tượng nào chịu quy tắc?
- Điều kiện nào kích hoạt hành vi?
- Giá trị được tính từ nguồn nào và theo công thức nào?
- Thời điểm nào được dùng để kiểm tra?
- Khi điều kiện không thỏa mãn, hệ thống phải làm gì?
- Hành vi có thay đổi theo vai trò, trạng thái hoặc kênh sử dụng không?
- Có ngoại lệ nào được phép không?
- Bằng chứng nào chứng minh hành vi đã xảy ra?

Không phải câu hỏi nào cũng cần hỏi ngay. Hãy ưu tiên những điểm ảnh hưởng trực tiếp đến tính đúng đắn, khả năng thực thi và phạm vi kiểm thử.

### 4.5. Tránh câu hỏi mang tính phán đoán

Câu hỏi như “Có phải hệ thống phải báo lỗi không?” có thể vô tình định hướng người trả lời. Nên hỏi “Khi điều kiện này không thỏa mãn, hệ thống cần thể hiện hành vi nào?” và nêu các lựa chọn nếu hữu ích.

Không gộp đề xuất của nhóm kiểm thử vào câu mô tả yêu cầu. Nếu muốn kiến nghị một cách xử lý, hãy tách rõ hai phần: câu hỏi cần quyết định và đề xuất kèm lý do/rủi ro.

## 5. Ví dụ: từ điểm mơ hồ đến câu hỏi có thể hành động

Giả sử yêu cầu nghiệp vụ được cung cấp là:

> Thành viên có thể sử dụng mã giảm giá cho đơn hàng đủ điều kiện. Mỗi mã chỉ được sử dụng một lần. Hệ thống áp dụng ưu đãi phù hợp và cập nhật trạng thái mã sau khi thanh toán.

Yêu cầu này còn nhiều điểm chưa đủ rõ. Bảng sau minh họa cách chuyển chúng thành câu hỏi.

| Điểm chưa rõ | Câu hỏi cần làm rõ | Vì sao cần câu trả lời |
|---|---|---|
| “Thành viên” chưa có định nghĩa trạng thái. | Tài khoản ở trạng thái nào được xem là thành viên đủ điều kiện? Tài khoản đang chờ xác minh hoặc bị khóa có được sử dụng mã không? | Xác định tiền điều kiện và các lớp dữ liệu hợp lệ/không hợp lệ. |
| “Một lần” chưa có phạm vi. | Giới hạn một lần áp dụng theo mã, theo tài khoản, theo khách hàng hay theo đơn hàng? | Xác định cách tạo dữ liệu và kiểm thử sử dụng lặp. |
| Chưa rõ thời điểm tiêu thụ mã. | Mã được đánh dấu đã sử dụng khi áp dụng vào giỏ hàng, khi tạo đơn hay chỉ sau khi thanh toán thành công? | Xác định kết quả mong đợi ở các bước trong vòng đời giao dịch. |
| Chưa rõ thanh toán thất bại hoặc bị hủy. | Nếu thanh toán thất bại, đơn hàng bị hủy hoặc giao dịch hết hạn, mã có được khôi phục để sử dụng lại không? Điều kiện và thời điểm khôi phục là gì? | Xác định chuyển trạng thái và các trường hợp thử lại. |
| “Ưu đãi phù hợp” chưa có quy tắc chọn. | Nếu một đơn hàng đủ điều kiện cho nhiều ưu đãi, hệ thống chọn ưu đãi nào? Có được kết hợp không? Quy tắc ưu tiên được xác định theo tiêu chí nào? | Xác định kết quả tính tiền và các tổ hợp cần kiểm thử. |
| Chưa có cách xác định thời hạn. | Hiệu lực của mã được tính theo múi giờ nào và thời điểm nào được dùng để kiểm tra hết hạn? | Tránh sai lệch ở biên thời gian và giữa các môi trường. |

Các câu hỏi này không tự kết luận hành vi của hệ thống. Chúng chỉ ra quyết định còn thiếu để người có thẩm quyền xác nhận. Khi nhận được câu trả lời, nhóm có thể chuyển từng câu trả lời thành một quy tắc có thể truy vết.

## 6. Chuyển câu trả lời thành yêu cầu và expected result

Khi câu hỏi được trả lời, không chỉ sửa test case. Hãy cập nhật nguồn yêu cầu hoặc nơi lưu quyết định theo quy trình quản lý tài liệu, sau đó liên kết test case tới quyết định đó.

Một chuỗi xử lý có thể gồm:

1. Ghi câu hỏi với mã định danh duy nhất.
2. Xác định người có thẩm quyền trả lời và ngày cần có quyết định.
3. Ghi câu trả lời nguyên nghĩa, người xác nhận, ngày xác nhận và nguồn.
4. Chuyển câu trả lời thành quy tắc hoặc tiêu chí có thể kiểm thử.
5. Xác định các test condition, scenario và test case chịu ảnh hưởng.
6. Cập nhật dữ liệu, tiền điều kiện, expected result và liên kết truy vết.
7. Rà soát các ca bị ảnh hưởng, kể cả ca hồi quy và dữ liệu kiểm thử.
8. Đóng câu hỏi khi quyết định đã được ghi nhận và các cập nhật cần thiết đã hoàn tất.

Ví dụ, giả sử chủ sở hữu nghiệp vụ xác nhận: “Mã chỉ được đánh dấu đã sử dụng sau khi thanh toán thành công; nếu thanh toán thất bại hoặc đơn hàng bị hủy trước khi thanh toán, mã vẫn có thể được sử dụng lại.”

Từ câu trả lời đã xác nhận, nhóm có thể tạo các test case sau:

| ID minh họa | Trạng thái ban đầu và hành động | Expected result sau khi được xác nhận |
|---|---|---|
| **TC-COUPON-01** | Mã còn hiệu lực; thành viên đủ điều kiện; thanh toán thành công. | Mã chuyển sang trạng thái đã sử dụng và không thể dùng lại theo phạm vi giới hạn đã xác nhận. |
| **TC-COUPON-02** | Mã còn hiệu lực; thành viên đủ điều kiện; thanh toán thất bại. | Mã vẫn có thể được sử dụng lại. |
| **TC-COUPON-03** | Mã còn hiệu lực; đơn hàng bị hủy trước khi thanh toán. | Mã vẫn có thể được sử dụng lại. |

Các ca trên chỉ trở thành tiêu chí chính thức sau khi câu trả lời được lưu và xác nhận đúng thẩm quyền. Nếu câu trả lời chỉ đề cập thanh toán thất bại nhưng không nói đến hủy đơn, không được tự suy rộng kết luận cho trường hợp hủy đơn. Hãy tạo câu hỏi tiếp theo cho phần chưa được trả lời.

## 7. Quản lý câu hỏi làm rõ và quyết định

Để tránh thất lạc câu hỏi, hãy lưu chúng trong một danh sách hoặc công cụ quản lý yêu cầu mà nhóm có thể truy cập. Mỗi câu hỏi nên có tối thiểu các trường sau:

| Trường | Nội dung |
|---|---|
| Question ID | Mã duy nhất, ví dụ **Q-REQ-014**. |
| Requirement reference | Mã yêu cầu, tài liệu, mục hoặc phiên bản liên quan. |
| Context | Mô tả ngắn tình huống và phần chưa rõ. |
| Clarification question | Câu hỏi cụ thể cần người có thẩm quyền trả lời. |
| Options / proposal | Các cách hiểu hoặc đề xuất, nếu có; phải gắn nhãn chưa xác nhận. |
| Impact | Ảnh hưởng tới condition, scenario, test case, dữ liệu hoặc kế hoạch kiểm thử. |
| Owner | Người hoặc vai trò chịu trách nhiệm đưa ra quyết định. |
| Due date | Thời điểm cần có câu trả lời nếu có ràng buộc tiến độ. |
| Status | Trạng thái xử lý hiện tại. |
| Answer / decision | Câu trả lời hoặc quyết định đã được xác nhận. |
| Evidence | Người xác nhận, ngày, nguồn và phiên bản quyết định. |
| Affected tests | Các ID test case hoặc nhóm kiểm thử cần cập nhật. |

Có thể dùng các trạng thái nhất quán như:

- **Open:** đã ghi nhận, chưa có câu trả lời.
- **Assigned:** đã xác định người chịu trách nhiệm.
- **In clarification:** đang trao đổi hoặc chờ bổ sung thông tin.
- **Answered:** đã có câu trả lời nhưng chưa hoàn tất cập nhật các tài liệu và test case liên quan.
- **Verified:** câu trả lời đã được ghi nhận, liên kết và cập nhật vào thiết kế kiểm thử.
- **Deferred:** quyết định được hoãn có chủ đích, kèm người chấp thuận và kế hoạch xử lý.
- **Rejected / Superseded:** câu hỏi hoặc cách hiểu cũ không còn áp dụng; cần tham chiếu quyết định thay thế.

Tên trạng thái có thể khác giữa các nhóm. Điều quan trọng là phân biệt câu hỏi đã được trả lời với công việc cập nhật và xác minh sau câu trả lời. Không đóng câu hỏi chỉ vì đã có một trao đổi miệng nếu quyết định chưa được lưu theo cách có thể truy vết.

## 8. Ưu tiên câu hỏi theo tác động và rủi ro

Không phải mọi điểm chưa rõ đều có cùng mức khẩn cấp. Hãy ưu tiên dựa trên ảnh hưởng nếu nhóm đưa ra quyết định sai hoặc không thể kiểm thử.

Có thể xem xét:

- **Tác động nghiệp vụ:** có thể gây sai tiền, mất dữ liệu, cấp sai quyền, vi phạm cam kết hoặc ảnh hưởng lớn đến người dùng không?
- **Khả năng xảy ra:** tình huống có thường gặp hoặc dễ kích hoạt không?
- **Phạm vi ảnh hưởng:** một chức năng, nhiều luồng, nhiều vai trò hay nhiều hệ thống phụ thuộc?
- **Mức độ chặn kiểm thử:** thiếu câu trả lời có khiến không thể xác định expected result, chuẩn bị dữ liệu hoặc thực thi không?
- **Thời điểm cần quyết định:** câu trả lời có cần trước khi thiết kế chi tiết, tích hợp, phát hành hoặc kiểm thử hồi quy không?

Một cách phân loại thực dụng:

| Mức ưu tiên | Dấu hiệu | Hành động |
|---|---|---|
| Cao | Ảnh hưởng lớn tới dữ liệu, tiền, quyền, an toàn hoặc tính đúng đắn cốt lõi; đang chặn test quan trọng. | Trao đổi sớm với chủ sở hữu; đánh dấu test liên quan chưa thể chốt. |
| Trung bình | Ảnh hưởng tới một nhóm chức năng hoặc một số trường hợp ngoại lệ; có thể tiếp tục phần độc lập. | Gán người xử lý, đặt hạn trả lời và theo dõi trong quá trình thiết kế. |
| Thấp | Chủ yếu ảnh hưởng tới nội dung trình bày hoặc trường hợp ít rủi ro; chưa chặn phạm vi chính. | Ghi vào danh sách và xử lý theo lịch phù hợp. |

Không dùng mức ưu tiên thấp để bỏ qua câu hỏi. Nếu câu trả lời có thể thay đổi hành vi hệ thống hoặc tiêu chí nghiệm thu, vẫn cần được quyết định trước khi chốt test case tương ứng.

## 9. Khi chưa nhận được câu trả lời

Có lúc chủ sở hữu nghiệp vụ chưa thể quyết định ngay. Nhóm kiểm thử vẫn có thể tiếp tục các phần độc lập, nhưng phải thể hiện đúng trạng thái của phần đang chờ.

- Đánh dấu câu hỏi là Open, Assigned hoặc Deferred theo tình hình thực tế.
- Gắn các test condition và test case phụ thuộc vào câu hỏi.
- Không ghi một giả định chưa xác nhận vào cột expected result như thể đó là quy tắc chính thức.
- Nếu cần chuẩn bị kịch bản để thảo luận, ghi rõ đó là bản nháp dựa trên giả định.
- Không báo ca đạt/không đạt dựa trên một expected result chưa được phê duyệt.
- Khi thực thi bị chặn vì thiếu tiêu chí, ghi trạng thái bị chặn và lý do theo quy trình của nhóm.
- Tiếp tục thiết kế, chuẩn bị dữ liệu hoặc kiểm thử các yêu cầu độc lập đã rõ.
- Đưa điểm chưa được quyết định vào đánh giá rủi ro và báo cáo tiến độ phù hợp.

Nếu dự án cho phép chấp nhận một giả định tạm thời, phải ghi rõ người chấp thuận, phạm vi áp dụng, thời hạn xem xét và cách xử lý nếu quyết định cuối cùng khác đi. Việc chấp nhận giả định cần tuân theo quyền hạn của dự án; người kiểm thử không tự phê duyệt thay cho chủ sở hữu nghiệp vụ.

## 10. Ví dụ về câu hỏi chưa tốt và cách cải thiện

| Câu hỏi chưa tốt | Vấn đề | Cách viết tốt hơn |
|---|---|---|
| “Hệ thống phải báo lỗi đúng không?” | Dẫn dắt người trả lời và chưa xác định lỗi nào. | “Khi người dùng gửi dữ liệu không hợp lệ, hệ thống cần từ chối toàn bộ yêu cầu hay chấp nhận các trường hợp hợp lệ và trả lỗi cho trường sai? Thông báo hoặc mã lỗi nào cần được trả về?” |
| “Tốc độ có nhanh không?” | Không có tiêu chí đo lường. | “Thời gian phản hồi tối đa được yêu cầu là bao nhiêu, đo từ sự kiện nào đến sự kiện nào, trong điều kiện tải và môi trường nào?” |
| “Ngày hết hạn tính thế nào?” | Chưa chỉ ra phần gây mơ hồ. | “Mã có ngày hết hạn 10/12 được xem là còn hiệu lực đến đầu hay hết ngày 10/12? Múi giờ nào được áp dụng?” |
| “Nếu lỗi thì sao?” | Phạm vi quá rộng. | “Nếu cổng thanh toán trả về timeout sau khi hệ thống đã tạo đơn, trạng thái đơn hàng và khả năng gửi lại yêu cầu phải như thế nào?” |
| “Có cần lưu log không?” | Chưa nêu mục đích và loại dữ liệu. | “Những sự kiện nào cần được ghi nhận để hỗ trợ truy vết giao dịch? Log cần chứa mã tương quan, thời điểm, trạng thái và thông tin nào; dữ liệu nào phải được che hoặc loại bỏ?” |

Câu hỏi tốt giúp người nhận biết chính xác điều gì cần quyết định. Nó cũng tạo đầu vào hữu ích cho thiết kế test vì câu trả lời thường xác định điều kiện, dữ liệu, kết quả hoặc bằng chứng cần kiểm tra.

## 11. Checklist trước khi chốt test case

Trước khi đánh dấu một test case là sẵn sàng thực thi, hãy rà soát:

- Yêu cầu nguồn và phiên bản áp dụng đã được xác định.
- Các thuật ngữ, điều kiện, giới hạn và quy tắc có ảnh hưởng đã được định nghĩa.
- Mọi điểm mơ hồ có thể làm thay đổi expected result đã được hỏi và có quyết định được ghi nhận, hoặc được đánh dấu rõ là chưa giải quyết.
- Expected result có căn cứ từ yêu cầu hay quyết định được phê duyệt.
- Giả định tạm thời không bị trình bày như một quy tắc chính thức.
- Ngoại lệ, lỗi, thử lại, hủy và chuyển trạng thái liên quan đã được làm rõ ở mức cần thiết.
- Câu hỏi có mã, người phụ trách, trạng thái và liên kết tới các test case chịu ảnh hưởng.
- Câu trả lời đã được chuyển thành quy tắc và cập nhật vào thiết kế kiểm thử.
- Bằng chứng, người xác nhận và thời điểm quyết định có thể truy vết.
- Những ca còn bị chặn được ghi nhận đúng trạng thái và lý do.

## 12. Nguyên tắc thực hành

Phân tích yêu cầu không phải là cố lấp mọi khoảng trống bằng kinh nghiệm cá nhân. Kinh nghiệm giúp người kiểm thử phát hiện rủi ro, dự đoán cách hiểu có thể xảy ra và đặt câu hỏi đúng trọng tâm. Quyết định về hành vi sản phẩm vẫn phải đến từ nguồn có thẩm quyền.

Khi một yêu cầu chưa đủ rõ, hãy mô tả phần đã biết, chỉ ra phần chưa biết, hỏi đúng người, ghi lại câu trả lời và cập nhật các test case liên quan. Nếu chưa có câu trả lời, giữ trạng thái chưa xác nhận và đánh dấu tác động tới việc thiết kế hoặc thực thi. Cách làm này bảo vệ tính nhất quán của expected result, giúp nhóm tập trung kiểm thử theo rủi ro và duy trì khả năng truy vết từ yêu cầu đến bằng chứng thực thi.
