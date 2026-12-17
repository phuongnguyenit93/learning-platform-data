# Phân công hàng cần thu hộ, hàng giá trị cao và hàng có điều kiện

> **Trọng tâm bài học:** Chuyển yêu cầu thu hộ, giá trị hàng và điều kiện giao thành các phép kiểm tra đủ tư cách, hạn mức và bằng chứng trước khi phân công. **Nguyên tắc cốt lõi:** Chỉ tối ưu tuyến trong tập phương án hợp lệ; trách nhiệm hàng hóa và tiền chỉ thay đổi theo sự kiện có căn cứ, không theo việc đổi tên người giao trên màn hình.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, nhiệm vụ phân công và lần giao khi xác định phạm vi trách nhiệm.
- Tính riêng mức tiền mặt dự kiến và giá trị hàng chịu trách nhiệm, có xét các nhiệm vụ đã giữ chỗ.
- Chuyển chỉ dẫn giao có điều kiện thành tiêu chí chặn hoặc cho phép phân công có thể kiểm chứng.
- Thiết kế quy tắc bàn giao, giao một phần và đổi người giao mà không làm mất dấu vết hàng hoặc COD.
- Kiểm chứng kết quả từ nhật ký quét mã, bằng chứng giao hàng và bảng kê COD khi quét trùng, sai thứ tự, mất mạng hoặc lệch tiền.

Điều phối không chỉ là chia số điểm dừng cho các nhân viên giao nhận. Với một kiện phải thu tiền, có giá trị cao hoặc có điều kiện giao riêng, quyết định phân công còn quyết định ai được nhận trách nhiệm đối với hàng, ai được giữ tiền và bằng chứng nào đủ để kết thúc trách nhiệm đó.

Một tuyến ngắn nhưng vượt hạn mức tiền mặt, giao ngoài khung giờ đã hẹn hoặc giao hàng giá trị cao cho người không được ủy quyền vẫn là một phương án điều phối sai. Vì vậy, phải kiểm tra **đủ điều kiện nhận việc trước, tối ưu tuyến sau**.

Bài học này phân tích việc phân công trong nghiệp vụ logistics đối với hàng hóa thông thường, hợp pháp. Các ngưỡng tiền, khung giờ và điều kiện trong ví dụ là chính sách giả định để luyện phân tích, không phải quy định áp dụng chung cho mọi đơn vị vận chuyển.

## 1. Đơn vị được phân công và trách nhiệm đi kèm

### 1.1. Không dùng lẫn đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Ý nghĩa trong điều phối | Điều không được suy ra |
|---|---|---|
| Đơn hàng | Giao dịch thương mại giữa người mua và người bán; có thể gồm nhiều sản phẩm | Một đơn hàng không nhất thiết đi trong một kiện hoặc một chuyến giao |
| Kiện hàng | Đơn vị vật lý có mã để quét, kiểm đếm và bàn giao | Quét một kiện không chứng minh đã nhận hoặc giao mọi kiện của cùng đơn |
| Vận đơn | Hồ sơ vận chuyển gắn với dịch vụ, địa chỉ, danh sách kiện và nghĩa vụ thu hộ | Một vận đơn có nhiều kiện không mặc nhiên cho phép giao một phần |
| Nhiệm vụ phân công | Quyết định giao một tập kiện cho một người trên một tuyến, ở một phiên bản điều phối cụ thể | Đã được phân công không đồng nghĩa đã nhận hàng thực tế |
| Lần giao | Một nỗ lực thực hiện giao cho người nhận, có thời điểm, kết quả và bằng chứng riêng | Giao không thành công lần đầu không đồng nghĩa hàng đã được hoàn về người gửi |

Đơn vị kiểm soát vật lý tối thiểu thường là kiện hàng. Tuy nhiên, một tập kiện có thể phải được phân công như một nhóm không được tách. Chẳng hạn, hai kiện thuộc một bộ sản phẩm chỉ được giao cùng nhau theo chỉ dẫn của người gửi. Khi đó, điều phối viên không được tách nhóm chỉ vì mỗi kiện riêng lẻ đều vừa sức chứa tuyến.

Cần làm rõ từ đầu:

- Kiện nào thuộc cùng vận đơn, vận đơn nào thuộc đơn hàng nào?
- Được phép chia tuyến, chia người giao hay giao một phần không?
- Tiền thu hộ được xác định ở cấp nào và phân bổ xuống từng kiện thế nào?
- Điều kiện nào áp dụng cho cả vận đơn, điều kiện nào chỉ áp dụng cho một kiện?
- Ai đang giữ từng kiện và ai đang chịu trách nhiệm về tiền đã thu?

### 1.2. Ba lớp trách nhiệm phải tách riêng

**Trách nhiệm hàng hóa:** ai đã nhận kiện qua bàn giao có xác nhận, còn giữ kiện nào, tình trạng niêm phong ra sao.

**Trách nhiệm thực hiện giao:** ai được phép giao cho người nào, tại địa điểm nào, theo khung giờ và điều kiện nào.

**Trách nhiệm tiền thu hộ:** ai được phép thu, đã thu bao nhiêu, bằng phương thức nào, phải nộp lại bao nhiêu và đã đối soát đến đâu.

Một nhân viên có thể đã giao đúng kiện và có bằng chứng hợp lệ nhưng vẫn thiếu tiền nộp cuối ca. Không được đổi kiện từ “đã giao” sang “chưa giao” chỉ để làm cho sổ tiền khớp. Phải mở chênh lệch thu hộ riêng.

## 2. Chuyển nhãn hàng thành điều kiện phân công kiểm tra được

Ba nhóm không loại trừ nhau. Một kiện có thể vừa giá trị cao, vừa phải thu hộ, vừa chỉ được giao trong giờ hẹn. Các điều kiện của nó phải được kiểm tra đồng thời.

| Nhóm hàng | Dữ liệu cần có trước phân công | Điều kiện đủ tư cách nhận việc | Kiểm soát khi kết thúc |
|---|---|---|---|
| Có thu hộ (COD) | Số tiền còn phải thu, đồng tiền, phương thức được phép, phân bổ khi giao một phần, thời hạn nộp tiền | Được phép thu hộ; còn hạn mức; có khả năng ghi nhận biên nhận và bàn giao tiền | Bằng chứng thu tiền, bảng kê, khoản đã nộp, phần chênh lệch |
| Giá trị cao | Giá trị dùng để tính trách nhiệm, nguồn xác nhận, ngưỡng phân loại, yêu cầu niêm phong | Người được phê duyệt nhận nhóm hàng; còn hạn mức hàng đang giữ; đáp ứng cách bảo quản và bàn giao | Người nhận hợp lệ; niêm phong; bằng chứng giao; chuỗi bàn giao đầy đủ |
| Có điều kiện giao | Điều kiện có cấu trúc, phạm vi áp dụng, ai có quyền đổi, bằng chứng phải lấy | Đáp ứng toàn bộ điều kiện bắt buộc trong thời gian tuyến có thể thực hiện | Chứng minh từng điều kiện bắt buộc đã được thỏa mãn |

### 2.1. COD không phải giá trị hàng hóa

Một kiện được khai giá 8.000.000 đồng có thể chỉ còn phải thu 700.000 đồng vì người mua đã thanh toán phần còn lại. Một kiện giá trị thấp hơn có thể phải thu toàn bộ giá bán. Hạn mức giữ hàng và hạn mức giữ tiền vì vậy không dùng chung một cột.

