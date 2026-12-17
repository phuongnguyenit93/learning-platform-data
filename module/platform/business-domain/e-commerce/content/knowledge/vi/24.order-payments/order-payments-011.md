# Thực hành liên kết trạng thái thanh toán với quyền hủy và quyền giao hàng

> **Trọng tâm bài học:** Liên kết bằng chứng thu tiền với quyền hủy và quyền giao của từng dòng, từng số lượng hàng, kể cả khi khách gửi lại yêu cầu hoặc chỉ hủy một phần. **Nguyên tắc cốt lõi:** Có tiền không tự tạo quyền giao; chỉ cấp quyền khi phần hàng còn hợp lệ và tiền bảo đảm đã loại riêng mọi nghĩa vụ phải trả khách.

## Mục tiêu học tập

- Phân biệt yêu cầu hủy, chấp nhận hủy, chấp thuận giữ tiền, thu tiền và hoàn tiền bằng bằng chứng nghiệp vụ của từng sự kiện.
- Xác định dòng và số lượng được tự hủy, cần kiểm tra dừng hoặc phải chuyển sang trả hàng theo mốc thực hiện.
- Tính tiền thực trả từng đơn vị, nghĩa vụ hoàn và tiền bảo đảm cho phần đơn còn thực hiện từ phân bổ ưu đãi đã chốt.
- Kiểm chứng quyền giao khi có khoản thu đến muộn, thông báo lặp, nhiều lần thanh toán hoặc hoàn tiền lỗi.
- Viết tiêu chí nghiệm thu giữ đúng số lượng, khoản thu và quyền lợi khách khi kho và khách cùng tác động lên đơn.

## 1. Bối cảnh và phạm vi bài thực hành

Một đơn đã hiện “thanh toán thành công” trên trình duyệt chưa chắc đã được thu tiền. Một lần thanh toán thất bại cũng không chứng minh đơn chưa được trả bằng lần khác. Khi khách hủy một dòng hàng, số tiền cần hoàn có thể đã được xác định nhưng ngân hàng chưa trả lại tiền. Nếu chỉ ghép một nhãn thanh toán với một nhãn đơn hàng, doanh nghiệp dễ giao hàng chưa được bảo đảm tiền, hủy nhầm hàng đã giao hoặc hoàn tiền hai lần.

Bài này luyện cách biến các tình huống đó thành quyết định nghiệp vụ kiểm chứng được. Sản phẩm đầu ra phải chỉ rõ phạm vi hàng, số tiền và bằng chứng khiến một quyền được cấp hoặc bị từ chối, thay vì chỉ đổi nhãn tổng của đơn.

Phạm vi là phân tích nghiệp vụ thương mại điện tử. Không ôn lại phương pháp BA tổng quát; không hướng dẫn kết nối cổng thanh toán hoặc thiết kế hạ tầng xử lý sự kiện. Các thời hạn, chính sách hủy và ưu đãi bên dưới là **quy ước của cửa hàng giả định trong bài**, không phải quy định pháp luật hay chính sách chung của mọi nhà bán hàng.

## 2. Hồ sơ tình huống dùng chung

### 2.1. Giỏ hàng và đơn hàng

Cửa hàng Mây bán hàng có sẵn. Khách xác nhận đơn `MAY-011`, trả trước bằng phương thức thu tiền ngay sau khi được bên thanh toán xác nhận. Mọi số tiền trong bài đều là VND, không có phí thanh toán, thuế hoặc phụ phí ngoài các khoản nêu dưới đây.

| Dòng | Sản phẩm | Số lượng đặt | Đơn giá trước ưu đãi | Thành tiền trước ưu đãi |
|---|---|---:|---:|---:|
| A | Bình giữ nhiệt | 2 | 300.000 | 600.000 |
| B | Túi vải | 1 | 200.000 | 200.000 |
| | Tổng tiền hàng | 3 | | 800.000 |

- Mã `MAY80` giảm 80.000 khi tiền hàng trước ưu đãi đạt ít nhất 700.000; không giảm phí vận chuyển.
- Phí vận chuyển trọn đơn là 30.000.
- Ưu đãi phân bổ theo tỷ trọng tiền hàng trước ưu đãi của từng dòng; trong một dòng, chia đều cho từng đơn vị. Bộ số liệu này không phát sinh phần lẻ cần làm tròn.
- Giá và phân bổ ưu đãi được chốt cùng đơn. Hủy hoặc trả một phần **không tính lại ngưỡng 700.000 và không thu hồi ưu đãi đã phân bổ cho phần giữ lại**.
- Khi xác nhận đơn, cửa hàng giữ chỗ 2 bình và 1 túi. Giữ chỗ chưa phải bàn giao cho đơn vị vận chuyển.
- Hạn giữ chỗ để chờ thanh toán là 15 phút kể từ lúc xác nhận đơn. Hết hạn phải đi qua quyết định đóng đơn, không chỉ thay nhãn trên màn hình.

Người học tự tính tiền phải trả, giá thực trả của từng dòng và từng đơn vị. Giữ các số đã chốt này trong toàn bộ bài; không quay về giá giỏ hàng hiện tại để tính hủy hoặc hoàn.

### 2.2. Chính sách hủy và giao hàng của cửa hàng Mây

| Vấn đề | Quy ước bắt buộc trong bài |
|---|---|
| Trước khi kho nhận xử lý đơn vị hàng | Khách có thể tự hủy đơn vị đó nếu thao tác hủy thắng kiểm tra xung đột với kho |
| Kho đã nhận xử lý, chưa bàn giao vận chuyển | Chỉ gửi yêu cầu dừng để kiểm tra; chưa được hứa đã hủy hoặc đã được hoàn |
| Đơn vị hàng đã bàn giao vận chuyển | Không hủy trực tiếp; hướng dẫn quy trình đổi trả phù hợp |
| Yêu cầu hủy chưa có kết luận | Chặn bàn giao các đơn vị đang tranh chấp; không mặc nhiên chặn những đơn vị khác đã đủ điều kiện |
| Hủy một phần trước giao | Hoàn đúng tiền hàng thực trả của phần hủy; không hoàn phí vận chuyển nếu vẫn còn hàng được thực hiện |
| Hủy toàn bộ trước giao | Hoàn toàn bộ tiền đã thu của đơn, gồm phí vận chuyển; nếu chỉ được chấp thuận giữ tiền thì xử lý giải tỏa, không gọi đó là hoàn tiền đã thu |
| Chưa thu tiền và đã chấp nhận hủy | Không tạo khoản hoàn bằng tiền chỉ vì khách từng bấm thanh toán; vẫn phải làm rõ các lần thanh toán còn chưa có kết luận |
| Giao đơn trả trước | Chỉ giao phần còn hiệu lực, có giữ chỗ hợp lệ, không bị yêu cầu dừng chưa giải quyết và đủ bảo đảm tiền theo mục 5 |
| Hoàn tiền phần đã hủy đang chờ xử lý | Không bắt buộc chặn phần hàng còn lại nếu nghĩa vụ hoàn đã được giữ riêng và phần còn lại vẫn đủ bảo đảm tiền |
| Hoàn tiền bị lỗi | Nghĩa vụ trả khách không mất đi; vẫn phải giữ riêng số tiền tương ứng |
| Khôi phục mã ưu đãi | Chỉ khôi phục một lần khi toàn bộ đơn đã hủy, chưa giao đơn vị nào và các khoản thu, giữ tiền, hoàn tiền liên quan đã được xử lý dứt điểm |

Trong bài, “kho nhận xử lý” là một mốc nghiệp vụ có xác nhận, khác với việc một nhân viên chỉ mở màn hình xem đơn. Khi kho và khách cùng yêu cầu quyền xử lý một đơn vị, hệ thống phải xác định được bên nào đã được chấp nhận trước dựa trên một phiên bản trạng thái nhất quán. Không quyết định bằng thời gian hiển thị trên hai máy người dùng.

### 2.3. Quy tắc áp dụng dữ kiện

- Bài 1 là các ảnh chụp trạng thái **độc lập**, không cộng tiền hay nối trạng thái giữa các hàng.
- Bài 2 là **một chuỗi liên tục** của đơn `MAY-011`.
- Mỗi ca trong Bài 3 **bắt đầu lại từ bộ dữ kiện ban đầu**, trừ khi ca đó ghi rõ một trạng thái đầu khác.
- Không có dữ kiện thực hành bên ngoài cần tra cứu. Mọi thay đổi chính sách phải được ghi là một phương án mở rộng, không dùng để thay đáp án của tình huống đã cho.

## 3. Mô hình trạng thái tối thiểu phải tách

### 3.1. Bốn lớp không thể thay thế nhau

| Lớp | Cần biết gì? | Sai lầm nếu chỉ dùng nhãn tổng |
|---|---|---|
| Đơn và dòng đơn | Số lượng còn hiệu lực, hủy được chấp nhận, đã bàn giao, đã trả | Một dòng hủy làm toàn bộ đơn bị cấm giao |
| Lần thanh toán | Chưa có kết quả, chỉ giữ tiền, đã thu, thất bại có kết luận | Một lần thất bại ghi đè khoản thu thành công của lần khác |
| Khoản hoàn | Lý do, dòng/số lượng liên quan, số tiền phải hoàn, đang xử lý, đã hoàn | Hoàn lỗi bị coi như hết nghĩa vụ với khách |
| Thực hiện hàng | Giữ chỗ, kho nhận xử lý, yêu cầu dừng, bàn giao vận chuyển | Có tiền là được giao cả hàng đã hủy |

Có thể đặt tên trạng thái khác nhau khi đặc tả, nhưng phải giữ được các khác biệt nghiệp vụ này. Một nhãn hiển thị như “đã thanh toán, hoàn một phần” là kết quả tổng hợp; không phải nguồn duy nhất để quyết định giao từng đơn vị.

### 3.2. Các kết quả thanh toán cần phân biệt

