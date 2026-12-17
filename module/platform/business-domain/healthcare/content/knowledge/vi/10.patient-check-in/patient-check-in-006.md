# Xác minh thông tin bảo hiểm và bảo lãnh tại thời điểm tiếp nhận

> **Trọng tâm bài học:** Thiết kế hồ sơ xác minh để phân biệt đủ điều kiện trong phạm vi tra cứu, phê duyệt bảo lãnh, phân bổ trách nhiệm và tiền thực nhận của từng bên. **Nguyên tắc cốt lõi:** Mỗi kết luận phải gắn đúng người, đúng lượt, đúng phạm vi và phiên bản bằng chứng; trạng thái tài chính còn chờ không tự trở thành quyết định trì hoãn chăm sóc.

## Mục tiêu học tập

- Phân biệt bốn lớp thông tin: xác minh đủ điều kiện, bảo lãnh, phân bổ phí và giao dịch tiền.
- Thiết kế hồ sơ xác minh và bản bàn giao truy được người bệnh, lượt, yêu cầu, nguồn, thời điểm và phiên bản phản hồi.
- Kiểm chứng độ mới và phản hồi đến muộn mà không khôi phục bản đã bị thay thế hoặc tự kết luận mất quyền lợi.
- Tính phần của từng bên, tạm ứng chưa phân bổ, tiền thu ròng và khoản còn phải thu qua một lần hủy, hoàn có lưu vết.
- Viết tiêu chí nghiệm thu cho gửi trùng, sai định danh và truy cập ngoài quyền, giữ luồng chăm sóc độc lập với xác minh tài chính.

> **Phạm vi:** Bài học mô hình hóa công việc hành chính tại quầy tiếp nhận trong cơ sở y tế. Tên, mã, số tiền, điều kiện và mốc thời gian đều là dữ liệu giả lập để thiết kế, kiểm thử nghiệp vụ. Không dùng các ví dụ này như chính sách bảo hiểm, định mức, quy định pháp luật hay căn cứ thu tiền thực tế. Xác minh tài chính phải được xử lý song song với luồng chăm sóc; trạng thái chờ, lỗi kết nối hay thiếu xác nhận không được dùng để tự động trì hoãn chăm sóc. Bài không hướng dẫn chẩn đoán hoặc điều trị.

## 1. Tiếp nhận cần xác minh điều gì?

Tại thời điểm tiếp nhận, cơ sở cần biết thông tin bảo hiểm đang gắn với đúng người hay chưa, nguồn nào xác nhận thông tin đó, phạm vi xác nhận bao gồm những gì và còn việc gì phải làm với bên thanh toán. Kết quả phải giúp bộ phận tiếp nhận, phụ trách bảo lãnh và thu ngân phối hợp mà không hứa thay cho bên chi trả.

Bốn câu hỏi sau phải có câu trả lời độc lập:

1. **Đủ điều kiện theo phản hồi nào?** Nguồn tra cứu trả lời một thông tin hành chính, chẳng hạn bản ghi tham gia đang có hiệu lực đối với ngữ cảnh được hỏi. Phải giữ nguyên giới hạn của câu trả lời; không diễn giải thành mọi dịch vụ đều được thanh toán.
2. **Khoản nào đã được phê duyệt?** Một xác nhận bảo lãnh hoặc chấp thuận cần chỉ rõ người thụ hưởng, bên phát hành, lượt, nhóm/dòng dịch vụ, số tiền, thời hạn và các điều kiện còn phải đối chiếu.
3. **Ai đang được phân bổ phần nào?** Phải tách phần người bệnh, bên bảo hiểm và bên bảo lãnh khác. Phần chưa rõ cần được đánh dấu chờ xác định, không âm thầm đẩy sang người bệnh.
4. **Tiền đã thực nhận bao nhiêu?** Phản hồi tra cứu, giấy bảo lãnh và đề nghị thanh toán không phải chứng từ tiền vào. Chỉ ghi đã nhận khi giao dịch thu hợp lệ được ghi nhận và liên kết đúng bên nộp, đúng khoản.

Ví dụ, màn hình ghi “thông tin tham gia phù hợp” nhưng yêu cầu bảo lãnh còn chờ phản hồi thì chỉ được thông báo: “Đã kiểm tra thông tin tham gia; phần bảo lãnh cho các dịch vụ của lượt này chưa được xác nhận.” Không được chuyển thành “bảo hiểm sẽ trả toàn bộ”.

### Thuật ngữ dùng trong bài

| Thuật ngữ | Ý nghĩa trong mô hình học tập | Không được suy ra |
|---|---|---|
| Xác minh thông tin tham gia | Kiểm tra dữ liệu định danh và trạng thái do nguồn được phép cung cấp trả về | Mọi dịch vụ đều được bên đó thanh toán |
| Đủ điều kiện trong phạm vi tra cứu | Kết luận có giới hạn theo người, ngữ cảnh, thời điểm và loại câu hỏi | Đã có chấp thuận tài chính hoặc đã quyết toán |
| Phê duyệt bảo lãnh | Phản hồi chấp thuận có phạm vi, phiên bản và điều kiện cụ thể | Tiền đã vào tài khoản cơ sở |
| Phân bổ trách nhiệm | Bảng chia giá trị một dòng phí cho từng bên theo phiên bản đang dùng | Phần dự kiến đã trở thành nghĩa vụ cuối cùng |
| Quyết toán/đối chiếu | Xử lý hồ sơ, xác nhận chênh lệch và chốt số theo quy trình được phê duyệt của tình huống | Có thể sửa đè lịch sử của lần phân bổ cũ |
| Tiền thực nhận | Khoản thu đã ghi nhận hợp lệ, khác với giao dịch chờ hoặc thất bại | Khoản thu đã được phân bổ hết cho hóa đơn |

Trong bài, “bên bảo lãnh” là một vai trò thanh toán được cấu hình cho tình huống, không mặc nhiên đồng nhất với công ty bảo hiểm. Một đơn vị có thể đồng thời đóng nhiều vai trò, nhưng các tham chiếu hợp đồng và khoản tiền vẫn phải tách rõ.

## 2. Gắn bằng chứng vào đúng đối tượng nghiệp vụ

Xác minh bảo hiểm không được dựa vào một mã người bệnh đứng riêng lẻ. Cần chỉ rõ đang kiểm tra cho người nào, để phục vụ lượt nào và tại thời điểm nào.

| Đối tượng | Vai trò ở bước tiếp nhận | Ranh giới cần giữ |
|---|---|---|
| Hồ sơ người bệnh | Giữ định danh và liên kết các thông tin hành chính đã được xác nhận | Không chứa một cờ “được bảo hiểm trả” áp dụng vĩnh viễn cho mọi lượt |
| Lịch hẹn | Ghi dự kiến đến, cơ sở và khung giờ | Có lịch hẹn không chứng minh đã tiếp nhận hoặc đã được bảo lãnh |
| Lượt tiếp nhận/lượt khám | Ngữ cảnh phục vụ thực tế để liên kết xác minh và các bàn giao | Một xác nhận của lượt cũ không tự chuyển sang lượt mới |
| Chỉ định/yêu cầu dịch vụ | Xác định các dịch vụ được yêu cầu theo luồng nghiệp vụ | Xác nhận bảo lãnh không được tạo hoặc sửa nội dung chuyên môn |
| Kết quả | Gắn với yêu cầu dịch vụ, có phiên bản và lịch sử điều chỉnh riêng | Không gửi toàn bộ kết quả chỉ vì quầy tiếp nhận cần kiểm tra hành chính |
| Hồ sơ xác minh | Ghi câu hỏi, nguồn, bằng chứng, thời điểm và kết luận có giới hạn | Không thay thế hồ sơ người bệnh hoặc hóa đơn |
| Yêu cầu và phản hồi bảo lãnh | Theo dõi phạm vi xin chấp thuận và phần được chấp thuận | Trạng thái gửi thành công không đồng nghĩa được duyệt |
| Phân bổ viện phí | Chia từng dòng phí cho từng bên, có phiên bản | Không dùng cùng một khoản bảo lãnh để tính hai lần |
| Phiếu thu, phân bổ thu, hoàn tiền | Theo dõi tiền thật và cách tiền được gán cho khoản phải thu | Không sửa số đã nhận theo số dự kiến được duyệt |

