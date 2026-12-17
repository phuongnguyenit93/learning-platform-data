# Lựa chọn phương pháp thử nghiệm theo giả thuyết và mức độ rủi ro

> **Trọng tâm bài học:** Chọn phương pháp thử nghiệm từ giả thuyết có thể sai và quyết định đầu tư cần đưa ra, thay vì bắt đầu từ công cụ quen thuộc. **Nguyên tắc cốt lõi:** Bằng chứng chỉ có giá trị trong phạm vi thiết kế thử nghiệm; phải đặt trước quy tắc hành động và điều kiện bảo vệ, không lấy lời khen hay tín hiệu thuận lợi để bỏ qua rủi ro chặn.

## Mục tiêu học tập

- Phân biệt rủi ro về giá trị, khả năng sử dụng, khả thi kỹ thuật, kinh doanh và tin cậy trong một ý tưởng sản phẩm.
- Viết giả thuyết có thể bị bác bỏ, gắn với nhóm người dùng, bối cảnh và hành vi quan sát được.
- Lựa chọn phương pháp tạo đúng loại bằng chứng và giải thích vì sao chưa chọn phương pháp gần nhất.
- Thiết kế thẻ thử nghiệm có mẫu tuyển, cửa sổ quan sát, chỉ số chính, ngưỡng quyết định và điều kiện dừng.
- Diễn giải kết quả thuận lợi, bất lợi hoặc chưa phân định mà không suy rộng quá mẫu và không bỏ qua ngoại lệ.

Trong quản lý sản phẩm, thử nghiệm khám phá không bắt đầu bằng câu hỏi “nên làm khảo sát hay dựng prototype?”. Điểm xuất phát là: **điều gì chưa biết có thể khiến quyết định đầu tư của chúng ta sai, và bằng chứng nào đủ để thay đổi quyết định đó?**

Một nhóm có thể tạo ra nhiều cuộc phỏng vấn, lượt đăng ký và màn hình mẫu nhưng vẫn chưa biết nên xây gì. Nguyên nhân thường là phương pháp được chọn theo thói quen, trong khi giả thuyết cần kiểm chứng lại thuộc một loại rủi ro khác. Khách hàng khen ý tưởng không chứng minh họ sẽ trả tiền; hoàn thành tác vụ trên prototype không chứng minh hệ thống có thể đồng bộ dữ liệu thật.

Bài học này giúp người làm sản phẩm chuyển từ vấn đề người dùng sang giả thuyết có thể kiểm chứng, chọn phương pháp phù hợp, thiết kế giới hạn an toàn và dùng kết quả để quyết định tiếp tục, điều chỉnh hay dừng. Thử nghiệm ở đây nhằm giảm bất định trước khi cam kết lớn, không nhằm trang trí cho một phương án đã được quyết định sẵn.

## 1. Xác định quyết định và giả thuyết trước khi chọn công cụ

### 1.1. Viết rõ quyết định đang chờ bằng chứng

“Khám phá nhu cầu làm báo cáo” quá rộng để chọn phương pháp. Hãy viết quyết định cụ thể hơn:

> Có nên đầu tư một chu kỳ phát triển để tạo tính năng gom báo cáo tuần cho chủ cửa hàng đang bán trên nhiều kênh, hay nên giữ giải pháp xuất dữ liệu thủ công?

Quyết định này có thể dựa trên nhiều giả định:

- Người dùng thực sự phải gom báo cáo thường xuyên và đang chịu một chi phí đáng kể.
- Họ coi việc giải quyết vấn đề này quan trọng hơn các công việc khác.
- Một định dạng báo cáo chung đáp ứng được quyết định vận hành của họ.
- Họ có thể tự kết nối nguồn và hiểu kết quả mà không cần chuyên viên hỗ trợ.
- Nguồn dữ liệu cho phép lấy được thông tin cần thiết trong điều kiện sử dụng thực tế.
- Giá trị tạo ra đủ lớn để người có quyền mua chấp nhận trả tiền.

Một thử nghiệm thường chỉ xử lý tốt một số giả định trong danh sách. Không nên đóng gói tất cả thành giả thuyết “tính năng sẽ thành công”.

### 1.2. Chuyển giả định thành phát biểu có thể bị bác bỏ

Một khung viết hữu ích:

> Với **nhóm người dùng xác định**, trong **bối cảnh cụ thể**, nếu có **giải pháp hoặc tác động**, họ sẽ thể hiện **hành vi quan sát được**, vì **cơ chế tạo giá trị được dự đoán**.

Ví dụ:

> Với chủ cửa hàng bán trên hai kênh trở lên và tự tổng hợp số liệu mỗi tuần, một dịch vụ tạo báo cáo theo mẫu họ đang dùng sẽ khiến họ tiếp tục giao dữ liệu cho kỳ báo cáo kế tiếp, vì dịch vụ loại bỏ phần ghép và kiểm tra dữ liệu thủ công.

Giả thuyết trên vẫn cần được vận hành hóa: “tiếp tục” trong khoảng nào, “giao dữ liệu” bằng cách nào, ai đủ điều kiện tham gia, và chi phí hoặc rủi ro nào có thể cản trở hành vi? Những điều này được xác định trong thẻ thử nghiệm, không để nhóm diễn giải tùy ý sau khi thấy kết quả.

Một phát biểu có thể kiểm chứng cần nêu được cả kết quả bất lợi. Nếu mọi phản hồi đều bị giải thích thành “người dùng chưa hiểu”, giả thuyết chưa thực sự mở cho việc bị bác bỏ.

### 1.3. Phân biệt các loại rủi ro

| Loại rủi ro | Câu hỏi trung tâm | Bằng chứng phù hợp ban đầu | Bằng chứng dễ bị dùng sai |
|---|---|---|---|
| Vấn đề và giá trị đối với người dùng | Vấn đề có thật, đủ quan trọng và giải pháp có tạo giá trị không? | Quan sát công việc, ví dụ gần đây, cách xoay xở hiện tại, hành vi sử dụng thử | Lời khen chung hoặc câu trả lời “có lẽ sẽ dùng” |
| Khả năng sử dụng | Người dùng có hiểu và hoàn thành công việc đúng cách không? | Quan sát thực hiện tác vụ thực tế trên mẫu thử phù hợp | Người thiết kế tự trình diễn rồi hỏi “có dễ không?” |
| Khả thi kỹ thuật và vận hành | Có thể cung cấp kết quả đúng, ổn định trong ràng buộc thực tế không? | Kiểm tra tích hợp, thử nghiệm kỹ thuật có phạm vi, vận hành thử | Prototype giao diện đẹp hoặc xác nhận miệng rằng “làm được” |
| Khả thi kinh doanh | Có người mua, kênh tiếp cận và cấu trúc chi phí phù hợp không? | Quyết định mua có điều kiện cụ thể, thử nghiệm giá, pilot có thanh toán, đo công phục vụ | Lượt nhấp, đăng ký miễn phí hoặc lời đồng ý không ràng buộc |
| Tin cậy, quyền riêng tư và tác động bất lợi | Cách thử hoặc giải pháp có thể gây thiệt hại, xâm phạm dữ liệu hay làm mất niềm tin không? | Rà soát dữ liệu và quyền truy cập, kiểm tra hiểu biết về giới hạn, thử trong môi trường tách biệt | Cho rằng ít người tham gia thì không cần giới hạn bảo vệ |

Các loại rủi ro thường giao nhau. Người dùng không kết nối tài khoản có thể do luồng quá khó, không tin cách sử dụng dữ liệu, không có quyền truy cập, hoặc không thấy đủ giá trị. Chỉ đo tỷ lệ bỏ cuộc sẽ không phân biệt được những nguyên nhân này.

## 2. Đưa mức độ rủi ro vào thứ tự thử nghiệm

Không nhất thiết thử phần dễ nhất trước. Hãy tìm giả định mà nếu sai thì phương án hiện tại không còn đáng theo đuổi, hoặc buộc phải thay đổi đáng kể.

### 2.1. Đánh giá rủi ro theo nhiều chiều

Với từng giả định, thảo luận ít nhất năm chiều:

1. **Mức bất định:** đang có bằng chứng trực tiếp, bằng chứng gián tiếp hay chỉ là suy đoán?
2. **Hệ quả nếu sai:** mất một giờ chỉnh nội dung hay đầu tư nhiều tháng vào một hướng không thể vận hành?
3. **Tính khó đảo ngược:** có thể thu hồi ngay, hay đã tạo cam kết, xử lý dữ liệu thật, ảnh hưởng người khác?
4. **Quy mô phơi nhiễm:** tác động tới một người đồng ý tham gia hay nhiều khách hàng không biết mình đang ở trong thử nghiệm?
5. **Mức phụ thuộc:** các thử nghiệm sau có còn ý nghĩa nếu giả định này sai không?

Nhóm có thể dùng nhãn thấp, vừa, cao để sắp xếp. Không cần giả vờ rằng điểm “8” có độ chính xác khách quan hơn điểm “7”. Nếu dùng công thức chấm điểm, cần giải thích cách cho điểm và xem đó là công cụ thảo luận, không phải kết quả thay thế phán đoán.

Đặc biệt, một nguy cơ không chấp nhận được về dữ liệu hoặc tác động tới người dùng không nên bị “bù” bằng điểm hấp dẫn thương mại cao. Đó có thể là điều kiện phải xử lý trước khi thử.

### 2.2. Chọn giả định cần học trước

Ví dụ, nhóm muốn tự động lấy dữ liệu từ một nền tảng nhưng chưa biết quyền truy cập hiện có có cho phép lấy trường dữ liệu cốt lõi không. Nếu không lấy được trường đó thì thiết kế giá trị hiện tại không hoạt động. Một kiểm tra kỹ thuật nhỏ có thể nên diễn ra trước khi làm prototype tương tác chi tiết.

Ngược lại, nếu dữ liệu đầu vào chỉ là tệp người dùng đang xuất sẵn và đã biết cách đọc, rủi ro lớn hơn có thể là: báo cáo sau khi tạo ra có thực sự giúp họ đưa ra quyết định gì không? Khi đó, cung cấp báo cáo bằng tay và quan sát việc sử dụng có thể đáng học hơn việc viết hệ thống tự động hóa.

Có thể tổ chức theo ba lớp:

- **Điều kiện chặn:** việc không được phép làm, dữ liệu không được truy cập, phụ thuộc thiết yếu không thể đáp ứng. Làm rõ trước khi tạo phơi nhiễm.
- **Giả định có thể làm hỏng hướng đi:** vấn đề không đủ quan trọng, người mua khác người dùng, kết quả không có giá trị.
- **Giả định tối ưu hóa:** nhãn nút, thứ tự màn hình, cách trình bày của một luồng đã có lý do để tồn tại.

Không nên tối ưu lớp thứ ba trong khi lớp đầu tiên vẫn chưa rõ.

### 2.3. So sánh giá trị học được với chi phí và tác động

Chọn thử nghiệm bằng cách so sánh:

- Nó có trả lời đúng điều chưa biết quan trọng nhất không?
- Kết quả thuận lợi hoặc bất lợi có làm nhóm đổi quyết định không?
- Có cách ít tốn kém, ít gây hại hơn mà vẫn trả lời được câu hỏi không?
- Kết quả có đủ đáng tin cho mức cam kết sắp đưa ra không?

Một thử nghiệm rẻ nhưng không có khả năng đổi quyết định không phải là thử nghiệm hiệu quả. Một thử nghiệm đắt hơn đôi chút có thể hợp lý nếu nó kiểm tra được phụ thuộc thiết yếu và tránh được một khoản đầu tư sai lớn hơn nhiều.

Sơ đồ sau hỗ trợ chọn bước học đầu tiên. Nếu nhiều rủi ro cùng cao, ưu tiên điều kiện chặn và phụ thuộc có thể làm hướng đi mất ý nghĩa, không chạy tất cả phương pháp cho đủ danh sách.

```mermaid
flowchart TD
    A["Viết quyết định cần bằng chứng"] --> B["Liệt kê giả thuyết và hệ quả nếu sai"]
    B --> C{"Còn điều kiện chặn về quyền hoặc an toàn?"}
    C -->|Có| D["Làm rõ quyền hoặc thử bằng mô phỏng an toàn"]
    D --> B
    C -->|Không| E{"Bất định quan trọng nhất thuộc loại nào?"}
    E -->|Vấn đề hoặc giá trị| F["Quan sát công việc rồi thử kết quả thủ công"]
    E -->|Khả năng sử dụng| G["Kiểm thử tác vụ trên prototype"]
    E -->|Phụ thuộc kỹ thuật| H["Thử nghiệm kỹ thuật có phạm vi"]
    E -->|Quyết định mua| I["Pilot có điều kiện giá và cung cấp rõ ràng"]
    F --> J["Đặt chỉ số, ngưỡng, giới hạn và điều kiện dừng"]
    G --> J
    H --> J
    I --> J
    J --> K["Chạy, đọc bằng chứng và chọn bước tiếp theo"]
```

## 3. Ghép phương pháp với loại bằng chứng cần có

Bảng sau là bản đồ lựa chọn, không phải thứ hạng phương pháp. “Phù hợp” luôn phụ thuộc vào câu hỏi, cách tuyển người, tác vụ và điều kiện thực hiện.

| Phương pháp | Phù hợp để học điều gì? | Thiết kế tối thiểu có ích | Không đủ để kết luận |
|---|---|---|---|
| Phân tích hành vi và dấu vết công việc hiện có | Vấn đề xuất hiện ở đâu, ai đang gặp, tần suất và điểm nghẽn hiện tại | Xác định sự kiện, mẫu dữ liệu, phạm vi quan sát; kiểm tra dữ liệu thiếu | Động cơ của từng người hoặc quan hệ nhân quả chỉ từ tương quan |
| Phỏng vấn theo trải nghiệm gần đây | Bối cảnh, mục tiêu, cách xử lý hiện tại, tiêu chí quyết định | Hỏi về một lần cụ thể, xem tài liệu minh họa khi được phép, truy hỏi hành động đã xảy ra | Tỷ lệ phổ biến trong toàn thị trường hoặc nhu cầu mua thực tế |
| Quan sát công việc trong bối cảnh | Chuỗi thao tác, ngoại lệ, phối hợp, chi phí bị bỏ quên | Theo dõi một công việc thực, ghi thao tác và gián đoạn, không chỉ nghe mô tả | Khả năng mở rộng tới mọi phân khúc từ vài bối cảnh |
| Khảo sát có cấu trúc | Mô tả sự phân bố trong mẫu, so sánh nhóm khi đã hiểu khái niệm cần đo | Câu hỏi rõ, mẫu tuyển phù hợp, nêu thời gian tham chiếu và sai lệch bao phủ | Hành vi sẽ xảy ra chỉ từ câu hỏi ý định; tính đại diện nếu mẫu tự chọn |
| Kiểm thử khái niệm | Người dùng hiểu lời hứa giá trị thế nào, có thấy liên quan không | Trình bày khái niệm rõ, so sánh với lựa chọn hiện tại, hỏi lý do cụ thể | Khả năng dùng một luồng chưa được thử hoặc mức sẵn sàng chi trả |
| Kiểm thử khả năng sử dụng trên prototype | Cách hiểu, lỗi thao tác, khả năng hoàn thành tác vụ | Tác vụ thực tế, mẫu có độ trung thực đúng chỗ, hạn chế gợi ý | Nhu cầu thị trường, tích hợp dữ liệu và hiệu quả vận hành thật |
| Landing page hoặc lời mời có hành động | Phản ứng với đề xuất giá trị, khả năng tiếp cận một nhóm qua một kênh | Nêu rõ dịch vụ, điều kiện, lời kêu gọi hành động và nguồn truy cập | Sử dụng lặp lại, thanh toán, hay hiệu quả sản phẩm chỉ từ lượt đăng ký |
| Cửa tính năng thử nghiệm, thường gọi là fake door | Mức chủ động tìm hiểu hoặc đăng ký một khả năng chưa có | Công bố trạng thái thử nghiệm phù hợp; không để người dùng phụ thuộc vào chức năng chưa tồn tại | Tỷ lệ dùng thành công, giá trị nhận được hoặc nhu cầu tuyệt đối của toàn thị trường |
| Concierge: nhóm cung cấp dịch vụ thủ công | Kết quả có ích không, quy trình phục vụ ra sao, có quay lại không | Người tham gia biết phạm vi dịch vụ; theo dõi từng bước và công phục vụ | Khả năng tự phục vụ hoặc chi phí của một hệ thống đã tự động hóa |
| Wizard of Oz: giao diện thử nghiệm với xử lý phía sau bằng người | Luồng tương tác và phản ứng với kết quả trước khi xây bộ máy đầy đủ | Thống nhất mức công bố, giới hạn dữ liệu và thời gian đáp ứng; kiểm soát người xử lý | Năng lực thật, độ ổn định hoặc tốc độ của công nghệ chưa được xây |
| Thử nghiệm kỹ thuật có phạm vi, thường gọi là technical spike | Phụ thuộc, giới hạn tích hợp, chất lượng dữ liệu, điều kiện vận hành | Câu hỏi kỹ thuật cụ thể, dữ liệu thử có quyền dùng, tiêu chí thành công đo được | Giá trị với người dùng hoặc chất lượng một hệ thống sản xuất hoàn chỉnh |
| Pilot với cam kết sử dụng hoặc thanh toán thật | Hành vi trong điều kiện gần thực tế, quá trình mua, giữ chân và công phục vụ | Phạm vi, giá, trách nhiệm, thời hạn, hỗ trợ và cách kết thúc rõ ràng | Khả năng mở rộng tới thị trường rộng nếu pilot được chăm sóc đặc biệt |
| Thử nghiệm đối chứng, như A/B | Tác động nhân quả của một thay đổi trong điều kiện thiết kế phù hợp | Đơn vị phân nhóm, ngẫu nhiên hóa, đo lường và cỡ mẫu theo câu hỏi | Câu trả lời đáng tin khi lưu lượng không đủ, nhóm nhiễm lẫn hoặc sự kiện đo sai |

