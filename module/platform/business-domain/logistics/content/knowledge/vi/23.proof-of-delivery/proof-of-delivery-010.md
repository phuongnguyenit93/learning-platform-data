# Thực hành xác định đủ điều kiện đóng lần giao từ bộ bằng chứng mẫu

> **Trọng tâm bài học:** Dùng bộ bằng chứng của tám ca độc lập để quyết định một lần giao đã đủ điều kiện đóng hay còn phải chờ. **Nguyên tắc cốt lõi:** Chỉ chốt khi từng kiện, bằng chứng nhận hoặc không giao, trách nhiệm giữ hàng và COD đều được kiểm chứng trong cùng phạm vi; không dùng khai báo hoàn tất để thay cho sự thật còn thiếu.

## Mục tiêu học tập

- Đọc nhật ký quét mã, bằng chứng giao nhận và bảng ghi nhận COD để xác định điều gì đã được chứng minh, điều gì mới chỉ được khai báo.
- Quyết định đóng thành công, đóng giao một phần, đóng không thành công hoặc chưa được đóng, kèm lý do cụ thể.
- Khử trùng sự kiện và biên nhận để không làm tăng số kiện giao hay số tiền thu; kiểm chứng trình tự thực tế thay vì chỉ dựa vào thứ tự máy chủ nhận dữ liệu.
- Chuyển kết luận thành quy tắc kiểm tra và tiêu chí nghiệm thu có thể thử lại bằng chính bộ dữ liệu.
- Phân biệt tác động của quyết định ở cấp kiện, lần giao, vận đơn và đơn hàng; không suy diễn đã nhập kho hoàn hay đã nộp quỹ COD.
- Chỉ định việc tiếp theo và chứng cứ cần có để đánh giá lại từng hồ sơ bị chặn mà không tự tạo hoặc sửa bằng chứng gốc.

## Bối cảnh và phạm vi thực hành

Một lần giao được tài xế bấm “hoàn tất” chưa chắc đã đủ điều kiện đóng trên hệ thống. Ngược lại, một bản ghi đến máy chủ muộn không nhất thiết làm cho bằng chứng trở nên sai. Người phân tích nghiệp vụ phải ghép được kết quả thực tế theo từng kiện với đúng lần giao, đúng người nhận được phép nhận, đúng khoản thu hộ và trách nhiệm giữ hàng còn lại.

Đây là tình huống học tập giả lập cho dịch vụ giao hàng thông thường. Các quy tắc dưới đây là hợp đồng nghiệp vụ của tình huống, không phải quy định áp dụng cho mọi doanh nghiệp. Không có hàng nguy hiểm, không có yêu cầu xác minh giấy tờ tùy thân hay dữ liệu người nhận thật.

## Đơn vị cần ra quyết định

### Không dùng lẫn bốn đối tượng

| Đối tượng | Ý nghĩa trong bài | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Yêu cầu mua bán của khách hàng, có thể phát sinh nhiều kiện và nhiều vận đơn | Đóng một lần giao không đồng nghĩa đơn hàng đã hoàn tất |
| Kiện hàng | Đơn vị có mã riêng để quét, giao và bàn giao trách nhiệm | Giao một kiện không chứng minh đã giao các kiện cùng đơn |
| Vận đơn | Hồ sơ tổ chức vận chuyển cho các kiện thuộc phạm vi vận đơn | Trạng thái vận đơn không thay thế lịch sử từng kiện |
| Lần giao | Một lượt thực hiện việc giao của nhân viên đối với tập kiện được phân công | Một lần giao không thành công vẫn có thể được đóng để lưu kết quả và tổ chức bước tiếp theo |

Trong bộ dữ liệu, mỗi vận đơn chỉ gắn với một đơn hàng riêng và chỉ xuất hiện một lần giao đang xét. Giả định này giúp đọc bài gọn hơn, không phải quy tắc thiết kế bắt buộc. Trong hệ thống thực, cần xét tất cả vận đơn và lần giao liên quan trước khi kết luận ở cấp đơn hàng.

### Đóng lần giao khác với thay đổi hiện thực

“Đóng” nghĩa là chốt một bản tổng kết có thể kiểm tra lại: ai thực hiện, kiện nào đã giao, kiện nào chưa giao, khoản COD nào đã được ghi nhận và hàng chưa giao đang do ai giữ. Nó không phải thao tác làm cho một sự kiện chưa rõ trở thành sự thật.

Ví dụ: đã có bằng chứng hợp lệ cho thấy khách nhận đủ hai kiện nhưng thiếu 10.000 đồng COD thì phải giữ hai sự thật riêng:

- Kết quả giao vật lý: hai kiện đã được người nhận xác nhận.
- Tình trạng đóng lần giao: đang chờ xử lý chênh lệch COD.

Không đổi kiện về “chưa giao” chỉ để né chênh lệch. Cũng không tự đóng thành công để làm đẹp chỉ tiêu giao hàng.

## Hợp đồng nghiệp vụ của tình huống

### Phạm vi và trạng thái

Tất cả thời gian trong bài là ngày 18/06/2026, múi giờ UTC+07:00. Mốc đánh giá chung là **17:00**. Các ca độc lập; không cộng tiền, ghép chứng cứ hoặc bù trừ sai lệch giữa các ca.

Mỗi kiện được giao nguyên kiện, không giao bớt hàng bên trong. Tiền COD đã được phân bổ tới từng kiện trước khi xuất tuyến, không có phí phát sinh, giảm giá hoặc điều chỉnh được phê duyệt. Người nhận có thể nhận một kiện và từ chối kiện còn lại nếu ghi rõ kết quả từng kiện.

Trạng thái làm việc được dùng như sau:

| Trạng thái lần giao | Khi dùng |
|---|---|
| `DANG_THUC_HIEN` | Chưa có bộ kết quả đầy đủ để đề nghị đóng |
| `CHO_DONG_BO` | Thiết bị báo còn dữ liệu liên quan chưa được máy chủ tiếp nhận, kiểm tra và gắn đúng hồ sơ |
| `CHO_XAC_MINH` | Có thiếu sót, sai liên kết, chênh lệch hoặc mâu thuẫn cần xử lý có dấu vết |
| `DA_DONG_THANH_CONG` | Tất cả kiện trong phạm vi đã được nhận, bằng chứng hợp lệ, COD đáp ứng điều kiện |
| `DA_DONG_MOT_PHAN` | Có kiện đã nhận và có kiện không nhận; mọi kiện đều có kết quả, bằng chứng và trách nhiệm tương ứng |
| `DA_DONG_KHONG_THANH_CONG` | Không kiện nào được nhận; lý do, COD và trách nhiệm giữ toàn bộ hàng đã rõ |

`CHO_DONG_BO` và `CHO_XAC_MINH` không phải hai kiểu đóng. Nếu vừa thiếu đồng bộ vừa có mâu thuẫn đã biết, ghi cả hai vấn đề và ưu tiên hàng chờ xác minh; đừng xóa một vấn đề chỉ vì có vấn đề khác.

### Cổng kiểm tra để được đóng

Một hồ sơ chỉ được đóng khi vượt qua đầy đủ các cổng sau:

| Cổng | Nội dung kiểm tra | Dấu hiệu chưa đạt |
|---|---|---|
| G1. Đúng phạm vi | Mã lần giao, vận đơn, kiện và nhân viên được liên kết đúng; danh sách kiện được phân công đã cố định | Chứng cứ ghi mã kiện ngoài lần giao; thiếu kiện khi tổng kết |
| G2. Đủ kết quả từng kiện | Mỗi kiện có một kết quả cuối cùng hợp lệ trong lần giao này | Chỉ quét tới địa chỉ, hoặc có hai kết quả đối nghịch chưa xử lý |
| G3. Đủ bằng chứng cho kết quả | Kiện đã nhận có xác nhận của người được phép nhận; kiện không giao có lý do và dữ kiện tác nghiệp phù hợp | Chỉ có ảnh ở cửa; xác nhận thuộc kiện khác |
| G4. Rõ trách nhiệm hàng còn lại | Kiện không giao được chỉ rõ người đang giữ và bước xử lý tiếp theo | Ghi “hoàn hàng” nhưng chưa biết ai đang giữ |
| G5. COD hợp lệ | Số phải thu theo kiện đã nhận bằng số thu thực tế hợp lệ đã được ghi nhận; không có chênh lệch chưa xử lý | Thu thiếu, ghi nhận trùng, khoản thu còn nằm ở hàng đợi cục bộ |
| G6. Toàn vẹn sự kiện | Khử trùng đúng khóa; sắp xếp và kiểm tra quan hệ sự kiện; chứng cứ bắt buộc đã tới máy chủ và kiểm tra được | Chỉ có thông báo kết thúc từ thiết bị; thiếu tệp hoặc biên nhận tiếp nhận |

