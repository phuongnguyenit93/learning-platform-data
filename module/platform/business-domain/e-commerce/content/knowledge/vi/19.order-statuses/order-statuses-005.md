# Phân biệt trạng thái kết thúc với trạng thái còn có thể tiếp tục xử lý

> **Trọng tâm bài học:** Xác định kết thúc theo đúng đối tượng, phần số lượng và phiên xử lý để không chặn nhầm công việc còn nghĩa vụ. **Nguyên tắc cốt lõi:** Kết quả cuối của một lần thử hay cam kết không xóa lịch sử, quyền hậu mãi hoặc số tiền còn phải trả; mọi thao tác tiếp theo phải có phạm vi và căn cứ riêng.

## Mục tiêu học tập

- Phân biệt kết thúc nghiệp vụ, khóa sửa, lưu trữ và hết quyền mở yêu cầu mới bằng bằng chứng của từng trường hợp.
- Thiết kế hợp đồng kết thúc nêu rõ đối tượng, điều kiện vào, thao tác bị chặn và công việc còn được phép.
- Đối chiếu số lượng, thu, hoàn và nghĩa vụ còn lại trước khi kết luận một hồ sơ đã xử lý xong.
- Xử lý đúng yêu cầu gửi lại, tiền đến muộn và lần thử hoàn thất bại mà không hồi sinh cam kết hoặc tạo tác động trùng.
- Viết tiêu chí nghiệm thu cho các ranh giới giữa giao xong, hậu mãi còn mở và nghĩa vụ hoàn đã được giải quyết.

Một đơn đã giao đủ có thể vẫn cần hoàn tiền. Một yêu cầu hủy đã bị từ chối có thể đã kết thúc, trong khi đơn hàng vẫn phải giao. Một lần hoàn tiền thất bại có thể không được chạy tiếp chính lần đó, nhưng nghĩa vụ trả tiền cho khách vẫn còn. Nếu gom cả ba tình huống vào câu hỏi “đơn đã đóng chưa?”, đội phân tích rất dễ cho phép thao tác sai hoặc chặn công việc cần làm.

Trong bài này, **trạng thái kết thúc** luôn được xét đối với một đối tượng, một quy trình và một phiên bản quyết định cụ thể. Nó không có nghĩa mọi sự việc liên quan đến đơn hàng đều dừng vĩnh viễn. Nhiệm vụ phân tích là xác định việc gì đã hết đường xử lý trong luồng hiện tại, việc gì còn nghĩa vụ phải làm và việc phát sinh sau đó phải được ghi nhận ở đâu.

Các mã trạng thái, thời hạn và chính sách dưới đây là giả định dùng để thiết kế nghiệp vụ, không phải quy định chung của mọi nền tảng thương mại điện tử.

## 1. Bắt đầu từ đối tượng được kết thúc, không bắt đầu từ nhãn “đã xong”

### 1.1. Bốn câu hỏi trước khi gọi một trạng thái là kết thúc

Khi một bên liên quan đề xuất nhãn `COMPLETED`, `CANCELLED` hoặc `CLOSED`, cần chốt ít nhất bốn câu hỏi:

1. **Đối tượng nào?** Toàn bộ cam kết bán, một dòng hàng, một kiện, một lần thử thu, một khoản hoàn hay một hồ sơ trả?
2. **Luồng nào?** Hủy trước giao, thực hiện giao hàng, thu tiền, hoàn tiền hay xử lý chất lượng hàng trả?
3. **Kết thúc điều gì?** Không còn lượng phải giao, đã có quyết định cuối cho yêu cầu, hay khoản tiền đã có kết quả cuối?
4. **Sau đó có thể phát sinh gì?** Một lần thử khác, một hồ sơ hậu mãi mới, một bằng chứng đính chính hay một yêu cầu không còn được tiếp nhận theo chính sách?

Ví dụ, câu “đơn đã hoàn tất nên không được sửa” chưa đủ để đặc tả. Có thể cần chặn thay số lượng đã đặt, nhưng vẫn cho phép mở yêu cầu trả trong thời hạn, xem hóa đơn, bổ sung bằng chứng hoặc xử lý khoản hoàn đã được duyệt trước đó.

### 1.2. Một đơn là nơi hội tụ nhiều vòng đời

| Đối tượng / trục | Câu hỏi chính | Một kết quả có thể kết thúc | Công việc liên quan vẫn có thể tiếp tục |
| :--- | :--- | :--- | :--- |
| Cam kết thương mại | Cửa hàng còn phải bán/giao phần nào theo cam kết hiện tại? | Hủy toàn bộ hợp lệ hoặc hoàn tất phần không hủy | Đối soát tiền, trả hàng, khiếu nại |
| Thực hiện theo dòng/kiện | Phần hàng cụ thể đã được xử lý đến đâu? | Một lần giao đã thành công hoặc một công việc đã hủy cuối cùng | Kiện khác, hàng quay đầu, trả sau nhận |
| Lần thử thanh toán | Lần thử này đã có kết quả cuối chưa? | Thất bại cuối cùng, hủy cuối cùng hoặc thu thành công | Lần thử khác, đối soát, hoàn tiền |
| Nghĩa vụ hoàn | Số tiền được duyệt còn bao nhiêu chưa trả xong? | Toàn bộ số phải hoàn đã được thanh toán hoặc có quyết định xử lý hợp lệ khác | Hồ sơ trả khác độc lập nếu còn quyền |
| Lần thử hoàn | Lệnh/giao dịch hoàn này đã có kết quả cuối chưa? | Thành công hoặc thất bại cuối cùng đã xác minh | Lần thử thay thế cho nghĩa vụ chưa hoàn |
| Hồ sơ trả | Hàng và quyền lợi trong hồ sơ này đã giải quyết đủ chưa? | Từ chối cuối cùng hoặc xử lý xong tất cả nghĩa vụ thuộc hồ sơ | Hồ sơ khác, đối soát chứng từ, hỗ trợ khách |

**Kết thúc ở đối tượng con không tự kết thúc toàn đơn; toàn đơn hoàn tất cũng không xóa quyền của các luồng có thể phát sinh sau đó.**

## 2. Định nghĩa làm việc: kết thúc, còn xử lý và đang chờ

### 2.1. Trạng thái kết thúc của một phiên quy trình

Có thể định nghĩa:

> Một trạng thái là kết thúc của phiên quy trình khi không còn chuyển tiếp nghiệp vụ bình thường nào để phiên đó tiếp tục thực hiện mục tiêu ban đầu; kết quả của phiên được giữ làm lịch sử và các thao tác phát sinh phải tuân theo luồng riêng đã định nghĩa.

“Phiên” ở đây giúp tránh lẫn giữa cùng một nhu cầu và cùng một lần xử lý. Khách có một nghĩa vụ được hoàn 200.000 đồng, nhưng nghĩa vụ đó có thể có nhiều lần thử thực hiện. Lần thử thứ nhất thất bại cuối cùng không được đổi thành “chưa từng xảy ra”; lần thử thay thế phải nối về cùng nghĩa vụ.

Một trạng thái kết thúc cần đi cùng **lý do kết thúc**, **phạm vi**, **bằng chứng**, **thời điểm hiệu lực** và **thao tác còn được phép**. Chỉ một cờ `is_closed = true` không cho biết đủ các thông tin này.

### 2.2. Trạng thái còn có thể tiếp tục xử lý

Đây là trạng thái vẫn có một hoặc nhiều chuyển tiếp nghiệp vụ bình thường trong chính phiên hiện tại, khi điều kiện được đáp ứng. Ví dụ:

- Đơn chờ xác nhận còn có thể được chấp nhận hoặc từ chối.
- Yêu cầu hủy đang xét còn có thể được chấp thuận hoặc từ chối.
- Khoản hoàn đã gửi nhưng chưa rõ kết quả còn phải chờ hoặc đối soát.
- Hồ sơ trả đã nhận hàng nhưng chưa kiểm tra còn cần quyết định chất lượng và quyền hoàn.

“Còn có thể xử lý” **không đồng nghĩa mọi thao tác đều được phép**. Khoản hoàn đang chờ kết quả cần tiếp tục theo dõi, nhưng không vì vậy mà cho phép nhân viên tạo thêm một khoản hoàn độc lập dùng lại cùng quyền tiền.

