# Xác định nguồn, chủ sở hữu và lý do của từng yêu cầu

Một yêu cầu viết rõ vẫn có thể khó sử dụng nếu không biết nó bắt nguồn từ đâu, ai được giải thích hoặc quyết định và vì sao phải thực hiện. Khi nguồn không rõ, nhóm dễ giữ lại chức năng không phục vụ nhu cầu; khi quyền sở hữu mơ hồ, câu hỏi bị chuyển qua nhiều người; khi lý do bị mất, thay đổi nhỏ có thể vô tình phá mục đích ban đầu.

Bài học thuộc chương **Phân loại yêu cầu** của module **BUSINESS_ANALYSIS**. Việc ghi nguồn, chủ sở hữu và lý do giúp yêu cầu nối được với khảo sát, BPMN, DMN, Fit–Gap, đặc tả và nghiệm thu. Các liên kết này còn cần khi đối soát SQL, đánh giá nhà cung cấp, phân định trách nhiệm API và đánh giá giá trị sau thay đổi.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt nơi yêu cầu được đề nghị với bằng chứng hoặc quy tắc làm căn cứ.
- Xác định chủ sở hữu nội dung, đầu mối làm rõ, người thực hiện và người có quyền phê duyệt.
- Viết lý do gắn với nhu cầu, kết quả hoặc rủi ro có căn cứ.
- Ghi một yêu cầu suy ra từ nhiều nguồn mà không trình bày như lời nguyên văn.
- Xử lý yêu cầu thiếu nguồn, thiếu chủ sở hữu, có nguồn mâu thuẫn hoặc mất lý do.

## 2. Ba câu hỏi cần trả lời cho mỗi yêu cầu

| Câu hỏi | Nội dung cần có | Câu trả lời còn yếu |
|---|---|---|
| **Từ đâu?** | Người, tài liệu, phiên khảo sát, dữ liệu, quy tắc hoặc nhu cầu đã dẫn đến yêu cầu; phiên bản và phạm vi. | “Nghiệp vụ yêu cầu”, “theo cuộc họp”, “hệ thống cũ có”. |
| **Ai chịu trách nhiệm?** | Ai sở hữu ý nghĩa, ai giải đáp, ai quyết định và giới hạn quyền. | “BA phụ trách”, “phòng tài chính duyệt” mà chưa có đầu mối hay phạm vi. |
| **Vì sao?** | Nhu cầu hoặc kết quả yêu cầu phục vụ, cùng cơ chế tác động dự kiến và giới hạn. | “Để thuận tiện”, “để chuyên nghiệp”, “vì người dùng muốn”. |

Không phải mỗi yêu cầu đều cần một hồ sơ dài. Một thay đổi nhỏ có thể dùng vài trường và liên kết. Tuy nhiên, người đọc phải lần được từ câu yêu cầu đến căn cứ, đúng người và mục đích mà không chỉ dựa vào trí nhớ của người soạn.

### 2.1. Ghi nguồn không đồng nghĩa đã được chấp thuận

Một ý kiến trong phỏng vấn có nguồn rõ vẫn có thể là đề xuất. Một yêu cầu do BA suy ra có thể hợp lý nhưng cần được xác nhận. Nhiều người cùng yêu cầu một chức năng chưa tự tạo quyền sửa chính sách.

Vì vậy, cần tách ít nhất ba thuộc tính: nguồn và bằng chứng; mức ưu tiên hoặc giá trị; tình trạng quyết định. Không dùng trường “nguồn: giám đốc” thay cho bản ghi cho biết người đó quyết định nội dung nào trong phạm vi quyền nào.

## 3. Phân tích nguồn: nơi phát sinh, căn cứ và cách suy ra

### 3.1. Các loại nguồn thường gặp

