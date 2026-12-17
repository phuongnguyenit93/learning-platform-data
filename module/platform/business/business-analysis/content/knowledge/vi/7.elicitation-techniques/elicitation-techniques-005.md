# Phân tích tài liệu, biểu mẫu, chính sách và hướng dẫn vận hành

Tài liệu có thể chứa tri thức mà một cuộc phỏng vấn chưa nêu hết: điều kiện xử lý, dữ liệu bắt buộc, thẩm quyền, trạng thái và cách bàn giao. Nhưng tài liệu cũng có thể là bản nháp, đã hết hiệu lực hoặc chỉ phản ánh cách làm dự kiến. BA cần phân tích **nội dung cùng nguồn, phạm vi và trạng thái**, rồi đối chiếu với người có thẩm quyền và công việc thực tế.

Trong module BUSINESS_ANALYSIS, phân tích tài liệu chuẩn bị đầu vào cho khảo sát, BPMN, DMN, đặc tả, nghiệm thu, đối soát SQL và đánh giá giá trị sau thay đổi. Mục tiêu không phải tóm tắt mọi trang. Cần tìm được quy tắc, khái niệm, khoảng thiếu và câu hỏi có ảnh hưởng đến quyết định.

Sau bài học, bạn có thể:

- Chọn nguồn liên quan và kiểm tra phiên bản, hiệu lực, phạm vi cùng người sở hữu.
- Trích xuất quy tắc, dữ liệu, trạng thái, vai trò và điểm bàn giao có thể truy vết.
- Phân biệt điều phải làm, hướng dẫn cách làm và dấu vết của một trường hợp.
- Phát hiện mâu thuẫn mà không tự chọn một nguồn chỉ vì mới hơn hoặc dễ đọc hơn.
- Chuyển kết quả thành câu hỏi xác nhận và sản phẩm BA phù hợp.

## 1. Các loại nguồn cho biết những điều khác nhau

| Loại nguồn | Thông tin thường có | Điều chưa tự chứng minh |
|---|---|---|
| Chính sách hoặc quy định nội bộ | Nguyên tắc, giới hạn, điều kiện và thẩm quyền | Mọi người thực tế đang tuân thủ hoặc tài liệu vẫn áp dụng |
| Hướng dẫn vận hành | Bước thực hiện, vai trò, công cụ, cách xử lý tình huống | Cách làm đã có quyền thay đổi quy tắc của chính sách |
| Biểu mẫu trống | Trường dữ liệu, nhãn, lựa chọn, hướng dẫn và bố cục | Các trường bắt buộc thực sự được kiểm tra khi vận hành |
| Biểu mẫu đã điền/hồ sơ | Dữ kiện của một trường hợp và dấu vết xử lý | Trường hợp đó đại diện cho toàn bộ hoặc được xử lý đúng |
| Sơ đồ quy trình | Luồng, vai trò, sự kiện và nhánh được mô tả | Nội dung đã được kiểm chứng hoặc đúng với phiên bản hệ thống hiện tại |
| Báo cáo và định nghĩa chỉ số | Đại lượng, cách tổng hợp và phạm vi được trình bày | Công thức có đúng nghĩa nghiệp vụ hoặc dữ liệu đủ không |
| Tài liệu dữ liệu/giao tiếp | Trường, kiểu, mã, sự kiện và cách trao đổi | Mọi bản tin thực tế đều theo mô tả hoặc không bị thiếu/trùng |
| Biên bản quyết định | Nội dung đã được trao đổi, chọn hoặc chờ xử lý | Mọi mục trong biên bản đều được chấp nhận cùng mức thẩm quyền |

Một loại nguồn có thể chứa nhiều lớp. Hướng dẫn có thể nhắc lại quy tắc; biểu mẫu có thể ghi ngưỡng tiền. Cần kiểm tra chúng tham chiếu nguồn chính nào và có cùng phiên bản không.

### Ba lớp phải tách rõ

