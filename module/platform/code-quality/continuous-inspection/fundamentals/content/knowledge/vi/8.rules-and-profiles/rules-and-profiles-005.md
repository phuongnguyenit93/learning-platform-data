# Tham số quy tắc và ảnh hưởng đến kết quả phân tích

Một rule phân tích mã không chỉ có trạng thái bật hoặc tắt. Nhiều rule còn có tham số quyết định ngưỡng phát hiện, mức độ nghiêm trọng, phạm vi áp dụng hoặc cách nhận diện một mẫu mã. Các giá trị này ảnh hưởng trực tiếp đến số lượng và loại cảnh báo mà scanner tạo ra. Nếu cấu hình quá rộng, nhóm có thể nhận nhiều cảnh báo không hữu ích; nếu cấu hình quá lỏng, vấn đề quan trọng có thể không được phát hiện.

Quality Profile tập hợp các rule được áp dụng cho một ngôn ngữ hoặc loại dự án. Vì vậy, muốn hiểu vì sao hai lần phân tích cho kết quả khác nhau, cần xem cả phiên bản scanner, rule được bật, tham số của từng rule, profile đang gán cho dự án và phạm vi file được phân tích. Thay đổi một tham số nhỏ có thể làm thay đổi kết quả trên hàng trăm file hoặc khiến Quality Gate chuyển trạng thái.

## Rule, tham số và Quality Profile

**Rule** mô tả một điều kiện hoặc mẫu cần phát hiện trong mã. Ví dụ, một rule có thể tìm hàm có quá nhiều nhánh, phát hiện tài nguyên không được đóng hoặc kiểm tra cách sử dụng dữ liệu đầu vào không tin cậy.

**Tham số rule** điều chỉnh cách rule đánh giá. Một rule complexity có thể cho phép cấu hình ngưỡng điểm tối đa; một rule về kích thước hàm có thể nhận số dòng giới hạn; một rule bảo mật có thể có chế độ phân tích hoặc mức độ nhạy khác nhau tùy công cụ. Không phải rule nào cũng có tham số công khai.

**Quality Profile** là tập hợp rule áp dụng cho một ngôn ngữ hoặc phạm vi dự án. Profile thường xác định rule nào đang hoạt động, mức độ hoặc tham số được tùy chỉnh, và đôi khi kế thừa từ một profile nền. Một repository đa ngôn ngữ có thể dùng nhiều profile khác nhau.

| Thành phần | Câu hỏi chính | Ví dụ |
|---|---|---|
| Rule | Phát hiện điều gì? | Hàm có độ phức tạp vượt ngưỡng. |
| Tham số rule | Điều kiện phát hiện cụ thể là gì? | Chỉ tạo cảnh báo khi complexity lớn hơn 15. |
| Quality Profile | Những rule nào được áp dụng cho ngôn ngữ/dự án? | Profile Java bật rule về bug, bảo mật và maintainability. |
| Quality Gate | Kết quả có đủ điều kiện để tiếp tục không? | Không có vulnerability nghiêm trọng mới và coverage mã mới đạt mục tiêu. |

Profile quyết định cách phân tích tạo ra findings. Quality Gate đánh giá kết quả đó theo các điều kiện chấp nhận. Hai cấu hình có liên quan nhưng không thay thế nhau: thay đổi profile có thể làm thay đổi findings; thay đổi gate có thể làm thay đổi kết luận đạt/trượt dù findings không đổi.

## Các nhóm tham số thường gặp

Tên và kiểu tham số phụ thuộc công cụ, nhưng thường có những nhóm sau.

### Ngưỡng số lượng hoặc độ phức tạp

Một số rule dùng ngưỡng để quyết định khi nào tạo cảnh báo. Ví dụ:

- Complexity của hàm vượt một số điểm nhất định.
- Hàm có số dòng lớn hơn giới hạn.
- Số tham số của hàm vượt mức nhóm chấp nhận.
- Một cấu trúc lồng nhau có quá nhiều cấp.

Ngưỡng thấp làm rule nhạy hơn và thường tạo nhiều cảnh báo hơn. Ngưỡng cao giảm số cảnh báo nhưng có thể bỏ qua các trường hợp cần xem xét. Không nên chọn ngưỡng chỉ để làm dashboard xanh hoặc để khớp với số liệu của một dự án khác. Hãy thử trên mã hiện có, xem các trường hợp ở gần ngưỡng và đánh giá khả năng bảo trì thực tế.

