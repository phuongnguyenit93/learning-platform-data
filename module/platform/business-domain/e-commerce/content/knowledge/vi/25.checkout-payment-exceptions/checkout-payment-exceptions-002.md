# Xử lý thông báo thất bại đến sau thông báo thành công

> **Trọng tâm bài học:** Phân loại thông báo thất bại đến muộn theo đúng lần thử, khoản thu và bằng chứng thay vì cho tin nhận cuối ghi đè cả đơn. **Nguyên tắc cốt lõi:** Bảo toàn khoản thu đã xác minh, ghi riêng nghiệp vụ tài chính mới và chỉ đổi quyền giao hoặc nghĩa vụ của khách khi có căn cứ đúng phạm vi.

## Mục tiêu học tập

- Phân biệt thất bại của lần thử cũ, kết quả của bước chưa thu và một biến động tài chính mới sau khoản thu.
- Lập ma trận bằng chứng để phân xử kết quả trái chiều hoặc chuyển đối chiếu khi chưa đủ căn cứ.
- Tính tiền khả dụng, phần thiếu và nghĩa vụ hoàn từ giá từng đơn vị, khoản thu thật và các khoản phải trả khách.
- Thiết kế kết quả một lần cho thông báo gửi lại mà không nhân đôi đơn, giữ hàng, giao hàng hoặc hoàn tiền.
- Viết tiêu chí nghiệm thu bảo toàn quyền khách khi hủy một phần, thu thừa hoặc tranh chấp sản phẩm cuối.

## 1. Một thông báo đến sau không tự trở thành sự thật mới nhất

Khách đã được báo thanh toán thành công. Đơn được đưa sang bước chuẩn bị hàng. Vài phút sau, hệ thống nhận một thông báo thất bại và đổi toàn bộ đơn về “chưa thanh toán”. Nhân viên yêu cầu khách trả lại, trong khi bên thu tiền vẫn ghi nhận khoản thu thành công. Lỗi không nằm ở việc nhận thông báo thất bại; lỗi nằm ở cách gán thông báo đó cho nghĩa vụ của khách.

Trong thương mại điện tử, thời điểm **nhận được tin** không đồng nhất với thời điểm **nghiệp vụ phát sinh**, và một đơn có thể có nhiều lần thử trả tiền. Thông báo đến muộn có thể thuộc lần thử cũ, là bản phát lại của một sự kiện đã biết, chỉ nói về bước xác thực, hoặc phản ánh một thay đổi tài chính thực sự cần xử lý. Không thể dùng một quy tắc duy nhất “tin cuối cùng thắng” hoặc “đã thành công thì bỏ qua mọi tin khác”.

Bài học tập trung vào quyết định nghiệp vụ: thông báo thất bại tác động đến khoản thu nào, khách còn nợ bao nhiêu, quyền giao hàng có thay đổi không và khách cần được nói điều gì. Không xem thiết kế cổng thanh toán, giao thức tích hợp hoặc màn hình trạng thái là mục tiêu chính.

Kết quả cần xây dựng là một quy tắc xử lý có bằng chứng: giữ đúng các khoản thu thật, không thu lại phần khách đã trả, không giao thêm hàng và không xóa nghĩa vụ hoàn khi xuất hiện thông báo trái chiều.

## 2. Tách đối tượng trước khi so sánh hai kết quả

### 2.1. Năm lớp dữ kiện không được nhập làm một

| Lớp | Câu hỏi nghiệp vụ | Ví dụ | Điều không được suy ra |
|---|---|---|---|
| Đơn hàng | Khách mua gì, giá nào, bao nhiêu đơn vị còn được thực hiện? | Đơn DH-502 có hai dòng và phí giao | Một sự kiện thất bại làm mất mọi quyền của đơn |
| Nghĩa vụ thanh toán | Phần giá trị nào phải được bảo đảm, theo phương thức nào? | Tổng trả trước 930.000 VND | Mọi lần thử đều tương ứng một nghĩa vụ mới |
| Lần thử thanh toán | Khách hoặc hệ thống đang thực hiện cách trả nào cho phần tiền nào? | Lần A qua thẻ, lần B qua chuyển khoản | Lần A thất bại nghĩa là lần B cũng thất bại |
| Giao dịch tài chính | Có khoản giữ, khoản thu, khoản hoàn hay điều chỉnh thực tế nào? | Khoản thu C-B đã xác minh 930.000 VND | Hai tin thành công là hai khoản thu thật |
| Thông báo hoặc quan sát | Nguồn đang thông báo điều gì về đối tượng nào? | E-17 báo lần A thất bại, nhận sau E-21 | Tin nhận sau luôn có quyền ghi đè trạng thái hiện tại |

Một lần thử có thể phát sinh nhiều thông báo. Một đơn có thể có nhiều lần thử. Một khoản thu có thể được thông báo lại nhiều lần. Ngược lại, hai lần thử khác nhau có thể đều thu tiền thật và tạo khoản thu thừa. Vì vậy, chống xử lý trùng ở cấp thông báo không thay thế việc nhận diện giao dịch tài chính và nghĩa vụ của đơn.

### 2.2. Phải hỏi “thành công việc gì?”

Trước khi kết luận thất bại đến muộn có mâu thuẫn, cần giải nghĩa thông báo thành công trước đó:

- **Khách quay về trang thành công:** là trải nghiệm của khách, chưa đủ chứng minh cửa hàng đã thu tiền.
- **Xác thực thành công:** khách đã vượt bước kiểm tra cần thiết, chưa đồng nghĩa giao dịch đã thu.
- **Giữ tiền được chấp thuận:** nguồn thanh toán cho phép giữ một khoản trong điều kiện nhất định; chưa phải khoản thu đã hoàn tất.
- **Khoản thu thành công:** có bằng chứng khoản thu theo chính sách nguồn và đã đối chiếu đúng đơn, số tiền, tiền tệ.
- **Đối soát hoặc chuyển tiền cho nhà bán:** là giai đoạn khác với xác nhận thu từ khách; không được tự coi chậm chuyển tiền cho nhà bán là khách chưa trả.

Ví dụ: thông báo giữ tiền thành công rồi thông báo thu thất bại không nhất thiết là “thất bại cũ đến muộn”. Nó có thể là kết quả hợp lệ của bước tiếp theo. Nếu chính sách giao yêu cầu đã thu, đơn chưa đủ điều kiện tiền dù trước đó khách thấy một bước thành công.

Các nhãn cụ thể khác nhau theo phương thức và nguồn. Bản đặc tả phải có bảng ánh xạ ý nghĩa thực tế của nguồn đang dùng, không chỉ dịch chữ `success`, `failed`, `pending`.

## 3. Phân biệt trật tự nhận tin, trật tự nghiệp vụ và thay đổi giá trị

### 3.1. Ba mốc thời gian phục vụ ba câu hỏi khác nhau

1. **Mốc phát sinh tại nguồn:** nguồn mô tả nghiệp vụ xảy ra khi nào.
2. **Mốc nhận tại cửa hàng:** cửa hàng biết thông tin lúc nào và đã phản ứng ra sao.
3. **Mốc xác minh hoặc quyết định:** cửa hàng có đủ bằng chứng để thay đổi khoản thu, quyền giao hoặc thông báo khách khi nào.

Cần giữ cả ba khi nguồn có cung cấp. Thời gian nguồn giúp điều tra nhưng không phải chiếc khóa vạn năng: đồng hồ có thể khác nhau, một số nguồn chỉ có độ chính xác hạn chế và hai sự kiện có thể nói về hai đối tượng khác nhau. Một phiên bản hoặc thứ tự do nguồn cam kết cho **cùng đối tượng** có thể hỗ trợ phân xử; không suy một thứ tự chung cho mọi lần thử của đơn.

