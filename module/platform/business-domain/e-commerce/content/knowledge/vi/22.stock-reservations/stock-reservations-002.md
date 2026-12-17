# Thiết kế số lượng giữ chỗ theo từng dòng đơn và nguồn hàng

> **Trọng tâm bài học:** Thiết kế quyền giữ theo dòng, phần số lượng và nguồn để từng lần xuất, hủy hoặc chuyển kho đều truy được lượng bị tác động. **Nguyên tắc cốt lõi:** Một phần nhu cầu chỉ có một bảo đảm được tính đúng lớp; thêm chi tiết nguồn không tạo nhu cầu mới, còn hàng trả và tiền hoàn không mở lại quyền giữ đã dùng.

## Mục tiêu học tập

- Phân biệt danh tính dòng, phần nhu cầu, quyền giữ và chi tiết kho/lô để không gộp nhầm quyền lợi hoặc đếm cha/con hai lần.
- Thiết kế hợp đồng dữ liệu nối từng quyền giữ với nguồn chuẩn, phiên bản cam kết và chứng từ sử dụng, nhả hoặc chuyển nguồn.
- Tính lượng còn giữ, lượng chưa được bảo đảm và khả dụng sau xuất, hủy hoặc nhận trả theo các bất biến đã khai báo.
- Đặc tả kết quả cạnh tranh, gửi lại và chuyển kho chưa rõ mà không cấp thêm quyền hoặc che phần thiếu bảo đảm.
- Kiểm chứng hồ sơ theo cả dòng hàng, nguồn hàng và tiền hoàn khi đơn chia giao rồi hủy hoặc trả một phần.

## 1. Bắt đầu từ phần hàng được bảo vệ, không bắt đầu từ một con số ở đầu đơn

Một đơn có hai áo cùng mã và một bình có thể được giao từ hai kho. Khách chỉ hủy một áo, kho chỉ bàn giao một kiện hoặc một lô đột ngột bị cách ly. Nếu hệ thống chỉ lưu `đơn đang giữ 3 sản phẩm`, không thể quyết định phải nhả phần nào, còn phải giữ cho ai và có được nhận thêm đơn khác hay không.

**Giữ chỗ hàng** trong bài này là một quyền có hiệu lực đối với một lượng nguồn hàng xác định, dành cho một nhu cầu cụ thể. Quyền đó làm giảm lượng còn có thể hứa cho nhu cầu khác theo chính sách đang áp dụng. Nó chưa chứng minh hàng đã xuất kho, đã giao, đã thu tiền hoặc đã được nhập bán lại sau trả hàng.

Đối tượng phân tích cần nối được ba câu hỏi:

- **Giữ cho nhu cầu nào?** Đơn, dòng đơn, phần số lượng, lần xác nhận hoặc nghĩa vụ giao còn hiệu lực.
- **Giữ trên nguồn nào?** Mã hàng, kho hoặc bể nguồn, tình trạng chất lượng, lô khi cần; với hàng chờ phải có đợt nguồn và mốc sẵn sàng.
- **Bao nhiêu còn có hiệu lực?** Lượng đã cấp, đã nhả, đã chuyển nguồn, đã dùng để xuất và lượng thực sự còn đang chặn nhu cầu khác.

Thiết kế tốt không chỉ trả lời “còn giữ mấy chiếc”, mà còn giải thích được vì sao một chiếc không được bán tiếp và bằng chứng nào cho phép nó rời khỏi quyền giữ.

Phạm vi bài tập trung vào hàng đếm được theo đơn vị. Hàng cân đo, cắt mét hoặc có quy đổi đóng gói áp dụng cùng nguyên tắc nhưng phải khai báo đơn vị cơ sở, độ chính xác và quy tắc quy đổi trước khi tính.

## 2. Chọn đúng hạt dữ liệu: dòng đơn, phần nhu cầu và nguồn hàng

### 2.1. Mã hàng không thay thế được mã dòng đơn

Một đơn có thể có hai dòng cùng mã hàng nhưng khác giá, quà tặng, thời hạn giao hoặc người nhận. Vì thế, liên kết giữ chỗ phải về **danh tính dòng đơn**, không chỉ về mã sản phẩm.

| Dòng đơn | Mã hàng | Số lượng | Điều kiện riêng | Vì sao không gộp tùy tiện? |
| :--- | :--- | ---: | :--- | :--- |
| L1 | AO-M-DEN | 2 | Mua có giảm giá phân bổ | Hủy một chiếc cần xác định quyền tiền đúng của L1 |
| L2 | AO-M-DEN | 1 | Quà tặng, chỉ giao cùng bình | Cùng mã nhưng điều kiện cấp và thu hồi quà khác L1 |
| L3 | BINH-500 | 1 | Bình cuối, giao từ kho Nam | Nguồn và điều kiện giao khác áo |

Nếu gộp L1 và L2 thành `AO-M-DEN giữ 3`, lúc quà không còn đủ điều kiện có thể nhả nhầm áo đã trả tiền hoặc hoàn tiền sai. Gộp để xem báo cáo được, nhưng phải giữ các liên kết gốc để tách ngược.

### 2.2. Một dòng có thể có nhiều phần thực hiện

Một dòng đặt ba chiếc có thể chia thành hai chiếc ở kho Bắc và một chiếc ở kho Nam. Hai phần này vẫn thuộc cùng một dòng, không tạo thêm ba chiếc nhu cầu.

```text
Đơn O-2202
  L1: AO-M-DEN, đặt 3 chiếc
    P1: cần giao 2 chiếc, nguồn dự kiến kho Bắc
    P2: cần giao 1 chiếc, nguồn dự kiến kho Nam
```

`P1`, `P2` là các phần nhu cầu hoặc phân bổ thực hiện, tùy mô hình. Chúng cần danh tính ổn định hoặc lịch sử thay thế rõ ràng để khi chia lại không giữ cả phần cũ lẫn phần mới.

Khi đổi hai phần thành một phần mới, đặc tả phải chỉ ra phần nào bị thay thế, phần nào đang có hiệu lực và các quyền giữ gắn với nó được chuyển như thế nào. Không tạo phần mới rồi quên đóng phần cũ.

### 2.3. Nguồn phải là ranh giới cạnh tranh thực sự

Một nguồn giữ tối thiểu cần phân biệt biến thể hàng và phạm vi mà các người mua đang tranh cùng một lượng hàng. Ví dụ:

| Trường nguồn | Ý nghĩa | Điều cần hỏi |
| :--- | :--- | :--- |
| Mã hàng và đơn vị | Đúng thứ được bán, đúng đơn vị kiểm đếm | Hai hộp và hai chiếc có tương đương không? |
| Kho hoặc bể nguồn chuẩn | Nơi quyền giữ thực sự bị trừ | Kho bán online có chỉ là tên khác của kho vật lý không? |
| Chất lượng đủ điều kiện | Phần hàng được phép dùng cho cam kết | Hàng cách ly có bị tính vào nguồn giữ không? |
| Lô hoặc hạn dùng khi cần | Ràng buộc phù hợp với lời hứa | Có được thay lô mà không hỏi khách không? |
| Đợt nguồn và mốc sẵn sàng | Phân biệt hàng hiện có với nguồn tương lai | Đợt sau đã bảo vệ đơn cũ hay chưa? |
| Chủ sở hữu hoặc người bán | Ranh giới quyền sử dụng hàng | Có được dùng hàng ký gửi của bên khác không? |

Không bắt buộc mọi quyền giữ đều chốt lô ngay khi đặt hàng. Nhưng phải phân biệt **chưa gán lô** với **không kiểm soát nguồn**. Quyền giữ cấp kho vẫn phải được bảo vệ trên lượng đủ điều kiện của kho; khi chọn lô sau đó, không được lấy cả lô hết hạn hoặc không đáp ứng cam kết.

## 3. Tách nhu cầu, cam kết giữ và phân bổ nguồn

Có hai mô hình phổ biến cần phân biệt khi phân tích, không trộn phương trình của mô hình này với mô hình kia.

### 3.1. Giữ trực tiếp tại nguồn cuối

Mỗi bản ghi giữ trỏ vào một dòng hoặc phần nhu cầu và một nguồn có thể tính số khả dụng độc lập. Ví dụ L1 có H1 giữ hai chiếc ở kho Bắc, H2 giữ một chiếc ở kho Nam.

Ưu điểm là biết ngay mỗi nguồn bị chặn bao nhiêu. Đổi kho cần một nghiệp vụ chuyển rõ ràng. Mô hình phù hợp khi nguồn giao được quyết định sớm và người bán không muốn hứa trước khi có phương án lấy hàng khả thi.

### 3.2. Cam kết cấp cha và phân bổ cấp con

Một dòng được bảo vệ tổng ba chiếc ở cấp bể nguồn chung, rồi được gán xuống kho hoặc lô sau. Khi đó phải xác định rõ bản ghi cha là **nhu cầu/cam kết tổng** hay là một quyền độc lập cũng trừ nguồn.

