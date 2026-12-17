# Thực hiện phân tích liên tục trong vòng đời phát triển thích ứng

## 1. Phân tích tiếp tục vì hiểu biết và điều kiện cùng thay đổi

Một nhóm đã thống nhất yêu cầu “hệ thống chọn đúng người duyệt”. Khi xem bản thử, người dùng phát hiện phiếu thiếu chứng từ vẫn được tạo cấp trước khi trả lại. Khi kiểm tra báo cáo, nhóm lại thấy thời gian được gọi là “chờ” thực chất tính từ giao đến hoàn tất. Những câu hỏi này xuất hiện trong lúc làm và xem kết quả, dù trước đó đã có mô tả yêu cầu.

Trong vòng đời phát triển thích ứng, phân tích nghiệp vụ diễn ra liên tục để cập nhật hiểu biết và hỗ trợ các quyết định sắp tới. Nhóm tìm hiểu vấn đề, hình thành giả thuyết, làm rõ phần cần thực hiện, kiểm chứng kết quả và học từ việc sử dụng. Bằng chứng mới có thể thay đổi cách làm, phạm vi hoặc thứ tự ưu tiên; các quy tắc bắt buộc vẫn phải được giữ hoặc thay đổi theo đúng thẩm quyền.

BA đóng góp bằng cách kết nối nhu cầu với quy trình, dữ liệu, quy tắc, yêu cầu và kết quả. Công việc này cần sự tham gia của người dùng, chủ quy trình, người quyết định sản phẩm, đội thực hiện và những vai trò vận hành liên quan. Không nên biến phân tích thành hàng đợi tài liệu mà các bên chỉ nhận và chuyển tiếp.

Sau bài học, người học có thể:

- Giải thích vì sao phân tích cần tiếp diễn trước, trong và sau khi xây một phần giải pháp.
- Chọn mức độ chi tiết phù hợp với quyết định sắp tới và mức chưa chắc chắn.
- Quản lý giả thuyết, câu hỏi mở, bằng chứng và quyết định thay vì chỉ quản lý danh sách yêu cầu.
- Chia công việc để học sớm mà không phát hành một luồng thiếu kiểm soát.
- Cập nhật đặc tả và tiêu chí nghiệm thu khi có thông tin mới.
- Đánh giá kết quả bằng dữ liệu đúng nghĩa và quyết định việc cần phân tích tiếp.

**Tình huống trong bài:** cải tiến luồng duyệt phiếu chi phí có hỗ trợ hệ thống. Các trao đổi, bản thử, kế hoạch và nhật ký bổ sung đều là dữ liệu giả lập cho học tập, không phải hoạt động đã diễn ra trên một dự án thật. Bài không gộp dữ liệu hoàn tiền, CRM, ba nhà cung cấp hoặc API giao hàng vào tình huống duyệt.

## 2. “Liên tục” nói về cách ra quyết định, không phải họp không ngừng

Phân tích liên tục không đòi hỏi phân tích mọi yêu cầu sâu như nhau ở mọi thời điểm. Nó giữ một vòng phản hồi giữa vấn đề, bằng chứng, lựa chọn và kết quả. Độ sâu tăng ở nơi sắp ra quyết định, nơi có rủi ro cao hoặc nơi thiếu thông tin có thể làm công việc đi sai hướng.

Có thể nhìn theo ba mức:

| Mức nhìn | Câu hỏi chính | Kết quả phân tích phù hợp |
|---|---|---|
| Định hướng | Vấn đề nào đáng giải quyết và kết quả nào cần đạt? | Nhu cầu, mục tiêu, phạm vi, tác nhân, ràng buộc và giả thuyết giá trị |
| Chuẩn bị phần sắp làm | Hành vi nào, dữ liệu nào và điều kiện nào cần rõ để thực hiện? | Quy tắc, ví dụ, phụ thuộc, yêu cầu và tiêu chí kiểm tra |
| Kiểm chứng và sử dụng | Kết quả đã tạo có đúng và có ích trong phạm vi nào? | Bằng chứng nghiệm thu, phản hồi, số đo, Gap và quyết định tiếp theo |

Ba mức có thể cùng tồn tại. Trong lúc đội thực hiện một phần đã đủ rõ, BA cùng các bên có thể làm rõ phần kế tiếp và xem lại phản hồi của phần trước. Điều đó không có nghĩa BA phải hoàn thành toàn bộ phần phân tích trước đội đúng một nhịp cố định, hay mọi công việc luôn phải đi qua một lịch giống nhau.

“Phân tích vừa đủ” có nghĩa đủ để quyết định an toàn và có thể kiểm tra trong phạm vi đang xét. Nó không phải lý do bỏ quy tắc, dữ liệu hoặc trách nhiệm quan trọng. Một câu chuyện ngắn có thể phù hợp để mở trao đổi, nhưng không tự thay thế sự hiểu đúng giữa người thực hiện và người chấp nhận.

Một cuộc họp có thể không tạo thêm hiểu biết. Một dữ liệu đối chiếu hoặc ví dụ biên có thể giải quyết vấn đề nhanh hơn nhiều. Cần hỏi hoạt động phân tích đang giảm điều chưa biết nào và hỗ trợ quyết định gì.

## 3. Giữ chu kỳ vấn đề — giả thuyết — bằng chứng — quyết định

Một chu kỳ có thể tổ chức như sau:

1. **Nhận diện điều chưa rõ:** vấn đề, nhu cầu, rủi ro hoặc chênh lệch đang ảnh hưởng quyết định.
2. **Nêu giả thuyết:** điều gì có thể đang gây vấn đề, và thay đổi nào có thể giúp.
3. **Chọn cách học:** phỏng vấn, quan sát, mô hình, dữ liệu, bản thử hoặc phép kiểm tra.
4. **Thu bằng chứng:** ghi phạm vi, nguồn, kết quả và giới hạn.
5. **Ra quyết định:** giữ, sửa, tách, đổi ưu tiên, thử thêm hoặc dừng theo thẩm quyền.
6. **Cập nhật hiện vật:** yêu cầu, quy trình, quy tắc, dữ liệu, tiêu chí kiểm tra và lộ trình liên quan.
7. **Theo dõi hệ quả:** kết quả mới có giải quyết vấn đề hay tạo vấn đề khác không?

Ví dụ:

> Quan sát giả lập: phiếu được đổi cấp nhiều lần. Giả thuyết: danh mục người duyệt hoặc quy tắc ngưỡng chưa được sử dụng nhất quán. Cách học: đối chiếu cấp giao đầu với số tiền, chứng từ, lịch sử và phiên bản danh mục. Quyết định tiếp theo phụ thuộc kết quả; chưa tự chọn thêm thông báo làm giải pháp.