### 2.3. Tạm dừng hoặc chờ không phải kết thúc

| Tình trạng | Có phải kết thúc không? | Lý do và thao tác đúng |
| :--- | :--- | :--- |
| Chờ khách bổ sung ảnh hàng lỗi | Chưa | Hồ sơ còn quyết định đang chờ; theo dõi thời hạn và nhánh hết hạn theo chính sách |
| Hết thời gian chờ trên màn hình gửi lệnh hoàn | Chưa xác định | Màn hình không nhận được kết quả không chứng minh giao dịch đã thất bại |
| Nhân viên chuyển hồ sơ sang người khác | Không | Chuyển trách nhiệm xử lý, không thay kết quả nghiệp vụ |
| Một lần thử thu có thất bại cuối cùng | Có, đối với lần thử đó | Đơn có thể vẫn chờ phương thức/lần thử thanh toán khác |
| Nhà bán chấp thuận hủy phần chưa giao | Có thể kết thúc phần cam kết bị hủy | Còn cần giải phóng giữ hàng và giải quyết tiền đã thu thuộc phần hủy |
| Hồ sơ bị ẩn khỏi danh sách đang làm | Không đủ căn cứ | Trạng thái hiển thị hoặc lưu trữ không chứng minh nghĩa vụ đã xong |

Không nên dùng `CLOSED` để “dọn hàng chờ” khi chưa định nghĩa hậu quả nghiệp vụ. Nếu chính sách có hết hạn do khách không phản hồi, phải chỉ rõ hạn nào, bằng chứng đã nhắc, quyền gia hạn, người quyết định và các nghĩa vụ nào không được xóa theo việc hết hạn.

## 3. Phân biệt bốn ý nghĩa thường bị gộp vào “đóng đơn”

### 3.1. Kết thúc luồng nghiệp vụ

Một lần giao có kết quả cuối hoặc một yêu cầu hủy có quyết định cuối. Đây là kết luận về công việc cụ thể, không phải thao tác làm sạch dữ liệu.

### 3.2. Khóa sửa dữ liệu đã chốt

Sau khi đơn được chấp nhận, giá và phân bổ ưu đãi cần được giữ làm căn cứ. Không cho sửa đè các giá trị này không có nghĩa không cho điều chỉnh hợp lệ. Có thể cần một phiên bản mới hoặc một chứng từ điều chỉnh, với mối liên hệ rõ tới bản gốc.

Ví dụ, đã hoàn tất giao không cho đổi giá gốc 300.000 đồng thành 250.000 đồng để hợp thức hóa hỗ trợ khách. Nếu quyết định hỗ trợ thêm 50.000 đồng là hợp lệ, ghi quyết định và khoản hoàn/điều chỉnh riêng; lịch sử bán ban đầu vẫn giải thích được.

### 3.3. Lưu trữ hoặc ẩn khỏi màn hình tác nghiệp

Một đơn có thể được đưa khỏi hàng chờ chính vì không còn việc giao hàng. Tuy nhiên, màn hình tài chính vẫn có thể cần hiển thị khoản COD chưa đối soát. Bộ lọc không phải nguồn sự thật nghiệp vụ.

Nên tách câu hỏi “đơn có nằm trong danh sách cần đóng gói không?” khỏi “có còn nghĩa vụ nào không?”. Hàng chờ theo vai trò phải được tính từ nghĩa vụ và trạng thái đúng phạm vi.

### 3.4. Hết quyền khởi tạo một loại yêu cầu mới

Thời hạn yêu cầu trả có thể đã hết theo chính sách áp dụng. Đây là kết luận về quyền mở một yêu cầu mới, không phải bằng chứng mọi yêu cầu đã mở trước hạn đều hoàn tất.

Giả sử chính sách ca cho phép gửi yêu cầu trong 7 ngày sau giao thành công. Khách gửi hợp lệ ở ngày thứ 6 và hồ sơ vẫn đang kiểm tra ở ngày thứ 9. Việc đã qua 7 ngày không tự đóng hồ sơ đó hoặc xóa nghĩa vụ đã hình thành. Cần tách **hạn tiếp nhận yêu cầu** khỏi **hạn xử lý hồ sơ đã tiếp nhận**.

## 4. Mô hình hóa kết thúc theo từng trục và từng phần số lượng

### 4.1. Dữ liệu số lượng giúp kiểm chứng lời tuyên bố “đã xong”

Đối với một dòng, cần phân biệt ít nhất:

- `Q_đặt`: lượng được chấp nhận trong phiên bản cam kết đang xét.
- `Q_hủy`: lượng hủy hợp lệ trước khi thực hiện theo quy tắc của ca.
- `Q_phải_giao = Q_đặt − Q_hủy`.
- `Q_đã_giao`: lượng đã xác nhận giao thành công theo chứng từ nguồn.
- `Q_còn_phải_giao`: lượng còn phải thực hiện sau khi xét các nhánh xử lý hợp lệ.
- `Q_nhận_trả`: lượng đã nhận lại qua luồng trả, không phải lượng bị xóa khỏi lịch sử giao.

Trong luồng đơn giản chỉ có giao thành công và hủy phần chưa giao:

```text
Q_đặt = Q_hủy + Q_phải_giao
Q_còn_phải_giao = Q_phải_giao − Q_đã_giao
Q_còn_phải_giao ≥ 0
Q_nhận_trả ≤ Q_đã_giao
Q_yêu_cầu_trả_mới ≤ Q_đủ_quyền_trả − Q_quyền_đã_dùng − Q_quyền_đang_dành_ở_hồ_sơ_khác
```

Nếu có mất hàng, giao thất bại, chuyển hoàn hoặc tái giao, phải mở rộng mô hình số lượng theo quyết định thực tế, không ép mọi lượng vào “đã giao” hay “đã hủy”. Một nhãn kết thúc chỉ hợp lệ khi các phần số lượng đã có nơi quy thuộc và không còn công việc thuộc mục tiêu ban đầu bị bỏ quên.

### 4.2. Không làm lùi lịch sử giao khi có hàng trả

Đã giao 3 áo, sau đó nhận trả 1 áo, không sửa `Q_đã_giao` từ 3 xuống 2. Ba chỉ tiêu có ý nghĩa khác nhau:

```text
Đã giao lũy kế: 3
Đã nhận trả: 1
Khách đang giữ theo hồ sơ: 2
```

Luồng giao ban đầu vẫn có thể đã kết thúc. Luồng trả/hoàn tiếp tục và giữ quan hệ với đúng áo, dòng, kiện và phân bổ giá gốc. Nếu ghi đè lịch sử giao, hệ thống có thể tưởng thiếu 1 áo phải giao thêm, trong khi nghĩa vụ thật là xử lý hàng trả và tiền.

### 4.3. Trạng thái tài chính không suy từ trạng thái thương mại

Một mô hình làm việc có thể theo dõi:

```text
Thu thành công = tổng các giao dịch thu thật đã xác minh, không đếm lặp
Hoàn thành công = tổng các giao dịch hoàn thật đã xác minh, không đếm lặp
Thu ròng = Thu thành công − Hoàn thành công
Nghĩa vụ hoàn còn lại = Số phải hoàn được duyệt − Số đã hoàn thành công
```

Số hoàn đang chờ cần được dành trong hạn mức xử lý, nhưng chưa trừ như tiền đã hoàn thành công. Hạn mức thao tác mới cần kiểm tra cả quyền hoàn theo dòng và khả năng hoàn từ nguồn thu, theo chính sách và phương thức thực tế.

Một đơn bị hủy có thể còn nghĩa vụ hoàn. Một đơn giao đủ bằng COD có thể còn tiền thu hộ chưa được nguồn có thẩm quyền xác nhận. Vì vậy, điều kiện đóng phần thương mại và điều kiện hoàn tất xử lý tiền cần được định nghĩa riêng.

## 5. Lập hợp đồng kết thúc cho từng trạng thái

### 5.1. Các thành phần cần đặc tả

Với mỗi trạng thái được coi là kết thúc, bản phân tích nên có:

| Thành phần | Nội dung phải trả lời |
| :--- | :--- |
| Đối tượng và phạm vi | Mã đối tượng, đơn/dòng/kiện/số lượng/khoản tiền nào được bao phủ? |
| Mục tiêu đã kết thúc | Giao hàng, quyết định hủy, một lần thử tiền hay xử lý toàn bộ hồ sơ trả? |
| Điều kiện vào | Bằng chứng nào và phép đối chiếu nào phải đạt? |
| Quyết định hiệu lực | Ai/cơ chế nào được chốt, dựa trên phiên bản dữ liệu nào? |
| Kết quả và lý do | Thành công, từ chối, hết hạn, hủy hay thất bại cuối cùng? |
| Thao tác bị chặn | Không tiếp tục mục tiêu cũ bằng thao tác nào? |
| Thao tác còn được phép | Xem, xuất chứng từ, mở hồ sơ khác, đối soát, thực hiện nghĩa vụ còn lại? |
| Sự kiện đến sau | Nhận trùng, sự kiện cũ, bằng chứng mới hoặc đính chính được xử lý ở luồng nào? |
| Quy tắc sửa sai | Khi nào cần quyết định điều chỉnh; có tạo phiên bản hoặc hồ sơ mới không? |
| Tác động bên ngoài | Giải phóng giữ hàng, thu hồi công việc, ngừng lệnh chưa thực hiện hoặc thông báo kết quả gì? |

### 5.2. Ví dụ hợp đồng cho yêu cầu hủy đã bị từ chối

```text
Đối tượng: Yêu cầu hủy C-17 cho L1 × 1 của đơn O-17
Kết quả: REJECTED_FINAL
Lý do: Phần hàng đã được bàn giao theo bằng chứng có hiệu lực trước quyết định
Kết thúc: Việc xét chính yêu cầu hủy C-17
Không được: Đổi C-17 thành “đã hủy” chỉ vì nhận lại cùng lời nhắn
Vẫn phải: Tiếp tục giao phần cam kết chưa được hủy
Có thể: Hướng dẫn luồng trả sau nhận nếu chính sách và quyền thực tế cho phép
Nếu bằng chứng bàn giao sai: Mở quy trình xác minh/đính chính, giữ lịch sử C-17
Nếu khách gửi lại cùng khóa/cùng nội dung: Trả lại quyết định C-17, không tạo hiệu ứng mới
```

Điều này khác hoàn toàn câu “hủy bị từ chối nên đơn đóng”. Kết quả âm của yêu cầu không kết thúc nghĩa vụ bán hàng đã có.

### 5.3. Ví dụ hợp đồng cho lần thử hoàn thất bại cuối cùng

```text
Đối tượng: Lần thử RA-01 cho nghĩa vụ RO-01 = 180.000 đồng
Kết quả: FAILED_FINAL, có nguồn xác nhận rõ
Kết thúc: Chỉ lần thử RA-01
Không được: Ghi RA-01 thành công bằng một nút sửa trạng thái nội bộ
Vẫn phải: Giữ RO-01 còn phải hoàn 180.000 đồng nếu chưa có lần khác thành công
Có thể: Tạo RA-02 sau khi kiểm tra kết quả cuối, quyền hạn và hạn mức
Liên kết: RA-02 thay thế RA-01 cho cùng RO-01, không tạo thêm nghĩa vụ 180.000
Nếu chưa rõ kết quả: Giữ UNKNOWN/PENDING và đối soát, không giả định FAILED_FINAL
```

Nếu nhà cung cấp cho phép thử lại trong cùng một đối tượng giao dịch, mô hình chi tiết có thể khác. Điểm cần giữ là **định danh của lần thử, bằng chứng kết quả và nghĩa vụ tiền không bị nhập làm một**; không suy tính cuối cùng chỉ từ tên trường của nhà cung cấp.

## 6. Ma trận thao tác: kết thúc không đồng nghĩa chỉ được xem

Một đặc tả hữu ích cần nói được hành động nào còn được phép, bởi ai và theo điều kiện gì. Bảng sau dùng chính sách giả định của bài:

| Tình trạng đang xét | Tiếp tục đóng gói/giao cam kết cũ | Hủy trước giao | Mở yêu cầu trả | Xử lý hoàn đã được duyệt | Điều chỉnh bằng chứng |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Chờ xác nhận đơn | Chưa, nếu chưa đủ điều kiện chấp nhận | Theo luồng rút yêu cầu/hủy đã định nghĩa | Chưa có hàng đã giao để trả | Có thể có nghĩa vụ trả lại tiền thu nhầm/thu sớm | Theo quyền và lịch sử |
| Đã xác nhận, chưa bàn giao | Có nếu đủ tồn và điều kiện tiền | Có xét theo chính sách và lượng còn hủy được | Chưa cho phần chưa giao | Có nếu nghĩa vụ đã hình thành | Theo quy trình |
| Giao một phần | Có cho phần còn hiệu lực | Chỉ phần đủ điều kiện, không hủy phần đã bàn giao bằng luồng này | Có cho phần đã giao đủ quyền | Có theo đúng nguồn và hạn mức | Theo quy trình |
| Giao xong phần không hủy | Không tự tạo công việc giao mới | Không dùng hủy trước giao cho phần đã giao | Có nếu còn quyền tiếp nhận | Có, không cần mở lại đóng gói | Có, không sửa đè sự thật |
| Hủy toàn bộ hợp lệ | Không giao theo cam kết đã hủy | Không phát sinh thêm lượng hủy từ việc gửi lại | Không có hàng đã giao trong nhánh hủy trước giao này | Phải tiếp tục nếu còn nợ khách | Có luồng ngoại lệ nếu phát hiện hàng thực tế đã đi |
| Hồ sơ trả đã xử lý xong | Không ảnh hưởng luồng giao gốc | Không chuyển thành hủy trước giao | Hồ sơ mới chỉ khi còn quyền và không trùng lượng | Không hoàn thêm trong cùng nghĩa vụ đã trả đủ | Theo quy trình đính chính |

Cần kết hợp **quyền vai trò**, **phạm vi dữ liệu** và **điều kiện nghiệp vụ**. Việc một quản trị viên có quyền kỹ thuật đổi trường trạng thái không phải bằng chứng họ được phép phát sinh thêm tiền hoặc hàng.

Các nút bị ẩn trên giao diện vẫn cần điều kiện chặn ở luồng tiếp nhận yêu cầu. Trình duyệt cũ, tác vụ nền hoặc tích hợp có thể gửi lại thao tác sau khi trạng thái đã đổi.

## 7. Luồng quyết định khi một yêu cầu đến sau trạng thái kết thúc

Không nên xử lý bằng một quy tắc chung “nếu đã đóng thì bỏ qua”. Cần phân loại:

```mermaid
flowchart TD
    A["Nhận yêu cầu hoặc sự kiện đến sau"] --> B["Xác minh nguồn, đối tượng, phạm vi và định danh"]
    B --> C{"Thuộc loại nào?"}
    C -- "Trùng tác động đã xử lý" --> D["Trả kết quả cũ, không lặp hàng hoặc tiền"]
    C -- "Thông tin cũ" --> E["Lưu đối chiếu, không tự làm lùi kết quả"]
    C -- "Yêu cầu nghiệp vụ mới" --> F{"Còn quyền và lượng chưa dùng?"}
    F -- "Có" --> G["Mở đúng luồng mới, giữ lịch sử gốc"]
    F -- "Không" --> H["Từ chối có lý do hoặc chuyển xét ngoại lệ"]
    C -- "Bằng chứng đính chính" --> I["Xác minh và quyết định điều chỉnh có lịch sử"]
    D --> J["Cập nhật việc còn lại theo từng nghĩa vụ"]
    E --> J
    G --> J
    H --> J
    I --> J
```

Sơ đồ phân loại **tác động nghiệp vụ**, không chỉ phân loại mã thông báo. Nếu chưa xác minh được nguồn hoặc chưa xác định được một kết quả tiền là cuối cùng, giữ công việc đối soát ở trạng thái còn mở; không chọn một nhánh kết thúc chỉ để làm sạch hàng chờ.

### 7.1. Gửi lại cùng yêu cầu

Khách gửi yêu cầu đặt hàng `REQ-91`; phản hồi bị mất nên khách bấm gửi lại. Nếu lần đầu đã tạo đơn và đơn sau đó hoàn tất, lần gửi lại cùng khóa/cùng nội dung phải trả về kết quả gắn với đơn đã có. Không được vì đơn đã kết thúc mà coi khóa cũ “rảnh” để tạo một đơn mới.