| Kết quả quan sát được | Kết luận có thể dùng | Điều chưa được kết luận |
|---|---|---|
| Khách trở về từ trang thanh toán với thông báo thành công | Khách đã hoàn thành một bước trên giao diện | Cửa hàng đã có bằng chứng thu tiền hợp lệ |
| Đang xử lý hoặc quá thời gian chờ | Chưa có kết luận cuối cùng | Giao dịch chắc chắn thất bại hoặc chắc chắn không thu tiền |
| Chấp thuận giữ tiền: `AUTHORIZED` | Có khoản tiền được giữ theo thỏa thuận của bên thanh toán | Tiền đã được thu; trong chính sách trả trước của bài chưa đủ để giao |
| Thu tiền được xác nhận: `CAPTURED` | Có khoản thu đã xác minh theo mã giao dịch và số tiền | Mọi dòng đều còn quyền giao; không còn nghĩa vụ hoàn |
| Thất bại có kết luận: `FAILED` | Lần thanh toán cụ thể không tạo khoản thu thành công | Những lần thanh toán khác cũng thất bại |
| Giải tỏa giữ tiền: `VOIDED` | Khoản giữ tiền cụ thể đã được giải tỏa | Một khoản đã thu riêng cũng đã được hoàn |
| Hoàn tiền thành công: `REFUNDED` cho một khoản hoàn | Khoản hoàn cụ thể đã thực hiện | Toàn bộ đơn đã hủy hoặc tất cả khoản hoàn khác đã xong |

Bằng chứng thanh toán phải đến từ nguồn được cửa hàng xác minh, khớp đúng đơn, lần thanh toán, giao dịch, tiền tệ và số tiền. Trang trình duyệt của khách không tự cấp quyền giao. Mã giao dịch thu tiền là khóa nhận diện một sự kiện kinh tế; cùng một khoản thu được thông báo ba lần vẫn chỉ là một khoản thu.

## 4. Quyết định quyền hủy ở đúng số lượng

### 4.1. Tách “được yêu cầu” khỏi “đã hủy”

Quyền nhìn thấy nút hủy không phải cam kết hủy thành công. Cần trả lời lần lượt:

1. Khách đang chọn dòng nào, bao nhiêu đơn vị còn hiệu lực?
2. Các đơn vị ấy đã bàn giao vận chuyển chưa?
3. Kho đã nhận xử lý chưa, có yêu cầu dừng nào đang chờ kết luận không?
4. Yêu cầu hủy có được chấp nhận trên trạng thái mới nhất không?
5. Sau khi chấp nhận, phải chặn quyền thực hiện nào và tạo quyền lợi tài chính nào?

Nên biểu diễn kết quả bằng ba nhóm:

- `CANCEL_ALLOWED`: có thể tự hủy, nhưng vẫn cần kiểm tra xung đột lúc xác nhận.
- `STOP_REVIEW_REQUIRED`: chỉ nhận yêu cầu kiểm tra dừng; hiển thị “đang kiểm tra”, không hiển thị “đã hủy”.
- `CANCEL_NOT_ALLOWED`: không hủy trực tiếp; nêu rõ đã bàn giao hoặc không còn số lượng có thể hủy.

Nếu khách yêu cầu hủy 2 bình nhưng chỉ 1 bình chưa được kho nhận xử lý, không tự hứa hủy cả 2. Theo bài này, hệ thống yêu cầu khách xác nhận phạm vi hủy được ngay hoặc gửi yêu cầu kiểm tra cho phần còn lại, thay vì âm thầm đổi yêu cầu.

### 4.2. Thanh toán không phải điều kiện duy nhất của quyền hủy

Đơn đã thu tiền vẫn có thể được hủy trước mốc thực hiện quy định; hệ quả là phát sinh nghĩa vụ hoàn. Ngược lại, đơn chưa thu tiền nhưng hàng đã bàn giao do một chính sách khác không tự nhiên trở lại trạng thái được hủy.

Sau khi chấp nhận hủy một đơn vị, phải bảo đảm đồng thời:

- Số lượng đó không còn được cấp quyền nhận xử lý hoặc bàn giao vận chuyển.
- Lệnh kho cũ mang trạng thái trước hủy không thể làm đơn vị đó sống lại.
- Giữ chỗ của số lượng hủy được giải phóng đúng một lần khi quyền thực hiện đã bị thu hồi chắc chắn.
- Xác định tiền thực trả của số lượng hủy từ phân bổ giá và ưu đãi của đơn.
- Nếu đã có khoản thu, ghi nhận nghĩa vụ hoàn tương ứng; nếu khoản thu chưa rõ, theo dõi đối soát, không bịa ra khoản hoàn thành công.
- Thông báo phân biệt rõ “đã chấp nhận hủy” và “tiền đã hoàn”.

## 5. Quyết định quyền giao: hàng hợp lệ và tiền đủ bảo đảm

### 5.1. Hai nhóm điều kiện cùng phải đúng

**Điều kiện hàng:** số lượng còn hiệu lực; chưa bị hủy; chưa bàn giao lần trước; có giữ chỗ hợp lệ; không có yêu cầu dừng chưa giải quyết trên chính số lượng đó; kho có quyền thực hiện trên phiên bản hiện hành.

**Điều kiện tiền:** với phương thức trả trước của bài, có khoản thu đã xác minh, đúng tiền tệ; phần tiền khả dụng bảo đảm được nghĩa vụ của phần đơn còn thực hiện. Chỉ `AUTHORIZED` hoặc trang chuyển hướng “thành công” không đủ.

Trong bài dùng chính sách bảo thủ: khi cho phép bắt đầu giao phần còn lại, tiền khả dụng phải bao phủ **toàn bộ nghĩa vụ của phần đơn còn thực hiện**, không chỉ giá trị gói hàng chuẩn bị giao. Nếu doanh nghiệp dùng phân bổ hạn mức theo từng đợt giao, phải đặc tả riêng cách khóa và giải phóng hạn mức; không tự áp dụng cách đó vào tình huống này.

### 5.2. Công thức kiểm tra không dùng nhầm tiền phải trả khách

Ký hiệu, tất cả là số lũy kế đã đối soát của riêng đơn đang xét:

- `T`: tổng tiền đã thu thành công từ các giao dịch **khác nhau**.
- `H`: tổng tiền đã hoàn thành công.
- `N`: nghĩa vụ hoàn đã được xác lập nhưng chưa hoàn thành, kể cả khoản hoàn lỗi hoặc chưa rõ kết quả.
- `D`: tiền phải trả cho phần đơn còn thực hiện, gồm tiền hàng sau ưu đãi của phần đó và phí vận chuyển còn được giữ theo chính sách.
- `X`: tiền thu thừa hoặc khoản phải giữ riêng khác, chưa được tính trong `N`.

```text
Tiền khả dụng cho phần còn thực hiện = T - H - N - X

Điều kiện tiền của bài:
T - H - N - X >= D
```

Mỗi nghĩa vụ chỉ nằm trong một nhóm giữ riêng, không vừa tính vào `N` vừa tính vào `X`. Khi khoản hoàn thành công, `H` tăng và phần tương ứng trong `N` giảm cùng số tiền. Không trừ hai lần bằng cách vừa giữ nguyên `N`, vừa cộng khoản đó vào `H`.

Nếu kết quả âm, dữ liệu không khớp hoặc chưa phân bổ được khoản thu, chuyển kiểm tra ngoại lệ; không làm tròn thành 0 để cấp quyền giao. Nếu chỉ thu được một phần số tiền của đơn, quyền hủy vẫn được đánh giá theo tiến độ hàng; quyền giao trả trước bị chặn theo chính sách bao phủ toàn bộ của bài cho đến khi thiếu hụt được giải quyết.

### 5.3. Vì sao hoàn lỗi không tự mở lại quyền giao?

Giả sử một đơn độc lập có tiền hàng thực trả 400.000 và phí giao 20.000. Đơn bị hủy toàn bộ trước giao sau khi cửa hàng đã thu 420.000. Khoản hoàn bị lỗi nên khách chưa nhận tiền: `T=420.000`, `H=0`, `N=420.000`, `D=0`, `X=0`.

Tiền khả dụng cho hàng còn giao là 0. Dù vẫn thấy tiền trong số dư thu, không có đơn vị hàng nào còn quyền giao. Đây là ví dụ riêng để minh họa nguyên tắc, không cộng vào dữ liệu `MAY-011`.

### 5.4. Sơ đồ đánh giá quyền giao từng số lượng

```mermaid
flowchart TD
    A["Yêu cầu bàn giao dòng và số lượng cụ thể"] --> B{"Đơn còn hiệu lực và số lượng chưa hủy, chưa giao?"}
    B -->|Không| C["Từ chối quyền giao; giữ lịch sử đã hủy hoặc đã giao"]
    B -->|Có| D{"Giữ chỗ hợp lệ và không có yêu cầu dừng chưa kết luận?"}
    D -->|Không| E["Chặn số lượng liên quan; xử lý tồn hoặc yêu cầu dừng"]
    D -->|Có| F{"Có khoản thu đã xác minh, khớp đơn và tiền tệ?"}
    F -->|Không| G["Chờ xác nhận hoặc đối soát; không lấy giao diện làm bằng chứng"]
    F -->|Có| H["Tính tiền khả dụng = T - H - N - X"]
    H --> I{"Dữ liệu nhất quán và tiền khả dụng đủ D?"}
    I -->|Không| J["Chặn giao; giải quyết thiếu tiền hoặc sai lệch"]
    I -->|Có| K["Kiểm tra lại quyền hàng trên trạng thái hiện hành"]
    K --> L{"Quyền vẫn hợp lệ tại mốc bàn giao?"}
    L -->|Không| C
    L -->|Có| M["Bàn giao đúng số lượng; tiêu thụ giữ chỗ một lần"]
```

Đây là luồng quyết định của **đơn trả trước theo chính sách bài**, không phải trình tự triển khai kỹ thuật. Các bước kiểm tra và chấp nhận phải dựa trên trạng thái nhất quán; nếu quyền hủy thắng trước mốc bàn giao thì nhánh kiểm tra cuối phải từ chối phần đã hủy dù trước đó đã đủ tiền.

