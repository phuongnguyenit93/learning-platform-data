# Regulatory notification

Khi xảy ra sự cố an toàn thông tin, tổ chức cần xử lý tác động kỹ thuật và nghiệp vụ, đồng thời xác định có nghĩa vụ thông báo cho cơ quan quản lý, cơ quan nhà nước có thẩm quyền, khách hàng, đối tác hoặc cá nhân bị ảnh hưởng hay không. Một sự cố có thể kích hoạt nhiều nghĩa vụ khác nhau: báo cáo sự cố an ninh mạng, thông báo vi phạm dữ liệu cá nhân, thông báo theo hợp đồng, báo cáo cho cơ quan quản lý chuyên ngành hoặc thông tin cho chủ thể dữ liệu. Mỗi nghĩa vụ có đối tượng nhận, điều kiện kích hoạt, thời hạn, nội dung và người phê duyệt riêng.

Regulatory notification là quy trình quản trị để xác định, quyết định, chuẩn bị, gửi và theo dõi thông báo sự cố theo yêu cầu pháp luật, quy định, giấy phép hoặc chỉ đạo của cơ quan có thẩm quyền. Quy trình phải hoạt động song song với ứng phó sự cố, vì thời hạn thông báo có thể bắt đầu khi tổ chức biết hoặc có căn cứ hợp lý để biết về một sự kiện, trong khi việc điều tra kỹ thuật vẫn đang tiếp diễn.

Mục tiêu của bài học là giúp người học thiết kế quy trình thông báo có thể thực thi, xác định đúng sự kiện cần báo cáo, quản lý thời hạn, phối hợp các bên, cung cấp thông tin chính xác và lưu bằng chứng. Các thời hạn và tiêu chí pháp lý cụ thể phụ thuộc vào lĩnh vực, loại dữ liệu, vai trò của tổ chức, nơi hoạt động và quy định có hiệu lực. Vì vậy, tổ chức cần duy trì ma trận nghĩa vụ được pháp chế hoặc bộ phận tuân thủ xác nhận, thay vì dùng một thời hạn chung cho mọi loại sự cố.

## 1. Regulatory notification là gì?

Regulatory notification là việc tổ chức gửi thông tin về một sự cố hoặc vi phạm đến cơ quan có thẩm quyền theo nghĩa vụ pháp lý hoặc quy định áp dụng. Trong một số trường hợp, tổ chức còn phải thông báo cho cá nhân bị ảnh hưởng, khách hàng, đối tác hoặc bên có trách nhiệm khác. Các thông báo này có thể liên quan đến cùng một sự kiện nhưng không phải lúc nào cũng có cùng tiêu chí hay nội dung.

Ví dụ về các trường hợp có thể phát sinh nghĩa vụ:

- Dữ liệu cá nhân bị truy cập, tiết lộ, thay đổi, mất hoặc xử lý trái phép.
- Sự cố làm gián đoạn dịch vụ thiết yếu hoặc dịch vụ thuộc lĩnh vực được quản lý.
- Tấn công mạng ảnh hưởng đến hệ thống, mạng hoặc hoạt động thuộc phạm vi báo cáo bắt buộc.
- Sự cố liên quan giao dịch, thanh toán, tài sản hoặc thông tin khách hàng trong lĩnh vực tài chính.
- Vi phạm nghĩa vụ bảo mật, thời hạn thông báo hoặc điều kiện báo cáo trong hợp đồng.
- Sự cố ảnh hưởng đến an toàn con người, hoạt động trọng yếu hoặc nghĩa vụ cấp phép.

Không phải mọi cảnh báo bảo mật đều là sự cố phải thông báo cho cơ quan quản lý. Một cảnh báo bị chặn, một lần đăng nhập thất bại hoặc một lỗ hổng chưa bị khai thác có thể cần được ghi nhận và xử lý nội bộ nhưng chưa chắc đáp ứng tiêu chí thông báo. Ngược lại, một sự kiện ban đầu có vẻ nhỏ vẫn có thể tạo nghĩa vụ nếu liên quan loại dữ liệu, đối tượng hoặc hoạt động được quy định cụ thể.

Quy trình thông báo phải dựa trên tiêu chí đã xác định trước, thông tin thực tế và ý kiến của người có thẩm quyền. Không nên quyết định chỉ dựa trên tên sự cố, mức điểm kỹ thuật hoặc cảm nhận rằng tác động “có vẻ thấp”.

## 2. Phân biệt các loại thông báo

Một sự cố có thể dẫn đến nhiều luồng thông báo. Tổ chức cần phân biệt để không bỏ sót người nhận hoặc nhầm lẫn nghĩa vụ.

| Loại thông báo | Người nhận | Mục đích |
|---|---|---|
| Báo cáo cơ quan quản lý hoặc cơ quan nhà nước có thẩm quyền | Cơ quan được luật, quy định, giấy phép hoặc chỉ đạo xác định | Thực hiện nghĩa vụ báo cáo, hỗ trợ giám sát và phối hợp ứng phó |
| Thông báo vi phạm dữ liệu cá nhân | Cơ quan hoặc đầu mối có thẩm quyền về bảo vệ dữ liệu theo quy định áp dụng | Thông tin về sự cố liên quan dữ liệu cá nhân và biện pháp xử lý |
| Thông báo cho chủ thể dữ liệu | Cá nhân có dữ liệu bị ảnh hưởng, khi có nghĩa vụ hoặc quyết định cần thiết | Giúp cá nhân hiểu rủi ro và thực hiện biện pháp tự bảo vệ |
| Thông báo khách hàng hoặc đối tác | Khách hàng, đối tác, đơn vị thuê dịch vụ hoặc bên phụ thuộc | Thực hiện nghĩa vụ hợp đồng và phối hợp giảm tác động |
| Báo cáo nội bộ | Ban điều hành, hội đồng quản trị, chủ sở hữu rủi ro và các chức năng liên quan | Hỗ trợ quyết định, phân bổ nguồn lực và giám sát |
| Thông tin công khai | Công chúng, báo chí hoặc thị trường theo quyết định được phê duyệt | Quản lý thông tin công khai và đáp ứng nghĩa vụ công bố nếu có |

Một thông báo gửi khách hàng không tự động thay thế báo cáo cho cơ quan quản lý. Báo cáo cho cơ quan quản lý cũng không mặc nhiên đáp ứng nghĩa vụ thông tin cho từng cá nhân. Cần xác định riêng người nhận, căn cứ, thời hạn, nội dung và người chịu trách nhiệm cho từng luồng.

### 2.1. Báo cáo sự cố và thông báo vi phạm dữ liệu

