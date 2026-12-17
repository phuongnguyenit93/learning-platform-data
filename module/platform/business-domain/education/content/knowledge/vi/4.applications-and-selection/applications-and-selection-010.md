# Giải quyết phản hồi, sai minh chứng và thu hồi kết quả

> **Trọng tâm bài học:** Phân tích một vụ việc tuyển sinh từ tiếp nhận phản hồi, kiểm chứng minh chứng đến quyết định có hiệu lực và xử lý quyền suất. **Nguyên tắc cốt lõi:** Giữ riêng dữ liệu đã khai, kết quả xác minh và quyết định; chỉ thay đổi kết quả theo đúng cơ sở, khóa tuyển, phiên bản chính sách và thẩm quyền đã xác định.

## Mục tiêu học tập

- Phân loại yêu cầu giải thích, đính chính, xem xét lại, phúc khảo và thu hồi theo đúng đối tượng bị tác động.
- Thiết kế chuỗi tham chiếu từ phiên bản minh chứng đến lần tính lại và quyết định thay thế hoặc thu hồi.
- Tính lại điểm, thứ hạng và quyền suất theo chính sách áp dụng cho một khóa tuyển cụ thể.
- Kiểm chứng các nhánh bổ sung sau hạn, nguồn xác minh lỗi, tranh suất cuối và tác vụ cấp suất lặp.
- Lập gói bàn giao hệ quả sau nhập học mà không tự xóa lần đăng ký, lần thi hoặc tín chỉ đã công nhận.

## 1. Phạm vi và mục tiêu

Trong tuyển sinh, công bố kết quả không kết thúc nghiệp vụ xét tuyển. Cơ sở đào tạo còn phải tiếp nhận yêu cầu giải thích, sửa dữ liệu sai, kiểm tra minh chứng, xử lý yêu cầu xem xét lại và, khi có đủ căn cứ, điều chỉnh hoặc thu hồi quyết định đã ban hành.

Một quy trình tốt phải đồng thời bảo vệ:

- Quyền được biết và được giải trình của người dự tuyển.
- Tính đúng đắn, nhất quán của điều kiện và điểm xét tuyển.
- Quyền lợi của những người cùng cạnh tranh một chỉ tiêu.
- Khả năng truy vết quyết định đã công bố và các quyết định thay thế.
- Sự liên tục của quy trình nhập học, không để bộ phận sau dùng kết quả đã hết hiệu lực.

Bài này tập trung vào nghiệp vụ **hồ sơ và xét tuyển**. Việc dừng học, xử lý học phí, công nhận tín chỉ hay điều chỉnh đăng ký học phần là nghiệp vụ liên quan, nhưng không được suy ra tự động chỉ từ một quyết định thu hồi kết quả xét tuyển.

> Các mã cơ sở, thời hạn, công thức điểm và thẩm quyền trong ví dụ đều là giả định học tập. Khi triển khai thực tế, phải xác nhận quy định của đúng cơ sở đào tạo, phạm vi áp dụng và phiên bản chính sách. Không coi ví dụ là quy định học vụ hoặc quy trình pháp lý dùng chung.

Sau bài học, người học cần xác định được đối tượng bị phản hồi, phân biệt sửa hồ sơ với sửa quyết định, thiết kế luồng kiểm tra và giải trình, đồng thời kiểm soát tác động đến chỉ tiêu, danh sách chờ và nhập học.

## 2. Phân biệt các loại yêu cầu

Không nên gom mọi yêu cầu vào một trạng thái “khiếu nại”. Một người dự tuyển có thể chỉ cần giải thích cách tính điểm, trong khi một sai minh chứng có thể làm thay đổi cả kết quả.

| Loại việc | Câu hỏi nghiệp vụ chính | Kết quả có thể có |
|---|---|---|
| Phản hồi, yêu cầu giải thích | Cơ sở đã áp dụng điều kiện và công thức như thế nào? | Trả lời có căn cứ; không nhất thiết thay dữ liệu |
| Đính chính thông tin | Dữ liệu đang lưu có khác dữ liệu gốc hợp lệ không? | Tạo phiên bản dữ liệu đã sửa |
| Yêu cầu xem xét lại kết quả | Đã dùng sai dữ liệu, công thức, tiêu chí hoặc quy trình nào? | Giữ nguyên, sửa hoặc thay thế quyết định |
| Báo sai minh chứng | Minh chứng có đúng người, đúng loại, còn giá trị và thuộc phạm vi được chấp nhận không? | Xác thực lại, yêu cầu giải trình, tính lại điều kiện |
| Xử lý nghi vấn gian lận | Có căn cứ về hành vi cố ý theo chính sách áp dụng không? | Chuyển quy trình có thẩm quyền; không kết luận chỉ từ dấu hiệu |
| Thu hồi kết quả | Quyết định cũ có phải chấm dứt hiệu lực theo căn cứ được phép không? | Ban hành quyết định thu hồi và xử lý hệ quả |
| Người dự tuyển rút hồ sơ | Người dự tuyển có chủ động từ bỏ nguyện vọng hoặc đề nghị nhập học không? | Ghi nhận rút hồ sơ theo chính sách, không gán nhãn gian lận |

**Sai minh chứng không đồng nghĩa với gian lận.** Tải nhầm tệp, đối soát nhầm người, sai dữ liệu từ đơn vị cấp và cố ý sử dụng giấy tờ không hợp lệ là những tình huống khác nhau. Chúng có thể cùng dẫn đến tính lại điểm nhưng không mặc nhiên có cùng hậu quả.

Cũng phải phân biệt:

- **Phúc tra kết quả xét tuyển:** kiểm tra việc sử dụng dữ liệu, tiêu chí và quyết định tuyển sinh.
- **Phúc khảo bài thi:** xem xét lại kết quả của một lần thi theo quy trình khảo thí. Hồ sơ xét tuyển chỉ nhận kết quả đã được đơn vị có thẩm quyền cập nhật; không tự sửa điểm thi gốc.
- **Thu hồi thông báo gửi nhầm:** sửa lỗi phát hành thông báo chưa chắc làm mất hiệu lực một quyết định hợp lệ.
- **Thu hồi quyết định trúng tuyển:** tác động trực tiếp đến hiệu lực của kết quả đã được phê duyệt.

Tên gọi hiển thị trên cổng tuyển sinh phải phản ánh đúng bản chất này.

## 3. Định danh đúng hồ sơ và phiên bản chính sách

### 3.1. Đối tượng cần được tham chiếu

Một vụ việc phải gắn với những định danh đủ cụ thể:

| Đối tượng | Vai trò |
|---|---|
| Người dự tuyển | Chủ thể có thể có nhiều hồ sơ, nguyện vọng hoặc đợt xét tuyển |
| Hồ sơ tuyển sinh | Tập dữ liệu dùng trong một phạm vi tuyển sinh xác định |
| Nguyện vọng | Lựa chọn ngành/chương trình, cơ sở, phương thức và thứ tự ưu tiên nếu có |
| Đợt xét tuyển | Mốc khóa dữ liệu, nhóm chỉ tiêu và tập người được xét |
| Phiên bản minh chứng | Tệp hoặc dữ liệu đã nộp tại một thời điểm, không bị thay thế âm thầm |
| Lần đánh giá minh chứng | Ai xác minh, dựa trên nguồn nào và kết luận gì |
| Lần chạy xét tuyển | Tập đầu vào, chính sách, kết quả tính và thứ hạng tương ứng |
| Quyết định kết quả | Văn bản hoặc bản ghi phê duyệt có phiên bản, phạm vi và hiệu lực |
| Vụ việc xem xét | Hồ sơ xử lý phản hồi, đính chính, xem xét lại hoặc thu hồi |

