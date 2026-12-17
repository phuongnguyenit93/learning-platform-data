# Quản lý giữ, trừ và giải phóng điểm khi khách đặt mua

> **Trọng tâm bài học:** Đặc tả đúng lượng điểm được giữ, chuyển trừ hoặc giải phóng theo ý định mua, nguồn lô và phân bổ từng đơn vị hàng. **Nguyên tắc cốt lõi:** Một quyền chỉ được chiếm hoặc tiêu dùng một lần; giải phóng trước trừ không đồng nghĩa hoàn sau trừ, và tiền hoàn không thay thế điểm hoàn.

## Mục tiêu học tập

- Phân biệt L/H/A, điểm đã trừ, điểm chờ hoàn và phần hết hạn để lập đúng sổ khả dụng.
- Thiết kế mốc giữ, thay giữ, chuyển trừ và đóng giữ có căn cứ, kể cả khi kết quả chấp nhận chưa biết.
- Tính tiền phải thu, điểm đổi và nguồn lô đến từng đơn vị để hoàn đúng phần hàng trả.
- Xử lý cạnh tranh điểm và tồn cuối, yêu cầu gửi lại, biên hết hạn và khoản thu đến muộn mà không nhân quyền.
- Viết bộ quyết định và tiêu chí Given–When–Then tách rõ trạng thái điểm, hàng, tiền và đơn.

## 1. Điểm hiển thị trong tài khoản chưa chắc đều có thể dùng

Khách có 12.000 điểm, mở hai cửa sổ rồi dùng 8.000 điểm ở mỗi cửa sổ. Nếu cả hai màn hình chỉ kiểm tra “8.000 nhỏ hơn 12.000”, cửa hàng có thể chấp nhận tổng cộng 16.000 điểm. Vấn đề không nằm ở phép trừ mà ở việc chưa xác định giao dịch nào đã chiếm quyền sử dụng điểm và chiếm từ lúc nào.

Ngược lại, nếu trừ điểm vĩnh viễn ngay khi khách kéo thanh chọn, khách bỏ checkout có thể mất điểm dù chưa có đơn được chấp nhận. Nếu tự trả điểm sau một khoảng chờ trong lúc kết quả đặt hàng chưa rõ, cùng số điểm lại có thể được dùng ở đơn thứ hai trong khi đơn thứ nhất đã hình thành.

Phân tích nghiệp vụ cần tách ba quyết định:

- **Giữ điểm:** tạm dành một lượng điểm cho một ý định mua, làm giảm phần có thể dùng ở nơi khác nhưng chưa ghi nhận đã dùng cuối cùng.
- **Trừ điểm:** chuyển lượng đang giữ thành lượng đã sử dụng cho một cam kết mua xác định.
- **Giải phóng điểm:** chấm dứt chỗ giữ chưa được tiêu dùng; lượng trả về có còn dùng được hay không còn phụ thuộc hạn của lô điểm và chính sách đã công bố.

Ba quyết định này không thay thế quyết định giữ hàng, xác nhận thanh toán hoặc chấp nhận đơn. Một checkout đúng phải giải thích được cả bốn thứ: khách nhận hàng nào, giảm bao nhiêu nhờ điểm, chuyển thêm bao nhiêu tiền và trạng thái quyền điểm ra sao.

Trong bài, điểm đổi được dùng như **quyền giảm tiền hàng**, không phải tiền nạp hay số dư mua hàng. Quy ước này là chính sách học tập, không phải đặc tính bắt buộc của mọi chương trình. Nếu doanh nghiệp dùng điểm như một nguồn thanh toán, sổ tiền và cách hoàn phải được đặc tả theo mô hình đó, không sao chép nguyên ví dụ của bài.

## 2. Lập sổ điểm đủ để phân biệt số dư, khả dụng và lượng đang giữ

### 2.1. Các số cần được đặt tên rõ

Một ảnh chụp tài khoản tại một thời điểm nên phân biệt ít nhất:

| Đại lượng | Ý nghĩa | Có thể dùng cho checkout mới? |
|---|---|---|
| Điểm chờ cộng | Quyền tích điểm chưa đủ điều kiện trở thành số dư | Không |
| Điểm đã ghi nhận còn hợp lệ | Điểm thuộc tài khoản, gồm phần tự do và phần được giữ hợp lệ | Chỉ phần chưa bị giữ |
| Điểm đang giữ | Điểm dành cho một ý định mua còn hiệu lực | Không được dùng lại ở ý định khác |
| Điểm đã trừ | Điểm đã sử dụng cho đơn; là lịch sử chi tiêu, không còn thuộc số dư | Không |
| Điểm hết hạn | Điểm không còn quyền sử dụng, kể cả khi vẫn xuất hiện trong lịch sử | Không |
| Điểm đang chờ hoàn | Lượng dự kiến được trả sau hủy/trả hoặc điều chỉnh, chưa ghi có | Không |
| Nghĩa vụ điểm cần thu hồi | Phần quyền tích trước đây phải thu hồi nhưng tài khoản không đủ để thu hồi ngay | Theo chính sách hạn chế sử dụng riêng |

Không được cộng “đã trừ” vào “đang giữ” rồi cùng trừ khỏi số dư hiện tại nếu số dư ấy vốn đã loại phần đã trừ. Cùng một tên “tổng điểm” có thể mang hai ý nghĩa trên hai màn hình; tài liệu phải ghi rõ nó là tổng lịch sử hay số dư hiện có.

### 2.2. Công thức chỉ có nghĩa khi phạm vi khớp nhau

Trong mô hình không có nợ điểm, đặt:

```text
L = số điểm đã ghi nhận còn quyền sử dụng hoặc đang được bảo lưu trong chỗ giữ
H = phần của L đang giữ hợp lệ cho các ý định chưa trừ
A = phần điểm hợp lệ chưa giữ, có thể dùng cho giao dịch mới

A = L - H
0 <= H <= L
```

Đẳng thức áp dụng sau khi đã xử lý mốc hết hạn đến hạn theo chính sách. Điểm đã hết hạn và không được chỗ giữ bảo lưu phải được loại khỏi L. Điểm chờ cộng không nằm trong L.

Khi giữ 8.000 từ tài khoản có L = 12.000, kết quả là L = 12.000, H = 8.000, A = 4.000. Khi trừ đủ 8.000 đã giữ, L còn 4.000 và H về 0; A vẫn là 4.000. Bước trừ **không làm A giảm thêm 8.000** vì quyền sử dụng ấy đã bị dành riêng từ lúc giữ.

Nếu tài khoản có nợ điểm hoặc bị hạn chế, không áp công thức đơn giản rồi cho phép sử dụng. Phải có kết quả xét quyền bổ sung: lượng tối đa có thể đổi, lý do chặn và cách thanh toán không dùng điểm. Không âm hóa số lượng giữ hoặc tự lấy điểm thuộc chỗ giữ khác để bù một khoản thu hồi mới.

### 2.3. Điểm có lô thì chỗ giữ cũng phải có nguồn

Một lô có thể khác lô khác ở hạn sử dụng, chương trình cấp, loại hàng được đổi hoặc điều kiện phục hồi khi trả hàng. Vì vậy, “giữ 8.000 điểm” cần đi kèm phân bổ cụ thể, chẳng hạn:

| Nguồn | Điểm còn lại trước giữ | Điểm giữ | Điểm tự do sau giữ |
|---|---:|---:|---:|
| Lô C1 hết hạn sớm | 5.000 | 5.000 | 0 |
| Lô C2 hết hạn sau | 7.000 | 3.000 | 4.000 |
| Tổng | 12.000 | 8.000 | 4.000 |

Ưu tiên lô hết hạn sớm là một lựa chọn chính sách phổ biến, không phải lý do bỏ qua phạm vi áp dụng. Lô chỉ đổi được phụ kiện không được dùng cho dòng thiết bị chỉ vì nó sắp hết hạn. Thứ tự lựa chọn phải ổn định khi hai lô cùng hạn, để yêu cầu gửi lại không tạo một bản phân bổ khác.

## 3. Chốt hợp đồng đổi điểm trước khi mô tả thao tác

Câu “1 điểm bằng 10 đồng” chưa đủ để triển khai giữ và trừ. BA cần thống nhất các câu hỏi sau bằng chính sách có thể áp vào dữ liệu giỏ thực tế.

| Nhóm quyết định | Cần xác định | Ví dụ chính sách trong bài |
|---|---|---|
| Chủ thể | Tài khoản điểm nào chịu giữ; có liên kết nhiều tài khoản không? | Một ví điểm đã xác thực; hai thiết bị cùng dùng một ví |
| Tỷ lệ đổi | Phiên bản, thời gian và phạm vi của tỷ lệ | 1 điểm giảm 10đ tiền hàng |
| Đơn vị đổi | Bước tối thiểu, bội số, làm tròn | Đổi theo bội số 100 điểm |
| Nền nhận giảm | Trước hay sau mã; dòng nào loại trừ? | Sau mã giảm; không giảm phí giao hay dòng quà 0đ |
| Trần | Trần theo giỏ, chương trình, khách hoặc kỳ | Không quá 20% tiền hàng hợp lệ sau mã |
| Mốc giữ | Khi chọn điểm, xác nhận checkout hay tạo đơn? | Khi yêu cầu checkout được kiểm tra và cấp chỗ giữ thành công |
| Mốc trừ | Chấp nhận đơn trả trước, chấp nhận COD hay giao thành công? | Chính sách trả trước: trừ khi chấp nhận đơn sau xác nhận đủ tiền và hàng |
| Thời hạn giữ | Hạn tuyệt đối, có gia hạn không, ai được gia hạn? | 10 phút; thao tác gửi lại không gia hạn |
| Điểm hết hạn trong lúc giữ | Có bảo lưu đến hạn giữ không? | Bảo lưu đúng lượng đã giữ đến hạn giữ ban đầu |
| Bỏ checkout | Ai đóng ý định và giải phóng? | Khách hủy hoặc ý định hết hạn, khi chắc chắn chưa bị trừ |
| COD | Khi nào điểm chuyển thành đã dùng; giao thất bại ra sao? | Nhánh riêng phải được phê duyệt, không suy từ nhãn “chưa thu tiền” |
| Hoàn điểm sau đã trừ | Hoàn theo lượng hay giá trị; khôi phục hạn nào? | Theo lượng đã phân bổ cho đơn vị trả; có quy tắc hạn riêng |

