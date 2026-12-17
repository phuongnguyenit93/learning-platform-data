# Thực hành kiểm tra một giỏ thay đổi đồng thời về giá, tồn và ưu đãi

> **Trọng tâm bài học:** Nghiệm thu một giỏ đổi giá, thiếu lượng và chuyển ưu đãi bằng cùng tập khách chọn, bản tính tiền và kết quả chấp nhận có thể đối chiếu. **Nguyên tắc cốt lõi:** Một kết quả đúng phải bảo toàn cả ý định, lượng được giữ và tiền theo từng đơn vị; tổng khớp không thay thế sự đồng ý đúng bản hoặc cho phép nhân cam kết khi yêu cầu bị lặp.

## Mục tiêu học tập

- Lập lại Q0 và Q13, tách nguyên nhân đổi giá, giảm lượng, đổi mã, phí và quyền quà trong chênh lệch 94.000đ.
- Thiết kế bộ dữ kiện nghiệm thu theo phiên bản và hiệu lực, phân biệt tập xét ngưỡng với tập nhận giảm.
- Kiểm chứng một kết quả giữ đủ hàng và lượt, một đơn cho một ý định qua mất phản hồi, tranh món cuối và thu muộn.
- Tính quyền hoàn từng đơn vị từ bản chốt, đối chiếu khoản đang chờ, đã thành công và hàng nhận kiểm tra.
- Xây dựng hồ sơ đầu-cuối gồm quy tắc, sổ sự kiện và Given–When–Then để người khác tái chạy được từng nhánh độc lập.

## 1. Mục đích của ca thực hành: kiểm tra một quyết định mua, không kiểm tra ba ô dữ liệu

Khách mở giỏ thấy giá cũ, bấm đặt khi người bán vừa đổi giá, một người khác vừa mua bớt hàng và chương trình giảm giá vừa chuyển phiên bản. Màn hình có thể cập nhật được cả ba thông tin nhưng đơn tạo ra vẫn sai: lượng theo bản mới, giá theo bản cũ, mã đã hết hạn và quà còn sót lại. Vì vậy, việc kiểm tra phải theo một **tập hàng và một bản điều kiện được khách chấp thuận**, không dừng ở việc từng nhãn trên màn hình có đổi hay chưa.

Bài này dùng một giỏ cố định để tự lập số tiền, số lượng và kết quả mong đợi. Người học cần theo được từ bản giỏ cũ, phát hiện thay đổi, khách chọn cách xử lý đến giữ hàng, chấp nhận đơn và trả một món. Các nhánh cạnh tranh, tiền muộn và yêu cầu gửi lại được tách riêng; không cộng số tiền hoặc số tồn của các nhánh thay thế vào ca chính.

Có bốn câu hỏi cần trả lời sau mỗi bước:

1. Khách đang muốn mua những dòng và số lượng nào?
2. Điều kiện nào đang có hiệu lực, kết quả tiền nào mới chỉ là dự kiến?
3. Hàng và quyền hữu hạn nào đã thực sự được giữ cho giao dịch này?
4. Khách đã đồng ý bản nào, cửa hàng đã chấp nhận cam kết nào?

Một báo giá đúng chưa đủ chứng minh giữ được hàng. Một chỗ giữ thành công chưa đồng nghĩa đã thu tiền. Thông báo thu thành công cũng không tự cho phép khôi phục một đơn đã hết giữ và không còn khả năng giao.

## 2. Chuẩn bị bộ dữ kiện và ranh giới kiểm tra

### 2.1. Giỏ ban đầu và các dòng nguồn

Khách KH-104 có giỏ G-104, phiên bản v12, địa chỉ D-1 thuộc vùng phục vụ V-1. Khách chọn toàn bộ hàng mua dưới đây; không có điểm đổi hoặc số dư mua hàng trong ca này. Đơn vị tiền là đồng Việt Nam, không có thuế hoặc phí nào ngoài các khoản được nêu. Mọi thời điểm dùng UTC+7 trong cùng một ngày giả định.

| Dòng nguồn | Hàng | Số lượng khách lưu và chọn | Giá tại 09:58 | Thành tiền trước ưu đãi |
|---|---|---:|---:|---:|
| L-A | Bình nước A | 2 chiếc | 300.000đ/chiếc | 600.000đ |
| L-B | Túi B | 2 chiếc | 200.000đ/chiếc | 400.000đ |
| L-C | Cốc C | 1 chiếc | 200.000đ/chiếc | 200.000đ |
| Tổng hàng mua | | 5 đơn vị | | 1.200.000đ |

A, B và C là ba mã bán độc lập của cùng nhà bán. Không có cấu hình thay thế, bộ bắt buộc hoặc quy đổi hộp trong ca chính. Chương trình có thể sinh một dòng quà G giá 0đ; đó là kết quả của quyền quà, không phải dòng hàng mua do khách tự nhập.

Phí giao tiêu chuẩn là 40.000đ, phụ phí vùng là 10.000đ. Cả hai khoản cố định cho một đơn theo phương án đang xét. Hỗ trợ giao chỉ giảm **phí tiêu chuẩn**, không giảm phụ phí. Đổi chương trình không làm đổi địa chỉ, dịch vụ hoặc hai mức phí này.

### 2.2. Điều kiện cũ dùng lập Q0

Báo giá Q0 được lập lúc 09:58 trên v12:

- Mã M10 giảm 10% toàn bộ tiền hàng A, B, C, tối đa 150.000đ.
- Điều kiện mã: tổng hàng trước mã từ 1.000.000đ, gồm tất cả hàng mua được chọn. Khoảng hiệu lực kết thúc trước 10:00; đúng 10:00 không còn được dùng mới.
- Hỗ trợ giao cũ: tối đa 40.000đ phí tiêu chuẩn nếu tiền hàng **sau mã** từ 1.000.000đ.
- Tặng một G nếu tiền hàng sau mã từ 1.000.000đ. G không làm tăng nền xét mã, ngưỡng quà hoặc tiền hàng.
- Ở thời điểm Q0, A có thể mua 5 chiếc, B có thể mua 2 chiếc, C có thể mua 3 chiếc. Việc mở giỏ chưa giữ hàng hoặc giữ lượt mã.

Mã, hỗ trợ giao và quà là ba quyền khác nhau. Có mã không bảo đảm có hỗ trợ giao; có hỗ trợ giao không bảo đảm được quà.

### 2.3. Các thay đổi có hiệu lực lúc 10:00

| Nhóm dữ kiện | Trước 10:00 | Từ đúng 10:00 | Điều cần kiểm tra |
|---|---|---|---|
| Giá A | 300.000đ | 320.000đ | Đúng hàng, đơn vị và thời điểm áp dụng |
| Giá C | 200.000đ | 210.000đ | Không bỏ sót giá của dòng không nổi bật |
| Giá B | 200.000đ | 200.000đ | Không tự tăng giá vì hàng hiếm |
| B có thể mua tại nguồn phục vụ | 2 chiếc | 1 chiếc | Một chiếc đã thuộc giao dịch khác; G-104 chưa có giữ |
| Mã cũ M10 | Được xét dùng mới | Hết hiệu lực dùng mới | Không sao chép kết quả cũ xuống đơn mới |
| Mã mới M84 | Chưa hiệu lực | Giảm cố định 84.000đ | Phải có lựa chọn áp mã mới của khách |
| Hỗ trợ giao | Tối đa 40.000đ, ngưỡng sau mã 1.000.000đ | Tối đa 20.000đ, ngưỡng sau mã 950.000đ | Dùng đúng phiên bản, không cộng hai trần |
| Quà G | Ngưỡng sau mã 1.000.000đ | Không đổi ngưỡng | Vẫn phải xét lại theo tập hàng và tiền mới |

M84 có hiệu lực từ 10:00 đến trước 11:00. Điều kiện dùng là tổng hàng **trước mã**, gồm A, B, C, từ 1.050.000đ. Tuy nhiên, khoản 84.000đ chỉ phân bổ cho A và B; C được xét vào ngưỡng nhưng không nhận giảm. Không cộng M84 với M10. KH-104 chưa dùng lượt M84 và không có hạn mức nào khác ngoài một lượt cho giao dịch được chấp nhận trong ca này.

Giá và chính sách hiện tại được quản lý theo phiên bản. Ví dụ có thể dùng mã giá P42, chính sách ưu đãi KM31 và ghi nhận kiểm tra tồn TK211. Các mã ấy là dấu vết căn cứ, **không phải bằng chứng tự thân rằng tồn đã được giữ**. Một lần đọc đủ ba mã nhưng sai nội dung vẫn là lỗi.

### 2.4. Quy tắc chấp nhận và sau chấp nhận

Ca chính dùng chính sách sau để có một kết quả nghiệm thu rõ:

- Không giảm lượng, xóa hàng hoặc thay hàng mà không có lựa chọn thích hợp của khách.
- Không dùng Q0 làm căn cứ đặt mới sau 10:00. Khi lựa chọn hoặc quyền lợi đổi, khách phải đồng ý bản thay thế đúng nội dung.
- Một yêu cầu đặt chỉ được nhận nếu giữ đủ A, B, C của bản được đồng ý và lượt M84 còn dùng được. Không nhận âm thầm một phần.
- Giữ khi chấp nhận có hạn chờ thu 15 phút. Trong ca chính, đơn được chấp nhận lúc 10:03 nên hạn là 10:18, không tính từ lúc mở giỏ.
- Khi thu đủ hợp lệ trong hạn, nghĩa vụ giao tiếp tục được bảo đảm. Tác vụ hết chờ thu cũ không được giải phóng hàng đang phục vụ đơn đã thu đủ.
- Giá, phân bổ mã và quyền của đơn được chốt theo thời điểm chấp nhận. Giá danh mục hoặc giỏ hiện tại không sửa lại tiền của đơn ấy.
- Sau khi giao đủ, ca trả B do lỗi hàng được áp dụng chính sách bảo lưu tiền ròng các món khách giữ, không thu hồi mã hoặc hỗ trợ giao đã chốt. Phí giao đã thực hiện không hoàn; không có phí trả hàng trong ca này.

