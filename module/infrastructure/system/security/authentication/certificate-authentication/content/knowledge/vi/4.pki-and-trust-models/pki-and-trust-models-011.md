# Ghim chứng chỉ hoặc khóa công khai và rủi ro khi chuyển đổi khóa hoặc CA

Ghim chứng chỉ (certificate pinning) và ghim khóa công khai (public-key pinning) là các kỹ thuật giới hạn chứng chỉ hoặc khóa nào được chấp nhận khi xác thực một danh tính cụ thể. Chúng có thể giảm nguy cơ một chứng chỉ giả mạo được chấp nhận chỉ vì nó được một tổ chức phát hành nằm trong kho tin cậy ký. Tuy nhiên, pinning tạo thêm một ràng buộc vận hành: khi khóa, chứng chỉ hoặc tổ chức phát hành thay đổi, mọi bên xác minh cần được cập nhật đúng thời điểm.

Nếu thay khóa hoặc chuyển CA mà không chuẩn bị, hệ thống có thể từ chối cả chứng chỉ hợp lệ của dịch vụ thật, gây gián đoạn kết nối. Ngược lại, nếu giữ pin cũ quá lâu hoặc mở rộng tập pin không kiểm soát, mục tiêu giới hạn tin cậy có thể bị suy yếu. Bài học này giải thích cách chọn loại pin, quản lý vòng đời và chuyển đổi an toàn ở mức bảo mật hệ thống nói chung, độc lập với ngôn ngữ lập trình và nền tảng.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích pinning là gì và phân biệt ghim chứng chỉ với ghim khóa công khai.
- So sánh pin lá, pin khóa công khai và pin CA theo phạm vi tin cậy.
- Nêu những gì pinning có thể giảm thiểu và những gì nó không thay thế.
- Xây dựng kế hoạch pin dự phòng và chuyển đổi khóa hoặc CA có giai đoạn chồng lấn.
- Nhận diện rủi ro khóa cứng kết nối, mất khóa, CA bị xâm phạm và client chưa được cập nhật.

## 1. Pinning trong mô hình tin cậy chứng chỉ

Trong xác thực dựa trên chứng chỉ, bên xác minh thường kiểm tra đường dẫn chứng nhận từ chứng chỉ của chủ thể tới một điểm tin cậy đã cấu hình. Nhiều hệ thống có sẵn một tập CA được tin cậy. Nếu chứng chỉ có chuỗi hợp lệ, đúng tên chủ thể, còn hiệu lực và đáp ứng chính sách, hệ thống có thể chấp nhận chứng chỉ đó.

Pinning bổ sung một điều kiện hẹp hơn: ngoài các kiểm tra chứng chỉ thông thường, bên xác minh còn yêu cầu chứng chỉ hoặc khóa công khai phải khớp với một giá trị đã được tin cậy trước đó (pin). Giá trị pin thường được xác định cho một dịch vụ, tên miền, thiết bị hoặc nhóm chủ thể cụ thể.

Ví dụ, một ứng dụng chỉ kết nối tới dịch vụ thanh toán nếu chứng chỉ của dịch vụ có khóa công khai khớp với một khóa đã được tổ chức phê duyệt trước. Một chứng chỉ khác có thể được một CA công khai hợp lệ ký và có tên máy chủ đúng, nhưng vẫn bị từ chối nếu khóa không khớp pin đã cấu hình.

### Pinning giải quyết rủi ro nào?

Pinning có thể giảm tác động của việc một CA được tin cậy phát hành nhầm hoặc bị lợi dụng để cấp chứng chỉ cho một chủ thể giả mạo. Nếu chứng chỉ giả có khóa công khai khác với pin đã lưu, bên xác minh có thể phát hiện sự không khớp và từ chối kết nối.

Pinning không loại bỏ nhu cầu kiểm tra chứng chỉ. Một chứng chỉ khớp pin vẫn cần được đánh giá theo các quy tắc phù hợp, như:

