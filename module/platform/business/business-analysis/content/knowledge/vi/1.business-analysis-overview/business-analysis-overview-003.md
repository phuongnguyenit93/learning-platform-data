# Dùng sáu khái niệm của BACCM để phân tích một thay đổi

Một đề nghị như “hãy tự động hóa duyệt phiếu chi” mới nêu hướng giải pháp. Trước khi đặc tả màn hình hay luồng xử lý, BA cần làm rõ tổ chức đang cần điều gì, ai chịu tác động, điều kiện nào giới hạn lựa chọn và bằng cách nào biết thay đổi mang lại giá trị.

BACCM, viết đầy đủ là **Business Analysis Core Concept Model**, cung cấp sáu khái niệm để thực hiện việc đó: **Thay đổi, Nhu cầu, Giải pháp, Bên liên quan, Giá trị và Bối cảnh**. Trong chương Tổng quan BA của module BUSINESS_ANALYSIS, bài này dùng mô hình để phân tích một tình huống duyệt phiếu đề nghị chi. Kết quả phân tích là nền tảng cho khảo sát nhu cầu, mô hình hóa BPMN, diễn đạt quy tắc bằng DMN, đặc tả yêu cầu và đánh giá kết quả sau thay đổi.

Sau bài học, bạn có thể:

- Phân biệt sáu khái niệm và nhận ra khi một phát biểu đang trộn lẫn nhu cầu với giải pháp.
- Dùng các mối liên hệ giữa chúng để phát hiện thông tin còn thiếu.
- Viết một bản mô tả thay đổi có phạm vi, quy tắc và tiêu chí đánh giá có thể kiểm chứng.
- Áp dụng mô hình vào quy trình có điều kiện kiểm tra, trả lại và phân cấp duyệt.

## 1. Sáu khái niệm là sáu góc nhìn có liên hệ

BACCM không phải sáu bước phải làm xong theo thứ tự. BA có thể bắt đầu từ một nhu cầu được phản ánh, một giải pháp được đề xuất hoặc một thay đổi trong bối cảnh. Khi một khái niệm thay đổi, cần xem lại tác động lên các khái niệm còn lại.

| Khái niệm | Cách hiểu trong phân tích nghiệp vụ | Câu hỏi mở đầu |
|---|---|---|
| **Thay đổi — Change** | Sự chuyển đổi được thực hiện để đáp ứng một nhu cầu | Điều gì sẽ khác giữa hiện trạng và trạng thái mong muốn? |
| **Nhu cầu — Need** | Vấn đề hoặc cơ hội cần được giải quyết | Vì sao phải thay đổi, và điều gì xảy ra nếu chưa thay đổi? |
| **Giải pháp — Solution** | Cách thức cụ thể đáp ứng một hoặc nhiều nhu cầu trong một bối cảnh | Quy trình, quy tắc, con người hoặc công cụ nào sẽ đáp ứng nhu cầu? |
| **Bên liên quan — Stakeholder** | Cá nhân hoặc nhóm có quan hệ với nhu cầu, thay đổi hoặc giải pháp | Ai sử dụng, quyết định, cung cấp thông tin, chịu tác động hoặc chịu trách nhiệm? |
| **Giá trị — Value** | Mức đáng giá, tầm quan trọng hoặc tính hữu ích đối với một bên liên quan trong bối cảnh nhất định | Ai nhận được lợi ích, phải trả chi phí hoặc chấp nhận bất lợi nào? |
| **Bối cảnh — Context** | Các điều kiện ảnh hưởng đến thay đổi, đồng thời giúp hiểu thay đổi | Những quy định, nguồn lực, thời điểm, hệ thống và giới hạn nào đang chi phối? |

Không có khái niệm nào luôn quan trọng hơn các khái niệm còn lại. Một giải pháp khả thi về kỹ thuật vẫn có thể thất bại nếu sai nhu cầu; một nhu cầu có thật vẫn có thể chưa đáng ưu tiên nếu chi phí thay đổi vượt giá trị kỳ vọng.

### Phân biệt các phát biểu dễ nhầm