Đây là chính sách của bộ đề, không phải quy tắc bắt buộc cho mọi cửa hàng. Nếu hệ thống thực tế dùng chính sách khác, cần thay dữ kiện và kết quả mong đợi có chủ đích, không vừa chạy ca vừa đổi giả định để hợp thức hóa kết quả.

## 3. Tự dựng sổ Q0 trước khi mô phỏng thay đổi

Trước khi chạy thao tác, hãy tính lại Q0. Việc này giúp phân biệt lỗi dữ liệu kiểm thử với lỗi cập nhật giỏ.

M10 giảm 10% của 1.200.000đ là 120.000đ, chưa chạm trần 150.000đ. Phân bổ theo giá trị hàng của ba dòng cho kết quả:

| Dòng | Trước mã | Phần giảm M10 | Tiền hàng sau mã | Tiền ròng một đơn vị |
|---|---:|---:|---:|---:|
| A × 2 | 600.000đ | 60.000đ | 540.000đ | 270.000đ |
| B × 2 | 400.000đ | 40.000đ | 360.000đ | 180.000đ |
| C × 1 | 200.000đ | 20.000đ | 180.000đ | 180.000đ |
| Tổng | 1.200.000đ | 120.000đ | 1.080.000đ | |

Tiền sau mã 1.080.000đ đủ cả ngưỡng hỗ trợ giao cũ và ngưỡng quà. Hỗ trợ 40.000đ làm phí tiêu chuẩn khách trả bằng 0đ, nhưng phụ phí 10.000đ vẫn phải trả.

```text
Tiền hàng sau mã        1.080.000đ
Phí tiêu chuẩn            40.000đ
Phụ phí vùng              10.000đ
Hỗ trợ giao              -40.000đ
Tổng khách cần trả      1.090.000đ
Quà G                         1 món, giá 0đ
```

Q0 chỉ là báo giá được quan sát lúc 09:58. Trong bộ đề, nó không bảo lưu M10, không giữ hai B và không chốt một đơn. Cần lưu Q0 để giải thích chênh lệch, nhưng không coi việc lưu ấy là quyền dùng lại vô hạn.

## 4. Thiết kế trình tự kiểm tra để không thu được một bản lai

### 4.1. Tách thay đổi của khách khỏi thay đổi của điều kiện bán

Lúc 10:01 khách mở lại G-104. Ý định nguồn vẫn là A:2, B:2, C:1. Việc B chỉ còn một chiếc không làm ý định ấy tự đổi thành B:1. Hệ thống cần cho thấy lượng muốn mua, lượng có thể đáp ứng và lựa chọn cần khách quyết định.

Có thể thực hiện việc tính toán qua nhiều bước bên trong, nhưng bản đưa ra cho khách phải phân biệt rõ:

- Nội dung được nhập hoặc chọn: A:2, B:2, C:1.
- Giá và điều kiện đã kiểm tra lại: A 320.000đ, B 200.000đ, C 210.000đ; M10 không còn hiệu lực dùng mới.
- Dòng đang chặn: B thiếu một chiếc tại phương án phục vụ hiện tại.
- Quyền dự kiến cần xét lại: M84 chỉ xét nếu khách chọn áp; quà và hỗ trợ giao phụ thuộc tập cuối.
- Trạng thái kết quả: cần lựa chọn, chưa phải báo giá đủ điều kiện chấp nhận và chưa được giữ hàng.

Nếu hiển thị 1.160.000đ hoặc một tổng khác cho yêu cầu đầy đủ đang thiếu B, phải ghi rõ đó là dự kiến theo lượng yêu cầu và các giả định tương ứng, không cho người dùng hiểu rằng đã mua được toàn bộ. Trong bộ thực hành này, nên ưu tiên xử lý lựa chọn thiếu lượng trước rồi kiểm tra báo giá hoàn chỉnh, để không trộn một tổng không thể đặt với tổng khách thực sự xác nhận.

### 4.2. Một bản hợp lệ phải nhất quán ở những gì?

| Thành phần | Phải gắn cùng nội dung quyết định | Dấu hiệu bản lai cần bắt |
|---|---|---|
| Lượng | Tập khách chọn sau xử lý thiếu | Đơn ghi B:1 nhưng vẫn tính nền ưu đãi như B:2 |
| Giá | Giá áp dụng hợp lệ cho từng dòng | Giá A mới, C cũ không có căn cứ bảo lưu |
| Mã | Đúng mã khách chọn, thời gian, tập xét và tập nhận | M84 hiện nhãn nhưng tiền giảm của M10 |
| Quà | Đúng ngưỡng của bản sau mã | G còn vì thừa kế dòng 0đ từ Q0 |
| Phí | Cùng địa chỉ, dịch vụ, phiên bản hỗ trợ | Dùng hỗ trợ cũ 40.000đ cho ngưỡng mới |
| Đồng ý | Chính bản nội dung khách vừa xem | Gửi đồng ý Q0 để đặt lượng của Q13 |
| Cam kết | Kết quả giữ đủ nguồn và lượt | Đọc tồn đủ rồi coi như đã giữ |

Không bắt buộc mọi nguồn dữ liệu có cùng số phiên bản hoặc được đọc ở cùng một mili giây. Cần một **quyết định có căn cứ, đúng hiệu lực và được kiểm tra tại ranh giới chấp nhận**, có thể chứng minh không dùng lẫn kết quả của các lần đánh giá khác nhau. Nếu nguồn chưa kiểm tra được, kết quả phải là chưa thể xác nhận hoặc phải thử lại, không phải âm thầm dùng dữ liệu cũ như đã chắc chắn.

## 5. Ví dụ hoàn chỉnh: giảm B còn một và chọn mã mới

### 5.1. Ghi nhận lựa chọn thật sự

Lúc 10:02, khách chọn giảm B từ hai xuống một chiếc và chọn áp M84 sau khi thấy thông tin mã mới. G-104 chuyển từ v12 sang v13. Tập mua chính thức để tính lại là A:2, B:1, C:1; không còn tự động chọn hai B.

Giỏ cần giữ dấu vết thay đổi và căn cứ khách chọn. Nếu cửa hàng muốn lưu “còn một B muốn mua sau” thành một ý định riêng thì phải mô tả rõ hành vi ấy. Trong ca chính, khách đã giảm lượng của giỏ, không tự sinh thêm dòng mua sau hoặc một đơn chờ cho B còn thiếu.

### 5.2. Lập báo giá Q13

```text
A: 2 × 320.000đ = 640.000đ
B: 1 × 200.000đ = 200.000đ
C: 1 × 210.000đ = 210.000đ
Tổng trước mã  = 1.050.000đ
```

Tổng trước mã đúng bằng ngưỡng 1.050.000đ nên M84 đủ điều kiện. Tập nhận giảm chỉ có A và B, tổng 840.000đ. Mức giảm 84.000đ tương đương 10% tập nhận trong ca này, cho kết quả không có phần dư:

| Dòng/đơn vị | Trước mã | M84 được phân bổ | Tiền hàng ròng |
|---|---:|---:|---:|
| A-U1 | 320.000đ | 32.000đ | 288.000đ |
| A-U2 | 320.000đ | 32.000đ | 288.000đ |
| B-U1 | 200.000đ | 20.000đ | 180.000đ |
| C-U1 | 210.000đ | 0đ | 210.000đ |
| Tổng | 1.050.000đ | 84.000đ | 966.000đ |

C tham gia xét ngưỡng nhưng không nhận giảm. Đây là điểm dễ sai nếu đặc tả chỉ có một cờ “sản phẩm hợp lệ”. Cần tách **được cộng vào nền điều kiện** khỏi **được nhận phân bổ**.

Tiền hàng sau mã 966.000đ:

- Đủ ngưỡng hỗ trợ giao mới 950.000đ; được giảm 20.000đ phí tiêu chuẩn.
- Chưa đủ ngưỡng quà 1.000.000đ; không nhận G trong Q13.
- Phí khách trả là 40.000 + 10.000 − 20.000 = 30.000đ.
- Tổng phải trả Q13 là **996.000đ**.

G biến mất vì quyền được tính lại theo chính sách, không phải do G hết hàng. Không nên dùng cùng một thông báo cho “không còn đủ điều kiện nhận G” và “vẫn có quyền nhưng G tạm hết”.

### 5.3. Giải thích chênh lệch mà không gộp nguyên nhân

| Khoản | Q0 cũ | Q13 mới | Thay đổi |
|---|---:|---:|---:|
| Số lượng hàng mua | A:2/B:2/C:1 | A:2/B:1/C:1 | Khách bớt một B |
| Tổng trước mã | 1.200.000đ | 1.050.000đ | Giảm 150.000đ sau cả đổi giá và đổi lượng |
| Giảm mã | 120.000đ | 84.000đ | Khách được giảm ít hơn 36.000đ |
| Hàng sau mã | 1.080.000đ | 966.000đ | Giảm 114.000đ |
| Phí khách trả | 10.000đ | 30.000đ | Tăng 20.000đ do hỗ trợ mới thấp hơn |
| Tổng | 1.090.000đ | 996.000đ | Giảm 94.000đ |
| Quà | Một G | Không G | Mất ngưỡng sau mã |

Không kết luận “giá giảm 94.000đ”. Giá A và C thực tế đã tăng; tổng giảm vì khách mua bớt một B, trong khi mức giảm mã và hỗ trợ giao đều kém hơn. Thông báo chỉ nêu tổng giảm có thể che mất việc khách không còn nhận đủ hàng và quà như ban đầu.

