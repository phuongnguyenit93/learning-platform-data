# Ghi chép, mã hóa và tổng hợp dữ liệu định tính bằng affinity mapping

> **Trọng tâm bài học:** Biến ghi chép thành mẩu bằng chứng có nguồn, mã và nhóm affinity để viết nhận định phục vụ quyết định sản phẩm. **Nguyên tắc cốt lõi:** Luôn tách dữ liệu khỏi diễn giải, giữ ngoại lệ và giới hạn kết luận trong phạm vi bằng chứng; số thẻ hoặc số phiếu không chứng minh mức phổ biến của nhu cầu.

## Mục tiêu học tập

- Phân biệt quan sát, lời kể, trích dẫn nguyên văn và diễn giải trong một bản ghi nghiên cứu.
- Thiết kế thẻ bằng chứng có mã nguồn, ngữ cảnh và thông tin chia sẻ phù hợp.
- Xây codebook với định nghĩa, điều kiện đưa vào và loại trừ để mã hóa nhất quán.
- Tạo nhóm affinity, đặt tên có ý nghĩa và kiểm tra các trường hợp đối lập.
- Viết nhận định có phạm vi, căn cứ, giới hạn và giả thuyết kiểm chứng tiếp theo.

Một buổi phỏng vấn có thể tạo ra hàng chục trang ghi chép. Sau vài buổi, nhóm sản phẩm thường có rất nhiều câu chuyện nhưng vẫn chưa trả lời được: vấn đề nào đáng giải quyết, xảy ra trong điều kiện nào và bằng chứng nào đủ sức thay đổi quyết định?

Trong quản trị sản phẩm, tổng hợp định tính là quá trình biến lời kể và hành vi thành một cách hiểu có căn cứ về vấn đề của người dùng. Kết quả không phải một bức tường giấy ghi chú đẹp mắt, cũng không phải danh sách các tính năng được nhắc đến nhiều nhất. Kết quả cần giúp nhóm xác định vấn đề, kiểm chứng giả thuyết, định vị giá trị, ưu tiên thử nghiệm và chọn điều cần đo tiếp theo.

Bài học đi từ ghi chép có cấu trúc, mã hóa dữ liệu đến **affinity mapping**, tức nhóm các mẩu bằng chứng theo quan hệ ý nghĩa. Các ví dụ về một sản phẩm điều phối lịch tư vấn trong bài đều là dữ liệu giả lập để học phương pháp, không phải kết quả nghiên cứu thực tế.

## 1. Đặt câu hỏi quyết định trước khi tổ chức dữ liệu

Nếu bắt đầu bằng câu hỏi “Người dùng nói gì?”, nhóm rất dễ thu được một bản tóm tắt dài nhưng không dùng được. Hãy bắt đầu bằng hai câu hỏi cụ thể hơn:

- **Cần quyết định điều gì?** Ví dụ: trong quý tới, nên tập trung giảm thời gian tạo lịch hay giảm việc bỏ sót thay đổi lịch?
- **Cần hiểu điều gì để ra quyết định đó?** Ví dụ: khi lịch thay đổi, người điều phối phát hiện bằng cách nào, xác nhận với ai và làm gì để tin rằng người liên quan đã nhận thông tin?

Một khung tổng hợp tối thiểu có thể gồm:

| Thành phần | Ví dụ giả lập |
|---|---|
| Quyết định sản phẩm | Chọn vấn đề để thử nghiệm trước, chưa cam kết xây tính năng |
| Câu hỏi nghiên cứu | Điều gì làm người điều phối mất niềm tin vào trạng thái lịch? |
| Đối tượng và ngữ cảnh | Người điều phối tại đơn vị có nhiều người cùng thay đổi lịch |
| Phạm vi dữ liệu | Phỏng vấn và quan sát một tình huống đổi lịch gần đây |
| Giả thuyết ban đầu | Người dùng bỏ sót thay đổi vì chưa có thông báo đủ nổi bật |
| Bằng chứng có thể phản bác | Người dùng đã thấy thông báo nhưng vẫn không biết người nhận đã xác nhận hay chưa |

Giữ giả thuyết ban đầu ở vị trí dễ nhìn nhưng không dùng nó làm kết luận định sẵn. Mục tiêu của phân tích là làm rõ hoặc sửa cách hiểu, kể cả khi điều đó khiến nhóm phải bỏ ý tưởng đã yêu thích.

## 2. Phân biệt các lớp từ dữ liệu đến quyết định

Nhóm cần dùng các lớp khái niệm nhất quán để không biến suy đoán thành sự thật.

| Lớp | Ý nghĩa | Ví dụ giả lập |
|---|---|---|
| Dữ liệu nguồn | Bản ghi âm được cho phép, ghi chép hiện trường, bản chép lời hoặc hiện vật đã được xử lý riêng tư | Đoạn trao đổi về lần đổi lịch gần nhất |
| Mẩu bằng chứng | Một đoạn lời kể hoặc hành vi có ngữ cảnh và có thể truy về nguồn | P03 mở danh sách lịch rồi nhắn riêng cho từng người bị ảnh hưởng |
| Mã, hay code | Nhãn ngắn mô tả một khía cạnh có liên quan của mẩu bằng chứng | `xác_nhận_ngoài_hệ_thống` |
| Nhóm affinity | Tập các mẩu có quan hệ ý nghĩa để cùng xem xét | Các cách kiểm tra xem thay đổi đã đến đúng người chưa |
| Chủ đề, hay theme | Mẫu ý nghĩa giải thích một vấn đề xuyên qua các mẩu dữ liệu | Trạng thái đã đổi chưa đồng nghĩa với việc phối hợp đã hoàn tất |
| Nhận định, hay insight | Cách hiểu có căn cứ về người dùng, ngữ cảnh, rào cản và hệ quả | Người điều phối phải tự đóng vòng xác nhận vì trạng thái hiện tại không cho biết người bị ảnh hưởng đã nắm được thay đổi |
| Hướng hành động | Việc cần thử hoặc tìm hiểu tiếp từ nhận định | Thử nguyên mẫu cho thấy người cần xác nhận và tình trạng phản hồi |

Một mã không phải một nhận định. “Thông báo” chỉ là nhãn chủ đề rộng; “người điều phối dùng tin nhắn riêng để kiểm chứng việc tiếp nhận thay đổi” đã gần hơn với một mẫu hành vi có ích cho sản phẩm.

Một nhận định cũng không tự động chứng minh một giải pháp. Bằng chứng về nhu cầu xác nhận chưa đủ để kết luận phải làm thông báo đẩy, tích hợp ứng dụng trò chuyện hay thêm một màn hình mới.

## 3. Ghi chép sao cho có thể phân tích và kiểm tra lại

### 3.1. Chuẩn bị cấu trúc ghi chép

Ghi chép nên đủ ngắn để người ghi theo kịp buổi nghiên cứu, nhưng đủ rõ để một người không tham dự vẫn phân biệt được chuyện gì đã xảy ra.

Mẫu thực hành:

```text
Phiên: S03
Người tham gia: P03
Ngữ cảnh: điều phối lịch, có nhiều người cùng sửa
Nguồn: ghi chép quan sát; đối chiếu bản ghi nếu có quyền sử dụng

Mã đoạn: S03-N07
Vị trí nguồn: ghi chép mục 7 / mốc bản ghi đã xác minh
Loại: quan sát / lời kể / trích dẫn nguyên văn / diễn giải
Nội dung: một sự kiện hoặc một ý có thể hiểu độc lập
Ngữ cảnh đi kèm: tác vụ, điều kiện, ai liên quan nếu cần
Ghi chú người nghiên cứu: câu hỏi còn mở, không trộn vào nội dung nguồn
Mức chắc chắn của bản ghi: đã đối chiếu / cần đối chiếu / thiếu ngữ cảnh
```

Không cần ép tất cả dữ liệu vào một công cụ cụ thể. Bảng tính, tài liệu văn bản hay bảng cộng tác đều có thể dùng được nếu giữ được nguồn, ngữ cảnh và quyền truy cập phù hợp.

### 3.2. Tách lời người dùng, điều quan sát và cách diễn giải

