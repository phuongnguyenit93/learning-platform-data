# Thiết kế trạng thái ở từng dòng khi đơn được xử lý một phần

> **Trọng tâm bài học:** Thiết kế trạng thái từng dòng dựa trên phần số lượng, lần giao và quyền hậu mãi để không làm mất phần đang chờ khi đơn tách xử lý. **Nguyên tắc cốt lõi:** Bảo toàn nghĩa vụ gốc, tách lịch sử giao khỏi hàng trả và chỉ tổng hợp nhãn từ các số lượng cùng bằng chứng đã được xác nhận.

## Mục tiêu học tập

- Phân biệt dòng thương mại, phần số lượng, nhóm giao và lần thử giao khi cùng một dòng được xử lý theo nhiều tiến độ.
- Thiết lập phương trình đối chiếu lượng chấp nhận, hủy, ở kho, ở vận chuyển và đã giao lịch sử.
- Thiết kế điều kiện chuyển nhóm và quy tắc tổng hợp nhãn không che phần chờ hoặc nghĩa vụ hậu mãi.
- Tính quyền hoàn theo phân bổ giá đã chốt, tách duyệt hoàn khỏi giao dịch hoàn thành công.
- Kiểm chứng trường hợp lặp, đến muộn và cạnh tranh hủy–bàn giao trên đúng phần số lượng.

## 1. Vì sao trạng thái ở đầu đơn không đủ để vận hành?

Một khách mua ba chiếc ấm và hai bình giữ nhiệt trong cùng một đơn. Kho có thể giao trước hai chiếc ấm cùng một bình, chờ hàng cho chiếc ấm còn lại và chấp thuận hủy bình cuối. Sau đó khách trả một chiếc ấm đã nhận. Trong cùng một thời điểm, đơn có hàng đang giao, hàng chờ bổ sung, số lượng đã hủy và hồ sơ hoàn tiền chưa kết thúc.

Nếu chỉ ghi `order_status = PARTIALLY_FULFILLED`, nhân viên vẫn phải hỏi: một phần nào, còn bao nhiêu, được hủy phần nào và phải hoàn bao nhiêu tiền? Nếu ghi `line_status = DELIVERED` ngay khi một chiếc ấm được giao, hai chiếc còn lại có thể biến mất khỏi danh sách cần xử lý. Nếu đổi cả dòng sang `RETURNED` khi khách trả một chiếc, lịch sử hai chiếc khách đang giữ cũng bị diễn giải sai.

Bài toán thiết kế không dừng ở việc đặt thêm tên trạng thái. Người phân tích phải xác định **đơn vị theo dõi, số lượng ở từng bước, sự kiện làm thay đổi chúng và cách tổng hợp để người dùng không hiểu sai**. Một dòng đơn là cam kết thương mại về sản phẩm, giá và số lượng. Cam kết đó có thể được thực hiện qua nhiều nhóm giao, nhiều lần thử giao và nhiều hồ sơ hậu mãi.

Trong bài này, “dòng” là dòng hàng đã được chấp nhận trong đơn. Giỏ hàng, lần thử thanh toán và phiếu giao có định danh riêng. Các quy tắc ví dụ là chính sách giả định để học cách đặc tả, không phải bộ quy tắc bắt buộc cho mọi cửa hàng.

### 1.1. Những câu hỏi một thiết kế tốt phải trả lời

- Trong số lượng khách đã đặt và cửa hàng đã nhận, bao nhiêu còn phải thực hiện?
- Phần chưa giao đang chờ hàng, đã giữ hàng, đang chuẩn bị hay đã bàn giao cho đơn vị vận chuyển?
- Khách muốn hủy một đơn vị thì đơn vị đó còn được hủy trực tiếp không?
- Phần khách trả thuộc lần giao nào, có còn quyền trả và đã hoàn tiền đến đâu?
- Khi nhận lại cùng một thông báo giao thành công, hệ thống có tăng số lượng lần nữa không?
- Nhãn hiển thị ở dòng và ở đầu đơn có giữ lại việc đang chờ khách hoặc nhân viên quyết định không?

Không thể trả lời những câu hỏi này bằng một chuỗi trạng thái tuyến tính duy nhất từ `NEW` đến `DONE`.

## 2. Chọn hạt dữ liệu trước khi chọn nhãn trạng thái

### 2.1. Dòng đơn, phần số lượng và lần thực hiện là ba đối tượng khác nhau

| Đối tượng | Đại diện cho điều gì? | Ví dụ | Không nên dùng thay cho |
|---|---|---|---|
| Dòng đơn | Cam kết về một biến thể hàng, số lượng và giá đã chốt | L1: ba chiếc ấm, cùng biến thể | Phiếu giao hoặc một kiện hàng |
| Phần số lượng của dòng | Một phần có cùng cách xử lý tại thời điểm đang xét | Hai chiếc ở kho A, một chiếc đang chờ nhập | Một sản phẩm mới trong danh mục |
| Phân bổ vào nhóm giao | Liên kết số lượng của dòng với một nhóm thực hiện | Hai chiếc L1 vào nhóm F1 | Dòng đơn gốc |
| Lần giao/thử giao | Một lần đơn vị vận chuyển nhận và cố giao hàng | F1 có lần thử D1, sau đó D2 | Một nghĩa vụ giao mới cho khách |
| Dòng trả hàng | Phần hàng của một lần giao được yêu cầu trả | Một chiếc L1 từ F1 | Việc xóa một chiếc khỏi lịch sử đã giao |
| Khoản hoàn và phân bổ hoàn | Tiền hoàn, lý do và phần quyền lợi được hoàn | Hoàn 370.000 đồng cho một chiếc L1 | Trạng thái nhận lại hàng vật lý |

Một dòng có thể chứa hai chiếc ở trạng thái đã giao và một chiếc đang chờ hàng. Vì vậy, không được yêu cầu mọi đơn vị của dòng luôn cùng trạng thái chỉ vì chúng có cùng mã sản phẩm.

### 2.2. Hai cách biểu diễn phần số lượng

**Theo từng đơn vị có định danh.** Phù hợp khi cần số sê-ri, bảo hành hoặc kiểm soát quyền trả trên từng chiếc. Mỗi đơn vị có một định danh nghĩa vụ trong đơn; số sê-ri vật lý có thể được gắn sau khi xuất kho. Ba chiếc tương đương ba nghĩa vụ, dù khách nhìn thấy một dòng số lượng ba.

**Theo phần số lượng có định danh ổn định.** Phù hợp với hàng đồng nhất không cần theo từng chiếc. Một phần có số lượng hai đang chuẩn bị, phần còn lại có số lượng một chờ nhập. Khi tách phần số lượng hai thành một đã giao và một giao thất bại, phải tạo được liên kết nguồn để tổng số lượng vẫn bảo toàn. Không dùng chính nhãn trạng thái làm định danh phần số lượng, vì nhãn có thể thay đổi.

Cách biểu diễn nào cũng cần ngăn cùng một nghĩa vụ bị phân bổ vào hai nhóm giao đang có hiệu lực. Khi tách, gộp hoặc chuyển kho, phải biết phần cũ được thay thế bởi phần nào, ở phiên bản nào. Việc gộp chỉ hợp lệ nếu các phần có cùng quy tắc quyền lợi cần giữ; không gộp mất dấu khác biệt giá phân bổ, lô hàng hoặc lần giao nếu các khác biệt đó còn cần cho đổi trả.

### 2.3. Đừng tự tạo dòng thương mại mới mỗi lần tách giao

Tách ba chiếc thành hai nhóm giao thường không có nghĩa là tạo lại hai dòng thương mại, áp lại khuyến mãi và tính lại phí. Giữ dòng gốc cùng bản chụp giá; tạo các phân bổ thực hiện bên dưới. Nếu quy trình thực sự sửa cam kết, chẳng hạn khách đồng ý đổi một chiếc sang sản phẩm khác, phải ghi nhận sửa đổi có liên kết và chính sách giá rõ ràng.

Dòng hàng tặng cũng là một phần cần theo dõi, dù giá khách trả bằng không. Nó vẫn có số lượng phải giao, quyền hủy và quan hệ với điều kiện nhận quà. Không loại dòng quà khỏi trạng thái thực hiện chỉ vì không có khoản thu cho dòng đó.

## 3. Tách các trục trạng thái ở từng dòng

Một dòng nên có trạng thái theo nhiều trục phục vụ những quyết định khác nhau. Không phải mọi hệ thống đều lưu cùng tên field, nhưng cần giữ rõ ý nghĩa nghiệp vụ.

```mermaid
flowchart TD
    E["Sự kiện và phạm vi dòng hoặc phần số lượng"] --> V{"Đúng nguồn, phiên bản và chưa áp dụng?"}
    V -- "Không" --> X["Giữ nguyên số dư; ghi trùng hoặc ngoại lệ"]
    V -- "Có" --> Q["Cập nhật nhất quán phân vùng nghĩa vụ gốc"]
    V -- "Có" --> R["Cập nhật quyền trả hoặc sổ tiền đúng đối tượng"]
    Q --> B{"Đối chiếu lượng và liên kết hợp lệ?"}
    R --> B
    B -- "Không" --> X
    B -- "Có" --> P["Tổng hợp từng trục trạng thái dòng"]
    P --> U["Hiển thị phần đã xử lý, phần còn lại và việc cần làm"]
```

Sơ đồ mô tả trách nhiệm nghiệp vụ, không yêu cầu hai nhánh cập nhật là hai thao tác độc lập. Một sự kiện chỉ tác động các sổ thuộc phạm vi được phép; quyết định có nhiều tác động phải được áp dụng nhất quán hoặc có cơ chế khôi phục, không xuất bản nhãn đã hoàn tất khi đối chiếu còn sai.

