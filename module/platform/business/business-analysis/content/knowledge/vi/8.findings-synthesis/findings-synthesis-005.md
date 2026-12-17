# Phân tích mẫu hành vi, điểm đau và các trường hợp khác biệt

Một người phải hỏi lại vì không tìm thấy hướng dẫn; người khác biết cần gì nhưng chưa biết ai cung cấp; người thứ ba chuẩn bị đủ mà phiếu vẫn bị gửi sai cấp. Nếu gộp tất cả thành “người dùng chưa hiểu quy trình”, BA sẽ chọn giải pháp quá chung và có thể bỏ sót lỗi không thuộc kiến thức của người dùng.

Phân tích mẫu hành vi là tìm những liên hệ lặp lại giữa bối cảnh, hành động và kết quả. Phân tích điểm đau làm rõ nơi người dùng gặp công sức, chờ đợi, lỗi hoặc rủi ro có ý nghĩa. Các trường hợp khác biệt giúp kiểm tra giới hạn của kết luận và phát hiện điều kiện khiến công việc thuận lợi hoặc khó khăn hơn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện mẫu hành vi theo tình huống thay vì gán nhãn tính cách hoặc nhóm người.
- Mô tả điểm đau bằng bằng chứng, tác động và phần chưa biết.
- Phân biệt số giao dịch, số người, số lời kể và số lần hiện tượng được ghi nhận.
- Dùng trường hợp thuận lợi hoặc trái chiều để kiểm tra giả thuyết.
- Viết phát hiện có phạm vi và đề xuất bước khảo sát hoặc thử nghiệm tiếp theo.

## 1. Mẫu hành vi không chỉ là điều được nhắc nhiều

Một mẫu có ích thường nối được:

```text
Khi [bối cảnh/điều kiện],
[người hoặc vai trò] thực hiện [hành động/cách ứng phó]
để đạt [mục đích theo nguồn],
nhưng hoặc nhờ đó xuất hiện [kết quả quan sát].
Mẫu được hỗ trợ bởi [nguồn, trường hợp],
và có giới hạn/khác biệt ở [điều kiện].
```

Ví dụ: “Trong những ca phối hợp nhiều đầu mối chưa có người cung cấp từng phần rõ, người đề nghị hỏi nhiều bên để lấy chứng từ; một ca cùng người có đầu mối xác định lại thuận lợi hơn”. Cách viết này gợi cơ chế để kiểm chứng mà chưa khẳng định mọi phiếu phức tạp đều khó.

Câu “người ít dùng kém kỹ năng” mô tả con người theo suy đoán, không phải mẫu hành vi có căn cứ. Tần suất thấp không tự chứng minh kỹ năng thấp. Có thể họ không nhớ đường dẫn hướng dẫn hoặc chỉ gặp một loại việc mới.

### Tách ba cấp

| Cấp | Ví dụ | Cách dùng |
|---|---|---|
| Quan sát/lời kể riêng | U1 hỏi lại hai lần khi chuẩn bị một phiếu. | Giữ bối cảnh, nguồn và mức chắc chắn. |
| Mẫu tạm thời | Một số ca khó tìm thông tin dẫn đến hỏi lại trước gửi. | So sánh thêm ca giống/khác và điều kiện liên quan. |
| Giả thuyết cơ chế | Hướng dẫn tại đúng điểm chuẩn bị có thể giảm hỏi lại. | Thử có kế hoạch; chưa xem là kết luận nhân quả. |

Một lần xuất hiện chưa đủ để gọi là hành vi lặp rộng rãi, nhưng có thể là phát hiện quan trọng nếu tác động lớn. Cần nói đúng “một trường hợp đã có bằng chứng” thay vì bỏ nó hoặc cố gọi thành xu hướng.

## 2. Đặt đúng đơn vị phân tích

Trước khi so sánh, xác định đang phân tích người, phiên làm việc, phiếu, yêu cầu nghiệp vụ hay thông điệp. Một người có thể tạo nhiều giao dịch; một giao dịch có thể được kể nhiều lần hoặc có nhiều bản ghi.

