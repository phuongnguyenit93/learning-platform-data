# Xây dựng trạng thái trung gian và lộ trình đóng khoảng trống

Không phải mọi khoảng trống đều có thể được đóng trong một lần thay đổi. Dữ liệu có thể chưa sẵn sàng, công cụ cần được kiểm chứng, người thực hiện cần cách làm mới và công việc cũ vẫn đang chờ. BA cần thiết kế những trạng thái trung gian có thể vận hành, rồi nối chúng thành lộ trình có căn cứ.

Một trạng thái trung gian không chỉ là “đợt một hoàn thành”. Nó phải mô tả được ai đang làm gì, bằng cách nào, điều kiện nào được bảo đảm và giới hạn nào còn tồn tại. Lộ trình cũng không chỉ là danh sách ngày tháng; cần cho thấy mỗi bước đóng gap nào, phụ thuộc gì và dùng bằng chứng nào để cho phép chuyển tiếp.

Bài học sử dụng tình huống phân luồng phiếu giả lập. Các trạng thái, số liệu thử nghiệm và phương án công cụ được bổ sung để luyện thiết kế, không phải kế hoạch triển khai hoặc chính sách thực tế của một tổ chức.

## 1. Phân biệt trạng thái với công việc và mốc thời gian

| Nội dung | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Trạng thái | Sau thay đổi, tổ chức có thể vận hành như thế nào? | Lượt thuộc phạm vi được kiểm tra điều kiện trước phân công, có lịch sử và nhìn thấy việc còn mở |
| Công việc | Phải làm gì để tạo trạng thái đó? | Cập nhật bảng quy tắc, chuẩn bị log, thực hành và kiểm chứng |
| Mốc | Tại thời điểm/điểm quyết định nào đánh giá việc chuyển tiếp? | Sau khi có bằng chứng ca biên và giao nhận trong phạm vi |
| Khoảng trống | Kết quả nào chưa đạt so với mục tiêu có căn cứ? | Phân sai cấp ở mốc 20 triệu hoặc báo cáo bỏ lượt còn chờ |

“Cài công cụ mới” là công việc. “Mọi người đã được gửi hướng dẫn” là một hoạt động đã thực hiện. Cả hai chưa tự mô tả trạng thái vận hành đạt kết quả nào.

Một trạng thái tốt có thể được viết:

> Trong **phạm vi**, công việc được xử lý bằng **cách thực hiện**, bảo đảm **điều kiện và kết quả**, có **dữ liệu/trách nhiệm vận hành**; phần còn hạn chế là **gì** và bước tiếp theo cần **bằng chứng nào**.

Điều này giúp phân biệt thay đổi thực tế với việc chỉ đóng các tác vụ trong kế hoạch.

## 2. Giữ các điều kiện bắt buộc ở mọi trạng thái được chấp nhận

Quy tắc của tình huống giả lập:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay, người dùng cụ thể hoặc tiêu chí duyệt cuối cùng. Lộ trình phải ghi các nội dung cần xác nhận nếu chúng ảnh hưởng tới phạm vi, không tự tạo chính sách để các mốc trông đầy đủ.

Một trạng thái trung gian có thể còn thủ công hoặc còn giới hạn kênh áp dụng, nhưng không được định nghĩa là “tạm chấp nhận phân sai cấp”. Không dùng giai đoạn chuyển tiếp để cho trưởng bộ phận nhận phiếu từ 20 triệu hoặc chọn cấp trước khi trả thiếu chứng từ.

Nếu As-Is đang có vi phạm, cần tách việc kiểm soát/khắc phục hiện tại khỏi lộ trình cải tiến dài hơn. Một bảng lộ trình không tự làm hành vi sai trở nên phù hợp trong thời gian chờ hệ thống mới.

Ví dụ kiểm tra thủ công chỉ là biện pháp trung gian có ý nghĩa nếu thực sự xảy ra trước khi tác động sai được tạo. Nếu hệ thống cũ đã tự phân công sai trước đó, kiểm tra sau không chứng minh đã ngăn lỗi lần đầu. Cần xác nhận cách chặn/điều phối đường cũ, không giả định chỉ thêm người kiểm là đủ.

## 3. Chốt các gap và mức đích trước khi chia giai đoạn

Một lộ trình cần bắt đầu từ kết quả, không từ tính năng của công cụ dự định mua.

Trong ví dụ, giả định đã có các gap:

| Mã | Gap trong phạm vi giả lập | Mức đích có căn cứ |
|---|---|---|
| G1 | Một số lượt đủ điều kiện bị phân sai cấp, có ca đúng 20 triệu tới trưởng bộ phận | Chọn đúng ngưỡng sau khi tiền hợp lệ và chứng từ đủ |
| G2 | Có lượt thiếu chứng từ đã chọn cấp trước khi trả bổ sung | Trả bổ sung trước chọn cấp |
| G3 | Báo cáo chờ không hiển thị lượt đã phân công nhưng chưa bắt đầu | Đo có phân biệt chờ hoàn tất và tuổi chờ mở |
| G4 | Chưa đủ bằng chứng cách mới đáp ứng mọi đường tiếp nhận dự kiến | Xác minh độ bao phủ từng đường trước khi kết luận phạm vi rộng |

G4 là khoảng trống bằng chứng, chưa phải kết luận chắc chắn hệ thống không làm được. Hành động ban đầu có thể là khảo sát/kiểm chứng, chưa phải phát triển tính năng mới.

Cần giữ mức đích theo phạm vi. Đạt G1 trên một kênh đã kiểm chứng không có nghĩa mọi kênh khác đã đạt. Đổi công cụ mà chưa kiểm chứng mốc 20 triệu cũng chưa chứng minh G1 đã được đóng.

## 4. Mô tả các trạng thái S0–S3

Các trạng thái sau là một phương án thiết kế học tập. Không bắt buộc mọi dự án phải có đúng số trạng thái này.

### S0 — hiện trạng có vấn đề đã xác nhận

S0 dùng để ghi nhận nền: cách thực hiện, dữ liệu, sai lệch và phần chưa biết. Nó không phải trạng thái mục tiêu được chấp nhận. Giữ các ca đã phân sai/chọn sớm trong lịch sử để xử lý và đo lần đầu.

Nếu cần biện pháp hiện tại để hạn chế tái diễn, ghi nó như hành động có người chịu trách nhiệm và bằng chứng; không đợi mọi phần của To-Be hoàn thành mới xem xét vấn đề đã biết.

### S1 — vận hành có kiểm soát trong phạm vi xác định

Giả định phương án trung gian dùng kiểm tra theo hướng dẫn/bảng quy tắc đã xác nhận trước phân công, có thể còn thủ công. Điều cần đạt:

- Tiền được kiểm tra trước; không hợp lệ không đi tới chọn cấp.
- Thiếu chứng từ được trả trước chọn cấp.
- Phiếu đủ điều kiện được xác định đúng trưởng bộ phận/giám đốc theo ngưỡng.
- Lượt và lần phân công được ghi nhận đủ để giữ lần đầu, mốc bắt đầu nếu có và trạng thái còn mở.
- Người thực hiện, người nhận và cách xử lý chưa xác minh được xác nhận trong phạm vi.

S1 chỉ khả thi khi kiểm soát trung gian ngăn được đường đi sai trước tác động, thay vì chỉ sửa sau. Bài chưa cung cấp danh mục chứng từ hoặc danh sách người dùng; đây là điều kiện thiết kế cần xác nhận, không tự tạo một danh mục hoặc phân quyền mới.

Nếu S1 đạt tiêu chí trong một phạm vi, có thể xác nhận G1–G3 đã được bù trong phạm vi ấy dù cách thực hiện còn thủ công. Không giữ gap “mở” chỉ vì chưa có phần mềm mới nếu kết quả mục tiêu thực sự đã đạt; vẫn ghi giới hạn và công việc cải thiện cách triển khai tiếp theo.

### S2 — tự động hóa phần đã kiểm chứng, giữ tương đương nghiệp vụ

S2 chuyển một phần kiểm tra/phân luồng hoặc ghi nhận dữ liệu sang cơ chế phù hợp đã được xác nhận. Có thể dùng cấu hình workflow, bảng quyết định/DMN hoặc cách triển khai khác; tên công cụ không phải điều kiện đủ.

S2 phải giữ cùng quy tắc với S1, có ca biên, dấu vết phiên bản và kiểm chứng dữ liệu. Trong phạm vi thí điểm, các nhánh bắt buộc cần được xét; không chỉ thử phiếu dưới 20 triệu rồi kết luận đã kiểm chứng toàn bộ phân cấp.