## 6. Phân bổ tiền và ưu đãi trước khi quyết định hoàn

Với đơn `MAY-011`, hãy lập bảng phân bổ theo công thức:

```text
Ưu đãi của dòng = 80.000 × tiền hàng trước ưu đãi của dòng / 800.000
Tiền hàng thực trả của dòng = tiền trước ưu đãi - ưu đãi của dòng
Tiền thực trả mỗi đơn vị = tiền hàng thực trả của dòng / số lượng đặt
```

Số tiền được hoàn cho một bình bị hủy không phải giá niêm yết 300.000. Phải dùng phần thực trả của chính đơn vị đó. Phí vận chuyển không được chia rồi hoàn tùy ý: đây là khoản cấp đơn có chính sách riêng đã nêu.

Cần giữ được dấu vết liên kết:

| Từ | Đến | Mục đích |
|---|---|---|
| Yêu cầu hủy | Dòng và số lượng được chấp nhận hủy | Không hoàn theo số lượng chỉ mới yêu cầu |
| Dòng, đơn vị | Giá và ưu đãi đã chốt | Không tính lại ưu đãi theo giỏ hàng mới |
| Nghĩa vụ hoàn | Các khoản hoàn xử lý nghĩa vụ đó | Không tạo thêm quyền hoàn khi chỉ thử lại một khoản lỗi |
| Khoản hoàn | Giao dịch thu nguồn | Không hoàn vượt khoản thu nguồn có thể hoàn |
| Yêu cầu giao | Số lượng còn hiệu lực và phiên bản trạng thái | Không giao từ dữ liệu trước hủy |

Số tiền hoàn lũy kế không được vượt tiền đã thu tương ứng. Số lượng hủy hoặc trả đã được chấp nhận không được vượt số lượng còn có thể xử lý. Tiền còn phải thu không phải là “khoản hoàn âm”; cần biểu diễn riêng nếu có thay đổi hợp lệ làm tăng nghĩa vụ thanh toán.

## 7. Ví dụ hoàn chỉnh: hủy một phần nhưng vẫn giao đúng phần còn lại

### 7.1. Bối cảnh và đầu vào độc lập

Đơn mẫu `MAU-011` dùng cùng chính sách trả trước, hủy và giữ nguyên ưu đãi như cửa hàng Mây nhưng **không cộng vào dữ liệu bài tập `MAY-011`**. Dòng C có 2 cốc, giá 250.000/cốc; dòng D có 1 khăn, giá 100.000. Mã giảm 60.000 áp dụng khi tiền hàng trước ưu đãi đạt 600.000, phân bổ theo tỷ trọng tiền hàng. Phí vận chuyển 20.000 chỉ hoàn nếu hủy toàn bộ trước giao. Đơn đã giữ chỗ đủ; kho chưa nhận xử lý.

| Thành phần | Trước ưu đãi | Phân bổ giảm | Thực trả |
|---|---:|---:|---:|
| C: 2 cốc | 500.000 | 50.000 | 450.000, tức 225.000/cốc |
| D: 1 khăn | 100.000 | 10.000 | 90.000 |
| Phí vận chuyển | 20.000 | 0 | 20.000 |
| Tổng | 620.000 | 60.000 | **560.000** |

### 7.2. Đầu ra mẫu: nhật ký quyết định và kết quả cuối

Trong bảng, số tiền là VND; `X=0` suốt chuỗi. Kho chỉ nhận xử lý phần còn lại sau khi hủy đã được chấp nhận và cập nhật đủ nghĩa vụ hoàn.

| Bước và bằng chứng | T | H | N | D | Tiền khả dụng | Quyết định và kết quả quan sát |
|---|---:|---:|---:|---:|---:|---|
| M1: tạo đơn, chưa xác minh khoản thu | 0 | 0 | 0 | 560.000 | 0 | Chưa giao; giữ chỗ C2, D1 trong hạn |
| M2: mã thu CM1 được xác minh 560.000 | 560.000 | 0 | 0 | 560.000 | 560.000 | Đủ điều kiện tiền, chưa tiêu thụ quyền giao |
| M3: hủy 1 cốc được chấp nhận trước kho | 560.000 | 0 | 225.000 | 335.000 | 335.000 | C hủy 1, còn 1; D còn 1; thu hồi quyền kho của cốc hủy và giải phóng 1 giữ chỗ đúng một lần |
| M4: khoản hoàn RM1 thất bại có kết luận | 560.000 | 0 | 225.000 | 335.000 | 335.000 | Giữ nguyên quyền nhận 225.000 của khách; thông báo chưa hoàn thành |
| M5: kho kiểm tra trạng thái mới và bàn giao C1, D1 | 560.000 | 0 | 225.000 | 335.000 | 335.000 | Được giao phần còn lại vì hàng hợp lệ và đủ tiền; không giao cốc đã hủy; tiêu thụ giữ chỗ còn lại |
| M6: thử lại cùng nghĩa vụ bằng RM2, xác nhận hoàn thành | 560.000 | 225.000 | 0 | 335.000 | 335.000 | Hoàn xong 225.000; không sinh quyền giao mới, không phục hồi ưu đãi |
| M7: CM1 và RM2 được thông báo lại, khách gửi lại yêu cầu hủy M3 | 560.000 | 225.000 | 0 | 335.000 | 335.000 | Không tăng khoản thu, khoản hoàn hoặc số cốc hủy; trả kết quả đã có |

Kết quả cuối: C hủy 1 và đã giao 1, D đã giao 1; đã thu 560.000, hoàn 225.000, giữ lại hợp lệ 335.000. Phí vận chuyển vẫn 20.000; không xét lại ngưỡng 600.000 của mã giảm. `D` giữ giá trị phần đơn được thực hiện kể cả sau bàn giao, không phải số dư còn phải thu.

Bộ tiêu chí bàn giao mẫu cho nhóm kiểm thử:

| Mã | Cho trước – Khi | Thì và bằng chứng cần kiểm tra |
|---|---|---|
| MC1 | Đã thu CM1 560.000, kho chưa nhận; hủy 1 cốc được chấp nhận | C hủy đúng 1; quyền kho bị thu hồi cho cốc đó; `N=225.000`, `D=335.000`; phí vận chuyển không đổi |
| MC2 | MC1 đã chốt, RM1 thất bại, hàng còn lại hợp lệ; kho xin bàn giao | Chỉ C1 và D1 được giao; 225.000 phải hoàn vẫn bị giữ riêng; bằng chứng tiền khả dụng 335.000 đủ `D` |
| MC3 | RM2 hoàn thành 225.000; thông báo RM2 và CM1 đến lặp | `T=560.000`, `H=225.000`, `N=0`; không hoàn thêm và không giao lại đơn vị đã bàn giao |

### 7.3. Ba quyết định thiết kế và nhánh ngoại lệ

1. **Khóa giá và phân bổ theo đơn vị:** dùng 225.000/cốc, không dùng 250.000 hoặc tính lại ngưỡng giảm. Nhờ đó số tiền giữ lại và quyền hoàn cộng lại đúng 560.000 theo chính sách đã cam kết.
2. **Tách nghĩa vụ khỏi lần thực hiện hoàn:** RM1 thất bại không xóa `N`; RM2 chỉ thực hiện lại cùng nghĩa vụ. Vì vậy lỗi thanh toán không tước quyền khách và cũng không tạo hai quyền hoàn.
3. **Cấp quyền theo phần hàng và tiền đã giữ riêng:** M5 không phải chờ RM2 vì 335.000 đủ bảo đảm phần hợp lệ. Cốc hủy vẫn không được giao dù tổng tiền đang nằm tại cửa hàng là 560.000.

Nhánh biên thay cho M6: nếu RM1 chỉ quá thời gian chờ, **chưa có kết luận thất bại**, không tạo RM2 như một khoản hoàn mới không liên kết. Giữ `N=225.000`, tra cứu kết quả RM1 bằng cùng danh tính và chỉ thử lại khi đã chứng minh không gây hoàn hai lần. Nếu kho dùng lệnh C2 cũ tại M5, phải từ chối phạm vi cũ và yêu cầu quyết định trên C1, D1; không “bỏ qua” rồi vẫn bàn giao đủ C2.

## 8. Sản phẩm người học cần nộp

Nộp một bộ đặc tả ngắn nhưng đủ để nhóm sản phẩm, kho và kiểm thử dùng chung:

1. Bảng tiền gốc của `MAY-011`, gồm phân bổ ưu đãi từng dòng và giá thực trả từng đơn vị.
2. Bảng quyết định quyền hủy và quyền giao của Bài 1; mỗi kết quả có một lý do và bằng chứng cần có.
3. Nhật ký sau từng sự kiện của Bài 2: số lượng theo trạng thái; `T`, `H`, `N`, `D`, `X`; quyền giao; thông báo khách được thấy.
4. Cách xử lý năm ca độc lập của Bài 3, nêu rõ không được làm gì.
5. Bảng quyền theo từng dòng và bộ tiêu chí từ dữ liệu riêng của Bài 4.
6. Ít nhất 12 tiêu chí nghiệm thu bao phủ đường đi bình thường, thông báo lặp, kết quả đến muộn, xung đột kho và hoàn tiền một phần.

Không cần đề xuất cấu trúc cơ sở dữ liệu hoặc mã xử lý. Có thể dùng bảng hoặc sơ đồ; nhưng mỗi quyết định phải chỉ ra dữ kiện nào cho phép quyết định, không viết “xử lý phù hợp” hoặc “cập nhật trạng thái tương ứng”.

## 9. Bài thực hành

Bốn bài dưới đây tăng dần từ nhận diện quyết định, theo dõi chuỗi, xử lý ngoại lệ đến tổng hợp đặc tả. Bài 1–3 dùng bộ dữ kiện `MAY-011` theo phạm vi đã nêu; Bài 4 dùng dữ kiện riêng. Mỗi bài nộp đầu ra riêng, không lấy kết quả bài trước làm trạng thái đầu nếu đề không yêu cầu.

