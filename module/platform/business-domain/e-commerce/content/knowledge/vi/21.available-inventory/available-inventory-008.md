# Phân tích nhận đơn vượt tồn theo chính sách đặt trước hoặc chờ hàng

> **Trọng tâm bài học:** Xác định phần hàng được nhận theo tồn sẵn, quyền nguồn tương lai hoặc hạn mức đặt trước và điều kiện khách phải xác nhận trước khi cam kết. **Nguyên tắc cốt lõi:** Nhận chờ không tạo thêm hàng vật lý; phải bảo vệ từng quyền, lịch và số tiền đã chốt, kể cả khi nguồn chậm, khách hủy hoặc yêu cầu được gửi lại.

## Mục tiêu học tập

- Phân biệt đơn đặt trước, đơn chờ bổ sung, đăng ký báo hàng và lỗi bán vượt bằng quyền mà khách thực sự được nhận.
- Tính lượng còn được nhận từ hạn mức, nguồn và nghĩa vụ theo thời gian mà không dùng hai lần cùng một phần cung.
- Thiết kế cửa xác nhận cho đơn hỗn hợp hàng sẵn và hàng chờ, lưu đủ giá, lịch, phí và lựa chọn của khách.
- Đối chiếu chuyển quyền tương lai sang hàng thực, hủy một phần và khoản hoàn theo phân bổ ưu đãi gốc.
- Viết tiêu chí nghiệm thu cho lượt cuối, nguồn thiếu, tiền đến muộn và gửi lại mà không nhân đôi hàng, mã hoặc tiền.

## 1. Nhận nhiều hơn hàng đang có không đồng nghĩa được hứa nhiều hơn khả năng thực hiện

Một cửa hàng có thể đang không còn bình giữ nhiệt trong kho nhưng vẫn nhận đặt trước một đợt sản phẩm mới. Cửa hàng khác đã bán mẫu áo thường xuyên, vừa hết một số cỡ và cho khách chờ đợt nhập tiếp theo. Cả hai đều có thể tạo đơn khi tồn khả dụng hiện tại bằng không, nhưng căn cứ nhận đơn, lời hứa giao hàng và cách xử lý khi nguồn hàng thay đổi không giống nhau.

Câu hỏi phân tích nghiệp vụ không phải chỉ là “có bật bán âm không?”. Câu hỏi cần trả lời là:

> Với mã hàng, số lượng, nguồn cung và cam kết nào, cửa hàng được nhận thêm bao nhiêu; khách phải xác nhận điều gì; hàng, ưu đãi và tiền được bảo vệ như thế nào nếu không thực hiện được?

Trong bài này, **nhận đơn vượt tồn hiện tại** nghĩa là số lượng cửa hàng chấp nhận chưa thể được đáp ứng hoàn toàn bằng hàng đủ điều kiện bán đang có ngay. Nó không mặc nhiên nghĩa là nhận vượt mọi nguồn cung tương lai hoặc không có giới hạn. Một chính sách nhận chờ vẫn cần hạn mức, điều kiện, bằng chứng và nghĩa vụ xử lý thiếu hàng.

Các con số, mã hàng, mốc ngày và chính sách trong bài là dữ liệu học tập giả định. Không coi thời hạn hoặc phương thức thu tiền của ví dụ là quy tắc chung cho mọi doanh nghiệp.

Bài tập trung vào hành vi giỏ hàng, dòng đơn, quyền nhận hàng, ưu đãi và tiền. Việc dự báo mua hàng, quy hoạch sản xuất hay hạch toán doanh thu chi tiết nằm ngoài phạm vi; chỉ xét chúng khi tạo căn cứ để nhận hoặc từ chối một cam kết thương mại.

## 2. Tách đặt trước, chờ hàng, đăng ký quan tâm và lỗi bán vượt

### 2.1. Bốn hình thức dễ bị đặt chung một nhãn

| Hình thức | Căn cứ nhận | Khách đã có cam kết mua được cửa hàng chấp nhận chưa? | Điều cần nói rõ |
| :--- | :--- | :--- | :--- |
| Có hàng sẵn | Hàng đủ điều kiện và quyền cấp phát hiện tại | Có, khi đạt cửa chấp nhận đã định nghĩa | Lượng được giữ, thời hạn giữ, điều kiện giao |
| Đặt trước một đợt bán | Sản phẩm hoặc đợt phát hành được mở nhận trước, có chính sách và hạn mức | Có thể có; phải nêu rõ lúc nào chỉ là đăng ký, lúc nào là đơn được chấp nhận | Đợt, cửa nhận, hạn mức, mốc dự kiến, giá và cách thu tiền |
| Chờ hàng bổ sung | Mặt hàng đang kinh doanh nhưng lượng hiện có không đủ; nhận chờ theo nguồn hoặc hạn mức | Có nếu cửa hàng đã chấp nhận nghĩa vụ giao theo điều kiện đã công bố | Phần thiếu, căn cứ bổ sung, thứ tự phục vụ, giới hạn chờ |
| Đăng ký báo có hàng | Thu nhu cầu hoặc thông tin liên hệ | Không tự tạo quyền được giao, giữ hàng, giữ giá hay giữ mã | Đây là thông báo quan tâm; khi có hàng khách còn phải xác nhận mua |

Một sản phẩm có thể vừa có một phần hàng sẵn, vừa có lượng chờ bổ sung. Một mặt hàng đặt trước cũng có thể đã nhận đủ hạn mức dù chưa có chiếc nào trong kho. Do đó, không suy ra hình thức chỉ từ số tồn `0` hoặc `-3`.

Trong nhiều hệ thống, tên `preorder`, `backorder`, `continue selling` hoặc `oversell` có nghĩa và phạm vi cấu hình khác nhau. Người phân tích phải mô tả hợp đồng hành vi trước, rồi mới ánh xạ sang trường hoặc chức năng nền tảng. Không lấy tên một công tắc làm toàn bộ đặc tả.

### 2.2. Lỗi bán vượt khác chính sách bán trước có kiểm soát

Giả sử tồn khả dụng của cỡ M là 1. Hai người cùng được thông báo “có sẵn, giao ngay” và hai đơn cùng được chấp nhận cho chiếc cuối. Đây là lỗi nếu chính sách không cho nhận chờ hoặc chưa có khách nào đồng ý chờ.

Ngược lại, người thứ nhất nhận quyền với chiếc có sẵn; người thứ hai được đề nghị rõ “chờ đợt nhập dự kiến ngày D5”, đồng ý điều kiện đó và chỉ được chấp nhận sau khi có hạn mức chờ hợp lệ. Khi ấy có hai cam kết khác loại, không phải hai quyền cùng chiếm một chiếc hiện tại.

**Không được chữa lỗi bán vượt bằng cách tự đổi đơn giao ngay thành đơn chờ.** Cửa hàng phải ghi nhận sai lệch và xử lý theo chính sách, kể cả việc xin khách chấp thuận một phương án mới. Gắn nhãn chờ sau khi nhận tiền không làm cho lời hứa ban đầu trở thành đúng.

### 2.3. Các chiều độc lập cần giữ

Đặt trước hay chờ hàng là hình thức đáp ứng, không phải trạng thái thanh toán. Những tổ hợp sau đều có thể hợp lệ nếu chính sách cho phép:

- Đặt trước, chưa đến hạn thu tiền, đang chờ đợt phát hành.
- Đặt trước, đã thu đủ, nguồn hàng đến chậm.
- Chờ hàng, đã đặt cọc, còn phải thu phần còn lại.
- Có hàng sẵn, chưa thu nhưng đủ điều kiện chấp nhận theo nhánh COD.
- Một đơn vừa có phần đã giao, phần chờ bổ sung và một hồ sơ hoàn tiền.

Một nhãn đầu đơn như “đặt trước” không thay thế được dữ liệu theo dòng, số lượng và lịch đáp ứng.

## 3. Chốt hợp đồng nhận chờ trước khi thiết kế nút mua

### 3.1. Bộ quyết định chính sách tối thiểu

| Nhóm quyết định | Câu hỏi phải được chốt | Ví dụ quy tắc có thể kiểm chứng |
| :--- | :--- | :--- |
| Phạm vi | Mã hàng, biến thể, kho, kênh, vùng giao nào được nhận? | Chỉ cỡ M của áo A ở kênh trực tuyến được nhận chờ |
| Căn cứ cung | Có đợt nhập, lệnh sản xuất hay chỉ hạn mức rủi ro? | Chỉ nhận theo lịch nhập được xác nhận hoặc hạn mức chưa có lịch riêng |
| Lượng nhận | Giới hạn theo mã, đợt, khách và toàn chiến dịch là bao nhiêu? | Đợt P10 nhận tối đa 10 đơn vị, mỗi khách tối đa 2 |
| Mốc cam kết | Ngày sẵn hàng hay ngày giao khách; cố định hay khoảng dự kiến? | D5 là ngày dự kiến sẵn tại kho, không phải bảo đảm khách nhận trong D5 |
| Thu tiền | Không thu, giữ quyền thu, đặt cọc hay thu đủ? | Chỉ thu đủ sau khi cửa chấp nhận và quyền nguồn đã chốt |
| Giá và ưu đãi | Chốt giá khi nào; có áp dụng ưu đãi cùng hàng sẵn không? | Giữ phân bổ giảm của phiên bản đơn được khách xác nhận |
| Hủy và chờ | Ai được hủy, giới hạn chờ bao lâu, có gia hạn cần đồng ý không? | Chậm ngoài khoảng đã chấp nhận thì cung cấp lựa chọn tiếp tục hoặc hủy phần chưa giao |
| Chia giao | Có giao hàng sẵn trước không; phí nào khách phải trả? | Chia hai lần nhưng giữ một phí đã xác nhận, không tự thu thêm |
| Ưu tiên | Xếp quyền theo điều kiện nào? | Theo thứ tự cam kết đủ điều kiện được chấp nhận, không theo thời điểm tải trang |
| Ngoại lệ | Khi nguồn giảm, mất lịch hoặc tiền đến muộn thì làm gì? | Chặn nhận thêm; giữ vết cam kết cũ; lập phương án xử lý từng dòng |

