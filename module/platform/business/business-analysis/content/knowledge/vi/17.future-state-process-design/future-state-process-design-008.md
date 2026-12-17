# Định nghĩa vai trò, năng lực và cách vận hành trong tương lai

Một mô hình To-Be có đường đi đúng vẫn chưa đủ để vận hành. Cần biết ai nhận việc, người đó phải làm được gì, có đủ thời gian không, lấy dữ liệu ở đâu và xử lý thế nào khi điều kiện bình thường không còn. Nếu những nội dung này bị để ngoài thiết kế, quy trình có thể trông rõ trên sơ đồ nhưng công việc thực tế vẫn bị treo ở điểm bàn giao.

BA cần nối mô hình quy trình với mô tả vai trò, quyền, năng lực và cách tổ chức công việc hằng ngày. Thiết kế phải phân biệt điều đã được quy định với trách nhiệm đang đề xuất, đồng thời có bằng chứng cho mức sẵn sàng trước khi đưa vào sử dụng.

Bài học dùng tình huống kiểm tra, phân luồng phiếu giả lập. Tên nhóm trách nhiệm, tải công việc và giả định nguồn lực được thêm để luyện thiết kế, không phải cơ cấu nhân sự hoặc chính sách thực tế của một tổ chức.

## 1. Phân biệt vai trò, người, quyền và năng lực

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Vai trò | Nhóm trách nhiệm nào phải được thực hiện? | Kiểm tra hồ sơ, phân công, xử lý theo cấp duyệt |
| Người/đơn vị thực hiện | Ai cụ thể sẽ đảm nhiệm trong phạm vi vận hành? | Danh sách người được ánh xạ theo dữ liệu tổ chức đã xác nhận |
| Quyền | Được phép thực hiện hành động nào, trên đối tượng và điều kiện nào? | Được duyệt phiếu trong miền ngưỡng và phạm vi phù hợp |
| Năng lực thực hiện | Cần biết và làm được gì để hoàn thành đúng? | Hiểu điều kiện tiền, kiểm tra chứng từ, xử lý trường hợp chưa xác minh |
| Năng lực xử lý | Có bao nhiêu thời gian và khả năng phục vụ lượng việc đến? | Phút sẵn có, phút phục vụ/lượt, tải theo từng nhánh |

Một người có thể đảm nhiệm nhiều vai trò nếu phù hợp quy định và có đủ năng lực. Một vai trò cũng có thể do nhiều người đảm nhiệm theo cách phân công đã xác nhận. Không suy ra số người từ số lane trên BPMN.

Có kỹ năng không tự tạo thẩm quyền. Biết cách xử lý trên hệ thống không đồng nghĩa được duyệt mọi phiếu. Có quyền cũng chưa chứng minh đủ năng lực hoặc đủ thời gian để phục vụ lượng việc dự kiến.

## 2. Giữ nguyên nền tảng nghiệp vụ

Quy tắc giả lập được cung cấp:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, tên người dùng, phạm vi từng vai trò, quyền duyệt thay, lịch làm việc, SLA hoặc tiêu chí duyệt cuối cùng.

Thiết kế vận hành không được lấp những khoảng trống này bằng mặc định. Ví dụ không tự chuyển phiếu từ 20 triệu cho trưởng bộ phận khi giám đốc bận. Không chọn sẵn giám đốc cho phiếu 25 triệu thiếu chứng từ rồi mới trả bổ sung.

Nếu chưa có người được ánh xạ phù hợp, cần một cách ghi nhận và xử lý vấn đề được xác nhận; chưa đủ căn cứ chuyển cho cấp khác. Cách xử lý vắng mặt hoặc ủy quyền là câu hỏi khảo sát, không phải quyền ngầm do sơ đồ tạo ra.

## 3. Xác định các nhóm trách nhiệm To-Be

Thay vì bắt đầu bằng chức danh mới, hãy liệt kê những công việc cần có người/hệ thống chịu trách nhiệm. Sau đó mới ánh xạ vào cơ cấu thực tế.