| Trục | Câu hỏi cần trả lời | Dữ liệu nền | Ví dụ nhãn tổng hợp |
|---|---|---|---|
| Thương mại | Bao nhiêu cam kết còn hiệu lực, bao nhiêu đã hủy hợp lệ? | Số lượng chấp nhận, hủy được xác nhận, yêu cầu thay đổi | Còn hiệu lực; hủy một phần; hủy toàn bộ |
| Thực hiện và giao hàng | Phần còn hiệu lực đang ở đâu? | Các phần số lượng, phân bổ kho, bàn giao, kết quả giao | Chờ hàng; chuẩn bị một phần; đang giao; giao một phần; giao đủ |
| Thanh toán | Giá trị nào đã được thu và phân bổ cho dòng? | Thu thành công, phân bổ thu, điều chỉnh, phương thức | Chưa thu; thu một phần; đã thu đủ theo nghĩa vụ hiện tại |
| Hậu mãi hàng hóa | Phần đã nhận có yêu cầu trả/đổi nào? | Quyền trả, yêu cầu, phê duyệt, nhận lại, kết quả kiểm tra | Không có yêu cầu; đang trả một phần; đã nhận lại một phần |
| Hoàn tiền | Số tiền nào được duyệt, đang xử lý hoặc đã hoàn? | Quyền hoàn, giữ hạn mức hoàn, giao dịch, phân bổ hoàn | Chờ hoàn; đang hoàn; hoàn một phần; hoàn đủ quyền đã duyệt |

“Hủy một phần” có thể đồng thời xuất hiện với “đã giao đủ phần còn hiệu lực”. “Đang trả một phần” có thể đồng thời xuất hiện với “chưa hoàn tiền”. “Đã thu đủ” không chứng minh hàng đã được giao.

### 3.1. Trạng thái nguồn và nhãn suy ra

Các đối tượng nguồn có trạng thái riêng, ví dụ yêu cầu hủy đang chờ duyệt, phiếu chuẩn bị đã đóng gói, lần thử giao thất bại, giao dịch hoàn chưa rõ kết quả. Nhãn của dòng thường là kết quả suy ra từ các dữ liệu đó, không phải một field cho phép mọi hệ thống con sửa tùy ý.

Ví dụ, thông báo `DELIVERY_SUCCEEDED` chỉ cập nhật lần giao và số lượng tương ứng sau khi kiểm tra hợp lệ. Bộ tổng hợp mới tính lại nhãn dòng. Dịch vụ thanh toán không được đổi dòng thành `COMPLETED` chỉ vì đã thu tiền.

Có thể lưu nhãn suy ra để tìm kiếm nhanh, nhưng phải quy định phiên bản dữ liệu, thời điểm cập nhật và cách dựng lại từ nguồn. Bản chiếu hiển thị chậm không được dùng làm căn cứ duy nhất để duyệt hủy hoặc hoàn tiền.

### 3.2. Không coi mọi nhãn là trạng thái loại trừ nhau

`PARTIALLY_DELIVERED` mô tả tiến độ giao; `HAS_OPEN_RETURN` mô tả hậu mãi. Chúng không phải hai điểm để chọn một trong một danh sách. Nếu chỉ có một ô nhãn cho giao diện, đó là **quy tắc ưu tiên hiển thị**, không phải bằng chứng các sự thật khác đã biến mất.

Đối với thao tác, dùng số lượng và quyền cụ thể. Nút “Hủy phần còn lại” phải tính phần còn hủy được; không chỉ kiểm tra `line_status != DELIVERED`.

## 4. Thiết kế sổ số lượng có thể đối chiếu

### 4.1. Một mô hình phân vùng đơn giản

Để minh họa, cửa hàng dùng bốn nhóm số lượng hiện tại, loại trừ nhau trên nghĩa vụ gốc của dòng:

- `Q_cancelled`: đã hủy hợp lệ, không còn nghĩa vụ giao theo dòng gốc.
- `Q_warehouse`: chưa giao thành công và hiện chưa nằm ở phía đơn vị vận chuyển. Nhóm này gồm chờ hàng, đã giữ, đang chuẩn bị, sẵn sàng bàn giao.
- `Q_carrier`: đã bàn giao nhưng chưa được ghi nhận giao thành công; gồm đang vận chuyển hoặc xử lý giao thất bại khi hàng vẫn ở phía vận chuyển.
- `Q_delivered_ever`: các đơn vị của nghĩa vụ gốc đã từng được giao thành công, tính mỗi đơn vị tối đa một lần.

Với dòng không tăng số lượng sau khi chấp nhận, gọi `Q_accepted` là số lượng được chấp nhận ban đầu:

```text
Q_accepted = Q_cancelled + Q_warehouse + Q_carrier + Q_delivered_ever
Q_effective = Q_accepted - Q_cancelled
Q_not_yet_delivered = Q_effective - Q_delivered_ever
Q_not_yet_delivered = Q_warehouse + Q_carrier
```

Tất cả số lượng không âm. `Q_cancelled` không được chứa đơn vị đã giao thành công. `Q_delivered_ever` là lượng giao lịch sử của nghĩa vụ gốc, không giảm khi khách trả hàng. Nếu có sửa đổi tăng số lượng, cần sự kiện chấp nhận bổ sung hoặc dòng sửa đổi riêng; không âm thầm thay mẫu số của báo cáo cũ.

Đây là một cách phân vùng để phân tích, không bắt buộc tên cột hay kiến trúc lưu trữ. Điểm cần giữ là mỗi đơn vị chỉ nằm ở một nhóm nghĩa vụ hiện tại và có thể giải thích các phép chuyển nhóm.

### 4.2. Phân nhỏ phần ở kho

Trong chính sách minh họa, phần `Q_warehouse` được chia thành:

```text
Q_warehouse = Q_waiting_stock + Q_reserved + Q_preparing + Q_ready
```

- `Q_waiting_stock`: chưa có nguồn hàng được cam kết cho phần này.
- `Q_reserved`: đã có hàng cam kết, chưa bắt đầu chuẩn bị.
- `Q_preparing`: đang nhặt/đóng gói theo phiếu chuẩn bị.
- `Q_ready`: đã chuẩn bị xong, chưa bàn giao cho vận chuyển.

Bốn phần này loại trừ nhau. `Q_preparing` và `Q_ready` vẫn là hàng đã được cam kết cho đơn. Vì thế, tổng cam kết hàng vật lý ở kho không thể chỉ lấy `Q_reserved` theo tên nhãn. Nếu hệ thống kho gọi tất cả cam kết là “reserved”, đặc tả phải giải thích ánh xạ để không cộng cả tổng lẫn các phần con hai lần.

Kho có thể cần chi tiết hơn về thiếu hàng, hư hỏng hoặc kiểm đếm. Chỉ thêm phần số lượng mới khi nó phục vụ một quyết định cụ thể, đồng thời cập nhật phương trình bảo toàn và quyền chuyển nhóm.

### 4.3. Số lượng hậu mãi là lớp phủ, không cộng vào phân vùng trên

Một số lượng trả đã được phê duyệt là tập con của những đơn vị đã giao và còn quyền trả theo chính sách. Nó không phải nhóm thứ năm để cộng vào `Q_accepted`.

```text
Q_return_received_distinct <= Q_return_approved_distinct <= Q_delivered_ever
Q_kept_after_returns = Q_delivered_ever - Q_return_received_distinct
```

Các đại lượng trên áp dụng cho chính sách một đơn vị gốc chỉ được xử lý nhận lại một lần trong phạm vi đang xét. Nếu có vòng đổi rồi trả hàng thay thế, phải theo dõi nhánh nghĩa vụ và đơn vị thay thế riêng. Không cộng số lần mở yêu cầu trả để tính số đơn vị khác nhau.

Phân biệt yêu cầu trả, phê duyệt và nhận lại thực tế. Khách gửi yêu cầu hai chiếc không làm tăng `Q_return_received_distinct` lên hai. Một yêu cầu bị rút hoặc bị từ chối cần được đóng và giải phóng quyền giữ tương ứng; nó vẫn còn trong lịch sử.

### 4.4. Số tiền hoàn không phải một loại số lượng giao hàng

Không suy ra “đã trả hai chiếc” từ số tiền hoàn chia cho giá hiện tại. Cửa hàng có thể hoàn thiện chí không cần nhận hàng, hoàn chênh lệch giá hoặc hoàn một phần giá trị do thiếu phụ kiện. Số tiền cũng chịu ảnh hưởng của ưu đãi phân bổ và phí.

Thiết kế cần liên kết từng khoản hoàn với quyền lợi cụ thể: hủy phần chưa giao, trả một phần đã giao, điều chỉnh phí hoặc lý do khác đã được cho phép. Chỉ số lượng trả hàng mới cập nhật trục hậu mãi hàng hóa; chỉ giao dịch hoàn có bằng chứng thành công mới tăng tiền đã hoàn.

## 5. Xây dựng trạng thái dòng từ tổ hợp số lượng

### 5.1. Đặc tả nhãn trước bằng điều kiện, sau đó mới đặt mã

Một bảng suy ra nhãn giao hàng có thể như sau. Các nhãn phụ giải thích tình huống song song vẫn phải được giữ.

| Điều kiện | Nhãn chính gợi ý | Chi tiết bắt buộc đi cùng |
|---|---|---|
| `Q_cancelled = Q_accepted` và các nhóm còn lại bằng 0 | Đã hủy toàn bộ | Lý do, thời điểm, trạng thái hoàn tiền nếu có |
| `Q_effective > 0`, chưa giao thành công, chỉ còn chờ hàng | Chờ hàng | Số lượng, hạn phản hồi hoặc ngày dự kiến nếu đã được cam kết |
| Chưa giao thành công, có phần chuẩn bị/sẵn sàng, chưa có phần ở vận chuyển | Đang chuẩn bị | Bao nhiêu đang chuẩn bị, bao nhiêu vẫn chờ |
| Chưa giao thành công, có `Q_carrier > 0` | Đang giao một phần hoặc toàn bộ | Phần ở kho còn lại và nhóm giao liên quan |
| `0 < Q_delivered_ever < Q_effective` | Đã giao một phần | Đã giao bao nhiêu, còn bao nhiêu; phần còn lại đang ở đâu |
| `Q_delivered_ever = Q_effective > 0` | Đã giao đủ phần còn hiệu lực | Ghi riêng phần đã hủy và hồ sơ hậu mãi còn mở |

