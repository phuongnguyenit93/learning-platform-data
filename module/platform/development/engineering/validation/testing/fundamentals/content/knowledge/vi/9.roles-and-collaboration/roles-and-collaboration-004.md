# Tư duy phản biện, đặt câu hỏi và nhận diện thiên kiến xác nhận

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích tư duy phản biện trong hoạt động kiểm thử phần mềm; (2) phân biệt quan sát, diễn giải, giả thuyết và kết luận; (3) đặt câu hỏi mở, câu hỏi làm rõ và câu hỏi phản chứng để kiểm tra giả định; (4) nhận diện thiên kiến xác nhận cùng một số thiên kiến nhận thức thường gặp trong phân tích lỗi; (5) thiết kế cách thu thập bằng chứng có khả năng bác bỏ giả thuyết của chính mình; (6) tham gia review, triage và trao đổi bất đồng một cách tôn trọng, có căn cứ; và (7) ghi nhận kết luận cùng mức độ chắc chắn, giới hạn và bước kiểm chứng tiếp theo.

Bài thuộc chương **Vai trò và phối hợp** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu/môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Trong công việc nhóm, chất lượng kiểm thử không chỉ phụ thuộc công cụ và số lượng test. Nó còn phụ thuộc cách chúng ta suy nghĩ, đặt câu hỏi và đánh giá bằng chứng. **Một tester giỏi không chỉ tìm bằng chứng ủng hộ điều mình nghĩ; họ chủ động tìm cả bằng chứng có thể chứng minh mình đang sai.**

## 1. Tình huống mở đầu: “Chắc chắn lỗi do người dùng”

Một khách hàng báo rằng ứng dụng đặt hàng hiển thị “Thanh toán thất bại”, nhưng tài khoản ngân hàng của họ đã bị trừ tiền. Nhóm triage bắt đầu trao đổi:

- Developer: “API của chúng ta trả 200, chắc cổng thanh toán bị lỗi.”
- Tester: “Em chạy lại ba lần đều pass, có thể khách thao tác nhầm.”
- Hỗ trợ: “Đã có thêm hai khách phản ánh tương tự.”
- PO: “Chiến dịch đang chạy, có thể tạm đóng ticket để không ảnh hưởng lịch release.”

Mỗi ý kiến có thể bắt nguồn từ một quan sát thật, nhưng chưa ý kiến nào giải thích đầy đủ tình huống. HTTP 200 có thể chỉ xác nhận request được tiếp nhận; test pass có thể chưa mô phỏng timeout; khách hàng có thể đã thực hiện đúng thao tác; cổng thanh toán có thể đã capture tiền nhưng callback về chậm; hệ thống có thể hiển thị trạng thái sai.

Nếu nhóm chọn ngay giả thuyết “lỗi do cổng thanh toán”, họ có thể bỏ qua defect ở cơ chế đồng bộ trạng thái. Nếu chọn ngay “khách thao tác nhầm”, họ có thể không đối soát giao dịch. Nếu chỉ chạy lại đúng test cũ, nhóm có thể tiếp tục nhận kết quả pass mà không chạm vào điều kiện kích hoạt failure.

Một cách tiếp cận có tư duy phản biện sẽ hỏi:

1. **Điều gì đã quan sát được?** Có mã giao dịch bị trừ tiền, trạng thái ứng dụng và thời điểm callback nào?
2. **Điều gì mới chỉ là diễn giải?** “API trả 200 nên thanh toán thành công” có đúng với contract không?
3. **Những giả thuyết nào có thể giải thích dữ liệu?** Callback chậm, mất callback, mapping sai trạng thái, retry trùng, test không đại diện?
4. **Bằng chứng nào phân biệt các giả thuyết?** Đối soát sandbox, trace ID, trạng thái payment provider, log backend, lịch sử chuyển trạng thái?
5. **Điều gì sẽ khiến nhóm thay đổi kết luận?** Một giao dịch provider đã capture nhưng order vẫn pending là bằng chứng quan trọng cần điều tra.

**Tư duy phản biện không phải là nghi ngờ mọi người hoặc tranh luận để thắng.** Đó là cách kiểm tra chất lượng của lập luận, dữ liệu và giả định trước khi đưa ra kết luận có ảnh hưởng tới sản phẩm.

## 2. Tư duy phản biện trong kiểm thử là gì?

**Tư duy phản biện (critical thinking)** là khả năng xem xét thông tin có hệ thống: xác định câu hỏi, phân tích nguồn và chất lượng bằng chứng, nhận diện giả định, so sánh cách giải thích, đánh giá mức chắc chắn và điều chỉnh kết luận khi có dữ liệu mới.

Trong kiểm thử, tư duy này thể hiện ở những hành động cụ thể:

- Không mặc định yêu cầu đã đầy đủ chỉ vì tài liệu đã được duyệt.
- Không mặc định test pass đồng nghĩa sản phẩm đáp ứng nhu cầu.
- Không mặc định một lần test fail chứng minh sản phẩm có defect.
- Không chọn dữ liệu chỉ vì nó làm giả thuyết của mình đúng.
- Không bỏ qua failure hiếm chỉ vì khó tái hiện.
- Không coi ý kiến của người có chức danh cao hơn là bằng chứng kỹ thuật.
- Không giữ kết luận cũ khi dữ liệu mới mâu thuẫn.
- Không biến bất đồng chuyên môn thành phán xét cá nhân.

### 2.1. Phân biệt bốn lớp: quan sát, diễn giải, giả thuyết, kết luận

| Lớp thông tin | Ý nghĩa | Ví dụ |
|---|---|---|
| **Quan sát (observation)** | Điều trực tiếp đo, đọc, tái hiện hoặc ghi nhận. | Provider sandbox ghi giao dịch PAY-101 ở trạng thái CAPTURED lúc 10:02; order vẫn PENDING_PAYMENT lúc 10:05. |
| **Diễn giải (interpretation)** | Cách giải thích quan sát dựa trên hiểu biết hiện tại. | Có thể callback bị mất hoặc dịch vụ order không cập nhật trạng thái. |
| **Giả thuyết (hypothesis)** | Một lời giải thích có thể kiểm tra và có dấu hiệu xác nhận/bác bỏ. | Nếu callback bị mất, trace của giao dịch sẽ không có sự kiện PaymentSucceeded đến order service. |
| **Kết luận (conclusion)** | Nhận định sau khi đã kiểm tra đủ bằng chứng trong phạm vi nêu rõ. | Với giao dịch thử này, provider đã capture nhưng callback không được xử lý; lỗi nằm ở đường nhận callback theo trace đã thu thập. |