| Nhóm trách nhiệm trong bản thảo | Kết quả cần bảo đảm | Nội dung chưa tự xác định |
|---|---|---|
| Tiếp nhận và kiểm tra tiền | Nhận đúng lượt, kiểm tra số nguyên dương trước đi tiếp | Người, bộ phận hoặc mức tự động hóa cụ thể |
| Kiểm tra chứng từ | Phân biệt đủ, thiếu và chưa xác minh | Danh mục và nguồn xác nhận thực tế |
| Phân luồng và giao việc | Chỉ chọn cấp sau khi đủ điều kiện, giao tới người phù hợp | Quyền phân công lại và cơ chế ánh xạ cụ thể |
| Thực hiện theo cấp duyệt | Trưởng bộ phận hoặc giám đốc theo ngưỡng đã cho | Tiêu chí chấp thuận cuối cùng và người dùng cụ thể |
| Theo dõi vận hành | Nhìn thấy công việc đang chờ, sai lệch và bàn giao còn mở | Ai có trách nhiệm phản ứng, theo lịch và điều kiện nào |
| Quản lý quy tắc/dữ liệu liên quan | Dùng đúng phiên bản, làm rõ thay đổi ảnh hưởng quy trình | Người có quyền quyết định và cách quản lý thay đổi |
| Hỗ trợ sự cố | Phân biệt sự cố hệ thống với kết quả nghiệp vụ, giữ dấu vết | Đầu mối, mức hỗ trợ và đường xử lý thực tế |

Đây là các nhóm trách nhiệm thiết kế, chưa phải đề xuất bắt buộc lập bảy vị trí nhân sự. Có thể một người/hệ thống tham gia nhiều nhóm, nhưng cần kiểm tra quyền, tải và yêu cầu độc lập nếu có.

Trách nhiệm quản lý quy tắc cũng khác quyền duyệt phiếu. Người sửa cấu hình hoặc hỗ trợ kỹ thuật không tự có quyền ra quyết định nghiệp vụ cuối cùng.

## 4. Viết mô tả vai trò đủ để giao việc

Một mô tả vai trò nên tập trung vào kết quả và ranh giới, không chỉ liệt kê thao tác trên màn hình.

| Nội dung | Câu hỏi phải trả lời |
|---|---|
| Mục đích | Vai trò tồn tại để bảo đảm kết quả nào? |
| Phạm vi | Nhận loại việc nào và trong điều kiện nào? |
| Đầu vào | Cần thông tin, trạng thái và bằng chứng gì trước khi bắt đầu? |
| Công việc | Phải thực hiện và ghi nhận những gì? |
| Đầu ra | Bàn giao cho ai/cái gì, với trạng thái và dữ liệu nào? |
| Quyền | Được làm gì và điều gì còn cần xác nhận? |
| Ngoại lệ | Khi thiếu dữ liệu, không có người phù hợp hoặc có sự cố thì báo/ghi nhận thế nào? |
| Năng lực | Phải hiểu, thực hiện và nhận diện được những tình huống nào? |
| Dữ liệu vận hành | Mốc nhận, bắt đầu, hoàn tất hoặc chuyển tiếp cần giữ là gì? |

### Ví dụ mô tả nhóm kiểm tra chứng từ

**Mục đích:** tạo kết quả kiểm tra có căn cứ để quyết định phiếu được đi tới chọn cấp hay phải trả bổ sung.

**Đầu vào:** lượt đã có tiền hợp lệ; hồ sơ và danh mục áp dụng được xác nhận. Nếu chưa có danh mục, vai trò chưa thể được hướng dẫn đầy đủ chỉ bằng câu “kiểm tra đủ chứng từ”.

**Đầu ra:** đủ, thiếu hoặc chưa xác minh được, kèm thông tin cần truy vết theo thiết kế dữ liệu. Thiếu thì trả bổ sung trước chọn cấp. Chưa xác minh không được mặc định là đủ.

**Ranh giới:** nhóm này không tự tạo quyền duyệt thay hoặc tiêu chí chấp thuận cuối cùng. Người thực hiện cụ thể và quyền thao tác phải được xác nhận.

**Năng lực cần chứng minh:** dùng đúng danh mục, phân biệt thiếu với lỗi tra cứu, ghi đúng kết quả và bàn giao theo điều kiện. Không chỉ xác nhận “đã đọc hướng dẫn”.

## 5. Làm rõ trách nhiệm ở điểm bàn giao