Nếu cùng khóa nhưng nội dung khác, trả xung đột theo hợp đồng, không lặng lẽ tạo thêm đơn hoặc sửa đơn đã chốt. Việc mua lại là hành động mới, có định danh mới và phải kiểm tra giá, ưu đãi, tồn theo thời điểm mới.

### 7.2. Sự kiện trùng hoặc đến muộn

Đã có giao dịch hoàn `RF-91` thành công 120.000 đồng. Nhận thêm thông báo mới nhưng vẫn trỏ tới cùng giao dịch không làm tổng hoàn thành 240.000 đồng. Không chỉ dựa vào mã thông báo, vì hai thông báo khác nhau có thể mô tả cùng một giao dịch.

Nếu nhận trạng thái “đang xử lý” cũ sau kết quả thành công, không làm giao dịch lùi lại. Tuy nhiên, cũng không được coi mọi thông tin đến sau là vô giá trị: một thông báo đính chính có thẩm quyền cần được xác minh và xử lý theo luồng điều chỉnh, không tự bỏ qua hoặc tự ghi đè.

### 7.3. Nghiệp vụ mới hợp lệ

Đơn đã giao xong hôm qua, hôm nay khách gửi yêu cầu trả cho một sản phẩm đủ điều kiện. Đây không phải tiếp tục đóng gói đơn cũ. Hệ thống mở hồ sơ trả gắn với đúng lượng đã giao, giữ lịch sử giao và giá gốc.

Nếu đã hết quyền tiếp nhận theo chính sách ca, có thể từ chối yêu cầu mới hoặc chuyển cấp có thẩm quyền xét ngoại lệ. Cả hai nhánh cần kết quả minh bạch; không tự sửa thời điểm giao để làm cho yêu cầu “đúng hạn”.

### 7.4. Sửa sai hoặc bằng chứng mâu thuẫn

Kho cho biết kiện đã rời kho nhưng đơn đang có quyết định hủy hiệu lực. Không giải quyết bằng cách tùy ý đổi `CANCELLED` thành `PROCESSING` rồi bỏ qua việc đã thông báo hủy/đã hoàn tiền.

Cần xác định phần nào sai: bằng chứng bàn giao, quyết định hủy, thời điểm chốt hay tác động thực tế không được ngăn kịp. Sau đó quyết định thu hồi, giao tiếp với khách, xử lý tiền và điều chỉnh chứng từ theo thẩm quyền. Trong khi xác minh, có thể cần khóa riêng hành động gây thêm rủi ro, không khóa toàn bộ khả năng ghi nhận bằng chứng.

## 8. Đóng trạng thái và đóng hiệu ứng là hai việc cần đối chiếu

### 8.1. Không đánh dấu xong khi công việc bắt buộc chưa được giải quyết

Giả sử một yêu cầu hủy đã được chấp thuận nhưng công việc kho chưa được thu hồi. Có thể quyết định thương mại đã có hiệu lực, trong khi việc thực thi còn đang chờ. Mô hình cần phản ánh hai sự thật này:

- Quyết định hủy không bị thay đổi chỉ vì thông điệp thu hồi chưa gửi xong.
- Không được báo “mọi xử lý đã hoàn tất” khi kho vẫn có khả năng giao phần đã hủy.

Có thể dùng trạng thái/chi tiết thực thi riêng như `cancellation_decision = APPROVED`, `warehouse_stop = PENDING`, `refund_obligation = OPEN`. Không nhất thiết phải dùng đúng các mã này; yêu cầu chính là không giấu tác vụ còn lại sau một nhãn đẹp.

### 8.2. Tránh điều kiện kết thúc vòng tròn

Ví dụ thiết kế sai:

- Đơn chỉ đóng khi hồ sơ trả đóng.
- Hồ sơ trả chỉ đóng khi đơn đóng.

Hoặc đơn chỉ kết thúc khi đã hết mọi khả năng hậu mãi, dù chính sách còn cho phép mở yêu cầu trong nhiều ngày. Cách thiết kế này khiến hàng chờ tác nghiệp không bao giờ sạch.

Nên tách:

1. Hoàn tất thực hiện cam kết hiện tại.
2. Còn quyền khởi tạo nghiệp vụ sau bán hay không.
3. Có hồ sơ sau bán đang mở hay không.
4. Có nghĩa vụ tiền/hàng chưa thực hiện hay không.

Một đơn có thể đạt (1), vẫn có (2), chưa có (3) và không có (4). Không cần giữ nó trong hàng chờ đóng gói chỉ để thể hiện còn quyền trả.

### 8.3. Đồng hồ thời hạn phải gắn đúng sự kiện

Nếu chính sách ca tính quyền trả theo ngày giao thành công từng phần, hai kiện khác ngày có thể có hai mốc. Không lấy ngày tạo đơn hoặc ngày kiện cuối để thay cho mọi dòng nếu chưa có quyết định chính sách như vậy.

Khi sửa bằng chứng giao sai, phải xác định việc điều chỉnh mốc có tác động tới quyền khách không và lưu căn cứ. Tác vụ định kỳ đánh dấu hết hạn phải kiểm tra lại phiên bản và các yêu cầu đã tiếp nhận, tránh đóng nhầm hồ sơ vừa được mở hợp lệ.

## 9. Ví dụ hoàn chỉnh: giao xong không có nghĩa đã hết việc

### 9.1. Dữ kiện và chính sách của ca O-905

Đơn được chấp nhận gồm:

| Dòng | Số lượng | Đơn giá trước giảm | Tiền trước giảm | Giảm đã phân bổ | Tiền hàng thực trả |
| :--- | ---: | ---: | ---: | ---: | ---: |
| L1 — Áo | 2 | 300.000 | 600.000 | 60.000 | 540.000 |
| L2 — Bình | 1 | 400.000 | 400.000 | 40.000 | 360.000 |
| Tổng hàng | 3 | | 1.000.000 | 100.000 | 900.000 |

- Phí giao đã chốt cho toàn đơn: 30.000 đồng.
- Tổng cam kết thanh toán: 930.000 đồng, đã thu thành công qua một giao dịch `PAY-905`.
- Mỗi áo được phân bổ giảm 30.000 đồng, thực trả 270.000 đồng; bình thực trả 360.000 đồng.
- K1 gồm 1 áo và 1 bình; K2 gồm 1 áo còn lại.
- Chính sách ca cho phép hủy phần chưa bàn giao, không tính lại ưu đãi phần còn giữ và không hoàn phí giao trong các nhánh này.
- Chính sách ca tiếp nhận yêu cầu trả trong 7 ngày sau giao thành công; hàng phải được chấp thuận theo kiểm tra của hồ sơ. Đây chỉ là giả định đào tạo.

### 9.2. Diễn tiến và các điểm kết thúc khác nhau

| Mốc | Sự việc có bằng chứng | Việc đã kết thúc | Việc vẫn còn |
| :--- | :--- | :--- | :--- |
| T1 | Đơn được chấp nhận, thu 930.000 thành công | Lần thử thu thành công | Thực hiện cả hai kiện |
| T2 | K1 giao thành công 1 áo và 1 bình | Việc giao K1 | K2; các quyền sau bán của phần K1 |
| T3 | Khách yêu cầu hủy áo ở K2, quyết định hủy hợp lệ trước bàn giao | Cam kết giao 1 áo của K2; yêu cầu hủy có kết quả cuối | Giải phóng giữ hàng; hoàn 270.000 đồng |
| T4 | Kho xác nhận dừng K2 và giải phóng giữ; khoản hoàn RC-905 thành công 270.000 | Thực hiện cam kết gốc không còn lượng phải giao; nghĩa vụ hoàn do hủy đã xong | Vẫn còn quyền trả phần K1 theo chính sách |
| T5 | Khách gửi yêu cầu trả bình đúng hạn, R-905 được mở | Không mở lại giao K1/K2 | Nhận trả, kiểm tra, quyết định và thực hiện hoàn |
| T6 | Nhận bình; kiểm tra đủ điều kiện; duyệt hoàn 360.000 | Kiểm tra hàng và quyết định quyền hoàn | Nghĩa vụ hoàn bình chưa trả xong |
| T7 | Lần thử RR-01 thất bại cuối cùng đã xác minh | Chỉ lần thử RR-01 | Nghĩa vụ hoàn 360.000 vẫn mở |
| T8 | Lần thử thay thế RR-02 thành công 360.000; hàng nhận trả đã có quyết định kho; không còn việc nào thuộc R-905 | Nghĩa vụ hoàn bình và hồ sơ R-905 | Chỉ các quyền/hồ sơ khác nếu còn điều kiện; lịch sử giữ nguyên |