- Danh tính hoặc tên chủ thể phải đúng với dịch vụ đang được truy cập.
- Chữ ký và đường dẫn chứng nhận phải hợp lệ theo chính sách.
- Thời hạn Not Before và Not After phải được đáp ứng.
- Mục đích sử dụng và các giới hạn của chứng chỉ phải phù hợp.
- Trạng thái thu hồi phải được xử lý theo chính sách áp dụng.
- Chủ thể phải chứng minh quyền kiểm soát khóa riêng tương ứng khi giao thức yêu cầu.

Pinning là một lớp kiểm soát bổ sung, không phải cách thay thế toàn bộ quy trình xác minh chứng chỉ.

## 2. Ghim chứng chỉ và ghim khóa công khai

Hai cách ghim phổ biến có đặc tính vận hành khác nhau.

### Ghim chứng chỉ

Ghim chứng chỉ thường lưu dấu vân tay (fingerprint) hoặc giá trị băm của toàn bộ chứng chỉ được chấp nhận. Bên xác minh so sánh chứng chỉ nhận được với giá trị đã lưu.

Ưu điểm là ràng buộc rất cụ thể: chỉ đúng chứng chỉ đã được ghim mới khớp. Điều này giới hạn rõ chứng chỉ được chấp nhận, nhưng cũng làm việc gia hạn phức tạp. Khi CA phát hành chứng chỉ mới, nội dung chứng chỉ thay đổi, kể cả khi chứng chỉ mới dùng lại cùng khóa công khai. Pin của chứng chỉ cũ sẽ không tự khớp với chứng chỉ mới.

Ghim toàn bộ chứng chỉ phù hợp khi chứng chỉ có vòng đời được kiểm soát chặt và bên xác minh có cơ chế cập nhật pin đáng tin cậy. Nếu hệ thống thường xuyên gia hạn chứng chỉ, cách này dễ gây gián đoạn khi pin mới chưa được phân phối.

### Ghim khóa công khai

Ghim khóa công khai thường lưu dấu vân tay hoặc giá trị băm của phần thông tin khóa công khai trong chứng chỉ, thường là Subject Public Key Info (SPKI). Bên xác minh trích xuất khóa công khai từ chứng chỉ nhận được và so sánh với pin.

Nếu chứng chỉ được gia hạn nhưng vẫn dùng cùng cặp khóa, pin khóa công khai có thể tiếp tục khớp dù số sê-ri, thời hạn hoặc chữ ký chứng chỉ đã thay đổi. Điều này giúp việc gia hạn chứng chỉ linh hoạt hơn so với ghim toàn bộ chứng chỉ.

Tuy nhiên, nếu khóa công khai thay đổi, pin cũng cần được cập nhật. Việc giữ nguyên khóa chỉ để tránh cập nhật pin có thể kéo dài vòng đời của khóa và tăng hậu quả nếu khóa riêng bị lộ. Chuyển đổi khóa theo lịch vẫn cần được lên kế hoạch.

### So sánh nhanh

| Tiêu chí | Ghim chứng chỉ | Ghim khóa công khai |
|---|---|---|
| Giá trị được ghim | Toàn bộ chứng chỉ hoặc dấu vân tay chứng chỉ | Khóa công khai, thường là dấu vân tay SPKI |
| Gia hạn chứng chỉ nhưng giữ nguyên khóa | Thường phải cập nhật pin vì chứng chỉ mới khác | Pin có thể tiếp tục khớp |
| Thay khóa | Phải cập nhật pin | Phải cập nhật pin |
| Mức độ ràng buộc | Rất cụ thể với một chứng chỉ | Ràng buộc với khóa, có thể dùng qua nhiều chứng chỉ |
| Rủi ro vận hành | Dễ lỗi khi gia hạn hoặc phát hành lại chứng chỉ | Dễ lỗi khi luân chuyển khóa nếu thiếu pin dự phòng |
| Rủi ro khi khóa riêng bị lộ | Chứng chỉ ghim vẫn có thể bị lạm dụng nếu khóa riêng tương ứng bị lộ | Mọi chứng chỉ sử dụng khóa công khai đã ghim có thể bị ảnh hưởng |

