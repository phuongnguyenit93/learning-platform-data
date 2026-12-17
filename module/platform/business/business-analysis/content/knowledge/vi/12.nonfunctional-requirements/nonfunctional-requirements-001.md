# Xác định thuộc tính chất lượng theo bối cảnh và mức quan trọng

Một chức năng có thể trả đúng kết quả trong một ca đơn giản nhưng chưa đáp ứng cách tổ chức cần sử dụng: phản hồi quá chậm vào giờ cao điểm, thông báo khó hiểu, không xác định được kết quả khi dữ liệu trễ hoặc khó cập nhật một quy tắc đã thay đổi. BA cần làm rõ các **thuộc tính chất lượng** có ý nghĩa trong bối cảnh, rồi xác định mức cần đạt và bằng chứng phù hợp.

Trong module BUSINESS_ANALYSIS, yêu cầu phi chức năng bổ sung cho nhu cầu, BPMN, quy tắc DMN, đặc tả hành vi, nghiệm thu và đối soát SQL. Không thể dùng một danh sách chung “nhanh, an toàn, dễ dùng” cho mọi giải pháp. Cũng không nên đặt một ngưỡng tùy ý chỉ để yêu cầu có số đo.

Sau bài học, bạn có thể:

- Nhận diện thuộc tính chất lượng theo người dùng, tác vụ, dữ liệu và điều kiện vận hành.
- Phân biệt hành vi chức năng, quy tắc nghiệp vụ, thuộc tính chất lượng và ràng buộc.
- Xếp mức quan trọng theo hậu quả và mục tiêu, tách điều kiện bắt buộc khỏi phần tối ưu.
- Viết tình huống chất lượng có điều kiện, phản ứng và phép đo rõ.
- Lập cách kiểm chứng cùng giả định, phụ thuộc và phần còn thiếu.

## 1. Thuộc tính chất lượng là gì?

Thuộc tính chất lượng mô tả giải pháp thực hiện công việc **tốt đến mức nào hoặc trong điều kiện nào**. Một số nhóm thường cần xem xét:

| Thuộc tính | Câu hỏi nghiệp vụ cần làm rõ |
|---|---|
| Hiệu năng và năng lực xử lý | Tác vụ cần phản hồi trong bao lâu, với khối lượng/tải/dữ liệu nào? |
| Độ tin cậy | Kết quả có được giữ đúng khi thử lại, gián đoạn hoặc xảy ra điều kiện đã xác định không? |
| Khả dụng | Vai trò nào cần sử dụng được khả năng nào vào thời điểm hoặc khoảng phục vụ nào? |
| Khả năng sử dụng | Người dùng có hiểu thông tin và hoàn thành đúng nhiệm vụ trong bối cảnh không? |
| Khả năng tiếp cận | Các điều kiện sử dụng hoặc nhu cầu tương tác liên quan có được hỗ trợ không? |
| Khả năng bảo trì/thay đổi | Quy tắc, dữ liệu hoặc giao tiếp có thể được điều chỉnh và kiểm chứng trong giới hạn nào? |
| Khả năng tương tác | Trao đổi thông tin với bên khác có giữ đúng nghĩa, định danh và điều kiện không? |
| Khả năng quan sát/đối soát | Người có trách nhiệm có đủ dấu vết để xác định trạng thái và sai lệch không? |
| Bảo vệ thông tin và hành động | Vai trò được tiếp cận và thực hiện đúng phạm vi đã xác nhận như thế nào? |

Đây là danh sách gợi câu hỏi, không phải bộ mục bắt buộc hoặc một hệ thống phân loại duy nhất. Có nội dung giao nhau giữa các nhóm. Chọn cách phân loại giúp người đọc tìm và kiểm tra yêu cầu, tránh tranh luận nhãn trong khi điều kiện thực tế còn chưa rõ.

### Thuộc tính khác yêu cầu cụ thể

“Hiệu năng” là một chủ đề. “Phải nhanh” là mong muốn chưa đủ rõ. Một yêu cầu kiểm chứng được cần xác định tác vụ, điểm đo, điều kiện, đại lượng và mức chấp nhận đã được xác nhận.

Tên thuộc tính không tự tạo một ngưỡng. Mức phù hợp phụ thuộc người dùng, khối lượng, tác động, nguồn lực và lựa chọn của tổ chức.