Trần 20% là trần **giá trị giảm**. Với tỷ lệ 10đ/điểm, tiền nền 900.000đ thì trần giá trị là 180.000đ, tương ứng 18.000 điểm; khách có 12.000 điểm khả dụng vẫn chỉ được đổi tối đa 12.000. Nếu khách chỉ còn 8.050 điểm mà bước đổi là 100, lượng chọn tối đa là 8.000, không phải 8.100.

Khi làm tròn, phải nêu hướng làm tròn của lượng điểm được phép dùng và của phân bổ tiền xuống từng đơn vị. Không được làm tròn lên khiến vượt điểm khả dụng, vượt trần hoặc làm tiền dòng âm.

## 4. Mô hình hóa vòng đời của một chỗ giữ, không chỉ số dư tài khoản

### 4.1. Mỗi chỗ giữ cần có chủ sở hữu nghiệp vụ

Chỗ giữ gắn với ví điểm, ý định checkout, phiên bản báo giá và các dòng đã chọn. Một giỏ có thể được sửa hoặc có nhiều tập chọn mua; không dùng một mã giỏ chung để hợp thức hóa mọi chỗ giữ phát sinh từ giỏ ấy.

Các dữ kiện tối thiểu của chỗ giữ:

- Mã chỗ giữ và mã ý định tạo ra nó.
- Ví điểm và chủ thể được xét quyền.
- Lượng điểm, giá trị giảm tương ứng, phiên bản chính sách/tỷ lệ đổi.
- Lô điểm nguồn và lượng của từng lô.
- Tập dòng, lượng chọn và phiên bản báo giá được chấp thuận.
- Thời điểm tạo, hạn giữ và căn cứ gia hạn nếu có.
- Trạng thái hiện tại; mã đơn khi đã gắn đơn.
- Mã thao tác trừ hoặc giải phóng cuối cùng, kết quả và lý do.

### 4.2. Các trạng thái phải trả lời được “còn ai được dùng số điểm này?”

| Trạng thái | Ý nghĩa | Còn chiếm H? | Chuyển tiếp hợp lệ |
|---|---|---:|---|
| Đang giữ | Lượng điểm đã được dành riêng, chưa trừ | Có | Trừ, thay giữ được chấp nhận, giải phóng hoặc hết hạn hợp lệ |
| Đang xác minh chuyển trừ | Đã bắt đầu quyết định chấp nhận; chưa biết kết quả cuối | Có | Xác nhận đã trừ hoặc xác nhận chưa trừ rồi đóng giữ |
| Đã trừ | Điểm đã dùng cho một đơn xác định | Không; đã giảm L | Hoàn/điều chỉnh bằng giao dịch mới, không “giải phóng giữ” |
| Đã giải phóng | Chấm dứt giữ trước trừ | Không | Trạng thái cuối của lần giữ này |
| Hết hạn và đã xử lý | Hạn qua, chắc chắn chưa tiêu dùng; lượng được xử lý theo hạn lô | Không | Trạng thái cuối của lần giữ này |

“Đang xác minh” không phải một chỗ giữ được gia hạn vô hạn. Cần có thời hạn xử lý vận hành, người chịu trách nhiệm và thông tin hiển thị cho khách. Tuy nhiên, hết thời hạn xử lý không cho phép hệ thống giả định giao dịch đã thất bại rồi cấp lại điểm khi chưa đối chiếu kết quả.

```mermaid
flowchart TD
    A["Khách chọn dùng điểm cho bản giỏ đã chọn"] --> B{"Đủ quyền, điểm và điều kiện giỏ?"}
    B -- "Không" --> C["Nêu lý do; chưa tạo chỗ giữ"]
    B -- "Có" --> D["Tạo một chỗ giữ theo ý định và nguồn lô"]
    D --> E{"Sự kiện tiếp theo"}
    E -- "Sửa giỏ hoặc đổi điểm" --> F["Tính lại và đề nghị bản thay thế"]
    F --> G{"Khách đồng ý và thay giữ thành công?"}
    G -- "Có" --> D
    G -- "Không" --> H["Giữ hoặc đóng bản cũ đúng chính sách; chưa tự chốt bản mới"]
    E -- "Đủ điều kiện chấp nhận đơn" --> I["Xác minh và chuyển lượng giữ thành đã trừ"]
    I --> J{"Kết quả đã rõ?"}
    J -- "Chưa" --> K["Giữ trạng thái đang xác minh; không cấp lại điểm"]
    K --> J
    J -- "Đã trừ" --> L["Gắn giao dịch điểm với đơn và phân bổ từng đơn vị"]
    J -- "Chắc chắn chưa trừ" --> M["Đóng giữ khi hủy hoặc hết hạn hợp lệ"]
    E -- "Khách hủy hoặc hết hạn" --> N{"Đã chắc chắn chưa trừ?"}
    N -- "Có" --> M
    N -- "Chưa" --> K
    M --> O["Trả phần còn hạn; xử lý phần hết hạn theo chính sách"]
    L --> P["Hủy hoặc trả sau trừ: tạo nghiệp vụ hoàn điểm riêng"]
```

Trong sơ đồ, quay lại trạng thái giữ sau thay thế có nghĩa là đọc **kết quả thay giữ đã được chấp nhận**, không tạo thêm một chỗ giữ độc lập cho cùng ý định. Việc nhận diện thao tác gửi lại cần diễn ra trước khi suy từ nhãn trạng thái màn hình rằng phải tạo giữ mới.

## 5. Ví dụ hoàn chỉnh: từ giữ điểm đến hoàn một A của O-17

### 5.1. Dữ kiện cố định của ca chính

Ví điểm W-17 có 12.000 điểm đã ghi nhận, không có nợ và không có điểm chờ cộng được tính vào số dư:

- C1: 5.000 điểm, hiệu lực đến **trước 00:00 ngày 01/12/2027**, giờ UTC+7.
- C2: 7.000 điểm, hiệu lực đến trước 00:00 ngày 01/02/2028.
- Chính sách ưu tiên lô hợp lệ hết hạn sớm. Điểm đã giữ được bảo lưu đến hạn giữ ban đầu, không tự kéo dài khi gửi lại.
- Một chỗ giữ 10 phút. Điểm đang giữ không dùng được ở giao dịch khác.
- 1 điểm giảm 10đ; bước đổi 100 điểm; trần giảm do điểm là 20% tiền hàng hợp lệ sau mã.
- Giỏ G-17 có hai A giá 300.000đ/chiếc và một B giá 400.000đ. Cả hai dòng nhận mã M100 giảm 100.000đ theo tỷ lệ giá hàng trước mã. Phí giao 30.000đ không nhận mã và không nhận giảm điểm.
- Khách chọn đổi 8.000 điểm. Phân bổ giảm do điểm theo tiền dòng sau mã. Đơn vị cùng dòng nhận lượng bằng nhau trong ca này, không phát sinh phần dư.
- Hàng đủ để giữ: A hai chiếc và B một chiếc. Khả dụng kho trước giao dịch đúng bằng lượng ấy, nên có thể xảy ra cạnh tranh với khách khác.

Các giả định của ca chính phải được giữ cố định khi đối chiếu. Các nhánh thiếu hàng, tiền muộn và bỏ checkout ở mục sau là ca thay thế, không cộng chúng vào sổ ca chính.

### 5.2. Lập tiền theo dòng trước khi yêu cầu giữ điểm

Tổng hàng trước mã là 1.000.000đ. A chiếm 60%, B chiếm 40%, nên M100 phân bổ 60.000đ cho hai A và 40.000đ cho B. Tiền nền đổi điểm là 900.000đ.

Trần đổi theo giá trị là 180.000đ; 8.000 điểm tương ứng 80.000đ nên trong trần. Tỷ trọng tiền sau mã vẫn là A:B = 540.000:360.000 = 60:40.

| Dòng/đơn vị | Trước mã | Giảm mã | Sau mã | Điểm đổi phân bổ | Giảm do điểm | Tiền hàng phải trả |
|---|---:|---:|---:|---:|---:|---:|
| A-1 | 300.000đ | 30.000đ | 270.000đ | 2.400 | 24.000đ | 246.000đ |
| A-2 | 300.000đ | 30.000đ | 270.000đ | 2.400 | 24.000đ | 246.000đ |
| B-1 | 400.000đ | 40.000đ | 360.000đ | 3.200 | 32.000đ | 328.000đ |
| Tổng hàng | 1.000.000đ | 100.000đ | 900.000đ | 8.000 | 80.000đ | 820.000đ |

Khách phải trả thêm 820.000 + 30.000 = **850.000đ**. Không thu 930.000đ rồi ghi một khoản “đã trả bằng điểm 80.000đ” nữa nếu mô hình đã coi điểm là giảm tiền hàng. Đó là trộn hai mô hình sổ tiền.

### 5.3. Chốt chỗ giữ và nguồn theo đơn vị

Lúc 23:55 ngày 30/11, ý định I-17 được cấp chỗ giữ H-17 đến trước 00:05 ngày 01/12. Bản giữ đã xác nhận lượng 8.000 và tỷ lệ đổi của báo giá Q-17. Trong mô hình bài, nguồn điểm được gán theo thứ tự đơn vị ổn định A-1, A-2, B-1:

| Đơn vị | Nguồn C1 | Nguồn C2 | Tổng điểm đã dành |
|---|---:|---:|---:|
| A-1 | 2.400 | 0 | 2.400 |
| A-2 | 2.400 | 0 | 2.400 |
| B-1 | 200 | 3.000 | 3.200 |
| Tổng | 5.000 | 3.000 | 8.000 |

Thứ tự là dữ kiện đã chốt, không phụ thuộc thứ tự hiển thị sản phẩm sau này. Nó giúp biết nguồn cần hoàn nếu A-1 được trả. Không nhất thiết mọi hệ thống phải gán nguồn xuống đơn vị ngay tại giữ; nhưng trước khi xử lý hoàn, phải có quy tắc truy vết và phân bổ ổn định tương đương.