Nhiều khoảng chờ không nằm trong một tác vụ mà ở chỗ một bên đã coi là xong nhưng bên tiếp theo chưa nhận được việc đủ điều kiện. Một điểm bàn giao cần có:

- Điều kiện cho phép chuyển.
- Dữ liệu/phiên bản được chuyển.
- Người hoặc hàng đợi nhận theo quy định đã xác nhận.
- Trạng thái và mốc thời gian.
- Cách nhận biết giao thành công, chưa giao được hoặc giao sai.
- Trách nhiệm xử lý khi không khớp hoặc bị trả lại.

Ví dụ bàn giao tới cấp duyệt phải có tiền hợp lệ và chứng từ đủ trước. Kết quả chọn cấp cần dựa vào số tiền tại thời điểm áp dụng, không dựa một bản sao cũ không rõ phiên bản.

“Đã phân công” khác “người nhận đã bắt đầu”. Nếu muốn đo chờ sau phân công, cả hai mốc cần liên kết với cùng lần phân công. Một end “Đã phân công” ở mô hình phân luồng không tự tạo mốc bắt đầu của process tiếp theo.

Có thể dùng ma trận trách nhiệm như người thực hiện, người chịu trách nhiệm kết quả, bên cần tham vấn và bên cần được thông tin. Nếu dùng các ký hiệu R/A/C/I, nhóm phải thống nhất nghĩa và ánh xạ thật. Ma trận không tự cấp quyền duyệt hoặc thay thế quy tắc ngưỡng.

Một ô “A” mơ hồ cho nhiều chức danh không giải quyết được ai quyết định khi có vướng mắc. Phải xác nhận trách nhiệm theo cơ cấu thực tế thay vì điền tên cho đủ bảng.

## 6. Xây ma trận năng lực và bằng chứng sẵn sàng

Năng lực nên được mô tả bằng điều có thể quan sát. “Có kinh nghiệm” hoặc “biết hệ thống” chưa cho biết người đó xử lý được tình huống nào.

| Năng lực | Hành vi cần quan sát | Bằng chứng thực hành có thể dùng |
|---|---|---|
| Hiểu quy tắc đầu vào | Chặn 0, số âm và số dương không nguyên trước chọn cấp | Giải thích và xử lý ca mẫu |
| Hiểu điều kiện hồ sơ | Trả phiếu thiếu trước chọn cấp, không mặc định đủ khi chưa xác minh | Ca đủ/thiếu/lỗi tra cứu với danh mục đã xác nhận |
| Phân luồng | Đưa đúng mốc 20 triệu tới giám đốc khi đủ điều kiện | Ca 19.999.999, 20.000.000 và 20.000.001 đồng |
| Giao nhận | Chọn đúng lượt, người/hàng đợi và giữ dấu vết | Tình huống có nhiều lượt của cùng phiếu |
| Xử lý thay đổi | Nhận diện dữ liệu mới làm căn cứ cũ không còn phù hợp | Ca số tiền đổi từ 19 lên 20 triệu trước thao tác |
| Theo dõi vận hành | Phân biệt đã phân công, đang chờ, bắt đầu và chưa đủ dữ liệu | Bài đọc nhật ký và tuổi chờ mở |
| Nhận diện giới hạn quyền | Không tự duyệt thay hoặc đổi cấp khi chưa có quy định | Tình huống người có thẩm quyền chưa sẵn có |

Các ca trên có đáp án theo quy tắc hoặc chỉ ra điều phải hỏi thêm. Tiêu chí sẵn sàng tổng thể, phạm vi đào tạo và cách xác nhận cần được thống nhất cho môi trường thực tế, không tự tạo một chứng chỉ hoặc ngưỡng điểm bắt buộc cho tổ chức.

Nếu quy trình thay đổi, cần cập nhật hướng dẫn, dữ liệu mẫu và bằng chứng năng lực liên quan. Không chỉ gửi lại sơ đồ mới rồi coi mọi người đã có thể vận hành.

Cũng không dùng một sai lệch cá biệt để kết luận thiếu năng lực cá nhân. Cần kiểm tra hướng dẫn, dữ liệu, quyền, giao diện, phiên bản và tải công việc trước khi xác định nguyên nhân.

## 7. Kiểm tra năng lực xử lý và nguồn lực chia sẻ

Năng lực thực hiện đúng cần đi cùng đủ thời gian phục vụ. Một cách ước lượng đơn giản là:

> Tải phút trong kỳ = tổng của số lượt từng loại × phút phục vụ mỗi lượt.

So tải đó với phút thực sự sẵn có cho cùng công việc. Không dùng toàn bộ thời gian trên lịch nếu người thực hiện còn nhiệm vụ khác.

### Ví dụ nhu cầu giả lập trong một giờ

Có 24 lượt vào, bao gồm cả lượt bổ sung nếu có trong giờ. Hai lượt không đạt điều kiện tiền, còn 22 lượt cần kiểm tra chứng từ. Bốn lượt thiếu phải trả trước chọn cấp; 18 lượt đủ gồm 10 lượt dưới 20 triệu và 8 lượt từ 20 triệu.

Giả định cho bài toán năng lực:

- Một người cùng đảm nhiệm kiểm tra tiền và chứng từ.
- Trưởng bộ phận và giám đốc được mô hình hóa là nguồn lực riêng cho từng nhánh.
- Mỗi nguồn lực trong phép tính có 60 phút thực sự sẵn có/giờ cho loại việc nêu ra.
- Thời lượng là trung bình tham chiếu, chưa phản ánh mọi dao động và gián đoạn.

| Nhóm công việc | Nhu cầu | Phút/lượt | Tải phút/giờ |
|---|---:|---:|---:|
| Kiểm tra tiền | 24 | 1 | 24 |
| Kiểm tra chứng từ | 22 | 2 | 44 |
| Tác vụ trưởng bộ phận | 10 | 4 | 40 |
| Tác vụ giám đốc | 8 | 10 | 80 |

Người kiểm tra chia sẻ có tải 24+44 = 68 phút/giờ, vượt 60 phút giả định. Không được xem riêng 24 và 44 rồi kết luận cả hai bước đều đủ năng lực khi chúng dùng cùng một người.

Nhánh giám đốc cần 80 phút nhưng chỉ có 60 phút giả định, cũng thiếu năng lực theo tải này. Nhánh trưởng bộ phận có tải 40 phút trong 60 phút, nhưng không vì thế được nhận phiếu từ 20 triệu thay giám đốc.

Đây là tải nhu cầu, không phải tuyên bố tất cả lượt đã hoàn thành trong giờ. Nếu chặng đầu không xử lý kịp, dòng việc thực tế tới cấp duyệt trong cùng giờ có thể khác. Không ghép số nhu cầu với số thông lượng như thể cùng một đại lượng.

### Điều cần điều chỉnh trong thiết kế

Có thể thảo luận giảm thao tác không cần thiết, chuẩn bị dữ liệu, tổ chức thời gian sẵn có hoặc bố trí nguồn lực có đủ quyền/năng lực theo quyết định được xác nhận. Chưa có dữ kiện để tự xác định thêm một chức danh hoặc quyền thay thế.

Nếu một cải tiến giả lập giảm kiểm tra chứng từ từ 2 xuống 1,5 phút mà giữ chất lượng, tải người kiểm tra là 24×1 + 22×1,5 = 57 phút/giờ. Dư 3 phút danh nghĩa không bảo đảm không có hàng đợi; còn dao động, đến dồn và sự cố cần xem xét.

Nếu tác vụ giám đốc giảm từ 10 xuống 7,5 phút, năng lực danh nghĩa là 8 lượt/giờ, đúng bằng nhu cầu giả định. Mức này không tạo khoảng dự phòng cho biến động. Không hứa chờ bằng 0 chỉ vì phép tính trung bình vừa khớp.

Các kịch bản là giả định cần kiểm chứng, không phải kết quả đã đạt hoặc mục tiêu hiệu suất của tổ chức.

## 8. Định nghĩa cách vận hành thường ngày

Một hướng dẫn vận hành nên cho biết cách công việc được nhận, xử lý, theo dõi và bàn giao; không chỉ hướng dẫn nhấp nút.