Nhật ký quét mã là chứng cứ về một thao tác tại một thời điểm, không tự mang ý nghĩa người nhận đã chấp nhận hàng. Trong bài, `GIAO_DA_KHAI_BAO` là khai báo của tài xế; chỉ được công nhận thành kết quả đã giao sau khi ghép với bằng chứng phù hợp.

### Yêu cầu bằng chứng và quyền riêng tư

Với kiện đã nhận, bộ bằng chứng tối thiểu gồm: mã lần giao; tập mã kiện được nhận; thời điểm; tài xế; xác nhận của người nhận hoặc người đã được ủy quyền; và kết quả kiểm tra liên kết trên máy chủ. Kịch bản dùng mã xác nhận một lần đã được kiểm tra, chỉ lưu mã tham chiếu và kết quả xác minh, không đưa mã bí mật vào bảng thực hành.

Với kiện không giao được, cần mã lý do, thời điểm, kết quả tác nghiệp phù hợp và bản ghi trách nhiệm giữ kiện. Người từ chối không buộc phải cung cấp mã xác nhận nhận hàng. Không dùng việc thiếu xác nhận nhận hàng để ép một ca từ chối hợp lệ thành ca giao thành công.

Ảnh chỉ là bằng chứng bổ trợ trong hợp đồng này. Không yêu cầu chụp khuôn mặt, giấy tờ, nội thất nhà hoặc thông tin không cần thiết. Người học chỉ được dùng các trường mô phỏng đã cung cấp; không tìm dữ liệu cá nhân bên ngoài để “bù” chứng cứ còn thiếu. Hệ thống thật phải phân quyền truy cập, có thời hạn lưu và nhật ký truy cập bằng chứng theo chính sách được phê duyệt.

### Quy tắc COD và đồng bộ

Với một lần giao:

```text
COD_phai_thu = tổng COD đã phân bổ cho các kiện được nhận hợp lệ
COD_thu_hop_le = tổng các khoản thu duy nhất đã được máy chủ ghi nhận hợp lệ
Chenh_lech = COD_thu_hop_le - COD_phai_thu
Dieu_kien_COD = Chenh_lech bằng 0 và không còn khoản thu nghi vấn
```

Không lấy tổng COD của toàn vận đơn khi chỉ một phần kiện được nhận. Không đếm số dòng trên nhật ký để suy số khoản thu. Hai bản truyền cùng mã biên nhận thu, cùng nội dung là một khoản thu. Nếu cùng mã nhưng khác số tiền, đó là mâu thuẫn cần xác minh, không phải trường hợp tự bỏ một dòng tùy ý.

“Máy chủ ghi nhận hợp lệ” trong bài nghĩa là khoản thu của đúng lần giao đã vào sổ thu COD của tuyến với mã biên nhận duy nhất và người có trách nhiệm giữ tiền. Điều kiện này **chưa phải** tài xế đã nộp tiền tại quỹ hoặc tiền đã về tài khoản người bán. Nộp quỹ và đối soát thanh toán là các bước riêng, không được tự kết luận đã hoàn tất từ kết quả bài này.

Nhật ký có hai thời điểm:

- `xay_ra_luc`: thiết bị ghi nhận thời điểm nghiệp vụ.
- `nhan_luc`: máy chủ nhận bản ghi.

Thứ tự nhận dữ liệu không quyết định duy nhất thứ tự nghiệp vụ. Thiết bị có mã nguồn và số thứ tự tăng dần trong cùng lần giao. Trong dữ liệu mẫu, nguồn, số thứ tự và giờ thiết bị đã qua kiểm tra vận hành, không có cảnh báo lệch đồng hồ trừ khi nêu rõ. Đây là dữ kiện của bài, không phải lý do để luôn tin giờ thiết bị trong hệ thống thực.

Khi thiết bị mất kết nối, bản ghi cục bộ chỉ là kết quả chờ tiếp nhận. Máy chủ chỉ đóng sau khi đã nhận đủ danh mục chứng cứ bắt buộc, kiểm tra liên kết và xác nhận không còn bản ghi bắt buộc đang chờ. Một thông điệp “đã kết thúc” đến sớm không thay thế những kiểm tra đó.

## Bộ bằng chứng mẫu

### Danh sách được phân công trước khi ra tuyến

Các mã `KH-*`, `NV-*`, `XN-*` là định danh giả lập. Mỗi `KH-*` là người được phép nhận của ca tương ứng. Tất cả tiền tệ là đồng Việt Nam.

| Lần giao | Đơn hàng / vận đơn | Kiện và COD phân bổ | Tài xế | Người được phép nhận |
|---|---|---|---|---|
| LG-01 | DH-01 / VD-01 | K01-A: 120.000; K01-B: 80.000 | NV-01 | KH-01 |
| LG-02 | DH-02 / VD-02 | K02-A: 150.000; K02-B: 90.000 | NV-02 | KH-02 |
| LG-03 | DH-03 / VD-03 | K03-A: 70.000 | NV-03 | KH-03 |
| LG-04 | DH-04 / VD-04 | K04-A: 100.000 | NV-04 | KH-04 |
| LG-05 | DH-05 / VD-05 | K05-A: 60.000; K05-B: 40.000 | NV-05 | KH-05 |
| LG-06 | DH-06 / VD-06 | K06-A: 180.000 | NV-06 | KH-06 |
| LG-07 | DH-07 / VD-07 | K07-A: 130.000; K07-B: 70.000 | NV-07 | KH-07 |
| LG-08 | DH-08 / VD-08 | K08-A: 90.000 | NV-08 | KH-08 |

Không có dữ kiện về lần giao trước hoặc sau trong tám ca. Chỉ xét lần giao được giao trong bảng.

### Trích nhật ký quét mã và kết quả tác nghiệp

Trong bảng này, một dòng ghi nhiều kiện có nghĩa là cùng thao tác đã lưu rõ từng mã kiện, không phải hệ thống tự suy từ mã vận đơn. Tất cả nguồn gửi đều là thiết bị của tài xế được phân công. Các bản ghi không nêu ngoại lệ đã được tiếp nhận và kiểm tra cơ bản.

| Lần giao | Mã sự kiện | `xay_ra_luc` | `nhan_luc` | Nội dung |
|---|---|---|---|---|
| LG-01 | S01-1 | 09:00 | 09:00 | Đến điểm giao; quét K01-A, K01-B |
| LG-01 | S01-2 | 09:04 | 09:04 | `GIAO_DA_KHAI_BAO` cho K01-A, K01-B |
| LG-01 | S01-3 | 09:06 | 09:06 | Đề nghị đóng; danh mục chứng cứ đầy đủ |
| LG-02 | S02-1 | 09:20 | 09:20 | Đến điểm giao; quét K02-A, K02-B |
| LG-02 | S02-2 | 09:24 | 09:24 | `GIAO_DA_KHAI_BAO` cho K02-A |
| LG-02 | S02-3 | 09:25 | 09:25 | K02-B bị từ chối; lý do `NGUOI_NHAN_TU_CHOI` |
| LG-02 | S02-4 | 09:27 | 09:27 | K02-B còn do NV-02 giữ, gắn túi hoàn TH-02 để mang về điểm khai thác; chưa nhập kho hoàn |
| LG-03 | S03-1 | 10:00 | 10:00 | Đến điểm giao; quét K03-A |
| LG-03 | S03-2 | 10:03 | 10:03 | `GIAO_DA_KHAI_BAO` cho K03-A |
| LG-03 | S03-2 | 10:03 | 10:05 | Gửi lại chính sự kiện trên, nội dung và mã nguồn không đổi |
| LG-04 | S04-21 | 10:10 | 10:10 | Đến điểm giao; số thứ tự thiết bị 21 |
| LG-04 | S04-22 | 10:12 | 10:12 | Khai báo giao K04-A; số thứ tự 22 |
| LG-04 | S04-24 | 10:15 | 10:16 | Thông điệp kết thúc; số thứ tự 24; kê khai cần XN-04 |
| LG-04 | S04-23 | 10:14 | 10:20 | Sự kiện xác nhận nhận K04-A, liên kết XN-04; số thứ tự 23 |
| LG-05 | S05-1 | 11:00 | 11:00 | Đến điểm giao; quét K05-A, K05-B |
| LG-05 | S05-2 | 11:05 | Chưa nhận | Bản xem cục bộ: khai báo giao cả hai kiện |
| LG-05 | S05-3 | 11:07 | 11:30 | Thông điệp kết thúc đã tới; ghi rõ XN-05 và biên nhận T05 còn chờ tải |
| LG-06 | S06-1 | 13:00 | 13:00 | Đến điểm giao; quét K06-A |
| LG-06 | S06-2 | 13:04 | 13:04 | `GIAO_DA_KHAI_BAO` cho K06-A; đính kèm ảnh ở cửa |
| LG-07 | S07-1 | 14:00 | 14:00 | Đến điểm giao; quét K07-A, K07-B |
| LG-07 | S07-2 | 14:05 | 14:05 | `GIAO_DA_KHAI_BAO` cho K07-A, K07-B |
| LG-08 | S08-1 | 15:00 | 15:00 | Đến điểm giao; quét K08-A |
| LG-08 | S08-2 | 15:03 | 15:03 | KH-08 từ chối; lý do `NGUOI_NHAN_TU_CHOI`; có nhật ký trao đổi tại điểm giao, chỉ lưu mã tham chiếu |
| LG-08 | S08-3 | 15:05 | 15:05 | NV-08 tiếp tục giữ K08-A, niêm túi TH-08 để mang về điểm khai thác; chưa bàn giao kho |

