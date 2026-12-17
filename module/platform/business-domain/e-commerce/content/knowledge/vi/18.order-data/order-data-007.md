# Xác định dữ liệu địa chỉ và liên hệ phải giữ theo lịch sử đơn

> **Trọng tâm bài học:** Xác định địa chỉ và liên hệ nào phải được chốt theo từng đơn, nhóm giao và lần lấy hàng trả để lịch sử còn giải thích được khi hồ sơ khách thay đổi. **Nguyên tắc cốt lõi:** Tách bản chụp ban đầu, yêu cầu thay đổi, phiên bản được chấp thuận và bằng chứng đã truyền; đổi thông tin nhận hàng không tự đổi giá đã chốt hoặc quyền nhận tiền hoàn.

## Mục tiêu học tập

- Phân biệt sổ địa chỉ hiện hành, bản chụp khi chấp nhận đơn và chỉ dẫn đã dùng cho từng lần giao.
- Lập danh mục trường tối thiểu theo vai trò người mua, người nhận, người liên hệ giao và người bàn giao hàng trả.
- Thiết kế phạm vi đổi địa chỉ theo nhóm giao, dòng đơn và số lượng, kèm điều kiện phí, phiên bản và nhãn vận chuyển.
- Kiểm chứng việc gửi lại yêu cầu hoặc sửa đồng thời không tạo thêm thay đổi có hiệu lực và không ghi đè quyết định đã chấp thuận.
- Tính phần tiền hàng hoàn theo phân bổ giảm giá gốc, đồng thời giới hạn dữ liệu liên hệ được xem và chuyển cho đối tác.

## 1. Vì sao địa chỉ đúng hôm nay có thể làm sai một đơn hàng cũ?

Trong thương mại điện tử, sổ địa chỉ của khách hàng phục vụ lần mua tiếp theo, còn dữ liệu địa chỉ trên đơn hàng giải thích một giao dịch đã xảy ra. Hai mục đích này không thay thế cho nhau. Nếu đơn chỉ trỏ đến một bản ghi địa chỉ đang được khách sửa thường xuyên, việc đổi nhà có thể khiến màn hình đơn cũ hiển thị địa chỉ mới. Khi đó bộ phận hỗ trợ không còn biết người mua đã yêu cầu giao đi đâu, kho đã nhận chỉ dẫn nào và người vận chuyển đã được cung cấp số điện thoại nào.

Bài học thuộc chương **Dữ liệu đơn hàng** trong phạm vi phân tích nghiệp vụ thương mại điện tử. Trọng tâm là xác định dữ liệu địa chỉ và liên hệ cần giữ để bảo toàn ý nghĩa của đơn, cách ghi nhận thay đổi sau khi đặt hàng, và cách dùng đúng phiên bản trong giao hàng, hủy, đổi trả hoặc xử lý tranh chấp. Đây không phải bài thiết kế sổ khách hàng chung hay bài hướng dẫn thu thập càng nhiều thông tin cá nhân càng tốt.

Có ba câu hỏi khác nhau cần được trả lời độc lập:

1. **Khách đang muốn dùng địa chỉ nào?** Đây thường là dữ liệu hiện hành trong hồ sơ hoặc bản nháp thanh toán.
2. **Khách đã yêu cầu địa chỉ nào khi đơn được chấp nhận?** Đây là dữ liệu lịch sử của giao dịch.
3. **Một kiện cụ thể đã thực sự được xử lý theo địa chỉ và chỉ dẫn nào?** Đây là dữ liệu gắn với lần thực hiện giao hàng đó.

Ví dụ, khách cập nhật số điện thoại mặc định sau khi mua. Đơn đã giao không được đổi số liên hệ lịch sử theo hồ sơ mới. Nhưng nếu khách đang cần nhận một kiện chưa xuất kho bằng số mới, hệ thống có thể tiếp nhận yêu cầu thay đổi có kiểm soát cho kiện đó. “Không cập nhật theo hồ sơ” không có nghĩa là “cấm mọi thay đổi hợp lệ”.

Sau bài học, người học cần xác định được:

- Đâu là nguồn dữ liệu hiện hành, đâu là bản chụp giao dịch và đâu là bằng chứng thực hiện.
- Trường dữ liệu nào cần giữ, ở cấp đơn, nhóm giao hay từng lần giao.
- Khi nào được thay đổi, thay đổi có hiệu lực với đối tượng nào và cần xác nhận từ ai.
- Cách xử lý đơn chia kiện, khách mua không tài khoản, gửi lại yêu cầu và thay đổi đồng thời.
- Tiêu chí nghiệm thu để một thay đổi địa chỉ không làm sai phí, quyền nhận hàng hoặc quyền hoàn tiền.

## 2. Phân biệt các loại địa chỉ và người liên hệ

### 2.1. Bản chụp không phải bản sao toàn bộ hồ sơ khách hàng

**Bản chụp địa chỉ/liên hệ của đơn** là tập dữ liệu được chốt cho một mục đích giao dịch tại một thời điểm nghiệp vụ xác định. Nó có thể được khởi tạo từ sổ địa chỉ nhưng phải còn ý nghĩa khi nguồn thay đổi hoặc bị xóa. Bản chụp chỉ chứa những trường cần thiết cho mục đích đó, không mặc nhiên sao chép mọi thuộc tính trong tài khoản.

Một mã `source_address_id` hữu ích cho việc biết dữ liệu đến từ đâu. Tuy nhiên, chỉ có mã này là không đủ để hiển thị lịch sử. Ngược lại, chỉ lưu chuỗi địa chỉ đã ghép cũng chưa đủ nếu cần xác định vùng phục vụ, mã bưu chính, quy tắc hạn chế hàng hoặc lịch sử thay đổi từng mục.

### 2.2. Các vai trò không được nhập làm một

| Vai trò dữ liệu | Câu hỏi nó trả lời | Có nhất thiết cùng một người? | Phạm vi lịch sử cần xem xét |
|---|---|---|---|
| Người mua | Ai thực hiện giao dịch hoặc đứng tên mua? | Không | Đơn hàng và tài khoản/phiên mua tương ứng |
| Người nhận hàng | Ai được liên hệ để nhận kiện? | Không | Nhóm giao, kiện hoặc lần giao theo chính sách |
| Người liên hệ giao hàng | Liên hệ ai khi tài xế cần hướng dẫn? | Có thể khác người nhận | Luồng thực hiện giao hàng được chỉ định |
| Chủ thể thông tin lập hóa đơn | Thông tin nào được cung cấp cho chứng từ? | Không | Hồ sơ chứng từ riêng của giao dịch |
| Người gửi trả | Ai và ở đâu bàn giao hàng trả? | Không | Yêu cầu trả hàng hoặc lần lấy hàng trả |
| Điểm nhận hàng | Khách nhận tại cửa hàng/tủ nhận/điểm đối tác nào? | Không phải địa chỉ nhà của khách | Đơn hoặc nhóm giao lựa chọn hình thức nhận đó |
| Điểm trả hàng | Hàng trả phải đến kho/cửa hàng nào? | Không phải người gửi trả | Tuyến trả hàng được chấp thuận |

Không suy luận “số của người mua chính là số của người nhận”. Một người có thể mua quà cho người khác, đặt hộ cha mẹ hoặc đặt giao đến văn phòng. Cũng không dùng địa chỉ giao hàng để xác định người được nhận tiền hoàn. Quyền hoàn tiền và phương thức hoàn cần dựa vào giao dịch thanh toán cùng chính sách hoàn tiền, không dựa vào việc ai đang sở hữu số điện thoại liên hệ trên kiện.

Địa chỉ lập hóa đơn có thể trùng địa chỉ giao hàng khi khách chọn như vậy. Nếu cần giữ hai vai trò, hệ thống vẫn phải ghi nhận ý nghĩa của từng vai trò; không dùng một liên kết động khiến sửa địa chỉ nhận hàng làm đổi dữ liệu chứng từ đã phát hành.

### 2.3. Bốn lớp dữ liệu nên tách về mặt nghiệp vụ

```mermaid
flowchart LR
    P[Hồ sơ và sổ địa chỉ hiện hành] --> D[Bản nháp thanh toán]
    D --> O[Bản chụp khi đơn được chấp nhận]
    O --> F[Phiên bản chỉ dẫn của từng nhóm giao]
    F --> C[Bằng chứng gửi cho bên vận chuyển]
    F --> H[Lịch sử thay đổi được chấp thuận]
    O --> R[Yêu cầu đổi trả độc lập]
```

Các mũi tên thể hiện nguồn tham chiếu hoặc điểm khởi tạo, không có nghĩa các lớp phía sau tự cập nhật theo lớp phía trước. Chẳng hạn sổ địa chỉ đổi từ A sang B không làm bản chụp của đơn đổi từ A sang B. Việc sửa dữ liệu hiện hành để mua lần sau cũng không phải yêu cầu chuyển hướng một kiện đang vận chuyển.

## 3. Chốt thời điểm, phạm vi và cam kết lịch sử

### 3.1. Phải định nghĩa “lúc đặt hàng” bằng sự kiện rõ ràng

Một hệ thống có thể có bản nháp, yêu cầu đặt hàng, đơn chờ thanh toán và đơn được chấp nhận. Nếu BA chỉ viết “lưu địa chỉ lúc checkout”, các đội có thể chọn những thời điểm khác nhau. Bài này dùng giả định: **bản chụp ban đầu được chốt khi yêu cầu đặt hàng được hệ thống chấp nhận thành đơn**, không phải khi khách chỉ mở trang thanh toán.

Nếu sản phẩm thực tế sử dụng mốc khác, đặc tả cần thay giả định trên bằng sự kiện chính xác. Cần thống nhất tối thiểu:

- Sự kiện nào tạo bản chụp đầu tiên và số phiên bản đầu tiên.
- Khách đã xác nhận nội dung nào trước sự kiện đó.
- Kết quả kiểm tra vùng giao, thông tin bắt buộc và phí nào còn hiệu lực.
- Địa chỉ lấy từ bản nháp nào, không lấy ngẫu nhiên từ giá trị hồ sơ mới nhất khi xử lý bất đồng bộ.
- Khi yêu cầu đặt hàng bị từ chối, dữ liệu bản nháp được xử lý theo chính sách riêng, không hiển thị như lịch sử của một đơn đã được chấp nhận.

Ví dụ: khách xác nhận địa chỉ A, rồi một thiết bị khác cập nhật địa chỉ mặc định thành B trong lúc yêu cầu đang được xử lý. Nếu phản hồi chấp nhận đơn vẫn dựa trên lần xác nhận A thì bản chụp đơn phải là A. Không để tác vụ phía sau đọc lại hồ sơ và âm thầm thay bằng B.

### 3.2. Cấp đơn không đủ cho mọi trường hợp

Với đơn chỉ có một nơi giao, bản chụp cấp đơn có thể làm mặc định cho toàn bộ đơn. Nhưng khi đơn được tách thành nhiều nhóm giao, mỗi nhóm cần xác định chính xác phiên bản địa chỉ đang có hiệu lực. Nếu cho phép một đơn giao nhiều địa chỉ ngay từ đầu, cần ánh xạ dòng đơn và số lượng vào từng nhóm, không lưu một trường `shipping_address` duy nhất rồi đoán phần còn lại.