Không đồng nhất quan sát với nguyên nhân. “Có nhiều lần đổi cấp” không tự chứng minh danh mục sai. Có thể có phiếu chưa đủ điều kiện, thay dữ liệu, lỗi quy tắc hoặc lỗi sử dụng. Phân tích cần làm rõ trước khi khóa cách thực hiện.

Không đồng nhất giả thuyết với cam kết. Một ý tưởng được đưa vào để thử không có nghĩa tổ chức đã hứa xây đầy đủ. Kết quả của việc học có thể là không tiếp tục ý tưởng đó.

## 4. Làm rõ đủ phần nền trước khi đi nhanh

Thích ứng vẫn cần một cơ sở chung để các bên không hiểu thành những sản phẩm khác nhau. Trước khi thực hiện phần đầu, thường cần xác định:

- Vấn đề và kết quả mong muốn cho ai.
- Phạm vi quy trình, hệ thống và dữ liệu.
- Các vai trò sử dụng, quyết định, chấp nhận và duy trì.
- Quy tắc bắt buộc và điều kiện không được đánh đổi.
- Nguồn dữ liệu cùng cách biết kết quả thay đổi.
- Những giả định lớn cần kiểm chứng sớm.

Không nhất thiết đặc tả chi tiết mọi trường và màn hình xa trong tương lai. Nhưng nếu chưa biết ai có quyền duyệt hoặc số tiền nào thuộc cấp nào, đó là câu hỏi nền của phần sắp làm, không phải chi tiết có thể lờ đi vì muốn bắt đầu nhanh.

Có thể mô hình hóa phạm vi quy trình bằng một sơ đồ ngắn, ghi quy tắc trong bảng quyết định và xác định các nguồn dữ liệu chính. Hiện vật nên đủ để cùng thảo luận và kiểm tra, không cần dài để được coi là nghiêm túc.

Một ranh giới giả lập trong bài là hỗ trợ kiểm tra, phân cấp và theo dõi xử lý; chưa bao gồm tự thay chính sách chi tiêu hoặc thực hiện thanh toán. Ranh giới này cần được chủ quy trình xác nhận nếu làm thật. Không để một yêu cầu về báo cáo kéo theo giả định hệ thống đã có quyền thực hiện giao dịch tiền.

## 5. Chọn mức độ chi tiết bằng quyết định và rủi ro

| Phần công việc | Mức làm rõ phù hợp | Ví dụ đầu ra |
|---|---|---|
| Ý tưởng còn xa, chưa được chọn | Mô tả vấn đề, người hưởng, giả thuyết và điều chưa biết | Một mục khám phá có câu hỏi cụ thể |
| Phần có khả năng làm tiếp | Làm rõ giá trị, phạm vi, phụ thuộc và cách kiểm chứng | Sơ đồ luồng, ví dụ và công việc cần làm rõ |
| Phần sắp xây hoặc cấu hình | Hành vi, quy tắc, dữ liệu, ngoại lệ và tiêu chí nghiệm thu đủ rõ | Bộ ca thử gắn yêu cầu và nguồn dữ liệu |
| Phần đang thực hiện | Trả lời câu hỏi phát sinh, kiểm tra ảnh hưởng và giữ cách hiểu chung | Quyết định cập nhật, bản quy tắc và ví dụ liên quan |
| Phần đã được giao | Xác minh đúng yêu cầu, sử dụng và kết quả | Dữ liệu nghiệm thu, phản hồi và quyết định ưu tiên tiếp |

Các phần có rủi ro khó đảo ngược hoặc kiểm soát quan trọng có thể cần làm rõ sâu sớm hơn. Phần trải nghiệm có thể được thử bằng bản mẫu trước khi thiết kế đầy đủ. Không có quy tắc rằng mọi thông tin phải chờ đúng ngày bắt đầu xây mới được hỏi.

Một đội có thể thống nhất các dấu hiệu “đủ rõ để bắt đầu” và “đủ bằng chứng để chấp nhận”. Trong bài, đó là thỏa thuận làm việc của đội cần được xác nhận, không phải nghi thức bắt buộc của mọi cách phát triển Agile.

Nếu một câu hỏi còn mở không ảnh hưởng bước hiện tại, ghi người xử lý và mốc cần có, rồi tiếp tục phần độc lập. Nếu câu hỏi liên quan thứ tự kiểm soát hoặc quyền thực hiện của chính phần sắp làm, không coi nó chỉ là ghi chú để làm sau.

## 6. Trách nhiệm phân tích được cộng tác, quyền quyết định vẫn rõ

| Vai trò | Đóng góp cần có trong tình huống |
|---|---|
| Chủ quy trình hoặc người sở hữu quy tắc | Xác nhận chính sách, trách nhiệm, ngoại lệ và điều kiện chấp nhận nghiệp vụ |
| Người dùng đại diện | Mô tả công việc thực, khó khăn, dữ liệu và phản hồi khi thử |
| Người chịu trách nhiệm ưu tiên sản phẩm hoặc phạm vi | Xem giá trị, thứ tự, phạm vi và sự đánh đổi theo thẩm quyền được giao |
| BA | Làm rõ nhu cầu, mô hình, giả thuyết, yêu cầu, liên kết bằng chứng và tác động thay đổi |
| Đội thực hiện và người kiểm tra | Làm rõ tính khả thi, ước lượng, cách thực hiện, ca kiểm tra và giới hạn kỹ thuật |
| Chủ dữ liệu | Giải thích nguồn, khóa, sự kiện, chất lượng và cách đối chiếu |
| Vận hành và quản lý nguồn lực | Chuẩn bị hỗ trợ, danh mục, phân công và cách duy trì sau đưa vào dùng |

Các tên vai trò là mô tả trách nhiệm, không yêu cầu mỗi vai trò phải là một người riêng. Cách tổ chức thực tế có thể khác. Điều cần giữ là ai có quyền xác nhận điều gì và ai chịu việc còn lại.

BA không tự thay ngưỡng duyệt vì muốn làm luồng đơn giản. Người ưu tiên sản phẩm cũng không tự tạo bằng chứng rằng quy tắc đã chạy đúng. Một người dùng góp ý màn hình chưa đủ để kết luận chính sách cần đổi.

Khi các bên bất đồng, BA ghi các cách hiểu, dữ liệu và tác động, rồi đưa tới đúng người có thẩm quyền. Không âm thầm chọn một bên để tài liệu trông như đã thống nhất.

## 7. Ghi điều chưa biết thành việc có thể xử lý

Một sổ ngắn có thể giữ:

| Mã | Điều chưa biết hoặc giả thuyết | Quyết định bị ảnh hưởng | Cách kiểm chứng | Người xử lý và mốc cần xác nhận |
|---|---|---|---|---|
| U1 | Có phải phiếu thiếu chứng từ vẫn được tạo cấp? | Chấp nhận luồng phân cấp | Chạy trường hợp thiếu và xem dấu vết tạo cấp | Chủ quy trình, đội thực hiện; trước chấp nhận dùng |
| U2 | Dữ liệu có mốc bắt đầu thực tế không? | Thiết kế và đo chờ | Đối chiếu loại sự kiện với công việc thật | Chủ dữ liệu cùng người xử lý; trước báo cáo kết quả |
| U3 | Người duyệt có thể dùng màn hình trạng thái tối thiểu không? | Có cần thông báo chủ động trong phần đầu | Quan sát và thử nhiệm vụ theo vai trò | Người dùng đại diện và BA; trước chốt cách hỗ trợ |
| U4 | Ai cập nhật danh mục khi người duyệt đổi? | Khả năng vận hành bền | Làm rõ trách nhiệm, quyền và thử thay đổi mẫu | Chủ quy trình, vận hành; trước dùng luồng thật |

Đây là các câu hỏi giả lập để định hướng học tập, không phải phát hiện đã có trên một hệ thống thật. Sau kiểm chứng, ghi kết quả, nguồn và quyết định thay vì chỉ xóa mục khỏi danh sách.

Nếu U1 cho thấy chọn cấp rồi xóa khi trả lại, kết luận là đã quan sát không đáp ứng, không giữ mãi nhãn “chưa rõ”. Nếu U2 chưa có dữ liệu, không dùng hoàn tất thay bắt đầu để đóng câu hỏi. Nếu U3 cho thấy thiết kế không giúp công việc, có thể đổi giả thuyết hỗ trợ mà vẫn giữ mục tiêu người dùng biết việc cần làm.

Ưu tiên học về phần có thể làm đổi quyết định hoặc gây sửa nhiều trước khi đầu tư sâu. Không cần kiểm chứng mọi ý tưởng xa với cùng công sức. Nhưng một kiểm soát bắt buộc không được bỏ qua chỉ vì có nhiều ý tưởng dễ trình diễn hơn.

## 8. Quy tắc duyệt và các ví dụ tạo cách hiểu chung

Dữ kiện nghiệp vụ của bài:

1. Trước tiên kiểm tra số tiền là **số nguyên dương**. Số 0, số âm và số có phần thập phân không hợp lệ. Không làm tròn để hợp lệ hóa.
2. Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung **trước khi chọn hoặc tạo cấp duyệt**.
3. Chỉ phiếu hợp lệ và đủ chứng từ mới được chọn cấp: dưới 20.000.000 đồng là trưởng bộ phận, từ 20.000.000 đồng là giám đốc.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Một câu chuyện hoặc mô tả nhu cầu có thể là:

> Người kiểm tra muốn chỉ những phiếu đủ điều kiện mới được giao đúng cấp, để tránh phân công sớm và sửa cấp không cần thiết.

Câu này mở trao đổi nhưng chưa đủ để xây và nghiệm thu. Cần các ví dụ:

| Ca | Số tiền, đồng | Chứng từ | Kết quả kỳ vọng |
|---|---:|---|---|
| T01 | 0 | Thiếu | Dừng ở kiểm tra số tiền, không chọn cấp |
| T02 | -100.000 | Đủ | Dừng vì số tiền không hợp lệ, không chọn cấp |
| T03 | 12.000.000,5 | Đủ | Từ chối số không nguyên, không làm tròn, không chọn cấp |
| T04 | 12.000.000 | Thiếu | Trả lại bổ sung trước chọn hoặc tạo cấp |
| T05 | 20.000.000 | Thiếu | Trả lại bổ sung trước chọn hoặc tạo cấp |
| T06 | 19.999.999 | Đủ | Chọn trưởng bộ phận |
| T07 | 20.000.000 | Đủ | Chọn giám đốc |
| T08 | 20.000.001 | Đủ | Chọn giám đốc |

Các ví dụ làm rõ đầu vào sai, thứ tự và giá trị đúng ngưỡng. Chúng không tự bao phủ quyền thao tác duyệt, mọi dạng nhập, tải hoặc mọi dữ liệu vận hành. Nếu phạm vi có thêm kênh nhập, phải làm rõ và kiểm tra kênh đó.

Một mô hình BPMN có thể làm rõ trách nhiệm và đường trả lại. Một bảng quyết định có thể làm rõ điều kiện trước cấp. Khi thay đổi một quy tắc được xác nhận, cần cập nhật cả mô hình và các ví dụ liên quan; không để một bảng nói “từ 20” còn câu chuyện khác nói “trên 20”.

## 9. Chia nhỏ để học sớm, giữ điều kiện trước vận hành

Có thể tạo các phần công việc khác nhau:

| Phần | Mục đích | Bằng chứng có thể thu | Giới hạn |
|---|---|---|---|
| Khám phá quy tắc và dữ liệu | Giải quyết U1, U2, U4 | Mô hình, nguồn sự kiện, trách nhiệm và câu hỏi đã làm rõ | Chưa có một luồng được thực hiện |
| Bản thử với dữ liệu giả lập | Kiểm tra cách hiểu và hành vi chính | T01–T08, đầu vào, kết quả và dấu vết | Chưa chứng minh dữ liệu thật, quyền và vận hành |
| Luồng đầu-cuối trong phạm vi kiểm tra | Ghép kiểm soát, danh mục, quyền và sự kiện | Kiểm tra tích hợp cùng ngoại lệ, dữ liệu và người thực hiện | Chưa tự cho phép dùng thật nếu chưa được chấp nhận |
| Sử dụng hạn chế được phép | Học từ công việc thực trong phạm vi đã chốt | Chất lượng, áp dụng, chờ, người còn chờ và phản hồi | Không tự đại diện mọi đơn vị hoặc loại phiếu |
| Điều chỉnh và mở rộng | Xử lý điểm nghẽn được chứng minh | Kiểm tra lại phần đổi cùng điều kiện phạm vi mới | Không mở rộng chỉ vì hết một nhịp thời gian |

Một phần chỉ kiểm tra số tiền có thể hữu ích để phát triển. Nó chưa phải luồng duyệt thật chấp nhận được nếu thiếu kiểm tra chứng từ và cấp. Một phần báo cáo có thể được thử trên dữ liệu mẫu trước, nhưng trước công bố chỉ số vận hành phải có nguồn sự kiện đúng.

Có thể triển khai một phạm vi hẹp nếu phạm vi đó tạo kết quả độc lập, giữ đủ kiểm soát và được chấp nhận. “Hẹp” không phải chỉ chọn phiếu thuận lợi để che lỗi ở ca còn lại. Hạn chế nào phải được công khai và có cách xử lý hồ sơ ngoài phạm vi.

Người thực hiện có thể chuẩn bị các phần song song với điều kiện đầu vào đủ rõ. Điểm ghép cần được kiểm tra. Đừng kết luận một luồng hoàn chỉnh sẽ đúng chỉ vì các phần riêng đều đã được đánh dấu xong.