Ghim chứng chỉ không tự động an toàn hơn trong mọi tình huống; ghim khóa công khai cũng không luôn là lựa chọn tốt nhất. Lựa chọn phụ thuộc vào chu kỳ phát hành, cách phân phối cập nhật, yêu cầu luân chuyển khóa và khả năng khôi phục khi pin không còn dùng được.

## 3. Pin lá, pin CA và phạm vi tin cậy

Pin có thể áp dụng ở những cấp khác nhau của đường dẫn chứng nhận. Cấp được chọn quyết định mức độ rộng của các chứng chỉ có thể được chấp nhận.

### Pin chứng chỉ hoặc khóa của chủ thể cuối

Pin lá (leaf pin) ràng buộc trực tiếp với chứng chỉ hoặc khóa công khai của máy chủ, thiết bị hay dịch vụ cuối cùng. Phạm vi chấp nhận thường hẹp, giúp giới hạn những khóa có thể đại diện cho dịch vụ đó.

Đổi lại, mỗi lần thay khóa hoặc phát hành chứng chỉ với khóa mới đều cần quy trình cập nhật pin ở các bên xác minh. Nếu một dịch vụ có nhiều cụm, vùng triển khai hoặc điểm kết nối, phải bảo đảm pin được đồng bộ với toàn bộ các điểm thực sự hợp lệ.

### Pin CA hoặc khóa CA

Pin CA ràng buộc với chứng chỉ hoặc khóa công khai của một CA, thường là CA gốc hoặc CA trung gian. Khi một chứng chỉ chủ thể có đường dẫn tới CA được ghim, nó có thể được chấp nhận nếu các kiểm tra khác cũng đạt.

Pin CA thuận tiện hơn khi một tổ chức phát hành nhiều chứng chỉ hoặc thường xuyên thay chứng chỉ chủ thể. Tuy nhiên, phạm vi tin cậy rộng hơn: mọi chứng chỉ phù hợp được CA đó phát hành trong phạm vi chính sách có thể trở thành ứng viên được chấp nhận. Nếu CA bị xâm phạm hoặc phát hành sai, pin CA không nhất thiết ngăn được chứng chỉ giả do chính CA đã ghim ký.

### Phạm vi và đánh đổi

| Loại pin | Phạm vi tin cậy | Tác động khi thay đổi |
|---|---|---|
| Chứng chỉ lá | Một chứng chỉ cụ thể | Phải cập nhật khi chứng chỉ thay đổi |
| Khóa công khai lá | Một khóa của chủ thể cuối | Phải cập nhật khi khóa thay đổi |
| Chứng chỉ CA | Một chứng chỉ CA cụ thể | Phải cập nhật khi chứng chỉ CA được thay thế hoặc tái phát hành |
| Khóa công khai CA | Khóa của CA | Phải cập nhật khi CA thay khóa |

Pin càng rộng thì quản lý cập nhật có thể thuận tiện hơn, nhưng phạm vi ảnh hưởng nếu khóa hoặc CA bị xâm phạm cũng có thể lớn hơn. Không nên ghim CA chỉ vì nó giảm số lần phải cập nhật pin; cần xác định rõ mức tin cậy mà tổ chức muốn trao cho CA đó.

## 4. Pinning không thay thế xác minh danh tính

Một pin khớp chỉ cho biết giá trị nhận được trùng với giá trị đã được cấu hình. Nó không tự chứng minh rằng yêu cầu hiện tại đang truy cập đúng dịch vụ, rằng chứng chỉ còn hạn hoặc rằng chứng chỉ chưa bị thu hồi.