Ví dụ:

```text
Cam kết cho L1: 3 chiếc
  Chưa gán kho cụ thể: 1 chiếc
  Đã gán kho Bắc: 2 chiếc
    Lô B01: 1 chiếc
    Lô B02: 1 chiếc
```

Ba chiếc được biểu diễn ở nhiều cấp, nhưng vẫn chỉ bảo vệ một nhu cầu ba chiếc. Quan hệ đúng của ví dụ là:

```text
3 cam kết cấp cha = 1 chưa gán + 2 đã gán
2 đã gán kho Bắc = 1 lô B01 + 1 lô B02
```

Các cấp mô tả cùng quyền phải có quy tắc tổng hợp riêng. Không cộng các số của cấp cha, phần chưa gán, cấp kho và cấp lô như những quyền độc lập để trừ tồn. Tương tự, phần giữ “chưa gán” vẫn phải làm giảm nguồn còn có thể hứa ở phạm vi bể nguồn cha; không được coi nó là nhu cầu miễn phí chỉ vì chưa chọn kho.

Nếu nguồn cha không có cơ chế bảo vệ lượng chung và bảo đảm phương án thực hiện, một bản ghi “đã giữ cấp hệ thống” có thể chỉ là một lời hứa không có hàng bảo đảm. Cần gọi đúng là nhu cầu chờ phân bổ và không trình bày cho khách như giữ chắc chắn.

### 3.3. Xác định một lớp dùng để tính ảnh hưởng tồn

Đặc tả phải nêu rõ ở từng phạm vi:

- Lớp nào đang là quyền giữ có hiệu lực dùng để tính lượng còn có thể nhận.
- Lớp nào là chi tiết phân rã hoặc chỉ dẫn lấy hàng của cùng quyền.
- Phần chưa gán được bảo vệ ở đâu và có chồng với các phần đã gán không.
- Quy tắc chuyển lớp khi việc chọn kho hoặc lô trở nên chắc chắn hơn.

Có thể kiểm tra thiết kế bằng câu hỏi: “Nếu thêm thông tin lô cho một quyền đã giữ một chiếc, lượng khả dụng toàn mạng có giảm thêm một chiếc không?”. Nếu câu trả lời là có dù không có nhu cầu mới, mô hình rất có thể đang đếm kép.

## 4. Định nghĩa các số lượng và bất biến trước khi đặt tên trạng thái

### 4.1. Sổ nhu cầu theo dòng

Trong mô hình của bài, một đơn vị đã hủy trước xuất không đồng thời được tính là một đơn vị đã xuất hợp lệ. Với cùng một phiên bản cam kết của dòng:

```text
Q_chấp_nhận = Q_hủy_trước_xuất + Q_đã_xuất_hợp_lệ + Q_còn_phải_xuất
Q_còn_phải_xuất = Q_có_quyền_giữ_hiệu_lực + Q_chưa_được_bảo_đảm
```

Như vậy, một dòng đã chấp nhận ba chiếc, hủy một và xuất một thì còn phải xuất một. Nếu quyền giữ cuối bị cách ly mà chưa có nguồn thay thế, dòng vẫn còn nghĩa vụ một chiếc, nhưng phần chưa được bảo đảm tăng một. Không sửa số lượng đặt xuống hai để làm mất dấu thiếu nguồn.

`Q_đã_xuất_hợp_lệ` là số lũy kế theo chứng từ nguồn của phạm vi đang xét. Hàng đã xuất rồi bị thu hồi hoặc quay về là luồng hàng riêng, không xóa giao dịch xuất ban đầu. Trường hợp phát hiện xuất sau khi quyết định hủy đã có hiệu lực phải vào ngoại lệ đối soát, không ép nó thành một nhánh bình thường của phương trình trên.

### 4.2. Sổ quyền giữ

Với một quyền giữ gốc, các lượng giảm hiệu lực cần tách nhau theo nguyên nhân:

```text
Q_cấp_ban_đầu
  = Q_còn_giữ
  + Q_đã_dùng_để_xuất
  + Q_đã_nhả
  + Q_đã_chuyển_ra
```

Mọi số đều không âm. Các phần đã dùng, đã nhả và đã chuyển ra phải là những phần loại trừ nhau của quyền đó; một chiếc không thể vừa được nhả cho bán lại vừa được dùng để xuất trong cùng quyết định.

Khi chuyển một chiếc sang quyền mới, quyền nguồn ghi chuyển ra một và quyền đích ghi nhận nguồn chuyển đến một. Báo cáo “tổng quyền đang hoạt động” dùng số còn giữ ở thời điểm xem, không cộng toàn bộ lịch sử cấp mới.

Nếu hệ thống cho tăng quyền giữ hiện tại, có thể dùng `Q_cấp_lũy_kế` thay cho `Q_cấp_ban_đầu`, nhưng phải giữ lịch sử tăng hợp lệ, nguyên nhân và danh tính thao tác. Không cộng thêm mỗi lần nhận lại cùng yêu cầu.

### 4.3. Sổ nguồn vật lý và lượng khả dụng

Giả sử nguồn đang xét có:

- `S`: số thực tế còn ở kho và đạt điều kiện bán trước khi trừ giữ.
- `R`: tổng lượng quyền giữ có hiệu lực, không đếm cha/con hai lần.
- `B`: mức bảo vệ khác chưa nằm trong R, chẳng hạn dự phòng vận hành.

Khi các tập không chồng lấn và mô hình nhận đơn chỉ dùng hàng hiện có:

```text
Khả_dụng_để_hứa = S − R − B
```

Số âm phải được thấy như một sai lệch hoặc thiếu bảo đảm, không dùng hàm ép về 0 để che mất nghĩa vụ đã hứa. Màn hình bán có thể hiển thị 0 nhận thêm, nhưng báo cáo vận hành vẫn cần thấy chênh lệch âm và phạm vi bị ảnh hưởng.

Ví dụ S = 10, R = 3, B = 1 thì còn nhận thêm 6. Khi dùng hai chiếc đang giữ để xuất, S giảm hai và R giảm hai:

```text
Trước xuất: 10 − 3 − 1 = 6
Sau xuất:    8 − 1 − 1 = 6
```

Xuất đúng phần đã giữ không làm khả dụng tăng hai và cũng không giảm thêm hai. Đây là phép đối chiếu quan trọng để phát hiện nhả giữ nhưng quên xuất, hoặc xuất rồi lại trừ khả dụng lần nữa.

Hàng tương lai, hạn mức kênh và nguồn dùng chung cần phương trình riêng, nhưng vẫn phải giữ nguyên ý nghĩa của từng số. Không lấy một số “tồn ròng” đã trừ giữ rồi trừ R thêm lần nữa.

## 5. Hợp đồng dữ liệu tối thiểu cho một quyền giữ

Một bản ghi đủ để vận hành phải cho phép truy từ dòng đơn sang nguồn và từ một nguồn bị chặn sang nhu cầu sở hữu nó.

| Nhóm thông tin | Dữ liệu cần xác định | Mục đích kiểm chứng |
| :--- | :--- | :--- |
| Danh tính quyền | Mã quyền giữ, loại và phạm vi chủ sở hữu | Không nhầm hai quyền độc lập có cùng số lượng |
| Nhu cầu được bảo vệ | Mã đơn hoặc ý định mua, mã dòng, phần số lượng, phiên bản cam kết | Biết giữ cho đúng nhu cầu còn hiệu lực |
| Hàng và đơn vị | Biến thể, đơn vị cơ sở, tỷ lệ quy đổi khi có | Tránh giữ nhầm cỡ hoặc nhầm hộp với chiếc |
| Nguồn chuẩn | Bể nguồn, kho, chất lượng, lô/đợt khi áp dụng | Tính đúng tập hàng đang cạnh tranh |
| Quan hệ cha/con | Quyền gốc, phần phân bổ, lượng chưa gán, lớp trừ nguồn | Không trừ lặp khi bổ sung chi tiết |
| Lượng | Cấp, còn giữ, đã dùng, đã nhả, chuyển ra | Tái dựng được phương trình bảo toàn |
| Hiệu lực | Thời điểm bắt đầu, hạn giữ, chính sách gia hạn hoặc không có hạn tự động | Biết quyền có còn bảo vệ lời hứa không |
| Căn cứ quyết định | Loại thao tác, người/nguồn có thẩm quyền, phiên bản đã kiểm tra | Giải thích vì sao được cấp hoặc thay đổi |
| Chống lặp | Danh tính thao tác và dữ kiện nghiệp vụ tương đương | Cùng một tác động không được ghi hai lần |
| Liên kết kết quả | Chứng từ xuất, quyết định hủy, chuyển nguồn, hết hạn | Phân biệt đã đề nghị với đã áp dụng |
| Ngoại lệ | Thiếu nguồn, nguồn bị chặn, kết quả chưa rõ, người phụ trách | Không làm mất nghĩa vụ khi quyền không còn bảo đảm |

