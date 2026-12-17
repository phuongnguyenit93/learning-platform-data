# Viết user story và làm rõ giá trị đối với người sử dụng

User story diễn đạt ngắn một nhu cầu từ góc nhìn của người sử dụng hoặc bên nhận giá trị. Nó giúp nhóm trao đổi về **ai cần khả năng gì và vì sao khả năng đó có ích**. Một câu đúng mẫu nhưng giá trị chỉ lặp lại tên tính năng vẫn chưa giúp nhóm biết nên xây gì hoặc bằng cách nào xác nhận đã đáp ứng.

Trong module BUSINESS_ANALYSIS, user story là một cách tổ chức yêu cầu bên cạnh quy trình BPMN, quy tắc DMN, dữ liệu và đặc tả khác. Story cần được làm rõ bằng trao đổi, ví dụ và tiêu chí nghiệm thu. Nó không tự thay tất cả tài liệu hoặc bằng chứng để phát triển, kiểm thử và vận hành đúng.

Sau bài học, bạn có thể:

- Viết story có vai trò cụ thể, khả năng và giá trị không lặp nghĩa.
- Tìm nhu cầu phía sau đề nghị màn hình, nút hoặc tác vụ kỹ thuật.
- Làm rõ story bằng bối cảnh, quy tắc, dữ liệu và kết quả mong muốn.
- Tách story theo phần giá trị có thể kiểm chứng, giữ đúng điều kiện tiên quyết.
- Viết tiêu chí nghiệm thu cho đầu vào thông thường, không hợp lệ và đúng ngưỡng.

## 1. Story là điểm bắt đầu cho hiểu chung

Một cấu trúc thường dùng:

> Là **[vai trò]**, tôi muốn **[khả năng hoặc kết quả]**, để **[giá trị trong công việc]**.

Không bắt buộc mọi yêu cầu phải có đúng câu này. Cấu trúc hữu ích khi nó làm rõ người dùng và lý do, không phải vì chứa ba cụm từ theo mẫu.

Có thể nhìn story qua ba phần bổ sung:

| Phần | Vai trò |
|---|---|
| Bản ghi ngắn | Giữ nhu cầu, vai trò và giá trị để trao đổi |
| Cuộc trao đổi | Làm rõ bối cảnh, quy tắc, dữ liệu, ngoại lệ và phần chưa biết |
| Xác nhận | Dùng ví dụ và tiêu chí nghiệm thu để biết kết quả đáp ứng |

Một câu story không đủ cho mọi người tự suy ra điều kiện. Khi nhóm ít cơ hội trao đổi trực tiếp, cần ghi lại chi tiết đủ dùng và liên kết nguồn. Không dùng tính ngắn gọn như lý do để để trống quy tắc quan trọng.

### Ví dụ câu đúng mẫu nhưng chưa có ích

> Là người dùng, tôi muốn có nút gửi, để có thể gửi phiếu.

Vai trò quá rộng, khả năng bị khóa vào một thành phần giao diện và giá trị chỉ lặp lại hành vi. Cần hỏi người gửi đang muốn đạt điều gì, trong tình huống nào và điều gì khiến việc đó có ý nghĩa.

Một cách khởi đầu rõ hơn:

> Là người đề nghị chi, tôi muốn biết phiếu chưa đạt điều kiện nào khi gửi, để sửa thông tin trước khi tiếp tục quy trình.

Câu này vẫn cần xác nhận loại điều kiện, phản hồi và cách sửa. Nó mở cuộc trao đổi đúng chủ đề mà chưa quyết định mọi chi tiết giao diện.

## 2. Chọn vai trò theo nhu cầu thực tế

Vai trò cần phản ánh một quan hệ hoặc công việc có liên quan, không nhất thiết là chức danh trong sơ đồ tổ chức.

| Cách ghi | Điểm cần xem lại |
|---|---|
| “Người dùng” cho mọi story | Không phân biệt người nhập, người duyệt, hỗ trợ hoặc người dùng báo cáo |
| “Quản trị viên” cho mọi nhu cầu | Có thể che việc người thực hiện bình thường cần khả năng đó |
| “Hệ thống muốn…” | Không cho biết bên nào nhận giá trị; công việc kỹ thuật có thể cần mô tả riêng |
| “Người đề nghị có phiếu bị trả lại” | Nêu được tình huống và mục tiêu bổ sung cần làm rõ |
| “Người đối soát dữ liệu giao duyệt” | Phù hợp khi nhu cầu là kiểm tra bằng chứng, dù không trực tiếp nhập phiếu |