Ví dụ minh họa, không phải cú pháp của một scanner cụ thể:

```yaml
rule: function-complexity
active: true
parameters:
  maxComplexity: 15
```

Nếu đổi `maxComplexity` từ 15 xuống 10, các hàm có điểm từ 11 đến 15 có thể bắt đầu xuất hiện trong báo cáo. Số cảnh báo tăng không nhất thiết có nghĩa mã vừa xấu đi; có thể chỉ là chính sách phát hiện đã nghiêm hơn.

### Mức độ nghiêm trọng

Một số hệ thống cho phép profile điều chỉnh severity của rule, ví dụ từ minor sang major. Severity giúp nhóm phân loại tác động và sắp xếp xử lý. Khi thay đổi severity, cần phân biệt:

- Rule vẫn phát hiện cùng một mẫu, nhưng cách phân loại mức độ đã thay đổi.
- Điều kiện phát hiện đã thay đổi, khiến tập findings thay đổi.
- Quality Gate có thể phản ứng khác nếu gate phụ thuộc số lượng issue theo severity.

Không nên hạ severity để né gate khi vấn đề thực sự nghiêm trọng. Nếu severity mặc định không phản ánh ngữ cảnh sản phẩm, cần ghi lý do, thống nhất với người quản lý bảo mật/chất lượng và đánh giá ảnh hưởng tới báo cáo.

### Phạm vi và ngữ cảnh áp dụng

Một số rule hoặc cấu hình liên quan có thể giới hạn nơi phân tích:

- Chỉ áp dụng cho một ngôn ngữ, framework hoặc phiên bản nền tảng.
- Chỉ kiểm tra mã sản phẩm, không kiểm tra mã test hoặc mã sinh tự động.
- Áp dụng cho một thư mục, package hoặc loại file cụ thể.
- Dùng cấu hình riêng cho mã mới hoặc một nhóm dự án.
- Loại trừ một số mẫu hoặc file có lý do rõ ràng.

Phạm vi sai có thể làm kết quả thiếu hoặc quá rộng. Ví dụ, nếu thư mục mã nguồn bị loại trừ nhầm, scanner có thể báo rất ít issue và tạo cảm giác chất lượng tốt. Nếu mã sinh tự động không được loại trừ theo chính sách, báo cáo có thể tràn ngập findings ít giá trị. Mọi thay đổi include/exclude cần được xem như thay đổi chính sách phân tích và phải được kiểm tra bằng danh sách file thực tế.

### Chế độ phân tích và độ nhạy

Một số rule bảo mật hoặc luồng dữ liệu có thể hỗ trợ các chế độ phân tích khác nhau, chẳng hạn mức độ sâu, cách theo dõi nguồn dữ liệu hoặc cách xử lý framework. Chế độ sâu hơn có thể tìm được nhiều đường đi nhưng tốn thời gian và có thể tạo thêm cảnh báo cần xác minh. Chế độ nhẹ hơn phù hợp với phản hồi nhanh nhưng có thể bỏ qua một số trường hợp phức tạp.

Hãy xác định rõ mục tiêu của từng điểm chạy: kiểm tra nhanh ở máy phát triển, phân tích đầy đủ trong CI hay kiểm tra chuyên sâu trước phát hành. Không nên so sánh trực tiếp kết quả từ hai chế độ khác nhau mà không ghi nhận khác biệt.

## Tham số ảnh hưởng đến số lượng và ý nghĩa cảnh báo

Khi thay đổi tham số, ít nhất bốn loại tác động có thể xảy ra:

1. **Số lượng findings thay đổi:** ngưỡng hoặc phạm vi mới khiến một số vị trí bắt đầu hoặc ngừng được báo cáo.
2. **Phân loại thay đổi:** severity hoặc loại issue thay đổi khiến thống kê theo mức độ khác trước.
3. **Quality Gate thay đổi:** cùng một finding có thể làm gate thất bại nếu severity được nâng, hoặc không còn làm gate thất bại nếu severity bị hạ.
4. **Khả năng so sánh theo thời gian giảm:** số liệu giữa hai snapshot không còn cùng chính sách đo nếu rule, tham số hoặc phạm vi thay đổi.

