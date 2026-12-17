# Phân loại nhu cầu, vấn đề, mong muốn và đề xuất giải pháp

Sau khảo sát, BA có thể nhận được những câu như “không biết phiếu đang ở đâu”, “tôi cần được thông báo rõ hơn” và “hãy gửi email tự động”. Các câu này liên quan nhưng không cùng loại. Một câu mô tả khó khăn, một câu nói về điều người dùng muốn đạt và một câu đề xuất cách đáp ứng. Nếu chép tất cả thành danh sách chức năng, nhóm có thể bỏ mất nhu cầu và không còn cơ sở so sánh những cách giải quyết khác.

Bài học thuộc chương **Tổng hợp phát hiện** của module **BUSINESS_ANALYSIS**. Phân loại giúp chuyển ghi nhận khảo sát thành thông tin có cấu trúc để mô hình hóa BPMN, phân tích Fit–Gap, diễn đạt quy tắc DMN, viết đặc tả và tiêu chí nghiệm thu. Kết quả còn cần nối với đối soát SQL, lựa chọn nhà cung cấp, trách nhiệm hệ thống và đánh giá giá trị sau thay đổi.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt vấn đề, nhu cầu, mong muốn và đề xuất giải pháp trong phát biểu khảo sát.
- Tách một câu có nhiều ý thành các mục có thể phân tích riêng.
- Giữ nguồn, bằng chứng và thẩm quyền tách khỏi nhãn phân loại.
- Tìm nhu cầu phía sau một mong muốn hoặc giải pháp mà không tự suy động cơ.
- Tổng hợp các mục liên quan thành chuỗi vấn đề–nhu cầu–phương án–bằng chứng.

## 2. Bốn loại nội dung trả lời bốn câu hỏi

Trong bài học, dùng các cách hiểu làm việc sau. Chúng giúp tổ chức ghi nhận, không phải nhãn để đánh giá người phát biểu có đúng hay không.

| Loại | Câu hỏi chính | Ví dụ | Điều cần làm tiếp |
|---|---|---|---|
| **Vấn đề** | Điều gì đang cản trở kết quả hoặc khác với điều cần đạt? | Người gửi không biết phiếu đang chờ ai nên phải hỏi lại. | Xác minh tình huống, phạm vi, ảnh hưởng và nguyên nhân. |
| **Nhu cầu** | Đối tượng cần đạt kết quả hoặc có năng lực gì? | Người gửi cần biết mình có phải thực hiện bước tiếp theo không. | Làm rõ đối tượng, hoàn cảnh và cách chứng minh được đáp ứng. |
| **Mong muốn** | Người phát biểu thích, kỳ vọng hoặc ưu tiên điều gì? | Người gửi muốn nhận thông báo qua email. | Tìm lý do, mức quan trọng, điều kiện và các lựa chọn có thể thay thế. |
| **Đề xuất giải pháp** | Có thể thay đổi bằng cách nào? | Tự gửi email khi phiếu bị trả lại. | Phân tích khả năng đáp ứng, giới hạn, tác động và quyết định cần có. |

“Mong muốn” không có nghĩa là không quan trọng hoặc có thể bỏ qua. Một mong muốn về email có thể phản ánh điều kiện công việc thật, chẳng hạn người dùng không mở ứng dụng thường xuyên. BA cần tìm hiểu thay vì tự xếp nó xuống cuối.

“Nhu cầu” cũng không tự có mức ưu tiên cao nhất. Có thể có nhiều nhu cầu hợp lý cạnh tranh nguồn lực; phải xem giá trị, rủi ro, phụ thuộc và quyền quyết định. Nhãn phân loại chưa phải quyết định đầu tư.

### 2.1. Mong muốn và đề xuất giải pháp có thể giao nhau

“Tôi muốn có email khi bị trả lại” vừa thể hiện lựa chọn kênh mong muốn, vừa nêu một cách đáp ứng. Có thể lưu nhãn chính là đề xuất giải pháp và nhãn phụ là mong muốn về kênh. Quan trọng hơn là ghi được nhu cầu phía sau và việc cần xác minh.

Không nên tranh luận nhãn đến mức làm chậm phân tích. Khi hai nhãn đều phù hợp, hãy viết rõ nội dung, quan hệ và câu hỏi tiếp theo. Cần tránh dùng một hệ phân loại cứng buộc mất thông tin.