Ví dụ `L1` có 3 sản phẩm: 2 sản phẩm thuộc nhóm `F1`, 1 sản phẩm thuộc `F2`. Việc đổi địa chỉ cho `F1` không mặc nhiên áp dụng cho toàn bộ `L1`. Phạm vi thay đổi cần ghi được `L1 × 2` tại `F1`, không chỉ mã dòng `L1`.

**Đơn vị tác động phải tương thích với đơn vị thực hiện.** Nếu hãng vận chuyển chỉ nhận thay đổi theo vận đơn, đề nghị ở cấp dòng đơn có thể cần chuyển thành các yêu cầu riêng cho từng vận đơn. Nếu một kiện không thể tách nữa, hệ thống không được hứa đổi địa chỉ cho riêng một món trong kiện đó.

### 3.3. Ba cam kết lịch sử cần phát biểu riêng

| Cam kết | Điều phải giữ | Điều không được suy ra quá mức |
|---|---|---|
| Lịch sử yêu cầu | Khách hoặc người được phép đã yêu cầu gì, lúc nào, cho phạm vi nào | Yêu cầu đã được chấp thuận hoặc đã gửi cho hãng |
| Lịch sử quyết định | Yêu cầu được chấp thuận, từ chối hay chỉ áp dụng một phần, căn cứ nào | Hãng vận chuyển đã nhận và thực hiện |
| Lịch sử thực hiện | Phiên bản nào đã được chuyển giao, được xác nhận và dùng ở lần giao nào | Người nhận thực tế luôn giống người mua hoặc nội dung đơn ban đầu |

Vì vậy, một trường “địa chỉ mới nhất” không đủ thay thế ba loại bằng chứng này. Màn hình hỗ trợ cần cho biết đang xem dữ liệu ban đầu, dữ liệu được phép dùng hiện tại hay dữ liệu đã thực sự truyền đi.

## 4. Xây dựng danh mục dữ liệu tối thiểu có ý nghĩa

Bảng dưới đây là danh mục nghiệp vụ tham khảo. Tên trường là gợi ý để phân tích, không phải yêu cầu sao chép nguyên mẫu cơ sở dữ liệu. Trường nào không phục vụ thị trường, phương thức giao hay mục đích của sản phẩm thì không thu thập chỉ vì có trong bảng.

### 4.1. Nhận diện, địa chỉ và liên hệ

| Nhóm | Dữ liệu có thể cần giữ | Lý do giữ | Ràng buộc cần chốt |
|---|---|---|---|
| Nhận diện bản chụp | Mã bản chụp, phiên bản, vai trò, mã đơn/nhóm giao | Phân biệt các nội dung có cùng nguồn | Không dùng mã nguồn thay bản chụp |
| Nguồn | Nhập mới, sổ địa chỉ, điểm nhận; mã nguồn nếu có | Giải thích nguồn khởi tạo | Xóa nguồn không làm mất nghĩa lịch sử còn được phép giữ |
| Người nhận | Tên hoặc tên hiển thị cần cho giao hàng | Nhận diện đối tượng được liên hệ | Không thu thập giấy tờ nhận dạng mặc định |
| Điện thoại | Giá trị cần giao tiếp, mã quốc gia hoặc dạng chuẩn hóa phù hợp | Tránh nhập nhằng định dạng và tuyến liên hệ | Không mặc định đã xác minh quyền sở hữu chỉ vì đúng định dạng |
| Email giao dịch | Email được chỉ định nhận cập nhật nếu quy trình cần | Gửi xác nhận và thông báo có căn cứ | Phân biệt với email đăng nhập; không mặc nhiên cho phép quảng cáo |
| Dòng địa chỉ | Số nhà, đường, tòa nhà, căn hộ hoặc thành phần tương đương | Khôi phục nội dung có thể giao được | Không ép mọi quốc gia có cùng cấu trúc |
| Đơn vị địa lý | Mã và nhãn tại thời điểm chọn, cấp địa lý có ý nghĩa | Giải thích vùng giao và cách hiển thị lịch sử | Mã cũ ngừng dùng không được khiến địa chỉ cũ thành rỗng |
| Quốc gia/mã bưu chính | Mã quốc gia; mã bưu chính khi cần | Phân biệt vùng phục vụ, định dạng và tuyến giao | Trường bắt buộc phụ thuộc ngữ cảnh, không đặt quy tắc toàn cầu tùy tiện |
| Điểm nhận | Mã điểm, nhãn và địa chỉ có hiệu lực khi chọn | Nhận tại đúng địa điểm và đối chiếu khi điểm đóng | Không chỉ lưu mã điểm có thể bị thay nội dung |
| Chỉ dẫn giao | Nội dung ngắn thực sự cần cho lần giao | Tìm vị trí hoặc bàn giao phù hợp | Hạn chế thông tin nhạy cảm và không sao chép sang mọi đơn sau |

Đối với địa lý có danh mục mã thay đổi, có thể cần vừa giữ mã để đối chiếu vừa giữ nhãn lịch sử để con người đọc được. Nếu cần tra một danh mục có phiên bản để khôi phục nhãn, phải bảo đảm phiên bản đó còn khả dụng trong thời gian sử dụng dữ liệu. Chỉ lưu mã hiện hành mà không giữ ngữ cảnh là một nguồn mất lịch sử phổ biến.

Dữ liệu chuẩn hóa phải phục vụ kiểm tra và giao tiếp, không được tự ý làm đổi ý nghĩa. Loại khoảng trắng thừa thường khác với việc bỏ số căn hộ hoặc tự đổi một đơn vị địa lý. Nếu công cụ đề xuất địa chỉ chuẩn hóa khác đáng kể nội dung khách nhập, cần cơ chế xác nhận; cần biết nội dung nào khách xác nhận và nội dung nào đã được dùng để giao.

### 4.2. Phạm vi, thời gian và quyết định

| Nhóm | Dữ liệu nghiệp vụ cần xác định | Ví dụ câu hỏi phải trả lời được |
|---|---|---|
| Phạm vi sử dụng | Đơn, nhóm giao, dòng và số lượng; vai trò giao/nhận trả/lập hóa đơn | Thay đổi này có áp dụng cho món đã giao không? |
| Thời điểm | Lúc ghi nhận, lúc quyết định, lúc có hiệu lực và lúc đối tác xác nhận nếu khác nhau | Khi khách gọi lại, hãng đã nhận bản mới chưa? |
| Tác nhân | Người mua, người được ủy quyền, nhân viên, hệ thống/đối tác; mã định danh phù hợp | Ai được phép yêu cầu và ai đã duyệt? |
| Kênh và nguồn yêu cầu | Cổng tự phục vụ, hỗ trợ, tích hợp; mã yêu cầu | Hai lần gọi là cùng một yêu cầu hay hai thay đổi? |
| Lý do | Mã lý do và diễn giải tối thiểu cần thiết | Đổi số liên hệ hay thay cả nơi giao? |
| Kết quả kiểm tra | Vùng giao, trạng thái kiện, phí bổ sung, hạn chế sản phẩm | Vì sao một kiện được đổi còn kiện khác không? |
| Phiên bản liên quan | Bản trước, bản đề nghị, bản được chấp thuận, bản đã truyền đi | Nhãn đang in có dùng đúng bản không? |
| Kết quả xử lý | Chờ xác nhận, được duyệt, bị từ chối, hết hạn, bị thay thế | Có được nói với khách “đã đổi” chưa? |

Thời điểm dữ liệu đến hệ thống không nhất thiết là thời điểm nghiệp vụ xảy ra. Đối tác có thể gửi xác nhận trễ. Trong lịch sử cần phân biệt hai mốc nếu khác biệt đó ảnh hưởng việc giải thích quyết định, không ghi đè mốc trước bằng mốc nhận cuối cùng.

### 4.3. Dữ liệu không nên mặc nhiên đưa vào bản chụp

Không lưu mật khẩu, mã đăng nhập một lần, toàn bộ nội dung trao đổi hỗ trợ, ảnh giấy tờ hoặc thông tin thanh toán đầy đủ trong ghi chú địa chỉ. Không yêu cầu khách để mã mở cửa thường trực nếu quy trình có lựa chọn an toàn hơn. Không dùng ghi chú giao hàng làm kho dữ liệu tùy ý vì các trường này thường được chuyển sang nhiều bên.

Nếu thật sự cần thông tin đặc biệt để bàn giao, phải xác định rõ mục đích, người được xem, nơi truyền đến và thời điểm gỡ bỏ. Ghi chú cần cho tài xế trong ngày giao không đương nhiên cần còn nguyên nhiều năm để nhân viên khác đọc lịch sử đơn.

## 5. Mô hình lịch sử: dữ liệu ban đầu, phiên bản có hiệu lực và bằng chứng bàn giao

### 5.1. Mô hình khái niệm

```text
ORDER
  order_id
  accepted_at
  original_delivery_snapshot_id

DELIVERY_CONTACT_SNAPSHOT
  snapshot_id, version
  role
  recipient_name, phone, delivery_email?
  address_components, address_display
  geography_reference_version?
  source_type, source_address_id?
  captured_at

FULFILLMENT_ADDRESS_ASSIGNMENT
  fulfillment_group_id
  order_line_id + quantity trong phạm vi nhóm
  effective_snapshot_id
  effective_from

ADDRESS_CHANGE_REQUEST
  request_id, order_id, requested_scope
  expected_effective_version
  proposed_snapshot_id
  requested_at, requested_by
  decision, decision_reason, decided_at
  confirmed_fee_change?

DELIVERY_HANDOFF_REFERENCE
  fulfillment_group_id, shipment_id
  transmitted_snapshot_id
  transmission_reference, acknowledged_at?
```

Mô hình mô tả quan hệ cần phân tích, không bắt buộc mỗi khối là một bảng vật lý. Tùy kiến trúc, có thể lưu phiên bản hoặc lưu sự kiện và khôi phục trạng thái. Dù chọn cách nào, các câu hỏi nghiệp vụ vẫn phải trả lời được và việc lưu lịch sử không được làm lộ dữ liệu cá nhân không cần thiết.

Một lần thay đổi hợp lệ tạo nội dung phiên bản mới và quan hệ hiệu lực mới, thay vì sửa mất bản cũ còn cần cho đối chiếu. Nhưng “không sửa mất lịch sử nghiệp vụ” không đồng nghĩa “mọi dữ liệu cá nhân phải bất biến mãi mãi”. Cơ chế hạn chế truy cập, xóa hoặc giảm nhận dạng theo chính sách dữ liệu cần được thiết kế song song.

### 5.2. Một số bất biến nghiệp vụ

