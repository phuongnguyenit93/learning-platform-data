# Thử nghiệm Wizard of Oz để kiểm tra trải nghiệm trước khi tự động hóa

> **Trọng tâm bài học:** Dùng Wizard of Oz để kiểm tra hành vi, cách hiểu và giá trị của một trải nghiệm khi con người còn xử lý phía sau giao diện. **Nguyên tắc cốt lõi:** Giới hạn phần làm thủ công, bảo vệ người tham gia và chỉ đưa ra quyết định tương xứng với bằng chứng; trải nghiệm tốt chưa chứng minh hệ thống tự động sẽ khả thi.

## Mục tiêu học tập

- Phân biệt Wizard of Oz với concierge, nguyên mẫu bấm được, fake door và MVP có tự động hóa theo câu hỏi cần kiểm chứng.
- Thiết kế giả thuyết, tác vụ, ranh giới người vận hành và nhánh ngoại lệ cho một vòng thử nghiệm.
- Tính tỷ lệ theo đúng mẫu số, đọc phân bố thời gian chờ và tách phút lao động khỏi độ trễ người dùng.
- Nhận diện sai lệch do điều phối, ứng biến và loại phiên; đề xuất biện pháp sửa có thể kiểm tra.
- Lập bản ghi quyết định tiếp tục, điều chỉnh hoặc dừng, đồng thời chỉ rõ bằng chứng còn thiếu trước khi tự động hóa.

Một nhóm sản phẩm có thể dành nhiều tháng để xây bộ máy gợi ý, tích hợp dữ liệu hoặc xử lý ngôn ngữ rồi mới phát hiện người dùng không hiểu kết quả hoặc không muốn dùng nó. Thử nghiệm Wizard of Oz giúp đổi thứ tự: cho người dùng trải nghiệm luồng tương tác dự kiến trước, trong khi con người thực hiện một phần công việc phía sau.

Trong quản trị sản phẩm, giá trị của phương pháp này không nằm ở việc làm bản trình diễn có vẻ thông minh. Nó giúp kiểm chứng giả thuyết về vấn đề, giá trị và cách trình bày kết quả bằng hành vi quan sát được, trước khi cam kết nguồn lực tự động hóa. Kết quả thử nghiệm phải quay trở lại quyết định ưu tiên tính năng, định vị lời hứa sản phẩm và lập lộ trình, chứ không chỉ trở thành một video thuyết phục các bên liên quan.

## 1. Wizard of Oz thực chất kiểm tra điều gì?

**Wizard of Oz, viết tắt WoZ**, là cách tạo ra một trải nghiệm mà người dùng tương tác với giao diện giống như đang dùng sản phẩm, nhưng một hay nhiều chức năng phía sau được người vận hành thực hiện thủ công. Người vận hành thường được gọi là “wizard”. Phần thủ công được giới hạn bởi một kịch bản đã thống nhất, không phải ứng biến vô hạn để làm hài lòng từng người.

Ví dụ, một công cụ hứa giúp chủ cửa hàng lập danh sách hàng cần bổ sung có thể cho phép tải tệp tồn kho lên và nhận một danh sách gợi ý. Ở bản thử nghiệm, một nhân sự phân tích tệp, điền vào mẫu kết quả rồi gửi lại qua giao diện. Người dùng vẫn trải qua các bước nhập dữ liệu, chờ xử lý, đọc lý do, sửa số lượng và quyết định có dùng danh sách hay không.

Cần tách ba lớp để tránh kết luận quá mức:

| Lớp cần học | WoZ có thể cung cấp bằng chứng gì? | Không được suy ra trực tiếp |
|---|---|---|
| Vấn đề và giá trị | Người dùng có đưa dữ liệu, dành thời gian và dùng kết quả cho một việc cụ thể không? | Toàn bộ phân khúc đều gặp vấn đề với cùng mức độ |
| Trải nghiệm | Người dùng có hiểu đầu vào, thời gian chờ, kết quả, cách sửa và giới hạn không? | Hệ thống thật sẽ tạo ra đúng kết quả với cùng tốc độ |
| Khả năng vận hành | Những bước thủ công nào lặp lại, ngoại lệ nào xuất hiện, cần kiểm tra gì? | Tự động hóa các bước đó sẽ rẻ, dễ hoặc đủ tin cậy |

WoZ có thể cho thấy một trải nghiệm đáng tiếp tục nghiên cứu. Nó không tự chứng minh độ chính xác của thuật toán tương lai, khả năng phục vụ đồng thời nhiều người, an toàn của tích hợp hay hiệu quả kinh doanh dài hạn.

### Phân biệt với các phương pháp gần nhau

- **Concierge:** Người dùng biết đang nhận một dịch vụ có con người trực tiếp hỗ trợ, thường có trao đổi và điều chỉnh sâu. Phù hợp khi muốn hiểu nhu cầu, quy trình và cách tạo giá trị. WoZ giữ tương tác qua giao diện và hạn chế sự trợ giúp để kiểm tra trải nghiệm sản phẩm dự kiến.
- **Nguyên mẫu bấm được:** Mô phỏng màn hình và đường đi, thường dùng dữ liệu cố định. Phù hợp để kiểm tra cách hiểu và khả năng tìm chức năng. WoZ hữu ích khi phản hồi phải thay đổi theo đầu vào của từng người.
- **Fake door:** Đặt một lời mời hoặc điểm truy cập để quan sát mức quan tâm trước khi có chức năng. Nó không cho biết người dùng có sử dụng được kết quả sau khi đi vào luồng hay không.
- **MVP có tự động hóa:** Đã xây một phần năng lực thật. Có thể học thêm về vận hành kỹ thuật thực tế nhưng tốn nhiều công hơn nếu giả thuyết giá trị còn chưa rõ.

Một nguyên mẫu bấm được có thể đủ để kiểm tra nhãn nút; không nên dựng cả bộ máy WoZ chỉ để trả lời câu hỏi đó. Ngược lại, nếu rủi ro lớn nhất là người dùng không tin lời giải thích được tạo từ dữ liệu riêng của họ, các màn hình cố định thường chưa đủ.

## 2. Chọn giả thuyết đáng thử trước khi chọn giao diện

Bắt đầu từ một quyết định sản phẩm đang bị chặn. Ví dụ: “Có nên ưu tiên khả năng giải thích và chỉnh sửa danh sách bổ sung hàng trước khi xây cơ chế tự động tạo đơn không?” Quyết định này cụ thể hơn “Xem người dùng có thích trợ lý thông minh không”.

Một giả thuyết WoZ tốt gồm:

1. **Đối tượng:** Ai đang làm công việc này, trong hoàn cảnh nào?
2. **Tác vụ:** Họ cần hoàn thành việc gì, thay vì chỉ dùng một tính năng?
3. **Lời hứa:** Kết quả nào của sản phẩm được cho là có ích?
4. **Hành vi:** Điều gì quan sát được sẽ ủng hộ hoặc phản bác giả thuyết?
5. **Giới hạn:** Những gì thử nghiệm không định chứng minh.

Ví dụ giả thuyết dùng trong bài:

> Với chủ cửa hàng nhỏ đang lập danh sách bổ sung hàng bằng bảng tính hằng tuần, một danh sách gợi ý có lý do, có thể chỉnh sửa sẽ giúp họ tự chọn được danh sách để xem xét đặt hàng mà không cần người hướng dẫn giải thích. Đây chưa phải giả thuyết về tự động đặt hàng hoặc độ chính xác của một mô hình dự báo.

Không nên gộp thêm định giá, thông báo chủ động, tích hợp nhà cung cấp và tạo đơn tự động vào cùng một thử nghiệm đầu tiên. Khi kết quả không tốt, nhóm sẽ khó biết giả định nào sai.

### Bản thiết kế thử nghiệm một trang

Có thể điền mẫu sau trước khi dựng công cụ:

```text
Quyết định cần hỗ trợ:
Phân khúc và hoàn cảnh sử dụng:
Cách người dùng đang giải quyết tác vụ:
Giả thuyết rủi ro nhất:
Hành vi cần quan sát:
Đầu vào tối thiểu:
Đầu ra và định dạng dự kiến:
Phần người vận hành làm thay:
Quy tắc người vận hành không được vượt qua:
Tiêu chí tiếp tục / điều chỉnh / dừng:
Rào chắn và điều kiện ngừng phiên:
Những kết luận nằm ngoài phạm vi:
```

