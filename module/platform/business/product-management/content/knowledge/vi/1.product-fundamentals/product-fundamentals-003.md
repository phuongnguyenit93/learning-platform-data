# Giá trị cho người dùng, giá trị kinh doanh và khả năng thực thi

> **Trọng tâm bài học:** Đánh giá cùng một cơ hội sản phẩm qua kết quả người dùng, cơ chế tạo giá trị kinh doanh và khả năng cung cấp giải pháp trong thực tế. **Nguyên tắc cốt lõi:** Mỗi góc nhìn cần bằng chứng riêng; điểm mạnh ở một góc nhìn không bù được việc vi phạm điều kiện bắt buộc ở góc nhìn khác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt kết quả cho người dùng với tính năng và mức độ hài lòng bề mặt.
- Giải thích cơ chế chuyển từ giá trị người dùng sang giá trị kinh doanh.
- Đánh giá khả năng thực thi rộng hơn câu hỏi “lập trình được không?”.
- Tách dữ kiện, giả thuyết và ràng buộc khi phân tích một cơ hội sản phẩm.
- Chọn một bước kiểm chứng phù hợp trước khi cam kết đầu tư lớn.

## 1. Ba góc nhìn về một quyết định sản phẩm

Một tính năng có người thích chưa chắc tạo ra một sản phẩm bền vững. Một ý tưởng tăng doanh thu chưa chắc giải quyết được vấn đề của người dùng. Một giải pháp xây được cũng chưa chắc đáng để xây. Trong quản lý sản phẩm, ba câu hỏi này phải được xem xét cùng nhau:

- **Người dùng có nhận được một kết quả đủ quan trọng không?**
- **Tổ chức có thu được giá trị để tiếp tục cung cấp kết quả đó không?**
- **Đội ngũ có thể tạo ra, vận hành và duy trì giải pháp trong điều kiện thực tế không?**

Bài học thuộc chương **Tổng quan sản phẩm** của module **PRODUCT_MANAGEMENT**. Ba góc nhìn này là nền tảng để xác định vấn đề, kiểm chứng giả thuyết, định vị sản phẩm, ưu tiên tính năng, lập lộ trình, tổ chức ra mắt và dùng số liệu điều chỉnh hướng phát triển. Chúng không phải ba ô chỉ cần đánh dấu một lần trước khi giao việc cho đội phát triển.

| Góc nhìn | Câu hỏi trung tâm | Bằng chứng cần tìm | Nhầm lẫn thường gặp |
|---|---|---|---|
| Giá trị cho người dùng | Ai được giúp, trong hoàn cảnh nào, đạt kết quả gì? | Hành vi thực tế, cách đang xoay xở, kết quả công việc, mức chấp nhận thay đổi | Người dùng nói thích tức là họ sẽ dùng |
| Giá trị kinh doanh | Tổ chức được lợi gì và có thể tiếp tục cung cấp giá trị bằng cách nào? | Cơ chế doanh thu hoặc hiệu quả, chi phí, giữ chân, mức phù hợp mục tiêu | Có nhiều lượt dùng tức là kinh doanh tốt |
| Khả năng thực thi | Có thể xây, triển khai, vận hành và duy trì trong những ràng buộc nào? | Thử nghiệm kỹ thuật, đánh giá quy trình, năng lực, dữ liệu, phụ thuộc, chi phí vận hành | Làm được bản trình diễn tức là làm được sản phẩm |

Trong tài liệu sản phẩm, bạn có thể gặp các từ *desirability*, *viability* và *feasibility*. Có thể hiểu chúng lần lượt là mức đáng mong muốn đối với người dùng, tính bền vững của mô hình tạo giá trị cho tổ chức và tính khả thi của giải pháp. Các từ này giúp đặt câu hỏi, không phải những chứng chỉ “đạt” vĩnh viễn.

Ba góc nhìn cũng không độc lập tuyệt đối. Chẳng hạn, yêu cầu nhân viên nhập lại cùng một lịch hẹn vừa làm giảm giá trị sử dụng, vừa tăng chi phí vận hành, vừa làm giải pháp khó triển khai. Cần xem xét cả chuỗi cung cấp giá trị thay vì phân công ba đội đánh giá ba mảng rồi ghép điểm.

### Tình huống xuyên suốt

Giả sử một nhóm đang tìm cơ hội làm công cụ đặt lịch cho các tiệm cắt tóc nhỏ. Đây là **tình huống minh họa giả định**, không phải dữ liệu thị trường đã kiểm chứng.

Khách hàng hiện nhắn tin hỏi giờ trống; chủ tiệm hoặc nhân viên trả lời khi rảnh. Đôi lúc khách phải chờ phản hồi, còn tiệm có thể ghi nhầm lịch, để trống một số khung giờ hoặc nhận hai khách cho cùng một nguồn lực.

Ý tưởng ban đầu là “làm ứng dụng đặt lịch”. Nhưng đó mới là một phương án giải pháp. Cần làm rõ:

- Khách muốn có lịch hẹn chắc chắn hay chỉ muốn được trả lời nhanh?
- Tiệm gặp vấn đề lớn nhất ở khâu nhận lịch, thay đổi lịch hay khách không đến?
- Ai có quyền xác nhận một khung giờ thực sự còn trống?
- Tiệm có sẵn sàng thay cách làm việc và trả tiền cho một công cụ không?
- Một công cụ mới có làm phát sinh thêm việc nhập liệu không?

## 2. Giá trị cho người dùng: kết quả tốt hơn trong một hoàn cảnh cụ thể

### 2.1. Bắt đầu từ vấn đề, không bắt đầu từ danh sách tính năng

Giá trị người dùng là lợi ích mà một người nhận được khi giải pháp giúp họ thực hiện việc cần làm tốt hơn so với lựa chọn hiện có, sau khi tính đến công sức, chi phí và rủi ro họ phải chịu.

Một cách diễn đạt ngắn gọn:

> Khi [hoàn cảnh], [nhóm người dùng] cần [việc cần làm] để đạt [kết quả]. Hiện họ dùng [cách thay thế] nhưng gặp [trở ngại cụ thể].

Áp dụng vào tình huống:

> Khi muốn cắt tóc sau giờ làm, khách cần biết khung giờ còn nhận khách và được xác nhận lịch để sắp xếp thời gian. Hiện họ nhắn tin cho tiệm nhưng phải chờ phản hồi và đôi khi không biết lịch đã được chốt hay chưa.

Cách mô tả này chưa khẳng định phải có ứng dụng, lịch tự động hay trí tuệ nhân tạo. Nhờ vậy, nhóm vẫn có thể cân nhắc một đường dẫn đặt lịch, một quy trình xác nhận đơn giản hoặc cải tiến ngay công cụ đang dùng.

| Phát biểu về tính năng | Kết quả người dùng cần kiểm tra |
|---|---|
| Có lịch dạng lưới | Khách tìm được khung giờ phù hợp và hiểu lịch nào đã được xác nhận |
| Có thông báo nhắc lịch | Khách nhớ lịch hoặc đổi lịch kịp thời khi không thể đến |
| Có nút đổi lịch | Khách thay đổi lịch với ít thao tác, không tạo ra hai lịch mâu thuẫn |
| Có trang quản lý cho nhân viên | Nhân viên biết lịch đúng tại thời điểm phục vụ mà không phải đối chiếu nhiều nơi |

### 2.2. Giá trị luôn có đối tượng và chi phí sử dụng

Không nên nói chung rằng “người dùng muốn tiện lợi”. Với cùng một giải pháp, các nhóm có thể nhận lợi ích và gánh chi phí khác nhau:

- **Khách đặt lịch:** giảm thời gian chờ, nhưng có thể không muốn tạo tài khoản.
- **Nhân viên nhận lịch:** bớt trả lời lặp lại, nhưng phải cập nhật các lượt khách đến trực tiếp.
- **Chủ tiệm:** muốn lịch đáng tin cậy, nhưng có thể phải đào tạo nhân viên và trả phí.

Người sử dụng, người trả tiền và người quyết định mua có thể là ba người khác nhau. Phải ghi rõ ai thuộc vai trò nào. Nếu người quyết định mua được lợi nhưng người dùng hằng ngày bị tăng việc, triển khai vẫn có thể thất bại.

Có thể dùng phép cân nhắc định tính sau, không phải một công thức đo lường chuẩn:

```text
Giá trị cảm nhận ≈ lợi ích đạt được
                 − tiền, thời gian, công sức, rủi ro và chi phí thay đổi
```

Một tính năng miễn phí vẫn có thể có “giá” quá cao nếu đòi hỏi cài ứng dụng, ghi nhớ mật khẩu hoặc nhập lại thông tin mỗi lần. Ngược lại, một công cụ có phí có thể đáng dùng nếu giải quyết được việc quan trọng một cách đáng tin cậy.

### 2.3. So sánh với lựa chọn hiện tại, kể cả không làm gì

Đối thủ của sản phẩm không chỉ là sản phẩm tương tự. Trong ví dụ, lựa chọn thay thế có thể là tin nhắn, gọi điện, sổ giấy, đến trực tiếp hoặc tiếp tục chấp nhận chờ đợi.

Nếu quy trình cũ đủ tốt cho một tiệm rất nhỏ, công cụ mới có thể không tạo thêm giá trị đáng kể. Đừng xem việc người dùng chưa chuyển đổi là bằng chứng họ “không hiểu sản phẩm”. Có thể lợi ích chưa vượt qua chi phí thay đổi, hoặc nhóm đang phục vụ sai phân khúc.

### 2.4. Phân biệt lời nói, hành vi và kết quả

Các bằng chứng có vai trò khác nhau:

- “Ý tưởng hay đấy” cho biết phản ứng với cách trình bày.
- Người dùng kể lại một lần gặp vấn đề cho biết bối cảnh và hệ quả.
- Quan sát họ tìm giờ trống trong quy trình hiện tại cho thấy trở ngại thực tế.
- Họ thử đặt lịch và hoàn thành được cho biết giải pháp có sử dụng được trong thử nghiệm đó.
- Họ quay lại sử dụng khi nhu cầu xuất hiện cho thấy giá trị lặp lại có thể tồn tại.

Không loại bằng chứng nào tự trả lời mọi câu hỏi. Người dùng hoàn thành tác vụ trong bản mẫu không chứng minh họ sẽ trả tiền; việc trả tiền một lần không chứng minh họ sẽ tiếp tục sử dụng lâu dài.

## 3. Giá trị kinh doanh: cơ chế để tiếp tục tạo và cung cấp giá trị

### 3.1. Không chỉ là doanh thu tức thời

Giá trị kinh doanh có thể đến từ tăng doanh thu, giảm chi phí có thể tránh được, tăng khả năng giữ chân khách hàng, giảm tổn thất, giảm rủi ro vận hành hoặc củng cố một năng lực chiến lược. Với một tổ chức phi lợi nhuận, giá trị có thể là phục vụ tốt hơn trong ngân sách và nguồn lực hữu hạn.

Tuy nhiên, “có ý nghĩa chiến lược” không nên trở thành nhãn để bỏ qua bằng chứng. Cần nêu rõ năng lực nào được tạo ra, cho mục tiêu nào, trong khoảng thời gian nào và dấu hiệu nào cho thấy hướng đi không còn hợp lý.

Đặc biệt, hãy nói rõ **kinh doanh của ai**. Trong sản phẩm đặt lịch:

- Tiệm là khách hàng trả phí tiềm năng; tiệm quan tâm lịch chính xác, chi phí nhân sự và khả năng sử dụng công suất phục vụ.
- Công ty cung cấp phần mềm quan tâm khả năng thu phí, chi phí hỗ trợ, duy trì dịch vụ và giữ chân các tiệm.

Lợi ích cho tiệm là một phần trong giá trị dành cho khách hàng của công ty phần mềm, không tự động trở thành lợi nhuận của công ty.

### 3.2. Nối kết quả người dùng với kết quả của tổ chức

Một chuỗi giả thuyết có thể là:

```text
Khách dễ đổi hoặc hủy lịch sớm
        ↓
Tiệm biết khung giờ trống sớm hơn
        ↓
Tiệm có cơ hội nhận khách khác
        ↓
Tiệm có thêm lợi ích kinh tế hoặc giảm lãng phí công suất
        ↓
Tiệm có thể sẵn sàng trả phí và tiếp tục dùng công cụ
```

Mỗi mũi tên là một giả thuyết, không phải quan hệ nhân quả đã được xác nhận. Khách hủy sớm hơn chưa chắc tiệm lấp được chỗ trống. Tiệm được lợi chưa chắc chọn trả tiền cho sản phẩm nếu có một lựa chọn khác rẻ hơn hoặc ít phiền hơn.

Khi lập luận giá trị kinh doanh, hãy hỏi:

1. Hành vi nào phải thay đổi để kết quả xuất hiện?
2. Ai thực hiện thay đổi đó và có động lực gì?
3. Tổ chức thu được giá trị bằng cơ chế nào?
4. Chi phí nào tăng theo số người dùng hoặc số giao dịch?
5. Khoảng thời gian nào đủ để nhìn thấy lợi ích và chi phí?

### 3.3. Tính cả chi phí phục vụ và chi phí cơ hội

Doanh thu tăng không đồng nghĩa lợi nhuận tăng. Công cụ có thể đòi hỏi gửi nhiều tin nhắn, hỗ trợ thủ công từng tiệm, xử lý tranh chấp lịch hoặc duy trì tích hợp phức tạp.

Ví dụ giả định với **một tiệm trong một tháng**:

| Khoản mục | Giá trị giả định |
|---|---:|
| Phí phần mềm thu được | 250.000 đồng |
| Chi phí gửi tin theo mức sử dụng | 40.000 đồng |
| Chi phí hỗ trợ biến đổi được phân bổ | 90.000 đồng |
| Phần còn lại sau hai khoản chi phí trên | 120.000 đồng |

Phép tính là `250.000 − 40.000 − 90.000 = 120.000 đồng`. Đây chỉ là phần còn lại sau các khoản chi phí được liệt kê, **không phải lợi nhuận đầy đủ**. Chưa tính các chi phí khác như phát triển, hạ tầng nền, thu hút khách hàng, quản trị hoặc thuế. Kết quả này chỉ hữu ích trong phạm vi giả định đã nêu.

Chi phí cơ hội cũng quan trọng: cùng một đội ngũ và thời gian, làm lịch tự động có thể khiến nhóm hoãn sửa lỗi mất lịch đang ảnh hưởng khách hiện tại. Quyết định sản phẩm là lựa chọn giữa các cách dùng nguồn lực, không phải chỉ chứng minh một ý tưởng có ích.

### 3.4. Tránh tạo doanh thu bằng cách phá giá trị người dùng

Ép người dùng nhận thông báo không liên quan, giấu lựa chọn hủy hoặc làm thao tác khó hiểu có thể làm một chỉ số ngắn hạn đẹp lên. Nhưng đó không phải bằng chứng về giá trị bền vững.

Khi đề xuất một cách tăng chuyển đổi hoặc doanh thu, kiểm tra đồng thời:

- Người dùng có hiểu điều họ đang đồng ý không?
- Kết quả có đúng với điều sản phẩm đã hứa không?
- Có làm tăng lỗi, khiếu nại, mất niềm tin hoặc gánh nặng cho nhóm khác không?
- Chỉ số có tăng vì thay đổi cách đếm hoặc loại bỏ trường hợp khó không?

Các giới hạn về sự minh bạch, an toàn và quyền riêng tư cần được coi là điều kiện thiết kế, không phải điểm trừ có thể bù bằng doanh thu.

## 4. Khả năng thực thi: từ xây được đến cung cấp được một cách ổn định

### 4.1. Các lớp khả thi cần xem xét

| Lớp cần đánh giá | Câu hỏi trong tình huống đặt lịch |
|---|---|
| Kỹ thuật | Hai yêu cầu đặt cùng một chỗ được xử lý thế nào? Dữ liệu lịch có nhất quán không? |
| Dữ liệu | Ai cập nhật giờ làm, thời lượng dịch vụ và lịch khách đến trực tiếp? Dữ liệu có đủ tin cậy không? |
| Quy trình vận hành | Ai xác nhận, ai sửa khi có nhầm lẫn và ai xử lý khi công cụ không hoạt động? |
| Con người và năng lực | Nhân viên có thể dùng công cụ trong lúc phục vụ không? Ai chịu trách nhiệm hỗ trợ? |
| Phụ thuộc | Giải pháp có lệ thuộc vào bên gửi tin, một hệ thống bên ngoài hoặc một người duy nhất không? |
| Ngân sách và thời gian | Có đủ nguồn lực để thử, ra mắt có kiểm soát và duy trì sau ra mắt không? |
| Tuân thủ, bảo mật và riêng tư | Thông tin nào thực sự cần thu thập? Ai được xem và sửa? Có cần chuyên gia xác nhận yêu cầu áp dụng không? |

Bài học này không dùng danh sách trên để kết luận một sản phẩm đã đáp ứng mọi yêu cầu pháp lý. Trong công việc thực tế, các yêu cầu cụ thể cần được xác minh với người có chuyên môn và đúng bối cảnh triển khai.

### 4.2. Khả thi luôn gắn với phạm vi và điều kiện

“Không làm được” thường quá rộng. Cần nói chính xác:

- Không làm được với chất lượng nào?
- Trong thời gian và ngân sách nào?
- Ở quy mô nào?
- Với mức hỗ trợ thủ công bao nhiêu?
- Phần nào đã kiểm chứng, phần nào còn là ước lượng?

Ví dụ, tự động xác nhận lịch cho mọi tiệm có thể chưa khả thi vì dữ liệu nguồn lực không đầy đủ. Nhưng thử ở một tiệm, một loại dịch vụ, nhân viên xác nhận thủ công có thể là cách học hợp lý.

Dù vậy, khả thi cho thử nghiệm chưa phải khả thi để mở rộng. Nếu mỗi tiệm cần một người hỗ trợ riêng, nhóm có thể học được về nhu cầu nhưng chưa có mô hình vận hành bền vững. Cần ghi rõ phần thủ công nào phục vụ việc học và phần nào phải được giải quyết trước khi mở rộng.

### 4.3. Rủi ro kỹ thuật và rủi ro sản phẩm không thay thế nhau

Một thử nghiệm kỹ thuật có thể chứng minh hệ thống ngăn được đặt trùng chỗ. Nó không chứng minh khách sẽ đổi thói quen đặt lịch. Ngược lại, khách rất muốn có lịch chính xác không chứng minh đội ngũ có thể đồng bộ dữ liệu từ mọi kênh.

Vì vậy, mỗi thử nghiệm cần có câu hỏi rõ ràng. Một bản trình diễn đẹp chỉ là bằng chứng về những điều nó thực sự kiểm tra, không phải bằng chứng chung rằng “ý tưởng đã được xác thực”.

## 5. Tìm giao điểm, không lấy trung bình để che rủi ro

Có thể nghĩ về ba góc nhìn như ba điều kiện cần cùng đạt một mức chấp nhận được cho phạm vi đã chọn:

```mermaid
flowchart TD
    A["Cơ hội và phạm vi dự kiến"] --> B["Kết quả có giá trị cho người dùng"]
    A --> C["Cơ chế tạo và thu giá trị cho tổ chức"]
    A --> D["Khả năng xây dựng, vận hành và duy trì"]
    B --> E{"Bằng chứng đủ cho quyết định và đạt điều kiện bắt buộc?"}
    C --> E
    D --> E
    E -->|Chưa đủ| F["Chọn rủi ro lớn và thiết kế phép thử"]
    F --> G["Thu bằng chứng và điều chỉnh phạm vi"]
    G --> A
    E -->|Đủ cho bước tiếp theo| H["Đầu tư có giới hạn và theo dõi chỉ số bảo vệ"]
    H --> I["Xem lại quyết định khi có dữ liệu mới"]
    I --> A
```

Điều đó không có nghĩa mọi cơ hội phải chắc chắn ngay từ đầu. Nhiệm vụ của nhóm là nhận diện điều chưa biết, giảm rủi ro quan trọng và điều chỉnh phạm vi theo bằng chứng.

### Khi thiếu một góc nhìn

| Tình huống | Hệ quả có thể xảy ra | Hướng xử lý ban đầu |
|---|---|---|
| Người dùng muốn, kỹ thuật làm được, nhưng chi phí phục vụ vượt khả năng thu giá trị | Sản phẩm có lượt dùng nhưng không thể duy trì | Kiểm chứng mô hình thu phí, giảm chi phí, thu hẹp phân khúc hoặc phạm vi |
| Tổ chức muốn doanh thu, đội ngũ xây được, nhưng người dùng không có vấn đề đủ lớn | Ra mắt xong ít người dùng hoặc nhanh rời bỏ | Quay lại hoàn cảnh, vấn đề và lựa chọn thay thế |
| Người dùng và tổ chức cùng có lợi, nhưng không thể giữ lịch chính xác | Thất hứa, tăng việc xử lý lỗi | Thử phạm vi nhỏ, thay quy trình hoặc cách giải quyết |
| Ba góc nhìn đều có vẻ tốt nhưng chỉ dựa vào ý kiến nội bộ | Cam kết đầu tư trên sự tự tin chưa có căn cứ | Chọn giả thuyết quan trọng để kiểm chứng trước |

### Phân biệt điều kiện bắt buộc và mức độ ưu tiên

Một điều kiện bắt buộc là thứ không được vi phạm trong phạm vi ra mắt, ví dụ: không xác nhận cùng một nguồn lực cho hai lịch xung đột. Một tiêu chí so sánh là thứ có thể đánh đổi, ví dụ: giao diện tùy biến theo màu tiệm.

Không nên cộng điểm cao về doanh thu để bù cho việc giải pháp không thể giữ lời hứa cốt lõi. Bảng điểm hỗ trợ đối thoại, không thay thế phán đoán. Nếu dùng điểm, cần kèm căn cứ, độ tin cậy và điều kiện loại trừ; không coi chênh lệch một điểm chủ quan là sự chính xác toán học.

## 6. Một quy trình phân tích cơ hội trước khi đưa vào lộ trình

### Bước 1: Viết cơ hội dưới dạng vấn đề và kết quả

Thay vì “quý này ra mắt chức năng nhắc lịch”, hãy viết:

> Giúp khách của nhóm tiệm thử nghiệm nhớ hoặc thay đổi lịch kịp thời, đồng thời giảm công việc theo dõi lịch cho nhân viên.

Phát biểu này cho phép so sánh nhiều cách giải quyết và tránh đồng nhất thành công với việc phát hành đúng một tính năng.