### 9.1. Bài 1: Ma trận quyết định từ ảnh chụp trạng thái

Với từng hàng độc lập, trả lời: khách được tự hủy, chỉ được yêu cầu kiểm tra hay không được hủy? Được giao đơn vị đang xét không? Sự kiện tiếp theo nào mới có thể đổi quyết định?

Trừ chỗ ghi khác, giữ chỗ còn hợp lệ, số lượng đang xét còn hiệu lực và không có giao dịch khác ngoài dữ kiện của hàng.

| Mã | Tình trạng tiền | Tình trạng hàng hoặc yêu cầu |
|---|---|---|
| Q1 | Chỉ trình duyệt báo thành công; chưa xác minh có khoản thu | Kho chưa nhận xử lý |
| Q2 | Đã xác minh thu đủ số tiền đơn | Kho chưa nhận xử lý, chưa yêu cầu hủy |
| Q3 | Chỉ `AUTHORIZED` đủ số tiền đơn | Kho chưa nhận xử lý |
| Q4 | Một lần thanh toán thất bại; một lần khác đã thu đủ | Kho chưa nhận xử lý |
| Q5 | Đã thu đủ; nghĩa vụ hoàn một bình đã được giữ riêng đầy đủ | Một bình đã hủy; xét bình còn lại và túi, không có yêu cầu dừng |
| Q6 | Đã thu đủ; khoản hoàn của bình đã hủy bị lỗi, nghĩa vụ vẫn được giữ riêng | Xét chính bình đã hủy |
| Q7 | Đã thu đủ | Kho đã nhận xử lý đơn vị đang xét; khách vừa yêu cầu dừng |
| Q8 | Đã thu đủ | Đơn vị đang xét đã bàn giao vận chuyển |
| Q9 | Thanh toán quá thời gian chờ, kết quả còn chưa rõ | Đã chấp nhận hủy toàn bộ và thu hồi quyền giao |
| Q10 | Khoản thu đủ vừa được xác nhận sau khi toàn bộ đơn đã hủy | Tồn giữ chỗ đã được giải phóng, chưa giao gì |
| Q11 | Đã thu thiếu 30.000 so với nghĩa vụ của phần còn thực hiện | Kho chưa nhận xử lý |
| Q12 | Một khoản hoàn đang xử lý nhưng không biết thuộc dòng nào, chưa xác định được `N` và `D` đáng tin cậy | Có hàng dự kiến giao; chưa có bằng chứng đối soát hoàn chỉnh |

Đừng dùng cùng một câu “chưa thanh toán thì không hủy” cho Q1, Q3 và Q11. Quyền hủy giải quyết quyền thực hiện hàng; thanh toán quyết định hệ quả thu, giải tỏa hoặc hoàn tiền.

### 9.2. Bài 2: Theo dõi một chuỗi sự kiện liên tục

#### 9.2.1. Trạng thái đầu và yêu cầu ghi chép

Đơn `MAY-011` vừa xác nhận, chưa thu tiền, đã giữ chỗ đủ. Chưa có đơn vị nào được kho nhận xử lý. Mọi cập nhật trong bảng đều xảy ra trước hạn giữ chỗ trừ khi ghi khác.

Sau mỗi sự kiện, lập một hàng nhật ký có các cột:

```text
Sự kiện | A còn hiệu lực / đã hủy / đã bàn giao | B tương tự
T | H | N | D | X | Quyền giao phần còn lại | Điều khách được thông báo
```

Số lượng “đã bàn giao” là một phần của số lượng còn hiệu lực, không cộng thêm lần nữa vào tổng số lượng đặt. Có thể dùng các cột tách “còn chờ giao” và “đã bàn giao” nếu muốn tránh nhầm.

#### 9.2.2. Chuỗi sự kiện

| Sự kiện | Dữ kiện mới |
|---|---|
| E1 | Xác nhận giá, ưu đãi, phí vận chuyển; tạo lần thanh toán P1 |
| E2 | Khách quay lại với màn hình “thành công”; P1 ở phía cửa hàng vẫn chưa có kết luận |
| E3 | Nguồn thanh toán đã xác minh P1 thu đủ tiền đơn, mã giao dịch thu `C1` |
| E4 | Khách yêu cầu hủy 1 bình. Quyết định hủy được chấp nhận trước khi kho nhận xử lý đơn vị đó; hệ thống chốt lại số lượng, nghĩa vụ hoàn và tiền còn lại trước khi cấp quyền kho mới |
| E5 | Cùng yêu cầu hủy E4 được gửi lại với cùng mã yêu cầu; thông báo thu `C1` cũng được gửi lại hai lần |
| E6 | Cửa hàng gửi khoản hoàn R1 cho 1 bình đã hủy; kết quả đầu là “đang xử lý” |
| E7 | R1 được xác nhận thất bại dứt điểm, chưa có khoản hoàn nào thành công; khách vẫn được quyền nhận đúng khoản tiền của bình đã hủy |
| E8 | Sau khi xác minh R1 không thành công, cửa hàng thử lại cùng nghĩa vụ bằng khoản hoàn R2; R2 được xác nhận thành công đúng số tiền phải hoàn |
| E9 | Kho dùng trạng thái hiện hành để nhận xử lý và bàn giao 1 bình còn lại cùng 1 túi; giữ chỗ được tiêu thụ khi bàn giao |
| E10 | Khách bấm hủy túi sau khi túi đã bàn giao; chưa có yêu cầu trả hàng được chấp nhận |
| E11 | Thông báo thành công của R2 đến lặp; một lệnh kho cũ vẫn yêu cầu giao cả 2 bình của trạng thái trước E4 |

#### 9.2.3. Các câu hỏi bắt buộc

- Sau E4, nghĩa vụ thanh toán của phần còn thực hiện là bao nhiêu? Phí vận chuyển có thay đổi không?
- Sau E6 và E7, tiền chưa hoàn còn nằm ở cửa hàng có được dùng để bảo đảm thêm hàng khác của đơn không?
- E8 làm thay đổi tổng nghĩa vụ hay chỉ hoàn thành nghĩa vụ đã có? Tiền khả dụng trước và sau E8 có khác nhau không?
- Tại E9, chờ hoàn tiền xong có phải điều kiện bắt buộc theo chính sách của bài không? Điều kiện nào mới thật sự bắt buộc?
- Tại E11, phải bỏ qua điều gì và từ chối điều gì? Vì sao hai hành vi này khác nhau?
- Mã `MAY80` có được khôi phục trong chuỗi này không?

### 9.3. Bài 3: Các ca ngoại lệ độc lập

#### Ca K1: Đã giữ tiền, hủy toàn bộ, sau đó thu tiền đến muộn

Bắt đầu lại từ đơn gốc. P1 chỉ có `AUTHORIZED` đủ số tiền đơn. Khách hủy toàn bộ trước khi kho nhận xử lý và được chấp nhận. Cửa hàng đã gửi yêu cầu giải tỏa nhưng chưa được xác nhận. Sau đó nguồn thanh toán thông báo hợp lệ rằng tiền thực tế đã được thu theo `C1`.

Hãy xác định:

1. Ngay khi chấp nhận hủy có được ghi “đã hoàn tiền” không?
2. Khi yêu cầu giải tỏa chưa có kết luận, đơn có được báo hết nghĩa vụ tài chính không?
3. Khi `C1` đến muộn, có phục hồi quyền giao và tự giữ lại hàng cho đơn không?
4. Phải hoàn những thành phần nào của giá đơn? Khi nào được khôi phục mã ưu đãi theo chính sách đã cho?

#### Ca K2: Hết hạn giữ chỗ và khoản thu đang trên đường xác nhận

Bắt đầu lại từ đơn gốc. Đến hạn 15 phút, P1 vẫn chưa rõ kết quả. Quyết định đóng đơn vì hết hạn thắng kiểm tra xung đột với việc chuyển đơn sang đủ điều kiện thực hiện. Quyền giao đã bị thu hồi và giữ chỗ đã giải phóng. Sau đó có bằng chứng thu đủ tiền đơn được xác minh.

Khách muốn nhận hàng ngay; hiện không còn đủ bình để giữ chỗ lại. Hãy nêu kết quả mặc định và cách trả lời khách, không tự bán vượt tồn. Nếu cửa hàng muốn cho khách mua lại khi có tồn, đó là yêu cầu nào mới chứ không phải sửa ngược sự thật gì?

#### Ca K3: Hai lần thanh toán đều thu thành công

Bắt đầu lại từ đơn gốc. Khách gửi lại thao tác đặt hàng với cùng mã yêu cầu; hệ thống vẫn chỉ có một đơn `MAY-011` và một bộ giữ chỗ. Tuy nhiên, P1 và P2 bị tạo riêng rồi đều thu thành công, mỗi lần đúng toàn bộ số tiền đơn; hai mã thu `C1` và `C2` khác nhau.

Hãy phân biệt trường hợp này với một mã `C1` được thông báo hai lần. Tính `T`, `D` và số tiền cần giữ riêng vì thu thừa trước khi hoàn. Khách có được nhận gấp đôi số lượng, dùng phần tiền thừa để vượt quyền hủy hoặc bị yêu cầu tự đòi ngân hàng mà cửa hàng không theo dõi nghĩa vụ không?

#### Ca K4: Trả một phần sau giao

Bắt đầu lại từ đơn gốc đã thu đủ và đã bàn giao toàn bộ 2 bình, 1 túi; chưa có hủy hoặc hoàn trước đó. Khách muốn trả túi. Theo chính sách riêng của ca này, cửa hàng đã chấp nhận trả đúng 1 túi, không hoàn phí vận chuyển và giữ nguyên phân bổ ưu đãi. Điều kiện kiểm tra nhận lại hàng đã hoàn tất.

Tính quyền hoàn và số tiền phải hoàn cho túi. Đơn này có phải “hủy một túi trước giao” không? Nếu hoàn thành công, có được mở lại quyền giao túi hoặc khôi phục mã ưu đãi không? Không xây dựng thêm quy trình kiểm tra hàng trả ngoài các dữ kiện đã cho.