Không nên viết báo cáo kiểu “cổng thanh toán lỗi” nếu bằng chứng hiện tại chỉ cho thấy order chưa cập nhật. Cách viết chính xác hơn là: **“Trạng thái provider đã capture; order vẫn pending tại thời điểm kiểm tra. Nhóm đang xác minh callback và bước cập nhật trạng thái.”**

### 2.2. Phân biệt sự kiện với đánh giá

- “Test fail ba lần trong CI” là sự kiện có thể kiểm tra.
- “Test này vô dụng” là đánh giá, cần chứng minh.
- “API trả 202” là quan sát.
- “Giao dịch đã thành công” là diễn giải, có thể sai nếu 202 chỉ là tiếp nhận.
- “Khách hàng không hiểu giao diện” là giả thuyết cho đến khi có quan sát tác vụ hoặc phản hồi đủ ngữ cảnh.
- “Developer bất cẩn” là phán xét cá nhân, không phải phân tích nguyên nhân gốc.

Ngôn ngữ chính xác làm giảm tranh luận vô ích và giúp người khác kiểm tra kết luận độc lập.

## 3. Thiên kiến xác nhận là gì?

**Thiên kiến xác nhận (confirmation bias)** là xu hướng ưu tiên tìm, chú ý, ghi nhớ hoặc diễn giải thông tin theo cách ủng hộ niềm tin/giả thuyết đã có, đồng thời xem nhẹ thông tin mâu thuẫn.

Trong kiểm thử, thiên kiến này có thể xuất hiện ở mọi vai trò:

- Tester nghĩ “lỗi chỉ xảy ra trên Safari”, nên chỉ chạy lại trên Safari và bỏ qua log cho thấy dữ liệu đầu vào sai.
- Developer tin “bản sửa đã giải quyết vấn đề”, nên chỉ kiểm test vừa thêm, không chạy hồi quy các luồng liên quan.
- PO tin “khách hàng không dùng tính năng này”, nên xem nhẹ báo cáo của nhóm người dùng có nhu cầu tiếp cận đặc biệt.
- QA lead nghĩ “dịch vụ ngoài là nguyên nhân”, nên không yêu cầu kiểm tra trạng thái nội bộ.
- Người review chỉ chọn ví dụ thuận lợi để chứng minh acceptance criteria đã đầy đủ.

Thiên kiến không nhất thiết là hành vi cố ý. Nó thường xảy ra tự nhiên vì con người muốn giảm bất định, tiết kiệm thời gian và bảo vệ quyết định mình đã đầu tư công sức.

### 3.1. Ví dụ thiên kiến xác nhận trong test design

Giả thuyết ban đầu: “Lỗi đăng nhập chỉ xảy ra khi mật khẩu có ký tự Unicode.”

Tester tạo năm tài khoản có mật khẩu Unicode, chạy test và thấy ba lần fail. Tester kết luận giả thuyết đã đúng.

Nhưng các tài khoản này đều được tạo trước khi thay đổi schema; tài khoản mới với cùng mật khẩu lại pass. Có thể nguyên nhân thật là dữ liệu legacy hoặc quá trình migration, không phải Unicode.

Một phép kiểm tra tốt cần so sánh có kiểm soát:

| Nhóm thử | Dữ liệu | Phiên bản tài khoản | Mục đích |
|---|---|---|---|
| A | Mật khẩu ASCII | Tạo mới | Baseline |
| B | Mật khẩu Unicode | Tạo mới | Kiểm tra giả thuyết Unicode |
| C | Mật khẩu ASCII | Legacy | Kiểm tra ảnh hưởng dữ liệu cũ |
| D | Mật khẩu Unicode | Legacy | Kiểm tra tương tác Unicode và migration |

Nếu chỉ chạy nhóm D, ta không biết biến nào gây lỗi. Thiết kế nhóm đối chứng giúp phân biệt các lời giải thích.

### 3.2. Dấu hiệu nhận biết thiên kiến xác nhận

Tự hỏi khi đọc test result hoặc tham gia triage:

- Mình có đang chỉ chọn dữ liệu ủng hộ ý kiến ban đầu không?
- Có test nào có thể làm giả thuyết của mình thất bại mà mình chưa chạy?
- Mình có giải thích được bằng chứng trái chiều không?
- Mình có thay đổi tiêu chí sau khi đã thấy kết quả không?
- Mình có đang coi một lần pass là đủ nhưng yêu cầu nhiều lần fail mới chấp nhận defect?
- Mình có dùng câu “trước giờ vẫn chạy tốt” thay cho bằng chứng hiện tại?
- Mình có bỏ qua nguồn dữ liệu độc lập vì nó không phù hợp kết luận?

Một dấu hiệu đặc biệt là **tiêu chuẩn bằng chứng không đối xứng**: bằng chứng thuận ý được chấp nhận ngay, bằng chứng trái ý bị yêu cầu kiểm tra thêm nhiều lần.

## 4. Những thiên kiến nhận thức khác dễ gặp trong kiểm thử

Thiên kiến xác nhận là một trong nhiều yếu tố có thể làm lệch đánh giá.

