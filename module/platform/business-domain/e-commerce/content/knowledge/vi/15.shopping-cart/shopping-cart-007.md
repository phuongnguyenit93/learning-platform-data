# Cho phép chọn một phần giỏ để tiến hành đặt hàng

> **Trọng tâm bài học:** Chốt chính xác dòng và lượng được mua trong một lần đặt, tính quyền trên phần chọn và giữ đúng phần còn lại cho lần mua sau. **Nguyên tắc cốt lõi:** Bỏ chọn không phải xóa hay hủy đơn; kết quả đã chấp nhận phải gắn với một ý định và bản phân bổ cố định, không được đổi thành việc mua phần giỏ hiện tại khi gửi lại.

## Mục tiêu học tập

- Phân biệt lượng giỏ, lượng chọn, lượng được chấp nhận và lượng còn lại theo đúng đơn vị bán.
- Tính nền xét ngưỡng, khoản giảm từng đơn vị, quà và tổng tiền chỉ từ phần chọn hợp lệ.
- Thiết kế bản chấp thuận và kết quả chuyển lượng nguồn để không xóa phần chưa mua hoặc phần mới thêm.
- Xác định kết quả khi dòng lỗi, bộ thiếu thành phần, món cuối bị giữ trước hoặc yêu cầu cùng ý định đổi nội dung.
- Kiểm chứng tiền hoàn từ đơn gốc và hạn mức đang xử lý, độc lập với lựa chọn hiện tại trên giỏ.

## 1. Chọn để mua là một quyết định riêng, không phải xóa phần còn lại

Khách có thể để nhiều món trong giỏ nhưng chỉ muốn đặt một số món ở lần này: hai bình nước và một túi, còn cốc cùng hộp trà để mua sau. Hệ thống cần tính đúng số phải trả cho phần được chọn, giữ đúng hàng khi chấp nhận đơn và giữ lại phần chưa mua mà không biến nó thành một đơn thứ hai.

Một dấu tích trên dòng giỏ không đồng nghĩa hàng đã được giữ. Một số tiền hiện dưới nút đặt hàng cũng chưa chắc là số được chấp nhận nếu khách vừa đổi lượng, mã giảm vừa hết hạn hoặc một đơn vị cuối đã được người khác mua. Vì vậy, yêu cầu “chọn một phần giỏ” phải mô tả được cả ý định chọn, tập được phép đặt và kết quả cam kết, không chỉ mô tả checkbox.

Phân biệt ít nhất bốn việc:

| Việc khách hoặc hệ thống thực hiện | Tác động cần hiểu đúng | Điều chưa được suy ra |
|---|---|---|
| Bỏ chọn một dòng | Dòng còn trong giỏ, không tham gia lần đặt đang chuẩn bị | Không xóa dòng; không phát sinh hủy hay hoàn tiền |
| Xóa một dòng | Bỏ nội dung khỏi giỏ theo quy tắc xóa/khôi phục | Không phải hủy một đơn đã được chấp nhận |
| Chấp nhận phần chọn thành đơn | Đóng băng nội dung và quyền lợi của phần đã chấp nhận | Không tự mua phần giỏ chưa chọn |
| Trả một món đã giao | Xử lý quyền trả và tiền theo lịch sử đơn | Không tính tiền hoàn bằng giỏ còn lại hoặc giá hiện tại |

Ví dụ, khách bỏ chọn cốc 120.000đ trước checkout không được nhận “hoàn 120.000đ”, vì chưa có khoản thu nào cho cốc. Ngược lại, khi túi đã nằm trong đơn đã thu tiền, việc bỏ tích ở một giỏ đang mở không làm túi biến mất khỏi đơn.

Đầu ra của bài toán là một quy tắc mà người mua, vận hành và nhóm phát triển cùng trả lời được: **lần đặt này gồm chính xác những đơn vị nào, với giá và quyền lợi nào, phần nào còn ở lại giỏ, và thao tác gửi lại phải trả về kết quả gì?**

## 2. Chốt đơn vị được chọn trước khi thiết kế thao tác

### 2.1. Chọn theo dòng hay theo một phần số lượng?

Có hai mô hình hợp lệ nhưng không được trộn ngầm:

- **Chọn nguyên dòng:** dòng có số lượng 3 thì tích chọn nghĩa là mua cả 3. Muốn mua 1, khách sửa lượng hoặc tách phần mua theo một thao tác được mô tả rõ.
- **Chọn một phần số lượng:** dòng giữ lượng trong giỏ là 3 nhưng khách có thể chọn mua 1. Hệ thống phải thể hiện đồng thời lượng đang có, lượng mua lần này và lượng còn lại.

Không thể đặt một checkbox cạnh “× 3” rồi đến màn xác nhận chỉ đặt 1 mà không giải thích. Cũng không được hỗ trợ lượng chọn ở API nhưng màn hình vẫn cộng tiền cho cả dòng.

Trong phần lớn ví dụ chính của bài, chọn theo nguyên dòng. Các nhánh ghi rõ “chọn theo lượng” dùng mô hình thứ hai để phân tích riêng; không tự áp nhánh đó vào ca chính.

Nếu cho chọn theo lượng, với dòng i:

```text
q_gio_i: lượng đang lưu trong giỏ
q_chon_i: lượng khách muốn mua trong lần này
q_con_i: lượng còn ở giỏ sau khi phần chọn được chấp nhận

0 <= q_chon_i <= q_gio_i
q_con_i = q_gio_i - q_chon_da_chap_nhan_i
```

Các đại lượng này còn phải đúng đơn vị bán. Dòng “hộp 6 chiếc” có q_gio = 2 là hai hộp, không tự cho chọn 3 chiếc nếu chào bán chỉ theo hộp. Đơn vị lẻ có thể được chọn chỉ khi có chào bán và quy tắc chuyển đơn vị thực sự hỗ trợ.

### 2.2. Dòng thương mại, nhóm bắt buộc và kiện giao khác nhau

Một combo có thể hiển thị ba thành phần nhưng chỉ được mua theo một bộ. Một phụ kiện được mua rẻ khi kèm máy có thể là dòng riêng nhưng bị phụ thuộc điều kiện. Một đơn được giao thành hai kiện không có nghĩa khách phải chọn đồng thời mọi món dự kiến đi trong một kiện.

| Đối tượng | Cách xác định phạm vi chọn | Câu hỏi phải chốt |
|---|---|---|
| Hàng lẻ độc lập | Chọn theo dòng hoặc lượng được hỗ trợ | Có lượng tối thiểu, bước lượng hay hạn mức không? |
| Bộ không tách bán | Chọn đơn vị bộ; các thành phần đi cùng | Có cho mua thành phần riêng bằng chào bán khác không? |
| Bộ cấu hình | Chọn một cấu hình đã đủ thành phần bắt buộc | Thiếu lựa chọn nào thì chưa được đặt? |
| Quà theo điều kiện | Quyền được tính từ phần hàng mua đã chọn | Khách có quyền chọn món quà nào, có được từ chối nhận không? |
| Hàng mua kèm có giá | Theo quan hệ mua kèm đã công bố | Bỏ hàng chính thì bỏ kèm, tính giá khác hay yêu cầu chọn lại? |
| Nhóm nhà bán | Có thể chọn cả nhóm nếu hỗ trợ | Chọn nhóm có bao gồm dòng lỗi hoặc dòng chưa đủ cấu hình không? |
| Kiện giao dự kiến | Kết quả thực hiện sau lựa chọn | Có thực sự là ràng buộc mua chung hay chỉ cách gom giao? |

Chọn “tất cả” phải định nghĩa mẫu số. Nếu giỏ có 7 dòng, trong đó 2 dòng đã ngừng bán, nút “chọn tất cả hàng có thể mua” chỉ tác động 5 dòng và phải nói rõ 2 dòng không được chọn. Nếu nút mang nghĩa chọn cả 7 để khách tự sửa lỗi thì không được hiển thị như đã có 7 dòng đủ điều kiện đặt.

### 2.3. Định danh lựa chọn bằng cam kết mua

Phạm vi chọn không nên dựa vào số thứ tự dòng trên màn hình. Sắp xếp lại, gộp hai dòng tương đương hoặc tải thêm trang có thể làm vị trí thay đổi. Cần nhận diện dòng cùng nhà bán, biến thể, cấu hình, đơn vị và vai trò thương mại.

Cùng SKU nhưng một dòng có khắc tên và một dòng không khắc không được tráo lựa chọn cho nhau. Dòng quà của SKU A cũng không được trở thành hàng mua A chỉ vì khách bỏ chọn một dòng khác cùng mã.

## 3. Xác định phần chọn được phép đặt và phần bị chặn

### 3.1. Tách ý định, điều kiện và cam kết

Để mô tả rõ đầu ra, có thể dùng các tập nghiệp vụ sau:

1. **Nội dung giỏ:** mọi dòng còn được lưu, kể cả chưa chọn hoặc không còn mua được.
2. **Phần khách chọn:** dòng và lượng khách xác nhận muốn mua ở lần này.
3. **Phần hàng mua hợp lệ:** phần chọn đã qua kiểm tra chào bán, lượng, cấu hình, địa chỉ và các điều kiện áp dụng.
4. **Phần phụ thuộc phải đi kèm:** thành phần bộ hoặc món quà đã chọn hợp lệ theo quyền của phần hàng mua.
5. **Phần đã được chấp nhận:** đúng bản dòng, lượng, tiền và quyền đã tạo thành đơn.

Tập ở bước 2 không được âm thầm thu nhỏ thành bước 3 rồi thu tiền ngay. Nếu khách chọn A và B nhưng B không mua được, việc tự đặt A có thể khiến A mất ưu đãi, không đủ ngưỡng hoặc không còn đáp ứng mục đích mua. Có thể đề xuất mua A riêng, nhưng đó là một bản lựa chọn và báo giá mới cần khách đồng ý.

Trong mô hình của ca chính, **toàn bộ phần chọn phải hợp lệ thì mới chấp nhận**. Nếu hệ thống muốn cho “đặt các dòng còn hợp lệ”, cần một thao tác riêng nêu đúng phần bị bỏ và kết quả tiền mới; không gọi đó là thành công của yêu cầu cũ.

### 3.2. Lỗi ở dòng chưa chọn có chặn không?