## 2. Phân biệt với chức năng, quy tắc và ràng buộc

| Phát biểu | Vai trò chính | Điều cần phân tích |
|---|---|---|
| Kiểm tra số tiền là số nguyên dương trước chọn cấp | Hành vi chức năng áp dụng quy tắc | Điều kiện, thứ tự và kết quả khi sai |
| Phiếu đủ điều kiện từ 20 triệu thuộc giám đốc | Quy tắc thẩm quyền | Nguồn, phạm vi, biên và hiệu lực |
| Phản hồi kiểm tra trong một khoảng thời gian với tải xác định | Thuộc tính hiệu năng | Điểm đo, tập yêu cầu, tải, cách thống kê và mức đạt |
| Người đề nghị hiểu mục chứng từ cần bổ sung | Kết quả sử dụng cần cụ thể hóa | Nhóm/tác vụ, thông tin và cách thử khả năng hiểu |
| Dùng nền tảng đã được chọn cho đợt này | Ràng buộc lựa chọn nếu có quyết định | Nguồn, phạm vi và tác động tới khả năng đáp ứng |
| Ghi mã sự kiện và thời điểm để đối soát | Khả năng chức năng hỗ trợ chất lượng | Ý nghĩa dữ liệu, nguồn, phạm vi và kết quả kiểm tra |

Một nhu cầu chất lượng có thể dẫn đến hành vi chức năng. Ví dụ, độ tin cậy khi gửi lại có thể cần khả năng nhận diện cùng yêu cầu và trả kết quả đã ghi. Không cố giữ tất cả trong một câu phi chức năng nếu các hành vi cần được đặc tả riêng.

Tương tự, một quy tắc quan trọng không nên bị coi là tùy chọn chỉ vì nhóm gọi nó là “chất lượng”. Chọn đúng thẩm quyền hoặc không ghi tiền hai lần là kết quả phải kiểm chứng theo quy tắc đã cho, không được bù bằng tốc độ tốt.

## 3. Khảo sát bối cảnh trước khi ưu tiên thuộc tính

### 3.1. Xác định tác vụ và bên nhận giá trị

Hỏi người nào cần làm gì và kết quả nào giúp họ tiếp tục công việc. “Hệ thống cần khả dụng cao” chưa cho biết chức năng nhập, tra cứu hay báo cáo cần có vào thời điểm nào.

Các vai trò có thể quan tâm khác nhau:

- Người đề nghị cần hiểu phản hồi và biết bước tiếp theo.
- Người duyệt cần nhận đúng công việc và dữ liệu phù hợp.
- Người hỗ trợ cần biết trạng thái đáng tin để giải thích.
- Chủ quy trình cần chỉ số có định nghĩa và giới hạn rõ.
- Người vận hành cần dấu vết để xử lý phần chưa xác định.
- Người thực hiện thay đổi cần biết cách cập nhật quy tắc mà không làm sai phần liên quan.

Không mặc định một vai trò đại diện đầy đủ mọi nhu cầu. Cần khảo sát nhóm chịu tác động và người dùng gián tiếp theo phạm vi.

### 3.2. Tìm điều kiện tạo khác biệt

| Điều kiện | Câu hỏi |
|---|---|
| Khối lượng và thời điểm | Có giờ cao điểm, đợt dồn hoặc mức tăng nào có căn cứ không? |
| Dữ liệu | Kích thước, lịch sử, tệp, mã thiếu hoặc trùng ảnh hưởng tác vụ ra sao? |
| Kênh và thiết bị | Các nhóm thực sự sử dụng qua cách nào, có khác điều kiện không? |
| Phụ thuộc bên ngoài | Nguồn danh mục, đối tác hoặc hệ thống khác có độ trễ/giới hạn nào? |
| Trạng thái không hoàn tất | Có yêu cầu đang chờ, phản hồi thất lạc hoặc nguồn chưa xác định kết quả không? |
| Thay đổi | Quy tắc hoặc người giữ vai trò có đổi theo thời gian không? |
| Vận hành | Ai phát hiện và xử lý khi một phần không đáp ứng? |

Phân biệt điều đã có dữ liệu và điều mới là giả thuyết. Không tự giả định mức cao điểm hoặc thiết bị chỉ để điền thẻ yêu cầu.

### 3.3. Nêu hậu quả nếu không đạt