Nếu chưa giữ được hàng nhưng khách đã thanh toán, vẫn có thể là “Chờ hàng”, không phải “Đang chuẩn bị” chỉ vì dòng có tiền thu. Nếu đã bàn giao cả dòng nhưng chưa giao thành công, nhãn giao nhận chưa được là “Đã giao đủ”. Một doanh nghiệp dùng “hoàn tất thực hiện” ngay khi bàn giao cần tên và định nghĩa riêng; không đổi nghĩa của “giao thành công” trong cùng báo cáo.

### 5.2. Mẫu số phải được nói rõ

Dòng đặt hai chiếc, hủy một chiếc và giao một chiếc có hai mô tả cùng đúng:

- Đã giao 1/2 chiếc của cam kết ban đầu; một chiếc đã hủy.
- Đã giao đủ 1/1 chiếc còn hiệu lực.

Nếu chỉ hiển thị “Đã giao đủ” mà giấu phần hủy, khách có thể nghĩ đã nhận hai chiếc. Nếu chỉ hiển thị “Giao một phần” mãi mãi, vận hành có thể tiếp tục tìm một chiếc đã hủy. Giao diện nên hiển thị “Đã giao 1, đã hủy 1, không còn hàng chờ giao”.

Mẫu số của chỉ số tỷ lệ giao hàng, tỷ lệ hủy và tỷ lệ giữ hàng sau trả có thể khác nhau. Phải đặt tên chỉ số tương ứng, không dùng chung một field “completed quantity” cho cả ba.

### 5.3. Nhãn đơn không được lấy trạng thái lớn nhất của các dòng

Không quy ước `DELIVERED = 5`, `IN_TRANSIT = 4` rồi lấy giá trị lớn nhất làm trạng thái đầu đơn. Một dòng đã giao không làm dòng khác đang chờ hàng hoàn tất. Lấy giá trị nhỏ nhất cũng có thể làm mất việc đã giao và che hồ sơ trả đang xử lý.

Ở đầu đơn, tổng hợp theo câu hỏi:

1. Còn nghĩa vụ hàng hóa nào chưa được giải quyết?
2. Có vấn đề cần người dùng hành động không?
3. Có tiền, trả hàng hoặc hoàn tiền nào còn mở?
4. Nhãn tóm tắt nào phù hợp với người đang xem?

Một đơn có thể có tóm tắt “Đã giao đủ phần còn hiệu lực” kèm “Hủy một phần” và “Có một khoản hoàn đang xử lý”. Khái niệm đóng hồ sơ nội bộ cần điều kiện riêng về các trục; không tự suy ra từ duy nhất tiến độ giao.

## 6. Đặc tả các phép chuyển số lượng và quyền thao tác

### 6.1. Bảng chuyển nghiệp vụ

| Sự kiện đã xác nhận | Chuyển nhóm hoặc cập nhật gì? | Điều kiện cần kiểm tra | Điều không được suy diễn |
|---|---|---|---|
| Chấp nhận dòng mới | Tạo nghĩa vụ và các phần ban đầu | Số lượng, bản chụp giá, kết quả nhận đơn hợp lệ | Lần thử đặt lại là một đơn mới |
| Giữ hàng thành công | Chờ hàng sang đã giữ | Có tồn khả dụng, quyền giữ và khóa nghiệp vụ phù hợp | Đã giao hoặc đã thu tiền |
| Bắt đầu chuẩn bị | Đã giữ sang đang chuẩn bị | Phiếu chuẩn bị đúng phần số lượng | Hàng đã rời kho |
| Hoàn tất đóng gói | Đang chuẩn bị sang sẵn sàng | Số lượng thực đóng, chênh lệch được xử lý | Đã bàn giao vận chuyển |
| Bàn giao thành công | Sẵn sàng sang phía vận chuyển | Bằng chứng bàn giao, không có hủy đã thắng trước | Khách đã nhận |
| Giao thành công | Phía vận chuyển sang đã giao lịch sử | Đúng lần giao, đúng phần số lượng, chống lặp | Đã thu đủ COD hoặc hết quyền trả |
| Hủy được chấp thuận | Phần còn được hủy sang đã hủy | Không trùng phần đã giao/bàn giao theo chính sách | Tiền đã được hoàn |
| Nhận lại do giao thất bại | Phía vận chuyển về xử lý tại kho theo quyết định | Có bằng chứng nhận lại và xác định còn nghĩa vụ giao hay hủy | Đây luôn là khách trả hàng sau khi nhận |
| Khách được duyệt trả | Giữ quyền trả trên phần đã giao | Phần còn quyền trả, chính sách và số lượng | Hàng đã về kho hoặc tiền đã hoàn |
| Nhận lại hàng khách trả | Tăng phần trả đã nhận, giữ nguyên giao lịch sử | Đúng dòng trả và kết quả nhận thực tế | Tự tạo nghĩa vụ giao lại |

Chuyển phần số lượng phải là một thay đổi nhất quán của nguồn và đích. Không trừ phần chờ trước, rồi trong một thao tác rời rạc mới cộng phần ở vận chuyển mà không có cách phát hiện và phục hồi chênh lệch.

### 6.2. Hủy một phần khi dòng đang chuẩn bị

Giả sử một dòng có ba chiếc: một chiếc đã bàn giao, hai chiếc đang chuẩn bị. Khách xin hủy hai chiếc. Chính sách cho phép hủy ở kho nếu kho xác nhận dừng được việc chuẩn bị.

Luồng cần thể hiện:

1. Tạo yêu cầu hủy số lượng hai, gắn với phạm vi còn có thể dừng.
2. Giữ quyền quyết định trên phần đó, ngăn tạo hai yêu cầu hủy cùng tranh một số lượng.
3. Kho xác nhận dừng được một chiếc, chiếc còn lại đã bàn giao theo bằng chứng hợp lệ.
4. Chỉ chấp thuận hủy một chiếc; ghi kết quả chiếc thứ hai theo chính sách như yêu cầu chặn giao hoặc chờ quy trình trả.
5. Cập nhật số lượng hủy, giải phóng cam kết hàng tương ứng, ghi quyền hoàn nếu đủ điều kiện.
6. Trả lại kết quả rõ ràng: hủy được một, một chiếc chưa hủy được. Không ghi cả yêu cầu là “thành công” chỉ vì có một phần được chấp thuận.

Nếu doanh nghiệp không hỗ trợ chấp thuận từng phần trong một yêu cầu, phải nêu chính sách toàn bộ hoặc không phần nào và cơ chế kiểm tra nhất quán. Không để người phát triển tự chọn hành vi từ tên trạng thái.

### 6.3. Hủy và bàn giao xảy ra đồng thời

Hai sự kiện có thể đến gần nhau: khách hủy một chiếc cuối cùng chưa giao, kho bàn giao chính chiếc đó. Hệ thống phải chọn được một kết quả nghiệp vụ có thẩm quyền bằng phiên bản đối tượng, khóa quyền xử lý hoặc cơ chế tương đương.

- Nếu hủy đã được chấp thuận trước theo quy tắc quyết định, bàn giao phần đó phải bị chặn hoặc tạo ngoại lệ để thu hồi; không chuyển cùng chiếc sang cả hủy và đang giao.
- Nếu bàn giao hợp lệ đã thắng, yêu cầu hủy không được tiếp tục tăng lượng hủy trực tiếp. Có thể chuyển sang xin chặn giao nếu chính sách hỗ trợ.
- Thời điểm thông báo tới giao diện không đủ để xác định bên nào thắng. Cần bằng chứng phiên bản và sự kiện nghiệp vụ.

Không giải quyết bằng cách giữ thao tác cuối cùng ghi vào field `status`. Cách đó tạo ra kết quả phụ thuộc độ trễ chứ không phụ thuộc quyền và sự thật của nghiệp vụ.

### 6.4. Cạnh tranh giữ sản phẩm cuối cùng

Hai dòng của hai khách cùng cần một đơn vị cuối. Mỗi dòng phải nhận kết quả giữ riêng: một thành công, một chưa có hàng hoặc bị từ chối theo chính sách. Chỉ có một cam kết giữ có hiệu lực trên lượng tồn đó. Trạng thái “đã thanh toán” của cả hai không cho phép ghi cả hai “đã giữ hàng”.

Đặc tả cần tách:

- Kết quả nhận đơn và kết quả giữ hàng có phải cùng một cam kết nguyên tử không?
- Nếu cửa hàng nhận đơn trước khi giữ được hàng, khách được thông báo gì và có quyền hủy như thế nào?
- Giữ hết hạn hoặc thanh toán thất bại có giải phóng hàng ngay không, và hệ thống nào có thẩm quyền?
- Khi thông báo giữ thành công cũ đến muộn sau khi yêu cầu đã hủy, có được tái kích hoạt phần số lượng không?

Câu trả lời quyết định trạng thái dòng và số lượng cần xử lý. Không bổ sung một nhãn chung “Lỗi” rồi bỏ qua nghĩa vụ thông báo, hoàn tiền hoặc giải phóng hàng.

## 7. Ví dụ hoàn chỉnh: một đơn, hai lần giao, hủy và trả một phần

### 7.1. Dữ kiện và chính sách giả định

Đơn EC-731 gồm các dòng dưới đây. Đơn vị tiền là đồng Việt Nam; các số trong bài là số tiền đã chốt của tình huống, không tính thêm thuế hoặc phí nào khác.

