# Ma trận rủi ro

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích mục đích và giới hạn của ma trận rủi ro trong đánh giá rủi ro định tính.
- Xác định khả năng xảy ra và mức độ tác động theo tiêu chí đã thống nhất.
- Xây dựng, đọc và sử dụng ma trận để xếp mức ưu tiên xử lý rủi ro.
- Phân biệt rủi ro vốn có, rủi ro hiện tại và rủi ro còn lại sau xử lý.
- Ghi nhận căn cứ, giả định, người đánh giá và quyết định quản trị để kết quả có thể được rà soát.

## 1. Ma trận rủi ro dùng để làm gì?

Ma trận rủi ro là công cụ biểu diễn mối quan hệ giữa **khả năng xảy ra** của một sự kiện rủi ro và **mức độ tác động** nếu sự kiện đó xảy ra. Mỗi trục được chia thành các mức có định nghĩa. Giao điểm của hai mức cho biết vùng ưu tiên hoặc mức rủi ro theo phương pháp mà tổ chức đã phê duyệt.

Trong quản trị rủi ro an toàn thông tin, ma trận thường được dùng để:

- So sánh các kịch bản rủi ro theo cùng một bộ tiêu chí.
- Xác định vấn đề cần xử lý trước khi phân bổ nguồn lực.
- Truyền đạt kết quả đánh giá cho lãnh đạo và các đơn vị liên quan.
- Theo dõi xu hướng khi khả năng xảy ra hoặc tác động thay đổi.
- Hỗ trợ quyết định xử lý, chấp nhận, chuyển giao hoặc tránh rủi ro.

Ma trận không tự xác định rủi ro nào là chấp nhận được. Kết quả cần được đối chiếu với khẩu vị, giới hạn rủi ro, nghĩa vụ pháp lý, mức độ trọng yếu của tài sản và thẩm quyền ra quyết định. Một điểm số thấp cũng không tự động cho phép bỏ qua một nghĩa vụ bắt buộc hoặc một kịch bản có hậu quả đặc biệt nghiêm trọng.

Ma trận là một phần của quy trình đánh giá định tính. Chất lượng kết quả phụ thuộc vào cách mô tả kịch bản, dữ liệu đầu vào, định nghĩa thang đo, hiểu biết của người đánh giá và cách áp dụng tiêu chí nhất quán.

## 2. Hai trục của ma trận

### 2.1. Khả năng xảy ra

Khả năng xảy ra (likelihood) thể hiện mức độ có thể xuất hiện của một kịch bản rủi ro trong khoảng thời gian hoặc điều kiện được xác định. Người đánh giá cần thống nhất khoảng thời gian, phạm vi hệ thống và giả định trước khi chọn mức.

Ví dụ, câu hỏi “khả năng xảy ra sự cố mất dữ liệu là bao nhiêu?” quá rộng nếu không nêu rõ loại dữ liệu, nguyên nhân, hệ thống, thời gian và điều kiện kiểm soát. Một kịch bản rõ hơn là “khả năng tài khoản quản trị đám mây bị chiếm quyền trong 12 tháng tới, dẫn đến truy cập trái phép vào kho dữ liệu khách hàng”.

Thang đo năm mức dưới đây là ví dụ tham khảo. Tổ chức cần hiệu chỉnh khoảng tần suất theo dữ liệu sự cố, quy mô hoạt động và bối cảnh của mình.

| Mức | Tên mức | Diễn giải tham khảo trong kỳ đánh giá 12 tháng |
|---:|---|---|
| 1 | Hiếm | Khó xảy ra trong điều kiện hiện tại; chưa ghi nhận hoặc chỉ có tiền lệ rất đặc biệt |
| 2 | Ít khả năng | Có thể xảy ra nhưng không thường xuyên; cần một số điều kiện bất lợi cùng xuất hiện |
| 3 | Có thể | Có cơ sở thực tế để dự kiến xảy ra; đã có sự kiện tương tự trong tổ chức hoặc môi trường tương đồng |
| 4 | Nhiều khả năng | Khả năng xảy ra cao; sự kiện tương tự lặp lại hoặc có dấu hiệu rõ ràng cho thấy nguy cơ đang hiện hữu |
| 5 | Gần như chắc chắn | Đang xảy ra, xảy ra thường xuyên hoặc có bằng chứng mạnh cho thấy sẽ xảy ra trong kỳ đánh giá |