Ví dụ, profile trước đây chỉ bật rule phát hiện complexity lớn hơn 20. Sau khi nhóm đổi ngưỡng xuống 12, số code smell tăng mạnh. Không thể kết luận nhóm vừa tạo thêm nợ kỹ thuật chỉ từ biểu đồ số findings; cần phân biệt phần cảnh báo mới do mã thay đổi và phần xuất hiện do cấu hình mới.

Để đọc đúng xu hướng, dashboard nên ghi nhận phiên bản scanner, profile, rule và tham số hoặc ít nhất một mã phiên bản cấu hình bất biến cho mỗi snapshot. Khi cấu hình thay đổi, hãy đánh dấu mốc thay đổi trên báo cáo.

## Thiết kế Quality Profile phù hợp

Một profile hữu ích cần cân bằng khả năng phát hiện với độ tin cậy của cảnh báo và chi phí xử lý. Có thể xây dựng profile theo quy trình sau:

1. **Xác định mục tiêu chất lượng:** nhóm muốn giảm bug, kiểm soát rủi ro bảo mật, tăng khả năng bảo trì hay bảo vệ một tiêu chuẩn kỹ thuật cụ thể.
2. **Chọn nền tảng phù hợp:** dùng profile khởi đầu phù hợp ngôn ngữ và framework, sau đó xem lại rule theo rủi ro và quy ước của sản phẩm.
3. **Phân loại rule:** nhóm rule theo bug, vulnerability, code smell và các nhóm cần xem xét riêng; xác định rule bắt buộc và rule khuyến nghị.
4. **Xem tham số:** đặt ngưỡng dựa trên dữ liệu hiện tại, mức rủi ro và năng lực xử lý. Ghi lý do cho các giá trị khác mặc định.
5. **Chạy thử trên repository đại diện:** xem findings trên mã mới và mã cũ, đặc biệt là các trường hợp gần ngưỡng và các thư mục đặc thù.
6. **Đánh giá false positive và độ bao phủ:** kiểm tra cảnh báo sai, đồng thời xem rule có bỏ qua các mẫu lỗi mà nhóm muốn phát hiện không.
7. **Phê duyệt và áp dụng:** review thay đổi cấu hình, thông báo cho nhóm bị ảnh hưởng và gắn profile vào đúng dự án/ngôn ngữ.
8. **Theo dõi sau triển khai:** đo số findings mới, thời gian xử lý, false positive và tác động tới thời gian CI; điều chỉnh khi có bằng chứng.

Không nhất thiết mọi dự án phải dùng cùng một profile. Một dịch vụ xử lý thanh toán có thể cần cấu hình bảo mật nghiêm hơn một công cụ nội bộ ít rủi ro. Tuy vậy, các khác biệt cần có lý do và người chịu trách nhiệm; nếu mỗi nhóm tùy chỉnh tự do, kết quả giữa các dự án sẽ khó so sánh.

## Kế thừa, tùy chỉnh và quản lý nhiều profile

Một số nền tảng cho phép profile kế thừa từ profile cha. Cách này giúp nhóm dùng chung tiêu chuẩn và chỉ tùy chỉnh phần khác biệt. Khi sử dụng kế thừa, cần hiểu:

- Rule nào được kế thừa và rule nào bị ghi đè.
- Thay đổi ở profile cha có tự động lan xuống profile con hay cần thao tác cập nhật.
- Tham số hoặc severity được tùy chỉnh ở profile con có tiếp tục giữ nguyên khi profile cha thay đổi không.
- Có rule nào bị vô hiệu hóa ở profile con dù profile cha đang bật không.
- Dự án hiện đang gắn với profile nào, và thay đổi profile có tác động tới nhiều dự án không.

Không nên giả định hành vi kế thừa giống nhau giữa các công cụ. Trước khi thay đổi profile cha, hãy xem danh sách dự án và profile con chịu ảnh hưởng, thử trên phạm vi nhỏ và kiểm tra kết quả sau khi cập nhật. Với nhóm dự án có yêu cầu riêng, có thể duy trì profile riêng dựa trên một chuẩn chung và ghi rõ lý do khác biệt.

## Quản lý thay đổi rule và profile có kiểm soát

Rule và profile là một phần của chính sách kỹ thuật. Thay đổi chúng có thể tác động tới nhiều repository và pipeline, vì vậy nên được quản lý như thay đổi cấu hình có review.