- **Điều phải xảy ra:** quy tắc hoặc quyết định có hiệu lực trong phạm vi.
- **Điều được hướng dẫn:** cách người thực hiện được chỉ dẫn để làm việc.
- **Điều đã xảy ra:** dấu vết của trường hợp hoặc dữ liệu thực tế.

Khác biệt giữa ba lớp là phát hiện cần xác minh. Không tự coi tài liệu nào cũng mô tả hiện trạng, cũng không coi cách làm thực tế là quy tắc hợp lệ chỉ vì có người thực hiện.

## 2. Xác định câu hỏi trước khi đọc sâu

Có thể bắt đầu bằng các câu hỏi:

- Cần xác nhận điều kiện nào trước khi hồ sơ được chuyển tiếp?
- Đúng ngưỡng tiền thì cấp nào có thẩm quyền?
- Dữ liệu nào bắt buộc và nguồn xác nhận là gì?
- Khi hồ sơ thiếu, trạng thái và trách nhiệm tiếp theo ra sao?
- Có đủ thông tin để đặc tả hoặc đo kết quả không?

Các câu hỏi định hướng cách chọn nguồn và mức đọc. Một đề nghị về giao cấp duyệt có thể cần chính sách phân cấp, biểu mẫu tiếp nhận, hướng dẫn kiểm tra và nhật ký giao việc. Chưa có căn cứ phải đọc mọi tài liệu tài chính hoặc đặc tả hệ thống trong tổ chức.

Nếu chưa biết nguồn nào có, lập danh mục cùng đầu mối cung cấp. Không tự coi một tài liệu không tìm thấy là không tồn tại; ghi rõ mức tiếp cận và câu hỏi còn mở.

## 3. Lập danh mục và kiểm tra nguồn

### 3.1. Metadata tối thiểu

| Thuộc tính | Lý do cần ghi |
|---|---|
| Mã, tên và nơi tham chiếu | Tìm lại nguồn và liên kết phát hiện |
| Loại nguồn | Phân biệt quy tắc, hướng dẫn, biểu mẫu và dấu vết |
| Chủ sở hữu | Xác định người giải thích hoặc duy trì nội dung |
| Người/vai trò xác nhận | Kiểm tra thẩm quyền với nội dung cần sử dụng |
| Phiên bản, ngày ban hành | Biết thứ tự thay đổi, tránh dùng nhầm bản |
| Hiệu lực và phạm vi | Biết áp dụng từ khi nào, cho đơn vị hoặc loại hồ sơ nào |
| Trạng thái | Bản nháp, đã chấp nhận, còn áp dụng hoặc đã thay thế |
| Liên hệ nguồn khác | Tài liệu nào được dẫn chiếu, thay thế hoặc triển khai |
| Giới hạn tiếp cận | Phần chưa có, chưa đọc được hoặc chưa được cung cấp |

Ngày sửa tệp không tự là ngày hiệu lực. Tệp mới hơn cũng chưa chắc có thẩm quyền thay thế nguồn cũ. Tài liệu của một bộ phận có thể không áp dụng toàn tổ chức.

### 3.2. Khi trạng thái không rõ

Ghi câu hỏi xác nhận, ví dụ: “Bản này có còn áp dụng cho phiếu tiếp nhận sau mốc triển khai không?”, “Ai có quyền xác nhận ngưỡng và danh mục chứng từ?”, “Có quyết định nào thay thế phần này không?”.

Có thể dùng nguồn chưa xác nhận để hiểu thuật ngữ và chuẩn bị câu hỏi, nhưng phải giữ trạng thái đó. Không đưa nội dung vào đặc tả như quy tắc đã chốt nếu chính sự hiệu lực còn đang tranh luận.

### 3.3. Quản lý thông tin phù hợp mục đích

Với hồ sơ đã điền, chỉ cần dữ liệu phục vụ câu hỏi. Có thể dùng bản đã che thông tin không cần thiết hoặc dữ liệu giả lập trong buổi rà soát nếu phù hợp nhiệm vụ. Không sao chép toàn bộ hồ sơ chỉ để giữ một giá trị biên hoặc mẫu trạng thái.

