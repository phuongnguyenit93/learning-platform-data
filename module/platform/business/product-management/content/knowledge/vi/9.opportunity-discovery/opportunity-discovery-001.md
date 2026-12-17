# Thiết lập continuous discovery và nhịp tiếp xúc khách hàng thường xuyên

> **Trọng tâm bài học:** Thiết lập một vòng khám phá có câu hỏi, nguồn tuyển, lịch tiếp xúc và người chịu trách nhiệm đưa bằng chứng vào quyết định sản phẩm. **Nguyên tắc cốt lõi:** Duy trì nhịp học hỏi để giảm sự không chắc chắn, không chạy theo số cuộc phỏng vấn hoặc coi một câu chuyện là kết luận cho toàn bộ khách hàng.

## Mục tiêu học tập

- Chọn một kết quả sản phẩm làm hướng khám phá và chuyển nó thành câu hỏi học hỏi cụ thể.
- Thiết kế nhịp tiếp xúc có người chịu trách nhiệm, tiêu chí tuyển, lịch tổng hợp và phương án khi hủy lịch.
- Phân biệt bằng chứng gốc, diễn giải và hàm ý quyết định trong một bản ghi học hỏi.
- Lập kế hoạch bốn tuần có độ phủ vai trò, trường hợp trái chiều và giới hạn sử dụng dữ liệu.
- Tính chỉ báo duy trì nhịp và kiểm tra khả năng truy vết bằng chứng đến quyết định, không nhầm chúng với tác động sản phẩm.

## Từ một đợt nghiên cứu đến một hệ thống học hỏi

Một nhóm sản phẩm có thể phỏng vấn nhiều khách hàng trước khi lập lộ trình, rồi dành vài tháng tiếp theo chỉ để thiết kế và triển khai. Trong khoảng trống đó, nhóm vẫn đưa ra quyết định hằng ngày: vấn đề nào đáng giải quyết, ai gặp vấn đề, tính năng nên hoạt động ra sao, nên ra mắt cho nhóm nào trước. Nếu không có bằng chứng mới, các quyết định dần dựa vào ký ức của đợt nghiên cứu cũ hoặc tiếng nói có sức ảnh hưởng nhất trong cuộc họp.

**Continuous discovery**, hay khám phá liên tục, là cách duy trì những hoạt động học hỏi nhỏ, đều đặn, gắn với các quyết định sản phẩm đang đến gần. Tiếp xúc khách hàng thường xuyên là một phần cốt lõi của cách làm này. Mục đích không phải hoàn thành chỉ tiêu số cuộc phỏng vấn, mà là liên tục giảm sự không chắc chắn về vấn đề của người dùng và hướng tạo giá trị cho sản phẩm.

Trong phạm vi quản lý sản phẩm, nhịp này giúp nối các công việc vốn dễ bị tách rời: xác định vấn đề, kiểm chứng giả thuyết, chọn cơ hội phù hợp với định vị, ưu tiên, điều chỉnh lộ trình và đánh giá sau ra mắt. Bài học tập trung vào cách thiết lập hệ thống vận hành nhịp đó, thay vì trình bày toàn bộ kỹ thuật phỏng vấn hay thiết kế thử nghiệm.

## 1. Hiểu đúng tính liên tục

### Liên tục là có vòng học hỏi lặp lại

Một vòng khám phá có thể mô tả như sau:

```mermaid
flowchart TD
    A["Kết quả sản phẩm cần cải thiện"] --> B["Điều chưa biết ảnh hưởng đến quyết định gần nhất"]
    B --> C["Chọn khách hàng và cách tìm bằng chứng"]
    C --> D{"Có tiếp xúc phù hợp?"}
    D -->|Có| E["Tiếp xúc, quan sát hoặc kiểm tra giả định"]
    D -->|Không| F["Ghi gián đoạn, đặt lại lịch và rà nguồn tuyển"]
    F --> C
    E --> G["Tổng hợp bằng chứng, diễn giải và giới hạn"]
    G --> H{"Đủ cơ sở cho quyết định đang chờ?"}
    H -->|Chưa| I["Chọn câu hỏi phân biệt các cách giải thích"]
    H -->|Có| J["Ghi quyết định tiếp tục, đổi hướng, dừng hoặc giữ nguyên"]
    I --> C
    J --> K["Cập nhật câu hỏi cho vòng kế tiếp"]
    K --> B
```

Tính liên tục nằm ở khả năng vận hành vòng này khi sản phẩm đang được phát triển và sử dụng. Nhóm không cần thực hiện tất cả các bước mỗi ngày, cũng không cần tổ chức một dự án nghiên cứu lớn cho mọi câu hỏi.

Một nhịp khởi đầu hữu ích cho nhiều nhóm là có ít nhất một lần tiếp xúc trực tiếp có mục đích với người dùng mỗi tuần. Đây là thiết kế vận hành để thử, không phải định mức áp dụng cho mọi sản phẩm. Sản phẩm phục vụ chuyên gia khó tiếp cận có thể cần chu kỳ khác; nhóm có rủi ro cao có thể cần thêm nghiên cứu chuyên sâu trước một quyết định quan trọng. Điều cần giữ là lịch học hỏi có chủ đích, không để nhiều quyết định lớn diễn ra trong khoảng trống bằng chứng.

### Phân biệt các hoạt động gần nhau

| Hoạt động | Giá trị chính | Điều còn thiếu nếu chỉ làm hoạt động này |
|---|---|---|
| Nhận yêu cầu từ khách hàng | Biết họ đang đề nghị điều gì | Chưa biết bối cảnh, nguyên nhân và mức độ phổ biến của nhu cầu |
| Xem bảng số liệu | Biết hành vi được ghi nhận đang thay đổi ra sao | Thường chưa giải thích đầy đủ vì sao thay đổi |
| Hỗ trợ một sự cố | Giải quyết khó khăn tức thời | Chưa chắc đã hiểu vấn đề rộng hơn ngoài trường hợp đó |
| Phỏng vấn một đợt trước dự án | Hiểu một chủ đề tại một thời điểm | Có thể không bắt kịp các câu hỏi phát sinh khi triển khai |
| Khám phá liên tục | Duy trì bằng chứng phục vụ quyết định qua thời gian | Vẫn cần chọn đúng phương pháp và nghiên cứu sâu khi câu hỏi đòi hỏi |

Một cuộc hỗ trợ có thể gợi ra cơ hội, nhưng không tự động trở thành nghiên cứu chỉ vì nhóm nghe được lời phàn nàn. Nếu muốn dùng cuộc gặp cho mục đích nghiên cứu, cần làm rõ mục đích, quyền tham gia và cách dùng thông tin với khách hàng. Tương tự, cuộc trình diễn bán hàng thường hướng đến thuyết phục, nên không thay thế hoàn toàn một cuộc trao đổi nhằm hiểu trải nghiệm thực tế.

Khám phá và triển khai có thể diễn ra song song. Khi một phần giải pháp đang được xây dựng, nhóm vẫn học về rủi ro của phần sắp làm hoặc phản ứng với phần đã ra mắt. Không cần dựng hai bộ máy tách biệt rồi bàn giao tài liệu từ bên nghiên cứu sang bên thực thi.

## 2. Bắt đầu bằng một hướng khám phá đủ hẹp

### Chọn kết quả trước khi lấp đầy lịch phỏng vấn

“Mỗi tuần nói chuyện với khách hàng” chưa đủ để thiết lập khám phá liên tục. Nếu mỗi cuộc gặp nói về một chủ đề không liên quan, nhóm sẽ tích lũy nhiều câu chuyện nhưng khó quyết định.

Hướng khám phá nên trả lời được bốn câu hỏi:

1. Nhóm người dùng nào đang được ưu tiên và họ muốn hoàn thành công việc gì?
2. Kết quả nào cần thay đổi, có liên hệ như thế nào với giá trị sản phẩm và mục tiêu kinh doanh?
3. Quyết định nào nhóm sẽ phải đưa ra trong thời gian gần?
4. Điều chưa biết nào có thể làm quyết định đó sai?