Một bản thay đổi profile nên ghi nhận:

- Tên và phiên bản profile; ngôn ngữ và các dự án được áp dụng.
- Rule được thêm, bỏ, bật, tắt hoặc thay severity.
- Tham số cũ và mới, kèm lý do thay đổi.
- Phạm vi include/exclude hoặc chế độ phân tích bị ảnh hưởng.
- Kết quả thử nghiệm trên repository đại diện: số findings trước/sau, loại cảnh báo mới, false positive đã xem xét.
- Người đề xuất, người review, người phê duyệt và thời điểm áp dụng.
- Cách quay lại phiên bản trước nếu thay đổi gây tác động không mong muốn.

Nếu nền tảng hỗ trợ xuất profile hoặc quản lý cấu hình bằng mã, hãy lưu phiên bản trong hệ thống quản lý thay đổi, review diff và áp dụng qua quy trình nhất quán. Nếu chỉ có cấu hình trên giao diện, vẫn cần lưu bản ghi thay đổi hoặc snapshot có thể kiểm tra lại. Không chỉnh sửa trực tiếp profile dùng chung mà không thông báo cho các nhóm bị ảnh hưởng.

## Ví dụ: điều chỉnh rule complexity

Một nhóm có rule cảnh báo hàm có cyclomatic complexity lớn hơn 20. Sau vài tháng, nhóm nhận thấy nhiều hàm có complexity 16–20 rất khó kiểm thử và thường phát sinh lỗi khi thay đổi. Nhóm muốn hạ ngưỡng xuống 15.

Trước khi áp dụng, nhóm chạy thử profile mới trên repository đại diện và nhận thấy 40 findings bổ sung, trong đó phần lớn thuộc một module cũ ít thay đổi. Có 8 findings nằm trong mã mới của các PR đang mở. Nhóm phân tích một số trường hợp, xác định ngưỡng mới giúp phát hiện sớm các hàm khó kiểm thử nhưng có thể làm tăng thời gian review trong giai đoạn đầu.

Một cách triển khai hợp lý là:

1. Ghi nhận profile hiện tại và lưu số liệu baseline.
2. Tạo phiên bản profile thử nghiệm với ngưỡng 15.
3. Chạy phân tích trên một số repository đại diện, kiểm tra findings mới và false positive.
4. Thông báo thay đổi và áp dụng cho một nhóm dự án thí điểm.
5. Theo dõi số findings mới, thời gian xử lý và tác động tới Quality Gate.
6. Mở rộng khi nhóm đã có hướng xử lý mã cũ và thống nhất gate cho mã mới.

Nếu ngay lập tức áp dụng ngưỡng mới cho toàn bộ mã và gate chặn mọi PR do findings cũ, nhóm có thể tạo ra một lượng công việc ngoài dự kiến. Cách chuyển đổi cần phù hợp với chính sách new code và mức độ rủi ro. Những hàm có rủi ro cao vẫn cần được ưu tiên dù chúng thuộc mã cũ.

## Ví dụ: tham số và phạm vi của rule bảo mật

Giả sử một rule kiểm tra dữ liệu đầu vào có thể ảnh hưởng tới truy vấn. Một cấu hình nhạy hơn có thể theo dõi nhiều nguồn dữ liệu và framework hơn. Khi bật chế độ này, scanner phát hiện thêm một số luồng mới.

Nhóm không nên tự động coi toàn bộ findings mới là vulnerability đã xác nhận. Hãy chọn mẫu đại diện để xác minh nguồn dữ liệu, điểm sử dụng, cơ chế tham số hóa và lớp bảo vệ. Nếu rule không nhận diện framework nội bộ, cần cấu hình hỗ trợ hoặc tài liệu hóa giới hạn; không nên loại trừ cả thư mục để làm sạch báo cáo. Sau khi điều chỉnh, chạy lại trên commit cố định để so sánh tác động của cấu hình.

Ví dụ này cho thấy tham số không chỉ thay đổi số lượng cảnh báo. Chúng còn ảnh hưởng độ bao phủ và mức tin cậy của phân tích. Một profile tốt cần được kiểm tra cả khả năng phát hiện vấn đề thực lẫn mức nhiễu mà nó tạo ra.

## Kiểm tra tác động trước và sau khi thay đổi