| Câu hỏi | Đơn vị phù hợp có thể là | Điều không được đổi tùy ý |
|---|---|---|
| Bao nhiêu người trong mẫu từng gặp khó khăn? | Người, với tiêu chí “có ít nhất một ca” rõ. | Không dùng số phiếu khó làm số người. |
| Bao nhiêu phiếu thiếu chứng từ ở lần gửi đầu? | Phiếu/lần gửi đầu theo quy ước. | Không tính mọi lần bổ sung như một phiếu mới. |
| Trường hợp nào có hành động hỏi hỗ trợ? | Ca quan sát hoặc phiên làm việc. | Không coi số câu nói trong phỏng vấn là số ca thực tế. |
| Có bao nhiêu yêu cầu hoàn độc lập? | Yêu cầu nghiệp vụ theo mã phù hợp. | Không đếm mọi lần gửi API là yêu cầu mới. |
| Có bao nhiêu sự kiện giao hàng khác nhau? | Mã vận đơn cùng mã sự kiện trong dữ kiện. | Không đếm bản gửi lại thành sự kiện mới. |

Nếu một nguồn phỏng vấn được tóm tắt thành ba thẻ, ba thẻ vẫn là cùng nguồn. Khi mã hóa nhiều chủ đề, giữ mã gốc để tránh tăng tần suất giả.

Với mẫu định tính được chọn có chủ đích, có thể mô tả “trong các ca đã xem”. Muốn suy rộng tỷ lệ hoặc so khác biệt giữa các nhóm, cần cách lấy mẫu, kích thước, phạm vi và phương pháp phù hợp. Đừng để một bảng số nhỏ tạo cảm giác chắc chắn vượt dữ liệu.

## 3. Mô tả điểm đau bằng tác động

Điểm đau không chỉ là lời phàn nàn. Nó có thể là công sức lặp, thông tin không rõ, chờ đợi, lỗi, mất khả năng hoàn thành hoặc rủi ro người dùng đang phải tự quản.

| Mặt | Câu hỏi cần trả lời | Bằng chứng gợi ý |
|---|---|---|
| Vị trí | Xảy ra ở bước hoặc chuyển giao nào? | Luồng công việc, thời điểm, dữ liệu liên quan. |
| Điều kiện | Trong loại trường hợp nào? | Vai trò, loại phiếu, trạng thái, kênh, nguồn. |
| Hành động | Người dùng làm gì để tiếp tục? | Hỏi lại, nhập lại, chờ, chuyển công cụ, dùng cách tạm. |
| Tác động | Mất gì hoặc có rủi ro gì? | Công sức, số lượt làm lại, chậm bước sau, sai quyền, dữ liệu không chắc. |
| Mức phổ biến | Lặp thế nào trong dữ liệu và kỳ nào? | Danh sách ca cùng cách chọn; không chỉ số người nói nhiều. |
| Mức nghiêm trọng | Nếu xảy ra, hậu quả lớn đến đâu? | Tiền, quyền hạn, khả năng vận hành, chất lượng quyết định. |
| Độ chắc chắn | Điều nào đã đối chiếu, điều nào còn là lời kể/giả thuyết? | Liên kết nguồn, phản chứng và câu hỏi mở. |

Một tiêu chí bắt buộc bị vi phạm có thể đáng ưu tiên dù chỉ có một ca. Ngược lại, một khó chịu được nhắc nhiều có thể cần làm rõ trước khi đầu tư lớn. Cần cân nhắc tần suất cùng tác động, rủi ro và khả năng thay đổi, không xếp chỉ theo âm lượng phản hồi.

### Không quy toàn bộ tác động cho một nguyên nhân

Một phiếu sai cấp có 120 phút chờ không chứng minh toàn bộ 120 phút do sai cấp. Muốn biết phần tác động, cần lịch sử chuyển, các mốc, tải và cách xử lý. Tương tự, một người hỏi nhiều lần không chứng minh hướng dẫn thiếu; có thể nguồn dữ liệu, danh mục hoặc trách nhiệm chưa rõ.

## 4. Lập bảng so sánh các ca

Một bảng theo ca giúp nhìn cả điểm giống và khác:

```text
Mã ca và nguồn:
Người/vai trò, bối cảnh và đơn vị phân tích:
Việc cần hoàn thành:
Điều kiện đầu vào, công cụ hoặc nguồn được dùng:
Hành động/cách ứng phó:
Kết quả, công sức và thời gian có căn cứ:
Quy tắc dùng đối chiếu:
Loại thông tin, mức chắc chắn:
Giả thuyết và nguồn cần kiểm tra:
```