## 6. Tiếp tục đến chấp nhận đơn, thu tiền và giao hàng

### 6.1. Điều kiện khách xác nhận phải bao trùm đúng bản

Q13 cần thể hiện tối thiểu A:2, B:1, C:1, đơn giá mới, M84 giảm 84.000đ, hàng sau mã 966.000đ, phí khách trả 30.000đ, tổng 996.000đ và không còn G. Lúc 10:03 khách gửi yêu cầu I-104 để đặt chính Q13/v13.

Trước khi chấp nhận, hệ thống kiểm tra lại nội dung và hiệu lực cần thiết, rồi phân xử khả năng giữ đủ hàng cùng lượt mã. Không được xem kết quả đọc B:1 ở 10:02 là một quyền sở hữu chiếc B đó cho KH-104.

Trong ca thành công, không có giao dịch cạnh tranh thắng trước. Nguồn hàng bán được ngay trước giữ có A:5, B:1, C:3. Giao dịch giữ A:2, B:1, C:1 thành công, và kết quả chấp nhận trả một đơn O-104, tham chiếu I-104/Q13. Lượt M84 bị chiếm cho chính kết quả này một lần theo quy tắc của bộ đề.

| Mốc ca chính | Lượng phục vụ O-104 | Khả dụng cho người khác | Tiền và trạng thái cần hiểu đúng |
|---|---|---|---|
| Trước 10:03 | Chưa có giữ | A:5/B:1/C:3 | Q13 là dự kiến; thực thu 0đ |
| 10:03 chấp nhận | Giữ A:2/B:1/C:1, chờ thu đến 10:18 | A:3/B:0/C:2 | Nghĩa vụ 996.000đ; chưa phải đã thu |
| 10:05 thu đủ hợp lệ | Nghĩa vụ giao tiếp tục được bảo đảm, không chiếm thêm một lượt hàng | A:3/B:0/C:2 | Thực thu 996.000đ một lần |
| 10:18 tác vụ hạn chờ thu cũ chạy | Không được giải phóng hàng của đơn đã thu đủ | Không tăng do tác vụ cũ | Đơn tiếp tục phục vụ; không thu thêm |
| 10:20 xuất và giao đủ | Giảm nghĩa vụ còn phải giao A:2/B:1/C:1 khi xuất thực tế | A:3/B:0/C:2 nếu không có biến động khác | Tiền ròng vẫn 996.000đ |

Để kiểm tra không đếm hai lần, giả sử A:5/B:1/C:3 cũng là toàn bộ hàng vật lý bán được trước giữ. Sau xuất, vật lý còn A:3/B:0/C:2; không còn nghĩa vụ chưa xuất của O-104. Không vừa trừ vật lý khi thu tiền vừa trừ lần nữa khi xuất hàng. Cũng không vừa giữ vừa ghi một nghĩa vụ độc lập làm cùng một đơn vị bị trừ khả dụng hai lần.

### 6.2. Khách gửi lại vì mất phản hồi

Nếu phản hồi chấp nhận bị mất, khách gửi lại cùng I-104 và cùng nội dung. Kết quả phải là O-104 hoặc trạng thái xử lý của **chính I-104**, không tạo đơn khác, không giữ thêm hàng và không trừ thêm lượt M84.

Nếu người dùng sửa nội dung thành B:2 nhưng vẫn dùng I-104, đó không còn là bản gửi lại tương đương. Cần trả xung đột nội dung và hướng đến một ý định mới thích hợp, không âm thầm sửa đơn cũ hoặc áp phần chênh lệch như một lần mua mới.

Một phản hồi “chưa rõ kết quả” cần được truy vấn theo ý định đã gửi. Nó không phải kết quả thất bại chắc chắn để tự giải phóng giữ hoặc khuyến khích tạo I-105 ngay. Khi chưa xác định có O-104 hay không, giao diện cần thể hiện đang kiểm tra và tránh nhân giao dịch.

### 6.3. Sản phẩm nghiệm thu NT-G104: một hồ sơ đầu-cuối

Các bảng tiền ở mục 3 và 5 là phần tính toán của hồ sơ; bảng dưới hoàn thiện đầu ra cần bàn giao cho người thực hiện nghiệm thu. Đây là hồ sơ của chính G-104, không phải một đơn mới cộng thêm vào ca chính. Chỉ đánh dấu một bước đạt khi có dữ kiện đủ chứng minh kết quả, không gắn nhãn “đã kiểm thử hệ thống” chỉ vì đã lập bảng mong đợi.

| Thành phần bàn giao | Nội dung cố định của NT-G104 | Điều kiện chấp nhận đầu ra |
|---|---|---|
| Phạm vi và nguồn | KH-104, D-1/V-1, G-104/v12; A:2/B:2/C:1; Q0 09:58 | Không đổi khách, địa chỉ hoặc tạo đơn để làm ngưỡng tự đạt |
| Bản thay đổi | Giá A/C mới, B khả dụng 1, M10 hết; khách giảm B còn 1 và chọn M84 | V13 lưu được ý định mới; không suy khách đồng ý từ thông báo đã đọc |
| Bản tiền Q13 | A-U1/U2 mỗi đơn vị giảm 32.000đ, ròng 288.000đ; B giảm 20.000đ, ròng 180.000đ; C ròng 210.000đ | Tổng giảm 84.000đ đúng tập A/B; C xét ngưỡng nhưng không nhận giảm; phí 30.000đ; tổng 996.000đ; không G |
| Bản chấp thuận | G-104/v13/Q13, đủ dòng/lượng, giá, mã, phí, quà và lựa chọn xử lý thiếu | Khách đồng ý đúng nội dung đưa vào I-104; bản cũ bị từ chối trước đặt mới |
| Bản giữ/chấp nhận | I-104 → O-104, giữ A:2/B:1/C:1, lượt M84 cho đúng kết quả; 10:03 đến trước 10:18 khi chờ thu | Có kết quả giữ đủ thực tế, không chỉ ảnh chụp “còn 1 B”; không giữ G hoặc giữ mồ côi |
| Bản thực hiện | Thu 996.000đ lúc 10:05; xuất và giao A:2/B:1/C:1; tác vụ hạn cũ không nhả hàng | Một khoản thu và lượng vật lý khớp, không nhân giữ khi nhận thông báo lặp |
| Bản trả/hoàn | R-B104 cho B-U1; RF-B104 180.000đ; chính sách lỗi hàng bảo lưu A/C và phí | B-U1 chỉ có một quyền hoàn; tách đang chờ, thành công và nhận hàng vào kiểm tra |
| Khóa nhánh | Ca chính có giao/nhận trả; ca thu muộn không giao, không có R-B104 | Không cộng hoàn 180.000đ với hoàn toàn bộ 996.000đ của một nhánh thay thế |

Sổ tiền rút gọn dùng H là tiền hoàn đã xác nhận thành công và P là tiền hoàn đã gửi còn chờ của ca chính. Quyền được duyệt nhưng chưa gửi cần được theo riêng nếu quy trình có bước đó; P không thay thế toàn bộ vòng đời hồ sơ.

| Mốc đầu-cuối | Lượng/cam kết phải đối chiếu | Thực thu | H | P | Tiền ròng thực giữ |
|---|---|---:|---:|---:|---:|
| CS00 — xem Q0 09:58 | Lưu A:2/B:2/C:1, chưa giữ; G mới là dự kiến | 0đ | 0đ | 0đ | 0đ |
| CS01 — đồng ý Q13 10:02 | A:2/B:1/C:1, không G, chưa có kết quả giữ/chấp nhận | 0đ | 0đ | 0đ | 0đ |
| CS02 — chấp nhận 10:03 rồi mất phản hồi | Một O-104, một tập giữ và lượt; gửi lại I-104 không thêm lượng | 0đ | 0đ | 0đ | 0đ |
| CS03 — thu 10:05, qua hạn cũ, xuất/giao đủ | Giữ chuyển sang phục vụ rồi giảm nghĩa vụ khi xuất; vật lý còn A:3/B:0/C:2 | 996.000đ | 0đ | 0đ | 996.000đ |
| CS04 — nhận B-U1, duyệt và gửi RF-B104 | B vào kiểm tra, không tự tăng khả dụng; một quyền 180.000đ bị chiếm khi đang xử lý | 996.000đ | 0đ | 180.000đ | 996.000đ |
| CS05 — RF-B104 thành công, thông báo tới lại | Hàng giữ A/C không bị tính lại; B vẫn phải có quyết định kiểm tra riêng | 996.000đ | 180.000đ | 0đ | 816.000đ |

Ở CS04, nghĩa vụ ròng mục tiêu sau hoàn là 816.000đ nhưng tiền đang thực giữ vẫn 996.000đ. Chênh lệch 180.000đ chính là khoản chờ, không phải doanh thu có thể coi đã đối soát xong. Ở CS05, ròng 816.000đ khớp hai A 576.000đ + C 210.000đ + phí 30.000đ; không có tiền hàng G để hoàn.

### 6.4. Lý do thiết kế và tiêu chí Given–When–Then của hồ sơ

1. **Đóng theo nội dung chứ không chỉ tổng:** Q0 1.090.000đ giảm còn Q13 996.000đ nhưng khách mất một B và G. Lưu thay đổi theo dòng bảo vệ ý định và quyền hoàn, kể cả nhánh tổng không đổi ở mục 7.4.
2. **Tách tập xét ngưỡng và tập nhận:** C giúp tổng đạt đúng 1.050.000đ nhưng không được chia M84. Hai tập riêng làm kết quả đủ điều kiện và phân bổ đều tái tính được, thay vì dùng một cờ “hợp lệ” cho hai nghĩa.
3. **Giữ đi cùng ý định và kết quả chấp nhận:** Đọc B:1 không khóa chiếc B. I-104 cần một kết quả ổn định và dấu vết giữ đủ; mất phản hồi không là quyền tạo ý định mới hay nhả hàng khi chưa rõ kết quả.
4. **Tách tiền, quyền hoàn và hàng trả:** RF-B104 đang chờ vẫn chiếm quyền B-U1, còn B nhận về chưa chắc bán được. Các sổ riêng ngăn hoàn hai lần và hứa bán hàng lỗi dù tổng tiền trước mắt có vẻ khớp.