Mỗi lựa chọn có thể khác ví dụ, nhưng phải có đầu ra rõ. “Theo tình hình thực tế” chưa đủ để lập tiêu chí nghiệm thu vì hai nhân viên có thể đưa ra hai quyết định trái nhau.

### 3.2. Cửa nhận phải tách khỏi cửa giao

Một dòng được chấp nhận chờ có nghĩa cửa hàng đã nhận nghĩa vụ theo điều kiện đã xác nhận. Nó chưa chứng minh hàng đã về, đã kiểm tra đạt hay được phép bàn giao.

Nên tách ít nhất ba cửa:

1. **Cửa đủ điều kiện đề nghị:** giỏ có thể được cung cấp phương án chờ dựa trên chính sách và dữ liệu còn hiệu lực.
2. **Cửa chấp nhận:** kiểm tra lại lượng, phiên bản giá, điều kiện khách đồng ý và quyền hạn mức; chốt đúng một cam kết cho lần xác nhận.
3. **Cửa thực hiện:** hàng thực sự đến và đủ điều kiện; quyền đã nhận được chuyển sang cấp phát hàng thật; tiền đạt điều kiện xuất/giao.

Một khách có thể vượt cửa thứ nhất nhưng trượt cửa thứ hai do người khác lấy lượt cuối. Việc trang sản phẩm từng hiển thị “còn nhận đặt trước” không bảo đảm quyền sau này nếu chưa có cam kết theo chính sách.

```mermaid
flowchart TD
    A["Khách chọn lượng và phương án đáp ứng"] --> B["Kiểm tra nguồn, hạn mức và cam kết trước"]
    B --> C{"Còn quyền phù hợp bản khách xác nhận?"}
    C -- Không --> D["Trả phương án mới hoặc từ chối, không hứa ngầm"]
    C -- Có --> E["Chốt một cam kết và quyền cho từng phần dòng"]
    E --> F["Ghi giá, lịch, phí và thu theo chính sách"]
    E --> G{"Phần dòng dựa vào nguồn tương lai?"}
    G -- Không --> H["Cấp phát hàng thực đủ điều kiện"]
    G -- Có --> I["Theo dõi nguồn và quyền đang chờ"]
    I --> J{"Hàng về đạt và đến lượt phục vụ?"}
    J -- Có --> K["Chuyển cùng quyền sang cấp phát thực"]
    K --> H
    J -- Không --> L["Giữ nghĩa vụ, xử lý chậm hoặc thiếu theo chính sách"]
    L --> M{"Khách chọn hủy hợp lệ?"}
    M -- Có --> N["Đóng đúng phần quyền và xử lý tiền đã thu"]
    M -- Không --> I
    H --> O["Kiểm tra điều kiện tiền và thực hiện giao"]
```

Đường quay lại theo dõi nguồn không cho phép chờ vô hạn: vẫn chịu hạn chờ và quyết định xử lý đã thỏa thuận. Nhánh hủy giải phóng quyền tương lai, không cộng hàng chưa về vào tồn vật lý; ở mọi nhánh, bản gửi lại chỉ tham chiếu kết quả của cùng hành động thay vì tạo thêm quyền.

### 3.3. Hợp đồng khách đã đồng ý phải lưu được theo lịch sử

Dữ liệu nên chứng minh khách chấp nhận phiên bản nào của:

- Mã, biến thể, số lượng và hình thức đáp ứng từng phần.
- Mốc hoặc khoảng sẵn hàng, căn cứ dự kiến và mức chắc chắn đã công bố.
- Giá, thành phần tiền, phân bổ ưu đãi và tổng phải trả.
- Quy tắc thu tiền, phần đã thu, phần đến hạn sau.
- Giao chung hoặc giao tách, phí tương ứng.
- Điều kiện đổi phương án, hủy, hoàn và giới hạn chờ của chính đơn đó.

Không chỉ giữ đường dẫn đến trang chính sách hiện hành vì nội dung trang có thể được sửa. Khi có thay đổi được chấp thuận, lưu phiên bản điều chỉnh và quan hệ với cam kết gốc; không sửa ngầm dữ kiện cũ.

## 4. Tính lượng còn được nhận theo nguồn và theo thời gian

### 4.1. Tồn hiện tại là một nguồn, không phải toàn bộ năng lực hứa giao

Khi chỉ bán hàng sẵn, một công thức có thể là:

```text
A_now = hàng hiện có đủ điều kiện
        - quyền giữ/cấp phát chưa xuất còn hiệu lực
        - mức bảo vệ chưa được phép dùng
```

Công thức chỉ đúng khi các tập được định nghĩa không chồng lấn và ở cùng mã, kho, thời điểm. Nếu số “khả dụng” từ nguồn đã trừ giữ chỗ thì không trừ lần nữa.

Nhận hàng tương lai bổ sung một câu hỏi khác: **đến mốc t, còn phần nguồn chắc chắn nào chưa bị cam kết trước sử dụng?** Một mô hình đơn giản theo thời gian là:

```text
Dư địa(t) = nguồn đủ điều kiện tích lũy đến t
            - nghĩa vụ đã chấp nhận phải đáp ứng đến t
            - mức bảo vệ áp dụng đến t
```

Đây là mô hình nghiệp vụ để lý giải, không phải khẳng định mọi hệ thống dùng đúng một công thức. Phải nêu rõ nguồn nào được tính và trạng thái nào của nguồn được chấp nhận. Kế hoạch mua chưa được xác nhận không tự có cùng độ chắc chắn với hàng đã nhận và kiểm tra đạt.

### 4.2. Không chỉ kiểm tra một mốc đẹp nhất

Xét nguồn và nhu cầu của một mã hàng, sau khi đã loại các nghĩa vụ ngoài phạm vi:

| Mốc | Nguồn đủ điều kiện tích lũy | Nghĩa vụ đã chấp nhận tích lũy | Mức bảo vệ | Dư địa trước đơn mới |
| :--- | ---: | ---: | ---: | ---: |
| D3 | 3 | 2 | 1 | 0 |
| D6 | 8 | 4 | 1 | 3 |
| D10 | 8 | 7 | 1 | 0 |

Có 3 đơn vị dư tại D6 không có nghĩa luôn nhận thêm 3 đơn giao D6 mà không xử lý gì khác. Nếu bảy nghĩa vụ đến D10 đã được bảo vệ bằng cùng tám nguồn đó, thêm đơn mới sẽ lấy nguồn cần cho cam kết D10. Phải xét các cửa tương lai liên quan hoặc chỉ rõ nguồn dư nào chưa được dành cho ai.

Nếu không có nguồn bổ sung, không tái phân bổ có thẩm quyền và không thay đổi mức bảo vệ, lượng nhận thêm cho đơn mới trong ví dụ là 0. Một phương án nhận 3 chỉ hợp lệ nếu đồng thời giải thích được cách giữ các cam kết D10, không chỉ nhìn vào khoảng tạm dư D6.

Với dữ liệu rời rạc phức tạp, có thể dùng bảng cấp phát nguồn–nghĩa vụ thay cho công thức tích lũy. Điều kiện cốt lõi không đổi: **một phần nguồn không được hứa độc lập cho hai cam kết còn hiệu lực.**

### 4.3. Hạn mức đợt đặt trước là một lớp kiểm soát khác

Ví dụ đợt bình P10 công bố nhận tối đa 10 chiếc. Đã có 8 quyền nhận được chấp nhận và không có lượt tạm giữ khác:

```text
Lượng còn được nhận của đợt = 10 - 8 = 2
```

Nếu một khách tạm giữ thêm 1 lượt còn hiệu lực, lượng còn được đề nghị cho khách khác chỉ còn 1. Lượt tạm giữ và cam kết đã chấp nhận cần phân biệt, nhưng đều có thể chiếm dư địa tùy chính sách.

Hạn mức bán không chứng minh nhà cung cấp chắc chắn giao đủ. Nó chỉ là giới hạn cửa hàng cho phép nhận theo căn cứ và mức rủi ro đã duyệt. Do đó cần kiểm tra đồng thời:

- Giới hạn đợt và phần còn lại.
- Nguồn hoặc mức nhận rủi ro được phép.
- Giới hạn khách, vùng và kênh.
- Khoảng thời gian nhận, mốc đóng đợt.
- Các cam kết trước đang dùng cùng nguồn.

Lượng cho phép là kết quả thỏa tất cả ràng buộc, không phải lấy giá trị lớn nhất trong các nguồn dữ liệu.

### 4.4. Nhận chờ khi chưa có lịch chắc chắn

Một doanh nghiệp có thể cho phép nhận chờ theo hạn mức rủi ro dù chưa xác nhận ngày bổ sung. Đặc tả phải gọi đúng bản chất:

- Không trình bày “sẽ giao ngày D5” nếu chưa có căn cứ.
- Có lượng tối đa và thẩm quyền mở/đóng nhận.
- Có cách giải thích “chưa xác định ngày” trước khi khách xác nhận.
- Có hạn chờ, cơ chế kiểm tra lại và lựa chọn xử lý phù hợp.
- Có giới hạn tiền được phép thu và quy trình khi không đáp ứng.

Không có lịch chắc chắn không bắt buộc mọi doanh nghiệp phải từ chối, nhưng cũng không cho phép hệ thống tự nhận vô hạn. Nếu chính sách chưa chốt các điều kiện trên, đầu ra hợp lý là chưa mở nhận, thay vì để nhân viên đoán.

## 5. Mô hình quyền theo dòng: hàng sẵn, nguồn tương lai và nhu cầu chưa được nhận

### 5.1. Đừng dùng tồn âm làm danh sách chờ

Một số tổng `stock = -8` không cho biết:

- Tám chiếc thuộc đơn nào, đã chấp nhận hay chỉ nằm trong giỏ.
- Khách nào đồng ý chờ và đồng ý tới khi nào.
- Chiếc nào có nguồn ngày D5, chiếc nào chỉ theo hạn mức chưa có lịch.
- Thứ tự phục vụ được xác lập bởi sự kiện nào.
- Phần nào đã hủy, đang được hoàn hoặc cần đổi phương án.

Có thể nền tảng sử dụng số âm trong cách lưu riêng, nhưng phân tích nghiệp vụ vẫn cần các quan hệ trên. Không lấy số âm làm bằng chứng đủ để trả lời quyền từng khách.

### 5.2. Tách các đối tượng có ý nghĩa

| Đối tượng | Vai trò | Không thay thế cho |
| :--- | :--- | :--- |
| Lần xác nhận mua | Nhận diện một ý định khách xác nhận cùng dữ kiện | Từng lần gửi lại qua mạng |
| Dòng đơn gốc | Giữ mã, lượng và giá đã được chấp nhận | Nhóm giao hoặc đợt nhập |
| Phần đáp ứng | Chia lượng dòng theo hàng sẵn/chờ/đặt trước | Một đơn bán mới độc lập |
| Quyền nguồn tương lai | Bảo vệ lượng từ đợt hoặc hạn mức đã được nhận | Hàng vật lý đã có trong kho |
| Cấp phát hàng thực | Gắn lượng thực đủ điều kiện với nghĩa vụ phải giao | Quyền dự kiến chưa chuyển đổi |
| Phiên bản cam kết | Giải thích lịch và điều kiện khách đã chấp thuận | Trạng thái mới nhất không có lịch sử |
| Quyết định hủy phần | Giảm nghĩa vụ giao đúng lượng theo chính sách | Sự kiện hoàn tiền đã thành công |
| Nghĩa vụ hoàn và lần thử hoàn | Theo dõi quyền tiền và kết quả xử lý | Trạng thái nguồn hàng hoặc tồn bán |

Một dòng áo số lượng 2 có thể có hai phần đáp ứng: 1 chiếc sẵn và 1 chiếc chờ. Tổng lượng hai phần vẫn là 2, không phải tạo thêm dòng bán làm tổng lượng thành 3 hoặc phát sinh hai lần giảm giá.

### 5.3. Bất biến lượng và quyền cần giữ

Theo một dòng đã chấp nhận, có thể dùng các tập không chồng lấn sau:

```text
Q_accepted = Q_cancelled_before_dispatch
             + Q_dispatched_history
             + Q_open_not_dispatched
```

Trong phần mở chưa xuất, nếu mô hình đã chia đầy đủ:

```text
Q_open_not_dispatched = Q_allocated_physical
                       + Q_future_entitled
                       + Q_exception_unassigned
```

Các phương trình là cách quy ước cho bài; phải giữ cùng định nghĩa khi dùng. `Q_exception_unassigned` cho biết cửa hàng còn nghĩa vụ nhưng quyền nguồn bị thiếu hoặc cần xử lý. Không biến phần ngoại lệ thành lượng hàng sẵn bằng cách đổi nhãn.

Hàng khách trả sau giao không làm giảm `Q_dispatched_history`; giữ lịch sử đã giao và theo dõi nhận trả, kiểm tra, nhập bán lại riêng. Tương tự, hủy phần chưa xuất có thể giải phóng quyền tương lai, nhưng không làm tăng hàng vật lý hiện tại.

### 5.4. Chuyển quyền khi hàng về phải bảo toàn nghĩa vụ

Giả sử một chiếc áo của O-2188 đang có quyền chờ theo đợt I5. Khi hàng thực sự về đủ điều kiện:

1. Xác minh mã, lượng, kho và chất lượng của hàng nhận.
2. Xác định quyền nào đủ điều kiện được phục vụ theo thứ tự đã định.
3. Chuyển 1 quyền tương lai sang 1 cấp phát hàng thực cho cùng phần nghĩa vụ.
4. Đánh dấu phần quyền cũ đã được chuyển, không còn chiếm song song.
5. Kiểm tra điều kiện tiền và giao trước khi cho thực hiện.

Trước chuyển có 1 quyền tương lai; sau chuyển có 1 cấp phát vật lý. Không có thời điểm nghiệp vụ hợp lệ mà cùng một nghĩa vụ được đếm là hai quyền độc lập.

## 6. Giỏ hàng và bước xác nhận phải nói rõ từng phương án

### 6.1. Đề nghị ở giỏ chưa phải cam kết cuối

Với khách mua 2 áo trong khi chỉ còn 1 chiếc sẵn, giỏ có thể hiển thị:

| Phương án | Lượng | Cách trình bày |
| :--- | ---: | :--- |
| Nhận phần sẵn | 1 | Có thể giao theo lịch hàng sẵn nếu giữ được tại xác nhận |
| Nhận thêm phần chờ | 1 | Dự kiến sẵn tại kho D5; phải có quyền nguồn còn lại |
| Giảm số lượng | Còn 1 | Tổng tiền và điều kiện ưu đãi được tính lại trước xác nhận |
| Không tiếp tục | 0 | Không tạo nghĩa vụ hoặc khoản thu của một đơn được chấp nhận |

Khách cần biết lựa chọn nào đang được chọn. Không dùng hộp kiểm được giấu trong ghi chú hoặc chỉ hiện trạng thái chờ sau khi bấm thanh toán.

Nếu khách đổi từ 2 xuống 1 trước khi chấp nhận, hệ thống phải báo lại giá và điều kiện ưu đãi của giỏ mới. Không dùng tổng cũ nếu nó phụ thuộc số lượng. Sau chấp nhận, hủy một phần áp dụng chính sách điều chỉnh/hoàn của đơn đã chốt, không tự quay lại công cụ giá hiện tại.

### 6.2. Những thay đổi buộc phải xác nhận lại

Cần có kết quả rõ khi tại thời điểm chốt xuất hiện một trong các thay đổi:

- Hết lượng có sẵn, chỉ còn phương án chờ.
- Mốc sẵn hàng đổi từ D5 sang D9 hoặc từ có lịch sang chưa rõ lịch.
- Phải tách giao hoặc đổi điểm nhận, làm đổi phí/cam kết.
- Không còn quyền dùng ưu đãi cuối, làm đổi tổng tiền.
- Nguồn hàng chỉ đủ một phần số lượng khách yêu cầu.
- Điều kiện đặt cọc hoặc thời điểm thu số còn lại thay đổi.

Nguyên tắc là không chấp nhận một hợp đồng khác với bản khách đã xác nhận. Có thể trả đề nghị mới, cho khách sửa giỏ, hoặc từ chối theo chính sách. Không lấy việc khách từng đồng ý mua sản phẩm làm sự đồng ý cho mọi thay đổi lịch, tiền và số lượng.

### 6.3. Đơn hỗn hợp cần quyết định giao chung hay giao tách

Một đơn có áo sẵn, áo chờ và bình đặt trước có thể được xử lý theo nhiều mô hình:

| Chính sách | Điều phải giữ | Rủi ro nếu chỉ dùng một ngày ở đầu đơn |
| :--- | :--- | :--- |
| Giao chung khi tất cả đủ | Quyền hàng sẵn có được giữ lâu không; thời điểm toàn đơn đủ | Khách tưởng phần sẵn sẽ đi ngay |
| Giao phần sẵn trước | Lượng từng kiện, một hay nhiều phí, quyền phần còn lại | Phí bị nhân theo số kiện hoặc chờ hàng bị coi là đã giao |
| Khách chọn từng nhóm | Phiên bản lựa chọn, phí và mốc từng nhóm | Thay nhóm làm mất giá và phân bổ gốc |
| Không hỗ trợ trộn | Kết quả tách giỏ hoặc yêu cầu xác nhận riêng | Tự tạo nhiều đơn/thu tiền khi khách chỉ xác nhận một lần |

Tách giao là tổ chức thực hiện, không mặc nhiên là thêm giao dịch mua. Nếu hệ thống phải tách đơn thật, phải đặc tả quan hệ đơn gốc/đơn con, tổng tiền, ưu đãi và chống lặp để không thu hoặc giữ hai lần.

## 7. Thanh toán và ưu đãi không được giải quyết bằng một trạng thái chờ

### 7.1. Bốn mô hình thu tiền cần phân tích riêng

| Mô hình | Điều cần có trong đặc tả | Sai lầm cần tránh |
| :--- | :--- | :--- |
| Chưa thu đến khi sẵn | Khi nào mời trả, hạn thanh toán, giữ quyền trong thời gian đó | Cho rằng đã có tiền vì đơn đã được nhận |
| Giữ quyền thu | Khả năng thực hiện quyền thu đến lúc cần, cách xử lý hết hiệu lực | Coi giữ quyền là tiền đã thu; giả định quyền tồn tại vô thời hạn |
| Đặt cọc | Cọc gắn phần nào, phân bổ, số còn phải trả và cách xử lý khi hủy | Coi số cọc bằng toàn bộ tiền hàng hoặc tự coi mọi cọc đều không hoàn |
| Thu đủ khi chấp nhận | Nguồn thu, quyền hoàn, thông tin chậm hàng và hạn mức xử lý | Coi đã trả tiền là chắc chắn có hàng hoặc tự cấp vượt nguồn |

Bài không chọn một mô hình thu tiền cho mọi cửa hàng. Chính sách phải được chốt cùng điều kiện phương thức thanh toán thực tế. Nếu phương thức không hỗ trợ điều cửa hàng muốn hứa, cần thay luồng hoặc giới hạn lựa chọn, không ghi một lời hứa mà hệ thống không thực hiện được.

### 7.2. Phân biệt giá trị hủy với tiền cần hoàn ngay

Giả sử một dòng thực trả đã chốt 300.000 đồng. Khách mới nộp 60.000 và chưa có khoản thu khác. Nếu hủy toàn bộ theo chính sách hoàn khoản đã thu, nghĩa vụ phải trả được xóa 300.000 nhưng tiền hoàn không thể mặc nhiên là 300.000.