| Cách ghi | Chất lượng và cách xử lý |
|---|---|
| “Người dùng thấy hệ thống rất tệ.” | Không rõ là lời nói hay suy đoán của người ghi; cần viết lại theo nguồn |
| Quan sát: P03 mở hai trang để đối chiếu giờ hẹn trước khi xác nhận | Mô tả hành vi, có thể dùng làm bằng chứng nếu truy được về phiên |
| Lời kể, diễn đạt lại: P03 cho biết thường hỏi đồng nghiệp trước khi chốt thay đổi | Giữ rõ đây là lời kể, không phải hành vi đã quan sát |
| Trích dẫn đã kiểm tra: “Tôi phải nhắn lại mới yên tâm.” | Giữ nguyên lời và dẫn nguồn; phần ngữ cảnh cần cho biết đang nhắn về việc gì |
| Diễn giải của người nghiên cứu: có thể đang thiếu tín hiệu xác nhận đáng tin | Hữu ích như giả thuyết phân tích, nhưng không trình bày như phát ngôn của người tham gia |

Nếu chưa kiểm tra được câu chữ, dùng nhãn “diễn đạt lại”, không đặt trong dấu ngoặc kép như trích dẫn nguyên văn. Không bổ sung cảm xúc, động cơ hoặc mức độ khó chịu chỉ vì một hành vi có vẻ gợi ý như vậy.

### 3.3. Ghi sự kiện cụ thể thay vì chỉ ghi ý kiến chung

“Tôi muốn hệ thống nhanh hơn” chưa cho biết nhanh ở bước nào và vì sao quan trọng. Ghi chép tốt nên giữ lại một tình huống cụ thể:

- Người dùng đang cố hoàn thành việc gì?
- Điều gì kích hoạt tác vụ?
- Họ đã làm gì trước, trong và sau thời điểm gặp khó khăn?
- Họ sử dụng tài liệu, công cụ hoặc người hỗ trợ nào?
- Kết quả cuối cùng ra sao? Có hệ quả hay chi phí nào được xác nhận?
- Phần nào do quan sát, phần nào chỉ được người tham gia nhớ lại?

Không tự tạo con số thời gian hoặc tổn thất nếu buổi nghiên cứu không ghi nhận. “Phải kiểm tra lại hai nơi” có căn cứ hơn “lãng phí nhiều giờ mỗi ngày” khi chưa có dữ liệu về thời lượng.

### 3.4. Tổng kết nhanh sau từng phiên, chưa vội chốt chủ đề

Sau một phiên, dành thời gian bổ sung các chỗ ghi tắt khi ngữ cảnh còn rõ:

1. Đánh dấu các đoạn cần đối chiếu nguồn.
2. Ghi những hành vi bất ngờ và giả thuyết bị thách thức.
3. Liệt kê câu hỏi chưa được trả lời.
4. Phân biệt sự kiện của phiên với suy nghĩ của nhóm.
5. Chuẩn hóa mã phiên và mã người tham gia.

Đây là bước bảo toàn dữ liệu, không phải cuộc bỏ phiếu chọn kết luận ngay sau khi nghe một câu chuyện nổi bật.

## 4. Chuẩn bị và bảo vệ dữ liệu trước khi chia sẻ

Chỉ sử dụng dữ liệu trong phạm vi người tham gia đã đồng ý và theo quy định áp dụng của tổ chức. Việc được tham gia một buổi phỏng vấn không có nghĩa là mọi bản ghi đều có thể đưa lên một bảng dùng chung.

- Thay tên người bằng mã như P01, P02; tách thông tin liên hệ khỏi bảng phân tích.
- Loại bỏ hoặc che thông tin định danh trong ảnh chụp, tài liệu, đường dẫn và trích dẫn.
- Kiểm tra cả thông tin định danh gián tiếp. Một chức vụ hiếm kết hợp với tên đơn vị có thể khiến người đọc nhận ra người tham gia.
- Chỉ đưa lên bảng affinity phần dữ liệu cần cho câu hỏi nghiên cứu. Không sao chép toàn bộ chi tiết nhạy cảm chỉ để mọi người “có đủ ngữ cảnh”.
- Giới hạn quyền xem nguồn và thời gian lưu theo thỏa thuận, chính sách nghiên cứu của nhóm.
- Nếu dùng công cụ chép lời hoặc hỗ trợ phân tích, xác nhận công cụ được phép nhận loại dữ liệu đó trước khi tải lên.

Gán mã người tham gia là **giả danh hóa**, không tự động làm dữ liệu hoàn toàn ẩn danh. Nếu vẫn có thể nối mã với danh tính hoặc suy ra người cụ thể từ nội dung, nhóm vẫn phải bảo vệ dữ liệu đó.

## 5. Mã hóa dữ liệu: làm rõ ý nghĩa mà không làm mất ngữ cảnh

### 5.1. Chọn đơn vị mã hóa

Một đơn vị mã hóa có thể là một câu, vài câu liên tiếp hoặc một đoạn mô tả hành vi. Chọn theo **đơn vị ý nghĩa**, không cắt máy móc mỗi câu thành một thẻ.

Ví dụ giả lập:

> P03 kể rằng sau khi đổi lịch, họ nhắn riêng cho người liên quan; nếu chưa được trả lời thì họ chưa xem việc đổi lịch là hoàn tất.

Đoạn này chứa một chuỗi hành vi liên kết. Nếu tách thành “đổi lịch”, “nhắn riêng”, “chưa hoàn tất” mà không giữ quan hệ, nhóm sẽ mất cơ chế quan trọng: nhắn riêng là cách kiểm chứng kết quả của thay đổi.

Một mẩu dữ liệu có thể mang nhiều mã, chẳng hạn `xác_nhận_ngoài_hệ_thống` và `tiêu_chí_hoàn_tất_tác_vụ`. Không cần sao chép nó thành hai bằng chứng độc lập. Nếu công cụ bắt buộc tạo hai thẻ, phải giữ cùng mã nguồn và đánh dấu bản sao để không đếm hai lần.

### 5.2. Kết hợp mã khởi đầu và mã nảy sinh từ dữ liệu

Có hai hướng thường dùng:

- **Mã hóa suy diễn:** bắt đầu từ câu hỏi nghiên cứu hoặc khung đã có, chẳng hạn “điểm kích hoạt”, “rào cản”, “cách xử lý hiện tại”, “hệ quả”. Cách này giúp giữ liên hệ với quyết định cần đưa ra.
- **Mã hóa quy nạp:** tạo mã khi đọc thấy ý nghĩa mới trong dữ liệu, chẳng hạn “đã cập nhật nhưng chưa được tiếp nhận”. Cách này giúp tránh chỉ nhìn thấy điều nhóm dự đoán trước.

Trong nghiên cứu sản phẩm, có thể dùng khung rộng để định hướng rồi cho phép mã mới xuất hiện. Cần giữ một chỗ cho “khác/chưa rõ” thay vì nhét mọi dữ liệu vào danh sách mã cố định.

### 5.3. Tạo bảng định nghĩa mã, hay codebook

Codebook giúp các thành viên hiểu mã theo cùng một cách, không chỉ dùng cùng một từ.

| Mã | Định nghĩa | Đưa vào khi | Không đưa vào khi |
|---|---|---|---|
| `xác_nhận_ngoài_hệ_thống` | Dùng một kênh khác để kiểm tra việc người liên quan tiếp nhận thay đổi | Nhắn riêng hoặc gọi để hỏi đã nhận thay đổi chưa | Dùng kênh khác để gửi tài liệu không liên quan đến xác nhận |
| `trạng_thái_mơ_hồ` | Trạng thái hiện có chưa đủ để người dùng quyết định bước tiếp theo | Không rõ đã lưu, đã gửi hoặc đã được tiếp nhận | Người dùng biết trạng thái nhưng không đồng ý với nội dung |
| `đối_chiếu_nhiều_nguồn` | So sánh thông tin ở nhiều nơi trước khi hành động | Mở lịch và danh sách riêng để kiểm tra cùng một cuộc hẹn | Mở hai công cụ cho hai tác vụ không liên quan |
| `tín_hiệu_đủ_dùng` | Người dùng có căn cứ phù hợp để dừng kiểm tra | Xác nhận trực tiếp hoặc quy trình hiện tại cho phép kết thúc rõ ràng | Người dùng bỏ kiểm tra vì không còn thời gian, dù vẫn không chắc |

