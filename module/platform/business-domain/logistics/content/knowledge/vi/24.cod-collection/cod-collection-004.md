# Thu tiền mặt, chuyển khoản hoặc phương thức được dịch vụ hỗ trợ

> **Trọng tâm bài học:** Phân tích cách chọn kênh thu COD được phép, công nhận tiền và liên kết giao dịch với đúng nghĩa vụ của lần giao. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái khi có bằng chứng đúng loại; quét kiện, bằng chứng giao hàng và bảng kê COD không thay thế lẫn nhau, và tiền thực nhận phải được giữ dấu vết dù phát sinh ngoại lệ.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và giao dịch thu để không nhân đôi nghĩa vụ COD.
- Tính số còn phải thu, tiền thu ròng và trách nhiệm nộp tiền mặt khi có tiền thừa hoặc thanh toán kết hợp.
- Lập ma trận phương thức được phép và xác định căn cứ công nhận cho tiền mặt, chuyển khoản hoặc kênh điện tử được hỗ trợ.
- Thiết kế quy tắc chuyển trạng thái khi giao một phần, mất kết nối, sự kiện lặp hoặc cập nhật sai thứ tự.
- Viết tiêu chí nghiệm thu đối chiếu được nhật ký quét, bằng chứng giao hàng, phân bổ thanh toán và bảng kê chênh lệch.

Một chuyến giao có thể kết thúc bằng việc người nhận trả tiền mặt, quét mã chuyển khoản hoặc thanh toán qua phương thức khác đã được dịch vụ cho phép. Với nghiệp vụ logistics, đó không chỉ là lựa chọn trên màn hình. Mỗi phương thức tạo ra bằng chứng khác nhau, đường đi tiền khác nhau, người chịu trách nhiệm khác nhau và thời điểm xác nhận khác nhau.

Bài học tập trung vào cách phân tích nghiệp vụ thu hộ COD tại lần giao: xác định số phải thu, chọn phương thức hợp lệ, xác nhận tiền, ghi nhận trách nhiệm giữ tiền và xử lý ngoại lệ. Các ví dụ là tình huống giả định dùng để phân tích yêu cầu; hạn mức, thời hạn và quyền thao tác phải được từng dịch vụ quy định rõ, không mặc định là quy tắc chung của ngành.

## 1. Đặt giao dịch thanh toán đúng chỗ trong chuỗi giao nhận

### 1.1. Không đồng nhất bốn đối tượng

| Đối tượng | Ý nghĩa nghiệp vụ | Liên hệ với thu hộ |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán giữa người bán và người mua | Có thể chứa nhiều mặt hàng, nhiều lần xuất hàng; không phải lúc nào toàn bộ số tiền đơn hàng cũng thu trong một lần giao |
| Kiện hàng | Đơn vị vật lý để đóng gói, vận chuyển và bàn giao | Quét kiện cho biết kiện nào đang ở đâu, không tự chứng minh đã thu tiền |
| Vận đơn | Hồ sơ vận chuyển theo phạm vi dịch vụ đã thỏa thuận | Liên kết hàng hóa, hành trình và chỉ dẫn COD; một vận đơn có thể gồm nhiều kiện nếu dịch vụ hỗ trợ |
| Lần giao | Một lần thực hiện việc giao cho người nhận | Là ngữ cảnh để ghi nhận giao đủ, giao một phần, giao thất bại và các hành động thu tiền trong lần đó |

Ví dụ: đơn hàng `DH-741` được đóng thành hai kiện `K-741-A`, `K-741-B` trên vận đơn `VD-741`. Tài xế đưa cả hai kiện tới người nhận trong lần giao `LG-01`. Quét hai kiện không tạo ra hai nghĩa vụ COD giống nhau. Nếu chỉ được thu một tổng tiền theo vận đơn, hệ thống phải ngăn thu lặp toàn bộ số tiền cho từng kiện.

Nếu dịch vụ cho phép nhận một phần, phải có quy tắc xác định số phải thu của phần thực nhận. Không tự chia đôi tiền chỉ vì có hai kiện: giá trị hàng, giảm giá, phí và quyền nhận một phần có thể không chia đều.

### 1.2. Tách trạng thái hàng khỏi trạng thái tiền

Các trạng thái sau có liên quan nhưng không thay thế nhau:

- **Hàng hóa:** chưa giao, giao một phần, đã giao hoặc giao thất bại.
- **Nghĩa vụ COD:** số phải thu đã xác lập, đã điều chỉnh hợp lệ, còn phải thu hoặc đã đáp ứng.
- **Thanh toán:** khởi tạo, chờ xác nhận, thành công, thất bại, hủy hoặc đang có ngoại lệ cần xử lý.
- **Trách nhiệm tiền mặt:** đang do nhân viên giữ, đã bàn giao, đã được kiểm đếm chấp nhận hoặc có chênh lệch.
- **Đối soát và thanh toán cho khách hàng gửi hàng:** chưa khớp, đã khớp, còn treo hoặc đã chi trả theo bảng kê.

`Đã giao` không đồng nghĩa với `đã nhận tiền vào tài khoản dịch vụ`. `Chuyển khoản thành công` cũng không tự chứng minh hàng đã trao đúng người. Bằng chứng giao hàng và bằng chứng thu tiền phải được liên kết, nhưng mỗi loại chỉ chứng minh sự kiện thuộc phạm vi của nó.

## 2. Xác định số phải thu trước khi chọn cách trả

Màn hình thu tiền cần trả lời được: thu cho nghĩa vụ nào, thu bao nhiêu, khoản tiền gồm những gì và dựa trên phiên bản chỉ dẫn nào.

Có thể mô hình hóa:

> Số còn phải thu = Nghĩa vụ phải thu hiện hành − Tổng thanh toán được công nhận đang phân bổ cho nghĩa vụ đó.

Trong đó:

- Nghĩa vụ hiện hành đã bao gồm các điều chỉnh có thẩm quyền và còn hiệu lực.
- Thanh toán được công nhận không bao gồm giao dịch mới khởi tạo, ảnh chuyển khoản chưa xác minh hoặc giao dịch đã được xác định không hợp lệ.
- Nếu một giao dịch bị hoàn, đảo hoặc chuyển sang nghĩa vụ khác, phải xử lý lại phần phân bổ và xác định rõ có phát sinh khoản cần thu lại hay không. Không chỉ đổi nhãn giao dịch rồi giữ nguyên số dư.
- Nếu kết quả âm, đó là tiền thừa hoặc phân bổ sai cần xử lý; không tự ép về 0 để che mất chênh lệch.

### 2.1. Phân biệt tiền hàng với các khoản phí

Tên gọi “COD 800.000 đồng” vẫn có thể gây hiểu nhầm nếu chưa rõ phí vận chuyển, phí dịch vụ thu hộ hay khoản người gửi trả trước nằm ở đâu. Đặc tả nên tách tối thiểu:

| Khoản mục | Câu hỏi phải chốt |
|---|---|
| Tiền hàng thu hộ | Số tiền do bên nào xác lập, ai được phép thay đổi? |
| Phí người nhận trả | Đã nằm trong tổng hiển thị chưa, thanh toán cùng hay riêng? |
| Khoản đã trả trước | Có dữ liệu xác nhận nào, được trừ ở đâu? |
| Điều chỉnh giao một phần | Theo dòng hàng, phần hàng hay quy tắc nào đã được chấp thuận? |
| Tiền thừa, hoàn tiền | Ai được quyết định, hoàn qua kênh nào, liên kết với giao dịch gốc ra sao? |

Ví dụ, một vận đơn có tiền hàng thu hộ 760.000 đồng và phí người nhận trả 20.000 đồng. Nếu chính sách yêu cầu thu chung, tổng phải trả là 780.000 đồng. Không được hiển thị 760.000 đồng ở màn hình giao hàng nhưng tạo yêu cầu chuyển khoản 780.000 đồng mà không giải thích khoản chênh.

### 2.2. Khóa cơ sở thu tiền khi đang thanh toán