Một lần tiếp nhận có thể cần nhiều phản hồi: kiểm tra thông tin tham gia, xin bảo lãnh ban đầu, xin điều chỉnh khi thay đổi phạm vi. Mỗi phản hồi phải truy được về yêu cầu gốc và bộ dữ liệu đã gửi, thay vì chỉ giữ tệp mới nhất.

### Bộ dữ liệu tối thiểu cho hồ sơ xác minh

- Mã hồ sơ xác minh, mã người bệnh đã đối chiếu, mã lượt và cơ sở tiếp nhận.
- Bên thanh toán, mã tham chiếu thông tin tham gia/hợp đồng cần thiết; che bớt khi hiển thị nếu vai trò không cần xem đầy đủ.
- Loại câu hỏi: xác minh tham gia, xác minh phạm vi, xin bảo lãnh hoặc yêu cầu điều chỉnh.
- Ngữ cảnh dịch vụ được hỏi và phiên bản danh mục/dòng phí đã gửi nếu có liên quan.
- Nguồn trả lời; người hoặc hệ thống ghi nhận; mã yêu cầu và mã phản hồi.
- Thời điểm ngữ cảnh được hỏi, thời điểm gửi, thời điểm nguồn phản hồi và thời điểm cơ sở nhận được.
- Khoảng hiệu lực do nguồn nêu, giới hạn áp dụng và điều kiện còn chờ. Không tự tạo hiệu lực nếu nguồn không cung cấp.
- Kết quả xác minh; kết quả bảo lãnh riêng; lý do khi không xác minh được; liên kết bằng chứng được kiểm soát truy cập.
- Phiên bản, quan hệ thay thế phản hồi cũ và người phê duyệt những diễn giải hoặc điều chỉnh thuộc thẩm quyền cơ sở.

Không bắt buộc phải có chẩn đoán, toàn bộ kết quả hay toàn bộ hồ sơ chuyên môn để hoàn tất mọi câu hỏi hành chính. Nếu một quy trình có bước cung cấp hồ sơ bổ sung, người phụ trách phải kiểm tra phạm vi được phép và dữ liệu thật sự cần cho yêu cầu đó.

## 3. Tách các vòng trạng thái

Một cột “bảo hiểm: OK” không thể biểu diễn đủ công việc. Ít nhất cần tách ba vòng trạng thái và một trạng thái phân bổ tài chính.

### 3.1. Trạng thái xác minh thông tin

| Trạng thái | Cách hiểu | Hành động hành chính tiếp theo |
|---|---|---|
| Chưa kiểm tra | Chưa có yêu cầu phù hợp với ngữ cảnh hiện tại | Lập yêu cầu khi cần và khi có quyền |
| Đang chờ | Đã gửi nhưng chưa có phản hồi cuối | Theo dõi yêu cầu cũ, tránh gửi trùng |
| Đã xác minh phù hợp | Phản hồi khớp dữ liệu và phạm vi đang hỏi | Ghi giới hạn; kiểm tra riêng nhu cầu bảo lãnh |
| Có sai lệch | Các dữ liệu đối chiếu không khớp | Chuyển xử lý ngoại lệ, không tự đổi danh tính để khớp |
| Chưa xác minh được | Lỗi nguồn, thiếu dữ kiện hoặc không đủ bằng chứng | Ghi lý do và chủ việc xử lý tiếp |
| Cần kiểm tra lại | Bằng chứng hết thời hạn sử dụng nội bộ hoặc ngữ cảnh thay đổi | Giữ lịch sử, tạo yêu cầu mới phù hợp |

“Chưa xác minh được” không có nghĩa là “không có quyền lợi”. Kết luận nguồn trả về không phù hợp cũng chỉ áp dụng cho câu hỏi và bộ dữ liệu đã gửi; bộ phận có thẩm quyền cần xử lý sai lệch trước khi kết luận rộng hơn.

### 3.2. Trạng thái bảo lãnh

Một vòng bảo lãnh có thể gồm `Chưa yêu cầu`, `Đã gửi`, `Chờ bổ sung`, `Chấp thuận toàn bộ phạm vi yêu cầu`, `Chấp thuận một phần`, `Không chấp thuận`, `Được thay thế`, `Hết hiệu lực` và `Đã hủy`.

“Chấp thuận toàn bộ” phải đi kèm phạm vi yêu cầu. Nếu chỉ xin cho DV-A và DV-B thì nhãn này không bao phủ DV-C. Trường hợp không cần bảo lãnh phải được ghi rõ căn cứ cấu hình áp dụng cho tình huống; không dùng `Chấp thuận` để thay cho `Không yêu cầu bảo lãnh`.

### 3.3. Trạng thái tiền

Vòng tiền gồm giao dịch chờ, thu thất bại, đã thu, đã phân bổ, yêu cầu hoàn và đã hoàn. Chúng được ghi theo từng giao dịch, không gộp thành một cờ ở hồ sơ người bệnh.

- Đã duyệt bảo lãnh 900.000 đồng, chưa nhận tiền: tiền thực nhận của bên đó vẫn là 0.
- Đã thu tạm ứng 400.000 đồng, chưa lập hóa đơn: có tiền vào nhưng chưa được xem là đã thanh toán một hóa đơn cụ thể.
- Đã thu 400.000 đồng và đã gán cho phần người bệnh trên hóa đơn: phần đã phân bổ của người bệnh là 400.000 đồng.
- Đã duyệt hoàn 100.000 đồng nhưng chuyển tiền chưa thành công: chưa được ghi đã hoàn 100.000 đồng.

### 3.4. Trạng thái phân bổ

Phân bổ có thể ở dạng `Dự kiến`, `Đã được duyệt để sử dụng`, `Đang đối chiếu`, `Đã chốt` hoặc `Bị thay thế`. Cần ghi rõ đây là quyết định nội bộ của ai và dựa trên phản hồi nào. Không gọi bảng dự kiến ở quầy tiếp nhận là kết quả chi trả cuối cùng của bên bảo hiểm.

Nếu chưa đủ căn cứ phân bổ hết giá trị, bảng có thể giữ một phần `Chưa xác định bên chịu`. Không được tự đổi phần này thành khoản người bệnh phải nộp. Quy trình bàn giao phải nêu ai tiếp tục làm rõ và có cần duyệt điều chỉnh hay không.

## 4. Quy trình tại quầy tiếp nhận

```mermaid
flowchart TD
    A["Đối chiếu người bệnh và ngữ cảnh tiếp nhận"] --> B["Liên kết hồ sơ xác minh với đúng lượt"]
    B --> C["Kiểm tra nguồn, phạm vi và độ mới của bằng chứng"]
    C --> D{"Có bằng chứng còn dùng được cho câu hỏi hiện tại?"}
    D -->|Có| E["Ghi nhận kết luận có giới hạn"]
    D -->|Không| F["Lập yêu cầu xác minh và theo dõi phản hồi"]
    F --> G{"Phản hồi đủ và khớp?"}
    G -->|Có| E
    G -->|Không| H["Ghi ngoại lệ và giao người xử lý"]
    E --> I{"Cần bước bảo lãnh theo cấu hình giả lập?"}
    I -->|Có| J["Theo dõi yêu cầu và phản hồi bảo lãnh riêng"]
    I -->|Không| K["Ghi rõ không yêu cầu bảo lãnh cho phạm vi này"]
    J --> L["Bàn giao phân bổ dự kiến và điều kiện còn chờ"]
    K --> L
    H --> L
    L --> M["Thu ngân xử lý thu theo thẩm quyền và chứng từ riêng"]
    A -. Luồng chăm sóc được vận hành song song .-> N["Không khóa chăm sóc vì trạng thái xác minh tài chính"]
```

### Bước 1. Đối chiếu người và lượt

Nhân viên đối chiếu các dữ liệu được phép sử dụng theo quy trình của tình huống. Khi có hồ sơ nghi trùng, phải mở việc kiểm tra hồ sơ trùng thay vì sửa mã người bệnh trên phản hồi để làm cho khớp. Chỉ gộp hồ sơ sau khi có xác nhận của người có thẩm quyền, ánh xạ định danh và dấu vết kiểm tra.

Nếu có hai lịch hẹn trùng, cần xử lý quan hệ lịch hẹn với lượt tiếp nhận trước khi tạo thêm yêu cầu bảo lãnh. Hai lịch hẹn không mặc nhiên là hai lượt đã sử dụng quyền lợi. Đồng thời, phát hiện lịch hẹn trùng không phải lý do xóa chứng từ đã phát sinh.

