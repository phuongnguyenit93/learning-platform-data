# Chuẩn bị xử lý sự cố, thông báo ảnh hưởng và học hỏi sau sự cố

> **Trọng tâm bài học:** Chuẩn bị cách phối hợp để phát hiện, giảm ảnh hưởng và phục hồi đúng hành trình người dùng, rồi chuyển bài học sau sự cố thành thay đổi có thể nghiệm thu. **Nguyên tắc cốt lõi:** Ra quyết định theo bằng chứng và thẩm quyền đã xác định, tách phục hồi dịch vụ khỏi hoàn tất hỗ trợ, không đánh đổi an toàn dữ liệu để đóng sự cố nhanh.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định sự cố theo ảnh hưởng tới hành trình người dùng thay vì chỉ nhìn lỗi máy chủ.
- Chuẩn bị người chịu trách nhiệm, kênh liên lạc và phương án giảm tác động trước khi ra mắt.
- Cùng nhóm vận hành chọn biện pháp giảm ảnh hưởng có thể kiểm chứng.
- Viết thông báo tách bạch điều đã biết, điều chưa biết và việc người dùng cần làm.
- Phân biệt dịch vụ đã hồi phục với công việc hỗ trợ và học hỏi đã hoàn tất.
- Chuyển phát hiện sau sự cố thành thay đổi có chủ sở hữu, hạn hoàn thành và bằng chứng hiệu quả.

## 1. Bối cảnh và phạm vi

Một sản phẩm có thể vượt qua kiểm thử nhưng vẫn gặp sự cố khi vận hành: đơn hàng không đến được bên xử lý, người dùng nhìn thấy trạng thái sai, dữ liệu cập nhật chậm hoặc một nhóm khách hàng không thể hoàn thành công việc. Chất lượng vì vậy không chỉ là khả năng ngăn lỗi, mà còn là khả năng phát hiện ảnh hưởng, giảm thiệt hại, trao đổi đáng tin cậy và thay đổi hệ thống sau mỗi lần thất bại.

Trong quản lý sản phẩm, xử lý sự cố nối liền những việc thường bị tách rời: lời hứa giá trị với người dùng, ưu tiên kỹ thuật, quyết định ra mắt và số liệu vận hành. Bài học này tập trung vào ứng phó phòng vệ và phục hồi dịch vụ. Mục tiêu không phải tái hiện cách tấn công hay truy tìm một cá nhân để quy trách nhiệm.

## 2. Hiểu đúng sự cố sản phẩm

### 2.1. Lỗi, sự cố và tình huống suýt gây sự cố

**Lỗi** là sai lệch so với hành vi mong đợi. **Sự cố** là tình huống đang hoặc có nguy cơ trực tiếp làm gián đoạn giá trị, độ tin cậy hoặc sự an toàn mà sản phẩm phải cung cấp, cần một cách phối hợp vượt quá hàng đợi sửa lỗi thường ngày. **Tình huống suýt gây sự cố** là sai sót được chặn trước khi tạo ảnh hưởng đáng kể nhưng vẫn cho thấy một lỗ hổng kiểm soát.

Ví dụ, nút phụ lệch vài điểm ảnh thường là lỗi giao diện. Nút xác nhận báo thành công trong khi yêu cầu chưa được tiếp nhận là sự cố vì người dùng có thể quyết định dựa trên thông tin sai. Một công tắc chặn phát hành phát hiện vấn đề trước khi khách hàng sử dụng là tình huống suýt gây sự cố đáng học hỏi.

Không nhất thiết chờ có đủ bằng chứng về nguyên nhân mới kích hoạt ứng phó. Có thể mở một sự cố với phạm vi còn tạm thời, rồi điều chỉnh khi dữ kiện rõ hơn. Đợi chắc nguyên nhân có thể khiến tác động tiếp tục lan rộng.

### 2.2. Đo ảnh hưởng bằng công việc của người dùng

Một hệ thống trả lời nhanh không có nghĩa là sản phẩm đang hoạt động đúng. Hãy hỏi:

1. Người dùng đang muốn hoàn thành việc gì?
2. Họ bị chặn, chậm, nhận kết quả sai hay không biết trạng thái thật?
3. Ai bị ảnh hưởng và ai không bị ảnh hưởng?
4. Hậu quả có tăng theo thời gian không? Có thể đảo ngược không?
5. Người dùng có cách thay thế an toàn không?

Một lỗi chỉ ảnh hưởng ít người vẫn có thể rất nghiêm trọng nếu liên quan đến mất dữ liệu, quyền riêng tư hoặc quyết định khó đảo ngược. Ngược lại, một chỉ số kỹ thuật tăng đột biến nhưng không gây ảnh hưởng ra ngoài có thể được xử lý theo mức thấp hơn sau khi xác minh.

### 2.3. Mức nghiêm trọng khác với thứ tự sửa việc

**Mức nghiêm trọng** mô tả tác động và mức huy động ứng phó hiện tại. **Độ ưu tiên** quyết định thứ tự xử lý công việc trong một bối cảnh cụ thể. Sự cố đã được giảm ảnh hưởng có thể vẫn cần bản sửa gốc ưu tiên cao, nhưng không nhất thiết giữ toàn bộ nhóm trong chế độ khẩn cấp.

Bảng dưới đây là quy ước minh họa để luyện tập, không phải chuẩn áp dụng cho mọi tổ chức:

| Mức | Dấu hiệu theo giá trị sản phẩm | Cách phối hợp gợi ý |
|---|---|---|
| Rất nghiêm trọng | Hành trình cốt lõi không thể hoàn thành trên diện rộng; kết quả sai gây hậu quả khó đảo ngược; nghi vấn ảnh hưởng nhạy cảm cần chuyên gia đánh giá | Chỉ định người điều phối ngay; huy động đúng nhóm chuyên môn; cập nhật có nhịp; đánh giá dừng phần chức năng liên quan |
| Nghiêm trọng | Một phân khúc hoặc một bước quan trọng bị gián đoạn; ảnh hưởng đang tăng; phương án thay thế không đáng tin | Có chủ trì, theo dõi phạm vi và triển khai biện pháp giảm tác động có kiểm soát |
| Hạn chế | Phạm vi nhỏ đã được khoanh vùng, có cách thay thế an toàn, chưa có dấu hiệu hậu quả lan rộng | Có chủ sở hữu, hạn kiểm tra lại và điều kiện nâng mức rõ ràng |

Khi chưa rõ phạm vi, ghi nhận sự không chắc chắn thay vì tự hạ mức. Nâng mức nếu xuất hiện dấu hiệu mới như mất tính toàn vẹn dữ liệu, không thể đối soát kết quả hoặc tác động vượt khỏi nhóm đã khoanh vùng. Quyết định hạ mức phải dựa trên bằng chứng và được người có thẩm quyền xác nhận.

## 3. Chuẩn bị trước khi xảy ra sự cố

### 3.1. Bắt đầu từ hành trình và lời hứa sản phẩm

Với mỗi hành trình trọng yếu, lập một bản đồ ngắn:

| Thành phần | Câu hỏi cần trả lời | Ví dụ với đặt đơn |
|---|---|---|
| Lời hứa với người dùng | Điều gì phải đúng để người dùng tin kết quả? | Có mã đơn nghĩa là đơn được lưu và có thể theo dõi |
| Điểm thất bại | Điều gì khiến người dùng ra quyết định sai? | Hiện thành công nhưng cửa hàng chưa thấy đơn |
| Tín hiệu ảnh hưởng | Đo hành vi hay kết quả nào thay vì chỉ đo hệ thống? | Tỷ lệ đơn hiển thị cho cửa hàng trong thời gian cam kết |
| Nhóm dễ bị bỏ sót | Trung bình toàn hệ thống có che khuất ai không? | Cửa hàng dùng một kênh tích hợp nhất định |
| Cách giảm tác động | Có thể tắt phần lỗi mà giữ phần còn lại không? | Chuyển về luồng đã xác minh tương thích |
| Dữ liệu cần đối soát | Làm sao biết ai cần được hỗ trợ? | Mã đơn, thời điểm, trạng thái tiếp nhận, trạng thái hiển thị |

PM giúp xác định kết quả đúng về mặt người dùng. Nhóm kỹ thuật xác nhận cách đo, giới hạn và tính an toàn của phương án phục hồi. Nhóm hỗ trợ bổ sung những biểu hiện thực tế mà người dùng thường mô tả khác với tên lỗi nội bộ.

### 3.2. Phân vai và quyền quyết định

