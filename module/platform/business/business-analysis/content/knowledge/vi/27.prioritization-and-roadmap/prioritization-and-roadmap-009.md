# Điều chỉnh ưu tiên khi có dữ liệu và phản hồi mới

Một danh sách ưu tiên được lập với những điều đã biết tại một thời điểm. Khi phát hiện lỗi mới, có bằng chứng khác về nguyên nhân hoặc người dùng nêu một khó khăn cụ thể, cần xem căn cứ cũ còn đúng không. Giữ nguyên thứ tự bằng mọi giá có thể làm chậm việc quan trọng; đổi thứ tự theo mọi yêu cầu mới lại có thể tạo gián đoạn mà không cải thiện kết quả.

Trong Business Analysis, điều chỉnh ưu tiên là một quyết định có truy vết. BA cần phân biệt tín hiệu với bằng chứng, xác định hạng mục và giả định bị ảnh hưởng, xem lại giá trị, rủi ro, thời điểm cùng phụ thuộc, rồi ghi phần thay đổi và lý do. Một chỉ số tốt hơn hoặc lời phản hồi mạnh hơn chưa tự là căn cứ đủ để kết luận.

Bài dùng quy trình duyệt phiếu giả lập làm ví dụ chính. Các phiên bản danh sách, hạng mục, phản hồi và dữ liệu bổ sung đều là học liệu, không phải quyết định của một tổ chức thật. Chưa có SLA, lịch triển khai, ngân sách, quyền ưu tiên hoặc danh sách chứng từ được cung cấp; không tự tạo chúng để hợp thức hóa việc đổi thứ tự.

## 1. Điều gì cần giữ và điều gì có thể thay đổi?

Các quy tắc đã xác nhận:

| Mã | Quy tắc |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Phiếu hợp lệ, đủ chứng từ, dưới 20.000.000 đồng do trưởng bộ phận duyệt |
| R4 | Phiếu hợp lệ, đủ chứng từ, từ 20.000.000 đồng do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có mức cải thiện mục tiêu hoặc hạn xử lý bắt buộc.

Có thể thay đổi thứ tự khảo sát, phạm vi sửa, hoạt động kiểm chứng hoặc phần việc được đề nghị thực hiện. Không dùng phản hồi để tự bỏ kiểm tra tiền, chọn cấp trước chứng từ hoặc đổi ngưỡng.

Một góp ý “để mọi phiếu đi tiếp cho nhanh” không tự trở thành yêu cầu hợp lệ. Cần làm rõ nhu cầu phía sau, chẳng hạn người gửi khó biết cần bổ sung gì, rồi tìm cách đáp ứng vẫn giữ R1–R4.

### Tách ba loại cập nhật

| Loại cập nhật | Ví dụ | Hệ quả |
|---|---|---|
| Cập nhật điều biết về hiện trạng | Nhật ký mới cho thấy đã tạo công việc trước khi trả thiếu chứng từ | Mức bằng chứng và phạm vi vấn đề đổi |
| Cập nhật phương án/cách thực hiện | Phát hiện lỗi nằm ở ánh xạ thay vì mô hình | Phạm vi sửa, công sức và phụ thuộc có thể đổi |
| Cập nhật mục tiêu/quy tắc hợp lệ | Có thay đổi đã được vai trò có quyền xác nhận trong dự án thực tế | Cần phiên bản, hiệu lực và đánh giá lại yêu cầu/ca thử |

Bài không cung cấp thay đổi thuộc hàng thứ ba. Không biến một ý kiến mới thành quy tắc mới khi chưa có xác nhận.

Ưu tiên và quyết định triển khai cũng khác nhau. Có thể đề nghị kiểm tra một vấn đề trước mà chưa đủ căn cứ chọn giải pháp, lịch hoặc phạm vi áp dụng.

## 2. Nhận diện thông tin mới có thể làm đổi ưu tiên

Không chỉ tiếp nhận yêu cầu tính năng. Những tín hiệu có thể liên quan gồm:

| Tín hiệu | Câu hỏi cần đặt |
|---|---|
| Sai lệch mới được xác nhận | Quy tắc nào bị vi phạm, phạm vi nào chịu ảnh hưởng? |
| Dữ liệu đến muộn | Sự kiện thật sự xảy ra lúc nào; báo cáo cũ thiếu gì? |
| Phản hồi nhiệm vụ | Người dùng đang làm việc gì, gặp cản trở nào, có thể quan sát lại không? |
| Kết quả thử | Giả định nào được hỗ trợ hoặc bị bác bỏ? |
| Phụ thuộc thay đổi | Việc nào đã sẵn sàng, bị chặn hoặc không còn cần? |
| Ước lượng mới | Phần công việc nào khác trước, dựa trên căn cứ gì? |
| Điều kiện theo thời gian | Mốc hoặc hệ quả chậm trễ nào thật sự đã được xác nhận? |
| Thay đổi phạm vi người dùng/kênh | Kết luận cũ còn áp dụng cho tập mới không? |

Một tín hiệu có thể dẫn tới hành động thu bằng chứng, thay vì ngay lập tức đưa một tính năng lên đầu danh sách.

### Phản hồi là nguồn học hỏi, chưa tự là đáp án

Cần phân biệt:

- Quan sát nhiệm vụ: người thử không tìm thấy trạng thái đang chờ trong một thao tác cụ thể.
- Nhận xét: báo cáo khó dùng.
- Đề xuất: hãy đổi màu hoặc thêm nút.
- Diễn giải nguyên nhân: khó dùng vì bố cục hiện tại.
- Kết luận ưu tiên: phải đổi bố cục trước mọi việc khác.