**Ví dụ giả định xuyên suốt:** một sản phẩm quản lý đơn hàng phục vụ doanh nghiệp nhỏ muốn giảm tỷ lệ đơn phải sửa sau khi đã bàn giao cho kho. Người mua phần mềm là chủ doanh nghiệp, nhưng người tạo đơn là nhân viên bán hàng và người xử lý sau bàn giao là nhân viên kho. Ba vai trò này có thể có nhu cầu khác nhau.

Nhóm đề xuất hướng khám phá trong bốn tuần:

> Tìm hiểu vì sao nhân viên bán hàng tại các doanh nghiệp mới sử dụng sản phẩm phải sửa đơn sau bàn giao, nhằm chọn cơ hội giúp họ chuyển thông tin chính xác hơn sang kho.

Hướng này không mặc định giải pháp là thêm một màn hình xác nhận. Nó vẫn mở cho những nguyên nhân như thông tin khách hàng đến muộn, cách hiểu trạng thái khác nhau hoặc thiếu quyền sửa ở thời điểm cần thiết.

### Tách kết quả, câu hỏi và giải pháp

| Thành phần | Ví dụ trong tình huống giả định |
|---|---|
| Kết quả cần cải thiện | Giảm đơn phải sửa sau bàn giao cho kho |
| Câu hỏi khám phá | Trong lần sửa gần nhất, thông tin nào thay đổi và ai phát hiện? |
| Giả định cần kiểm tra | Người tạo đơn có đủ thông tin trước thời điểm bàn giao |
| Giải pháp đang cân nhắc | Thêm bước rà soát thông tin trước bàn giao |
| Quyết định gần nhất | Có nên dành công sức thử giải pháp rà soát hay tìm một cơ hội khác? |

Nếu nhóm bắt đầu bằng câu hỏi “Anh/chị có muốn thêm màn hình xác nhận không?”, họ dễ thu được ý kiến về giải pháp đã chọn hơn là hiểu vấn đề. Trong giai đoạn đầu, nên tìm một tình huống đã xảy ra gần đây, lần theo các bước, thông tin và cách xử lý thực tế.

Câu hỏi khám phá cũng cần vừa sức. “Khách hàng muốn gì?” quá rộng cho một tuần. “Lần gần nhất đơn bị sửa sau bàn giao diễn ra thế nào?” cụ thể hơn và có thể tạo đầu vào cho quyết định hiện tại.

## 3. Thiết kế trách nhiệm và nguồn khách hàng

### Giữ việc học hỏi gần nhóm ra quyết định

Một cấu hình thường hữu ích là nhóm nòng cốt có đại diện quản lý sản phẩm, thiết kế và kỹ thuật. Nhóm này cùng chọn câu hỏi và xem bằng chứng, để góc nhìn giá trị, trải nghiệm và khả năng thực hiện gặp nhau sớm. Không nhất thiết cả ba người phải tham dự mọi cuộc gặp; cũng không nên giao toàn bộ việc tiếp xúc cho một người rồi coi bản tóm tắt của họ là toàn bộ thực tế.

Với nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò. Với tổ chức có chuyên gia nghiên cứu, nên phối hợp về phương pháp, tuyển người và các chủ đề nhạy cảm. Mục tiêu là phân định trách nhiệm rõ, không thêm một sơ đồ tổ chức cứng nhắc.

| Trách nhiệm | Cách phân công thực dụng |
|---|---|
| Giữ hướng khám phá | Một người chịu trách nhiệm nối câu hỏi tuần với kết quả sản phẩm |
| Duy trì nguồn tuyển | Một đầu mối theo dõi lời mời, xác nhận, hủy lịch và độ phủ nhóm khách hàng |
| Dẫn cuộc trao đổi | Một người chuẩn bị câu hỏi mở và giữ cuộc gặp đúng mục đích |
| Ghi nhận bằng chứng | Một người ghi lại tình huống, quan sát và điểm cần hỏi thêm |
| Tổng hợp và ra quyết định | Các vai trò nòng cốt cùng tham gia, có người chịu trách nhiệm quyết định |

Người dẫn và người ghi chép nên thống nhất trước cách phối hợp. Có quá nhiều người quan sát có thể khiến khách hàng khó chia sẻ. Chỉ mời những người cần thiết và giới thiệu rõ vai trò của họ.

### Tạo dòng tuyển người thay vì tuyển lại từ đầu mỗi tuần

Nhịp hằng tuần thường đứt không phải vì nhóm thiếu câu hỏi, mà vì đến sát lịch mới đi tìm người. Cần một quy trình tuyển nhẹ, có sự đồng ý phù hợp của người tham gia và không gửi lời mời tràn lan.

Các nguồn có thể gồm:

- Người dùng đồng ý được liên hệ nghiên cứu trong sản phẩm hoặc qua các kênh hiện có.
- Khách hàng mới trải qua công việc liên quan đến câu hỏi đang tìm hiểu.
- Người đã ngừng dùng hoặc không hoàn thành một bước quan trọng, nếu có cách liên hệ phù hợp.
- Khách hàng do đội hỗ trợ, chăm sóc hoặc bán hàng giới thiệu, sau khi kiểm tra tiêu chí tuyển.
- Người chưa sử dụng sản phẩm nhưng có công việc phù hợp, khi câu hỏi liên quan đến nhu cầu ngoài tệp hiện tại.

Không phải nguồn nào cũng thích hợp cho mọi câu hỏi. Nếu chỉ tuyển từ đội bán hàng, mẫu có thể nghiêng về khách hàng lớn hoặc người dễ hợp tác. Nếu chỉ gặp khách hàng sử dụng tích cực, nhóm dễ bỏ sót người đã thất bại và rời đi.

Trong tình huống đơn hàng, tiêu chí tuyển ban đầu có thể là: trực tiếp tạo đơn, đã dùng sản phẩm trong ba tháng đầu, và trong hai tuần gần đây có ít nhất một lần bàn giao cho kho. Sau các cuộc gặp đầu, nhóm chủ động tìm thêm người có đơn bị sửa và người không gặp lỗi để đối chiếu. Đây là chọn mẫu có chủ đích để học, không phải mẫu đại diện đủ để suy ra tỷ lệ cho toàn bộ khách hàng.

### Duy trì bảng tuyển tối giản

Chỉ lưu thông tin phục vụ việc tổ chức và theo dõi độ phủ. Ví dụ:

| Mã người tham gia | Vai trò liên quan | Trải nghiệm gần đây | Nguồn tuyển | Trạng thái | Lần liên hệ gần nhất |
|---|---|---|---|---|---|
| KH-A | Tạo đơn | Có đơn phải sửa | Đăng ký tham gia | Đã xác nhận | Tuần hiện tại |
| KH-B | Tạo đơn | Không có đơn phải sửa | Chăm sóc khách hàng | Chờ phản hồi | Tuần hiện tại |
| KH-C | Nhận đơn ở kho | Nhận nhiều đơn sửa | Đăng ký tham gia | Có thể hẹn tuần sau | Tuần trước |

Mã người tham gia giúp hạn chế việc đưa thông tin nhận diện vào các ghi chép chia sẻ rộng. Thông tin liên hệ cần được lưu ở nơi có quyền truy cập phù hợp. Không thu thêm dữ liệu cá nhân chỉ vì có thể sẽ hữu ích sau này.

Nếu có khoản cảm ơn, cần nói rõ điều kiện từ đầu và không gắn khoản đó với việc đưa ra phản hồi tích cực hay chấp nhận mua hàng. Khách hàng cũng không nên bị gây áp lực tham gia vì đang cần được hỗ trợ một sự cố.

## 4. Đặt lịch vận hành có khả năng tồn tại qua các tuần bận