Một phương án giả định là hoàn 60.000 đã thu và hủy phần 240.000 chưa đến hạn. Điều này cần thể hiện hai tác động riêng. Với đơn có nhiều dòng và một cọc chung, còn phải xác định cách phân bổ cọc; không lấy toàn bộ cọc đơn để hoàn cho mỗi dòng bị hủy.

Tiền có thể hoàn phải đồng thời thỏa quyền lợi được duyệt và nguồn thu hợp lệ còn dư địa. Khoản đang chờ hoàn cũng cần giữ hạn mức để lần gửi lại không tạo thêm lệnh độc lập cho cùng quyền.

### 7.3. Ưu đãi đã chốt và ưu đãi cho lần mua mới

Với đơn được nhận ngày D0 và giao ngày D10, giá danh mục hoặc chương trình khuyến mãi ngày D10 không tự thay thế giá đã chấp nhận.

Cần chốt rõ:

- Lượt mã được giữ hoặc dùng tại sự kiện nào.
- Một đơn chờ có được chiếm hạn mức chiến dịch đến lúc giao không.
- Khi hết thời gian giữ tạm nhưng quyết định nhận đơn đã có hiệu lực thì chuyển quyền thế nào.
- Nếu không tạo được đơn, quyền ưu đãi được giải phóng đúng chủ thể và đúng lần nào.
- Hủy một phần giữ phân bổ gốc hay thu hồi ưu đãi theo quy tắc nào đã công bố.
- Hủy xong có phục hồi mã cho khách không và có làm tăng hạn mức toàn chiến dịch không.

Không mặc định “hủy là cộng lại một lượt mã” trong mọi trường hợp. Một mã có thể đã hết thời gian, chỉ được phục hồi một lần hoặc cần một quyền thay thế riêng theo chính sách.

## 8. Ví dụ hoàn chỉnh: một đơn gồm hàng sẵn, chờ bổ sung và đặt trước

### 8.1. Dữ kiện đầu vào và chính sách giả định

Ngày D0, khách xác nhận một giỏ gồm:

| Dòng | Hàng | Lượng | Đơn giá | Thành tiền trước giảm |
| :--- | :--- | ---: | ---: | ---: |
| L1 | Áo A, cỡ M | 2 | 300.000 | 600.000 |
| L2 | Bình B, đợt P10 | 1 | 200.000 | 200.000 |
| Tổng |  | 3 |  | 800.000 |

Giỏ đủ điều kiện nhận giảm 100.000 đồng. Chính sách ca phân bổ theo tỷ lệ giá trị hàng trước giảm, không có thuế tách riêng trong bài:

| Phạm vi | Giá trị trước giảm | Giảm được phân bổ | Giá trị hàng thực trả |
| :--- | ---: | ---: | ---: |
| L1, 2 áo | 600.000 | 75.000 | 525.000 |
| Mỗi áo của L1 | 300.000 | 37.500 | 262.500 |
| L2, 1 bình | 200.000 | 25.000 | 175.000 |
| Tổng hàng | 800.000 | 100.000 | 700.000 |

Phí giao toàn đơn là 30.000, tổng phải trả 730.000. Cửa hàng thu đủ sau khi chấp nhận. Khách đã chọn giao phần sẵn trước; cửa hàng tự tổ chức giao tách nhưng không thu thêm phí. Nếu hủy một phần chưa giao do chậm nguồn, dùng phân bổ gốc, không xét lại điều kiện giảm cho phần còn giữ. Phí 30.000 giữ nguyên nếu vẫn thực hiện giao phần còn lại trong ca này.

Nguồn hàng tại D0:

- Áo A có 1 chiếc đủ điều kiện và chưa bị giữ: có thể cấp phát ngay cho L1 một chiếc.
- Đợt nhập I5 dự kiến sẵn tại kho D5 có 6 chiếc. Đã bảo vệ 4 cho nghĩa vụ khác, giữ mức bảo vệ 1. Không có cam kết tương lai khác dùng phần dư; vì vậy chỉ còn 1 chiếc có thể nhận chờ cho đơn mới.
- Bình B chưa có hàng sẵn. Đợt P10 dự kiến sẵn D10, hạn mức nhận được duyệt 10; đã nhận 8 và không có giữ tạm khác. Còn 2 lượt, nên yêu cầu 1 bình có thể được xét nhận.
- Một khách chỉ được nhận tối đa 2 áo chờ và 2 bình đặt trước; giỏ không vi phạm.

D5, D10 là mốc dự kiến sẵn tại kho. Ngày khách nhận còn phụ thuộc chuẩn bị, điều kiện tiền và hành trình giao đã công bố. Không viết “khách chắc chắn nhận D10” từ dữ kiện này.

### 8.2. Kết quả chấp nhận O-2188

Sau khi kiểm tra lại tại cửa chấp nhận, hệ thống chốt:

| Phần đáp ứng | Thuộc dòng | Lượng | Căn cứ quyền | Cam kết được lưu |
| :--- | :--- | ---: | :--- | :--- |
| F1 | L1 | 1 | Hàng thực tại kho, giữ H-A1 | Giao theo lịch phần hàng sẵn |
| F2 | L1 | 1 | Quyền nguồn I5, mã Q-I5-2188 | Dự kiến sẵn D5 |
| F3 | L2 | 1 | Quyền đợt P10, mã Q-P10-2188 | Dự kiến sẵn D10 |

Sau nhận, phần I5 còn nhận mới bằng 0 theo mức bảo vệ của ca. Đợt P10 đã nhận 9/10, còn 1 lượt. Khách khác không được chiếm cùng chiếc I5 chỉ vì nó chưa nằm trong kho.

Cùng một lần xác nhận PI-2188 được gửi lại hai lần sau khi phản hồi đầu mất. Kết quả là O-2188 cũ, không tạo thêm H-A1, Q-I5-2188, Q-P10-2188, lượt dùng mã hoặc khoản thu mới. Nếu dữ kiện của lần gửi lại đã đổi, trả xung đột hoặc yêu cầu xử lý bản mua mới riêng, không sửa O-2188 ngầm.

Khoản thu C-2188 thành công 730.000 được liên kết với nghĩa vụ tiền của đúng đơn. Trạng thái tài chính là đã thu đủ; trạng thái thực hiện còn một phần sẵn và hai phần chưa có hàng. Không đổi cả đơn thành “sẵn giao” chỉ vì tiền đã đủ.

### 8.3. Giao phần sẵn và xử lý thay đổi lịch

D1, F1 xuất và được giao theo quy trình. Giao chiếc này không giải phóng quyền F2 hoặc F3; cũng không dùng toàn bộ trạng thái L1 là “đã giao đủ” vì còn một áo đang chờ.

D4, nhà cung cấp thông báo I5 đổi dự kiến từ D5 sang D8. Kết quả xử lý cần gồm:

1. Ghi sự kiện thay đổi nguồn và các nghĩa vụ bị ảnh hưởng, trong đó có F2.
2. Đóng hoặc cập nhật cửa nhận thêm theo mức chắc chắn mới; không tiếp tục dùng lịch D5 cũ cho khách mới.
3. Giữ bản cam kết D5 ban đầu trong lịch sử của O-2188.
4. Gửi phương án cập nhật có căn cứ cho khách theo chính sách; không coi lịch D8 là đã được khách đồng ý chỉ vì màn hình đã đổi.
5. Nếu khách chọn hủy F2, xử lý đúng phần chưa giao và tiền liên quan; không hủy F1 đã giao hoặc F3 vẫn còn cam kết riêng.

Trong ca, D6 khách chọn hủy chiếc áo F2. Cửa hàng chấp thuận hủy trước xuất:

```text
L1 đã chấp nhận: 2 áo
Đã xuất/giao lịch sử: 1 áo
Hủy trước xuất: 1 áo
Còn phải giao L1: 0 áo
Quyền Q-I5-2188: giải phóng 1, không dùng lại cho O-2188
```

Giải phóng quyền I5 không tăng tồn thực tại D6 vì chiếc áo đó chưa được nhận vào kho. Nó chỉ thay đổi phần quyền tương lai theo chính sách nguồn hiện tại.

### 8.4. Hoàn tiền của chiếc bị hủy

Quyền hoàn của F2 dùng phân bổ gốc: 262.500 đồng. Không dùng giá danh mục hiện tại, không hoàn cả L1 là 525.000 và không lấy mức trước giảm 300.000.

| Chỉ tiêu | Trước hủy | Sau chấp thuận, hoàn đang chờ | Sau hoàn thành công |
| :--- | ---: | ---: | ---: |
| Tổng đã thu thực tế | 730.000 | 730.000 | 730.000 |
| Nghĩa vụ hoàn của F2 | 0 | 262.500 | 262.500 đã được thực hiện |
| Khoản hoàn đang xử lý | 0 | 262.500 | 0 |
| Tổng hoàn thành công | 0 | 0 | 262.500 |
| Thu ròng thực tế | 730.000 | 730.000 | 467.500 |

Đang chờ hoàn không đồng nghĩa khách đã nhận tiền. Đồng thời, khi khoản hoàn đang xử lý 262.500, nhận lại yêu cầu hủy hoặc thông báo cũ không được tạo một nghĩa vụ hoặc lệnh hoàn độc lập thứ hai.

Đối chiếu sau hoàn thành công:

```text
Áo còn giữ:                  262.500
Bình vẫn có quyền đặt trước: 175.000
Phí giao giữ nguyên:          30.000
Tổng nghĩa vụ còn lại:       467.500
Thu ròng: 730.000 - 262.500 = 467.500
```

Các số khớp không có nghĩa bình đã giao. Tiền và quyền nhận bình vẫn phải nối được với F3, Q-P10-2188 và trạng thái thực hiện của nó.

### 8.5. Khi bình đặt trước về kho

