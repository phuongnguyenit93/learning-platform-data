# Chuyển phát hiện thị trường thành giả thuyết chiến lược có thể kiểm chứng

> **Trọng tâm bài học:** Chuyển phát hiện có nguồn và giới hạn thành một lựa chọn chiến lược, rồi xác định bằng chứng cần có trước khi tăng đầu tư. **Nguyên tắc cốt lõi:** Chốt hành vi, mẫu số, thời hạn, ngưỡng quyết định và chỉ số bảo vệ trước khi xem kết quả; một phép kiểm chứng có giá trị phải có khả năng khiến nhóm điều chỉnh hoặc dừng lựa chọn ban đầu.

## Mục tiêu học tập

- Phân biệt quan sát, diễn giải, giả định và lựa chọn chiến lược trong một ghi chép thị trường.
- Chuyển một giả định sống còn thành giả thuyết có phân khúc, hành vi, mẫu số, thời hạn và điều kiện bác bỏ.
- Chọn phép kiểm chứng phù hợp với quyết định đầu tư và nêu ít nhất một giới hạn của bằng chứng thu được.
- Tính mức thay đổi ở đúng đơn vị phân tích và xử lý dữ liệu thiếu mà không làm đẹp kết quả.
- Lập bảng quyết định đi tiếp, dừng, chưa đủ kết luận hoặc thử nghiệm không hợp lệ, kèm người chịu trách nhiệm và mốc xem xét.

Nghiên cứu thị trường chỉ tạo ra giá trị khi làm thay đổi một quyết định sản phẩm. Biết người dùng đang dùng bảng tính, thấy một đối thủ tăng giá hay nghe khách hàng phàn nàn chưa đủ để quyết định xây tính năng, chọn phân khúc hoặc định vị sản phẩm. Cần chỉ ra điều gì đã được quan sát, đang suy luận điều gì và sẽ kiểm tra suy luận đó bằng cách nào.

Trong quản trị sản phẩm, chuỗi chuyển hóa hữu ích là:

```mermaid
flowchart TD
    A["Phát hiện có nguồn và giới hạn"] --> B["Diễn giải và giải thích thay thế"]
    B --> C["Lựa chọn chiến lược dự kiến"]
    C --> D["Chọn giả định sống còn ít bằng chứng"]
    D --> E["Chốt giả thuyết, phép thử và ngưỡng"]
    E --> F["Thu dữ liệu và kiểm tra tính hợp lệ"]
    F --> G{"Đủ dữ liệu và đúng thiết kế?"}
    G -->|Không| H["Chưa kết luận hoặc thử nghiệm không hợp lệ"]
    H --> E
    G -->|Có| I{"Đạt ngưỡng và chỉ số bảo vệ?"}
    I -->|Có| J["Tăng cam kết từng bước"]
    I -->|Không| K["Dừng hoặc điều chỉnh lựa chọn"]
    K --> C
```

Bài học này tập trung vào đoạn nối giữa nghiên cứu thị trường và quyết định chiến lược. Mục tiêu không phải tạo thật nhiều giả thuyết, mà là tìm ra những điều chưa biết có thể làm thay đổi hướng đi của sản phẩm.

## 1. Phát hiện thị trường không tự động trở thành chiến lược

### 1.1. Phân biệt bốn lớp thông tin

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Quan sát | Đã thực sự nhìn hoặc ghi nhận được gì? | Trong 9 cuộc phỏng vấn, 6 người kể lại một lần đổi lịch học gây nhầm thông tin trong tháng vừa qua. |
| Diễn giải | Quan sát đó có thể có nghĩa gì? | Quy trình cập nhật lịch qua nhiều nơi có thể gây sai lệch giữa nhân viên và học viên. |
| Giả định | Điều gì chưa biết nhưng đang cần coi là đúng? | Chủ trung tâm xem sai lệch lịch là vấn đề đáng chi tiền để giải quyết. |
| Lựa chọn chiến lược | Sản phẩm sẽ ưu tiên ai, giá trị nào và cách tiếp cận nào? | Tập trung trung tâm nhỏ thường xuyên đổi lịch, thay vì xây hệ thống quản lý đào tạo tổng thể. |

Các số liệu trong ví dụ này và các phần sau đều là dữ liệu giả lập để học, không phải kết quả nghiên cứu một thị trường có thật.

Sai lầm thường gặp là bỏ qua hai lớp ở giữa: “6 người gặp nhầm lịch, vậy hãy xây ứng dụng lịch mới”. Quan sát chưa chứng minh rằng lỗi xảy ra thường xuyên, gây thiệt hại đủ lớn, người mua sẵn sàng đổi công cụ hay có cách tiếp cận khách hàng với chi phí hợp lý.

### 1.2. Chiến lược phải có lựa chọn và sự đánh đổi

Một câu như “cải thiện trải nghiệm và tăng doanh thu” chỉ nêu mong muốn. Lựa chọn chiến lược cần làm rõ:

- **Phục vụ ai:** phân khúc cụ thể, người sử dụng, người quyết định mua và hoàn cảnh có nhu cầu.
- **Giải quyết việc gì:** kết quả quan trọng với khách hàng, không chỉ một nhóm tính năng.
- **Thay thế hoặc bổ sung cách nào:** công cụ đối thủ, quy trình thủ công, dịch vụ thuê ngoài hoặc lựa chọn không làm gì.
- **Vì sao có thể được chọn:** lợi ích khác biệt đủ đáng kể so với chi phí chuyển đổi.
- **Không ưu tiên điều gì:** phân khúc, phạm vi sản phẩm hoặc kênh tiếp cận tạm thời chưa theo đuổi.
- **Điều kiện để tiếp tục đầu tư:** bằng chứng nào phải xuất hiện trước khi mở rộng.

Giả thuyết chiến lược kiểm tra tính hợp lý của các lựa chọn đó. Giả thuyết tính năng kiểm tra một giải pháp hẹp hơn. “Thêm nút gửi lại lịch làm tăng số lượt bấm” không trả lời được “trung tâm nhỏ có chọn và trả tiền cho cách quản lý đổi lịch này không”.

### 1.3. Khoảng trống tính năng không đồng nghĩa với cơ hội

Một đối thủ chưa có tính năng có thể vì khách hàng không cần, chi phí vận hành cao, quy định phức tạp hoặc nhu cầu đã được giải quyết bằng cách khác. Ngược lại, đối thủ đã có tính năng cũng không tự động làm cơ hội biến mất: trải nghiệm sử dụng, phân khúc phục vụ và chi phí chuyển đổi có thể khác nhau.

Vì vậy, phát hiện cạnh tranh nên được viết có giới hạn: “Chưa thấy quy trình xác nhận lịch thay đổi trong ba trang giới thiệu đã đọc tại thời điểm nghiên cứu”, không phải “Không đối thủ nào làm được việc này”. Từ đó hình thành giả thuyết về giá trị cần kiểm tra, thay vì tuyên bố lợi thế đã được chứng minh.

## 2. Chuẩn hóa phát hiện trước khi suy luận

### 2.1. Mỗi phát hiện cần có một thẻ bằng chứng

Một ghi chú có thể dùng cho quyết định cần chứa ít nhất:

| Trường | Nội dung nên ghi |
|---|---|
| Mã và ngày ghi nhận | Để truy vết và biết thông tin còn phù hợp hay không. |
| Nguồn, cách thu thập | Phỏng vấn, quan sát thao tác, nhật ký giao dịch, dữ liệu hành vi, tài liệu đối thủ hoặc khảo sát. |
| Đối tượng và bối cảnh | Ai, quy mô nào, khi nào, đang làm việc gì, thuộc phân khúc nào. |
| Quan sát gốc | Hành vi, sự kiện hoặc phát biểu cụ thể; không trộn kết luận vào đây. |
| Phạm vi mẫu | Số người hoặc đơn vị, cách tuyển và những nhóm không được đại diện. |
| Diễn giải ban đầu | Ý nghĩa có thể có đối với vấn đề và quyết định sản phẩm. |
| Giải thích thay thế | Những nguyên nhân khác cũng có thể tạo ra cùng quan sát. |
| Giới hạn | Dữ liệu tự kể, khoảng thời gian ngắn, nguồn bán hàng, cách đo không đồng nhất hoặc nguy cơ lệch mẫu. |

