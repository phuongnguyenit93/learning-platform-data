# Lựa chọn độ trung thực phù hợp cho wireframe và prototype

> **Trọng tâm bài học:** Chọn wireframe hoặc prototype theo câu hỏi cần kiểm chứng, không theo mức độ đẹp mắt của bản mẫu. **Nguyên tắc cốt lõi:** Làm đủ thật ở những chiều quyết định hành vi người dùng, đồng thời ghi rõ phần giả lập để không suy diễn vượt quá bằng chứng.

## Mục tiêu học tập

- Phân biệt wireframe, mockup và prototype bằng mục đích sử dụng và giới hạn kết luận của từng loại.
- Lựa chọn độ trung thực theo ít nhất bốn chiều từ một giả định sản phẩm có rủi ro cụ thể.
- Thiết kế lát cắt tác vụ đầu cuối có luồng chính, nhánh ngoại lệ và tiêu chí nghiệm thu quan sát được.
- Phân loại lỗi của hiện vật và vấn đề của giải pháp từ ghi chép một buổi thử.
- Lập quyết định sửa mẫu, nâng một chiều độ trung thực hoặc đổi phương pháp kiểm chứng dựa trên phát hiện.

Trong quản lý sản phẩm, wireframe và prototype là công cụ học hỏi trước khi đội ngũ bỏ nhiều công sức xây dựng. Chúng giúp Product Manager cùng nhà thiết kế, kỹ sư và các bên liên quan biến một ý tưởng thành thứ có thể xem, dùng thử và phản biện. Giá trị của chúng không nằm ở việc trông giống sản phẩm thật đến mức nào, mà ở việc giúp trả lời đúng câu hỏi với chi phí và độ tin cậy phù hợp.

Một bản vẽ tay có thể đủ để phát hiện người dùng không tìm được chức năng chính. Ngược lại, một màn hình rất đẹp nhưng chỉ có một nút bấm hoạt động có thể che giấu vấn đề trong luồng sử dụng. Chọn sai độ trung thực dẫn đến hai loại lãng phí: làm quá nhiều chi tiết trước khi biết giải pháp có đáng làm, hoặc thử nghiệm bằng một mẫu quá sơ sài rồi rút ra kết luận không hợp lệ.

Bài học này tập trung vào cách chọn, giải thích và điều chỉnh độ trung thực khi thiết kế giải pháp. Đây là bước nối giữa việc xác định vấn đề, kiểm chứng giả thuyết và quyết định ưu tiên: bằng chứng thu được phải giúp đội ngũ biết nên bỏ ý tưởng, sửa phương án, kiểm tra thêm hay đầu tư triển khai.

## 1. Hiểu đúng wireframe, prototype và độ trung thực

### Wireframe không đồng nghĩa với prototype độ thấp

**Wireframe** là biểu diễn cấu trúc của một màn hình hoặc một nhóm màn hình: nội dung nào xuất hiện, thứ tự ưu tiên ra sao, các vùng nằm ở đâu và người dùng có thể đi tiếp theo hướng nào. Wireframe thường lược bỏ màu sắc, hình ảnh và chi tiết thương hiệu để tập trung vào bố cục và kiến trúc thông tin.

**Prototype** là mô hình dùng để khám phá hoặc kiểm tra cách một giải pháp hoạt động. Nó mô phỏng một phần trải nghiệm, từ việc đổi giữa các tờ giấy cho đến luồng tương tác bằng mã. Prototype không nhất thiết đầy đủ, được nối với hệ thống thật hay có thể chuyển trực tiếp thành sản phẩm vận hành.

| Loại hiện vật | Thứ thường được biểu diễn | Thích hợp để bàn về | Không nên mặc nhiên suy ra |
|---|---|---|---|
| Wireframe tĩnh | Cấu trúc, thứ bậc nội dung, vùng điều khiển | Người dùng cần thấy gì, thông tin nên đặt ở đâu | Người dùng chắc chắn hoàn thành được toàn bộ tác vụ |
| Wireframe được nối thành luồng | Cấu trúc cùng một số bước chuyển | Trình tự thao tác, nhãn điều hướng, nhánh chính | Các trạng thái lỗi hoặc thao tác ngoài đường đi chính đã tốt |
| Mockup | Diện mạo của màn hình, thường có nhiều chi tiết thị giác | Phân cấp thị giác, màu sắc, thương hiệu, nội dung cụ thể | Màn hình đã hoạt động hoặc đã được kiểm tra tương tác |
| Prototype tương tác | Phản hồi khi người dùng thực hiện hành động | Khả năng hoàn thành tác vụ, hiểu trạng thái, phục hồi sau lỗi | Hệ thống thật có hiệu năng, bảo mật hay độ ổn định tương đương |
| Prototype bằng mã | Một phần hành vi trong môi trường gần thực tế hơn | Tương tác khó mô phỏng, một số câu hỏi kỹ thuật hoặc tiếp cận | Mã đã sẵn sàng đưa lên môi trường vận hành |

Các tên gọi có thể khác nhau giữa các đội. Điều quan trọng là thống nhất mẫu đó mô phỏng gì, phần nào là giả lập và quyết định nào được phép dựa vào nó. Một wireframe có thể trở thành nguyên liệu cho prototype; một mockup đẹp vẫn có thể chỉ là ảnh tĩnh.

### Độ trung thực là một tập hợp chiều, không phải một mức duy nhất

**Độ trung thực** là mức độ một hiện vật tái hiện những thuộc tính liên quan của trải nghiệm dự kiến. Không cần làm mọi chiều cùng đạt mức cao.

| Chiều độ trung thực | Mức thấp có thể là | Mức cao hơn có thể là | Khi chiều này quan trọng |
|---|---|---|---|
| Thị giác | Khung xám, chữ mặc định, hình chữ nhật | Kiểu chữ, màu, khoảng cách, hình ảnh gần thực tế | Khả năng nhìn thấy hành động chính, nhận diện trạng thái, cảm nhận thương hiệu |
| Nội dung | Nhãn tạm, văn bản ngắn đại diện | Câu chữ, số tiền, đơn vị, ngày giờ, thông báo cụ thể | Hiểu điều kiện, chi phí, ý nghĩa lựa chọn và lời cam kết |
| Tương tác | Chỉ vài điểm bấm, chuyển trang đơn giản | Nhập liệu, thay đổi lựa chọn, xác nhận, quay lại, hoàn tác | Hoàn thành tác vụ và tránh sai sót |
| Dữ liệu và trạng thái | Một bộ dữ liệu lý tưởng | Dữ liệu dài/ngắn, danh sách rỗng, lỗi, chờ, hết hạn | Quyết định có phụ thuộc vào dữ liệu hoặc tình trạng hệ thống không |
| Hành vi hệ thống | Kết quả do người điều phối thay bằng tay | Có tính toán, lưu tạm, phản hồi theo hành động | Quy tắc nghiệp vụ, tính khả thi và tương tác phụ thuộc thời gian |
| Bối cảnh sử dụng | Xem trên màn hình lớn trong buổi họp | Dùng trên thiết bị, tư thế và điều kiện liên quan | Mục tiêu thao tác nhỏ, gián đoạn, bàn phím, công nghệ hỗ trợ |

Ví dụ, kiểm tra xem khách hàng có hiểu phí đổi lịch hay không cần **nội dung và dữ liệu đủ thật**, nhưng chưa cần hình minh họa thương hiệu. Kiểm tra cách thao tác kéo thả có thể cần **tương tác đủ thật**, dù bố cục vẫn rất đơn giản. Kiểm tra khả năng dùng bằng trình đọc màn hình thường cần môi trường có ngữ nghĩa và hành vi thực, không chỉ ảnh mô phỏng đẹp.

Có thể dùng các nhãn thấp, trung bình, cao để trao đổi nhanh, nhưng nên bổ sung mô tả cụ thể: “Thị giác thấp, nội dung gần thật, tương tác đầy đủ cho luồng đổi lịch; không nối hệ thống đặt chỗ”. Mô tả này hữu ích hơn câu “làm prototype mức trung bình”.

## 2. Bắt đầu từ câu hỏi cần trả lời, không bắt đầu từ công cụ

Đừng chọn công cụ hoặc yêu cầu “làm bản thật đẹp” trước khi xác định điều chưa biết. Hãy đi từ quyết định sản phẩm tới bằng chứng cần có, rồi mới chọn hiện vật.