| Dòng | Sản phẩm | Số lượng chấp nhận | Đơn giá trước ưu đãi | Ưu đãi phân bổ mỗi đơn vị | Giá trị hàng mỗi đơn vị sau ưu đãi | Tổng giá trị hàng |
|---|---|---:|---:|---:|---:|---:|
| L1 | Ấm K | 3 | 400.000 | 30.000 | 370.000 | 1.110.000 |
| L2 | Bình B | 2 | 250.000 | 20.000 | 230.000 | 460.000 |

Phí giao hàng của đơn: 40.000. Tổng khách đã trả trước qua thẻ: `1.110.000 + 460.000 + 40.000 = 1.610.000`.

Chính sách dùng cho ca này:

- Cho phép tách giao, không thu thêm phí cho lần giao bổ sung.
- Chỉ chấp thuận hủy trực tiếp phần chưa bàn giao và dừng được tại kho.
- Hủy một chiếc L2 hoàn đúng giá trị phân bổ 230.000; không tính lại ưu đãi của phần giữ lại.
- Trả một chiếc L1 hợp lệ hoàn 370.000; không hoàn phí giao trong ca này.
- Chỉ ghi tiền hoàn thành công khi có kết quả giao dịch xác nhận, không ghi ngay khi duyệt.
- Trả hàng không tự tạo đơn vị giao thay thế. Nếu khách muốn đổi hàng, cần nhánh nghĩa vụ thay thế được phê duyệt riêng.

Các chính sách về ưu đãi, phí và hoàn ở đây phải được ghi trong đề hoặc hồ sơ phân tích. Nếu cửa hàng có chính sách thu hồi ưu đãi khi hủy một phần, người phân tích cần mô hình khác và các số tiền khác, không dùng ngầm phép tính của ca này.

### 7.2. Lúc nhận đơn và giữ hàng

Kho giữ được hai chiếc L1 và hai chiếc L2. Chiếc L1 còn lại được khách đồng ý chờ.

| Dòng | Chấp nhận | Đã hủy | Chờ hàng | Đã giữ | Đang chuẩn bị | Sẵn sàng | Ở vận chuyển | Đã giao lịch sử |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| L1 | 3 | 0 | 1 | 2 | 0 | 0 | 0 | 0 |
| L2 | 2 | 0 | 0 | 2 | 0 | 0 | 0 | 0 |

Trục tiền của cả hai dòng đã có thu phân bổ. Trục thực hiện của L1 vẫn có chờ hàng. Nhãn có thể là “Đã giữ 2, chờ hàng 1”, thay vì một chữ “Đã xác nhận” không cho biết vấn đề.

### 7.3. Hủy một chiếc L2 trước khi chuẩn bị

Khách yêu cầu hủy một chiếc L2. Yêu cầu được chấp thuận, một cam kết giữ hàng được giải phóng và quyền hoàn 230.000 được tạo.

L2 chuyển từ hai chiếc đã giữ sang một đã giữ, một đã hủy. `Q_accepted = 2` giữ nguyên. `Q_effective = 1`. Số tiền hoàn thành công vẫn bằng 0 cho đến khi có kết quả thu hồi tiền từ bên xử lý thanh toán.

Không được đổi số lượng chấp nhận L2 thành một rồi làm mất sự kiện hủy. Nếu giao diện muốn cột “Số lượng còn mua” bằng một, phải hiển thị hoặc truy được hai ban đầu và một đã hủy.

### 7.4. Nhóm F1 giao hai chiếc L1 và một chiếc L2

Kho đưa hai chiếc L1 và một chiếc L2 qua chuẩn bị, sẵn sàng rồi bàn giao vào nhóm F1. Sau khi F1 có bằng chứng giao thành công:

| Dòng | Đã hủy | Phần ở kho, gồm chờ hàng | Ở vận chuyển | Đã giao lịch sử | Chưa giao phần còn hiệu lực |
|---|---:|---:|---:|---:|---:|
| L1 | 0 | 1 | 0 | 2 | 1 |
| L2 | 1 | 0 | 0 | 1 | 0 |

Kiểm tra L1: `3 = 0 + 1 + 0 + 2`. Kiểm tra L2: `2 = 1 + 0 + 0 + 1`.

L1 là “Đã giao 2/3, chờ hàng 1”. L2 là “Đã giao 1, đã hủy 1, không còn hàng chờ giao”. Đầu đơn chưa được kết luận hết nghĩa vụ giao vì còn một chiếc L1.

Giá trị hàng trong F1 là `2 × 370.000 + 1 × 230.000 = 970.000`. Đây là liên kết thực hiện với giá trị hàng, không phải một lần thu mới vì đơn đã trả trước. Phí giao 40.000 vẫn là khoản ở cấp đơn theo chính sách đã chốt.

### 7.5. Hoàn tiền phần hủy và giao phần còn lại

Khoản hoàn 230.000 cho chiếc L2 bị hủy được xác nhận thành công. Trục hoàn tiền L2 thay đổi; trục giao hàng L2 không đổi.

Khi chiếc L1 còn lại về kho, cửa hàng giữ hàng, chuẩn bị và giao qua F2. Sau kết quả giao thành công:

- L1: `Q_delivered_ever = 3`, không còn phần ở kho hay vận chuyển.
- L2: `Q_delivered_ever = 1`, `Q_cancelled = 1`, không còn phần chờ giao.
- Đơn đã giao đủ bốn đơn vị còn hiệu lực, đồng thời có lịch sử hủy một đơn vị.
- Tiền giữ lại sau khoản hoàn phần hủy là `1.610.000 - 230.000 = 1.380.000`.

Không ghi đầu đơn “Đã giao 5 sản phẩm” vì khách chỉ nhận bốn. Không để đơn “Chưa giao xong” vì chiếc thứ năm đã hủy hợp lệ.

### 7.6. Khách trả một chiếc L1 thuộc F1

Khách yêu cầu trả một chiếc L1 đã giao trong F1. Cửa hàng kiểm tra quyền trả theo lần giao đó, phê duyệt và sau đó xác nhận nhận lại đúng một chiếc. Quyền hoàn là 370.000.

Trạng thái lượng L1 sau nhận lại:

```text
Q_accepted = 3
Q_cancelled = 0
Q_warehouse + Q_carrier = 0
Q_delivered_ever = 3
Q_return_received_distinct = 1
Q_kept_after_returns = 2
```

Một chiếc trả đang nằm trong kho nhận trả không được cộng vào `Q_warehouse` của nghĩa vụ giao gốc. `Q_warehouse` ở đây là phần nghĩa vụ gốc chưa giao, không phải mọi vật thể L1 đang có mặt tại bất kỳ kho nào. Hàng trả có hồ sơ tồn và xử lý chất lượng riêng.

Tiếp theo, khoản hoàn 370.000 có kết quả thành công. Tổng hoàn của đơn là `230.000 + 370.000 = 600.000`. Tiền ròng giữ lại là `1.610.000 - 600.000 = 1.010.000`.

Đối chiếu theo hàng khách giữ: `2 × 370.000 + 1 × 230.000 + 40.000 = 1.010.000`. L1 có lịch sử giao ba, nhận trả một, khách giữ hai; L2 có giao một, hủy một. Cả hai cách đối chiếu phải khớp.

### 7.7. Những gì người dùng nên nhìn thấy

| Người xem | Tóm tắt hữu ích | Thông tin không nên bị giấu |
|---|---|---|
| Khách sau F1 | Đã nhận ba sản phẩm, còn một ấm chờ giao; một bình đã hủy | Hoàn 230.000 đang xử lý hay đã hoàn |
| Kho sau F1 | Chỉ còn một ấm phải giao | Không đưa bình đã hủy trở lại hàng chờ |
| Chăm sóc khách sau nhận trả | Một ấm đã nhận lại từ F1 | F2 vẫn là lần giao hợp lệ; không trả nhầm chiếc của F2 |
| Nhân viên tài chính sau hai lần hoàn | Thu 1.610.000; hoàn 600.000; ròng 1.010.000 | Hai lý do hoàn, dòng liên quan và giao dịch cụ thể |
| Quản lý vận hành | Nghĩa vụ giao gốc đã giải quyết; hậu mãi hoàn tất theo ca | Có một đơn vị hủy và một đơn vị trả, không gộp thành hai hủy |

### 7.8. Sản phẩm bàn giao, lựa chọn thiết kế và ngoại lệ

Bảng dưới là bản chụp đầu ra sau khi hai khoản hoàn đều thành công. Nó đi cùng các mốc chuyển ở trên và 12 tiêu chí mục 11, đủ để kho, tài chính và nhóm phát triển đối chiếu cùng một hồ sơ thay vì tự diễn giải một nhãn cuối.

| Đối tượng | Đầu ra lượng hoặc tiền | Liên kết và điều kiện kết thúc |
|---|---|---|
| L1 | Chấp nhận 3; hủy 0; ở kho 0; ở vận chuyển 0; đã giao 3; nhận trả 1; khách giữ 2 | F1 giao 2, F2 giao 1; hồ sơ trả nhắm đúng 1 của F1; nghĩa vụ gốc không sinh thêm hàng phải giao |
| L2 | Chấp nhận 2; hủy 1; ở kho 0; ở vận chuyển 0; đã giao 1 | Quyết định hủy liên kết đúng 1 đơn vị chưa bàn giao; F1 giao chiếc còn hiệu lực |
| Quyền hoàn phần hủy L2 | 230.000; giao dịch thành công 230.000; phần đang giữ còn 0 | Liên kết quyết định hủy, phân bổ giá 230.000 và khoản thu gốc |
| Quyền hoàn trả L1 | 370.000; giao dịch thành công 370.000; phần đang giữ còn 0 | Liên kết hồ sơ trả của F1, nhận lại và khoản thu gốc; không lấy giá hiện tại |
| Đơn EC-731 | Thu 1.610.000; hoàn 600.000; ròng 1.010.000 | Giao gốc đã giải quyết; chỉ đóng hậu mãi khi không còn nghĩa vụ của hai hồ sơ |