Ví dụ, cùng một khóa công khai có thể xuất hiện trong chứng chỉ có tên chủ thể khác hoặc mục đích sử dụng không phù hợp. Nếu hệ thống chỉ kiểm tra pin mà bỏ qua xác minh tên máy chủ và các trường hợp lệ khác, nó có thể chấp nhận chứng chỉ sai ngữ cảnh.

Quy trình xác minh nên giữ các bước độc lập:

1. Xác định danh tính dịch vụ mà bên gọi muốn truy cập.
2. Kiểm tra chứng chỉ, chuỗi tin cậy, thời hạn, mục đích và trạng thái theo chính sách.
3. Xác minh bên đối tác kiểm soát khóa riêng tương ứng trong giao thức.
4. So sánh pin theo phạm vi dịch vụ đã cấu hình.
5. Chỉ thiết lập hoặc tiếp tục phiên khi tất cả điều kiện bắt buộc đều đạt.

Thứ tự thực thi cụ thể phụ thuộc giao thức, nhưng kết quả pinning không được dùng để bỏ qua các kiểm tra bảo mật còn lại.

## 5. Pin dự phòng và quản lý tập pin

Một hệ thống chỉ có một pin đang hoạt động sẽ dễ bị khóa kết nối khi chứng chỉ hoặc khóa phải thay đổi. Vì vậy, thiết kế pinning cần tính đến pin dự phòng (backup pin).

Tập pin có thể gồm:

- **Pin hiện tại:** khóa hoặc chứng chỉ đang được dịch vụ sử dụng.
- **Pin dự phòng:** giá trị đã được xác minh và phân phối trước, dự kiến dùng trong lần chuyển đổi tiếp theo.
- **Pin khôi phục khẩn cấp:** giá trị dành cho tình huống thay đổi ngoài kế hoạch, nếu mô hình vận hành có nhu cầu và có quy trình phê duyệt riêng.

Pin dự phòng phải tương ứng với khóa hoặc chứng chỉ thực sự được kiểm soát. Không nên thêm một tập lớn pin không cần thiết chỉ để giảm khả năng xảy ra lỗi; mỗi pin bổ sung mở rộng phạm vi những gì bên xác minh có thể chấp nhận.

### Nguyên tắc quản lý tập pin

- Giới hạn pin theo đúng dịch vụ, tên định danh và môi trường cần bảo vệ.
- Phân biệt pin đang hoạt động với pin dự phòng, ghi rõ mục đích và thời điểm dự kiến sử dụng.
- Bảo vệ tính toàn vẹn của cấu hình pin và quy trình cập nhật.
- Chỉ đưa pin mới vào sau khi xác minh nguồn gốc và quyền kiểm soát khóa tương ứng.
- Loại bỏ pin không còn cần thiết theo kế hoạch, đặc biệt sau sự cố hoặc khi khóa bị thu hồi.
- Theo dõi các phiên bản client và mức độ triển khai để biết nhóm nào còn giữ pin cũ.

### Không để pin dự phòng trở thành lối tắt tin cậy

Pin dự phòng chỉ hữu ích nếu được chuẩn bị trước và kiểm soát như pin chính. Nếu pin dự phòng trỏ tới một CA quá rộng hoặc một khóa không được bảo vệ đúng cách, nó có thể trở thành đường vòng làm suy yếu chính sách pinning.

Việc thêm pin mới nên có xác nhận từ kênh quản trị đáng tin cậy. Không nên tự động tin một khóa mới chỉ vì kết nối hiện tại thất bại hoặc vì máy chủ gửi thông báo rằng khóa đã thay đổi.

## 6. Rủi ro khi chuyển đổi khóa

Chuyển đổi khóa (key rotation) là thay cặp khóa đang dùng bằng cặp khóa mới theo kế hoạch hoặc để ứng phó sự cố. Pinning làm cho chuyển đổi khóa trở thành một thay đổi cần phối hợp giữa dịch vụ phát hành chứng chỉ và mọi bên xác minh có pin.

### Các rủi ro chính