Số phải thu có thể thay đổi vì giao một phần hoặc chỉ dẫn mới được phê duyệt. Cần xác định cách xử lý nếu nhân viên đang mở màn hình thu tiền trong lúc điều phối điều chỉnh COD:

1. Mỗi yêu cầu thanh toán gắn với một phiên bản nghĩa vụ, số tiền và thời điểm tạo.
2. Khi số phải thu thay đổi, yêu cầu cũ phải bị chặn sử dụng tiếp hoặc được đưa vào xử lý ngoại lệ theo quy tắc rõ ràng.
3. Nếu tiền vẫn về theo yêu cầu cũ, ghi nhận dòng tiền thực tế rồi xử lý phân bổ thiếu/thừa. Không xóa giao dịch vì nó không còn khớp phiên bản mới.
4. Nhân viên được thông báo số mới và lý do thay đổi; không được tự sửa tiền chỉ để hoàn tất lần giao.

## 3. Lập ma trận phương thức được phép

Không phải phương thức nào người nhận có thể dùng cũng là phương thức mà đơn vị vận chuyển được phép nhận. Phải phân biệt **khả năng thanh toán của người nhận** với **kênh thu tiền được dịch vụ hỗ trợ**.

| Phương thức | Điều kiện cần chốt | Căn cứ công nhận tiền | Rủi ro vận hành chính |
|---|---|---|---|
| Tiền mặt | Tuyến/nhân viên được thu, hạn mức và quy trình tiền lẻ | Xác nhận thu thực tế của người được giao trách nhiệm, chứng từ thu theo quy trình | Thu thiếu, trả nhầm tiền thừa, giữ tiền nhưng chưa nộp, thất thoát |
| Chuyển khoản | Tài khoản nhận được duyệt, cách gắn mã tham chiếu với nghĩa vụ | Nguồn xác nhận tin cậy của bên nhận tiền theo quy trình đã thống nhất | Chuyển nhầm tài khoản, sai nội dung, tiền đến chậm, xác nhận giả hoặc trùng |
| Cổng thanh toán, ví hoặc thiết bị chấp nhận thanh toán | Đúng nhà cung cấp, dịch vụ, thiết bị và kênh được cấu hình | Trạng thái giao dịch từ nguồn được dịch vụ công nhận | Đã trừ tiền nhưng trạng thái còn chờ, giao dịch bị đảo, nhiều thông báo cho một giao dịch |

Không mặc định ví điện tử, thẻ hoặc thanh toán kết hợp luôn có sẵn. Đây chỉ là các nhóm phương thức có thể phân tích khi dịch vụ thực sự hỗ trợ. Cũng không tự chuyển sang tài khoản cá nhân của tài xế để giải quyết việc mã QR lỗi.

Ma trận cho phép nên xét: khách hàng gửi hàng, gói dịch vụ, địa bàn, tuyến, loại lần giao, giá trị COD, khả năng kết nối và quyền của người thao tác. Khi không có phương thức nào hợp lệ, kết quả nghiệp vụ là một ngoại lệ cần xử lý, không phải quyền tự chọn kênh thu khác.

### 3.1. Sơ đồ quyết định trước khi hoàn tất lần giao

```mermaid
flowchart TD
    A["Mở đúng lần giao và kiện liên quan"] --> B["Đọc nghĩa vụ COD và phiên bản hiện hành"]
    B --> C{"Có phương thức được phép?"}
    C -->|Không| X["Mở ngoại lệ và giao người xử lý"]
    C -->|Có| D{"Chọn tiền mặt hay điện tử?"}
    D -->|Tiền mặt| E["Kiểm đếm tiền nhận và tiền trả lại"]
    D -->|Điện tử| F["Tạo yêu cầu đến kênh nhận được duyệt"]
    E --> G["Ghi thu ròng và trách nhiệm giữ tiền"]
    F --> H{"Nguồn tin cậy đã xác nhận khớp?"}
    H -->|Chưa| I["Giữ chờ hoặc mở ngoại lệ tra soát"]
    H -->|Rồi| J["Ghi nhận giao dịch điện tử"]
    G --> K["Phân bổ một lần vào đúng nghĩa vụ"]
    J --> K
    K --> L{"Đủ tiền và đủ bằng chứng giao?"}
    L -->|Chưa| X
    L -->|Rồi| M["Chốt kết quả lần giao theo phần hàng được duyệt"]
    M --> N["Bàn giao tiền mặt và đối soát điện tử riêng"]
```

Nhánh chờ không có nghĩa là giao dịch thất bại. Khi dữ liệu đến muộn, hệ thống đánh giá lại đúng nghĩa vụ và lần giao cũ; không bắt đầu một khoản thu mới chỉ vì chưa thấy xác nhận. Nút chốt kết quả cũng không tự biến giao một phần hợp lệ thành đã giao toàn bộ vận đơn.

## 4. Luồng thu tiền mặt

### 4.1. Luồng bình thường

1. Nhân viên mở đúng lần giao, đối chiếu người nhận và phần hàng được phép giao.
2. Hệ thống hiển thị số còn phải thu cùng chi tiết khoản mục, phiên bản nghĩa vụ và phương thức hợp lệ.
3. Người nhận đưa tiền. Nhân viên kiểm đếm số nhận và tiền phải trả lại.
4. Nhân viên ghi nhận thu thực tế, xác nhận đã trả tiền thừa nếu có; hệ thống tạo mã giao dịch thu tiền duy nhất.
5. Giao dịch được phân bổ vào nghĩa vụ COD, đồng thời ghi tăng số tiền mặt nhân viên đang chịu trách nhiệm.
6. Ghi nhận kết quả trao hàng và bằng chứng giao theo quy trình. Chỉ cho phép hoàn tất khi các điều kiện về hàng và tiền đều thỏa mãn.
7. Đến điểm bàn giao, nhân viên nộp tiền theo bảng kê; bộ phận nhận kiểm đếm và xác nhận số chấp nhận.

Bước 4 xác nhận **đã thu từ người nhận**. Bước 7 xác nhận **đã bàn giao tiền cho bộ phận nhận**. Hai sự kiện này không được nhập làm một, vì giữa chúng có một khoảng thời gian nhân viên đang giữ tiền.

### 4.2. Tiền khách đưa không phải doanh thu hay COD phát sinh thêm

Nghĩa vụ còn phải thu là 780.000 đồng. Khách đưa 1.000.000 đồng và nhân viên trả lại 220.000 đồng:

- Tiền khách đưa: 1.000.000 đồng.
- Tiền trả lại: 220.000 đồng.
- Thu ròng được phân bổ cho nghĩa vụ: 780.000 đồng.
- Tiền mặt COD nhân viên chịu trách nhiệm tăng: 780.000 đồng.

Nếu hệ thống ghi 1.000.000 đồng là “đã thu COD”, bảng kê sẽ lệch 220.000 đồng. Nếu nhân viên chưa có tiền lẻ, không được xác nhận đã trả tiền thừa khi thực tế chưa trả. Phải dùng phương án được phép, chẳng hạn đổi sang kênh thanh toán khác hoặc ghi nhận ngoại lệ theo quy trình. Tiền quỹ đầu ca để trả lại khách, nếu có, là luồng quỹ riêng; không nhập lẫn với nghĩa vụ COD.

### 4.3. Thanh toán thiếu và giao hàng

Khách chỉ có 700.000 đồng trong khi còn phải thu 780.000 đồng. Có ba câu hỏi độc lập:

- Dịch vụ có cho phép ghi nhận một phần thanh toán không?
- Có cho phép kết hợp 700.000 đồng tiền mặt với 80.000 đồng qua kênh khác không?
- Có cho trao hàng khi vẫn còn thiếu tiền không, và căn cứ phê duyệt nào cho phép?

Cho phép ghi nhận một phần tiền không tự động cho phép giao hàng thiếu tiền. Nếu đã thực nhận một phần nhưng chưa thể giao, cần có luồng xử lý tiền đã nhận: hoàn hợp lệ hoặc giữ chờ theo thỏa thuận và thẩm quyền. Không bỏ số tiền ấy ra ngoài sổ chỉ vì lần giao thất bại.