Cũng không được cộng cước, phí phát sinh hoặc khoản phạt vào tiền thu hộ nếu chưa có quy tắc và chỉ dẫn hợp lệ. Cần tách rõ tiền hàng thu hộ người gửi, phí dịch vụ thu tại nơi nhận và các khoản khác được phép thu. Những khoản đó có thể có người thụ hưởng và lịch đối soát khác nhau.

### 2.2. Giá trị cao phải có căn cứ định lượng

Nhãn “giá trị cao” cần dẫn đến một chính sách cụ thể, chẳng hạn:

- Giá trị dùng xét ngưỡng là giá trị khai báo đã được chấp nhận, không phải COD.
- Từ 5.000.000 đồng trở lên, nhân viên phải nằm trong danh sách được phép nhận hàng giá trị cao.
- Tất cả kiện đang giữ đều được cộng vào tổng giá trị chịu trách nhiệm, không chỉ các kiện gắn nhãn giá trị cao.
- Kiện phải được bàn giao trực tiếp, kiểm niêm phong và ghi nhận bằng chứng theo quy định nội bộ.

Nếu thiếu giá trị dùng tính trách nhiệm, không tự điền bằng COD hoặc bằng 0. Kiện cần được giữ ở hàng chờ làm rõ nếu thiếu dữ liệu đó khiến không thể kiểm tra hạn mức.

### 2.3. Điều kiện giao phải đọc được và kiểm tra được

“Hàng đặc biệt, giao cẩn thận” không đủ làm quy tắc phân công. Cần chuyển thành điều kiện có ý nghĩa vận hành:

| Ghi chú ban đầu | Cách biểu diễn có thể kiểm tra |
|---|---|
| Giao đúng giờ | Cửa sổ giao 14:00–16:00 theo giờ địa phương của điểm nhận; sự kiện xác nhận giao phải nằm trong cửa sổ này |
| Không giao bảo vệ | Chỉ giao cho người nhận hoặc người được ủy quyền theo danh sách đã xác minh; không để tại quầy bảo vệ |
| Giữ nguyên hộp | Không mở bao bì vận chuyển; kiểm tình trạng niêm phong ở lần nhận và lần giao |
| Hàng dễ vỡ | Yêu cầu phương tiện, vị trí xếp và thao tác bàn giao đã được đơn vị vận chuyển quy định cho nhóm này |
| Cần mã xác nhận | Phải kiểm tra mã qua cơ chế được phê duyệt; ảnh chụp màn hình hoặc lời nhắn của người nhận không thay thế xác thực |

Phân biệt **ràng buộc bắt buộc** với **ưu tiên mềm**. “Không để hàng qua đêm trên xe” có thể là ràng buộc bắt buộc; “ưu tiên giao buổi sáng” có thể chỉ là sở thích nếu hợp đồng không cam kết. Không để thuật toán tối ưu tuyến tự hạ ràng buộc bắt buộc thành ưu tiên.

## 3. Dữ liệu đầu vào của một quyết định phân công

Một quyết định đáng tin cần ảnh chụp dữ liệu tại cùng thời điểm, thay vì ghép số kiện hiện tại với hạn mức của đầu ca.

### 3.1. Hồ sơ kiện và chỉ dẫn dịch vụ

Tối thiểu cần có mã kiện, mã vận đơn, địa chỉ, cửa sổ giao, quy tắc giao một phần, COD còn phải thu, giá trị chịu trách nhiệm, yêu cầu niêm phong, bằng chứng bắt buộc và người có quyền nhận hàng. Ghi nhận phiên bản chỉ dẫn để biết nhân viên đã nhận hướng dẫn nào.

Chỉ hiển thị cho nhân viên các dữ liệu người nhận cần thiết để giao hàng. Việc phải kiểm tra người được ủy quyền không tự động cho phép sao chụp toàn bộ giấy tờ cá nhân hoặc lưu chúng trong ảnh bằng chứng.

### 3.2. Hồ sơ nhân viên và tuyến

- Ca làm, vùng phục vụ, tuyến đang nhận và thời gian còn lại.
- Quyền nhận COD, quyền nhận hàng giá trị cao và thời hạn hiệu lực của các quyền đó.
- Hạn mức tiền mặt, hạn mức giá trị hàng, số kiện, khối lượng và thể tích.
- Số hàng, tiền đang giữ và các nhiệm vụ đã giữ chỗ nhưng chưa bàn giao.
- Phương tiện, thiết bị và khả năng thực hiện điều kiện giao.
- Khoản nộp tiền đã được xác nhận; khoản đang khai báo chờ kiểm đếm không được coi như đã giảm trách nhiệm tiền.
- Cảnh báo chặn phân công còn hiệu lực, có lý do và người quyết định.

Không chỉ kiểm tra “nhân viên có ứng dụng”. Nếu bằng chứng giao bắt buộc phải xác thực trực tuyến mà điểm giao không có kết nối phù hợp và không có phương án thay thế được phê duyệt, tuyến đó chưa đáp ứng điều kiện dịch vụ.

### 3.3. Dữ liệu bàn giao và tiền

Nhật ký quét mã xác định các kiện đã bàn giao, nhưng một lần quét đơn lẻ không tự chứng minh bên nhận đã chấp nhận trách nhiệm. Cần quy định rõ quét của bên nào, xác nhận của bên nào và điều kiện hoàn tất biên bản.

Bảng kê thu hộ cần gắn đến ít nhất mã vận đơn, mã kiện hoặc nhóm kiện thu chung, mã lần giao, người thu, số tiền, phương thức, thời điểm và trạng thái đối soát. Tránh chỉ lưu một tổng tiền cuối tuyến không truy ngược được về các khoản thành phần.

## 4. Kiểm tra điều kiện và tính hạn mức trước khi chọn người

### 4.1. Thứ tự ra quyết định

1. **Kiểm tra quyền xuất giao:** hàng đã sẵn sàng ở kho, đúng vị trí, chưa bị giữ xử lý và chỉ dẫn đủ rõ.
2. **Kiểm tra tính toàn vẹn nhóm kiện:** nhóm bắt buộc giao cùng phải có đủ kiện và đủ năng lực vận chuyển.
3. **Lọc người đủ tư cách:** quyền COD, hàng giá trị cao, phương tiện, thiết bị, ca và vùng phục vụ.
4. **Kiểm tra hạn mức sau phân công:** tính cả trách nhiệm hiện hữu và phần đã giữ chỗ cho các nhiệm vụ khác.
5. **Kiểm tra khả năng thực hiện điều kiện:** giờ hẹn, địa điểm, người nhận, bằng chứng và đường bàn giao nếu giao thất bại.
6. **Tối ưu trong tập phương án hợp lệ:** quãng đường, thời gian, cân bằng tải hoặc chi phí.
7. **Giữ chỗ, chấp nhận nhiệm vụ và bàn giao:** kiểm tra lại các điều kiện còn biến động trước khi xác nhận giao hàng khỏi kho.

Sơ đồ sau tách quyết định phân công khỏi sự kiện nhận trách nhiệm thực tế. Nhánh không đạt luôn trả về nguyên nhân để điều phối xử lý, không tự hạ điều kiện bắt buộc.