| Chủ đề | Nội dung cần chốt |
|---|---|
| Tiếp nhận | Kênh, định danh phiếu/lượt, cách kiểm tra trùng và điều kiện bắt đầu |
| Phân loại | Tiền trước, chứng từ sau, ngưỡng chỉ dùng khi đủ điều kiện |
| Giao việc | Ánh xạ cấp tới người/hàng đợi phù hợp, ghi nhận mốc phân công |
| Nhận việc | Cách người nhận xác nhận và ghi mốc bắt đầu, trách nhiệm khi không khớp |
| Theo dõi | Lượt đang mở, tuổi chờ, trạng thái chưa xác minh, lần chuyển lại |
| Bàn giao giữa người/ca | Danh sách việc còn mở, trạng thái, dữ liệu và trách nhiệm đã xác nhận |
| Sự cố | Phân biệt kết quả thiếu hồ sơ với lỗi hệ thống, ghi nhận phần chưa biết |
| Thay đổi quy tắc | Phiên bản, cách thông tin và ảnh hưởng tới việc đang xử lý |
| Đối soát | Số lượng vào/ra, dấu vết phân công và nguồn dữ liệu báo cáo |

Nếu chưa có lịch làm việc hoặc hạn xử lý, để câu hỏi mở; không tự viết “mọi phiếu phải xử lý trong 24 giờ”. Nếu có lịch hoặc SLA được xác nhận sau đó, cần quy định mốc tính, múi giờ và cách xử lý ngày nghỉ phù hợp.

Cũng cần biết ai có trách nhiệm xử lý thông tin cảnh báo. Một dashboard hiển thị chờ không tự tạo thêm thời gian phục vụ hoặc làm rõ quyền chuyển việc. Thiết kế phải nối khả năng quan sát với hành động được phép và nguồn lực thực tế.

## 9. Chuẩn bị cho ngoại lệ mà không tạo quyền ngầm

| Tình huống | Điều cần giữ | Câu hỏi vận hành phải xác nhận |
|---|---|---|
| Tiền sai | Không đi tới chọn cấp | Thông báo, trả hay giữ theo quy định nào? |
| Thiếu chứng từ | Trả bổ sung trước chọn cấp | Ai gửi, nội dung theo danh mục nào, quản lý lượt gửi lại thế nào? |
| Chưa tra cứu được chứng từ | Không mặc định đủ/thiếu | Ai xử lý sự cố, ghi trạng thái nào và căn cứ nào để đi tiếp? |
| Chưa có người đúng cấp sẵn có | Không tự chuyển sang cấp không được quy định | Cách giữ việc, thông báo và thay thế hợp lệ nếu có là gì? |
| Phân sai cấp | Giữ lịch sử lần đầu | Ai được sửa, cách chuyển lại và trách nhiệm theo dõi ra sao? |
| Dữ liệu ảnh hưởng điều kiện thay đổi | Quyết định cũ gắn với dữ liệu cũ không tự còn hiệu lực | Khi nào kiểm tra lại, ai được sửa và xử lý phân công cũ thế nào? |
| Thông điệp đến trùng/muộn | Định danh và tương quan đúng | Có tạo tác động lần hai không; phản hồi cũ gắn với trường hợp nào? |

Mô tả ngoại lệ cần đủ cụ thể để không ai phải tự suy quyền. Tuy nhiên, nếu chính sách chưa có, câu trả lời đúng của BA là chỉ rõ quyết định cần được xác nhận, không tự điền người thay thế hoặc giới hạn thời gian.

Khi chuyển từ As-Is sang To-Be, cần xem cả việc đang mở. Không tự đóng các phiếu cũ để số liệu vận hành mới sạch hơn. Phải có cách xác định vai trò đang nhận, trạng thái, phiên bản và trách nhiệm tiếp tục theo phương án chuyển đổi đã được xác nhận.

## 10. Chỉ số phản ánh cách vận hành mới

Không chỉ đo số người đã được hướng dẫn hoặc số bước tự động hóa. Cần xem quy trình có thực hiện đúng và đủ năng lực phục vụ hay không.

Định nghĩa làm việc cho bài:

> Tỷ lệ sai cấp lần đầu = số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên trong tập quan sát.

> Chờ sau phân công = lúc người nhận lần đầu bắt đầu xử lý − lúc phân công lần đầu.

Cần giữ dấu thời gian cùng lần phân công, số tiền/chứng từ tại lúc quyết định và cấp thực tế. Phiếu còn chưa bắt đầu có tuổi chờ mở, chưa có thời gian chờ hoàn tất bằng 0.