Mã quyền giữ không phải khóa truy cập. Người biết mã không mặc nhiên được xem địa chỉ, giá hoặc chuyển hàng của đơn. Quyền tra cứu và thao tác phải kiểm tra chủ thể, cửa hàng, kho, phạm vi dòng và trạng thái nghiệp vụ.

Một bản chiếu đọc cho vận hành có thể cô đọng như sau, không phải lệnh tích hợp hay schema bắt buộc cho mọi hệ thống:

```json
{
  "reservationId": "H-2202-B",
  "orderId": "O-2202",
  "lineId": "L1",
  "demandPartId": "P1",
  "commitmentVersion": 1,
  "sku": "AO-M-DEN",
  "unit": "piece",
  "source": {
    "poolId": "BAC-SALEABLE",
    "warehouseId": "BAC",
    "quality": "SALEABLE",
    "lotId": null
  },
  "quantityGranted": 2,
  "quantityActive": 2,
  "quantityConsumed": 0,
  "quantityReleased": 0,
  "quantityTransferredOut": 0,
  "state": "ACTIVE",
  "countsAgainstSource": true,
  "parentCommitmentId": "C-2202-L1",
  "lastDecisionId": "D-ACCEPT-2202"
}
```

Nếu lô chưa được xác định, `lotId` rỗng phải là một trạng thái được phép của thiết kế, không phải lỗi tự điền lô đầu tiên. Quan hệ `parentCommitmentId` cũng không có nghĩa bản cha được trừ nguồn lần nữa.

## 6. Thiết kế vòng đời theo phần lượng, không dùng một nhãn cho cả quyền

Một quyền cấp ba chiếc có thể đã xuất một, nhả một và còn giữ một. Ép toàn quyền thành `USED` hoặc `RELEASED` sẽ che phần còn lại. Có thể giữ nhãn tổng hợp để tra cứu nhanh, nhưng các lượng và chứng từ mới là căn cứ.

| Thao tác | Điều kiện quyết định | Tác động lượng | Bằng chứng cần giữ |
| :--- | :--- | :--- | :--- |
| Cấp giữ | Nhu cầu hợp lệ, nguồn đủ điều kiện, còn lượng để cấp | Tăng R đúng lượng cấp; tăng lượng được bảo đảm của nhu cầu | Quyết định cấp và bản nhu cầu liên quan |
| Tăng giữ | Nhu cầu tăng đã được chấp nhận, nguồn còn đủ | Tăng quyền hoặc tạo phần quyền mới, không sửa mất lịch sử | Phiên bản thay đổi và phần tăng |
| Nhả do hủy | Quyết định hủy đã có hiệu lực cho phần chưa dùng | Giảm R; giảm nghĩa vụ chưa xuất theo phần hủy | Quyết định hủy, quyền và lượng nhả |
| Nhả do hết hạn | Hạn và chính sách áp dụng, chưa có quyết định thắng giữ tiếp | Giảm R; cập nhật trạng thái nhu cầu/cam kết theo mô hình | Quyết định hết hạn và kết quả phân xử |
| Dùng để xuất | Có chứng từ xuất hợp lệ trên đúng phần giữ | Giảm R và S cùng lượng, tăng đã dùng | Dòng xuất liên kết quyền nguồn |
| Chuyển nguồn | Nguồn mới hợp lệ, xác định quyền cũ và quyền mới | Giảm giữ nguồn cũ, tăng giữ nguồn mới đúng phạm vi | Quan hệ thay thế/chuyển, kết quả trọn vẹn hoặc ngoại lệ |
| Gia hạn | Chính sách cho phép và quyết định trước cửa hết hạn hiệu lực | Đổi thời hạn có lưu phiên, không tạo thêm lượng | Yêu cầu gia hạn và hạn mới được duyệt |
| Chặn do chất lượng | Nguồn không còn đáp ứng nhưng nghĩa vụ có thể còn | Gỡ khỏi nguồn đủ điều kiện hoặc đánh dấu quyền thiếu bảo đảm theo mô hình | Quyết định chất lượng và nhu cầu bị ảnh hưởng |

**Chờ xử lý** không đồng nghĩa đã áp dụng. Yêu cầu nhả đang chờ không làm tăng nguồn bán ngay; yêu cầu chuyển đang chờ không chứng minh kho mới đã bảo vệ đủ hàng.

Nếu cho phép bán khi một tác động giữ chưa rõ kết quả, phải có giới hạn và chính sách rủi ro rõ ràng. Không dùng sự thiếu thông tin làm bằng chứng rằng nguồn đang rảnh.

Sơ đồ dưới đây nối quyết định cấp với các cách một phần quyền thay đổi sau đó. Các nhánh xuất, nhả và chuyển áp dụng cho **phần lượng được chọn**, không mặc nhiên kết thúc toàn quyền.

```mermaid
flowchart TD
    A["Nhu cầu theo dòng và phần số lượng"] --> B{"Nhu cầu hợp lệ và còn lượng cần bảo đảm?"}
    B -- "Không" --> X["Từ chối và giữ căn cứ quyết định"]
    B -- "Có" --> C{"Nguồn hợp lệ, đúng lớp và thắng phân xử?"}
    C -- "Không" --> U["Thể hiện phần chưa được bảo đảm"]
    C -- "Có" --> D["Cấp đúng lượng theo quyết định hiệu lực"]
    D --> E["Quyền hiệu lực gắn nhu cầu và nguồn"]
    E -- "Chọn thêm lô" --> L["Phân rã cùng quyền, không cộng lượng mới"]
    L --> E
    E -- "Xuất hợp lệ" --> F["Giảm S và R, tăng lượng đã dùng"]
    E -- "Hủy hoặc hết hạn thắng" --> G["Giảm R theo phần được nhả, không tăng S"]
    E -- "Đổi nguồn" --> H{"Kết quả nguồn cũ và mới đã xác minh?"}
    H -- "Đủ căn cứ chuyển" --> I["Liên kết chuyển ra và quyền đích"]
    H -- "Chưa rõ" --> J["Giữ ngoại lệ, chặn xuất trùng và đối chiếu"]
    F --> K["Đọc lại sổ dòng, quyền và nguồn"]
    G --> K
    I --> K
    U --> K
    J --> K
```

Sơ đồ không giả định chuyển giữa hai kho là nguyên tử. Khi một bên đã áp dụng còn bên kia chưa rõ, đầu ra là hồ sơ có trách nhiệm đối chiếu và phần bảo đảm được xác nhận, không phải một nhãn “đã chuyển” suy từ việc đã gửi yêu cầu. Cùng thao tác gửi lại phải khôi phục kết quả cũ trước khi xét tác động mới.

## 7. Chia nguồn, đổi nguồn và chọn lô mà không tạo hoặc mất quyền

### 7.1. Chia một dòng giữa hai kho

L1 cần ba chiếc; kho Bắc còn giữ được hai, kho Nam giữ được một. Nếu chính sách cho phép chia dòng, sản phẩm bàn giao cần thể hiện:

| Phần | Nhu cầu | Nguồn | Lượng | Tính vào nghĩa vụ L1 | Tính vào R nguồn |
| :--- | :--- | :--- | ---: | ---: | ---: |
| P1/H1 | L1 | Bắc | 2 | 2 | Bắc +2 |
| P2/H2 | L1 | Nam | 1 | 1 | Nam +1 |
| C-L1 | Tổng hợp L1 | Toàn mạng | 3 | Chỉ là tổng của hai phần | Không cộng thêm 3 |

Nếu chính sách không cho chia một dòng, không được dùng tổng hai kho để báo đủ ba. Khả thi thực hiện là điều kiện trước ưu tiên chọn kho rẻ nhất hoặc gần nhất.

### 7.2. Chuyển một chiếc từ Bắc sang Nam

Giả sử H1 đang giữ hai ở Bắc; cần chuyển một sang Nam. Có hai cách vận hành, phải chọn rõ:

- **Thay thế bảo đảm trọn vẹn:** xác lập được một quyết định chuyển có điều kiện sao cho kết quả cuối chỉ có một chiếc quyền có hiệu lực cho phần nhu cầu. Nếu không đủ Nam, H1 không bị giảm.
- **Quy trình nhiều bước có trung gian:** có trạng thái đang chuyển, nguồn được bảo vệ tạm và một cơ chế xác nhận/bù theo bằng chứng. Trong khoảng trung gian có thể cần chặn bán thận trọng ở hai nguồn, nhưng lượng bảo vệ tạm đó không được ghi thành hai chiếc nhu cầu hoặc hai quyền giao cho khách.

Không tuyên bố mọi hệ thống có thể chuyển nguyên tử giữa hai kho độc lập. Điều BA cần chốt là kết quả quan sát được, trạng thái chưa rõ, trần thời gian xử lý và trách nhiệm khi chỉ một bên đã áp dụng.