Số căn cước hay email không nên là khóa duy nhất để ghép vụ việc với kết quả. Cần đối chiếu định danh hồ sơ và nguyện vọng để tránh sửa nhầm kết quả của cùng một người ở đợt khác.

### 3.2. Khóa chính sách theo phạm vi

Bộ tham chiếu chính sách tối thiểu gồm:

- Cơ sở đào tạo và cơ sở/campus áp dụng, nếu có phân biệt.
- Hệ đào tạo, bậc học, chương trình hoặc ngành và khóa tuyển.
- Phương thức, đợt xét tuyển và nhóm chỉ tiêu.
- Mã phiên bản chính sách xét tuyển, hiệu lực và căn cứ chuyển tiếp.
- Phiên bản quy trình giải quyết phản hồi, thẩm quyền và thời hạn áp dụng.
- Chương trình đào tạo dự kiến áp dụng cho khóa; nếu người học đã nhập học, lưu cả phiên bản đã được gán thực tế.

Không lấy “chính sách mới nhất” để tính lại mọi kết quả cũ. Dữ liệu xét tuyển phải được đánh giá theo phiên bản có căn cứ áp dụng cho hồ sơ đó. Quy trình xử lý vụ việc có thể dùng phiên bản khác nếu điều khoản hiệu lực cho phép; phải lưu rõ hai tham chiếu.

Nếu trường ban hành sửa đổi có tác động đến hồ sơ đang xử lý, cần có quyết định về phạm vi chuyển tiếp. Người vận hành không tự chọn phiên bản có lợi hoặc bất lợi hơn cho từng người.

## 4. Tách ba loại sự thật

### 4.1. Dữ liệu đã khai

Ví dụ: người dự tuyển khai có chứng chỉ ngoại ngữ được cộng điểm. Đây là thông tin được cung cấp, chưa phải kết luận được hưởng điểm.

### 4.2. Kết quả xác minh

Ví dụ: chứng chỉ có tồn tại nhưng tên, ngày sinh và mã chứng chỉ không khớp với người dự tuyển. Kết luận cần chỉ ra nguồn đối chiếu, thời điểm và người thực hiện.

Một nguồn tra cứu không truy cập được chỉ cho thấy **chưa xác minh được**, không tự chứng minh giấy tờ sai.

### 4.3. Quyết định nghiệp vụ

Ví dụ: hội đồng có thẩm quyền không chấp nhận minh chứng cho mục đích cộng điểm, phê duyệt điểm mới và quyết định thay thế kết quả cũ.

Ba lớp này không được ghi đè lên nhau:

- Giữ bản khai ban đầu để biết đầu vào đã dùng.
- Tạo lần xác minh mới khi có thông tin bổ sung.
- Tạo quyết định mới với liên kết đến quyết định bị điều chỉnh hoặc thu hồi.
- Lưu khoảng hiệu lực để truy vấn được “tại thời điểm đó hệ thống biết gì”.

Cách lưu này giúp trả lời vì sao người dự tuyển từng được thông báo trúng tuyển mà sau đó có kết quả khác.

## 5. Quy trình từ tiếp nhận đến kết thúc

### Bước 1: Tiếp nhận và xác nhận đúng người, đúng phạm vi

Ghi nhận mã vụ việc, người gửi, kênh nhận, thời điểm nhận theo múi giờ được công bố, hồ sơ/nguyện vọng liên quan và nội dung yêu cầu.

Cần phân biệt thời điểm:

1. Người dự tuyển gửi yêu cầu.
2. Hệ thống hoặc bộ phận chính thức tiếp nhận.
3. Người xử lý đọc yêu cầu.
4. Yêu cầu được xác định đủ thông tin.

Phiên bản chính sách phải nêu mốc nào dùng để tính đúng hạn và cách xử lý sự cố kênh tiếp nhận. Không để ngày cán bộ mở thư làm người gửi đúng hạn trở thành quá hạn.

Nếu người gửi là người đại diện, kiểm tra phạm vi đại diện theo quy định của cơ sở. Không gửi dữ liệu riêng của người dự tuyển chỉ vì người hỏi biết mã hồ sơ.

### Bước 2: Phân loại và xác định mức ảnh hưởng

Xác định yêu cầu có liên quan đến:

- Lỗi hiển thị hoặc thông báo.
- Dữ liệu nhân thân không làm đổi điều kiện.
- Điều kiện dự tuyển bắt buộc.
- Điểm, ưu tiên, xếp hạng hoặc tiêu chí phụ.
- Chỉ tiêu đã phân bổ.
- Kết quả đã được dùng để nhập học.

Việc sửa một chữ trong tên có thể chỉ cần đính chính. Việc sửa ngày sinh có thể làm thay đổi điều kiện của một phương thức tuyển sinh. Không phân loại mức ảnh hưởng chỉ theo tên trường dữ liệu.

### Bước 3: Bảo toàn hồ sơ đã dùng để ra quyết định

Lưu ảnh chụp dữ liệu hoặc tham chiếu phiên bản của:

- Hồ sơ và minh chứng tại hạn chót.
- Kết luận xác minh đã có.
- Điểm thành phần, điểm ưu tiên, quy tắc làm tròn và tiêu chí phụ.
- Tập ứng viên và nhóm chỉ tiêu chịu ảnh hưởng.
- Kết quả đã được phê duyệt, thông báo và trạng thái nhập học.

Không xóa tệp sai sau khi nhận tệp thay thế. Tệp thay thế là phiên bản mới, có lý do tiếp nhận và tình trạng được phép sử dụng.

### Bước 4: Quyết định biện pháp tạm thời nếu cần

Mở vụ việc không tự động làm mất kết quả trúng tuyển. Nếu cần tạm dừng một bước như phát hành xác nhận nhập học, phải có căn cứ, người có thẩm quyền, phạm vi và thời hạn rà soát.

Ghi rõ:

- Hoạt động nào bị tạm dừng, hoạt động nào vẫn được tiếp tục.
- Trạng thái quyền đối với suất tuyển sinh.
- Cách xử lý nếu hạn nhập học đến trước khi vụ việc kết thúc.
- Ai được thông báo và bằng kênh nào.

Không giải phóng suất chỉ vì hồ sơ có cờ “đang kiểm tra”. Ngược lại, cũng không để nhiều bộ phận cùng dùng một suất trong thời gian xử lý.

### Bước 5: Xác minh và cho cơ hội giải trình

Lập danh sách điểm cần làm rõ, đối chiếu đúng phiên bản minh chứng và dùng kênh xác minh được cơ sở cho phép.

Yêu cầu giải trình phải đủ cụ thể, chẳng hạn: “Mã chứng chỉ trên tệp đã nộp không khớp dữ liệu xác nhận từ đơn vị cấp”, thay vì chỉ thông báo “hồ sơ không hợp lệ”.

Nếu cho phép bổ sung, cần xác định đó là:

- Bổ sung tài liệu chứng minh một điều kiện đã tồn tại trước hạn.
- Sửa tệp tải nhầm để chứng minh dữ liệu đã khai.
- Nộp một điều kiện mới phát sinh sau hạn.
- Thay đổi nguyện vọng hoặc phương thức xét tuyển.

Bốn trường hợp không tương đương. Chấp nhận tài liệu bổ sung để làm rõ sự thật không mặc nhiên có nghĩa là chấp nhận nó để cộng điểm.

Cần ghi cả ý kiến người dự tuyển và căn cứ chấp nhận hoặc bác bỏ. Nếu người dự tuyển không phản hồi, xử lý theo quy định đã áp dụng; không tự suy diễn im lặng là thừa nhận gian lận.