Báo cáo sự cố an toàn thông tin có thể tập trung vào hệ thống, dịch vụ, mức gián đoạn, nguyên nhân kỹ thuật, tác động vận hành và biện pháp khắc phục. Thông báo vi phạm dữ liệu cá nhân tập trung vào dữ liệu và cá nhân bị ảnh hưởng, loại dữ liệu, hậu quả có thể xảy ra và biện pháp bảo vệ quyền lợi của họ.

Hai luồng có thể dùng chung một số dữ kiện nhưng cần được đánh giá theo các tiêu chí riêng. Một sự cố hệ thống có thể phải báo cáo dù không có dữ liệu cá nhân bị ảnh hưởng; một vi phạm dữ liệu cá nhân có thể cần thông báo ngay cả khi dịch vụ vẫn hoạt động bình thường.

### 2.2. Nghĩa vụ pháp lý và nghĩa vụ hợp đồng

Nghĩa vụ pháp lý phát sinh từ luật, quy định, giấy phép, quyết định hoặc yêu cầu của cơ quan có thẩm quyền. Nghĩa vụ hợp đồng phát sinh từ thỏa thuận với khách hàng, nhà cung cấp, đối tác hoặc đơn vị thuê dịch vụ. Hai nhóm có thể khác nhau về thời hạn, ngưỡng, người nhận và nội dung.

Hợp đồng có thể yêu cầu thông báo cho khách hàng trong khoảng thời gian ngắn hơn thời hạn báo cáo theo luật. Tổ chức cần theo dõi cả hai, đồng thời xác định bên nào chịu trách nhiệm gửi thông báo khi dữ liệu được xử lý bởi nhà cung cấp.

## 3. Xác định sự kiện có thể kích hoạt nghĩa vụ

Việc phân loại phải bắt đầu từ sự kiện và tác động, sau đó đối chiếu với ma trận nghĩa vụ. Các câu hỏi ban đầu gồm:

1. Điều gì đã xảy ra hoặc có dấu hiệu đã xảy ra?
2. Sự kiện ảnh hưởng đến hệ thống, dữ liệu, dịch vụ, cá nhân hoặc hoạt động nào?
3. Có dữ liệu cá nhân, dữ liệu nhạy cảm, dữ liệu tài chính hoặc dữ liệu thuộc phạm vi điều chỉnh đặc biệt không?
4. Tổ chức đang giữ vai trò gì trong hoạt động: bên quyết định mục đích, bên xử lý thay mặt, nhà cung cấp hay bên nhận dữ liệu?
5. Sự kiện xảy ra ở quốc gia, vùng, lĩnh vực hoặc pháp nhân nào?
6. Có ngưỡng tác động, tiêu chí rủi ro hoặc điều kiện báo cáo cụ thể nào được áp dụng?
7. Hợp đồng hoặc cam kết với khách hàng, đối tác có quy định thời hạn thông báo riêng không?
8. Có chỉ đạo, yêu cầu bảo toàn bằng chứng hoặc yêu cầu báo cáo từ cơ quan có thẩm quyền không?

### 3.1. Sự kiện bảo mật không đồng nghĩa với vi phạm dữ liệu

Một cảnh báo xâm nhập chưa xác minh có thể cần điều tra khẩn cấp nhưng chưa đủ dữ kiện để kết luận dữ liệu đã bị truy cập trái phép. Tổ chức cần ghi nhận trạng thái bằng chứng và phân biệt:

- **Sự kiện đáng ngờ:** Có tín hiệu cần xác minh.
- **Sự cố an toàn thông tin:** Sự kiện đã ảnh hưởng hoặc đe dọa ảnh hưởng đến tính bí mật, toàn vẹn, sẵn sàng hoặc hoạt động.
- **Vi phạm dữ liệu:** Có sự kiện liên quan đến dữ liệu đáp ứng định nghĩa vi phạm theo quy định áp dụng.
- **Sự cố phải thông báo:** Sự kiện đáp ứng tiêu chí hoặc ngưỡng thông báo của một nghĩa vụ cụ thể.

Các thuật ngữ và ngưỡng pháp lý có thể khác nhau giữa các chế độ. Nhóm ứng phó không nên tự áp dụng một định nghĩa pháp lý chung cho mọi trường hợp.

### 3.2. Các chiều đánh giá tác động

Khi sàng lọc, cần xem xét:

- **Tính bí mật:** Dữ liệu có bị xem, sao chép hoặc tiết lộ cho người không được phép không?
- **Tính toàn vẹn:** Dữ liệu, giao dịch, cấu hình hoặc hồ sơ có bị sửa đổi hoặc phá hủy không?
- **Tính sẵn sàng:** Dịch vụ hoặc dữ liệu có bị gián đoạn, khóa hoặc mất khả năng khôi phục không?
- **Quyền và lợi ích cá nhân:** Cá nhân có thể chịu rủi ro gian lận, phân biệt đối xử, mất quyền kiểm soát dữ liệu hoặc hậu quả khác không?
- **Hoạt động và tài chính:** Dịch vụ, giao dịch, khách hàng hoặc nghĩa vụ kinh doanh bị ảnh hưởng ở mức nào?
- **Pháp lý và hợp đồng:** Có nghĩa vụ báo cáo, thông báo, lưu giữ hoặc phối hợp nào được kích hoạt không?
- **Phạm vi:** Số lượng cá nhân, tài khoản, bản ghi, hệ thống, pháp nhân và quốc gia liên quan.

Số lượng bản ghi không phải yếu tố duy nhất. Một số ít bản ghi có thể có tác động rất cao nếu chứa dữ liệu nhạy cảm hoặc liên quan đến cá nhân dễ bị tổn thương.

## 4. Ma trận nghĩa vụ thông báo

Tổ chức cần duy trì một ma trận nghĩa vụ được rà soát định kỳ và khi luật, dịch vụ hoặc phạm vi hoạt động thay đổi. Ma trận phải đủ chi tiết để đội ứng phó có thể sàng lọc nhanh trong lúc sự cố đang diễn ra.

Các trường thông tin nên có:

| Trường | Nội dung cần ghi |
|---|---|
| Mã nghĩa vụ | Mã duy nhất để tham chiếu trong quy trình |
| Nguồn yêu cầu | Luật, quy định, giấy phép, quyết định hoặc điều khoản hợp đồng |
| Phạm vi áp dụng | Pháp nhân, lĩnh vực, loại dịch vụ, loại dữ liệu và địa bàn |
| Sự kiện kích hoạt | Loại vi phạm, mức tác động, ngưỡng hoặc điều kiện phải báo cáo |
| Người nhận | Cơ quan quản lý, cơ quan có thẩm quyền, cá nhân, khách hàng hoặc đối tác |
| Thời hạn | Mốc bắt đầu, thời hạn, cách tính ngày/giờ và quy tắc ngày nghỉ nếu có |
| Nội dung tối thiểu | Trường thông tin bắt buộc trong thông báo |
| Kênh gửi | Cổng điện tử, biểu mẫu, thư chính thức hoặc kênh được chỉ định |
| Người phê duyệt | Chức danh hoặc vai trò có thẩm quyền |
| Đầu mối liên hệ | Bộ phận và thông tin liên hệ chính thức |
| Nghĩa vụ cập nhật | Báo cáo ban đầu, báo cáo bổ sung, báo cáo cuối hoặc cập nhật khi có thay đổi |
| Bằng chứng | Căn cứ, biểu mẫu, biên nhận, thư trao đổi và hồ sơ phê duyệt |
| Chủ sở hữu | Người duy trì ma trận và ngày rà soát tiếp theo |

### 4.1. Xác định đúng phạm vi pháp lý

Một tổ chức có thể hoạt động qua nhiều pháp nhân, lĩnh vực và quốc gia. Nghĩa vụ có thể phụ thuộc vào nơi thành lập, nơi cung cấp dịch vụ, nơi cá nhân cư trú, loại dữ liệu, vai trò xử lý hoặc vị trí của hệ thống. Không nên chỉ dựa trên nơi đặt máy chủ để xác định toàn bộ nghĩa vụ.

Pháp chế hoặc bộ phận tuân thủ cần xác nhận quy định áp dụng và lưu căn cứ. Khi có nhiều chế độ cùng áp dụng, cần lập bản đồ nghĩa vụ theo từng người nhận và chọn kế hoạch đáp ứng tất cả thời hạn liên quan.

### 4.2. Xác định mốc bắt đầu thời hạn

Mốc bắt đầu có thể được quy định theo thời điểm phát hiện, thời điểm nhận biết, thời điểm xác định có vi phạm hoặc một sự kiện khác. Tổ chức không được mặc định rằng thời hạn chỉ bắt đầu khi điều tra hoàn tất hoặc khi ban lãnh đạo ký xác nhận.

Quy trình nội bộ nên ghi lại ít nhất:

- Thời điểm tín hiệu đầu tiên được ghi nhận.
- Thời điểm đội ứng phó nhận được thông tin.
- Thời điểm có căn cứ để nhận biết sự cố hoặc vi phạm.
- Thời điểm phân loại sơ bộ và thời điểm xác nhận.
- Căn cứ chọn mốc tính thời hạn cho từng nghĩa vụ.

Nếu chưa chắc mốc nào áp dụng, cần chuyển ngay cho pháp chế hoặc người phụ trách tuân thủ để xác định. Trong lúc đó, nhóm sự cố tiếp tục bảo toàn bằng chứng và chuẩn bị dữ liệu cần thiết; không nên chờ đến khi mọi bất định được giải quyết mới bắt đầu công việc thông báo.

### 4.3. Quản lý nhiều thời hạn

Một sự cố có thể kích hoạt thời hạn khác nhau theo luật, quy định chuyên ngành và hợp đồng. Tổ chức nên tạo một dòng thời gian cho từng nghĩa vụ, nêu rõ mốc bắt đầu, hạn cuối, người chịu trách nhiệm và trạng thái. Có thể dùng thời hạn nội bộ sớm hơn để tạo khoảng đệm cho phê duyệt và gửi thông báo.

Không nên tự động áp dụng “thời hạn ngắn nhất” mà không hiểu phạm vi và mốc bắt đầu của từng nghĩa vụ. Cần xác định chính xác yêu cầu nào áp dụng cho người nhận nào, và liệu một thông báo có thể đáp ứng nhiều nghĩa vụ hay không.

## 5. Quy trình quyết định thông báo

Quyết định thông báo nên được chuẩn hóa để tránh phụ thuộc vào trí nhớ hoặc kinh nghiệm của một cá nhân. Quy trình gợi ý:

1. **Tiếp nhận và ghi nhận:** Tạo hồ sơ sự cố, ghi thời điểm phát hiện và nguồn thông tin.
2. **Sàng lọc sơ bộ:** Xác định hệ thống, dữ liệu, cá nhân, dịch vụ và phạm vi địa lý có thể bị ảnh hưởng.
3. **Phân loại sự kiện:** Xác định đây là sự kiện đáng ngờ, sự cố an toàn thông tin, vi phạm dữ liệu hay sự cố thuộc lĩnh vực chuyên ngành.
4. **Tra cứu nghĩa vụ:** Đối chiếu ma trận pháp lý, quy định, giấy phép và hợp đồng.
5. **Xác định thời hạn:** Ghi mốc bắt đầu, hạn cuối và người theo dõi cho từng nghĩa vụ.
6. **Đánh giá ngưỡng và tác động:** Phân tích loại dữ liệu, phạm vi, khả năng gây hại và các tiêu chí kích hoạt.
7. **Tham vấn và quyết định:** Pháp chế, quyền riêng tư, tuân thủ, chủ sở hữu rủi ro và lãnh đạo có thẩm quyền đưa ra quyết định theo quy trình.
8. **Chuẩn bị nội dung:** Thu thập thông tin đã xác minh, đánh dấu phần chưa biết và soạn thông báo theo mẫu.
9. **Phê duyệt và gửi:** Kiểm tra người nhận, kênh, thời hạn, nội dung và thẩm quyền trước khi gửi.
10. **Lưu bằng chứng:** Lưu bản đã gửi, biên nhận, thời điểm gửi và trao đổi tiếp theo.
11. **Cập nhật:** Gửi thông tin bổ sung hoặc thông báo tiếp theo khi có dữ liệu mới và khi nghĩa vụ yêu cầu.
12. **Đóng và rút kinh nghiệm:** Xác nhận nghĩa vụ đã hoàn thành, ghi nhận sai lệch và cập nhật quy trình.

~~~mermaid
flowchart TD
    A["Phát hiện sự kiện"] --> B["Ghi nhận thời điểm và mở hồ sơ"]
    B --> C["Sàng lọc hệ thống, dữ liệu, cá nhân và phạm vi"]
    C --> D["Phân loại sự cố / vi phạm"]
    D --> E["Tra cứu ma trận nghĩa vụ"]
    E --> F["Xác định người nhận và thời hạn"]
    F --> G["Đánh giá ngưỡng và tác động"]
    G --> H{"Có nghĩa vụ thông báo?"}
    H -->|Có| I["Soạn nội dung và bằng chứng"]
    H -->|Chưa đủ căn cứ| J["Ghi lý do, tiếp tục điều tra và rà soát lại"]
    H -->|Không| K["Ghi quyết định không thông báo"]
    I --> L["Phê duyệt đúng thẩm quyền"]
    L --> M["Gửi và lưu biên nhận"]
    M --> N["Cập nhật / báo cáo bổ sung"]
    J --> E
    N --> O["Đóng nghĩa vụ và rút kinh nghiệm"]
    K --> O