Các phát biểu không có cùng mức bằng chứng. Có thể chấp nhận phản hồi về trải nghiệm là có thật đối với người đó nhưng vẫn cần kiểm chứng nguyên nhân và phạm vi trước khi chọn cách sửa.

Không bỏ qua phản hồi chỉ vì nó chưa định lượng. Cũng không suy rộng một trường hợp ra mọi người hoặc mọi kênh.

## 3. Ghi nhận nguồn, thời điểm và phiên bản

Một bản ghi thông tin mới nên có:

```text
Mã thông tin:
Nguồn và người/vai trò cung cấp trong dự án:
Nội dung gốc hoặc tóm tắt được đánh dấu:
Thời điểm sự kiện xảy ra:
Thời điểm thông tin được nhận/đối soát:
Đối tượng, kênh và phiên bản liên quan:
Bằng chứng kèm theo:
Điều đã xác nhận:
Suy luận hoặc đề xuất:
Giới hạn:
Hạng mục/giả định/quyết định có thể bị ảnh hưởng:
Bước xác minh tiếp:
```

Không bịa tên người xác nhận hoặc ngày hiệu lực. Nếu nguồn là học liệu giả lập, phải giữ nhãn đó.

Thời điểm nhận thông tin khác thời điểm sự kiện. Một bản ghi bắt đầu lúc 09:45 nhưng đến nguồn báo cáo 10:10 không chứng minh người nhận mới bắt đầu lúc 10:10.

Phần khác biệt này quan trọng khi xem lại số liệu cũ: chỉ số có thể đổi vì bằng chứng đầy đủ hơn, không phải quy trình đã cải thiện hoặc xấu đi.

### Giữ phiên bản danh sách ưu tiên

Với mỗi phiên bản, lưu căn cứ, phạm vi và trạng thái quyết định. Không ghi đè mọi thứ bằng thứ tự mới rồi mất lý do các hạng mục từng được chọn.

Có thể dùng:

| Phiên bản | Căn cứ đã biết | Bước được đề nghị | Phần còn chờ |
|---|---|---|---|
| V0 | Dữ liệu và phản hồi tại mốc đầu | Thứ tự hoặc hoạt động theo căn cứ V0 | Giả định chưa đóng |
| V1 | Thông tin mới đã đối soát | Phần thay đổi có lý do | Điều chưa được xác nhận và quyết định cần có |

Không cần đổi phiên bản vì mọi chỉnh sửa chữ. Cần có dấu vết khi căn cứ, phạm vi, thứ tự hoặc cam kết có ý nghĩa thay đổi.


## 4. Xác minh thông tin trước khi đổi thứ tự

Có thể dùng các bước:

1. Nhận diện đối tượng và nghĩa vụ liên quan.
2. Tách quan sát khỏi diễn giải hoặc đề nghị.
3. Kiểm tra nguồn, định danh, thời điểm và phiên bản.
4. Đối soát với bằng chứng đã có.
5. Ghi kết luận phù hợp trong phạm vi, sai lệch xác nhận hoặc chưa đủ căn cứ.
6. Xác định phát biểu cũ nào cần được cập nhật.

Không phải thông tin mới nhất luôn đáng tin nhất. Một lời nhận xét mới không tự phủ nhận một dấu vết đã được xác minh. Một bản ghi mới cũng có thể thuộc phiên bản hoặc thời điểm khác.

### Phân biệt các trường hợp

| Trường hợp | Cách ghi | Hành động có thể cần |
|---|---|---|
| Có bằng chứng lỗi mới | Vấn đề đã xác nhận cùng phạm vi | Xem tác động, trách nhiệm khắc phục và việc ngăn lặp |
| Phản hồi có căn cứ nhiệm vụ nhưng chưa rõ nguyên nhân | Nhu cầu/vướng mắc được quan sát, nguyên nhân còn mở | Thử nhiệm vụ hoặc đối chiếu dữ liệu để chọn cách sửa |
| Nguồn mâu thuẫn | Chưa thể kết luận chung | Xác định hai nguồn nói về bước/thời điểm nào |
| Chưa có bằng chứng đủ | Tín hiệu hoặc giả thuyết | Chọn việc xác minh có câu hỏi cụ thể |
| Nội dung trái quy tắc đã xác nhận | Đề xuất chưa phù hợp | Làm rõ nhu cầu và tìm cách đáp ứng khác |
| Cập nhật dữ liệu lịch sử | Số liệu được sửa theo căn cứ mới | Giữ lý do thay đổi, không gọi là cải thiện vận hành |

Nếu tiền 20 triệu hợp lệ và đủ chứng từ đã bị giao trưởng bộ phận, sai lệch R4 rõ trong phạm vi. Chưa biết nguyên nhân không làm lỗi biến thành chưa biết.

Nếu thiếu dấu vết về việc chọn cấp trước trả lại, chưa thể kết luận R2 đã đạt hoặc đã sai. Hai hướng suy đoán đều vượt bằng chứng.

## 5. Phân tích ảnh hưởng thay vì chỉ di chuyển một dòng

Thông tin mới có thể tác động đến nhiều liên kết:

```text
Thông tin đã xác minh
    -> phát biểu/giả định thay đổi
    -> yêu cầu hoặc phương án chịu ảnh hưởng
    -> giá trị, rủi ro, thời điểm và phụ thuộc
    -> ca kiểm chứng, công sức, trách nhiệm
    -> bước tiếp hoặc thứ tự được đề nghị.
```