## 5. Luồng chuyển khoản và phương thức điện tử

### 5.1. Tách khởi tạo, nhận tiền và phân bổ

Một luồng chuyển khoản có thể gồm:

1. Tạo yêu cầu thanh toán cho đúng nghĩa vụ, số tiền, phiên bản và tài khoản nhận được duyệt.
2. Hiển thị thông tin nhận tiền hoặc mã thanh toán; người nhận kiểm tra trước khi chuyển.
3. Ghi nhận trạng thái chờ xác nhận. Việc mở ứng dụng ngân hàng, quét mã hay gửi ảnh không đủ để chuyển sang thành công.
4. Nhận xác nhận từ nguồn đã được dịch vụ công nhận; đối chiếu tài khoản nhận, tiền tệ, số tiền và mã tham chiếu.
5. Phân bổ giao dịch đúng nghĩa vụ; trường hợp không khớp đưa vào hàng chờ xử lý.
6. Cho phép hoàn tất giao hàng nếu các điều kiện hàng hóa và thanh toán đã đạt.

**Nhận được tiền nhưng chưa biết tiền thuộc vận đơn nào** khác với **chưa nhận được tiền**. Trường hợp đầu phải ghi nhận là tiền chưa phân bổ, không tự gắn cho vận đơn đang được mở trên màn hình.

### 5.2. Bằng chứng nào đủ giá trị?

| Dữ kiện quan sát | Có thể kết luận | Không thể tự kết luận |
|---|---|---|
| Người nhận đưa ảnh báo đã chuyển | Có một tài liệu do người nhận cung cấp | Tài khoản của dịch vụ thực sự đã nhận tiền, giao dịch chưa bị dùng cho nghĩa vụ khác |
| Ứng dụng nhân viên báo đang xử lý | Đã có yêu cầu hoặc đang chờ cập nhật | Thanh toán chắc chắn thành công hay chắc chắn thất bại |
| Nguồn nhận tiền tin cậy xác nhận giao dịch | Có giao dịch theo thông tin xác nhận | Đã phân bổ đúng COD nếu còn sai/thiếu tham chiếu |
| Bằng chứng giao hàng được chấp nhận | Việc giao có bằng chứng theo quy trình | COD đã vào đúng tài khoản hoặc tiền mặt đã nộp đủ |
| Bảng kê nộp tiền được tạo | Có danh sách dự kiến bàn giao | Bộ phận nhận đã kiểm đếm và chấp nhận đủ tiền |

Cần quy định người nào có quyền xác nhận thủ công, phải xem nguồn nào, giữ căn cứ gì và ai kiểm tra lại. Không cho nhân viên tự chuyển trạng thái thành công chỉ dựa vào ảnh người nhận gửi để “kịp chốt chuyến”.

### 5.3. Chậm xác nhận không có nghĩa được thu lần nữa ngay

Khi người nhận nói đã bị trừ tiền nhưng hệ thống còn chờ:

- Tra cứu yêu cầu và giao dịch hiện có trước khi tạo yêu cầu mới.
- Giữ một trạng thái chờ/ngoại lệ có người chịu trách nhiệm và thời hạn xử lý theo chính sách.
- Nếu phải đổi sang tiền mặt hoặc phương thức khác, xử lý yêu cầu cũ theo quy trình và cảnh báo khả năng tiền cũ vẫn về sau.
- Nếu cả hai khoản đều thành công, ghi nhận tiền thừa và giải quyết hoàn/phân bổ theo phê duyệt; không ghi giao dịch đến sau là thất bại chỉ để cân số.

Với cổng thanh toán hoặc thiết bị chấp nhận thẻ, trạng thái “được chấp thuận” và “đã quyết toán về tài khoản” có thể khác nhau. Phải chốt mốc nào đủ điều kiện giao hàng, mốc nào dùng cho đối soát. Không suy rộng quy tắc xác nhận tiền mặt sang mọi kênh điện tử.

## 6. Thanh toán kết hợp và giao một phần

### 6.1. Một nghĩa vụ, nhiều giao dịch

Nếu dịch vụ cho phép thanh toán kết hợp, một nghĩa vụ 780.000 đồng có thể được đáp ứng bằng:

| Giao dịch | Phương thức | Trạng thái được công nhận | Số phân bổ |
|---|---|---|---:|
| `TT-741-01` | Tiền mặt | Đã thu | 500.000 |
| `TT-741-02` | Chuyển khoản | Chờ xác nhận | 0 |

Trong lúc giao dịch chuyển khoản 280.000 đồng còn chờ, nghĩa vụ vẫn còn phải thu 280.000 đồng. Khi nhận xác nhận hợp lệ và phân bổ đủ 280.000 đồng, số còn phải thu mới về 0.

Tổng số tiền thành công và được phân bổ mới quyết định nghĩa vụ đã đáp ứng. Không dùng “có ít nhất một giao dịch thành công” làm điều kiện đóng toàn bộ COD.

### 6.2. Không nhầm giao một phần với trả một phần

Giả sử một vận đơn hai kiện có chỉ dẫn thu 1.200.000 đồng. Người nhận muốn nhận một kiện và trả 600.000 đồng. Điều này chỉ hợp lệ nếu đồng thời đáp ứng:

- Dịch vụ và người gửi cho phép giao một phần.
- Có căn cứ xác định kiện nhận tương ứng phần hàng nào.
- Có số COD mới được duyệt cho phần giao, không suy ra từ số lượng kiện.
- Có trạng thái, bằng chứng và hướng xử lý riêng cho kiện không giao.
- Khoản tiền đã thu được liên kết đúng với phần nghĩa vụ đã xác lập.

Nếu giá trị kiện nhận thực tế là 800.000 đồng, thu 600.000 đồng chỉ là thiếu tiền. Không được đổi tên thành “giao một phần” để hợp thức hóa. Ngược lại, nếu đã được duyệt giảm nghĩa vụ cho phần giao xuống 800.000 đồng thì không tiếp tục yêu cầu thu toàn bộ 1.200.000 đồng chỉ vì vận đơn có số cũ.

Phần hàng còn lại có thể tiếp tục giao hoặc hoàn theo chỉ dẫn. Phải xác định nó tạo nghĩa vụ còn lại, được hủy hay chờ điều chỉnh; không tự tạo thêm một COD bằng toàn bộ số ban đầu ở lần giao sau.

## 7. Dữ liệu và dấu vết cần có để vận hành

Một mô hình tối thiểu nên phân biệt các nhóm hồ sơ sau:

| Nhóm hồ sơ | Trường nghiệp vụ quan trọng | Mục đích |
|---|---|---|
| Nghĩa vụ COD | Mã nghĩa vụ, vận đơn, phần hàng liên quan, phiên bản, tiền tệ, tiền hàng/phí, số phải thu hiện hành | Làm rõ đang thu cho khoản nào |
| Giao dịch thanh toán | Mã nội bộ, phương thức, số tiền, trạng thái, tham chiếu bên nhận tiền, thời điểm phát sinh và ghi nhận | Theo dõi từng lần nhận tiền hoặc yêu cầu thanh toán |
| Phân bổ thanh toán | Giao dịch, nghĩa vụ, số được phân bổ, trạng thái hiệu lực | Tránh dùng một khoản tiền để tất toán nhiều lần |
| Lần giao và bằng chứng | Mã lần giao, nhân viên, kiện thực giao, người nhận theo quy trình, bằng chứng, kết quả | Liên kết kết quả giao với sự kiện thu |
| Bàn giao tiền mặt | Người giao/nhận, bảng kê, số dự kiến, số thực nhận, chênh lệch, thời điểm chấp nhận | Xác định trách nhiệm giữ tiền sau mỗi bàn giao |
| Ngoại lệ/điều chỉnh | Lý do, hồ sơ gốc, số tiền, người đề nghị/phê duyệt, căn cứ, kết quả | Sửa sai có dấu vết, không xóa lịch sử |