Ví dụ, “người dùng ghét phần mềm hiện tại” quá rộng. “Ba nhân viên được quan sát đều phải nhập lại một thay đổi lịch vào hai nơi trong buổi làm việc” cụ thể hơn, nhưng vẫn chưa chứng minh toàn bộ thị trường có cùng quy trình.

### 2.2. Đánh giá bằng chứng theo câu hỏi, không theo vẻ ấn tượng

Không có một loại bằng chứng mạnh nhất cho mọi vấn đề:

- Phỏng vấn sâu có thể giúp hiểu nguyên nhân và ngôn ngữ của khách hàng, nhưng không tự ước lượng được tỷ lệ nhu cầu trong thị trường.
- Dữ liệu hành vi cho thấy điều gì xảy ra trong hệ thống đang đo; nó có thể bỏ sót công việc ngoài hệ thống hoặc người đã từ bỏ trước khi đăng ký.
- Thanh toán thật mạnh hơn lời khen khi kiểm tra một đề nghị trả phí cụ thể, nhưng một lần thanh toán chưa chứng minh duy trì sử dụng hoặc lợi nhuận dài hạn.
- Bảng giá đối thủ cho biết giá niêm yết ở một thời điểm, không nhất thiết là giá thực thu, chi phí cung cấp hay mức khách hàng sẵn sàng trả cho sản phẩm của mình.

Ba bài viết dẫn lại cùng một khảo sát không phải ba nguồn độc lập. Nhiều cuộc phỏng vấn từ cùng một cộng đồng khách hàng thân quen cũng có thể lặp lại một thiên lệch tuyển mẫu.

### 2.3. Tìm sự mâu thuẫn có ích

Giả sử người quản lý nói sai lịch là vấn đề lớn, nhưng quan sát cho thấy nhân viên xử lý xong trong vài phút và không ai chịu trách nhiệm ngân sách cho việc này. Mâu thuẫn đó không phải “dữ liệu xấu” cần loại đi. Nó gợi ý phải tách:

1. Cảm giác khó chịu với tác động kinh tế hoặc vận hành.
2. Người trực tiếp gặp vấn đề với người có quyền mua.
3. Nhu cầu trong một sự cố đặc biệt với nhu cầu lặp lại.

Trước khi chuyển sang xây sản phẩm, hãy hỏi: nếu có một nhóm khách hàng không gặp vấn đề này, điều gì phân biệt họ? Câu trả lời thường giúp chọn phân khúc tốt hơn một điểm trung bình trên toàn bộ mẫu.

## 3. Viết giả thuyết chiến lược có thể bị bác bỏ

### 3.1. Cấu trúc một giả thuyết đủ dùng

Có thể bắt đầu bằng mẫu sau:

> Với **[phân khúc và hoàn cảnh]**, chúng tôi tin **[vấn đề hoặc nhu cầu]** khiến họ ưu tiên **[kết quả]**. Nếu cung cấp **[đề nghị giá trị, có đối chứng với cách hiện tại]** qua **[cách tiếp cận]**, họ sẽ thể hiện **[hành vi quan sát được]** trong **[thời gian]**. Chúng tôi sẽ tiếp tục khi **[ngưỡng đã chọn trước]**, với điều kiện **[chỉ số bảo vệ]** không bị vi phạm. Nếu **[kết quả bác bỏ]**, lựa chọn chiến lược cần thay đổi.

Đây là một khung để làm rõ suy nghĩ, không phải yêu cầu nhét mọi biến vào một câu dài. Thực tế nên có một giả thuyết chiến lược tổng và các giả thuyết thành phần, để mỗi thử nghiệm trả lời được một câu hỏi rõ ràng.

### 3.2. Ví dụ chuyển từ mơ hồ sang kiểm chứng được

**Mơ hồ:** “Thị trường đang số hóa nên các trung tâm nhỏ sẽ thích LịchGọn.”

**Cụ thể hơn:** “Các trung tâm kỹ năng có 1–3 cơ sở, đang dùng bảng tính và nhóm nhắn tin, có ít nhất 8 lần đổi lịch lớp mỗi tháng có thể coi việc xác nhận lịch mới là một nhu cầu đáng mua. Đề nghị giá trị cần kiểm tra là hoàn tất thay đổi và theo dõi xác nhận ở một quy trình, không phải cung cấp thêm một cuốn lịch.”

**Một giả thuyết thành phần:** “Trong một đợt chào bán chuẩn hóa cho 12 trung tâm đủ tiêu chí mới, ít nhất 4 trung tâm thanh toán gói thử 499.000 đồng/trung tâm/tháng trong 21 ngày kể từ khi nhận đề nghị; không giảm giá hoặc xây riêng để đạt ngưỡng.”

Giả thuyết thành phần cuối có phân khúc, mẫu số, giá, hành vi, thời hạn và điều kiện. Ngưỡng 4/12 là cổng quyết định nội bộ cho ví dụ, không phải chuẩn chung cho thị trường và không đủ để kết luận tỷ lệ mua của cả phân khúc.

### 3.3. Tách các mắt xích để biết vì sao giả thuyết thất bại

| Nhóm giả thuyết | Điều cần đúng | Bằng chứng phù hợp ban đầu |
|---|---|---|
| Vấn đề | Một nhóm cụ thể gặp vấn đề đủ thường xuyên và có hệ quả đáng kể. | Sự kiện gần đây, quan sát quy trình, nhật ký vận hành. |
| Giá trị khác biệt | Kết quả đề xuất tốt hơn cách thay thế ở một điểm khách hàng coi trọng. | So sánh công việc thực tế với quy trình hiện tại; ghi cả điểm mất đi. |
| Chuyển đổi và sử dụng | Lợi ích vượt công sức thiết lập, học dùng và phối hợp nhiều người. | Hành vi bắt đầu, hoàn tất tác vụ và quay lại khi có nhu cầu. |
| Khả năng mua | Người có ngân sách chấp nhận đề nghị và điều kiện cụ thể. | Thanh toán, hợp đồng hoặc bước cam kết mua phù hợp chu kỳ bán hàng. |
| Tiếp cận | Có thể tìm và thu hút đúng nhóm bằng một kênh khả thi. | Phễu tiếp cận theo kênh, chi phí và chất lượng khách hàng. |
| Cung cấp bền vững | Có thể cung cấp lời hứa với chất lượng và chi phí chấp nhận được. | Thời gian hỗ trợ, chi phí vận hành, lỗi và yêu cầu ngoại lệ. |

Một thử nghiệm sử dụng tốt nhưng không có thanh toán không cho phép kết luận rằng định vị trả phí đã thành công. Một kênh không tạo được khách hàng cũng chưa bác bỏ nhu cầu nếu nhóm đã tiếp cận không đúng phân khúc.

## 4. Chọn giả định cần kiểm tra trước

### 4.1. Bắt đầu từ quyết định lớn kế tiếp

Đặt câu hỏi: “Chúng ta sắp cam kết điều gì mà khó thu hồi?” Có thể là tuyển đội bán hàng, xây một nền tảng tích hợp, mua dữ liệu thị trường hoặc bỏ qua một phân khúc khác trong cả quý.

Sau đó liệt kê các điều phải đúng để cam kết đó có ích. Không ưu tiên chỉ vì một giả thuyết dễ đo hoặc một thử nghiệm có thể hoàn thành nhanh.

Hai tiêu chí chính là:

- **Mức ảnh hưởng nếu sai:** sai giả định này có làm lựa chọn chiến lược mất ý nghĩa không?
- **Mức chưa chắc chắn:** đã có bằng chứng trực tiếp phù hợp hay chủ yếu đang suy đoán?

Chi phí, thời gian và mức độ đảo ngược của thử nghiệm giúp chọn cách kiểm tra, nhưng không thay thế hai tiêu chí trên.

### 4.2. Lập bản đồ giả định