### 3.2. Mô hình sai “tin cuối thắng”

```text
Nhận E1: thành công  -> đơn đã trả
Nhận E2: thất bại    -> đơn chưa trả
```

Mô hình này thiếu ít nhất ba câu hỏi: E2 thuộc lần thử nào, E1 đã chứng minh khoản thu nào và E2 có bằng chứng làm thay đổi khoản thu đó hay không. Nó có thể khiến cửa hàng thu hai lần, giải phóng tồn đã bán, phục hồi mã giảm sai hoặc yêu cầu khách chứng minh lại khoản tiền đã được xác nhận.

Mô hình “thành công bất biến tuyệt đối” cũng sai. Khoản thu có thể có hoàn tiền, đảo giao dịch hoặc tranh chấp sau đó. Những nghiệp vụ ấy phải được nhận diện và ghi riêng; không được giấu đi chỉ để giữ một nhãn đã trả.

Nguyên tắc đúng là **bảo toàn sự thật đã xác minh và bổ sung nghiệp vụ mới có căn cứ**. Không xóa khoản thu lịch sử bằng một nhãn thất bại; cũng không coi mọi tín hiệu bất lợi là tin cũ vô hại.

## 4. Phân loại thông báo thất bại đến muộn

| Nhóm | Dấu hiệu cần xác minh | Cách xử lý khoản tiền | Tác động đến đơn và khách |
|---|---|---|---|
| Thuộc lần thử cũ khác lần đã thu | Khớp lần A; khoản thu C-B của lần B đã xác minh | Giữ C-B; ghi kết quả cuối của A theo bằng chứng | Không làm đơn thiếu tiền chỉ vì A thất bại |
| Bản phát lại của sự kiện đã biết | Cùng danh tính sự kiện và cùng nội dung liên quan | Không phát sinh thay đổi lần hai | Không gửi lại tin “hãy trả tiền”, không tạo lại quyền giao |
| Cùng lần thử nhưng nói về bước trước | Nguồn phân biệt bước xác thực, giữ tiền, thu tiền; có lịch sử phù hợp | Giữ khoản thu đã xác minh, lưu diễn biến cũ | Không dùng lỗi bước cũ để xóa khoản thu mới |
| Cùng đối tượng, kết quả hiện tại mâu thuẫn chưa giải thích được | Cùng mã tham chiếu nhưng một nơi báo đã thu, nơi khác báo không thu | Giữ dữ kiện lịch sử, đánh dấu cần đối chiếu; không tự tạo khoản âm hoặc hoàn | Theo chính sách kiểm soát rủi ro; không đòi khách trả lại khi chưa kết luận |
| Thành công trước đó chưa phải đã thu | Chỉ có trang trả về, xác thực hoặc giữ tiền | Chưa cộng vào khoản đã thu; xác minh đúng bước tài chính | Chờ hoặc yêu cầu bước tiếp theo đúng chính sách, không nói “đã thu rồi bị mất” |
| Phản ánh nghiệp vụ tài chính mới | Có bằng chứng đảo, hoàn, hủy quyền thu hoặc tranh chấp với nghĩa rõ ràng | Ghi nghiệp vụ mới đúng loại, liên kết khoản gốc | Đánh giá quyền giao/hậu mãi theo chính sách tương ứng, không gọi chung là lỗi cũ |
| Không khớp được đơn, lần thử hoặc tiền tệ | Thiếu khóa liên kết, sai đơn vị tiền hoặc nguồn không được xác minh | Không tự gán vào một khoản thu đang có | Đưa vào xử lý ngoại lệ; bảo vệ thông tin khách và không sửa đơn đoán mò |

“Không thay đổi đơn” không có nghĩa xóa hoặc không lưu thông báo. Cửa hàng vẫn cần biết đã nhận gì, phân loại bằng căn cứ nào và ai hoặc quy tắc nào quyết định không tạo tác động mới.

## 5. Hồ sơ bằng chứng tối thiểu và quy tắc kết luận

### 5.1. Bộ câu hỏi phải trả lời được

Đối với hai kết quả trái chiều, người phân tích cần yêu cầu hồ sơ đủ để trả lời:

- Nguồn đã được xác minh theo cơ chế của bên cung cấp chưa? Thông báo do khách chụp màn hình không thay thế bằng chứng từ nguồn thu tiền.
- Mã đơn, nghĩa vụ, lần thử và giao dịch có liên hệ ra sao? Có đang gán cùng một mã đơn cho hai lần thử khác nhau không?
- “Thất bại” mô tả thao tác gì, ở cấp độ nào và có phải kết luận cuối theo hợp đồng nguồn không?
- Số tiền và tiền tệ có khớp không? Một khoản VND không được cộng như một khoản USD chỉ vì giá trị số giống nhau.
- Có khoản thu thật đã xác minh không? Có khoản hoàn, đảo hoặc điều chỉnh tài chính liên quan không?
- Cùng sự kiện hoặc cùng giao dịch đã từng được xử lý chưa? Nếu có, đã tạo những tác động gì?
- Đơn còn hiệu lực không, hàng đã được giữ/giao/hủy bao nhiêu, còn nghĩa vụ hoàn nào?
- Có kết quả tra cứu hiện tại hoặc đối chiếu vận hành giúp giải quyết mâu thuẫn không? Nếu vẫn chưa rõ, ai nhận việc và khi nào kiểm tra lại?

Đây là yêu cầu về chứng cứ và trách nhiệm nghiệp vụ, không phải một thiết kế cơ sở dữ liệu bắt buộc. Nhóm triển khai có thể hiện thực khác nhau nhưng phải tái dựng được cùng kết luận.

### 5.2. Không tự chọn một nguồn thắng trong mọi trường hợp

Bản đặc tả cần nêu nguồn nào đủ thẩm quyền cho từng sự thật: trang trả về không chứng minh đã thu; hồ sơ giao dịch đã xác minh và tra cứu từ nguồn thu có thể cung cấp bằng chứng về khoản thu; đối soát vận hành giúp giải quyết khoản chưa rõ. Tuy nhiên, một lệnh tra cứu bị lỗi hoặc không tìm thấy ngay không tự phủ nhận khoản thu đã xác minh trước đó.

Nếu bằng chứng xung đột thực sự, cần ghi rõ trạng thái **cần đối chiếu**, phạm vi bị ảnh hưởng và hành động tạm thời. Không gọi thất bại chỉ vì đã chờ quá số phút tùy ý. Mốc chuyển cấp hỗ trợ là hạn xử lý của cửa hàng, không phải bằng chứng rằng tiền chưa được thu.

### 5.3. Quy tắc bảo toàn

1. Một khoản thu đã xác minh chỉ được ghi nhận một lần theo danh tính giao dịch thật.
2. Một thông báo thất bại không tự tạo khoản hoàn hoặc giảm khoản đã thu.
3. Một lần thử thất bại không tự xóa khoản thu của lần thử khác.
4. Một nghiệp vụ hoàn/đảo có bằng chứng được ghi riêng, không sửa lịch sử thành “chưa từng thu”.
5. Chỉ phần nghĩa vụ còn thiếu đã được kết luận mới có thể được yêu cầu trả tiếp theo chính sách; phần chưa rõ không được mặc nhiên tính thành thiếu.
6. Không phát sinh thêm đơn, giữ chỗ, quyền giao, ưu đãi hoặc nghĩa vụ hoàn từ việc nhận lại cùng kết quả.