Có thể bắt đầu từ mã hoặc nhóm chủ đề, nhưng cần quay lại từng ca để tránh mất bối cảnh. Thẻ “hỏi hỗ trợ” ở người chưa tìm được hướng dẫn khác với thẻ ở người biết danh mục nhưng không có đầu mối cung cấp.

### So sánh theo hai hướng

- **Trong cùng người hoặc vai trò:** khi nào họ gặp khó và khi nào thuận lợi? Điều gì đổi?
- **Giữa các người hoặc nhóm:** cùng điều kiện có hành động giống nhau không; khác biệt nào có thể giải thích?

Cùng một người có ca thuận lợi và khó khăn là dấu nhắc quan trọng: không nên gán vấn đề thành đặc tính cố định của họ. Tuy nhiên, chỉ một cặp ca cũng chưa chứng minh chính yếu tố khác biệt là nguyên nhân; cần kiểm tra các yếu tố khác cùng đổi.

## 5. Phân tích trường hợp khác biệt và phản chứng

Trường hợp khác biệt là ca không phù hợp với mô tả tạm thời hoặc nổi bật vì kết quả, điều kiện, mức rủi ro. Nó có thể là ca thuận lợi, thất bại hoặc chưa đủ dữ liệu.

Các câu hỏi hữu ích:

- Ca này khác ở người, loại việc, dữ liệu, nguồn hướng dẫn hay công cụ?
- Có cùng cách đo, cùng trạng thái và cùng phạm vi không?
- Kết quả lạ có phải lỗi ghi nhận hoặc thiếu bối cảnh không?
- Ca này bác bỏ một khẳng định tuyệt đối hay chỉ thu hẹp một phần?
- Nó gợi một cách làm tốt có thể học hay một rủi ro mới cần kiểm tra?

Nếu khẳng định “mọi người ít dùng đều không tìm được hướng dẫn”, một trường hợp người ít dùng tìm được là phản ví dụ. Cần sửa khẳng định. Không bỏ ca đó bằng nhãn “không điển hình” nếu chưa có lý do dữ liệu hợp lệ.

Một ca khác biệt không tự tạo quy tắc mới. Nó có thể dẫn đến phân nhóm hoặc giả thuyết: loại phiếu mới, đường dẫn dễ tìm, đầu mối rõ hoặc dữ liệu được chuẩn bị trước. Cần tìm bằng chứng tiếp.

### Phân biệt ca khác biệt với dữ liệu sai

Nếu một khoảng chờ âm do hai mốc không cùng múi giờ, cần xác minh lỗi nguồn trước khi xem là hành vi lạ. Nếu dữ liệu thiếu, báo thiếu; không điền 0 để ca trông bình thường. Mọi loại trừ hoặc sửa dữ liệu phải có lý do cùng dấu vết.

## 6. Từ mẫu đến cơ chế và lựa chọn kiểm chứng

Có thể dùng một bảng giả thuyết:

| Quan sát mẫu | Cách giải thích có thể có | Điều cần kiểm chứng |
|---|---|---|
| Người ít dùng hỏi chứng từ, một người khác không hỏi. | Khác đường truy cập, loại phiếu, hiểu biết hoặc hỗ trợ trước đó. | Xem nhiệm vụ, đường tìm, nội dung và bối cảnh của từng ca. |
| Phiếu phối hợp nhiều đầu mối thường phải hỏi. | Chưa rõ trách nhiệm, tài liệu đến muộn hoặc danh mục không khớp. | Ai cung cấp gì, mốc cần có, phản hồi cùng nguồn quy tắc. |
| Phiếu đúng ngưỡng bị phân sai. | Điều kiện so sánh, nguồn hướng dẫn hoặc thay đổi dữ liệu. | Đúng phiên bản, dữ liệu tại phân đầu, cấu hình/kiểm tra và chính sách. |
| Phiếu đúng cấp vẫn chờ. | Tải, lịch, cách ưu tiên, thông báo hoặc dữ liệu mốc. | Dữ liệu hàng chờ, người xử lý và ý nghĩa sự kiện. |