**Client chưa có pin mới.** Máy chủ bắt đầu dùng khóa mới nhưng client chỉ biết khóa cũ. Client từ chối kết nối dù chứng chỉ mới hợp lệ theo PKI thông thường.

**Pin mới được phân phối quá muộn.** Nếu client cần kết nối với máy chủ để tải pin mới, nhưng lại cần pin mới mới được phép kết nối, hệ thống rơi vào vòng lặp không thể cập nhật.

**Pin dự phòng không còn đúng.** Khóa dự phòng có thể đã bị thay thế, thu hồi hoặc không còn được dịch vụ sử dụng. Một pin cũ tưởng là phương án khôi phục có thể không giúp kết nối phục hồi.

**Giữ khóa cũ quá lâu.** Tổ chức có thể trì hoãn luân chuyển khóa để tránh cập nhật pin. Điều này kéo dài thời gian sử dụng khóa và có thể tăng hậu quả khi khóa riêng bị lộ.

**Mất khóa hoặc nghi ngờ khóa bị xâm phạm.** Nếu khóa riêng bị lộ, cần thay khóa và đánh giá phạm vi ảnh hưởng. Giữ pin cũ chỉ để duy trì tương thích có thể tiếp tục chấp nhận một khóa không còn đáng tin.

### Chuyển đổi có giai đoạn chồng lấn

Khi thay khóa theo kế hoạch, tổ chức có thể chuẩn bị pin mới trước khi dịch vụ chuyển sang khóa mới:

~~~text
Giai đoạn chuẩn bị:
Client tin cậy: [Pin cũ] [Pin mới dự phòng]
Máy chủ dùng:   [Khóa cũ]

Giai đoạn chuyển đổi:
Client tin cậy: [Pin cũ] [Pin mới]
Máy chủ dùng:                 [Khóa mới]

Giai đoạn hoàn tất:
Client tin cậy: [Pin mới]
Máy chủ dùng:   [Khóa mới]
~~~

Mục tiêu là bảo đảm client đã nhận và xác minh pin mới trước khi máy chủ ngừng dùng khóa cũ. Khoảng chồng lấn cần được xác định theo khả năng triển khai thực tế, thời gian cập nhật client và chính sách bảo mật. Không nên duy trì hai khóa được chấp nhận vô thời hạn.

## 7. Rủi ro khi chuyển đổi CA

Chuyển đổi CA (CA migration) xảy ra khi một tổ chức thay CA phát hành, thay khóa của CA, thay chứng chỉ CA hoặc thay cấu trúc phân cấp tin cậy. Đây là thay đổi ở cấp nền tảng tin cậy và có thể ảnh hưởng đồng thời tới nhiều dịch vụ.

### Các dạng thay đổi thường gặp

- Thay chứng chỉ CA nhưng giữ nguyên khóa công khai.
- CA giữ danh tính nhưng chuyển sang cặp khóa mới.
- Thay CA trung gian hoặc thay CA gốc được tin cậy.
- Chuyển từ CA cũ sang CA mới do thay đổi nhà cung cấp hoặc chính sách.
- Thu hồi hoặc loại bỏ CA cũ sau sự cố bảo mật.

Mỗi dạng thay đổi có tác động khác nhau. Nếu chỉ thay chứng chỉ CA nhưng giữ khóa, pin khóa công khai có thể vẫn khớp trong khi pin toàn bộ chứng chỉ không khớp. Nếu CA đổi khóa, cả pin chứng chỉ và pin khóa công khai đều cần được xem xét. Nếu thay CA, đường dẫn chứng nhận mới có thể không kết thúc tại điểm tin cậy đã cấu hình trên client.

### Rủi ro khi chuyển CA