```mermaid
flowchart TD
    A["Quyết định sản phẩm đang chờ"] --> B["Giả định có thể làm quyết định sai"]
    B --> C["Hành vi hoặc kết quả cần quan sát"]
    C --> D["Chọn chiều độ trung thực cần thiết"]
    D --> E["Dựng lát cắt tác vụ và chạy thử mẫu"]
    E --> F{"Mẫu có mô phỏng đủ hành vi cần quan sát?"}
    F -->|Chưa đủ| D
    F -->|Đủ| G["Quan sát người dùng và ghi giới hạn"]
    G --> H{"Phát hiện thuộc loại nào?"}
    H -->|Lỗi của mẫu| E
    H -->|Vấn đề giải pháp| I["Sửa phương án rồi thử lại"]
    H -->|Câu hỏi kỹ thuật hoặc kinh doanh| J["Chọn phương pháp kiểm chứng khác"]
    I --> D
```

Một giả thuyết nên chỉ ra người dùng, tình huống, hành vi mong đợi và lý do. Ví dụ: “Với khách hàng đang cần dời một lịch hẹn đã xác nhận, hiển thị thời gian mới và phí phát sinh trước nút xác nhận sẽ giúp họ hiểu đúng thay đổi mà không cần hỏi nhân viên”. Câu hỏi ở đây không phải “Màn hình có đẹp không?” mà là “Họ có phân biệt được lịch hiện tại với lịch mới và hiểu khoản phí trước khi cam kết không?”.

Trước khi làm mẫu, viết một bản ngắn:

- **Quyết định:** Chọn cách trình bày thông tin nào để tiếp tục phát triển?
- **Rủi ro chính:** Người dùng xác nhận nhầm thời gian hoặc không nhận ra phí.
- **Hành vi cần quan sát:** Tìm lịch cần đổi, chọn lịch mới, diễn giải đúng chi phí và kết quả của việc xác nhận.
- **Phạm vi mô phỏng:** Luồng đổi lịch từ trang chi tiết đến thông báo thành công, có nhánh quay lại sửa.
- **Phần cố ý bỏ qua:** Đăng nhập, xử lý thanh toán thật, gửi thông báo thật.
- **Hành động sau kiểm tra:** Sửa nếu có hiểu nhầm nghiêm trọng; kiểm tra tiếp phần chưa đủ bằng chứng; chỉ đề xuất triển khai khi các rủi ro đã được xử lý ở mức phù hợp.

Bản ngắn này giúp cả nhóm nhìn thấy lý do của từng chi tiết. Nếu một chi tiết không giúp kiểm tra giả thuyết, giảm nhiễu hoặc bảo vệ người tham gia thì có thể chưa cần làm.

### Phân biệt những rủi ro prototype có thể và không thể kiểm tra

- **Khả năng sử dụng:** Người dùng có biết phải làm gì, có hoàn thành tác vụ và nhận ra lỗi không? Prototype tương tác thường hữu ích.
- **Sự phù hợp của giải pháp:** Cách giải quyết có phù hợp với tình huống, kỳ vọng và quy trình hiện tại không? Prototype giúp đối thoại và quan sát, nhưng cần đặt trong bối cảnh người dùng thật.
- **Mức độ đáng làm:** Người dùng có thực sự gặp vấn đề đủ thường xuyên và đủ quan trọng để thay đổi hành vi không? Chỉ việc họ hiểu hoặc thích prototype chưa chứng minh điều này.
- **Tính khả thi kỹ thuật:** Hệ thống, dữ liệu và ràng buộc kỹ thuật có hỗ trợ cách làm không? Có thể cần thử nghiệm kỹ thuật riêng thay vì tăng độ bóng của giao diện.
- **Tính khả thi kinh doanh:** Giải pháp có vận hành được và tạo ra giá trị bền vững không? Một buổi thử prototype không chứng minh được chi phí phục vụ, khả năng giữ chân hay hiệu quả doanh thu.

Đặc biệt, “tôi sẽ dùng” và “tôi thấy hay” là phát biểu thái độ, không phải bằng chứng rằng người đó sẽ sử dụng thường xuyên hoặc trả tiền. Không nâng độ tin cậy của kết luận chỉ vì hình thức mẫu đã giống sản phẩm thật.

## 3. Chọn mức thấp, trung bình hay cao theo rủi ro

### Khi nên dùng độ trung thực thấp

Dùng phác thảo, sơ đồ luồng hoặc wireframe đơn giản khi còn nhiều cách tiếp cận, vấn đề chủ yếu nằm ở cấu trúc và việc sửa hướng cần rẻ, nhanh.

Phù hợp để:

- So sánh nhiều cách nhóm thông tin hoặc tổ chức bước thao tác.
- Làm rõ nhóm đang hiểu khác nhau ở đâu về nhu cầu và phạm vi giải pháp.
- Phát hiện sớm màn hình thừa, bước thiếu, nội dung không cần thiết.
- Thảo luận ý tưởng chưa chốt mà không tạo cảm giác đã cam kết xây dựng.

Giới hạn quan trọng: khung xám không cho thấy đầy đủ ảnh hưởng của màu, độ tương phản, độ dài chữ hay tương tác thực tế. Nếu người dùng phải tưởng tượng quá nhiều hoặc liên tục nghe giải thích, kết quả có thể phản ánh năng lực tưởng tượng và cách người điều phối hướng dẫn hơn là chất lượng giải pháp.

### Khi nên dùng độ trung thực trung bình

Đây thường là mức hữu ích khi hướng giải pháp đã rõ hơn và cần kiểm tra tác vụ đầu cuối. Bố cục ổn định, nội dung đủ thật, các tương tác chính hoạt động và có một số trạng thái quan trọng, nhưng chưa hoàn thiện mọi chi tiết hình ảnh.

Phù hợp để:

- Quan sát người dùng tìm điểm bắt đầu, di chuyển qua luồng và biết khi nào đã xong.
- Kiểm tra nhãn, hướng dẫn, thông báo lỗi và thông tin xác nhận.
- So sánh hai phương án bố trí mà không để khác biệt thị giác lấn át khác biệt cấu trúc.
- Làm rõ yêu cầu với kỹ sư trước khi quyết định phạm vi phát triển.

Giới hạn: điểm bấm ẩn, trường nhập giả hoặc chức năng quay lại không hoạt động có thể làm sai lệch tác vụ. Phải kiểm tra chính mẫu thử trước buổi nghiên cứu và ghi rõ các phần chưa mô phỏng.

### Khi nên dùng độ trung thực cao

Dùng khi câu hỏi thực sự phụ thuộc vào chi tiết cần gần trải nghiệm thực: phân cấp thị giác, tương tác tinh, trạng thái phức tạp, thiết bị hay công nghệ hỗ trợ.

Phù hợp để:

- Đánh giá người dùng có nhận ra hành động chính giữa các yếu tố cạnh tranh hay không.
- Kiểm tra hành vi nhập liệu, bàn phím, thao tác chạm, phản hồi sau hành động hoặc khôi phục dữ liệu.
- Thử các tình huống có hậu quả khó đảo ngược, trong đó thông tin cam kết và cơ chế sửa sai cần được thể hiện chính xác.
- Kiểm tra một phần hành vi có thể tiếp cận trong môi trường hỗ trợ thật, nếu công cụ mô phỏng thông thường không đáp ứng.

Độ trung thực cao tốn thêm công làm, sửa và bảo trì các nhánh. Nó cũng dễ khiến người xem nghĩ mọi thứ đã được quyết định. Không nên chọn mức cao chỉ vì sắp trình bày với lãnh đạo. Nếu mục tiêu chỉ là truyền đạt tầm nhìn, có thể cần hình ảnh hoàn thiện hơn, nhưng phải phân biệt buổi trình bày đó với nghiên cứu người dùng.

### Không bắt buộc đi qua đủ ba mức

Đây không phải quy trình cứng “thấp → trung bình → cao” cho mọi tính năng. Một thay đổi về cách nhóm mục trong menu có thể chỉ cần hai vòng wireframe rồi thử trên phiên bản triển khai. Một tương tác mới phụ thuộc thiết bị có thể cần mẫu bằng mã rất sớm để loại trừ rủi ro kỹ thuật. Sau một thử nghiệm chi tiết, nhóm cũng có thể quay về phác thảo nếu nhận ra hướng giải pháp chưa đúng.

Nguyên tắc là **tăng độ trung thực ở chiều đang giới hạn khả năng học**, không nâng đồng loạt mọi chiều.

## 4. Ma trận ra quyết định thực dụng