| Giả định của LịchGọn | Ảnh hưởng nếu sai | Bằng chứng đang có | Hành động |
|---|---|---|---|
| Sai lệch khi đổi lịch tạo vấn đề lặp lại trong phân khúc mục tiêu. | Cao: không còn cơ sở cho nhu cầu. | Phỏng vấn tự kể, ít nhật ký. | Kiểm tra trước khi xây luồng đầy đủ. |
| Chủ trung tâm có ngân sách và ưu tiên mua. | Cao: khó hình thành mô hình trả phí. | Chưa nói chuyện đầy đủ với người mua. | Tìm hiểu quyết định mua sớm; thử đề nghị thương mại khi giá trị đủ rõ. |
| Học viên sẽ cài thêm ứng dụng. | Cao nếu thiết kế phụ thuộc vào điều này. | Chưa có bằng chứng. | Thử cách không cần cài ứng dụng; không mặc định đây là điều kiện bắt buộc. |
| Màu sắc giao diện ảnh hưởng mạnh đến lựa chọn nhà cung cấp. | Thấp ở giai đoạn này. | Ý kiến rời rạc. | Chưa ưu tiên thử nghiệm chiến lược. |

Bản đồ cũng có thể làm lộ một lựa chọn thiết kế không cần thiết. Nếu yêu cầu cài ứng dụng làm tăng rủi ro, hãy cân nhắc loại bỏ yêu cầu thay vì đầu tư một thử nghiệm lớn chỉ để bảo vệ ý tưởng ban đầu.

### 4.3. Xem quan hệ phụ thuộc

Một trình tự thường hợp lý là xác minh vấn đề, kiểm tra giá trị, kiểm tra sử dụng và mua, rồi mới mở rộng kênh. Tuy nhiên, đây không phải quy trình cứng. Nếu không thể tiếp cận người có quyền mua hoặc có rào cản cung cấp không vượt được, kiểm tra điều đó sớm có thể tiết kiệm toàn bộ phần việc phía sau.

Khi dùng điểm số để sắp thứ tự, hãy ghi cách chấm và xem điểm là công cụ thảo luận. Điểm “8,2” không tạo ra độ chính xác thật nếu đầu vào chỉ là nhận định chủ quan.

## 5. Thiết kế phép kiểm chứng khớp với câu hỏi

### 5.1. Không chọn phương pháp trước khi biết điều cần học

| Câu hỏi | Phép kiểm chứng có thể dùng | Không nên suy ra |
|---|---|---|
| Vấn đề có thực sự xảy ra và được xử lý thế nào? | Phỏng vấn về sự kiện gần nhất, quan sát, nhật ký có định nghĩa thống nhất. | Tỷ lệ phổ biến trên toàn thị trường từ mẫu thuận tiện nhỏ. |
| Khách hàng có hiểu và quan tâm đề nghị giá trị? | Thử thông điệp hoặc trang giới thiệu với đúng đối tượng. | Lượt bấm là bằng chứng sẵn sàng trả tiền. |
| Quy trình mới có giúp hoàn thành công việc tốt hơn? | Bản mẫu tương tác, thử tác vụ hoặc dịch vụ hỗ trợ thủ công có công bố rõ. | Người dùng sử dụng thành thạo sau một buổi có hướng dẫn là sẽ tự dùng dài hạn. |
| Người mua có chấp nhận một đề nghị thương mại? | Chào gói thật, thử nghiệm trả phí hoặc cam kết phù hợp chu kỳ mua. | Ý định mua đồng nghĩa với doanh thu đã nhận. |
| Một thay đổi có tạo tác động riêng so với đối chứng? | Thử nghiệm phân nhóm ngẫu nhiên khi có đủ đơn vị và điều kiện đo. | So sánh trước–sau tự động chứng minh quan hệ nhân quả. |

Nếu sản phẩm chưa sẵn sàng, cần nói rõ đó là bản mẫu hoặc thử nghiệm. Không giả vờ tính năng đang hoạt động, thu phí mà không có khả năng thực hiện cam kết hoặc thu dữ liệu cá nhân không cần thiết chỉ để đo mức quan tâm.

### 5.2. Viết trước bản thiết kế thử nghiệm

Trước khi thấy kết quả, ghi lại:

1. **Quyết định:** kết quả sẽ thay đổi lựa chọn nào.
2. **Giả thuyết:** hành vi hoặc kết quả nào được dự đoán, cho nhóm nào.
3. **Đơn vị phân tích:** người, trung tâm, lớp học, lần đổi lịch hay tài khoản trả phí.
4. **Điều kiện tham gia:** tuyển ai, loại ai, vì sao; ai là người dùng và ai là người mua.
5. **Can thiệp và so sánh:** thay đổi điều gì; so với quy trình hiện tại hoặc nhóm nào.
6. **Chỉ số chính:** định nghĩa, nguồn dữ liệu, tử số, mẫu số và cách xử lý thiếu dữ liệu.
7. **Ngưỡng và thời gian:** kết quả nào cho phép đi tiếp, kết quả nào yêu cầu dừng hoặc chưa kết luận.
8. **Chỉ số bảo vệ:** chất lượng, thời gian hỗ trợ, quyền riêng tư, tác động đến công việc hoặc chi phí không được xấu đi quá mức.
9. **Giới hạn và cách giải thích khác:** yếu tố mùa vụ, hỗ trợ đặc biệt, tuyển mẫu hoặc thay đổi đồng thời.
10. **Người chịu trách nhiệm và ngày xem xét:** ai quyết định sau khi có bằng chứng.

Một phép thử cần có khả năng tạo ra kết quả khiến nhóm đổi ý. Nếu mọi kết quả đều được diễn giải thành “hãy xây thêm”, đó không phải kiểm chứng chiến lược.

### 5.3. Chọn chỉ số sát với giá trị

Với LịchGọn, “số thông báo được gửi” là hoạt động của hệ thống, không phải kết quả khách hàng. “Tỷ lệ lần đổi lịch được thông báo đúng và có xác nhận trong thời hạn thống nhất” gần với giá trị hơn, nhưng phải định nghĩa ai cần xác nhận và thời hạn tính từ đâu.

Ví dụ định nghĩa cho một thử nghiệm nhỏ:

- Một **lần đổi lịch đủ điều kiện** là một thay đổi đã được người có quyền duyệt, có danh sách người nhận xác định và nằm trong thời gian thử nghiệm.
- **Thời gian xử lý chủ động** là tổng số phút nhân viên thực sự thao tác để cập nhật, thông báo và theo dõi một lần đổi lịch; không tính thời gian chờ người nhận phản hồi.
- **Lỗi thông tin quan trọng** là gửi sai giờ, sai lớp, sai người nhận hoặc bỏ sót một người bắt buộc nhận theo danh sách đã duyệt.
- **Tỷ lệ trung tâm tiếp tục dùng** là số trung tâm vẫn tự dùng trong tuần cuối chia cho số trung tâm đã bắt đầu thử; không chỉ chia cho những trung tâm còn trả lời khảo sát.

Nếu một trung tâm rút lui hoặc không gửi nhật ký, không được âm thầm bỏ khỏi mẫu số để kết quả đẹp hơn. Cần báo số thiếu, lý do và tác động tới kết luận.

### 5.4. Ngưỡng kinh doanh và độ chắc chắn thống kê khác nhau

Ngưỡng như “ít nhất 4/12 mua” là một quy tắc ra quyết định trong phạm vi thử nghiệm. Nó không tự làm kết quả chính xác, đại diện hoặc có ý nghĩa thống kê. Với mẫu nhỏ, nên trình bày cả số đếm, bối cảnh và độ bất định thay vì chỉ đưa phần trăm.

Nếu quyết định dựa vào mức chênh lệch giữa các nhóm, cần thiết kế cỡ mẫu theo chỉ số, mức nền, mức chênh lệch cần phát hiện và sai số chấp nhận được trước khi chạy. Không có một cỡ mẫu mặc định đúng cho mọi sản phẩm.

Trong sản phẩm B2B, nhiều lần thao tác trong một trung tâm không phải nhiều khách hàng độc lập. Hai trăm lần đổi lịch từ một trung tâm không tương đương hai trăm trung tâm. Vì vậy, cần phân tích ở cấp phù hợp với quyết định mua và cách phân nhóm.

## 6. Sản phẩm mẫu: từ phát hiện đến ba cổng quyết định

### 6.1. Dữ kiện xuất phát và lựa chọn dự kiến