```mermaid
flowchart TD
    A["Tập kiện và chỉ dẫn đã xác nhận"] --> B{"Được xuất giao và đủ nhóm kiện?"}
    B -->|Không| X["Chờ xử lý, ghi rõ lý do"]
    B -->|Có| C["Lọc quyền COD, hàng giá trị cao và năng lực"]
    C --> D{"Còn ứng viên đáp ứng điều kiện giao?"}
    D -->|Không| X
    D -->|Có| E["Tính tiền mặt, giá trị hàng và giữ chỗ hiện hữu"]
    E --> F{"Đạt mọi hạn mức sau phân công?"}
    F -->|Không| X
    F -->|Có| G["Chọn tuyến trong tập phương án hợp lệ"]
    G --> H["Kiểm tra phiên bản và xác nhận giữ chỗ"]
    H --> I{"Giữ chỗ còn hợp lệ và nhân viên chấp nhận?"}
    I -->|Không| X
    I -->|Có| J["Quét từng kiện và xác nhận bàn giao hai bên"]
    J --> K["Ghi nhận người giữ kiện và theo dõi lần giao"]
```

Nếu không còn ứng viên hợp lệ, kết quả đúng là “chưa thể phân công” kèm nguyên nhân. Không ép chọn người gần nhất rồi để nhân viên tự thương lượng thay đổi điều kiện tại cửa nhà người nhận.

### 4.2. Hai loại số dư cần tính tách biệt

Ví dụ một chính sách nội bộ dùng các công thức sau:

```text
Tiền mặt đang chịu trách nhiệm
= tiền COD thực tế đã thu bằng tiền mặt
  - tiền đã nộp và được bên nhận tiền xác nhận
  - các điều chỉnh tiền đã được phê duyệt, có chứng từ

Mức tiền mặt dự kiến sau phân công
= tiền mặt đang chịu trách nhiệm
  + COD tiền mặt tối đa còn có thể thu của việc đã nhận/đã giữ chỗ
  + COD tiền mặt tối đa của việc đề xuất mới

Giá trị hàng dự kiến chịu trách nhiệm
= tổng giá trị các kiện còn đang giữ
  + tổng giá trị các kiện đã giữ chỗ nhưng chưa nhận
  + tổng giá trị các kiện đề xuất nhận mới
```

Trong công thức thứ hai, “COD còn có thể thu” không bao gồm khoản đã thu nằm trong số dư tiền mặt hiện tại. Một khoản không được xuất hiện ở cả hai vế thành phần.

Với thanh toán chuyển khoản, chỉ loại phần COD đó khỏi dự phòng tiền mặt khi chính sách xác định rõ phương thức này bắt buộc hoặc tiền đã được xác nhận qua nguồn tin cậy. Nếu người nhận còn quyền đổi sang tiền mặt, phải dự phòng trường hợp đó. Ảnh biên lai người nhận đưa không đủ để kết luận tiền đã vào tài khoản thu hộ.

Những công thức này là mô hình cho một chính sách cụ thể. Khi đơn vị quy định riêng hạn mức theo một kiện, theo tuyến, theo nhân viên hoặc theo tổng COD bất kể phương thức, phải mô hình hóa thành các phép kiểm tra riêng, không âm thầm thay đổi ý nghĩa của hạn mức.

### 4.3. Giữ chỗ tránh vượt hạn mức do phân công đồng thời

Hai điều phối viên có thể cùng thấy nhân viên còn 800.000 đồng hạn mức. Nếu mỗi người giao thêm 600.000 đồng COD mà không giữ chỗ, cả hai thao tác riêng lẻ đều có vẻ hợp lệ nhưng tổng thể đã vượt mức.

Quyết định phân công cần giữ chỗ năng lực theo phiên bản. Khi xác nhận:

- Kiện chưa có nhiệm vụ hoạt động xung đột.
- Số dư sau cộng các giữ chỗ vẫn đạt mọi hạn mức.
- Phiên bản chỉ dẫn và quyền của nhân viên chưa thay đổi theo hướng làm nhiệm vụ không hợp lệ.
- Việc giữ chỗ hàng, COD và sức chứa được xác nhận nhất quán.

Giữ chỗ hết hạn chỉ được tự giải phóng khi chưa xảy ra bàn giao vật lý. Nếu thực tế đã giao hàng ra khỏi kho nhưng xác nhận bị treo, phải xử lý như ngoại lệ bàn giao chưa rõ trách nhiệm, không đưa kiện trở lại danh sách hàng rảnh.

## 5. Từ phân công đến đóng trách nhiệm

Không dùng một cột trạng thái để biểu diễn đồng thời hàng hóa, nhiệm vụ, lần giao và tiền.

| Trục theo dõi | Ví dụ trạng thái | Bằng chứng chuyển trạng thái |
|---|---|---|
| Nhiệm vụ | Đề xuất → Giữ chỗ → Nhân viên chấp nhận → Đã bàn giao → Kết thúc hoặc hủy | Quyết định điều phối, chấp nhận nhiệm vụ, biên bản bàn giao |
| Kiện hàng | Sẵn sàng xuất giao → Đang do nhân viên giữ → Đã giao người nhận hoặc đã bàn giao về điểm xử lý | Quét kiện đúng phiên bản bàn giao, xác nhận người nhận hoặc bên nhận lại |
| Lần giao | Chưa thực hiện → Đang thực hiện → Thành công hoặc không thành công | Mã lần giao, thời điểm, lý do, bằng chứng tương ứng |
| Thu hộ | Chưa phát sinh khoản thu → Đã thu → Đã nộp chờ kiểm → Đối soát đủ hoặc có chênh lệch | Biên nhận thu, giao dịch xác thực, bảng kê và biên bản nhận tiền |

“Đã thu” không có nghĩa mọi điều kiện giao đã đạt. “Đã giao” cũng không có nghĩa tiền đã đối soát xong. Các điều kiện chéo phải kiểm tra rõ: với COD bắt buộc thu trước khi giao, không được xác nhận giao thành công khi khoản phải thu chưa có kết quả thu hợp lệ.

### 5.1. Bàn giao đầu tuyến

Nhân viên quét từng kiện, đối chiếu danh sách, tình trạng niêm phong, COD, chỉ dẫn và thiết bị cần dùng. Kho và nhân viên xác nhận tập kiện thực giao. Kiện thiếu không được đánh dấu “nhân viên đã nhận” theo tổng số kiện dự kiến.

Nếu chỉ bàn giao được một phần nhóm được phép tách, cập nhật lại nhiệm vụ và phần giữ chỗ tương ứng. Nếu nhóm không được tách, giữ cả nhóm lại chờ xử lý. Mọi điều chỉnh phải chỉ ra kiện bị loại, lý do và người xác nhận.

### 5.2. Đổi người giao giữa tuyến

Thay tên nhân viên trên màn hình không chuyển trách nhiệm vật lý. Quy trình cần:

1. Xác định kiện và số tiền thực tế liên quan đến lần chuyển giao.
2. Kiểm tra người nhận mới còn đủ tư cách, hạn mức và khả năng đáp ứng giờ hẹn.
3. Tạo lần bàn giao hoặc điểm hẹn bàn giao được phép; hai bên kiểm đếm và xác nhận.
4. Cập nhật phiên bản phân công cho đúng tập kiện đã được nhận.
5. Kết thúc trách nhiệm hàng của người cũ theo biên bản, không xóa lịch sử.

Tiền COD đã thu vẫn thuộc trách nhiệm người thu cho đến khi có chứng từ nộp hoặc bàn giao tiền riêng được phép. Không tự chuyển tiền phải nộp sang người giao mới chỉ vì đã đổi người giữ các kiện chưa giao.