Nếu tổ chức có dữ liệu đủ tin cậy, có thể gắn mỗi mức với khoảng xác suất hoặc tần suất cụ thể. Ví dụ, một tổ chức có thể quy định “hiếm” là dưới 5% trong 12 tháng và “gần như chắc chắn” là trên 80%. Các con số này chỉ có ý nghĩa khi cách tính, mẫu dữ liệu và kỳ quan sát được thống nhất; không nên sử dụng các ngưỡng ví dụ như chuẩn chung cho mọi tổ chức.

Khi đánh giá khả năng, cần xem xét:

- Lịch sử sự cố và sự kiện suýt xảy ra trong tổ chức.
- Mức độ phổ biến của mối đe dọa và thông tin tình báo phù hợp.
- Mức độ phơi nhiễm, khả năng tiếp cận và động cơ của tác nhân đe dọa.
- Lỗ hổng, cấu hình, quy trình và năng lực của con người.
- Hiệu lực thực tế của các biện pháp kiểm soát hiện có.
- Những thay đổi sắp tới có thể làm tăng hoặc giảm khả năng xảy ra.

Không có sự cố được ghi nhận không đồng nghĩa với khả năng bằng không. Có thể tổ chức chưa phát hiện được sự kiện, chưa lưu nhật ký đầy đủ hoặc chưa có quy trình báo cáo. Cần phân biệt “không có bằng chứng về sự kiện” với “có bằng chứng cho thấy sự kiện khó xảy ra”.

### 2.2. Mức độ tác động

Mức độ tác động (impact) thể hiện hậu quả đối với tổ chức nếu kịch bản xảy ra. Trong an toàn thông tin, hậu quả thường được xem xét theo tính bảo mật, toàn vẹn và sẵn sàng của thông tin hoặc dịch vụ. Tùy bối cảnh, cần tính thêm tác động pháp lý, quyền riêng tư, tài chính, vận hành, hợp đồng, uy tín và an toàn con người.

| Mức | Tên mức | Diễn giải tham khảo |
|---:|---|---|
| 1 | Không đáng kể | Ảnh hưởng nhỏ, cục bộ; xử lý bằng nguồn lực thông thường, không làm gián đoạn đáng kể hoạt động |
| 2 | Nhẹ | Gián đoạn hoặc sai lệch giới hạn; cần xử lý bổ sung nhưng mục tiêu chính vẫn được duy trì |
| 3 | Đáng kể | Ảnh hưởng rõ đến một quy trình hoặc nhóm khách hàng; cần phối hợp nhiều bộ phận và có thể phát sinh chi phí hoặc nghĩa vụ báo cáo |
| 4 | Nghiêm trọng | Gián đoạn dịch vụ quan trọng, mất hoặc lộ lượng dữ liệu đáng kể, thiệt hại tài chính lớn hoặc ảnh hưởng rộng đến khách hàng và đối tác |
| 5 | Thảm họa | Đe dọa hoạt động trọng yếu hoặc sự tồn tại của tổ chức; gây hậu quả pháp lý, tài chính, uy tín hoặc an toàn con người ở mức đặc biệt nghiêm trọng |

Định nghĩa trên cần được cụ thể hóa theo quy mô và khả năng chịu đựng của tổ chức. Có thể xác định ngưỡng bằng thời gian gián đoạn, số lượng bản ghi, số khách hàng bị ảnh hưởng, giá trị thiệt hại, phạm vi địa lý, mức độ vi phạm hợp đồng hoặc thời gian phục hồi. Không nên đưa ra ngưỡng số học nếu chưa có căn cứ và chưa được phê duyệt.

Khi một kịch bản có nhiều loại hậu quả, hãy đánh giá từng chiều tác động. Ví dụ, một sự cố có thể ảnh hưởng nhẹ đến tính sẵn sàng nhưng gây hậu quả nghiêm trọng về quyền riêng tư. Cần dùng quy tắc đã thống nhất, thường là lấy chiều tác động cao nhất có căn cứ hoặc áp dụng quy tắc riêng cho rủi ro đặc thù. Không nên lấy trung bình các chiều để làm giảm một hậu quả nghiêm trọng.

### 2.3. Chọn kỳ đánh giá và phạm vi

