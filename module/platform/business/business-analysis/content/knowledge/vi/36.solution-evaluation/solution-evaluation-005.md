# Phân tích nguyên nhân giải pháp chưa đạt kết quả kỳ vọng

Khi giải pháp chưa cho kết quả mong muốn, phản ứng nhanh thường là yêu cầu sửa tính năng, đào tạo lại hoặc thay hệ thống. Những việc đó có thể hữu ích, nhưng cũng có thể chỉ xử lý biểu hiện. BA cần làm rõ **khoảng kết quả nào có thật, cơ chế nào có thể tạo ra khoảng đó, bằng chứng ủng hộ đến đâu và hành động nào có khả năng cải thiện**.

Phân tích nguyên nhân trong đánh giá giải pháp nối dữ liệu hiệu quả với quy trình, quy tắc, cách thực hiện, tích hợp và bối cảnh vận hành. Nó khác việc nhìn một chỉ số rồi chọn một người hoặc một thành phần để quy trách nhiệm. Có thể có nhiều nguyên nhân, nhiều điều kiện góp phần và cả vấn đề đo làm hiểu sai kết quả.

IIBA phân biệt việc đánh giá hạn chế bên trong phạm vi giải pháp với hạn chế ở môi trường doanh nghiệp, rồi dùng phân tích đó để kiến nghị tăng giá trị. Bài dùng cách phân biệt này để tổ chức điều tra; ranh giới thực tế cần dựa vào phạm vi đã xác nhận, không suy từ tên đội hoặc công nghệ. [IIBA Global Business Analysis Core Standard, mục 8.3–8.5](https://www.iiba.org/globalassets/standards-and-resources/core-standard/iiba-core-standard.pdf#page=47).

Các mã, tập dữ liệu, bản dựng, kiến trúc và kết quả kiểm tra bổ sung trong bài đều là **giả lập để học**. Chưa có phần mềm thật được kiểm tra. Tình huống không cung cấp SLA, mục tiêu số, danh mục chứng từ, lịch sử thay chính sách, thời hạn xử lý hoặc thẩm quyền thao tác thật. Không tự thêm những nội dung đó để làm một kết luận nguyên nhân có vẻ đầy đủ.

## 1. Kết quả học tập

Sau bài này, người học có thể:

- Viết phát biểu vấn đề có phạm vi, kỳ vọng, quan sát và giới hạn.
- Kiểm tra dữ liệu đo trước khi quy kết giải pháp không hiệu quả.
- Phân biệt biểu hiện, điều kiện góp phần, cơ chế nguyên nhân và giả thuyết chưa được xác minh.
- Lần theo chuỗi từ đầu vào tới tác động nghiệp vụ và kết quả.
- Tạo nhiều giải thích có thể kiểm tra, kèm bằng chứng phản bác.
- Dùng sơ đồ nhân quả, sơ đồ xương cá và hỏi “vì sao” để tổ chức câu hỏi thay vì thay chứng cứ.
- Phân tích giới hạn giải pháp, thực hiện chuyển đổi và bối cảnh vận hành theo phạm vi.
- Đề xuất hành động gắn với cơ chế và cách kiểm chứng lại.
- Giữ lịch sử và tác dụng phụ trong đánh giá kết quả sau xử lý.

## 2. Làm rõ “chưa đạt” trước khi hỏi nguyên nhân

### 2.1. Một câu nói có thể chứa nhiều vấn đề khác nhau

| Cách nói ban đầu | Cần xác định lại |
|---|---|
| “Hệ thống chọn sai” | Đầu vào nào, quy tắc gì, kết quả tính hay phân công thật, bản/cấu hình nào? |
| “Chờ lâu hơn” | Chờ từ mốc nào tới mốc nào; kỳ nào; phần hoàn tất, mở và chưa biết ra sao? |
| “Người dùng không dùng” | Không có quyền, không biết, không có nhu cầu, tính năng không phù hợp hay dữ liệu sử dụng thiếu? |
| “Đã triển khai mà không có giá trị” | Giá trị kỳ vọng là gì, thời điểm nào, trong phạm vi nào, đã đo phần nào? |
| “Không đạt mục tiêu” | Mục tiêu có được xác nhận, có đúng định nghĩa và mốc đánh giá chưa? |

Nếu chưa có mục tiêu số, vẫn có thể xác minh một hành vi trái quy tắc. Nhưng không tự đặt mục tiêu rồi tuyên bố toàn giải pháp đã thất bại.

Ví dụ đúng 20 triệu đủ điều kiện mà giao trưởng bộ phận trái dữ kiện được cung cấp. Còn “trung bình chờ 8 phút là quá lâu” chưa có căn cứ ngưỡng nếu tình huống chưa cho nhu cầu hoặc mục tiêu tương ứng.

### 2.2. Mẫu phát biểu vấn đề

```text
Trong phạm vi/bộ phiên bản/thời điểm nào:
Với điều kiện đầu vào nào:
Kỳ vọng có nguồn là gì:
Quan sát thực tế có bằng chứng là gì:
Khoảng khác biệt:
Tác động đã biết:
Điều chưa xác minh:
Câu hỏi điều tra:
```

Không đặt nguyên nhân vào phát biểu khi chưa có bằng chứng. Thay “do người dùng chưa được đào tạo nên phiếu chậm”, có thể ghi “phiếu trong nhóm X chưa có bằng chứng người nhận bắt đầu tại mốc chốt; chưa rõ nguồn việc, khả năng tiếp cận và điều kiện tiếp nhận”.

Phát biểu cần đủ hẹp để kiểm tra nhưng không che phần tác động chưa biết. “Đã xác minh một phiếu sai” khác “chỉ một phiếu sai”; câu sau cần căn cứ về toàn phạm vi.

### 2.3. Ba loại khoảng cách cần tách

1. **Khoảng hành vi:** quan sát trái yêu cầu/quy tắc, như chọn cấp trước chứng từ.
2. **Khoảng hiệu quả:** kết quả đo khác đường cơ sở hoặc mục tiêu có căn cứ.
3. **Khoảng bằng chứng:** chưa đủ nguồn/mốc/mức bao phủ để biết kết quả.

Có thể cùng xuất hiện. Nếu thiếu mốc bắt đầu, phải giải quyết khoảng bằng chứng; không tự kết luận người nhận chưa làm. Nếu đã có bằng chứng phân công sai, vẫn cần tiếp nhận khoảng hành vi dù chỉ số tổng còn chưa đủ.

### 2.4. Giảm tác động có thể diễn ra song song điều tra

Khi công việc thật đang bị ảnh hưởng, người có trách nhiệm có thể cần biện pháp giảm tác động theo cơ chế đã có. Không phải đợi tìm mọi nguyên nhân mới ghi sự cố hoặc hỗ trợ người dùng.

Tuy nhiên, biện pháp phải có quyền, phạm vi và kiểm chứng phù hợp. Bài không tự cho phép sửa dữ liệu, phân công lại, chạy lại hoàn tiền hoặc quay lại hệ cũ.

Giữ riêng:
- Điều đã làm để công việc tiếp tục.
- Điều đã biết về nguyên nhân.
- Việc sửa lâu dài còn phải kiểm chứng.
- Tác động cũ và đối tượng chưa xử lý xong.

## 3. Kiểm tra phép đo trước khi giải thích hiệu quả

### 3.1. Dữ liệu có đang trả lời đúng câu hỏi?

Cần biết:

- Đơn vị là phiếu nghiệp vụ, lần xử lý hay dòng kỹ thuật?
- Kết quả là dự kiến, hiện tại hay hành vi đầu tiên?
- Mốc thời gian là sự kiện nghiệp vụ hay lúc sao chép?
- Phạm vi/kỳ và thời gian theo dõi có tương đương?
- Phần chưa biết có bị đổi thành 0 hoặc đúng không?
- Bản sao, lần truyền hoặc phép nối có làm đếm trùng?
- Có thay định nghĩa/nguồn đúng lúc triển khai không?

Một chỉ số giảm sau đổi nguồn có thể là đổi cách đo. Một chỉ số xấu có thể phản ánh phát hiện tốt hơn. Cần giữ cả dữ kiện nguồn và phiên bản tính để điều tra.

### 3.2. Bản ghi chính xác vẫn có thể mô tả hành vi sai

| Quan sát | Phân biệt cần giữ |
|---|---|
| Tiền 0 được ghi đúng là 0 | Đầu vào không đạt nghiệp vụ, không tự là lỗi ghi dữ liệu |
| Đã giao sai cấp thật và lịch sử ghi đúng | Lỗi hành vi; không “làm sạch” lịch sử thành đúng |
| Hệ nói giao trưởng bộ phận, bằng chứng thật nói giám đốc | Xung đột dữ kiện cần xác minh |
| Không thấy mốc bắt đầu | Chưa biết sự kiện chưa xảy ra hay chưa ghi/nhận được |
| Nguồn và đích cùng sai giá trị vì sao chép | Khớp nhau chưa chứng minh đúng thực tế |

Không xóa các phiếu tiền không hợp lệ hoặc định tuyến sai chỉ để dữ liệu còn “đẹp”. Chúng có thể là bằng chứng cần để hiểu vấn đề.

### 3.3. So sánh kết quả không tự xác định nguyên nhân

Trước/sau có thể khác vì:

- Mùa vụ hoặc cơ cấu giao dịch.
- Nhóm được chọn triển khai vốn khác nhóm còn lại.
- Nguồn lực, khả năng tiếp nhận hoặc phụ thuộc đổi.
- Có nhiều thay đổi cùng lúc.
- Phần chưa hoàn tất/chưa xác minh khác nhau.
- Hệ thống thực sự tạo ra kết quả khác.

Cần ghi các giải thích này thành câu hỏi kiểm tra, không gọi tất cả đã có trong bối cảnh. Nếu mục tiêu cần ước lượng tác động của giải pháp, phải có thiết kế đánh giá phù hợp; phân tích một ca lỗi chỉ chứng minh cơ chế của ca đó trong phạm vi đủ căn cứ.

### 3.4. Chưa có mục tiêu không ngăn việc điều tra, nhưng giới hạn kết luận

Có thể nói:
- “Hành vi này trái nguồn.”
- “Số quan sát khác đường cơ sở trong tập đã nêu.”
- “Chưa đủ bằng chứng cho nhóm này.”
- “Chưa có mục tiêu định lượng để đánh giá mức đạt toàn bộ.”

Không tự nói “SLA đã vi phạm”, “giải pháp không tạo giá trị” hoặc “phải thay nhà cung cấp” khi chưa có căn cứ tương ứng.

## 4. Lần theo chuỗi tạo giá trị và tìm điểm đứt

### 4.1. Một giải pháp tạo kết quả qua nhiều mắt xích

```text
Nhu cầu và kết quả kỳ vọng
          |
          v
Giả thuyết thiết kế / cách thay đổi sẽ giúp
          |
          v
Phần giải pháp thực sự được triển khai
          |
          v
Dữ liệu + quyền + điểm nối + người sử dụng có thể tiếp cận
          |
          v
Công việc được thực hiện theo quy tắc
          |
          v
Tác động nghiệp vụ thực tế
          |
          v
Kết quả được đo đủ và đúng nghĩa
```

Các mũi tên là điều cần kiểm chứng. Có tính năng không tự có sử dụng phù hợp; có sử dụng không tự có tác động đúng; tác động đúng trong một mẫu chưa tự tạo giá trị toàn phạm vi.

Nếu thiết kế giả định người nhận thấy việc sớm hơn để bắt đầu sớm, cần chứng minh việc có thật sự tới đúng nơi, người nhận có quyền/khả năng tiếp cận và tín hiệu đủ sớm. Không chỉ đếm số thông báo đã phát.

### 4.2. Các nhóm điều tra theo mắt xích

| Nhóm | Câu hỏi |
|---|---|
| Kỳ vọng/giả thuyết | Có hiểu đúng nhu cầu; mục tiêu có căn cứ; cơ chế dự kiến có hợp lý? |
| Thực hiện giải pháp | Có đúng logic, phiên bản, cấu hình và phạm vi đã dự kiến? |
| Chuyển đổi/tiếp cận | Dữ liệu, quyền, hướng dẫn và điểm tiếp nhận có sẵn cho nhóm đích? |
| Quy trình/trách nhiệm | Công việc có chủ xử lý, điểm giao nhận và ngoại lệ rõ? |
| Tích hợp/dữ liệu | Có bỏ điều kiện, đổi nghĩa, trùng hoặc thiếu giữa các bước? |
| Bối cảnh/năng lực | Tải, nguồn lực và phụ thuộc thực tế có hỗ trợ cơ chế? |
| Đo lường | Nguồn, mẫu số và mốc có phản ánh đúng kết quả? |

Đây là cách tạo danh sách kiểm tra, không phải kết luận nguyên nhân hoặc bộ nhóm bắt buộc. Có thể nhiều nhánh kết hợp.

### 4.3. Hạn chế giải pháp hay môi trường phụ thuộc vào phạm vi

Một cấu hình ánh xạ sai có thể thuộc phần giải pháp đang triển khai. Thiếu trách nhiệm tiếp nhận ở một đơn vị có thể thuộc mô hình vận hành rộng hơn. Nhưng phải xem ranh giới đã được giao, thay vì tự gán “kỹ thuật” là bên trong và “con người” là bên ngoài.

Phân loại giúp tìm người tiếp nhận và hành động, không dùng để đẩy việc ra khỏi trách nhiệm. Nếu kết quả cần cả hai bên, phải có điều phối và căn cứ cho mỗi phần.

### 4.4. Triển khai sai khác thiết kế không tạo đủ hiệu quả

Hai trường hợp giả lập:

- Thiết kế có kiểm tra chứng từ trước chọn cấp, nhưng một đường API triển khai bỏ qua bước đó.
- Thiết kế đã được thực hiện đúng, nhưng giả thuyết “thông báo thêm sẽ làm bắt đầu sớm” không hiệu quả trong điều kiện người nhận đã quá tải.

Trường hợp đầu hướng tới xác minh phần thực hiện so với nguồn. Trường hợp sau cần kiểm tra giả thuyết giá trị và bối cảnh. Không mặc định mọi khoảng kết quả đều giải quyết được bằng sửa code, hoặc mọi vấn đề tiếp cận đều do người dùng.

## 5. Từ nghi ngờ tới giả thuyết có thể kiểm tra

### 5.1. Giả thuyết phải có cơ chế và dự đoán

Thay “do hệ thống chậm”, có thể viết:

> Giả thuyết H-Q: trong một phạm vi đã xác định, công việc chưa xuất hiện trong hàng đợi người nhận trước lúc bắt đầu; nếu đây là điểm góp phần, dữ kiện quyền/hiển thị của các phiếu chờ sẽ có khác biệt phù hợp so với trường hợp tương đương.

Thay “do người dùng”, có thể hỏi liệu họ có biết, có quyền, có thấy đúng việc và có khả năng thực hiện trong bối cảnh không. Cần dữ kiện cho từng câu hỏi.

Một giả thuyết tốt nêu:
- Phạm vi nó giải thích.
- Cơ chế nối yếu tố với kết quả.
- Quan sát dự kiến nếu nó đúng.
- Quan sát có thể làm nó yếu hoặc không đúng.
- Nguồn/cách kiểm tra khả thi.
- Các giải thích thay thế còn tồn tại.

Không cần biến mọi câu hỏi thành kiểm định thống kê. Mục tiêu là phân biệt điều có thể bị phản bác với lời giải thích luôn đúng trong mọi tình huống.

### 5.2. Lập ma trận giả thuyết

| Mã | Giải thích cần kiểm tra | Nếu đúng, nên thấy gì? | Bằng chứng làm yếu | Nguồn/việc kiểm tra |
|---|---|---|---|---|
| H-R | Quy tắc ranh giới được thực hiện sai | Với cùng đầu vào đúng ngưỡng, đầu ra chọn cấp trái nguồn | Đầu ra chọn đúng nhưng bước sau giao sai | Dữ kiện đầu, bản/cấu hình, đầu ra thực tế từng bước |
| H-M | Ánh xạ đầu ra sang cấp giao sai | Kết quả chọn đúng nhưng ánh xạ/đích giao không đúng | Ánh xạ đúng và giao đúng ở ca tương đương | Cấu hình, dấu vết phân công và tái hiện phù hợp |
| H-P | Một đường gọi bỏ tiền đề chứng từ | Tiền hợp lệ thiếu chứng từ vẫn tới chọn cấp trên đường đó | Đường đó có bằng chứng trả bổ sung trước chọn cấp | Quy trình, điểm gọi, dữ kiện và quan sát |
| H-D | Báo cáo lấy cấp hiện tại thay cấp đầu | Dữ liệu nguồn lịch sử khác kết quả báo cáo sau chuyển lại | Báo cáo giữ đúng cấp đầu có căn cứ | Lineage và đối soát từng phiếu |
| H-Q | Công việc khó tiếp cận trong hàng đợi | Có bằng chứng quyền/hiển thị không phù hợp trước bắt đầu | Công việc hiển thị đúng, nhưng chờ vẫn tồn vì yếu tố khác | Nguồn quyền/hiển thị và thời điểm quan sát |

Bảng là danh sách giả thuyết minh họa, chưa kết luận hệ thật có các thành phần đó. Nếu kiến trúc khác, sửa giả thuyết theo dữ kiện, không ép mọi vấn đề vào bảng.

### 5.3. “Không tìm thấy” chỉ có nghĩa khi nguồn đủ khả năng thấy

Không thấy thông báo chưa chứng minh chưa gửi; log có thể chưa bao phủ. Không thấy phân công chưa chứng minh chưa phân công. Muốn dùng sự vắng mặt làm bằng chứng, cần biết nguồn ghi gì, có đủ phạm vi/thời gian và có lỗi tiếp nhận nào không.

Ngược lại, một log “thành công” có thể chỉ chứng minh một bước kỹ thuật. Cần xác nhận nó tương ứng tác động nghiệp vụ nào. Không lấy trạng thái hàng đợi kỹ thuật làm bằng chứng người nhận đã bắt đầu.

### 5.4. Thu bằng chứng từ nhiều góc nhưng cùng đối tượng

Có thể kết hợp:
- Hồ sơ đầu vào và nguồn quy tắc.
- Quan sát người dùng làm việc.
- Lịch sử/sự kiện và cấu hình.
- Luồng dữ liệu giữa các hệ.
- Kết quả tái hiện có điều kiện kiểm soát.
- Phản hồi định tính từ người có vai trò khác nhau.

Các nguồn cần nối về cùng phiếu, phiên bản, đường sử dụng và quy ước thời gian. Nhiều người lặp lại cùng một suy đoán không trở thành nhiều bằng chứng độc lập.

Nếu phỏng vấn người thực hiện, hỏi điều họ thấy/làm và căn cứ, không hỏi theo hướng buộc đồng ý một nguyên nhân đã chọn.

### 5.5. Tái hiện có kiểm soát giúp xác định cơ chế trong phạm vi

Một cách kiểm tra là giữ các điều kiện liên quan tương đương, thay đúng một yếu tố nghi vấn có thể kiểm soát và quan sát kết quả. Ví dụ ánh xạ đúng/sai với cùng đầu vào, bản và đường gọi.

Nhưng cần lưu ý:
- Việc kiểm tra trong môi trường phù hợp cần được thiết kế và cho phép theo cơ chế thực tế.
- Không tự thao tác giao dịch thật để tạo lỗi.
- Nếu nhiều yếu tố cùng đổi, khó nói yếu tố nào tạo khác biệt.
- Một ca tái hiện chứng minh cơ chế của ca/phạm vi đó, chưa ước lượng tỷ lệ toàn hệ.
- Không tái hiện khi điều kiện khác chưa bác bỏ được giả thuyết ở điều kiện gốc.

Bài chỉ dùng kết quả mô phỏng để luyện lập luận, không chạy kiểm tra phần mềm thật.

### 5.6. Giữ mức kết luận bằng lời cụ thể

| Mức hiểu biết | Cách diễn đạt |
|---|---|
| Chưa kiểm tra | “Giả thuyết cần xác minh” |
| Có quan sát phù hợp nhưng còn nhiều giải thích | “Bằng chứng hiện có phù hợp, chưa phân biệt được các khả năng” |
| Có cơ chế và kiểm tra tương phản phù hợp | “Được ủng hộ trong ca/đường/bộ đã kiểm tra” |
| Có bằng chứng trái dự đoán trong phạm vi tương đương | “Không được ủng hộ hoặc bị phản bác trong phạm vi này” |
| Nguồn không đủ để kiểm tra | “Chưa thể kết luận; cần nguồn/điều kiện bổ sung” |

Không cần tự chấm “tin cậy 80%” nếu không có cơ sở ước lượng. Một kết luận nên chỉ rõ bằng chứng nào, phạm vi nào và điều chưa biết.

Không mở rộng câu “ánh xạ gây giao sai AP-20 trong mô phỏng” thành “mọi phiếu chậm do ánh xạ”. Hai câu hỏi khác nhau.

## 6. Dùng công cụ để tổ chức điều tra

### 6.1. Sơ đồ xương cá là bản đồ khả năng

IHI mô tả sơ đồ nhân quả/xương cá để khám phá và trình bày các nguyên nhân **có thể** tạo một biểu hiện; cũng có thể nhóm theo các bước quy trình. Bài dùng nó để tạo câu hỏi, không coi một nhánh đã vẽ là nguyên nhân đã xác nhận. [IHI — Cause and Effect Diagram](https://www.ihi.org/library/tools/cause-and-effect-diagram).

Ví dụ biểu diễn bằng bảng thay hình:

| Nhánh giả thuyết | Những điều cần kiểm tra |
|---|---|
| Nhu cầu/kỳ vọng | Mục tiêu, phạm vi, giả định giá trị và mốc đánh giá |
| Quy tắc/quy trình | Tiền đề, ranh giới, ngoại lệ và trách nhiệm giao nhận |
| Phần thực hiện | Phiên bản, cấu hình, mã ánh xạ, điểm gọi dùng chung |
| Dữ liệu/đo | Lịch sử đầu, khóa nối, mốc và mức bao phủ |
| Tiếp cận/năng lực | Quyền, hàng đợi, hướng dẫn, khả năng tiếp nhận |
| Phụ thuộc/bối cảnh | Tải, thay đổi đồng thời, nguồn gửi/nhận và hỗ trợ |

Không bắt buộc dùng đúng sáu nhánh hay phải có một nhánh “con người”. Chọn nhóm phù hợp vấn đề để tránh ép nguyên nhân.

Sau thảo luận, chuyển các ý quan trọng sang ma trận giả thuyết có bằng chứng và việc kiểm tra. Không dùng số phiếu bầu của nhóm để gọi một nhánh là nguyên nhân gốc.

### 6.2. Hỏi “vì sao” phải dừng ở chỗ thiếu bằng chứng

**Chuỗi giả lập**, câu trả lời nào cũng cần nguồn:

| Câu hỏi | Câu trả lời có thể kiểm tra | Trạng thái |
|---|---|---|
| Vì sao AP-20 ở trưởng bộ phận? | Bước phân công đã giao cấp đó | Quan sát nếu có bằng chứng phân công |
| Vì sao giao cấp đó dù kết quả chọn là giám đốc? | Ánh xạ trong bộ cấu hình đang xét đưa mã giám đốc tới trưởng bộ phận | Cần kiểm tra cấu hình và đường áp dụng |
| Vì sao cấu hình sai tồn tại? | Chưa biết | Không tự điền “thiếu kiểm thử” |
| Kiểm soát nào đã/đáng ra có? | Cần đọc căn cứ, kiểm tra phạm vi và bằng chứng thực tế | Một câu hỏi điều tra khác |

Không cần đủ đúng năm lần rồi gọi xong. Có thể nhiều nhánh; một câu trả lời chưa có chứng cứ phải giữ là giả thuyết, không dùng nó làm nền chắc chắn cho câu sau.

IHI lưu ý hỏi “vì sao” giúp đi qua biểu hiện và một vấn đề có thể có nhiều nguyên nhân. Bài áp dụng bằng cách giữ nguồn cho từng bước và mở lại chuỗi khi có dữ kiện khác. [IHI — 5 Whys: Finding the Root Cause](https://www.ihi.org/library/tools/5-whys-finding-root-cause).

“Do bất cẩn” hoặc “do thiếu ý thức” chưa mô tả cơ chế có thể cải thiện. Cần biết thông tin, quyền, giao diện, hướng dẫn, kiểm soát và bối cảnh người thực hiện đã có.

### 6.3. Nguyên nhân trực tiếp, điều kiện góp phần và khoảng kiểm soát

Ví dụ khi đã có bằng chứng:

- **Cơ chế trực tiếp:** ánh xạ cấp đúng thành nơi giao sai.
- **Điều kiện góp phần:** cấu hình đó được dùng trên đường có giao dịch trong phạm vi.
- **Khoảng kiểm soát:** ca kiểm tra điểm nối không được bao phủ hoặc không phát hiện, nếu có chứng cứ.
- **Nguyên nhân việc kiểm soát thiếu:** vẫn cần điều tra, không suy tự động.

Có thể xử lý cơ chế trực tiếp để giảm tác động trong khi tiếp tục tìm cách ngăn lặp lại. Không cần tuyên bố đã tìm “nguyên nhân cuối cùng” trước mọi hành động, nhưng phải ghi phạm vi điều đã biết.

Không mặc định có một nguyên nhân duy nhất sâu nhất cho toàn giải pháp. Sự kết hợp giữa nhiều yếu tố có thể cần nhiều hành động.

### 6.4. Phân tích tần suất/Pareto chỉ có ích khi nhãn đáng tin

Có thể nhóm phát hiện để thấy phần nào xuất hiện nhiều hoặc gây tác động lớn. Cần giữ:
- Đơn vị là sự cố, phiếu, lần truyền hay tác động.
- Một sự cố có nhiều báo cáo có bị đếm nhiều lần không.
- Nhãn là triệu chứng hay nguyên nhân đã được kiểm tra.
- Tác động, phạm vi và mức thiếu dữ kiện.

Đếm nhiều nhãn “định tuyến” không chứng minh một nguyên nhân chiếm đa số. Nếu nhãn chỉ mô tả biểu hiện, gọi đúng là phân bố biểu hiện. Không biến nguyên tắc 80/20 thành tỷ lệ bắt buộc của mọi tập.

Một trường hợp hiếm có tác động lớn vẫn có thể cần ưu tiên. Tần suất không tự thay đánh giá rủi ro và quyền quyết định.

### 6.5. Sơ đồ nguyên nhân cần phân biệt mũi tên đã biết và giả định

Có thể đánh dấu:

```text
Đầu ra chọn cấp giám đốc
          |
          | [cơ chế mô phỏng đã được kiểm tra]
          v
Ánh xạ cấu hình đưa tới trưởng bộ phận
          |
          v
Giao đầu sai cấp trong ca
          |
          | [có thể góp phần, cần dữ liệu]
          v
Chuyển lại / chờ tới đúng cấp / việc sửa thêm
```

Cơ chế trên chưa chứng minh chờ người nhận đầu cao hơn, vì người nhận sai có thể bắt đầu rất nhanh. Chọn đúng chỉ số kết quả trước khi vẽ quan hệ.

## 7. Ví dụ chính: cùng một luồng, nhiều khoảng khác nhau

### 7.1. Căn cứ nghiệp vụ

Dữ kiện được cung cấp:

1. **Kiểm tra tiền phải là số nguyên dương trước tiên.**
2. Tiền hợp lệ nhưng thiếu chứng từ: **trả bổ sung trước chọn cấp duyệt**.
3. Tiền hợp lệ và đủ chứng từ:
   - Dưới **20.000.000 VND**: trưởng bộ phận.
   - Từ **20.000.000 VND**, gồm bằng ngưỡng: giám đốc.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Không có danh mục chứng từ, ánh xạ cá nhân, SLA hoặc mục tiêu số thật. Các nhãn “đủ/thiếu” ở ví dụ được giả định đã có căn cứ, không tự tạo danh mục cần nộp.

### 7.2. Giả định để phân tích cơ chế

Bài bổ sung mô hình **giả lập**, không khẳng định kiến trúc thật:

- Luồng L-UI tiếp nhận phiếu, gọi phần chọn cấp, rồi chuyển đầu ra tới bước phân công qua một cấu hình ánh xạ.
- Luồng L-API là một đường tiếp nhận khác.
- Hai đường và cấu hình có thể được nhận diện theo bộ phiên bản trong mô phỏng.
- Việc kiểm tra ở dưới là kết quả viết sẵn để luyện lập luận, không phải thao tác đã thực hiện.

Cần xác minh mô hình thực tế trước khi áp dụng bất kỳ kết luận nào cho hệ thống thật.

### 7.3. Quan sát ban đầu chưa nói được nguyên nhân

| Mã quan sát | Dữ kiện giả lập | Kỳ vọng nguồn | Chưa biết |
|---|---|---|---|
| O-20 | AP-20, tiền 20.000.000 VND, đủ chứng từ, giao đầu trưởng bộ phận đã xác minh | Giám đốc | Sai ở chọn cấp, ánh xạ, dữ liệu hay bước khác? |
| O-DOC | AP-DOC, tiền hợp lệ 25.000.000 VND, thiếu chứng từ, đường L-API vẫn chọn giám đốc | Trả bổ sung trước chọn cấp | Đường gọi bỏ tiền đề hay trạng thái chứng từ bị đổi nghĩa? |
| O-WAIT | AP-W, phiếu đủ điều kiện có phân công nhưng chưa thấy mốc bắt đầu | Cần dữ kiện để phân loại chờ | Chưa bắt đầu thật, chưa ghi hay chưa nhận được mốc? |

Không gom cả ba thành “lỗi bộ chọn cấp” hoặc “người dùng xử lý chậm”. O-20 là phân công thật sai; O-DOC là vi phạm thứ tự; O-WAIT còn thiếu bằng chứng phân loại.

### 7.4. Bằng chứng giả lập bổ sung cho AP-20

**Toàn bộ E20 là dữ kiện mô phỏng để học:**

| Bằng chứng | Nội dung |
|---|---|
| E20-1 | Hồ sơ/phiên bản đầu vào tại lúc giao xác nhận tiền nguyên dương đúng 20.000.000 VND và đủ chứng từ |
| E20-2 | Trên đường L-UI, đúng bộ đang xét, phần chọn cấp trả mã giám đốc |
| E20-3 | Cấu hình thực sự áp dụng cho bước phân công ánh xạ mã đó sang cấp trưởng bộ phận; bằng chứng phân công phù hợp ánh xạ này |
| E20-4 | Trong kiểm tra tương phản giả lập giữ đầu vào/bộ/đường tương đương và thay đúng ánh xạ sang giám đốc, kết quả phân công chuyển sang giám đốc |
| E20-5 | Các ca mẫu dưới ngưỡng và trên ngưỡng được kiểm tra theo phạm vi giả lập để xem nhánh liên quan; chưa có kết quả cho mọi cấu hình khác |

Có thể kết luận:

- Sai cấp thật của AP-20 đã được xác minh trong dữ kiện.
- H-R “phần chọn cấp cho trưởng bộ phận tại ngưỡng trên đường này” **không được ủng hộ** bởi E20-2.
- H-M “ánh xạ gây giao sai ở bước sau” được cơ chế và kiểm tra tương phản **ủng hộ trong ca/bộ/đường đã xét**.
- Chưa biết vì sao ánh xạ sai được tạo, được phê duyệt hoặc không bị phát hiện; không tự điền câu trả lời.
- Chưa kết luận mọi đường API hay mọi phiếu chậm đều chịu cùng cơ chế.

Đầu ra chọn đúng không làm phân công sai trở thành đúng. Ngược lại, có bằng chứng ánh xạ không được dùng để phủ nhận khả năng một đường khác còn lỗi logic ranh giới.

### 7.5. Bằng chứng giả lập bổ sung cho AP-DOC

**Toàn bộ EDOC là dữ kiện mô phỏng riêng:**

| Bằng chứng | Nội dung |
|---|---|
| EDOC-1 | Đầu vào tại L-API có tiền nguyên dương 25.000.000 VND, đã xác minh thiếu chứng từ |
| EDOC-2 | Theo luồng và dấu vết trong mô phỏng, đường này gọi phần chọn cấp mà không thực hiện nhánh trả bổ sung trước đó |
| EDOC-3 | Phần chọn cấp trả giám đốc khi được gọi với tiền từ 20 triệu; riêng đầu ra này không kiểm chứng tiền đề chứng từ |
| EDOC-4 | Trong kiểm tra tương phản giả lập, đưa đúng điều kiện tiền/chứng từ trước chọn cấp làm ca thiếu chứng từ trả bổ sung và không tới chọn cấp |
| EDOC-5 | Mẫu tiền 0 và tiền không nguyên được giữ để kiểm tra thứ tự tiền trước; chưa có dữ liệu cho mọi đường sử dụng |

Kết luận có căn cứ trong mô hình:

- Vấn đề AP-DOC nằm ở đường đi tới quyết định khi chưa đủ tiền đề.
- Không giải quyết bằng đổi điều kiện giám đốc từ “từ 20 triệu” sang một ngưỡng khác.
- Bằng chứng ủng hộ H-P trong đường L-API đã xét.
- Cần xem các đường sử dụng liên quan theo phân tích tác động; chưa khẳng định kiến trúc nào ngoài giả định.
- Chưa có căn cứ quy lỗi cá nhân hoặc nguyên nhân quản trị sâu.

Hai cơ chế AP-20 và AP-DOC có thể cùng tồn tại. Sửa ánh xạ không tự bảo vệ tiền đề, và thêm kiểm tra chứng từ không tự sửa ánh xạ.

### 7.6. O-WAIT cần bổ sung bằng chứng trước nguyên nhân

Chưa thấy mốc bắt đầu có thể do:
- Người nhận thật chưa bắt đầu tại chốt.
- Có bắt đầu nhưng nguồn không ghi theo định nghĩa.
- Nguồn đã ghi nhưng báo cáo chưa nhận đủ.
- Không nối được đúng người nhận đầu/phiếu.
- Người xem đang dùng mốc hoặc nguồn khác.

Cần nguồn phân công, cách ghi bắt đầu, mức bao phủ và xác nhận trạng thái phù hợp. Chỉ khi đã biết chưa bắt đầu mới điều tra các yếu tố như tiếp cận công việc, khả năng tiếp nhận hoặc phụ thuộc ở phạm vi đó.

Không dùng sự thiếu mốc để khẳng định người dùng bỏ việc. Không gán 0 để báo có chờ thấp. Không tự đổi sang mốc mở màn hình nếu định nghĩa bắt đầu chưa có căn cứ đó.

### 7.7. Tách nguyên nhân của ca và nguyên nhân của chỉ số

E20 có thể giải thích sai cấp của một ca, nhưng chưa cho biết có bao nhiêu phiếu toàn phạm vi bị ánh xạ sai. Muốn giải thích tỷ lệ sai cần:
- Tập đối tượng/đường/cấu hình chịu ảnh hưởng.
- Dữ kiện đầu và cấp giao đầu.
- Mức xác minh và phần chưa biết.
- Các cơ chế khác cùng tạo sai.
- Quan hệ thời gian với thay đổi nếu đánh giá nguyên nhân xuất hiện.

Tương tự, biết một phiếu được chuyển lại chưa cho biết phần chờ toàn quy trình do chuyển sai bao nhiêu. Cần đúng phép đo, nguồn và thiết kế phân tích.

## 8. Định lượng vấn đề mà không làm mất lịch sử

### 8.1. Định nghĩa dùng trong bài

**Sai cấp lần đầu:**

- Mẫu số: phiếu tiền nguyên dương, đã xác nhận đủ chứng từ và có cấp giao đầu thực tế đã xác minh.
- Tử số: phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo nguồn.
- Giữ lỗi đầu sau khi chuyển đúng.
- Phiếu thiếu chứng từ hoặc tiền không hợp lệ mà vẫn định tuyến báo riêng.
- Báo mức xác minh cấp đầu; mẫu số 0 không tự là 0% sai.

**Chờ hoàn tất:**

```text
Người nhận đầu bắt đầu xử lý − Phân công lần đầu
```

Phạm vi ví dụ là phiếu đã xác nhận đủ điều kiện tiền/chứng từ:
- Có hai mốc phù hợp: khoảng chờ hoàn tất.
- Xác nhận chưa bắt đầu tại chốt: tuổi chờ mở riêng.
- Chưa biết: chưa xác định, không phải 0 hay tự là mở.

Mốc “đúng cấp bắt đầu sau chuyển lại” cần phép đo riêng nếu dùng. Không thay định nghĩa để làm một cơ chế trông quan trọng hoặc không quan trọng hơn.

### 8.2. Tập dữ liệu giả lập độc lập

Bảng này **không phải tập các ca E20/EDOC đã kiểm tra** và không cho biết nguyên nhân từng phiếu. Cùng ngày/cùng quy ước, mốc chốt **10:00**; mỗi dòng là một phiếu nghiệp vụ duy nhất.

| Phiếu | Tiền VND | Chứng từ | Cấp giao đầu | Giao đầu | Bằng chứng bắt đầu người nhận đầu |
|---|---:|---|---|---|---|
| M01 | 19.999.999 | Đủ | Trưởng bộ phận, đã xác minh | 09:00 | 09:06 |
| M02 | 20.000.000 | Đủ | Trưởng bộ phận, đã xác minh | 09:10 | 09:14 |
| M03 | 30.000.000 | Đủ | Giám đốc, đã xác minh | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| M04 | 5.000.000 | Đủ | Trưởng bộ phận, đã xác minh | 09:30 | Chưa xác minh bắt đầu |
| M05 | 25.000.000 | Thiếu | Giám đốc, đã xác minh | 09:15 | 09:18 |
| M06 | 0 | Đủ | Trưởng bộ phận, đã xác minh | 09:05 | 09:09 |
| M07 | 18.000.000 | Đủ | Chưa xác minh | Chưa xác minh | Chưa xác minh |

Kết quả:

- Đủ điều kiện nghiệp vụ: M01–M04/M07 → **5 phiếu**.
- Cấp đầu xác minh: M01–M04 → **4/5**, bằng **80%**.
- M02 sai → **1/4 = 25%** trên phần đủ bằng chứng; M07 chưa biết không tự coi đúng.
- Chờ hoàn tất M01 **6 phút**, M02 **4 phút** → trung bình **5 phút trên 2 phiếu**.
- M03 tuổi mở **40 phút**.
- M04/M07 chưa đủ dữ kiện chờ.
- M05 vi phạm chứng từ, M06 vi phạm tiền, báo riêng.

Không nói “25% do ánh xạ” chỉ vì cơ chế E20 tồn tại trong ví dụ khác. Phải nối và kiểm chứng nguyên nhân của chính tập cần phân tích.

Không có mục tiêu/SLA hoặc đường cơ sở thật, nên bảng chưa chứng minh mức chờ 5 phút là đủ tốt hoặc tỷ lệ 25% là mức chấp nhận được. Vi phạm đã biết vẫn cần được ghi nhận.

### 8.3. Một phiếu sai cấp có thể có chờ người nhận đầu ngắn

Giả định riêng cho M02:
- Giao đầu **09:10**.
- Người nhận đầu sai cấp bắt đầu **09:14**.
- Giao lại đúng **09:20**.
- Người đúng cấp bắt đầu **09:27**.

Ba khoảng:
- Tới người nhận đầu bắt đầu: **4 phút**.
- Từ giao đầu tới đúng cấp bắt đầu: **17 phút**.
- Từ giao lại tới đúng cấp bắt đầu: **7 phút**.

Nếu vấn đề đang điều tra là thời gian tới đúng cấp, chỉ số 4 phút không bao phủ hậu quả đó. Cần thiết kế thêm phép đo 17 hoặc 7 theo câu hỏi, không đổi ngầm tên chỉ số chờ.

Cấp sai có thể làm tăng việc chuyển lại mà không làm chỉ số chờ người nhận đầu xấu. Vì vậy, điều tra một KPI cần đọc cùng chất lượng và tác dụng phụ, không ép mọi hậu quả vào một con số.

### 8.4. Không biến tương quan thành nhãn nguyên nhân

Nếu các phiếu chờ lâu có nhiều lần bổ sung chứng từ, cần biết:
- Thiếu chứng từ có trước và thực sự ngăn bước nào?
- Cách chọn tập có ưu tiên các phiếu đã có vấn đề không?
- Phiếu phức tạp hơn có cùng tạo cả bổ sung và chờ không?
- Biện pháp mới có làm ghi nhận bổ sung đầy đủ hơn không?
- Phép đo chờ đang bắt đầu sau hay trước bổ sung?

Nhiều lần bổ sung có thể là kết quả của một vấn đề hoặc đặc điểm công việc, chưa tự là nguyên nhân đơn lẻ. Không đặt mục tiêu giảm bổ sung bằng cách bỏ kiểm tra chứng từ.

## 9. Từ kết luận nguyên nhân tới hành động phù hợp

### 9.1. Mỗi hành động phải nối được với điều đã biết

| Cơ chế/giới hạn | Hành động cần xem xét theo phạm vi | Cách biết có ích |
|---|---|---|
| Ánh xạ sai được kiểm chứng | Hiệu chỉnh cấu hình theo căn cứ và quyền thực tế | Ca gốc và đường liên quan giao đúng, nhánh khác không bị ảnh hưởng |
| Bỏ tiền đề trên đường gọi | Giữ thứ tự kiểm tra ở điểm nối phù hợp thiết kế | Tiền không hợp lệ dừng trước; thiếu chứng từ trả bổ sung; đủ điều kiện chọn đúng |
| Thiếu bằng chứng bắt đầu | Làm rõ nguồn/ghi nhận/đồng bộ | Phân loại được mở, hoàn tất hoặc chưa biết có căn cứ |
| Giả thuyết tiếp cận việc chưa đủ | Quan sát quyền, hiển thị và khả năng tiếp nhận | Có bằng chứng phân biệt các giải thích trước khi đổi thiết kế |
| Mục tiêu chưa có | Xác nhận nhu cầu, phạm vi và cách đánh giá | Không còn gắn nhãn đạt/thất bại từ ngưỡng tự chọn |

Bảng là lựa chọn để kiến nghị, không là lệnh sửa hệ thật. Cần người nhận, quyền quyết định và phương án kiểm chứng.

### 9.2. Giảm tác động, sửa cơ chế và ngăn lặp lại khác nhau

Với AP-20:

- Chuyển phiếu đúng cấp theo cơ chế được phép có thể giảm tác động của phiếu.
- Sửa ánh xạ có thể xử lý cơ chế trực tiếp trong phạm vi.
- Kiểm tra các cấu hình/đường dùng liên quan bảo vệ phần khác.
- Cải thiện quản lý hoặc kiểm chứng cấu hình nhằm ngăn lặp lại, nếu khoảng kiểm soát đó được xác minh.
- Đối soát các phiếu đã chịu ảnh hưởng là một công việc lịch sử riêng.

Không gọi một phiếu đã tiếp tục là lỗi toàn phạm vi đã được sửa. Không gọi cập nhật tài liệu là đủ nếu vấn đề nằm ở cấu hình thật.

### 9.3. Thiết kế kiểm chứng sau hành động

Trước khi làm, nêu:
1. Giả thuyết/cơ chế đang xử lý.
2. Phần thay đổi và phần giữ tương đương.
3. Ca xác nhận và hồi quy theo tác động.
4. Dữ liệu/tập quan sát để xem kết quả vận hành.
5. Tác dụng phụ phải theo dõi.
6. Phần chưa biết và điều kiện đánh giá lại.

Sau hành động, phân biệt:
- Đã thực hiện thay đổi.
- Ca kiểm chứng đạt trong phạm vi.
- Dữ liệu vận hành có diễn biến phù hợp.
- Nguyên nhân góp phần được củng cố tới đâu.
- Phần giá trị còn chưa đo/giải thích.

Một thử tương phản thành công giúp cơ chế có căn cứ hơn, nhưng dữ liệu thực tế vẫn có thể chịu nhiều yếu tố. Nếu nhiều hành động cùng làm, không tự gán kết quả cho một hành động riêng.

### 9.4. Theo dõi tác dụng phụ của cách sửa

Ví dụ:
- Sửa ánh xạ giám đốc không làm nhánh trưởng bộ phận dưới ngưỡng bị giao sai.
- Chặn thiếu chứng từ không bỏ kiểm tra số nguyên dương trước.
- Khử trùng không gộp yêu cầu mới hợp lệ.
- Tăng khả năng bắt đầu không làm người dùng mở việc hình thức để mốc đẹp.
- Bổ sung đo lường không tăng thao tác mà không có giá trị tương xứng.

Không hạ quy tắc để làm chỉ số nhanh hơn. Nếu muốn đổi quy tắc hoặc mục tiêu, đó là việc cần căn cứ, đánh giá tác động và quyết định riêng.

## 10. Hồ sơ kết luận nguyên nhân và trách nhiệm tiếp theo

### 10.1. Một kết luận cần truy được tới bằng chứng

Mẫu hồ sơ:

| Mục | Nội dung cần có |
|---|---|
| Vấn đề đã xác minh | Kỳ vọng, quan sát, đối tượng và tác động |
| Phạm vi | Bản, cấu hình, đường sử dụng, thời điểm và nhóm đã kiểm tra |
| Giả thuyết | Cơ chế dự kiến và các giải thích khác |
| Bằng chứng | Nguồn, điều kiện, kết quả; phần ủng hộ và phần trái dự đoán |
| Kết luận | Điều đã biết, mức kết luận và giới hạn |
| Phần chưa biết | Nguyên nhân sâu, phạm vi khác hoặc dữ kiện còn thiếu |
| Hành động | Giảm tác động, sửa cơ chế, bổ sung đo hoặc phòng ngừa |
| Trách nhiệm | Người điều phối, bên xác minh, bên thực hiện và người quyết định theo cơ chế thực tế |
| Kiểm chứng lại | Ca, dữ liệu vận hành, tác dụng phụ và điều kiện xem lại |
| Liên kết | Sự cố, lỗi, thay đổi, hồ sơ yêu cầu và phép đo liên quan |

Không chỉ ghi “nguyên nhân: cấu hình” rồi đóng. Cần biết cấu hình nào thực sự áp dụng, nó tạo hành vi thế nào và kiểm chứng được trong phạm vi nào.

### 10.2. Ví dụ đoạn kết luận cho AP-20 và AP-DOC

Đoạn sau chỉ diễn giải các bằng chứng **giả lập** ở mục 7:

> Với AP-20 trên L-UI và bộ đã xét, đầu vào đủ điều kiện và phần chọn cấp trả giám đốc, nhưng cấu hình ánh xạ đang áp dụng dẫn tới phân công trưởng bộ phận. Kiểm tra tương phản giữ các điều kiện liên quan và thay ánh xạ cho kết quả giao giám đốc, nên cơ chế ánh xạ được ủng hộ trong phạm vi này. Với AP-DOC trên L-API, bằng chứng mô phỏng cho thấy nhánh trả bổ sung bị bỏ trước chọn cấp; đây là cơ chế khác cần xử lý riêng. Chưa có căn cứ giải thích vì sao hai cấu hình/đường thực hiện đó tồn tại, chưa xác định toàn bộ phiếu chịu ảnh hưởng và chưa suy nguyên nhân của chờ từ các ca trên.

Có thể kiến nghị kiểm chứng/sửa các cơ chế trong phạm vi được xác định, cùng điều tra phần lịch sử và kiểm soát còn thiếu. Không gọi đây là kết luận hệ thống thật.

### 10.3. Người tiếp nhận phải phù hợp công việc

| Công việc | Cần người có khả năng/trách nhiệm gì? |
|---|---|
| Xác nhận mong đợi | Hiểu nguồn nghiệp vụ và quyền làm rõ yêu cầu |
| Giải thích đường thực hiện | Biết bản, cấu hình, điểm gọi và hành vi kỹ thuật |
| Đối soát dữ kiện | Biết nguồn, lịch sử, khóa và mức bao phủ |
| Xác minh công việc người dùng | Hiểu điều kiện thực tế, quyền và tác động |
| Điều phối nhiều hệ/nhóm | Giữ toàn cảnh, liên kết đầu việc và xác nhận nhận việc |
| Quyết định hành động | Có thẩm quyền theo cơ chế thực tế |
| Theo dõi sau xử lý | Giữ phép đo, bằng chứng xác nhận và việc còn lại |

Không tự gán BA là người phê duyệt mọi thay đổi. BA có thể làm rõ cơ chế và hồ sơ, nhưng quyền sửa dữ liệu hay triển khai phải được xác định thực tế.

### 10.4. Khi nào tạm kết thúc một vòng điều tra?

Có thể kết thúc vòng hiện tại khi phạm vi câu hỏi đã có kết luận đủ cho quyết định cần hỗ trợ, hoặc khi đã nhận diện rõ giới hạn và việc cần bổ sung được tiếp nhận theo cơ chế thực tế.

Cần ghi:
- Câu hỏi nào đã trả lời.
- Hành động nào đã thực hiện và được kiểm chứng.
- Điều chưa biết còn ảnh hưởng gì.
- Việc nào còn mở, ai đã nhận.
- Dấu hiệu/bằng chứng nào làm cần mở lại.

Không cần kéo dài vô hạn để tìm một “gốc cuối cùng” trừu tượng. Cũng không kết thúc chỉ vì đã có một câu chuyện hợp lý mà chưa có bằng chứng.

### 10.5. Dữ kiện mới có thể thay đổi kết luận

Nếu đường khác không dùng ánh xạ đã xét, kết luận AP-20 không tự áp cho đường đó. Nếu phát hiện bản thực tế khác bộ được mô phỏng, phải xem lại phạm vi. Nếu nguồn cấp đầu được xác minh lại, cần ghi lý do và ảnh hưởng phép đo.

Giữ phiên bản giả thuyết/kết luận và bằng chứng. Đổi hiểu biết sau dữ kiện mới là một phần của điều tra; không viết lại hồ sơ như thể đã biết từ đầu.

## 11. Áp dụng vào các tình huống độc lập

### 11.1. Hoàn tiền: xác định ý định, lần truyền và tác động

Dữ kiện riêng:
- Đơn **900.000 đồng**.
- Hai yêu cầu hoàn nghiệp vụ riêng **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai truyền hai lần.

Kết quả nghiệp vụ cần giữ là tổng hoàn duy nhất **500.000 đồng**, còn **400.000 đồng**. Truyền lặp không tạo khoản thứ ba.

Nếu có báo cáo “hoàn sai”, trước hết hỏi:

| Quan sát | Các khả năng cần phân biệt |
|---|---|
| Có ba dòng tiếp nhận | Có thể là ba lần truyền cho hai yêu cầu, chưa chứng minh ba tác động |
| Báo cáo tổng 700.000 | Có thể đếm lần truyền, hoặc có tác động trùng thật; cần nguồn phân biệt |
| Màn hình tổng 500.000 | Có thể tính đúng trên màn hình nhưng chưa đối soát tác động ở bên khác |
| Yêu cầu mới bị bỏ | Có thể cơ chế nhận diện gộp quá rộng, chưa kết luận chỉ từ số tiền |
| Mất phản hồi | Có thể đã có tác động nhưng chưa trả/nhận phản hồi, không tự là thất bại |

Giả thuyết phải nối nhận diện yêu cầu, thứ tự xử lý và tác động có nguồn. Dữ kiện chưa cho khóa kỹ thuật, cơ chế thử lại hoặc nơi phát sinh tác động; không tự điền bằng mã vận đơn/sự kiện.

Không dùng SUM(DISTINCT số tiền) làm bằng chứng nhận diện đúng: hai yêu cầu mới có thể cùng giá trị. Trong mẫu nó có thể cho 500.000 nhưng chưa chứng minh nguyên nhân đã xử lý.

Nếu chưa biết đã hoàn thật hay chưa, không tự phát lại hoặc bù một khoản chỉ để sửa báo cáo. Đó là hành động có thể tạo tác động mới, cần quyền và cơ chế kiểm chứng thực tế.

### 11.2. Giao hàng: thiếu ở đích chưa tự là chưa xảy ra

Dữ kiện riêng: API giao hàng có thể **sai thứ tự, gửi trùng hoặc thất lạc**, đối soát theo **mã vận đơn + mã sự kiện**.

Một báo cáo trạng thái không như kỳ vọng có thể liên quan:
- Bỏ thành phần khóa và gộp hai vận đơn.
- Truyền trùng được nhận diện hoặc xử lý tác động chưa đúng.
- Một sự kiện chưa tới, chưa áp dụng hoặc chưa được ghi nhận đủ.
- Quy tắc thứ tự/trạng thái chưa rõ hoặc thực hiện khác nguồn.
- Báo cáo chỉ nhìn bản nhận sau thay vì lịch sử có nghĩa.

Đây là các giả thuyết, chưa phải kết luận. Cần nguồn, phạm vi và mốc đối soát; cùng khóa khác nội dung phải được xác minh theo cơ chế có căn cứ.

**Ví dụ đối soát giả lập độc lập:** nguồn xác nhận ba khóa (VA, E1), (VA, E2), (VB, E1). Đích có hai bản cùng nội dung của (VA, E1) và một bản (VB, E1). Phạm vi chuyển đã được xác nhận phải bao phủ cả ba khóa.

Có **2 khóa duy nhất tại đích**, thiếu **(VA, E2)**. Ba lần nhận không thay thế ba sự kiện duy nhất. Chưa có bằng chứng nguyên nhân khóa thiếu: có thể cần kiểm tra gửi, tiếp nhận, áp dụng hoặc bước biến đổi.

Chưa có nghĩa thứ tự của E1/E2 hay quy tắc trạng thái, nên chưa suy trạng thái cuối. Không tự thêm dãy trạng thái, số thứ tự, SLA hoặc chính sách phát lại.

### 11.3. Hai CRM: Fit-Gap chưa bảo đảm giá trị vận hành

Fit-Gap so sánh **hai phương án CRM**. Chưa có hồ sơ, kết quả chọn hoặc dữ liệu sử dụng thật trong đầu vào, nên không tự gán một phương án là đã triển khai hoặc kém hiệu quả.

Nếu phân tích một CRM đã được triển khai theo giả định học tập, có thể hỏi:
- Nhu cầu nào và Gap nào được kỳ vọng giải quyết?
- Phần được triển khai có đúng phạm vi đó không?
- Người dùng có quyền, dữ liệu và công việc phù hợp để dùng không?
- Chỉ số đang đo sử dụng hay kết quả công việc?
- Giả thuyết giá trị có được ủng hộ trong bối cảnh thực tế không?

“Điểm Fit-Gap cao” không tự bác bỏ một hạn chế vận hành. “Ít đăng nhập” cũng không tự chứng minh thiếu đào tạo; có thể không có công việc, thiếu quyền, chưa chuyển dữ liệu hoặc phương pháp đo chưa phù hợp. Cần kiểm tra từng giả thuyết.

### 11.4. Ba hồ sơ nhà cung cấp: vấn đề có thể nằm ở kỳ vọng sai

Bài nhà cung cấp dùng **ba hồ sơ độc lập với hai CRM**. Bên **chưa chứng minh đủ điều kiện phải bị loại trước chấm điểm** trong phạm vi đang xét.

Nếu người dùng báo “công cụ không cho chấm một hồ sơ nên không đạt tiến độ”, cần xác minh hồ sơ đó đủ điều kiện chưa. Không cho chấm có thể là hành vi đúng nguồn; kỳ vọng phải chấm cả ba mới là điều cần làm rõ.

Nếu công cụ vẫn cho chấm hồ sơ chưa đủ, đó là hành vi trái nguồn cần điều tra tại dữ liệu điều kiện, ánh xạ trạng thái, điểm sàng lọc hoặc đường bỏ qua, theo bằng chứng thực tế. Không chọn một nguyên nhân trước.

Điểm cao không bù điều kiện. Ô trống hoặc chưa có bằng chứng không tự là đủ. Nếu có cơ chế bổ sung, phải xác minh hoàn tất trước chấm theo phạm vi đã được xác nhận.

Không gộp ba hồ sơ với hai CRM để suy cùng nguyên nhân vì cùng có bảng điểm.

## 12. Những sai lầm thường gặp

| Sai lầm | Vấn đề | Cách làm phù hợp |
|---|---|---|
| Đặt nguyên nhân ngay trong tên vấn đề | Điều tra chỉ tìm chứng cứ đồng ý | Viết kỳ vọng và quan sát trước |
| Một chỉ số xấu thì chọn một thủ phạm | Có thể nhiều cơ chế/lỗi đo | Tạo giả thuyết theo chuỗi kết quả |
| Sau triển khai thì nói do triển khai | Quan hệ thời gian chưa chứng minh nguyên nhân | Giữ bối cảnh, đường tác động và bằng chứng trước/sau |
| Vẽ xương cá rồi gọi đã có nguyên nhân | Sơ đồ chỉ chứa khả năng | Chuyển thành việc kiểm tra có nguồn |
| Hỏi đúng năm lần thì coi xong | Chuỗi có thể dựa trên suy đoán | Kiểm chứng từng mắt xích, mở nhánh khi cần |
| Gọi “người dùng không hợp tác” là gốc | Chưa có cơ chế và dễ quy lỗi | Kiểm tra quyền, thông tin, công việc và điều kiện |
| Không thấy log thì nói chưa xảy ra | Nguồn có thể chưa đủ | Xác minh khả năng bao phủ và ý nghĩa nguồn |
| Sửa ca mẫu thì gọi toàn hệ đã đúng | Vượt phạm vi kiểm chứng | Ghi bản/đường/nhóm đã kiểm tra, xem tác động liên quan |
| Sửa logic tương lai thì quên dữ liệu cũ | Hậu quả lịch sử còn tồn | Đối soát đối tượng chịu ảnh hưởng và xử lý riêng |
| Chỉ số chờ tốt thì bỏ sai cấp | Tốc độ không bao phủ chất lượng | Đọc cùng quy tắc và tác dụng phụ |
| Hạ mục tiêu để đóng khoảng kết quả | Không xử lý cơ chế | Giữ phiên bản, làm rõ mục tiêu bằng quyết định riêng |
| Hiệu chỉnh báo cáo thay hành vi thật | Có thể xóa bằng chứng lỗi | Tách sửa dữ kiện, sửa cơ chế và xử lý hậu quả |

## 13. Bài tập thực hành

Các bài dùng dữ kiện giả lập, không phải việc kiểm tra đã thực hiện. Hãy làm trước khi xem mục 14.

### Bài 1. Viết vấn đề mà không cài nguyên nhân

Nhóm đưa ra ba câu:
- “Do người dùng chưa học nên phiếu chậm.”
- “Do bộ chọn cấp sai nên AP-20 giao trưởng bộ phận.”
- “Do API làm mất dữ liệu nên chưa thấy bắt đầu.”

Dữ kiện có thật trong mô hình bài tập chỉ gồm:
- AP-20 tiền nguyên dương 20.000.000 VND, chứng từ đầy đủ, có bằng chứng giao đầu trưởng bộ phận.
- Phiếu AP-W đủ điều kiện có mốc giao; chưa xác minh bắt đầu hay chưa.
- Chưa có dữ liệu đào tạo, quyền, log chọn cấp hay mức bao phủ đồng bộ.
- Quy tắc nguồn từ 20 triệu là giám đốc sau kiểm tra tiền/chứng từ.

Hãy viết lại hai phát biểu vấn đề cho AP-20/AP-W, nêu điều đã biết và ba câu hỏi cần kiểm tra. Có được gọi AP-W là đang mở chỉ vì thiếu mốc không?

### Bài 2. Đọc bằng chứng cơ chế

Dùng riêng AP-20:
- Đầu vào tại lúc giao đã xác minh đúng 20 triệu và đủ chứng từ.
- Kết quả chọn cấp trên đúng đường/bộ là giám đốc.
- Cấu hình áp dụng ánh xạ mã đó sang trưởng bộ phận.
- Bằng chứng phân công phù hợp ánh xạ.
- Kiểm tra tương phản giả lập giữ điều kiện liên quan và thay đúng ánh xạ cho kết quả giao giám đốc.

Hãy:
1. Nêu giả thuyết nào không được ủng hộ, giả thuyết nào được ủng hộ trong phạm vi.
2. Viết kết luận 3–5 câu có giới hạn.
3. Nêu hai câu hỏi nguyên nhân sâu chưa được trả lời.
4. Nêu ba nhóm kiểm chứng/hành động cần xem theo tác động.
5. Có được kết luận mọi phiếu chậm hoặc mọi đường API do cùng ánh xạ không?

### Bài 3. Hỏi “vì sao” mà không tự điền câu trả lời

Một bản xương cá có các nhánh “thiếu đào tạo”, “thiếu kiểm thử”, “tải cao”, “quy tắc sai”. Cả nhóm bỏ phiếu chọn “thiếu kiểm thử” là nguyên nhân gốc. Chưa có tài liệu phạm vi kiểm tra, dữ liệu tải hoặc nguồn đào tạo.

Hãy:
1. Nêu sơ đồ và bỏ phiếu chứng minh được gì.
2. Chọn hai nhánh, viết dự đoán nếu đúng, bằng chứng làm yếu và việc cần thu.
3. Viết một mắt xích “vì sao” với trạng thái chưa biết.
4. Giải thích vì sao “do bất cẩn” chưa là kết luận có ích.
5. Nêu cách tránh chỉ tìm bằng chứng ủng hộ.

### Bài 4. Định lượng không thay nguyên nhân

Dùng M01–M07 ở mục 8.2. Không có thêm dữ kiện nguyên nhân cho từng phiếu.

Hãy:
1. Tính tỷ lệ sai cấp đầu cùng mức xác minh.
2. Tính chờ hoàn tất, phần mở và phần chưa biết.
3. Báo M05/M06.
4. Giải thích vì sao chưa được nói “25% do ánh xạ”.
5. Dùng các mốc của M02 ở mục 8.3 để tính ba khoảng; nêu phép đo nào cho biết tới đúng cấp bắt đầu.
6. Có được đặt mục tiêu giảm bổ sung bằng cách bỏ kiểm tra chứng từ không?

### Bài 5. Bốn tình huống độc lập

**a. Hoàn tiền:** đơn 900.000 đồng, hai yêu cầu riêng 300.000 và 200.000; yêu cầu thứ hai truyền hai lần. Báo cáo tổng 700.000 nhưng chưa đối soát nguồn tác động. Hãy nêu hai giả thuyết khác nhau và bằng chứng cần phân biệt, cùng kết quả nghiệp vụ đúng.

**b. Giao hàng:** nguồn có (VA, E1), (VA, E2), (VB, E1); đích có hai bản cùng nội dung của (VA, E1) và một bản (VB, E1). Mốc bao phủ phải gồm cả ba. Hãy nêu quan sát xác minh được, nguyên nhân còn chưa biết và giới hạn trạng thái cuối.

**c. CRM:** Fit-Gap hai phương án nhưng chưa có quyết định chọn. Có người nói một CRM “chưa đạt giá trị” từ số đăng nhập. Hãy nêu ít nhất ba câu hỏi trước kết luận.

**d. Nhà cung cấp:** ba hồ sơ riêng; hồ sơ C chưa chứng minh đủ điều kiện và bị chặn chấm. Người dùng gọi lỗi. Hãy nêu cách xác minh trước quyết định sửa hoặc mở quyền.

## 14. Gợi ý tự đối chiếu

### Bài 1

Có thể viết:

> AP-20 có tiền nguyên dương đúng 20.000.000 VND, chứng từ đầy đủ và đã xác minh giao đầu trưởng bộ phận. Theo nguồn, phiếu đủ điều kiện từ 20 triệu phải giao giám đốc, nên có sai cấp đầu trong ca này. Chưa biết hành vi sai phát sinh tại chọn cấp, ánh xạ, dữ kiện hoặc bước khác; chưa xác minh phạm vi phiếu khác.

> AP-W có mốc phân công nhưng chưa có bằng chứng đủ để biết người nhận đầu đã bắt đầu hay chưa. Chưa tính được khoảng chờ hoàn tất hoặc xác nhận tuổi chờ mở theo định nghĩa. Cần kiểm tra nguồn mốc, mức bao phủ và trạng thái công việc trước khi kết luận nguyên nhân.

Các câu hỏi có thể gồm:
- AP-20 thực sự đi qua đường/bản/cấu hình nào, đầu ra chọn cấp là gì?
- Bước phân công ánh xạ đầu ra thế nào và có bằng chứng tác động nào?
- AP-W được nguồn nào ghi nhận bắt đầu, dữ liệu đã tiếp nhận/áp dụng tới đâu?
- Người nhận có quyền/khả năng tiếp cận công việc không, nếu sau đó đã xác nhận chưa bắt đầu?
- Có dữ liệu gì về giả thuyết đào tạo hoặc tải, thay vì chỉ suy đoán?

AP-W chưa tự là đang mở. Cần bằng chứng chưa bắt đầu tại mốc chốt; không có mốc trong nguồn chưa đủ bảo đảm nguồn đã thấy mọi sự kiện.

### Bài 2

H-R “phần chọn cấp trả trưởng bộ phận tại ngưỡng trong đúng đường/bộ này” không được ủng hộ vì đầu ra đã xác minh là giám đốc. H-M về ánh xạ được ủng hộ bởi cấu hình thực sự áp dụng, hành vi phân công và kiểm tra tương phản.

Kết luận mẫu:

> Với AP-20 trong đường và bộ đã xét, kết quả chọn cấp phù hợp quy tắc nhưng ánh xạ dẫn tới phân công trưởng bộ phận. Kiểm tra tương phản thay ánh xạ trong điều kiện liên quan giữ tương đương cho kết quả giám đốc, nên cơ chế ánh xạ được ủng hộ cho ca này. Chưa có căn cứ giải thích vì sao cấu hình sai tồn tại hoặc toàn bộ phiếu nào chịu ảnh hưởng. Không mở rộng kết luận sang mọi đường hoặc mọi nguyên nhân chờ.

Hai câu hỏi sâu có thể là:
- Ánh xạ được tạo/cập nhật và đưa vào sử dụng qua quá trình nào?
- Những kiểm soát/ca kiểm tra nào thực sự có, áp dụng cho cấu hình/đường này và vì sao không phát hiện nếu có bằng chứng cho khoảng đó?

Chưa có câu trả lời, nên không tự ghi “thiếu kiểm thử” hoặc “người cấu hình bất cẩn”.

Các nhóm việc cần xem:
1. Xử lý tác động AP-20 và tìm tập có thể chịu cùng cấu hình theo trách nhiệm thực tế.
2. Sửa/kiểm chứng ánh xạ, ca gốc, nhánh dưới/bằng/trên và điểm nối liên quan theo tác động.
3. Điều tra/quản lý cấu hình và cách kiểm chứng để giảm tái diễn nếu khoảng kiểm soát được xác minh.

Không suy mọi phiếu chậm do cùng nguyên nhân. Phép đo chờ người nhận đầu thậm chí có thể ngắn khi người sai cấp bắt đầu nhanh. Cần dữ liệu đúng câu hỏi.

### Bài 3

Sơ đồ cho biết các khả năng nhóm đã nêu; bỏ phiếu cho biết ý kiến/ưu tiên của người tham gia. Chúng chưa chứng minh một nhánh là nguyên nhân.

Hai ví dụ giả thuyết:

| Nhánh | Dự đoán cần kiểm tra | Bằng chứng làm yếu | Việc cần thu |
|---|---|---|---|
| Thiếu kiểm chứng điểm nối | Phạm vi kiểm tra thực sự không bao phủ ánh xạ/đường đang gây sai hoặc bằng chứng không có phần đó | Có ca tương ứng được thực hiện phù hợp và phát hiện đã được xử lý; cần xem vì sao bộ triển khai vẫn khác | Phạm vi, dữ kiện, bản/cấu hình, kết quả và quyết định liên quan |
| Quyền/tiếp cận công việc | Người nhận không tiếp cận được việc trước bắt đầu trong điều kiện cần xét | Có bằng chứng tiếp cận đúng nhưng việc chưa bắt đầu vì yếu tố khác | Quyền, hàng đợi, mốc quan sát và phản hồi có định danh |

“Thiếu kiểm thử” nếu được xác minh vẫn cần cơ chế liên quan: phần thiếu nào, nó có thể phát hiện vấn đề cụ thể không và có yếu tố nào khác? Không phải mọi lỗi đều chứng minh không có kiểm thử.

Mắt xích có thể ghi:

> Vì sao cấu hình sai còn được dùng? Chưa biết; cần kiểm tra lịch sử cấu hình, phạm vi thực hiện và cơ chế xác nhận theo thực tế.

“Bất cẩn” chưa cho biết điều kiện nào dẫn tới hành động, thông tin nào thiếu hoặc kiểm soát nào cần cải thiện. Cần phân tích hệ thống công việc và bằng chứng, không gắn nhãn tính cách.

Để tránh thiên lệch xác nhận, ghi dự đoán phản bác, kiểm tra trường hợp tương đương không có lỗi, tìm các giải thích khác và lưu kết quả trái giả thuyết. Không chỉ phỏng vấn người cùng đồng ý.

### Bài 4

Kết quả theo định nghĩa:

- Đủ điều kiện nghiệp vụ: M01–M04/M07 → **5 phiếu**.
- Cấp đầu đã xác minh: M01–M04 → **4/5 = 80%**.
- Sai cấp: M02 → **1/4 = 25%** trên phần đủ bằng chứng.
- M07 chưa biết cấp đầu → không tự coi đúng.
- Chờ hoàn tất: M01 **6 phút**, M02 **4 phút**; trung bình **5 phút trên 2 phiếu**.
- M03 đang mở **40 phút** tại 10:00.
- M04/M07 chưa đủ dữ kiện chờ.
- M05 vi phạm chứng từ, M06 vi phạm tiền, báo riêng.

Chưa được nói “25% do ánh xạ” vì tập M không có bằng chứng cơ chế từng phiếu. Nguyên nhân đã được ủng hộ ở AP-20 thuộc dữ kiện khác; cần nối và kiểm tra phạm vi thực sự trước khi quy nguyên nhân.

M02:
- Tới người nhận đầu bắt đầu: **09:14 − 09:10 = 4 phút**.
- Từ giao đầu tới đúng cấp bắt đầu: **09:27 − 09:10 = 17 phút**.
- Từ giao lại tới đúng cấp bắt đầu: **09:27 − 09:20 = 7 phút**.

Khoảng 17 phút trả lời thời gian từ giao đầu tới đúng cấp bắt đầu; khoảng 7 chỉ đo sau lần giao lại. Chỉ số chờ người nhận đầu là 4 phút. Phải giữ tên và mốc riêng.

Không giảm bổ sung bằng cách bỏ kiểm tra chứng từ. Dữ kiện nguồn yêu cầu trả bổ sung trước chọn cấp khi tiền hợp lệ nhưng thiếu; tối ưu số lần bổ sung không tự cho phép vi phạm.

### Bài 5

**a. Hoàn tiền**

Kết quả đúng: hai yêu cầu riêng, tổng duy nhất **500.000 đồng**, còn **400.000 đồng**.

Hai giả thuyết khác nhau:
- Báo cáo cộng các lần tiếp nhận nên tính 300.000 + 200.000 + 200.000 = 700.000, trong khi tác động thật có thể chỉ 500.000.
- Cơ chế xử lý đã tạo thêm tác động 200.000 thật khi nhận lần truyền lại.

Cần định danh yêu cầu/lần truyền, nguồn tác động thật, trạng thái xử lý và đường biến đổi báo cáo để phân biệt. Chưa biết thì không tự khẳng định hoặc bù giao dịch. Hai cơ chế cũng có thể cùng tồn tại; sửa báo cáo chưa tự sửa tác động thật.

Không dùng SUM(DISTINCT số tiền) làm khóa; hai yêu cầu mới có thể cùng số tiền.

**b. Giao hàng**

Quan sát: đích có **2 khóa duy nhất**, thiếu **(VA, E2)** so phạm vi phải bao phủ; (VA, E1) được nhận hai lần cùng nội dung. Không gộp (VA, E1) và (VB, E1).

Chưa biết khóa thiếu do gửi, tiếp nhận, áp dụng, biến đổi hay nguồn khác; cần bằng chứng tại từng điểm. Chưa có quy tắc thứ tự/trạng thái hoặc nghĩa mã E1/E2 nên chưa kết luận trạng thái cuối. Một sự kiện thiếu ở đích không phủ nhận việc đã có ở nguồn.

**c. CRM**

Cần hỏi ít nhất:
- Có phương án nào thật sự được chọn, triển khai và dùng trong phạm vi nào chưa?
- Giá trị kỳ vọng là công việc/kết quả nào, có mục tiêu hoặc đường cơ sở có căn cứ không?
- Đăng nhập phản ánh gì; quyền, dữ liệu, công việc và cách ghi nhận có đủ không?
- Người dùng thí điểm/cơ cấu/tải có khác không?
- Mức sử dụng có nối với kết quả công việc hay chỉ là chỉ số phụ?

Chưa có quyết định chọn và dữ liệu vận hành trong đầu vào, nên không tự đánh giá một phương án. Hai CRM thuộc bài Fit-Gap, không phải ba hồ sơ nhà cung cấp.

**d. Nhà cung cấp**

Trước hết xác minh điều kiện, hồ sơ/phiên bản và nguồn bằng chứng. C chưa chứng minh đủ nên bị loại trước chấm là phù hợp dữ kiện; không gọi lỗi hoặc mở quyền chỉ để có điểm.

Nếu có cơ chế bổ sung, phải hoàn tất xác minh trước chấm theo phạm vi thực tế. Điểm dự kiến hoặc áp lực tiến độ không bù điều kiện. Cần giữ hồ sơ sàng lọc và làm rõ kỳ vọng sai nếu người dùng cho rằng mọi hồ sơ đều phải được chấm.

## 15. Checklist trước khi phát hành kết luận nguyên nhân

- [ ] Vấn đề nêu kỳ vọng, quan sát, phạm vi và tác động mà chưa cài nguyên nhân?
- [ ] “Chưa đạt” là hành vi sai, khoảng mục tiêu hay thiếu bằng chứng đã được phân biệt?
- [ ] Có mục tiêu/SLA thật hay được ghi rõ chưa có?
- [ ] Phép đo, nguồn, mẫu số, mốc và mức bao phủ được kiểm tra?
- [ ] Dữ liệu ghi đúng hành vi sai không bị xóa khi làm sạch?
- [ ] Cấp đầu, đầu vào tại lúc giao và lịch sử sau sửa được giữ?
- [ ] Thiếu mốc không bị tự coi là 0 hoặc đang mở?
- [ ] Chuỗi từ thiết kế tới tác động và kết quả được lần theo?
- [ ] Ranh giới giải pháp/môi trường có căn cứ thay vì theo tên nhóm?
- [ ] Có nhiều giả thuyết, cơ chế và giải thích thay thế phù hợp?
- [ ] Mỗi giả thuyết có dự đoán, bằng chứng làm yếu và việc kiểm tra?
- [ ] Nguồn vắng dữ kiện có đủ khả năng ghi nhận trước khi dùng như bằng chứng?
- [ ] Các nguồn được nối về cùng đối tượng, phiên bản và quy ước thời gian?
- [ ] Kết quả thảo luận/xương cá/hỏi “vì sao” chưa bị gọi là chứng cứ?
- [ ] Kiểm tra tương phản giữ điều kiện liên quan và có phạm vi rõ?
- [ ] Một ca cơ chế chưa bị suy thành tỷ lệ nguyên nhân toàn hệ?
- [ ] Cơ chế trực tiếp, điều kiện góp phần và khoảng kiểm soát được tách?
- [ ] Hành động giảm tác động, sửa cơ chế và phòng ngừa có việc kiểm chứng riêng?
- [ ] Phần lịch sử đã chịu ảnh hưởng được theo dõi?
- [ ] Tác dụng phụ và nhánh liên quan được xem theo tác động?
- [ ] Người điều phối, người nhận và quyền quyết định theo cơ chế thực tế đã rõ?
- [ ] Kết luận giữ phần chưa biết và điều kiện mở lại?
- [ ] Dữ kiện mới hoặc thay đổi kết luận được lưu theo phiên bản?
- [ ] Báo cáo không tự cho phép sửa dữ liệu, triển khai hoặc thay hệ thống thật?

Checklist giúp chuẩn bị điều tra; nó không tự chứng nhận đã tìm được mọi nguyên nhân hoặc trao quyền hành động ngoài phạm vi thực tế.

## Tài liệu tham khảo

- [IIBA Global Business Analysis Core Standard, mục 8 — Solution Evaluation](https://www.iiba.org/globalassets/standards-and-resources/core-standard/iiba-core-standard.pdf#page=44): tham khảo phân tích hiệu quả, hạn chế giải pháp/môi trường và kiến nghị tăng giá trị.
- [IHI — Cause and Effect Diagram](https://www.ihi.org/library/tools/cause-and-effect-diagram): tham khảo cách dùng sơ đồ để tổ chức các nguyên nhân có thể.
- [IHI — 5 Whys: Finding the Root Cause](https://www.ihi.org/library/tools/5-whys-finding-root-cause): tham khảo việc hỏi tiếp qua biểu hiện và lưu ý có thể có nhiều nguyên nhân.
- Quy tắc tiền/chứng từ, dữ kiện hoàn tiền, hai CRM, ba hồ sơ nhà cung cấp và khóa đối soát giao hàng là dữ kiện học tập được cung cấp cho module. Kiến trúc, bằng chứng, mã, số liệu và kết quả tương phản bổ sung trong bài là giả lập; không phải kiểm thử, chính sách hoặc kết luận nguyên nhân của hệ thống thật.