Nhịp khám phá cần thời gian cho cả chuẩn bị, tiếp xúc và xử lý bằng chứng. Đặt một cuộc gặp trên lịch mà không dành thời gian tổng hợp sẽ tạo thêm nợ ghi chép.

### Một nhịp mẫu cho nhóm đang khởi động

Lịch dưới đây là ví dụ, không phải quy chuẩn bắt buộc:

| Thời điểm | Hoạt động | Đầu ra tối thiểu |
|---|---|---|
| Đầu tuần, 20 phút | Chọn quyết định gần nhất và điều chưa biết quan trọng nhất | Một câu hỏi học hỏi chính, tiêu chí người cần gặp |
| Đầu tuần | Kiểm tra danh sách tuyển, xác nhận lịch | Một cuộc gặp đã xác nhận và nguồn dự phòng phù hợp |
| Giữa tuần, 30–45 phút | Trao đổi hoặc quan sát một trải nghiệm cụ thể | Ghi chép có bối cảnh và nguồn bằng chứng |
| Ngay sau cuộc gặp, 15–20 phút | Đối chiếu điều vừa nghe giữa các thành viên | Quan sát chính, điểm còn mơ hồ, câu hỏi kế tiếp |
| Cuối tuần, 30 phút | Xem bằng chứng cùng số liệu và quyết định | Một quyết định hoặc một lý do rõ vì sao chưa quyết định |

Có thể điều chỉnh thời lượng theo khách hàng và câu hỏi. Nếu cần xem một quy trình dài hoặc một bối cảnh có rủi ro cao, một cuộc gặp ngắn có thể không đủ. Không nên ép vấn đề phức tạp vào khung thời gian chỉ để giữ lịch đẹp.

### Cách xử lý khi lịch bị hủy

Thiết kế phương án dự phòng trước khi sự cố xảy ra:

1. Xác nhận lại lịch theo kênh đã thống nhất và cho người tham gia cách đổi lịch dễ dàng.
2. Giữ danh sách người có thể hẹn tiếp theo, tránh mời nhiều người cùng một giờ rồi hủy người dư.
3. Khi bị hủy, thử đặt lịch khác hoặc hỏi người phù hợp trong nguồn tuyển đã được phép liên hệ.
4. Nếu tuần đó không có tiếp xúc trực tiếp, ghi nhận đúng việc bị gián đoạn. Có thể dùng thời gian để xem lại bằng chứng hoặc chuẩn bị tuyển, nhưng không tính đó là một cuộc tiếp xúc mới.
5. Nếu hủy lịch lặp lại, xem lại độ phù hợp của khung giờ, gánh nặng tham gia và nguồn tuyển, thay vì chỉ yêu cầu nhóm cố gắng hơn.

Nhịp khám phá cũng có thể cần tạm giảm trong giai đoạn xử lý sự cố nghiêm trọng. Nhóm nên ghi rõ lý do, người chịu trách nhiệm và thời điểm khôi phục, để ngoại lệ không trở thành việc bỏ hẳn hoạt động học hỏi.

### Không để lịch phát hành nuốt mất việc học hỏi

Trước một đợt ra mắt, câu hỏi có thể chuyển từ “vấn đề có đáng giải quyết không?” sang “người dùng có hiểu cách sử dụng không?” hoặc “rủi ro nào cần kiểm tra trước khi mở rộng?”. Sau ra mắt, nhịp tiếp xúc giúp hiểu hành vi bất ngờ trong số liệu. Cách tiếp cận thay đổi theo quyết định; không nhất thiết giữ nguyên một bộ câu hỏi phỏng vấn qua mọi giai đoạn.

Với thử nghiệm có thể tác động đến quyền lợi, dữ liệu hoặc hoạt động quan trọng của khách hàng, cần thêm biện pháp bảo vệ và quy trình phê duyệt thích hợp. “Học nhanh” không phải lý do để bỏ qua các giới hạn đó.

## 5. Thực hiện cuộc tiếp xúc tạo ra bằng chứng có thể dùng

### Trước cuộc gặp: biết mình muốn hiểu gì

Một bản chuẩn bị ngắn nên có:

- **Quyết định đang chờ:** ví dụ, có nên thử một bước kiểm tra thông tin trước bàn giao không?
- **Giả định quan trọng:** người tạo đơn có đủ thông tin ở thời điểm đó.
- **Người phù hợp:** người trực tiếp tạo đơn và vừa trải qua tình huống liên quan.
- **Dấu hiệu cần tìm:** thông tin đã có ở đâu, lúc nào biết thông tin thay đổi, ai phải làm lại việc.
- **Điều chưa thể kết luận bằng cuộc gặp này:** tỷ lệ lỗi của toàn bộ khách hàng hay tác động kinh doanh của một tính năng chưa triển khai.

Chọn một câu hỏi chính giúp cuộc trao đổi có chiều sâu. Có thể ghi lại cơ hội ngoài phạm vi để xem sau, nhưng không nên chuyển liên tục giữa nhiều mục tiêu không liên quan.

### Trong cuộc gặp: tìm sự việc thay vì lời hứa

Mở đầu bằng mục đích, thời lượng, cách dùng thông tin và quyền từ chối trả lời. Nếu muốn ghi âm hoặc ghi hình, phải xin sự đồng ý riêng trước khi thực hiện; không đồng ý ghi âm không đồng nghĩa với không được tham gia. Khi xem màn hình hay tài liệu nghiệp vụ, cần tránh để lộ dữ liệu của người khác hoặc thông tin không cần thiết cho câu hỏi nghiên cứu.

Một chuỗi câu hỏi cho ví dụ đơn hàng:

1. “Anh/chị kể lại lần gần nhất phải sửa một đơn đã gửi cho kho được không?”
2. “Trước khi gửi đơn, anh/chị đã có những thông tin nào?”
3. “Điều gì xảy ra tiếp theo? Ai báo cần sửa và báo qua đâu?”
4. “Anh/chị đã xử lý thế nào? Có bước nào phải làm ngoài phần mềm không?”
5. “Việc này ảnh hưởng đến công việc của ai nữa?”

Nếu khách hàng đề nghị “thêm nút sửa nhanh”, có thể hỏi họ muốn làm việc gì nhanh hơn và lần gần nhất họ không làm được việc đó. Ghi nhận đề nghị như một hướng giải pháp, đồng thời tách nó khỏi vấn đề đã được quan sát.

Tránh câu hỏi dẫn dắt như “Nếu có bước xác nhận thì anh/chị sẽ ít sửa sai hơn đúng không?”. Một câu trả lời đồng ý trước giải pháp giả định không chứng minh hành vi tương lai. Ngay cả câu chuyện về quá khứ cũng là lời tự thuật, có thể thiếu chi tiết hoặc bị ảnh hưởng bởi trí nhớ; khi có thể, đối chiếu với dấu vết công việc và dữ liệu phù hợp.

### Sau cuộc gặp: tổng hợp khi bối cảnh còn mới

Không cần chờ đến cuối tháng mới tổng hợp. Ngay sau cuộc gặp, mỗi người tham dự có thể ghi riêng vài quan sát trước khi trao đổi chung, để giảm việc tất cả đi theo ý kiến của người nói trước.

Nên phân biệt ba lớp:

| Lớp ghi nhận | Ví dụ | Cách sử dụng |
|---|---|---|
| Bằng chứng gốc | KH-A nói địa chỉ giao hàng thay đổi sau khi đơn đã sang kho | Giữ nguồn và bối cảnh; chưa coi là điều đúng với mọi khách hàng |
| Diễn giải | Có thể một phần sửa đơn phát sinh do thông tin đến muộn | Xem là cách giải thích cần đối chiếu |
| Hàm ý quyết định | Cần kiểm tra thời điểm thông tin thay đổi trước khi thử bước rà soát | Dẫn đến hành động học hỏi tiếp theo |