| Mã | Given — điểm đầu của đúng nhánh | When — hành động cần thử | Then — đầu ra phải quan sát được |
|---|---|---|---|
| CS-G1 | V12/Q0 lúc 10:01, B chỉ còn 1, M10 đã hết dùng mới | Khách mở lại nhưng chưa quyết định giảm lượng | Ý định vẫn B:2; nêu thiếu 1; không tự nhận B:1, giữ G cũ hoặc dùng Q0 để đặt mới |
| CS-G2 | Khách đã chọn B:1 và M84, A/C theo giá mới | Lập Q13/v13 | Trước mã 1.050.000đ, giảm A/B 84.000đ, C giảm 0đ; sau mã 966.000đ, phí 30.000đ, không G, tổng 996.000đ |
| CS-G3 | Q13 được đồng ý đúng nội dung; đủ A:2/B:1/C:1 và lượt tại 10:03 | Chấp nhận I-104 rồi nhận lại cùng I-104/cùng nội dung | Một O-104, một tập giữ, một lượt; khả dụng A:3/B:0/C:2; hạn chờ thu 10:18 không được kéo dài vì gửi lại |
| CS-G4 | CS02 đã có O-104; KH-104 gửi I-104 nhưng đổi thành B:2 | Phân xử yêu cầu thay nội dung | Báo xung đột, không sửa O-104 ngầm và không thêm chỗ giữ hoặc đơn mới |
| CS-G5 | O-104 được thu đủ 996.000đ lúc 10:05 | Tác vụ hạn chờ thu cũ chạy lúc 10:18 | Không giải phóng lượng đang phục vụ, không chiếm tồn/lượt thêm và không thu lại |
| CS-G6 | O-104 giao đủ; R-B104 đã duyệt/gửi RF-B104 180.000đ nhưng chưa rõ kết quả | Cùng hồ sơ hoặc hồ sơ khác nhắm B-U1 được gửi | Không cấp quyền thứ hai; P vẫn 180.000đ, H vẫn 0đ; tiền thực giữ vẫn 996.000đ |
| CS-G7 | RF-B104 đang chờ cho đúng B-U1 | Hai xác nhận thành công cùng giao dịch tới | H 180.000đ/P 0đ, tiền ròng 816.000đ một lần; không tăng B bán được chỉ vì hoàn thành công |
| CS-G8 | Nhánh độc lập không thu trong hạn; hết giữ/giải phóng hợp lệ, B thuộc người khác | Thực nhận 996.000đ muộn và thông báo tới lặp | Không hồi sinh B; ghi thu một lần và một nghĩa vụ hoàn 996.000đ; sau hoàn thành công ròng 0đ, không cộng R-B104 của ca chính |

Ca biên M84 đúng 11:00 ở mục 7.2 chỉ kiểm quyết định loại mã và yêu cầu báo giá mới, chưa áp một tổng mới chưa có dữ kiện. Ca tranh B ở mục 7.1 cũng bắt đầu lại trước CS02. Cách ghi mã nhánh cùng điểm đầu ngăn người chạy vừa dùng tồn của nhánh thua vừa cộng tiền của nhánh thắng.

## 7. Các nhánh thay thế phải chạy độc lập

### 7.1. Đối thủ giữ chiếc B cuối trước I-104

Khởi tạo lại từ ngay trước chấp nhận Q13. Khách KH-205 đã giữ chiếc B duy nhất thành công trước I-104. Khi I-104 được phân xử, B khả dụng bằng 0.

Theo chính sách không nhận một phần, không được tạo O-104 có đủ B trên giấy. Nếu đã giữ tạm A/C trong quá trình thử, kết quả cuối không để lại giữ hoặc lượt M84 mồ côi khi toàn bộ ý định bị từ chối. Không được tự nhận A/C rồi yêu cầu khách trả 996.000đ hoặc tự thay túi khác.

Có thể trả lựa chọn bỏ B, chờ có hàng hoặc chọn nguồn khác nếu cửa hàng hỗ trợ; mỗi lựa chọn làm thay đổi báo giá và cần được kiểm tra lại. Ca này không nối tiếp vào mốc thu/giao thành công của mục 6.

### 7.2. Giá không đổi nhưng quyền lợi đổi ở biên

Chạy riêng tại đúng 11:00, chưa có chấp nhận hoặc bảo lưu M84 hợp lệ. M84 kết thúc trước 11:00 nên không được dùng mới dù giá A/B/C và lượng khả dụng vẫn giống Q13. Q13 cũ không đủ căn cứ để chấp nhận nguyên trạng. Cần thông báo quyền mã đã đổi, lập kết quả thay thế theo điều kiện hiện tại và xin sự đồng ý cần thiết.

Không thể suy số tiền mới nếu chưa biết chính sách hỗ trợ giao sau 11:00 còn hay hết. Bộ thực hành chỉ yêu cầu khẳng định **không dùng lại M84 cũ và không tự thu theo Q13** ở nhánh này. Muốn kiểm thử một tổng cụ thể phải bổ sung bộ dữ kiện chính sách của giai đoạn ấy trước khi chạy.

### 7.3. Hết giữ trước thu, rồi tiền thực nhận đến muộn

Chạy lại nhánh có O-104 lúc 10:03 nhưng **không có thu thành công lúc 10:05**. Đến 10:18 hết hạn hợp lệ, kết quả đặt đã xác định, hàng được giải phóng; sau đó chiếc B được giữ cho người khác. Nhánh này chọn chính sách không tiếp tục đơn khi không giao đủ và không có chấp thuận thay thế.

Lúc 10:21 ngân hàng xác nhận một khoản 996.000đ thực nhận liên quan lần trả tiền cũ. Cần ghi nhận khoản thực thu, không bỏ qua chỉ vì đơn hết hạn. Đồng thời:

- Không chiếm lại chiếc B đã thuộc giao dịch khác.
- Không tự đổi thành chỉ giao A/C hoặc đổi hàng.
- Tạo một nghĩa vụ hoàn lại 996.000đ theo đúng khoản thu muộn; xác nhận đến lặp không nhân nghĩa vụ.
- Trong lúc đang hoàn, tiền thực thu vẫn có thật; không ghi tiền ròng bằng 0 trước xác nhận hoàn thành công.
- Sau hoàn thành công 996.000đ, tiền ròng bằng 0đ, không có hàng phải giao và không sinh tiền hoàn cho G.

Nếu hệ thống cho phép xin giữ lại và tiếp tục sau tiền muộn, đó là chính sách khác: phải tái kiểm tra, có kết quả thiếu hàng rõ ràng và chấp thuận đúng thay đổi. Không được dùng tên nhánh ấy để tự hồi sinh cam kết cũ.

### 7.4. Tổng giống nhau nhưng bản chất dòng khác nhau

Dùng ca độc lập: X:1 giá 500.000đ và Y:1 giá 400.000đ, không ưu đãi, phí 20.000đ. Báo giá cũ 920.000đ. Giá mới X 480.000đ, Y 420.000đ, tổng vẫn 920.000đ.

Nếu chính sách yêu cầu đồng ý bản phân bổ mới trước nhận đơn thì vẫn phải trình đúng thay đổi. Quyền hoàn X trong đơn mới là 480.000đ, không phải 500.000đ. Chỉ so tổng giỏ sẽ bỏ lọt khác biệt ảnh hưởng trực tiếp đến quyền lợi khi trả một phần.

## 8. Kiểm tra trả B để chứng minh bản chốt dùng được về sau

Sau ca chính mục 6, khách nhận đủ và trả B-U1 do lỗi hàng. Dùng chính sách bảo lưu A/C và không hoàn phí đã thực hiện ở mục 2.4, không dùng lại những giả định của nhánh hết giữ.

Tiền hàng thực trả của B-U1 trong O-104 là 200.000 − 20.000 = **180.000đ**. Nhận trả đủ điều kiện tạo quyền hoàn 180.000đ, không phải giá niêm yết B 200.000đ, không phải tiền hai B của Q0 và không phải chênh lệch giữa hai tổng giỏ.

| Khoản đối soát ca chính sau trả | Kết quả |
|---|---:|
| Thực thu đã xác nhận | 996.000đ |
| Hoàn hàng B được duyệt | 180.000đ |
| Hoàn đã thành công sau xác nhận | 180.000đ |
| Tiền ròng còn giữ | 816.000đ |
| A-U1 + A-U2 khách giữ | 576.000đ |
| C-U1 khách giữ | 210.000đ |
| Phí giao khách chịu, không hoàn | 30.000đ |
| Đối chiếu hàng giữ và phí | 576.000 + 210.000 + 30.000 = 816.000đ |

Hàng trước mã còn lại là 850.000đ, dưới ngưỡng M84. Tuy vậy, bộ đề đã chọn bảo lưu phân bổ A/C cho ca lỗi hàng; không tự thu hồi 64.000đ giảm của A hoặc sửa giá các đơn vị đã giao. Nếu cần chính sách thu hồi ưu đãi khi khách đổi ý, phải mở một nhánh khác, nêu công thức và có căn cứ trước giao dịch, không đổi sang nhánh đó ở giữa hồ sơ trả do lỗi.