### Bước 2: Vẽ bản đồ người liên quan

Xác định người dùng trực tiếp, người hưởng lợi, người trả tiền, người quyết định, người vận hành và người có quyền chặn triển khai. Với mỗi nhóm, ghi lợi ích, công việc mới và rủi ro phải chịu.

Trong tình huống đặt lịch, nếu chỉ phỏng vấn chủ tiệm mà không quan sát nhân viên nhận lịch, nhóm có thể bỏ sót việc nhân viên vẫn phải nhập các lịch từ điện thoại và khách đến trực tiếp.

### Bước 3: Lập các giả thuyết riêng biệt

| Loại | Giả thuyết mẫu | Bằng chứng còn thiếu |
|---|---|---|
| Người dùng | Khách bỏ lỡ lịch một phần vì quên và sẽ dùng lời nhắc | Hoàn cảnh bỏ lỡ thực tế, khả năng tiếp nhận và hành động sau lời nhắc |
| Kinh doanh của tiệm | Biết lịch hủy sớm giúp sử dụng lại khung giờ | Tần suất tiệm thực sự nhận được khách khác vào giờ trống |
| Kinh doanh của nhà cung cấp | Tiệm nhận đủ lợi ích để trả phí phù hợp chi phí phục vụ | Hành vi trả phí và tiếp tục sử dụng, không chỉ lời hứa |
| Thực thi | Nhân viên có thể giữ dữ liệu lịch đúng mà không tăng việc quá mức | Quan sát thao tác và thời gian xử lý trong ca làm thực tế |

Một vấn đề xảy ra không có nghĩa nguyên nhân đã rõ. Khách không đến có thể vì quên, bận đột xuất, không hiểu lịch đã xác nhận hoặc đã đặt ở nơi khác. Gửi nhắc lịch chỉ tác động được tới một số nguyên nhân.

### Bước 4: Chọn điều chưa biết đáng kiểm chứng trước

Ưu tiên giả thuyết mà nếu sai, kế hoạch sẽ thay đổi đáng kể. Xét đồng thời:

- Mức ảnh hưởng của giả thuyết lên quyết định.
- Mức thiếu chắc chắn hiện tại.
- Chi phí và thời gian để có bằng chứng hữu ích.
- Mức rủi ro hoặc tác động tới người tham gia thử nghiệm.

Nếu không thể lấy được dữ liệu lịch đủ tin cậy, tối ưu câu chữ thông báo chưa phải việc cần làm đầu tiên. Nếu lịch đã tin cậy nhưng khách không thấy lời nhắc, có thể cần kiểm tra kênh tiếp nhận trước khi xây hệ thống tự động phức tạp.

### Bước 5: Thiết kế phép thử đủ nhỏ nhưng trả lời đúng câu hỏi

Ví dụ có thể kết hợp:

- Quan sát cách nhân viên nhận và thay lịch để hiểu quy trình hiện tại.
- Thử bản mẫu với khách để xem họ có hiểu trạng thái “chờ xác nhận” và “đã xác nhận” không.
- Thử vận hành có giới hạn tại một tiệm với quy trình hỗ trợ rõ ràng.
- Thử kỹ thuật cho tình huống nhiều người chọn cùng một khung giờ.
- Đề nghị một gói dùng thử có điều kiện và bước trả phí minh bạch để học về khả năng thu giá trị.

Đừng yêu cầu một phép thử trả lời tất cả. Trước khi thử, ghi cách thu thập dữ liệu, phạm vi, thời gian, tiêu chí tiếp tục hoặc dừng và cách xử lý khi thử nghiệm gây nhầm lịch. Không thu thêm dữ liệu cá nhân chỉ vì có thể thu được.

### Bước 6: Ra quyết định theo bằng chứng, kèm điều kiện

Kết quả có thể là tiếp tục đầu tư, đổi giải pháp, thu hẹp phân khúc, chạy thêm một phép thử hoặc dừng. “Cần học thêm” chỉ hữu ích khi nói rõ điều gì còn thiếu và bằng chứng mới sẽ làm thay đổi quyết định thế nào.

Một lộ trình tốt thể hiện các kết quả và rủi ro cần giải quyết theo thứ tự. Nó không nên biến mọi giả thuyết chưa kiểm chứng thành ngày giao tính năng chắc chắn.

## 7. Đo ba góc nhìn mà không đánh đồng chỉ số với giá trị

### 7.1. Chọn một nhóm chỉ số liên kết

| Vai trò của chỉ số | Ví dụ trong công cụ đặt lịch | Điều cần định nghĩa |
|---|---|---|
| Kết quả người dùng | Thời gian từ khi yêu cầu đến khi nhận xác nhận | Bắt đầu và kết thúc ở đâu; chỉ tính lịch nào; có bỏ sót yêu cầu thất bại không |
| Kết quả cho tiệm | Tỷ lệ khách không đến; số giờ trống được lấp sau hủy | Thế nào là không đến, hủy và đổi lịch; mẫu số và kỳ quan sát |
| Kết quả cho nhà cung cấp | Tiệm tiếp tục trả phí; chi phí hỗ trợ mỗi tiệm | Theo nhóm khách nào, trong bao lâu, gồm những khoản chi phí nào |
| Tín hiệu thực thi | Tỷ lệ lịch sai; phút xử lý thủ công mỗi lịch | Lỗi nào được ghi nhận, nguồn phát hiện và trách nhiệm khắc phục |
| Chỉ số bảo vệ | Khiếu nại, yêu cầu dừng thông báo, lịch bị xác nhận trùng | Ngưỡng nào yêu cầu xem lại hoặc dừng thử nghiệm |

Chỉ số bảo vệ giúp tránh cải thiện một mặt bằng cách gây hại ở mặt khác. Ví dụ, tốc độ xác nhận không phải thành công nếu nhân viên xác nhận nhanh nhưng sai nguồn lực.

### 7.2. Dùng đúng mẫu số và kỳ so sánh

Ví dụ minh họa: trước thử nghiệm, có 20 lịch không đến trong 100 lịch đã xác nhận thuộc kỳ quan sát; trong thử nghiệm có 12 lịch không đến trong 100 lịch đã xác nhận thuộc kỳ quan sát khác.

- Tỷ lệ trước: `20 / 100 = 20%`.
- Tỷ lệ trong thử nghiệm: `12 / 100 = 12%`.
- Chênh lệch tuyệt đối: giảm **8 điểm phần trăm**.
- Mức giảm tương đối so với ban đầu: `(20% − 12%) / 20% = 40%`.

Không nói “giảm 8%” nếu muốn diễn đạt chênh lệch từ 20% xuống 12%. Cũng chưa thể khẳng định lời nhắc gây ra toàn bộ thay đổi: nhóm khách, ngày trong tuần, lượng khách, cách ghi nhận hoặc nhân viên có thể khác nhau. So sánh trước–sau là một tín hiệu để điều tra tiếp; nó không tự loại bỏ các yếu tố gây nhiễu.

Ngay cả khi mức giảm là thật, chưa thể suy ra tám lịch được cứu tương đương tám lượt doanh thu tăng thêm. Cần xem thời gian quan sát, các lượt dời lịch, khung giờ được lấp và chi phí phát sinh. Không đếm cùng một lợi ích nhiều lần dưới các tên khác nhau.

### 7.3. Giữ số liệu gắn với phân khúc

Một số tiệm có thể rất hợp với giải pháp vì nhận lịch thường xuyên; số khác chủ yếu phục vụ khách đến trực tiếp. Số trung bình của cả hai nhóm có thể che mất khác biệt quan trọng.

