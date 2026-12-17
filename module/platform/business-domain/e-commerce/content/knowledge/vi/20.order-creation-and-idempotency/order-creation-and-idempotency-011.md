# Thực hành đối chiếu hai yêu cầu trùng với một lần giữ tồn và một lần trừ mã

> **Trọng tâm bài học:** Dựng bằng chứng nối hai bản gửi của cùng lần xác nhận với một đơn, lượng giữ theo từng dòng và một quyền dùng mã. **Nguyên tắc cốt lõi:** Kiểm riêng tác động đơn, tồn, ưu đãi và tiền theo đúng nguồn cùng thời điểm; một mã đơn hoặc số dư cuối đúng chưa chứng minh không có tác động trùng.

## Mục tiêu học tập

- Phân loại danh tính lần xác nhận, bản truyền, đơn, quyền giữ tồn và quyền dùng mã trong một hồ sơ đối chiếu.
- Tính lượng giữ, tồn khả dụng, hạn mức mã và nghĩa vụ tiền sau hai bản gửi có cùng dữ kiện.
- Phát hiện giữ hoặc trừ lượt mã hai lần kể cả khi chỉ có một đơn và tổng tiền vẫn đúng.
- Đặc tả kết quả cho phát lại, xung đột nội dung, mua thêm và kết quả tác động chưa rõ.
- Lập bảng bằng chứng và tiêu chí nghiệm thu bảo toàn hàng, quyền ưu đãi, tiền cùng lịch sử của từng quyết định.

## 1. Đích thực hành: chứng minh tác động, không chỉ đếm đơn

Một khách bấm xác nhận mua, trình duyệt gửi yêu cầu nhưng không nhận được phản hồi. Khách bấm lại. Cửa hàng nhìn thấy hai bản gửi có nội dung giống nhau. Nếu màn hình cuối chỉ hiện một mã đơn, ta vẫn chưa biết hệ thống có giữ hàng hai lần, sử dụng mã hai lần hoặc khởi tạo hai lần thanh toán hay không.

Bài thực hành này yêu cầu dựng bằng chứng để trả lời đồng thời bốn câu hỏi:

- Hai bản gửi có thật sự thuộc **cùng một lần xác nhận mua** hay chỉ giống nhau về hàng hóa?
- Có đúng một đơn được chấp nhận cho lần xác nhận đó không?
- Có đúng một quyền giữ hàng đang có hiệu lực cho số lượng đã chấp nhận không?
- Có đúng một lượt dùng mã bị chiếm dụng hoặc đã sử dụng, thay vì hai lần tác động lên hạn mức?

Đích bàn giao là bộ đối chiếu giữa bản xác nhận, kết quả đặt hàng, sổ giữ tồn và sổ quyền dùng mã. Bảng nhật ký tiếp nhận chỉ giải thích hệ thống đã thấy gì; nó không tự chứng minh hàng và quyền lợi đã thay đổi bao nhiêu.

Bài học dùng số liệu giả định, đơn vị tiền là đồng Việt Nam, không có thuế hoặc phụ phí ngoài những khoản nêu rõ. Các quy tắc giữ hàng, dùng mã và hoàn trả là chính sách của tình huống, không phải mặc định chung cho mọi nền tảng.

## 2. Bộ dữ kiện của ca chính

### 2.1. Giỏ hàng đã được khách xác nhận

Khách `C-911` đang mua trên cửa hàng `SHOP-A`. Bản xác nhận mua `CV-7` có hai dòng:

| Dòng | Hàng và biến thể | Số lượng | Đơn giá đã xác nhận | Thành tiền trước mã |
| :--- | :--- | ---: | ---: | ---: |
| L1 | Áo xanh, cỡ M, SKU-A | 2 | 300.000 | 600.000 |
| L2 | Bình màu trắng, SKU-B | 1 | 200.000 | 200.000 |
| Tổng hàng | | 3 | | 800.000 |

Mã `SAVE80` giảm cố định 80.000 đồng trên tiền hàng đủ điều kiện. Cả hai dòng đều đủ điều kiện. Phí giao cho toàn đơn là 30.000 đồng và không được giảm bởi mã này.

Quy tắc phân bổ đã chốt của ca:

| Dòng | Cơ sở phân bổ | Giảm cấp đơn phân bổ | Tiền hàng sau giảm | Tiền thực trả mỗi đơn vị |
| :--- | ---: | ---: | ---: | ---: |
| L1 | 600.000 / 800.000 | 60.000 | 540.000 | 270.000 |
| L2 | 200.000 / 800.000 | 20.000 | 180.000 | 180.000 |
| Tổng | | 80.000 | 720.000 | |

Tổng khách phải trả là `720.000 + 30.000 = 750.000` đồng. Hai bản gửi của ca chính đều mang đúng bản xác nhận này, cùng địa chỉ giao đã xác nhận và cùng lựa chọn thanh toán trả trước.

Không đọc lại giỏ đang chỉnh sửa để thay cho `CV-7`. Việc khách mở một giỏ khác hoặc sửa giỏ cho lần mua sau không tự sửa cam kết của đơn được chấp nhận từ `CV-7`.

### 2.2. Tồn kho và quyền dùng mã trước lần xác nhận

Tại thời điểm xét quyền của ca chính, số liệu dành cho kênh bán như sau:

| Đối tượng | Dữ liệu ban đầu | Quy tắc của ca |
| :--- | :--- | :--- |
| SKU-A | Khả dụng bán 10 chiếc | Cần giữ 2 chiếc cho L1 |
| SKU-B | Khả dụng bán 1 chiếc | Cần giữ 1 chiếc cho L2; đây là chiếc cuối |
| SAVE80, hạn mức chung | Còn 1 lượt có thể cấp | Một đơn được chấp nhận dùng 1 lượt, không tính theo số dòng |
| C-911 với SAVE80 | Còn 1 lượt có thể cấp | Không được cấp lần thứ hai cho cùng khách trong chương trình |

Hai hạn mức chung và theo khách là hai điều kiện của **cùng một quyền dùng mã**, không phải hai quyền giảm giá độc lập. Khi quyền `V-911` được cấp, cả hai hạn mức cùng phản ánh một lượt đã bị chiếm dụng; không được cộng chúng rồi kết luận có hai lần dùng mã.

“Tồn khả dụng bán” ở đây là phần còn có thể cấp cho các yêu cầu mới. Giữ hàng làm giảm khả dụng nhưng chưa làm giảm số lượng vật lý trong kho. Chưa có xuất hàng trong ca chính.

### 2.3. Chính sách chấp nhận và thanh toán

Cửa hàng áp dụng các giả định sau:

1. Đơn có thể được chấp nhận ở trạng thái chờ thanh toán. Chấp nhận đơn không đồng nghĩa đã thu tiền.
2. Để công bố đã chấp nhận, phải có kết quả đặt hàng truy lại được, đúng bản xác nhận, quyền giữ đủ hàng và quyền dùng mã có hiệu lực cho chính lần mua đó.
3. Một lần xác nhận được chấp nhận tạo đúng một đơn nghiệp vụ; các bản gửi lại không tạo ý định mua mới.
4. Quyền giữ hàng và quyền dùng mã có hạn theo chính sách đã công bố. Hết hạn được xử lý bằng nghiệp vụ hết hiệu lực riêng, không dựa vào việc trình duyệt có nhận phản hồi hay không.
5. Sau chấp nhận, khách được dẫn tới đúng một luồng thanh toán cho nghĩa vụ 750.000 đồng. Nếu phải thử lại thanh toán sau một thất bại đã xác định, đó là lần thử thuộc cùng nghĩa vụ, không phải một đơn mới.
6. Khi trả một phần trong nhánh hậu mãi của bài, dùng phân bổ giá đã chốt. Phí giao không hoàn; phần khách giữ không bị xét lại ưu đãi. Lượt mã không được phục hồi chỉ vì trả một phần.