| Nguồn | Có thể đóng góp | Giới hạn cần kiểm tra |
|---|---|---|
| Phỏng vấn, quan sát | Nhu cầu, thao tác, ngoại lệ và khó khăn của người dùng. | Phạm vi trải nghiệm, mức đại diện và quyền xác nhận. |
| Chính sách hoặc quy tắc | Điều kiện nghiệp vụ phải tuân theo. | Chủ sở hữu, hiệu lực, phiên bản và phạm vi áp dụng. |
| Dữ liệu, nhật ký | Hành vi được ghi, sai lệch hoặc khả năng quan sát. | Nghĩa trường, độ đầy đủ, khóa, mẫu và thời điểm. |
| Thử nghiệm, prototype | Cách hiểu, điểm mắc và tác vụ trong điều kiện thử. | Phạm vi mẫu và giới hạn so với sản phẩm thật. |
| Hợp đồng thông tin/tích hợp | Nghĩa dữ liệu, hành vi và trách nhiệm đã được thống nhất. | Phiên bản, bên xác nhận và điều kiện sử dụng. |
| Mục tiêu hoặc nhu cầu cấp trên | Lý do thay đổi và kết quả cần hỗ trợ. | Đã được chấp nhận chưa, có cách đo và phạm vi nào? |
| Yêu cầu khác | Phụ thuộc hoặc yêu cầu được suy ra để đáp ứng một nhu cầu. | Quan hệ có hợp lý, đã giữ giới hạn và có cần xác nhận riêng không? |

Chỉ ghi đường dẫn đến cả một tài liệu dài sẽ khó dùng. Nên có mã mục, đoạn hoặc nội dung cụ thể đủ để biết căn cứ nào hỗ trợ yêu cầu, kèm phiên bản đang áp dụng.

### 3.2. Nguồn đề nghị khác căn cứ đúng của yêu cầu

Ví dụ, người gửi đề nghị “thêm email nhắc bổ sung”. Đó là nguồn phát sinh phương án. Căn cứ của nhu cầu có thể gồm quan sát họ không biết có việc cần làm và bối cảnh ít mở ứng dụng. Căn cứ nội dung email còn cần quy tắc về phần thiếu và trách nhiệm xác nhận.

Nếu chỉ ghi “theo phỏng vấn người gửi” cho mọi trường, nhóm chưa biết điều gì đã được quan sát, điều gì là sở thích và điều gì phải do chủ quy tắc xác nhận. Có thể giữ các liên kết riêng:

```text
Phát hiện về việc không biết cần làm tiếp
                  ↓
Nhu cầu được biết khi cần hành động và cần làm gì
                  ↓
Phương án email / danh sách việc / hỗ trợ khác
                  ↓
Yêu cầu cụ thể được xem xét và quyết định
```

Đường nối này cho phép đổi phương án nếu có bằng chứng tốt hơn mà vẫn giữ mục đích ban đầu.

### 3.3. Yêu cầu được suy ra cần ghi phép suy luận

Không phải yêu cầu nào cũng được người dùng nói sẵn. Từ quy tắc ngưỡng, BA có thể suy ra cần phân biệt đúng tại 20 triệu đồng. Từ nhu cầu đối soát sự kiện gửi trùng, nhóm có thể suy ra phải giữ mã nhận diện liên quan.

Ghi rõ nguồn, quan hệ và bước suy ra: “Dẫn xuất từ quy tắc R-03, nhằm phân biệt trường hợp đúng mốc; chưa phải trích dẫn.” Nếu suy ra một giải pháp kỹ thuật cụ thể, cần phân biệt đó là phương án được đề xuất hay điều bắt buộc. Không biến lựa chọn của người phân tích thành yêu cầu nghiệp vụ bằng cách ghi “theo quy tắc”.

## 4. Xác định chủ sở hữu theo nội dung và quyền

“Chủ sở hữu yêu cầu” phải được nhóm thống nhất nghĩa. Trong bài, thuật ngữ này chỉ vai trò chịu trách nhiệm về ý nghĩa nghiệp vụ và phối hợp xử lý câu hỏi hoặc thay đổi liên quan. Quyền phê duyệt, ưu tiên và triển khai được ghi riêng nếu khác người.