#### Ca K5: Hai người tranh sản phẩm cuối và yêu cầu gửi lại

Ca này là kiểm tra tồn kho riêng, không cộng số lượng hoặc tiền với đơn `MAY-011`. Chỉ còn **1 bình có thể giữ chỗ**. Khách X và Y cùng đặt 1 bình. Yêu cầu của X được chấp nhận giữ chỗ trước. X gửi lại cùng yêu cầu đặt hàng hai lần. Y chưa có giữ chỗ hợp lệ nhưng trình duyệt báo thanh toán thành công; sau kiểm tra có một khoản thu thật của Y.

Hãy xác định số đơn nghiệp vụ và số lượng giữ chỗ do các lần gửi lại của X tạo ra; quyền giao cho X, Y; nghĩa vụ xử lý tiền của Y. Không giả định có thêm tồn hoặc tự thay sản phẩm cho khách. Nêu rõ nếu X cũng đã được xác minh thu đủ thì điều kiện tiền của X ra sao, và nếu chưa thì ra sao.

### 9.4. Bài 4: Đặc tả dừng một dòng trong đơn còn đủ tiền

Đơn độc lập `NANG-044` có dòng U: 2 hộp trà, giá 200.000/hộp; dòng V: 1 bình pha, giá 300.000. Mã giảm cố định 70.000 đã đủ ngưỡng, phân bổ theo tỷ trọng tiền hàng, không xét lại khi hủy. Phí giao 25.000 không hoàn khi vẫn giao phần còn lại. Không có khoản thu/hoàn nào khác. Đơn đã được xác minh thu đủ bằng `CN1`, giữ chỗ còn hợp lệ. Kho đã nhận xử lý cả 2 hộp trà nhưng chưa bàn giao; bình pha chưa được kho nhận.

Khách yêu cầu hủy 1 hộp trà. Yêu cầu đang chờ kiểm tra dừng và cửa hàng đã nhận diện đúng đơn vị tranh chấp; hộp trà còn lại không bị tranh chấp. Xét **hai kết quả thay thế nhau**, không nối thành một chuỗi: (a) kho xác nhận dừng thành công trước bàn giao; (b) kho xác nhận không thể dừng, sau đó bàn giao đơn vị đang xét. Ở nhánh (b), yêu cầu trả hàng sau đó chưa được chấp nhận.

Nộp: (1) phân bổ giá thực trả và số tiền thu ban đầu; (2) bảng quyền giao từng phần khi đang chờ dừng và sau từng kết luận; (3) `T`, `H`, `N`, `D`, `X` cùng thông báo cho khách; (4) bốn tiêu chí nghiệm thu bao phủ đang chờ, dừng thành công, không dừng được và cùng yêu cầu hủy được gửi lại. Áp dụng nguyên tắc chỉ chặn đúng số lượng tranh chấp; không mặc nhiên coi tất cả hộp trà đều bị dừng.

## 10. Hướng dẫn xây dựng tiêu chí nghiệm thu

Tiêu chí cần ghi rõ **trước đó đã có gì**, **sự kiện nào thực sự được xác nhận**, **quyền nào thay đổi**, **số tiền hoặc số lượng nào không được thay đổi**. Không dùng “thanh toán thành công” mà không nói đó là kết quả trình duyệt, một lần thanh toán hay khoản thu đã xác minh.

Ví dụ cấu trúc, chưa thay lời giải của các bài:

```text
Cho trước: trạng thái hàng, trạng thái khoản thu, nghĩa vụ hoàn, phạm vi dòng hàng.
Khi: nhận một sự kiện hoặc yêu cầu có danh tính xác định.
Thì: cấp hoặc từ chối quyền nào cho số lượng nào.
Và: các đại lượng tiền, tồn giữ chỗ, số đơn, số lần hoàn nào phải giữ nguyên.
Bằng chứng: nhật ký quyết định, số tiền sau cập nhật và kết quả quan sát được.
```

Bộ tiêu chí tối thiểu cần có: chuyển hướng chưa xác minh; chỉ giữ tiền; đủ tiền nhưng có hủy; gửi lại yêu cầu; thông báo thu lặp; thu thành công hai lần thật; hoàn lỗi; hoàn thành công lặp; xung đột kho với hủy; khoản thu đến sau đóng đơn; hủy sau bàn giao; trả một phần. Có thể bổ sung tiêu chí số tiền hoặc tiền tệ không khớp và dữ liệu chưa đối soát.

## 11. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao sai và cách sửa |
|---|---|
| Gộp `AUTHORIZED` với đã thu | Dẫn đến vừa giải tỏa vừa hoàn cùng một khoản chưa thu; theo dõi giữ tiền và thu tiền riêng |
| Tin trang “thành công” của khách | Chưa chứng minh cửa hàng đã thu; chờ nguồn thanh toán được xác minh |
| Đổi cả đơn thành chưa trả vì một lần thanh toán lỗi | Bỏ sót lần khác đã thu; tổng hợp từ các khoản thu thực tế, không lấy sự kiện cuối ghi đè |
| Thấy tiền còn trong cửa hàng nên cho giao | Có thể là tiền phải hoàn; trừ nghĩa vụ chưa hoàn và khoản thu thừa trước khi xét bảo đảm |
| Hoàn lỗi thì xóa khoản phải hoàn | Xóa quyền lợi khách chỉ vì lỗi thực hiện; giữ nguyên nghĩa vụ đến khi giải quyết xong |
| Tính lại ưu đãi sau hủy một bình | Trái chính sách giá đã chốt; dùng phân bổ gốc, không làm phát sinh thiếu tiền giả |
| Hoàn giá niêm yết của hàng hủy | Hoàn cả phần khách không trả; dùng tiền thực trả theo đơn vị |
| Chấp nhận hủy là coi khách đã nhận tiền | Hai sự kiện khác nhau; thông báo và lưu bằng chứng riêng |
| Hủy một phần thì chặn vĩnh viễn cả đơn | Không xét phần còn lại và số tiền đã giữ riêng; đánh giá đúng phạm vi |
| Dùng lệnh kho cũ sau khi đơn thay đổi | Có thể giao cả hàng đã hủy; kiểm tra lại quyền thực hiện tại mốc quyết định |
| Callback đến lặp làm tăng tiền hoặc số lần hoàn | Cùng giao dịch không phải nghiệp vụ mới; nhận diện trùng trước khi đổi số lũy kế |
| Khoản thu đến muộn tự mở lại đơn hết hạn | Có thể bán vượt tồn và bỏ qua quyết định hủy; chuyển ngoại lệ thu tiền sau đóng đơn |
| Mọi đơn chưa thu tiền đều cấm giao, kể cả COD | Sai khi đổi phương thức; phạm vi chính của bài là trả trước, COD cần chính sách riêng |
| Hủy, hoàn và khôi phục ưu đãi cùng một nhãn | Dễ khôi phục mã quá sớm; kiểm tra đủ điều kiện riêng cho từng quyền |

## 12. Đáp án bài thực hành

Phần dưới là lời giải tham khảo theo đúng chính sách của bài. Hãy làm các bảng trước khi mở; cách đặt tên trạng thái có thể khác nhưng số tiền, số lượng và các quyền không được mâu thuẫn.

<details>
<summary>Mở đáp án: phân bổ tiền và ma trận Bài 1</summary>

### 12.1. Bảng tiền gốc — Bài 1

| Thành phần | Trước ưu đãi | Ưu đãi phân bổ | Thực trả |
|---|---:|---:|---:|
| A: 2 bình | 600.000 | 60.000 | 540.000 |
| B: 1 túi | 200.000 | 20.000 | 180.000 |
| Tổng hàng | 800.000 | 80.000 | 720.000 |
| Phí vận chuyển | 30.000 | 0 | 30.000 |
| Tổng phải trả | | | **750.000** |

Mỗi bình có ưu đãi 30.000 và thực trả **270.000**. Túi thực trả **180.000**. Hủy 1 bình trước giao tạo quyền hoàn 270.000 khi đã thu; phần còn thực hiện gồm 1 bình 270.000, túi 180.000 và phí vận chuyển 30.000, tổng **480.000**. Không kiểm tra lại ngưỡng ưu đãi cho giỏ còn 500.000 trước ưu đãi.

### 12.2. Ma trận quyết định — Bài 1

| Mã | Quyền hủy | Quyền giao và điều kiện đổi quyết định |
|---|---|---|
| Q1 | Có thể tự hủy nếu thắng kiểm tra trạng thái | Chưa giao; chỉ mở quyền khi khoản thu đủ được xác minh và hàng vẫn hợp lệ |
| Q2 | Có thể tự hủy trước mốc kho nhận xử lý | Có thể cấp quyền nhận xử lý/giao theo chính sách; nếu hủy thắng trước thì phải thu hồi quyền trên số lượng hủy |
| Q3 | Có thể tự hủy; phát sinh việc giải tỏa giữ tiền | Chưa giao theo phương thức trả trước của bài; phải có khoản thu đủ được xác minh |
| Q4 | Có thể tự hủy theo mốc hàng | Có thể giao; không để lần thất bại xóa khoản thu của lần khác |
| Q5 | Bình đã hủy không hủy lại; phần còn lại có thể hủy nếu kho chưa nhận xử lý | Bình còn lại và túi có thể giao khi tiền khả dụng đủ 480.000; bình đã hủy không được giao |
| Q6 | Không có thêm số lượng hủy cho chính bình đã hủy | Không giao bình đó; khoản hoàn lỗi vẫn phải giữ riêng 270.000 cho khách |
| Q7 | Chỉ yêu cầu kiểm tra dừng, chưa chấp nhận hủy | Chặn bàn giao đơn vị đang tranh chấp; cần kết luận dừng thành công hoặc không thể dừng |
| Q8 | Không hủy trực tiếp | Không giao lại cùng đơn vị; nếu có nhu cầu trả thì đi theo quyết định trả hàng riêng |
| Q9 | Đã hủy, không lặp thêm nghiệp vụ hủy | Không giao; theo dõi kết quả thanh toán để giải tỏa hoặc hoàn nếu sau đó có khoản thu |
| Q10 | Đã hủy, không phục hồi vì có tiền | Không giao; ghi nhận nghĩa vụ hoàn khoản đã thu, giữ trạng thái không được thực hiện |
| Q11 | Có thể tự hủy nếu kho chưa nhận xử lý | Chưa giao theo chính sách bao phủ toàn bộ; giải quyết thiếu 30.000 hoặc chấp nhận thay đổi đơn hợp lệ rồi đánh giá lại |
| Q12 | Chỉ có thể kết luận theo mốc hàng cụ thể; không suy quyền hủy từ nhãn hoàn | Chưa cấp quyền giao khi chưa chứng minh được tiền khả dụng; cần liên kết và đối soát nghĩa vụ hoàn, phạm vi dòng |