## 10. Đi qua một vòng phân tích trong tình huống giả lập

Các bước dưới đây là diễn biến học tập giả định, không phải biên bản của dự án thật.

### 10.1. Khám phá: chưa chọn cách thực hiện quá sớm

Người dùng nêu “phải chuyển phiếu nhiều lần, hãy thêm thông báo cho người duyệt”. BA ghi nhận nhu cầu biết và nhận xử lý đúng phiếu, nhưng chưa coi thông báo là giải pháp đã chọn.

Nhóm cần phân biệt: chuyển vì cấp sai, vì người nhận vắng, vì phiếu chưa đủ điều kiện hay vì người dùng không thấy hàng chờ? Cùng một số lần chuyển có thể có các nguyên nhân khác nhau. Việc phân tích tiếp theo là xem một số trường hợp có mã và lịch sử, quan sát công việc và xác nhận quy tắc.

Kết quả có thể dẫn tới thay danh mục, sửa luồng, làm rõ trách nhiệm hoặc hỗ trợ thông báo. Không cần phân tích toàn bộ thiết kế thông báo trước khi biết nó có tác động tới vấn đề chính không.

### 10.2. Làm rõ: biến yêu cầu ngắn thành ví dụ kiểm tra

Đội có mô tả đầu tiên: “Nếu số tiền từ 20 triệu, chọn giám đốc; còn lại chọn trưởng bộ phận”. Mô tả này bỏ các điều kiện trước phân cấp. Nó cũng có thể cho số 0 hoặc số thập phân đi vào nhánh “còn lại”.

BA cùng chủ quy trình và đội thực hiện bổ sung thứ tự số nguyên dương → chứng từ → ngưỡng, cùng T01–T08. Nhóm thống nhất cách biết phiếu chưa từng được tạo cấp, thay vì chỉ kiểm tra cấp hiện tại.

Hiện vật thay đổi gồm bảng quyết định, luồng trả lại, mô tả yêu cầu và ca nghiệm thu. Không chỉ nhắn một câu trong buổi họp rồi để các bảng chính còn mâu thuẫn.

### 10.3. Trong khi thực hiện: giải quyết câu hỏi đúng thời điểm

Đội hỏi “nếu chưa đủ chứng từ, có thể tính trước cấp rồi không gửi cho người duyệt không?”. Theo dữ kiện bài, yêu cầu là trả lại trước khi chọn hoặc tạo cấp. Vì vậy, không tự coi việc chưa gửi thông báo là đã đáp ứng. Cần sửa cơ chế hoặc làm rõ với đúng chủ quy tắc; không thay nghĩa trong khi xây.

Một câu hỏi khác là “mốc bắt đầu lấy lúc mở màn hình hay lúc thực sự nhận xử lý?”. Đề chỉ yêu cầu bắt đầu xử lý thực tế. Nhóm cần quan sát hành vi và xác nhận sự kiện nào đại diện đúng trong phạm vi, cùng cách ghi khi người dùng mở nhưng chưa xử lý. Không tự gán mọi lần mở là bắt đầu nếu chưa có căn cứ.

Những câu hỏi này có thể làm thay công việc và ước lượng. Người phụ trách phạm vi cần xem tác động, thay vì yêu cầu đội giữ cả ngày cũ và phạm vi mới mà không đánh giá.

### 10.4. Xem bản thử: một trạng thái cuối đúng có thể che hành vi sai

Giả định T05 cho thấy hệ thống tạo cấp giám đốc, sau đó trả lại thiếu chứng từ và xóa cấp khỏi màn hình. Kết quả này không đáp ứng thứ tự kiểm soát.

Nhóm giữ đầu vào, dấu vết tạo và xóa, phiên bản cùng điều kiện thử. Ghi “đã quan sát không đáp ứng”, không gọi là “chưa rõ” hoặc “đạt vì cuối cùng trả lại”. Đưa việc sửa vào phạm vi theo cơ chế ưu tiên được thống nhất, giữ điều kiện chưa dùng luồng thật.

Sau khi có bản sửa, chạy lại các ca thiếu chứng từ và những nhánh bị ảnh hưởng, gồm đầu vào sai và các giá trị quanh ngưỡng. Thông báo sửa xong chưa tự là bằng chứng đạt. Chỉ cập nhật trạng thái những yêu cầu đã có kết quả phù hợp trong phiên bản mới.

### 10.5. Sau khi dùng trong phạm vi được phép: tiếp tục hỏi về giá trị

Giả định luồng đã được chấp nhận theo các điều kiện kiểm tra. BA vẫn cần xem người dùng có làm đúng, danh mục có được duy trì và dữ liệu có phản ánh công việc thật không.

Nếu chờ còn cao, không tự kết luận cần thêm thông báo. Có thể là thiếu người nhận, khối lượng tập trung hoặc phiếu khó bị chậm. Các dữ liệu ở mục 12 giúp đặt câu hỏi, nhưng chưa tự chứng minh nguyên nhân.

Một phần đã hoàn thành về kỹ thuật có thể vẫn cần cải thiện công việc hoặc đo lại. Đó là lý do phân tích tiếp tục sau giao tính năng, thay vì chỉ mở thêm yêu cầu khi có lỗi màn hình.

## 11. Giữ truy vết đủ nhẹ để cập nhật được

Một nhóm không cần viết lại mọi tài liệu sau mỗi trao đổi. Cần xác định hiện vật nào là nơi giữ cách hiểu hiện tại và liên kết tới bằng chứng, quyết định. Ghi chú hội thoại có ích nhưng không nên là nguồn duy nhất của một quy tắc quan trọng.

Một bộ liên kết tối thiểu trong ca:

| Mã yêu cầu | Nội dung | Bằng chứng chính | Cần cập nhật khi nào? |
|---|---|---|---|
| R1 | Chặn số tiền không phải nguyên dương trước chọn cấp | T01–T03, đầu vào và dấu vết | Đổi kênh nhập, định dạng hoặc cơ chế kiểm tra |
| R2 | Thiếu chứng từ thì trả lại trước tạo cấp | T04–T05, trình tự sự kiện | Đổi thứ tự luồng hoặc cách xử lý bổ sung |
| R3 | Dưới/từ 20 triệu đúng cấp khi đủ điều kiện | T06–T08, bảng quy tắc và danh mục | Đổi ngưỡng, cơ cấu hoặc danh mục |
| R4 | Quyền ghi quyết định phù hợp thẩm quyền được xác nhận | Ca vai trò được phép và không được phép cần thiết kế riêng | Đổi vai trò, quyền hoặc phạm vi sử dụng |
| R5 | Đo được chờ và trạng thái đúng nghĩa | Ca giao, bắt đầu, chưa bắt đầu, thiếu mốc | Đổi sự kiện, nguồn, báo cáo hoặc cách thao tác |
| R6 | Giữ lần giao đầu và lịch sử sửa cấp | Ca đổi cấp và dữ liệu xuất | Đổi lưu lịch sử, di chuyển dữ liệu hoặc cách tính |

