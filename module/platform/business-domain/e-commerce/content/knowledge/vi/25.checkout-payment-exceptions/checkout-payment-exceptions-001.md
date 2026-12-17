# Xử lý thông báo thanh toán thành công được gửi nhiều lần

> **Trọng tâm bài học:** Phân biệt số lần báo thành công với số khoản thu thật, rồi xác định tác động nào đã hoàn tất hoặc còn thiếu trên từng dòng đơn. **Nguyên tắc cốt lõi:** Cùng khoản thu chỉ được tính một lần; tin đến lại không tạo thêm quyền tồn, giao hoặc hoàn, nhưng cũng không được che mất khoản thu thật thứ hai.

## Mục tiêu học tập

- Phân loại được tin chuyển lại, tin mới về cùng khoản thu, khoản thu thật khác và dữ liệu mâu thuẫn.
- Xác lập phạm vi nhận diện khoản thu đủ để không gộp nhầm hoặc tính lặp khi mã thông báo thay đổi.
- Tính đúng tổng thu, hoàn thành công, nghĩa vụ chưa hoàn và giá trị phần đơn hợp lệ sau hủy một phần.
- Thiết kế kết quả duy nhất khi tin tới đồng thời hoặc việc xác nhận bị gián đoạn, không chỉ ghi một nhãn “idempotent”.
- Viết tiêu chí nghiệm thu giữ đúng số lượng, giá đã phân bổ, quyền của sản phẩm cuối và thông tin cho khách.

Một khoản thu có thể được báo thành công nhiều lần mà khách chỉ bị trừ tiền một lần. Nếu mỗi lần nhận tin đều được coi là một lần khách trả tiền, hệ thống có thể ghi nhận thu thừa, xuất thêm hàng, khôi phục đơn đã hủy hoặc tạo quyền hoàn tiền không tồn tại. Ngược lại, nếu cứ thấy cùng mã đơn là bỏ qua, hệ thống có thể che mất hai khoản thu thật cần xử lý cho khách.

Bài này tập trung vào quyết định nghiệp vụ khi thông báo thành công được gửi lại: xác định **có thêm sự kiện tài chính thật hay chỉ thêm một lần báo tin**, ghi nhận đúng khoản thu, và không thực hiện lại các quyền đi kèm. Phạm vi chính là đơn thương mại điện tử trả trước, bằng tiền VND, với chính sách chỉ cho phép giao phần hàng còn hợp lệ sau khi đã có bằng chứng thu tiền phù hợp. Đơn COD, trả góp, thu nhiều đợt hoặc thanh toán nhiều phương thức cần quy tắc riêng; không áp đặt nguyên xi kết luận của đơn trả trước một lần.

## 1. Vì sao một lần trả tiền lại có nhiều thông báo?

Trong giao dịch trực tuyến, khách, cửa hàng và bên thu tiền không nhất thiết nhìn thấy kết quả cùng lúc. Bên thu tiền có thể gửi lại vì chưa biết cửa hàng đã nhận, đường truyền gián đoạn hoặc kết quả xử lý trước chưa được xác nhận. Người dùng cũng có thể tải lại trang kết quả trong khi một kênh khác vừa báo thành công.

Điều BA cần đặc tả không phải là “làm thế nào để không nhận tin trùng”, mà là **dù nhận lại, kết quả kinh doanh vẫn đúng**. Hệ thống vẫn cần nhận và lưu vết lần báo mới đủ để tra cứu, nhưng không được nhân đôi khoản thu và các hệ quả của nó.

Cần tách ba số lượng:

- **Số lần thông báo:** cửa hàng đã nhận được bao nhiêu lần báo tin.
- **Số khoản thu thật:** có bao nhiêu nghiệp vụ thu tiền riêng biệt đã được xác minh.
- **Số lần thực hiện quyền:** bao nhiêu lần xác nhận đơn, cấp quyền giao, giao hàng, phát hành quyền lợi hoặc hoàn tiền theo từng nghiệp vụ được phép.

Ví dụ, 5 thông báo có thể cùng nói về 1 khoản thu 930.000 đồng. Kết quả đúng là một khoản thu 930.000 đồng, không phải 4.650.000 đồng; một quyền giao cho đúng phần hàng của đơn, không phải năm quyền giao. Nếu trong 5 thông báo có hai khoản thu thật khác nhau, kết quả lại khác: phải ghi nhận cả hai khoản thu thật rồi xác định phần thu thừa, chứ không bỏ khoản thứ hai vì cùng mã đơn.

## 2. Các khái niệm phải phân biệt trước khi gọi là “trùng”

### 2.1. Đơn hàng, lần thử thanh toán, khoản thu và thông báo

| Đối tượng | Ý nghĩa nghiệp vụ | Điều không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Đơn hàng | Cam kết mua các dòng hàng, số lượng, giá, ưu đãi và phí đã chốt | Một đơn không đồng nghĩa chỉ có một lần thử hoặc chỉ có một khoản thu thật |
| Lần thử thanh toán | Một lần khách bắt đầu hoặc tiếp tục việc trả tiền cho đơn | Lần thử không chắc đã thu tiền; lần thử thất bại không xóa khoản thu thật của lần khác |
| Khoản giữ tiền | Bằng chứng số tiền được dành trước theo phương thức thanh toán | Không mặc nhiên là tiền cửa hàng đã thu trong chính sách của bài |
| Khoản thu | Nghiệp vụ tài chính đã thu một số tiền, bằng một đồng tiền, với danh tính xác định | Không tự chứng minh đơn còn hiệu lực hoặc hàng còn có quyền giao |
| Thông báo kết quả | Một lần chuyển thông tin về một nghiệp vụ thanh toán | Hai thông báo không mặc nhiên là hai khoản thu; mã thông báo khác nhau vẫn có thể nói cùng khoản thu |
| Khoản hoàn | Nghiệp vụ trả lại tiền gắn với nghĩa vụ và khoản thu phù hợp | Thông báo thu thành công đến lại không hủy kết quả hoàn hoặc tạo quyền hoàn mới |

Trong nhiều dịch vụ, một mã tham chiếu thanh toán cấp cao có thể chứa nhiều thao tác giữ tiền, thu tiền hoặc hoàn tiền. Vì vậy, BA phải hỏi danh tính nào đại diện cho **đúng nghiệp vụ thu** đang ghi nhận; không tự chọn mã dễ thấy nhất trên màn hình.

### 2.2. Trùng lần chuyển tin và trùng ý nghĩa tài chính

Có hai cách lặp thường gặp:

1. Cùng một thông báo được gửi lại với cùng mã thông báo.
2. Một thông báo mới, mã khác, vẫn mô tả chính khoản thu đã biết.

Cả hai đều không làm tăng tiền nếu đã chứng minh cùng nghiệp vụ thu. Chỉ kiểm tra mã thông báo sẽ bỏ lọt trường hợp thứ hai. Chỉ kiểm tra mã đơn lại quá rộng, vì không phân biệt hai khoản thu thật của cùng đơn.

Một mã giống nhau nhưng nội dung quan trọng khác nhau cũng chưa được coi là bản sao an toàn. Chẳng hạn cùng mã khoản thu nhưng một tin nói 930.000 VND, tin khác nói 93.000 VND. Đây là **mâu thuẫn cần kiểm tra**, không phải lý do cộng thêm 93.000 đồng hoặc âm thầm thay số tiền cũ.

### 2.3. Tính không nhân đôi kết quả

Trong bài, “không nhân đôi kết quả” nghĩa là nhận lại thông tin về cùng nghiệp vụ không làm nghiệp vụ ấy phát sinh lần nữa. Yêu cầu này thường được gọi là tính idempotent. Với BA, phải diễn đạt bằng đầu ra có thể quan sát:

- Cùng khoản thu chỉ làm tăng tổng đã thu một lần.
- Cùng kết quả không làm tăng số lượng giữ chỗ hoặc giảm tồn thêm lần nữa.
- Cùng quyền giao không tạo thêm phần hàng phải giao.
- Cùng nghĩa vụ hoàn không tạo thành nhiều quyền được hoàn.
- Thông báo lặp không đưa đơn, dòng hàng hoặc tiền về trạng thái cũ.

Không nên viết một câu chung chung “xử lý idempotent” rồi coi là đã đủ tiêu chí nghiệm thu. Cần chỉ rõ không được lặp **việc gì**, ở **phạm vi nào**, và bằng chứng nào chứng minh điều đó.

## 3. Hợp đồng nhận diện một khoản thu

### 3.1. Thông tin tối thiểu BA phải làm rõ

Bảng sau là danh sách câu hỏi nghiệp vụ, không phải lược đồ tích hợp bắt buộc. Tên trường thực tế và phạm vi duy nhất phải được xác nhận với tài liệu, hợp đồng và người phụ trách kênh thu tiền của dự án.