Để biết thay đổi cấu hình có cải thiện chất lượng hay chỉ thay đổi báo cáo, hãy dùng một commit cố định và so sánh hai lần phân tích:

| Nội dung so sánh | Câu hỏi cần trả lời |
|---|---|
| Số file được phân tích | Phạm vi file có giữ nguyên không? |
| Rule được bật | Có rule mới hoặc rule bị tắt không? |
| Tham số | Ngưỡng hoặc chế độ phân tích nào thay đổi? |
| Findings theo loại và severity | Cảnh báo nào mới xuất hiện, biến mất hoặc đổi phân loại? |
| False positive | Có thêm cảnh báo sai hoặc giảm cảnh báo sai không? |
| Thời gian phân tích | Pipeline có chậm hơn đáng kể không? |
| Quality Gate | Điều kiện nào khiến trạng thái gate thay đổi? |

Nếu có thể, chạy cả cấu hình cũ và mới trên cùng source SHA, cùng dữ liệu test và cùng phạm vi. Nếu không thể chạy song song, lưu snapshot cũ trước khi cập nhật. Không so sánh hai báo cáo được tạo từ commit khác nhau rồi quy toàn bộ khác biệt cho tham số rule.

Khi một rule bị tắt, hãy kiểm tra loại vấn đề nào sẽ không còn được phát hiện. Khi ngưỡng được nới lỏng, xác định những findings nào biến mất. Khi severity thay đổi, kiểm tra ảnh hưởng tới gate và báo cáo. Mọi thay đổi nên có cách khôi phục nếu kết quả không như dự kiến.

## Phân biệt cấu hình rule với xử lý một finding

Một cảnh báo cụ thể không áp dụng không nhất thiết có nghĩa rule cần tắt. Có ba cấp xử lý khác nhau:

- **Finding cụ thể:** xác minh cảnh báo, sửa mã hoặc ghi nhận false positive/accepted risk theo chính sách.
- **Tham số của rule:** điều chỉnh ngưỡng hoặc chế độ khi có bằng chứng cho thấy mặc định không phù hợp với toàn bộ phạm vi dự án.
- **Quality Profile:** thay đổi tập rule hoặc chính sách dùng chung khi nhóm muốn thay đổi chuẩn phân tích cho một ngôn ngữ hay nhóm dự án.

Hãy chọn cấp thay đổi nhỏ nhất giải quyết được nguyên nhân. Tắt một rule toàn profile chỉ để bỏ một cảnh báo riêng lẻ có thể làm mất khả năng phát hiện vấn đề ở mọi file khác. Ngược lại, đánh dấu hàng trăm findings là false positive có thể là dấu hiệu profile hoặc tham số đang được cấu hình chưa phù hợp.

## Checklist quản trị rule và profile

- [ ] Mục tiêu chất lượng và ngôn ngữ/phạm vi của profile được xác định rõ.
- [ ] Rule bật/tắt có lý do và có owner chịu trách nhiệm.
- [ ] Tham số và ngưỡng phản ánh rủi ro, dữ liệu thực tế và khả năng xử lý của nhóm.
- [ ] Severity được dùng nhất quán và không bị hạ chỉ để né Quality Gate.
- [ ] Include/exclude không vô tình bỏ qua mã nguồn quan trọng.
- [ ] Hành vi kế thừa và ghi đè của profile đã được xác minh.
- [ ] Thay đổi được thử trên cùng commit và phạm vi trước khi áp dụng rộng.
- [ ] Findings mới, false positive và tác động tới gate đã được xem xét.
- [ ] Phiên bản cấu hình, người phê duyệt và lý do thay đổi được lưu lại.
- [ ] Có phương án quay lại nếu cấu hình mới gây nhiễu hoặc bỏ sót vấn đề.

Tham số rule quyết định cách một mẫu mã trở thành cảnh báo; Quality Profile quyết định tập quy tắc được áp dụng cho dự án. Cấu hình phù hợp giúp nhóm phát hiện đúng vấn đề với mức nhiễu có thể xử lý. Muốn duy trì kết quả đáng tin, hãy đặt ngưỡng theo bằng chứng, kiểm soát phạm vi, quản lý thay đổi profile có review và so sánh các lần phân tích trên cùng phiên bản mã. Khi đó, rule và profile trở thành chính sách chất lượng có thể giải thích, tái lập và cải tiến liên tục.
