# Vẽ trình tự tạo đơn, giữ hàng, thu tiền, giao hàng và xác nhận công nợ

## 1. Mục tiêu của sơ đồ trình tự

Trong bản đồ hệ thống doanh nghiệp, biết hệ thống nào làm gì chưa đủ. BA còn phải chỉ ra: ai khởi phát hành động, thông điệp đi đâu, điều kiện nào cho phép bước tiếp theo và bằng chứng nào xác nhận kết quả. Một đơn đã tạo không có nghĩa là đã giữ được hàng; đã thu tiền không đồng nghĩa đã giao; đã giao cũng không tự chứng minh công nợ bằng 0.

Bài học này thuộc phạm vi BUSINESS_ANALYSIS, tập trung vào đặc tả sự phối hợp giữa bán hàng, CRM, kho, cổng thanh toán và ERP. Sản phẩm cần tạo là một sơ đồ trình tự có thể dùng để trao đổi với nghiệp vụ, phát triển tích hợp và viết tiêu chí nghiệm thu. Bài không đi sâu vào cấu hình từng phần mềm hay định khoản kế toán cụ thể.

Sau bài học, bạn có thể:

- Tách yêu cầu xử lý khỏi sự kiện xác nhận đã xử lý.
- Nối mã giao dịch giữa các hệ thống mà không biến một mã thành nhiều ý nghĩa.
- Diễn đạt trạng thái của đơn, hàng, tiền và công nợ tại cùng một thời điểm.
- Đặc tả trường hợp nhận lặp kết quả thu và nhận kết quả thu sau khi hết quyền giữ hàng.

## 2. Xác định ranh giới trách nhiệm trước khi vẽ mũi tên

Một sơ đồ có tên phần mềm nhưng không có trách nhiệm nghiệp vụ vẫn dễ dẫn tới việc cập nhật sai nguồn. Với tình huống trong bài, dùng ranh giới sau:

| Bên tham gia | Dữ kiện do bên này xác nhận | Không được tự suy ra |
|---|---|---|
| CRM | Khách hàng, cơ hội được chấp nhận và liên kết cơ hội với đơn | Cơ hội thành công không chứng minh cổng đã thu tiền |
| Bán hàng | Đơn, dòng hàng, nghĩa vụ với khách, yêu cầu giữ/xuất và trả hàng | Không tự tạo bằng chứng giao dịch tại cổng |
| Kho | Số thực có, lượng đang giữ, số thực xuất và số nhập lại đạt | Một yêu cầu giữ chưa phải kết quả giữ thành công |
| Cổng thanh toán | Kết quả giao dịch thu và hoàn | Một kết quả thu không xác nhận hàng đã giao |
| ERP | Chứng từ, số phải thu, đối trừ và công nợ kế toán | Đơn đã thanh toán trên màn hình bán hàng không thay cho chứng từ và đối soát |

Bản sao trạng thái trong một hệ thống khác chỉ phục vụ tra cứu. Khi có mâu thuẫn, phải quay về nguồn xác nhận phù hợp: tiền tại cổng, thực xuất tại kho, nghĩa vụ với khách tại bán hàng, chứng từ và công nợ tại ERP.

### Yêu cầu khác với kết quả

- **Yêu cầu**: “Giữ 2 bộ cho DH42”. Kho có thể chấp nhận hoặc từ chối.
- **Kết quả**: “Đã giữ 2 bộ, mã GH42”. Bán hàng mới có căn cứ đánh dấu giữ thành công.
- **Sự kiện**: “Đã thu 900.000 đồng, giao dịch GD42, sự kiện E7”. Đây là thông tin về việc đã xảy ra, không phải lệnh thu lại tiền.

Trong Mermaid, bài dùng `->>` cho yêu cầu/thông báo gửi đi và `-->>` cho phản hồi hoặc sự kiện xác nhận. Đây là quy ước trình bày của bài; ý nghĩa nghiệp vụ nằm ở nhãn mũi tên, không chỉ ở kiểu nét.

## 3. Dữ liệu giả lập và những giả định phải nói rõ