Codebook có thể thay đổi khi đọc thêm dữ liệu. Mỗi lần gộp, tách hoặc đổi định nghĩa mã, ghi lại lý do và xem lại những đoạn đã mã hóa có liên quan. Không đổi ý nghĩa của mã ở giữa quá trình rồi giữ nguyên kết quả cũ như thể chúng vẫn tương đương.

### 5.4. Cách thực hiện một lượt mã hóa

1. Đọc trọn một phiên để hiểu câu chuyện trước khi cắt đoạn.
2. Chọn các đoạn liên quan đến câu hỏi nghiên cứu, đồng thời giữ những đoạn bất ngờ hoặc mâu thuẫn.
3. Gán mã mô tả sát dữ liệu; tránh nhảy ngay sang tên tính năng.
4. Viết một ghi chú phân tích riêng khi xuất hiện cách giải thích hoặc câu hỏi mới.
5. So sánh với các đoạn đã dùng cùng mã: chúng thật sự cùng ý nghĩa hay chỉ dùng chung từ vựng?
6. Điều chỉnh codebook và rà lại các đoạn liên quan nếu cần.

Ví dụ mã yếu: `cần_tính_năng_đã_đọc`. Mã này đã cài sẵn giải pháp. Mã trung tính hơn là `chưa_biết_người_nhận_đã_nắm_thay_đổi`, vì còn để mở nhiều cách giải quyết.

### 5.5. Khi nhiều người cùng mã hóa

Cho các thành viên thử mã hóa độc lập cùng một tập nhỏ rồi đối chiếu. Bất đồng là tín hiệu để kiểm tra định nghĩa mã, mức ngữ cảnh hoặc cách hiểu khác nhau, không chỉ là lỗi của một người.

Không cần mặc định một chỉ số đồng thuận là điều kiện duy nhất của nghiên cứu tốt. Nếu nhóm dùng chỉ số như một phần phương pháp đã chọn, phải nói rõ cách tính và mục đích. Với phân tích khám phá, trao đổi có căn cứ về các cách đọc dữ liệu thường quan trọng hơn việc cố đạt một tỷ lệ đồng ý đẹp.

## 6. Affinity mapping: nhóm bằng chứng theo ý nghĩa

Affinity mapping là thao tác sắp xếp các mẩu dữ liệu có liên hệ thành nhóm, đặt tên và xem quan hệ giữa các nhóm. Nó hỗ trợ tư duy phân tích và cộng tác, nhưng việc kéo thẻ lên bảng không thay thế cho đọc nguồn hay kiểm tra cách diễn giải.

Mã hóa và affinity mapping bổ trợ nhau, không phải hai tên gọi cho cùng một bước. Mã hóa gắn nhãn vào dữ liệu; affinity mapping giúp nhìn các quan hệ giữa những mẩu dữ liệu, mã và chủ đề. Có thể lặp qua lại giữa hai bước khi phát hiện ý nghĩa mới.

### Bước 1: Viết thẻ bằng chứng đủ tự chứa

Một thẻ nên giữ **một ý có nghĩa**, không chỉ là một từ khóa:

```text
S03-N07 | P03 | lời kể, diễn đạt lại
Sau khi đổi lịch, P03 nhắn riêng cho người liên quan.
Chưa có phản hồi thì P03 chưa xem việc đổi lịch là xong.
Nguồn: S03, ghi chép mục 7
Mã: xác_nhận_ngoài_hệ_thống; tiêu_chí_hoàn_tất_tác_vụ
```

S03-N07 là thẻ minh họa cấu trúc, không phải E07 trong tập dữ liệu độc lập ở mục 7.

Tách thẻ bằng chứng với thẻ diễn giải, câu hỏi và ý tưởng giải pháp bằng nhãn hoặc kiểu thẻ rõ ràng. Có thể dùng màu, nhưng không chỉ dựa vào màu vì người đọc có thể xem ở chế độ đen trắng hoặc khó phân biệt màu.

### Bước 2: Cho mọi người đọc và nhóm độc lập trước

Trong một phiên cộng tác, dành lượt đọc yên lặng trước khi thảo luận. Điều này giảm nguy cơ người có chức vụ cao hoặc người nói trước định hình toàn bộ cách nhóm.

Nhóm theo câu hỏi “Các thẻ này cùng nói lên điều gì?” thay vì “Các thẻ này cùng thuộc màn hình nào?”. Nhóm theo màn hình có ích khi đánh giá một luồng giao diện, nhưng dễ che khuất vấn đề phối hợp đi qua nhiều màn hình và nhiều công cụ.

### Bước 3: Tạo các cụm nhỏ và chấp nhận thẻ đứng riêng

Đưa các thẻ có quan hệ gần nhau cạnh nhau. Chưa cần cố tạo số lượng nhóm bằng nhau hoặc tên nhóm cân đối.

- Nếu một thẻ có thể thuộc nhiều nhóm, giữ liên kết chéo hoặc bản sao có cùng mã nguồn.
- Nếu không chắc cách nhóm, giữ lại một cụm “cần hiểu thêm” và nêu câu hỏi cụ thể.
- Nếu một thẻ khác biệt với phần còn lại, không loại bỏ chỉ vì nó làm bảng kém gọn.

Một trường hợp riêng có thể là một ngữ cảnh quan trọng mà mẫu hiện tại mới chỉ ghi nhận một lần. Nó đáng tìm hiểu tiếp, nhưng chưa đủ để khẳng định là nhu cầu phổ biến.

### Bước 4: Đặt tên bằng một mệnh đề có ý nghĩa

| Tên quá rộng | Tên có giá trị phân tích hơn |
|---|---|
| Thông báo | Thấy thay đổi chưa đủ để tin rằng người liên quan đã biết |
| Lịch | Người điều phối đối chiếu nhiều nguồn trước khi chốt |
| Giao tiếp | Nhóm dùng kênh ngoài để đóng vòng xác nhận |
| Người dùng hài lòng | Quy trình rõ người chịu trách nhiệm giúp giảm kiểm tra lại |

Tên tốt phải được các thẻ trong nhóm hỗ trợ. Nếu tên nhóm chỉ đúng với một thẻ còn những thẻ khác đang bị ép vào, hãy tách hoặc viết lại tên.

### Bước 5: Xem quan hệ giữa các cụm

Hỏi tiếp:

- Cụm nào là điều kiện, cụm nào là hành vi, cụm nào là hệ quả?
- Cùng một khó khăn có xuất hiện ở nhiều giai đoạn của hành trình không?
- Khác biệt đến từ vai trò, quy mô phối hợp, mức rủi ro hay kinh nghiệm?
- Hai cụm tưởng trái ngược có thực ra mô tả hai ngữ cảnh khác nhau không?
- Có lời giải thích thay thế nào phù hợp với bằng chứng không?

Ví dụ, “đã thấy thông báo” và “vẫn nhắn riêng” không nhất thiết mâu thuẫn. Chúng có thể cho thấy thông báo giải quyết việc nhận biết thay đổi, còn nhắn riêng giải quyết việc xác nhận phối hợp.

### Bước 6: Đối chiếu nhóm với nguồn trước khi kết luận

Đọc lại các nguồn quan trọng của mỗi nhóm. Kiểm tra thẻ có bị mất ngữ cảnh, diễn đạt quá mạnh hoặc trộn lời kể với quan sát hay không. Giữ những cách giải thích cạnh tranh nếu dữ liệu chưa cho phép chọn một cách.

Nếu nhóm dùng chấm phiếu, chỉ coi đó là cách chọn phần cần thảo luận hoặc điều tra trước. Số phiếu của thành viên không biến một chủ đề thành sự thật và không phải số lượng người dùng có nhu cầu.

## 7. Sản phẩm mẫu: từ ghi chép đến nhận định sản phẩm