### Bước 6: Đánh giá lại và lập phương án

Tính lại theo đúng dữ liệu được phép sử dụng và chính sách đã khóa. So sánh kết quả trước và sau:

- Còn đáp ứng điều kiện dự tuyển không?
- Điểm và thứ hạng thay đổi thế nào?
- Còn đủ điều kiện trúng tuyển trong đúng nhóm chỉ tiêu không?
- Các nguyện vọng khác có bị tác động bởi cơ chế phân bổ không?
- Có người khác bị thay đổi kết quả hoặc thứ tự danh sách chờ không?

Chỉ chạy lại phạm vi có quan hệ phụ thuộc thực sự. Nếu phân bổ nguyện vọng liên thông nhiều nhóm, phạm vi có thể rộng hơn một ngành; phải nêu căn cứ thay vì mặc định chỉ sửa một dòng.

### Bước 7: Phê duyệt quyết định

Người xác minh không nên tự hoàn tất quyết định thu hồi do chính mình đề xuất nếu quy trình yêu cầu kiểm soát độc lập. Quyền sửa dữ liệu không đồng nghĩa quyền thu hồi kết quả.

Bản đề xuất cần có:

- Dữ kiện và điểm còn chưa chắc chắn.
- Chính sách và điều khoản nội bộ được áp dụng.
- So sánh trước/sau, phương án giữ nguyên hoặc thay đổi.
- Phạm vi người và chỉ tiêu bị ảnh hưởng.
- Ngày hiệu lực, trách nhiệm thông báo và bước tiếp theo.

Có thể giữ nguyên kết quả dù có sai dữ liệu, nếu dữ liệu sai không làm thay đổi quyết định và chính sách không yêu cầu hậu quả khác. Khi đó vẫn đính chính và lưu lý do, không đóng vụ việc như thể không có sai sót.

### Bước 8: Phát hành và đồng bộ kết quả

Sau phê duyệt, thực hiện theo trình tự có kiểm soát:

1. Ghi quyết định và quan hệ thay thế/thu hồi.
2. Cập nhật hiệu lực kết quả.
3. Điều chỉnh quyền đối với suất tuyển sinh.
4. Đồng bộ sang bộ phận nhập học hoặc hệ thống liên quan.
5. Gửi thông báo đúng người, theo dõi trạng thái gửi và xử lý gửi lỗi.
6. Đóng vụ việc khi các nghĩa vụ cần thiết đã hoàn tất.

“Đã bấm gửi” không đồng nghĩa “người dự tuyển đã nhận”. Hiệu lực quyết định tính từ mốc nào phải theo chính sách, không do trạng thái email quyết định tùy tiện.

## 6. Mô hình trạng thái không đánh đồng vụ việc với kết quả

### 6.1. Trạng thái vụ việc

Một luồng tham khảo:

```mermaid
flowchart LR
    A[Đã tiếp nhận] --> B[Đã phân loại]
    B --> C[Đang xác minh]
    C --> D[Chờ giải trình]
    D --> C
    C --> E[Chờ phê duyệt]
    E --> F[Đã ra quyết định]
    E --> C
    F --> G[Đang thực hiện hệ quả]
    G --> H[Đã hoàn tất]
```

Có thể thêm “không thuộc phạm vi”, “gộp trùng” hoặc “người gửi rút yêu cầu”, nhưng phải lưu lý do và liên kết vụ việc gốc. Người gửi rút yêu cầu không tự chấm dứt việc kiểm tra do cơ sở đang thực hiện nếu chính sách cho phép tiếp tục.

### 6.2. Các trục trạng thái độc lập

| Trục | Ví dụ trạng thái |
|---|---|
| Vụ việc | Đang xác minh, chờ phê duyệt, đã hoàn tất |
| Minh chứng | Chưa kiểm tra, được chấp nhận, không được chấp nhận, cần xác minh thêm |
| Kết quả xét tuyển | Có hiệu lực, bị thay thế, bị thu hồi |
| Quyền đối với suất | Đang giữ theo thời hạn, đã xác nhận, đã giải phóng |
| Nhập học | Chưa bắt đầu, đang xử lý, đã hoàn tất |
| Thông báo | Chờ gửi, gửi thành công, gửi lỗi |

Một hồ sơ có thể đồng thời “kết quả có hiệu lực” và “vụ việc đang xác minh”. Hệ thống phải biểu diễn được tổ hợp này; không ép thành một trạng thái chung “bị treo”.

## 7. Kiểm soát sửa minh chứng và tính lại kết quả

### 7.1. Bộ câu hỏi trước khi chấp nhận một thay đổi

1. Thông tin nào sai: bản khai, tệp đính kèm, nguồn xác minh hay thao tác nhập liệu?
2. Giá trị đúng được chứng minh bằng nguồn nào?
3. Điều kiện hoặc chứng chỉ có tồn tại tại hạn chót không?
4. Chính sách cho phép đính chính hay bổ sung ở giai đoạn này không?
5. Thay đổi có làm mất điều kiện, đổi điểm hoặc đổi nhóm ưu tiên không?
6. Có cần kiểm tra lại các hồ sơ cùng chịu lỗi hệ thống không?
7. Ai có thẩm quyền xác nhận dữ liệu và ai phê duyệt kết quả mới?

Khi phát hiện lỗi công thức hoặc lỗi nhập liệu hàng loạt, không chỉ sửa cho người đã phản hồi. Cần xác định tất cả hồ sơ chịu cùng nguyên nhân và đề xuất phạm vi xử lý nhất quán.

### 7.2. Không sửa trực tiếp điểm cuối

Nếu điểm xét tuyển bằng tổng điểm môn và điểm cộng, phải giữ nguồn từng thành phần. Sửa kết luận về chứng chỉ sẽ dẫn đến tính lại điểm cộng và tổng điểm; không chỉ đổi tổng điểm từ 24,5 thành 23,5 rồi bỏ mất lý do.

Tương tự, nếu đơn vị khảo thí ban hành điểm mới sau phúc khảo:

- Tham chiếu đúng người và đúng **lần thi**.
- Lưu quyết định cập nhật điểm từ nguồn có thẩm quyền.
- Tính lại những hồ sơ xét tuyển thực sự sử dụng kết quả lần thi đó.
- Không áp điểm mới cho một lần thi khác chỉ vì trùng môn thi.

### 7.3. Tránh dùng dữ liệu đang thay đổi giữa chừng

Một lần tính lại phải xác định rõ phiên bản dữ liệu đầu vào. Nếu trong lúc chờ phê duyệt có quyết định mới về điểm hoặc chính sách chuyển tiếp, cần đánh giá lại tính còn đúng của phương án, không phê duyệt một kết quả đã lỗi thời.

## 8. Thu hồi kết quả và tác động dây chuyền

### 8.1. Gói quyết định tối thiểu

Quyết định thu hồi cần tham chiếu được:

- Quyết định gốc và người/nguyện vọng thuộc phạm vi.
- Căn cứ dữ kiện, chính sách áp dụng và thẩm quyền.
- Nội dung bị thu hồi toàn bộ hay một phần.
- Thời điểm hiệu lực và hướng dẫn phản hồi tiếp theo.
- Hệ quả cần thực hiện tại tuyển sinh, nhập học và các bộ phận liên quan.

Không sửa quyết định cũ thành “không trúng tuyển” mà mất bản đã từng công bố. Có thể dùng một quyết định thay thế nếu quy trình của cơ sở quy định như vậy, nhưng vẫn phải giữ quan hệ với bản cũ.

### 8.2. Không đồng nhất thu hồi với hoàn tiền hoặc xóa dữ liệu