Cửa hàng bán 2 bộ hàng X, mỗi bộ 450.000 đồng. Tổng đơn là 900.000 đồng; bỏ qua phí, thuế và chiết khấu. Mọi thời điểm dưới đây cùng ngày, theo giờ Việt Nam.

| Giờ | Dữ kiện gốc |
|---|---|
| 08:55 | CRM có khách KH8 và cơ hội CH42 đã được chấp nhận. |
| 09:00 | Bán hàng tạo DH42 từ CH42, dòng L1 có 2 bộ; hạn giữ đến 09:15. |
| 09:01 | Kho có 3 bộ đạt đầu ngày và giữ 2 bộ cho DH42 bằng GH42. |
| 09:05 | Cổng xác nhận thu đủ 900.000 đồng qua GD42, sự kiện E7. |
| 09:06 | E7 được gửi lại. |
| 10:00 | Kho xuất 2 bộ cho L1, phiếu PX42. |
| 11:00 | Khách xác nhận đã nhận đủ. |
| 11:02 | ERP ghi nhận phải thu 900.000 đồng bằng HD42 và đối trừ tiền đã thu bằng PT42. |
| 15:00 | Khách trả 1 bộ, bán hàng ghi TR42; kho tiếp nhận NK42, kiểm đạt rồi nhập lại. |
| 15:30 | ERP giảm nghĩa vụ khách 450.000 đồng bằng DC42; cổng hoàn đủ 450.000 đồng bằng HT42. |

Có một khoảng cần đặc tả để luồng chính không mâu thuẫn: GH42 ban đầu có hạn 09:15 nhưng thực xuất lúc 10:00. **Giả định thiết kế của sơ đồ** là khi kết quả thu hợp lệ được xác minh trước hạn, bán hàng yêu cầu kho chuyển quyền giữ tạm sang phân bổ cho đơn đã trả tiền và kho xác nhận. Bộ hẹn giờ giải phóng quyền giữ chưa trả tiền không được giải phóng phần đã chuyển này. Đây là quy tắc cần thống nhất với chủ quy trình, không phải một sự kiện có sẵn trong đề.

Nếu hệ thống thực tế không có cách bảo toàn phân bổ sau thanh toán, BA phải ghi khoảng trống đó. Không được vẽ một mũi tên “đã thanh toán” rồi mặc nhiên coi hàng còn được giữ đến 10:00.

## 4. Cách dựng sơ đồ theo từng lớp

### Bước 1: Chọn phạm vi và điểm kết thúc

Luồng chính bắt đầu từ cơ hội được chấp nhận và kết thúc khi ERP xác nhận số phải thu còn lại bằng 0 sau đối trừ. Nhánh trả hàng dùng để kiểm tra rằng kết quả sau đó vẫn nhất quán. Không dùng một trạng thái duy nhất như “Hoàn tất” cho tất cả hệ thống.

### Bước 2: Đặt các bên theo trách nhiệm

Đặt CRM, bán hàng, kho, cổng và ERP thành các đường sống. Đặt khách hàng riêng nếu cần thể hiện xác nhận nhận hàng. Vai trò kế toán có thể diễn giải bằng ghi chú hoặc tách thành một bên khi cần mô tả công việc đối soát thủ công. Không gộp kho với bán hàng chỉ vì chúng nằm trong cùng một ứng dụng.

### Bước 3: Gắn điều kiện trước từng bước quan trọng

| Bước | Điều kiện trước | Bằng chứng đầu ra |
|---|---|---|
| Tạo đơn | Có cơ hội CH42 được chấp nhận | DH42, L1, số lượng và giá đã chốt |
| Giữ hàng | Có đủ tồn khả dụng; yêu cầu không bị thực hiện lặp | GH42, số lượng giữ, hạn giữ và kết quả xác nhận |
| Ghi nhận đã thu | Kết quả cổng hợp lệ, khớp GD42 với DH42 và số tiền 900.000 đồng | E7 đã được kiểm tra và ghi nhận một lần |
| Xuất hàng | Đơn đủ điều kiện thực hiện; phân bổ hàng vẫn hợp lệ | PX42, số thực xuất 2 cho L1 |
| Xác nhận giao | Có bằng chứng khách thực nhận | Xác nhận lúc 11:00, số lượng 2 |
| Ghi nhận và đối trừ | Có căn cứ nghĩa vụ, tiền thu và liên kết mã đúng | HD42, PT42; số phải thu còn lại 0 |