Tự động chọn cấp không đồng nghĩa tự động chấp thuận cuối cùng. Quyền và tiêu chí duyệt cuối cùng chưa được cung cấp trong bài.

### S3 — mở rộng theo độ bao phủ và vận hành đã xác nhận

S3 áp dụng cách mới cho các kênh/đơn vị/loại trường hợp bổ sung sau khi có bằng chứng tương ứng. Mở rộng cần xem dữ liệu, người dùng, nguồn lực, giao nhận và ngoại lệ, không chỉ sao chép cấu hình.

Các chỉ số chờ/sai cấp được theo dõi cùng định nghĩa; việc còn mở và lịch sử không bị mất khi mở rộng. Phạm vi nào chưa kiểm chứng vẫn phải được nhìn thấy, không tự đánh dấu đạt do dùng cùng tên hệ thống.

## 5. Lập bản mô tả trạng thái có điều kiện vào và ra

| Thành phần | S1 có kiểm soát | S2 tự động hóa trong phạm vi | S3 mở rộng |
|---|---|---|---|
| Kết quả | Đúng điều kiện và cấp, nhìn thấy lượt mở | Giữ kết quả S1 bằng cơ chế mới đã kiểm chứng | Giữ kết quả trên các đường đã xác nhận thêm |
| Cách thực hiện | Có thể còn thủ công theo quy tắc | Cấu hình/phát triển/tích hợp phù hợp | Áp dụng rộng theo dữ liệu và vận hành thực tế |
| Điều kiện vào | Có quy tắc, nguồn kiểm tra, người thực hiện và cách ngăn đường sai | S1 và thiết kế/nguồn dữ liệu liên quan đủ rõ | S2 cùng bằng chứng cho phạm vi mở rộng |
| Điều kiện ra | Ca bắt buộc đúng, ghi nhận/giao việc kiểm chứng được | Hành vi, dữ liệu và vận hành thí điểm đạt tiêu chí đã chốt | Mỗi phạm vi có kết luận, phần chưa đạt được quản lý |
| Giới hạn cần ghi | Thao tác, độ phủ, tải và phần chính sách chưa chốt | Kênh/loại việc thí điểm, ngoại lệ và dữ liệu chưa đủ | Phạm vi ngoài kế hoạch hoặc chưa kiểm chứng |

“Điều kiện ra” ở đây là căn cứ cho phép kết luận trạng thái đã đạt trong phạm vi hoặc chuyển sang bước tiếp theo, không phải chỉ ngày kết thúc trong lịch.

Nếu chưa đạt, cần xác định sửa, bổ sung bằng chứng hoặc điều chỉnh phạm vi có căn cứ. Không tự đổi tiêu chí sau khi thấy dữ liệu để mốc kế hoạch được coi là hoàn tất.

## 6. Xếp phụ thuộc theo năng lực cần có

Một số phụ thuộc quan trọng:

1. **Quy tắc và danh mục trước kiểm chứng đầy đủ.** Chưa có danh mục chứng từ thì chưa thể xác nhận toàn bộ việc đủ/thiếu chỉ bằng giao diện.
2. **Định danh và mốc trước báo cáo đáng tin.** Phải nối đúng lượt/lần phân công với bắt đầu, không ghép một mốc của lần khác.
3. **Quyền và người nhận trước vận hành.** Cấp đúng chưa tự ánh xạ thành tài khoản đúng hoặc quyền thực hiện.
4. **Hành vi được kiểm chứng trước mở rộng.** Có thêm số người/kênh không bù cho lỗi điều kiện.
5. **Bằng chứng việc đang mở trước chuyển tiếp.** Không làm mất trạng thái hoặc tạo tác động hai lần khi đổi cách lưu/giao việc.

Có thể chuẩn bị hướng dẫn, ca hoặc dữ liệu mẫu song song ở phần đã rõ. Phụ thuộc không có nghĩa mọi việc phải làm tuần tự tuyệt đối; nó xác định điều gì chưa được phép coi là hoàn tất khi đầu vào còn chưa có.

Cũng cần xem nguồn lực. Giảm thao tác kiểm tra ở đầu vào có thể làm việc tới đúng cấp nhanh hơn nhưng tăng hàng đợi nếu năng lực cấp đó không đổi. Lộ trình không nên chỉ đóng gap của một chặng rồi bỏ tác động phía sau.

## 7. Chuyển trạng thái thành lộ trình có thể theo dõi