Một lỗi tiền phần lẻ mới không chỉ thêm một ca. Nó có thể cho thấy phạm vi kiểm tra đầu vào chưa đủ, cách chọn mẫu đã bỏ sót điều kiện nguyên và định nghĩa “phiếu hợp lệ” trong báo cáo cần rà lại.

Một phản hồi “không biết hồ sơ đã bắt đầu hay chưa” có thể liên quan nguồn dữ liệu, biểu diễn trạng thái hoặc nội dung hướng dẫn. Không mặc định chỉ cần thêm màu.

### Bảng phân tích thay đổi

| Hạng mục | Căn cứ cũ | Thông tin mới | Điều thay đổi | Điều chưa đổi |
|---|---|---|---|---|
| Yêu cầu/quy tắc | Phát biểu đã được xác nhận | Dữ kiện mới | Phạm vi hoặc cách kiểm chứng nếu có | Quy tắc vẫn giữ nếu chưa có thay đổi hợp lệ |
| Giá trị | Kết quả dự kiến | Quan sát lợi ích/vướng mắc | Cơ chế, nhóm chịu tác động hoặc độ chắc | Không tự quy thành tiền |
| Rủi ro | Kịch bản và phạm vi biết trước | Lỗi/phạm vi mới | Mức bằng chứng hoặc nhóm việc cần bảo vệ | Không tự có xác suất |
| Phụ thuộc | Những phần cần có trước | Khả năng mới hoặc điểm chặn | Thứ tự khả thi | Quyền quyết định không tự thay |
| Công sức | Phạm vi ước lượng cũ | Phần việc phát hiện thêm | Ước lượng cần làm lại | Không giữ lịch cũ như chắc chắn |

Cần cả cột “chưa đổi” để tránh phản ứng quá rộng. Một mốc bắt đầu được xác minh thêm chưa làm cấp giao lần đầu thay đổi, nếu cấp đó vốn đã rõ.

### Tác động đã xảy ra và cơ chế tạo lỗi

Khi có sai lệch, phân biệt:

- Xử lý phiếu/công việc đã chịu tác động.
- Xác định và sửa cơ chế tạo sai lệch.
- Kiểm tra phạm vi các trường hợp có thể cùng lỗi.
- Giữ dữ liệu và theo dõi kết quả sau khắc phục.

Sửa một cấp hiện tại không tự đóng việc ngăn lặp. Sửa mô hình không tự xử lý công việc sai đã được tạo. Mỗi phần cần trách nhiệm phù hợp, không mặc định người phát hiện có quyền thực hiện.

## 6. Xem lại giá trị, rủi ro và cấp thiết theo cùng tiêu chí

| Tiêu chí | Câu hỏi khi có thông tin mới |
|---|---|
| Giá trị | Kết quả có ích nào được chứng minh rõ hơn, bị bác bỏ hoặc cần đổi phạm vi? |
| Rủi ro khi chưa làm | Vấn đề nào tiếp tục hoặc ảnh hưởng nào vừa được xác nhận? |
| Cấp thiết | Có mốc/hệ quả theo thời gian mới với căn cứ thật không? |
| Phụ thuộc | Hoạt động nào mở đường hoặc đang chặn một bước khác? |
| Công sức/khả thi | Có phần việc, thành phần hoặc trách nhiệm chưa từng tính không? |
| Rủi ro thay đổi | Cách sửa có tạo tác động mới, cần giới hạn hay thử thêm không? |

Không cho hạng mục mới mức cao nhất chỉ vì nó mới. Không giữ hạng mục cũ ở đầu chỉ vì đã viết đặc tả hoặc đã bỏ công sức khảo sát.

Công việc đã làm là thông tin cần quản lý, nhưng không tự là lý do tiếp tục nếu giả định tạo giá trị bị bác bỏ. Cần xem phần còn phải làm, giá trị, nghĩa vụ và ảnh hưởng của việc đổi hướng.

### Cập nhật điểm nếu có, nhưng không giấu sự chưa biết

Nếu có thang điểm đã được thống nhất, cập nhật cả bằng chứng, cách diễn giải và phần điểm chịu ảnh hưởng. Không đổi trọng số sau khi thấy kết quả chỉ để bảo vệ một lựa chọn.

Một điều kiện bắt buộc chưa chứng minh không được cho điểm thấp rồi bù bằng phần khác. Một tiêu chí đánh đổi chưa biết cũng không tự là 0 hoặc mức giữa.

Có thể dùng các kết quả:

- Tăng ưu tiên hoặc mở một nhóm xử lý vì lỗi/nghĩa vụ đã xác nhận.
- Giữ thứ tự nhưng bổ sung phạm vi và điều kiện.
- Đưa một phép thử/đối soát lên trước để trả lời câu hỏi chặn quyết định.
- Hạ hoặc hoãn một phần vì lợi ích chưa còn cơ sở hoặc phụ thuộc thay đổi.
- Giữ trạng thái chưa quyết định vì dữ liệu quan trọng còn thiếu.

Đây là cách tổ chức đề nghị, không phải quyền phê duyệt tự động. Vai trò có quyền xác nhận thứ tự và cam kết cần được dự án chỉ định.

## 7. Cân nhắc việc đang làm mà không tạo dao động liên tục

Khi có thông tin mới, không phải mọi việc đang thực hiện đều phải dừng. Cần xem:

- Vấn đề mới có liên quan điều kiện bắt buộc hoặc tác động đang tiếp tục không?
- Việc đang làm còn tạo giá trị hoặc là phụ thuộc cần thiết không?
- Chuyển hướng ngay có mất dữ liệu, tạo tác động dang dở hoặc tăng công sức chuyển tiếp không?
- Có hoạt động độc lập, ít phụ thuộc nào có thể tiếp tục hợp lý?
- Quyết định nào cần người có quyền xem xét trước?

Không dùng “đang làm rồi” để bỏ qua một sai lệch trọng yếu. Cũng không đổi công việc của cả đội chỉ từ một nhận xét chưa kiểm chứng.

### Điều kiện xem xét lại có ích hơn lời hứa cố định

Có thể ghi:

> Thứ tự đề nghị được xem lại khi đối soát nguồn xác nhận một lỗi mới, khi phép thử bác bỏ giả định áp dụng hoặc khi có dữ kiện về phụ thuộc làm thay đổi phạm vi.

Không tự đặt một chu kỳ họp hoặc hạn phản hồi thành SLA. Dự án có thể chọn cách xem xét định kỳ và khi có tín hiệu quan trọng, theo cơ chế đã xác nhận.

### Truyền đạt phần thay đổi và phần còn chờ

Một thông báo quyết định trong hồ sơ nên nêu:

```text
Căn cứ mới:
Phát biểu cũ được sửa:
Hạng mục/phạm vi bị ảnh hưởng:
Thứ tự hoặc bước tiếp được đề nghị/đã được xác nhận:
Lý do:
Ảnh hưởng đến việc đang làm và phụ thuộc:
Ý kiến khác biệt còn giữ:
Trách nhiệm, điều kiện và mốc cần xác nhận:
Phiên bản cùng điều kiện xem xét lại:
```

Không ghi đã có sự đồng thuận nếu chỉ có người đề nghị. Không gọi “đồng ý thu bằng chứng” là “đồng ý triển khai”. Bài này chỉ mô tả hồ sơ, không gửi thông báo hoặc thực hiện quyết định bên ngoài.


## 8. Giữ định nghĩa chỉ số ổn định khi cập nhật dữ liệu

### Sai cấp lần đầu

Định nghĩa học tập:

```text
Mẫu số:
  Phiếu có tiền nguyên dương, đủ chứng từ,
  cấp thực tế giao lần đầu đã xác minh.

Tử số:
  Phiếu trong mẫu số có cấp đầu khác R3/R4.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Giữ lịch sử dù đã sửa. Nếu có phiếu đủ điều kiện chưa rõ cấp, báo số lượng đó riêng. Phiếu tiền sai hoặc thiếu chứng từ mà bị chọn cấp là vi phạm cần theo dõi riêng, không tùy tiện đưa vào mẫu số này.

Mẫu số bằng 0 không cho kết luận 0% lỗi. Cần ghi chưa tính được theo tập quan sát.

### Thời gian chờ

Định nghĩa học tập:

```text
Khoảng chờ hoàn tất của lần giao đầu
  = lúc người nhận lần đầu bắt đầu
    - lúc giao lần đầu.