| Đối tượng liên quan | Việc phải kiểm tra riêng |
|---|---|
| Phí xét tuyển | Điều kiện hoàn/không hoàn theo đúng loại phí và phiên bản chính sách |
| Khoản xác nhận nhập học | Tình trạng thu, hoàn, đối soát và điều kiện khấu trừ nếu có |
| Hồ sơ người học | Trạng thái hiệu lực; không xóa lịch sử để che mất quá trình |
| Chương trình của khóa | Phiên bản đã gán và các thay đổi hợp lệ trước đó |
| Kết quả học tập hoặc tín chỉ đã công nhận | Căn cứ và thẩm quyền xử lý riêng, không tự xóa theo kết quả tuyển sinh |
| Lần đăng ký học phần | Trạng thái thực tế, khoản thu và quy trình hủy/điều chỉnh được phép |
| Dịch vụ liên quan | Quyền truy cập và thời điểm điều chỉnh theo trách nhiệm từng bộ phận |

Cần phân biệt rõ:

- **Học phần:** đơn vị nội dung trong chương trình.
- **Lớp học phần:** một lần tổ chức học phần, có lịch, giảng viên và sức chứa.
- **Kỳ học:** khoảng thời gian tổ chức đào tạo.
- **Lần đăng ký:** một giao dịch người học đăng ký vào lớp học phần.
- **Lần thi:** một cơ hội đánh giá cụ thể, không phải chính lần đăng ký.

Nếu người học đã nhập học và đăng ký học, quyết định tuyển sinh không được dùng để ghi đè đồng loạt các đối tượng này. Bộ phận đào tạo phải xử lý từng hệ quả theo chương trình áp dụng cho khóa và chính sách học vụ tương ứng. Kiểm tra điều kiện tiên quyết, trùng lịch, học lại, phúc khảo hoặc công nhận tín chỉ vẫn thuộc đúng đối tượng và phiên bản chính sách của chúng.

### 8.3. Điều chỉnh danh sách chờ và tranh suất cuối

Suất tuyển sinh chỉ được giải phóng khi sự kiện nghiệp vụ có hiệu lực, không phải lúc cán bộ dự kiến sẽ thu hồi.

Khi giải phóng suất:

- Xác định đúng nhóm chỉ tiêu, chương trình, cơ sở và đợt.
- Kiểm tra danh sách chờ còn hiệu lực và điều kiện của người đứng đầu.
- Xác định thời hạn nhận đề nghị mới theo chính sách.
- Giữ hoặc cấp suất theo một thao tác nhất quán, không cấp vượt sức chứa.
- Ngăn gửi trùng đề nghị khi sự kiện giải phóng được nhận lại nhiều lần.

Nếu hai cán bộ cùng xử lý suất cuối, chỉ một quyết định phân bổ được thành công trên cùng phiên bản quyền suất. Người còn lại phải đọc lại trạng thái. Không xử lý bằng cách “cả hai đều trúng tuyển, sửa chỉ tiêu sau”.

Danh sách chờ của **tuyển sinh** không phải danh sách chờ của **lớp học phần**. Hai loại có phạm vi sức chứa, tiêu chí ưu tiên và thời hạn khác nhau.

## 9. Sản phẩm mẫu: minh chứng sai sau công bố

### 9.1. Dữ kiện

Cơ sở giả định **EDU-A**, chương trình CNTT, khóa **K2027**, nhóm chỉ tiêu **G1**, đợt xét tuyển **D1**:

- Chính sách tuyển sinh: **TS-K2027-v1.2**.
- Quy trình xem xét kết quả: **XL-K2027-v1.0**.
- Chương trình đào tạo áp dụng cho khóa: **CT-CNTT-K2027-v1.0**.
- G1 có hai suất; không có ràng buộc phân bổ nguyện vọng liên thông sang nhóm khác trong tình huống này.
- Điểm xét tuyển bằng tổng ba điểm môn cộng 1,0 nếu có chứng chỉ thuộc danh mục hợp lệ tại hạn chót.
- Chính sách cho phép giải trình bằng tài liệu chứng minh điều kiện đã tồn tại tại hạn chót, không chấp nhận chứng chỉ mới có sau hạn để cộng điểm.
- Hội đồng xét tuyển phê duyệt thay đổi kết quả. Cán bộ tiếp nhận và cán bộ xác minh không có quyền tự thu hồi.
- Trong tình huống này, quy trình dành ba ngày làm việc để giải trình từ khi thông báo được xác nhận đã giao; không tính ngày giao. Lịch làm việc do EDU-A công bố và chưa có quyết định gia hạn.
- Suất đang giữ chỉ được giải phóng khi quyết định thu hồi có hiệu lực.

Tại lần chạy **RUN-01**, kết quả đã được phê duyệt:

| Hồ sơ | Điểm môn | Điểm chứng chỉ | Tổng điểm | Kết quả |
|---|---:|---:|---:|---|
| A | 24,7 | 0,0 | 24,7 | Trúng tuyển, giữ một suất |
| B | 23,5 | 1,0 | 24,5 | Trúng tuyển, giữ một suất |
| C | 24,2 | 0,0 | 24,2 | Chờ thứ nhất |
| D | 24,0 | 0,0 | 24,0 | Chờ thứ hai |

B chưa hoàn tất nhập học và chưa phát sinh khoản thu. C và D vẫn đủ điều kiện, còn trong danh sách chờ và chưa rút nguyện vọng.

### 9.2. Diễn biến

Đối soát phát hiện chứng chỉ B đã nộp thuộc người khác. Cán bộ mở vụ việc **CASE-B-01** và lưu nguyên bản minh chứng đã dùng ở RUN-01.

B giải trình rằng đã tải nhầm tệp, đồng thời nộp chứng chỉ đúng tên mình nhưng chứng chỉ này được cấp sau hạn chót.

Kết quả xác minh cho thấy:

- Minh chứng ban đầu không chứng minh quyền được cộng điểm cho B.
- Chứng chỉ mới không đáp ứng điều kiện thời điểm của TS-K2027-v1.2.
- Chưa có kết luận về ý định gian lận của B.
- B vẫn đủ điều kiện dự tuyển cơ bản với 23,5 điểm, nhưng không còn thuộc hai vị trí được phân bổ suất của G1.

### 9.3. Cách xử lý đúng

1. Ghi nhận phản hồi và tệp mới của B vào vụ việc, không thay tệp cũ.
2. Phân biệt việc tiếp nhận chứng cứ giải trình với việc chấp nhận chứng chỉ để cộng điểm.
3. Lập lần tính lại **RUN-02** theo TS-K2027-v1.2: A 24,7; C 24,2; D 24,0; B 23,5.
4. Đề xuất hội đồng xử lý kết quả B và phân bổ lại suất theo quy trình, không tự cập nhật từ màn hình xác minh.
5. Hội đồng phê duyệt thu hồi kết quả trúng tuyển của B, ghi rõ hiệu lực và quyền yêu cầu xem xét tiếp theo.
6. Khi quyết định có hiệu lực, giải phóng đúng một suất G1 và tạo đề nghị cho C theo thứ tự đã xác nhận.
7. Chỉ ghi C đã chấp nhận khi có hành vi xác nhận hợp lệ. Trước đó C có đề nghị đang giữ suất, không phải đã hoàn tất nhập học.
8. Đối chiếu tổng quyền suất: một của A và một đang giữ cho C. D vẫn chờ, không cùng được cấp suất cuối.
9. Gửi thông báo riêng cho B và C, không gửi minh chứng hay lý do riêng của B cho C.
10. Đóng CASE-B-01 sau khi quyết định, quyền suất, trạng thái thông báo và tác vụ liên quan đã được đối soát.