Hậu quả có thể là không làm tiếp được, phải nhập lại, dùng số sai, giao sai người hoặc tăng công việc hỗ trợ. Cần bằng chứng hoặc một kịch bản có điều kiện rõ, không phóng đại mọi sự chậm thành thiệt hại tài chính.

Một phiếu chờ lâu không tự bằng từng ấy phút công của nhân viên. Giá trị phiếu cũng không tự là khoản tiền tổ chức mất. Khi quy đổi tác động, phải nêu nguồn và giả định.

## 4. Đánh giá mức quan trọng mà không dùng điểm để bù điều bắt buộc

Có thể dùng ba nhóm làm việc:

| Nhóm | Cách hiểu | Cách xử lý |
|---|---|---|
| Điều kiện bắt buộc để sử dụng/phát hành | Không đáp ứng thì kết quả hoặc phạm vi sử dụng chưa được phép coi là đúng theo cam kết | Kiểm chứng trước khi mở phần liên quan; xử lý sai lệch theo thẩm quyền |
| Chất lượng quan trọng cần đạt trong bối cảnh | Có mức chấp nhận đã xác nhận và ảnh hưởng đáng kể tới nhiệm vụ | Lập kế hoạch thực hiện, thử và theo dõi theo điều kiện |
| Cải thiện cần đánh giá giá trị | Có lợi dự kiến nhưng có thể cân nhắc phạm vi, thời điểm hoặc phương án | So tác động, công sức, phụ thuộc và bằng chứng để chọn |

Đây là cách ưu tiên minh họa; tên nhóm có thể khác theo tổ chức. Mỗi phân loại phải có lý do và người xác nhận phù hợp.

### Các câu hỏi ưu tiên

- Thuộc tính phục vụ mục tiêu và tác vụ nào?
- Mức không đạt ảnh hưởng ai, hậu quả và tần suất có căn cứ gì?
- Có quy tắc, thỏa thuận hoặc quyết định đã xác lập mức bắt buộc không?
- Có phương án vận hành được xác nhận nào khi chưa đạt không?
- Nếu làm sau, phần nào bị chặn hoặc phải làm lại?
- Có thể kiểm chứng ở phạm vi nhỏ trước khi mở rộng không?
- Bằng chứng nào còn thiếu có thể đổi mức ưu tiên?

Không gọi một thuộc tính là bắt buộc chỉ vì nó thường có trong mẫu. Cũng không hạ một điều bắt buộc đã cho thành “nên có” chỉ vì công sức lớn.

### Nhận diện đánh đổi cụ thể

Lưu nhiều dấu vết có thể giúp đối soát nhưng cần xác định dữ liệu, người dùng, thời hạn và khả năng truy vấn phù hợp. Phản hồi nhanh nhưng chỉ báo “đã nhận” có thể không đáp ứng nhu cầu biết kết quả. Một giao diện đơn giản nhưng che lý do trả lại có thể tạo thêm việc hỗ trợ.

Nêu các lựa chọn và tác động có căn cứ. Không tự chọn mức “tốt nhất” cho từng thuộc tính rồi mặc định mọi mức đều đồng thời khả thi.

## 5. Viết tình huống chất lượng có thể kiểm chứng

Có thể dùng cấu trúc:

> Trong **bối cảnh/điều kiện**, khi **nguồn hoặc tác nhân** tạo **sự kiện trên phạm vi/tác vụ**, giải pháp phải có **phản ứng/kết quả** đạt **đại lượng và mức chấp nhận**, được kiểm tra bằng **phương pháp/bằng chứng**.

| Thành phần | Điều cần làm rõ |
|---|---|
| Phạm vi | Chức năng, luồng, kênh hoặc nhóm dữ liệu nào? |
| Nguồn/sự kiện | Ai làm gì hoặc điều kiện nào xuất hiện? |
| Điều kiện | Tải, dữ liệu, thiết bị, trạng thái, phụ thuộc và khoảng thời gian nào? |
| Phản ứng | Kết quả chức năng và chất lượng cần giữ |
| Phép đo | Mốc bắt đầu/kết thúc, đơn vị, tập đo và cách thống kê |
| Mức chấp nhận | Giá trị, tỷ lệ hoặc tiêu chí được xác nhận |
| Bằng chứng | Kiểm thử, quan sát nhiệm vụ, đối soát hoặc phương pháp phù hợp |
| Trạng thái | Đề xuất, đã xác nhận, đang thiếu tham số hoặc có điều kiện |