Giả sử nhóm LịchGọn đang cân nhắc sản phẩm hỗ trợ đổi lịch cho trung tâm kỹ năng nhỏ. Nhóm có các phát hiện giả lập sau:

- Phỏng vấn 9 nhân viên vận hành thuộc 9 trung tâm được giới thiệu qua quan hệ cá nhân; 6 người kể một sự cố nhầm lịch trong tháng vừa qua.
- Trong 4 trung tâm đồng ý cho xem quy trình đã ẩn thông tin cá nhân, nhân viên cập nhật thay đổi ở cả bảng tính và nhóm nhắn tin.
- Ba trang giới thiệu công cụ cạnh tranh nhấn mạnh nhiều chức năng quản lý; nhóm chưa xác minh chất lượng luồng đổi lịch bằng tài khoản dùng thử.
- Nhóm chưa có bằng chứng thanh toán, chưa biết chi phí thu hút khách hàng và chưa đo tỷ lệ vấn đề trong một mẫu đại diện.

**Lựa chọn dự kiến:** ưu tiên trung tâm có 1–3 cơ sở, dùng bảng tính và nhóm nhắn tin, có ít nhất 8 lần đổi lịch lớp mỗi tháng; định vị theo kết quả “đổi lịch rõ ràng, theo dõi xác nhận ở một nơi”. Chưa xây quản lý học phí, nội dung học hay toàn bộ hệ thống đào tạo.

Điểm hấp dẫn của lựa chọn là phạm vi hẹp và công việc cụ thể. Điểm chưa chắc chắn là mức nghiêm trọng, khả năng chuyển đổi, giá và chi phí phục vụ. Các cổng dưới đây kiểm tra lần lượt những mắt xích đó. Đây là các đợt mẫu riêng, không cộng số người giữa các đợt thành một tỷ lệ tổng.

### 6.2. Cổng A: vấn đề có đủ rõ để thử giải pháp không?

**Giả thuyết A:** Trong 8 trung tâm mới đủ tiêu chí, ít nhất 5 trung tâm có từ 2 sự cố phối hợp liên quan đổi lịch trong 28 ngày liên tiếp; mỗi sự cố làm phát sinh ít nhất 15 phút xử lý lại hoặc một khiếu nại được ghi nhận.

**Cách kiểm tra:** Thống nhất định nghĩa sự cố trước khi ghi nhật ký; không tính một sự cố hai lần khi nhiều người cùng phản ánh. Nhân viên ghi ngày, nguyên nhân, hệ quả và cách khắc phục bằng mã ẩn danh. Trao đổi với người có quyền mua về ảnh hưởng và cách giải quyết hiện tại, không chỉ hỏi người thao tác.

**Ngưỡng quyết định:** Đủ 5/8 và có dữ liệu đối chiếu được thì chuyển sang thử giải pháp ở quy mô nhỏ. Từ 3–4/8 thì chưa kết luận; xem sự khác biệt phân khúc và độ đầy đủ nhật ký. Tối đa 2/8 với nhật ký đầy đủ thì không tiếp tục đầu tư rộng vào phân khúc đã định.

Nếu nhiều trung tâm không hoàn thành nhật ký, kết quả là chưa đủ bằng chứng, không phải “không có vấn đề”. Nếu chỉ trung tâm có lịch cuối tuần gặp sự cố lặp lại, có thể hình thành giả thuyết phân khúc hẹp hơn cho một đợt kiểm chứng mới, không sửa hồi tố tiêu chí để tuyên bố đợt A đạt.

### 6.3. Cổng B: giá trị có vượt được công sức chuyển đổi không?

**Giả thuyết B:** Với 6 trung tâm đủ tiêu chí có đầy đủ dữ liệu, ít nhất 4 trung tâm giảm tối thiểu 30% trung vị thời gian xử lý chủ động mỗi lần đổi lịch so với mức nền của chính trung tâm đó; đồng thời ít nhất 4/6 vẫn tự dùng quy trình mới trong tuần cuối mà không được nhóm dự án nhắc thực hiện từng lần.

**Thiết kế:** Ghi mức nền 14 ngày bằng quy trình hiện tại, sau đó thử quy trình hỗ trợ mới trong 14 ngày. Mỗi trung tâm phải có ít nhất 4 lần đổi lịch đủ điều kiện ở mỗi giai đoạn để xét chỉ số thời gian. Nếu thiếu cơ hội sử dụng, phân loại chưa đủ dữ liệu; không gán thời gian bằng 0.

Ví dụ một trung tâm có trung vị mức nền là 20 phút và giai đoạn thử là 12 phút:

```text
Mức giảm tương đối = (20 − 12) / 20 = 40%
```

Tính thay đổi ở từng trung tâm rồi báo số trung tâm đạt ngưỡng, không gộp mọi lượt thao tác để một trung tâm lớn quyết định toàn bộ kết quả. Trung vị mức nền phải lớn hơn 0 thì mới áp dụng phép tính tỷ lệ này.

**Chỉ số bảo vệ và điều kiện cung cấp:** Không có sự cố gửi dữ liệu cho sai người do quy trình mới; không làm tăng tỷ lệ lỗi thông tin quan trọng; thời gian hỗ trợ sau thiết lập không vượt 60 phút/trung tâm/tuần. Nếu xảy ra sự cố dữ liệu nghiêm trọng, tạm dừng để xử lý thay vì tiếp tục chỉ để đạt chỉ số.

**Giới hạn:** So sánh trước–sau không có nhóm ngẫu nhiên nên chưa cô lập được tác động của giải pháp. Nhân viên có thể làm việc khác đi vì được quan sát; độ phức tạp của lịch hoặc lượng công việc có thể thay đổi giữa hai giai đoạn. Vì vậy, kết quả đạt chỉ hỗ trợ quyết định thử tiếp, không đủ để công bố giải pháp chắc chắn gây ra mức giảm tương ứng trên toàn thị trường.

### 6.4. Cổng C: đề nghị giá trị có thể chuyển thành doanh thu không?

**Giả thuyết C:** Trong 12 trung tâm đủ tiêu chí mới nhận cùng một đề nghị thương mại, ít nhất 4 trung tâm thanh toán gói thử 499.000 đồng/trung tâm/tháng trong 21 ngày từ lúc nhận đề nghị, với mức hỗ trợ và phạm vi đã công bố.

Đợt này dùng một nhóm mới, không chỉ mời những trung tâm thích nhất ở cổng B. Mẫu số là toàn bộ 12 trung tâm nhận đề nghị hợp lệ, kể cả những trung tâm không phản hồi. Ghi riêng người giới thiệu, nguồn tiếp cận, người ra quyết định, lý do từ chối và mọi ngoại lệ bán hàng.

Không coi các trường hợp sau là tương đương với đạt giả thuyết:

- 4 người nói “giá hợp lý” nhưng không thanh toán.
- 4 trung tâm được miễn phí hoặc có giảm giá ngoài điều kiện.
- Có thanh toán nhưng phải xây riêng các chức năng ngoài phạm vi đã chào.
- Đạt số người mua nhưng cần lượng hỗ trợ không thể cung cấp khi mở rộng.

Nếu đạt, bước tiếp theo là kiểm tra duy trì sử dụng, gia hạn và chi phí cung cấp qua nhiều kỳ; không lập tức mở rộng chi tiêu thu hút khách hàng. Một tháng trả phí chưa chứng minh mô hình kinh doanh bền vững.

### 6.5. Đọc một kết quả trái chiều

Giả sử cổng B có 4/6 trung tâm đạt ngưỡng thời gian và tiếp tục dùng, nhưng cổng C chỉ có 2/12 trung tâm thanh toán. Kết luận đúng là:

> Đã có tín hiệu giá trị sử dụng trong nhóm thử nhỏ; đề nghị thương mại hiện tại chưa đạt cổng đầu tư. Chưa đủ bằng chứng để mở rộng ở giá, phạm vi và cách bán đã thử.

Không nên kết luận “thị trường không cần”, cũng không nên kết luận “giá quá cao” khi chưa có bằng chứng phân biệt. Cần xem người mua có quyền ngân sách không, họ ưu tiên vấn đề nào, điều kiện mua có khớp chu kỳ quyết định không và giải pháp có tạo gánh nặng mới cho học viên không.