| Nhóm thông tin | Cần làm rõ | Rủi ro nếu bỏ qua |
|---|---|---|
| Nguồn và tài khoản nhận | Bên gửi được xác minh là ai, tiền thuộc tài khoản/cửa hàng nào | Nhận nhầm giao dịch của đơn vị khác hoặc tin không đáng tin |
| Danh tính nghiệp vụ | Mã nào nhận diện riêng khoản thu; mã có duy nhất toàn cục hay chỉ trong tài khoản/kênh | Ghép hai khoản thu khác nhau hoặc đếm một khoản hai lần |
| Loại thao tác | Tin nói giữ tiền, thu tiền, hoàn tiền hay điều chỉnh | Cộng giữ tiền như đã thu, hoặc coi hoàn tiền là một lần thu mới |
| Mã tham chiếu cửa hàng | Khoản thu được liên kết với đơn và lần thử nào | Áp tiền đúng số vào sai đơn |
| Số tiền và tiền tệ | Số tiền thực thu, đơn vị biểu diễn, tiền tệ của chính khoản thu | Nhầm đơn vị nhỏ nhất, nhầm tiền tệ hoặc bỏ qua thu thiếu/thu thừa |
| Mức xác nhận | Đã thu thành công có bằng chứng hay chỉ là khách quay lại trang kết quả | Cấp quyền giao khi chưa có khoản thu hợp lệ |
| Mã thông báo và phiên bản | Lần chuyển tin nào, có phải nội dung mới về cùng nghiệp vụ hay không | Bỏ qua một chuyển biến thật hoặc thực hiện lại bản sao |
| Liên kết truy vết | Có thể tra cứu bằng chứng gốc và kết quả xử lý trước ở đâu | Không giải thích được vì sao đơn được xác nhận hoặc chặn |

Không dùng email khách, số điện thoại, số tiền giống nhau, thời điểm gần nhau hoặc “trông có vẻ cùng đơn” để tự khẳng định hai khoản là một. Hai người có thể trả cùng số tiền; một khách có thể đặt hai đơn giống nhau; cùng một đơn có thể có hai khoản thu thật.

### 3.2. Hai lớp kiểm tra độc lập

**Lớp thông báo** trả lời: “Lần báo tin này đã từng nhận chưa?” Lớp này hữu ích cho truy vết và nhận diện việc chuyển lại.

**Lớp nghiệp vụ tài chính** trả lời: “Khoản thu đang được nói đến đã được ghi nhận chưa?” Đây mới là lớp bảo vệ số tiền và quyền lợi khách hàng khi mã thông báo đổi nhưng ý nghĩa tài chính không đổi.

Khi một lần thử được cập nhật từ đang xử lý sang thu thành công, đây có thể là thông tin mới hợp lệ của cùng lần thử. Không được bỏ chỉ vì “đã thấy mã này”. Nếu khoản thu chưa được ghi nhận và bằng chứng hiện tại hợp lệ, cửa hàng phải cập nhật lần đầu. Sau đó, mọi thông báo thành công tương đương không được cộng tiền lần nữa.

### 3.3. Điều kiện để chốt là bản sao không tạo tiền mới

Chỉ kết luận không có khoản thu mới sau khi đủ căn cứ rằng:

1. Nguồn thông tin đã được xác minh theo kênh được chấp nhận.
2. Danh tính thu tiền thuộc cùng phạm vi tài khoản/kênh và cùng loại thao tác.
3. Khoản thu đã có trong lịch sử của cửa hàng.
4. Số tiền, tiền tệ và liên kết đơn không mâu thuẫn với bằng chứng đang lưu.
5. Không có nội dung điều chỉnh có ý nghĩa kinh tế đòi hỏi một quy trình riêng.

Nếu thiếu căn cứ nhận diện, trạng thái phù hợp là **chưa đủ dữ liệu để phân loại**, không phải “chắc trùng”. Khi đó phải có người hoặc luồng xử lý ngoại lệ chịu trách nhiệm làm rõ; không giao thêm hàng, không tự hoàn tiền chỉ vì số lần tin đến nhiều.

## 4. Các quy tắc tiền và quyền không được thay đổi vì thông báo lặp

### 4.1. Tiền đã thu tính theo khoản thu, không theo số tin

Trong phạm vi một đơn, dùng các đại lượng minh họa:

- `C`: tổng tiền đã thu từ các nghiệp vụ thu riêng biệt đã xác minh, mỗi nghiệp vụ tính một lần.
- `F`: tổng tiền đã hoàn thành công từ các nghiệp vụ hoàn riêng biệt, mỗi nghiệp vụ tính một lần.
- `N`: nghĩa vụ còn phải trả lại khách, chưa hoàn thành; khoản hoàn đang chờ hoặc chưa rõ kết quả vẫn phải được kiểm soát trong nghĩa vụ này, không được coi là tiền tự do.
- `V`: giá trị phần đơn cửa hàng còn có quyền thực hiện hoặc đã thực hiện và được giữ lại theo chính sách đã chốt.

Các con số dùng để đối chiếu quyền và tiền, không thay thế sổ kế toán đầy đủ. Với các tình huống đơn giản trong bài, không có phí thanh toán cửa hàng chịu, tranh chấp hoặc điều chỉnh khác:

```text
Tiền ròng đã thu = C - F
Nghĩa vụ chưa hoàn không biến mất vì thông báo thu đến lại.
Tiền giữ cho phần đơn hợp lệ = C - F - N
Sau khi giải quyết đủ: C - F = V và N = 0.
```

Trước khi một khoản hoàn hoàn thành, `C - F` có thể lớn hơn `V` vì cửa hàng vẫn đang giữ tiền phải trả khách. Không được lấy phần chênh này để kết luận có ngân sách giao thêm hàng. Trong một hệ thống có khoản thu thừa, phải kiểm soát quyền được trả lại khoản thu thừa; không vừa tính nó vào `N` vừa trừ thêm một biến khác cho cùng nghĩa vụ.

Một thông báo lặp về khoản đã ghi nhận không làm đổi `C`. Nó cũng không làm đổi `F`, `N` hoặc `V`. Nếu hiện trạng nghiệp vụ đã thay đổi bởi một quyết định hủy hay hoàn trước đó, giữ nguyên hiện trạng ấy.

### 4.2. Có tiền không đồng nghĩa có quyền giao

Quyền giao phải gắn với đúng dòng, đúng số lượng và trạng thái hiện hành:

- Đơn hoặc phần hàng còn hiệu lực.
- Có quyền sử dụng tồn hoặc giữ chỗ hợp lệ theo chính sách.
- Không có quyết định hủy hoặc lệnh dừng chưa giải quyết chặn số lượng đang xét.
- Điều kiện thanh toán phù hợp đã thỏa mãn.
- Số lượng chưa được bàn giao trước đó.

Nhận lại tin thu không được tạo thêm giữ chỗ, không giành lại đơn vị tồn cuối đã giải phóng và bán cho khách khác, không hồi sinh phần đơn đã hủy. Nếu đơn đã bị đóng nhưng tiền thực tế vào sau đó, đó là ngoại lệ “thu tiền cho đơn không còn quyền thực hiện”; cần xử lý quyền lợi tài chính, không tự mở lại đơn.

### 4.3. Không nhân đôi các tác động phía sau

BA nên liệt kê tác động theo đúng nghiệp vụ của dự án thay vì chỉ kiểm tra trạng thái đơn:

| Tác động | Kết quả khi xử lý lần đầu hợp lệ | Khi nhận lại cùng khoản thu |
|---|---|---|
| Ghi nhận tiền | Gắn một khoản thu với đúng đơn, đúng tiền tệ | Không tăng số đã thu hoặc sinh khoản thu mới |
| Xác nhận đơn | Xác nhận phần còn đủ điều kiện theo chính sách | Không xác nhận lại phần đã hủy hoặc đã đóng |
| Tồn và giữ chỗ | Dùng/duy trì quyền tồn theo luồng đã chốt | Không tạo giữ chỗ mới, không trừ thêm tồn |
| Quyền giao | Cấp hoặc mở điều kiện giao đúng số lượng còn hợp lệ | Không thêm kiện, thêm dòng hoặc thêm số lượng phải giao |
| Quyền lợi ưu đãi | Ghi nhận việc sử dụng quyền theo chính sách của đơn | Không tính hai lần lượt dùng, không tự hoàn lại mã giảm |
| Chứng từ và đối chiếu | Gắn một kết quả kinh tế với chứng từ/nghiệp vụ tương ứng | Không sinh thêm nghĩa vụ tài chính chỉ vì lần báo tin mới |
| Thông tin cho khách | Báo kết quả đã có căn cứ | Không báo như một giao dịch mới hoặc khiến khách tưởng bị thu thêm |

Không mặc định thông báo lặp thì cấm mọi công việc còn thiếu. Nếu lần đầu đã ghi tiền nhưng chưa hoàn tất một tác động hợp lệ, cửa hàng cần tiếp tục **phần việc chưa làm**, dưới cùng danh tính nghiệp vụ, thay vì ghi tiền lại hoặc bỏ dở luôn.