Nguyên tắc là chỉ chặn khi lỗi thật sự làm mất tính hợp lệ của phần định đặt, không chặn theo sự tồn tại của một dòng lỗi bất kỳ trong giỏ.

| Tình trạng | Tác động đến lần đặt phần chọn |
|---|---|
| Dòng chưa chọn đã ngừng bán, độc lập với phần chọn | Cảnh báo ở dòng; không chặn phần chọn hợp lệ |
| Dòng chưa chọn là thành phần bắt buộc của bộ đang chọn | Bộ chưa hợp lệ; phải chọn đủ hoặc bỏ bộ |
| Dòng chọn thiếu cấu hình bắt buộc | Chặn xác nhận phần chọn, chỉ rõ dòng cần sửa |
| Dòng chưa chọn dùng chung nguồn tồn với dòng chọn | Không giữ lượng chưa chọn; kiểm tra nhu cầu thực sự của phần chọn trên nguồn chung |
| Địa chỉ chưa có làm chưa tính được phí cho phần chọn | Chưa được coi tổng là số tiền xác nhận cuối cùng |
| Mã trên giỏ không còn hợp lệ khi chỉ chọn một phần | Tính lại, giải thích mã không áp dụng; xin chấp thuận bản mới nếu trước đó khách đồng ý bản khác |

Có thể giữ nguyên ý định tích chọn trên một dòng đang lỗi để khách sửa dễ hơn, miễn là tách được “đã chọn” và “đủ điều kiện đặt”. Không đổi dấu tích thành tín hiệu ngầm rằng đã giữ hàng.

### 3.3. Không có hàng mua được chọn

Khi q_chon của mọi dòng hàng mua bằng 0, lần đặt không có phạm vi. Không tạo đơn 0đ chỉ từ quà, không tiêu lượt mã và không giữ điểm. Nút đặt hàng phải bị vô hiệu hóa hoặc trả lý do cần chọn hàng.

Một đơn có hàng mua hợp lệ nhưng sau ưu đãi còn 0đ là trường hợp khác: vẫn có dòng hàng, nghĩa vụ giao và quyền sử dụng ưu đãi. Không được suy từ tổng tiền bằng 0 rằng không cần kiểm tra quyền hoặc tồn.

## 4. Tính tiền và quyền lợi trên đúng phần chọn

### 4.1. Thứ tự tính cần thống nhất

Một quy trình có thể nghiệm thu được gồm:

1. Nhận diện dòng và lượng khách chọn, cùng các phụ thuộc của chúng.
2. Áp điều kiện bán và giá theo đúng lượng được chọn mua, không mặc định lấy lượng đang để trong giỏ.
3. Xác định tập hàng xét ngưỡng và tập hàng được nhận từng lớp giảm.
4. Tính giảm, phân bổ xuống đúng dòng hoặc đơn vị, xử lý phần dư theo quy tắc ổn định.
5. Xác định quyền quà, điểm đổi và các quyền một lần của phần chọn.
6. Tính phí cho địa chỉ/dịch vụ và phạm vi giao của lần đặt; áp hỗ trợ giao đúng trần.
7. Trình bày tổng cùng phần điều kiện đã thay đổi; ghi nhận khách đồng ý đúng bản.
8. Khi chấp nhận, chốt bản tiền và quyền cùng kết quả giữ nguồn lực theo chính sách.

Trình tự thực tế có thể khác nếu chương trình quy định điểm đổi trước mã hoặc ngưỡng sau loại giảm khác. Điều cần giữ là **mỗi lớp có nền rõ ràng**, không thay nền chỉ vì giỏ còn có những dòng chưa chọn.

### 4.2. Hai tập của một ưu đãi

“Tập xét ngưỡng” và “tập nhận giảm” có thể khác nhau. Ví dụ mã của nhà bán An có thể cho xét tất cả hàng đủ điều kiện của An nhưng chỉ giảm nhóm bình. Món của nhà bán Bình đang để lại giỏ không giúp đạt ngưỡng của An. Món được chọn nhưng thuộc nhóm loại trừ cũng không tự giúp đạt ngưỡng.

Với một chương trình P, ghi rõ:

```text
Nền xét ngưỡng P = tổng giá trị đúng lớp tiền của các đơn vị
                  vừa được chọn mua vừa thuộc tập xét P

Tiền giảm P chỉ được phân bổ cho đơn vị
                  vừa được chọn mua vừa thuộc tập nhận P
```

Không cộng tiền của dòng chưa chọn vào ngưỡng rồi chia giảm cho dòng chọn. Cách đó cho phép khách nhận quyền của một giỏ lớn nhưng thực mua một giỏ nhỏ.

### 4.3. Phí giao và hỗ trợ phí

Phí cho lần đặt không nhất thiết bằng phí ước tính trước đó của toàn giỏ. Bỏ chọn một nhà bán có thể bỏ một phí nhóm; bỏ một món cồng kềnh có thể đổi cấu phần phí. Ngược lại, bỏ món để lại giỏ có thể làm mất ngưỡng hỗ trợ giao.

Nếu một lần checkout tạo nhiều đơn theo nhà bán, phải chốt phạm vi ngưỡng và trần là theo toàn lần đặt, theo nhà bán hay theo từng đơn con. Không nhân một lượt miễn phí thành nhiều lượt chỉ vì phần chọn được tách đơn kỹ thuật hoặc tách kiện.

### 4.4. Điểm, số dư và mã dùng một lần

Điểm được đề nghị sử dụng phải tính theo giới hạn của phần chọn. Dấu tích của dòng chưa mua không giữ thêm điểm. Nếu phần chọn mới cần ít điểm hơn, giao diện phải nêu lượng điểm áp dụng thực tế và tiền cần trả; không tự tiêu phần dư ở một đơn chưa được khách chọn.

Mã một lần có thể vẫn xuất hiện trong giỏ còn lại sau lần đặt đầu, nhưng quyền sử dụng đã có thể bị giữ hoặc tiêu ở đơn đầu. Không cho lần đặt phần còn lại hưởng mã lần nữa chỉ vì khách chưa xóa ô mã. Ngược lại, bỏ chọn một dòng đơn thuần chưa phải là sử dụng mã thành công.

## 5. Ví dụ hoàn chỉnh: giỏ lớn nhưng chỉ đặt A và B

### 5.1. Dữ kiện và chính sách

Giỏ G-18 có các dòng hàng mua dưới đây, cùng một nhà bán và cùng địa chỉ giao. Giá đã bao gồm các khoản tiền hàng cần xét trong ví dụ; không thêm thuế ngoài bảng.

| Dòng | Hàng và đơn vị bán | Lượng trong giỏ | Đơn giá | Tiền trước giảm | Chọn lần này |
|---|---|---:|---:|---:|---|
| L1 | Bình A, chiếc | 2 | 300.000đ | 600.000đ | Cả 2 |
| L2 | Túi B, chiếc | 1 | 400.000đ | 400.000đ | Cả 1 |
| L3 | Hộp trà C, hộp | 1 | 250.000đ | 250.000đ | Không |
| L4 | Cốc D, chiếc | 2 | 120.000đ | 240.000đ | Không |

Tổng tiền hàng đang lưu trước giảm là 1.490.000đ. Phần chưa chọn có C và D, trị giá trước giảm 490.000đ; con số này không được tính vào lần đặt A và B.

Chính sách mẫu của ca chính:

- Giá theo bảng, không có bậc lượng khác.
- Mã M100 giảm cố định 100.000đ nếu hàng A/B được chọn có tổng trước mã từ 900.000đ trở lên. Chỉ A/B được xét và nhận giảm; C/D bị loại trừ.
- Mã phân bổ theo tỷ trọng tiền A/B trước mã, xuống từng đơn vị; tổng phân bổ phải bằng 100.000đ.
- Quà G giá 0đ, một suất cho lần đặt có hàng A/B sau mã từ 900.000đ trở lên. Đây không phải món mua thêm và không được đặt riêng.
- Quà được giữ khi đơn được chấp nhận. Mô hình mẫu yêu cầu có quà đã chọn mới chấp nhận gói quyền lợi này; nếu thiếu quà thì đề nghị phương án mới cần khách đồng ý, không tự thay.
- Phí giao cho lần đặt A/B và G là 30.000đ, không được giảm trong ca chính. Không dùng điểm hoặc số dư mua hàng.
- Kiểm tra tồn và giữ đủ hàng/quà ở mốc chấp nhận. Tồn khả dụng ban đầu A:2, B:1, C:3, D:5, G:1. Xem hoặc tích chọn không giữ trước.
- Sau khi thu và giao đủ, chính sách ca hoàn bảo lưu giá đã phân bổ của hàng giữ. B được chấp nhận trả; phí 30.000đ không hoàn và khách được miễn thu hồi G. Ca này là giả định thương mại của ví dụ, không phải quy tắc bắt buộc cho mọi chương trình quà.

### 5.2. Tính trên phần chọn

Phần hàng mua chọn là A:2 và B:1:

```text
Tiền trước mã                       600.000 + 400.000 = 1.000.000đ
Đủ ngưỡng mã M100                   1.000.000 >= 900.000
Giảm cho L1                         100.000 × 600.000 / 1.000.000 = 60.000đ
Giảm cho L2                         100.000 × 400.000 / 1.000.000 = 40.000đ
L1 sau mã                           540.000đ, mỗi A 270.000đ
L2 sau mã                           360.000đ
Tiền A/B sau mã                     900.000đ
Đủ ngưỡng quà                       900.000 >= 900.000
Phí giao                            30.000đ
Tổng phải trả lần này               930.000đ
```

| Dòng của lần đặt | Lượng được chấp nhận | Tiền trước mã | Mã phân bổ | Tiền hàng khách trả |
|---|---:|---:|---:|---:|
| L1 — A | 2 chiếc | 600.000đ | 60.000đ | 540.000đ |
| L2 — B | 1 chiếc | 400.000đ | 40.000đ | 360.000đ |
| G — quà theo quyền của phần chọn | 1 món | 0đ | 0đ | 0đ |
| Cộng tiền hàng | | 1.000.000đ | 100.000đ | 900.000đ |

Không hiển thị “giảm cho giỏ 149.000đ” theo tỷ lệ tùy ý; M100 ở đây là số cố định 100.000đ và chỉ tính trên tập A/B đã chọn. C và D chưa mua không có phần mã đã được chấp nhận, không có số tiền thực trả và không có hạn mức hoàn.