- “Nhân viên phải gửi lại phiếu nhiều lần vì không rõ thiếu chứng từ nào” mô tả một vấn đề cần tìm hiểu, có thể dẫn tới nhu cầu.
- “Thêm nút gửi phiếu” là một đề xuất thuộc giải pháp. Nó chưa giải thích vấn đề nào sẽ được giải quyết.
- “Phiếu đủ điều kiện từ 20 triệu đồng phải được giao cho giám đốc” là quy tắc nghiệp vụ định hướng hành vi của giải pháp.
- “Giảm thời gian chờ xử lý” nêu kết quả có giá trị kỳ vọng; muốn đánh giá còn phải xác định cách đo và mức mục tiêu.
- “Hoàn thành trong quý tới với nguồn lực hiện có” là một điều kiện bối cảnh nếu được người có thẩm quyền xác nhận.

Một câu có thể chứa nhiều khái niệm. Mục đích phân loại là làm rõ lập luận và tìm chỗ thiếu thông tin, không phải ép mọi câu vào duy nhất một ô.

## 2. Tình huống: thay đổi cách tiếp nhận và giao duyệt phiếu

Tổ chức đang xem xét cải tiến quy trình duyệt phiếu đề nghị chi. Trong bài thực hành, sử dụng các quy tắc giả lập sau:

1. **Trước tiên kiểm tra số tiền là số nguyên dương.** Số tiền bằng 0, số âm, không phải số nguyên hoặc thiếu giá trị không vượt qua bước này.
2. Nếu số tiền hợp lệ nhưng phiếu **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Với phiếu hợp lệ và đủ chứng từ, **trưởng bộ phận duyệt khi số tiền dưới 20.000.000 đồng**.
4. Với phiếu hợp lệ và đủ chứng từ, **giám đốc duyệt khi số tiền từ 20.000.000 đồng trở lên**.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp** để đánh giá thay đổi.

Các quy tắc trên là dữ kiện đã cho của bài tập. Chúng chưa cho biết quy trình hiện tại đang dùng email hay phần mềm, ai kiểm tra chứng từ, mức thời gian chờ hiện tại hoặc mục tiêu cải thiện. BA phải ghi những điểm này là thông tin cần xác nhận, không biến suy đoán thành sự thật.

Bài tập tập trung vào tiếp nhận, kiểm tra điều kiện và giao cấp duyệt. Việc thanh toán thực tế, hạch toán hoặc kết nối ngân hàng không tự động thuộc phạm vi chỉ vì đây là phiếu đề nghị chi.

## 3. Phân tích tình huống bằng sáu khái niệm

### 3.1. Nhu cầu: nêu vấn đề trước khi chọn cách làm

Một giả thuyết nhu cầu có thể là:

> Tổ chức cần chuyển các phiếu đủ điều kiện tới đúng cấp có thẩm quyền và giảm thời gian phiếu phải chờ được xử lý.

Đây là **giả thuyết cần khảo sát** nếu chưa có bằng chứng về hiện trạng. BA cần hỏi và kiểm tra:

- Có phiếu bị giao sai cấp hay chỉ có lo ngại rằng điều đó có thể xảy ra?
- Thời gian chờ tập trung ở khâu bổ sung chứng từ hay ở khâu duyệt?
- Nhóm phiếu nào bị ảnh hưởng nhiều nhất? Tần suất và hậu quả là gì?
- Có dữ liệu lịch sử, phản ánh người dùng hoặc kết quả kiểm tra nào hỗ trợ nhận định?

Nếu phần lớn thời gian nằm ở việc người đề nghị bổ sung hồ sơ, chỉ tự động giao cấp duyệt có thể chưa tạo được tác động đáng kể. Kết quả khảo sát phải định hướng ưu tiên của giải pháp.

Phát biểu “cần một ứng dụng mới” chưa đủ để diễn đạt nhu cầu. Hãy hỏi tiếp ứng dụng đó giải quyết vấn đề gì, với ai và có thể chứng minh bằng dấu hiệu nào.

### 3.2. Thay đổi: mô tả điều gì sẽ khác

Thay đổi dự kiến có thể gồm:

- Áp dụng rõ thứ tự kiểm tra số tiền, kiểm tra chứng từ rồi mới chọn cấp duyệt.
- Cho người đề nghị biết lý do phiếu chưa được chuyển duyệt và việc cần bổ sung.
- Ghi lại thời điểm giao và xử lý để theo dõi thời gian chờ.
- Xác định cấp duyệt chuẩn để đối chiếu với cấp thực tế được giao.

Ở giai đoạn này, không được khẳng định rằng hiện trạng đang thiếu tất cả các khả năng trên. Sau khảo sát, BA mô tả phần nào đã có, phần nào cần điều chỉnh và phần nào là mới.

Một phát biểu thay đổi tốt phải có ranh giới. Chẳng hạn: “chuẩn hóa điều kiện chuyển duyệt và cách giao cấp duyệt cho phiếu đề nghị chi” rõ hơn “số hóa toàn bộ tài chính”. Phạm vi rộng hơn cần một nhu cầu và quyết định riêng.

### 3.3. Giải pháp: bao gồm quy trình, quy tắc và cách vận hành

Giải pháp không chỉ là phần mềm. Hai phương án sơ bộ đều có thể được phân tích:

| Phương án | Thành phần chính | Điểm phải kiểm chứng |
|---|---|---|
| Chuẩn hóa quy trình với công cụ đang có | Biểu mẫu, hướng dẫn kiểm tra, bảng phân cấp, nhật ký giao xử lý | Người vận hành có tuân thủ được không; dữ liệu có đủ tin cậy để đo không? |
| Hỗ trợ bằng hệ thống | Kiểm tra dữ liệu, trạng thái chờ bổ sung, tự động xác định cấp, nhật ký sự kiện | Quy tắc có được thực thi đúng thứ tự; hệ thống có ghi đủ dữ liệu và xử lý ngoại lệ không? |

BACCM giúp giữ cả hai phương án trong cuộc trao đổi cho đến khi có căn cứ lựa chọn. Chưa có dữ liệu chi phí, khối lượng phiếu và khả năng công cụ hiện tại thì chưa thể kết luận phương án nào tối ưu.

Dù chọn phương án nào, hành vi nghiệp vụ phải nhất quán:

```text
Nhận phiếu
  → Số tiền có phải số nguyên dương?
      Không: thông báo dữ liệu không hợp lệ; chưa chọn cấp duyệt
      Có: kiểm tra chứng từ
          Thiếu: trả lại để bổ sung; chưa chọn cấp duyệt
          Đủ: xác định cấp theo số tiền
              Dưới 20.000.000 đồng: trưởng bộ phận
              Từ 20.000.000 đồng: giám đốc
```

Điều kiện “từ 20 triệu đồng” bao gồm đúng **20.000.000 đồng**. Một phiếu 25.000.000 đồng thiếu chứng từ phải được trả lại bổ sung; không giao ngay cho giám đốc chỉ vì số tiền đã vượt ngưỡng.

### 3.4. Bên liên quan: xác định quan hệ và điều cần xác nhận

Danh sách chức danh chỉ là điểm bắt đầu. BA cần biết từng nhóm có quan hệ gì với thay đổi và ai có quyền xác nhận thông tin.

| Bên liên quan dự kiến | Quan hệ với thay đổi | Nội dung cần làm rõ |
|---|---|---|
| Người đề nghị chi | Tạo phiếu, cung cấp dữ liệu và bổ sung hồ sơ | Hiểu thế nào là hồ sơ đủ; nhận phản hồi bằng cách nào? |
| Trưởng bộ phận | Cấp duyệt với phiếu đủ điều kiện dưới ngưỡng | Công việc được giao đến đâu; có tình huống vắng mặt cần xử lý không? |
| Giám đốc | Cấp duyệt với phiếu đủ điều kiện từ ngưỡng | Có quy định ủy quyền đã được phê duyệt không? |
| Nhóm tiếp nhận hoặc kiểm tra hồ sơ | Có thể kiểm tra tính đầy đủ của chứng từ | Nhóm này có tồn tại không; kiểm tra theo danh mục nào? |
| Chủ quy trình | Chịu trách nhiệm về kết quả vận hành | Ai xác nhận phạm vi, quy tắc, định nghĩa chỉ số và mục tiêu? |
| Nhóm vận hành dữ liệu hoặc phát triển hệ thống | Hỗ trợ thực hiện và thu thập bằng chứng | Có nguồn dữ liệu, dấu thời gian và mã phiếu ổn định không? |

