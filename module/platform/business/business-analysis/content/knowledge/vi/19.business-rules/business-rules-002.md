# Khảo sát quy tắc từ chuyên gia, tài liệu và hành vi hệ thống

Quy tắc nghiệp vụ thường nằm rải rác: một chuyên gia nhớ cách xử lý, tài liệu ghi điều kiện tổng quát, còn hệ thống thể hiện những quyết định đã được triển khai. Ba nguồn có thể bổ sung cho nhau nhưng cũng có thể mâu thuẫn. BA cần khai thác chúng mà không nhầm điều đang xảy ra với điều được phép hoặc được yêu cầu xảy ra.

Mục tiêu khảo sát không chỉ là chép lại câu trả lời. Cần làm rõ đối tượng, điều kiện, kết quả, phạm vi, thời điểm hiệu lực và nguồn có thẩm quyền xác nhận. Các phát biểu ban đầu phải được giữ cùng xuất xứ, rồi chuẩn hóa và kiểm chứng bằng trường hợp cụ thể.

Bài học dùng quy trình phân luồng phiếu giả lập. Các lời kể, trích đoạn và dấu vết bổ sung trong bài đều là tư liệu học tập hư cấu, không phải chính sách hay dữ liệu của một tổ chức thực tế.

## 1. Biết mình đang tìm loại thông tin nào

Không phải mọi câu mô tả công việc đều là quy tắc.

| Nội dung | Ví dụ | Điều BA cần làm rõ |
|---|---|---|
| Sự kiện/dữ kiện | Phiếu có số tiền 20.000.000 đồng | Ý nghĩa, đơn vị và nguồn dữ liệu |
| Quy tắc điều kiện | Phiếu đủ điều kiện từ 20 triệu tới giám đốc | Điều kiện trước, biên, phạm vi và căn cứ |
| Trình tự quy trình | Kiểm tra chứng từ sau khi tiền hợp lệ | Thứ tự và điểm quyết định liên quan |
| Cách triển khai | Người dùng chọn cấp trên một màn hình | Hành vi công cụ, không tự coi là thẩm quyền |
| Lời kể hiện trạng | Tôi thường chọn trưởng bộ phận cho ca này | Là mô tả cách làm hay phát biểu điều phải làm? |
| Đề xuất | Nên tự động chọn cấp | Vấn đề/lợi ích và cơ chế cần kiểm chứng |
| Ngoại lệ được nhắc tới | Khi người duyệt vắng có người thay | Có quy định thật không, ai xác nhận và điều kiện nào? |

Một quy tắc có thể ảnh hưởng nhiều bước hoặc hệ thống. Không gắn cứng quy tắc vào một màn hình chỉ vì đó là nơi lần đầu BA nhìn thấy nó.

Ngược lại, không suy ra quy tắc từ một hành vi lặp lại mà chưa có căn cứ. Việc nhiều người làm giống nhau có thể phản ánh thói quen hoặc lỗi triển khai được dùng lâu ngày.

## 2. Hiểu giá trị và giới hạn của ba nguồn

| Nguồn | Điểm mạnh | Giới hạn cần kiểm tra |
|---|---|---|
| Chuyên gia/người thực hiện | Giải thích ngữ cảnh, ngoại lệ, thuật ngữ và cách xử lý thực tế | Trí nhớ, phạm vi kinh nghiệm, cách hiểu riêng và thẩm quyền xác nhận |
| Tài liệu | Có câu chữ, cấu trúc, phiên bản và căn cứ có thể truy vết | Bản nháp/cũ, phạm vi khác, thiếu chi tiết hoặc chưa được áp dụng đúng |
| Hành vi hệ thống/log | Cho thấy đường đi và kết quả được ghi nhận, có thể tái hiện | Lỗi phần mềm, cấu hình cũ, dữ liệu thiếu, logging không đầy đủ hoặc thứ tự nhận sai |

Không có nguyên tắc đơn giản rằng một loại nguồn luôn thắng mọi nguồn khác. Cần xác định loại câu hỏi và căn cứ hiệu lực. Một tài liệu đúng phiên bản có thể là căn cứ quy định; log lại cho biết hệ thống có thực hiện đúng không. Hai nguồn trả lời hai câu hỏi khác nhau.