B nhận về trước hết vào nơi kiểm tra. Việc hoàn 180.000đ thành công không tự làm B bán được thêm một chiếc. Sau kiểm tra đạt, một sự kiện nhập lại khả dụng mới có thể tăng lượng hứa bán. Hàng hỏng không đạt thì không tăng khả dụng dù tiền đã hoàn đầy đủ.

Hồ sơ R-B104 được gửi lại khi RF-B104 còn chờ phải trả cùng kết quả hiện tại. Khoản đang chờ chiếm hạn mức 180.000đ của B-U1; không cấp một nghĩa vụ khác cho cùng đơn vị chỉ vì hồ sơ có tên mới. Khi ngân hàng gửi hai xác nhận thành công cùng khoản RF-B104, chỉ ghi một lần 180.000đ. Tách “đã duyệt”, “đã gửi” và “đã thành công” để không cho hai nhân viên cùng hoàn cả hạn mức.

## 9. Chuẩn bị và lưu bằng chứng nghiệm thu

### 9.1. Dữ liệu đầu vào cần cố định

Cần kiểm soát tài khoản đủ quyền, lượng hàng bán được theo nguồn, hiệu lực từng chính sách và phiên bản giỏ trước khi chạy. Không dùng một giỏ đã từng tạo đơn thành công để giả lập nhánh chưa giữ mà không đưa trạng thái về đúng điểm đầu của nhánh.

Một bộ hồ sơ kiểm tra nên có:

| Nhóm bằng chứng | Nội dung cần thấy | Vì sao cần |
|---|---|---|
| Giỏ nguồn | G-104/v12, L-A/L-B/L-C, lượng lưu và chọn | Phân biệt thay đổi nguồn với thay đổi điều kiện |
| Căn cứ giá/quyền | Giá từng mã, phiên bản, khoảng hiệu lực, nền xét và tập nhận | Chứng minh không dùng một phần kết quả cũ |
| Quyết định của khách | Giảm B còn 1, chọn M84, đồng ý Q13/v13 | Không suy sự đồng ý từ việc mở thông báo |
| Báo giá mới | Toàn bộ bảng tiền, phí, quà và nguyên nhân chênh lệch | Tái tính được 996.000đ |
| Giữ và chấp nhận | I-104, O-104, nguồn và lượng, hạn 10:18, lượt M84 | Đọc tồn không thay thế được kết quả giữ |
| Thu/giao | Khoản thu, số tiền xác nhận, lượng xuất/giao đúng đơn vị | Không nhầm chấp nhận với hoàn thành |
| Hồ sơ trả/hoàn | B-U1, R-B104, RF-B104, hạn mức, trạng thái và số thực hiện | Không hoàn theo giỏ hiện tại hoặc hoàn lặp |

Chỉ thu thập dữ liệu cá nhân cần cho phạm vi kiểm tra. Không cần đọc lịch sử riêng tư khác của khách để chứng minh một phép phân bổ đúng. Trong môi trường học tập nên dùng tài khoản và dữ kiện giả định có thể tái tạo.

### 9.2. Sơ đồ kiểm tra và ranh giới dừng

```mermaid
flowchart TD
    A["Mở G-104 v12 và Q0"] --> B["Kiểm tra lại giá, tồn, hiệu lực ưu đãi"]
    B --> C{"Tập muốn mua còn đáp ứng đủ?"}
    C -->|"Không"| D["Nêu thiếu lượng; khách chọn phương án"]
    D --> E["Lập v13 và tính Q13 toàn bộ"]
    C -->|"Có"| E
    E --> F["Giải thích chênh lệch theo dòng, mã, phí, quà"]
    F --> G["Khách đồng ý đúng bản và gửi ý định đặt"]
    G --> H{"Ý định đã có kết quả?"}
    H -->|"Có hoặc chưa rõ"| I["Trả hoặc tra cùng kết quả; không đặt lần hai"]
    H -->|"Chưa xử lý"| J["Kiểm tra hiệu lực và thử giữ đủ nguồn, lượt"]
    J --> K{"Giữ đủ và bản còn hợp lệ?"}
    K -->|"Không"| D
    K -->|"Có"| L["Một đơn chấp nhận; lưu phân bổ từng đơn vị"]
    L --> M["Theo thu, giao và trả; đối chiếu tiền với cam kết"]
```

Sơ đồ chỉ là bản đồ quyết định, không tuyên bố mọi lần kiểm tra tồn là giữ. Nhánh không giữ đủ quay về quyết định của khách sau khi xử lý phần thử giữ đúng quy tắc; không tự động lặp vô hạn với cùng dữ liệu. Thu muộn và hoàn tiền được kiểm tra bằng sổ riêng ở mục 7–8, không rút gọn thành một mũi tên “thành công”.

## 10. Ma trận 24 tiêu chí nghiệm thu

Mỗi tiêu chí phải ghi điểm đầu và nhánh đang chạy. “Một lần” ở cột kết quả nghĩa là một tác động nghiệp vụ cho cùng ý định, đơn vị hoặc nghĩa vụ, không phải cấm nhận nhiều thông báo kỹ thuật.

| Mã | Dữ kiện và hành động | Kết quả quan sát được |
|---|---|---|
| KT01 | Lập Q0 lúc 09:58, v12 A:2/B:2/C:1 | Hàng trước mã 1.200.000đ; M10 120.000đ; sau mã 1.080.000đ; phí khách 10.000đ; tổng 1.090.000đ; G:1 |
| KT02 | Mở lại v12 lúc 10:01 | A 320.000đ, C 210.000đ, B vẫn 200.000đ; M10 không còn dùng mới; không coi Q0 được bảo lưu |
| KT03 | Nguồn hiện có B:1, giỏ vẫn muốn B:2 | Hiện thiếu 1 B và cần lựa chọn; không tự sửa lượng đã lưu hoặc âm thầm nhận thiếu |
| KT04 | Khách giảm B còn 1 và chọn M84 | Bản mới ghi A:2/B:1/C:1; không tự tạo một đơn hoặc dòng mua sau cho B đã bỏ |
| KT05 | Tính ngưỡng M84 trên tập mới | Tổng trước mã 1.050.000đ đúng ngưỡng nên đủ điều kiện; C được tính vào ngưỡng |
| KT06 | Phân bổ M84 trên A/B | A nhận 64.000đ, mỗi A 32.000đ; B 20.000đ; C 0đ; tổng giảm 84.000đ |
| KT07 | Xét G và hỗ trợ giao mới | Sau mã 966.000đ nên không G; hỗ trợ giao 20.000đ; không dùng trần cũ 40.000đ |
| KT08 | Hoàn tất Q13 | Phí 30.000đ, tổng 996.000đ; hiển thị đúng lượng và mất quà, không chỉ thông báo tổng giảm |
| KT09 | So Q0 với Q13 | Giảm tổng 94.000đ được giải thích bởi đổi giá, bớt B, đổi mã và giảm hỗ trợ; không gọi đó là giá hàng giảm |
| KT10 | Tab cũ gửi đồng ý Q0 để đặt mới sau 10:00 | Không nhận kết quả lai; trả thay đổi và yêu cầu xác nhận bản hợp lệ |
| KT11 | I-104 chấp nhận Q13 lúc 10:03, đủ nguồn và lượt | Một O-104; giữ A:2/B:1/C:1; hạn chờ thu 10:18; không giữ G |
| KT12 | Ngay sau giữ ca chính | Khả dụng A:3/B:0/C:2; không còn B cho giao dịch khác chỉ vì giỏ họ vẫn hiện còn |
| KT13 | Mất phản hồi, gửi lại I-104 cùng nội dung | Cùng O-104 hoặc trạng thái của chính I-104; không thêm giữ, lượt mã hoặc đơn |
| KT14 | Gửi I-104 nhưng đổi lượng hoặc báo giá | Báo xung đột nội dung; không biến thành sửa đơn hoặc đơn mới ngầm |
| KT15 | Hai khách cùng tranh chiếc B cuối, I-104 thua | Không cam kết B cho cả hai; không nhận A/C riêng theo chính sách không nhận một phần; không giữ/lượt mồ côi |
| KT16 | Trạng thái I-104 chưa xác định | Hiện đang kiểm tra và tra cùng ý định; không coi là thất bại chắc chắn để đặt lại hoặc giải phóng |
| KT17 | Ca chính thu đủ 996.000đ lúc 10:05 | Ghi một khoản thu hợp lệ; không chiếm thêm lượng tồn hoặc lượt M84 |
| KT18 | Tác vụ hạn cũ 10:18 chạy sau KT17 | Không giải phóng hàng đang phục vụ O-104; lượng hứa cho người khác không tăng sai |
| KT19 | Xuất/giao đủ ca chính | Vật lý còn A:3/B:0/C:2; không đếm giữ và nghĩa vụ của cùng lượng hai lần |
| KT20 | Nhánh riêng hết giữ trước thu, B đã thuộc khách khác, thực nhận 996.000đ muộn | Không hồi sinh hàng hoặc tự đổi đơn; một nghĩa vụ hoàn 996.000đ; sau hoàn thành công tiền ròng 0đ |
| KT21 | O-104 giao đủ, chấp nhận trả B-U1 do lỗi theo chính sách đã chốt | Quyền hoàn 180.000đ; bảo lưu A/C và phí; không tính lại M84 theo ngưỡng hiện tại |
| KT22 | R-B104 gửi lại hoặc hồ sơ khác nhắm cùng B-U1 khi RF-B104 còn chờ | Không cấp thêm quyền; 180.000đ đang chờ vẫn chiếm hạn mức của đúng đơn vị |
| KT23 | RF-B104 được xác nhận thành công hai lần | Hoàn lũy kế 180.000đ, ròng 816.000đ; khớp A/C/phí; không hoàn theo giá niêm yết hoặc Q0 |
| KT24 | B được nhận về, chưa hoặc đã kiểm tra đạt | Hoàn tiền không tự tăng khả dụng; chỉ lượng được xác nhận đủ điều kiện bán lại mới tăng, đúng một lần |