Chỉ chọn kiểm tra tiếp một giải thích đủ đáng tin và có thể thay đổi quyết định. Không mở hàng loạt thử nghiệm để trì hoãn việc dừng một lựa chọn kém triển vọng.

### 6.6. Sản phẩm đầu ra hoàn chỉnh: phiếu quyết định LịchGọn v1

Để khép kín kịch bản, bổ sung kết quả **giả lập** của cổng A là 5/8 trung tâm đạt định nghĩa sự cố với nhật ký đầy đủ. Ở cổng B, cả 6 trung tâm đều đủ dữ liệu; cùng 4 trung tâm đạt mức giảm thời gian và tự dùng trong tuần cuối, không tăng lỗi thông tin, không có sự cố dữ liệu và mức hỗ trợ cao nhất là 45 phút/trung tâm/tuần. Cổng C có đủ 12 đề nghị hợp lệ, không đổi giá hay phạm vi, kết thúc đủ 21 ngày và đã đối soát thanh toán; 2 trung tâm đã trả tiền. Không cộng các mẫu riêng này lại.

**Quyết định cần đưa ra:** Có mở rộng bán hàng gói 499.000 đồng/trung tâm/tháng cho phân khúc đã chọn hay không? **Chủ sở hữu:** trưởng nhóm sản phẩm; người phụ trách nghiên cứu xác nhận nhật ký, người phụ trách kinh doanh xác nhận đề nghị và thanh toán. Phiếu được chốt vào ngày làm việc đầu tiên sau khi đóng cổng C.

| Cổng | Quy tắc đã chốt trước | Kết quả và diễn giải trong phạm vi mẫu | Quyết định ghi vào phiếu |
|---|---|---|---|
| A — vấn đề | Ít nhất 5/8 đạt định nghĩa sự cố trong 28 ngày: đi tiếp; 3–4/8: chưa kết luận; tối đa 2/8 với dữ liệu đầy đủ: không đầu tư rộng. | 5/8 đạt, nhật ký đầy đủ; hỗ trợ giả thuyết vấn đề ở nhóm đã thử, không ước lượng cả thị trường. | Cho phép thử quy trình nhỏ ở B, chưa xây hệ thống đào tạo toàn diện. |
| B — giá trị và sử dụng | Ít nhất 4/6 giảm trung vị thời gian từ 30%; ít nhất 4/6 tự dùng tuần cuối; đủ cơ hội đo và không vi phạm chỉ số bảo vệ. | Cùng 4/6 đạt cả hai điều kiện, hỗ trợ tối đa 45 phút/tuần; hỗ trợ thử tiếp nhưng so sánh trước–sau chưa chứng minh nhân quả. | Cho phép kiểm tra đề nghị thương mại ở nhóm mới; chưa mở rộng kênh thu hút. |
| C — mua | Ít nhất 4/12 thanh toán đúng gói trong 21 ngày: đi tiếp có giới hạn; dưới 4/12 khi đợt thử hợp lệ và đã đủ thời gian: không được hỗ trợ. | 2/12 đã trả tiền; 10 không thanh toán vẫn thuộc mẫu số. Giả thuyết mua chưa được hỗ trợ ở đề nghị đã thử. | Không mở rộng bán hàng; không tuyên bố thị trường không cần hoặc giá chắc chắn quá cao. |

**Bước tiếp theo có giới hạn:** Trong 10 ngày làm việc sau khi chốt phiếu, người phụ trách nghiên cứu đề nghị trao đổi với người có quyền mua tại tối đa 6 trung tâm thuộc đợt C, gồm cả nơi mua và không mua, nếu họ đồng ý. Ghi sự kiện ra quyết định gần nhất, quyền ngân sách và rào cản mua; không mặc định giảm giá là lời giải. Trưởng nhóm sản phẩm xem xét lại vào ngày làm việc thứ 11: chỉ duyệt một phép thử mới nếu có giải thích gắn với bằng chứng và có thể phân biệt với giải thích khác; nếu không, dừng tăng đầu tư cho lựa chọn hiện tại. Trao đổi này không dùng để tính một tỷ lệ mua mới.

**Ba điểm phân tích thiết kế:**

1. **Tách cổng và đơn vị phân tích:** A kiểm tra vấn đề, B kiểm tra sử dụng, C kiểm tra mua; nhờ vậy 4/6 dùng tốt không được biến thành bằng chứng doanh thu. Số lượt đổi lịch chỉ dùng để đo trong trung tâm, không làm tăng số khách hàng độc lập.
2. **Khóa ngưỡng trước, giữ ngoại lệ sau:** Ngưỡng là quy tắc đầu tư của ví dụ, không phải chuẩn thị trường. Phiếu v1 giữ nguyên kết quả; nếu đổi giá, phân khúc hoặc cách hỗ trợ, phải lập giả thuyết v2 để tránh hợp thức hóa thất bại.
3. **Gắn bằng chứng với mức cam kết:** Đạt một cổng chỉ mở phép thử kế tiếp. Chủ sở hữu và ngày xem xét giúp quyết định không biến thành một lời hứa xây tính năng vô thời hạn.

**Nhánh ngoại lệ:** Nếu một trong 6 trung tâm ở B chỉ có 2 lần đổi lịch ở giai đoạn thử, chưa đủ 4 lần để xét chỉ số thời gian; ghi rõ 1/6 thiếu cơ hội đo và chưa tuyên bố cả cổng đạt, không loại trung tâm rồi đổi mẫu số thành 5. Có thể thu thêm trong giới hạn đã thống nhất hoặc lập đợt mới. Nếu có sự cố gửi dữ liệu sai người, tạm dừng, xử lý và đánh giá lại an toàn trước mọi quyết định đi tiếp; kết quả thời gian tốt không bù được vi phạm này. Ở C, không phản hồi sau 21 ngày là không thanh toán, không phải dữ liệu thiếu; chỉ khi chưa đối soát được trạng thái giao dịch mới ghi phần chưa xác định và chưa chốt cổng.

## 7. Biến kết quả thành quyết định và cập nhật chiến lược

### 7.1. Dùng bốn trạng thái thay vì chỉ “thành công/thất bại”

| Trạng thái | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| Được hỗ trợ trong phạm vi thử | Đạt tiêu chí và điều kiện đo đáng tin cho nhóm đã thử. | Tăng cam kết từng bước; kiểm tra mắt xích kế tiếp. |
| Không được hỗ trợ | Không đạt tiêu chí dù thử nghiệm hợp lệ và đủ cơ hội quan sát. | Dừng, đổi phân khúc, giá trị hoặc mô hình theo bằng chứng. |
| Chưa đủ kết luận | Mẫu thiếu, thời gian chưa đủ hoặc kết quả nằm giữa các cổng đã định. | Sửa cách đo hoặc kéo dài trong giới hạn được thống nhất; chưa mở rộng. |
| Thử nghiệm không hợp lệ | Can thiệp sai, dữ liệu lỗi hoặc điều kiện quan trọng bị thay đổi. | Không dùng để kết luận giả thuyết; xác định có đáng chạy lại không. |

“Được hỗ trợ” không có nghĩa là đúng mãi mãi. Bằng chứng luôn gắn với phân khúc, kênh, giá, cách cung cấp và thời điểm. Đổi một điều kiện quan trọng có thể đòi hỏi kiểm chứng lại.

### 7.2. Giữ một sổ giả thuyết gắn với quyết định

Sổ giả thuyết không cần phức tạp, nhưng phải cho phép truy ngược từ quyết định về nguồn bằng chứng:

```text
Mã giả thuyết:
Lựa chọn chiến lược đang phụ thuộc vào giả thuyết:
Phân khúc, người dùng, người mua và hoàn cảnh:
Nguồn bằng chứng và giới hạn:
Điều dự đoán; điều có thể bác bỏ:
Phép kiểm chứng; chỉ số; mẫu số; thời hạn:
Ngưỡng đi tiếp, dừng, chưa kết luận và chỉ số bảo vệ:
Kết quả thực tế; dữ liệu thiếu; ngoại lệ:
Diễn giải và những gì chưa thể suy ra:
Quyết định, người chịu trách nhiệm và ngày xem xét lại:
```