### 5.3. Điều kiện không đáp ứng ở điểm giao

Người nhận đề nghị “để bảo vệ nhận giúp” không thay thế được chỉ dẫn cấm giao bảo vệ. Nhân viên cần ghi nhận kết quả không thành công hoặc chờ hướng dẫn đúng quy trình. Nếu dịch vụ cho phép thay đổi người nhận, phải có người có thẩm quyền xác nhận thay đổi, lưu phiên bản và thông báo lại nhiệm vụ. Không sửa chỉ dẫn cũ để làm cho một lần giao đã sai trở thành đúng trên hồ sơ.

## 6. Sản phẩm mẫu: vừa thu hộ, vừa giá trị cao, vừa có giờ hẹn

### 6.1. Dữ kiện và chính sách giả định

Đơn hàng `DH-218` được vận chuyển theo vận đơn `VD-218`, gồm hai kiện:

| Kiện | Nội dung hàng thông thường | Giá trị chịu trách nhiệm | COD được phân bổ nếu giao một phần |
|---|---|---:|---:|
| `K-218-01` | Thiết bị điện tử còn niêm phong | 8.000.000 đồng | 700.000 đồng |
| `K-218-02` | Phụ kiện đóng hộp | 1.200.000 đồng | 500.000 đồng |
| **Tổng** | | **9.200.000 đồng** | **1.200.000 đồng** |

Chỉ dẫn đã được người gửi xác nhận trước xuất giao:

- Được giao một phần theo đúng phân bổ COD trong bảng. Không tự chia COD theo tỷ lệ giá trị hàng.
- Cả hai kiện chỉ giao 14:00–16:00 tại điểm nhận, không giao bảo vệ, không để hàng không có người nhận.
- `K-218-01` thuộc nhóm giá trị cao theo ngưỡng 5.000.000 đồng; phải còn niêm phong và có bằng chứng người nhận hợp lệ theo chính sách của dịch vụ.
- COD của hai kiện thu bằng tiền mặt; không có khoản phí khác thu tại điểm giao trong ví dụ.

Tại thời điểm xét phân công, không có giữ chỗ khác ngoài các số dưới đây:

| Tiêu chí | Nhân viên An | Nhân viên Bình |
|---|---:|---:|
| Tiền mặt COD đang giữ | 600.000 đồng | 1.400.000 đồng |
| COD chưa thu của các việc khác | 0 đồng | 0 đồng |
| Hạn mức tiền mặt dự kiến | 2.000.000 đồng | 2.000.000 đồng |
| Giá trị hàng khác đang giữ | 1.000.000 đồng | 3.000.000 đồng |
| Hạn mức giá trị hàng | 12.000.000 đồng | 10.000.000 đồng |
| Được nhận COD và hàng giá trị cao | Có | Có |
| Đáp ứng sức chứa, thiết bị, giờ hẹn | Có | Có |

### 6.2. Quyết định phân công

Với An:

```text
Tiền mặt dự kiến = 600.000 + 1.200.000 = 1.800.000 đồng ≤ 2.000.000 đồng
Giá trị hàng dự kiến = 1.000.000 + 9.200.000 = 10.200.000 đồng ≤ 12.000.000 đồng
```

An đạt cả hai hạn mức và các điều kiện còn lại. Điều phối có thể giữ chỗ hai kiện cho An rồi tiến hành bàn giao.

Với Bình:

```text
Tiền mặt dự kiến = 1.400.000 + 1.200.000 = 2.600.000 đồng > 2.000.000 đồng
Giá trị hàng dự kiến = 3.000.000 + 9.200.000 = 12.200.000 đồng > 10.000.000 đồng
```

Bình không hợp lệ dù có thể đang ở gần địa chỉ hơn. Nếu đề xuất cho Bình nộp bớt tiền trước, vẫn phải giải quyết riêng việc vượt hạn mức giá trị hàng. Nộp tiền không làm giảm số hàng đang giữ.

### 6.3. Giao một phần trong giờ hẹn

Giả sử lần giao `LG-218-1` diễn ra lúc 14:40:

- Người nhận hợp lệ nhận `K-218-01`; niêm phong và bằng chứng giao đạt yêu cầu.
- Người nhận chưa nhận `K-218-02`; nhân viên ghi lý do phù hợp với sự việc thực tế, không ghi “đã giao” kiện này.
- An thu đúng 700.000 đồng theo phân bổ đã được duyệt.

Kết quả cần thể hiện:

| Đối tượng | Kết quả đúng |
|---|---|
| `K-218-01` | Đã giao; khoản COD 700.000 đồng đã thu, chưa mặc nhiên đã nộp |
| `K-218-02` | Chưa giao; vẫn do An giữ cho đến một bàn giao tiếp theo có xác nhận |
| `VD-218` | Giao một phần, còn một kiện chưa giao |
| `DH-218` | Có thể nhận kết quả giao một phần từ hệ thống vận chuyển; chưa được suy ra toàn bộ nghĩa vụ thương mại đã hoàn tất |
| COD của phần chưa giao | 500.000 đồng còn phải thu khi giao phần đó; không phải tiền An đã thu thiếu |

Sau khi kết quả giao đã được hệ thống chấp nhận, tiền mặt An đang chịu trách nhiệm là `600.000 + 700.000 = 1.300.000 đồng`. Dự phòng cho phần chưa giao là 500.000 đồng, nên tiền mặt dự kiến vẫn là `1.300.000 + 500.000 = 1.800.000 đồng`.

Giá trị hàng còn do An giữ là `1.000.000 + 1.200.000 = 2.200.000 đồng`, với giả định các kiện khác không thay đổi. Nếu bằng chứng mới chỉ lưu trên thiết bị khi mất mạng, chính sách thận trọng có thể chưa giải phóng hạn mức trên hệ thống trung tâm cho đến khi kết quả được xác nhận.

Nếu chỉ dẫn ban đầu không cho phép giao một phần hoặc chưa phân bổ COD, không được áp dụng cách xử lý trên. Cần giữ kết quả ở trạng thái ngoại lệ để xin chỉ dẫn hợp lệ; không tự thu 700.000 đồng vì nhân viên ước lượng như vậy là hợp lý.

### 6.4. Bàn giao cuối tuyến và lệch tiền

Giả sử không có thay đổi nào khác trong số hàng và tiền của An. Lúc 16:30, An bàn giao `K-218-02` về điểm xử lý và hai bên xác nhận nhận đủ kiện, niêm phong còn nguyên. Điều này kết thúc trách nhiệm giữ kiện đó của An, nhưng **không có nghĩa đã hoàn hàng về người gửi**.

Bảng kê tiền cần thể hiện:

| Khoản | Số tiền |
|---|---:|
| COD đã thu trước nhiệm vụ này, còn chưa nộp | 600.000 đồng |
| COD đã thu từ `K-218-01` | 700.000 đồng |
| Tổng tiền mặt phải bàn giao | 1.300.000 đồng |
| Tiền thực nhận qua kiểm đếm | 1.250.000 đồng |
| Chênh lệch thiếu cần xử lý | 50.000 đồng |

Khoản 500.000 đồng của `K-218-02` không nằm trong số phải nộp vì kiện chưa giao và chưa thu tiền. Cũng không được phân bổ tùy tiện khoản thiếu 50.000 đồng vào một vận đơn nào để đóng bảng kê.