| Thiên kiến | Biểu hiện trong công việc | Cách giảm ảnh hưởng |
|---|---|---|
| **Anchoring – neo vào thông tin đầu tiên** | Ticket đầu tiên nói “lỗi do cache”, cả nhóm chỉ điều tra cache dù trace có dấu hiệu khác. | Ghi nhiều giả thuyết trước khi chọn hướng; xem dữ liệu thô và nguồn độc lập. |
| **Availability – dễ nhớ điều nổi bật** | Một sự cố lớn tuần trước khiến nhóm ưu tiên mọi test liên quan dù rủi ro hiện tại khác. | Dùng dữ liệu nhiều kỳ, tần suất và tác động; không chỉ dựa vào sự cố mới nhớ. |
| **Authority bias – thiên kiến quyền lực** | Kết luận của quản lý hoặc kiến trúc sư được coi là đúng mà không kiểm tra. | Đánh giá lập luận và bằng chứng, cho phép phản biện an toàn. |
| **Sunk cost – chi phí chìm** | Tiếp tục dùng framework test kém vì đã đầu tư nhiều tháng. | Đánh giá chi phí và lợi ích từ thời điểm hiện tại trở đi. |
| **Halo effect – hiệu ứng hào quang** | Tin mọi thay đổi của một developer giỏi đều an toàn. | Review theo tiêu chí và phạm vi, không theo danh tiếng cá nhân. |
| **Framing – hiệu ứng cách diễn đạt** | “Chỉ 1% giao dịch lỗi” nghe nhỏ, nhưng đó có thể là hàng nghìn khách. | Nêu cả tỷ lệ, tử số, mẫu số và tác động tuyệt đối. |
| **Survivorship bias – thiên lệch sống sót** | Chỉ phân tích các test pass, bỏ qua test bị xóa hoặc case chưa chạy. | Xem cả test fail, blocked, skipped, bị loại và lý do. |
| **Overconfidence – quá tự tin** | Cho rằng một test E2E duy nhất chứng minh toàn bộ hành trình. | Ghi giới hạn phạm vi và mức chắc chắn; tìm bằng chứng bổ sung. |
| **Confirmation through repetition – nhầm lặp lại với độc lập** | Chạy cùng một test 100 lần với cùng dữ liệu và coi đó là 100 bằng chứng độc lập. | Đánh giá sự đa dạng của điều kiện và mức độc lập của quan sát. |
| **Recency bias – thiên kiến gần đây** | Chỉ ưu tiên lỗi vừa xảy ra, bỏ qua rủi ro dài hạn có tác động cao. | Dùng risk register và xu hướng lịch sử có cửa sổ đo rõ. |

Các thiên kiến không phải nhãn để gán cho đồng nghiệp. Dùng chúng như **câu hỏi tự kiểm tra quy trình suy nghĩ**: điều gì có thể đang làm mình đánh giá thiếu cân bằng?

## 5. Đặt câu hỏi tốt: từ câu hỏi dẫn dắt đến câu hỏi kiểm chứng

Một câu hỏi tốt làm rõ dữ kiện, giả định hoặc điều kiện; nó không ép người trả lời xác nhận ý kiến của người hỏi.

### 5.1. Các loại câu hỏi hữu ích

| Loại câu hỏi | Mục đích | Ví dụ trong triage thanh toán |
|---|---|---|
| **Làm rõ (clarifying)** | Xác định thuật ngữ, phạm vi, điều kiện. | “Trong contract, trạng thái 202 nghĩa là đã tiếp nhận hay đã capture?” |
| **Mở (open-ended)** | Thu thập thông tin chưa biết trước. | “Bạn quan sát thấy điều gì từ lúc bấm thanh toán đến khi màn hình đổi trạng thái?” |
| **Đóng (closed)** | Xác nhận một dữ kiện cụ thể. | “Giao dịch PAY-101 có xuất hiện trong báo cáo sandbox không?” |
| **Thăm dò (probing)** | Đi sâu vào nguyên nhân hoặc chi tiết. | “Bạn có thể cung cấp trace ID và thời điểm callback được nhận không?” |
| **Phản chứng (disconfirming)** | Tìm bằng chứng có thể bác bỏ giả thuyết hiện tại. | “Nếu callback vẫn đến đúng, dấu vết nào sẽ chứng minh điều đó?” |
| **Đối chứng (comparative)** | So sánh điều kiện khác nhau. | “Cùng tài khoản và build, luồng không retry có cho kết quả khác không?” |
| **Giả định/biên (what-if/boundary)** | Tìm trường hợp ngoài dự kiến. | “Nếu callback đến hai lần hoặc đến sau khi đơn đã hủy thì sao?” |
| **Tác động (impact)** | Hiểu phạm vi hậu quả. | “Bao nhiêu đơn và khách bị ảnh hưởng? Có khoản thu thật hay chỉ trạng thái hiển thị?” |
| **Nguồn bằng chứng (evidence)** | Kiểm tra căn cứ của nhận định. | “Thông tin này đến từ log, sandbox, test hay lời kể?” |

### 5.2. Tránh câu hỏi dẫn dắt

| Câu hỏi dẫn dắt | Câu hỏi trung lập hơn |
|---|---|
| “Anh có chắc khách đã bấm hai lần không?” | “Có bằng chứng nào về số lần request được gửi và thời điểm gửi?” |
| “Đây có phải lỗi cache như lần trước?” | “Những thành phần nào có thể giải thích dữ liệu hiện tại? Ta kiểm tra từng giả thuyết ra sao?” |
| “Test này rõ ràng sai đúng không?” | “Expected dựa trên yêu cầu nào, và dữ liệu setup có đáp ứng tiền điều kiện không?” |
| “Bản sửa đã giải quyết hết rồi chứ?” | “Những trường hợp nào đã được kiểm tra sau bản sửa? Còn điều kiện nào chưa thử?” |
| “Người dùng có dùng sai không?” | “Người dùng đã thực hiện các bước nào, giao diện phản hồi gì và hướng dẫn có rõ không?” |

Câu hỏi trung lập không có nghĩa là né tránh. Nếu bằng chứng cho thấy một hành vi sai, hãy nêu thẳng: **“Kết quả thực tế khác tiêu chí đã duyệt ở bước này.”** Sau đó hỏi về nguyên nhân và phạm vi.

### 5.3. Bộ câu hỏi 5W1H và “so what?”

Có thể dùng 5W1H như một khung điều tra:

- **What:** Chính xác điều gì xảy ra?
- **When:** Thời điểm, phiên bản, tần suất và trình tự?
- **Where:** Môi trường, dịch vụ, màn hình, thiết bị hoặc vùng dữ liệu?
- **Who:** Vai trò/tài khoản nào thực hiện hoặc chịu ảnh hưởng?
- **Why:** Có những giả thuyết nguyên nhân nào, bằng chứng nào hỗ trợ?
- **How:** Có thể tái hiện bằng điều kiện và bước nào?

Sau đó hỏi **“So what?” – tác động là gì?** Một lỗi có thể tái hiện nhưng không ảnh hưởng kết quả nghiệp vụ; ngược lại, một failure khó tái hiện có thể gây hậu quả nghiêm trọng.

Không phải lúc nào cũng cần đủ sáu câu. Hãy chọn câu hỏi làm giảm bất định nhiều nhất.

## 6. Xây dựng giả thuyết có thể kiểm chứng và có thể bác bỏ