## 6. Luồng xử lý nghiệp vụ từ nhận tin đến kết luận

```mermaid
flowchart TD
    A["Nhận thông báo thất bại sau kết quả thành công"] --> B{"Nguồn và liên kết đối tượng hợp lệ?"}
    B -->|Không| C["Giữ ngoại lệ; không sửa tiền hoặc quyền theo phỏng đoán"]
    B -->|Có| D["Đối chiếu lần thử, khoản thu và tác động đã ghi"]
    D --> E{"Đủ căn cứ chỉ là tin cũ hoặc tin không đổi khoản thu?"}
    E -->|Có| F["Lưu kết quả đúng đối tượng; không tạo tác động lần hai"]
    E -->|Không| G{"Bằng chứng hiện tại còn mâu thuẫn?"}
    G -->|Có| H["Mở đối chiếu đúng phạm vi; chưa đòi trả lại hoặc tự hoàn"]
    G -->|Không| I{"Có nghiệp vụ tài chính mới đã xác minh?"}
    I -->|Có| J["Ghi nghiệp vụ mới liên kết khoản gốc; giữ lịch sử thu"]
    I -->|Không| L["Làm rõ bước trước chỉ là xác thực hoặc giữ tiền"]
    J --> K["Tính mức bảo đảm và kiểm quyền phần hàng bị ảnh hưởng"]
    L --> K
    F --> M["Lưu lý do, kết quả và thông tin phù hợp cho khách"]
    H --> M
    K --> M
    C --> M
```

Sơ đồ thể hiện quyết định nghiệp vụ, không phải bảo đảm rằng mọi nhà cung cấp có cùng bộ trạng thái. Nhánh tin cũ chỉ được chọn sau khi đủ bằng chứng; nếu chưa giải thích được mâu thuẫn thì đi đối chiếu, không đoán rằng thành công hoặc thất bại luôn thắng. Khi cần đánh giá lại quyền hàng, phải dùng trạng thái hiện hành nhất quán tại mốc quyết định, không tái sử dụng lệnh giao cũ.

### 6.1. Nhánh xác định được là thông tin cũ hoặc khác lần thử

Ghi nhận thông báo vào lịch sử phù hợp. Nếu nó bổ sung kết quả còn thiếu cho lần thử cũ, cập nhật hồ sơ lần thử đó mà không ghi đè tổng hợp khoản thu của đơn. Giữ nguyên tiền đã thu, giá phải trả và các quyền đã được tiêu thụ. Nếu khách đang nhìn màn hình của lần thử cũ, màn hình phải hướng về kết quả của đơn hiện tại thay vì ép họ trả lại.

### 6.2. Nhánh chưa thể phân xử

Giữ riêng các sự thật đã xác minh và phần đang nghi vấn. Tạo việc đối chiếu có chủ sở hữu, căn cứ và hạn xem lại; chỉ dùng cơ chế tra cứu hoặc vận hành trong phạm vi được cho phép. Theo chính sách được chốt, có thể tạm chặn bàn giao phần chưa đủ bảo đảm; không tự gọi lại khoản thu, tự hoàn tiền hoặc tự hủy hàng chỉ để làm sạch trạng thái.

Khi đã giao một phần, phải phân biệt phần đã thực hiện với phần còn có thể tạm giữ. Không thể “chặn giao” một kiện đã bàn giao bằng cách đổi một nhãn; cần xử lý rủi ro/hậu mãi riêng nếu sự thật tài chính mới đòi hỏi.

### 6.3. Nhánh có nghiệp vụ mới thật sự

Nếu xác minh có đảo, hoàn hoặc thay đổi quyền thu, ghi đúng loại nghiệp vụ, số tiền và phạm vi. Sau đó tính lại mức bảo đảm và đánh giá quyền phần chưa thực hiện. Không gán mọi thay đổi ấy thành “payment failed” của toàn đơn, vì điều đó làm mất dấu khoản gốc và nguyên nhân chênh lệch.

## 7. Tính khoản còn thiếu và quyền giao theo dòng hàng

### 7.1. Dùng các đại lượng có nghĩa rõ ràng

Trong các ví dụ trả trước của bài, quy ước:

- `T`: tổng khoản thu thành công đã xác minh, không cộng thông báo lặp.
- `H`: tổng tiền hoàn đã xác minh hoàn thành.
- `N`: nghĩa vụ phải hoàn chưa hoàn thành, gồm đang chờ hoặc thất bại cần xử lý tiếp.
- `X`: khoản thu thừa đã xác định phải trả khách nhưng không nằm trong `N`; mỗi nghĩa vụ chỉ nằm ở một nhóm để không trừ hai lần.
- `D`: giá trị hợp lệ cửa hàng được giữ cho phần đơn được thực hiện, gồm phí theo chính sách; không tự về 0 sau giao.

Khi không có nghiệp vụ đảo hoặc điều chỉnh khác, tiền khả dụng cho phần hợp lệ là `K = T - H - N - X`. Phần thiếu đã kết luận là `max(D - K, 0)`. Công thức không biến số tiền chưa rõ thành khoản thu, và cũng không cho phép đánh dấu thiếu khi bằng chứng mâu thuẫn chưa được giải quyết.

Nếu phát sinh đảo giao dịch hoặc điều chỉnh khác, phải mở rộng mô hình với đại lượng riêng và quy tắc rõ ràng; không lén giảm `T` lịch sử hoặc nhét mọi thứ vào `H`. Các bảng tính ở bài này không có nghiệp vụ đảo.

### 7.2. Đủ tiền không đồng nghĩa luôn được giao

Một đơn hoặc một dòng chỉ đủ điều kiện bàn giao khi đồng thời thỏa chính sách tiền và quyền hàng: đơn còn hiệu lực, giữ chỗ hợp lệ, số lượng chưa hủy/chưa giao, không có yêu cầu dừng đang chờ trên phạm vi ấy và còn quyền giao tại mốc bàn giao.

Do đó:

- Tin thất bại cũ không tạo lý do giả để giải phóng tồn của đơn đã được trả hợp lệ.
- Tin thành công hoặc tiền đến muộn không tự mở lại đơn đã hủy hoặc lấy lại sản phẩm cuối đã bán cho người khác.
- Đã giao một đơn vị thì cùng khoản thu được thông báo lại không tạo quyền giao đơn vị thứ hai.
- Đã hủy một phần thì thông báo thất bại cũ không xóa `N`; nghĩa vụ hoàn vẫn còn, kể cả lần hoàn đang lỗi.

### 7.3. Quyền ưu đãi cũng phải theo sự kiện đúng

Bài sử dụng chính sách giữ nguyên giá và phân bổ ưu đãi lúc chốt đơn khi hủy một phần. Vì vậy, một sự kiện thất bại cũ không cho phép tính lại ngưỡng mã giảm, phục hồi lượt dùng mã hoặc xóa ưu đãi khỏi các dòng còn lại. Nếu doanh nghiệp chọn chính sách khác, phải thể hiện trong cam kết và tiêu chí nghiệm thu riêng; không lấy nhãn thanh toán làm chính sách giảm giá ngầm.

## 8. Ví dụ hoàn chỉnh: đơn đã đủ tiền nhận thất bại của lần thử cũ

### 8.1. Đầu vào và chính sách được chọn

