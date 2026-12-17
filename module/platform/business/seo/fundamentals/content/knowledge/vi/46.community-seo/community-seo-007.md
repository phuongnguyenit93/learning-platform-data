# Đo tỷ lệ spam tái diễn và theo dõi lập chỉ mục của nội dung cộng đồng được giữ lại

Nội dung do cộng đồng tạo ra (user-generated content, UGC) giúp website trả lời câu hỏi thực tế, bổ sung kinh nghiệm và tạo các cuộc thảo luận có giá trị. Đồng thời, diễn đàn, khu vực bình luận, trang hồ sơ và trang chia sẻ công khai có thể bị lợi dụng để đăng liên kết rác, nội dung lặp, quảng cáo trá hình hoặc hàng loạt trang ít giá trị.

Khi xử lý spam, nhóm vận hành thường tập trung vào số bài đã xóa hoặc số tài khoản đã khóa. Hai con số này chưa cho biết vấn đề có tái diễn hay không, cũng chưa cho biết phần nội dung tốt được giữ lại có được công cụ tìm kiếm tìm thấy và lập chỉ mục hay không.

Để đánh giá hiệu quả SEO cộng đồng, cần theo dõi riêng ba lớp:

1. **Spam tái diễn:** tài khoản, mẫu nội dung hoặc hành vi đã bị xử lý có tiếp tục gửi spam hay không; spam mới có lọt ra công khai hay không.
2. **Chất lượng nội dung được giữ lại:** nội dung được giữ nguyên, chỉnh sửa, khôi phục sau khi khiếu nại hoặc gộp vào trang chuẩn có còn đáp ứng nhu cầu người đọc không.
3. **Khả năng crawl và lập chỉ mục:** các URL được chủ động chọn để index có thể được tìm thấy, crawl và duy trì trong chỉ mục hay không.

Ba lớp có liên quan nhưng không thể thay thế nhau. Một đợt xử lý spam thành công không tự động làm các trang cộng đồng được index; một URL đã index cũng không chứng minh nội dung trên đó hữu ích hoặc không có spam.

## 1. Xác định đúng phạm vi đo lường

Trước khi lập dashboard, hãy thống nhất đơn vị dữ liệu và trạng thái của từng nội dung. Nếu nhóm kiểm duyệt đếm theo bài đăng còn nhóm SEO đếm theo URL, hai nhóm có thể báo cáo những kết quả khác nhau dù cùng nói về một sự cố.

### 1.1. Các đơn vị cần phân biệt

| Đơn vị | Ý nghĩa | Ví dụ |
|---|---|---|
| Nội dung (content item) | Một bài đăng, bình luận, chủ đề, câu trả lời hoặc trang hồ sơ do thành viên tạo. | Một câu trả lời trong diễn đàn. |
| URL chuẩn (canonical URL) | Địa chỉ đại diện cho một trang nội dung được chọn để theo dõi SEO. Một nội dung có thể có nhiều URL biến thể nhưng chỉ một URL chuẩn. | /forum/cach-cham-soc-cay/ là URL chuẩn; URL có tham số sắp xếp là biến thể. |
| Tài khoản (actor/account) | Danh tính nội bộ dùng để đo hành vi gửi nội dung. | Một tài khoản thành viên đã xác minh. |
| Sự kiện kiểm duyệt (moderation event) | Một hành động hoặc quyết định được ghi nhận trong hệ thống. | Đánh dấu spam, ẩn bài, chỉnh sửa, khôi phục sau khi khiếu nại. |
| Vụ spam (spam case) | Một nhóm sự kiện liên quan cùng hành vi hoặc chiến dịch spam. | Nhiều tài khoản đăng cùng một liên kết quảng cáo. |
| Mẫu spam (spam pattern) | Dấu hiệu có thể dùng để nhận diện nội dung hoặc hành vi lặp. | Cùng URL đích, đoạn văn gần trùng, cụm từ quảng cáo hoặc mẫu tạo tài khoản. |
| Cohort | Nhóm tài khoản hoặc URL được gom theo cùng thời điểm và điều kiện để theo dõi qua thời gian. | Tài khoản bị xử lý lần đầu trong tháng 11; bài được giữ lại trong tuần 2 tháng 12. |

Không đồng nhất tài khoản với con người. Một người có thể có nhiều tài khoản, một tài khoản có thể bị chiếm quyền, và nhiều người có thể dùng chung mạng hoặc thiết bị. Vì vậy, tín hiệu IP, user-agent, thiết bị hoặc tốc độ gửi bài chỉ là tín hiệu rủi ro bổ sung. Không nên kết luận một người là spammer chỉ dựa trên một tín hiệu yếu.

### 1.2. Chuẩn hóa kết quả xử lý nội dung

Nên có danh mục trạng thái thống nhất giữa CMS, hệ thống cộng đồng và báo cáo SEO:

| Trạng thái | Ý nghĩa | Cách đưa vào phân tích |
|---|---|---|
| **retained_unchanged** | Nội dung được giữ nguyên sau rà soát. | Đưa vào cohort nội dung được giữ lại. |
| **retained_edited** | Nội dung được giữ sau khi bỏ phần vi phạm hoặc chỉnh sửa để đáp ứng quy định. | Đưa vào cohort riêng để so sánh với nội dung giữ nguyên. |
| **restored_after_appeal** | Nội dung được khôi phục sau khi khiếu nại và rà soát lại. | Đưa vào cohort riêng; theo dõi chất lượng và index từ ngày khôi phục. |
| **merged** | Nội dung hữu ích được hợp nhất vào một chủ đề hoặc URL chuẩn khác. | Theo dõi URL đích; ghi lại quan hệ URL nguồn - URL đích. |
| **removed_spam** | Nội dung được xác nhận là spam và bị gỡ. | Không tính vào tập nội dung được giữ lại. Theo dõi URL cũ và cách xử lý HTTP. |
| **removed_other** | Nội dung bị gỡ vì lý do khác, ví dụ vi phạm quyền riêng tư hoặc yêu cầu pháp lý. | Phân tích riêng; không gộp thành spam. |
| **pending_review** | Chưa có quyết định cuối cùng. | Chưa đưa vào mẫu số của tỷ lệ nội dung được giữ lại hoặc index. |

Trạng thái kiểm duyệt và trạng thái SEO là hai trường độc lập. Một bài có thể được giữ lại về mặt biên tập nhưng vẫn không phù hợp để index, chẳng hạn nội dung cá nhân, trang chỉ dùng để chia sẻ trực tiếp hoặc một bản trùng lặp đã có URL chuẩn.

## 2. Xây dựng định nghĩa spam tái diễn

Spam tái diễn là hành vi gửi nội dung hoặc thực hiện hành động spam sau khi tài khoản, mẫu nội dung hay hành vi liên quan đã từng bị phát hiện và xử lý. Cần quy định rõ “tái diễn” được tính theo tài khoản, nội dung, URL đích hay vụ việc để tránh thay đổi định nghĩa giữa các kỳ báo cáo.

### 2.1. Phân biệt các dạng tái diễn

- **Tái phạm theo tài khoản:** tài khoản đã bị xử lý gửi thêm một nội dung được xác nhận là spam.
- **Tái diễn theo mẫu nội dung:** cùng một đoạn, cấu trúc, liên kết đích hoặc mẫu quảng cáo xuất hiện lại, có thể từ tài khoản khác.
- **Tái diễn theo chiến dịch:** nhiều tài khoản hoặc nội dung phối hợp tạo ra cùng một mục tiêu spam.
- **Spam lọt ra công khai:** nội dung spam đã được hiển thị cho người dùng hoặc bot tìm kiếm trước khi bị gỡ. Đây là chỉ số tác động thực tế, khác với số lần hệ thống chặn được.
- **Tái diễn sau khi kháng nghị:** tài khoản hoặc nội dung đã được khôi phục rồi tiếp tục có hành vi vi phạm. Cần phân biệt trường hợp này với việc hệ thống xử lý nhầm và sau đó đã sửa đúng.