Không dùng riêng mã vận đơn làm mã giao dịch: một vận đơn có thể có nhiều lần thu, nhiều phương thức hoặc hoàn tiền. Cũng không dùng riêng số tiền và ngày làm khóa nhận diện: nhiều người nhận có thể cùng trả một số tiền trong ngày.

Các dấu thời gian nên tách **lúc nghiệp vụ thực sự xảy ra** khỏi **lúc hệ thống nhận được bản ghi**. Chênh lệch giữa hai thời điểm đặc biệt quan trọng khi thiết bị mất kết nối hoặc dữ liệu về sai thứ tự.

Chỉ lưu dữ liệu thanh toán cần thiết cho xác minh, tra soát và đối soát. Phân quyền xem chứng từ và thông tin tài khoản theo vai trò; tránh để ảnh chứa dữ liệu cá nhân xuất hiện rộng rãi trong màn hình điều phối không cần đến chúng.

## 8. Quy tắc cho quét trùng, sai thứ tự và mất kết nối

### 8.1. Quét trùng không phải thu thêm

Nhân viên quét lại cùng kiện để mở màn hình hoặc gửi lại xác nhận vì mạng chậm. Hệ thống cần phân biệt:

- Quét kiện: sự kiện nhận diện/vận hành.
- Xác nhận thu: sự kiện tài chính có mã riêng.
- Gửi lại cùng sự kiện thu: yêu cầu thử lại, không phải giao dịch mới.

Một sự kiện thu được gửi lại với cùng khóa nhận diện và cùng nội dung phải trả về kết quả đã có. Nếu cùng khóa nhưng khác số tiền hoặc khác nghĩa vụ, phải báo xung đột để xử lý, không ghi đè âm thầm. Hai lần thu tiền thật cũng không được tự gộp chỉ vì cùng số tiền; phải có đủ tham chiếu để xác định đó là hai giao dịch khác nhau hay một giao dịch bị lặp.

### 8.2. Cập nhật đến sai thứ tự

Ví dụ, hệ thống nhận bằng chứng giao hàng trước thông báo chuyển khoản thành công:

1. Lưu nhận bằng chứng giao theo phạm vi của nó.
2. Đánh giá điều kiện COD. Nếu tiền chưa được công nhận, giữ trạng thái tài chính đang chờ và không tự suy ra thành công.
3. Khi xác nhận tiền tới, đối chiếu nghĩa vụ và phiên bản, rồi cập nhật phần thanh toán.
4. Không yêu cầu tạo thêm một lần giao chỉ để gắn giao dịch đến muộn.

Nếu xác nhận tiền đến sau khi vận đơn đã được đánh dấu giao thất bại hoặc hoàn, phải mở ngoại lệ tiền đã nhận nhưng hàng chưa giao. Không tự đổi toàn bộ kết quả giao thành công vì nhìn thấy tiền về.

Thông báo `chờ xử lý` đến sau thông báo `thành công` của cùng một giao dịch không được tự kéo lùi trạng thái. Tuy nhiên, một thông báo đảo tiền hợp lệ là sự kiện mới phải xử lý theo quy tắc riêng, không bị loại như thông báo cũ.

### 8.3. Thiết bị mất kết nối

Cần đặc tả riêng cho từng phương thức:

| Tình huống | Hướng xử lý cần xác lập |
|---|---|
| Thu tiền mặt ngoại tuyến được phép | Ghi nhận cục bộ với mã sự kiện, số tiền, phiên bản COD, nhân viên và thời điểm; đồng bộ không tạo thu lặp; chịu hạn mức và quy trình ngoại tuyến |
| Thu tiền mặt ngoại tuyến không được phép | Chặn xác nhận trên thiết bị và hướng dẫn xử lý vận hành đã được duyệt, không ghi trạng thái giả |
| Chuyển khoản nhưng không tra cứu được nguồn nhận tiền | Không dùng ảnh làm thay thế mặc định; giữ chờ hoặc áp dụng ngoại lệ có thẩm quyền |
| Đồng bộ sau khi COD đã được chỉnh | So sánh phiên bản, giữ bằng chứng tiền thực nhận và mở chênh lệch để xử lý |
| Hai thiết bị cùng thao tác một nghĩa vụ | Kiểm tra quyền nhận bàn giao và số còn phải thu; không cho cả hai tất toán toàn bộ cùng khoản |

Khi hệ thống nhận lại dữ liệu, cần cho nhân viên thấy giao dịch nào đã đồng bộ, giao dịch nào bị xung đột và ai đang xử lý. “Đã gửi” không nhất thiết là “đã được chấp nhận”.

## 9. Bàn giao, bảng kê và chênh lệch

### 9.1. Tiền mặt và tiền điện tử đi theo hai đường khác nhau

Một ca giao giả định có:

| Vận đơn | Tiền mặt đã thu | Chuyển khoản đã được công nhận | Tổng đã đáp ứng |
|---|---:|---:|---:|
| `VD-A` | 780.000 | 0 | 780.000 |
| `VD-B` | 500.000 | 280.000 | 780.000 |
| `VD-C` | 0 | 420.000 | 420.000 |
| **Tổng** | **1.280.000** | **700.000** | **1.980.000** |

Giả sử không có số dư đầu ca, hoàn tiền hay bàn giao trước đó:

- Nhân viên phải bàn giao tiền mặt COD 1.280.000 đồng, không phải 1.980.000 đồng.
- Bộ phận đối soát phải kiểm tra các khoản điện tử tổng 700.000 đồng với nguồn nhận tiền.
- Bảng kê tổng cần thể hiện 1.980.000 đồng theo từng phương thức, để không thu nộp trùng phần điện tử.

Nếu tiền mặt thực nộp chỉ 1.260.000 đồng, chênh lệch là thiếu 20.000 đồng. Các thanh toán tiền mặt đã thu từ người nhận không tự đổi thành “chưa thanh toán”. Đây trước hết là chênh lệch bàn giao của người đang chịu trách nhiệm tiền, cần điều tra và xử lý đúng hồ sơ.

### 9.2. Công thức trách nhiệm giữ tiền

Trong phạm vi một nhân viên và một kỳ đã xác định:

> Tiền mặt còn chịu trách nhiệm = Số dư trách nhiệm đầu kỳ + COD tiền mặt thu ròng + Tiền COD nhận bàn giao hợp lệ − Tiền COD đã bàn giao được chấp nhận − Tiền COD đã hoàn hoặc điều chỉnh giảm trách nhiệm được phê duyệt.

Mỗi khoản cộng/trừ phải có sự kiện gốc. Bàn giao giữa hai người cần xác định thời điểm chuyển trách nhiệm; người gửi bấm “đã giao tiền” chưa đủ nếu người nhận chưa xác nhận theo quy trình. Cũng không ghi giảm trách nhiệm ở cả thời điểm nộp và thời điểm kế toán đối soát cùng một khoản.

Không lấy tiền COD của vận đơn sau bù thiếu cho vận đơn trước mà không có hồ sơ minh bạch. Điều chỉnh, bù trừ hoặc xử lý tiền thừa đều cần căn cứ và quyền hạn rõ ràng, đồng thời bảo toàn dấu vết dòng tiền ban đầu.

## 10. Chuyển các quyết định thành yêu cầu có thể nghiệm thu

### 10.1. Danh mục quyết định phải chốt với vận hành

1. Với từng gói dịch vụ, phương thức nào được phép và tài khoản/kênh nhận nào được dùng?
2. Phí nào người nhận trả, phí nào người gửi trả, hiển thị và đối soát thế nào?
3. Có cho phép nhận một phần hàng, trả một phần tiền hoặc kết hợp phương thức không? Đây là ba quyền riêng biệt.
4. Mốc nào đủ công nhận thanh toán và mốc nào đủ cho phép trao hàng?
5. Ai được xác nhận thủ công, điều chỉnh COD, hoàn tiền và giải quyết chênh lệch? Trường hợp nào cần người phê duyệt khác?
6. Mất kết nối thì phương thức nào vẫn được dùng, trong hạn mức nào, đồng bộ và xử lý xung đột ra sao?
7. Giao dịch chờ, tiền chưa phân bổ, thiếu/thừa và chuyển nhầm được giao cho ai xử lý? Thời hạn và cách thông báo là gì?
8. Bảng kê chốt theo mốc nào, giao dịch đến muộn ghi nhận vào kỳ nào và liên kết lại kỳ gốc thế nào?