| Câu hỏi ưu tiên | Hiện vật khởi đầu hợp lý | Phần phải đủ thật | Phần có thể giản lược | Dấu hiệu cần đổi mẫu |
|---|---|---|---|---|
| Người dùng mong tìm chức năng ở đâu? | Wireframe hoặc cấu trúc điều hướng đơn giản | Nhãn, nhóm thông tin, điểm bắt đầu | Màu, hình minh họa, hiệu ứng | Lựa chọn bị ảnh hưởng mạnh bởi hình thức chưa có trong mẫu |
| Họ có hiểu điều kiện của một lựa chọn không? | Màn hình có nội dung cụ thể và tương tác chọn/xem lại | Câu chữ, đơn vị, thứ tự thông tin, điều kiện áp dụng | Chi tiết thương hiệu | Phải giải thích thay cho thông tin mẫu đang thiếu |
| Họ có hoàn thành một tác vụ nhiều bước không? | Prototype nối luồng với các nhánh quan trọng | Nhập/chọn, quay lại, xác nhận, lỗi có liên quan | Luồng ngoài phạm vi | Người dùng liên tục gặp điểm chết không thuộc vấn đề thiết kế |
| Hai cách bố trí nào dễ dùng hơn? | Hai mẫu có mức hoàn thiện tương đương | Cùng nội dung, tác vụ và quy tắc tương tác | Chi tiết không liên quan | Một mẫu đẹp hoặc đầy đủ hơn khiến việc so sánh không công bằng |
| Tương tác có dùng được trên thiết bị mục tiêu không? | Mẫu tương tác trên thiết bị, có thể cần mã | Kích thước, bàn phím, cử chỉ và phản hồi liên quan | Hệ thống nền không cần cho câu hỏi | Công cụ mô phỏng không tái hiện được hành vi cần quan sát |
| API hoặc dữ liệu có đáp ứng giải pháp không? | Thử nghiệm kỹ thuật có phạm vi hẹp, phối hợp kỹ sư | Ràng buộc dữ liệu, quy tắc, giới hạn kỹ thuật | Giao diện hoàn chỉnh | Chưa thử giả định kỹ thuật nhưng đã coi màn hình là bằng chứng khả thi |

Ma trận chỉ là điểm bắt đầu. Để chọn cuối cùng, cân nhắc thêm:

1. **Hậu quả của kết luận sai:** Một nhãn phụ có thể sửa dễ; một tương tác xác nhận giao dịch cần hiểu chính xác điều gì xảy ra.
2. **Mức chưa chắc chắn:** Nếu chưa biết cấu trúc nào hợp lý, cần nhiều phương án rẻ hơn là một phương án trau chuốt.
3. **Khả năng người tham gia hiểu mẫu:** Người quen xem thiết kế có thể đọc phác thảo dễ hơn người chưa từng thấy wireframe.
4. **Mức phụ thuộc vào bối cảnh:** Một tác vụ khi đang di chuyển khác với việc xem màn hình trên máy tính trong phòng họp.
5. **Chi phí tạo và sửa:** Tính cả công chuẩn bị dữ liệu, chạy thử, điều phối và cập nhật sau phát hiện mới, không chỉ thời gian vẽ màn hình đầu tiên.

Không có một số lượng màn hình, số giờ hay tỷ lệ hoàn thành chuẩn áp dụng cho mọi trường hợp. Chọn theo mức bằng chứng cần thiết để ra quyết định, không theo quy tắc “càng nhiều màn hình càng chắc”.

## 5. Xác định phạm vi mô phỏng: mỏng nhưng không đứt luồng

Một prototype hữu ích không cần mô phỏng cả sản phẩm, nhưng cần đủ liên tục cho tác vụ được kiểm tra. Có thể chọn một **lát cắt trải nghiệm**: chỉ một tình huống quan trọng, đi từ điểm bắt đầu hợp lý đến kết quả có thể nhận biết.

Với tác vụ đổi lịch, lát cắt có thể là:

```text
Xem lịch hiện tại
  → Chọn đổi lịch
  → Xem lựa chọn còn trống
  → Chọn thời gian mới
  → Xem lại thời gian và phí
  → Xác nhận
  → Nhận biết lịch đã được thay đổi
```

Tùy rủi ro, cần thêm nhánh: không còn thời gian phù hợp, quay lại sửa lựa chọn, dữ liệu thay đổi trước xác nhận, hoặc thao tác không thành công. Không cần dựng mọi nhánh có thể tưởng tượng; ưu tiên nhánh có khả năng làm sai quyết định nghiên cứu hoặc gây hại nếu bị bỏ qua.

### Các trạng thái thường bị quên

- **Trống:** Chưa có dữ liệu hay không có lựa chọn phù hợp khác nhau như thế nào?
- **Đang xử lý:** Sau khi bấm, người dùng có nhận biết hệ thống đang làm việc không?
- **Lỗi:** Thông báo có nêu điều gì xảy ra và cách tiếp tục không?
- **Thành công:** Người dùng có biết kết quả nào đã được lưu và bước tiếp theo là gì không?
- **Quay lại hoặc hủy:** Dữ liệu đã nhập có còn không, hệ quả của hủy có rõ không?
- **Thông tin thay đổi:** Một lựa chọn vừa hết hạn hoặc không còn hiệu lực được thể hiện ra sao?

Nếu độ trễ ảnh hưởng đến hành vi, đừng để mọi phản hồi xảy ra tức thời rồi kết luận rằng trải nghiệm chờ đã tốt. Tuy nhiên, độ trễ được giả lập cũng không chứng minh được hiệu năng của hệ thống thật.

### Giảm nhiễu mà không hướng dẫn đáp án

Nhãn nút, tên mục, số tiền và thông báo liên quan nên đủ thực tế. Văn bản giữ chỗ như “Lorem ipsum” có thể khiến người dùng bỏ qua phần nội dung đang cần kiểm tra. Ngược lại, không cần tạo hàng trăm bản ghi nếu vài trường hợp đại diện đã đủ cho câu hỏi.

Không dùng dữ liệu cá nhân thật chỉ để làm mẫu có vẻ chân thực. Ưu tiên dữ liệu tổng hợp, có độ dài, cấu trúc và trường hợp biên phù hợp. Khi mô phỏng tác vụ có tiền, tài khoản hay liên hệ bên ngoài, bảo đảm người tham gia hiểu rằng họ không thực hiện giao dịch thật và mẫu không tự gửi thông tin đi.

Nếu công cụ tự làm nổi điểm bấm khi người dùng nhấn sai, hành vi đó có thể vô tình chỉ đường. Tắt trợ giúp không cần thiết khi có thể; nếu không tắt được, ghi nhận đây là hạn chế thay vì coi kết quả như hành vi không được hỗ trợ.

## 6. Sản phẩm mẫu: chọn mẫu cho tính năng tự đổi lịch hẹn

### Bối cảnh giả định

Một nền tảng đặt lịch dịch vụ nhận thấy khách hàng phải nhờ bộ phận hỗ trợ khi muốn đổi giờ. Nhóm đang cân nhắc tính năng tự đổi lịch. Mục tiêu sản phẩm là giảm việc liên hệ không cần thiết mà vẫn giúp khách hàng hiểu đúng lịch mới và phí áp dụng.

Đây là tình huống minh họa tự xây dựng, không phải số liệu từ một doanh nghiệp thực. Các quy tắc dưới đây chỉ dùng trong bài:

- Khách hàng đã có một lịch hẹn được xác nhận.
- Chỉ được tự đổi khi còn ít nhất 24 giờ trước giờ hẹn hiện tại.
- Lần đổi hợp lệ trong tình huống kiểm tra phát sinh phí 30.000 đồng.
- Lịch cũ vẫn giữ nguyên cho đến khi khách xác nhận lịch mới và hệ thống báo thành công.
- Nếu thời gian mới không còn trống trước lúc xác nhận, phải cho khách chọn lại; không tự hủy lịch cũ.

Nhóm không kiểm tra cả nhu cầu thị trường trong buổi này. Họ đang kiểm tra một rủi ro cụ thể của cách thể hiện giải pháp: **khách có hiểu mình sẽ đổi sang thời gian nào, mất bao nhiêu phí và lúc nào lịch cũ bị thay thế không?**

### Lượt đầu: phác thảo hai cách tổ chức

Nhóm vẽ hai phương án:

- **Phương án A:** Chọn thời gian mới, sau đó xem lại lịch cũ, lịch mới và phí trên màn hình xác nhận.
- **Phương án B:** Trong lúc chọn thời gian mới luôn có một vùng tóm tắt cập nhật lịch cũ, lịch mới và phí.