Tại T4 có thể hiển thị “Đã hoàn tất xử lý đơn gốc” theo định nghĩa của cửa hàng. Tại T5 cần thêm “Có yêu cầu trả đang xử lý”, không đổi đơn thành “Chờ đóng gói”. Tại T7 cần “Hoàn tiền cần xử lý lại”, không báo khách đã nhận tiền chỉ vì đã duyệt.

### 9.3. Đối chiếu số lượng và tiền cuối ca

```text
L1 áo:
  Đặt 2 = hủy 1 + đã giao 1
  Nhận trả 0; khách giữ 1
L2 bình:
  Đặt 1 = hủy 0 + đã giao 1
  Nhận trả 1; khách giữ 0

Tiền đã thu: 930.000
Hoàn do hủy áo: 270.000
Hoàn do trả bình: 360.000
Tổng hoàn thành công: 630.000
Thu ròng: 300.000 = áo khách giữ 270.000 + phí giao không hoàn 30.000
```

Lần thử RR-01 thất bại không cộng vào số hoàn thành công. Nhận lại thông báo thành công của RR-02 không tạo thêm 360.000 đồng hoàn. `Q_đã_giao` của L2 vẫn là 1; `Q_nhận_trả` là 1, không sửa lịch sử giao thành 0.

### 9.4. Bản bàn giao trạng thái cần có

| Phạm vi | Kết quả cuối / hiện tại | Bằng chứng và quan hệ cần truy được |
| :--- | :--- | :--- |
| Cam kết gốc O-905 | Không còn lượng phải giao | K1 giao đủ 2 đơn vị; 1 áo K2 bị hủy hợp lệ |
| Yêu cầu hủy K2 | Đã chấp thuận và thực thi xong | Quyết định, xác nhận dừng kho, giải phóng giữ, RC-905 |
| Giao K1 | Đã giao thành công | Hai đơn vị, người/nguồn xác nhận, mốc giao áp dụng |
| Hồ sơ R-905 | Đã xử lý xong theo ca | Bình nguồn K1, nhận trả, kiểm tra, quyết định kho, nghĩa vụ 360.000 |
| RR-01 | Thất bại cuối cùng | Kết quả xác minh, cùng nghĩa vụ hoàn bình |
| RR-02 | Thành công | Thay thế RR-01 cho cùng nghĩa vụ, không tạo quyền hoàn mới |
| Tiền toàn đơn | Thu ròng 300.000 | Một khoản thu 930.000, hai khoản hoàn thành công tổng 630.000 |

Bốn lựa chọn thiết kế quan trọng:

1. **Tách cam kết gốc và hậu mãi:** đơn hết lượng phải giao không ngăn việc trả bình, cũng không tạo thêm nhiệm vụ giao sau khi bình được trả.
2. **Tách nghĩa vụ hoàn và lần thử:** RR-01 kết thúc không làm R-905 kết thúc khi khách vẫn chưa nhận 360.000 đồng.
3. **Giữ phân bổ gốc và phạm vi số lượng:** áo hủy được hoàn 270.000, bình trả được hoàn 360.000; không tính lại giảm 100.000 theo một giỏ hàng tưởng tượng chỉ còn áo.
4. **Giữ lịch sử bất biến, tổng hợp trạng thái theo nhu cầu:** kho, hỗ trợ và tài chính có hàng chờ khác nhau nhưng đọc cùng chứng từ nguồn.

### 9.5. Nhánh ngoại lệ: hủy cạnh tranh với bàn giao

Nhánh này độc lập với kết quả T3 của ca chính. Giả sử cùng lúc xét hủy K2, kho gửi bằng chứng bàn giao 1 áo:

- Nếu quyết định hủy thắng và có hiệu lực cho áo đó, hệ thống không được đồng thời coi áo ấy là lượng được phép bàn giao theo cam kết còn hiệu lực. Phải dừng công việc; nếu hàng thực tế vẫn đi, mở ngoại lệ và xử lý hậu quả.
- Nếu bàn giao hợp lệ thắng trước cửa hủy, yêu cầu hủy bị từ chối cuối cùng theo chính sách ca. Đơn còn chờ kết quả giao K2; không phát sinh ngay nghĩa vụ hoàn 270.000 do hủy.
- Không có nhánh hợp lệ trong đó vừa ghi hủy trước giao 1 áo, vừa tính áo đó là lượng phải giao bình thường, rồi dùng tổng tiền toàn đơn để che mâu thuẫn.

Việc phân xử phải gắn đúng dòng, lượng, phiên bản và bằng chứng có hiệu lực. Không chọn theo thứ tự hai thông báo tình cờ xuất hiện trên màn hình của nhân viên.

## 10. Ca hàng cuối: trạng thái kết thúc phải bảo vệ cả tồn và tiền

Giả sử một sản phẩm chỉ còn 1 đơn vị khả dụng, khách A và B cùng đặt. Chính sách ca là chỉ chấp nhận cam kết khi đã cấp được một quyền giữ hàng hợp lệ.

### 10.1. Hai kết quả thương mại không được cùng thắng

- A được giữ 1 đơn vị và đơn A được chấp nhận.
- B không được giữ, yêu cầu B kết thúc với kết quả không thể chấp nhận do hết hàng.
- Gửi lại yêu cầu của B cùng khóa/cùng nội dung phải trả lại kết quả đó, không tự thử cấp hàng như một yêu cầu mua mới.
- Nếu B chủ động mua lại sau khi được giải thích, đó là yêu cầu mới, phải kiểm tra tồn và giá hiện tại. Kết quả của yêu cầu cũ không bị viết lại.

### 10.2. Tiền đến muộn không tự phục hồi cam kết đã kết thúc

Nếu nhà cung cấp báo một khoản thu thực tế 500.000 đồng của B sau khi yêu cầu B đã bị từ chối, không tự chuyển đơn B sang “đã xác nhận” và tạo ra tồn âm.

Cần ghi nhận đúng khoản thu thật, nối về yêu cầu/đơn liên quan, mở nghĩa vụ giải quyết tiền theo chính sách và báo rõ cho vận hành. Nếu nhánh đã được xác định là hoàn toàn bộ, nghĩa vụ hoàn là 500.000 đồng; chỉ báo đã hoàn khi có kết quả hoàn thành công.

Trong khi hoàn đang chờ, phía thương mại của B đã có kết quả cuối, nhưng phía tiền còn mở. Không dùng một nhãn “thất bại” để bỏ khoản thu thật khỏi đối soát. Cũng không dùng nhãn “đã thanh toán” để trao quyền lấy đơn vị hàng đang thuộc giữ hợp lệ của A.

### 10.3. Giải phóng giữ không xóa quyết định đã có

Nếu giữ của A hết hạn trước khi có cam kết bán hợp lệ theo chính sách, việc giải phóng làm tồn có thể được cấp cho yêu cầu mới. Nó không có nghĩa yêu cầu B cũ tự được hồi sinh. Nếu cửa hàng có danh sách chờ tự động, phải đặc tả đó là một luồng rõ ràng, gồm đồng ý của khách, giá áp dụng, thời hạn và cách nhận diện một quyết định chấp nhận mới.

## 11. Thiết kế thông tin cho khách, vận hành và tài chính

### 11.1. Một nhãn chính đi cùng việc còn lại

Có thể dùng cấu trúc trình bày:

```text
Kết quả đơn gốc: Đã hoàn tất
Giao hàng: 2 đơn vị đã giao, 1 đơn vị hủy
Hậu mãi: 1 bình đã nhận trả và xử lý xong
Tiền: Đã thu 930.000; đã hoàn 630.000; thu ròng 300.000
Việc cần làm: Không còn việc mở trong các hồ sơ hiện có
```

Ở T7, thông tin phải khác:

```text
Kết quả đơn gốc: Đã hoàn tất
Hậu mãi: Đã duyệt trả bình, đang xử lý tiền
Tiền: Hoàn do hủy 270.000 đã thành công; còn phải hoàn 360.000 cho bình
Việc cần làm: Xử lý lại nghĩa vụ hoàn sau kết quả thất bại cuối cùng của RR-01
```

Không hiển thị “Đã hoàn tiền” chỉ từ quyết định duyệt. Cũng không buộc nhãn chính của đơn gốc thành “Đang xử lý” theo cách khiến kho tưởng phải giao lại hàng.

### 11.2. Hàng chờ được tính theo nghĩa vụ của từng vai trò

| Vai trò | Điều kiện vào hàng chờ hợp lý | Điều không nên làm |
| :--- | :--- | :--- |
| Kho giao | Còn công việc lấy/đóng/giao lượng hợp lệ | Lấy tất cả đơn không mang nhãn `CLOSED` |
| Kho hàng trả | Có công việc nhận, kiểm tra, phân loại chưa xong | Cho hàng trả vào tồn bán chỉ vì đơn gốc hoàn tất |
| Hỗ trợ khách | Có yêu cầu chưa có kết quả/việc cần phản hồi | Đóng mọi yêu cầu khi kiện cuối giao thành công |
| Tài chính | Có khoản chưa rõ, nghĩa vụ tiền mở, chênh lệch cần đối soát | Bỏ đơn hủy khỏi báo cáo tiền đã thu |
| Quản lý ngoại lệ | Có bằng chứng mâu thuẫn hoặc tác động chưa khắc phục | Cho sửa nhãn để làm biến mất cảnh báo |

Một hồ sơ không có trong hàng chờ của kho có thể vẫn xuất hiện trong hàng chờ tài chính. Đây là hành vi đúng nếu căn cứ được giải thích rõ, không phải lỗi “hai màn hình không đồng bộ trạng thái”.

### 11.3. Báo cáo kết thúc cần nói rõ mẫu số

Báo cáo “95% đơn hoàn tất” chưa đủ nghĩa nếu không biết tính theo hoàn tất giao, hết nghĩa vụ trong hồ sơ hiện có hay đã hết mọi thời hạn hậu mãi. Cần mô tả:

- Đơn vị đếm là đơn, dòng, kiện hay hồ sơ.
- Mốc thời gian và phiên bản quyết định.
- Các nhánh hủy, trả và tiền chưa rõ được tính vào đâu.
- Một đơn đã giao xong nhưng hoàn đang chờ có nằm trong nhóm hoàn tất này không.

Không cộng số đơn hoàn tất giao với số hồ sơ trả kết thúc để ra tổng “giao dịch hoàn tất”, vì chúng khác đơn vị và có thể cùng thuộc một đơn.

## 12. Tiêu chí nghiệm thu cho ranh giới kết thúc

Các tiêu chí sau có thể chuyển thành ca kiểm thử với dữ liệu cụ thể, không chỉ kiểm tra màu nhãn.

1. **Kết thúc đúng đối tượng:** Cho trước lần thử thu A đã thất bại cuối cùng nhưng đơn còn thời gian thanh toán, khi xem đơn, thì lần thử A không tiếp tục được dùng như đang chờ, còn đơn vẫn cho phép một lần thử mới theo chính sách.
2. **Không kết thúc nhầm nghĩa vụ:** Cho trước nghĩa vụ hoàn 180.000 còn nguyên và lần thử đầu thất bại cuối cùng, khi xử lý kết quả, thì nghĩa vụ vẫn còn phải hoàn 180.000; không đánh dấu đã trả khách.
3. **Không thử lại khi chưa rõ:** Cho trước yêu cầu hoàn đã gửi nhưng màn hình hết thời gian chờ, khi nhân viên đề nghị tạo lệnh mới, thì hệ thống yêu cầu xác minh trạng thái và bảo vệ hạn mức đang dành, không coi hết giờ là thất bại cuối cùng.
4. **Giao xong vẫn được hậu mãi:** Cho trước một bình đã giao, còn quyền tiếp nhận trả, khi khách gửi yêu cầu hợp lệ, thì hồ sơ trả được mở gắn bình nguồn, không mở lại công việc giao.
5. **Hết hạn mở mới không xóa hồ sơ cũ:** Cho trước yêu cầu được tiếp nhận đúng hạn, khi qua ngày cuối tiếp nhận mới, thì hồ sơ đang xử lý và nghĩa vụ đã xác lập vẫn còn.
6. **Bảo toàn phân bổ khi hủy:** Cho trước ca O-905, khi hủy 1 áo K2 hợp lệ, thì nghĩa vụ hoàn là 270.000, không phải 300.000 và không tính lại ưu đãi của bình.
7. **Bảo toàn lịch sử sau trả:** Cho trước bình K1 đã giao và được nhận trả, khi tổng hợp, thì đã giao vẫn là 1, nhận trả là 1, khách giữ là 0; không sinh nhiệm vụ giao bù.
8. **Gửi lại không hồi sinh:** Cho trước yêu cầu đặt B đã có kết quả hết hàng, khi gửi lại cùng khóa/cùng nội dung, thì trả cùng kết quả, không tạo đơn/giữ/tác động tiền mới.
9. **Tiền muộn không lấy lại hàng người khác:** Cho trước B bị từ chối và A giữ hợp lệ đơn vị cuối, khi xác minh thu 500.000 của B, thì ghi nhận tiền và nghĩa vụ xử lý; không chấp nhận B bằng cách vượt tồn.
10. **Không đếm hoàn trùng:** Cho trước RR-02 đã thành công 360.000, khi nhận thông báo khác cho cùng giao dịch, thì tổng hoàn của bình vẫn là 360.000 và hồ sơ không tạo thêm quyền hoàn.
11. **Cạnh tranh có một quyết định hiệu lực:** Cho trước hủy và bàn giao cùng nhắm một áo, khi phân xử, thì có đúng một nhánh hiệu lực cho nghiệp vụ hủy trước giao; mâu thuẫn thực tế được đưa vào xử lý ngoại lệ.
12. **Không sửa đè để chữa sai:** Cho trước đơn đã hủy nhưng phát hiện hàng đã rời kho, khi nhân viên xử lý, thì phải có bằng chứng, quyết định và vết điều chỉnh; không chỉ đổi trạng thái về đang làm.
13. **Phân quyền cả đầu vào:** Cho trước giao diện cũ gửi lệnh đóng gói sau khi hủy hiệu lực, khi tiếp nhận, thì điều kiện nghiệp vụ vẫn chặn dù nút cũ từng hiển thị.
14. **Hàng chờ đúng vai trò:** Cho trước giao hàng đã xong nhưng COD chưa có xác nhận tiền, khi xem hàng chờ, thì kho không phải giao lại và tài chính vẫn có việc cần đối soát.
15. **Đối chiếu đủ trước đóng hồ sơ:** Cho trước R-905 còn nghĩa vụ hoàn 360.000 chưa thành công, khi yêu cầu kết thúc hồ sơ theo định nghĩa ca, thì hệ thống không báo xử lý xong tất cả nghĩa vụ.