~~~

Quy trình phải cho phép xử lý song song. Đội kỹ thuật điều tra và ngăn chặn sự cố; pháp chế xác định nghĩa vụ; bộ phận quyền riêng tư đánh giá ảnh hưởng đến cá nhân; truyền thông chuẩn bị thông điệp; người điều phối theo dõi thời hạn. Các luồng này cần chia sẻ dữ kiện đã xác minh nhưng vẫn tuân thủ quy tắc bảo mật và quyền truy cập hồ sơ.

## 6. Nội dung của thông báo ban đầu

Nội dung cụ thể phụ thuộc yêu cầu của người nhận. Một thông báo ban đầu thường cần đủ thông tin để cơ quan hoặc bên nhận hiểu sự kiện, đánh giá mức độ và phối hợp. Có thể chuẩn bị các nhóm nội dung sau:

### 6.1. Thông tin nhận diện

- Tên tổ chức và pháp nhân liên quan.
- Đơn vị hoặc dịch vụ bị ảnh hưởng.
- Đầu mối liên hệ được ủy quyền.
- Mã sự cố và mã tham chiếu nội bộ.
- Ngày, giờ phát hiện và thời điểm ước tính sự kiện xảy ra nếu biết.

### 6.2. Mô tả sự kiện

- Loại sự cố hoặc vi phạm được xác định.
- Hệ thống, quy trình, dịch vụ và địa điểm liên quan.
- Cách sự kiện được phát hiện.
- Tình trạng hiện tại: đang diễn ra, đã cô lập, đã khắc phục một phần hay đã kết thúc.
- Phạm vi đã xác minh và phần đang điều tra.

### 6.3. Dữ liệu và đối tượng bị ảnh hưởng

- Nhóm cá nhân hoặc tổ chức bị ảnh hưởng.
- Loại dữ liệu hoặc tài sản liên quan.
- Số lượng ước tính hoặc khoảng số lượng, nếu có căn cứ.
- Số lượng hồ sơ, tài khoản, giao dịch hoặc dịch vụ bị ảnh hưởng.
- Khu vực địa lý hoặc pháp nhân liên quan.
- Các bên nhận dữ liệu hoặc nhà cung cấp có liên quan.

Không nên nêu con số chính xác khi chưa có căn cứ. Có thể ghi rõ “ước tính ban đầu”, “đang xác minh” hoặc một khoảng số lượng và nêu phương pháp ước lượng.

### 6.4. Hậu quả và rủi ro

- Tác động đã biết đến bí mật, toàn vẹn và sẵn sàng.
- Hậu quả có thể xảy ra đối với cá nhân, khách hàng hoặc hoạt động.
- Nguy cơ gian lận, chiếm đoạt tài khoản, mất quyền kiểm soát dữ liệu hoặc gián đoạn dịch vụ.
- Các yếu tố làm tăng hoặc giảm mức độ ảnh hưởng.

### 6.5. Biện pháp ứng phó

- Hành động ngăn chặn và cô lập đã thực hiện.
- Biện pháp bảo vệ dữ liệu và tài khoản.
- Hoạt động điều tra, khôi phục và giám sát.
- Hỗ trợ hoặc hướng dẫn cho cá nhân bị ảnh hưởng nếu cần.
- Kế hoạch tiếp theo, người chịu trách nhiệm và thời điểm cập nhật dự kiến.

### 6.6. Phần chưa biết và kế hoạch bổ sung

Thông báo ban đầu có thể được gửi khi một số dữ kiện chưa đầy đủ nếu quy định cho phép hoặc yêu cầu báo cáo sớm. Cần phân biệt rõ thông tin đã xác minh với giả định và phần đang điều tra. Nêu những thông tin còn thiếu, lý do chưa thể xác định và thời điểm dự kiến cập nhật. Không nên trì hoãn thông báo chỉ để có một báo cáo hoàn hảo nếu nghĩa vụ yêu cầu thông báo trong thời hạn ngắn hơn.

## 7. Quy trình thông báo theo từng đối tượng

### 7.1. Cơ quan quản lý và cơ quan có thẩm quyền

Trước khi gửi, cần xác minh:

- Đúng cơ quan và đúng thẩm quyền tiếp nhận.
- Đúng pháp nhân hoặc đơn vị có nghĩa vụ báo cáo.
- Đúng biểu mẫu, cổng, địa chỉ hoặc kênh chính thức.
- Đúng thời hạn và mốc tính.
- Người ký hoặc người gửi có thẩm quyền.
- Có yêu cầu mã hóa, chữ ký số, tài liệu đính kèm hoặc xác nhận tiếp nhận không.
- Có nghĩa vụ cập nhật khi có thông tin mới không.

Nếu cơ quan yêu cầu bổ sung, tổ chức cần ghi nhận người yêu cầu, nội dung, thời hạn và người chịu trách nhiệm phản hồi. Trao đổi qua điện thoại cần được ghi lại bằng biên bản hoặc xác nhận theo quy trình.

### 7.2. Chủ thể dữ liệu hoặc cá nhân bị ảnh hưởng

Thông báo cho cá nhân cần dễ hiểu, trực tiếp và phù hợp với khả năng tiếp nhận. Tùy yêu cầu áp dụng, nội dung có thể bao gồm:

- Điều gì đã xảy ra và khi nào được phát hiện.
- Loại dữ liệu có thể bị ảnh hưởng.
- Rủi ro hoặc hậu quả có thể xảy ra đối với cá nhân.
- Những việc tổ chức đã và đang thực hiện.
- Hành động cá nhân có thể cân nhắc để tự bảo vệ.
- Kênh liên hệ để đặt câu hỏi hoặc thực hiện quyền.

Không nên dùng thuật ngữ kỹ thuật khó hiểu, đổ lỗi cho cá nhân hoặc khẳng định “không có rủi ro” khi chưa đủ căn cứ. Nếu thông tin liên hệ của cá nhân cũng bị ảnh hưởng, cần xem xét kênh thông báo thay thế và nguy cơ giả mạo thông báo.

### 7.3. Khách hàng, đối tác và bên thuê dịch vụ

Hợp đồng có thể yêu cầu thông báo cho khách hàng trong thời hạn hoặc định dạng cụ thể. Cần kiểm tra điều khoản về:

- Định nghĩa sự cố hoặc vi phạm cần thông báo.
- Mốc bắt đầu và thời hạn.
- Đầu mối tiếp nhận và phương thức liên hệ.
- Nội dung và tần suất cập nhật.
- Nghĩa vụ phối hợp điều tra và bảo toàn bằng chứng.
- Quyền yêu cầu kiểm tra, báo cáo hoặc hỗ trợ.
- Trách nhiệm thông báo tiếp cho cá nhân hoặc cơ quan có thẩm quyền.