Không dùng tương quan đơn giản như bằng chứng đầy đủ về nguyên nhân. Hai hiện tượng cùng xuất hiện có thể do yếu tố thứ ba hoặc cách chọn mẫu. BA nên nêu cơ chế dự kiến và bằng chứng có thể phản bác, rồi chọn cách kiểm tra phù hợp rủi ro.

Phát hiện nên dẫn đến khảo sát sâu hơn, quan sát, kiểm tra dữ liệu hoặc thử một thay đổi nhỏ. Chưa cần chốt ngay giải pháp lớn cho mọi nhóm.

## 7. Căn cứ và phép đo duyệt phiếu

Dữ kiện giả lập, số tiền tính bằng đồng Việt Nam:

1. Trước tiên số tiền phải là **số nguyên dương**.
2. Nếu hợp lệ nhưng thiếu chứng từ, trả lại bổ sung **trước khi chọn cấp duyệt**.
3. Hợp lệ, đủ chứng từ, **dưới 20.000.000 đồng**: trưởng bộ phận duyệt.
4. Hợp lệ, đủ chứng từ, **từ 20.000.000 đồng**: giám đốc duyệt.
5. Đo thời gian chờ và tỷ lệ sai cấp.

Không tự làm tròn phần lẻ. Phiếu 25 triệu thiếu chứng từ chưa được phân giám đốc; phiếu đúng 20 triệu đủ chứng từ thuộc giám đốc. Nhu cầu thao tác nhanh không cho phép bỏ các điều kiện này.

Trong bài:

```text
Thời gian chờ = Bắt đầu xem xét − Được giao vào hàng đợi duyệt

Tỷ lệ sai cấp (%) =
  Số phiếu đủ điều kiện được phân lần đầu sai cấp
  / Tổng số phiếu đủ điều kiện đã được phân cấp lần đầu
  × 100
```

Đủ điều kiện là số tiền nguyên dương và đủ chứng từ. Mỗi phiếu tính lần phân đầu; sửa lại không xóa sai trước đó. Mẫu số bằng 0 thì tỷ lệ chưa xác định; phiếu chưa đủ điều kiện lọt vào hàng duyệt báo riêng.

Phiếu chưa bắt đầu xem xét cần báo số lượng cùng tuổi hàng chờ tại thời điểm chốt, không gán chờ bằng 0. Phiếu đã bắt đầu nhưng thiếu mốc là khoảng trống dữ liệu khác. Mốc có quyết định còn gồm xử lý, không thay cho bắt đầu xem xét.

Thời gian chuẩn bị/bổ sung nằm ngoài phép đo hàng đợi trên. Một thay đổi làm người đề nghị chuẩn bị lâu hơn có thể giảm công việc ở cấp duyệt; cần xem cả hai phần nếu đánh giá giá trị toàn luồng.

## 8. Bài thực hành: tám phiếu của sáu người

### Đề bài và dữ liệu giả lập

Mẫu được chọn để khám phá khác biệt, chưa đại diện toàn bộ tổ chức. Có tám phiếu độc lập của sáu người U1–U6. U3 có hai phiếu M03, M04; U4 có hai phiếu M05, M08. Không có phiếu bị tính hai lần. Tất cả số tiền đều là số nguyên dương.

Bối cảnh và dữ liệu đã được đối chiếu trong phạm vi bài:

| Ca | Người và bối cảnh | Số tiền (đồng) | Chứng từ khi gửi đầu | Hành động/kết quả |
|---|---|---:|---|---|
| M01 | U1, ít dùng | 10.000.000 | Thiếu | Không tìm được hướng dẫn; hỏi hỗ trợ hai lượt; bị trả bổ sung trước phân cấp. |
| M02 | U2, ít dùng | 19.000.000 | Đủ | Dùng đường dẫn hướng dẫn trực tiếp, không hỏi hỗ trợ; được phân trưởng bộ phận. |
| M03 | U3, thường xuyên | 5.000.000 | Đủ | Nhập lại thông tin đơn vị ở biểu mẫu; phân trưởng bộ phận. |
| M04 | U3, thường xuyên | 6.000.000 | Đủ | Tiếp tục nhập lại cùng loại thông tin; phân trưởng bộ phận. |
| M05 | U4, phối hợp nhiều đầu mối | 25.000.000 | Thiếu | Biết danh mục nhưng chưa rõ ai cung cấp một phần; hỏi ba lượt; trả bổ sung trước phân cấp. |
| M06 | U5, thường xuyên | 20.000.000 | Đủ | Phân trưởng bộ phận; người đề nghị không phải nhập lại trường đã nêu ở M03. |
| M07 | U6, ít dùng | 19.999.999 | Đủ | Chuẩn bị theo hướng dẫn có sẵn; phân trưởng bộ phận. |
| M08 | U4, phối hợp nhiều đầu mối | 25.000.000 | Đủ | Có đầu mối từng phần được chỉ rõ; chỉ hỏi một lượt để xác nhận; phân giám đốc. |