Điều kiện thanh toán này được chọn để tập trung vào tạo đơn, tồn và mã. Một cửa hàng chỉ chấp nhận sau khi thu tiền phải viết cửa chấp nhận khác, nhưng vẫn phải đối chiếu riêng tác động của các bản gửi lại.

### 2.4. Hai bản gửi cần đối chiếu

| Thuộc tính | Bản gửi R-1 | Bản gửi R-2 |
| :--- | :--- | :--- |
| Lần xác nhận mua | PI-911 | PI-911 |
| Khóa chống trùng | K-911 | K-911 |
| Phạm vi | SHOP-A, C-911 | SHOP-A, C-911 |
| Bản xác nhận | CV-7 | CV-7 |
| Dòng và số lượng | L1 × 2; L2 × 1 | L1 × 2; L2 × 1 |
| Mã và số tiền khách xác nhận | SAVE80; 750.000 | SAVE80; 750.000 |
| Lý do có bản gửi | Lần truyền đầu | Khách gửi lại do chưa thấy kết quả |
| Mã tiếp nhận kỹ thuật | RX-101 | RX-102 |

`RX-101` và `RX-102` khác nhau vì có hai lần tiếp nhận. Điều đó không được biến thành hai lần mua. Ngược lại, hai giỏ giống nhau cũng không đủ để kết luận trùng nếu khách đã chủ động xác nhận mua lần thứ hai bằng một danh tính mới.

## 3. Đề thực hành: tự lập hồ sơ trước khi xem lời giải

### 3.1. Nhật ký quan sát ban đầu

Nhóm vận hành cung cấp các quan sát sau, chưa có bảng đối chiếu kết luận:

| Mốc | Quan sát |
| :--- | :--- |
| E01 | RX-101 được tiếp nhận với PI-911, K-911, CV-7 |
| E02 | Dịch vụ giữ hàng trả tham chiếu H-911 cho L1 × 2 và L2 × 1 |
| E03 | Dịch vụ mã trả tham chiếu V-911 cho SAVE80 của C-911 |
| E04 | Đơn O-911 được chấp nhận, gắn PI-911 và CV-7, tổng 750.000 |
| E05 | Phản hồi cho RX-101 bị mất trước khi trình duyệt hiển thị |
| E06 | RX-102 được tiếp nhận với cùng PI-911, K-911, CV-7 |
| E07 | Màn hình nhận kết quả đơn O-911, chờ thanh toán |

Nhật ký chưa cho biết E06 có kích hoạt thêm giữ hàng hoặc dùng mã hay không. Không tự suy “chắc chắn không” chỉ vì E07 vẫn hiện O-911.

### 3.2. Các đầu ra phải bàn giao

Hãy lập đủ sáu phần:

1. **Bảng phân loại danh tính:** đâu là lần xác nhận, lần truyền, đơn, quyền giữ hàng và quyền dùng mã; giải thích vì sao hai bản gửi được coi là cùng một lần mua.
2. **Bảng tác động mong đợi:** số đơn được chấp nhận; lượng giữ theo SKU; số quyền mã hiệu lực; hạn mức còn lại; số tiền và số luồng thanh toán.
3. **Bảng nối nguồn:** từ từng quan sát đến PI-911, O-911, H-911, V-911 và từng dòng; không chỉ so tổng toàn hệ thống.
4. **Bộ phương trình đối chiếu:** tồn, mã, tiền và số đơn; có cả điều kiện không vượt lượng khả dụng.
5. **Kết quả cho ba biến thể độc lập:** bản gửi lại đến trong lúc đang xử lý; cùng khóa nhưng đổi số lượng; khách chủ động mua thêm một lần mới.
6. **Tiêu chí nghiệm thu:** kết quả trả cho khách và tác động từng sổ trong trường hợp phản hồi bị mất, nhận đồng thời, nhận muộn và nhận trùng thông báo.

Khi bằng chứng thiếu, ghi “chưa đủ căn cứ” và nêu bản ghi cần có. Không dựng một mã tham chiếu giả rồi báo đối chiếu đạt.

## 4. Lời giải: tách năm loại danh tính trước khi cộng số

### 4.1. Mô hình liên kết nghiệp vụ

Bộ quan hệ cần chứng minh trong ca chính là:

```mermaid
flowchart TD
    S["Phạm vi SHOP-A và C-911"] --> P["Lần xác nhận PI-911"]
    R1["Bản truyền RX-101"] --> P
    R2["Bản truyền RX-102"] --> P
    P --> K["Khóa K-911"]
    P --> C["Bản xác nhận CV-7"]
    P --> O["Một kết quả chấp nhận O-911"]
    O --> H["Một quyền giữ H-911"]
    H --> A["L1: SKU-A giữ 2 chiếc"]
    H --> B["L2: SKU-B giữ 1 chiếc"]
    O --> V["Một quyền SAVE80: V-911"]
    V --> G["Hạn mức chung phản ánh 1 lượt"]
    V --> U["Hạn mức C-911 phản ánh cùng lượt"]
    O --> T["Một nghĩa vụ tiền 750.000 đồng"]
```

Một `H-911` có hai thành phần giữ hàng. Vì vậy, “một lần giữ tồn” trong yêu cầu nghiệp vụ không có nghĩa chỉ được có một dòng dữ liệu. Đúng là **một tập tác động giữ hàng có hiệu lực**, với lượng theo từng SKU đúng đơn đã chấp nhận. Hai bản ghi thành phần L1 và L2 không phải giữ trùng; hai quyền cùng giữ lại L2 cho cùng PI-911 mới đáng nghi.

Tương tự, một quyền mã có thể có nhiều bản ghi lịch sử: được đề nghị, được cấp, chuyển sang đã dùng và được đối chiếu. Không đếm số sự kiện rồi gọi đó là số lượt bị trừ. Phải xác định sự kiện nào tạo thêm chiếm dụng hạn mức và sự kiện nào chỉ đổi trạng thái của cùng quyền.

### 4.2. Vì sao R-1 và R-2 là hai lần truyền của cùng ý định?

Cần kết hợp ít nhất bốn bằng chứng:

- Cùng danh tính PI-911 được phát sinh cho một hành động xác nhận mua.
- Cùng khóa K-911 trong đúng phạm vi cửa hàng và chủ thể được phép.
- Cùng nội dung có ý nghĩa của CV-7, gồm biến thể, lượng, địa chỉ, cách giao, mã và điều kiện tiền đã xác nhận.
- Không có hành động xác nhận mua mới hoặc sự đồng ý với một đề nghị mới giữa hai bản gửi.

Sự kiện khách bấm hai lần chỉ giải thích cách hai bản gửi xuất hiện. Quy tắc xử lý không nên phụ thuộc vào việc hệ thống đoán được người dùng bấm lại hay mạng tự gửi lại. Hợp đồng nhận diện phải có hiệu lực cả khi không biết nguyên nhân truyền lặp.

Khóa không thay thế phân quyền. Người khác biết K-911 không được đọc hoặc điều khiển O-911. Khi phát lại kết quả, vẫn phải kiểm tra quyền với phạm vi SHOP-A, C-911 và đơn liên quan.

### 4.3. Kết quả đặt hàng và trạng thái hiện tại

Kết quả tạo đơn của PI-911 là “đã chấp nhận O-911 theo CV-7, tổng gốc 750.000”. Kết quả đó phải truy lại được sau khi phản hồi đầu bị mất.