Một lộ trình minh họa có thể dùng các mốc kiểm chứng thay cho tự đặt ngày cụ thể:

| Mốc | Trạng thái/kết quả cần có | Công việc chính | Bằng chứng cho quyết định tiếp theo |
|---|---|---|---|
| M1 | S1 có kiểm soát ở phạm vi đã chốt | Làm rõ điều kiện, tổ chức kiểm tra trước phân công, chuẩn bị ghi nhận và giao việc | Ca tiền/chứng từ/ngưỡng, dấu vết trước tác động, người nhận và việc mở rõ |
| M2 | S2 giữ kết quả bằng cách mới trong phạm vi thí điểm | Thực hiện cấu hình/thay đổi, ánh xạ dữ liệu, kiểm chứng và thực hành | Ca tương đương, dữ liệu đúng phiên bản, xử lý lỗi và trạng thái mở |
| M3 | Phạm vi bổ sung đủ căn cứ lên S3 | Xác minh các đường vào, quyền, nguồn lực và chuyển tiếp | Kết quả theo từng phạm vi, đối soát, chỉ số và hạn chế còn lại |
| M4 | Đánh giá kết quả và phần gap còn mở | So sánh cùng định nghĩa, kiểm chứng nguyên nhân/chất lượng, cập nhật danh mục | Kết luận gap đã bù ở đâu, việc cần tiếp tục và trách nhiệm theo dõi |

Các mốc là mô hình thảo luận, chưa phải lịch cam kết. Khi có ước lượng thời gian, cần ghi đó là ngày công hay thời gian lịch, phụ thuộc nào có thể làm chậm và nguồn lực nào thực sự có sẵn.

Không lấy “triển khai xong hệ thống” làm một mốc đóng mọi gap. Một hệ thống có thể chạy nhưng thiếu mốc bắt đầu, chưa có người nhận hoặc vẫn chọn sớm khi thiếu chứng từ.

## 8. Quản lý việc đang mở khi đi qua các trạng thái

Tại thời điểm chuyển, có thể có lượt tiền sai, chờ bổ sung, đã phân công, đang chờ người nhận hoặc đã chuyển lại sau sai cấp. Cần biết mỗi nhóm tiếp tục thế nào.

| Nhóm việc | Nội dung phải giữ | Quyết định cần xác nhận |
|---|---|---|
| Tiền không hợp lệ | Không biến thành lượt đủ điều kiện | Cách thông báo/trả/giữ theo chính sách thực tế |
| Chờ bổ sung | Mã phiếu/lượt và lý do cần bổ sung | Giữ instance hay bắt đầu lượt mới có liên kết |
| Đã phân công, chưa bắt đầu | Người/cấp nhận, lần phân công, thời điểm và trạng thái mở | Tiếp tục cách cũ hay chuyển cách mới, ai chịu trách nhiệm |
| Đã phân sai rồi sửa | Lần đầu và các lần thay đổi | Quyền/cách khắc phục hiện tại mà không sửa lịch sử |
| Dữ liệu thay đổi | Phiên bản đã dùng và giá trị mới ảnh hưởng điều kiện | Khi nào kiểm tra lại và phân công cũ được xử lý thế nào |

Không tự đóng phiếu cũ để báo cáo mới sạch. Không ghi đè cấp sai lần đầu thành cấp đúng rồi tuyên bố chất lượng lần đầu đã cải thiện. Khắc phục hiện tại và giữ bằng chứng quá khứ là hai nhu cầu phải cùng được thiết kế.

Nếu chạy thử cơ chế mới song song, cần xác nhận nó chỉ đối chiếu hay có tạo tác động thật. Một lượt không được tự phát sinh hai lần giao việc vì cả cách cũ và cách mới đều đang hoạt động. Cần định danh, tương quan và đối soát phù hợp với khả năng hệ thống thực tế.

Cách quay về khi thử nghiệm không đạt cũng cần được mô tả. Quay về một cách thực hiện trước đó phải giữ quy tắc và dữ liệu; không mặc định quay lại đường đã biết phân sai mà không có kiểm soát tương ứng.

## 9. Ví dụ độc lập: hai CRM có thể cần thứ tự công việc khác nhau

Một bài Fit-Gap giả lập riêng so sánh đúng hai phương án hư cấu CRM-A và CRM-B để quản lý yêu cầu khách hàng. Mục tiêu là có phân công theo quy tắc và dữ liệu giao/bắt đầu/mở để đo chờ.