Có thể theo dõi thêm tải theo vai trò, lượng việc còn mở, phân công lại, lượt bổ sung và trường hợp chưa đủ dữ liệu. Các chỉ số cần định nghĩa riêng, không cộng phần trăm có mẫu số khác nhau.

Sai cấp không tự chứng minh người thực hiện thiếu kỹ năng; có thể do quy tắc, quyền, dữ liệu hoặc thao tác. Chờ lâu cũng không tự chứng minh làm chậm; có thể do thiếu phút phục vụ hoặc lịch không khớp nhu cầu. Chỉ số là điểm bắt đầu kiểm chứng nguyên nhân.

## 11. Bài thực hành

### Đề bài

Thiết kế một bản vận hành tương lai cho tình huống phiếu, giữ nguyên các quy tắc. Dùng dữ liệu năng lực tại phần 7, không tự tạo quyền duyệt thay hoặc SLA.

Thực hiện:

1. Chọn các nhóm trách nhiệm cần có, ghi rõ nhóm nào có thể do cùng người đảm nhiệm và điều gì phải xác nhận trước.
2. Viết mô tả ngắn cho nhóm phân luồng/giao việc: đầu vào, đầu ra, quyền, điểm bàn giao và ngoại lệ.
3. Lập ít nhất bốn năng lực có thể quan sát, kèm ca thực hành để chứng minh.
4. Tính tải người kiểm tra chia sẻ, tải trưởng bộ phận và tải giám đốc. Vì sao không thể kết luận đủ năng lực chỉ từ việc mọi người đã được đào tạo?
5. Đánh giá hai kịch bản: chứng từ 1,5 phút/lượt và tác vụ giám đốc 7,5 phút/lượt. Có được hứa không còn hàng đợi không?
6. Nêu câu hỏi vận hành khi chưa có người đúng cấp sẵn có, khi chưa xác minh được chứng từ và khi đổi tiền từ 19 lên 20 triệu.
7. Chọn các hiện vật tối thiểu cần sẵn sàng trước sử dụng: mô hình, quyền, hướng dẫn, dữ liệu, đo lường và trách nhiệm.

Tập quan sát độc lập dưới đây dùng để thực hành chỉ số; không cộng nó với 24 lượt của bài toán năng lực. Mỗi dòng là một lượt khác nhau, thời điểm cùng ngày và múi giờ; mốc chốt 11:00. Số tiền có đơn vị đồng; dấu “—” không phải 0. Dữ liệu lần phân công đầu tiên được giả định đầy đủ.

| Lượt | Số tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| V01 | 19.000.000 | Đủ | Trưởng bộ phận | 10:00 | 10:10 |
| V02 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 10:05 | 10:25 |
| V03 | 0 | Dừng trước chứng từ/chọn cấp | Chưa chọn | — | — |
| V04 | 25.000.000 | Thiếu; trả trước chọn cấp | Chưa chọn | — | — |
| V05 | 25.000.000 | Đủ | Giám đốc | 10:10 | 10:40 |
| V06 | 18.000.000 | Đủ; còn chưa bắt đầu tại 11:00 | Trưởng bộ phận | 10:20 | — |

Không có mốc đúng cấp bắt đầu sau chuyển lại của V02. Tính tỷ lệ sai cấp, chờ trung bình của các lần đủ điều kiện đã bắt đầu và tuổi chờ mở của V06. Nêu giới hạn kết luận về năng lực cá nhân hoặc quyền duyệt cuối cùng từ bảng này.

### Gợi ý tự đối chiếu

**Vai trò và giao việc.** Cần có trách nhiệm tiếp nhận/kiểm tra tiền, chứng từ, phân luồng, thực hiện theo cấp và theo dõi/hỗ trợ vận hành. Đây là nhóm trách nhiệm, không phải mặc định số người. Việc gộp người phụ thuộc quyền, tải và yêu cầu độc lập đã được xác nhận. Nhóm phân luồng chỉ nhận lượt hợp lệ, đủ chứng từ; tạo cấp yêu cầu, người nhận phù hợp và mốc phân công; không tự duyệt thay hoặc tạo quyền ngoại lệ.