Dữ liệu thời gian chờ được xác nhận đúng hai mốc ở mục 7. Chỉ sáu phiếu đủ điều kiện đã được phân cấp lần đầu dưới đây thuộc nhóm đo; tất cả đã bắt đầu xem xét và có đủ hai mốc:

| Ca | Thời gian chờ (phút) |
|---|---:|
| M02 | 30 |
| M03 | 40 |
| M04 | 20 |
| M06 | 120 |
| M07 | 60 |
| M08 | 90 |

M01, M05 chưa được phân cấp trong phạm vi ghi nhận nên không có thời gian chờ hàng đợi duyệt trong bảng. Không có dữ liệu nguyên nhân chờ, tổng thời gian chuẩn bị, chi phí hoặc phiếu ngoài mẫu. Các ca dùng cùng quy tắc, nhưng không mặc định loại chi, mức khó hoặc tải người duyệt hoàn toàn tương đương.

Một bản nhận xét nháp ghi:

> “Người ít dùng đều không biết chứng từ. Nhóm thường xuyên luôn phải nhập lại. Phiếu phối hợp nhiều đầu mối luôn thiếu giấy. Mọi chậm trễ do phân sai. Có tám người được khảo sát nên các tỷ lệ phản ánh toàn tổ chức.”

Thực hiện:

1. Chỉ ra sai ở đơn vị phân tích và các khẳng định tuyệt đối trong nhận xét nháp.
2. Viết ít nhất ba mẫu/điểm đau có phạm vi, nguồn và giới hạn phù hợp.
3. Xác định các trường hợp khác biệt làm thay đổi kết luận, đặc biệt M02, M07, M08 và M06.
4. Tính tỷ lệ thiếu chứng từ khi gửi đầu của tám phiếu, tỷ lệ sai cấp cùng thời gian chờ trung bình của sáu phiếu đủ điều kiện.
5. Nêu vì sao không dùng ba chỉ số trên thay thế cho nhau hoặc suy ra nguyên nhân chờ.
6. Đề xuất hai bước kiểm chứng tiếp và một thay đổi nhỏ có thể thử, kèm điều kiện bảo vệ quy tắc.

Hãy tự phân tích trước khi đọc phần đối chiếu.

### Tự đối chiếu

**1. Đơn vị và khẳng định quá rộng**

Có tám phiếu của sáu người, không phải tám người. M03, M04 cùng U3 nên thể hiện hai giao dịch lặp ở một người trong mẫu, không phải hai người độc lập.

M02, M07 phản bác câu mọi người ít dùng không biết chuẩn bị. M06 phản bác câu người thường xuyên luôn nhập lại trường đang xét. M08 phản bác câu mọi phiếu phối hợp nhiều đầu mối đều thiếu. Dữ liệu chưa phân tách nguyên nhân chờ nên không đủ kết luận mọi chậm trễ do phân sai. Mẫu có chủ đích không tự phản ánh tỷ lệ toàn tổ chức.

**2. Ba phát hiện có căn cứ**

Trong một ca người ít dùng M01, khó tìm hướng dẫn đi cùng hỏi hỗ trợ và thiếu chứng từ; M02, M07 cùng nhóm tần suất lại thuận lợi hơn với hướng dẫn sẵn. Cần kiểm tra đường truy cập, loại phiếu và cách hiểu trước khi kết luận vấn đề chung hoặc chọn giải pháp.

U3 nhập lại cùng loại thông tin trong M03, M04, cho thấy công việc lặp trong các ca đó. Chưa biết trường có thể tái sử dụng an toàn thế nào hoặc bao nhiêu người khác gặp. M06 cho thấy không phải mọi ca thường xuyên đều có cùng thao tác.