Mỗi tiêu chí cần gắn với đầu ra quan sát được: chứng từ mới hay không, số lượng, số tiền, phạm vi quyền và kết quả phản hồi. Chỉ kiểm tra `status = CLOSED` sẽ bỏ sót phần lớn rủi ro.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Dùng một `is_closed` cho mọi luồng | Chặn hoàn tiền hoặc mở lại giao hàng ngoài ý muốn | Tách trạng thái theo đối tượng, trục và nghĩa vụ; định nghĩa nhãn tổng hợp |
| Coi “đã giao” là không còn quyền khách hàng | Không tiếp nhận trả hợp lệ | Tách giao kết thúc khỏi quyền mở hồ sơ sau bán |
| Coi “đã duyệt hoàn” là “đã hoàn tiền” | Báo sai cho khách và đối soát thiếu tiền | Tách quyền hoàn, lệnh đang chờ và kết quả tiền thành công |
| Coi thời gian chờ hết là thất bại cuối cùng | Tạo giao dịch thay thế khi lần đầu vẫn có thể thành công | Có nhánh kết quả chưa rõ, xác minh và bảo vệ hạn mức |
| Đóng đơn hủy rồi bỏ khỏi báo cáo thu | Không phát hiện khoản thu muộn còn phải hoàn | Báo cáo tiền dựa giao dịch thật, không loại theo nhãn thương mại |
| Đổi giao 3 thành giao 2 sau khi nhận trả 1 | Có thể tạo thiếu giao giả và mất nguồn trả | Giữ giao lũy kế, nhận trả và khách giữ riêng |
| Dùng khóa đặt cũ cho hành động mua lại | Tạo thêm đơn ngoài ý định hoặc nhầm giá/tồn | Cùng yêu cầu trả kết quả cũ; mua lại là hành động mới |
| Chỉ khóa nút trên giao diện | Tích hợp hoặc màn hình cũ vẫn gửi được thao tác sai | Kiểm tra điều kiện tại điểm tiếp nhận và trước chốt tác động |
| Mọi sự kiện đến sau `CLOSED` đều bị bỏ | Bỏ lỡ tiền thật hoặc bằng chứng đính chính | Phân loại trùng, cũ, nghiệp vụ mới và điều chỉnh |
| Cho quản trị viên mở lại bằng cách sửa nhãn | Xóa nghĩa vụ/hiệu ứng đã phát sinh, khó đối soát | Định nghĩa luồng điều chỉnh có phạm vi, quyền và lịch sử |
| Đòi hết mọi khả năng hậu mãi mới cho hoàn tất giao | Hàng chờ kho không bao giờ sạch | Tách hoàn tất thực hiện, quyền mở mới và hồ sơ đang mở |
| Đóng hồ sơ để đạt chỉ tiêu thời gian | Che việc còn nợ khách hoặc chưa có quyết định kho | Đo thời gian chờ/ngoại lệ riêng, không đổi ý nghĩa kết thúc |

## Bài thực hành

### Bài 1 — Một kết thúc, hai công việc còn lại

Đơn có 1 máy giá thực trả 800.000 đồng, đã thu đủ. Khách hủy hợp lệ trước bàn giao; quyết định hủy đã có hiệu lực. Thông điệp dừng kho chưa được xác nhận, còn giao dịch hoàn 800.000 đang chờ. Nhân viên đề nghị đặt toàn bộ đơn là “xử lý hoàn tất” để ra khỏi hàng chờ.

Hãy xác định đối tượng nào đã có kết quả cuối, việc nào còn mở, màn hình nào cần thấy đơn và hai điều không được tự suy từ quyết định hủy.

<details>
<summary>Tự đối chiếu bài 1</summary>

Yêu cầu hủy và cam kết bán bị hủy đã có kết quả theo giả định. Tuy nhiên, việc dừng kho cần xác nhận thực thi; nghĩa vụ hoàn chưa xong vì đang chờ kết quả tiền. Kho cần công việc thu hồi/dừng đúng phạm vi, tài chính cần theo dõi khoản hoàn, hỗ trợ cần thông tin để phản hồi chính xác.

Không được suy “đã hủy” thành “kho chắc chắn không còn giao”; cũng không suy thành “khách đã nhận 800.000”. Có thể đưa đơn ra khỏi hàng chờ đóng gói bình thường nếu cơ chế đã chặn lượng hủy, nhưng phải có hàng chờ thực thi dừng/ngoại lệ, không làm công việc biến mất. Không tạo lệnh hoàn thứ hai chỉ vì lệnh đầu còn chờ.

</details>

### Bài 2 — Hết thời hạn tiếp nhận nhưng hồ sơ vẫn mở

Chính sách giả định tiếp nhận yêu cầu trả trong 5 ngày sau giao từng dòng. L1 giao ngày D0; L2 giao ngày D3. Khách gửi yêu cầu trả L1 ở D4, được tiếp nhận hợp lệ, đang chờ kiểm tra ở D7. Ở D7 khách còn gửi một yêu cầu trả L2 chưa từng được mở. Quy ước ca dùng chênh lệch ngày nguyên, điều kiện tiếp nhận là không quá 5 ngày sau giao và các điều kiện khác đều đạt.

Hãy xác định hai yêu cầu ở D7 có thể tiếp tục/được tiếp nhận không. Có nên đổi toàn đơn về “chờ giao” để nhận hàng trả không? Thông tin mốc nào cần lưu?

<details>
<summary>Tự đối chiếu bài 2</summary>

Hồ sơ L1 đã được tiếp nhận đúng hạn tại D4, nên tới D7 vẫn tiếp tục kiểm tra; hết thời gian mở yêu cầu mới không tự kết thúc hồ sơ đã mở. Với L2, D7 cách D3 là 4 ngày, nên yêu cầu mới đạt điều kiện thời gian của ca và có thể được tiếp nhận nếu quyền số lượng chưa bị dùng/dành ở nơi khác.

Không đổi toàn đơn về chờ giao. Giao ra đã có lịch sử riêng; nhận trả là công việc khác. Cần lưu mốc giao đúng dòng/phần lượng, thời điểm gửi và tiếp nhận yêu cầu, chính sách/phiên bản và căn cứ quyết định. Không dùng ngày giao L1 cho L2 hoặc ngày giao L2 để kéo dài quyền mở mới của L1.

</details>

### Bài 3 — Lần thử hoàn kết thúc nhưng tiền chưa trả xong

Một đơn đã thu 600.000 đồng. Nghĩa vụ hoàn được duyệt cho một phần hàng là 150.000 đồng. RA-1 thất bại cuối cùng đã xác minh; chưa có khoản hoàn nào thành công và không có giao dịch khác đang xử lý cùng nghĩa vụ. Nhân viên tạo RA-2 hợp lệ, đang chờ. Sau đó RA-2 thành công 150.000, rồi hai thông báo khác nhau cùng mô tả giao dịch RA-2 thành công đến tiếp.

Hãy ghi số phải hoàn còn lại, số hoàn thành công và khả năng đóng nghĩa vụ ở từng bước. Vì sao không xóa RA-1? Vì sao không tính số thông báo làm số khoản hoàn?

<details>
<summary>Tự đối chiếu bài 3</summary>

Sau RA-1 thất bại cuối cùng: hoàn thành công 0, nghĩa vụ còn 150.000. Có thể tạo lần thay thế sau khi kiểm tra quyền/hạn mức theo giả định, nhưng RA-1 vẫn giữ kết quả thất bại và quan hệ thay thế để giải thích lịch sử.

Khi RA-2 đang chờ: hoàn thành công vẫn 0; nghĩa vụ chưa được trả xong, 150.000 đang dành cho lần xử lý này nên không cho dùng lại để tạo khoản hoàn độc lập. Khi RA-2 thành công: hoàn thành công 150.000, nghĩa vụ còn 0; có thể kết thúc nghĩa vụ nếu không còn phần nào khác. Thu ròng là 450.000.

Hai thông báo sau không làm hoàn tăng thành 300.000 hay 450.000; chúng mô tả cùng giao dịch. Xóa RA-1 làm mất bằng chứng vì sao đã có hai lần xử lý, có thể khiến đối soát tưởng hai khoản độc lập hoặc không giải thích được độ trễ.

</details>

### Bài 4 — Bản thiết kế cho đơn không giữ được hàng cuối

Còn 1 đơn vị hàng, A đã giữ hợp lệ. Yêu cầu B cùng sản phẩm có kết quả từ chối cuối cùng do không giữ được; B gửi lại cùng khóa/cùng nội dung. Sau đó xác minh có một khoản thu thật 420.000 đồng liên quan B. Chính sách ca chốt không hồi sinh cam kết B, phải hoàn đủ khoản thu này; không có phí hay khoản hoàn trước đó. Lệnh hoàn đang chờ.

Hãy đề xuất bản hiển thị tối thiểu cho B, các công việc cần có, ba điều kiện bảo vệ và kết quả nếu thông báo khoản thu đến lặp.

<details>
<summary>Tự đối chiếu bài 4</summary>

Bản hiển thị cần tách “Yêu cầu mua không được chấp nhận vì không còn hàng” với “Đã ghi nhận thu 420.000, đang xử lý trả lại”; không báo B đã có hàng hoặc đã nhận hoàn. Cùng khóa/cùng nội dung trả lại cùng kết quả yêu cầu B, không tạo đơn mới.

