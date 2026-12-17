# Điều chỉnh phân bổ khi khách hàng đổi tần suất đóng phí

> **Trọng tâm:** Đổi tần suất đóng phí không chỉ là chia lại số tiền trên một thông báo đến hạn: đó là thay đổi lịch nghĩa vụ có hiệu lực, rồi xử lý có căn cứ những khoản tiền đã phân bổ vào lịch cũ. BA bảo hiểm phải chứng minh tiền không bị dùng hai lần, lịch cũ không tiếp tục đòi thu, lịch mới không làm sai lịch sử hiệu lực và việc đổi lịch không tự tạo thêm quyền lợi hay hạn mức bảo hiểm.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt đổi tần suất đóng phí với đổi phương thức thanh toán, đổi mức phí, thay đổi quyền lợi và khôi phục hiệu lực hợp đồng.
- Xác định người có thẩm quyền yêu cầu, điều kiện chấp thuận, ngày áp dụng và phạm vi sản phẩm chịu tác động.
- Lập bảng chuyển tiếp giữa lịch nghĩa vụ cũ và mới, có xử lý các kỳ đã hoàn tất, kỳ đang thu và tiền đóng trước.
- Tính lại số phải đóng bằng biểu phí được phê duyệt, không tự suy ra từ phép chia theo số kỳ hoặc số ngày.
- Thiết kế đảo và phân bổ lại có truy vết tới từng nguồn tiền, từng cấu phần phí, không nhầm với hoàn tiền hoặc xóa nợ.
- Phân tích yêu cầu trùng, tiền đến muộn, lệnh thu tự động đang chạy và sự kiện bảo hiểm nằm gần ngày chuyển lịch.
- Viết tiêu chí chấp nhận để đối soát số tiền, lịch đến hạn, xác nhận khách hàng và tác động lên xử lý quyền lợi.

## 1. Phạm vi và căn cứ của quyết định đổi lịch

Bài học thuộc nghiệp vụ **đối soát và phân bổ phí bảo hiểm**, lấy hợp đồng nhân thọ cá nhân có sản phẩm bổ trợ làm bối cảnh chính. Các nguyên tắc truy vết tiền có thể tham khảo cho nghiệp vụ khác, nhưng quyền đổi lịch, cách tính phí và hậu quả không đóng phí phải được xác định theo loại hợp đồng cụ thể. Không lấy một quy tắc nhân thọ để tự động áp dụng cho bảo hiểm sức khỏe độc lập, bảo hiểm tài sản hay bảo hiểm nhóm.

Một yêu cầu thường gặp là: “Tôi đang đóng phí năm, nay muốn đóng hàng quý. Tiền đã chuyển rồi thì xử lý thế nào?”. Để trả lời, BA cần nối được bốn đối tượng khác nhau: **yêu cầu thay đổi**, **nghĩa vụ phí**, **nguồn tiền thực nhận** và **bản ghi phân bổ**. Chỉ sửa nhãn “năm” thành “quý” không giải quyết được ba đối tượng còn lại.

Về nền tảng pháp lý, Điều 37 khoản 1 Luật Kinh doanh bảo hiểm trong VBHN 31/VBHN-VPQH năm 2026 gắn cách đóng phí nhân thọ với thỏa thuận hợp đồng. Khoản 2 quy định thời gian gia hạn 60 ngày trong trường hợp đóng nhiều lần, đã đóng một hoặc một số kỳ nhưng không thể đóng phí tiếp theo. Không được biến một yêu cầu đổi lịch thành căn cứ tự đặt lại thời gian gia hạn hoặc miễn các điều kiện áp dụng. [Luật Kinh doanh bảo hiểm, Điều 37](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=21).