Một giả thuyết tốt không chỉ giải thích điều đã xảy ra; nó dự đoán điều gì sẽ quan sát được nếu giả thuyết đúng.

Cấu trúc gợi ý:

> **Nếu** nguyên nhân là [điều kiện/cơ chế], **thì khi** [thực hiện phép kiểm trong điều kiện xác định], **chúng ta dự kiến quan sát** [kết quả cụ thể]. **Giả thuyết bị bác bỏ hoặc cần sửa nếu** [dấu hiệu trái ngược].

Ví dụ:

> Nếu callback thanh toán không được xử lý do endpoint nhận callback bị lỗi, thì trong trace của giao dịch thử, provider sẽ có bằng chứng gửi callback nhưng hệ thống không ghi nhận request tương ứng. Giả thuyết này yếu đi nếu log gateway chứng minh callback đã được nhận và chuyển thành công tới order service.

### 6.1. Phân biệt giả thuyết với nguyên nhân gốc

| Mức độ | Ví dụ |
|---|---|
| Triệu chứng | Khách thấy trạng thái “thất bại” dù bị trừ tiền. |
| Giả thuyết | Callback đến trễ hoặc không được xử lý. |
| Nguyên nhân kỹ thuật có thể có | Worker bỏ qua callback do trạng thái đơn đã chuyển sang một trạng thái không hợp lệ; hoặc mapping status sai. |
| Nguyên nhân quy trình có thể có | Acceptance criteria không mô tả tình huống kết quả thanh toán chưa xác định. |
| Bằng chứng xác nhận | Trace, payload callback, lịch sử trạng thái, code path và test tái hiện được trong sandbox. |

Không dừng ở “đã tìm ra dòng code gây lỗi” nếu còn một nguyên nhân hệ thống khiến lỗi lặp lại, chẳng hạn thiếu contract test hoặc thiếu quy tắc xử lý callback lặp.

### 6.2. Dự đoán trước khi chạy test

Trước khi chạy một test để kiểm giả thuyết, ghi lại:

- Input và precondition.
- Biến sẽ thay đổi.
- Biến cần giữ cố định.
- Output/state/side effect dự kiến nếu giả thuyết đúng.
- Output/state/side effect dự kiến nếu giả thuyết sai.
- Bằng chứng cần lưu.

Cách này hạn chế việc nhìn thấy kết quả rồi diễn giải ngược để phù hợp với niềm tin ban đầu.

## 7. Chủ động tìm bằng chứng phản chứng

**Disconfirmation – chủ động tìm bằng chứng bác bỏ** là thói quen thiết kế kiểm tra sao cho giả thuyết có cơ hội thất bại. Nó không có nghĩa phải cố chứng minh mọi ý kiến đều sai; mục tiêu là tránh kết luận quá sớm.

### 7.1. Từ giả thuyết đến phép thử phân biệt

Giả thuyết: “Lỗi chỉ xảy ra khi người dùng retry.”

Hãy nghĩ về các lời giải thích cạnh tranh:

- H1: Client retry tạo request trùng.
- H2: Callback bị gửi lặp.
- H3: Backend không xử lý idempotency.
- H4: Test data hoặc sandbox tạo trạng thái không nhất quán.

Thiết kế ma trận:

| Thử nghiệm | H1 dự đoán | H2 dự đoán | H3 dự đoán | H4 dự đoán |
|---|---|---|---|---|
| Một request, một callback | Thường không lỗi | Thường không lỗi | Có thể vẫn ổn | Phụ thuộc dữ liệu/sandbox |
| Một request, callback lặp | Không nhất thiết lỗi | Có thể lỗi | Có thể lỗi | Phụ thuộc setup |
| Retry cùng key, một callback | Nếu client là nguyên nhân, có thể tái hiện | Không nhất thiết | Nếu backend idempotency sai, có thể lỗi | Phụ thuộc setup |
| Retry key khác nhau | Có thể tạo hai ý định hợp lệ theo contract | Không nhất thiết | Có thể tạo hai giao dịch nếu logic sai | Phụ thuộc setup |
| Cùng test trên dữ liệu mới cô lập | Hành vi client vẫn tái hiện | Hành vi callback vẫn tái hiện | Hành vi backend vẫn tái hiện | Nếu hết lỗi, fixture cũ đáng nghi |

Bảng là công cụ lập luận, không phải bảo đảm dự đoán mọi hệ thống. Phải điều chỉnh theo hợp đồng idempotency và cơ chế callback thực tế.

### 7.2. Tìm “trường hợp không xảy ra”

Khi một failure đã tái hiện, hãy tìm một trường hợp gần giống nhưng **không** xảy ra failure:

- Cùng tài khoản, cùng build, không retry.
- Cùng payload nhưng môi trường khác.
- Cùng môi trường, dữ liệu mới.
- Cùng giao dịch, callback chỉ đến một lần.
- Cùng quy trình, thay đổi một yếu tố duy nhất.

Sự khác biệt có thể giúp khoanh vùng điều kiện kích hoạt. Tuy nhiên, nếu nhiều yếu tố cùng thay đổi thì kết luận dễ sai.

### 7.3. Dùng test đối chứng và dữ liệu đối chứng

Một test đối chứng (control) tạo mốc so sánh. Ví dụ:

- Tài khoản mới so với tài khoản legacy.
- Request không retry so với request retry.
- Coupon còn hạn so với coupon hết hạn.
- Người dùng có quyền so với không có quyền.
- Build trước thay đổi so với build sau thay đổi trong môi trường tương đương.

Không nhất thiết có một “nhóm đối chứng” kiểu thí nghiệm khoa học trong mọi test. Điều quan trọng là so sánh được **điều kiện có ý nghĩa** và ghi rõ biến khác nhau.

## 8. Kiểm soát biến và tránh kết luận nhầm quan hệ nhân quả

Khi test fail sau một thay đổi, chưa chắc thay đổi đó là nguyên nhân. Cùng thời điểm có thể có migration, cấu hình, dependency hoặc dữ liệu mới.

### 8.1. Thay một biến mỗi lần khi có thể

Ví dụ kiểm lỗi ngày hết hạn:

| Lần chạy | Build | Coupon | Clock | Mục đích |
|---|---|---|---|---|
| A | Mới | Còn hạn | Cố định | Baseline hợp lệ |
| B | Mới | Hết hạn | Cố định | Kiểm điều kiện hết hạn |
| C | Mới | Còn hạn | Tăng qua mốc hết hạn | Kiểm phụ thuộc thời gian |
| D | Cũ | Còn hạn | Cùng clock | Đối chứng theo phiên bản |