Nếu thành viên có cách hiểu khác nhau, lưu lại điểm bất đồng và tìm bằng chứng phân biệt các cách giải thích. Không giải quyết bất đồng bằng cách chọn câu trích dẫn hợp với ý kiến của mình.

## 6. Đưa bằng chứng vào quyết định và lộ trình

### Dùng một sổ học hỏi ngắn, có thể truy vết

Đội không cần kho lưu trữ phức tạp ngay từ đầu. Cần đủ thông tin để người không dự cuộc gặp hiểu vì sao nhóm thay đổi quyết định.

```text
Ngày / mã cuộc gặp:
Nhóm khách hàng và trải nghiệm liên quan:
Quyết định đang được hỗ trợ:
Câu hỏi hoặc giả định cần làm rõ:

Quan sát / lời kể có nguồn:
Diễn giải hiện tại:
Bằng chứng trái chiều hoặc giới hạn:

Quyết định sau khi xem xét:
Điều gì có thể khiến nhóm xem lại quyết định:
Việc tiếp theo / người phụ trách / ngày xem lại:
Liên kết tới ghi chép gốc có quyền truy cập phù hợp:
```

Mã khách hàng hoặc mã cuộc gặp giúp truy vết mà không cần đưa tên thật vào mọi tài liệu. Bản tóm tắt chia sẻ cho bên liên quan nên chỉ chứa dữ liệu cần thiết; bản ghi âm, hình ảnh và tài liệu gốc cần được quản lý theo sự đồng ý đã có, thời hạn lưu và quy định áp dụng của tổ chức.

### Kết hợp nguồn bằng chứng theo câu hỏi

Một vài cuộc gặp có thể giúp phát hiện cơ chế gây khó khăn, nhưng thường không đủ để ước lượng vấn đề xảy ra bao nhiêu trong toàn bộ tệp người dùng. Bảng số liệu có thể cho biết quy mô của hành vi được đo, nhưng không tự giải thích nguyên nhân.

Trong ví dụ giả định, nhóm có thể kết hợp:

- Trao đổi với người tạo đơn để hiểu chuỗi sự việc.
- Quan sát quy trình bàn giao đã được cho phép để xem các bước thực tế.
- Đối chiếu thời điểm sửa đơn trong dữ liệu sản phẩm để kiểm tra một phần lời giải thích.
- Xem phản ánh hỗ trợ để tìm các trường hợp tương tự và khác biệt.

Nếu dữ liệu sự kiện chưa phân biệt được sửa địa chỉ với sửa số lượng, cần ghi rõ giới hạn đó. Không gọi mọi lượt chỉnh sửa là lỗi, vì có những thay đổi hợp lệ do khách hàng cuối yêu cầu.

### Các kiểu quyết định hợp lệ sau một vòng học hỏi

| Quyết định | Khi nào phù hợp | Việc cần ghi lại |
|---|---|---|
| Tiếp tục tìm hiểu vấn đề | Cơ chế và bối cảnh còn mơ hồ | Câu hỏi nào còn mở, người nào cần gặp tiếp |
| Thử một hướng giải pháp | Vấn đề đủ rõ để kiểm tra một giả định cụ thể | Giả định cần kiểm tra và dấu hiệu đánh giá |
| Điều chỉnh nhóm ưu tiên | Bằng chứng cho thấy vấn đề tập trung ở bối cảnh khác | Vì sao thay đổi và điều gì chưa biết về nhóm mới |
| Dừng một hướng đang cân nhắc | Giả định quan trọng không còn đứng vững | Bằng chứng và giới hạn của quyết định dừng |
| Giữ quyết định hiện tại | Bằng chứng mới chưa đủ sức làm thay đổi | Cơ sở giữ nguyên và điều kiện xem lại |

Không bắt buộc mỗi cuộc gặp phải tạo ra một tính năng hay một thay đổi lộ trình. Một kết quả có giá trị có thể là tránh xây một giải pháp dựa trên giả định sai. Ngược lại, không nên kéo dài khám phá vô hạn để tránh quyết định. Khi chưa thể quyết định, cần nói rõ còn thiếu bằng chứng nào, cách lấy và mốc xem lại.

Với bên liên quan, báo cáo ngắn theo cấu trúc: **đang quyết định gì → biết thêm điều gì → giới hạn ở đâu → thay đổi gì → bước tiếp theo**. Cấu trúc này hữu ích hơn một danh sách số cuộc phỏng vấn và các câu nói nổi bật.

## 7. Sản phẩm mẫu: một tháng vận hành và bộ quy tắc quyết định

Toàn bộ tình huống và kết quả dưới đây là giả định để minh họa cách vận hành, không phải dữ liệu nghiên cứu của một doanh nghiệp thực tế.

Nhóm quản lý đơn hàng ban đầu đang nghiêng về việc thêm bước rà soát trước khi bàn giao. Trong tháng đầu thiết lập nhịp khám phá, nhóm giữ một câu hỏi chính mỗi tuần và mở rộng theo điều vừa học được.

| Tuần | Tiếp xúc và bằng chứng cần tìm | Điều học được trong ví dụ | Quyết định tiếp theo |
|---|---|---|---|
| 1 | Gặp người tạo đơn có lần sửa gần đây, hỏi theo một đơn cụ thể | Người dùng kể rằng địa chỉ mới đến sau lúc bàn giao | Chưa ưu tiên bước rà soát; cần tìm hiểu thời điểm thông tin thay đổi |
| 2 | Gặp người tạo đơn khác và người nhận đơn ở kho | Một số thay đổi được báo qua tin nhắn, kho không biết bản nào là mới nhất | Tập trung khám phá việc nhận biết và xác nhận thay đổi sau bàn giao |
| 3 | Gặp thêm trường hợp ít gặp vấn đề và đối chiếu dấu vết được phép xem | Có doanh nghiệp dùng bước xác nhận thủ công giữa hai vai trò | Xem đây là một cách xử lý hiện có, chưa coi là giải pháp phù hợp cho tất cả |
| 4 | Cho người dùng phù hợp thử một bản mẫu thể hiện trạng thái thay đổi | Bản mẫu giúp bộc lộ câu hỏi ai có quyền chấp nhận thay đổi | Cần làm rõ quyền và quy trình trước khi quyết định xây dựng |

Điểm quan trọng không nằm ở việc nhóm thực hiện đúng bốn loại hoạt động này. Điểm quan trọng là mỗi vòng thay đổi câu hỏi kế tiếp và tác động đến quyết định. Nếu chỉ hỏi bốn tuần liên tiếp “Anh/chị thích màn hình rà soát không?”, nhịp gặp gỡ có thể vẫn đều nhưng khả năng khám phá cơ hội rất thấp.

Sau tháng đầu, nhóm cũng cần xem lại hệ thống vận hành: người phụ trách tuyển có quá tải không, vai trò kho đã được tiếp cận đủ chưa, việc tổng hợp có kịp trước quyết định lộ trình không. Cải thiện quy trình khám phá là một phần của việc duy trì nhịp, không phải một dự án hoàn toàn tách biệt.

### Đầu ra hoàn chỉnh: điều lệ vận hành khám phá bốn tuần

Đây là sản phẩm làm việc nhóm có thể dùng để tổ chức lịch và nghiệm thu việc học, không phải cam kết xây một tính năng. Các mã cuộc gặp và phân công dưới đây cũng là dữ liệu minh họa giả định của tình huống trên.