## 5. Luồng quyết định nghiệp vụ khi nhận tin thành công

Sơ đồ sau thể hiện quyết định nghiệp vụ; điều kiện không nhân đôi phải đúng cả khi các nhánh được xử lý đồng thời, không chỉ khi chạy lần lượt.

```mermaid
flowchart TD
    A["Nhận tin báo thu thành công"] --> B{"Nguồn, ý nghĩa và danh tính đủ căn cứ?"}
    B -->|Chưa| C["Chờ tra cứu; không cấp quyền từ tin chưa xác minh"]
    B -->|Đủ| D{"Khoản thu đã có trong đúng phạm vi?"}
    D -->|Chưa| E["Xác minh liên kết và tiền; ghi một khoản thu thật"]
    D -->|Rồi| F{"Tiền, tiền tệ và liên kết có khớp?"}
    F -->|Không| G["Giữ bằng chứng cũ; mở hồ sơ mâu thuẫn"]
    F -->|Có| H["Không tăng tổng thu; xem tác động còn thiếu"]
    E --> I["Phân bổ tiền; nhận diện thu thừa hoặc ngoại lệ"]
    I --> J["Kiểm quyền hàng hiện hành và nghĩa vụ phải trả khách"]
    H --> J
    J --> K{"Còn phần việc hợp lệ chưa hoàn tất?"}
    K -->|Có| L["Chỉ hoàn tất phần thiếu dưới cùng danh tính nghiệp vụ"]
    K -->|Không| M["Giữ kết quả đã chốt; không giao hoặc hoàn thêm"]
    L --> N["Lưu vết và hiển thị kết quả nhất quán"]
    M --> N
```

Một nhánh đã ghi tiền nhưng thiếu xác nhận không được quay lại cộng tiền ở E. Bằng chứng tiền và quyền hàng vẫn được kiểm tra riêng: biết khoản thu đã tồn tại không đủ để cho giao một đơn đã hủy.

### 5.1. Bước 1 — Xác định nguồn và ý nghĩa

Kiểm tra đây có phải nguồn được chấp nhận và “thành công” thực sự nói đến thu tiền hay không. Trang cảm ơn, ảnh chụp màn hình hoặc lời khách nói đã thanh toán có thể là tín hiệu để tra cứu, nhưng không tự thay thế bằng chứng thu tiền phù hợp. Nếu chưa xác minh, giữ trạng thái chờ kiểm tra theo chính sách và không cấp quyền giao chỉ từ tín hiệu này.

### 5.2. Bước 2 — Định danh khoản thu và tìm kết quả đã biết

Tìm trên đúng phạm vi tài khoản/kênh, loại nghiệp vụ và danh tính khoản thu. Có thể gặp:

- Chưa có khoản thu này: tiếp tục kiểm tra liên kết đơn và số tiền.
- Đã có và khớp: không tạo tiền mới; chuyển sang đối chiếu các tác động đã hoàn tất/chưa hoàn tất.
- Đã có nhưng mâu thuẫn: chuyển ngoại lệ, bảo toàn số liệu có căn cứ; không ghi đè im lặng.
- Không đủ danh tính: yêu cầu tra cứu, không đoán bằng tổng tiền hoặc thông tin người trả.

### 5.3. Bước 3 — Kiểm tra khoản thu mới có đáp ứng đơn hay không

Nếu là khoản thu riêng biệt mới, cần ghi nhận đúng sự thật tiền sau khi xác minh, kể cả khi đơn đã có một khoản thu đủ. Sau đó mới quyết định phần nào đáp ứng nghĩa vụ của đơn, phần nào là thu thừa hoặc chưa phân bổ.

Khoản thu khác tiền tệ, sai đơn hoặc không khớp số tiền kỳ vọng phải đi luồng ngoại lệ tương ứng. Việc hai tin đều có chữ “success” không làm mất nhu cầu đối chiếu. Không sửa giá trị đơn, giá dòng hoặc ưu đãi để “khớp” một khoản thu bất thường.

### 5.4. Bước 4 — Chốt quyền trên hiện trạng đơn

Khi ghi nhận tiền lần đầu, đánh giá đơn tại thời điểm chốt nghiệp vụ, không lấy trạng thái đơn ở lúc khách bắt đầu trả tiền làm quyền vĩnh viễn. Nếu hủy đã được chấp nhận trước đó, tiền đến lại không đảo hủy. Nếu hàng đã giao, không cấp thêm quyền giao. Nếu chỉ một dòng bị hủy, không coi toàn đơn đã trở lại nguyên trạng.

### 5.5. Bước 5 — Hoàn tất có kiểm soát phần việc còn thiếu

Phải phân biệt “đã nhận tin”, “đã ghi nhận khoản thu” và “đã hoàn tất tác động liên quan”. Nếu có gián đoạn giữa các việc, lần xử lý tiếp theo cần biết chính xác phần nào đã hoàn thành để chỉ tiếp tục phần còn lại.

Yêu cầu đầu ra đối với việc xử lý đồng thời: hai lần xử lý cùng khoản thu không được cùng dựa vào kết quả “chưa thấy” rồi mỗi bên ghi thêm tiền hoặc cấp thêm quyền giao. BA cần đặc tả kết quả thống nhất khi hai bản tin tới gần nhau; lựa chọn cơ chế kỹ thuật thuộc nhóm thiết kế hệ thống.

### 5.6. Bước 6 — Trả kết quả nhất quán và lưu vết

Kết quả trả cho kênh thanh toán phải tuân thủ hợp đồng tích hợp thực tế, không tự áp một mã phản hồi dùng chung cho mọi cổng. Về nghiệp vụ, lần nhận lại phải liên kết được với kết quả đã chốt: đã ghi tiền, không có khoản thu mới, tác động nào đã có hoặc đang cần hoàn tất.

Không coi việc trả lời “đã nhận” cho phía gửi là bằng chứng rằng đơn đã đủ điều kiện giao. Đây là hai tầng kết quả khác nhau.

## 6. Ma trận phân loại tình huống

| Tình huống nhận được | Phân loại | Tiền và quyền cần giữ đúng |
|---|---|---|
| Cùng mã thông báo, cùng khoản thu, nội dung khớp | Chuyển lại cùng tin | Không tăng tiền; kiểm tra phần việc còn thiếu nếu có |
| Mã thông báo mới, cùng khoản thu, nội dung khớp | Tin khác về cùng nghiệp vụ | Vẫn không tăng tiền và không thực hiện lại tác động đã có |
| Cùng đơn, khoản thu mới riêng biệt đã được xác minh | Một khoản thu thật khác | Ghi nhận tiền thật, xác định thu thừa/tiền chưa phân bổ; không tạo thêm hàng |
| Cùng mã khoản thu nhưng khác tiền, tiền tệ hoặc đơn | Mâu thuẫn dữ liệu | Không cộng và không ghi đè tùy tiện; chuyển kiểm tra có người chịu trách nhiệm |
| Cùng lần thử, từ đang xử lý thành đã thu; chưa có khoản thu được ghi | Chuyển biến mới hợp lệ nếu đủ bằng chứng | Ghi tiền lần đầu, đánh giá quyền hiện hành |
| Thành công đến lại sau khi một phần hàng đã hủy và hoàn | Thông tin cũ được chuyển lại | Giữ nguyên hủy, tiền hoàn và giá trị phần đơn còn lại |
| Thành công đến lại khi đơn đã giao đủ | Không có quyền giao mới | Giữ số lượng đã giao; không tạo đơn/kiện mới |
| Thành công lần đầu được xác minh khi đơn đã hết hạn, hàng đã giải phóng | Khoản thu không tự khôi phục quyền thực hiện | Ghi nhận đúng tiền, chặn giao tự động và giải quyết ngoại lệ quyền lợi khách |
| Hai bản tin cùng khoản thu được xử lý đồng thời | Cạnh tranh xử lý cùng nghiệp vụ | Cuối cùng chỉ một khoản thu, một tác động cho từng quyền được phép |
| Chỉ thấy cùng số tiền nhưng không đủ danh tính khoản thu | Chưa đủ căn cứ | Tra cứu; không tự gộp và không tự hoàn |

Điểm mấu chốt: **phân loại theo sự thật kinh tế trước, quyết định quyền thực hiện theo hiện trạng sau**. Không dùng nhãn “trùng” như lý do bỏ qua mọi bước còn lại.

## 7. Ví dụ hoàn chỉnh: một khoản thu, nhiều thông báo, hủy một phần

### 7.1. Giỏ hàng và chính sách giả định

Cửa hàng Mây bán đơn `MAY-501` bằng VND:

| Dòng | Số lượng | Đơn giá | Tiền hàng trước giảm |
|---|---:|---:|---:|
| T — hộp trà | 2 | 300.000 | 600.000 |
| B — bình giữ nhiệt | 1 | 400.000 | 400.000 |
| Tổng tiền hàng | 3 sản phẩm | | 1.000.000 |

Chính sách riêng của tình huống:

- Mã giảm toàn đơn 100.000 được phân bổ theo tỷ trọng tiền hàng, chốt khi đặt đơn và không xét lại ngưỡng khi hủy một phần.
- Phí giao hàng 30.000; vẫn thu đủ nếu còn giao ít nhất một phần đơn. Hủy toàn bộ trước giao thì hoàn cả phí.
- Đơn trả trước một lần, cần thu đủ 930.000 trước khi xét quyền giao; phần hàng phải còn hợp lệ và có giữ chỗ.
- Trà được phân bổ giảm 60.000 cho 2 hộp, tức 30.000/hộp. Mỗi hộp thực trả 270.000.
- Bình được phân bổ giảm 40.000, thực trả 360.000.
- Một bình cuối cùng đã được giữ cho `MAY-501`. Ghi nhận thanh toán không tạo thêm giữ chỗ cho bình này.
- Các khoản thu/hoàn đều là giao dịch thật đã xác minh khi bảng nói “đã thu”/“đã hoàn”. Không có phí thanh toán, tranh chấp hoặc khoản điều chỉnh khác.

Số tiền phải trả:

```text
Tiền trà sau giảm = 600.000 - 60.000 = 540.000
Tiền bình sau giảm = 400.000 - 40.000 = 360.000
Tổng phải trả = 540.000 + 360.000 + 30.000 = 930.000 VND
```

Giảm giá là quyền đã phân bổ vào giá thực trả, không phải khoản tiền khách đã thanh toán để sau này hoàn lại lần nữa. Không được vừa hoàn 270.000 cho một hộp trà vừa cộng lại 30.000 phần giảm của hộp đó.

### 7.2. Nhật ký kết quả mong đợi

Bên thu tiền và tài khoản cửa hàng đã được xác minh. `THU-501` nhận diện đúng một nghiệp vụ thu 930.000 VND; `HOAN-501` nhận diện một nghiệp vụ hoàn 270.000 VND. Các mã thông báo dưới đây chỉ minh họa từng lần chuyển tin.

| Bước | Dữ kiện | C | F | N | V | Kết quả đúng |
|---|---|---:|---:|---:|---:|---|
| 1 | Đơn tạo, giữ chỗ T2, B1; chưa có bằng chứng thu | 0 | 0 | 0 | 930.000 | Chưa đủ điều kiện tiền để giao |
| 2 | Tin E1 xác minh `THU-501` đã thu 930.000 | 930.000 | 0 | 0 | 930.000 | Ghi nhận một khoản thu; phần đơn còn hợp lệ được xét quyền giao, không tạo giữ chỗ lần hai |
| 3 | E1 gửi lại với nội dung khớp | 930.000 | 0 | 0 | 930.000 | Ghi nhận lần nhận lại, không tăng tiền, không tăng quyền giao |
| 4 | E2 mới vẫn nói `THU-501` đã thu 930.000 | 930.000 | 0 | 0 | 930.000 | Nhận diện cùng khoản thu dù mã tin khác; không tạo tiền mới |
| 5 | Trước khi kho nhận, khách hủy 1 hộp trà và được chấp nhận | 930.000 | 0 | 270.000 | 660.000 | Hủy đúng T1, giải phóng đúng 1 giữ chỗ trà; phần còn lại T1, B1 và phí 30.000 |
| 6 | `HOAN-501` hoàn xong 270.000 | 930.000 | 270.000 | 0 | 660.000 | Tiền ròng 660.000, bằng phần đơn còn hợp lệ |
| 7 | E3 lại báo `THU-501` thành công 930.000 | 930.000 | 270.000 | 0 | 660.000 | Giữ nguyên đã hủy T1 và đã hoàn; không khôi phục đơn về T2, B1 |
| 8 | Kho bàn giao T1, B1 theo quyền hiện hành | 930.000 | 270.000 | 0 | 660.000 | Tiêu thụ quyền giao đúng một lần; không giao hộp trà đã hủy |
| 9 | E2 được chuyển lại sau bàn giao | 930.000 | 270.000 | 0 | 660.000 | Không tạo thêm lệnh giao, không trừ tồn hoặc dùng ưu đãi lần nữa |

Ở bước 5, `C - F - N = 930.000 - 0 - 270.000 = 660.000`. Cửa hàng vẫn đang giữ 930.000 về mặt tiền chưa hoàn, nhưng chỉ 660.000 thuộc phần đơn còn thực hiện; 270.000 là quyền lợi phải trả khách. Ở bước 6, nghĩa vụ 270.000 chuyển sang đã hoàn: `F` tăng đúng khi `N` giảm. E3 không được làm `F` trở về 0.

### 7.3. Quyền tồn kho của sản phẩm cuối

Bình B1 là một đơn vị tồn đã được giữ. E1, E2 và E3 không phải ba quyết định mua mới. Kết quả cần kiểm tra là:

- Trước bàn giao, chỉ một giữ chỗ bình gắn với `MAY-501` theo chính sách.
- Khách khác không được lấy đơn vị bình ấy khi quyền giữ chỗ còn hợp lệ.
- Khi bình đã được bàn giao, không giữ thêm một bình hoặc sinh nhu cầu giao bình thứ hai chỉ vì tin thanh toán lặp.
- Nếu ở một nhánh độc lập đơn đã hủy và bình được giải phóng rồi cấp cho khách khác, tin thu đến lại không giành bình về cho đơn cũ.

Không cộng nhánh độc lập cuối cùng vào nhật ký ở trên: trong nhật ký, đơn chỉ hủy một hộp trà và bình vẫn được giao hợp lệ.

### 7.4. Khi xử lý bị gián đoạn

Giả sử sau khi ghi nhận `THU-501` ở bước 2, việc ghi dấu xác nhận phần đơn hợp lệ chưa hoàn thành. Khi nhận lại tin, kết quả mong muốn là tiếp tục hoàn tất việc xác nhận còn thiếu cho đúng phần hàng, không tăng `C` thêm 930.000.

Ngược lại, nếu quyền giao đã được cấp nhưng màn hình khách chưa cập nhật, lần nhận lại không được cấp quyền giao lần hai. Cần giúp khách nhìn thấy kết quả hiện có hoặc trạng thái đang hoàn tất, không phát minh một giao dịch mới cho dễ xử lý.

BA không cần chỉ định tên bảng, cơ chế khóa hay công nghệ hàng đợi để viết hai yêu cầu trên. Nhưng phải yêu cầu nhóm thiết kế chỉ ra được dấu vết nào chứng minh việc nào đã làm, và kiểm thử xác nhận rằng gián đoạn ở giữa không làm mất hoặc nhân đôi tác động.

### 7.5. Vì sao chọn các quyết định này?

1. **Neo hoàn vào giá thực trả của từng đơn vị:** 270.000/hộp trà giải thích được cả nghĩa vụ hoàn lẫn 660.000 còn lại. Dùng giá niêm yết 300.000 hoặc tính lại ưu đãi sẽ làm sai quyền khách đã chốt.
2. **Giữ danh tính khoản thu độc lập với mã tin:** E2 là một bản tin mới nhưng vẫn thuộc THU-501. Nhật ký nhận có thể tăng mà sổ tiền không tăng; ngược lại THU-A và THU-B ở nhánh riêng vẫn được ghi đầy đủ.
3. **Tách ghi tiền khỏi quyền hàng hiện hành:** sự thật đã thu 930.000 không làm hộp trà đã hủy sống lại. Quyết định giao chỉ dựa vào T1, B1 còn hợp lệ và chưa bàn giao, kể cả khi tin cũ chứa ảnh chụp T2, B1.
4. **Theo dõi phần việc thiếu thay vì làm lại toàn luồng:** gián đoạn sau ghi tiền được tiếp tục tại xác nhận chưa hoàn tất; gián đoạn sau cấp quyền không được cấp lần hai. Nhờ đó bản tin lặp vừa không tạo tác động thừa vừa không bỏ dở quyền đã được phép.

Nhánh biên ở mục 7.3 là **thay thế** cho nhật ký chính: nếu hủy toàn đơn đã có hiệu lực, bình đã cấp cho khách khác, không thể giữ đồng thời kết quả “đã giao B1 cho MAY-501”. Khi đã xác minh đủ 930.000 và chính sách hủy toàn bộ trước giao áp dụng, giá trị thực hiện `V=0`, nghĩa vụ hoàn toàn bộ là 930.000; bản tin THU-501 đến lại không nhân nghĩa vụ ấy. Chỉ khi khoản hoàn tương ứng đã hoàn tất mới chuyển số đó từ `N` sang `F`; không tự chọn phương án giao thay thế cho khách.