**Năng lực.** Có thể chọn kiểm tra số nguyên dương, xác định đủ/thiếu/chưa xác minh, xử lý mốc 20 triệu và nhận diện nhiều lượt cùng phiếu. Mỗi năng lực nên có ca cụ thể; đọc hướng dẫn hoặc có chứng nhận tham gia chưa chứng minh xử lý đúng trong môi trường cần dùng.

**Tải.** Người kiểm tra chia sẻ cần 24×1 + 22×2 = 68 phút/giờ, vượt 60 phút giả định. Trưởng bộ phận cần 40 phút; giám đốc cần 80 phút trong 60 phút. Đào tạo không tạo thêm phút phục vụ. Cần kiểm chứng thời lượng và thời gian sẵn có trước khi chốt bố trí.

**Kịch bản.** Chứng từ 1,5 phút làm tải người kiểm tra còn 57 phút/giờ. Tác vụ giám đốc 7,5 phút cho năng lực danh nghĩa 8 lượt/giờ, bằng nhu cầu. Cả hai vẫn cần xem biến động và gián đoạn; không bảo đảm chờ bằng 0. Không chuyển phiếu từ 20 triệu cho trưởng bộ phận để làm bảng tải cân bằng.

**Ngoại lệ.** Cần xác nhận cách giữ/giao lại khi người phù hợp chưa sẵn có, đầu mối xử lý chưa xác minh và quy tắc dữ liệu thay đổi. Giá trị mới 20 triệu không còn phù hợp với kết quả chọn trưởng bộ phận dựa trên 19 triệu cũ; cách phân công lại và quyền sửa cần được xác nhận. Không tự tạo cơ chế ủy quyền.

**Hiện vật sẵn sàng.** Có thể gồm mô hình To-Be có phạm vi, bảng vai trò/quyền, nguồn danh mục/quy tắc đã xác nhận, hướng dẫn thường ngày và ngoại lệ, dữ liệu mẫu thực hành, cách giao nhận, lịch/nguồn lực được xác nhận và định nghĩa đo. Mỗi hiện vật cần có người chịu trách nhiệm trong cơ cấu thực tế, không chỉ một danh sách tên tài liệu.

**Chỉ số.** Nhóm hợp lệ, đủ chứng từ đã phân công gồm V01, V02, V05, V06. V02 sai, tỷ lệ 1/4 = 25%. V03/V04 không thuộc mẫu số này. Chờ hoàn tất: 10, 20, 30 phút, trung bình 20 phút. V06 có tuổi chờ mở 40 phút tại 11:00, báo riêng; không đưa 0 hoặc 40 vào trung bình hoàn tất. Chưa tính được chờ tới khi đúng cấp bắt đầu của V02 vì thiếu mốc đó.

Bảng chỉ cho thấy phân công và bắt đầu trong tập giả lập. Nó không chứng minh nguyên nhân sai do cá nhân, không cho biết ai đã duyệt cuối cùng hoặc quyền cụ thể tại lúc duyệt. Cần dữ liệu và xác nhận khác cho các kết luận ấy.

## 12. Xác nhận mức sẵn sàng của mô hình vận hành

Trước khi dùng To-Be, cần kiểm tra các phần có khớp nhau không:

- Mỗi công việc quan trọng có trách nhiệm nhận và tạo đầu ra rõ.
- Quyền phù hợp với quy tắc, người được ánh xạ và phạm vi thực tế.
- Người thực hiện đã có cơ hội chứng minh năng lực bằng tình huống liên quan.
- Nhu cầu và thời gian phục vụ được so với nguồn lực sẵn có, kể cả nguồn lực chia sẻ.
- Hướng dẫn giao nhận, việc còn mở và ngoại lệ không để khoảng trống trách nhiệm.
- Dữ liệu, truy cập và mốc thời gian cần để làm/đo đã có hoặc có giới hạn được nêu rõ.
- Thay đổi quy tắc và việc đang xử lý có phương án quản lý được xác nhận.
- Cách theo dõi chờ/sai cấp giữ được mẫu số, lịch sử và trường hợp đang mở.

Mô hình vận hành tương lai cần trả lời được ai làm, làm được gì, có đủ thời gian không và làm thế nào trong cả tình huống bình thường lẫn ngoại lệ. Khi những câu hỏi ấy được nối với quy trình, quyền và dữ liệu, To-Be trở thành thiết kế có thể giao việc, thực hành và kiểm chứng sau thay đổi.