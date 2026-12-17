# Ghi nhận ngoại lệ, thao tác sửa lỗi và công việc ngoài hệ thống

Một quy trình trên tài liệu có thể chỉ ghi “tiếp nhận → kiểm tra → chuyển duyệt”. Khi khảo sát, BA có thể thấy người thực hiện còn nhắn tin hỏi lại, ghi danh sách riêng, gửi lại thông điệp, sửa cấp đã chọn hoặc đối chiếu kết quả bằng tay. Những việc đó ảnh hưởng kết quả, thời gian và khả năng truy vết, dù không có tên trong sơ đồ ban đầu.

Bài học thuộc chương **Khảo sát hiện trạng** của module Business Analysis. Mục tiêu là ghi được điều thực sự xảy ra, phân biệt nó với quy định và giả thuyết, rồi kiểm tra thao tác khắc phục có phục hồi đúng kết quả hay chỉ làm màn hình trông bình thường.

## 1. Phạm vi và kết quả học tập

Sau bài học, bạn có thể:

- Phân loại nhánh dự kiến, sai lệch, thao tác sửa, cách làm tạm và công việc ngoài hệ thống.
- Thu bằng chứng theo từng trường hợp, người thực hiện, thời điểm và đối tượng nghiệp vụ.
- Giữ lịch sử trước/sau khi sửa để không làm mất dấu sai cấp hoặc tác động trùng.
- Mô tả đường đi ra ngoài hệ thống và cách kết quả quay lại quy trình chính.
- Viết tiêu chí xác minh khắc phục, câu hỏi còn mở và nhu cầu cải tiến có thể truy vết.
- Đề xuất phép đo không trộn thời gian chờ với công sức xử lý hoặc đếm trùng đối tượng.

Ví dụ chính là phiếu đề nghị trong phạm vi kiểm tra và định tuyến tới lúc người đúng cấp bắt đầu xử lý. Kết quả phê duyệt cuối cùng và thanh toán chưa được mô tả. Hai ví dụ hoàn tiền và API giao hàng được dùng độc lập để kiểm tra việc gửi lại, đối soát và tránh tác động trùng.

Tất cả mã, thời điểm, vai trò chi tiết và thao tác bổ sung trong các ví dụ đều là **giả lập cho bài học**. Không trình bày chúng như hiện trạng đã khảo sát ở một tổ chức thật.

## 2. Không gọi mọi đường khác nhau là lỗi

### 2.1. Các nhóm cần phân biệt khi ghi nhận

Bảng sau là quy ước phân tích của bài, không phải phân loại bắt buộc của một công cụ quản lý sự cố:

| Nhóm | Nghĩa trong khảo sát | Ví dụ |
|---|---|---|
| Nhánh dự kiến/biến thể hợp lệ | Quy tắc đã xác định đường xử lý khác theo điều kiện | Số tiền hợp lệ nhưng thiếu chứng từ thì trả lại bổ sung |
| Sai lệch/vi phạm đã có căn cứ | Kết quả hoặc thao tác không thỏa quy tắc áp dụng | Phiếu đủ điều kiện đúng 20 triệu bị đưa vào trưởng bộ phận |
| Tình huống chưa đủ yêu cầu | Chưa có quy tắc được xác nhận để kết luận cách xử lý đúng | Không rõ ai xác định chứng từ đủ khi nguồn dữ liệu chưa có kết quả |
| Thao tác khắc phục/sửa dữ liệu | Hành động nhằm đưa trường hợp cụ thể về kết quả đúng | Sửa một lần định tuyến sai, giữ lịch sử và kiểm tra hàng cũ/mới |
| Cách làm tạm | Cách tiếp tục công việc hoặc giảm ảnh hưởng khi cách thông thường bị vướng | Theo dõi phiếu cần kiểm tra trong danh sách riêng trong lúc chờ xử lý |
| Công việc ngoài hệ thống | Công việc diễn ra ngoài ứng dụng đang là phạm vi khảo sát | Xác minh bằng cuộc gọi, trao đổi qua kênh khác, nhập sổ hoặc bảng tính riêng |

Các nhãn có thể cùng áp dụng cho một trường hợp. Một cuộc gọi vừa là công việc ngoài hệ thống, vừa có thể là cách xác minh được quy định. Một bảng tính có thể là cách làm tạm hoặc là công cụ chính thức của một công đoạn; cần bằng chứng để phân biệt.

### 2.2. Ba nhầm lẫn dễ làm sai kết luận

**Đầu vào sai không tự chứng minh phần mềm lỗi.** Nhập số tiền 0 rồi bị chặn có thể cho thấy kiểm soát đang hoạt động. Vẫn cần khảo sát người dùng hiểu lỗi và sửa được không, nhưng không ghi “lỗi hệ thống” chỉ vì có một lần gửi không thành công.

**Ngoài hệ thống không tự đồng nghĩa trái quy định.** Một công đoạn kiểm tra giấy có thể được tổ chức công nhận. Ngược lại, thường xuyên thực hiện một cách làm chưa chứng minh cách đó có thẩm quyền hoặc bảo vệ đủ kết quả nghiệp vụ.

**Sửa xong một ca không đồng nghĩa đã ngăn tái diễn.** Đổi cấp của một phiếu có thể giải quyết ca hiện tại; nguyên nhân khiến cấp bị chọn sai vẫn có thể tồn tại. Ghi riêng khắc phục trường hợp, kiểm chứng kết quả và hành động ngăn tái diễn.

### 2.3. Ghi trung tính để người thực hiện có thể giải thích

Thay “nhân viên bất cẩn làm sai” bằng sự kiện có thể kiểm tra: “Lần định tuyến đầu của PH-X21 chọn trưởng bộ phận, trong khi số tiền đã gửi là 20 triệu và chứng từ đủ.” Sau đó ghi người/tài khoản theo bằng chứng và hỏi điều kiện nào dẫn đến lựa chọn đó.