Một người có thể kiêm nhiều vai trong nhóm nhỏ, nhưng trách nhiệm phải được gọi tên. Khi khối lượng tăng, cần tách vai để người đang khắc phục không đồng thời phải trả lời mọi kênh.

| Vai trò | Trách nhiệm chính | Điều không nên mặc định |
|---|---|---|
| Người điều phối sự cố | Duy trì bức tranh chung; phân công; chốt nhịp cập nhật; gọi thêm người; xác nhận chuyển trạng thái | Không nhất thiết là người trực tiếp sửa lỗi |
| Người phụ trách kỹ thuật | Đánh giá biện pháp giảm tác động; thực thi theo quyền; xác minh hệ thống và dữ liệu | Không tự gánh tất cả việc trao đổi với khách hàng |
| PM hoặc đại diện sản phẩm | Làm rõ ảnh hưởng, nhóm người dùng, đánh đổi và điều kiện phục hồi giá trị | Không tự tuyên bố nguyên nhân kỹ thuật khi chưa được xác minh |
| Người phụ trách truyền thông | Hợp nhất dữ kiện; soạn và cập nhật thông báo; đồng bộ nội dung giữa các kênh | Không đoán thời điểm khắc phục để làm thông báo có vẻ chắc chắn |
| Hỗ trợ khách hàng | Ghi nhận biểu hiện, chuyển hướng dẫn đã duyệt, gom nhu cầu trợ giúp | Không hứa bồi hoàn hay cách xử lý ngoài quyền hạn |
| An toàn thông tin, quyền riêng tư hoặc chuyên gia liên quan | Đánh giá và điều phối các tác động thuộc chuyên môn khi có dấu hiệu phù hợp | Không được thay thế bằng phán đoán của PM |

Chuẩn bị cả người thay thế và cách bàn giao. Nếu một quyết định cần phê duyệt, phải biết ai có quyền đó và dùng kênh nào khi hệ thống liên lạc chính gặp lỗi. Quyền ngắt chức năng, quay lui thay đổi, sửa dữ liệu và công bố thông tin không nên chỉ tồn tại dưới dạng hiểu ngầm.

### 3.3. Hồ sơ ứng phó tối thiểu

Trước đợt ra mắt có rủi ro đáng kể, nên có:

- Danh bạ vai trò trực và người dự phòng, không chỉ tên một người duy nhất.
- Một nơi ghi diễn biến và quyết định, một kênh điều phối chính và kênh thay thế.
- Quy tắc phân mức, nâng mức và gọi chuyên gia.
- Hướng dẫn giảm tác động cho những lỗi đã biết, ghi cả giới hạn sử dụng.
- Tiêu chí dừng phát hành và phục hồi theo hành trình người dùng.
- Mẫu thông báo nội bộ, thông báo người dùng và trả lời hỗ trợ.
- Cách xác định tập người dùng hoặc giao dịch bị ảnh hưởng bằng dữ liệu cần thiết tối thiểu.
- Điều kiện mở lại chức năng, người duyệt và phương án khi mở lại thất bại.

Không coi “có nút quay lui” là đủ. Một phiên bản cũ có thể không đọc được dữ liệu mới, công việc nền có thể vẫn chạy, và thay đổi ở bên phụ thuộc có thể không quay lui cùng lúc. Chỉ dùng phương án đã được người phụ trách xác nhận phù hợp với trạng thái hiện tại.

### 3.4. Diễn tập khả năng phối hợp

Có thể diễn tập bằng một tình huống giả định trong cuộc họp bàn, không gây lỗi trên dịch vụ thật. Người điều phối đưa thêm dữ kiện theo từng vòng: ban đầu có phản ánh lẻ tẻ, sau đó phát hiện một phân khúc bị ảnh hưởng, rồi xuất hiện vấn đề đối soát.

Đánh giá khả năng nhận trách nhiệm, xác định điều chưa biết, lựa chọn biện pháp giảm tác động và phát hành thông báo nhất quán. Không chỉ chấm tốc độ. Một phản ứng nhanh nhưng xóa mất bằng chứng, gây thêm lỗi hoặc đưa hướng dẫn sai không phải kết quả tốt.

## 4. Quy trình ứng phó: giảm ảnh hưởng trước, hiểu sâu sau

Sơ đồ dưới đây là vòng phối hợp, không phải lệnh thao tác kỹ thuật. Các lần xác minh thất bại phải quay lại quyết định giảm tác động; hoạt động hỗ trợ còn mở tiếp tục được theo dõi riêng sau phục hồi.

```mermaid
flowchart TD
    A["Tín hiệu từ hành trình hoặc hỗ trợ"] --> B["Xác minh tác động và phần chưa biết"]
    B --> C["Chỉ định điều phối và phân vai"]
    C --> D["Chọn biện pháp trong thẩm quyền"]
    D --> E["Giảm ảnh hưởng và ghi bằng chứng"]
    E --> F{"Luồng mới, tồn đọng và trạng thái đã đạt?"}
    F -->|Chưa| B
    F -->|Đạt| G["Xác nhận phục hồi dịch vụ"]
    G --> H["Theo dõi hỗ trợ còn lại"]
    G --> I["Tổng kết không đổ lỗi"]
    I --> J["Ưu tiên hành động và kiểm chứng hiệu quả"]
    C --> K["Cập nhật đúng nhịp, chỉ nói điều đã biết"]
    E --> K
    G --> K
```

### Bước 1: Tiếp nhận tín hiệu và xác minh ảnh hưởng

Nguồn phát hiện có thể là cảnh báo vận hành, chỉ số hành trình hoặc phản ánh của khách hàng. Ghi rõ tín hiệu nào đã quan sát được và thời điểm quan sát. Phân biệt thời điểm bắt đầu tác động với thời điểm đội ngũ biết chuyện.

Các câu hỏi đầu tiên:

- Có hành trình quan trọng nào đang thất bại không?
- Phạm vi đã biết là gì? Phần nào chưa đo được?
- Tác động còn tiếp diễn hay đã dừng nhưng còn tồn đọng?
- Cần ngăn người dùng tiếp tục thực hiện thao tác rủi ro nào?
- Có dấu hiệu cần gọi đội an toàn thông tin, quyền riêng tư hoặc chuyên gia khác không?

Không yêu cầu khách hàng gửi mật khẩu, mã xác thực hoặc toàn bộ dữ liệu tài khoản để chứng minh lỗi. Chỉ thu thập thông tin cần thiết qua kênh được phép.

### Bước 2: Kích hoạt phối hợp và tạo bức tranh chung

Chỉ định người điều phối, mức nghiêm trọng tạm thời và nơi ghi diễn biến. Dừng những thay đổi không liên quan trên phần hệ thống bị ảnh hưởng nếu chúng có thể làm nhiễu chẩn đoán hoặc tăng rủi ro.

Một bản cập nhật nội bộ ngắn nên chứa:

```text
Mã sự cố: mã do tổ chức cấp
Trạng thái: đang xác minh / đang giảm ảnh hưởng / đang phục hồi / đã phục hồi
Ảnh hưởng đã xác nhận:
Phạm vi chưa biết:
Người điều phối và người phụ trách kỹ thuật:
Biện pháp đang thực hiện, người sở hữu:
Rủi ro hoặc quyết định cần chốt:
Mốc cập nhật tiếp theo:
```

Trạng thái “đang xác minh” không có nghĩa là chưa làm gì. Có thể vừa xác minh vừa áp dụng một biện pháp phòng vệ phù hợp, miễn là thẩm quyền và rủi ro đã được xem xét.

### Bước 3: Chọn biện pháp giảm tác động

Đừng chờ bản sửa hoàn hảo nếu có cách an toàn hơn để dừng ảnh hưởng. Tùy sự cố, nhóm có thể cân nhắc tắt một phần tính năng, dừng phát hành, chuyển sang luồng đã được xác minh, tạm ngừng thao tác nhạy cảm hoặc đưa sản phẩm vào chế độ hạn chế.

PM cùng người điều phối đánh giá từng lựa chọn theo bốn chiều:

| Chiều đánh giá | Câu hỏi |
|---|---|
| Giá trị bảo vệ | Chặn được tác động nào và còn bỏ sót ai? |
| Khả năng đảo ngược | Có thể rút lại thay đổi mà không gây thêm sai lệch không? |
| Rủi ro thứ cấp | Có gây mất dữ liệu, trùng thao tác hoặc quá tải cho bộ phận khác không? |
| Khả năng xác minh | Dùng tín hiệu nào để biết biện pháp thực sự có tác dụng? |

Ghi quyết định, lý do và điều kiện xem xét lại. Không khẳng định “quay lui luôn an toàn hơn sửa nóng”; lựa chọn phụ thuộc tương thích dữ liệu, đường chạy còn hoạt động và bằng chứng hiện có.