### 5.3. Từ phần chọn sang đơn và phần còn lại

Khách đồng ý bản S18 với A:2/B:1/G:1 và 930.000đ. Ý định đặt I18 được chấp nhận thành O18, giữ A:2/B:1/G:1 đúng một lần. Khả dụng các món đó về 0; C vẫn 3, D vẫn 5 vì không bị giữ bởi lần này.

Kết quả cần trả đủ cả hai phần:

| Bề mặt | Nội dung sau chấp nhận I18 |
|---|---|
| O18 | A:2, B:1, G:1; tiền hàng 900.000đ; phí 30.000đ; tổng 930.000đ; bản M100 và quyền quà đã chốt |
| Giỏ G-18 còn sửa được | C:1 và D:2, trị giá hàng hiện tại 490.000đ; chưa chọn cho ý định mới theo chính sách mẫu |
| Dấu vết chuyển giỏ sang đơn | S18/I18/O18 gắn L1:2 và L2:1; quà gắn quyền của O18, không gắn một lần đặt tương lai |
| Nút đặt lần sau | Chỉ có hiệu lực sau khi khách chọn phạm vi mới và xác nhận báo giá mới |

Trong mô hình này, phần mua thành công được lấy ra khỏi nội dung giỏ còn sửa, nhưng lịch sử liên kết vẫn tồn tại. Một sản phẩm có thể tự hết hàng hoặc đổi giá sau đó; không dùng thay đổi này để sửa bản đơn O18.

Nếu phản hồi bị mất, gửi lại **I18 với cùng nội dung** phải trả O18, không tạo đơn mua C/D. Giỏ còn 490.000đ không làm nội dung của I18 tự đổi thành phần còn lại. Muốn mua C/D cần ý định mới, bản chọn mới và quyền giảm được xét lại.

### 5.4. Tranh món cuối và hoàn một phần

Nhánh tranh tồn là nhánh độc lập trước khi I18 được chấp nhận. Nếu khách khác giữ B cuối trước, I18 không được chấp nhận thiếu B. Không giữ A và G vô thời hạn, không tiêu mã, không thu 930.000đ cho một gói chỉ còn A. Hệ thống cho biết B không còn, tính lại đề xuất A riêng nếu khách muốn tiếp tục và chờ đồng ý.

Ở ca chính đã thu/giao đủ O18, khi nhận trả hợp lệ một B, số tiền hàng được hoàn là 360.000đ. Giỏ G-18 còn C/D không tham gia phép tính. Sau hoàn thành công, tiền ròng giữ lại là:

```text
930.000 - 360.000 = 570.000đ
570.000 = A còn giữ 540.000 + phí không hoàn 30.000
```

Gửi lại hồ sơ trả cùng mã không thêm 360.000đ lần nữa. Giả định miễn thu hồi G phải được lưu theo hồ sơ; không được mặc định trừ “giá quà” vào số hoàn vì A/B còn lại sau trả không còn đạt ngưỡng.

### 5.5. Sản phẩm bàn giao: bản chọn S18 và sổ chuyển lượng

Bộ quy tắc **PC-G18** dưới đây hoàn thiện ca chính ở mục 5.1–5.4 thành đầu ra dùng chung cho giao diện, xử lý đặt và nghiệm thu. Các mốc sau là dữ kiện bổ sung của ca này: I18 được chấp nhận lúc 09:00; đơn chờ thu trong khoảng từ 09:00 đến trước 09:15. Thu đủ lúc 09:03 thì nghĩa vụ giao tiếp tục được bảo vệ cho đến xuất, hủy hoặc một quyết định khác hợp lệ; đồng hồ chờ thu cũ không giải phóng hàng đã chuyển sang nghĩa vụ đó. Ca chính xuất/giao đủ lúc 10:00. Không suy mốc này thành quy định chung của mọi cửa hàng.

| Thành phần của PC-G18 | Giá trị phải bàn giao | Điều kiện kiểm chứng |
|---|---|---|
| Nguồn và phạm vi | G-18, bản nội dung v18; chọn nguyên L1:2/L2:1; không chọn L3:1/L4:2 | Không dùng lệnh “mua giỏ hiện tại” để thay tập đã chọn |
| Bản khách đồng ý | S18 gồm đúng A:2/B:1, quà G:1, địa chỉ/dịch vụ mẫu và 930.000đ | Thay nhà bán, cấu hình, lượng hoặc phân bổ phải xét lại hiệu lực chấp thuận |
| Sổ tiền và quyền | A-1/A-2 mỗi chiếc giảm 30.000đ, trả 270.000đ; B-1 giảm 40.000đ, trả 360.000đ; phí 30.000đ; quà 0đ | Tổng giảm 100.000đ, tổng tiền hàng 900.000đ; C/D không có tiền đã trả của O18 |
| Ý định và kết quả | I18 gắn đúng S18, trả O18 hoặc trạng thái xử lý của I18; cùng định danh nhưng khác nội dung trả xung đột | Không cấp ý định mới chỉ vì mất phản hồi hoặc A/B không còn trong giỏ |
| Nguồn lực và phần còn lại | Giữ A:2/B:1/G:1 khi chấp nhận; chuyển L1:2/L2:1 ra khỏi phần còn sửa; C:1/D:2 ở lại | Chỉ chuyển lượng của v18; một A thêm mới sau đó không thuộc lượng cần dọn của I18 |
| Trả sau giao | R-B18 nhận đúng B-1; chính sách bảo lưu A, phí không hoàn, miễn thu hồi G; nghĩa vụ RF-B18 = 360.000đ | Đang hoàn vẫn chiếm hạn mức; chỉ kết quả thành công mới cộng vào tiền đã hoàn |

Sổ quyết định của nhánh thành công phải liên kết cả hai đầu: phần nguồn đã chuyển và dòng đơn nhận lượng đó. Nhãn “đã đặt” không thay được liên kết L1 → A-1/A-2 và L2 → B-1.

| Mốc | Phần chọn, giỏ và quyền | Tồn và số tiền đối soát |
|---|---|---|
| CS00 — trước chấp nhận | S18 đã được đồng ý; v18 còn đủ A/B/C/D; G mới là quyền dự kiến | Chưa giữ; khả dụng A:2/B:1/C:3/D:5/G:1; chưa thu |
| CS01 — 09:00 chấp nhận I18 | Một O18 nhận A:2/B:1/G:1; M100 áp dụng cho đúng một lần chuyển này; giỏ còn C:1/D:2 chưa chọn | Giữ A:2/B:1/G:1 một lần; khả dụng A/B/G về 0; C:3/D:5 không đổi; phải thu 930.000đ |
| CS02 — mất phản hồi, gửi lại I18 | Trả O18/trạng thái hiện tại, không diễn giải C/D là phần chọn mới | Không thêm giữ, không thêm lần áp mã và không thêm khoản phải thu |
| CS03 — 09:03 thu đủ; 10:00 xuất/giao đủ | O18 giữ nguyên S18; G thuộc quyền đã thực hiện của O18, không chuyển sang C/D | Thu thành công 930.000đ; hết lượng giữ khi xuất tương ứng, không vì tác vụ chờ thu lúc 09:15 mà tăng khả dụng |
| CS04 — nhận trả B-1 và duyệt R-B18 | B-1 được nhận kiểm tra; A vẫn 540.000đ, miễn thu hồi G được lưu; C/D vẫn là ý định tương lai | Quyền hoàn 360.000đ; RF-B18 đang xử lý chiếm đủ 360.000đ; chưa tính là đã hoàn; B nhận về chưa tự có thể bán |
| CS05 — RF-B18 thành công, thông báo tới lại | Một nghĩa vụ R-B18 đã hoàn; cùng hồ sơ hoặc hồ sơ khác tranh B-1 không được cấp lại quyền đã sử dụng | Đã hoàn 360.000đ một lần; ròng 570.000đ = A 540.000đ + phí 30.000đ; không sinh khoản hoàn cho G/C/D |

Đối chiếu lượng nguồn của ca: v18 có A:2/B:1/C:1/D:2; lượng chuyển là A:2/B:1 và lượng ở lại là C:1/D:2. G được sinh từ quyền của phần chọn, không lấy ra từ lượng hàng mua v18. Nếu khách thêm một A mới sau CS01 thì giỏ có thêm A:1, nhưng không được cộng lượng mới này vào phép đối chiếu v18 rồi xóa nhầm nó. M100 có được cấp lại sau hủy/trả hay không phải theo chính sách của chương trình; ca này không tự phục hồi quyền chỉ vì khách mở giỏ còn lại.

**Bốn lý do chọn thiết kế này:**

1. **Lưu lượng nguồn cùng bản chọn:** biết đúng hai A cũ đã chuyển, nên dọn phần thành công không xóa A mới thêm hoặc phần dòng còn lại ở mô hình chọn theo lượng.
2. **Tách giá trị từng đơn vị khỏi tổng giỏ:** 360.000đ của B là tiền lịch sử; 490.000đ C/D hoặc giá hiện tại không thể trở thành nền hoàn.
3. **Định danh một ý định thay vì bám màn hình:** cùng I18 được trả về kết quả cũ ngay cả sau khi A/B đã rời giỏ; nội dung mới cần ý định mới để tránh mua nhầm phần còn lại.
4. **Tách dự kiến, giữ, thu và hoàn:** chọn đủ không có nghĩa còn hàng; một khoản hoàn đang chờ không phải chưa có nghĩa vụ và cũng chưa phải tiền đã hoàn thành công.

### 5.6. Given–When–Then và các biên độc lập