Người dùng gián tiếp vẫn có thể là vai trò của story nếu họ dùng thông tin hoặc kết quả để làm việc. Không loại họ chỉ vì họ không đăng nhập màn hình chính.

Không cần dựng một chân dung hư cấu dài khi vai trò và bối cảnh đã đủ. Nếu những nhóm có điều kiện công việc khác nhau, ghi khác biệt có căn cứ và kiểm tra nhu cầu thay vì tự gán tính cách.

## 3. Diễn đạt giá trị không vòng tròn

Giá trị có thể là thực hiện đúng bước tiếp, giảm không chắc chắn, tránh xử lý sai, ra quyết định có căn cứ hoặc nhận được kết quả cần thiết. Cần gắn với công việc, không chỉ khẳng định “tiện hơn” hay “hiệu quả hơn”.

| Phần giá trị chưa rõ | Cách làm rõ |
|---|---|
| “Để dùng chức năng này” | Hỏi chức năng giúp hoàn thành nhiệm vụ nào |
| “Để có thêm dữ liệu” | Hỏi dữ liệu phục vụ quyết định hoặc hành động nào |
| “Để nhanh hơn” | Hỏi nhanh ở bước nào, hiện chờ vì sao, bằng chứng và cách đo là gì |
| “Để tăng trải nghiệm” | Hỏi người dùng cần hiểu hoặc làm được điều gì khác đi |
| “Để không phải đoán việc cần bổ sung” | Có kết quả sử dụng cụ thể; cần làm rõ thông tin và tình huống |

Giá trị được viết trong story có thể là kỳ vọng cần kiểm chứng. Không biến một câu “để giảm chờ” thành lời khẳng định giải pháp chắc chắn tạo mức giảm cụ thể.

### Đi từ tính năng tới nhu cầu

Khi được đề nghị “thêm nút nhắc người duyệt”, có thể hỏi:

- Ai cần biết hoặc làm gì khi công việc đang chờ?
- Trong một trường hợp gần đây, họ thiếu thông tin hay người nhận chưa xử lý?
- Có quy tắc thời hạn hoặc trách nhiệm đã được xác nhận không?
- Thông báo là cách duy nhất hay có lựa chọn nào khác?
- Kết quả nào chứng minh nhu cầu được đáp ứng?

Có thể giữ đề xuất nút trong phương án, nhưng story nên phản ánh nhu cầu và phần lựa chọn đã thật sự được quyết định.

## 4. Làm rõ story bằng các thông tin phù hợp

Một mục story dùng để thực hiện có thể gồm:

| Nội dung | Câu hỏi |
|---|---|
| Tiêu đề và mã | Có thể tham chiếu ngắn, ổn định không? |
| Vai trò, khả năng, giá trị | Ai cần gì và vì sao? |
| Bối cảnh và ranh giới | Bắt đầu/kết thúc ở đâu; phần nào chưa cam kết? |
| Nguồn | Nhu cầu, quy tắc hoặc quyết định nào làm căn cứ? |
| Điều kiện và dữ liệu | Đầu vào, kiểu/đơn vị, trạng thái, định danh và sự kiện nào? |
| Quy tắc | Có điều kiện tiên quyết, ngưỡng và ngoại lệ nào được phép? |
| Tiêu chí nghiệm thu | Kết quả quan sát hoặc đối soát nào chứng minh đáp ứng? |
| Phụ thuộc | Cần danh mục, nguồn hoặc story nào khác? |
| Câu hỏi mở | Phần chưa biết ảnh hưởng hành vi hoặc khả năng thực hiện |
| Trạng thái | Đang khám phá, cần xác nhận, đủ cho phần thực hiện nào hoặc đã thay thế |

Không bắt buộc viết tất cả trong câu ba vế. Có thể liên kết BPMN, bảng quy tắc, từ điển dữ liệu và tiêu chí chung. Cần giữ một nguồn nội dung chính để tránh sao chép rồi cập nhật lệch.

### Những điều không nên giấu trong trao đổi miệng

Ghi lại các quyết định làm thay đổi kết quả, điều kiện biên, trách nhiệm, dữ liệu hoặc phạm vi. Một người vắng buổi trao đổi phải có cách hiểu nội dung hiện hành mà không dựa vào truyền miệng.

Nếu chưa xác nhận một điều kiện cốt lõi, không gọi story sẵn sàng chỉ vì câu đã viết xong. Có thể bàn giao bản nháp với câu hỏi rõ để tiếp tục khảo sát.