## 8. Hai khoản thu thật không phải hai bản sao

Xét **một nhánh độc lập**, bắt đầu lại từ đơn `MAY-501` còn nguyên T2, B1, chưa hủy, phải trả 930.000. Khách tưởng lần đầu chưa thành công nên trả thêm lần nữa. Có đủ bằng chứng về hai nghiệp vụ thu riêng `THU-A` và `THU-B`, mỗi khoản 930.000 VND, thuộc cùng đơn.

Kết luận đúng:

1. `C = 1.860.000`, vì thực tế cửa hàng đã thu hai lần. Không được xóa `THU-B` dưới nhãn thông báo trùng.
2. Giá trị đơn vẫn `V = 930.000`. Không nhân đôi số lượng thành T4, B2 và không tính mã giảm hai lần.
3. Phần thu vượt 930.000 cần một nghĩa vụ xử lý cho khách theo chính sách đã duyệt. Trong nhánh này giả định cửa hàng chấp nhận hoàn đủ khoản thu thứ hai, nên `N = 930.000` cho đến khi hoàn xong.
4. Khi hoàn thành công 930.000, `F = 930.000`, `N = 0`; tiền ròng còn 930.000, đúng giá trị đơn.
5. Nếu `THU-A` hoặc `THU-B` tiếp tục được báo lại, không tăng `C`, không tạo thêm nghĩa vụ hoàn 930.000 và không hoàn lần hai.

Chính sách thực hiện hoàn vào giao dịch nào phải được xác định rõ trên khoản thu và nghĩa vụ đã chấp nhận, không chỉ trên mã đơn. Khi kết quả hoàn chưa rõ, phải kiểm tra kết quả của việc hoàn đang có trước khi tạo một lần thực hiện khác có nguy cơ trả tiền hai lần.

Việc ghi nhận đủ tiền thật không đồng nghĩa tự động được phép hoàn mà không kiểm tra. Một bản tin thiếu danh tính, không xác thực hoặc mâu thuẫn cần xác minh; không khởi tạo trả tiền chỉ vì màn hình hiển thị hai dòng tương tự.

## 9. Lỗi thường gặp và cách sửa

| Lỗi trong yêu cầu hoặc vận hành | Hậu quả | Cách sửa ở mức nghiệp vụ |
|---|---|---|
| Mỗi tin “thành công” cộng thêm tiền | Tạo doanh thu/thu thừa giả; có thể tạo hoàn tiền không tồn tại | Tính theo khoản thu riêng đã xác minh, lưu số lần nhận tin riêng |
| Chống lặp chỉ bằng mã thông báo | Mã mới về cùng khoản thu lọt qua và bị tính lần hai | Nhận diện thêm lớp danh tính nghiệp vụ thu tiền |
| Chống lặp chỉ bằng mã đơn | Che mất khoản thu thật thứ hai của khách | Phân biệt khoản thu riêng với giá trị đơn; quản lý thu thừa riêng |
| Dùng cùng số tiền và thời điểm gần nhau để gộp | Gộp nhầm giao dịch của hai đơn hoặc hai người | Dùng danh tính và phạm vi được xác nhận; thiếu dữ liệu thì tra cứu |
| Cùng mã nhưng khác nội dung vẫn bỏ im lặng | Mất dấu sai lệch tiền tệ, số tiền hoặc liên kết đơn | Phân loại mâu thuẫn, giữ bằng chứng và giao trách nhiệm xử lý |
| Nhận lại tin thì đưa trạng thái về “đã trả đủ, chờ giao” | Mở lại phần đã hủy, đã hoàn hoặc đã giao | Cập nhật sự thật khoản thu, không ghi đè vòng đời đơn bằng một nhãn cũ |
| Trả lại thành công là coi mọi tác động đã xong | Bỏ dở xác nhận hoặc quyền lợi sau một lần xử lý gián đoạn | Theo dõi kết quả từng tác động, tiếp tục phần chưa hoàn tất |
| Hai luồng cùng thấy chưa có khoản thu rồi cùng ghi | Nhân đôi tiền dù mỗi luồng “đã kiểm tra” | Đặc tả kết quả duy nhất khi xử lý đồng thời và kiểm thử tình huống cạnh tranh |
| Thanh toán lại đồng nghĩa đặt thêm hàng | Bán vượt tồn, đặc biệt với sản phẩm cuối | Giữ số lượng theo đơn và quyền tồn hiện hành; giao dịch tài chính không sinh thêm hàng |
| Thông báo thu lặp xóa số tiền đã hoàn | Mất quyền lợi khách hoặc mở sai ngân sách giao | Bảo toàn lịch sử thu, hoàn và nghĩa vụ riêng; không dùng một cờ thay cho tất cả |
| Thấy nhiều tin liền tự hoàn bớt | Hoàn tiền dù thực tế chỉ thu một lần | Chỉ tạo quyền hoàn từ lý do nghiệp vụ đã xác minh, không từ số lượng bản tin |
| Gửi cho khách tin “bạn vừa thanh toán” sau mỗi lần lặp | Khách nghĩ bị trừ nhiều lần và tiếp tục trả hoặc khiếu nại | Hiển thị kết quả nhất quán của khoản thu đã có; chỉ báo hành động mới khi thật sự có |

## 10. Bộ tiêu chí nghiệm thu trọng tâm

Các tiêu chí dưới đây dùng dữ kiện `MAY-501` và các nhánh đã nêu. Mỗi tiêu chí cần kiểm chứng cả trạng thái nghiệp vụ, số tiền và quyền thực hiện, không chỉ mã phản hồi của kênh thanh toán.

| Mã | Cho trước | Khi | Kết quả phải quan sát được |
|---|---|---|---|
| AC1 | Đơn còn hợp lệ, cần 930.000; chưa ghi `THU-501` | Tin thu được xác minh, khớp đơn và số tiền | `C=930.000`; đúng một khoản thu; không tăng số lượng đặt hoặc giữ chỗ |
| AC2 | AC1 đã hoàn tất | Cùng mã tin, cùng nội dung đến lại | `C` không đổi; không có quyền giao/chứng từ nghiệp vụ mới do lần lặp |
| AC3 | AC1 đã hoàn tất | Mã tin khác mô tả cùng `THU-501` | Kết quả như AC2; có thể truy vết hai lần báo về cùng khoản thu |
| AC4 | Hai bản tin cùng `THU-501` tới khi chưa luồng nào chốt | Hai luồng xử lý cùng lúc | Cuối cùng một khoản thu 930.000; không có hai quyền sử dụng cùng giữ chỗ hoặc hai lần giao |
| AC5 | Tiền đã ghi nhưng xác nhận phần đơn hợp lệ chưa hoàn tất do gián đoạn | Nhận lại cùng khoản thu | Chỉ hoàn tất phần việc còn thiếu; tiền vẫn 930.000; không bỏ dở vì coi là trùng |
| AC6 | Hủy T1 đã chấp nhận, hoàn 270.000 đã thành công | Nhận lại tin thu 930.000 của `THU-501` | `C=930.000`, `F=270.000`, `N=0`, `V=660.000`; T1 đã hủy không có quyền giao trở lại |
| AC7 | Đã giao đúng T1, B1 của phần còn lại | Nhận lại tin thu cũ | Không tạo thêm kiện hoặc số lượng phải giao; tồn không bị giảm thêm |
| AC8 | Nhánh độc lập: hai khoản `THU-A`, `THU-B` riêng biệt, mỗi khoản 930.000, đã xác minh | Ghi nhận cả hai khoản và áp dụng chính sách hoàn khoản thứ hai | `C=1.860.000`, `V=930.000`, `N=930.000` trước hoàn; đơn vẫn T2, B1 |
| AC9 | Nhánh AC8 đã hoàn thành khoản hoàn 930.000 | Một trong hai khoản thu được báo lại | `C=1.860.000`, `F=930.000`, `N=0`; không tạo quyền hoàn mới |
| AC10 | Cùng danh tính thu đã lưu 930.000 VND | Tin mới nói số tiền hoặc tiền tệ khác | Báo mâu thuẫn để kiểm tra; không ghi đè số đã xác minh hoặc tự cộng phần chênh |
| AC11 | Đơn đã đóng, giữ chỗ bình đã giải phóng và cấp cho đơn khác | Tin về khoản thu cũ đến lại hoặc khoản thu muộn được xác minh | Không tự mở đơn/giành lại bình; nếu là khoản thu mới thì xử lý tài chính theo ngoại lệ riêng |
| AC12 | Chỉ có ảnh trang thành công hoặc tin chưa xác minh | Đề nghị giao hàng hoặc hoàn vì nghi bị thu trùng | Chưa cấp quyền từ bằng chứng này; tra cứu theo quy trình, không tự giao/hoàn |