Khả năng xảy ra phải gắn với một kỳ đánh giá, chẳng hạn 12 tháng, vòng đời dự án hoặc thời hạn hợp đồng. Kỳ đánh giá cần phù hợp với quyết định đang được xem xét. Rủi ro của một dự án kéo dài ba tháng có thể cần kỳ đánh giá theo toàn bộ dự án; rủi ro vận hành thường xuyên có thể dùng chu kỳ hằng năm và rà soát khi có thay đổi lớn.

Không so sánh trực tiếp điểm khả năng của hai đánh giá nếu một bên dùng kỳ ba tháng và bên kia dùng kỳ ba năm mà không điều chỉnh. Tương tự, cần xác định phạm vi tài sản, đơn vị, địa điểm, dữ liệu và dịch vụ nằm trong đánh giá để tránh kết luận dựa trên các phạm vi khác nhau.

## 3. Ví dụ ma trận năm nhân năm

Ma trận dưới đây minh họa một cách kết hợp hai trục. Điểm tham chiếu được tính bằng mức khả năng nhân với mức tác động. Các khoảng điểm và nhãn mức rủi ro là quy ước của ví dụ, cần được tổ chức phê duyệt và hiệu chỉnh.

| Khả năng \ Tác động | 1 - Không đáng kể | 2 - Nhẹ | 3 - Đáng kể | 4 - Nghiêm trọng | 5 - Thảm họa |
|---|---:|---:|---:|---:|---:|
| 5 - Gần như chắc chắn | 5 - TB | 10 - Cao | 15 - Cao | 20 - Rất cao | 25 - Rất cao |
| 4 - Nhiều khả năng | 4 - Thấp | 8 - TB | 12 - Cao | 16 - Cao | 20 - Rất cao |
| 3 - Có thể | 3 - Thấp | 6 - TB | 9 - TB | 12 - Cao | 15 - Cao |
| 2 - Ít khả năng | 2 - Thấp | 4 - Thấp | 6 - TB | 8 - TB | 10 - Cao |
| 1 - Hiếm | 1 - Thấp | 2 - Thấp | 3 - Thấp | 4 - Thấp | 5 - TB |

Quy ước mức trong ví dụ:

| Điểm tham chiếu | Mức | Cách hiểu và hướng xử lý tham khảo |
|---:|---|---|
| 1-4 | Thấp | Theo dõi trong hoạt động thường kỳ; duy trì kiểm soát và rà soát khi có thay đổi |
| 5-9 | Trung bình (TB) | Xác định biện pháp cải thiện phù hợp; theo dõi theo chu kỳ được quy định |
| 10-16 | Cao | Lập kế hoạch xử lý có chủ sở hữu và thời hạn; báo cáo quản lý theo thẩm quyền |
| 17-25 | Rất cao | Ưu tiên xử lý khẩn; cân nhắc hạn chế hoạt động và trình cấp có thẩm quyền quyết định |

Ma trận này là ví dụ để minh họa phương pháp. Một tổ chức có thể chọn ngưỡng khác, chẳng hạn xếp mức nghiêm trọng hơn cho một số loại tác động hoặc đặt giới hạn riêng cho dịch vụ trọng yếu. Cần ghi rõ phiên bản ma trận, cách tính và quy tắc ngoại lệ trong phương pháp đánh giá rủi ro.

**Lưu ý về điểm số:** phép nhân hai mức thứ bậc tạo ra điểm tham chiếu để phân nhóm, không tạo ra xác suất hay thiệt hại chính xác. Điểm 20 không có nghĩa rủi ro lớn gấp đôi điểm 10. Không nên dùng điểm số như một đại lượng tài chính hoặc xác suất thống kê nếu chưa có mô hình định lượng phù hợp.

## 4. Cách đánh giá và đặt một kịch bản lên ma trận

### Bước 1: Mô tả kịch bản rủi ro

Một kịch bản nên thể hiện được nguyên nhân hoặc mối đe dọa, sự kiện và hậu quả. Có thể dùng cấu trúc:

**Do [nguyên nhân/điều kiện], [sự kiện] có thể xảy ra, dẫn đến [hậu quả đối với mục tiêu, tài sản hoặc dịch vụ].**

Ví dụ: “Do tài khoản quản trị đám mây không bật xác thực đa yếu tố và quyền truy cập chưa được rà soát, kẻ tấn công có thể chiếm quyền tài khoản, truy cập kho dữ liệu khách hàng và làm lộ thông tin cá nhân.”

