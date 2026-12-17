# Áp dụng ngoại lệ cá nhân có quyết định phê duyệt

> **Trọng tâm bài học:** Xác định và thi hành đúng phạm vi một quyết định ngoại lệ cho cá nhân trong chương trình áp dụng theo khóa. **Nguyên tắc cốt lõi:** Chỉ quy tắc và hành động được phê duyệt mới được xử lý khác thông thường; các kiểm tra còn lại và lịch sử học tập vẫn phải được bảo toàn theo đúng cơ sở đào tạo, phiên bản chính sách và thời điểm chốt.

## Mục tiêu học tập

- Phân biệt ngoại lệ cho một sinh viên với thay đổi chương trình áp dụng cho cả khóa.
- Xác định phạm vi thi hành từ sinh viên, chương trình, chính sách, hành động, kỳ học, lớp và thời hạn của quyết định.
- Kiểm chứng riêng điều kiện được miễn và các chặn vẫn còn hiệu lực khi đăng ký, gọi từ danh sách chờ hoặc tranh suất cuối.
- Phân biệt phê duyệt với sử dụng thành công, cho phép đăng ký với công nhận tín chỉ và đủ điều kiện dự thi.
- Thiết kế dấu vết và kết quả xử lý khi có học lại, phúc khảo, thu hồi hoặc hết hạn quyết định mà không ghi đè lịch sử.

## 1. Ngoại lệ cá nhân nằm ở đâu trong chương trình theo khóa?

Một sinh viên có thể được cho phép thực hiện một việc khác với quy tắc thông thường của chương trình đang áp dụng. Ví dụ, sinh viên được đăng ký một học phần trong một kỳ cụ thể khi chưa đạt điều kiện tiên quyết, theo quyết định của người có thẩm quyền tại cơ sở đào tạo. Quyết định này không có nghĩa mọi sinh viên cùng khóa đều được hưởng ngoại lệ, cũng không biến học phần tiên quyết thành học phần đã đạt.

Trong phân tích nghiệp vụ giáo dục, **ngoại lệ cá nhân là một quyền có phạm vi, căn cứ, thời hạn và dấu vết phê duyệt xác định**. Nó được kiểm tra khi xử lý đúng hành động được cho phép; không phải một cờ “bỏ qua tất cả điều kiện” trên hồ sơ sinh viên.

Bài này tập trung vào việc gắn quyết định cá nhân với chương trình theo khóa, rồi xác định tác động tới đăng ký học phần, xếp lịch, kết quả học tập và xét hoàn thành chương trình. Các kỹ thuật BA cơ bản đã thuộc module BUSINESS_ANALYSIS, nên không trình bày lại quy trình viết yêu cầu hoặc mô hình hóa tổng quát.

> Các mã, cơ sở đào tạo, chính sách và ngưỡng trong bài là dữ liệu giả định phục vụ học tập. Không coi đây là quy định chung cho các trường. Khi triển khai thật, phải xác minh văn bản, thẩm quyền và phiên bản chính sách của đúng cơ sở đào tạo.

## 2. Xác định đúng đối tượng trước khi nói “cho phép ngoại lệ”

Câu “cho sinh viên học môn này” chưa đủ để thi hành. Nó có thể đang nói đến nhiều đối tượng khác nhau.

| Khái niệm | Ý nghĩa trong bài | Sai lầm cần tránh |
|---|---|---|
| Khóa tuyển sinh | Nhóm sinh viên đầu vào, chẳng hạn K24 | Mặc nhiên cho rằng mọi sinh viên K24 luôn dùng cùng một phiên bản chương trình |
| Chương trình áp dụng | Chương trình và phiên bản thực sự được gán cho sinh viên, có căn cứ và thời điểm áp dụng | Lấy phiên bản mới nhất trong danh mục thay cho phiên bản sinh viên đang theo học |
| Học phần | Đơn vị học thuật có mã, số tín chỉ, nội dung và quan hệ tiên quyết | Đồng nhất với một lớp đang mở trong kỳ |
| Kỳ học | Khoảng tổ chức đào tạo và xử lý đăng ký, kết quả theo chính sách của cơ sở | Cho ngoại lệ ở kỳ này tự lan sang kỳ sau |
| Lớp học phần | Một lần tổ chức giảng dạy học phần trong một kỳ, có lịch, sức chứa và danh sách học | Cho phép đăng ký học phần đồng nghĩa có chỗ ở bất kỳ lớp nào |
| Lần đăng ký | Một lượt sinh viên đăng ký học phần/lớp học phần; học lại thường tạo lần đăng ký khác | Ghi đè lần đăng ký cũ để giả như sinh viên chỉ học một lần |
| Lần thi | Một lượt đánh giá gắn với lần đăng ký và đợt thi tương ứng | Miễn điều kiện đăng ký đồng nghĩa tự có thêm lần thi hoặc được dự thi |
| Quyết định ngoại lệ | Căn cứ cho phép sai khác có giới hạn so với một quy tắc | Dùng lời nhắn của giảng viên thay cho quyết định thuộc đúng thẩm quyền |
| Công nhận tín chỉ | Kết quả thẩm định làm phát sinh phần tích lũy được công nhận theo chương trình | Dùng ngoại lệ đăng ký để tự cộng tín chỉ |

Ngoại lệ phải trả lời được chuỗi câu hỏi:

**Cơ sở nào → sinh viên nào → chương trình nào → quy tắc nào → hành động nào → đối tượng nào → thời gian nào → ai phê duyệt?**

Nếu thiếu một mắt xích, hệ thống không nên tự đoán phạm vi rộng nhất. Chẳng hạn, “được đăng ký CS201 kỳ này” không đủ căn cứ để miễn CS101 khi xét tốt nghiệp.

## 3. Bộ dữ kiện xuyên suốt: ngoại lệ đăng ký, không phải ngoại lệ tích lũy

### 3.1. Bối cảnh chương trình và chính sách

Cơ sở đào tạo giả định **Học viện Minh Hải**, mã **MH**, có các dữ kiện sau:

| Nội dung | Giá trị giả định |
|---|---|
| Sinh viên | SV240117, tên minh họa Linh |
| Chương trình áp dụng | CNTT-K24, phiên bản 1.2 |
| Căn cứ gán chương trình | Hồ sơ gán chương trình AP-117, đang có hiệu lực cho sinh viên |
| Kỳ học đích | HK1-2026-2027 |
| Chính sách học vụ | MH-QCHV-2026.1, hiệu lực từ 01/08/2026 |
| Quy tắc tiên quyết R-PREQ-07 | Đăng ký CS201 yêu cầu CS101 đã đạt bằng kết quả chính thức hoặc kết quả công nhận hợp lệ theo chương trình |
| Ngưỡng đạt CS101 | 5,0 theo thang 10, chỉ là giả định của chính sách này |
| Quy tắc lịch R-TIME-02 | Không chấp nhận đăng ký gây trùng lịch học; ngoại lệ cá nhân loại đang xét không được miễn quy tắc này |
| Quy tắc sức chứa R-CAP-01 | Không vượt sức chứa đã được phê duyệt của lớp |
| Quy tắc danh sách chờ R-WAIT-03 | Phải tuân thủ thứ tự và điều kiện gọi từ danh sách chờ của kỳ |
| Quy tắc học lại R-RETAKE-04 | Lần học lại là lần đăng ký riêng; điều kiện và cách tính kết quả được kiểm tra độc lập |
| Thời điểm nghiệp vụ | Đều dùng múi giờ UTC+07:00 trong bộ dữ kiện này |

Sinh viên có kết quả CS101 đang công bố chính thức là **4,8** và đang có yêu cầu phúc khảo. Trạng thái “đang phúc khảo” tự nó không sửa điểm thành đạt. Theo dữ kiện hiện tại, R-PREQ-07 chưa được đáp ứng.

Chương trình CNTT-K24 phiên bản 1.2 vẫn yêu cầu sinh viên tích lũy CS101. Trong ví dụ không có quyết định công nhận tín chỉ thay thế CS101.

### 3.2. Quyết định cá nhân EX-117-01

Theo phân quyền trong MH-QCHV-2026.1, người phụ trách học vụ được ủy quyền phê duyệt đúng loại ngoại lệ này. Quyết định EX-117-01 quy định:

- Chỉ áp dụng cho SV240117 đang theo CNTT-K24 phiên bản 1.2 tại MH.
- Cho phép không chặn bởi R-PREQ-07 khi đăng ký **CS201 trong HK1-2026-2027**.
- Có thể chọn CS201-L01 hoặc CS201-L02, nhưng chỉ được tạo **một lần kích hoạt đăng ký thành công** sử dụng quyết định.
- Trước khi đăng ký phải có xác nhận hoàn thành kế hoạch học bù HB-117.
- Khoảng được sử dụng: từ 08:00 ngày 10/09/2026 đến trước 17:00 ngày 15/09/2026, UTC+07:00.
- Không miễn trùng lịch, không tăng sức chứa, không ưu tiên danh sách chờ, không miễn điều kiện học phí hoặc điều kiện dự thi.
- Không công nhận CS101 là đạt, không cộng tín chỉ CS101 và không bỏ CS101 khỏi chương trình.
- Việc hủy đăng ký sau khi đã kích hoạt không tự khôi phục quyền sử dụng. Nếu cần dùng lại, phải có quyết định điều chỉnh theo đúng thẩm quyền.

Khoảng thời gian được hiểu là **bao gồm đầu, không bao gồm cuối**. Tại đúng 17:00 ngày 15/09/2026, một lần kích hoạt mới không còn hợp lệ. Điều này cần được ghi rõ thay vì để các màn hình tự hiểu khác nhau về “đến ngày 15”.

Lý do học thuật, văn bản ký và xác nhận HB-117 là hồ sơ bảo vệ quyết định. Chúng không thay thế việc kiểm tra sức chứa, lịch và các điều kiện còn lại tại lúc đăng ký.

## 4. Ba ranh giới không được đánh đồng

### 4.1. Ngoại lệ cá nhân không sửa chương trình chung

CNTT-K24 phiên bản 1.2 vẫn có quan hệ CS101 → CS201. Với sinh viên khác không có quyết định phù hợp, kiểm tra tiên quyết vẫn hoạt động bình thường.

Nếu nhà trường muốn thay quan hệ tiên quyết cho toàn khóa, đó là nghiệp vụ thay đổi chương trình hoặc chính sách có phạm vi khác. Không tạo hàng trăm ngoại lệ để che một thay đổi chung, cũng không sửa chương trình chung để thực hiện quyết định cho một người.

Nếu sinh viên chuyển sang chương trình khác, quyết định gắn với phiên bản 1.2 không tự động chuyển theo. Cần kiểm tra quy định chuyển tiếp và, nếu cần, xin quyết định điều chỉnh. Cùng một mã học phần xuất hiện ở hai chương trình chưa chứng minh hai ngoại lệ tương đương nhau.

### 4.2. Ngoại lệ đăng ký không công nhận kết quả

EX-117-01 chỉ làm cho một điều kiện đăng ký cụ thể không chặn giao dịch. Sau khi đăng ký CS201 thành công:

- Kết quả CS101 vẫn là 4,8 cho đến khi có kết quả chính thức mới.
- Tín chỉ CS101 chưa được tích lũy theo dữ kiện của bài.
- Việc thi lại hoặc học lại CS101 phải được xác định theo quy chế của MH, không suy ra từ quyết định CS201.
- Sinh viên chưa được coi là đã hoàn thành CS101 khi xét tốt nghiệp.
- Một học phần tiếp theo có tiên quyết CS101 không mặc nhiên được miễn.

Nếu nhà trường có quyết định công nhận tín chỉ từ một cơ sở khác, phải xử lý theo nghiệp vụ công nhận tín chỉ: học phần nguồn, học phần được công nhận, số tín chỉ, mức độ đáp ứng chương trình, cách thể hiện kết quả và hiệu lực. Không giả lập kết quả đó bằng cách bật ngoại lệ đăng ký.

### 4.3. Phê duyệt không đồng nghĩa thực hiện

Một quyết định có thể đã được phê duyệt nhưng chưa thể sử dụng vì:

- Chưa đến thời điểm có hiệu lực.
- Chưa có xác nhận HB-117.
- Lớp đích đã đủ sức chứa.
- Đã phát sinh trùng lịch.
- Đã dùng hết số lần cho phép.
- Quyết định đã bị thu hồi hoặc bị thay thế.

Ngược lại, một đăng ký đã được kích hoạt hợp lệ không tự mất hiệu lực chỉ vì hôm sau hết khoảng nhận đăng ký mới. Phải phân biệt **hạn sử dụng để tạo giao dịch** với **hiệu lực của kết quả giao dịch đã tạo**.

## 5. Mô tả phạm vi quyết định để có thể thi hành

### 5.1. Hồ sơ tối thiểu của một ngoại lệ

| Nhóm thông tin | Dữ liệu cần lưu | Mục đích kiểm soát |
|---|---|---|
| Định danh | Mã quyết định, số văn bản, phiên bản quyết định | Phân biệt văn bản gốc và các lần sửa đổi |
| Phạm vi tổ chức | Cơ sở đào tạo, đơn vị có thẩm quyền, loại hình đào tạo nếu liên quan | Tránh dùng quyết định của cơ sở khác hoặc hệ đào tạo khác |
| Người hưởng | Mã sinh viên và hồ sơ đào tạo liên quan | Không áp theo tên hoặc nhóm khóa |
| Chương trình | Mã chương trình, phiên bản, căn cứ gán chương trình | Xác định đúng nền quy tắc cần đối chiếu |
| Chính sách | Mã và phiên bản chính sách, mã quy tắc được miễn | Biết chính xác quyết định đang tác động điều gì |
| Hành động | Đăng ký, chuyển lớp, xét điều kiện hoặc hành động khác được nêu rõ | Ngăn quyền đăng ký lan thành quyền dự thi hoặc tốt nghiệp |
| Đối tượng | Học phần, kỳ học, các lớp được phép; phiên bản học phần khi cần | Ngăn dùng cho học phần hoặc kỳ khác |
| Giới hạn | Số lần sử dụng, điều kiện trước khi dùng, các loại trừ | Tránh quyền mở hoặc dùng nhiều lần |
| Thời gian | Ngày phê duyệt, bắt đầu, kết thúc, múi giờ | Không nhầm ngày ký với ngày hiệu lực |
| Thẩm quyền | Người đề nghị, người thẩm định, người phê duyệt và căn cứ ủy quyền tại thời điểm ký | Chứng minh người ký được phép phê duyệt loại này |
| Bằng chứng | Văn bản phê duyệt, lý do, hồ sơ học thuật, xác nhận điều kiện | Cho phép kiểm chứng sau này |
| Thi hành | Lần đăng ký đã sử dụng, thời điểm, kết quả, mã thao tác chống lặp | Nối quyết định với giao dịch thật |
| Thay đổi | Quyết định thay thế/thu hồi, lý do, người xử lý, thời điểm hiệu lực | Không ghi đè lịch sử |

Trong dữ liệu thực tế, không nhất thiết mọi thuộc tính phải nằm trong một bảng. Điều bắt buộc là truy nguyên được mối liên hệ và phiên bản đã dùng.

Không chỉ lưu một đường dẫn tài liệu rồi để nhân viên diễn giải lại mỗi lần đăng ký. Các điều khoản có tác dụng thi hành cần được cấu trúc hóa và kiểm tra khớp với văn bản đã ký. Nếu dữ liệu cấu trúc cho phép hai lần nhưng văn bản chỉ cho một lần, phải chặn sử dụng để làm rõ, không chọn bản dễ thi hành hơn.

### 5.2. Phạm vi quyền càng cụ thể càng dễ kiểm chứng

So sánh hai cách ghi:

**Không đủ rõ:** “Cho phép Linh học CS201 theo tình hình thực tế.”

**Có thể thi hành:** “Cho phép SV240117 thuộc CNTT-K24/1.2 tại MH không bị chặn bởi R-PREQ-07 khi kích hoạt một lần đăng ký CS201 ở HK1-2026-2027, trong CS201-L01 hoặc CS201-L02, với điều kiện HB-117 đã được xác nhận, trong khoảng hiệu lực nêu tại EX-117-01. Các điều kiện khác giữ nguyên.”