### 3.1. Ba cặp dễ nhầm

**Phỏng vấn và khảo sát.** Phỏng vấn phù hợp khi còn chưa hiểu người dùng gọi vấn đề là gì và vì sao họ hành động như vậy. Khảo sát có thể mở rộng việc đo những khái niệm đã đủ rõ, nhưng không sửa được một câu hỏi sai. Một nghìn câu trả lời cho câu hỏi dẫn dắt vẫn có thể gây hiểu lầm.

**Prototype và pilot.** Prototype cho phép thử cách tương tác mà chưa xây toàn bộ giải pháp. Pilot đưa người dùng vào một quá trình cung cấp giá trị có thực, dù còn giới hạn. Nếu cần biết người dùng có quay lại sau khi nhận báo cáo không, cho họ bấm qua một màn hình báo cáo không trả lời được câu hỏi đó.

**Concierge và Wizard of Oz.** Với concierge, người tham gia thường tương tác trực tiếp với người cung cấp dịch vụ thủ công. Với Wizard of Oz, họ tương tác qua một lớp giao diện, còn nhóm xử lý phía sau. Sự khác biệt này ảnh hưởng tới kỳ vọng, độ tin cậy của quan sát và mức độ phải giải thích. Không dùng việc “giả lập” làm lý do lừa người dùng về những đặc tính quan trọng như ai xem dữ liệu, có tự động thực hiện hành động hay không, hoặc kết quả đã được kiểm tra tới đâu.

### 3.2. Độ trung thực phải khớp với câu hỏi

Độ trung thực của mẫu thử là mức giống thực tế ở những khía cạnh có thể ảnh hưởng tới kết luận. Không phải cứ giao diện càng đẹp thì thử nghiệm càng tốt.

- Để kiểm tra cách phân nhóm thông tin, bản phác thảo rõ ràng có thể đủ.
- Để kiểm tra người dùng có đọc nhầm trạng thái “bản nháp” thành “đã gửi” không, nhãn, độ tương phản và trạng thái tương tác cần gần thực tế hơn.
- Để kiểm tra giá trị báo cáo, nội dung số liệu và tình huống ra quyết định phải có ý nghĩa, dù báo cáo được làm bằng tay.
- Để kiểm tra độ trễ tích hợp, một mô phỏng luôn trả kết quả ngay sẽ che mất điều cần học.

Chỉ tăng độ hoàn thiện ở nơi nó làm tăng tính hợp lệ của kết luận. Một mẫu quá hoàn chỉnh còn có thể khiến người tham gia ngại chê hoặc tưởng nhóm đã chốt giải pháp.

## 4. Chọn mức bằng chứng tương xứng với quyết định

### 4.1. Lời nói, hành động và kết quả là các lớp khác nhau

Có thể xem xét chuỗi bằng chứng sau:

```mermaid
flowchart LR
    A["Mô tả trải nghiệm và vấn đề đã xảy ra"] --> B["Chủ động bỏ công để thử cách giải quyết"]
    B --> C["Hoàn thành công việc và nhận giá trị"]
    C --> D["Quay lại khi có nhu cầu tiếp theo"]
    D --> E["Cam kết tiền, thời gian hoặc quy trình với điều kiện rõ"]
```

Chuỗi này nhắc nhóm phân biệt các loại cam kết, không khẳng định rằng mọi phương pháp nằm trên một thang chất lượng tuyệt đối. Một cuộc phỏng vấn đúng người có thể phát hiện điều kiện chặn mà dữ liệu nhấp chuột không cho biết. Một khoản thanh toán do giảm giá quá sâu hoặc do quan hệ cá nhân cũng chưa chứng minh được nhu cầu bền vững.

Khi dùng tín hiệu thay thế, hãy gọi đúng tên nó. “Để lại email để được thông báo” là tín hiệu quan tâm và đồng ý nhận thông tin trong phạm vi đã nêu, không tự động là “khách hàng có ý định mua”.

### 4.2. Tăng mức cam kết theo từng bước

Một trình tự có thể là:

1. Quan sát cách làm hiện tại để xác định vấn đề và phân khúc.
2. Cung cấp kết quả thủ công cho một nhóm nhỏ đủ điều kiện.
3. Thử luồng tự phục vụ bằng prototype sau khi biết kết quả nào có giá trị.
4. Kiểm tra các phụ thuộc kỹ thuật chưa rõ, có thể thực hiện song song nếu chúng là điều kiện chặn.
5. Chạy pilot có phạm vi và điều kiện sử dụng thật.
6. Khi đã có sản phẩm, đo lường ổn định và đủ lưu lượng, thử đối chứng cho những câu hỏi tác động cụ thể.

Đây không phải quy trình bắt buộc phải hoàn thành hết. Nếu bước đầu bác bỏ giả định trung tâm, nhóm nên dừng hoặc đổi hướng trước khi trả thêm chi phí. Nếu đã có bằng chứng trực tiếp đáng tin, không cần lặp lại một bước chỉ để đủ nghi thức.

### 4.3. Giảm rủi ro không đồng nghĩa chứng minh chắc chắn

Kết quả thử nghiệm cần được diễn đạt theo phạm vi quan sát:

- Phù hợp: “Trong sáu cửa hàng đã tham gia pilot có hỗ trợ, bốn cửa hàng tiếp tục gửi dữ liệu đúng kỳ tiếp theo.”
- Quá mức: “Hai phần ba thị trường sẽ dùng tính năng hằng tuần.”

Câu thứ hai mở rộng từ mẫu nhỏ, có tuyển chọn và có hỗ trợ sang toàn thị trường mà không có cơ sở. Kết quả ban đầu có thể đủ để cấp phép cho **bước học tiếp theo**, nhưng chưa đủ để cho phép đầu tư hoặc triển khai toàn diện.

## 5. Thiết kế một thử nghiệm có khả năng đổi quyết định

Sau khi chọn phương pháp, ghi thẻ thử nghiệm trước khi chạy. Độ dài có thể ngắn, nhưng không được thiếu các quyết định quan trọng.

### 5.1. Mẫu thẻ thử nghiệm

```text
Quyết định cần đưa ra:
Giả thuyết và lý do dự đoán:
Rủi ro chính nếu giả thuyết sai:
Điều đã biết và nguồn bằng chứng:
Nhóm tham gia, điều kiện chọn và loại trừ:
Phương pháp; vì sao phù hợp hơn lựa chọn gần nhất:
Tác vụ hoặc trải nghiệm thử:
Chỉ số chính, định nghĩa và cửa sổ quan sát:
Thông tin định tính cần ghi:
Ngưỡng quyết định trước khi chạy:
Chỉ số bảo vệ, điều kiện dừng và người có quyền dừng:
Giới hạn thời gian, chi phí và phạm vi dữ liệu:
Kết quả nào sẽ dẫn đến bước tiếp theo nào:
Điều thử nghiệm này không thể kết luận:
```