Thẩm quyền cũng không được xác định bằng số người đồng ý. Ba lời kể giống nhau chưa tự thay thế một quy tắc có hiệu lực. Ngược lại, một tài liệu không rõ xuất xứ chưa chắc là căn cứ hiện hành chỉ vì có định dạng trang trọng.

## 3. Chuẩn bị phạm vi khảo sát và sổ nguồn

Trước khi hỏi, ghi rõ:

- Quyết định hoặc kết quả nghiệp vụ nào cần làm rõ.
- Đối tượng và phạm vi tổ chức/quy trình liên quan.
- Thuật ngữ, dữ liệu và trường hợp biên cần kiểm tra.
- Những gì đã có căn cứ và những gì mới là giả định.
- Nguồn dự kiến, khả năng xác nhận của từng nguồn và nội dung cần đối chiếu.

Có thể dùng sổ nguồn:

| Trường | Nội dung cần ghi |
|---|---|
| Mã nguồn | Định danh để liên kết tới phát biểu quy tắc |
| Loại nguồn | Phỏng vấn, tài liệu, cấu hình, log hoặc quan sát |
| Người/tài liệu/thành phần | Nguồn cụ thể và phạm vi hiểu biết |
| Phiên bản/thời điểm | Thời điểm trao đổi, bản tài liệu, phiên bản hệ thống và kỳ dữ liệu |
| Nội dung gốc | Câu phát biểu hoặc đoạn hành vi liên quan |
| Ngữ cảnh | Loại phiếu, dữ liệu, điều kiện, phần được hỏi/quan sát |
| Mức căn cứ | Quy định đã xác nhận, lời kể, quan sát hoặc giả thuyết |
| Câu hỏi mở | Phần còn thiếu, mâu thuẫn và người cần làm rõ |

Sổ nguồn không phải nơi trộn mọi nội dung thành một câu “nghiệp vụ xác nhận”. Cần giữ được ai đã xác nhận điều gì trong phạm vi nào.

## 4. Khảo sát chuyên gia bằng tình huống và phản ví dụ

### 4.1. Bắt đầu từ cách giải thích tự nhiên

Có thể hỏi:

- Khi nhận một phiếu mới, anh/chị cần biết gì để quyết định bước tiếp theo?
- Điều gì khiến phiếu được đi tiếp, phải trả lại hoặc chưa thể kết luận?
- Ai/căn cứ nào xác định cấp có thẩm quyền?
- Trường hợp nào dễ bị hiểu sai nhất?
- Anh/chị đang mô tả quy định hiện hành hay cách thực tế thường làm?

Câu hỏi cuối rất quan trọng. Một người có thể biết rõ thao tác của mình nhưng không có đủ căn cứ xác nhận toàn bộ chính sách hoặc quyền duyệt thay.

### 4.2. Dùng ca cụ thể để tìm điều kiện ẩn

Với phân luồng theo tiền/chứng từ, các câu hỏi có thể là:

| Ca hỏi | Điều muốn làm rõ |
|---|---|
| Số tiền 0 hoặc âm thì làm gì trước? | Điều kiện hợp lệ và thứ tự kiểm tra |
| Số tiền dương nhưng không nguyên thì sao? | “Dương” có đủ hay còn điều kiện nguyên? |
| Phiếu 19.999.999 đồng, đủ chứng từ đi đâu? | Nhánh dưới ngưỡng |
| Đúng 20.000.000 đồng, đủ chứng từ đi đâu? | Biên thuộc nhánh nào |
| Phiếu 25 triệu nhưng thiếu chứng từ thì chọn cấp lúc nào? | Chứng từ trước chọn cấp hay chỉ kiểm tra sau? |
| Không tra cứu được chứng từ thì có coi là thiếu/đủ không? | Phân biệt kết quả nghiệp vụ và trạng thái chưa biết |
| Bản bổ sung thay đổi số tiền thì kiểm tra lại thế nào? | Phiên bản dữ liệu và phạm vi lượt |