R4 là yêu cầu bổ sung giả lập cho phạm vi thao tác duyệt; T01–T08 không tự bao phủ nó. Không lấy cùng một biên bản chọn đúng cấp để chứng minh người không có quyền bị chặn.

Một bản ghi quyết định có thể gồm mã, vấn đề, các cách hiểu, căn cứ, người có thẩm quyền, lựa chọn, phần bị ảnh hưởng và ngày hoặc mốc. Nếu chưa có quyết định, giữ trạng thái cần xác nhận, không viết như đã thống nhất.

Khi tìm thấy một lỗi, liên kết yêu cầu, ca thất bại và việc sửa. Khi có yêu cầu mới, liên kết nhu cầu và lý do. Hai tình huống có thể cùng cần công việc nhưng cách giải thích khác nhau: khắc phục để đạt quy tắc đã có khác với thêm một tiện ích chưa nằm trong phạm vi.

Không ghi đè kết quả thử cũ để chỉ còn bản thành công. Giữ phiên bản và phép kiểm tra lại giúp người đọc biết lỗi đã được phát hiện, sửa thế nào và phạm vi nào mới được xác nhận.

## 12. Dữ liệu sử dụng tạo câu hỏi phân tích tiếp theo

### 12.1. Định nghĩa trước khi tính

**Thời gian chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao hàng duyệt lần đầu.**

Nếu sửa cấp, giữ mốc giao đầu để không xóa phần chờ do sai phân công. Muốn đo từng chặng cần chỉ số riêng. Không dùng mốc hoàn tất thay bắt đầu.

Phiếu chưa bắt đầu cần báo số lượng và tuổi hàng chờ tại mốc chốt. Phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu, không phải chưa bắt đầu. Không gán cả hai thời gian chờ bằng 0. Thời gian lập hoặc bổ sung chứng từ trước khi đủ điều kiện giao hàng chờ cần đo riêng nếu đánh giá toàn trình.

**Tỷ lệ sai cấp = số phiếu đủ điều kiện bị giao sai ở lần đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ; mỗi mã phiếu tính một lần. Sửa đúng sau đó không xóa lỗi đầu tiên. Giao phiếu không hợp lệ hoặc thiếu chứng từ là lỗi kiểm soát đầu vào, báo riêng và không thuộc mẫu số này. Mẫu số bằng 0 thì tỷ lệ chưa xác định, không báo 0%.

### 12.2. Nhật ký độc lập để thực hành đọc dữ liệu

Bộ **OBS** sau là dữ liệu giả lập riêng để giải thích số đo, **không phải kết quả của bản sửa hoặc của một pilot thật ở mục 10**. Cohort gồm sáu mã phiếu duy nhất gửi trong [08:00, 09:00), chốt quan sát 10:00 cùng ngày; tính phút lịch. Tất cả mốc bảng cùng ngày. Dấu “—” được giải thích bằng trạng thái, không phải giá trị 0.

| Phiếu | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao đầu | Bắt đầu | Thông tin tại mốc chốt |
|---|---:|---|---|---|---|---|
| V01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| V02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:30 | Sửa giám đốc 09:15 rồi bắt đầu |
| V03 | 22.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| V04 | 10.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| V05 | 12.000.000 | Thiếu | Giám đốc | 09:25 | — | Chưa bắt đầu; bị giao khi thiếu chứng từ |
| V06 | 0 | Thiếu | — | — | — | Trả lại sửa số tiền; chưa chọn cấp |

Các kết quả có thể đối chiếu:

- V01–V04 là bốn phiếu đủ điều kiện đã được giao lần đầu. V02 sai cấp lần đầu, nên tỷ lệ sai cấp **1/4 = 25%**.
- V01 chờ 10 phút; V02 chờ 25 phút tính từ 09:05, không đặt lại từ lúc sửa. Trung bình của **hai phiếu đủ điều kiện có đủ mốc** là **17,5 phút**.
- V03 là một phiếu đủ điều kiện chưa bắt đầu, tuổi hàng chờ **50 phút** tại 10:00.
- V04 là một phiếu đủ điều kiện đã bắt đầu nhưng thiếu mốc. Không xếp V04 vào nhóm chưa bắt đầu hoặc cho chờ bằng 0.
- V05 là một lỗi giao phiếu thiếu chứng từ, báo riêng. V06 không hợp lệ về số tiền và chưa được giao, không thuộc tập đủ điều kiện đã giao.

Một báo cáo chỉ ghi 17,5 phút sẽ bỏ mất điều quan trọng: có phiếu đang chờ 50 phút, dữ liệu bắt đầu thiếu và lỗi kiểm soát đầu vào. Đây là những câu hỏi cho vòng phân tích tiếp, không phải chi tiết có thể bỏ để tổng kết nhanh.

Không dùng mẫu sáu phiếu để kết luận tác động của bản sửa, mức cải thiện hoặc năng suất năm. Không nhân chờ với đơn giá lao động vì chờ của hồ sơ khác thời gian người làm việc. Nếu cần đối soát bằng SQL, phải có lược đồ và dữ liệu nguồn thực tế; bài không cung cấp để tuyên bố đã chạy một truy vấn thật.

### 12.3. Chọn việc điều tra tiếp theo

| Dữ kiện OBS | Câu hỏi phân tích có ích | Điều chưa được tự kết luận |
|---|---|---|
| V02 sai cấp dù đúng ngưỡng 20 triệu | Bảng quy tắc, danh mục hay thao tác nào tạo lần giao đầu? | Chưa biết chắc lỗi do người hay phần mềm |
| V03 còn chờ | Ai nhận, tải công việc và độ phức tạp thế nào? | Chưa có căn cứ mọi phiếu giám đốc đều chờ lâu |
| V04 thiếu mốc | Nguồn không ghi, người chưa làm đúng hay dữ liệu xuất thiếu? | Không coi là chưa bắt đầu hoặc tự lấy giờ hiện tại |
| V05 thiếu chứng từ vẫn được giao | Thứ tự kiểm tra bị bỏ qua ở kênh hay điều kiện nào? | Không dùng sai cấp để che lỗi đầu vào khác bản chất |

Các việc điều tra có thể gồm hỏi người xử lý, xem lịch sử và phiên bản, thử cùng kênh tạo phiếu hoặc kiểm tra dữ liệu xuất. Sau đó mới chọn việc sửa hoặc hỗ trợ phù hợp. Phân tích liên tục làm vòng học ngắn hơn, không làm bằng chứng ít cần thiết hơn.