Bốn lựa chọn cần nêu trong đặc tả:

1. **Giữ mẫu số chấp nhận:** L2 vẫn là 2 dù chỉ phải giao 1, vì cần giải thích quyền hủy, tiền hoàn và tỷ lệ hủy; sửa số gốc sẽ làm mất cam kết ban đầu.
2. **Phân bổ thực hiện dưới dòng gốc:** L1 vẫn một dòng có hai phân bổ F1/F2; nhờ vậy tách giao không tự tính lại giá hay thu thêm phí.
3. **Hậu mãi phủ lên giao lịch sử:** trả 1 của F1 không giảm giao lịch sử 3; cách này tránh tạo nhu cầu giao lại giả và giữ đúng nguồn quyền trả.
4. **Tách quyền khỏi kết quả tiền:** phê duyệt 370.000 không chứng minh đã hoàn; theo dõi giao dịch và hạn mức đang giữ giúp ngăn một quyền bị hoàn hai lần.

**Nhánh ngoại lệ trong chính ca:** sau khi gửi hoàn 370.000, hệ thống mất kết nối và khách yêu cầu hoàn lại. Giữ giao dịch cũ ở kết quả chưa rõ cùng quyền đang giữ 370.000; tiền hoàn thành công đã xác minh lúc này chỉ là 230.000. Số thu trừ hoàn thành công là 1.380.000, nhưng 370.000 trong đó còn nghĩa vụ xử lý, không được gọi là tiền đã giải quyết cuối cùng. Khi nhận xác nhận thành công của đúng giao dịch, tổng hoàn lên 600.000 và ròng xuống 1.010.000; nhận lại cùng xác nhận không thay đổi hai số đó. Nếu có thất bại dứt điểm đã xác minh, giải phóng giữ theo quy trình và liên kết lần thử thay thế với cùng quyền, không tạo thêm quyền mới.

## 8. Hồ sơ dữ liệu tối thiểu để dòng không mất dấu

Không cần biến bài phân tích thành thiết kế cơ sở dữ liệu chi tiết. Tuy vậy, các định danh và liên kết sau là cần thiết để thảo luận với vận hành, kho, thanh toán và nhóm phát triển.

### 8.1. Dòng cam kết thương mại

```text
OrderLine
  line_id, order_id
  product_variant_snapshot
  accepted_quantity, quantity_unit
  accepted_at, commercial_version
  unit_price_snapshot
  discount_and_fee_allocation_refs
  current_projection_version, projected_at
```

Bản chụp biến thể và giá giúp giải thích đơn cũ khi danh mục thay đổi. Đơn vị tính cần rõ, nhất là hàng cân đo hoặc một bộ chứa nhiều thành phần. Không dùng số lượng kiện thay số lượng sản phẩm để cập nhật dòng.

### 8.2. Phần số lượng và phân bổ thực hiện

```text
LinePortion
  portion_id, line_id, quantity
  obligation_branch_id
  current_bucket
  source_portion_refs
  effective_version

FulfillmentAllocation
  allocation_id, portion_id, fulfillment_group_id
  allocated_quantity
  warehouse_or_source_id
  handover_ref, delivery_attempt_refs
  allocation_state
```

`obligation_branch_id` giúp phân biệt nghĩa vụ gốc với giao thay thế. `source_portion_refs` giữ lịch sử khi tách. Số lượng phân bổ vào các nhóm có hiệu lực không được vượt phần nghĩa vụ có thể phân bổ. Phân bổ đã thu hồi cần lịch sử, nhưng không được tiếp tục tính là phân bổ đang hoạt động.

Không lưu một danh sách nhóm giao vào chuỗi ghi chú rồi bắt vận hành tự cộng. Liên kết cần đủ rõ để kiểm tra dòng nào, bao nhiêu, ở nhóm nào và thuộc phiên bản nào.

### 8.3. Yêu cầu thay đổi và hậu mãi

```text
CancellationRequestLine
  request_line_id, line_id, target_portion_refs
  requested_quantity, accepted_quantity, rejected_quantity
  decision_state, reason, decision_version

ReturnRequestLine
  return_line_id, original_line_id
  delivered_allocation_ref, targeted_unit_or_portion_refs
  requested_quantity, approved_quantity, received_quantity
  entitlement_reservation_ref, decision_state, receipt_refs

RefundAllocation
  refund_allocation_id, refund_id
  entitlement_ref, original_line_id_or_fee_ref
  reason_type, amount, currency
  funding_transaction_ref, outcome_state
```

Số lượng yêu cầu, được chấp thuận và thực nhận không nhất thiết bằng nhau. Nếu yêu cầu trả hai chiếc nhưng chỉ nhận được một, cần trạng thái phần thiếu và cách xử lý được quy định, không tự hoàn cả hai vì trạng thái yêu cầu chung là “đã nhận”.

Một khoản hoàn có thể liên quan nhiều dòng. Khi đó, tổng phân bổ phải bằng tiền của khoản hoàn trong cùng đơn vị tiền tệ. Không nhân bản toàn bộ số tiền hoàn vào mỗi dòng liên quan rồi cộng báo cáo.

### 8.4. Dấu vết sự kiện phục vụ giải thích

Mỗi thay đổi quan trọng cần truy được đối tượng nguồn, định danh sự kiện nghiệp vụ, phạm vi số lượng/tiền, phiên bản, thời điểm xảy ra và thời điểm hệ thống nhận. Ghi người hoặc hệ thống ra quyết định và lý do khi cần vận hành tra soát.

Giữ thời điểm xảy ra riêng với thời điểm nhận giúp giải thích thông báo đến muộn. Nhưng không phải cứ có mốc thời gian là được áp dụng lại sự kiện cũ. Điều kiện phiên bản, quan hệ nhân quả và quyền quyết định vẫn phải được kiểm tra.

## 9. Chống lặp, sự kiện đến muộn và kết quả chưa rõ

### 9.1. Khách gửi lại yêu cầu đặt hàng

Khách bấm lại do chưa thấy phản hồi không được tạo thêm nghĩa vụ cho cùng một yêu cầu đặt hợp lệ. Cần một khóa nghiệp vụ hoặc cơ chế tương đương xác định lần gửi lại thuộc cùng ý định đã được tiếp nhận. Kết quả phải trả lại cùng đơn và cùng dòng, hoặc phản hồi rõ yêu cầu khác biệt cần xử lý riêng.

Không chống lặp bằng cách cấm khách mua cùng sản phẩm trong một khoảng thời gian tùy ý. Hai đơn hợp lệ có thể giống nội dung; điểm cần phân biệt là danh tính yêu cầu và phạm vi cam kết, không chỉ tổng tiền hoặc mã sản phẩm.

### 9.2. Nhận lại cùng thông báo giao thành công

F1 của EC-731 có hai chiếc L1. Thông báo giao thành công cho cùng bằng chứng được gửi ba lần. Số lượng L1 giao lịch sử vẫn tăng hai, không phải sáu. Dòng và nhóm giao đều cần quy tắc nhận biết kết quả đã áp dụng.

Nếu bên vận chuyển dùng một thông báo cho cả kiện, phải ánh xạ kiện sang các phân bổ có trong kiện. Nếu kiện có ba sản phẩm khác nhau, không lấy số kiện bằng một để cập nhật mỗi dòng thành số lượng một khi dòng thực có hai.

Thông báo “đã giao” nhưng thiếu liên kết đủ tin cậy không được phân bổ ngẫu nhiên vào phần chờ. Ghi ngoại lệ để đối soát, giữ nguyên sự thật đã biết và không tự tạo quyền hoàn hoặc đóng đơn.

### 9.3. Thông báo cũ sau một lần thử giao mới

Một kiện giao thất bại ở lần D1 rồi được thử lại ở D2. Sau khi D2 giao thành công, thông báo thất bại của D1 tới muộn. Nó là thông tin lịch sử của D1, không kéo số lượng đã giao của D2 về đang vận chuyển.

Nếu có kết quả mâu thuẫn cho cùng lần D2, cần quy trình hiệu chỉnh có thẩm quyền và bằng chứng, không tự chọn thông báo đến cuối. Trạng thái “cần đối soát” có thể là một cờ ngoại lệ, nhưng số lượng và tiền vẫn phải được bảo toàn trong khi chờ.

### 9.4. Giao thất bại rồi nhận lại kho

Trong mô hình của bài, một đơn vị đang ở vận chuyển chưa giao thành công vẫn nằm trong `Q_carrier`, kể cả khi có thông báo không liên lạc được khách. Khi kho xác nhận nhận lại:

- Nếu cửa hàng còn nghĩa vụ giao và khách tiếp tục nhận, chuyển về phần ở kho phù hợp rồi tạo lần giao mới cho cùng nghĩa vụ.
- Nếu đủ điều kiện hủy và quyết định hủy được chấp thuận, chuyển sang `Q_cancelled` theo quy trình và tạo quyền hoàn cần thiết.
- Nếu chưa có quyết định hoặc chưa có bằng chứng hàng đã về, giữ ngoại lệ và trách nhiệm xử lý; không vừa ghi hàng sẵn bán vừa tiếp tục cho vận chuyển giao cùng đơn vị.

Đây là hàng hoàn về do chưa giao thành công. Không tăng `Q_return_received_distinct` của khách trả sau nhận, vì khách chưa từng nhận đơn vị đó.

### 9.5. Hoàn tiền chưa rõ kết quả