Trạng thái hiện tại của O-911 có thể thay đổi về sau: đã thanh toán, giao một phần, hủy hoặc trả một phần. Khi khách hỏi lại bằng K-911, hệ thống không được tạo O-912 vì O-911 đã đi qua một trạng thái khác. Phản hồi có thể kèm trạng thái hiện tại, nhưng phải tách nó khỏi kết luận gốc về lần xác nhận mua.

## 5. Lời giải: bảng tác động chuẩn và phương trình đối chiếu

### 5.1. Đơn và quyền giữ hàng

| Chỉ tiêu trong phạm vi PI-911 | Trước xử lý | Sau R-1 được chấp nhận | Sau R-2 phát lại kết quả |
| :--- | ---: | ---: | ---: |
| Số đơn được chấp nhận | 0 | 1 | 1 |
| Lượng SKU-A giữ có hiệu lực | 0 | 2 | 2 |
| Lượng SKU-B giữ có hiệu lực | 0 | 1 | 1 |
| Khả dụng SKU-A trong phạm vi kho của ca | 10 | 8 | 8 |
| Khả dụng SKU-B trong phạm vi kho của ca | 1 | 0 | 0 |

Phương trình tại mốc chưa xuất hàng và không có giao dịch độc lập khác:

```text
Khả dụng_A_sau = 10 - 2 = 8
Khả dụng_B_sau = 1 - 1 = 0

Giữ_hiệu_lực(PI-911, L1) = 2
Giữ_hiệu_lực(PI-911, L2) = 1
Số_đơn_chấp_nhận(PI-911) = 1

Tác_động_mới_lên_đơn_hàng_mã_tiền_của_R-2 = 0
```

Không dùng tổng khả dụng ở hai thời điểm để suy lượng giữ trùng nếu trong khoảng đó có đơn khác, nhập kho, điều chỉnh hoặc xuất hàng. Khi có tác động độc lập, phải phân rã theo chứng từ nguồn trước khi cộng. Bảng trên chỉ đúng vì ca chính đã khóa phạm vi và giả định rõ các biến động liên quan.

Có hai bất biến khác nhau:

- **Theo lần mua:** cùng PI-911 không có hai tập quyền cùng giữ lại lượng L1, L2.
- **Theo kho:** tổng quyền giữ có hiệu lực của mọi lần mua không vượt nguồn hàng được phép cấp tại cùng mốc quyết định.

Chỉ kiểm một trong hai vẫn có thể bỏ lọt lỗi. Ví dụ PI-911 đúng lượng nhưng PI-912 cũng giữ chiếc SKU-B cuối thì vẫn vi phạm ở cấp kho.

### 5.2. Quyền dùng mã

Giả sử sổ mã thể hiện hai giai đoạn của V-911:

| Mốc nghiệp vụ | Đang chiếm dụng chờ chấp nhận | Đã dùng theo đơn được chấp nhận | Hạn mức chung còn cấp được |
| :--- | ---: | ---: | ---: |
| Trước cấp quyền | 0 | 0 | 1 |
| Cấp V-911 trong lúc xử lý | 1 | 0 | 0 |
| Chấp nhận O-911, hoàn tất V-911 | 0 | 1 | 0 |
| Nhận R-2 cùng nội dung | 0 | 1 | 0 |

Đổi V-911 từ chiếm dụng chờ sang đã dùng không trừ thêm một lượt. Trong mô hình ca, đây là hai trạng thái loại trừ của cùng quyền, không phải hai khoản được cộng vào số đã dùng. Tại các mốc từ khi V-911 đã được cấp đến sau chấp nhận, khi chưa có nghiệp vụ giải phóng quyền, ta có:

```text
Quyền_mã_hiệu_lực(PI-911, SAVE80) = 1
Đang_chiếm_dụng + Đã_dùng = 1
Hạn_mức_còn_cấp = 1 - Đang_chiếm_dụng - Đã_dùng = 0
Lượt_mới_do_R-2 = 0
```

Thực hiện kiểm tra tương tự với hạn mức theo C-911. Một quyền được ghi nhận ở cả sổ chung và sổ khách vẫn là một lần sử dụng. Hai sổ phải cùng truy về V-911; không chấp nhận sổ chung trừ một nhưng sổ khách trừ hai, hoặc ngược lại.

Nếu giải pháp không có giai đoạn chiếm dụng tách riêng, hồ sơ phân tích vẫn cần nêu thời điểm quyền được đảm bảo và cách tránh cấp cùng lượt cuối cho người khác. Tên trạng thái hoặc cấu trúc lưu trữ có thể khác, nhưng số quyền và lượng tác động không được mơ hồ.

### 5.3. Tiền và ưu đãi không bị tính lại khi gửi lại

| Chỉ tiêu | Giá trị sau chấp nhận | Tác động của R-2 |
| :--- | ---: | :--- |
| Tiền hàng trước mã | 800.000 | Không đổi |
| Giảm L1 / L2 | 60.000 / 20.000 | Không phân bổ thêm |
| Tiền hàng sau mã | 720.000 | Không đổi |
| Phí giao | 30.000 | Không thu thêm |
| Nghĩa vụ thanh toán | 750.000 | Không tạo nghĩa vụ thứ hai |
| Tiền đã thu tại mốc E07 | 0 | Không được suy là đã thu |

Nếu dẫn khách sang thanh toán, R-2 phải quay lại nghĩa vụ của O-911. Không được cộng thêm 80.000 giảm giá vì “mã được áp dụng lại”, và không được tước 80.000 đã chốt vì hạn mức hiện tại bằng 0. Hạn mức bằng 0 trong ca chính chính là kết quả quyền đã thuộc O-911, không phải bằng chứng để từ chối phát lại kết quả O-911.

## 6. Ví dụ hoàn chỉnh: đối chiếu O-911 từ tiếp nhận đến từng quyền

Đầu vào là CV-7 gồm hai áo và một bình, mã SAVE80 giảm 80.000 đồng, phí giao 30.000 đồng cùng hai bản truyền RX-101, RX-102 của PI-911 đã nêu ở đề. RX-101 có kết quả chấp nhận nhưng mất phản hồi; RX-102 phải nhận lại O-911 mà không tạo thêm quyền. Bộ bảng dưới đây là sản phẩm đối chiếu tại E07: một đơn chờ thanh toán 750.000 đồng, giữ A × 2 và B × 1, một lượt mã, chưa thu tiền. Các nhánh sai lệch cho biết phải kết luận và xử lý gì khi màn hình vẫn có vẻ đúng.

### 6.1. Bộ bằng chứng đạt cho ca chính

Có thể bàn giao các bản chiếu nghiệp vụ sau. Đây là biểu diễn để thống nhất ý nghĩa, không áp đặt tên bảng kỹ thuật.

| Sổ / đối tượng | Khóa đối chiếu | Nội dung được xác nhận |
| :--- | :--- | :--- |
| Tiếp nhận | RX-101 → PI-911 | Bản đầu, CV-7 |
| Tiếp nhận | RX-102 → PI-911 | Bản gửi lại, CV-7; không tạo lần mua mới |
| Kết quả lần xác nhận | PI-911 → O-911 | Đã chấp nhận; kết quả có thể truy lại |
| Đơn | O-911 → CV-7 | L1 × 2, L2 × 1, phải trả 750.000 |
| Giữ tồn | H-911 → PI-911, O-911 | Một quyền với L1 × 2 và L2 × 1 đang có hiệu lực |
| Quyền mã | V-911 → PI-911, O-911 | Một lượt SAVE80; trạng thái đã dùng |
| Liên kết thanh toán | Nghĩa vụ PAY-911 → O-911 | Phải trả 750.000; chưa có khoản thu thành công tại E07 |
| Phản hồi | RX-101, RX-102 → cùng O-911 | Bản đầu mất; bản sau nhận được, không đổi tác động |