Một yêu cầu như “hỗ trợ thanh toán chuyển khoản” chưa đủ để triển khai. Yêu cầu cần nêu cả đầu vào, căn cứ xác nhận, tác động lên nghĩa vụ, điều kiện giao hàng và đường xử lý khi tiền không khớp.

### 10.2. Bộ ca nghiệm thu trọng tâm

Các ca dưới đây dùng chính sách giả định: cho phép kết hợp tiền mặt và chuyển khoản; chỉ cho hoàn tất giao khi số còn phải thu bằng 0 và đủ bằng chứng giao; chuyển khoản chỉ được công nhận từ nguồn nhận tiền đã duyệt.

| Ca | Dữ kiện và hành động | Kết quả mong đợi |
|---|---|---|
| Thu tiền mặt đủ | Còn phải thu 780.000; khách đưa 1.000.000; trả lại 220.000 | Phân bổ 780.000; trách nhiệm tiền mặt tăng 780.000; không tăng theo tiền khách đưa |
| Kết hợp chưa đủ | Đã thu tiền mặt 500.000; chuyển khoản 280.000 còn chờ | Còn phải thu 280.000; chưa cho hoàn tất giao theo chính sách giả định |
| Kết hợp đủ | Nguồn nhận tiền xác nhận đúng giao dịch 280.000 | Phân bổ thêm 280.000; còn phải thu 0; không cộng 280.000 vào tiền mặt phải nộp |
| Ảnh chuyển khoản | Có ảnh 780.000 nhưng chưa có xác nhận được công nhận | Giữ chờ; ảnh chỉ là tài liệu tra soát; không tự hoàn tất COD |
| Quét hai kiện | Hai kiện cùng vận đơn có một nghĩa vụ 780.000 | Chỉ một tổng nghĩa vụ; quét kiện thứ hai không sinh thêm 780.000 |
| Gửi lại sự kiện thu | Cùng mã sự kiện 500.000 được đồng bộ hai lần | Chỉ một giao dịch có hiệu lực và một lần tăng trách nhiệm tiền mặt |
| Cập nhật sai thứ tự | Bằng chứng giao đến trước xác nhận tiền | Lưu bằng chứng; trạng thái tiền vẫn chờ; khi tiền đến gắn đúng lần giao, không tạo lần giao giả |
| Đổi phương thức rồi tiền cũ về | Đã thu tiền mặt đủ, chuyển khoản cũ sau đó cũng thành công | Ghi nhận cả dòng tiền thực; mở tiền thừa cần xử lý; không xóa giao dịch đến sau |
| Điều chỉnh khi ngoại tuyến | Nhân viên lưu thu theo phiên bản cũ, đồng bộ thấy phiên bản mới | Giữ sự kiện thu thực tế; báo xung đột/thiếu/thừa; không sửa số thu thành số mới một cách âm thầm |
| Bàn giao thiếu | Dự kiến nộp 1.280.000; thực nhận 1.260.000 | Ghi thiếu 20.000 tại bàn giao; không thu lại người nhận hoặc sửa giao dịch gốc để khớp |
| Giao một phần không được phép | Khách muốn nhận một kiện và trả nửa tiền | Không tự giảm COD; đưa về quy trình ngoại lệ hoặc lần giao chưa hoàn tất |
| Tiền tới sau giao thất bại | Đã ghi giao thất bại, sau đó có khoản chuyển hợp lệ | Ghi tiền nhận được và mở ngoại lệ; không tự chuyển hàng thành đã giao |

Ngoài giá trị trên màn hình, nghiệm thu phải kiểm tra cả nhật ký sự kiện, phân bổ thanh toán, bằng chứng giao và bảng kê. Một màn hình hiển thị đúng tổng tiền vẫn có thể che việc giao dịch bị ghi hai lần hoặc tiền điện tử bị tính vào trách nhiệm nộp tiền mặt.

## Sản phẩm mẫu: đặc tả thu kết hợp và chốt bảng kê một lần giao

### Bối cảnh và dữ kiện đầu vào

Đây là ca giả định độc lập. Đơn hàng `DH-830` có hai kiện `K-830-A`, `K-830-B` thuộc vận đơn `VD-830`, giao đủ trong lần `LG-830-1`. Nghĩa vụ `COD-830` phiên bản `v1` gồm tiền hàng 760.000 đồng và phí người nhận trả 20.000 đồng, tổng 780.000 đồng. Chính sách của ca cho phép kết hợp tiền mặt với chuyển khoản vào tài khoản dịch vụ đã duyệt; chỉ chốt lần giao khi đủ tiền và có bằng chứng trao đủ hai kiện. Không có tiền đầu ca, hoàn tiền hoặc bàn giao trung gian.

Nhân viên nhận tiền mặt 500.000 đồng, người nhận chuyển khoản 280.000 đồng theo yêu cầu `YC-830`. Thiết bị gửi lặp sự kiện tiền mặt một lần; thông báo ngân hàng hợp lệ đến sau bằng chứng giao. Cuối ca, bộ phận nhận kiểm đếm đủ tiền mặt.

### Bộ quy tắc đầu ra bàn giao cho vận hành và kiểm thử

| Mã | Quy tắc nghiệp vụ hoàn chỉnh | Dữ liệu/bằng chứng kiểm tra |
|---|---|---|
| QT-01 | Mỗi khoản thu phải gắn với `COD-830/v1`, `VD-830` và `LG-830-1`; quét hai kiện không tạo thêm nghĩa vụ | Chỉ dẫn COD còn hiệu lực và nhật ký quét của hai kiện |
| QT-02 | Sự kiện `TM-830-01` ghi thu ròng 500.000 đồng một lần; gửi lại cùng mã, cùng nội dung trả về kết quả cũ | Mã sự kiện, số tiền, người thu, thời điểm phát sinh và thời điểm tiếp nhận |
| QT-03 | `YC-830` còn chờ có phân bổ bằng 0; chỉ phân bổ 280.000 đồng khi nguồn nhận tiền được duyệt xác nhận đúng tài khoản, tiền tệ, số tiền và tham chiếu `NH-830-01` | Kết quả xác minh từ nguồn nhận tiền và hồ sơ phân bổ |
| QT-04 | Bằng chứng giao đủ hai kiện không tự xác nhận tiền; số còn phải thu phải được tính lại trước khi chốt | Bằng chứng giao, kết quả lần giao và tổng phân bổ có hiệu lực |
| QT-05 | Bảng kê `BK-830` yêu cầu nộp 500.000 đồng tiền mặt, trình bày riêng 280.000 đồng điện tử; chỉ giảm trách nhiệm khi bên nhận chấp nhận kiểm đếm | Bảng kê theo phương thức và biên nhận bàn giao có người nhận |
| QT-06 | Nếu tiền nhận vượt nghĩa vụ, khác phiên bản hoặc khác tham chiếu, giữ nguyên bằng chứng dòng tiền và mở ngoại lệ có người phụ trách | Hồ sơ ngoại lệ liên kết yêu cầu/giao dịch gốc; không sửa số tiền gốc cho khớp |

| Bước và sự kiện | Thanh toán được phân bổ lũy kế | Còn phải thu | Trách nhiệm tiền mặt còn giữ | Kết quả hàng/lần giao |
|---|---:|---:|---:|---|
| Mở `LG-830-1`, kiểm tra hai kiện | 0 | 780.000 | 0 | Chưa có bằng chứng trao hàng |
| Thu `TM-830-01`, sau đó nhận lại cùng sự kiện | 500.000 | 280.000 | 500.000 | Chưa đủ điều kiện chốt |
| Tạo `YC-830`, nhận bằng chứng trao hai kiện nhưng ngân hàng còn chờ | 500.000 | 280.000 | 500.000 | Lưu bằng chứng đã quan sát; chưa cho chốt hoàn tất |
| Nguồn tin cậy xác nhận `NH-830-01` và phân bổ | 780.000 | 0 | 500.000 | Đủ điều kiện chốt giao đủ |
| Chấp nhận kiểm đếm `BK-830` đủ 500.000 | 780.000 | 0 | 0 | Kết quả giao giữ nguyên; bàn giao tiền mặt hoàn tất |