Nếu chưa có mức chấp nhận, có thể bàn giao câu hỏi và kế hoạch đo để thống nhất sau. Một mẫu có chỗ trống được đánh dấu chưa hoàn thiện trung thực hơn một yêu cầu có số nhưng không nguồn.

### Ví dụ khung chưa chốt tham số

> Với tác vụ kiểm tra đầu vào phiếu, trong [tải và dữ liệu đã xác nhận], [tỷ lệ] yêu cầu phản hồi kết quả trong [thời gian], tính từ [mốc] đến [mốc]. Kết quả vẫn phải giữ quy tắc tiền, chứng từ và cấp; phần thiếu phản hồi được báo riêng theo định nghĩa đã thống nhất.

Không đưa khung này vào triển khai như thể các tham số đã chốt. Cần hoàn thiện cùng người dùng kết quả, người hiểu nguồn và nhóm có khả năng kiểm chứng.

## 6. Tình huống giả lập phiếu đề nghị chi

### 6.1. Quy tắc bắt buộc

Dùng đúng dữ kiện:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu thuộc giám đốc khi đủ điều kiện. Phiếu 25 triệu thiếu chứng từ phải trả lại, chưa chọn cấp. Không làm tròn ngầm số không nguyên để chuyển tiếp.

Bài chưa cho danh mục chứng từ, cách sửa/gửi lại, nguồn người giữ vai trò, mức cao điểm, thiết bị hoặc mục tiêu thời gian. Các phần cần cho yêu cầu chất lượng phải được khảo sát, không tự chốt từ quy tắc phân cấp.

### 6.2. Chọn thuộc tính theo những câu hỏi có ích

| Nhu cầu/câu hỏi | Thuộc tính liên quan | Bằng chứng cần trước khi chốt |
|---|---|---|
| Người đề nghị có hiểu việc cần bổ sung không? | Khả năng sử dụng/tiếp cận phù hợp | Nhiệm vụ, nhóm người dùng, danh mục, phản hồi và thử cách hiểu |
| Kiểm tra đầu vào có phản hồi phù hợp khi nhiều phiếu đến không? | Hiệu năng/năng lực xử lý | Tải, dữ liệu, mốc đo, loại kết quả và mức chấp nhận |
| Khi nguồn người nhận chưa có kết quả, trạng thái có được xác định trung thực không? | Độ tin cậy và khả năng quan sát | Nguồn, các loại thiếu/lỗi, trách nhiệm và hành vi được xác nhận |
| Khi quy tắc thay đổi, các phần liên quan có giữ nhất quán không? | Khả năng thay đổi/kiểm chứng | Nơi giữ quy tắc, phạm vi tác động, dữ liệu và ca biên |
| Người đối soát có xác định được vì sao giao sai không? | Khả năng quan sát/đối soát | Khóa, dữ kiện thời điểm, cấp chuẩn/thực tế và sự kiện |

Các câu hỏi không khẳng định tổ chức đang có tất cả các vấn đề. Chúng định hướng khảo sát để tìm thuộc tính cần thiết cho phạm vi.

### 6.3. Phân biệt hai loại thời gian

**Thời gian phản hồi hệ thống** có thể đo từ khi hệ thống nhận một yêu cầu đến khi cung cấp kết quả theo định nghĩa. Phải nêu đó là kết quả kiểm tra, kết quả ghi nhận hay kết quả cuối của một giao tiếp.

**Thời gian chờ nghiệp vụ lượt giao đầu tiên** trong bài là từ thời điểm giao đến khi người được giao bắt đầu xử lý lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu phải báo riêng tuổi chờ tại thời điểm quan sát.

Một chức năng phản hồi trong vài giây không chứng minh người duyệt bắt đầu sớm. Một người duyệt xử lý chậm cũng không tự chứng minh ứng dụng phản hồi chậm. Hai đại lượng có nguồn, mục đích và cách cải thiện khác nhau.

### 6.4. Giữ định nghĩa sai cấp

**Tỷ lệ sai cấp khi giao lần đầu** là số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số này. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần cho chỉ số giao đầu; lịch sử/gửi trùng không tự tạo phiếu mới.