### 2.2. Từ “cần” không tự làm một câu thành nhu cầu

- “Cần mua CRM” thường là một phương án hoặc quyết định giải pháp cần kiểm tra.
- “Cần nút màu xanh” có thể là sở thích hoặc một đề xuất về cách thể hiện.
- “Cần biết khách đã được liên hệ chưa” nói gần hơn đến thông tin phục vụ công việc.
- “Cần xử lý đúng cấp” vẫn phải làm rõ đối tượng, điều kiện và kết quả.

Phân loại dựa vào nội dung câu trả lời, không chỉ từ khóa mở đầu. Một câu không dùng chữ “cần” vẫn có thể thể hiện nhu cầu rõ, chẳng hạn “tôi phải biết phần thiếu trước khi bổ sung”.

## 3. Không ép mọi thông tin vào bốn loại

Ghi nhận khảo sát còn có quy tắc, dữ kiện, giả định, nguyên nhân giả thuyết, giới hạn, quyết định và câu hỏi. Chúng cần nhãn riêng hoặc trường bổ sung.

| Nội dung khác | Ví dụ | Vì sao không nên gộp? |
|---|---|---|
| Quy tắc | Số tiền phải là số nguyên dương. | Là điều kiện chi phối hành vi, không chỉ một sở thích của người nói. |
| Dữ kiện hoặc quan sát | Nhật ký mẫu có phiếu được chọn cấp trước khi đủ chứng từ. | Cần nguồn và đối chiếu; chưa tự giải thích nguyên nhân. |
| Giả thuyết nguyên nhân | Có lẽ phiếu chậm vì phải hỏi lại người giữ việc. | Chưa được coi là kết luận đã xác minh. |
| Giả định | Cho rằng mỗi lần gửi lại vẫn giữ mã phiếu. | Cần kiểm tra trước quyết định phụ thuộc. |
| Quyết định | Người đủ quyền chấp thuận một phương án và phạm vi cụ thể. | Có hiệu lực khác với đề xuất đang xem xét. |
| Câu hỏi mở | Ai xác nhận danh mục chứng từ đủ? | Là việc cần tìm thông tin hoặc quyết định. |

Một câu hỏi quan trọng khi tổng hợp là: “Tôi đang ghi điều đang xảy ra, điều phải tuân theo, điều người dùng cần hay điều họ đề nghị thay đổi?” Nếu chưa tách được, chưa nên đưa nguyên câu vào đặc tả như một yêu cầu đã chấp thuận.

## 4. Giữ ba chiều thông tin độc lập

Mỗi mục nên được xem ít nhất theo ba chiều:

1. **Loại nội dung:** vấn đề, nhu cầu, mong muốn, giải pháp hoặc loại bổ sung.
2. **Mức bằng chứng:** lời kể, quan sát, đã đối chiếu, giả định hoặc còn mâu thuẫn.
3. **Tình trạng quyết định:** chưa xem xét, đang phân tích, đã chấp thuận trong phạm vi hoặc có điều kiện.

Ví dụ, “thêm email tự động” vẫn là đề xuất giải pháp dù được nhiều người nhắc. Nếu một người đủ quyền đã chấp thuận phạm vi email, trạng thái quyết định thay đổi; loại nội dung vẫn nói về một phương án. Cần giữ nguồn quyết định và liên kết với nhu cầu.

Một vấn đề được xác nhận có thật chưa chứng minh giải pháp đầu tiên sẽ giải quyết nó. Một đề xuất chưa được duyệt vẫn có thể có giá trị để thử nghiệm. Tách ba chiều giúp tránh suy từ nhãn hoặc số người đồng ý sang mức chắc chắn không có.

## 5. Quy trình phân loại từ ghi chú đến nhóm phát hiện

### Bước 1: Giữ phát biểu gốc và nguồn

Ghi vai trò người cung cấp, phiên khảo sát, tình huống, thời điểm và giới hạn. Khi viết lại để rõ hơn, để phần chuẩn hóa tách với nội dung gốc. Không làm mất các từ “trong mẫu này”, “có thể” hoặc “chưa biết”.

### Bước 2: Tách các ý có thể kiểm tra riêng

Ví dụ: “Tôi không biết phiếu chờ ai nên muốn email và một màn hình mới.” Có thể tách:

- Vấn đề được kể: không biết trách nhiệm hiện tại của phiếu.
- Mong muốn: nhận thông tin qua email.
- Đề xuất giải pháp: màn hình theo dõi mới.
- Quan hệ nguyên nhân được người nói nêu: thiếu thông tin dẫn đến mong muốn hai cách hỗ trợ.

Không tự thêm “hệ thống hiện không có trạng thái”. Người dùng không biết trạng thái có thể do thông tin khó tìm, nhãn khó hiểu hoặc chưa được hướng dẫn; cần kiểm tra.

### Bước 3: Phân loại theo nội dung và ghi câu hỏi

Chọn nhãn chính để tổ chức, nhãn phụ khi cần. Viết câu hỏi tương ứng: vấn đề cần bằng chứng gì; nhu cầu được đáp ứng thế nào; mong muốn phục vụ điều gì; phương án có những điều kiện và đánh đổi nào?

### Bước 4: Nhóm các mục liên quan, giữ nguồn riêng

Các phát biểu “không biết chờ ai”, “phải hỏi hỗ trợ” và “khó hiểu trạng thái” có thể liên quan đến khả năng theo dõi. Nhóm để phân tích chung nhưng chưa gộp thành một nguyên nhân duy nhất. Mỗi mục có thể phản ánh bối cảnh, kênh hoặc trách nhiệm khác nhau.

Hai câu giống nhau không luôn là cùng nhu cầu; hai câu khác từ có thể cùng nói về một kết quả. Kiểm tra đối tượng, công việc, thời điểm và mục đích trước khi gộp. Khi gộp, giữ danh sách nguồn để biết những nhóm nào đã được phản ánh.

### Bước 5: Xác nhận cách diễn đạt và quan hệ

Đọc lại với người cung cấp ở phạm vi họ biết: “Tôi hiểu điều chị cần là biết có việc phải làm tiếp và làm ở đâu; email là một cách chị đề nghị. Tôi ghi như vậy có bỏ mất điều gì không?” Nếu kênh email là điều kiện công việc quan trọng, ghi rõ và tìm căn cứ phù hợp.

Sau đó xác nhận quy tắc, phạm vi và quyết định với đúng người có quyền. Người dùng xác nhận nhu cầu của mình chưa tự phê duyệt một giải pháp cho cả tổ chức.

### Bước 6: Chuyển thành việc phân tích tiếp

Nhóm vấn đề có thể dẫn đến phân tích nguyên nhân và BPMN; nhu cầu dẫn đến tiêu chí đánh giá; quy tắc dẫn đến DMN; phương án dẫn đến Fit–Gap hoặc thử nghiệm; dữ liệu thiếu dẫn đến kế hoạch đối soát hoặc ghi nhận bổ sung. Không phải mọi mục đều lập tức trở thành yêu cầu xây dựng.

## 6. Đào sâu nhu cầu phía sau mong muốn và giải pháp

Có thể dùng các câu hỏi trung tính:

- Khi nào anh/chị cần điều này và đang cố hoàn thành công việc gì?
- Có thể đi qua một ví dụ gần đây trong phạm vi được phép dùng không?
- Nếu có chức năng đề nghị, bước nào sẽ thay đổi và thay đổi như thế nào?
- Nếu dùng một cách khác vẫn đạt kết quả, điều gì phải giữ?
- Người nào nhận lợi ích, người nào thêm công việc hoặc chịu tác động?
- Dấu hiệu nào cho thấy nhu cầu đã được đáp ứng?

Không hỏi để buộc người dùng bỏ phương án của họ. Mục tiêu là hiểu đủ để đánh giá. Đôi khi phương án được nêu có căn cứ tốt; đôi khi nó che một nhu cầu khác hoặc mâu thuẫn với quy tắc đang có.

### Ví dụ làm rõ mong muốn nhận email

Người gửi muốn email vì thường làm việc ngoài ứng dụng. Nhu cầu có thể gồm biết kịp khi phiếu cần hành động và nhận được thông tin đủ rõ để tiếp tục. Những phương án có thể phân tích gồm email, thông báo ứng dụng, danh sách việc cần làm hoặc một cách phối hợp phù hợp khác.