- **Kho tin cậy chưa cập nhật:** client không nhận biết CA mới và từ chối chuỗi chứng nhận.
- **Pin CA cũ còn hiệu lực trong cấu hình:** client có thể tiếp tục chỉ chấp nhận CA cũ, kể cả khi dịch vụ đã chuyển sang CA mới.
- **Chuỗi chứng nhận không tương thích:** máy chủ gửi thiếu chứng chỉ trung gian hoặc client không xây dựng được đường dẫn mới.
- **CA cũ bị loại bỏ quá sớm:** một số hệ thống hoặc thiết bị chưa được cập nhật có thể mất kết nối.
- **CA cũ bị xâm phạm:** giữ giai đoạn chồng lấn quá lâu có thể duy trì sự tin cậy với một CA không còn an toàn.
- **Pin CA quá rộng:** pin mới có thể vô tình mở rộng tin cậy cho nhiều dịch vụ hoặc chủ thể ngoài phạm vi dự định.

Một số hạ tầng sử dụng chứng chỉ CA được ký chéo (cross-signing) trong giai đoạn chuyển tiếp để hỗ trợ nhiều đường dẫn tin cậy. Cơ chế này có thể giúp các client cũ và mới cùng xác minh trong một khoảng thời gian, nhưng đường dẫn thực tế còn phụ thuộc vào chứng chỉ được cung cấp, kho tin cậy và chính sách của bên xác minh. Không nên coi cross-signing là cách tự động giải quyết mọi vấn đề chuyển đổi CA.

## 8. Quy trình chuyển đổi pin, khóa hoặc CA

Một kế hoạch chuyển đổi nên bắt đầu bằng việc lập danh sách các bên phụ thuộc: dịch vụ phát hành chứng chỉ, client, thiết bị, đối tác, kho tin cậy, pin đang triển khai và thời hạn cập nhật.

### Giai đoạn 1: khảo sát và chuẩn bị

1. Xác định chính xác pin hiện tại là pin chứng chỉ, pin SPKI hay pin CA.
2. Xác định phạm vi áp dụng của mỗi pin: dịch vụ, tên chủ thể, môi trường và nhóm client.
3. Kiểm tra khóa hoặc CA mới đã được tạo, bảo vệ và phê duyệt đúng quy trình.
4. Xác minh chứng chỉ mới, chuỗi tin cậy, mục đích sử dụng và trạng thái.
5. Tạo pin dự phòng từ khóa hoặc chứng chỉ mới đã xác minh.
6. Xác định cách phân phối cấu hình mới qua một kênh có bảo vệ tính toàn vẹn và xác thực nguồn.

### Giai đoạn 2: phân phối và xác minh

1. Phân phối pin mới tới các bên xác minh trước khi dịch vụ bắt đầu dùng khóa mới.
2. Kiểm tra các phiên bản client đã nhận cấu hình mới và các phiên bản còn giữ pin cũ.
3. Xác nhận pin mới khớp với chứng chỉ hoặc khóa mà dịch vụ dự kiến sử dụng.
4. Kiểm tra quy trình khôi phục nếu cập nhật thất bại.
5. Theo dõi tỷ lệ kết nối thành công và các lỗi không khớp pin.

### Giai đoạn 3: chuyển dịch vụ

1. Chuyển dịch vụ sang khóa hoặc CA mới theo cửa sổ thay đổi đã phê duyệt.
2. Xác minh đường dẫn chứng nhận được cung cấp đầy đủ và được các client mục tiêu chấp nhận.
3. Theo dõi các client còn cố gắng dùng pin hoặc CA cũ.
4. Giữ cơ chế tương thích cũ trong khoảng thời gian đã xác định, nếu chính sách và tình trạng bảo mật cho phép.

### Giai đoạn 4: kết thúc và thu hồi tin cậy cũ

1. Xác nhận các bên phụ thuộc đã chuyển sang cấu hình mới hoặc có kế hoạch loại bỏ.
2. Ngừng sử dụng khóa cũ và thu hồi chứng chỉ liên quan khi phù hợp.
3. Gỡ pin cũ và CA cũ khỏi cấu hình theo quy trình quản lý thay đổi.
4. Kiểm tra không còn dịch vụ hợp lệ nào phụ thuộc vào pin cũ.
5. Lưu hồ sơ thay đổi, thời điểm, người phê duyệt và kết quả xác minh.