Trong bài học, mọi trích đoạn và dữ liệu thực hành đều là giả lập, không phải nguồn của một tổ chức thật.

## 4. Đọc theo nhiều lượt để tránh chỉ tóm tắt

### Lượt 1: hiểu mục đích và cấu trúc

Xem tài liệu dành cho ai, giải quyết công việc nào và liên hệ với quyết định đang phân tích. Ghi thuật ngữ, phần liên quan và nguồn tham chiếu cần kiểm tra.

### Lượt 2: trích nội dung nghiệp vụ

Có thể đánh dấu theo các nhóm:

| Nhóm nội dung | Câu hỏi khi đọc |
|---|---|
| Khái niệm | Đối tượng, trạng thái và thuật ngữ được định nghĩa ra sao? |
| Quy tắc | Điều kiện nào dẫn đến kết quả hoặc giới hạn nào? |
| Quy trình | Bước, sự kiện, vai trò, bàn giao và nhánh quay lại là gì? |
| Dữ liệu | Trường nào, đơn vị, kiểu, nguồn, điều kiện bắt buộc và khóa nào? |
| Thẩm quyền | Ai thực hiện, ai quyết định và phạm vi quyền là gì? |
| Ngoại lệ | Trường hợp làm khác có điều kiện, căn cứ và dấu vết nào? |
| Đo lường | Chỉ số, công thức, tập đo và mốc thời gian được định nghĩa thế nào? |
| Chất lượng vận hành | Kết quả cần đúng, đầy đủ hoặc kịp thời theo điều kiện nào? |

Tách một câu có nhiều ý thành các phát biểu nhỏ để kiểm tra. Giữ liên kết với nguồn; không làm mất các điều kiện như “đủ chứng từ” hoặc “từ” khi viết lại cho ngắn.

### Lượt 3: kiểm tra khoảng thiếu và mâu thuẫn

Tìm những từ chưa đủ rõ như “hợp lệ”, “kịp thời”, “cấp phù hợp”, “trường hợp đặc biệt” hoặc “các phiếu còn lại”. Hỏi định nghĩa, giới hạn, ví dụ và người xác nhận.

Đối chiếu các nguồn ở cùng đối tượng, điều kiện và thời điểm. Một khác biệt có thể là mâu thuẫn thật hoặc chỉ do áp dụng cho phạm vi khác. Cần xác minh trước khi yêu cầu sửa.

### Lượt 4: thử bằng trường hợp cụ thể

Dùng trường hợp thông thường, ngay dưới/đúng ngưỡng, thiếu điều kiện và dữ liệu sai. Người đọc có xác định được một kết quả nhất quán không? Nếu phải suy đoán, ghi khoảng thiếu hoặc câu hỏi thay vì tự hoàn thiện quy tắc.

## 5. Phân tích biểu mẫu kỹ hơn các nhãn trường

Với mỗi trường quan trọng, xem:

- Ý nghĩa nghiệp vụ và đơn vị.
- Ai cung cấp, nguồn nào xác nhận.
- Bắt buộc trong điều kiện nào.
- Giá trị hợp lệ và giá trị thiếu được biểu diễn ra sao.
- Trường có nhập, tính, chọn hay nhận từ nguồn khác.
- Có liên hệ hoặc điều kiện phụ thuộc trường khác không.
- Thời điểm được sửa và ảnh hưởng tới quyết định.
- Có cần lưu lịch sử hoặc nguồn để đối soát không.

Một dấu sao cạnh trường chưa đủ chứng minh điều kiện bắt buộc được thực thi. Một ô trống cũng chưa tự chứng minh hệ thống cho phép thiếu. Cần kiểm tra hành vi hoặc bằng chứng vận hành nếu đó là câu hỏi.

### Ví dụ: trường số tiền

