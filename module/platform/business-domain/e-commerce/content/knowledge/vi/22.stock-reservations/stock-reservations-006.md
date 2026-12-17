# Giải phóng đúng số lượng khi hủy dòng, giảm số lượng hoặc hết hạn

> **Trọng tâm bài học:** Tính và truy vết phần quyền giữ thật sự được giải phóng khi hủy, giảm hoặc hết hạn trên đúng dòng và nguồn hàng. **Nguyên tắc cốt lõi:** Một phần quyền chỉ được dùng hoặc nhả một lần; kết thúc nhu cầu, tăng khả dụng, nhận lại hàng và hoàn tiền là những kết quả riêng cần bằng chứng riêng.

## Mục tiêu học tập

- Phân biệt lượng được cấp, đã dùng, đã nhả, đang chờ nhả và còn giữ của từng đoạn quyền.
- Tính lượng giải phóng từ quyết định hủy hoặc phiên cam kết giảm mà không cộng lại phần đã xuất, đã nhả hoặc chưa từng được cấp.
- Thiết kế quy tắc lựa chọn nguồn và quan hệ quyền cha/con để một thay đổi chỉ tác động nguồn đúng một lần.
- Đặc tả kết quả khi hủy, xuất, gia hạn, hết hạn hoặc chấp nhận đơn cạnh tranh trên cùng phần quyền.
- Kiểm chứng đối chiếu hàng, tiền và ưu đãi sau gửi lại, mất phản hồi hoặc khoản thu đến muộn.

## 1. Giải phóng là kết thúc một quyền giữ, không phải nhập thêm hàng

Một cửa hàng còn một chiếc bình. Khách A đã giữ chiếc đó ở bước xác nhận mua, sau đó bỏ thanh toán. Khi quyền giữ hết hiệu lực, cửa hàng cần trả chiếc bình về phần có thể cấp cho người khác. Hàng không đi đâu rồi quay về; điều thay đổi là **ai còn quyền sử dụng số lượng ấy**.

Cùng một thao tác có thể xuất hiện dưới các tên “nhả tồn”, “hoàn tồn”, “hủy giữ hàng” hoặc “bỏ phân bổ”. Khi phân tích yêu cầu, phải hỏi tác động cụ thể thay vì dựa vào tên nút. Trong bài này, **giải phóng giữ chỗ** là giảm số lượng đang được một quyền giữ bảo vệ để nguồn có thể sử dụng cho nhu cầu hợp lệ khác. Nó không tự tăng tồn vật lý, không xác nhận hàng trả đạt chất lượng và không tự tạo khoản hoàn tiền.

Ba tình huống thường phát sinh nhu cầu giải phóng:

- **Hủy dòng hoặc hủy một phần dòng:** nhu cầu giao tương ứng không còn hiệu lực sau quyết định hủy hợp lệ.
- **Giảm số lượng:** phiên bản cam kết mới ít hơn phiên bản trước; chỉ phần chênh lệch được chấp thuận và còn giữ mới có thể được nhả.
- **Hết hạn:** quyền giữ tạm không được chuyển sang cam kết khác và đã đến điều kiện kết thúc theo chính sách của đúng quyền đó.

Lỗi nguy hiểm nhất là lấy số lượng đặt ban đầu để cộng trở lại khả dụng. Nếu dòng đã giao một phần, đã được giải phóng một phần hoặc đã chuyển sang nguồn khác, phép cộng này tạo ra hàng có thể bán nhưng không có căn cứ.

Bài học tập trung vào hợp đồng nghiệp vụ: **giải phóng quyền nào, bao nhiêu, từ nguồn nào, do quyết định gì, ở phiên bản nào và bằng chứng nào chứng minh chỉ có một tác động**. Các ca tiền và ưu đãi đi kèm giúp kiểm tra quyền lợi khách, không thay thế đặc tả thanh toán hoặc kho chuyên sâu.

## 2. Chốt hạt dữ liệu trước khi viết công thức

### 2.1. Một dòng đơn có thể được nhiều quyền giữ bảo vệ

Một dòng đặt ba áo có thể được cấp hai áo từ kho A và một áo từ kho B. Ở bước đầu, cửa hàng có thể giữ tại cấp mã hàng–kho; khi chuẩn bị hàng mới gán tiếp xuống lô hoặc vị trí. Vì vậy, “hủy một áo ở dòng L1” chưa đủ để suy ra phải nhả kho nào hoặc lô nào.

Phải nhận diện ít nhất các phạm vi sau:

| Phạm vi | Câu hỏi cần trả lời | Không được mặc định |
| :--- | :--- | :--- |
| Lần xác nhận mua/đơn và phiên bản | Quyền giữ phục vụ cam kết nào? | Giỏ hiện tại là bản đã được chấp nhận |
| Dòng và phần nhu cầu | Một đơn vị số lượng nào đang kết thúc nghĩa vụ? | Cùng mã hàng nghĩa là cùng dòng |
| Quyền giữ và đoạn quyền | Quyền đang còn hiệu lực bao nhiêu? | Lấy toàn bộ lượng được cấp ban đầu |
| Nguồn được bảo vệ | Kho, bể tồn, lô, tình trạng hoặc đợt tương lai nào? | Nhả vào bất kỳ kho nào có cùng mã |
| Phân bổ thực hiện | Phần nào đã được gán cho kiện/công việc kho? | Hủy ở đầu đơn đủ để kho dừng ngay |
| Chứng từ xuất/bàn giao | Có phần nào đã đi qua cửa không thể nhả giữ thông thường? | Đã lấy khỏi kệ luôn đồng nghĩa đã xuất |

Nếu dùng hàng đồng nhất và không theo dõi từng sản phẩm bằng số sê-ri, vẫn cần xác định **phần số lượng logic không chồng lấn**. Không nhất thiết đặt mã cho từng chiếc, nhưng phải có cách chứng minh phần nhả ở lần này không phải phần đã nhả hoặc đã xuất ở lần trước.

### 2.2. Quyền cha và phân bổ con không phải hai lần giữ

Ví dụ H-A bảo vệ hai áo ở kho A. Hai bản phân bổ con C1 và C2 mỗi bản gán một áo cho hai kiện. Nếu các bản con chỉ chi tiết hóa H-A, hệ thống chỉ đang giữ hai áo, không phải bốn.

Khi hủy C2:

1. Xác định C2 thuộc H-A và không còn công việc thực hiện có hiệu lực cho phần đó.
2. Kết thúc phân bổ C2 theo quy tắc kho.
3. Giảm đúng một đơn vị quyền H-A, nếu mô hình yêu cầu giảm quyền cha.
4. Tính khả dụng từ nguồn chuẩn một lần; không cộng thêm một lần vì đã xóa bản con.

Một hệ thống khác có thể chuyển quyền từ H-A sang các quyền thực hiện mới. Khi đó phải có quan hệ thay thế và thời điểm chuyển rõ ràng. Không dùng đồng thời phương trình của mô hình “nằm trong” và mô hình “thay thế”. Các công thức tiếp theo áp dụng cho **một đoạn quyền có lịch sử cấp, sử dụng và giải phóng không bị sửa ngược**.

## 3. Các số lượng cần giữ riêng và bất biến đối chiếu

### 3.1. Sổ của một đoạn quyền

Với một đoạn giữ chỗ H, đặt:

```text
Q_cap_H       = số lượng đã được nguồn xác nhận cấp cho đoạn H
Q_da_dung_H   = số lượng đã tiêu thụ quyền theo cửa sử dụng được quy định
Q_da_nha_H    = số lượng đã xác nhận giải phóng khỏi H
Q_con_giu_H   = Q_cap_H - Q_da_dung_H - Q_da_nha_H
```

Điều kiện bắt buộc:

```text
Q_cap_H >= 0
Q_da_dung_H >= 0
Q_da_nha_H >= 0
Q_con_giu_H >= 0
Q_da_dung_H + Q_da_nha_H <= Q_cap_H
```

“Đã dùng” phải được định nghĩa theo mô hình. Trong ca chính của bài, quyền được tiêu thụ khi chứng từ xuất hợp lệ được ghi nhận; quyền tạm chuyển sang quyền cam kết là **chuyển quan hệ bảo vệ**, không phải xuất hàng. Nếu hệ thống dùng một cửa khác, phải thay định nghĩa cùng với các bảng tác động, không đổi ý nghĩa giữa chừng.