Mẫu này là thỏa thuận trong nhóm. Nếu điều kiện thay đổi giữa chừng, lưu phiên bản mới và tách kết quả theo phiên bản thay vì âm thầm điều chỉnh tiêu chí cho khớp dữ liệu.

## 3. Thiết kế ranh giới giữa giao diện và người vận hành

Độ chân thực cần đủ cho giả thuyết, không cần đồng đều ở mọi nơi. Nếu muốn kiểm tra sự tin tưởng vào danh sách gợi ý, phần đầu ra, lý do và quyền chỉnh sửa cần rõ ràng. Hoạt ảnh, hồ sơ tài khoản và thiết lập quản trị có thể chưa cần hoàn thiện.

Một cấu trúc tối thiểu:

```mermaid
flowchart TD
    A["Người tham gia gửi đầu vào đã đồng ý"] --> B["Giao diện tạo mã yêu cầu và trạng thái chờ"]
    B --> C["Hàng đợi cho người vận hành"]
    C --> D{"Đủ dữ kiện theo quy tắc?"}
    D -->|Không| E["Trả thông báo thiếu dữ liệu theo mẫu"]
    E --> A
    D -->|Có| F["Xử lý thủ công theo phiên bản cố định"]
    F --> G["Kiểm tra đơn vị, lý do và giới hạn"]
    G --> H["Hiển thị bản nháp có thể sửa"]
    H --> I["Người dùng xem, sửa, chọn hoặc từ chối"]
    B --> J["Nhật ký sự kiện, can thiệp và lao động"]
    F --> J
    I --> J
    B --> K["Người dùng hủy hoặc hết hạn chờ"]
    K --> L["Đóng yêu cầu, chặn kết quả đến muộn"]
    L --> J
```

Nhật ký gắn cùng mã yêu cầu ở cả giao diện và phía vận hành. Nhánh hủy đóng yêu cầu trước khi có kết quả; không trả kết quả muộn sang một phiên đang mở khác.

Với mỗi điểm nối, thống nhất dữ liệu truyền qua và quyền xử lý:

| Điểm nối | Thông tin tối thiểu | Quy tắc cần chốt |
|---|---|---|
| Gửi yêu cầu | Mã phiên, đầu vào đã đồng ý sử dụng, thời điểm gửi | Không bổ sung dữ liệu ngoài phạm vi được phép |
| Chờ xử lý | Trạng thái, thời điểm bắt đầu và hạn chờ | Có cách hủy; không để giao diện chờ vô hạn |
| Trả kết quả | Mẫu đầu ra, lý do, giới hạn và phiên bản kịch bản | Không thêm lời khuyên tùy hứng để cứu một phiên |
| Người dùng sửa | Giá trị trước và sau khi sửa, lý do nếu họ tự nguyện cho biết | Không đánh đồng mọi chỉnh sửa với lỗi |
| Lỗi hoặc thiếu dữ liệu | Loại lỗi, hướng khắc phục được phép | Trả lỗi theo mẫu, không đoán dữ liệu bị thiếu |

### Chọn phần nào được phép làm thủ công

Trong ví dụ bổ sung hàng, người vận hành có thể:

- Đọc các cột đầu vào đã quy định.
- Áp dụng một quy tắc tính gợi ý cố định cho dữ liệu thử nghiệm.
- Viết lý do theo một mẫu ngắn.
- Đánh dấu mục không đủ dữ kiện thay vì tự suy diễn.

Người vận hành không được tự gọi nhà cung cấp, tìm thêm dữ liệu trên mạng hoặc sửa tệp của người dùng để có kết quả đẹp hơn, nếu các việc này không thuộc trải nghiệm đã thiết kế và chưa được cho phép. Một năng lực con người có thể làm dễ dàng nhưng sản phẩm tương lai chưa dự kiến có sẽ làm sai lệch bằng chứng.

Cần phân biệt **chất lượng đầu ra mục tiêu** và **chất lượng đầu ra đã chứng minh có thể tạo tự động**. Người vận hành tạo được câu giải thích tốt chỉ cho thấy người dùng phản ứng ra sao với câu giải thích đó. Nhóm vẫn phải kiểm chứng riêng việc hệ thống thật có tạo được nó với độ tin cậy cần thiết hay không.

## 4. Kiểm soát thời gian chờ và tính nhất quán

Người dùng trải nghiệm cả thời gian chờ, không chỉ nội dung kết quả. Một chức năng trả kết quả sau một giờ khác với một chức năng xuất hiện gần như tức thì. Bởi vậy, không được dùng tốc độ của người vận hành làm đại diện mặc định cho tốc độ sản phẩm thật.

Có thể chọn một trong hai mục đích và ghi rõ:

- **Kiểm tra trải nghiệm trong một khoảng chờ giả định:** Nhóm cố gắng trả kết quả trong khoảng đã chọn để xem người dùng có tiếp tục tác vụ không. Kết quả chỉ áp dụng cho khoảng chờ đó; chưa chứng minh hệ thống thật đạt được.
- **Khám phá quy trình tạo kết quả:** Cho người vận hành xử lý theo năng lực hiện tại để nhận diện bước tốn công, lỗi và ngoại lệ. Độ trễ quan sát được là của quy trình thủ công này.

Nếu cần chủ động tạo thời gian chờ để kiểm tra phản ứng, thống nhất từ trước, giới hạn thời gian và không gây bất tiện đáng kể. Không kéo dài một phiên chỉ để tăng cảm giác “hệ thống đang suy nghĩ”. Khi vượt hạn, giao diện phải có thông báo và lựa chọn tiếp theo rõ ràng.

### Sổ tay ngắn cho người vận hành

```text
1. Nhận yêu cầu, ghi mã phiên và phiên bản quy tắc.
2. Kiểm tra các trường bắt buộc.
3. Nếu thiếu dữ liệu: trả thông báo theo mẫu, không tự điền.
4. Nếu hợp lệ: xử lý đúng bảng quy tắc và mẫu đầu ra.
5. Kiểm tra đơn vị, tên mặt hàng, lý do và các mục chưa chắc chắn.
6. Trả kết quả qua giao diện, không liên hệ riêng để giải thích thêm.
7. Ghi thời điểm, phút lao động và mọi lần vượt quy tắc.
8. Nếu có nguy cơ ảnh hưởng ngoài phạm vi thử nghiệm: dừng và báo điều phối.
```

Chạy thử nội bộ để tìm lỗi công cụ và chỗ mơ hồ trong sổ tay, không dùng các phiên nội bộ để thay thế người dùng mục tiêu. Nếu hai người vận hành xử lý cùng một loại đầu vào theo hai cách khác nhau, cần làm rõ quy tắc trước khi so sánh các phiên chính thức.

Khi có ngoại lệ cần xử lý ngoài kịch bản, lưu lại nó như bằng chứng về phạm vi còn thiếu. Đừng biến ngoại lệ thành tính năng mới ngay trong phiên, rồi ghi kết quả là “luồng chuẩn hoạt động tốt”.

## 5. Minh bạch đủ để bảo vệ người tham gia

Sự bất ngờ về cách hệ thống vận hành không phải điều kiện bắt buộc để có một thử nghiệm WoZ hữu ích. Có thể thông báo đây là nguyên mẫu, một phần xử lý có thể do con người thực hiện và những dữ liệu nào người vận hành được xem, nhưng chưa chỉ rõ từng thao tác để tránh dẫn dắt cách sử dụng. Sau phiên, giải thích cụ thể hơn và cho người tham gia đặt câu hỏi.

Cách nói mở đầu tham khảo:

> Đây là bản thử nghiệm để tìm hiểu cách anh/chị hoàn thành tác vụ. Một phần xử lý phía sau có thể do thành viên nhóm thực hiện. Xin chỉ dùng tệp mẫu đã thống nhất. Bản này không gửi đơn hàng hoặc thay đổi dữ liệu kinh doanh. Anh/chị có thể dừng bất cứ lúc nào; chúng tôi đang thử sản phẩm, không đánh giá khả năng của anh/chị.