Cửa hàng Mộc bán đơn `MOC-502`, trả trước toàn bộ bằng VND. Khách có một nghĩa vụ thanh toán; việc thử lại không tạo đơn mới. Giá và phân bổ mã giảm được giữ nguyên khi hủy một phần. Phí giao chỉ hoàn nếu toàn bộ đơn bị hủy trước bàn giao. Mỗi dòng được đánh giá theo số lượng; không cho giao hàng đã hủy.

| Thành phần | Giá trước giảm | Giảm đã phân bổ | Giá thực trả |
|---|---:|---:|---:|
| Dòng C: 2 cốc, 300.000/cốc | 600.000 | 60.000 | 540.000, tức 270.000/cốc |
| Dòng T: 1 hộp trà | 400.000 | 40.000 | 360.000 |
| Phí giao | 30.000 | 0 | 30.000 |
| Tổng | 1.030.000 | 100.000 | **930.000** |

Lần thử `A` không thu được tiền. Sau khi nguồn đã kết luận A không còn khả năng thu, cửa hàng cho khách mở lần `B` cho cùng 930.000. B có khoản thu `C-B` được xác minh thành công. Thông báo thất bại `E-A-F` của A bị chậm và chỉ đến cửa hàng sau khi B đã thành công. Cả hai đều khớp đúng đơn nhưng **không phải cùng lần thử**.

Tình huống không giả định rằng được mở B khi A vẫn chưa rõ. Điều kiện mở lần thử khác là một quyết định chính sách riêng; nếu doanh nghiệp cho phép khi chưa rõ, phải bổ sung rủi ro hai khoản thu thật như nhánh ngoại lệ dưới đây.

### 8.2. Nhật ký kết quả chính

| Bước | Bằng chứng hoặc quyết định | T | H | N | X | D | K và tác động |
|---|---|---:|---:|---:|---:|---:|---|
| 1 | Đặt đơn, giữ chỗ C2 và T1; chưa thu | 0 | 0 | 0 | 0 | 930.000 | K=0; chưa đủ tiền giao |
| 2 | A kết luận không thu; cho mở B | 0 | 0 | 0 | 0 | 930.000 | Không thêm đơn, không giữ tồn lần hai |
| 3 | Xác minh C-B thu 930.000 | 930.000 | 0 | 0 | 0 | 930.000 | K=930.000; đủ điều kiện tiền |
| 4 | Nhận E-A-F báo A thất bại | 930.000 | 0 | 0 | 0 | 930.000 | K không đổi; ghi kết quả A, không đòi trả lại |
| 5 | Khách hủy 1 cốc trước khi kho nhận, được chấp nhận | 930.000 | 0 | 270.000 | 0 | 660.000 | K=660.000; giải phóng đúng 1 cốc, phần còn lại đủ tiền |
| 6 | E-A-F được gửi lại bằng cùng danh tính | 930.000 | 0 | 270.000 | 0 | 660.000 | Không xóa N, không hủy thêm cốc, không khôi phục mã |
| 7 | Kho kiểm tra hiện trạng, giao C1 và T1 | 930.000 | 0 | 270.000 | 0 | 660.000 | Chỉ giao phần còn hiệu lực một lần |
| 8 | Khoản hoàn R1 cho cốc hủy hoàn thành | 930.000 | 270.000 | 0 | 0 | 660.000 | K=660.000; còn giữ hợp lệ 660.000 |

Kết quả cuối: một đơn; C đã hủy 1 và giao 1, T đã giao 1; khách đã trả 930.000, nhận hoàn 270.000, chịu hợp lệ 660.000. Thông báo A thất bại vẫn có trong lịch sử nhưng không làm phát sinh thu thêm hoặc thay đổi quyền đã chốt.

### 8.3. Vì sao chọn các quyết định này?

1. **Gắn thất bại với lần A:** cùng mã đơn không có nghĩa cùng giao dịch. C-B vẫn là khoản thu hợp lệ của B.
2. **Tính hoàn theo giá thực trả từng đơn vị:** một cốc được hoàn 270.000, không phải 300.000. Phí giao 30.000 vẫn thuộc phần đơn tiếp tục thực hiện.
3. **Tách hoàn khỏi kết quả của lần thử cũ:** `N=270.000` được tạo từ quyết định hủy, không phụ thuộc A thành công hay thất bại.
4. **Kiểm tra lại quyền ngay trước giao:** đủ tiền không cho phép kho dùng lệnh cũ để giao cả C2. Phạm vi đã hủy phải bị loại.
5. **Bảo toàn lịch sử và tác động một lần:** giữ lý do không thay đổi tiền giúp hỗ trợ giải thích được trường hợp khách thấy màn hình A báo lỗi.

### 8.4. Nhánh ngoại lệ độc lập: A và B đều thu thật

Đây là ca khác, **không nối tiếp bảng chính**. Giả sử doanh nghiệp cho phép mở B khi A còn chưa rõ; sau đó có bằng chứng hai khoản thu khác nhau C-A và C-B, mỗi khoản 930.000. Không được gọi khoản thứ hai là “thông báo lặp” chỉ vì cùng đơn hoặc cùng số tiền.

Khi chưa hủy hàng: `T=1.860.000`, `X=930.000`, `D=930.000`, `H=N=0`, nên `K=930.000`. Phát sinh nghĩa vụ trả khoản thu thừa 930.000 theo quy tắc nguồn tiền đã chọn; không tạo đơn thứ hai và không giao gấp đôi.

Nếu việc trả khoản thu thừa được chuyển sang hồ sơ hoàn đang xử lý, chuyển cùng 930.000 từ `X` sang `N`, không giữ cả hai. Khi hoàn xong, `H=930.000`, `N=X=0`; `K` vẫn 930.000. Một thông báo thất bại cũ của A không xóa được C-A thật hoặc nghĩa vụ trả phần thừa. Chỉ khi có bằng chứng nghiệp vụ tài chính tương ứng mới được thay đổi kết luận.

## 9. Những ca biên phải có trong đặc tả

### 9.1. Cùng lần thử, cùng khoản tham chiếu nhưng thông tin đối nghịch

Không tự chọn “thành công luôn thắng”. Trước tiên làm rõ thông báo thất bại thuộc thao tác hoặc giai đoạn nào. Nếu tra cứu hiện tại và hồ sơ nguồn xác nhận khoản thu vẫn thành công, giữ khoản thu và lưu kết quả phân loại tin cũ. Nếu vẫn mâu thuẫn, chuyển đối chiếu; không tự hoàn tiền để cân bằng một khoản chưa chứng minh bị thu sai và không yêu cầu khách trả thêm.

### 9.2. Trang thành công nhưng không có khoản thu xác minh

Nếu trước đó chỉ có trang trả về từ trình duyệt, không được coi cửa hàng đã có một khoản `T` để rồi “trừ đi” khi nhận thất bại. Trạng thái đúng là đang xác minh hoặc chưa đủ bằng chứng thu. Nếu cuối cùng xác nhận lần thử thất bại và không còn khả năng thu, xử lý phần còn thiếu theo chính sách thời hạn; thông điệp phải nhận trách nhiệm về kết quả đang xác minh, không đổ lỗi cho khách đã được hiển thị sai.

### 9.3. Đã giữ tiền nhưng thu tiền thất bại

Giữ tiền và thu tiền là hai sự thật khác nhau. Đối với cửa hàng yêu cầu đã thu trước giao, khoản giữ chưa cộng vào `T`. Nếu thu thất bại, làm rõ quyền giữ còn hiệu lực hay đã giải tỏa và việc thử lại cần điều kiện nào. Không vừa giải tỏa vừa yêu cầu hoàn cùng một khoản chưa thu; không nói khách đã nhận hoàn khi chỉ bỏ giữ tiền.