Kết thúc ca có thể là “đã bàn giao đủ hàng còn lại, tiền có chênh lệch 50.000 đồng chờ xử lý”. Phần chênh lệch tiếp tục thuộc hồ sơ trách nhiệm của An theo chính sách đã phê duyệt. Không xóa khoản này khi đóng tuyến.

### 6.5. Bộ quyết định và tiêu chí nghiệm thu hoàn chỉnh

Dưới đây là sản phẩm đặc tả cho đúng kịch bản trên, không phải một tình huống cộng thêm. Phiếu phân công phải liên kết `DH-218`, `VD-218`, danh sách hai kiện, nhân viên An, phiên bản chỉ dẫn, số dư đầu vào và các biên bản bàn giao thực tế. Mã lần giao `LG-218-1` dùng để nối bằng chứng giao cho người nhận với khoản thu 700.000 đồng; khoản COD 600.000 đồng từ trước vẫn có nguồn riêng trong bảng kê.

| Quy tắc | Điều kiện / sự kiện đầu vào | Quyết định và đầu ra nghiệm thu |
|---|---|---|
| R1 — Chọn người | Hai kiện đủ quyền xuất giao; An còn quyền và đáp ứng giờ hẹn | Cho phép giữ chỗ cho An: COD 1.200.000 đồng, giá trị hàng 9.200.000 đồng. Lưu số dư sau phân công 1.800.000 đồng và 10.200.000 đồng; chưa ghi đã nhận kiện |
| R2 — Nhận tại kho | Hai bên xác nhận đúng hai kiện và niêm phong | Chuyển trách nhiệm vật lý của đúng hai kiện cho An; chuyển giữ chỗ sang trách nhiệm đang có, không cộng một lần nữa |
| R3 — Giao phần được phép | Lúc 14:40, người nhận hợp lệ nhận `K-218-01`, bằng chứng đạt và khoản thu 700.000 đồng hợp lệ | Ghi kiện thứ nhất đã giao, kiện thứ hai chưa giao, vận đơn giao một phần. Tiền mặt 1.300.000 đồng và COD có thể thu còn 500.000 đồng; mức dự kiến vẫn 1.800.000 đồng |
| R4 — Nhận lại kiện chưa giao | Lúc 16:30, điểm xử lý và An xác nhận nhận lại `K-218-02` | Kết thúc giữ kiện này của An, giải phóng dự phòng COD 500.000 đồng khỏi tuyến của An; nghĩa vụ thu hộ của kiện cho lần giao sau vẫn còn. Không ghi đã hoàn người gửi |
| R5 — Kiểm đếm cuối ca | Bảng kê phải nộp 1.300.000 đồng; bên nhận xác nhận thực nhận 1.250.000 đồng | Ghi khoản đã nộp 1.250.000 đồng và hồ sơ thiếu 50.000 đồng cần giải trình/xử lý. Không cộng khoản thiếu thành một khoản phải nộp thứ hai và không đổi kết quả giao `K-218-01` |
| R6 — Ngoại lệ | Người nhận muốn giao bảo vệ hoặc thiếu bằng chứng bắt buộc | Không dùng R3 để hoàn tất giao. Ghi nhận thực tế, giữ trách nhiệm chưa được đóng và chuyển xử lý theo thẩm quyền; chỉ dẫn mới phải có phiên bản riêng |

Các điểm phân tích thiết kế quyết định chất lượng đặc tả:

1. **Tách COD và giá trị hàng:** An được chọn do đạt cả hai phép kiểm tra, không do tổng COD thấp hơn giá trị khai báo. Vì vậy nộp tiền không làm Bình đạt hạn mức hàng.
2. **Tách giữ chỗ khỏi nhận hàng:** R1 bảo vệ năng lực trước phân công đồng thời, còn R2 mới xác lập người đang giữ kiện. Cách tách này tránh vừa thất thoát trách nhiệm vật lý vừa tính trùng hạn mức.
3. **Đóng theo từng trục và từng kiện:** R3–R5 giữ nguyên sự thật giao hàng khi phát sinh tiền thiếu; phần COD chưa thu 500.000 đồng không bị biến thành thiếu tiền của An. Từ bảng kê phải truy ngược được khoản đã thu và bằng chứng của đúng lần giao.
4. **Giữ nhánh không đủ điều kiện:** R6 không cho phép chỉ tiêu giao thành công thay thế xác minh người nhận. Nếu bằng chứng chỉ lưu ngoại tuyến, việc giải phóng hạn mức phải đợi kiểm tra theo chính sách đã nêu ở phần 6.3 và 7.4.

## 7. Nhật ký sự kiện và các ngoại lệ làm sai phân công

### 7.1. Dấu vết cần đủ để dựng lại sự việc

Một sự kiện liên quan đến giao hàng hoặc tiền nên cho biết:

- Mã sự kiện duy nhất, loại sự kiện và mã thiết bị hoặc nguồn phát sinh.
- Mã kiện, vận đơn, nhiệm vụ, phiên bản phân công và mã lần giao liên quan.
- Người thao tác, bên giao và bên nhận trách nhiệm nếu là bàn giao.
- Thời điểm thực tế xảy ra, thời điểm hệ thống nhận được và thứ tự cục bộ nếu có.
- Kết quả, lý do, số tiền và phương thức đối với sự kiện tiền.
- Tham chiếu bằng chứng, kết quả kiểm tra và sự kiện bị đính chính nếu có.

Không cần đưa toàn bộ thông tin này lên một màn hình nhân viên. Nhưng khi có khiếu nại, bộ phận vận hành phải trả lời được: ai đang giữ kiện, chỉ dẫn nào có hiệu lực, có khoản tiền nào phát sinh và bằng chứng nào xác nhận.

### 7.2. Quét trùng không được làm tăng hàng hay tiền

Quét lại `K-218-01` trong cùng lần bàn giao có thể do thiết bị gửi lại khi chưa nhận phản hồi. Hệ thống cần trả lại kết quả đã xử lý thay vì tạo thêm một lần nhận kiện.

Đối với sự kiện thu COD, gửi lại cùng mã giao dịch không được sinh khoản thu mới. Tuy nhiên, không loại mọi sự kiện lặp chỉ theo mã kiện: một kiện có thể có nhiều lần giao thật, nhiều lần bàn giao thật và một sự kiện đính chính có căn cứ. Khóa chống trùng cần gắn đúng ngữ cảnh nghiệp vụ, như mã lần bàn giao hoặc lần giao, loại sự kiện và định danh giao dịch.

Chống trùng truyền dữ liệu không đủ để ngăn hai người dùng tạo hai khoản thu khác mã. Còn cần kiểm tra khoản phải thu còn mở và tổng tiền đã được chấp nhận, để không ghi nhận thu COD vượt nghĩa vụ hiện hành nếu chưa có ngoại lệ được phép.

### 7.3. Sự kiện đến sai thứ tự

Thiết bị có thể gửi kết quả giao trước, rồi mới gửi sự kiện nhận hàng ở kho do mất kết nối. Không nên xử lý bằng quy tắc “bản tin đến sau luôn thắng”.

Cần kiểm tra quan hệ trước–sau của nghiệp vụ:

- Nhân viên có phiên bản phân công hợp lệ lúc thực hiện không?
- Có bằng chứng nhận trách nhiệm đối với kiện trước lúc giao không?
- Kết quả người nhận và tiền có đủ điều kiện chấp nhận không?
- Bản tin muộn có phải chỉ bổ sung dấu vết còn thiếu hay đang mâu thuẫn với một bàn giao đã xác nhận khác?