LG-02, LG-03, LG-06, LG-07 và LG-08 đều có đề nghị đóng cùng danh mục dữ liệu cần thiết trên máy chủ trước 17:00. Điều này chỉ xác nhận đã nhận đủ các mục mà thiết bị kê khai, không bảo đảm nội dung của từng mục đạt kiểm tra nghiệp vụ.

### Bằng chứng xác nhận và tình trạng tiếp nhận

| Tham chiếu | Lần giao được kê khai | Kiện nằm trong bằng chứng | Nội dung và kết quả kiểm tra tại 17:00 |
|---|---|---|---|
| XN-01 | LG-01 | K01-A, K01-B | KH-01 xác nhận nhận cả hai lúc 09:05; tham chiếu xác minh hợp lệ; máy chủ nhận 09:05 |
| XN-02 | LG-02 | K02-A | KH-02 xác nhận nhận K02-A lúc 09:24; không xác nhận K02-B; máy chủ xác minh hợp lệ |
| XN-03 | LG-03 | K03-A | KH-03 xác nhận nhận lúc 10:04; máy chủ xác minh hợp lệ; chỉ có một xác nhận nhận |
| XN-04 | LG-04 | K04-A | KH-04 xác nhận lúc 10:14; tới máy chủ lúc 10:20; liên kết, nguồn và chuỗi số thứ tự 21–24 được kiểm tra hợp lệ |
| XN-05 | LG-05 | Theo bản xem cục bộ: K05-A, K05-B | Tài xế cho xem màn hình đã nhận xác nhận, nhưng bản chứng cứ chưa tới máy chủ; chưa thể kiểm tra liên kết, tính toàn vẹn và tính duy nhất |
| XN-06 | LG-06 | K06-B | Tệp đã tới máy chủ nhưng mã K06-B không có trong LG-06; không có chứng cứ được chấp nhận khác cho K06-A |
| XN-07 | LG-07 | K07-A, K07-B | KH-07 xác nhận nhận cả hai lúc 14:06; máy chủ xác minh hợp lệ |
| BB-08 | LG-08 | K08-A | Biên bản tác nghiệp không giao được lúc 15:03; lý do khớp S08-2; trách nhiệm và túi hàng khớp S08-3; không có xác nhận nhận hàng |

XN-06 bị từ chối về liên kết, không được tự sửa mã K06-B thành K06-A. Ảnh ở cửa trong LG-06 không thể hiện người được phép nhận chấp nhận K06-A. Không có dữ kiện cho biết K06-A đang ở đâu sau khai báo giao; đây là việc cần xác minh, không phải khoảng trống để người học tự điền.

### Trích sổ thu COD của tuyến

Tất cả khoản đã vào sổ trong bảng có đúng nhân viên chịu trách nhiệm giữ tiền tương ứng với lần giao. Chưa khoản nào trong bài được coi là đã nộp quỹ hoặc chuyển cho người bán.

| Lần giao | Biên nhận / khoản thu | Số tiền khai báo hoặc ghi nhận | Tình trạng tại 17:00 |
|---|---|---:|---|
| LG-01 | T01 | 200.000 | Một khoản thu hợp lệ, đã vào sổ |
| LG-02 | T02 | 150.000 | Một khoản thu hợp lệ, đã vào sổ; không thu cho K02-B |
| LG-03 | T03 | 70.000 | Hai lần truyền cùng mã, cùng số tiền và cùng nội dung; sổ chỉ ghi một khoản |
| LG-04 | T04 | 100.000 | Một khoản thu hợp lệ, đã vào sổ lúc 10:21 |
| LG-05 | T05 | 100.000 | Chỉ có trên màn hình cục bộ; máy chủ chưa tiếp nhận biên nhận, chưa có khoản hợp lệ trong sổ |
| LG-06 | T06 | 180.000 | Một khoản thu hợp lệ, đã vào sổ; không thay thế được xác nhận nhận K06-A |
| LG-07 | T07 | 190.000 | Một khoản thu hợp lệ, đã vào sổ; chưa có điều chỉnh hay khoản thu bổ sung được chấp nhận |
| LG-08 | KT08 | 0 | Bản xác nhận không thu COD của lần giao; không phải biên nhận thu tiền |

## Sản phẩm mẫu: hồ sơ đề xuất đóng một phần LG-02

**Đầu vào và diễn tiến:** LG-02 thuộc DH-02 / VD-02 được phân công giao hai kiện, COD phân bổ K02-A là 150.000 đồng và K02-B là 90.000 đồng. NV-02 đến điểm giao theo S02-1, khai báo nhận K02-A theo S02-2; XN-02 xác minh KH-02 đã nhận đúng kiện này. S02-3 ghi K02-B bị từ chối, S02-4 ghi NV-02 còn giữ kiện trong túi TH-02. T02 là khoản thu duy nhất 150.000 đồng đã vào sổ. Đề nghị đóng và danh mục dữ liệu đã tới máy chủ trước mốc 17:00.

**Đầu ra hoàn chỉnh:** Bản tổng kết đề xuất dưới đây là sản phẩm phân tích từ chứng cứ đã có, không phải một sự kiện bàn giao mới hay một khoản thu mới.

| Trường của bản tổng kết | Giá trị đề xuất tại 17:00 ngày 18/06/2026, UTC+07:00 |
|---|---|
| Phạm vi | LG-02; DH-02 / VD-02; NV-02; tập phân công cố định K02-A, K02-B |
| Kết quả K02-A | Đã nhận hợp lệ bởi KH-02; căn cứ S02-2 và XN-02 |
| Kết quả K02-B | Không giao được, lý do NGUOI_NHAN_TU_CHOI; căn cứ S02-3 |
| Trách nhiệm K02-B | NV-02 còn giữ, túi TH-02; căn cứ S02-4; chưa có bàn giao kho |
| COD phải thu | 150.000 đồng, chỉ tính K02-A |
| COD thu hợp lệ | 150.000 đồng, biên nhận duy nhất T02; NV-02 chịu trách nhiệm tiền |
| Chênh lệch | 150.000 − 150.000 = 0 đồng |
| G1–G3 | Đạt: đúng phạm vi, đủ kết quả hai kiện, chứng cứ tương ứng hợp lệ |
| G4–G6 | Đạt: có người giữ phần chưa giao, COD khớp, dữ liệu bắt buộc đã tiếp nhận và kiểm tra |
| Quyết định đề xuất | Cho đóng DA_DONG_MOT_PHAN; lý do nghiệp vụ GIAO_MOT_PHAN_DU_DIEU_KIEN |
| Việc tiếp theo với hàng | NV-02 mang K02-B về điểm khai thác theo tuyến xử lý được phép; chỉ cập nhật kho đã nhận khi có bàn giao thật và bên nhận |
| Việc tiếp theo với tiền | Tiếp tục quy trình nộp quỹ / đối soát riêng, không đánh dấu đã nộp từ T02 |
| Tác động tối đa lên VD-02 | Phản ánh một kiện đã giao, một kiện bị từ chối còn trên tuyến; không đánh dấu giao đủ hay hoàn tất trả hàng |
| Giới hạn cấp đơn hàng | Không tự kết luận DH-02 hoàn tất vì kết quả lần giao chưa giải quyết toàn bộ vòng đời đơn |

Các điểm thiết kế cần giải thích khi bàn giao:

1. **Kết quả gắn từng kiện:** XN-02 chỉ bao phủ K02-A, nên không thể lan kết quả đã nhận sang K02-B dù cùng vận đơn. Số kiện nhận là một, không phải số dòng quét.
2. **COD phụ thuộc tập kiện nhận hợp lệ:** Thu 150.000 đồng là đủ cho lần giao này; lấy cả 240.000 đồng của vận đơn sẽ tạo thiếu tiền giả và gây yêu cầu thu sai.
3. **Đóng lượt giao không cắt trách nhiệm:** Giữ NV-02 và TH-02 trong bản tổng kết giúp theo dõi K02-B sau khi đóng. Mã túi không thay sự kiện kho tiếp nhận.
4. **Hai sổ kết quả độc lập nhưng cùng kiểm tra:** Bằng chứng nhận hàng và sổ thu phải cùng vượt cổng; T02 không xác nhận hàng đã giao và XN-02 không xác nhận tiền đã nộp quỹ.