Quy tắc “số tiền là số nguyên dương” cần xác định ý nghĩa và cách kiểm tra dữ liệu. Biểu mẫu ghi đơn vị đồng giúp tránh nhầm thang đơn vị, nhưng chưa giải quyết mọi vấn đề như thiếu giá trị hoặc có phần thập phân.

Nếu giao tiếp kỹ thuật truyền bằng chuỗi ký tự, cần đặc tả định dạng và cách kiểm tra ở mức phù hợp. Không tự suy ra định dạng truyền, cách làm tròn hay cách xử lý ký tự từ một ảnh biểu mẫu.

## 6. Đối chiếu tài liệu với quy tắc phiếu đề nghị chi

### 6.1. Dữ kiện bắt buộc của bài

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân không đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** thuộc trưởng bộ phận.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** thuộc giám đốc.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đồng thuộc giám đốc khi đủ điều kiện. Phiếu 25 triệu đồng thiếu chứng từ phải trả lại trước chọn cấp. Bài chưa cung cấp danh mục chứng từ hoặc cơ chế ủy quyền; không tự thêm vào như đã xác nhận.

### 6.2. Trích quy tắc có nguồn

| Mã trích xuất | Nội dung cần giữ | Ví dụ kiểm tra |
|---|---|---|
| BR-01 | Kiểm tra số nguyên dương trước | Số tiền 0 chưa chuyển duyệt |
| BR-02 | Hợp lệ nhưng thiếu chứng từ thì trả lại trước chọn cấp | 25 triệu thiếu chứng từ chưa được giao giám đốc |
| BR-03 | Đủ điều kiện dưới 20 triệu thuộc trưởng bộ phận | 19.999.999 đồng, đủ chứng từ |
| BR-04 | Đủ điều kiện từ 20 triệu thuộc giám đốc | Đúng 20.000.000 đồng, đủ chứng từ |

Trong một nhiệm vụ thật, mỗi dòng còn phải có liên kết tới đoạn nguồn và trạng thái xác nhận. Các mã ở đây giúp minh họa truy vết, không thay cho nguồn có thẩm quyền.

### 6.3. Một mâu thuẫn cần mô tả cụ thể

Nếu văn bản quy tắc ghi “từ 20 triệu” còn hướng dẫn ghi “trên 20 triệu”, cần ghi:

- Hai nguồn và vị trí liên quan.
- Điều kiện bị ảnh hưởng: phiếu đúng 20.000.000 đồng, hợp lệ và đủ chứng từ.
- Kết quả mỗi cách diễn đạt dẫn tới hoặc phần chưa có kết quả.
- Trạng thái, phạm vi và hiệu lực của từng nguồn.
- Người cần xác nhận và sản phẩm chịu ảnh hưởng.

Trong bài tập, dữ kiện bắt buộc đã xác định đúng ngưỡng thuộc giám đốc. Trong tổ chức thật khi chưa có căn cứ rõ, BA phải tìm nguồn và quyền xác nhận, không tự chọn theo ý kiến cá nhân.

## 7. Phân tích tài liệu đo lường và báo cáo

Một báo cáo có số liệu không đồng nghĩa định nghĩa đủ rõ. Cần biết câu hỏi kinh doanh, tập đối tượng và đơn vị dòng.

Dùng hai định nghĩa làm việc cho bài:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu phải báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số tỷ lệ đó. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần; giao lại hoặc bản ghi trùng phải được phân biệt.

Khi đọc định nghĩa chỉ số hoặc truy vấn, kiểm tra:

| Nội dung | Dấu hiệu cần làm rõ |
|---|---|
| Tên và ý nghĩa | Gọi là “chờ duyệt” nhưng công thức từ nộp đến hoàn tất |
| Đơn vị đếm | Tử số đếm lần giao, mẫu số đếm tất cả phiếu tiếp nhận |
| Cấp chuẩn | Lấy cấp thực tế làm chuẩn nên không phát hiện sai |
| Dữ liệu đang mở | Loại phiếu chưa bắt đầu rồi kết luận mọi phiếu đều nhanh |
| Trùng và phép nối | Một phiếu có nhiều dòng bị tính lại nhiều lần |
| Mức mục tiêu | Một đề xuất thời gian bị trình bày như chỉ tiêu đã được chấp nhận |