Nếu thay build, coupon, clock và môi trường cùng lúc, không thể biết yếu tố nào giải thích kết quả.

### 8.2. Phân biệt tương quan với nguyên nhân

Ví dụ số lỗi đăng nhập tăng cùng tuần triển khai giao diện mới. Điều đó chưa chứng minh giao diện gây lỗi. Cũng có thể:

- Chính sách mật khẩu vừa thay đổi.
- Identity provider gặp sự cố.
- Traffic tăng mạnh.
- Telemetry được cải thiện nên phát hiện nhiều lỗi hơn.
- Test suite mới bắt đầu bao phủ thêm trường hợp cũ.

Muốn kết luận cần xác định trình tự, nhóm bị ảnh hưởng, dữ liệu trước/sau, thay đổi liên quan và các giải thích cạnh tranh.

### 8.3. Khi không thể cô lập một biến

Trong hệ thống phân tán hoặc sản xuất, không phải lúc nào cũng kiểm soát được tất cả yếu tố. Khi đó:

- Ghi rõ những biến không kiểm soát được.
- Thu nhiều nguồn bằng chứng độc lập.
- So sánh nhóm phiên bản/đối tượng tương đồng nếu có cơ sở.
- Dùng trace để tái dựng trình tự.
- Nêu mức chắc chắn thay vì khẳng định nguyên nhân tuyệt đối.
- Thiết kế thử nghiệm tiếp theo có kiểm soát hơn.

Tư duy phản biện bao gồm **biết giới hạn điều mình có thể kết luận**.

## 9. Đặt câu hỏi trong từng giai đoạn kiểm thử

### 9.1. Review yêu cầu

Câu hỏi nên tìm khoảng trống và xung đột:

- Thuật ngữ “thành công”, “hoàn tất”, “hợp lệ” được định nghĩa thế nào?
- Có trường hợp biên nào chưa được mô tả?
- Ai là người dùng và điều kiện sử dụng nào được giả định?
- Yêu cầu có mâu thuẫn với contract API hoặc quy định khác không?
- Nếu hệ thống phụ thuộc chậm hoặc mất kết nối thì expected là gì?
- Có tiêu chí nào không thể đo hoặc không có nguồn xác nhận?

Ví dụ: “Thanh toán thành công thì đơn được xác nhận” cần làm rõ **thời điểm nào** được coi là thanh toán thành công, ai xác nhận, callback đến trễ xử lý ra sao và trạng thái trung gian hiển thị thế nào.

### 9.2. Test design

- Test này đang kiểm rủi ro nào?
- Expected dựa trên nguồn độc lập nào?
- Dữ liệu có đáp ứng tiền điều kiện không?
- Có test nào kiểm trường hợp ngược lại?
- Có trường hợp cùng kết quả nhưng nguyên nhân khác nhau không?
- Có assertion nào luôn pass hoặc kiểm sai điều cần kiểm không?
- Có thể tái hiện và thu bằng chứng đủ không?

### 9.3. Test execution

- Test chạy đúng build và môi trường không?
- Test fail ở setup, act, assert hay cleanup?
- Lần chạy trước và lần chạy hiện tại khác điều kiện nào?
- Kết quả có lặp lại không? Nếu không, có thể là race, dữ liệu chia sẻ hay hạ tầng?
- Có log, trace, request ID và state readback không?
- Retry test có che mất failure ban đầu không?

### 9.4. Bug triage

- Đây là defect sản phẩm, test code, dữ liệu, môi trường hay yêu cầu chưa rõ?
- Severity và phạm vi ảnh hưởng là gì?
- Có thể có nguyên nhân khác giải thích cùng triệu chứng không?
- Có bằng chứng nào chống lại giả thuyết hiện tại?
- Bản sửa giải quyết nguyên nhân hay chỉ che triệu chứng?
- Regression test nào chứng minh lỗi cũ không tái diễn?

### 9.5. Quyết định phát hành

- Những rủi ro trọng yếu nào đã có bằng chứng đạt?
- Phần nào chưa chạy, bị blocked hoặc ngoài phạm vi?
- Có yêu cầu bắt buộc nào chưa đáp ứng?
- Mức tác động nếu rủi ro còn lại xảy ra?
- Ai có thẩm quyền chấp nhận rủi ro?
- Điều gì sẽ khiến nhóm phải dừng hoặc rollback sau release?

Câu hỏi tốt biến cuộc họp từ “tôi nghĩ” thành “dữ liệu nào giúp quyết định?”.

## 10. Tư duy phản biện khi review test case và code

### 10.1. Review test case

Một test case có thể trông hợp lý nhưng chứa giả định sai. Reviewer nên kiểm tra:

| Điểm review | Câu hỏi |
|---|---|
| Mục tiêu | Test đang chứng minh hành vi/rủi ro nào? |
| Oracle | Expected đến từ yêu cầu/contract nào? |
| Tiền điều kiện | Dữ liệu, quyền và trạng thái có đúng không? |
| Biến thể | Có giá trị biên, negative case và trường hợp đối chứng không? |
| Assertion | Có thể pass dù hành vi sai không? |
| Side effect | Có kiểm cả việc không xảy ra hiệu ứng bị cấm? |
| Tính độc lập | Test có phụ thuộc thứ tự hoặc dữ liệu test khác không? |
| Bằng chứng | Khi fail, có đủ dữ liệu để điều tra không? |

Ví dụ assertion yếu:

~~~ts
expect(response.status).toBeLessThan(500);
~~~

Nó có thể pass với 400, 401, 404 hoặc 409, dù test đang mong tạo đơn thành công. Assertion cần theo contract và mục tiêu cụ thể:

~~~ts
expect(response.status).toBe(201);
expect(response.body.status).toBe("PENDING_PAYMENT");
expect(response.body.orderId).toBeDefined();
~~~

Các expected này chỉ là ví dụ khi contract quy định như vậy. Reviewer cần kiểm tra cả state và side effect nếu mục tiêu yêu cầu.

### 10.2. Review mã sản phẩm

Không chỉ hỏi “code có chạy không?”:

- Có nhánh trạng thái nào không được xử lý?
- Thứ tự callback hoặc retry có thể làm state sai không?
- Dữ liệu không hợp lệ có thể gây side effect trước khi validation hoàn tất không?
- Lỗi phụ thuộc có được phân biệt với thất bại nghiệp vụ không?
- Có log đủ truy vết nhưng không lộ thông tin nhạy cảm không?
- Thay đổi này ảnh hưởng thành phần hoặc contract nào?
- Test nào sẽ thất bại nếu logic sai?

### 10.3. Review độc lập và review theo giả thuyết

Một người viết test thường hiểu rõ ý định của mình nhưng có thể chia sẻ cùng giả định sai. Review độc lập từ người không tham gia viết yêu cầu/test có thể phát hiện góc nhìn khác. Tuy nhiên, reviewer mới cũng cần được cung cấp test basis và bối cảnh; “fresh eyes” không thay thế kiến thức miền nghiệp vụ.

Có thể tổ chức review theo hai lượt:

1. **Lượt giải thích:** tác giả mô tả mục tiêu, oracle, rủi ro và bằng chứng.
2. **Lượt phản biện:** reviewer tìm điều kiện có thể làm test pass sai hoặc fail giả, rồi đề xuất phép kiểm phân biệt.

## 11. Làm việc với bất đồng mà không biến thành tranh luận cá nhân

Bất đồng thường hữu ích nếu giúp phát hiện giả định chưa được kiểm tra. Cách trao đổi quyết định chất lượng của kết quả.

### 11.1. Phản biện ý tưởng, không phán xét người

| Cách nói gây phòng thủ | Cách nói tập trung vào bằng chứng |
|---|---|
| “Anh không hiểu hệ thống.” | “Trace hiện tại cho thấy trạng thái provider và order khác nhau; mình cùng kiểm bước đồng bộ nhé.” |
| “Test của em sai rồi.” | “Expected đang lấy từ đâu? Mình đối chiếu với acceptance criteria và dữ liệu setup trước khi kết luận.” |
| “Lỗi này chắc chắn do backend.” | “Bằng chứng hiện có khoanh vùng tới response API; cần trace phía service và dependency để xác định nguyên nhân.” |
| “Cứ release đi, lỗi nhỏ thôi.” | “Tác động hiện tại là gì, bao nhiêu giao dịch bị ảnh hưởng và biện pháp giảm thiểu nào đã được kiểm?” |
| “Test đã pass thì không có vấn đề.” | “Test này bao phủ điều kiện nào? Còn retry, timeout và trạng thái trung gian đã được kiểm chưa?” |

### 11.2. Quy tắc trao đổi hữu ích

- Nói rõ mức chắc chắn: “đã xác minh”, “có khả năng”, “chưa đủ bằng chứng”.
- Hỏi người khác giải thích dữ liệu trước khi phản bác kết luận.
- Ghi lại giả thuyết cạnh tranh, không chỉ giả thuyết được số đông đồng ý.
- Cho phép đổi ý công khai khi có bằng chứng mới.
- Tách quyết định kỹ thuật khỏi quyết định chấp nhận rủi ro kinh doanh.
- Nếu không thống nhất được, chỉ định phép kiểm hoặc người có thẩm quyền giải quyết; không kéo dài tranh luận không có dữ liệu mới.

### 11.3. Kỹ thuật “steelman” – trình bày phiên bản mạnh nhất của ý kiến khác

Trước khi phản biện, thử diễn đạt ý kiến của người khác theo cách hợp lý nhất:

- “Mình hiểu lý do anh muốn giữ lịch release là vì chiến dịch đã cam kết và lỗi chỉ xuất hiện trong điều kiện hiếm.”
- “Điểm em lo ngại là khi xảy ra, khách có thể bị trừ tiền mà không nhận vé; mình cần xác định tần suất và khả năng đối soát.”

Cách này giúp nhóm hiểu đúng mối quan tâm của nhau. Nó không có nghĩa phải đồng ý với kết luận hoặc bỏ qua rủi ro.

## 12. Ghi nhận kết luận và mức độ chắc chắn

Một kết luận kỹ thuật nên trả lời:

1. **Điều gì đã được xác minh?**
2. **Bằng chứng nào hỗ trợ?**
3. **Những giả thuyết nào đã bị bác bỏ hoặc còn mở?**
4. **Phạm vi kết luận là gì?**
5. **Mức chắc chắn và giới hạn dữ liệu ra sao?**
6. **Bước tiếp theo, người phụ trách và thời điểm nào?**

### 12.1. Ví dụ ghi nhận triage

~~~text
Issue: PAY-218
Triệu chứng:
  Người dùng thấy "Thanh toán thất bại" trong khi giao dịch đã bị trừ tiền.

Quan sát đã xác minh:
  - Provider sandbox ghi PAY-T-218 là CAPTURED.
  - Order service vẫn ghi PENDING_PAYMENT sau 3 phút.
  - Trace có callback request tới gateway nhưng chưa có log cập nhật order.
  - Test hiện tại chỉ kiểm response đồng bộ, chưa kiểm callback trễ.

Giả thuyết:
  H1: Callback không được chuyển tới order service.
  H2: Callback được nhận nhưng bị từ chối do trạng thái đơn.
  H3: Worker xử lý callback lỗi hoặc retry không thành công.

Bằng chứng còn thiếu:
  - Log consumer theo correlation ID.
  - Payload callback đã loại dữ liệu nhạy cảm.
  - Kết quả tái hiện với callback lặp trong sandbox.

Kết luận tạm thời:
  Có sai lệch trạng thái giữa provider và order.
  Chưa đủ bằng chứng để khẳng định tầng gây lỗi.

Hành động:
  Developer kiểm tra consumer; QA bổ sung test callback trễ/lặp;
  SRE xác minh alert và khả năng đối soát.

Rủi ro:
  Khách có thể thanh toán lại hoặc không nhận được vé.
~~~

Đây là cách ghi nhận hữu ích vì không biến giả thuyết thành kết luận. Khi có thêm bằng chứng, nhóm cập nhật phần kết luận và lưu dấu thay đổi.

### 12.2. Mức độ chắc chắn

Có thể dùng các mức mô tả nội bộ:

- **Đã xác minh trong phạm vi:** có bằng chứng trực tiếp và tái lập được cho điều kiện đã nêu.
- **Bằng chứng mạnh:** nhiều nguồn độc lập cùng hỗ trợ, nhưng còn giới hạn chưa kiểm.
- **Có dấu hiệu:** dữ liệu gợi ý nhưng chưa loại trừ giải thích cạnh tranh.
- **Chưa rõ:** thiếu dữ liệu, oracle hoặc khả năng tái hiện.