## 5. Tình huống giả lập: tiếp nhận và giao phiếu đề nghị chi

Dùng đúng quy tắc:

1. **Trước tiên kiểm tra số tiền phải là số nguyên dương.** Giá trị thiếu, 0, âm hoặc có phần thập phân chưa đủ điều kiện.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả lại để bổ sung **trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ, đủ chứng từ và **dưới 20.000.000 đồng** do trưởng bộ phận duyệt.
4. Phiếu hợp lệ, đủ chứng từ và **từ 20.000.000 đồng** do giám đốc duyệt.
5. Cần đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đúng 20 triệu đồng thuộc giám đốc khi đủ điều kiện. Phiếu 25 triệu đồng thiếu chứng từ phải trả lại, chưa chọn cấp. Không được làm tròn ngầm số có phần thập phân để chuyển duyệt.

Bài chưa cho danh mục chứng từ, cách sửa/gửi lại, nguồn người giữ chức danh hoặc ủy quyền. Vai trò tiếp nhận và chủ quy trình ở ví dụ dưới đây là giả định tổ chức để luyện viết; cần xác nhận lại trong nhiệm vụ thật.

## 6. Bộ story mẫu có giá trị và giới hạn rõ

### US-01 — Hiểu dữ liệu số tiền chưa hợp lệ

> Là người đề nghị chi, tôi muốn được biết số tiền chưa đạt điều kiện khi gửi phiếu, để sửa dữ liệu trước khi phiếu tiếp tục được xử lý.

Nguồn cốt lõi là điều kiện số nguyên dương. Việc cung cấp phản hồi là cách đáp ứng đề xuất cần làm rõ với người sử dụng; đối tượng nhận, kênh và nội dung cụ thể chưa được đề bài xác nhận.

Tiêu chí cho phần logic đã biết:

- Với giá trị thiếu, 0, số âm hoặc có phần thập phân, phiếu chưa vượt qua kiểm tra số tiền.
- Chưa thực hiện chọn/giao cấp từ giá trị không hợp lệ.
- Không làm tròn ngầm giá trị sai để áp dụng ngưỡng.

Cách sửa, lưu nháp hoặc gửi lại cần được làm rõ nếu thuộc phần thực hiện. Story này không tự quy định mọi thao tác giao diện.

### US-02 — Biết hồ sơ cần bổ sung

> Là người đề nghị có phiếu thiếu chứng từ, tôi muốn biết phần hồ sơ cần bổ sung, để thực hiện đúng việc tiếp theo thay vì phải đoán hoặc hỏi lại.

Điều kiện: số tiền đã hợp lệ, nhưng hồ sơ thiếu theo tiêu chí cần xác nhận. Giá trị về hiểu bước tiếp là nhu cầu mẫu để kiểm chứng, không phải số liệu chứng minh mọi người hiện đang hỏi lại.

Tiêu chí logic:

- Phiếu có số tiền hợp lệ nhưng thiếu chứng từ được trả lại trước chọn cấp.
- Với 25 triệu đồng thiếu chứng từ, chưa xác định giám đốc; với 10 triệu đồng thiếu chứng từ, cũng chưa xác định trưởng bộ phận.
- Thông tin cần bổ sung phải dựa trên danh mục và kết quả kiểm tra được xác nhận, không tự bịa danh mục.

Phụ thuộc là danh mục, người kiểm tra và thông tin phản hồi. Khi chúng chưa rõ, phần đặc tả chi tiết của story chưa đủ để thực hiện đầy đủ.

### US-03 — Xác định đúng cấp cho phiếu đủ điều kiện

> Là người tiếp nhận và giao phiếu, tôi muốn xác định cấp duyệt theo điều kiện đã thống nhất, để phiếu đủ điều kiện đến đúng vai trò có thẩm quyền.

Tiêu chí:

- Số tiền hợp lệ, đủ chứng từ, dưới 20.000.000 đồng: cấp trưởng bộ phận.
- Số tiền hợp lệ, đủ chứng từ, từ 20.000.000 đồng: cấp giám đốc, gồm đúng 20.000.000.
- Dữ liệu số tiền không hợp lệ hoặc thiếu chứng từ không đi vào phần lựa chọn cấp của story này.

“Cấp” là vai trò nghiệp vụ. Giao cho người cụ thể còn cần nguồn người giữ vai trò, phạm vi bộ phận/hiệu lực và hành vi khi không xác định được. Những nội dung đó phải được làm rõ, không dùng tên giám đốc mặc định cho mọi trường hợp chưa có kết quả.