Ở lượt này, nhóm có thể dùng wireframe thị giác thấp với nội dung gần thật để thảo luận cấu trúc, rà soát bước và phát hiện giả định mâu thuẫn. Kỹ sư chỉ ra cần xử lý trường hợp khung giờ vừa hết chỗ. Bộ phận hỗ trợ muốn thể hiện rõ lịch cũ chưa bị hủy khi khách còn đang chọn.

Các ý kiến nội bộ giúp làm rõ giải pháp, nhưng chưa chứng minh khách hàng sẽ hiểu. Nhóm không ghi “đã kiểm chứng thành công” chỉ vì cuộc họp thống nhất phương án.

### Lượt tiếp theo: prototype tương tác có nội dung chính xác

Để quan sát tác vụ, nhóm chọn mẫu thị giác trung bình, nội dung cao và tương tác đủ cho luồng đổi lịch. Mẫu có:

1. Lịch hiện tại: 10:00 ngày 18/06/2027.
2. Hai lựa chọn mới, trong đó tác vụ có thể được hoàn thành bằng 14:00 ngày 19/06/2027.
3. Thông tin phí đổi lịch 30.000 đồng, ghi rõ đây là phí phát sinh của lần đổi.
4. Màn hình xem lại thể hiện rõ lịch cũ và lịch mới.
5. Hành động quay lại để thay lựa chọn mà không mất trạng thái cần thiết.
6. Nhánh một lựa chọn không còn trống trước xác nhận.
7. Thông báo thành công cho biết lịch nào hiện còn hiệu lực.

Giả sử thời điểm trong tình huống là 09:00 ngày 16/06/2027, theo cùng giờ địa phương. Từ thời điểm đó đến lịch cũ là 49 giờ, nên đáp ứng điều kiện còn ít nhất 24 giờ. Việc đưa rõ mốc thời gian tránh để người học hoặc người tham gia phải tự đoán điều kiện hợp lệ.

Nhóm chưa cần hình ảnh dịch vụ hoàn chỉnh, chương trình tích điểm hay luồng đăng nhập. Chúng không giúp trả lời câu hỏi hiện tại. Nhóm cũng không thu phí thật; phần xử lý sau xác nhận chỉ được mô phỏng.

### Sản phẩm đầu ra: bản đặc tả prototype có thể dựng và nghiệm thu

**Phiên bản DL-01, phạm vi:** Dùng dữ liệu tổng hợp và đồng hồ mô phỏng cố định tại 09:00 ngày 16/06/2027; mọi mốc giờ cùng giờ địa phương. Lịch hiện tại là 10:00 ngày 18/06/2027; hai lựa chọn ban đầu là 14:00 và 16:00 ngày 19/06/2027. Nhánh chuẩn dùng 14:00; nhánh xung đột được người điều phối đặt trước buổi thử, không thay đổi tùy ý theo người tham gia. Mẫu không nối đặt chỗ, thanh toán hay gửi thông báo thật.

Bản DL-01 dưới đây chọn cấu trúc A để kiểm tra trước: tách bước chọn khỏi bước xem lại, nhưng đưa phí ngay từ màn chọn. Đây là lựa chọn khởi đầu để học hỏi, không phải kết luận A tốt hơn B; muốn so sánh phải dựng B với dữ liệu và tương tác tương đương.

| Màn hình hoặc trạng thái | Nội dung phải có | Tương tác và kết quả mô phỏng |
|---|---|---|
| S1. Chi tiết lịch hiện tại | “Lịch hiện tại: 10:00 ngày 18/06/2027”; “Bạn có thể tự đổi khi còn ít nhất 24 giờ”; nhãn mẫu thử | “Đổi lịch” mở S2; không thay lịch hiện tại |
| S2. Chọn lịch mới | Hai giờ 14:00, 16:00 ngày 19/06/2027; “Phí phát sinh khi đổi thành công: 30.000 đồng” | Chọn một giờ rồi “Xem lại” mở S3; hủy trở về S1, lịch cũ giữ nguyên |
| S3. Xem lại thay đổi | Lịch cũ; lịch mới đã chọn; “Phí đổi lịch: 30.000 đồng, không phải tổng giá dịch vụ”; “Lịch cũ chỉ được thay thế khi đổi thành công” | “Sửa lựa chọn” về S2 và giữ giờ đang chọn; “Xác nhận đổi lịch” vào S4 |
| S4. Đang xử lý | “Đang đổi lịch, vui lòng chờ”; không hiển thị thành công sớm | Vô hiệu hóa xác nhận lặp trong lúc chờ; phản hồi giả lập theo kịch bản chuẩn hoặc xung đột đã chọn |
| S5. Đổi thành công | “Lịch hiện tại: 14:00 ngày 19/06/2027”; “Lịch 10:00 ngày 18/06/2027 đã được thay thế”; “Phí đổi lịch: 30.000 đồng” | “Xem lịch hiện tại” về S1 với lịch mới; nếu chọn 16:00 thì mọi nơi phải hiển thị 16:00 nhất quán |
| E1. Khung giờ vừa hết chỗ | “Khung giờ đã chọn không còn trống. Lịch 10:00 ngày 18/06/2027 của bạn vẫn giữ nguyên. Chưa phát sinh phí đổi lịch” | “Chọn giờ khác” về S2, bỏ giờ hết chỗ và không giữ lựa chọn không hợp lệ; có thể chọn 16:00 rồi tiếp tục S3–S5 |
| E2. Không còn giờ phù hợp | “Chưa có khung giờ phù hợp. Lịch hiện tại vẫn giữ nguyên” | Không có nút xác nhận đổi; cho về S1, không mô phỏng hủy hay thu phí |

Trong lần chạy nhánh chuẩn, người tham gia đi S1 → S2 → S3 → S4 → S5. Trong lần chạy xung đột, họ đi S1 → S2 → S3 → S4 → E1 → S2 → S3 → S4 → S5 hoặc chủ động dừng để giữ lịch cũ. Nếu cả hai lựa chọn đều hết chỗ, S2 chuyển E2. Các kết quả này là trạng thái của mô hình nghiên cứu, chưa chứng minh cơ chế đặt chỗ thực có tính toàn vẹn.

**Tiêu chí nghiệm thu hiện vật trước khi thử:**

| Mã | Given – Khi đã có | When – Khi thực hiện | Then – Kết quả cần thấy |
|---|---|---|---|
| AC1 | Lịch cũ còn 49 giờ và kịch bản chuẩn được chọn | Chọn 14:00 ngày 19/06/2027, xem lại rồi xác nhận | S3 thể hiện đủ lịch cũ, lịch mới và phí; chỉ S5 mới hiển thị lịch mới là hiện tại |
| AC2 | S3 đang chọn 14:00 | Quay lại chọn 16:00 và xem lại | S3 đổi sang 16:00, phí vẫn là 30.000 đồng, không sót giờ 14:00 trong tóm tắt |
| AC3 | Kịch bản xung đột được chọn và lịch cũ còn hiệu lực | Xác nhận giờ 14:00 đã hết chỗ | Hiển thị E1, không báo thành công, không phát sinh phí và không thay lịch cũ; chọn được 16:00 để thử lại |
| AC4 | Đồng hồ mô phỏng trong ca biên là 10:00 ngày 17/06/2027 | Mở tác vụ đổi lịch | Còn đúng 24 giờ nên được mở S2; ca riêng lúc 10:01 cùng ngày không được tự đổi và phải giữ lịch cũ |
| AC5 | Người dùng chưa xác nhận hoặc đang ở E2 | Hủy hoặc quay về chi tiết lịch | S1 vẫn hiển thị lịch cũ; không có thông báo đổi thành công hay phí đã phát sinh |

Các ca AC4 là các lần chạy độc lập với đồng hồ mô phỏng riêng, không làm thời gian tự nhảy giữa buổi thử chính. Tiêu chí này nghiệm thu tính nhất quán của mẫu; tiêu chí nghiên cứu vẫn là người tham gia có tự diễn giải đúng thời gian, phí và trạng thái hay không.

**Ba quyết định thiết kế cần bảo vệ:**