### Bước 2. Kiểm tra dữ liệu có sẵn nhưng không dùng lại mù quáng

Đọc dữ liệu cũ chỉ trong phạm vi vai trò được phép. Xác nhận của ngày trước hoặc lượt khác có thể giúp tìm nguồn nhưng không đủ để tuyên bố lượt hiện tại đã được duyệt. Màn hình cần cho thấy: “bằng chứng của lượt nào”, “kiểm tra lúc nào”, “còn nằm trong phạm vi nào”.

### Bước 3. Gửi đúng câu hỏi, theo dõi đúng yêu cầu

Chỉ gửi dữ liệu cần cho mục đích xác minh đã xác định, qua kênh được cơ sở cho phép trong tình huống. Việc được xem thông tin trong hệ thống không tự đồng nghĩa được xuất hoặc gửi toàn bộ thông tin ra ngoài.

Mỗi yêu cầu có mã duy nhất. Thao tác gửi lại do mạng lỗi phải tham chiếu yêu cầu cũ và cơ chế chống trùng nếu kênh hỗ trợ. Không tạo nhiều khoản bảo lãnh cộng dồn chỉ vì nhân viên bấm gửi lại. Khi chưa biết phía nhận đã xử lý hay chưa, đánh dấu kết quả gửi chưa rõ và đối soát mã yêu cầu thay vì tự kết luận thất bại hoàn toàn.

### Bước 4. Đọc phản hồi theo phạm vi, không chỉ theo nhãn

Phải kiểm tra:

- Đúng người, đúng bên thanh toán, đúng cơ sở và đúng lượt/ngữ cảnh hay không.
- Phản hồi đang trả lời xác minh thông tin hay chấp thuận tài chính.
- Dòng dịch vụ, số lượng, số tiền, đơn vị tiền và điều kiện kèm theo có khớp yêu cầu hiện tại không.
- Có phiên bản thay thế, điều chỉnh hoặc hủy nào chưa được áp dụng không.
- Có dấu hiệu cũ, thiếu thời điểm hiệu lực hoặc mâu thuẫn nguồn không.

Một phản hồi hợp lệ về cấu trúc vẫn có thể không áp dụng được cho yêu cầu hiện tại. Giữ cả phản hồi và lý do không áp dụng để người sau không phải suy đoán.

### Bước 5. Bàn giao phần đã biết và phần chưa biết

Bàn giao cho phụ trách bảo lãnh/thu ngân cần có mã lượt, phiên bản phản hồi, phạm vi được xác nhận, bảng phân bổ đang dùng, các khoản chưa rõ và người phụ trách xử lý. Không dùng câu ghi chú chung “đã kiểm tra BH” thay cho các thông tin này.

Thông báo cho người bệnh bằng ngôn ngữ tương ứng với mức chắc chắn. Ví dụ: “Bảng hiện tại là dự kiến cho ba dịch vụ đã liệt kê; khoản bảo lãnh đang chờ xác nhận. Bộ phận phụ trách sẽ cập nhật khi có phản hồi.” Không cam kết mức thanh toán cuối cùng khi chưa có căn cứ.

### Bước 6. Ghi thu riêng, không dùng nút phê duyệt để sinh tiền

Thu ngân chỉ ghi thu qua nghiệp vụ tiền có quyền thực hiện. Phải tách người nộp tiền với bên được xác định chịu phí: một người nộp thay không làm thay đổi bên chịu phí trên phân bổ. Nếu là tạm ứng, ghi số dư chưa phân bổ; khi có hóa đơn mới liên kết theo quyết định phân bổ phù hợp.

### Bước 7. Xử lý thay đổi và kết thúc bàn giao

Thêm dịch vụ, đổi cơ sở, sửa định danh hoặc thay đổi phiên bản bảo lãnh có thể làm bằng chứng cũ không còn bao phủ đúng ngữ cảnh. Chỉ đánh dấu những phần chịu ảnh hưởng cần kiểm tra lại, giữ lại các phần vẫn còn căn cứ. Giao việc xử lý có người nhận và hạn xử lý nội bộ; quá hạn phải được cảnh báo, không tự chuyển sang từ chối chi trả hoặc tự khóa chăm sóc.

## 5. Độ mới của nguồn và xử lý phản hồi đến muộn

Cần phân biệt ba mốc:

- **Thời điểm áp dụng:** câu trả lời nói về tình trạng ở thời điểm/khoảng nào.
- **Thời điểm nguồn phát hành:** nguồn tạo phản hồi khi nào.
- **Thời điểm hệ thống nhận:** cơ sở nhận phản hồi khi nào.

Một phản hồi đến sau có thể được phát hành sớm hơn phản hồi đã lưu. Không áp dụng quy tắc “gói tin đến cuối thắng”. Phải so sánh số phiên bản hoặc quan hệ thay thế mà nguồn cung cấp. Nếu nguồn không có thông tin đủ để xác định thứ tự, giữ trạng thái mâu thuẫn và chuyển người có thẩm quyền xác minh.

### Ví dụ cấu hình độ mới hoàn toàn giả lập

Trong bài tập thiết kế này, cơ sở cấu hình phải kiểm tra lại bằng chứng xác minh sau **30 phút** kể từ lúc nguồn phát hành, dù khoảng hiệu lực nguồn ghi còn dài hơn. Con số 30 phút chỉ để kiểm thử phần mềm, không phải chuẩn áp dụng thực tế.

- Phản hồi XM-01 được phát hành lúc 08:00 ngày D, hệ thống nhận lúc 08:01.
- Lúc 08:10, khi người và phạm vi vẫn khớp, có thể dùng phản hồi theo cấu hình giả lập.
- Từ 08:30 trở đi, màn hình ghi “cần kiểm tra lại theo ngưỡng nội bộ”. Không đổi thành “không đủ điều kiện”.
- Yêu cầu kiểm tra lại đã gửi lúc 08:31 nhưng chưa nhận phản hồi: giữ liên kết XM-01 như bằng chứng lịch sử và hiển thị yêu cầu mới đang chờ.

Để kiểm thử ranh giới không mơ hồ, ví dụ trên quy ước bằng chứng còn mới khi thời điểm đánh giá **nhỏ hơn** 08:30. Cả ngày D và giờ đều thuộc cùng múi giờ giả lập UTC+07:00. Không dùng thời điểm nhận 08:01 để kéo dài hiệu lực thêm một phút.

Ngưỡng độ mới nội bộ không được kéo dài hoặc ghi đè khoảng hiệu lực do nguồn nêu. Nếu nguồn không nêu khoảng áp dụng, phải hiển thị thiếu dữ kiện đó; một lần tra cứu mới không tự tạo ra quyền lợi trong tương lai. Tương tự, xác minh tham gia còn mới không làm một bảo lãnh đã hết hiệu lực trở lại trạng thái được duyệt.

## 6. Sản phẩm mẫu: từ xác minh đến đối chiếu thu, hoàn

Ca dưới đây đi từ tiếp nhận đến lập hóa đơn, nhận tiền, hủy một dòng và đối chiếu sau hoàn. Các bảng PB-01, PB-02, PB-03 cùng bộ tiêu chí nghiệm thu ở cuối ca tạo thành sản phẩm mẫu; chúng không phải hướng dẫn quyết toán bảo hiểm thực tế.

### 6.1. Dữ kiện giả lập

Người bệnh **NB-G014** được tiếp nhận ở lượt **LK-G070**, gắn với lịch hẹn **LH-G070**. Các mã sau không đại diện người thật hoặc tổ chức thật:

- **BH-A:** bên bảo hiểm trong tình huống.
- **BL-B:** bên bảo lãnh bổ sung, khác BH-A.
- **NB:** phần của người bệnh.
- Ba dòng dịch vụ **DV-A**, **DV-B**, **DV-C** chỉ là mã học tập, không hàm ý dịch vụ chuyên môn cụ thể.
- Đơn vị toàn bộ bảng là đồng giả lập, không dùng tỷ lệ chi trả hoặc mức phí thật.

Phản hồi xác minh **XM-01** khớp NB-G014 cho ngữ cảnh được hỏi. Bảo lãnh **BL-A/1** của BH-A nêu tối đa 900.000 cho đúng các dòng trong yêu cầu; **BL-B/1** nêu tối đa 300.000. Các phản hồi này chưa phải tiền về và không tự cho phép dùng cho lượt khác.

Người có thẩm quyền trong tình huống đã duyệt **phân bổ dự kiến PB-01** như sau. Các số chia được cho sẵn để kiểm thử, không suy từ quy định bảo hiểm:

| Dòng | Giá trị dự kiến | BH-A dự kiến | BL-B dự kiến | NB dự kiến |
|---|---:|---:|---:|---:|
| DV-A | 800.000 | 500.000 | 200.000 | 100.000 |
| DV-B | 600.000 | 400.000 | 0 | 200.000 |
| DV-C | 200.000 | 0 | 100.000 | 100.000 |
| **Tổng** | **1.600.000** | **900.000** | **300.000** | **400.000** |

Hai cột BH-A và BL-B đã được kiểm tra không thanh toán chồng lên cùng phần phí. Tổng các phần bằng tổng dòng. Hạn mức được phê duyệt là giới hạn áp dụng trong phạm vi phản hồi; không phải một khoản phải thu tự động, không phải số dư tiền mặt và không được cộng thêm vào tổng phí.

### 6.2. Tại quầy tiếp nhận

Thu ngân ghi phiếu tạm ứng **TU-01** do người bệnh nộp 400.000, giao dịch đã ghi nhận thành công. Lúc này:

| Chỉ tiêu | Số tiền | Ý nghĩa |
|---|---:|---|
| Phần NB dự kiến ở PB-01 | 400.000 | Giá trị dự kiến, chưa phải số cuối cùng |
| Tạm ứng NB thực nhận | 400.000 | Có tiền vào thật trong mô phỏng |
| Đã phân bổ TU-01 vào hóa đơn | 0 | Chưa có hóa đơn để phân bổ |
| Tạm ứng NB chưa phân bổ | 400.000 | Cần xử lý khi phát sinh hóa đơn phù hợp |
| Tiền thực nhận từ BH-A | 0 | Không biến bảo lãnh 900.000 thành đã thu |
| Tiền thực nhận từ BL-B | 0 | Không biến bảo lãnh 300.000 thành đã thu |

Màn hình có thể hiển thị tổng dự kiến và tiền tạm ứng cạnh nhau, nhưng không được tính “còn phải thu đã chốt” bằng bảng dự kiến. Khi trách nhiệm chưa chốt, phải nói rõ giá trị đang là ước tính.

### 6.3. Khi đã có hóa đơn và phân bổ được duyệt

Ở bước sau của cùng tình huống, giả định hóa đơn **HD-01** được lập với tổng 1.600.000 và phân bổ **PB-02** được duyệt cho hóa đơn với đúng số chia như PB-01. Đây là một sự kiện mới có căn cứ và người duyệt, không phải chuyển trạng thái tự động vì đã có bảo lãnh.

TU-01 được phân bổ toàn bộ 400.000 vào phần NB. Sau đó cơ sở thực nhận và phân bổ 500.000 từ BH-A, 300.000 từ BL-B:

| Bên chịu | Phần đã duyệt ở PB-02 | Tiền đã phân bổ cho HD-01 | Còn phải thu theo phân bổ hiện tại |
|---|---:|---:|---:|
| BH-A | 900.000 | 500.000 | 400.000 |
| BL-B | 300.000 | 300.000 | 0 |
| NB | 400.000 | 400.000 | 0 |
| **Tổng** | **1.600.000** | **1.200.000** | **400.000** |

Tạm ứng chưa phân bổ của TU-01 lúc này bằng 0. Đã nhận 1.200.000 không có nghĩa cả 1.600.000 đã được thanh toán; còn 400.000 của BH-A theo phân bổ hiện tại. Nếu đối chiếu sau này làm thay đổi trách nhiệm, phải lập phiên bản điều chỉnh, không sửa âm thầm PB-02.

### 6.4. Hủy một dòng đã có thu tiền

Giả định riêng cho nhánh kiểm thử: **DV-C chưa được thực hiện**, yêu cầu hủy đã qua bước xác nhận của người có thẩm quyền theo quy trình giả lập. Đây là quyết định hủy hành chính được cung cấp sẵn cho bài; hệ thống tài chính không tự quyết định dừng một hoạt động chăm sóc.

Chứng từ điều chỉnh giảm 200.000 tham chiếu HD-01 và dòng DV-C; phân bổ mới **PB-03** giảm phần BL-B 100.000 và NB 100.000. BH-A không chịu DV-C nên phần BH-A vẫn là 900.000.

| Bên chịu | Phần sau điều chỉnh | Tiền đã thu trước hoàn | Tiền hoàn đã thực hiện thành công | Tiền thu ròng | Còn phải thu |
|---|---:|---:|---:|---:|---:|
| BH-A | 900.000 | 500.000 | 0 | 500.000 | 400.000 |
| BL-B | 200.000 | 300.000 | 100.000 | 200.000 | 0 |
| NB | 300.000 | 400.000 | 100.000 | 300.000 | 0 |
| **Tổng** | **1.400.000** | **1.200.000** | **200.000** | **1.000.000** | **400.000** |

Các phép đối chiếu trong nhánh này:

```text
Phí ròng = 1.600.000 - 200.000 = 1.400.000
Phân bổ mới = 900.000 + 200.000 + 300.000 = 1.400.000
Tiền thu ròng = 1.200.000 - 200.000 = 1.000.000
Phí ròng = tiền thu ròng đã phân bổ + còn phải thu
         = 1.000.000 + 400.000 = 1.400.000
```

Chỉ áp dụng các đẳng thức này khi phạm vi đã chốt như tình huống: không còn tiền tạm ứng chưa phân bổ, không có khoản chưa xác định bên chịu và hai giao dịch hoàn đã thành công. Nếu mới duyệt yêu cầu hoàn thì phải ghi tiền còn giữ và khoản hoàn đang chờ riêng, chưa được giảm tiền thực bằng một giao dịch chưa hoàn tất.

Không xóa DV-C khỏi lịch sử, không sửa phiếu TU-01 thành 300.000 và không hoàn cả 200.000 cho NB. Việc trả tiền phải theo bên đã nộp, liên kết giao dịch gốc và phương án hoàn được duyệt; bảng mô phỏng đã giả định NB và BL-B tự nộp đúng phần của mình. Nếu có người nộp thay, cần đối chiếu người nhận hoàn theo quy trình riêng, không suy trực tiếp từ tên bên chịu phí.

Việc hủy cũng phải được chuyển đến người phụ trách bảo lãnh để điều chỉnh phạm vi liên quan. Không tự coi 100.000 giảm của BL-B là một hạn mức có thể dùng lại cho dịch vụ khác khi chưa có căn cứ từ phía phát hành.

### 6.5. Quyết định thiết kế và tiêu chí nghiệm thu của ca

Ba điểm thiết kế giải thích vì sao phải giữ các bảng và chứng từ riêng:

1. **PB-01 không thay PB-02:** Quầy tiếp nhận cần thông báo ước tính sớm, nhưng hóa đơn và quyết định phân bổ được duyệt phát sinh sau. Liên kết hai phiên bản giúp giải thích chênh lệch mà không biến dự kiến thành nghĩa vụ đã chốt.
2. **Tiền được theo dõi theo giao dịch và bên nộp:** TU-01 tồn tại trước HD-01 nên phải có số dư chưa phân bổ. Sau hủy, hoàn 100.000 cho BL-B và 100.000 cho NB bảo toàn nguồn tiền; không lấy số tổng để hoàn cho một bên hoặc bù sang khoản BH-A còn nợ.
3. **Thay đổi tạo sự kiện mới:** Điều chỉnh HD-01, PB-03 và từng giao dịch hoàn có người thực hiện, người duyệt, lý do và tham chiếu gốc. Nhờ đó có thể tái dựng cả thời điểm trước hủy, lúc hoàn còn chờ và sau hoàn; không cần sửa đè phiếu thu hay xóa dòng dịch vụ.