Trường hợp cấp Nam thành công nhưng nhả Bắc chưa rõ phải giữ dấu vết, ngăn hai kho cùng xuất cùng phần nhu cầu và tiếp tục đối chiếu. Trường hợp nhả Bắc thành công nhưng cấp Nam thất bại phải chỉ rõ phần nhu cầu đang thiếu bảo đảm, không tiếp tục báo “đã giữ đủ”.

### 7.3. Chọn lô là phân rã hay là quyền mới?

Nếu H1 đã giữ hai chiếc trên nguồn Bắc đủ điều kiện, việc chọn một ở lô B01 và một ở B02 có thể chỉ là phân bổ chi tiết của H1. Khi ấy:

```text
H1 còn giữ 2 = B01 phân bổ 1 + B02 phân bổ 1
R_Bắc không tăng chỉ vì đã biết lô
```

Nếu dùng quyền giữ độc lập ở lô thay cho quyền cấp kho, phải có quy tắc chuyển lớp tương ứng: hai chiếc quyền cấp kho hết vai trò trừ tồn khi hai chiếc quyền cấp lô có hiệu lực, không để cả hai lớp cùng trừ nguồn tổng.

Khi một lô bị cách ly sau khi đã giữ, hệ thống không được âm thầm chuyển sang lô khác không đáp ứng hạn dùng khách đã chọn. Cần tìm nguồn thay hợp lệ; nếu không có, giữ nghĩa vụ thiếu bảo đảm và đưa ra phương án được phép như chờ, thay thế có đồng ý hoặc hủy đúng phần.

## 8. Ví dụ hoàn chỉnh: một dòng lấy hai kho, hủy một phần rồi trả một món đã giao

### 8.1. Chính sách và dữ kiện đầu vào

Tất cả mã và số dưới đây là dữ liệu giả định của bài:

- O-2202 được chấp nhận toàn bộ sau khi giữ đủ hàng và đủ quyền dùng ưu đãi.
- Cho phép tách dòng áo giữa hai kho; khách chấp nhận hai kiện, tổng phí giao chỉ một lần.
- L1: ba áo AO-M-DEN, giá 200.000 đồng/chiếc; L2: một bình BINH-500, giá 400.000 đồng.
- Giảm cấp đơn 100.000 đồng phân bổ theo giá trước giảm: L1 nhận 60.000, L2 nhận 40.000. Mỗi áo thực trả 180.000; bình thực trả 360.000.
- Phí giao 30.000 đồng; thu qua thẻ thành công 930.000 đồng. Không có thuế cộng riêng trong ca.
- Cho hủy phần chưa xuất; hủy không xét lại ưu đãi của phần còn lại. Trả hàng được duyệt dùng phân bổ gốc; phí giao không hoàn trong ca.
- Hàng trả chỉ trở lại nguồn bán khi đã nhận và kiểm tra đạt. Kết quả hoàn tiền không thay thế kiểm tra hàng.
- Không có dự phòng B trong bảng nguồn để thấy riêng tác động giữ.

Trước khi cấp giữ:

| Nguồn | Hàng đạt điều kiện S | Giữ R | Khả dụng S − R |
| :--- | ---: | ---: | ---: |
| Áo / Bắc | 5 | 0 | 5 |
| Áo / Nam | 2 | 0 | 2 |
| Bình / Nam | 1 | 0 | 1 |

### 8.2. Cấp đúng ba quyền nguồn cho hai dòng

| Quyền | Dòng/phần | Nguồn | Lượng cấp | Còn giữ | Vai trò |
| :--- | :--- | :--- | ---: | ---: | :--- |
| H-A-B | L1/P1 | Áo / Bắc | 2 | 2 | Bảo vệ hai áo sẽ giao từ Bắc |
| H-A-N | L1/P2 | Áo / Nam | 1 | 1 | Bảo vệ một áo sẽ giao từ Nam |
| H-B-N | L2/P3 | Bình / Nam | 1 | 1 | Bảo vệ bình cuối |

Sau cấp, khả dụng lần lượt là 3 áo Bắc, 1 áo Nam, 0 bình Nam. Tổng nghĩa vụ L1 là ba áo, được bảo đảm bởi hai cộng một; L2 là một bình, được bảo đảm bởi H-B-N. Bản tổng hợp đầu đơn có thể nói giữ bốn đơn vị, nhưng không dùng số bốn thay cho bảng này.

Khách khác cùng lúc muốn bình cuối chỉ được cấp nếu quyết định cạnh tranh cho thấy nguồn còn một sau khi xét các quyền có hiệu lực. Khi H-B-N đã thắng, yêu cầu còn lại không được tạo thêm quyền bình chỉ vì màn hình trước đó cũng hiển thị một.

### 8.3. Kiện F1 từ Bắc xuất hai áo

Chứng từ X-B-01 liên kết H-A-B, lượng hai. Cả S và R của nguồn áo Bắc cùng giảm hai. H-A-B hết lượng còn giữ, có lượng đã dùng hai; lịch sử cấp vẫn là hai.

| Nguồn | S sau F1 | R sau F1 | Khả dụng |
| :--- | ---: | ---: | ---: |
| Áo / Bắc | 3 | 0 | 3 |
| Áo / Nam | 2 | 1 | 1 |
| Bình / Nam | 1 | 1 | 0 |

L1 đã xuất hai, còn phải xuất một và đang giữ một tại Nam. Không được đổi L1 thành “đã xuất hết” chỉ vì một quyền của dòng đã dùng hết.

### 8.4. Khách hủy áo còn ở Nam trước khi xuất

Yêu cầu C-01 áp dụng đúng L1/P2, lượng một, dựa trên trạng thái chưa xuất tại điểm quyết định. Khi C-01 được chấp thuận có hiệu lực:

- H-A-N ghi đã nhả một, còn giữ 0; áo Nam vẫn có S = 2, R = 0, khả dụng tăng từ 1 lên 2.
- L1 ghi lượng hủy trước xuất một. Lượng đặt/chấp nhận gốc ba không bị xóa.
- Nghĩa vụ hoàn do hủy là 180.000 đồng, không phải 200.000 và không dựa vào kho nào giữ.
- Gửi lại C-01 cùng nội dung trả lại quyết định cũ; không nhả thêm một áo hoặc lập thêm nghĩa vụ hoàn 180.000.

Nếu kho Nam đã xuất P2 trước cửa quyết định hủy, C-01 không được thành công theo nhánh hủy trước xuất. Cần trả kết quả đã qua mốc, hoặc mở quy trình chặn/thu hồi có kết quả riêng theo chính sách; không giả vờ nhả một chiếc đang ở trên đường.

### 8.5. Kiện F2 từ Nam xuất bình

X-N-01 dùng H-B-N, lượng một. Bình Nam có S = 0, R = 0, khả dụng vẫn 0. Việc dùng quyền giữ không làm xuất hiện một bình mới để bán.

Hồ sơ quyền cuối trước hậu mãi:

| Quyền | Cấp | Đã dùng xuất | Đã nhả | Còn giữ | Chứng từ/căn cứ |
| :--- | ---: | ---: | ---: | ---: | :--- |
| H-A-B | 2 | 2 | 0 | 0 | X-B-01 |
| H-A-N | 1 | 0 | 1 | 0 | C-01 |
| H-B-N | 1 | 1 | 0 | 0 | X-N-01 |

Đối chiếu L1: 3 chấp nhận = 1 hủy + 2 đã xuất + 0 còn phải xuất. Đối chiếu L2: 1 chấp nhận = 0 hủy + 1 đã xuất + 0 còn phải xuất. Không còn quyền giữ gốc đang chặn nguồn.

### 8.6. Khách trả một áo đã giao ở F1

R-01 trỏ về L1 và một đơn vị thuộc chứng từ X-B-01, không trỏ tới áo đã hủy tại P2. Quyền trả còn lại phải kiểm soát theo phần đã giao và chưa dùng quyền trả khác.

Kho Bắc nhận lại một áo. Trước kiểm tra, áo này nằm trong phần chờ kiểm tra, chưa được cộng vào S đạt điều kiện bán. Khi kiểm tra đạt theo chính sách, S áo Bắc tăng từ 3 lên 4. Không mở lại H-A-B; đó là quyền đã dùng cho lần giao gốc, không phải quyền giữ hàng trả.

Nếu áo bị hỏng, nguồn đủ điều kiện bán ở Bắc vẫn là 3 dù đã nhận vật lý thêm một. Chính sách có thể vẫn hoàn 180.000, nhưng quyết định hoàn không biến áo hỏng thành áo bán được.

Đối chiếu tiền khi hai khoản hoàn đều thành công:

| Thành phần | Số tiền |
| :--- | ---: |
| Đã thu gốc | 930.000 |
| Hoàn do hủy P2 | 180.000 |
| Hoàn do trả một áo thuộc F1 | 180.000 |
| Thu ròng | 570.000 |
| Một áo khách giữ | 180.000 |
| Bình khách giữ | 360.000 |
| Phí giao giữ lại | 30.000 |