Sau khi gửi hoàn 370.000, kết nối có thể hết thời gian chờ. Không kết luận giao dịch thất bại chỉ vì chưa nhận phản hồi. Phần quyền hoàn đã được giữ cho giao dịch chưa rõ kết quả phải tiếp tục được bảo vệ khỏi một lần hoàn mới trùng quyền.

Một phép kiểm soát tổng quát là:

```text
Tiền hoàn mới được phép
<= Quyền hoàn còn lại sau khi trừ:
   - Tiền đã hoàn thành công trên cùng quyền;
   - Tiền đang được giữ cho các lệnh hoàn còn hiệu lực hoặc chưa rõ kết quả.
```

Ngoài quyền hoàn, còn phải kiểm tra hạn mức trên giao dịch thu và các ràng buộc phương thức. Khi xác nhận thất bại dứt điểm và giải phóng giữ hạn mức theo quy trình, mới cho phép thử lại phù hợp. Lần thử lại phải có liên kết và cơ chế chống hoàn hai lần.

## 10. Các trường hợp biên làm lộ thiếu sót trong thiết kế

### 10.1. Một dòng tách thành nhiều kiện nhưng chỉ một kiện giao thành công

Không cập nhật cả dòng theo kiện đầu tiên. Phải biết từng kiện mang phần nào. Nhãn dòng “Giao một phần” cần số lượng đúng; mở chi tiết xem được phần còn lại đang giao hay thất lạc. Một kiện mất có thể dẫn tới giao lại hoặc bồi hoàn theo quyết định riêng, không tự suy ra từ nhãn giao thất bại.

### 10.2. Dòng có số lượng lớn hơn một nhưng không có sê-ri

Không có sê-ri không có nghĩa là không cần kiểm soát quyền. Có thể quản lý theo phần số lượng và số dư quyền trả. Hai yêu cầu đồng thời cùng nhắm “một chiếc bất kỳ đã nhận” phải tranh trên số dư chung, ngăn tổng quyền được giữ vượt lượng còn đủ điều kiện.

Khi cần xác định giá trị hoàn khác nhau do làm tròn hoặc ưu đãi phân bổ, phải chọn quy tắc phân bổ cho các đơn vị và giữ kết quả lịch sử. Không dùng câu “chiếc nào cũng giống nhau” để bỏ qua chênh lệch một đồng cần đối chiếu.

### 10.3. Bộ sản phẩm và quà tặng

Một bộ bán thương mại có thể được giao bằng nhiều thành phần. Đặc tả phải nói hoàn tất dòng bộ khi đủ thành phần nào, thiếu một thành phần có được coi đã giao một bộ không và quyền trả có yêu cầu đủ bộ không.

Nếu quà tặng là dòng riêng, trạng thái và số lượng giao quà cần rõ. Hủy một phần có thể làm thay đổi quyền quà theo chính sách đã chốt. Thay đổi quyền phải tạo quyết định và điều chỉnh có dấu vết, không tự xóa dòng quà đã giao khỏi lịch sử.

### 10.4. Đổi hàng sau khi đã giao

Khách trả một ấm và được duyệt đổi một ấm khác. L1 gốc vẫn có lịch sử giao ba và nhận trả một. Nghĩa vụ thay thế liên kết tới hồ sơ đổi, có tiến độ giữ, chuẩn bị và giao riêng.

Nếu dùng chung dòng hiển thị cho trải nghiệm khách, bên dưới vẫn cần phân biệt đơn vị gốc và đơn vị thay thế. Nếu không, giao chiếc thay thế sẽ làm `Q_delivered_ever` của nghĩa vụ gốc tăng thành bốn, vi phạm mẫu số ba hoặc làm hệ thống nhầm có thêm doanh thu.

### 10.5. Điều chỉnh bằng chứng giao hàng

Có thể cần sửa một xác nhận giao nhầm. Không xóa thông báo cũ rồi thay số tổng bằng tay. Cần nghiệp vụ hiệu chỉnh được phân quyền, nêu bằng chứng, phạm vi đơn vị bị ảnh hưởng, hệ quả với quyền trả và tiền đã hoàn nếu có.

Các phép suy ra phải được tính lại từ lịch sử đã hiệu chỉnh theo quy tắc được duyệt. Nếu đã phát sinh hậu mãi dựa trên bằng chứng cũ, phải đưa vào xử lý ngoại lệ thay vì tự âm thầm thu hồi quyền đã thực hiện.

### 10.6. Chuyển kho khi đang giữ hàng

Chuyển nguồn thực hiện không tạo thêm nghĩa vụ giao cho khách. Giữ cũ phải được thu hồi hoặc chuyển giao có kiểm soát trước khi giữ mới có hiệu lực đầy đủ. Trong giai đoạn chuyển, cần biết nguồn nào chịu trách nhiệm. Không cộng cả lượng giữ cũ và lượng giữ mới như hai phần được giao độc lập.

### 10.7. Phí giao hàng và COD

Ca EC-731 đã trả trước; không tự áp dụng phép tính đó cho COD. Với COD tách giao, phải xác định số phải thu từng lần, phí, số tiền thực thu và trách nhiệm đối soát. Giao thành công một phần không luôn đồng nghĩa đã thu đủ cả đơn.

Việc hủy phần chưa giao có thể giảm số cần thu tương lai thay vì tạo hoàn tiền, nếu khoản đó chưa được thu. Trả phần đã giao chỉ tạo tiền hoàn trong giới hạn quyền và tiền thực đã thu phù hợp. Trạng thái dòng phải giải thích nhánh này bằng dữ liệu, không đổi tất cả hủy thành “chờ hoàn”.

## 11. Đầu ra phân tích và tiêu chí nghiệm thu

### 11.1. Bộ tài liệu cần bàn giao

Một đặc tả dòng xử lý một phần nên có:

1. Định nghĩa dòng, phần số lượng, nhóm thực hiện, lần giao và nhánh thay thế.
2. Từ điển số lượng, các nhóm loại trừ nhau, các tập con và công thức đối chiếu.
3. Chính sách hủy, chặn giao, trả, đổi và hoàn tiền theo phần số lượng.
4. Bảng chuyển có sự kiện nguồn, điều kiện, quyền quyết định và tác động.
5. Quy tắc tổng hợp nhãn ở dòng, ở đầu đơn và các cờ ngoại lệ không được che.
6. Liên kết giá, ưu đãi, phí và phân bổ tiền, đủ giải thích đơn cũ.
7. Quy tắc chống lặp, xử lý thông báo đến muộn, mâu thuẫn và kết quả chưa rõ.
8. Bộ ca nghiệm thu có số lượng và tiền cụ thể, bao gồm trường hợp nhiều thao tác cùng tranh một quyền.

Sơ đồ chuyển trạng thái chỉ là một phần của đầu ra. Nếu sơ đồ ghi `PARTIAL -> COMPLETE` mà không có điều kiện số lượng, nó chưa đủ để kiểm thử.

### 11.2. Tiêu chí có thể kiểm chứng

| Mã | Bối cảnh và thao tác | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | L1 số lượng ba, giữ được hai, một chờ hàng | Dòng thể hiện hai đã giữ và một chờ; tổng nghĩa vụ bằng ba |
| AC-02 | Hai chiếc L1 trong F1 giao thành công | Giao lịch sử tăng hai; một chiếc vẫn phải giao; không đóng cả dòng |
| AC-03 | Gửi lại cùng thông báo giao thành công F1 | Số lượng không tăng lần nữa, lịch sử nhận trùng tra được |
| AC-04 | L2 có hai chiếc ở kho; hủy hợp lệ một chiếc | Một đã hủy, một còn phải giao; một giữ hàng được giải phóng đúng phạm vi |
| AC-05 | L2 đã giao một, hủy một | Không còn nghĩa vụ giao; giao diện vẫn nêu hủy một chứ không nói đã giao hai |
| AC-06 | L1 giao đủ ba, sau đó nhận trả một | Giao lịch sử vẫn ba; trả đã nhận một; khách giữ hai; không tự tạo hàng phải giao |
| AC-07 | Khoản hoàn 370.000 được duyệt nhưng chưa rõ kết quả | Tiền hoàn thành công chưa tăng; quyền đang giữ chặn hoàn trùng |
| AC-08 | Cùng phần số lượng đồng thời được yêu cầu hủy và bàn giao | Chỉ một kết quả trực tiếp thắng; không có đơn vị vừa hủy vừa ở vận chuyển |
| AC-09 | D1 thất bại, D2 thành công, sau đó nhận lại thất bại D1 | Dòng không bị kéo lùi khỏi kết quả D2; D1 vẫn có lịch sử riêng |
| AC-10 | Hai khách cùng giữ sản phẩm cuối | Chỉ một cam kết giữ thành công; dòng còn lại có kết quả và hướng xử lý rõ |
| AC-11 | Cả hai khoản hoàn của EC-731 thành công | Hoàn tổng 600.000; tiền ròng 1.010.000; phân bổ từng lý do khớp |
| AC-12 | Khách gửi lại cùng yêu cầu đặt đã được tiếp nhận | Trả về cùng cam kết hợp lệ; không nhân đôi dòng, giữ hàng hoặc khoản thu |

### 11.3. Kiểm tra tại mọi mốc thay vì chỉ kiểm tra nhãn cuối

Một ca kết thúc với đúng tiền và số lượng tổng vẫn có thể đã hoàn trùng rồi bù trừ bằng tay. Bởi vậy, kiểm thử cần quan sát sau từng mốc: số lượng nguồn và đích, quyền còn lại, cam kết giữ, bằng chứng vận chuyển và giao dịch tiền.