Không dẫn người trả lời bằng cách đưa sẵn kết luận mong muốn rồi chỉ hỏi “đúng không?”. Có thể hỏi mở trước, sau đó dùng ca biên để làm rõ và đọc lại cách hiểu.

### 4.3. Hỏi ngoại lệ mà không tự tạo ngoại lệ

Nếu có câu “trường hợp gấp thì khác”, cần hỏi: khác ở điều kiện nào, ai có quyền quyết định, bằng chứng nào được giữ và nguồn nào xác nhận? Nếu chưa có căn cứ, ghi ngoại lệ được đề cập/chưa xác minh.

Không biến một lần làm khác thành quy tắc hợp lệ. Cũng không tự thêm người thay thế, hạn xử lý hoặc quyền bỏ chứng từ chỉ để bản mô tả có đủ nhánh.

## 5. Khảo sát tài liệu theo hiệu lực và phạm vi

Khi đọc tài liệu trong một công việc BA thực tế, cần kiểm tra:

- Tài liệu thuộc phạm vi nào và được dùng cho đối tượng nào?
- Là bản nháp, bản đã xác nhận hay bản đã được thay thế?
- Có ngày/điều kiện hiệu lực và quan hệ với phiên bản khác không?
- Câu chữ có định nghĩa đơn vị, giá trị biên và điều kiện trước không?
- Có tài liệu tham chiếu như danh mục chứng từ hoặc bảng quyền chưa được cung cấp không?
- Ai có thể xác nhận cách hiểu khi có mâu thuẫn?

Một đoạn “phiếu thiếu chứng từ được trả bổ sung” chưa tự nói đầy đủ việc chọn cấp có được phép xảy ra trước đó hay không. Cần đối chiếu quy tắc liên quan và hỏi lại, không tự điền từ thói quen.

Một đoạn “dưới 20 triệu” không bao phủ toàn bộ miền nếu chưa biết từ 20 triệu được xử lý ra sao. Có thể thông tin nằm ở đoạn khác, hoặc tài liệu đang thiếu. Không coi khoảng trống câu chữ là quyền chọn tùy ý.

Nếu hai tài liệu khác nhau, giữ cả hai mã nguồn, phiên bản, phạm vi và vấn đề cần quyết định. Không âm thầm chọn bản thuận tiện nhất hoặc cộng các điều kiện lại thành một quy tắc mới chưa được xác nhận.

## 6. Khảo sát hành vi hệ thống như bằng chứng thực thi

Hệ thống giúp BA xem một phát biểu đã được triển khai ra sao. Có thể dùng dữ liệu mẫu và môi trường được phép, quan sát màn hình, kết quả quyết định, cấu hình hoặc log phù hợp với phạm vi khảo sát.

Cần ghi đủ:

| Nội dung | Vì sao cần? |
|---|---|
| Đầu vào tại thời điểm quyết định | Tránh dùng giá trị sửa sau để giải thích kết quả cũ |
| Trạng thái chứng từ | Không đánh đồng đủ, thiếu và chưa xác minh |
| Phiên bản/quy tắc có hiệu lực | Phân biệt sai logic với dùng bản cũ |
| Đường tiếp nhận | Một đường có thể kiểm tra, đường khác có thể bỏ qua |
| Cấp thực tế/lịch sử thay đổi | Không chỉ nhìn bản cuối sau sửa |
| Mốc thời gian và ý nghĩa | Phân biệt hành động xảy ra với lúc log được nhận |
| Phạm vi logging | Không thấy event chưa chắc công việc không xảy ra |

Nếu quan sát 20 triệu đủ chứng từ tới trưởng bộ phận, kết luận đầu tiên là hành vi được ghi nhận trong ca đó. Muốn kết luận quy tắc đúng phải có căn cứ nghiệp vụ; muốn kết luận nguyên nhân cần kiểm tra phiên bản, dữ liệu và đường thực thi.

Không sửa log để khớp mô hình mong muốn. Nếu nguồn thiếu hoặc các mốc không đáng tin, ghi giới hạn và đối soát trước khi kết luận thứ tự.

### Ví dụ độc lập về thứ tự và gửi trùng