D10, đợt P10 thực nhận đủ hàng đạt chất lượng. Q-P10-2188 chuyển thành cấp phát hàng thực cho F3 theo thứ tự phục vụ. Hệ thống không đồng thời cộng thêm một quyền F3 mới và giữ quyền cũ như hai nhu cầu.

F3 được thực hiện theo điều kiện đã chấp nhận. Đơn có hai lần giao thành công cho hai đơn vị, một đơn vị hủy trước xuất. Một phí 30.000 được giữ, không nhân thành 60.000 vì có hai lần giao.

Bản hồ sơ cuối phải trả lời được:

- Vì sao ban đầu nhận 3 đơn vị dù chỉ có 1 đơn vị sẵn: có 1 quyền I5 và 1 quyền P10 hợp lệ ngoài hàng thực.
- Vì sao chỉ giao 2: F2 bị hủy trước xuất, có quyết định và quyền hoàn đúng phân bổ.
- Vì sao thu ròng là 467.500: áo 262.500 + bình 175.000 + phí 30.000.
- Vì sao cùng yêu cầu gửi lại không làm thay đổi lượng hoặc tiền: mọi tác động cùng trỏ lần xác nhận và đối tượng nghiệp vụ đã có.

### 8.6. Nếu nguồn về thiếu thay vì chỉ chậm

Giả sử nhánh độc lập: P10 chỉ nhận 8 chiếc đạt chất lượng trong khi đã có 9 quyền nhận được chấp nhận. Không được chọn “đã giao” cho cả 9 hoặc xóa quyền của người cuối để ép cân.

Hệ thống cần xác định 8 quyền nào được cấp hàng theo chính sách đã công bố, ghi một nghĩa vụ thiếu nguồn, dừng nhận thêm và xử lý phương án cho người bị ảnh hưởng. Nếu chính sách ưu tiên chưa rõ, đó là thiếu yêu cầu cần giải quyết trước, không để thứ tự xử lý kỹ thuật của từng thông báo quyết định ai mất quyền.

Nếu bình của O-2188 chưa có hàng và khách chọn hủy theo điều kiện được áp dụng, giá trị hàng hoàn của F3 là 175.000 theo phân bổ gốc; tác động phí phải theo chính sách của đúng nhánh. Không tự dùng khoản hoàn 262.500 của nhánh áo làm kết quả cho nhánh bình.

### 8.7. Bản bàn giao cuối và lý do chọn thiết kế

Với **ca chính** tại sau D10, không ghép nhánh P10 thiếu của mục 8.6, hồ sơ bàn giao có thể chốt:

| Phạm vi kiểm chứng | Kết quả cuối phải đọc được | Bằng chứng phải nối được |
| :--- | :--- | :--- |
| Lần xác nhận | PI-2188 chỉ hình thành O-2188 một lần | Bản khách xác nhận, kết quả chấp nhận và các lần gửi lại |
| L1 và F1/F2 | Chấp nhận 2 áo; giao lịch sử 1; hủy trước xuất 1; còn giao 0 | H-A1, quyết định hủy F2 và quyền Q-I5-2188 đã giải phóng |
| L2 và F3 | Chấp nhận 1 bình; đã chuyển quyền và giao 1; không còn quyền tương lai mở cho chính phần này | Q-P10-2188, chuyển sang cấp phát thực và chứng từ giao |
| Lịch | F2 ban đầu dự kiến D5, nguồn đổi D8, khách chọn hủy; F3 thực hiện từ đợt D10 | PV1, thông báo nguồn và quyết định CANCEL-F2-1; không ghi đè lịch gốc |
| Tiền | Thu 730.000; hoàn thành công 262.500; hoàn đang chờ 0; thu ròng 467.500 | C-2188, RO-F2-1 và kết quả khoản hoàn đúng nguồn thu |
| Giá và phí | Hàng giữ 437.500 cộng một phí 30.000 bằng 467.500 | Phân bổ gốc mỗi áo 262.500, bình 175.000 và lựa chọn giao tách |

Bốn quyết định thiết kế giải thích vì sao bộ hồ sơ này đối chiếu được:

1. **Chia phần đáp ứng dưới dòng gốc:** L1 có F1 và F2 nhưng vẫn chỉ bán 2 áo; cách này cho hủy một phần mà không lặp giá, giảm hoặc nghĩa vụ thu của cả dòng.
2. **Tách quyền tương lai khỏi hàng thực:** F2 được giải phóng khi I5 chưa về nên tồn vật lý không tăng; F3 chuyển quyền khi hàng đạt nên không vừa giữ chỗ dự kiến vừa chiếm thêm một nhu cầu mới.
3. **Giữ lời hứa theo phiên bản:** D8 giải thích nguồn mới, còn D5 giải thích lựa chọn hủy của khách; một trường ngày mới nhất không thể chứng minh đồng thời hai sự thật đó.
4. **Giữ phân bổ gốc và tách nghĩa vụ hoàn khỏi kết quả:** F2 được duyệt 262.500 không làm thu ròng giảm trước khi giao dịch thành công; giữ hạn mức khi đang chờ giúp lần hủy gửi lại không hoàn hai lần.

Ca kiểm chứng nhánh thiếu phải tạo hồ sơ riêng: nếu P10 chỉ về 8 cho 9 quyền, đối chiếu số nguồn thực với thứ tự quyền, giữ một nghĩa vụ thiếu nhìn thấy và lấy quyết định khách. Không sửa bộ hồ sơ ca chính thành đã giao bình rồi đồng thời hoàn 175.000 chỉ vì hai nhánh dùng chung mã nguồn P10.

## 9. Quản lý thay đổi nguồn mà không xóa lời hứa cũ

### 9.1. Nguồn đổi phải dẫn tới danh sách nghĩa vụ bị ảnh hưởng

Một bản cập nhật “đợt I5 chậm ba ngày” chỉ hữu ích nếu liên kết được tới các phần nghĩa vụ đang dùng nguồn đó. Với mỗi phần, cần biết:

| Thông tin | Mục đích |
| :--- | :--- |
| Nguồn/đợt và phiên bản lịch cũ, mới | Xác định thay đổi thực chất |
| Dòng, phần số lượng, quyền đang hiệu lực | Không dùng tổng đơn để che thiếu ở một dòng |
| Điều kiện khách đã chấp nhận | Phân biệt thay đổi trong khoảng dự kiến với thay đổi cần quyết định mới |
| Lượng đã xuất hoặc đã hủy | Không sửa phần đã kết thúc bằng một cập nhật đợt chung |
| Tình hình tiền và ưu đãi | Biết cần thông báo, thu thêm, hoàn hoặc giải phóng gì |
| Phương án, người quyết định, kết quả | Chứng minh xử lý có căn cứ thay vì đổi nhãn |

Nguồn đến sớm cũng không luôn cho phép giao sớm. Khách có thể đã chọn ngày nhận, điểm nhận hoặc điều kiện thu tiền sau; cần kiểm tra hợp đồng thực hiện.

### 9.2. Phân biệt ba loại thay đổi

- **Cập nhật thông tin:** bổ sung căn cứ dự kiến nhưng không thay cam kết đã chấp nhận hoặc quyền của khách. Có thể vẫn cần báo tùy chính sách.
- **Điều chỉnh phương án có chấp thuận:** đổi lịch, chia giao, đổi mã hoặc tiền trong phạm vi cần đồng ý. Chỉ có hiệu lực khi đủ điều kiện và lưu phiên bản.
- **Ngoại lệ không thực hiện được:** nguồn thiếu, bị chặn chất lượng hoặc không còn khả năng đáp ứng. Giữ nghĩa vụ nhìn thấy được cho tới khi có phương án kết thúc hợp lệ.

Không trộn “đã gửi đề nghị chờ thêm” với “khách đã đồng ý chờ thêm”. Không trả lời khách “đang xử lý” vô thời hạn nếu chính sách cần một quyết định theo hạn.

### 9.3. Đổi hàng phải được xem là một quyết định thương mại

Gợi ý đổi áo M sang L không phải chỉ đổi mã nguồn cung. Nó có thể đổi mức giá, phù hợp khách, quyền dùng ưu đãi, thuế/phí và quyền trả. Cần xác định:

1. Khách có đồng ý đúng biến thể thay thế không.
2. Đây là sửa đơn hiện hữu hay hủy phần cũ rồi xác nhận mua mới.
3. Giá và phân bổ nào được giữ hoặc tính lại.
4. Quyền nguồn cũ được giải phóng và quyền mới được cấp khi nào.
5. Có khoản thu/hoàn chênh lệch không.
6. Gửi lại quyết định có làm thêm lần đổi hoặc thêm khoản tiền không.

Không lấy việc “cùng giá” làm đủ bằng chứng cho phép thay sản phẩm.

## 10. Cạnh tranh, hết hạn và gửi lại trong nhận chờ

### 10.1. Hai khách tranh lượt nhận cuối

Đợt P10 còn 1 lượt, khách X và Y cùng thấy có thể đặt 1. Kết quả hợp lệ theo chính sách ưu tiên của ca:

- Chỉ một quyền được chấp nhận cho lượt cuối.
- Bên không có quyền nhận kết quả rõ, không mặc nhiên được hứa cùng đợt.
- Nếu bên thua đã có tiền đến, xử lý tiền như một nghĩa vụ riêng; không tự tạo quyền vượt hạn mức để làm số thu có vẻ hợp lý.
- Nếu mở thêm đợt P11, đó là phương án mới với lịch và điều kiện riêng cần xác nhận thích hợp.

Số lượt nhận phải tính cả các quyền đang chiếm dư địa theo chính sách, không chỉ số đơn đã thanh toán. Nếu chính sách chỉ chuyển sang cam kết sau thanh toán, vẫn phải quy định quyền tạm bảo vệ trong quá trình chờ kết quả để hai bên không cùng thắng.

### 10.2. Chấp nhận cạnh tranh với hết hạn giữ tạm

Một quyền tạm hết hạn lúc T, đồng thời có kết quả thanh toán đến. Đặc tả cần một quyết định hiệu lực cho cùng phiên mua:

| Quyết định có căn cứ | Tác động đúng |
| :--- | :--- |
| Chấp nhận thắng và đủ điều kiện | Chuyển quyền tạm thành cam kết; thông báo hết hạn cũ không giải phóng quyền mới |
| Hết hạn/dừng thắng | Không phục hồi quyền cũ chỉ vì tiền đến; kiểm tra khả năng theo phương án mới hoặc xử lý tiền theo chính sách |
| Chưa đủ bằng chứng để phân xử | Giữ ngoại lệ, chặn tác động lặp và đối chiếu; không tự coi thiếu phản hồi là thất bại |

Không để một luồng giải phóng quyền trong khi luồng khác vẫn báo khách đã được nhận cùng quyền đó. Mục tiêu nghiệm thu là kết quả hàng–tiền–quyền nhất quán, không phải chỉ “không có lỗi màn hình”.

### 10.3. Gửi lại phải bảo vệ riêng từng tác động

Với cùng PI-2188 và cùng bản xác nhận, cần kiểm tra ít nhất:

- Số đơn được chấp nhận không tăng.
- Lượng giữ hàng thực không tăng.
- Quyền I5 và P10 không tăng.
- Lượt giữ/dùng ưu đãi không tăng.
- Khởi tạo thu, số thu thật và nghĩa vụ hoàn không bị nhân đôi theo luồng.
- Thông báo không hứa một phương án mới trái quyết định đã chốt.

Một đơn duy nhất nhưng có hai quyền chiếm đợt nhập vẫn là lỗi. Một khoản thu duy nhất nhưng khách bị giữ hai lượt mã cũng là lỗi.

### 10.4. Mốc nguồn cũ đến muộn không được làm sống lại quyền đã hủy

Sau khi F2 của O-2188 hủy và hoàn, có thể nhận thông báo I5 đã về hoặc bản tin dự kiến D5 đến chậm. Hệ thống phải đọc trạng thái quyền hiện tại:

- Quyền Q-I5-2188 đã giải phóng thì không tự cấp phát hàng cho F2.
- Nguồn thực mới có thể phục vụ nhu cầu khác theo chính sách, nhưng không sửa nghĩa vụ O-2188 thành phải giao thêm.
- Một yêu cầu mua lại của khách cần danh tính và điều kiện mới, không dùng lại tác động tạo ban đầu để thu tiền hoặc giữ hàng âm thầm.

## 11. Đầu ra phân tích phải giải thích được quyền, không chỉ hiển thị ngày

### 11.1. Mẫu thông tin cho một phần nhận chờ

Một bản đặc tả dữ liệu nghiệp vụ có thể dùng cấu trúc sau để thảo luận, không áp đặt schema của một nền tảng:

```json
{
  "order_ref": "O-2188",
  "line_ref": "L1",
  "fulfillment_part_ref": "F2",
  "accepted_quantity": 1,
  "mode": "WAIT_FOR_REPLENISHMENT",
  "entitlement_ref": "Q-I5-2188",
  "source_ref": "I5",
  "accepted_promise_version": "PV1",
  "accepted_expected_ready_marker": "D5",
  "latest_source_expected_ready_marker": "D8",
  "customer_change_decision_ref": "CANCEL-F2-1",
  "cancelled_before_dispatch_quantity": 1,
  "future_entitled_quantity": 0,
  "allocated_physical_quantity": 0,
  "refund_obligation_ref": "RO-F2-1",
  "approved_refund_amount_vnd": 262500,
  "refund_succeeded_amount_vnd": 262500
}
```

Cần giải thích `accepted_quantity` là lượng ban đầu, không phải lượng còn phải giao. Mốc nguồn hiện tại D8 không ghi đè mốc đã chấp nhận D5. Quyền tương lai bằng 0 sau hủy không có nghĩa chưa từng có quyền; có lịch sử để truy.

Đầu ra thực tế còn cần chủ thể, thời điểm, tiền tệ/đơn vị, trạng thái các quyết định và liên kết nguồn tiền. Ví dụ rút gọn không phải danh sách trường tối đa.

### 11.2. Màn hình phục vụ các câu hỏi khác nhau

**Khách mua** cần biết phần nào có sẵn, phần nào chờ, căn cứ dự kiến hiện tại, phương án đang chờ đồng ý, số đã trả và tiền hoàn đang ở đâu. Không hiển thị “đã hoàn” khi mới duyệt.

**Nhân viên hỗ trợ** cần thấy lịch sử cam kết, người xác nhận phương án, phần còn được đổi/hủy, nguồn thiếu và nghĩa vụ tiền. Họ không cần dữ liệu thẻ hoặc dữ liệu khách ngoài nhiệm vụ.

**Kho và cấp phát** cần danh sách quyền đủ điều kiện, thứ tự phục vụ và số lượng được chuyển sang hàng thực. Một khoản tiền đã thu không thay thế giấy tờ hàng đạt chất lượng.

**Người quản lý đợt** cần lượng giới hạn, đã nhận, giữ tạm, giải phóng, đã chuyển sang thực hiện và ngoại lệ. Một tổng “đã bán 9” mà không tách các trạng thái không đủ để mở thêm lượt.

### 11.3. Báo cáo nên phát hiện nghĩa vụ không được bảo vệ

Các chỉ báo có ích gồm:

- Quyền đã chấp nhận không còn nguồn đủ điều kiện.
- Lượng hứa cùng đợt vượt hạn mức hoặc phần cung được phép dùng.
- Cam kết đã quá mốc xử lý nhưng chưa có quyết định cập nhật.
- Tiền đã thu trong khi lần mua có kết luận không được nhận.
- Phần đã hủy còn chiếm quyền hoặc đang chờ cấp phát.
- Hàng đã về nhưng quyền không chuyển được vì sai mã/kho/chất lượng.
- Nghĩa vụ hoàn còn mở nhưng không có lần thử đủ căn cứ, hoặc có nhiều lần thử chồng hạn mức.

Không dùng báo cáo để tự động sửa lịch sử nhằm làm số đỏ biến mất. Mỗi hành động điều chỉnh cần quyền và bằng chứng.

## 12. Tiêu chí nghiệm thu theo tình huống

Các tiêu chí dưới đây kiểm tra hợp đồng nghiệp vụ của bài; khi áp dụng dự án cần thay bằng đúng chính sách doanh nghiệp.

| # | Cho trước | Khi | Kết quả phải quan sát được |
| :---: | :--- | :--- | :--- |
| 1 | Mã không cho nhận chờ, tồn đủ điều kiện bằng 0 | Khách xác nhận 1 | Không chấp nhận đơn với lời hứa giao; không tự chuyển sang chờ |
| 2 | P10 còn 1 lượt, hai khách cùng xác nhận 1 | Quyết định chấp nhận được chốt | Chỉ một quyền P10 có hiệu lực; bên còn lại nhận phương án hoặc kết quả rõ |
| 3 | L1 có 1 áo sẵn và 1 áo chờ được khách xác nhận | Nhận đơn | Tổng L1 là 2, giữ thực 1 và quyền tương lai 1; không hứa 2 chiếc sẵn |
| 4 | Dữ liệu giỏ nói sẵn nhưng lúc chốt chỉ còn chờ | Khách bấm theo bản cũ | Yêu cầu xác nhận phương án mới hoặc từ chối; không đổi lời hứa âm thầm |
| 5 | Cùng lần xác nhận đã tạo O-2188 | Gửi lại cùng dữ kiện | Cùng kết quả; không thêm đơn, giữ thực, quyền tương lai, mã hoặc khởi tạo thu |
| 6 | Cùng khóa nhưng lượng hoặc lịch khách chọn đã đổi | Gửi lại | Có kết quả xung đột/xử lý bản mới riêng; O-2188 không bị ghi đè |
| 7 | Dư địa D6 dương nhưng toàn nguồn đã bảo vệ nghĩa vụ D10 | Xét nhận thêm tại D6 | Không lấy nguồn của D10 nếu chưa có phương án cấp phát hợp lệ bảo vệ mọi cam kết |
| 8 | Lịch I5 đổi từ D5 sang D8 | Nhận cập nhật nguồn | Lưu cả lịch đã hứa và lịch nguồn mới, nhận diện F2, không coi khách đã đồng ý |
| 9 | F2 hủy trước xuất được chấp thuận | Giải phóng Q-I5-2188 | Giảm đúng 1 quyền tương lai, không tăng hàng vật lý chưa về |
| 10 | F2 thực trả 262.500, đã thu đủ | Tạo hoàn do hủy | Nghĩa vụ đúng 262.500, liên kết nguồn thu, không hoàn 300.000 hoặc cả L1 |
| 11 | Hoàn F2 đang xử lý | Nhận lại hủy hoặc thông báo cùng giao dịch | Không có thêm nghĩa vụ hay hoàn độc lập cho cùng quyền; số thành công chưa tăng trước bằng chứng |
| 12 | P10 về đủ hàng đạt chất lượng | Chuyển quyền F3 | Một quyền dự kiến thành một cấp phát thực; không đếm đôi |
| 13 | P10 thiếu so với số quyền đã nhận | Thực hiện cấp phát | Theo thứ tự hợp lệ; phần thiếu thành ngoại lệ nhìn thấy, không xóa quyền hoặc giả đã giao |
| 14 | Chỉ đặt cọc 60.000 cho dòng 300.000 theo nhánh riêng | Hủy toàn dòng, chính sách hoàn tiền đã thu | Tách hủy 300.000 nghĩa vụ với hoàn 60.000; không hoàn tiền chưa thu |
| 15 | F2 đã hủy, I5 có bản tin về muộn | Xử lý bản tin | Không phục hồi quyền đã hủy hoặc giao thêm; lịch sử nguồn vẫn được lưu |
| 16 | Khách chọn giao tách một phí 30.000 | Giao F1 và F3 hai lần | Không thu thêm phí, không tính lại giảm; thu ròng cuối ca vẫn 467.500 |