### 7.1. Tập dữ liệu giả lập

Nhóm nghiên cứu một sản phẩm điều phối lịch tư vấn. Câu hỏi là: “Sau một lần đổi lịch, điều gì giúp người điều phối biết việc phối hợp đã hoàn tất?”. Có bốn người tham gia giả lập, mỗi người gắn với một phiên. Các dòng dưới đây là diễn đạt lại để học phân tích, không phải trích dẫn từ nghiên cứu thật.

| ID | Nguồn và ngữ cảnh | Mẩu bằng chứng giả lập |
|---|---|---|
| E01 | P01, lời kể; nhiều người cùng sửa lịch | Sau khi sửa giờ, P01 gửi ảnh lịch vào nhóm trò chuyện và đợi phản hồi |
| E02 | P01, lời kể | P01 phân biệt “đã sửa trên hệ thống” với “mọi người đã đồng ý giờ mới” |
| E03 | P02, quan sát trong tác vụ minh họa | P02 đối chiếu lịch trong hệ thống với danh sách riêng trước khi xác nhận |
| E04 | P02, lời kể | Danh sách riêng dùng để ghi ai đã xác nhận vì lịch hiện tại không thể hiện thông tin này |
| E05 | P03, lời kể; đổi lịch ảnh hưởng người khác | P03 đã nhìn thấy thay đổi nhưng vẫn gọi cho người liên quan để biết họ có sắp xếp được không |
| E06 | P03, lời kể | P03 đề nghị có nút gửi thông báo lại, nhưng mô tả mục tiêu là tránh phải hỏi từng người |
| E07 | P04, lời kể; một người phụ trách chốt lịch | P04 thường không nhắn lại vì đơn vị quy ước chỉ một người được chốt thay đổi |
| E08 | P04, lời kể | Khi người phụ trách vắng mặt và không có người thay thế rõ ràng, P04 mới phải hỏi lại từng người |

Nguồn của E03 là quan sát trong tác vụ minh họa, không phải quan sát nhiều ngày trong môi trường làm việc thật. Khi báo cáo, phải giữ giới hạn đó. E03 cho thấy hành vi trong phiên, chưa tự chứng minh tần suất thường ngày.

### 7.2. Mã hóa và tạo cụm ban đầu

| Cụm | Bằng chứng | Cách đọc ban đầu |
|---|---|---|
| Xác nhận diễn ra ở ngoài sản phẩm | E01, E04, E05 | Trò chuyện, danh sách riêng và cuộc gọi bù cho phần phối hợp chưa được phản ánh |
| Có hai tiêu chí hoàn tất | E02, E04, E05 | Trạng thái dữ liệu đã đổi khác với trạng thái người liên quan đã sẵn sàng |
| Trách nhiệm rõ ràng có thể thay thế một phần việc kiểm tra | E07, E08 | Quy trình tổ chức là một lời giải thích cần xem xét, không chỉ giao diện |
| Ý tưởng giải pháp cần tách khỏi nhu cầu | E06 | “Gửi lại thông báo” là một đề xuất; mục tiêu được nêu là giảm hỏi từng người |

E04 xuất hiện trong hai cụm để phân tích hai khía cạnh, nhưng vẫn là **một** mẩu bằng chứng của **một** người. Không cộng số thẻ của tất cả các cụm để suy ra số người gặp vấn đề.

### 7.3. Xây một nhận định có điều kiện

Nhận định sơ bộ có thể viết:

> Trong các tình huống nhiều người cùng bị ảnh hưởng bởi việc đổi lịch, người điều phối cần biết việc xác nhận phối hợp đã hoàn tất, không chỉ biết dữ liệu lịch đã được cập nhật. Khi sản phẩm không phản ánh được điều đó, họ dùng kênh ngoài để kiểm tra. Một quy trình phân trách nhiệm rõ ràng có thể làm giảm nhu cầu kiểm tra lại.

Nhận định này có ích vì nêu được ngữ cảnh, nhu cầu, khoảng trống, cách xử lý và một điều kiện ngoại lệ. Nó chưa khẳng định rằng tất cả người điều phối đều cần cùng một tính năng.

Những điểm chưa biết vẫn phải đi cùng nhận định:

- Chưa biết mức phổ biến của khó khăn trong toàn bộ khách hàng mục tiêu.
- Chưa biết chi phí kiểm tra lại theo thời gian hoặc theo mức ảnh hưởng.
- Chưa tách được ảnh hưởng của quyền sửa lịch, thói quen nhóm và thiết kế trạng thái.
- Chưa kiểm chứng người nhận có sẵn sàng dùng một cơ chế xác nhận mới hay không.
- Chưa biết việc tập trung xác nhận vào sản phẩm có tạo thêm gánh nặng hoặc rủi ro riêng tư không.

### 7.4. Dẫn tới hành động có thể kiểm chứng

Từ nhận định trên, nhóm có thể thử một nguyên mẫu làm rõ ai bị ảnh hưởng và ai cần xác nhận. Đồng thời cần cân nhắc một phương án quy trình: chỉ định người chốt và người thay thế khi vắng mặt.

Mục tiêu thử nghiệm không phải “Người dùng có thích nút xác nhận không?” mà là:

- Người điều phối có xác định đúng trạng thái phối hợp và người cần liên hệ tiếp không?
- Người nhận có hiểu mình cần làm gì không?
- Khi phát sinh trường hợp người phụ trách vắng mặt, quy trình có còn rõ ràng không?
- Người dùng có còn phải dùng kênh ngoài để kiểm chứng không, và vì lý do gì?

Nếu sau này thử trong môi trường thật, cần xác định trước cách đo số lần kiểm tra ngoài hệ thống, thời gian hoàn tất phối hợp và các trường hợp bỏ sót. Quan sát ít thao tác hơn trong nguyên mẫu chưa đủ để khẳng định đã giảm sai sót ngoài thực tế.

### 7.5. Sản phẩm đầu ra hoàn chỉnh: phiếu nhận định và quy tắc sử dụng

Phiếu sau là đầu ra tổng hợp từ đúng E01–E08, dùng để quyết định việc học tiếp chứ chưa phê duyệt xây tính năng. Không có kết quả thử nghiệm mới nào được giả định là đã xảy ra.

| Trường | Nội dung đã điền |
|---|---|
| Mã nhận định | INS-01: Cập nhật lịch chưa đồng nghĩa với hoàn tất phối hợp |
| Câu hỏi quyết định | Nên kiểm chứng việc làm rõ trạng thái xác nhận, làm rõ trách nhiệm chốt lịch hay cả hai trước khi cam kết giải pháp? |
| Người dùng và điều kiện | Người điều phối khi đổi lịch ảnh hưởng người khác; đặc biệt khi nhiều người tham gia hoặc trách nhiệm chưa rõ |
| Điều cần hoàn thành | Biết người liên quan đã có thể phối hợp theo giờ mới, thay vì chỉ biết dữ liệu đã lưu |
| Bằng chứng trực tiếp trong tập giả lập | E01/P01 gửi ảnh và đợi phản hồi; E02/P01 phân biệt hai tiêu chí hoàn tất; E04/P02 kể dùng danh sách theo dõi xác nhận; E05/P03 vẫn gọi dù đã thấy thay đổi |
| Bằng chứng cần giữ giới hạn | E03/P02 chỉ là quan sát đối chiếu trong tác vụ minh họa; E06/P03 là đề xuất nút gửi lại, không chứng minh hiệu quả của nút |
| Diễn giải | Các kênh ngoài đang hỗ trợ đóng vòng phối hợp mà trạng thái cập nhật chưa phản ánh đầy đủ |
| Hệ quả có căn cứ | Có thêm hành vi gửi, gọi hoặc đối chiếu ngoài lịch; chưa có thời lượng, chi phí hay mức sai sót được đo |
| Trường hợp đối lập | E07/P04 thường không nhắn lại khi có người chốt rõ; E08/P04 hỏi lại khi người đó vắng mà thiếu người thay thế |
| Mức tin cậy | Sơ bộ trong bốn trường hợp giả lập; chưa suy rộng thị trường, chưa xác nhận quan hệ nhân quả |
| Hành động đề xuất | Khám phá hai phương án: quy trình chỉ định người chốt/người thay thế và nguyên mẫu hiển thị người cần xác nhận; chưa đưa tính năng vào cam kết phát hành |
| Điều cần quan sát tiếp | Người điều phối chọn đúng bước tiếp theo không, người nhận hiểu trách nhiệm không, còn kiểm tra ngoài vì trạng thái hay vì quyền hạn |
| Điều khiến phải sửa nhận định | Nếu trạng thái đã rõ nhưng người dùng vẫn phải gọi vì người nhận không có quyền đồng ý, bổ sung rào cản quyền hạn; không tiếp tục giải thích chỉ bằng thiếu tín hiệu |