### Bước 4: Ghi cả phản hồi và nhánh không thành công

Một mũi tên “bán hàng → kho: giữ hàng” chưa đủ. Cần phản hồi thành công/thất bại, mã GH42 nếu thành công và cách xử lý khi hết hạn. Tương tự, lệnh hoàn tiền chỉ tạo trạng thái đang xử lý; chỉ xác nhận thành công của cổng mới cho phép kết luận đã hoàn.

### Bước 5: Chụp trạng thái tại các mốc

Kiểm tra sơ đồ bằng một câu hỏi thực dụng: “Nếu dừng mọi xử lý tại 09:06, màn hình và sổ theo dõi của từng bên phải có gì?” Nếu trả lời không được, thường sơ đồ đang thiếu kết quả phản hồi, mã nối hoặc điều kiện chuyển trạng thái.

## 5. Sơ đồ trình tự luồng chính

Các mũi tên sau mô tả hợp đồng nghiệp vụ cần có, không áp đặt tên API cụ thể. Bước chuyển quyền giữ sau thanh toán là giả định thiết kế đã nêu ở phần 3.

```mermaid
sequenceDiagram
    autonumber
    participant CRM as CRM
    participant BH as Bán hàng
    participant K as Kho
    participant TT as Cổng thanh toán
    participant KH as Khách hàng
    participant ERP as ERP

    CRM->>BH: 08:55 CH42 được chấp nhận, khách KH8
    BH->>BH: 09:00 tạo DH42 / L1, 2 bộ, 900.000 đồng
    BH->>K: Giữ 2 bộ, DH42 / L1, hạn 09:15
    K-->>BH: 09:01 GH42 thành công, giữ 2 bộ
    TT-->>BH: 09:05 E7, GD42 thu 900.000 đồng
    BH->>BH: Xác minh nguồn, khớp mã và chống lặp
    BH->>K: Chuyển GH42 sang phân bổ đơn đã trả tiền
    K-->>BH: Xác nhận bảo toàn phân bổ đến khi xuất
    Note over BH,K: Không giải phóng bằng bộ hẹn giờ giữ tạm 09:15
    TT-->>BH: 09:06 gửi lại E7
    BH->>BH: Nhận diện E7 đã xử lý, không cộng tiền lần hai
    BH->>K: Yêu cầu thực hiện đơn DH42 / L1
    K-->>BH: 10:00 PX42, thực xuất 2 bộ cho L1
    KH-->>BH: 11:00 xác nhận đã nhận đủ 2 bộ
    BH->>ERP: DH42 / L1 và căn cứ nghĩa vụ 900.000 đồng
    K-->>ERP: Số thực xuất PX42
    TT-->>ERP: Dữ liệu giao dịch GD42 để đối soát độc lập
    ERP->>ERP: 11:02 lập HD42 và PT42, đối trừ 900.000 đồng
    ERP-->>BH: Công nợ DH42 còn 0, kèm mã chứng từ
```

### Cách đọc đúng sơ đồ

1. **Thứ tự trên hình là quan hệ nghiệp vụ**, không mặc định mọi hệ thống xử lý tức thời. Bằng chứng gốc có thể đã tồn tại trước lúc một bên nhận được bản sao.
2. **09:06 chỉ có một khoản thu**. Hai lượt nhận E7 không tạo hai giao dịch GD42, không cộng thành 1.800.000 đồng và không tạo thêm PT42.
3. **10:00 là thực xuất, 11:00 là khách thực nhận**. Không ghi “khách đã nhận đủ” tại thời điểm chỉ mới có PX42.
4. **11:02 mới có kết quả công nợ từ ERP trong dữ liệu bài**. Trước đó bán hàng biết đã thu, nhưng không được nói ERP đã đối trừ khi chưa có chứng từ.
5. Dữ liệu từ cổng tới ERP giúp kế toán đối soát độc lập với bản sao tại bán hàng. Cách chuyển dữ liệu là API, bảng kê hay hàng đợi phải được chốt trong đặc tả tích hợp riêng.