Một thẻ tốt làm lộ ra bất đồng sớm. Nếu nhóm không thống nhất “thành công” là bấm nút, nhận báo cáo, ra quyết định hay trả tiền, chưa nên chạy.

### 5.2. Định nghĩa chỉ số đến mức có thể kiểm tra lại

Với hành vi quay lại gửi dữ liệu cho kỳ kế tiếp, cần ghi rõ:

- **Đơn vị quan sát:** cửa hàng, không phải lượt truy cập hay số tệp.
- **Mẫu số:** các cửa hàng đủ điều kiện đã nhận báo cáo kỳ đầu và tới hạn báo cáo kế tiếp trong thời gian theo dõi.
- **Tử số:** các cửa hàng tự gửi đủ dữ liệu theo yêu cầu trong cửa sổ đã định, không cần nhân sự làm thay.
- **Hỗ trợ được phép:** một thông báo nhắc chung đã quy định trước; hỗ trợ khác phải ghi lại riêng.
- **Trường hợp không quan sát được:** chưa tới hạn, cửa hàng đóng cửa hoặc mất liên lạc phải có nhãn; không âm thầm loại để làm tỷ lệ đẹp hơn.

Nên báo cả số đếm và điều kiện, đặc biệt khi mẫu nhỏ. “4/6 cửa hàng” dễ đánh giá hơn một tỷ lệ phần trăm đứng một mình. Nếu số cửa hàng đủ điều kiện thay đổi so với kế hoạch, phải báo mẫu ban đầu, mẫu thực tế và lý do thay đổi.

Với kiểm thử khả năng sử dụng, tách ít nhất:

- Hoàn thành đúng và không cần gợi ý.
- Hoàn thành sau khi được hỗ trợ.
- Không hoàn thành hoặc cho ra kết quả sai.

Không gộp ba nhóm thành “đã đi đến màn hình cuối”. Một người tới màn hình cuối nhưng hiểu sai kỳ dữ liệu là thất bại quan trọng của tác vụ.

### 5.3. Đặt ngưỡng mà không tạo cảm giác chính xác giả

Ngưỡng nên dựa trên quyết định tiếp theo, chi phí sai lầm và mức biến động chấp nhận được. Không có một tỷ lệ thành công hay số người tham gia cố định phù hợp cho mọi thử nghiệm.

Ví dụ, nhóm có thể thống nhất trong một vòng kiểm thử định tính với sáu người phù hợp:

> Chỉ chuyển sang pilot nhỏ khi không xuất hiện lỗi khiến người tham gia nhầm dữ liệu của cửa hàng khác, và ít nhất năm người hoàn thành tác vụ cốt lõi không cần gợi ý. Nếu còn lỗi nghiêm trọng, sửa và kiểm tra lại trước.

Đây là **quy tắc ra quyết định nội bộ của ví dụ**, không phải bằng chứng rằng luồng có tỷ lệ thành công 83% trong toàn bộ người dùng. Một lỗi nghiêm trọng vẫn có thể chặn dù đạt điều kiện số lượng. Sau khi sửa, cần quan sát lại thay vì tuyên bố rằng nguyên nhân đã được loại bỏ chỉ từ ý định sửa.

Với câu hỏi cần suy luận định lượng hoặc thử A/B, việc tính cỡ mẫu phải xét mức nền, mức thay đổi cần phát hiện, biến động dữ liệu, đơn vị phân nhóm và mức sai số chấp nhận. Nếu chưa đủ lưu lượng hoặc thời gian, chọn một quyết định nhỏ hơn, kéo dài kế hoạch phù hợp, hoặc dùng phương pháp khác. Không thay thế tính toán bằng quy tắc “thử với vài người là đủ cho mọi thứ”.

### 5.4. Chuẩn bị ba kết quả, không chỉ thành công và thất bại

| Kết quả | Diễn giải | Hành động phù hợp |
|---|---|---|
| Hỗ trợ giả thuyết trong phạm vi thử | Tín hiệu đạt quy tắc đã đặt, không vi phạm điều kiện bảo vệ | Cho phép bước cam kết tiếp theo có giới hạn; ghi điều còn chưa biết |
| Bác bỏ hoặc làm yếu giả thuyết | Không đạt điều kiện trong một thử nghiệm được thực hiện hợp lệ | Dừng hướng hiện tại, đổi phân khúc, vấn đề, đề xuất giá trị hoặc cách thực hiện theo bằng chứng |
| Chưa phân định | Tuyển sai nhóm, lỗi đo lường, quá ít quan sát, cửa sổ quá ngắn hoặc các tín hiệu mâu thuẫn | Sửa thiết kế nếu quyết định còn đáng theo đuổi; không gọi là thành công |

Nếu một thử nghiệm không thể thất bại trên giấy, nó dễ trở thành hoạt động thuyết phục hơn là học hỏi.

## 6. Sản phẩm mẫu: chọn chuỗi thử cho công cụ gom báo cáo tuần

### 6.1. Bối cảnh và quyết định đầu tư

Các dữ kiện dưới đây là **tình huống giả định để học**, không phải kết quả nghiên cứu thị trường.

Nhóm sản phẩm đang cân nhắc công cụ tạo báo cáo tuần cho chủ cửa hàng nhỏ bán trên nhiều kênh. Phương án ban đầu là cho người dùng kết nối nguồn, tự động gom dữ liệu và xuất một báo cáo chung. Nhóm chỉ được quyết định có nên đầu tư một chu kỳ xây dựng tiếp theo; chưa có quyết định ra mắt rộng rãi.

Các giả định quan trọng:

| Mã | Giả thuyết cần kiểm chứng | Vì sao đáng lo? | Phương pháp chọn trước |
|---|---|---|---|
| H1 | Việc ghép báo cáo hằng tuần gây cản trở đủ lớn và báo cáo chung giúp một quyết định cụ thể | Nếu báo cáo không thay đổi việc gì, tự động hóa chỉ làm nhanh một đầu ra ít giá trị | Phỏng vấn trải nghiệm gần đây kèm quan sát cách làm; sau đó cung cấp báo cáo thủ công |
| H2 | Chủ cửa hàng có thể tự chọn đúng nguồn, kỳ dữ liệu và đọc đúng tổng số | Báo cáo hiểu sai có thể khiến người dùng đưa ra quyết định sai | Kiểm thử tác vụ trên prototype với dữ liệu giả lập dễ kiểm tra |
| H3 | Dữ liệu cần thiết có thể lấy được với quyền và độ cập nhật phù hợp | Nếu thiếu trường quan trọng, lời hứa “tự động gom” không thể thực hiện như thiết kế | Thử nghiệm kỹ thuật chỉ đọc, có quyền dùng, với bộ trường dữ liệu tối thiểu |
| H4 | Người có quyền mua chấp nhận một mức giá xác định và công phục vụ có thể giảm về mức phù hợp | Sự quan tâm miễn phí có thể không chuyển thành mua; hỗ trợ thủ công có thể quá tốn công | Pilot minh bạch có điều kiện giá, thời hạn và phạm vi phục vụ rõ; ghi nhận chi phí phục vụ |

Rủi ro dữ liệu được coi là điều kiện bảo vệ xuyên suốt. Nhóm chưa được phép tự kết nối tài khoản hay lấy dữ liệu của cửa hàng chỉ vì họ đã đồng ý nói chuyện.

### 6.2. Vì sao không bắt đầu bằng khảo sát “bạn có dùng không?”

Câu trả lời có thể phản ánh mong muốn tiết kiệm thời gian nói chung, sự lịch sự hoặc cách mô tả ý tưởng. Nó không cho biết:

- Lần gần nhất cửa hàng ghép báo cáo là khi nào.
- Báo cáo được dùng để quyết định tồn kho, nhân sự hay chỉ để lưu.
- Ai thật sự làm, ai dùng đầu ra và ai trả tiền.
- Khó khăn nằm ở ghép dữ liệu hay ở dữ liệu sai từ đầu.
- Việc giao dữ liệu cho dịch vụ bên ngoài có được chấp nhận không.

Nhóm chọn quan sát và phỏng vấn trước để tránh thiết kế một phép đo cho vấn đề chưa hiểu rõ. Nếu sau đó cần biết một kiểu hành vi phổ biến tới mức nào trong một tập khách hàng có thể tiếp cận, khảo sát được thiết kế trên các khái niệm đã làm rõ có thể là bước tiếp theo.

### 6.3. Thẻ thử nghiệm minh họa cho H1