Phản hồi kiểm tra dữ liệu không hợp lệ vẫn có thể thuộc tập đo hiệu năng nếu thẻ đo đã chọn như vậy. Điều đó không đưa phiếu vào mẫu số sai cấp. Mỗi chỉ số phải có tập riêng rõ; không dùng một mẫu số chung cho mọi báo cáo.

## 7. Ví dụ độc lập: độ tin cậy khi yêu cầu hoàn được gửi lại

Tình huống giả lập khác: đơn 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Cần phân biệt lần nhận, yêu cầu nghiệp vụ và giao dịch tài chính. Nếu nguồn đã đối soát đầy đủ xác nhận đúng hai giao dịch thành công, không có khoản/điều chỉnh khác, tổng hoàn là 500.000 đồng, phần giá trị đơn chưa hoàn theo phép trừ là 400.000 đồng.

Nhu cầu độ tin cậy có thể yêu cầu cùng một yêu cầu/nội dung gửi lại không tạo thêm lần ghi tiền, và có cách xác định kết quả. Nó dẫn tới các quy tắc/hành vi cụ thể cùng ca đối soát, không dừng ở từ “ổn định”.

Một màn hình phản hồi nhanh nhưng tạo thêm khoản hoàn không đạt kết quả bắt buộc. Một cảnh báo sau khi đã ghi tiền lặp cũng không tự đáp ứng điều kiện ngăn lặp. Cần kiểm chứng kết quả tài chính và định danh, không chỉ thời gian hoặc thông báo.

Ví dụ này độc lập với phiếu chi. Không cộng dữ liệu hoàn tiền vào chỉ số chờ/sai cấp của phiếu. Cũng không tự suy ra mọi hệ thống có cùng trạng thái, cơ chế gửi lại hoặc kiến trúc kỹ thuật.

## 8. Thực hành: chọn thuộc tính và đánh giá bằng chứng

### Đề bài

Dùng quy tắc phiếu chi ở phần 6. Các dữ kiện sau **được bổ sung giả lập riêng cho bài thực hành**, không phải mục tiêu hoặc số liệu thật của tổ chức.

Nhóm đang xem xét ba tình huống chất lượng:

| Mã | Tình huống/đề nghị |
|---|---|
| Q1 | Người đề nghị cần xác định được mục chứng từ còn thiếu và bước tiếp; danh mục và nhóm người dùng thử chưa được xác nhận |
| Q2 | Một tiêu chí thử nghiệm tạm đã được đồng ý trong phạm vi bài: ít nhất 95% yêu cầu kiểm tra đầu vào phản hồi trong 2 giây, trong tải và tập dữ liệu thử đã chốt |
| Q3 | Người đối soát cần liên hệ được mã phiếu, dữ kiện xác định cấp, cấp giao đầu và mốc giao/bắt đầu; nguồn mốc bắt đầu chưa được kiểm tra |

Định nghĩa phép đo Q2: tính từ khi môi trường thử nhận yêu cầu đến khi phản hồi kết quả kiểm tra/phân cấp phù hợp; bao gồm phản hồi không hợp lệ và cần bổ sung. Tập thử có 1.000 yêu cầu, tất cả có đủ hai mốc và phản hồi, không có bản ghi trùng trong phép đo. Trong đó **970 yêu cầu không quá 2 giây**, **30 yêu cầu trên 2 giây**. Tải, dữ liệu và cấu hình giữ đúng điều kiện thử đã chốt của bài; chưa có bằng chứng kết quả đại diện mọi điều kiện vận hành.

Khi rà soát nội dung, nhóm phát hiện một ca **20.000.000 đồng đủ chứng từ trả cấp trưởng bộ phận**. Bộ đo thời gian vẫn ghi thời điểm phản hồi của ca đó; việc đáp ứng quy tắc phải được đánh giá riêng.

Một quản lý đề nghị: “Vì tốc độ đạt tốt, có thể phát hành ngay; mức chờ người duyệt chắc cũng giảm tương ứng.” Chưa có nhật ký giao/bắt đầu hoặc dữ liệu trước–sau để hỗ trợ nhận định về chờ nghiệp vụ.

Hãy thực hiện:

1. Phân biệt thuộc tính chất lượng, hành vi chức năng/quy tắc và khoảng thiếu trong Q1–Q3.
2. Tính tỷ lệ đạt thời gian Q2; giải thích kết quả được dùng đến đâu.
3. Nêu vì sao chưa thể dùng kết quả đó để chấp nhận toàn bộ chức năng hoặc kết luận giảm chờ.
4. Đề xuất mức quan trọng và lý do cho giữ đúng cấp, hiểu phản hồi, hiệu năng và dữ liệu đối soát; nêu phần cần người có thẩm quyền xác nhận.
5. Viết hai thẻ tình huống chất lượng cần làm rõ thêm, tránh tự đặt ngưỡng chưa được cho.
6. Đề xuất việc tiếp theo và bằng chứng để xử lý ca sai cấp.
7. Giải thích nếu chỉ thử người dùng thành thạo ở một ca làm việc thì giới hạn Q1 là gì.

### Tự đối chiếu: loại thông tin và phép tính

Q1 liên quan khả năng sử dụng, có thể cần yêu cầu nội dung phản hồi; danh mục và người tham gia là phụ thuộc. Q2 là tiêu chí hiệu năng trong phạm vi thử có điều kiện. Q3 là nhu cầu quan sát/đối soát dẫn tới chức năng ghi/cung cấp dữ liệu; nguồn mốc là phần chưa biết.

```text
Tỷ lệ yêu cầu không quá 2 giây = 970 / 1.000 × 100% = 97%
Mức cần đạt của thử nghiệm = ít nhất 95%
Kết quả số học = đạt ngưỡng thời gian trong điều kiện thử đã nêu
```

Điều này không có nghĩa mọi phản hồi đúng nghiệp vụ. Nó cũng không chứng minh hệ thống đạt trong tải, dữ liệu hoặc kênh khác. Phải báo cả điều kiện, tập đo và kết quả rà soát nội dung.

Một kết luận phù hợp là: “Thử nghiệm đạt tỷ lệ phản hồi theo thời gian đã chọn, nhưng có ca trả sai cấp nên chức năng chưa thể được chấp nhận đầy đủ theo quy tắc.” Không trừ ca sai khỏi tập để làm kết quả đẹp, cũng không coi nó đạt chức năng vì thời gian nhanh.

### Tự đối chiếu: mức quan trọng

Giữ đúng cấp và điều kiện tiên quyết là yêu cầu bắt buộc của bài. Ca đúng 20 triệu thuộc giám đốc; không dùng kết quả hiệu năng bù cho sai đó. Phải xử lý và kiểm tra lại trước khi gọi phần phân cấp đáp ứng cam kết.

Khả năng hiểu phản hồi quan trọng đối với việc bổ sung, nhưng mức chấp nhận cần nhiệm vụ, nhóm và nguồn nội dung phù hợp; chưa được tự gán một tỷ lệ. Q2 có mức thử đã thống nhất trong phạm vi bài, cần giữ và đánh giá cùng các điều kiện khác. Dữ liệu đối soát cần thiết cho mục tiêu đo, nên phải xác nhận nguồn; chưa có mốc bắt đầu thì chưa tuyên bố chờ đã đo được.

Mức ưu tiên, phạm vi phát hành và mục tiêu vận hành thật cần đúng vai trò quyết định theo bằng chứng. BA có thể nêu điều không đạt, tác động và lựa chọn, không tự tạo quyền cho phép duyệt sai.

### Tự đối chiếu: hai thẻ chất lượng

| Thành phần | Thẻ khả năng sử dụng | Thẻ khả năng đối soát |
|---|---|---|
| Phạm vi | Phản hồi phiếu thiếu chứng từ | Dữ liệu giao đầu và chờ |
| Tác nhân/tình huống | Người đề nghị nhận phiếu trả lại | Người đối soát kiểm tra một phiếu |
| Kết quả cần kiểm chứng | Xác định đúng mục còn thiếu và việc tiếp | Liên hệ đúng phiếu, điều kiện, cấp và sự kiện |
| Điều kiện cần chốt | Danh mục, nhóm người dùng, nhiệm vụ, kênh và hỗ trợ được phép | Nguồn, khóa, đơn vị, lịch sử, mốc và dữ liệu thiếu |
| Cách kiểm tra | Thử nhiệm vụ/quan sát, ghi chỗ hiểu khác | Đối soát mẫu, tính lại, kiểm tra mã và mốc |
| Mức chấp nhận | Cần thống nhất; bài chưa cung cấp số | Cần thống nhất phạm vi/tính đầy đủ; chưa có nguồn mốc để chốt |
| Giới hạn | Hiểu bản mẫu chưa chứng minh xử lý thật đúng | Có dữ liệu mẫu chưa tự chứng minh đủ toàn kỳ |