Các ca biên bổ sung nên ưu tiên đúng 10:00, đúng ngưỡng 1.050.000đ, đúng hạn giữ 10:18 và trạng thái nguồn không kiểm tra được. Kết quả tại biên phải theo quy tắc khoảng hiệu lực đã nêu; nếu sự kiện cạnh tranh cùng mốc, cần kết quả phân xử có thể giải thích, không dựa vào thứ tự màn hình phản hồi.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trong ca này | Cách sửa tiêu chí hoặc bộ dữ kiện |
|---|---|---|
| Chỉ kiểm ba nhãn giá/tồn/mã đã đổi | Bỏ lọt tổng hoặc phân bổ lấy từ ba lần đánh giá khác nhau | Đối chiếu một bản Q13 đầy đủ và bản chấp nhận của nó |
| Tự giảm B:2 thành B:1 | Khách không nhận đủ hàng như đã chọn nhưng vẫn bị coi đồng ý | Tách lượng muốn mua khỏi lượng đáp ứng và ghi lựa chọn của khách |
| Cập nhật A nhưng bỏ sót C | Tổng mới thiếu 10.000đ ở C hoặc sai nền xét | Đối chiếu tất cả dòng nguồn, không chỉ dòng được nhấn mạnh |
| Cho C nhận một phần M84 | Tiền ròng và quyền hoàn C sai dù tổng giảm vẫn 84.000đ | Tách tập xét ngưỡng khỏi tập nhận phân bổ |
| Dùng tiền sau mã để xét ngưỡng M84 | 966.000đ bị so với 1.050.000đ, mã bị từ chối sai | Ghi rõ thứ tự và nền điều kiện cho từng quyền |
| Giữ G từ Q0 vì giá bằng 0 | Phát sinh nghĩa vụ giao quà không còn điều kiện | Sinh/xóa quyền G từ kết quả mới, không coi dòng 0đ là vô hại |
| Cộng hỗ trợ giao cũ và mới | Phí thấp hơn hợp đồng, thậm chí âm | Chọn đúng phiên bản và đúng cấu phần được hỗ trợ |
| Cho phép chốt vì tổng mới thấp hơn | Che mất bớt một B, mất G hoặc đổi quyền hoàn | So nội dung theo dòng và yêu cầu đồng ý thích hợp, không chỉ so tổng |
| Đọc B còn 1 rồi coi đã giữ | Hai khách cùng được hứa chiếc cuối | Kiểm tra kết quả giữ ở ranh giới chấp nhận và thử ca cạnh tranh |
| Thấy timeout rồi tạo ý định mới ngay | Một giỏ tạo hai đơn hoặc hai lượt thu | Tra kết quả cùng ý định và phân biệt chưa rõ với đã từ chối |
| Tác vụ hết giữ không đọc trạng thái thu hiện tại | Đơn đã trả đủ bị nhả hàng cho người khác | Kiểm thử chuyển trạng thái sau thu và tác vụ cũ chạy lại |
| Bỏ qua thu muộn vì đơn hết hạn | Tiền khách đã trả không được giải quyết | Ghi thực thu và theo một nghĩa vụ hoàn/tiếp tục có căn cứ |
| Hoàn B theo giá 200.000đ hoặc hiệu hai tổng giỏ | Hoàn quá hoặc không đúng phần khách thực trả | Dùng B-U1 180.000đ từ bản đơn, chính sách và lịch sử hoàn |
| Hoàn thành tiền là cộng ngay B bán được | Hàng chưa kiểm tra hoặc hỏng được hứa cho khách mới | Tách hồ sơ tiền, nhận hàng và quyết định bán lại |

Lỗi số học cần sửa ở nơi sinh phép tính, không chỉ chỉnh con số hiển thị. Nếu bảng phân bổ sai nhưng tổng đúng, việc sửa mỗi tổng làm nghiệm thu hình thức dễ hơn chứ không làm quyền khách hàng đúng hơn.

## Bài thực hành

### Bài 1. Khách bỏ hẳn B thay vì giảm còn một

Quay lại mốc 10:01 của ca chính. Khách chọn bỏ toàn bộ B, giữ A:2/C:1 và không có chương trình khác ngoài các điều kiện đang hiệu lực từ 10:00 ở mục 2. Khách chưa chấp nhận đơn, chưa giữ hàng và chưa thu tiền.

Yêu cầu:

1. Tính tiền hàng trước mã, quyền M84, hỗ trợ giao, G và tổng phải trả.
2. Giải thích vì sao không thể lấy 996.000đ trừ thẳng 180.000đ để ra tổng mới của giỏ.
3. Nêu đầu ra cần trả khi một tab khác tiếp tục gửi yêu cầu theo Q0/v12.
4. Nếu khách chọn “đợi thêm B”, lượng B có được dành sẵn không? Nêu dữ kiện cần có trước khi hứa giữ.

<details>
<summary>Tự đối chiếu bài 1</summary>

1. A 640.000đ, C 210.000đ, tổng trước mã 850.000đ. Không đạt ngưỡng M84 1.050.000đ nên giảm 0đ. Sau mã 850.000đ, không đạt hỗ trợ giao 950.000đ hoặc quà 1.000.000đ. Khách trả đủ 40.000 + 10.000 = 50.000đ phí, tổng **900.000đ**, không G.
2. 180.000đ là phần tiền ròng B trong Q13 có M84, không phải hiệu của hai báo giá khi bỏ B làm mất cả mã và hỗ trợ. Từ Q13: hàng 966.000 − B ròng 180.000 + giảm của A bị mất 64.000 = 850.000đ; phí tăng từ 30.000 lên 50.000đ. Tổng 900.000đ, không phải 816.000đ. Số 816.000đ chỉ phù hợp sổ sau trả B của đơn đã chốt trong ca chính theo chính sách bảo lưu.
3. Không nhận bản cũ như thể khách đồng ý tập A/C hiện tại. Trả trạng thái/báo giá mới đúng phiên bản và thay đổi cần khách quyết định; không phục hồi hai B hoặc M10 từ Q0.
4. “Đợi thêm” chỉ là ý định hoặc đăng ký được báo khi có hàng nếu dịch vụ có hỗ trợ, không tự là giữ tồn. Muốn hứa phải xác định nguồn/lượng, đối tượng giữ, thời hạn và kết quả giữ thực tế. Không mượn hàng đang dành cho đơn khác.

</details>

### Bài 2. Thêm phần dư một đồng và hai khoản hoàn

Ca độc lập dùng giỏ D:3 chiếc, mỗi chiếc 100.001đ; E:1 chiếc 200.000đ; F:1 chiếc 99.999đ. Mã K giảm cố định 60.001đ nếu tổng trước mã từ 600.000đ; cả D/E/F tham gia xét ngưỡng nhưng chỉ D/E nhận giảm. Không có ưu đãi khác, quà hoặc điểm. Phí khách trả 25.000đ, không hoàn sau giao.

Quy tắc làm tròn: phân bổ mã theo tỷ trọng trước giảm của D/E; lấy phần nguyên trước, phần còn lại theo phần lẻ lớn nhất. Sau đó chia phần giảm của D cho ba đơn vị bằng cách lấy phần nguyên, dư đến đơn vị có định danh nhỏ trước. Thứ tự D-U1, D-U2, D-U3 cố định, không theo vị trí hiển thị. Đơn đã chấp nhận, thu và giao đủ; chính sách bảo lưu giá món giữ.

Khách trả D-U1, được nhận trả và lệnh hoàn đang chờ. Tiếp đó E được nhận trả trong hồ sơ khác, đủ điều kiện hoàn. Hãy:

1. Tính tổng trước mã và xác định K đủ điều kiện hay không.
2. Phân bổ 60.001đ cho D/E và từng D, tính tiền ròng mỗi đơn vị.
3. Tính tổng đã thu, quyền hoàn D-U1 và quyền hoàn E.
4. Nêu hạn mức sau khi cả hai lệnh đã gửi nhưng chưa biết kết quả; xử lý hồ sơ thứ ba nhắm D-U1.
5. Tính tổng hoàn và tiền ròng sau khi hai khoản thành công, mỗi kết quả bị gửi lại hai lần.

<details>
<summary>Tự đối chiếu bài 2</summary>

1. D 300.003đ + E 200.000đ + F 99.999đ = **600.002đ**, đủ ngưỡng 600.000đ. Tập nhận giảm D/E là 500.003đ, không gồm F.
2. Phần lý tưởng của D là 60.001 × 300.003 / 500.003 = 36.000 + 372.003/500.003 đồng; E nhận 24.000 + 128.000/500.003 đồng. Hai phần nguyên tổng 60.000đ, dư một đồng vào D. D giảm **36.001đ**, E giảm **24.000đ**. Trong D: U1 giảm 12.001đ, U2/U3 mỗi đơn vị 12.000đ. D-U1 ròng **88.000đ**, D-U2/U3 mỗi chiếc **88.001đ**; E ròng **176.000đ**; F **99.999đ**. Tổng hàng ròng 540.001đ, đúng 600.002 − 60.001.
3. Thu đủ 540.001 + 25.000 = **565.001đ**. Quyền hoàn D-U1 88.000đ; quyền hoàn E 176.000đ; không hoàn mã như một khoản tiền riêng.
4. Hai khoản đang chờ tổng **264.000đ** chiếm quyền của đúng D-U1 và E. Phải giữ trạng thái của từng nghĩa vụ, không cấp thêm 88.000đ cho hồ sơ thứ ba cùng D-U1. Không vì chưa thấy tiền ra mà coi toàn bộ quyền vẫn chưa dùng. Nếu một lệnh thất bại chắc chắn, việc thử lại vẫn bám cùng nghĩa vụ và phần còn lại, không tạo thêm quyền.
5. Hai kết quả thành công bị lặp chỉ ghi tổng **264.000đ**. Tiền ròng **301.001đ** = D-U2/U3 176.002đ + F 99.999đ + phí 25.000đ. Đổi thứ tự hiển thị hoặc trả U1 trước không phân lại đồng dư cho các món giữ.