Nếu có nghi vấn sự cố an toàn thông tin, ưu tiên khoanh vùng theo quy trình chuyên môn, bảo vệ quyền truy cập và giữ lại bằng chứng cần thiết. Không thử lại hành vi đáng ngờ trên tài khoản thật, không chia sẻ dữ liệu nhạy cảm vào kênh đông người và không tự xóa dấu vết để làm sạch hệ thống.

### Bước 4: Xác minh phục hồi và xử lý phần tồn đọng

Một biểu đồ trở lại bình thường chưa chứng minh mọi người dùng đã được phục vụ. Cần kiểm tra ba lớp:

1. **Luồng mới:** yêu cầu phát sinh sau biện pháp giảm tác động có hoàn thành đúng không?
2. **Luồng tồn đọng:** yêu cầu cũ có được tiếp nhận, hoàn tất hoặc xử lý ngoại lệ rõ ràng không?
3. **Trạng thái người dùng nhìn thấy:** dữ liệu, thông báo và hướng dẫn có khớp với thực tế không?

Đối soát trước khi chạy lại yêu cầu. Việc xử lý lại phải có biện pháp chống thực hiện trùng và người có quyền xác nhận. PM làm rõ kết quả kinh doanh đúng, không tự sửa hàng loạt dữ liệu sản xuất hoặc yêu cầu khách đặt lại khi chưa biết đơn cũ đang ở đâu.

Tách biệt các mốc:

- **Đã giảm tác động:** chặn hoặc hạn chế được ảnh hưởng tiếp diễn.
- **Đã phục hồi dịch vụ:** các hành trình trong phạm vi đã xác minh hoạt động bình thường và tồn đọng được đối soát theo tiêu chí đã thống nhất.
- **Đã hoàn tất hỗ trợ:** các trường hợp cần liên hệ hoặc xử lý riêng có kết quả và chủ sở hữu rõ ràng.
- **Đã đóng công việc học hỏi:** các hành động sau sự cố đã được xử lý và kiểm chứng, hoặc được người có thẩm quyền chấp nhận phần rủi ro còn lại.

Không cần giữ mọi người trong phòng điều phối cho đến khi toàn bộ việc dài hạn hoàn thành. Nhưng cũng không được dùng trạng thái “đã phục hồi” để làm biến mất các trường hợp còn thiệt hại.

## 5. Thông báo ảnh hưởng mà không làm tăng rủi ro

### 5.1. Chọn người nhận và kênh theo khả năng hành động

| Đối tượng | Điều họ cần biết | Cách tiếp cận |
|---|---|---|
| Người dùng đang thao tác | Điều gì đang xảy ra và nên làm gì ngay | Thông báo tại đúng bước bị ảnh hưởng; không chỉ đăng nơi họ ít xem |
| Người dùng đã bị ảnh hưởng | Kết quả riêng của họ và hỗ trợ tiếp theo | Liên hệ qua kênh phù hợp khi đã xác định đúng người nhận |
| Nhóm hỗ trợ và bán hàng | Phạm vi, câu trả lời thống nhất, đường chuyển trường hợp ngoại lệ | Bản hướng dẫn ngắn có mốc cập nhật |
| Lãnh đạo và các nhóm phụ thuộc | Mức ảnh hưởng, đánh đổi, quyết định cần hỗ trợ | Tóm tắt có dữ kiện, không sao chép toàn bộ hội thoại kỹ thuật |
| Công chúng hoặc khách hàng theo dõi dịch vụ | Trạng thái chung và lần cập nhật tiếp theo | Trang trạng thái hoặc kênh công khai được tổ chức sử dụng |

Một thông báo công khai không thay thế việc hỗ trợ trực tiếp những người đã có kết quả sai. Ngược lại, gửi thông báo hàng loạt cho mọi người có thể tạo lo lắng không cần thiết nếu sự cố chỉ liên quan một nhóm đã xác định.

### 5.2. Cấu trúc một thông báo hữu ích

Một thông báo ban đầu thường cần trả lời sáu câu hỏi:

1. Tính năng hoặc công việc nào bị ảnh hưởng?
2. Phạm vi đã xác nhận là gì, tính đến thời điểm nào?
3. Người dùng có thể nhìn thấy biểu hiện gì?
4. Họ nên làm gì, hoặc không nên làm gì?
5. Đội ngũ đang làm gì ở mức phù hợp để công bố?
6. Khi nào có cập nhật tiếp theo và liên hệ hỗ trợ ở đâu?

Ghi cả ngày và múi giờ nếu người nhận ở nhiều khu vực. Hẹn **lần cập nhật tiếp theo**, không tự biến thành lời hứa **thời điểm khắc phục**. Nếu đã đến hẹn nhưng chưa có kết quả mới, vẫn cập nhật điều chưa biết và việc đang làm.

Ví dụ bản thông báo ban đầu cho tình huống giả định:

> Một số đơn đặt từ 09:00 hôm nay đang chậm hiển thị cho cửa hàng. Nếu bạn đã nhận mã đơn, vui lòng không đặt lại chỉ vì chưa thấy xác nhận từ cửa hàng; hãy liên hệ hỗ trợ bằng mã đơn để được kiểm tra. Chúng tôi đang xác định phạm vi và khôi phục luồng xử lý. Cập nhật tiếp theo trước 09:30, giờ Việt Nam, kể cả khi chưa xử lý xong.

Khi dùng mẫu thực tế, phải thay “hôm nay” bằng ngày cụ thể nếu thông báo có thể được đọc lại hoặc chuyển tiếp. Chỉ hướng dẫn không đặt lại khi nhóm đã xác minh đây là cách an toàn cho loại đơn liên quan.

### 5.3. Tách sự thật khỏi giả thuyết

| Cách viết nên tránh | Vì sao có vấn đề | Cách viết rõ hơn |
|---|---|---|
| “Hệ thống có chút trục trặc” | Không giúp người dùng hiểu công việc bị ảnh hưởng | “Một số đơn chưa hiển thị cho cửa hàng sau khi bạn nhận mã đơn” |
| “Không có dữ liệu nào bị ảnh hưởng” khi chưa đối soát | Biến điều chưa biết thành cam kết | “Chúng tôi đang đối soát các đơn trong khoảng thời gian bị ảnh hưởng” |
| “Sẽ xong ngay” | Không có mốc kiểm chứng; dễ mất niềm tin | “Chúng tôi sẽ cập nhật trước mốc đã nêu, dù chưa phục hồi xong” |
| “Do nhà cung cấp” khi mới có tương quan | Đổ lỗi và công bố giả thuyết như kết luận | “Chúng tôi đang kiểm tra luồng xử lý liên quan” |
| “Mọi thứ đã bình thường” khi còn đơn treo | Đánh đồng luồng mới với toàn bộ trải nghiệm | “Đơn mới đã hoạt động bình thường; chúng tôi đang xử lý các đơn tồn đọng” |

Nếu nghi ngờ liên quan quyền riêng tư hoặc an toàn thông tin, nội dung và nghĩa vụ thông báo cần được chuyên gia có trách nhiệm đánh giá theo bối cảnh áp dụng. PM không tự kết luận có hay không có vi phạm và không đưa ra thời hạn pháp lý chung cho mọi nơi.

### 5.4. Giữ nhất quán nhưng cho phép sửa sai

Chọn một bản trạng thái được cập nhật làm nguồn chung. Các kênh khác dẫn về hoặc dùng cùng phạm vi và mốc thời gian. Hỗ trợ khách hàng vẫn cần quyền nêu trường hợp không khớp với thông báo để nhóm kiểm tra lại phạm vi.

Nếu thông tin đã công bố sai, sửa rõ phần sai và điều hiện được xác nhận. Không âm thầm xóa một lời khẳng định quan trọng khiến người đọc không biết cần thay đổi quyết định nào.

Thông báo kết thúc cần có: điều đã phục hồi, phạm vi thời gian bị ảnh hưởng đã xác minh, cách xử lý trường hợp còn tồn tại và hướng hỗ trợ. Chỉ nói đã loại bỏ vĩnh viễn khả năng tái diễn khi thật sự có bằng chứng tương xứng; thông thường nên nêu biện pháp cụ thể và phần đang tiếp tục cải thiện.

## 6. Ghi nhận dữ kiện và đo hiệu quả ứng phó

### 6.1. Nhật ký tối thiểu có thể kiểm chứng

Trong lúc sự cố diễn ra, ghi những sự kiện và quyết định quan trọng, không ghi lại mọi dòng trao đổi:

| Trường | Nội dung |
|---|---|
| Thời điểm và múi giờ | Khi sự việc xảy ra hoặc được quan sát; phân biệt hai loại nếu khác nhau |
| Quan sát | Điều thực sự thấy, nguồn nào xác nhận |
| Mức chắc chắn | Đã xác nhận, giả thuyết đang kiểm tra hoặc đã bác bỏ |
| Quyết định | Đã chọn gì, ai có thẩm quyền chốt, vì sao |
| Bằng chứng tiếp theo | Tín hiệu và người kiểm tra để xác nhận kết quả |

Liên kết bằng chứng vào nơi có kiểm soát truy cập, không sao chép dữ liệu cá nhân hoặc bí mật vào bản tổng kết rộng rãi. Lưu giữ và xử lý bằng chứng theo chính sách được phép của tổ chức; không tự đặt quy tắc lưu vô thời hạn.

### 6.2. Đo thời gian với mốc định nghĩa rõ ràng

```text
Thời gian phát hiện = thời điểm phát hiện − thời điểm bắt đầu tác động
Thời gian giảm tác động = thời điểm biện pháp giảm tác động có hiệu lực − thời điểm bắt đầu tác động
Thời gian phục hồi = thời điểm đạt tiêu chí phục hồi − thời điểm bắt đầu tác động
Tỷ lệ ảnh hưởng = số đơn vị bị ảnh hưởng / tổng đơn vị đủ điều kiện trong cùng phạm vi
```

Đơn vị có thể là giao dịch, phiên hoặc người dùng, nhưng không được đổi mẫu số giữa chừng. Không suy ra số người duy nhất từ số giao dịch nếu một người có thể tạo nhiều giao dịch.

Nếu thời điểm bắt đầu chưa rõ, ghi khoảng ước lượng và căn cứ, không tạo độ chính xác giả. Với nhiều sự cố, chỉ lấy trung bình khi định nghĩa mốc tương đương; nên nhìn cả phân bố vì một vài sự cố kéo dài có thể bị che khuất. Những chỉ số mang tên viết tắt như MTTR có thể được các nhóm hiểu khác nhau, vì vậy luôn ghi rõ đang đo đến lúc giảm tác động hay đến lúc phục hồi đầy đủ.

### 6.3. Cân bằng chỉ số kỹ thuật với ảnh hưởng còn lại

Bộ đo gọn có thể bao gồm:

- Tỷ lệ hoàn thành đúng của hành trình trong nhóm bị ảnh hưởng.
- Số yêu cầu tồn đọng chưa đối soát và tuổi của chúng.
- Số trường hợp người dùng nhận kết quả sai hoặc trễ lời hứa.
- Tỷ lệ thông báo đạt đúng nhịp đã hẹn.
- Số trường hợp hỗ trợ còn mở và mức ảnh hưởng của từng nhóm.
- Mức tái diễn cùng cơ chế thất bại sau khi hành động cải tiến được triển khai.

Không tối ưu riêng tốc độ đóng sự cố. Nếu đội ngũ đóng sớm để số đẹp, khách hàng có thể vẫn chờ xử lý trong một hàng đợi không còn ai theo dõi.

## 7. Sản phẩm mẫu: đơn đã có mã nhưng cửa hàng chưa thấy

Các dữ kiện dưới đây hoàn toàn giả định để minh họa quyết định quản lý sản phẩm.

Sản phẩm **Giao Đúng** cho phép khách tạo đơn và cửa hàng tiếp nhận đơn. Sau một thay đổi luồng chuyển đơn, một nhóm đơn được lưu và cấp mã nhưng chưa hiển thị trong giao diện cửa hàng.

### 7.1. Diễn biến đã được xác minh sau sự cố

| Mốc, cùng ngày và cùng múi giờ | Dữ kiện |
|---|---|
| 09:00 | Bắt đầu có đơn bị chậm hiển thị sau thay đổi luồng chuyển đơn |
| 09:08 | Nhóm phát hiện tín hiệu từ tỷ lệ hiển thị đơn và phản ánh hỗ trợ |
| 09:12 | Chỉ định người điều phối, xác nhận sự cố, phân công kỹ thuật và truyền thông |
| 09:20 | Tắt luồng mới, xác minh đơn mới đi qua luồng thay thế bình thường |
| 09:30 | Hoàn tất đối soát 90 đơn bị chậm; tất cả đã hiển thị cho cửa hàng; còn các trường hợp cần hỗ trợ riêng |

Trong khoảng từ 09:00 đến trước 09:20, có **1.200 đơn mới đủ điều kiện quan sát**, trong đó **90 đơn bị chậm hiển thị**. Khi đối soát lúc 09:30, có **18 trong 90 đơn đã vượt thời hạn tiếp nhận được hứa với khách**. Không có dữ kiện về số khách hàng duy nhất; không giả định một đơn tương ứng một người.

Kết quả tính toán:

- Tỷ lệ đơn bị chậm hiển thị: `90 / 1.200 = 7,5%`.
- Tỷ lệ vượt thời hạn trong nhóm đơn bị chậm: `18 / 90 = 20%`.
- Tỷ lệ vượt thời hạn trên toàn bộ đơn trong cửa sổ quan sát: `18 / 1.200 = 1,5%`.
- Thời gian phát hiện: `09:08 − 09:00 = 8 phút`.
- Thời gian giảm tác động: `09:20 − 09:00 = 20 phút`.
- Thời gian phục hồi theo tiêu chí đã chọn: `09:30 − 09:00 = 30 phút`.

Đây là thời lượng của **một sự cố**, không phải thời gian phục hồi trung bình của sản phẩm. Tỷ lệ 20% và 1,5% cùng đúng nhưng trả lời hai câu hỏi khác nhau; cần ghi mẫu số khi báo cáo.

### 7.2. Các quyết định PM cần hỗ trợ

**Quyết định một: chưa phát hành tiếp luồng mới.** Lợi ích dự kiến của đợt ra mắt không bù được việc tiếp tục tạo đơn có trạng thái gây hiểu nhầm. Điều kiện xem xét lại là hành trình đã hoạt động đúng trong phạm vi thử lại có kiểm soát, cùng cơ chế giám sát và dừng phù hợp.

**Quyết định hai: không hướng dẫn người dùng đặt lại hàng loạt.** Đơn cũ đã được lưu; thao tác lại có thể tạo nhu cầu đối soát phức tạp hơn. Hỗ trợ dùng mã đơn để kiểm tra trạng thái qua kênh nội bộ được cấp quyền.

**Quyết định ba: tách 18 đơn quá hạn thành một nhóm cần theo dõi.** Hiển thị được đơn không xóa đi tác động của việc trễ hẹn. Mỗi trường hợp cần có người chịu trách nhiệm kiểm tra kết quả và phương án hỗ trợ trong phạm vi đã được duyệt.

**Quyết định bốn: không tuyên bố nguyên nhân gốc từ mối liên hệ với đợt phát hành.** Mốc phát hành và hiệu quả của biện pháp tắt luồng là bằng chứng quan trọng, nhưng nhóm vẫn phải xác định cơ chế thất bại và vì sao các lớp kiểm soát không phát hiện sớm.

### 7.3. Thông báo phục hồi phù hợp với dữ kiện

> Luồng tiếp nhận đơn mới đã hoạt động bình thường từ 09:20. Đến 09:30, chúng tôi đã đối soát và khôi phục hiển thị cho 90 đơn bị chậm trong giai đoạn từ 09:00 đến trước 09:20. Các đơn vượt thời hạn tiếp nhận đang được hỗ trợ riêng. Nếu trạng thái đơn của bạn chưa khớp, vui lòng gửi mã đơn qua kênh hỗ trợ. Chúng tôi xin lỗi vì sự chậm trễ này.

Trước khi gửi thực tế, cần điền ngày, múi giờ và đường dẫn hỗ trợ. Số 90 chỉ được công bố sau khi đã xác minh phạm vi và được phép chia sẻ. Thông báo này không nói “không ai bị thiệt hại”, không khẳng định số người duy nhất và không hứa kết quả hỗ trợ khi chưa được chốt.

### 7.4. Hồ sơ quyết định và tiêu chí nghiệm thu hoàn chỉnh

**Hồ sơ mẫu GD-01**, dùng nội bộ cho đúng sự cố giả định trên. Trong mẫu này, người điều phối có quyền chốt trạng thái ứng phó; người phụ trách kỹ thuật xác nhận biện pháp và kết quả kỹ thuật; PM kiểm tra kết quả hành trình; người phụ trách truyền thông trình duyệt nội dung trước khi phát hành. Số liệu chi tiết chỉ đi ra ngoài sau khi được phép.