## 6. Bảng nối mã và hợp đồng thông điệp tối thiểu

### Nối mã theo đối tượng, không nối theo số tiền

| Đối tượng | Mã trong bài | Quan hệ cần lưu |
|---|---|---|
| Khách và cơ hội | KH8, CH42 | CH42 thuộc KH8; DH42 được tạo từ CH42 |
| Đơn và dòng | DH42, L1 | L1 thuộc DH42, số lượng ban đầu 2 |
| Quyền giữ | GH42 | Giữ 2 bộ cho DH42 / L1, hạn ban đầu 09:15 |
| Thu tiền | GD42 | Thu 900.000 đồng cho DH42 |
| Sự kiện thu | E7 | Báo kết quả của GD42; hai lượt gửi vẫn cùng một sự kiện |
| Thực xuất | PX42 | Xuất 2 bộ cho DH42 / L1 |
| Chứng từ ERP | HD42, PT42 | Ghi nhận và đối trừ 900.000 đồng cho DH42; PT42 tham chiếu tiền GD42 |
| Trả và nhập lại | TR42, NK42 | Trả 1 bộ từ L1; NK42 là bằng chứng kho nhận và kiểm đạt |
| Điều chỉnh và hoàn | DC42, HT42 | Giảm nghĩa vụ và hoàn 450.000 đồng tương ứng TR42 |

Không lấy “cùng 900.000 đồng” làm khóa nối: nhiều đơn có thể cùng số tiền. Không lấy E7 làm mã đơn hay coi mã sự kiện là mã giao dịch. Nếu tích hợp còn dùng mã nội bộ khác, bảng ánh xạ phải giữ cả mã gốc và mã nội bộ để truy vết.

### Thông tin cần đặc tả trên thông điệp

| Nhóm thông tin | Cần nêu trong hợp đồng |
|---|---|
| Danh tính | Hệ thống nguồn, mã đối tượng nguồn, DH42 và L1 khi liên quan dòng hàng |
| Nghiệp vụ | Loại hành động/sự kiện, trạng thái kết quả, số lượng hoặc số tiền, đơn vị tính và tiền tệ |
| Chống lặp | Mã sự kiện ổn định như E7; quy tắc nhận diện cùng kết quả giao dịch GD42 |
| Thời gian | Thời điểm nghiệp vụ xảy ra và thời điểm bên nhận tiếp nhận, nếu nguồn cung cấp |
| Truy vết | Mã yêu cầu/liên kết, phiên bản hoặc quan hệ nhân quả nếu có, bằng chứng kiểm tra và lỗi |

Đề không cho toàn bộ các trường kỹ thuật này. Đây là danh mục BA cần thống nhất, không phải dữ liệu đã quan sát. Nếu thiếu thời điểm phát sinh tại nguồn, phải ghi “chưa xác định”, không lấy giờ nhận để thay thế mà không chú thích.

Với E7 gửi lại, bên nhận cần lưu nhận diện đã xử lý cùng kết quả nghiệp vụ một cách nhất quán. Nếu chỉ lưu cờ chống lặp rồi xử lý tiền thất bại, lần gửi lại có thể bị bỏ qua sai. Đặc tả nghiệm thu cần kiểm tra cả trường hợp hệ thống dừng giữa chừng, để kết quả thu cuối cùng vẫn được ghi đúng một lần.

## 7. Kiểm tra bằng trạng thái và các đại lượng bảo toàn

### Trạng thái tại ba mốc

Các nhãn dưới đây là mô tả nghiệp vụ, không áp đặt tên trạng thái trong phần mềm.