1. **Nội dung cao nhưng thị giác vừa đủ:** Ngày giờ và nhãn phí chính xác là điều kiện để quan sát hiểu nhầm. Ảnh thương hiệu chưa giúp trả lời câu hỏi nên không nằm trong phạm vi đầu tư.
2. **Mô phỏng quay lại và xung đột, không chỉ đường đúng:** Các nhánh làm lộ cách người dùng hiểu trạng thái và phục hồi. Nếu chỉ nút đúng hoạt động, kết quả hoàn thành có thể do mẫu dẫn đường.
3. **Tách cam kết khỏi lựa chọn tạm:** S3 và S4 chưa thay lịch cũ; chỉ kết quả thành công mới thay trạng thái trong mô hình. Điều này giúp kiểm tra sự hiểu biết về hệ quả, nhưng tính đúng của hệ thống thật phải được kỹ sư kiểm chứng riêng.

### Nhiệm vụ và câu hỏi kiểm tra

Có thể giao nhiệm vụ trung tính: “Bạn có lịch hẹn này nhưng cần chuyển sang chiều hôm sau. Hãy thực hiện theo cách bạn thấy phù hợp. Đây là mẫu thử, không có đặt lịch hay thanh toán thật.” Không đọc tên nút cần bấm và không nói trước “hãy kiểm tra phí ở màn hình xác nhận”.

Quan sát đường đi, điểm do dự, lần quay lại và hành động xác nhận. Trước khi người dùng cam kết, nếu cần kiểm tra mức hiểu, có thể hỏi: “Nếu tiếp tục ở đây, điều gì sẽ thay đổi?”. Câu hỏi đó phải được dùng nhất quán trong kế hoạch và kết quả không được báo cáo như hoàn toàn không có tác động của người điều phối. Cũng có thể kiểm tra mức hiểu sau tác vụ nếu phù hợp hơn với mục tiêu nghiên cứu.

Sau khi kết thúc, có thể hỏi:

- Lịch nào hiện còn hiệu lực? Vì sao bạn nghĩ vậy?
- Bạn hiểu khoản 30.000 đồng là khoản gì?
- Nếu khung giờ đã chọn không còn trống, bạn nghĩ lịch ban đầu sẽ thế nào?

Không hỏi theo kiểu gợi đáp án như “Bạn đã thấy phí 30.000 đồng rất rõ rồi đúng không?”.

### Minh họa cách diễn giải phát hiện

Giả sử trong một lượt thử định tính có năm người tham gia phù hợp với tình huống: ba người hiểu đúng cả thời gian và phí; một người xác nhận nhưng nghĩ 30.000 đồng là tổng giá dịch vụ; một người bị kẹt vì nút quay lại trong prototype không hoạt động.

Không nên gom tất cả thành một tỷ lệ thành công rồi dùng nó để khẳng định chất lượng cho toàn bộ khách hàng. Cần tách:

| Quan sát giả định | Loại vấn đề có thể có | Hành động tiếp theo |
|---|---|---|
| Ba người diễn giải đúng các thông tin chính | Dấu hiệu phương án có thể hiểu được trong bối cảnh đã thử | Giữ lại điều đang có hiệu quả; không suy rộng thành mức thành công của toàn bộ người dùng |
| Một người hiểu phí đổi thành tổng giá | Vấn đề nội dung hoặc cách nhóm thông tin, cần xem lại diễn biến | Làm rõ nhãn và quan hệ giữa giá dịch vụ với phí phát sinh, rồi thử lại |
| Một người không quay lại được vì điểm bấm hỏng | Lỗi của hiện vật, chưa phải bằng chứng người dùng không biết quay lại | Sửa mẫu, đánh dấu dữ liệu phần đó bị giới hạn và kiểm tra lại |

Số người trong ví dụ chỉ phục vụ minh họa cách đọc dữ liệu, không phải quy mô chuẩn cho mọi nghiên cứu. Với mẫu nhỏ định tính, cần giữ lại số đếm, bối cảnh và mức độ nghiêm trọng của từng vấn đề; không dùng một tỷ lệ đẹp để che một lỗi có thể dẫn đến cam kết nhầm.

### Khi nào tăng độ trung thực trong ví dụ này?

Nếu nhãn đã rõ nhưng người dùng vẫn không nhìn thấy phí vì phân cấp thị giác cạnh tranh, tăng độ thật của bố cục, cỡ chữ và tương phản là hợp lý. Nếu họ gặp khó khi bàn phím mở hoặc khi dùng trình đọc màn hình, cần mẫu có thể kiểm tra hành vi đó trên thiết bị và công nghệ liên quan.

Nếu rủi ro chuyển sang việc hai người cùng chọn một lịch trống, cần kiểm tra quy tắc và hệ thống đặt chỗ với kỹ sư. Vẽ thêm hiệu ứng chuyển màn hình không trả lời được câu hỏi đó. Như vậy, phát hiện mới quyết định bước tiếp theo; không phải cứ hết một buổi thử là tự động nâng mọi thứ lên mức cao.

## 7. Tổ chức kiểm tra để không nhầm chất lượng mẫu với chất lượng giải pháp

### Trước buổi kiểm tra

- Chọn người tham gia có nhu cầu, kinh nghiệm hoặc bối cảnh liên quan, thay vì chỉ lấy đồng nghiệp đang sẵn có rồi suy rộng.
- Xác định tác vụ, dấu hiệu hoàn thành và những hiểu nhầm nghiêm trọng cần quan sát trước khi xem kết quả.
- Chạy thử tất cả đường đi cần thiết: bấm sai, quay lại, thay lựa chọn, hủy và thử lại.
- Kiểm tra nội dung và dữ liệu có nhất quán giữa các màn hình hay không.
- Liệt kê phần chưa hoạt động, cách người điều phối xử lý và ảnh hưởng có thể có đến kết quả.
- Giải thích người tham gia đang thử một mô hình, không phải bản thân họ đang bị đánh giá; thông báo phù hợp về ghi âm, ghi hình nếu có.

Khi so sánh hai phương án, giữ các yếu tố không liên quan tương đương: cùng dữ liệu, nội dung, kích thước thiết bị và mức hoàn thiện. Có thể đổi thứ tự xuất hiện giữa các người tham gia để giảm ảnh hưởng của việc đã học tác vụ, nhưng vẫn cần ghi nhận giới hạn nếu cùng một người trải nghiệm cả hai.

### Trong buổi kiểm tra

Quan sát trước khi giải thích. Nếu người dùng không hiểu, đừng lập tức “cứu” họ bằng cách kể điều sản phẩm tương lai sẽ làm. Việc người điều phối thay thế cho giao diện khiến nhóm khó biết thiết kế tự nó có đủ rõ không.

Khi buộc phải hỗ trợ do phần mô phỏng thiếu, ghi lại thời điểm và nội dung hỗ trợ. Sau đó không gộp hoàn thành có hỗ trợ với hoàn thành độc lập. Nếu điểm bấm hỏng làm tác vụ không thể tiếp tục, có thể chuyển sang câu hỏi khác phù hợp, nhưng phải tách dữ liệu của đoạn bị hỏng.

Nếu mô phỏng thủ công phản hồi phía sau, chẳng hạn người điều phối thay màn hình theo lựa chọn của người dùng, hãy dùng quy tắc phản hồi nhất quán. Không để người điều phối tự đưa ra câu trả lời thông minh hơn hệ thống dự kiến rồi kết luận giải pháp sẽ hoạt động tốt.

### Sau buổi kiểm tra

Tách ba lớp trong ghi chép:

1. **Quan sát:** Người dùng bấm, nói hoặc làm gì trong hoàn cảnh nào?
2. **Diễn giải:** Điều đó có thể phản ánh vấn đề gì? Có lời giải thích khác không?
3. **Quyết định:** Sửa gì, giữ gì, kiểm tra lại gì và phần nào chưa đủ bằng chứng?

Ví dụ, “người dùng đọc màn hình trong 20 giây” là quan sát. “Thông tin quá khó hiểu” là một diễn giải, cần đối chiếu họ đang đọc gì và hiểu được gì. Không tự coi thời gian lâu hơn là thất bại: với hành động cần thận trọng, đọc kỹ có thể là hành vi mong muốn.