Sự kiện API giao hàng có thể đến sai thứ tự, gửi trùng hoặc thất lạc. Cần đối soát theo mã vận đơn + mã sự kiện. Một bản tin “Đang giao” được nhận sau bản tin “Đã giao” không tự chứng minh quy tắc cho phép trạng thái lùi; có thể nó xảy ra trước nhưng đến muộn.

Cùng cặp khóa gửi lại không tự thành một sự kiện nghiệp vụ mới; cùng khóa khác nội dung cần đối soát. Thiếu một bản tin chưa chứng minh hoạt động không xảy ra. Không dùng số trong mã sự kiện làm thứ tự thời gian nếu mã chỉ là định danh.

Ví dụ độc lập khác: đơn hàng 900.000 đồng có hai yêu cầu hoàn riêng 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nếu hai yêu cầu duy nhất đã hoàn thành thành công và không có giao dịch khác, tổng hoàn là 500.000 đồng, còn 400.000 đồng. Ba lần nhận thông điệp không tự tạo quy tắc có ba khoản hoàn; cũng không được coi yêu cầu hoàn thứ hai hợp lệ là trùng chỉ vì cùng mã đơn hàng. Các dữ kiện này không cộng vào chỉ số phân luồng phiếu.

## 7. Chuẩn hóa phát biểu mà giữ liên kết tới nguồn

Một mẫu quy tắc có thể gồm:

| Trường | Nội dung |
|---|---|
| Mã/tên | Định danh ổn định |
| Phát biểu chuẩn hóa | Điều kiện và kết quả bằng thuật ngữ đã thống nhất |
| Đối tượng/phạm vi | Áp dụng cho loại trường hợp nào |
| Điều kiện trước | Điều gì phải được xác nhận trước khi đánh giá |
| Đầu vào/đơn vị | Giá trị, kiểu và nghĩa dữ liệu |
| Kết quả | Kết luận/quyền/ràng buộc tạo ra |
| Ngoại lệ | Chỉ ghi ngoại lệ có căn cứ; phần chưa rõ tách riêng |
| Nguồn/phiên bản | Liên kết lời kể, tài liệu, hành vi và hiệu lực |
| Trạng thái xác nhận | Ứng viên, đã xác nhận trong phạm vi, mâu thuẫn hoặc chưa đủ căn cứ |
| Ca ví dụ/phản ví dụ | Dữ liệu giúp kiểm chứng biên và điều kiện |

Khi chuẩn hóa, không âm thầm đổi “dưới” thành “không quá”, không bỏ “đủ chứng từ” và không đổi “chọn cấp” thành “đã duyệt”. Những thay đổi nhỏ về câu chữ có thể làm đổi quy tắc.

Cũng không sao chép một câu mơ hồ vào nhiều yêu cầu/mô hình rồi coi đã được làm rõ. Nên có một định nghĩa được quản lý và các nơi sử dụng liên kết tới phiên bản phù hợp.

## 8. Ví dụ đối chiếu ba nguồn trong tình huống phiếu

### 8.1. Căn cứ quy tắc của bài tập

Đối với bài này, các quy tắc được cung cấp là căn cứ để tự đối chiếu:

1. Kiểm tra số tiền là số nguyên dương trước tiên.
2. Tiền hợp lệ nhưng thiếu chứng từ: trả bổ sung trước chọn cấp.
3. Phiếu hợp lệ, đủ chứng từ dưới 20 triệu: trưởng bộ phận; từ 20 triệu: giám đốc.
4. Đo chờ và tỷ lệ sai cấp.

Đây là dữ liệu giả lập có sẵn của bài, chưa phải một chính sách tổ chức thực tế. Danh mục chứng từ, SLA, duyệt thay và quyết định chấp thuận cuối cùng vẫn chưa được cung cấp.

### 8.2. Ghi chú nguồn hư cấu để thực hành