Đây là xử lý điều kiện và xếp hạng. Không được thêm chế tài gian lận khi chưa có căn cứ và quyết định theo quy trình riêng.

### 9.4. Các biến thể cần kiểm chứng

- Nếu chứng chỉ đúng tên B đã hợp lệ trước hạn và được phép bổ sung để đính chính tệp tải nhầm, B có thể vẫn được 24,5 điểm. Không thu hồi chỉ vì từng tải sai tệp.
- Nếu B vẫn nằm trong chỉ tiêu sau khi bỏ điểm cộng, cần xem chính sách có căn cứ thu hồi nào khác không; không suy ra thu hồi từ mọi sai sót.
- Nếu lỗi đối soát chứng chỉ đến từ cơ sở, vẫn phải sửa kết quả đúng phạm vi nhưng không gán lỗi cho người dự tuyển.
- Nếu C đã rút nguyện vọng trước khi được cấp suất, phải dùng danh sách chờ mới và xét D theo chính sách, không phục hồi C từ ảnh chụp cũ.
- Nếu B đã nhập học, cần bổ sung đánh giá hệ quả theo mục 8; không coi tình huống chưa nhập học này là đủ để xử lý mọi trường hợp.

### 9.5. Bộ kết quả bàn giao hoàn chỉnh

Bảng dưới là sản phẩm nghiệp vụ của CASE-B-01 sau khi quyết định thu hồi đã có hiệu lực và đề nghị giữ suất cho C đã được tạo. Đây là mẫu bàn giao để kiểm chứng quy trình, không thay cho văn bản quyết định có chữ ký của cơ sở.

| Thành phần bàn giao | Nội dung đã xác định | Kiểm chứng trước khi đóng |
|---|---|---|
| Phạm vi | EDU-A; CNTT; K2027; D1; G1; hồ sơ B; CASE-B-01 | Không sửa hồ sơ của B tại đợt khác hoặc nhóm chỉ tiêu khác |
| Căn cứ | TS-K2027-v1.2; XL-K2027-v1.0; CT-CNTT-K2027-v1.0 | Lưu liên kết đến phiên bản thực tế, không chỉ nhãn “hiện hành” |
| Minh chứng | Giữ tệp gốc thuộc người khác; lưu riêng tệp B bổ sung sau hạn và kết luận xác minh | Tiếp nhận tệp mới nhưng không dùng tệp đó để cộng 1,0 điểm |
| Lần tính | RUN-01 được giữ nguyên; RUN-02 có A 24,7; C 24,2; D 24,0; B 23,5 | Có đầu vào, thành phần điểm và phạm vi tính lại để tái lập kết quả |
| Quyết định | Hội đồng phê duyệt thu hồi kết quả trúng tuyển B; tham chiếu quyết định gốc và mốc hiệu lực trong bản đã ký | Không thay bản cũ bằng một cờ “không trúng tuyển”; không tự gán nhãn gian lận |
| Quyền suất | G1 có hai suất: A giữ một, C được đề nghị giữ một; D còn chờ; B không còn giữ suất từ mốc hiệu lực | Tổng quyền suất đang chiếm là 2, không cấp thêm khi nhận lại tác vụ |
| Nhập học và khoản thu | B chưa hoàn tất nhập học và chưa phát sinh thu; C chưa được ghi là đã chấp nhận | Không tạo tác vụ hoàn tiền không có khoản thu; không tự xác nhận thay C |
| Thông báo và hoàn tất | B nhận nội dung quyết định/quyền yêu cầu xem xét; C nhận đề nghị riêng theo thời hạn áp dụng | Theo dõi giao thông báo, xử lý gửi lỗi, đối soát rồi mới đóng vụ việc |

Các tiêu chí chấp nhận đi kèm:

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| AC-01 | B đang giữ suất, vụ việc mới mở | Cán bộ ghi nhận chứng chỉ không khớp | Vụ việc chuyển sang xác minh; kết quả và quyền suất B chưa tự mất hiệu lực |
| AC-02 | Tệp mới đúng tên B nhưng được cấp sau hạn, áp TS-K2027-v1.2 | Lập RUN-02 | Điểm cộng B bằng 0,0; tổng 23,5; lưu lý do không chấp nhận cho mục đích cộng điểm |
| AC-03 | Hội đồng đã phê duyệt nhưng chưa đến mốc hiệu lực | Bộ phận xét cấp suất cho C | Chưa được dùng suất của B; tác vụ chờ mốc hiệu lực theo XL-K2027-v1.0 |
| AC-04 | Thu hồi đã có hiệu lực, C vẫn đứng đầu danh sách chờ hợp lệ | Cấp suất rồi nhận lại cùng tác vụ | Chỉ một đề nghị chiếm suất cho C; lần lặp trả lại phân bổ đã có, D vẫn chờ |
| AC-05 | C đã rút nguyện vọng trước thời điểm cấp | Đọc lại danh sách chờ để cấp suất | Không dùng ảnh chụp cũ để cấp cho C; xét D theo chính sách và lưu căn cứ thay đổi |

Ba lựa chọn thiết kế cần giải thích khi bàn giao:

1. **Lưu phiên bản thay vì ghi đè:** RUN-01 và minh chứng cũ giải thích quyết định ban đầu; RUN-02 giải thích thay đổi. Nếu chỉ giữ tổng điểm mới, cơ sở không tái lập được vì sao B từng trúng tuyển.
2. **Tách phê duyệt khỏi hiệu lực và quyền suất:** Cờ “đã duyệt” chưa đủ để tái cấp suất. Kiểm soát theo mốc hiệu lực ngăn B và C cùng chiếm một suất trong giai đoạn chuyển tiếp.
3. **Tách kết luận điều kiện khỏi chế tài và nghiệp vụ sau nhập học:** Chứng chỉ không được cộng điểm chưa chứng minh ý định gian lận; thu hồi tuyển sinh cũng chưa quyết định hoàn phí hoặc hủy tín chỉ. Từng việc cần căn cứ và thẩm quyền riêng.

## 10. Dữ liệu cần có trong một hồ sơ xử lý

Một cấu trúc nghiệp vụ tham khảo:

```text
Vụ việc:
  mã vụ việc; loại yêu cầu; phạm vi; người gửi; kênh; thời điểm nhận
  hồ sơ; nguyện vọng; đợt; nhóm chỉ tiêu
  quyết định bị phản hồi; chính sách xét tuyển; quy trình xử lý
  người phụ trách; hạn xử lý; trạng thái; lý do gia hạn nếu có

Minh chứng và xác minh:
  mã và phiên bản minh chứng; thời điểm nộp; nguồn gốc
  vấn đề cần xác minh; nguồn đối chiếu; thời điểm xác minh
  kết luận; người xác minh; thông tin chưa xác định

Đánh giá tác động:
  dữ liệu trước/sau; phiên bản lần tính
  điểm; điều kiện; thứ hạng; quyền suất bị ảnh hưởng
  trạng thái nhập học; tác vụ cần chuyển bộ phận liên quan

Quyết định và thực hiện:
  căn cứ; thẩm quyền; nội dung; ngày phê duyệt; ngày hiệu lực
  quyết định gốc; quyết định thay thế hoặc thu hồi
  thông báo; trạng thái giao; tác vụ đồng bộ; kết quả đối soát
```

Mỗi vụ việc có thể tham chiếu nhiều minh chứng và nhiều nguyện vọng, nhưng phải chỉ ra kết luận áp dụng cho đối tượng nào. Không dùng một ghi chú tự do duy nhất thay cho quan hệ này.