Nếu tổ chức là bên xử lý dữ liệu thay mặt khách hàng, có thể có nghĩa vụ thông báo cho khách hàng để họ thực hiện nghĩa vụ của mình. Cần xác định vai trò và hợp đồng trước khi tự gửi thông báo trực tiếp cho cá nhân hoặc cơ quan, trừ khi pháp luật hoặc tình huống yêu cầu khác.

### 7.4. Thông tin công khai

Thông tin công khai cần được phối hợp giữa pháp chế, truyền thông, lãnh đạo và đội ứng phó. Thông điệp phải nhất quán với thông tin đã gửi cho cơ quan và khách hàng, đồng thời không tiết lộ chi tiết có thể cản trở điều tra hoặc tạo thêm rủi ro.

Không nên công bố nguyên nhân hoặc phạm vi chưa được xác minh. Nếu cần cập nhật, phải nêu rõ phần thông tin mới, phần trước đây cần điều chỉnh và cách tổ chức đang xử lý.

## 8. Quản lý thời hạn và đồng hồ thông báo

Thời hạn là một trong những rủi ro vận hành lớn nhất của quy trình thông báo. Một tổ chức có thể có phân tích kỹ thuật tốt nhưng vẫn vi phạm nghĩa vụ nếu không biết khi nào đồng hồ bắt đầu hoặc không theo dõi được hạn cuối.

### 8.1. Tạo timeline ngay khi tiếp nhận

Hồ sơ sự cố cần có dòng thời gian tối thiểu:

| Mốc | Nội dung cần ghi |
|---|---|
| T0 | Sự kiện hoặc dấu hiệu đầu tiên được hệ thống/người dùng ghi nhận |
| T1 | Nhóm trực hoặc SOC tiếp nhận và xác nhận cảnh báo |
| T2 | Đội ứng phó xác định có sự cố hoặc dấu hiệu vi phạm |
| T3 | Thời điểm có căn cứ nhận biết theo tiêu chí nghĩa vụ áp dụng |
| T4 | Thời điểm pháp chế/tuân thủ xác nhận nghĩa vụ và mốc tính |
| T5 | Hạn nội bộ để hoàn tất bản nháp và phê duyệt |
| T6 | Hạn pháp lý hoặc hợp đồng cần hoàn tất gửi |
| T7 | Thời điểm gửi, biên nhận và yêu cầu cập nhật |

Các mốc này không nhất thiết trùng nhau. Cần ghi cả múi giờ, nguồn thời gian và người xác nhận. Nếu hệ thống log dùng UTC còn nhóm vận hành dùng giờ địa phương, phải quy đổi nhất quán.

### 8.2. Theo dõi hạn và chuyển cấp

Mỗi nghĩa vụ cần có người theo dõi chính và người dự phòng. Hệ thống quản lý sự cố nên tự động nhắc hạn, cảnh báo khi thiếu dữ liệu và chuyển cấp khi gần đến hạn mà chưa có quyết định.

Nếu đang chờ phê duyệt, người điều phối phải báo người có thẩm quyền và ghi nhận nỗ lực liên hệ. Không nên để một yêu cầu nằm trong hộp thư cá nhân mà không có cơ chế dự phòng.

### 8.3. Thông báo theo giai đoạn

Một số chế độ cho phép hoặc yêu cầu gửi thông báo ban đầu rồi bổ sung thông tin khi điều tra tiến triển. Tổ chức cần xác định rõ:

- Thông tin tối thiểu phải có ở lần đầu.
- Trường nào có thể cập nhật sau.
- Thời hạn hoặc điều kiện gửi phần bổ sung.
- Người phê duyệt từng lần gửi.
- Cách tham chiếu đến thông báo trước.
- Cách đính chính khi phát hiện thông tin sai.

Không nên xem thông báo ban đầu là kết thúc nghĩa vụ nếu vẫn còn yêu cầu báo cáo tiếp hoặc cập nhật.

## 9. Chất lượng thông tin và nguyên tắc truyền đạt

Thông báo cần chính xác, nhất quán, kịp thời và có thể kiểm chứng. Trong sự cố đang diễn ra, dữ kiện có thể thay đổi. Tổ chức cần quản lý phiên bản và phân biệt:

- **Đã xác minh:** Có bằng chứng hoặc nguồn đáng tin cậy.
- **Ước tính:** Có phương pháp ước lượng và nêu rõ mức bất định.
- **Đang điều tra:** Chưa đủ căn cứ kết luận.
- **Chưa biết:** Chưa thể xác định ở thời điểm gửi.
- **Đã đính chính:** Thông tin trước đó được cập nhật, có lý do và thời điểm.

### 9.1. Tránh suy diễn

Không nên khẳng định dữ liệu đã bị lấy đi chỉ vì có truy cập trái phép; cần phân biệt khả năng truy cập, bằng chứng truy xuất và bằng chứng sử dụng dữ liệu. Tương tự, việc không tìm thấy bằng chứng bị lấy cắp không đồng nghĩa chứng minh chắc chắn không có dữ liệu bị ảnh hưởng.

### 9.2. Dùng ngôn ngữ rõ ràng

Thông báo nên tránh thuật ngữ nội bộ, từ viết tắt không giải thích và mô tả kỹ thuật không liên quan đến người nhận. Với cá nhân, ưu tiên giải thích dữ liệu nào có thể bị ảnh hưởng và họ cần làm gì. Với cơ quan quản lý, cung cấp thông tin có cấu trúc, nguồn dữ liệu, phương pháp xác định và đầu mối chuyên môn.

### 9.3. Quản lý phiên bản và phê duyệt

Mỗi bản thông báo cần có mã, phiên bản, ngày giờ, người soạn, người rà soát, người phê duyệt, người gửi và trạng thái. Bản cuối cùng phải được lưu nguyên vẹn cùng biên nhận. Các bản nháp và trao đổi cần được quản lý theo chính sách lưu giữ và đặc quyền pháp lý nếu có.

## 10. Phối hợp thông báo với ứng phó sự cố

Thông báo là một phần của quản trị sự cố, không phải một luồng hành chính tách biệt. Đội ứng phó cần cung cấp thông tin đủ sớm; nhóm thông báo cần chuyển các yêu cầu pháp lý thành câu hỏi điều tra cụ thể.

Ví dụ, để xác định số lượng cá nhân bị ảnh hưởng, đội điều tra có thể cần:

- Xác định tập dữ liệu và thời gian bị truy cập.
- Đối chiếu nhật ký, truy vấn, bản xuất và quyền hiệu lực.
- Xác định bản ghi duy nhất thay vì đếm số lần truy cập.
- Phân biệt dữ liệu có thể truy cập với dữ liệu thực tế bị truy xuất.
- Kiểm tra bản sao hoặc dữ liệu ở nhà cung cấp.
- Xác định quốc gia, pháp nhân hoặc nhóm chủ thể liên quan.

### 10.1. Bảo toàn bằng chứng

Việc chuẩn bị thông báo không được làm hỏng bằng chứng. Cần phối hợp để:

- Bảo toàn log, snapshot, email, ticket và cấu hình liên quan.
- Ghi nguồn, thời điểm, người thu thập và cách lưu trữ.
- Giữ bản gốc và tạo bản làm việc riêng khi cần phân tích.
- Kiểm soát quyền truy cập và lịch sử thay đổi.
- Ghi nhận chuỗi bàn giao bằng chứng.
- Bảo đảm việc thu thập tuân thủ quy định về dữ liệu cá nhân và điều tra.

### 10.2. Đặc quyền pháp lý và bảo mật hồ sơ

Một số trao đổi hoặc tài liệu có thể thuộc phạm vi bảo vệ pháp lý tùy luật và bối cảnh. Pháp chế cần hướng dẫn cách phân loại, lưu trữ và chia sẻ. Không tự gắn nhãn đặc quyền cho mọi tài liệu để tạo cảm giác được bảo vệ; cũng không chia sẻ rộng các phân tích pháp lý hoặc dữ liệu cá nhân trong kênh không được kiểm soát.

### 10.3. Tránh làm chậm biện pháp ngăn chặn

Việc xác định nghĩa vụ thông báo không được trì hoãn hành động cần thiết để ngăn chặn sự cố, bảo vệ cá nhân và duy trì dịch vụ. Hai nhóm công việc phải tiến hành song song và phối hợp các quyết định có thể ảnh hưởng đến bằng chứng.

## 11. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Incident commander / người điều phối sự cố | Điều phối ứng phó, duy trì timeline và bảo đảm các luồng công việc được kết nối |
| SOC / đội phát hiện | Ghi nhận tín hiệu, thời điểm, nguồn và dữ kiện ban đầu |
| Đội ứng phó kỹ thuật | Xác định phạm vi, bảo toàn bằng chứng, ngăn chặn, khôi phục và cung cấp dữ kiện |
| Pháp chế | Xác định nghĩa vụ, phạm vi pháp lý, mốc thời hạn, kênh và nội dung bắt buộc |
| Privacy / DPO hoặc đầu mối quyền riêng tư | Đánh giá ảnh hưởng đến cá nhân, dữ liệu và nghĩa vụ bảo vệ dữ liệu |
| Tuân thủ / quản trị rủi ro | Duy trì ma trận nghĩa vụ, theo dõi quyết định và chuyển cấp |
| Chủ sở hữu rủi ro / đơn vị nghiệp vụ | Đánh giá tác động nghiệp vụ, ưu tiên nguồn lực và quyết định trong thẩm quyền |
| Truyền thông / quan hệ khách hàng | Chuẩn bị thông điệp phù hợp và phối hợp kênh liên hệ |
| Ban điều hành / người phê duyệt | Phê duyệt quyết định thuộc thẩm quyền và giám sát rủi ro đáng kể |
| Nhà cung cấp / bên xử lý | Thông báo cho tổ chức theo hợp đồng, cung cấp dữ kiện và phối hợp điều tra |

Một ma trận RACI cần xác định ai thực hiện, ai chịu trách nhiệm cuối cùng, ai được tham vấn và ai được thông tin cho từng loại thông báo. Vai trò phê duyệt phải phù hợp với pháp nhân và nghĩa vụ cụ thể; không mặc định incident commander có quyền ký mọi báo cáo pháp lý.

## 12. Quản lý nhà cung cấp và sự cố chuỗi cung ứng

Sự cố có thể xảy ra tại nhà cung cấp, nhà thầu phụ hoặc nền tảng dùng chung. Tổ chức cần biết ai phải thông báo cho ai, trong thời hạn nào và bằng dữ liệu gì.

Trước khi xảy ra sự cố, hợp đồng và quy trình cần làm rõ:

- Định nghĩa sự cố và vi phạm phải thông báo.
- Mốc bắt đầu và thời hạn thông báo cho tổ chức.
- Đầu mối liên hệ 24/7 hoặc kênh khẩn cấp nếu cần.
- Nghĩa vụ cung cấp dữ kiện, log, phạm vi và cập nhật.
- Quyền phối hợp điều tra và yêu cầu bảo toàn bằng chứng.
- Trách nhiệm của nhà thầu phụ.
- Vai trò của từng bên khi thông báo cho cơ quan hoặc cá nhân.
- Quy tắc truyền thông và sử dụng tên thương hiệu.

Không nên chờ nhà cung cấp hoàn tất điều tra mới bắt đầu đánh giá nghĩa vụ của tổ chức. Khi nhận thông báo ban đầu, tổ chức cần tự mở hồ sơ, ghi thời điểm nhận, xác định dịch vụ và dữ liệu liên quan, đối chiếu thời hạn hợp đồng và pháp lý, rồi yêu cầu cập nhật theo nhu cầu.

Nếu tổ chức là bên xử lý dữ liệu, hợp đồng có thể yêu cầu báo cho khách hàng hoặc bên kiểm soát dữ liệu để họ thực hiện nghĩa vụ. Cần xác định chính xác vai trò pháp lý trong hoạt động xử lý thay vì suy ra từ tên gọi trong hợp đồng.

## 13. Không thông báo: quyết định và bằng chứng

Có trường hợp sau khi đánh giá, tổ chức kết luận chưa phát sinh nghĩa vụ thông báo cho một người nhận cụ thể. Quyết định này cũng cần được ghi nhận, vì sau đó có thể bị xem xét trong kiểm toán hoặc khi có thông tin mới.

Hồ sơ không thông báo nên có:

- Mô tả sự kiện và phạm vi đã xác minh.
- Nghĩa vụ đã được kiểm tra và nguồn căn cứ.
- Tiêu chí kích hoạt hoặc ngưỡng được áp dụng.
- Dữ kiện và giả định hỗ trợ kết luận.
- Lý do kết luận không đạt ngưỡng hoặc không thuộc phạm vi.
- Người tham vấn, người phê duyệt và thời điểm quyết định.
- Điều kiện khiến quyết định phải được xem xét lại.
- Ngày rà soát tiếp theo nếu điều tra vẫn tiếp diễn.