Đi kèm lời giới thiệu phải là cách triển khai thật sự tương ứng:

- Chỉ thu dữ liệu cần cho câu hỏi nghiên cứu; ưu tiên dữ liệu giả lập hoặc đã loại thông tin không cần thiết.
- Nếu cần dữ liệu thật để kiểm tra giá trị, xác định trước người được xem, mục đích sử dụng, nơi lưu và thời điểm xóa; xin sự đồng ý phù hợp với phạm vi đó.
- Không ghi hình hoặc chia sẻ màn hình mặc định. Thông báo và xin đồng ý riêng nếu cần ghi lại.
- Không để đầu ra thử nghiệm tự động kích hoạt thanh toán, gửi tin cho khách hàng hoặc cập nhật hệ thống đang hoạt động.
- Không quảng bá sai rằng kết quả đã được tạo hoàn toàn tự động, đã được kiểm chứng hoặc có bảo đảm mà nhóm chưa có.
- Cho phép hủy, rút lui và phản hồi về dữ liệu theo thỏa thuận nghiên cứu.

Với quyết định có thể ảnh hưởng nghiêm trọng đến sức khỏe, tài sản, quyền lợi hoặc an toàn, một giao diện thử nghiệm dễ bị hiểu là khuyến nghị đáng tin cậy có thể không phù hợp. Khi đó ưu tiên môi trường mô phỏng, dữ liệu giả lập và đánh giá chuyên môn thích hợp, thay vì cho người dùng dựa vào kết quả để hành động thật.

Nếu câu hỏi nghiên cứu thực sự đòi hỏi che giấu thông tin quan trọng, nhóm phải xem xét riêng tính cần thiết, sự đồng ý và rủi ro với bộ phận có trách nhiệm trước khi chạy. Không coi “đây chỉ là discovery” là lý do miễn trừ trách nhiệm với người tham gia.

## 6. Tuyển người và tổ chức phiên thử nghiệm

Tuyển theo hành vi và hoàn cảnh có liên quan đến giả thuyết. Trong ví dụ này, tiêu chí có thể là đang trực tiếp lập danh sách bổ sung hàng bằng bảng tính, có quyền chỉnh danh sách và có thể mô tả một lần làm gần đây. Chỉ chọn người “thích công nghệ” hoặc đồng nghiệp trong công ty sẽ làm hẹp bằng chứng mà nhóm có thể không nhận ra.

Một nhóm phiên nhỏ giúp phát hiện vấn đề và hiểu nguyên nhân. Không dùng một số lượng cố định như công thức đảm bảo đã tìm hết vấn đề, cũng không lấy tỷ lệ từ nhóm tuyển có chủ đích làm ước lượng cho toàn thị trường. Nếu có những nhóm người dùng khác biệt quan trọng, ghi rõ nhóm nào đã và chưa được quan sát.

### Kịch bản điều phối

1. **Tìm hiểu cách làm hiện tại:** Hỏi về một lần thực hiện gần đây, đầu vào họ dùng, bước phải sửa và hậu quả khi làm sai. Tách phần này khỏi phần trình diễn để tránh người tham gia lặp lại ngôn ngữ sản phẩm.
2. **Giới thiệu nguyên mẫu và phạm vi dữ liệu:** Xác nhận quyền dừng, cách xử lý thủ công và những việc bản thử nghiệm không làm.
3. **Giao một tác vụ có mục tiêu:** “Hãy chuẩn bị danh sách anh/chị sẽ xem xét trước khi bổ sung hàng tuần tới.” Không hướng dẫn “bấm tạo gợi ý rồi chọn ba mục đầu”.
4. **Quan sát:** Ghi lại nơi người dùng dừng, hỏi, kiểm tra lại hoặc quay về cách làm cũ. Nếu yêu cầu nói thành tiếng, giữ cách yêu cầu nhất quán và ghi nhận nó có thể ảnh hưởng nhịp làm việc.
5. **Hỏi sau hành vi:** “Vì sao anh/chị đổi số lượng này?”, “Điều gì còn thiếu trước khi dùng danh sách?” Câu hỏi cụ thể có giá trị hơn “Anh/chị có thích không?”.
6. **Giải thích sau phiên:** Nói rõ những bước do con người làm, giới hạn của kết quả và bước tiếp theo nếu có. Không biến buổi giải thích thành cơ hội thuyết phục họ đánh giá tích cực.

Người điều phối và người vận hành nên tách vai trò khi khả thi. Nếu một người làm cả hai, phải lưu rõ lúc nào họ đang giúp người dùng và lúc nào họ đang tạo kết quả. Việc giải thích trực tiếp của người điều phối có thể cứu một phiên nhưng cũng làm mất khả năng đánh giá giao diện tự phục vụ.

Đối với người dùng có nhu cầu tiếp cận khác nhau, cho phép công cụ hỗ trợ và cách tương tác phù hợp với tác vụ. Ghi rõ ranh giới giữa hỗ trợ tiếp cận và gợi ý cách giải tác vụ; đừng loại người dùng chỉ vì nguyên mẫu chưa phục vụ tốt họ.

## 7. Đo cả hành vi người dùng lẫn công sức phía sau

Trước khi chạy, xác định đơn vị phân tích. **Một phiên, một người và một yêu cầu không nhất thiết là một.** Một người có thể gửi nhiều yêu cầu; nếu cộng tất cả như các quan sát độc lập, một người dùng tích cực sẽ chi phối kết quả.

Với một tác vụ chính cho mỗi người, có thể theo dõi:

| Nhóm đo | Định nghĩa ví dụ | Lưu ý khi diễn giải |
|---|---|---|
| Hoàn thành không gợi ý | Đạt trạng thái cuối đúng yêu cầu mà không nhận chỉ dẫn giải tác vụ | Chốt trước thế nào là hoàn thành và thế nào là gợi ý |
| Chấp nhận đầu ra | Chủ động chọn danh sách cuối cùng để xem xét sử dụng trong môi trường thử nghiệm | Khác với đặt hàng thật và khác với chỉ nhấn nút vì được yêu cầu |
| Hiểu đúng | Mô tả đúng ý nghĩa gợi ý, giới hạn và bước cần kiểm tra | Không suy ra từ việc người dùng im lặng |
| Thời gian đến kết quả | Từ lúc gửi yêu cầu hợp lệ đến lúc kết quả hiển thị | Báo cả phân bố và các lần vượt ngưỡng |
| Can thiệp | Số phiên có điều phối viên gợi ý hoặc người vận hành vượt quy tắc | Cần biết phiên thành công có được cứu hay không |
| Lao động thủ công | Tổng phút chuẩn bị, xử lý, kiểm tra và xử lý ngoại lệ | Không chỉ tính thời gian gõ câu trả lời |
| Rào chắn | Lộ dữ liệu, hiểu sai nghiêm trọng, hành động ngoài phạm vi | Có thể buộc dừng dù chỉ số khác tốt |

Các công thức cơ bản:

```text
Tỷ lệ hoàn thành không gợi ý
= số phiên hoàn thành đúng tác vụ không gợi ý / số phiên hợp lệ

Tỷ lệ chấp nhận đầu ra
= số phiên chủ động chọn đầu ra theo định nghĩa đã chốt / số phiên hợp lệ

Phút lao động trung bình trên một yêu cầu
= tổng phút lao động của các vai trò liên quan / tổng yêu cầu đã xử lý
```

Định nghĩa “phiên hợp lệ” trước khi xem kết quả. Lỗi đường truyền của phòng thử nghiệm có thể làm một phiên không trả lời được câu hỏi trải nghiệm. Ngược lại, người dùng không hiểu đầu vào hoặc bỏ cuộc vì luồng khó dùng chính là dữ liệu cần giữ, không phải lý do loại phiên để làm đẹp tỷ lệ.

Có thể báo thêm tỷ lệ chấp nhận trong số phiên hoàn thành, nhưng phải ghi đúng mẫu số. Chỉ báo tỷ lệ này sẽ che mất người đã bỏ cuộc trước khi nhìn thấy danh sách.