Sự kiện thiếu tiền đề có thể được giữ chờ kiểm tra. Bản tin cũ “đang giao” không được kéo lùi kiện đã giao thành công. Nếu thực tế dữ liệu nhập sai, dùng đính chính có liên kết và phê duyệt phù hợp, không xóa dấu vết hoặc sửa thời gian để ép đúng thứ tự.

### 7.4. Mất kết nối không làm mất trách nhiệm

Trước khi ra tuyến, nhân viên cần có bản chỉ dẫn đã được xác nhận, danh sách kiện, COD và giới hạn thao tác khi không có mạng. Trong thời gian ngoại tuyến:

- Không tự nhận thêm kiện ngoài danh sách được phép vì chưa nhìn thấy tổng giữ chỗ mới nhất.
- Ghi sự kiện và bằng chứng cục bộ với mã ổn định để gửi lại an toàn.
- Không coi ảnh chuyển khoản là tiền đã được xác nhận nếu thiếu kiểm chứng cần thiết.
- Nếu điều kiện giao bắt buộc xác thực trực tuyến, không hạ chuẩn bằng chứng chỉ để hoàn thành chỉ tiêu giao.
- Không tự giải phóng hạn mức ở trung tâm dựa trên một trạng thái chưa được tiếp nhận.

Khi có mạng, đồng bộ phải đối chiếu phiên bản phân công. Giả sử điều phối đã hủy nhiệm vụ trên hệ thống nhưng kiện vẫn thực tế do nhân viên giữ: hệ thống cần mở xung đột trách nhiệm, xác minh bàn giao và xử lý chỉ dẫn mới. Không tự kết luận kiện đã về kho chỉ vì nhiệm vụ cũ bị hủy.

## 8. Quyền quyết định, cảnh báo và tiêu chí nghiệm thu

### 8.1. Ai được phép thay đổi điều gì?

| Thay đổi | Kiểm soát nghiệp vụ cần mô tả |
|---|---|
| Chọn nhân viên trong tập đủ điều kiện | Điều phối được thực hiện trong phạm vi phụ trách; lưu người thao tác |
| Tăng hạn mức hàng hoặc COD | Vai trò được ủy quyền phê duyệt, số tiền, thời hạn và phạm vi cụ thể; không tự vượt chỉ vì tuyến gấp |
| Cho phép giao một phần hoặc sửa COD | Chỉ dẫn từ chủ thể có quyền, lưu phiên bản; các khoản đã thu không bị viết lại âm thầm |
| Đổi người nhận hoặc khung giờ | Xác minh yêu cầu theo chính sách dịch vụ; kiểm tra lại khả năng tuyến trước khi cam kết |
| Đính chính kết quả giao hoặc khoản thu | Giữ dấu vết gốc, lý do, bằng chứng và người phê duyệt theo mức rủi ro |
| Đóng chênh lệch tiền | Có căn cứ nghiệp vụ và chứng từ; không coi ghi chú tự do là thanh toán |

Một ngoại lệ được phê duyệt vẫn phải nhìn thấy trong lịch sử. “Cho phép bỏ qua cảnh báo” cần chỉ ra cảnh báo nào, trong bao lâu và ai nhận trách nhiệm; không phải quyền bỏ qua mọi điều kiện của lô hàng.

### 8.2. Các ca nghiệm thu trọng tâm

| Tình huống | Dữ kiện và thao tác | Kết quả cần quan sát |
|---|---|---|
| Đạt toàn bộ điều kiện | Phân công hai kiện ví dụ cho An | Giữ chỗ 1.200.000 đồng COD và 9.200.000 đồng giá trị hàng; chỉ chuyển sang đã nhận hàng khi bàn giao được xác nhận |
| Vượt hai hạn mức | Phân công cùng nhóm cho Bình | Không xác nhận phân công; chỉ rõ vượt tiền mặt 600.000 đồng và vượt giá trị hàng 2.200.000 đồng |
| Hai điều phối viên cùng giao việc | Cùng nhân viên còn 800.000 đồng hạn mức, hai việc mỗi việc 600.000 đồng | Không thể đồng thời xác nhận cả hai; lần kiểm tra sau phải tính giữ chỗ của lần trước |
| Thiếu một kiện khi xuất kho | Danh sách hai kiện, thực giao chỉ một kiện | Không đánh dấu đã nhận đủ; áp dụng đúng quy tắc cho phép tách hoặc giữ cả nhóm |
| Thiếu quyền hàng giá trị cao | Nhân viên còn hạn mức nhưng quyền nhận nhóm hàng đã hết hiệu lực | Bị chặn; số dư tài chính tốt không thay thế quyền nhận hàng |
| Giao một phần được phép | Chỉ giao `K-218-01`, có bằng chứng và thu 700.000 đồng | Kiện thứ nhất đã giao, kiện thứ hai chưa giao; vận đơn giao một phần; không phát sinh khoản thiếu COD 500.000 đồng |
| Giao một phần chưa được phép | Cùng thao tác nhưng không có chỉ dẫn cho phép hoặc không có phân bổ COD | Không tự hoàn tất theo công thức của ví dụ; yêu cầu xử lý ngoại lệ có thẩm quyền |
| Người nhận đề nghị giao bảo vệ | Chỉ dẫn hiện hành cấm giao bảo vệ | Không xác nhận giao thành công theo đề nghị miệng; ghi nhận kết quả đúng thực tế |
| Quét nhận hàng hoặc gửi khoản thu lặp | Gửi lại cùng mã sự kiện đã thành công | Trả kết quả cũ; không tăng số kiện, không tăng tiền hoặc giữ chỗ lần nữa |
| Trạng thái đến sai thứ tự | Kết quả giao đã hợp lệ, sau đó đến bản tin “đang giao” cũ | Không kéo lùi trạng thái; giữ nhật ký và xử lý quan hệ sự kiện |
| Thiếu xác thực khi mất mạng | Kiện yêu cầu xác thực trực tuyến nhưng không thực hiện được | Không hạ chuẩn sang xác nhận miệng; báo nguyên nhân chưa đủ điều kiện hoàn tất |
| Đổi người nhưng chưa bàn giao | Chỉ thay tên trên màn hình | Không tự giải phóng trách nhiệm hàng và tiền của người cũ |
| Bàn giao về điểm xử lý | Nhận lại `K-218-02` và xác nhận hai bên | Kết thúc giữ kiện của An; chưa đánh dấu hoàn về người gửi |
| Lệch tiền cuối ca | Phải nộp 1.300.000 đồng, kiểm đếm nhận 1.250.000 đồng | Lập chênh lệch thiếu 50.000 đồng; không thay đổi sự thật giao hàng hoặc xóa khoản phải xử lý |