| Trách nhiệm | Câu hỏi | Ví dụ |
|---|---|---|
| Chủ sở hữu nội dung | Ai chịu trách nhiệm duy trì nghĩa, tính phù hợp và phối hợp làm rõ? | Chủ quy trình hoặc chủ thông tin trong phạm vi được giao. |
| Đầu mối phân tích | Ai tổ chức lấy bằng chứng, ghi nhận và cập nhật liên kết? | BA hoặc thành viên được phân công. |
| Chuyên gia cung cấp | Ai giải thích thao tác, ngoại lệ hoặc dữ liệu? | Người kiểm tra chứng từ, người dùng, kỹ thuật, vận hành. |
| Người có quyền quyết định | Ai chấp thuận yêu cầu hoặc thay đổi trong phạm vi nào? | Người được giao quyền nghiệp vụ, ưu tiên hoặc nghiệm thu tương ứng. |
| Người thực hiện giải pháp | Ai thiết kế, xây dựng hoặc cấu hình? | Nhóm kỹ thuật, vận hành hoặc nhà cung cấp. |
| Người kiểm chứng | Ai tạo hoặc xem xét bằng chứng đáp ứng? | Kiểm thử, nghiệp vụ, dữ liệu theo loại kết quả. |

Một người có thể giữ nhiều trách nhiệm, nhưng không suy quyền từ sự kiêm nhiệm. BA soạn yêu cầu chưa mặc nhiên sở hữu chính sách. Kỹ thuật làm được chưa tự chấp thuận mục tiêu. Người dùng cung cấp ví dụ chưa tự ban hành quy tắc cho toàn tổ chức.

### 4.1. Không gán một chủ duy nhất cho mọi loại quyết định

Một yêu cầu chỉ số cần người xác nhận ý nghĩa nghiệp vụ, người xác nhận nguồn sự kiện và người quyết định chi phí bổ sung dữ liệu nếu có. Có thể có một đầu mối điều phối, nhưng phải ghi đúng quyền của từng bên.

Nếu một yêu cầu chứa nhiều trách nhiệm không thể tách rõ, xem lại cách phân rã. “Làm báo cáo đầy đủ, bảo đảm nguồn và phê duyệt mục tiêu” có thể phải tách thành yêu cầu thông tin, dữ liệu ghi nhận và các quyết định liên quan.

### 4.2. Khi chưa biết người đủ quyền

Ghi “chưa xác định” cùng người theo dõi, nội dung cần xác minh và mốc trước quyết định. Có thể tiếp tục phân tích phần độc lập, nhưng không tự coi yêu cầu đã được phê duyệt để xây phần còn phụ thuộc.

Nếu người sở hữu thay đổi, cập nhật vai trò/người thay thế và bàn giao câu hỏi, quyết định, phiên bản. Không đổi nguồn lịch sử của yêu cầu thành người mới; nguồn ban đầu và trách nhiệm hiện tại là hai thông tin khác nhau.

## 5. Viết lý do để hỗ trợ đánh đổi và thay đổi

Lý do trả lời “nếu đáp ứng yêu cầu này thì nhu cầu hoặc điều kiện nào được bảo vệ?”. Cần cụ thể nhưng không hứa kết quả vượt bằng chứng.

| Lý do còn yếu | Cách viết có ích hơn |
|---|---|
| Để thuận tiện. | Để người gửi nhận ra phiếu nào đang cần mình bổ sung và biết bước tiếp theo, giảm nhu cầu hỏi lại; mức tác động cần kiểm chứng. |
| Vì người dùng thích email. | Người gửi cần biết khi có việc cần làm trong bối cảnh ít mở ứng dụng; email là phương án đã được đề nghị, chưa phải lựa chọn duy nhất. |
| Để báo cáo tốt hơn. | Để chủ quy trình phân biệt chờ bổ sung và chờ duyệt khi chọn nơi cải thiện; cần nguồn sự kiện đủ nghĩa. |
| Vì hệ thống cũ có. | Chưa đủ lý do: cần xác định công việc hiện được chức năng đó hỗ trợ và hậu quả nếu bỏ. |
| Để tránh mọi lỗi. | Để không tạo thêm giao dịch cho bản gửi lại của cùng yêu cầu theo quy tắc định danh đã thống nhất. |

### 5.1. Tách lý do gốc và lợi ích ước tính

Quy tắc số tiền phải nguyên dương là căn cứ cho một yêu cầu kiểm tra. Lý do trong phạm vi có thể là ngăn phiếu không đáp ứng điều kiện tiếp nhận đi sang định tuyến. Chưa có dữ liệu cho phép tự thêm “tiết kiệm 30% công sức” vào hồ sơ đó.

Một lợi ích định lượng cần nguồn, cách tính, phạm vi và giả định riêng. Không làm yêu cầu trông có giá trị hơn bằng một con số không có đường cơ sở. Nếu kết quả là giả thuyết, ghi rõ cách kiểm chứng sau thay đổi.