Ví dụ, một tài khoản gửi 20 bình luận giống nhau trong một giờ là một tài khoản tái phạm, 20 sự kiện gửi nội dung và có thể là một chiến dịch. Không được báo cáo 20 tài khoản tái phạm nếu chỉ có một tài khoản.

### 2.2. Ghi nhận thời điểm gốc

Với mỗi tài khoản hoặc mẫu spam, lưu tối thiểu:

- Mã tài khoản nội bộ đã được giả danh hóa trong kho phân tích.
- Mã nội dung hoặc mã vụ việc liên quan.
- Thời điểm phát hiện, thời điểm xác nhận và thời điểm áp dụng hành động.
- Loại hành động: cảnh báo, giới hạn tốc độ, chờ duyệt, ẩn nội dung, khóa đăng bài hoặc khóa tài khoản.
- Lý do và nhóm vi phạm đã được kiểm duyệt xác nhận.
- Thời điểm có lần gửi nội dung tiếp theo sau hành động.
- Kết quả của lần gửi tiếp theo: được duyệt, bị chặn tự động, bị người kiểm duyệt từ chối hoặc được xuất bản rồi mới bị gỡ.
- Kết quả khiếu nại nếu có.

Thời điểm áp dụng hành động là mốc bắt đầu đo tái diễn. Nếu dùng thời điểm phát hiện hoặc thời điểm tạo tài khoản, khoảng thời gian phản ánh sẽ sai lệch.

### 2.3. Chọn cửa sổ theo dõi

Có thể theo dõi theo các cửa sổ 7, 30 và 90 ngày:

| Cửa sổ | Mục đích |
|---|---|
| 7 ngày | Phát hiện chiến dịch quay lại nhanh hoặc bộ lọc vừa triển khai chưa hiệu quả. |
| 30 ngày | Đánh giá vận hành thường kỳ và so sánh các cohort có đủ thời gian quan sát. |
| 90 ngày | Đánh giá khả năng tái diễn dài hơn, nhất là hành vi spam chậm hoặc quay lại theo mùa. |

Đây là lựa chọn vận hành để bắt đầu, không phải chuẩn chung cho mọi cộng đồng. Hãy điều chỉnh theo chu kỳ hoạt động, tần suất đóng góp và thời hạn lưu dữ liệu. Chỉ so sánh những cohort có cùng độ dài theo dõi.

## 3. Tính tỷ lệ spam tái diễn

Một tỷ lệ có ý nghĩa phải có tử số, mẫu số, khoảng thời gian và điều kiện đưa bản ghi vào mẫu số được ghi rõ. Đặc biệt, không đưa tài khoản bị khóa hoàn toàn và không có cơ hội gửi nội dung trở lại vào mẫu số của tỷ lệ tái phạm trong nhóm tài khoản đã quay lại gửi bài.

### 3.1. Tỷ lệ tài khoản tái phạm trong nhóm có hoạt động trở lại

Định nghĩa cho cửa sổ 30 ngày:

\[
\text{Repeat offender rate}_{30d}
= \frac{\text{Số tài khoản đã bị xử lý có ít nhất một lần gửi spam mới được xác nhận}}
{\text{Số tài khoản đã bị xử lý có ít nhất một lần gửi nội dung sau hành động}}
\times 100\%
\]

Mẫu số bao gồm tài khoản có ít nhất một lần gửi nội dung sau hành động, kể cả lần gửi bị hệ thống chặn trước khi xuất bản. Nhờ vậy, chỉ số phản ánh tỷ lệ tái phạm trong nhóm thực sự có cơ hội hoạt động trở lại.

Nếu muốn đo hiệu quả ngăn chặn, phải báo cáo thêm số lần gửi spam đã bị chặn và số lần lọt ra công khai. Một hệ thống chặn tốt có thể làm số spam được xuất bản giảm mạnh dù số lần thử gửi spam vẫn cao.

### 3.2. Tỷ lệ spam lọt ra công khai sau xử lý

\[
\text{Published recurrence rate}
= \frac{\text{Số lượt gửi spam mới được xác nhận đã từng hiển thị công khai}}
{\text{Tổng số lượt gửi spam mới được xác nhận từ cohort sau hành động}}
\times 100\%
\]

Chỉ số này cho biết bao nhiêu lượt gửi spam mới đã vượt qua các lớp phòng vệ và được người dùng hoặc crawler nhìn thấy. Có thể đo thêm thời gian từ lúc xuất bản đến lúc ẩn hoặc gỡ để đánh giá thời gian phơi nhiễm.

### 3.3. Tần suất spam trên mỗi nghìn lượt gửi

\[
\text{Confirmed spam attempts per 1,000 submissions}
= \frac{\text{Số lượt gửi được xác nhận là spam}}
{\text{Tổng lượt gửi trong cùng cohort và cửa sổ}}
\times 1.000
\]

Tỷ lệ theo lượt gửi hữu ích khi một số tài khoản tạo nhiều nội dung hơn những tài khoản khác. Hãy tách số lượt bị chặn và số lượt được xuất bản để đánh giá cả mức độ tấn công lẫn khả năng ngăn chặn.

### 3.4. Các chỉ số bổ trợ

| Chỉ số | Cách tính | Câu hỏi trả lời |
|---|---|---|
| Tỷ lệ tài khoản tái phạm | Tài khoản tái phạm / tài khoản đã xử lý có gửi lại nội dung trong cửa sổ. | Bao nhiêu tài khoản quay lại với hành vi spam? |
| Tỷ trọng spam từ tài khoản từng bị xử lý | Số nội dung spam mới từ tài khoản từng bị xử lý / tổng nội dung spam mới được xác nhận. | Spam mới có chủ yếu đến từ nhóm đã biết hay nhóm mới? |
| Thời gian đến lần tái phạm đầu tiên | Trung vị số ngày từ hành động xử lý đến lần gửi spam mới được xác nhận đầu tiên. | Biện pháp hiện tại kéo dài được bao lâu trước khi hành vi quay lại? |
| Tỷ lệ lặp mẫu | Số nội dung spam mới khớp mẫu đã biết / tổng nội dung spam mới được xác nhận. | Bộ lọc có đang bỏ sót mẫu cũ xuất hiện qua tài khoản mới? |
| Tỷ lệ spam lọt qua | Số lượt gửi spam được xuất bản / tổng lượt gửi spam được xác nhận. | Bao nhiêu spam đã vượt qua kiểm soát? |
| Tỷ lệ khiếu nại được chấp nhận | Số quyết định bị đảo sau khiếu nại / tổng khiếu nại đã được giải quyết. | Quy tắc kiểm duyệt có gây xử lý nhầm đáng kể không? |
| Thời gian phơi nhiễm | Thời gian từ lúc spam được xuất bản đến lúc bị ẩn hoặc gỡ. | Spam tồn tại công khai bao lâu? |

Không gộp các chỉ số này thành một “điểm spam” duy nhất nếu chưa có định nghĩa trọng số và mục đích rõ ràng. Một chỉ số tổng hợp có thể che khuất trường hợp số lần thử spam tăng nhưng tỷ lệ lọt công khai lại giảm.

### 3.5. Ví dụ tính toán

Trong một cohort 30 ngày:

- 500 tài khoản từng bị xử lý có ít nhất một lần gửi nội dung mới.
- 40 tài khoản trong nhóm này có ít nhất một lần gửi spam mới được xác nhận.
- Có 52 lượt gửi spam mới; 11 lượt đã xuất bản trước khi bị phát hiện, 41 lượt bị chặn hoặc giữ lại.

Kết quả:

\[
\text{Repeat offender rate}_{30d} = \frac{40}{500}\times100\%=8\%
\]

\[
\text{Published recurrence rate} = \frac{11}{52}\times100\%\approx21,15\%
\]

Hai tỷ lệ trả lời hai câu hỏi khác nhau: 8% là tỷ lệ tài khoản hoạt động trở lại có tái phạm; 21,15% là tỷ lệ lượt spam mới đã lọt ra công khai. Không thể kết luận 78,85% tài khoản đã được ngăn chặn vì mẫu số thứ hai là lượt gửi, không phải tài khoản.

## 4. Đo chất lượng nội dung cộng đồng được giữ lại

Mục tiêu kiểm duyệt không phải xóa càng nhiều càng tốt. Nội dung hợp lệ có thể bị gắn cờ nhầm, nội dung có lỗi nhỏ có thể được chỉnh sửa, và một câu trả lời tốt có thể được giữ lại dù nằm trong chủ đề từng có spam.

### 4.1. Định nghĩa cohort nội dung được giữ lại

Chọn mốc thời gian rõ ràng, ví dụ ngày quyết định kiểm duyệt cuối cùng. Cohort nội dung được giữ lại gồm:

- Nội dung được giữ nguyên sau rà soát.
- Nội dung được giữ sau khi chỉnh sửa và đã được duyệt lại.
- Nội dung được khôi phục sau khi khiếu nại được chấp nhận.
- Nội dung hữu ích được gộp vào URL chuẩn, với quan hệ chuyển đổi được ghi nhận.

Với nội dung đã gộp, chỉ tính URL đích khi đo lập chỉ mục. Không tính cả URL nguồn đã redirect hoặc canonical sang URL đích như hai trang độc lập.

### 4.2. Các chỉ số chất lượng nên theo dõi

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Tỷ lệ giữ lại | Số nội dung được giữ / tổng nội dung đã có quyết định cuối cùng. | Cho biết tỷ lệ nội dung vượt qua quy trình rà soát. |
| Tỷ lệ giữ sau chỉnh sửa | Số nội dung retained_edited / tổng nội dung được giữ. | Cho biết mức độ cần biên tập trước khi nội dung có thể xuất bản. |
| Tỷ lệ khôi phục sau khiếu nại | Số nội dung được khôi phục / tổng nội dung có khiếu nại đã giải quyết. | Giúp đánh giá tính chính xác và nhất quán của kiểm duyệt. |
| Tỷ lệ tái phân loại spam trong mẫu giữ lại | Số nội dung trong cohort giữ lại sau đó được xác nhận là spam / số nội dung của cohort được kiểm tra lại. | Phát hiện spam lọt qua vòng rà soát đầu tiên. |
| Tỷ lệ URL giữ lại có giá trị độc lập | Số URL đạt tiêu chí nội dung và mục đích tìm kiếm / số URL được đánh giá trong mẫu. | Tránh xem mọi bài được giữ là một trang SEO cần index. |
| Tỷ lệ URL có trạng thái kỹ thuật hợp lệ | Số URL giữ lại đáp ứng chính sách crawl, index và canonical / số URL có mục tiêu index. | Cho biết mức độ sẵn sàng kỹ thuật của cohort. |

Tỷ lệ giữ lại không phải chỉ số chất lượng tuyệt đối. Tỷ lệ này có thể tăng vì cộng đồng gửi nhiều nội dung tốt hơn, vì bộ lọc ít nhạy hơn hoặc vì tiêu chí kiểm duyệt thay đổi. Luôn đọc cùng tỷ lệ tái phân loại spam, khiếu nại được chấp nhận và kết quả kiểm tra chất lượng.

### 4.3. Đánh giá nội dung trước khi đưa vào tập URL muốn index

Nội dung được giữ lại chỉ nên được xem xét index khi đáp ứng các điều kiện phù hợp với loại trang:

- Có thông tin hoặc kinh nghiệm hữu ích, rõ ràng và liên quan đến nhu cầu người đọc.
- Có nội dung đủ riêng biệt so với các câu trả lời hoặc trang khác.
- Không chỉ là một câu ngắn, lời chào, nội dung rỗng, lời mời sang website khác hoặc chuỗi liên kết.
- Có ngữ cảnh để hiểu câu hỏi, câu trả lời và mối quan hệ giữa các đóng góp.
- Không chứa thông tin cá nhân hoặc nội dung mà người đăng không có quyền công khai.
- Có URL ổn định, canonical hợp lý và liên kết nội bộ giúp người đọc tìm thấy.
- Trạng thái hiển thị và chính sách truy cập rõ ràng.

Một trang có thể được giữ lại vì giá trị cho thành viên hiện tại nhưng vẫn không cần index. Ví dụ, trang trao đổi riêng tư, bản xem trước chia sẻ theo liên kết hoặc một bình luận ngắn bổ sung cho chủ đề khác. Quyết định giữ nội dung và quyết định index phải được ghi riêng.

## 5. Phân loại mục tiêu lập chỉ mục cho nội dung cộng đồng

Không đặt mục tiêu 100% nội dung cộng đồng phải được index. Google có thể không lập chỉ mục URL trùng lặp, nội dung ít ý nghĩa, URL bị chặn có chủ đích hoặc những trang không phù hợp để xuất hiện trong tìm kiếm. Mục tiêu là đưa đúng URL có giá trị vào tập có thể được tìm thấy.

| Loại nội dung cộng đồng | Mục tiêu thường gặp | Chính sách SEO cần xem xét |
|---|---|---|
| Chủ đề thảo luận công khai có câu hỏi cụ thể và nhiều câu trả lời hữu ích | Có thể index | Cho phép crawl, dùng URL chuẩn, tiêu đề mô tả đúng vấn đề và liên kết nội bộ theo ngữ cảnh. |
| Câu trả lời độc lập có giá trị cao | Thường nằm trong trang chủ đề | Chỉ tạo URL riêng nếu có nhu cầu và nội dung đủ độc lập; tránh tạo trang mỏng cho từng bình luận. |
| Bài mới từ tài khoản chưa có uy tín | Chưa chắc nên index ngay | Có thể áp dụng noindex tạm thời hoặc chờ duyệt theo mức rủi ro; đánh giá lại khi tài khoản và nội dung đạt điều kiện. |
| Trang hồ sơ thành viên công khai | Tùy mục đích và chất lượng | Index nếu hồ sơ có giá trị công khai, thông tin được phép hiển thị và nội dung đủ hữu ích; các trang rỗng hoặc riêng tư không cần index. |
| Trang chia sẻ trực tiếp hoặc trang cộng tác riêng | Thường không cần index | Dùng noindex nếu URL cần được crawl để đọc chỉ thị; bảo vệ nội dung riêng tư bằng xác thực. |
| Trang lọc, sắp xếp hoặc biến thể tham số | Thường không cần index hàng loạt | Chuẩn hóa URL, canonical hoặc noindex theo thiết kế; tránh tạo vô hạn URL gần trùng. |
| Chủ đề trùng lặp hoặc đã gộp | Chỉ URL chuẩn cần index | Redirect hoặc canonical đến trang đích phù hợp; cập nhật liên kết nội bộ. |
| Chủ đề đã đóng nhưng còn giá trị tham khảo | Có thể tiếp tục index | Giữ nội dung hữu ích, giải thích trạng thái đóng và cung cấp liên kết đến thảo luận mới nếu cần. |
| Nội dung spam hoặc vi phạm đã gỡ | Không được giữ trong tập index mục tiêu | Xử lý HTTP, redirect hoặc trạng thái xóa phù hợp; kiểm tra URL đã xuất hiện trước đó. |