Phân quyền theo nhiệm vụ: người trả lời trạng thái không cần xem toàn bộ giấy tờ nhân thân; người xét cấp suất không cần xem chi tiết nghi vấn ngoài kết luận đủ dùng. Thời gian lưu và phạm vi truy cập tuân theo chính sách dữ liệu của cơ sở; không giữ bản sao tùy tiện ở hộp thư cá nhân.

## 11. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

### 11.1. Quy tắc cốt lõi

- Không ghi đè minh chứng đã dùng cho một quyết định.
- Không chấp nhận hay bác bỏ tài liệu chỉ dựa vào việc nó được tải lên thành công.
- Không dùng chính sách hiện hành thay cho phiên bản áp dụng mà không có căn cứ chuyển tiếp.
- Không tự thu hồi khi mới có nghi vấn hoặc khi nguồn tra cứu tạm thời không phản hồi.
- Không dùng quyết định bị thu hồi để hoàn tất một bước nhập học mới.
- Không cấp cùng một suất cho hai người, kể cả khi nhận lại sự kiện hoặc có hai người xử lý đồng thời.
- Không đóng vụ việc chỉ vì đã soạn câu trả lời nếu quyết định và hệ quả chưa thực hiện xong.
- Không công khai dữ liệu của người bị thu hồi cho người được gọi từ danh sách chờ.

### 11.2. Các ca kiểm chứng

| Ca | Kỳ vọng có thể kiểm tra |
|---|---|
| Người gửi đúng hạn nhưng cán bộ đọc sau hạn | Xét đúng hạn theo mốc tiếp nhận trong chính sách, không theo lúc đọc |
| Tài liệu chứng minh điều kiện đã có trước hạn | Đánh giá theo quy tắc bổ sung; lưu phiên bản mới và lý do |
| Chứng chỉ mới có sau hạn, chính sách không cho phép | Không cộng điểm chỉ vì tệp mới là thật |
| Nguồn xác minh đang lỗi | Giữ trạng thái chưa kết luận; áp biện pháp tạm thời chỉ khi có căn cứ |
| Đơn vị khảo thí đổi điểm sau phúc khảo | Dùng đúng lần thi, đúng quyết định cập nhật và đúng hồ sơ phụ thuộc |
| Chính sách thay đổi trong lúc xử lý | Kiểm tra điều khoản chuyển tiếp; không âm thầm đổi công thức |
| Sửa dữ liệu không đổi điều kiện hoặc thứ hạng | Đính chính có lịch sử; không mặc định thu hồi |
| Quyết định đã phê duyệt nhưng chưa có hiệu lực | Chưa giải phóng suất nếu chính sách lấy mốc hiệu lực |
| Sự kiện giải phóng suất được gửi lại hai lần | Chỉ có một lần phân bổ suất hợp lệ |
| Hai cán bộ cùng chọn suất cuối | Một phân bổ thành công; lần còn lại đọc lại và không cấp vượt |
| Thông báo thu hồi gửi lỗi | Giữ tác vụ khắc phục mở; không báo đã thông báo thành công |
| Đã nhập học và có đăng ký học phần | Tạo xử lý liên quan theo chính sách; không xóa lịch sử học tập |
| Một lỗi hệ thống ảnh hưởng nhiều hồ sơ | Khoanh vùng toàn bộ tập liên quan, không chỉ sửa hồ sơ phản hồi |

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Tải tệp đính chính lên rồi xóa tệp cũ | Đánh đồng phiên bản mới với dữ liệu đã dùng; không giải thích được quyết định ban đầu | Giữ tệp gốc, tạo phiên bản bổ sung, lưu thời điểm và kết luận chấp nhận cho từng mục đích |
| Kết luận gian lận ngay khi chứng chỉ không khớp hoặc nguồn tra cứu lỗi | Nhầm nghi vấn với sự thật đã xác minh; có thể áp hậu quả sai người | Ghi “chưa xác minh” khi nguồn lỗi; đối chiếu đúng người và cho giải trình; chuyển kết luận về hành vi sang quy trình có thẩm quyền |
| Dùng chính sách mới nhất để tính lại toàn bộ hồ sơ | Bỏ qua khóa tuyển và điều khoản chuyển tiếp; hai người cùng đợt có thể bị xét theo hai bộ tiêu chí | Khóa EDU-A/K2027/D1 và TS-K2027-v1.2; chỉ đổi phiên bản khi có căn cứ chuyển tiếp, lưu cả trước và sau |
| Nhận chứng chỉ mới là cộng điểm, hoặc mọi sai tệp đều dẫn đến thu hồi | Nhầm tính xác thực với điều kiện thời điểm và mức ảnh hưởng; bỏ sót người vẫn đủ điểm | Kiểm tra thời điểm tồn tại điều kiện, quy tắc bổ sung và kết quả tính lại; sai tệp được phép đính chính có thể vẫn giữ kết quả |
| Giải phóng suất lúc mở vụ việc hoặc cấp hai lần khi tác vụ lặp | Dùng chung trạng thái vụ việc/kết quả/quyền suất; nhóm tuyển sinh có thể vượt chỉ tiêu | Chỉ giải phóng khi quyết định có hiệu lực; thao tác cấp suất kiểm tra quyền suất hiện tại và nhận diện phân bổ đã có |
| Thu hồi tuyển sinh rồi xóa đăng ký, điểm thi và tín chỉ đã công nhận | Coi mọi dữ liệu sau nhập học là phần phụ của một cờ trúng tuyển; mất lịch sử và vượt thẩm quyền | Lập danh sách tác động theo CT của khóa, kỳ học, học phần, lớp học phần, lần đăng ký và lần thi; xử lý từng việc theo chính sách học vụ riêng |

## Bài thực hành

Các bài độc lập, không cộng dồn dữ liệu hay quyền suất giữa các bài. Mã, chính sách và lịch ở đây là giả định học tập của EDU-A, không phải thời hạn dùng chung.

### Bài 1. Lập bảng phân loại và tác động

**Đầu vào:** EDU-A/K2027/D1 áp TS-K2027-v1.2: được cộng 1,0 điểm nếu chứng chỉ hợp lệ tại hạn chót; được bổ sung để chứng minh điều kiện đã tồn tại trước hạn. XL-K2027-v1.0 giao hội đồng phê duyệt thay đổi kết quả. Ba hồ sơ riêng biệt:

- E có 22,0 điểm môn, đã cộng 1,0; tải nhầm tệp nhưng xác minh được chứng chỉ đúng tên, hợp lệ trước hạn; được phép đính chính.
- F có 23,0 điểm môn, đã cộng 1,0; chứng chỉ gốc không thuộc F, tệp bổ sung đúng tên được cấp sau hạn.
- G có 24,0 điểm môn, không cộng chứng chỉ; chỉ yêu cầu giải thích công thức, chưa phát hiện sai dữ liệu.

**Đầu ra:** Bảng ba dòng gồm loại xử lý, tổng điểm sau xem xét, tài liệu phải giữ và cấp có quyền đổi kết quả. Nêu rõ điều gì chưa đủ dữ kiện để kết luận; không tự suy ra thu hồi vì đề không cho chỉ tiêu/thứ hạng.

### Bài 2. Tính hạn giải trình và xử lý nguồn lỗi

**Đầu vào:** Vụ H tại EDU-A/K2027 dùng XL-K2027-v1.0, với quy tắc riêng của bài: ba ngày làm việc, không tính ngày giao, hết hạn lúc 17:00 ngày làm việc cuối; làm việc thứ Hai đến thứ Sáu, tuần này không nghỉ lễ; múi giờ UTC+07:00. Thông báo xác nhận giao lúc 10:00 thứ Hai. H gửi giải trình lúc 16:30 thứ Năm; cổng chính thức ghi nhận ngay. Cán bộ đọc lúc 09:00 thứ Sáu và nguồn xác minh chứng chỉ tạm ngừng hoạt động. Chưa có quyết định tạm dừng hay thu hồi.