### 5.2. Lý do không thay thế điều kiện chấp nhận

“Để giảm sai cấp” giải thích mục đích, chưa nói hệ thống phải làm gì ở mốc 20 triệu hoặc khi thiếu chứng từ. Yêu cầu phải có hành vi và điều kiện rõ; tiêu chí chấp nhận chỉ ra bằng chứng. Ba phần liên kết nhau nhưng không thể dùng một câu cho cả ba.

## 6. Hồ sơ yêu cầu gọn, có thể truy lại

Một mẫu thực hành:

```text
Mã, loại và phiên bản:
Nội dung yêu cầu cùng điều kiện áp dụng:
Nguồn phát sinh: mã nguồn, mục, thời điểm và phạm vi
Căn cứ: quy tắc, dữ kiện, nhu cầu hoặc yêu cầu liên quan
Cách hình thành: nêu trực tiếp / chuẩn hóa / dẫn xuất, cùng diễn giải nếu cần
Lý do và kết quả được hỗ trợ:
Chủ sở hữu nội dung và phạm vi trách nhiệm:
Đầu mối làm rõ, chuyên gia cần tham vấn:
Người có quyền quyết định và căn cứ quyền:
Trạng thái quyết định, điều kiện và hiệu lực:
Bằng chứng/tiêu chí chấp nhận:
Giả định, câu hỏi, liên kết và việc cần xử lý:
```

Không cần lặp nguyên văn nhiều trang nguồn. Dùng mã liên kết và phần mô tả đủ nghĩa; lưu nguồn chi tiết ở nơi đã thống nhất. Nếu nguồn là dữ liệu giả lập, ghi rõ để không biến bài thử thành bằng chứng hiện trạng thật.

### 6.1. Kiểm tra một liên kết nguồn có đủ nghĩa không

Người đọc cần tìm được mục liên quan, hiểu nó hỗ trợ nội dung nào và biết phần suy ra có vượt nguồn không. “Theo biên bản KS-01” có thể chưa đủ nếu KS-01 chứa cả quan sát, đề xuất và phản đối. Nên ghi “KS-01, mục F03 – nhu cầu truy vết bổ sung; chưa quyết định kênh”.

Một nguồn bị thay phiên bản không tự làm mọi yêu cầu hết hiệu lực. Cần đánh giá nội dung thay đổi, thời điểm áp dụng và các yêu cầu bị ảnh hưởng. Ngược lại, một chữ ký trên bản cũ không tự phủ lên hành vi mới đã sửa.

## 7. Ví dụ đầy đủ: yêu cầu trả lại trước khi chọn cấp

### 7.1. Quy tắc giả lập bắt buộc

1. **Trước tiên kiểm tra số tiền là số nguyên dương**, theo đơn vị đồng.
2. Hợp lệ nhưng thiếu chứng từ: **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Hợp lệ và đủ chứng từ: **trưởng bộ phận** dưới 20.000.000 đồng; **giám đốc** từ 20.000.000 đồng.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Tiêu chí đủ chứng từ, người được quyền xác nhận và cơ chế ủy quyền chưa được cung cấp. Đây là câu hỏi cần khảo sát nếu thuộc phạm vi, không được tự điền bằng người đang có mặt.

### 7.2. Hồ sơ R-DOC-01 dự thảo

| Trường | Nội dung |
|---|---|
| Nội dung | Sau khi kiểm tra số tiền nguyên dương, nếu chứng từ thiếu thì trả lại bổ sung; chưa chọn cấp hoặc tạo lượt vào hàng chờ duyệt. |
| Nguồn và căn cứ | Quy tắc giả lập mục 7.1, điều 1–2. “Chưa tạo lượt hàng chờ” là hệ quả cần làm rõ nhất quán với việc chưa chọn cấp, không phải một lời trích riêng. |
| Lý do | Giữ phiếu chưa đủ điều kiện ở bước bổ sung, tránh để hàng chờ duyệt chứa công việc chưa được phép định tuyến. |
| Chủ sở hữu | Vai trò sở hữu quy tắc tiếp nhận; người cụ thể và quyền cần xác minh trong bối cảnh áp dụng. |
| Đầu mối phân tích | BA tổng hợp, phối hợp người kiểm tra và kỹ thuật. |
| Quyết định | Đang đặc tả theo quy tắc được giao trong bài; chưa có thông tin cho phép gọi toàn bộ đặc tả thực tế đã phê duyệt. |
| Ca chấp nhận | Phiếu 25 triệu đồng hợp lệ nhưng thiếu chứng từ phải bị trả lại, chưa có cấp được chọn; kiểm tra trạng thái và dữ liệu liên quan. |
| Câu hỏi mở | Tiêu chí đủ, quyền đánh dấu, phản hồi phần thiếu và luồng gửi lại. |