**Bảng quyết định cho người dùng phiếu INS-01:**

| Điều kiện khi rà soát | Xử lý bắt buộc | Quyết định được phép |
|---|---|---|
| Nguồn hỗ trợ nhận định truy được, loại bằng chứng và ngữ cảnh rõ | Đọc kèm các giới hạn và E07–E08 | Dùng INS-01 để chọn câu hỏi và thiết kế thử nghiệm |
| Tình huống tương tự E07, người chốt có mặt và trách nhiệm rõ | Giữ như trường hợp đối lập; tìm xem còn nhu cầu kiểm tra nào | Không mặc định mọi người đều cần thêm xác nhận trong sản phẩm |
| Tình huống tương tự E08, người chốt vắng và không rõ người thay thế | Ghi điều kiện phát sinh; khám phá quy trình thay thế cùng phương án giao diện | Mở nhánh thử nghiệm về trách nhiệm, chưa quy lỗi cho thông báo |
| Một thẻ mất nguồn hoặc không đủ quyền chia sẻ | Tạm loại khỏi tập bằng chứng dùng để kết luận/chia sẻ; đánh dấu cần đối chiếu | Chỉ dùng phần còn đủ căn cứ, hạ phạm vi hoặc hoãn nhận định nếu phần đó không đủ |

### 7.6. Vì sao thiết kế đầu ra như vậy?

1. **Giữ liên kết ID và loại nguồn:** E03 và E04 cùng liên quan P02 nhưng một bên là hành vi trong phiên, một bên là lời kể về mục đích. Liên kết chúng giúp lập luận mà không biến quan sát ngắn thành tần suất thường ngày.
2. **Ghi nhận định theo điều kiện:** E07–E08 làm rõ vai trò của người chốt và người thay thế. Giữ nhánh ngoại lệ tránh ép mọi trường hợp vào giải pháp giao diện.
3. **Tách nhu cầu khỏi ý tưởng giải pháp:** E06 được giữ nhưng không trở thành yêu cầu đã duyệt. Nhờ đó nhóm có thể so sánh phương án quy trình với phương án sản phẩm.
4. **Ghi điều kiện đổi hướng ngay trong phiếu:** Việc chưa đo chi phí và chưa tách quyền hạn là khoảng trống cụ thể. Người nhận phiếu biết cần học gì trước khi ưu tiên xây dựng, thay vì đọc mức tin cậy như một nhãn trang trí.

## 8. Đánh giá sức nặng bằng chứng, không chỉ đếm giấy ghi chú

### 8.1. Tần suất giúp mô tả mẫu, không tự cho biết mức phổ biến

Một người nói cùng vấn đề năm lần vẫn là một người. Hai người có thể đưa ra số thẻ khác nhau vì mức độ nói nhiều, thời lượng phiên hoặc cách ghi chép.

Nếu đếm, cần định nghĩa đơn vị:

- Số người có bằng chứng liên quan.
- Số tình huống hoặc sự kiện độc lập được ghi nhận.
- Số phiên có quan sát hành vi.
- Số đoạn được mã hóa, chỉ phục vụ phân tích tài liệu.

Trong ví dụ, E01 đến E06 đến từ ba người, không phải sáu người. Có thể báo “trong tập giả lập này, ba người cung cấp bằng chứng về việc xác nhận ngoài sản phẩm”. Không được chuyển thành kết luận “75% thị trường cần tính năng xác nhận”, vì đây không phải mẫu xác suất để ước lượng thị trường và cách ghi nhận giữa các trường hợp còn khác nhau.

### 8.2. Xem nhiều chiều cùng lúc

| Chiều đánh giá | Câu hỏi thực hành |
|---|---|
| Độ trực tiếp | Đã quan sát hành vi, nghe kể về sự kiện hay chỉ nghe mong muốn giả định? |
| Chất lượng nguồn | Có truy được nguồn và đủ ngữ cảnh không? |
| Phạm vi | Nhận định đúng cho vai trò, điều kiện và giai đoạn nào? |
| Sự nhất quán | Các nguồn có hỗ trợ cùng một cách hiểu hay chỉ dùng từ tương tự? |
| Trường hợp đối lập | Có ai làm khác hoặc không gặp vấn đề? Vì sao? |
| Hệ quả | Có bằng chứng về tác động thực sự hay mới là sự bất tiện được nhắc đến? |
| Lời giải thích khác | Quy trình, quyền hạn hoặc sự thiếu kinh nghiệm có thể giải thích hành vi không? |
| Khoảng trống | Muốn ra quyết định lớn hơn thì còn thiếu bằng chứng nào? |

Quan sát không tự động “tốt hơn” mọi lời kể: quan sát có thể chỉ bao phủ một thời điểm, còn lời kể có thể mở ra sự kiện hiếm khó quan sát. Điều quan trọng là dùng đúng loại bằng chứng cho đúng kết luận và nêu giới hạn của nó.

### 8.3. Ghi mức tin cậy bằng lý do

Các nhãn “cao”, “trung bình”, “thấp” chỉ hữu ích nếu có tiêu chí. Có thể ghi rõ:

```text
Nhận định: người điều phối phân biệt trạng thái đã cập nhật với đã xác nhận.
Mức tin cậy hiện tại: sơ bộ, giới hạn trong các trường hợp đã nghiên cứu.
Căn cứ: nhiều nguồn mô tả cùng khác biệt; có hành vi đối chiếu trong phiên.
Giới hạn: mẫu nhỏ có chủ đích; chưa quan sát vận hành dài ngày.
Phản chứng/điều kiện: quy trình một người chốt làm giảm kiểm tra lại.
Cần bổ sung: khảo sát thêm các đơn vị có cách phân quyền khác nhau.
```

Không tuyên bố “đã bão hòa” chỉ vì bảng đã đầy hoặc hai buổi gần nhất không tạo mã mới. Mức đủ của dữ liệu phụ thuộc phạm vi câu hỏi, tính đa dạng của nhóm và độ sâu đã đạt được. Nếu dùng khái niệm bão hòa, cần nêu rõ đang đánh giá điều gì và trên phạm vi nào.

## 9. Từ chủ đề sang quyết định trong quản trị sản phẩm

Một gói tổng hợp hữu ích cần để người khác đi ngược từ quyết định về bằng chứng:

```mermaid
flowchart TD
    A["Câu hỏi quyết định"] --> B["Dữ liệu nguồn và quyền sử dụng"]
    B --> C["Thẻ bằng chứng có ID và ngữ cảnh"]
    C --> D["Mã hóa theo codebook"]
    D --> E["Nhóm affinity và đặt tên"]
    E --> F["Đối chiếu nguồn, ngoại lệ và cách giải thích khác"]
    F --> G{"Đủ căn cứ cho phạm vi kết luận?"}
    G -->|Chưa| H["Ghi khoảng trống, bổ sung hoặc kiểm tra nguồn"]
    H --> C
    G -->|Có| I["Nhận định có phạm vi và giới hạn"]
    I --> J["Giả thuyết và thử nghiệm tiếp theo"]
    J --> K["Quyết định kèm mức chắc chắn"]
    K -->|Có bằng chứng mới| F
```

Mỗi mũi tên là một bước chuyển cần giải thích được: nhóm affinity chưa phải nhận định, còn nhận định chưa phải quyết định xây dựng. Vòng quay lại nguồn giúp sửa cách hiểu khi xuất hiện thẻ không khớp hoặc bằng chứng mới.