Khi báo cáo, ghi rõ ai được đưa vào mẫu, ai không, tỷ lệ có dữ liệu đầy đủ và giới hạn suy rộng. Chỉ mở rộng kết luận khi có cơ sở, không biến một thử nghiệm nhỏ thuận lợi thành lời khẳng định về toàn thị trường.

## 8. Mẫu ghi quyết định sản phẩm ngắn gọn

Có thể dùng cấu trúc dưới đây để trao đổi giữa quản lý sản phẩm, thiết kế, kỹ thuật, vận hành và người chịu trách nhiệm kinh doanh:

```text
Cơ hội:
Nhóm người dùng và hoàn cảnh:
Cách họ đang giải quyết:
Kết quả mong muốn cho người dùng:
Cơ chế tạo giá trị cho tổ chức:
Giải pháp/phạm vi đang cân nhắc:
Điều kiện bắt buộc trước khi ra mắt:
Giả thuyết quan trọng nhất còn chưa rõ:
Bằng chứng đã có và giới hạn:
Phép thử tiếp theo:
Chỉ số kết quả và chỉ số bảo vệ:
Quyết định hiện tại, người phụ trách và thời điểm xem lại:
```

Ví dụ cách ghi quyết định, chưa phải kết luận đầu tư:

> Thử quy trình xác nhận lịch và nhắc lịch trong phạm vi một tiệm trước khi cam kết đặt lịch tự động. Cần kiểm tra việc cập nhật lịch từ các kênh hiện có và gánh nặng nhập liệu của nhân viên. Chỉ cân nhắc mở rộng sau khi có bằng chứng lịch đủ chính xác, khách hiểu trạng thái xác nhận và chi phí phục vụ phù hợp với khả năng thu phí. Nếu việc nhập liệu làm quy trình chậm hơn, xem lại cách tích hợp hoặc thu hẹp phạm vi thay vì chỉ thêm hướng dẫn sử dụng.

Người quản lý sản phẩm chịu trách nhiệm làm rõ vấn đề và kết nối các góc nhìn, nhưng không tự thay chuyên gia kỹ thuật, vận hành hay kinh doanh. Một quyết định tốt ghi được cả ý kiến chưa đồng thuận và bằng chứng cần có để giải quyết chúng.

## Sản phẩm mẫu: hồ sơ quyết định cho thử nghiệm lịch hẹn

### Đầu vào và phạm vi

Đây là một **ca giả định độc lập**, dùng số liệu mô phỏng để luyện ra quyết định, không phải kết quả nghiên cứu thực tế và không cộng với các ví dụ số liệu ở trên. Một tiệm có một ghế và một nhân viên cung cấp dịch vụ 30 phút. Khách đặt qua tin nhắn hoặc đến trực tiếp. Chủ tiệm muốn “tự động xác nhận mọi lịch”; nhóm chưa biết khách có chấp nhận cách đặt mới hoặc tiệm có trả phí hay không.

Nhóm chọn thử **sổ lịch chung và xác nhận thủ công trong năm ngày**, thay vì xây ứng dụng. Nhân viên cập nhật mọi kênh vào cùng nguồn lịch; khách chỉ nhận trạng thái đã xác nhận sau bước kiểm tra của nhân viên. Bản ghi phục vụ phép thử gồm mã yêu cầu, khung giờ, trạng thái, mốc thời gian xử lý, phút công việc và thông tin liên hệ cần thiết; kết quả kiểm tra hiểu trạng thái chỉ gắn với mã yêu cầu, không thêm hồ sơ cá nhân. Chỉ người phụ trách được truy cập thông tin liên hệ; không dùng dữ liệu thử nghiệm cho tiếp thị ngoài phạm vi đã thông báo.

### Đầu ra hoàn chỉnh: bản quyết định và quy tắc nghiệm thu

| Thành phần hồ sơ | Nội dung đã chốt cho phép thử |
|---|---|
| Cơ hội | Giúp khách biết lịch đã chốt hay chưa và giảm việc trao đổi lặp lại, không mặc định phải cài ứng dụng |
| Vai trò | Khách dùng luồng yêu cầu; nhân viên cập nhật và xác nhận; chủ tiệm quyết định mua; quản lý sản phẩm tổng hợp bằng chứng |
| Giả thuyết người dùng | Khách phân biệt được “chờ xác nhận” với “đã xác nhận” và không phải hỏi lại trạng thái |
| Giả thuyết kinh doanh | Lợi ích cho tiệm đủ để cân nhắc trả phí; nhà cung cấp có thể phục vụ với chi phí phù hợp. Cả hai còn cần kiểm chứng |
| Giả thuyết thực thi | Nhân viên duy trì được một nguồn lịch chung mà không bỏ sót lịch từ kênh khác |
| Điều kiện bắt buộc | Không xác nhận hai lịch có khoảng thời gian giao nhau cho cùng ghế; chỉ cần một trường hợp là dừng nhận yêu cầu mới qua phép thử để xử lý |
| Cách ghi dữ liệu | Mỗi yêu cầu có mã, thời điểm nhận, thời điểm phản hồi đầu tiên, trạng thái cuối kỳ; ghi riêng phút cập nhật, xác nhận và sửa lỗi |
| Phạm vi | Một tiệm, một ghế, một loại dịch vụ 30 phút, năm ngày; chưa tự động xác nhận, chưa mở rộng sang tiệm khác |
| Người chịu trách nhiệm | Nhân viên kiểm tra lịch và xử lý lỗi; chủ tiệm quyết định tạm dừng vận hành; quản lý sản phẩm chủ trì xem lại sau năm ngày hoặc ngay khi vi phạm điều kiện bắt buộc |

Các tiêu chí dưới đây là **ngưỡng học tập do nhóm trong tình huống tự đặt trước**, không phải chuẩn ngành. Mỗi tiêu chí có nguồn kiểm tra rõ ràng:

| Góc nhìn | Tiêu chí cho bước học tiếp | Kết quả mô phỏng và cách đọc |
|---|---|---|
| Người dùng | Ít nhất 90% người gửi yêu cầu phân biệt đúng hai trạng thái trong câu hỏi kiểm tra sau phản hồi | 19/20 người trả lời đúng, tương đương 95%; có tín hiệu về mức dễ hiểu, chưa chứng minh sẽ quay lại |
| Người dùng | Ít nhất 90% yêu cầu được phản hồi lần đầu trong 30 phút, kể cả phản hồi từ chối hoặc đang chờ | 18/20 yêu cầu đạt, tương đương 90%; tốc độ phản hồi không đồng nghĩa lịch đã được xác nhận |
| Thực thi | Tổng công xử lý, gồm cập nhật và sửa lỗi, không quá năm phút mỗi yêu cầu | 80 phút/20 yêu cầu = bốn phút/yêu cầu; vẫn phải theo dõi lúc đông khách |
| Chỉ số bảo vệ | Không có lịch xác nhận trùng ghế và thời gian | Có một cặp lịch trùng được phát hiện trong 14 lịch đã xác nhận; vi phạm điều kiện bắt buộc, không được lấy các chỉ số tốt khác bù lại |
| Kinh doanh | Có bằng chứng trả phí và ước tính chi phí phục vụ theo cùng phạm vi trước khi quyết định mở rộng | Chưa thử trả phí và chưa có ước tính đủ chi phí; ghi “chưa biết”, không suy ra từ 95% hiểu trạng thái |

Tại lúc chốt kỳ, 20 yêu cầu gồm **14 đã xác nhận, bốn từ chối do không có giờ phù hợp và hai đang chờ khách trả lời**. Hai yêu cầu đang chờ vẫn nằm trong mẫu số đo phản hồi; không coi đó là lịch đã xác nhận để làm đẹp kết quả. Nhóm lưu riêng sự cố trùng lịch cùng nguyên nhân và cách giải quyết, không xóa dấu vết sau khi sửa.