1. Sửa hồ sơ không tự thay bản chụp đơn hoặc địa chỉ của kiện đang xử lý.
2. Mỗi nhóm giao có đúng một chỉ dẫn địa chỉ có hiệu lực tại một thời điểm theo quy tắc đã chọn; lịch sử không có khoảng chồng lấn khó giải thích.
3. Phiên bản đã truyền cho đối tác phải được nhận diện độc lập với phiên bản đang đề nghị.
4. Đề nghị bị từ chối không trở thành chỉ dẫn có hiệu lực.
5. Đề nghị mới không được ghi đè quyết định vừa được chấp thuận trên một phiên bản khác mà không phát hiện xung đột.
6. Gửi lại cùng một yêu cầu không tạo thêm thay đổi, thêm khoản phí hay thêm thông báo xác nhận mâu thuẫn.
7. Địa chỉ của yêu cầu lấy hàng trả không sửa lại địa chỉ giao ban đầu của đơn.
8. Số điện thoại liên hệ không tự trao quyền xem toàn bộ đơn hay đổi phương thức hoàn tiền.
9. Khi ẩn/xóa dữ liệu theo chính sách, hệ thống không tự lấy địa chỉ hiện hành để lấp chỗ trống của lịch sử.
10. Thông tin hiển thị cho khách, kho và đối tác phải chỉ rõ vai trò, phạm vi và trạng thái phù hợp, không gom mọi thứ dưới nhãn “địa chỉ mới”.

### 5.3. Sự kiện nên ghi gì?

Một nhật ký thay đổi có thể lưu `request_id`, `old_snapshot_id`, `new_snapshot_id`, phạm vi, quyết định, tác nhân và các mốc thời gian. Nhật ký ứng dụng thông thường không cần lặp lại toàn bộ tên, điện thoại và địa chỉ dạng rõ. Dữ liệu đầy đủ nên ở nơi được kiểm soát đúng mục đích; nhật ký tham chiếu tới phiên bản đó và dùng dạng che khi hiển thị.

Nếu hệ thống dùng nhật ký sự kiện lưu dài hạn, cần chủ động xác định cách bảo vệ hoặc loại bỏ dữ liệu nhận dạng khỏi sự kiện khi hết mục đích lưu. Đừng chỉ thêm địa chỉ dạng rõ vào mọi sự kiện rồi coi đó là điều kiện bắt buộc để truy vết.

## 6. Quy tắc thay đổi theo trạng thái thực hiện

### 6.1. Quyền yêu cầu khác quyền chấp thuận

Khách có thể gửi yêu cầu đổi địa chỉ bất cứ lúc nào qua kênh cho phép, nhưng hệ thống không phải lúc nào cũng chấp nhận. “Có nút gửi” và “đã đổi thành công” là hai kết quả khác nhau. Đặc tả cần nói rõ cách kiểm tra người yêu cầu và cách xác nhận dữ liệu mới mà không gửi thông tin của đơn cho một người chỉ biết mã đơn.

Với khách mua không tài khoản, cần cơ chế truy cập phù hợp như liên kết quản lý có kiểm soát hoặc bước xác minh theo quy trình sản phẩm. Không cho sửa chỉ bằng mã đơn và số điện thoại nhập tùy ý. Đối với nhân viên hỗ trợ, quyền xem dữ liệu và quyền sửa dữ liệu có thể khác nhau; khả năng mở màn hình không tự tạo quyền chuyển hướng hàng.

### 6.2. Ma trận quyết định minh họa

Bảng này là chính sách giả định của tình huống học tập, không phải quy tắc chung của mọi người bán hoặc hãng vận chuyển.

| Trạng thái nhóm giao | Đổi số liên hệ | Đổi nơi giao | Điều kiện nghiệp vụ cần làm rõ |
|---|---|---|---|
| Đơn được chấp nhận, chưa tạo giao | Có thể cho phép | Có thể cho phép | Xác thực quyền, kiểm tra vùng giao, phí và cam kết mới |
| Đã phân kho, chưa in nhãn | Có thể cho phép | Có thể cho phép có điều kiện | Có cần đổi kho, giữ tồn hoặc tách nhóm lại không? |
| Đã in nhãn, chưa bàn giao | Không được chỉ sửa màn hình | Có thể cần hủy nhãn và tạo lại | Xác nhận kho đã ngừng dùng nhãn cũ trước khi báo hoàn tất |
| Đã bàn giao vận chuyển | Gửi yêu cầu qua quy trình đối tác | Không cam kết ngay | Phân biệt gửi yêu cầu với đối tác xác nhận thực hiện |
| Đang giao | Tùy khả năng đối tác và xác thực | Có thể bị giới hạn hoặc từ chối | Không hứa vượt phạm vi dịch vụ; thông báo rủi ro và phương án rõ ràng |
| Đã giao | Không sửa bằng chứng lịch sử | Không sửa nơi đã giao | Nếu có sai lệch, ghi nhận điều tra hoặc đính chính có truy vết |
| Đã hủy | Giữ theo chính sách lịch sử | Không dùng để phát sinh giao mới | Đặt lại đơn là giao dịch mới, không hồi sinh chỉ dẫn cũ một cách ngầm định |
| Đang trả hàng | Quản lý liên hệ lấy hàng trả riêng | Quản lý địa chỉ lấy trả riêng | Không ảnh hưởng các kiện đi chưa kết thúc nếu không có yêu cầu riêng |

Nếu đối tác không hỗ trợ thay đổi, cần trả kết quả không thực hiện được và hướng dẫn theo chính sách đã duyệt. Không ghi bản đề nghị thành “địa chỉ vận chuyển hiện tại” để tạo cảm giác đã đổi, trong khi nhãn hoặc dữ liệu hãng vẫn giữ giá trị cũ.

### 6.3. Luồng thay đổi được kiểm soát

```mermaid
flowchart TD
    A[Nhận yêu cầu và phạm vi] --> B{Người yêu cầu có quyền?}
    B -- Không --> X[Từ chối, không lộ dữ liệu đơn]
    B -- Có --> C[Đọc phiên bản hiện có và trạng thái nhóm giao]
    C --> D{Dữ liệu, vùng giao và điều kiện có hợp lệ?}
    D -- Không --> Y[Nêu phần không thể áp dụng]
    D -- Có --> E[Thông báo phí, thời gian và phạm vi được đề nghị]
    E --> F{Khách chấp thuận các thay đổi cần thiết?}
    F -- Không --> Z[Giữ chỉ dẫn hiện có]
    F -- Có --> G{Phiên bản và trạng thái còn phù hợp?}
    G -- Không --> C
    G -- Có --> H[Ghi quyết định, áp dụng hoặc chờ đối tác]
    H --> I[Đồng bộ nhãn và bên thực hiện theo quy trình]
    I --> J[Hiển thị kết quả xác nhận đúng mức]
```

Bước kiểm tra lại trước khi áp dụng rất quan trọng. Một kiện có thể vừa được bàn giao trong lúc nhân viên đang mở hộp thoại sửa. Quy tắc không được chỉ dựa trên trạng thái khi mở màn hình; phải xét lại tại thời điểm chấp thuận hoặc chuyển giao thay đổi theo ranh giới nghiệp vụ của hệ thống.

Khi cần chờ đối tác, dữ liệu có thể thể hiện đồng thời: bản đang có hiệu lực theo xác nhận gần nhất, bản đề nghị mới và trạng thái chờ. Khách cần biết nên trông đợi giao đến đâu trong lúc chờ. Sau khi đối tác xác nhận, ghi mốc có hiệu lực tương ứng; nếu từ chối, giữ kết quả từ chối cùng căn cứ cần thiết.

### 6.4. Thay đổi một phần phải có sự đồng ý đúng phạm vi

Nếu khách yêu cầu “đổi cả đơn sang B” nhưng chỉ một trong hai kiện còn đổi được, không tự coi “đổi kiện thứ nhất” là hoàn tất yêu cầu ban đầu. Có thể đưa ra phương án một phần, liệt kê kiện/dòng/số lượng được áp dụng và phần còn giữ địa chỉ cũ; chỉ thực hiện khi đã có căn cứ chấp thuận theo quy trình.

Nếu khách đã chọn “chỉ đổi những kiện chưa bàn giao” và được giải thích rõ, có thể áp dụng đúng phạm vi đó mà không hỏi lại cùng một nội dung. Cần lưu quyết định phạm vi, không dựa vào ghi chú mơ hồ để sau này suy đoán ý khách.

## 7. Ví dụ hoàn chỉnh: một đơn, hai kiện, hai lịch sử địa chỉ

### 7.1. Dữ kiện ban đầu

Tất cả tên, địa chỉ và mã sau là dữ liệu giả định để học, không phải thông tin khách thật. “Khu A”, “khu B” là ký hiệu vùng giao của tình huống, không mô tả đơn vị hành chính thực tế.

Đơn `O-2407` được chấp nhận với người mua `C01`. Người nhận được chỉ định là “Người nhận Minh”, điện thoại mẫu `0900***111`, tại **địa chỉ A: Căn 4, số 12 Đường Mẫu, khu A**. Trong lưu trữ kiểm soát có số đầy đủ theo quy trình; bài học và màn hình không cần thiết chỉ dùng dạng che.

| Dòng | Hàng | Số lượng | Giá một đơn vị | Giảm giá đã phân bổ cho dòng | Giá trị hàng phải trả |
|---|---|---:|---:|---:|---:|
| L1 | Áo thun SKU-A | 2 | 200.000đ | 40.000đ | 360.000đ |
| L2 | Ba lô SKU-B | 1 | 500.000đ | 50.000đ | 450.000đ |

Phí giao của đơn là 30.000đ; tổng phải trả là `360.000 + 450.000 + 30.000 = 840.000đ`. Tình huống không xét thêm thuế hoặc phụ phí khác. Mỗi áo có giá trị hàng sau phân bổ giảm giá là 180.000đ. Hệ thống tách `L1 × 2` vào nhóm `F1`, `L2 × 1` vào nhóm `F2`. Cả hai cùng dùng bản chụp `S1` của địa chỉ A khi đơn được chấp nhận.

Để có thể điền trọn bộ bản ghi mẫu, tình huống dùng thêm **B: Số 5 Đường Ví Dụ, khu B**, cùng người nhận Minh và số mẫu `0900***222`; **C: Số 9 Đường Thực Hành, khu C**, người bàn giao “Người bàn giao Hà”, số mẫu `0900***555`. Khách chấp thuận B chỉ cho F1 tại T4; C chỉ dùng cho R1 tại T6. Các chuỗi che là cách trình bày tài liệu, không phải số điện thoại có thể gọi.

### 7.2. Diễn tiến và cách hiểu đúng

| Mốc | Sự kiện | Dữ liệu hiện hành cần thể hiện | Lịch sử không được làm mất |
|---|---|---|---|
| T0 | Đơn được chấp nhận | Đơn gốc dùng S1; F1 và F2 tham chiếu S1 | Nội dung khách xác nhận tại T0 |
| T1 | Khách sửa địa chỉ mặc định thành B | Hồ sơ hiện hành là B | Đơn và hai nhóm giao vẫn là S1 |
| T2 | F2 được bàn giao với S1 | Đối tác xử lý F2 theo S1 | Mã phiên bản đã truyền và bằng chứng bàn giao |
| T3 | Khách yêu cầu đổi cả đơn sang B, số mẫu `0900***222` | Yêu cầu mới đang được xem xét | Không coi yêu cầu là chấp thuận |
| T4 | Chỉ F1 đủ điều kiện; khách chấp thuận phương án chỉ đổi F1, không phát sinh phí trong giả định | F1 dùng S2; F2 vẫn dùng S1 | Phạm vi khách đã chấp thuận và căn cứ F2 không đổi |
| T5 | F1 được bàn giao | Ghi việc F1 truyền S2 | Không sửa bản ghi F2 đã truyền S1 |
| T6 | Khách trả 1 áo và chọn nơi lấy hàng trả C | Yêu cầu trả R1 dùng bản chụp địa chỉ lấy trả riêng | S1, S2 và bằng chứng hai lượt giao đi không bị thay bởi C |