| Mã | Given — Dữ kiện | When — Sự kiện | Then — Kết quả nghiệm thu |
|---|---|---|---|
| AC-01 | XM-01 khớp; BL-A/1 và BL-B/1 có phạm vi đã nêu | Tiếp nhận ghi PB-01 | Hiển thị dự kiến BH-A 900.000, BL-B 300.000, NB 400.000; tiền của hai bên thứ ba vẫn bằng 0 |
| AC-02 | TU-01 thu thành công 400.000; chưa có HD-01 | Thu ngân mở bảng tiền | Hiển thị chưa phân bổ 400.000; không đánh dấu hóa đơn đã thanh toán |
| AC-03 | HD-01 và PB-02 đã được duyệt; đủ giao dịch thu ở mục 6.3 | Phân bổ thu vào hóa đơn | BH-A còn 400.000; NB và BL-B còn 0; TU-01 chưa phân bổ bằng 0 |
| AC-04 | Hủy DV-C đã được người có thẩm quyền xác nhận | Lập chứng từ giảm và PB-03 | Phí ròng 1.400.000; phần BH-A 900.000, BL-B 200.000, NB 300.000; giữ DV-C trong lịch sử |
| AC-05 | PB-03 hợp lệ; hai khoản hoàn mới được duyệt, chưa chuyển | Đối soát trước khi hoàn thành công | Giữ tiền thực đã nhận 1.200.000 và hoàn chờ BL-B 100.000, NB 100.000 riêng; không báo tiền thu ròng 1.000.000 |
| AC-06 | Hai khoản hoàn ở AC-05 đã thành công | Đối soát lại theo từng bên | Tiền thu ròng 1.000.000; BH-A còn 400.000; phí ròng bằng thu ròng đã phân bổ cộng khoản còn phải thu |
| AC-07 | Nguồn xác minh lỗi hoặc phản hồi chưa đủ | Quá hạn xử lý nội bộ | Có ngoại lệ, chủ việc và cảnh báo; không tự đẩy phần chưa rõ sang NB hoặc phát sinh khóa chăm sóc |

Nhánh biên AC-05 cần trạng thái trung gian riêng: nếu chỉ hoàn BL-B thành công thì tiền thu ròng mới là 1.100.000, NB còn chờ hoàn 100.000 và BH-A vẫn còn phải thu 400.000. Khi đó phải trình bày ba khoản riêng; phép đối chiếu đầy đủ là `1.400.000 = 1.100.000 + 400.000 - 100.000`, không sử dụng đẳng thức rút gọn dành cho lúc đã hoàn xong. Khoản chờ hoàn không được cấn trừ âm thầm giữa các bên.

## 7. Các ngoại lệ đặc trưng ở thời điểm tiếp nhận

| Tình huống | Xử lý nghiệp vụ phù hợp | Sai lầm cần tránh |
|---|---|---|
| Nguồn tra cứu không phản hồi | Lưu mã yêu cầu, lỗi, lần thử và việc cần theo dõi; tiếp tục bàn giao hành chính song song với chăm sóc | Ghi “không có bảo hiểm” hoặc giữ người bệnh chờ chăm sóc |
| Ảnh/tệp cũ không rõ nguồn | Ghi là bằng chứng chờ kiểm tra; xác minh nguồn, phạm vi và thời điểm | Đánh dấu đã được bảo lãnh vì nhìn thấy một con dấu hoặc số tiền |
| Thông tin người trên phản hồi không khớp | Tạm dừng sử dụng phản hồi đó cho phân bổ; giao người có quyền đối chiếu | Sửa thông tin người bệnh cho giống phản hồi |
| Chỉ chấp thuận một phần dịch vụ | Đánh dấu rõ từng dòng được/chưa được chấp thuận và phần đang làm rõ | Tô cả lượt màu xanh rồi thu phần còn lại từ NB như đã chốt |
| Có hai bên cùng nói có thể chi trả | Xây dựng thứ tự và cách phân bổ theo căn cứ của tình huống, cần người duyệt | Cộng hai khoản vào cùng một phần phí để tổng phân bổ vượt tổng dòng |
| Phản hồi cũ đến sau phản hồi mới | Lưu lại, kiểm tra phiên bản; không tự kích hoạt bản cũ | Dùng thời điểm nhận để khôi phục một bảo lãnh đã bị thay thế |
| Bổ sung một dòng dịch vụ | Xác định dòng mới có trong phạm vi không; xin điều chỉnh khi cần | Mặc định nhãn chấp thuận ở cấp lượt bao gồm mọi dòng phát sinh |
| Hồ sơ trùng được gộp sau xác minh | Lưu người duyệt, ánh xạ mã cũ/mới, giữ chứng cứ nguồn; kiểm tra lại liên kết bảo lãnh bị ảnh hưởng | Chuyển mọi bảo lãnh của hai hồ sơ sang một lượt hoặc cộng hạn mức |
| Gửi trùng từ hai quầy | Nhận diện theo yêu cầu và phạm vi; hợp nhất việc theo dõi, giữ lịch sử | Sinh hai khoản phải thu từ hai phản hồi cho cùng một nghĩa vụ |
| Kết quả dịch vụ có bản điều chỉnh | Giữ chuỗi phiên bản kết quả; chỉ xem xét lại tài chính nếu thay đổi thật sự ảnh hưởng phạm vi/chứng từ | Sửa nội dung chuyên môn để phù hợp bảo lãnh hoặc gửi rộng bản kết quả cũ |
| Yêu cầu hoàn đã duyệt nhưng ngân hàng báo thất bại | Giữ khoản hoàn ở trạng thái chưa hoàn tất, xử lý lại có đối soát chống trùng | Ghi đã hoàn rồi thực hiện thêm lần nữa mà không kiểm tra |

Ở nhánh điều chỉnh kết quả, bộ phận tiếp nhận chỉ cần biết có việc tài chính/hồ sơ phải rà soát và phiên bản nào là hiện hành trong phạm vi được phép. Không vì nhu cầu đối chiếu mà cấp toàn bộ quyền đọc kết quả cho nhân viên thu ngân.

## 8. Quyền tối thiểu và dấu vết trách nhiệm

Bảng sau là đề xuất phân vai cho hệ thống giả lập, không phải mô tả bắt buộc của mọi cơ sở:

| Vai trò | Quyền tối thiểu đề xuất | Không mặc định được làm |
|---|---|---|
| Tiếp nhận | Xem định danh cần đối chiếu, lập yêu cầu, xem kết luận hành chính và cảnh báo còn chờ của lượt được giao | Chốt trách nhiệm tài chính cuối, duyệt hoàn, xuất toàn bộ hồ sơ chuyên môn |
| Phụ trách bảo hiểm/bảo lãnh | Xem dữ liệu cần cho xác minh, theo dõi phản hồi, đề xuất phân bổ và yêu cầu bổ sung trong phạm vi được giao | Sửa phản hồi gốc của bên phát hành hoặc ghi nhận tiền đã thu |
| Người duyệt phân bổ | Duyệt phân bổ/điều chỉnh kèm căn cứ theo thẩm quyền của tình huống | Đánh dấu tiền vào mà không có giao dịch thu |
| Thu ngân | Xem phần cần thu, nhận tạm ứng, phân bổ tiền theo quyết định hợp lệ, lập đề nghị hoàn | Sửa người thụ hưởng trên bảo lãnh hoặc thay đổi kết quả dịch vụ |
| Người duyệt hoàn | Xem chứng từ thu, điều chỉnh, người nộp/nhận và duyệt trong phạm vi được giao | Xóa lịch sử để làm cân số |
| Người kiểm tra/đối soát | Đọc chuỗi yêu cầu, phản hồi, phiên bản phân bổ và chứng từ cần thiết | Dùng quyền đọc để phát tán dữ liệu hoặc thay đổi nguồn |

Đối với khoản có rủi ro, mô hình cần quy định tách người đề nghị với người duyệt và giới hạn theo cơ sở, lượt hoặc số tiền giả lập được giao. Không cấp quyền toàn hệ thống chỉ vì người dùng cần xử lý một hồ sơ ngoại lệ.

Nhật ký cần trả lời được:

- Ai xem, nhập, gửi, phê duyệt hoặc thay đổi; dùng vai trò nào và cho mục đích gì.
- Đang tác động vào người bệnh, lượt, yêu cầu, phản hồi và phiên bản phân bổ nào.
- Giá trị trước/sau, lý do và liên kết phê duyệt đối với thay đổi nghiệp vụ.
- Những dữ liệu nào được gửi ra ngoài, gửi cho bên nào, theo yêu cầu nào và kết quả gửi ra sao.
- Khoản thu/hoàn nào liên quan, trạng thái xử lý và khóa nhận diện chống ghi trùng.

Dấu vết nên tham chiếu bằng chứng được bảo vệ thay vì chép số định danh đầy đủ, tệp đính kèm hoặc kết quả chuyên môn vào mọi dòng nhật ký. Việc thu hồi quyền của nhân viên phải ngăn các truy cập mới; lịch sử hành động đã thực hiện vẫn được giữ để kiểm tra.

## 9. Màn hình và bàn giao cần thể hiện gì?