Nếu văn bản thật chỉ có câu thứ nhất, người phân tích không được tự viết thêm điều khoản thay người có thẩm quyền. Phải xác định nội dung cần bổ sung hoặc giải thích chính thức trước khi cấu hình.

### 5.3. Xử lý nhiều quyết định cùng áp dụng

Không mặc định “quyết định mới nhất thắng” hoặc “quyết định có lợi hơn cho sinh viên thắng”.

Cần làm rõ:

1. Văn bản mới có nói thay thế văn bản cũ không?
2. Hai quyết định có cùng hành động, học phần và kỳ học không?
3. Một quyết định cho phép còn quyết định kia đình chỉ việc thi hành hay không?
4. Người ký có cùng hoặc đúng cấp thẩm quyền không?
5. Chính sách MH quy định cách giải quyết xung đột thế nào?

Khi không có căn cứ xác định ưu tiên, hồ sơ phải vào trạng thái cần rà soát. Không lấy việc cả hai đều “đã phê duyệt” làm lý do áp dụng đồng thời.

## 6. Quyết định được miễn điều gì và không được miễn điều gì?

Bảng dưới là cách áp dụng **EX-117-01 theo MH-QCHV-2026.1**, không phải danh sách miễn trừ chung cho mọi trường.

| Kiểm tra tại lúc đăng ký CS201 | Kết quả của ngoại lệ | Cách xử lý |
|---|---|---|
| CS101 đã đạt theo R-PREQ-07 | Được phép không dùng kết quả chưa đạt để chặn | Ghi rõ kiểm tra này được đáp ứng nhờ EX-117-01 |
| Sinh viên đúng SV240117 | Không được miễn | Không khớp thì không áp dụng quyết định |
| Đúng chương trình CNTT-K24/1.2 | Không được miễn | Chuyển chương trình phải được rà soát |
| Đúng kỳ HK1-2026-2027 | Không được miễn | Kỳ sau cần căn cứ khác |
| HB-117 đã xác nhận | Không được miễn | Chưa có thì chưa đủ điều kiện thi hành |
| Sức chứa lớp | Không được miễn | Hết chỗ thì không kích hoạt đăng ký |
| Trùng lịch học | Không được miễn | Từ chối lớp gây trùng lịch hoặc chọn lớp khác hợp lệ |
| Thứ tự danh sách chờ | Không được miễn | Không tự đưa sinh viên vượt người đứng trước |
| Các chặn đăng ký khác còn hiệu lực | Không được miễn | Vẫn kiểm tra theo đúng chính sách của MH |
| Đủ điều kiện dự thi | Ngoài phạm vi | Xét theo quy tắc dự thi và lần thi tương ứng |
| CS101 có được tích lũy hay không | Ngoài phạm vi | Theo kết quả chính thức hoặc quyết định công nhận riêng |
| Đủ điều kiện tốt nghiệp | Ngoài phạm vi | Đánh giá toàn bộ chương trình, không dùng ngoại lệ đăng ký thay thế |

Nếu cơ sở đào tạo có loại ngoại lệ khác cho trùng lịch hoặc điều chỉnh sĩ số, phải xác định quy trình, thẩm quyền và chính sách riêng. Không suy từ sự tồn tại của loại ngoại lệ khác rằng EX-117-01 có quyền đó. Việc tăng sức chứa cần được phê duyệt và cập nhật đúng quy trình trước khi xử lý chỗ, thay vì dùng một cờ cá nhân để làm số đăng ký vượt giới hạn.

## 7. Vòng đời hồ sơ: tách phê duyệt, hiệu lực và sử dụng

### 7.1. Yêu cầu đề nghị và quyết định đã ban hành là hai đối tượng khác nhau

Luồng đề nghị có thể gồm:

**Nháp → Gửi thẩm định → Bổ sung hồ sơ → Chờ phê duyệt → Được duyệt hoặc Bị từ chối.**

“Được duyệt” phải dẫn tới một quyết định có căn cứ, không chỉ là thay nhãn của phiếu đề nghị. Hồ sơ bị từ chối không tạo quyền; hồ sơ đang thẩm định cũng không tạo quyền tạm thời trừ khi có một cơ chế tạm thời được chính sách cho phép và phê duyệt riêng.

### 7.2. Không dùng một trạng thái duy nhất cho mọi ý nghĩa

Nên phân biệt ít nhất ba chiều:

| Chiều theo dõi | Ví dụ giá trị | Câu hỏi được trả lời |
|---|---|---|
| Trạng thái văn bản | Đã ban hành, bị thu hồi, bị thay thế | Văn bản còn là căn cứ được phép sử dụng không? |
| Điều kiện thi hành tại thời điểm xét | Chưa đến hạn, trong hạn, hết hạn, thiếu điều kiện, không khớp phạm vi | Tại lúc này có thể dùng cho hành động cụ thể không? |
| Mức sử dụng | Chưa dùng, đang giữ quyền tạm thời, đã gắn với đăng ký thành công | Quyền hạn chế số lần còn khả dụng không? |

“Đã dùng” không đồng nghĩa “không còn cần lưu quyết định”. Đăng ký, kiểm tra và khiếu nại về sau vẫn phải truy được văn bản đã làm căn cứ.

Nếu cần giữ quyền tạm thời trong quy trình nhiều bước, phải quy định rõ điểm bắt đầu giữ, thời gian hết giữ và việc giải phóng khi thất bại. Một lần gửi yêu cầu, một lượt vào trang đăng ký hoặc việc xếp danh sách chờ không phải một lần đăng ký thành công.

### 7.3. Điểm tiêu thụ quyền trong ví dụ

Với EX-117-01:

- Kiểm tra thử điều kiện: không tiêu thụ quyền.
- Thêm vào danh sách chờ: không tiêu thụ quyền, cũng không bảo đảm sau này còn đủ điều kiện.
- Đăng ký bị từ chối do hết chỗ hoặc trùng lịch: không tiêu thụ quyền.
- Kích hoạt thành công một lần đăng ký CS201: tiêu thụ một quyền.
- Gửi lại cùng yêu cầu do mất phản hồi: trả lại kết quả giao dịch cũ, không tiêu thụ thêm.
- Hủy lần đăng ký đã thành công: giữ lịch sử đã sử dụng; không tự trả quyền.

Chuyển từ L01 sang L02 sau khi đã đăng ký cần được xác định là chuyển lớp trong cùng lần đăng ký hay hủy và tạo lần đăng ký mới theo mô hình của MH. Không thể chỉ nhìn nút trên màn hình. Theo EX-117-01, không được tạo lần kích hoạt thứ hai bằng cách hủy rồi đăng ký lại; nếu chính sách chuyển lớp cho phép giữ nguyên lần đăng ký thì vẫn phải kiểm tra lịch, chỗ và phạm vi hai lớp.

## 8. Thi hành ngoại lệ trong đăng ký học phần

### 8.1. Trình tự nghiệp vụ

Khi SV240117 yêu cầu vào CS201-L01:

1. Xác định hồ sơ đào tạo, kỳ học và chương trình đang áp dụng có hiệu lực cho yêu cầu.
2. Xác định bộ quy tắc của MH-QCHV-2026.1 áp dụng tại thời điểm xử lý; không lấy quy chế của trường khác hoặc phiên bản chưa áp dụng.
3. Kiểm tra kết quả chính thức và kết quả công nhận có hiệu lực. Nếu CS101 đã đạt hợp lệ, xử lý theo đường đăng ký thông thường; không cần tiêu thụ ngoại lệ không còn cần thiết.
4. Nếu R-PREQ-07 chưa đạt, tìm quyết định cá nhân đúng phạm vi. Kiểm tra văn bản, thẩm quyền, khoảng hiệu lực, điều kiện HB-117, số lần còn lại và xung đột quyết định.
5. Ghi nhận chỉ R-PREQ-07 được xử lý theo EX-117-01. Tiếp tục các kiểm tra còn lại.
6. Tại thời điểm chốt, xác nhận lại những dữ kiện có thể thay đổi: quyết định chưa bị thu hồi, còn quyền sử dụng, còn chỗ, không phát sinh đăng ký khác gây trùng lịch và còn trong khoảng nhận kích hoạt.
7. Chốt nhất quán lần đăng ký, suất học và liên kết sử dụng ngoại lệ. Nếu thất bại thì không để lại một nửa kết quả.
8. Trả kết quả rõ ràng và lưu căn cứ xét: phiên bản chương trình, chính sách, quy tắc gốc, quyết định ngoại lệ và giao dịch được tạo.