Hồ sơ giữ riêng phần hành vi đã có căn cứ với phần chưa đủ đầu vào để tự động kiểm tra chứng từ. Tình trạng thiếu được cung cấp trong ca thử chưa chứng minh hệ thống có thể tự xác định nó cho hồ sơ thật.

### 7.3. Phân biệt chủ quy tắc với cấp duyệt giao dịch

Trưởng bộ phận và giám đốc có vai trò duyệt từng phiếu theo ngưỡng. Dữ kiện đó chưa xác định ai được ban hành danh mục chứng từ, sửa chính sách hoặc phê duyệt đặc tả. Không gán chủ sở hữu mọi yêu cầu cho giám đốc chỉ vì một nhóm phiếu đến cấp đó.

## 8. Nguồn và chủ sở hữu của yêu cầu đo lường

Hai chỉ số có thể đề xuất để các bên xác nhận:

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt

Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Nguồn mục tiêu đo chờ/sai cấp là dữ kiện bài; công thức chi tiết là định nghĩa đề xuất, cần chủ chỉ số xác nhận. Kỹ thuật/dữ liệu xác minh nguồn sự kiện và cách tính, không tự quyết nghĩa nghiệp vụ chỉ vì họ tạo báo cáo. BA duy trì liên kết và câu hỏi mở theo phân công.

Cần làm rõ giờ liên tục hay giờ làm việc, gửi lại, phiếu còn chờ và dữ liệu thiếu. Phiếu không hợp lệ hoặc thiếu chứng từ vẫn bị định tuyến là vi phạm tiếp nhận, theo dõi riêng. Mẫu số bằng 0 thì không có tập để tính, không tự là sai cấp 0%.

Nếu một bảng chỉ có cấp hiện tại và quyết định cuối, nó chưa là căn cứ đủ cho cấp lần đầu hoặc bắt đầu xử lý. Không dùng dữ liệu sẵn có để đổi nghĩa chỉ số âm thầm. Lý do của yêu cầu ghi sự kiện có thể là hỗ trợ phép đo đã được xác nhận, nhưng việc bổ sung cần phân tích tác động và đúng người quyết định.

## 9. Bài thực hành: sửa hồ sơ yêu cầu thiếu căn cứ

### 9.1. Các nguồn giả lập

Dùng quy tắc mục 7. Các nguồn dưới đây được tạo riêng cho bài; chưa phải bằng chứng vận hành thật.

| Mã | Nội dung và phạm vi |
|---|---|
| S-RULE | Toàn bộ quy tắc bắt buộc mục 7.1. |
| S-INT-01 | Mai, người gửi: ít mở ứng dụng sau khi gửi; đề nghị email để biết lúc cần bổ sung. Mai chỉ cung cấp trải nghiệm của mình, chưa có quyền phê duyệt phạm vi cho mọi người. |
| S-INT-02 | Hùng, người kiểm tra: người gửi tải tệp lên chưa chắc hồ sơ đủ; cần kiểm tra lại. Chưa xác minh Hùng có quyền ban hành tiêu chí. |
| S-OBS-01 | Trong một nhiệm vụ prototype, một người gửi không phân biệt được thông báo cần bổ sung với đang chờ duyệt. Chưa khảo sát toàn bộ người dùng. |
| S-DATA-01 | Mẫu ban đầu có mã phiếu, cấp hiện tại và thời điểm quyết định cuối; chưa xem nguồn lịch sử hoặc bắt đầu xử lý. |
| S-GOV-01 | Chủ quy trình được tổ chức giao xác nhận quy tắc hiện hành và yêu cầu trong phạm vi tiếp nhận–định tuyến. Chưa giao quyền thay chính sách hạn mức. Nhóm kỹ thuật quyết định phương án kỹ thuật trong phạm vi riêng. |