Tại T4, giao diện tóm tắt không được hiển thị một địa chỉ B cho toàn đơn mà che khuất F2. Có thể hiển thị “Đơn có 2 địa chỉ giao theo nhóm”, sau đó cho xem F1 tại B, F2 tại A. Nhân viên hỗ trợ được cấp quyền có thể mở dòng thời gian để biết tại sao có khác biệt.

Nếu thay đổi sang B làm tăng phí hoặc đổi thời gian dự kiến, phải báo những thay đổi đó trước khi áp dụng theo chính sách. Trong tình huống đã cho, việc không phát sinh phí là giả định rõ ràng, không phải suy luận rằng đổi địa chỉ luôn miễn phí.

### 7.3. Liên hệ tới tiền và quyền lợi từng dòng

Đổi địa chỉ không tự thay giá đã chốt của SKU-A, không phân bổ lại ưu đãi 40.000đ của L1 và không làm phát sinh thêm một đơn thanh toán 840.000đ. Nếu chính sách cho thu phụ phí chuyển hướng, đó là điều chỉnh có căn cứ và được khách chấp thuận, cần tách rõ với giá trị hàng gốc.

Tại T6, giả sử chính sách tình huống cho hoàn giá trị hàng của 1 áo, không hoàn thêm phí giao và không thu khoản khác. Giá trị hàng hoàn là **180.000đ**, dựa trên phân bổ tại lúc mua. Không lấy địa chỉ B, địa chỉ C hoặc giá áo hiện tại để tính lại. Việc số liên hệ của R1 khác người mua cũng không tự thay người nhận tiền hoàn.

Nếu hệ thống cho rằng chỉ đổi địa chỉ là phải tính lại toàn bộ quyền khuyến mãi, BA cần yêu cầu một chính sách cụ thể, thời điểm áp dụng và cách khách chấp thuận. Không biến một thao tác sửa thông tin giao thành việc âm thầm thu hồi quyền lợi đã được cam kết.

### 7.4. Chứng minh lịch sử bằng câu trả lời được

Sau các mốc trên, hệ thống phải trả lời được đồng thời:

- Đơn ban đầu được chấp nhận để giao tới A với liên hệ S1.
- Hồ sơ hiện hành đã chuyển sang B tại T1, nhưng sự kiện đó không sửa đơn.
- Yêu cầu T3 ban đầu muốn đổi cả hai nhóm; kết quả được chấp thuận ở T4 chỉ áp dụng F1.
- F2 đã được chuyển giao theo S1, F1 chuyển giao theo S2.
- R1 lấy 1 áo thuộc L1 tại C; C chỉ phục vụ luồng trả theo phạm vi đã chọn.
- Số tiền hàng hoàn 180.000đ căn cứ vào giao dịch và phân bổ ưu đãi, không căn cứ vào địa chỉ hiện hành.

Đây là thước đo hữu ích hơn việc chỉ đếm hệ thống có bao nhiêu trường địa chỉ.

### 7.5. Sản phẩm đầu ra hoàn chỉnh để bàn giao phân tích

Bộ đặc tả cho O-2407 gồm dữ kiện tại 7.1, dòng thời gian tại 7.2, các bản ghi dưới đây và điều kiện kiểm chứng. Mỗi ô “bản chụp” trỏ tới nội dung giao dịch được kiểm soát, không trỏ động tới sổ địa chỉ. Không chép thông tin dạng rõ vào mọi sự kiện.

| Bản chụp | Vai trò và phạm vi | Người liên hệ và số mẫu | Nội dung địa chỉ được chốt | Sự kiện chốt |
|---|---|---|---|---|
| S1 | Giao đi ban đầu của O-2407; F1 và F2 lúc chấp nhận | Người nhận Minh; `0900***111` | Căn 4, số 12 Đường Mẫu, khu A | T0, từ bản nháp khách xác nhận |
| S2 | Chỉ dẫn thay thế cho F1, `L1 × 2` | Người nhận Minh; `0900***222` | Số 5 Đường Ví Dụ, khu B | T4, sau chấp thuận đúng phạm vi |
| R1-S1 | Lấy hàng trả R1, `L1 × 1` đã giao bởi F1 | Người bàn giao Hà; `0900***555` | Số 9 Đường Thực Hành, khu C | T6, xác nhận riêng cho yêu cầu trả |

| Đối tượng / quyết định | Kết quả cuối cần lưu hoặc đối chiếu | Điều không bị thay thế |
|---|---|---|
| O-2407 | Bản gốc S1, hàng 810.000đ, phí giao 30.000đ, tổng 840.000đ | Hồ sơ B không sửa nội dung chấp nhận T0 |
| Yêu cầu đổi CR-2407 | Đề nghị cả F1 và F2 ở T3; phương án được khách chấp thuận chỉ F1 tại T4; phí tăng 0đ | Không ghi “đã đổi cả đơn” |
| F1 | `L1 × 2`, chỉ dẫn S2; bằng chứng bàn giao HF1 tại T5 tham chiếu S2 | Quan hệ lịch sử F1 từng dùng S1 |
| F2 | `L2 × 1`, chỉ dẫn S1; bằng chứng bàn giao HF2 tại T2 tham chiếu S1 | S2 không lan sang F2 |
| R1 | `L1 × 1` từ F1; bản chụp lấy trả R1-S1; hoàn giá trị hàng 180.000đ theo giả định | Không thay S1/S2 hoặc người nhận hoàn theo giao dịch gốc |

CR-2407, HF1 và HF2 là mã minh họa cho chính yêu cầu và hai lần bàn giao đã có trong dòng thời gian, không phải ba nghiệp vụ phát sinh thêm. Khi khách xem đơn sau T6, màn hình tóm tắt có hai nơi giao đi theo F1/F2 và một nơi lấy trả của R1; không rút gọn thành “địa chỉ cuối cùng C”.

Bộ ca chấp nhận gắn trực tiếp với sản phẩm mẫu:

| Mã | Cho trước (Given) | Khi (When) | Thì (Then) |
|---|---|---|---|
| CASE01 | O-2407 đã chấp nhận bằng S1 | Hồ sơ chuyển sang B tại T1 | O-2407, F1, F2 vẫn đối chiếu được S1 |
| CASE02 | F2 đã bàn giao; F1 còn được đổi | CR-2407 đề nghị đổi cả đơn | Chỉ đề xuất phương án F1 sang B; chưa coi chỉ dẫn đã thay |
| CASE03 | Khách chấp thuận riêng F1, không tăng phí | Quyết định T4 được ghi với bản nền còn hợp lệ | F1 dùng S2; F2 giữ S1; không tạo thu thêm hoặc đổi giá hàng |
| CASE04 | F1 dùng S2, F2 dùng S1 | Đối chiếu hai lần bàn giao | HF1 tham chiếu S2, HF2 tham chiếu S1, không suy ra từ hồ sơ hiện hành |
| CASE05 | R1 được duyệt trả 1 áo theo chính sách 7.3 | Chốt nơi lấy C và hoàn giá trị hàng | R1 dùng R1-S1; hoàn 180.000đ theo giao dịch gốc, không chuyển quyền hoàn cho người bàn giao |
| CASE06 | CR-2407 cùng nội dung đã xử lý | Nhận lại đúng khóa yêu cầu | Trả kết quả đã có, không thêm phiên bản có hiệu lực hay khoản phí trùng |

### 7.6. Vì sao chọn thiết kế này?

1. **Giữ S1 độc lập với hồ sơ:** cần trả lời khách đã xác nhận gì ở T0 dù sau đó chuyển nhà hoặc xóa địa chỉ nguồn; chỉ giữ `source_address_id` không đủ chứng cứ.
2. **Gắn S2 với F1 và `L1 × 2`:** ranh giới thực hiện của yêu cầu là nhóm giao, không phải toàn đơn; nhờ vậy kiện F2 không bị chuyển hướng trái khả năng và ý khách.
3. **Giữ HF1/HF2 tách khỏi quyết định CR-2407:** chấp thuận nội bộ chưa chứng minh kho hoặc hãng đã dùng bản mới; đối chiếu bàn giao giúp phát hiện nhãn sai thay vì chỉ nhìn màn hình đẹp.
4. **Tách R1-S1 và giá trị hoàn:** người lấy trả cần địa chỉ C để thực hiện nhiệm vụ, nhưng C không giải thích được nơi giao đi hoặc quyền tài chính. Hoàn 180.000đ từ phân bổ ưu đãi gốc tránh biến việc sửa liên hệ thành định giá lại hàng đã mua.

### 7.7. Nhánh biên của chính kịch bản

Nếu F1 vừa được bàn giao bằng S1 trước lúc xác nhận T4, điều kiện “chưa bàn giao” không còn đúng. Không tạo kết quả CASE03 như thành công trước bàn giao; giữ S1 theo xác nhận hiện có, thông báo thay đổi điều kiện và chuyển sang quy trình đối tác nếu chính sách cho phép. Chỉ sau kết quả hợp lệ mới xác định được chỉ dẫn có hiệu lực tiếp theo.

Với CR-2407 đã hoàn tất, gửi lại cùng khóa nhưng đổi nội dung thành C không phải lần thử lại tương đương: trả xung đột, không dùng C thay S2. Muốn đề nghị C phải lập yêu cầu mới đúng quyền và kiểm tra lại trạng thái; không mặc nhiên cho đổi vì C đã xuất hiện trong luồng trả.

## 8. Các trường hợp biên cần đưa vào phân tích

### 8.1. Khách gửi lại yêu cầu đặt hàng hoặc đổi địa chỉ

Khách có thể bấm lại do mạng chậm. Đối với cùng một khóa nhận diện yêu cầu và cùng nội dung, phản hồi cần tham chiếu kết quả đã xử lý, không tạo thêm đơn hay thêm phiên bản thay đổi tương đương có hiệu lực lần nữa. Với cùng khóa nhưng nội dung khác, không âm thầm coi đó là yêu cầu hợp lệ mới; trả xung đột theo quy tắc của giao diện/tích hợp.

Việc chuẩn hóa địa chỉ cũng phải ổn định trong phạm vi xử lý lại. Nếu mỗi lần gửi lại đều lấy nhãn địa lý hoặc hồ sơ mới nhất, hai lần xử lý cùng yêu cầu có thể cho hai bản chụp khác nhau. Hệ thống cần biết dữ liệu đã được chấp nhận lần đầu, không tái diễn giải ý khách bằng trạng thái nguồn tại lần thử sau.

### 8.2. Hai người sửa cùng lúc

Khách đang đổi số nhận hàng trong khi nhân viên đang đổi nơi giao theo một yêu cầu khác. Cần xác định có cho hợp nhất tự động các trường không xung đột hay không. Nếu không có chính sách rõ, phát hiện bản nền đã đổi và yêu cầu xem lại thay vì ghi đè toàn bộ bằng dữ liệu cũ trên màn hình.