`Q_yeu_cau_nha` và `Q_dang_cho_nha` cũng phải tách khỏi `Q_da_nha`. Việc gửi lệnh không chứng minh nguồn đã cập nhật. Khi kết quả chưa rõ, phần đó vẫn phải được bảo vệ trong cách tính quyền và được đánh dấu đang xử lý; không công bố lại như một lượng hàng tự do.

### 3.2. Sổ nhu cầu không thay thế sổ giữ chỗ

Với một dòng đơn và chính sách không cho hủy phần đã xuất:

```text
Q_chua_xuat_theo_cam_ket = Q_chap_nhan - Q_huy_hieu_luc - Q_da_xuat
Q_chua_xuat_theo_cam_ket >= 0
```

Phương trình này xác định phần còn phải xuất của cam kết, không phải toàn bộ nghĩa vụ giao hàng: hàng đã xuất nhưng chưa giao vẫn cần được theo dõi tới kết quả phù hợp. Nó cũng không có nghĩa mọi đơn vị chưa xuất đều đang được giữ đủ hàng. Có thể tồn tại thiếu nguồn hoặc phần chờ cấp. Ngược lại, một quyền giữ chưa được nhả có thể vẫn còn sau khi quyết định hủy đã có hiệu lực nhưng tác động kho chưa hoàn tất.

Vì vậy cần đối chiếu hai bên:

| Câu hỏi | Sổ dùng để trả lời |
| :--- | :--- |
| Cam kết còn bao nhiêu chưa xuất, bao nhiêu đã xuất nhưng chưa giao? | Phiên bản cam kết, quyết định hủy/giảm và chứng từ xuất/giao |
| Nguồn còn đang bị ràng buộc bao nhiêu? | Quyền giữ và kết quả sử dụng/giải phóng |
| Có bao nhiêu đang chờ giải phóng? | Nghĩa vụ xử lý và lệnh tác động |
| Nguồn có thật sự bán được không? | Tồn vật lý/chất lượng, quyền khác, dự phòng và chính sách kênh |

Chỉ một con số “còn lại” ở dòng đơn không đủ phục vụ cả bốn mục đích.

### 3.3. Giới hạn của lần giải phóng

Một quyết định mới chỉ được nhả phần đồng thời thỏa mãn:

- Thuộc phạm vi hủy/giảm/hết hạn có hiệu lực.
- Thuộc đoạn quyền nguồn còn lượng phải giải phóng, chưa bị quyết định khác sử dụng hoặc kết thúc; với hết hạn, xét đúng phiên và điều kiện kết thúc của quyền trước tác động.
- Chưa tiêu thụ, chưa giải phóng và chưa được một lệnh đang chờ dành để giải phóng.
- Không bị ràng buộc bởi công việc thực hiện chưa được dừng theo chính sách.

Có thể dùng biểu thức kiểm soát:

```text
Q_nha_moi <= Q_con_giu_co_the_nha_tai_diem_chot
Q_nha_moi <= Q_nhu_cau_ket_thuc_chua_duoc_xu_ly_cua_quyet_dinh
```

Đây là các giới hạn theo **cùng một phạm vi và thời điểm quyết định**, không phải phép lấy giá trị nhỏ nhất rồi tự bỏ phần không xử lý được. Nếu quyết định yêu cầu nhả hai nhưng chỉ xác minh được một, phần còn lại phải có kết quả riêng: đang xác minh, không thể nhả theo cửa này hoặc lỗi cần xử lý. Không báo toàn bộ yêu cầu thành công vì đã làm được một phần.

## 4. Đặc tả hủy dòng và hủy một phần

### 4.1. Tách yêu cầu hủy khỏi quyết định hủy

Khách bấm “hủy” là một đề nghị. Quyền thay đổi chỉ phát sinh sau khi kiểm tra được người yêu cầu, phần số lượng, chính sách và tiến độ thực hiện tại điểm chốt.

Một đặc tả đủ dùng cần nói rõ:

1. Khách yêu cầu hủy toàn dòng hay đúng hai đơn vị chưa xuất?
2. Nếu một phần vừa xuất, đề nghị có được thu hẹp tự động không, hay phải hỏi khách?
3. Ai có quyền chấp thuận và ở cửa nào kho phải dừng?
4. Quyết định hủy có hiệu lực trước hay sau khi nguồn xác nhận nhả?
5. Nếu hủy đã có hiệu lực nhưng nhả lỗi, ai chịu trách nhiệm xử lý và trạng thái nào được hiển thị?

Trong một chính sách minh họa, cửa hàng chấp thuận hủy một đơn vị còn chưa xuất. Quyết định hủy có hiệu lực với khách ngay khi được phê duyệt; việc nhả giữ có thể hoàn thành sau. Khi đó màn hình phải phân biệt **đã hủy nghĩa vụ giao** và **đang hoàn tất giải phóng nguồn**, tránh để khách phải tiếp tục chờ vì một lỗi nội bộ nhưng cũng tránh công bố tồn đã tự do khi chưa có bằng chứng.

### 4.2. Chọn phần nguồn được nhả có chủ đích

Dòng L1 giữ hai áo ở A và một áo ở B. Khách hủy một áo. Những lựa chọn hợp lệ có thể gồm:

- Nhả phần ở B để chỉ giao từ A, nếu vẫn đáp ứng thời hạn và không phá ràng buộc kiện.
- Nhả một phần ở A nếu phần ở B đã gắn công việc kho khó dừng hơn.
- Từ chối thay đổi nguồn tự động và đưa vào xử lý nếu một phần đang ở bước nhạy cảm.

Quy tắc lựa chọn phải được công bố cho đội thực hiện, không để kết quả tùy thứ tự đọc các bản ghi. Phải lưu nguồn thực tế đã nhả. Không được ghi nhả ở A nhưng tăng khả dụng ở B để “tổng đơn vẫn đúng”.

### 4.3. Phần đã xuất không được cộng lại bằng luồng nhả giữ

Nếu một áo đã xuất còn hai áo đang giữ, việc hủy toàn bộ phần có thể hủy chỉ nhả tối đa hai áo. Áo đã xuất đi vào quy trình chặn giao, thu hồi hoặc trả theo chính sách riêng. Chỉ khi có chứng từ và kiểm tra nhập lại phù hợp mới xét thay đổi tồn vật lý/khả dụng của nó.

Quyền hoàn tiền có thể được chấp thuận trong một tình huống mà hàng chưa quay về hoặc bị hỏng. Điều đó không tạo thêm một chiếc áo bán được. Ngược lại, nhả giữ cho một giao dịch chưa thu tiền không có nghĩa phải tạo khoản hoàn tài chính giả.

## 5. Giảm số lượng là chênh lệch giữa hai cam kết, không phải phép trừ tùy lúc

### 5.1. Phiên bản nguồn và đích

Một đề nghị giảm nên chỉ rõ số lượng đích, phiên bản cam kết làm căn cứ và phạm vi được phép sửa. Ví dụ:

| Trường | Giá trị minh họa | Ý nghĩa |
| :--- | :--- | :--- |
| Dòng | L-A | Không nhận diện chỉ bằng mã hàng |
| Phiên bản làm căn cứ | v3, đang có hiệu lực | Chặn biểu mẫu cũ ghi đè quyết định mới |
| Số lượng có hiệu lực trước | 3 | Đã phản ánh các quyết định trước đó |
| Số lượng đích đề nghị | 2 | Không đồng nghĩa “hủy thêm 2” |
| Số đã xuất | 1 | Đích 2 vẫn để lại một đơn vị chưa xuất |
| Phần giảm được chấp thuận | 1 | Phạm vi cho nghĩa vụ giải phóng mới |

Gửi lại cùng đề nghị v3 → v4 phải trả về kết quả của cùng quyết định; không lấy số lượng hiện tại 2 rồi trừ thêm một lần vì thông điệp có chữ “giảm 1”.

### 5.2. Giới hạn khi có thực hiện từng phần

Nếu dòng đã xuất hai đơn vị, đề nghị giảm đích về một không thể được áp dụng như sửa số lượng trước xuất thông thường. Các kết quả có thể là từ chối; đề xuất chỉ hủy phần chưa xuất; hoặc mở một yêu cầu hậu mãi riêng cho hàng đã giao. Không sửa lịch sử xuất xuống một để làm phương trình cân.