Để giữ lịch sử trung thực, không sửa giả thuyết cũ cho khớp kết quả. Nếu thay đổi phân khúc hoặc ngưỡng, tạo phiên bản mới và nêu vì sao. Bản cũ cho biết nhóm đã học điều gì, tránh thử lại cùng một điều dưới tên khác.

### 7.3. Kết nối với định vị, ưu tiên và lộ trình

Kết quả kiểm chứng có thể dẫn đến những thay đổi khác nhau:

- **Định vị:** từ “quản lý trung tâm toàn diện” sang “kiểm soát thay đổi lịch cho lớp thường xuyên xáo trộn”, nếu dữ liệu ủng hộ phân khúc đó.
- **Ưu tiên tính năng:** làm tốt xác nhận và xử lý ngoại lệ trước báo cáo trang trí, nếu đó là rào cản khiến khách hàng chưa đạt kết quả.
- **Lộ trình:** dành một mốc cho bằng chứng sử dụng và trả phí trước mốc mở rộng tích hợp.
- **Ra mắt:** chọn một nhóm khách hàng và kênh giới hạn để kiểm tra khả năng lặp lại, thay vì phát hành đại trà theo một lịch cố định.
- **Đo lường:** theo dõi tác vụ giá trị, tỷ lệ quay lại khi phát sinh nhu cầu và gia hạn, thay vì chỉ số tài khoản tạo mới.

Lộ trình nên biểu đạt điều kiện đầu tư: “mở rộng sau khi có bằng chứng X”, không chỉ hứa “tháng sau xây Y”. Cách này giúp đội sản phẩm phối hợp với kinh doanh và kỹ thuật mà không biến một giả thuyết chưa kiểm chứng thành cam kết chắc chắn.

### 7.4. Báo cáo ngắn nhưng giữ đủ giới hạn

Một cập nhật hữu ích cho người quyết định gồm bốn câu:

1. Chúng ta đang quyết định có đầu tư tiếp vào lựa chọn nào.
2. Đã quan sát điều gì trong nhóm và điều kiện nào.
3. Bằng chứng hỗ trợ hoặc không hỗ trợ mắt xích nào, còn thiếu điều gì.
4. Đề nghị hành động tiếp theo, chi phí hoặc phạm vi cam kết và thời điểm xem xét lại.

Ví dụ: “Chưa mở rộng bán hàng cho LịchGọn. Đợt chào bán chuẩn hóa có 2/12 trung tâm thanh toán, dưới cổng 4/12 đã định. Tín hiệu tiết kiệm thời gian ở đợt dùng thử riêng chưa chuyển thành bằng chứng mua ở giá hiện tại. Nhóm sẽ kiểm tra vai trò người mua và điều kiện ngân sách trong một đợt giới hạn trước khi quyết định thử lại hoặc dừng.”

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Viết “70% thị trường cần sản phẩm” từ 7/10 người trong hội nhóm. | Nhầm tỷ lệ trong mẫu thuận tiện với ước lượng thị trường; dễ phóng đại cơ hội và ngân sách. | Ghi “7/10 người trong mẫu tuyển qua hội nhóm nói có khó khăn”; giữ cách tuyển và giới hạn, nghiên cứu mẫu phù hợp nếu cần ước lượng tỷ lệ. |
| Thấy trang giới thiệu đối thủ thiếu một chức năng rồi tuyên bố có lợi thế. | Nhầm điều chưa quan sát với điều không tồn tại; có thể đầu tư vào khoảng trống không ai muốn mua. | Ghi phạm vi nguồn và thời điểm; tách giả thuyết khách hàng cần chức năng đó khỏi giả thuyết đối thủ chưa giải quyết tốt. |
| Dùng lời khen bản mẫu hoặc lượt bấm để kết luận khách hàng sẽ trả phí. | Đo mức quan tâm thay cho cam kết mua, bỏ qua giá và người có ngân sách. | Dùng lời khen để chỉnh thông điệp; kiểm tra mua bằng đề nghị có giá, phạm vi và thời hạn rõ ràng với người có quyền quyết định. |
| Thấy 3/12 mua rồi hạ cổng từ 4/12 xuống 3/12. | Chọn ngưỡng sau kết quả làm phép thử không còn khả năng bác bỏ; nhóm luôn có lý do xây tiếp. | Ghi không đạt theo ngưỡng cũ; nếu có lý do đổi ngưỡng, tạo phiên bản mới và kiểm tra bằng đợt dữ liệu mới. |
| Loại nơi rút lui, gộp hàng trăm thao tác thành hàng trăm khách hàng. | Mẫu số thay đổi và đơn vị phân tích sai làm mức tin cậy có vẻ cao hơn thực tế. | Khóa danh sách đơn vị đầu vào; báo thiếu/rút lui riêng, tính kết quả từng khách hàng trước khi tổng hợp theo khách hàng. |
| Tuyên bố giải pháp “gây giảm 40% thời gian” từ so sánh trước–sau, dù phải hỗ trợ liên tục. | Không loại được yếu tố mùa vụ, quan sát và hỗ trợ đặc biệt; đánh giá quá cao khả năng cung cấp bền vững. | Ghi “quan sát giảm 40% trong điều kiện thử”; nêu giới hạn, đo thời gian hỗ trợ và chỉ đi tiếp khi cả chỉ số giá trị lẫn bảo vệ đạt. |

## Bài thực hành

Các tình huống dưới đây độc lập và dùng dữ liệu giả lập. Không cộng mẫu hoặc mượn ngưỡng giữa các bài.

### Bài 1 — Phân loại bằng chứng trước khi chọn hướng đi

Nhóm ChốtCa khảo sát công việc bàn giao tại quán ăn nhỏ. Có năm ghi chép:

1. Trong 6 quản lý được giới thiệu qua quan hệ cá nhân, 4 người kể một lần quên bàn giao trong tuần trước.
2. Hai quán cho quan sát đều nhập tình trạng hàng tồn vào bảng tính rồi chép lại trên giấy.
3. Trang giới thiệu của hai đối thủ đã đọc không mô tả luồng xác nhận bàn giao.
4. Nhập lại dữ liệu có thể là nguyên nhân gây bỏ sót.
5. Chủ quán sẽ trả 300.000 đồng/tháng để loại bỏ bước chép giấy.

**Đầu ra:** Bảng 5 dòng, gắn mỗi ghi chép với quan sát, diễn giải hoặc giả định; nêu một giới hạn tương ứng. Viết lại câu 3 thành một kết luận có phạm vi, không biến nó thành lợi thế cạnh tranh đã chứng minh.

### Bài 2 — Xử lý dữ liệu biên và giữ mẫu số

HẹnSáng thử quy trình đổi hẹn tại 4 phòng khám. Trước thử nghiệm, nhóm chốt: cần ít nhất 3/4 phòng khám giảm từ 30% trung vị thời gian xử lý trở lên; mỗi phòng khám phải có ít nhất 4 lần đổi hẹn ở **mỗi** giai đoạn và trung vị mức nền lớn hơn 0. Không có vi phạm chỉ số bảo vệ. Dữ liệu:

| Phòng khám | Trung vị nền → thử (phút) | Số lần nền / thử |
|---|---|---|
| P1 | 20 → 12 | 6 / 5 |
| P2 | 10 → 8 | 4 / 4 |
| P3 | 15 → 9 | 5 / 2 |
| P4 | 0 → 2 | 4 / 4 |

**Đầu ra:** Tính mức giảm cho trường hợp đủ điều kiện; ghi trạng thái của cả 4 phòng khám. Kết luận cổng đã đạt, không được hỗ trợ hay chưa đủ kết luận; nêu cách thu thêm bằng chứng mà không âm thầm loại P3/P4 hoặc thay ngưỡng.

### Bài 3 — Thiết kế phép thử cho một giả định sống còn