Tài khoản sau giữ: L = 12.000, H = 8.000, A = 4.000. Hàng A:2/B:1 được giữ riêng theo ý định đã chấp nhận; việc giữ điểm thành công một mình chưa đủ để thông báo đã đặt đơn thành công.

### 5.4. Qua hạn lô nhưng chưa qua hạn giữ

Tại 00:00 ngày 01/12, C1 đã qua hạn thông thường. Theo chính sách ví dụ, đúng 5.000 đang thuộc H-17 còn được bảo lưu đến trước 00:05. Khách không thể chuyển 5.000 ấy sang một ý định mua khác rồi gia hạn qua một chỗ giữ mới.

Lúc 00:02, nền tảng xác nhận đủ tiền 850.000đ, giữ hàng còn hợp lệ, bản Q-17 không thay đổi và quyết định chấp nhận được hoàn tất trong hạn. H-17 được trừ một lần cho O-17. Sau trừ: L = 4.000, H = 0, A = 4.000, lịch sử ghi đã sử dụng 8.000.

Nếu tác vụ trừ bị mất phản hồi, chưa biết kết quả, không được lập tức giải phóng 8.000 ở 00:05. Cần tra theo chính I-17/H-17 và quyết định chấp nhận. Chỉ khi xác nhận chưa tiêu dùng, chưa có cam kết đơn và điều kiện đóng giữ thỏa mới xử lý hết hạn.

### 5.5. Sản phẩm bàn giao: bộ quyết định và sổ đầu-cuối

Bộ quy tắc sau hoàn thiện ca chính trên, không thay đổi dữ kiện. Chọn chính sách trả trước: chỉ chấp nhận O-17 sau khi đủ tiền và đủ hàng trong hạn; mốc chuyển trừ gắn chính quyết định đó. Sau chấp nhận, hạn chờ ban đầu không còn là căn cứ giải phóng điểm đã tiêu dùng hoặc giải phóng hàng của một đơn vẫn phải thực hiện. Các tình huống COD ở mục 9 là mô hình riêng.

| Thành phần đầu ra | Nội dung đã chốt cho O-17 | Điều kiện để dùng trong xử lý |
|---|---|---|
| Bản quyền đổi | W-17, I-17, H-17, Q-17; 8.000 điểm; giảm 80.000đ; nguồn C1:5.000/C2:3.000 | Tập hàng A:2/B:1, cùng phiên bản và chấp thuận; không đổi nội dung dưới mã cũ |
| Cửa sổ cam kết | Tạo giữ 23:55 ngày 30/11/2027, hợp lệ trước 00:05 ngày 01/12/2027, UTC+7 | Không gia hạn do gửi lại; lượng C1 chỉ được bảo lưu bên trong chỗ giữ này |
| Bản tiền theo đơn vị | A-1/A-2/B-1 dùng 2.400/2.400/3.200 điểm; tiền hàng 246.000/246.000/328.000đ | Giữ nguyên phân bổ sau khi chấp nhận; mã M100 không phải nguồn tiền được hoàn |
| Kết quả chấp nhận | O-17 được chấp nhận 00:02 sau xác nhận thu 850.000đ và giữ đủ hàng | Một giao dịch chuyển trừ 8.000; liên kết ý định, chỗ giữ và mã giao dịch thu |
| Hồ sơ trả A-1 | R-A17 nhận đúng A-1 ngày 03/12; bảo lưu tiền các món giữ; không hoàn phí | Không có hồ sơ khác đã cấp hoặc đang chiếm quyền của A-1 |
| Hai nghĩa vụ điều chỉnh | RP-A17: 2.400 điểm từ nguồn C1; RF-A17: 246.000đ tiền | Có trạng thái riêng; phần chờ vẫn chiếm giới hạn hoàn tương ứng |
| Hạn phục hồi | Nếu ghi có RP-A17 lúc 10:00 ngày 03/12 thì lô phục hồi hợp lệ trước 10:00 ngày 10/12, UTC+7 | Dùng đúng chính sách bảy ngày của ca ở mục 7.4; không khôi phục C1 vô hạn |

Sổ dưới đây giả định không có phát sinh ví khác và hàng đã giao đầy đủ trước R-A17. Thời điểm ghi có điểm và kết quả tiền là các sự kiện khác nhau, dù cùng bắt nguồn từ hồ sơ trả.

| Mốc nghiệp vụ | L / H / A của ví | Lượng và trạng thái hàng | Sổ tiền và quyền còn lại |
|---|---|---|---|
| CS00 — trước giữ | 12.000 / 0 / 12.000 | A:2/B:1 khả dụng | Giỏ dự kiến thu 850.000đ; chưa thu và chưa cam kết đơn |
| CS01 — H-17 được cấp 23:55 | 12.000 / 8.000 / 4.000 | Giữ A:2/B:1, khả dụng nguồn ấy về 0 | Chưa thu; 8.000 chỉ đang giữ, không phải đã trừ |
| CS02 — qua 00:00 | 12.000 / 8.000 / 4.000 | Giữ cũ còn hiệu lực | 5.000 C1 được bảo lưu trong H-17, không chuyển sang giữ khác |
| CS03 — chấp nhận lúc 00:02 | 4.000 / 0 / 4.000 | Hàng giữ gắn O-17 tiếp tục bảo đảm thực hiện | Thu thành công 850.000đ, trừ 8.000 một lần; chưa có hoàn |
| CS04 — xuất và giao đủ | 4.000 / 0 / 4.000 | Xuất A:2/B:1, xóa giữ tương ứng khi xuất, không giữ và xuất cùng một lượng hai lần | Nghĩa vụ giao hoàn tất; tiền thực giữ vẫn 850.000đ |
| CS05 — chấp nhận R-A17 | 4.000 / 0 / 4.000; chờ hoàn 2.400 ngoài L | Nhận A-1 vào khu kiểm tra, chưa tăng khả dụng bán | Quyền hoàn 246.000đ; RP-A17 và RF-A17 đang chờ, không cấp quyền lặp |
| CS06 — RP-A17 ghi có 10:00 ngày 03/12 | 6.400 / 0 / 6.400 | Hàng khách giữ A-2/B-1 | Điểm tiêu dùng ròng của O-17 còn 5.600; RF-A17 vẫn có thể chờ |
| CS07 — RF-A17 thành công | 6.400 / 0 / 6.400 | Không đổi lượng vì một thông báo hoàn tiền | Tiền hoàn 246.000đ; ròng 604.000đ = 246.000 + 328.000 + 30.000 |

Sau CS06, nếu cùng kết quả ghi có điểm tới hai lần, lô phục hồi vẫn chỉ có 2.400 và cùng hạn gốc. Không đặt lại hạn bảy ngày từ lần gửi lại. Sau CS07, cùng thông báo tiền hoàn cũng không làm ròng giảm tiếp. Nếu hết hạn lô phục hồi sau đó mà chưa dùng, số dư phải xử lý theo mốc đó; 6.400 không phải lời hứa số dư vĩnh viễn.

### 5.6. Vì sao chọn bốn điểm thiết kế này?

1. **Gắn chỗ giữ với ý định và báo giá thay vì chỉ ví:** cùng ví có thể có nhiều giao dịch thật. Liên kết W/I/H/Q cho phép nhận lại đúng kết quả cũ, đồng thời phân xử giao dịch mới bằng A còn lại.
2. **Giữ nguồn lô đến đơn vị:** A-1 dùng hoàn toàn C1 đã hết hạn. Nếu chỉ lưu tổng 8.000, việc trả A-1 có thể nhầm sang C2 còn hạn dài hoặc phục hồi quá hạn đã công bố. Bản nguồn giải thích được chính xác lô phục hồi bảy ngày.
3. **Chuyển L và H cùng một quyết định tiêu dùng:** tại CS03, L giảm 8.000 và H giảm 8.000 nên A không đổi. Đó là kết quả nghiệp vụ phải quan sát, không phải yêu cầu người học chọn một kỹ thuật khóa dữ liệu cụ thể.
4. **Tách nghĩa vụ và kết quả tiền/điểm:** RF-A17 chưa có kết quả không chặn thông tin RP-A17 đã ghi có, nhưng không mở lại quyền hoàn của cùng A-1. Sổ đang chờ ngăn hai nhân viên cấp hai lần cùng quyền.

### 5.7. Given–When–Then và nhánh không đi theo ca chính

| Mã | Given | When | Then |
|---|---|---|---|
| CS-G1 | CS00, đúng Q-17, đủ nguồn và hàng | I-17 xin đổi 8.000 | Một H-17 giữ C1:5.000/C2:3.000, L/H/A = 12.000/8.000/4.000; chưa báo đã dùng điểm |
| CS-G2 | CS01 đã thành công nhưng khách mất phản hồi | Cùng I-17 và nội dung gửi lại sau 00:00 | Trả H-17 với hạn trước 00:05; không sinh giữ thứ hai và không đưa C1 sang ý định mới |
| CS-G3 | Giữ điểm và hàng hợp lệ, thu đủ 850.000đ lúc 00:02 | Quyết định chấp nhận hoàn tất | Một O-17 và một giao dịch trừ 8.000; L/H/A = 4.000/0/4.000 |
| CS-G4 | CS03 đã xảy ra, sau đó đến 00:05 | Tác vụ hết giữ nhận lại dữ kiện cũ | Không giải phóng giao dịch điểm đã trừ; không hủy cam kết hàng của O-17 chỉ vì hạn chờ thu đã qua |
| CS-G5 | CS04, A-1 đủ điều kiện trả, chưa có quyền hoàn trước đó | R-A17 được chấp nhận rồi gửi lại khi cả hai điều chỉnh đang chờ | Chỉ RP-A17 = 2.400 và RF-A17 = 246.000đ; A vẫn 4.000 đến khi điểm thực ghi có |
| CS-G6 | RP-A17 đã ghi có lúc 10:00 ngày 03/12, RF-A17 chưa rõ | Cùng kết quả RP-A17 được gửi hai lần | A vẫn 6.400, hạn lô phục hồi vẫn trước 10:00 ngày 10/12; không báo tiền đã về |
| CS-G7 | RF-A17 đang chờ sau khi điểm đã hoàn | Nhận hai thông báo thành công cho cùng RF-A17 | Một khoản hoàn 246.000đ; ròng 604.000đ; không tạo thêm điểm hay đưa A-1 ra bán |
| CS-G8 | Nhánh độc lập: chưa chấp nhận/trừ, không còn kết quả chưa rõ; hết giữ hợp lệ và B thuộc người khác | Thực nhận muộn 850.000đ, chính sách không tiếp tục | A = 7.000, H = 0; một nghĩa vụ hoàn 850.000đ; không hoàn 8.000 điểm chưa tiêu |