```mermaid
flowchart TD
    A["Nhận yêu cầu đăng ký CS201"] --> B["Xác định hồ sơ, CNTT-K24/1.2 và MH-QCHV-2026.1"]
    B --> C{"CS101 đã đạt chính thức hoặc được công nhận hợp lệ?"}
    C -->|Có| D["Đi theo quy tắc thông thường, không dùng ngoại lệ"]
    C -->|Chưa| E{"EX-117-01 khớp phạm vi, còn hạn, còn quyền và HB-117 đã xác nhận?"}
    E -->|Không| F["Không kích hoạt, lưu đúng lý do và không tiêu thụ quyền"]
    E -->|Có| G["Chỉ xử lý khác R-PREQ-07"]
    D --> H{"Lịch, sức chứa, thứ tự chờ và chặn khác đều đạt?"}
    G --> H
    H -->|Không| F
    H -->|Có| I["Xác nhận lại dữ kiện thay đổi tại điểm chốt"]
    I --> J{"Chốt nhất quán suất, đăng ký và quyền nếu có sử dụng?"}
    J -->|Thành công| K["Trả mã lần đăng ký và lưu căn cứ tại thời điểm chốt"]
    J -->|Thất bại| F
```

Đường thông thường vẫn phải xét mọi điều kiện đăng ký khác; đường ngoại lệ chỉ thay kết quả xử lý R-PREQ-07. Nếu dữ kiện thay đổi tại điểm chốt, không hoàn tất dựa trên kết quả kiểm tra cũ và không để lại đăng ký hoặc tiêu thụ quyền một phần.

Một ngoại lệ hợp lệ nhưng còn điều kiện khác chưa đạt phải cho kết quả như: “Quyết định EX-117-01 phù hợp với điều kiện tiên quyết; chưa thể đăng ký CS201-L01 do trùng lịch.” Không nên trả thông báo “Bạn không có ngoại lệ” hoặc “Không đủ tiên quyết” khi nguyên nhân thật là lịch.

### 8.2. Tranh suất cuối

Giả sử CS201-L01 có sức chứa 40 và đang có 39 đăng ký có hiệu lực. Linh và một sinh viên khác cùng gửi yêu cầu cho suất cuối.

Ngoại lệ tiên quyết không trao cho Linh một suất riêng. Kết quả phải bảo đảm:

- Tối đa một trong hai yêu cầu được kích hoạt cho chỗ còn lại.
- Số đăng ký có hiệu lực không vượt 40.
- Quy tắc ưu tiên/xếp hàng của MH được giữ nguyên.
- Nếu Linh không nhận được chỗ, EX-117-01 chưa bị tiêu thụ bởi một giao dịch thất bại.
- Nếu Linh nhận được chỗ, liên kết sử dụng quyết định chỉ ghi một lần.

Đây là yêu cầu nhất quán nghiệp vụ, không phải yêu cầu chọn một công nghệ khóa dữ liệu cụ thể. Người phân tích phải chỉ ra trạng thái không được xuất hiện: **lớp đã đủ chỗ nhưng có thêm một đăng ký, hoặc quyền đã bị trừ mà đăng ký không tồn tại**.

### 8.3. Danh sách chờ không giữ nguyên điều kiện mãi mãi

Nếu CS201-L01 đã đủ 40 chỗ, Linh có thể vào danh sách chờ theo R-WAIT-03. Khi có chỗ:

- Kiểm tra quyền được gọi theo thứ tự danh sách.
- Kiểm tra lại điều kiện tại thời điểm kích hoạt, không chỉ dùng ảnh chụp lúc vào hàng chờ.
- Nếu đã hết hạn EX-117-01 nhưng CS101 nay đã đạt chính thức, có thể xử lý theo điều kiện thông thường trong giới hạn thời gian đăng ký của MH.
- Nếu đã hết hạn EX-117-01 và CS101 vẫn chưa đạt, không tự gia hạn ngoại lệ.
- Nếu quyền đã được dùng để đăng ký lớp L02, không dùng lại quyết định để kích hoạt thêm L01.

Cần chốt với MH cách xử lý người chưa đủ điều kiện khi đến lượt: thời gian phản hồi, bảo lưu vị trí hay chuyển người kế tiếp, và cách thông báo. Bài này không tự giả định quy tắc đó. Dù chọn phương án nào, không được giữ vô thời hạn suất cuối mà không có căn cứ.

### 8.4. Yêu cầu gửi lặp và hai lớp cùng lúc

Hai trình duyệt có thể cùng gửi đăng ký L01 và L02. Mỗi yêu cầu riêng lẻ đều nhìn thấy “chưa dùng quyền”, nhưng cả hai không được cùng thành công với EX-117-01.

Cần bảo vệ đồng thời hai giới hạn:

- Một quyền của quyết định chỉ gắn với một lần kích hoạt thành công.
- Sinh viên không có hai đăng ký có hiệu lực cho cùng học phần, cùng kỳ khi chính sách của MH cấm điều đó.

Khóa chống gửi lặp giúp nhận ra cùng một thao tác được gửi lại; nó không thay thế kiểm soát giới hạn nghiệp vụ khi sinh viên gửi hai thao tác khác nhau.

## 9. Học lại, phúc khảo và công nhận tín chỉ có thể làm thay đổi căn cứ

### 9.1. Phúc khảo

Ở thời điểm đăng ký, CS101 có điểm chính thức 4,8 nên EX-117-01 có thể cần được sử dụng. Sau đó có ba tình huống khác nhau:

| Tình huống | Hướng xử lý |
|---|---|
| Kết quả phúc khảo chưa được phê duyệt/công bố theo quy trình | Không dùng điểm dự kiến thay điểm chính thức |
| Điểm chính thức mới là 5,3 trước khi chốt đăng ký | Kiểm tra lại tiên quyết; nếu đã đạt và không cần ngoại lệ thì đăng ký theo đường thông thường |
| Điểm chính thức mới là 5,3 sau khi đã đăng ký bằng ngoại lệ | Cập nhật kết quả học tập đúng quy trình; giữ lịch sử rằng tại lúc đăng ký đã dùng EX-117-01 |

Việc phúc khảo không tạo một lần đăng ký mới và không mặc nhiên là một lần thi mới; đó là xử lý xem xét lại kết quả của lần thi liên quan. Mọi thay đổi điểm phải gắn đúng lần thi và lần đăng ký.

Nếu kết quả phúc khảo vẫn không đạt, EX-117-01 cũng không tự mở rộng. Nghĩa vụ hoàn thành CS101, phương án học lại hoặc thi lại và cách tính điểm vẫn theo MH-QCHV-2026.1 cùng các quy định áp dụng liên quan.

### 9.2. Học lại và lần thi

Giả sử Linh đăng ký học lại CS101. Đó là lần đăng ký khác với lần trước, không phải sửa nhãn của lần cũ thành “đang học”.

Cần giữ được:

- Lần đăng ký CS101 trước, các lần thi và kết quả liên quan.
- Lần đăng ký học lại CS101, lớp học phần, kỳ học và các lần thi mới.
- Quy tắc chọn kết quả để tính tích lũy theo chính sách của MH.
- Lần đăng ký CS201 đã được phép nhờ EX-117-01.

EX-117-01 không tự cho phép Linh dự thi CS201 nếu thiếu điều kiện chuyên cần, đánh giá quá trình hoặc điều kiện khác theo chính sách áp dụng. Nó cũng không cấp thêm một lần thi CS101. Nếu cần ngoại lệ ở khâu dự thi, phải có căn cứ được phép cho đúng hành động đó.

### 9.3. Công nhận tín chỉ

Nếu có quyết định công nhận kết quả CS101 từ quá trình học trước:

1. Xác minh quyết định công nhận đã có hiệu lực cho hồ sơ của Linh.
2. Kiểm tra ánh xạ với CS101 trong CNTT-K24/1.2, không chỉ khớp tên học phần.
3. Kiểm tra kết quả đó có đáp ứng R-PREQ-07 theo chính sách của MH hay chỉ được tính vào một nhóm tín chỉ.
4. Không cộng trùng tín chỉ từ kết quả học nội bộ và kết quả được công nhận.
5. Giữ căn cứ công nhận riêng, không gộp vào EX-117-01.

Một học phần được công nhận để tích lũy tự chọn chưa chắc đáp ứng tiên quyết của CS201. Điều đó phụ thuộc quyết định ánh xạ và chính sách cụ thể, không thể suy chỉ từ việc “đã có đủ số tín chỉ”.

## 10. Sửa đổi, thu hồi và ảnh hưởng sau khi đã sử dụng

### 10.1. Không sửa đè quyết định đã thi hành

Nếu nhà trường muốn kéo dài thời hạn hoặc thêm một lớp được phép, cần lưu quyết định điều chỉnh/thay thế, phạm vi thay đổi và thời điểm hiệu lực. Không sửa bản cũ để làm như điều khoản mới đã tồn tại ở thời điểm đăng ký trước đó.

Lịch sử phải trả lời được:

- Lúc giao dịch xảy ra, văn bản nào có hiệu lực?
- Bộ phận nào đã xác nhận điều kiện?
- Dữ kiện tiên quyết nào được dùng?
- Quyền được sử dụng theo phiên bản quyết định nào?
- Về sau văn bản thay đổi như thế nào?

### 10.2. Thu hồi trước và sau khi chốt

| Thời điểm thu hồi | Nguyên tắc xử lý |
|---|---|
| Trước khi yêu cầu đăng ký bắt đầu | Không cho sử dụng quyết định đã bị thu hồi |
| Trong lúc yêu cầu đang xử lý, trước điểm chốt | Kiểm tra tại điểm chốt để không hoàn tất bằng quyền không còn hợp lệ |
| Sau khi đăng ký đã được chốt hợp lệ | Đưa hồ sơ vào quy trình đánh giá ảnh hưởng theo căn cứ thu hồi; không tự xóa đăng ký và kết quả |
| Quyết định thu hồi có nội dung tác động tới giao dịch trước | Chuyển xử lý đúng thẩm quyền, phạm vi và quy trình được quy định; lưu cả căn cứ lẫn hành động khắc phục |

Thu hồi quyết định không phải một lệnh kỹ thuật đơn giản “xóa mọi thứ có liên quan”. Sinh viên có thể đã học, đóng học phí, được xếp lịch thi hoặc nhận kết quả. Cần đánh giá ảnh hưởng tới các đối tượng đó và quyền khiếu nại theo quy định của MH.

Không tự động xóa điểm, hoàn tiền hoặc chuyển người khác vào chỗ đã có người học chỉ vì quyết định ngoại lệ đổi trạng thái. Mỗi hành động cần có căn cứ và quy trình tương ứng.

### 10.3. Hết hạn sau khi đăng ký

Nếu Linh đăng ký hợp lệ vào ngày 11/09 và EX-117-01 hết khoảng sử dụng ngày 15/09, không vì thế mà hủy đăng ký vào ngày 16/09. Trong ví dụ, hạn này chỉ giới hạn tạo lần kích hoạt mới.

Nếu một loại quyết định thực tế quy định khác, chẳng hạn quyền học tạm thời chấm dứt khi không bổ sung hồ sơ trước mốc nhất định, phải mô tả điều kiện hậu kiểm và cách xử lý riêng. Không mang cách hiểu của EX-117-01 sang mọi loại quyết định.

## 11. Truy vết, phân quyền và thông tin sinh viên nhìn thấy

### 11.1. Dấu vết cần phục dựng được một lần xử lý

Một bản ghi thi hành nên cho phép tra lại:

- Sinh viên, hồ sơ đào tạo, chương trình áp dụng và phiên bản.
- Học phần, lớp học phần, kỳ học và lần đăng ký.
- Thời điểm đánh giá, thời điểm chốt, múi giờ.
- Chính sách và quy tắc gốc được áp dụng.
- Kết quả kiểm tra thông thường, điều kiện được miễn và quyết định làm căn cứ.
- Xác nhận điều kiện trước khi dùng, người xác nhận và thời điểm.
- Kết quả thành công hoặc nguyên nhân không thực hiện.
- Mã thao tác để nhận biết gửi lặp, liên kết tới thay đổi/thu hồi về sau.

Với giao dịch thất bại, cũng cần dấu vết đủ giải thích vì sao không tiêu thụ quyền hoặc vì sao quyền giữ tạm được giải phóng. Không chỉ ghi một dòng “có lỗi”.

### 11.2. Tách quyền đề nghị, phê duyệt và thi hành

Nhân viên có quyền đăng ký thay sinh viên không đương nhiên có quyền phê duyệt ngoại lệ. Người xử lý hồ sơ không được tự tăng số lần sử dụng để hoàn thành thao tác.

Những thao tác nhạy cảm như thay phạm vi, xác nhận thay thế văn bản hoặc thu hồi cần được phân quyền theo cơ cấu của MH. Việc kiểm tra thẩm quyền người ký phải xét tại thời điểm ký, bao gồm căn cứ ủy quyền nếu có; người đó đổi vị trí về sau không tự làm mất hiệu lực mọi quyết định cũ.

### 11.3. Thông báo đủ dùng, không công khai lý do nhạy cảm

Sinh viên cần biết phạm vi được phép, việc cần làm, hạn sử dụng và lý do chưa thể đăng ký. Ví dụ:

> EX-117-01 cho phép bạn đăng ký CS201 trong HK1-2026-2027 mà không bị chặn bởi điều kiện CS101. CS201-L01 hiện đã đủ chỗ. Bạn có thể chọn lớp khác hợp lệ hoặc tham gia danh sách chờ theo quy định. Quyết định chưa được sử dụng.

Không hiển thị lý do cá nhân hoặc hồ sơ hỗ trợ của Linh trên danh sách lớp công khai. Bộ phận học vụ, bộ phận xét điều kiện và giảng viên chỉ được xem phần thông tin cần cho nhiệm vụ theo phân quyền. Dòng chữ “được đặc cách” không đủ chính xác để thay thông tin nghiệp vụ và có thể tiết lộ không cần thiết.

## 12. Các tình huống kiểm chứng cần có

Bảng này kiểm chứng phạm vi EX-117-01, không thay vòng QA học thuật của toàn module.

| Tình huống | Kết quả mong đợi |
|---|---|
| Đúng sinh viên, chương trình, kỳ; HB-117 đã xác nhận; trong hạn; lớp có chỗ; không trùng lịch | Được kích hoạt một lần đăng ký, lưu liên kết EX-117-01 |
| Sinh viên cùng khóa nhưng khác mã dùng số quyết định | Không áp dụng quyết định |
| SV240117 đã chuyển chương trình và quyết định chưa được điều chỉnh | Không tự chuyển ngoại lệ sang chương trình mới; chuyển rà soát căn cứ |
| Đúng điều kiện tiên quyết được miễn nhưng lớp trùng lịch | Không đăng ký lớp đó; không tiêu thụ quyền |
| Lớp đầy, sinh viên vào danh sách chờ | Không tạo đăng ký có hiệu lực; chưa tiêu thụ quyền |
| Có một suất cuối và hai người cùng yêu cầu | Chỉ một người được nhận suất theo quy tắc; không vượt sức chứa |
| L01 và L02 được yêu cầu đồng thời bằng cùng quyết định | Không có hai lần kích hoạt thành công bằng một quyền |
| Đăng ký thành công nhưng phản hồi bị mất; người dùng gửi lại | Trả kết quả cũ cho thao tác lặp; không tạo đăng ký thứ hai |
| Yêu cầu chốt đúng 17:00 ngày 15/09/2026 | Không cho sử dụng mới EX-117-01 |
| Đã xếp hàng chờ trước hạn, được gọi sau hạn, CS101 vẫn chưa đạt | Không kích hoạt chỉ dựa vào điều kiện đã kiểm tra lúc vào hàng |
| CS101 đã đạt chính thức trước khi chốt và đủ mọi điều kiện khác | Đăng ký theo quy tắc thông thường; không dùng quyền ngoại lệ không cần thiết |
| Quyết định bị thu hồi trước điểm chốt | Không hoàn tất giao dịch bằng quyết định đó |
| Đăng ký thành công rồi sinh viên hủy | Giữ lịch sử đã sử dụng, không tự phục hồi quyền theo EX-117-01 |
| Hết khoảng dùng quyết định sau một đăng ký hợp lệ | Không tự hủy đăng ký đã có |
| Dùng EX-117-01 để yêu cầu công nhận tín chỉ CS101 hoặc dự thi | Không suy quyền ngoài phạm vi; xử lý theo quy trình tương ứng |
| Dữ liệu cấu trúc cho hai lần nhưng văn bản ký cho một lần | Chặn thi hành và làm rõ sai lệch; không tự chọn dữ liệu thuận lợi |