Một phản hồi xung đột nên cho người có quyền thấy thay đổi cần thiết để quyết định, nhưng không gửi toàn bộ dữ liệu người nhận cho kênh chưa xác thực. Nếu hợp nhất tự động được cho phép, vẫn phải giữ tác nhân, phạm vi và lý do của từng phần, không tạo ra một bản chụp không ai từng xác nhận khi quy trình yêu cầu xác nhận tổng thể.

### 8.3. Địa chỉ bị chuẩn hóa hoặc đơn vị địa lý đổi tên

Có thể bổ sung bản hiển thị chuẩn hóa để hỗ trợ tra cứu, nhưng phải phân biệt với nội dung lịch sử. Đổi tên vùng trong danh mục hiện hành không được làm người dùng hiểu rằng một đơn cũ đã được đặt với tên mới. Khi cần hiển thị chú thích hiện hành, có thể dùng nhãn rõ như “Tên tại thời điểm đặt hàng” và “Đối chiếu danh mục hiện nay”, thay vì thay thế một cách không báo trước.

Đối với đơn đang mở, việc đối tác yêu cầu mã vùng mới cần xử lý như một biến đổi dữ liệu vận hành có truy vết: nội dung đầu vào, kết quả chuyển đổi và phạm vi được dùng. Không coi chuyển mã kỹ thuật luôn là thay đổi nơi giao, nhưng cũng không khẳng định hai mã tương đương khi chưa có căn cứ.

### 8.4. Điểm nhận đóng cửa hoặc hàng không được giao tới vùng mới

Nếu điểm nhận không còn hoạt động, mã điểm lịch sử vẫn phải giải thích được nơi khách đã chọn. Việc gợi ý điểm thay thế là một đề nghị mới; không tự đổi sang điểm gần nhất chỉ vì khoảng cách nhỏ. Với hàng có điều kiện giao riêng, kiểm tra địa chỉ mới theo từng dòng/số lượng liên quan, không chỉ kiểm tra rằng khu vực đó có một dịch vụ giao nào đó.

Nếu không thể chuyển giao, các lựa chọn như giữ địa chỉ cũ, đổi phương thức, hủy phần chưa thực hiện hoặc liên hệ hỗ trợ phải theo chính sách đã xác định. Không suy luận từ thất bại kiểm tra vùng giao rằng tiền đã thanh toán tự động được hoàn.

### 8.5. Giao thất bại, giao lại và người nhận thực tế khác người chỉ định

Một lần giao lại có thể dùng cùng địa chỉ hoặc địa chỉ mới được chấp thuận. Cần nhận diện lần giao và phiên bản chỉ dẫn đã dùng. Đừng ghi đè lượt thất bại để lịch sử chỉ còn lượt thành công.

Tên người nhận thực tế trên bằng chứng bàn giao không tự sửa tên người được chỉ định trong đơn gốc. Nếu quy trình cho phép giao cho người nhận thay, lưu bằng chứng cần thiết ở phạm vi thích hợp; đồng thời không thu thập thêm dữ liệu nhạy cảm của người nhận thay chỉ để làm phong phú lịch sử.

### 8.6. Tài khoản bị xóa, sổ địa chỉ bị xóa hoặc thông tin đã sai ngay từ đầu

Xóa một địa chỉ khỏi sổ không có nghĩa xóa mọi tham chiếu của các đơn đang cần thực hiện. Ngược lại, giữ lịch sử đơn không tự cho phép giữ nguyên mọi dữ liệu cá nhân vô thời hạn. Cần áp dụng chính sách dữ liệu theo mục đích, trạng thái đơn và nghĩa vụ có liên quan đã được xác định với bộ phận phụ trách.

Nếu khách báo địa chỉ lịch sử bị nhập sai, không nên sửa mất bằng chứng rằng hệ thống từng nhận giá trị sai. Có thể ghi đính chính hoặc bản dữ liệu sửa cho mục đích được phép, đồng thời giới hạn quyền xem giá trị cũ khi không còn cần. Màn hình phải tránh tiếp tục dùng giá trị đã biết sai để gửi hàng hoặc gửi thông báo.

### 8.7. Đơn sao chép, mua lại và khách quay lại

“Mua lại” nên tạo bản nháp mới với nguồn được giải thích rõ. Có thể đề xuất địa chỉ hiện hành hoặc địa chỉ lần trước theo thiết kế, nhưng cần khách xác nhận cho giao dịch mới. Không tự phục hồi một số điện thoại đã bị gỡ khỏi hồ sơ chỉ vì còn thấy trong lịch sử đơn cũ.

Nếu khách mua quà, việc gợi lại tên và địa chỉ người nhận cũ ở lần mua mới cũng cần cân nhắc mục đích và khả năng hiển thị. Quyền xem đơn cũ không mặc nhiên đồng nghĩa đồng ý dùng lại mọi thông tin cho lần giao tiếp tiếp theo.

## 9. Giới hạn truy cập, hiển thị và thời hạn giữ dữ liệu

### 9.1. Lưu được không có nghĩa ai cũng được xem

Cần tách bốn việc: lưu dữ liệu, dùng để thực hiện đơn, cho người dùng xem và chuyển cho đối tác. Một nhân viên đối soát tiền có thể cần mã đơn và phạm vi hoàn, nhưng không nhất thiết cần số nhà và điện thoại người nhận. Nhân viên giao kiện F1 không mặc nhiên được xem địa chỉ của F2 hoặc toàn bộ lịch sử người mua.

| Đối tượng | Nhu cầu điển hình | Phạm vi nên phân tích |
|---|---|---|
| Người mua có quyền quản lý đơn | Xem nơi giao, đề nghị sửa, theo dõi kết quả | Dữ liệu của đơn được phép truy cập; xác minh bổ sung cho thay đổi rủi ro |
| Người nhận theo dõi kiện | Biết kiện của mình và thông tin bàn giao cần thiết | Không mặc nhiên thấy giá, thanh toán hoặc kiện gửi người khác |
| Hỗ trợ khách hàng | Điều tra yêu cầu, kiểm tra phiên bản | Che mặc định; mở dữ liệu đầy đủ khi có quyền và lý do phù hợp |
| Kho | Chuẩn bị và bàn giao đúng chỉ dẫn | Nhóm giao được phân công, phiên bản có hiệu lực |
| Đối tác vận chuyển | Thực hiện dịch vụ giao được giao nhiệm vụ | Dữ liệu cần cho kiện tương ứng, không kèm lịch sử dư thừa |
| Đội kiểm tra nghiệp vụ | Kiểm tra bất biến và sai lệch | Ưu tiên dữ liệu tổng hợp, giả lập hoặc đã giảm nhận dạng |

Một số điện thoại đã che không phải lúc nào cũng đủ để thực hiện giao hàng, nhưng có thể đủ cho người hỗ trợ xác nhận họ đang nhìn đúng bản. Cần nêu rõ khi nào mở được giá trị đầy đủ và ghi nhận việc truy cập nhạy cảm theo chính sách, không làm mọi màn hình đều chứa dữ liệu dạng rõ.

### 9.2. Phân tách thông báo nghiệp vụ và tiếp thị

Email hoặc số điện thoại dùng cho xác nhận giao hàng được xác định theo vai trò và ngữ cảnh đơn. Khi khách đổi địa chỉ nhận, không tự đổi email đăng nhập hoặc đăng ký nhận quảng cáo. Nếu gửi thông báo xác nhận thay đổi tới kênh cũ và/hoặc kênh mới, cần chốt mục đích, nội dung tối thiểu, quyền của người nhận và cách tránh tiết lộ địa chỉ mới cho người không nên biết.

Ví dụ người mua quà muốn đổi số của người nhận quà. Thông báo cho người mua có thể cần xác nhận thay đổi đã được ghi nhận; không có nghĩa phải gửi toàn bộ lịch sử địa chỉ của người nhận cho tất cả địa chỉ email từng xuất hiện trên đơn.

### 9.3. Lưu giữ theo mục đích, không tự đặt một con số chung

BA cần phối hợp người phụ trách dữ liệu và chính sách áp dụng để xác định thời hạn, căn cứ và ngoại lệ. Bài học không ấn định số tháng/năm vì yêu cầu có thể khác theo thị trường, loại chứng từ, nghĩa vụ và tranh chấp. Cần tách ít nhất:

- Dữ liệu còn cần để giao, giao lại hoặc lấy hàng trả.
- Dữ liệu cần giải quyết bảo hành, tranh chấp hoặc đối chiếu có căn cứ.
- Dữ liệu chứng từ chịu quy trình lưu giữ riêng.
- Ghi chú ngắn hạn, tọa độ hoặc chỉ dẫn ra vào không còn mục đích sau giao.
- Dữ liệu tổng hợp phục vụ phân tích không cần giữ nguyên nhận dạng.

Khi đến hạn xử lý dữ liệu, cần biết các bản sao ở xuất file, tích hợp, công cụ hỗ trợ và bản in nhãn được kiểm soát ra sao. Không thể tuyên bố đã xóa địa chỉ chỉ vì một màn hình ngừng hiển thị nó. Đồng thời, không hứa xóa ngay mọi bản khi đơn còn nghĩa vụ xử lý mà chưa kiểm tra chính sách có liên quan.

Sau khi dữ liệu nhận dạng bị gỡ bỏ theo chính sách, lịch sử có thể còn sự kiện “đổi địa chỉ được chấp thuận cho F1” với các mã tham chiếu không còn hiển thị dữ liệu đầy đủ. Giao diện nên nói “Thông tin đã được xử lý theo chính sách lưu giữ”, không lấy hồ sơ hiện tại điền vào chỗ dữ liệu đã gỡ.

## 10. Đặc tả đầu ra và tiêu chí nghiệm thu

### 10.1. Một quy tắc phải chỉ rõ tác động quan sát được

Đặc tả yếu: “Hệ thống lưu lịch sử địa chỉ khách hàng.”

Đặc tả có thể nghiệm thu: “Khi đơn được chấp nhận, lưu bản chụp người nhận và địa chỉ từ bản nháp khách đã xác nhận. Thay đổi hồ sơ sau đó không làm đổi bản chụp này. Mỗi nhóm giao nhận diện được phiên bản đã được chấp thuận và phiên bản đã truyền cho đối tác; yêu cầu đang chờ không thay thế dữ liệu đã xác nhận.”

Đầu ra phân tích nên gồm danh mục dữ liệu theo vai trò, sự kiện chốt bản chụp, phạm vi từng nhóm giao, ma trận thay đổi theo trạng thái, quyền thao tác và cách hiển thị kết quả. Cần có chính sách tác động tới phí, cam kết giao và quyền lợi nếu địa chỉ mới làm thay đổi điều kiện; không để đội phát triển tự suy ra từ trường địa chỉ.

### 10.2. Bộ tiêu chí nghiệm thu minh họa

Các tiêu chí dưới đây dựa trên chính sách giả định đã mô tả. Khi dùng cho sản phẩm thật, thay các giả định bằng chính sách được chấp thuận trước khi coi là cam kết.