| Thời điểm / điều kiện | Quyết định và trạng thái | Bằng chứng bắt buộc / trách nhiệm |
|---|---|---|
| 09:12, đã xác nhận một số đơn chưa hiển thị, chưa chốt số lượng | Kích hoạt điều phối; tạm dừng mở rộng luồng mới; ghi trạng thái đang xác minh phạm vi | Điều phối phân công kỹ thuật, PM, truyền thông và hỗ trợ; chưa đưa số 90 hay 18 vào cập nhật lúc này |
| 09:20, luồng thay thế đã được xác minh cho đơn mới | Ghi đã giảm tác động, chưa ghi đã phục hồi toàn bộ; tiếp tục đối soát đơn cũ | Kỹ thuật xác nhận kết quả luồng mới; vận hành sở hữu tập đơn cần đối soát; truyền thông nói rõ phần tồn đọng |
| 09:30, cả 90 đơn đã hiển thị, luồng mới bình thường và trạng thái hiển thị khớp kết quả đối soát | Điều phối xác nhận phục hồi dịch vụ dựa trên đủ ba lớp bằng chứng, không kết luận đã hoàn tất hỗ trợ | Kỹ thuật và vận hành xác nhận luồng mới, tập đơn cũ; PM và hỗ trợ đối chiếu trạng thái người dùng; hỗ trợ nhận riêng 18 đơn quá hạn |
| Sau phục hồi, trước khi cho phép mở lại luồng mới | Giữ luồng mới tắt cho đến khi đạt điều kiện mở lại được duyệt | Kỹ thuật cung cấp kiểm tra tương thích, tín hiệu giám sát và cách dừng an toàn; PM xác nhận hành trình đúng; người có quyền phát hành phê duyệt |

Các điều kiện chấp nhận dưới đây là quy tắc nghiệm thu mẫu, không phải khẳng định mọi việc đã xảy ra:

1. **Given** đơn mới đi bình thường nhưng còn đơn cũ chưa xác định kết quả, **When** đội ngũ cập nhật trạng thái, **Then** chỉ công bố đã giảm tác động, nêu rõ đang đối soát và giữ chủ sở hữu tồn đọng. Vì vậy một biểu đồ kỹ thuật xanh không đủ để đóng phần phục hồi.
2. **Given** luồng mới bình thường, toàn bộ 90 đơn đã đối soát và trạng thái nhìn thấy khớp thực tế, **When** người điều phối xác nhận phục hồi, **Then** hồ sơ vẫn giữ danh sách hỗ trợ nội bộ cho 18 đơn quá hạn, mỗi trường hợp có người tiếp nhận và mốc kiểm tra tiếp. Phục hồi hiển thị không tự xóa việc trễ lời hứa.
3. **Given** một trường hợp người dùng báo trạng thái không khớp sau thông báo phục hồi, **When** hỗ trợ tiếp nhận, **Then** chuyển kiểm tra có kiểm soát truy cập, đánh giá lại phạm vi và điều chỉnh trạng thái nếu bằng chứng yêu cầu; không tự yêu cầu đặt lại. Một phản ánh mới là đầu vào kiểm chứng, không bị bác bỏ chỉ vì hồ sơ đã ghi phục hồi.

**Nhánh ngoại lệ độc lập để diễn tập:** Nếu đến 09:30 vẫn còn một đơn chưa đối soát được thì đây là nhánh thay thế, không phải dữ kiện bổ sung vào kết quả 90/90 của ví dụ chính. Không công bố “tất cả đơn đã được khôi phục”; giữ trạng thái đang phục hồi, chỉ định vận hành kiểm tra đơn chưa rõ, kỹ thuật đánh giá rủi ro xử lý trùng, truyền thông hẹn lần cập nhật tiếp. Khi chưa đủ dữ kiện, không tự chạy lại đơn hoặc tự sửa dữ liệu sản xuất.

**Vì sao thiết kế hồ sơ như vậy?**

- Tách trạng thái theo bằng chứng ở từng mốc để người soạn thông báo không vô tình dùng kiến thức biết sau sự cố cho thông báo trước đó.
- Tách người xác minh kỹ thuật, trải nghiệm và người chốt trạng thái để không suy từ một tín hiệu đơn lẻ sang kết luận toàn sản phẩm.
- Giữ hỗ trợ và điều kiện mở lại thành công việc riêng để vừa giải phóng điều phối khẩn cấp, vừa không làm mất trách nhiệm với đơn quá hạn hay rủi ro tái diễn.

Kế hoạch sau sự cố dưới đây là **đề xuất mẫu**, chưa phải hành động đã hoàn thành. Gọi D là ngày xảy ra sự cố; các hạn tương đối chỉ dùng cho bài tập, không phải cam kết hay chuẩn chung.

| Hành động | Một chủ sở hữu cuối cùng | Hạn mẫu | Bằng chứng nghiệm thu và kiểm tra hiệu quả |
|---|---|---|---|
| Bổ sung điều kiện dừng phát hành theo tỷ lệ hiển thị đúng | Người phụ trách kỹ thuật | Trước lần mở lại | Trong dữ liệu thử được phép, điều kiện đạt / không đạt dẫn đến đúng quyết định; lưu kết quả duyệt trước phát hành |
| Phân tách cảnh báo theo kênh tích hợp và quy định người nhận | Người phụ trách vận hành | D+2 ngày làm việc | Diễn tập bàn xác nhận cảnh báo đến người trực và người dự phòng; xem lại tín hiệu theo phân khúc sau lần mở có kiểm soát |
| Chuẩn hóa trạng thái đơn và hướng dẫn đối soát cho hỗ trợ | PM | D+3 ngày làm việc | Hỗ trợ phân biệt được đã ghi nhận với đã tiếp nhận; kiểm tra các trường hợp quá hạn có người xử lý và không hướng dẫn thao tác trùng |

Nếu chưa đủ dữ liệu để chứng minh giảm tái diễn, ghi rõ mới có bằng chứng diễn tập và người theo dõi tiếp. Không đánh dấu hiệu quả chỉ vì tài liệu đã được viết hoặc công việc đã được tạo.

## 8. Học hỏi sau sự cố: tìm điều kiện hệ thống, không tìm người để đổ lỗi

### 8.1. Tách buổi học hỏi khỏi phiên xử

Buổi học hỏi nên diễn ra khi diễn biến còn đủ mới để nhớ, nhưng sau khi công việc khẩn cấp đã ổn định. Người tham gia cần biết mục đích là hiểu quyết định trong bối cảnh khi đó và sửa các điều kiện tạo ra thất bại.

“Không đổ lỗi” không có nghĩa là không có trách nhiệm. Cần rõ ai sở hữu một quyết định và ai sẽ làm thay đổi tiếp theo. Điều cần tránh là biến lời giải thích thành “một người bất cẩn” rồi dừng phân tích. Hãy hỏi người đó đã thấy tín hiệu gì, chịu hạn chế gì và hệ thống đã cho phép sai sót lan tới đâu.

### 8.2. Cấu trúc bản tổng kết sau sự cố

Một bản tổng kết tự chứa có thể gồm:

1. **Tóm tắt:** điều gì xảy ra, tác động chính và trạng thái hiện tại.
2. **Phạm vi:** cửa sổ thời gian, nhóm bị ảnh hưởng, mẫu số và phần chưa biết.
3. **Diễn biến:** quan sát, quyết định và kết quả theo thời gian.
4. **Cơ chế thất bại:** điều kiện kích hoạt, yếu tố góp phần và các lớp bảo vệ đã không đủ hiệu quả.
5. **Ứng phó:** việc gì giúp giảm ảnh hưởng, việc gì làm chậm hoặc gây nhiễu.
6. **Truyền thông:** thông báo có đến đúng người, đúng nhịp và hướng dẫn có an toàn không.
7. **Hành động:** chủ sở hữu, hạn, tiêu chí chấp nhận và cách kiểm chứng.
8. **Rủi ro còn lại:** ai chấp nhận, trong điều kiện nào và khi nào xem lại.

Có thể có bản chi tiết nội bộ và bản dành cho khách hàng. Bản công khai phải được rà soát để không lộ dữ liệu cá nhân, bí mật hoặc chi tiết làm tăng rủi ro. Không phải mọi nội dung trong nhật ký nội bộ đều phù hợp để chia sẻ ra ngoài.

### 8.3. Phân tích nhiều lớp thay vì dừng ở tác nhân kích hoạt

Với ví dụ Giao Đúng, các câu hỏi cần kiểm tra có thể là:

- **Kích hoạt:** thay đổi nào khiến đường chuyển đơn khác trước?
- **Cơ chế thất bại:** vì sao đơn có mã nhưng chưa xuất hiện cho bên nhận?
- **Phòng ngừa:** bài kiểm tra hoặc giới hạn triển khai nào đã thiếu?
- **Phát hiện:** vì sao nhóm không nhận biết trước khi có đơn chậm?
- **Giảm tác động:** vì sao cần đến 09:20 mới chặn được ảnh hưởng?
- **Phục hồi:** việc xác định và đối soát 90 đơn có điểm nào dễ bỏ sót?
- **Trải nghiệm:** thông báo thành công có khiến người dùng hiểu quá mức về trạng thái đơn không?

Các câu hỏi này là hướng điều tra, không phải kết luận đã chứng minh về ví dụ. Một sơ đồ nguyên nhân hoặc chuỗi câu hỏi “vì sao” chỉ hữu ích khi mỗi liên kết có bằng chứng; không nên ép mọi sự cố vào một nguyên nhân gốc duy nhất.

### 8.4. Viết hành động có thể nghiệm thu

| Hành động yếu | Hành động tốt hơn | Bằng chứng hoàn thành |
|---|---|---|
| “Cẩn thận hơn khi ra mắt” | Thêm điều kiện dừng cho đợt phát hành khi tỷ lệ đơn chậm hiển thị vượt giới hạn đã được nhóm phê duyệt | Có kiểm tra với dữ liệu giả lập được phép; xác nhận cảnh báo, người nhận và quyết định dừng |
| “Tăng giám sát” | Theo dõi tỷ lệ hiển thị đơn theo kênh tích hợp, có chủ sở hữu phản hồi | Quan sát được phân khúc lỗi trong diễn tập; không chỉ có biểu đồ tổng |
| “Sửa thông báo” | Phân biệt trạng thái “đã ghi nhận đơn” và “cửa hàng đã tiếp nhận”, cùng hướng dẫn cho trạng thái chờ | Kiểm tra nội dung và hành trình trạng thái; người dùng thử hiểu đúng bước tiếp theo |
| “Cải thiện xử lý tồn đọng” | Hoàn thiện công cụ đối soát có kiểm soát truy cập và khả năng phát hiện xử lý trùng | Kết quả đối soát được kiểm tra trên dữ liệu thử phù hợp; người có quyền duyệt trước khi vận hành |

Mỗi hành động cần **một người chịu trách nhiệm cuối cùng**, dù có nhiều người tham gia. Chỉ ghi tên nhóm chung chung sẽ khó xác định ai phải báo tiến độ. Các ngưỡng cảnh báo, giới hạn phát hành và hạn hoàn thành phải phù hợp lời hứa dịch vụ, không lấy nguyên một con số từ ví dụ khác.

## 9. Đưa bài học trở lại lộ trình sản phẩm

Không phải mọi hành động sau sự cố đều cần đứng đầu lộ trình, nhưng các việc thiết yếu để ngăn tác động đang tiếp diễn không nên bị đẩy vào hàng đợi vô thời hạn.

Có thể chia thành ba lớp:

- **Trước khi mở lại hoặc mở rộng:** các điều kiện an toàn tối thiểu, khả năng quan sát và đối soát cần có.
- **Cải thiện ngắn hạn:** giảm khả năng tái diễn, phát hiện sớm hơn, rút ngắn thao tác ứng phó và hỗ trợ.
- **Đầu tư cấu trúc:** thay đổi mô hình trạng thái, phụ thuộc, quy trình ra mắt hoặc năng lực vận hành cần nhiều thời gian.

PM nên giải thích giá trị bằng ảnh hưởng: bảo vệ tỷ lệ hoàn thành đúng, giảm khách phải liên hệ hỗ trợ, giảm thời gian chờ, giữ lời hứa với phân khúc quan trọng. Đừng gọi mọi việc độ tin cậy là “nợ kỹ thuật” rồi tách khỏi kết quả sản phẩm.

Khi ưu tiên, xem xét tác động tiềm tàng, mức phơi nhiễm, khả năng phát hiện, khả năng phục hồi và nỗ lực thực hiện. Nếu dữ kiện xác suất chưa đủ tin cậy, dùng đánh giá định tính có nêu giả định thay vì tạo một con số thiệt hại kỳ vọng rất chính xác nhưng không có cơ sở.

Đặt lịch kiểm tra lại sau khi thay đổi đã được triển khai và có đủ dữ liệu để đánh giá. Đóng một hạng mục vì mã đã được đưa lên không giống đóng vì hiệu quả đã được chứng minh. Nếu chưa thể kiểm chứng trong vận hành, ghi rõ bằng chứng hiện có, phần còn chưa biết và người tiếp tục theo dõi.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đợi xác định xong nguyên nhân mới gọi người điều phối | Nhầm điều tra với giảm ảnh hưởng; tác động tiếp diễn khi chưa có người giữ bức tranh chung | Kích hoạt theo ảnh hưởng đã quan sát, ghi mức tạm thời và phần chưa biết; phân công xác minh song song với đánh giá biện pháp phòng vệ |
| “Cứ quay về bản trước là an toàn” | Bản cũ có thể không tương thích dữ liệu mới hoặc không dừng được tác vụ còn chạy | Yêu cầu kỹ thuật xác nhận điều kiện dùng, rủi ro thứ cấp, quyền thực hiện và tín hiệu thành công; nếu chưa an toàn, chọn hạn chế chức năng trong thẩm quyền thay vì quay lui mù |
| Đóng sự cố ngay khi đơn mới chạy được | Chỉ nhìn luồng mới, bỏ lại đơn treo và trạng thái gây hiểu nhầm | Nghiệm thu ba lớp: đơn mới, đơn tồn đọng và trạng thái người dùng; chuyển riêng các trường hợp cần hỗ trợ cho chủ sở hữu có mốc kiểm tra |
| Thông báo lúc 09:20 rằng có 18 đơn quá hạn dù đến 09:30 mới biết | Dùng kiến thức có sau để viết lại lịch sử; người nhận tưởng phạm vi đã được kiểm chứng | Mỗi bản cập nhật ghi thời điểm chốt dữ kiện, nguồn xác nhận và phần chưa rõ; thông báo số liệu ở lần cập nhật sau khi đã xác minh và được phép |
| Báo “90 khách bị ảnh hưởng” từ 90 đơn, hoặc dùng 20% mà không nêu mẫu số | Nhầm đơn vị giao dịch với người và nhầm tỷ lệ trong nhóm với toàn bộ lưu lượng | Viết “90/1.200 đơn bị chậm, bằng 7,5%”; “18/90 đơn chậm vượt hạn, bằng 20%”; chỉ tính số khách khi có dữ liệu người duy nhất phù hợp và được phép |
| Tổng kết là “người triển khai bất cẩn”, hành động là “rút kinh nghiệm” | Dừng ở cá nhân, không sửa lớp bảo vệ và không có đầu ra kiểm chứng | Viết điều kiện góp phần kèm bằng chứng; thay bằng việc cụ thể có một chủ sở hữu, hạn và tiêu chí như kiểm tra điều kiện dừng trên dữ liệu thử được phép |

## Bài thực hành

Các tình huống là giả định và độc lập, trừ Bài 5 sử dụng nguyên dữ kiện Giao Đúng ở mục 7. Chỉ lập hồ sơ và diễn tập trên giấy; không tác động dịch vụ thật, truy cập dữ liệu khách hàng hay tái hiện hành vi tấn công.

### Bài 1. Phân mức theo công việc người dùng

**Đầu vào:** 10:00, ứng dụng quản lý lịch trả kết quả nhanh, nhưng nút đổi lịch hiện thành công trong khi 12 lịch của một nhóm khách vẫn giữ giờ cũ. Chưa rõ có nhóm khác bị ảnh hưởng; chưa xác minh cách thay thế an toàn. Có nguy cơ khách đến sai giờ. Không có dữ kiện về nguyên nhân.

**Đầu ra:** Viết bản phân loại 5 dòng gồm: vì sao cần chế độ sự cố thay vì chỉ ghi lỗi; mức tạm thời theo bảng minh họa ở mục 2.3; hai điều chưa biết; một điều kiện nâng mức; vai trò cần triệu tập đầu tiên. Giải thích vì sao không thể hạ mức chỉ dựa vào số 12.

### Bài 2. Tính ảnh hưởng mà không đổi đơn vị