Ví dụ về sự phụ thuộc sản phẩm: mục 6 của quy trình nghiệp vụ đi kèm một bộ quy tắc Manulife áp dụng khi hợp đồng còn hiệu lực, sản phẩm đóng phí định kỳ có thời hạn đóng phí trên một năm; mục này yêu cầu có đề nghị bằng văn bản, công ty có cung cấp định kỳ được yêu cầu và bổ sung chênh lệch phí nếu có; thay đổi được ghi nhận qua xác nhận thay đổi hợp đồng. Đây là căn cứ minh họa để BA hỏi đúng điều kiện, không phải bộ quy tắc dùng chung cho mọi hợp đồng của doanh nghiệp hoặc toàn thị trường. [Quy trình sản phẩm, mục 6](https://www.manulife.com.vn/content/dam/insurance/vn/documents/ngan-hang/brochure/tcb-/Quy-tac-va-dieu-khoan-an-nhi-bao-phuc.pdf#page=18).

Trang dịch vụ Manulife cũng phân biệt cách tiếp nhận yêu cầu và có lưu ý riêng cho trường hợp nộp đơn giấy. Điều đó nhắc BA kiểm tra cả quy trình tiếp nhận đang áp dụng, không chỉ điều khoản sản phẩm. Không sao chép một yêu cầu về kênh hoặc thời điểm nộp của doanh nghiệp này sang luồng giả lập của doanh nghiệp khác. [Hướng dẫn thay đổi định kỳ nộp phí](https://www.manulife.com.vn/vi/dich-vu/cac-giao-dich-lien-quan-den-hop-dong-bao-hiem.html).

Từ phần tiếp theo, toàn bộ mã hợp đồng, số tiền, hệ số, ngày chuyển lịch, điều kiện chốt và tình huống đều là **giả lập phục vụ phân tích**. Đây là đề xuất cách đặc tả, không phải thông báo chính sách, báo giá hay kết luận pháp lý cho một hồ sơ thực tế. Khi triển khai, phải thay chúng bằng điều khoản và quy trình đã được người có thẩm quyền xác nhận.

## 2. Nhận diện đúng thay đổi trước khi đụng tới tiền

### 2.1. Năm khái niệm dễ bị dùng lẫn

| Khái niệm | Câu hỏi cần trả lời | Không đồng nhất với |
|---|---|---|
| Tần suất hoặc định kỳ đóng phí | Bao lâu phát sinh một lần phải đóng: năm, nửa năm, quý, tháng? | Kênh chuyển tiền |
| Phương thức thanh toán | Trả bằng chuyển khoản, thẻ, trích nợ hay hình thức nào được chấp nhận? | Quyền thay đổi lịch nghĩa vụ |
| Thời hạn đóng phí | Theo hợp đồng, phải đóng phí trong bao nhiêu năm hoặc tới mốc nào? | Độ dài một kỳ thu |
| Thời hạn bảo hiểm | Trách nhiệm bảo hiểm kéo dài tới thời điểm nào theo thỏa thuận? | Khoảng thời gian được “mua” bằng một lần chuyển tiền |
| Mức phí và cấu phần phí | Mỗi lần đến hạn phải đóng bao nhiêu cho sản phẩm chính, bổ trợ và khoản khác? | Chỉ một số tiền chung không có cấu phần |

Khách chuyển từ trích nợ hàng tháng sang chuyển khoản thủ công nhưng vẫn đóng phí tháng là **đổi cách thanh toán**, chưa chắc đổi tần suất. Ngược lại, khách muốn giữ trích nợ nhưng từ quý sang năm là đổi lịch nghĩa vụ và có thể kéo theo thay đổi phạm vi ủy quyền thu. Hai yêu cầu có thể đi cùng nhau, nhưng phải có kết quả riêng cho từng yêu cầu.

Đổi tần suất cũng không mặc nhiên đổi số tiền bảo hiểm. Nếu khách đồng thời giảm số tiền bảo hiểm để giảm phí, cần hai quyết định được liên kết nhưng không trộn lẫn: quyết định quyền lợi và quyết định lịch phí. Mức phí mới phụ thuộc cả hai thay đổi, trong khi ngày áp dụng của chúng có thể không giống nhau.

### 2.2. Dấu hiệu phải tách thành nghiệp vụ khác

- Hợp đồng đã chấm dứt hoặc mất hiệu lực theo quy tắc áp dụng: phải đánh giá quy trình khôi phục, không gọi đổi lịch để che mất giai đoạn gián đoạn.
- Khách yêu cầu dừng đóng phí nhưng giữ quyền lợi: có thể liên quan miễn đóng phí, quyền lựa chọn hợp đồng hoặc cơ chế tài khoản; không thể suy ra chỉ từ việc chọn kỳ năm.
- Khách muốn rút tiền đóng trước: cần quyết định hoàn hoặc rút đúng loại tiền, không để nút “đổi sang tháng” tự kích hoạt chi tiền.
- Sản phẩm chính đổi lịch được nhưng sản phẩm bổ trợ không cho đổi theo: phải giải quyết cấu trúc hợp đồng trước khi sinh số phải đóng.
- Khách chỉ xin lùi ngày đến hạn một lần: đây không nhất thiết là đổi tần suất dài hạn.

**Câu kiểm tra phạm vi:** sau khi thao tác thành công, cái gì thay đổi, cái gì giữ nguyên và bắt đầu từ khi nào? Nếu đặc tả chỉ trả lời được “định kỳ mới là quý”, phạm vi còn thiếu.

## 3. Chủ thể, thẩm quyền và bộ hồ sơ đầu vào

### 3.1. Không lấy người chuyển tiền làm người có quyền sửa hợp đồng

Bên mua bảo hiểm là chủ thể cần được xác minh cho yêu cầu thay đổi theo hợp đồng và quy trình áp dụng. Người được bảo hiểm là người có tính mạng hoặc sức khỏe được bảo hiểm; người thụ hưởng là người nhận quyền lợi theo căn cứ chỉ định và điều khoản. Một người có thể đồng thời giữ nhiều vai trò, nhưng hệ thống không được mặc định các vai trò luôn trùng nhau.

Người trả phí hộ có thể cung cấp bằng chứng giao dịch, nhưng việc họ đã chuyển tiền không tự trao quyền đổi tần suất, thay người thụ hưởng hoặc yêu cầu hoàn về tài khoản của họ. Đại lý tiếp nhận hồ sơ cũng không mặc nhiên là người có thẩm quyền chấp thuận. Nếu có đại diện hoặc ủy quyền hợp lệ, phải lưu phạm vi, thời hạn và căn cứ xác minh của sự đại diện đó.

### 3.2. Dữ liệu tối thiểu của yêu cầu

| Nhóm | Dữ liệu cần đặc tả | Lý do nghiệp vụ |
|---|---|---|
| Nhận diện | Mã yêu cầu, hợp đồng, người đề nghị, vai trò, kênh và bằng chứng xác thực | Phân biệt yêu cầu chính thức với câu hỏi tư vấn |
| Lựa chọn | Tần suất hiện tại, tần suất mong muốn, ngày mong muốn | Không dùng ngày khách mong muốn thay cho ngày được chấp thuận |
| Phạm vi | Sản phẩm chính, từng bổ trợ, từng người được bảo hiểm liên quan | Không bỏ sót khoản phí của người thứ hai |
| Căn cứ | Phiên bản điều khoản, quy tắc nghiệp vụ, biểu phí và người xác nhận | Giải thích tại sao chọn số tiền và ngày áp dụng |
| Lịch sử | Các kỳ đã đủ, kỳ còn thiếu, tiền đóng trước, khoản đảo và hoàn đang xử lý | Không tái sử dụng tiền đã dành cho nghĩa vụ khác |
| Đồng thời | Thay đổi quyền lợi, khôi phục, yêu cầu chi trả, lệnh thu tự động đang chạy | Nhận diện xung đột trước khi chốt |
| Chấp thuận | Phương án chuyển tiền cũ, tiền cần bổ sung, kết quả xác nhận của khách | Không tự chuyển tiền sang mục đích mới |
| Kết quả | Quyết định, ngày hiệu lực, tài liệu xác nhận và lịch mới | Cung cấp đầu ra có thể đối chiếu |

Đầu vào “đã đóng 8 triệu” chưa đủ. Cần biết 8 triệu đã được xác minh thực nhận chưa, nằm ở nguồn nào, đang phân bổ cho kỳ nào, có khoản hoàn hoặc thu hồi nào liên quan không, và có được phép dùng vào phương án mới không. Số dư hiển thị không thay thế chuỗi bằng chứng này.

Với hồ sơ bổ sung, cập nhật vào cùng yêu cầu và cùng phiên bản đánh giá còn hiệu lực. Nếu bổ sung làm thay đổi lựa chọn của khách, phải ghi nhận phương án mới và việc thay thế phương án trước; không coi một bản chụp chứng từ gửi thêm là một giao dịch tiền mới.

## 4. Ngày áp dụng và phiên bản lịch: trục chính của chuyển đổi

### 4.1. Phân biệt ít nhất năm mốc

| Mốc | Ý nghĩa | Ví dụ giả lập |
|---|---|---|
| Ngày tiếp nhận | Doanh nghiệp nhận đề nghị | 18/09/2026 |
| Ngày đủ hồ sơ | Có đủ dữ kiện để ra quyết định | 22/09/2026 |
| Ngày chấp thuận | Người có thẩm quyền duyệt phương án | 28/09/2026 |
| Ngày có hiệu lực của thay đổi | Lịch mới bắt đầu được áp dụng theo xác nhận | 01/10/2026 |
| Thời điểm hệ thống ghi nhận | Kết quả được lưu và các hệ thống liên quan xử lý | Có thể khác mốc hiệu lực nếu có sự cố |

Trong ví dụ, việc tiếp nhận ngày 18/09 không làm lịch quý áp dụng từ ngày đó. Việc được duyệt ngày 28/09 cũng không tự thay thế ngày 01/10 đã được ghi nhận trong phương án. Nếu ghi nhận kỹ thuật trễ, phải bảo toàn cả thời điểm hiệu lực và thời điểm xử lý, không sửa dấu thời gian để làm như chưa từng có chậm trễ.

BA cần quy định **ranh giới chuyển lịch**: kỳ nào là kỳ cuối cùng thuộc lịch cũ, kỳ nào là kỳ đầu tiên thuộc lịch mới, nghĩa vụ nào bị thay thế và nghĩa vụ nào giữ nguyên. Dùng mô hình khoảng thời gian không chồng lấn giúp kiểm tra dễ hơn, chẳng hạn kỳ quý đầu thuộc khoảng từ 01/10/2026 đến trước 01/01/2027 trong ca giả lập. Cách biểu diễn ngày cụ thể vẫn phải khớp điều khoản và tài liệu khách hàng.

### 4.2. Không sửa lịch sử bằng một trường “tần suất hiện tại”

Tối thiểu phải truy lại được:

1. Lịch trước thay đổi và thời gian áp dụng của nó.
2. Phương án đề nghị, phiên bản đã được duyệt và các điều kiện cần đáp ứng.
3. Lịch sau thay đổi, từng nghĩa vụ mới và quan hệ thay thế nghĩa vụ cũ.
4. Các phân bổ trước và sau, kèm nguồn tiền và lý do điều chỉnh.
5. Xác nhận đã gửi khách và bằng chứng bàn giao sang thu phí, quản lý hợp đồng, giải quyết quyền lợi.

Nếu chỉ lưu giá trị mới, một nhân viên tra cứu sự kiện xảy ra trước ngày chuyển sẽ thấy kỳ quý hiện tại và có thể kết luận sai rằng khách còn thiếu hoặc đã đóng đủ tại thời điểm cũ. Giữ phiên bản không chỉ để kiểm toán kế toán; đó còn là đầu vào xác định tình trạng hợp đồng đúng thời điểm.

### 4.3. Thay đổi có điều kiện khác thay đổi đã có hiệu lực

Một phê duyệt có thể yêu cầu khách bổ sung phí trước một mốc xác định. Trong trường hợp đó cần trạng thái thể hiện rõ **đã duyệt phương án nhưng chưa đủ điều kiện thực hiện**. Không gửi xác nhận “đã đổi thành công” chỉ vì chữ ký phê duyệt đã có; cũng không tự hủy lịch cũ khi điều kiện chưa hoàn tất.

Phải chỉ rõ ai quyết định khi thiếu tiền, khi tiền đến sau mốc, hoặc khi bằng chứng giao dịch đang được xác minh. Không để hệ thống tùy ý lấy ngày chuyển tiền trên ảnh chụp làm ngày doanh nghiệp thực nhận. Cũng không yêu cầu khách nộp lại chỉ vì bộ phận phân bổ chưa xử lý được một khoản tiền đã được xác nhận hợp lệ.

## 5. Tính lại nghĩa vụ phí: không có phép chia mặc định

### 5.1. Vì sao phí quý không nhất thiết bằng phí năm chia bốn?

Biểu phí theo tần suất có thể có hệ số riêng; cấu phần chính và bổ trợ có thể được tính khác nhau. Ngoài ra có thể có tuổi tính phí, mức bảo vệ, phụ phí, quy tắc làm tròn hoặc thay đổi sản phẩm đã được phê duyệt. BA không tự thiết kế mức phí mới mà phải chỉ ra **đầu vào tính phí, phiên bản biểu phí và kết quả đã được chấp thuận**.

Công thức mô tả cấu trúc, không phải công thức báo giá chung:

```text
Phí một kỳ mới
= Tổng các cấu phần phí áp dụng cho kỳ đó
+ Các khoản điều chỉnh có căn cứ
- Các khoản giảm có căn cứ

Số khách cần nộp bổ sung cho phương án
= Phần nghĩa vụ phải hoàn tất theo phương án
- Nguồn tiền được phép và thực sự sẵn sàng phân bổ cho phần đó
```

Nếu phép tính thứ hai cho giá trị âm, cần diễn giải là có tiền còn lại cần xử lý theo chỉ dẫn, không tạo “khoản phải nộp âm”. Nếu nguồn chưa xác minh hoặc đang giữ cho yêu cầu hoàn khác, không đưa vào số sẵn sàng sử dụng.

### 5.2. Bảng phí giả lập để nhìn thấy tác động

Giả sử sản phẩm học tập `LP-FREQ` có cấu phần sau, đã được bộ phận nghiệp vụ xác nhận cho cùng mức bảo vệ và cùng thời điểm tính:

| Cấu phần | Định kỳ năm | Định kỳ quý, mỗi kỳ | Tổng bốn kỳ quý |
|---|---:|---:|---:|
| Sản phẩm chính | 20.400.000 | 5.400.000 | 21.600.000 |
| Sản phẩm bổ trợ sức khỏe | 3.600.000 | 900.000 | 3.600.000 |
| Tổng | 24.000.000 | 6.300.000 | 25.200.000 |

Chia 24.000.000 cho bốn được 6.000.000, nhưng kết quả đúng theo **dữ kiện giả lập** là 6.300.000 một kỳ. Tổng phí bốn kỳ cao hơn phí năm 1.200.000. Số chênh lệch này cần được giải thích trong phương án, không gọi nhầm là phí xử lý thay đổi hay tiền phạt nếu không có căn cứ cho tên gọi đó.

Đây cũng không phải phép tính theo số ngày bảo hiểm đã trôi qua. Nếu hợp đồng chỉ cho đổi từ ngày kỷ niệm, không tự tính hoàn phần ngày còn lại của phí năm để chuyển giữa kỳ. Nếu sản phẩm có phép tính chuyển tiếp giữa kỳ, phải có công thức và căn cứ riêng cho đúng sản phẩm, không suy ra từ bảng trên.

### 5.3. Các câu hỏi bắt buộc với bảng tính phí

- Dùng mức bảo vệ trước hay sau một thay đổi quyền lợi đang chờ?
- Mỗi bổ trợ có chung lịch với sản phẩm chính không? Nếu không, hệ thống trình bày và thu tiền thế nào?
- Hệ số tần suất áp dụng ở cấp cấu phần hay trên tổng phí? Làm tròn ở bước nào?
- Kỳ đầu ngắn hoặc dài hơn bình thường có được sản phẩm cho phép không?
- Có khoản thiếu trước ngày chuyển phải hoàn tất riêng không? Khoản đó có được giữ nguyên ngày đến hạn không?
- Phương án tính còn hiệu lực tới khi nào, và khi đầu vào đổi thì cần tính lại hay chỉ xác nhận lại?

Bảng so sánh phải dùng cùng phạm vi. Không so phí năm của sản phẩm chính với phí quý đã cộng thêm bổ trợ, rồi kết luận khách đang chịu hệ số tần suất quá cao. Chênh lệch không giải thích được là tín hiệu dừng chốt phương án, không phải lý do làm tròn cho vừa số tiền khách đã nộp.

## 6. Bản đồ chuyển từ lịch cũ sang lịch mới

### 6.1. Phân nhóm trước khi quyết định đảo phân bổ

| Đối tượng tại thời điểm chuyển | Cách phân tích | Hành động không được mặc định |
|---|---|---|
| Kỳ cũ đã hoàn tất, nằm hoàn toàn trước ngày chuyển | Thường giữ nguyên trong phương án chuyển từ kỳ sau | Đảo toàn bộ lịch sử để làm đẹp số dư |
| Nghĩa vụ cũ cho giai đoạn tương lai bị lịch mới thay thế | Xác định quan hệ thay thế và tiền đang phân bổ | Xóa nghĩa vụ và mất dấu số tiền đã phân bổ |
| Kỳ cũ còn thiếu trước ngày chuyển | Xử lý theo điều kiện được duyệt | Tự xóa thiếu vì phí kỳ mới nhỏ hơn |
| Tiền đóng trước chưa phân bổ | Kiểm tra nguồn, chỉ dẫn, hạn chế và thứ tự sử dụng | Tự chia đều vào toàn bộ các kỳ mới |
| Tiền đã phân bổ cho kỳ bị thay thế | Lập kế hoạch đảo và tái phân bổ có liên kết | Ghi thêm phân bổ mới mà vẫn giữ phân bổ cũ hoạt động |
| Tiền hoàn hoặc ngân hàng thu hồi đang xử lý | Xác định phần nguồn thực sự còn dùng được | Dùng lại tiền đang giữ cho lệnh hoàn |
| Lệnh thu đang chờ kết quả | Tra cứu kết quả và điều phối theo trạng thái thực | Coi hủy lịch thu là tiền chắc chắn chưa bị trích |
| Hồ sơ chi trả đang xét | Bàn giao dữ kiện thời điểm và căn cứ hợp đồng | Tự quyết định quyền lợi từ số dư màn hình thu phí |

Không phải mọi lần đổi tần suất đều cần đảo tiền. Nếu toàn bộ kỳ cũ đã kết thúc và chưa có phân bổ nào vào kỳ bị thay thế, có thể chỉ cần thay nghĩa vụ tương lai. Đảo phân bổ không phải “thủ tục bắt buộc cho đủ luồng”; nó chỉ được thực hiện trên phần thật sự cần chuyển.

### 6.2. Bảng ánh xạ đủ để bàn giao

Mỗi dòng chuyển tiếp nên trả lời: nghĩa vụ cũ nào, bị giữ hay thay thế, vì sao, bởi nghĩa vụ mới nào, tiền từ đâu và ai đã chấp thuận. Một nghĩa vụ năm có thể ánh xạ tới bốn nghĩa vụ quý, nhưng điều đó không có nghĩa tất cả bốn nghĩa vụ quý đều đã đến hạn hoặc đã được thanh toán.

Trong ca `LP-FREQ`, nghĩa vụ năm `O-NAM-27` trị giá 24.000.000 được thay thế bởi bốn kỳ `O-Q1` đến `O-Q4`, mỗi kỳ 6.300.000 theo biểu phí mới. Không ép tổng nghĩa vụ mới bằng nghĩa vụ cũ để đáp ứng một kiểm tra kế toán sai. **Bất biến về tiền** yêu cầu tiền không tự tăng giảm; **nghĩa vụ** có thể đổi giá trị khi có thay đổi được duyệt và được giải thích.

Nếu đổi từ quý sang năm sau khi đã đóng một hoặc hai quý, không cộng các số tiền cũ rồi mặc định phần thiếu là phí năm trừ tổng đã đóng. Trước hết cần biết sản phẩm cho đổi ở mốc nào, phần thời gian nào được thay thế và có được chuyển phần phí đã hoàn tất hay không. Mọi phép bù trừ phải đi sau quyết định về phạm vi, không đi trước.

## 7. Kiểm soát nguồn tiền khi đảo và phân bổ lại

### 7.1. Ba hành động khác nhau

**Đảo phân bổ** làm giảm hoặc hủy tác dụng của một liên kết giữa nguồn tiền và nghĩa vụ, có lưu căn cứ. Nó không tự đưa tiền ra khỏi doanh nghiệp và không tự tạo ra tiền mới. **Phân bổ lại** dùng phần nguồn hợp lệ để hoàn tất một nghĩa vụ khác theo phương án được duyệt. **Hoàn tiền** là dòng tiền ra, cần đối tượng nhận, thẩm quyền, điều kiện và đối soát riêng.

Một khoản chuyển 8.000.000 không được biến thành hai khoản thu 8.000.000 chỉ vì đã qua hai lịch phí. Trong báo cáo, tổng các bút toán phân bổ dương có thể lớn hơn số tiền nhận nếu có vòng đảo và phân bổ lại; phải xem cả bút toán đảo để ra **phân bổ ròng còn hiệu lực**.

### 7.2. Các bất biến nên được viết bằng ngôn ngữ nghiệp vụ

Đối với một nguồn đã xác minh, ở mỗi trạng thái đã chốt:

```text
Tổng tiền gốc đã thực nhận của nguồn
= Phân bổ ròng còn hiệu lực
+ Tiền chưa phân bổ còn tại doanh nghiệp
+ Tiền đã hoàn thành công
+ Tiền đã bị thu hồi ra khỏi doanh nghiệp có xác nhận
```

Công thức dùng **tiền gốc thực nhận trước các dòng tiền ra**, không dùng số tiền thực nhận ròng rồi cộng dòng tiền ra một lần nữa. Trong phạm vi này các thành phần phải không chồng lấn; mỗi dòng tiền ra chỉ ghi một lần dù nhận nhiều bản tin xác nhận. Một khoản giữ chỗ phục vụ xử lý là phần bị hạn chế sử dụng trong số tiền còn tại doanh nghiệp, không cộng thêm vào vế phải như một khoản tiền mới.

Các kiểm tra khác:

- Một phần nguồn không vừa đang phân bổ cho lịch cũ vừa đang phân bổ cho lịch mới.
- Một nghĩa vụ bị thay thế không tiếp tục tạo yêu cầu thu đang có hiệu lực.
- Phần chuyển sang lịch mới không vượt phần nguồn đã được giải phóng hợp lệ.
- Không có số tiền âm bị che bằng cách tăng giảm nghĩa vụ khác.
- Từng cấu phần phí còn đủ thông tin nguồn, không chỉ đối soát đúng một tổng hợp đồng.
- Tất cả các khoản thiếu và tiền còn lại đều có cách xử lý, không biến mất sau nút hoàn tất.

### 7.3. Điều chỉnh dở dang phải là trạng thái nhìn thấy được

Khi đã đảo lịch cũ nhưng chưa ghi xong lịch mới, báo cáo trung gian có thể thấy phân bổ bằng không. Không được dùng trạng thái trung gian ấy để tự gửi cảnh báo khách chưa đóng phí hoặc tự quyết định chấm dứt hợp đồng. Cần một trạng thái nghiệp vụ rõ ràng như **đang chuyển phân bổ theo yêu cầu đã duyệt**, có danh sách công việc chưa hoàn tất và người chịu trách nhiệm.

BA không cần áp đặt một công nghệ giao dịch cụ thể, nhưng phải đòi hỏi kết quả có kiểm soát: hoặc hoàn tất đủ các tác động cần thiết, hoặc giữ hồ sơ ngoại lệ có thể phục hồi và không phát sinh kết luận sai. Nếu đã có thay đổi bên ngoài như lệnh chi tiền, không thể gọi “rollback” chung chung để giả định mọi thứ tự trở về ban đầu.

## 8. Luồng nghiệp vụ từ tiếp nhận đến đối soát sau chuyển

```mermaid
flowchart TD
    A[Tiếp nhận yêu cầu đổi tần suất] --> B[Xác minh chủ thể và phạm vi]
    B --> C{Đủ điều kiện xem xét?}
    C -- Không --> D[Thông báo từ chối hoặc cần bổ sung]
    C -- Có --> E[Chụp căn cứ lịch và nguồn tiền]
    E --> F[Tính phí và lập bản đồ chuyển tiếp]
    F --> G[Giải thích chênh lệch và lấy xác nhận]
    G --> H{Phương án được duyệt và đủ điều kiện?}
    H -- Chưa --> I[Giữ trạng thái chờ có người xử lý]
    H -- Có --> J[Kiểm tra thay đổi đồng thời trước chốt]
    J --> K{Dữ liệu nền còn khớp?}
    K -- Không --> F
    K -- Có --> L[Chốt phiên bản lịch mới đúng ngày hiệu lực]
    L --> M[Đảo phần phân bổ cần chuyển và phân bổ lại]
    M --> N[Đối soát tiền và từng nghĩa vụ]
    N --> O{Đủ mọi đầu ra?}
    O -- Không --> P[Hồ sơ ngoại lệ và phục hồi có kiểm soát]
    O -- Có --> Q[Xác nhận khách và bàn giao các hệ thống]
    Q --> R[Theo dõi tiền đến muộn và lệnh thu cũ]
```

Sơ đồ có nhánh quay lại vì phương án tính trên dữ liệu cũ có thể không còn đúng lúc chốt. Chẳng hạn sau khi lập phương án, một khoản tiền đã bị ngân hàng thu hồi hoặc khách đã đổi quyền lợi. Bắt khách ký lại mọi thứ không phải phản ứng duy nhất; cần xác định chính xác dữ kiện nào đổi, phương án nào bị ảnh hưởng và sự xác nhận nào cần lấy lại.

Các cổng kiểm soát và đầu ra nên được quy định như sau:

| Cổng | Cần xác nhận điều gì? | Đầu ra kiểm chứng được |
|---|---|---|
| Tiếp nhận | Đúng hợp đồng, đúng người hoặc đại diện hợp lệ | Hồ sơ có mã, chủ thể và mục đích rõ |
| Đánh giá | Đúng sản phẩm, lịch, phiên bản và điều kiện | Kết quả đủ hoặc thiếu điều kiện có lý do |
| Lập phương án | Đúng số phí, số tiền chuyển được, phần phải bổ sung | Bảng cũ–mới và giải thích chênh lệch |
| Duyệt | Có thẩm quyền, khách hiểu phương án, điều kiện còn đáp ứng | Quyết định và tài liệu xác nhận phù hợp |
| Thực hiện | Không có thay đổi nền làm phương án hết hiệu lực | Lịch và phân bổ có quan hệ thay thế rõ |
| Đối soát | Tiền, nghĩa vụ, thu tự động và thông báo khớp nhau | Biên bản kết quả hoặc hồ sơ ngoại lệ |
| Sau chuyển | Tiền muộn và phản hồi trễ không tái mở lịch cũ | Theo dõi xử lý tới kết quả cuối |

## 9. Ví dụ hoàn chỉnh: từ phí năm sang phí quý khi đã nộp một phần

### 9.1. Dữ kiện và quy tắc của ca giả lập

Hợp đồng `FREQ-204` có bà Hạnh là **bên mua bảo hiểm**, ông Minh là **người được bảo hiểm** của sản phẩm chính và bổ trợ sức khỏe. Người thụ hưởng quyền lợi tử vong là con của hai người; vai trò này không trao cho người con quyền thực hiện yêu cầu đổi lịch phí. Tất cả nhân vật và mã hồ sơ đều giả lập.

Hợp đồng đã hoàn tất các nghĩa vụ tới hết ngày 30/09/2026. Bà Hạnh muốn chuyển từ năm sang quý bắt đầu ngày 01/10/2026, không đổi quyền lợi, người được bảo hiểm, người thụ hưởng, ngày kỷ niệm hay năm giới hạn quyền lợi. Bộ quy tắc học tập cho phép đổi ở mốc này khi phương án được duyệt và đủ phí kỳ quý đầu trước ngày áp dụng.

| Dữ kiện | Giá trị giả lập |
|---|---|
| Yêu cầu | `CR-F204`, tiếp nhận 18/09/2026, đủ hồ sơ 22/09/2026 |
| Lịch cũ | `S11`, phí năm; nghĩa vụ tương lai `O-NAM-27` 24.000.000 đến hạn 01/10/2026 |
| Biểu phí mới | `T2026-Q`, quý: chính 5.400.000, bổ trợ 900.000, tổng 6.300.000 |
| Nguồn tiền `R1` | 5.000.000 thực nhận, xác minh ngày 24/09/2026 |
| Nguồn tiền `R2` | 3.000.000 thực nhận, xác minh ngày 25/09/2026 |
| Phân bổ trước chuyển | Cả 8.000.000 đã được gắn một phần vào cấu phần chính của `O-NAM-27` |
| Quyết định | Phương án được duyệt 28/09/2026, hiệu lực 01/10/2026 |
| Chỉ dẫn sử dụng tiền | Chuyển tiền vào kỳ quý đầu, giữ số còn lại chờ chỉ dẫn; chưa hoàn hoặc đóng trước kỳ sau |
| Giả định nguồn | Không có thu hồi, hoàn, tranh chấp nguồn hoặc giữ tiền cho giao dịch khác |
| Thu tự động | Có lịch thu cũ tham chiếu `O-NAM-27`, chưa gửi lệnh ra đối tác |

Tần suất quý làm phát sinh các mốc đến hạn mới vào 01/10/2026, 01/01/2027, 01/04/2027 và 01/07/2027. Trong ca này chỉ kỳ đầu được xử lý thanh toán tại thời điểm chuyển. Những kỳ sau được tạo theo quy tắc sinh lịch của sản phẩm, không được đánh dấu đủ phí từ việc đã lập danh sách ngày đến hạn.

### 9.2. Trước chuyển: số thiếu thuộc lịch nào?

Theo `S11`, nghĩa vụ năm 24.000.000 đang có 8.000.000 phân bổ, còn thiếu 16.000.000. Đây là trạng thái của **nghĩa vụ tương lai theo lịch cũ**, chưa phải kết luận cuối cùng rằng khách phải bổ sung 16.000.000 để thực hiện phương án quý đã được duyệt.

Theo phương án mới, kỳ đầu cần 6.300.000. Nguồn dùng được là 8.000.000, nên không cần nộp thêm cho kỳ đầu; còn 1.700.000 cần giữ chờ chỉ dẫn. Không thông báo “miễn 17.700.000 phí” bằng cách lấy 24.000.000 trừ 6.300.000, vì nghĩa vụ năm được thay thế bằng lịch mới gồm các kỳ tương lai chứ không phải bị giảm một cách vô điều kiện.

Bản đồ nghĩa vụ:

| Nghĩa vụ | Trạng thái trước | Kết quả sau chuyển |
|---|---|---|
| Các kỳ kết thúc trước 01/10/2026 | Đã hoàn tất | Giữ nguyên, không đảo |
| `O-NAM-27` theo `S11` | 24.000.000, đã gắn 8.000.000 | Bị thay thế, không còn quyền phát lệnh thu |
| `O-Q1` theo `S12` | Chưa có hiệu lực | 6.300.000, đủ sau khi chuyển phân bổ |
| `O-Q2`, `O-Q3`, `O-Q4` | Nghĩa vụ quý tương lai | Mỗi kỳ 6.300.000; chưa được thanh toán |

### 9.3. Thực hiện và đối soát nguồn tiền

Đến ngày có hiệu lực, bộ phận thực hiện xác nhận phương án không thay đổi, nguồn `R1`, `R2` còn hợp lệ và lịch thu năm chưa được gửi đi. Sau đó thay thế lịch và chuyển đúng các phân bổ liên quan, có mã giao dịch điều chỉnh `ADJ-F204`.

| Bước đã chốt | Phân bổ ròng vào năm | Phân bổ ròng vào quý đầu | Chưa phân bổ | Tiền đã hoàn/thu hồi |
|---|---:|---:|---:|---:|
| Trước chuyển | 8.000.000 | 0 | 0 | 0 |
| Đảo phần gắn vào nghĩa vụ bị thay thế | 0 | 0 | 8.000.000 | 0 |
| Phân bổ lại vào kỳ quý đầu | 0 | 6.300.000 | 1.700.000 | 0 |
| Hoàn tất đối soát phương án | 0 | 6.300.000 | 1.700.000 | 0 |

Dòng trung gian không được diễn giải thành khách chưa từng đóng tiền. Trong thời gian xử lý, hồ sơ có nhãn chuyển phân bổ và cơ chế ngăn thông báo sai. Kết quả sau cùng theo từng nguồn là:

| Nguồn | Thực nhận | Phí chính `O-Q1` | Phí bổ trợ `O-Q1` | Còn chưa phân bổ |
|---|---:|---:|---:|---:|
| `R1` | 5.000.000 | 5.000.000 | 0 | 0 |
| `R2` | 3.000.000 | 400.000 | 900.000 | 1.700.000 |
| Tổng | 8.000.000 | 5.400.000 | 900.000 | 1.700.000 |

Kiểm tra tổng nguồn: **8.000.000 = 5.400.000 + 900.000 + 1.700.000**. Kiểm tra kỳ đầu: **6.300.000 = 5.400.000 + 900.000**. Không có khoản tiền mới phát sinh, không có hoàn tiền, và không có phần tiền nào còn hoạt động đồng thời ở nghĩa vụ năm.

Nếu báo cáo cộng các phân bổ dương cũ và mới, nó sẽ thấy 14.300.000. Báo cáo đúng phải trừ 8.000.000 đã đảo, cho phân bổ ròng 6.300.000. Cần trình bày rõ loại số liệu đang hiển thị để vận hành không hiểu nhầm rằng khách đã chuyển 14.300.000.

### 9.4. Ba quyết định thiết kế và lý do

1. **Giữ lịch sử `S11`, tạo `S12` thay vì sửa trực tiếp một lịch duy nhất.** Lý do: còn phải giải thích trạng thái trước ngày chuyển, liên kết các thông báo cũ và phục vụ tra cứu sự kiện bảo hiểm theo thời điểm. Trạng thái bị thay thế khác với việc xóa hồ sơ.
2. **Chuyển theo nguồn và cấu phần, không chỉ chuyển tổng 6.300.000.** Lý do: nếu `R2` bị thu hồi sau này, doanh nghiệp biết đúng phần phí chính 400.000, phí bổ trợ 900.000 và tiền chờ 1.700.000 bị ảnh hưởng. Một tổng chung không đủ để khôi phục chuỗi bằng chứng.
3. **Giữ 1.700.000 chờ chỉ dẫn, không tự hoàn hoặc chia sang kỳ sau.** Lý do: tiền còn tại doanh nghiệp chưa đồng nghĩa khách đồng ý với mọi cách sử dụng. Hoàn tiền và đóng trước kỳ sau có điều kiện riêng, còn quyết định đổi lịch chỉ chấp thuận phương án đã mô tả.

Ngoài ba quyết định này, lịch thu năm phải được hủy hiệu lực trước khi lịch thu quý được cho phép thực hiện. Ca đang giả định chưa gửi lệnh ra đối tác; nếu thực tế đã gửi, cần chuyển sang nhánh xử lý lệnh đang chạy chứ không khẳng định việc thu cũ đã bị ngăn chắc chắn.

### 9.5. Ngoại lệ độc lập: nguồn thứ hai chưa được xác minh

Xét **nhánh thay thế** của ca, không cộng dồn vào kết quả thành công: `R1` 5.000.000 đã được xác minh nhưng `R2` 3.000.000 mới có ảnh chụp, chưa xác nhận thực nhận. Đến mốc quyết định, nguồn chắc chắn dùng được mới là 5.000.000, còn thiếu **1.300.000** để đáp ứng 6.300.000 của kỳ quý đầu.

Không có 1.700.000 tiền dư trong nhánh này. Không chốt chuyển thành công dựa trên ảnh chụp, nhưng cũng không tự kết luận khách chưa thanh toán hoặc yêu cầu chuyển lại 3.000.000 khi đang có dấu hiệu một khoản tiền trên đường cần tra soát. Hồ sơ phải được xử lý theo điều kiện và thẩm quyền của phương án giả lập: tiếp tục xác minh, thông báo rõ trạng thái, xác định phương án có được gia hạn hay phải đánh giá lại; chưa tự đưa lịch mới vào hiệu lực khi chưa đáp ứng điều kiện đã đặt ra.

Nếu sau đó xác minh đủ `R2`, kết quả phải được đánh giá lại tại mốc và quy tắc được chấp thuận. Không tự ghi lùi ngày nhận tiền, cũng không áp dụng kết quả của nhánh thành công vào khoảng thời gian chưa đủ căn cứ.

### 9.6. Bản ghi kết quả để khách và bộ phận khác hiểu giống nhau

```text
Yêu cầu: CR-F204; điều chỉnh: ADJ-F204
Lịch cũ: S11; nghĩa vụ năm O-NAM-27 được thay thế
Lịch mới: S12; hiệu lực theo xác nhận từ 01/10/2026
Kỳ quý đầu: O-Q1 = 6.300.000; đã phân bổ đủ
Nguồn sử dụng: R1 5.000.000 + R2 1.300.000
Tiền còn chờ chỉ dẫn: R2 1.700.000
Kỳ kế tiếp: 01/01/2027, 6.300.000 theo phạm vi giả lập hiện tại
Lịch thu năm: đã hủy hiệu lực, chưa có lệnh ngoài doanh nghiệp
Quyền lợi, năm giới hạn, người được bảo hiểm: không đổi trong yêu cầu này
Kết quả: đủ các đầu ra chuyển lịch; tài liệu xác nhận đã được liên kết
```

Đây là nội dung minh họa cho bản ghi nghiệp vụ, không phải biên lai ngân hàng hoặc chứng nhận độc lập về mọi quyền lợi bảo hiểm. Khi trao đổi với bên mua, cần giải thích riêng tổng bốn kỳ quý 25.200.000 so với phí năm 24.000.000 theo bảng giả lập, tránh để khách hiểu chỉ chia nhỏ cùng một số tiền năm.

## 10. Ngoại lệ và giao dịch đến không đúng thứ tự

| Tình huống | Quyết định cần có | Kiểm soát phân bổ và lịch |
|---|---|---|
| Cùng yêu cầu gửi qua ứng dụng và đại lý | Xác định cùng ý định và cùng hồ sơ | Liên kết bản trùng; không tạo hai lần đổi lịch |
| Khách đổi ý trước khi thực hiện | Xác nhận yêu cầu rút hoặc thay thế phương án | Không thực hiện phương án cũ chỉ vì đã có phê duyệt |
| Khách đổi ý sau khi lịch mới có hiệu lực | Xử lý yêu cầu thay đổi tiếp theo | Không xóa ngược giao dịch đã chốt như chưa từng xảy ra |
| Tiền đến muộn mang mã nghĩa vụ năm cũ | Xác minh nguồn và mục đích hiện tại | Không tự kích hoạt lại nghĩa vụ đã bị thay thế |
| Lệnh trích nợ năm đã gửi nhưng chưa có kết quả | Theo dõi hủy nếu hỗ trợ và kết quả thực tế | Không vừa thu quý mới vừa bỏ quên lệnh năm đang chạy |
| Lệnh cũ báo thành công sau khi đổi lịch | Đối soát dòng tiền thật và tổng khách đã trả | Xử lý tiền còn lại theo chỉ dẫn, không phân bổ vào lịch cũ |
| Phản hồi thành công của cùng giao dịch gửi lại | Nhận diện một dòng tiền được thông báo nhiều lần | Không tạo thêm nguồn hoặc phân bổ lặp |
| Đã đảo phân bổ nhưng ghi lịch mới gặp lỗi | Phục hồi theo kế hoạch có mã điều chỉnh | Gắn trạng thái dở dang, không gửi kết luận nợ sai |
| Một nguồn bị ngân hàng thu hồi sau chuyển | Xác minh phần nguồn và nghĩa vụ chịu tác động | Không sửa mất dấu những xác nhận đã phát hành |
| Có phí thiếu từ kỳ trước không thuộc phạm vi chuyển | Xác định cách xử lý theo phương án duyệt | Không dùng số dư kỳ mới che mất khoản thiếu cũ |
| Quyền lợi miễn đóng phí đang được xét | Xác định phạm vi, kỳ phí và thời điểm liên quan | Không coi đổi tần suất là căn cứ bác hoặc chấp thuận miễn phí |
| Bổ trợ có lịch hoặc ngày tái tục khác | Kiểm tra tính tương thích từng cấu phần | Không tự kéo dài bảo hiểm bổ trợ theo lịch phí chính |

Với tiền đến muộn, mã tham chiếu cũ vẫn là bằng chứng truy vết, không phải mệnh lệnh bắt buộc phân bổ. Ví dụ độc lập: sau khi kỳ quý đầu đã đủ, có thêm 500.000 được xác minh và tham chiếu nghĩa vụ năm cũ. Khoản này cần được phân loại, kiểm tra chỉ dẫn và xử lý theo lịch đang áp dụng; không dùng để “hoàn tất một phần” nghĩa vụ năm đã bị thay thế.

Nếu khách đề nghị dùng tiền còn lại cho kỳ sau, cần kiểm tra quy tắc đóng trước và thông báo rõ tiền đang được giữ hay đã được phân bổ hợp lệ. Cụm từ “đã đóng phí đến ngày…” chỉ được sử dụng khi đáp ứng cách xác định của sản phẩm; không suy từ tổng số dư chia cho phí tháng.

Mỗi ngoại lệ phải có người xử lý, bằng chứng cần bổ sung, điều kiện kết thúc và hạn phản hồi theo quy trình đã được duyệt. Một hàng “chờ xử lý thủ công” không có các yếu tố này chỉ chuyển rủi ro từ hệ thống sang con người, không giải quyết được rủi ro.

## 11. Ranh giới với hiệu lực và giải quyết quyền lợi bảo hiểm

Đổi lịch thu không cho phép BA thu phí tự quyết định hợp đồng có hiệu lực tại mọi thời điểm. Cần bàn giao đúng căn cứ, còn kết luận quyền lợi phải dựa trên điều khoản, phiên bản hợp đồng có hiệu lực tại ngày sự kiện và bằng chứng liên quan. Trạng thái ghi nhận tiền hôm nay không thay thế toàn bộ lịch sử.

Trong một ví dụ **độc lập** về bổ trợ hoàn trả chi phí y tế, giả sử năm giới hạn quyền lợi vẫn từ 01/10/2026 đến 30/09/2027, hạn mức 100.000.000; mỗi sự kiện có mức khấu trừ 2.000.000. Đổi phí từ năm sang quý ngày 01/10 không làm hạn mức 100.000.000 được khởi tạo lại mỗi quý. Việc chia nhiều lần thu tiền không chia hoặc nhân số lần quyền lợi trừ khi điều khoản thực sự quy định như vậy.

Giả sử theo đúng phạm vi giả lập đã kiểm tra, hồ sơ `CL-A` của một sự kiện đã được chấp nhận và trả 30.000.000. Hồ sơ `CL-B` là sự kiện độc lập khác trong cùng năm giới hạn, chi phí hợp lệ 82.000.000, chưa trừ khấu trừ, không có giới hạn con, đồng chi trả hay điều chỉnh khác. Khi đó phần sau khấu trừ là 80.000.000 nhưng hạn mức năm còn lại là 70.000.000; số xét trả không vượt **70.000.000** theo các giả định này.

Nếu khách chỉ bổ sung hóa đơn cho `CL-A`, phải xác định đó là bổ sung cùng sự kiện, đánh giá thêm phần chi phí hợp lệ và phần đã trả, không cấp lại hạn mức hoặc tự áp khấu trừ như một sự kiện hoàn toàn mới. Nếu cùng hồ sơ được nộp hai lần, xử lý bản trùng thay vì trả hai lần. Khi có nhiều hồ sơ cùng dùng một hạn mức, cần kiểm soát phần đã trả và phần đã giữ để tránh mỗi nhân viên đều nhìn thấy cùng một số dư 70.000.000 và sử dụng vượt tổng.

Các số liệu quyền lợi ở trên không cộng vào ca `FREQ-204`; chúng minh họa một ranh giới kiểm soát. Thông tin cần chuyển cho giải quyết quyền lợi gồm phiên bản hợp đồng, ngày sự kiện, phiên bản lịch phí, nguồn và phân bổ liên quan, trạng thái thay đổi đang dở dang nếu có. Không đưa kết luận “không được bảo hiểm vì màn hình đang bằng 0” từ bước đảo phân bổ sang kết quả chi trả.

## 12. Quy tắc nghiệp vụ và tiêu chí chấp nhận

Những quy tắc sau là ví dụ đặc tả cho bài học, cần được điều chỉnh theo sản phẩm thật. Một tiêu chí tốt không chỉ xác nhận con số hiển thị mà còn kiểm tra nghĩa vụ bị thay thế, bằng chứng chuyển tiền và tác động ngoài màn hình.

**AC1 — Đúng quyền yêu cầu**

- Given: người gửi tiền không phải bên mua và chưa có căn cứ đại diện hợp lệ.
- When: người này đề nghị đổi lịch của hợp đồng.
- Then: tiếp nhận để xác minh hoặc yêu cầu bổ sung theo quy trình; chưa thực hiện thay đổi chỉ dựa vào việc đã chuyển tiền.

**AC2 — Không chia phí năm theo số kỳ mặc định**

- Given: `T2026-Q` quy định tổng quý 6.300.000 như ca chính.
- When: lập phương án chuyển năm sang quý.
- Then: thể hiện 6.300.000, các cấu phần và tổng bốn kỳ 25.200.000; không lấy 24.000.000 chia bốn thành 6.000.000.

**AC3 — Tách ngày phê duyệt và ngày có hiệu lực**

- Given: duyệt 28/09 nhưng xác nhận áp dụng từ 01/10.
- When: tra cứu ngày 29/09 và ngày 02/10 với điều kiện đã hoàn tất.
- Then: trả đúng lịch thuộc từng mốc; không cho lịch mới tác động từ ngày duyệt chỉ vì đã được phê duyệt.

**AC4 — Chuyển đúng phần phân bổ**

- Given: `R1` 5.000.000 và `R2` 3.000.000 đều đã gắn vào `O-NAM-27` như ca chính.
- When: thực hiện `ADJ-F204`.
- Then: đảo đủ 8.000.000 liên quan, phân bổ 6.300.000 vào `O-Q1`, giữ 1.700.000 chưa phân bổ; các kỳ cũ kết thúc trước ngày chuyển không đổi.

**AC5 — Không thu theo cả hai lịch**

- Given: nghĩa vụ năm bị thay thế và chưa có lệnh thu gửi đối tác.
- When: lịch mới được chốt.
- Then: lịch thu cũ không còn được khởi tạo lệnh; chỉ lịch mới hợp lệ được sử dụng, có thể truy vết lý do chấm dứt lịch cũ.

**AC6 — Chặn kết luận sai khi chuyển dở dang**

- Given: đã đảo phân bổ nhưng bước phân bổ mới gặp lỗi.
- When: tác vụ nhắc phí hoặc vận hành tra cứu trạng thái.
- Then: nhận biết hồ sơ đang chuyển dở dang và tuyến xử lý; không tự gửi kết luận khách chưa từng đóng hoặc tự chấm dứt hợp đồng vì số trung gian bằng không.

**AC7 — Tiền chưa xác minh không tạo ra tiền dư**

- Given: nhánh độc lập chỉ xác minh được `R1` 5.000.000, chưa xác minh được `R2`.
- When: kiểm tra điều kiện 6.300.000 của kỳ quý đầu.
- Then: thể hiện thiếu căn cứ cho 1.300.000, không hiển thị dư 1.700.000 và không chốt thành công trái điều kiện phương án.

**AC8 — Thông báo trùng không dùng tiền lần nữa**

- Given: đã nhận xác nhận cuối của một giao dịch thu và đã xử lý nguồn đó.
- When: cùng xác nhận được gửi lại qua một kênh khác.
- Then: liên kết cùng giao dịch, giữ nguyên tổng tiền và phân bổ; không tạo thêm một lần chuyển hoặc một khoản thu mới.

**AC9 — Giữ phiên bản quyền lợi theo sự kiện**

- Given: đổi tần suất không đổi năm giới hạn hoặc hạn mức của bổ trợ như ví dụ mục 11.
- When: xử lý hồ sơ khác trong cùng năm giới hạn.
- Then: sử dụng phiên bản áp dụng ở ngày sự kiện, trừ phần hạn mức đã dùng/giữ theo quy tắc; không khởi tạo hạn mức mới vào đầu mỗi quý thu phí.

**AC10 — Xác nhận cuối khớp mọi hệ thống liên quan**

- Given: kế hoạch chuyển đã hoàn tất và đối soát các nguồn thành công.
- When: phát hành kết quả cho bên mua.
- Then: xác nhận đúng ngày áp dụng, số kỳ đầu đã thanh toán, 1.700.000 còn chờ chỉ dẫn, kỳ tiếp theo và phạm vi không đổi; lịch thu, quản lý hợp đồng và hồ sơ phân bổ cùng tham chiếu một kết quả.

**AC11 — Hai thao tác không cùng dùng một phần nguồn**

- Given: phương án chuyển lịch đã giữ quyền dùng 1.300.000 từ nguồn `R2` để hoàn tất kỳ quý đầu; cùng lúc một yêu cầu hoàn khác cũng đề nghị dùng chính phần 1.300.000 đó.
- When: hai yêu cầu được xử lý đồng thời trước khi chốt.
- Then: kiểm tra lại quyền sử dụng nguồn ngay tại điểm chốt; chỉ một phương án hợp lệ được sử dụng phần tiền này. Yêu cầu còn lại phải chờ hoặc đánh giá lại và lưu lý do, không cùng được xác nhận thành công với cùng 1.300.000.

Ngoài các trường hợp trên, bộ kiểm thử cần có tổng tiền bằng không, thiếu một đơn vị làm tròn, nguồn bị thu hồi một phần, bổ trợ không tương thích, hai người xử lý đồng thời và yêu cầu bị khách rút trước thời điểm thực hiện. Kiểm tra cũng phải bao gồm chiều thất bại, không chỉ đường đi thành công.

## 13. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả trong nghiệp vụ bảo hiểm | Cách sửa cụ thể |
|---|---|---|
| Chỉ thay nhãn tần suất | Nghĩa vụ năm vẫn tồn tại, khách có thể bị nhắc hai lịch | Thay phiên bản lịch, ánh xạ từng nghĩa vụ và tắt quyền thu của nghĩa vụ bị thay thế |
| Chia phí năm cho bốn hoặc mười hai | Thu thiếu/thừa và giải thích sai cho khách | Dùng biểu phí đúng phiên bản cho từng cấu phần |
| Lấy ngày gửi yêu cầu làm ngày có hiệu lực | Kết luận sai trạng thái hợp đồng tại ngày sự kiện | Lưu riêng tiếp nhận, chấp thuận, hiệu lực và ghi nhận |
| Đảo cả những kỳ đã kết thúc | Phá lịch sử thanh toán và làm sai hồ sơ quyền lợi cũ | Chỉ đảo phần nằm trong phạm vi chuyển được duyệt |
| Phân bổ mới mà không giải phóng phân bổ cũ | Một nguồn hoàn tất đồng thời hai nghĩa vụ | Kiểm tra phân bổ ròng theo nguồn và quan hệ đảo |
| Gọi đảo phân bổ là hoàn phí | Khách tưởng đã được trả tiền, vận hành mở lệnh chi sai | Tách bản ghi điều chỉnh liên kết tiền khỏi dòng tiền ra |
| Tự hoàn hoặc đóng trước tiền còn lại | Tiền đi sai mục đích hoặc sai người nhận | Có chỉ dẫn, thẩm quyền và quy trình tương ứng |
| Bỏ qua cấu phần bổ trợ | Phí chính đủ nhưng phí bổ trợ bị thiếu hoặc sai kỳ | Đối soát từng cấu phần, từng người được bảo hiểm liên quan |
| Tắt lịch thu nội bộ rồi coi lệnh bên ngoài đã hủy | Vẫn bị trích phí năm sau khi đã thu quý | Theo dõi trạng thái lệnh đã gửi và kết quả đối tác tới cùng |
| Chỉ nhìn tổng tiền nhận, bỏ qua hoàn/thu hồi | Dùng tiền không còn tồn tại để xác nhận đủ phí | Đối soát nguồn gốc, các dòng tiền ra và phần giữ sử dụng |
| Đổi lịch rồi đặt lại hạn mức quyền lợi | Chi trả vượt giới hạn năm hoặc trả trùng | Tách lịch phí khỏi kỳ giới hạn; tra hồ sơ đã trả và đang giữ |
| Đánh dấu hoàn tất trước khi mọi đầu ra khớp | Khách nhận xác nhận nhưng hệ thống vẫn đòi phí cũ | Có cổng đối soát lịch, tiền, lệnh thu và thông báo trước khi hoàn tất |

Không sửa lỗi bằng một ghi chú chung “nhân viên tự kiểm tra”. Cách sửa phải chuyển thành quy tắc, dữ kiện đầu vào hoặc cổng kiểm soát cụ thể mà người kiểm thử có thể chứng minh bằng một hồ sơ giả lập.

## 14. Bài thực hành

Các bài sau **độc lập**, không dùng chung tiền, thời gian hay số dư với nhau hoặc với ca chính. Hãy lập kết quả trước khi mở phần tự đối chiếu; không tự thêm giả định để làm số tiền khớp.

### Bài 1 — Đủ tiền kỳ mới không đồng nghĩa đủ cả năm

Hợp đồng `EX-F1` được chấp thuận đổi năm sang quý từ ngày kỷ niệm. Phí quý đã xác nhận là 4.500.000 gồm chính 3.900.000 và bổ trợ 600.000. Có 7.000.000 nguồn hợp lệ đang phân bổ vào nghĩa vụ năm tương lai bị thay thế; khách chỉ cho dùng cho kỳ quý đầu, phần còn lại chờ chỉ dẫn. Không có nghĩa vụ thiếu trước ngày chuyển, khoản hoàn hoặc thu hồi.

Hãy tính số phân bổ sau chuyển, tiền còn lại, mô tả nghĩa vụ năm cũ và giải thích có được xác nhận khách đã thanh toán cả năm không.

<details>
<summary>Tự đối chiếu bài 1</summary>

- Đảo 7.000.000 phân bổ vào nghĩa vụ năm bị thay thế, không tạo thêm khoản thu.
- Phân bổ 3.900.000 cho phí chính và 600.000 cho bổ trợ kỳ quý đầu, tổng 4.500.000.
- Còn 2.500.000 chưa phân bổ, chờ chỉ dẫn đúng phạm vi khách cho phép.
- Nghĩa vụ năm cũ mang trạng thái bị thay thế và không tiếp tục được thu; lịch sử cùng các phân bổ đảo vẫn được giữ.
- Chỉ xác nhận đủ kỳ đầu theo phương án, không đủ cả năm. Các quý tương lai còn phải được xử lý theo lịch mới.
- Kiểm tra nguồn: 7.000.000 = 4.500.000 + 2.500.000.

</details>

### Bài 2 — Đổi sang kỳ dài hơn và còn thiếu tiền

Hợp đồng `EX-F2` có quy tắc giả lập cho phép thay thế một nghĩa vụ quý tương lai bằng nghĩa vụ năm từ ngày kỷ niệm, không có kỳ đã kết thúc nào bị tính lại. Phí năm mới 18.000.000. Nguồn `A` 3.500.000 đang gắn vào nghĩa vụ quý sẽ bị thay thế; nguồn `B` 10.000.000 chưa phân bổ, đã xác minh và được khách cho dùng cho phương án. Điều kiện thực hiện là đủ phí năm; không có quyền lấy thêm từ giá trị tài khoản và không có nguồn khác.

Hãy tính số thiếu, nêu trạng thái trước khi khách nộp thêm và giải thích vì sao không được đánh dấu hoàn tất chỉ vì phí quý cũ đã đủ.

<details>
<summary>Tự đối chiếu bài 2</summary>

- Nguồn đủ căn cứ dùng cho phương án là 13.500.000, gồm 3.500.000 chuyển từ phân bổ cũ theo phương án và 10.000.000 đang chưa phân bổ.
- Còn thiếu 18.000.000 − 13.500.000 = 4.500.000 để đáp ứng điều kiện.
- Giữ trạng thái được duyệt phương án nhưng chưa đủ điều kiện thực hiện, hoặc trạng thái tương đương theo quy trình; chưa tự tuyên bố lịch năm có hiệu lực.
- Việc đã đủ một quý cũ không hoàn tất nghĩa vụ năm mới. Không tự lấy tiền từ tài khoản hoặc gạt điều kiện đủ phí sang một bên.
- Khi nhận bổ sung phải xác minh nguồn, kiểm tra hiệu lực phương án và dữ liệu nền trước chốt. Không sửa lùi dấu thời gian hoặc xóa lịch sử để làm như điều kiện đã đủ từ đầu.

</details>

### Bài 3 — Một nguồn bị thu hồi sau chuyển

Hợp đồng `EX-F3` đã chuyển thành công sang kỳ mới 6.000.000, không có phân bổ nào khác. Nguồn `C` 4.000.000 được phân bổ hết vào kỳ đó. Nguồn `D` 3.000.000 có 2.000.000 phân bổ vào kỳ mới, 1.000.000 còn chưa phân bổ. Sau đó ngân hàng xác nhận thu hồi toàn bộ 3.000.000 của `D`. Giả sử bộ phận có thẩm quyền đã xác định phải đảo đúng các phần sử dụng của `D` và không có nguồn thay thế.

Hãy đối soát tổng nguồn theo quy ước tiền gốc, tính phân bổ còn lại và phần thiếu, đồng thời nêu việc không được tự kết luận từ các con số đó.

<details>
<summary>Tự đối chiếu bài 3</summary>

- Tiền gốc đã thực nhận của hai nguồn là 7.000.000; tiền thu hồi xác nhận là 3.000.000, không trừ lần nữa vào một vế trái đã ròng hóa.
- Đảo 2.000.000 phân bổ từ `D`; phần 1.000.000 chưa phân bổ của `D` không còn tại doanh nghiệp sau thu hồi.
- Phân bổ ròng còn lại 4.000.000 từ `C`; tiền chưa phân bổ bằng 0; nghĩa vụ 6.000.000 còn thiếu 2.000.000 theo dữ kiện bài.
- Đối soát: 7.000.000 = 4.000.000 phân bổ + 0 chưa phân bổ + 3.000.000 thu hồi.
- Không xóa xác nhận cũ; lập kết quả điều chỉnh có lý do và bàn giao tác động. Những số tiền này chưa đủ để tự xác định ngày mất hiệu lực, thời gian gia hạn hoặc bác quyền lợi; cần quy tắc và phiên bản hợp đồng đúng thời điểm.

</details>

### Bài 4 — Lệnh thu cũ tới muộn và thông báo bị lặp

Hợp đồng `EX-F4` đã đổi sang quý; nghĩa vụ năm cũ bị thay thế. Kỳ quý đầu 5.200.000 đã đủ từ một khoản chuyển tay hợp lệ. Lệnh trích nợ năm 20.000.000 đã gửi trước chuyển, đang được theo dõi và chưa xác định kết quả lúc đổi lịch. Sau đó đối tác xác nhận trích thành công 20.000.000, rồi gửi lại cùng xác nhận qua kênh khác. Khách chưa có chỉ dẫn sử dụng khoản mới; chưa thực hiện hoàn hoặc phân bổ thêm.

Hãy nêu tổng tiền thực nhận sau xác nhận, phân bổ ròng, tiền chưa phân bổ và cách xử lý nghĩa vụ năm cũ. Có được tạo thêm nguồn từ thông báo lần hai không?

<details>
<summary>Tự đối chiếu bài 4</summary>

- Tổng tiền thực nhận là 25.200.000, gồm khoản chuyển tay 5.200.000 và một lần trích nợ 20.000.000.
- Phân bổ ròng vẫn 5.200.000 vào kỳ quý đầu; 20.000.000 mới cần đối soát và giữ chờ quyết định phù hợp, chưa tự dùng cho các quý sau hoặc hoàn ngay.
- Không tái kích hoạt nghĩa vụ năm đã bị thay thế chỉ vì lệnh cũ thu thành công; giữ liên kết để giải thích nguồn và xử lý ngoại lệ.
- Thông báo lần hai phản ánh cùng một dòng tiền, không tạo nguồn 20.000.000 thứ hai. Tổng vẫn là 25.200.000, không phải 45.200.000.
- Cần thông báo rõ tình trạng, xác định chỉ dẫn và thẩm quyền xử lý tiền thừa, đồng thời kiểm tra không còn lệnh cũ nào khác. Đầu ra phải phân biệt xác nhận nhận tiền với kết quả hoàn đã thành công.

</details>

### Bài 5 — Đổi lịch phí không làm mới hạn mức

Hợp đồng `EX-F5` có bổ trợ hoàn trả chi phí, năm giới hạn 01/04/2026–31/03/2027. Đổi từ phí năm sang quý từ 01/10/2026 không đổi quyền lợi hoặc năm giới hạn theo phương án giả lập được duyệt. Hạn mức năm 60.000.000, khấu trừ mỗi sự kiện 1.000.000; không có giới hạn con hoặc đồng chi trả. Hồ sơ sự kiện `K1` đã trả 22.000.000. Hồ sơ `K2` cho một sự kiện độc lập có chi phí hợp lệ 45.000.000, chưa trừ khấu trừ. Chưa có khoản giữ hay chi trả khác. Có một bản nộp lại trùng hoàn toàn `K2`.

Hãy xác định phiên bản cần tra, phần hạn mức còn lại và số tối đa xét trả `K2` theo dữ kiện. Bản trùng và việc bắt đầu một quý thu phí mới được xử lý thế nào?

<details>
<summary>Tự đối chiếu bài 5</summary>

- Tra phiên bản hợp đồng và bổ trợ có hiệu lực tại ngày sự kiện `K2`, kiểm tra rằng phương án đổi lịch không đổi năm giới hạn hay quyền lợi; không chỉ đọc trường tần suất hiện tại.
- Hạn mức năm còn 60.000.000 − 22.000.000 = 38.000.000.
- Chi phí sau khấu trừ của `K2` là 45.000.000 − 1.000.000 = 44.000.000. Số tối đa xét trả là min(44.000.000, 38.000.000) = 38.000.000 theo đúng giả định.
- Bản trùng liên kết cùng hồ sơ/sự kiện, không tạo lượt chi trả hoặc một phần hạn mức độc lập. Nếu thay vì bản trùng là hồ sơ bổ sung thì đánh giá tăng thêm theo cùng sự kiện và phần đã giải quyết.
- Quý thu phí mới không tạo thêm 60.000.000 hạn mức. Nếu có nhiều hồ sơ khác đồng thời, kiểm soát phần hạn mức đã dùng/giữ trên cùng năm quyền lợi.

</details>

## 15. Câu hỏi tự kiểm tra

1. Vì sao đổi tần suất đóng phí và đổi phương thức thanh toán cần hai kết quả nghiệp vụ riêng?
2. Khi đã duyệt một yêu cầu nhưng chưa đủ điều kiện, thông tin nào chưa được thông báo như kết quả thành công?
3. Bằng chứng nào giúp phân biệt nghĩa vụ bị thay thế với khoản thiếu thật sự thuộc kỳ trước?
4. Tại sao không thể kiểm tra bảo toàn tiền bằng cách buộc tổng nghĩa vụ quý mới bằng nghĩa vụ năm cũ?
5. Khi đảo phân bổ, điều gì thay đổi và điều gì không tự xảy ra đối với tiền thực tại doanh nghiệp?
6. Cần làm gì nếu nhận tiền tham chiếu nghĩa vụ đã bị thay thế hoặc nhận lặp thông báo cùng khoản tiền?
7. Khi hệ thống ghi nhận chuyển lịch trễ, tại sao phải giữ cả ngày hiệu lực và thời điểm ghi nhận?
8. Đổi từ năm sang quý có làm hạn mức năm hoặc khấu trừ của một hồ sơ bổ sung tự khởi tạo lại không?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Tần suất xác định lịch nghĩa vụ, còn phương thức xác định cách trả; một thay đổi có thể thành công trong khi thay đổi kia chưa được chấp thuận. Không lấy việc bật trích nợ làm bằng chứng đổi lịch hợp lệ.
2. Chưa thể xác nhận lịch mới đã có hiệu lực hoặc kỳ mới đã đủ phí nếu điều kiện chưa đáp ứng. Phải nêu trạng thái, điều kiện còn thiếu và cách tiếp tục xử lý.
3. Cần phiên bản lịch, thời gian nghĩa vụ, ngày áp dụng phương án, quan hệ thay thế và quyết định xử lý từng kỳ. Tên mã hoặc số dư chung không đủ.
4. Giá trị nghĩa vụ có thể thay đổi theo biểu phí đã được duyệt; bảo toàn tiền được kiểm tra trên nguồn thực nhận, phân bổ ròng, tiền còn lại và dòng tiền ra không trùng lặp.
5. Thay đổi liên kết tiền–nghĩa vụ, có lịch sử đảo; không tự có giao dịch thu mới hay hoàn ra ngoài. Tiền được giải phóng cần chờ cách sử dụng hợp lệ.
6. Xác minh dòng tiền thật, nhận diện trùng và liên kết lịch cũ để truy vết; không tái mở nghĩa vụ cũ hoặc tạo nguồn lần hai. Chỉ phân bổ hoặc hoàn theo căn cứ hiện hành.
7. Ngày hiệu lực dùng xác định thay đổi áp dụng từ khi nào, còn thời điểm ghi nhận cho biết hệ thống đã biết/làm gì ở lúc nào. Trộn chúng làm sai lịch sử sự kiện và che mất sự cố vận hành.
8. Không tự động. Phải tra điều khoản, phiên bản ở ngày sự kiện, năm giới hạn và quan hệ hồ sơ; hồ sơ bổ sung không mặc nhiên là một sự kiện mới để nhận lại hạn mức hoặc áp khấu trừ lại từ đầu.

</details>

## 16. Checklist nghiệm thu

- [ ] Xác định đúng bên mua, người được bảo hiểm, người thụ hưởng và phạm vi đại diện nếu có.
- [ ] Phân biệt đổi tần suất với đổi kênh, đổi quyền lợi, giảm phí hoặc khôi phục hiệu lực.
- [ ] Kiểm tra điều khoản sản phẩm và quy trình áp dụng, không dùng quy tắc doanh nghiệp khác làm mặc định.
- [ ] Ghi riêng ngày tiếp nhận, đủ hồ sơ, chấp thuận, hiệu lực và thời điểm ghi nhận.
- [ ] Xác định đúng kỳ cuối của lịch cũ, kỳ đầu của lịch mới và phạm vi bị thay thế.
- [ ] Giữ nguyên lịch sử các kỳ trước không thuộc yêu cầu điều chỉnh.
- [ ] Tính phí mới bằng biểu phí đúng phiên bản, đủ sản phẩm chính và từng bổ trợ.
- [ ] Giải thích cho khách chênh lệch tổng phí giữa các tần suất, không chỉ số phải nộp kỳ đầu.
- [ ] Đối chiếu nguồn tiền thực nhận, phần phân bổ, phần chưa phân bổ và mọi dòng tiền ra.
- [ ] Loại khỏi nguồn dùng được những khoản chưa xác minh hoặc đã bị hạn chế sử dụng.
- [ ] Có chỉ dẫn và chấp thuận cho phương án sử dụng tiền cũ, tiền còn lại và khoản cần bổ sung.
- [ ] Lập quan hệ đảo–phân bổ lại theo từng nguồn và từng nghĩa vụ, không tạo tiền mới.
- [ ] Kiểm tra tổng tiền theo quy ước nhất quán, không trộn số gộp và số ròng.
- [ ] Không cho nghĩa vụ bị thay thế tiếp tục tạo lệnh thu hoặc thông báo có hiệu lực.
- [ ] Theo dõi riêng lệnh thu đã gửi ra ngoài và các phản hồi đến muộn, đến trùng.
- [ ] Có trạng thái chuyển dở dang, người chịu trách nhiệm và điều kiện phục hồi/kết thúc rõ.
- [ ] Kiểm tra lại thay đổi đồng thời trước khi thực hiện phương án đã được duyệt.
- [ ] Bàn giao căn cứ theo ngày sự kiện, không tự thay hạn mức hoặc kết luận quyền lợi từ lịch phí.
- [ ] Xác nhận khách hàng khớp lịch, phân bổ, tiền còn chờ và nghĩa vụ kế tiếp.
- [ ] Chỉ đánh dấu hoàn tất khi các đầu ra đã đối soát và ngoại lệ còn lại được quản lý có chủ sở hữu.

## 17. Tài liệu tham khảo

Các nguồn được dùng để phân biệt nền tảng pháp lý, điều kiện theo sản phẩm và thủ tục tiếp nhận; số liệu của bài là giả lập, không lấy biểu phí thị trường từ các tài liệu dưới đây.

1. [Văn phòng Quốc hội — VBHN 31/VBHN-VPQH ngày 13/03/2026, Luật Kinh doanh bảo hiểm, Điều 37](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf#page=21). Căn cứ đọc quy định về đóng phí nhân thọ; phải giữ đúng điều kiện áp dụng từng khoản.
2. [Manulife — Quy tắc, điều khoản sản phẩm bảo hiểm hỗn hợp giáo dục tích hợp bệnh lý nghiêm trọng; phần Quy trình nghiệp vụ, mục 6](https://www.manulife.com.vn/content/dam/insurance/vn/documents/ngan-hang/brochure/tcb-/Quy-tac-va-dieu-khoan-an-nhi-bao-phuc.pdf#page=18). Minh họa điều kiện thay đổi định kỳ của một bộ tài liệu cụ thể, không khẳng định áp dụng cho mọi hợp đồng hoặc phiên bản đang bán.
3. [Manulife — Các giao dịch liên quan đến hợp đồng bảo hiểm, mục Thay đổi định kỳ nộp phí](https://www.manulife.com.vn/vi/dich-vu/cac-giao-dich-lien-quan-den-hop-dong-bao-hiem.html). Minh họa hướng dẫn tiếp nhận; khi vận hành cần kiểm tra nội dung đang áp dụng và căn cứ hợp đồng của khách.