Nếu ghi thời gian hoàn thành, phải ghi cả sự chậm trễ do mẫu, thao tác điều phối và điều kiện thiết bị. Thời gian trên prototype không mặc nhiên là dự báo thời gian trên sản phẩm thật.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| Làm đẹp trước khi thống nhất vấn đề | Mẫu hoàn thiện khiến cuộc họp xoay quanh màu sắc khi nhu cầu chưa rõ; công sửa hướng tăng | “Chốt màu rồi tìm người thử” → viết quyết định cần đưa ra, phác thảo vài cách tiếp cận rồi chỉ hoàn thiện chi tiết phục vụ câu hỏi |
| Dùng nội dung giữ chỗ cho bước có phí | Người dùng không thể hiểu điều kiện chưa tồn tại; kết quả không trả lời được giả thuyết | “Nội dung phí ở đây” → “Phí đổi lịch: 30.000 đồng, không phải tổng giá dịch vụ”, đặt trước xác nhận; vẫn có thể dùng khung xám |
| Chỉ cho nút trên đường đúng hoạt động | Mẫu ép thành công và che lỗi điều hướng hoặc phục hồi | “Chỉ nối nút Tiếp tục” → nối cả quay lại, hủy và nhánh hết chỗ liên quan; chạy thử mọi đường cần quan sát |
| Đánh đồng bản trình diễn với thử nghiệm | Người trình bày biết sẵn đường đi và giải thích thay giao diện; sự trôi chảy không phải hành vi độc lập | “Tôi bấm mẫu rồi hỏi có dễ không” → giao tác vụ trung tính, để người tham gia tự chọn, ghi mọi lần hỗ trợ |
| Quy lỗi cho người dùng khi hiện vật hỏng | Trường nhập chỉ là ảnh hoặc điểm bấm hỏng không chứng minh thiết kế khó dùng | “Người dùng không biết nhập” → kiểm tra khả năng nhập của mẫu, sửa hiện vật, đánh dấu đoạn dữ liệu bị ảnh hưởng và thử lại |
| Coi prototype là hợp đồng giao hàng | Hình thức giống thật làm bên liên quan tưởng đã có hệ thống và lịch bàn giao; số liệu giả dễ bị coi là số thật | “Đã gần xong sản phẩm” → kèm phiên bản, mục đích, phạm vi hoạt động, dữ liệu giả lập và phần chưa kiểm chứng mỗi lần chia sẻ |
| Đưa mã thử nghiệm thẳng vào vận hành vì đã tốn công viết | Mã có thể thiếu kiểm soát dữ liệu, kiểm thử, xử lý lỗi và khả năng bảo trì; chi phí chìm lấn át bằng chứng | “Chạy được mẫu là phát hành” → nhờ kỹ sư đánh giá riêng khả năng tái sử dụng và lập yêu cầu chất lượng vận hành trước quyết định triển khai |
| Nâng thị giác khi câu hỏi thực ra thuộc hệ thống nền | Hiệu ứng mới không kiểm tra được tranh chấp đặt chỗ hoặc hiệu năng; nhóm tiêu công mà rủi ro vẫn còn | “Thêm chuyển cảnh để chứng minh giữ chỗ” → giữ mẫu cho câu hỏi giao diện và phối hợp kỹ sư kiểm chứng quy tắc, dữ liệu, xung đột trong môi trường phù hợp |

## 8. Vai trò của Product Manager và cách nối kết quả với ưu tiên

Product Manager không cần quyết định một mình từng chi tiết thiết kế. Vai trò chính là giữ cho việc làm mẫu phục vụ quyết định sản phẩm:

- Làm rõ vấn đề người dùng và giả định rủi ro cần kiểm tra.
- Thống nhất với nhà thiết kế những thuộc tính cần mô phỏng, những lựa chọn cần so sánh và phạm vi có thể bỏ qua.
- Nhờ kỹ sư xác định giới hạn của công cụ, giả định hệ thống và phần cần thử nghiệm kỹ thuật riêng.
- Cùng người nghiên cứu hoặc người điều phối xây dựng tác vụ, tiêu chí và cách đọc kết quả.
- Giải thích với các bên liên quan vì sao chưa cần làm mọi thứ đẹp hoặc vì sao một chi tiết tưởng nhỏ lại phải gần thực tế.
- Dùng kết quả để cập nhật phạm vi, thứ tự ưu tiên và quyết định đầu tư, không chỉ để tạo danh sách chỉnh giao diện.

Có thể tóm tắt một vòng làm mẫu trong bản ghi sau:

| Nội dung cần lưu | Ví dụ trong tình huống đổi lịch |
|---|---|
| Quyết định đang chờ | Có tiếp tục phương án xác nhận đổi lịch hiện tại không? |
| Giả định được kiểm tra | Khách hiểu lịch mới, phí phát sinh và thời điểm lịch cũ bị thay thế |
| Mức mô phỏng | Thị giác trung bình; nội dung và trạng thái chính gần thật; hệ thống đặt chỗ giả lập |
| Điều đã quan sát | Hành vi, số đếm trong mẫu thử, các hiểu nhầm và sự hỗ trợ cần thiết |
| Điều chưa biết | Hiệu năng thực, xung đột đặt chỗ thực, tỷ lệ sử dụng sau ra mắt |
| Quyết định tiếp theo | Sửa cách ghi phí, kiểm tra lại hiểu nhầm, thử ràng buộc đặt chỗ với kỹ sư |

Kết quả “người dùng hoàn thành tác vụ trên mẫu” có thể giảm rủi ro khả năng sử dụng, nhưng chưa đủ để cam kết một mục tiêu kinh doanh. Trước khi ra mắt vẫn cần kế hoạch kiểm tra trên sản phẩm triển khai, đo lỗi, theo dõi hành vi thật và đánh giá kết quả theo mục tiêu. Prototype giúp giảm rủi ro trước đầu tư; dữ liệu sau ra mắt giúp điều chỉnh hướng phát triển.

## Bài thực hành

### Bài 1. Chọn mức đầu tư cho một câu hỏi cụ thể

Tiếp tục tình huống đổi lịch ở mục 6. Nhóm có một ngày làm việc để chuẩn bị nghiên cứu. Ba đề xuất được đưa ra:

- A: Làm toàn bộ hành trình từ tạo tài khoản đến đánh giá dịch vụ với hình ảnh thương hiệu hoàn chỉnh.
- B: Làm luồng đổi lịch có nội dung, lựa chọn, phí, quay lại và kết quả nhất quán; dùng kiểu thị giác đơn giản.
- C: Chỉ làm ba ảnh tĩnh, không có ngày giờ hoặc số tiền cụ thể, rồi hỏi người dùng có thích tính năng không.

Hãy thực hiện:

1. Chọn đề xuất phù hợp nhất với câu hỏi “khách có hiểu đúng thời gian và phí trước khi xác nhận không?”, giải thích điều đánh đổi.
2. Mô tả độ trung thực theo ít nhất bốn chiều, không chỉ dùng nhãn thấp/trung bình/cao.
3. Liệt kê một luồng chính và hai nhánh cần kiểm tra; giải thích vì sao chúng quan trọng.
4. Viết một nhiệm vụ trung tính và một câu hỏi kiểm tra mức hiểu không gợi đáp án.
5. Nêu hai kết luận được phép và hai kết luận không được phép rút ra từ buổi thử này.
6. Chọn một phát hiện giả định khiến nhóm phải tăng độ trung thực, cùng một phát hiện khiến nhóm nên đổi phương pháp thay vì tiếp tục đánh bóng prototype.

### Bài 2. Xử lý biên thời gian và xung đột

Một ca thử độc lập có lịch cũ 10:00 ngày 20/08/2027; quy tắc là còn **ít nhất 24 giờ** mới được tự đổi và chỉ phát sinh phí 30.000 đồng khi đổi thành công. Tất cả dùng cùng giờ địa phương. Hai giờ mới là 14:00 và 16:00 ngày 21/08/2027. Xét riêng từng ca: (a) hiện tại 10:00 ngày 19/08; (b) hiện tại 10:01 ngày 19/08; (c) tại 09:00 ngày 19/08 người dùng chọn 14:00, nhưng giờ đó hết chỗ trước xác nhận.

Đầu ra: Viết bảng ba ca gồm điều kiện có được tự đổi hay không, thông báo cần hiện, lịch còn hiệu lực và phí phát sinh. Với ca (c), thêm một tiêu chí Given–When–Then cho thao tác chọn lại 16:00 và nêu những chiều phải mô phỏng đủ thật; không cần thiết kế lại cả sản phẩm.

### Bài 3. Tách lỗi hiện vật khỏi phát hiện về giải pháp

Một nhóm thử tính năng nhập mã giảm giá bằng prototype trên điện thoại. Bốn quan sát độc lập: P1 không nhập được vì trường chỉ là ảnh; P2 nhập được nhưng hiểu “giảm tối đa 50.000 đồng” thành “mọi đơn đều giảm 50.000 đồng”; P3 chỉ tìm thấy nút Áp dụng sau khi công cụ làm nổi điểm bấm; P4 nhập sai rồi sửa đúng, nhưng bản mẫu vẫn giữ thông báo lỗi cũ. Đây là dữ liệu giả định, chưa có bản triển khai.