Q5 nêu điều kiện để cấp quyền nhưng không khẳng định mọi ảnh chụp có khoản hoàn là được giao. Trước khi cấp quyền phải có số tiền và phạm vi hủy nhất quán. Với Q7, khi không dừng được và hàng đã bàn giao, chuyển hướng đổi trả; khi dừng thành công, mới chấp nhận hủy và xác lập nghĩa vụ tài chính.

</details>

<details>
<summary>Mở đáp án: nhật ký Bài 2</summary>

### 12.3. Nhật ký tiền và quyền giao — Bài 2

Đơn vị tiền của bảng này là **nghìn VND**. Ví dụ 750 nghĩa là 750.000 VND. `X=0` trong toàn bộ chuỗi Bài 2.

| Sau sự kiện | Số lượng và mốc nghiệp vụ | T | H | N | D | Tiền khả dụng | Kết quả quyền giao |
|---|---|---:|---:|---:|---:|---:|---|
| E1 | A còn chờ giao 2; B còn chờ giao 1 | 0 | 0 | 0 | 750 | 0 | Chưa được giao |
| E2 | Không đổi số lượng | 0 | 0 | 0 | 750 | 0 | Chưa được giao; kết quả trình duyệt không thay khoản thu |
| E3 | A chờ giao 2; B chờ giao 1; chưa có hủy | 750 | 0 | 0 | 750 | 750 | Đủ điều kiện tiền; quyền hàng vẫn phải kiểm tra tại mốc thực hiện |
| E4 | A hủy 1, còn chờ giao 1; B chờ giao 1 | 750 | 0 | 270 | 480 | 480 | Chỉ phần A1 và B1 còn hiệu lực được xem xét giao |
| E5 | Không tăng hủy, không tăng khoản thu | 750 | 0 | 270 | 480 | 480 | Như E4 |
| E6 | R1 đang xử lý; hàng không đổi | 750 | 0 | 270 | 480 | 480 | Không dùng 270 đang phải hoàn cho hàng khác |
| E7 | R1 thất bại dứt điểm; nghĩa vụ còn nguyên | 750 | 0 | 270 | 480 | 480 | Phần còn lại vẫn đủ bảo đảm; bình hủy vẫn cấm giao |
| E8 | R2 hoàn thành cùng nghĩa vụ của bình hủy | 750 | 270 | 0 | 480 | 480 | Phần còn lại vẫn đủ bảo đảm |
| E9 | A đã bàn giao 1, đã hủy 1; B đã bàn giao 1 | 750 | 270 | 0 | 480 | 480 | Quyền bàn giao đã được dùng cho đúng số lượng; không giao lại |
| E10 | Yêu cầu hủy túi sau bàn giao không được chấp nhận | 750 | 270 | 0 | 480 | 480 | Không cấp quyền giao mới hoặc tự hoàn túi |
| E11 | Thông báo hoàn lặp; lệnh kho cũ bị từ chối | 750 | 270 | 0 | 480 | 480 | Không phát sinh hủy, hoàn hoặc giao thêm |

Ở E9, `D` vẫn là giá trị nghĩa vụ của phần đơn được thực hiện, không giảm về 0 chỉ vì hàng đã giao. Sổ theo dõi thu tiền cần bảo toàn giá trị của phần đã giao. Nếu dùng một đại lượng khác tên “số tiền còn phải thu”, đại lượng đó bằng 0 sau khi đã được thanh toán, nhưng **không được thay nó cho `D` trong công thức của bài**.

Các bất biến sau E4:

```text
Số bình đặt 2 = số bình đã hủy 1 + số bình còn hiệu lực 1
Tiền đơn gốc 750.000 = nghĩa vụ phần còn thực hiện 480.000
                        + quyền hoàn do hủy 270.000

Sau E8:
750.000 tiền đã thu = 270.000 tiền đã hoàn + 480.000 giá trị giữ lại hợp lệ
```

Không có hoàn phí vận chuyển trong E4 vì vẫn thực hiện phần đơn còn lại. Mã `MAY80` không được khôi phục vì đơn không hủy toàn bộ và đã có hàng được giao.

### 12.4. Thông báo và bằng chứng cần giữ — Bài 2

- E2: “Đang xác nhận kết quả thanh toán”. Không ghi “đơn đã đủ điều kiện giao” chỉ vì khách trở lại từ trang thanh toán.
- E4: “Đã hủy 1 bình; số tiền cần hoàn 270.000. Phần còn lại tiếp tục xử lý”. Chỉ dùng “đã hoàn” khi có bằng chứng khoản hoàn thành công.
- E6: “Khoản hoàn đang xử lý”. Số tiền và dòng liên quan phải xem được.
- E7: “Khoản hoàn chưa thành công; cửa hàng đang xử lý lại”. Không yêu cầu khách từ bỏ quyền hoàn hoặc thông báo rằng đơn chưa hủy.
- E8: “Đã hoàn thành khoản hoàn 270.000”, kèm mã tra cứu phù hợp. Tránh hứa thời điểm hiển thị trên mọi ngân hàng khi tình huống không cung cấp dữ kiện đó.
- E10: “Túi đã bàn giao vận chuyển nên không hủy trực tiếp; có thể gửi yêu cầu trả theo chính sách”. Chưa có chấp nhận trả thì chưa phát sinh khoản hoàn túi.
- E11: Thông báo R2 lặp được nhận diện là đã xử lý, không cộng thêm 270.000. Lệnh kho cũ **bị từ chối quyền thực hiện** vì phạm vi/phiên bản không còn hợp lệ; không chỉ bỏ qua âm thầm rồi vẫn cho kho giao theo bản in cũ.

Tại E9, không bắt buộc phải chờ R2 xong nếu quyền hàng đã đúng và 270.000 được giữ riêng chắc chắn từ E4. Trong chuỗi thực tế E9 xảy ra sau E8; câu hỏi về điều kiện bắt buộc nhằm kiểm tra người học có nhầm hoàn thành công với quyền giao phần còn lại hay không.

</details>

<details>
<summary>Mở đáp án: các ca ngoại lệ Bài 3</summary>

### 12.5. K1: Giữ tiền và thu tiền đến muộn — Bài 3

Ngay sau khi hủy toàn bộ, mọi đơn vị đều mất quyền giao. Giữ chỗ được giải phóng đúng một lần sau khi quyền thực hiện bị thu hồi chắc chắn. Khi mới `AUTHORIZED`, chưa có khoản thu: `T=0`, không ghi khoản hoàn tiền thành công. Theo dõi nghĩa vụ xử lý giữ tiền và yêu cầu giải tỏa; yêu cầu đã gửi không phải bằng chứng đã giải tỏa.

Khi `C1` được xác minh thu 750.000, phải ghi nhận khoản thu thật, đồng thời ghi nghĩa vụ hoàn 750.000 vì đơn không còn phần được thực hiện. Khi đó `T=750.000`, `H=0`, `N=750.000`, `D=0`, `X=0`; tiền khả dụng bằng 0. Khoản hoàn bao gồm 720.000 tiền hàng sau ưu đãi và 30.000 phí vận chuyển. Không hoàn 800.000 tiền hàng trước ưu đãi, không cộng thêm một “khoản hoàn giữ tiền” cho cùng số tiền.

Không tự phục hồi đơn, mua lại tồn hoặc giao hàng vì thấy khoản thu đến. Kiểm tra kết quả cuối của yêu cầu giải tỏa để không dùng bằng chứng mâu thuẫn hoặc thực hiện tác động tài chính hai lần. Mã ưu đãi chỉ khôi phục một lần sau khi đơn hủy toàn bộ, chưa giao gì và không còn khoản thu/giữ tiền/nghĩa vụ hoàn chưa xử lý dứt điểm theo chính sách cửa hàng.

### 12.6. K2: Đơn đã đóng vì hết hạn — Bài 3

Quyết định đóng đơn đã thắng nên khoản thu đến sau đó không được mở lại quyền giao. Ghi nhận khoản thu, phát sinh nghĩa vụ hoàn đầy đủ 750.000, không giữ chỗ âm hoặc chiếm tồn của đơn khác. Không nói “thanh toán thất bại” vì thực tế đã thu tiền; vấn đề là **đã thu tiền cho đơn không còn được thực hiện**.

Cách trả lời phù hợp: đơn đã hết hạn giữ hàng trước khi kết quả thu tiền được xác nhận; cửa hàng đang xử lý hoàn toàn bộ khoản đã thu. Nếu khách vẫn muốn mua, cần một yêu cầu mua mới có kiểm tra tồn và xác nhận giá/quyền lợi mới, hoặc một phương án đặt chờ được khách đồng ý. Hiện không đủ bình thì không hứa ngày giao hay tự hủy nghĩa vụ hoàn để thay bằng chờ hàng.

Nếu thứ tự quyết định là ngược lại và đơn đã chuyển sang đủ điều kiện thực hiện trước khi đóng hết hạn, kết quả có thể khác. Ca này đã chốt bên đóng đơn thắng, không dùng thời gian đến của thông báo trên giao diện để đảo kết quả.