Bản ghi cuối gồm: `COD-830/v1` đã đáp ứng 780.000 đồng; một giao dịch tiền mặt 500.000 đồng; một giao dịch điện tử 280.000 đồng; hai phân bổ có hiệu lực; một bằng chứng giao liên kết hai kiện; bảng kê tiền mặt 500.000 đồng đã được bên nhận chấp nhận. Phần điện tử chuyển sang đối soát nguồn nhận tiền, không yêu cầu nhân viên nộp thêm 280.000 đồng.

### Tiêu chí nghiệm thu và nhánh ngoại lệ

- **AC-01:** Given đã ghi `TM-830-01` 500.000 đồng, When thiết bị gửi lại cùng mã và nội dung, Then vẫn chỉ có một giao dịch, một phân bổ 500.000 đồng và một lần tăng trách nhiệm tiền mặt.
- **AC-02:** Given đã lưu bằng chứng trao hai kiện nhưng `YC-830` còn chờ, When người dùng yêu cầu chốt, Then hệ thống nêu còn phải thu 280.000 đồng và chưa cho hoàn tất theo chính sách ca; không xóa bằng chứng trao hàng thực tế.
- **AC-03:** Given nhận xác nhận hợp lệ `NH-830-01`, When phân bổ đúng 280.000 đồng, Then còn phải thu bằng 0 và có thể chốt dựa trên bằng chứng đã lưu; không tạo thêm lần giao.
- **AC-04:** Given bảng kê phải nộp 500.000 đồng, When bên nhận kiểm đếm chấp nhận đủ, Then trách nhiệm tiền mặt giảm đúng 500.000 đồng và không giảm lần nữa khi kế toán đối soát.

**Nhánh thay thế độc lập:** Nếu ở bước ngân hàng còn chờ, nhân viên được phép đổi phương thức và đã thu thêm 280.000 đồng tiền mặt, sau đó khoản chuyển khoản cũ mới về, tổng tiền thực nhận là 1.060.000 đồng. Chỉ 780.000 đồng được phân bổ vào nghĩa vụ; 280.000 đồng là tiền thừa cần xử lý. Tiền mặt phải bàn giao lúc này là 780.000 đồng, điện tử thực nhận 280.000 đồng được theo dõi riêng; không dùng nhánh này cộng thêm vào luồng bình thường phía trên. Trước khi hoàn tiền phải xác minh người được nhận, quyền phê duyệt và liên kết giao dịch gốc theo quy trình; không tự xóa khoản chuyển khoản hoặc chuyển sang tài khoản cá nhân.

Bốn lựa chọn thiết kế có chủ đích:

1. **Gắn thu tiền với nghĩa vụ và phiên bản, không với số lần quét:** hai kiện vẫn chỉ có một tổng COD; nếu chỉ dẫn đổi, có căn cứ nhận diện giao dịch theo số cũ.
2. **Tách sự kiện thực tế khỏi quyền chốt:** bằng chứng trao hàng đến trước vẫn phải lưu đúng sự thật, nhưng không được suy diễn đã thanh toán. Bộ phận vận hành nhìn thấy ngoại lệ để xử lý thay vì mất dấu hàng.
3. **Tách phân bổ, tiền thực nhận và trách nhiệm giữ tiền:** tiền thừa vẫn có hồ sơ, tiền điện tử không thành tiền mặt phải nộp, và thiếu bàn giao không bị chuyển thành nợ của người nhận.
4. **Dùng mã sự kiện và tham chiếu nguồn nhận tiền:** thử lại do mạng và thông báo lặp không tạo thu trùng; hai giao dịch thật khác nhau vẫn được giữ để phát hiện thu thừa.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Quét mỗi kiện lại yêu cầu toàn bộ COD của vận đơn | Nhầm đơn vị vận hành với nghĩa vụ thu; người nhận bị đòi tiền hai lần | Sai: hai kiện nhân 780.000. Đúng: tra một nghĩa vụ 780.000 gắn vận đơn, lưu quét kiện riêng và kiểm tra số đã phân bổ trước khi thu |
| Xác nhận chuyển khoản chỉ bằng ảnh người nhận gửi | Nhầm tài liệu tra soát với xác nhận tài khoản dịch vụ đã nhận; hàng có thể rời đi khi tiền chưa về | Giữ ảnh theo quyền truy cập để tra soát, giữ trạng thái chờ, chỉ công nhận sau kiểm tra nguồn nhận tiền đã duyệt |
| Ghi toàn bộ tiền khách đưa thành COD đã thu | Bỏ qua tiền trả lại; bảng kê và trách nhiệm tiền mặt bị tăng sai | Ghi tiền đưa, tiền trả lại và thu ròng riêng. Với 1.000.000 đưa, 220.000 trả lại, chỉ phân bổ và tăng trách nhiệm 780.000 |
| Cho giao hàng khi mới có một giao dịch thành công trong thanh toán kết hợp | Dùng điều kiện “có giao dịch thành công” thay cho tổng phân bổ đủ; COD còn thiếu bị đóng nhầm | Cộng phân bổ có hiệu lực theo nghĩa vụ. 500.000 tiền mặt cộng 280.000 còn chờ chỉ đáp ứng 500.000; chưa chốt theo chính sách phải thu đủ |
| Gửi lại sự kiện ngoại tuyến tạo thêm một khoản thu | Không phân biệt thử lại với thu tiền mới; tăng trùng tiền và trách nhiệm nộp | Dùng cùng mã sự kiện khi thử lại; cùng mã khác nội dung phải báo xung đột. Đối chiếu mã gốc thay vì tự gộp mọi giao dịch cùng số tiền |
| Đưa cả chuyển khoản vào số tiền mặt phải nộp rồi quy thiếu cho nhân viên | Trộn dòng tiền về tài khoản với tiền nhân viên giữ; tạo chênh lệch giả | Bảng kê tách phương thức. Tổng đáp ứng 780.000 gồm 500.000 tiền mặt và 280.000 điện tử thì chỉ yêu cầu nộp 500.000 tiền mặt |
| Sửa giao dịch thu của người nhận để khớp số thực nộp cuối ca | Che chênh lệch bàn giao, làm người nhận thành con nợ sai và mất trách nhiệm giữ tiền | Giữ thu gốc 400.000, ghi thực nộp 390.000 cùng biên nhận, mở thiếu 10.000 tại bàn giao và giao người xử lý |

## Bài thực hành

Bốn bài dưới đây là các ca độc lập, không cộng tiền hoặc sự kiện giữa các bài. Mọi chính sách được nêu chỉ áp dụng cho ca tương ứng.

### Bài 1. Thu tiền mặt và trả tiền thừa

`VD-110` có một kiện trong `LG-110-1`, tiền hàng COD 760.000 đồng, phí người nhận trả 20.000 đồng, không trả trước. Dịch vụ cho phép tiền mặt, phải thu chung tiền hàng và phí trước khi chốt. Người nhận đưa 1.000.000 đồng; nhân viên có đủ tiền lẻ và đã trả lại đúng số tiền thừa. Không có hoàn tiền, số dư đầu ca hoặc bàn giao trước đó.

**Yêu cầu đầu ra:** Tính tổng phải thu, tiền thừa, thu ròng và trách nhiệm tiền mặt tăng. Nêu tối thiểu ba dữ kiện trên hồ sơ thu cần đối chiếu để kiểm chứng phép tính, cùng điều kiện về hàng còn cần trước khi chốt.

### Bài 2. Đổi phương thức rồi chuyển khoản cũ mới về