**Bộ quy tắc Given–When–Then dùng để nghiệm thu quy trình:**

| Tình huống | Given: điều kiện ban đầu | When: sự kiện | Then: kết quả bắt buộc |
|---|---|---|---|
| Luồng bình thường | Giờ làm và các lịch từ mọi kênh đã cập nhật, khoảng 10:00–10:30 còn trống | Nhân viên kiểm tra yêu cầu 30 phút tại 10:00 | Ghi lịch vào nguồn chung rồi gửi trạng thái đã xác nhận và thời gian cụ thể cho khách |
| Cạnh tranh cùng nguồn lực | Khoảng 10:00–10:30 đã có lịch xác nhận | Một khách khác cũng yêu cầu 10:00 | Không xác nhận lịch thứ hai; phản hồi không còn chỗ, chỉ chốt giờ khác sau khi khách đồng ý và đã kiểm tra lại |
| Không xem được nguồn lịch | Nhân viên không truy cập được sổ lịch chung | Có yêu cầu mới | Giữ trạng thái chờ, nói rõ chưa xác nhận; phục hồi và đối chiếu dữ liệu trước khi chốt, không hứa chỗ dựa vào trí nhớ |
| Đổi lịch | Khách có lịch đã xác nhận và muốn chuyển giờ | Nhân viên xử lý yêu cầu đổi | Kiểm tra giờ mới và lấy đồng ý của khách, rồi thay thế lịch cũ bằng lịch mới trong cùng lượt cập nhật; nếu không hoàn tất được thì giữ lịch cũ và thông báo chưa đổi thành công, không để lại hai lịch xác nhận |

**Kết luận cuối kỳ:** tạm dừng nhận yêu cầu mới qua phép thử do phát hiện xác nhận trùng, xử lý các lịch bị ảnh hưởng với khách và đối chiếu toàn bộ lịch đang có. Giữ kênh liên hệ hiện tại để tiếp nhận nhu cầu mà chưa hứa lịch mới khi chưa kiểm tra. Chưa phê duyệt xây ứng dụng hoặc mở rộng. Trước khi thử lại, nhân viên và chủ tiệm phải diễn tập đạt cả bốn quy tắc trên, kể cả nhận hai yêu cầu cùng giờ; quản lý sản phẩm ghi bằng chứng khắc phục và tổ chức xem lại sau đợt thử tiếp theo. Việc thử lại cũng chưa thay thế phép thử trả phí.

### Vì sao thiết kế như vậy?

1. **Thu hẹp phạm vi để học đúng câu hỏi:** một ghế và một dịch vụ giúp phát hiện lỗi cập nhật đa kênh; chưa cần đầu tư tự động hóa để kiểm tra thói quen và lời hứa xác nhận.
2. **Đo từng mắt xích riêng:** hiểu trạng thái, tốc độ phản hồi, công xử lý và trả phí có nguồn bằng chứng khác nhau. Nhờ vậy không dùng một kết quả thuận lợi để tuyên bố cả ba góc nhìn đã đạt.
3. **Đặt điều kiện loại trừ trước khi xem số:** một cặp lịch trùng đủ để dừng nhận thêm yêu cầu, vì tốc độ và chi phí tốt không sửa được việc thất hứa về chỗ phục vụ.
4. **Thiết kế cả nhánh ngoại lệ:** trạng thái chờ khi mất nguồn lịch và giữ lịch cũ khi đổi không thành công giúp tránh cam kết vượt khả năng cung cấp. Hồ sơ vẫn ghi lại lỗi để quyết định sau dựa trên thực tế, không chỉ trên các lượt thành công.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| “Khách thích ý tưởng, vậy phải xây ứng dụng” | Nhầm phản ứng với hành vi; bỏ qua công sức cài đặt và cách thay thế đang dùng | Sai: lấy lời khen làm tiêu chí đầu tư. Đúng: quan sát một lần đặt lịch gần nhất rồi thử một cách đặt không cần cài ứng dụng để kiểm tra hành vi |
| “Tiệm tiết kiệm thời gian nên công ty phần mềm chắc chắn có lãi” | Trộn giá trị cho khách hàng với giá trị thu được của nhà cung cấp; bỏ sót khả năng thu phí và chi phí hỗ trợ | Ghi riêng kết quả cho tiệm, giá tiệm thực sự trả và chi phí phục vụ; gọi phần còn lại sau vài khoản chi phí đúng tên, không gọi là lợi nhuận đầy đủ |
| Bản trình diễn chạy được nên xác nhận lịch tự động ở mọi tiệm | Chỉ thử luồng thuận lợi, chưa thử dữ liệu đa kênh, vận hành và lỗi nguồn lực | Giới hạn một tiệm; diễn tập hai yêu cầu cùng giờ và mất nguồn lịch; chỉ mở rộng sau khi ghi được bằng chứng giữ lịch chính xác |
| Cộng điểm doanh thu cao để bỏ qua xác nhận trùng | Nhầm tiêu chí có thể đánh đổi với điều kiện bắt buộc; sản phẩm ra mắt nhưng không giữ lời hứa | Tách điều kiện loại trừ khỏi bảng xếp hạng. Có lịch trùng thì dừng nhận yêu cầu mới qua phép thử, sửa nguyên nhân và kiểm tra lại trước khi tiếp tục |
| Báo tỷ lệ không đến từ 20% xuống 12% là “giảm 8%, chắc nhờ nhắc lịch” | Trộn điểm phần trăm với phần trăm tương đối và suy nhân quả từ trước–sau | Viết giảm tám điểm phần trăm, tương đối 40%; ghi mẫu số, kỳ đo và các thay đổi khác; kiểm tra nhóm so sánh phù hợp trước khi kết luận tác động |
| Chỉ tính thời gian trả lời tin, bỏ phút nhập và sửa lịch | Dời công việc sang bước khác rồi báo thành tiết kiệm; nhân viên thực tế tăng tải | Đo tổng phút cho nhận, nhập, xác nhận và sửa lỗi trên mỗi yêu cầu; tính cả yêu cầu thất bại, đối chiếu khối lượng theo kênh |

## Bài thực hành

Các bài độc lập với nhau và với sản phẩm mẫu. Số liệu trong mỗi bài chỉ dùng cho bài đó; không gộp thành một bộ kết quả thực nghiệm.

### Bài 1. Tách tính năng, giá trị và bằng chứng

Đầu vào: nhóm đề xuất “cho khách lưu năm tiệm yêu thích”. Hai khách được hỏi nói “nghe tiện”, nhưng chưa có quan sát về cách họ chọn tiệm. Chủ tiệm muốn tăng khách quay lại; kỹ sư cho biết có thể làm bản mẫu trong hai ngày, chưa ước lượng vận hành thực tế.

Đầu ra: viết một câu vấn đề trung lập về giải pháp; lập bảng ba góc nhìn, mỗi dòng có một giả thuyết và một bằng chứng còn cần thu. Chỉ ra kết luận nào hiện chưa được phép đưa ra từ hai lời khen và ước lượng bản mẫu.

### Bài 2. Tính giá trị thu được trong đúng phạm vi

Đầu vào giả định cho một tiệm/tháng: nhà cung cấp thu 300.000 đồng phí, tốn 50.000 đồng gửi tin và 100.000 đồng hỗ trợ biến đổi. Nếu số yêu cầu hỗ trợ tăng, khoản hỗ trợ thành 180.000 đồng, các khoản khác giữ nguyên. Chưa có số liệu phát triển, thu hút khách hàng và hạ tầng nền.

