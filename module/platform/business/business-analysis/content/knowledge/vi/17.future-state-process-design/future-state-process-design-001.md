# Xác định nguyên tắc thiết kế và tiêu chí cho trạng thái mục tiêu

Một nhóm thống nhất rằng quy trình mới phải “nhanh hơn, ít lỗi hơn, thuận tiện hơn”. Nhóm kỹ thuật đề xuất tự động chuyển phiếu ngay sau khi người dùng nhập số tiền. Bộ phận kiểm soát muốn kiểm tra chứng từ trước. Người vận hành muốn biết ai xử lý khi không tìm được người duyệt. Cả ba đều có lý do, nhưng các khẩu hiệu ban đầu không giúp quyết định phương án nào phù hợp.

BA cần biến mong muốn thành một bộ định hướng có thể dùng để thiết kế, so sánh và kiểm chứng. Bài học này hướng dẫn xác định trạng thái mục tiêu, viết nguyên tắc thiết kế, tách điều kiện bắt buộc khỏi mục tiêu cải thiện và xây dựng tiêu chí có bằng chứng. Kết quả là cơ sở để tiếp tục mô hình hóa To-Be, đặc tả quy tắc, trao đổi với bên triển khai và chuẩn bị nghiệm thu; chưa phải thiết kế chi tiết của toàn bộ hệ thống.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Diễn đạt trạng thái mục tiêu bằng kết quả nghiệp vụ và các điều kiện cần có, thay vì bắt đầu bằng tên phần mềm.
- Phân biệt nhu cầu, mục tiêu, nguyên tắc, ràng buộc, tiêu chí và phương án thiết kế.
- Viết nguyên tắc đủ cụ thể để hướng dẫn một quyết định có đánh đổi.
- Chuyển nguyên tắc thành tiêu chí có phạm vi, cách kiểm chứng và người xác nhận.
- Bảo vệ quy tắc bắt buộc khi đánh giá tốc độ, chi phí, trải nghiệm và khả năng vận hành.
- Nhận diện thông tin còn thiếu trước khi khẳng định một phương án đáp ứng trạng thái mục tiêu.

Ví dụ xuyên suốt sử dụng dữ liệu giả lập về phiếu cần duyệt. Các quy tắc số tiền, chứng từ và cấp duyệt được cho trước. Những mục tiêu thời gian, tên trạng thái, cách ghi nhật ký, cơ chế gửi lại và cách chuyển đổi nêu trong bài là đề xuất học tập, cần được bên có thẩm quyền xác nhận trước khi dùng trong thực tế.

## 2. Trạng thái mục tiêu mô tả điều gì?