| Mã nguồn | Nội dung ghi nhận | Cách phân loại ban đầu |
|---|---|---|
| EXP-1 | Người thực hiện nói: “Tôi thường đưa đúng 20 triệu cho trưởng bộ phận” | Lời kể cách làm; cần phân biệt với quy định |
| DOC-1 | Một bản ghi hướng dẫn chỉ có đoạn “phiếu thiếu chứng từ được trả bổ sung”, chưa nêu thứ tự chọn cấp | Nguồn câu chữ chưa đủ về quan hệ thứ tự |
| SYS-1 | Ca 20 triệu, tiền hợp lệ, chứng từ đủ đã bị phân trưởng bộ phận | Hành vi quan sát, có thể là vi phạm quy tắc đã cho |
| EXP-2 | Có người nhắc “khi người duyệt vắng thì có thể nhờ người khác” nhưng chưa có căn cứ | Ngoại lệ được đề cập, chưa xác minh |

EXP-1 và SYS-1 cùng mô tả một cách làm không khiến cách làm đó thành đúng. Theo căn cứ bài tập, đúng 20 triệu thuộc giám đốc khi đủ điều kiện. Cần giữ phát hiện sai lệch và kiểm chứng nguyên nhân.

DOC-1 cần được đọc cùng căn cứ đầy đủ của bài, trong đó trả bổ sung phải trước chọn cấp. Không dùng việc trích đoạn chưa nêu thứ tự để cho phép chọn sớm.

EXP-2 chưa đủ để sinh quyền duyệt thay. Cần xác nhận có quy định hay không, phạm vi và người có thẩm quyền; không tự gán một vai trò thay thế.

### 8.3. Quy tắc chuẩn hóa từ căn cứ đã có

| Mã | Phát biểu trong phạm vi bài | Ca cần kiểm chứng |
|---|---|---|
| BR-1 | Số tiền phải được kiểm tra trước và chỉ đạt khi là số nguyên dương | 0, số âm, số dương không nguyên |
| BR-2 | Khi tiền hợp lệ và chứng từ thiếu, trả bổ sung trước chọn cấp | 25 triệu, thiếu chứng từ |
| BR-3 | Khi tiền hợp lệ, chứng từ đủ và tiền dưới 20.000.000 đồng, cấp là trưởng bộ phận | 19.999.999 đồng, đủ |
| BR-4 | Khi tiền hợp lệ, chứng từ đủ và tiền từ 20.000.000 đồng, cấp là giám đốc | 20.000.000 và 20.000.001 đồng, đủ |

Cách xử lý cụ thể cho tiền sai và trạng thái chưa xác minh còn cần làm rõ. Không biến BR-1 thành quy tắc từ chối vĩnh viễn hoặc BR-4 thành tự động phê duyệt cuối cùng.

## 9. Xử lý mâu thuẫn bằng câu hỏi và bằng chứng

Một quy trình làm việc có thể gồm:

1. Giữ nguyên các phát biểu/quan sát và mã nguồn.
2. Kiểm tra có đang nói cùng đối tượng, phạm vi, thời điểm và phiên bản không.
3. Tạo ca phân biệt rõ hai cách hiểu, chẳng hạn đúng mốc 20 triệu.
4. Xác định ai/căn cứ nào có thể xác nhận quy tắc trong phạm vi đó.
5. Ghi kết luận, phần bị thay thế, phần còn mở và ảnh hưởng tới yêu cầu/mô hình/kiểm thử.

Không giải quyết mâu thuẫn bằng cách lấy trung bình ngưỡng, biểu quyết đơn thuần hoặc chọn hành vi hiện tại vì “hệ thống đã làm lâu rồi”. Cũng không đổi mô hình As-Is thành đúng để xóa mâu thuẫn; As-Is cần giữ điều đã quan sát, còn quy tắc/To-Be thể hiện điều cần đạt.

Nếu chưa có người/căn cứ xác nhận, trạng thái phù hợp là chưa chốt. Có thể tiếp tục khảo sát các phần độc lập nhưng không trình bày quy tắc mâu thuẫn như đã được chấp thuận.

## 10. Dùng dữ liệu thực hành để kiểm chứng và đo

Bảng sau là sáu lượt giả lập khác nhau. Các thời điểm cùng ngày, cùng múi giờ; mốc chốt 10:00. Dữ liệu được giả định đủ để xác nhận tiền/chứng từ tại lúc phân công và thứ tự được mô tả. Số tiền có đơn vị đồng; dấu “—” không phải 0.