### 12.7. K3: Hai khoản thu thật cho một đơn — Bài 3

Một yêu cầu đặt hàng được gửi lại đúng danh tính chỉ tạo **một đơn và một bộ giữ chỗ**, không tạo đơn mới vì khách nhấn lại. Nhưng `C1` và `C2` là hai giao dịch thu tiền khác nhau nên đều phải được ghi nhận: `T=1.500.000`, `D=750.000`.

Nếu chưa phân vào nghĩa vụ hoàn, giữ riêng `X=750.000`, `N=0`, `H=0`, tiền khả dụng là 750.000. Khi xác lập nghĩa vụ hoàn khoản thu thừa, chuyển cùng 750.000 từ `X` sang `N`; không giữ cả hai để trừ thành 1.500.000. Sau khi hoàn khoản thu thừa thành công: `T=1.500.000`, `H=750.000`, `N=0`, `X=0`, còn 750.000 bảo đảm đơn gốc.

Số lượng được giao vẫn là 2 bình và 1 túi, phụ thuộc các điều kiện hàng; không giao gấp đôi và không để tiền thừa cấp thêm quyền hàng. Cửa hàng cần theo dõi việc xử lý thu thừa, không bỏ nghĩa vụ vì có hai mã thu. Nếu cùng `C1` chỉ được thông báo lặp thì `T` chỉ bằng 750.000, không có khoản thu thừa để hoàn.

### 12.8. K4: Trả túi sau giao — Bài 3

Quyền hoàn được xác lập bởi **quyết định chấp nhận trả túi**, không phải thao tác hủy sau giao. Tiền thực trả túi là 180.000. Phí vận chuyển 30.000 không hoàn theo chính sách riêng của ca; không truy thu ưu đãi của 2 bình còn giữ.

Trước khi hoàn: `T=750.000`, `H=0`, `N=180.000`, `D=570.000`, `X=0`. `D` gồm 540.000 của 2 bình và 30.000 vận chuyển. Sau khi hoàn thành: `H=180.000`, `N=0`, vẫn còn 570.000 giữ lại hợp lệ. Không giảm `T` như thể khoản thu ban đầu chưa từng xảy ra.

Túi đã được giao rồi được chấp nhận trả; quyền giao cũ đã dùng, không mở lại chỉ vì hoàn xong. Muốn đổi/gửi một hàng khác phải có quyết định và quyền thực hiện mới. Mã `MAY80` không khôi phục vì đơn không hủy toàn bộ và đã có hàng được giao.

### 12.9. K5: Sản phẩm cuối — Bài 3

Các lần gửi lại cùng yêu cầu của X chỉ tạo một đơn nghiệp vụ của X với giữ chỗ **1 bình**, không phải ba đơn hay ba bình giữ chỗ. X có điều kiện hàng hợp lệ; chỉ được giao khi các điều kiện còn lại đúng, gồm đã xác minh thu đủ nếu dùng trả trước. Nếu X chưa được xác minh thu đủ, vẫn chưa được giao dù X giữ được sản phẩm cuối.

Y không có giữ chỗ nên không được giao, kể cả đã có khoản thu thật. Cần ghi khoản thu của Y và đưa vào xử lý thu tiền nhưng không thể thực hiện đơn: chặn giao, xử lý đóng/hủy theo chính sách và hoàn số tiền đã thu; không gán khoản thu của Y cho đơn X. Bài không cho giá hoặc phí riêng của giao dịch Y nên không tự điền 750.000 từ đơn `MAY-011` sang ca này.

Không lấy hàng X đã giữ hợp lệ để chữa lỗi cho Y; không tự thay sản phẩm. Nếu có phương án mua chờ hoặc thay thế, đó là một thỏa thuận mới cần khách chấp nhận, không phải lý do trì hoãn vô hạn nghĩa vụ xử lý tiền của Y.

</details>

<details>
<summary>Mở đáp án Bài 4: dừng một dòng trong đơn còn đủ tiền</summary>

### 12.10. Phân bổ, quyền theo phạm vi và tiêu chí Bài 4

Ưu đãi U là `70.000 × 400.000 / 700.000 = 40.000`, nên U thực trả 360.000, tức 180.000/hộp. Ưu đãi V là 30.000 nên V thực trả 270.000. Tổng đơn `360.000 + 270.000 + 25.000 = 655.000`. Khách không được hoàn giá niêm yết 200.000 cho một hộp đã hưởng giảm.

| Thời điểm/nhánh độc lập | T | H | N | D | X | Quyền hàng và thông báo |
|---|---:|---:|---:|---:|---:|---|
| Đang kiểm tra dừng 1 hộp U | 655.000 | 0 | 0 | 655.000 | 0 | Chặn bàn giao đúng 1 hộp tranh chấp; hộp U còn lại và V có thể tiếp tục nếu quyền hàng vẫn hợp lệ. Báo “đang kiểm tra dừng”, chưa báo đã hủy/được hoàn |
| (a) Dừng thành công, hủy được chấp nhận | 655.000 | 0 | 180.000 | 475.000 | 0 | Hộp hủy mất quyền giao, giải phóng giữ chỗ đúng một lần; U1 và V1 còn hiệu lực. Báo “đã hủy 1 hộp, cần hoàn 180.000”; chưa báo đã hoàn |
| (b) Không thể dừng, sau đó đã bàn giao hộp đang xét | 655.000 | 0 | 0 | 655.000 | 0 | Hộp đó đã dùng quyền giao và không hủy trực tiếp; các đơn vị khác đánh giá riêng. Báo không hủy được vì đã bàn giao, hướng dẫn gửi yêu cầu trả nếu phù hợp; chưa phát sinh quyền hoàn |

Khi đang chờ, đủ tiền 655.000 không vượt qua lệnh chặn trên đơn vị tranh chấp. Ở nhánh (a), tiền khả dụng `655.000 - 180.000 = 475.000` đủ cho `180.000 + 270.000 + 25.000`; không cần chờ hoàn xong để xét giao phần còn lại. Ở nhánh (b), không trừ 180.000 vì chưa có chấp nhận hủy hoặc trả; `D` vẫn giữ giá trị phần hàng được thực hiện, kể cả đơn vị vừa bàn giao.

| Mã | Cho trước – Khi | Kết quả bắt buộc và lý do |
|---|---|---|
| BT4-1 | Kho đã nhận U2; yêu cầu dừng U1 chưa kết luận; kho xin giao | Chặn đúng U1 tranh chấp; U1 còn lại và V1 không bị chặn chỉ vì cùng đơn. `N=0`, vì yêu cầu chưa trở thành quyết định chấp nhận hủy |
| BT4-2 | Dừng U1 thành công, quyết định hủy được chấp nhận | Hủy 1, giữ `N=180.000`, `D=475.000`; giải phóng đúng 1 giữ chỗ; phí giao 25.000 và giá phần còn lại không đổi theo chính sách |
| BT4-3 | Dừng không thành công và U1 đã bàn giao, chưa chấp nhận trả | Không hủy trực tiếp, không tự hoàn 180.000, không giao lại U1; chuyển yêu cầu tiếp theo sang đánh giá trả hàng riêng |
| BT4-4 | Cùng mã yêu cầu dừng/hủy gửi lại ở trạng thái chờ hoặc đã có kết luận | Trả lại trạng thái/kết quả của đúng yêu cầu; không mở thêm phạm vi dừng, hủy hoặc khoản hoàn. Mã lặp không phải quyền xử lý hộp U thứ hai |

</details>

<details>
<summary>Mở bộ tiêu chí nghiệm thu tham khảo</summary>

### 12.11. Mười sáu tiêu chí kiểm tra trọng tâm

| Mã | Cho trước và sự kiện | Kết quả quan sát bắt buộc |
|---|---|---|
| AC01 | Đơn còn giữ chỗ, khách quay về với trang “thành công”, chưa có khoản thu đã xác minh | Không cấp quyền giao; hiển thị đang xác nhận; `T` không tăng từ dữ liệu trình duyệt |
| AC02 | P1 chỉ `AUTHORIZED` đủ 750.000, chưa thu; không có điều kiện hàng cản hủy | Có thể chấp nhận hủy theo mốc hàng; không tạo khoản hoàn thành công và không giao chỉ vì đã giữ tiền |
| AC03 | P1 thất bại, P2 đã xác minh thu 750.000; hàng còn hợp lệ | Tổng tiền đã thu là 750.000; lần thất bại không làm mất bảo đảm của P2; đánh giá quyền giao từ tổng hợp đúng |
| AC04 | Đã thu đủ, khách hủy 1 bình trước mốc kho nhận xử lý và hủy thắng | A hủy 1; A còn hiệu lực 1; B còn 1; `N=270.000`, `D=480.000`; phí vận chuyển vẫn 30.000; bình hủy mất quyền giao |
| AC05 | Yêu cầu hủy AC04 được gửi lại cùng mã sau khi đã chấp nhận | Không hủy thêm bình, không tạo thêm quyền hoàn, không giải phóng giữ chỗ lần hai; trả lại kết quả đã có |
| AC06 | `C1` đã được tính vào `T`, thông báo cùng mã thu đến lặp | `T` không tăng; không tạo thu thừa giả, không sinh đơn hoặc giữ chỗ mới |
| AC07 | `C1` và `C2` khác nhau cùng thu 750.000 cho một đơn | `T=1.500.000`; chỉ một bộ hàng; 750.000 thừa được giữ riêng và xử lý hoàn; không dùng khoản thừa tạo quyền giao thêm |
| AC08 | Hủy 1 bình đã xác lập nghĩa vụ 270.000, khoản hoàn thất bại có kết luận | `H` vẫn 0, `N` vẫn 270.000; bình vẫn hủy; có thể xử lý lại cùng nghĩa vụ sau kiểm tra, không xóa quyền lợi khách |
| AC09 | Khoản hoàn R2 hoàn tất 270.000 và sau đó thông báo thành công đến lặp | `H` chỉ tăng một lần lên 270.000; `N` chỉ giảm một lần về 0; không tạo khoản hoàn thứ ba |
| AC10 | Kho và khách đồng thời yêu cầu quyền trên cùng bình; quyết định hủy thắng trạng thái nhất quán | Kho không được nhận xử lý/bàn giao bình đó bằng lệnh cũ; giữ chỗ chỉ được giải phóng một lần; có bằng chứng quyết định thắng |
| AC11 | Kho đã nhận xử lý, khách gửi yêu cầu dừng nhưng chưa có kết luận | Chỉ ghi đang kiểm tra dừng; chặn bàn giao số lượng tranh chấp; chưa báo hủy thành công hoặc tạo quyền hoàn như thể đã chấp nhận |
| AC12 | Đơn đã hủy toàn bộ hoặc đã đóng hết hạn, sau đó có khoản thu đủ được xác minh | Không mở lại quyền giao hoặc tự giữ lại tồn; ghi khoản thu và nghĩa vụ hoàn đúng tiền đã thu; theo dõi ngoại lệ đến khi giải quyết |
| AC13 | Một bình đã hủy với `N=270.000`; phần còn lại hợp lệ; `T=750.000`, `H=0`, `D=480.000`, `X=0` | Có thể cấp quyền cho A1 và B1 sau khi dữ liệu đã chốt; không bắt buộc chờ hoàn xong; không cấp quyền cho bình hủy |
| AC14 | Túi đã bàn giao, khách yêu cầu hủy, chưa có chấp nhận trả | Không hủy trực tiếp, không tự tạo khoản hoàn 180.000; hướng dẫn đường trả hàng; không cấp thêm quyền giao |
| AC15 | Ca K4 đã chấp nhận trả túi, đủ điều kiện hoàn | Quyền hoàn đúng 180.000; không hoàn phí vận chuyển, không thu hồi ưu đãi dòng A, không mở lại quyền giao túi và không khôi phục mã |
| AC16 | Còn 1 bình, X giữ trước, X gửi lại cùng yêu cầu; Y thu tiền nhưng không có giữ chỗ | X chỉ giữ 1 bình và một đơn; không bán vượt tồn; Y không được giao, khoản thu Y đi vào xử lý hoàn/ngoại lệ của chính Y; quyền giao X vẫn cần đủ tiền nếu trả trước |