| Hệ thống | 09:06 | 11:02 | 15:30 |
|---|---|---|---|
| CRM | CH42 đã được chấp nhận, liên kết KH8 | Không có dữ kiện gốc về cập nhật CRM mới | Không có dữ kiện gốc về cập nhật CRM mới |
| Bán hàng | DH42 thu đủ; chưa xuất/giao; E7 chỉ tác động một lần | Đã xuất 2, khách nhận đủ 2; ERP xác nhận đối trừ xong | TR42 trả 1; bán ròng 1 bộ; đã có xác nhận hoàn HT42 |
| Kho | Vật lý 3, đang giữ/phân bổ 2, khả dụng 1 | Vật lý 1, đang giữ 0, khả dụng 1 | Vật lý đạt 2 sau NK42; đang giữ 0, khả dụng 2 |
| Cổng thanh toán | GD42 thu 900.000; không có khoản thu thứ hai | Thu 900.000, chưa có hoàn | Thu 900.000, hoàn HT42 450.000; tiền thu ròng 450.000 |
| ERP | Chưa có HD42/PT42 theo dữ kiện đề | HD42 phải thu 900.000, PT42 đối trừ 900.000; còn phải thu 0 | DC42 giảm nghĩa vụ 450.000 và hoàn đã được đối soát; công nợ còn 0 |

Không tự đổi CRM thành “đã giao” hay “đã hoàn” nếu đề không có bằng chứng đồng bộ. Có thể đề xuất hiển thị các trạng thái đó, nhưng phải ghi nguồn dữ liệu và độ trễ riêng.

### Các phép kiểm đơn giản

- Tại 09:06: `tồn vật lý 3 − giữ/phân bổ 2 = khả dụng 1`.
- Tại 11:02: `tồn vật lý 3 − thực xuất 2 = 1`; quyền giữ đã được tiêu thụ khi xuất, không còn trừ thêm 2.
- Tại 15:30: `tồn đạt 3 − xuất 2 + nhập lại đạt 1 = 2`.
- Nghĩa vụ bán ròng sau trả: `900.000 − 450.000 = 450.000 đồng`.
- Tiền thu ròng sau xác nhận hoàn: `900.000 − 450.000 = 450.000 đồng`.

Nếu dùng số dư khách hàng có dấu để kiểm tra toàn vòng đời, có thể đối chiếu:

```text
Phát sinh nghĩa vụ ban đầu                 +900.000
Đối trừ tiền đã thu                        -900.000
Giảm nghĩa vụ do trả hàng                  -450.000
Chi hoàn cho khách, tất toán số dư có      +450.000
Số dư cuối                                       0
```

Đây là bảng kiểm số dư nghiệp vụ, không phải hướng dẫn định khoản. Nếu ERP tách phải thu và khoản phải hoàn, khoản phải hoàn 450.000 đồng phải được tất toán tương ứng. Chỉ ghi DC42 mà chưa ghi nhận xử lý hoàn thì chưa đủ để kết luận toàn bộ quan hệ công nợ đã khép lại.

### Điểm kiểm soát của nhánh trả hàng

Trình tự tối thiểu là: bán hàng ghi TR42 → kho xác nhận NK42 và số thực nhận đạt → người có quyền, khác người đề nghị, duyệt hoàn → gửi yêu cầu HT42 → cổng xác nhận hoàn → kế toán đối soát độc lập và cập nhật chứng từ liên quan. Sơ đồ không cần giả định giờ duyệt khi đề chưa cung cấp.

Người bán không được tự ghi giao dịch cổng. Kho không được thay đổi giá hoàn. Kế toán kiểm tra độc lập nhưng không sửa giao dịch gốc để làm cho chênh lệch biến mất. Mỗi quyết định cần giữ mã tham chiếu và người thực hiện để truy vết.

## 8. Nhánh độc lập: nhận kết quả thu sau khi hàng đã hết

Nhánh này **bắt đầu lại từ 09:01**, không nối tiếp nhánh trả hàng ở trên:

- GH42 giữ 2 bộ cho DH42; không nhận được E7 trước hạn.
- 09:15 kho giải phóng quyền giữ.
- 09:16 toàn bộ hàng đã bán cho người khác.
- 09:18 mới nhận kết quả thu 900.000 đồng.
- Chính sách không cho bán âm và không chờ bổ sung hàng.

Giờ 09:18 là giờ nhận kết quả trong nhánh, không chứng minh giao dịch tiền vừa phát sinh lúc 09:18. Phải tra nguồn cổng để xác định giao dịch và trạng thái thực tế.