**Quyết định:** có nên đầu tư làm luồng tự phục vụ cho báo cáo chung hay cần đổi đầu ra hoặc phân khúc?

**Nhóm tham gia:** sáu chủ cửa hàng đang bán trên ít nhất hai kênh, trực tiếp tổng hợp báo cáo theo tuần và có quyền chia sẻ dữ liệu trong phạm vi thử. Không tuyển người chỉ nói rằng họ muốn mở cửa hàng trong tương lai. Sáu là quy mô khả thi của vòng học này, không phải cỡ mẫu đại diện thị trường.

**Cách thử:** tìm hiểu một kỳ báo cáo vừa hoàn thành, xác định quyết định mà họ cần đưa ra, sau đó cung cấp một báo cáo thủ công cho kỳ kế tiếp. Người tham gia biết báo cáo do nhóm xử lý bằng tay và được kiểm tra cùng họ trước khi sử dụng. Không giả vờ rằng bộ máy tự động đã tồn tại.

**Dữ liệu:** dùng các tệp đã lược bỏ thông tin định danh không cần thiết; thống nhất người được truy cập và lịch xóa. Nếu không thể cung cấp dữ liệu đúng phạm vi, người đó không vào phần cung cấp báo cáo, nhưng có thể tham gia trao đổi bối cảnh nếu đồng ý.

**Cửa sổ quan sát:** hai kỳ báo cáo tuần liên tiếp của từng cửa hàng. Thời điểm nhận kỳ đầu phải cho phép quan sát đủ kỳ tiếp theo. Không gộp người mới nhận báo cáo hôm qua vào mẫu đánh giá quay lại tuần sau.

**Thông tin chính:** sau kỳ đầu, cửa hàng có sử dụng báo cáo cho quyết định đã nêu và có tự gửi đủ dữ liệu cho kỳ kế tiếp theo quy trình đã thống nhất không? Ghi riêng bằng chứng họ thực sự dùng thông tin, không chỉ nhận tệp.

**Quy tắc trước khi chạy:** chỉ tiếp tục đầu tư vào luồng tự phục vụ nếu ít nhất bốn trong sáu cửa hàng vừa có ví dụ cụ thể về sử dụng báo cáo, vừa quay lại theo định nghĩa, đồng thời không có sự cố dữ liệu nghiêm trọng. Nếu chỉ hai hoặc ít hơn đạt, chưa đầu tư theo phương án hiện tại. Nếu có ba, hoặc dữ liệu mâu thuẫn, xem là chưa phân định và xem xét nguyên nhân trước khi quyết định vòng học tiếp theo. Các ngưỡng này chỉ là quy tắc cho tình huống giả định, cần điều chỉnh theo chi phí và rủi ro trong dự án thật.

**Điều kiện dừng:** phát hiện dữ liệu của cửa hàng khác trong báo cáo, truy cập ngoài phạm vi cho phép, hoặc người tham gia dựa vào số liệu chưa được xác nhận để thực hiện một quyết định vượt phạm vi thử. Khi đó dừng phần bị ảnh hưởng, cô lập dữ liệu hoặc kết quả, thông báo theo thỏa thuận và chỉ tiếp tục sau khi xử lý nguyên nhân.

**Giới hạn kết luận:** chưa chứng minh khả năng tự phục vụ, mức sẵn sàng trả tiền hoặc chi phí hệ thống tự động. Quan hệ gần với nhóm nghiên cứu và mức hỗ trợ cao có thể ảnh hưởng hành vi.

### 6.4. Đọc một kết quả giả định mà không nhảy cóc

Giả sử cả sáu cửa hàng đều nhận đủ hai kỳ quan sát. Năm cửa hàng khen báo cáo; bốn cửa hàng đưa ra được ví dụ sử dụng cụ thể và tự gửi dữ liệu đúng kỳ tiếp theo; hai cửa hàng còn lại không quay lại vì báo cáo không phục vụ công việc ưu tiên của họ. Không ghi nhận sự cố dữ liệu nghiêm trọng.

Diễn giải phù hợp:

> Vòng cung cấp thủ công đạt quy tắc học đã đặt trong nhóm đủ điều kiện này. Có cơ sở tiếp tục thử luồng tự phục vụ cho phân khúc tương tự. Cần ghi nhận vì sao hai cửa hàng không thấy đủ giá trị và không mở rộng kết luận sang người dùng chưa có thói quen báo cáo tuần.

Không nên kết luận:

> Sản phẩm đã phù hợp thị trường, có thể xây toàn bộ tích hợp và ra mắt gói trả tiền.

Kết quả chưa xử lý H2, H3 và H4. Một hướng tiếp theo hợp lý là thử tác vụ tự phục vụ, làm rõ điều kiện tích hợp tối thiểu, rồi chuẩn bị pilot có giá khi đã đủ điều kiện an toàn và có khả năng cung cấp đầu ra đã cam kết.

### 6.5. Nếu tín hiệu mâu thuẫn, chọn thử nghiệm phân biệt nguyên nhân

Giả sử nhiều cửa hàng nói có giá trị nhưng không gửi dữ liệu kỳ sau. Có ít nhất ba lời giải thích:

- Giá trị thực tế chưa đủ để họ dành công sức.
- Việc chuẩn bị và gửi tệp khó hơn lợi ích nhận được.
- Người đồng ý thử không có quyền hoặc không có dữ liệu cần thiết.

Không nên ngay lập tức thêm nút nhắc hoặc giảm giá. Trước hết xem lại các trường hợp không quay lại, kiểm tra lịch và điều kiện quan sát, rồi tìm bằng chứng phân biệt các nguyên nhân. Có thể thử quy trình gửi dữ liệu đơn giản hơn với một nhóm tương tự, đồng thời giữ nguyên đầu ra và cách hỗ trợ đã định. Nếu thay cả giá, báo cáo và luồng gửi cùng lúc, nhóm khó biết điều gì tạo ra khác biệt.

### 6.6. Đầu ra hoàn chỉnh: biên bản quyết định sau vòng H1

Biên bản dưới đây chốt kết quả giả định ở mục 6.4; thẻ ở mục 6.3 là thiết kế được đặt trước khi chạy. Hai phần đi cùng nhau để người khác có thể kiểm tra từ dữ kiện đầu vào đến hành động, không chỉ đọc một câu “thử nghiệm thành công”.

| Trường biên bản D-01 | Nội dung đã chốt |
|---|---|
| Giả thuyết và phương pháp | H1; quan sát trải nghiệm gần đây rồi cung cấp báo cáo thủ công minh bạch |
| Phạm vi thực tế | Sáu cửa hàng đủ điều kiện ở mục 6.3; cả sáu đã có đủ hai kỳ quan sát |
| Bằng chứng chính | Bốn cửa hàng vừa nêu được quyết định có dùng báo cáo vừa tự gửi đủ dữ liệu đúng kỳ; hai cửa hàng không quay lại vì đầu ra không phục vụ ưu tiên |
| Bằng chứng phụ | Năm cửa hàng khen báo cáo; không thay số bốn bằng số năm khi đối chiếu ngưỡng |
| Điều kiện bảo vệ | Không ghi nhận sự cố dữ liệu nghiêm trọng trong vòng này; kết luận phụ thuộc việc ghi nhận sự cố đầy đủ |
| Đối chiếu quy tắc | Đạt nhánh ít nhất bốn trong sáu và không vi phạm điều kiện bảo vệ |
| Quyết định được phép | Cấp bước thử luồng tự phục vụ cho phân khúc tương tự; chưa cấp việc xây toàn bộ tích hợp hoặc ra mắt trả phí |
| Việc tiếp theo | Người phụ trách nghiên cứu chuẩn bị tác vụ H2 với dữ liệu giả lập; người phụ trách kỹ thuật làm rõ quyền và bộ trường tối thiểu của H3 trước khi dùng dữ liệu thật |
| Bất định còn lại | H2, H3, H4 chưa được xác nhận; ghi riêng hai trường hợp không thấy đủ giá trị để xem lại phân khúc và đầu ra |

Ba điểm phân tích thiết kế:

1. **Chọn hành vi kép thay lời khen:** cần cả sử dụng cho quyết định cụ thể và tự quay lại, vì nhận tệp hoặc nói thích chưa chứng minh đầu ra đủ giá trị để bỏ công tiếp tục.
2. **Tách H1 khỏi tự động hóa:** cung cấp thủ công cho phép học về giá trị trước khi chịu chi phí tích hợp; vì thế biên bản không dùng kết quả H1 để khẳng định hệ thống tự phục vụ khả thi.
3. **Giữ cửa sổ và điều kiện bảo vệ thành cổng:** chỉ so ngưỡng khi đã đủ kỳ theo dõi; không có sự cố là điều kiện bắt buộc, không phải điểm cộng có thể bù bằng số người quay lại.

**Nhánh biên của biên bản:** nếu chỉ năm cửa hàng tới hạn kỳ thứ hai, không áp ngưỡng bốn trong sáu lên mẫu đã tự ý đổi. Ghi năm đã tới hạn, một chưa tới hạn và kết quả tạm thời; chỉ chốt sau cửa sổ đã định hoặc ghi rõ phải thiết kế lại vòng học. Nếu phát hiện lẫn dữ liệu dù có đủ bốn cửa hàng đạt hành vi, dừng phần bị ảnh hưởng, cô lập đầu ra, xử lý và kiểm tra lại; không ký nhánh tiếp tục chỉ vì đạt số lượng.

## 7. Bảo vệ tính hợp lệ và người tham gia

### 7.1. Thiết kế giới hạn bảo vệ ngay từ đầu

Một thử nghiệm nhỏ vẫn có thể làm mất dữ liệu hoặc niềm tin. Trước khi chạy, cần trả lời:

- Người tham gia biết điều gì đang được thử, đâu là chức năng chưa có, đâu là kết quả chưa dùng được cho quyết định thực tế?
- Chỉ những dữ liệu nào thật sự cần thiết? Có thể dùng dữ liệu giả lập, làm mờ hoặc môi trường thử thay thế không?
- Ai được xem dữ liệu, giữ trong bao lâu và xóa bằng cách nào?
- Người tham gia có thể dừng hoặc rút khỏi thử nghiệm ra sao?
- Có hành động nào được thực hiện thay họ không? Nếu có, phạm vi đồng ý và cách hủy hoặc khôi phục là gì?
- Ngưỡng nào khiến thử nghiệm dừng ngay, ai theo dõi và ai chịu trách nhiệm xử lý?

Đối với landing page và cửa tính năng chưa tồn tại, ưu tiên lời mời tham gia thử hoặc đăng ký quan tâm được mô tả đúng. Không làm người dùng mất công nhập dữ liệu dài rồi mới biết chức năng chưa có. Không thu tiền cho một sản phẩm chưa thể cung cấp mà che giấu trạng thái, điều kiện hoàn trả hoặc phạm vi cam kết. Nếu có đặt cọc hay pilot trả phí, phải có quy trình cung cấp và điều kiện giao dịch rõ ràng, không chỉ một nút thanh toán để đo tò mò.

Với thử nghiệm liên quan tới quyết định khó đảo ngược hoặc tác động lớn, tăng mức rà soát và dùng mô phỏng hoặc môi trường tách biệt trước. Việc người dùng đồng ý tham gia không tự động biến mọi hình thức thử thành chấp nhận được.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chọn theo thứ có sẵn: “Có công cụ khảo sát rồi, cứ phát trước” | Tối ưu công làm nghiên cứu thay vì điều cần học, nên nhận nhiều câu trả lời nhưng không đổi được quyết định | Sai: chọn công cụ rồi tìm câu hỏi. Đúng: viết quyết định, giả thuyết và bằng chứng cần có rồi mới chọn phương pháp |
| Tuyển người thuận tiện: nhờ đồng nghiệp thử sản phẩm dành cho chủ cửa hàng | Khác vai trò, quyền và bối cảnh khiến kết quả không trả lời về nhóm mục tiêu | Đặt điều kiện tuyển và loại trừ theo công việc thực; nếu buộc dùng mẫu thay thế, đánh dấu giới hạn và tuyển lại nhóm thật trước cam kết |
| Hỏi “Anh/chị có trả tiền không?” rồi ghi là đã xác nhận doanh thu | Ý định chưa có giá, quyền mua và điều kiện giao dịch; lời đồng ý có thể không chuyển thành mua | Tìm quyết định mua đã xảy ra; khi phù hợp, thử đề nghị thật có giá, phạm vi cung cấp và cách kết thúc minh bạch |
| Không ai bấm nút nên kết luận không có nhu cầu | Trộn lỗi hiểu nhãn, thiếu quyền truy cập và thiếu giá trị thành một nguyên nhân | Quan sát tác vụ và hỏi cách hiểu; ghi riêng quyền truy cập, thao tác và lợi ích trước khi chọn sửa luồng hay đổi đề xuất giá trị |
| Người dẫn hướng dẫn từng bước nhưng vẫn tính là tự hoàn thành | Sự hỗ trợ che lỗi thiết kế, làm mức tự phục vụ có vẻ cao hơn thực tế | Chuẩn hóa câu được phép nói; tách không gợi ý, có gợi ý và thất bại, thay vì gộp tất cả người tới màn hình cuối |
| Loại người bỏ dở hoặc không quay lại khỏi mẫu báo cáo | Chỉ giữ người đi tới cuối tạo thiên lệch sống sót và làm hành vi quay lại có vẻ tốt hơn | Theo dõi từ lúc đủ điều kiện; ghi mọi nhánh rơi rụng và lý do. Chỉ tách người chưa tới hạn theo cửa sổ đã đặt, không xóa người đã tới hạn mà không quay lại |
| Không đạt mua nhưng đổi sang tuyên bố thành công vì nhiều lượt xem | Đổi mục tiêu sau kết quả khiến giả thuyết không còn khả năng bị bác bỏ | Giữ chỉ số chính và ngưỡng trước chạy; báo không đạt theo quy tắc cũ, rồi ghi lượt xem như đầu mối cho giả thuyết mới |
| Suy rộng bốn trong sáu người tham gia thành hai phần ba thị trường | Mẫu nhỏ, tuyển có chủ đích và hỗ trợ cao không tạo ước lượng đại diện | Báo số đếm, điều kiện tuyển, mức hỗ trợ và phạm vi quyết định tiếp theo; muốn ước lượng thị trường phải có thiết kế lấy mẫu và độ bất định phù hợp |
| Chạy A/B khi chưa đủ điều kiện, đọc mỗi ngày và dừng khi số đẹp | Thiếu thiết kế đo hoặc dừng tùy tiện có thể biến dao động ngẫu nhiên thành kết luận tác động | Đặt đơn vị phân nhóm, kiểm tra sự kiện đo, cỡ mẫu và kế hoạch phân tích trước; nếu không đủ điều kiện, thu nhỏ quyết định hoặc chọn phương pháp khám phá khác |

## Bài thực hành

Các dữ kiện ở bốn bài dưới đây là giả định và độc lập, không gộp mẫu giữa các bài hoặc với sản phẩm mẫu ở mục 6.

### Bài 1. Ghép giả thuyết với phương pháp

Một nhóm làm công cụ tìm tài liệu nội bộ có ba giả thuyết: H-A là nhân viên thường phải tìm lại cùng một tài liệu để hoàn tất công việc; H-B là họ đọc đúng mức quyền trên màn hình chia sẻ; H-C là API hiện có cho phép đọc trường phân quyền cần thiết. Nhóm mới có bốn lời phàn nàn chung, chưa quan sát công việc và chưa kiểm tra API; chỉ được phép dùng dữ liệu mô phỏng ở vòng đầu.

**Đầu ra:** lập bảng ba dòng gồm giả thuyết, loại rủi ro, phương pháp và một bằng chứng cần ghi. Chọn việc cần làm rõ trước khi chuyển sang dữ liệu thật; nêu một điều không thể suy ra từ prototype giao diện.

### Bài 2. Xử lý ngoại lệ trong kiểm thử tác vụ

Prototype quản lý tồn kho dùng dữ liệu giả lập, đã thử với sáu người phù hợp. Bốn người chọn đúng cửa hàng và kỳ dữ liệu không cần gợi ý; một người chỉ đúng sau khi được nhắc; một người đọc nhầm báo cáo cửa hàng B thành A do màn hình hiển thị sai tên. Quy tắc đặt trước: chỉ chuyển sang pilot nhỏ nếu ít nhất năm người hoàn thành đúng không gợi ý và không có lỗi nhầm cửa hàng.