570.000 = 180.000 + 360.000 + 30.000. Tiền hoàn chỉ một lần cho mỗi quyền được duyệt; nếu thông báo hoàn lặp, tổng hoàn vẫn 360.000. Lịch sử giao áo vẫn là hai, nhận trả một, khách giữ một; không sửa lịch sử xuất thành một để “khớp” khách giữ.

### 8.7. Bộ đầu ra cần bàn giao

Từ ca trên, người phân tích cần bàn giao được các bảng chứ không chỉ mô tả bằng lời:

1. Bảng nhu cầu L1/P1/P2 và L2/P3, kèm phiên bản cam kết và quy tắc chia nguồn.
2. Bảng quyền giữ với phương trình cấp = còn giữ + dùng + nhả + chuyển ra.
3. Bảng tác động từng nguồn qua cấp, xuất, hủy, nhận trả và kiểm tra chất lượng.
4. Quan hệ X-B-01 → R-01 → quyết định kiểm tra và quyết định hoàn, phân biệt hàng với tiền.
5. Các kết quả loại trừ nhau của cạnh tranh hủy–xuất và tranh bình cuối.

Việc tách các bảng là để trả lời những sự thật khác nhau. Có thể trình bày cùng một màn hình, nhưng không dùng một trường trạng thái thay cho toàn bộ các quan hệ đó.

### 8.8. Vì sao chọn cấu trúc này và kiểm chứng đầu ra thế nào?

Bốn lựa chọn thiết kế của O-2202 có tác dụng khác nhau:

1. **Nối quyền với P1/P2 thay vì chỉ với SKU:** cả hai phần cùng là áo nhưng ở hai cửa thực hiện khác nhau. Nhờ vậy C-01 chỉ nhả H-A-N một chiếc, không lấy một chiếc đã xuất ở Bắc để làm nguồn hủy.
2. **Giữ lượng cấp, dùng và nhả riêng:** H-A-B có lịch sử cấp hai và dùng hai; H-A-N cấp một và nhả một. Cùng còn giữ bằng 0 nhưng hai quyền giải thích hai sự kiện khác nhau, nên không thể thay bằng một nhãn “đóng”.
3. **Chọn một lớp trừ nguồn:** bản tổng hợp L1 ba chỉ cộng H-A-B hai và H-A-N một. Nếu thêm tên lô cho hai áo Bắc, đó là chi tiết của cùng quyền trừ khi có nghiệp vụ chuyển lớp rõ ràng; nguồn không bị giảm thêm hai.
4. **Tách nhận trả/chất lượng khỏi quyền gốc và tiền:** R-01 phải truy về X-B-01 để bảo vệ đúng quyền trả; kiểm tra đạt mới tăng S. Khoản hoàn 180.000 dựa trên phân bổ lúc đặt, không phụ thuộc hàng trả về Bắc hay Nam và không tự làm áo hỏng bán được.

Bảng bàn giao cuối giúp người kiểm thử đi từ kết quả về đúng bằng chứng:

| Phạm vi kiểm chứng | Kết quả cuối của nhánh chính | Bằng chứng phải truy được |
| :--- | :--- | :--- |
| Nhu cầu L1 | Chấp nhận 3, hủy 1, xuất 2, còn phải xuất 0 | Phiên cam kết, P1/P2, C-01, X-B-01 |
| Quyền nguồn | H-A-B dùng 2; H-A-N nhả 1; H-B-N dùng 1; cả ba còn giữ 0 | Mã quyền cùng dòng chứng từ tác động; không cộng bản tổng hợp lần nữa |
| Nguồn bán cuối | Áo Bắc 4, áo Nam 2, bình Nam 0; R gốc đều 0 | Chuỗi cấp/xuất/nhả và nhận một áo kiểm tra đạt |
| Hậu mãi | Giao lịch sử hai áo, trả một, khách giữ một | R-01 liên kết một đơn vị X-B-01; không lấy P2 đã hủy làm nguồn trả |
| Tiền | Thu 930.000, hoàn 360.000, thu ròng 570.000 | Hai nghĩa vụ hoàn 180.000 và kết quả giao dịch thành công riêng |

Ba tiêu chí có thể áp dụng trực tiếp cho ca:

- **Cho trước** H-A-N còn giữ một và C-01 đã nhả thành công, **khi** C-01 được gửi lại đúng nội dung, **thì** H-A-N vẫn chỉ nhả một, S áo Nam vẫn hai và nghĩa vụ hoàn do hủy vẫn 180.000, vì đây là cùng một quyết định.
- **Cho trước** hai áo H-A-B đã xuất theo X-B-01, **khi** nhận R-01 một áo nhưng kiểm tra không đạt, **thì** S bán được Bắc vẫn ba, H-A-B vẫn dùng hai và không được mở lại, dù khoản hoàn 180.000 có thể thành công theo chính sách ca.
- **Cho trước** hủy P2 và xuất P2 cạnh tranh, **khi** chốt quyết định có hiệu lực, **thì** chỉ một nhánh bình thường được áp dụng cho cùng chiếc; bằng chứng xuất trái với hủy đã chốt phải mở ngoại lệ, không vừa nhả quyền vừa ghi xuất hợp lệ để ép số cuối cân.

## 9. Cạnh tranh, gửi lại và kết quả chưa rõ

### 9.1. Cấp hai quyền cho chiếc cuối

Điều kiện “nguồn còn đủ” phải được kiểm tra tại lúc quyết định cấp có hiệu lực, trong cùng cơ chế bảo vệ cạnh tranh của nguồn. Hai lần đọc độc lập đều thấy một không cho phép hai quyết định cùng thắng.

Kết quả nghiệm thu quan sát được:

```text
Nguồn bình có 1 chiếc đủ điều kiện.
Hai nhu cầu độc lập cùng xin giữ 1.
Tổng quyền giữ có hiệu lực trên nguồn không vượt 1.
Chỉ nhu cầu thắng được trình bày đã được bảo đảm bằng nguồn đó.
```

Cách triển khai cơ chế cạnh tranh là việc của thiết kế kỹ thuật, nhưng không được hạ tiêu chí thành “thường chỉ tạo một quyền”. Phải kiểm cả lượng, quyền sở hữu và tác động xuống các kênh dùng chung.

### 9.2. Cùng thao tác, cùng dữ kiện

Một yêu cầu giữ cho L1/P1 bị mất phản hồi rồi gửi lại phải liên kết cùng lần cấp gốc. Việc gọi lại không làm lượng cấp từ hai thành bốn. Cần đối chiếu riêng: số quyền, tổng còn giữ, nguồn bị trừ, hạn giữ và kết quả trả cho người yêu cầu.

Không phải mọi thông báo trùng đều có cùng mã thông báo. Cần danh tính tác động nghiệp vụ ở phạm vi phù hợp, ví dụ chứng từ xuất và dòng xuất, để một lần xuất không tiêu thụ quyền hai lần khi đối tác gửi hai thông báo khác nhau về cùng việc.

### 9.3. Cùng mã thao tác nhưng lượng hoặc nguồn đổi

Giữ lại cùng mã mà đổi từ hai áo Bắc thành ba áo Nam không phải lần gửi tương đương. Cần kết quả xung đột rõ ràng, không dùng dữ kiện mới sửa quyền cũ trong im lặng. Thay đổi hợp lệ cần nghiệp vụ tăng/giảm/chuyển riêng với căn cứ và phiên bản thích hợp.

### 9.4. Hết hạn cạnh tranh với chấp nhận hoặc xuất

Một quyền tạm đang hết hạn trong khi việc xác nhận đơn hoặc dùng quyền để xuất diễn ra. Cần đúng một quyết định hiệu lực cho cùng phần lượng:

- Nếu hết hạn thắng, không được xuất dựa trên quyền đã mất; phải xin bảo đảm lại theo điều kiện hiện tại hoặc xử lý tiền đến muộn.
- Nếu chuyển thành quyền phục vụ cam kết hoặc dùng để xuất thắng hợp lệ, tiến trình hết hạn đến sau không được nhả lần nữa.
- Nếu kết quả nguồn chưa rõ, không tự kết luận thất bại rồi cấp một quyền mới độc lập.

Hạn hiển thị ở giao diện giúp khách hành động, nhưng không thay cho trạng thái quyền tại nguồn. Một đồng hồ đếm chưa hết không chứng minh hàng còn được giữ sau quyết định thu hồi có thẩm quyền; ngược lại, tiến trình nhả đến chậm không tự cho phép kéo dài lời hứa với khách.

## 10. Những tình huống cần tách chính sách theo nguồn và loại hàng

### 10.1. Combo dùng chung cấu phần

Một combo C cần hai áo và một bình. Quyền giữ cho một combo phải liên kết nhu cầu bán combo với các quyền cấu phần. Nếu áo bán lẻ và combo dùng cùng một bể áo, không tạo hai nguồn độc lập chỉ vì có hai mã chào bán.