Khi nguồn thiếu quyền giữ, giảm hai đơn vị nhu cầu cũng không bảo đảm nhả được hai. Ví dụ nhu cầu chưa thực hiện là ba nhưng chỉ đang giữ một và thiếu nguồn hai: chấp thuận giảm hai phải chỉ rõ phần nào kết thúc. Nếu kết thúc hai đơn vị chưa được cấp hàng, lượng giữ có thể không đổi. Mọi thiết kế “giảm nhu cầu bao nhiêu cộng tồn bấy nhiêu” đều bỏ qua khác biệt này.

### 5.3. Giá, phí và ưu đãi cần quyết định riêng

Một lần giảm có thể ảnh hưởng ngưỡng khuyến mãi, phí giao hoặc quà tặng. Không suy quy tắc tài chính từ số lượng nhả. Cần chốt chính sách:

- Giữ phân bổ ưu đãi lúc đặt cho phần còn lại hay tính lại có sự chấp thuận?
- Giá trị phần hủy lấy từ đơn vị thực trả nào nếu chia giảm có phần dư?
- Phí giao giữ nguyên, giảm hay hoàn theo nhóm nào?
- Lượt mã giảm giá có được phục hồi và khi nào?
- Giữ hạn mức thanh toán chưa thu cần giảm/hủy quyền thu hay hoàn tiền đã thu?

Mỗi câu trả lời phải dựa trên chính sách của ca. Nhả giữ hàng là một tác động, không phải bằng chứng đã xử lý đủ các quyền còn lại.

## 6. Hết hạn: kiểm tra quyền hiện hành, không làm theo đồng hồ cũ

### 6.1. Phải chỉ rõ thứ gì hết hạn

Thời hạn giỏ, báo giá, lượt giữ mã, phiên trả tiền và quyền giữ hàng có thể khác nhau. Sự kiện “phiên trả tiền hết hạn” chỉ là đầu vào để xét chính sách, không mặc nhiên là lệnh nhả mọi giữ chỗ của đơn.

Đặc tả một quyền giữ tạm cần có:

| Nội dung | Quy tắc cần làm rõ |
| :--- | :--- |
| Bắt đầu hạn | Khi nguồn cấp thành công, khi khách vào checkout hay mốc khác? |
| Mốc kết thúc | Một thời điểm được lưu, có múi giờ và nguồn thời gian quyết định |
| Gia hạn | Chủ thể có quyền; điều kiện; số lần; có kiểm tra lại nguồn không |
| Phiên quyền | Phiên nào đã cấp, gia hạn hoặc chuyển sang cam kết |
| Cửa hết hiệu lực | Đến mốc là quyền không còn hiệu lực, hay phải có một quyết định kết thúc? |
| Xử lý chậm | Cơ chế bảo đảm quyền hết hiệu lực không tiếp tục được dùng; không đợi tác vụ nền tùy ý |
| Kết quả chưa rõ | Không cấp lại hoặc nhả lần hai trước khi đối chiếu |

Nếu chọn chính sách quyền tự hết hiệu lực tại mốc đã lưu, mọi quyết định sử dụng quyền sau mốc phải kiểm tra điều đó ngay tại nguồn có thẩm quyền. Tác vụ nền đến trễ có thể dọn trạng thái hoặc ghi nhận sự kiện, nhưng không được là lý do quyền quá hạn vẫn được dùng không giới hạn. Nếu chọn mô hình khác, phải mô tả cửa quyết định của mô hình ấy và hậu quả với khách.

### 6.2. Gia hạn làm vô hiệu tác vụ cũ

Ca độc lập E-06 giữ hai áo ở kho B:

- 10:00: nguồn cấp H-E phiên 1, hết hạn 10:10.
- 10:08: gia hạn hợp lệ sang phiên 2, hết hạn 10:18.
- 10:10: tác vụ mang H-E/phiên 1 đến nơi.

Tác vụ cũ không được nhả hai áo của phiên 2. Kết quả phải thể hiện không áp dụng vì quyền/phiên hiện hành không còn khớp điều kiện. Nếu chỉ đọc mã H-E và thấy “đã đến 10:10”, hệ thống sẽ tước quyền còn hợp lệ của khách.

Ở 10:18, nếu phiên 2 chưa chuyển sang cam kết và còn đúng hai áo chưa dùng, quyết định hết hạn có thể kết thúc và nhả hai áo. Thông báo cùng quyết định đến lại không tạo thêm hai áo khả dụng.

### 6.3. Chuyển sang cam kết không giữ lại cửa nhả tạm cũ

Khi quyền tạm đã chuyển hợp lệ sang bảo vệ một đơn được chấp nhận, tác vụ hết hạn cũ phải nhận ra việc chuyển. Không thể vừa giữ nguyên cam kết giao cho khách vừa để một lịch hẹn của checkout nhả nguồn bảo vệ cam kết ấy.

Nếu chính sách cho hủy đơn chờ thanh toán sau một thời gian, đó là một **quyết định theo vòng đời đơn**: kiểm tra nghĩa vụ và bằng chứng tiền, chấp thuận kết thúc phần nào, rồi nhả đúng phần còn giữ. Không coi đó là tiếp tục sử dụng lệnh hết hạn của quyền tạm mà bỏ qua lịch sử chuyển.

## 7. Cạnh tranh, gửi lại và kết quả chưa rõ

### 7.1. Hai thao tác không được cùng tiêu cùng một phần quyền

Sơ đồ sau mô tả cửa quyết định của một đề nghị nhả, không giả định một công nghệ thực thi cụ thể. Đường từ “chờ kết quả” quay lại đối chiếu **cùng tác động**, không tạo một yêu cầu nhả độc lập.

```mermaid
flowchart TD
    A["Nhận đề nghị hủy, giảm hoặc hết hạn"] --> B["Nhận diện quyết định, phần quyền và nguồn"]
    B --> C{"Đã có tác động cùng danh tính?"}
    C -- "Có" --> D["Đối chiếu kết quả và trả lại quyết định gốc"]
    C -- "Không" --> E["Xác minh quyền thao tác và phiên hiện hành"]
    E --> F{"Phần kết thúc còn hợp lệ tại điểm chốt?"}
    F -- "Không" --> G["Trả xung đột hoặc phạm vi cần chấp thuận lại"]
    F -- "Có" --> H["Đối chiếu đã dùng, đã nhả và đang chờ"]
    H --> I{"Đủ phần có thể nhả và công việc đã dừng?"}
    I -- "Không" --> G
    I -- "Có" --> J["Ghi nghĩa vụ và tác động trên đúng nguồn"]
    J --> K{"Có bằng chứng nguồn đã nhả?"}
    K -- "Chưa rõ" --> L["Giữ trạng thái chờ và tra cùng tác động"]
    L --> K
    K -- "Có" --> M["Chốt lượng đã nhả và tính nguồn khả dụng một lần"]
    M --> N["Đối chiếu riêng cam kết, tiền và ưu đãi"]
```

| Hai tác động cạnh tranh | Kết quả cần bảo vệ |
| :--- | :--- |
| Hủy và xuất cùng một áo | Một cửa có hiệu lực; cửa còn lại xét lại theo kết quả đã chốt |
| Hết hạn và chấp nhận đơn | Không vừa nhả quyền vừa dùng nó để bảo đảm đơn |
| Gia hạn và hết hạn | Quyết định dựa trên phiên hiện hành và điều kiện được chấp nhận |
| Hai nhân viên cùng giảm dòng | Không nhả quá phần giảm có hiệu lực; phiên cũ có kết quả xung đột rõ |
| Đổi nguồn và nhả nguồn cũ | Không để đơn mất bảo đảm hoặc cùng một quyền được giải phóng hai lần |
| Hai lệnh nhả cùng phần nhu cầu | Chỉ một tác động lên nguồn; kết quả lặp vẫn truy được |

Đây là yêu cầu nghiệp vụ về điểm quyết định có thẩm quyền, không phải quy định phải dùng một công nghệ khóa cụ thể. BA cần mô tả bên nào quyết định, dữ kiện cần được xét cùng nhau và kết quả hợp lệ sau cạnh tranh.