**Đầu ra:** phân loại đủ sáu kết quả, đối chiếu từng điều kiện và viết quyết định tiếp theo. Đề xuất hai việc phải làm trước khi thử lại; không dùng dữ liệu thật để tái hiện lỗi.

### Bài 3. Đếm đúng cửa sổ và mức hỗ trợ

Vòng dịch vụ lập lịch ca thủ công có tám quản lý quán cà phê nhận lịch lần đầu. Khi đóng dữ liệu, năm người đã tới hạn lập lịch tuần kế tiếp, ba người chưa tới hạn. Trong năm người tới hạn: ba người tự gửi đủ yêu cầu và chỉ ra được quyết định dùng lịch trước đó; một người gửi đủ chỉ sau khi nhân sự nhập hộ; một người mất liên lạc. Quy tắc trước chạy chỉ cho phép tiếp tục sang thử tự phục vụ nếu ít nhất bốn trong năm người tới hạn vừa có bằng chứng dùng lịch vừa tự gửi đủ yêu cầu, không cần nhập hộ; không có sự cố nghiêm trọng. Kế hoạch đã cho phép ba người còn lại nằm ngoài cửa sổ vòng này.

**Đầu ra:** tính số đạt trên số đã tới hạn, lập sổ đối chiếu đủ tám người theo nhóm kết quả, và viết kết luận về quyết định tiếp theo. Nêu cách báo trường hợp mất liên lạc và một kết luận về thị trường không được phép đưa ra.

### Bài 4. Thiết kế tổng hợp chuỗi học trong hai tuần

Một nhóm muốn thêm “Tạo báo cáo tuần trong một lần bấm” vào phần mềm hiện có cho cửa hàng. Nhóm chưa xây tính năng. Có các dữ kiện giả định:

- Tám cuộc trao đổi gần đây cho thấy người dùng phàn nàn về việc làm báo cáo, nhưng chưa ai quan sát một lần làm cụ thể.
- Trong tám người, ba người tự làm báo cáo, ba người nhận báo cáo từ nhân viên, hai người không làm theo tuần. Đây là mẫu thuận tiện, không đại diện thị trường.
- Dữ liệu của hai nguồn phổ biến đã được nhóm kiểm tra có thể nhập qua tệp trong môi trường thử; chưa kiểm tra kết nối tự động.
- Thiết kế hiện tại giả định người dùng hiểu “doanh thu ròng”, nhưng nhóm chưa thống nhất ý nghĩa của chỉ số đó với người dùng.
- Nhóm có thể tiếp cận thêm người phù hợp trong hai tuần. Chưa có đủ dữ liệu lưu lượng để lập một thử nghiệm A/B cho tác động nhỏ.
- Báo cáo dùng trong thử nghiệm không được tự động gửi cho đối tác, không được thay đổi dữ liệu nguồn và không được chứa dữ liệu định danh không cần thiết.

Hãy thực hiện:

1. Viết quyết định nên đưa ra ở cuối hai tuần, nhỏ hơn quyết định ra mắt toàn bộ.
2. Tách ít nhất ba giả thuyết và chỉ ra rủi ro chính của từng giả thuyết.
3. Chọn phương pháp đầu tiên, giải thích tại sao không chọn A/B hoặc chỉ phát khảo sát ý định.
4. Đề xuất bằng chứng cần ghi, một điều kiện bảo vệ và một điều thử nghiệm không thể kết luận.
5. Nêu bước tiếp theo nếu người dùng thích báo cáo nhưng thường hiểu sai “doanh thu ròng”.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

#### Bài 1

| Giả thuyết | Rủi ro | Phương pháp và bằng chứng cần ghi |
|---|---|---|
| H-A | Vấn đề và giá trị | Quan sát một lần tìm tài liệu gần đây, ghi mục đích công việc, các lần tìm lại và cách xoay xở; lời phàn nàn chưa cho biết nguyên nhân thực |
| H-B | Khả năng sử dụng và tin cậy | Kiểm thử tác vụ chia sẻ bằng dữ liệu mô phỏng; yêu cầu người dùng giải thích ai sẽ xem được tài liệu, vì tới màn hình cuối chưa đồng nghĩa hiểu đúng quyền |
| H-C | Khả thi kỹ thuật | Kiểm tra tài liệu API và thử nghiệm nhỏ trong môi trường được phép với dữ liệu mô phỏng; đối chiếu trường phân quyền cần có, không chỉ việc API trả dữ liệu |

Làm rõ H-C cùng phạm vi quyền và điều kiện bảo vệ trước khi chuyển sang dữ liệu thật, vì thiếu trường phân quyền có thể khiến thiết kế không dùng được an toàn. Có thể quan sát H-A với tài liệu đã làm mờ được phép dùng song song. Prototype không chứng minh API tôn trọng quyền hay có thể vận hành thật: nó chỉ giả lập cách tương tác.

#### Bài 2

Kết quả là bốn hoàn thành không gợi ý, một hoàn thành có gợi ý và một sai; không phải năm người tự hoàn thành. Cả điều kiện ít nhất năm người tự hoàn thành lẫn điều kiện không nhầm cửa hàng đều chưa đạt. Chưa chuyển sang pilot, dù toàn bộ dữ liệu là giả lập, vì lỗi nhầm cửa hàng có thể gây hậu quả khi dùng thật.

Hai việc trước vòng lại: (1) tìm và sửa nguyên nhân gắn tên cửa hàng với dữ liệu, kiểm tra các trạng thái bằng bộ dữ liệu giả lập phân biệt rõ A/B; (2) rà lại tác vụ và kịch bản điều phối để tách gợi ý khỏi tự hoàn thành, rồi tuyển người phù hợp cho vòng thử lại. Chỉ xem xét chuyển bước sau khi quan sát lại theo quy tắc, không chỉ dựa trên việc đã sửa thiết kế.

#### Bài 3

Chỉ số chính là **3/5 người đã tới hạn** đạt cả hai điều kiện, không phải 4/5, 3/8 hay 3/3. Sổ đối chiếu: ba tự gửi và dùng lịch; một được nhập hộ, không tính đạt; một mất liên lạc, chưa xác nhận hành vi; ba chưa tới hạn nằm ngoài mẫu số theo kế hoạch. Tổng là tám, không mất trường hợp nào.

Chưa đạt ngưỡng 4/5 nên chưa cấp bước tự phục vụ theo quy tắc này. Không có sự cố chỉ thỏa điều kiện bảo vệ, không bù cho thiếu hành vi. Người mất liên lạc vẫn ở mẫu số đã tới hạn và được ghi là chưa quan sát thấy đạt, không tự gán là không có nhu cầu; tìm nguyên nhân theo phạm vi đã đồng ý và xem cần thêm vòng học nào. Không kết luận “60% thị trường sẽ mua”, vì mẫu dịch vụ có hỗ trợ này không đại diện và chưa đo thanh toán.

#### Bài 4

**Quyết định cuối hai tuần:** có nên tiếp tục thử cung cấp một loại báo cáo đã xác định cho nhóm trực tiếp làm báo cáo hằng tuần, hay cần đổi vấn đề hoặc đầu ra trước. Chưa quyết định xây toàn bộ kết nối tự động hay ra mắt rộng.

**Các giả thuyết có thể tách:**

- Vấn đề: những người trực tiếp làm báo cáo đang tốn công đáng kể ở một bước lặp lại, không chỉ không thích báo cáo nói chung.
- Giá trị: một đầu ra được chuẩn hóa giúp họ đưa ra một quyết định rõ hơn hoặc giảm phần việc cần thiết.
- Khả năng sử dụng và hiểu đúng: họ hiểu các chỉ số theo ý nghĩa dự kiến và không đưa ra kết luận sai.
- Khả thi: quy trình có thể có đủ trường dữ liệu đầu vào; việc nhập tệp đã khả thi không đồng nghĩa kết nối tự động đã khả thi.

**Lựa chọn đầu tiên:** tuyển người thực sự tự làm báo cáo hằng tuần, quan sát một lần làm gần đây và hỏi về tài liệu, bước kiểm tra, người nhận cùng quyết định sử dụng đầu ra. Đồng thời tìm hiểu riêng vai trò người nhận hoặc người mua nếu họ ảnh hưởng quyết định sản phẩm; không gộp tất cả thành một nhóm đồng nhất. Sau khi hiểu đầu ra và có quyền dùng dữ liệu phù hợp, có thể cung cấp một báo cáo thủ công giới hạn để thử giá trị.