Những vai trò ngoài người đề nghị và hai cấp duyệt là các bên **cần khảo sát**, không phải cơ cấu tổ chức đã được dữ kiện xác nhận. Nếu một người đồng thời đảm nhiệm nhiều vai trò, vẫn cần phân biệt trách nhiệm của từng vai trò trong quy trình.

Không tự tạo thêm quy tắc ủy quyền, phê duyệt nhiều cấp hoặc danh mục chứng từ. Đó là các câu hỏi nghiệp vụ cần người có thẩm quyền trả lời.

### 3.5. Giá trị: kết nối lợi ích với bằng chứng

Các bên liên quan có thể đánh giá giá trị khác nhau:

- Người đề nghị muốn biết phiếu đang ở đâu và phải bổ sung gì.
- Người duyệt muốn nhận đúng việc thuộc thẩm quyền, với đủ thông tin.
- Chủ quy trình muốn giảm sai cấp và nhận diện khâu chờ kéo dài.
- Nhóm vận hành muốn cách làm có chi phí và khối lượng duy trì chấp nhận được.

Không nên đồng nhất giá trị với “có thêm màn hình” hoặc “đã triển khai đúng hạn”. Đó có thể là đầu ra của dự án; giá trị phải gắn với kết quả mà bên liên quan cần.

Hai chỉ số bắt buộc của tình huống cần được định nghĩa trước khi đo:

**Thời gian chờ của một lượt xử lý:** thời điểm người được giao bắt đầu xử lý trừ thời điểm lượt công việc đó được giao. Trong bài tập này, lượt được đo là lượt giao cấp duyệt đầu tiên cho phiếu đã hợp lệ và đủ chứng từ. Đây là thời gian trôi qua theo đồng hồ, chưa loại giờ nghỉ.

**Tỷ lệ sai cấp khi giao lần đầu:** số phiếu đủ điều kiện được giao lần đầu tới cấp khác cấp chuẩn, chia cho tổng số phiếu đủ điều kiện đã được giao lần đầu trong cùng tập đo, rồi nhân 100%.

Với định nghĩa này:

- Phiếu sai số tiền hoặc thiếu chứng từ, chưa được giao duyệt, không thuộc mẫu số của tỷ lệ sai cấp.
- Mỗi phiếu chỉ được tính một lần trong chỉ số giao lần đầu; chuyển tiếp sau đó không làm tăng mẫu số.
- Nếu không có phiếu đủ điều kiện đã được giao, tỷ lệ là **chưa có dữ liệu để tính**, không mặc định bằng 0%.
- Lượt chưa có thời điểm bắt đầu xử lý chưa có thời gian chờ hoàn tất. Cần báo riêng tuổi chờ đến thời điểm quan sát; không âm thầm loại toàn bộ phiếu đang chờ rồi kết luận quy trình nhanh hơn.
- Thời gian người đề nghị bổ sung chứng từ có thể cần một chỉ số riêng. Không gộp nó vào chỉ số chờ người duyệt rồi so sánh các kỳ có định nghĩa khác nhau.

Khi triển khai thực tế, các bên có thể chọn thêm trung vị, phân vị hoặc cách tính theo giờ làm việc. Mọi thay đổi định nghĩa phải được thống nhất và áp dụng nhất quán khi so sánh trước–sau. Mức mục tiêu như giảm bao nhiêu phần trăm cần dữ liệu nền và thỏa thuận; bài tập không cung cấp một mức mục tiêu mặc định.

### 3.6. Bối cảnh: giới hạn và điều kiện làm thay đổi cách hiểu

Trong tình huống này, bối cảnh đã biết gồm đơn vị tiền là đồng, số tiền phải là số nguyên dương, ngưỡng 20.000.000 đồng và điều kiện đủ chứng từ trước khi giao cấp duyệt.

Các điều kiện khác cần xác nhận có thể gồm:

- Khối lượng phiếu, thời điểm cao điểm và khả năng xử lý của từng vai trò.
- Nguồn xác định bộ phận của người đề nghị và người giữ chức danh duyệt.
- Danh mục chứng từ áp dụng cho từng loại chi và ai có quyền cập nhật.
- Công cụ đang dùng, chất lượng dữ liệu và khả năng ghi nhật ký.
- Cách ghi nhận khi quy tắc phân cấp thay đổi theo thời gian.

Bối cảnh không chỉ là danh sách rủi ro. Nó giúp hiểu tại sao một giải pháp phù hợp ở nơi này nhưng chưa chắc phù hợp ở nơi khác. Ví dụ, một biểu mẫu và nhật ký thủ công có thể đáp ứng khối lượng nhỏ, nhưng cần kiểm chứng lại khi khối lượng tăng hoặc yêu cầu theo dõi thời gian trở nên chặt chẽ hơn.

## 4. Kiểm tra mối liên hệ, không chỉ điền đủ sáu ô

Một bản phân tích có đủ sáu nhãn vẫn có thể thiếu nhất quán. Hãy đặt câu hỏi nối các khái niệm:

| Liên hệ cần kiểm tra | Câu hỏi cho tình huống |
|---|---|
| Nhu cầu ↔ Giá trị | Giảm sai cấp giúp bên nào, và có bằng chứng nào chứng minh kết quả? |
| Nhu cầu ↔ Giải pháp | Tự động chọn cấp có xử lý nguyên nhân chờ thực tế không? |
| Thay đổi ↔ Bên liên quan | Ai phải làm khác đi khi phiếu thiếu chứng từ được trả lại trước bước chọn cấp? |
| Giải pháp ↔ Bối cảnh | Công cụ hiện tại có thể kiểm tra số nguyên và lưu thời điểm giao xử lý không? |
| Giá trị ↔ Bối cảnh | Lợi ích kỳ vọng có tương xứng chi phí duy trì và khối lượng phiếu không? |
| Thay đổi ↔ Giải pháp | Các thành phần được đề xuất có bao phủ đầy đủ thay đổi đã thống nhất không? |

Ví dụ, nếu khảo sát cho thấy danh mục chứng từ chưa rõ ràng, đó là thông tin bối cảnh tác động đến giải pháp kiểm tra hồ sơ, công việc của người đề nghị và khả năng giảm thời gian chờ. BA cần cập nhật các phần liên quan, không chỉ thêm một dòng vào mục bối cảnh.

## 5. Chuyển phân tích thành đầu vào cho các công việc BA tiếp theo

BACCM giúp định hướng nội dung cần phân tích; nó không thay thế đặc tả chi tiết hoặc mô hình quy trình.

| Kết quả từ phân tích | Đầu vào có thể tạo tiếp | Điểm cần giữ nhất quán |
|---|---|---|
| Các trạng thái và trách nhiệm xử lý | Quy trình BPMN | Nhánh thiếu chứng từ quay về bổ sung trước bước chọn cấp |
| Điều kiện hợp lệ, đủ chứng từ và ngưỡng tiền | Quy tắc hoặc bảng quyết định DMN | Chặn dữ liệu không hợp lệ trước; đúng ngưỡng thuộc giám đốc |
| Hành vi mong muốn của giải pháp | Đặc tả yêu cầu và tiêu chí nghiệm thu | Mỗi điều kiện có ví dụ đạt, không đạt và trường hợp biên |
| Các chỉ số giá trị | Kế hoạch đo và đối soát dữ liệu, có thể dùng SQL | Cùng đơn vị đo, cùng tập phiếu và cùng định nghĩa thời điểm |
| Các câu hỏi bối cảnh chưa giải đáp | Kế hoạch khảo sát và danh sách quyết định cần xác nhận | Phân biệt dữ kiện, giả định và quyết định đã được duyệt |

Ví dụ một tiêu chí có thể kiểm chứng:

> Với phiếu có số tiền 20.000.000 đồng và đủ chứng từ, khi xác định cấp duyệt, kết quả phải là giám đốc.

Ví dụ thứ hai kiểm tra thứ tự xử lý:

> Với phiếu 25.000.000 đồng thiếu chứng từ, khi tiếp nhận, kết quả phải là trả lại để bổ sung và chưa chọn cấp duyệt.