**Đầu ra:** Tính ngày/giờ hết hạn, kết luận đúng/quá hạn, trạng thái xác minh và ảnh hưởng hiện tại đến quyền suất. Liệt kê ba thông tin cần ghi để tiếp tục xử lý mà không kết luận chứng chỉ sai.

### Bài 3. Kiểm chứng cấp suất cuối và tác vụ lặp

**Đầu vào:** EDU-A/K2027/G2 có đúng một suất vừa được giải phóng bởi quyết định đã có hiệu lực. X (24,3) đứng trước Y (24,1) trong danh sách chờ đã xác nhận; cả hai còn hợp lệ. Chính sách G2 của TS-K2027-v1.2 quy định xét theo thứ tự này và chỉ một đề nghị đang giữ suất. Hai cán bộ cùng thấy suất trống. Cán bộ thứ nhất cấp cho X thành công; cán bộ thứ hai vẫn dùng trạng thái cũ để cấp cho Y. Sau đó tác vụ cấp cho X được nhận lại hai lần; X chưa trả lời đề nghị.

**Đầu ra:** Viết bốn tiêu chí Cho trước–Khi–Thì cho lần cấp đầu, lần cấp cạnh tranh, tác vụ lặp và xác nhận nhập học. Ghi trạng thái cuối của X, Y và số quyền suất đang chiếm; không giả định X đã chấp nhận.

### Bài 4. Thiết kế bàn giao khi đã phát sinh học tập

**Đầu vào:** Vụ J độc lập tại EDU-A/K2027: quyết định thu hồi tuyển sinh đã có hiệu lực. J đã nhập học theo CT-CNTT-K2027-v1.0 và quy chế HV-K2027-v1.0; phiên bản CT mới v2.0 dành cho khóa khác. Các dữ kiện đã ghi nhận:

- CN-J-01 là quyết định công nhận tín chỉ học phần LTCB; LTCB là tiên quyết của học phần CSDL trong CT v1.0. Chưa có quyết định nào thu hồi CN-J-01.
- REG-J-01 là lần đăng ký CSDL vào lớp CSDL-01 kỳ HK1; EX-J-01 là lần thi thuộc lần đăng ký đó, đang chờ quyết định phúc khảo từ khảo thí.
- REG-J-02 là yêu cầu học lại CSDL kỳ HK2, chưa được chấp nhận. Lớp CSDL-02 học thứ Ba 08:00–10:00, trùng lớp khác J đã đăng ký 09:00–11:00; CSDL-02 còn một suất và có danh sách chờ riêng.
- J đã đóng học phí; chính sách HP-K2027-v1.0 yêu cầu tài chính đối soát trước khi phê duyệt hoàn. Đề bài chưa cho quyết định xử lý học vụ sau thu hồi.

**Đầu ra:** Lập bảng bàn giao ít nhất năm dòng: đối tượng cần xử lý, phiên bản/căn cứ, bên chịu trách nhiệm theo chức năng và việc được/chưa được làm. Phải chỉ ra các kiểm tra tiên quyết, trùng lịch, học lại, phúc khảo, công nhận tín chỉ và suất lớp học phần; nêu dữ liệu nào còn thiếu trước khi quyết định hủy hoặc hoàn tiền.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

| Hồ sơ | Xử lý và điểm | Hồ sơ phải giữ / thẩm quyền |
|---|---|---|
| E | Đính chính tệp, giữ 23,0 điểm vì điều kiện đã hợp lệ trước hạn và được phép bổ sung | Giữ tệp nhầm, tệp đúng và kết luận xác minh; hội đồng phê duyệt nếu phải đổi quyết định, không coi người tải tệp là người quyết định |
| F | Không chấp nhận điểm chứng chỉ, tính lại còn 23,0; chưa đủ căn cứ kết luận gian lận | Giữ hai tệp, mốc cấp, RUN trước/sau; hội đồng quyết định giữ/đổi/thu hồi sau đánh giá thứ hạng |
| G | Trả lời có căn cứ, vẫn 24,0 vì chưa có thay đổi dữ liệu | Giữ yêu cầu, công thức đã áp dụng và bản trả lời; không tạo quyết định thu hồi chỉ để đóng phản hồi |

Chưa có nhóm chỉ tiêu, thứ hạng hoặc các căn cứ thu hồi khác nên không kết luận ai bị thu hồi. Việc điểm F giảm mới là đầu vào cho đánh giá lại kết quả.

**Bài 2.** Ba ngày tính hạn là thứ Ba, thứ Tư, thứ Năm; hết hạn 17:00 thứ Năm (UTC+07:00). H được tiếp nhận 16:30 thứ Năm nên đúng hạn; việc cán bộ đọc thứ Sáu không làm H quá hạn. Kết quả xác minh là “chưa xác minh được”, chưa phải “chứng chỉ sai”; quyền suất chưa tự mất khi chưa có quyết định áp dụng. Ghi (1) mốc giao và mốc tiếp nhận, (2) phiên bản minh chứng/nguồn tra cứu cùng thời điểm, dấu vết sự cố, (3) người phụ trách và kế hoạch xác minh lại hoặc kênh đối chiếu được phép. Các dấu vết này tách vấn đề thời hạn khỏi vấn đề giá trị minh chứng.

**Bài 3.**

1. Cho trước suất G2 trống và X đứng đầu hợp lệ; khi cấp cho X thành công; thì tạo một đề nghị giữ suất và ghi quyền suất mới.
2. Cho trước quyền suất đã chuyển sang X; khi cán bộ khác cấp cho Y từ dữ liệu cũ; thì từ chối phân bổ đó và yêu cầu đọc lại, không tăng số suất.
3. Cho trước phân bổ cho X đã tồn tại; khi nhận lại cùng tác vụ hai lần; thì trả lại phân bổ đó, không tạo đề nghị độc lập hoặc thêm quyền suất.
4. Cho trước X chưa phản hồi; khi đối soát nhập học; thì X vẫn ở trạng thái được đề nghị giữ suất, chưa được đánh dấu đã chấp nhận hoặc hoàn tất nhập học.

Cuối bài: X giữ một suất theo đề nghị, Y vẫn chờ, tổng quyền suất đang chiếm bằng 1. Kiểm tra trạng thái và thứ tự phải cùng bảo vệ quyết định phân bổ, không chỉ kiểm tra lúc mở màn hình.

**Bài 4.**

| Đối tượng | Căn cứ/phiên bản | Bên xử lý theo chức năng | Được làm / chưa được làm |
|---|---|---|---|
| Hiệu lực tuyển sinh và hồ sơ J | Quyết định thu hồi đã hiệu lực; TS/XL áp cho vụ J | Tuyển sinh phối hợp đào tạo | Đồng bộ hiệu lực đúng phạm vi; chưa tự xóa hồ sơ, cần quyết định hệ quả học vụ |
| Tiên quyết LTCB và CN-J-01 | CT-CNTT-K2027-v1.0; HV-K2027-v1.0; quyết định CN-J-01 | Đào tạo/cấp có thẩm quyền công nhận | Giữ liên kết tiên quyết với tín chỉ được công nhận; không tự dùng CT v2.0 hoặc hủy CN-J-01 vì thu hồi tuyển sinh |
| REG-J-01 và EX-J-01 | HK1, CSDL, CSDL-01; quy trình phúc khảo áp cho EX-J-01 cần xác nhận | Đào tạo và khảo thí | Giữ riêng lần đăng ký và lần thi, theo dõi quyết định phúc khảo; không tự sửa điểm hoặc xóa lịch sử |
| Yêu cầu học lại REG-J-02 | CT v1.0, HV v1.0; trạng thái kết quả sau phúc khảo | Đào tạo | Chưa chấp nhận học lại chỉ vì có yêu cầu; kiểm tra điều kiện học lại và quyết định cho phép tiếp tục học sau thu hồi |
| Lịch và suất CSDL-02 | HK2; thứ Ba 08:00–10:00 đối chiếu 09:00–11:00; chính sách lớp/chờ cần xác nhận | Bộ phận đăng ký học phần | Phát hiện trùng 09:00–10:00; chưa cấp suất khi điều kiện chưa giải quyết, không dùng danh sách chờ tuyển sinh để cấp suất lớp |
| Khoản học phí J | HP-K2027-v1.0; giao dịch thu và đối soát | Tài chính và cấp phê duyệt hoàn | Xác minh khoản đã thu, nghĩa vụ phát sinh và điều kiện hoàn; chưa tự hoàn hoặc xóa giao dịch |