### 7.2. Danh tính của tác động quan trọng hơn số lần nhận thông báo

Một bản ghi giải phóng cần nối được với quyết định gốc, quyền nguồn và phần số lượng. Chống lặp theo mã thông báo riêng lẻ là chưa đủ nếu đối tác gửi thông báo mới cho cùng giao dịch nhả. Ngược lại, hai quyết định hủy thật khác nhau không được gộp vì trùng số lượng hoặc cùng mã hàng.

Với cùng mã yêu cầu và cùng nội dung, trả kết quả đã ghi nhận. Với cùng mã nhưng khác dòng, số lượng, nguồn hoặc phiên làm căn cứ, cần kết quả xung đột; không ghi đè tác động cũ. Mua thêm hoặc thay đổi thật sau đó là một ý định mới, phải đi qua kiểm tra nguồn và quyền riêng.

### 7.3. Gửi lệnh thành công không đồng nghĩa nhả thành công

Nếu nguồn đã nhả một áo nhưng phản hồi bị mất, tạo mã mới để thử lại có thể nhả thêm một áo khác. Luồng phục hồi nên:

1. Giữ nghĩa vụ nhả và định danh tác động gốc.
2. Đánh dấu kết quả chưa rõ hoặc đang đối chiếu, không tự đổi thành thất bại cuối cùng.
3. Tra cứu bằng chứng theo quyền và tác động; gửi lại theo hợp đồng nguồn nếu phù hợp.
4. Khi xác nhận một áo đã nhả, cập nhật kết quả của cùng nghĩa vụ.
5. Chỉ tạo lần thử khác theo chính sách khi đã biết nó không thể tạo một tác động độc lập trùng.

Tương tự, thông báo “đã giữ” đến muộn không được làm sống lại một đoạn quyền đã giải phóng có hiệu lực. Có thể bổ sung lịch sử, nhưng thay đổi hiện tại phải theo quyết định điều chỉnh có căn cứ.

## 8. Ví dụ hoàn chỉnh: hủy một phần, giảm một phần và xuất phần còn lại

### 8.1. Dữ kiện và chính sách giả định

Đơn O-2206 được chấp nhận và đã thu đủ tiền:

| Dòng | Mã | Số lượng | Đơn giá trước giảm | Tiền trước giảm | Giảm được phân bổ | Tiền hàng thực trả |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| L-A | AO | 3 | 200.000 | 600.000 | 60.000 | 540.000 |
| L-B | TUI | 2 | 150.000 | 300.000 | 30.000 | 270.000 |
| Tổng | | 5 | | 900.000 | 90.000 | 810.000 |

Phí giao một lần là 30.000 đồng; tổng đã thu là **840.000 đồng**. Phân bổ theo đơn vị: mỗi áo 180.000 đồng, mỗi túi 135.000 đồng. Ca này giữ nguyên phân bổ gốc khi hủy/giảm, không tính lại ưu đãi phần giữ, không hoàn phí giao và không phục hồi lượt mã. Các quy tắc đó là giả định công khai của bài, không phải quy tắc chung cho mọi cửa hàng.

Chỉ hủy phần chưa xuất. Đã lấy hàng khỏi kệ nhưng chưa xuất có thể được dừng theo quy trình kho; bài giả định các phần được hủy bên dưới đều đã dừng công việc hợp lệ. Quyền giữ được tiêu thụ ở cửa xuất kho.

Ba đoạn quyền ban đầu:

| Đoạn quyền | Dòng | Nguồn | Đã cấp | Đã dùng | Đã nhả | Còn giữ |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| H-A1 | L-A | Kho A | 2 | 0 | 0 | 2 |
| H-A2 | L-A | Kho B | 1 | 0 | 0 | 1 |
| H-B1 | L-B | Kho A | 2 | 0 | 0 | 2 |
| Tổng | | | 5 | 0 | 0 | 5 |

### 8.2. Xuất đợt đầu không làm tăng khả dụng

Chứng từ X1 xuất một áo từ H-A1 và một túi từ H-B1. Sau X1:

| Đoạn quyền | Đã cấp | Đã dùng | Đã nhả | Còn giữ |
| :--- | ---: | ---: | ---: | ---: |
| H-A1 | 2 | 1 | 0 | 1 |
| H-A2 | 1 | 0 | 0 | 1 |
| H-B1 | 2 | 1 | 0 | 1 |
| Tổng | 5 | 2 | 0 | 3 |

Với mô hình tồn vật lý gộp trừ quyền giữ, xuất làm vật lý giảm một và lượng giữ giảm một cho cùng đơn vị; không phải vừa giảm vật lý vừa cộng một vào khả dụng. Sự thay đổi về quyền được giải thích bằng chứng từ X1.

### 8.3. Hủy một áo ở kho B

Yêu cầu C-A đề nghị giảm dòng L-A từ ba xuống hai, dựa trên phiên bản v1. Quyết định C-A-v1 chấp thuận hủy một áo chưa xuất. Theo quy tắc chọn nguồn của ca, nhả H-A2 ở kho B để giữ phần còn lại tại A.

Tác động R-A:

| Thuộc tính | Giá trị |
| :--- | :--- |
| Quyết định nguồn | C-A-v1 |
| Phiên bản cam kết đích | v2: L-A còn hiệu lực 2 |
| Phạm vi | L-A, phần một áo chưa xuất của H-A2 |
| Số lượng nhả | 1 |
| Kết quả tại nguồn | H-A2: dùng 0, nhả 1, còn giữ 0 |
| Tài chính | Nghĩa vụ hoàn 180.000 từ khoản thu gốc |

Nếu C-A gửi lại ba lần và nguồn phát hai thông báo kết quả cho R-A, H-A2 vẫn chỉ nhả một. Phiên v2 không trở thành L-A còn một hoặc không còn áo vì cách diễn đạt “giảm 1” được áp dụng lại.

### 8.4. Giảm dòng túi về đúng phần đã xuất

Ở v2, L-B vẫn có hai túi, đã xuất một và còn giữ một. Khách gửi C-B đề nghị số lượng đích là một. Quyết định C-B-v1 chấp thuận kết thúc đúng một túi chưa xuất; tác động R-B nhả một từ H-B1.

Kết quả:

- L-B đặt ban đầu hai; hủy hiệu lực một; đã xuất một; phần còn phải xuất bằng không. Nghĩa vụ giao hoặc đối soát còn mở phải theo dõi riêng.
- H-B1 cấp hai; dùng một; nhả một; còn giữ không.
- Nghĩa vụ hoàn phần túi là 135.000 đồng.
- Không cộng lại túi đã xuất; không sửa chứng từ X1.

Nếu khách sau đó đề nghị số lượng đích bằng không, yêu cầu vượt cửa giảm trước xuất của ca. Phần túi đã xuất phải xử lý bằng luồng riêng, không tạo một lần nhả mới từ H-B1 đã hết lượng còn giữ.

### 8.5. Xuất đợt cuối và đối chiếu

X2 xuất một áo còn lại ở H-A1. Sổ cuối:

| Đoạn quyền | Đã cấp | Đã dùng | Đã nhả | Còn giữ | Bằng chứng kết thúc |
| :--- | ---: | ---: | ---: | ---: | :--- |
| H-A1 | 2 | 2 | 0 | 0 | X1 và X2 |
| H-A2 | 1 | 0 | 1 | 0 | R-A/C-A-v1 |
| H-B1 | 2 | 1 | 1 | 0 | X1 và R-B/C-B-v1 |
| Tổng | 5 | 3 | 2 | 0 | 5 = 3 + 2 + 0 |

Không phải cả năm đơn vị đều được giải phóng. Ba đã xuất, hai được nhả và không còn quyền đang giữ cho O-2206.

Đối chiếu tiền khi cả hai khoản hoàn thành công:

```text
Hoàn áo = 1 × 180.000 = 180.000
Hoàn túi = 1 × 135.000 = 135.000
Tổng hoàn = 315.000
Thu ròng = 840.000 - 315.000 = 525.000
Hàng còn hiệu lực = 2 × 180.000 + 1 × 135.000 = 495.000
Hàng còn hiệu lực + phí giao = 495.000 + 30.000 = 525.000
```