Theo tài liệu tác vụ *Define Future State* của IIBA, công việc này xác định những điều kiện cần thiết để đáp ứng nhu cầu nghiệp vụ; đầu ra gồm mô tả trạng thái tương lai, mục tiêu nghiệp vụ và giá trị tiềm năng. Mô tả hiện trạng, chỉ số và định hướng tổ chức là các đầu vào tham chiếu hữu ích. [IIBA — Define Future State](https://www.iiba.org/contentassets/e104280fece64367b0e496d2af79fb39/task-card-define-future-state.pdf).

Trong bài này, **trạng thái mục tiêu** là tập hợp những điều kiện mà tổ chức muốn đạt sau thay đổi trong phạm vi đã thống nhất. Nó có thể bao gồm:

| Thành phần | Câu hỏi cần trả lời | Ví dụ đề xuất trong quy trình phiếu |
|---|---|---|
| Kết quả nghiệp vụ | Người sử dụng và tổ chức đạt được điều gì? | Phiếu đủ điều kiện được chuyển đúng cấp, có thể biết đang chờ ai |
| Quy trình | Công việc đi qua những điều kiện và điểm bàn giao nào? | Kiểm tra tiền, kiểm tra chứng từ, rồi mới chọn cấp |
| Con người và trách nhiệm | Ai thực hiện, quyết định, hỗ trợ và tiếp nhận ngoại lệ? | Có người chịu trách nhiệm với phiếu chưa xác định được người duyệt cụ thể |
| Thông tin | Cần biết gì để hành động và giải thích kết quả? | Số tiền, kết quả kiểm tra chứng từ, cấp đã chọn, thời điểm vào hàng chờ |
| Công cụ và tích hợp | Năng lực nào cần có? | Tra cứu trạng thái, gửi bổ sung, lưu dấu lần định tuyến |
| Kiểm soát và vận hành | Làm sao phát hiện lỗi và duy trì công việc? | Phân quyền, theo dõi hàng chờ, xử lý yêu cầu gửi lại, hỗ trợ khi gián đoạn |

Mô tả “triển khai cổng duyệt điện tử” mới nêu một giải pháp. Mô tả “phiếu hợp lệ và đủ chứng từ được chuyển đúng cấp, có người nhận việc và có dấu vết để đo chờ” nêu những điều kiện cần đạt. Cổng điện tử, công cụ hiện có được cấu hình lại hoặc một quy trình có người hỗ trợ đều có thể là ứng viên để đáp ứng các điều kiện đó.

Trạng thái mục tiêu phải có **ranh giới**. Trong tình huống này, bài tập tập trung từ tiếp nhận thông tin đến chọn đúng cấp và quan sát việc chờ/bắt đầu xử lý. Dữ kiện chưa quy định kết quả chấp thuận hay từ chối, thanh toán, hủy phiếu hoặc ủy quyền khi người duyệt vắng mặt. BA ghi các điểm đó vào danh sách cần làm rõ nếu phạm vi dự án đòi hỏi, thay vì tự tạo chính sách.

## 3. Phân biệt những khái niệm dễ bị trộn lẫn

| Khái niệm | Vai trò | Ví dụ trong bài |
|---|---|---|
| Nhu cầu/vấn đề | Giải thích vì sao cần thay đổi | Giả thuyết khảo sát: phiếu bị chuyển vòng và người gửi khó biết cần bổ sung gì |
| Kết quả mong muốn | Mô tả thay đổi có ý nghĩa với nghiệp vụ | Phiếu đến đúng nơi xử lý với thông tin sử dụng được |
| Mục tiêu đo được | Nêu mức đạt, phạm vi và thời hạn | Đề xuất: trong giai đoạn thí điểm, không ghi nhận sai cấp trên tập phiếu đủ điều kiện đã đối chiếu |
| Nguyên tắc thiết kế | Hướng dẫn lựa chọn xuyên qua nhiều quyết định | Chỉ đưa công việc sang bước sau khi điều kiện đầu vào của bước đó đã được xác nhận |
| Ràng buộc/bất biến bắt buộc | Giới hạn không được vi phạm trong phạm vi áp dụng | Phiếu từ 20 triệu đồng, hợp lệ và đủ chứng từ, phải chọn cấp giám đốc |
| Tiêu chí chấp nhận | Quy định bằng chứng để xác nhận một yêu cầu đã đáp ứng | Ca đúng 20 triệu đồng, đủ chứng từ, được định tuyến đến giám đốc |
| Tiêu chí đánh giá | Giúp so sánh mức phù hợp giữa các phương án | Thời gian người vận hành cần để xử lý một phiếu ngoại lệ trong bài thử |
| Phương án | Cách tổ chức công việc để đạt các điều kiện | Nhân viên xác nhận chứng từ rồi công cụ hỗ trợ chọn cấp |
| Giả định | Điều tạm coi là đúng, cần có người xác minh | Giả định danh mục bộ phận đã ánh xạ được tới người có quyền nhận phiếu |
| Giả thuyết cải thiện | Nhận định về quan hệ nguyên nhân, cần thử | Thông báo thiếu chứng từ rõ hơn sẽ giảm số lần gửi bổ sung |

Một câu có thể cần tách thành nhiều phần. “Tự động chuyển phiếu trong hai phút để giảm chờ 50%” chứa phương án tự động hóa, một ngưỡng thời gian và một kỳ vọng hiệu quả. Nếu chưa có đường cơ sở, chưa biết loại chờ nào và chưa kiểm tra nguyên nhân, BA chưa có cơ sở coi giảm 50% là kết quả đã được chứng minh.

Ngược lại, quy tắc cấp duyệt đã được cung cấp không cần chờ số liệu hiện trạng mới có hiệu lực trong bài tập. Điều cần nghiên cứu là các phương án đáp ứng quy tắc đó và tạo thêm giá trị đến mức nào.

## 4. Đi từ bằng chứng đến định hướng thiết kế

### 4.1. Viết một phát biểu nhu cầu có ranh giới

Một phát biểu hữu ích gồm người gặp vấn đề, bối cảnh, hậu quả và điều chưa biết. Ví dụ giả định:

> Người lập phiếu và người điều phối cần biết phiếu đã đủ điều kiện chuyển duyệt hay chưa và đang chờ ở đâu. Nhóm nghi ngờ việc thiếu hướng dẫn chứng từ và thiếu dấu vết định tuyến gây gửi lại và chuyển vòng. Cần kiểm tra nhật ký và phỏng vấn trước khi kết luận mức ảnh hưởng của từng nguyên nhân.

Cách viết này không biến nghi ngờ thành sự thật. BA có thể tìm bằng chứng qua phỏng vấn, quan sát thao tác, mẫu phiếu, quy định được xác nhận và dữ liệu sự kiện trong phạm vi được phép.

Với mỗi bằng chứng, ghi nguồn, khoảng thời gian, nhóm phiếu, giới hạn dữ liệu và người có thể giải thích. Một mẫu chỉ gồm phiếu đã hoàn tất không đại diện cho những phiếu đang bị kẹt. Một lời phàn nàn có giá trị phát hiện vấn đề nhưng chưa tự xác định tần suất của vấn đề đó.

### 4.2. Thống nhất kết quả trước khi chốt công cụ

Chuyển nhu cầu thành vài kết quả quan sát được:

1. Người gửi biết số tiền không hợp lệ hoặc thiếu chứng từ và biết hành động tiếp theo.
2. Phiếu chỉ được chọn cấp duyệt sau khi đã qua các điều kiện đầu vào.
3. Người điều phối thấy phiếu đang chờ, tuổi chờ và trách nhiệm tiếp nhận.
4. Có thể giải thích lần định tuyến đầu dựa trên dữ liệu và quy tắc áp dụng lúc đó.
5. Nhóm vận hành có cách xử lý tình huống chưa rõ kết quả mà không vô tình tạo thêm công việc trùng.

Đây là các **kết quả đề xuất** để thảo luận. Những điểm liên quan trực tiếp tới thứ tự kiểm tra và ngưỡng cấp duyệt sẽ được đối chiếu với quy tắc bắt buộc ở phần tiếp theo.

### 4.3. Xác định ai xác nhận nội dung nào

BA tổ chức trao đổi và giữ tính nhất quán; BA không mặc nhiên có quyền thay chính sách duyệt. Một cách phân công đề xuất:

| Nội dung | Vai trò cần tham gia/xác nhận |
|---|---|
| Quy tắc tiền, chứng từ, cấp duyệt và cách hiểu ngoại lệ | Chủ quy trình và người có thẩm quyền nghiệp vụ |
| Khả năng làm việc, ngôn ngữ thông báo, nhu cầu hỗ trợ | Đại diện người gửi và người xử lý |
| Danh tính, phân quyền, dữ liệu được ghi và truy cập | Chủ dữ liệu, phụ trách kiểm soát và nhóm kỹ thuật liên quan |
| Khả năng tạo sự kiện, tra cứu và xử lý sự cố | Nhóm triển khai và vận hành |
| Công thức đo, phạm vi thống kê và nguồn dữ liệu | Chủ chỉ số, chủ quy trình và người phân tích dữ liệu |
| Mức đầu tư, thứ tự ưu tiên và chấp nhận đánh đổi | Người bảo trợ hoặc cơ chế quyết định được tổ chức giao quyền |

Các vai trò có thể do cùng một người đảm nhiệm ở tổ chức nhỏ. Điều cần rõ là quyền quyết định và trách nhiệm, không phải số lượng chức danh.

## 5. Chốt những điều kiện bắt buộc của tình huống

Dữ liệu giả lập cho quy định sau:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.**
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại để bổ sung trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ, **dưới 20.000.000 đồng chọn trưởng bộ phận; từ 20.000.000 đồng chọn giám đốc**.
4. Cần đo thời gian chờ và tỷ lệ sai cấp.

Có thể ghi lại thành bảng quy tắc để mọi phương án cùng đối chiếu:

| Mã | Điều kiện | Kết quả phải bảo đảm |
|---|---|---|
| BR-01 | Tiền không phải số nguyên dương, như 0, âm hoặc có phần lẻ | Không đi tiếp sang xét chứng từ/chọn cấp; cần xử lý lỗi tiền |
| BR-02 | Tiền hợp lệ, thiếu chứng từ | Trả bổ sung, chưa chọn cấp duyệt |
| BR-03 | Tiền hợp lệ, đủ chứng từ, tiền < 20.000.000 | Chọn cấp trưởng bộ phận |
| BR-04 | Tiền hợp lệ, đủ chứng từ, tiền ≥ 20.000.000 | Chọn cấp giám đốc |

Các ví dụ ranh giới quan trọng là 19.999.999 đồng và đúng 20.000.000 đồng. Quy tắc dùng số nguyên đồng; không tự làm tròn 19.999.999,5 thành 20.000.000 để cho qua kiểm tra. Cách tiếp nhận dấu phân cách, chuỗi nhập và thông báo lỗi là nội dung cần đặc tả tiếp để việc diễn giải số tiền nhất quán.

“Có tệp đính kèm” chưa đồng nghĩa “đủ chứng từ”. Cần định nghĩa bộ chứng từ cần có, ai/cơ chế nào xác nhận và kết quả xác nhận được dùng ở thời điểm nào. Nếu kết quả chứng từ còn chưa xác định, không mặc định là đủ. Luồng xử lý trạng thái chưa xác định cần được thống nhất; trong lúc chưa rõ, không khẳng định phiếu đã đủ điều kiện chọn cấp.

Bảng trên thể hiện thứ tự quyết định nghiệp vụ. Nó không cấm giao diện cho người dùng chuẩn bị chứng từ sớm; điều bắt buộc là không bỏ qua điều kiện tiền hợp lệ hoặc dùng chứng từ để hợp thức hóa một khoản tiền không hợp lệ.

Hai điểm dễ gây lỗi cần được nói rõ:

- **Chọn cấp** khác **xác định cá nhân nhận việc**. Đúng cấp giám đốc chưa có nghĩa hệ thống đã tìm được đúng người đang có thẩm quyền. Không tìm được cá nhân nhận việc không cho phép hạ cấp tùy tiện.
- **Được chuyển vào hàng chờ** khác **đã bắt đầu xử lý** và khác **đã có quyết định cuối cùng**. Mỗi sự kiện cần có ý nghĩa riêng nếu muốn đo chờ chính xác.

## 6. Viết nguyên tắc để dùng được khi ra quyết định

Một cấu trúc dễ áp dụng gồm **phát biểu — lý do — hệ quả đối với thiết kế**. Hướng dẫn kiến trúc của GOV.UK cũng sử dụng ba thành phần này và yêu cầu làm rõ đánh đổi khi các nguyên tắc xung đột. Đây là tài liệu tham khảo về cách trình bày, không phải chính sách bắt buộc của tình huống học tập. [GOV.UK — Enterprise Architecture Principles](https://architecture.cddo.cabinetoffice.gov.uk/guidance/principles.html).

Mẫu nguyên tắc đề xuất:

```text
Mã và tên:
Phát biểu: Trong phạm vi nào, ưu tiên điều gì khi phải lựa chọn?
Lý do: Nhu cầu/rủi ro/bằng chứng nào khiến nguyên tắc có ích?
Hệ quả: Thiết kế phải thể hiện những điều gì?
Đánh đổi: Chi phí hoặc bất tiện nào có thể phát sinh?
Giới hạn: Điều gì nguyên tắc không tự cho phép quyết định?
Liên kết: Mục tiêu, ràng buộc và tiêu chí liên quan.
```

### P1. Xác nhận điều kiện đầu vào trước khi chuyển trách nhiệm

**Phát biểu:** Bước tiếp theo chỉ nhận công việc khi các điều kiện đầu vào thuộc phạm vi đã được xác nhận; kết quả chưa rõ phải được biểu diễn rõ.

**Lý do:** Chuyển một phiếu thiếu điều kiện sang người duyệt tạo thêm chuyển vòng và có thể gây sai trách nhiệm.

**Hệ quả:** Quy trình thể hiện kiểm tra tiền trước, kiểm tra chứng từ sau và chọn cấp cuối; trả bổ sung có lý do; kết quả chưa xác định không tự chuyển thành đạt. Người nhận biết đang nhận phiếu với phiên bản thông tin nào.

**Đánh đổi và giới hạn:** Có thể cần thêm bước xác nhận chứng từ. Muốn giảm bước này phải chứng minh một cách kiểm tra phù hợp, không được bỏ điều kiện bắt buộc để đạt tốc độ.

### P2. Giảm nhập lại nhưng giữ khả năng xác minh

**Phát biểu:** Thông tin đã có nguồn đáng tin được tái sử dụng khi phù hợp; người sử dụng có thể nhận biết và xử lý thông tin không còn đúng.

**Lý do:** Nhập lại vừa tốn công vừa tạo sai khác, nhưng lấy dữ liệu cũ mà không biết nguồn và độ mới cũng gây lỗi.

**Hệ quả:** Nêu nguồn dữ liệu bộ phận, người nhận và chứng từ; xác định ai được sửa; chỉ rõ thay đổi nào cần kiểm tra hoặc tính lại. Việc sửa số tiền sau một lần định tuyến phải có quy tắc xử lý được xác nhận, không âm thầm sửa dấu vết cũ.

**Đánh đổi và giới hạn:** Tái sử dụng dữ liệu có thể cần tích hợp và quản lý chất lượng. Bài này không tự quy định mọi chỉnh sửa đều tạo phiếu mới hay đều được tiếp tục cùng lượt.

### P3. Mỗi lần bàn giao có người chịu trách nhiệm và đầu ra sử dụng được

**Phát biểu:** Công việc chuyển bước phải cho biết bên giao, bên nhận, trạng thái và thông tin cần để tiếp tục; trường hợp không nhận được phải có người tiếp nhận ngoại lệ.

**Lý do:** Một mũi tên trên sơ đồ không bảo đảm công việc đã có chủ. Thông báo “đã gửi” cũng không tự chứng minh phiếu đã vào hàng chờ của người có quyền.

**Hệ quả:** Phân biệt cấp có thẩm quyền với người được phân công; làm rõ thời điểm nhận hàng chờ; có cách thấy phiếu chưa phân công được. Cơ chế dự phòng cần được nghiệp vụ xác nhận và vẫn giữ đúng cấp.

**Đánh đổi và giới hạn:** Hàng chờ ngoại lệ làm phát sinh nhiệm vụ vận hành. Gắn nhãn “nhóm hỗ trợ” mà không xác nhận người trực, quyền xử lý và đầu ra cần có chưa giải quyết được trách nhiệm.

### P4. Người sử dụng hiểu kết quả và biết bước tiếp theo

**Phát biểu:** Với mỗi kết quả kiểm tra, người liên quan có thể hiểu điều đã xảy ra và hành động phù hợp trong bối cảnh sử dụng của họ.

**Lý do:** Hệ thống có thể thực hiện đúng quy tắc nhưng người gửi vẫn gửi lại liên tục vì thông báo quá chung. GOV.UK khuyến nghị tìm hiểu nhu cầu, dùng dữ liệu và kiểm thử với người sử dụng, đồng thời quan tâm khả năng tiếp cận. Bài học vận dụng các định hướng này vào việc thử thông báo và thao tác. [GOV.UK — Government Design Principles](https://www.gov.uk/guidance/government-design-principles).

**Hệ quả:** Thông báo số tiền sai khác thông báo thiếu chứng từ; không báo “đang chờ duyệt” khi phiếu còn trả bổ sung. Thử với đại diện người gửi và người xử lý, gồm những người cần hỗ trợ thao tác; kiểm tra cách nhận biết lỗi, đọc trạng thái và tìm hành động tiếp theo.

**Đánh đổi và giới hạn:** Hướng dẫn dễ hiểu có thể cần nghiên cứu và điều chỉnh nội dung. Mức độ hài lòng không thay thế bằng chứng đúng quy tắc và không tự chứng minh người dùng hoàn thành được việc.

### P5. Có thể giải thích quyết định bằng thông tin tại thời điểm quyết định

**Phát biểu:** Một lần định tuyến phải có dấu vết đủ để người được phép đối chiếu đầu vào, quy tắc áp dụng và kết quả thực tế.

**Lý do:** Chỉ xem cấp hiện tại có thể che mất lần chọn sai trước đó. Chỉ xem số tiền hiện tại cũng có thể không giải thích được quyết định khi phiếu đã bị sửa.

**Hệ quả:** Đề xuất lưu mã phiếu/lượt, phiên bản thông tin, kết quả kiểm tra, cấp chọn lần đầu, các lần sửa và phiên bản quy tắc. Xác định ai được xem, thời gian giữ dữ liệu và thông tin nào cần bảo vệ. Thu thập vừa đủ cho mục đích đã thống nhất.

**Đánh đổi và giới hạn:** Nhật ký cần chi phí lưu trữ, kiểm soát quyền và cách tra cứu. Không biến yêu cầu giải thích thành việc ghi mọi nội dung nhạy cảm hoặc cho mọi người xem mọi phiếu.

### P6. Gửi lại hoặc mất phản hồi không làm phát sinh tác động ngoài ý định

**Phát biểu:** Khi người dùng gửi lại cùng một yêu cầu hoặc chưa biết lần trước thành công hay chưa, thiết kế cần có cách nhận biết, tra cứu và giải quyết kết quả.

**Lý do:** Mạng chậm và gửi lại là tình huống vận hành có thể xảy ra. Hai thông báo nhận được không mặc nhiên là hai yêu cầu nghiệp vụ độc lập.

**Hệ quả đề xuất:** Thống nhất thế nào là “cùng yêu cầu”, khóa nhận diện, thời hạn áp dụng, cách trả kết quả cũ và cách xử lý cùng mã nhưng nội dung khác. Trong ca gửi lại giống hệt đã được xác nhận thuộc cùng yêu cầu, không tạo thêm một lượt chờ chỉ vì nhận thêm thông điệp.

**Đánh đổi và giới hạn:** Không được gộp mọi phiếu trùng số tiền hoặc cùng người gửi. Cần phân biệt thao tác gửi lại với một lần nộp lại có nội dung đã bổ sung. Quy tắc nhận diện cụ thể là nội dung cần thiết kế tiếp, chưa được cung cấp như một chính sách sẵn có.

### P7. Quan sát được chất lượng toàn luồng cùng với thời gian

**Phát biểu:** Đánh giá quy trình phải cho thấy tính đúng điều kiện, đúng cấp, tình trạng công việc còn mở và thời gian của những bước liên quan.

**Lý do:** Thời gian trung bình thấp có thể xuất hiện vì chỉ tính phiếu dễ đã xử lý, hoặc vì phiếu thiếu điều kiện bị chuyển thẳng đi. Kết quả đó không thể hiện quy trình tốt hơn.

**Hệ quả:** Định nghĩa thời gian chờ và tỷ lệ sai cấp, bổ sung số phiếu vi phạm điều kiện đầu vào và tuổi chờ tại mốc báo cáo. Có nguồn sự kiện và người chịu trách nhiệm giải thích số liệu.

**Đánh đổi và giới hạn:** Thu thập đo lường cần công sức. Không được tự chuyển một mục tiêu giảm chờ thành lý do bỏ kiểm tra tiền hoặc chứng từ.

### P8. Phù hợp với năng lực vận hành và có đường chuyển đổi rõ

**Phát biểu:** Phương án chỉ được coi là khả thi khi có cách vận hành, hỗ trợ, duy trì dữ liệu và xử lý các trường hợp đang dở trong quá trình chuyển đổi.

**Lý do:** Một quy trình tốt trong buổi trình diễn có thể thất bại khi không có người trực hàng chờ, dữ liệu bộ phận sai hoặc quy trình cũ và mới cùng nhận một phiếu.

**Hệ quả:** Ước lượng công sức triển khai và duy trì; làm rõ năng lực người vận hành; xác định cách phân biệt phiếu cũ/mới, trách nhiệm đang mở, phiên bản quy tắc và cách quay về phương án vận hành an toàn nếu thí điểm gặp vấn đề.

**Đánh đổi và giới hạn:** Có thể cần một trạng thái chuyển tiếp với phạm vi nhỏ hơn trạng thái mục tiêu. Chưa đạt hết tiện ích mục tiêu không cho phép vi phạm quy tắc bắt buộc trong phạm vi đang áp dụng.

Không nhất thiết mọi dự án đều dùng tám nguyên tắc. Nhóm nên chọn tập đủ ngắn để nhớ và đủ rõ để xử lý các quyết định quan trọng. Nếu hai nguyên tắc luôn dẫn tới cùng một quyết định và không thêm nội dung, có thể hợp nhất khi nhóm thống nhất bộ định hướng.

## 7. Chuyển nguyên tắc thành tiêu chí có thể kiểm chứng

### 7.1. Một tiêu chí đầy đủ cần gì?

Dùng cấu trúc sau:

> Với **đối tượng và điều kiện áp dụng**, khi **tình huống xảy ra**, phải quan sát được **kết quả**, được kiểm chứng bằng **phương pháp/nguồn dữ liệu**, theo **mức đạt**, do **vai trò xác nhận**.

Ví dụ “định tuyến chính xác” chưa đủ rõ. Có thể viết:

> Với phiếu có số tiền đúng 20.000.000 đồng và chứng từ được xác nhận đầy đủ, khi thực hiện lần chọn cấp đầu tiên, cấp được chọn phải là giám đốc; xác minh bằng kết quả xử lý và dấu vết của lần đó; chủ quy trình xác nhận kết quả mong đợi.

Câu này không quy định cách lập trình. Nó mô tả kết quả mà mọi phương án phải đáp ứng.

Đối với mục tiêu cải thiện, cần thêm kỳ đo, tập đối tượng và cách so sánh. “Giảm thời gian chờ” chưa cho biết giảm thời gian chờ nào, so với gì, áp dụng cho phiếu nào và có bỏ sót công việc còn mở không.

### 7.2. Phân nhóm tiêu chí để tránh chấm điểm sai

| Nhóm | Cách dùng | Ví dụ |
|---|---|---|
| Điều kiện bắt buộc | Xét đạt/không đạt; chưa có bằng chứng thì ghi chưa chứng minh | Đúng thứ tự tiền → chứng từ → cấp và đúng ngưỡng 20 triệu |
| Tiêu chí đánh giá phương án | So sánh mức phù hợp sau khi qua điều kiện bắt buộc | Công sức thao tác, chi phí duy trì, khả năng cấu hình, dễ tra cứu |
| Mục tiêu thí điểm/vận hành | Đánh giá kết quả trên phạm vi và kỳ đo đã thống nhất | Tỷ lệ sai cấp quan sát, phân bố chờ và tuổi hàng chờ |
| Điều kiện sẵn sàng chuyển đổi | Xác nhận có thể áp dụng trong phạm vi được duyệt | Đã phân công người tiếp nhận phiếu cũ/mới và thử tình huống gián đoạn |

Không cộng điểm “giao diện đẹp” để bù cho việc chọn trưởng bộ phận ở mức 20 triệu đồng. Một phương án chưa chứng minh điều kiện bắt buộc cần bổ sung bằng chứng hoặc sửa thiết kế trước khi được coi là đạt. Chi phí thấp cũng không làm thay đổi quy tắc đã cho.

### 7.3. Ma trận liên kết minh họa

Trong bảng sau, BR là quy tắc được cho trước; các tiêu chí TC khác là đề xuất cách cụ thể hóa và cần được xác nhận. Các vai trò xác nhận cũng là đề xuất.

| Mã | Nhu cầu/nguyên tắc | Tiêu chí | Bằng chứng cần có | Người xác nhận |
|---|---|---|---|---|
| TC-01 | BR-01, P1 | Tiền 0, âm, có phần lẻ không đi tiếp sang chọn cấp; tiền 1 đồng được qua điều kiện tiền | Ca thử và dấu vết thứ tự xử lý | Chủ quy trình |
| TC-02 | BR-02, P1 | Phiếu tiền hợp lệ nhưng thiếu chứng từ được trả bổ sung, chưa chọn cấp | Ca thiếu chứng từ và lịch sử xử lý | Chủ quy trình |
| TC-03 | BR-03/04 | 19.999.999 đồng chọn trưởng bộ phận; 20.000.000 đồng chọn giám đốc, với chứng từ đủ | Ca ranh giới và kết quả lần đầu | Chủ quy trình |
| TC-04 | P3 | Khi không tìm được người nhận đúng cấp, phiếu không tự hạ cấp; có chủ tiếp nhận ngoại lệ theo cơ chế được duyệt | Mô phỏng thiếu ánh xạ người nhận | Chủ quy trình, vận hành |
| TC-05 | P4 | Người thử xác định đúng lý do trả và hành động tiếp theo theo kịch bản đã chốt | Quan sát thao tác và câu trả lời; tiêu chuẩn đạt phải chốt trước buổi thử | Đại diện người dùng |
| TC-06 | P5 | Đối chiếu được đầu vào và cấp thực tế của lần định tuyến đầu dù cấp sau đó đã sửa | Hồ sơ một phiếu có sửa cấp và lịch sử | Chủ quy trình, chủ dữ liệu |
| TC-07 | P6 | Gửi lại cùng yêu cầu theo định nghĩa đã chốt không tạo thêm lượt hàng chờ; trường hợp cùng mã khác nội dung được xử lý riêng | Ca gửi lại, mất phản hồi, xung đột nội dung | Nghiệp vụ, kỹ thuật, vận hành |
| TC-08 | P7 | Tính lại được chỉ số từ sự kiện gốc; báo cáo có tuổi chờ của phiếu chưa bắt đầu xử lý | Tập sự kiện mẫu, bảng tính đối chiếu | Chủ chỉ số |
| TC-09 | P5 | Người không có quyền không xem được chứng từ ngoài phạm vi được giao | Ma trận quyền được duyệt và ca truy cập | Chủ dữ liệu/kiểm soát |
| TC-10 | P8 | Phiếu đang mở có bên chịu trách nhiệm trong thời điểm chuyển đổi; không được xử lý đồng thời ngoài quy tắc đã chốt | Diễn tập chuyển đổi với phiếu dở | Chủ quy trình, vận hành |

Việc có đủ dòng trong ma trận chưa chứng minh hệ thống đã đáp ứng. Cần phân biệt: **đã định nghĩa tiêu chí**, **đã thống nhất tiêu chí**, **đã thu được bằng chứng** và **đã xác nhận đạt**. Bài học đang tạo cơ sở thiết kế; chưa khẳng định các bước triển khai hay nghiệm thu đã diễn ra.

Một tập ca thử đúng hết cũng không chứng minh mọi tình huống ngoài tập đã đúng. Vì vậy, ngoài ca đại diện, cần lý giải thiết kế xử lý các điều kiện bắt buộc như thế nào và giới hạn bằng chứng đang có.

## 8. Thiết kế phép đo ngay trong tiêu chí

Yêu cầu tình huống là đo thời gian chờ và tỷ lệ sai cấp. Những công thức dưới đây là **đề xuất định nghĩa đo**, không phải công thức bắt buộc được cung cấp sẵn. Cần xác nhận phạm vi trước khi dùng để đánh giá.

### 8.1. Thời gian chờ duyệt

Đề xuất đo theo từng lượt vào hàng chờ:

```text
Thời gian chờ của một lượt đã bắt đầu xử lý
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tuổi chờ của lượt chưa bắt đầu xử lý tại mốc báo cáo
= Mốc báo cáo − Thời điểm vào hàng chờ duyệt
```

Ví dụ giả lập theo thời gian lịch, cùng ngày và cùng múi giờ:

| Lượt | Vào hàng chờ | Bắt đầu xử lý | Mốc báo cáo | Diễn giải |
|---|---|---|---|---|
| Q-01 | 09:00 | 09:30 | 12:00 | Thời gian chờ đã kết thúc: 30 phút |
| Q-02 | 09:10 | Chưa có | 12:00 | Còn mở; tuổi chờ: 170 phút |
| Q-03 | 10:00 | 10:10 | 12:00 | Thời gian chờ đã kết thúc: 10 phút |

Trung bình của hai lượt đã bắt đầu xử lý là `(30 + 10) / 2 = 20 phút`. Con số này cần được báo cùng việc còn Q-02 đang chờ 170 phút; không gán thời gian chờ bằng 0 cho Q-02 và không tuyên bố toàn bộ hàng chờ có mức chờ trung bình 20 phút.

Trước khi chốt tiêu chí, cần thống nhất:

- Dùng thời gian lịch hay thời gian làm việc; lịch nghỉ và múi giờ nào áp dụng.
- Sự kiện nào xác nhận “vào hàng chờ” và “bắt đầu xử lý”. Mở màn hình xem thử có được tính là bắt đầu không?
- Một phiếu có nhiều lượt vào hàng chờ được nhận diện từng lượt ra sao; thời gian chờ lần đầu khác tổng chờ nhiều lượt thế nào.
- Thời gian người gửi bổ sung chứng từ được theo dõi riêng hay đưa vào chỉ số đầu cuối nào; nó chưa phải chờ duyệt theo công thức trên.
- Cách xử lý sự kiện thiếu, trùng hoặc có thời điểm bất hợp lý. Không tự ép chênh lệch âm về 0 để làm báo cáo hợp lệ.
- Kỳ báo cáo chọn theo thời điểm vào hàng chờ hay bắt đầu xử lý; phải nêu rõ để người đọc hiểu tập dữ liệu.

Thời điểm có quyết định cuối không thay được thời điểm bắt đầu xử lý. Nếu chỉ có hai mốc vào hàng chờ và quyết định cuối, phép trừ sẽ đo một khoảng gồm cả chờ lẫn xử lý, không đúng định nghĩa chờ ở đây.

### 8.2. Tỷ lệ sai cấp ở lần định tuyến đầu

Đề xuất:

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cấp đúng được suy ra từ số tiền và quy tắc áp dụng cho lần đó. Cấp thực tế phải là cấp thực sự được chọn lần đầu, không thay bằng cấp sau khi sửa.

Ví dụ có bốn phiếu hợp lệ và đủ chứng từ được định tuyến lần đầu, trong đó một phiếu 20 triệu đồng bị chọn trưởng bộ phận. Tỷ lệ theo định nghĩa trên là `1 / 4 × 100% = 25%`. Nếu có thêm một phiếu thiếu chứng từ vẫn bị đưa sang duyệt, đó là **một vi phạm điều kiện đầu vào**, cần báo riêng; không thêm phiếu này vào mẫu số bốn phiếu đủ điều kiện để làm tỷ lệ thấp đi.

Nếu mẫu số bằng 0, kết quả là “chưa đánh giá được trên kỳ này”, không tự báo 0%. Nếu không giữ được lần định tuyến đầu, cần báo hạn chế dữ liệu; cấp hiện tại đúng không chứng minh lần đầu đã đúng.

### 8.3. Viết mục tiêu số có căn cứ

Trong ví dụ, “không sai cấp” là định hướng chất lượng phù hợp với quy tắc bắt buộc. Có thể đề xuất tiêu chí thí điểm “tỷ lệ sai cấp quan sát là 0% trên tập phiếu đủ điều kiện đã đối chiếu trong kỳ xác định”. Tuy nhiên, không có lỗi trong một mẫu hữu hạn chưa chứng minh mọi trường hợp sẽ không có lỗi.

Đối với chờ, dữ kiện chưa có đường cơ sở. Cách làm phù hợp là:

1. Chốt định nghĩa sự kiện, tập phiếu và cách xử lý công việc còn mở.
2. Thu đường cơ sở đủ tin cậy và ghi các giới hạn.
3. Xác định nguyên nhân có thể tác động và năng lực người xử lý.
4. Thống nhất ngưỡng mục tiêu, kỳ đo và điều kiện so sánh.
5. Đánh giá cả chờ, tuổi hàng chờ, đúng điều kiện và đúng cấp.

Có thể dùng một ngưỡng giả định để thử cách viết, chẳng hạn “ít nhất 90% lượt đủ điều kiện trong kỳ thí điểm bắt đầu xử lý trong 4 giờ làm việc”. Phải ghi rõ đây là **mục tiêu đề xuất, chưa được xác nhận**, định nghĩa lịch làm việc và cách đối xử với lượt chưa bắt đầu. Với những lượt chưa quan sát đủ 4 giờ làm việc, cần quy ước đánh giá riêng hoặc tiếp tục theo dõi; không tự coi chúng đã đạt.

Khi so sánh trước/sau, giữ phạm vi và cách tính tương thích; xem khác biệt về loại phiếu, khối lượng, người trực và thời kỳ. Không suy ra nguyên nhân cải thiện chỉ từ một trung bình chung giảm xuống.

## 9. Dùng nguyên tắc để so sánh phương án và xử lý đánh đổi

### 9.1. Loại mâu thuẫn với điều kiện bắt buộc trước

Giả sử nhóm đang xem xét ba ý tưởng quy trình, hoàn toàn là ví dụ đề xuất trong tình huống phiếu:

| Ý tưởng | Cách vận hành | Kết luận ở bước điều kiện bắt buộc |
|---|---|---|
| A | Người tiếp nhận kiểm tra tiền và chứng từ theo hướng dẫn; công cụ hỗ trợ chọn cấp và ghi lịch sử | Có hướng đáp ứng; cần kiểm chứng thực tế và khả năng tuân thủ |
| B | Công cụ kiểm tra tiền; người phụ trách xác nhận chứng từ; sau đó công cụ chọn cấp và ghi sự kiện | Có hướng đáp ứng; cần kiểm chứng tích hợp, quyền và ngoại lệ |
| C | Công cụ chọn cấp ngay khi có tiền để tiết kiệm thời gian; chứng từ bổ sung sau | Mâu thuẫn BR-02, không đủ điều kiện với thiết kế hiện tại |

A và B chưa được công nhận đạt chỉ từ mô tả. Mỗi phương án phải cung cấp bằng chứng cho các điều kiện bắt buộc. C cần sửa luồng; không đưa vào bảng chấm điểm để dùng tốc độ bù cho việc chọn cấp trước khi đủ chứng từ.

Đây là ví dụ so sánh cách tổ chức quy trình phiếu, không phải bài lựa chọn nhà cung cấp. Khi chưa biết công sức thực tế, không tự gán B “nhanh gấp hai lần” hoặc A “rẻ hơn 30%”.

### 9.2. So sánh phần có thể đánh đổi bằng bằng chứng

Sau khi chứng minh điều kiện bắt buộc, A và B có thể được đánh giá theo những câu hỏi sau:

| Khía cạnh | Bằng chứng cần tìm | Quyết định có thể thay đổi |
|---|---|---|
| Công sức người tiếp nhận | Thử với tập phiếu và ngoại lệ tương đương, ghi thời gian thao tác | Mức tự động hóa đáng đầu tư |
| Chờ thực tế | Quan sát năng lực người duyệt và phân bố lượt đến | Có cần thay đổi tổ chức hàng chờ bên cạnh hỗ trợ chọn cấp |
| Dễ sửa quy tắc | Thử thay đổi một quy tắc giả lập trong môi trường thử, kiểm tra quyền và phiên bản | Cơ chế cấu hình và trách nhiệm bảo trì |
| Khả năng giải thích | Tra một lần chọn sai đã sửa lại | Mức dữ liệu và lịch sử phải giữ |
| Vận hành khi mất phản hồi | Thử tra cứu, gửi lại và đối chiếu | Cơ chế phục hồi và nhiệm vụ hỗ trợ |
| Công sức toàn vòng đời | Ước lượng triển khai, đào tạo, giám sát, hỗ trợ và thay đổi | Phạm vi thí điểm và ngân sách |

Nếu dùng trọng số, cần chốt cách đo, thang điểm và trọng số trước khi xem kết quả; ghi nguồn bằng chứng cho từng điểm. Không coi “chưa biết” là “đạt” hoặc tự đổi thành điểm trung bình. Thử xem thay đổi hợp lý của trọng số có làm đảo thứ tự ưu tiên không; nếu có, quyết định nhạy với ưu tiên và cần được trình bày rõ.

### 9.3. Ghi nhận một đánh đổi có thể xem xét lại

Ví dụ đề xuất:

> Nhóm chọn thí điểm cách B trong một bộ phận, với người phụ trách xác nhận chứng từ trước khi công cụ chọn cấp. Lý do là cần giữ kiểm soát nội dung chứng từ trong khi thử khả năng giảm thao tác chọn cấp. Nhóm chấp nhận chi phí đào tạo và một hàng chờ xác nhận, theo dõi tuổi chờ ở cả bước này. Quyết định phụ thuộc vào khả năng tạo sự kiện và bố trí người trực; nếu chưa chứng minh được, chưa mở rộng phạm vi. Chủ quy trình xác nhận phạm vi, nhóm vận hành xác nhận cách hỗ trợ, chủ chỉ số xác nhận phép đo.

Bản ghi hữu ích cần có quyết định, các phương án đã cân nhắc, lý do, bằng chứng, giả định, người có quyền xác nhận và điều kiện xem xét lại. “Nhóm đồng ý” mà không rõ ai chịu trách nhiệm với giả định còn mở chưa đủ cho các bước sau.

Một đánh đổi giữa thời gian và công sức có thể được chấp nhận trong thẩm quyền phù hợp. Một thay đổi quy tắc bắt buộc là vấn đề khác: cần quyết định nghiệp vụ có thẩm quyền và cập nhật phạm vi áp dụng, không được ẩn dưới tên “ngoại lệ kỹ thuật”. Trong bài tập này, các quy tắc đã cho phải được giữ nguyên.

## 10. Mô tả cả trạng thái chuyển tiếp

Trạng thái mục tiêu có thể cần nhiều bước để đạt. **Trạng thái chuyển tiếp** là cách tổ chức công việc trong một giai đoạn thay đổi; nó cũng cần tiêu chí và trách nhiệm rõ.

Ví dụ giả định, tổ chức thí điểm công cụ mới ở một bộ phận trong khi các bộ phận khác tiếp tục quy trình hiện tại. Trước khi áp dụng, cần trả lời:

1. **Phiếu nào thuộc phạm vi mới?** Dùng quy tắc phân định theo bộ phận, thời điểm hoặc thuộc tính đã thống nhất; mọi người có cùng cách nhận biết.
2. **Phiếu đang mở do ai xử lý?** Không tự chuyển tất cả phiếu cũ chỉ vì công cụ mới đã hoạt động. Nếu chuyển, cần xác nhận dữ liệu, lịch sử, chủ tiếp nhận và tình trạng chờ.
3. **Quy tắc nào áp dụng cho từng lượt?** Lưu phiên bản phù hợp. Nếu chính sách thay đổi trong tương lai, cần quy tắc hiệu lực cho phiếu đã nộp, đang bổ sung và đang chờ; không mặc định áp dụng hồi tố.
4. **Một phiếu được nhận diện ra sao giữa hai cách làm?** Thống nhất mã liên kết và nơi quản lý trách nhiệm để tránh tạo hai công việc độc lập cho cùng một yêu cầu.
5. **Khi gián đoạn, ai được làm gì?** Cách tra cứu, ghi nhận tạm, khôi phục và đối chiếu phải được xác nhận; không tự cấp quyền duyệt thay hoặc bỏ chứng từ.
6. **Đo trước/sau thế nào?** Ghi rõ phiếu đã chuyển hệ thống và các mốc thời gian được giữ hay thiếu. Không khởi tạo lại thời điểm vào hàng chờ để làm mất phần đã chờ.

Có thể đề xuất ba điều kiện trước khi mở phạm vi: người vận hành đã thực hiện được ca thông thường và ca ngoại lệ; dấu vết cần đo đã đối chiếu được; mọi phiếu dở trong tập chuyển thử có chủ tiếp nhận. Các điều kiện này cần mức đạt cụ thể, người xác nhận và bằng chứng, giống tiêu chí thiết kế khác.

Đường chuyển đổi làm rõ tính khả thi của trạng thái mục tiêu. Nó không tự thay thế quyết định cho phép triển khai của tổ chức.

## 11. Bộ mô tả trạng thái mục tiêu tối thiểu

BA có thể chuẩn bị một tài liệu ngắn theo cấu trúc sau và liên kết tới mô hình, quy tắc hoặc đặc tả chi tiết khi những tài liệu đó được xây dựng:

```text
1. Nhu cầu và bằng chứng
   Người gặp vấn đề, hậu quả, đường cơ sở, giới hạn thông tin.
2. Phạm vi
   Điểm bắt đầu/kết thúc, đối tượng, phần chưa được quyết định.
3. Kết quả mong muốn và mục tiêu
   Mã mục tiêu, chỉ số, mức đạt, kỳ đo, trạng thái xác nhận.
4. Điều kiện bắt buộc
   Mã quy tắc, nguồn, phạm vi hiệu lực, người xác nhận.
5. Nguyên tắc thiết kế
   Phát biểu, lý do, hệ quả, đánh đổi và giới hạn.
6. Mô tả điều kiện cần có
   Quy trình, trách nhiệm, thông tin, công cụ, kiểm soát, vận hành.
7. Tiêu chí và bằng chứng
   Liên kết về mục tiêu/nguyên tắc, cách kiểm chứng, người xác nhận.
8. Phương án và quyết định
   Điều kiện đủ tư cách, so sánh, giả định và lý do lựa chọn.
9. Chuyển tiếp và vấn đề còn mở
   Phiếu dở, trách nhiệm, đo lường, quyết định cần bổ sung.
```

Tài liệu cần ghi rõ trạng thái của từng thông tin, chẳng hạn “đã cho”, “đề xuất”, “đã xác nhận” hoặc “chưa có bằng chứng”. Tránh dùng một chữ “đã thống nhất” cho cả bộ tài liệu khi các mục tiêu số vẫn đang chờ xác nhận.

Khi trao đổi với bên triển khai, một chuỗi liên kết hữu ích là:

```text
Nhu cầu → Kết quả → Nguyên tắc → Tiêu chí
                         ↘ Quyết định thiết kế → Bằng chứng kiểm chứng
Điều kiện bắt buộc ───────→ giới hạn mọi phương án trong phạm vi
```

Ví dụ, nhu cầu giảm chuyển vòng liên kết với P1; P1 liên kết TC-02; TC-02 tạo ca phiếu tiền hợp lệ nhưng thiếu chứng từ; kết quả mong đợi là trả bổ sung và chưa chọn cấp. Từ đó nhóm mô hình hóa To-Be và đặc tả quyết định có một điểm kiểm chứng rõ.

Trước khi coi bộ định hướng đủ để thiết kế tiếp, nhóm có thể tự hỏi: nguyên tắc nào chưa dẫn tới một quyết định cụ thể; tiêu chí nào chưa có cách lấy bằng chứng; giả định nào nếu sai sẽ làm phương án không thể vận hành? Các câu hỏi này giúp hoàn thiện đầu vào thiết kế, không có nghĩa một quy trình thực tế đã được nghiệm thu.

## 12. Các ca cần dùng để thử bộ tiêu chí

Bảng sau minh họa phạm vi ca; không chỉ thử một phiếu thông thường rồi kết luận thiết kế đã đầy đủ. Cột cuối phân biệt quy tắc đã cho và phần thiết kế cần được xác nhận.

| Ca | Dữ liệu/tình huống | Điều cần quan sát |
|---|---|---|
| A | Tiền 0, có chứng từ | Tiền không hợp lệ; không chọn cấp theo BR-01 |
| B | Tiền 19.999.999 đồng, chứng từ đủ | Chọn trưởng bộ phận theo BR-03 |
| C | Tiền 20.000.000 đồng, chứng từ đủ | Chọn giám đốc theo BR-04 |
| D | Tiền 25.000.000 đồng, thiếu chứng từ | Trả bổ sung trước khi chọn cấp theo BR-02 |
| E | Tiền 10.000.000 đồng, kết quả chứng từ chưa rõ | Không coi là đủ; cần luồng xử lý chưa xác định được xác nhận |
| F | Tiền 20.000.000 đồng, đủ chứng từ, chưa ánh xạ được cá nhân nhận | Vẫn giữ cấp giám đốc; thử cơ chế tiếp nhận ngoại lệ được đề xuất |
| G | Lần đầu chọn sai cấp, sau đó sửa đúng | Giữ được cấp lần đầu để đối chiếu; tiêu chí dấu vết là đề xuất |
| H | Mất phản hồi rồi gửi lại cùng yêu cầu | Thử nhận diện và tra cứu theo quy tắc gửi lại đã thống nhất |
| I | Phiếu vẫn đang chờ ở mốc báo cáo | Có tuổi chờ; không ghi thời gian chờ hoàn tất bằng 0 |
| J | Phiếu đang mở khi chuyển sang công cụ mới | Xác định được chủ tiếp nhận, mốc chờ và phiên bản quy tắc áp dụng |

Các ca F, H và J có thể chưa có kết quả chi tiết duy nhất vì cần quyết định thiết kế bổ sung. BA phải nêu đúng điều còn thiếu và giới hạn được biết, thay vì tạo một kết quả tưởng như đã được nghiệp vụ chấp thuận.

## 13. Bài tập thực hành

Hãy làm bài trước khi đọc phần tự đối chiếu. Các bảng dưới đây dùng dữ liệu giả lập độc lập để luyện kỹ năng trong bài học.

### Bài 1 — Tách điều kiện bắt buộc khỏi mong muốn

Một nhóm nêu bốn câu:

1. “Phiếu từ 20 triệu đồng và đủ chứng từ phải chọn cấp giám đốc; tiền phải hợp lệ trước.”
2. “Cần làm hệ thống hiện đại và thân thiện.”
3. “Mọi phiếu phải tự động chuyển cấp ngay khi nhập số tiền, rồi bổ sung chứng từ sau.”
4. “Mục tiêu đề xuất là giảm chờ 40% sau triển khai.”

Yêu cầu:

- Phân loại nội dung từng câu; chỉ ra câu nào mâu thuẫn dữ kiện bắt buộc và câu nào còn thiếu định nghĩa/bằng chứng.
- Viết lại câu 2 thành một nguyên tắc có lý do và ít nhất hai hệ quả kiểm chứng được.
- Nêu ít nhất ba thông tin cần bổ sung trước khi xác nhận câu 4 là mục tiêu đánh giá có thể sử dụng.

### Bài 2 — Lập ma trận tiêu chí trước khi chọn cách làm

Nhóm cân nhắc phương án dùng công cụ kiểm tra tiền và chọn cấp, còn người phụ trách xác nhận chứng từ. Chưa biết cách xử lý khi thiếu người nhận đúng cấp hoặc mất phản hồi lúc gửi.

Dữ kiện quy tắc vẫn là: tiền nguyên dương được kiểm tra trước; tiền hợp lệ nhưng thiếu chứng từ trả bổ sung trước khi chọn cấp; đủ điều kiện thì dưới 20 triệu đồng chọn trưởng bộ phận, từ 20 triệu đồng chọn giám đốc.

Hãy lập sáu tiêu chí:

- Ba tiêu chí bám điều kiện bắt buộc, gồm một ca ranh giới.
- Một tiêu chí trách nhiệm khi thiếu người nhận.
- Một tiêu chí về gửi lại/mất phản hồi.
- Một tiêu chí giúp đo lường.

Mỗi tiêu chí phải có tình huống, kết quả mong đợi, bằng chứng và vai trò xác nhận đề xuất. Với phần chưa có chính sách, ghi rõ quyết định cần bổ sung. Sau đó nêu liệu đã đủ cơ sở công nhận phương án đạt toàn bộ tiêu chí hay chưa.

### Bài 3 — Đối chiếu số liệu với tiêu chí

Trong một kỳ giả lập, có các lần định tuyến đầu sau. Số tiền ở cả năm dòng đều là số nguyên dương:

| Phiếu | Số tiền (đồng) | Chứng từ tại lần định tuyến đầu | Cấp thực tế lần đầu | Thông tin sau đó |
|---|---:|---|---|---|
| P-01 | 10.000.000 | Đủ | Trưởng bộ phận | Giữ nguyên |
| P-02 | 20.000.000 | Đủ | Trưởng bộ phận | Đã sửa thành giám đốc |
| P-03 | 25.000.000 | Đủ | Giám đốc | Giữ nguyên |
| P-04 | 19.999.999 | Đủ | Trưởng bộ phận | Giữ nguyên |
| P-05 | 12.000.000 | Thiếu | Trưởng bộ phận | Sau đó mới trả bổ sung |

Dữ liệu hàng chờ của ba lượt đủ điều kiện khác, cùng ngày và cùng múi giờ, tính theo thời gian lịch:

| Lượt | Vào hàng chờ | Bắt đầu xử lý | Mốc báo cáo |
|---|---|---|---|
| W-01 | 08:00 | 08:20 | 11:00 |
| W-02 | 08:30 | Chưa bắt đầu | 11:00 |
| W-03 | 09:00 | 09:40 | 11:00 |

Yêu cầu:

1. Tính tỷ lệ sai cấp lần đầu theo định nghĩa trong bài và nêu vi phạm khác cần báo.
2. Tính chờ đã kết thúc của W-01, W-03 và tuổi chờ của W-02.
3. Nhận xét hai phát biểu: “Hiện mọi phiếu đã về đúng cấp nên tỷ lệ sai cấp là 0%”; “Trung bình chờ là 30 phút nên toàn bộ hàng chờ đang tốt”.
4. Nêu một trường thông tin cần giữ thêm nếu muốn chuyển những phiếu đang mở sang công cụ mới mà không mất khả năng đo chờ.

### Bài 4 — Viết bản ghi một quyết định thiết kế

Giả định nhóm muốn thí điểm phạm vi một bộ phận, chưa có đường cơ sở thời gian chờ, và chưa có bằng chứng cho cách gửi lại sau mất phản hồi.

Viết một bản ghi ngắn gồm kết quả mong muốn, điều kiện bắt buộc, lựa chọn tạm thời, ít nhất hai giả định, bằng chứng cần thu và điều kiện trước khi mở rộng. Không tự coi mục tiêu giảm chờ 40% là đã được chứng minh hoặc cơ chế gửi lại là đã hoạt động.

## 14. Gợi ý tự đối chiếu

### Bài 1

- Câu 1 là nội dung quy tắc bắt buộc trong phạm vi phiếu hợp lệ và đủ chứng từ; cần đi cùng các quy tắc còn lại, đặc biệt trả bổ sung khi thiếu chứng từ.
- Câu 2 là mong muốn còn mơ hồ. Chưa có đối tượng, quyết định thiết kế hoặc bằng chứng để đánh giá “hiện đại” và “thân thiện”.
- Câu 3 chứa phương án tự động hóa nhưng mâu thuẫn thứ tự chứng từ trước chọn cấp. Cần sửa phương án, không dùng lợi ích kỳ vọng để chấp nhận mâu thuẫn.
- Câu 4 là mục tiêu đề xuất chưa đủ điều kiện đo. Cần định nghĩa loại chờ, tập phiếu, đường cơ sở, kỳ so sánh, thời gian lịch/làm việc và cách theo dõi phiếu còn mở; cũng cần kiểm tra cơ sở chọn mức 40%.

Một cách viết lại câu 2:

> Nguyên tắc: người gửi hiểu được kết quả kiểm tra và xác định được bước tiếp theo. Lý do: giảm gửi lại do không hiểu yêu cầu. Hệ quả: thông báo tiền không hợp lệ và thiếu chứng từ phải có nội dung riêng; người thử hoàn thành kịch bản xác định lỗi và hành động tiếp theo theo tiêu chuẩn được chốt trước buổi thử.

Đó là một câu trả lời phù hợp, không phải cách duy nhất. Nguyên tắc khác vẫn được nếu hướng dẫn được quyết định và có hệ quả kiểm chứng.

### Bài 2

Một bộ sáu tiêu chí mẫu:

| Tiêu chí | Kết quả mong đợi và bằng chứng | Vai trò xác nhận đề xuất |
|---|---|---|
| Tiền 0 hoặc có phần lẻ | Không đi tiếp sang chọn cấp; ca thử thể hiện lỗi tiền là điều kiện chặn đầu tiên | Chủ quy trình |
| Tiền 12 triệu đồng, thiếu chứng từ | Trả bổ sung, chưa có lần chọn cấp; đối chiếu lịch sử | Chủ quy trình |
| Tiền 19.999.999 và 20.000.000 đồng, đều đủ chứng từ | Lần lượt chọn trưởng bộ phận và giám đốc; kiểm tra hai kết quả và dấu vết lần đầu | Chủ quy trình |
| Chưa tìm được cá nhân nhận ở cấp đúng | Không tự hạ cấp; có chủ tiếp nhận ngoại lệ theo cơ chế cần được xác nhận; mô phỏng thiếu ánh xạ | Nghiệp vụ, vận hành |
| Gửi lại sau mất phản hồi | Sau khi chốt nhận diện cùng yêu cầu, không tạo lượt chờ thứ hai cho lần gửi lại giống hệt; đối chiếu kết quả cũ và lịch sử | Nghiệp vụ, kỹ thuật, vận hành |
| Có lượt đã bắt đầu và lượt còn mở | Tính lại được chờ và tuổi chờ từ mốc sự kiện; đối chiếu bảng mẫu | Chủ chỉ số |

Chưa đủ cơ sở công nhận phương án đạt chỉ từ mô tả. Cần thống nhất cơ chế ở các điểm còn mở, cung cấp bằng chứng và xác nhận mức đạt. Một tiêu chí đã được viết ra không đồng nghĩa đã được đáp ứng.

### Bài 3

Có bốn phiếu đủ điều kiện được định tuyến lần đầu là P-01 đến P-04. P-02 chọn sai cấp do đúng 20 triệu đồng phải chọn giám đốc. Tỷ lệ là `1 / 4 × 100% = 25%`. Việc sửa sau đó không xóa sai cấp lần đầu.

P-05 vi phạm điều kiện đầu vào vì thiếu chứng từ vẫn bị chọn cấp. Cần báo riêng một trường hợp định tuyến khi chưa đủ điều kiện. P-05 không nằm trong mẫu số của tỷ lệ đã định nghĩa; quy tắc trả bổ sung trước chọn cấp đã bị vi phạm dù cấp trưởng bộ phận có thể phù hợp với số tiền nếu chứng từ đủ.

W-01 chờ 20 phút; W-03 chờ 40 phút; trung bình của hai lượt đã bắt đầu xử lý là 30 phút. W-02 còn mở, tuổi chờ tại 11:00 là 150 phút. Không đưa W-02 vào trung bình chờ đã kết thúc với giá trị 0.

Phát biểu tỷ lệ sai cấp bằng 0% dùng cấp sau sửa thay cho cấp lần đầu nên không đúng phép đo. Phát biểu về “toàn bộ hàng chờ đang tốt” bỏ qua lượt còn mở và chưa có ngưỡng mục tiêu đã xác nhận nên không đủ căn cứ.

Một trường cần giữ là thời điểm vào hàng chờ gốc; để diễn giải đúng còn cần mã lượt, trạng thái, liên kết phiếu và các quy ước thời gian. Không đặt lại mốc vào hàng chờ chỉ vì đổi công cụ.

### Bài 4

Một bản ghi phù hợp có thể nêu:

> Kết quả mong muốn là phiếu đủ điều kiện đến đúng cấp, có người nhận và có dấu vết đo chờ. Thí điểm cách công cụ kiểm tra tiền, người phụ trách xác nhận chứng từ, rồi công cụ chọn cấp; giữ nguyên thứ tự và ngưỡng bắt buộc. Đây là lựa chọn tạm thời để thu bằng chứng. Giả định bộ phận có người xác nhận chứng từ và có dữ liệu ánh xạ người nhận đúng cấp; hai giả định cần được kiểm tra. Trước khi mở rộng, cần đối chiếu các ca ranh giới/thiếu điều kiện, thử mất phản hồi và gửi lại, xác nhận chủ tiếp nhận ngoại lệ, thu đường cơ sở chờ cùng tuổi hàng chờ và thống nhất ngưỡng đánh giá. Chủ quy trình cùng các vai trò liên quan xác nhận phần thuộc trách nhiệm của mình.

Bản ghi không cần dài, nhưng phải phân biệt rõ quy tắc đã cho, lựa chọn đề xuất, giả định và bằng chứng chưa có.

## 15. Những lỗi cần nhận ra khi thiết kế tiếp

| Lỗi | Dấu hiệu | Cách sửa |
|---|---|---|
| Chọn giải pháp trước khi rõ kết quả | Tài liệu chỉ liệt kê màn hình và tính năng | Viết kết quả nghiệp vụ và điều kiện cần có trước |
| Nguyên tắc chỉ là khẩu hiệu | Mọi phương án đều có thể tự nhận “nhanh, hiện đại” | Thêm lý do, hệ quả và một quyết định mà nguyên tắc giúp phân định |
| Trộn bắt buộc với ưu tiên | Sai ngưỡng vẫn đạt nhờ tổng điểm cao | Tách điều kiện đạt/không đạt khỏi phần so sánh |
| Tự coi điều chưa rõ là đạt | Chứng từ chưa xác định nhưng vẫn chọn cấp | Biểu diễn trạng thái chưa rõ và chốt cách xử lý |
| Xóa dấu vết bằng thông tin hiện tại | Sửa cấp rồi báo không có sai cấp | Giữ kết quả lần đầu và lịch sử thay đổi |
| Đo tốc độ mà bỏ công việc kẹt | Chỉ báo trung bình phiếu đã bắt đầu | Báo thêm số lượng và tuổi chờ còn mở |
| Gán phần trăm cải thiện thiếu căn cứ | Mục tiêu không có đường cơ sở/phạm vi | Chốt phép đo, thu bằng chứng và xác nhận mức đạt |
| Quên trạng thái chuyển tiếp | Phiếu cũ không có chủ hoặc bị nhận hai lần | Thiết kế phân định phiếu, trách nhiệm và đối chiếu khi chuyển |

Một bộ nguyên tắc và tiêu chí có giá trị khi người tham gia dùng nó để giải thích được vì sao một lựa chọn phù hợp, lựa chọn nào chưa đủ bằng chứng và điểm nào cần quyết định thêm. Với tình huống này, chuỗi tiền hợp lệ → chứng từ đầy đủ → đúng cấp phải được giữ; những cải thiện về chờ, trải nghiệm và công sức cần được thiết kế và chứng minh trong ranh giới đó.