Với bằng chứng này, ta có thể truy hai chiều:

- Từ RX-102 hỏi có phát sinh gì mới, lần về cùng PI-911 rồi kiểm H-911 và V-911.
- Từ một đơn vị SKU-B đang bị giữ, lần về H-911, L2, O-911 và CV-7; không chỉ nhìn số dư kho.

### 6.2. Một mã đơn nhưng giữ hàng hai lần

Giả sử màn hình vẫn chỉ có O-911, nhưng sổ giữ ghi:

| Tham chiếu | Nguồn | SKU-A | SKU-B | Hiệu lực |
| :--- | :--- | ---: | ---: | :--- |
| H-911-A | RX-101, PI-911 | 2 | 1 | Đang giữ |
| H-911-B | RX-102, PI-911 | 2 | 1 | Đang giữ |

Kết luận là **không đạt**, dù số đơn bằng một. Tổng giữ của PI-911 là SKU-A × 4, SKU-B × 2; trong khi nhu cầu chỉ là 2 và 1. SKU-B còn vi phạm nguồn hàng cuối của ca.

Không sửa bằng cách ẩn H-911-B khỏi báo cáo hoặc chỉ đổi số khả dụng thành 0. Phải xác minh quyền nào có hiệu lực, quyền nào là tác động thừa, liên kết phần giải phóng với đúng quyền thừa và đối chiếu lại mọi công việc đã phát sinh từ đó. Không giải phóng H-911-A hợp lệ chỉ vì cùng mã đơn.

### 6.3. Giữ đúng một lần nhưng trừ mã hai lần

Giả sử H-911 đúng lượng nhưng sổ mã có V-911-A và V-911-B đều “đã dùng”, cùng PI-911. Khi đó đơn có thể được giảm đúng 80.000 nhưng hạn mức đã bị trừ hai lần.

Kết luận vẫn là **không đạt**. Sai lệch quyền lợi có thể không xuất hiện trong tổng đơn. Nó làm sai lượt dùng còn lại, điều kiện mua sau hoặc thống kê hiệu quả chương trình.

Đầu ra xử lý cần nêu rõ:

1. Quyền mã nào được O-911 sử dụng theo quyết định có hiệu lực.
2. Quyền nào là tác động thừa của bản truyền lại.
3. Việc hoàn trả hạn mức thừa liên kết với quyền nào, có làm thay đổi giảm giá O-911 hay không.
4. Các sổ chung và theo khách sau điều chỉnh có còn nhất quán không.

Trong ca này, sửa tác động thừa không phải thu hồi ưu đãi hợp lệ của O-911. Không tăng giá đơn từ 750.000 lên 830.000 chỉ để làm số quyền trừ khớp với một báo cáo sai.

### 6.4. Có cấp rồi có giải phóng: đếm lịch sử hay đếm hiệu lực?

Một lịch sử có thể ghi đề nghị giữ, xác nhận giữ, gia hạn và hết hiệu lực. Số dòng lịch sử lớn hơn một chưa đủ để kết luận giữ trùng.

Cần giữ cả hai góc nhìn:

- **Lũy kế tác động:** từng cấp, giải phóng, chuyển sang xuất có nguồn và lượng gì.
- **Số dư hiệu lực:** tại mốc đang kiểm, quyền còn giữ bao nhiêu.

Một tác động giữ trùng đã được giải phóng có thể làm số dư cuối đúng nhưng vẫn là lỗi cần ghi nhận nếu từng chặn khách khác hoặc tạo công việc sai. Vì vậy, nghiệm thu không chỉ kiểm ảnh chụp cuối; cần kiểm cả các mốc cạnh tranh quan trọng.

### 6.5. Bốn lựa chọn thiết kế và lý do

1. **Dùng PI-911 cùng phạm vi và CV-7 làm trục nối nguồn:** RX-101, RX-102 là dấu vết truyền chứ không phải hai nhu cầu. Cách nối này giữ kết quả O-911 khi mất phản hồi, nhưng vẫn nhận ra khóa cũ mang số lượng mới là xung đột.
2. **Đối chiếu giữ theo dòng, SKU và mốc hiệu lực:** H-911 có hai thành phần hợp lệ, không phải hai lần giữ. Cộng đúng lượng theo phần nguồn mới phát hiện H-911-A và H-911-B cùng giữ lại bình cuối; chỉ đếm tên quyền hoặc số dòng sẽ kết luận sai.
3. **Theo dõi một quyền mã qua hai trạng thái và hai hạn mức:** V-911 chờ rồi đã dùng vẫn chỉ chiếm một lượt. Sổ chung và sổ khách là hai điều kiện cần đồng nhất, không phải hai lần giảm; nhờ vậy sửa quyền thừa không làm mất ưu đãi 80.000 hợp lệ của đơn.
4. **Tách nghĩa vụ tiền khỏi khoản thu và lịch sử khỏi số dư:** ở E07 chưa thu tiền dù đã chấp nhận 750.000. Kiểm các mốc trước/sau phát lại giúp thấy tác động thừa từng xảy ra; nhánh hậu mãi ở mục 9 tiếp tục từ khoản thu thật thay vì suy tiền từ nhãn đơn.

Khi thiếu kết quả từ sổ giữ hoặc sổ mã, đầu ra không được tự điền “0 tác động mới”. Ghi rõ đối tượng chưa xác minh, bằng chứng cần truy lại, người hoặc luồng chịu trách nhiệm và phần chưa được phép thực hiện lại. Đây là nhánh ngoại lệ của chính bộ bàn giao, không phải lý do cấp một quyền mới rồi hy vọng đối soát sau.

## 7. Hai bản gửi đồng thời và kết quả chưa rõ

### 7.1. Không dùng kiểm tra rồi bỏ trống khoảng quyết định

Hai bản có thể cùng đến trước khi một bản có kết quả. Yêu cầu nghiệp vụ là có một điểm phân xử cho danh tính PI-911 trong phạm vi tương ứng. Một bản được nhận quyền xử lý; bản còn lại nhận trạng thái đang xử lý hoặc được dẫn tới kết quả đã chốt khi có.

Không chấp nhận lập luận: “Cả hai cùng kiểm tra chưa thấy đơn nên cả hai được tạo.” Kiểm tra tồn tại và quyết định chấp nhận phải tạo được kết quả nhất quán trước cạnh tranh, dù đội kỹ thuật chọn cách triển khai nào.

Người phân tích cần đặc tả kết quả quan sát được, không tự biến bài thành hướng dẫn chọn khóa cơ sở dữ liệu:

| Tình trạng tại lúc nhận bản gửi lại | Kết quả khách có thể nhận | Tác động mới cho cùng PI-911 |
| :--- | :--- | :--- |
| Chưa có chủ thể xử lý và chưa chốt kết quả | Tiếp nhận vào cùng lần xác nhận | Chỉ một luồng được quyền tiến tới tác động |
| Đang xử lý, chưa kết luận | Đang xử lý; có mã theo dõi và cách tra lại | Không cấp thêm quyền giữ hoặc lượt mã độc lập |
| Đã chấp nhận | Trả O-911 và dữ kiện kết quả gốc | Không tạo thêm tác động |
| Đã từ chối có căn cứ | Trả kết luận từ chối của lần đó | Không tự thử như một lần mua mới |
| Bằng chứng dở dang hoặc mâu thuẫn | Đang xác minh; không hứa thành công/thất bại sai | Chặn tái thực hiện phần chưa rõ cho tới khi xác định |

### 7.2. Mất phản hồi từ sổ giữ hoặc sổ mã