Giả định bằng chứng:

| Phương án | Điều đã chứng minh trong mẫu | Phần còn cần chứng minh trước mở rộng |
|---|---|---|
| CRM-A | Cấu hình phân nhóm đã chạy đúng bộ ca của bài tập | Bản xuất còn thiếu mốc bắt đầu và cách liên kết cùng lần giao |
| CRM-B | Bản xuất mẫu có mốc giao, bắt đầu và trạng thái mở | Quy tắc phân nhóm theo các nhánh mục tiêu chưa được chạy đủ ca |

Hai phương án cùng hướng tới một trạng thái mục tiêu nhưng có công việc/phụ thuộc khác nhau. Với CRM-A, bằng chứng dữ liệu đo là điều kiện quan trọng trước kết luận theo dõi đầy đủ. Với CRM-B, phải kiểm chứng hành vi phân nhóm trước khi coi phần quy trình đáp ứng.

Không chọn mốc theo câu “cả hai đều cài được trong đợt một” rồi đánh dấu cùng trạng thái. Việc cài đặt là hoạt động; trạng thái cần được chứng minh bằng kết quả chung. Cũng không coi lời hứa cấu hình/phát triển là bằng chứng đã đáp ứng.

Phần này độc lập với quy trình phiếu và các chỉ số thực hành dưới đây. Tên CRM không đại diện sản phẩm thực tế; chưa có đủ dữ liệu để quyết định lựa chọn cuối cùng hoặc lịch triển khai.

## 10. Dùng chỉ số để xác định trạng thái đã đạt trong phạm vi

Định nghĩa dùng trong bài:

> Sai cấp lần đầu = số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên.

> Chờ sau phân công = lúc người nhận lần đầu bắt đầu − lúc phân công lần đầu.

Phiếu thiếu chứng từ chưa được chọn cấp không thuộc mẫu số sai cấp. Nếu đã chọn sớm, ghi vi phạm thứ tự riêng. Phiếu chưa xác minh chứng từ không tự coi là đủ điều kiện.

Lượt chưa bắt đầu tại mốc chốt có tuổi chờ mở, không có chờ hoàn tất bằng 0. Mốc chốt không phải sự kiện bắt đầu thật. Nếu phân sai rồi chuyển, mốc người sai cấp bắt đầu không thay thế lúc đúng cấp bắt đầu.

Ngoài chỉ số kết quả, cần xem độ bao phủ: kênh nào, loại trường hợp nào, phiên bản và người/nhóm nào đã kiểm chứng. Một tỷ lệ đẹp trên phạm vi hẹp không tự đóng gap của phạm vi chưa có bằng chứng.

## 11. Dữ liệu thực hành về S0 và thử S1

Có hai tập giả lập độc lập: kỳ nền K0 và kỳ thử trung gian K1. Mỗi kỳ gồm mười lượt khác nhau, cùng định nghĩa lượt. Mỗi kỳ có một lượt tiền sai, hai lượt tiền hợp lệ nhưng thiếu chứng từ và bảy lượt hợp lệ, đủ chứng từ có phân công đầu tiên.

Dữ liệu được giả định đủ cho các nhận định dưới đây, cùng cơ sở thời gian và liên kết đúng lần phân công. Mỗi kỳ có năm lượt đủ điều kiện đã bắt đầu ở người nhận lần đầu và hai lượt còn mở tại mốc chốt tương ứng.

| Nội dung | K0 | K1 |
|---|---|---|
| Lượt tiền sai | Bị chặn trước đi tiếp | Bị chặn trước đi tiếp |
| Hai lượt thiếu chứng từ | Một lượt đã chọn cấp trước khi trả | Cả hai trả trước chọn cấp |
| Sai cấp lần đầu trong bảy lượt đủ điều kiện | 2 | 0 |
| Chờ của năm lượt đã bắt đầu, phút | 8, 12, 20, 30, 50 | 10, 15, 20, 25, 40 |
| Tuổi chờ hai lượt còn mở, phút | 40, 80 | 30, 90 |
| Báo cáo vận hành | Chỉ hiện nhóm đã bắt đầu | Hiện cả nhóm đã bắt đầu và còn mở |