Một màn hình tiếp nhận hữu ích chia thành các khối có nhãn rõ:

1. **Ngữ cảnh:** mã người bệnh, lượt và cơ sở đang thao tác; liên kết lịch hẹn chỉ để tham chiếu.
2. **Xác minh:** câu hỏi đã gửi, nguồn, kết quả và thời điểm áp dụng; nhãn cảnh báo cũ/thiếu dữ kiện nhìn thấy được, không chỉ dùng màu.
3. **Bảo lãnh:** từng bên phát hành, phiên bản đang dùng, phạm vi dòng dịch vụ, giới hạn và điều kiện còn chờ.
4. **Tài chính:** phân bổ dự kiến hay đã duyệt; phần của từng bên và phần chưa xác định; tiền tạm ứng, đã phân bổ, còn phải thu và hoàn chờ xử lý được tách riêng.
5. **Việc tiếp theo:** chủ việc, lý do còn chờ, yêu cầu đang mở và điểm nhận bàn giao. Luồng chăm sóc không phụ thuộc vào việc khối tài chính có màu xanh hay chưa.

Ví dụ bản bàn giao tại tiếp nhận cho LK-G070:

```text
Người/lượt: NB-G014 / LK-G070
Xác minh: XM-01 phù hợp với câu hỏi đã gửi; cần theo dõi độ mới
Bảo lãnh: BL-A/1 tối đa 900.000; BL-B/1 tối đa 300.000
Phạm vi: chỉ ba dòng DV-A, DV-B, DV-C của yêu cầu hiện tại
Phân bổ: PB-01, DỰ KIẾN; BH-A 900.000, BL-B 300.000, NB 400.000
Tiền: TU-01 đã nhận 400.000 từ NB, chưa phân bổ hóa đơn
Tiền từ BH-A/BL-B: chưa nhận
Việc tiếp: phụ trách bảo lãnh theo dõi điều kiện đối chiếu;
          thu ngân chỉ phân bổ TU-01 khi có hóa đơn/căn cứ được duyệt
Chăm sóc: vận hành theo luồng riêng, không khóa vì việc tài chính còn chờ
```

Bản bàn giao không cần chứa số định danh đầy đủ hoặc bản sao kết quả chuyên môn. Người nhận phải có quyền mở bằng chứng liên quan; một đường dẫn được chia sẻ không được tự mở rộng quyền xem.

## 10. Các điểm kiểm chứng cho thiết kế nghiệp vụ

Các tình huống sau giúp kiểm tra hệ thống có giữ đúng ý nghĩa của dữ liệu hay không:

| Dữ kiện thử giả lập | Kết quả cần quan sát |
|---|---|
| XM-01 phù hợp, yêu cầu bảo lãnh vẫn chờ | Hai trạng thái tách biệt; không có nhãn khẳng định đã được chi trả |
| Phê duyệt 900.000, không có giao dịch thu | Tiền thực nhận BH-A bằng 0 |
| TU-01 đã nhận nhưng chưa có hóa đơn | Tiền chưa phân bổ là 400.000; không tự tạo khoản thanh toán hóa đơn |
| Đánh giá bằng chứng ở 08:29 và đúng 08:30 | Theo cấu hình giả lập, mốc đầu còn mới, mốc sau cần kiểm tra lại; không đổi thành mất quyền lợi |
| Một dòng yêu cầu bảo lãnh bị loại khỏi phạm vi | Chỉ dòng liên quan được gắn cảnh báo và việc xử lý; không tự chuyển toàn bộ phí sang NB |
| Hai phản hồi đến ngược thứ tự phiên bản | Giữ bản hiện hành đúng quan hệ thay thế; lưu bản cũ để truy vết |
| Tình huống HD-01 sau hai lần hoàn thành công | Phí ròng 1.400.000; tiền thu ròng 1.000.000; BH-A còn 400.000; không còn tạm ứng chưa phân bổ |
| Hoàn cho NB mới được duyệt, chưa chuyển thành công | Thể hiện còn chờ hoàn 100.000 cho NB; không báo đã hoàn đủ |
| Tiếp nhận thử mở bản kết quả không thuộc quyền | Bị từ chối, có nhật ký phù hợp; vẫn xem được trạng thái hành chính cần thiết |
| Nguồn xác minh ngừng phản hồi | Có việc ngoại lệ và người nhận bàn giao; không phát sinh chặn chăm sóc tự động |

Thiết kế đạt mục tiêu khi người tiếp nhận có thể nói rõ **đã xác minh điều gì, ai phê duyệt phần nào, ai dự kiến chịu phí và tiền nào thực sự đã nhận**, đồng thời chỉ ra phần còn chờ mà không đánh đồng nó với kết luận từ chối quyền lợi. Tất cả các kết luận đều phải truy được về đúng người, đúng lượt, đúng phạm vi và đúng phiên bản bằng chứng.

## Lỗi thường gặp và cách sửa

| Lỗi / biểu hiện sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Một nhãn “BH OK” dùng cho cả xác minh, bảo lãnh và thu tiền | Gộp các bằng chứng khác nhau làm nhân viên hứa chi trả khi mới xác minh thông tin | Tách bốn khối trạng thái; thay “đã thanh toán 900.000” bằng “bảo lãnh tối đa 900.000, thực nhận 0” khi chưa có giao dịch thu |
| Cộng hạn mức hai bên hoặc tự đẩy phần chưa rõ sang NB | Không chia đến dòng phí nên có thể vượt giá trị dịch vụ hoặc thu sai bên | Kiểm tổng từng dòng, lưu phần chưa xác định; chỉ duyệt phiên bản phân bổ khi có căn cứ, không dùng hạn mức để tạo tiền hay khoản phải thu tự động |
| Dùng phản hồi đến cuối và tính độ mới từ lúc nhận | Nhầm thứ tự truyền với thứ tự phát hành có thể khôi phục bản cũ, kéo dài thời gian dùng bằng chứng | Giữ cả ba mốc thời gian; kiểm quan hệ thay thế, giới hạn hiệu lực và ngưỡng nội bộ; thiếu thứ tự thì giao xử lý mâu thuẫn, không tự chọn bản thuận lợi hơn |
| Sửa TU-01 từ 400.000 thành 300.000 sau hủy hoặc ghi đã hoàn khi mới duyệt | Làm mất dấu tiền vào, che khoản còn giữ và gây nguy cơ hoàn lặp | Giữ phiếu gốc; tạo điều chỉnh và giao dịch hoàn tham chiếu gốc; chỉ giảm tiền thực khi hoàn thành công, đối soát mã giao dịch trước khi thử lại |
| Hoàn toàn bộ tiền giảm cho NB hoặc lấy dư BL-B bù nợ BH-A | Nhầm bên chịu phí với người nộp; bù chéo làm tổng có vẻ cân nhưng từng bên sai | Đối chiếu từng bên và người nộp thực tế; ở ca mẫu hoàn BL-B 100.000, NB 100.000, giữ BH-A còn 400.000; nộp thay phải qua phương án hoàn được duyệt |
| Cho thu ngân đọc toàn bộ kết quả hoặc chặn chăm sóc khi nguồn lỗi | Dùng nhu cầu tài chính để mở rộng quyền và điều khiển luồng chuyên môn | Chỉ cấp trạng thái hành chính cần thiết theo lượt; thử quyền từ chối đọc kết quả, ghi nhật ký; tạo việc ngoại lệ có người nhận thay cho khóa chăm sóc tự động |

## Bài thực hành

Các bài sau độc lập với ca LK-G070 và độc lập với nhau. Mã, tiền, thời hạn và quyết định được cho sẵn chỉ phục vụ kiểm thử, không áp dụng chính sách bảo hiểm thực tế. Mọi mốc trong mỗi bài dùng cùng ngày D và múi giờ giả lập UTC+07:00, trừ khi đề nêu khác.

### Bài 1. Lập bản bàn giao không hứa vượt bằng chứng

**Đầu vào:** NB-T01 ở LK-T01 có phản hồi XM-T01 khớp đúng người, đúng câu hỏi; nguồn phát hành 09:00, áp dụng 09:00–17:00. Ngưỡng kiểm tra lại nội bộ là 20 phút từ lúc nguồn phát hành, đang đánh giá lúc 09:10. Yêu cầu bảo lãnh cho DV-X giá dự kiến 500.000 đang chờ; chưa có bảng phân bổ được duyệt. NB đã nộp tạm ứng 200.000 thành công, chưa có hóa đơn; chưa nhận tiền bên thứ ba. Chủ việc bảo lãnh được giao cho vai trò phụ trách bảo lãnh ca sáng.