### US-04 — Theo dõi đúng chờ và sai cấp

> Là chủ quy trình, tôi muốn xem dữ liệu chờ và giao sai cấp theo định nghĩa thống nhất, để chọn nơi cần khảo sát hoặc cải tiến bằng bằng chứng.

Cần phối hợp người dùng chỉ số và người hiểu dữ liệu. Một màn hình có hai con số chưa chứng minh nhu cầu đã được đáp ứng nếu không biết mẫu số, phạm vi và dữ liệu đang thiếu.

Định nghĩa làm việc của bài:

- **Thời gian chờ lượt giao đầu tiên:** thời điểm người được giao bắt đầu xử lý trừ thời điểm giao lượt đó, theo thời gian trôi qua. Lượt chưa bắt đầu phải báo riêng tuổi chờ tại thời điểm quan sát.
- **Tỷ lệ sai cấp khi giao lần đầu:** số phiếu hợp lệ, đủ chứng từ có cấp giao đầu tiên khác cấp chuẩn, chia tổng số phiếu hợp lệ, đủ chứng từ đã giao lần đầu trong cùng tập đo, nhân 100%.

Phiếu sai số tiền hoặc thiếu chứng từ chưa giao không thuộc mẫu số sai cấp. Mẫu số bằng 0 thì báo chưa có dữ liệu để tính. Mỗi phiếu tính một lần, không đếm giao lại hoặc bản ghi trùng như phiếu mới.

Story cần nguồn mã phiếu, dữ kiện xác định cấp chuẩn, cấp giao đầu và mốc thời gian. SQL có thể kiểm tra mẫu sau khi xác nhận nghĩa/nguồn. Nếu thiếu mốc bắt đầu xử lý, chưa tính được chờ theo định nghĩa; không điền 0 hoặc đổi mốc rồi giữ cùng tên.

## 7. Viết tiêu chí nghiệm thu cùng story

Có thể dùng bảng ví dụ hoặc cấu trúc điều kiện–sự kiện–kết quả. Ví dụ:

```text
Cho trước: phiếu có số tiền 20.000.000 đồng và đủ chứng từ
Khi: xác định cấp duyệt cho phiếu đã qua các kiểm tra tiên quyết
Thì: cấp duyệt là giám đốc
```

Và:

```text
Cho trước: phiếu có số tiền 25.000.000 đồng nhưng thiếu chứng từ
Khi: tiếp nhận và kiểm tra điều kiện
Thì: trả lại để bổ sung, chưa chọn cấp duyệt
```

Hai ca kiểm tra hai điều khác nhau: đúng ngưỡng và điều kiện chứng từ. Không chỉ kiểm tra các ca thuận lợi rồi kết luận story đã đầy đủ.

### Điều kiện chấp nhận khác công việc phải làm

“Đã viết mã”, “đã họp rà soát” hoặc “đã xây API” là trạng thái công việc. Tiêu chí nghiệm thu cần nêu kết quả hành vi hoặc dữ liệu. Một chức năng đúng còn có thể cần đáp ứng các điều kiện chất lượng chung; không chép mọi điều kiện chung vào từng story nếu có thể tham chiếu rõ.

### Không tự đặt chỉ tiêu để câu trông đo được

“Giảm chờ 30%” hoặc “phản hồi trong một giây” chỉ dùng như cam kết khi có căn cứ và người xác nhận. Trong bài, chưa có mức mục tiêu. Có thể ghi câu hỏi về điều kiện đo và mức chấp nhận để làm rõ trước khi chốt.

## 8. Tách story theo phần giá trị có thể kiểm chứng

Một story quá rộng thường chứa nhiều vai trò, quyết định hoặc kết quả độc lập. Một story quá nhỏ có thể chỉ là thao tác kỹ thuật không giúp nhìn giá trị.

Có thể cân nhắc các nguyên tắc:

- Mỗi story có giá trị và ranh giới hiểu được.
- Có thể trao đổi chi tiết trong giới hạn, không khóa mọi lựa chọn quá sớm.
- Đủ thông tin để nhóm đánh giá công sức và rủi ro ở mức cần thiết.
- Đủ nhỏ cho cách tổ chức thực hiện đã thống nhất.
- Có cách kiểm chứng riêng phù hợp.
- Phụ thuộc được nhìn thấy, không giả vờ mọi story độc lập tuyệt đối.

Đây là gợi ý rà soát, không phải điểm số tự động xác định chất lượng.