Nếu lệnh cấp H-911 đã gửi mà phản hồi không về, “chưa nhận xác nhận” không đồng nghĩa “chưa giữ”. Tương tự, không nhận được V-911 không chứng minh lượt mã chưa bị chiếm dụng.

Bản gửi lại phải đi vào cơ chế xác minh theo cùng danh tính tác động đã có. Không cấp H-912 hoặc V-912 chỉ để đi tiếp nhanh hơn. Cần phân biệt:

- Tác động chắc chắn chưa được thực hiện.
- Tác động chắc chắn đã thực hiện, có kết quả có thể truy lại.
- Tác động chưa rõ, đang cần truy vấn hoặc đối soát có thẩm quyền.

Bản đối chiếu phải đánh dấu trạng thái chưa rõ và nghĩa vụ xử lý còn mở. Không ép bảng về số 0 hay 1 bằng giả định chỉ để có một kết quả đẹp.

### 7.3. Không tự đổi thất bại truyền thành thất bại thương mại

Trong ca chính, O-911 đã được chấp nhận trước E05. Mất phản hồi ở E05 chỉ là thất bại của việc truyền kết quả đến trình duyệt. Không được tự hủy O-911, giải phóng hàng hoặc trả lượt mã chỉ vì khách chưa nhìn thấy thông báo.

Ngược lại, khi cửa chấp nhận chưa đạt, không nói khách “đặt thành công” chỉ vì đã có một mã theo dõi. Nếu phải chờ bù trừ quyền dở dang, trạng thái cần thể hiện điều đó, không che dưới nhãn “lỗi mạng”.

## 8. Các biến thể độc lập phải phân xử khác nhau

Các nhánh dưới đây dùng lại dữ kiện để so sánh quyết định. Không cộng chúng vào lịch sử của ca chính trừ khi nhánh nói rõ đó là diễn biến tiếp theo.

### 8.1. Cùng khóa nhưng thay số lượng

R-2 vẫn dùng K-911 nhưng mang CV-8, L1 chỉ còn 1 áo. Đây không còn là phát lại đúng CV-7.

Kết quả cần có:

- Báo xung đột giữa danh tính cũ và nội dung mới theo hợp đồng tương đương đã chốt.
- Không sửa O-911, không đổi H-911 từ hai áo xuống một và không tính lại V-911 bằng bản gửi này.
- Cho khách xem đúng đơn hiện có trong phạm vi được phép; nếu muốn đổi/hủy phải dùng thao tác nghiệp vụ riêng với điều kiện của O-911.
- Nếu khách muốn một giao dịch mua khác, phải có lần xác nhận mới và xét lại hàng, mã, giá theo điều kiện hiện tại.

Cùng khóa khác nội dung không được âm thầm hiểu là “khách chỉ cập nhật giỏ”. Ranh giới này bảo vệ cả cam kết cũ lẫn khả năng giải thích tiền hoàn sau đó.

### 8.2. Khách chủ động mua thêm một lần giống hệt

Khách đã thấy O-911, chủ động chọn mua thêm và xác nhận một giao dịch mới PI-912, K-912. Dù giỏ giống CV-7, đây là ý định khác.

Trong trạng thái sau ca chính, SKU-B không còn khả dụng và SAVE80 không còn lượt cấp. Vì vậy, PI-912 không được mặc nhiên nhận lại giá, hàng hoặc mã của O-911. Theo chính sách không nhận đơn thiếu hàng của nhánh, không chấp nhận đơn thứ hai; nếu có đề nghị thay hàng hoặc bỏ mã thì cần khách xác nhận lại điều kiện mới.

Điều ngược lại cũng quan trọng: nếu đã bổ sung hàng và khách đủ điều kiện mua bằng một ưu đãi khác, hệ thống không được gộp PI-912 vào O-911 chỉ vì cùng khách và cùng danh mục hàng.

### 8.3. Người khác tranh chiếc bình cuối

Trong nhánh cạnh tranh độc lập, C-912 có một lần xác nhận khác mua SKU-B. Cả hai có thể thấy còn một chiếc khi xem trang, nhưng tại quyết định cấp quyền chỉ một lần mua được giữ chiếc đó.

Nếu PI-911 thắng, H-911 chứa SKU-B × 1, còn đối thủ không được giữ thêm SKU-B. Nếu đối thủ thắng, PI-911 không đạt cửa chấp nhận với CV-7. Hai bản gửi R-1, R-2 của PI-911 đều phải cùng truy về kết quả của PI-911, không tạo hai cơ hội tranh lại để một bản bất ngờ thành công sau khi bản kia đã có kết luận.

Trả tiền đến muộn không tạo thêm chiếc bình. Nếu nhánh thất bại vẫn có khoản thu đã thành công ngoài dự kiến, phải mở nghĩa vụ xử lý tiền theo bằng chứng; không tự phục hồi cam kết giao hàng mà không có hàng và không có sự đồng ý cần thiết.

### 8.4. Hết thời hạn giữ trong lúc có bản gửi lại

Giả sử quyền của O-911 có thể hết hiệu lực theo chính sách khi chưa thanh toán. Việc nhận K-911 sau mốc hết hạn phải trả được quan hệ với O-911 và trạng thái hiện tại; không coi K-911 là khóa chưa từng tồn tại rồi tạo đơn mới.

Phải phân biệt thời hạn truy lại phản hồi, thời hạn giữ hàng, thời hạn quyền mã và thời hạn lưu dấu vết danh tính. Một thời hạn kết thúc không mặc nhiên kết thúc hoặc mở lại các thời hạn còn lại.

Nếu có cạnh tranh giữa xác nhận thanh toán và hết hạn, đặc tả phải có một kết quả hiệu lực được kiểm chứng. Không vừa giải phóng cùng quyền cho khách khác, vừa cho O-911 tiếp tục dùng quyền đó mà không tái xác định khả năng thực hiện.

## 9. Diễn biến tiếp theo của ca chính: thanh toán và trả một phần

Phần này tiếp nối O-911, không phải phép thử độc lập. Sau E07, khách thanh toán thành công đúng một khoản `CHG-911` là 750.000 đồng. Hai thông báo khác mã truyền có thể cùng báo kết quả của CHG-911; chúng không phải hai khoản thu thật.

Sau đó cửa hàng giao đủ hai áo và một bình. H-911 được chuyển theo luồng thực hiện; không cộng thêm quyền giữ mới vì thông báo thanh toán hoặc giao hàng được gửi lại.

Khách trả một áo L1 đủ điều kiện theo chính sách đã nêu:

| Chỉ tiêu | Giá trị |
| :--- | ---: |
| Tổng đã thu thật | 750.000 |
| Tiền thực trả của một áo | 270.000 |
| Quyền hoàn được duyệt cho một áo | 270.000 |
| Hoàn thành công RF-911 | 270.000 |
| Thu ròng sau hoàn | 480.000 |
| Hàng khách giữ | Một áo 270.000 + một bình 180.000 = 450.000 |
| Phí giao không hoàn | 30.000 |
| Đối chiếu cuối | 450.000 + 30.000 = 480.000 |

Không hoàn 300.000 theo giá trước mã, không áp lại SAVE80 cho phần khách còn giữ và không hoàn trả lượt mã trong nhánh này. Quyền mã ban đầu vẫn là một lượt dùng hợp lệ, không phải trừ thêm hoặc phục hồi vì phát lại K-911.

Nếu khách mở lại yêu cầu đặt bằng K-911 ở thời điểm này, phản hồi phải liên kết về O-911. Có thể hiển thị đã giao và đã hoàn 270.000 theo trạng thái hiện tại, nhưng không thay kết quả tạo gốc 750.000 thành “đơn mới 480.000”. 480.000 là thu ròng sau hậu mãi, không phải tổng ban đầu của bản xác nhận CV-7.