Đầu ra: Lập bảng cho cả bốn quan sát với phân loại ban đầu, giới hạn kết luận và hành động tiếp theo. Sau đó chọn một thay đổi về độ trung thực hoặc thiết lập công cụ phải làm trước vòng thử mới; giải thích vì sao không thể gộp cả bốn thành số người “không biết dùng mã giảm giá”.

### Bài 4. Thiết kế gói kiểm chứng cho luồng sửa địa chỉ

Một ứng dụng giao hàng giả định cho sửa địa chỉ chỉ khi đơn ở trạng thái “Chờ cửa hàng xác nhận”. Khi chuyển sang “Đã giao cho đơn vị vận chuyển” thì khóa sửa. Mục tiêu nghiên cứu: người dùng có nhận ra việc sửa đã được lưu hay chưa và có biết làm gì nếu trạng thái đơn thay đổi ngay trước khi lưu không? Nhóm có hai ngày, thiết bị mục tiêu là điện thoại; chỉ dùng dữ liệu tổng hợp, không cập nhật đơn thật.

Đầu ra: Soạn bản brief gồm quyết định chờ xử lý, ít nhất bốn chiều độ trung thực có lý do, luồng đầu cuối và một nhánh trạng thái thay đổi. Viết ba tiêu chí Given–When–Then, một nhiệm vụ trung tính, hai điều quan sát và hai kết luận chưa được phép rút ra. Cuối cùng nêu một dấu hiệu cần nâng độ trung thực và một dấu hiệu cần kiểm chứng kỹ thuật riêng.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.**

**B là lựa chọn khởi đầu phù hợp nhất với câu hỏi đã cho.** A dành công cho nhiều phần chưa giúp kiểm tra rủi ro chính, làm giảm thời gian sửa sau phát hiện. C thiếu chính dữ liệu mà người dùng cần để thể hiện mức hiểu, còn câu hỏi về sự yêu thích không kiểm tra việc hiểu thời gian và phí. Nếu mục tiêu nghiên cứu đổi, lựa chọn cũng có thể đổi.

Một cấu hình hợp lý là: thị giác đơn giản nhưng rõ thứ bậc; nội dung cụ thể; dữ liệu ngày giờ và tiền nhất quán; tương tác đủ chọn, xem lại, sửa, xác nhận; hệ thống nền giả lập và được công bố là mẫu thử. Hai nhánh nên xem xét là quay lại thay giờ và khung giờ mới không còn trống trước xác nhận, vì chúng kiểm tra sự hiểu biết về trạng thái và khả năng phục hồi.

Luồng chính là xem lịch hiện tại → chọn đổi → chọn giờ mới → xem lại lịch cũ, lịch mới và phí → xác nhận → nhận biết lịch mới có hiệu lực. Luồng này cần liền mạch để quan sát cả việc chọn và hiểu hệ quả, không chỉ khả năng tìm nút mở tính năng.

Có thể kết luận rằng một người tham gia cụ thể đã hoặc chưa diễn giải đúng phí trong điều kiện thử; hoặc một nhãn gây nhầm cần sửa. Chưa thể kết luận tỷ lệ khách tự đổi lịch ngoài thực tế, mức giảm chi phí hỗ trợ, hiệu năng hệ thống hay khả năng giữ chân chỉ từ buổi này.

Nếu thông tin đúng nhưng bị bỏ qua do phân cấp thị giác, tăng độ trung thực thị giác ở phần liên quan là hợp lý. Nếu không biết hệ thống có bảo toàn lịch cũ khi xung đột đặt chỗ hay không, cần kiểm tra kỹ thuật và quy tắc nghiệp vụ, không phải thêm màu hay hiệu ứng.

Một nhiệm vụ trung tính là: “Bạn cần chuyển lịch hẹn hiện tại sang chiều hôm sau; hãy thực hiện theo cách bạn thấy phù hợp. Đây là mẫu thử, không có giao dịch thật”. Câu hỏi mức hiểu có thể là “Nếu tiếp tục ở đây, điều gì sẽ thay đổi?”. Cách viết không chỉ tên nút hoặc đọc hộ khoản phí; cần ghi nhận thời điểm hỏi vì câu hỏi vẫn có thể tác động đến hành vi.

**Bài 2.**

| Ca độc lập | Được tự đổi? | Thông báo và trạng thái đầu ra | Phí phát sinh |
|---|---|---|---|
| (a) 10:00 ngày 19/08 | Có, còn đúng 24 giờ | Hiển thị lựa chọn; lịch 10:00 ngày 20/08 vẫn hiệu lực cho đến khi đổi thành công | Chưa có phí khi mới mở; 30.000 đồng chỉ sau thành công |
| (b) 10:01 ngày 19/08 | Không, chỉ còn 23 giờ 59 phút | “Lịch hẹn còn dưới 24 giờ nên không thể tự đổi”; giữ lịch 10:00 ngày 20/08, không mở bước xác nhận | Không |
| (c) 09:00 ngày 19/08, giờ 14:00 hết chỗ | Đủ điều kiện thời gian nhưng không được xác nhận giờ đã hết | Nêu giờ đã chọn không còn trống, lịch 10:00 ngày 20/08 vẫn giữ nguyên; cho chọn 16:00 | Không cho lần lỗi |

Given lịch cũ còn hiệu lực và 16:00 ngày 21/08 còn trống; When người dùng chọn lại 16:00, xem lại và xác nhận thành công; Then lịch mới hiển thị nhất quán là 16:00 ngày 21/08, lịch cũ được thay thế và phí là 30.000 đồng. Phải mô phỏng đúng nội dung ngày giờ, quy tắc biên, tương tác chọn lại và trạng thái thành công/lỗi vì đó là bằng chứng cho mức hiểu; màu thương hiệu chưa phải điều kiện. Các ca độc lập không cộng dồn thay đổi trạng thái hay phí.

**Bài 3.**

| Quan sát | Phân loại ban đầu và giới hạn kết luận | Hành động tiếp theo |
|---|---|---|
| P1 | Lỗi hiện vật; không suy ra người dùng không biết nhập | Cho trường hoạt động hoặc đổi công cụ rồi thử lại thao tác nhập |
| P2 | Nghi vấn vấn đề nội dung; chưa biết cách trình bày nào sửa được | Làm rõ điều kiện áp dụng và mức trần bằng giá trị đơn cụ thể rồi kiểm tra cách diễn giải |
| P3 | Hành vi bị công cụ hỗ trợ; không tính là tự tìm thấy độc lập | Tắt làm nổi điểm bấm nếu có thể; nếu không, đổi cách dựng hoặc ghi giới hạn và tách dữ liệu |
| P4 | Bất nhất trạng thái của mẫu; chưa chứng minh người dùng không biết sửa mã | Cho thông báo lỗi biến mất khi dữ liệu hợp lệ, chạy lại đường sửa sai |

Ưu tiên nâng tương tác và trạng thái để nhập, sửa, áp dụng hoạt động nhất quán; đồng thời loại trợ giúp chỉ đường. Nếu chưa sửa hiện vật, vòng thử tiếp vẫn trộn lỗi công cụ với vấn đề giải pháp. Bốn quan sát có nguyên nhân khác nhau và P3 có hỗ trợ nên không thể báo cáo như bốn thất bại sử dụng cùng loại.

**Bài 4.**