“Không thông báo” không có nghĩa là đóng hồ sơ sự cố. Tổ chức vẫn cần tiếp tục điều tra, khắc phục, theo dõi và đánh giá lại nếu phạm vi, loại dữ liệu hoặc tác động thay đổi. Nếu một nghĩa vụ khác vẫn áp dụng, phải thực hiện riêng nghĩa vụ đó.

## 14. Quản lý yêu cầu bổ sung và cập nhật sau thông báo

Sau khi gửi thông báo, cơ quan quản lý, khách hàng hoặc cá nhân có thể yêu cầu thêm thông tin. Tổ chức cần:

1. Ghi nhận yêu cầu, người gửi, thời điểm và hạn phản hồi.
2. Xác định đầu mối chịu trách nhiệm và các nhóm cung cấp dữ liệu.
3. Xác minh thông tin trước khi phản hồi.
4. Đối chiếu nội dung mới với bản đã gửi để bảo đảm nhất quán.
5. Phê duyệt theo thẩm quyền và gửi qua kênh phù hợp.
6. Lưu câu hỏi, tài liệu, bản trả lời và biên nhận.
7. Cập nhật risk register, hồ sơ sự cố và kế hoạch khắc phục nếu cần.

Nếu phát hiện thông tin trước đó sai, cần đánh giá mức độ quan trọng, người nhận đã nhận bản nào và có cần đính chính chính thức không. Bản đính chính phải nêu rõ phần thay đổi, lý do và ngày hiệu lực; không âm thầm thay thế tài liệu đã gửi.

## 15. Hồ sơ và bằng chứng cần lưu

Một hồ sơ regulatory notification cần cho phép truy vết từ sự kiện đến quyết định và việc gửi thông báo:

- Mã sự cố, timeline, nguồn phát hiện và trạng thái phân loại.
- Mô tả hệ thống, dữ liệu, cá nhân, khách hàng và phạm vi địa lý.
- Ma trận nghĩa vụ đã tra cứu, phiên bản và căn cứ áp dụng.
- Mốc bắt đầu, hạn cuối, người theo dõi và các cảnh báo thời hạn.
- Đánh giá tác động và quyết định có/không thông báo cho từng người nhận.
- Biên bản tham vấn pháp chế, quyền riêng tư, tuân thủ và chủ sở hữu rủi ro.
- Bản nháp, phiên bản cuối, phê duyệt và người gửi.
- Bằng chứng gửi, biên nhận, mã hồ sơ và trao đổi với người nhận.
- Thông báo cho cá nhân, khách hàng, đối tác và bằng chứng thực hiện.
- Yêu cầu bổ sung, phản hồi, đính chính và báo cáo tiếp theo.
- Bằng chứng kỹ thuật, nguồn dữ liệu và chuỗi bàn giao.
- Hành động khắc phục, chủ sở hữu, thời hạn và xác minh hoàn thành.
- Biên bản đóng nghĩa vụ và bài học kinh nghiệm.

Hồ sơ có thể chứa dữ liệu cá nhân, thông tin điều tra và tư vấn pháp lý. Cần giới hạn quyền truy cập theo vai trò, ghi nhật ký, mã hóa khi lưu hoặc truyền phù hợp và áp dụng thời hạn lưu giữ theo nghĩa vụ.

## 16. Chỉ số theo dõi quy trình thông báo

Các chỉ số giúp đánh giá khả năng đáp ứng và phát hiện điểm yếu:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ sự cố được sàng lọc nghĩa vụ đúng hạn | Đo mức độ bao phủ của bước xác định nghĩa vụ |
| Thời gian từ phát hiện đến sàng lọc pháp lý | Đo tốc độ kích hoạt quy trình |
| Tỷ lệ thông báo gửi đúng hạn | Đo khả năng đáp ứng thời hạn |
| Số trường hợp trễ hạn | Phát hiện vi phạm quy trình và nguyên nhân |
| Tỷ lệ hồ sơ có căn cứ quyết định đầy đủ | Đo chất lượng bằng chứng |
| Tỷ lệ thông báo phải đính chính do sai dữ kiện | Đánh giá chất lượng xác minh và rà soát |
| Thời gian phản hồi yêu cầu bổ sung | Đo năng lực phối hợp và cung cấp thông tin |
| Tỷ lệ nhà cung cấp thông báo đúng thời hạn hợp đồng | Đánh giá kiểm soát chuỗi cung ứng |
| Tỷ lệ ma trận nghĩa vụ được rà soát đúng kỳ | Đo độ mới của nguồn quy định |
| Tỷ lệ hành động sau sự cố hoàn tất đúng hạn | Đo khả năng chuyển thông báo thành cải tiến |

Không nên tối ưu chỉ số bằng cách giảm số sự cố được phân loại là có nghĩa vụ thông báo. Cần đánh giá cả chất lượng quyết định, tính chính xác, việc bảo vệ quyền của cá nhân và nguyên nhân dẫn đến chậm trễ.

## 17. Ví dụ thực hành: Truy cập trái phép vào dữ liệu khách hàng

Một doanh nghiệp cung cấp dịch vụ trực tuyến phát hiện tài khoản của một nhân viên hỗ trợ bị sử dụng từ một thiết bị lạ. Điều tra ban đầu cho thấy tài khoản có quyền xem hồ sơ khách hàng và lịch sử giao dịch. Đội ứng phó đã khóa tài khoản và thu hồi phiên, nhưng chưa xác định được toàn bộ dữ liệu nào đã bị xem hoặc tải xuống.

### 17.1. Ghi nhận sự kiện

Nhóm tạo hồ sơ sự cố, ghi thời điểm cảnh báo đầu tiên, thời điểm SOC tiếp nhận, thời điểm khóa tài khoản và các nguồn log liên quan. Nhóm bảo toàn nhật ký xác thực, nhật ký truy cập dữ liệu, lịch sử tải xuống và thông tin thiết bị. Dữ kiện được phân loại thành đã xác minh, ước tính và đang điều tra.

### 17.2. Sàng lọc nghĩa vụ

Nhóm phối hợp với pháp chế và quyền riêng tư để xác định:

- Dữ liệu cá nhân nào nằm trong phạm vi tài khoản có thể truy cập.
- Có bằng chứng dữ liệu đã bị xem, xuất hoặc chia sẻ không.
- Nhóm cá nhân, số lượng bản ghi và khu vực liên quan.
- Vai trò pháp lý của doanh nghiệp trong hoạt động xử lý.
- Nghĩa vụ báo cáo sự cố và nghĩa vụ thông báo vi phạm dữ liệu có áp dụng không.
- Hợp đồng khách hàng hoặc nhà cung cấp có thời hạn riêng không.
- Mốc bắt đầu và hạn cuối của từng nghĩa vụ.