Yêu cầu hoàn RF-911 gửi lại cũng cần nhận diện theo nghĩa vụ hoàn và nguồn CHG-911. Một khóa tạo đơn không tự bảo vệ tất cả thao tác hậu mãi; mỗi tác động mới có ranh giới nhận diện riêng và vẫn phải truy về cùng hồ sơ nguồn.

## 10. Bộ tiêu chí nghiệm thu cho người phân tích và kiểm thử

Các tiêu chí dưới đây dùng dữ kiện đủ để quan sát kết quả, không yêu cầu biết cấu trúc lưu trữ nội bộ.

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC-01 | PI-911 hợp lệ, đủ hàng và lượt mã | R-1 được chấp nhận | Có một O-911, H-911 giữ A × 2 và B × 1, V-911 dùng một lượt, tổng 750.000 |
| AC-02 | O-911 đã được chấp nhận nhưng phản hồi đầu mất | R-2 cùng K-911 và CV-7 đến | Trả quan hệ về O-911; không tăng số đơn, lượng giữ, lượt mã hoặc nghĩa vụ tiền |
| AC-03 | Hai bản cùng danh tính đến khi chưa có kết quả | Hai bản tranh quyền xử lý | Chỉ một kết quả chấp nhận có hiệu lực; bản còn lại theo dõi hoặc nhận lại kết quả đó |
| AC-04 | H-911 có hai thành phần L1 và L2 | Đối chiếu số lần giữ | Không báo trùng chỉ vì có hai dòng; tổng lượng theo SKU phải là 2 và 1 |
| AC-05 | Một quyền V-911 chuyển từ chờ sang đã dùng | Cập nhật trạng thái mã | Chiếm dụng chờ về 0, đã dùng thành 1; không trừ thêm lượt |
| AC-06 | O-911 đã chiếm lượt SAVE80 cuối | R-2 phát lại cùng nội dung | Không từ chối kết quả cũ vì hạn mức mới bằng 0; cũng không cấp thêm quyền mã |
| AC-07 | K-911 đã gắn CV-7 | Nhận cùng khóa với L1 × 1 | Trả xung đột; O-911, H-911 và V-911 không bị sửa bởi bản gửi này |
| AC-08 | Khách chủ động có PI-912 mới | Giỏ giống nhưng B và mã đã hết | Xét giao dịch mới theo quyền hiện tại; không mượn quyền O-911 hoặc gộp vào O-911 |
| AC-09 | Có hai người tranh B × 1 | Chốt cấp quyền | Tổng giữ B hiệu lực không quá 1; bên không có quyền không được công bố chấp nhận đủ CV-7 |
| AC-10 | Chưa biết kết quả lệnh giữ H-911 | Bản gửi lại đến | Giữ trạng thái xác minh theo cùng tác động; không cấp H mới chỉ vì mất phản hồi |
| AC-11 | Có H-911-A và H-911-B cùng giữ lại đủ lượng cho PI-911 | Chạy đối chiếu | Báo lỗi dù chỉ có một mã đơn; chỉ rõ phạm vi lượng thừa và chứng từ cần xử lý |
| AC-12 | Sổ chung trừ một, sổ khách trừ hai lượt | Đối chiếu V-911 | Báo không nhất quán; không xem tổng giảm 80.000 đúng là đủ đạt |
| AC-13 | CHG-911 thành công 750.000 | Hai thông báo khác mã truyền cùng báo CHG-911 | Tổng đã thu vẫn 750.000, không phải 1.500.000 |
| AC-14 | O-911 đã trả một áo và RF-911 thành công | Khách tra lại K-911 | Giữ kết quả tạo gốc và trạng thái hiện tại riêng; không tạo đơn mới hoặc áp lại mã |
| AC-15 | Người không có quyền biết K-911 | Tra hoặc phát lại kết quả | Không lộ dữ liệu đơn, không tạo tác động; ghi nhận đủ dấu vết kiểm tra phù hợp |
| AC-16 | Có giải phóng quyền thừa được xác minh | Bản tin điều chỉnh được nhận lại | Không giải phóng lần hai hoặc làm mất H-911 hợp lệ; số dư và lịch sử cùng đối chiếu được |

Ngoài giá trị cuối, nên chụp các mốc trước/sau từng quyết định cạnh tranh. Trường hợp giữ thừa rồi tự giải phóng có thể để số dư cuối đúng, nhưng đã gây từ chối nhầm cho người khác trong khoảng giữa. Đó không phải ca hoàn toàn đạt chỉ vì ảnh chụp cuối đẹp.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Chỉ đếm O-911 có một mã đơn | Bỏ lọt hai quyền giữ hoặc hai lượt mã | Đối chiếu riêng số đơn, lượng từng SKU, quyền mã và nghĩa vụ tiền |
| Đếm hai bản ghi thành phần của H-911 là hai lần giữ | Báo sai trùng khi đơn có nhiều dòng | Dùng hạt quyền và dòng; cộng lượng theo SKU, trạng thái và thời điểm |
| Đếm cấp quyền rồi chuyển đã dùng thành hai lượt mã | Hạn mức âm hoặc khách mất quyền sai | Tách thay đổi trạng thái khỏi tác động tăng chiếm dụng; truy về cùng V-911 |
| Nhận lại K-911 rồi xét hết mã như lần mua mới | Từ chối đơn cũ đã có quyền hợp lệ | Trả kết quả gắn CV-7; chỉ lần xác nhận mới mới xét quyền mới |
| Gộp mọi giỏ giống nhau thành một đơn | Chặn khách mua thêm có chủ ý | Nhận diện lần xác nhận mới; không dùng nội dung giỏ làm danh tính duy nhất |
| Cùng khóa khác số lượng được hiểu là sửa đơn | Thay cam kết và phân bổ mà khách chưa qua quy trình sửa | Báo xung đột; dùng yêu cầu sửa/hủy hoặc xác nhận mua mới |
| Mất phản hồi được coi là chưa giữ hoặc chưa dùng mã | Bản gửi lại tạo tác động thứ hai | Xác minh cùng danh tính tác động; giữ trạng thái chưa rõ khi thiếu bằng chứng |
| So số dư kho trước/sau mà không tách đơn khác | Quy tác động của người khác cho PI-911 hoặc bỏ lọt lỗi | Gắn phạm vi kho, SKU, mốc và chứng từ nguồn; đối chiếu từng tác động độc lập |
| Sửa lỗi bằng cộng hàng hoặc trả lượt chung chung | Giải phóng quyền của đơn hợp lệ hoặc điều chỉnh hai lần | Điều chỉnh đúng quyền thừa đã xác minh, có liên kết nguồn và nhận diện riêng |
| Lấy số thông báo thanh toán làm số khoản thu | Cộng trùng tiền hoặc bỏ sót hai khoản thu thật | Phân biệt mã truyền với giao dịch nguồn và xác nhận thành công |
| Bản gửi lại tự tính theo giá hoặc chương trình hiện tại | Mất khả năng giải thích cam kết và tiền hoàn | Giữ CV-7 và phân bổ gốc; tách đề nghị mua mới khỏi phát lại |
| Khóa chống trùng được coi là quyền đọc đơn | Lộ thông tin và cho thao tác sai chủ thể | Kiểm tra chủ thể, phạm vi và quyền ở cả phát lại lẫn tác động mới |

## Bài thực hành

Các bài sau là ca độc lập với O-911. Không dùng tồn, mã hoặc tiền của ca chính để lấp dữ kiện của chúng.

### Bài 1. Một quyền có nhiều thành phần