| Ca | Given — điều kiện | When — sự kiện | Then — kết quả cần thấy |
|---|---|---|---|
| PC-G1 | CS00, đúng S18, đủ A/B/G, C/D không có phụ thuộc | Chấp nhận I18 | Chỉ giữ A:2/B:1/G:1, tạo một O18 tổng 930.000đ; C/D ở giỏ, không giữ và không thu cho chúng |
| PC-G2 | I18 đang xử lý hoặc đã chấp nhận nhưng mất phản hồi | Cùng I18 và cùng nội dung được gửi lại | Trả trạng thái/đơn của chính I18, không mua C/D, không tạo giữ hay khoản thu thứ hai |
| PC-G3 | I18 đã liên kết S18 | Gửi I18 nhưng đổi tập sang C/D | Trả xung đột nội dung; không thay O18 hoặc dùng cùng định danh để nhận đơn mới |
| PC-G4 | CS01 hoàn tất, khách vừa thêm một A bằng thao tác mới | Nhận lại thông báo chuyển lượng nguồn v18 | Giỏ giữ C:1/D:2 và A mới:1; lượng v18 chỉ chuyển đúng một lần |
| PC-G5 | CS03 đã thu/giao đủ, B-1 đủ điều kiện trả, chưa có quyền hoàn khác | Duyệt R-B18 rồi nhận lại cùng yêu cầu khi RF-B18 chưa rõ kết quả | Chỉ có quyền hoàn 360.000đ; trạng thái chờ chiếm hạn mức đó, không phát thêm lần hoàn |
| PC-G6 | RF-B18 đang xử lý | Nhận hai thông báo thành công của cùng giao dịch | Tổng thành công 360.000đ một lần, ròng 570.000đ; không nhận trả B hoặc phục hồi quà thêm lần nữa |
| PC-G7 | Nhánh độc lập trước CS01: B cuối hoặc G cuối thuộc giao dịch khác | I18 cố chấp nhận gói S18 | Không chấp nhận gói thiếu; không giữ A vô hạn hay tự đặt A riêng; mọi phương án thay thế phải có bản và chấp thuận mới |
| PC-G8 | Nhánh thay CS03 trở đi: chưa thu, đã hết giữ hợp lệ; A/B/G được giải phóng và B không còn | Thực nhận 930.000đ muộn, cùng thông báo tới hai lần | Ghi một khoản thu và nghĩa vụ hoàn 930.000đ theo chính sách không tiếp tục; không mua C/D thay thế, không lấy B của đơn khác |

PC-G7 và PC-G8 không cộng vào sổ CS00–CS05. Trong PC-G8, tiền ròng sau khi khoản hoàn toàn bộ thành công là 0đ; trong ca chính, ròng sau trả B là 570.000đ. Hai kết quả phản ánh hai lịch sử khác nhau, không phải hai lần hoàn của cùng đơn thành công. Nếu C chưa chọn đã ngừng bán nhưng vẫn độc lập với A/B, chỉ cảnh báo C; đó không phải lý do chặn PC-G1.

## 6. Đổi lựa chọn làm đổi giá, ngưỡng và lượng còn lại

### 6.1. Chỉ mua một A và một B

Đây là nhánh độc lập, khởi đầu từ giỏ ban đầu của mục 5 và **chỉ áp dụng nếu hệ thống hỗ trợ chọn theo lượng**. Khách chọn A:1/B:1, C/D chưa chọn. Không tiếp nối ca O18 đã mua cả hai A.

| Khoản | Kết quả |
|---|---:|
| A:1 trước giảm | 300.000đ |
| B:1 trước giảm | 400.000đ |
| Nền A/B xét M100 | 700.000đ |
| M100 | Không đủ 900.000đ, giảm 0đ |
| Nền A/B xét quà | 700.000đ, không đủ ngưỡng |
| Tiền hàng | 700.000đ |
| Phí giao theo giả định nhánh | 30.000đ |
| Tổng cần đồng ý | 730.000đ |

Nếu nhánh được chấp nhận, chỉ giữ A:1/B:1. Giỏ còn A:1/C:1/D:2, có tổng giá niêm yết hiện tại 790.000đ. Không xóa cả L1 có hai A, không đặt hai A chỉ vì dòng gốc ghi lượng 2. Quyền hoàn của A được mua ở nhánh này là 300.000đ nếu bảo lưu giá, không phải 270.000đ của ca chính.

Không được lấy mã 60.000đ đã hiển thị cho L1 khi chọn hai A để chia đôi còn 30.000đ giảm cho một A. Phần chọn mới không còn đủ ngưỡng nên cần tính lại toàn bộ quyền liên quan.

### 6.2. Chọn thêm C không tự cứu ngưỡng A/B

Tiếp tục phân tích cùng nhánh lựa chọn A:1/B:1 nhưng thêm C:1 trước chấp nhận. Tổng hàng được chọn là 950.000đ, nhưng nền xét M100 vẫn chỉ A/B = 700.000đ. Mã và quà vẫn không đủ điều kiện. Với giả định phí vẫn 30.000đ, tổng cần trả là 980.000đ.

Điểm cần nghiệm thu là 950.000đ ở đầu giỏ không được dùng thay nền 700.000đ của chương trình. Giao diện cần nói “mua thêm 200.000đ hàng thuộc nhóm A/B” thay vì “chỉ thiếu 0đ” do nhìn tổng cả C.

### 6.3. Giá bậc dùng lượng nào?

Giả sử một chào bán khác quy định mua từ 3 chiếc P trong cùng lần đặt thì đơn giá 90.000đ, dưới 3 chiếc giá 100.000đ. Giỏ lưu 4 P nhưng khách chọn 2. Nếu chính sách bậc tính theo lượng mua của lần đặt, giá phần chọn là 200.000đ, không phải 180.000đ. Hai P chưa chọn không được dùng để lấy bậc rồi mua sau vẫn kỳ vọng giá cũ.

Nếu chương trình cố ý xét lượng mua tích lũy theo tài khoản thì đó là chính sách khác, phải có sổ tích lũy, mốc ghi nhận và cách xử lý trả hàng. Không dùng “giỏ đang có 4” thay cho bằng chứng đã mua tích lũy.

### 6.4. Cùng tổng không có nghĩa cùng bản được đồng ý

Hai phần chọn có thể cùng 730.000đ nhưng khác nhà bán, thời gian giao, bảo hành hoặc quyền hoàn theo dòng. Khi chuyển phần chọn, phải so sánh cả dòng/lượng/cấu hình, phân bổ giảm và quyền, không chỉ so tổng.

Ví dụ khách bỏ B của nhà bán An rồi chọn B của nhà bán Bình có cùng giá. Không được gửi đơn sang Bình bằng sự đồng ý đã dành cho An chỉ vì tổng không đổi.

## 7. Xử lý bộ, quà và các phụ thuộc khi chọn một phần

### 7.1. Không tách một bộ không cho bán rời

Nếu một bộ K gồm máy M và cốc N được bán 800.000đ và chỉ cho mua cả bộ, tích riêng M không phải là phần chọn hợp lệ của K. Có thể:

- Chọn cả đơn vị K với M và N;
- Bỏ cả đơn vị K khỏi lần đặt;
- Chuyển sang chào bán lẻ M nếu có, nhưng đó là lựa chọn khác, giá khác và cần khách xác nhận.

Không dùng phân bổ nội bộ của M trong bộ làm giá bán lẻ M. Phân bổ phục vụ đối soát và hoàn theo chính sách, không mặc nhiên cấp quyền mua rời.

Nếu K có hai bộ và khách chọn một bộ, phải giữ đúng định mức của một bộ. Không chọn một M của bộ thứ nhất với một N của bộ thứ hai theo vị trí màn hình mà làm mất dấu cấu hình/định danh của từng bộ.

### 7.2. Quà bám vào phần mua được chọn

Sau mỗi thay đổi có tác động, quyền quà phải được xét từ phần hàng mua đang chọn và bản chính sách phù hợp. Các tình trạng cần phân biệt:

| Tình trạng | Hành vi đúng |
|---|---|
| Chưa đủ điều kiện quà | Không tạo quà có thể đặt; có thể giới thiệu điều kiện còn thiếu |
| Đủ quyền nhưng chưa chọn món quà bắt buộc | Yêu cầu chọn món hợp lệ trước xác nhận hoặc theo phương án đã công bố |
| Đã chọn quà và phần hàng mua vẫn đủ điều kiện | Đưa quà vào phạm vi thực hiện, kiểm tra tồn/giữ theo mốc cam kết |
| Bỏ chọn hàng làm mất quyền | Bỏ quà khỏi bản dự kiến hoặc yêu cầu chọn lại phương án; giải thích thay đổi |
| Quà hết sau khi đã xác nhận đơn | Xử lý nghĩa vụ đã cam kết, không đổi checkbox giỏ để xóa lời hứa |

Giá quà 0đ không có nghĩa không cần giữ tồn. Một món quà cuối vẫn phải được phân xử giữa các giao dịch. Nếu phần mua A/B của O18 được chấp nhận, G thuộc O18; không để G tiếp tục ở giỏ C/D như quyền chưa dùng.

### 7.3. Mua kèm có giá và nhóm buộc mua cùng

Với phụ kiện giá 50.000đ chỉ khi mua máy, phải chốt khi khách bỏ máy:

1. Không cho đặt phụ kiện bằng giá kèm, chỉ ra điều kiện;
2. Đề xuất phụ kiện ở giá lẻ nếu có và xin đồng ý;
3. Bỏ phụ kiện khỏi phần chọn với thông báo rõ, rồi đưa khách qua xác nhận phần mới.

Không tự thu 150.000đ giá lẻ cho món khách đang thấy 50.000đ. Cũng không tự giữ giá 50.000đ nếu điều kiện đã mất. Quy tắc cần nêu giá trị thông báo, thời điểm tính lại và bản được khách chấp thuận.

## 8. Quản lý phiên bản lựa chọn và thay đổi đồng thời

### 8.1. Lựa chọn có thể khác giữa các thiết bị

Cần chọn rõ trạng thái chọn là dùng chung theo giỏ tài khoản, theo thiết bị hay theo phiên checkout. Không có một lựa chọn đúng cho mọi sản phẩm, nhưng không được để hai màn hình cùng tưởng mình sở hữu “phần chọn cuối cùng” mà hệ thống không có cách phân xử.

Trong mô hình dùng chung, một thay đổi ở điện thoại làm bản chọn trên máy tính cũ đi. Trong mô hình theo phiên checkout, hai tập chọn có thể cùng tồn tại nhưng phải dùng định danh riêng và cùng chịu hạn mức/tồn chung. Cả hai mô hình đều phải ngăn gửi lại cùng ý định thành hai đơn.

### 8.2. Bản để xác nhận cần chứa gì?

Bản được đồng ý cần xác định được ít nhất:

- Giỏ và phiên bản nội dung nguồn;
- Dòng gốc, lượng chọn cùng cấu hình/nhà bán/đơn vị;
- Bản tính tiền, phạm vi mã và phân bổ đến mức cần hoàn;
- Quyền quà, lựa chọn quà, lượng điểm hoặc số dư dự kiến dùng;
- Địa chỉ hoặc vùng, dịch vụ và phí của phần chọn;
- Thời hạn và điều kiện còn phải kiểm tra ở chấp nhận;
- Trạng thái khách đã đồng ý hay mới chỉ được hiển thị.

Không nhất thiết bắt mọi lỗi thời nhỏ đều làm khách chọn lại toàn bộ. Có thể cho phép thay đổi không ảnh hưởng nghiệp vụ, như sắp xếp dòng, nhưng cần quy tắc nhận diện rõ. Khi lượng chọn hoặc tiền theo dòng đổi, không dùng sự đồng ý cũ.

### 8.3. Phản hồi cũ không được phục hồi lựa chọn cũ

Khách bỏ B rồi nhanh chóng chọn lại B. Hai yêu cầu có thể trả kết quả ngược thứ tự. Màn hình không được để phản hồi “bỏ B” cũ ghi đè bản “đã chọn B” mới. Thông tin tiền và quyền phải gắn với đúng bản chọn đang hiển thị; không để checkbox ở bản mới còn tổng tiền của bản cũ.

Tương tự, nếu tab thứ hai xóa L2 trong lúc tab đầu chuẩn bị xác nhận S18, phải trả một kết quả rõ: bản S18 vẫn được bảo vệ hợp lệ theo hợp đồng đã công bố, hoặc S18 lỗi thời và cần xác nhận lại. Không âm thầm thay L2 bằng dòng khác cùng SKU.

### 8.4. Chọn tất cả không phải yêu cầu mua mọi món có thể xuất hiện sau đó

Nếu người dùng chọn tất cả ở bản giỏ v10 có A/B, sau đó đồng bộ từ thiết bị khác thêm C, cần quy định C có được tự chọn không. Phương án an toàn cho sự đồng ý là C mới không tự được đưa vào bản checkout đã chốt; nếu chính sách mặc định chọn dòng mới, vẫn phải cập nhật rõ bản và số tiền trước khi khách xác nhận.

Một nút “mua phần đã chọn” không được biến thành “mua toàn giỏ hiện tại” tại thời điểm xử lý chỉ vì request không ghi đủ tập dòng.

## 9. Chuyển phần chọn sang đơn mà không làm mất phần giỏ còn lại

### 9.1. Chấp nhận là một kết quả nghiệp vụ nhất quán

Yêu cầu đặt phải cho một kết quả đủ rõ để biết phần nào đã chuyển. Với ca chính, thành công của I18 đồng nghĩa O18 nhận A:2/B:1/G:1 theo S18, còn C/D không thuộc đơn. Việc tạo được mã đơn nhưng không biết giữ được B hay tiêu được M100 không phải thành công hoàn chỉnh của bản đó.

Nếu quá trình xử lý chưa xong, trả trạng thái đang xử lý với định danh I18 và cách truy vấn. Không báo thất bại chắc chắn chỉ vì một bước phản hồi chậm trong khi có thể đã chấp nhận.

### 9.2. Xử lý giỏ còn lại theo đúng lượng nguồn

Có thể chọn cách xóa phần đã mua khỏi giỏ, hoặc giữ dòng có nhãn đã chuyển để người dùng xem. Dù hình thức nào, phải bảo toàn:

```text
Lượng nguồn trước chuyển
  = lượng đã chuyển thành công
  + lượng còn để mua trong giỏ
```

Đẳng thức này xét phần lượng của bản nguồn đang chuyển, không cộng nhầm lượt thêm hàng mới sau đó. Nếu khách thêm một A mới sau khi S18 đã được chấp nhận, thao tác dọn phần mua cũ không được xóa cả A mới.

Khi chỉ chọn một phần lượng, phải bớt đúng lượng đã chấp nhận. Dòng còn lại có thể đổi giá dự kiến do không còn đủ bậc; đó là báo giá cho lần mua tương lai, không làm đổi đơn vừa mua.

### 9.3. Đơn thất bại hay bị hủy không tự “undo” mọi thứ trong giỏ

Nếu I18 bị từ chối trước cam kết, phần chọn có thể còn nguyên để khách sửa, kèm lý do từ chối. Nếu O18 đã được chấp nhận rồi bị hủy sau đó, cần quyết định riêng việc “mua lại”: có khôi phục nội dung vào giỏ không, có gộp với dòng mới không và dùng giá/quyền hiện tại nào.

Không tự thêm A/B trở lại giỏ với giá lịch sử rồi lập tức đặt lại. Cũng không xóa C/D vì khách hủy O18. Lệnh mua lại nên tạo nội dung dự kiến, kiểm tra điều kiện hiện tại và đợi ý định mua mới.

### 9.4. Nhiều đơn con trong một lần đặt

Nếu phần chọn gồm nhiều nhà bán và được tạo thành nhiều đơn con, phải nói rõ mô hình thành công:

- Chỉ chấp nhận khi tất cả phần chọn đều thành công; hoặc
- Có thể thành công một phần, nhưng phạm vi nào thành công, tiền nào được thu và phần nào còn lại phải được nêu rõ trước và sau xử lý.

Bài này không mặc định áp dụng thành công một phần. Nếu cho phép, một lần gửi lại phải trả cùng tập kết quả đã biết, không lặp đơn con thành công và không tự mua phần lỗi với giá mới. Ngưỡng mã, phí giao và quyền một lần cũng phải có cách phân bổ/điều chỉnh phù hợp với mô hình đã chọn.

## 10. Giữ hàng, tiền đến muộn và quyền hoàn của phần đã mua

### 10.1. Chọn không thay giữ hàng

Khách A và khách B đều có thể tích chọn một sản phẩm cuối trong giỏ của mình. Cả hai giao diện cùng hiển thị dự kiến không có nghĩa cửa hàng có hai sản phẩm. Tại mốc giữ/chấp nhận, chỉ một giao dịch được cam kết lượng cuối.

Trong mô hình mẫu, nhu cầu giữ gồm đúng A:2/B:1/G:1; không giữ C/D. Nếu một nguồn kho được dùng cho cả dòng lẻ và thành phần bộ, phải cộng nhu cầu vật lý của phần chọn trên cùng nguồn trước khi quyết định đủ hàng. Tách dòng trên màn hình không sinh thêm khả dụng.

Sơ đồ sau mô tả ranh giới lựa chọn và cam kết, không chỉ định kỹ thuật khóa hay cơ sở dữ liệu:

```mermaid
flowchart TD
    A["Khách xác định dòng và lượng muốn mua"] --> B["Lập bản chọn theo đúng giỏ nguồn"]
    B --> C{"Phần chọn và phụ thuộc hợp lệ?"}
    C -- "Không" --> D["Nêu dòng cần sửa, không tự bỏ để đặt"]
    C -- "Có" --> E["Tính tiền, ngưỡng, quà và phí của phần chọn"]
    E --> F["Khách đồng ý đúng bản lựa chọn"]
    F --> G{"Ý định đã được tiếp nhận?"}
    R["Gửi lại cùng ý định và nội dung"] --> G
    G -- "Có" --> H["Trả lại cùng đơn hoặc trạng thái xử lý"]
    G -- "Chưa" --> I{"Bản còn hợp lệ và giữ đủ nguồn lực?"}
    I -- "Không" --> J["Không chấp nhận gói cũ, đề nghị sửa và xác nhận lại"]
    I -- "Có" --> K["Chấp nhận đơn và chuyển đúng lượng nguồn"]
    K --> L["Giữ phần chưa mua ở giỏ, chưa tự đặt lần tiếp"]
```

Khi kiểm tra yêu cầu gửi lại, cần nhận diện kết quả đã có trước khi dùng tình trạng giỏ còn lại để kết luận “không tìm thấy các dòng chọn”. L1/L2 đã ra khỏi giỏ chính là một kết quả bình thường sau thành công, không phải lý do để yêu cầu khách bấm đặt mới.

### 10.2. Hạn giữ của đơn không phải hạn chọn trên giỏ

Có thể có hạn báo giá, hạn giỏ, hạn giữ hàng của đơn và hạn thanh toán riêng. Hết hạn giỏ sau khi đã chấp nhận O18 không tự hủy quyền của O18. Ngược lại, một giỏ còn mở không kéo dài vô hạn chỗ giữ của đơn đang chờ thu.

Nếu hết giữ hợp lệ, phải giải phóng đúng nguồn đã giữ, đồng thời giải quyết lượt mã/điểm theo chính sách. Không giải phóng lượng chưa từng giữ, cũng không chuyển quyền đó sang C/D chưa chọn.

### 10.3. Tiền đến sau khi đã giải phóng

Nhánh này độc lập với ca thu và giao thành công của mục 5. Giả định O18 đã hết giữ hợp lệ, A/B/G được giải phóng, B cuối được cam kết cho người khác; chính sách không tiếp tục đơn khi không đủ gói và khách chưa đồng ý phương án thay thế.

Nếu thực nhận 930.000đ muộn, phải ghi nhận khoản tiền và nghĩa vụ xử lý tương ứng. Không lấy B của khách khác, không chuyển 930.000đ thành việc mua C/D đang nằm ở giỏ. Trong nhánh chính sách này, phát sinh nghĩa vụ hoàn 930.000đ và theo dõi đến kết quả; không báo “chưa thu nên khỏi xử lý” khi đã có bằng chứng thực nhận.

Cùng thông báo thu đến hai lần không phải hai khoản thực nhận. Nếu thực sự có hai giao dịch tiền khác nhau, cần đối soát cả hai giao dịch thực, không xóa giao dịch thứ hai bằng quy tắc chống lặp thông báo.

### 10.4. Hoàn theo đơn, không theo trạng thái chọn hiện tại

Sau khi khách đặt O18, họ có thể chọn C/D để chuẩn bị O19. Hồ sơ trả B của O18 vẫn dựa trên 360.000đ tiền B đã trả và chính sách của O18, không bù trừ ngầm vào O19.

Một khoản hoàn đang xử lý phải chiếm hạn mức đã duyệt; hai nhân viên không cùng tạo hai khoản 360.000đ cho cùng B. Hoàn thành công, đang chờ, thất bại chắc chắn và chưa biết kết quả là các trạng thái cần tách. Chỉ được thử lại theo kết quả và định danh nghĩa vụ, không theo việc khách bấm lại nút.