Với AC11 phải chỉ rõ loại sự kiện khi viết ca kiểm thử cụ thể. Thông báo lặp khoản thu cũ không làm tăng tiền; khoản thu mới đến muộn vẫn phải ghi nhận sự thật sau xác minh. Cả hai đều không tự sinh quyền hàng mới.

## 11. Bài thực hành

### Bài 1 — Phân loại tin mà không đếm nhầm khoản thu

Đơn `BAI-101` phải trả 480.000 VND, trả trước một lần, hàng và giữ chỗ còn hợp lệ. Cửa hàng dùng tài khoản nhận M1. Các dữ kiện sau đã được xác minh đúng nguồn; chưa có hoàn/hủy. Xét theo thứ tự:

| Dòng nhận tin | Mã tin | Danh tính khoản thu | Tài khoản | Số tiền | Nội dung |
|---|---|---|---|---:|---|
| 1 | E11 | C11 | M1 | 480.000 VND | Đã thu thành công |
| 2 | E11 | C11 | M1 | 480.000 VND | Cùng nội dung dòng 1 được gửi lại |
| 3 | E12 | C11 | M1 | 480.000 VND | Tin mới về khoản thu C11 |
| 4 | E13 | C12 | M1 | 480.000 VND | Một khoản thu riêng khác, xác minh là thật |
| 5 | E14 | C12 | M1 | 48.000 VND | Cùng danh tính C12 nhưng dữ liệu mâu thuẫn với khoản đã xác minh |

Yêu cầu:

1. Phân loại từng dòng thành khoản thu mới, bản tin lặp hoặc mâu thuẫn.
2. Tính `C` sau mỗi dòng, không coi dòng 5 là khoản thu mới hoặc một quyết định điều chỉnh hợp lệ.
3. Nếu chính sách chấp nhận hoàn khoản thu thứ hai, nêu `V` và `N` trước khi hoàn; giải thích vì sao không có thêm quyền giao.
4. Nêu ít nhất hai bằng chứng cần để người xử lý sau giải thích được dòng 3 và dòng 5.

### Bài 2 — Tiền thu cũ đến lại sau khi hủy và hoàn một phần

Đơn độc lập `BAI-202` gồm 2 áo, giá 250.000/áo, và 1 túi giá 500.000. Giảm toàn đơn 100.000 phân bổ theo tỷ trọng tiền hàng, chốt khi đặt đơn và không xét lại khi hủy một phần. Phí vận chuyển 20.000 vẫn thu đủ nếu còn giao ít nhất một phần. Không có điều chỉnh khác.

Khách đã được xác minh thu đủ bằng khoản `C202`. Trước khi kho nhận, hủy 1 áo được chấp nhận; khoản hoàn đúng giá trị áo thực trả đã hoàn thành. Phần còn lại giữ chỗ hợp lệ và chưa giao. Sau đó xuất hiện ba lần báo thành công của chính `C202`, trong đó hai lần có mã thông báo mới.

Yêu cầu:

1. Tính giá thực trả từng áo, chiếc túi, tổng thu ban đầu và tiền hoàn.
2. Tính `C`, `F`, `N`, `V` sau khi hoàn và sau ba thông báo lặp.
3. Xác định số lượng được xét giao, việc nào không được thực hiện lại và cách xử lý nếu một thông báo vẫn mô tả đơn ở ảnh chụp cũ có 2 áo.
4. Viết hai tiêu chí nghiệm thu: một về số tiền, một về quyền hàng.

### Bài 3 — Xử lý gián đoạn và tranh chấp quyền của sản phẩm cuối

Đơn độc lập `BAI-303` mua 1 máy xay cuối cùng giá phải trả 1.200.000 VND, miễn phí giao. Chính sách yêu cầu khoản thu được xác minh và giữ chỗ còn hợp lệ trước khi cấp quyền giao. Không có giảm giá, hoàn hoặc khoản thu khác ngoài dữ kiện từng nhánh.

Xét ba nhánh độc lập, không nối chúng thành một chuỗi:

- **Nhánh A:** `C303` đã ghi nhận thu 1.200.000; hệ thống gián đoạn trước khi hoàn tất xác nhận phần đơn còn hợp lệ. Giữ chỗ vẫn thuộc đơn. Nhận lại tin thành công của `C303`.
- **Nhánh B:** `C303` đã ghi nhận, đơn đã xác nhận và máy đã được bàn giao một lần. Hai tin cùng khoản thu tới đồng thời.
- **Nhánh C:** đơn đã hết hạn theo chính sách, giữ chỗ đã được giải phóng và máy đã cấp hợp lệ cho một đơn khác. Lúc này mới xác minh được khoản thu `C303` 1.200.000 cho đơn cũ; không có bằng chứng khoản thu này đã được ghi nhận trước đó.

Yêu cầu:

1. Nêu kết quả tiền và quyền hàng của từng nhánh.
2. Phân biệt “tiếp tục phần việc còn thiếu” với “thực hiện lại toàn bộ”.
3. Nêu người/nhóm cần nhận ngoại lệ ở nhánh C và thông tin tối thiểu giúp giải quyết quyền lợi khách mà không giành lại hàng từ đơn khác.
4. Viết ba tiêu chí nghiệm thu có thể kiểm chứng mà không chỉ định công nghệ khóa hay tên bảng dữ liệu.

### Bài 4 — Thiết kế đối chiếu khi vừa thu thừa vừa hủy một dòng

Đơn độc lập `BAI-404` gồm 2 ấm giá 200.000/ấm và 1 túi giá 300.000. Giảm toàn đơn 70.000 phân bổ theo tỷ trọng tiền hàng, không xét lại sau hủy; phí giao 25.000 vẫn thu khi còn hàng được giao. Giữ chỗ ban đầu hợp lệ, kho chưa nhận. Không có phí thanh toán hoặc điều chỉnh khác.

Có hai khoản thu **thật, riêng biệt, đã xác minh** `C404-A`, `C404-B`, mỗi khoản bằng đúng số phải trả ban đầu. Chính sách dùng A đáp ứng đơn, hoàn toàn bộ B vì thu thừa. Trước giao, khách hủy 1 ấm và được chấp nhận; tiền hủy hoàn từ A. Lần hoàn B vẫn đang chờ, còn lần hoàn do hủy từ A sau đó được xác nhận hoàn thành. Cuối cùng, hai thông báo mới về A, một tin lặp về B và hai bản tin về cùng lần hoàn A tới đồng thời. Phần hàng chưa hủy vẫn còn giữ chỗ và chưa giao.

Nộp: (1) bảng giá thực trả từng dòng/đơn vị và tổng ban đầu; (2) nhật ký `C`, `F`, `N`, `V` sau hai khoản thu, sau chấp nhận hủy, sau hoàn A và sau các tin đồng thời; (3) danh sách nguồn/giá trị của từng nghĩa vụ hoàn; (4) bốn tiêu chí Cho trước–Khi–Thì về nhận diện thu thật, hoàn đang chờ, hủy một đơn vị và tác động khi tin đồng thời. Nêu số lượng tối đa được xét giao theo chính sách, không suy rằng có hai khoản thu thì có hai đơn.

## 12. Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Mở đáp án Bài 1: phân loại và tổng thu</summary>

### 12.1. Bài 1

| Dòng | Phân loại | C sau dòng | Giải thích |
|---|---|---:|---|
| 1 | Khoản thu mới C11 | 480.000 | Ghi một nghiệp vụ thu được xác minh |
| 2 | Lặp cùng tin | 480.000 | Không có thêm khoản thu |
| 3 | Tin mới về cùng khoản thu | 480.000 | Mã tin khác không tạo ý nghĩa kinh tế mới |
| 4 | Khoản thu mới C12 | 960.000 | Là khoản thu thật thứ hai, không phải bản sao của C11 |
| 5 | Mâu thuẫn | 960.000 | Không tự tăng thêm 48.000 hoặc đổi C12 từ 480.000 thành 48.000 |

Trước hoàn, `V=480.000`, `N=480.000` theo chính sách chấp nhận hoàn khoản thứ hai. Đơn không tăng hàng vì nghĩa vụ mua vẫn chỉ là đơn `BAI-101` đã chốt; tiền thu thừa tạo việc phải giải quyết tài chính, không tạo thêm đơn vị sản phẩm.

Cần truy được liên kết E12 → C11 → kết quả ghi thu lần đầu để giải thích dòng 3; với dòng 5 cần bằng chứng C12 ban đầu, dữ liệu E14 mâu thuẫn, phạm vi tài khoản M1, liên kết đơn và người/nhóm đang kiểm tra. Không đánh dấu ngoại lệ đã giải quyết chỉ vì hệ thống không cộng tiền.

</details>

<details>
<summary>Mở đáp án Bài 2: giá từng đơn vị và quyền còn lại</summary>

### 12.2. Bài 2

Tổng tiền hàng trước giảm là 1.000.000. Nhóm áo 500.000 được phân bổ giảm 50.000, tức mỗi áo giảm 25.000 và thực trả 225.000. Túi giảm 50.000, thực trả 450.000. Tổng thu ban đầu `450.000 + 450.000 + 20.000 = 920.000`.