### 9.4. Thanh toán từng phần hoặc nhiều nguồn

Đơn phải trả 800.000, nguồn ví đã thu 300.000 và lần thẻ B đã thu 500.000. Thông báo thất bại của lần thẻ A cũ không làm mất cả 800.000. Nếu chỉ có nguồn ví 300.000 đã xác minh và B còn chưa rõ, cần giữ rõ 300.000 đã thu, 500.000 chưa rõ; không gọi toàn đơn thất bại hoặc mời khách trả lại cả 800.000.

### 9.5. Hết hạn, hủy đơn và sản phẩm cuối

Nếu khoản thu đã đủ và quyết định xác nhận đơn còn hiệu lực thắng trước bước hết hạn theo quy tắc được chọn, tin thất bại cũ không được làm tác vụ hết hạn giải phóng hàng sau đó. Nếu đơn đã bị hủy hợp lệ và giữ chỗ được trả ra trước khi khoản thu đến muộn được xác minh, tiền không tự phục hồi quyền đối với sản phẩm cuối. Phải xử lý khoản thu sau đóng đơn, không lấy hàng của đơn khác.

Cả hai nhánh cần bằng chứng về quyết định thắng trên trạng thái nhất quán. Không chỉ dựa vào việc người dùng bấm nút trước hay thông báo nào hiện lên trước trên màn hình.

### 9.6. Hoàn đang chờ hoặc thất bại

Hủy hàng được chấp nhận tạo nghĩa vụ hoàn; lần thực hiện hoàn có thể chờ hoặc thất bại. Tin thất bại của một lần thu cũ không cho phép xóa nghĩa vụ đó. Khi hoàn chưa rõ kết quả, tra cứu cùng nghĩa vụ trước khi tạo lần thực hiện tiếp theo để tránh hoàn hai lần.

### 9.7. COD không phải bản sao của trả trước

Nếu đơn thu hộ đã giao nhưng chưa nhận chứng cứ thu hộ, trạng thái “đã giao” không đủ chứng minh đã thu. Một thông báo thất bại của lần online trước khi đổi sang COD phải được gắn đúng lần cũ. Nếu online thực sự đã thu muộn trong khi COD cũng đã thu, đó là hai khoản thu thật cần đối chiếu và xử lý thừa, không được bỏ qua vì phương thức hiện tại là COD.

### 9.8. Tranh chấp không đồng nghĩa thất bại ban đầu

Thông tin về tranh chấp sau khoản thu thành công cần hồ sơ và chính sách xử lý riêng. Không sửa lịch sử thành “khách chưa trả từ đầu”, không mặc nhiên hoàn thêm và không tự áp dụng biện pháp gây bất lợi cho phần đơn khác. Bài này chỉ yêu cầu nhận diện để chuyển đúng luồng, không thay thế quy trình tranh chấp hoặc quyết định pháp lý.

## 10. Tiêu chí nghiệm thu phải đo tiền và quyền, không chỉ đo nhãn

Các tiêu chí sau áp dụng chính sách và số liệu ca MOC-502, trừ dòng ghi rõ ca khác.

| Mã | Cho trước và khi | Kết quả cần quan sát |
|---|---|---|
| AC01 | B đã có C-B xác minh 930.000; E-A-F của A đến muộn | T=930.000, D=930.000; A được cập nhật phù hợp; không yêu cầu khách trả thêm |
| AC02 | E-A-F được nhận lại nhiều lần | Không thay đổi số đơn, khoản thu, nghĩa vụ hoàn hoặc số lượng giữ/giao; có kết quả xử lý trùng |
| AC03 | E-A-F có danh tính mới nhưng vẫn mô tả cùng thất bại A | Không coi là một nghiệp vụ tài chính mới; trạng thái nghĩa vụ không bị ghi đè |
| AC04 | C-B được thông báo lại cùng khoản thu sau E-A-F | T vẫn 930.000; không phát sinh tiền thừa giả hoặc giao thêm |
| AC05 | Trước đó chỉ có trang thành công; chưa có khoản thu xác minh | Không cộng 930.000 vào T; giữ đang xác minh, không báo đã thu chỉ dựa trang trả về |
| AC06 | Thông báo thành công là giữ tiền; thu sau đó thất bại | Không coi đã thu; phân biệt giải tỏa giữ với hoàn khoản đã thu |
| AC07 | Cùng khoản tham chiếu có bằng chứng chưa phân xử được | Giữ lịch sử, chuyển đối chiếu có trách nhiệm; không tự yêu cầu khách trả lại hoặc tự tạo hoàn |
| AC08 | Một cốc hủy đã được chấp nhận rồi E-A-F đến | N=270.000, D=660.000 vẫn đúng; không xóa nghĩa vụ hoàn, không tính lại mã giảm |
| AC09 | Hoàn 270.000 đã hoàn thành rồi E-A-F đến | H=270.000; không tạo hoàn lần hai; K=660.000 |
| AC10 | Kho còn giữ lệnh giao 2 cốc sau khi 1 cốc bị hủy | Chỉ C1 còn lại và T1 đủ điều kiện; không giao cốc hủy dù tiền trong cửa hàng lớn hơn D |
| AC11 | E-A-F đến đúng lúc kho đánh giá bàn giao | Kết quả theo trạng thái hiện hành nhất quán; không tạo lệnh giao trùng hoặc giảm khoản thu chỉ vì thứ tự xử lý |
| AC12 | Nhánh độc lập có C-A và C-B đều thu thật | T=1.860.000; nghĩa vụ thừa 930.000 chỉ ghi một lần; không gộp thành thông báo lặp |
| AC13 | Chuyển nghĩa vụ thừa từ X sang N | X giảm 930.000, N tăng 930.000; K không đổi và không trừ cùng tiền hai lần |
| AC14 | Thông báo sai tiền tệ, không khớp khoản thu của đơn | Không tự sửa T hoặc quyền giao; lưu ngoại lệ và chuyển đúng bên xử lý |
| AC15 | Nguồn thông báo không được xác minh | Không thay đổi sự thật tài chính hoặc gửi tin yêu cầu khách trả lại theo thông báo đó |
| AC16 | Đơn đã hủy hợp lệ và tồn được cấp cho đơn khác trước tiền đến muộn | Không mở lại quyền hàng; tạo hướng xử lý khoản thu sau đóng đơn theo chính sách |
| AC17 | Đơn đã giao xong rồi nhận E-A-F của lần cũ | Không chuyển ngược kho thành chưa giao; không thu thêm, không giao lại |
| AC18 | Đơn nhiều nguồn có 300.000 đã thu và 500.000 chưa rõ | Hiển thị tách hai phần; không gọi cả 800.000 chưa trả hoặc thu lại toàn bộ |

Mỗi ca cần quan sát được ít nhất bốn nhóm: khoản thu/hoàn, trạng thái từng lần thử, số lượng và quyền hàng, thông điệp hoặc công việc vận hành. Một ảnh màn hình nhãn đơn không đủ chứng minh đạt nghiệm thu.

## 11. Trải nghiệm khách hàng và hồ sơ hỗ trợ

### 11.1. Chỉ gửi thông điệp làm thay đổi điều khách cần làm

Nếu B đã thu hợp lệ và A thất bại cũ không tạo tác động mới, khách không cần nhận thêm tin “thanh toán thất bại”. Khi họ mở lại đường dẫn A, có thể hiển thị kết quả hiện tại của đơn cùng xác nhận rằng không cần thanh toán lại. Không tiết lộ thông tin nhạy cảm của phương thức hoặc dữ liệu người khác trong thông điệp.