| Lượt | Số tiền | Chứng từ/diễn biến | Cấp thực tế lần đầu | Phân công | Bắt đầu ở người nhận lần đầu |
|---|---:|---|---|---|---|
| Q01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| Q02 | 20.000.000 | Đủ; sau sai cấp có chuyển lại | Trưởng bộ phận | 09:05 | 09:25 |
| Q03 | 0 | Dừng trước chứng từ/chọn cấp | Chưa chọn | — | — |
| Q04 | 25.000.000 | Thiếu; đã chọn cấp trước, rồi trả lúc 09:20 | Giám đốc | 09:15 | — |
| Q05 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:35 |
| Q06 | 18.000.000 | Đủ; còn chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | — |

Không có mốc đúng cấp bắt đầu sau chuyển lại của Q02. Bảng không cung cấp ai đã duyệt cuối cùng.

Định nghĩa đo của bài:

> Sai cấp lần đầu = số lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên sai cấp / tổng lượt hợp lệ, đủ chứng từ có lần phân công đầu tiên.

> Chờ sau phân công = lúc người nhận lần đầu bắt đầu − lúc phân công lần đầu.

Q01, Q02, Q05, Q06 là nhóm đủ điều kiện có phân công đầu tiên. Q02 sai, nên tỷ lệ 1/4 = 25%. Q04 là vi phạm thứ tự riêng vì thiếu chứng từ mà đã chọn cấp, không được coi là đạt chỉ vì 25 triệu có vẻ phù hợp giám đốc khi đủ điều kiện.

Chờ hoàn tất trong nhóm đủ điều kiện: 10, 20, 25 phút, trung bình 55/3 ≈ 18,33 phút. Q06 có tuổi chờ mở 40 phút, báo riêng. Không điền 0 hoặc đưa 40 vào trung bình như đã bắt đầu; không tính được chờ tới đúng cấp bắt đầu của Q02 vì thiếu mốc.

Những phép tính hỗ trợ xác định vấn đề và phạm vi khảo sát. Chúng không tự cho biết nguyên nhân, xác suất tương lai hoặc mức đại diện. Chưa có SLA để gọi tuổi chờ 40 phút là vi phạm thời hạn.

## 11. Bài thực hành

### Đề bài

Dùng căn cứ bài tập, các nguồn EXP/DOC/SYS và dữ liệu Q01–Q06. Thực hiện:

1. Phân loại từng nguồn là quy tắc có căn cứ trong bài, lời kể, trích đoạn chưa đủ, hành vi quan sát hoặc ngoại lệ chưa xác minh.
2. Viết năm câu hỏi cho chuyên gia, trong đó có ca số tiền không nguyên, đúng 20 triệu và 25 triệu thiếu chứng từ.
3. Viết các trường cần kiểm tra khi xem một tài liệu để biết có dùng làm căn cứ hiện hành được không.
4. Với SYS-1, nêu đầu vào/phiên bản/đường thực thi cần giữ trước khi kết luận nguyên nhân.
5. Chuẩn hóa BR-3/BR-4 với điều kiện trước và đơn vị, không đổi “dưới” thành “không quá”.
6. Lập một bản ghi mâu thuẫn cho EXP-1/SYS-1 so với căn cứ đã cho, kèm ca phân biệt và kết luận trong phạm vi bài.
7. Giải thích vì sao EXP-2 chưa tạo quyền duyệt thay và vì sao DOC-1 không cho phép chọn cấp sớm.
8. Tính sai cấp và chờ theo định nghĩa, báo lượt còn mở; phân biệt sai cấp với vi phạm thứ tự.
9. Nêu dữ liệu cần bổ sung nếu timestamp chỉ là lúc hệ thống phân tích nhận log.
10. Viết danh sách nội dung còn phải xác nhận trước khi đặc tả đầy đủ, không tự tạo chính sách.

### Gợi ý tự đối chiếu

**Nguồn.** Căn cứ quy tắc được cung cấp là đáp án chuẩn cho bài giả lập. EXP-1 là lời kể cách làm, SYS-1 là quan sát; hai nguồn khớp nhau không làm cách làm sai thành đúng. DOC-1 là trích đoạn thiếu quan hệ thứ tự. EXP-2 là ngoại lệ chưa có căn cứ. Phải giữ mã nguồn, phạm vi và trạng thái, không gộp thành một câu “nghiệp vụ đã xác nhận”.