**Nhánh ngoại lệ độc lập để kiểm thử, không đổi dữ kiện gốc LG-02:** Nếu không có S02-4 và không có bản ghi hợp lệ khác xác định người giữ K02-B, G4 chưa đạt. Vẫn giữ kết quả nhận K02-A và khoản thu T02, nhưng chưa đóng; đề xuất CHO_XAC_MINH với lý do THIEU_TRACH_NHIEM_HANG_CON_LAI. Điều phối phải xác minh người giữ và ghi nhận trách nhiệm từ nguồn được phép trước khi đánh giá lại. Không điền NV-02 bằng suy đoán, không tạo sự kiện kho đã nhận.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Coi quét đến địa chỉ hoặc GIAO_DA_KHAI_BAO là đã nhận | Nhầm thao tác của tài xế với xác nhận của người nhận; có thể đóng khi hàng chưa được chứng minh đã giao | Chỉ chuyển kết quả nhận sang hợp lệ sau khi ghép đúng chứng cứ. Với LG-06, ảnh ở cửa và T06 không thay XN đúng K06-A |
| Đóng LG-02 như giao đủ vận đơn hoặc bắt thu 240.000 đồng | Tổng hợp ở cấp vận đơn làm mất kết quả riêng của K02-B và tạo thiếu COD giả | Giữ K02-A đã nhận, K02-B từ chối; tính phải thu 150.000 đồng và đóng một phần |
| Đếm hai dòng S03-2 hoặc hai lần truyền T03 thành hai nghiệp vụ | Dùng số bản truyền thay cho khóa sự kiện / biên nhận, làm tăng giả sản lượng và tiền | Cùng khóa, nguồn và nội dung chỉ áp dụng một lần; LG-03 vẫn một kiện và 70.000 đồng; lưu vết bản truyền lặp |
| Sắp LG-04 theo nhan_luc rồi bác bỏ XN-04 vì đến sau kết thúc | Nhầm thứ tự tiếp nhận với thời điểm nghiệp vụ; hoặc đóng sớm khi chứng cứ còn thiếu | Kiểm tra nguồn và chuỗi 21–24; chặn tại 10:16 và 10:20, chỉ đánh giá đủ sau khi T04 vào sổ 10:21 |
| Dùng màn hình ngoại tuyến để công nhận T05 đã vào sổ | Không tách dữ liệu cục bộ khỏi hồ sơ trung tâm; dễ ghi khoản thu trùng hoặc bỏ qua tệp lỗi | Giữ LG-05 chờ đồng bộ, theo dõi S05-2, XN-05, T05; gửi lại giữ định danh và kiểm tra biên nhận máy chủ |
| Tự đổi K06-B thành K06-A trong XN-06 | Cố làm hồ sơ nhất quán bằng sửa dấu vết; che mất sai liên kết và không rõ người giữ hàng | Giữ tệp gốc, mở xác minh; chỉ bổ sung bản ghi có nguồn / người duyệt từ bằng chứng được phép, không dựng xác nhận |
| Sửa T07 thành 200.000 đồng hoặc bù tiền từ LG khác | Trộn giao vật lý với xử lý tài chính; làm sai sổ và mất trách nhiệm khoản thiếu | Giữ hai kiện đã nhận và T07 là 190.000 đồng, ghi thiếu 10.000 đồng; chỉ đánh giá lại khi có khoản bổ sung hợp lệ hoặc điều chỉnh được duyệt |
| Coi TH-08 là đã nhập kho hoàn, hoặc đòi mã nhận hàng cho ca từ chối | Nhầm đóng không thành công với hoàn tất trả hàng; đứt chuỗi bàn giao hoặc tạo xác nhận sai | LG-08 đóng không thành công theo BB-08 và trách nhiệm NV-08; giữ hàng trên tuyến tới bàn giao thật, không buộc giả lập xác nhận nhận |

## Bài thực hành

Tám bài tương ứng tám ca **độc lập** trong bộ bằng chứng mẫu. Thứ tự đi từ hồ sơ đủ, giao một phần, dữ liệu lặp / đến muộn / ngoại tuyến, tới sai liên kết, chênh lệch và tổng hợp nhánh không giao. Không cộng tiền, dùng chéo chứng cứ hoặc lấy kết luận một ca để bù cho ca khác. Các mốc giờ và định danh giữ nguyên ở từng bảng; không cần truy cập hệ thống hay tìm thêm dữ liệu bên ngoài.

### Yêu cầu đầu ra chung cho từng bài

Lập một dòng quyết định tại **17:00** cho đúng ca đang xét, gồm:

1. Kết quả có đủ chứng cứ của từng kiện; phân biệt “đã nhận hợp lệ”, “không giao được” và “chưa đủ căn cứ”.
2. COD phải thu, COD thu hợp lệ và chênh lệch. Nếu chưa xác lập được tập kiện đã nhận thì ghi “chưa xác định đủ căn cứ”, không ép ra số từ khai báo.
3. Cổng G1–G6 nào chưa đạt, nếu có.
4. Cho đóng hay chưa; trạng thái kết luận và lý do cụ thể. Mã lý do trong bài làm là đề xuất đặc tả, không phải mã có sẵn trong nhật ký.
5. Ai cần làm gì tiếp theo; bằng chứng nào làm thay đổi quyết định, không chỉ ghi chung chung “bổ sung chứng cứ”.
6. Tác động tối đa có thể kết luận ở cấp vận đơn; không tự suy toàn đơn hàng đã hoàn tất.

| Lần giao đang xét | Kết quả từng kiện và tham chiếu | COD phải thu / thu hợp lệ / lệch | Cổng chưa đạt | Quyết định và lý do | Việc tiếp theo và giới hạn cấp vận đơn |
|---|---|---|---|---|---|
| Ghi đúng mã của bài | Ghi riêng từng kiện được phân công | Nêu phép tính hoặc lý do chưa xác định | Liệt kê G tương ứng hoặc ghi không có | Trạng thái đề xuất, cho đóng hay chặn | Chủ thể, việc làm và chứng cứ đánh giá lại |

### Bài 1 — Hồ sơ đủ: LG-01

**Đầu vào:** K01-A là 120.000 đồng, K01-B là 80.000 đồng; S01-1–S01-3, XN-01 hợp lệ cho cả hai kiện và T01 duy nhất 200.000 đồng đã vào sổ. **Đầu ra:** Dòng quyết định đủ sáu trường; giải thích vì sao được đóng mà chưa thể kết luận tiền đã nộp quỹ.

### Bài 2 — Giao một phần: LG-02

**Đầu vào:** K02-A là 150.000 đồng được XN-02 xác nhận; K02-B là 90.000 đồng bị từ chối tại S02-3, NV-02 giữ theo S02-4; T02 là 150.000 đồng. **Đầu ra:** Dòng quyết định sáu trường, một quy tắc giao một phần và tiêu chí nghiệm thu nêu số kiện nhận, COD cùng trách nhiệm K02-B. Nêu chứng cứ còn thiếu nếu muốn kết luận kiện đã về kho.

### Bài 3 — Bản truyền trùng: LG-03

**Đầu vào:** K03-A là 70.000 đồng, XN-03 hợp lệ; S03-2 gửi hai lần cùng nguồn / nội dung; T03 truyền hai lần nhưng sổ chỉ có một khoản 70.000 đồng. **Đầu ra:** Dòng quyết định sáu trường, kết quả bộ đếm kiện / lần giao / COD và một quy tắc chống áp dụng lặp có đầu vào, điều kiện, kết quả quan sát được.

### Bài 4 — Nhận sai thứ tự: LG-04

**Đầu vào:** K04-A là 100.000 đồng; chuỗi thiết bị 21–24; kết thúc đến 10:16, XN-04 đến 10:20, T04 vào sổ 10:21. **Đầu ra:** Dòng quyết định tại 17:00 và bảng so sánh thêm tại 10:16, 10:20; một quy tắc xử lý dữ liệu đến muộn với ca nghiệm thu không đóng sớm. Nêu vì sao XN-04 không sai chỉ do đến sau S04-24.

### Bài 5 — Thiếu dữ liệu do ngoại tuyến: LG-05

**Đầu vào:** K05-A là 60.000 đồng, K05-B là 40.000 đồng; S05-2, XN-05 và T05 100.000 đồng chỉ có cục bộ; S05-3 đã tới máy chủ và kê khai các mục còn chờ. **Đầu ra:** Dòng quyết định sáu trường; danh sách chính xác mục cần đồng bộ, bên xử lý và điều kiện đánh giá lại. Phân biệt “chưa có khoản hợp lệ trong sổ” với “chưa thu tiền thực tế”.

### Bài 6 — Bằng chứng sai kiện: LG-06