| Mã | Điều kiện và hành động | Kết quả cần quan sát |
|---|---|---|
| AC01 | Khách xác nhận A trong bản nháp, hệ thống chấp nhận đơn | Đơn lưu đúng nội dung và vai trò đã xác nhận; có thời điểm và phiên bản đầu |
| AC02 | Sau AC01, khách đổi địa chỉ mặc định thành B | Đơn cũ và nhóm giao chưa có yêu cầu đổi vẫn giữ A |
| AC03 | Sau AC01, khách xóa địa chỉ nguồn khỏi sổ | Lịch sử đơn còn giải thích được A trong thời gian được phép giữ; không lỗi do thiếu nguồn |
| AC04 | Người mua khác người nhận | Tên/số người nhận được dùng đúng vai trò; không bị thay bằng dữ liệu người mua |
| AC05 | Khách mua không tài khoản xin đổi chỉ bằng mã đơn | Không cho chuyển hướng hoặc lộ dữ liệu nếu chưa thỏa cơ chế xác minh quy định |
| AC06 | Một đơn có F1 và F2, chỉ F1 đủ điều kiện đổi | Hệ thống trình bày rõ phạm vi; không tự áp dụng một phần nếu chưa có căn cứ chấp thuận |
| AC07 | Khách chấp thuận đổi riêng F1 sang S2 | F1 dùng S2; F2 vẫn S1; đơn gốc vẫn có thể đối chiếu S1 |
| AC08 | Sửa số nhận hàng cho F1 | Không tự đổi email đăng nhập, số của người mua hoặc số của F2 |
| AC09 | Địa chỉ mới ngoài vùng giao của một dòng liên quan | Không chấp thuận âm thầm; nêu phần không áp dụng và phương án theo chính sách |
| AC10 | Địa chỉ mới làm phát sinh phụ phí cần xác nhận | Không thu hoặc đổi chỉ dẫn như đã hoàn tất trước khi đạt điều kiện xác nhận |
| AC11 | Nhân viên mở màn hình khi kiện chưa bàn giao; kiện được bàn giao trước lúc lưu | Kiểm tra lại trạng thái; không ghi kết quả như một thay đổi trước bàn giao |
| AC12 | Hai yêu cầu dựa trên cùng phiên bản; yêu cầu thứ nhất đã có hiệu lực | Yêu cầu sau phát hiện xung đột hoặc hợp nhất theo chính sách rõ, không làm mất thay đổi đầu |
| AC13 | Gửi lại cùng khóa yêu cầu và cùng nội dung | Nhận cùng kết quả nghiệp vụ; không thêm tác động phí, đơn hoặc phiên bản có hiệu lực trùng |
| AC14 | Gửi cùng khóa nhưng đổi nội dung | Hệ thống trả xung đột phù hợp; không diễn giải thành cập nhật ngầm |
| AC15 | Yêu cầu đổi được gửi tới hãng nhưng chưa được xác nhận | Hiển thị trạng thái chờ; bản đề nghị và bản hãng đã xác nhận được phân biệt |
| AC16 | Hãng từ chối yêu cầu đổi sau bàn giao | Giữ chỉ dẫn theo xác nhận hợp lệ trước đó và lưu kết quả từ chối; không báo “đã đổi” |
| AC17 | Nhãn đã in bằng S1, được chấp thuận đổi sang S2 trước bàn giao | Quy trình xử lý nhãn cũ được thực hiện; kho biết nhãn có hiệu lực, không chỉ màn hình đổi |
| AC18 | Danh mục địa lý đổi nhãn hoặc ngừng mã cũ | Đơn cũ vẫn đọc được địa chỉ lịch sử; nhãn mới nếu có được phân biệt rõ |
| AC19 | Điểm nhận cũ đóng cửa | Không tự đổi điểm nhận lịch sử; phương án mới là đề nghị có kết quả riêng |
| AC20 | Tạo R1 lấy lại 1 sản phẩm tại C | R1 lưu bản chụp địa chỉ lấy trả; không sửa địa chỉ giao đi hoặc số lượng các nhóm không liên quan |
| AC21 | Hoàn 1 áo trong O-2407 theo giả định mục 7 | Giá trị hàng hoàn 180.000đ; đổi địa chỉ/số nhận không tự đổi người hoặc phương thức nhận hoàn |
| AC22 | Nhân viên chỉ có quyền xem dạng che mở lịch sử | Không nhận dữ liệu đầy đủ qua màn hình, xuất file hoặc API tương ứng ngoài quyền |
| AC23 | Địa chỉ lịch sử đã được gỡ theo chính sách | Không khôi phục bằng địa chỉ hiện hành; còn thông tin trạng thái xử lý dữ liệu phù hợp |
| AC24 | Xem lại đơn có một lượt giao thất bại và một lượt giao lại | Thấy được từng lượt, phiên bản chỉ dẫn tương ứng và kết quả, không chỉ giá trị mới nhất |

Để kiểm thử AC11, AC12 và AC13, cần kiểm tra cả trạng thái cuối lẫn các tác động phụ: bản ghi phí, thông báo, nhãn, yêu cầu đối tác và lịch sử. Một giao diện hiển thị đúng chưa chứng minh hệ thống không tạo hai yêu cầu chuyển hướng hoặc dùng nhãn cũ ở kho.

### 10.3. Ví dụ mô tả ca chấp nhận có xung đột

```gherkin
Tình huống: Không ghi đè khi chỉ dẫn của nhóm giao đã đổi
  Cho trước F1 đang dùng phiên bản S1
  Và nhân viên mở yêu cầu R-A dựa trên S1 để đổi sang địa chỉ B
  Và khách đã được phép thực hiện R-B làm F1 chuyển sang S2
  Khi nhân viên xác nhận R-A vẫn dựa trên S1
  Thì hệ thống không ghi đè S2 bằng dữ liệu cũ một cách im lặng
  Và thông báo rằng thông tin nền đã thay đổi
  Và yêu cầu được xem xét lại theo quyền và chính sách hiện hành
  Và không thu thêm phí hoặc phát nhãn chỉ vì R-A được gửi lại
```

Ca này không áp đặt một kỹ thuật khóa cụ thể. Nó xác định hành vi quan sát được khi có hai quyết định cạnh tranh, đúng phạm vi BA thương mại điện tử.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả đối với đơn hàng | Cách thay thế |
|---|---|---|
| Chỉ lưu `customer_address_id` | Đơn cũ đổi theo hồ sơ hoặc không đọc được sau khi xóa nguồn | Lưu dữ liệu giao dịch cần thiết và nguồn tham chiếu độc lập |
| Sao chép toàn bộ hồ sơ vào đơn | Tăng dữ liệu dư thừa và phạm vi lộ lọt | Chọn trường theo vai trò và mục đích thực hiện |
| Gộp người mua, người nhận và người lập hóa đơn | Liên hệ sai người, lộ giá trị quà, sửa nhầm chứng từ | Tách vai trò và quy tắc dùng dữ liệu |
| Coi đề nghị là thay đổi đã hoàn thành | Khách chờ tại B trong khi hãng vẫn giao A | Tách đề nghị, quyết định và xác nhận thực hiện |
| Lưu một địa chỉ duy nhất cho đơn nhiều kiện | Không giải thích được kiện nào gửi đâu | Gắn phiên bản đúng nhóm giao và số lượng liên quan |
| Sửa dòng đơn mà bỏ qua số lượng đã chia | Đổi cả phần đã giao hoặc phần không thuộc yêu cầu | Dùng phạm vi dòng × số lượng × nhóm giao |
| Ghi đè bản gốc khi sửa lỗi chính tả | Mất khả năng biết dữ liệu từng truyền cho hãng | Đính chính hoặc phiên bản mới có truy vết |
| Đổi số liên hệ đồng nghĩa chuyển quyền quản lý | Người nhận có thể truy cập/đổi đơn ngoài ý muốn | Tách liên hệ tác nghiệp và cơ chế xác thực quyền |
| Đổi địa chỉ làm tính lại mọi giá/ưu đãi | Quyền lợi đã cam kết bị thay đổi không được biết | Chỉ điều chỉnh phần chính sách cho phép, có căn cứ và xác nhận |
| Địa chỉ trả hàng ghi vào địa chỉ giao đi | Sai lịch sử và có thể đổi hướng kiện còn mở | Bản chụp riêng theo luồng lấy trả |
| Cập nhật dữ liệu nhưng không xử lý nhãn cũ | Kho vẫn bàn giao theo chỉ dẫn trước đó | Xác định chuyển giao có kiểm soát và phiên bản nhãn |
| Ghi đầy đủ dữ liệu cá nhân vào mọi log | Phát tán dữ liệu ngoài mục đích và khó xử lý khi hết hạn | Ghi mã tham chiếu, che thông tin và kiểm soát nơi lưu đầy đủ |
| Tuyên bố lịch sử phải bất biến nên không bao giờ xóa | Giữ thông tin vượt mục đích hoặc quy định áp dụng | Tách tính toàn vẹn nghiệp vụ khỏi chính sách dữ liệu nhận dạng |
| Xóa bản chụp rồi hiển thị địa chỉ hiện hành thay thế | Lịch sử sai nhưng trông như dữ liệu chính xác | Hiển thị trạng thái dữ liệu đã xử lý, không tự điền giá trị mới |

Một dấu hiệu cảnh báo là cùng một trường “địa chỉ” được dùng để in nhãn, lập chứng từ, nhận trả, phân tích vùng bán và hiển thị hồ sơ mà không có vai trò hay phiên bản. Cần tách câu hỏi nghiệp vụ trước khi quyết định có thể dùng chung cấu trúc lưu trữ đến đâu.

## Bài thực hành

Các bài dưới đây độc lập với nhau. Không cộng số tiền hoặc ghép diễn tiến giữa các bài. Hãy tự nêu giả định còn thiếu trước khi xem phần tự đối chiếu.

### Bài 1: Tìm dữ liệu lịch sử bị mất

Một hệ thống có các dữ liệu sau:

```text
Đơn O-A: customer_id=C-A, shipping_address_id=ADR-9
Sổ địa chỉ ADR-9 lúc đơn được chấp nhận:
  Người nhận: Người nhận Lan
  Điện thoại mẫu: 0900***333
  Địa chỉ: Số 8 Đường Mẫu, khu A

Sau khi giao xong:
  Khách sửa ADR-9 thành Số 20 Đường Minh Họa, khu B
  Điện thoại mẫu mới: 0900***444
```

Trang chi tiết O-A đang đọc trực tiếp ADR-9. Hệ thống không có bản chụp, nhật ký thay đổi hoặc bằng chứng truyền địa chỉ cho hãng trong dữ kiện bài tập.

Yêu cầu:

1. Nêu ít nhất ba câu hỏi nghiệp vụ không thể trả lời đáng tin cậy bằng thiết kế hiện có.
2. Đề xuất dữ liệu cần chốt cho đơn mới, thời điểm chốt và quan hệ với sổ địa chỉ.
3. Có nên tạo lại lịch sử O-A bằng cách dùng ADR-9 hiện hành rồi đánh dấu “địa chỉ ban đầu” không? Giải thích.
4. Nếu chỉ có nhân viên đối soát tiền đang xem O-A, họ có nhất thiết phải thấy toàn bộ địa chỉ không?

<details>
<summary>Tự đối chiếu bài 1</summary>