Một áo hủy được hoàn 225.000. Sau hoàn, `C=920.000`, `F=225.000`, `N=0`, `V=695.000`. Trong đó phần còn lại là 1 áo 225.000 + 1 túi 450.000 + phí 20.000. Ba thông báo lặp không làm đổi bất kỳ số nào trong bốn đại lượng này.

Phần được xét giao là 1 áo và 1 túi, còn phải kiểm tra điều kiện hàng hiện hành. Không phục hồi chiếc áo đã hủy, không tạo lại nghĩa vụ hoàn 225.000, không trừ tồn lần nữa và không dùng lại mã giảm. Ảnh chụp đơn cũ trong thông báo không thay thế lịch sử quyết định hủy đã chấp nhận.

Hai tiêu chí mẫu:

- Cho trước C202 đã thu 920.000 và hoàn xong 225.000; khi nhận ba tin thành công cùng khoản thu, dù mã tin đổi; thì tiền thu vẫn 920.000, tiền hoàn vẫn 225.000 và tiền ròng 695.000.
- Cho trước một áo đã hủy và phần còn lại chưa giao; khi tiếp nhận tin C202 mô tả ảnh chụp cũ; thì quyền giao tối đa vẫn là 1 áo, 1 túi, không có quyền cho áo đã hủy và không tạo thêm giữ chỗ.

</details>

<details>
<summary>Mở đáp án Bài 3: tiếp tục việc thiếu và quyền sản phẩm cuối</summary>

### 12.3. Bài 3

**Nhánh A:** `C=1.200.000` trước và sau lần nhận lại. Cần hoàn tất xác nhận phần đơn còn hợp lệ dưới cùng nghiệp vụ, kiểm tra lại quyền giữ chỗ và không tạo thêm giữ chỗ hoặc khoản thu. Không được bỏ dở xác nhận chỉ vì khoản thu đã có.

**Nhánh B:** `C` vẫn 1.200.000, số máy đã giao vẫn 1. Không thêm lệnh giao hoặc trừ tồn vì hai tin đồng thời. Một kết quả thu được nhận nhiều lần không cấp lại quyền đã tiêu thụ.

**Nhánh C:** sau xác minh, ghi nhận một khoản thu 1.200.000 cho đơn cũ nếu chưa ghi; không gọi là bản sao chỉ vì đã biết đơn. Đơn cũ không còn quyền tự giao, nên không giành máy từ đơn khác và không đổi trạng thái thành chờ giao như trường hợp bình thường. Chuyển ngoại lệ tới nhóm phụ trách thanh toán/đối soát cùng vận hành hoặc chăm sóc khách theo phân công của dự án. Cần mã đơn, khoản thu và tài khoản/kênh đã xác minh, tiền tệ, số tiền, bằng chứng hết hạn và giải phóng giữ chỗ, hiện trạng quyền hàng, lịch sử xử lý tài chính và người đang chịu trách nhiệm. Việc hoàn hay một phương án khác phải theo chính sách và quyết định có thẩm quyền; không tự giả định khách chấp nhận đổi hàng hoặc chờ hàng.

Ba tiêu chí mẫu:

| Nhánh | Cho trước – Khi | Thì và lý do |
|---|---|---|
| A | C303 đã ghi 1.200.000; giữ chỗ còn hợp lệ; xác nhận chưa xong; nhận lại cùng khoản thu | Hoàn tất đúng xác nhận còn thiếu, `C` vẫn 1.200.000, không thêm giữ chỗ. Khoản tiền đã có không cần được tạo lại để tiếp tục quyền hợp lệ |
| B | Máy đã bàn giao một lần; hai tin về C303 được xử lý đồng thời | Cuối cùng vẫn một khoản thu và một máy đã giao; không có lệnh giao bổ sung từ hai bản tin. Quyền đã tiêu thụ không được cấp lại |
| C | Hết hạn và hàng đã cấp hợp lệ cho đơn khác; lần đầu xác minh C303 | Ghi đúng 1.200.000 và hồ sơ ngoại lệ có người chịu trách nhiệm; không phục hồi giao tự động hoặc lấy lại hàng của đơn khác. Tiền thật phải được giải quyết nhưng không tạo quyền tồn mới |

</details>

<details>
<summary>Mở đáp án Bài 4: hai nguyên nhân hoàn, hai nguồn tiền</summary>

### 12.4. Bài 4

Tiền hàng trước giảm là 700.000. Dòng ấm được giảm `70.000 × 400.000 / 700.000 = 40.000`, còn 360.000, tức 180.000/ấm. Túi giảm 30.000, còn 270.000. Tổng phải trả ban đầu là `360.000 + 270.000 + 25.000 = 655.000` VND.

| Sau bước | C | F | N | V | Giải thích |
|---|---:|---:|---:|---:|---|
| Ghi hai khoản thu thật và chấp nhận hoàn B | 1.310.000 | 0 | 655.000 | 655.000 | A đáp ứng đơn; B là thu thừa, không phải tin trùng |
| Chấp nhận hủy 1 ấm trước giao | 1.310.000 | 0 | 835.000 | 475.000 | N gồm 655.000 thu thừa từ B và 180.000 do hủy từ A; phí vẫn 25.000 |
| Hoàn A 180.000 hoàn tất, hoàn B còn chờ | 1.310.000 | 180.000 | 655.000 | 475.000 | Chỉ nghĩa vụ hủy đã được thực hiện; chờ B không phải đã trả xong B |
| Sau các tin đồng thời đã nêu | 1.310.000 | 180.000 | 655.000 | 475.000 | Cùng khoản thu/hoàn không sinh tiền hoặc nghĩa vụ mới, dù mã tin khác |

Cần có hai hồ sơ lý do riêng: hoàn thu thừa 655.000 liên kết C404-B và hoàn ấm hủy 180.000 liên kết C404-A, đúng một đơn vị ấm. Sau hoàn A, thu ròng là 1.130.000 nhưng tiền được giữ hợp lệ chỉ `1.310.000 - 180.000 - 655.000 = 475.000`, khớp 1 ấm 180.000 + túi 270.000 + phí 25.000. Không lấy 655.000 còn phải hoàn B để mua/giao thêm hàng.

Tối đa 1 ấm và 1 túi được xét giao nếu các điều kiện hiện hành khác vẫn đạt; ấm đã hủy bị thu hồi quyền giao và giải phóng đúng một giữ chỗ. Không cần gọi khoản A là “chưa thanh toán” chỉ vì hoàn một phần đã hoàn tất.

Bốn tiêu chí mẫu:

1. Cho trước A và B là hai khoản thật khác danh tính nhưng cùng đơn; khi xác minh cả hai thì `C=1.310.000`, một đơn 655.000 và một nghĩa vụ thu thừa 655.000, vì mã đơn không phải khóa gộp khoản thu.
2. Cho trước hoàn B còn chờ; khi tin thu B được gửi lại thì `N` không giảm, không tạo lần hoàn B độc lập mới, vì tin thu không chứng minh kết quả hoàn.
3. Cho trước kho chưa nhận và chấp nhận hủy một ấm; khi chốt hủy thì hoàn đúng 180.000 từ A, `V=475.000`, giữ tối đa 1 ấm và 1 túi; không tính lại giá hoặc cộng lại phần ưu đãi.
4. Cho trước hoàn A đã xong 180.000; khi các tin thu/hoàn đã nêu đến đồng thời thì các tổng giữ như dòng cuối bảng, không nhân hoàn 180.000 và không giao thêm ấm; phải kiểm cả tiền lẫn tác động theo số lượng.

</details>

## 13. Phạm vi quan sát, vận hành và thông tin cho khách

### 13.1. Người vận hành cần nhìn thấy gì?

Một màn hình chỉ có nhãn “đã thanh toán” không đủ giải quyết tình huống trùng. Với quyền truy cập phù hợp, người vận hành cần phân biệt:

- Số khoản thu thật và số lần nhận thông báo về mỗi khoản.
- Số tiền, tiền tệ, đơn, loại nghiệp vụ và phạm vi kênh/tài khoản tương ứng.
- Khoản nào đã phân bổ cho nghĩa vụ của đơn, khoản nào thu thừa hoặc chưa rõ liên kết.
- Quyền hủy/giao của từng dòng, từng số lượng và các quyết định đã có hiệu lực.
- Tiền đã hoàn, nghĩa vụ chưa hoàn, lần hoàn đang chờ hoặc chưa rõ kết quả.
- Tác động nào đã hoàn tất, tác động nào còn thiếu, và ngoại lệ đang thuộc người/nhóm nào.