Không cần gán phần trăm xác suất nếu nhóm không có phương pháp thống kê đáng tin. Một câu “90% chắc chắn” không có cơ sở thường tạo cảm giác chính xác giả.

## 13. Thực hành giảm thiên kiến trong quy trình nhóm

Thiên kiến không thể loại bỏ hoàn toàn, nhưng có thể thiết kế quy trình để giảm ảnh hưởng.

### 13.1. Trước khi chạy test

- Viết giả thuyết và expected trước khi xem actual.
- Ghi nguồn test oracle và người xác nhận.
- Xác định ít nhất một phép kiểm có thể bác bỏ giả thuyết.
- Chọn test đối chứng hoặc nhóm điều kiện so sánh.
- Xác định dữ liệu, biến cần giữ cố định và bằng chứng phải lưu.

### 13.2. Trong khi triage

- Tách observation khỏi interpretation.
- Mời người có góc nhìn khác vai trò xem xét.
- Đọc log/trace gốc, không chỉ bản tóm tắt ticket.
- Phân biệt product defect với test/data/environment issue.
- Kiểm tra tiêu chuẩn bằng chứng có đối xứng cho giả thuyết thuận và nghịch.
- Không đóng issue chỉ vì không tái hiện được một lần.

### 13.3. Trong review và quyết định

- Dùng checklist chung để giảm đánh giá theo cảm tính.
- Ghi ý kiến phản đối và lý do, đặc biệt với rủi ro cao.
- Xác định người có thẩm quyền chấp nhận rủi ro.
- Nêu phần chưa kiểm và điều kiện khiến quyết định phải xem lại.
- Sau release, so sánh dự đoán với sự cố thực tế để học từ sai lệch.

### 13.4. Dùng pre-mortem và retrospective

**Pre-mortem:** trước release, giả định rằng bản phát hành đã gây sự cố. Mỗi người độc lập ghi ra nguyên nhân có thể xảy ra, sau đó nhóm tổng hợp và chọn kiểm soát. Kỹ thuật này giúp người tham gia nêu rủi ro mà không cần tranh luận trực tiếp với một giả thuyết đang được ưa chuộng.

**Retrospective:** sau đợt test hoặc incident, hỏi:

- Giả định nào của nhóm hóa ra sai?
- Bằng chứng nào chúng ta bỏ qua?
- Test nào pass nhưng không phát hiện failure?
- Có test fail nào bị gán nhầm nguyên nhân?
- Quy trình review/triage có khiến ý kiến trái chiều khó được nêu không?
- Thay đổi nhỏ nào giúp lần sau kiểm tra tốt hơn?

Mục tiêu là cải thiện hệ thống và quy trình, không tìm người để đổ lỗi.

## 14. Bài thực hành: kiểm tra giả thuyết “lỗi chỉ do trình duyệt”

### Bối cảnh

Một ứng dụng quản lý hồ sơ có báo cáo: người dùng đôi khi bấm “Lưu” nhưng thấy dữ liệu cũ. Nhóm ghi nhận:

- 8 báo cáo đến từ Chrome.
- 1 báo cáo đến từ Firefox.
- 0 báo cáo từ Safari trong tuần đó.
- Một số người dùng mở cùng hồ sơ ở hai tab.
- API trả 200 cho các request lưu.
- Có một số log cho thấy hai request PUT gần nhau với cùng record ID.

Một thành viên kết luận: “Đây là lỗi Chrome cache.” Một thành viên khác cho rằng: “Có thể request ghi đè nhau do cập nhật đồng thời.”

### 14.1. Nhiệm vụ

1. Tách các dữ kiện quan sát được khỏi diễn giải.
2. Nêu ít nhất bốn giả thuyết cạnh tranh.
3. Viết ít nhất sáu câu hỏi trung lập để thu thập thêm bằng chứng.
4. Thiết kế ma trận test để phân biệt lỗi browser cache với lỗi cập nhật đồng thời.
5. Nêu expected output, state và side effect cần kiểm.
6. Đề xuất cách ghi kết luận nếu chưa thể tái hiện ổn định.
7. Nêu hai thiên kiến có thể khiến nhóm chọn sai nguyên nhân.

### 14.2. Gợi ý phân tích

**Quan sát:**

- Có tám báo cáo Chrome, một Firefox trong cửa sổ một tuần.
- Có người dùng mở cùng hồ sơ ở hai tab.
- API trả 200.
- Có log hai request PUT gần nhau cùng record ID.
- Chưa có dữ liệu xác nhận số lần thực sự ghi sai hoặc nội dung bị mất.

**Giả thuyết cạnh tranh:**

- H1: Browser cache hiển thị dữ liệu cũ dù server đã lưu đúng.
- H2: Hai request ghi đè nhau theo thứ tự đến server.
- H3: API trả 200 trước khi persistence hoàn tất hoặc không phản ánh lỗi lưu.
- H4: UI gửi payload cũ từ tab chưa refresh.
- H5: Người dùng chỉnh sửa cùng trường ở hai tab, gây lost update.
- H6: Test/telemetry đang ghi nhận nhầm một số trường hợp.

**Câu hỏi trung lập:**

- “Có thể cung cấp record ID, timestamp và request ID cho một lần xảy ra không?”
- “Sau khi reload hoàn toàn, dữ liệu server đọc lại có đúng không?”
- “Hai tab có cùng mở một phiên bản dữ liệu không?”
- “Request payload của hai lần PUT khác nhau ở trường nào?”
- “Server có version/ETag hoặc cơ chế phát hiện cập nhật cũ không?”
- “Lỗi có tái hiện trên cùng browser khi chỉ mở một tab không?”
- “Có khác biệt nào giữa response 200 và dữ liệu đọc lại sau đó?”
- “Các báo cáo có cùng phiên bản ứng dụng và cùng loại thao tác không?”

**Ma trận test gợi ý:**