### 5.1. Dùng noindex đúng mục đích

Với nội dung mới từ tài khoản chưa có uy tín, có thể tạm thời dùng noindex cho đến khi có đủ tín hiệu tin cậy hoặc qua kiểm duyệt. Đây là một biện pháp quản trị rủi ro, không phải quy tắc phải áp dụng cho mọi tài khoản mới.

Nếu muốn Google đọc được chỉ thị noindex, URL phải được phép crawl. Khi URL bị chặn trong robots.txt, Google có thể không tải trang để thấy meta robots hoặc HTTP header. Noindex cũng không phải cơ chế bảo mật; nội dung riêng tư phải được bảo vệ bằng xác thực và phân quyền phía máy chủ.

Khi gỡ noindex:

1. Xác nhận nội dung vẫn hợp lệ và còn giá trị.
2. Kiểm tra trang trả về phản hồi thành công và không có chỉ thị noindex khác.
3. Kiểm tra canonical và liên kết nội bộ.
4. Đưa URL chuẩn vào sitemap nếu phù hợp.
5. Theo dõi lần crawl tiếp theo và trạng thái index bằng Search Console.

Không xóa noindex chỉ vì một tài khoản đạt đủ số ngày hoạt động. Cần xem cả chất lượng nội dung, lịch sử vi phạm và kết quả rà soát.

### 5.2. Kiểm soát liên kết do thành viên tạo

Liên kết do người dùng chèn vào bài viết hoặc bình luận cần được xử lý theo mức độ tin cậy. Với nội dung chưa được xác minh hoặc liên kết không được biên tập bảo chứng, có thể dùng thuộc tính rel="ugc" hoặc rel="nofollow" phù hợp. Liên kết có trả phí hoặc tài trợ cần được gắn thuộc tính tương ứng như sponsored.

Các thuộc tính này giúp mô tả mối quan hệ của website với liên kết; chúng không thay thế việc kiểm duyệt spam, không bảo đảm URL đích không bị crawl và không phải giải pháp cho nội dung độc hại. Hãy kiểm tra URL đích, anchor text và ngữ cảnh của liên kết.

## 6. Theo dõi vòng đời crawl và lập chỉ mục

Đối với mỗi URL chuẩn trong cohort được giữ lại và có mục tiêu index, nên theo dõi chuỗi trạng thái:

~~~mermaid
flowchart TD
    A["Nội dung được giữ lại"] --> B{"Có mục tiêu xuất hiện trên Search?"}
    B -->|Không| C["Không đưa vào tập URL index mục tiêu"]
    B -->|Có| D["Kiểm tra giá trị, quyền công khai và chất lượng"]
    D --> E{"Đủ điều kiện?"}
    E -->|Không| F["Chỉnh sửa, hợp nhất hoặc giữ noindex"]
    E -->|Có| G["URL chuẩn, liên kết nội bộ và sitemap"]
    G --> H["Google phát hiện URL"]
    H --> I["Google crawl và tải trang"]
    I --> J{"Có thể lập chỉ mục và chọn URL chuẩn?"}
    J -->|Không| K["Phân loại lý do và khắc phục nếu cần"]
    J -->|Có| L["Được index"]
    L --> M["Theo dõi duy trì index, impressions và clicks"]
~~~

### 6.1. Phân biệt các trạng thái

| Trạng thái | Ý nghĩa | Cách kiểm tra |
|---|---|---|
| Đã phát hành | CMS đã xuất bản nội dung và tạo URL. | CMS hoặc cơ sở dữ liệu nội dung. |
| Đủ điều kiện index theo chính sách nội bộ | Nội dung được phép công khai, có giá trị và được chọn để tìm kiếm. | Cờ index eligibility và kết quả kiểm duyệt. |
| Có thể crawl | Google không bị chặn bởi robots.txt, xác thực hoặc lỗi truy cập. | URL Inspection live test, robots và phản hồi máy chủ. |
| Đã được phát hiện | Google biết URL qua liên kết hoặc sitemap. | Search Console, sitemap và log máy chủ. |
| Đã crawl | Googlebot đã tải trang. | Last crawl trong URL Inspection và log máy chủ đã xác minh crawler. |
| Được index | URL chuẩn được Google đưa vào chỉ mục. | Page indexing report và URL Inspection. |
| Đang có hiệu quả tìm kiếm | URL có impressions, clicks hoặc truy vấn phù hợp. | Search Console Performance. |
| Bị loại khỏi index | URL không còn trong chỉ mục hoặc Google chọn canonical khác. | Page indexing report, URL Inspection và lịch sử thay đổi. |

“Đủ điều kiện index”, “đã crawl” và “đã index” là ba trạng thái khác nhau. Một trang có thể truy cập tốt nhưng chưa được phát hiện; đã crawl nhưng chưa được index; hoặc URL đã được index nhưng Google chọn một URL khác làm canonical.

### 6.2. Các chỉ số lập chỉ mục của cohort giữ lại

Đặt tập chuẩn là các URL duy nhất đã được đánh dấu có mục tiêu index tại thời điểm chốt cohort.

**Tỷ lệ URL đủ điều kiện kỹ thuật**

\[
\text{Technical eligibility rate}
= \frac{\text{URL đạt kiểm tra crawl, index, canonical và phản hồi}}
{\text{Tổng URL được chọn làm mục tiêu index}}
\times 100\%
\]

**Tỷ lệ crawl trong cửa sổ theo dõi**

\[
\text{Crawl coverage}_{30d}
= \frac{\text{URL đủ điều kiện có lần crawl được xác nhận trong 30 ngày}}
{\text{Tổng URL đủ điều kiện của cohort}}
\times 100\%
\]

Có thể dùng log máy chủ để nhận diện lượt truy cập của Googlebot đã xác minh. Không xem mọi request có user-agent chứa chuỗi Googlebot là crawler thật; cần dùng phương pháp xác minh crawler được Google công bố.

**Tỷ lệ index trên tập mục tiêu**

\[
\text{Index rate}_{30d}
= \frac{\text{URL chuẩn được xác nhận đã index tại thời điểm chụp dữ liệu}}
{\text{Tổng URL chuẩn có mục tiêu index trong cohort}}
\times 100\%
\]

Nếu dữ liệu Search Console chỉ cung cấp mẫu URL hoặc danh sách chưa bao phủ toàn bộ cohort, hãy ghi rõ đây là tỷ lệ trên mẫu quan sát. Không tự coi danh sách ví dụ trong báo cáo là toàn bộ URL của website.

**Tỷ lệ index trong nhóm đã crawl**

\[
\text{Indexed among crawled}
= \frac{\text{URL đã index}}
{\text{URL đã crawl và có trạng thái index quan sát được}}
\times 100\%
\]

Chỉ số này giúp phân biệt vấn đề Google chưa phát hiện/crawl với vấn đề Google đã crawl nhưng không index. Luôn báo cáo cùng tỷ lệ index trên toàn bộ tập mục tiêu để tránh che khuất nhóm chưa được crawl.

**Độ trễ index quan sát được**

\[
\text{Observed indexing lag}
= \text{Thời điểm lần đầu xác nhận URL đã index}
- \text{Thời điểm URL được chọn và xuất bản hợp lệ}
\]