Không thể chứng minh đơn đã được khách xác nhận giao ở đâu, số nào từng được dùng để liên hệ hoặc dữ liệu nào đã được hãng nhận. Thiết kế cho đơn mới cần bản chụp tên/người nhận, liên hệ và thành phần địa chỉ cần thiết, vai trò, nguồn, mốc chốt và phiên bản. Sổ địa chỉ chỉ là nguồn khởi tạo; cập nhật sau đó không kéo bản chụp thay đổi.

Không được dùng ADR-9 hiện hành để giả tạo dữ liệu lịch sử. Trong phạm vi dữ kiện đã cho, phải biểu thị thiếu bằng chứng. Nếu công việc khôi phục được cho phép và có nguồn đáng tin cậy khác, cần ghi rõ nguồn cùng mức độ xác minh; bài tập không cung cấp nguồn đó nên không tự suy ra. Nhân viên đối soát tiền chỉ cần dữ liệu phù hợp nhiệm vụ; quyền đọc đơn không mặc nhiên đòi hỏi địa chỉ dạng đầy đủ.

</details>

### Bài 2: Một yêu cầu đổi cả đơn nhưng chỉ một phần còn đổi được

Đơn O-B có giá trị hàng sau giảm giá là 600.000đ, phí giao 20.000đ, tổng đã trả 620.000đ. Nhóm F-A gồm `L-A × 1`, chưa in nhãn. Nhóm F-B gồm `L-B × 2`, đã bàn giao. Hai nhóm đều đang dùng S10 của địa chỉ A. Chính sách giả định chỉ cho đổi F-A trước khi in nhãn; không hỗ trợ đổi F-B sau bàn giao. Đổi F-A sang khu B phát sinh phụ phí 10.000đ và cần khách chấp thuận.

Khách gửi yêu cầu R10 “đổi cả đơn sang B”. Nhân viên mở màn hình dựa trên S10 nhưng chưa xác nhận với khách. Sau đó khách mở một kênh khác và xin chỉ đổi số của F-A; yêu cầu này được chấp thuận thành S11. Hệ thống nhận lại R10 với cùng dữ liệu như lần đầu.

Yêu cầu:

1. Có được đánh dấu R10 hoàn thành ngay bằng cách đổi F-A sang B không?
2. Cần trình bày phương án nào để khách hiểu rõ phạm vi và tiền?
3. Vì sao không được lấy biểu mẫu cũ của R10 ghi đè toàn bộ S11?
4. Gửi lại R10 phải tạo tác động tài chính và lịch sử như thế nào?
5. Những dữ liệu ban đầu nào của O-B vẫn cần giữ nguyên để đối chiếu?

<details>
<summary>Tự đối chiếu bài 2</summary>

Không hoàn thành ngay: khách yêu cầu cả đơn, trong khi chính sách chỉ cho phép F-A; phụ phí 10.000đ chưa được khách chấp thuận. Phương án cần nói F-A với `L-A × 1` có thể sang B, F-B với `L-B × 2` vẫn tại A, cùng phụ phí 10.000đ và cam kết giao mới nếu có. Tổng 620.000đ là giao dịch ban đầu; phụ phí được quản lý như điều chỉnh có căn cứ nếu khách chấp thuận, không đổi giá hàng một cách ngầm định.

R10 dựa trên S10 trong khi F-A đã chuyển S11. Cần phát hiện phiên bản nền thay đổi và xem xét lại; nếu không, số liên hệ mới có thể bị ghi mất. Với cùng nhận diện và nội dung gửi lại, R10 không được tạo thêm lần thu 10.000đ, không tạo nhiều yêu cầu đối tác hoặc nhiều phiên bản có hiệu lực trùng. Cần vẫn nhận diện được bản chụp khi đơn được chấp nhận, dữ liệu đã bàn giao cho F-B, giao dịch 620.000đ và lịch sử riêng của yêu cầu sửa số thành S11.

</details>

### Bài 3: Trả một phần tại nơi khác và giới hạn dữ liệu

Đơn O-C gồm 3 sản phẩm cùng SKU, giá niêm yết 120.000đ/sản phẩm. Giảm giá đã được phân bổ đều tổng cộng 30.000đ cho dòng này. Phí giao 15.000đ. Hàng đã giao tới địa chỉ A bằng số điện thoại Số-1. Sau đó khách sửa hồ sơ thành địa chỉ B với Số-2 và yêu cầu trả 1 sản phẩm; địa chỉ lấy hàng trả là C với người bàn giao khác người mua, dùng Số-3.

Giả định: yêu cầu trả hợp lệ; hoàn giá trị hàng sau giảm giá của sản phẩm trả, không hoàn phí giao, không có khoản thu khác. Người nhận tiền hoàn vẫn được xác định theo giao dịch gốc. Một đối tác lấy hàng trả chỉ được cung cấp dữ liệu cần cho nhiệm vụ lấy 1 sản phẩm. Chính sách của sản phẩm quy định chỉ dẫn ra vào ngắn hạn được gỡ khi không còn mục đích; bài tập không ấn định thời hạn lưu các loại dữ liệu khác.

Yêu cầu:

1. Tính tổng đã trả và giá trị hàng được hoàn.
2. Phân loại A/Số-1, B/Số-2 và C/Số-3 theo đúng vai trò dữ liệu.
3. Đối tác lấy trả có cần toàn bộ lịch sử địa chỉ và giá trị thanh toán của khách không?
4. Thay C hoặc Số-3 có làm thay người nhận tiền hoàn không?
5. Khi chỉ dẫn ra vào của lần lấy trả được gỡ theo chính sách, màn hình có được tự lấy chỉ dẫn hiện hành trong hồ sơ điền vào không?

<details>
<summary>Tự đối chiếu bài 3</summary>

Giá trị hàng sau giảm là `3 × 120.000 − 30.000 = 330.000đ`; tổng đã trả là `330.000 + 15.000 = 345.000đ`. Giảm mỗi sản phẩm là 10.000đ nên hoàn giá trị hàng 1 sản phẩm là **110.000đ** theo giả định. Không dùng giá hiện tại hoặc địa chỉ mới để phân bổ lại.

A/Số-1 là thông tin lịch sử của lần giao đi; B/Số-2 là thông tin hồ sơ hiện hành; C/Số-3 là bản chụp chỉ dẫn lấy hàng trả cho yêu cầu tương ứng. Đối tác chỉ cần thông tin thực hiện nhiệm vụ và đối chiếu hàng theo phạm vi được cấp, không cần toàn bộ lịch sử địa chỉ hay thanh toán. Đổi nơi lấy hoặc người bàn giao không tự thay quyền nhận hoàn. Khi chỉ dẫn ra vào bị gỡ, hệ thống biểu thị phù hợp trạng thái dữ liệu, không tự lấp bằng chỉ dẫn hồ sơ có thể liên quan nơi khác.

</details>

### Bài 4: Tổng hợp hồ sơ lịch sử cho đơn tách số lượng và nhãn đã in

Đơn O-D có `L-D1 × 4`, đơn giá 150.000đ, giảm giá dòng 60.000đ chia đều; `L-D2 × 1`, đơn giá 300.000đ, giảm giá dòng 30.000đ. Phí giao ban đầu 30.000đ. Đơn đã thanh toán đủ, không có thuế hay khoản khác. Bản chụp ban đầu S20 là địa chỉ A, người nhận An, số mẫu `0900***666`.

G1 gồm `L-D1 × 1` đã bàn giao bằng S20. G2 gồm `L-D1 × 3` và `L-D2 × 1`, nhãn N20 đã in bằng S20 nhưng chưa bàn giao. Khách đề nghị Q20 đổi cả đơn sang địa chỉ B, số mẫu `0900***777`. Chính sách giả định chỉ cho đổi G2, yêu cầu kho xác nhận dừng nhãn cũ và phụ phí 12.000đ được khách chấp thuận. Khách đã chấp thuận đúng phương án chỉ G2; phụ phí đã được thu thành công đúng một lần; kho xác nhận dừng N20, tạo N21 bằng S21; G2 sau đó được bàn giao bằng S21. Khách sửa hồ sơ thành C nhưng không gửi yêu cầu đổi nào khác.

Hệ thống nhận lại Q20 cùng khóa/cùng nội dung sau khi hoàn tất; đồng thời nhận Q21 để sửa tên người nhận của G2, lập từ biểu mẫu cũ dựa trên S20. Tình huống không cho hợp nhất tự động. Sau khi giao xong, khách trả 2 sản phẩm L-D1 thuộc G2, lấy tại D bằng liên hệ Số-4. Chính sách cho hoàn giá trị hàng sau giảm giá gốc của 2 sản phẩm, không hoàn phí giao hay phụ phí chuyển hướng. Đối tác lấy trả không có quyền xem thanh toán.

Yêu cầu:

1. Lập bảng bản chụp/phạm vi cuối cùng cho đơn gốc, G1, G2, yêu cầu trả; nêu vai trò của hồ sơ C.
2. Mô tả chuỗi quyết định và nhãn cần giữ để chứng minh G2 thực hiện theo S21.
3. Nêu kết quả xử lý Q20 gửi lại và Q21 dựa trên S20, bao gồm tác động phí.
4. Tính tiền thanh toán ban đầu, tổng sau phụ phí, tiền hoàn và số tiền còn lại sau hoàn.
5. Viết 5 ca Given–When–Then kiểm chứng lịch sử, nhãn, gửi lại, xung đột và lấy trả.
6. Xác định dữ liệu tối thiểu chuyển cho đối tác lấy trả và thông tin không được mặc nhiên kèm theo.

<details>
<summary>Tự đối chiếu bài 4</summary>

**1. Bảng phạm vi:**

| Đối tượng | Phạm vi số lượng | Bản chụp / nơi dùng | Ý nghĩa |
|---|---|---|---|
| Đơn gốc O-D | L-D1 × 4; L-D2 × 1 | S20/A, An, số mẫu `0900***666` | Nội dung đã chấp nhận, không thay theo hồ sơ |
| G1 | L-D1 × 1 | S20/A | Lịch sử bàn giao phần không được chuyển hướng |
| G2 | L-D1 × 3; L-D2 × 1 | S21/B, An, số mẫu `0900***777` | Chỉ dẫn và bằng chứng bàn giao bằng N21 |
| Yêu cầu trả | L-D1 × 2 từ G2 | RT-D1/D, Số-4 | Bản chụp lấy trả riêng, không thay địa chỉ giao đi |
| Hồ sơ hiện hành | Không tự gắn vào phạm vi đơn cũ | C | Nguồn gợi ý cho giao dịch sau, cần xác nhận mới |

RT-D1 là mã bản chụp đề xuất cho yêu cầu trả trong đáp án. S21 vẫn giữ người nhận An vì Q20 không đổi tên.

**2. Chuỗi bằng chứng:** Q20 đề nghị cả đơn → trình phương án chỉ G2 kèm 12.000đ → khách chấp thuận → kiểm tra lại trạng thái/phiên bản → kho xác nhận N20 ngừng dùng → S21 và nhãn N21 được dùng cho G2 → bàn giao lưu tham chiếu S21/N21. Giữ S20/N20 cùng kết quả ngừng dùng và các mốc/tác nhân; không xóa N20 rồi chỉ tuyên bố đã có N21. G1 không bị tác động.