| Thành phần | Quy ước đã chốt cho tháng thử nhịp |
|---|---|
| Kết quả định hướng | Giảm việc làm lại không cần thiết sau bàn giao; chưa đặt mức giảm khi chưa phân loại được sửa do lỗi và thay đổi hợp lệ |
| Quyết định đầu vào | Có nên thử bước rà soát trước bàn giao? Cuối tuần 4 phải ghi quyết định thử tiếp, đổi hướng hoặc hoãn có lý do và ngày xem lại |
| Phạm vi tuyển | Người trực tiếp tạo đơn trong ba tháng đầu sử dụng, có lần bàn giao trong hai tuần gần đây; bổ sung người nhận đơn ở kho và trường hợp bàn giao thuận lợi để đối chiếu |
| Trách nhiệm | Quản lý sản phẩm giữ kết quả và quyết định; nhà thiết kế làm đầu mối tuyển, có quản lý sản phẩm thay thế; kỹ sư luân phiên ghi bằng chứng và kiểm tra khả năng đối chiếu dữ liệu |
| Lịch lặp | Đầu tuần 20 phút chọn câu hỏi và xác nhận lịch; giữa tuần 30–45 phút tiếp xúc; ngay sau đó 15–20 phút tổng hợp; cuối tuần 30 phút ghi quyết định và câu hỏi tiếp theo |
| Nguồn tuyển | Kênh đăng ký nghiên cứu và giới thiệu từ chăm sóc khách hàng sau khi người tham gia đồng ý; bảng tuyển dùng mã, thông tin liên hệ để riêng có quyền hạn phù hợp |
| Điều kiện trước cuộc gặp | Người tham gia biết mục đích, cách dùng thông tin và quyền dừng; ghi âm chỉ khi được đồng ý riêng; tài liệu nghiệp vụ che dữ liệu không cần thiết |
| Đầu ra mỗi vòng | Một bản ghi có mã nguồn, câu hỏi, quan sát, diễn giải, giới hạn, quyết định hoặc bằng chứng còn thiếu, người làm tiếp và mốc xem lại |
| Đánh giá hết tháng | Đối chiếu tuần thực sự tiếp xúc với bốn tuần dự kiến; kiểm tra vai trò và bối cảnh còn thiếu; truy vết từng quyết định đến bằng chứng, không lấy số tính năng đề xuất làm kết quả |

Một bản ghi cuối tuần 4 đã điền có thể như sau:

| Trường | Nội dung minh họa đã điền |
|---|---|
| Mã / câu hỏi | DG-W4; ai có quyền chấp nhận một thay đổi sau bàn giao? |
| Nguồn quan sát | Ghi chép buổi thử bản mẫu W4 theo quyền truy cập đã thống nhất; chuỗi ghi chép W1–W3 cung cấp bối cảnh thông tin đến muộn và cách xác nhận thủ công |
| Bằng chứng | Buổi thử W4 làm lộ câu hỏi về người chấp nhận thay đổi; W2 ghi nhận có thay đổi báo qua tin nhắn khiến kho không biết bản mới nhất |
| Diễn giải | Khả năng phối hợp sau bàn giao có thể quan trọng hơn việc chỉ rà soát trước bàn giao; đây là cách giải thích đang kiểm tra |
| Giới hạn / trái chiều | Chưa xác định quy tắc quyền của mọi doanh nghiệp; trường hợp W3 có xác nhận thủ công cho thấy cách xử lý khác; chưa có bằng chứng về mức giảm việc làm lại |
| Quyết định | Chưa cam kết xây bước rà soát hoặc cơ chế duyệt thay đổi; ưu tiên làm rõ quyền và quy trình trước khi quyết định xây |
| Bước tiếp theo | Tuần 5, nhà thiết kế đối chiếu người tạo đơn và kho trong bối cảnh còn thiếu; kỹ sư kiểm tra dữ liệu có phân biệt loại sửa hay không; quản lý sản phẩm xem lại vào cuối tuần 5 |
| Điều kiện xem lại | Có bằng chứng cho thấy lỗi đã tồn tại trước bàn giao, hoặc quy tắc chấp nhận thay đổi khác với diễn giải hiện tại |

### Quy tắc nghiệm thu và nhánh ngoại lệ

| Tình huống | Quy tắc Given–When–Then |
|---|---|
| Vòng có tiếp xúc | **Given** người tham gia đúng tiêu chí và đã đồng ý, **When** nhóm hoàn thành trao đổi về trải nghiệm thực tế, **Then** ghi nguồn và giới hạn trước phiên quyết định cuối tuần; không chỉ lưu câu trích dẫn |
| Hủy lịch | **Given** khách hàng hủy và chưa có người thay đúng tiêu chí, **When** tuần kết thúc, **Then** đánh dấu tuần gián đoạn, không tính họp nội bộ là tiếp xúc; đầu mối tuyển đặt lại trong tuần kế tiếp và ghi khoảng trống mẫu |
| Từ chối ghi âm | **Given** khách hàng đồng ý tham gia nhưng từ chối ghi âm, **When** cuộc gặp bắt đầu, **Then** không ghi âm; chỉ ghi chép theo phạm vi đã thống nhất hoặc dừng nếu người tham gia không đồng ý cách thay thế |
| Chưa rõ quyền xử lý | **Given** bản mẫu W4 làm lộ bất đồng về ai được chấp nhận thay đổi, **When** nhóm xem xét xây dựng, **Then** hoãn cam kết giải pháp, ghi chủ sở hữu câu hỏi và mốc xem lại; không tự thiết kế quyền thay khách hàng |

Bốn lựa chọn thiết kế đáng chú ý:

1. **Giữ câu hỏi riêng với giải pháp.** Quyết định đầu vào nhắc đến bước rà soát, nhưng kế hoạch tuyển và câu hỏi bám vào việc sửa đơn. Vì vậy bằng chứng thông tin đến muộn có thể làm nhóm đổi hướng thay vì chỉ tối ưu màn hình đã chọn.
2. **Thiết kế độ phủ thay cho chỉ tiêu số người.** Cả người tạo đơn, kho và trường hợp bàn giao thuận lợi đều có chỗ trong kế hoạch. Nhóm có cơ hội tìm phản chứng, nhưng vẫn không coi mẫu nhỏ có chủ đích là thống kê toàn bộ khách hàng.
3. **Đặt tổng hợp trước thời điểm quyết định.** Bản ghi có nguồn, giới hạn và mốc xem lại giúp người không dự cuộc gặp kiểm tra lập luận. Hoãn quyết định ở W4 vẫn là đầu ra hợp lệ vì có câu hỏi cần giải và người chịu trách nhiệm.
4. **Tách đồng ý nghiên cứu khỏi đồng ý ghi âm.** Nhánh từ chối ghi âm bảo vệ lựa chọn của người tham gia mà không tự loại họ khỏi mẫu; nhánh hủy lịch bảo vệ tính trung thực của chỉ báo vận hành.

## 8. Theo dõi chất lượng của nhịp và tránh biến nó thành nghi thức

### Theo dõi cả sức khỏe vận hành lẫn giá trị học hỏi

Các chỉ báo dưới đây dùng để chẩn đoán, không dùng riêng lẻ để xếp hạng thành viên:

| Góc nhìn | Câu hỏi theo dõi | Cách đọc thận trọng |
|---|---|---|
| Tính đều đặn | Bao nhiêu tuần có tiếp xúc phù hợp trên tổng số tuần dự kiến? | Nhịp ổn định chưa chứng minh chất lượng câu hỏi |
| Độ phủ | Nhóm đã gặp những vai trò và bối cảnh nào, còn bỏ trống ai? | Không dùng số người nhỏ để kết luận tính đại diện thống kê |
| Tốc độ xử lý | Bằng chứng được tổng hợp trước hay sau quyết định cần hỗ trợ? | Tổng hợp nhanh nhưng sai bối cảnh vẫn gây hại |
| Liên hệ quyết định | Có thể chỉ ra bằng chứng đã ảnh hưởng đến lựa chọn nào không? | Không ép nhóm tạo thay đổi chỉ để tăng chỉ số |
| Kết quả sản phẩm | Kết quả mục tiêu thay đổi thế nào sau các quyết định được triển khai? | Cần xem yếu tố khác, thời gian trễ và thiết kế đo trước khi quy nguyên nhân |