**Đầu vào:** Phân công K06-A là 180.000 đồng; S06-2 khai báo giao và có ảnh ở cửa; XN-06 lại ghi K06-B; T06 180.000 đồng hợp lệ. Không có dữ kiện xác định người đang giữ K06-A sau khai báo. **Đầu ra:** Dòng quyết định sáu trường và đề xuất xử lý giữ nguyên chứng cứ, không tự đổi mã kiện hay kết luận mất hàng.

### Bài 7 — Lệch COD: LG-07

**Đầu vào:** XN-07 xác nhận K07-A 130.000 đồng và K07-B 70.000 đồng; T07 chỉ 190.000 đồng, chưa có khoản bổ sung hoặc điều chỉnh được duyệt. **Đầu ra:** Dòng quyết định sáu trường, phép tính chênh lệch, một quy tắc chặn COD và ca nghiệm thu giữ nguyên kết quả giao vật lý.

### Bài 8 — Tổng hợp nhánh không giao: LG-08

**Đầu vào:** K08-A là 90.000 đồng bị từ chối; S08-2 và BB-08 ghi lý do, S08-3 ghi NV-08 giữ trong TH-08, KT08 xác nhận không thu. Chưa bàn giao kho. **Đầu ra:** Dòng quyết định sáu trường; giải thích vì sao đóng không thành công không cần xác nhận nhận hàng, không được chuyển sang hoàn tất trả hàng. Viết điều kiện để lần bàn giao tiếp theo cập nhật được trách nhiệm.

Trong các bài 2, 3, 4 và 7, bốn quy tắc cần có đủ đầu vào, điều kiện cho phép / chặn và kết quả có thể quan sát. Bài 5 bổ sung nhánh mất kết nối. Không coi một thông báo màu xanh trên ứng dụng tài xế là bằng chứng duy nhất để nghiệm thu.

## Đáp án gợi ý bài thực hành

<details>
<summary>Xem đáp án đủ tám bài thực hành và căn cứ quyết định</summary>


### Bảng kết luận

Số tiền trong bảng giữ nguyên đơn vị đồng; dấu gạch ngang biểu thị không tính được một chênh lệch có ý nghĩa vì chưa xác định đầy đủ kết quả giao.

| Lần giao | Kết quả theo bằng chứng | COD phải thu / thu hợp lệ / chênh lệch | Quyết định tại 17:00 |
|---|---|---|---|
| LG-01 | K01-A, K01-B đã nhận hợp lệ | 200.000 / 200.000 / 0 | Đóng `DA_DONG_THANH_CONG` |
| LG-02 | K02-A đã nhận; K02-B bị từ chối và còn do NV-02 giữ | 150.000 / 150.000 / 0 | Đóng `DA_DONG_MOT_PHAN` |
| LG-03 | K03-A đã nhận một lần | 70.000 / 70.000 / 0 | Đóng `DA_DONG_THANH_CONG`; khử trùng bản truyền |
| LG-04 | K04-A đã nhận; bằng chứng và COD đã được tiếp nhận đủ | 100.000 / 100.000 / 0 | Đóng `DA_DONG_THANH_CONG` |
| LG-05 | Có khai báo nhận cả hai, chưa có bộ chứng cứ được máy chủ kiểm tra | Chưa xác định đủ căn cứ / 0 đã ghi nhận / — | Chưa đóng, `CHO_DONG_BO` |
| LG-06 | K06-A được khai báo đã giao nhưng chưa có xác nhận nhận đúng kiện | Chưa xác định đủ căn cứ / 180.000 / — | Chưa đóng, `CHO_XAC_MINH` |
| LG-07 | K07-A, K07-B đã nhận hợp lệ | 200.000 / 190.000 / -10.000 | Chưa đóng, `CHO_XAC_MINH` do thiếu COD |
| LG-08 | K08-A không giao được, lý do và trách nhiệm giữ hàng rõ | 0 / 0 / 0 | Đóng `DA_DONG_KHONG_THANH_CONG` |

LG-05 có COD dự kiến theo khai báo là 100.000 đồng, nhưng chưa thể gọi đó là COD phải thu đã được xác lập từ kết quả nhận hợp lệ. Cũng không kết luận “chưa thu tiền”: dữ kiện chỉ cho biết chưa có khoản thu được máy chủ ghi nhận. Cần giữ cả số khai báo cục bộ và tình trạng chưa xác minh thay vì xóa thông tin.

### Đáp án bài 1 — LG-01

**Đủ chuỗi chứng minh.** Hai kiện trong phân công đều có khai báo, cùng nằm trong XN-01, người nhận hợp lệ và T01 bằng tổng COD hai kiện. Không có kiện dư, kiện thiếu hoặc vấn đề đồng bộ. Vận đơn có thể phản ánh đã giao đủ trong phạm vi ca, nhưng việc thu COD về quỹ vẫn chưa hoàn tất.

Cả G1–G6 đạt; lý do đề xuất DU_DIEU_KIEN_GIAO_DU. Không còn tác vụ bổ sung chứng cứ để đóng; NV-01 tiếp tục nộp / đối soát tiền theo quy trình riêng. VD-01 có thể phản ánh giao đủ trong phạm vi mẫu, chưa suy DH-01 hoàn tất toàn bộ vòng đời.

### Đáp án bài 2 — LG-02

**Đóng lần giao một phần, không đóng giao đủ vận đơn.** XN-02 chỉ chứng minh K02-A đã nhận. K02-B có lý do không giao và trách nhiệm của NV-02 tại S02-4. COD phải thu là 150.000 đồng, không phải 240.000 đồng. Bước tiếp theo của K02-B là đưa về điểm khai thác theo tuyến xử lý được phép. Khi bàn giao thực tế tại kho, phải có sự kiện và bên nhận riêng. Mã túi TH-02 không chứng minh kho đã nhận hàng.

Cả G1–G6 đạt; lý do đề xuất GIAO_MOT_PHAN_DU_DIEU_KIEN. Điều kiện xác nhận K02-B về kho là bản ghi bàn giao thực tế có đúng kiện, bên giao, bên nhận và thời điểm; bộ mẫu chưa có. Quy tắc / nghiệm thu xem BR-03, BR-09 và AC-01.

### Đáp án bài 3 — LG-03

**Trùng bản truyền không tạo nghiệp vụ mới.** Hai dòng S03-2 có cùng định danh sự kiện, nguồn và nội dung nên chỉ tạo một kết quả giao K03-A. T03 cũng chỉ là một khoản thu 70.000 đồng. Có thể lưu dấu vết hai lần tiếp nhận phục vụ kiểm tra truyền dữ liệu, nhưng không tăng số kiện, lần giao hay số tiền nghiệp vụ. Nếu hai sự kiện khác mã nhưng cùng kiện, hệ thống vẫn cần kiểm tra chuyển trạng thái hợp lệ; “khác mã sự kiện” không tự cho phép ghi nhận một kiện đã giao hai lần.

Cả G1–G6 đạt sau khử trùng; lý do đề xuất DU_DIEU_KIEN_SAU_KHU_TRUNG. Bộ đếm giữ một kiện nhận, một lần giao đóng thành công và 70.000 đồng COD. Hệ thống lưu dấu vết gửi lại, không yêu cầu tài xế giao hay thu lại; VD-03 phản ánh giao đủ phạm vi mẫu, không chứng minh tiền đã nộp. Quy tắc / nghiệm thu xem BR-04, BR-05 và AC-02.

### Đáp án bài 4 — LG-04

**Nhận dữ liệu muộn không làm sai hiện thực, nhưng cần chờ đủ.** Tại 10:16, S04-24 cho biết vẫn phải có XN-04, trong khi S04-23 chưa tới: chưa được đóng. Tại 10:20, bằng chứng nhận hàng đã tới nhưng T04 chưa vào sổ: theo dữ kiện chỉ tới 10:21 mới đáp ứng COD. Tại 17:00, chuỗi 21–24, XN-04 và T04 đều hợp lệ nên được đóng. Không kết luận xác nhận xảy ra sau kết thúc chỉ vì máy chủ nhận nó muộn hơn. Nếu giờ hoặc nguồn không đáng tin, phải mở xác minh thay vì tự sắp thứ tự để hợp thức hóa.

Tại 10:16, G2 chưa có kết quả hợp lệ, G3 và G6 còn thiếu, G5 chưa đạt vì T04 chưa vào sổ: chưa đóng, ưu tiên chờ tiếp nhận, không công nhận kết thúc là đủ. Tại 10:20, XN-04 đã hợp lệ nhưng G5 vẫn chặn. Tại 17:00, G1–G6 đều đạt; lý do đề xuất DU_DIEU_KIEN_SAU_TIEP_NHAN_MUON. Hệ thống đánh giá lại hồ sơ khi từng mục tới; VD-04 có thể phản ánh giao đủ phạm vi mẫu. Quy tắc / nghiệm thu xem BR-07, BR-08 và AC-03.