Hai ví dụ trên kiểm tra các hành vi khác nhau. Chỉ kiểm tra ngưỡng tiền sẽ bỏ sót điều kiện tiên quyết về chứng từ.

## 6. Thực hành: lập bản phân tích và kiểm tra giá trị

### Đề bài

Dùng các quy tắc ở phần 2. Các bản ghi dưới đây là **dữ liệu giả lập độc lập để luyện tập**, không phải số liệu hiện trạng đã được khảo sát. Các thời điểm thuộc cùng một ngày, cùng múi giờ và không có giờ nghỉ cần loại trừ.

| Mã phiếu | Số tiền, đồng | Đủ chứng từ | Cấp được giao lần đầu | Thời điểm giao | Bắt đầu xử lý |
|---|---:|---|---|---|---|
| P01 | 19.000.000 | Có | Trưởng bộ phận | 09:00 | 09:15 |
| P02 | 20.000.000 | Có | Trưởng bộ phận | 09:05 | 09:25 |
| P03 | 0 | Có | Chưa giao | — | — |
| P04 | 25.000.000 | Không | Chưa giao | — | — |
| P05 | 20.000.000,5 | Có | Chưa giao | — | — |
| P06 | 21.000.000 | Có | Giám đốc | 09:10 | 09:40 |

P05 có giá trị hai mươi triệu đồng cộng nửa đồng; dấu phẩy ở đây là dấu thập phân. Cột “cấp được giao lần đầu” là hành vi quan sát được, có thể sai quy tắc. Không dùng cột đó làm nguồn xác định cấp chuẩn.

Thực hiện các yêu cầu sau trước khi xem phần tự đối chiếu:

1. Viết một câu cho mỗi khái niệm BACCM áp dụng vào thay đổi này. Đánh dấu rõ điều đã biết và điều mới là giả thuyết.
2. Với từng phiếu, xác định kết quả kiểm tra dữ liệu, kết quả kiểm tra chứng từ nếu được thực hiện và cấp chuẩn nếu đủ điều kiện.
3. Tính thời gian chờ trung bình và tỷ lệ sai cấp của tập dữ liệu theo định nghĩa trong bài. Nêu mẫu số và các phiếu bị loại khỏi tập đo cùng lý do.
4. Nêu ba câu hỏi khảo sát có thể làm thay đổi phương án giải pháp hoặc cách đánh giá giá trị.
5. Giải thích vì sao chưa thể từ sáu bản ghi này kết luận một phương án đã cải thiện quy trình.

### Tự đối chiếu: xử lý phiếu

| Phiếu | Kết quả đúng theo quy tắc | Nhận xét |
|---|---|---|
| P01 | Số tiền hợp lệ, đủ chứng từ; cấp chuẩn là trưởng bộ phận | Giao đúng cấp |
| P02 | Số tiền hợp lệ, đủ chứng từ; cấp chuẩn là giám đốc | Giao lần đầu sai cấp vì đúng ngưỡng 20.000.000 đồng |
| P03 | Số tiền không hợp lệ; dừng ở bước kiểm tra số tiền | Chưa kiểm tra chứng từ để quyết định luồng tiếp theo; chưa chọn cấp |
| P04 | Số tiền hợp lệ nhưng thiếu chứng từ; trả lại bổ sung | Chưa chọn cấp duyệt, dù số tiền trên ngưỡng |
| P05 | Số tiền không phải số nguyên; dừng ở bước kiểm tra số tiền | Chưa chọn cấp; không làm tròn ngầm để tiếp tục |
| P06 | Số tiền hợp lệ, đủ chứng từ; cấp chuẩn là giám đốc | Giao đúng cấp |

Bài này chưa quy định thao tác sửa và gửi lại phiếu sau khi báo dữ liệu không hợp lệ. BA cần làm rõ hành vi đó trước khi đặc tả đầy đủ, nhưng không cần nó để quyết định rằng P03 và P05 chưa được chuyển duyệt.

### Tự đối chiếu: đo lường

Ba phiếu P01, P02 và P06 đủ điều kiện và đã được giao lần đầu. Thời gian chờ lần lượt là 15, 20 và 30 phút.