Nên kiểm tra cả lịch sử tác động và các số cuối. Nếu hệ thống từng cấp hai quyền rồi xóa một mà khách đã nhận hai cam kết mâu thuẫn, số cuối bằng một chưa chứng minh toàn luồng đúng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Bật “cho bán âm” cho mọi biến thể rồi coi đã có chính sách | Nhận cả hàng không có nguồn, sai vùng hoặc hết hạn đợt | Quy định phạm vi, hạn mức, lời hứa và cửa dừng theo mã/đợt |
| Đồng nhất đăng ký báo hàng với đơn được chấp nhận | Khách tưởng có quyền hàng, giá và mã dù chưa xác nhận mua | Tách danh sách quan tâm khỏi quyền nhận và nói rõ bước xác nhận tiếp |
| Chỉ dùng một số tồn âm | Không biết ai có quyền, chờ nguồn nào, ai được hủy | Giữ dòng, phần lượng, nguồn và phiên bản cam kết có liên kết |
| Cộng mọi đợt nhập dự kiến vào hàng có thể hứa | Bán cả nguồn chưa đủ chắc chắn hoặc đã dùng bảo vệ đơn khác | Xét loại nguồn, trạng thái, nghĩa vụ và các mốc liên quan |
| Thấy dư ở D6 nên lấy nguồn đã hứa D10 | Tạo thiếu hàng cho đơn cũ dù tổng nguồn không đổi | Kiểm tra cấp phát hoặc dư địa trên toàn các mốc bị ảnh hưởng |
| Giải phóng quyền chờ bằng cách cộng tồn hiện tại | Hiển thị hàng chưa tồn tại để người khác mua giao ngay | Phân biệt sổ quyền tương lai và sổ hàng vật lý |
| Chuyển sang hàng thực nhưng vẫn giữ quyền dự kiến như nhu cầu mới | Một dòng chiếm hai lần nguồn, khóa bán không cần thiết | Chuyển cùng nghĩa vụ; đóng phần quyền nguồn đã chuyển |
| Tự đổi giao ngay sang chờ sau khi đã thu | Thay hợp đồng mà khách chưa đồng ý | Ghi ngoại lệ, đưa phương án mới và lưu quyết định thích hợp |
| Lấy giá hiện tại để hoàn phần bị hủy | Hoàn vượt hoặc thiếu quyền, mất phân bổ giảm đã chốt | Tính theo dòng/đơn vị và chính sách lịch sử áp dụng |
| Có một đơn nên bỏ qua kiểm tra quyền và mã | Vẫn có thể giữ hai lượt nguồn hoặc dùng hai lượt ưu đãi | Nghiệm thu riêng từng sổ đơn–hàng–ưu đãi–tiền |
| Tiền đến muộn thì phục hồi quyền hết hạn không kiểm tra lại | Giành hàng/lượt của khách khác hoặc vượt hạn mức | Phân xử quyết định; tiền và khả năng đáp ứng xử lý độc lập |
| Đổi ngày ở đầu đơn thay cho xử lý nguồn chậm | Không biết phần nào bị ảnh hưởng, mất lời hứa cũ và quyết định khách | Giữ lịch theo phần, liên kết thay đổi nguồn và hồ sơ phương án |

## Bài thực hành

Các bài độc lập với nhau và với O-2188. Chỉ dùng dữ kiện của từng bài; không cộng nguồn hoặc tiền giữa các ca.

### Bài 1. Hết hàng nhưng còn lượt nhận có đủ để chốt đơn?

Một mẫu tai nghe T chưa có hàng sẵn. Đợt P20 được duyệt nhận 20 chiếc, đã có 17 cam kết và 2 lượt tạm giữ còn hiệu lực. Một khách muốn đặt 2 chiếc. Chính sách không cho chia một lần xác nhận thành nhận một phần tự động; phải báo lại để khách lựa chọn. Ngày D12 chỉ là dự kiến sẵn tại kho, chưa xác định ngày giao tới khách.

Yêu cầu:

1. Tính lượng còn được nhận từ hạn mức.
2. Có thể chấp nhận ngay yêu cầu 2 không?
3. Nêu một phản hồi đúng cho giỏ và hai điều không được hứa.
4. Nếu một lượt giữ hết hạn, điều kiện nào phải kiểm tra lại trước khi nhận 2?

<details>
<summary>Tự đối chiếu bài 1</summary>

Lượng còn lại là `20 - 17 - 2 = 1`. Không nhận ngay yêu cầu 2 theo chính sách ca, cũng không tự đổi lượng đơn thành 1 mà không cho khách xác nhận. Có thể thông báo còn nhận 1 theo P20 và mời chọn 1 hoặc không tiếp tục; giữ D12 đúng nghĩa dự kiến sẵn ở kho.

Không hứa hai chiếc thuộc P20 khi chỉ còn một quyền, cũng không biến D12 thành ngày chắc chắn khách nhận. Khi lượt giữ hết hạn, cần xác minh nó thực sự đã giải phóng và chưa được chấp nhận/chuyển quyền, đồng thời kiểm tra lại hạn mức, nguồn, cửa nhận và các điều kiện khách trước khi chốt. Một bản tin hết hạn tới không tự chứng minh lượt đã tự do nếu có cạnh tranh với chấp nhận.

</details>

### Bài 2. Dư nguồn tạm thời không phải quyền bán thêm

Một mã hàng có bảng nguồn và nghĩa vụ, tất cả tính lũy kế và cùng phạm vi:

| Mốc | Nguồn đủ điều kiện | Nghĩa vụ đã được nhận | Mức bảo vệ |
| :--- | ---: | ---: | ---: |
| D4 | 5 | 3 | 1 |
| D8 | 9 | 8 | 1 |

Không có nguồn khác, không được dùng mức bảo vệ và không có phê duyệt đổi cam kết cũ. Khách mới muốn nhận thêm 1 tại D4.

Yêu cầu:

1. Tính dư địa mỗi mốc trước yêu cầu mới.
2. Giải thích vì sao chỉ nhìn D4 có thể cho kết luận sai.
3. Nêu kết quả xét nhận và dữ kiện có thể làm kết quả thay đổi một cách hợp lệ.

<details>
<summary>Tự đối chiếu bài 2</summary>

D4 dư `5 - 3 - 1 = 1`; D8 dư `9 - 8 - 1 = 0`. Nhận thêm 1 tại D4 sẽ dùng một phần nguồn vẫn cần để bảo vệ các nghĩa vụ tích lũy đến D8. Sau thêm, D8 thiếu 1 theo mức bảo vệ đã chốt.

Với dữ kiện ca, chưa được nhận thêm. Kết quả có thể đổi nếu có thêm nguồn đủ điều kiện trước mốc liên quan, một nghĩa vụ cũ được giải phóng hợp lệ, hoặc có quyết định chính sách cho dùng mức bảo vệ kèm xử lý rủi ro và không làm sai cam kết. Không coi một dự đoán nhập hàng chưa được chấp nhận vào mô hình là nguồn chắc chắn để ép phép tính dương.

</details>

### Bài 3. Hủy phần chờ có giảm giá phân bổ

Một đơn gồm 2 túi giá 240.000/chiếc và 1 ví giá 120.000, tổng hàng 600.000. Được giảm 60.000 phân bổ theo giá trị trước giảm; phí giao toàn đơn 20.000. Đã thu đủ. Một túi đã giao, túi còn lại đang có quyền chờ nguồn I30, ví vẫn được giữ theo đợt riêng.

Khách hủy túi chờ do nguồn chậm. Chính sách ca giữ phân bổ gốc và phí 20.000, không thu hồi ưu đãi trên hàng còn lại. Lệnh hoàn được gửi nhưng chưa có kết quả cuối. Hàng I30 chưa về kho.

Yêu cầu:

1. Tính giá trị thực trả từng túi và ví; tổng đã thu.
2. Tính quyền hoàn và thu ròng sau khi hoàn thành công.
3. Nêu tác động lên quyền I30 và tồn vật lý.
4. Nếu khách gửi lại yêu cầu khi hoàn đang chờ, kết quả tiền và lượng phải thế nào?

<details>
<summary>Tự đối chiếu bài 3</summary>

Hai túi được phân bổ giảm `60.000 × 480.000 / 600.000 = 48.000`, tức 24.000 mỗi túi. Mỗi túi thực trả 216.000. Ví được giảm 12.000, thực trả 108.000. Tổng đã thu là `432.000 + 108.000 + 20.000 = 560.000`.

Quyền hoàn một túi là 216.000. Sau thành công, thu ròng `560.000 - 216.000 = 344.000`, bằng túi giữ 216.000 + ví 108.000 + phí 20.000. Khi hoàn đang chờ, tổng hoàn thành công vẫn bằng 0, thu ròng thực tế vẫn 560.000 và có nghĩa vụ/tiền đang xử lý 216.000.

Hủy giải phóng đúng một quyền tương lai I30; không tăng tồn vật lý vì hàng chưa về. Lần gửi lại không tạo thêm lượng hủy, lượt giải phóng hoặc nghĩa vụ/lệnh hoàn độc lập cho cùng quyền. Cần trả kết quả đã có và tình hình xử lý hiện tại, không trả lời “đã hoàn thành” khi chưa có bằng chứng.

</details>

### Bài 4. Bàn giao chính sách cho nguồn giảm và khoản tiền đến muộn

Đợt đặt trước P40 có hạn mức 6. Cả 6 quyền đã được chấp nhận theo thứ tự Q1 đến Q6. Chính sách phục vụ đúng thứ tự đó, chưa có quyền nào bị hủy. Sau kiểm tra, nguồn chỉ còn 5 chiếc đạt chất lượng. Q6 thuộc khách Z; Z đã trả 400.000 cho đúng sản phẩm đó. Chính sách cho Z lựa chọn chờ đợt sau với lịch mới hoặc hủy để hoàn toàn bộ 400.000; không tự ép chuyển đợt. Không có phí hoặc ưu đãi trong ca.