## 11. Dữ liệu cần bàn giao và 24 tình huống nghiệm thu

### 11.1. Hồ sơ lựa chọn tối thiểu

Không cần lưu mọi thông tin cá nhân để thực hiện lựa chọn. Cần đủ dữ kiện giao dịch nhằm giải thích và đối soát:

| Nhóm dữ kiện | Nội dung cần xác định | Mục đích |
|---|---|---|
| Phạm vi nguồn | Giỏ, phiên bản, dòng nguồn, nhà bán, cấu hình, đơn vị | Không chuyển nhầm hàng hoặc xóa phần thêm mới |
| Ý định chọn | Lượng giỏ, lượng chọn, loại chọn nguyên dòng/theo lượng | Giải thích phần mua và phần để lại |
| Phụ thuộc | Bộ/thành phần, hàng chính/kèm, suất quà và lựa chọn | Không cho đặt quà rời hoặc bộ thiếu |
| Bản tiền | Giá, bậc, tập xét/nhận giảm, phân bổ, phí | Tính lại tổng và quyền hoàn từ lịch sử |
| Quyền dùng | Mã, điểm, lượt, thời hạn và kết quả giữ/dùng | Không dùng một quyền cho hai lần đặt |
| Chấp thuận | Bản khách đồng ý và mốc đồng ý | Không thu theo phạm vi khách chưa chọn |
| Kết quả đặt | Ý định đặt, đơn, lượng chuyển, trạng thái xử lý | Gửi lại không tạo thêm đơn |
| Đối soát sau đặt | Thu, hoàn, hủy, lượng còn giữ, bản chính sách | Tách thay đổi đơn khỏi giỏ tương lai |

Nhật ký cần mô tả được sự kiện nào đổi phần chọn và vì sao. “Giỏ được cập nhật” không đủ để giải thích vì sao B biến mất khỏi bản xác nhận hay vì sao M100 không còn áp dụng.

### 11.2. Ma trận nghiệm thu

Mỗi ca dưới đây phải dùng bản dữ kiện riêng hoặc mốc bắt đầu được nêu. Không cộng tồn, tiền và quyền của các nhánh thay thế vào ca chính.

| Mã | Điều kiện và hành động | Kết quả quan sát được |
|---|---|---|
| AC01 | Giỏ mục 5, chọn A:2/B:1, chưa chấp nhận | Hàng chọn 1.000.000đ; giảm 100.000đ; quà G:1; phí 30.000đ; tổng 930.000đ |
| AC02 | AC01, C/D không được chọn | C/D không góp ngưỡng, không nhận giảm, không nằm trong lượng giữ của I18 |
| AC03 | Không chọn hàng mua nào | Không tạo đơn chỉ có quà; không giữ điểm/lượt/tồn |
| AC04 | Bỏ chọn L2 trong ca đang chọn A:2/B:1 | Bản mới chỉ A:2, không đủ M100/quà; tiền hàng 600.000đ và phí tính lại theo chính sách; không tự thu bản mới |
| AC05 | Nhánh chọn theo lượng A:1/B:1 từ giỏ ban đầu | M100 và quà đều không đủ; tổng 730.000đ với phí giả định 30.000đ |
| AC06 | AC05 được chấp nhận | Giữ A:1/B:1; giỏ còn A:1/C:1/D:2; không xóa A còn lại |
| AC07 | AC05, chọn thêm C:1 trước chấp nhận | Hàng chọn 950.000đ nhưng nền A/B chỉ 700.000đ; không cấp M100/quà; tổng 980.000đ nếu phí 30.000đ |
| AC08 | Dòng C chưa chọn đã ngừng bán, không có phụ thuộc | C có cảnh báo; không chặn phần A/B hợp lệ |
| AC09 | Một dòng đã chọn thiếu cấu hình | Chặn chấp nhận bản chọn, nêu đúng dòng; không tự đặt các dòng khác |
| AC10 | Chọn một thành phần của bộ không tách bán | Không chấp nhận như mua rời; yêu cầu chọn cả bộ hoặc chuyển chào bán có xác nhận |
| AC11 | Hàng chính bỏ chọn nhưng hàng kèm giá ưu đãi còn chọn | Không giữ giá kèm trái điều kiện; báo phương án và đợi đồng ý nếu thay phạm vi/giá |
| AC12 | Bỏ chọn hàng làm mất quyền quà | Bản mới không mang quà như một dòng độc lập; nêu quyền đã thay đổi |
| AC13 | A/B đủ quyền nhưng G cuối đã bị giao dịch khác giữ | Xử lý theo chính sách gói bắt buộc của ca: không chấp nhận S18 cũ, không tự thay G |
| AC14 | Hai khách cùng đặt B cuối trong ca trước giữ | Tối đa một gói được chấp nhận với B; gói thua không để A/G bị giữ hoặc tiêu mã trái kết quả |
| AC15 | I18 đã thành công nhưng mất phản hồi | Gửi lại cùng I18/cùng nội dung trả O18, đúng một lần giữ và một lần tiêu quyền |
| AC16 | I18 được gửi lại với phạm vi đổi sang C/D | Báo xung đột ý định/nội dung; không biến I18 thành đơn mới |
| AC17 | S18 đã cũ do lượng chọn/nhà bán đổi trước chấp nhận | Không thu theo bản cũ bằng cách thay ngầm dòng; trả bản cần xác nhận lại theo chính sách |
| AC18 | Hai phản hồi tính giá về ngược thứ tự | Màn hình hiển thị checkbox và tiền cùng bản mới nhất, không hồi quyền cũ |
| AC19 | O18 chấp nhận phần A/B, C/D chưa mua | O18 đúng A:2/B:1/G:1, giỏ còn C/D; không phát sinh đơn thứ hai |
| AC20 | Sau chấp nhận S18, khách thêm A bằng ý định mới | Dọn lượng mua của S18 không xóa A mới; liên kết lượng nguồn có thể đối soát |
| AC21 | O18 đã chấp nhận, sau đó giỏ nguồn hết hạn | Kết quả O18 và quyền lịch sử không bị xóa chỉ do giỏ hết hạn |
| AC22 | Nhánh hết giữ rồi thực nhận 930.000đ muộn, B không còn | Không mua C/D thay thế; ghi một khoản thực nhận và nghĩa vụ hoàn 930.000đ theo nhánh không tiếp tục |
| AC23 | Ca chính đã thu/giao đủ, nhận trả hợp lệ B, miễn thu hồi G | Duyệt hoàn 360.000đ; sau thành công ròng 570.000đ, không tính lại bằng C/D |
| AC24 | Hồ sơ AC23 gửi lại khi hoàn còn chờ, rồi nhận thông báo thành công lặp | Không thêm nghĩa vụ hoàn; tổng thành công 360.000đ một lần; tiền và lượng B không đảo lặp |

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả nghiệp vụ | Cách sửa trong đặc tả |
|---|---|---|
| Dùng toàn giỏ để xét ngưỡng | Hưởng mã/quà của hàng chưa mua | Xác định tập xét theo đơn vị được chọn và đúng phạm vi chương trình |
| Chọn theo lượng nhưng tính giá theo lượng lưu | Hưởng bậc số lượng không thực mua | Nêu lượng dùng cho bậc, tính lại khi q_chon đổi |
| Bỏ chọn được xử lý như xóa | Khách mất nội dung dự định mua sau | Tách trạng thái chọn khỏi vòng đời dòng |
| Dòng chưa chọn lỗi làm chặn tất cả | Không đặt được phần hàng hoàn toàn hợp lệ | Chỉ chặn khi lỗi tác động thật đến phần chọn/phụ thuộc |
| Tự bỏ dòng lỗi rồi đặt phần còn lại | Tạo đơn khác ý định, có thể mất ngưỡng | Đưa bản thay thế với khác biệt tiền/quyền, đợi đồng ý |
| Dựa vào số thứ tự dòng | Chọn nhầm khi sắp xếp/gộp dòng | Dùng định danh cam kết mua và ánh xạ dòng nguồn |
| Cho đặt quà hoặc thành phần bắt buộc riêng | Hàng không có căn cứ quyền hoặc bộ thiếu | Mô tả nhóm chọn bắt buộc và quan hệ quyền quà |
| Chỉ so tổng trước/sau | Đổi nhà bán hoặc phân bổ mà không báo | So tập dòng, lượng, tiền theo dòng và quyền |
| Tích chọn đồng nghĩa giữ tồn | Hai khách cùng được hứa món cuối | Tách dự kiến khỏi mốc giữ/chấp nhận có kết quả |
| Thành công rồi xóa toàn giỏ | Mất C/D hoặc lượng chưa mua | Chuyển đúng lượng nguồn đã chấp nhận, bảo vệ phần thêm mới |
| Gửi lại dựa trên giỏ hiện tại | Mua lặp hoặc mua phần chưa chọn | Cố định ý định đặt và trả kết quả cũ trước khi tạo ý định mới |
| Mã một lần còn ở giỏ nên cho dùng tiếp | Hai đơn cùng hưởng một quyền | Tách hiển thị mã khỏi trạng thái giữ/dùng của quyền |
| Tiền muộn tự mua phần giỏ còn lại | Dùng tiền cho hàng khách chưa đồng ý | Đối soát đúng đơn/ý định và xử lý thiếu hàng, không thay phạm vi |
| Hoàn theo giá hiện tại hoặc giỏ còn lại | Hoàn quá/thấp, trừ quà vô căn cứ | Dùng bản phân bổ lịch sử và hồ sơ quyền của đơn gốc |

## Bài thực hành

Các bài độc lập với nhau và với ca chính. Người học nên lập phần chọn, nền ngưỡng, bảng tiền từng dòng và kết quả giỏ còn lại trước khi mở đáp án.

### Bài 1. Tổng giỏ không phải nền ưu đãi

Giỏ có P:2 chiếc × 200.000đ; Q:1 chiếc × 300.000đ; R:1 chiếc × 250.000đ. Tất cả giá đã gồm tiền hàng cần xét, không có khoản thuế khác.

Chính sách: mã giảm 70.000đ khi P/Q được chọn có tổng trước mã từ 700.000đ, chỉ P/Q nhận giảm; phân bổ theo tỷ trọng. R bị loại trừ. Phí lần đặt cố định 20.000đ. Không có quà hoặc điểm.