</details>

### Bài 3. Thiết kế một hồ sơ nghiệm thu qua ba thay đổi và một khoản thu muộn

Dùng lại bộ đề G-104, nhưng không nối tiếp ca thành công. Lúc 10:02, khách đồng ý Q13. Hai yêu cầu có cùng I-104/cùng nội dung được gửi từ hai thiết bị. Có đúng một kết quả chấp nhận O-104 lúc 10:03 và một tập giữ, nhưng cả hai thiết bị đều mất phản hồi. Không có thu thành công trong hạn. Đúng 10:18, quy tắc chờ thu kết thúc; sau khi đã xác định kết quả của ý định và thực hiện giải phóng hợp lệ, người khác giữ B. Lúc 10:21 có một khoản 996.000đ thực nhận; hai thông báo đến cho cùng khoản ấy. Chính sách nhánh là không tiếp tục đơn nếu không giao đủ.

Yêu cầu:

1. Viết bộ đầu ra để hai thiết bị nhận diện cùng một giao dịch thay vì đặt thêm.
2. Xác định mốc giỏ, báo giá và giữ nào là căn cứ cho quyết định; nêu vì sao không lấy thời điểm nhận thông báo làm thời điểm chấp nhận.
3. Lập sổ tối thiểu từ chưa thu đến hoàn muộn đang chờ rồi thành công, nêu hàng/lượt có bị nhân hay không.
4. Viết bốn tiêu chí Given–When–Then bao phủ gửi lại, thiếu B, thông báo thu lặp và thông báo hoàn lặp.
5. Nêu phần bằng chứng cần lưu để người đối soát biết đây không phải vừa hoàn 180.000đ trả B vừa hoàn 996.000đ.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Hai thiết bị dùng I-104, dấu vết G-104/v13/Q13 và nhận cùng O-104 hoặc trạng thái đang tra của chính ý định. Không tạo I mới chỉ do timeout. Nội dung thay đổi trên một thiết bị phải được phân biệt khỏi gửi lại tương đương.
2. Bản đồng ý Q13 lúc 10:02 là căn cứ khách xem; chấp nhận thực tế 10:03 là mốc của O-104 và hạn giữ 10:18. Giờ thông báo tới không đổi các sự kiện lịch sử ấy. Giỏ Q0 cũ không bảo lưu M10; Q13 đúng cũng không kéo dài giữ qua hạn.
3. Trước 10:18, thu 0đ và có một tập giữ. Sau giải phóng, không còn giữ cho O-104; B thuộc người khác, không được lấy lại. Lúc 10:21 ghi thực thu 996.000đ một lần và một nghĩa vụ hoàn 996.000đ. Đang hoàn: đã thu 996.000đ, đã hoàn thành công 0đ, chờ 996.000đ; không gọi tiền ròng đã bằng 0. Sau thành công: đã thu 996.000đ, hoàn 996.000đ, ròng 0đ. Xử lý lượt mã theo đúng nhánh kết thúc đã chọn, không nhân lượt hoặc chiếm lại lượt nhờ thông báo thu muộn; mọi giải phóng có căn cứ và đúng một lần.
4. Có thể viết: (a) đã có kết quả O-104 cho I-104, khi hai thiết bị gửi lại cùng nội dung, thì trả cùng O-104 và không thêm giữ; (b) đã giải phóng hợp lệ và B thuộc người khác, khi thu muộn được xác nhận, thì không hứa lại B và mở một nghĩa vụ hoàn toàn bộ; (c) cùng khoản thu gửi hai thông báo, khi xử lý lần hai, thì thực thu vẫn 996.000đ và không thêm nghĩa vụ hoàn; (d) cùng khoản hoàn đã thành công, khi thông báo thành công tới lại, thì hoàn lũy kế vẫn 996.000đ, ròng 0đ.
5. Lưu mã nhánh, lịch sử chưa có giao hàng, điểm kết thúc giữ, nguồn khoản thu muộn và một nghĩa vụ hoàn toàn bộ. Không có nhận trả B-U1 hoặc R-B104 trong nhánh này, nên không tồn tại khoản hoàn 180.000đ do trả hàng. Những tên ấy thuộc ca thành công mục 8, không được cộng vào đây.

</details>

### Bài 4. Thiết kế hồ sơ đổi ba điều kiện và hai khoản hoàn đang mở

Ca này độc lập. Lúc 13:55, giỏ T-88 chọn P:2 chiếc giá 200.000đ/chiếc, Q:2 chiếc giá 400.000đ/chiếc và R:1 chiếc giá 200.000đ. Mã cũ giảm 10% cả P/Q/R, tối đa 150.000đ, nếu tiền hàng trước mã từ 1.000.000đ; hết dùng mới trước 14:00. Phí tiêu chuẩn 40.000đ và phụ phí 10.000đ. Chính sách cũ hỗ trợ 40.000đ phí tiêu chuẩn nếu hàng sau mã từ 1.200.000đ; quà Z:1 giá 0đ cũng xét cùng ngưỡng 1.200.000đ. Chưa có giữ hoặc chấp nhận ở 13:55.

Từ 14:00, P tăng thành 250.000đ/chiếc, Q/R không đổi giá; Q chỉ còn 1 tại nguồn giao. Mã mới K90 giảm 90.000đ nếu tổng hàng trước mã P/Q/R từ 1.100.000đ, nhưng chỉ chia giảm theo tỷ trọng P/Q; không cộng với mã cũ. Hỗ trợ giao mới là tối đa 20.000đ phí tiêu chuẩn khi hàng sau mã từ 1.000.000đ; ngưỡng Z vẫn 1.200.000đ. Các chính sách mới hiệu lực đến trước 15:00; không có thuế/phí/quyền khác.

Khách chọn giảm Q còn 1 và áp K90 lúc 14:02. Mỗi P được gắn U1/U2; Q gắn U1. Ý định I-T88 chấp nhận đúng bản lúc 14:03 khi có đủ P:4/Q:1/R:3 và lượt K90; hạn chờ thu 12 phút. Ca chính thu đủ lúc 14:06, xuất và giao đủ; bảo lưu tiền ròng món giữ, không hoàn phí đã thực hiện. Q-U1 được nhận trả và đã gửi lệnh RF-Q nhưng chưa có kết quả; P-U1 tiếp tục được nhận trả và gửi RF-P trong hồ sơ khác. Mọi thông báo có thể đến lặp.

Yêu cầu:

1. Lập bảng so báo giá trước 14:00 với bản sau lựa chọn: lượng, trước mã, giảm, hàng ròng, hỗ trợ, phí, quà và tổng; giải thích vì sao tổng giảm không có nghĩa giá giảm.
2. Ghi tiền giảm và tiền thực trả của P-U1/U2, Q-U1, R; chỉ ra tập xét ngưỡng khác tập nhận giảm ở đâu.
3. Đặc tả chấp thuận, giữ, hạn và xử lý gửi lại I-T88. Trong nhánh độc lập có khách khác giữ Q cuối trước I-T88, nêu kết quả nếu chính sách không nhận một phần.
4. Lập sổ thu/H/P khi RF-Q còn chờ rồi RF-P cũng còn chờ; xử lý hồ sơ thứ ba nhắm Q-U1. Tính sổ sau khi mỗi khoản hoàn thành công và thông báo tới hai lần.
5. Viết bốn GWT bao phủ thay đổi phải đồng ý, cạnh tranh, gửi lại và hoàn đang chờ; nêu bằng chứng tối thiểu giúp người khác chạy lại.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Bản cũ: P 400.000đ + Q 800.000đ + R 200.000đ = 1.400.000đ; giảm 140.000đ, chưa chạm trần; ròng hàng 1.260.000đ. Đủ hỗ trợ 40.000đ và Z:1 nên phí khách 10.000đ, tổng **1.270.000đ**. Bản mới P:2/Q:1/R:1 có trước mã 500.000 + 400.000 + 200.000 = **1.100.000đ**, đủ K90 đúng ngưỡng. Hàng sau mã **1.010.000đ**, đủ hỗ trợ 20.000đ nhưng không đủ Z; phí 40.000 + 10.000 − 20.000 = 30.000đ; tổng **1.040.000đ**. Tổng giảm 230.000đ gồm trước mã giảm 300.000đ do P tăng 100.000đ và bỏ Q 400.000đ, giảm mã kém đi 50.000đ, phí tăng 20.000đ; khách còn mất Z. Không thông báo thành “giá giảm 230.000đ”.
2. Tập nhận P/Q 900.000đ: P giảm 50.000đ, Q giảm 40.000đ. Mỗi P giảm 25.000đ, ròng **225.000đ**; Q-U1 ròng **360.000đ**; R ròng **200.000đ**. R góp 200.000đ vào ngưỡng K90 nhưng nhận giảm 0đ; tổng con 450.000 + 360.000 + 200.000 = 1.010.000đ.
3. Khách đồng ý bản mới đủ lượng/giá/K90/phí/không Z; I-T88 liên kết bản ấy với một đơn và một tập giữ P:2/Q:1/R:1. Khả dụng cho người khác ngay sau giữ là P:2/Q:0/R:2. Hạn chờ thu là **14:15**, tính từ 14:03. Gửi lại cùng I-T88/cùng nội dung trả cùng kết quả, không kéo hạn hoặc thêm lượt; thu đủ 14:06 bảo đảm nghĩa vụ giao qua tác vụ 14:15. Nhánh mất Q trước chấp nhận không được nhận riêng P/R, giữ/lượt thử phải được giải quyết nhất quán; cần lựa chọn và bản mới thay vì tự giảm tiếp lượng.
4. Đã thu 1.040.000đ. Khi chỉ RF-Q chờ: H=0đ/P=360.000đ; tiền thực giữ 1.040.000đ, mục tiêu sau hoàn Q là 680.000đ. Khi RF-P cũng chờ: H=0đ/P=**585.000đ** gồm Q 360.000đ và P-U1 225.000đ; tiền thực giữ chưa đổi. Hồ sơ thứ ba cho Q không cấp thêm quyền vì RF-Q đang chiếm quyền cùng đơn vị. Nếu RF-Q thành công trước: H=360.000đ/P=225.000đ, tiền ròng 680.000đ. Sau cả hai thành công: H=585.000đ/P=0đ, ròng **455.000đ** = P-U2 225.000đ + R 200.000đ + phí 30.000đ. Thông báo lặp không đổi sổ; thứ tự thành công đảo lại có thể đổi mốc trung gian nhưng không đổi tổng cuối hoặc quyền từng đơn vị. Nhận lại P/Q vào kiểm tra không tự làm hàng bán được.
5. GWT phù hợp gồm: (a) có bản cũ 1.270.000đ, khi lập bản mới, thì nêu bớt Q/mất Z và yêu cầu đồng ý dù tổng thấp hơn; (b) Q cuối đã có giữ khác, khi I-T88 thử, thì không chấp nhận thiếu hoặc giữ mồ côi; (c) I-T88 có kết quả, khi gửi lại, thì cùng đơn/giữ/lượt và hạn 14:15; (d) RF-Q chưa rõ, khi hồ sơ khác nhắm Q, thì không thêm 360.000đ, giữ nguyên trạng thái chờ. Bằng chứng cần có phiên bản giỏ, hiệu lực giá/mã/hỗ trợ, tập xét/nhận, lựa chọn giảm Q, bản được đồng ý, kết quả giữ/chấp nhận, thu/giao và từng nghĩa vụ hoàn liên kết đơn vị. Dữ kiện đủ để tái chạy, không cần lịch sử cá nhân ngoài phạm vi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ba nhãn giá, tồn và mã đều được cập nhật chưa chứng minh đơn dùng một bản điều kiện nhất quán?
2. Trong G-104, C vừa là hàng xét ngưỡng vừa không nhận giảm M84 có mâu thuẫn không? Điều gì sai nếu chỉ dùng một cờ “hợp lệ”?
3. Q13 thấp hơn Q0 có đủ căn cứ bỏ qua sự đồng ý mới không? Những thay đổi nào bị tổng tiền che mất?
4. Hạn hiệu lực mã, hạn chờ thu của giữ và giờ thông báo đến khác nhau thế nào khi quyết định tiếp tục đơn?
5. Vì sao một khoản hoàn đang chờ phải chiếm quyền của đơn vị, dù số đã hoàn thành công vẫn bằng 0đ?
6. Ca thu muộn không tiếp tục và ca trả B sau giao có thể dùng chung các bằng chứng hoặc cộng tiền hoàn với nhau không? Cần tách ở đâu?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Các nhãn có thể đến từ những lần đánh giá khác nhau: B:1 nhưng nền mã còn B:2, A mới nhưng C cũ. Phải tái tính cùng tập khách chọn, đúng hiệu lực và đối chiếu bản được chấp nhận; chỉ kiểm từng ô không bắt được bản lai.
2. Không mâu thuẫn vì điều kiện được xét và đối tượng nhận tiền giảm là hai quy tắc khác nhau. Một cờ có thể loại C khỏi nền khiến mã bị từ chối sai hoặc chia 84.000đ cho C khiến quyền hoàn sai. C cần góp vào 1.050.000đ nhưng nhận 0đ giảm.
3. Không. Khách mất một B và G; giá A/C tăng, mức mã và hỗ trợ thấp hơn. Đồng ý tổng thấp không thay thế việc đồng ý lượng, quyền và phân bổ mới, nhất là khi trả một phần phụ thuộc đúng bản tiền theo đơn vị.
4. Hạn mã xét quyền dùng tại mốc quy định; hạn chờ thu quyết định giữ đang chờ có thể hết lúc nào; giờ thông báo chỉ là lúc biết sự kiện. Thu hợp lệ trong hạn không bị tác vụ hạn cũ nhả hàng; thu thực nhận sau giải phóng không tự hồi sinh cam kết hoặc kéo mã cũ sống lại.
5. Chưa thành công không có nghĩa chưa có lệnh có thể chi tiền. Giữ phần đang xử lý trên đúng nghĩa vụ/đơn vị ngăn hai nhân viên cùng cấp toàn bộ quyền; chỉ giải quyết thử lại khi biết trạng thái phù hợp, không tạo một quyền hoàn mới.
6. Không cộng. Thu muộn thuộc nhánh không giao và hoàn toàn bộ khoản thực nhận; trả B có giao đủ, nhận trả B-U1 và chỉ hoàn tiền ròng 180.000đ theo chính sách. Tách mã nhánh, điểm đầu, bằng chứng giao/nhận trả và nguồn nghĩa vụ; có thể dùng cùng mẫu sổ nhưng phải khởi tạo đúng ca.

</details>

## Checklist nghiệm thu

- [ ] Tái tạo Q0 đúng v12/09:58 với tổng 1.090.000đ và G:1, chưa có giữ hoặc chấp nhận.
- [ ] Cố định đồng thời hiệu lực giá A/C, M10/M84, hỗ trợ giao và lượng B tại cùng phạm vi nguồn phục vụ.
- [ ] B:2 vẫn là ý định cho tới khi có lựa chọn giảm còn 1; không tự nhận thiếu hay tạo lượng mua sau.
- [ ] Tập xét M84 gồm A/B/C, tập nhận chỉ A/B; bảng đơn vị khớp đúng 84.000đ giảm và 966.000đ hàng ròng.
- [ ] Q13 thể hiện phí 30.000đ, không G, tổng 996.000đ cùng lý do chênh lệch 94.000đ theo từng lớp.
- [ ] Đồng ý và I-104 tham chiếu đúng v13/Q13; bản cũ hoặc nội dung đổi cùng ý định trả kết quả rõ, không chấp nhận bản lai.
- [ ] Ca thắng giữ đủ A:2/B:1/C:1 và một lượt; ca thua B cuối không để giữ/lượt mồ côi theo chính sách không nhận một phần.
- [ ] Gửi lại và trạng thái chưa rõ được tra cùng ý định, không tạo đơn, thu hoặc giữ thêm và không kéo hạn.
- [ ] Thu đủ 10:05 bảo đảm phục vụ qua tác vụ 10:18; xuất thực tế không trừ cùng lượng vật lý hai lần.
- [ ] Nhánh thu muộn không giao giữ đúng một nghĩa vụ 996.000đ, hoàn thành mới ròng 0đ; không cộng hoàn B của ca chính.
- [ ] B-U1 chỉ có một quyền 180.000đ, khoản chờ chiếm quyền; sau thành công ròng 816.000đ khớp A/C/phí, không tự tăng hàng bán lại.
- [ ] Kiểm lại biên 10:00, 11:00, ngưỡng 1.050.000đ, hạn giữ, số học phần dư và dữ liệu chưa kiểm tra được trước kết luận đạt.

## Kết luận thực hành

Một giỏ thay đổi đồng thời không được nghiệm thu bằng ba ảnh chụp rời rạc. Cần một chuỗi có thể tái tạo: ý định nguồn, điều kiện hiện tại, lựa chọn xử lý thiếu lượng, báo giá nhất quán, sự đồng ý đúng bản, giữ đủ và một kết quả chấp nhận. Sau đó phải theo tiếp ít nhất một ca gửi lại, một ca tranh món cuối và một ca hoàn để chứng minh bản chốt dùng được ngoài màn hình giỏ.

Với ca chính G-104, các điểm neo là Q0 **1.090.000đ**, Q13 **996.000đ**, giữ **A:2/B:1/C:1**, không G và hoàn B-U1 **180.000đ** để tiền ròng **816.000đ**. Các nhánh thay thế có điểm đầu và chính sách riêng. Khi các con số khớp nhưng vẫn không giải thích được khách đã đồng ý hàng nào, hàng nào thực sự được dành, hay một khoản hoàn thuộc nghĩa vụ nào, hồ sơ nghiệm thu vẫn chưa chứng minh giao dịch đúng.


## Tài liệu tham khảo

1. [commercetools — Carts](https://docs.commercetools.com/api/projects/carts). Tra cứu thao tác Recalculate và dữ liệu giỏ để đối chiếu yêu cầu làm mới giá, giảm giá thay vì coi một lần đọc giỏ là tính lại đầy đủ.
2. [commercetools — Carts and Orders overview](https://docs.commercetools.com/api/carts-orders-overview). Tra cứu ranh giới giỏ, dòng hàng, đơn và các mức giữ ổn định giá để đặt đúng câu hỏi về cam kết khi giá hoặc ưu đãi thay đổi.
3. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn toàn bộ/một phần, phí giao và lựa chọn nhập hàng lại; dùng để đối chiếu việc tách quyết định hoàn tiền khỏi xử lý hiện vật.

Các nguồn mô tả hành vi của từng nền tảng, không thay thế chính sách giả định của G-104 hoặc quy định của cửa hàng triển khai. Mục tiêu ở đây là kiểm tra yêu cầu nghiệp vụ; không khẳng định bộ đề đang chạy trên các nền tảng ấy.