Khi trao đổi với cơ sở đào tạo thật, cần bổ sung các ca theo chính sách riêng: chuyển hệ, bảo lưu, học cùng nhiều chương trình, thay mã học phần, thay lịch sau đăng ký, quyết định hồi tố hoặc điều kiện hậu kiểm. Không tự đưa chúng vào phạm vi quyền khi văn bản chưa quy định.

## Sản phẩm mẫu: hồ sơ thi hành EX-117-01 đầu-cuối

Đây là **một ảnh chụp tình huống độc lập**, không cộng dồn với các nhánh thực hành bên dưới. Tại 10:00 ngày 11/09/2026, UTC+07:00, SV240117 vẫn theo AP-117 và CNTT-K24/1.2; CS101 có điểm chính thức 4,8; HB-117 đã được xác nhận. EX-117-01 đã ban hành hợp lệ, chưa bị thu hồi/thay thế, chưa được sử dụng. Đợt đăng ký của MH đang mở; CS201-L01 có 39/40 chỗ, không trùng lịch; không có chặn học phí hoặc chặn đăng ký khác, không có người chờ có quyền ưu tiên trước theo R-WAIT-03. Linh gửi yêu cầu với mã thao tác OP-117-01. Các mã đầu ra dưới đây cũng là mã minh họa.

### Bộ quy tắc thi hành dùng cho tình huống

| Mã | Điều kiện kiểm tra | Kết quả bắt buộc |
|---|---|---|
| KT-01 | Hồ sơ đào tạo và phạm vi quyết định không khớp | Không dùng EX-117-01; không suy phạm vi từ tên hoặc cùng khóa |
| KT-02 | CS101 đã đáp ứng R-PREQ-07 bằng căn cứ chính thức hợp lệ | Xét đăng ký thông thường; không tiêu thụ ngoại lệ không cần thiết |
| KT-03 | CS101 chưa đạt; EX-117-01 đúng phạm vi, còn hạn, còn quyền; HB-117 đã xác nhận | Chỉ cho R-PREQ-07 đi tiếp nhờ ngoại lệ; chưa tạo đăng ký ở bước này |
| KT-04 | Một chặn còn lại không đạt hoặc quyết định không còn hợp lệ tại điểm chốt | Không kích hoạt; không trừ quyền; giải phóng giữ tạm nếu có |
| KT-05 | Mọi điều kiện đạt và yêu cầu giành được suất hợp lệ tại điểm chốt | Tạo một lần đăng ký, nhận một suất và ghi một lần sử dụng quyết định nhất quán |
| KT-06 | Nhận lại cùng OP-117-01 sau khi đã chốt | Trả kết quả đã lưu; không tạo lần đăng ký, suất hoặc lần sử dụng mới |

### Kết quả thi hành hoàn chỉnh

Với dữ kiện trên và không có thay đổi trước điểm chốt, KT-03 rồi KT-05 được áp dụng. Hồ sơ kết quả phải biểu diễn đầy đủ các liên kết sau, không chỉ có nhãn “đã đặc cách”:

| Thành phần đầu ra | Giá trị sau khi chốt thành công |
|---|---|
| Thao tác và kết quả | OP-117-01, kích hoạt thành công lúc 10:00 ngày 11/09/2026, UTC+07:00 |
| Người và chương trình | MH; SV240117; AP-117; CNTT-K24/1.2 |
| Chính sách và kiểm tra gốc | MH-QCHV-2026.1; R-PREQ-07 chưa đạt vì CS101 chính thức là 4,8 |
| Căn cứ xử lý khác | EX-117-01, văn bản/phiên bản đã đối chiếu tại lúc chốt; HB-117 đã xác nhận; chỉ miễn chặn R-PREQ-07 |
| Các kiểm tra giữ nguyên | R-TIME-02 đạt; R-CAP-01 còn một suất trước chốt; R-WAIT-03 không có ưu tiên trước; các chặn khác đều đạt |
| Lần đăng ký | REG-117-201-01; CS201; CS201-L01; HK1-2026-2027; có hiệu lực |
| Sức chứa và sử dụng quyền | CS201-L01 thành 40/40; một liên kết EX-117-01 → REG-117-201-01; quyền còn lại bằng 0 |
| Kết quả học tập không bị đổi | CS101 vẫn 4,8, chưa tích lũy theo dữ kiện; không tạo thêm lần thi, không tự cấp điều kiện dự thi CS201 |
| Thông báo cho Linh | “Đã đăng ký CS201-L01, mã REG-117-201-01. EX-117-01 đã được sử dụng cho lần đăng ký này; nghĩa vụ hoàn thành CS101 vẫn giữ nguyên.” |

Ba điểm thiết kế cần giải thích:

1. **Nối quyết định tới lần đăng ký, không chỉ tới học phần:** CS201 có nhiều lớp và có thể được học lại ở kỳ khác; mã lần đăng ký xác định đúng giao dịch đã dùng quyền một lần.
2. **Lưu căn cứ tại thời điểm chốt:** Điểm CS101, quyết định hoặc chương trình có thể thay đổi về sau. Lưu liên kết phiên bản và kết quả xét giúp giải thích vì sao giao dịch ngày 11/09 hợp lệ mà không viết lại quá khứ.
3. **Chốt quyền cùng suất và đăng ký:** “Trừ quyền trước, tạo đăng ký sau” có thể làm Linh mất quyền khi tranh suất thất bại. Kết quả nghiệp vụ phải đồng bộ; cách thực hiện kỹ thuật không thuộc phạm vi bài này.

Nhánh biên và tiêu chí nghiệm thu đi kèm:

- **AC-01, tranh suất:** Given cùng ảnh chụp 39/40 và hai yêu cầu đủ điều kiện, When hai yêu cầu chốt cạnh tranh, Then chỉ một yêu cầu nhận suất và sĩ số tối đa 40; nếu Linh thua suất thì không có REG-117-201-01 và EX-117-01 vẫn chưa dùng.
- **AC-02, mất phản hồi:** Given OP-117-01 đã chốt thành công nhưng phản hồi bị mất, When Linh gửi lại cùng thao tác, Then trả REG-117-201-01 đã có; sĩ số vẫn 40 và số lần dùng vẫn là một.
- **AC-03, thu hồi trong lúc xử lý:** Given kiểm tra ban đầu hợp lệ, When EX-117-01 bị thu hồi có hiệu lực trước điểm chốt, Then không kích hoạt nhờ quyết định đó, không để lại suất hoặc tiêu thụ quyền một phần.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Bật cờ “bỏ qua mọi điều kiện” trên SV240117 | Trộn ngoại lệ tiên quyết với quyền vượt lịch, sức chứa và học phí | Sai: bỏ toàn bộ chặn. Đúng: chỉ xử lý R-PREQ-07 bằng EX-117-01, vẫn xét từng chặn còn lại |
| Dùng quyết định cho mọi sinh viên CNTT-K24 hoặc tự chuyển sang phiên bản mới | Lấy khóa hoặc mã học phần thay phạm vi hồ sơ; người không được phê duyệt cũng có quyền | Đối chiếu MH, SV240117, AP-117, CNTT-K24/1.2 và hành động; đổi chương trình thì rà soát căn cứ trước |
| Đánh dấu đã dùng ngay khi vào danh sách chờ | Nhầm đề nghị với kích hoạt; sinh viên mất quyền dù chưa có chỗ | Chỉ ghi sử dụng khi đăng ký có hiệu lực đã chốt; lưu vị trí chờ riêng và xét lại điều kiện khi gọi |
| Chốt hai lớp vì cả hai yêu cầu đều thấy “chưa dùng” | Kiểm tra độc lập không bảo vệ giới hạn chung; một quyết định bị dùng hai lần | Nghiệm thu ca hai yêu cầu khác nhau: tối đa một lần kích hoạt bằng EX-117-01; chống gửi lặp chỉ xử lý cùng thao tác |
| Xem điểm phúc khảo dự kiến hoặc ba tín chỉ tự chọn là đã đạt CS101 | Nhầm tín hiệu chờ xử lý với căn cứ chính thức và ánh xạ tiên quyết | Chỉ dùng kết quả đã công bố hợp lệ hoặc quyết định công nhận đáp ứng CS101/R-PREQ-07; không tự đổi điểm hoặc ánh xạ |
| Hết hạn hoặc thu hồi là xóa đăng ký và điểm đã phát sinh | Nhầm hạn tạo giao dịch với hiệu lực giao dịch, làm mất lịch sử và ảnh hưởng học phí/thi | Giữ căn cứ tại lúc chốt; sau thu hồi đưa vào đánh giá ảnh hưởng đúng thẩm quyền, không xóa dây chuyền |
| Sửa văn bản cũ để kéo dài hạn rồi dùng như căn cứ từ đầu | Mất phiên bản khiến không thể giải thích giao dịch quá khứ | Lưu quyết định điều chỉnh/thay thế với hiệu lực riêng; kiểm tra lại ở điểm chốt, kể cả đúng mốc cuối không bao gồm |