Nếu kết quả thật sự chưa rõ, thông báo đúng phạm vi: cửa hàng đang kiểm tra giao dịch nào, khách có cần làm gì không, có nên tránh trả lại trong lúc kiểm tra và mốc cập nhật dự kiến theo khả năng vận hành đã cam kết. Không hứa “chắc chắn chưa trừ tiền” hoặc “hoàn ngay” nếu chưa có căn cứ.

Ví dụ theo chính sách ca học:

> Đơn MOC-502 đã được xác nhận thanh toán 930.000 VND. Thông báo lỗi thuộc lần thử trước; bạn không cần thanh toán lại. Yêu cầu hủy 1 cốc đã được chấp nhận và số tiền cần hoàn là 270.000 VND; việc hoàn sẽ được cập nhật riêng.

Thông điệp này chỉ dùng khi các sự thật tương ứng đã được xác minh. Trước khi hủy được chấp nhận hoặc trước khi xác minh C-B, không được dùng toàn bộ câu trên như mẫu mặc định.

### 11.2. Hồ sơ vận hành phải giải thích được “vì sao không đổi”

Nhân viên cần xem được: nghĩa vụ phải trả, các lần thử và kết quả, khoản thu thật, khoản hoàn/nghĩa vụ hoàn, lý do một tin bị phân loại cũ hoặc lặp, phần hàng đang giữ/đã giao/đã hủy, việc đối chiếu đang mở và quyết định cuối. Phân quyền thông tin phải phù hợp công việc; không cần phơi mọi dữ liệu thanh toán cho mọi vai trò.

Các tín hiệu nên theo dõi gồm số ca kết quả trái chiều chưa giải quyết, tuổi của việc đối chiếu, số lần khách bị mời trả lại sau khi đã thu, và tác động giao/hoàn lặp. Không đánh giá hệ thống tốt chỉ vì số thông báo lỗi bị ẩn đi giảm xuống.

## 12. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Lấy thứ tự nhận tin làm thứ tự nghiệp vụ | Đơn đã trả bị đòi trả lại | Gắn đúng đối tượng và xét bằng chứng tài chính trước tác động |
| Cho mọi thông báo thành công quyền bất biến | Bỏ sót đảo/hoàn hoặc mâu thuẫn thật | Tách sự thật lịch sử và nghiệp vụ mới; có luồng đối chiếu |
| Gộp các lần thử theo mã đơn duy nhất | Lần cũ thất bại xóa lần mới đã thu | Theo dõi quan hệ nghĩa vụ–lần thử–giao dịch |
| Coi cùng số tiền là cùng giao dịch | Bỏ sót hai khoản thu thật | Phân biệt danh tính khoản thu và nguồn tiền |
| Chỉ chống trùng theo mã sự kiện | Sự kiện khác mã cho cùng sự thật vẫn tạo tác động lặp | Kiểm soát ở cấp sự kiện, giao dịch và tác động nghiệp vụ |
| Cộng khoản giữ tiền vào khoản đã thu | Giao hàng khi chưa đủ điều kiện tiền | Chốt ý nghĩa từng giai đoạn và chính sách giao |
| Giảm T khi gặp chữ thất bại | Mất lịch sử đã thu, sai đối chiếu | Chỉ ghi thay đổi tài chính đúng loại có bằng chứng |
| Tự hoàn khi thấy hai kết quả đối nghịch | Hoàn tiền không có nghĩa vụ hoặc hoàn hai lần | Xác minh khoản thu và lý do phải trả trước khi tạo nghĩa vụ |
| Xóa N vì cho rằng thanh toán đã thất bại | Khách mất quyền nhận hoàn hàng đã hủy | Giữ nghĩa vụ theo quyết định hủy/trả và lịch sử tiền |
| Hủy cả đơn để tránh trạng thái khó | Mất hàng, mất ưu đãi dù khách đã trả đủ | Chuyển đối chiếu đúng phạm vi; không dùng hủy làm công cụ dọn dữ liệu |
| Hết thời gian chờ là kết luận chưa thu | Yêu cầu trả lần hai trong khi tiền đến muộn | Tách hạn xử lý và kết luận tài chính |
| Giữ X và N cho cùng khoản thừa | Tiền khả dụng giảm giả, chặn giao sai | Quy định chuyển loại một nghĩa vụ, không cộng dồn |
| Đồng bộ nhãn thanh toán ngược trạng thái giao | Kiện đã giao bị coi chưa giao, phát sinh giao lại | Giữ lịch sử thực hiện và đánh giá phần chưa thực hiện riêng |
| Gửi tin thất bại mỗi lần nhận thông báo | Khách hoang mang, tự trả lại nhiều lần | Chỉ thông báo khi kết luận làm thay đổi điều khách cần biết hoặc làm |

## 13. Bài thực hành

Các bài độc lập với nhau và với ca MOC-502. Mỗi bài phải nộp kết luận, căn cứ và những tác động không được phép xảy ra.

### Bài 1. Khác lần thử, cùng đơn

Đơn A phải trả trước 720.000 VND, giữ chỗ hợp lệ, chưa hủy hay giao. Lần P1 đã được nguồn xác nhận không còn khả năng thu. P2 có khoản thu CP2 xác minh 720.000. Sau đó nhận F1 báo P1 thất bại, rồi nhận lại F1 ba lần và một thông báo thành công khác mã sự kiện nhưng vẫn là CP2.

Yêu cầu: lập bảng `T`, `H`, `N`, `X`, `D`, `K`; xác định điều kiện tiền và quyền giao; viết hai tiêu chí nghiệm thu và một câu trả lời khi khách hỏi có phải trả lại không.

<details>
<summary>Tự đối chiếu Bài 1</summary>

`T=720.000`, `H=N=X=0`, `D=720.000`, `K=720.000` ở mọi bước sau xác minh CP2. F1 thuộc P1 không làm mất CP2; phát lại không tạo tác động mới. Thông báo thành công khác mã vẫn không phải khoản thu thứ hai khi cùng CP2.

Đơn đủ điều kiện tiền; chỉ được bàn giao nếu quyền hàng, giữ chỗ và các điều kiện vận hành khác còn hợp lệ. Tiêu chí 1: nhận F1 không yêu cầu trả thêm hoặc giải phóng tồn. Tiêu chí 2: nhận F1 lặp và CP2 khác mã sự kiện không tăng T, không thêm quyền giao. Khách có thể được trả lời rằng khoản 720.000 đã được xác nhận cho đơn và không cần thanh toán lại; chỉ nói vậy sau khi khớp đúng đơn và nguồn.

</details>

### Bài 2. Giữ tiền thành công không phải thu thành công

Đơn B có giá phải trả 650.000 VND. Chính sách cửa hàng chỉ giao sau khi đã thu, không giao chỉ dựa khoản giữ. Có thông báo đã giữ tiền 650.000; giao diện dùng nhãn “thanh toán thành công”. Sau đó nguồn xác minh bước thu thất bại. Chưa biết khoản giữ đã được giải tỏa hay còn hiệu lực; không có khoản thu khác.

Yêu cầu: chỉ ra điều gì sai trong câu “đã thu 650.000 nhưng tin lỗi đến muộn nên bỏ qua”; nêu trạng thái nghĩa vụ và quyền giao; liệt kê thông tin cần bổ sung trước khi mời khách thử lại; giải thích khác nhau giữa giải tỏa và hoàn.

<details>
<summary>Tự đối chiếu Bài 2</summary>