1. Khách chọn P:2/Q:1 và bỏ R: tính giảm từng dòng, tiền phải trả và phần giỏ còn lại sau chấp nhận.
2. Trong một nhánh độc lập có chọn theo lượng, khách chọn P:1/Q:1/R:1. Tổng hàng vượt 700.000đ có đủ mã không? Tính tiền phải trả và lượng còn lại.
3. Ở nhánh 1 đã giao đủ, khách được trả một P theo chính sách bảo lưu giá, phí không hoàn. Tính số được hoàn và tiền ròng sau hoàn; R có ảnh hưởng không?

<details>
<summary>Đối chiếu bài 1</summary>

1. P/Q được chọn có nền 400.000 + 300.000 = 700.000đ, đủ điều kiện. P nhận 40.000đ giảm, còn 360.000đ cho hai chiếc, mỗi chiếc 180.000đ; Q nhận 30.000đ giảm, còn 270.000đ. Tiền hàng 630.000đ, cộng phí 20.000đ thành 650.000đ. Sau chấp nhận, giỏ chỉ còn R:1; không có đơn mua R phát sinh từ lần đặt này.
2. Nền P/Q chỉ 200.000 + 300.000 = 500.000đ; R không tham gia. Tổng hàng được chọn 750.000đ không cứu ngưỡng. Mã giảm 0đ, cộng phí thành 770.000đ. Giỏ còn P:1 sau khi đúng phần chọn được chấp nhận; không còn Q/R vì nhánh này đã chọn chúng.
3. Một P đã trả 180.000đ, được hoàn 180.000đ. Ròng 650.000 − 180.000 = 470.000đ, khớp P còn 180.000 + Q 270.000 + phí 20.000. R chưa mua không làm tăng/giảm hạn mức hoàn. Yêu cầu hoàn gửi lại không thêm 180.000đ lần nữa.

</details>

### Bài 2. Bộ bắt buộc và quà cuối

Giỏ lưu hai bộ K, mỗi bộ gồm M:1 và N:2; K chỉ bán cả bộ, giá 500.000đ/bộ. Giỏ còn một hàng lẻ X giá 200.000đ nhưng chưa chọn. Khách chọn một K. Lần đặt từ một K trở lên được nhận một G giá 0đ, không nhân quà theo số thành phần. Phí giao 25.000đ, không mã/điểm; mô hình mẫu chỉ chấp nhận nếu giữ đủ bộ và G.

Khả dụng trước chấp nhận: M:2, N:4, G:1, X:5. Khách khác cũng đang đặt một K và muốn G cuối.

1. Xác định phạm vi hàng mua, thành phần thực giữ, quà, tổng tiền và giỏ còn lại nếu yêu cầu của khách được chấp nhận trước.
2. Nếu nhân viên đề nghị chỉ giữ M và một N vì “khách đã chọn một phần giỏ”, phương án đó có đúng không? Nếu N không đủ, cần phản hồi ra sao?
3. Nếu khách khác giữ G trước, có được thu 525.000đ rồi bỏ G hoặc đổi quà khác không? Nêu kết quả của yêu cầu cũ và điều kiện cho một phương án mới.
4. Khi thành công mất phản hồi và khách bấm lại cùng ý định, hệ thống có nên đặt K còn lại trong giỏ không?

<details>
<summary>Đối chiếu bài 2</summary>

1. Phạm vi thương mại là K:1, không phải ba hàng mua riêng. Nhu cầu vật lý M:1/N:2/G:1; tiền K 500.000đ + phí 25.000đ = 525.000đ. Khả dụng còn M:1/N:2/G:0, X vẫn 5. Giỏ còn K:1 và X:1, chưa tự tạo lần mua tiếp. Định mức của K chưa mua không bị giữ ở yêu cầu này.
2. Không đúng: “một phần giỏ” nghĩa chọn một đơn vị bộ, không cấp quyền phá định mức bộ. Chỉ M:1/N:1 là một cấu hình thiếu. Nếu không giữ đủ N:2 thì không chấp nhận gói cũ, không để giữ M/G hoặc tiêu quyền trái kết quả; nêu lý do và chỉ đề xuất chào bán/cấu hình thay thế nếu thực sự tồn tại.
3. Chính sách đã nêu yêu cầu đủ G nên gói cũ không được chấp nhận. Không tự bỏ quà hoặc tự thay khi khách chưa đồng ý. Có thể trình bày phương án không quà/đổi quà nếu chính sách cho phép, nêu đầy đủ quyền và tiền mới, rồi khách xác nhận bản mới trước chấp nhận.
4. Không. Cùng ý định và cùng nội dung phải trả lại đơn đã chấp nhận, không tăng giữ hay mua K còn ở giỏ. Mua K tiếp cần một ý định riêng, xét lại cả tồn G và quyền hưởng tại lần mới.

</details>

### Bài 3. Hai phiên bản và một khoản thu muộn

Giỏ H có A:2 × 150.000đ và B:1 × 400.000đ. Cho chọn theo lượng. Mã giảm cố định 70.000đ khi hàng A/B được chọn trước mã từ 700.000đ, phân bổ theo tỷ trọng. Phí 30.000đ. Không quà/điểm. Mọi phép chia trong nhánh đủ mã đều ra số nguyên đồng.

- S7 chọn A:2/B:1, được hiển thị nhưng chưa được đồng ý.
- Khách sửa thành S8 chọn A:1/B:1, nhìn thấy bản tiền mới và đồng ý S8.
- I8 được chấp nhận theo S8, giữ A:1/B:1, chờ thu đến trước 10:20; thời hạn là khoảng không bao gồm mốc 10:20.
- Hết hạn mà chưa có khoản thu thành công, giữ được giải phóng hợp lệ. B được một giao dịch khác giữ trước 10:22.
- 10:22 có bằng chứng thực nhận tiền đúng số S8; khách chưa đồng ý mua phần khác. Chính sách không tiếp tục đơn khi thiếu hàng.

1. Tính tiền S7 và S8, phân bổ mã ở S7, giải thích vì sao không thể giữ mã cũ cho S8.
2. Sau chấp nhận I8, giỏ còn gì? Nếu phản hồi S7 về sau, phải xử lý thế nào? Nếu I8 đang xử lý mà khách gửi lại, có tạo ý định mới không?
3. Xác định khoản tiền thực nhận ở 10:22 và nghĩa vụ xử lý. Có thể dùng tiền mua A còn trong giỏ hay lấy B của giao dịch khác không?
4. Trong nhánh thay thế độc lập, I8 thu/giao đủ trong hạn và khách được nhận trả một A theo chính sách bảo lưu, phí không hoàn: hoàn bao nhiêu và ròng còn bao nhiêu?

<details>
<summary>Đối chiếu bài 3</summary>

1. S7 có nền 700.000đ, đủ mã 70.000đ. A:2 nhận 30.000đ giảm, mỗi A còn 135.000đ; B nhận 40.000đ giảm, còn 360.000đ. Hàng sau mã 630.000đ, tổng S7 660.000đ. S8 chỉ có nền 150.000 + 400.000 = 550.000đ, không đủ mã; hàng 550.000đ, tổng 580.000đ. Không được lấy nửa phân bổ A của S7 cộng B của S7 để tính S8 vì quyền mã của toàn phần chọn đã mất.
2. Giỏ còn A:1 sau chấp nhận đúng lượng S8. Phản hồi S7 cũ không được ghi đè S8, làm hồi mã hoặc đổi đơn. Cùng I8 phải trả đơn/trạng thái xử lý tương ứng; không tạo một đơn mua A còn lại chỉ vì dòng B đã chuyển khỏi giỏ.
3. Thực nhận là 580.000đ, không phải 660.000đ của S7. Theo nhánh không tiếp tục, ghi nhận khoản thu và nghĩa vụ hoàn 580.000đ, theo dõi kết quả hoàn. Không mua A còn lại hoặc lấy B đã cam kết cho giao dịch khác. Hai thông báo của cùng khoản thu không làm nghĩa vụ thành 1.160.000đ; nếu có hai giao dịch tiền thực khác nhau thì phải đối soát từng giao dịch.
4. Đây không tiếp nối nhánh đã hết giữ/thu muộn. Trong nhánh thành công S8, một A thực trả 150.000đ, nên hoàn 150.000đ một lần. Ròng 580.000 − 150.000 = 430.000đ = B 400.000đ + phí 30.000đ. Lượng A chưa mua còn ở giỏ không tham gia phép hoàn.

</details>

### Bài 4. Thiết kế phần chọn có phần dư và lượng mới thêm

Ca độc lập Z-90 cho chọn theo lượng. Giỏ v9 có P:3 × 100.000đ, Q:1 × 100.001đ và R:2 × 70.000đ. Khách chọn P:2/Q:1, không chọn R. Mã D10001 giảm cố định 10.001đ nếu P/Q được chọn có tổng trước mã từ 300.000đ; chỉ P/Q được xét và nhận giảm. Phân bổ đến từng đơn vị bằng phần nguyên trước, cấp đồng dư theo phần lẻ giảm dần; nếu hòa thì P-1 trước P-2 trước Q-1. Phí 20.000đ, không quà/điểm hoặc thuế ngoài giá.

Khách đồng ý S9; I9 chấp nhận toàn bộ phần chọn, thu và giao đủ. Sau chấp nhận, khách thêm một P mới. Chính sách cho trả từng đơn vị, bảo lưu giá các món giữ, phí không hoàn. Hồ sơ RP1 được nhận trả đúng P-1, khoản hoàn FP1 đang chờ rồi nhận hai thông báo thành công. Biên độc lập trước I9: Q cuối bị giao dịch khác giữ, không được chấp nhận thiếu phần chọn; phí cho đề xuất P:2 riêng vẫn 20.000đ.

1. Tính nền mã, phần giảm và tiền thực trả P-1/P-2/Q-1, tổng cần đồng ý; nêu vì sao P chưa chọn và R không giúp tạo quyền.
2. Lập đầu ra giỏ/đơn và liên kết lượng v9 sau chấp nhận, sau khi thêm P mới và sau thông báo chuyển lượng nguồn tới lại.
3. Nêu kết quả khi gửi lại I9 cùng nội dung hoặc dùng I9 đổi sang P/R còn trong giỏ; khách muốn mua phần còn lại cần gì?
4. Tính quyền hoàn của RP1, hạn mức còn cấp cho đúng P-1 khi FP1 chờ, và tiền ròng sau thông báo thành công lặp.
5. Giải quyết biên thiếu Q, tính báo giá P:2 riêng và viết ba Given–When–Then cho chuyển lượng, hoàn đang chờ và không tự thu phương án thay thế.