**Đầu ra:** Viết bản bàn giao 5–7 dòng thể hiện xác minh, bảo lãnh, phân bổ, tiền thực/chưa phân bổ, chủ việc và ranh giới chăm sóc. Nêu một câu không được thông báo cho NB và lý do.

### Bài 2. Xử lý ranh giới độ mới và phiên bản đến ngược

**Đầu vào:** XM-T02 được phát hành 10:00, nhận 10:04, khoảng áp dụng nguồn ghi 09:00–12:00; ngưỡng nội bộ là 15 phút từ lúc phát hành và hết mới đúng tại ngưỡng. Cùng lượt, bảo lãnh BL-T02/v2 phát hành 10:05, nhận 10:06 và ghi rõ thay thế v1. Bản v1 phát hành 09:50 lại đến lúc 10:16. Hai bản đều khớp người và lượt; không có sự kiện hủy v2.

**Đầu ra:** Lập ba dòng kiểm thử: độ mới XM-T02 lúc 10:14:59, lúc 10:15:00 và bản bảo lãnh được giữ hiện hành sau 10:16. Mỗi dòng nêu kết luận, bằng chứng được giữ và hành động tiếp theo. Không suy diễn hạn mức vì đề không cho số tiền.

### Bài 3. Đối chiếu từng bên khi hoàn thất bại

**Đầu vào:** HD-T03 ban đầu 1.000.000; phân bổ đã duyệt BH-T03 chịu 600.000, NB chịu 400.000. Đã thực nhận và phân bổ BH-T03 450.000, NB 400.000; mỗi bên tự nộp, không có tạm ứng chưa phân bổ. Một dòng chưa thực hiện trị giá 200.000 được hủy hành chính hợp lệ; phần giảm được duyệt là BH-T03 120.000 và NB 80.000. Cơ sở lập điều chỉnh hợp lệ, cho phép áp dụng tiền đã nhận vào phần còn lại của cùng bên. Khoản dư NB 80.000 đã được duyệt hoàn nhưng giao dịch hoàn thất bại; BH-T03 chưa có khoản dư. Không có phí, thu hay điều chỉnh nào khác.

**Đầu ra:** Lập bảng sau điều chỉnh gồm phần mới, tiền còn giữ, còn phải thu và hoàn chờ của từng bên; giải thích vì sao không hoàn 120.000 cho BH-T03. Tính lại bảng sau khi hoàn NB 80.000 thành công và viết phép đối chiếu tổng ở cả hai thời điểm.

### Bài 4. Thiết kế ngoại lệ định danh, gửi trùng và quyền xem

**Đầu vào:** Có hai lịch hẹn LH-T04a/LH-T04b bị nghi trùng và hai hồ sơ NB-T04a/NB-T04b chưa được phép gộp. Lượt tiếp nhận LK-T04 hiện gắn NB-T04a. Hai quầy đã gửi YC-T04a và YC-T04b cho cùng LK-T04, cùng dòng DV-Z và cùng mục đích; cần kiểm tra là gửi trùng hay hai nghĩa vụ khác nhau, chưa có khoản thu. Phản hồi của YC-T04b lại mang định danh NB-T04b. Trong LK-T04, nguồn quản lý kết quả được phép đã đánh dấu KQ-T04/v2 thay v1; thu ngân chỉ được xem trạng thái hành chính “có bản điều chỉnh cần rà soát”, không được mở nội dung kết quả.

**Đầu ra:** Viết ít nhất bốn tiêu chí Given–When–Then phủ sai định danh, yêu cầu nghi trùng, quyền xem kết quả và bàn giao không chặn chăm sóc. Chỉ rõ ai nhận việc, bằng chứng phải giữ; không tự kết luận hai hồ sơ là một hoặc tự phân bổ phí khi chưa có căn cứ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Một bản bàn giao đạt yêu cầu:

```text
Người/lượt: NB-T01 / LK-T01; DV-X dự kiến 500.000.
Xác minh: XM-T01 khớp phạm vi; lúc 09:10 còn mới, cần kiểm tra lại từ 09:20.
Bảo lãnh: yêu cầu đang chờ, chưa có chấp thuận cho DV-X.
Phân bổ: chưa có bảng được duyệt; chưa chốt phần NB hoặc bên thứ ba chịu.
Tiền: đã nhận NB 200.000, chưa phân bổ 200.000; tiền bên thứ ba bằng 0.
Việc tiếp: phụ trách bảo lãnh ca sáng theo dõi yêu cầu và điều kiện còn chờ.
Chăm sóc: theo luồng riêng, không khóa vì bảo lãnh chưa phản hồi.
```

Không nói “NB còn phải trả 300.000 đã chốt” hoặc “bên bảo lãnh sẽ trả 300.000”: giá dự kiến trừ tạm ứng không chứng minh phần trách nhiệm của bất kỳ bên nào. Khoảng áp dụng đến 17:00 không xóa ngưỡng phải kiểm tra lại lúc 09:20.

**Bài 2.** Kết quả kiểm thử:

| Mốc | Kết luận | Bằng chứng giữ và hành động |
|---|---|---|
| 10:14:59 | XM-T02 còn mới theo cấu hình, vẫn trong khoảng nguồn nêu | Giữ nguồn, thời điểm phát hành/nhận và phạm vi; chỉ dùng cho đúng câu hỏi |
| 10:15:00 | XM-T02 cần kiểm tra lại, không phải kết luận mất quyền lợi | Giữ XM-T02 làm lịch sử, lập/theo dõi yêu cầu mới, không dùng 10:04 để kéo ngưỡng đến 10:19 |
| Sau 10:16 | BL-T02/v2 vẫn hiện hành theo quan hệ thay thế đã cho | Lưu v1 như bản cũ đến muộn; không phục hồi v1, không lấy trạng thái độ mới của XM-T02 thay trạng thái bảo lãnh |

Giờ nhận muộn không thay quan hệ phiên bản. Đề không cung cấp hiệu lực chi tiết hay số tiền của v2 nên không được tự thêm kết luận về các trường đó.

**Bài 3.** Đơn vị: đồng giả lập. Sau giảm, phần BH-T03 là `600.000 - 120.000 = 480.000`, NB là `400.000 - 80.000 = 320.000`, tổng 800.000.

| Bên | Phần mới | Tiền còn giữ khi hoàn thất bại | Còn phải thu | Hoàn chờ |
|---|---:|---:|---:|---:|
| BH-T03 | 480.000 | 450.000 | 30.000 | 0 |
| NB | 320.000 | 400.000 | 0 | 80.000 |
| **Tổng** | **800.000** | **850.000** | **30.000** | **80.000** |

BH-T03 chưa nộp đủ phần mới nên không có tiền dư để hoàn; 120.000 là giảm trách nhiệm, không phải tiền đã nhận phải hoàn tương ứng. NB có dư 80.000, nhưng giao dịch thất bại nên cơ sở vẫn giữ số tiền đó và phải theo dõi hoàn chờ. Không bù dư NB vào nợ BH-T03.

Trước khi hoàn thành công, đối chiếu trong đúng phạm vi đề cho: `800.000 = 850.000 + 30.000 - 80.000`. Sau khi đã đối soát giao dịch cũ và hoàn NB thành công một lần, bảng là:

| Bên | Phần mới | Tiền thu ròng sau hoàn | Còn phải thu | Hoàn chờ |
|---|---:|---:|---:|---:|
| BH-T03 | 480.000 | 450.000 | 30.000 | 0 |
| NB | 320.000 | 320.000 | 0 | 0 |
| **Tổng** | **800.000** | **770.000** | **30.000** | **0** |

Đối chiếu sau hoàn: `800.000 = 770.000 + 30.000`. Nhật ký giữ chứng từ giảm, phiên bản phân bổ, lần hoàn thất bại và giao dịch hoàn thành công liên kết với nhau, vì xóa lần lỗi sẽ làm mất bằng chứng chống hoàn trùng.

**Bài 4.** Bộ nghiệm thu gợi ý:

| Given | When | Then |
|---|---|---|
| LK-T04 gắn NB-T04a, phản hồi YC-T04b mang NB-T04b | Nhân viên đối chiếu phản hồi | Chưa dùng phản hồi cho phân bổ; giao tiếp nhận và người có thẩm quyền định danh làm rõ; giữ phản hồi gốc và sai lệch, không sửa để khớp |
| YC-T04a/YC-T04b có cùng lượt, dòng và mục đích | Phụ trách bảo lãnh kiểm tra nghi gửi trùng | Đối soát mã, nguồn và phạm vi; nếu xác nhận trùng thì liên kết vào một việc theo dõi, giữ cả hai lịch sử, không cộng hai phản hồi thành hai khoản phải thu |
| Hai lịch hẹn và hai hồ sơ còn nghi trùng, chưa có phê duyệt | Nhân viên đề nghị gộp | Chuyển việc cho vai trò có quyền rà soát; chưa gộp hoặc cộng hạn mức, giữ ánh xạ ứng viên và lịch hẹn để kiểm chứng |
| Thu ngân chỉ có quyền trạng thái hành chính | Mở nội dung KQ-T04/v2 hoặc v1 | Từ chối đọc nội dung, ghi nhật ký phù hợp; vẫn thấy có bản điều chỉnh cần rà soát, không gửi bản v1 ra ngoài |
| Ngoại lệ định danh và phản hồi chưa xử lý xong | Bàn giao LK-T04 | Nêu rõ chủ việc định danh/bảo lãnh, mã bằng chứng và điều kiện còn chờ; theo dõi luồng chăm sóc riêng, không phát sinh khóa tự động |

KQ-T04/v2 được giữ là bản hiện hành theo nguồn có thẩm quyền; bản v1 vẫn phục vụ truy vết đúng quyền. Việc kết quả đổi phiên bản không tự tạo điều chỉnh tiền: phụ trách có thẩm quyền chỉ rà soát tài chính khi phạm vi hoặc chứng từ thực sự bị ảnh hưởng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phản hồi “đủ điều kiện” không thay được phê duyệt bảo lãnh và chứng từ thu?
2. Vì sao phải lưu riêng thời điểm áp dụng, thời điểm phát hành và thời điểm nhận phản hồi?
3. Đã nhận tạm ứng nhưng chưa phân bổ có ý nghĩa gì đối với trạng thái thanh toán hóa đơn?
4. Vì sao bảng tổng cân vẫn chưa chứng minh đối chiếu từng bên là đúng?
5. Nếu ngữ cảnh dịch vụ thay đổi hoặc nguồn xác minh ngừng trả lời, hệ thống phải bàn giao điều gì mà không tự quyết định chăm sóc?
6. Có bản kết quả điều chỉnh thì bộ phận tài chính được sửa kết quả, đọc toàn bộ nội dung hoặc tự giảm phí không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Ba loại bằng chứng trả lời ba việc khác nhau.** Đủ điều kiện trả lời câu hỏi có giới hạn; bảo lãnh xác định phạm vi chấp thuận; chứng từ thu chứng minh giao dịch tiền. Không thể dùng một phản hồi để tự sinh hai kết luận còn lại.
2. **Hiệu lực, độ mới và thứ tự truyền có thể khác nhau.** Mốc áp dụng giới hạn ngữ cảnh, mốc phát hành dùng cho ngưỡng giả lập, mốc nhận cho biết quá trình giao nhận; phản hồi cũ đến muộn không được ghi đè bản mới chỉ vì nhận sau.
3. **Đó là tiền cơ sở đang giữ nhưng chưa gán cho hóa đơn cụ thể.** Phải hiện số dư chưa phân bổ; chỉ nghiệp vụ phân bổ có căn cứ mới làm tăng số đã thanh toán của hóa đơn, tránh dùng cùng khoản tạm ứng hai lần.
4. **Bù nhầm giữa các bên vẫn có thể giữ nguyên tổng.** Mỗi bên phải khớp phần được duyệt, tiền thực, còn phải thu và hoàn chờ; người nộp thay còn cần phương án hoàn riêng, không thể chỉ nhìn tổng tiền.
5. **Ghi phần nào còn dùng được, phần nào cần xác minh lại và giao chủ việc cụ thể.** Giữ mã yêu cầu, bằng chứng, lý do, điều kiện còn chờ và cảnh báo quá hạn; không tự chuyển phần chưa rõ sang NB hay dùng lỗi tài chính để khóa chăm sóc.
6. **Không tự có các quyền hoặc quyết định đó.** Quyền tài chính chỉ bao gồm dữ liệu hành chính cần thiết; chuỗi kết quả do vai trò có thẩm quyền quản lý. Chỉ điều chỉnh tài chính khi có căn cứ ảnh hưởng thực sự và quyết định hợp lệ, không sửa nội dung chuyên môn để làm khớp bảo lãnh.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi kết luận xác minh truy được đúng người bệnh, lượt, yêu cầu, nguồn và phạm vi được hỏi; lịch hẹn không được coi là lượt đã sử dụng quyền lợi.
- [ ] Bốn lớp xác minh, bảo lãnh, phân bổ và tiền có trạng thái độc lập; thông báo cho NB không hứa vượt bằng chứng.
- [ ] Kiểm thử đủ ba mốc thời gian, thời điểm đúng ngưỡng và phản hồi cũ đến sau; không kéo dài hiệu lực nguồn bằng cấu hình nội bộ.
- [ ] Phân bổ kiểm được tổng từng dòng và từng bên; phần chưa rõ vẫn có chủ việc, không tự biến thành phần NB chịu.
- [ ] Tạm ứng trước hóa đơn còn số dư chưa phân bổ; việc phân bổ không tạo thêm tiền thu hoặc dùng lại cùng khoản thu.
- [ ] Ca HD-01 giữ đúng phí ròng 1.400.000, thu ròng 1.000.000 và BH-A còn 400.000 sau hai khoản hoàn thành công.
- [ ] Hủy, điều chỉnh và hoàn giữ chứng từ gốc, quan hệ phiên bản, người duyệt và lý do; hoàn chờ/thất bại không được ghi đã hoàn.
- [ ] Kiểm riêng bên chịu phí, người nộp và người nhận hoàn; không bù chéo để che chênh lệch từng bên.
- [ ] Gửi trùng, nghi hồ sơ trùng, sai định danh và kết quả điều chỉnh có nhánh bàn giao; không tự gộp, cộng hạn mức hoặc sửa bằng chứng nguồn.
- [ ] Quyền xem kết quả và xuất bằng chứng được thử cả cho phép/từ chối; tài chính chưa rõ không phát sinh khóa chăm sóc tự động.
- [ ] Bài tập có đủ đầu vào, đáp án đối chiếu từng bên và ngoại lệ; mọi hạn mức, thời gian và số tiền được nhận diện rõ là giả lập.
- [ ] Nguồn tham khảo là tài liệu chính thức đúng phiên bản; không diễn giải chuẩn trao đổi dữ liệu thành luật, hợp đồng hoặc quy tắc bảo hiểm thật.

## Tài liệu tham khảo

Các nguồn dưới đây phục vụ đối chiếu khái niệm và ranh giới dữ liệu. Các bảng trạng thái, PB-01/PB-02/PB-03, ngưỡng độ mới và quy trình thu/hoàn trong bài là thiết kế giả lập, không phải quy định do HL7 ban hành. “Bảo lãnh” trong tình huống cũng không được coi là ánh xạ mặc định một-một với một tài nguyên FHIR.

1. [HL7 FHIR R4 — CoverageEligibilityRequest, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/coverageeligibilityrequest.html). Tra cứu sự khác nhau giữa hỏi hiệu lực tham gia, quyền lợi, yêu cầu chấp thuận trước và gửi yêu cầu xét duyệt cho một tập dịch vụ.
2. [HL7 FHIR R4 — CoverageEligibilityResponse, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/coverageeligibilityresponse.html). Tra cứu phạm vi phản hồi đủ điều kiện và quyền lợi; phân biệt với phản hồi xét duyệt/chấp thuận trong ClaimResponse.
3. [HL7 FHIR R4 — ClaimResponse, Scope and Usage](https://hl7.org/fhir/R4/claimresponse.html). Tra cứu khác biệt giữa phản hồi yêu cầu thanh toán, ước tính xét duyệt và chấp thuận trước; không xem chấp thuận trước là tiền đã về.
4. [HL7 FHIR R4 — PaymentReconciliation, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/paymentreconciliation.html). Tra cứu liên kết khoản thanh toán với các khoản được thanh toán/điều chỉnh để đối chiếu; phần ranh giới nêu rõ ClaimResponse không chứng minh tiền đã được trả.