## Bài thực hành

Tiếp tục dùng MH-QCHV-2026.1, CNTT-K24/1.2 và EX-117-01. Dữ kiện chung tại 10:00 ngày 11/09/2026, UTC+07:00:

- HB-117 đã được xác nhận, quyết định còn hợp lệ và chưa được sử dụng.
- Điểm chính thức CS101 vẫn là 4,8; phúc khảo chưa có kết quả chính thức mới.
- CS201-L01 có 40/40 chỗ, không trùng lịch với Linh.
- CS201-L02 có 29/30 chỗ, nhưng trùng lịch với một lớp Linh đang đăng ký có hiệu lực.
- AP-117 vẫn gán CNTT-K24/1.2 cho Linh; đợt đăng ký đang mở và các chặn khác ngoài những chặn đã nêu đều đạt.

Bốn bài dưới đây **độc lập**, mỗi bài bắt đầu từ dữ kiện chung rồi chỉ thay đổi điều nêu trong đề; không cộng dồn kết quả giữa các bài. Các nhãn nhánh A–D giữ lại để đối chiếu với tình huống gốc.

1. **Cơ bản: phúc khảo chính thức (nhánh C).** Trước khi xử lý yêu cầu, điểm phúc khảo CS101 được công bố chính thức thành 5,3; L01 vẫn đầy, L02 vẫn trùng lịch. Lập bảng cho hai lớp gồm: căn cứ tiên quyết, chặn còn lại, có kích hoạt ngay không và có sử dụng EX-117-01 không. Viết một thông báo ngắn phân biệt lý do chặn với kết quả tiên quyết và nêu căn cứ tích lũy CS101.
2. **Biên thời gian: gọi danh sách chờ sau hạn (nhánh A).** Linh vào danh sách chờ L01; ngày 16/09 có chỗ trống và đến lượt Linh. Giả sử đợt đăng ký thông thường của MH vẫn cho phép kích hoạt ngày đó, lịch vẫn không trùng và CS101 vẫn 4,8. Lập hai dòng kết quả tại lúc vào hàng và lúc được gọi, gồm trạng thái đăng ký, trạng thái dùng quyền và nguyên nhân. Ghi rõ điều chưa đủ dữ kiện để quyết định về vị trí chờ; viết thông báo cho Linh.
3. **Ngoại lệ học thuật: công nhận chưa đúng ánh xạ (nhánh D).** Linh xuất trình quyết định công nhận ba tín chỉ tự chọn từ học phần X nhưng không có ánh xạ X đáp ứng CS101 hoặc R-PREQ-07; L01 vẫn đầy, L02 vẫn trùng lịch. Viết kết luận riêng cho tích lũy tự chọn, tiên quyết CS201 và quyền đăng ký theo EX-117-01. Nêu bằng chứng còn thiếu để dùng kết quả công nhận làm căn cứ tiên quyết; viết thông báo không đánh đồng “có tín chỉ” với “đã đạt CS101”.
4. **Tổng hợp: tranh suất cuối sau khi gỡ trùng lịch (nhánh B).** Linh đã hủy hợp lệ lớp gây trùng lịch L02 trước khi gửi yêu cầu; một sinh viên khác đủ mọi điều kiện đồng thời xin suất cuối L02. Thiết kế hai tiêu chí Given–When–Then cho Linh nhận suất/thua suất và một tiêu chí gửi lại cùng thao tác sau khi thành công. Liệt kê dữ kiện đầu ra phải lưu nếu thành công, trạng thái quyền mỗi trường hợp, một thông báo khi thua suất và kết luận liệu EX-117-01 có tự tích lũy CS101 không.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án cho 4 bài thực hành</summary>

1. **Nhánh C:** Điểm chính thức 5,3 đáp ứng ngưỡng đạt CS101 trong bộ dữ kiện, nên cả hai yêu cầu đi theo đường thông thường, không dùng EX-117-01. L01 vẫn chặn bởi sức chứa; L02 vẫn chặn bởi trùng lịch, nên chưa lớp nào kích hoạt ngay. Thông báo: “CS101 đã đạt theo kết quả phúc khảo chính thức. L01 đã đầy, L02 trùng lịch; EX-117-01 chưa được sử dụng.” Việc ghi nhận tích lũy CS101 được xử lý theo kết quả chính thức và quy chế, không phải nhờ EX-117-01; có kết quả đạt không làm mất các chặn còn lại.
2. **Nhánh A:** Khi vào hàng chờ, chưa có đăng ký có hiệu lực và chưa dùng quyền. Ngày 16/09, dù có chỗ và đến lượt, quyết định đã hết khoảng dùng còn CS101 chưa đạt, nên không kích hoạt bằng EX-117-01 và vẫn chưa tiêu thụ quyền. Việc đợt đăng ký chung còn mở không kéo dài quyết định cá nhân. Cách xử lý vị trí chờ theo R-WAIT-03 cần được MH quy định: chưa đủ dữ kiện để tự kết luận giữ vị trí, loại khỏi hàng hay chuyển người kế tiếp. Thông báo: “Đã có chỗ khi đến lượt bạn nhưng EX-117-01 đã hết hạn sử dụng và CS101 chưa đạt; chưa thể kích hoạt đăng ký. Quyền ngoại lệ chưa bị sử dụng.”
3. **Nhánh D:** Ba tín chỉ chỉ được ghi nhận theo phạm vi tự chọn trong quyết định công nhận, không cộng thêm một lần cho CS101. Chưa có ánh xạ đáp ứng CS101/R-PREQ-07 nên không được coi CS101 đã đạt tiên quyết. EX-117-01 vẫn có thể xử lý riêng R-PREQ-07 trong phạm vi đã duyệt, nhưng L01 đầy và L02 trùng lịch vẫn chặn nên chưa kích hoạt, chưa dùng quyền. Muốn dùng công nhận làm căn cứ tiên quyết cần quyết định/ánh xạ hợp lệ cho CNTT-K24/1.2 cùng căn cứ đáp ứng R-PREQ-07 theo MH. Thông báo: “Kết quả X được công nhận cho tín chỉ tự chọn, chưa có căn cứ thay CS101. Ngoại lệ chỉ xử lý tiên quyết; L01 vẫn đầy và L02 vẫn trùng lịch.”
4. **Nhánh B:** Sau khi việc hủy lớp gây trùng đã hoàn tất, L02 không còn chặn bởi dữ kiện lịch đã nêu. Linh có thể được xét bằng EX-117-01 nhưng không được bảo đảm suất cuối. Các tiêu chí cần có:
   - Given L02 có 29/30 và hai yêu cầu đủ điều kiện cạnh tranh, When Linh được nhận suất theo quy tắc MH, Then L02 là 30/30, có đúng một lần đăng ký có hiệu lực của Linh và một liên kết dùng EX-117-01; quyền còn lại bằng 0.
   - Given cùng dữ kiện, When người kia nhận suất trước theo quy tắc MH, Then không tạo đăng ký của Linh, L02 không vượt 30 và EX-117-01 vẫn chưa dùng. Thông báo: “Suất cuối L02 đã được cấp cho yêu cầu khác theo quy tắc của MH; yêu cầu của bạn chưa thành công và EX-117-01 chưa được sử dụng.”
   - Given Linh đã thành công nhưng mất phản hồi, When nhận lại cùng mã thao tác, Then trả mã lần đăng ký cũ, không tăng sĩ số và không trừ thêm quyền.
   Hồ sơ thành công phải nối đúng MH, SV240117, AP-117, CNTT-K24/1.2, MH-QCHV-2026.1/R-PREQ-07, EX-117-01 và xác nhận HB-117 với CS201, L02, HK1-2026-2027, lần đăng ký, thời điểm chốt, kết quả các chặn còn lại và mã thao tác. CS101 vẫn 4,8 vì EX-117-01 không thay kết quả hoặc tự cộng tín chỉ.