Số lượng giống nhau không tự chứng minh mọi đặc điểm hồ sơ, tải và nguồn lực đều tương đương. Bảng cũng chưa cung cấp đầy đủ bằng chứng danh mục chứng từ, ánh xạ quyền/người dùng hoặc cách chặn mọi đường cũ; chưa thể dùng riêng nó để kết luận S1 sẵn sàng toàn bộ.

### Cách đọc kết quả

K0 sai cấp 2/7 ≈ 28,57%; K1 là 0/7 = 0% trong tập đã quan sát. K1 không có chọn cấp sớm ở hai lượt thiếu, là bằng chứng tích cực cho phạm vi ấy. Không có lỗi trong bảy lượt chưa chứng minh mọi trường hợp tương lai sẽ không lỗi.

Chờ hoàn tất K0: (8+12+20+30+50)/5 = 120/5 = 24 phút.

Chờ hoàn tất K1: (10+15+20+25+40)/5 = 110/5 = 22 phút.

Trung bình giảm 2 phút, khoảng 8,33% so với 24 phút. Nhưng K1 có một lượt mở 90 phút, lớn hơn mức lớn nhất 80 phút của K0. Phải báo cả hai nhóm, không dùng trung bình giảm để kết luận mọi chờ đã được cải thiện.

Chưa có SLA hoặc ngưỡng hiệu suất được cung cấp. Vì vậy không tự gọi 90 phút là vi phạm thời hạn, cũng không tự tuyên bố mục tiêu giảm chờ đã đạt. Có thể xác nhận cách báo đã nhìn thấy lượt mở trong K1; mức chờ mục tiêu và nguyên nhân cần được làm rõ riêng.

Nếu tiêu chí S1 tập trung vào đúng quy tắc và minh bạch trong phạm vi, các số này hỗ trợ đánh giá nhưng chưa thay thế bằng chứng kiểm soát trước tác động, quyền, danh mục và độ bao phủ. Lộ trình phải giữ những điều kiện chưa xác minh, không biến kết quả một phần thành trạng thái hoàn tất.

## 12. Bài thực hành

### Đề bài

Dùng G1–G4, S0–S3 và dữ liệu trong bài. Giữ nguyên quy tắc tiền, chứng từ và cấp duyệt. Thực hiện:

1. Viết mô tả S1 có phạm vi, cách thực hiện, điều kiện bảo đảm, giới hạn và bằng chứng ra trạng thái.
2. Chỉ ra vì sao “cài hệ thống” và “gửi tài liệu hướng dẫn” chưa phải mô tả trạng thái.
3. Thiết kế ca kiểm chứng cho 0 đồng, số dương không nguyên, 19.999.999 đồng đủ, 20 triệu đủ và 25 triệu thiếu chứng từ.
4. Nếu đường cũ tự phân công sai trước người kiểm tra thủ công, S1 đã có kiểm soát ngăn lỗi lần đầu chưa? Cần xác nhận điều gì?
5. Lập lộ trình M1–M3 có ít nhất một phụ thuộc dữ liệu, một phụ thuộc quyền/người và một điều kiện liên quan việc đang mở.
6. Chọn gap có thể được bù bằng cách thủ công trong S1 và phần nào vẫn cần bằng chứng trước mở rộng.
7. Tính sai cấp, chờ trung bình K0/K1 và báo tuổi chờ mở. Vì sao chưa thể tuyên bố toàn bộ mục tiêu tương lai đã đạt?
8. Với hai CRM, nêu công việc kiểm chứng khác nhau nhưng tiêu chí trạng thái chung.
9. Đề xuất cách giữ lịch sử và tránh giao việc hai lần khi chuyển cách thực hiện.
10. Nêu điều gì còn thiếu để chốt SLA, danh mục chứng từ và quyền duyệt thay; không tự điền chính sách.

### Gợi ý tự đối chiếu

**Trạng thái.** S1 phải nói được trong phạm vi nào kiểm tra tiền trước, thiếu trả trước chọn cấp, ngưỡng đúng, người nhận và dữ liệu mở rõ. Nó có thể còn thủ công. Cài đặt/gửi tài liệu chỉ là công việc; cần ca, dấu vết và khả năng vận hành để chứng minh kết quả.

**Ca nghiệp vụ.** 0 hoặc số dương không nguyên không đi tới chọn cấp. 19.999.999 đồng đủ tới trưởng bộ phận. Đúng 20 triệu đủ tới giám đốc. 25 triệu thiếu được trả trước chọn cấp. Cách thông báo/giữ/trả tiền sai và danh mục cụ thể chưa được cung cấp, cần xác nhận. Không biến một trạng thái chưa xác minh thành đủ.