Không chỉ kiểm tra cú pháp SQL hoặc phép tính. Phải đối chiếu nghĩa nghiệp vụ và giả định nguồn. Một truy vấn đúng cú pháp trên sai đơn vị có thể cho con số rất nhất quán nhưng không trả lời câu hỏi cần biết.

## 8. Chuyển kết quả đọc thành đầu ra BA

| Phát hiện từ tài liệu | Đầu ra tiếp theo | Cách xác nhận |
|---|---|---|
| Luồng và vai trò | BPMN hoặc diễn giải quy trình | Đi qua trường hợp với người thực hiện, giữ nguồn và trạng thái |
| Điều kiện và kết quả | Quy tắc hoặc bảng quyết định/DMN | Ví dụ biên, trường hợp thiếu và đúng thẩm quyền |
| Trường và khái niệm | Từ điển dữ liệu mức phù hợp | Đối chiếu nguồn tạo, người dùng và dữ liệu mẫu |
| Hành vi cần đáp ứng | Yêu cầu và tiêu chí nghiệm thu | Kết quả quan sát được, liên hệ nhu cầu/quy tắc |
| Công thức và nguồn | Đặc tả chỉ số/đối soát | Tính lại trên mẫu và kiểm tra tập đo |
| Mâu thuẫn hoặc thiếu hiệu lực | Danh sách câu hỏi/điểm cần quyết định | Người có quyền xác nhận và bản ghi kết quả |

Không sao chép mọi câu trong tài liệu thành yêu cầu. Có câu là bối cảnh, hướng dẫn cũ, giải thích hoặc ví dụ. Mỗi yêu cầu cần có lý do, phạm vi và trạng thái đủ rõ.

### Cấu trúc phát hiện dùng được

Một phát hiện có thể ghi: mã, nguồn/vị trí, nội dung quan sát, cách hiểu, câu hỏi hoặc mâu thuẫn, tác động, người cần xác nhận và trạng thái. Nhận xét “tài liệu chưa rõ” thiếu căn cứ để xử lý; mô tả trường hợp nào dẫn tới hai cách hiểu sẽ cụ thể hơn.

## 9. Thực hành: phân tích một bộ nguồn giả lập

### Đề bài

Dùng các quy tắc ở phần 6 và định nghĩa chỉ số ở phần 7. Bạn được cung cấp **toàn bộ trích đoạn cần cho bài tập dưới đây**; không cần tìm tài liệu bên ngoài. Mốc quan sát hiện tại được gọi là T0.

| Nguồn | Metadata và trích đoạn giả lập |
|---|---|
| D01 — Quy tắc xử lý phiếu | Bản đã được chủ quy trình của bài tập xác nhận áp dụng tại T0. Ghi đúng các quy tắc ở phần 6, gồm kiểm tra số nguyên dương trước và từ 20 triệu thuộc giám đốc khi đủ điều kiện |
| D02 — Hướng dẫn thao tác | Bản nháp, chưa được xác nhận. Ghi: “Dưới 20 triệu giao trưởng bộ phận, trên 20 triệu giao giám đốc. Có thể chọn cấp trước rồi kiểm tra giấy tờ” |
| D03 — Biểu mẫu trống | Có ô “Số tiền, đồng”, vùng đính kèm và ô “Người duyệt”. Không có chú thích điều kiện; chưa biết có kiểm tra ở nơi xử lý không |
| D04 — Hướng dẫn phiên bản kế tiếp | Bản đề xuất cho thời điểm sau T0, chưa có quyết định áp dụng. Có thêm cơ chế ủy quyền nhưng chưa xác định phạm vi hoặc người phê duyệt |
| D05 — Định nghĩa báo cáo | Ghi “Tỷ lệ sai cấp = số dòng giao sai / tổng phiếu tiếp nhận”. Chưa định nghĩa dòng giao đầu hay giao lại. “Thời gian chờ” lấy từ lúc nộp đến lúc phê duyệt xong |
| D06 — Mẫu phiếu đã ghi nhận | Có một phiếu 25.000.000 đồng, thiếu chứng từ, ô người duyệt ghi giám đốc; chưa có nhật ký giao thực tế hoặc kết quả xử lý |