Bảng yêu cầu nháp:

| Mã | Nội dung ghi trong nháp | Nguồn/chủ/lý do đang được ghi |
|---|---|---|
| R01 | Kiểm tra số tiền nguyên dương trước khi kiểm tra chứng từ. | Nguồn: S-RULE; chủ: “BA”; lý do: “theo yêu cầu”. |
| R02 | Phiếu 25 triệu đồng thiếu chứng từ chuyển giám đốc trước để xử lý nhanh. | Nguồn: “người dùng muốn”; chủ: kỹ thuật; lý do: “giảm chờ chắc chắn”. |
| R03 | Mọi người phải nhận email cho tất cả thay đổi trạng thái. | Nguồn: S-INT-01; chủ: Mai; lý do: “nhu cầu của mọi người”. |
| R04 | Tải tệp xong tự đánh dấu chứng từ đầy đủ. | Nguồn: “để thao tác ít”; chủ: BA; lý do: “thuận tiện”. |
| R05 | Làm rõ trạng thái và hành động tiếp theo cho phiếu bị trả lại. | Nguồn: S-OBS-01; chủ: chưa xác định; lý do: “giúp người gửi biết cần làm gì”. |
| R06 | Tính chờ bằng thời điểm quyết định cuối trừ lúc gửi, ghi nhãn chờ duyệt. | Nguồn: S-DATA-01; chủ: người tạo báo cáo; lý do: “dữ liệu đang có”. |
| R07 | Phiếu đủ điều kiện từ 20 triệu đồng chuyển giám đốc. | Nguồn: S-RULE; chủ: giám đốc vì là người nhận phiếu; lý do: “đúng trách nhiệm theo ngưỡng”. |

Các ca để đối chiếu:

| Phiếu | Số tiền (đồng) | Chứng từ |
|---|---:|---|
| D01 | 0 | Đủ |
| D02 | 25.000.000 | Thiếu |
| D03 | 19.999.999 | Đủ |
| D04 | 20.000.000 | Đủ |

### 9.2. Yêu cầu thực hành

1. Với R01–R07, xác định nguồn có hỗ trợ đúng nội dung không và phần nào là suy rộng hoặc mâu thuẫn.
2. Sửa trường nguồn, chủ sở hữu, lý do và trạng thái theo dữ kiện; ghi điều chưa biết thay vì tự tạo tên.
3. Chọn R03 hoặc R05, nối phát hiện–nhu cầu–phương án–yêu cầu, chỉ rõ phần cần xác nhận.
4. Với R06, lập ít nhất ba câu hỏi về nghĩa đo, nguồn và quyền quyết định.
5. Xác định kết quả D01–D04 và những yêu cầu liên quan; không tính tỷ lệ sai cấp từ đầu vào chưa có cấp thực tế.
6. Nêu các nội dung vượt quyền trong S-GOV-01 và cách xử lý nếu có đề nghị thay đổi.

## 10. Tự đối chiếu

### 10.1. Kiểm tra nguồn và cách sửa