- **Quyết định:** Có tiếp tục cách thể hiện lưu địa chỉ hiện tại hay cần sửa trước khi triển khai? Chưa dùng buổi thử để cam kết giảm tỷ lệ giao sai.
- **Cấu hình:** Thị giác đơn giản nhưng trạng thái lưu dễ phân biệt; nội dung dùng địa chỉ tổng hợp có dấu và đủ dài; tương tác cho nhập, xem lại, lưu, quay lại; dữ liệu/trạng thái có cả được sửa, đang lưu, thành công và bị khóa. Dùng điện thoại để quan sát bàn phím và vùng nút, không mặc nhiên cần hệ thống đơn thật.
- **Luồng:** Chi tiết đơn → sửa địa chỉ → xem lại → đang lưu → thành công → chi tiết với địa chỉ mới. Nhánh thay đổi: lúc bấm lưu, trạng thái mô phỏng chuyển “Đã giao cho đơn vị vận chuyển” → báo không thể sửa → quay về xem địa chỉ còn hiệu lực, không báo lưu thành công.
- **AC1:** Given đơn đang chờ xác nhận và địa chỉ mới hợp lệ; When lưu thành công; Then chi tiết đơn hiển thị địa chỉ mới và thông báo đã lưu, vì người dùng cần nhận ra kết quả cuối.
- **AC2:** Given đơn đã chuyển sang vận chuyển trước lúc lưu; When người dùng gửi thay đổi; Then báo bị khóa, giữ địa chỉ cũ và không hiển thị thành công, vì tránh cam kết giả.
- **AC3:** Given đang xem lại nhưng chưa lưu; When hủy sửa; Then chi tiết đơn vẫn hiển thị địa chỉ cũ, vì chỉnh nháp chưa phải cập nhật có hiệu lực.
- **Nhiệm vụ:** “Bạn cần nhận đơn ở địa chỉ khác. Hãy xử lý theo cách bạn thấy phù hợp; đây là mẫu thử và không đổi đơn thật”. Quan sát người dùng nói địa chỉ nào hiện hiệu lực và họ chọn làm gì sau nhánh bị khóa; không đọc hộ trạng thái cho họ.
- **Giới hạn:** Chưa kết luận tỷ lệ giao hàng đúng trong thực tế hoặc hệ thống chống cập nhật đồng thời đã chính xác; mẫu chỉ mô phỏng các điều đó. Nếu bàn phím che nút lưu thì tăng độ thật tương tác/thiết bị; nếu chưa rõ kiểm soát trạng thái đơn khi hai cập nhật đến đồng thời thì kiểm chứng kỹ thuật riêng, không thêm hiệu ứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao wireframe tĩnh và prototype tương tác không thể được dùng thay thế nhau cho mọi câu hỏi nghiên cứu?
2. Một mẫu có màu thương hiệu đầy đủ nhưng trường nhập là ảnh có nhất thiết trung thực cao ở mọi chiều không?
3. Khi nào nên tăng độ thật của nội dung mà giữ thị giác đơn giản?
4. Điều gì xảy ra với giá trị bằng chứng nếu người điều phối liên tục giải thích nút cần bấm?
5. Vì sao người dùng hoàn thành tác vụ trên mẫu chưa chứng minh giải pháp khả thi về kinh doanh?
6. Khi phát hiện một tương tác phụ thuộc công nghệ hỗ trợ, vì sao chỉ tăng độ đẹp của ảnh mô phỏng chưa đủ?

<details>
<summary>Mở đáp án Câu hỏi 1–6 sau khi tự trả lời</summary>

1. Wireframe tĩnh chủ yếu biểu diễn cấu trúc; prototype còn mô phỏng phản hồi và chuyển trạng thái. Kiểm tra tác vụ nhiều bước cần người dùng hành động và nhận kết quả, nên ảnh tĩnh có thể thiếu chính bằng chứng cần quan sát.
2. Không. Thị giác có thể cao nhưng tương tác thấp; cần mô tả theo từng chiều để tránh suy ra mẫu kiểm tra được hành vi nhập chỉ từ vẻ ngoài.
3. Khi câu hỏi phụ thuộc người dùng hiểu điều kiện, đơn vị, chi phí hay lời cam kết. Nội dung thật cho phép diễn giải chính xác, còn màu và hình minh họa chưa liên quan có thể để đơn giản nhằm giảm chi phí sửa.
4. Kết quả trở thành hành vi có hỗ trợ, khó tách chất lượng giao diện khỏi lời hướng dẫn. Phải ghi lại can thiệp và không gộp với hoàn thành độc lập; nếu thiếu mô phỏng thì sửa mẫu trước vòng thử tiếp.
5. Buổi thử chưa cho thấy sử dụng lặp lại, sẵn lòng trả tiền trong thực tế, chi phí phục vụ hay khả năng giữ chân. Nó có thể giảm rủi ro khả năng sử dụng nhưng cần bằng chứng kinh doanh khác cho quyết định đầu tư.
6. Công nghệ hỗ trợ phụ thuộc ngữ nghĩa, thứ tự tiêu điểm và phản hồi thực của môi trường tương tác. Cần mẫu và thiết bị hỗ trợ kiểm tra các thuộc tính đó; ảnh đẹp không mô phỏng được, và kết quả mẫu cũng chưa phải chứng nhận khả năng tiếp cận cho sản phẩm hoàn chỉnh.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ quyết định sản phẩm đang chờ và một giả định rủi ro cần kiểm tra trước khi chọn công cụ.
- [ ] Mô tả độ trung thực theo từng chiều liên quan, kèm lý do phần nào phải gần thực và phần nào cố ý giản lược.
- [ ] Chạy được một lát cắt tác vụ từ điểm bắt đầu đến kết quả mà người dùng nhận biết được, không có điểm bấm chết trong phạm vi thử.
- [ ] Nội dung, ngày giờ, đơn vị và tiền nhất quán trên màn chọn, xem lại, lỗi và thành công.
- [ ] Thử được quay lại, sửa, hủy và ít nhất một ngoại lệ có thể làm sai quyết định nghiên cứu.
- [ ] Kiểm tra biên đúng 24 giờ và dưới 24 giờ ở các ca riêng, không trộn trạng thái giữa các lần chạy.
- [ ] Thông báo lỗi cho biết lịch nào còn hiệu lực và cách tiếp tục; không báo thành công hoặc phí phát sinh cho lần đổi thất bại.
- [ ] Dùng dữ liệu tổng hợp; đã kiểm tra mẫu không gửi thông tin, thay lịch hoặc thu tiền thật.
- [ ] Nhiệm vụ không chỉ đường, công cụ không vô tình gợi điểm bấm; mọi hỗ trợ không loại được có cách ghi nhận riêng.
- [ ] Hồ sơ nghiên cứu tách quan sát, diễn giải, quyết định; không gộp hoàn thành có hỗ trợ với hoàn thành độc lập.
- [ ] Khi chia sẻ, đính kèm phiên bản, phạm vi giả lập, giới hạn kết luận và câu hỏi phải kiểm chứng bằng phương pháp khác.
- [ ] Có hành động tiếp theo cụ thể cho từng phát hiện: sửa hiện vật, sửa phương án, nâng đúng chiều hoặc kiểm chứng kỹ thuật/kinh doanh riêng.

## 9. Ghi nhớ để ra quyết định

Độ trung thực phù hợp là mức đủ để câu hỏi nghiên cứu được kiểm tra một cách đáng tin, không phải mức đẹp nhất trong thời gian cho phép. Hãy giữ ba nguyên tắc:

1. **Câu hỏi trước, hiện vật sau:** Chọn mẫu theo rủi ro và quyết định cần đưa ra.
2. **Thật ở chỗ quyết định hành vi:** Nội dung, trạng thái, tương tác và bối cảnh có thể quan trọng hơn hình thức.
3. **Giới hạn của mẫu đi cùng kết luận:** Phân biệt điều đã quan sát với điều còn giả lập, rồi dùng bằng chứng để quyết định bước tiếp theo.

Một prototype tốt không phải sản phẩm thu nhỏ làm được mọi thứ. Nó là một công cụ học có chủ đích: đủ rõ để lộ vấn đề, đủ rẻ để thay đổi và đủ trung thực ở đúng chỗ để đội ngũ không tự đánh lừa mình.

## Tài liệu tham khảo

- [GOV.UK Service Manual](https://www.gov.uk/service-manual) — Tra nhóm hướng dẫn về thiết kế, làm prototype và nghiên cứu người dùng để chọn hiện vật theo câu hỏi cần học, thay vì coi mẫu là sản phẩm đã hoàn tất.
- [GOV.UK Design System](https://design-system.service.gov.uk/) — Tra thành phần, mẫu tương tác và hướng dẫn sử dụng; hỗ trợ dựng luồng nhất quán mà không phải tự hoàn thiện mọi chi tiết thị giác từ đầu.
- [GOV.UK Prototype Kit](https://prototype-kit.service.gov.uk/) — Tra cách tạo và sử dụng prototype tương tác bằng mã, phân biệt môi trường thử ý tưởng với dịch vụ vận hành thực tế.
- [W3C Web Accessibility Initiative](https://www.w3.org/WAI/) — Tra hướng dẫn về khả năng tiếp cận, đánh giá với người dùng và công nghệ hỗ trợ; xác định thuộc tính nào cần môi trường thực thay vì chỉ ảnh mô phỏng.