| Mốc đánh giá riêng LG-04 | Dữ kiện đã khả dụng / còn thiếu | Quyết định |
|---|---|---|
| 10:16 | Đã có S04-24; S04-23 và XN-04 chưa tới, T04 chưa vào sổ | Chưa đóng; chờ tiếp nhận chứng cứ và COD, G2 / G3 / G5 / G6 chưa đạt |
| 10:20 | S04-23 và XN-04 đã được kiểm tra; T04 chưa vào sổ | Chưa đóng; G5 vẫn chặn |
| 17:00 | Chuỗi 21–24, XN-04 và T04 đều hợp lệ; T04 có từ 10:21 | Cho đóng thành công; mọi cổng đạt |

### Đáp án bài 5 — LG-05

**Màn hình ngoại tuyến không phải hồ sơ đã được chấp nhận.** Dữ liệu bắt buộc còn ở thiết bị. Việc cần làm là phục hồi đồng bộ S05-2, XN-05 và T05 bằng cơ chế gửi lại giữ nguyên định danh, nhận kết quả kiểm tra từ máy chủ, rồi đánh giá lại G2, G3, G5 và G6. Không yêu cầu tài xế tạo lần giao mới hoặc thu lại tiền để “cho đủ dữ liệu”. Không dựng xác nhận thay người nhận. Nếu đồng bộ cho thấy mâu thuẫn, chuyển sang xác minh chứ không tự đóng.

Lý do đề xuất THIEU_DU_LIEU_BAT_BUOC_DANG_CHO. NV-05 phối hợp bộ phận hỗ trợ đồng bộ, giữ nguyên định danh và nhận kết quả kiểm tra máy chủ; điều phối đánh giá lại khi cả ba mục S05-2, XN-05, T05 hợp lệ và không còn mục bắt buộc chờ. VD-05 chỉ phản ánh khai báo đang chờ kiểm chứng, chưa giao đủ được xác nhận. Không ghi COD phải thu bằng 0: con số 0 chỉ là thu hợp lệ hiện có trong sổ. Xem BR-08 và AC-04.

### Đáp án bài 6 — LG-06

**Đủ tiền không bù được sai bằng chứng nhận hàng.** G1 và G3 không đạt; kết quả cuối của K06-A chưa đủ căn cứ nên G2 cũng chưa đạt ở mức kết quả hợp lệ. Cần xác minh sự liên kết của XN-06, người thực sự nhận K06-A và người đang chịu trách nhiệm với kiện; giữ nguyên dữ liệu gốc. Nếu có bằng chứng hợp lệ từ nguồn được phép chứng minh K06-A đã nhận, bổ sung bằng một bản ghi có nguồn và người duyệt. Nếu thực tế không giao được, ghi nhận sự thật và xử lý khoản đã thu theo quy trình được phê duyệt. Không tự kết luận mất hàng, giao nhầm hay được phép hoàn tiền từ dữ kiện hiện có.

Lý do đề xuất SAI_LIEN_KET_BANG_CHUNG. Điều phối phối hợp NV-06 và người có quyền kiểm tra chứng cứ xác minh đúng K06-A, giữ dấu vết nguồn và người duyệt; làm rõ người giữ nếu kiện chưa giao. Với VD-06, chỉ phản ánh khai báo chưa đủ chứng minh, không chốt đã giao, mất hàng hay hoàn hàng. T06 vẫn là khoản thu có thật trong sổ, không bị xóa. Xem BR-02 và AC-05.

### Đáp án bài 7 — LG-07

**Đã giao vật lý, chưa đủ điều kiện đóng.** G5 không đạt. Giữ xác nhận nhận hai kiện, lập chênh lệch thiếu 10.000 đồng và giao bộ phận đối soát phối hợp người giữ tiền xác minh. Chỉ đánh giá lại khi có khoản thu bổ sung hợp lệ hoặc bản điều chỉnh đúng thẩm quyền, có lý do và dấu vết. Không sửa T07 từ 190.000 thành 200.000, không giảm số phải thu và không lấy thừa thu ở ca khác để bù. Bộ dữ liệu không có phê duyệt bỏ qua chênh lệch.

Lý do đề xuất CHENH_LECH_COD_CHUA_XU_LY; chỉ G5 bị chặn theo dữ kiện mẫu. NV-07 là người giữ tiền, bộ phận đối soát phối hợp xác minh; khoản bổ sung hợp lệ hoặc điều chỉnh đúng thẩm quyền mới là căn cứ đánh giá lại. VD-07 có thể phản ánh hai kiện đã nhận hợp lệ nhưng lần giao chưa đóng do COD, không lùi kết quả giao vật lý. Quy tắc / nghiệm thu xem BR-09, BR-10 và AC-06.

### Đáp án bài 8 — LG-08

**Đóng không thành công là kết quả hợp lệ.** Không có kiện nhận nên COD phải thu bằng 0. BB-08 cùng nhật ký tác nghiệp chứng minh lý do, S08-3 chứng minh ai đang giữ hàng. Không đòi xác nhận “đã nhận” cho kiện bị từ chối. Có thể đóng lần giao và giữ vận đơn ở nhánh chờ quyết định tiếp theo theo chính sách vận hành. Không tự chuyển sang “đã hoàn tất hoàn hàng” vì kho chưa nhận và người gửi chưa nhận lại.

Cả G1–G6 đạt với nhánh không giao; lý do đề xuất KHONG_GIAO_DU_LY_DO_VA_TRACH_NHIEM. NV-08 tiếp tục giữ kiện và thực hiện bước về điểm khai thác được phép. Lần bàn giao tiếp theo cần ghi đúng K08-A, NV-08 là bên giao, bên nhận thực tế, thời điểm và xác nhận tiếp nhận theo chính sách; chỉ khi đó mới đổi người giữ, không tạo trước sự kiện. VD-08 ở nhánh không giao chờ bước tiếp theo, không hoàn tất trả người gửi. Xem BR-11 và AC-07.

### Đối chiếu các cổng bị chặn

| Ca | Cổng bị chặn chính | Lý do hành động tiếp theo phải cụ thể |
|---|---|---|
| LG-05 | G2, G3, G5, G6 chưa chứng minh đạt | Phải tiếp nhận và kiểm tra chính các bản ghi đang chờ, không chỉ đổi cờ kết thúc |
| LG-06 | G1, G2, G3; cần làm rõ trách nhiệm nếu xác định chưa giao | Phải có kết quả đúng K06-A và đúng người nhận; ảnh và tiền không thay thế |
| LG-07 | G5 | Phải giải quyết chênh lệch 10.000 đồng có dấu vết và thẩm quyền |

Các ca còn lại vượt cổng theo giả định dữ liệu của bài. “Không bị chặn” không có nghĩa bỏ qua cổng; nghĩa là dữ kiện đã chứng minh cổng đó đạt.

### Đối chiếu bốn quy tắc cần bàn giao ở bài 2, 3, 4 và 7

| Bài | Đầu vào kiểm thử | Điều kiện cho phép / chặn | Kết quả quan sát được và lý do |
|---|---|---|---|
| 2 | XN-02 chỉ cho K02-A; S02-3, S02-4 cho K02-B; T02 150.000 đồng | Cho đóng một phần khi kết quả, trách nhiệm và COD đúng từng kiện | Một kiện nhận, một kiện từ chối còn do NV-02 giữ, COD 150.000 đồng; không có sự kiện kho đã nhận vì chưa bàn giao |
| 3 | Gửi lại S03-2 và T03 cùng khóa / nguồn / nội dung | Áp dụng nghiệp vụ tối đa một lần; khác nội dung phải xác minh | Bộ đếm và số tiền không tăng, vẫn có vết gửi lại; truyền lại không phải giao hay thu lần nữa |
| 4 | S04-24 tới trước XN-04; T04 chỉ vào sổ 10:21 | Chặn khi chưa đủ chứng cứ hoặc COD; không bác bỏ nguồn hợp lệ chỉ vì đến muộn | Chưa đóng tại 10:16, 10:20; tại 17:00 được đóng vì đủ mọi cổng |
| 7 | XN-07 hợp lệ cho hai kiện; T07 190.000 đồng so với phải thu 200.000 đồng | Chênh lệch chưa xử lý chặn đóng | Giữ hai kiện đã nhận và thiếu 10.000 đồng; CHO_XAC_MINH, không sửa sổ hay xóa kết quả nhận |

</details>

## Quy tắc nghiệp vụ rút ra cho đặc tả

### Bảng quy tắc đề xuất