Các bất biến cần được kiểm tra ngay sau các sự kiện và sau khi xử lý lặp. Với thao tác đồng thời, kiểm tra cả hai thứ tự hợp lệ, không chỉ một kịch bản chạy tuần tự thuận lợi.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Giao 2/3 chiếc nhưng dòng chỉ ghi `DELIVERED` | Một nhãn che số lượng, chiếc còn lại rơi khỏi danh sách phải giao | Quản lý phần số lượng hoặc từng nghĩa vụ; hiển thị đã giao 2, còn 1 và lý do chờ |
| Cộng đã giao + đã trả + đang giao để khớp lượng mua | Hàng trả là tập con của đã giao, cùng chiếc bị đếm hai lần | Tách phân vùng nghĩa vụ khỏi lớp phủ hậu mãi; chỉ cộng các nhóm loại trừ nhau |
| Giao 3, trả 1 rồi sửa giao lịch sử còn 2 | Tự sinh nghĩa vụ giao thêm 1 hoặc làm sai tỷ lệ giao đúng | Giữ giao lịch sử 3, nhận trả 1, khách giữ 2; chỉ tạo nhánh thay thế khi có quyết định đổi |
| Đặt 2, hủy 1 rồi sửa số lượng gốc thành 1 | Mất cam kết ban đầu, không giải thích được ưu đãi, hoàn và tỷ lệ hủy | Giữ lượng chấp nhận 2, ghi hủy 1 cùng lý do, quyền hoàn và quyết định |
| COD giao một kiện thì dòng và đơn thành đã thanh toán toàn bộ | Đồng nhất bằng chứng giao với thu; bỏ sót số cần thu hoặc chưa đối soát | Theo dõi giao dịch thu và phân bổ riêng; chỉ phối hợp theo quy tắc đã chốt |
| Chia tiền hoàn 370.000 cho giá hiện tại để suy ra lượng trả | Sai khi giá đổi, ưu đãi phân bổ khác hoặc hoàn thiện chí không nhận hàng | Liên kết quyền hoàn với dòng/lần giao; giữ sổ tiền và sổ lượng riêng, đối chiếu bằng quan hệ nghiệp vụ |
| Thông báo thất bại cũ ghi đè thành công của lần thử mới | Lấy thứ tự nhận tin thay quan hệ nghiệp vụ, mở lại quyền hủy/hoàn sai | Gắn đúng lần thực hiện, kiểm tra phiên bản và quan hệ sự kiện; hiệu chỉnh mâu thuẫn qua người có quyền |
| Mất kết nối lúc hoàn thì đánh dấu thất bại và hoàn mới ngay | Chưa biết kết quả nhưng giải phóng quyền, có thể hoàn hai lần | Giữ trạng thái chưa rõ cùng hạn mức; tra soát hoặc gửi lại theo cơ chế chống lặp đã định |

## Bài thực hành

Các bài luyện dưới đây độc lập với nhau, không cộng số liệu giữa các bài.

### Bài 1: giao hai trong bốn, hủy một và chờ một

Một dòng L-A chấp nhận bốn chiếc, giá trị sau ưu đãi 150.000 đồng mỗi chiếc, đã trả trước đủ 600.000 đồng. Hai chiếc đã giao thành công. Trong hai chiếc còn ở kho, khách được chấp thuận hủy một, chiếc còn lại chờ hàng. Khoản hoàn phần hủy đã được duyệt nhưng chưa xác định kết quả giao dịch. Không có phí hoặc điều chỉnh khác.

Hãy lập số lượng ở bốn nhóm, tính phần còn hiệu lực và chưa giao, viết tóm tắt cho khách. Nêu tiền đã hoàn thành công có thể kết luận được bao nhiêu và cần bảo vệ quyền gì.

<details>
<summary>Phần tự đối chiếu bài 1</summary>

- `Q_accepted = 4`, `Q_cancelled = 1`, `Q_warehouse = 1`, `Q_carrier = 0`, `Q_delivered_ever = 2`.
- Đối chiếu: `4 = 1 + 1 + 0 + 2`.
- Còn hiệu lực ba chiếc; chưa giao một chiếc.
- Tóm tắt: “Đã nhận 2, chờ giao 1, đã hủy 1. Khoản hoàn 150.000 đồng đang được kiểm tra kết quả.”
- Chưa có bằng chứng thành công thì chưa ghi tăng tiền hoàn thành công. Không được tự coi 150.000 đã về tài khoản khách.
- Quyền hoàn 150.000 đang được giữ cho lần hoàn chưa rõ kết quả; không mở một lần hoàn mới độc lập trên cùng quyền. Việc gửi lại hoặc tra soát phải theo quy tắc chống lặp của phương thức.

</details>

### Bài 2: khách trả một sau khi đã nhận đủ

L-B có ba chiếc, không có hủy. Hai chiếc giao trong F-B1 và một chiếc trong F-B2; tất cả giao thành công. Khách được duyệt trả một chiếc thuộc F-B1, nhưng kho chưa nhận lại. Giá trị hoàn theo chính sách của chiếc đó là 220.000 đồng. Chính sách chỉ cho hoàn sau khi kiểm tra hàng về; không có đổi hàng.

Hãy phân biệt lượng giao lịch sử, lượng trả được duyệt, lượng trả đã nhận và lượng chưa giao của nghĩa vụ gốc. Có cần tạo một chiếc phải giao lại không? Có được ghi đã hoàn 220.000 chưa?

<details>
<summary>Phần tự đối chiếu bài 2</summary>

- Giao lịch sử bằng ba; chưa giao nghĩa vụ gốc bằng không.
- Trả được duyệt bằng một; trả đã nhận bằng không.
- Chưa đủ dữ kiện để nói khách đã trả xong hoặc kho đã thu hồi một chiếc. Phần quyền trả một chiếc được giữ cho hồ sơ đang mở để ngăn duyệt trùng.
- Không tạo chiếc phải giao lại vì ca không có đổi hàng hoặc quyết định thay thế.
- Chưa ghi hoàn thành công 220.000. Theo chính sách đề, điều kiện gửi hoàn sau kiểm tra hàng về cũng chưa đạt.
- Nhãn phù hợp: “Đã giao đủ 3; đang xử lý trả 1”, cùng thông tin bước khách cần thực hiện.

</details>

### Bài 3: hai lần thử giao và một thông báo đến muộn

L-C có hai chiếc cùng nhóm F-C. D1 giao thất bại, hàng vẫn ở phía vận chuyển. D2 sau đó giao thành công cả hai. Hệ thống nhận thêm một thông báo thất bại của D1, rồi nhận lại thông báo thành công D2. Không có hủy hay hậu mãi.

Hãy nêu số lượng sau mỗi mốc và xác định thông báo nào được làm thay đổi dòng. Cần liên kết gì trong dữ liệu để không nhầm D1 với D2?

<details>
<summary>Phần tự đối chiếu bài 3</summary>

- Sau thất bại D1, `Q_carrier = 2`, giao lịch sử bằng không; chưa có nhận lại kho hoặc hủy nên không chuyển sang nhóm khác.
- Sau thành công D2, `Q_carrier = 0`, `Q_delivered_ever = 2`.
- Thất bại D1 đến muộn chỉ bổ sung/đối chiếu lịch sử D1, không kéo lùi kết quả D2.
- Bản lặp thành công D2 không tăng giao lịch sử lần nữa.
- Cần định danh nhóm giao, lần thử giao, phần số lượng liên quan, bằng chứng kết quả và định danh chống lặp. Nếu kết quả mâu thuẫn trong cùng một lần thử, đưa vào cơ chế hiệu chỉnh thay vì tự chọn thông báo sau cùng.

</details>

### Bài 4: bàn giao đặc tả khi hủy cạnh tranh với giao và có hàng trả

Đơn O-D có một dòng L-D chấp nhận 3 chiếc, mỗi chiếc thực trả 180.000 đồng sau phân bổ ưu đãi; đã thu thẻ đủ 540.000, không phí, thuế hoặc điều chỉnh khác. Một chiếc thuộc G1 đã giao, hai chiếc thuộc G2 đang sẵn sàng bàn giao. Khách xin hủy đúng 1 chiếc G2 trong lúc kho xin bàn giao cả 2. Chính sách cho hủy trực tiếp chỉ khi phần đó chưa bàn giao; cửa quyết định chỉ cho một kết quả hiệu lực trên cùng đơn vị.

Cùng thời gian đó, khách được duyệt trả chiếc đã giao của G1. Kho đã nhận, kiểm tra và duyệt hoàn 180.000; lệnh hoàn R-D chưa rõ kết quả. Không có nhánh đổi hàng, phí không hoàn hoặc thay đổi ưu đãi. Mọi lệnh thu/hoàn đều phải liên kết đúng khoản thu ban đầu. Xét độc lập hai khả năng: **H** là quyết định hủy 1 thắng trước; **G** là bàn giao cả 2 thắng trước. Với H, quyền hoàn hủy 180.000 mới được tạo nhưng chưa gửi lệnh hoàn.

Yêu cầu đầu ra:

1. Lập bảng bốn nhóm nghĩa vụ gốc và lớp phủ trả cho H và G ngay sau cửa quyết định; đối chiếu mẫu số 3.
2. Nêu lượng còn hiệu lực, chưa giao, giao lịch sử và khách giữ. Viết tóm tắt dòng không làm khách tưởng hàng trả đang chờ giao lại.
3. Tách tiền đã thu, quyền hoàn theo từng lý do, hoàn thành công đã xác minh và hạn mức đang giữ. Nêu xử lý khi R-D được gửi lại hoặc nhận thông báo thành công hai lần.
4. Viết ba tiêu chí Given–When–Then cho cạnh tranh, liên kết quyền trả và chống hoàn trùng; chỉ rõ dữ liệu cần giữ để kiểm chứng.

<details>
<summary>Phần tự đối chiếu bài 4</summary>

| Nhánh | Hủy | Ở kho | Ở vận chuyển | Đã giao lịch sử | Trả đã nhận | Khách giữ |
|---|---:|---:|---:|---:|---:|---:|
| H | 1 | 1 | 0 | 1 | 1 | 0 |
| G | 0 | 0 | 2 | 1 | 1 | 0 |