Đừng bỏ qua mắt xích giữa “nhận định” và “roadmap”. Nghiên cứu định tính giúp làm rõ giá trị và rủi ro, nhưng ưu tiên sản phẩm còn phải kết hợp độ phù hợp chiến lược, quy mô cơ hội, tính khả thi, chi phí và bằng chứng về hiệu quả giải pháp.

| Việc quản trị sản phẩm | Tổng hợp định tính đóng góp gì? | Chưa tự chứng minh điều gì? |
|---|---|---|
| Xác định vấn đề | Ngữ cảnh, nhu cầu và cách xử lý hiện tại | Kích thước thị trường hoặc mức phổ biến toàn bộ khách hàng |
| Định vị giá trị | Ngôn ngữ và kết quả người dùng coi trọng | Thông điệp nào sẽ chuyển đổi tốt nhất |
| Ưu tiên | Mức ảnh hưởng và điều kiện khiến vấn đề đáng chú ý | Điểm số ưu tiên chính xác chỉ từ số lần được nhắc |
| Lập lộ trình | Giả thuyết giá trị cần kiểm chứng và phụ thuộc cần giải quyết | Mọi yêu cầu được nhắc đều phải đưa vào roadmap |
| Ra mắt | Rào cản áp dụng, người liên quan và tiêu chí thành công | Việc chấp nhận sản phẩm trong môi trường thật |
| Điều chỉnh bằng số liệu | Gợi ý cần đo hành vi nào và vì sao | Quan hệ nhân quả chỉ từ lời kể hoặc một nhóm affinity |

Mẫu một thẻ nhận định phục vụ thảo luận:

```text
Tên nhận định: ngắn, có mệnh đề rõ ràng
Người dùng và điều kiện áp dụng:
Điều họ cần hoàn thành:
Rào cản và cách xử lý hiện tại:
Hệ quả đã ghi nhận:
Bằng chứng: ID, loại nguồn, số trường hợp nếu có định nghĩa đếm rõ
Trường hợp đối lập và cách giải thích khác:
Mức tin cậy và giới hạn:
Cơ hội sản phẩm: diễn đạt như vấn đề/cơ hội, chưa khóa giải pháp
Giả thuyết cần thử:
Quyết định được đề xuất hoặc câu hỏi còn mở:
```

Một câu trích dẫn hay có thể minh họa nhận định, nhưng không được dùng thay cho toàn bộ lập luận. Người ra quyết định cần biết câu đó đại diện cho mẫu nào, có ngoại lệ gì và nguồn có được phép chia sẻ hay không.

## Lỗi thường gặp và cách sửa

| Lỗi | Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|---|
| Chỉ tìm bằng chứng ủng hộ | Mọi cụm đều dẫn về tính năng nhóm đã muốn làm | Giả thuyết ban đầu chi phối việc chọn thẻ, làm mất căn cứ phản bác | Ghi giả thuyết có thể bị bác bỏ; chủ động tìm và giữ trường hợp ngược lại như E07 |
| Mất ngữ cảnh khi tách thẻ | Cùng một câu được hiểu như lời khen hoặc lời chê tùy người đọc | Bỏ tác vụ và nguồn khiến người khác không kiểm tra được ý nghĩa | Bổ sung ngữ cảnh tác vụ, loại nguồn và ID; chưa đủ thì đánh dấu cần đối chiếu |
| Nhóm theo giải pháp quá sớm | Các cụm mang tên “AI”, “chatbot”, “thông báo đẩy” | Khóa cách giải trước khi biết nhu cầu; che mất phương án quy trình | Hỏi hành vi đang giải quyết việc gì; đổi “gửi lại thông báo” thành “giảm hỏi từng người”, giữ đề xuất ở thẻ riêng |
| Đếm thẻ thành đếm người | Một người nói nhiều khiến chủ đề trông phổ biến | Bản sao và nhiều đoạn cùng người làm phồng sức nặng bằng chứng | Theo dõi mã người và nguồn; E04 ở hai cụm vẫn chỉ tính một người, một mẩu |
| Đồng thuận giả | Người khác chỉ đồng ý sau ý kiến của quản lý | Áp lực vị thế làm nhóm bỏ cách đọc dữ liệu khác | Có lượt phân tích độc lập; yêu cầu dẫn ID cho mỗi cách hiểu và giữ bất đồng chưa giải quyết |
| Bỏ ngoại lệ | Thẻ khác biệt bị chuyển vào “không quan trọng” | Làm mất điều kiện áp dụng và bỏ lỡ phân khúc hoặc cơ chế khác | So sánh ngữ cảnh, vai trò; giữ E07–E08 để kiểm tra trách nhiệm chốt lịch |
| Kết luận nhân quả quá mạnh | “Người dùng rời bỏ vì trạng thái không rõ” chỉ dựa trên phỏng vấn | Lời kể không loại trừ được nguyên nhân cạnh tranh, dẫn tới ưu tiên sai | Viết “người tham gia mô tả khó khăn về trạng thái”; kiểm tra hành vi và các nguyên nhân khác trước kết luận rời bỏ |
| Chỉ mô tả, không tổng hợp | Báo cáo lần lượt từng người nhưng không có mẫu ý nghĩa | Thiếu so sánh xuyên trường hợp nên nhóm không biết cơ hội chung nào cần kiểm chứng | So sánh E01, E04, E05 và viết chủ đề có phạm vi về xác nhận ngoài sản phẩm |
| Tổng hợp quá mức | Mọi hành vi đều được gọi chung là “thiếu tin tưởng” | Gộp các loại không chắc chắn khiến một giải pháp bị áp cho các vấn đề khác nhau | Tách dữ liệu đúng, đã gửi, đã nhận và đã đồng ý; tìm bằng chứng riêng cho từng loại |
| Công cụ thay thế tư duy | Nhóm chấp nhận cụm do phần mềm tạo mà không kiểm tra | Công cụ có thể gộp sai ngữ cảnh hoặc tạo diễn đạt không có nguồn | Đối chiếu thẻ và ngoại lệ với nguồn; người phân tích chịu trách nhiệm tên nhóm, loại kết quả không truy vết được |

Nếu dùng hỗ trợ tự động để đề xuất mã hoặc nhóm, coi kết quả là bản nháp. Kiểm tra khả năng tạo lời trích sai, gộp các ngữ cảnh khác nhau và bỏ mất trường hợp hiếm. Không để một bản tóm tắt không truy được nguồn trở thành bằng chứng nghiên cứu.

## Bài thực hành

Các bài 1–3 là những tập dữ liệu giả lập độc lập, không gộp với nhau hoặc với E01–E08. Bài 4 dùng tập xuyên suốt; mọi bài đều phải tách **dữ liệu đã có**, **diễn giải của bạn** và **điều muốn kiểm chứng**.

### Bài 1. Chuẩn hóa một bản ghi lẫn nhiều lớp thông tin

**Đầu vào:** Ghi chép phiên S11 với P11 có ba ý: người quan sát thấy P11 mở hai cửa sổ lịch; P11 kể rằng thường nhắn xác nhận sau mỗi lần đổi lịch; người ghi suy đoán P11 không tin hệ thống. Không có bản chép lời nguyên văn hoặc thời lượng tác vụ.

**Đầu ra:** Viết ba dòng thẻ với ID S11-01 đến S11-03, loại thông tin, nội dung và nguồn. Nêu hai điều không được khẳng định từ ghi chép này và một câu hỏi cần kiểm chứng.

### Bài 2. Thiết kế codebook có ranh giới rõ

**Đầu vào:** Bốn lời kể diễn đạt lại: G01/P12 gửi tài liệu đính kèm qua trò chuyện, không hỏi về lịch; G02/P13 gọi hỏi người nhận có sắp xếp được giờ mới không; G03/P14 chưa nhận phản hồi nên chưa coi đổi lịch là xong; G04/P15 đã nhận xác nhận trực tiếp nên dừng hỏi lại. Câu hỏi nghiên cứu là điều gì giúp đóng vòng xác nhận đổi lịch.