### Nhật ký tối thiểu

```text
session_id, participant_segment, scenario_version, operator_id
consent_confirmed, valid_session, exclusion_reason
request_submitted_at, result_visible_at, session_end_at
input_error_type, task_completed, moderator_hint_used
output_selected, user_edit_type, comprehension_issue
operator_minutes, operator_override, guardrail_incident
observation_note, evidence_reference
```

Dùng mã thay cho tên thật trong bảng phân tích nếu không cần danh tính. Ghi quan sát và diễn giải ở hai cột khác nhau: “người dùng mở bảng tính cũ để so số lượng” là quan sát; “người dùng chưa tin gợi ý” là một cách diễn giải cần hỏi thêm để kiểm chứng.

## 8. Ví dụ hoàn chỉnh: danh sách bổ sung hàng có giải thích

Toàn bộ dữ liệu dưới đây là **tình huống minh họa giả định**, không phải kết quả nghiên cứu đã thực hiện. Ngưỡng được đặt để minh họa cách ra quyết định của một nhóm, không phải chuẩn chung cho mọi sản phẩm.

### Thiết kế trước khi chạy

- **Đối tượng:** Chủ cửa hàng đang lập danh sách bổ sung hàng bằng bảng tính mỗi tuần.
- **Tác vụ:** Dùng một tệp mẫu để tạo, xem, chỉnh và chọn danh sách sẽ xem xét đặt hàng. Không có đơn hàng thật được gửi.
- **Đầu ra:** Mặt hàng, lượng gợi ý, lý do ngắn và cảnh báo thiếu dữ kiện.
- **Người vận hành:** Áp dụng quy tắc cố định trên dữ liệu mẫu, dùng cùng định dạng đầu ra, không tư vấn trực tiếp.
- **Số phiên dự kiến:** 14 người, mỗi người một tác vụ chính. Đây là một vòng khám phá có chủ đích, không phải mẫu đại diện thị trường.
- **Loại phiên:** Chỉ loại lỗi hạ tầng thử nghiệm không liên quan đến sản phẩm khiến không thể bắt đầu tác vụ; báo riêng số lượng và nguyên nhân.

Nhóm thống nhất các tiêu chí vận hành cho vòng này:

| Tiêu chí | Ngưỡng đã chốt |
|---|---|
| Hoàn thành đúng tác vụ không cần gợi ý | Ít nhất 9/12 phiên hợp lệ nếu thu được đúng 12 phiên |
| Chủ động chọn danh sách để xem xét dùng | Ít nhất 8/12 phiên hợp lệ |
| Nhận kết quả trong 90 giây | Ít nhất 10/12 phiên hợp lệ |
| Hiểu sai gợi ý là cam kết chắc chắn không cần kiểm tra | Không quá 1/12 phiên; từng trường hợp vẫn phải phân tích |
| Sự cố dữ liệu hoặc hành động ngoài phạm vi | Không có; nếu xuất hiện thì ngừng để xử lý trước |

Nếu số phiên hợp lệ khác 12, nhóm phải báo số thực tế và sự khác biệt với kế hoạch, không tiếp tục dùng mẫu số 12. Các ngưỡng ở đây là cổng học tập của một vòng thử nghiệm, không phải cam kết chất lượng khi ra mắt.

### Hiện vật đầu-cuối để chạy thử nội bộ

Bộ hiện vật sau làm rõ quy tắc và màn hình đầu ra của thiết kế, **không phải dữ liệu bổ sung cho kết quả 12 phiên** bên dưới. Mọi mặt hàng đều dùng đơn vị chiếc; khoảng bán là 7 ngày đã kết thúc. Người dùng xác nhận chỉ dùng dữ liệu mẫu và không gửi đơn hàng thật.

| Mã hàng | Đã bán trong 7 ngày | Tồn hiện có | Hàng chắc chắn về trong 7 ngày tới |
|---|---:|---:|---:|
| HH-A | 14 | 5 | 2 |
| HH-B | 7 | 9 | 0 |
| HH-C | Chưa có dữ liệu | 4 | 0 |

**Quy tắc bản v1:** Với dòng đủ dữ liệu là số nguyên không âm cùng đơn vị, lượng nháp bằng **max(0, đã bán 7 ngày − tồn hiện có − hàng chắc chắn về)**. Đây chỉ là quy tắc đơn giản để tạo phản hồi nhất quán khi thử trải nghiệm, không phải mô hình dự báo; chưa xét mùa vụ, khuyến mại, thời gian giao hay tồn an toàn. Thiếu một trường thì không tính lượng cho dòng đó, không tự đổi ô trống thành 0. Sai đơn vị hoặc giá trị âm thì trả thông báo yêu cầu sửa trước khi xử lý.

**Luồng chuẩn:** Người tham gia tải tệp mẫu, giao diện tạo mã yêu cầu WOZ-DEMO-01, người vận hành kiểm tra và áp dụng v1, người kiểm tra đối chiếu trước khi trả bảng dưới đây. Người tham gia đọc, có thể sửa lượng HH-A từ 7 thành 6 rồi tự chọn “Lưu danh sách nháp để xem xét”. Nhật ký giữ cả giá trị 7 và 6; không suy ra chỉnh sửa là lỗi hoặc nhấn lưu là đã đặt hàng.

**Toàn bộ đầu ra cần hiển thị cho yêu cầu này:**

> **Danh sách nháp WOZ-DEMO-01 — quy tắc v1, dữ liệu mẫu.** Lượng gợi ý dựa trên số bán 7 ngày vừa qua, không bảo đảm nhu cầu tương lai. Hãy kiểm tra dữ kiện còn thiếu và điều kiện thực tế trước khi sử dụng; thao tác ở đây không gửi đơn hàng.

| Mã hàng | Lượng nháp | Lý do hiển thị | Hành động được phép |
|---|---:|---|---|
| HH-A | 7 chiếc | 14 đã bán − 5 tồn − 2 sắp về = 7 | Sửa thành số nguyên không âm hoặc bỏ dòng |
| HH-B | 0 chiếc | 7 − 9 − 0 nhỏ hơn 0 nên lượng nháp là 0 | Giữ 0, sửa hoặc bỏ dòng |
| HH-C | Chưa tính | Thiếu số đã bán trong 7 ngày; không thể tính theo v1 | Bổ sung dữ liệu rồi gửi lại, hoặc bỏ qua dòng |

Dưới bảng có ba lựa chọn: “Lưu danh sách nháp để xem xét”, “Chỉnh dữ liệu và thử lại”, “Không dùng kết quả”. Khi lưu, hệ thống xác nhận “Đã lưu bản nháp trong thử nghiệm; chưa có đơn hàng nào được gửi”. Nhật ký lưu mã phiên, phiên bản, thời điểm, chỉnh sửa, lựa chọn cuối và mọi gợi ý từ điều phối viên theo mục 7.

**Tiêu chí nghiệm thu của hiện vật:**

| Given — điều kiện | When — thao tác | Then — kết quả bắt buộc |
|---|---|---|
| HH-A đủ dữ liệu như bảng | Người vận hành xử lý theo v1 | Hiển thị 7 chiếc, phép tính và cảnh báo giới hạn; không gợi ý bằng kiến thức riêng |
| HH-B có tồn lớn hơn số bán | Tính lượng nháp | Hiển thị 0, không có lượng âm |
| HH-C thiếu số bán | Kiểm tra đầu vào | Hiển thị “Chưa tính”, không biến thành 0 hoặc đoán lượng; các dòng đủ dữ liệu vẫn là bản nháp |
| Yêu cầu đang chờ | Người tham gia chọn hủy | Đánh dấu yêu cầu đã đóng, không trả kết quả muộn và không chuyển sang phiên khác |
| Người dùng sửa 7 thành 6 rồi lưu | Xác nhận lựa chọn cuối | Lưu 6 cùng dấu vết sửa từ 7; chỉ xác nhận lưu nháp, không tạo đơn hàng |

**Ba điểm phân tích thiết kế:**