| Yêu cầu | Nhận định | Hướng sửa hồ sơ |
|---|---|---|
| R01 | Nội dung có nguồn trực tiếp; “BA” chưa đúng nếu được hiểu là chủ chính sách; lý do quá mơ hồ. | Liên kết điều số tiền trong S-RULE. Chủ nội dung là chủ quy trình theo phạm vi S-GOV-01; BA đầu mối phân tích. Lý do: ngăn đầu vào không đáp ứng điều kiện đi sang kiểm tra tiếp/định tuyến. |
| R02 | Trái quy tắc; không có bằng chứng về giảm chờ hoặc quyền thay đổi. | Không giữ như yêu cầu đã chấp thuận. Ghi đề nghị và nhu cầu phía sau để phân tích; D02 vẫn trả lại trước chọn cấp. Kỹ thuật không có quyền tự đổi nghiệp vụ. |
| R03 | S-INT-01 chỉ hỗ trợ một trải nghiệm và mong muốn kênh, không phải mọi người/tất cả trạng thái. | Ghi nguồn và phạm vi riêng; diễn đạt nhu cầu nhận biết lúc cần hành động. Email là phương án cần khảo sát, chưa phê duyệt. Chủ nội dung theo quy trình/thông tin; cần xác minh đầu mối, không tự gán Mai quyền toàn tổ chức. |
| R04 | Không có căn cứ; còn trái thông tin S-INT-02 nếu đồng nhất tải với đủ. | Ghi là đề xuất chưa chấp thuận; làm rõ tiêu chí, quyền và bước kiểm tra. Không tự tạo đủ điều kiện khi chưa có xác nhận phù hợp. |
| R05 | Là yêu cầu/định hướng dự thảo có căn cứ để tiếp tục phân tích, chưa chứng minh giải pháp cụ thể. | Giữ liên kết quan sát, giới hạn một nhiệm vụ; xác nhận nhu cầu và chủ nội dung theo S-GOV-01. Viết tiêu chí cụ thể sau làm rõ trạng thái, phần thiếu và quyền. |
| R06 | Dữ liệu được xem chưa đủ; công thức đang đo khoảng khác và còn thiếu nguồn lúc gửi trong S-DATA-01. | Giữ câu hỏi mở, không chốt phép tính. Chủ chỉ số xác nhận nghĩa, kỹ thuật/dữ liệu kiểm tra nguồn; người tạo báo cáo chưa tự đổi định nghĩa. |
| R07 | Nội dung ngưỡng có căn cứ, chủ quy tắc bị suy từ người nhận giao dịch. | Liên kết S-RULE và chủ quy trình theo S-GOV-01. Giám đốc cung cấp/xác nhận phần công việc thuộc phạm vi, không tự là chủ mọi yêu cầu. Giữ điều kiện hợp lệ, đủ chứng từ và đúng mốc. |

Ghi chủ quy trình theo S-GOV-01 không có nghĩa mọi yêu cầu đã được người đó chấp thuận. Phân công cho biết ai có quyền xử lý; cần bản ghi quyết định đối với phiên bản/nội dung cụ thể theo cơ chế đã thống nhất.

### 10.2. Một chuỗi nhu cầu từ R03

```text
Nguồn S-INT-01: Mai ít mở ứng dụng và muốn email khi cần bổ sung
                  ↓
Nhu cầu dự thảo: biết khi có việc phải làm và hiểu việc cần làm
                  ↓
Phương án: email, danh sách việc hoặc cách thông báo phù hợp khác
                  ↓
Yêu cầu cụ thể: chỉ hình thành đầy đủ sau xác nhận phạm vi, dữ liệu, kênh và quyền
```

Nhu cầu do BA diễn đạt lại cần kiểm tra với Mai và những bối cảnh liên quan. Không bỏ đặc điểm ít mở ứng dụng nếu nó ảnh hưởng khả năng tiếp cận. Cũng không suy mọi người ít mở ứng dụng hoặc đều muốn cùng mức thông báo.

### 10.3. Câu hỏi cho R06

- Chủ quy trình muốn biết thời gian bổ sung, chờ hay toàn trình để quyết định điều gì?
- Sự kiện nào thực sự biểu thị vào hàng chờ và bắt đầu xử lý; có nguồn lịch sử khác ngoài mẫu hiện tại không?
- Mã phiếu, lượt và lần định tuyến đầu được liên kết ra sao; phần dữ liệu thiếu có được báo riêng không?
- Ai xác nhận công thức, phạm vi thời gian và lựa chọn bổ sung dữ liệu nếu cần?

Đối với thời gian chờ, công thức mục 8 là đề xuất để xác nhận, chưa phải lời một người dùng đã nói. Khoảng gửi–quyết định có thể hữu ích với tên và mục đích khác khi đủ nguồn, nhưng chưa thay được chờ duyệt theo nghĩa đã đề xuất.

### 10.4. Các ca nghiệp vụ

| Phiếu | Kết quả đúng | Liên kết cần giữ |
|---|---|---|
| D01 | Không hợp lệ; chưa chọn cấp. | Quy tắc số tiền, R01 và ca kiểm chứng đầu vào. |
| D02 | Trả lại bổ sung; chưa chọn cấp. | Quy tắc chứng từ, xử lý đề nghị R02 và tiêu chí chưa tạo lượt duyệt. |
| D03 | Trưởng bộ phận. | Nhánh dưới 20 triệu, cần yêu cầu tương ứng bên cạnh R07. |
| D04 | Giám đốc. | R07, điều đủ điều kiện và ca đúng tại ngưỡng. |