```

Tách khoảng hoàn tất, tuổi chờ đang mở đã xác nhận tại mốc chốt và nguồn bắt đầu chưa xác minh. Thiếu mốc không có nghĩa 0 hoặc chắc chắn chưa bắt đầu.

Giữ thời điểm sự kiện cùng thời điểm nhận bản ghi nếu cần đối soát dữ liệu đến muộn. Không lấy lúc nhận bản ghi thay cho lúc bắt đầu thực tế.

Chờ ở người nhận sai cấp khác thời gian đến người có đúng thẩm quyền sau sửa. Muốn đo chỉ số sau cần dữ liệu liên quan. Chưa có SLA thì không kết luận tuân thủ. Phút chờ cũng không tự là giờ lao động có thể đổi tiền.

### So đúng câu hỏi trước/sau

Trước khi kết luận một chỉ số đã tốt hơn, kiểm tra:

| Yếu tố | Câu hỏi |
|---|---|
| Tập phiếu | Có cùng đối tượng, loại phiếu và kênh không? |
| Cách tính | Tử số, mẫu số, hai mốc và quy tắc dữ liệu thiếu có đổi không? |
| Độ đầy đủ | Có thêm hoặc mất bản ghi, sửa sai nguồn hay dữ liệu đến muộn không? |
| Mốc chốt | Tuổi chờ mở có dùng mốc khác không? |
| Phiên bản | Quy trình, mô hình hoặc bộ tích hợp đã thay đổi thật chưa? |
| Yếu tố khác | Có thay đổi công việc hoặc bối cảnh chưa được kiểm soát không? |

Một trung bình thấp hơn không tự là tác động của phương án. Khi không có cơ sở so tương đương, nói rõ thay đổi dữ liệu và giới hạn, không dùng kết luận vượt bằng chứng để tăng/hạ ưu tiên.

## 9. Thực hành: cập nhật danh sách theo hai mốc quan sát

### 9.1. Căn cứ ban đầu V0

Tình huống hoàn toàn giả lập. Tất cả thời điểm cùng ngày 15/12/2026, múi giờ `+07:00`. Giả định không có thay đổi quy trình hoặc bản triển khai được áp dụng giữa hai mốc trong bài. Chưa có lịch, công sức, lưu lượng toàn kỳ, SLA hay vai trò có quyền chốt ưu tiên.

Tại mốc 10:00, dữ liệu đã xác minh:

| Phiếu | Tiền, đồng | Chứng từ | Cấp thực tế giao lần đầu | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|
| D01 | 19.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 |
| D02 | 20.000.000 | Đủ | Trưởng bộ phận; sau đó sửa sang giám đốc | 09:05 | 09:25 |
| D03 | 25.000.000 | Đủ | Giám đốc | 09:10 | 09:40 |
| D04 | 18.000.000 | Đủ | Trưởng bộ phận | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| D05 | 19.000.000 | Đủ | Trưởng bộ phận | 09:30 | Nguồn bắt đầu chưa xác minh |

Cấp đầu, tiền và chứng từ của cả năm phiếu đã rõ. Chưa có mốc người nhận đúng cấp bắt đầu sau sửa D02 hoặc phê duyệt cuối. D05 chưa rõ bắt đầu nhưng không thiếu bằng chứng cấp đầu.

Danh sách đề nghị V0:

| Hạng mục | Căn cứ và trạng thái |
|---|---|
| J01 — Xác minh/sửa áp dụng ngưỡng và ánh xạ cấp | D02 sai cấp đã xác nhận; nguyên nhân chưa rõ; được đề nghị xem xét sớm |
| J02 — Làm rõ trạng thái và nội dung báo cáo | Cần phân biệt hoàn tất, đang mở, chưa rõ; chưa có thử nhiệm vụ để chọn cách trình bày |
| J03 — Đối soát nguồn mốc bắt đầu | D05 chưa rõ; cần trước khi kết luận độ đầy đủ dữ liệu đo |
| J04 — Đổi màu và bố cục bảng | Mới là đề nghị hình thức; chưa có bằng chứng nó giải quyết vấn đề nhiệm vụ nào |

Đây là đề xuất có điều kiện, không phải một lịch đã được phê duyệt. V0 chưa tuyên bố J01 là yêu cầu quan trọng duy nhất hoặc các quy tắc còn lại đã được kiểm chứng đầy đủ.

### 9.2. Thông tin mới tại mốc 10:15

Các thông tin sau được đối soát trong tình huống:

| Mã thông tin | Nội dung mới | Mức bằng chứng |
|---|---|---|
| N01 | Bản ghi D05 được nhận ở nguồn báo cáo lúc 10:10, xác nhận người nhận bắt đầu thực tế lúc 09:45 | Dữ liệu đến muộn, đã xác minh theo định danh |
| N02 | D04 vẫn chưa bắt đầu tại 10:15 | Trạng thái đang mở đã được xác nhận ở mốc mới |
| N03 | D06 có tiền 0, thiếu chứng từ; dấu vết cho thấy kiểm tra chứng từ trước rồi trả bổ sung, chưa chọn cấp | Sai thứ tự R1 đã xác nhận |
| N04 | D07 có tiền 25.000.000 đồng, thiếu chứng từ; đã chọn giám đốc và tạo công việc trước khi trả bổ sung | Vi phạm R2 đã xác nhận |
| N05 | D08 có tiền 20.000.000,5 đồng, đủ chứng từ; đã chọn giám đốc và tạo công việc | Vi phạm điều kiện số nguyên đã xác nhận |
| N06 | Trong một nhiệm vụ đọc báo cáo giả lập, một người thử hiểu ô bắt đầu trống là thời gian chờ bằng 0 | Quan sát nhiệm vụ giới hạn; chưa chứng minh tần suất hoặc nguyên nhân duy nhất |
| N07 | Có ý kiến đề nghị cho phiếu thiếu chứng từ đi vào cấp duyệt trước để nhanh hơn | Đề xuất trái thứ tự đã xác nhận, chưa phải quy tắc mới |

D06–D08 là ba phiếu độc lập bổ sung. Không cộng số tiền hoặc kết quả của chúng vào các phiếu D01–D05. Không có mốc chờ đủ điều kiện được cung cấp cho ba phiếu này.

Thông tin N01 không có nghĩa D05 mới bắt đầu lúc 10:10 hoặc 10:15. Thông tin N02 dùng mốc chốt mới, không sửa sự thật D04 đang mở ở 10:00.

### 9.3. Nhiệm vụ

1. Phân loại N01–N07: dữ liệu đến muộn, cập nhật trạng thái, sai lệch mới, quan sát nhiệm vụ hay đề xuất.
2. Tính chỉ số ở V0 và khi cập nhật dữ liệu tại 10:15, giữ đúng thời điểm sự kiện.
3. Giải thích phần thay đổi nào không phải cải thiện quy trình.
4. Xác định J01–J04 bị ảnh hưởng thế nào, và những yêu cầu mới cần thêm.
5. Viết đề nghị V1, chỉ rõ bằng chứng, phần còn chưa biết và ảnh hưởng đến việc đang làm.
6. Nêu câu hỏi/ca thử cần thực hiện trước khi chọn cách sửa.
7. Viết bản ghi thay đổi không tự tạo lịch, thẩm quyền hoặc đồng thuận.

## 10. Tự đối chiếu: số liệu đổi vì thông tin đầy đủ hơn

### 10.1. V0 tại 10:00

D01–D05 là năm phiếu đủ điều kiện và cấp đầu đã xác minh. D02 sai cấp tại đúng 20 triệu.

```text
Tỷ lệ sai cấp lần đầu = 1/5 × 100% = 20%.

Chờ hoàn tất:
  D01 = 10 phút.
  D02 = 20 phút.
  D03 = 30 phút.