Chưa được kết luận mọi người đều cần email từ một lời kể. Cần xem nhóm người, tình huống, khả năng tiếp cận và cách đo. Nếu tổ chức đã có quyết định giới hạn kênh, phải ghi nguồn và phạm vi; không tự coi sở thích của nhóm kỹ thuật là ràng buộc bắt buộc.

## 7. Tình huống chính: tổng hợp phát hiện phiếu chi

### 7.1. Quy tắc bắt buộc đã được giao

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Nếu hợp lệ nhưng thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Nếu hợp lệ và đủ chứng từ: **trưởng bộ phận** duyệt dưới 20.000.000 đồng; **giám đốc** duyệt từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Đây là quy tắc và yêu cầu đo của tình huống, không phải mong muốn có thể tự bỏ khi ưu tiên tốc độ. Tiêu chí chi tiết đủ chứng từ, thẩm quyền xác nhận và cơ chế ủy quyền chưa được cung cấp; nếu thuộc phạm vi, cần ghi câu hỏi để xác minh.

### 7.2. Một chuỗi phát hiện mẫu

| Mục | Nội dung chuẩn hóa | Loại và việc tiếp theo |
|---|---|---|
| F01 | Người gửi nói không biết còn thiếu tài liệu nào sau thông báo trả lại. | Vấn đề được kể; xem thông báo và giao dịch cụ thể. |
| N01 | Người gửi cần biết phần phải bổ sung để có thể hoàn thiện hồ sơ. | Nhu cầu dự thảo; xác nhận cách diễn đạt và điều kiện theo loại phiếu. |
| W01 | Người gửi muốn nhận hướng dẫn qua email. | Mong muốn về kênh; kiểm tra bối cảnh sử dụng. |
| S01 | Gửi email tự động nêu phần thiếu. | Đề xuất giải pháp; cần tiêu chí, nguồn thông tin, tác động và quyết định. |
| Q01 | Ai xác nhận phần thiếu và trạng thái đủ? | Câu hỏi về trách nhiệm và quyền. |
| R01 | Thiếu chứng từ phải trả lại trước khi chọn cấp. | Quy tắc bắt buộc; giữ đúng trong mọi phương án. |

F01 chưa chứng minh chức năng email là giải pháp tốt nhất. S01 cũng chưa đủ đầu vào nếu chưa biết người nào và dữ liệu nào xác định phần thiếu. Một thông báo tự động chung chung có thể vẫn chưa đáp ứng N01.

### 7.3. Phân loại một đề nghị trái quy tắc

“Phiếu 25 triệu đồng thiếu chứng từ cứ chuyển giám đốc cho nhanh” là đề xuất thay hành vi, có thể phản ánh mong muốn giảm chờ. BA cần tìm đoạn chờ và nhu cầu phía sau, nhưng chưa được áp dụng phương án vì trái thứ tự đã giao.

Kết quả hiện hành vẫn là trả lại bổ sung, chưa chọn cấp. Nếu xem xét thay chính sách trong bối cảnh thật, cần phân tích tác động và đúng thẩm quyền. Phân loại thành “mong muốn ưu tiên cao” không tự tạo quyền thay quy tắc.

## 8. Liên kết kết quả phân loại với đo lường

“Giảm chờ” là hướng kết quả nhưng chưa cho biết đo khoảng nào. “Có thêm báo cáo” là đầu ra; “biết chỗ gây chờ để chọn hành động” gần với nhu cầu sử dụng báo cáo hơn.

Có thể đề xuất:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Cần thống nhất giờ liên tục hay giờ làm việc, gửi lại, phiếu còn chờ, nguồn và dữ liệu thiếu. Phiếu không hợp lệ hoặc thiếu chứng từ vẫn được định tuyến là vi phạm tiếp nhận, theo dõi riêng. Nếu mẫu số bằng 0, không có tập để tính chứ không tự là sai cấp 0%.

Thiếu sự kiện bắt đầu xử lý là một khoảng trống dữ liệu, không phải bằng chứng hệ thống nhanh hoặc chậm. Thời điểm quyết định cuối không tự thay được bắt đầu xử lý. Chưa có đường cơ sở thì một con số “giảm 50%” chỉ là đề xuất cần căn cứ, không phải tiêu chí thành công đã được xác nhận.

## 9. Bài thực hành: phân loại một tập phát biểu hỗn hợp