Đây là thời gian quan sát được từ hệ thống đo lường. Nếu chỉ kiểm tra định kỳ, thời điểm index thực tế có thể nằm giữa hai lần kiểm tra; vì vậy hãy ghi rõ độ phân giải của lịch chụp dữ liệu. Không suy ra thời điểm index chính xác từ trường Last crawl.

**Tỷ lệ duy trì index sau 30/60/90 ngày**

\[
\text{Index retention}_{90d}
= \frac{\text{URL trong cohort đã index ở mốc đầu và vẫn index ở ngày 90}}
{\text{URL trong cohort đã index ở mốc đầu và có trạng thái quan sát ở ngày 90}}
\times 100\%
\]

Chỉ tính trên nhóm có thể đối chiếu giữa hai mốc. Phân loại URL bị loại vì duplicate/canonical hợp lệ, noindex có chủ đích, nội dung bị gỡ và lỗi kỹ thuật. Không gom mọi trạng thái not indexed thành một lỗi.

**Tỷ lệ mất index ngoài dự kiến**

\[
\text{Unexpected deindex rate}
= \frac{\text{URL từng index nhưng sau đó mất index do lỗi ngoài dự kiến}}
{\text{URL từng index có trạng thái theo dõi ở kỳ sau}}
\times 100\%
\]

Loại trừ URL bị hợp nhất có chủ đích, nội dung đã gỡ hợp lệ hoặc biến thể canonical. Tỷ lệ này nên đi cùng phân loại nguyên nhân để nhóm biết cần sửa kỹ thuật hay điều chỉnh chính sách nội dung.

## 7. Thu thập dữ liệu và thiết kế dashboard

Không nên cố đo toàn bộ vòng đời từ một nguồn. Kết hợp dữ liệu kiểm duyệt, CMS, Search Console và log máy chủ; mỗi nguồn có độ trễ và mức độ bao phủ khác nhau.

| Nguồn | Dữ liệu cần lấy | Dùng để làm gì |
|---|---|---|
| Hệ thống kiểm duyệt | Mã nội dung, mã tài khoản giả danh hóa, quyết định, lý do, thời điểm, khiếu nại, trạng thái khôi phục. | Xây cohort xử lý và tính spam tái diễn. |
| CMS/cơ sở dữ liệu cộng đồng | URL, content ID, trạng thái xuất bản, ngày tạo/cập nhật, URL chuẩn, trạng thái index eligibility. | Xác định tập nội dung được giữ lại và URL mục tiêu. |
| Search Console - Page indexing | Số URL indexed/not indexed và lý do loại trừ. | Theo dõi xu hướng cấp website và phát hiện bất thường. |
| Search Console - URL Inspection | Trạng thái crawl, fetch, index, canonical Google chọn, lần crawl gần nhất. | Chẩn đoán URL cụ thể hoặc mẫu đại diện. |
| Search Console - Performance | Impressions, clicks, CTR, truy vấn, trang đích và thiết bị. | Đo mức độ nội dung cộng đồng được khám phá và sử dụng từ tìm kiếm. |
| Sitemap | Danh sách URL chuẩn được đề xuất cho công cụ tìm kiếm. | Kiểm tra tính nhất quán giữa CMS và danh sách URL mục tiêu. |
| Log máy chủ/CDN | Request, mã phản hồi, thời điểm, URL, user-agent, thông tin xác minh crawler. | Xác định Googlebot đã truy cập URL nào và phát hiện lỗi tải trang. |
| Hệ thống liên kết nội bộ | Liên kết từ trang danh mục, chủ đề, bài liên quan và trang điều hướng. | Tìm URL mồ côi hoặc khó được phát hiện. |

### 7.1. Trường dữ liệu tối thiểu

Có thể tổ chức dữ liệu thành ba bảng hoặc ba nhóm sự kiện:

**Bảng moderation_events**

| Trường | Mô tả |
|---|---|
| event_id | Mã sự kiện duy nhất. |
| actor_key | Mã tài khoản giả danh hóa. |
| content_id | Mã nội dung liên quan. |
| event_type | submitted, flagged, confirmed_spam, blocked, published, removed, restored, appealed. |
| reason_code | Nhóm lý do đã được chuẩn hóa. |
| event_time | Thời điểm sự kiện. |
| action_time | Thời điểm hành động kiểm duyệt có hiệu lực. |
| review_status | pending, confirmed, overturned hoặc trạng thái nội bộ tương ứng. |

**Bảng community_content_snapshot**

| Trường | Mô tả |
|---|---|
| content_id | Mã nội dung. |
| canonical_url | URL chuẩn hiện tại. |
| moderation_outcome | Trạng thái giữ, sửa, gộp hoặc gỡ. |
| retained_at | Thời điểm quyết định giữ lại cuối cùng. |
| index_intent | true/false và lý do quyết định. |
| index_eligible | Kết quả kiểm tra nội dung và kỹ thuật. |
| published_at | Thời điểm xuất bản công khai. |
| updated_at | Thời điểm cập nhật nội dung có ý nghĩa. |
| canonical_target | URL đích nếu nội dung đã được gộp hoặc chuẩn hóa. |

**Bảng index_observations**

| Trường | Mô tả |
|---|---|
| canonical_url | URL được quan sát. |
| observed_at | Thời điểm lấy dữ liệu. |
| crawl_allowed | Kết quả kiểm tra khả năng crawl. |
| fetch_status | Kết quả tải trang. |
| indexing_allowed | Có chỉ thị cho phép index hay không. |
| google_canonical | Canonical Google chọn nếu có dữ liệu. |
| index_status | indexed, not_indexed, duplicate, blocked, unknown hoặc trạng thái chuẩn hóa khác. |
| last_crawl_at | Thời điểm crawl gần nhất theo dữ liệu Search Console. |
| source | GSC report, URL Inspection, verified server log hoặc nguồn khác. |

Không lưu dữ liệu cá nhân thô vào dashboard SEO nếu không cần thiết. Dùng mã giả danh hóa, phân quyền truy cập, giới hạn thời gian lưu và tách dữ liệu phục vụ điều tra khỏi dữ liệu báo cáo tổng hợp. Nếu dùng IP hoặc tín hiệu thiết bị để phát hiện chiến dịch, hãy tuân thủ chính sách riêng tư và quy định áp dụng; không biến chúng thành định danh chắc chắn của một cá nhân.

### 7.2. Bố cục dashboard gợi ý

| Khu vực | Thẻ hoặc biểu đồ | Bộ lọc |
|---|---|---|
| Spam tái diễn | Repeat offender rate 7/30/90 ngày; spam attempts/1.000 submissions; published recurrence; median time to recurrence. | Loại cộng đồng, nhóm vi phạm, cohort xử lý, mức hành động. |
| Hiệu quả kiểm duyệt | Tỷ lệ spam bị chặn, thời gian phơi nhiễm, tỷ lệ khiếu nại được chấp nhận, tỷ lệ spam lọt qua. | Kênh gửi bài, bộ lọc tự động/thủ công, ngôn ngữ, thị trường. |
| Nội dung giữ lại | Số URL giữ nguyên/đã sửa/khôi phục/gộp; tỷ lệ tái phân loại spam trong mẫu kiểm tra. | Ngày quyết định, chuyên mục, loại nội dung, trạng thái. |
| Crawl và index | Index eligibility, crawl coverage, index rate, observed indexing lag, index retention, unexpected deindex. | Cohort xuất bản/giữ lại, template, ngôn ngữ, loại trang. |
| Hiệu quả tìm kiếm | Impressions, clicks, CTR, truy vấn và landing pages của cohort. | Thiết bị, quốc gia, chủ đề, loại trang. |
| Cảnh báo | Spike spam, tăng URL công khai bất thường, tăng URL chưa index, canonical mismatch, lỗi fetch. | Mức độ nghiêm trọng và chủ sở hữu xử lý. |