Nếu khoản hoàn áo mới đang chờ, tổng nghĩa vụ hoàn vẫn 315.000 nhưng số đã hoàn thực tế chưa phải 315.000. Quyền giữ đã nhả không chờ nhân viên đổi trạng thái tiền bằng tay; đồng thời, báo cáo tiền phải giữ được khoản chưa hoàn xong.

### 8.6. Nhánh cạnh tranh cần ghi riêng

Nếu kho B đã xuất áo H-A2 trước điểm chấp thuận C-A, không được dùng lời giải 8.3. Cửa hủy phải xét lại và trả kết quả đúng chính sách; có thể từ chối hoặc đề xuất chặn giao/trả riêng. Không vừa giữ kết quả xuất một vừa nhả một trên đoạn H-A2 cấp đúng một.

Nếu quyết định hủy đã có hiệu lực trước nhưng sau đó xuất hiện bằng chứng hàng thực tế vẫn rời kho, phải mở ngoại lệ: giữ quyết định đã cam kết với khách, kiểm tra trách nhiệm và phương án thu hồi/điều chỉnh. Không âm thầm xóa hủy hoặc tăng khả dụng để che mâu thuẫn.

### 8.7. Bản bàn giao và lý do chọn thiết kế

Đội sản phẩm có thể dùng bảng sau làm hợp đồng đối chiếu của chính O-2206. Mỗi hàng là một tác động có căn cứ, không phải một thao tác cộng tồn trực tiếp theo nhãn đầu đơn.

| Điểm chốt | Bằng chứng nguồn | Phạm vi hàng | Kết quả quyền phải truy được | Quyền khác cần theo dõi riêng |
| :--- | :--- | :--- | :--- | :--- |
| Chấp nhận v1 | Ba đoạn cấp H-A1, H-A2, H-B1 | L-A ba áo; L-B hai túi | Cấp 5, dùng 0, nhả 0, giữ 5 | Khoản thu thành công 840.000 |
| Xuất X1 | Một chứng từ có hai phần dòng | Một áo A và một túi A | Dùng lũy kế 2, giữ 3; không nhả | Tiền và phân bổ gốc không tự đổi |
| Hủy C-A-v1 | R-A đã được kho B xác nhận | Một áo chưa xuất của H-A2 | H-A2 nhả 1, giữ 0; gửi lại vẫn cùng R-A | Nghĩa vụ hoàn 180.000, chưa đồng nghĩa đã hoàn |
| Giảm C-B-v1 | R-B đã được kho A xác nhận | Một túi chưa xuất của H-B1 | H-B1 dùng 1, nhả 1, giữ 0 | Nghĩa vụ hoàn 135.000; không hoàn phí giao |
| Xuất X2 | Chứng từ cho phần áo còn lại | Một áo của H-A1 | Toàn đơn cấp 5 = dùng 3 + nhả 2 + giữ 0 | Khi hoàn đủ thành công, thu ròng 525.000 |

Bốn lựa chọn thiết kế cần bảo vệ khi triển khai:

1. **Giữ lượng cấp và lịch sử tác động bất biến:** không sửa H-B1 từ cấp 2 thành cấp 1 sau hủy, vì phải giải thích cả chiếc đã xuất và chiếc đã nhả; nếu chỉ còn số cuối, không phát hiện được một lần nhả thừa đã bị che bằng sửa ngược dữ liệu.
2. **Chọn nguồn nhả theo phần nhu cầu:** C-A nhả H-A2 ở B, không lấy một áo bất kỳ ở A. Cách này giữ phương án giao còn lại và giúp mỗi kho biết đúng công việc phải dừng; tổng toàn đơn đúng vẫn chưa đủ nếu tác động sai nguồn.
3. **Gắn quyết định với tác động và phiên cam kết:** C-A-v1, v2 và R-A giải thích ba lớp khác nhau: vì sao được hủy, cam kết còn gì và nguồn đã làm gì. Gửi lại không tạo một phần hủy hoặc tác động nguồn mới; biểu mẫu v1 muốn đổi nội dung phải nhận xung đột thay vì sửa v2 âm thầm.
4. **Tách nghĩa vụ hàng khỏi nghĩa vụ tiền:** R-A/R-B hoàn tất không chứng minh tiền đã về. Đội hỗ trợ phải thấy khoản hoàn đang chờ nhưng không yêu cầu kho nhả lại; ngược lại, hoàn tiền thành công không thể được dùng để cộng thêm hàng đã xuất.

Ba kiểm chứng đầu-cuối của bản bàn giao:

- **Cho trước** X1 đã dùng hai đơn vị và C-A/C-B hợp lệ, **khi** R-A, R-B cùng X2 được xác nhận, **thì** từng đoạn quyền và tổng 5 = 3 + 2 + 0 đều cân, mỗi lượng nhả có đúng quyết định và kho nguồn.
- **Cho trước** R-A đã nhả một nhưng phản hồi bị mất, **khi** C-A-v1 và thông báo nguồn được gửi lại, **thì** H-A2 vẫn nhả một, v2 vẫn giữ L-A còn hiệu lực hai và nghĩa vụ hoàn áo chỉ 180.000, vì chỉ có một quyết định hủy thật.
- **Cho trước** kho B đã xuất phần H-A2 trước cửa hủy, **khi** C-A đến, **thì** không chấp nhận lời giải nhả một ở nhánh chính; phải trả kết quả xét lại theo chính sách và không nhả trên lượng còn giữ bằng không. Nếu bằng chứng xuất phát hiện sau quyết định hủy đã cam kết, mở ngoại lệ thay vì xóa lịch sử hủy.

## 9. Những ngoại lệ làm “nhả đúng tổng” vẫn sai nghiệp vụ

| Tình huống | Sai nếu chỉ nhìn số tổng | Cách đặc tả đúng |
| :--- | :--- | :--- |
| Một đơn vị hết hạn nhưng quyền còn lại đã chuyển cam kết | Nhả cả quyền cha vì có một nhãn hết hạn | Tách phần quyền và phiên đã chuyển; chỉ kết thúc phần thật sự quá hạn |
| Hủy dòng chưa được cấp đủ hàng | Cộng khả dụng bằng toàn lượng hủy | Kết thúc nhu cầu riêng; chỉ nhả lượng có bằng chứng đang giữ |
| Kho phát hiện hàng mất | Nhả giữ làm hàng mất quay lại bán | Điều chỉnh/cách ly nguồn theo chứng cứ; nhả ràng buộc không tạo vật lý |
| Dòng combo có hai cấu phần | Nhả số bộ trực tiếp vào mỗi mã hoặc thiếu một cấu phần | Theo định mức và quyền từng cấu phần; không nhân sai hệ số |
| Hàng đặt trước | Nhả làm tăng tồn hiện có | Trả hạn mức đúng đợt/nguồn tương lai; không đổi vật lý chưa nhận |
| Quyền mượn từ kênh khác | Nhả vào phần riêng của kênh mua | Trả về đúng bể/quy tắc của phiên cấp, rồi mới xét tái phân bổ |
| Hủy đã nhả ở kho cũ sau khi đổi nguồn | Nhả tiếp ở cả hai kho | Kiểm tra quan hệ thay thế và nguồn quyền hiện hành |
| Hàng trả đạt sau khi đơn đã đóng | Mở lại quyền giữ gốc rồi nhả | Ghi nhận nhập lại độc lập, không làm sống lại H đã kết thúc |
| Khách rút yêu cầu hủy sau khi nhả | Đảo trạng thái hủy và tái dùng quyền cũ | Kiểm tra lại khả năng cấp mới và sự chấp thuận; hàng có thể đã thuộc khách khác |

Đối với bộ sản phẩm có định mức, ví dụ một bộ cần hai A và một B, hủy ba bộ chưa xuất có thể nhả tối đa sáu A và ba B nếu đúng các lượng ấy còn được giữ cho ba bộ đó. Đừng lấy “ba đơn vị” của hàng bán để nhả ba cho mọi cấu phần. Nếu chỉ một cấu phần đã được cấp, chỉ nhả phần đã cấp; nghĩa vụ bù của các phần khác có kết quả riêng.

## 10. Tiền đến muộn, giữ mã và quyền lợi sau khi nhả

### 10.1. Tiền thành công không phục hồi quyền hàng đã kết thúc