Các nguồn là dữ liệu luyện tập, không mô tả chính sách hoặc hệ thống thật. D01 là căn cứ đã xác nhận cho bài; những nguồn khác phải giữ đúng trạng thái được nêu.

Hãy thực hiện:

1. Lập danh mục nguồn và đánh dấu nguồn dùng xác định quy tắc tại T0, nguồn cần làm rõ và nguồn chỉ cung cấp dấu vết.
2. Trích bốn quy tắc cốt lõi có thể kiểm tra bằng ví dụ.
3. Nêu ít nhất sáu phát hiện, với nguồn, tác động và câu hỏi xác nhận.
4. Phân biệt điều được D03 và D06 chứng minh với điều chưa thể kết luận.
5. Viết kết quả mong muốn cho các ca: 0 đồng; 19.999.999 đồng đủ chứng từ; 20.000.000 đồng đủ chứng từ; 25.000.000 đồng thiếu chứng từ; 20.000.000,5 đồng đủ chứng từ.
6. Đề xuất ba hoạt động tiếp theo và đầu ra của chúng.

Dấu phẩy trong ca cuối là dấu thập phân.

### Tự đối chiếu: trạng thái nguồn

D01 dùng làm chuẩn theo dữ kiện bài. D02 là bản nháp có nội dung cần sửa hoặc xác nhận; nó chưa thay D01. D03 cho biết cấu trúc biểu mẫu được nhìn thấy. D04 là đề xuất tương lai, chưa có hiệu lực tại T0. D05 cung cấp định nghĩa hiện có để phân tích, không tự chứng minh định nghĩa đúng. D06 là dấu vết một trường hợp, chưa đủ mô tả toàn bộ chuỗi xử lý.

Không lấy D04 làm quy tắc hiện hành chỉ vì là phiên bản kế tiếp. Không lấy ngày tệp hay độ chi tiết của D02 làm quyền thay thế D01.

### Tự đối chiếu: phát hiện

| Nguồn | Phát hiện | Tác động và câu hỏi tiếp theo |
|---|---|---|
| D02 | “Trên 20 triệu” khác “từ 20 triệu” | Phiếu đúng ngưỡng không nhất quán; sửa theo D01 và kiểm tra các sản phẩm tham chiếu |
| D02 | Cho chọn cấp trước kiểm tra chứng từ | Trái thứ tự đã xác nhận; cần hiểu đây là lỗi bản nháp hay cách làm thực tế |
| D02 | Không diễn đạt kiểm tra số nguyên dương trước | Có thể bỏ sót dữ liệu sai; đối chiếu luồng và hành vi thực tế |
| D03 | Không có chú thích điều kiện ở hình biểu mẫu | Cần kiểm tra cách người dùng hiểu và nơi thực hiện kiểm tra, chưa thể kết luận không có kiểm tra |
| D04 | Cơ chế ủy quyền chưa có hiệu lực/phạm vi | Không đưa vào quy tắc hiện hành; hỏi ai quyết định, khi nào và áp dụng cho phần nào |
| D05 | Tử số và mẫu số có nguy cơ khác đơn vị, khác tập | Cần định nghĩa phiếu, lượt, giao lần đầu và điều kiện đưa vào |
| D05 | Thời gian từ nộp đến xong khác chờ tại cấp | Đặt tên và định nghĩa đúng, không so sánh như cùng chỉ số |
| D06 | Có thông tin giám đốc trên phiếu thiếu hồ sơ | Cần nhật ký và ngữ nghĩa ô để biết có thực sự giao chưa; theo quy tắc không được chọn cấp trước |