Công việc gồm đối soát khoản thu đúng nguồn, nghĩa vụ hoàn 420.000, theo dõi lệnh đang chờ và phản hồi khách theo kết quả thực tế. Ba điều kiện bảo vệ cốt lõi: không xâm phạm giữ hợp lệ của A; không tạo cam kết B chỉ từ tiền đến muộn; không tạo thêm khoản thu/hoàn/đơn khi nhận lặp cùng hành động hoặc cùng giao dịch. Thông báo khoản thu lặp vẫn chỉ ghi một khoản thu 420.000. Nghĩa vụ chỉ kết thúc khi hoàn thành công hoặc có quyết định giải quyết hợp lệ khác đúng chính sách, không vì phía thương mại đã kết thúc.

</details>

## Câu hỏi tự kiểm tra

1. Một trạng thái cuối của lần thử thanh toán có đủ để kết luận đơn không còn được thanh toán nữa không? Vì sao?
2. Vì sao “đã lưu trữ” không thay thế được bằng chứng rằng mọi nghĩa vụ của đơn đã xong?
3. Hết thời hạn nhận yêu cầu trả mới khác kết thúc một hồ sơ trả đã nhận đúng hạn ở điểm nào?
4. Nếu khoản hoàn chưa rõ kết quả, vì sao không được đổi mã rồi gửi lại như một khoản hoàn độc lập?
5. Vì sao không sửa số đã giao giảm đi sau khi nhận trả hàng, dù nhãn giao gốc đã kết thúc?
6. Bằng chứng đính chính đến sau kết quả cuối khác một thông báo cũ lặp ở điểm nào? Cần xử lý ra sao?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Không. Kết quả cuối chỉ kết thúc chính lần thử đó; đơn có thể còn thời gian và điều kiện để thử phương thức khác. Cần kiểm tra mục tiêu, phạm vi và nghĩa vụ của đơn thay vì suy từ một đối tượng con.
2. Lưu trữ là cách tổ chức hoặc lọc danh sách. Khoản hoàn, COD chưa đối soát hoặc hồ sơ trả có thể còn việc; phải kiểm chứng bằng chứng tiền/hàng và điều kiện kết thúc của từng đối tượng, không dùng vị trí hiển thị làm kết luận.
3. Hạn nhận mới giới hạn quyền khởi tạo một hồ sơ. Hồ sơ đã tiếp nhận hợp lệ vẫn theo luồng xử lý và nghĩa vụ của nó; đóng tự động chỉ vì hết hạn nhận mới sẽ tước bỏ kết quả đang được giải quyết mà không có căn cứ.
4. Chưa rõ không chứng minh đã thất bại. Lần cũ còn có thể thành công nên phải giữ hạn mức, tra cứu kết quả và liên kết lần xử lý; tạo khoản độc lập có thể dùng cùng quyền hoàn hai lần và trả vượt số được duyệt.
5. Đã giao là sự thật lịch sử và là nguồn quyền trả. Giữ số giao lũy kế, số nhận trả và số khách giữ riêng mới đối chiếu được; giảm lịch sử giao có thể làm phát sinh thiếu giao giả hoặc mất dấu món đã trả.
6. Thông báo cũ lặp không tạo sự thật mới; ghi nhận chống lặp và không làm lùi kết quả. Đính chính có thẩm quyền có thể làm thay đổi căn cứ nên phải xác minh, quyết định điều chỉnh và giữ dấu vết, không tự bỏ qua chỉ vì đối tượng đã kết thúc.

</details>

## Checklist nghiệm thu

- [ ] Mỗi trạng thái cuối chỉ rõ đối tượng, phiên, phạm vi dòng/lượng/tiền và bằng chứng quyết định.
- [ ] Hợp đồng kết thúc phân biệt mục tiêu đã xong với các nghĩa vụ hàng hoặc tiền còn mở ở đối tượng khác.
- [ ] Khóa sửa và lưu trữ không bị dùng thay cho kết quả nghiệp vụ; thao tác điều chỉnh giữ được lịch sử gốc.
- [ ] Nhãn toàn đơn không làm mất dòng hoặc phần lượng đang chờ giao, hủy hay xử lý hậu mãi.
- [ ] Giao lũy kế, nhận trả và khách giữ đối chiếu riêng; nhận trả không tự tạo giao bù hoặc tăng tồn bán khi chưa có quyết định kho.
- [ ] Quyền trả tính theo đúng mốc, phần lượng và chính sách; hết hạn mở mới không đóng nhầm hồ sơ đã nhận hợp lệ.
- [ ] Lần thử hoàn thất bại cuối cùng không xóa nghĩa vụ; khoản chưa rõ kết quả vẫn giữ hạn mức và việc đối soát.
- [ ] Ca hủy/trả một phần dùng phân bổ gốc, nêu riêng phí giao và đối chiếu thu ròng bằng tiền hàng giữ cộng khoản không hoàn.
- [ ] Cùng yêu cầu/cùng nội dung trả kết quả cũ; cùng khóa khác nội dung có xung đột, không tạo thêm cam kết.
- [ ] Thu muộn sau từ chối hàng cuối không chiếm giữ hợp lệ của người khác và vẫn tạo việc giải quyết tiền đúng nguồn.
- [ ] Thông báo trùng, sự kiện cũ và đính chính được phân loại riêng; không cộng tiền/hàng lại hoặc sửa đè kết quả thiếu bằng chứng.
- [ ] Hàng chờ và quyền thao tác theo từng vai trò còn thể hiện đúng việc dừng kho, hậu mãi, hoàn chờ và ngoại lệ chưa giải quyết.

## 13. Cách chốt yêu cầu với các bên liên quan

Khi kết thúc buổi phân tích, thay vì chỉ xin duyệt một danh sách trạng thái, nên bàn giao được bốn sản phẩm:

1. **Danh mục đối tượng và ranh giới kết thúc:** trạng thái nào là cuối của chính phiên nào, thành công hay thất bại, dựa trên bằng chứng gì.
2. **Ma trận quyền thao tác:** việc bị chặn, việc vẫn phải làm và việc mới có thể mở sau kết thúc, theo dòng/số lượng/tiền và vai trò.
3. **Quy tắc phối hợp và xử lý đến sau:** hủy cạnh tranh bàn giao, thu muộn, gửi lại yêu cầu, giao dịch trùng, kết quả chưa rõ và đính chính.
4. **Bộ ca nghiệm thu bằng số liệu:** có tình huống giao một phần, hủy/trả một phần, hàng cuối và hoàn tiền qua lần thử thất bại; đối chiếu được cả lượng lẫn tiền.

Một câu hỏi kiểm tra rất hữu ích là: **“Nếu đặt trạng thái này là kết thúc ngay bây giờ, còn ai đang chờ nhận tiền, nhận hàng, nhận quyết định hoặc chờ một kết quả chưa rõ không?”** Nếu có, phải chỉ rõ nghĩa vụ đó đang sống ở đâu và ai chịu trách nhiệm, thay vì đổi tên trạng thái cho dễ nhìn.

Kết thúc đúng không phải khóa mọi thứ. Đó là chấm dứt đúng mục tiêu đã có kết quả, bảo vệ lịch sử và ngăn hiệu ứng lặp, đồng thời giữ đường xử lý rõ ràng cho những nghĩa vụ và quyền lợi vẫn còn.

## Tài liệu tham khảo

1. [Shopify Help Center — How order statuses work](https://help.shopify.com/en/manual/fulfillment/managing-orders/order-status): Tra sự tách biệt giữa trạng thái đơn, thanh toán, thực hiện và trả hàng; đối chiếu việc đơn bị hủy vẫn có thể còn công việc tiền hoặc lưu trữ chỉ là một lớp trạng thái quản lý.
2. [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn một phần, kết quả chờ/thất bại và giới hạn tổng hoàn theo khoản thu; dùng để kiểm tra bằng chứng tiền, không thay cho chính sách quyền trả của nhà bán.
3. [WooCommerce Documentation — Order statuses](https://woocommerce.com/document/managing-orders/order-statuses/): Tra ý nghĩa và hành động gắn từng nhãn, nhất là hủy vẫn có thể cần hoàn và thao tác hoàn thủ công không tự chứng minh tiền đã được trả. Khi áp dụng phải đối chiếu cổng tiền và cấu hình thực tế, không sao chép một mã chung cho mọi đối tượng.