1. **Quy tắc đơn giản, có phiên bản:** Giảm khác biệt giữa các người vận hành và giúp truy nguyên vì sao một kết quả được tạo. Quy tắc này phục vụ kiểm tra cách hiểu và quyền sửa, không thay thế nghiên cứu dự báo.
2. **Tách “0” khỏi “chưa tính”:** 0 là kết quả của phép tính có dữ liệu; chưa tính là thiếu bằng chứng. Giữ hai trạng thái giúp người dùng không hiểu nhầm thiếu dữ liệu thành không cần mua.
3. **Giữ quyền sửa và chặn hành động thật:** Nhóm quan sát mức tin tưởng, cách kiểm tra và chấp nhận đầu ra mà không tạo rủi ro đặt nhầm hàng. Nhật ký trước/sau sửa giúp phân biệt sử dụng có cân nhắc với bấm theo hướng dẫn.

**Nhánh ngoại lệ:** Nếu HH-C được bổ sung số bán là 10 và giữ các trường còn lại, yêu cầu mới gắn với lần sửa sẽ cho **max(0, 10 − 4 − 0) = 6 chiếc**; nhật ký không ghi đè trạng thái thiếu dữ liệu ở lần trước. Nếu người dùng hủy khi người vận hành vẫn đang tính, kết quả đến muộn bị chặn theo mã yêu cầu đã đóng. Nếu phát hiện dữ liệu của phiên khác trong đầu ra, ngừng thử nghiệm và xử lý sự cố trước khi tiếp tục, không chỉ sửa bảng rồi coi phiên là bình thường.

### Kết quả giả định

Hai phiên bị loại do thiết bị trong phòng thử nghiệm không thể mở nguyên mẫu trước khi bắt đầu tác vụ; còn 12 phiên hợp lệ. Không loại thêm các phiên người dùng gặp khó khăn.

| Quan sát | Kết quả | So với tiêu chí |
|---|---:|---|
| Hoàn thành không gợi ý | 9/12 = 75% | Đạt |
| Chủ động chọn danh sách để xem xét dùng | 7/12 ≈ 58,3% | Chưa đạt |
| Kết quả xuất hiện trong 90 giây | 8/12 ≈ 66,7% | Chưa đạt |
| Hiểu sai mức chắc chắn của gợi ý | 3/12 = 25% | Chưa đạt |
| Sự cố dữ liệu hoặc hành động ngoài phạm vi | 0/12 | Không ghi nhận trong vòng này |

Thời gian từ gửi yêu cầu hợp lệ đến hiển thị kết quả, tính bằng giây và đã sắp tăng dần:

```text
35, 45, 50, 60, 65, 70, 80, 85, 110, 130, 170, 230
```

Trung vị là `(70 + 80) / 2 = 75 giây`, nhưng điều đó không có nghĩa mọi người đều chờ khoảng 75 giây. Có bốn phiên vượt 90 giây và phiên lâu nhất là 230 giây. Nếu báo phân vị 90 theo cách lấy hạng làm tròn lên, hạng là `ceil(0,9 × 12) = 11`, tương ứng 170 giây. Cần nêu cách tính vì công cụ khác có thể nội suy khác; với mẫu nhỏ, luôn giữ các số đếm và giá trị gốc để tránh tạo cảm giác chính xác quá mức.

Nhật ký định tính ghi thêm:

- Ba người hiểu phần “lượng gợi ý” là lượng cần mua chắc chắn, không nhận ra dữ liệu mẫu chưa phản ánh mọi yếu tố thực tế.
- Bốn trong bảy người đã chọn danh sách vẫn sửa ít nhất một lượng hàng. Điều này có thể là bằng chứng về giá trị của quyền chỉnh sửa, không tự động là thất bại của sản phẩm.
- Có người hoàn thành tác vụ nhưng không chọn danh sách vì chưa rõ tại sao một mặt hàng xuất hiện. Hoàn thành luồng không đồng nghĩa chấp nhận đầu ra.

### Quyết định hợp lý từ dữ liệu này

Không nên kết luận “75% dùng được, hãy tự động hóa toàn bộ”. Một tiêu chí đạt không xóa ba tiêu chí chưa đạt. Nhóm có cơ sở để:

1. Giữ khả năng chỉnh sửa và giải thích là phần trọng tâm của giả thuyết tiếp theo.
2. Làm rõ mức chắc chắn, dữ kiện còn thiếu và bước kiểm tra trước khi sử dụng.
3. Tìm nguyên nhân các phiên chờ lâu trong nhật ký vận hành.
4. Chạy vòng thử tiếp theo với thay đổi được ghi phiên bản, trước khi cam kết phát triển tự động tạo đơn.

Kết quả chưa đủ để nói người dùng sẽ quay lại hằng tuần, trả tiền hoặc tăng hiệu quả kinh doanh. Muốn kết luận các điều đó cần quan sát hành vi tương ứng trong hoàn cảnh phù hợp, không thay bằng câu hỏi “sau này anh/chị có dùng không?”.

## 9. Đọc công sức thủ công để chuẩn bị cho quyết định đầu tư

Một WoZ thành công về trải nghiệm vẫn có thể thất bại về kinh tế hoặc khả năng thực hiện. Đội ngũ cần biết con người đang làm gì trước khi nói “chỉ cần tự động hóa phần phía sau”.

Trong ví dụ giả định, tổng lao động của nhóm cho 12 yêu cầu là 36 phút, bao gồm chuẩn bị riêng cho từng yêu cầu, xử lý, kiểm tra và ghi nhận sau khi trả kết quả. Trung bình là `36 / 12 = 3 phút/yêu cầu`. Đây không phải thời gian người dùng chờ: hai đại lượng có điểm bắt đầu, kết thúc và phạm vi khác nhau.

Nếu dùng **giả định minh họa** chi phí lao động 120.000 đồng/giờ:

```text
Chi phí lao động biến đổi mỗi yêu cầu
= 3 / 60 × 120.000
= 6.000 đồng

Lao động cho 600 yêu cầu/ngày nếu giữ nguyên quy trình
= 600 × 3 / 60
= 30 giờ lao động/ngày
```

Phép tính này chưa gồm thời gian nhàn rỗi cần để đảm bảo phản hồi nhanh, quản lý, đào tạo, công cụ, xử lý dữ liệu và các trường hợp khó. Nó cũng không chứng minh 600 yêu cầu có cùng độ phức tạp như 12 yêu cầu thử nghiệm. Mục đích là làm lộ quy mô nguồn lực và giả định cần kiểm tra, không dự báo một cách chắc chắn.

Tách quy trình thủ công thành các phần:

| Phần công việc | Câu hỏi cần trả lời trước khi đầu tư |
|---|---|
| Chuẩn hóa dữ liệu đầu vào | Dữ liệu thực tế đa dạng đến đâu? Có thể yêu cầu người dùng chuẩn hóa mà vẫn giữ giá trị không? |
| Tạo gợi ý | Quy tắc có đủ ổn định không? Những trường hợp nào con người phải phán đoán? |
| Tạo lời giải thích | Có thể chỉ ra dữ kiện hỗ trợ và giới hạn thay vì tạo lời giải thích nghe hợp lý nhưng không có căn cứ không? |
| Kiểm tra đầu ra | Sai sót nào chấp nhận được trong bản nháp, sai sót nào buộc chặn? |
| Xử lý ngoại lệ | Có thể chuyển người hỗ trợ, trì hoãn hoặc từ chối một cách rõ ràng không? |