| Browser | Số tab | Request | Mục đích |
|---|---:|---|---|
| Chrome | 1 | Một PUT, reload sau lưu | Baseline, kiểm cache đơn giản |
| Chrome | 2 | Hai PUT tuần tự từ hai phiên bản dữ liệu | Kiểm stale payload |
| Chrome | 2 | Hai PUT gần đồng thời với nội dung khác nhau | Kiểm lost update |
| Firefox | 1 | Một PUT và reload | Đối chứng browser |
| Firefox | 2 | Hai PUT đồng thời | Kiểm nguyên nhân không phụ thuộc Chrome |
| Chrome | 1 | Tắt cache theo cách kiểm soát nếu phù hợp | Kiểm giả thuyết cache, không thay đổi các biến khác |

**Expected cần kiểm:**

- Response phản ánh kết quả lưu theo contract.
- Readback từ server cho thấy dữ liệu cuối đúng theo quy tắc cập nhật.
- Nếu có version conflict, hệ thống thông báo xung đột và không âm thầm ghi đè dữ liệu mới hơn.
- Nếu chỉ là cache UI, reload/readback có thể cho thấy server đã lưu đúng.
- Audit log ghi nhận actor, version và thứ tự cập nhật theo yêu cầu; không lộ dữ liệu nhạy cảm.

**Kết luận khi chưa tái hiện ổn định:**

> “Có báo cáo dữ liệu cũ trên nhiều trình duyệt, tập trung nhiều hơn ở Chrome trong cửa sổ quan sát một tuần. API trả 200 và đã ghi nhận request PUT gần nhau trên cùng record ID. Chưa đủ bằng chứng kết luận nguyên nhân là browser cache hay cập nhật đồng thời. Nhóm tiếp tục thu request/response, version dữ liệu và readback sau lưu; owner là developer và QA; chưa đóng issue.”

**Thiên kiến có thể gặp:** anchoring do giả thuyết cache được nêu đầu tiên; confirmation bias khi chỉ chạy Chrome; availability nếu nhóm vừa xử lý một incident cache khác.

## 15. Câu hỏi tự kiểm tra

1. Tư duy phản biện khác với việc luôn phản đối ý kiến của người khác như thế nào?
2. Phân biệt quan sát, diễn giải, giả thuyết và kết luận bằng một ví dụ test fail.
3. Thiên kiến xác nhận có thể làm tester thiết kế test sai ra sao?
4. Vì sao chạy cùng một test nhiều lần không nhất thiết tạo ra nhiều bằng chứng độc lập?
5. Nêu ba câu hỏi phản chứng có thể dùng khi triage một lỗi thanh toán.
6. Phân biệt correlation và causation trong ví dụ lỗi xuất hiện sau một release.
7. Khi không thể cô lập biến trong production, cần làm gì để tránh kết luận quá mức?
8. Làm sao phản biện một ý kiến của quản lý mà vẫn giữ trao đổi chuyên nghiệp?
9. Tại sao expected phải được ghi trước khi xem actual khi có thể?
10. Khi nào cần ghi kết luận ở mức “có dấu hiệu” thay vì “đã xác minh”?

**Định hướng trả lời:** (1) Tư duy phản biện kiểm tra căn cứ của mọi lập luận, kể cả của chính mình; phản đối tự động không tạo giá trị. (2) Quan sát là dữ liệu; diễn giải là cách hiểu; giả thuyết là giải thích có thể kiểm; kết luận là nhận định sau khi đánh giá bằng chứng trong phạm vi. (3) Chỉ chọn dữ liệu thuận ý, bỏ test phản chứng, sửa expected để khớp actual. (4) Điều kiện lặp lại giống nhau có thể không độc lập; cùng lỗi hoặc cùng biến ẩn vẫn chi phối. (5) Nếu provider đã capture nhưng app chưa cập nhật thì trace nào cho biết callback? Nếu callback đã được nhận, state chuyển ở đâu? Nếu không retry, failure có còn không? (6) Cùng thời điểm không chứng minh nguyên nhân; cần kiểm biến và nhóm đối chứng. (7) Ghi giới hạn, dùng nhiều nguồn, trace, so sánh nhóm tương đồng và nêu mức chắc chắn. (8) Nêu dữ liệu, tác động và phép kiểm cần làm; không phán xét cá nhân. (9) Giảm việc diễn giải ngược để bảo vệ kết luận. (10) Khi dữ liệu thiếu, tái hiện không ổn định hoặc còn giả thuyết cạnh tranh chưa được loại trừ.

## 16. Checklist tư duy phản biện trong hoạt động kiểm thử

- [ ] Tôi đã tách **điều quan sát được** khỏi cách diễn giải?
- [ ] Giả thuyết có thể kiểm tra và nêu dấu hiệu bác bỏ?
- [ ] Expected có nguồn độc lập và được xác định trước khi xem actual?
- [ ] Tôi đã tìm ít nhất một lời giải thích cạnh tranh hợp lý?
- [ ] Có test đối chứng hoặc điều kiện gần giống nhưng không xảy ra lỗi?
- [ ] Biến cần giữ cố định và biến cần thay đổi đã rõ?
- [ ] Bằng chứng có nguồn, thời điểm, phiên bản, dữ liệu và môi trường?
- [ ] Tôi có đang dùng tiêu chuẩn bằng chứng khác nhau cho ý kiến thuận và nghịch?
- [ ] Có thiên kiến neo, quyền lực, gần đây, chi phí chìm hoặc quá tự tin ảnh hưởng đánh giá?
- [ ] Tôi đã hỏi câu hỏi mở và trung lập trước khi kết luận?
- [ ] Bằng chứng trái chiều đã được giải thích, không bị bỏ qua?
- [ ] Kết luận nêu phạm vi, giới hạn và mức chắc chắn?
- [ ] Nếu chưa đủ dữ liệu, đã ghi rõ việc cần thu thêm và owner?
- [ ] Bất đồng được xử lý bằng phép kiểm và bằng chứng, không phán xét cá nhân?
- [ ] Sau khi sửa, đã kiểm tra regression và cập nhật giả thuyết/nguyên nhân?

---

**Ghi nhớ:** Tư duy phản biện trong kiểm thử bắt đầu bằng việc phân biệt **quan sát với diễn giải**, đặt giả thuyết có thể kiểm chứng, chủ động tìm bằng chứng phản chứng và nhận diện thiên kiến có thể làm lệch quyết định. Câu hỏi tốt giúp nhóm làm rõ yêu cầu, thiết kế test có giá trị, triage đúng nguyên nhân và trao đổi bất đồng có trách nhiệm. Kết luận đáng tin phải nêu được **bằng chứng, phạm vi, giới hạn và điều gì có thể khiến ta thay đổi kết luận**.