Việc tài khoản có quyền xem dữ liệu không tự động chứng minh mọi dữ liệu đã bị truy xuất. Tuy nhiên, tổ chức cần đánh giá khả năng truy cập và hậu quả theo tiêu chí áp dụng, đồng thời không chờ kết quả điều tra cuối cùng nếu thời hạn thông báo đã bắt đầu.

### 17.3. Chuẩn bị thông báo

Thông báo ban đầu có thể nêu:

- Tài khoản hỗ trợ bị truy cập trái phép và thời điểm phát hiện.
- Nhóm dữ liệu có thể bị ảnh hưởng.
- Phạm vi đang được xác minh và cách ước lượng hiện tại.
- Biện pháp đã thực hiện để khóa tài khoản, thu hồi phiên và tăng giám sát.
- Các bước tiếp theo để xác định phạm vi và giảm tác động.
- Đầu mối liên hệ và thời điểm dự kiến cập nhật.

Nếu có thông tin chưa xác định, cần nêu rõ thay vì đưa ra kết luận tuyệt đối. Nội dung gửi cơ quan, khách hàng và cá nhân có thể khác nhau theo yêu cầu và mục đích của từng thông báo.

### 17.4. Gửi, cập nhật và đóng

Người có thẩm quyền phê duyệt từng thông báo. Nhóm lưu bản cuối, biên nhận, thời điểm gửi và yêu cầu tiếp theo. Khi điều tra xác định số lượng bản ghi hoặc loại dữ liệu khác với ước tính ban đầu, tổ chức đánh giá nghĩa vụ cập nhật hoặc đính chính.

Sau sự cố, tổ chức rà soát quyền truy cập của nhóm hỗ trợ, MFA, giám sát đăng nhập, quyền xuất dữ liệu, thời hạn phiên và quy trình access review. Các hành động có chủ sở hữu, thời hạn và bằng chứng hoàn thành. Hồ sơ thông báo được đóng khi tất cả nghĩa vụ, yêu cầu bổ sung và hành động liên quan đã được xử lý hoặc chuyển sang quy trình theo dõi phù hợp.

## 18. Những sai lầm thường gặp

- **Chờ điều tra hoàn tất mới xem xét thông báo:** Có thể bỏ lỡ mốc thời hạn bắt đầu từ lúc nhận biết.
- **Dùng một thời hạn cho mọi loại sự cố:** Bỏ qua khác biệt giữa luật, lĩnh vực, hợp đồng và người nhận.
- **Chỉ thông báo cho một bên:** Bỏ sót cơ quan quản lý, cá nhân, khách hàng hoặc đối tác có nghĩa vụ riêng.
- **Nhầm sự cố với vi phạm dữ liệu:** Đưa ra kết luận pháp lý khi chưa đánh giá định nghĩa và tiêu chí áp dụng.
- **Không ghi mốc bắt đầu:** Không thể chứng minh cách tính thời hạn.
- **Gửi số liệu chưa được xác minh như sự thật:** Làm giảm độ tin cậy và có thể gây hiểu sai.
- **Đợi đủ mọi dữ kiện:** Trì hoãn thông báo ban đầu khi quy định cho phép hoặc yêu cầu báo cáo theo giai đoạn.
- **Không có người phê duyệt dự phòng:** Quy trình bị tắc khi người có thẩm quyền vắng mặt.
- **Không theo dõi thông báo bổ sung:** Nghĩa vụ chưa hoàn tất nhưng hồ sơ đã bị đóng.
- **Không lưu biên nhận:** Không chứng minh được thông báo đã gửi đúng kênh và thời điểm.
- **Không phối hợp với nhà cung cấp:** Không nhận dữ kiện kịp thời hoặc bỏ sót thời hạn hợp đồng.
- **Không cập nhật ma trận nghĩa vụ:** Dùng quy định hoặc đầu mối đã lỗi thời.
- **Không ghi quyết định không thông báo:** Không có căn cứ giải thích khi bị kiểm tra sau này.

## 19. Tự kiểm tra

Trước khi hoàn tất quy trình regulatory notification, hãy tự hỏi:

1. Sự kiện, phạm vi, dữ liệu và các bên bị ảnh hưởng đã được ghi nhận chưa?
2. Đã phân biệt sự kiện đáng ngờ, sự cố, vi phạm dữ liệu và sự cố phải thông báo chưa?
3. Các nghĩa vụ pháp lý, chuyên ngành và hợp đồng đã được đối chiếu chưa?
4. Người nhận và phạm vi pháp lý đã được xác định đúng chưa?
5. Mốc bắt đầu và hạn cuối của từng nghĩa vụ đã được ghi, có người theo dõi chưa?
6. Quyết định có/không thông báo có căn cứ, người phê duyệt và bằng chứng không?
7. Thông báo phân biệt dữ kiện xác minh, ước tính và phần chưa biết chưa?
8. Nội dung có nêu phạm vi, hậu quả, biện pháp ứng phó và đầu mối liên hệ phù hợp không?
9. Bản gửi, biên nhận, yêu cầu bổ sung và đính chính có được lưu không?
10. Có kế hoạch cập nhật nghĩa vụ, theo dõi hành động và rút kinh nghiệm không?

**Bài tập áp dụng:** Một nhà cung cấp nền tảng CRM thông báo với tổ chức rằng một tài khoản hỗ trợ của nhà cung cấp đã truy cập trái phép vào môi trường chứa dữ liệu khách hàng. Nhà cung cấp chưa xác định số lượng bản ghi bị xem, nhưng đã cô lập tài khoản và đang điều tra. Hãy xây dựng kế hoạch regulatory notification cho tổ chức: xác định các luồng thông báo có thể cần xem xét; liệt kê thông tin cần yêu cầu nhà cung cấp; lập timeline và các mốc cần xác minh; xác định vai trò pháp chế, quyền riêng tư, ứng phó sự cố, chủ sở hữu rủi ro và người phê duyệt; phác thảo nội dung thông báo ban đầu với phần đã biết và chưa biết; nêu bằng chứng cần lưu và điều kiện gửi cập nhật. Không tự đặt thời hạn pháp lý khi chưa xác định quy định áp dụng; hãy chỉ rõ nguồn cần tra cứu và người có thẩm quyền xác nhận.

Regulatory notification là một quyết định quản trị có thời hạn và cần bằng chứng. Khi tổ chức duy trì ma trận nghĩa vụ, ghi nhận mốc thời gian, phối hợp điều tra với pháp chế và phân biệt rõ dữ kiện đã xác minh với phần chưa biết, tổ chức có thể thực hiện thông báo đúng đối tượng, đúng căn cứ và đúng thời điểm, đồng thời bảo vệ quyền lợi của cá nhân và duy trì khả năng giải trình.