### 9.1. Đề bài

Dùng quy tắc phiếu chi mục 7. Các ghi nhận sau là lời nói và dữ liệu giả lập để luyện tổng hợp. Chưa có thẩm quyền chấp thuận phương án nào ngoài những quy tắc đã được cung cấp.

| Mã | Phát biểu hoặc ghi nhận |
|---|---|
| A01 | Người gửi: “Thông báo chỉ nói hồ sơ thiếu nên tôi không biết phải nộp gì tiếp.” |
| A02 | Người gửi: “Tôi muốn email và một danh sách việc cần làm vì ít mở ứng dụng.” |
| A03 | Người kiểm tra: “Cần biết phiếu gửi lại gắn với lần yêu cầu bổ sung nào.” |
| A04 | Kỹ thuật: “Ta có thể tạo một trường mã lượt và màn hình lịch sử.” |
| A05 | Một người duyệt: “Bỏ bước chứng từ trước, như thế sẽ nhanh hơn.” |
| A06 | Quy tắc tình huống: “Số tiền phải là số nguyên dương; kiểm tra trước chứng từ.” |
| A07 | Người dùng: “Chắc hệ thống đã ghi đủ thời điểm để đo chờ.” |
| A08 | BA: “Có lẽ sai cấp là nguyên nhân của mọi khoảng chờ.” |
| A09 | Chủ đề cần làm rõ: “Ai xác nhận danh mục chứng từ theo từng loại phiếu?” |
| A10 | Người phụ trách kết quả: “Tôi cần biết thời gian nằm ở bổ sung hay chờ duyệt để chọn nơi cải thiện.” |
| A11 | Một người gửi khác: “Tôi muốn trạng thái dễ hiểu hơn; màn hình phải giống ứng dụng cũ.” |
| A12 | Bộ giả lập cho biết phiếu T03 có tiền nguyên dương, đủ chứng từ, 20 triệu đồng, được chọn trưởng bộ phận lần đầu. |

Bốn phiếu dùng đối chiếu quy tắc:

| Phiếu | Số tiền (đồng) | Chứng từ | Thông tin khác |
|---|---:|---|---|
| T01 | 0 | Đủ | Chưa có dữ liệu cấp thực tế. |
| T02 | 25.000.000 | Thiếu | Chưa có dữ liệu cấp thực tế. |
| T03 | 20.000.000 | Đủ | Trưởng bộ phận được chọn lần đầu theo A12. |
| T04 | 19.999.999 | Đủ | Chưa có dữ liệu cấp thực tế. |

Yêu cầu:

1. Tách A02 và A11 thành các ý riêng; phân loại A01–A12, dùng loại bổ sung khi cần.
2. Chọn hai giải pháp hoặc mong muốn và viết câu hỏi để tìm nhu cầu phía sau.
3. Lập hai chuỗi vấn đề–nhu cầu–phương án, chỉ rõ mắt xích nào mới là suy luận cần xác nhận.
4. Xác định kết quả đúng T01–T04; đánh giá A12, không suy tỷ lệ trên toàn bộ bốn phiếu khi thiếu dữ liệu thực tế.
5. Nêu bốn việc phân tích tiếp, với nguồn hoặc người cần tham gia.
6. Viết kết luận cho người nhận tổng hợp, phân biệt phần đã có căn cứ và phần chưa được chấp thuận.

### 9.2. Tự đối chiếu