Mô tả quá chung như “rủi ro an ninh mạng” không đủ để đánh giá. Một nhóm có thể chứa nhiều kịch bản với khả năng và tác động khác nhau; cần tách chúng khi việc gộp làm mất thông tin cần cho quyết định.

### Bước 2: Xác định bối cảnh và kiểm soát hiện có

Ghi nhận tài sản, chủ sở hữu, quy trình, môi trường, phạm vi dữ liệu, mối đe dọa và lỗ hổng liên quan. Liệt kê các kiểm soát đã triển khai và bằng chứng cho thấy chúng đang hoạt động. Ví dụ, có chính sách xác thực đa yếu tố chưa đủ chứng minh tất cả tài khoản quản trị đã bật và được giám sát.

Phân biệt kiểm soát được thiết kế với kiểm soát đang vận hành. Nếu chưa có bằng chứng về hiệu lực, không nên giảm điểm khả năng chỉ dựa trên việc kiểm soát được ghi trong tài liệu.

### Bước 3: Đánh giá khả năng xảy ra

So sánh kịch bản với định nghĩa từng mức, xem xét dữ liệu sự cố, tình báo mối đe dọa, mức phơi nhiễm và hiệu lực kiểm soát. Ghi lại lý do chọn mức, nguồn thông tin và các giả định quan trọng.

Nếu dữ liệu không đầy đủ, nêu rõ độ bất định. Có thể chọn mức thận trọng hơn khi hậu quả tiềm tàng cao hoặc dùng khoảng mức để yêu cầu xác minh bổ sung. Không nên tạo cảm giác chính xác giả tạo bằng cách gán một con số mà không có căn cứ.

### Bước 4: Đánh giá tác động

Xem xét hậu quả nếu kịch bản xảy ra theo các chiều phù hợp: bảo mật, toàn vẹn, sẵn sàng, quyền riêng tư, pháp lý, tài chính, vận hành, hợp đồng, uy tín và an toàn con người. Ghi nhận phạm vi, thời gian, nhóm chịu ảnh hưởng và khả năng phục hồi.

Đánh giá dựa trên hậu quả hợp lý có thể xảy ra trong bối cảnh cụ thể. Không mặc định chọn hậu quả tồi tệ nhất có thể tưởng tượng, nhưng cũng không bỏ qua hậu quả nghiêm trọng có căn cứ chỉ vì chưa từng xảy ra.

### Bước 5: Xác định mức và vị trí trên ma trận

Đối chiếu hai mức đã chọn với ma trận, ghi lại điểm tham chiếu và nhãn mức rủi ro. Nếu có quy tắc ưu tiên riêng, chẳng hạn tác động đến an toàn con người hoặc vi phạm nghĩa vụ bắt buộc, áp dụng quy tắc đó và ghi rõ lý do điều chỉnh.

### Bước 6: Đối chiếu khẩu vị và quyết định xử lý

So sánh mức rủi ro với khẩu vị và giới hạn đã phê duyệt. Chọn cách xử lý phù hợp: giảm thiểu, tránh, chuyển giao hoặc chấp nhận trong phạm vi thẩm quyền. Mức rủi ro trên ma trận là đầu vào cho quyết định; quyết định cuối cùng cần xem xét chi phí, lợi ích, khả năng kiểm soát, nghĩa vụ và các yếu tố định tính khác.

### Bước 7: Ghi nhận và rà soát

Lưu kết quả, căn cứ, người đánh giá, người rà soát, ngày đánh giá, quyết định và hành động. Rà soát lại khi kiểm soát thay đổi, có sự cố, xuất hiện thông tin mới hoặc bối cảnh hoạt động thay đổi đáng kể.

## 5. Rủi ro vốn có, hiện tại và còn lại

Ma trận có thể được sử dụng ở các thời điểm khác nhau trong đánh giá rủi ro. Cần ghi rõ điểm đang thể hiện trạng thái nào để người đọc không so sánh nhầm.