Đây là đầu vào để sắp xếp nghiên cứu khả thi, không phải danh sách cam kết xây hết. Có thể lựa chọn một sản phẩm bán tự động nếu giá trị đủ lớn và người dùng hiểu mức hỗ trợ, thay vì coi tự động hóa hoàn toàn là đích bắt buộc.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Người vận hành quá giỏi: tự tra cứu ngoài phạm vi hoặc suy ý người dùng để trả kết quả đẹp | Đưa vào năng lực sản phẩm chưa dự kiến có, khiến phản ứng của người dùng chỉ đúng với dịch vụ được “cứu” | Khóa nguồn dữ liệu, định dạng và quyền ứng biến theo phiên bản. Sai: tự tìm số bán thiếu; đúng: trả “Chưa tính” và ghi mọi lần vượt quy tắc, không xóa dấu vết cứu phiên |
| Điều phối viên dẫn đường, chẳng hạn nhắc “xem phần giải thích bên phải” rồi vẫn ghi hoàn thành độc lập | Gợi ý thay đổi hành vi nên không còn đo được khả năng tự phục vụ của giao diện | Giao tác vụ theo mục tiêu, không chỉ nút. Nếu phải giúp để học bước sau thì ghi thời điểm và nội dung giúp, giữ phiên nhưng đặt hoàn thành không gợi ý là không đạt |
| Chỉ đếm lời khen sau trải nghiệm mới lạ | Lịch sự, tò mò hoặc được phục vụ đặc biệt dễ bị diễn giải thành nhu cầu thật và sử dụng lặp lại | Ghi hành vi đưa đầu vào, đọc lý do, sửa và tự chọn đầu ra. Muốn kết luận quay lại cần tạo cơ hội ở tác vụ tiếp theo; câu “thích” không thay thế hành vi đó |
| Dùng đầu ra thủ công gần hoàn hảo để cam kết chất lượng tự động | Nhầm mức chất lượng đã thử với khả năng tạo ra chất lượng đó ở độ trễ và chi phí thực tế | Tách bằng chứng trải nghiệm khỏi kiểm chứng kỹ thuật; thử chất lượng, độ trễ và ngoại lệ của hệ thống thật trong môi trường an toàn. Không cố ý tạo lỗi có hậu quả thật để thử sức chịu đựng |
| Thay giao diện, quy tắc, thời gian chờ và người vận hành rồi gán cải thiện cho một yếu tố | Nhiều khác biệt cùng lúc làm mất khả năng quy kết; nhóm nhỏ không ngẫu nhiên cũng không tự tạo bằng chứng nhân quả | Gắn phiên bản, liệt kê thay đổi, giữ các yếu tố khác nhất quán khi cần so sánh; nếu không tách được thì chỉ báo gợi ý và giới hạn, không tuyên bố nguyên nhân chắc chắn |
| Loại người không tải được loại tệp sản phẩm yêu cầu hoặc bỏ cuộc vì luồng khó dùng | Loại chính thất bại của đề xuất sản phẩm sẽ làm đẹp mẫu số và che mất rào cản đầu vào | Chốt quy tắc loại trước khi xem kết quả; chỉ tách lỗi hạ tầng ngoài sản phẩm đúng tiêu chí. Báo cả tỷ lệ đến đầu vào hợp lệ và lý do dừng; không loại vì nguyên mẫu chưa phục vụ tốt nhu cầu tiếp cận |

## 10. Chuyển bài học thành lộ trình và điều kiện ra mắt

Sau mỗi vòng, phân loại bằng chứng thay vì chỉ đưa ra một nhãn “đạt” hoặc “không đạt”:

- **Tiếp tục cùng giả thuyết:** Người dùng thể hiện hành vi giá trị, hiểu đúng lời hứa và không chạm rào chắn; phần chưa biết chủ yếu là khả thi hoặc vận hành.
- **Điều chỉnh trải nghiệm:** Nhu cầu có dấu hiệu tồn tại nhưng đầu vào, cách giải thích, quyền kiểm soát hoặc thời gian chờ cản trở tác vụ.
- **Đổi phân khúc hoặc lời hứa:** Một nhóm cụ thể thấy có ích trong khi nhóm khác không gặp vấn đề đủ lớn; cần kiểm tra lại thay vì gộp kết quả.
- **Dừng hướng hiện tại:** Ngay cả với đầu ra được tạo thủ công tốt và điều kiện thuận lợi, người dùng vẫn không thấy tác vụ này đáng làm, hoặc rủi ro không thể kiểm soát trong phạm vi sản phẩm.

Một bản ghi quyết định ngắn nên chứa: giả thuyết, thiết kế và phiên bản, người đã tham gia, mẫu số, kết quả so với ngưỡng, bằng chứng phản bác, giới hạn, quyết định và phép thử tiếp theo. Đính kèm tham chiếu tới bằng chứng được phép chia sẻ, không đính kèm dữ liệu nhạy cảm chỉ để bản ghi có vẻ đầy đủ.

### Từ xử lý thủ công sang tự động hóa có kiểm soát

Không thay toàn bộ phần phía sau chỉ vì giao diện được đón nhận. Một lộ trình có thể là:

1. **Làm rõ quy tắc:** Chốt dữ liệu đầu vào, dạng đầu ra, lỗi và các trường hợp phải từ chối.
2. **Đánh giá kỹ thuật riêng:** Dùng dữ liệu phù hợp để kiểm tra chất lượng, độ trễ, chi phí và các trường hợp khó của giải pháp tự động.
3. **Chạy song song không tác động người dùng:** So đầu ra tự động với quy trình tham chiếu trong phạm vi được phép; kiểm tra bất đồng thay vì mặc định con người luôn đúng.
4. **Tự động hóa phạm vi hẹp:** Chọn trường hợp đủ dữ kiện, rủi ro thấp; giữ bước xác nhận hoặc kiểm tra con người khi cần.
5. **Theo dõi sau triển khai:** Đo tỷ lệ dùng thật, sửa đầu ra, yêu cầu hỗ trợ, ngoại lệ và sự cố; có cách quay lại quy trình an toàn khi vượt giới hạn.

Các cổng ra mắt phải dựa thêm vào bằng chứng của hệ thống thật. Ngưỡng 9/12 trong một vòng WoZ không phải tiêu chuẩn chất lượng cho hàng nghìn người dùng.

Về định vị, chỉ hứa điều trải nghiệm và năng lực vận hành thực tế hỗ trợ. “Tạo danh sách nháp có thể điều chỉnh” khác đáng kể với “tự động quyết định chính xác lượng hàng cần mua”. Nếu bằng chứng chỉ ủng hộ lời hứa thứ nhất, lộ trình và thông điệp ra mắt cũng phải giữ ranh giới đó.

## Bài thực hành

Bốn bài sau độc lập; dữ liệu đều giả định và không cộng gộp với ví dụ ở mục 8. Hoàn thành từng đầu ra trước khi mở đáp án.

### Bài 1 — Chọn phép thử đúng rủi ro

**Đầu vào:** Nhóm làm công cụ lập lịch cho câu lạc bộ. Họ chưa biết quản trị viên có chọn lịch do hệ thống đề xuất khi được xem lý do xung đột; việc tích hợp lịch cá nhân cần 6 tuần. Người tham gia có danh sách 4 thành viên và các khung giờ trống giả lập, chưa có quyền truy cập lịch thật.

**Đầu ra:** Viết một giả thuyết hành vi, một quyết định ưu tiên và mô tả giao diện, đầu vào, đầu ra, phần người vận hành làm thay cùng hai việc họ không được làm. Nêu vì sao WoZ phù hợp hơn fake door cho câu hỏi này, và một kết luận vẫn nằm ngoài phạm vi.

### Bài 2 — Hủy, thiếu dữ liệu và can thiệp

**Đầu vào:** Một nguyên mẫu phân nhóm yêu cầu hỗ trợ bắt buộc có mã yêu cầu, nội dung và loại khách hàng trong dữ liệu mẫu. Ca A thiếu loại khách hàng; ca B đã hủy sau 40 giây nhưng người vận hành gửi kết quả ở giây 55; ca C chỉ hoàn thành sau khi điều phối viên chỉ chỗ bấm lưu. Các ca đều đã bắt đầu tác vụ và thuộc phạm vi trải nghiệm cần đánh giá; không có lỗi hạ tầng ngoài sản phẩm.

**Đầu ra:** Lập bảng xử lý ba ca: trạng thái giao diện, việc người vận hành được phép làm, sự kiện cần ghi và cách tính vào dữ liệu nghiên cứu. Nêu cách ngăn kết quả B xuất hiện ở phiên mới. Không được loại các ca chỉ vì kết quả xấu.

### Bài 3 — Đọc kết quả và ra quyết định có điều kiện