**Đầu ra:** Tạo hai mã `xác_nhận_ngoài_hệ_thống` và `chờ_phản_hồi`, mỗi mã có định nghĩa, điều kiện đưa vào và loại trừ. Lập bảng gán mã cho G01–G04, cho phép một dòng không thuộc mã nào, và giải thích một trường hợp biên.

### Bài 3. Xử lý bản sao và nguồn không đủ căn cứ

**Đầu vào:** Bảng affinity có K01/P21/S21 là lời kể về gọi điện xác nhận giờ mới; K01-copy ở cụm khác là bản sao nguyên K01; K02/P22/S22 là lời kể về dùng bảng riêng theo dõi người đã xác nhận; K03 chỉ ghi “ai cũng phải nhắc lại”, không có mã người, phiên hoặc nguồn. Chưa thể bổ sung nguồn cho K03. Một đồng nghiệp kết luận “bốn thẻ chứng minh mọi khách hàng cần thông báo mới”.

**Đầu ra:** Quyết định giữ, liên kết hay tạm loại từng thẻ khỏi tập dùng để kết luận; đếm số mẩu có nguồn độc lập và số người có căn cứ; viết lại kết luận không suy rộng thị trường, rồi nêu hành động với K03.

### Bài 4. Tự tạo một bản tổng hợp nhỏ đầu-cuối

Dùng đúng tám mẩu bằng chứng giả lập E01–E08 ở mục 7. Không bổ sung người tham gia, thời lượng tác vụ hoặc tỷ lệ chuyển đổi chưa được cung cấp.

1. Chọn bốn mã và viết định nghĩa, điều kiện đưa vào, điều kiện loại trừ cho từng mã.
2. Gán mã cho tám mẩu bằng chứng. Một mẩu có thể mang nhiều mã.
3. Tạo từ hai đến bốn nhóm affinity, giữ được liên kết về các ID gốc.
4. Viết một chủ đề giải thích được ít nhất một hành vi và một hệ quả hoặc mục tiêu được nêu trong dữ liệu.
5. Viết một nhận định có điều kiện áp dụng, bằng chứng và giới hạn.
6. Chọn một trường hợp đối lập hoặc một lời giải thích cạnh tranh.
7. Đề xuất một thử nghiệm tiếp theo và nêu kết quả nào sẽ khiến nhóm phải sửa nhận định.

**Đầu ra:** Một gói gồm codebook bốn mã, bảng gán mã E01–E08, hai đến bốn cụm có ID, chủ đề, thẻ nhận định có giới hạn và kế hoạch thử có điều kiện đổi hướng. Không có yêu cầu mọi người phải tạo cùng một sơ đồ; chất lượng nằm ở lập luận và khả năng truy vết.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 và lý do</summary>

**Bài 1.** Một cách chuẩn hóa:

| ID | Loại | Nội dung | Nguồn |
|---|---|---|---|
| S11-01 | Quan sát | P11 mở hai cửa sổ lịch trong phiên | Ghi chép S11, ý 1 |
| S11-02 | Lời kể, diễn đạt lại | P11 kể thường nhắn xác nhận sau mỗi lần đổi lịch | Ghi chép S11, ý 2 |
| S11-03 | Diễn giải, không phải thẻ bằng chứng | Người ghi đặt giả thuyết P11 chưa tin trạng thái hệ thống | Ghi chú phân tích S11, ý 3 |

Không kết luận đã quan sát thói quen thường ngày, cũng không khẳng định động cơ thiếu tin tưởng là lời của P11. Hai cửa sổ có thể phục vụ tác vụ khác; cần hỏi về lần mở hai cửa sổ đó và tín hiệu nào khiến P11 quyết định dừng kiểm tra. Giữ S11-03 ở lớp diễn giải riêng vì động cơ chưa được xác nhận.

**Bài 2.** Codebook có thể quy định:

| Mã | Định nghĩa | Đưa vào | Loại trừ |
|---|---|---|---|
| `xác_nhận_ngoài_hệ_thống` | Dùng kênh ngoài lịch để kiểm tra việc người liên quan có thể theo giờ mới | Gọi hoặc nhắn nhằm kiểm tra khả năng phối hợp | Chỉ gửi tài liệu, hoặc không biết kênh dùng để xác nhận |
| `chờ_phản_hồi` | Chưa có phản hồi nên chưa coi đổi lịch là hoàn tất | Nêu rõ quan hệ giữa thiếu phản hồi và chưa xong | Chờ kỹ thuật tải trang; đã có phản hồi và đã dừng kiểm tra |

| ID | Gán mã | Lý do |
|---|---|---|
| G01 | Không thuộc hai mã | Gửi tài liệu, không kiểm tra việc phối hợp giờ mới |
| G02 | `xác_nhận_ngoài_hệ_thống` | Gọi để hỏi khả năng theo giờ mới |
| G03 | `chờ_phản_hồi` | Thiếu phản hồi gắn trực tiếp với việc chưa hoàn tất |
| G04 | Không thuộc hai mã | Đã có xác nhận và dừng kiểm tra, không còn chờ |

G04 vẫn có ích cho mã mới về tín hiệu kết thúc nếu phạm vi phân tích cần, nhưng không bị ép vào `chờ_phản_hồi`. Không gán mã ngoài hệ thống cho G03 hoặc G04 vì dữ kiện không nói kênh nào; việc cho phép nhiều mã không cho phép suy thêm dữ liệu.

**Bài 3.** Giữ K01 và K02; liên kết K01-copy về K01, không đếm thêm; tạm loại K03 khỏi tập dùng để kết luận và ghi “cần đối chiếu nguồn”. Có **hai mẩu có nguồn độc lập của hai người**, không phải bốn người. Có thể viết: “Trong hai trường hợp có nguồn của tập này, người điều phối kể về gọi hoặc dùng bảng riêng để theo dõi xác nhận; đây là dấu hiệu cần tìm hiểu việc đóng vòng phối hợp, chưa chứng minh mọi khách hàng cần thông báo mới.” Truy lại ghi chép gốc để tìm nguồn K03; nếu không xác minh được thì không đưa vào căn cứ. Nhãn “ai cũng” không tạo thêm người hoặc chứng minh giải pháp.

**Bài 4.** Một phương án cho bảy yêu cầu:

1. Codebook bốn mã có ranh giới như sau:

   | Mã | Định nghĩa | Đưa vào | Loại trừ |
   |---|---|---|---|
   | `xác_nhận_ngoài_hệ_thống` | Kiểm tra hoặc theo dõi phối hợp bằng kênh ngoài lịch | Gửi để đợi xác nhận, gọi hỏi, danh sách theo dõi xác nhận | Chỉ đề nghị tính năng tương lai, hoặc đối chiếu chưa biết mục đích |
   | `tiêu_chí_hoàn_tất` | Nêu dấu hiệu cho biết đổi lịch đã đủ để kết thúc | Phân biệt đã sửa dữ liệu với đã đồng ý; đợi phản hồi để chốt | Chỉ mô tả sửa giờ mà không nói điều kiện kết thúc |
   | `đối_chiếu_nhiều_nguồn` | So sánh dữ liệu từ ít nhất hai nơi | Lịch hệ thống đối chiếu với danh sách riêng | Dùng danh sách riêng nhưng chưa biết có so sánh hay không |
   | `trách_nhiệm_chốt_lịch` | Phân công chốt hoặc thiếu người thay thế ảnh hưởng việc kiểm tra | Có người chốt rõ, người chốt vắng không rõ thay thế | Chỉ có nhiều người liên quan nhưng không nói ai chịu trách nhiệm |