Dashboard cần hiển thị mẫu số, thời gian quan sát, nguồn dữ liệu và thời điểm cập nhật ngay cạnh chỉ số. Một tỷ lệ không có mẫu số hoặc không có ngày chốt dữ liệu rất dễ bị diễn giải sai.

## 8. Quy trình theo dõi định kỳ

### Bước 1: Chốt baseline

Chọn một khoảng thời gian đủ đại diện, chẳng hạn 4-8 tuần tùy lưu lượng. Tính spam tái diễn, tỷ lệ lọt công khai, số URL giữ lại, index eligibility và các trạng thái index. Ghi nhận mùa vụ, chiến dịch cộng đồng, thay đổi chính sách và đợt phát hành sản phẩm có thể ảnh hưởng đến số liệu.

### Bước 2: Tạo cohort riêng

Tạo cohort theo ngày áp dụng hành động kiểm duyệt và cohort theo ngày quyết định giữ lại nội dung. Không trộn tài khoản mới bị cảnh báo với tài khoản bị khóa, hoặc bài mới xuất bản với bài đã tồn tại lâu.

### Bước 3: Theo dõi hành vi tái diễn

Trong từng cửa sổ 7/30/90 ngày, ghi nhận lần gửi tiếp theo, kết quả tự động chặn, kết quả kiểm duyệt, số spam lọt công khai và thời gian xử lý. Nếu tài khoản không có lần gửi nào sau hành động, đánh dấu là “không có cơ hội quan sát tái phạm” thay vì mặc định là đã cải thiện.

### Bước 4: Chốt tập URL được giữ lại

Lấy các nội dung có quyết định cuối cùng. Chuẩn hóa URL, loại URL biến thể, ghi nhận URL gộp và đánh dấu index_intent. Chỉ đưa URL có giá trị và mục tiêu tìm kiếm vào tập mục tiêu index.

### Bước 5: Kiểm tra khả năng crawl và index

Kiểm tra robots.txt, meta robots hoặc X-Robots-Tag, phản hồi máy chủ, redirect, canonical, sitemap và liên kết nội bộ. Với mẫu URL đại diện, dùng URL Inspection để kiểm tra crawl allowed, page fetch, indexing allowed và Google-selected canonical.

### Bước 6: Theo dõi sau khi được index

Chụp trạng thái ở các mốc 30/60/90 ngày. Theo dõi URL còn index, bị loại do duplicate, noindex, soft 404, lỗi fetch hoặc lý do khác. Đối chiếu với thay đổi nội dung, cấu trúc URL, template và chính sách kiểm duyệt.

### Bước 7: Đối chiếu với hiệu quả tìm kiếm

Theo dõi impressions, clicks và truy vấn của cohort. Nội dung đã index nhưng không có impressions có thể chưa đáp ứng nhu cầu tìm kiếm, chưa có liên kết nội bộ đủ tốt hoặc chưa được hiển thị cho truy vấn phù hợp. Không quy toàn bộ nguyên nhân cho kiểm duyệt hoặc lập chỉ mục.

### Bước 8: Ghi quyết định và kiểm tra lại

Mỗi bất thường cần có người phụ trách, nguyên nhân giả thuyết, bằng chứng, hành động và ngày kiểm tra lại. Sau khi sửa, chạy lại phép kiểm tra tương ứng và ghi nhận trạng thái mới.

## 9. Chẩn đoán các tình huống thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Tỷ lệ tài khoản tái phạm tăng | Tài khoản mới dễ tạo, biện pháp xử lý không đủ răn đe, bộ lọc bỏ sót hành vi hoặc chiến dịch spam mới. | Phân tích theo cohort, mẫu URL, thời gian gửi, nguồn tạo tài khoản và loại hành động. Kiểm tra cả số lần thử bị chặn và số lần xuất bản. |
| Tỷ lệ spam lọt công khai tăng dù số spam bị chặn cũng tăng | Lưu lượng spam tổng thể tăng nhanh hơn khả năng xử lý hoặc quy tắc mới chặn tốt một loại nhưng bỏ sót loại khác. | So sánh số lượt gửi, tỷ lệ chặn, tỷ lệ lọt và thời gian phơi nhiễm theo từng mẫu. |
| Tỷ lệ khiếu nại được chấp nhận tăng | Quy tắc tự động quá rộng, ngữ cảnh tiếng địa phương chưa được nhận diện hoặc nhân viên kiểm duyệt thiếu hướng dẫn. | Lấy mẫu quyết định bị đảo, nhóm lý do, ngôn ngữ và loại nội dung để hiệu chỉnh quy tắc. |
| Nhiều URL giữ lại nhưng crawl coverage thấp | Trang mồ côi, liên kết nội bộ yếu, sitemap thiếu, robots chặn hoặc máy chủ phản hồi không ổn định. | Kiểm tra liên kết HTML có href, sitemap, robots, phản hồi và log crawler. |
| Crawl tăng nhưng index rate giảm | Nội dung mỏng hoặc gần trùng, canonical sai, noindex ngoài ý muốn hoặc nhiều URL biến thể. | Kiểm tra Page indexing report và URL Inspection theo nhóm template; đánh giá giá trị nội dung và URL chuẩn. |
| URL đã index rồi bị loại | Thay đổi nội dung, canonical, noindex, lỗi máy chủ, URL trùng hoặc chất lượng không còn phù hợp. | So sánh snapshot, Last crawl, Google-selected canonical, phản hồi và thay đổi CMS. Phân loại loại trừ hợp lệ với lỗi ngoài ý muốn. |
| Nội dung giữ lại bị đánh dấu spam sau một thời gian | Bộ lọc ban đầu thiếu ngữ cảnh, nội dung chỉnh sửa chưa được kiểm tra lại hoặc spam được chèn sau khi xuất bản. | Xem lịch sử chỉnh sửa, người sửa, liên kết mới và thời điểm phát sinh; rà soát nội dung cùng mẫu. |
| Tổng URL index tăng đột biến | Người dùng tạo nhiều trang hồ sơ, trang lọc, trang tìm kiếm nội bộ hoặc trang spam mới. | So sánh URL theo template, tài khoản tạo trang, sitemap, log và truy vấn mới trong Search Console. |
| URL Inspection báo đã index nhưng không thấy ở một truy vấn | Trang có thể không phù hợp truy vấn, thứ hạng thấp hoặc kết quả phụ thuộc ngữ cảnh tìm kiếm. | Kiểm tra URL cụ thể, truy vấn và Search Console Performance; không xem việc không thấy ở một lần tìm là bằng chứng URL mất index. |

### 9.1. Phân biệt nguyên nhân nội dung và nguyên nhân kỹ thuật

Khi URL đã crawl nhưng không index, đừng chỉ yêu cầu Google crawl lại. Hãy kiểm tra theo thứ tự:

1. Nội dung có mục tiêu tìm kiếm rõ và giá trị độc lập không?
2. Có bản trùng hoặc URL chuẩn khác không?
3. Trang có vô tình chứa noindex, canonical sai hoặc phản hồi lỗi không?
4. Nội dung có được hiển thị đầy đủ trong HTML/DOM mà crawler có thể xử lý không?
5. Trang có được liên kết từ chủ đề, chuyên mục hoặc trang điều hướng có liên quan không?
6. Có sự gia tăng bất thường của các trang do cùng một tài khoản hoặc mẫu nội dung tạo ra không?

Yêu cầu lập chỉ mục chỉ là tín hiệu thông báo URL; không bảo đảm Google sẽ crawl hoặc index trang. Cần khắc phục nguyên nhân và theo dõi trạng thái thực tế.