Thực hành phân tích sự cố của Google SRE nhấn mạnh tìm các yếu tố góp phần gây sự cố và học để phòng ngừa, thay vì quy lỗi cho cá nhân hoặc đội. Có thể vận dụng tinh thần đó khi khảo sát cách sửa lỗi nghiệp vụ, không cần biến mọi ca nhỏ thành một quy trình postmortem đầy đủ. Xem [Google SRE: Postmortem Culture](https://sre.google/sre-book/postmortem-culture/).

Trung tính không có nghĩa làm mờ trách nhiệm: vẫn cần biết ai thực hiện, ai có quyền quyết định và ai kiểm tra kết quả. Điều chưa biết phải được giữ thành câu hỏi, không thay bằng suy luận từ tên tài khoản.

## 3. Tìm việc ngoài luồng bằng khảo sát có mục tiêu

### 3.1. Chọn ca có khả năng làm lộ phần bị bỏ sót

Ngoài ca thông thường, tìm các ca bị trả lại, sửa dữ liệu, chuyển cấp, mất phản hồi, gửi lại, phải hỏi người khác hoặc chưa thể khép lại. Có thể chọn cả ca đã khắc phục và ca vẫn đang chờ để hiểu điều gì được coi là hoàn tất.

Ghi rõ phạm vi mẫu: kênh, đơn vị, thời kỳ, phiên bản và cách chọn ca. Nếu cố ý chọn nhiều ca có vấn đề để học sâu, không dùng tỷ lệ trong mẫu đó làm tỷ lệ lỗi của toàn bộ quy trình.

Quan sát trong môi trường làm việc quen thuộc giúp thấy công cụ phụ và cách người thực hiện vượt qua rào cản; cần có câu hỏi nghiên cứu và cách ghi nhận phù hợp. Xem [GOV.UK: Contextual research and observation](https://www.gov.uk/service-manual/user-research/contextual-research-and-observation).

### 3.2. Hỏi theo một ca có nhận diện

| Thời đoạn | Câu hỏi gợi ý |
|---|---|
| Trước khi vướng | Trường hợp này bắt đầu thế nào? Bạn đã có những thông tin gì? |
| Phát hiện | Dấu hiệu nào cho biết không thể đi tiếp hoặc kết quả không đúng? Ai phát hiện, ở đâu? |
| Kiểm tra | Bạn tra cứu gì để biết trạng thái thật? Có dùng mã phiếu, mã yêu cầu hoặc mã sự kiện không? |
| Cách làm tạm | Nếu ứng dụng chưa giải quyết được, bạn chuyển sang công cụ/kênh nào? Giữ việc ở đâu? |
| Quyết định sửa | Ai xác định cần sửa gì? Quyền thực hiện và nguồn quy tắc được kiểm tra thế nào? |
| Thực hiện | Có những thao tác nào, bằng công cụ nào, trong bao lâu? Có nhập lại dữ liệu không? |
| Quay lại | Kết quả ngoài hệ thống được ghi trở lại đâu? Làm sao người sau biết bản nào đúng? |
| Xác minh | Dựa vào bằng chứng nào để nói ca đã xử lý xong? Có kiểm tra tác động trùng hoặc việc còn sót không? |
| Tái diễn | Ca giống vậy xảy ra trong phạm vi nào? Có số liệu hay chỉ là cảm nhận? |

Đừng dừng ở câu “bọn tôi xử lý thủ công”. Hãy hỏi thủ công là tra cứu, tính toán, sửa giá trị, xác nhận, thông báo hay làm lại giao dịch. Mỗi việc có rủi ro và bằng chứng khác nhau.

### 3.3. Đi theo một vòng ra ngoài rồi quay lại

Với một bảng tính hoặc kênh trao đổi phụ, ghi rõ:

1. Sự kiện nào làm công việc rời ứng dụng chính.
2. Dữ liệu gì được mang ra, ai nhận, bằng cách nào.
3. Người thực hiện tạo kết luận hoặc bản ghi nào bên ngoài.
4. Ai kiểm tra và cập nhật kết quả vào nguồn chính.
5. Cách tránh hai nơi cùng xử lý một việc hoặc dùng hai phiên bản khác nhau.
6. Dấu hiệu khép lại và phần việc còn mở.

Nếu không có bước quay lại, cần tìm hiểu việc có bị rơi, dữ liệu chỉ nằm ở công cụ phụ hay hệ thống chính chưa phản ánh kết quả. Đừng mặc nhiên xóa công cụ phụ trong đề xuất cải tiến trước khi hiểu nó đang đáp ứng nhu cầu nào.

### 3.4. Ghi điều quan sát và điều suy luận riêng

Ghi chú nên bám điều thấy/nghe được, gắn mã ca và nguồn. Diễn giải và hành động cần làm tiếp được tách riêng; đây cũng là cách ghi nhận được nhấn mạnh trong [GOV.UK: Taking notes and recording user research sessions](https://www.gov.uk/service-manual/user-research/taking-notes-and-recording-user-research-sessions).

Nếu sao chép, ghi hình hoặc lưu trao đổi, thống nhất cách thu và dùng dữ liệu với người tham gia; dùng phần thông tin cần thiết để chứng minh trường hợp. Bài học dùng dữ liệu giả lập nên không cần thu tên thật, tin nhắn riêng hoặc chứng từ thật.

## 4. Mẫu hồ sơ ngoại lệ và thao tác sửa

Một hồ sơ không chỉ có cột “lỗi” và “đã xử lý”. Mẫu đề xuất:

| Nhóm | Nội dung cần ghi |
|---|---|
| Nhận diện | Mã ca ngoại lệ, mã phiếu/lần gửi/lượt chờ hoặc mã yêu cầu/sự kiện liên quan |
| Bối cảnh | Phạm vi quy trình, kênh, thời kỳ, phiên bản và điều kiện đầu vào |
| Cách xử lý dự kiến | Quy tắc nào áp dụng, nguồn xác nhận, kết quả đúng phải là gì |
| Dấu hiệu thực tế | Quan sát, nhật ký, giá trị trước sửa, thời điểm xảy ra và phát hiện |
| Phân loại | Nhánh dự kiến, sai lệch, thiếu yêu cầu; có việc ngoài hệ thống/cách làm tạm hay không |
| Ảnh hưởng | Đối tượng bị ảnh hưởng, tiền, số lượng, thời gian, công sức hoặc việc không thể tiếp tục |
| Hành động | Ai làm gì, công cụ/kênh, mốc bắt đầu/kết thúc, căn cứ quyền thực hiện |
| Giá trị sau sửa | Trạng thái/dữ liệu sau hành động; liên kết với bản trước, không chỉ ghi đè |
| Xác minh | Kiểm tra gì, ai kiểm tra, bằng chứng, kết quả và thời điểm |
| Việc còn mở | Giả thuyết nguyên nhân, người xử lý tiếp, điều kiện khép lại và hành động ngăn tái diễn |

Tách thời điểm sự kiện phát sinh, thời điểm phát hiện và thời điểm ghi chép nếu chúng khác nhau. Mã ca ngoại lệ cũng khác mã nghiệp vụ: một phiếu có thể có nhiều lần vướng; một lần vướng có thể dẫn đến nhiều thao tác khắc phục.

Có thể dùng trạng thái hồ sơ như “đã ghi nhận”, “đang xác minh”, “đã khắc phục ca”, “chờ kiểm chứng”, “đã khép lại”. Đây là quy ước quản lý được đề xuất, không tự thay đổi trạng thái của phiếu, giao dịch tiền hoặc vận đơn.

## 5. Ví dụ chính: phiếu sai cấp được sửa qua nhiều kênh

### 5.1. Quy tắc phải giữ

Dữ kiện bắt buộc của tình huống phiếu:

| Mã | Quy tắc |
|---|---|
| R1 | Trước tiên kiểm tra số tiền là số nguyên dương |
| R2 | Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung trước khi chọn cấp duyệt |
| R3 | Với phiếu hợp lệ, đủ chứng từ: dưới 20 triệu đồng do trưởng bộ phận duyệt; từ 20 triệu đồng do giám đốc duyệt |
| R4 | Đo thời gian chờ và tỷ lệ sai cấp |

Số tiền 0, số âm hoặc có phần thập phân không qua R1. Phiếu 30 triệu đồng thiếu chứng từ phải được trả lại bổ sung, chưa chọn cấp giám đốc. Tại đúng 20 triệu đồng, khi đủ điều kiện, cấp đúng là giám đốc.

Một trao đổi “gấp” bên ngoài không thay đổi R1–R3. Nếu có người gọi một việc là ngoại lệ được phép, phải có nguồn quyền và quy tắc tương ứng; đề bài hiện tại không cung cấp quyền bỏ điều kiện hoặc đổi thẩm quyền.

### 5.2. Dòng thời gian giả lập PH-X21

Phiếu `PH-X21` có số tiền **20.000.000 đồng**, hợp lệ và đủ chứng từ. Cùng một ngày và cùng múi giờ, hồ sơ giả lập ghi:

| Thời điểm | Sự kiện quan sát/dấu vết | Công cụ hoặc kênh | Mã bằng chứng giả lập |
|---|---|---|---|
| 09:00 | Phiếu vào hàng trưởng bộ phận lần đầu | Ứng dụng chính | EV-X21-01 |
| 09:04 | Nhân viên đối chiếu số tiền, chứng từ và R3, phát hiện cấp không đúng | Hồ sơ phiếu và quy tắc | EV-X21-02 |
| 09:05–09:08 | Nhân viên trao đổi với người hỗ trợ về phiếu cần sửa cấp | Kênh trao đổi ngoài ứng dụng | EV-X21-03 |
| 09:08–09:10 | Cùng nhân viên ghi phiếu vào bảng theo dõi việc chờ sửa | Bảng tính riêng | EV-X21-04 |
| 09:12 | Nhật ký ghi rời hàng cũ và tạo lượt chờ giám đốc; giữ dấu vết cấp trước | Ứng dụng chính | EV-X21-05 |
| 09:42 | Người đúng cấp giám đốc bắt đầu xử lý lượt mới | Ứng dụng chính | EV-X21-06 |

Thời gian trao đổi và ghi bảng ở đây được giả lập là hai khoảng hoạt động không chồng lấn của cùng nhân viên. Chưa có số liệu công sức của người hỗ trợ hoặc người thực hiện sửa trong khoảng khác. Cách chuyển cấp trong ca được đưa vào dữ liệu để phân tích; không suy ra một chính sách chung về thu hồi hoặc định tuyến lại.

### 5.3. Ghi hồ sơ mà không làm mất phần chưa biết

| Mục | Nội dung cho PH-X21 |
|---|---|
| Điều đúng theo quy tắc | Đủ điều kiện và đúng 20 triệu: chọn giám đốc |
| Sai lệch đã có căn cứ | Lần đầu vào trưởng bộ phận lúc 09:00 |
| Công việc ngoài hệ thống | Trao đổi 09:05–09:08; ghi bảng 09:08–09:10 |
| Cách làm tạm | Dùng bảng theo dõi để giữ dấu việc cần sửa trong lúc chờ |
| Khắc phục quan sát được | 09:12 có bản ghi rời hàng cũ, tạo lượt giám đốc, không xóa lịch sử |
| Bằng chứng kết quả tiếp theo | 09:42 người đúng cấp bắt đầu lượt giám đốc |
| Chưa xác nhận | Căn cứ quyền sửa của người thao tác; cách bên cũ được biết việc đã chuyển; bảng phụ đã cập nhật khép việc chưa |
| Giả thuyết cần kiểm tra | Có thể liên quan cách chọn cấp, thông tin hiển thị, quy tắc cấu hình hoặc phân công; chưa kết luận nguyên nhân |

Không viết “nguyên nhân: nhân viên chọn nhầm” chỉ từ việc cấp bị chọn sai. Cần biết lựa chọn được gợi ý hay tự tính, dữ liệu lúc đó, phiên bản quy tắc và cách thao tác. Tương tự, việc có tin nhắn hỗ trợ không tự chứng minh người hỗ trợ có quyền cho phép sửa.

### 5.4. Các lớp kết quả phải kiểm chứng riêng

1. **Căn cứ nghiệp vụ:** số tiền, chứng từ và cấp đúng liên quan chính lần gửi này.
2. **Thay đổi trong ứng dụng:** hàng hiện hành đúng cấp, hàng cũ không còn nhận xử lý như một việc đang mở, lịch sử trước sửa vẫn truy được.
3. **Điều kiện thực hiện:** người/tác vụ sửa có quyền và có dấu vết phù hợp với quy tắc được xác nhận.
4. **Bàn giao:** người nhận mới có đúng nội dung/căn cứ; người nhận cũ không tiếp tục làm một bản việc song song ngoài ý muốn.
5. **Công việc bên ngoài:** bảng theo dõi và trao đổi phản ánh kết quả, không để một bản ghi cũ làm phát sinh lần xử lý mới.
6. **Dấu vết đo:** không thay mốc vào hàng đầu bằng mốc lượt mới hoặc dùng giờ nhắn tin làm giờ bắt đầu xử lý.

Trong dữ liệu đã cho, có bằng chứng cho việc sửa bản ghi cấp và việc giám đốc bắt đầu. Các điểm chưa có chứng cứ vẫn cần kiểm tra, không đánh dấu toàn bộ hồ sơ hoàn tất chỉ vì nhãn màn hình hiện là giám đốc.

## 6. Ghi công việc ngoài hệ thống như một phần của quy trình

### 6.1. Lập danh mục công cụ và đường đi

Với mỗi công việc ngoài ứng dụng, có thể dùng bảng:

| Nội dung | Ví dụ PH-X21 | Câu hỏi cần xác nhận |
|---|---|---|
| Mục đích | Hỏi hỗ trợ và nhớ phiếu cần sửa | Nhu cầu nào ứng dụng chưa đáp ứng hoặc khó tìm? |
| Dữ liệu mang ra | Mã phiếu, nội dung cần sửa theo bằng chứng đã thu | Có dữ liệu nào bị sao chép thừa? |
| Công cụ/kênh | Kênh trao đổi; bảng tính riêng | Ai có thể xem, sửa hoặc tạo bản sao? |
| Người làm và người nhận | Nhân viên và bên hỗ trợ trong ca | Vai trò, quyền và người thay thế là ai? |
| Nguồn kết luận | Căn cứ quy tắc và kết quả kiểm tra | Tin nhắn là giải thích, xác nhận hay quyết định có thẩm quyền? |
| Quay lại ứng dụng | Bản ghi sửa lúc 09:12 | Làm sao nối việc ngoài hệ thống với thay đổi này? |
| Khép việc phụ | Chưa có bằng chứng trong đề | Bảng được cập nhật hay vẫn báo đang chờ? |

Trong ranh giới khảo sát, “ngoài hệ thống” nghĩa là ngoài ứng dụng được chọn, không phải ngoài toàn bộ hoạt động doanh nghiệp. Nếu bảng tính là công cụ chính thức, vẫn cần mô tả trao đổi và đối soát; chỉ khác cách xác định trách nhiệm và điều kiện sử dụng.

### 6.2. Những dấu hiệu cần khai thác sâu

- Nhập cùng dữ liệu ở hai nơi nhưng không có mã nối hoặc cách đối chiếu.
- Dùng tên người hoặc số tiền để ghép thay vì nhận diện nghiệp vụ.
- Chỉ một người biết cách sửa, không có căn cứ hoặc dấu vết cho người khác đọc lại.
- Công việc được đánh dấu xong trên bảng phụ nhưng ứng dụng vẫn đang mở, hoặc ngược lại.
- Gửi lại yêu cầu bằng mã mới vì chưa nhận phản hồi, trong khi yêu cầu cũ có thể đã tạo tác động.
- Chỉnh dữ liệu hiện tại làm biến mất trạng thái hoặc cấp đã chọn trước đây.
- Kênh trao đổi trở thành nơi ra quyết định nhưng không rõ quyền hoặc cách cập nhật nguồn chính.

Các dấu hiệu này định hướng câu hỏi, chưa tự chứng minh hành vi sai trong mọi hoàn cảnh. Ghi đúng ca, ảnh hưởng và căn cứ để quyết định cần chuẩn hóa, tích hợp, giữ công cụ hỗ trợ hay thay đổi cách làm.

### 6.3. Đừng tự động hóa một cách làm tạm chưa được hiểu

Một bảng tính giúp nhớ việc có thể cho thấy nhu cầu danh sách theo dõi và nhắc xử lý. Nhưng chuyển nguyên bảng đó vào ứng dụng chưa bảo đảm đúng nhận diện, thẩm quyền hoặc cách khép việc.

Cần hỏi chức năng thực sự đang thiếu: tra cứu kết quả, phân công, đối soát, cảnh báo, sửa có dấu vết hay báo cáo. Sau đó viết nhu cầu và tiêu chí, giữ phần quan sát hiện trạng riêng với phương án giải pháp.

## 7. Kiểm chứng khắc phục trước khi khép trường hợp

### 7.1. So kết quả trước–sau ở đúng mức

| Mức kiểm tra | Ví dụ bằng chứng |
|---|---|
| Trường dữ liệu | Cấp hiện tại, số tiền hoặc mã trạng thái có đúng và giữ đúng nghĩa? |
| Đối tượng nghiệp vụ | Phiếu/yêu cầu/sự kiện đang xét có đúng định danh, không bị gộp với đối tượng khác? |
| Lịch sử | Có đọc được kết quả trước sửa, lý do và tác động đã thực hiện? |
| Các bản việc liên quan | Hàng cũ, bảng phụ hoặc tác vụ đang chờ có còn khả năng xử lý trùng? |
| Tác động bên ngoài | Có khoản tiền, thông báo hoặc yêu cầu tới bên khác đã phát sinh không? |
| Điều kiện quy trình | Người nhận và người thực hiện có đúng trách nhiệm theo nguồn đã xác nhận? |

Sửa một nhãn không tự thu hồi tác động đã phát sinh. Nếu đã có tiền ra hoặc thông báo gửi đi, cần biết trạng thái thật và quy tắc xử lý tương ứng. Bài này chỉ hướng dẫn ghi nhận và kiểm chứng, không cung cấp lệnh sửa dữ liệu hoặc chính sách đảo giao dịch.

### 7.2. Các điều kiện khép ca cần được thống nhất

Một đề xuất quản lý hồ sơ là chỉ khép ca khi kết quả nghiệp vụ được xác nhận, các việc liên quan đã đối soát và bằng chứng/câu hỏi còn lại được ghi rõ. Nếu hành động ngăn tái diễn chưa xong, có thể theo dõi riêng với người phụ trách và liên kết lại ca, theo quy ước tổ chức.

Không dùng một trạng thái “đã xử lý” cho cả khắc phục, kiểm chứng và phòng ngừa nếu chúng chưa thực sự cùng hoàn tất. Điều kiện khép hồ sơ ngoại lệ cũng khác quyết định cuối cùng của phiếu: PH-X21 bắt đầu xử lý đúng cấp chưa có nghĩa phiếu đã được duyệt.

## 8. Hai tình huống độc lập về gửi lại và đối soát

### 8.1. Yêu cầu hoàn tiền thứ hai gửi trùng

Dữ kiện được cung cấp: đơn 900.000 đồng có hai khoản hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai được gửi trùng. Để minh họa ghi nhận, đặt tên giả lập là `HT-01` và `HT-02`.

Nếu cả hai khoản hợp lệ đã hoàn thành và bản gửi lại HT-02 không tạo tác động mới thì:

```text
Tổng đã hoàn = 300.000 + 200.000 = 500.000 đồng
Số tiền còn lại sau hoàn = 900.000 − 500.000 = 400.000 đồng
```

Trong khảo sát, ghi rõ:

- Thiết bị gửi lại vì chưa nhận phản hồi hay người dùng thực sự tạo yêu cầu nghiệp vụ mới?
- Mã và nội dung đã gửi có trùng với HT-02 không; phạm vi duy nhất của mã được quy định thế nào?
- Trước lần gửi lại, giao dịch đã xác nhận hay chỉ đang tiếp nhận? Nguồn nào chứng minh trạng thái thật?
- Có bao nhiêu lần tiếp nhận, bao nhiêu giao dịch và bao nhiêu lần tiền ra gắn với HT-02?
- Người vận hành có tạo mã mới, sửa kết quả hoặc ghi bảng riêng không; có căn cứ và bằng chứng nào?

Ba lần nhận thông điệp không tự thành ba khoản hoàn. Không cộng thêm 200.000 đồng vì có bản gửi trùng. Nếu thực tế đã có tiền ra hai lần cho HT-02, đó là sai lệch cần ghi theo bằng chứng; không sửa báo cáo thành hai lần nhận cùng kết quả để che tác động thứ hai.

Cũng không khẳng định giao dịch thất bại chỉ vì mất phản hồi rồi thực hiện lại bằng mã mới. Cần đối chiếu kết quả gốc và quy tắc tiếp nhận lại. Cách trả kết quả cũ, phát hiện cùng mã khác nội dung hoặc xử lý giao dịch chưa rõ cần được đặc tả với bên có trách nhiệm; bài không tự đặt chính sách đảo tiền.

Số còn lại sau hoàn không phải lợi nhuận. Nếu hai khoản chưa có bằng chứng hoàn thành, chưa đủ căn cứ khẳng định số đã hoàn là 500.000 đồng.

### 8.2. Sự kiện API giao hàng sai thứ tự, trùng hoặc thiếu

Đối soát theo mã vận đơn và mã sự kiện. Các mã/thời điểm dưới đây là bổ sung giả lập; giả sử đối tác đã xác nhận tuyến đơn giản đang vận chuyển rồi đã giao và thời điểm phát sinh có ý nghĩa theo hợp đồng:

| Lần nhận | Vận đơn | Sự kiện | Nội dung | Phát sinh | Nhận |
|---|---|---|---|---|---|
| 1 | VD-01 | E-02 | Đã giao | 10:00 | 10:01 |
| 2 | VD-01 | E-01 | Đang vận chuyển | 09:00 | 10:03 |
| 3 | VD-01 | E-02 | Cùng nội dung lần 1 | 10:00 | 10:05 |

Có ba lần nhận và hai cặp mã sự kiện khác nhau. Lần 2 đến muộn không tự cho phép lùi trạng thái hiện tại; lần 3 không gây thêm tác động nghiệp vụ của E-02, chẳng hạn thông báo giao hàng lần hai. Cần giữ dấu vết nhận và liên kết kết quả đã có.

Nếu vận hành mở cổng đối tác để tra lịch sử hoặc ghi một dòng đối soát riêng, đó là công việc cần ghi cùng nguồn, thời điểm và cách cập nhật lại hệ thống. Không coi thao tác bấm “gửi lại” là khắc phục đạt nếu chưa kiểm tra có tạo tác động trùng không.

Cùng cặp mã khác nội dung là xung đột cần xử lý theo hợp đồng, không tự ghi đè như bản trùng giống hệt. Nếu nhiều nguồn có thể tạo mã giống nhau, hỏi thêm phạm vi mã và nguồn trước khi đối soát toàn hệ thống.

Không thấy một sự kiện chưa đủ kết luận thất lạc. Cần biết nguồn nào phải gửi sự kiện nào và đã qua điều kiện chờ/đối soát được thỏa thuận hay chưa. Không suy ra E-03 mất chỉ từ cách đặt tên E-01, E-02. Trong hệ thống thật, quy tắc thứ tự còn có thể cần số thứ tự/phiên bản, sự kiện điều chỉnh và mức tin cậy của thời điểm nguồn.

## 9. Đo ảnh hưởng mà không trộn các loại thời gian

### 9.1. Công sức và thời gian trôi qua khác nhau

| Đại lượng | Cách hiểu | Ví dụ PH-X21 |
|---|---|---|
| Thời gian trôi qua | Khoảng giữa hai mốc được đặt tên rõ | Từ vào hàng đầu 09:00 đến GD bắt đầu 09:42 là 42 phút |
| Công sức của một người | Tổng khoảng người đó thực sự làm việc theo dấu vết | Trao đổi 3 phút và ghi bảng 2 phút: 5 phút-người đã được ghi |
| Thời gian chờ một lượt | Từ vào hàng của lượt tới bắt đầu xử lý theo định nghĩa | Lượt GD từ 09:12 tới 09:42 là 30 phút |
| Khoảng từ phát hiện tới một dấu mốc tiếp theo | Không tự là thời gian khép ca | 09:04 tới 09:42 là 38 phút, nhưng còn điểm xác minh chưa đủ bằng chứng |

Không cộng 42 phút và 5 phút thành “47 phút xử lý”: các khoảng nằm trong nhau và đo hai thứ khác nhau. Nếu nhiều người làm song song, tổng phút-người có thể lớn hơn thời gian trôi qua; phải ghi người và khoảng hoạt động để không đếm chồng sai.

Năm phút-người ở PH-X21 chỉ là phần công sức đã cung cấp, không phải toàn bộ chi phí khắc phục. Chưa có công sức người hỗ trợ, người sửa và các hoạt động khác. Không tự quy đổi ra tiền nếu chưa có cơ sở và phương pháp.

### 9.2. Thời gian chờ theo lượt

Đề xuất cần nghiệp vụ xác nhận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt
```

Với PH-X21, lượt trưởng bộ phận kết thúc vì rời hàng lúc 09:12 mà chưa có mốc bắt đầu. Không dùng 09:12 làm mốc bắt đầu giả. Lượt giám đốc có đủ hai mốc và chờ 30 phút theo thời gian liên tục.

Cần thống nhất lịch làm việc hay thời gian liên tục, múi giờ, lý do kết thúc lượt, lượt còn mở và dữ liệu thiếu. Lượt chưa bắt đầu có thể được báo tuổi chờ tại thời điểm chốt theo quy ước đã chọn, không có thời gian chờ hoàn tất bằng 0.

Mốc quyết định cuối cùng không thay mốc bắt đầu xử lý. Nếu việc ngoài hệ thống thực sự là bắt đầu xử lý nghiệp vụ, cần định nghĩa và bằng chứng tương ứng; không tự chọn giờ nhắn tin thuận tiện để điền vào chỉ số.

### 9.3. Tỷ lệ sai cấp lần định tuyến đầu

Một định nghĩa đề xuất khác cần xác nhận:

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

PH-X21 vẫn là một ca sai cấp lần đầu dù sau đó đã sửa sang giám đốc. Giữ cấp thực tế chọn lần đầu, nội dung/căn cứ tại thời điểm đó, phiên bản quy tắc và lịch sử sửa.

Ví dụ tập báo cáo giả lập riêng có 4 phiếu đủ điều kiện được định tuyến lần đầu, trong đó 1 phiếu sai cấp: tỷ lệ là 25%. Nếu thêm một phiếu thiếu chứng từ vẫn vào hàng, báo riêng là vi phạm điều kiện tiếp nhận, không đưa vào mẫu số 4 theo định nghĩa này. Mẫu số bằng 0 nghĩa là chưa có tập phiếu để đánh giá, không tự ghi 0%.

Đừng gộp tỷ lệ phiếu bị trả lại đúng quy tắc với tỷ lệ sai cấp. Trả lại do đầu vào thiếu là một nhánh có thể hoạt động đúng; vẫn có thể đo tần suất và công sức bổ sung để tìm cơ hội cải thiện đầu vào, nhưng cần chỉ số riêng.

### 9.4. Theo dõi việc sửa và cách làm tạm

Có thể đề xuất các chỉ số sau, kèm phạm vi và nguồn:

- Số ca cần khắc phục thực sự, tách với nhánh trả lại dự kiến.
- Công sức đã ghi cho từng loại thao tác ngoài hệ thống, cùng phần chưa đủ dữ liệu.
- Số việc đang chờ xác minh hoặc chờ cập nhật lại ứng dụng và tuổi của chúng.
- Số ca tái diễn sau một hành động phòng ngừa, với điều kiện nhận diện và kỳ quan sát rõ.
- Số bản nhận trùng không có tác động mới và số trường hợp phát sinh tác động trùng ngoài dự kiến.

Một bản gửi lại được nhận diện an toàn không phải lỗi chỉ vì nó xuất hiện nhiều lần trong nhật ký. Một số ca được chọn có chủ đích để khảo sát cũng không phải mẫu ngẫu nhiên để suy tần suất lỗi toàn hệ thống.

## 10. Từ hồ sơ hiện trạng đến nhu cầu cải tiến

### 10.1. Giữ đường truy vết

```text
Dấu vết cụ thể
→ Quy tắc/kết quả bị ảnh hưởng
→ Ảnh hưởng và phần việc người dùng phải bù
→ Câu hỏi hoặc nhu cầu đã xác nhận
→ Phương án cần đánh giá
→ Tiêu chí nghiệm thu và phép đo
```

Ví dụ từ PH-X21:

| Thành phần | Nội dung đề xuất để thảo luận |
|---|---|
| Dấu vết | Sai cấp lần đầu; cần trao đổi và ghi bảng riêng để theo dõi sửa |
| Nhu cầu | Biết phiếu nào cần sửa, đang ở đâu, ai xử lý và kết quả nào là hiện hành |
| Quy tắc phải bảo vệ | Chọn cấp sau đủ điều kiện; đúng 20 triệu thuộc giám đốc; giữ được lịch sử sai cấp |
| Tiêu chí có thể kiểm chứng | Khi ca được sửa theo quyền đã xác nhận, hàng hiện hành đúng, bản việc cũ không gây xử lý song song, dấu vết trước/sau và việc theo dõi liên quan được đối chiếu |
| Chưa được kết luận | Phải thay toàn bộ hệ thống, bỏ mọi bảng tính hoặc chỉ cần đào tạo lại người dùng |

Có thể cần thay đổi quy trình, phân quyền, hướng dẫn, dữ liệu hoặc phần mềm. Chưa đủ bằng chứng thì chưa chốt nguyên nhân hay phương án chỉ từ một ca.

### 10.2. Giữ phần quan sát khỏi việc chuẩn hóa cách làm sai

Ghi một cách làm trong hiện trạng không có nghĩa chấp thuận cách đó cho tương lai. Nếu cách làm tạm bỏ qua chứng từ hoặc cho sai cấp, yêu cầu tương lai phải bảo vệ quy tắc bắt buộc; không tự động hóa việc bỏ qua chỉ vì nó đang giúp công việc đi tiếp.

Ngược lại, không bỏ nhu cầu mà công cụ phụ đang đáp ứng. Nếu chưa có danh sách theo dõi sửa, cần giữ đường quản lý việc trong phương án chuyển đổi để ca không rơi khỏi sự theo dõi.

### 10.3. Phân biệt ba mức hoàn thành

- **Khắc phục ca:** đưa trường hợp cụ thể về kết quả đúng trong phạm vi có bằng chứng.
- **Xác minh:** đối chiếu các kết quả và tác động liên quan theo điều kiện đã chốt.
- **Ngăn tái diễn:** hành động xử lý yếu tố góp phần gây vấn đề và được đánh giá lại bằng ca/phép đo phù hợp.

Một ca có thể đã khắc phục trong khi hành động phòng ngừa còn mở. Theo dõi liên kết rõ để không mất việc dài hạn và cũng không làm người đọc tưởng ca hiện tại vẫn ở trạng thái sai. Cách tổ chức trạng thái hồ sơ cần thống nhất với bên vận hành.

## 11. Bài tập thực hành

Làm bài trước khi đọc phần tự đối chiếu. Không cần thao tác lên ứng dụng, dữ liệu hoặc giao dịch thật.

### Bài 1. Phân loại đúng trường hợp

Phân loại các tình huống dưới đây. Một tình huống có thể có nhiều nhãn; nêu phần có bằng chứng và câu hỏi còn mở.

| Ca | Tình huống giả lập |
|---|---|
| C1 | Phiếu số tiền 0 bị trả lại để sửa; chưa chọn cấp |
| C2 | Phiếu 30 triệu đồng, thiếu chứng từ, được trả lại bổ sung |
| C3 | Cùng điều kiện như C2 nhưng có trao đổi “gấp”, phiếu vẫn vào hàng giám đốc |
| C4 | PH-X21 đủ điều kiện nhưng lần đầu vào trưởng bộ phận, sau đó sửa sang giám đốc |
| C5 | Nhân viên giữ một bảng riêng để nhớ các phiếu cần sửa; chưa rõ bảng có được quy trình công nhận hay không |

Vì sao không thể gọi C1 và C2 là lỗi hệ thống chỉ vì không hoàn tất đường vào hàng?

### Bài 2. Lập hồ sơ PH-X21

Dùng mẫu mục 4 và dòng thời gian mục 5, lập hồ sơ có: quy tắc, sai lệch, công việc ngoài ứng dụng, hành động, bằng chứng trước/sau, kết quả và ít nhất ba điểm còn mở. Đề xuất các kiểm tra cần có trước khi kết luận ca đã được khép theo quy ước của tổ chức.

Có thể dùng nhãn “đã xử lý” ngay lúc 09:12 cho cả việc sửa, xác minh và phòng ngừa không? Giải thích.

### Bài 3. Tính các đại lượng của PH-X21

1. Công sức được ghi của nhân viên trao đổi và ghi bảng là bao nhiêu phút-người?
2. Lượt chờ giám đốc kéo dài bao lâu theo thời gian liên tục?
3. Khoảng từ vào hàng đầu tới lúc giám đốc bắt đầu là bao lâu? Vì sao nó khác thời gian chờ lượt mới?
4. Có nên gán 09:12 là lúc bắt đầu xử lý của lượt trưởng bộ phận không?
5. Với tập 4 phiếu đủ điều kiện có 1 sai cấp lần đầu đã sửa và thêm 1 phiếu thiếu chứng từ vẫn vào hàng, tính tỷ lệ theo mục 9 và nêu cách báo phiếu còn lại.

### Bài 4. Mất phản hồi của hoàn tiền

Dùng đơn 900.000 đồng và hai khoản 300.000, 200.000 đồng ở mục 8. Thiết bị gửi lại yêu cầu thứ hai do chưa nhận được phản hồi. Người vận hành đề nghị tạo một mã yêu cầu mới cho khoản 200.000 đồng rồi thực hiện lại để “chắc chắn khách nhận được”.

Nêu dữ liệu cần đối soát trước khi quyết định xử lý, rủi ro của cách làm đề nghị và bằng chứng cần có để nói không hoàn trùng. Nếu hai khoản hợp lệ đã hoàn thành và bản trùng không có tác động mới, tính tổng đã hoàn và số còn lại.

### Bài 5. Ngoại lệ API giao hàng

Dùng VD-01 ở mục 8. Một người thấy E-01 đến sau E-02 nên sửa trạng thái về đang vận chuyển; sau đó bấm gửi lại E-02 và phát thêm một thông báo giao hàng. Người khác nói E-03 chắc bị mất.

Ghi các sai lệch/câu hỏi cần kiểm tra. Phân biệt lần nhận với sự kiện và nêu bằng chứng cần có trước khi xác nhận đã khắc phục.

### Bài 6. Viết nhu cầu từ công việc ngoài hệ thống

Nhân viên nói: “Tôi phải mở bảng riêng mới biết phiếu nào đã nhờ sửa mà chưa xong.” Viết một đoạn ghi nhận hiện trạng trung tính, ít nhất bốn câu hỏi khai thác và một nhu cầu có tiêu chí kết quả. Chưa chọn sẵn việc phải xây một màn hình mới hay bỏ bảng tính.

## 12. Tự đối chiếu

### Bài 1

C1 là đầu vào không qua kiểm tra số tiền và nhánh trả lại dự kiến. C2 là nhánh trả bổ sung đúng R2. Chưa đủ căn cứ gọi chúng là lỗi phần mềm; có thể cần khảo sát thêm chất lượng thông báo hoặc nguyên nhân đầu vào thiếu, nhưng đó là câu hỏi khác.

C3 là vi phạm điều kiện tiếp nhận: số tiền lớn không cho phép chọn giám đốc trước khi đủ chứng từ. Có trao đổi ngoài ứng dụng, nhưng từ “gấp” chưa là căn cứ thẩm quyền để bỏ quy tắc.

C4 có sai cấp lần đầu, thao tác khắc phục, công việc ngoài ứng dụng và các việc xác minh còn mở. C5 là công việc ngoài ứng dụng, có thể là cách làm tạm hoặc công đoạn được công nhận; cần hỏi mục đích, quyền, nguồn cập nhật và đường khép việc trước khi phân loại sâu hơn.

### Bài 2

Hồ sơ cần nối PH-X21 và lượt liên quan với EV-X21-01 đến EV-X21-06, ghi rõ R3, cấp trước/sau, mốc, kênh trao đổi và bảng theo dõi. Giữ việc chưa xác nhận về quyền sửa, thông báo cho bên cũ, cập nhật bảng phụ và nguyên nhân.

Kiểm tra căn cứ đầu vào, cấp/hàng hiện hành, bản việc cũ, lịch sử, người thực hiện đúng quyền, khả năng người nhận mới tiếp tục và phần theo dõi ngoài ứng dụng. Mốc 09:12 mới cho bằng chứng thay đổi hàng; chưa đủ để gộp cả xác minh và ngăn tái diễn thành “đã xử lý”. Bắt đầu đúng cấp lúc 09:42 cũng chưa là kết quả phê duyệt cuối cùng.

### Bài 3

Công sức nhân viên đã ghi là `3 + 2 = 5 phút-người`, không phải toàn bộ công sức khắc phục. Lượt giám đốc chờ 30 phút, từ 09:12 đến 09:42. Khoảng từ vào hàng đầu đến giám đốc bắt đầu là 42 phút, gồm cả lượt sai và chuyển cấp, nên không đồng nhất với chờ của lượt mới.

Không gán 09:12 làm mốc bắt đầu xử lý của lượt trưởng bộ phận: lượt đó rời hàng mà chưa có mốc bắt đầu. Nó cần nhóm kết thúc do chuyển cấp theo định nghĩa đã chọn.

Tỷ lệ sai cấp lần đầu trong tập giả lập là `1/4 × 100% = 25%`, dù đã sửa. Phiếu thiếu chứng từ vẫn vào hàng là vi phạm điều kiện tiếp nhận, báo riêng; không thêm vào mẫu số đủ điều kiện. Nếu mẫu số bằng 0 thì chưa có tập dữ liệu để đánh giá tỷ lệ, không tự ghi 0%.

### Bài 4

Trước hết cần mã/nhận diện yêu cầu gốc, nội dung đã gửi, trạng thái và mã giao dịch nếu có, bằng chứng khoản tiền đã xác nhận, các lần nhận phản hồi và lịch sử xử lý lại. Mất phản hồi không chứng minh giao dịch chưa xảy ra. Tạo mã mới có thể bị hiểu là một yêu cầu nghiệp vụ mới và gây khoản hoàn thứ hai cho cùng nhu cầu.

Bằng chứng không hoàn trùng phải kiểm tra số lần tiền ra và liên kết đúng HT-02, không chỉ số dư cuối hoặc lời hiển thị thành công. Với điều kiện hai khoản đã hoàn thành và bản trùng không có tác động mới, tổng đã hoàn là 500.000 đồng, còn lại 400.000 đồng. Không coi số còn lại là lợi nhuận hoặc đưa yêu cầu mới tiếp nhận vào tổng đã hoàn khi chưa có xác nhận hoàn thành.

### Bài 5

Thứ tự nhận không tự là thứ tự phát sinh. Theo giả định của ví dụ, E-01 là sự kiện trước đến muộn, không phải căn cứ để tự lùi trạng thái đã giao. Gửi lại E-02 cùng nội dung không được gây thêm tác động thông báo giao hàng lần hai.

Có ba lần nhận nhưng hai cặp mã sự kiện ban đầu. Cần giữ bản gốc, thời điểm phát sinh/nhận, lịch sử trạng thái, quy tắc dựng trạng thái và lịch sử thông báo. Nếu đã có thông báo trùng, ghi nhận tác động đó; sửa trạng thái màn hình không làm thông báo đã gửi biến mất.

Không kết luận mất E-03 chỉ từ số thứ tự mã. Cần nguồn kỳ vọng và điều kiện chờ/đối soát. Nếu dùng cổng đối tác hoặc tệp riêng để kiểm tra, ghi thời điểm, phạm vi tra cứu và cách kết luận quay lại hệ thống. Điều kiện xác minh cần bảo vệ trạng thái đúng, không tác động trùng và dấu vết xử lý rõ, theo hợp đồng thực tế đã xác nhận.

### Bài 6

Có thể ghi: “Người tham gia cho biết đang dùng bảng riêng để theo dõi các phiếu đã nhờ sửa nhưng chưa nhận được kết quả. Chưa quan sát đủ cách cập nhật, người sử dụng và cách khép từng dòng; cần đối chiếu một ca cụ thể.”

Các câu hỏi có thể là: bảng được tạo/cập nhật khi nào; mã nào nối với phiếu và lần sửa; ai biết kết quả đã xong; nếu hai người cùng theo dõi thì tránh trùng thế nào; trạng thái nào là hiện hành; khi dữ liệu khác ứng dụng thì xử lý theo nguồn nào.

Nhu cầu có thể là “người theo dõi nhận biết được từng việc cần sửa, bên đang xử lý và kết quả đã xác minh, với liên kết về đúng phiếu/lượt, để không bỏ sót hoặc xử lý lặp”. Tiêu chí là đối chiếu được một ca từ lúc ghi nhận tới khi khép, thấy đúng người/phần việc hiện hành và không có hai bản việc cùng gây tác động ngoài ý muốn. Mức mục tiêu thời gian và phương án cụ thể cần xác nhận thêm.

## 13. Bộ bàn giao để tiếp tục phân tích

Bộ kết quả nên cho người khác đọc lại được một ca: phạm vi, quy tắc, nhật ký sự kiện, bằng chứng, thao tác trong/ngoài ứng dụng, kết quả trước/sau, việc xác minh và phần còn mở. Có thể tổng hợp theo loại ảnh hưởng để chọn ca cần khảo sát sâu, đồng thời giữ mã nối về dữ liệu gốc.

Khi đưa bài vào hồ sơ năng lực BA, trình bày một ca như PH-X21 và một ca gửi lại hoàn tiền hoặc API để cho thấy bạn phân biệt biểu hiện, tác động, khắc phục và phòng ngừa. Ghi rõ đây là dữ liệu giả lập; không nhận một giải pháp là đã triển khai hoặc đã ngăn tái diễn chỉ từ một bản ghi bài học.