2. Bảng gán mã có thể là:

   | ID | Mã | Lý do / giới hạn |
   |---|---|---|
   | E01 | `xác_nhận_ngoài_hệ_thống` | Gửi ảnh vào nhóm và đợi phản hồi; chưa nói rõ tiêu chí kết thúc tác vụ |
   | E02 | `tiêu_chí_hoàn_tất` | Phân biệt đã sửa với đã đồng ý |
   | E03 | `đối_chiếu_nhiều_nguồn` | Quan sát so lịch với danh sách; chưa tự giải thích mục đích hoặc tần suất |
   | E04 | `xác_nhận_ngoài_hệ_thống` | Danh sách ngoài lịch dùng theo dõi ai xác nhận; không tự thêm hành vi so sánh |
   | E05 | `xác_nhận_ngoài_hệ_thống` | Gọi hỏi khả năng sắp xếp; không tự khẳng định đã hoàn tất |
   | E06 | Chưa gán trong bốn mã; giữ thẻ nhu cầu/ý tưởng riêng | Đề xuất gửi lại nhằm giảm hỏi từng người, chưa phải hành vi dùng tính năng |
   | E07 | `trách_nhiệm_chốt_lịch` | Có một người chốt rõ |
   | E08 | `trách_nhiệm_chốt_lịch` | Thiếu người thay thế dẫn tới hỏi lại từng người; chưa rõ kênh hỏi |

3. Có thể tạo ba cụm: “Dùng kênh ngoài để đóng vòng xác nhận” (E01, E04, E05); “Cần phân biệt dữ liệu đã đổi với phối hợp đã xong” (E02, E03, E04, E05); “Trách nhiệm chốt làm thay đổi nhu cầu kiểm tra” (E07, E08). E03 ở cụm thứ hai chỉ có vai trò hỗ trợ khi đọc cùng E04, không tự chứng minh cơ chế. E06 giữ riêng như ý tưởng cần giải thích bằng mục tiêu giảm hỏi từng người.
4. Chủ đề: Khi chưa rõ việc phối hợp đã hoàn tất, người điều phối tìm tín hiệu qua kênh ngoài; quy trình trách nhiệm rõ có thể giảm việc này. Chủ đề liên kết hành vi với mục tiêu, không chỉ lặp tên tính năng.
5. Nhận định có thể dùng INS-01 ở mục 7.5, giữ E01–E05 làm căn cứ phù hợp từng ý và giới hạn mẫu giả lập. Không tuyên bố chi phí hay tỷ lệ thị trường vì chưa có dữ liệu đó.
6. E07 thử thách kết luận “người điều phối luôn cần nhắn lại”. E08 cho thấy cách làm của P04 thay đổi khi trách nhiệm không còn rõ, nên lời giải thích cạnh tranh là quy trình tổ chức, không chỉ giao diện.
7. So sánh cách xử lý tình huống với hai phương án: làm rõ trách nhiệm trong quy trình và làm rõ xác nhận trong nguyên mẫu. Đây là thử nghiệm khám phá cơ chế, không phải ước lượng thị trường. Nếu trạng thái đã rõ nhưng vẫn phải gọi vì người nhận không có quyền chấp thuận, sửa nhận định để phản ánh quyền hạn, thay vì tiếp tục thêm tín hiệu.

</details>

## Câu hỏi tự kiểm tra

1. Mã, nhóm affinity và nhận định khác nhau ở điểm nào?
2. Vì sao một câu diễn đạt lại không nên đặt trong ngoặc kép như trích dẫn nguyên văn?
3. Khi một thẻ thuộc hai cụm, điều gì cần giữ để không làm tăng giả sức nặng bằng chứng?
4. Tại sao nhiều thành viên bỏ phiếu cho một chủ đề chưa chứng minh chủ đề đúng hoặc phổ biến?
5. Một thẻ đứng riêng nhưng có nguồn rõ nên được xử lý thế nào trước khi loại bỏ?
6. Nếu hai người cùng dùng một mã nhưng hiểu khác định nghĩa, nhóm cần làm gì với dữ liệu đã mã hóa?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6 và lý do</summary>

1. **Mã** gắn nhãn một khía cạnh của dữ liệu; **nhóm affinity** tập hợp các mẩu có quan hệ để xem xét; **nhận định** là cách hiểu có căn cứ về người dùng, ngữ cảnh và rào cản. Giữ ba lớp riêng giúp tránh coi thao tác nhóm thẻ là kết luận đã được chứng minh.
2. Ngoặc kép khiến người đọc tưởng đó là câu chữ đã được đối chiếu. Hãy ghi “lời kể, diễn đạt lại” và liên kết nguồn; chỉ dùng trích dẫn nguyên văn khi đã kiểm tra câu chữ và có quyền chia sẻ.
3. Giữ ID nguồn, mã người và dấu bản sao hoặc liên kết chéo. Một mẩu có thể hỗ trợ hai góc phân tích nhưng không biến thành hai sự kiện hay hai người độc lập.
4. Phiếu phản ánh đánh giá của nhóm phân tích, có thể chịu ảnh hưởng vị thế và giả thuyết sẵn có. Dùng phiếu để chọn phần thảo luận trước; sức nặng nhận định vẫn phải dựa vào nguồn, ngữ cảnh và phản chứng.
5. Kiểm tra nó có thuộc câu hỏi nghiên cứu và cho thấy khác vai trò, điều kiện hay cơ chế không; giữ ngoại lệ hoặc ghi câu hỏi tìm hiểu thêm. Chỉ loại khỏi phạm vi khi có lý do, không vì nó làm bảng thiếu gọn.
6. So sánh những đoạn gây bất đồng, sửa định nghĩa/điều kiện loại trừ trong codebook và ghi lý do thay đổi. Rà lại tất cả đoạn liên quan theo định nghĩa mới vì kết quả cũ không còn chắc đang dùng cùng một nghĩa.

</details>

## Checklist nghiệm thu

- [ ] Câu hỏi nghiên cứu gắn với một quyết định cụ thể, không phải mục tiêu “tìm insight” chung chung.
- [ ] Mỗi mẩu bằng chứng phân biệt rõ lời kể, quan sát, trích dẫn và diễn giải.
- [ ] Các thẻ giữ ID nguồn và đủ ngữ cảnh để kiểm tra lại.
- [ ] Không đặt lời diễn đạt lại trong ngoặc kép như lời trích nguyên văn.
- [ ] Codebook có định nghĩa, điều kiện dùng và những điểm đã thay đổi.
- [ ] Tên nhóm nói lên ý nghĩa, không chỉ là tên màn hình hay tên tính năng.
- [ ] Nhận định được hỗ trợ bởi dữ liệu, có phạm vi và có xét trường hợp đối lập.
- [ ] Nếu có số đếm, đơn vị đếm rõ và không cộng trùng người hoặc nguồn.
- [ ] Không dùng tần suất trong mẫu định tính để suy ra tỷ lệ thị trường.
- [ ] Nhóm biết bằng chứng nào còn thiếu trước khi cam kết xây dựng hoặc ra mắt.
- [ ] Nội dung được chia sẻ nằm trong phạm vi đồng ý và đã xử lý thông tin riêng tư.
- [ ] Đề xuất tiếp theo nêu điều cần học và điều gì có thể làm nhóm đổi hướng.

Tổng hợp tốt không làm dữ liệu trở nên chắc chắn hơn mức vốn có. Nó làm rõ điều đã biết, điều đang suy luận và điều chưa biết, để nhóm sản phẩm chọn hành động tiếp theo với lý do có thể kiểm tra được.

## Tài liệu tham khảo

1. [GOV.UK Service Manual: Taking notes and recording user research sessions](https://www.gov.uk/service-manual/user-research/taking-notes-and-recording-user-research-sessions). Tra cứu cách ghi điều quan sát/nghe thấy, gắn mã phiên và người tham gia, phân biệt ghi chép với diễn giải.
2. [GOV.UK Service Manual: Analyse a research session](https://www.gov.uk/service-manual/user-research/analyse-a-research-session). Tra cứu quá trình trích xuất quan sát, affinity sorting, xác định nhận định và hành động tiếp theo.
3. [GOV.UK Service Manual: Sharing user research findings](https://www.gov.uk/service-manual/user-research/sharing-user-research-findings). Tra cứu cách trình bày phát hiện để nhóm dùng trong quyết định, ưu tiên và hướng phát triển sản phẩm.
4. [GOV.UK Service Manual: Managing user research data and participant privacy](https://www.gov.uk/service-manual/user-research/managing-user-research-data-participant-privacy). Tra cứu quản lý nguồn nghiên cứu, quyền sử dụng, thời hạn lưu và bảo vệ riêng tư khi chia sẻ kết quả.