CS-G8 **thay cho CS03 trở đi**, không nối sau lịch sử đã trừ và giao hàng. Ở đúng 00:05, một quyết định mới không được dùng H-17 đã hết hiệu lực; nếu kết quả đang xác minh, áp trạng thái của mục 4.2 trước, không giả định chưa trừ. Khi hết giữ hợp lệ, phân loại 5.000 C1 hết quyền và 3.000 C2 bỏ giữ như mục 7.2. Đây là lý do nhánh thu muộn giữ A = 7.000, khác ca chính A = 4.000 sau trừ.

## 6. Sửa giỏ và thay lượng điểm mà không tạo hai chỗ giữ

### 6.1. Tăng điểm là xin thêm quyền, không sửa con số trên màn hình

Giả sử đang giữ 8.000 cho I-17 và khách yêu cầu tăng lên 10.000. Phải kiểm tra phần tăng 2.000 còn khả dụng, bước đổi, trần tiền và bản giỏ. Nếu các điều kiện đạt, kết quả thay giữ là H tổng của I-17 bằng 10.000, không phải 18.000.

Nếu phần tăng không đủ, có thể giữ nguyên bản 8.000 và báo chưa áp thay đổi, hoặc đề xuất bản khác theo chính sách. Không âm thầm nâng/giảm đến một lượng mà khách chưa đồng ý rồi tiếp tục thu tiền. Một đề nghị “đổi tối đa 9.000” chỉ trở thành căn cứ đặt mua sau chấp thuận cần thiết.

### 6.2. Giảm lượng giữ và hết hạn lô có thể tác động khác nhau

Ví dụ độc lập trước hạn lô: giảm H-17 từ 8.000 xuống 6.000, quy tắc trả phần nguồn cuối trước, thì giải phóng 2.000 từ C2; còn giữ C1:5.000/C2:1.000 và A tăng từ 4.000 lên 6.000.

Nếu giảm lượng sau 00:00, không được mặc nhiên trả lại mọi điểm vừa bỏ giữ thành khả dụng. Phần C1 bị bỏ giữ đã hết hạn thông thường; trong chính sách bài, nó hết quyền sử dụng, không được dùng để mở một hạn giữ mới. Bản xác nhận phải nói rõ lượng còn giữ, lượng được trả khả dụng và lượng hết hạn.

### 6.3. Xóa một dòng phải tính lại cả nền và phân bổ

Nếu khách bỏ B trước khi chấp nhận đơn, giỏ chỉ còn A:2, chương trình M100 có thể còn hoặc mất điều kiện theo quy tắc của mã. Phải tính lại giá sau mã, trần điểm và số chuyển thêm trên bản giỏ mới. Không lấy riêng 3.200 điểm phân bổ của B giải phóng rồi khẳng định mọi điều kiện của A giữ nguyên.

Một phương án hợp lệ là giữ bản cũ trong thời gian khách xem báo giá mới, nhưng không cho chốt bản mới bằng chỗ giữ gắn bản cũ. Một phương án khác là đóng bản cũ và yêu cầu giữ lại. Doanh nghiệp phải chọn và công bố cách nào, nhất là khi điểm cũ hết hạn trong khoảng chuyển tiếp.

### 6.4. Thay giữ cần có kết quả nghiệp vụ cuối rõ ràng

Về nghiệp vụ, bản cũ và bản mới không được cùng trở thành hai quyền tiêu điểm có hiệu lực cho một ý định. Nếu quá trình thay thế bị gián đoạn, phải biết khách đang được bảo vệ bởi bản nào và khoản nào đang chờ giải quyết. Không yêu cầu khách tự thử lại nhiều lần để “xem có được không”.

Bản trả cho khách nên gồm lượng yêu cầu, lượng được chấp nhận, giá trị giảm, tiền phải trả, hạn giữ, phiên bản và lý do từ chối phần thay đổi. Bản nội bộ cần thêm liên kết giữa các chỗ giữ thay thế để đối soát, không nhất thiết lộ mọi mã kỹ thuật trên giao diện khách.

## 7. Giải phóng trước trừ và hoàn sau trừ là hai nghiệp vụ khác nhau

### 7.1. Khách bỏ checkout trước khi tiêu dùng điểm

Nhánh độc lập của H-17: khách hủy tại 23:58, hệ thống xác nhận chưa trừ và chưa chấp nhận đơn. Giải phóng C1:5.000/C2:3.000, H về 0 và A trở lại 12.000 vì cả hai lô còn hạn ở thời điểm đó. Không tạo giao dịch “hoàn điểm cho đơn” vì chưa có điểm tiêu dùng.

Nếu cùng yêu cầu hủy được gửi lại, không cộng thêm 8.000. Kết quả cần phản ánh H-17 đã giải phóng, không phải thực hiện một khoản ghi có mới.

### 7.2. Hết giữ sau khi một nguồn đã hết hạn

Nhánh thay thế khác: H-17 không được trừ, không có quyết định chấp nhận chưa rõ, đến 00:05 hết hiệu lực. C1 chỉ được bảo lưu trong H-17, nên 5.000 không trở lại khả dụng; C2:3.000 được bỏ giữ, cộng với 4.000 C2 đang tự do.

Kết quả cuối: L = 7.000, H = 0, A = **7.000**; lịch sử giải thích riêng 8.000 bỏ giữ và 5.000 hết quyền sử dụng. Không chỉ ghi “đã giải phóng 8.000” rồi hiển thị 12.000 khả dụng.

Mốc 00:05 dùng khoảng đóng/mở đã định: chấp nhận phải trước 00:05, không bao gồm chính thời điểm đó. Nếu nền tảng dùng độ chính xác thời gian khác, vẫn phải nhất quán ở cùng mốc và có tiêu chí nghiệm thu hai phía của biên.

### 7.3. Sau khi đã trừ, hủy đơn phải tạo điều chỉnh truy vết được

Khi H-17 đã trừ cho O-17, thao tác “giải phóng H-17” không hợp lệ nữa. Nếu O-17 bị hủy toàn bộ theo chính sách cho hoàn điểm, tạo nghiệp vụ hoàn gắn giao dịch tiêu dùng 8.000, kiểm tra phần đã hoàn và phần đang xử lý.

Hoàn điểm có thể được ghi nhận trước hoặc sau tiền hoàn tùy cam kết; tài liệu phải nêu mốc, không gắn hai trạng thái thành một nhãn “đã hoàn hết”. Nếu hoàn điểm thành công còn tiền ngân hàng chờ, khách không nên bị báo mất điểm và cũng không nên nhận thông báo tiền đã về.

### 7.4. Trả một A sau giao trong ca chính

Tiếp tục O-17 đã thu/giao đủ. Khách trả A-1 ngày 03/12; chính sách bảo lưu giá các món giữ, phí giao không hoàn. Dòng A-1 đã trả 246.000đ bằng tiền và dùng 2.400 điểm, nên quyền điều chỉnh là:

- Hoàn tiền hàng: **246.000đ**.
- Hoàn điểm đã đổi: **2.400 điểm**, không phải quy đổi tiền mặt 24.000đ trả thêm.
- Không hoàn phần mã 30.000đ thành tiền hoặc điểm.
- Không tự trả lại toàn bộ lượt mã; đây là quyết định chương trình riêng.
- Hàng A-1 nhận vào khu kiểm tra, chưa mặc nhiên bán lại được.

C1 nguồn của 2.400 điểm đã hết hạn. Chính sách phục hồi mẫu được công bố trước trong ca này là: nếu lô nguồn đã hết hạn tại lúc chấp nhận trả, ghi điểm hoàn vào lô phục hồi có hiệu lực bảy ngày kể từ thời điểm ghi có; nếu lô gốc còn hạn thì khôi phục đúng hạn còn lại. Không coi bảy ngày là quy tắc mặc định của ngành.

Ví dụ ghi có lúc 10:00 ngày 03/12 thì lô phục hồi hết hiệu lực trước 10:00 ngày 10/12, UTC+7. Sau hoàn điểm, L = 6.400, H = 0, A = 6.400, giả định chưa có phát sinh ví khác. Sau hoàn tiền thành công, tiền thực giữ là 850.000 − 246.000 = **604.000đ**, đúng bằng A-2:246.000 + B-1:328.000 + phí:30.000.

Điểm hoàn và tiền hoàn đều cần mã nghiệp vụ ổn định. Hai nhân viên cùng nhận một A-1 không được sinh hai hồ sơ độc lập cùng có quyền hoàn. Nếu điểm hoàn đang chờ mà khách gửi lại, không ghi thêm 2.400; trả trạng thái của cùng nghĩa vụ.

## 8. Đồng thời, yêu cầu lặp và thanh toán muộn

### 8.1. Hai checkout cùng một ví

Với A = 12.000 ban đầu, I-X xin giữ 8.000 và I-Y xin giữ 6.000. Chỉ một yêu cầu có thể nhận đủ nếu chúng cạnh tranh trên cùng nguồn. Sau I-X thành công, I-Y không được giữ đủ 6.000 từ 4.000 còn lại. Hệ thống có thể đề nghị tối đa 4.000, nhưng không được coi đề nghị ấy là khách đã chấp nhận trả thêm 20.000đ.

Tiêu chí nghiệp vụ là tổng điểm đang bị dành riêng không vượt phần có quyền sử dụng và mỗi ý định có một kết quả xác định. Không mô tả kết quả “cả hai đều nhận thông báo thành công, rồi cuối ngày sửa số dư”.