### Tự đối chiếu: mức bằng chứng

D03 chứng minh bản biểu mẫu trống có các vùng được mô tả và chưa có chú thích điều kiện trong phần cung cấp. Nó chưa chứng minh nơi xử lý cho phép số âm, thiếu tiền hoặc chọn cấp sai; có thể có kiểm tra ở bước khác cần quan sát hoặc kiểm tra.

D06 chứng minh ô người duyệt trong mẫu có giá trị giám đốc dù thiếu chứng từ. Chưa biết đó là dự kiến, giá trị nhập tay, kết quả tự động hay giao thực tế. Cần định nghĩa ô và nhật ký liên quan trước khi kết luận một người đã nhận hoặc quyết định duyệt. Nếu xác nhận đã giao khi còn thiếu, đó là hành vi trái thứ tự cần phân tích.

### Tự đối chiếu: trường hợp kiểm tra

| Ca | Kết quả theo D01 |
|---|---|
| 0 đồng | Không phải số nguyên dương; chưa chuyển duyệt |
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận |
| 20.000.000 đồng, đủ chứng từ | Giám đốc |
| 25.000.000 đồng, thiếu chứng từ | Trả lại bổ sung trước chọn cấp |
| 20.000.000,5 đồng, đủ chứng từ | Không phải số nguyên; chưa chuyển duyệt, không làm tròn ngầm |

Bộ ví dụ giúp kiểm tra điều kiện và ngưỡng, chưa bao phủ mọi ngoại lệ. Các trường hợp thiếu giá trị, số âm, gửi lại hoặc dữ kiện thay đổi theo thời gian cần phân tích theo phạm vi thực tế.

### Tự đối chiếu: ba việc tiếp theo

1. **Xác nhận và sửa khác biệt tài liệu:** làm việc với chủ quy trình/người sở hữu hướng dẫn để xử lý D02, giữ rõ nguồn chính và trạng thái D04. Đầu ra là quy tắc cùng bản ghi nội dung được xác nhận, phần còn mở.
2. **Đi qua biểu mẫu và trường hợp D06:** quan sát hoặc kiểm tra hành vi cùng nguồn nhật ký để xác định nơi kiểm tra, ý nghĩa ô và việc giao thực tế. Đầu ra là luồng có nguồn cùng các phát hiện đã phân biệt mức bằng chứng.
3. **Làm rõ phép đo với chủ chỉ số và dữ liệu:** thống nhất đơn vị, tập đo, mốc thời gian, khóa và nguồn; thử trên dữ liệu phù hợp. Đầu ra là đặc tả chỉ số và phần tính được/chưa tính được.

Không cần bắt đầu bằng xây thêm chức năng khi những câu hỏi cốt lõi còn chưa có kết quả.

## 10. Kiểm tra trước khi bàn giao kết quả phân tích tài liệu

- Nguồn có chủ sở hữu, trạng thái, phạm vi và hiệu lực rõ không?
- Nội dung trích xuất có giữ đủ điều kiện và liên kết về nguồn không?
- Điều phải làm, hướng dẫn và dấu vết thực tế đã được phân biệt chưa?
- Các trường hợp biên có cho một kết quả nhất quán không?
- Mâu thuẫn có được mô tả bằng nguồn, điều kiện bị ảnh hưởng và quyền xác nhận không?
- Biểu mẫu hoặc báo cáo có đang bị dùng để suy ra hành vi chưa được kiểm chứng không?
- Câu hỏi mở có vai trò xử lý và tác động lên phần việc tiếp theo chưa?
- Sản phẩm BPMN, DMN, yêu cầu và cách đo có dùng cùng quy tắc hiện hành không?

Phân tích tài liệu hiệu quả tạo ra hiểu biết có thể truy lại và những câu hỏi đúng. Khi kết hợp với người thực hiện, người có thẩm quyền và dữ liệu phù hợp, BA có cơ sở chuyển từ nội dung được viết sang yêu cầu và quyết định dùng được.