Không bài nào cho phép EX-117-01 tự cộng tín chỉ CS101. Ngoại lệ chỉ là căn cứ đăng ký khi thực sự cần và các điều kiện khác đã đạt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không sửa quan hệ CS101 → CS201 trong CNTT-K24/1.2 để thực hiện quyết định cho riêng Linh?
2. Quyết định “đã ban hành” khác thế nào với “đủ điều kiện thi hành” và “đã dùng”?
3. Tại đúng 17:00 ngày 15/09/2026, quyền kích hoạt mới khác gì với đăng ký đã chốt hợp lệ ngày 11/09?
4. Vì sao khóa chống gửi lặp không đủ ngăn Linh đăng ký đồng thời hai lớp bằng hai thao tác khác nhau?
5. Học lại CS101 và phúc khảo một lần thi CS101 tác động tới những đối tượng khác nhau nào?
6. Nếu thẩm quyền người ký thay đổi sau ngày ký, có được tự kết luận mọi quyết định cũ vô hiệu không? Cần tra gì?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án cho 6 câu hỏi tự kiểm tra</summary>

1. Không sửa chương trình chung vì quyết định chỉ áp dụng một người, một hành động, kỳ và phạm vi xác định. Sửa quan hệ tiên quyết sẽ làm thay đổi kiểm tra cho cả những người không được phê duyệt.
2. “Đã ban hành” là trạng thái văn bản; đủ điều kiện thi hành còn cần đúng phạm vi, thời hạn, HB-117 và quyền còn lại tại thời điểm xét. “Đã dùng” là đã gắn với đăng ký thành công; ba chiều này không thể thay bằng một nhãn duy nhất.
3. Mốc cuối không bao gồm nên không tạo kích hoạt mới bằng EX-117-01 đúng lúc 17:00. Đăng ký ngày 11/09 đã chốt hợp lệ không tự bị hủy vì hạn này chỉ giới hạn tạo giao dịch mới trong ví dụ.
4. Hai thao tác khác nhau có thể mang hai mã khác nhau và đều nhìn thấy quyền chưa dùng. Cần bảo vệ giới hạn nghiệp vụ chung một quyền/một lần kích hoạt và giới hạn đăng ký cùng học phần, cùng kỳ, không chỉ nhận biết bản sao của cùng thao tác.
5. Học lại tạo lần đăng ký riêng và các lần thi liên quan theo MH, không ghi đè lần cũ. Phúc khảo xem xét lại kết quả gắn đúng lần thi và lần đăng ký hiện có; không mặc nhiên sinh lần thi hay lần đăng ký mới.
6. Không tự kết luận vô hiệu vì phải xét thẩm quyền và căn cứ ủy quyền tại thời điểm ký, cùng văn bản sửa đổi/thu hồi nếu có. Vai trò hiện tại của người ký không thay thế căn cứ lịch sử này.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu đúng cơ sở MH, SV240117, AP-117, CNTT-K24/1.2 và MH-QCHV-2026.1; không tự dùng phiên bản mới nhất.
- [ ] Đối chiếu văn bản ký, người ký và căn cứ ủy quyền tại lúc ký; chặn khi dữ liệu cấu trúc trái văn bản.
- [ ] Chỉ rõ R-PREQ-07, hành động đăng ký, CS201, hai lớp được phép và HK1-2026-2027; không mở rộng sang kỳ khác.
- [ ] Kiểm thử mốc đầu, trước mốc cuối và đúng mốc cuối theo UTC+07:00; HB-117 được xác nhận trước thi hành.
- [ ] Tách học phần, lớp học phần, kỳ học, lần đăng ký và lần thi; lần học lại không ghi đè lịch sử.
- [ ] Không dùng ngoại lệ đăng ký thay kết quả phúc khảo chính thức, ánh xạ công nhận tín chỉ, điều kiện dự thi hoặc xét tốt nghiệp.
- [ ] Giữ kiểm tra lịch, sức chứa và thứ tự chờ; xét lại căn cứ khi gọi, không dùng nguyên ảnh chụp lúc vào hàng.
- [ ] Kiểm thử tranh suất cuối và hai lớp đồng thời: không vượt sức chứa, không dùng một quyền hai lần, không trừ quyền khi thất bại.
- [ ] Gửi lại cùng thao tác trả đúng giao dịch cũ; hủy sau thành công không tự trả quyền theo EX-117-01.
- [ ] Có đường xử lý xung đột, chuyển chương trình, sửa đổi/thu hồi; không tự hủy đăng ký hợp lệ chỉ vì hết hạn tạo mới.
- [ ] Truy được căn cứ tại lúc chốt và kết quả từng kiểm tra; thông báo đúng lý do mà không công khai hồ sơ cá nhân nhạy cảm.

## Tổng kết

Một thiết kế ngoại lệ cá nhân đạt yêu cầu khi có thể giải thích rõ **vì sao đúng người này được thực hiện đúng hành động này tại đúng thời điểm này**, đồng thời chứng minh những quy tắc khác vẫn được giữ nguyên.

**Nguyên tắc cốt lõi:** Ngoại lệ có phê duyệt là một sai khác được kiểm soát trong chính sách của cơ sở đào tạo, không phải một lối tắt để bỏ qua mô hình chương trình theo khóa.

## Tài liệu tham khảo

Các nguồn sau dùng để tra khung tổ chức đào tạo và đối chiếu khái niệm; chúng **không ban hành hay xác nhận ngoại lệ EX-117-01**. Khi áp dụng thật phải kiểm tra phạm vi, hiệu lực, văn bản sửa đổi và quy chế nội bộ của đúng cơ sở; các quy tắc MH trong bài vẫn hoàn toàn giả định. Dẫn trang gốc chính thức để tra theo tên văn bản, không suy một đường dẫn tài liệu chưa xác minh.

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT ban hành Quy chế đào tạo trình độ đại học.** Tra khung đăng ký học tập, đánh giá kết quả, công nhận/chuyển đổi tín chỉ và trách nhiệm ban hành quy định cụ thể của cơ sở đào tạo. Cổng chính thức: [Bộ GDĐT](https://moet.gov.vn/).
2. **Bộ Giáo dục và Đào tạo, Thông tư 17/2021/TT-BGDĐT về chuẩn chương trình đào tạo; xây dựng, thẩm định và ban hành chương trình đào tạo các trình độ của giáo dục đại học.** Tra căn cứ quản trị chương trình chung để phân biệt thay đổi chương trình với quyết định cá nhân có phạm vi hẹp. Cổng tra cứu chính thức: [Cơ sở dữ liệu quốc gia về văn bản pháp luật](https://vbpl.vn/).
3. **European Commission, ECTS Users’ Guide (2015).** Tra các phần về chương trình đào tạo, tích lũy/công nhận tín chỉ và lộ trình học tập để đối chiếu cách lưu căn cứ học thuật; không dùng hướng dẫn ECTS thay quy chế áp dụng tại Việt Nam. Cổng chính thức: [European Education Area](https://education.ec.europa.eu/).