| Mã | Quy tắc | Hệ quả đối với vận hành |
|---|---|---|
| BR-01 | Đề nghị đóng phải bao phủ toàn bộ tập kiện được phân công của lần giao | Không để kiện chưa có kết quả biến mất khỏi tổng kết |
| BR-02 | Kết quả nhận hàng chỉ hợp lệ khi bằng chứng gắn đúng lần giao và tập kiện, do người nhận được phép xác nhận | Chặn dùng chứng cứ của kiện khác hoặc chỉ ảnh ở địa chỉ |
| BR-03 | Giao một phần phải có kết quả riêng cho kiện đã nhận và kiện còn lại; có người giữ phần còn lại | Cho phép kết thúc lượt làm việc mà vẫn giữ trách nhiệm và công việc tiếp theo |
| BR-04 | Một sự kiện cùng khóa và cùng nội dung được áp dụng tối đa một lần | Mạng gửi lại không tạo thêm hàng đã giao |
| BR-05 | Một biên nhận thu cùng khóa và cùng nội dung được hạch toán tối đa một lần | Không tăng giả COD khi đồng bộ lại |
| BR-06 | Cùng khóa nhưng khác nội dung phải được giữ để xác minh, không tự chọn bản đến cuối | Không mất dấu một mâu thuẫn tài chính hoặc bằng chứng |
| BR-07 | Thứ tự nhận máy chủ không thay thế kiểm tra thời điểm, nguồn và quan hệ nghiệp vụ | Dữ liệu đến muộn được đánh giá lại, không bị bác bỏ máy móc |
| BR-08 | Chưa nhận đủ chứng cứ bắt buộc hoặc chưa kiểm tra được thì chưa được đóng | Thiết bị ngoại tuyến không tự chốt hồ sơ trung tâm |
| BR-09 | COD phải thu được tính từ tập kiện đã nhận hợp lệ và mức phân bổ đã phê duyệt | Không thu cho kiện bị từ chối và không tự giảm COD cho kiện đã nhận |
| BR-10 | Chênh lệch COD chưa được xử lý chặn đóng theo hợp đồng này | Bảo toàn bằng chứng giao vật lý và tạo việc đối soát riêng |
| BR-11 | Đóng không thành công phải có lý do và trách nhiệm hàng; không đồng nghĩa hoàn tất trả hàng | Không bỏ đứt chuỗi bàn giao từ tuyến về kho |

Quy tắc khử trùng không được hiểu là bỏ mọi lần quét cùng mã kiện. Quét xuất kho, giao cho tài xế, đến điểm giao và nhập lại kho là những nghiệp vụ khác nhau. Khóa sự kiện cần gắn với nguồn, lần giao hoặc phạm vi nghiệp vụ phù hợp; mã kiện chỉ là một thành phần liên kết, không phải khóa duy nhất của toàn bộ lịch sử.

### Luồng quyết định ở mức nghiệp vụ

```mermaid
flowchart TD
    A["Nhận đề nghị đóng lần giao"] --> B["Kiểm tra quyền tác nghiệp và phạm vi kiện"]
    B --> C["Hợp nhất bản truyền lặp, giữ riêng mâu thuẫn"]
    C --> D{"Có sai phạm vi hoặc mâu thuẫn đã biết?"}
    D -->|Có| X["Chờ xác minh, giữ cả vấn đề đồng bộ nếu có"]
    D -->|Không| E{"Đủ chứng cứ bắt buộc trên máy chủ?"}
    E -->|Chưa| W["Chờ đồng bộ, liệt kê mục còn thiếu"]
    E -->|Đủ| F["Xác định kết quả từng kiện và người giữ hàng còn lại"]
    F --> G{"Liên kết, bằng chứng và trách nhiệm đều hợp lệ?"}
    G -->|Không| X
    G -->|Có| H["Tính COD phải thu, đối chiếu sổ thu duy nhất"]
    H --> I{"COD khớp, không còn khoản nghi vấn?"}
    I -->|Không| X
    I -->|Có| J{"Tập kiện nhận hợp lệ"}
    J -->|Tất cả| K["Đóng thành công"]
    J -->|Một phần| L["Đóng một phần"]
    J -->|Không kiện nào| M["Đóng không thành công"]
```

Đây là luồng phân tích, không phải thuật toán triển khai hoàn chỉnh. Việc hai người cùng thao tác hoặc dữ liệu tới đúng lúc đóng cần được giải quyết trong đặc tả chi tiết: quyết định phải gắn với một phiên bản hồ sơ nhất quán; không cho một thay đổi chưa được kiểm tra làm lách cổng đóng. Sau khi đóng, chứng cứ đến muộn không được âm thầm sửa lịch sử. Cần lưu nó, đối chiếu quyết định đã chốt và mở quy trình xử lý hoặc điều chỉnh được phân quyền nếu cần.

## Tiêu chí nghiệm thu có thể dùng để kiểm thử

### AC-01. Đóng giao một phần đúng kiện và đúng tiền

**Cho trước:** LG-02 có XN-02 chỉ cho K02-A, K02-B có kết quả từ chối và NV-02 giữ hàng, T02 là 150.000 đồng hợp lệ.

**Khi:** Người có quyền đề nghị đóng.

**Thì:** Lần giao đóng một phần; tổng nhận là một kiện; COD phải thu và đã ghi nhận đều bằng 150.000 đồng; K02-B không bị đánh dấu đã nhận. Hệ thống giữ người đang giữ và bước xử lý tiếp theo của K02-B; không sinh sự kiện kho đã nhận chỉ vì đóng lần giao.

### AC-02. Gửi lại sự kiện và khoản thu không làm nhân đôi

**Cho trước:** LG-03 đã nhận S03-2 và T03.

**Khi:** Nhận lại cùng mã, nguồn và nội dung của S03-2 và T03.

**Thì:** Có thể quan sát dấu vết bản truyền lặp nhưng kết quả vẫn là một kiện nhận và 70.000 đồng. Không phát sinh lần giao mới, không tăng bộ đếm giao thành công và không tạo khoản thu mới.

### AC-03. Không đóng sớm vì thông điệp kết thúc đến trước

**Cho trước:** LG-04 tại 10:16 đã có S04-24 nhưng thiếu S04-23, XN-04 và T04.

**Khi:** Gửi yêu cầu đóng.

**Thì:** Hệ thống chưa đóng, trả các mục còn thiếu để tác nghiệp biết chờ gì. Tại 10:20 vẫn không đóng nếu T04 chưa được ghi nhận. Sau 10:21, khi tất cả kiểm tra đạt, được đánh giá lại để đóng mà không đảo sai thứ tự nghiệp vụ chỉ vì thứ tự tiếp nhận khác nhau.

### AC-04. Thiết bị mất kết nối không tự trở thành bằng chứng trung tâm

**Cho trước:** LG-05 có thông điệp kết thúc nhưng S05-2, XN-05 và T05 chưa được máy chủ tiếp nhận.

**Khi:** Tài xế hoặc điều phối yêu cầu đóng từ hồ sơ trung tâm.

**Thì:** Lần giao ở trạng thái chờ đồng bộ, hiện rõ ba mục thiếu, không công nhận đã ghi nhận 100.000 đồng COD. Khi gửi lại, định danh được giữ nguyên để kiểm tra tính duy nhất. Không tự tạo biên nhận thay thế từ ảnh chụp màn hình.

### AC-05. Bằng chứng sai mã kiện bị chặn dù COD đủ theo khai báo

**Cho trước:** LG-06 có khai báo nhận K06-A, XN-06 ghi K06-B và T06 là 180.000 đồng.

**Khi:** Kiểm tra điều kiện đóng.

**Thì:** Không đóng thành công; chỉ ra lỗi liên kết mã kiện và thiếu xác nhận hợp lệ cho K06-A. Giữ nguyên tệp, khoản thu và nguồn gốc; không tự sửa mã kiện và không xóa khoản thu chỉ để làm hồ sơ nhất quán giả tạo.

### AC-06. Chênh lệch tiền không xóa kết quả giao đã được chứng minh

**Cho trước:** LG-07 đã nhận hợp lệ hai kiện, COD phải thu 200.000 đồng, T07 ghi 190.000 đồng.

**Khi:** Kiểm tra điều kiện đóng.

**Thì:** Hai kiện vẫn thể hiện kết quả nhận hợp lệ; lần giao chờ xác minh do thiếu 10.000 đồng. Tác vụ đối soát liên kết được với LG-07 và T07. Không tự cộng khoản thu, không tự đánh dấu đã nộp quỹ, không tự giảm COD phân bổ.

### AC-07. Đóng không thành công không cần giả lập xác nhận nhận hàng

**Cho trước:** LG-08 có BB-08, lý do từ chối, bản ghi NV-08 giữ K08-A và xác nhận không thu COD.

**Khi:** Đề nghị đóng.

**Thì:** Cho đóng không thành công; COD phải thu bằng 0; không yêu cầu tạo xác nhận nhận hàng. K08-A vẫn thuộc trách nhiệm NV-08 cho tới khi có bàn giao thật; vận đơn chưa được đánh dấu hoàn tất trả người gửi.

### AC-08. Biến thể xung đột phải vào hàng chờ xác minh

**Cho trước:** Một bản gửi lại của T03 vẫn mang mã T03 nhưng số tiền đổi thành 75.000 đồng, không có bản điều chỉnh được duyệt.