U4 gặp khó khi thiếu đầu mối ở M05 nhưng thuận lợi hơn khi đầu mối được chỉ rõ ở M08. Đây là cơ sở cho giả thuyết trách nhiệm phối hợp có thể quan trọng; cần đối chiếu các điều kiện khác trước khi kết luận quan hệ nhân quả.

Có thể nêu riêng M06: một phiếu đủ điều kiện đúng 20 triệu phân sai cấp. Nó là sai lệch bắt buộc phải xử lý theo căn cứ, không cần nhiều người kể lại để trở thành vấn đề đáng chú ý.

**3. Vai trò trường hợp khác biệt**

M02, M07 giúp thu hẹp kết luận về người ít dùng và tìm điều kiện làm việc tốt. M08 so với M05 gợi so sánh trong cùng người, giảm nguy cơ gán khó khăn cho năng lực cá nhân, nhưng hai phiếu vẫn có thể khác những yếu tố khác.

M06 khác với M03, M04 về nhập lại và có lỗi phân cấp riêng. Không gộp nó vào cùng nguyên nhân “người thường xuyên thao tác nhiều”. Những ca đúng cấp vẫn có chờ, nên việc phân sai không giải thích toàn bộ khoảng chờ trong mẫu.

**4. Các phép tính**

```text
Thiếu chứng từ lần gửi đầu: M01, M05
Tỷ lệ thiếu = 2 / 8 × 100 = 25%

Phiếu đủ điều kiện đã phân lần đầu: 6
Sai cấp: M06, đúng 20 triệu phải đến giám đốc
Tỷ lệ sai cấp = 1 / 6 × 100 ≈ 16,67%

Thời gian chờ trung bình = (30 + 40 + 20 + 120 + 60 + 90) / 6
                         = 60 phút
```

M01, M05 được trả trước phân cấp là hành vi đúng với dữ kiện thiếu chứng từ; không coi chúng là sai cấp hoặc gán chờ bằng 0 rồi thêm vào trung bình hàng đợi. Nếu đánh giá công sức chuẩn bị/bổ sung, cần nguồn riêng chưa có trong đề.

**5. Giới hạn các chỉ số**

Tỷ lệ thiếu chứng từ dùng tám phiếu ở lần gửi đầu; tỷ lệ sai cấp dùng sáu phiếu đủ điều kiện đã được phân; trung bình chờ dùng sáu phiếu có đủ mốc và đã bắt đầu xem xét. Chúng trả lời ba câu hỏi khác nhau.

M06 chờ 120 phút và bị phân sai, nhưng chưa biết phần chờ do sai cấp, tải hay yếu tố khác. M08 đúng cấp vẫn chờ 90 phút. Không có mức mục tiêu được xác nhận trong đề để tự gọi mỗi khoảng chờ là vi phạm cam kết; cần thêm dữ liệu nếu muốn xác định phần có thể giảm.

**6. Kiểm chứng và thử thay đổi**

Có thể quan sát người ít dùng tìm hướng dẫn theo một số loại phiếu, kiểm tra đường truy cập và cách hiểu thông báo; đồng thời xem thêm ca có/không có đầu mối rõ để hiểu phối hợp chứng từ. Với M06, đối chiếu cấu hình, nguồn quy tắc và kiểm tra sát ngưỡng/đúng ngưỡng trên đúng bản.

Một thử nghiệm nhỏ là hiển thị danh mục và đầu mối phù hợp ở bước chuẩn bị cho nhóm tình huống được chọn. Chốt nguồn nội dung, người phụ trách, cách quan sát công sức/hỏi lại và tình trạng chứng từ khi gửi; nêu mục tiêu cùng kỳ xem lại trước thử. Chưa mặc định mọi loại phiếu cần cùng hướng dẫn hoặc thay đổi chắc chắn có ích.

Giữ kiểm tra số tiền nguyên dương, trả bổ sung trước phân cấp và đúng ngưỡng. Đo cả công sức người chuẩn bị cùng kết quả hàng đợi khi phù hợp để tránh chuyển khó khăn sang một nhóm khác. Phân tích mẫu có ích khi làm rõ điều kiện, giữ được phản chứng và dẫn đến hành động kiểm tra được, thay vì biến vài ca thành nhãn cố định cho người dùng.