Đầu ra: tính phần còn lại sau hai khoản chi phí ở cả hai trường hợp; nêu số tiền thay đổi và giải thích vì sao chưa gọi đó là lợi nhuận đầy đủ. Đề xuất một bằng chứng về giá trị người dùng và một dữ liệu chi phí cần có trước quyết định mở rộng.

### Bài 3. Xử lý điều kiện bắt buộc và ngoại lệ

Đầu vào: một ghế có lịch đã xác nhận 14:00–14:30. Một khách khác yêu cầu cùng giờ; nhân viên không xem được nguồn lịch vì mất kết nối. Quy định thử nghiệm là không xác nhận trùng; nhóm muốn giảm thời gian phản hồi. Khách thứ hai chỉ chấp nhận giờ khác nếu được hỏi trước.

Đầu ra: viết ba quy tắc Given–When–Then cho yêu cầu thứ hai, khi kết nối phục hồi và khi khách không đồng ý giờ thay thế. Nêu hai chỉ số bảo vệ và giải thích vì sao chỉ số tốc độ không cho phép bỏ kiểm tra chỗ trống.

### Bài 4. Thiết kế phép thử và ghi quyết định tổng hợp

Đề bài:

Dùng tình huống giả định sau, độc lập với các số liệu minh họa ở phần trước:

Một tiệm muốn giảm thời gian trả lời tin nhắn đặt lịch. Mỗi ngày nhân viên dành khoảng 45 phút cho việc này. Chủ tiệm đề nghị làm ngay ứng dụng riêng cho khách. Nhân viên cho biết nhiều lịch còn đến từ điện thoại và khách ghé trực tiếp; họ chưa có thói quen ghi tất cả vào một nơi. Một số khách nói muốn biết nhanh giờ trống, nhưng nhóm chưa quan sát họ đặt lịch và chưa kiểm chứng việc họ sẵn sàng cài ứng dụng.

Chưa có dữ liệu đáng tin cậy về mức thu phí chấp nhận được, chi phí phục vụ hoặc số lượng lịch bị nhầm.

Thực hiện các yêu cầu:

1. Viết lại cơ hội mà không mặc định phải làm ứng dụng riêng.
2. Xác định người dùng trực tiếp, người trả tiền và người vận hành.
3. Nêu một giả thuyết quan trọng cho mỗi góc nhìn: người dùng, kinh doanh và thực thi.
4. Chọn một giả thuyết kiểm tra trước, giải thích vì sao.
5. Đề xuất một phép thử, một chỉ số kết quả và ít nhất hai chỉ số bảo vệ.
6. Nêu dữ liệu nào còn thiếu để quyết định đầu tư lớn. Không tự điền số liệu còn thiếu thành sự thật.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 và lý do lựa chọn</summary>

**Bài 1.** Một câu vấn đề khả dĩ: “Khi muốn đặt lần tiếp theo, khách cần tìm lại tiệm phù hợp để chốt lịch mà không phải lặp lại toàn bộ việc tìm kiếm.” Đây là giả thuyết vấn đề, cần kiểm tra chứ chưa phải dữ kiện từ đề.

| Góc nhìn | Giả thuyết cần kiểm tra | Bằng chứng cần thu |
|---|---|---|
| Người dùng | Khách gặp trở ngại đáng kể khi tìm lại tiệm | Quan sát cách tìm lại một tiệm từng dùng, các lần không tìm được và lựa chọn thay thế |
| Kinh doanh | Giải quyết trở ngại này làm khách quay lại và tạo giá trị mà tiệm sẵn sàng trả phí | Hành vi đặt lại, cơ chế thu phí, chi phí phục vụ và kết quả cho tiệm |
| Thực thi | Có thể lưu và hiển thị danh sách đúng, quản lý được dữ liệu khi tiệm thay đổi | Thử bản mẫu, kiểm tra cập nhật dữ liệu và ước tính vận hành trong phạm vi xác định |

Hai lời khen chưa chứng minh khách sẽ dùng hoặc trả tiền; hai ngày làm bản mẫu chưa chứng minh khả thi khi vận hành. Tách các kết luận này giúp chọn đúng phép thử thay vì xây theo phản ứng tích cực.

**Bài 2.** Trường hợp đầu: `300.000 − 50.000 − 100.000 = 150.000 đồng/tiệm/tháng`. Khi hỗ trợ tăng: `300.000 − 50.000 − 180.000 = 70.000 đồng/tiệm/tháng`. Phần còn lại giảm 80.000 đồng, vì toàn bộ biến động là chi phí hỗ trợ tăng. Đây chưa phải lợi nhuận đầy đủ do thiếu các khoản chi phí đã nêu. Có thể thu bằng chứng khách thực sự đặt lại hoặc giảm công xử lý của tiệm, đồng thời đo chi phí hỗ trợ theo quy mô và các khoản hạ tầng còn thiếu. Phần còn lại dương không tự chứng minh người dùng nhận giá trị hoặc mô hình có thể mở rộng.

**Bài 3.** Ba quy tắc phù hợp:

1. Given không xem được nguồn lịch và có yêu cầu 14:00, When nhân viên nhận yêu cầu thứ hai, Then chỉ phản hồi “chờ xác nhận”, không xác nhận bằng trí nhớ. Cách này giữ ranh giới giữa trả lời nhanh với hứa chỗ.
2. Given kết nối đã phục hồi và 14:00–14:30 đã có lịch, When nhân viên đối chiếu nguồn lịch, Then từ chối giờ đó, hỏi khách về giờ khác và chỉ chốt sau khi có đồng ý cùng kiểm tra mới. Khôi phục truy cập không làm chỗ đã kín trở thành trống.
3. Given khách không đồng ý giờ thay thế, When nhân viên kết thúc trao đổi, Then ghi yêu cầu không được đáp ứng, không tạo lịch mới và không đổi lịch khách đầu tiên. Kết quả từ chối vẫn phải nằm trong dữ liệu yêu cầu.

Theo dõi số lịch xác nhận trùng và số yêu cầu đang chờ chưa được xử lý; quy định người phụ trách xem lại hàng chờ, ngưỡng chờ theo phạm vi thử và ngưỡng trùng bằng không trước khi thử. Không thể đổi sự chắc chắn của lịch lấy tốc độ, vì đó là lời hứa cốt lõi và điều kiện bắt buộc.

**Bài 4.**

Có nhiều đáp án phù hợp. Một cách tiếp cận là:

- **Cơ hội:** giúp khách biết và chốt được lịch phù hợp với ít thời gian chờ, đồng thời giảm công việc trao đổi lặp lại cho nhân viên.
- **Vai trò:** khách cần đặt lịch; chủ tiệm quyết định và có thể trả tiền; nhân viên cập nhật, xác nhận và xử lý thay đổi. Chủ tiệm cũng có thể trực tiếp vận hành, nhưng cần xác minh thay vì mặc định.
- **Giả thuyết người dùng:** khách sẽ sử dụng một cách xem hoặc yêu cầu lịch mới nếu không làm tăng đáng kể công sức đặt lịch.
- **Giả thuyết kinh doanh:** phần thời gian giảm được và các lợi ích khác đủ lớn để tiệm chấp nhận trả phí, sau khi tính cả chi phí thay đổi quy trình.
- **Giả thuyết thực thi:** có thể duy trì một nguồn lịch đủ tin cậy dù lịch đến từ nhiều kênh.
- **Ưu tiên kiểm chứng khả dĩ:** kiểm tra tính tin cậy của quy trình cập nhật lịch vì lịch sai có thể phá lời hứa cốt lõi. Đồng thời, có thể quan sát khách để xác định nhu cầu mà chưa xây ứng dụng.
- **Phép thử:** thử một sổ lịch chung và quy trình xác nhận giới hạn ở một phạm vi nhỏ, có người phụ trách và cách phục hồi khi sai. Đây là phép thử quy trình, chưa chứng minh khách sẽ cài ứng dụng hay tiệm sẽ trả tiền.
- **Chỉ số kết quả:** tổng phút nhân viên thực sự xử lý đặt lịch mỗi ngày, gồm cả thời gian cập nhật và sửa lỗi, đối chiếu thêm số yêu cầu đặt lịch để tránh kết luận từ ngày ít khách.
- **Chỉ số bảo vệ:** số lịch sai hoặc trùng; thời gian khách chờ được xác nhận; số yêu cầu bị bỏ sót. Nhóm cần xác định trước mức chấp nhận và cách dừng hoặc quay lại quy trình cũ.
- **Dữ liệu còn thiếu:** khối lượng yêu cầu theo kênh, nguyên nhân phải trao đổi nhiều lần, lịch sai hiện tại, thời gian cập nhật mới, hành vi khách, mức sẵn sàng trả phí và chi phí phục vụ.