PI-A xác nhận X × 3 và Y × 1. Khả dụng đầu kỳ X = 7, Y = 2. Hai bản gửi cùng danh tính được tiếp nhận. Sổ có một H-A gồm dòng X × 3 và dòng Y × 1, đều còn hiệu lực. Có một O-A. Không có tác động khác.

Yêu cầu: kết luận có giữ trùng hay không, tính khả dụng cuối và nêu thêm bằng chứng cần có trước khi kết luận toàn bộ thao tác đặt hàng đạt chống trùng.

<details>
<summary>Tự đối chiếu bài 1</summary>

Không có bằng chứng giữ trùng từ số dòng đã cho: một quyền có hai thành phần đúng lượng. Khả dụng cuối X = 7 − 3 = 4; Y = 2 − 1 = 1.

Chưa thể kết luận toàn bộ đặt hàng đạt nếu chưa biết quyền dùng mã, nghĩa vụ thanh toán và ràng buộc hai bản gửi vào cùng lần xác nhận. Cần đối chiếu các sổ đó theo PI-A cùng bản xác nhận. Một mã đơn và lượng giữ đúng chỉ chứng minh các phần đã kiểm, không tự chứng minh các phần còn thiếu.

</details>

### Bài 2. Số dư cuối đúng nhưng lịch sử từng sai

PI-B cần Z × 1; khả dụng ban đầu Z = 1. Bản đầu cấp H-B1 giữ 1. Bản gửi lại cấp H-B2 giữ thêm 1 cho cùng PI-B; sau đó H-B2 được giải phóng. Không có xuất hàng. Ảnh chụp cuối chỉ còn H-B1 hiệu lực và khả dụng bằng 0. Một khách khác đã bị từ chối trong khoảng trước khi H-B2 được giải phóng.

Yêu cầu: kết luận có thể nghiệm thu đạt không; phân biệt lỗi tạo tác động với số dư hiện tại; nêu các bằng chứng cần giữ khi xử lý.

<details>
<summary>Tự đối chiếu bài 2</summary>

Không nghiệm thu toàn ca đạt. Số dư cuối đúng không xóa việc hai quyền cùng giữ cho một nhu cầu, từng vượt nguồn hàng và có thể ảnh hưởng quyết định với khách khác. Chưa được tự khẳng định lần từ chối kia chỉ do H-B2 nếu chưa xem bằng chứng phân xử, nhưng phải điều tra tác động thực tế.

Giữ lịch sử cấp H-B1, H-B2, quyết định giải phóng, lượng từng mốc, quan hệ cùng PI-B và quyết định đối với khách kia. Chỉ điều chỉnh phần thừa đã xác minh; không giải phóng H-B1 hoặc cấp lại đơn người kia tự động khi chưa xét quyền và sự đồng ý hiện tại. Bằng chứng lịch sử và số dư hiện tại đều cần đúng.

</details>

### Bài 3. Một giảm giá, hai lượt bị trừ

O-C có hàng trước mã 500.000, mã giảm 50.000 và phí giao 20.000. Hai bản gửi cùng PI-C tạo một O-C, một quyền giữ đúng lượng. Sổ mã có V-C1 và V-C2 cùng “đã dùng” cho PI-C, mỗi quyền chiếm một lượt. Hạn mức đầu của chương trình còn 3 lượt. Đơn vẫn chỉ giảm 50.000.

Yêu cầu: tính tiền phải trả, hạn mức sai đang hiển thị và hạn mức đúng nếu chỉ một quyền hợp lệ; nêu vì sao không sửa bằng đổi số giảm trên đơn.

<details>
<summary>Tự đối chiếu bài 3</summary>

Tiền phải trả = 500.000 − 50.000 + 20.000 = 470.000. Nếu không có tác động khác, hai quyền đang dùng làm hạn mức còn 3 − 2 = 1, trong khi đúng là 3 − 1 = 2. Một quyền là thừa nhưng cần xác minh quyền được đơn sử dụng trước khi điều chỉnh.

Không tăng giảm giá lên 100.000 để hợp thức hóa hai lượt, cũng không xóa giảm giá hợp lệ. Sai ở sổ cấp quyền, không phải lý do thay cam kết 470.000. Cần điều chỉnh quyền thừa có nguồn, đối chiếu cả hạn mức chung và theo khách nếu có, rồi chứng minh bản gửi lại không làm tái xuất hiện tác động thừa.

</details>

### Bài 4. Tổng hợp ba ranh giới gửi lại, xung đột và mua mới

PI-D dùng K-D xác nhận một máy xay 900.000, mã giảm 90.000, phí giao 30.000. Đã có O-D, một quyền giữ và một quyền mã, tổng 840.000. Khả dụng ban đầu có 2 máy; sau O-D còn 1. Khách còn đủ quyền mua mới nhưng không còn lượt mã này. Chưa thu tiền.

Xét ba đầu vào độc lập từ cùng trạng thái nền để phân tích:

- D1: K-D, đúng bản xác nhận gốc, khách chưa thấy phản hồi.
- D2: K-D nhưng bản gửi đổi số lượng thành 2 máy.
- D3: khách chọn mua thêm, xác nhận PI-D2, K-D2, đồng ý mua một máy không dùng mã, phí giao cho đơn mới 30.000.

Yêu cầu: lập bảng kết quả của từng đầu vào; lượng giữ và lượt mã tăng thêm; số đơn; nghĩa vụ tiền mới. Viết ba tiêu chí nghiệm thu để phân biệt ba đầu vào. Không cộng D1, D2 thành hai đơn phụ trước khi xét D3.

<details>
<summary>Tự đối chiếu bài 4</summary>

| Đầu vào | Kết quả | Tăng giữ | Tăng lượt mã | Tăng đơn | Nghĩa vụ mới |
| :--- | :--- | :--- | :--- | :--- | ---: |
| D1 | Phát lại quan hệ về O-D và tổng gốc 840.000 | 0 | 0 | 0 | 0 |
| D2 | Xung đột nội dung với K-D; O-D không tự sửa | 0 | 0 | 0 | 0 |
| D3 | Xét giao dịch mới theo xác nhận không mã; đủ một máy còn lại | 1 máy | 0 | 1 nếu đạt mọi cửa chấp nhận | 930.000 |

Sau khi D3 được chấp nhận, tổng có hai đơn, giữ hai máy, một lượt mã của O-D. Tổng nghĩa vụ của hai đơn là 840.000 + 930.000 = 1.770.000, nhưng đã thu vẫn bằng 0 ở mốc đề bài. Không ghi thanh toán thành công chỉ từ việc hai đơn được chấp nhận.

Ba tiêu chí mẫu:

- Cho trước O-D đã chấp nhận, khi D1 đến cùng bản gốc, thì trả O-D và không tạo thêm tác động hàng, mã hoặc tiền.
- Cho trước K-D gắn một máy, khi D2 mang hai máy, thì trả xung đột và giữ nguyên lượng O-D; không tự cấp máy thứ hai.
- Cho trước một máy còn cấp được và PI-D2 có xác nhận không mã, khi D3 được chấp nhận, thì tạo đơn mới có nghĩa vụ 930.000, không dùng lại quyền mã hoặc khóa của O-D.