Chưa có bằng chứng đã thu nên không được ghi `T=650.000`; theo quy ước bài, `T=0`. Bước giữ thành công và bước thu thất bại không phải hai kết quả cùng nghĩa. Đơn chưa đủ điều kiện tiền để giao theo chính sách đã chọn; không giao dựa nhãn giao diện.

Cần xác minh kết quả cuối của lần thu, quyền thu hoặc khoản giữ còn hiệu lực không, hướng giải tỏa, điều kiện mở lần khác và thời hạn giữ hàng. Chưa được mặc nhiên nói giao dịch cũ hết khả năng thu hoặc khách chắc chắn có thể trả lại mà không rủi ro thu hai lần. Giải tỏa làm mất quyền giữ trên khoản chưa thu; hoàn trả tiền của khoản đã thu. Không tạo nghĩa vụ hoàn 650.000 chỉ vì phải giải tỏa khoản giữ và không báo khách đã nhận tiền hoàn khi chưa có hoàn thực tế.

</details>

### Bài 3. Thất bại cũ xuất hiện sau hủy một phần

Đơn C có 2 áo giá 250.000/áo và 1 túi giá 300.000. Mã giảm 80.000 được phân bổ theo tỷ trọng giá hàng, giữ nguyên khi hủy một phần. Phí giao 20.000 không hoàn nếu vẫn giao phần còn lại. Khách đã được xác minh thu đủ qua lần P2; P1 là lần cũ đã kết luận không thu. Một áo được hủy hợp lệ trước kho; lần hoàn cho áo đang chờ, chưa có kết quả. Lúc đó nhận thông báo P1 thất bại và sau đó nhận lại cùng thông báo.

Yêu cầu: tính giá thực trả từng dòng/đơn vị, nghĩa vụ hoàn và K; quyết định có thể giao phần nào; nêu điều không được làm đối với lần hoàn chưa rõ; viết một kiểm tra về quyền ưu đãi.

<details>
<summary>Tự đối chiếu Bài 3</summary>

Tiền hàng 800.000. Giảm cho áo `80.000 × 500.000 / 800.000 = 50.000`, nên hai áo thực trả 450.000, tức 225.000/áo. Túi giảm 30.000, thực trả 270.000. Tổng thu `450.000 + 270.000 + 20.000 = 740.000`.

Sau hủy một áo: `T=740.000`, `H=0`, `N=225.000`, `X=0`, `D=515.000`, `K=515.000`. Tin P1 thất bại và phát lại không đổi các số này. Áo còn lại và túi có thể được giao nếu quyền hàng hợp lệ; áo hủy không được giao. Chưa được coi nghĩa vụ đã hoàn chỉ vì yêu cầu hoàn đã gửi; không tạo khoản hoàn độc lập thứ hai khi kết quả cũ còn chưa rõ. Phải tra cứu hoặc thử lại theo cùng nghĩa vụ và cơ chế đã được chốt.

Kiểm tra ưu đãi: nhận tin thất bại của P1 không xét lại ngưỡng mã giảm, không phục hồi lượt mã và không đổi giá áo còn lại/túi theo chính sách cố định đã nêu.

</details>

### Bài 4. Hai thông báo đối nghịch nhưng hai khoản thu thật

Đơn D phải trả 500.000 VND, chưa hủy và còn quyền hàng. Do chính sách cho phép chuyển phương thức khi chưa rõ, P1 và P2 đều có khoản thu khác nhau C1, C2 được xác minh, mỗi khoản 500.000. Một thông báo thất bại cũ của P1 đến sau các bằng chứng thu. Chưa có bằng chứng đảo hoặc hoàn. Cửa hàng chốt trả phần thừa từ C1; nghĩa vụ trả thừa ban đầu thuộc X, sau đó chuyển sang N khi lập hồ sơ hoàn.

Yêu cầu: lập ba ảnh chụp số tiền khi phát hiện thừa, khi chuyển nghĩa vụ sang N và khi hoàn hoàn thành; giải thích vì sao không được xóa C1 bằng thông báo thất bại; chỉ ra trường hợp nào phải mở lại đối chiếu và tác động nào không được tạo. Nộp thêm bốn tiêu chí nghiệm thu có dữ kiện, sự kiện và kết quả: nhận diện hai khoản thu thật, chuyển loại cùng nghĩa vụ, gửi lại khi hoàn đang chờ và xuất hiện bằng chứng tài chính mới.

<details>
<summary>Tự đối chiếu Bài 4</summary>

| Mốc | T | H | N | X | D | K |
|---|---:|---:|---:|---:|---:|---:|
| Xác định thu thừa | 1.000.000 | 0 | 0 | 500.000 | 500.000 | 500.000 |
| Chuyển cùng nghĩa vụ sang hoàn chờ | 1.000.000 | 0 | 500.000 | 0 | 500.000 | 500.000 |
| Hoàn thành 500.000 | 1.000.000 | 500.000 | 0 | 0 | 500.000 | 500.000 |

C1 và C2 là hai khoản thu thật nên không được gộp theo số tiền hoặc theo mã đơn. Thông báo thất bại cũ không phải chứng từ đảo/hoàn và không xóa lịch sử C1; vẫn phải trả phần thừa. Nếu nguồn xuất hiện bằng chứng mới cho thấy khoản thu bị đảo hoặc có hoàn khác đã hoàn thành, phải đối chiếu trước khi thực hiện tiếp để tránh trả khách hai lần cho cùng giá trị.

Không tạo thêm đơn, giữ chỗ hoặc giao gấp đôi. Không đồng thời giữ X=500.000 và N=500.000 cho cùng nghĩa vụ; không gửi yêu cầu khách trả thêm 500.000. Nếu dữ liệu thật không đủ để chứng minh thông báo là cũ, cần ghi tình trạng đối chiếu thay vì khẳng định theo giả định của bài.

Bốn tiêu chí mẫu cho bản đặc tả tổng hợp:

| Mã | Cho trước – Khi | Kết quả phải kiểm chứng và lý do |
|---|---|---|
| BT4-1 | C1 và C2 khác danh tính đã thu 500.000 mỗi khoản; thất bại cũ của P1 đến | T vẫn 1.000.000, D=500.000, X=500.000; không xóa C1 hoặc cấp thêm hàng, vì tin cũ không phải chứng từ đảo |
| BT4-2 | X=500.000, N=0; chốt chuyển cùng nghĩa vụ sang hồ sơ hoàn | X=0, N=500.000, K=500.000; không giữ cả X và N, vì đây là chuyển loại chứ không có quyền hoàn thứ hai |
| BT4-3 | Hồ sơ hoàn 500.000 chưa rõ kết quả; cùng yêu cầu hoặc tin thất bại cũ được gửi lại | H=0, N=500.000; tra cứu hồ sơ hiện hữu, không lập thêm hoàn độc lập và không báo đã hoàn, vì chưa có chứng cứ kết thúc |
| BT4-4 | Hoàn chưa kết thúc; nguồn cung cấp bằng chứng mới về đảo C1 hoặc một khoản hoàn khác đã xong | Mở lại đối chiếu phần giá trị liên quan trước khi trả tiếp; giữ các bản ghi lịch sử và cập nhật đúng loại nghiệp vụ sau xác minh, vì xử lý như tin cũ có thể làm khách nhận hai lần cùng giá trị |


</details>

## 14. Câu hỏi tự kiểm tra