Thẻ chưa đủ tham số là đầu vào làm rõ, không giả vờ thành yêu cầu hoàn thiện. Mục đích là chỉ ra chính xác điều phải biết trước quyết định.

### Tự đối chiếu: xử lý sai cấp và phạm vi khảo sát

Cần tái lập ca đúng 20 triệu với chứng từ đủ, đối chiếu nguồn quy tắc và lần theo nơi so ngưỡng. Sau sửa, chạy lại chính ca đã sai cùng các ca liên quan như dưới ngưỡng, thiếu chứng từ trên ngưỡng và đầu vào không nguyên dương. Bằng chứng phải cho đúng cấp và không chọn/giao ở nhánh chưa đủ điều kiện, không chỉ ảnh chụp phản hồi nhanh.

Không thể kết luận chờ người duyệt giảm từ kết quả Q2. Cần nguồn giao/bắt đầu, định nghĩa, dữ liệu nền và kỳ sau thay đổi có khả năng so sánh. Mốc phản hồi hệ thống khác mốc con người bắt đầu xử lý.

Nếu thử Q1 chỉ với người thành thạo ở một ca, kết quả phản ánh điều kiện đó. Chưa biết người ít dùng, ca khác hoặc người có điều kiện tiếp cận khác thực hiện ra sao. Cần kiểm tra nhóm/tình huống liên quan hoặc nêu giới hạn theo quyết định phạm vi, không suy ra mọi người đều hiểu.

## 9. Đưa yêu cầu chất lượng vào sản phẩm BA

Không để yêu cầu chất lượng thành một phụ lục chung không liên hệ hành vi. Có thể:

- Gắn tiêu chí vào tác vụ hoặc nhóm khả năng liên quan.
- Giữ điều kiện dùng chung trong một nguồn rõ để tránh lặp lệch.
- Liên kết BPMN với điểm đo/sự kiện khi cần hiểu luồng.
- Liên kết quy tắc và DMN với các ca biên bảo đảm đúng kết quả.
- Gắn dữ liệu nguồn, đơn vị và mốc trong đặc tả chỉ số/đối soát.
- Ghi cách thử, giới hạn và điều kiện chấp nhận trong gói nghiệm thu.
- Ghi giả định cùng người cần xác nhận trước phần thực hiện phụ thuộc.

Khi thay đổi tải, dữ liệu, kênh hoặc quy tắc, xem lại tiêu chí và phép thử liên quan. Một kết quả đạt ở phiên bản trước không tự bảo đảm mọi điều kiện mới đều đáp ứng.

Các thuộc tính có phạm vi rộng có thể cần quản lý xuyên nhiều story. Việc chia backlog không làm chúng biến mất hoặc biến thành trách nhiệm riêng của người kiểm thử ở cuối.

## 10. Kiểm tra trước khi chốt thuộc tính và mức quan trọng

- Thuộc tính có gắn với vai trò, tác vụ, bối cảnh và kết quả cụ thể không?
- Có đang dùng một danh sách mẫu thay khảo sát thực tế không?
- Quy tắc bắt buộc, thuộc tính chất lượng và ràng buộc có được phân biệt không?
- Mức quan trọng có lý do, hậu quả và người xác nhận phù hợp không?
- Phép đo có điểm đầu/cuối, đơn vị, tập, điều kiện và cách xử lý thiếu rõ không?
- Mức chấp nhận có nguồn, tránh tự đặt số không?
- Thử chất lượng có kiểm tra cùng tính đúng chức năng thay vì bù sai bằng tốc độ không?
- Giới hạn mẫu, điều kiện và khả năng suy rộng đã được báo rõ chưa?
- Yêu cầu có truy vết tới mô hình, dữ liệu, ca kiểm chứng và trách nhiệm không?

Thuộc tính chất lượng dùng được giúp nhóm biết giải pháp phải hoạt động ra sao trong điều kiện có ý nghĩa, với mức nào và bằng chứng nào. Khi đặt chúng trong bối cảnh và giữ đúng mức quan trọng, BA có thể hỗ trợ lựa chọn, đặc tả và nghiệm thu có căn cứ hơn.