### 8.2. Cùng yêu cầu gửi lại khác với một ý định mua mới

Cùng mã ý định và cùng nội dung phải nhận lại chỗ giữ cũ hoặc trạng thái hiện tại của nó. Nó không tạo một hạn mới sau khi hạn cũ qua. Nếu cùng mã nhưng lượng điểm, tập dòng hoặc ví khác, trả xung đột cần giải quyết, không âm thầm dùng nội dung đến sau để sửa giao dịch đã chấp nhận.

Hai ý định mới có thể là hai đơn thật của cùng khách. Không xóa đơn thứ hai chỉ vì trùng tài khoản và cùng tiền. Cần phân xử hạn mức và điểm của từng ý định, đồng thời phát hiện thao tác bị lặp theo chính định danh nghiệp vụ của nó.

### 8.3. Điểm đủ nhưng món cuối đã thuộc người khác

Nếu H-17 đã giữ 8.000 nhưng giữ B thất bại do khách khác lấy món cuối, không thông báo đã đặt đủ giỏ. Theo chính sách không chấp nhận một phần của ca này, đóng quá trình đặt sau khi xác định không có đơn và chưa trừ, giải phóng H-17 theo hạn nguồn. Nếu khách đồng ý bỏ B, đó là báo giá và quyết định giữ thay thế, không phải lén biến đơn thành đơn một phần.

Chiều ngược lại cũng vậy: giữ hàng thành công nhưng giữ điểm thất bại không cho phép thu thêm 80.000đ mà không xin chấp thuận cần thiết. Cần giải phóng hoặc tiếp tục giữ hàng theo đúng thời hạn công bố trong lúc khách quyết định.

### 8.4. Thông báo tiền đến sau khi đã giải phóng

Nhánh độc lập: H-17 và giữ hàng đã hết hạn hợp lệ, chưa trừ; B hiện thuộc đơn khác. Sau đó phát hiện khoản thực thu 850.000đ liên quan I-17. Không lấy lại B, không phục hồi C1 đã hết hạn và không tự trừ 8.000 một lần nữa để hợp thức hóa đơn.

Theo chính sách nhánh không tiếp tục đơn, ghi nhận tiền thực nhận và nghĩa vụ hoàn **850.000đ** một lần, đối soát khoản hoàn cho đến khi có kết quả. Sổ điểm giữ nguyên kết quả hết hạn: A = 7.000 nếu chưa có phát sinh mới. Không “hoàn thêm 8.000 điểm” vì nhánh này chưa từng tiêu dùng 8.000.

Nếu phát hiện bên thanh toán đã xử lý trước hạn nhưng thông tin đến nền tảng muộn, cần đối chiếu mốc có thẩm quyền và chính sách tiếp tục đơn. Không tự backdate chỗ giữ đã cấp cho người khác. Khi chưa rõ, hiển thị đang kiểm tra thanh toán; trạng thái chưa biết không tương đương thất bại chắc chắn.

### 8.5. Điểm tích bị thu hồi trong khi một giao dịch khác đang giữ

Đây là ca riêng, không cộng vào sổ O-17. Khách có một quyền tích trước đó bị thu hồi sau trả hàng, nhưng phần điểm đang được dành cho một checkout khác. Cần quyết định bảo vệ cam kết nào và xử lý thiếu điểm ra sao: ghi nghĩa vụ cần bù, hạn chế lần đổi mới, hoặc chuyển sang luồng xử lý được phê duyệt.

Không âm thầm cắt chỗ giữ còn hiệu lực rồi vẫn cho checkout cũ hưởng đủ giảm. Cũng không lấy số dư âm làm lý do nhân đôi việc thu hồi ở lần nhận thông báo tiếp theo. Sổ thu hồi điểm tích và sổ hoàn điểm đã đổi là hai loại phát sinh khác nhau, dù cùng bắt nguồn từ một hồ sơ trả hàng.

## 9. COD, thu một phần và các nhánh không thể suy từ ca trả trước

### 9.1. Chốt mốc trừ cho COD

Nếu doanh nghiệp chọn trừ điểm khi chấp nhận đơn COD, một đơn chưa thu tiền vẫn có thể có giao dịch đã trừ. Hủy hoặc giao thất bại sau đó phải xét hoàn điểm, không “giải phóng chỗ giữ”. Khi hàng đã giao mà bên vận chuyển chưa quyết toán tiền COD về cửa hàng, không tự coi điểm chưa được sử dụng.

Nếu doanh nghiệp chọn chỉ trừ khi giao và thu COD thành công, cần chính sách giữ dài hạn, gia hạn và bảo lưu điểm qua thời gian giao. Không dùng ngầm chỗ giữ 10 phút của ví dụ trả trước cho một chuyến giao nhiều ngày. Khách phải biết điểm được bảo lưu đến mốc nào và rủi ro thay đổi tiền cần thu được giải quyết ra sao.

Hai mô hình đều cần tiêu chí nghiệm thu riêng. Không trộn việc trừ tại chấp nhận của mô hình thứ nhất với việc tự giải phóng khi chưa giao của mô hình thứ hai.

### 9.2. Thu một phần không đồng nghĩa đủ điều kiện trừ

Trong ca trả trước có nghĩa vụ 850.000đ, thực nhận 400.000đ chưa phải đã đủ tiền. Nếu chính sách chỉ chấp nhận khi thu đủ, chỗ giữ còn theo hạn và quy tắc xử lý đang chờ; không trừ toàn bộ 8.000 rồi tuyên bố đơn đã xác nhận vì “đã có thanh toán”.

Nếu cửa hàng chấp nhận đặt cọc hoặc cho nợ phần còn lại, phải nêu điều kiện chấp nhận riêng và mốc điểm tương ứng. Khi hủy, số tiền hoàn tối đa căn cứ tiền thực thu ròng; điểm hoàn căn cứ lượng thực sự đã trừ, không lấy tổng giá trị đơn để suy cả hai.

### 9.3. Tách giao không được trừ điểm lại theo mỗi kiện

O-17 có thể giao A trước, B sau, nhưng 8.000 đã trừ tại chấp nhận chỉ tiêu dùng một lần. Hai thông báo giao hàng không sinh hai khoản trừ 8.000, cũng không sinh hai quyền hoàn toàn bộ khi một kiện bị hủy.

Nếu mô hình doanh nghiệp trừ theo phần giao, phải giữ được lượng chưa trừ và phân bổ điểm theo đơn vị để từng kiện chuyển đúng lượng. Khi một phần hủy, chỉ giải phóng phần chưa trừ; phần đã trừ đi vào nghiệp vụ hoàn. Nhãn “đơn giao một phần” không đủ cho quyết định này.

## 10. Dữ liệu và đầu ra để khách, vận hành và đối soát hiểu cùng kết quả

### 10.1. Những liên kết cần truy vết

| Dữ liệu | Mục đích nghiệp vụ |
|---|---|
| Ví điểm, ý định, chỗ giữ, đơn | Biết quyền thuộc ai và phục vụ cam kết nào |
| Phiên bản báo giá và khách chấp thuận | Chứng minh số điểm/tiền khách đồng ý |
| Chính sách tỷ lệ, bước đổi, nền và trần | Tái hiện vì sao lượng được phép đổi là con số đó |
| Nguồn lô, lượng giữ/trừ/hoàn, hạn | Giải thích điểm trả về còn dùng được không |
| Phân bổ theo đơn vị dòng | Tính điều chỉnh khi chỉ bỏ một phần đơn |
| Mã thao tác, loại, nội dung và kết quả | Nhận diện gửi lại hoặc xung đột nội dung |
| Thời điểm có thẩm quyền, hạn và múi giờ | Phân xử biên hiệu lực và thông tin đến muộn |
| Liên kết thay giữ, hủy, hoàn và thu hồi | Không đếm lặp qua nhiều vòng đời |
| Người/quy tắc phê duyệt ngoại lệ | Giải thích một kết quả khác chính sách thông thường |

Thông tin tài khoản và dấu hiệu liên kết nhiều tài khoản chỉ được thu thập ở mức cần thiết cho quyền điểm của giao dịch. Không cần đưa dữ liệu cá nhân nhạy cảm vào bảng nghiệm thu khi mã chủ thể giả lập đã đủ xác định kết quả.

### 10.2. Khách cần thấy tác động, không chỉ một nhãn xanh

Các thông báo mẫu có thể diễn đạt:

- “Đang giữ 8.000 điểm cho lần đặt này đến 00:05; còn 4.000 điểm dùng ở lần khác.”
- “Chưa áp dụng yêu cầu tăng điểm. Bản hiện tại vẫn dùng 8.000 điểm, cần trả 850.000đ.”
- “Lần đặt đã hết hạn. Đã bỏ giữ 8.000 điểm; 3.000 trở lại khả dụng, 5.000 đã hết hạn theo chương trình.”
- “Đơn đã dùng 8.000 điểm. Đã hoàn 2.400 điểm cho một chiếc A; khoản tiền hoàn 246.000đ đang được xử lý.”

Thông báo phải lấy số liệu của đúng quyết định, không tự ghép số điểm khả dụng hiện tại với hạn giữ của một ý định cũ. Sau khi khách thực hiện giao dịch mới, số dư tài khoản khác ví dụ không có nghĩa sổ O-17 sai; cần đối chiếu từng phát sinh và thời điểm.

### 10.3. Đối soát theo ba lớp

1. **Lớp điểm:** không có lượng đồng thời thuộc hai chỗ giữ; giao dịch trừ và hoàn khớp nguồn; phần đã hết hạn được giải thích.
2. **Lớp tiền đơn:** tổng giảm điểm khớp lượng đã dùng theo tỷ lệ chốt; tiền hàng + phí − các giảm bằng số phải thu, không trừ hai lần.
3. **Lớp thực hiện:** lượng hàng cam kết và giao/trả khớp đơn vị mang phân bổ; tiền thực thu/hoàn và điểm thực trừ/hoàn có kết quả riêng.