| Trạng thái | Cách hiểu | Câu hỏi đánh giá |
|---|---|---|
| Rủi ro vốn có (inherent risk) | Mức rủi ro trước khi tính đến các kiểm soát đang áp dụng | Nếu chưa có các kiểm soát liên quan, kịch bản có khả năng xảy ra và tác động thế nào? |
| Rủi ro hiện tại (current risk) | Mức rủi ro trong điều kiện thực tế, có xét các kiểm soát hiện có và hiệu lực của chúng | Với các kiểm soát đang vận hành, mức rủi ro hiện tại là bao nhiêu? |
| Rủi ro còn lại (residual risk) | Mức rủi ro còn tồn tại sau khi các biện pháp xử lý đã được thực hiện | Sau xử lý và kiểm chứng kiểm soát, rủi ro còn lại ở mức nào? |
| Rủi ro mục tiêu (target risk) | Mức rủi ro dự kiến đạt được khi kế hoạch xử lý hoàn tất | Nếu các biện pháp dự kiến được thực hiện đúng, mức rủi ro sẽ giảm đến đâu? |

Rủi ro mục tiêu là dự kiến, không phải kết quả đã đạt. Chỉ chuyển sang trạng thái rủi ro còn lại sau khi biện pháp đã được triển khai và có bằng chứng phù hợp về hiệu lực. Nếu một kiểm soát chỉ giảm khả năng xảy ra mà không làm thay đổi hậu quả khi sự kiện xảy ra, không nên tùy tiện hạ mức tác động. Ngược lại, biện pháp khôi phục hoặc giảm phạm vi dữ liệu bị ảnh hưởng có thể làm thay đổi tác động nếu có căn cứ.

### Ví dụ đánh giá trước và sau kiểm soát

Một kho dữ liệu khách hàng được truy cập qua tài khoản quản trị đám mây. Trước khi xem xét các kiểm soát, nhóm đánh giá khả năng chiếm quyền là mức 4 và tác động lộ dữ liệu là mức 5. Điểm tham chiếu vốn có là 20, thuộc vùng rất cao theo ma trận ví dụ.

Tổ chức triển khai xác thực đa yếu tố bắt buộc, quyền truy cập tối thiểu, cảnh báo đăng nhập bất thường và quy trình thu hồi tài khoản. Sau khi kiểm tra bằng chứng vận hành, nhóm đánh giá khả năng còn mức 3. Vì dữ liệu vẫn có thể gây hậu quả nghiêm trọng nếu bị lộ, tác động vẫn ở mức 5. Điểm tham chiếu hiện tại là 15, thuộc vùng cao.

Kế hoạch tiếp theo bổ sung phân đoạn dữ liệu và mã hóa, đồng thời kiểm thử quy trình phát hiện, cô lập và ứng phó. Nếu các biện pháp này được triển khai, kiểm chứng và chứng minh có thể giảm phạm vi ảnh hưởng, tổ chức mới xem xét lại mức tác động. Không được ghi điểm mục tiêu như thể kiểm soát đã hoạt động.

## 6. Cách xử lý các trường hợp đặc biệt

### 6.1. Tác động rất nghiêm trọng nhưng khả năng thấp

Một kịch bản hiếm vẫn có thể cần ưu tiên cao nếu có thể gây hậu quả thảm họa, vi phạm nghĩa vụ quan trọng hoặc đe dọa an toàn con người. Ma trận số học có thể xếp kịch bản này thấp hơn cảm nhận quản trị. Vì vậy, cần có quy tắc nâng mức hoặc tiêu chí bắt buộc báo cáo cho các loại hậu quả đặc biệt.

Ví dụ, khả năng mất dữ liệu định danh của một nhóm nhỏ có thể được đánh giá thấp, nhưng nếu dữ liệu liên quan đến đối tượng dễ bị tổn thương hoặc có nghĩa vụ pháp lý đặc biệt thì cần áp dụng tiêu chí tác động và báo cáo riêng.

### 6.2. Dữ liệu thiếu hoặc đánh giá chưa chắc chắn

Ghi rõ dữ liệu còn thiếu, mức tin cậy và tác động của bất định đến kết quả. Có thể yêu cầu kiểm kê, kiểm thử, rà soát cấu hình, thu thập số liệu hoặc phỏng vấn thêm chủ sở hữu. Với rủi ro có hậu quả cao, cần xem xét biện pháp tạm thời trong khi xác minh.

### 6.3. Bất đồng giữa người đánh giá

Người đánh giá có thể chọn mức khác nhau do kinh nghiệm, giả định hoặc cách hiểu tiêu chí. Hãy so sánh căn cứ và đối chiếu từng định nghĩa thay vì lấy trung bình các mức. Nếu chưa thống nhất, ghi nhận khoảng đánh giá, lý do bất đồng và chuyển người có thẩm quyền hoặc hội đồng đánh giá xem xét.