| Mã | Phân loại phù hợp | Giới hạn hoặc việc tiếp theo |
|---|---|---|
| A01 | Vấn đề được người gửi kể. | Xem thông báo và tình huống; chưa suy mọi người đều gặp. |
| A02 | Hai đề xuất/kênh mong muốn: email, danh sách việc; kèm thông tin về việc ít mở ứng dụng. | Làm rõ cần biết gì, lúc nào và cách kiểm tra bối cảnh. |
| A03 | Nhu cầu về thông tin truy vết công việc. | Làm rõ ai dùng, thời điểm, đối tượng và ngoại lệ. |
| A04 | Đề xuất giải pháp về dữ liệu và giao diện. | Chưa được chọn; xem có đáp ứng A03 và chi phí/phụ thuộc nào. |
| A05 | Đề xuất thay hành vi trái quy tắc; có giả thuyết sẽ nhanh hơn. | Ghi mục đích, tìm nguồn chờ; chưa bỏ điều kiện bắt buộc. |
| A06 | Quy tắc. | Dùng làm căn cứ kiểm tra, không xếp như sở thích. |
| A07 | Giả định về dữ liệu. | Kỹ thuật/dữ liệu kiểm tra nghĩa và độ đầy đủ. |
| A08 | Giả thuyết nguyên nhân quá rộng. | Cần dữ liệu phân đoạn thời gian và phân tích nguyên nhân. |
| A09 | Câu hỏi mở về thẩm quyền và tiêu chí. | Tìm người sở hữu quy tắc và bằng chứng xác nhận. |
| A10 | Nhu cầu thông tin phục vụ quyết định. | Làm rõ định nghĩa khoảng thời gian, phạm vi và dữ liệu. |
| A11 | Mong muốn trạng thái dễ hiểu và đề xuất cách thể hiện giống ứng dụng cũ. | Xác minh khó khăn, nội dung cần hiểu; chưa tự coi mẫu cũ là ràng buộc. |
| A12 | Dữ kiện của bộ giả lập và một sai lệch so với quy tắc. | Trong ca T03 đã biết, đúng mốc 20 triệu phải chuyển giám đốc. |

Có thể chọn nhãn chính khác cho phần giao nhau của mong muốn và giải pháp nếu giải thích rõ. Cần giữ nội dung, nhu cầu và tình trạng quyết định; không loại một phát biểu chỉ vì không vừa bốn ô đầu tiên.

Câu hỏi đào sâu A02: “Khi ít mở ứng dụng, anh/chị cần biết điều gì để tiếp tục công việc; nhận chậm đến mức nào sẽ gây khó và có một ví dụ không?” Câu hỏi A11: “Những trạng thái nào hiện khó hiểu, ứng dụng cũ giúp nhận ra điều gì và nếu cách khác cũng làm rõ thì điều gì phải giữ?”

Hai chuỗi có thể là:

```text
A01: không biết phần cần bổ sung
   → Nhu cầu dự thảo: biết chính xác việc cần làm để hoàn thiện hồ sơ
   → Phương án: thông báo cụ thể, hướng dẫn trước gửi hoặc hỗ trợ thích hợp
   → Cần xác nhận nhu cầu, tiêu chí chứng từ và thử khả năng hiểu

A03: cần liên kết phiếu gửi lại với yêu cầu bổ sung
   → Nhu cầu truy vết được người kiểm tra nêu
   → A04: mã lượt và màn hình lịch sử là một phương án
   → Cần làm rõ quy tắc định danh, nguồn dữ liệu và thao tác thật
```

Chuỗi đầu chứa nhu cầu do BA diễn đạt lại, phải kiểm tra với người dùng. Chuỗi thứ hai chưa có một phát biểu vấn đề được chứng minh; cần tìm tình huống thiếu liên kết và ảnh hưởng nếu muốn kết luận hiện trạng gây tổn thất. Không bịa thêm vấn đề chỉ để điền đủ sơ đồ.

| Phiếu | Kết quả đúng theo quy tắc | Kết luận về hành vi thực tế |
|---|---|---|
| T01 | Số tiền không hợp lệ; chưa chọn cấp. | Chưa có đủ thông tin để đánh giá thực tế. |
| T02 | Trả lại bổ sung; chưa chọn cấp. | Chưa có đủ thông tin để đánh giá thực tế. |
| T03 | Chuyển giám đốc. | Sai cấp lần đầu trong dữ kiện giả lập đã cho. |
| T04 | Chuyển trưởng bộ phận. | Chưa có cấp thực tế để đánh giá. |

Không có dữ liệu đủ về mọi phiếu hợp lệ, đủ chứng từ được định tuyến, nên chưa tính được tỷ lệ sai cấp cho toàn bộ tập bốn phiếu theo định nghĩa mục 8. Cũng chưa có thời điểm để tính chờ. T03 giúp kiểm tra một sai lệch có căn cứ trong bộ bài, không chứng minh nguyên nhân của mọi chờ.

Bốn việc tiếp có thể là: xem thông báo cùng người gửi và người kiểm tra; xác minh chủ tiêu chí chứng từ; theo dõi một lượt gửi lại để làm rõ mã, dữ liệu và trách nhiệm; kiểm tra sự kiện thời gian/cấp lần đầu cùng kỹ thuật, dữ liệu và chủ chỉ số. Mỗi việc cần mốc trước quyết định phụ thuộc và kết quả đủ dùng.