## 10. Ví dụ vận hành tổng hợp

Một diễn đàn chăm sóc cây có 10.000 chủ đề công khai. Trong tháng, nhóm kiểm duyệt xử lý một chiến dịch spam liên kết bán hàng. Sau khi rà soát, nhiều chủ đề vẫn có câu hỏi và câu trả lời hữu ích nên được giữ lại; một số bình luận quảng cáo bị xóa, một số chủ đề trùng được gộp.

### 10.1. Đo spam tái diễn

Trong 30 ngày sau hành động:

- 300 tài khoản từng bị xử lý có gửi nội dung mới.
- 27 tài khoản có ít nhất một lượt spam mới được xác nhận.
- 36 lượt gửi spam mới được xác nhận; 8 lượt đã hiển thị công khai trước khi bị gỡ.

Tỷ lệ tài khoản tái phạm:

\[
\frac{27}{300}\times100\%=9\%
\]

Tỷ lệ spam mới lọt công khai:

\[
\frac{8}{36}\times100\%\approx22,22\%
\]

Nhóm kiểm duyệt có thể kết luận rằng 9% tài khoản hoạt động trở lại đã tái phạm trong cửa sổ đo. Có 8 lượt spam mới lọt ra công khai, nên cần xem lại thời gian chờ duyệt, bộ lọc URL và quy trình báo cáo của thành viên. Không thể kết luận rằng toàn bộ 27 tài khoản đã xuất bản spam vì nhiều lượt gửi đã bị chặn.

### 10.2. Theo dõi cohort nội dung được giữ lại

Sau khi chuẩn hóa URL, nhóm chọn 300 URL chuẩn có mục tiêu index từ các chủ đề được giữ lại:

| Trạng thái quan sát ở ngày 30 | Số URL | Cách diễn giải |
|---|---:|---|
| Đã crawl và đã index | 221 | URL đã được xác nhận trong chỉ mục ở snapshot. |
| Đã crawl nhưng chưa index | 34 | Cần phân loại duplicate, chất lượng, canonical hoặc chỉ thị index. |
| Chưa ghi nhận crawl | 45 | Kiểm tra khả năng phát hiện, liên kết nội bộ, sitemap và log. |
| **Tổng** | **300** | Cohort URL chuẩn có mục tiêu index. |

Tỷ lệ crawl quan sát được:

\[
\frac{221+34}{300}\times100\%=85\%
\]

Tỷ lệ index trên toàn cohort:

\[
\frac{221}{300}\times100\%\approx73,67\%
\]

Tỷ lệ index trong nhóm đã crawl:

\[
\frac{221}{255}\times100\%\approx86,67\%
\]

Đến ngày 90, trong 221 URL đã index ở snapshot ngày 30, có 208 URL vẫn được xác nhận index. Tỷ lệ duy trì index quan sát được là:

\[
\frac{208}{221}\times100\%\approx94,12\%
\]

Giả sử 13 URL còn lại gồm 5 URL được Google chọn một canonical khác, 4 URL bị gắn noindex ngoài ý muốn, 2 URL trả về soft 404 và 2 URL bị đánh giá là trùng lặp. Nhóm cần xử lý 4 lỗi noindex, xem lại nội dung của các URL soft 404 và xác nhận các canonical/duplicate là đúng chủ đích. Không cần cố đưa cả 13 URL trở lại chỉ mục.

Các số liệu trên là ví dụ minh họa cách tính. Trong vận hành thật, cần ghi rõ nguồn và độ bao phủ của snapshot; báo cáo Page indexing có thể cung cấp danh sách URL mẫu, không nhất thiết là danh sách đầy đủ để đối chiếu mọi URL.

### 10.3. Quyết định hành động

- Nhóm kiểm duyệt rà soát 36 lượt spam mới để xác định mẫu URL và tài khoản liên quan; cải thiện bước chặn trước khi xuất bản.
- Nhóm sản phẩm theo dõi tỷ lệ khiếu nại được chấp nhận để bảo đảm bộ lọc mới không chặn nhầm câu trả lời hữu ích.
- Nhóm SEO sửa bốn URL có noindex ngoài ý muốn, kiểm tra soft 404 và giữ nguyên các URL duplicate/canonical đúng chủ đích.
- Nhóm kỹ thuật bổ sung liên kết nội bộ đến các chủ đề được giữ lại nhưng chưa được phát hiện.
- Sau một cửa sổ đo tiếp theo, các nhóm đối chiếu lại spam tái diễn, crawl coverage, index rate và hiệu quả tìm kiếm.

## 11. Ngưỡng cảnh báo và cách ra quyết định

Không có một tỷ lệ spam tái diễn hoặc tỷ lệ index duy nhất phù hợp với mọi cộng đồng. Một diễn đàn mới mở, một cộng đồng chuyên môn đã có thành viên lâu năm và một nền tảng chia sẻ trang công khai có lưu lượng khác nhau.

Hãy thiết lập ngưỡng dựa trên:

- Baseline của chính website theo từng loại cộng đồng và loại nội dung.
- Số lượng quan sát tối thiểu để tránh cảnh báo từ vài trường hợp nhỏ.
- Mức độ nghiêm trọng của hành vi, ví dụ liên kết lừa đảo hoặc nội dung gây hại cần xử lý ngay dù tỷ lệ thấp.
- Mức biến động bình thường theo ngày trong tuần, mùa vụ và chiến dịch.
- Độ trễ cập nhật của Search Console và lịch chụp dữ liệu nội bộ.

Ví dụ, nhóm có thể tạo cảnh báo khi tỷ lệ spam lọt công khai cao hơn 50% so với baseline 4 tuần trong hai kỳ liên tiếp, với điều kiện có đủ số lượt gửi để so sánh. Đây chỉ là ngưỡng minh họa; nhóm phải hiệu chỉnh bằng dữ liệu thật và mức rủi ro.

| Tín hiệu | Hành động đề xuất |
|---|---|
| Spam attempts tăng nhưng tỷ lệ lọt công khai ổn định hoặc giảm | Kiểm tra năng lực chặn và tải kiểm duyệt; theo dõi mẫu mới. |
| Tỷ lệ lọt công khai tăng rõ rệt | Ưu tiên rà soát bộ lọc, luồng chờ duyệt và chiến dịch spam đang hoạt động. |
| Khiếu nại được chấp nhận tăng sau thay đổi quy tắc | Tạm dừng mở rộng quy tắc, lấy mẫu quyết định và hiệu chỉnh. |
| Crawl coverage giảm trên cohort indexable | Kiểm tra robots, sitemap, liên kết nội bộ, phản hồi máy chủ và khả năng phát hiện URL. |
| Index rate giảm nhưng crawl coverage ổn định | Kiểm tra chất lượng, trùng lặp, canonical và chỉ thị index. |
| Index retention giảm ở nhiều template cùng lúc | Kiểm tra thay đổi nền tảng, robots, canonical, template hoặc sự cố máy chủ theo thời điểm. |
| Số URL công khai tăng nhanh bất thường | Tìm template, tài khoản hoặc luồng tạo trang gây ra tăng trưởng; xác minh nội dung có mục tiêu tìm kiếm. |

Đặt cảnh báo cho cả số tuyệt đối và tỷ lệ. Tỷ lệ 50% trên hai trường hợp chỉ là một trường hợp; số lượng lớn với tỷ lệ thấp vẫn có thể gây ảnh hưởng đáng kể.

## 12. Những sai lầm thường gặp