`VD-220` có nghĩa vụ 620.000 đồng, giao đủ một kiện. Chuyển khoản `YC-220` còn chờ; chính sách ca cho phép đổi sang tiền mặt sau khi lập ngoại lệ tra soát khoản cũ. Nhân viên thu đủ 620.000 đồng tiền mặt và có bằng chứng giao hợp lệ. Sau đó nguồn nhận tiền đã duyệt xác nhận chuyển khoản `NH-220` 620.000 đồng; cùng thông báo được gửi thêm một lần. Chưa có hoàn tiền hay bàn giao cuối ca.

**Yêu cầu đầu ra:** Lập kết quả tiền thực nhận theo phương thức, số phân bổ tối đa vào nghĩa vụ, tiền thừa và tiền mặt phải nộp. Nêu cách xử lý thông báo lặp và ba nội dung bắt buộc của hồ sơ ngoại lệ để giải quyết khoản thừa minh bạch.

### Bài 3. Giao một phần có phê duyệt

`VD-330` gồm `K-330-A` giá trị 800.000 đồng và `K-330-B` giá trị 400.000 đồng, không có phí hoặc giảm giá. Người gửi và dịch vụ đã phê duyệt chỉ giao kiện A trong `LG-330-1`. Chỉ dẫn `v2` xác lập phần phải thu của lần này là 800.000 đồng, phần còn lại 400.000 đồng theo dõi riêng chờ lần giao sau, không thu lại toàn bộ 1.200.000 đồng. Người nhận chuyển đủ 800.000 đồng đã được nguồn tin cậy xác nhận và phân bổ; có bằng chứng trao A, chưa trao B.

**Yêu cầu đầu ra:** Ghi kết quả hàng, nghĩa vụ của phần giao lần này, phần còn lại và trách nhiệm tiền mặt. Viết ba tiêu chí Given–When–Then bảo đảm chốt đúng phần được duyệt, không quét B thành đã giao và không tạo thêm toàn bộ COD ở lần giao sau.

### Bài 4. Tổng hợp thu kết hợp, lặp sự kiện và bàn giao thiếu

Dịch vụ giả định cho phép thu kết hợp tiền mặt và chuyển khoản vào tài khoản được duyệt. Giao một phần phải được phê duyệt trước. Chuyển khoản chỉ được công nhận sau xác nhận từ nguồn nhận tiền của dịch vụ; chỉ hoàn tất giao khi đủ tiền và bằng chứng giao.

Vận đơn `VD-920` có hai kiện, một nghĩa vụ COD tiền hàng 900.000 đồng, không có phí người nhận trả. Cả hai kiện được giao trong lần `LG-920-1`, không có điều chỉnh COD. Các sự kiện lần lượt như sau:

1. Nhân viên thu 400.000 đồng tiền mặt, đã ghi nhận thu thực tế.
2. Người nhận tạo chuyển khoản 500.000 đồng theo mã thanh toán của vận đơn; nhân viên mới chỉ thấy ảnh giao dịch.
3. Do mất kết nối, thiết bị gửi lại sự kiện thu 400.000 đồng với cùng mã sự kiện.
4. Nguồn nhận tiền được duyệt xác nhận đúng khoản chuyển 500.000 đồng; cùng thông báo này được nhận lại một lần nữa.
5. Có đủ bằng chứng trao cả hai kiện. Cuối ca, bảng kê của riêng vận đơn này ghi nhận tiền mặt phải nộp, nhưng nhân viên thực nộp 390.000 đồng.

**Yêu cầu đầu ra:**

1. Sau bước 2, nghĩa vụ còn phải thu bao nhiêu và đã đủ điều kiện hoàn tất giao chưa?
2. Bước 3 và thông báo lặp ở bước 4 có làm thay đổi số tiền được công nhận không?
3. Sau bước 5, tổng đã thanh toán, tiền mặt phải nộp và chênh lệch bàn giao là bao nhiêu?
4. Hồ sơ nào cần dùng để xác định lỗi nằm ở thu từ người nhận hay bàn giao nội bộ?

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

1. **Bài 1:** Tổng phải thu là 760.000 + 20.000 = **780.000 đồng**; tiền trả lại là 1.000.000 − 780.000 = **220.000 đồng**; thu ròng và trách nhiệm tiền mặt tăng đều **780.000 đồng**. Hồ sơ cần có mã nghĩa vụ/phiên bản, tiền khách đưa, tiền đã trả lại, mã sự kiện thu và nhân viên/thời điểm thu để kiểm chứng không lấy tiền đưa làm tiền COD. Muốn chốt còn phải có bằng chứng giao đúng kiện, đúng lần giao; thu đủ tiền không tự chứng minh đã giao hàng.
2. **Bài 2:** Thực nhận **620.000 đồng tiền mặt + 620.000 đồng điện tử = 1.240.000 đồng**. Nghĩa vụ chỉ nhận phân bổ có hiệu lực tối đa **620.000 đồng**, nên tiền thừa là **620.000 đồng**; tiền mặt phải nộp vẫn **620.000 đồng**. Thông báo lặp cùng `NH-220` không sinh giao dịch mới; hai khoản khác phương thức là hai dòng tiền thật, không được gộp rồi bỏ mất một khoản. Hồ sơ ngoại lệ tối thiểu gồm liên kết `YC-220/NH-220` và giao dịch tiền mặt với nghĩa vụ gốc; số tiền thừa, nguồn xác minh và lịch sử đổi phương thức; người chịu trách nhiệm, căn cứ phê duyệt và kết quả hoàn/phân bổ hợp lệ. Khoản thừa chỉ đóng sau xử lý có chứng từ, không tự xóa giao dịch đến muộn.
3. **Bài 3:** Kết quả vận đơn là **giao một phần**: A đã giao, B chưa giao và chờ xử lý tiếp. Phần COD của `LG-330-1/v2` đã đáp ứng **800.000 đồng**, còn phải thu của phần này bằng **0**; phần hàng còn lại vẫn có **400.000 đồng** theo chỉ dẫn, không bị xóa. Trách nhiệm tiền mặt không tăng vì tiền vào kênh điện tử. Ba tiêu chí mẫu: (a) Given v2 cho phép giao A và đã xác nhận 800.000 cùng bằng chứng trao A, When chốt lần giao, Then ghi hoàn tất phần A và vận đơn giao một phần; (b) Given B chưa trao, When quét mã B để kiểm tra, Then chỉ lưu sự kiện quét, không tạo bằng chứng đã giao B; (c) Given còn B và nghĩa vụ còn lại 400.000, When mở lần giao tiếp theo theo chỉ dẫn hiện hành, Then số phải thu bắt đầu từ 400.000 trừ thanh toán hợp lệ liên quan, không tạo lại 1.200.000. Các điều kiện này ngăn việc đánh đồng số kiện với tỷ lệ COD hoặc giao một phần với trả thiếu.
4. **Bài 4:**
   - **Yêu cầu 1:** Sau bước 2, chỉ 400.000 đồng tiền mặt được công nhận; còn phải thu **500.000 đồng**. Chưa đủ điều kiện hoàn tất theo chính sách đề bài vì ảnh giao dịch không thay thế xác nhận tiền về.
   - **Yêu cầu 2:** Bước 3 không tạo giao dịch tiền mặt mới vì là cùng sự kiện được gửi lại. Thông báo điện tử lặp cũng không tạo thêm 500.000 đồng. Đây là thử lại, không phải hai lần phát sinh tiền.
   - **Yêu cầu 3:** Khi khoản chuyển đã được xác nhận, tổng phân bổ là **900.000 đồng**, gồm 400.000 tiền mặt và 500.000 chuyển khoản. Đủ bằng chứng trao hai kiện thì có thể hoàn tất lần giao. Tiền mặt phải nộp là **400.000 đồng**; thực nộp 390.000 nên **thiếu tại bàn giao 10.000 đồng**. Không ghi người nhận còn nợ 10.000 chỉ để khớp số thực nộp, vì nghĩa vụ của họ đã được đáp ứng.
   - **Yêu cầu 4:** Đối chiếu mã sự kiện thu tiền mặt, hồ sơ xác nhận và phân bổ chuyển khoản, bằng chứng giao hai kiện, bảng kê cùng biên nhận kiểm đếm và người nhận bàn giao. Nhật ký quét giúp nhận diện kiện và thao tác lặp, nhưng tự nó không chứng minh tiền đã thu hay đã nộp. Chuỗi hồ sơ này tách được sai ở thu ban đầu với thiếu khi chuyển trách nhiệm tiền nội bộ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể dùng mã vận đơn làm mã duy nhất cho mọi giao dịch thanh toán?