### Tách theo tình huống, giữ quy tắc toàn cục

Có thể tách khả năng kiểm tra dữ liệu, phản hồi hồ sơ, xác định cấp và cung cấp dữ liệu đo. Tuy nhiên, không được triển khai story chọn cấp như thể mọi phiếu đều đã đủ điều kiện nếu chưa có cơ chế giữ điều kiện tiên quyết.

Nếu tách story dưới ngưỡng và từ ngưỡng để thực hiện theo đợt, cần quyết định hành vi của nhóm chưa hỗ trợ và không đưa vào dùng như đã đáp ứng toàn bộ quy tắc. Việc chia công việc không tạo quyền giao sai hoặc bỏ hồ sơ chưa đủ.

### Tác vụ kỹ thuật không cần giả làm nhu cầu người dùng

“Là lập trình viên, tôi muốn tạo bảng X để lưu dữ liệu” có thể là công việc kỹ thuật cần thiết, nhưng câu đó chưa nêu giá trị người sử dụng. Có thể giữ tác vụ liên kết với story ghi nhận/đối soát và giải thích lý do kỹ thuật ở nơi phù hợp.

Nếu có nhu cầu thật của một vai trò vận hành kỹ thuật, có thể viết story cho vai trò đó. Không ép mọi tác vụ đều phải theo mẫu ba vế.

## 9. Thực hành: sửa story chưa làm rõ giá trị

### Đề bài

Dùng quy tắc phiếu chi ở phần 5. Nhóm có các mục:

| Mã | Story hoặc đề nghị thô |
|---|---|
| S1 | Là người dùng, tôi muốn nút gửi, để có thể gửi |
| S2 | Là quản trị viên, tôi muốn làm tròn tiền, để tất cả phiếu đi được |
| S3 | Là người đề nghị, tôi muốn phiếu gấp bỏ chứng từ, để tới giám đốc ngay |
| S4 | Là người tiếp nhận, tôi muốn dưới 20 triệu gửi trưởng bộ phận, còn lại gửi giám đốc, để đơn giản |
| S5 | Là giám đốc, tôi muốn mọi phiếu được tôi duyệt, để không sai cấp |
| S6 | Là chủ quy trình, tôi muốn báo cáo nhanh và đẹp, để hiệu quả hơn |
| S7 | Là lập trình viên, tôi muốn tạo bảng dữ liệu, để lưu |
| S8 | Là người đề nghị bị trả lại, tôi muốn biết mục cần bổ sung, để sửa đúng hồ sơ; danh mục chưa có người xác nhận |

Chưa có dữ liệu nền, mức thời gian mục tiêu hoặc quyết định phân quyền khác với quy tắc đã cho. Các vai trò và phát biểu thô là dữ liệu luyện tập, không phải yêu cầu đã được chấp nhận.

Hãy thực hiện:

1. Nêu vấn đề của S1–S8; phân biệt mơ hồ, vòng tròn giá trị, sai quy tắc, tác vụ kỹ thuật và phần chưa đủ thông tin.
2. Viết lại ba đến bốn story phục vụ các nhu cầu có căn cứ trong phạm vi tiếp nhận đến giao cấp và đo lường.
3. Với story xác định cấp, viết ít nhất bốn tiêu chí, gồm dữ liệu không hợp lệ, thiếu chứng từ, dưới và đúng ngưỡng.
4. Với S8, nêu cuộc trao đổi, phụ thuộc và bằng chứng cần có trước khi gọi phần chi tiết sẵn sàng thực hiện.
5. Đề xuất cách tách S6 mà không tự chọn một mức thời gian hoặc một kiểu biểu đồ.
6. Nêu việc có thể giữ thành tác vụ kỹ thuật và cách liên kết tới giá trị.

### Tự đối chiếu: nhận diện vấn đề

| Mục | Vấn đề |
|---|---|
| S1 | Vai trò rộng, khả năng bị khóa vào nút, giá trị lặp hành vi |
| S2 | Làm tròn ngầm biến tiền không nguyên thành hợp lệ; “tất cả đi được” không giữ điều kiện |
| S3 | Đề xuất bỏ chứng từ trái thứ tự; cần hiểu nhu cầu kịp thời mà không tạo ngoại lệ chưa được phép |
| S4 | “Còn lại” có thể gồm dữ liệu sai/thiếu hồ sơ; chưa giữ điều kiện và thứ tự |
| S5 | Giao mọi phiếu tới giám đốc vi phạm cấp trưởng bộ phận đối với phiếu đủ điều kiện dưới ngưỡng |
| S6 | Chưa rõ thông tin, quyết định, phẩm chất, điều kiện đo; giá trị quá chung |
| S7 | Tác vụ/cách làm kỹ thuật chưa thể hiện nhu cầu người dùng; có thể giữ trong kế hoạch thực hiện liên kết story |
| S8 | Có vai trò, khả năng và giá trị hợp lý; còn phụ thuộc danh mục và quyền xác nhận để đặc tả chi tiết |