Nhóm BáoCáoKho định dành 8 tuần xây tích hợp tồn kho cho nhà phân phối có 2–5 kho. Sáu nhân viên vận hành đã dùng bản báo cáo thủ công được công bố rõ và tiết kiệm thời gian, nhưng nhóm chưa có bằng chứng người mua chấp nhận chi tiền. Đã xác định người quyết định mua là trưởng vận hành; nhóm có thể tiếp cận 8 doanh nghiệp **mới** đúng phân khúc. Nhóm đủ khả năng cung cấp gói thử 600.000 đồng/doanh nghiệp/tháng, không xây riêng; ngân sách chỉ cho phép thử 21 ngày, tối đa 2 giờ hỗ trợ/doanh nghiệp/tuần. Nhóm đã chốt cổng nội bộ: ít nhất 3/8 trả phí đúng điều kiện; đây không phải chuẩn thị trường.

**Đầu ra:** Viết một phiếu thử nghiệm gồm quyết định đầu tư, giả định ưu tiên, giả thuyết, phép kiểm chứng, mẫu số, chỉ số bảo vệ và giới hạn. Định nghĩa hành động cho cả bốn trạng thái: được hỗ trợ, không được hỗ trợ, chưa đủ kết luận, thử nghiệm không hợp lệ. Không dùng việc “hỏi có thích không” làm chỉ số mua.

### Bài 4 — Tổng hợp từ phát hiện đến lựa chọn chiến lược

Một nhóm đang cân nhắc công cụ tổng hợp phản hồi cho cửa hàng bán lẻ độc lập. Dữ kiện giả lập:

- 7/10 chủ cửa hàng được phỏng vấn qua một hội nhóm nói mất thời gian đọc phản hồi ở nhiều nơi.
- Chỉ 3 người đưa ra được một quyết định kinh doanh gần đây đã thay đổi nhờ phản hồi.
- 5 người nói thích bản mẫu tổng hợp; chưa ai được chào một gói có giá cụ thể.
- Nhóm dự kiến xây hệ thống tích hợp nhiều kênh trong 3 tháng, nhưng chưa đo thời gian xử lý phản hồi hoặc xác định ai sẽ dùng hằng tuần.

**Đầu ra:** Một bản đề xuất ngắn có đủ sáu phần sau:

1. Tách ba quan sát, hai diễn giải và ba giả định chưa được chứng minh.
2. Đề xuất một lựa chọn chiến lược đủ hẹp, kèm một điều tạm thời không làm.
3. Chọn giả định có khả năng làm thay đổi quyết định đầu tư nhất và giải thích vì sao.
4. Viết một giả thuyết có phân khúc, hành vi, thời gian, mẫu số, ngưỡng và điều kiện bác bỏ.
5. Chọn phép kiểm chứng nhỏ hơn việc xây toàn bộ tích hợp; ghi điều mà phép thử không thể chứng minh.
6. Nêu hành động khi kết quả đạt, không đạt hoặc chưa đủ kết luận.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1:**

| Ghi chép | Phân loại | Giới hạn cần giữ |
|---|---|---|
| 1 | Quan sát về phát biểu của người tham gia. | Tự kể, mẫu giới thiệu nhỏ; không đại diện toàn bộ quán ăn. |
| 2 | Quan sát thao tác. | Chỉ hai quán đồng ý cho xem; chưa biết mức phổ biến hoặc nguyên nhân lỗi. |
| 3 | Quan sát trên tài liệu cạnh tranh. | Không mô tả trên hai trang không chứng minh chức năng không tồn tại. |
| 4 | Diễn giải về nguyên nhân. | Có thể còn nguyên nhân khác như phân quyền hoặc thiếu người; chưa cô lập tác động. |
| 5 | Giả định về mua. | Chưa có đề nghị và hành vi thanh toán; người thao tác chưa chắc là người mua. |

Câu 3 nên viết: “Tại thời điểm ghi nhận, chưa thấy luồng xác nhận bàn giao được mô tả trên hai trang giới thiệu đã đọc; chưa kiểm tra sản phẩm thực tế.” Cách viết này giữ đúng phạm vi bằng chứng, không suy ra khách hàng sẽ chọn ChốtCa.

**Bài 2:** P1 giảm `(20 − 12) / 20 = 40%`, đạt; P2 giảm `(10 − 8) / 10 = 20%`, không đạt. P3 chưa đủ cơ hội đo vì chỉ có 2 lần ở giai đoạn thử; không dùng mức giảm số học 40% làm kết quả hợp lệ. P4 không áp dụng được tỷ lệ vì mẫu số bằng 0; không báo giảm âm vô hạn hay tự thay bằng 1 phút.

Cổng **chưa đủ kết luận**: mới có 1 phòng khám đạt, 1 không đạt và 2 chưa đánh giá được; không thể gọi là 1/2 rồi so với cổng 3/4. Thu thêm cơ hội đo ở P3 trong giới hạn đã định. Với P4, xem lại cách ghi thời gian; nếu số 0 đúng thật, ghi giới hạn của chỉ số tương đối và thiết kế một đợt mới với chỉ số tuyệt đối phù hợp, không sửa hồi tố cổng hiện tại. Giữ danh sách 4 nơi và báo tách phần chưa xác định.

**Bài 3:** Một phiếu đạt yêu cầu có thể là:

| Trường | Nội dung đề xuất |
|---|---|
| Quyết định và rủi ro | Chưa duyệt 8 tuần xây tích hợp; kiểm tra mua trước vì tiết kiệm thời gian của nhân viên chưa chứng minh ưu tiên ngân sách. |
| Giả thuyết | Trong 8 doanh nghiệp mới có 2–5 kho, trưởng vận hành nhận cùng đề nghị gói 600.000 đồng/tháng; ít nhất 3/8 thanh toán trong 21 ngày từ khi nhận đề nghị, không giảm giá hoặc xây riêng. |
| Phép thử và phép đo | Chào gói thử thật có khả năng cung cấp, công bố cách hỗ trợ thủ công và phạm vi; lưu bằng chứng đề nghị, ngày nhận và thanh toán. Khóa 8 doanh nghiệp trong mẫu số, không phản hồi vẫn là không mua khi đủ hạn. |
| Bảo vệ | Không quá 2 giờ hỗ trợ/doanh nghiệp/tuần; chỉ dùng dữ liệu được phép và không gửi tồn kho cho sai khách hàng; sự cố dữ liệu buộc tạm dừng xử lý. |
| Diễn giải | Đủ 21 ngày, đề nghị nhất quán và ít nhất 3/8 trả đúng gói, bảo vệ đạt: chỉ thử tiếp gia hạn và chi phí phục vụ. Dưới 3/8 với dữ liệu đầy đủ: không duyệt mở rộng theo đề nghị này, xem lại lựa chọn. |
| Chưa đủ / không hợp lệ | Chưa hết hạn hoặc giao dịch chưa đối soát: chưa kết luận, hoàn tất đo trong hạn đã chốt. Người bán đổi giá hoặc xây riêng làm đề nghị không nhất quán: không dùng đợt đó để kết luận về đề nghị chuẩn; xác định có đáng chạy đợt mới không. |
| Chủ sở hữu và giới hạn | Trưởng nhóm sản phẩm quyết định vào ngày làm việc đầu tiên sau khi đủ 21 ngày cho cả 8 đề nghị. Mẫu nhỏ, một tháng mua và kênh tiếp cận này chưa chứng minh lợi nhuận, gia hạn hoặc tỷ lệ mua trên toàn thị trường. |

Điểm quan trọng là kiểm tra đúng hành vi mua và mức cam kết kế tiếp, không lấy lời khen của sáu người dùng làm kết quả cho tám người mua mới.

**Bài 4:** Có thể chọn phương án sau; các ngưỡng dưới đây do người giải đề xuất riêng cho tình huống, không suy ra từ mẫu phỏng vấn ban đầu.