**3. Gửi lại và xung đột:** Q20 tương đương trả kết quả đã xử lý, không thu thêm 12.000đ, không thêm nhãn hoặc phiên bản có hiệu lực trùng. Q21 dựa trên S20 trong khi G2 đã S21 nên trả xung đột, không ghi đè tên/số/địa chỉ từ biểu mẫu cũ. Không thu phí vì yêu cầu xung đột chưa được chấp thuận; nếu khách muốn tiếp tục phải tạo/xem xét yêu cầu trên bản nền và trạng thái thực hiện mới.

**4. Tiền:** L-D1 sau giảm là `4 × 150.000 − 60.000 = 540.000đ`, mỗi sản phẩm 135.000đ; L-D2 là `300.000 − 30.000 = 270.000đ`. Ban đầu trả `540.000 + 270.000 + 30.000 = 840.000đ`. Sau phụ phí đã được thu một lần là `852.000đ`. Hoàn `2 × 135.000 = 270.000đ`; còn lại `852.000 − 270.000 = 582.000đ`. Không lấy C/D hay số liên hệ mới để phân bổ lại giảm giá hoặc đổi người nhận hoàn.

**5. Năm ca chấp nhận mẫu:**

| Ca | Given | When | Then |
|---|---|---|---|
| D01 | G1 đã dùng S20, G2 đã dùng S21 | Hồ sơ đổi thành C | Đơn gốc/G1 còn S20, G2 còn S21, không chuyển cả đơn sang C |
| D02 | N20 đã ngừng dùng; N21 gắn S21 | Bàn giao G2 | Bằng chứng ghi S21/N21; không dùng N20 cho lần bàn giao mới |
| D03 | Q20 hoàn tất và 12.000đ đã thu | Gửi lại cùng khóa và nội dung | Trả cùng kết quả, không thêm thu phí, phiên bản hoặc nhãn trùng |
| D04 | Q21 dựa trên S20; G2 đang S21 và đã bàn giao | Xác nhận Q21 | Không ghi đè S21; trả xung đột và kiểm tra lại quy trình hiện hành trước mọi yêu cầu mới |
| D05 | Trả 2 sản phẩm L-D1 của G2 hợp lệ | Chốt D/Số-4 | Tạo RT-D1 riêng, không sửa S20/S21; giá trị hàng hoàn 270.000đ theo giao dịch gốc |

**6. Phạm vi chia sẻ:** mã yêu cầu lấy trả, phạm vi `L-D1 × 2`, mô tả nhận diện hàng cần thiết, D và liên hệ Số-4 theo quyền thực hiện. Không tự gửi A/B/C, toàn bộ lịch sử, số tiền đã trả, phương thức hoàn hoặc dữ liệu của L-D2; chúng không phục vụ nhiệm vụ được giao.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lưu mã địa chỉ nguồn vẫn hữu ích nhưng không đủ để chứng minh nơi khách đã yêu cầu giao?
2. “Được chấp thuận” khác “đã truyền” và “đối tác xác nhận” như thế nào khi hiển thị kết quả đổi địa chỉ?
3. Một dòng có 3 sản phẩm nằm ở hai nhóm giao: vì sao không thể chỉ ghi “đổi địa chỉ cho dòng L1”?
4. Số điện thoại đúng định dạng có đủ để trao quyền chuyển hướng kiện hoặc xem toàn bộ đơn không?
5. Nếu bản chụp lịch sử đã bị gỡ theo chính sách, vì sao không dùng địa chỉ hiện hành để làm màn hình đầy đủ hơn?
6. Vì sao địa chỉ lấy trả và người bàn giao hàng không quyết định người nhận tiền hoàn hoặc giá trị hoàn?

<details>
<summary>Đáp án gợi ý 6 câu tự kiểm tra</summary>

1. Mã nguồn giúp xác định dữ liệu được khởi tạo từ đâu, nhưng nội dung nguồn có thể đổi hoặc bị xóa. Cần bản chụp giao dịch hoặc cơ chế lịch sử tương đương còn khôi phục được nội dung đã xác nhận trong thời gian được phép giữ.
2. Chấp thuận là quyết định nghiệp vụ; đã truyền là bằng chứng gửi một phiên bản; xác nhận của đối tác mới cho biết kết quả họ đã tiếp nhận theo quy trình. Gộp ba trạng thái có thể khiến khách chờ tại nơi mới khi bên thực hiện vẫn dùng nơi cũ.
3. Cùng một dòng có thể có 2 sản phẩm ở F1 và 1 ở F2 với trạng thái khác nhau. Phải ghi nhóm và số lượng để không chuyển hướng phần đã bàn giao hoặc không thuộc sự đồng ý của khách.
4. Không. Đúng định dạng chỉ hỗ trợ liên hệ; không chứng minh người yêu cầu có quyền với đơn. Quyền quản lý, xác minh người thao tác và phạm vi dữ liệu xem được cần kiểm tra riêng.
5. Địa chỉ hiện hành không phải bằng chứng về giao dịch cũ. Điền thay tạo lịch sử sai; nên hiển thị trạng thái dữ liệu đã được xử lý và chỉ giữ thông tin truy vết còn được phép.
6. Đó là dữ liệu thực hiện luồng lấy hàng, có thể thuộc người nhận quà hoặc người bàn giao thay. Quyền hoàn dựa trên giao dịch/chính sách; giá trị hoàn dựa trên dòng, số lượng và phân bổ giảm giá gốc, không dựa trên nơi lấy hàng.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ sự kiện chấp nhận đơn và đúng bản nháp khách xác nhận để chốt bản chụp đầu tiên.
- [ ] Tách người mua, người nhận, liên hệ giao, chủ thể lập hóa đơn và người bàn giao hàng trả theo vai trò cần dùng.
- [ ] Chứng minh sửa/xóa địa chỉ nguồn không làm đơn cũ tự đổi hoặc mất nghĩa khi lịch sử còn được phép giữ.
- [ ] Mỗi thay đổi chỉ rõ nhóm giao, dòng và số lượng; tổng phạm vi không vượt số lượng có thể thực hiện.
- [ ] Phân biệt bản gốc, bản đề nghị, quyết định chấp thuận và phiên bản đối tác đã nhận trên màn hình và dữ liệu.
- [ ] Kiểm tra lại trạng thái và bản nền tại lúc chấp thuận; có kết quả rõ cho sửa đồng thời hoặc kiện vừa bàn giao.
- [ ] Xử lý cùng khóa/cùng nội dung không phát sinh thêm phí, phiên bản, nhãn hoặc yêu cầu đối tác trùng.
- [ ] Chứng minh nhãn cũ ngừng dùng và lần bàn giao trỏ đúng phiên bản sau khi thay đổi được áp dụng.
- [ ] Nêu và lưu sự chấp thuận đúng phạm vi đối với đổi một phần, phụ phí và cam kết giao thay đổi nếu có.
- [ ] Tách bản chụp lấy trả; nghiệm thu hoàn một phần theo phân bổ gốc, không chuyển quyền hoàn theo số liên hệ.
- [ ] Thử quyền xem dạng che/đầy đủ và dữ liệu xuất cho từng đối tác; không phát tán lịch sử ngoài nhiệm vụ.
- [ ] Định nghĩa xử lý khi hết mục đích lưu; dữ liệu đã gỡ không bị tự lấp bằng hồ sơ hiện hành.

## Ghi nhớ: giữ đúng ý nghĩa, không chỉ giữ một chuỗi địa chỉ

Dữ liệu địa chỉ và liên hệ của đơn phải giúp phân biệt **khách từng yêu cầu gì**, **điều gì đã được chấp thuận** và **mỗi phần hàng đã được thực hiện theo chỉ dẫn nào**. Sổ địa chỉ hỗ trợ giao dịch mới; bản chụp giao dịch bảo toàn ý nghĩa của giao dịch đã chấp nhận; phiên bản chỉ dẫn và bằng chứng chuyển giao giải thích quá trình thực hiện.

Thiết kế tốt không có nghĩa giữ mọi thông tin mãi mãi. Nó giữ đủ theo đúng mục đích, đúng vai trò và đúng thời gian, kiểm soát người xem và người được thay đổi, đồng thời không thay lịch sử đã thiếu bằng dữ liệu hiện tại có vẻ hợp lý. Khi địa chỉ đổi, BA phải chỉ rõ phạm vi dòng/số lượng/nhóm giao, trạng thái được phép, phí hoặc cam kết bị ảnh hưởng và bằng chứng xác nhận cần có.

Câu hỏi chốt của bài là: **Nếu hồ sơ khách đã thay đổi ba lần, đơn đã chia hai kiện và khách chỉ trả một sản phẩm, ta còn giải thích được ai được liên hệ, hàng đã đi đâu, thay đổi nào có hiệu lực và quyền lợi nào vẫn giữ nguyên hay không?** Nếu có thể trả lời có căn cứ mà không cần thu thập hoặc lộ thêm dữ liệu dư thừa, mô hình lịch sử đang phục vụ đúng nghiệp vụ.

## Tài liệu tham khảo

Các nguồn sau dùng để đối chiếu mô hình và hành vi của một nền tảng thực tế, không phải khẳng định mọi cửa hàng phải áp dụng cùng chính sách. Mô hình phiên bản S1/S2, phí, quyền đổi và số tiền trong bài là thiết kế/giả định học tập; cần đặc tả riêng khi triển khai.

1. [Shopify Help Center — Editing customer details on an order](https://help.shopify.com/en/manual/fulfillment/managing-orders/editing-orders/customer-details): Tra cứu việc sửa địa chỉ/liên hệ trên đơn, lựa chọn cập nhật liên hệ riêng đơn hay cả hồ sơ và khác biệt với địa chỉ lập hóa đơn. Tài liệu cũng cho thấy đổi nơi giao có thể tác động khoản tiền như thuế; vì vậy không suy ra mọi điều chỉnh đều miễn phí.
2. [Shopify GraphQL Admin API — Order](https://shopify.dev/docs/api/admin-graphql/latest/objects/Order): Đối chiếu vai trò `shippingAddress`, `billingAddress`, liên hệ, dòng hàng và thực hiện đơn. Đây là danh mục API của nền tảng, không phải cam kết rằng nền tảng tự lưu mọi phiên bản lịch sử theo mô hình bài học.
3. [Shopify Help Center — Validating addresses in your Shopify admin](https://help.shopify.com/en/manual/fulfillment/managing-orders/validating-order-address): Tra cứu phân biệt cảnh báo/lỗi địa chỉ và cách xem địa chỉ nhập so với gợi ý chuẩn hóa; dùng khi thiết kế bước xác nhận thay vì tự sửa ý khách.
4. [Shopify Developers — Work with protected customer data](https://shopify.dev/docs/apps/launch/protected-customer-data): Tra cứu tối thiểu hóa dữ liệu và kiểm soát truy cập các trường tên, địa chỉ, email, điện thoại trong ứng dụng tích hợp. Đây là yêu cầu nền tảng cho phạm vi ứng dụng được mô tả, không thay thế việc xác định chính sách lưu giữ phù hợp sản phẩm.