Ví dụ, nếu trong bốn tuần dự kiến có ba tuần thực hiện tiếp xúc phù hợp, tỷ lệ duy trì nhịp là 3/4, tức 75%. Đây là số đo vận hành của nhóm, không phải bằng chứng rằng 75% nhu cầu khách hàng đã được hiểu. Tương tự, phỏng vấn nhiều hơn không tự động khiến tỷ lệ đơn sửa giảm.

### Những dấu hiệu cần điều chỉnh

- **Lịch đầy nhưng câu hỏi không rõ:** trước khi đặt thêm cuộc gặp, nối lại hoạt động với một quyết định cụ thể.
- **Chỉ gặp người dễ tiếp cận:** thêm tiêu chí bối cảnh và chủ động tìm trường hợp trái chiều, người đã bỏ cuộc hoặc vai trò bị thiếu.
- **Khách hàng luôn đồng ý:** xem lại cách hỏi, tác động của người bán hàng trong phòng và việc giới thiệu giải pháp quá sớm.
- **Mỗi thành viên nhớ một câu chuyện khác nhau:** cùng xem bằng chứng có nguồn, phân biệt quan sát với diễn giải và ghi điểm bất đồng.
- **Ghi chép nhiều nhưng không ai dùng:** rút gọn bản tổng hợp quanh quyết định, đưa nó vào thời điểm ưu tiên và lập lộ trình hiện có.
- **Đổi ưu tiên sau mọi cuộc gặp:** phân biệt một trường hợp đáng tìm hiểu với bằng chứng đủ để thay đổi hướng; xem cả mẫu hình và trường hợp phản chứng.
- **Không có gì từng làm nhóm đổi ý:** kiểm tra xem nhóm có thật sự cho phép bác bỏ giả định hay chỉ tìm xác nhận cho lộ trình đã chốt.
- **Một người giữ toàn bộ quan hệ và hiểu biết:** luân phiên người tham dự, cùng tổng hợp và có người thay thế cho việc tuyển, không chia sẻ dữ liệu vượt quyền.

Nhịp bền vững thường nhỏ và có ích trước khi trở nên phức tạp. Một cuộc gặp đúng người, một bản ghi rõ ràng và một quyết định được xem lại thường có giá trị hơn một chương trình nghiên cứu dày đặc nhưng không gắn với việc nhóm đang làm.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Mở đầu mọi cuộc gặp bằng “Anh/chị có thích màn hình xác nhận không?” | Giải pháp đã dẫn dắt cuộc trao đổi; lời đồng ý không cho biết nguyên nhân sửa đơn | Đổi sang “Kể lại lần gần nhất phải sửa đơn sau bàn giao”; chỉ thử bản mẫu sau khi xác định giả định cần kiểm tra |
| Chỉ tuyển khách hàng lớn do bán hàng giới thiệu | Nguồn tiện lợi lấn át tiêu chí; bỏ qua người ít dùng, rời bỏ hoặc vai trò vận hành | Lập ma trận vai trò và bối cảnh; bổ sung nguồn đăng ký nghiên cứu và trường hợp không gặp lỗi, ghi rõ ô còn trống |
| Tính cuộc họp nội bộ là tiếp xúc khách hàng khi bị hủy lịch | Muốn đạt chỉ tiêu làm sai số đo vận hành, che mất vấn đề nguồn tuyển | Ghi tuần gián đoạn, đặt lại với người đúng tiêu chí từ nguồn được phép; vẫn dùng thời gian trống để tổng hợp nhưng không tăng số tuần tiếp xúc |
| Viết “khách hàng đều cần nút sửa nhanh” từ một yêu cầu | Gộp lời kể, suy luận và quyết định; một trường hợp bị biến thành kết luận phổ quát | Ghi mã nguồn và bối cảnh; tách “KH-A đề nghị nút” khỏi “có thể khó cập nhật”; tìm trường hợp đối chiếu trước khi đổi ưu tiên |
| Thu âm mặc định và chia sẻ bản ghi có tên khách hàng cho toàn công ty | Nhầm đồng ý tham gia với đồng ý ghi/chia sẻ dữ liệu; có thể vượt phạm vi người tham gia chấp nhận | Xin đồng ý riêng, cho lựa chọn ghi chép; dùng mã trong bản tóm tắt, phân quyền bản gốc và đặt thời hạn lưu theo quy định áp dụng |
| Báo thành công vì có nhiều cuộc phỏng vấn dù quyết định đã chốt từ trước | Đo hoạt động thay cho việc học; tổng hợp đến muộn nên không ảnh hưởng lựa chọn | Đặt phiên tổng hợp trước thời điểm quyết định; ghi giả định nào được giữ/bác bỏ, cơ sở quyết định và điều kiện xem lại, không ép phải đổi ý sau mọi cuộc gặp |

## Bài thực hành

Các bài độc lập, tăng từ xác định câu hỏi đến xử lý ngoại lệ, đọc chỉ báo và thiết kế hệ thống. Toàn bộ dữ kiện trong bài tập là giả định, không phải kết quả nghiên cứu thực tế.

### Bài 1. Tách kết quả khỏi giải pháp

Một sản phẩm đặt lịch cho cơ sở sửa xe nhận yêu cầu “thêm thông báo nhắc lịch”. Nhóm muốn tăng số khách hoàn tất cuộc hẹn đã đặt. Họ chưa biết các trường hợp bỏ hẹn là do quên, đổi kế hoạch hay giờ hẹn không phù hợp. Tuần tới nhóm phải quyết định có thử thông báo nhắc lịch hay tiếp tục tìm nguyên nhân.

**Đầu ra:** Viết một kết quả định hướng, một quyết định gần nhất, một câu hỏi khám phá về sự việc đã xảy ra và một giả định quan trọng của giải pháp nhắc lịch. Nêu một điều không thể kết luận từ một cuộc phỏng vấn. Không tự khẳng định nguyên nhân bỏ hẹn.

### Bài 2. Chọn người và xử lý ngoại lệ tuyển

Nhóm muốn hiểu việc sửa đơn sau bàn giao trong ba tháng đầu dùng sản phẩm. Người tham gia phải trực tiếp tạo đơn, có bàn giao trong hai tuần gần đây và đã đồng ý được liên hệ nghiên cứu. Tất cả người trong bảng đều có lần bàn giao gần đây, trừ người không làm công việc tạo đơn.

| Mã | Vai trò / thời gian dùng | Tình huống | Đồng ý liên hệ nghiên cứu |
|---|---|---|---|
| A | Trực tiếp tạo đơn / 1 tháng | Có sửa sau bàn giao | Có |
| B | Chủ doanh nghiệp, không tạo đơn / 2 tháng | Đề nghị thêm tính năng | Có |
| C | Trực tiếp tạo đơn / 2 tháng | Không sửa sau bàn giao | Có |
| D | Trực tiếp tạo đơn / 8 tháng | Có sửa sau bàn giao | Có |
| E | Trực tiếp tạo đơn / 1 tháng | Có sửa sau bàn giao | Chưa |

**Đầu ra:** Chọn hai người phù hợp để đối chiếu và giải thích vì sao chưa tuyển ba người còn lại cho câu hỏi hiện tại. Nếu A hủy và chỉ C tham gia được tuần này, ghi cách báo cáo nhịp và khoảng trống bằng chứng. Nếu A hẹn lại nhưng từ chối ghi âm, mô tả cách tiếp tục phù hợp. Không dùng người chưa đồng ý để “lấp lịch”.

### Bài 3. Đọc chỉ báo mà không suy diễn tác động

Trong bốn tuần dự kiến, nhóm có tiếp xúc đúng tiêu chí ở tuần 1 và 4; tuần 2 bị hủy, tuần 3 chỉ họp nội bộ. Hai tuần có tiếp xúc đều gặp người tạo đơn có lỗi, chưa gặp kho hoặc trường hợp không có lỗi. Nhóm ghi ba quyết định; chỉ một quyết định có liên kết đến bằng chứng và giới hạn trước khi chốt. Chưa có dữ liệu kết quả sản phẩm sau triển khai.