Các ca nghiệm thu phải đối chiếu ít nhất bốn nguồn: quyết định phân công, nhật ký bàn giao/quét mã, bằng chứng giao hàng và bảng kê COD. Chỉ kiểm tra màu trạng thái trên màn hình sẽ bỏ sót các sai lệch trách nhiệm.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Lấy COD 700.000 đồng làm giá trị của `K-218-01` | Gộp nghĩa vụ tiền với giá trị chịu trách nhiệm; bỏ lọt hàng 8.000.000 đồng khỏi kiểm tra quyền và hạn mức | Lưu hai trường có nguồn riêng; xét quyền giá trị cao theo 8.000.000 đồng và dự phòng tiền theo 700.000 đồng |
| Chọn Bình vì gần điểm nhận rồi mới kiểm hạn mức | Đưa tối ưu tuyến lên trước điều kiện bắt buộc; phương án vượt cả hai giới hạn | Chặn trước bước tối ưu, hiển thị từng mức vượt; chỉ xét lại sau khi các điều kiện được giải quyết có căn cứ |
| Coi phân công trên màn hình là đã nhận hàng | Nhầm quyết định với bàn giao vật lý; kiện thiếu vẫn bị tính đã rời kho | Yêu cầu quét từng kiện và xác nhận hai bên; chỉ tập kiện thực giao mới chuyển người giữ |
| Chỉ tính số dư hiện tại, bỏ qua việc đã giữ chỗ | Hai người điều phối có thể dùng cùng phần hạn mức trống | Tính gộp trách nhiệm và giữ chỗ tại bước xác nhận; lần giữ chỗ sau phải nhìn thấy lần trước, không chấp nhận đồng thời hai việc vượt tổng |
| Đánh dấu cả vận đơn đã giao sau khi nhận một kiện | Mất trạng thái kiện còn lại và coi COD chưa phát sinh là thiếu | Áp dụng phân bổ COD đã duyệt; `K-218-01` đã giao không kéo `K-218-02` sang đã giao; tổng hợp vận đơn là giao một phần |
| Tăng khoản thu khi thiết bị gửi lại hoặc lấy bản tin đến cuối làm trạng thái mới | Nhầm sự kiện truyền lại với nghiệp vụ mới; có thể thu trùng hoặc kéo lùi kiện đã giao | Đối chiếu mã sự kiện, ngữ cảnh lần giao và khoản phải thu; kiểm tra quan hệ trước–sau, giữ bản tin mâu thuẫn chờ xử lý thay vì ghi đè |
| Đổi người giao để chuyển luôn tiền cũ hoặc đóng tuyến để xóa tiền lệch | Gộp trách nhiệm hàng và tiền; không còn người giải trình khoản thiếu | Chuyển hàng qua bàn giao riêng, chuyển tiền qua chứng từ riêng; giữ hồ sơ thiếu 50.000 đồng sau khi đóng phần hàng |
| Chấp nhận ảnh chuyển khoản hoặc lời nhắn khi không xác thực được | Hạ điều kiện bắt buộc lúc mất mạng; ghi đã thu/đã giao mà chưa đủ bằng chứng | Dùng nguồn xác nhận thanh toán và cơ chế ngoại tuyến đã được phê duyệt; nếu không đáp ứng thì ghi chưa đủ điều kiện, không tự đổi phương thức hoặc người nhận |

## Bài thực hành

Dùng đúng dữ kiện ở phần 6, xét các tình huống độc lập sau; không cộng dồn kết quả giữa các câu:

1. Trước khi nhận hai kiện, An được xác nhận đã nộp 400.000 đồng trong số tiền mặt đang giữ. Tiền mặt dự kiến sau phân công là bao nhiêu? Giá trị hàng dự kiến có thay đổi không?
2. Bình được xác nhận nộp toàn bộ 1.400.000 đồng đang giữ, nhưng không bàn giao bớt hàng. Bình đã đủ điều kiện nhận cả hai kiện chưa?
3. Hai kiện đã được giao cho An ở kho. Sau đó điều phối muốn chuyển việc cho Bình mà chưa có bàn giao vật lý. Ai còn chịu trách nhiệm với hai kiện? Tiền 600.000 đồng An thu trước đó chuyển sang ai?
4. An giao riêng `K-218-02` theo chỉ dẫn cho phép giao một phần và thu đúng COD của kiện này. Cần ghi gì ở từng kiện, vận đơn, tiền đang giữ và COD chưa thu?
5. Một khoản thu 700.000 đồng của `K-218-01` đã được chấp nhận; thiết bị gửi lại đúng sự kiện đó ba lần. Bảng kê và số dư phải thay đổi thế nào?
6. Bằng chứng giao được ghi lúc 15:50 nhưng đến hệ thống lúc 16:10 vì mất mạng. Có được chỉ dựa vào thời điểm nhận bản tin để kết luận giao ngoài khung 14:00–16:00 không? Hãy thiết kế ba tiêu chí nghiệm thu về giờ giao, phiên bản nhiệm vụ và gửi lại sự kiện, đồng thời nêu kết quả khi chưa đủ bằng chứng xác thực.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Tiền mặt còn chịu trách nhiệm là `600.000 - 400.000 = 200.000 đồng`; dự kiến sau phân công là `200.000 + 1.200.000 = 1.400.000 đồng`. Giá trị hàng vẫn là 10.200.000 đồng vì nộp tiền không làm giảm hàng đang giữ.
2. Tiền mặt dự kiến là 1.200.000 đồng, đạt hạn mức 2.000.000 đồng. Tuy nhiên giá trị hàng vẫn là 12.200.000 đồng, vượt hạn mức 10.000.000 đồng. Bình chưa đủ điều kiện nhận cả hai kiện.
3. An còn giữ trách nhiệm hàng theo bàn giao thực tế đã xác nhận. Việc đổi trên màn hình chưa thay thế bàn giao. Bình cũng đang không đạt hạn mức giá trị hàng theo dữ kiện gốc nên không thể hoàn tất nhận việc. Khoản 600.000 đồng vẫn thuộc trách nhiệm An cho đến khi nộp hoặc bàn giao tiền theo chứng từ riêng hợp lệ.
4. `K-218-02` đã giao; `K-218-01` chưa giao và còn do An giữ. Vận đơn giao một phần. Tiền mặt đang giữ là `600.000 + 500.000 = 1.100.000 đồng`; COD chưa thu là 700.000 đồng. Mức tiền mặt dự kiến vẫn là 1.800.000 đồng nếu các việc khác không đổi.
5. Không thay đổi thêm: chỉ có một khoản thu 700.000 đồng hợp lệ. Các bản gửi lại được nhận diện là lặp và trả lại kết quả đã xử lý; không tạo ba hoặc bốn khoản thu.
6. Không. Cần kiểm tra độ tin cậy của thời điểm xảy ra, bằng chứng giao, phiên bản nhiệm vụ, điều kiện dịch vụ về ghi nhận ngoại tuyến và chuỗi sự kiện nhận–giao. Nếu chính sách bắt buộc xác thực trực tuyến tại thời điểm giao thì việc đến muộn không tự khắc phục thiếu xác thực. Nếu bằng chứng và cơ chế ngoại tuyến đều hợp lệ, bản tin đến 16:10 không tự biến sự kiện 15:50 thành giao trễ.
   - **Giờ giao:** Với sự kiện thực tế lúc 15:50 có thời điểm và bằng chứng được xác minh theo cơ chế ngoại tuyến cho phép, khi nhận bản tin lúc 16:10 thì đánh giá cửa sổ 14:00–16:00 bằng thời điểm xảy ra đã xác minh, không bằng thời điểm nhận bản tin.
   - **Phiên bản nhiệm vụ:** Với kiện còn do An giữ, khi nhận kết quả theo phiên bản cũ trong lúc có thay đổi phân công, phải đối chiếu hiệu lực và chuỗi bàn giao; nếu có xung đột chưa giải quyết thì giữ chờ xác minh, không tự đóng trách nhiệm.
   - **Gửi lại sự kiện:** Với kết quả đã được chấp nhận, khi thiết bị gửi lại cùng mã sự kiện thì trả lại kết quả cũ, không tăng khoản thu hoặc giải phóng hạn mức lần nữa. Nếu thiếu xác thực bắt buộc thì kết quả ban đầu cũng chỉ được ghi nhận chờ xử lý, không trở thành hợp lệ nhờ gửi lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một đơn hàng và một nhiệm vụ phân công không phải cùng một đơn vị kiểm soát vật lý?