**Đầu vào:** Trong cửa sổ 14:00 đến trước 14:30 cùng ngày, có 800 yêu cầu xuất báo cáo đủ điều kiện. Có 40 yêu cầu trễ, trong đó 10 yêu cầu vượt hạn đã hứa. Chưa có dữ liệu người dùng duy nhất. Tác động bắt đầu lúc 14:00, phát hiện 14:06, giảm tác động có hiệu lực 14:18, đạt tiêu chí phục hồi 14:30.

**Đầu ra:** Tính ba tỷ lệ gồm tỷ lệ trễ trong toàn bộ yêu cầu, tỷ lệ quá hạn trong nhóm trễ và tỷ lệ quá hạn trong toàn bộ yêu cầu; tính ba thời lượng phát hiện, giảm tác động, phục hồi. Mỗi kết quả ghi mẫu số hoặc mốc thời gian. Nêu hai kết luận chưa được phép suy ra.

### Bài 3. Cập nhật khi chưa xác minh được phạm vi

**Đầu vào:** Lúc 11:10 ngày D, giờ Việt Nam, một số phiên đồng bộ tài liệu chưa hiện nội dung mới. Đồng bộ phát sinh mới đã hoạt động bình thường, nhưng các phiên cũ đang đối soát, chưa biết số lượng hay có mất dữ liệu không. Nhóm chưa xác nhận an toàn của thao tác xóa rồi tạo lại tài liệu. Kênh trợ giúp là mục “Trợ giúp” trong ứng dụng và đã được xác minh hoạt động. Người phụ trách truyền thông đã được giao soạn cập nhật tiếp trước 11:25 cùng ngày, kể cả chưa có kết quả mới.

**Đầu ra:** Soạn thông báo người dùng tối đa 90 từ. Phải tách luồng mới với tồn đọng, không hứa giờ khắc phục hay khẳng định không mất dữ liệu; chỉ rõ kênh hỗ trợ và lần cập nhật tiếp. Sau thông báo, nêu một câu kiểm tra điều không nên hướng dẫn khi chưa được xác nhận. Trong bài tập có thể dùng ngày D; trước gửi thật phải thay bằng ngày cụ thể.

### Bài 4. Chọn biện pháp khi quay lui không chắc an toàn

**Đầu vào:** Một tính năng nhập dữ liệu đang hiển thị kết quả sai cho phân khúc A. Kỹ thuật xác nhận chưa biết bản cũ có đọc được dữ liệu mới không. Phương án tắt riêng nhập mới cho A đã được xác minh không xóa dữ liệu và có thông báo chế độ hạn chế; người điều phối được quyền duyệt. Còn 25 tác vụ đã nhận chưa đối soát, chưa có bằng chứng xử lý lại sẽ tránh trùng. Các phân khúc khác có tín hiệu bình thường nhưng vẫn cần theo dõi.

**Đầu ra:** Lập bảng quyết định cho ba việc: giảm tác động hiện tại, xử lý 25 tác vụ, điều kiện mở lại. Mỗi hàng có lựa chọn, người chốt / người xác minh, bằng chứng yêu cầu và điều kiện không được tiến hành. Thêm cách phản hồi nếu xuất hiện một trường hợp ở phân khúc B để tránh giữ nguyên phạm vi cũ một cách máy móc.

### Bài 5. Tổng hợp hồ sơ Giao Đúng

Dùng đúng dữ kiện giả định của Giao Đúng ở mục 7. Bạn là PM đang phối hợp với người điều phối sự cố. Tại 09:12, đội ngũ chỉ biết một số đơn chưa hiển thị và chưa chốt được số lượng. Tại 09:20, luồng mới đã được tắt và đơn mới hoạt động bình thường; các đơn cũ chưa đối soát xong. Các số 90 và 18 chỉ được xác minh tại 09:30.

Hãy chuẩn bị:

1. Một bản cập nhật nội bộ tại 09:12, tách dữ kiện với điều chưa biết và chỉ rõ các vai cần có.
2. Một thông báo cho người dùng tại 09:20, không sử dụng dữ kiện chưa được biết ở thời điểm đó.
3. Bộ tiêu chí để xác nhận phục hồi; ghi rõ ai kiểm tra luồng mới, đơn tồn đọng và hướng dẫn hỗ trợ.
4. Ba phép tính về ảnh hưởng sau 09:30, ghi cả mẫu số và điều không thể suy ra.
5. Ba hành động sau sự cố gồm một việc phòng ngừa, một việc phát hiện và một việc giảm tác động; mỗi việc có chủ sở hữu theo vai trò và bằng chứng nghiệm thu.

<details>
<summary>Đáp án gợi ý cho Bài 1–5</summary>

**Bài 1:** Cần kích hoạt ứng phó vì người dùng nhận trạng thái thành công sai và có nguy cơ quyết định theo giờ không đúng. Có thể chọn mức tạm thời “Nghiêm trọng” theo bảng minh họa vì một hành trình quan trọng bị gián đoạn, chưa có cách thay thế; người điều phối xác nhận và điều chỉnh theo hậu quả. Chưa biết phạm vi nhóm khác và cách khôi phục hoặc thay thế nào an toàn. Nâng mức nếu phát hiện kết quả sai trên diện rộng hoặc hậu quả khó đảo ngược. Chỉ định điều phối, huy động kỹ thuật xác minh, PM và hỗ trợ làm rõ tác động; không đợi nguyên nhân. Số 12 không đủ để hạ mức vì mức nghiêm trọng còn phụ thuộc hậu quả, khả năng phục hồi và phần chưa biết.

**Bài 2:** Tỷ lệ trễ là `40/800 = 5%`; quá hạn trong nhóm trễ là `10/40 = 25%`; quá hạn trong toàn bộ yêu cầu là `10/800 = 1,25%`. Thời gian phát hiện `14:06 − 14:00 = 6 phút`; giảm tác động `14:18 − 14:00 = 18 phút`; phục hồi `14:30 − 14:00 = 30 phút`. Không suy ra 40 người dùng duy nhất vì một người có thể gửi nhiều yêu cầu; không gọi 30 phút là MTTR trung bình của sản phẩm vì chỉ có một sự cố. Các tỷ lệ dùng mẫu số khác nhau để trả lời câu hỏi khác nhau, không thay thế cho nhau.

**Bài 3:** Một thông báo phù hợp:

> Cập nhật 11:10 ngày D, giờ Việt Nam: Một số phiên đồng bộ tài liệu chưa hiển thị nội dung mới. Đồng bộ mới đã hoạt động bình thường; chúng tôi đang đối soát các phiên trước đó và xác định phạm vi. Nếu cần kiểm tra, vui lòng dùng mục Trợ giúp trong ứng dụng. Cập nhật tiếp trước 11:25 cùng ngày, kể cả chưa có kết quả mới.

Thông báo không suy từ đồng bộ mới bình thường sang không mất dữ liệu và không hứa phục hồi lúc 11:25. Không hướng dẫn xóa rồi tạo lại tài liệu khi tính an toàn chưa được xác minh; chỉ chuyển hướng dẫn đã được chủ sở hữu kỹ thuật duyệt. Ngày D phải được thay trước khi gửi thật.

**Bài 4:** Bảng quyết định có thể là:

| Việc | Lựa chọn và trách nhiệm | Bằng chứng / điều kiện không tiến hành |
|---|---|---|
| Giảm tác động | Điều phối duyệt tắt riêng nhập mới cho A; kỹ thuật thực hiện theo quyền và xác minh | Theo dõi không còn tác vụ nhập mới sai cho A, giữ thông báo chế độ hạn chế và quan sát nhóm khác; không quay lui khi tương thích dữ liệu còn chưa rõ |
| 25 tác vụ cũ | Vận hành đối soát trong phạm vi được phép, kỹ thuật xác minh tính toàn vẹn; điều phối giữ trạng thái chưa phục hồi | Mỗi tác vụ có kết quả và cách xử lý ngoại lệ; không tự xử lý lại hàng loạt khi chưa chứng minh tránh trùng và chưa được duyệt |
| Mở lại | Kỹ thuật cung cấp bằng chứng, PM xác nhận hành trình và thông báo đúng, người có quyền phát hành duyệt | Chỉ xem xét khi luồng mới, tồn đọng và trạng thái nhìn thấy đạt tiêu chí; có theo dõi và cách dừng an toàn; chưa mở khi còn sai lệch chưa xử lý |

Nếu B có phản ánh mới, ghi quan sát và mức chắc chắn, kiểm tra phạm vi B, báo điều phối đánh giá nâng mức / mở rộng biện pháp và cập nhật truyền thông theo bằng chứng. Không tuyên bố B bình thường chỉ vì dữ kiện cũ nói vậy. Chọn tắt riêng A vì đã có xác minh tính an toàn và quyền duyệt, không vì đây là quy tắc cho mọi sự cố.