Tiếp ca E-06 độc lập: H-E phiên 2 đã hết hạn và hai áo đã nhả hợp lệ. Sau đó nguồn báo thu thành công 360.000 đồng cho lần xác nhận chưa được chấp nhận. Ca này không có phí và không có ưu đãi; hai áo báo giá 180.000 đồng mỗi áo.

Cần xác minh đúng khoản thu, lần xác nhận và quyết định hiện tại. Nếu chính sách cho xét một lần mua mới, phải có sự chấp thuận phù hợp và cấp lại nguồn theo khả năng hiện tại; không được lấy khoản tiền ấy làm quyền tước hàng từ một đơn khác. Nếu không thể nhận đơn hoặc khách không chấp nhận phương án mới, lập nghĩa vụ hoàn 360.000 đồng đúng một lần, theo dõi đến kết quả. H-E vẫn kết thúc, không phục sinh để tạo một lần nhả mới.

### 10.2. Giữ hàng, lượt ưu đãi và tiền có ba sổ riêng

Một lần hủy có thể cần:

1. Kết thúc nghĩa vụ giao và nhả số lượng còn giữ.
2. Giải phóng lượt mã đang giữ tạm hoặc xử lý lượt đã dùng theo chính sách.
3. Giảm/hủy quyền thu chưa sử dụng, hoặc hoàn khoản đã thu thành công.
4. Điều chỉnh điểm/quà/phí theo quy tắc đã chốt.

Hoàn tất bước 1 không có nghĩa các bước còn lại đã xong. Mỗi tác động có trạng thái, giới hạn và bằng chứng riêng. Cùng một quyết định hủy gửi lại không được mở thêm lượt mã hoặc tạo thêm khoản hoàn vì bên kho đã báo “nhả thành công”.

### 10.3. Không dùng tổng hoàn để suy ngược số lượng nhả

Một áo hủy có thể được hoàn 180.000 trong khi một áo trả hỏng cũng được hoàn 180.000 theo chính sách. Lần thứ nhất có thể nhả một quyền đang giữ; lần thứ hai không có quyền giữ gốc nào để nhả và hàng trả có thể chưa bán được. Trùng số tiền không tạo cùng bản chất tác động hàng hóa.

## 11. Bản đặc tả và bằng chứng vận hành cần bàn giao

### 11.1. Hợp đồng của một nghĩa vụ giải phóng

| Nhóm dữ liệu | Nội dung tối thiểu cần giải thích |
| :--- | :--- |
| Danh tính | Mã nghĩa vụ, quyết định nguồn, mã tác động và quan hệ với lần thử |
| Phạm vi | Lần xác nhận/đơn, phiên cam kết, dòng, phần số lượng, đơn vị tính |
| Quyền nguồn | Mã đoạn giữ, nguồn thực, phiên quyền và quan hệ cha/con hoặc thay thế |
| Căn cứ kết thúc | Hủy, giảm hay hết hạn; chủ thể và bằng chứng đủ thẩm quyền |
| Số lượng | Đề nghị, được chấp thuận, đã dùng, đã nhả, đang chờ, còn giữ |
| Điểm quyết định | Thời điểm có hiệu lực và phiên đã dùng để phân xử cạnh tranh |
| Kết quả | Chưa áp dụng, đang xử lý, chưa rõ, thành công, từ chối hoặc ngoại lệ |
| Truy vết | Chứng từ nguồn xác nhận, lịch sử lần gửi lại và kết quả trả cho người dùng |
| Liên hệ quyền khác | Nghĩa vụ tiền, ưu đãi, công việc kho và thông báo liên quan, không gộp trạng thái |

Một trường `released = true` ở đầu đơn không thể đại diện cho hai dòng nhả từng phần ở hai kho. Một trường `status = CANCELLED` cũng không cho biết nguồn đã áp dụng hay còn phải đối chiếu.

### 11.2. Màn hình cần giúp người dùng hành động đúng

- **Khách:** phần nào đã được chấp thuận hủy/giảm, phần nào không thể áp dụng, tiền dự kiến và tiền đã thực sự hoàn; không hứa hàng đã tự do hoặc tiền đã về khi chưa có bằng chứng.
- **Kho:** đúng công việc/phần lượng cần dừng, phiên lệnh và kết quả dừng; không chỉ một nhãn chung đầu đơn.
- **Hỗ trợ:** quyết định gốc, kết quả nguồn, lần gửi lại và các bước còn mở; không có nút “nhả thêm” bỏ qua giới hạn.
- **Điều phối nguồn:** lượng giữ còn hiệu lực, chờ nhả và ngoại lệ theo đúng kho/bể/đợt; phân biệt chậm cập nhật với mất nguồn thật.
- **Tài chính:** khoản thu gốc, nghĩa vụ hoàn và lần thử; không được dùng thay bảng giữ hàng.

Thông báo cho khách nên dựa trên quyết định hoặc kết quả phù hợp với nội dung đang nói. Gửi lại thông báo không tạo lại tác động nhả; gửi thông báo thất bại cũng không đảo một lần nhả đã thành công.

## 12. Bộ tiêu chí nghiệm thu theo tình huống

Các tiêu chí dưới đây phải chạy với dữ kiện ở đúng nguồn, không chỉ nhìn nhãn giao diện:

| Mã | Cho trước | Khi | Kết quả cần chứng minh |
| :--- | :--- | :--- | :--- |
| AC01 | H cấp 5, dùng 2, nhả 1 | Hủy toàn phần còn có thể hủy | Chỉ nhả thêm 2, không nhả 5 hoặc 3 |
| AC02 | C-A-v1 đã nhả H-A2 một áo | Nhận lại cùng quyết định và cùng nội dung | Tổng nhả vẫn 1, kết quả trỏ R-A cũ |
| AC03 | Mã tác động cũ gắn H-A2/1 áo | Gửi lại cùng mã với 2 áo hoặc nguồn khác | Báo xung đột, không sửa tác động gốc |
| AC04 | L-B có 2, đã xuất 1, còn giữ 1 | Giảm đích về 1 được chấp thuận | Nhả 1; lịch sử xuất vẫn 1 |
| AC05 | Dòng đã xuất 2 | Đề nghị giảm đích về 1 | Không dùng luồng nhả thường để đảo phần đã xuất |
| AC06 | Nhu cầu chưa thực hiện 3, chỉ giữ 1 | Giảm 2 phần chưa được cấp nguồn | Nhu cầu giảm 2 nhưng không tự cộng tồn 2 |
| AC07 | H-E đã gia hạn phiên 2 | Tác vụ hết hạn phiên 1 chạy | Không nhả quyền phiên 2 |
| AC08 | Quyền tạm đã chuyển hợp lệ sang cam kết đơn | Lịch hết hạn checkout cũ đến | Không nhả bảo đảm của đơn bằng lịch cũ |
| AC09 | Chấp nhận và hết hạn tranh cùng phần quyền | Hai bên cùng xử lý | Chỉ một kết quả quyết định; không vừa bán vừa nhả |
| AC10 | Kho đã nhả nhưng phản hồi mất | Khách/nhân viên gửi lại | Đối chiếu cùng tác động; không tạo nhả lần hai |
| AC11 | Quyền cha 2, hai phân bổ con mỗi bản 1 | Hủy một bản con | Tác động nguồn chỉ 1, không cộng cha và con |
| AC12 | Hủy cạnh tranh với xuất cùng một đơn vị | Cửa xuất thắng hợp lệ | Cửa hủy xét lại, không làm âm lượng còn giữ |
| AC13 | Nhả xong quyền chờ hàng của đợt tương lai | Tính nguồn nhận mới | Tăng lại hạn mức đúng đợt, không tăng vật lý hiện tại |
| AC14 | Nguồn phát hiện mất một hàng đang giữ | Kết thúc cam kết và xử lý quyền | Không công bố hàng mất thành khả dụng |
| AC15 | H-E kết thúc rồi khoản thu 360.000 đến muộn | Không thể chấp nhận mua mới | Theo dõi nghĩa vụ hoàn 360.000 một lần, không tái dùng H-E |
| AC16 | O-2206 hoàn tất các bước ca chính | Đối chiếu cuối | Cấp 5 = dùng 3 + nhả 2 + giữ 0; thu ròng 525.000 |