Các kết luận dựa trên dữ kiện đầy đủ của ca; nếu tại quyết định D3 hàng đã bị một người khác giữ thì phải xét lại khả năng chấp nhận, không hứa chắc từ ảnh chụp cũ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai mã tiếp nhận khác nhau chưa chứng minh có hai lần mua?
2. Một quyền giữ có hai dòng và hai quyền giữ cùng một dòng khác nhau ở điểm nào khi nghiệm thu?
3. Hạn mức mã bằng 0 sau chấp nhận có đủ lý do từ chối phát lại kết quả cũ không? Vì sao?
4. Vì sao không cộng một lượt đang chiếm dụng với một lượt đã dùng nếu cả hai chỉ là hai trạng thái kế tiếp của V-911?
5. Số dư hiện tại đã đúng sau khi giải phóng quyền thừa có đủ để xóa kết luận từng giữ trùng không?
6. Tại sao khóa chống trùng tạo đơn không tự bảo vệ khoản hoàn RF-911 hoặc cho phép người biết khóa đọc đơn?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Mã tiếp nhận nhận diện từng lần truyền, còn lần mua phải gắn danh tính xác nhận, phạm vi và nội dung đã chốt. RX-101 và RX-102 cùng PI-911/CV-7 nên có thể là hai lần truyền của một hành động, không được tự nhân nhu cầu.
2. Hai dòng có thể là hai thành phần L1, L2 của một nhu cầu đúng lượng. Hai quyền cùng giữ lại một lượng cho cùng lần mua có thể chiếm dụng thừa; phải cộng lượng theo nguồn và hiệu lực, không chỉ đếm bản ghi.
3. Không. Trong ca, hạn mức bằng 0 vì quyền V-911 đã thuộc O-911. Phát lại trả kết quả có quyền từ trước, không xin lượt mới; lần mua mới mới phải xét hạn mức hiện tại.
4. Chúng loại trừ nhau ở cùng một mốc trong mô hình ca. Khi V-911 chuyển đã dùng, phần đang chờ về 0; cộng ảnh chụp của hai thời điểm sẽ biến một quyền thành hai và làm sai hạn mức.
5. Không. Giải phóng có thể sửa số dư nhưng không xóa lịch sử tác động và quyết định đã gây ra cho người khác. Cần nghiệm thu cả lịch sử, nguồn điều chỉnh và việc không giải phóng nhầm quyền hợp lệ.
6. RF-911 là tác động thuộc nghĩa vụ hoàn mới, phải có nhận diện, nguồn thu và quyền hoàn riêng. Khóa tạo đơn chỉ giúp nhận ra lần xác nhận; quyền đọc và thao tác vẫn phải kiểm theo chủ thể và phạm vi để không lộ dữ liệu.

</details>

## Checklist nghiệm thu

- [ ] Chứng minh RX-101 và RX-102 cùng PI-911, K-911, CV-7 trong phạm vi SHOP-A / C-911, không chỉ giống giỏ.
- [ ] Truy được đúng một kết quả chấp nhận O-911; phản hồi mất không làm hủy kết quả hoặc tạo đơn khác.
- [ ] Đối chiếu từng thành phần H-911: SKU-A × 2, SKU-B × 1; không nhầm hai dòng với hai lần giữ.
- [ ] Kiểm tồn khả dụng A = 8, B = 0 tại đúng mốc và giả định không có tác động độc lập khác.
- [ ] Chứng minh tổng giữ hiệu lực ở cấp kho không vượt chiếc B cuối khi có người mua khác cạnh tranh.
- [ ] Truy sổ chung và sổ khách về cùng V-911; chờ chuyển đã dùng không trừ thêm lượt, cả hai hạn mức còn 0.
- [ ] Giữ tổng gốc 750.000 và phân bổ giảm 60.000 / 20.000; phát lại không tính theo giá hoặc quyền mã mới.
- [ ] Phân biệt nghĩa vụ 750.000, chưa thu ở E07 với khoản CHG-911 thành công về sau; không cộng tiền theo số thông báo.
- [ ] Có kết quả rõ cho bản gửi đồng thời hoặc tác động chưa rõ; không cấp quyền giữ hay mã khác để né xác minh.
- [ ] Tách phát lại, cùng khóa khác nội dung và lần mua thêm; mỗi nhánh có tác động tăng thêm kiểm chứng được.
- [ ] Ghi lịch sử quyền thừa và điều chỉnh đúng nguồn; số dư cuối đúng không che lỗi từng xảy ra hoặc giải phóng nhầm.
- [ ] Kiểm quyền đọc khi phát lại và nhận diện riêng khoản hoàn; nhánh trả một áo đối chiếu 270.000 hoàn, 480.000 thu ròng.

## 11. Bản bàn giao cuối của ca chính

Một kết luận đạt nên ngắn nhưng có thể kiểm chứng:

> RX-101 và RX-102 thuộc cùng PI-911, K-911, CV-7 trong phạm vi SHOP-A / C-911. Kết quả chấp nhận duy nhất là O-911, tổng gốc 750.000 đồng. H-911 giữ L1 / SKU-A × 2 và L2 / SKU-B × 1; sau chấp nhận khả dụng còn A × 8, B × 0 tại mốc chưa có biến động khác. V-911 là một quyền dùng SAVE80, chuyển từ chiếm dụng chờ sang đã dùng mà không trừ lượt lần hai; cả hạn mức chung và theo khách còn 0. RX-102 chỉ lấy lại kết quả, không tạo đơn, giữ hàng, lượt mã hoặc nghĩa vụ tiền mới. Phản hồi đầu bị mất không hủy các quyền đã chấp nhận.

Nếu bàn giao cả nhánh hậu mãi thì bổ sung riêng: CHG-911 thu 750.000, RF-911 hoàn 270.000, thu ròng 480.000, đối chiếu với hàng khách giữ 450.000 cộng phí giao 30.000. Không thay tổng tạo đơn gốc bằng số thu ròng đó.

Hồ sơ đính kèm cần có bảng nối nguồn và các mốc quyền hiệu lực, không chỉ câu khẳng định “chống trùng đã bật”. Với sai lệch, thay kết luận đạt bằng danh sách quyền thừa, quyền chưa rõ và tác động cần xác minh; không xóa dấu vết để báo một kết quả sạch.

## 12. Ghi nhớ để dùng cho một yêu cầu thực tế

Hai lần tiếp nhận có thể đúng; hai lần cấp cùng quyền cho một nhu cầu mới là điều cần ngăn. Một quyền giữ có nhiều thành phần có thể đúng; hai quyền cùng giữ lại một phần số lượng cho cùng lần mua thì phải giải thích được. Một quyền mã có nhiều trạng thái có thể đúng; hai tác động cùng chiếm thêm hạn mức cho một lần mua thì không thể hợp thức hóa bằng việc tổng giảm trên đơn vẫn đúng.

Khi đối chiếu, luôn đi từ **danh tính lần xác nhận → bản dữ kiện đã xác nhận → kết quả chấp nhận → từng tác động hàng, mã và tiền → bằng chứng hiện tại cùng lịch sử**. Phát lại, xung đột nội dung và mua mới là ba quyết định khác nhau. Tách đúng ba quyết định đó mới chứng minh được hai yêu cầu trùng chỉ dẫn tới một lần giữ tồn và một lần trừ mã có hiệu lực.

## Tài liệu tham khảo

1. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra nhận diện bản gửi lại và so khớp tham số; đối chiếu riêng hành vi API v1/v2. Không lấy thời hạn khóa của nhà cung cấp làm chính sách lưu danh tính mua của toàn cửa hàng.
2. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra sự khác nhau giữa hàng đang có, khả dụng và đã dành cho cam kết; dùng để xác định đúng số lượng cần đối chiếu, không suy giữ hàng là xuất kho.
3. [commercetools — Discount Codes](https://docs.commercetools.com/api/projects/discountCodes): Tra giới hạn áp dụng chung và theo khách như hai điều kiện riêng; cơ chế quyền chờ, chuyển đã dùng và phục hồi SAVE80 trong bài là chính sách giả định cần đặc tả riêng.