<details>
<summary>Đối chiếu bài 4</summary>

1. Nền P/Q = 200.000 + 100.001 = 300.001đ, đủ mã. Phần nguyên mỗi đơn vị là 3.333đ, còn 2đ cần cấp. Các số dư của phép chia cho 300.001 lần lượt là 196.667, 196.667, 206.668, nên Q-1 nhận đồng dư đầu, P-1 nhận đồng tiếp theo theo thứ tự ổn định. Giảm P-1/P-2/Q-1 là **3.334/3.333/3.334đ**; thực trả **96.666/96.667/96.667đ**. Tổng giảm 10.001đ, tiền hàng 290.000đ, cộng phí thành **310.000đ**. P thứ ba chưa chọn không thuộc lần mua, R vừa chưa chọn vừa bị loại trừ, nên không góp nền hay nhận giảm.
2. Đơn nhận P-1/P-2/Q-1 theo S9; giỏ còn P:1/R:2, trị giá niêm yết hiện tại 240.000đ, chưa phải số đã trả. Lượng nguồn v9 đối chiếu P:3 = chuyển 2 + còn 1; Q:1 = chuyển 1 + còn 0; R:2 = chuyển 0 + còn 2. Sau lượt thêm mới, giỏ có P:2/R:2. Nhận lại thông báo dọn v9 không xóa P mới hoặc trừ thêm hai P, vì lượng của I9 đã chuyển rồi.
3. Cùng I9/cùng nội dung trả một đơn/trạng thái cũ, không đặt phần còn lại. Cùng I9/khác nội dung trả xung đột. Mua P/R cần ý định mới, bản chọn mới và tính lại quyền/tồn/giá; không mang phân bổ của S9 sang lượng chưa từng mua.
4. P-1 thực trả 96.666đ nên RP1 có quyền hoàn **96.666đ**, không lấy bình quân 96.666,5đ rồi làm tròn lại. Khi FP1 đang chờ hoặc chưa biết kết quả, hạn mức chưa bị chiếm cho cùng P-1 là **0đ**. Hai thông báo thành công chỉ ghi một khoản; ròng **310.000 − 96.666 = 213.334đ** = P-2 96.667 + Q-1 96.667 + phí 20.000. Việc P:2 vẫn nằm ở giỏ không làm thay số hoàn.
5. Thiếu Q thì S9 không được chấp nhận; không thu 310.000đ và không tự đặt P:2. Đề xuất mới P:2 có nền 200.000đ, không đủ D10001, tổng **220.000đ**, cần khách đồng ý. Ba GWT có thể là: (a) Given I9 đã chuyển P:2/Q:1 và có một P mới, When thông báo chuyển lặp, Then P:2/R:2 vẫn ở giỏ; (b) Given FP1 chờ, When hồ sơ khác xin hoàn cùng P-1, Then không cấp thêm 96.666đ và trả trạng thái nghĩa vụ đã có; (c) Given Q đã thiếu trước chấp nhận, When có đề xuất P:2 tổng 220.000đ nhưng chưa được đồng ý, Then chưa nhận đơn hay thu tiền của đề xuất đó. Mỗi ca gắn bản và lượng cụ thể nên có thể quan sát được, không chỉ nói chung “không lặp”.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao bỏ chọn, xóa dòng và trả hàng phải là ba hành vi khác nhau dù đều có thể làm tổng đang nhìn thấy giảm?
2. Dòng chưa chọn bị ngừng bán có luôn phải chặn đặt phần còn lại không? Khi nào nó vẫn là ràng buộc?
3. Vì sao tổng của hai phần chọn bằng nhau chưa đủ để dùng lại sự đồng ý của khách?
4. Khi phần chọn đã chuyển khỏi giỏ, gửi lại ý định cũ phải kiểm tra điều gì trước khi kết luận thiếu dòng?
5. Lượng có trong giỏ, lượng chọn và lượng giữ kho có thể khác nhau thế nào mà không phải dữ liệu sai?
6. Vì sao tiền hoàn của B trong O18 là 360.000đ, còn khoản thu muộn trong nhánh không tiếp tục lại phải xử lý 930.000đ?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Bỏ chọn giữ lại ý định mua sau, xóa bỏ nội dung giỏ, còn trả tác động lên nghĩa vụ đã phát sinh từ đơn. Chỉ trả một phần đã thu/giao và đủ điều kiện mới tạo quyền hoàn; thay dấu tích chưa tạo khoản tiền để hoàn.
2. Không. Nếu dòng lỗi độc lập và chưa chọn thì chỉ cảnh báo; nếu nó là thành phần bắt buộc của bộ hoặc điều kiện mua kèm đang chọn thì phần định đặt vẫn thiếu điều kiện. Kiểm tra quan hệ nghiệp vụ thay vì chặn chỉ vì giỏ có nhãn lỗi.
3. Nhà bán, cấu hình, thời gian giao, lượng và phân bổ tiền theo đơn vị có thể đổi dù tổng giữ nguyên. Những khác biệt đó thay nghĩa vụ giao và quyền hoàn, nên phải kiểm tra cả bản cam kết, không chỉ con số cuối.
4. Tra cứu ý định cùng nội dung và kết quả đã được tiếp nhận. Dòng vắng có thể do chính lần chuyển thành công đó; tạo đơn mới từ giỏ còn lại sẽ mua hàng khách chưa chọn. Nội dung khác dưới cùng định danh phải trả xung đột.
5. Giỏ có thể lưu ba chiếc, chọn mua một chiếc nhưng chưa giữ chiếc nào; sau chấp nhận chỉ một chiếc được giữ và hai chiếc ở giỏ. Đó là ba mức khác nhau của ý định và cam kết, cần nhãn/mốc rõ để khách không hiểu dấu tích là bảo đảm tồn.
6. Ca O18 thành công chỉ trả B đã phân bổ 360.000đ, còn A và phí vẫn có nghĩa vụ nên ròng 570.000đ. Nhánh thu muộn đã giải phóng hàng và không tiếp tục gói, vì thế khoản thực nhận 930.000đ phải được xử lý hoàn toàn bộ theo chính sách. Hai lịch sử độc lập không được cộng thành hoàn 1.290.000đ cho ca thành công.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ chọn nguyên dòng hay theo lượng, đơn vị bán và giới hạn lượng chọn; không tự tách bộ bắt buộc.
- [ ] Bản chọn nhận diện đúng dòng/nhà bán/cấu hình/đơn vị, không dùng vị trí hiển thị làm khóa.
- [ ] Nền xét, tập nhận giảm, quà và phí chỉ dùng phần chọn theo đúng chính sách; hàng chưa chọn không góp ngưỡng.
- [ ] Tiền từng đơn vị cộng đúng tổng sau phân bổ/làm tròn và lưu đủ lịch sử để tính hoàn.
- [ ] Dòng chưa chọn lỗi chỉ chặn khi có quan hệ bắt buộc với phần đặt; phần chọn rỗng không sinh đơn quà rời.
- [ ] Thiếu hàng hoặc quà bắt buộc không tự thu hẹp gói; đề xuất mới có khác biệt và chấp thuận đúng bản.
- [ ] Món cuối và quyền hữu hạn chỉ cam kết đúng lượng của phần chọn; thất bại không để giữ nguồn lực trái kết quả.
- [ ] Chuyển lượng nguồn đối chiếu được với dòng đơn và phần còn lại, bảo vệ lượt thêm mới sau bản nguồn.
- [ ] Cùng ý định/cùng nội dung trả kết quả cũ; khác nội dung trả xung đột, không mua phần giỏ hiện tại.
- [ ] Phản hồi cũ, hết hạn giỏ hoặc đồng hồ chờ thu cũ không viết lại đơn đã được chấp nhận/thu hợp lệ.
- [ ] Hoàn đúng đơn vị lịch sử; khoản chờ chiếm hạn mức, thông báo lặp không nhân nhận trả, tiền hoàn hay quyền quà.
- [ ] Nhánh thu muộn nêu rõ tiền thực nhận, khả năng tiếp tục và nghĩa vụ hoàn; không dùng tiền mua phần chưa chọn.

## Ghi nhớ

Lựa chọn một phần giỏ chỉ hoàn chỉnh khi hệ thống bảo toàn ranh giới giữa ý định hiện tại, cam kết đơn đã có và nội dung để mua sau. Bảng tiền đúng trên phần chọn, định danh yêu cầu ổn định và liên kết lượng nguồn rõ ràng giúp tránh cả mua nhầm hàng lẫn cấp trùng ưu đãi hoặc hoàn tiền sai sau này.

## Tài liệu tham khảo

1. [Shopify Developers — Cart API reference](https://shopify.dev/docs/api/ajax/reference/cart). Tra cứu định danh dòng, lượng và thuộc tính khi thay đổi giỏ; dùng để phân biệt một dòng giao dịch với mã biến thể và tránh suy rằng cùng SKU luôn là cùng lựa chọn.
2. [commercetools — Carts](https://docs.commercetools.com/api/projects/carts). Tra cứu phiên bản giỏ, các dòng, giá và thao tác tính lại; đối chiếu dữ kiện cần gắn với bản khách chấp thuận thay vì sao chép tổng của toàn giỏ.
3. [Adobe Commerce — updateCartItems mutation](https://developer.adobe.com/commerce/webapi/graphql/schema/cart/mutations/update-items). Tra cứu ý nghĩa cập nhật lượng theo dòng và lượng 0 làm xóa dòng; hữu ích khi kiểm tra thiết kế không dùng xóa để giả lập bỏ chọn mà vẫn yêu cầu giữ nội dung mua sau.

Các tài liệu trên là ví dụ mô hình nền tảng để tra cứu; chúng không quy định chung rằng mọi hệ thống đều hỗ trợ chọn một phần giỏ, cùng chính sách giữ tồn hay cùng cách tạo đơn. Bộ quy tắc PC-G18 và các tình huống trong bài là đặc tả nghiệp vụ có giả định riêng, không phải mô tả mặc định của ba sản phẩm.