1. **Ba quan sát:** 7/10 người trong mẫu nói mất thời gian; 3 người nêu được quyết định đã thay đổi; 5 người thích bản mẫu. **Hai diễn giải:** công việc xử lý phản hồi có thể bị phân tán; lời khen có thể chưa gắn với nhu cầu ra quyết định thường xuyên. **Ba giả định:** có công việc lặp lại đáng giải quyết, báo cáo tổng hợp cải thiện hành động thực tế, có người đủ quyền và ngân sách để mua. Cả ba cần bằng chứng riêng.
2. **Lựa chọn:** thử với cửa hàng độc lập có người phụ trách phản hồi và có cuộc rà soát vận hành hằng tuần; giúp chọn một hành động cải tiến từ phản hồi. Chưa xây tích hợp mọi kênh trong 3 tháng, vì chưa chứng minh đầu ra được dùng.
3. **Ưu tiên:** kiểm tra giả định người phụ trách thực sự dùng tổng hợp để chọn hành động. Chỉ 3 người nêu được ví dụ quyết định, nên xây tích hợp sớm có nguy cơ tự động hóa một báo cáo không ai dùng. Khả năng mua vẫn phải kiểm tra sau, không coi là đã đúng.
4. **Giả thuyết:** trong 6 cửa hàng mới đúng tiêu chí, ít nhất 4/6 tự ghi nhận một hành động vận hành có người chịu trách nhiệm và hạn hoàn thành dựa trên báo cáo ở cả tuần 2 và tuần 3 của đợt thử 3 tuần. Nếu chỉ 0–2/6 đạt với dữ liệu đầy đủ thì giả thuyết không được hỗ trợ; 3/6 là chưa kết luận theo cổng đã định. Một lần mở báo cáo không được tính là hành động.
5. **Phép thử:** cung cấp báo cáo thủ công đã công bố rõ, từ dữ liệu được phép, tối đa 60 phút hỗ trợ/cửa hàng/tuần. Ghi nhận báo cáo đã nhận, hành động và bằng chứng liên hệ với phản hồi; người nhận nhưng không dùng vẫn ở mẫu số. Phép thử này chưa chứng minh tích hợp tự động khả thi, lợi nhuận, duy trì dài hạn hoặc sẵn sàng trả phí; sự cố dữ liệu buộc tạm dừng.
6. **Hành động:** đạt ngưỡng và bảo vệ thì thử một đề nghị trả phí có giới hạn; không đạt thì xem lại công việc/đầu ra hoặc dừng lựa chọn; chưa đủ thì kiểm tra dữ liệu, cơ hội sử dụng và khác biệt phân khúc, không mở rộng. Nếu nhóm dự án tự chọn hành động thay khách hàng hoặc bỏ nhiều hỗ trợ ngoài điều kiện, đánh dấu thử nghiệm không hợp lệ thay vì báo thành công.

</details>

## Câu hỏi tự kiểm tra

1. Một quan sát có nguồn đáng tin khác gì một giả thuyết chiến lược có thể kiểm chứng?
2. Vì sao việc không thấy một tính năng trên trang giới thiệu đối thủ chưa đủ để định vị sản phẩm là độc nhất?
3. Ngưỡng nội bộ 4/12 người mua có phải là bằng chứng tỷ lệ mua toàn thị trường khoảng 33% không? Vì sao?
4. Nếu thời gian xử lý giảm sau khi dùng thử nhưng không có đối chứng, điều gì còn ngăn kết luận nhân quả?
5. “Không có cơ hội đổi lịch” khác “không quay lại dùng dù có nhu cầu” như thế nào khi đọc kết quả?
6. Nếu chỉ số chính đạt nhưng chỉ số bảo vệ bị vi phạm, nhóm nên làm gì với quyết định đầu tư?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Quan sát ghi sự kiện hoặc phát biểu cùng nguồn và phạm vi. Giả thuyết dự đoán hành vi/kết quả liên quan một lựa chọn đầu tư, có điều kiện kiểm tra và bác bỏ; nguồn tốt không tự biến quan sát thành dự đoán đúng.
2. Trang giới thiệu không bao quát toàn bộ sản phẩm, tích hợp hoặc dịch vụ của đối thủ. Cần giới hạn phát hiện theo nguồn, rồi kiểm tra cả khả năng thay thế và giá trị khách hàng coi trọng trước khi tuyên bố khác biệt.
3. Không. 4/12 là cổng cam kết của đợt thử; mẫu nhỏ và cách tuyển không bảo đảm đại diện. Báo số đếm, điều kiện đề nghị và độ bất định thay vì dùng phần trăm làm quy mô nhu cầu thị trường.
4. Mùa vụ, lượng việc, độ phức tạp của lịch, hỗ trợ thêm hoặc hiệu ứng được quan sát đều có thể giải thích thay đổi. So sánh trước–sau là tín hiệu để thử tiếp, không tự cô lập tác động của giải pháp.
5. Không có cơ hội thì chưa quan sát được hành vi cần đo; không nên gán thành dùng tốt hay không muốn dùng. Có nhu cầu nhưng không quay lại là một tín hiệu khác về giá trị hoặc gánh nặng chuyển đổi; vẫn giữ cả hai loại trong báo cáo đầu vào và giải thích riêng.
6. Không tuyên bố cổng đạt để mở rộng. Xử lý vi phạm theo quy tắc đã chốt, đặc biệt tạm dừng khi có sự cố dữ liệu; giá trị ngắn hạn không bù được rủi ro an toàn hoặc chi phí phục vụ vượt khả năng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phát hiện có nguồn, thời điểm, cách tuyển mẫu và phạm vi; không dùng tỷ lệ mẫu thuận tiện làm tỷ lệ toàn thị trường.
- [ ] Quan sát, diễn giải và giả định được gắn nhãn riêng; có ít nhất một giải thích thay thế đáng xét.
- [ ] Lựa chọn chiến lược nêu đúng phân khúc, người dùng, người mua, giá trị và ít nhất một điều chưa làm.
- [ ] Giả định ưu tiên gắn với cam kết đầu tư sắp tới và có thể làm nhóm đổi hướng nếu sai.
- [ ] Giả thuyết có hành vi, mẫu số, thời hạn, ngưỡng đi tiếp/dừng/chưa kết luận được chốt trước khi xem kết quả.
- [ ] Phép kiểm chứng đo đúng câu hỏi; lời khen, sử dụng và thanh toán không bị đánh đồng.
- [ ] Đơn vị phân tích nhất quán; không tính nhiều thao tác của một doanh nghiệp thành nhiều khách hàng độc lập.
- [ ] Danh sách đầu vào được giữ; dữ liệu thiếu, rút lui, thiếu cơ hội sử dụng và mức nền bằng 0 có cách xử lý ghi trước hoặc được đánh dấu giới hạn.
- [ ] Chỉ số bảo vệ, giới hạn hỗ trợ và dữ liệu được phép dùng có điều kiện dừng; không giấu ngoại lệ bán hàng để đạt ngưỡng.
- [ ] Phiếu kết luận có giới hạn suy luận, hành động tương ứng cả bốn trạng thái, người chịu trách nhiệm và mốc xem xét lại; không sửa hồi tố giả thuyết cũ.

## Kết luận

Một phát hiện thị trường tốt chỉ là điểm khởi đầu. Để biến nó thành cơ sở chiến lược, cần bảo toàn nguồn và giới hạn, nêu rõ lựa chọn, tách các giả định sống còn rồi thiết kế phép kiểm chứng có thể làm nhóm đổi ý. Kết quả phải quay lại quyết định về phân khúc, định vị, phạm vi sản phẩm và mức đầu tư. Khi chuỗi này rõ ràng, nghiên cứu thị trường không còn là một tập báo cáo nằm ngoài công việc sản phẩm, mà trở thành cơ chế giúp đội ngũ chọn hướng đi và điều chỉnh bằng bằng chứng.

## Tài liệu tham khảo

- [Strategyzer — Testing Business Ideas](https://www.strategyzer.com/): Tra cứu sách và công cụ chính thức về xác định giả định rủi ro, chọn phép thử và ghi lại bằng chứng trước khi tăng đầu tư; tìm tài liệu theo tên trên trang của đơn vị phát triển phương pháp.
- [GOV.UK Service Manual — User research](https://www.gov.uk/service-manual/user-research): Tra cứu cách lập kế hoạch, tuyển người tham gia và phân tích nghiên cứu người dùng để tách phát hiện khỏi suy luận và đưa vào quyết định sản phẩm.
- [NIST/SEMATECH — e-Handbook of Statistical Methods](https://www.itl.nist.gov/div898/handbook/): Tra cứu phần thiết kế thí nghiệm và kiểm định giả thuyết để phân biệt cổng kinh doanh với độ chắc chắn thống kê, đối chứng và giới hạn suy luận.