2. Giao một phần hàng, nhận một phần tiền và kết hợp phương thức khác nhau ở điểm nào?
3. Nguồn tin cậy xác nhận đã nhận tiền nhưng thiếu tham chiếu vận đơn: có được tự phân bổ vào màn hình đang mở không? Vì sao?
4. Thông báo “chờ xử lý” đến sau “thành công” khác gì sự kiện đảo tiền hợp lệ đến sau thành công?
5. Vì sao cần giữ cả thời điểm phát sinh thực tế và thời điểm hệ thống nhận sự kiện khi thiết bị ngoại tuyến?
6. Bảng kê đã được tạo có đủ chứng minh trách nhiệm giữ tiền mặt đã chuyển sang bộ phận nhận không? Cần thêm gì?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. **Câu 1:** Một vận đơn có thể có nhiều lần giao, nhiều khoản thu khác phương thức, tiền đến muộn hoặc hoàn tiền. Mỗi giao dịch cần mã riêng và tham chiếu nguồn tương ứng; mã vận đơn chỉ là liên kết nghiệp vụ, nếu dùng làm khóa duy nhất sẽ ghi đè hoặc bỏ mất giao dịch thật.
2. **Câu 2:** Giao một phần xác định phần hàng đã trao và COD tương ứng được duyệt; nhận một phần tiền chỉ cho biết nghĩa vụ mới được đáp ứng một phần; kết hợp phương thức chia việc thanh toán giữa nhiều kênh. Ba quyền phải chốt riêng, vì cho phép kết hợp hay nhận trước một phần tiền không tự cho phép giao thiếu hàng hoặc giao khi còn nợ.
3. **Câu 3:** Không. Ghi nhận dòng tiền là tiền chưa phân bổ và đưa vào tra soát, xác minh liên kết bằng nguồn được phép. Màn hình đang mở không phải bằng chứng khoản tiền thuộc vận đơn đó; tự gắn có thể tất toán nhầm nghĩa vụ khác.
4. **Câu 4:** Thông báo chờ cũ không tự kéo lùi thành công của cùng giao dịch; cần xét thứ tự và hiệu lực sự kiện. Đảo tiền hợp lệ là nghiệp vụ mới làm thay đổi tiền/khả năng phân bổ, nên phải ghi nhận có liên kết và đánh giá khoản cần xử lý thay vì loại như thông báo lặp.
5. **Câu 5:** Hai mốc cho biết tiền được thu theo hoàn cảnh/phiên bản nào và bản ghi đến hệ thống lúc nào. Nhờ đó có thể giải thích đồng bộ muộn, so với thời điểm điều chỉnh COD và kỳ bảng kê; chỉ dùng giờ tiếp nhận sẽ che mất xung đột hoặc xếp sai kỳ.
6. **Câu 6:** Chưa đủ. Bảng kê là danh sách dự kiến, cần số thực nhận, kết quả kiểm đếm được bên nhận chấp nhận, người giao/nhận và thời điểm chuyển trách nhiệm theo quy trình. Nếu có thiếu/thừa phải lưu chênh lệch; không giảm trách nhiệm chỉ vì người giao bấm đã nộp.

</details>

## Checklist nghiệm thu

- [ ] Mỗi khoản thu tra ngược được đúng nghĩa vụ COD, phiên bản, vận đơn và lần giao; quét nhiều kiện không nhân số phải thu.
- [ ] Màn hình và yêu cầu thanh toán hiển thị cùng số tiền hàng, phí, trả trước và tổng phải thu đã được duyệt.
- [ ] Ma trận phương thức chặn kênh không hỗ trợ và tài khoản nhận chưa được phê duyệt, kể cả khi kênh chính bị lỗi.
- [ ] Thu tiền mặt tính đúng thu ròng sau trả lại; phần tăng trách nhiệm tiền mặt khớp khoản thực giữ, không khớp máy móc tiền khách đưa.
- [ ] Chuyển khoản còn chờ hoặc chỉ có ảnh không được phân bổ như thành công; tiền thiếu tham chiếu đi vào tra soát.
- [ ] Gửi lại cùng sự kiện không tăng tiền hai lần; cùng mã khác số tiền/nghĩa vụ tạo xung đột thay vì ghi đè.
- [ ] Bằng chứng giao đến trước tiền và thông báo chờ đến sau thành công đều không tự suy diễn hoặc kéo lùi sai trạng thái; đảo tiền hợp lệ có luồng riêng.
- [ ] Ca mất kết nối giữ mã sự kiện, hai mốc thời gian và phiên bản COD; đồng bộ muộn phát hiện điều chỉnh mới và có người xử lý xung đột.
- [ ] Giao một phần cần phê duyệt, chỉ rõ kiện đã trao, COD phần giao và nghĩa vụ phần còn lại; lần giao sau không thu lại toàn bộ số cũ.
- [ ] Bảng kê tách tiền mặt với điện tử; chỉ giảm trách nhiệm theo số bên nhận chấp nhận và không trừ lặp khi đối soát.
- [ ] Thiếu/thừa bàn giao hoặc tiền đến sau đổi phương thức giữ nguyên giao dịch gốc, có hồ sơ chênh lệch, thẩm quyền và kết quả xử lý; không thu lại khách sai nghĩa vụ.
- [ ] Quyền xem chứng từ/tài khoản và quyền xác nhận thủ công, điều chỉnh, hoàn tiền được kiểm thử riêng; lịch sử thao tác truy được người thực hiện.

## Kết luận

Phân tích phương thức thu COD là xác định cách một khoản tiền được yêu cầu, nhận, xác minh, phân bổ và bàn giao. Thiết kế tốt không chỉ trả lời “khách trả bằng gì” mà còn cho biết “đã có bằng chứng nào, ai đang chịu trách nhiệm và điều kiện nào cho phép bước tiếp theo”. Luôn giữ độc lập các dấu vết của hàng hóa, lần giao, thanh toán và bàn giao tiền; chỉ liên kết chúng bằng các quy tắc chuyển trạng thái rõ ràng, có thể nghiệm thu.

## Tài liệu tham khảo

- [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện chuỗi cung ứng để phân biệt hàng nào, ở đâu, khi nào và trong bối cảnh nghiệp vụ nào; hỗ trợ thiết kế dấu vết quét/bàn giao, không coi sự kiện quét là bằng chứng thanh toán.
- [Ngân hàng Nhà nước Việt Nam](https://www.sbv.gov.vn/): Tra cứu văn bản và hướng dẫn chính thức về hoạt động thanh toán, dịch vụ trung gian thanh toán và kênh được phép trước khi chốt ma trận thu COD cho dịch vụ tại Việt Nam. Không dùng ví dụ giả định trong bài thay cho việc xác minh quy định áp dụng.
- [EMVCo — EMV QR Codes](https://www.emvco.com/emv-technologies/qr-codes/): Tra cứu phạm vi và đặc tả QR thanh toán để phân biệt mã khởi tạo yêu cầu với kết quả thanh toán; việc quét được mã không tự chứng minh tài khoản dịch vụ đã nhận tiền.
- [PCI Security Standards Council — Document Library](https://www.pcisecuritystandards.org/document_library/): Tra cứu PCI DSS khi dịch vụ thực sự hỗ trợ kênh thẻ; dùng để rà soát yêu cầu bảo vệ dữ liệu thanh toán, không suy rộng thành mọi COD đều có thể nhận thẻ.