Ở ca chính sau một A trả: hàng giữ A-2 và B-1, tiền ròng 604.000đ, điểm tiêu dùng ròng của O-17 là 8.000 − 2.400 = 5.600. Điểm khả dụng tài khoản 6.400 chỉ đúng khi không có phát sinh ngoài ca; không dùng nó thay cho chỉ tiêu tiêu dùng ròng của đơn.

## 11. Ma trận tiêu chí nghiệm thu theo kết quả quan sát được

| Mã | Given / When | Then cần kiểm chứng |
|---|---|---|
| DP01 | Ví có 12.000 hợp lệ, chưa giữ; I-17 xin 8.000 đúng giỏ | Một H-17 giữ 8.000; L 12.000, H 8.000, A 4.000 |
| DP02 | H-17 đã tạo; cùng I-17 và nội dung gửi lại | Trả H-17 hiện tại; không tăng H, không đổi hạn ban đầu |
| DP03 | Cùng I-17 nhưng đổi lượng 8.000 thành 9.000 mà không qua thay giữ | Báo xung đột hoặc luồng sửa rõ ràng; không tự thêm 1.000 |
| DP04 | H-17 đang giữ 8.000; checkout mới xin 6.000 từ A 4.000 | Không chấp nhận đủ 6.000; đề xuất khác chưa phải đã đặt |
| DP05 | Điểm chờ cộng 3.000 ngoài L; I mới cần 5.000 nhưng A 4.000 | Không dùng điểm chờ để vượt A |
| DP06 | Bước đổi 100; khách nhập 8.050 | Nêu lượng hợp lệ và cần xác nhận; không tự làm tròn lên 8.100 |
| DP07 | Nền hợp lệ 900.000đ, trần 20%, yêu cầu giảm 190.000đ | Không vượt 180.000đ dù tài khoản có đủ điểm |
| DP08 | Giỏ chứa quà 0đ và phí giao 30.000đ | Điểm chỉ phân bổ lên tiền hàng hợp lệ; quà/phí không nhận giảm trong chính sách bài |
| DP09 | Q-17 với 8.000 điểm | A-1/A-2/B-1 nhận 2.400/2.400/3.200 điểm; tiền phải thu 850.000đ |
| DP10 | H-17 23:55–00:05; C1 hết hạn lúc 00:00 | Đúng 5.000 C1 còn được bảo lưu trong H-17; không dùng mở giữ mới |
| DP11 | Đủ tiền/hàng, quyết định chấp nhận 00:02 | Trừ một lần 8.000; L 4.000, H 0, A 4.000; gắn O-17 |
| DP12 | Kết quả trừ đã thành công nhưng phản hồi bị mất | Gửi lại nhận cùng giao dịch; không trừ thêm hoặc giải phóng |
| DP13 | H-17 đang xác minh kết quả chấp nhận khi hạn qua | Không cấp lại điểm chỉ vì đồng hồ qua hạn; đối chiếu có trách nhiệm xử lý |
| DP14 | Hủy trước trừ lúc 23:58, chắc chắn chưa chấp nhận đơn | Giải phóng một lần; A trở lại 12.000 tại mốc ấy |
| DP15 | Chưa trừ, không còn kết quả chưa rõ, hết giữ lúc 00:05 | C1:5.000 hết hạn; C2:3.000 bỏ giữ; L/A 7.000, H 0 |
| DP16 | Khách gửi lại yêu cầu giải phóng H đã đóng | Không cộng điểm thêm; giữ nguyên sổ nguồn và lý do đóng |
| DP17 | Điểm đã trừ cho O-17; khách hủy | Không giải phóng H đã trừ; tạo nghiệp vụ hoàn đúng chính sách và phần còn quyền |
| DP18 | Ca chính trả A-1 ngày 03/12, không phát sinh ví khác | Hoàn 2.400 điểm vào lô phục hồi theo chính sách; hoàn tiền 246.000đ; sau ghi có A 6.400 |
| DP19 | Hai hồ sơ cùng xin trả A-1; một hồ sơ đang chờ điểm hoàn | Không cùng cấp hai quyền 2.400; lượng đang xử lý vẫn được tính trong giới hạn |
| DP20 | Điểm hoàn thành công, tiền hoàn chưa rõ | Hiển thị hai trạng thái riêng; không tuyên bố tiền đã về |
| DP21 | Giữ điểm được nhưng B cuối đã thuộc khách khác | Không chấp nhận đủ giỏ; đóng/thay giữ theo lựa chọn hợp lệ, không tự trừ điểm |
| DP22 | Hết giữ hợp lệ, chưa trừ, hàng thiếu; thực thu muộn 850.000đ | Không tiếp tục ca chính; ghi một nghĩa vụ hoàn tiền 850.000đ; không hoàn 8.000 điểm chưa tiêu |
| DP23 | O-17 tách hai kiện giao | Không trừ 8.000 theo mỗi kiện; giữ phân bổ theo đơn vị để trả từng phần |
| DP24 | COD theo mô hình trừ tại chấp nhận; chưa thu tiền nhưng đã chấp nhận | Điểm là đã trừ, không còn là chỗ giữ; hủy phải xét hoàn, không giải phóng |

Các ca hết hạn và tiền muộn là nhánh thay thế với ca chấp nhận thành công. Dữ liệu nghiệm thu không được chạy nối chúng rồi vừa có “đã trừ 8.000” vừa khẳng định “chưa từng trừ” trên cùng lịch sử.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả nhìn thấy | Cách sửa yêu cầu |
|---|---|---|
| Dùng tổng lịch sử thay khả dụng | Hai checkout cùng tiêu số điểm đã dành | Đặt tên L/H/A và kiểm tra đúng nguồn còn quyền |
| Giữ điểm bằng cách trừ vĩnh viễn không có trạng thái | Khách bỏ mua mất điểm, khó biết cần hoàn gì | Có chỗ giữ với hạn, chủ sở hữu và chuyển tiếp rõ |
| Trừ lần nữa khỏi khả dụng khi tiêu chỗ giữ | A từ 4.000 thành âm dù chỉ dùng 8.000/12.000 | Phân biệt giảm L và xóa H khi chuyển trừ |
| Mỗi lần gửi lại tạo giữ mới hoặc hạn mới | H tăng lặp hoặc điểm sắp hết hạn sống mãi | Ổn định định danh ý định và hạn của kết quả gốc |
| Thay lượng bằng giữ mới trước rồi quên giữ cũ | Một checkout chiếm hai lượng | Có kết quả thay thế, liên kết và quy tắc đóng bản cũ |
| Chỉ kiểm số điểm, bỏ trần tiền và tập hàng | Giảm lên phí/quà hoặc vượt nền | Chốt phạm vi, thứ tự tính và bước đổi theo báo giá |
| Giải phóng tự động khi kết quả chấp nhận chưa biết | Điểm dùng ở đơn mới trong khi đơn cũ đã tiêu | Duy trì trạng thái xác minh và đối chiếu trước cấp lại |
| Điểm hết hạn vẫn được trả về khả dụng khi bỏ giữ | Lách hạn qua checkout | Phân loại phần còn hạn/phần hết hạn và chính sách bảo lưu |
| Dùng giải phóng sau khi đã trừ | Đảo sai lịch sử hoặc vừa xóa giữ vừa hoàn | Hoàn là giao dịch mới gắn lần tiêu dùng |
| Hoàn điểm đã đổi bằng tiền rồi vẫn hoàn điểm | Khách nhận hai lần cùng giá trị | Tách tiền thực trả, điểm đổi và mã không có giá trị hoàn |
| Trả một món mà hoàn toàn bộ điểm đơn | Quyền ròng vượt phần mua còn lại | Phân bổ đến đơn vị, kiểm phần đã và đang hoàn |
| Nhận tiền muộn rồi tự phục hồi điểm/hàng cũ | Vi phạm cam kết của giao dịch khác | Xét tiếp tục riêng hoặc hoàn đúng tiền thực nhận |
| Coi COD chưa thu là chưa tiêu điểm | Giải phóng điểm của đơn đã chấp nhận | Nêu mốc trừ của COD, không suy từ trạng thái quyết toán |
| Gộp hoàn điểm đổi với thu hồi điểm tích | Số điểm biến động khó giải thích hoặc bị bù hai lần | Hai loại phát sinh, nguồn và căn cứ riêng trong cùng hồ sơ |

## Bài thực hành

### Bài 1. Hai chỗ giữ cạnh tranh và một phần hết hạn

Ví V-1 có Cũ:3.000 điểm hết hiệu lực trước 00:00 ngày 01/08; Mới:5.000 điểm còn hiệu lực hết tháng 09. Giờ đều UTC+7. Điểm đang giữ được bảo lưu tới hạn giữ ban đầu; bỏ giữ sau hạn lô không làm phần hết hạn trở lại khả dụng. Không có phát sinh khác. Bước đổi 100; mọi điều kiện tiền hàng đều hợp lệ.

Lúc 23:56, I-A xin giữ 6.000 đến trước 00:06; ưu tiên lô hết hạn sớm. Lúc 23:57, I-B xin 3.000. I-B không đồng ý một lượng thấp hơn. I-A không chấp nhận thành đơn, kết quả chắc chắn chưa trừ; giữ hết hiệu lực lúc 00:06.

1. Lập L/H/A và nguồn điểm của I-A sau 23:56.
2. Quyết định I-B, không giả định khách đã đồng ý dùng tối đa phần còn lại.
3. Cho L/H/A sau xử lý hết hạn I-A lúc 00:06 và lý do số khả dụng khác lượng vừa bỏ giữ.
4. Cùng I-A gửi lại lúc 00:07 có được giữ lại 6.000 và hạn mới không?

<details>
<summary>Đáp án và căn cứ đối chiếu bài 1</summary>