Không lấy 45 phút làm toàn bộ “thời gian sẽ tiết kiệm”. Đó là thời gian hiện tại được nêu trong đề, chưa phải mức tiết kiệm đã được chứng minh. Một giải pháp có thể chỉ giảm một phần, hoặc chuyển thời gian từ trả lời tin nhắn sang cập nhật dữ liệu.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao “có nút đổi lịch” chưa phải là phát biểu giá trị người dùng?
2. Người dùng trực tiếp, người trả tiền và người vận hành khác nhau thì việc kiểm chứng cần thay đổi thế nào?
3. Một sản phẩm miễn phí có thể tạo giá trị thấp hơn công cụ có phí trong điều kiện nào?
4. Nếu doanh thu tăng nhưng chi phí phục vụ tăng nhanh hơn, có thể kết luận gì về giá trị kinh doanh?
5. Một kiểm thử kỹ thuật không có lỗi đặt trùng chứng minh được gì và chưa chứng minh được gì?
6. Tại sao cần phân biệt “chưa có bằng chứng” với “giả thuyết đã bị bác bỏ” khi quyết định lộ trình?

<details>
<summary>Mở đáp án Câu hỏi 1–6</summary>

1. Đó là mô tả chức năng. Phát biểu giá trị phải nêu ai, hoàn cảnh và kết quả tốt hơn, chẳng hạn khách đổi được lịch mà không phải gọi nhiều lần hoặc tạo hai lịch mâu thuẫn; cần kiểm chứng kết quả ấy.
2. Cần thu bằng chứng riêng từ từng vai trò và kiểm tra chi phí họ gánh. Chủ tiệm đồng ý mua chưa chứng minh nhân viên cập nhật được lịch hoặc khách chịu dùng luồng mới; việc triển khai phụ thuộc cả chuỗi.
3. Khi bản miễn phí làm người dùng tốn nhiều thời gian, nhập lại dữ liệu hoặc chịu rủi ro, tổng chi phí thay đổi có thể vượt lợi ích. Giá tiền chỉ là một phần chi phí sử dụng, nên phải so kết quả ròng với lựa chọn hiện tại.
4. Chưa thể gọi là thành công bền vững. Cần xem khoản còn lại sau chi phí trong cùng phạm vi và nguyên nhân tăng chi phí, vì tăng doanh thu có thể đi kèm giảm khả năng duy trì dịch vụ.
5. Nó cung cấp bằng chứng ngăn trùng cho điều kiện đã kiểm thử. Chưa chứng minh dữ liệu đa kênh luôn đúng, nhân viên vận hành được, khách muốn dùng hay tiệm sẽ trả phí; mỗi câu hỏi cần phép thử phù hợp.
6. Chưa đo đúng hành vi hoặc chưa đủ dữ liệu là trạng thái chưa biết; một phép thử phù hợp cho kết quả ngược giả thuyết mới là bằng chứng chống lại nó trong phạm vi đó. Phân biệt hai trạng thái giúp chọn học thêm hay đổi hướng, không coi mọi khoảng trống là thất bại hoặc mặc định đã đạt.

</details>

## Checklist nghiệm thu

- [ ] Phát biểu cơ hội nêu rõ nhóm người dùng, hoàn cảnh, kết quả mong muốn và lựa chọn hiện tại, không mặc định một tính năng.
- [ ] Xác định riêng người dùng, người trả tiền, người quyết định và người vận hành; ghi vai trò nào chưa được xác minh.
- [ ] Mỗi góc nhìn có ít nhất một giả thuyết kiểm chứng được, bằng chứng hiện có và giới hạn của bằng chứng.
- [ ] Nêu rõ giá trị kinh doanh của tiệm hay nhà cung cấp; tính thu và chi trong cùng đơn vị, cùng khoảng thời gian.
- [ ] Không gọi phần còn lại sau vài khoản chi phí là lợi nhuận đầy đủ; liệt kê các chi phí chưa biết.
- [ ] Ràng buộc kỹ thuật, dữ liệu, vận hành, nhân lực và phụ thuộc được đánh giá trong phạm vi thử cụ thể.
- [ ] Điều kiện bắt buộc tách khỏi tiêu chí ưu tiên; có người phụ trách và hành động dừng khi vi phạm, không bù bằng điểm cao khác.
- [ ] Quy trình có cách xử lý yêu cầu đồng thời, dữ liệu không truy cập được và đổi lịch không thành công trước khi hứa kết quả.
- [ ] Chỉ số có định nghĩa, mẫu số, kỳ đo; yêu cầu từ chối hoặc đang chờ không bị xóa để làm đẹp tỷ lệ.
- [ ] Phép thử có tiêu chí tiếp tục, dừng hoặc đổi hướng, thời điểm xem lại và giới hạn thu thập, truy cập dữ liệu cá nhân.

## Tổng kết

Giá trị người dùng trả lời **vấn đề của ai được giải quyết tốt hơn**. Giá trị kinh doanh trả lời **vì sao tổ chức có thể và muốn tiếp tục cung cấp kết quả đó**. Khả năng thực thi trả lời **giải pháp có thể được tạo ra, vận hành và duy trì trong điều kiện nào**.

Ba góc nhìn cần được nối bằng giả thuyết rõ ràng, bằng chứng đúng câu hỏi và chỉ số có giới hạn. Trước khi hỏi “xây tính năng nào tiếp theo?”, hãy hỏi: **kết quả nào đáng theo đuổi, điều gì phải đúng để kết quả đó xuất hiện, và bằng chứng nào cần có trước khi cam kết thêm nguồn lực?**

## Tài liệu tham khảo

- [IDEO – Design Thinking](https://designthinking.ideo.com/): Tra cứu cách kết hợp điều người dùng mong muốn, điều tổ chức có thể duy trì và khả năng công nghệ trong tiếp cận lấy con người làm trung tâm.
- [Silicon Valley Product Group – The Four Big Risks](https://www.svpg.com/four-big-risks/): Tra cứu rủi ro giá trị, khả năng sử dụng, khả thi và tính phù hợp kinh doanh; lưu ý khung này tách khả năng sử dụng thành một rủi ro riêng, không đồng nhất hoàn toàn với ba góc nhìn trong bài.
- [Strategyzer – The Business Model Canvas](https://www.strategyzer.com/library/the-business-model-canvas): Tra cứu cách nối phân khúc khách hàng, đề xuất giá trị, hoạt động và nguồn lực với dòng doanh thu, cấu trúc chi phí; bản mô tả mô hình vẫn cần được kiểm chứng bằng bằng chứng.