**Khi:** Máy chủ nhận bản đó.

**Thì:** Không cộng thêm 75.000 đồng và không ghi đè 70.000 đồng. Lưu dấu vết xung đột và chặn quyết định mới dựa trên khoản thu đang tranh chấp. Nếu hồ sơ đã đóng trước đó, mở xử lý điều chỉnh có thẩm quyền thay vì âm thầm thay bản tổng kết đã chốt. Đây là biến thể kiểm thử độc lập, không thay dữ kiện gốc của LG-03.

## Hồ sơ bàn giao kết quả phân tích

Bài làm tốt không chỉ có cột “được đóng”. Bản bàn giao cho vận hành và nhóm phát triển nên có:

- Ma trận tám lần giao, kết quả từng kiện và phép tính COD có thể kiểm lại.
- Mỗi quyết định dẫn đúng mã sự kiện, mã chứng cứ và mã biên nhận làm căn cứ, kèm thời điểm đánh giá.
- Danh sách hồ sơ chưa đóng có việc tiếp theo, người/bộ phận xử lý và điều kiện đánh giá lại rõ ràng.
- Bảng quy tắc đóng, cách xử lý truyền lặp, dữ liệu đến muộn, dữ liệu thiếu và xung đột.
- Ca nghiệm thu nêu đồng thời kết quả giao, trạng thái lần giao, trách nhiệm giữ hàng và sổ COD; tránh chỉ kiểm tra một nhãn trạng thái.

Trước khi nộp, tự hỏi: có kiện nào biến mất khỏi bảng? Có dùng ảnh thay cho xác nhận được yêu cầu? Có coi khoản khai báo là khoản đã ghi nhận? Có đếm hai bản truyền thành hai nghiệp vụ? Có nhầm “đã đóng lần giao” với “đã giao đủ vận đơn”, “đã nhập kho hoàn” hoặc “đã nộp COD”? Nếu còn một câu trả lời là có, quyết định chưa đủ chắc để chuyển thành quy tắc vận hành.

## Câu hỏi tự kiểm tra

1. Nếu màn hình thống kê đếm LG-03 thành hai lượt giao thành công vì có hai dòng S03-2, sai ở đâu?
2. Tại 10:16, LG-04 đã đóng được chưa? Tại 10:20 thì sao? Tại 17:00 khác gì?
3. Vì sao không thể dùng thông điệp kết thúc lúc 11:30 để đóng LG-05?
4. Nếu bỏ điều kiện COD để đóng LG-07, hai bộ phận vận hành và đối soát có thể hiểu sai điều gì?
5. Tại sao LG-08 có thể đóng dù không có bằng chứng nhận hàng?
6. Bằng chứng nào cho phép khẳng định K02-B đã về kho? Bộ mẫu đã có bằng chứng đó chưa?

Đây là câu hỏi giải thích nhanh về cách đọc dữ liệu và giới hạn kết luận, không yêu cầu lập lại bảng quyết định sáu trường của phần thực hành.

<details>
<summary>Xem đáp án sáu câu hỏi tự kiểm tra</summary>

1. Sai ở việc lấy số bản truyền làm số nghiệp vụ: cùng S03-2, nguồn và nội dung chỉ được áp dụng một lần. Cần thống kê trên kết quả kiện / lần giao đã khử trùng, nên vẫn là một lần giao, không phải hai.
2. Chưa đóng tại 10:16 vì thiếu chứng cứ nhận bắt buộc và T04; tại 10:20 có XN-04 nhưng T04 chưa vào sổ, vẫn chặn. Tại 17:00 đã có T04 từ 10:21 và đủ kiểm tra, nên được đóng; giờ đánh giá quyết định việc dữ kiện nào đã khả dụng.
3. Thông điệp tự nêu S05-2, XN-05 và T05 còn thiếu; nó không cho máy chủ kiểm tra đúng kiện, tính duy nhất hay khoản thu. Vì thế phải chờ tiếp nhận và kiểm tra chính các mục đó, không dùng trạng thái kết thúc để suy đã đủ chứng cứ.
4. Vận hành có thể tưởng mọi điều kiện kết thúc đã đạt, còn đối soát có thể tưởng đã ghi nhận đủ 200.000 đồng hoặc đã nộp tiền. Thực tế chỉ giao vật lý đủ, sổ có 190.000 đồng và thiếu 10.000 đồng; giữ tách các kết quả này để không mất trách nhiệm khoản lệch.
5. Đóng không thành công xác nhận một lượt tác nghiệp có kết quả không giao, chứ không xác nhận người nhận đã nhận hàng. BB-08, lý do, trách nhiệm NV-08 và KT08 đủ cho nhánh này; đòi xác nhận đã nhận sẽ tạo bằng chứng sai.
6. Cần sự kiện bàn giao / tiếp nhận thực tế cho đúng K02-B, nêu bên giao, bên nhận tại kho, thời điểm và xác nhận theo chính sách. Bộ mẫu chỉ có NV-02 giữ trong TH-02, nên chưa có căn cứ khẳng định đã về kho; nhãn túi không chuyển trách nhiệm.

</details>

## Checklist nghiệm thu

- [ ] Tập kiện đánh giá khớp phân công của từng LG-01–LG-08, không ghép dữ liệu hoặc bù COD giữa các ca.
- [ ] Mỗi kiện có kết quả riêng và tham chiếu căn cứ; khai báo giao chưa đủ chứng cứ không bị ghi thành nhận hợp lệ.
- [ ] Xác nhận nhận khớp lần giao, đúng tập kiện và người nhận được phép; XN-06 bị chặn sai liên kết, không tự sửa mã.
- [ ] Kiện không giao có lý do, người giữ và bước tiếp theo; TH-02 / TH-08 không bị coi là kho đã nhận.
- [ ] S03-2 và T03 cùng khóa / nội dung chỉ áp dụng một lần; biến thể cùng khóa khác tiền được giữ để xác minh.
- [ ] Đánh giá LG-04 theo đúng dữ kiện có tại từng mốc; không đóng tại 10:16 hoặc 10:20 và không đảo thứ tự nghiệp vụ chỉ theo giờ nhận.
- [ ] LG-05 hiện đủ S05-2, XN-05, T05 đang chờ; 0 đồng đã ghi nhận không bị diễn giải thành chưa thu tiền hoặc phải thu bằng 0.
- [ ] COD phải thu tính theo kiện nhận hợp lệ: LG-02 là 150.000 đồng; LG-07 là 200.000 đồng, lệch âm 10.000 đồng.
- [ ] Quyết định giữ nguyên hai kiện LG-07 đã nhận, nhưng chặn đóng vì G5; không sửa T07, giảm COD hay bù từ ca khác.
- [ ] Mỗi ca chưa đóng có cổng chặn, chủ thể xử lý, danh sách chứng cứ cần kiểm tra và điều kiện đánh giá lại cụ thể.
- [ ] Quyết định gắn mốc 17:00 và phiên bản hồ sơ nhất quán; dữ liệu đến sau khi đóng không được âm thầm thay lịch sử.
- [ ] Bản bàn giao không chứa mã xác nhận bí mật hoặc thông tin cá nhân thật; chỉ dùng dữ liệu được phép, có phân quyền / lưu giữ theo chính sách khi triển khai.

## Tài liệu tham khảo

Các nguồn sau giúp tra cứu nguyên tắc mô hình hóa sự kiện và bằng chứng điện tử. Chúng không quy định thay hợp đồng G1–G6, các trạng thái hoặc mức COD của tình huống giả lập. Khi áp dụng thực tế phải xác định phiên bản tiêu chuẩn, hợp đồng vận hành và quy định pháp luật có liên quan.

1. [GS1 — EPCIS Standard, phiên bản 2.0](https://www.gs1.org/standards/epcis): Tra cứu cách biểu diễn sự kiện quan sát, thời điểm sự kiện / ghi nhận và liên kết đối tượng trong chuỗi cung ứng để tổ chức nhật ký có thể truy vết; không coi một sự kiện quét là tự đủ xác nhận người nhận.
2. [GS1 — Core Business Vocabulary, phiên bản 2.0](https://www.gs1.org/): Tìm tài liệu Core Business Vocabulary trong mục Standards để tra cứu ngữ nghĩa bước nghiệp vụ và tình trạng đối tượng đi kèm EPCIS; hỗ trợ tránh trộn quét mã, nhận hàng và bàn giao trách nhiệm thành một nhãn duy nhất.
3. [UNCITRAL — Model Law on Electronic Commerce (1996), Điều 8–10](https://uncitral.un.org/): Tìm văn bản theo tên trong mục Electronic Commerce để tra cứu tính toàn vẹn, giá trị chứng cứ và lưu giữ thông điệp dữ liệu. Đây là luật mẫu tham khảo, không phải khẳng định tự áp dụng trực tiếp cho mọi giao dịch hoặc yêu cầu thu thêm dữ liệu cá nhân.