1. Trước giữ L/A = 8.000, H = 0. I-A giữ Cũ:3.000 + Mới:3.000. Sau giữ L = 8.000, H = 6.000, A = 2.000, toàn bộ A từ lô Mới.
2. I-B cần 3.000 nhưng chỉ có 2.000 khả dụng. Không cấp đủ, không tự cấp 2.000 hay tăng tiền chuyển thêm nếu khách chưa đồng ý; trong đề I-B không được tạo giữ mới.
3. Hết giữ chắc chắn chưa trừ: Cũ 3.000 hết quyền sử dụng, Mới 3.000 bỏ giữ cộng với 2.000 Mới tự do. Kết quả L = 5.000, H = 0, A = 5.000. Lượng bỏ giữ 6.000 không đồng nghĩa 6.000 được phục hồi khả dụng.
4. Gửi lại cùng ý định trả trạng thái hết hiệu lực, không mở một hạn mới. Muốn mua lại cần ý định và xét quyền mới; ngay cả ý định mới cũng chỉ có 5.000, không có 6.000 trong dữ kiện hiện tại.

</details>

### Bài 2. Lập phân bổ điểm rồi hoàn một đơn vị

Ca độc lập. Giỏ có hai P giá 250.000đ/chiếc và một Q giá 500.000đ. Mã giảm 100.000đ theo tỷ lệ tiền hàng, rồi đổi 6.000 điểm với 1 điểm giảm 10đ. Cả P và Q hợp lệ, không có giới hạn khác bị chạm, phí giao 20.000đ không được giảm. Các lô điểm đều còn hạn dài; trước giữ ví có 10.000 điểm, không phát sinh ví khác. Đơn được chấp nhận, điểm trừ một lần, thu/giao đủ. Khách trả một P; chính sách bảo lưu giá các món giữ, phí không hoàn và hoàn đúng điểm đã dùng cho đơn vị trả.

1. Tính mã và điểm của từng P và Q, số tiền khách phải chuyển.
2. Lập L/H/A ngay sau giữ 6.000 và ngay sau chuyển trừ.
3. Tính tiền và điểm hoàn cho một P; số dư điểm sau ghi có và tiền ròng sau hoàn thành công.
4. Khi tiền hoàn còn chờ, khách gửi lại cùng hồ sơ trả và có một nhân viên mở hồ sơ khác cùng đơn vị P. Cần ngăn sai lệch nào?

<details>
<summary>Đáp án và căn cứ đối chiếu bài 2</summary>

1. Tổng trước mã 1.000.000đ. Hai P nhận mã tổng 50.000đ, mỗi P 25.000đ; Q nhận 50.000đ. Sau mã mỗi P 225.000đ, Q 450.000đ, tổng 900.000đ. Điểm giảm 60.000đ: hai P nhận tổng 30.000đ = 3.000 điểm, mỗi P 15.000đ = 1.500 điểm; Q 30.000đ = 3.000 điểm. Tiền hàng mỗi P 210.000đ, Q 420.000đ; tổng 840.000đ, cộng phí 20.000đ, chuyển 860.000đ.
2. Sau giữ L = 10.000, H = 6.000, A = 4.000. Sau trừ L = 4.000, H = 0, A = 4.000, lịch sử tiêu 6.000. Không trừ tiếp 6.000 khỏi A.
3. Hoàn 210.000đ và 1.500 điểm, không trả mã 25.000đ thành tiền. Sau ghi có điểm L/A = 5.500, H = 0. Tiền ròng sau hoàn 860.000 − 210.000 = 650.000đ = P còn lại 210.000 + Q 420.000 + phí 20.000. Điểm tiêu ròng của đơn là 4.500, khác số dư tài khoản 5.500.
4. Cùng hồ sơ chỉ trả kết quả cũ/đang xử lý, không gửi thêm nghĩa vụ. Hồ sơ khác cùng đơn vị phải phát hiện đơn vị đã có quyền hoàn được cấp hoặc đang chiếm chờ; không cấp hai lần 210.000đ hoặc 1.500 điểm. Trạng thái điểm và tiền có thể khác nhau nhưng tổng quyền không tăng.

</details>

### Bài 3. Đặt hàng thiếu món cuối và một khoản thu đến muộn

Ca độc lập. Khách có 9.000 điểm còn hạn, chọn dùng 4.000 điểm giảm 40.000đ. Giỏ có một X và một Y; tiền sau các giảm khác trước điểm là 600.000đ, phí 30.000đ. Báo giá cần chuyển thêm 590.000đ. Chỗ giữ điểm H-9 có hạn mười phút. Cửa hàng không chấp nhận một phần giỏ và chưa có quyết định chấp nhận chưa rõ. Giữ Y cuối thất bại do đơn khác thắng. H-9 được đóng chắc chắn trước trừ; sau đó bên thanh toán báo thực thu 590.000đ. Chính sách nhánh này là không tiếp tục đơn khi thiếu Y, hoàn đủ tiền thực nhận.

1. Nêu trạng thái điểm, hàng và đơn ngay khi xác nhận không thể giữ đủ giỏ.
2. Tính số dư điểm sau đóng H-9 và nghĩa vụ tiền khi phát hiện khoản thu.
3. Viết ba tiêu chí nghiệm thu về gửi lại yêu cầu đóng, gửi lại thông báo tiền và việc khách tự mua lại.
4. Nếu thay giả định thành kết quả chấp nhận **chưa biết** thay vì chắc chắn chưa trừ, bước nào phải đổi?

<details>
<summary>Đáp án và căn cứ đối chiếu bài 3</summary>

1. Không chấp nhận giỏ đầy đủ, không tự bỏ Y hoặc tự thu một giá khác. Điểm chưa trừ; đóng H-9 một lần và giải phóng phần hàng đã giữ cho lần đặt thất bại theo chính sách. Không lấy lại Y thuộc đơn khác.
2. Các điểm đều còn hạn, nên sau đóng L/A = 9.000, H = 0. Thực thu muộn 590.000đ tạo một nghĩa vụ hoàn 590.000đ; không ghi thêm “hoàn 4.000 điểm” vì chưa tiêu dùng. Sau tiền hoàn thành công, tiền ròng của nhánh bằng 0.
3. Có thể viết: (a) Given H-9 đã đóng, When cùng yêu cầu đóng gửi lại, Then A vẫn 9.000, không thành 13.000; (b) Given khoản thu muộn đã được nhận diện và có nghĩa vụ hoàn, When cùng thông báo tới lại, Then chỉ một khoản thực thu và một quyền hoàn 590.000; (c) Given khách muốn đặt lại, When tạo ý định mới, Then xét lại giá/điểm/hàng hiện tại, không dùng H-9 đã đóng hoặc chiếm Y của người khác.
4. Không được đóng/giải phóng chỉ dựa trên lỗi màn hình hay timeout. Phải đối chiếu kết quả chấp nhận và chuyển trừ bằng định danh cũ; tạm giữ quyền ở trạng thái xác minh theo quy trình có trách nhiệm xử lý. Chỉ khi xác nhận chưa tiêu dùng và thỏa điều kiện đóng mới trả khả dụng. Nếu đã tiêu dùng, mọi đảo sau đó là nghiệp vụ hoàn gắn giao dịch tiêu dùng, không phải giải phóng trước trừ.

</details>

### Bài 4. Thiết kế thay giữ qua hạn lô và trả khi hai điều chỉnh khác trạng thái

Ca độc lập. Ví W-52 có lô Cũ 6.000 điểm hết hiệu lực trước 00:00 ngày 01/06/2028 và lô Mới 9.000 còn hạn hết tháng 08. Không có nợ, chờ cộng hay phát sinh ngoài đề. Điểm đã giữ được bảo lưu đến hạn giữ ban đầu; thay cùng ý định không gia hạn và được giữ nguyên phần Cũ còn nằm trong chỗ giữ. Phần nguồn bỏ giữ được lấy từ cuối thứ tự lô, Mới trước Cũ.

Giỏ có U-1/U-2 giá 200.000đ mỗi chiếc và V-1 giá 600.000đ. Mã M100 giảm 100.000đ theo tỷ trọng trước mã; sau đó 1 điểm giảm 10đ, đổi theo bội số 100, trần 20% tiền hàng sau mã. Phí 25.000đ không nhận giảm. Điểm phân bổ theo tỷ trọng sau mã; nguồn được gán theo thứ tự U-1/U-2/V-1, hết lô Cũ trước rồi Mới. Mọi hàng đủ để giữ; không chấp nhận một phần.

Lúc 23:56 ngày 31/05, I-52 giữ 10.000 điểm đến trước 00:06 ngày 01/06. Khách yêu cầu thay còn 8.000 lúc 00:01, đồng ý báo giá mới và thay giữ thành công. Lúc 00:03 thu đủ, chấp nhận O-52 và chuyển trừ 8.000, sau đó giao đủ. Ngày 03/06, U-1 được chấp nhận trả; bảo lưu tiền hàng còn giữ, phí không hoàn. Nguồn Cũ được hoàn vào lô phục hồi bảy ngày từ ghi có. RP-52 ghi có lúc 09:30 ngày 03/06; RF-52 còn chờ rồi thành công. Mọi giờ đều UTC+7.

1. Lập L/H/A và nguồn lô sau giữ 10.000, sau thay còn 8.000, sau chuyển trừ; giải thích tại sao L không giảm do Cũ qua hạn khi vẫn được bảo lưu.
2. Tính phân bổ mã, điểm, nguồn và tiền từng đơn vị theo bản 8.000, cùng số phải thu mới.
3. Tính điểm/tiền hoàn U-1, hạn lô phục hồi, số dư sau ghi có điểm, tiền ròng sau RF-52 thành công và điểm tiêu dùng ròng của đơn.
4. Lập đầu ra cho cùng R-52 được gửi lại khi điểm đã hoàn nhưng tiền còn chờ, và hồ sơ thứ hai xin trả đúng U-1. Viết hai GWT bảo vệ giới hạn.
5. Thay riêng lịch sử sau thay giữ bằng nhánh **chưa trừ và chắc chắn chưa chấp nhận**, hết giữ lúc 00:06, V-1 đã thuộc đơn khác, thực thu muộn đúng báo giá mới; chính sách không tiếp tục. Tính A và tiền phải hoàn; nêu hai việc không được thực hiện.

<details>
<summary>Đáp án và căn cứ đối chiếu bài 4</summary>