Còn thiếu quyết định xử lý học vụ sau thu hồi, kết quả phúc khảo, quy tắc/ngoại lệ trùng lịch và học lại áp cho J, phiên bản quy trình chờ/cấp suất lớp và dữ liệu đối soát học phí. Vì vậy chưa thể tự quyết định hủy các lần đăng ký, tín chỉ hay số tiền hoàn. Các bên được nêu theo chức năng; tên đơn vị và người phê duyệt phải khớp phân quyền thực tế của EDU-A.

</details>

## Câu hỏi tự kiểm tra

Dùng dữ kiện EDU-A ở mục 9, trả lời:

1. Khi mới phát hiện chứng chỉ không khớp, có được cho C nhập học ngay không? Vì sao?
2. Chứng chỉ mới của B là thật. Điều đó đã đủ để giữ điểm cộng chưa?
3. Nếu một tác vụ cấp suất cho C bị chạy lại sau khi C đã giữ suất, quyền suất phải thay đổi thế nào?
4. Nếu B yêu cầu phúc khảo điểm một lần thi đầu vào, bộ phận xét tuyển có được tự sửa điểm thi gốc không?
5. Nếu B đã có lần đăng ký một lớp học phần, cần kiểm tra thêm những đối tượng và phiên bản nào trước khi xử lý hệ quả?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Chưa được dùng suất của B cho C: mới có nghi vấn, kết quả B chưa bị thay đổi có hiệu lực và suất chưa được giải phóng.
2. Chưa đủ: TS-K2027-v1.2 yêu cầu điều kiện thời điểm; chứng chỉ được cấp sau hạn không được dùng để cộng điểm trong tình huống này.
3. Không cấp thêm suất và không tạo đề nghị độc lập thứ hai. Tác vụ lặp phải nhận ra phân bổ đã có và trả lại kết quả tương ứng.
4. Không. Cần kết quả từ quy trình khảo thí có thẩm quyền, tham chiếu đúng lần thi rồi mới tính lại xét tuyển.
5. Cần biết chương trình thực tế áp dụng cho K2027, kỳ học, học phần, lớp học phần và từng lần đăng ký; kiểm tra khoản thu, lịch sử kết quả, lần thi và tín chỉ đã công nhận nếu có. Mỗi quyết định hệ quả phải có chính sách học vụ và thẩm quyền phù hợp.

</details>

## Checklist nghiệm thu

- [ ] Định danh vụ việc tới đúng cơ sở, khóa, hồ sơ, nguyện vọng, đợt và nhóm chỉ tiêu; thử một người có hai đợt không bị sửa nhầm.
- [ ] Lưu riêng chính sách xét tuyển, quy trình xử lý và căn cứ chuyển tiếp; kiểm tra không tự chọn phiên bản mới nhất.
- [ ] Giữ được minh chứng đã dùng, phiên bản bổ sung và nguồn kết luận; tái lập được RUN trước/sau bằng điểm thành phần.
- [ ] Tính đúng hạn bằng mốc tiếp nhận và lịch làm việc đã công bố; ghi múi giờ, gia hạn hoặc sự cố kênh nếu có.
- [ ] Kiểm thử nguồn xác minh lỗi vẫn là chưa kết luận, không tự gán gian lận hoặc tự giải phóng suất.
- [ ] Phân biệt điều kiện có trước hạn với chứng chỉ phát sinh sau hạn; có ca sai tệp nhưng không đổi kết quả.
- [ ] Kiểm tra người phê duyệt đúng thẩm quyền; quyết định mới liên kết bản cũ và có mốc hiệu lực trước khi điều chỉnh quyền suất.
- [ ] Chạy ca tranh suất cuối và nhận lại tác vụ: tổng quyền suất không vượt chỉ tiêu, không có đề nghị độc lập trùng.
- [ ] Khi đã nhập học, bàn giao theo CT của khóa; giữ riêng học phần, lớp, kỳ, lần đăng ký, lần thi và tín chỉ; không hủy/hoàn theo một cờ tuyển sinh.
- [ ] Thông báo B/C tách biệt, không lộ minh chứng người khác; chỉ đóng vụ việc sau đối soát hiệu lực, quyền suất và các tác vụ gửi lỗi.

## Kết luận

Giải quyết phản hồi không chỉ là trả lời một đơn, và thu hồi kết quả không chỉ là đổi một cờ trạng thái. Nghiệp vụ cần giữ được chuỗi **dữ liệu đã nộp → xác minh → tính lại → phê duyệt → hiệu lực → thực hiện hệ quả**.

Thiết kế đúng giúp cơ sở sửa sai có căn cứ, cho người dự tuyển cơ hội giải trình, bảo vệ người cùng cạnh tranh chỉ tiêu và ngăn các bộ phận phía sau tiếp tục dùng một kết quả đã hết hiệu lực.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu, không thay thế việc xác định văn bản có hiệu lực cho năm tuyển sinh và loại cơ sở cụ thể. EDU-A là tình huống giả định; thời hạn ba ngày, quyền phê duyệt và quy tắc cộng điểm của ví dụ không được suy ra từ các nguồn này.

1. **Bộ Giáo dục và Đào tạo, Thông tư 06/2026/TT-BGDĐT ban hành Quy chế tuyển sinh đại học và tuyển sinh cao đẳng ngành Giáo dục Mầm non.** Tra nội dung về điều kiện, kiểm tra hồ sơ, trách nhiệm xử lý sai sót và giải quyết phản ánh trong tuyển sinh; đối chiếu văn bản có hiệu lực theo năm cùng đề án/quy chế của đúng trường. Nguồn chính thức: [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=217071&pageid=27160).
2. **Luật Khiếu nại số 02/2011/QH13.** Tra phạm vi, thẩm quyền và trình tự khi một yêu cầu thuộc cơ chế khiếu nại theo luật; không mặc định mọi phản hồi cổng tuyển sinh đều là khiếu nại theo luật này hoặc dùng thời hạn ví dụ làm thời hạn pháp luật. Nguồn chính thức, cần kiểm tra tình trạng hiệu lực khi áp dụng: [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=162374&pageid=27160).
3. **Bộ Giáo dục và Đào tạo, Thông tư 09/2024/TT-BGDĐT về công khai trong hoạt động của các cơ sở giáo dục thuộc hệ thống giáo dục quốc dân.** Tra phạm vi thông tin tuyển sinh phải công khai và trách nhiệm giải trình để thiết kế thông báo/cung cấp căn cứ; phân biệt thông tin công khai với minh chứng cá nhân chỉ được chia sẻ đúng phạm vi. Nguồn chính thức, cần đối chiếu bản sửa đổi/thay thế khi áp dụng: [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=210411&pageid=27160&typegroupid=6).