**Đầu vào:** Một vòng WoZ riêng tuyển 10 người, mỗi người một yêu cầu. Hai phiên không bắt đầu được vì thiết bị phòng thử nghiệm hỏng, đúng tiêu chí loại đã chốt; còn 8 phiên hợp lệ, tất cả có kết quả. Có 6 phiên hoàn thành không gợi ý, 5 phiên chủ động chọn bản nháp và 2 phiên hiểu sai bản nháp là thông tin đã xác nhận. Độ trễ theo giây đã sắp tăng: 30, 40, 50, 60, 80, 100, 120, 160. Tổng lao động cho 8 yêu cầu là 32 phút; giả định chi phí 90.000 đồng/giờ. Ngưỡng cho vòng này: hoàn thành ít nhất 6/8, chọn nháp ít nhất 6/8, trong 90 giây ít nhất 6/8, hiểu sai không quá 1/8 và không có sự cố dữ liệu. Không ghi nhận sự cố dữ liệu trong vòng này.

**Đầu ra:** Tính các tỷ lệ, trung vị, số phiên vượt 90 giây và chi phí lao động trung bình mỗi yêu cầu. Đối chiếu từng ngưỡng, chọn tiếp tục nguyên trạng hay điều chỉnh; nêu hai thay đổi hoặc phép thử tiếp theo và một giới hạn kết luận.

### Bài 4 — Thiết kế một vòng WoZ hoàn chỉnh

Bạn quản lý một sản phẩm giúp nhóm dịch vụ phân loại và soạn câu trả lời nháp cho yêu cầu hỗ trợ. Nhóm chưa biết nhân viên có đọc và sửa bản nháp hay sẽ bỏ qua vì không tin nguồn thông tin. Việc kết nối toàn bộ hệ thống hỗ trợ tốn nhiều công. Hãy thiết kế một vòng WoZ trước khi đầu tư tích hợp.

Dùng dữ liệu yêu cầu hỗ trợ giả lập hoặc đã được cho phép và loại thông tin không cần thiết. Người tham gia chỉ thao tác trong môi trường thử nghiệm, không gửi câu trả lời cho khách hàng thật.

**Yêu cầu đầu ra**

1. Chọn một giả thuyết rủi ro nhất và một quyết định sản phẩm mà kết quả sẽ hỗ trợ.
2. Chỉ rõ đầu vào, đầu ra, phần làm thủ công và điều người vận hành không được làm.
3. Viết tác vụ không dẫn dắt và lời giới thiệu minh bạch về nguyên mẫu.
4. Định nghĩa “dùng bản nháp”, “hoàn thành không gợi ý” và một tình huống phải ngừng phiên.
5. Chọn tiêu chí tiếp tục, điều chỉnh hoặc dừng; ghi mẫu số, cách xử lý phiên lỗi và giới hạn kết luận.
6. Mô tả phép kiểm chứng bổ sung trước khi cho hệ thống tự động phục vụ người dùng thật.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Giả thuyết: với dữ liệu giờ trống đã cho, quản trị viên tự đọc lý do xung đột và chọn hoặc sửa một lịch đề xuất để lưu nháp mà không cần gợi ý. Quyết định: có ưu tiên giải thích và sửa lịch trước tích hợp hay không. Giao diện nhận bảng giờ trống mẫu, hiển thị trạng thái chờ rồi lịch nháp kèm các xung đột; người vận hành chỉ đối chiếu bảng theo quy tắc thống nhất. Không được tự hỏi riêng thành viên hoặc truy cập lịch thật, vì những năng lực đó chưa được phép và sẽ cứu trải nghiệm. Fake door chỉ đo mức quan tâm ở lời mời, chưa quan sát việc dùng kết quả. WoZ chưa chứng minh tích hợp lịch hoạt động, người dùng quay lại hay đồng ý trả tiền.

**Bài 2.** Có thể dùng bảng xử lý sau:

| Ca | Giao diện và quyền xử lý | Nhật ký và tính dữ liệu |
|---|---|---|
| A | Báo thiếu loại khách hàng, cho bổ sung hoặc hủy; không tự đoán | Ghi trường thiếu, lần gửi lại, kết cục tác vụ. Giữ trong các phiên đã bắt đầu, báo riêng tỷ lệ đến đầu vào hợp lệ; chưa có yêu cầu hợp lệ thì không gán độ trễ xử lý bằng 0 |
| B | Hiển thị đã hủy; phía vận hành đánh dấu đóng và không trả đầu ra ra giao diện | Ghi hủy ở 40 giây và kết quả đến muộn ở 55 giây; giữ như hành vi bỏ tác vụ, không tự tính hoàn thành hoặc chọn nháp. Dùng mã yêu cầu duy nhất và kiểm tra trạng thái còn mở trước khi hiển thị, không dựa vào cửa sổ đang bật |
| C | Cho dùng tiếp nếu cần học bước sau, không giấu việc đã chỉ dẫn | Ghi gợi ý, thời điểm và trạng thái cuối; có thể hoàn thành có hỗ trợ nhưng không được tính vào tử số hoàn thành không gợi ý |

Giữ mẫu số đúng đơn vị đã chốt và báo riêng các chặng của phễu; không loại ba trường hợp vì đều là rào cản trải nghiệm, không phải thiết bị nghiên cứu hỏng.

**Bài 3.** Mẫu số phân tích là 8; báo riêng 2/10 phiên bị loại cùng lý do. Hoàn thành không gợi ý **6/8 = 75%** đạt; chọn nháp **5/8 = 62,5%** chưa đạt; trong 90 giây **5/8 = 62,5%** chưa đạt; hiểu sai **2/8 = 25%** vượt giới hạn. Không ghi nhận sự cố dữ liệu, nhưng mẫu nhỏ không chứng minh không có rủi ro. Trung vị **(60 + 80) / 2 = 70 giây**; 3 phiên vượt 90 giây. Lao động **32/8 = 4 phút/yêu cầu**, chi phí **4/60 × 90.000 = 6.000 đồng/yêu cầu**, không phải 70 giây lao động. Cần điều chỉnh: kiểm tra lại cách ghi “bản nháp/chưa xác nhận” và quan sát người dùng diễn giải; phân tích bước gây chờ rồi thử quy trình có phiên bản mới. Một tiêu chí đạt không bù các tiêu chí trượt, và bằng chứng này chưa cho phép cam kết tự động hóa đạt cùng chất lượng.

**Bài 4.** Một bản thiết kế tham khảo:

- Giả thuyết: nhân viên hỗ trợ tự kiểm tra nguồn và chỉnh câu trả lời nháp để chọn bản dùng tiếp trong môi trường thử nghiệm. Quyết định là có ưu tiên nguồn tham chiếu và quyền sửa trước tích hợp không, chưa phải cho phép gửi tự động.
- Đầu vào là 10 yêu cầu giả lập, mỗi người một yêu cầu chính, cùng bộ tài liệu nguồn v1 được phê duyệt cho thử nghiệm. Đầu ra gồm nhóm yêu cầu, bản nháp, nguồn và phần chưa đủ dữ kiện. Người vận hành chỉ dùng bộ nguồn này; không tự thêm chính sách hoặc thông tin riêng.
- Tác vụ: “Hãy chuẩn bị phương án phản hồi mà anh/chị sẽ xem xét dùng cho yêu cầu này.” Giới thiệu đây là nguyên mẫu có thể có người xử lý phía sau, chỉ dùng dữ liệu mẫu, có quyền dừng và không gửi gì cho khách thật. Không ra lệnh chọn bản nháp.
- “Dùng nháp” là tự chọn bản cuối sau khi có cơ hội đọc, kiểm tra nguồn và sửa; không đồng nghĩa đã gửi thật. “Hoàn thành không gợi ý” là đạt trạng thái cuối hợp lệ mà không nhận chỉ dẫn giải tác vụ. Ghi riêng hành vi kiểm tra nguồn; nhấn lưu đơn thuần chưa chứng minh đã kiểm tra. Hiển thị nhầm dữ liệu giữa yêu cầu hoặc tưởng đã gửi thật là điều kiện ngừng phiên để xử lý.
- Giả định minh họa chốt trước: với đủ 10 phiên hợp lệ, tiếp tục học về khả thi khi ít nhất 8/10 hoàn thành không gợi ý, 7/10 tự chọn nháp, 8/10 kiểm tra được nguồn đúng và không ai hiểu là đã gửi thật; đồng thời không có sự cố dữ liệu. Nếu rào chắn bị chạm thì dừng xử lý; không chạm rào chắn nhưng chưa đạt các ngưỡng hành vi thì điều chỉnh, không tuyên bố đạt. Chỉ loại lỗi thiết bị thử nghiệm khiến không bắt đầu được theo tiêu chí chốt trước; nếu số hợp lệ khác 10, báo thực tế và thiết kế lại vòng kế tiếp, không đổi mẫu số cho đẹp.
- Trước triển khai cần kiểm chứng chất lượng hệ thống thật, phân quyền, xác nhận gửi, dữ liệu thiếu và chi phí/độ trễ; WoZ không tự chứng minh các năng lực đó.