## 13. Xử lý phản hồi và thay đổi mà không mất kiểm soát phạm vi

Phản hồi mới có thể thuộc những loại khác nhau:

| Loại | Ví dụ | Hướng xử lý |
|---|---|---|
| Lỗi so với quy tắc đã có | Chọn cấp khi thiếu chứng từ | Giữ Gap, sửa và thử lại trước chấp nhận phần liên quan |
| Làm rõ điều còn mơ hồ | Thế nào là bắt đầu xử lý thực tế? | Xác nhận định nghĩa, tác động dữ liệu và ca kiểm tra |
| Nhu cầu mới | Muốn nhận bản tổng hợp hàng chờ mỗi sáng | Làm rõ giá trị, vai trò, phụ thuộc và ưu tiên theo thẩm quyền |
| Thay đổi chính sách | Tổ chức đề nghị thay cơ cấu hoặc thẩm quyền | Cần người có quyền xác nhận; phân tích tác động trước cập nhật |
| Dữ liệu hoặc giả định không đúng | Danh mục mẫu không phản ánh đơn vị thật | Sửa giả định, phạm vi và kế hoạch kiểm chứng |

Không gọi mọi phát hiện là yêu cầu mới để tránh sửa lỗi của yêu cầu đã thống nhất. Cũng không gọi mọi mong muốn mới là lỗi để tự đưa vào phạm vi mà không xem công sức và ưu tiên.

Một thay đổi cần hỏi: ảnh hưởng người nào, luồng nào, dữ liệu nào, quy tắc nào, quyền nào, phần đã giao nào và cách đo nào? Khi ngưỡng được thay theo quyết định hợp lệ, phải cập nhật bảng quyết định, câu chuyện, cấu hình và ca biên; không chỉ đổi một con số trên giao diện.

Nếu thay đổi ảnh hưởng phần đang thực hiện, người phụ trách phạm vi và đội xem lại việc đang cam kết. Có thể đổi phạm vi, thứ tự hoặc thời gian theo cơ chế tổ chức. “Thích ứng” không có nghĩa đưa mọi yêu cầu mới vào ngay mà không xét hệ quả.

Một thay đổi có thể bị hoãn hoặc không thực hiện sau phân tích. Cần ghi lý do và người quyết định, không để nó trôi trong hội thoại như thể đã được hứa.

## 14. Tổ chức nhịp phân tích theo luồng công việc

Một nhóm có thể kết hợp các hoạt động sau tùy quy mô và mức chưa chắc chắn:

- Trao đổi trực tiếp khi có câu hỏi chặn việc đang làm, với người có khả năng trả lời.
- Làm rõ phần sắp tới dựa trên giá trị, phụ thuộc và rủi ro, không phân tích sâu mọi mục còn xa.
- Xem bản thử hoặc phần hoàn chỉnh để kiểm tra cách hiểu bằng ví dụ và dữ liệu.
- Xem kết quả sử dụng, các phản hồi và chỉ số sau một kỳ được xác định.
- Rà cách cộng tác, phát hiện những chỗ phải chờ, làm lại hoặc mất dấu quyết định.

Nhịp cụ thể cần phù hợp với đội. Không có dữ kiện để áp một lịch một hay hai tuần thành yêu cầu bắt buộc của bài. Một câu hỏi kiểm soát phát hiện hôm nay không nên chờ tới buổi họp định kỳ nếu việc tiếp tục có thể tạo kết quả sai.

Cần hạn chế mở quá nhiều phần phân tích cùng lúc khi người có quyền xác nhận là điểm nghẽn. Có thể ưu tiên giải quyết một quyết định quan trọng trước khi viết thêm nhiều mô tả dựa trên giả định đó. Đếm số tài liệu hoặc câu chuyện hoàn thành không tự cho biết nhóm đã giảm bao nhiêu điều chưa biết.

Một hoạt động khám phá nên có câu hỏi, giới hạn công sức hoặc thời gian do nhóm thống nhất, đầu ra và quyết định mong đợi. Nếu hết thời gian vẫn chưa rõ, báo phần đã biết và phần còn thiếu, rồi quyết định có cần học thêm, đổi cách kiểm chứng hay dừng. Không bịa kết luận để đóng hoạt động.

Tài liệu nên được cập nhật nơi dùng chung và có cách tìm. Không cần chép nguyên mọi trao đổi vào nhiều chỗ; cần giữ quy tắc hiện tại, ví dụ, nguồn và quyết định. Nếu chỉ một người nhớ được lý do, khả năng cộng tác và duy trì vẫn yếu.

## 15. Nhận diện những dấu hiệu phân tích đang bị gián đoạn

| Dấu hiệu | Rủi ro | Cách cải thiện |
|---|---|---|
| BA chỉ được hỏi trước lúc xây, không được xem kết quả | Hiểu sai hoặc thiếu dữ liệu không được phản hồi về yêu cầu | Tham gia kiểm chứng và quan sát kết quả với các vai trò liên quan |
| Mỗi phần phải có tài liệu hoàn chỉnh từ lâu dù chưa được chọn | Đầu tư sâu vào ý tưởng có thể bỏ, nội dung sớm lỗi thời | Làm rõ theo quyết định sắp tới và phần rủi ro cao |
| Mọi câu hỏi đều để “sẽ làm rõ khi xây” | Công việc bị chặn, kiểm soát thiếu | Xác định điều kiện đủ trước phần sắp làm |
| Người dùng chỉ nhìn màn hình cuối | Bỏ sót thứ tự, quyền, dữ liệu và ngoại lệ | Dùng tình huống, dấu vết và luồng đầu-cuối |
| Mọi góp ý đều được hứa thực hiện ngay | Phạm vi tăng mà không có quyết định đánh đổi | Phân loại, phân tích tác động và ưu tiên có thẩm quyền |
| Quy tắc chỉ còn trong lời nói | Đội và ca kiểm tra có thể hiểu khác nhau | Cập nhật một nơi giữ quy tắc cùng ví dụ liên quan |
| Bản sửa được thông báo là đạt nhưng chưa thử | Gap bị đóng trước bằng chứng | Giữ trạng thái chờ kiểm chứng theo phiên bản |
| Báo cáo chỉ đếm tính năng đã giao | Không biết người dùng dùng đúng hoặc kết quả có ích không | Liên kết đầu ra với hành vi, chỉ số và giới hạn |
| Điểm hoặc tốc độ được dùng để bỏ kiểm soát | Luồng nhanh nhưng sai nghiệp vụ | Giữ điều kiện không đánh đổi trước chấp nhận |

Không phải vấn đề nào cũng cần thêm buổi họp. Có thể cần đúng người xác nhận, quyền truy cập dữ liệu, một ví dụ cụ thể hoặc cách lưu quyết định rõ hơn. Việc cải tiến nhịp phân tích cũng nên dựa trên nguyên nhân của chờ và làm lại, thay vì chỉ tăng số hoạt động.