Chuyển đổi khẩn cấp do khóa hoặc CA bị xâm phạm có thể không có thời gian chồng lấn an toàn. Khi đó, ưu tiên là chặn việc tiếp tục tin cậy khóa hoặc CA bị ảnh hưởng, phân phối cấu hình thay thế qua kênh độc lập đáng tin cậy và chấp nhận rằng một số client chưa cập nhật có thể bị từ chối cho đến khi được khôi phục.

## 9. Phân phối pin và khôi phục khi cập nhật thất bại

Pin mới phải được đưa tới client qua một kênh mà kẻ tấn công không thể tùy tiện sửa đổi hoặc giả mạo nguồn. Nếu client tải cấu hình pin mới qua chính kết nối đang bị pinning kiểm soát, cần có cơ chế xác thực và bảo vệ cấu hình độc lập hoặc đã được thiết kế để tránh vòng lặp tin cậy.

Các biện pháp quản trị có thể gồm:

- Đóng gói pin mới trong bản cập nhật được xác thực bằng cơ chế phát hành đáng tin cậy.
- Dùng cấu hình được ký và kiểm tra trước khi áp dụng.
- Duy trì kênh quản trị hoặc kênh khôi phục độc lập với kết nối đang bị lỗi.
- Lưu lại phiên bản cấu hình trước đó để hỗ trợ rollback có kiểm soát.
- Giới hạn quyền ai được phê duyệt, phát hành hoặc thay đổi tập pin.
- Ghi nhận lý do cập nhật và kiểm tra tính nhất quán giữa cấu hình mong muốn với cấu hình thực tế.

Rollback cũng cần được kiểm soát. Nếu pin cũ bị loại bỏ vì khóa riêng đã bị lộ hoặc CA bị xâm phạm, không được khôi phục pin cũ chỉ để làm kết nối hoạt động trở lại. Trước khi rollback, phải xác định nguyên nhân sự cố và xác nhận giá trị được khôi phục vẫn đáng tin cậy.

## 10. Khi nào nên dùng pinning?

Pinning có thể hữu ích trong những hệ thống có danh tính dịch vụ và vòng đời khóa được kiểm soát chặt, đặc biệt khi tổ chức muốn giới hạn CA hoặc khóa được phép đại diện cho một dịch vụ nhạy cảm. Tuy nhiên, lợi ích bảo mật phải được cân đối với khả năng cập nhật pin và khôi phục.

| Điều kiện | Nhận định |
|---|---|
| Có quyền kiểm soát vòng đời khóa và chứng chỉ | Thuận lợi để quản lý pin |
| Có kênh cập nhật client đáng tin cậy | Giảm nguy cơ khóa kết nối khi chuyển đổi |
| Có pin dự phòng đã xác minh | Tăng khả năng chuyển đổi có kế hoạch |
| Nhiều client cũ, khó cập nhật | Rủi ro vận hành cao |
| Dịch vụ thường xuyên thay CA hoặc khóa | Cần quy trình pinning và luân chuyển rõ ràng |
| Không có cơ chế khôi phục độc lập | Pinning có thể gây gián đoạn kéo dài |

Không phải hệ thống nào cũng cần pinning. Trong nhiều trường hợp, xác minh chứng chỉ chuẩn với kho tin cậy được quản lý tốt, kiểm tra tên chủ thể, thu hồi và cấu hình giao thức an toàn đã đáp ứng yêu cầu. Chỉ bổ sung pinning khi có mô hình đe dọa cụ thể và tổ chức đủ khả năng quản lý vòng đời của nó.

## 11. Những lỗi thường gặp