Kết luận tham khảo: “Tập ghi nhận có nhu cầu về biết bước tiếp theo, truy vết bổ sung và phân biệt các khoảng thời gian phục vụ quyết định. Email, danh sách việc, mã lượt và màn hình lịch sử là những phương án cần đánh giá, chưa phải phạm vi đã chấp thuận. Quy tắc số tiền–chứng từ–chọn cấp giữ nguyên; T03 trong bộ giả lập có sai cấp đúng tại mốc. Các giả định dữ liệu, tiêu chí chứng từ và nguyên nhân chờ cần được kiểm chứng trước đặc tả đầy đủ hoặc cam kết kết quả.”

## 10. Áp dụng phân loại sang các bài thực hành khác

### Hoàn tiền và yêu cầu gửi trùng

Đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. “Nhận ba thông điệp” là dữ kiện trao đổi nếu có nguồn. “Có ba lần hoàn” chưa được suy ra khi chưa kiểm tra giao dịch. “Cần không ghi nhận thêm cho bản gửi lại” là nhu cầu/hành vi mong đợi cần diễn đạt quy tắc; một cơ chế lưu mã để xử lý trùng là phương án kỹ thuật cần làm rõ.

Nếu hai lần hoàn hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng. Không phân loại kết quả tính được này thành sở thích, cũng không tự gọi số tiền còn lại là lợi nhuận khi chưa có dữ liệu chi phí và căn cứ ghi nhận.

### Fit–Gap và lựa chọn nhà cung cấp

Bài Fit–Gap so sánh hai CRM. “Tôi cần CRM mới” phải được đào sâu thành công việc và kết quả cần hỗ trợ. Những yêu cầu về khả năng phục vụ nhu cầu là căn cứ so sánh; sở thích giao diện và tuyên bố tính năng vẫn cần bằng chứng phù hợp.

Bài lựa chọn nhà cung cấp có ba hồ sơ độc lập với Fit–Gap. Loại bên chưa chứng minh đủ điều kiện trước chấm điểm là quy tắc xét chọn bắt buộc. Một người muốn chấm điểm bên chưa đủ bằng chứng là đề nghị trái quy tắc, chưa tạo quyền áp dụng. Điểm cao ở tiêu chí khác không bù điều kiện bắt buộc còn thiếu.

### API giao hàng

Sự kiện có thể đến sai thứ tự, gửi trùng hoặc thất lạc; cần đối soát theo mã vận đơn và mã sự kiện. “Khách không biết hàng đang ở đâu” là vấn đề trải nghiệm được kể; “cần trạng thái đáng tin cậy” là nhu cầu; “lấy thông điệp nhận cuối làm trạng thái” là đề xuất quy tắc có thể sai khi thứ tự nhận khác thứ tự xảy ra.

Muốn kết luận thiếu sự kiện cần nguồn kỳ vọng và điều kiện chờ đã thống nhất. Cần phân loại riêng dữ kiện, giả định và trách nhiệm khôi phục. Không dùng một lỗi quan sát để kết luận toàn bộ API của đối tác không đáp ứng mọi nhu cầu.

## 11. Bộ đầu ra tổng hợp đủ để tiếp tục

Một bảng tổng hợp nên giữ mã, nguồn, phát biểu gốc, nội dung chuẩn hóa, loại chính/phụ, bằng chứng, quan hệ với nhu cầu/quy tắc, tình trạng quyết định và việc tiếp theo. Có thể thêm nhóm chủ đề để điều phối khảo sát, nhưng không để việc nhóm làm mất phạm vi khác nhau.

Trước khi bàn giao, kiểm tra: có đề xuất nào bị viết như đã chấp thuận; có giả thuyết nào thành nguyên nhân chắc chắn; có quy tắc nào bị hạ thành sở thích; có nhu cầu nào bị thay bằng tên công cụ; và có kết luận nào rộng hơn bằng chứng không? Trong hồ sơ năng lực BA, một ví dụ phân loại có truy vết và được điều chỉnh sau xác nhận sẽ thể hiện cách bạn chuyển lời kể thành phân tích có căn cứ.