Với mỗi tiêu chí, bằng chứng cần đủ để truy từ yêu cầu đến quyết định và số lũy kế sau cùng. Ví dụ AC04 phải nhìn thấy phạm vi hủy một bình, quyền kho đã thu hồi, phân bổ 270.000 và `D=480.000`; chỉ thấy nhãn “hủy một phần” là chưa đủ. AC10 và AC11 là hai kết quả thứ tự khác nhau, không được đồng thời áp dụng cho cùng một đơn vị trong cùng một quyết định.

### 12.12. Các kiểm tra bổ sung nên đặt câu hỏi

- Nếu số tiền, tiền tệ hoặc đơn tham chiếu không khớp, có đưa vào đối soát thay vì tự cấp quyền giao không?
- Nếu khoản hoàn chưa rõ kết quả, có kiểm tra theo cùng danh tính trước khi tạo lần thử khác để tránh hoàn hai lần không?
- Nếu kết quả thanh toán đến sau khi giao một phần, có đối soát từng khoản thu và phần hàng đã giao thay vì hủy ngược toàn bộ lịch sử không?
- Nếu hoàn toàn bộ sau một quyết định trả toàn bộ hàng đã giao, có tránh suy rằng đó là hủy trước giao và khôi phục mã theo nhầm chính sách không?
- Nếu phương thức là COD được cửa hàng chấp nhận, quy tắc giao phải dựa vào quyền thu hộ và rủi ro của phương thức đó; không áp nguyên điều kiện `CAPTURED` của bài trả trước. Thay đổi phương thức là mở rộng riêng, không phải sửa đáp án các ca đã cho.

</details>

## 13. Câu hỏi tự kiểm tra

1. Vì sao không nên dùng một giá trị “đã thanh toán” chung cho cả `AUTHORIZED` và `CAPTURED` trong bài trả trước này?
2. Khi hoàn 100.000 thành công, vì sao chỉ giảm `N` 100.000 mà không tăng `H` là sai?
3. Một lần thanh toán thất bại đến sau bằng chứng thu thành công của lần khác có làm mất quyền giao không?
4. Vì sao gửi lại yêu cầu đặt hàng và thông báo lặp một khoản thu cần kiểm tra hai loại danh tính khác nhau?
5. Vì sao `D` không tự giảm về 0 sau khi toàn bộ phần hàng hợp lệ đã được bàn giao?
6. Khi đang kiểm tra dừng một đơn vị, vì sao vừa “cứ giao vì đủ tiền” vừa “chặn toàn bộ dòng hàng” đều có thể sai?

<details>
<summary>Mở đáp án 6 câu hỏi tự kiểm tra</summary>

1. `AUTHORIZED` chỉ xác nhận giữ tiền; `CAPTURED` xác nhận đã thu. Chính sách bài yêu cầu khoản thu để giao nên gộp hai trạng thái sẽ cấp quyền quá sớm và có thể nhầm giải tỏa với hoàn tiền.
2. Nghĩa vụ chưa hoàn phải chuyển thành tiền đã hoàn: `N` giảm 100.000 đồng thời `H` tăng 100.000. Chỉ giảm `N` làm tiền khả dụng tăng giả 100.000 dù khoản tiền ấy đã trả khách.
3. Không tự mất. Phải tổng hợp các khoản thu thật của đúng đơn và tiếp tục kiểm tra nghĩa vụ hoàn, tiền đủ và quyền hàng; kết quả của một lần thanh toán không ghi đè sự thật kinh tế của lần khác.
4. Danh tính yêu cầu đặt hàng ngăn tạo thêm đơn và giữ chỗ; danh tính giao dịch thu ngăn tăng `T` từ một khoản được thông báo nhiều lần. Một đơn vẫn có thể bị thu hai lần thật nên chỉ chống lặp ở cấp đơn không đủ phát hiện thu thừa.
5. `D` là giá trị phần đơn được thực hiện và được giữ lại hợp lệ theo quy ước bài, không phải số dư khách còn nợ. Xóa `D` sau giao sẽ mất căn cứ đối soát tiền đã giữ cho phần đã thực hiện.
6. Đơn vị tranh chấp chưa có kết luận nên đủ tiền cũng chưa cho phép bàn giao nó. Tuy nhiên đơn vị khác trong cùng dòng có thể không tranh chấp và vẫn hợp lệ; phải đánh giá phạm vi số lượng, không suy cả dòng đều bị dừng.

</details>

## 14. Checklist nghiệm thu

- [ ] Tách yêu cầu hủy, chấp nhận hủy, hoàn đang xử lý và hoàn thành công thành các kết quả có bằng chứng riêng.
- [ ] Gắn từng quyền giao với dòng, số lượng chưa bàn giao và mốc kiểm tra trạng thái hiện hành; không giao lại đơn vị đã thực hiện.
- [ ] Cộng các khoản thu theo giao dịch thật, loại thông báo lặp và không để một lần thất bại xóa khoản thu của lần khác.
- [ ] Giữ nguyên nghĩa vụ khách khi hoàn lỗi hoặc chưa rõ kết quả; kiểm tra kết quả cũ trước khi thử lại cùng nghĩa vụ.
- [ ] Đối chiếu giá thực trả, phân bổ ưu đãi và phí vận chuyển khi hủy/trả một phần với chính sách đã chốt của đơn.
- [ ] Tính `T - H - N - X`, không trừ cùng nghĩa vụ hai lần; chứng minh phần hợp lệ đủ `D` trước khi cấp quyền giao.
- [ ] Xác định được quyết định thắng khi kho, khách, hết hạn giữ chỗ và khoản thu giao nhau; từ chối lệnh kho dùng phạm vi cũ.
- [ ] Xử lý khoản thu sau khi đơn đóng thành nghĩa vụ tài chính mà không tự tái lập quyền hàng hoặc bán vượt tồn.
- [ ] Kiểm tra gửi lại cùng yêu cầu không tạo thêm đơn, giữ chỗ, số lượng hủy hoặc quyền hoàn; hai khoản thu thật vẫn phải được ghi nhận và xử lý thu thừa.
- [ ] Chỉ thông báo đã hủy/đã hoàn/có thể giao khi có bằng chứng đúng mốc; kiểm tra riêng điều kiện khôi phục mã ưu đãi.

## 15. Kết luận

Điểm cốt lõi không phải tìm một nhãn thanh toán để điều khiển cả đơn. Hãy nối **bằng chứng thu tiền**, **nghĩa vụ trả khách** và **quyền thực hiện từng số lượng hàng**. Khi ba phần đó khớp, hệ thống mới có thể vừa bảo vệ tiền của cửa hàng, vừa giữ đúng quyền hủy, quyền nhận hàng và quyền hoàn tiền của khách.

## 16. Tài liệu tham khảo

Các nguồn chính thức dưới đây giúp đối chiếu ý nghĩa thanh toán và sự kiện, không thay thế chính sách hủy, phí vận chuyển hoặc ưu đãi giả định của cửa hàng trong bài. Chỉ tra cứu nghiệp vụ liên quan; bài không yêu cầu triển khai tích hợp cổng thanh toán.

1. [Stripe Docs — Place a hold on a payment method](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method): Tra cứu khác biệt giữa giữ tiền và thu tiền, cùng trường hợp giải phóng khoản giữ chưa thu.
2. [Stripe Docs — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hủy giao dịch chưa hoàn tất, hoàn toàn phần/một phần và cách nhận diện khoản hoàn đang chờ hoặc thất bại; không suy trạng thái hoàn từ trạng thái hủy hàng.
3. [Stripe Docs — Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks): Tra cứu nguồn sự kiện thanh toán, thông báo có thể lặp hoặc khác thứ tự và xác minh nguồn; dùng làm căn cứ đặt câu hỏi nghiệm thu, không lấy thứ tự hiển thị làm sự thật duy nhất.