Ngoài kết quả cuối, cần kiểm tra cả trạng thái trung gian: có lúc nào cùng một phần vừa được công bố tự do vừa được dùng làm bảo đảm đơn? Một số tổng cuối cân bằng không chứng minh hệ thống chưa từng bán trùng trong lúc xử lý.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hậu quả | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Hủy dòng thì cộng toàn lượng đặt | Bán lại cả hàng đã xuất hoặc đã nhả | Truy lượng còn giữ theo đoạn và quyết định mới |
| Giảm số lượng lấy phép trừ trên trạng thái hiện tại mỗi lần nhận tin | Gửi lại làm giảm thêm và nhả thêm | Lưu phiên nguồn/đích và kết quả của quyết định |
| Dùng cờ đã hủy đầu đơn để điều khiển mọi kho | Dừng nhầm phần đã thực hiện hoặc bỏ sót một kho | Chỉ rõ dòng, phần số lượng, quyền và công việc |
| Cộng khả dụng khi nhả rồi lại để công thức trừ giữ tự cập nhật | Nguồn tăng hai lần | Chọn một mô hình nguồn chuẩn và một đường tác động |
| Nhả cả cha lẫn từng phân bổ con | Tăng nguồn vượt phần kết thúc | Công bố quan hệ nằm trong hoặc thay thế và đối chiếu một lần |
| Coi gửi lệnh là nguồn đã nhả | Bán hàng vẫn đang bị giữ hoặc chưa xác minh | Giữ trạng thái chờ/chưa rõ và xác nhận bằng chứng |
| Tác vụ hết hạn không mang phiên | Gia hạn hợp lệ vẫn bị tước quyền | Kiểm tra phiên và mốc hiện hành tại cửa quyết định |
| Checkout hết hạn thì nhả cả quyền đơn | Đơn đã nhận bị mất bảo đảm | Phân biệt quyền tạm, cam kết và chính sách hủy đơn |
| Hủy đã có hiệu lực nhưng lỗi kho bị giấu | Khách nhận thông báo xong trong khi nguồn bị treo lâu | Ghi nghĩa vụ xử lý, người chịu trách nhiệm và cảnh báo |
| Tiền đến muộn làm phục sinh quyền cũ | Tước hàng khách khác hoặc nhả trùng sau đó | Đối chiếu, cấp mới có điều kiện hoặc hoàn tiền riêng |
| Rút hủy thì chỉ đổi trạng thái quyền từ kết thúc sang đang giữ | Tạo quyền không còn nguồn thật | Cần cấp mới và xác nhận lại khả năng thực hiện |
| Đóng nhả hàng là đóng luôn tiền, mã và điểm | Khách mất tiền/quyền lợi hoặc nhận hoàn trùng | Theo dõi riêng từng nghĩa vụ và điều kiện kết thúc |

## Bài thực hành

Mỗi bài dưới đây là một ca riêng; không cộng các số liệu của chúng vào O-2206 hoặc E-06.

### Bài 1. Hủy phần còn lại của một đoạn quyền

H-1 được cấp 7 chiếc cùng mã tại một kho. Đã xuất 3 và đã nhả 1 theo một quyết định hủy trước. Không có lệnh đang chờ; công việc kho cho phần còn lại đã dừng hợp lệ. Một quyết định mới chấp thuận hủy toàn bộ nhu cầu chưa xuất còn hiệu lực tương ứng.

**Đầu ra yêu cầu:** tính lượng nhả mới, lập sổ H-1 cuối và giải thích vì sao không được nhả 4 hoặc 7. Nêu kết quả khi quyết định mới được gửi lại hai lần.

<details>
<summary>Tự đối chiếu bài 1</summary>

Lượng còn giữ trước quyết định là 7 − 3 − 1 = 3. Nhả mới đúng 3, sổ cuối cấp 7, dùng 3, nhả lũy kế 4, còn giữ 0. Số 4 là tổng nhả sau cả hai quyết định, không phải lượng của quyết định mới; 7 gồm cả phần đã xuất. Gửi lại cùng quyết định/cùng nội dung trả kết quả cũ, không tăng tổng nhả khỏi 4. Bằng chứng phải phân biệt quyết định cũ nhả 1 với quyết định mới nhả 3.

</details>

### Bài 2. Giảm đích sau khi một phần đã xuất

Dòng L-2 chấp nhận 5 áo, mỗi áo thực trả 120.000 đồng. Phí giao 20.000 không hoàn; đã thu 620.000. Đã xuất 2 áo ở kho A. Ba áo còn giữ gồm H-A một áo và H-B hai áo. Khách đề nghị giảm số lượng đích về 3. Chính sách giữ phân bổ gốc và ưu tiên nhả kho B để giảm số kiện; công việc kho của phần hủy có thể dừng. Quyết định D-2 được chấp thuận đúng như đề nghị.

**Đầu ra yêu cầu:** bảng lượng sau giảm, nguồn nhả, nghĩa vụ hoàn, số thu ròng nếu hoàn thành công. Sau đó xét riêng một đề nghị mới giảm đích về 1.

<details>
<summary>Tự đối chiếu bài 2</summary>

Giảm từ 5 về 3 là kết thúc 2 áo. Nhả H-B đúng 2; H-A còn giữ 1 để cộng với 2 đã xuất thành nghĩa vụ còn hiệu lực 3. Hàng hủy trị giá 240.000; thu ròng sau hoàn 620.000 − 240.000 = 380.000, bằng 3 × 120.000 + 20.000. Không nhả 3 chỉ vì đó là số lượng đích. Gửi lại D-2 không giảm xuống 1.

Đề nghị mới về 1 thấp hơn số đã xuất 2. Không thể chấp thuận nguyên như một lần giảm trước xuất theo chính sách. Phải trả kết quả hoặc đề xuất phạm vi cho phép; nếu cần xử lý áo đã giao thì mở luồng riêng. Không sửa xuất 2 thành 1 để tạo thêm một quyền nhả giả.

</details>

### Bài 3. Gia hạn, hết hạn và khoản thu đến muộn

Một lần xác nhận chưa được chấp nhận có H-3 giữ 2 bình. Phiên 1 hết hạn 14:10; gia hạn hợp lệ lúc 14:08 sang phiên 2 hết hạn 14:20. Chính sách quyền tự hết hiệu lực ở mốc nguồn lưu nếu chưa chuyển cam kết. Tác vụ phiên 1 chạy lúc 14:11. Đến 14:20 phiên 2 vẫn chưa chuyển; nguồn xác nhận nhả hai bình. Lúc 14:22 có bằng chứng thu thành công 500.000 đồng, nhưng hàng đã được cấp cho khách khác và người mua không chấp nhận chờ. Không có phí hoặc ưu đãi.

**Đầu ra yêu cầu:** kết quả của tác vụ cũ, lượng nhả khi phiên 2 kết thúc, xử lý khi nhận lại thông báo hết hạn và thông báo thu, nghĩa vụ tài chính cuối.

<details>
<summary>Tự đối chiếu bài 3</summary>

Tác vụ phiên 1 không áp dụng vì quyền hiện hành là phiên 2 còn hợp lệ lúc 14:11. Ở mốc 14:20, đúng điều kiện ca và nguồn xác nhận nhả 2; lần gửi lại cùng sự kiện không nhả thêm. Khoản thu 500.000 là một sự thật tiền cần đối chiếu, không phục hồi H-3 và không tước bình của người khác. Do không nhận được đơn và không có phương án được khách chấp thuận, ghi nghĩa vụ hoàn 500.000 đúng một lần, giữ trạng thái đang xử lý cho đến bằng chứng cuối. Thông báo thu lặp của cùng giao dịch không tạo nghĩa vụ mới. Khi hoàn thành công, thu ròng của ca là 0; H-3 vẫn kết thúc với nhả 2.

</details>

### Bài 4. Bàn giao ca hủy cạnh tranh với xuất và mất phản hồi

Dòng L-4 có H-4 cấp 3 chiếc tại kho A, chưa dùng hoặc nhả. Chính sách không hủy phần đã xuất. Khách yêu cầu hủy 2 chiếc bằng C-4. Hai lịch sử sau là **hai nhánh độc lập**:

- **Nhánh A:** cửa hủy chấp thuận 2 trước; nguồn nhả 2 nhưng phản hồi mất. Kho sau đó gửi đề nghị xuất 2 dựa trên công việc cũ.
- **Nhánh B:** kho xuất 2 trước; cửa hủy nhận yêu cầu nguyên 2 sau đó. Chính sách không tự thu hẹp số hủy mà phải hỏi khách.

**Đầu ra yêu cầu:** lập bảng kết quả cho từng nhánh, chỉ ra giới hạn lượng, cách phục hồi mất phản hồi ở A, cách trả kết quả ở B và viết ba tiêu chí nghiệm thu. Không tự giả định hàng đã xuất được nhập lại.

<details>
<summary>Tự đối chiếu bài 4</summary>

| Nhánh | Kết quả hợp lệ | Điều không được làm |
| :--- | :--- | :--- |
| A | H-4 nhả 2, còn giữ 1; C-4 được đối chiếu với cùng tác động đã nhả; đề nghị xuất 2 cũ phải xét lại và không được vượt quyền 1 cùng cam kết còn hiệu lực | Tạo mã nhả mới vì phản hồi mất; xuất 2 rồi để quyền âm |
| B | H-4 dùng 2, còn giữ 1; yêu cầu hủy nguyên 2 không được chấp thuận như cũ; thông báo phạm vi có thể hủy là 1 và chờ quyết định của khách | Tự báo đã hủy 2, nhả 2 từ quyền còn 1 hoặc tự giảm yêu cầu thay khách |

Ba tiêu chí mẫu:

1. Cho trước C-4 ở nhánh A đã có tác động nguồn nhả 2, khi gửi lại cùng mã và nội dung, thì trả cùng kết quả và tổng nhả vẫn 2, vì mất phản hồi không làm mất quyết định.
2. Cho trước nhánh A chỉ còn 1 quyền và cam kết tương ứng, khi nhận đề nghị xuất 2 cũ, thì không công nhận xuất 2 theo công việc cũ; cần kết quả xét lại rõ ràng, vì một phần quyền không thể vừa nhả vừa dùng.
3. Cho trước nhánh B đã xuất 2 và còn giữ 1, khi xử lý yêu cầu hủy nguyên 2, thì không tự nhả 2 hoặc tự chấp thuận hủy 1; cần phản hồi phạm vi và chấp thuận mới theo chính sách, vì ý định khách và khả năng xử lý không được nhập làm một.

Điểm đối chiếu cuối không chỉ là “đơn đã hủy” mà là cam kết, phần thực hiện, quyền còn giữ và tác động nguồn có cùng giải thích được từng đơn vị hay không.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng có nhãn “hủy dòng” nhưng hai dòng hủy cùng số lượng có thể nhả lượng giữ khác nhau?
2. Trong mô hình quyền cha chứa phân bổ con, vì sao xóa một bản con rồi giảm quyền cha không được làm khả dụng tăng hai lần?
3. Một quyền tạm đã gia hạn còn hai áo: tác vụ hết hạn phiên cũ phải dựa vào bằng chứng nào để quyết định không áp dụng?
4. Khi nguồn đã nhả nhưng phản hồi bị mất, vì sao đổi mã tác động để gửi lại nguy hiểm hơn việc tra cứu cùng mã?
5. Quyết định hủy đã có hiệu lực với khách nhưng nguồn đang lỗi có phải là lý do tiếp tục hiển thị hàng ấy là có thể nhận đơn mới không?
6. Một áo đã xuất được hoàn tiền theo chính sách có làm tăng lượng có thể nhả của quyền gốc không? Vì sao?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Hủy kết thúc nhu cầu; nhả chỉ áp dụng lên phần thực sự còn giữ, chưa dùng/chưa nhả/chưa dành cho lệnh đang chờ và đã dừng thực hiện hợp lệ. Một dòng có thể thiếu nguồn hoặc đã xuất nên không có cùng lượng nhả dù lượng nhu cầu hủy bằng nhau.
2. Bản con mô tả cùng lượng đã được quyền cha bảo vệ, không phải một lượng giữ độc lập khác. Phải xác định tác động nguồn chuẩn một lần; kết thúc bản con và cập nhật cha là hai bước biểu diễn cùng việc nhả một phần quyền.
3. Phải đối chiếu phiên quyền hiện hành, mốc hạn đã được nguồn lưu và bằng chứng chuyển/gia hạn. Tác vụ cũ không còn khớp điều kiện của phiên mới; chỉ nhìn giờ của tác vụ hoặc mã quyền mà bỏ phiên sẽ tước quyền còn hợp lệ.
4. Nguồn có thể đã áp dụng lần đầu. Mã mới có thể bị hiểu là quyết định độc lập và nhả phần khác lần hai. Giữ danh tính nghĩa vụ/tác động cho phép tra cứu hoặc gửi lại theo hợp đồng nguồn mà không mở thêm quyền nhả.
5. Không. Cần tách đã kết thúc cam kết giao với đang xử lý nhả nguồn. Khi chưa có bằng chứng nguồn tự do hoặc chưa giải quyết được tranh chấp, không công bố phần đó như khả dụng mới; ghi nghĩa vụ xử lý và người chịu trách nhiệm thay vì che lỗi.
6. Không. Quyền gốc đã dùng ở cửa xuất, không thể vừa dùng vừa nhả cùng phần. Hoàn tiền là tác động tài chính; hàng trả phải có chứng từ nhận và đánh giá chất lượng riêng trước khi xét nguồn bán được, không phục sinh quyền giữ đã tiêu thụ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi nghĩa vụ nhả trỏ được quyết định gốc, phiên cam kết, dòng, phần số lượng, đơn vị tính và nguồn hàng thực.
- [ ] Đối chiếu từng đoạn quyền theo cấp = đã dùng + đã nhả + còn giữ; không chỉ kiểm tổng ở đầu đơn.
- [ ] Lượng đề nghị, đang chờ nhả và đã nhả có ý nghĩa riêng; chưa có bằng chứng nguồn thì không báo nhả hoàn tất.
- [ ] Lần nhả mới không vượt phần kết thúc chưa xử lý và phần còn có thể nhả tại đúng điểm quyết định.
- [ ] Quan hệ quyền cha/con hoặc thay thế được khai báo; một thay đổi không làm tăng nguồn hai lần.
- [ ] Giảm đích dùng phiên nguồn/đích; gửi lại không lấy lượng hiện tại để giảm thêm và không sửa ngược lịch sử xuất.
- [ ] Kiểm tra được kết quả cạnh tranh hủy–xuất và hết hạn–chấp nhận; không có cùng phần vừa dùng vừa nhả.
- [ ] Tác vụ hết hạn cũ không tác động phiên gia hạn hoặc quyền đã chuyển sang cam kết đơn hợp lệ.
- [ ] Mất phản hồi, lặp thông báo và cùng mã khác nội dung có kết quả rõ; không đổi mã để nhả mù lần hai.
- [ ] Nhả quyền tương lai, quyền mượn kênh hoặc nguồn đã mất trả đúng phạm vi, không tạo thêm tồn vật lý bán được.
- [ ] Tiền muộn, quyền thu, hoàn tiền và lượt ưu đãi được đối chiếu riêng; kết thúc giữ không tự đóng các nghĩa vụ ấy.
- [ ] Ca O-2206 chứng minh dùng 3, nhả 2, giữ 0; hoàn thành công 315.000 cho thu ròng 525.000, và vẫn thấy được nhánh ngoại lệ chưa xử lý.

## Tài liệu tham khảo

1. [commercetools — Inventory overview](https://docs.commercetools.com/api/inventory-overview): Tra cách tách tồn hiện có, khả dụng và giữ chỗ theo SKU/nguồn để đối chiếu mô hình lượng; chính sách hủy và cửa tiêu thụ quyền của bài vẫn là giả định ca.
2. [Shopify Admin GraphQL — InventoryLevel](https://shopify.dev/docs/api/admin-graphql/latest/objects/InventoryLevel): Tra các trạng thái lượng theo mã hàng và địa điểm, giúp kiểm tra việc nhả ràng buộc không đồng nghĩa tăng hàng vật lý hoặc di chuyển hàng sang kho khác.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra phân biệt hủy thanh toán chưa hoàn tất, hoàn một phần và kết quả hoàn; dùng để tách trạng thái tiền khỏi trạng thái giải phóng hàng, không suy chính sách ưu đãi từ nhà cung cấp.