### 6.4. Nhiều rủi ro cùng một nguyên nhân

Một lỗ hổng có thể tạo ra nhiều kịch bản, hoặc nhiều tài sản có thể cùng chịu ảnh hưởng từ một sự kiện. Cần tránh đếm trùng khi tổng hợp danh mục. Đồng thời, không gộp các kịch bản khác nhau đến mức che khuất chủ sở hữu, hậu quả hoặc biện pháp xử lý riêng.

### 6.5. Rủi ro thay đổi theo thời gian

Điểm đánh giá chỉ phản ánh thông tin tại thời điểm và phạm vi đã ghi nhận. Một hệ thống mới đưa vào Internet, một nhà cung cấp thay đổi kiến trúc hoặc một lỗ hổng mới được công bố có thể làm khả năng xảy ra thay đổi nhanh. Cần rà soát ngoài lịch định kỳ khi có sự kiện kích hoạt.

## 7. Vai trò và trách nhiệm

Việc đánh giá có thể cần nhiều chuyên môn, nhưng trách nhiệm cần được phân định rõ.

| Vai trò | Trách nhiệm trong việc sử dụng ma trận |
|---|---|
| Chủ sở hữu rủi ro | Chịu trách nhiệm về kịch bản, căn cứ đánh giá, kế hoạch xử lý và đề xuất chấp nhận rủi ro |
| Chủ sở hữu tài sản hoặc quy trình | Cung cấp thông tin về giá trị, mức độ trọng yếu, phụ thuộc và hậu quả nghiệp vụ |
| Nhóm an toàn thông tin/quản lý rủi ro | Hướng dẫn tiêu chí, hỗ trợ phân tích, kiểm tra tính nhất quán và tổng hợp danh mục |
| Nhóm kỹ thuật/vận hành | Cung cấp bằng chứng về cấu hình, lỗ hổng, nhật ký, kiểm soát và khả năng phục hồi |
| Lãnh đạo có thẩm quyền | Phê duyệt cách xử lý hoặc chấp nhận rủi ro trong phạm vi được giao; quyết định các trường hợp vượt thẩm quyền |
| Kiểm toán nội bộ | Đánh giá độc lập về phương pháp, bằng chứng và việc tuân thủ quy trình |

Người hỗ trợ chấm điểm không mặc nhiên là người chịu trách nhiệm về rủi ro. Chủ sở hữu rủi ro cần xác nhận kết quả và chịu trách nhiệm về đề xuất xử lý. Việc phê duyệt phải tuân theo thẩm quyền đã được tổ chức quy định.

## 8. Hồ sơ đánh giá cần lưu

Một bản ghi đánh giá nên đủ thông tin để người khác hiểu vì sao rủi ro được đặt ở vị trí đó trên ma trận và quyết định nào đã được đưa ra.

| Trường thông tin | Nội dung |
|---|---|
| Mã rủi ro và tên kịch bản | Định danh duy nhất, mô tả nguyên nhân - sự kiện - hậu quả |
| Mục tiêu, tài sản và phạm vi | Quy trình, hệ thống, dữ liệu, đơn vị và kỳ đánh giá |
| Chủ sở hữu rủi ro | Cá nhân hoặc vai trò chịu trách nhiệm |
| Kiểm soát hiện có | Kiểm soát liên quan và bằng chứng về hiệu lực |
| Mức khả năng | Điểm, định nghĩa được áp dụng và căn cứ |
| Mức tác động | Điểm theo từng chiều và quy tắc chọn mức tổng hợp |
| Điểm và vùng ma trận | Điểm tham chiếu, nhãn mức và mọi quy tắc nâng mức |
| Trạng thái rủi ro | Vốn có, hiện tại, mục tiêu hoặc còn lại |
| Giả định và độ tin cậy | Dữ liệu thiếu, bất định và giới hạn đánh giá |
| Quyết định xử lý | Biện pháp, người phê duyệt, thời hạn và nguồn lực |
| Ngày rà soát | Thời điểm đánh giá, người rà soát và sự kiện cần đánh giá lại |

Hồ sơ phải liên kết được với bằng chứng như báo cáo sự cố, kết quả kiểm thử, nhật ký, biên bản phỏng vấn, cấu hình, kết quả rà soát quyền hoặc tài liệu phê duyệt. Không cần sao chép toàn bộ bằng chứng vào bản ghi nếu có thể tham chiếu đến nơi lưu trữ được kiểm soát.