```mermaid
sequenceDiagram
    participant BH as Bán hàng
    participant K as Kho
    participant TT as Cổng thanh toán
    participant KT as Kế toán
    participant QL as Người duyệt
    participant KH as Khách hàng

    Note over BH,K: Nhánh độc lập, lặp lại từ 09:01
    K-->>BH: 09:15 GH42 hết hạn, đã giải phóng giữ
    Note over K: 09:16 hàng đã bán hết cho người khác
    TT-->>BH: 09:18 nhận kết quả thu 900.000 đồng
    BH->>BH: Giữ bằng chứng, chặn xuất hàng và đánh dấu ngoại lệ
    KT->>TT: Tra giao dịch, số tiền và kết quả cuối tại nguồn
    TT-->>KT: Kết quả xác minh giao dịch thu
    BH->>QL: Đề nghị hoàn đủ, mã riêng, kèm bằng chứng
    QL-->>BH: Quyết định duyệt, người duyệt khác người đề nghị
    BH->>TT: Gửi một yêu cầu hoàn đã duyệt
    BH-->>KH: Thông báo hết hàng và trạng thái hoàn thực tế
    Note over TT,KT: Theo dõi đến xác nhận hoàn cuối và đối soát
```

Trong thiết kế này, **kế toán** xác minh độc lập giao dịch tại cổng và đối soát với đơn; **bán hàng hoặc hỗ trợ khách hàng** thông báo cho khách theo kết quả đã xác minh. Không gửi lại lệnh thu để “thử”, không xuất âm và không hứa giao sau trái chính sách.

Thông báo mô phỏng cho khách phải phân biệt: đã xác nhận thu, không còn hàng để thực hiện, đang đề nghị/đang xử lý hoàn hay đã hoàn thành. Không nói “đã hoàn” khi mới gửi yêu cầu. Chỉ kết luận tiền ròng bằng 0 khi có xác nhận hoàn đủ 900.000 đồng. Nếu cổng còn chờ, giữ một dòng ngoại lệ để theo dõi; không tạo yêu cầu hoàn mới chỉ vì CRM hoặc bán hàng hiển thị khác cổng.

## 9. Tiêu chí nghiệm thu rút ra từ sơ đồ

| Tình huống kiểm tra | Kết quả mong đợi | Bằng chứng để kiểm |
|---|---|---|
| Kho nhận yêu cầu giữ 2 khi có 3 bộ đạt | Giữ đúng 2; khả dụng còn 1 | GH42, biến động giữ và thời hạn |
| Nhận E7 lần đầu và lần gửi lại | Ghi nhận tổng thu 900.000, chỉ một tác động nghiệp vụ | Nhật ký hai lượt nhận, một kết quả GD42 và một đối trừ PT42 |
| Thu hợp lệ trước hạn giữ | Phân bổ được bảo toàn để xuất lúc 10:00 theo giả định đã chốt | Xác nhận chuyển phân bổ; không có giải phóng sai lúc 09:15 |
| Chỉ có PX42 lúc 10:00 | Ghi đã xuất, chưa ghi khách đã nhận đủ | Phiếu xuất và trạng thái giao tách biệt |
| Có xác nhận khách lúc 11:00 và chứng từ lúc 11:02 | Giao đủ 2; ERP đối trừ 900.000, còn phải thu 0 | Xác nhận khách, HD42, PT42, liên kết GD42 |
| Trả 1 bộ đạt và hoàn thành HT42 | Tồn đạt 2, bán ròng 1, thu ròng 450.000, công nợ 0 | TR42, NK42, DC42, HT42 và đối soát |
| Người đề nghị tự duyệt yêu cầu hoàn | Bị từ chối, không phát sinh lệnh hoàn | Người tạo, người duyệt và nhật ký quyền |
| Nhận thu muộn sau hết hàng | Không xuất hàng; xác minh và theo dõi hoàn đủ theo quy trình | Lịch sử GH42, kết quả cổng, mã hoàn riêng và trạng thái cuối |