Trung bình = (10 + 20 + 30)/3 = 20 phút.
```

D04 đang mở 40 phút tại mốc 10:00 theo xác nhận. D05 chưa rõ bắt đầu, không gán 0 và không tự coi đang mở 30 phút.

Khoảng 20 phút của D02 là chờ ở người nhận lần đầu; chưa phải chờ đến giám đốc bắt đầu sau sửa.

### 10.2. Cập nhật tại 10:15

N01 xác nhận D05 bắt đầu lúc 09:45, nên khoảng chờ đã hoàn tất là:

```text
09:45 - 09:30 = 15 phút.
```

Tập đã hoàn tất có bốn khoảng:

```text
10, 20, 30, 15 phút.

Trung bình cập nhật = (10 + 20 + 30 + 15)/4
                   = 75/4
                   = 18,75 phút.
```

Trung bình giảm từ 20 xuống 18,75 do có thêm bằng chứng một khoảng chờ cũ đã hoàn tất. Đề giả định không có thay đổi quy trình giữa hai mốc. Không gọi mức giảm 1,25 phút là hiệu quả của một phương án vừa triển khai.

D04 có tuổi chờ đang mở tại 10:15 là:

```text
10:15 - 09:20 = 55 phút.
```

55 phút khác 40 phút vì thời gian trôi và mốc chốt đổi, trong khi phiếu được xác nhận vẫn mở. Không so hai tuổi chờ như thể có hai khoảng đã hoàn tất độc lập.

D05 không còn ở nhóm bắt đầu chưa xác minh của bộ dữ liệu này. Không kết luận mọi nguồn bắt đầu của hệ thống đã đầy đủ vì một trường hợp được đối soát.

### 10.3. Sai cấp vẫn 20%, nhưng không có nghĩa không phát hiện thêm vấn đề

D01–D05 vẫn là tập mẫu số đủ điều kiện. Cấp đầu không đổi nên tỷ lệ vẫn 1/5 = 20%.

D06 tiền 0, D07 thiếu chứng từ, D08 tiền không nguyên đều không thuộc mẫu số đó. Các sai lệch mới phải được báo riêng:

- D06: thứ tự kiểm tra tiền chưa đúng.
- D07: chọn cấp/tạo công việc trước khi trả thiếu chứng từ.
- D08: chọn cấp với tiền không nguyên.

Không đưa tử số thành 4 trên mẫu số 8 rồi gọi là tỷ lệ sai cấp đã định nghĩa. Không nói “sai cấp không tăng nên ưu tiên không cần đổi”. Chỉ số có phạm vi hẹp hơn toàn bộ nghĩa vụ.

Chưa tính được thời gian đến cấp đúng sau sửa D02, phê duyệt cuối, tuân thủ SLA, chi phí hoặc mức cải thiện vận hành.

## 11. Tự đối chiếu: cập nhật căn cứ và đề nghị V1

### 11.1. Điều gì thay đổi với các hạng mục?

| Hạng mục | Cập nhật phù hợp |
|---|---|
| J01 | Vẫn có căn cứ sai cấp D02; cần đối soát nguyên nhân. Không đóng sau khi sửa riêng phiếu hoặc hạ vì trung bình chờ giảm |
| J02 | N06 hỗ trợ nhu cầu phân biệt trạng thái và cách đọc báo cáo; chưa chứng minh đổi màu là giải pháp đủ. Cần thử biểu diễn và dữ liệu |
| J03 | Câu hỏi bắt đầu của D05 được giải quyết; vẫn cần xem cơ chế đến muộn/độ đầy đủ nếu có phạm vi rộng hơn. Không giữ đúng phần đối soát D05 như việc chưa làm |
| J04 | Cần truy nhu cầu phía sau. Nếu đổi bố cục hỗ trợ phân biệt trạng thái, liên kết với J02 và tránh hai mục trùng; chưa ưu tiên chỉ vì có yêu cầu mới |

Cần thêm hoặc mở rộng nhóm yêu cầu:

| Yêu cầu | Căn cứ mới | Nghĩa vụ |
|---|---|---|
| J05 — Kiểm tra số nguyên dương trước bước tiếp theo | N03, N05 | R1 |
| J06 — Trả thiếu chứng từ trước chọn cấp/tạo công việc | N04 | R2 |
| Rà tập kiểm chứng và dữ liệu báo cáo | Những ca bị bỏ sót trước đó | Giữ định nghĩa hợp lệ, đúng ngưỡng, đúng thứ tự và dữ kiện |

J05 không chỉ là “chặn số 0”. Phải giữ cả điều kiện dương, nguyên và thứ tự. J06 không chỉ sửa phản hồi cuối, vì đã có công việc được tạo trước đó.

N07 không tạo yêu cầu cho phép chọn cấp trước. Cần hỏi vì sao người gửi muốn nhanh hơn, dữ liệu/chứng từ bị vướng ở đâu, rồi tìm cách hỗ trợ không vi phạm R2. Chưa có danh sách chứng từ hay SLA để tự chốt cách làm.

### 11.2. Đề nghị bước tiếp có thể kiểm tra

Một đề nghị V1 có cơ sở:

1. Xác định trách nhiệm và phạm vi tác động của các sai lệch D02, D06–D08. Giữ dữ kiện, công việc và lịch sử.
2. Gom J01, J05, J06 thành nhóm sửa nghĩa vụ R1–R4, với kiểm chứng toàn luồng. Chọn thành phần sửa sau khi đối soát dữ liệu, kết quả thô và công việc.
3. Hoàn tất bản ghi đối soát D05; xác định phần dữ liệu đến muộn và những câu hỏi nguồn còn áp dụng, tránh giữ một việc đã xong hoặc đóng quá rộng.
4. Dùng N06 để thử nhiệm vụ đọc trạng thái và xem J02/J04 có cần gộp thành một yêu cầu có kết quả rõ không. Chưa gọi một lựa chọn màu cụ thể là đáp án.
5. Cập nhật công sức, phụ thuộc và phần việc đang thực hiện trước khi đề nghị lịch. Chưa có dữ kiện để cam kết ngày hoặc giả định mọi việc làm song song được.

Đây là đề nghị cho tình huống học tập, không phải quyết định áp dụng thật. Không tự giao quyền sửa công việc hoặc thay quy tắc cho BA, người dùng hay đội kỹ thuật.

### 11.3. Cần kiểm chứng điều gì?

- Ca số âm, 0, số dương có phần lẻ: dừng ở tiền, chưa chọn cấp.
- Ca tiền không hợp lệ đồng thời thiếu chứng từ: R1 được xử lý trước.
- Ca đủ điều kiện 19.999.999, 20.000.000 và 20.000.001: đúng hai phía cùng điểm ngưỡng.
- Ca tiền hợp lệ thiếu chứng từ dưới/trên ngưỡng: trả lại trước chọn cấp và chưa tạo công việc.
- Kết quả thô so với cấp thực tế: phân biệt lỗi mô hình và ánh xạ.
- Cấp đã sửa: lịch sử cấp đầu vẫn còn.
- Dữ liệu đến muộn: dùng thời điểm bắt đầu thực tế, giữ nguồn và nhóm chưa rõ.
- Nhiệm vụ đọc báo cáo: người dùng phân biệt hoàn tất, mở và chưa xác minh, với cùng dữ liệu thử.

Đây là ca dự kiến, chưa phải kết quả đã chạy. Payload số phải theo hợp đồng; số phần lẻ trong JSON dùng dấu chấm, không có dấu phân cách hàng nghìn.

Phạm vi sửa không được gọi là đáp ứng chỉ vì một ca mới đã đạt. Cần xem các nghĩa vụ liên quan và giữ giới hạn môi trường/kênh khi nghiệm thu.

### 11.4. Mẫu bản ghi thay đổi

> **Phiên bản đề nghị:** V1, dựa trên thông tin N01–N07 đã phân loại.  
> **Thay đổi dữ liệu:** D05 có khoảng chờ 15 phút theo sự kiện 09:45, nhận dữ liệu 10:10; D04 vẫn mở tại 10:15.  
> **Thay đổi nhận định:** trung bình chờ cập nhật là 18,75 phút do độ đầy đủ dữ liệu, chưa phải cải thiện quy trình. Sai cấp lần đầu vẫn 20%, nhưng đã xác nhận thêm vi phạm R1/R2 ở nhóm ngoài mẫu số.  
> **Thay đổi phạm vi đề nghị:** thêm J05/J06, giữ J01 trong nhóm nghĩa vụ; đóng đúng câu hỏi D05 đã đối soát, xem lại câu hỏi nguồn rộng hơn; dùng N06 để làm rõ J02/J04.  
> **Còn chờ:** trách nhiệm, công sức, phạm vi thử, ý kiến của các bên chịu tác động và quyết định theo thẩm quyền. Chưa có lịch hoặc áp dụng thật được xác nhận.

Một bản ghi tốt nói rõ điều gì đã được biết thêm và điều gì mới được đề nghị. Nó không tuyên bố các bên đồng thuận chỉ vì hồ sơ đã được cập nhật.


## 12. Hai ví dụ độc lập về tín hiệu mới và tác động thật

### Hoàn tiền có yêu cầu gửi trùng

Dữ kiện độc lập: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng.

Nếu mỗi yêu cầu được thực hiện đúng một lần, tổng hoàn là 500.000 đồng và giá trị còn lại sau hai lần hoàn là 400.000 đồng. Không tính bản gửi lại thành lần hoàn mới để ra 700.000 đồng.

Một phản hồi mới “khách bị hoàn ba lần” cần được ghi nhận và đối soát nhanh theo cơ chế dự án, nhưng không tự là bằng chứng đủ. Cần phân biệt:

- Có ba lần nhận thông điệp.
- Có hai yêu cầu nghiệp vụ, trong đó một yêu cầu gửi lại.
- Có bao nhiêu bút toán hoặc tác động thực sự.
- Phản hồi nào được trả ở mỗi lần nhận.

Nếu xác nhận có tác động lặp, đó là vấn đề thực tế làm thay đổi căn cứ ưu tiên. Nếu chỉ có bản nhận trùng và tác động đúng một lần, vẫn có thể cần cải thiện thông tin trạng thái hoặc nhận diện, nhưng không gọi là khoản hoàn thừa đã xảy ra.

Không dùng riêng số tiền làm khóa vì hai yêu cầu độc lập có thể cùng số tiền. Hợp đồng nhận diện, phạm vi khóa và xử lý cùng khóa khác nội dung phải được xác nhận. Bài không đặt quyền hủy/bù hoặc chính sách hoàn tiền.

Không hạ một vấn đề đã xác nhận chỉ vì “khách chưa phàn nàn nhiều”; cũng không tuyên bố đã tránh thiệt hại 200.000 đồng chỉ từ số lần nhận.

### API giao hàng đến sai thứ tự, gửi trùng hoặc thất lạc

Dữ kiện độc lập: đối soát theo mã vận đơn và mã sự kiện. Một sự kiện đến muộn có thể làm bảng trạng thái đổi mà hoạt động nghiệp vụ đã xảy ra từ trước.

Khi có phản hồi “trạng thái vừa bị lùi”, cần xem thời điểm sự kiện, thời điểm nhận và quy tắc thứ tự đã được xác nhận. Không mặc định bản nhận sau cùng là sự kiện nghiệp vụ mới nhất.

Khi có phản hồi “thiếu sự kiện”, cần nguồn và cách đối soát. Không có bản ghi ở nơi đang xem chưa chứng minh hoạt động chưa xảy ra. Cùng mã sự kiện ở vận đơn khác không tự là bản trùng; cần cặp khóa.

Nếu đã xác nhận thông báo bị gửi hai lần, cần xem lại hạng mục ngăn lặp tác động và xử lý ảnh hưởng. Nếu chỉ nhận hai bản thông điệp nhưng chưa biết tác động, ghi câu hỏi cần kiểm chứng, không tự đánh đạt hay lỗi.

Chưa có hợp đồng chuyển trạng thái, SLA, thời hạn chờ hoặc chính sách giao hàng thì không tự thêm để làm một hạng mục trở nên cấp thiết. Có thể đưa việc làm rõ hợp đồng lên trước bước quyết định đang bị phụ thuộc.

Hai ví dụ độc lập này không cộng vào tập sai cấp, phút chờ hoặc danh sách phiếu của bài duyệt. Chúng minh họa cách phản hồi mới dẫn đến bước xác minh đúng loại, rồi mới cập nhật căn cứ ưu tiên.

## 13. Khi chưa cần đổi thứ tự, vẫn cần ghi cách xử lý

Thông tin mới không luôn làm thứ tự đổi. Có thể kết luận:

| Trường hợp | Cách xử lý phù hợp |
|---|---|
| Bằng chứng bổ sung củng cố căn cứ cũ | Giữ thứ tự, cập nhật độ chắc và giới hạn |
| Phản hồi trùng một nhu cầu đã có | Liên kết vào hạng mục, không tạo thêm một mục để tăng số lượng phiếu ủng hộ |
| Đề xuất cách làm chưa được kiểm chứng | Giữ nhu cầu, thử cách đáp ứng khi cần |
| Thông tin không thuộc phạm vi quyết định hiện tại | Ghi nơi tiếp nhận/trách nhiệm cần xác nhận, không bỏ qua âm thầm |
| Nguồn mâu thuẫn chưa giải quyết | Chọn hoạt động xác minh, chưa dùng thứ hạng chính xác giả |
| Vấn đề đã được xử lý ở đúng phạm vi | Đóng phần việc có bằng chứng, không đóng những nghĩa vụ rộng hơn |

Không dùng việc “không đổi” như lý do không trả lời phản hồi. Cần cho thấy đã xem điều gì, vì sao chưa thay và điều kiện nào có thể dẫn tới xem xét lại.

Ngược lại, một chỉnh sửa danh sách không chứng minh người dùng đã nhận giá trị. Cần theo dõi việc được thực hiện, nghiệm thu và kết quả sử dụng theo phạm vi.

### Giữ nhu cầu khác với một cách sửa cụ thể

Nếu một người đề nghị thêm màu để phân biệt phiếu, nhu cầu có thể là biết nên xử lý gì tiếp. Kết quả khảo sát có thể cho thấy vấn đề nằm ở nhãn trạng thái hoặc nguồn dữ liệu, không phải màu.

Có thể thay giải pháp đề nghị mà vẫn đáp ứng nhu cầu. Cần giải thích bằng chứng và cách kiểm chứng, không ghi “đã loại phản hồi” chỉ vì không làm đúng nút hoặc màu được yêu cầu.

Nếu ý kiến khác biệt còn giữ, ghi lý do và cơ chế quyết định. Không biến việc một bên chưa phản hồi thành đồng thuận; không gán cam kết cho nhóm chưa xác nhận khả năng thực hiện.

## 14. Hồ sơ cập nhật để lộ trình tiếp tục có căn cứ

Một bộ ghi nhận có thể gồm:

```text
Phiên bản danh sách và phạm vi quyết định:
Thông tin mới, nguồn và thời điểm:
Điều đã xác nhận / suy luận / đề xuất:
Giả định hoặc yêu cầu bị ảnh hưởng:
Giá trị, rủi ro, cấp thiết và phụ thuộc được xem lại:
Chỉ số, tập dữ liệu và cách xử lý thiếu:
Phần thay đổi, phần giữ nguyên và lý do:
Ảnh hưởng đến công việc đang làm:
Phép kiểm chứng và điều kiện hoàn thành:
Ý kiến còn khác:
Quyết định đã được xác nhận hay mới là đề nghị:
Trách nhiệm và mốc cần chốt:
Điều kiện xem xét lại tiếp theo:
```

Khi dữ liệu mới sửa một báo cáo cũ, giữ lý do và phạm vi bản sửa. Khi phát hiện thêm công việc, cập nhật công sức và phụ thuộc; không giữ lịch cũ như chắc chắn. Khi một câu hỏi được giải quyết, đóng đúng câu hỏi đó thay vì giữ việc thừa hoặc đóng toàn bộ chủ đề.

Điều chỉnh ưu tiên có ích khi thông tin mới làm cho lựa chọn rõ hơn, chứ không chỉ làm thứ tự thay đổi. Người đọc cần truy được từ dữ liệu và phản hồi đến phần căn cứ được sửa, bước tiếp có thể kiểm tra và điều kiện còn chờ trước khi cam kết.