**Bài 5:** Năm phần của hồ sơ được đối chiếu như sau.

**Câu 1:** Bản cập nhật không được nêu “90 đơn” ở 09:12. Cần nói phạm vi đang xác minh, nêu người điều phối, kỹ thuật, sản phẩm, truyền thông và hỗ trợ; ghi công việc đang làm cùng mốc cập nhật tiếp theo. Không tự khẳng định mất đơn hoặc không mất đơn khi chưa đối soát.

**Câu 2:** Thông báo có thể nói đơn mới đang hoạt động bình thường và đơn trước đó đang được kiểm tra. Chưa thể nói mọi đơn đã được phục hồi, chưa thể công bố 18 trường hợp quá hạn. Hướng dẫn tránh thao tác trùng phải được nhóm xác nhận an toàn trước khi sử dụng.

**Câu 3:** Luồng mới phải có bằng chứng hoàn thành đúng ở nhóm liên quan; tồn đọng phải được đối soát; trạng thái người dùng và hướng dẫn hỗ trợ phải khớp kết quả. Người điều phối xác nhận đạt tiêu chí dựa trên bằng chứng của từng chủ sở hữu. Việc hỗ trợ 18 đơn quá hạn tiếp tục có người phụ trách dù dịch vụ được xác nhận đã phục hồi.

**Câu 4:** Kết quả đúng là 7,5% đơn bị chậm trên 1.200 đơn; 20% đơn quá hạn trong 90 đơn bị chậm; 1,5% đơn quá hạn trên 1.200 đơn. Không thể suy ra có 90 khách hàng duy nhất hoặc kết luận mọi người dùng ngoài nhóm này hoàn toàn không chịu tác động gián tiếp.

**Câu 5:** Ví dụ hợp lý là điều kiện dừng phát hành do người phụ trách kỹ thuật sở hữu, giám sát theo hành trình do người phụ trách vận hành sở hữu và hướng dẫn đối soát do người phụ trách vận hành phối hợp hỗ trợ sở hữu. Với mỗi việc, phải chỉ rõ kiểm tra được điều gì, trong môi trường hoặc phạm vi được phép nào và ai xác nhận kết quả. “Đã tạo việc trong công cụ quản lý” không phải bằng chứng rủi ro đã giảm.

</details>

## Câu hỏi tự kiểm tra

1. Sau khi đã giảm tác động, vì sao có thể hạ mức huy động khẩn cấp nhưng vẫn ưu tiên cao cho bản sửa gốc?
2. Một nguồn trạng thái chung có nghĩa là mọi người dùng phải nhận cùng một thông báo không? Vì sao?
3. Hẹn lần cập nhật tiếp theo khác gì hứa thời điểm phục hồi? Khi chưa có tiến triển, nên làm gì vào giờ đã hẹn?
4. Khi nghi ngờ ảnh hưởng quyền riêng tư, PM cần làm gì thay vì tự kết luận có hay không có vi phạm?
5. Vì sao không nên so sánh hai chỉ số đều gọi MTTR nếu một nhóm đo đến giảm tác động, nhóm kia đo đến phục hồi đầy đủ?
6. Không đổ lỗi khác gì không có trách nhiệm? Hành động sau sự cố cần gì để không chỉ nằm trên biên bản?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra 1–6</summary>

1. Mức nghiêm trọng và huy động ứng phó dựa trên ảnh hưởng hiện tại; độ ưu tiên bản sửa còn phụ thuộc rủi ro tái diễn và hậu quả. Sau xác minh giảm tác động, có thể thu gọn điều phối theo thẩm quyền nhưng vẫn giữ việc ngăn tái diễn ở ưu tiên cao với người sở hữu rõ ràng.
2. Không. Nguồn chung giúp thống nhất dữ kiện và thời điểm chốt, còn thông báo phải phù hợp khả năng hành động của từng nhóm. Người có đơn quá hạn cần hỗ trợ riêng; công chúng chỉ cần trạng thái chung đã được phép công bố.
3. Mốc cập nhật là cam kết trao đổi, không phải cam kết đã xử lý xong. Đến hẹn vẫn nói rõ tình trạng, phần chưa biết và lần cập nhật sau, vì im lặng khiến người dùng phải tự đoán hoặc liên hệ nhiều lần.
4. Ghi dấu hiệu và phạm vi đã biết, giữ bằng chứng trong nơi được phép, gọi chuyên gia an toàn thông tin / quyền riêng tư theo quy trình và phối hợp nội dung công bố. Kết luận và nghĩa vụ liên quan cần người có trách nhiệm đánh giá, không thể suy từ một chỉ số sản phẩm.
5. Hai nhóm đang đo hai đích khác nhau nên chênh lệch có thể do định nghĩa, không do hiệu quả ứng phó. Cần thống nhất điểm bắt đầu, điểm kết thúc, tập sự cố và đơn vị trước khi tính hay so sánh trung bình; đồng thời xem phân bố để không che khuất các ca dài.
6. Không đổ lỗi là phân tích điều kiện và thông tin dẫn đến quyết định, không quy mọi chuyện cho phẩm chất cá nhân. Trách nhiệm vẫn cần người chốt và một chủ sở hữu cho từng hành động, có hạn, tiêu chí nghiệm thu và cách kiểm chứng hiệu quả; nếu chưa đủ bằng chứng thì ghi phần còn mở thay vì tự đóng.

</details>

## Checklist nghiệm thu và rà soát

### Trước ra mắt

- [ ] Lời hứa cốt lõi và dấu hiệu thất bại được mô tả theo công việc người dùng.
- [ ] Danh bạ ghi người điều phối, người thay thế, kênh liên lạc và quyền quyết định của từng vai.
- [ ] Cách giảm tác động có xác nhận của kỹ thuật về điều kiện dùng và giới hạn tương thích.
- [ ] Có kênh cập nhật, mẫu thông báo và cách xác định người bị ảnh hưởng.
- [ ] Có tiêu chí dừng, phục hồi và mở lại chức năng.

### Trong sự cố

- [ ] Ghi riêng điều đã biết, giả thuyết và phạm vi chưa biết.
- [ ] Phân công người xử lý, truyền thông và ghi nhận quyết định.
- [ ] Biện pháp giảm ảnh hưởng có ghi rủi ro thứ cấp, người duyệt và cách giữ bằng chứng trong nơi được phép.
- [ ] Nhật ký thông báo ghi đối tượng, hướng dẫn đã duyệt và thời điểm cập nhật so với nhịp đã hẹn.
- [ ] Xác minh cả luồng mới, tồn đọng và trạng thái người dùng nhìn thấy.

### Sau phục hồi

- [ ] Người dùng còn chịu ảnh hưởng có hướng hỗ trợ và chủ sở hữu.
- [ ] Bản tổng kết phân biệt tác nhân kích hoạt với điều kiện hệ thống.
- [ ] Hành động có người chịu trách nhiệm, hạn và tiêu chí nghiệm thu.
- [ ] Công việc cần thiết đã được đưa vào ưu tiên sản phẩm, không chỉ lưu trong biên bản.
- [ ] Mỗi hành động có cách kiểm tra hiệu quả; rủi ro còn lại có người chấp nhận và mốc xem lại.

Một quy trình tốt không hứa rằng sản phẩm sẽ không bao giờ gặp sự cố. Nó giúp đội ngũ bảo vệ người dùng khi điều không mong muốn xảy ra, nói đúng điều mình biết và biến lần thất bại thành năng lực vận hành tốt hơn.

## Tài liệu tham khảo

- [Google SRE, Chương 14 — Managing Incidents](https://sre.google/sre-book/managing-incidents/): Tra cứu phân vai, tài liệu trạng thái đang cập nhật và cách bàn giao điều phối. Đây là cơ sở đối chiếu phần chuẩn bị và phối hợp, không phải bộ ngưỡng nghiêm trọng áp dụng sẵn cho mọi sản phẩm.
- [Google SRE, Chương 15 — Postmortem Culture: Learning from Failure](https://sre.google/sre-book/postmortem-culture/): Tra cứu tổng kết không đổ lỗi, rà soát bản tổng kết và theo dõi hành động phòng ngừa sau sự cố.
- [PagerDuty — Incident Response Guide](https://docs.pagerduty.com/ops-guides/incident-response-guide): Tra cứu thực hành trước, trong và sau sự cố, các vai trò, phân mức và hướng đào tạo điều phối. Khi áp dụng, điều chỉnh quyền hạn và cách thông báo theo quy trình tổ chức.