1. **Đếm số bài bị xóa làm thước đo duy nhất:** số bài bị xóa tăng có thể do spam tăng hoặc do phát hiện tốt hơn. Cần theo dõi tỷ lệ tái phạm và tỷ lệ lọt công khai.
2. **Dùng tổng tài khoản bị khóa làm mẫu số:** tài khoản không có hoạt động gửi lại không có cơ hội quan sát tái phạm. Hãy tách nhóm không hoạt động và nhóm có gửi lại.
3. **Gộp lượt gửi với số tài khoản:** một tài khoản có thể gửi hàng trăm lần; cần báo cáo cả số actor và số event.
4. **Coi mọi nội dung được giữ là nội dung cần index:** nội dung phục vụ thành viên có thể không có mục tiêu tìm kiếm công khai.
5. **Đặt mục tiêu index 100%:** URL duplicate, trang riêng tư, trang lọc hoặc trang ít giá trị có thể được loại khỏi chỉ mục một cách hợp lý.
6. **Coi crawl là index:** Google tải trang không có nghĩa trang sẽ được đưa vào chỉ mục.
7. **Coi index là thứ hạng:** URL được index vẫn có thể không nhận impressions hoặc clicks cho truy vấn mục tiêu.
8. **Dùng robots.txt để thay cho noindex:** nếu cần Google đọc chỉ thị noindex, phải cho phép crawl; robots.txt cũng không bảo vệ dữ liệu riêng tư.
9. **Chỉ kiểm tra bằng truy vấn site:** đây không phải công cụ thống kê đầy đủ hoặc nguồn đo lường chính xác cho cohort. Dùng Search Console và URL Inspection.
10. **Yêu cầu index hàng loạt như một cách sửa:** yêu cầu crawl không bảo đảm index; cần xử lý nguyên nhân chất lượng hoặc kỹ thuật trước.
11. **Cấm IP hoặc thiết bị chỉ dựa trên một tín hiệu:** mạng dùng chung, VPN hoặc thiết bị dùng chung có thể tạo dương tính giả. Kết hợp tín hiệu và có quy trình khiếu nại.
12. **Không lưu lịch sử quyết định:** nếu không có thời điểm, lý do và trạng thái trước/sau, nhóm không thể giải thích vì sao tỷ lệ thay đổi.
13. **Không tính độ trễ dữ liệu:** Search Console và log có cửa sổ cập nhật khác nhau; không so sánh hai snapshot lấy ở thời điểm khác nhau mà không ghi chú.
14. **Không phân loại URL bị loại:** duplicate có canonical đúng là kết quả mong đợi; noindex ngoài ý muốn là lỗi cần sửa. Hai trường hợp không được gộp.

## 13. Checklist vận hành

### Kiểm duyệt và spam tái diễn

- [ ] Đã định nghĩa spam tái diễn theo tài khoản, mẫu nội dung, chiến dịch và spam lọt công khai.
- [ ] Đã ghi thời điểm hành động làm mốc bắt đầu theo dõi.
- [ ] Đã tách tài khoản không hoạt động khỏi nhóm có gửi nội dung sau hành động.
- [ ] Đã thống nhất cửa sổ theo dõi 7/30/90 ngày hoặc cửa sổ phù hợp với cộng đồng.
- [ ] Đã báo cáo riêng số tài khoản, số nội dung và số lượt gửi.
- [ ] Đã phân biệt spam bị chặn với spam đã xuất bản.
- [ ] Đã theo dõi thời gian đến lần tái phạm và thời gian phơi nhiễm.
- [ ] Đã đo khiếu nại được chấp nhận và kiểm tra rủi ro xử lý nhầm.
- [ ] Đã giới hạn dữ liệu cá nhân trong báo cáo và áp dụng quyền truy cập phù hợp.

### Nội dung được giữ lại và lập chỉ mục

- [ ] Đã chuẩn hóa trạng thái giữ nguyên, giữ sau chỉnh sửa, khôi phục, gộp và gỡ.
- [ ] Đã tách quyết định giữ nội dung khỏi quyết định có mục tiêu index.
- [ ] Đã chọn URL chuẩn và loại URL biến thể khỏi mẫu số trùng lặp.
- [ ] Đã kiểm tra giá trị độc lập, quyền công khai và chất lượng nội dung.
- [ ] Đã kiểm tra robots, noindex, canonical, phản hồi và redirect.
- [ ] Đã kiểm tra sitemap và liên kết nội bộ có thể crawl.
- [ ] Đã dùng Page indexing report để theo dõi xu hướng và URL Inspection để chẩn đoán trang cụ thể.
- [ ] Đã ghi nguồn, thời điểm và độ bao phủ của snapshot.
- [ ] Đã phân loại loại trừ hợp lệ và mất index ngoài dự kiến.
- [ ] Đã theo dõi impressions/clicks sau khi URL được index.

### Báo cáo và cải tiến

- [ ] Mỗi chỉ số có tử số, mẫu số, cửa sổ thời gian và định nghĩa rõ.
- [ ] Dashboard hiển thị số tuyệt đối bên cạnh tỷ lệ.
- [ ] Cohort có cùng thời gian theo dõi trước khi so sánh.
- [ ] Ngưỡng cảnh báo dựa trên baseline và có số lượng tối thiểu.
- [ ] Mỗi bất thường có giả thuyết, bằng chứng, người phụ trách và ngày kiểm tra lại.
- [ ] Đã đánh giá tác động phụ lên người dùng hợp lệ sau mỗi thay đổi kiểm duyệt.

## 14. Nguyên tắc cần ghi nhớ

- Đo spam tái diễn theo cohort có cơ hội hoạt động trở lại; không lấy toàn bộ tài khoản từng bị xử lý làm mẫu số một cách máy móc.
- Báo cáo riêng số tài khoản, số lượt gửi, số spam bị chặn và số spam lọt công khai.
- Nội dung được giữ lại không mặc nhiên là URL cần index. Chọn URL có giá trị, có mục tiêu tìm kiếm và được phép công khai.
- Theo dõi riêng khả năng crawl, trạng thái index và hiệu quả tìm kiếm; mỗi trạng thái cần nguồn dữ liệu và cách kiểm tra riêng.
- Đọc lý do not indexed trước khi hành động. Một URL duplicate hoặc noindex có chủ đích có thể là kết quả đúng.
- Đánh giá thay đổi kiểm duyệt cùng tỷ lệ khiếu nại, chất lượng nội dung và trải nghiệm của thành viên hợp lệ.

## Tài liệu tham khảo

- [Google Search Central: Prevent user-generated spam on your site and platform](https://developers.google.com/search/docs/monitor-debug/prevent-abuse) — nhận diện tài khoản spam, kiểm duyệt, hạn chế nội dung mới từ người dùng chưa có uy tín, chỉ index nội dung dành cho Search và giám sát bất thường.
- [Google Search Central: Spam policies for Google Web Search](https://developers.google.com/search/docs/essentials/spam-policies) — các chính sách spam áp dụng cho nội dung xuất hiện trên Google Search, gồm spam do người dùng tạo.
- [Google Search Console Help: Page indexing report](https://support.google.com/webmasters/answer/7440203) — theo dõi URL được phát hiện, crawl, index và lý do loại khỏi chỉ mục.
- [Google Search Console Help: Inspect and troubleshoot a single page](https://support.google.com/webmasters/answer/12482179) — dùng URL Inspection để xem trạng thái index, crawl allowed, page fetch, indexing allowed và canonical Google chọn.
- [Google Search Central: Link best practices for Google](https://developers.google.com/search/docs/crawling-indexing/links-crawlable) — liên kết HTML có href, liên kết nội bộ và thuộc tính ugc/nofollow cho liên kết do người dùng tạo.