Bảng không có cấp thực tế hoặc dấu thời gian nên chưa tính được tỷ lệ sai cấp hay chờ hiện trạng. Một tập ca đúng giúp kiểm chứng logic và truy vết; chưa chứng minh vận hành không có lỗi.

S-GOV-01 chưa trao quyền thay chính sách hạn mức hoặc mọi điều kiện nghiệp vụ ngoài phạm vi. Nếu phát sinh đề nghị, BA làm rõ lý do và tác động, tìm đúng thẩm quyền, giữ quy tắc có hiệu lực trong lúc chờ. Nhóm kỹ thuật quyết định cách thực hiện trong quyền của họ, chưa tự chuyển đề nghị R02 thành chính sách mới.

## 11. Nguồn và chủ sở hữu trong những tình huống khác

### Hoàn tiền

Đơn 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng. Nếu hai lần hợp lệ hoàn tất và bản trùng không tạo giao dịch mới, tổng hoàn 500.000 đồng, còn 400.000 đồng.

Nguồn yêu cầu cần làm rõ bản gửi lại, định danh và kết quả nghiệp vụ. Chủ quy tắc hoàn, chủ dữ liệu giao dịch và nhóm thực hiện cơ chế xử lý có trách nhiệm khác nhau. Ba lần nhận thông điệp chưa phải bằng chứng ba lần hoàn hợp lệ; cũng không thể dùng một log nhận để chứng minh đã ghi giao dịch. Cần lưu nguồn và cách dẫn xuất yêu cầu ngăn tác động trùng.

### Fit–Gap và lựa chọn nhà cung cấp

Bài Fit–Gap so hai CRM cần nguồn nhu cầu, người sở hữu công việc, bằng chứng đáp ứng và lý do từng tiêu chí. “Tính năng phổ biến” chưa đủ giải thích nó phục vụ nhu cầu nào.

Bài lựa chọn nhà cung cấp dùng ba hồ sơ độc lập với Fit–Gap. Loại bên chưa chứng minh đủ điều kiện trước chấm điểm là quy tắc bắt buộc. Cần ghi nguồn điều kiện, người kiểm tra bằng chứng, người đủ quyền xác nhận kết quả và người quyết định lựa chọn. Một lời hứa trong buổi trình diễn chưa tự thay hồ sơ đã được chứng minh; điểm cao không bù điều kiện bắt buộc thiếu.

### API giao hàng

Sự kiện có thể sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo mã vận đơn và mã sự kiện. Nguồn nhật ký giúp mô tả hành vi, hợp đồng thông tin và chủ nghiệp vụ giúp xác nhận nghĩa; người phát, người nhận, vận hành và điều phối không tự có cùng trách nhiệm.

Yêu cầu về khôi phục cần lý do, nguồn kỳ vọng, điều kiện chờ và chủ sở hữu phần xử lý. Chưa thấy một sự kiện tại thời điểm kiểm tra chưa đủ để kết luận thất lạc. “Bên đối tác yêu cầu” chưa đủ cho một quy tắc cập nhật trạng thái nếu không biết phiên bản, phạm vi và người chấp thuận hai bên.

## 12. Duy trì ba đường nối khi yêu cầu thay đổi

Khi có đề nghị sửa, BA cần lần lại nguồn, mục đích và người có quyền; xem thay đổi ảnh hưởng nhu cầu, quy trình, quy tắc, dữ liệu, tích hợp và bằng chứng nào. Nếu nguồn mới thay bản cũ, ghi ngày hiệu lực và những giao dịch áp dụng. Nếu mục đích không còn phù hợp, cần xem xét yêu cầu thay vì chỉ sửa cách viết.

Trước bàn giao, kiểm tra một người chưa dự khảo sát có tìm được căn cứ, đúng người để hỏi và lý do phải giữ hành vi không. Trong hồ sơ năng lực BA, có thể lưu một hồ sơ yêu cầu cùng ví dụ nguồn bị suy rộng đã được sửa. Sản phẩm này thể hiện khả năng giữ yêu cầu có căn cứ và giúp thay đổi diễn ra nhất quán, thay vì chỉ duy trì một danh sách câu “hệ thống phải”.