1. Ban đầu L/H/A = 15.000/0/15.000. Sau giữ 10.000: nguồn Cũ:6.000/Mới:4.000, L/H/A = 15.000/10.000/5.000. Lúc thay 8.000, bỏ giữ 2.000 Mới còn hạn, giữ Cũ:6.000/Mới:2.000; L/H/A = 15.000/8.000/7.000. Cũ vẫn thuộc chỗ giữ được bảo lưu; không hết quyền tự do rồi tự đưa lại vào một ý định khác. Hạn vẫn trước 00:06. Sau chuyển trừ: L/H/A = 7.000/0/7.000; lịch sử tiêu 8.000. Toàn bộ 7.000 còn lại thuộc Mới.
2. Tổng trước mã 1.000.000đ; mỗi U nhận 20.000đ mã, V nhận 60.000đ. Sau mã U-1/U-2/V-1 là 180.000/180.000/540.000đ, tổng 900.000đ. Trần 180.000đ nên giảm điểm 80.000đ hợp lệ. Mỗi U nhận 1.600 điểm giảm 16.000đ, V nhận 4.800 giảm 48.000đ; tiền tương ứng 164.000/164.000/492.000đ. Nguồn U-1 Cũ:1.600; U-2 Cũ:1.600; V-1 Cũ:2.800/Mới:2.000, tổng Cũ:6.000/Mới:2.000. Thu 820.000 + 25.000 = 845.000đ, không dùng số 825.000đ của bản 10.000 điểm trước thay.
3. Quyền hoàn U-1 là 1.600 điểm và 164.000đ; không hoàn mã 20.000đ hoặc đổi điểm thành 16.000đ tiền mặt. RP-52 ghi có 09:30 ngày 03/06 vào lô hợp lệ trước 09:30 ngày 10/06/2028; L/A = 8.600, H = 0. RF-52 đang chờ không làm tiền đã hoàn thành công tăng. Khi thành công, ròng 845.000 − 164.000 = 681.000đ = U-2:164.000 + V-1:492.000 + phí:25.000. Điểm tiêu dùng ròng của O-52 là 8.000 − 1.600 = 6.400, không phải số dư 8.600 của ví.
4. Trả cùng mã R-52 với RP-52 đã ghi có 1.600, RF-52 chờ 164.000đ, không tạo điều chỉnh mới và không đổi hạn phục hồi. Hồ sơ khác cùng U-1 không được cấp lại quyền dù RF-52 chưa kết thúc. GWT thứ nhất: Given RP-52 đã ghi có, RF-52 chờ, When cùng yêu cầu trả đến lại, Then A vẫn 8.600, quyền tiền tổng 164.000đ và chỉ một RP-52. GWT thứ hai: Given U-1 đã bị R-52 chiếm quyền, When nhân viên tạo hồ sơ khác cùng đơn vị, Then nêu xung đột/liên kết hồ sơ cũ, không cấp thêm 1.600 hay 164.000đ. Không được chỉ dựa vào tổng hoàn đã thành công là 0 để cấp lại.
5. Nhánh này thay cho chấp nhận 00:03 và mọi bước sau đó. Hết giữ chắc chắn chưa trừ: Cũ:6.000 mất quyền, Mới:2.000 bỏ giữ cộng Mới:7.000 tự do, nên L/A = 9.000, H = 0. Thực thu muộn 845.000đ tạo một nghĩa vụ hoàn 845.000đ, tiền ròng về 0 khi hoàn thành công. Không hoàn 8.000 điểm vì chưa tiêu dùng; không lấy lại V-1 hoặc phục hồi Cũ để tự tiếp tục đơn. Cùng thông báo tiền gửi lại phải tham chiếu cùng khoản thu/nghĩa vụ, không nhân tiền hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chuyển 8.000 đang giữ thành đã trừ làm L và H cùng giảm nhưng A có thể giữ nguyên?
2. Điểm vừa được bỏ giữ có luôn trở lại khả dụng không? Cần xem dữ kiện nào?
3. “Đang xác minh chuyển trừ” khác “thất bại chắc chắn” ở quyền sử dụng điểm của giao dịch khác như thế nào?
4. Vì sao bản giữ cần gắn với ý định, báo giá và nguồn lô thay vì chỉ ghi ví và tổng điểm?
5. Một khoản hoàn điểm đã ghi có còn tiền ngân hàng chờ có phải là hồ sơ chưa xử lý nên được làm lại không?
6. Vì sao hủy COD chưa thu tiền có thể phải hoàn điểm thay vì giải phóng giữ, và tại sao điểm tích bị thu hồi không được nhập chung vào khoản hoàn điểm đổi?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Trước chuyển, lượng giữ đã bị loại khỏi khả dụng: A = L − H. L từ 12.000 xuống 4.000 và H từ 8.000 về 0 thì A vẫn 4.000. Trừ thêm 8.000 khỏi A là ghi nhận cùng quyền bị tiêu hai lần.
2. Không. Phải xem nguồn nào còn hạn, nguồn nào chỉ được bảo lưu trong giữ, mốc đóng và chính sách phục hồi. Bỏ giữ C1 sau hạn không làm C1 thành điểm tự do; lô hoàn sau giao dịch đã trừ còn có thể theo một quy tắc hạn khác.
3. Khi chưa biết kết quả, điểm có thể đã bị tiêu cho đơn thật nên không được cấp lại theo suy đoán. Khi đã xác nhận chưa tiêu dùng và thỏa điều kiện đóng, mới được bỏ giữ; phần trả khả dụng còn phụ thuộc hạn nguồn. Luồng xác minh cần trách nhiệm và hạn xử lý, không phải giữ vô hạn không giải thích.
4. Ý định xác định lần mua, báo giá xác định lượng hàng/tiền được chấp thuận, còn nguồn lô xác định hạn và cách trả. Chỉ có ví và tổng không đủ phân biệt gửi lại với mua mới hoặc hoàn một đơn vị từ nguồn đã hết hạn.
5. Không. Đó là hai nghĩa vụ khác trạng thái của cùng hồ sơ. Điểm đã hoàn và tiền còn chờ đều phải được tính vào giới hạn tương ứng; gửi lại chỉ lấy kết quả hiện tại, không tạo thêm điểm hay khoản hoàn. Thành công tới lại cũng không khởi động lại hạn lô.
6. Mốc trừ của COD do chính sách xác định, có thể là lúc chấp nhận dù tiền chưa thu; đảo sau trừ là hoàn giao dịch tiêu dùng. Điểm tích bị thu hồi là quyền đã kiếm nhưng không còn đủ điều kiện, còn điểm đổi được hoàn là trả phần đã dùng cho hàng trả. Căn cứ, nguồn và chiều phát sinh khác nhau nên phải giải thích riêng dù cùng hồ sơ trả.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ điểm là quyền giảm hay nguồn thanh toán; tiền đơn không trừ cùng giá trị hai lần.
- [ ] L/H/A loại điểm chờ và hết hạn đúng phạm vi; kiểm chứng chuyển trừ không giảm A lần hai.
- [ ] Mỗi giữ gắn ví, ý định, bản giỏ đã chọn, nguồn lô và hạn có múi giờ/biên rõ ràng.
- [ ] Kiểm thử thay tăng/giảm: bản cũ và mới không cùng thành quyền tiêu dùng độc lập.
- [ ] So sánh điểm khả dụng, bước đổi, trần giá trị và tập hàng trước khi cam kết báo giá.
- [ ] Phân bổ lượng điểm, giá trị giảm và nguồn đến đơn vị đủ tái hiện một lần trả.
- [ ] Thử qua hạn lô trong giữ và đóng sau hạn; phân biệt bỏ giữ với phục hồi khả dụng.
- [ ] Thử hai checkout tranh điểm và món cuối; không chấp nhận giỏ thiếu hoặc tự thu giá khác.
- [ ] Thử gửi lại cùng nội dung, khác nội dung và thông báo muộn; không nhân giữ/trừ/hoàn hay gia hạn.
- [ ] Thử kết quả chấp nhận chưa rõ tại hạn; không cấp lại điểm trước đối chiếu đủ căn cứ.
- [ ] Đối chiếu trả một phần có điểm/tiền chờ khác nhau, hồ sơ thứ hai cùng đơn vị và hạn phục hồi.
- [ ] Đặc tả COD, tách giao và thu hồi điểm tích riêng; không suy mốc điểm từ nhãn tiền hay toàn đơn.

## Ghi nhớ

Giữ đúng giúp ngăn hai ý định cùng dùng một quyền; trừ đúng gắn quyền ấy với cam kết thật; giải phóng đúng trả lại chỉ phần còn quyền sử dụng. Khi hủy hoặc trả sau chấp nhận, câu hỏi mới là hoàn phần nào của giao dịch đã dùng, không phải chạy ngược một phép trừ trên số dư hiện tại.

## Tài liệu tham khảo

Các nguồn sau dùng đối chiếu cách sản phẩm thực mô hình hóa quyền và giao dịch, không làm các mốc hay tỷ lệ của ví dụ thành quy tắc chung. Đặc biệt, cách Adobe áp dụng điểm trong tổng đơn khác giả định quyền giảm tiền hàng của bài; không sao chép cách tính thuế hoặc thứ tự nguồn vào ca học tập.

1. [Talon.One — Customer session entity](https://docs.talon.one/docs/dev/concepts/entities/customer-sessions). Tra cứu định danh phiên mua, chuyển trạng thái và thời điểm hiệu ứng quyền lợi phát sinh hoặc bị đảo; dùng để đối chiếu ranh giới giỏ với cam kết đơn.
2. [Talon.One — API effects](https://docs.talon.one/docs/dev/integration-api/api-effects). Tra cứu hiệu ứng trừ điểm và đảo điểm đã trừ, cùng định danh giao dịch và thông tin hạn; dùng nhận diện vì sao một lần hoàn cần liên kết lần tiêu dùng gốc.
3. [Adobe Commerce — Reward and loyalty programs](https://experienceleague.adobe.com/en/docs/commerce-admin/marketing/merchandising/reward-points/rewards-loyalty). Tra cứu tỷ lệ đổi, sử dụng điểm khi checkout, hạn điểm và giới hạn hoàn về số đã đổi; đối chiếu riêng cảnh báo COD và lựa chọn cấu hình, không mặc định chúng đúng cho mọi chương trình.