Nhận hai combo cần kiểm đồng thời bốn áo và hai bình theo phương án nguồn được phép. Có đủ bốn áo nhưng chỉ một bình không có nghĩa đã bảo đảm hai combo. Chính sách bán một phần phải được khách chấp nhận, không âm thầm đổi nghĩa vụ.

Khi nhả một combo, chỉ nhả phần cấu phần chưa dùng còn thuộc quyền đó. Không nhả lại chiếc bình đã xuất hoặc tăng tồn thành phẩm giả nếu combo chỉ được lắp khi lấy hàng.

### 10.2. Đặt trước hoặc chờ hàng

Quyền nhận trên một đợt hàng tương lai không đồng nghĩa giữ hàng vật lý hiện tại. Cần mã đợt, lượng nguồn được phép hứa, ngày sẵn sàng, phần đã bảo vệ nhu cầu cũ và quy tắc khi nguồn về thiếu.

Khi hàng thực nhận thay cho nguồn dự kiến, phải có quan hệ chuyển bảo đảm. Không giữ cùng một chiếc cả trên đợt tương lai và kho thực tế rồi cộng thành hai, cũng không xóa quyền cũ trước khi biết nghĩa vụ nào đã được chuyển.

### 10.3. Đổi mã hàng hoặc thay thế

Áo cỡ M không được thay thành cỡ L chỉ vì kho M hết. Nguồn mới có thể đủ về số lượng nhưng không đáp ứng cam kết sản phẩm. Cần phạm vi thay thế cho phép và bằng chứng đồng ý khi chính sách yêu cầu; giá, ưu đãi và quyền hoàn phải được xử lý bằng một thay đổi nghiệp vụ rõ ràng.

### 10.4. Nhiều kênh cùng nhìn một kho

Giữ ở website phải làm giảm lượng mà ứng dụng hoặc nhân viên có thể hứa nếu họ đang dùng cùng nguồn chung. Hạn mức riêng theo kênh có thể thêm giới hạn nhưng không được tạo thêm hàng vật lý. Quyền giữ cần biết đã tiêu thụ hạn mức nào để nhả đúng nơi khi hủy hoặc hết hạn.

### 10.5. Hàng đã lấy ra nhưng chưa bàn giao

Một số kho chuyển từ ô bán sang ô soạn hàng trước khi xuất chính thức. Cần quyết định S được định nghĩa theo kho tổng hay theo vị trí và phần soạn có còn nằm trong S không. Không vừa loại hàng soạn khỏi S đủ điều kiện, vừa giữ R như thể S vẫn bao gồm phần đó mà không điều chỉnh công thức.

Bản chất cần bảo vệ là cùng một chiếc chỉ bị loại khỏi khả năng hứa một lần theo mô hình, và chỉ một phần nhu cầu có quyền dùng nó. Tên “đang soạn”, “đã phân bổ” hay “đã giữ cứng” không tự trả lời câu hỏi này.

## 11. Màn hình và bằng chứng phải giải thích được từng thay đổi lượng

Một màn hình vận hành hữu ích có thể hiển thị theo dòng:

| Phần thông tin | Câu hỏi cần trả lời |
| :--- | :--- |
| Nhu cầu gốc và hiện tại | Khách đã đặt mấy, đã hủy hợp lệ mấy, còn phải xuất mấy? |
| Bảo đảm còn hiệu lực | Phần nào đã giữ và phần nào thiếu nguồn? |
| Chi tiết nguồn | Kho/bể/lô nào chịu quyền giữ, nguồn có còn đủ điều kiện không? |
| Sử dụng và nhả | Bao nhiêu đã xuất từ quyền nào, bao nhiêu đã nhả vì lý do gì? |
| Thay thế | Quyền nào thay quyền nào, chuyển nguồn đã kết thúc hay đang đối chiếu? |
| Hậu mãi | Hàng trả từ lần giao nào, đã nhận và đủ điều kiện bán lại chưa? |
| Tiền liên quan | Hủy/trả tạo quyền hoàn bao nhiêu, đã hoàn hay đang chờ? |
| Cảnh báo | Có quyết định trái nhau, thiếu nguồn hoặc kết quả chưa rõ cần xử lý không? |

Trên màn hình khách, có thể dùng ngôn ngữ đơn giản như “Hai áo đã chuẩn bị từ kho Bắc, một áo đã hủy”. Không cần lộ mã lô hoặc vị trí kho nội bộ. Tuy nhiên, việc đơn giản hóa giao diện không được làm mất các quan hệ cần đối soát ở bên trong.

Lịch sử mỗi thay đổi tối thiểu nên cho biết lượng trước/sau, thao tác nguồn, phạm vi dòng, quyền nguồn/đích, người hoặc hệ thống quyết định và bằng chứng kết quả. Nếu chỉ lưu “nhân viên đã cập nhật số giữ từ 2 xuống 1”, không thể biết đó là xuất, hủy hay chuyển một chiếc.

Sửa sai phải có giao dịch đính chính liên kết bản ghi sai; không xóa lịch sử rồi nhập lại để báo cáo trông cân. Cần phân biệt sửa dữ liệu bị nhập nhầm với một thay đổi nghiệp vụ thật đã tác động tới khách hoặc kho.

## 12. Tiêu chí nghiệm thu theo lượng, nguồn và quyền

Các tiêu chí dưới đây dùng để nghiệm thu đúng bài toán, không chỉ kiểm xem trường `reservationQuantity` có tồn tại.

| Mã | Cho trước và thao tác | Kết quả cần quan sát |
| :--- | :--- | :--- |
| AC01 | L1 đặt ba áo, cho chia Bắc hai/Nam một | Tổng bảo đảm L1 đúng ba, từng nguồn bị giữ đúng phần, không có quyền thứ tư ở đầu dòng |
| AC02 | Đơn có hai dòng cùng SKU nhưng khác ưu đãi | Quyền giữ, lượng hủy và chứng từ xuất truy về đúng dòng, không gộp mất danh tính |
| AC03 | Thêm chi tiết lô cho quyền hai chiếc cấp kho | Khả dụng toàn kho không giảm thêm hai nếu lô chỉ là phân rã cùng quyền |
| AC04 | Hai nhu cầu xin chiếc cuối cùng | Tổng quyền hiệu lực trên nguồn không vượt một và chỉ có một kết quả được bảo đảm |
| AC05 | Cùng yêu cầu giữ hai chiếc gửi lại sau mất phản hồi | Không tăng lượng cấp, lượng giữ, thời hạn hoặc tác động hạn mức ngoài chính sách đã chốt |
| AC06 | Cùng mã thao tác nhưng đổi lượng hoặc kho | Trả xung đột, không sửa quyền cũ hoặc tạo tác động mới âm thầm |
| AC07 | Xuất hai chiếc từ quyền đã giữ hai | S và R cùng giảm hai, khả dụng không tăng hoặc giảm thêm ngoài các biến động khác |
| AC08 | Hủy một phần chưa xuất ở Nam | Chỉ quyền thuộc phần hủy được nhả, S không tăng vì không có hàng mới nhập |
| AC09 | Yêu cầu hủy cạnh tranh với xuất cùng đơn vị | Chỉ một nhánh bình thường hiệu lực; bằng chứng mâu thuẫn đi vào ngoại lệ, không nhả và xuất hai lần |
| AC10 | Chuyển kho thất bại ở một bước | Có kết quả trung gian/ngoại lệ rõ, không cùng cho hai kho xuất và không báo giữ đủ khi thiếu bảo đảm |
| AC11 | Một lô đang giữ bị cách ly | Không tiếp tục tính lô đó đủ điều kiện; giữ nghĩa vụ liên quan và tìm phương án xử lý có căn cứ |
| AC12 | Nhận trả một chiếc đã giao | Không mở lại quyền giữ gốc; chỉ tăng nguồn bán sau điều kiện nhận/kiểm tra đạt |
| AC13 | Hoàn tiền thành công nhưng hàng trả bị hỏng | Tiền được đối chiếu đúng quyền, hàng hỏng không tự trở lại khả dụng |
| AC14 | Quyền tạm hết hạn cạnh tranh với chuyển thành cam kết | Không nhả lại phần quyền đã được quyết định giữ tiếp hợp lệ; tiền đến muộn không tự tạo quyền mới |
| AC15 | Hai kênh hoặc hai tên kho dùng cùng nguồn | Không cộng nguồn trùng, giữ ở một kênh tác động đúng khả năng hứa của bên còn lại |
| AC16 | Thông báo xuất/nhả/hoàn bị gửi lặp | Từng sổ hàng, quyền giữ và tiền chỉ ghi nhận tác động đúng một lần, không chỉ số đơn là một |