**Đầu ra:** Tính tỷ lệ tuần duy trì nhịp; tính tỷ lệ quyết định truy vết được theo dữ kiện; nêu hai khoảng trống độ phủ và hai hành động sửa có người chịu trách nhiệm theo vai trò. Kết luận có hay chưa đủ cơ sở nói khám phá đã giảm đơn sửa, kèm lý do.

### Bài 4. Thiết kế nhịp khám phá trong bốn tuần

**Dữ kiện và yêu cầu:**

Một nhóm sản phẩm quản lý đơn hàng gồm một quản lý sản phẩm, một nhà thiết kế và hai kỹ sư. Nhóm sắp chọn cải tiến cho quý tới. Họ nghe nhiều yêu cầu thêm bước xác nhận trước bàn giao nhưng chưa biết vì sao đơn phải sửa. Hiện chưa có lịch tiếp xúc cố định. Đội chăm sóc khách hàng có thể giới thiệu người tham gia sau khi khách hàng đồng ý; nhóm cũng có kênh đăng ký tham gia nghiên cứu trong sản phẩm. Mọi dữ kiện này là giả định phục vụ bài tập.

Hãy thiết kế một kế hoạch bốn tuần, bao gồm:

1. Một hướng khám phá và một quyết định gần nhất cần hỗ trợ.
2. Tiêu chí tuyển cho hai nhóm có thể mang lại góc nhìn khác nhau. Giải thích vì sao cần từng nhóm.
3. Lịch tuần có thời gian chuẩn bị, tiếp xúc, tổng hợp và quyết định, kèm người chịu trách nhiệm từng việc.
4. Một phương án khi khách hàng hủy lịch và một cách hạn chế lệch mẫu tuyển.
5. Mẫu ghi học hỏi với phần bằng chứng, diễn giải, giới hạn và bước tiếp theo.
6. Ba chỉ báo để đánh giá sau bốn tuần: một về vận hành, một về độ phủ và một về việc sử dụng bằng chứng trong quyết định.

Không cần bịa ra lời khách hàng hoặc kết quả nghiên cứu để làm kế hoạch có vẻ hoàn chỉnh. Hãy đánh dấu rõ điều đã biết, giả định và việc cần tìm hiểu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

- **Kết quả:** Tăng số khách hoàn tất cuộc hẹn đã đặt; chưa đặt mức tăng vì đề không cho đường cơ sở. Đây là thay đổi hành vi mong muốn, không phải đầu ra “xây thông báo”.
- **Quyết định:** Có thử thông báo nhắc lịch tuần tới hay tìm nguyên nhân khác trước? Quyết định giới hạn việc cần biết, không yêu cầu khám phá mọi mặt sản phẩm.
- **Câu hỏi:** “Lần gần nhất anh/chị không đến một cuộc hẹn đã đặt diễn ra thế nào, từ lúc đặt đến lúc quyết định không đến?” Câu hỏi tìm chuỗi sự việc thay vì xin cam kết sẽ dùng giải pháp.
- **Giả định:** Một phần bỏ hẹn xuất phát từ quên trong khi khách vẫn có thể đến nếu được nhắc đúng lúc. Nếu nguyên nhân là giờ không phù hợp, nhắc thêm có thể không giải quyết vấn đề.
- **Giới hạn:** Không suy ra tỷ lệ khách quên lịch hoặc mức tăng hoàn tất cuộc hẹn từ một cuộc trao đổi; cần bằng chứng phù hợp để kiểm tra quy mô và tác động.

### Bài 2

Chọn **A và C**: cùng vai trò, trong ba tháng đầu, có trải nghiệm gần đây và đã đồng ý liên hệ; khác nhau ở có/không sửa đơn để đối chiếu. **B** không trực tiếp tạo đơn nên không thay thế được lời kể của người thao tác; có thể là đối tượng cho câu hỏi khác. **D** ngoài phạm vi thời gian hiện tại; chỉ bổ sung khi chủ động mở rộng phạm vi và ghi lý do. **E** chưa đồng ý nên không tự liên hệ cho nghiên cứu để lấp lịch.

Khi chỉ C tham gia, tuần đó vẫn có tiếp xúc đúng tiêu chí nên ghi nhận có duy trì nhịp, nhưng **thiếu trường hợp có sửa đơn**. Không kết luận cơ chế lỗi từ lời kể của C; đầu mối tuyển đặt lại với A hoặc tìm người tương đương từ nguồn được phép. Khác với tuần không ai tham gia, không cần đánh dấu cả tuần là gián đoạn.

Nếu A từ chối ghi âm, không ghi âm. Làm rõ A có chấp nhận ghi chép phục vụ mục đích nghiên cứu hay không; nếu có thì tiếp tục theo cách đó và ghi giới hạn độ chi tiết. Nếu không chấp nhận phương án thu thập nào phù hợp, dừng hoặc hẹn lại theo lựa chọn của A. Quyền tham gia và quyền ghi âm là hai việc riêng.

### Bài 3

- **Duy trì nhịp:** 2/4 = **50%**. Tuần hủy và tuần chỉ họp nội bộ không phải tiếp xúc mới.
- **Truy vết quyết định:** 1/3 ≈ **33,3%** theo định nghĩa trong đề: có bằng chứng và giới hạn trước khi chốt. Không có liên kết chưa chứng minh quyết định sai, nhưng người khác chưa kiểm tra được cơ sở của hai quyết định còn lại.
- **Độ phủ:** Thiếu góc nhìn kho và người tạo đơn không có lỗi. Hai tuần tiếp xúc không đồng nghĩa có hai nhóm bối cảnh khác nhau.
- **Hành động:** Đầu mối tuyển chủ động tìm kho và trường hợp không lỗi qua nguồn đã đồng ý, xác nhận trước tuần tiếp theo; quản lý sản phẩm yêu cầu bản ghi nguồn và giới hạn được xem trong phiên cuối tuần trước quyết định kế tiếp. Có thể bổ sung người dự phòng và mốc xem lại để sửa nhịp yếu.
- **Tác động:** Chưa đủ cơ sở nói giảm đơn sửa. Đề chỉ có chỉ báo hoạt động, độ phủ và sử dụng bằng chứng; chưa có kết quả sau triển khai hoặc cơ sở quy thay đổi cho quyết định đã thực hiện.

### Bài 4

Một phương án hợp lý có thể lấy quyết định “có nên thử bước xác nhận trước bàn giao?” làm điểm xuất phát, nhưng hướng khám phá vẫn là hiểu nguyên nhân sửa đơn, không phải chứng minh bước xác nhận là đúng.

Hai nhóm tuyển ban đầu có thể là người trực tiếp tạo đơn vừa phải sửa sau bàn giao và người nhận đơn ở kho. Để tránh chỉ thấy khó khăn, kế hoạch các tuần sau nên bổ sung trường hợp bàn giao thuận lợi hoặc bối cảnh khác. Không nhất thiết phải tuyển đủ mọi vai trò trong tuần đầu, nhưng cần biết vai trò nào đang vắng mặt và điều đó giới hạn kết luận ra sao.

Kế hoạch có thể dùng một khung giờ tiếp xúc cố định giữa tuần, đầu mối tuyển theo dõi trước một tuần, nhà thiết kế và quản lý sản phẩm luân phiên dẫn, kỹ sư tham dự phù hợp với câu hỏi. Cuối tuần, nhóm cùng xem lại bằng chứng và ghi quyết định. Khi lịch hủy, nhóm đặt lại hoặc liên hệ người phù hợp từ nguồn đã có sự đồng ý; không thay một cuộc gặp khách hàng bằng một cuộc họp nội bộ rồi vẫn tính đạt nhịp.