Không phải story đúng mẫu thì đúng quy tắc. Không phải một mục có vấn đề thì phải bỏ toàn bộ: có thể giữ nhu cầu giảm thao tác hoặc biết bước tiếp, rồi làm rõ cách đáp ứng hợp lệ.

### Tự đối chiếu: story và tiêu chí

Có thể dùng US-01–US-04 làm một phương án viết lại, với trạng thái giả định/đề xuất được nêu rõ. Story xác định cấp cần tiêu chí:

- Số tiền không phải số nguyên dương: chưa chọn/giao cấp.
- Số tiền hợp lệ nhưng thiếu chứng từ, kể cả 25 triệu đồng: trả lại trước chọn cấp.
- Số tiền 19.999.999 đồng và đủ chứng từ: trưởng bộ phận.
- Số tiền 20.000.000 đồng và đủ chứng từ: giám đốc.

Có thể thêm số tiền trên ngưỡng đủ chứng từ và ca có phần thập phân. Phân biệt cấp chuẩn với người nhận cụ thể, giữ câu hỏi về nguồn vai trò nếu chưa có.

S8 cần làm rõ danh mục, ai kiểm tra, thông tin trả lại và cách người đề nghị làm tiếp. Bằng chứng có thể là nguồn danh mục được xác nhận, đi qua hồ sơ và thử cách hiểu phản hồi với người dùng liên quan. Một bản mẫu hiểu được chưa chứng minh hệ thống thật thực hiện đúng kiểm tra hồ sơ.

### Tự đối chiếu: báo cáo và tác vụ

S6 có thể tách nhu cầu xem dữ liệu chờ/sai cấp để chọn nơi khảo sát; khả năng báo số đếm, mẫu số và giới hạn; yêu cầu phẩm chất tương tác nếu có nhu cầu cụ thể. Cần xác định người dùng, công thức, dữ liệu, kỳ/mốc, câu hỏi quyết định và mức chấp nhận trước khi đặc tả đầy đủ.

Không tự cho “đẹp” nghĩa là dùng một biểu đồ cụ thể hoặc “nhanh” nghĩa là một giây. Có thể thử cách đọc thông tin và đo tác vụ phù hợp sau khi thống nhất tiêu chí.

S7 có thể giữ là tác vụ thực hiện để hỗ trợ lưu/tra cứu sự kiện của US-04 hoặc khả năng liên quan. Người thực hiện lựa chọn thiết kế theo ràng buộc và quyết định kỹ thuật phù hợp. Truy vết giúp thấy vì sao cần dữ liệu; không cần biến tên bảng thành giá trị giả cho người dùng cuối.

## 10. Kiểm tra story trước khi dùng để thực hiện

- Vai trò và tình huống có đủ cụ thể không?
- Khả năng có đáp ứng nhu cầu hay chỉ gọi tên một thành phần giao diện?
- Giá trị có giải thích kết quả trong công việc, tránh lặp “để dùng được” không?
- Nguồn, quy tắc, ràng buộc và phần đề xuất có trạng thái rõ không?
- Bối cảnh, dữ liệu, biên và hành vi bị chặn đã được làm rõ ở mức cần thiết chưa?
- Tiêu chí có kết quả quan sát/đối soát được và đúng thẩm quyền xác nhận không?
- Story có quá rộng, quá nhỏ hoặc che phụ thuộc với điều kiện tiên quyết không?
- Tác vụ kỹ thuật và mục tiêu phẩm chất có được quản lý phù hợp thay vì ép mọi thứ vào câu ba vế không?
- Câu hỏi mở có tác động và người theo dõi trước mốc cần biết không?

User story có ích khi giữ cuộc trao đổi tập trung vào giá trị và tạo đường đi tới chi tiết đủ dùng. Một bản ghi ngắn cùng quy tắc, ví dụ và bằng chứng rõ sẽ giúp nhóm thực hiện đúng nhu cầu, thay vì chỉ hoàn thành một câu theo mẫu.