Với ca O-2202, bộ kiểm thử còn phải đối chiếu số cuối: L1 hủy một, xuất hai, trả một; L2 xuất một; không còn giữ gốc; áo Bắc bán được bốn nếu hàng trả đạt, áo Nam hai, bình Nam không; thu ròng 570.000 khi hai khoản hoàn thành công.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa theo phạm vi bài |
| :--- | :--- | :--- |
| Chỉ giữ tổng ở đầu đơn | Không biết hủy hay xuất phần nào ở kho nào | Nối lượng về dòng/phần nhu cầu và nguồn chuẩn |
| Dùng SKU làm khóa nhu cầu | Hai dòng cùng mã nhưng khác quyền lợi bị nhập làm một | Giữ danh tính dòng, phiên cam kết và các phân bổ nguồn |
| Cộng giữ cha và giữ con | Nguồn bị trừ nhiều lần, báo hết hàng dù vẫn còn | Chỉ rõ lớp trừ nguồn và phương trình phân rã |
| Coi quyền chưa gán kho là không tốn nguồn | Toàn mạng hứa nhiều hơn có thể thực hiện | Bảo vệ phần chưa gán ở bể nguồn phù hợp hoặc gọi đúng là chờ bảo đảm |
| Dùng quyền để xuất nhưng chỉ giảm S | R còn treo, khả dụng giảm hai lần qua vòng đời | Liên kết chứng từ xuất với quyền và giảm đúng phần R |
| Nhả quyền nhưng đồng thời tăng S | Tạo hàng ảo dù chưa có nhận hàng vật lý | Nhả chỉ giảm R; tăng S cần biến động vật lý đủ điều kiện riêng |
| Đánh dấu toàn quyền đã dùng khi xuất một phần | Phần chưa xuất biến mất hoặc bị bán cho người khác | Giữ lượng còn lại và trạng thái tổng hợp từ các phần |
| Chuyển nguồn bằng ghi đè tên kho | Không biết kho cũ đã nhả chưa, hai kho có thể cùng xuất | Lưu quan hệ chuyển/thay thế, kết quả từng nguồn và cơ chế xử lý dở dang |
| Mất phản hồi thì tạo mã giữ mới | Một nhu cầu giữ nhiều lần, khóa nguồn của người khác | Khôi phục kết quả cùng tác động và đối chiếu từng sổ |
| Hết hạn khóa yêu cầu đồng nghĩa nhả hàng | Mất bảo đảm của đơn đã chấp nhận | Tách hạn nhận diện yêu cầu, hạn giữ tạm và hiệu lực cam kết |
| Hàng trả hoặc hoàn tiền tự mở lại giữ gốc | Sai lịch sử xuất và tăng sai khả dụng | Tách quyền trả, nhận hàng, chất lượng, nguồn bán và tiền hoàn |
| Sửa lượng để ép số cuối không âm | Che thiếu hàng hoặc tác động trùng đã xảy ra | Giữ bằng chứng, mở ngoại lệ và đính chính có căn cứ |

Một triệu chứng quan trọng là số cuối “đúng” nhưng lịch sử từng sai. Ví dụ cùng nhu cầu giữ hai lần rồi nhả một lần có thể còn giữ một như mong muốn, nhưng trong thời gian giữ trùng đã từ chối người mua khác. Nghiệm thu phải kiểm cả chuỗi và cửa quyết định, không chỉ ảnh chụp cuối.

## Bài thực hành

### Bài 1. Một dòng, hai kho và một lần xuất

Nguồn áo Bắc có S = 7, R = 0; Nam có S = 4, R = 0; không có dự phòng. L1 được chấp nhận bốn áo, giữ H1 ba ở Bắc và H2 một ở Nam. Kho Bắc xuất hai từ H1. Khách hủy một chiếc còn giữ ở Bắc; chiếc ở Nam vẫn chờ xuất.

Hãy lập bảng S, R, khả dụng trước giữ, sau giữ, sau xuất và sau hủy; lập bảng lượng cấp/đã dùng/đã nhả/còn giữ của H1, H2. Đối chiếu nghĩa vụ L1 và nêu vì sao số lượng chấp nhận không được sửa từ bốn xuống ba.

<details>
<summary>Tự đối chiếu bài 1</summary>

| Mốc | Bắc S/R/khả dụng | Nam S/R/khả dụng |
| :--- | :--- | :--- |
| Trước giữ | 7 / 0 / 7 | 4 / 0 / 4 |
| Sau giữ | 7 / 3 / 4 | 4 / 1 / 3 |
| Sau xuất hai Bắc | 5 / 1 / 4 | 4 / 1 / 3 |
| Sau hủy một Bắc | 5 / 0 / 5 | 4 / 1 / 3 |

H1 cấp ba = dùng hai + nhả một + còn giữ không. H2 cấp một = còn giữ một. L1 chấp nhận bốn = hủy một + xuất hai + còn phải xuất một; chiếc còn phải xuất được H2 bảo vệ. Hủy không làm hàng vật lý tăng. Giữ số chấp nhận gốc bốn để giải thích quyết định hủy và quyền tiền theo cam kết; số còn hiệu lực là một chỉ tiêu khác.

</details>

### Bài 2. Quyền cấp kho được gán xuống lô

L2 cần ba chai, đã có quyền H3 giữ ba tại kho K trên nguồn bán hợp lệ. H3 sau đó phân rã thành lô A hai chai và lô B một chai. Báo cáo hiện cộng H3 ba, A hai và B một để kết luận R = 6. Lô B sau đó bị cách ly; lô C trong cùng kho có một chai đúng điều kiện thay thế. Không có biến động khác.

Hãy chỉ ra R đúng trước cách ly nếu A/B chỉ là chi tiết của H3; thiết kế cách thể hiện chuyển từ B sang C và điều kiện để vẫn nói L2 được bảo đảm đủ. Nêu kết quả nếu chưa xác định được việc cấp C đã thành công hay chưa.

<details>
<summary>Tự đối chiếu bài 2</summary>

R đúng là ba, không phải sáu: H3 ba = A hai + B một. Chi tiết lô không tạo nhu cầu mới. Khi B không đủ điều kiện, cần bảo vệ nghĩa vụ ba chai nhưng không tiếp tục tuyên bố cả ba đã có nguồn hợp lệ chỉ dựa vào phân bổ cũ.

Bản ghi chuyển liên kết phần một chai ở B với phần thay thế một chai ở C, giữ được lịch sử và kết quả áp dụng. Chỉ nói đủ bảo đảm khi phần C có hiệu lực trên nguồn đủ điều kiện và phần B không còn là quyền cho phép xuất cùng nhu cầu. Nếu chưa rõ kết quả, đánh dấu phần một chai đang đối chiếu/thiếu xác nhận theo mô hình, chặn xuất trùng và tra kết quả cùng tác động; không tự cấp thêm một quyền độc lập rồi cộng thành bốn. Tình trạng chất lượng của B cũng phải được phản ánh trong tập nguồn S, không chỉ sửa nhãn quyền.

</details>

### Bài 3. Hủy một chiếc và trả một chiếc khác

O-X có L1 hai áo giá 300.000 mỗi chiếc và L2 một bình giá 400.000. Giảm 100.000 phân bổ theo giá trước giảm: L1 nhận 60.000, bình nhận 40.000. Phí giao 20.000, thẻ đã thu thành công 920.000. Một áo đã xuất, áo còn lại chưa xuất và đang giữ; bình đã xuất. Khách hủy áo chưa xuất, sau đó trả chiếc áo đã nhận. Chính sách không xét lại ưu đãi và không hoàn phí. Hàng trả bị hỏng, không bán lại, nhưng được duyệt hoàn đủ tiền thực trả của chiếc đó.

Hãy xác định hai liên kết nguồn lượng phải dùng, lượng nhả giữ, lượng tăng nguồn bán và tiền hoàn/thu ròng. Thông báo hoàn do trả đến hai lần thì số cuối ra sao?

<details>
<summary>Tự đối chiếu bài 3</summary>

Mỗi áo thực trả (600.000 − 60.000) / 2 = 270.000. Bình thực trả 360.000; cộng phí 20.000 đúng 920.000. Hủy trỏ tới áo chưa xuất và quyền giữ còn hiệu lực của nó, nhả một, không tăng S. Trả trỏ tới chiếc đã giao và chứng từ xuất nguồn, không dùng chiếc đã hủy làm nguồn quyền trả.

Hoàn hủy 270.000, hoàn trả 270.000, tổng hoàn thành công 540.000; thu ròng 380.000 = bình 360.000 + phí 20.000. Hàng trả hỏng không tăng nguồn bán, dù vật lý đã quay về khu hàng hỏng. Quyền giữ đã dùng không được mở lại. Hai thông báo cho cùng giao dịch hoàn chỉ xác nhận cùng một khoản, nên tổng hoàn vẫn 540.000 và thu ròng vẫn 380.000.

</details>

### Bài 4. Mất phản hồi khi đổi nguồn và tranh sản phẩm cuối

L3 cần một máy M, đang được H4 bảo vệ ở kho Đông. Yêu cầu T-01 chuyển sang kho Tây đã gửi nhưng mất phản hồi. Kho Đông báo nhả H4 thành công; chưa có kết quả chắc chắn từ Tây. Một nhu cầu khác đang xin máy cuối ở Tây. Nhân viên đề xuất tạo T-02 để giữ Tây lần nữa và đánh dấu L3 “đã chuyển xong”.