Một người khác, W, có lần mua từng hết hạn trước chấp nhận và không sở hữu quyền P40. Sau khi cả 6 quyền đã chốt, hệ thống nhận bằng chứng W bị thu 400.000. Nguồn không tăng. W chưa đồng ý một phương án mua khác.

Yêu cầu bàn giao:

1. Bảng kết quả lượng cho Q1–Q6 và cửa nhận mới.
2. Hai phương án của Z, mỗi phương án nêu quyền, lịch và tiền.
3. Xử lý W mà không lấy quyền của Z hoặc tạo thêm quyền P40.
4. Viết bốn tiêu chí Given–When–Then bao phủ nguồn thiếu, quyết định Z, W và thông báo lặp.

<details>
<summary>Tự đối chiếu bài 4</summary>

Q1–Q5 có thể được cấp phát 5 chiếc đạt theo chính sách; Q6 vẫn là nghĩa vụ đã được nhận nhưng chưa có nguồn. Hạn mức 6 không còn dư, và nguồn thực thiếu nên phải đóng nhận mới hoặc giữ cửa đóng theo chính sách, không mở vì “chưa giao cho Q6”. Không xóa Q6 khỏi số cam kết để tạo ra một lượt trống giả.

Nếu Z đồng ý đợt sau, lưu quyết định và phiên bản lịch mới, chuyển quyền đúng một lần theo phương án; giữ rõ khoản 400.000 đã thu và không thu thêm vì chuyển. Nếu Z chọn hủy, đóng đúng nghĩa vụ giao của Q6 và lập quyền hoàn 400.000; chờ kết quả giao dịch trước khi báo hoàn thành. Hai nhánh độc lập, không vừa giữ quyền mới vừa hoàn toàn bộ nếu chính sách không quy định như vậy.

W không có quyền P40. Ghi bằng chứng khoản thu liên kết lần mua đã hết hạn, không phục hồi hay cấp thêm quyền đợt đã hết. Xử lý nghĩa vụ tiền theo chính sách: ở ca không có phương án mua mới được đồng ý, không coi tiền là đơn chấp nhận; đưa vào hoàn/đối soát đúng khoản 400.000. Không gộp khoản thu của W với Z chỉ vì cùng số tiền.

Bốn tiêu chí mẫu:

- **Given** sáu quyền đã có hiệu lực và năm chiếc đạt, **When** chốt cấp phát theo thứ tự, **Then** Q1–Q5 được gán năm chiếc và Q6 hiện thiếu nguồn, không có chiếc thứ sáu giả hoặc quyền bị xóa.
- **Given** Z chưa trả lời đề nghị mới, **When** cập nhật lịch đợt sau, **Then** chưa được ghi Z đã đồng ý; khi có quyết định hợp lệ chỉ một nhánh chờ hoặc hủy có hiệu lực, cùng vết lịch sử.
- **Given** W không có quyền và lần mua đã hết hạn, **When** xác minh khoản thu 400.000, **Then** không phát sinh quyền P40 thứ bảy; có hồ sơ xử lý tiền riêng liên kết đúng nguồn.
- **Given** kết quả cấp phát, hủy hoặc hoàn đã ghi nhận, **When** nhận lại cùng yêu cầu hay cùng giao dịch, **Then** không tăng quyền, số hủy, số hoàn hoặc số giao; màn hình chỉ cập nhật tình hình có bằng chứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số tồn bằng 0 chưa đủ để quyết định có được chấp nhận đơn hay không?
2. Đăng ký báo có hàng khác quyền đặt trước được chấp nhận ở những điều gì khách có thể yêu cầu?
3. Vì sao một mốc dư địa dương vẫn chưa chứng minh nhận thêm tại mốc đó là an toàn?
4. Khi hàng về đạt, vì sao cần chuyển quyền nguồn tương lai thay vì giữ nguyên quyền cũ rồi tạo thêm một quyền thực độc lập?
5. Nguồn đổi ngày có tự làm thay đổi ngày khách đã chấp nhận không? Cần tách những bằng chứng nào?
6. Vì sao cùng một số tiền đã thu không chứng minh hai khách có cùng quyền với lượt đặt trước cuối?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Số 0 chỉ mô tả tồn trong một phạm vi và thời điểm. Có thể còn hạn mức đặt trước hoặc nguồn tương lai đủ điều kiện, nhưng chỉ được nhận khi chính sách, lượng, lời hứa và lựa chọn khách cùng thỏa; không có căn cứ thì phải từ chối hoặc đề nghị phương án mới.
2. Đăng ký quan tâm chỉ yêu cầu được báo theo dịch vụ đã công bố, không tự giữ hàng, giá hoặc ưu đãi. Quyền đặt trước đã được nhận gắn với phần số lượng và điều kiện cụ thể, nên nguồn thiếu vẫn để lại nghĩa vụ phải xử lý chứ không được xóa như một địa chỉ trong danh sách báo tin.
3. Phần nguồn dư tạm thời có thể đang bảo vệ nghĩa vụ ở mốc sau. Phải xét các cửa tương lai hoặc bảng cấp phát liên quan; nếu nhận thêm làm một nghĩa vụ cũ thiếu nguồn thì phép tính tại một mốc đã bỏ sót ràng buộc.
4. Hai bản ghi có thể cần cùng tồn tại như lịch sử, nhưng không được đồng thời là hai quyền mở độc lập cho cùng nhu cầu. Chuyển quyền có liên kết giữ nguyên một nghĩa vụ và ngăn cùng phần hàng bị trừ hai lần hoặc được giao hai lần.
5. Không. Cần giữ cam kết khách đã chấp nhận, lịch nguồn cập nhật và quyết định khách đối với phương án mới nếu cần. Chỉ sửa một ngày sẽ làm mất căn cứ hủy, chờ thêm hoặc khiếu nại về lời hứa cũ.
6. Tiền chứng minh giao dịch nguồn của từng lần mua, không tạo thêm nguồn hoặc thứ tự ưu tiên. Quyền lượt cuối do quyết định chấp nhận có căn cứ; tiền đến sau khi hết hạn hoặc ở bên không có quyền phải được xử lý riêng, không tước quyền hợp lệ của khách khác.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ mã, biến thể, kho, kênh và đợt được nhận chờ; đăng ký quan tâm không tự tạo cam kết mua.
- [ ] Phân biệt nguồn đủ điều kiện với dự báo chưa được tính; lượng nhận thỏa hạn mức và các nghĩa vụ tương lai liên quan.
- [ ] Kiểm tra cả quyền giữ tạm và quyền đã chấp nhận khi hai khách tranh lượt nhận cuối.
- [ ] Bản khách xác nhận ghi rõ lượng sẵn, lượng chờ, mốc sẵn tại kho hoặc giao khách và mức chắc chắn tương ứng.
- [ ] Thay lịch, lượng, tổng tiền hoặc phí trước chấp nhận có kết quả xác nhận lại; không âm thầm đổi giao ngay thành chờ.
- [ ] Các phần đáp ứng cộng đúng lượng dòng gốc; tách giao không tạo thêm lần mua, giảm giá hoặc phí ngoài cam kết.
- [ ] Mỗi quyền nguồn tương lai chuyển sang cấp phát thực đúng một lần sau kiểm tra mã, lượng, chất lượng và thứ tự phục vụ.
- [ ] Nguồn chậm hoặc thiếu giữ được lời hứa cũ, phần nghĩa vụ bị ảnh hưởng, phương án và quyết định có hiệu lực.
- [ ] Hủy trước xuất giải phóng đúng quyền; nguồn chưa về không làm tồn vật lý hiện tại tăng.
- [ ] Giá trị hủy, số đã thu, quyền hoàn, hoàn đang chờ và hoàn thành công được đối chiếu riêng theo nguồn tiền và phân bổ gốc.
- [ ] Yêu cầu hoặc thông báo lặp không tăng đơn, giữ thực, quyền tương lai, lượt mã, thu hoặc hoàn; thông báo cũ không phục hồi quyền đã hủy.
- [ ] Ca O-2188 đối chiếu giao 2, hủy trước xuất 1, thu ròng 467.500; các nhánh P10 thiếu và bài luyện được kiểm chứng riêng, không cộng lẫn.

## Ghi nhớ

Nhận chờ có kiểm soát là quản lý một lời hứa có giới hạn và có thể đối chiếu. Hàng chưa về không làm nghĩa vụ của cửa hàng biến mất; tiền đã đến không tự tạo thêm nguồn; và đổi lịch không thay cho quyết định của khách. Khi đặc tả trả lời được ba câu hỏi “quyền thuộc ai, dựa vào nguồn nào, nếu không đáp ứng thì xử lý gì”, việc nhận trước hoặc nhận chờ mới có thể vận hành mà không biến thành bán vượt thiếu kiểm soát.

## Tài liệu tham khảo

1. [Shopify Help Center — Pre-orders](https://help.shopify.com/en/manual/products/purchase-options/pre-orders): Tra các lựa chọn thu đủ, thu một phần hoặc chưa thu khi đặt trước; đối chiếu hình thức mua với thời điểm giao và tiền, không dùng cấu hình một nền tảng làm chính sách chung.
2. [Adobe Commerce — Configure Inventory Management backorders](https://experienceleague.adobe.com/en/docs/commerce-admin/inventory/configuration/backorders): Tra ngưỡng nhận chờ và quan hệ với lượng có thể bán; giúp phân biệt số tổng ảo với hàng thực và phạm vi cấu hình sản phẩm.
3. [Microsoft Learn — Order promising](https://learn.microsoft.com/en-us/dynamics365/supply-chain/sales-marketing/delivery-dates-available-promise-calculations): Tra ATP và cách xét nguồn cùng nghĩa vụ về sau; đối chiếu lý do phải nhìn các mốc liên quan thay vì chỉ lấy một khoảng dư tạm thời. Công thức và chính sách ca trong bài vẫn là giả định học tập đã nêu.