## 16. Bài tập thực hành

Phần này chỉ là đề bài. Hãy hoàn thành trước khi xem phần tự đối chiếu ở mục 17. Mọi tình huống và số liệu vẫn là giả lập.

### Bài tập 1 — Chọn mức phân tích

Một nhóm có ba mục: luồng duyệt sẽ xây tiếp, ý tưởng gợi ý giao diện chưa được chọn và báo cáo đang dùng bị thiếu mốc bắt đầu. Với từng mục, nêu câu hỏi cần trả lời, mức chi tiết cần có ngay, người cần tham gia và đầu ra phân tích.

Có hợp lý khi viết đặc tả đầy đủ ý tưởng giao diện trước nhưng giữ mốc bắt đầu chỉ là ghi chú không người xử lý không? Giải thích.

### Bài tập 2 — Sửa yêu cầu chưa đủ

Mô tả ban đầu: “Từ 20 triệu chọn giám đốc, còn lại chọn trưởng bộ phận”. Viết lại đủ thứ tự và chỉ ra các ca cần dùng để kiểm tra số tiền không hợp lệ, thiếu chứng từ và đúng ngưỡng.

Không tự bổ sung một SLA hay ngưỡng mới khi đề chưa xác nhận.

### Bài tập 3 — Theo dõi một phát hiện

T05 tạo cấp giám đốc trước, rồi trả lại vì thiếu chứng từ và xóa cấp. Hãy lập bản ghi gồm yêu cầu bị vi phạm, bằng chứng, trạng thái hiện tại, người cần xác nhận, việc sửa và cách kiểm tra lại. Sau khi đội báo đã sửa nhưng chưa chạy lại, có được đổi trạng thái thành đạt không?

### Bài tập 4 — Chia nhỏ an toàn

Nhóm muốn đưa phần “chọn cấp theo số tiền” vào dùng thật trước, còn kiểm tra số nguyên và chứng từ làm ở phần sau. Đề xuất có phù hợp dữ kiện không? Hãy đề xuất cách chia công việc để vẫn học sớm, nêu giới hạn bản thử và điều kiện trước dùng luồng thật.

### Bài tập 5 — Đọc nhật ký OBS

Tính lại tỷ lệ sai cấp, chờ trung bình của đúng nhóm, số và tuổi phiếu đủ điều kiện chưa bắt đầu, số phiếu đã bắt đầu thiếu mốc và lỗi đầu vào. Vì sao V02 không được tính chờ từ 09:15, V04 không được gán 0 và V05 không vào mẫu số sai cấp?

Nêu hai câu hỏi phân tích tiếp và loại bằng chứng cần thu, không khẳng định nguyên nhân đã biết.

### Bài tập 6 — Phân loại phản hồi

Phân loại và đề xuất xử lý cho bốn phát biểu:

1. “Phiếu thiếu chứng từ vẫn được giao cấp, trái bảng quy tắc đã có.”
2. “Tôi muốn nhận bản tổng hợp mỗi sáng.”
3. “Chưa thống nhất lúc mở màn hình có thật sự là bắt đầu xử lý không.”
4. “Người duyệt của một đơn vị đã đổi nhưng danh mục chưa cập nhật.”

Với phát biểu 4, nêu trách nhiệm và hiện vật nào cần làm rõ mà không tự thay chính sách hoặc tự gán tên người.

### Bài tập 7 — Thiết kế một vòng học ngắn

Giả thuyết là “thêm thông báo sẽ giảm chờ”. Viết một kế hoạch kiểm chứng có câu hỏi, đối tượng, phương pháp, chỉ số, chỉ số bảo vệ, bằng chứng và quyết định tiếp theo.

Nêu vì sao lượt mở thông báo hoặc chờ trung bình riêng nhóm đã bắt đầu chưa đủ để kết luận. Không hứa mức giảm khi chưa có đường cơ sở phù hợp.

### Bài tập 8 — Cập nhật khi điều kiện đổi

Sau khi một phần được giao, cơ cấu duyệt thay đổi theo một quyết định được phép. Lập danh sách những hiện vật và ca cần xem lại. Nêu cách phân biệt quy tắc mới, lịch sử theo quy tắc cũ và quyết định chuyển tiếp; không xóa lịch sử giao đầu để làm dữ liệu trông đúng theo cấu hình hiện tại.

## 17. Gợi ý tự đối chiếu

### Bài tập 1

Luồng sắp xây cần quy tắc, dữ liệu, ngoại lệ, quyền và ca nghiệm thu đủ rõ với chủ quy trình, đội thực hiện và chủ dữ liệu. Ý tưởng giao diện có thể giữ nhu cầu, giả thuyết, câu hỏi và một cách thử phù hợp, chưa cần đặc tả mọi chi tiết. Báo cáo đang dùng cần làm rõ nguồn sự kiện, định nghĩa bắt đầu, ảnh hưởng của dữ liệu thiếu và người xử lý trước khi tiếp tục công bố số đo như đúng.

Không nên ưu tiên đặc tả sâu một ý tưởng xa chỉ vì dễ viết trong khi câu hỏi đang làm sai kết quả không có người giải quyết. Mức phân tích phải gắn quyết định và rủi ro, không chỉ lịch tài liệu.

### Bài tập 2

Kiểm tra số tiền nguyên dương trước; không hợp lệ thì dừng, không chọn cấp và không làm tròn. Số tiền hợp lệ nhưng thiếu chứng từ thì trả lại trước tạo cấp. Chỉ đủ điều kiện mới chọn trưởng bộ phận dưới 20 triệu hoặc giám đốc từ 20 triệu.

Dùng T01–T03 cho đầu vào sai, T04–T05 cho chứng từ và T06–T08 cho hai phía cùng chính ngưỡng. Cần dấu vết thứ tự, không chỉ cấp cuối. Bộ này chưa tự chứng minh phân quyền thao tác hoặc mọi kênh nhập khác.

### Bài tập 3

T05 đã quan sát không đáp ứng R2 về thứ tự. Giữ dữ liệu phiếu, số tiền, tình trạng chứng từ, phiên bản, sự kiện tạo cấp, trả lại và xóa, cùng người quan sát. Chủ quy trình xác nhận ý nghĩa quy tắc; đội thực hiện xử lý và các vai trò kiểm tra đối chiếu lại theo phân công.

Sau thông báo sửa, giữ bản mới chờ kiểm chứng. Chạy lại thiếu chứng từ và nhánh bị ảnh hưởng, ghi phiên bản và kết quả. Không tự đổi thành đạt từ lời thông báo, không ghi đè kết quả cũ. Nếu thay đổi ảnh hưởng quyền hoặc dữ liệu, bổ sung phần kiểm tra liên quan theo phạm vi.