Hãy bàn giao bảng các khả năng kết quả T-01 và hành động hợp lệ; nêu cách bảo vệ khỏi hai lần xuất hoặc hai quyền giữ cho L3. Viết ba tiêu chí nghiệm thu cho gửi lại, thiếu bảo đảm và cạnh tranh nguồn Tây. Không giả định hệ thống có giao dịch nguyên tử giữa hai kho.

<details>
<summary>Tự đối chiếu bài 4</summary>

| Kết quả được xác minh | Cách thể hiện và xử lý |
| :--- | :--- |
| Tây đã cấp đúng một cho T-01 | Nối quyền Tây với phần thay thế của H4, khôi phục kết quả T-01, không tạo T-02 độc lập |
| Tây từ chối dứt điểm do hết nguồn | L3 còn nghĩa vụ một nhưng thiếu bảo đảm; tìm phương án khác/chờ/hủy có căn cứ, không báo đã chuyển xong |
| Tây vẫn đang xử lý hoặc kết quả chưa rõ | Giữ hồ sơ đối chiếu cùng tác động; không giả định thất bại hoặc hứa chắc; đặt trách nhiệm và thời hạn xử lý theo chính sách |
| Đông báo nhả nhưng có bằng chứng xuất trái với quyết định | Ghi ngoại lệ thực tế, chặn xuất thêm cho cùng phần nhu cầu và đối soát trước khi kết thúc hồ sơ |

Ba tiêu chí mẫu:

- Cho trước T-01 đã cấp Tây nhưng phản hồi mất, khi gửi lại đúng T-01 thì trả quyền Tây cũ; tổng lượng giữ của L3 không tăng.
- Cho trước Đông đã nhả và Tây từ chối có bằng chứng, khi xem L3 thì hiện một nghĩa vụ chưa được bảo đảm, không hiện giữ đủ hoặc tự sửa lượng đặt về không.
- Cho trước Tây chỉ có một chiếc và hai nhu cầu độc lập cạnh tranh, khi phân xử thì tổng quyền có hiệu lực không vượt một; L3 chỉ được báo có nguồn nếu chính nó thắng, không tước quyền hợp lệ của nhu cầu kia.

Không tạo mã T-02 chỉ để vượt qua trạng thái chưa rõ. Giữ lịch sử quan hệ chuyển giúp phát hiện kết quả muộn và bảo đảm hai kho không cùng thực hiện một phần nhu cầu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai dòng cùng SKU vẫn có thể cần hai danh tính nhu cầu khác nhau để giữ và nhả hàng?
2. Thêm thông tin lô cho quyền đã giữ ở cấp kho có luôn phải làm giảm khả dụng thêm một lần không? Cần kiểm tra điều gì?
3. Vì sao xuất từ phần đã giữ làm S và R cùng giảm, còn nhả do hủy chỉ làm R giảm trong mô hình của bài?
4. Nếu quyền cũ đã nhả nhưng quyền thay thế chưa rõ kết quả, còn nghĩa vụ giao hay không và có được báo đã giữ đủ không?
5. Vì sao cùng còn giữ bằng 0 chưa đủ để kết luận hai quyền có lịch sử tương đương?
6. Mã quyền giữ có đủ để cho phép một người đổi nguồn, xem đơn hoặc yêu cầu hoàn tiền không? Vì sao?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. SKU chỉ nhận diện hàng, còn dòng có thể khác giá, điều kiện quà, thời hạn hoặc người nhận. Giữ danh tính dòng và phần số lượng giúp nhả đúng nhu cầu, không dùng việc hủy quà để nhả hàng có trả tiền và không mất căn cứ hoàn của từng dòng.
2. Không. Phải xem lô là chi tiết của cùng quyền hay là quyền mới thay thế lớp cũ. Nếu chỉ là phân rã, tổng chi tiết bằng lượng cha và không trừ nguồn lần nữa; nếu chuyển lớp thì cần chứng minh lớp cũ hết vai trò trừ khi lớp mới có hiệu lực.
3. S của bài còn chứa hàng đang giữ cho tới khi xuất. Xuất làm hàng rời kho và đồng thời dùng quyền, nên S và R cùng giảm đúng phần, khả dụng không tự đổi. Hủy chưa xuất chỉ trả quyền dùng nguồn về bể chung; không có nhận vật lý nên không tăng S.
4. Nghĩa vụ giao còn nếu chưa có thay đổi cam kết hợp lệ. Chưa đủ căn cứ nói đã giữ đủ; cần thể hiện phần thiếu xác nhận/thiếu bảo đảm, khôi phục kết quả cùng tác động và ngăn hai nguồn cùng xuất. Không sửa giảm lượng đặt để xóa nghĩa vụ hoặc cấp thêm mã độc lập vì hết kiên nhẫn.
5. Cùng số dư 0 có thể do đã dùng xuất, nhả khi hủy hoặc chuyển ra nguồn khác. Các nguyên nhân quyết định tồn, quyền giao và khả năng đối soát khác nhau; phải đọc các lượng thành phần và chứng từ, không chỉ nhãn kết thúc.
6. Không. Mã là định danh để truy vết, không phải quyền truy cập hay chứng cứ chủ thể. Mỗi thao tác vẫn cần kiểm chủ thể, phạm vi đơn/kho/dòng, trạng thái hiện tại và quyền quyết định; biết mã không tạo quyền xem dữ liệu hoặc tác động tới hàng và tiền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quyền truy được đúng dòng, phần nhu cầu và phiên cam kết; hai dòng cùng SKU không bị nhập mất quyền lợi.
- [ ] Nguồn có mã chuẩn, đơn vị và điều kiện chất lượng; hai tên kho dùng cùng bể không tạo hai nguồn hàng.
- [ ] Khai báo lớp trừ nguồn và bảo vệ phần chưa gán; tổng cha/con chỉ phân rã cùng nhu cầu, không bị cộng chồng.
- [ ] Đối chiếu từng quyền theo cấp = còn giữ + dùng xuất + nhả + chuyển ra, các phần không âm và không dùng hai lần cùng lượng.
- [ ] Đối chiếu từng dòng giữa lượng chấp nhận, hủy trước xuất, xuất hợp lệ, còn phải xuất và phần chưa được bảo đảm.
- [ ] Thử xuất đúng phần giữ: S và R cùng giảm theo phạm vi đã định nghĩa, không giảm khả dụng lần thứ hai.
- [ ] Thử hủy một phần chưa xuất: nhả đúng quyền và nguồn, không tăng S hoặc nhả phần đã xuất.
- [ ] Chuyển kho/lớp giữ có liên kết nguồn cũ–mới và kết quả từng bước; khi chưa rõ không báo hoàn tất hoặc cho hai kho cùng xuất.
- [ ] Cạnh tranh món cuối, hết hạn và xuất/hủy cho đúng một quyết định hiệu lực trên cùng phần lượng; mâu thuẫn vào ngoại lệ có người xử lý.
- [ ] Gửi lại cùng thao tác không tăng cấp, nhả, xuất, thời hạn hoặc hạn mức; cùng mã khác dữ kiện có kết quả xung đột rõ.
- [ ] Nhận trả trỏ về phần đã giao; chất lượng quyết định nguồn bán, không mở lại quyền gốc hoặc suy tồn từ kết quả hoàn.
- [ ] Hồ sơ O-2202 truy được ba quyền về chứng từ; kiểm đúng 930.000 thu, 360.000 hoàn và 570.000 ròng, kể cả khi thông báo lặp hoặc người xem chỉ có quyền hạn chế.

## Kết luận

Khi phân tích yêu cầu mới, hãy lần theo một đơn vị hàng: nhu cầu nào tạo quyền, nguồn nào bị chặn, sự kiện nào dùng hoặc nhả quyền và chứng từ nào chứng minh kết quả. Nếu không đi được hết chuỗi này, một số giữ đúng ở đầu đơn vẫn chưa phải một thiết kế giữ chỗ đủ dùng.

## Tài liệu tham khảo

1. [Adobe Commerce — Source algorithms and reservations](https://experienceleague.adobe.com/en/docs/commerce-admin/inventory/basics/selection-reservations): Tra cách giữ ở cấp stock và chọn nguồn khi giao, cùng biến động reservation qua vòng đời; dùng để so sánh bảo đảm tổng với phân bổ kho, không mặc định mọi hệ thống có cùng mô hình.
2. [Microsoft Learn — Reservations in Warehouse management](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/reservations-in-warehouse-management): Tra phân cấp giữ theo chiều tồn, thời điểm xác định chi tiết và cách xem khả dụng giữa các cấp; đối chiếu rủi ro cộng cha/con hoặc lấy số không cùng phạm vi.
3. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra phân biệt hàng tại vị trí, phần đã cam kết, phần không được bán và nguồn đang về; không đồng nhất tên trạng thái riêng của nền tảng với S/R/B do bài đã định nghĩa.