**Câu hỏi.** Có thể hỏi số tiền dương không nguyên có đạt không; đúng 20 triệu thuộc ai khi đủ chứng từ; phiếu 25 triệu thiếu có được chọn trước không; khi không tra cứu được hồ sơ thì xử lý thế nào; người trả lời đang mô tả quy định hay thực tế và nguồn nào xác nhận. Hỏi mở trước rồi dùng ca phân biệt, tránh dẫn dắt.

**Tài liệu/hệ thống.** Kiểm tra phạm vi, phiên bản, hiệu lực, trạng thái, tài liệu tham chiếu và người có thể giải thích. Với hệ thống, giữ dữ liệu tại lúc quyết định, kết quả chứng từ, phiên bản, đường tiếp nhận, lịch sử và ý nghĩa thời gian. Một ca sai chưa chứng minh nguyên nhân nằm ở biểu thức ngưỡng hoặc người thao tác.

**Chuẩn hóa/mâu thuẫn.** BR-3 áp dụng khi tiền nguyên dương, chứng từ đủ và tiền <20.000.000 đồng; BR-4 cùng điều kiện trước với tiền ≥20.000.000 đồng. Ca đúng 20 triệu phân biệt hai cách hiểu. Theo căn cứ bài, phải tới giám đốc; quan sát tới trưởng bộ phận được giữ là sai lệch. Không sửa lịch sử hoặc thêm quyền thay thế để làm các nguồn khớp nhau.

**Chỉ số.** Sai cấp 1/4 = 25%; chờ hoàn tất 10/20/25 phút, trung bình khoảng 18,33 phút; Q06 tuổi chờ mở 40 phút báo riêng. Q04 vi phạm thứ tự và không thuộc mẫu số sai cấp đã chọn. Chưa đo được tới đúng cấp bắt đầu ở Q02, chưa biết ai đã duyệt cuối cùng và chưa có SLA.

**Thứ tự log.** Cần thời điểm nghiệp vụ ở nguồn, thứ tự/quan hệ đáng tin cậy, đồng bộ thời gian và đối soát trùng/thiếu. Không tự sắp theo lúc nhận để suy ra thứ tự nghiệp vụ khi có đến muộn. Không chèn event giả để làm đường đi hợp lệ.

**Nội dung còn mở.** Danh mục chứng từ, người dùng/phạm vi quyền, cơ chế duyệt thay nếu có, cách xử lý tiền sai/chưa xác minh, lịch/SLA nếu cần và tiêu chí chấp thuận cuối cùng chưa được cung cấp. Ghi nguồn/người cần xác nhận theo tổ chức thực tế, không tự điền vào quy tắc.

## 12. Đầu ra khảo sát có thể chuyển sang mô hình hóa

Một bộ đầu ra hữu ích gồm:

- Danh mục quy tắc với điều kiện, kết quả, phạm vi và trạng thái xác nhận.
- Sổ nguồn giữ lời kể, tài liệu, quan sát và phiên bản.
- Thuật ngữ/dữ liệu được thống nhất, kể cả đơn vị và ý nghĩa thời gian.
- Ca ví dụ, ca biên và phản ví dụ để xác nhận cách hiểu.
- Danh sách mâu thuẫn, giả định và câu hỏi còn mở.
- Liên kết tới bước quy trình, bảng quyết định/DMN, yêu cầu và ca nghiệm thu liên quan.

Khi chuyển sang BPMN, giữ thứ tự và điểm gọi quyết định. Khi chuyển sang DMN hoặc bảng quy tắc, giữ miền áp dụng, biên và trạng thái chưa xác minh. Không để việc đổi hình thức làm mất điều kiện đã được khảo sát.

Khảo sát quy tắc tốt giúp BA biết không chỉ câu trả lời là gì mà còn vì sao có thể tin câu trả lời trong phạm vi nào. Kết hợp chuyên gia, tài liệu và hành vi hệ thống bằng nguồn có truy vết giúp phân biệt quy định, thực tế và phần cần thay đổi trước khi đặc tả giải pháp.