Không chọn A/B lúc này vì chưa có biến thể sản phẩm và điều kiện đo lường phù hợp; câu hỏi chính còn là vấn đề và cách hiểu, không phải tác động của một thay đổi đã xác định. Khảo sát ý định có thể cho nhiều câu trả lời nhưng không giải quyết được việc chưa hiểu công việc thực tế và khái niệm “doanh thu ròng”.

**Bằng chứng nên ghi:** lần báo cáo cụ thể, thao tác và thời gian theo từng bước, điểm phải sửa, nguồn dữ liệu, cách kiểm tra, quyết định sau báo cáo và các câu hỏi người dùng đặt ra. Nếu cung cấp đầu ra thử, ghi họ sử dụng nó thế nào và có phải giải thích thêm không. Lời khen là thông tin phụ, không thay cho hành vi.

**Điều kiện bảo vệ:** chỉ dùng dữ liệu cần thiết trong môi trường được thống nhất; mọi đầu ra ghi rõ trạng thái thử và được kiểm tra trước khi người dùng dùng cho quyết định ngoài phạm vi thử. Dừng nếu phát hiện lẫn dữ liệu giữa các cửa hàng. Không gửi hay sửa dữ liệu nguồn thay người tham gia.

**Giới hạn kết luận:** kết quả không ước lượng được tỷ lệ nhu cầu toàn thị trường, mức chấp nhận giá hay năng lực của một hệ thống kết nối tự động.

**Nếu thích nhưng hiểu sai chỉ số:** chưa coi luồng là đạt. Làm rõ ý nghĩa chỉ số trong bối cảnh công việc, sửa cách tính hoặc cách trình bày khi cần, rồi thử lại tác vụ đọc và ra quyết định trên ví dụ có đáp án đối chiếu. Có thể hỏi họ giải thích bằng lời của mình và chỉ ra số liệu họ sẽ dùng. Mục tiêu là hiểu đúng, không phải học thuộc định nghĩa sau khi được người nghiên cứu nhắc.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao điểm hấp dẫn thương mại cao không bù được việc chưa có quyền xử lý dữ liệu cần cho thử nghiệm?
2. Prototype hoàn thành tác vụ và thử nghiệm kỹ thuật lấy đủ trường dữ liệu trả lời hai câu hỏi khác nhau như thế nào?
3. Lượt đăng ký qua cửa tính năng chưa có cho biết điều gì, và cần công bố gì để tránh tạo kỳ vọng sai?
4. Concierge khác Wizard of Oz ở đâu, và vì sao khác biệt này có thể ảnh hưởng bằng chứng quan sát được?
5. Khi nào nên ghi “chưa phân định” thay vì “giả thuyết bị bác bỏ”?
6. Vì sao cần ghi cả ngưỡng không tiếp tục trước khi chạy, thay vì chỉ ghi mục tiêu thành công?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Quyền xử lý và mức an toàn là điều kiện chặn, không phải lợi ích đem trao đổi với doanh thu. Khi chưa rõ quyền, chỉ dùng dữ liệu mô phỏng hoặc phạm vi đã được phép; nếu không, việc tạo bằng chứng có thể tự gây thiệt hại hoặc làm mất tin cậy.
2. Prototype kiểm tra người dùng hiểu và thao tác ra sao trong mẫu thử; thử nghiệm kỹ thuật kiểm tra một phụ thuộc có thực hiện được trong ràng buộc hay không. Thành công ở một phía không xác nhận phía kia, vì giao diện có thể giả lập kết quả và API hoạt động không bảo đảm người dùng hiểu nó.
3. Đăng ký cho thấy sự quan tâm tới lời mời trong kênh và điều kiện đã trình bày, chưa cho thấy sử dụng lặp lại hay mua. Cần nói rõ tính năng đang thử/chưa cung cấp, hành động đăng ký dẫn đến điều gì và dữ liệu liên hệ được dùng trong phạm vi nào, để người dùng không dựa vào chức năng chưa tồn tại.
4. Concierge thường để người dùng làm việc trực tiếp với nhóm cung cấp thủ công; Wizard of Oz đặt giao diện ở trước phần xử lý bằng người. Quan hệ trực tiếp, mức hỗ trợ và kỳ vọng về tự động hóa có thể đổi hành vi, nên phải ghi rõ hỗ trợ và không che thông tin quan trọng về xử lý dữ liệu hoặc hành động thực tế.
5. Khi tuyển sai đối tượng, đo sai, chưa đủ cửa sổ, thiếu quan sát hoặc tín hiệu chưa phân biệt được nguyên nhân. Những vấn đề đó làm bằng chứng chưa trả lời được giả thuyết; chỉ không đạt trong một phép thử hợp lệ mới làm yếu giả thuyết theo cách dự kiến.
6. Ngưỡng không tiếp tục làm rõ kết quả nào thực sự khiến nhóm đổi hướng và chống đổi tiêu chuẩn sau khi nhìn dữ liệu. Cần thêm nhánh chưa phân định và điều kiện dừng, vì tín hiệu xấu do lỗi đo hay sự cố an toàn không nên bị gộp thành thất bại thương mại thông thường.

</details>

## Checklist trước khi xuất bản

- [ ] Quyết định cuối vòng học có phạm vi nhỏ, nêu rõ việc nào được và chưa được đầu tư.
- [ ] Mỗi giả thuyết gắn với nhóm người dùng, bối cảnh, hành vi và kết quả có thể khiến nhóm đổi quyết định.
- [ ] Danh sách rủi ro tách điều kiện chặn về dữ liệu/quyền khỏi giả định giá trị và giả định tối ưu hóa.
- [ ] Phương pháp được chọn tạo đúng loại bằng chứng; có ghi ít nhất một điều nó không thể kết luận.
- [ ] Điều kiện tuyển và loại trừ phân biệt người làm, người nhận đầu ra và người có quyền mua.
- [ ] Chỉ số chính ghi đơn vị, tử số, mẫu số, cửa sổ và mức hỗ trợ được phép; đối chiếu được mọi nhánh rơi rụng.
- [ ] Ngưỡng tiếp tục, không tiếp tục và chưa phân định được chốt trước khi chạy, không sửa để khớp kết quả đẹp.
- [ ] Phạm vi dữ liệu, người truy cập, thời hạn giữ/xóa và quyền dừng của người tham gia được xác định trước.
- [ ] Điều kiện dừng có người chịu trách nhiệm; lỗi dữ liệu nghiêm trọng chặn chuyển bước dù đạt ngưỡng hành vi.
- [ ] Biên bản kết quả báo số đếm, ngoại lệ, hỗ trợ và giới hạn suy rộng; bước tiếp theo giải quyết bất định còn lại thay vì tuyên bố đã xác nhận mọi rủi ro.

## Kết luận: thử đúng điều có thể làm thay đổi hướng đi

Một lựa chọn phương pháp tốt nối được năm điểm:

> Quyết định sắp đưa ra → giả thuyết có thể sai → rủi ro đáng giảm trước → bằng chứng cần quan sát → phương pháp và quy tắc hành động phù hợp.

Trước khi chốt kế hoạch, hãy kiểm tra: nếu kết quả ngược kỳ vọng, nhóm có thật sự thay đổi quyết định không? Nếu chưa, hãy thu nhỏ hoặc viết lại câu hỏi. Mục tiêu của khám phá sản phẩm không phải tích lũy hoạt động, mà là giảm bất định đủ để cam kết bước tiếp theo một cách có trách nhiệm.

## Tài liệu tham khảo

1. [GOV.UK Service Manual — Plan a round of user research](https://www.gov.uk/service-manual/user-research/plan-round-of-user-research). Tra cứu cách chốt mục tiêu, giả định, quyết định cần hỗ trợ, lựa chọn phương pháp và chuẩn bị người tham gia cho một vòng nghiên cứu.
2. [Strategyzer — Validate Your Ideas with the Test Card](https://www.strategyzer.com/library/validate-your-ideas-with-the-test-card). Tra cứu bốn phần cốt lõi của thẻ thử nghiệm: giả thuyết, cách thử, dữ liệu đo và ngưỡng thành công.
3. [Microsoft Research — Online Experimentation at Microsoft](https://www.microsoft.com/en-us/research/publication/online-experimentation-at-microsoft/). Tra cứu vai trò của ngẫu nhiên hóa và thiết kế phù hợp trong thử nghiệm đối chứng nhằm đánh giá tác động lên hành vi khách hàng.