- **Ghim một chứng chỉ duy nhất rồi quên gia hạn:** chứng chỉ mới hợp lệ nhưng không khớp pin cũ, khiến client mất kết nối.
- **Không chuẩn bị pin dự phòng:** khi khóa chính phải thay khẩn cấp, client không có giá trị thay thế để chấp nhận.
- **Giữ nguyên khóa quá lâu để tránh cập nhật pin:** giảm chi phí vận hành trước mắt nhưng làm tăng thời gian phơi nhiễm của khóa.
- **Ghim CA quá rộng mà không đánh giá phạm vi:** nhiều chứng chỉ do CA phát hành có thể trở thành ứng viên được chấp nhận.
- **Bỏ qua xác minh chứng chỉ khi pin khớp:** pin không thay thế kiểm tra tên, thời hạn, mục đích, chuỗi và trạng thái.
- **Cập nhật pin qua kênh không đáng tin:** kẻ tấn công có thể thay pin chính bằng pin của họ, làm mất ý nghĩa của pinning.
- **Xóa CA cũ trước khi client cập nhật:** thiết bị chưa chuyển đổi có thể không còn đường dẫn tin cậy.
- **Duy trì CA hoặc khóa bị xâm phạm trong thời gian chồng lấn:** tương thích không được ưu tiên cao hơn việc loại bỏ tin cậy đã mất.
- **Không theo dõi client chưa cập nhật:** hệ thống có thể nghĩ chuyển đổi đã hoàn tất trong khi một nhóm thiết bị vẫn phụ thuộc pin cũ.

## 12. Bài tập tự kiểm tra

1. Một dịch vụ gia hạn chứng chỉ nhưng giữ nguyên khóa công khai. So sánh kết quả với pin chứng chỉ và pin SPKI. Vì sao hai loại pin có thể cho kết quả khác nhau?
2. Một tổ chức ghim khóa công khai của CA trung gian. CA đó bị xâm phạm và phát hành một chứng chỉ sai cho một dịch vụ. Pinning có ngăn chắc chắn chứng chỉ này không? Giải thích theo phạm vi tin cậy.
3. Một client chỉ có pin khóa cũ, còn máy chủ đã chuyển sang khóa mới. Hãy xác định vì sao kết nối thất bại dù chứng chỉ mới có thể hợp lệ theo PKI.
4. Thiết kế tập pin gồm pin hiện tại và pin dự phòng cho một dịch vụ. Nêu cách xác minh nguồn gốc pin dự phòng và thời điểm loại bỏ pin cũ.
5. Một CA mới được triển khai trong khi CA cũ vẫn đang phát hành chứng chỉ cho một số hệ thống. Lập kế hoạch chuyển đổi kho tin cậy, chuỗi chứng nhận và pin CA, có xét đến client chưa được cập nhật.
6. Khóa riêng của dịch vụ bị nghi ngờ đã lộ. Vì sao không nên giữ pin cũ chỉ để duy trì kết nối? Hãy đề xuất các bước ứng phó và khôi phục.
7. Đánh giá một hệ thống có nhiều client khó cập nhật và không có kênh khôi phục độc lập. Có nên bật pinning không? Nêu các điều kiện cần bổ sung trước khi quyết định.

## Kết luận

Ghim chứng chỉ hoặc khóa công khai giúp giới hạn giá trị nào được chấp nhận cho một danh tính dịch vụ. Ghim toàn bộ chứng chỉ ràng buộc cụ thể nhưng dễ vỡ khi gia hạn; ghim khóa công khai linh hoạt hơn khi chứng chỉ thay đổi nhưng vẫn buộc phải cập nhật khi luân chuyển khóa. Pin CA có thể thuận tiện nhưng mở rộng phạm vi tin cậy. Chuyển đổi khóa hoặc CA cần pin dự phòng, kênh cập nhật đáng tin cậy, giai đoạn chuyển tiếp được kiểm soát và kế hoạch loại bỏ tin cậy cũ. Pinning chỉ có ích khi được kết hợp với xác minh chứng chỉ đầy đủ và quản lý vòng đời khóa, CA một cách có kỷ luật.