## 9. Những sai lầm thường gặp

- **Mô tả rủi ro quá chung:** không thể xác định rõ khả năng và hậu quả của một kịch bản cụ thể.
- **Không thống nhất kỳ đánh giá:** làm cho các mức khả năng giữa những rủi ro không thể so sánh.
- **Dùng cảm nhận thay cho căn cứ:** chấm điểm theo trực giác mà không giải thích dữ liệu, giả định hoặc kiểm soát.
- **Coi điểm nhân là phép đo chính xác:** diễn giải điểm tham chiếu như xác suất hoặc giá trị thiệt hại thực tế.
- **Lấy trung bình các chiều tác động:** có thể che khuất hậu quả nghiêm trọng về quyền riêng tư, pháp lý hoặc an toàn con người.
- **Giảm điểm vì có chính sách:** chưa kiểm tra kiểm soát có được triển khai và vận hành hiệu quả hay không.
- **Đồng nhất rủi ro mục tiêu với rủi ro còn lại:** ghi nhận lợi ích của kế hoạch chưa thực hiện như kết quả đã đạt.
- **Bỏ qua ngoại lệ:** để kịch bản hậu quả đặc biệt nghiêm trọng bị xếp thấp chỉ vì khả năng được đánh giá thấp.
- **Không cập nhật đánh giá:** tiếp tục dùng điểm cũ sau khi tài sản, mối đe dọa hoặc kiểm soát đã thay đổi.
- **Để ma trận tự quyết định:** không đối chiếu khẩu vị, nghĩa vụ, thẩm quyền và bối cảnh nghiệp vụ.

## 10. Bài tập tự kiểm tra

**Tình huống:** Một hệ thống quản lý hồ sơ nhân sự lưu thông tin định danh, hợp đồng và dữ liệu lương. Hệ thống có xác thực đa yếu tố cho quản trị viên, nhưng một số tài khoản nghiệp vụ dùng chung chưa được rà soát trong sáu tháng. Nhật ký truy cập được lưu nhưng chưa có cảnh báo tự động. Đơn vị nhân sự cần hệ thống hoạt động liên tục để trả lương đúng hạn.

Hãy thực hiện các yêu cầu sau:

1. Viết một kịch bản rủi ro theo cấu trúc nguyên nhân, sự kiện và hậu quả.
2. Chọn kỳ đánh giá và xác định dữ liệu cần thu thập trước khi chấm khả năng xảy ra.
3. Đánh giá tác động theo bảo mật, toàn vẹn, sẵn sàng và các nghĩa vụ liên quan.
4. Dùng ma trận ví dụ trong bài để xác định điểm tham chiếu; giải thích căn cứ cho từng mức.
5. Đề xuất biện pháp xử lý và chỉ rõ yếu tố nào có thể làm thay đổi khả năng hoặc tác động.
6. Xác định chủ sở hữu rủi ro, người phê duyệt và thời điểm cần đánh giá lại.

Một lời giải có chất lượng cần xem xét quyền của tài khoản dùng chung, nhật ký và khả năng phát hiện, quy trình trả lương, mức độ nhạy cảm của dữ liệu, hậu quả nếu dữ liệu bị sửa hoặc lộ và khả năng phục hồi. Việc bật xác thực đa yếu tố cho quản trị viên là một kiểm soát hữu ích nhưng không đủ để kết luận toàn hệ thống có rủi ro thấp. Kết quả cuối cùng phải ghi rõ giả định và bằng chứng còn thiếu.

## Kết luận

Ma trận rủi ro giúp tổ chức phân loại và so sánh các kịch bản dựa trên khả năng xảy ra và mức độ tác động theo tiêu chí đã thống nhất. Để kết quả có giá trị, người đánh giá cần mô tả kịch bản rõ ràng, chọn kỳ đánh giá phù hợp, sử dụng bằng chứng về mối đe dọa và kiểm soát, ghi nhận bất định và đối chiếu kết quả với khẩu vị cùng thẩm quyền. Ma trận hỗ trợ ưu tiên và trao đổi quyết định; việc xử lý rủi ro vẫn cần xét đến bối cảnh, nghĩa vụ và trách nhiệm quản trị của tổ chức.