### Bài tập 4

Đưa vào dùng theo đề xuất đó không phù hợp: thứ tự và các kiểm tra đầu vào phải có trước phân cấp. Không cho điểm tiện ích hoặc tốc độ để bù.

Có thể phát triển kiểm tra, bảng ngưỡng và dữ liệu sự kiện từng phần; làm bản thử dữ liệu giả lập; sau đó ghép và kiểm tra đầu-cuối. Chỉ dùng thật khi đủ kiểm soát và điều kiện được chấp nhận. Một phạm vi hạn chế vẫn phải có toàn bộ quy tắc cần thiết cho những phiếu trong phạm vi, cùng cách xử lý phần ngoài phạm vi.

### Bài tập 5

V01–V04 là bốn phiếu đủ điều kiện đã giao, V02 sai cấp lần đầu: 1/4 = 25%. V01 chờ 10 phút, V02 25 phút từ 09:05, trung bình hai phiếu có đủ mốc là 17,5 phút. V03 chưa bắt đầu, tuổi chờ 50 phút. V04 đã bắt đầu nhưng thiếu mốc. V05 là một lỗi giao phiếu thiếu chứng từ; V06 chưa hợp lệ và chưa giao.

V02 không đặt lại mốc khi sửa vì làm mất khoảng chờ trước sửa. V04 không có dữ liệu chờ đúng để gán 0. V05 không đủ điều kiện, nên là lỗi đầu vào riêng chứ không ở mẫu số sai cấp đã định.

Có thể hỏi phiên bản danh mục/quy tắc nào tạo cấp đầu của V02, cần nhật ký và cấu hình; hoặc ai nhận V03 và tải công việc thực ra sao, cần trao đổi và dữ liệu phân công. Chưa đủ để khẳng định nguyên nhân hoặc mức cải thiện của một bản phát hành.

### Bài tập 6

1. Lỗi so với quy tắc đã xác nhận: giữ Gap, sửa và kiểm tra lại; chưa chấp nhận phần sai.
2. Nhu cầu mới: làm rõ người hưởng, nội dung, tần suất, quyền, giá trị và phụ thuộc rồi ưu tiên theo thẩm quyền.
3. Câu hỏi làm rõ định nghĩa sự kiện: quan sát, xác nhận mốc đại diện đúng và cách ghi; chưa dùng một định nghĩa tùy ý để báo số đo.
4. Vấn đề dữ liệu/quy trình duy trì: xác minh quyết định đổi, thời điểm, nguồn danh mục, người có trách nhiệm cập nhật và phiếu bị ảnh hưởng. Xem lại quy tắc, quyền, lịch sử, hướng dẫn và ca kiểm tra theo phạm vi.

Một phản hồi có thể dẫn tới nhiều việc, nhưng vẫn cần phân biệt căn cứ. Không gọi việc danh mục chưa cập nhật đơn giản là yêu cầu thêm tính năng thông báo khi chưa xem nguyên nhân.

### Bài tập 7

Kế hoạch nên xác định nhóm người và công việc đang chờ, làm rõ họ không biết có phiếu hay biết nhưng chưa thể xử lý. Thử một cách thông báo đủ cụ thể trong phạm vi được phép sau khi kiểm soát đã đạt; ghi nguồn trạng thái, người nhận, hành vi và phản hồi.

Đo chờ của nhóm bắt đầu với định nghĩa đúng, đồng thời số/tuổi chưa bắt đầu, thiếu mốc, sai cấp và tác động làm phiền người dùng. Giữ điều kiện khối lượng, nguồn lực và cơ cấu phiếu để giải thích giới hạn. Lượt mở thông báo chưa chứng minh người dùng nhận xử lý, còn trung bình nhóm đã bắt đầu có thể bỏ nhóm tồn lâu.

Quyết định tiếp có thể giữ, sửa thiết kế, thử thêm hoặc chọn một cách hỗ trợ khác. Không cần tự đặt một mục tiêu phần trăm không có nguồn.

### Bài tập 8

Cần xác nhận quyết định và thời điểm quy tắc mới có hiệu lực, các trường hợp đang xử lý và quyền áp dụng. Xem lại mô hình quy trình, bảng quyết định, danh mục, quyền, yêu cầu, hướng dẫn, nguồn dữ liệu và ca biên/ngoại lệ.

Giữ lịch sử từng phiên bản và lần giao theo điều kiện khi đó, cùng quyết định chuyển tiếp được tổ chức xác nhận. Không áp máy móc bảng mới lên quá khứ rồi xóa cấp đầu để làm lỗi cũ biến mất. Chạy lại các ca bị ảnh hưởng trong phiên bản mới và ghi phạm vi bằng chứng.

## 18. Mẫu giữ vòng phân tích có thể kiểm tra lại

Một bản ghi dùng lại được có thể gồm:

| Trường | Nội dung |
|---|---|
| Vấn đề và quyết định | Điều gì cần biết để chọn bước tiếp theo |
| Nhu cầu, tác nhân, phạm vi | Ai có công việc bị ảnh hưởng, hệ thống và dữ liệu nào liên quan |
| Quy tắc không đánh đổi | Điều kiện nghiệp vụ, quyền và ràng buộc cần giữ |
| Giả thuyết và câu hỏi mở | Điều đang tin, điều chưa biết và hệ quả nếu sai |
| Cách học | Phỏng vấn, quan sát, dữ liệu, bản thử hoặc phép kiểm tra, với giới hạn |
| Yêu cầu và ví dụ | Hành vi, ngoại lệ, giá trị biên và tiêu chí nghiệm thu |
| Bằng chứng | Nguồn, phiên bản, đầu vào, kết quả và phần chưa kiểm chứng |
| Quyết định và tác động | Giữ, sửa, đổi ưu tiên hoặc dừng; ai xác nhận và phần bị ảnh hưởng |
| Kiểm tra sau thay đổi | Chỉ số, tập đối tượng, mốc chốt và việc cần xem lại |

Không phải mỗi trường đều cần một tài liệu riêng. Một hiện vật ngắn nhưng dùng được, có nguồn và được cập nhật thường hỗ trợ cộng tác tốt hơn nhiều bản mô tả không còn nhất quán. Mức chi tiết phải phục vụ quyết định và việc thực hiện, đồng thời giữ đủ dấu vết cho người không dự trao đổi có thể hiểu.

Phân tích liên tục nối việc học với hành động trong suốt vòng đời: hiểu nhu cầu, mô hình hóa quy trình và quy tắc, làm rõ yêu cầu, kiểm chứng phần được tạo và đánh giá kết quả sử dụng. Khi các vòng này có bằng chứng và thẩm quyền rõ, đội có thể thích ứng cách làm mà vẫn bảo vệ kiểm soát nghiệp vụ và giá trị cần đạt.