2. Nếu người nhận có thể đổi từ chuyển khoản sang tiền mặt tại cửa, COD đó có được bỏ khỏi dự phòng tiền mặt khi phân công không? Vì sao?
3. Nhân viên còn đủ cả hai hạn mức nhưng quyền nhận hàng giá trị cao đã hết hiệu lực. Phương án còn hợp lệ không?
4. Một sự kiện giao hàng đã có đủ bằng chứng lại được gửi đến trước sự kiện nhận hàng ở kho. Vì sao không thể chỉ sắp bản tin theo thời điểm hệ thống nhận?
5. Giữ chỗ hết hạn có đủ căn cứ để đưa kiện đã bàn giao vật lý về danh sách hàng rảnh không?
6. Vì sao bằng chứng giao thành công và biên bản nhận tiền cuối ca phải được nghiệm thu riêng, dù cùng liên quan một vận đơn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đơn hàng là giao dịch thương mại, còn nhiệm vụ là quyết định phân công có thể đổi phiên bản. Kiện mới là vật thể được quét và bàn giao; một đơn có thể nhiều kiện và nhiệm vụ không chứng minh đã nhận vật thể nào.
2. Không, theo mô hình hạn mức tiền mặt của bài. Khả năng phải thu tiền mặt vẫn tồn tại nên cần dự phòng số tối đa có thể thu; chỉ loại khi phương thức không dùng tiền mặt là bắt buộc hoặc tiền đã được nguồn tin cậy xác nhận theo chính sách.
3. Không. Quyền nhận nhóm hàng là điều kiện độc lập với hạn mức; phải đổi sang người còn quyền hoặc xử lý theo thẩm quyền trước khi xác nhận, không tự coi đủ tiền là đủ tư cách.
4. Thời điểm nhận bản tin phản ánh độ trễ truyền dữ liệu, không chứng minh thứ tự bàn giao thực tế. Phải kiểm tra mã lần giao, phiên bản phân công, thời điểm xảy ra có độ tin cậy phù hợp và bằng chứng nhận trách nhiệm; thiếu tiền đề thì chờ kiểm tra chứ không tự hợp thức hóa hoặc kéo lùi trạng thái.
5. Không. Hết hạn giữ chỗ chỉ đủ để giải phóng khi chưa bàn giao thực tế; nếu đã giao kiện ra khỏi kho thì phải xác minh người giữ và hoàn tất hoặc đính chính dấu vết bàn giao. Nếu không, cùng kiện có thể bị phân công lần nữa.
6. Bằng chứng giao chứng minh việc giao đúng người, kiện và điều kiện; biên bản tiền chứng minh khoản thực nhận để đối soát. Kiện đã giao hợp lệ vẫn có thể có tiền thiếu cuối ca, nên phải giữ kết quả giao và mở chênh lệch riêng thay vì sửa một trục để ép trục kia khớp.

</details>

## Checklist nghiệm thu

- [ ] Mỗi kiện truy được về vận đơn, đơn hàng và phiên bản nhiệm vụ; không suy đã nhận kiện từ quyết định phân công.
- [ ] Nhãn COD, giá trị cao và điều kiện giao được kiểm tra đồng thời bằng dữ liệu có nguồn và phiên bản.
- [ ] Quyền của nhân viên còn hiệu lực tại bước xác nhận; ca, vùng, phương tiện và bằng chứng bắt buộc đều đáp ứng.
- [ ] Hạn mức tiền mặt và giá trị hàng được tính riêng, có trách nhiệm hiện hữu và giữ chỗ; không tính lặp khoản đã thu.
- [ ] Hai phân công đồng thời không thể cùng sử dụng phần hạn mức trống; hủy hoặc hết hạn giữ chỗ không xóa bàn giao vật lý.
- [ ] Danh sách xuất giao chỉ chuyển người giữ đối với các kiện hai bên thực tế xác nhận; nhóm không được tách được giữ nguyên.
- [ ] Giao một phần chỉ được chấp nhận khi có chỉ dẫn và phân bổ COD; trạng thái từng kiện và vận đơn tổng hợp đúng.
- [ ] Quét mã và gửi lại cùng sự kiện không tăng kiện hoặc tiền; hai khoản thu khác mã cũng được kiểm tra nghĩa vụ còn mở.
- [ ] Sự kiện đến muộn không kéo lùi kết quả hợp lệ; sự kiện thiếu tiền đề được giữ kiểm tra, có dấu vết đính chính.
- [ ] Mất mạng không hạ yêu cầu xác thực; bằng chứng ngoại tuyến và việc giải phóng hạn mức tuân theo chính sách đã phê duyệt.
- [ ] Đổi người giao phải có bàn giao hàng; tiền đã thu chỉ chuyển trách nhiệm bằng chứng từ tiền riêng hợp lệ.
- [ ] Bảng kê COD truy được đến lần giao và bằng chứng; chênh lệch 50.000 đồng trong ca mẫu vẫn được theo dõi sau khi phần hàng kết thúc.

## Kết luận

Phân công đúng là giao **đúng tập kiện, cho đúng người đủ điều kiện, trong đúng giới hạn trách nhiệm, với đúng bằng chứng cần thu**. Số lượng điểm dừng chỉ là một phần của bài toán. Muốn xác định phương án có hợp lệ hay không, phải đồng thời nhìn thấy hàng đang ở đâu, ai được phép làm gì, số tiền nào đã phát sinh và điều kiện nào còn chưa được đáp ứng.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu thuật ngữ, điều kiện dịch vụ và cách lưu dấu vết. Hạn mức, quy tắc phân bổ COD và cách phê duyệt trong bài là chính sách giả định; khi triển khai phải đối chiếu hợp đồng dịch vụ và quy định thực tế của đơn vị.

1. [GS1 — EPCIS và Core Business Vocabulary (CBV)](https://www.gs1.org/standards/epcis) — Tra cứu mô hình sự kiện và từ vựng mô tả đối tượng, thời điểm, địa điểm, bước nghiệp vụ và trách nhiệm trong chuỗi cung ứng; dùng khi đặc tả nhật ký bàn giao và xử lý sự kiện đến muộn.
2. [Bưu điện Việt Nam — Cổng thông tin dịch vụ](https://vnpost.vn/) — Tra cứu điều kiện hiện hành của dịch vụ phát hàng thu tiền, khai giá và dịch vụ gia tăng liên quan; đối chiếu phạm vi nghĩa vụ thu hộ, mức khai giá và bằng chứng giao theo dịch vụ cụ thể, không lấy ngưỡng giả định trong bài làm chính sách của Bưu điện.
3. [Liên minh Bưu chính Thế giới (UPU) — Văn kiện và dịch vụ bưu chính](https://www.upu.int/) — Tìm Công ước, Quy chế và các tài liệu về bưu gửi khai giá, thu hộ, phát và hoàn; dùng đối chiếu thuật ngữ và phạm vi trách nhiệm trong dịch vụ bưu chính quốc tế, không mặc nhiên áp dụng cho mọi hợp đồng giao hàng nội địa.