Lưu vết vừa đủ cho giải thích và đối chiếu; không sao chép toàn bộ thông tin thẻ, bí mật xác thực hoặc dữ liệu nhạy cảm vào ghi chú hỗ trợ. Người xem cần đúng quyền theo công việc, không vì xử lý trùng mà mở rộng quyền truy cập không cần thiết.

### 13.2. Cách trả lời khách không làm tăng nhầm lẫn

Nếu chỉ có một khoản thu thật đã xác minh, thông tin cho khách nên nói rõ đơn đã ghi nhận một khoản thanh toán, việc nhận lại thông tin không phải lần thu mới; hướng dẫn tra cứu nếu khách thấy hai khoản trừ riêng biệt. Không khẳng định “ngân hàng chỉ trừ một lần” khi cửa hàng chưa có căn cứ về toàn bộ các khoản khách đang hỏi.

Nếu đã xác minh hai khoản thu riêng, cần thừa nhận đúng sự thật và nêu tình trạng xử lý khoản thừa. Không trả lời khách rằng “tin trùng thôi” để đóng yêu cầu. Nếu việc hoàn mới được chấp nhận hoặc đang thực hiện, không báo là khách đã nhận lại tiền.

Nếu kết quả còn mâu thuẫn, nói rõ khoản nào đã được xác minh và phần nào đang kiểm tra; không hứa mốc hoàn hoặc kết luận thu trùng khi chưa có cơ sở. Nội dung hiển thị phải nhất quán với hồ sơ nghiệp vụ, không chỉ với lần báo tin mới nhất.

### 13.3. Thước đo để phát hiện vấn đề

BA có thể đề xuất quan sát tỷ lệ tin chuyển lại, số khoản thu thật không ghép được đơn, số mâu thuẫn danh tính, số tác động còn dang dở và tuổi của hồ sơ ngoại lệ. Cần phân biệt chỉ số về **tin** với chỉ số về **tiền**: tỷ lệ tin lặp cao không đồng nghĩa khách bị thu trùng nhiều.

Mục tiêu không nhất thiết là số lần nhận lặp bằng 0. Mục tiêu là không nhân đôi tiền hoặc quyền, không bỏ sót khoản thu thật, và không để quyền lợi khách bị treo mà không có người xử lý.

## 14. Câu hỏi tự kiểm tra

1. Vì sao lưu mã thông báo đã nhận vẫn chưa đủ bảo vệ tổng tiền khi phía gửi tạo một mã tin mới?
2. Một khoản thu xuất hiện lần đầu sau khi đơn đóng khác gì thông báo lặp về khoản thu đã ghi trước đó?
3. Vì sao cùng mã khoản thu nhưng số tiền khác không được âm thầm bỏ qua như một bản sao?
4. Sau khi đã ghi tiền nhưng chưa xác nhận xong, tại sao “gặp trùng thì kết thúc ngay” có thể làm sai quyền lợi khách?
5. Khi tin thu cũ tới sau hoàn một phần, những đại lượng nào phải giữ nguyên và vì sao không dùng ảnh chụp đơn cũ để mở lại giao?
6. Phản hồi đã nhận thông báo cho bên gửi có chứng minh đơn đủ tiền hoặc mọi tác động phía sau đã hoàn tất không?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. Mã thông báo chỉ nhận diện một lần báo tin. Cần liên kết tới danh tính khoản thu trong đúng tài khoản/kênh và loại nghiệp vụ; hai mã tin có thể cùng mô tả một khoản, nên đếm mã tin sẽ tăng tiền giả.
2. Trường hợp đầu là một sự thật tiền mới đối với hồ sơ cửa hàng: phải ghi sau xác minh và xử lý ngoại lệ quyền lợi, không tự phục hồi hàng. Trường hợp sau không làm tăng tổng thu vì cùng khoản đã có; cả hai đều không tự cấp quyền giao cho đơn đóng.
3. Sự khác biệt tiền, tiền tệ hoặc liên kết là mâu thuẫn cần giải quyết, không phải bằng chứng tương đương. Giữ số có căn cứ, lưu dữ liệu trái nhau và phân công kiểm tra; cũng không tự coi chênh lệch là khoản thu mới.
4. Vì tính duy nhất của ghi thu không đồng nghĩa mọi phần việc đã xong. Bỏ ngay có thể để đơn đủ điều kiện bị treo; phải tiếp tục đúng phần còn thiếu dưới cùng danh tính, kiểm lại quyền hiện hành và không cộng tiền hay cấp lại quyền đã có.
5. Bản tin tương đương không đổi `C`, `F`, `N`, `V`; các quyết định hủy, hoàn và giao đã có vẫn hiệu lực. Ảnh chụp lúc thu không thể xóa quyền hủy hoặc biến số lượng đã hủy thành phần còn được giao.
6. Không. Phản hồi nói về nhận/chấp nhận bản tin theo hợp đồng kênh, không thay quyết định tài chính hoặc điều kiện hàng. Phải quan sát riêng khoản thu, phần được phân bổ và từng tác động để biết việc nào còn thiếu.

</details>

## 15. Checklist nghiệm thu

- [ ] Phân biệt được số lần báo tin, số khoản thu thật và số lần thực hiện từng quyền trong báo cáo hoặc hồ sơ kiểm thử.
- [ ] Chốt danh tính khoản thu cùng phạm vi nguồn, tài khoản/kênh và loại thao tác; không gộp chỉ theo mã đơn hoặc số tiền.
- [ ] Thử cả cùng mã tin gửi lại và mã tin khác về cùng khoản thu; tổng tiền và tác động đã có không tăng.
- [ ] Thử hai khoản thu thật cùng đơn; ghi đủ tiền thật, có xử lý thu thừa và không tạo thêm hàng.
- [ ] Thử cùng danh tính nhưng khác tiền, tiền tệ hoặc liên kết; giữ bằng chứng và hồ sơ kiểm tra thay vì ghi đè im lặng.
- [ ] Thử hai bản tin cùng xử lý khi chưa có kết quả chốt; cuối cùng chỉ một khoản thu và mỗi tác động đúng một lần trong phạm vi cho phép.
- [ ] Thử gián đoạn sau ghi tiền và sau cấp quyền; tiếp tục đúng phần thiếu, không bỏ dở hoặc phát lại quyền đã tiêu thụ.
- [ ] Đối chiếu giá thực trả từng đơn vị và nghĩa vụ hoàn sau hủy một phần; tin thu lặp không xóa hoàn hoặc khôi phục số lượng hủy.
- [ ] Thử đơn đóng và sản phẩm cuối đã thuộc đơn khác; ghi nhận tiền thật nếu mới nhưng không tự mở lại quyền hàng.
- [ ] Kiểm tra hoàn đang chờ/chưa rõ vẫn được giữ trong nghĩa vụ; chỉ kết quả hoàn hoàn tất đúng nghiệp vụ mới tăng tổng đã hoàn.
- [ ] Giữ cùng kết quả nghiệp vụ trên màn hình và nội dung cho khách; không báo vừa thu/đã hoàn chỉ vì bản tin được chuyển lại.
- [ ] Có người chịu trách nhiệm cho ngoại lệ và truy vết đủ bằng chứng, không sao chép bí mật xác thực hoặc thông tin thẻ vào ghi chú hỗ trợ.

## 16. Kết luận

Thông báo thanh toán thành công là bằng chứng cần được hiểu đúng, không phải mệnh lệnh làm lại toàn bộ quy trình đơn hàng. Xác định đúng khoản thu giúp phân biệt “nhận tin nhiều lần” với “thu tiền nhiều lần”; kiểm tra quyền hiện hành giúp tránh giao lại, bán vượt tồn hoặc phục hồi phần đã hủy.

Một đặc tả tốt phải đồng thời bảo đảm ba việc: **ghi đủ tiền thật, không ghi lặp cùng khoản thu, và chỉ thực hiện mỗi quyền đúng phạm vi đã được phép**. Khi xử lý dở dang, tiếp tục phần việc còn thiếu; khi có mâu thuẫn, giữ bằng chứng và chuyển trách nhiệm rõ ràng thay vì đoán là trùng.

## 17. Tài liệu tham khảo

Các nguồn dưới đây giúp kiểm tra cam kết của một kênh cụ thể; chính sách giá, quyền hủy/giao và nghĩa vụ của đơn vẫn phải do dự án chốt riêng.

1. [Stripe Docs — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra cứu xác minh nguồn, giao lại sự kiện, thứ tự nhận và sự kiện khác mã về cùng đối tượng; dùng để đặt câu hỏi nhận diện thay vì đếm số lần báo tin.
2. [Stripe API Reference — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cứu giới hạn và phạm vi bảo đảm khi gửi lại yêu cầu; không đánh đồng bảo vệ một yêu cầu gửi đi với việc mọi tác động nhận thông báo đã tự chống lặp.
3. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn một phần, giới hạn tổng hoàn theo khoản thu và hoàn đang chờ; dùng để phân biệt nghĩa vụ phải trả khách với kết quả hoàn đã thực hiện.