Một phương án hợp lý sẽ kiểm tra hành vi đọc, kiểm tra nguồn và chỉnh bản nháp, thay vì chỉ hỏi có thích trợ lý hay không. Người vận hành dùng một bộ tài liệu nguồn đã thống nhất; khi nguồn không đủ, trả trạng thái thiếu thông tin thay vì bổ sung kiến thức riêng. “Dùng bản nháp” cần thể hiện một quyết định cụ thể trong môi trường thử nghiệm, không đồng nghĩa người tham gia chắc chắn sẽ gửi nó trong công việc thật.

Tiêu chí dừng có thể liên quan đến việc nguyên mẫu hiển thị nhầm thông tin giữa các yêu cầu hoặc người tham gia tưởng câu trả lời đã gửi cho khách hàng. Bằng chứng WoZ về giá trị của bản nháp chưa đủ để cho phép gửi tự động: nhóm vẫn phải kiểm tra chất lượng hệ thống thật, phân quyền, cách xác nhận, xử lý lỗi và giới hạn vận hành.

</details>

## Câu hỏi tự kiểm tra

1. Điểm phân biệt WoZ với concierge nằm ở người tạo kết quả hay ở cách tương tác và phạm vi trợ giúp?
2. Tại sao con người tạo đầu ra tốt chưa đủ để ưu tiên xây hệ thống tự động ngay?
3. Điều gì xảy ra với kết luận nếu chỉ báo tỷ lệ chọn nháp trong số người đã hoàn thành?
4. Vì sao trung vị thời gian chờ thấp vẫn có thể đi kèm trải nghiệm chờ kém?
5. Có thể giới thiệu một phần xử lý do con người thực hiện mà vẫn thu được bằng chứng WoZ hữu ích không?
6. Khi người dùng sửa lượng gợi ý rồi tự chọn danh sách, có thể kết luận đầu ra thất bại không? Cần quan sát thêm gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Cả hai đều có con người tạo giá trị. Concierge thường tương tác trực tiếp và điều chỉnh dịch vụ sâu, còn WoZ giữ trải nghiệm qua giao diện với quyền ứng biến hạn chế để kiểm tra trải nghiệm sản phẩm dự kiến.
2. Kết quả đó mới cho thấy phản ứng với một mức đầu ra trong điều kiện đã thử. Tự động hóa còn phải chứng minh chất lượng, ngoại lệ, độ trễ và chi phí; nhầm hai lớp bằng chứng có thể dẫn đến đầu tư vào một lời hứa không thực hiện được.
3. Người bỏ cuộc trước khi thấy nháp biến mất khỏi mẫu số, làm sản phẩm có vẻ được chấp nhận hơn thực tế. Cần báo tỷ lệ trên toàn bộ phiên hợp lệ, có thể bổ sung tỷ lệ có điều kiện nhưng phải ghi rõ mẫu số.
4. Trung vị chỉ mô tả vị trí giữa, che khuất các phiên rất lâu. Cần báo số vượt hạn, phân bố và nhật ký nguyên nhân; không suy ra từng người đều chờ gần trung vị.
5. Có. Minh bạch về nguyên mẫu, dữ liệu được xem và mức hỗ trợ không buộc phải chỉ dẫn từng thao tác; hành vi vẫn hữu ích nếu tác vụ, quyền vận hành và giới hạn được giữ nhất quán. Không được mặc định lừa người tham gia là điều kiện để WoZ hoạt động.
6. Không. Quyền chỉnh sửa có thể chính là giá trị tạo niềm tin và quyền kiểm soát. Cần ghi giá trị trước/sau, lý do sửa nếu người dùng tự nguyện cho biết, khả năng hiểu giới hạn và lựa chọn cuối, thay vì gắn mọi sửa đổi với sai sót.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Ghi rõ quyết định sản phẩm, giả thuyết rủi ro nhất và kết luận nằm ngoài phạm vi của vòng WoZ.
- [ ] Xác nhận tiêu chí tuyển dựa trên hành vi thực hiện tác vụ, không chỉ sự yêu thích công nghệ.
- [ ] Chốt đầu vào, đơn vị, mẫu đầu ra và phiên bản quy tắc mà hai người vận hành có thể áp dụng nhất quán.
- [ ] Thử riêng nhánh thiếu dữ liệu, giá trị không hợp lệ, hủy và kết quả đến muộn; không tự đoán để cứu phiên.
- [ ] Giới thiệu nguyên mẫu, phần con người có thể xử lý, quyền dừng và phạm vi dữ liệu; xin đồng ý riêng nếu ghi hình.
- [ ] Chặn việc tạo đơn hàng, gửi phản hồi thật hoặc cập nhật hệ thống đang hoạt động từ đầu ra thử nghiệm.
- [ ] Định nghĩa đơn vị phân tích, mẫu số, tiêu chí loại phiên và ngưỡng tiếp tục/điều chỉnh/dừng trước khi chạy.
- [ ] Ghi thời điểm gửi/hiển thị, phút lao động đầy đủ, gợi ý điều phối và mọi can thiệp ngoài quy tắc theo mã yêu cầu.
- [ ] Báo số đếm và tỷ lệ, các phiên vượt thời gian chờ, hiểu sai và sự cố; không chỉ chọn chỉ số đẹp nhất.
- [ ] Lưu bản ghi quyết định cùng giới hạn bằng chứng và phép kiểm chứng hệ thống thật trước tự động hóa; chỉ chia sẻ dữ liệu đúng phạm vi đã đồng ý.

## Kết luận

WoZ giúp nhóm học trước khi xây bằng cách tách trải nghiệm người dùng khỏi phần tự động hóa tốn kém phía sau. Thiết kế tốt giữ đúng câu hỏi cần kiểm chứng, giới hạn quyền ứng biến của người vận hành, bảo vệ người tham gia và ghi được cả hành vi lẫn công sức thủ công.

Câu hỏi cuối cùng không phải “bản trình diễn có trông như sản phẩm thật không?”, mà là: **người dùng có nhận được giá trị trong những điều kiện đã quan sát, bằng chứng đó cho phép quyết định gì, và phần nào vẫn cần được chứng minh trước khi đầu tư hoặc ra mắt?**

## Tài liệu tham khảo

- [Stanford d.school — Bootcamp Bootleg, mục Wizard of Oz Prototyping](https://hci.stanford.edu/courses/cs147/2021/wi/readings/bootcamp_bootleg.pdf#page=42): Tra cách mô phỏng chức năng phía sau để thử phản ứng trước khi đầu tư xây dựng; phần minh bạch và an toàn cần được chốt riêng cho từng nghiên cứu.
- [Stanford HCI — CS247 Wizard of Oz Exercise](https://hci.stanford.edu/courses/cs247/2009/handouts/woz-2009-exercise.html): Tra một bài tập nguyên mẫu WoZ để đối chiếu việc tách trải nghiệm khỏi phần điều khiển của người vận hành.
- [GOV.UK Service Manual — Using moderated usability testing](https://www.gov.uk/service-manual/user-research/using-moderated-usability-testing): Tra cách chuẩn bị tác vụ và quan sát người tham gia khi đánh giá nguyên mẫu; hỗ trợ phần điều phối của vòng WoZ.
- [GOV.UK Service Manual — Getting informed consent for user research](https://www.gov.uk/service-manual/user-research/getting-users-consent-for-research): Tra cách cung cấp thông tin và ghi nhận đồng ý để người tham gia biết phạm vi nghiên cứu và sử dụng dữ liệu.