**Kiểm soát trước tác động.** Nếu đường cũ đã phân sai rồi người mới sửa, vẫn có sai cấp lần đầu. Cần xác nhận khả năng chặn/điều phối trước khi tạo phân công và kiểm chứng mọi đường thuộc phạm vi. Không mặc định một người kiểm sau làm S1 đạt.

**Phụ thuộc/lộ trình.** Có thể cần danh mục và nguồn kiểm tra, khóa lượt/lần phân công và mốc bắt đầu, quyền/người nhận, cùng danh sách việc mở và phương án tiếp tục. Mỗi mốc nên gắn kết quả và bằng chứng, không chỉ tên tác vụ hoặc ngày. Phần chính sách chưa chốt phải nhìn thấy.

**Gap theo phạm vi.** G1/G2 có thể được bù trong S1 nếu kiểm soát thủ công thực sự bảo đảm đúng quy tắc trước tác động. G3 có thể được bù bằng cách ghi/báo đủ nhóm trong phạm vi. G4 vẫn cần kiểm chứng từng đường dự kiến; không tự đóng bằng kết quả ở một kênh. S2 có thể cải thiện cách triển khai và tải thao tác mà không tạo lại năng lực nghiệp vụ đã đạt.

**Chỉ số.** K0 sai cấp 2/7 ≈ 28,57%, K1 0/7. Chờ hoàn tất từ 24 xuống 22 phút, giảm 2 phút ≈ 8,33%. Tuổi chờ mở K0 là 40/80, K1 là 30/90 phút, báo riêng. Không đưa 0 hoặc các tuổi chờ vào trung bình hoàn tất. Chưa có SLA, chưa đủ bằng chứng toàn bộ phạm vi/quyền/danh mục và chưa biết mọi nguyên nhân nên chưa chấp nhận toàn bộ To-Be từ bảng này.

**Hai CRM.** A cần minh chứng dữ liệu bắt đầu và khóa cùng lần giao; B cần chạy đủ ca phân nhóm theo mục tiêu. Cả hai phải đáp ứng cùng kết quả trạng thái, không được đánh dấu tương đương chỉ vì đều cài đặt xong. Đây là tình huống giả lập độc lập với số liệu K0/K1.

**Chuyển tiếp.** Giữ mã phiếu/lượt/lần phân công, đầu vào/phiên bản, cấp cũ và thay đổi, mốc và trạng thái mở. Nếu chạy đối chiếu song song, xác định cách nào tạo tác động thật; không để hai cơ chế giao cùng việc hai lần. Việc đang chờ phải có trách nhiệm tiếp tục, không tự đóng để làm báo cáo đẹp. Quyền thay đổi và cách áp dụng cho từng nhóm phải được xác nhận thực tế.

## 13. Cập nhật lộ trình bằng bằng chứng mới

Lộ trình cần được xem lại khi gap đổi phạm vi, kiểm chứng phát hiện đường mới, nguồn lực không đủ hoặc dữ liệu chưa như giả định. Có thể tách nhỏ một trạng thái, thay thứ tự công việc hoặc kéo dài phần thủ công có kiểm soát nếu kết quả vẫn được bảo đảm và giới hạn được quản lý.

Không nên kéo dài một giải pháp trung gian mà không xem tải, người phụ trách và điều kiện duy trì. Cũng không nên bỏ trạng thái trung gian hữu ích chỉ vì kế hoạch ban đầu đã ghi ngày tự động hóa. Quyết định cần dựa vào kết quả, rủi ro và bằng chứng hiện tại.

Với mỗi lần cập nhật, giữ phiên bản, lý do, gap bị ảnh hưởng, phụ thuộc và điều kiện chuyển tiếp. Nếu thay mục tiêu hoặc tiêu chí, ghi nguồn quyết định; không sửa âm thầm sau khi nhìn kết quả.

Trạng thái trung gian có ích khi nó tạo ra một cách vận hành đúng và kiểm chứng được trên đường tới mục tiêu rộng hơn. Lộ trình đóng gap cần làm rõ không chỉ điều sẽ xây mà cả năng lực sẽ đạt, giới hạn còn lại và bằng chứng cho phép đi tiếp.