1. Một thông báo có thời điểm nguồn muộn hơn có luôn được quyền ghi đè khoản thu đã xác minh không? Vì sao cần xác định cả đối tượng và ý nghĩa nghiệp vụ?
2. Khi nào hai kết quả mang chữ “thành công” và “thất bại” thực ra không mâu thuẫn?
3. Vì sao chống trùng theo mã sự kiện không đủ, nhưng chống trùng chỉ theo mã đơn cũng sai?
4. Một lần tra cứu không tìm thấy giao dịch có đủ để yêu cầu khách trả lại phần đã có bằng chứng thu trước đó không?
5. Vì sao D không tự về 0 khi phần hàng còn hiệu lực đã giao xong, và vì sao một thông báo thất bại cũ không được xóa N?
6. Một nghiệp vụ đảo hoặc tranh chấp mới khác gì thông báo thất bại cũ, và điểm nào trong cách xử lý phải thay đổi?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Không. Hai mốc có thể thuộc hai lần thử hoặc hai bước khác nhau; thời gian nguồn cũng có giới hạn độ chính xác. Chỉ ý nghĩa, danh tính và bằng chứng có thẩm quyền cho đúng đối tượng mới cho biết sự thật nào thay đổi, không phải việc một mốc trông mới hơn.
2. Khi chúng nói về các bước hoặc đối tượng khác nhau, chẳng hạn giữ tiền được chấp thuận nhưng bước thu sau đó thất bại, hoặc lần A thất bại còn lần B đã thu. Phải ánh xạ trạng thái nguồn trước khi quyết định có khoản thu hay có xung đột thật.
3. Một khoản thu có thể được mô tả bằng nhiều sự kiện khác mã nên cần nhận diện khoản thu và tác động đã thực hiện. Ngược lại, một đơn có thể có hai khoản thu thật; dùng mã đơn để loại hết khoản thứ hai sẽ che tiền thừa của khách.
4. Không. Kết quả không tìm thấy hoặc lỗi tra cứu có thể do giới hạn kênh và chưa giải thích được chứng cứ cũ. Cần giữ sự thật đã xác minh, chuyển đối chiếu có trách nhiệm và chưa đòi thu lại hoặc tự hoàn theo suy đoán.
5. D là giá trị phần đơn được thực hiện mà cửa hàng được giữ, không phải số dư khách còn nợ; bàn giao không xóa căn cứ đối chiếu ấy. N đến từ nghĩa vụ phải trả khách đã được chấp nhận, nên thất bại của lần thu cũ không hủy quyết định hủy/trả hoặc chứng minh nghĩa vụ đã hoàn xong.
6. Nghiệp vụ mới có danh tính, bằng chứng và hiệu lực tài chính riêng; nó không chỉ kể lại diễn biến cũ. Phải ghi đúng loại, đối chiếu giá trị liên quan rồi đánh giá phần chưa thực hiện theo chính sách; không ghi đè khoản thu lịch sử, nhưng cũng không bỏ qua bằng quy tắc chống tin cũ. Tranh chấp đi quy trình riêng, không tự coi là một khoản hoàn đã xong.

</details>

## 15. Checklist nghiệm thu

- [ ] Ánh xạ được “thành công/thất bại” của nguồn về đúng bước xác thực, giữ, thu, hoàn hoặc nghiệp vụ tài chính khác.
- [ ] Mỗi ca trái chiều truy được đơn, nghĩa vụ, lần thử, giao dịch và bằng chứng nguồn, không ghép chỉ vì số tiền giống nhau.
- [ ] Giữ mốc phát sinh, mốc nhận và mốc quyết định khi có dữ liệu; không dùng thứ tự nhận làm quy tắc thắng mặc định.
- [ ] Chứng minh thất bại của lần cũ không xóa khoản thu hợp lệ của lần khác hoặc yêu cầu khách trả lại phần đã đủ.
- [ ] Nhận cùng sự kiện hoặc nhiều sự kiện về cùng khoản không tăng thu, hoàn, số đơn, giữ chỗ hoặc lệnh giao.
- [ ] Phân biệt hai khoản thu thật với thông báo lặp; ghi đủ nghĩa vụ trả thừa và nguồn tiền liên quan.
- [ ] Tính K bằng các khoản đã xác minh; cùng nghĩa vụ không đồng thời bị trừ ở X và N, và phần chưa rõ không tự biến thành phần thiếu đã kết luận.
- [ ] Sau hủy một phần, đối chiếu giá thực trả từng đơn vị, phí và phân bổ ưu đãi với cam kết đã chốt; tin cũ không phục hồi lượt mã.
- [ ] Giữ N khi hoàn chờ hoặc lỗi; chỉ chuyển sang H theo kết quả hoàn thành công, không lập hoàn độc lập do khách gửi lại.
- [ ] Kiểm quyền từng số lượng ngay tại bàn giao; tin cũ không nhả hàng đã chuyển sang thực hiện, tiền muộn không giành sản phẩm cuối của đơn khác.
- [ ] Có nhánh đối chiếu đúng phạm vi, người phụ trách và mốc xem lại cho mâu thuẫn thật; nghiệp vụ đảo/tranh chấp mới không bị giấu như tin cũ.
- [ ] Thông tin khách phù hợp bằng chứng hiện hành; không gửi lại tin đòi trả chỉ vì nhận thêm bản thông báo thất bại.

## 16. Bản bàn giao nghiệp vụ và kết luận

Một bản đặc tả đạt yêu cầu phải giúp nhóm vận hành và kiểm thử tái dựng được bốn điều: **tin thuộc về ai, sự thật tài chính nào đã được xác minh, quyền nào thực sự thay đổi và khách còn phải làm gì**. Tối thiểu cần có bảng ánh xạ ý nghĩa trạng thái nguồn, quan hệ đơn–nghĩa vụ–lần thử–giao dịch, ma trận phân loại kết quả trái chiều, chính sách xử lý chưa rõ, số liệu đối chiếu theo phần đơn và tiêu chí quan sát tác động một lần.

Thông báo thất bại đến sau thành công không phải lúc nào cũng vô hại và cũng không mặc nhiên là kết quả cuối của đơn. Việc đúng là xác định phạm vi và bằng chứng trước khi thay đổi tiền hoặc quyền hàng. Khi đã thu hợp lệ, đừng bắt khách trả lại chỉ vì một tin cũ; khi còn mâu thuẫn thật, đừng che giấu bằng nhãn thành công; khi có nghiệp vụ mới, hãy ghi đúng nghiệp vụ thay vì viết lại quá khứ.

## 17. Tài liệu tham khảo

Các tài liệu dưới đây dùng để đối chiếu ý nghĩa sự kiện và vòng đời tại một nguồn cụ thể; không thay thế hợp đồng phương thức, chính sách giữ hàng hoặc cam kết quyền lợi của cửa hàng trong ca học.

1. [Stripe Docs — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra cứu sự kiện có thể gửi lại hoặc không theo thứ tự, xác minh nguồn và phân biệt sự kiện với đối tượng tài chính; dùng để xây ma trận kiểm tra tin trái chiều.
2. [Stripe Docs — How Payment Intents and Setup Intents work](https://docs.stripe.com/payments/paymentintents/lifecycle): Tra cứu các giai đoạn yêu cầu hành động, xử lý, chờ thu, thành công và hủy; làm rõ vì sao thành công ở một bước không đồng nghĩa mọi bước đều đã thu tiền.
3. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu khác nhau giữa hủy và hoàn, hoàn một phần, tổng hạn mức hoàn và kết quả hoàn chưa kết thúc; đối chiếu để không dùng nhãn thất bại xóa lịch sử thu hoặc tạo hoàn lặp.