- H: `3 = 1 + 1 + 0 + 1`; còn hiệu lực 2, chưa giao 1. Chiếc hủy không được bàn giao; chiếc G2 còn hiệu lực vẫn ở kho trong mốc này. Tóm tắt: “Đã giao 1 và nhận trả 1; hủy 1; còn 1 tại kho. Khoản hoàn trả đang tra soát; khoản hoàn hủy chưa gửi.”
- G: `3 = 0 + 0 + 2 + 1`; còn hiệu lực 3, chưa giao 2. Hủy trực tiếp không được chấp thuận; yêu cầu chặn giao, nếu có, là quyết định khác. Tóm tắt: “Đã giao 1 và nhận trả 1; đang giao 2; yêu cầu hủy chưa được đáp ứng. Khoản hoàn trả đang tra soát.”
- Cả hai nhánh giữ giao lịch sử 1 và khách giữ 0 vì chiếc G1 đã nhận lại; không tăng `Q_warehouse` của nghĩa vụ gốc từ hàng trả. Kho nhận trả quản lý vật thể đó ở hồ sơ riêng.
- Đã thu 540.000. Quyền hoàn trả 180.000 đang được R-D giữ; chưa có hoàn thành công được xác minh. H có thêm quyền hoàn hủy 180.000 chưa gửi, G không có quyền hoàn hủy. Quyền hoàn tổng của H là 360.000, G là 180.000, nhưng không vì vậy ghi đã hoàn các số đó. Hạn mức R-D đang giữ là 180.000 trên quyền trả và khoản thu liên quan; không lấy quyền hủy làm cớ tạo giao dịch trả thứ hai.
- Gửi lại R-D cùng nội dung phải tra được cùng giao dịch hoặc được xử lý theo cơ chế chống lặp của phương thức. Khi R-D thành công, tổng hoàn thành công tăng đúng 180.000 ở mỗi nhánh; nhận lại cùng kết quả không tăng nữa. H vẫn còn quyền hoàn hủy riêng chưa giải quyết. Ròng thực thu sau R-D là 360.000 ở cả hai, nhưng H còn nghĩa vụ hoàn hủy 180.000 nên chưa thể coi 360.000 là kết quả tiền cuối cùng.

Ba tiêu chí mẫu:

1. **Given** cùng một đơn vị G2 có yêu cầu hủy và bàn giao, **When** cửa quyết định chốt H hoặc G, **Then** đơn vị chỉ thuộc một nhóm hiện tại và hai thứ tự đều bảo toàn tổng 3; không tồn tại hủy 1 cùng bàn giao cả 2 trong nhánh H.
2. **Given** hồ sơ trả nhắm chiếc G1 đã giao, **When** kho nhận lại, **Then** giao lịch sử vẫn 1, nhận trả tăng 1 và không tạo nghĩa vụ giao thay thế; quyền trả đã dùng không được cấp lại cho yêu cầu trùng.
3. **Given** R-D giữ quyền 180.000 chưa rõ kết quả, **When** nhận yêu cầu gửi lại rồi hai thông báo thành công cùng giao dịch, **Then** chỉ có một tác động hoàn 180.000; không dùng quyền hủy của nhánh H để hoàn trùng quyền trả.

Để kiểm chứng cần giữ phạm vi đơn vị/phần số lượng G2, phiên bản và quyết định thắng, phân bổ G1/G2, bằng chứng nhận trả, quyền theo từng lý do, mã R-D và khoản thu tài trợ. Chỉ có nhãn cuối “xử lý một phần” không chứng minh được các kết quả trên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một dòng có cùng mã sản phẩm vẫn cần nhiều phần số lượng thay vì một trạng thái duy nhất?
2. Vì sao `Q_return_received_distinct` không được cộng như nhóm thứ năm trong phương trình lượng chấp nhận?
3. “Đã giao đủ phần còn hiệu lực” có chứng minh không có hủy hoặc hồ sơ hậu mãi đang mở không?
4. Khi phiếu giao mang hai chiếc của một dòng, vì sao không thể lấy số kiện bằng một để cập nhật số lượng đã giao?
5. Một bản chiếu giao diện đang chậm có được là căn cứ duy nhất duyệt hủy không? Cần kiểm tra gì?
6. Giao một chiếc thay thế có được làm tăng giao lịch sử của nghĩa vụ gốc từ ba lên bốn không? Vì sao?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Cùng sản phẩm không có nghĩa cùng vị trí, lần giao hoặc quyền xử lý. Phần số lượng giữ được hai chiếc đã giao, một chiếc chờ hàng và điều kiện thao tác khác nhau; một nhãn sẽ che ít nhất một sự thật.
2. Hàng khách trả đã từng nằm trong đã giao lịch sử; đó là lớp phủ hoặc tập con, không phải phân vùng nghĩa vụ mới. Cộng thêm sẽ đếm lại cùng đơn vị và phá bảo toàn.
3. Không. Mẫu số còn hiệu lực đã trừ hủy, còn trả/hoàn thuộc trục khác. Phải giữ nhãn phụ và số lượng hủy, hồ sơ đang mở để không đóng việc tài chính hoặc hậu mãi quá sớm.
4. Kiện là đơn vị vận chuyển, không phải đơn vị hàng hóa. Phải ánh xạ kiện tới phân bổ dòng và số lượng thực trong kiện; nếu không, dòng mang hai chiếc sẽ chỉ tăng một và còn nghĩa vụ giả.
5. Không. Cần kiểm tra nguồn có thẩm quyền, phần còn hủy được, phiên bản và kết quả cạnh tranh với bàn giao tại lúc quyết định. Bản chiếu cũ có thể còn hiện hàng ở kho dù bàn giao đã thắng.
6. Không. Nghĩa vụ gốc đã giao ba vẫn là ba; chiếc thay thế thuộc nhánh đổi được phê duyệt có liên kết riêng. Gộp thành bốn vừa vượt mẫu số gốc vừa có thể tạo nhầm quyền trả hoặc doanh thu.

</details>

## Checklist nghiệm thu

- [ ] Dòng gốc, phần số lượng, nhóm thực hiện và lần thử giao có định danh và phạm vi không dùng thay nhau.
- [ ] Mỗi đơn vị nghĩa vụ gốc chỉ thuộc một nhóm hủy, ở kho, ở vận chuyển hoặc đã giao lịch sử tại cùng mốc.
- [ ] Phương trình lượng bảo toàn sau từng lần tách, hủy, bàn giao và giao thành công; không chỉ kiểm tra nhãn cuối.
- [ ] Các phần con ở kho loại trừ nhau và không cộng tổng cam kết kho lần nữa vào các phần đã giữ/chuẩn bị.
- [ ] Lượng trả được yêu cầu, được duyệt và thực nhận tách biệt; quyền đã giữ hoặc đã dùng chặn duyệt trùng.
- [ ] Nhận trả không giảm lịch sử giao, không tự tăng lượng chưa giao và không tự tạo nhánh thay thế.
- [ ] Nhãn “giao đủ” có mẫu số rõ, vẫn hiện lượng hủy và hồ sơ trả/hoàn còn mở.
- [ ] Hủy cạnh tranh với bàn giao chỉ có một kết quả hiệu lực trên cùng phần; bằng chứng mâu thuẫn vào đối soát.
- [ ] Thông báo giao lặp hoặc D1 đến sau D2 không tăng lượng lần nữa hay kéo lùi kết quả đúng của D2.
- [ ] Hoàn theo giá phân bổ gốc; tiền thu, quyền hoàn, hạn mức đang giữ và hoàn thành công có liên kết đối chiếu riêng.
- [ ] COD chưa có bằng chứng thu không tự thành đã thanh toán; hủy phần chưa thu không sinh hoàn tiền giả.
- [ ] Gửi lại yêu cầu đặt không tạo thêm dòng hoặc giữ tồn; hai khách tranh sản phẩm cuối không có hai cam kết giữ vượt tồn.

## Kết luận: trạng thái phải dẫn đến hành động đúng trên đúng phần

Khi đơn được xử lý một phần, câu hỏi quan trọng là phần nào đang chịu nghĩa vụ hoặc quyền gì. Hãy bắt đầu từ dòng cam kết, tách các phần số lượng có thể theo dõi và giữ phương trình đối chiếu. Sau đó mới đặt nhãn cho khách, kho, chăm sóc khách và tài chính.

Một thiết kế dùng được phải giữ đồng thời những sự thật tưởng như đối lập: dòng đã giao đủ phần còn hiệu lực nhưng có hủy một phần; khách đã trả một chiếc nhưng lịch sử giao vẫn đủ ba; cửa hàng đã duyệt hoàn nhưng tiền chưa được xác nhận hoàn. Khi các sự thật này được thể hiện bằng số lượng, liên kết và điều kiện rõ ràng, nhãn trạng thái mới trở thành công cụ vận hành đáng tin cậy.

## Tài liệu tham khảo

1. [Shopify — FulfillmentOrderLineItem, GraphQL Admin API](https://shopify.dev/docs/api/admin-graphql/latest/objects/FulfillmentOrderLineItem): Tra cứu số lượng tổng và số còn cần thực hiện của dòng trong một fulfillment order; dùng để đối chiếu hạt phân bổ, không đồng nhất “fulfilled” của nền tảng với bằng chứng khách đã nhận trong mọi mô hình.
2. [commercetools — Orders API](https://docs.commercetools.com/api/projects/orders): Tra cứu trạng thái theo số lượng của line item, chuyển trạng thái và thông tin trả hàng; tham khảo việc tách tiến độ dòng khỏi trạng thái tổng của đơn.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra cứu hoàn một phần, các trạng thái và xử lý hoàn thất bại; dùng để tách quyền lợi được duyệt khỏi kết quả giao dịch tiền, không suy trạng thái hàng từ trạng thái hoàn.