```text
Thời gian chờ trung bình = (15 + 20 + 30) / 3
                         = 65 / 3
                         ≈ 21,67 phút

Tỷ lệ sai cấp khi giao lần đầu = 1 / 3 × 100%
                              ≈ 33,33%
```

P02 vẫn thuộc tập đo thời gian chờ vì chỉ số đang đo lượt giao xử lý đầu tiên, kể cả khi giao sai cấp. Chỉ số này chưa đo toàn bộ độ trễ đến khi phiếu được đúng người có thẩm quyền xử lý. Nếu muốn đo kết quả đó, cần bổ sung các sự kiện chuyển lại, giao lại và bắt đầu xử lý đúng cấp.

P03 và P05 bị loại vì số tiền không hợp lệ. P04 chưa đủ chứng từ và chưa được giao nên cũng không thuộc tập đo đã định nghĩa. Việc loại này phải được báo rõ; không được diễn giải 21,67 phút là thời gian xử lý trung bình của mọi phiếu.

Không thể kết luận có cải thiện vì chưa có số liệu trước thay đổi, chưa có mục tiêu được thống nhất và tập sáu bản ghi chỉ là dữ liệu luyện tập. Để đánh giá thực tế, còn phải kiểm tra tính so sánh của giai đoạn đo, cơ cấu phiếu và mức đầy đủ của nhật ký.

### Tự đối chiếu: bản phân tích sáu khái niệm

Một câu trả lời chấp nhận được có thể như sau:

| Khái niệm | Phát biểu minh họa |
|---|---|
| Thay đổi | Chuẩn hóa thứ tự kiểm tra và cách giao cấp duyệt, đồng thời ghi nhận dữ liệu chờ xử lý |
| Nhu cầu | Cần bảo đảm phiếu đủ điều kiện đến đúng cấp và quản lý thời gian chờ; mức độ vấn đề thực tế cần khảo sát |
| Giải pháp | Có thể chuẩn hóa quy trình bằng công cụ hiện có hoặc hỗ trợ bằng hệ thống; chưa đủ căn cứ chọn phương án |
| Bên liên quan | Người đề nghị, trưởng bộ phận, giám đốc và các vai trò kiểm tra, quản lý quy trình cần được xác nhận |
| Giá trị | Kỳ vọng giảm sai cấp và giảm chờ; dùng định nghĩa đo thống nhất, xác lập dữ liệu nền và mục tiêu sau khảo sát |
| Bối cảnh | Số tiền bằng đồng, phải là số nguyên dương; đủ chứng từ trước khi chọn cấp; ngưỡng phân cấp là 20.000.000 đồng |

Ba câu hỏi khảo sát có giá trị là: chứng từ được xem là đủ theo danh mục nào; thời gian chờ hiện tập trung ở khâu nào; công cụ đang dùng có lưu được thời điểm giao và bắt đầu xử lý không. Mỗi câu trả lời có thể làm thay đổi phạm vi, thành phần giải pháp hoặc cách đo.

## 7. Tự kiểm tra trước khi dùng kết quả phân tích

Trước khi chuyển sang mô hình hóa hoặc đặc tả, hãy kiểm tra:

- Nhu cầu đã được diễn đạt bằng vấn đề hoặc cơ hội, có phân biệt với phương án giải pháp chưa?
- Thay đổi có phạm vi rõ và có người chịu tác động được nhận diện chưa?
- Các quy tắc có bao phủ điều kiện tiên quyết và trường hợp đúng ngưỡng chưa?
- Mỗi lợi ích kỳ vọng đã gắn với một bên liên quan và cách quan sát kết quả chưa?
- Dữ kiện, giả định, câu hỏi mở và quyết định đã được xác nhận có được phân biệt không?
- Khi một điều kiện bối cảnh thay đổi, các phần nhu cầu, giải pháp, bên liên quan và giá trị có được xem lại không?

Một bản phân tích BACCM hữu ích giúp người đọc truy được từ lý do thay đổi đến cách thực hiện và bằng chứng đánh giá. Trong tình huống này, chuỗi lập luận phải giữ được cả nhu cầu giao đúng thẩm quyền, thứ tự kiểm tra bắt buộc và cách đo minh bạch; thiếu một mắt xích thì việc đặc tả và nghiệm thu ở bước sau sẽ mất căn cứ.