Khi đo hiệu quả tích hợp, có thể theo dõi thời gian từ xác nhận nguồn đến lúc bên nhận cập nhật, số ngoại lệ chưa khép lại và số lần tác động lặp bị ngăn. Phải giữ riêng thời gian chờ nghiệp vụ với độ trễ truyền dữ liệu; đề hiện tại chưa đủ dữ liệu để tính đầy đủ các chỉ số này.

## 10. Bài thực hành

### Đề bài

Dùng dữ liệu ở phần 3, không thay mã, thời điểm hoặc số tiền:

1. Tự vẽ lại sơ đồ từ CH42 đến HD42/PT42. Mỗi bước phải có bên gửi, bên nhận, mã nối và điều kiện được chuyển tiếp.
2. Ghi trạng thái kho, tiền và công nợ tại 09:06 và 11:02. Đánh dấu những điều CRM chưa có bằng chứng để kết luận.
3. Thêm nhánh TR42/NK42/DC42/HT42 và kiểm tra số dư cuối 15:30. Thể hiện người duyệt hoàn khác người đề nghị.
4. Vẽ riêng nhánh nhận thu muộn ở phần 8. Ghi rõ ai xác minh tiền, ai thông báo cho khách và bằng chứng nào mới cho phép đóng ngoại lệ.

Nộp một sơ đồ luồng chính, một sơ đồ nhánh muộn, bảng nối mã và bảng trạng thái. Các sơ đồ trong bài là gợi ý; hãy tự làm trước khi xem phần tự đối chiếu.

### Tự đối chiếu

- Luồng chính phải phân biệt: tạo đơn → kho xác nhận giữ → cổng xác nhận thu → bảo toàn phân bổ theo giả định → thực xuất → khách xác nhận nhận → ERP ghi nhận và đối trừ.
- 09:06 có 3 bộ vật lý, 2 giữ/phân bổ, 1 khả dụng và một khoản thu 900.000 đồng. E7 nhận hai lần không làm tăng thu.
- 11:02 còn 1 bộ, không còn giữ, khách đã nhận 2 và số phải thu sau đối trừ là 0.
- 15:30 tồn đạt 2, bán ròng 1 bộ, tiền thu ròng 450.000 đồng, công nợ 0 sau khi đã xử lý điều chỉnh và hoàn tương ứng.
- Nhánh muộn không xuất hàng và không chờ nhập thêm. Kế toán xác minh cổng; bán hàng/hỗ trợ thông báo đúng trạng thái. Có đề nghị hoàn riêng được duyệt hợp lệ; chỉ đóng khi xác nhận hoàn đủ và đối soát xong.
- Nếu một hệ thống báo “đã hoàn” trong khi cổng còn chờ, bài làm phải giữ ngoại lệ và tra mã hoàn tại nguồn, không phát sinh lệnh thứ hai.

## 11. Checklist trước khi bàn giao đặc tả

- [ ] Mỗi mũi tên nêu hành động hoặc sự kiện cụ thể, không chỉ ghi “đồng bộ”.
- [ ] Yêu cầu giữ, kết quả giữ, thực xuất và khách thực nhận là các mốc khác nhau.
- [ ] Đã nêu cách bảo toàn phân bổ khi thu trước hạn, tránh giữ hết hạn trước lúc xuất.
- [ ] Mã đơn, dòng, quyền giữ, giao dịch, sự kiện và chứng từ không bị dùng lẫn.
- [ ] Có quy tắc chống lặp E7 và kiểm tra xử lý dở dang.
- [ ] Trạng thái được xác nhận bằng đúng nguồn; chưa biết thì ghi chưa biết.
- [ ] Số lượng, tiền thu ròng và công nợ khớp tại từng mốc.
- [ ] Nhánh muộn không nối nhầm với nhánh hoàn trả 450.000 đồng.
- [ ] Hoàn tiền có phân tách người đề nghị, người duyệt và người đối soát.

Một sơ đồ trình tự tốt không chỉ kể lại đường đi thuận lợi. Nó làm rõ thời điểm một hệ thống được phép tin vào kết quả của hệ thống khác, và chỉ ra phải làm gì khi hàng, tiền và chứng từ không đi cùng nhịp.