Ba chỉ báo phù hợp có thể là: số tuần có tiếp xúc đúng tiêu chí trên bốn tuần dự kiến; độ phủ vai trò và trường hợp có/không có sửa đơn; khả năng truy vết một quyết định đến bằng chứng và giới hạn của nó. Không dùng số tính năng được đề xuất làm thước đo thành công duy nhất.

Mẫu ghi ở mục 6 có đủ trường cho yêu cầu 5: ghi nguồn có mã ở phần bằng chứng, tách diễn giải và giới hạn, rồi bổ sung quyết định cùng người phụ trách và ngày xem lại. Lịch có thể lấy khung ở mục 4, nhưng phải phân công rõ từng việc: đầu mối tuyển xác nhận trước một tuần, người dẫn chuẩn bị câu hỏi, người ghi tổng hợp ngay sau cuộc gặp, quản lý sản phẩm chịu trách nhiệm ghi quyết định cuối tuần. Cách phân công này tránh việc “cả nhóm phụ trách” nhưng không ai thực hiện.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lịch phỏng vấn đều hằng tuần chưa đủ chứng minh nhóm đang khám phá liên tục có ích?
2. Một yêu cầu “thêm nút sửa nhanh” khác một cơ hội sản phẩm như thế nào?
3. Vì sao nên có góc nhìn thiết kế và kỹ thuật cùng quản lý sản phẩm khi tổng hợp bằng chứng?
4. Khi lời kể khách hàng mâu thuẫn với dữ liệu sự kiện, nhóm nên làm gì trước khi chọn một nguồn là đúng?
5. Một cuộc gặp không làm thay đổi lộ trình có thể có giá trị không? Khi nào việc giữ nguyên trở thành dấu hiệu đáng lo?
6. Vì sao bản tóm tắt dùng mã người tham gia vẫn chưa đủ để bảo vệ dữ liệu nghiên cứu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lịch chỉ cho thấy hoạt động diễn ra. Cần kiểm tra có câu hỏi gắn với quyết định, người đúng bối cảnh, tổng hợp kịp thời và cơ sở giữ/đổi quyết định hay không; gặp đều nhưng chỉ xin xác nhận giải pháp vẫn ít tạo hiểu biết mới.
2. Yêu cầu là một hướng giải pháp do khách đề nghị; cơ hội mô tả nhu cầu, khó khăn hoặc kết quả họ muốn trong bối cảnh cụ thể. Hỏi tình huống gần nhất giúp tìm công việc bị cản trở mà không khóa nhóm vào chiếc nút.
3. Các vai trò có thể phát hiện các rủi ro khác nhau về giá trị, trải nghiệm và khả năng thực hiện. Cùng xem nguồn giúp giảm mất ngữ cảnh khi bàn giao, nhưng không đòi hỏi mọi người dự mọi cuộc gặp hoặc chia sẻ dữ liệu vượt quyền.
4. Kiểm tra định nghĩa sự kiện, độ đầy đủ của ghi nhận, thời điểm và bối cảnh lời kể; tách quan sát khỏi diễn giải. Có thể cả hai nguồn chỉ phản ánh một phần quy trình, nên tìm dấu vết hoặc câu hỏi tiếp theo phân biệt các cách giải thích và giữ lại bất đồng chưa giải quyết.
5. Có, vì bằng chứng có thể củng cố lựa chọn có cơ sở hoặc chỉ ra chưa đủ lý do đổi. Đáng lo nếu không có bằng chứng nào có thể bác bỏ giả định, không ghi điều kiện xem lại, hoặc cuộc gặp diễn ra sau khi mọi quyết định đã bất biến.
6. Người đọc vẫn có thể nhận ra khách hàng từ bối cảnh, hình ảnh hay tài liệu liên kết; bản ghi gốc vẫn chứa dữ liệu nhạy cảm. Cần giảm dữ liệu thu thập, kiểm soát quyền truy cập và phạm vi chia sẻ, tôn trọng sự đồng ý và thời hạn lưu, không chỉ thay tên bằng mã.

</details>

## Checklist nghiệm thu

- [ ] Nêu rõ kết quả sản phẩm và nhóm người dùng ưu tiên, không dùng tên tính năng làm kết quả.
- [ ] Mỗi vòng có một quyết định đang chờ và câu hỏi học hỏi chính có thể ảnh hưởng quyết định đó.
- [ ] Tiêu chí tuyển bám trải nghiệm gần đây, chỉ rõ vai trò và bối cảnh cần đối chiếu; ô thiếu được ghi lại.
- [ ] Bảng tuyển có trạng thái đồng ý liên hệ, người phụ trách, lịch xác nhận và nguồn dự phòng phù hợp.
- [ ] Lịch tuần dành thời gian chuẩn bị, tiếp xúc, tổng hợp và quyết định; mỗi việc có người chịu trách nhiệm.
- [ ] Kịch bản mở đầu giải thích mục đích, quyền từ chối và cách dùng thông tin; đồng ý ghi âm được hỏi riêng.
- [ ] Ghi chép tách quan sát có nguồn, diễn giải, bằng chứng trái chiều và giới hạn kết luận.
- [ ] Bản ghi quyết định có bước tiếp theo, chủ sở hữu, mốc xem lại và điều kiện khiến nhóm đổi ý.
- [ ] Có quy tắc khi hủy lịch, từ chối ghi âm hoặc tạm giảm nhịp; không tính họp nội bộ thay tiếp xúc khách hàng.
- [ ] Chỉ báo nhịp, độ phủ và truy vết quyết định có định nghĩa rõ, không được báo thành tác động sản phẩm khi chưa đo kết quả.
- [ ] Bản tóm tắt bỏ dữ liệu nhận diện không cần thiết; bản gốc và liên kết chỉ đến đúng người có quyền, theo thời hạn lưu đã thống nhất.

## Kết luận

Thiết lập continuous discovery là thiết lập một hệ thống: có kết quả định hướng, câu hỏi đang mở, người dùng phù hợp, lịch tiếp xúc, trách nhiệm tổng hợp và nơi ra quyết định. Tần suất giúp giữ hệ thống hoạt động, nhưng chất lượng nằm ở việc bằng chứng có làm nhóm hiểu vấn đề rõ hơn và lựa chọn có căn cứ hơn hay không.

Bắt đầu bằng một nhịp nhỏ có thể duy trì, gắn nó với quyết định thật và dành chỗ cho điều trái với dự đoán. Khi nhóm giữ được vòng học hỏi này qua nhiều tuần, khám phá cơ hội trở thành một phần của quản lý sản phẩm hằng ngày thay vì một đợt nghiên cứu nằm ngoài nhịp phát triển.

## Tài liệu tham khảo

1. [Teresa Torres / Product Talk — Everyone Can Do Continuous Discovery—Even You! Here’s How](https://www.producttalk.org/getting-started-with-discovery/).
   Tra cứu định nghĩa thực hành với tiếp xúc hằng tuần, hoạt động nghiên cứu nhỏ và kết quả sản phẩm định hướng; các lịch và điều lệ trong bài là phương án minh họa theo bối cảnh.
2. [GOV.UK Service Manual — Plan user research for your service](https://www.gov.uk/service-manual/user-research/plan-user-research-for-your-service).
   Tra cứu cách lập kế hoạch nghiên cứu gắn với điều nhóm cần học và đưa thành viên nhóm vào hoạt động nghiên cứu.
3. [GOV.UK Service Manual — Finding participants for user research](https://www.gov.uk/service-manual/user-research/find-user-research-participants).
   Tra cứu tiêu chí và nguồn tuyển người phù hợp với câu hỏi nghiên cứu, thay vì chỉ gặp người dễ tiếp cận.
4. [Silicon Valley Product Group — Continuous Discovery](https://www.svpg.com/continuous-discovery/).
   Tra cứu góc nhìn khám phá liên tục thay cho một giai đoạn xác nhận rồi bàn giao trọn gói sang kỹ thuật.
