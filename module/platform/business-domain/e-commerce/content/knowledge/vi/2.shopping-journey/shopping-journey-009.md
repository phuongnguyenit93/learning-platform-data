# Thực hành tìm điểm đứt gãy trong hành trình của cửa hàng mẫu

> Trọng tâm của bài thực hành là tìm chỗ thông tin, cam kết hàng, tiền và quyền lợi của từng dòng đơn không còn nối được với bằng chứng trước đó, không chỉ tìm nơi khách bỏ giỏ hoặc gặp màn hình lỗi. Nguyên tắc cốt lõi là mô tả kết quả cần sửa theo đúng bằng chứng và phạm vi bị ảnh hưởng, không tạo thêm đơn, giữ hàng hoặc hoàn tiền trùng để làm các con số có vẻ khớp.

## Mục tiêu học tập

Sau bài thực hành, người học có thể:

- Dựng lại một hành trình mua từ bản giỏ đã chấp nhận, yêu cầu đặt, giữ hàng, giao dịch tiền và kiện giao thay vì chỉ ghép các ảnh màn hình.
- Chỉ ra điểm đứt gãy bằng bộ ba: điều khách được thông báo, bằng chứng thực tế và quy tắc bị vi phạm.
- Tính đúng lượng đã giữ, phần đã giao, lượng trả và tiền có thể hoàn của từng dòng trong một đơn chia kho.
- Viết tiêu chí nghiệm thu cho tồn cuối, yêu cầu gửi lại, sự kiện tiền lặp và hậu mãi một phần mà không xóa dấu vết sự cố.

## 1. Nhiệm vụ: tìm chỗ giao dịch không còn nhất quán

Cửa hàng mẫu **Nắng** nhận được ba phản ánh: có khách thấy đặt thành công nhưng không có đơn, một khách thấy hai mã đơn sau khi gửi lại, và một đơn đã hiện hoàn tất dù khách còn chờ một sản phẩm. Nhóm vận hành còn thấy tổng tiền thu trong báo cáo lớn hơn khoản thu thực tế của cổng thanh toán.

Bài thực hành không yêu cầu thiết kế lại toàn bộ cửa hàng. Cần tìm **chính xác ranh giới bị đứt** và mô tả kết quả nghiệp vụ có thể kiểm chứng cho từng phần bị ảnh hưởng.

Sản phẩm bàn giao gồm:

1. Bản đồ liên kết giỏ, yêu cầu, đơn, giữ hàng, khoản thu, kiện và yêu cầu trả.
2. Bảng điểm đứt gãy: bằng chứng, phạm vi, điều không được suy diễn và kết quả cần đạt.
3. Một bản đối soát hàng–tiền–quyền lợi ở thời điểm dừng quan sát.
4. Bộ tiêu chí nghiệm thu cho các nhánh đã phát hiện.

Các tên, thời điểm, mã và chính sách dưới đây là dữ liệu giả định phục vụ học tập. Không áp chính sách của cửa hàng mẫu cho mọi doanh nghiệp. Những bản ghi sai được cố ý đưa vào hồ sơ để luyện chẩn đoán; không được dùng chúng làm nguồn đúng chỉ vì chúng xuất hiện trên một báo cáo.

## 2. Bộ dữ kiện chuẩn của cửa hàng Nắng

### 2.1. Hàng, kho và điều kiện giao

Ở đầu ca, chưa có yêu cầu giữ hàng nào. Lượng khả dụng đã loại trừ hàng cách ly và các phân bổ trước ca:

| SKU | Hàng bán và đơn vị | Kho HN | Kho HCM | Giá một đơn vị |
|---|---|---:|---:|---:|
| AO-XANH-M | Áo xanh cỡ M, chiếc | 2 | 0 | 300.000 đồng |
| BINH-TRANG | Bình trắng, chiếc | 0 | 1 | 400.000 đồng |

Các quy tắc của ca:

- Thêm vào giỏ và xem trang chốt **không giữ hàng**. Giữ hàng xảy ra khi xử lý yêu cầu đặt cuối cùng.
- Chính sách chấp nhận giỏ là **đủ tất cả dòng hoặc không chấp nhận**. Nếu một dòng không giữ được, phần đã giữ của các dòng khác phải được giải phóng theo kết quả thất bại của chính yêu cầu đó.
- Một yêu cầu được chấp nhận có thể tách hai kiện theo kho, nhưng vẫn truy được từng phần lượng về dòng của cùng đơn gốc.
- Phí giao của nhóm HN là 30.000 đồng; nhóm HCM là 20.000 đồng. Đây là phí của phương án giao đã chốt, không phải phí nhân theo số sản phẩm.
- Giữ chỗ chỉ có hiệu lực trong thời hạn được chỉ định. Không lấy một kết quả kiểm tra tồn cũ làm bằng chứng rằng hàng vẫn còn được dành cho khách.

Không cộng tồn của hai biến thể khác nhau để đáp ứng cùng một SKU. Cũng không cộng lại một giữ chỗ đã chuyển từ trạng thái tạm sang cam kết như thể vừa phát sinh một lần giữ mới.

### 2.2. Bản giỏ khách A đã chấp nhận

Khách A xác nhận `C-A`, phiên bản 3, với hai dòng sau:

| Dòng | SKU | Lượng | Tiền trước giảm | Giảm phân bổ | Tiền hàng đã chốt |
|---|---|---:|---:|---:|---:|
| L1 | AO-XANH-M | 2 | 600.000 | 60.000 | 540.000 |
| L2 | BINH-TRANG | 1 | 400.000 | 40.000 | 360.000 |
| **Tổng** | | **3** | **1.000.000** | **100.000** | **900.000** |

Ưu đãi giả định giảm 100.000 đồng cho tiền hàng, chia theo giá trị trước giảm; không áp vào phí giao. Hai chiếc áo có cùng điều kiện nên mỗi chiếc nhận 30.000 đồng giảm và có tiền hàng thực trả **270.000 đồng**.

Tổng khách chấp nhận là:

`900.000 tiền hàng + 30.000 phí HN + 20.000 phí HCM = 950.000 đồng`.

Cửa hàng giữ dấu giá, phân bổ và phí của phiên bản 3 cho đơn đã tạo. Khách sửa giỏ sau đó không được tự đổi dữ liệu thương mại của đơn cũ.

### 2.3. Quy tắc gửi lại và hậu mãi

- `R-A1` thuộc khách A và bản nội dung đặt `H-A1`. Gửi lại cùng mã, cùng nội dung phải nối về cùng kết quả đặt đã có. Cùng mã nhưng khác nội dung phải được phát hiện là xung đột.
- Một lần chuyển tin thanh toán có thể được nhận nhiều lần. Khoản thu được nhận diện bằng giao dịch tiền và tác động của nó, không bằng số lần tin kết quả tự động từ cổng được chuyển đến.
- Ca trả hàng của bài đã được cửa hàng chấp nhận. Một chiếc áo được kho nhận lại, quyền hoàn tiền hàng của chiếc đó được duyệt; không tính lại ưu đãi của hàng còn giữ và không hoàn phí giao ban đầu.
- Nhận hàng trả và xác nhận hàng có thể bán lại là hai kết quả khác nhau. Áo trả nằm ở khu cách ly cho đến khi có quyết định xử lý phù hợp; chưa được cộng vào khả dụng.
- Yêu cầu hoàn đã khởi tạo, đang xử lý và hoàn thành là ba trạng thái khác nhau. Chỉ bằng chứng hoàn thành mới được cộng vào tiền đã hoàn.

Theo chính sách này, quyền hoàn của một áo là **270.000 đồng**, không phải giá niêm yết 300.000 đồng và không phải một nửa toàn bộ 950.000 đồng.

## 3. Dựng lại hành trình bằng liên kết, không bằng màn hình

Một chuỗi màn hình “Giỏ → Thanh toán → Thành công → Theo dõi” không cho biết liệu tiền, hàng và nghĩa vụ đã đi đúng luồng. Trước khi kết luận, cần nối được các đối tượng sau:

| Liên kết | Câu hỏi phải trả lời | Sai lầm khi thiếu liên kết |
|---|---|---|
| C-A v3 → R-A1/H-A1 | Khách đã chấp nhận nội dung nào? | Lấy giỏ hiện tại làm giá lịch sử |
| R-A1 → O-A1 | Một ý định đặt tạo kết quả nào? | Coi mỗi lần gửi lại là mua thêm |
| O-A1/L1,L2 → H-HN,H-HCM | Lượng nào được giữ tại đúng kho? | Dùng tổng tồn hoặc thông báo thành công thay cho giữ hàng |
| O-A1 → P-A | Khoản thu nào trả cho nghĩa vụ nào? | Cộng hai lần cùng kết quả thanh toán |
| L1,L2 → K-HN,K-HCM | Kiện mang đúng phần lượng nào? | Một kiện giao xong làm toàn đơn hoàn tất |
| L1 → RT-A1 → RF-A1 | Trả bao nhiêu, vì sao hoàn, tiền đang ở đâu? | Hoàn theo tổng đơn hoặc hoàn lại một phần lượng đã xử lý |

Một mã đơn tổng không thay thế các liên kết này. Ngược lại, nhiều mã kỹ thuật không tự chứng minh có nhiều giao dịch mua độc lập.

```mermaid
flowchart TD
    A["Thu hồ sơ của đúng ý định đặt"] --> B["Khớp bản giỏ đã chấp nhận với yêu cầu"]
    B --> C["Khớp đơn và giữ hàng theo dòng, kho"]
    C --> D["Đối chiếu giao dịch tiền và tác động duy nhất"]
    D --> E["Khớp từng phần lượng với kiện giao"]
    E --> F["Khớp trả hàng, nghĩa vụ hoàn và kết quả tiền"]
    F --> G{"Thông báo và bằng chứng có nhất quán?"}
    G -->|Có| H["Ghi phần hành trình đã được chứng minh"]
    G -->|Không| I["Khoanh vùng điểm đứt và tác động"]
    I --> J["Chọn xử lý không tạo thêm tác động trùng"]
    J --> K["Viết tiêu chí nghiệm thu và ca gửi lại"]
    K --> L["Đối soát lại hàng, tiền và việc còn mở"]
```

Sơ đồ này là luồng phân tích hồ sơ, không phải quy trình tự động được phép sửa mọi trạng thái. Kết quả chẩn đoán có thể là **chưa đủ bằng chứng**, không nhất thiết phải gán ngay một nhãn thành công hoặc thất bại.

## 4. Hồ sơ sự cố: khách thấy gì và hệ thống thực sự có gì?

### 4.1. Nhật ký đã thu thập

Bảng sau là bộ bằng chứng của cùng ca điều tra. Các mốc chỉ xác định thứ tự trong bài; không suy rằng mọi hệ thống có chung đồng hồ hay cùng độ trễ.

| Mốc | Sự kiện và bằng chứng | Điều đang được hiển thị hoặc ghi sai |
|---|---|---|
| E1 | A chấp nhận C-A v3, tổng 950.000; gửi R-A1/H-A1 | Chưa phát hiện sai ở bước này |
| E2 | Kết quả giữ hợp lệ: H-HN giữ 2 áo, H-HCM giữ 1 bình cho O-A1; R-A1 được chấp nhận | Phản hồi về trình duyệt của A bị mất |
| E3 | B gửi R-B1 mua 1 bình; dịch vụ đặt trả thiếu hàng, không có đơn và không có giữ cho B | Trang của B dùng dữ liệu thành công cũ, hiện “Đặt thành công” |
| E4 | A gửi lại đúng R-A1/H-A1; ứng dụng tạo thêm O-A2, không có giữ hàng mới | A thấy hai mã O-A1 và O-A2 cho cùng yêu cầu |
| E5 | Cổng có đúng một khoản thu thành công P-A, 950.000 cho O-A1; cùng kết quả được chuyển đến hai lần | Sổ nội bộ cộng thành hai khoản, báo đã thu 1.900.000 |
| E6 | Sau khi đặt, A đổi giỏ C-A thành v4, còn 1 áo và 1 bình; đơn O-A1 vẫn có bản chốt v3 | Màn hình hỗ trợ chỉ nạp giỏ hiện tại, không nạp bản chốt của đơn |
| E7 | K-HN giao đủ 2 áo của L1; K-HCM chưa bàn giao bình cho vận chuyển | Đơn tổng hiện “Đã nhận đủ 3 sản phẩm” khi K-HN báo giao |
| E8 | RT-A1 được duyệt; kho nhận lại đúng 1 áo của L1; quyền hoàn tiền hàng được duyệt | Không có căn cứ hoàn phí giao hoặc hoàn dòng bình |
| E9 | RF-A1 được gửi sang dịch vụ tiền với số tiền 300.000; dịch vụ ghi PROCESSING, chưa có kết quả hoàn thành | Trang hậu mãi hiện “Đã hoàn 300.000” |
| E10 | Cùng RT-A1 được gửi lại; nội bộ tạo RF-A2 trị giá 300.000 ở hàng chờ, chưa gửi ra dịch vụ tiền | Báo cáo tác vụ coi đây là một yêu cầu trả mới |
| E11 | Kho đã nhận áo trả nhưng chưa có quyết định bán lại; áo còn cách ly | Báo cáo tồn tự cộng áo trả thành một chiếc khả dụng |

Nguồn tiền ở E5 và E9 là hồ sơ trả về của dịch vụ tiền trong đề bài. Ở thời điểm dừng quan sát, không có giao dịch thu khác, không có xác nhận hoàn thành cho RF-A1, và RF-A2 chưa được gửi đi. Không tự bổ sung một khoản thu hoặc hoàn mà đề không nêu.

### 4.2. Tách sự cố tiếp nhận khỏi sự cố thực hiện

Hai khách gặp vấn đề khác nhau:

- **Khách B:** hệ thống nghiệp vụ không chấp nhận đặt; giao diện lại tạo kỳ vọng thành công. Đây là đứt giữa kết quả đặt thực tế và thông báo cho khách, không phải một đơn đã có chỉ thiếu mã theo dõi.
- **Khách A:** có một kết quả đặt hợp lệ và một bản ghi đơn tạo trùng. Sau đó còn có sai lệch ở ghi nhận tiền, tổng hợp giao hàng và xử lý hậu mãi.

Không được “sửa” bằng cách tạo đơn cho B từ chiếc bình đã giữ cho A. Cũng không được xem O-A2 là một lần mua bổ sung vì A có hai mã đơn: mã yêu cầu và nội dung cho thấy nó xuất phát từ cùng lần gửi lại.

Khi điều tra hệ thống thật, nếu bằng chứng giữ hàng không xác định được chủ sở hữu hoặc thứ tự hợp lệ, phải đánh dấu tranh chấp và đối soát. Trong dữ kiện bài này, E2 đã xác định rõ giữ hợp lệ cho A nên không cần đoán người thắng.

## 5. Chỉ ra điểm đứt bằng quy tắc và phạm vi

### 5.1. Bảng chẩn đoán mẫu

| Điểm đứt | Bằng chứng và quy tắc bị vi phạm | Phạm vi cần xử lý | Điều không được làm |
|---|---|---|---|
| D1. Thông báo đặt của B không phản ánh kết quả | E3 không có đơn/giữ; trang lại báo thành công | Yêu cầu R-B1 và thông báo liên quan | Mượn giữ của A hoặc dựng mã đơn giả cho B |
| D2. Gửi lại tạo thêm đơn | E4 có O-A1 và O-A2 cho R-A1/H-A1 | Kết quả của cùng ý định đặt | Xóa một mã rồi quên kiểm tra tiền, hàng và tác vụ đã phát sinh |
| D3. Tin thu lặp làm tăng sổ tiền | E5 một P-A nhưng hai tác động cộng tiền | Giao dịch P-A và báo cáo dùng nó | Kết luận khách thật sự trả hai lần từ sổ nội bộ sai |
| D4. Hậu mãi mất căn cứ lịch sử | E6 hỗ trợ nạp C-A v4 thay vì bản chốt O-A1 | Căn cứ giá, lượng và ưu đãi khi trả | Viết lại đơn cũ theo giỏ đang sửa |
| D5. Kiện đầu hoàn tất kéo cả đơn hoàn tất | E7 chỉ L1 đã giao; L2 chưa bàn giao | L1/L2, hai kiện và trạng thái tổng hợp | Đặt lại L1 về chưa giao hoặc đánh dấu bình đã nhận |
| D6. Số tiền khởi tạo hoàn sai | E8 quyền hoàn 270.000; E9 gửi 300.000 | Nghĩa vụ hoàn của 1 áo và RF-A1 | Gửi thêm ngay một khoản 270.000 khi RF-A1 còn đang xử lý |
| D7. Đang hoàn bị hiển thị đã hoàn | E9 chưa có bằng chứng hoàn thành | Thông tin cho khách và số dư tiền | Cộng 300.000 vào tiền đã hoàn chỉ vì đã gửi yêu cầu |
| D8. Trả gửi lại sinh nghĩa vụ mới | E10 cùng RT-A1 tạo RF-A2 | Cùng một đơn vị hàng đã nhận trả | Coi số tác vụ là số áo khách trả hoặc số khoản khách được hưởng |
| D9. Hàng nhận trả bị bán lại quá sớm | E11 chưa có quyết định bán lại | Một áo ở khu cách ly | Dùng tiền đã hoàn hoặc đã nhận trả làm bằng chứng hàng sẵn bán |

Một điểm đứt cần mô tả **đối tượng và tác động**, không chỉ mô tả màn hình. “Trang thành công bị lỗi” chưa đủ để nhóm thực hiện biết cần bảo vệ tồn cuối, phát hiện một yêu cầu trùng hay sửa một nhãn trạng thái.

### 5.2. Phân biệt lỗi gốc và triệu chứng

Trong hồ sơ có một số quan hệ nguyên nhân, nhưng không phải mọi lỗi đều cùng một gốc:

- O-A2 xuất hiện sau yêu cầu gửi lại là dấu hiệu thiếu kiểm soát chuyển đổi cùng ý định đặt. Không chứng minh chính nó làm P-A bị cộng hai lần; sổ tiền còn có lỗi xử lý cùng kết quả thu lặp.
- Nhãn toàn đơn đã nhận xuất phát từ cách tổng hợp kiện, không phải bằng chứng rằng kho HCM đã giao bình.
- RF-A1 sai số tiền và nhãn “Đã hoàn” là hai lỗi riêng: sửa số tiền thôi chưa bảo vệ được thông báo trước kết quả, sửa nhãn thôi chưa loại bỏ nguy cơ hoàn thừa.
- RF-A2 tạo trùng làm tăng rủi ro tiền đi tiếp, nhưng ở thời điểm quan sát nó chưa phải khoản hoàn thực tế. Không cộng RF-A2 vào tiền khách đã nhận.

Bản chẩn đoán nên ghi mỗi kết luận cùng bằng chứng đủ để chứng minh. Không mở rộng từ “có thể gây hoàn trùng” thành “đã hoàn hai lần” khi dịch vụ tiền chưa xác nhận.

## 6. Ví dụ hoàn chỉnh: đối soát lại ca A và xác định việc còn mở

### 6.1. Bảng lượng không làm mất lịch sử

Ở điểm dừng sau E11, cần giữ riêng các đại lượng:

| Đại lượng | L1: 2 áo | L2: 1 bình | Ý nghĩa |
|---|---:|---:|---|
| Lượng đặt gốc | 2 | 1 | Bản chốt v3, không sửa theo giỏ v4 |
| Lượng đã giao có bằng chứng | 2 | 0 | Bình chưa bàn giao, chưa có kết quả nhận |
| Lượng đã nhận trả và duyệt quyền hoàn | 1 | 0 | Một áo trong RT-A1 |
| Lượng đã giao chưa nhận trả | 1 | 0 | Không đồng nghĩa mọi quyền hậu mãi đã hết |
| Lượng còn phải thực hiện giao theo dữ kiện | 0 | 1 | Bình vẫn là nghĩa vụ mở |
| Hàng trả đủ căn cứ cộng khả dụng | 0 | 0 | Áo trả đang cách ly, không tự bán lại |

Không đổi lượng đặt của L1 thành 1 để “cho khớp hàng khách giữ”. Làm vậy sẽ mất dấu hai chiếc từng được giao và một chiếc đã được nhận trả. Cũng không trừ RT-A1 hai lần vì có hai tác vụ hoàn.

Lượng giữ tại từng thời điểm cần đọc theo vòng đời phân bổ. Hai áo đã xuất giao không còn là hai chiếc tồn khả dụng đang được giữ trong kho; không cộng số đã giao và số giữ lịch sử thành tổng lượng đang chiếm kho. Với bình, hồ sơ phải tiếp tục truy được phân bổ cho O-A1 hoặc một ngoại lệ giải thích việc thay đổi, không được làm chiếc cuối xuất hiện như hàng tự do của B.

### 6.2. Bảng tiền theo bằng chứng cuối cùng

| Chỉ tiêu tại thời điểm dừng | Giá trị đúng theo đề | Lý do |
|---|---:|---|
| Giá trị khách chấp nhận ban đầu | 950.000 | 900.000 tiền hàng + 50.000 phí giao |
| Thu thành công thực tế | 950.000 | Một P-A, dù có hai lần chuyển kết quả |
| Số báo cáo thu nội bộ đang sai | 1.900.000 | Hai tác động cộng cùng một khoản thu |
| Quyền hoàn của 1 áo đã duyệt | 270.000 | 540.000 tiền hàng L1 chia đều 2 áo |
| Số RF-A1 đang yêu cầu xử lý | 300.000 | Sai so với nghĩa vụ; chưa phải tiền hoàn thành |
| Số RF-A2 ở hàng chờ nội bộ | 300.000 | Tác vụ trùng, chưa gửi dịch vụ tiền |
| Hoàn thành có xác nhận | 0 | Chưa có kết quả hoàn thành nào |
| Tiền thu trừ hoàn thành | 950.000 | Không trừ yêu cầu đang xử lý khỏi tiền thực tế đã thu |

Khoản tiền **dự kiến còn lại sau khi hoàn đúng 270.000** là:

`950.000 − 270.000 = 680.000 đồng`

Đối chiếu độc lập: `270.000 áo còn giữ + 360.000 bình + 50.000 phí giao = 680.000 đồng`.

Con số 680.000 là kết quả của **nhánh tương lai hoàn đúng thành công**, không phải số dư đã xảy ra ở E11. Nó cũng không chứng minh bình đã được giao hoặc mọi nghĩa vụ giao dịch đã kết thúc. Tiền, đáp ứng và hậu mãi phải được theo dõi song song.

### 6.3. Bảng việc cần xử lý, không phải lệnh sửa mù

| Vấn đề | Kết quả nghiệp vụ cần đạt | Bằng chứng xác nhận đóng việc |
|---|---|---|
| Trang B báo thành công sai | B nhận được kết quả đúng của R-B1; không có cam kết hàng ngoài khả năng | Kết quả đặt, giữ và thông báo thống nhất; có dấu việc đã sửa thông tin |
| O-A2 tạo trùng | Cùng R-A1/H-A1 chỉ có một kết quả mua hợp lệ; tác vụ phụ của bản trùng được rà soát | Không còn giao/thu độc lập từ bản trùng; liên kết và lịch sử xử lý được giữ |
| Sổ thu cộng lặp | Báo cáo phản ánh một khoản thu 950.000 | Đối chiếu P-A thành công với một tác động thu; giữ được dấu điều chỉnh |
| Đơn tổng nhận đủ sai | Hiện phần áo đã giao, bình còn chờ; khách không bị hiểu là đã nhận bình | Ánh xạ lượng–kiện và nhãn tổng hợp đúng |
| RF-A1/RF-A2 | Bảo vệ một quyền hoàn 270.000 và không phát sinh khoản trùng | Kết quả cuối của RF-A1 được xác minh; RF-A2 không tự đi tiếp như nghĩa vụ mới; tổng tiền cuối được đối soát |
| Áo trả bị tăng khả dụng | Hàng cách ly không được hứa bán khi chưa đủ điều kiện | Tồn theo khu/trạng thái đúng, chỉ tăng khả dụng khi có quyết định phù hợp |

Với RF-A1 đang xử lý, không được hứa “đã sửa thành 270.000” nếu chưa có cơ chế và bằng chứng cho phép thay đổi hoặc dừng yêu cầu đó. Cần xác minh kết quả theo chính giao dịch RF-A1 và quy trình được hệ thống tiền hỗ trợ. Trong lúc ấy, giữ ngoại lệ có người xử lý và chặn phát sinh trùng; không tự tạo thêm khoản hoàn mới để bù một khoản chưa rõ.

Nếu RF-A1 về sau thực sự hoàn thành 300.000, sự thật dòng tiền là khách đã nhận 300.000. Phải lưu chênh lệch 30.000 so với quyền hoàn và chuyển xử lý theo chính sách được phê duyệt, không sửa lịch sử tiền thành 270.000 để báo cáo đẹp hơn. Bài học không mặc nhiên cho phép thu lại tiền hoặc khấu trừ đơn khác của khách.

### 6.4. Vì sao bộ bàn giao cần các lớp này?

1. **Giữ bản chốt theo đơn** giúp một giỏ đang chỉnh sửa không làm đổi giá và quyền trả của lần mua cũ.
2. **Tách yêu cầu với tác động** giúp nhận tin lặp vẫn cập nhật được tiến độ mà không cộng thêm hàng hoặc tiền.
3. **Theo dõi lượng theo dòng và kiện** giúp giữ đúng phần đã giao, phần còn chờ và phần đã trả, không buộc toàn đơn về cùng một nhãn đơn giản.
4. **Tách nghĩa vụ hoàn với kết quả hoàn** giúp phát hiện cả gửi sai tiền và thông báo sớm, đồng thời tránh sửa lỗi bằng một lần hoàn trùng.

Những lớp này không bắt buộc phải tương ứng đúng bốn bảng kỹ thuật. Đây là các khái niệm nghiệp vụ cần bảo toàn; nhóm triển khai có thể chọn cấu trúc khác miễn các bất biến và việc truy vết vẫn kiểm chứng được.

## 7. Tiêu chí nghiệm thu cho các điểm đứt đã tìm thấy

### AC1 — Chiếc bình cuối không được hứa cho hai yêu cầu

**Given** HCM chỉ còn 1 BINH-TRANG khả dụng và A đã có giữ hợp lệ cho chiếc đó, **When** B gửi yêu cầu mua cùng SKU, **Then** B nhận kết quả không đủ hàng theo chính sách; không có đơn được chấp nhận hay giữ hợp lệ thứ hai cho chiếc bình. Giao diện không dùng dữ liệu cũ để báo thành công.

Nếu kiểm thử hai yêu cầu đồng thời từ trạng thái đầu ca, có thể A hoặc B thắng. Điều kiện đạt là chỉ một giữ hợp lệ cho chiếc cuối tại cùng thời điểm, không phải luôn ưu tiên người được nhắc trước trong đề.

### AC2 — Gửi lại cùng yêu cầu đặt không sinh đơn mới

**Given** R-A1/H-A1 đã tạo O-A1, **When** cùng khách gửi lại R-A1/H-A1 do mất phản hồi, **Then** trả kết quả hoặc tiến độ của O-A1, không tạo O-A2, giữ thêm hàng hay khởi tạo một khoản thu độc lập.

Cùng mã R-A1 nhưng nội dung khác phải bị phát hiện xung đột; không dùng thay đổi giỏ v4 để âm thầm sửa O-A1.

### AC3 — Cùng khoản thu được nhận nhiều lần chỉ có một tác động

**Given** P-A thu thành công 950.000 và kết quả đó đã được ghi nhận, **When** cùng kết quả được chuyển đến lần nữa với mã lần giao tin khác, **Then** tổng thu vẫn là 950.000. Hệ thống có thể lưu dấu đã nhận tin, nhưng không tăng thêm tiền hoặc phát sinh đơn mới.

### AC4 — Một kiện hoàn tất không làm cả đơn nhận đủ

**Given** K-HN đã giao đủ 2 áo còn K-HCM chưa bàn giao 1 bình, **When** tổng hợp trạng thái O-A1, **Then** L1 thể hiện phần đã giao có bằng chứng, L2 còn nghĩa vụ giao; đơn không hiển thị khách đã nhận đủ 3 sản phẩm. Khách thấy được phần còn chờ và đầu mối xử lý.

### AC5 — Hậu mãi dùng bản chốt, không dùng giỏ hiện tại

**Given** O-A1 chốt theo C-A v3 còn giỏ hiện tại là v4, **When** tính quyền hoàn 1 áo đã được duyệt, **Then** dùng giá và phân bổ của L1 trong O-A1 để được 270.000; không thay lượng đặt gốc, không đổi dòng bình và không tự hoàn phí giao.

### AC6 — Yêu cầu đang hoàn không bị thông báo là đã hoàn

**Given** một mã hoàn đang PROCESSING và chưa có kết quả cuối, **When** khách xem tiến độ, **Then** hiển thị đúng trạng thái đang xử lý hoặc đang xác minh theo hồ sơ; tiền đã hoàn thành không tăng chỉ vì đã gửi yêu cầu. Nếu có sai số tiền, thể hiện ngoại lệ nội bộ có người xử lý, không hứa đã sửa khi chưa kiểm chứng.

### AC7 — Gửi lại yêu cầu trả không tạo nghĩa vụ hoàn thứ hai

**Given** RT-A1 đã nhận trả một áo và liên kết với RF-A1, **When** RT-A1 được gửi lại với nội dung không đổi, **Then** nối về hồ sơ đã có; không ghi nhận nhận trả thêm áo, không tạo RF-A2 để gửi tiền lần nữa và không chiếm thêm quyền trả của áo còn lại.

Nếu A thật sự muốn trả chiếc áo thứ hai, đó là yêu cầu mới cần kiểm tra lượng còn đủ điều kiện và cả lượng đang được dành cho yêu cầu xử lý khác. Không khóa mọi lần trả tiếp chỉ vì dòng đã từng có một lần trả.

### AC8 — Nhận trả không đồng nghĩa hàng sẵn bán

**Given** một áo nhận trả đang cách ly, chưa có quyết định bán lại, **When** cập nhật báo cáo tồn và khả năng nhận đơn mới, **Then** không cộng áo này vào khả dụng. Việc hoàn tiền thành công sau đó cũng không tự thay thế quyết định chất lượng của hàng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Vì sao chưa giải quyết được hành trình | Cách sửa cách phân tích |
|---|---|---|
| Đếm trang thành công để đếm đơn | Một trang có thể mở lại hoặc hiển thị dữ liệu cũ | Khớp ý định đặt, kết quả đơn và bằng chứng giữ/thu |
| Đóng yêu cầu khi tìm thấy một mã đơn | Mã có thể là bản trùng hoặc chưa được chấp nhận | Xác định vai trò mã và tác động thực sự |
| Dùng tổng 1.900.000 nội bộ kết luận cổng thu hai lần | Báo cáo có thể cộng lặp cùng P-A | Đối chiếu khoản thu theo giao dịch và kết quả thực tế |
| Sửa trạng thái toàn đơn thành “đang giao” rồi xóa phần đã giao | Làm mất bằng chứng 2 áo đã giao, dễ tạo giao bù | Sửa cách tổng hợp nhưng giữ trạng thái và lượng của từng phần |
| Hoàn thêm 270.000 cho nhanh vì RF-A1 gửi sai | RF-A1 vẫn có thể hoàn thành, tổng tiền sẽ vượt nghĩa vụ | Xác minh giao dịch đang xử lý trước, ngăn tác động trùng |
| Xóa bản ghi sai để làm các tổng khớp | Không biết lỗi đã đi tới kho, cổng hay thông báo nào | Giữ dấu điều chỉnh và đối soát các tác động liên quan |
| Coi việc khách không phản hồi là đã nhận đủ | Không có bằng chứng nhận bình còn chờ | Dùng điều kiện nhận/hoàn tất đã chốt, giữ ngoại lệ cần xác minh |

Kết quả tốt không phải mọi ô đều có màu xanh. Kết quả tốt là điều đã xảy ra được chứng minh, điều chưa rõ được giữ mở đúng chỗ và việc sửa không tạo thêm tác động không thể truy vết.

## Bài thực hành

Các bài sau là các ca độc lập. Không cộng tiền hoặc lượng của chúng vào ca O-A1.

### Bài 1 — Chọn bằng chứng cho một lần đặt bị mất phản hồi

Khách K gửi `R-21` mua 1 bộ đồ chơi, tổng 420.000 đồng. Hồ sơ có một O-21 được chấp nhận, một giữ chỗ hợp lệ và một khoản thu P-21 thành công 420.000. Khách mở trang xác nhận ba lần; báo cáo lượt trang có ba dòng. Sau đó K gửi lại R-21 với nội dung không đổi.

Hãy viết một kết luận ngắn cho vận hành gồm: số giao dịch mua đã được chứng minh, số tiền đã thu, điều chưa thể suy ra về giao hàng, và kết quả đúng cho lần gửi lại. Nêu hai bằng chứng không nên dùng riêng lẻ để tạo thêm đơn.

### Bài 2 — Tìm điểm đứt trong đơn chia kiện và trả một phần

Đơn O-32 có 3 cốc, mỗi cốc 200.000 đồng và 1 túi 300.000 đồng. Giảm toàn phần tiền hàng 90.000 đồng, phân bổ theo giá trước giảm, không giảm phí giao. Phí giao đã chốt là 40.000 đồng. Ca này đã thu đủ, không có khoản thu khác.

Kiện P1 có 2 cốc đã giao; P2 có 1 cốc và 1 túi chưa bàn giao vận chuyển. Khách được chấp nhận trả và kho đã nhận lại 1 cốc của P1. Chính sách không tính lại ưu đãi của hàng còn lại và không hoàn phí giao. Chưa gửi yêu cầu hoàn.

Báo cáo hiện “Đã giao đủ 4 sản phẩm; cần hoàn 200.000 đồng; số lượng đặt còn 2 cốc”. Hãy chỉ ra ba điểm sai, lập bảng lượng đúng theo dòng và tính tiền hoàn phù hợp. Tính tiền còn lại nếu khoản hoàn đúng về sau hoàn thành, nhưng không gán kết quả tương lai thành tiền đã hoàn hiện tại.

### Bài 3 — Chẩn đoán hai yêu cầu tranh chiếc cuối và nhiều lần nhận tin

Cửa hàng chỉ có 1 tai nghe khả dụng, giá khách trả 600.000 đồng, không có giảm hoặc phí giao. Hệ thống áp dụng chốt đủ hàng trước khi thu. Khách U gửi R-U, khách V gửi R-V; cả hai cùng mua 1 chiếc. Giữ H-U được ghi hợp lệ trước, R-V bị từ chối thiếu hàng. U gửi lại R-U, nhưng báo cáo hiện hai dòng đơn O-U1 và O-U2 cho cùng R-U. Cổng chỉ có một khoản thu P-U thành công 600.000; cùng kết quả đó được chuyển đến ba lần và sổ nội bộ báo 1.800.000. Chưa có bằng chứng giao hoặc hoàn.

Hãy viết: (a) trạng thái hàng và tiền có căn cứ; (b) các điểm đứt được chứng minh; (c) hai việc không được làm trong khi sửa; (d) ba tiêu chí nghiệm thu bao gồm ca gửi lại và ca tin thu lặp. Không kết luận V có đơn hợp lệ chỉ vì giao diện của V có thể đã báo thành công.

### Bài 4 — Bàn giao một ca có tin muộn và yêu cầu trả khác mã

Đơn O-44 có 2 tai nghe cùng SKU, giá 250.000 đồng/chiếc; giảm cả dòng 50.000 đồng, chia đều cho hai chiếc; phí giao 20.000 đồng. Khách đã trả đủ 470.000 đồng qua đúng một giao dịch P-44. Chính sách giả định: hoàn tiền hàng thực trả của chiếc được chấp nhận trả, không hoàn phí giao và không tính lại ưu đãi của chiếc giữ lại. Hai tai nghe được truy vết riêng bằng định danh bàn giao TH-01 và TH-02.

Hồ sơ dừng quan sát có các bằng chứng sau:

| Bằng chứng | Kết quả và thứ tự nghiệp vụ |
|---|---|
| K44-A mang TH-01 | Khách đã xác nhận nhận đủ; sau đó kho đã nhận trả TH-01 và duyệt quyền hoàn |
| K44-B mang TH-02 | Có bằng chứng giao đúng người, đủ hàng xảy ra ở T3 và hệ thống nhận ở T4 |
| Tin vận chuyển về K44-B | Tin “đang giao” xảy ra ở T2 nhưng đến sau ở T5; không phải thông báo điều chỉnh hoặc thu hồi bằng chứng T3 |
| RT-44 và RF-44 | Trả TH-01 đã được chấp nhận; RF-44 yêu cầu đúng 225.000 đồng, dịch vụ tiền xác nhận đang xử lý, chưa xác nhận hoàn thành |
| RT-45 | Có mã yêu cầu mới nhưng vẫn chỉ đúng TH-01; chưa được duyệt, chưa có khoản hoàn mới |
| Báo cáo hiện tại | Toàn đơn “đang giao”; đã nhận trả 2 chiếc vì đếm RT-44 và RT-45; đã hoàn 450.000 đồng vì cộng tiền đang xử lý và tiền dự kiến |

Hãy bàn giao: (a) bảng lượng đặt, đã giao, đã nhận trả và còn phải giao; (b) bảng thu thực tế, quyền hoàn đã duyệt, tiền hoàn đang xử lý, tiền đã hoàn và tiền thu trừ hoàn thành; (c) ba điểm đứt, mỗi điểm nêu bằng chứng và kết quả phải sửa; (d) bốn tiêu chí nghiệm thu phủ tin cũ đến muộn, cùng đơn vị trả qua mã mới, hoàn đang xử lý và khả năng trả chiếc còn lại. Không giả định mã yêu cầu mới tự tạo quyền trả mới; cũng không khóa quyền của TH-02 chỉ vì TH-01 đang hoàn.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1.** Có một giao dịch mua được chứng minh bằng O-21, một giữ hợp lệ và khoản thu P-21 420.000. Ba lần mở trang không tạo ba giao dịch. Chưa có bằng chứng giao/nhận nên không được kết luận khách đã nhận bộ đồ chơi. Gửi lại R-21 cùng nội dung trả kết quả hoặc tiến độ O-21, không tạo thêm đơn, giữ hoặc thu. Hai bằng chứng không đủ để tự tạo đơn là số lượt trang và số lần gửi lại; cả hai là dấu tương tác, không mặc nhiên là ý định mua độc lập.

**Bài 2.** Tiền hàng trước giảm là `3 × 200.000 + 300.000 = 900.000`. Dòng cốc nhận 60.000 giảm, còn 540.000, mỗi cốc 180.000; dòng túi nhận 30.000 giảm, còn 270.000. Tổng đã thu là `540.000 + 270.000 + 40.000 = 850.000 đồng`. Quyền hoàn một cốc là **180.000 đồng**, không phải 200.000.

| Lượng | Cốc | Túi |
|---|---:|---:|
| Đặt gốc | 3 | 1 |
| Đã giao có bằng chứng | 2 | 0 |
| Đã nhận trả và đủ điều kiện hoàn | 1 | 0 |
| Đã giao chưa nhận trả | 1 | 0 |
| Còn phải giao | 1 | 1 |

Ba điểm sai là tổng hợp giao đủ từ một kiện, tính hoàn bỏ phân bổ ưu đãi và sửa lượng đặt gốc để che lịch sử trả. Chưa gửi yêu cầu hoàn nên tiền đã hoàn vẫn là 0, tiền thu trừ hoàn thành hiện tại là 850.000. Nếu hoàn đúng 180.000 thành công về sau, số còn lại là **670.000 đồng**, bằng `2 cốc × 180.000 + 270.000 túi + 40.000 phí`. Con số đó không chứng minh P2 đã được giao.

**Bài 3.** Có một chiếc giữ hợp lệ cho U; V không có kết quả được chấp nhận theo dữ kiện. Một khoản thu thực tế 600.000 đã được chứng minh, không phải 1.800.000. Chưa biết giao/nhận; tiền đã hoàn có xác nhận là 0. Hai điểm đứt được chứng minh là tạo thêm O-U2 cho cùng R-U và cộng lặp tác động P-U theo số lần nhận tin. Chưa đủ bằng chứng nói cổng thu ba lần.

Không dùng chiếc đã giữ của U để hợp thức hóa cam kết cho V; không tạo khoản hoàn 1.200.000 để “trả phần thu thừa” khi phần đó chỉ là lỗi sổ nội bộ. Cần điều chỉnh sổ theo sự thật với dấu truy vết và kiểm tra tác vụ của bản đơn trùng, không tự thực hiện một hành động tiền mới từ số tổng sai.

Ba tiêu chí có thể viết:

1. **Given** chỉ còn một tai nghe và H-U đang giữ hợp lệ, **When** R-V được xử lý, **Then** không sinh giữ hoặc đơn được chấp nhận thứ hai; kết quả thông báo nhất quán với từ chối thiếu hàng.
2. **Given** R-U đã có O-U1, **When** U gửi lại cùng mã và cùng nội dung, **Then** nhận lại kết quả/tiến độ O-U1, không tạo O-U2 hay thu mới.
3. **Given** P-U 600.000 đã được ghi nhận, **When** hai bản chuyển kết quả còn lại đến, **Then** tổng thu vẫn 600.000; dấu nhận tin có thể tăng nhưng tác động tiền không tăng.

**Bài 4.** Phần lượng và phần tiền phải được khớp riêng, không sửa lượng đặt để ép báo cáo thành một nhãn:

| Phần đối soát | Kết quả có bằng chứng |
|---|---|
| Đặt gốc / đã giao | 2 / 2 chiếc; cả K44-A và K44-B đều có bằng chứng nhận phù hợp |
| Đã nhận trả / đã giao chưa nhận trả | 1 / 1 chiếc; TH-01 đã về kho, TH-02 chưa có dữ kiện trả |
| Còn phải giao | 0 chiếc; tin T2 về sau không tự phủ định kết quả T3 |
| Thu thành công | 470.000 đồng từ một P-44 |
| Quyền hoàn đã duyệt | 225.000 đồng = (500.000 − 50.000) / 2 |
| Hoàn đang xử lý / đã hoàn có xác nhận | 225.000 / 0 đồng; RT-45 chưa tạo thêm quyền hoặc khoản tiền |
| Thu trừ hoàn thành hiện tại | 470.000 đồng; nếu RF-44 hoàn đúng thành công về sau thì còn 245.000 đồng, gồm 225.000 tiền chiếc giữ lại và 20.000 phí giao |

Ba điểm đứt là ghi lùi giao hàng theo thời điểm nhận tin thay vì ý nghĩa sự kiện; đếm mã yêu cầu thành số đơn vị nhận trả; cộng tiền đang xử lý hoặc dự kiến thành hoàn thành. Kết quả cần sửa lần lượt là giữ bằng chứng nhận đủ và dấu tin cũ; nối RT-45 về đúng TH-01 để xử lý trùng/xung đột theo chính sách, không tăng lượng trả; giữ RF-44 đang xử lý và tổng hoàn thành bằng 0. Không xóa tin cũ, không tạo hoàn mới để “sửa” báo cáo và không tự kết luận hàng trả có thể bán lại.

Bốn tiêu chí nghiệm thu có thể viết:

1. **Given** K44-B đã có bằng chứng nhận đủ T3 và tin T2 không mang ý nghĩa điều chỉnh, **When** hệ thống nhận tin T2 ở T5, **Then** không ghi lùi phần đã nhận; giữ dấu tin đến muộn để truy vết.
2. **Given** TH-01 đã thuộc RT-44 và RF-44 đang xử lý, **When** RT-45 chỉ lại TH-01, **Then** không cộng thêm một chiếc nhận trả hoặc tạo thêm quyền hoàn chỉ vì khác mã; nối về hồ sơ hiện có hoặc giữ xung đột có người xử lý.
3. **Given** RF-44 còn đang xử lý, **When** nhận lại cùng tiến độ hoặc tổng hợp báo cáo, **Then** tiền đã hoàn vẫn 0, tiền đang xử lý vẫn 225.000, không cộng thành 450.000 và không báo khách đã nhận tiền.
4. **Given** TH-02 chưa thuộc yêu cầu trả nào, **When** có yêu cầu mới thực sự chỉ TH-02, **Then** kiểm tra điều kiện chính sách, phần lượng và tiền còn được phép; không từ chối máy móc vì dòng đã có RT-44. Chưa đủ dữ kiện điều kiện trả thì chưa tự duyệt, nhưng cũng không dành trùng quyền của TH-01 cho TH-02.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một bản ghi sai được cố ý đưa vào hồ sơ điều tra không thể mặc nhiên trở thành nguồn chuẩn chỉ vì nó nằm trong báo cáo nội bộ?
2. Vì sao sửa nhãn “Đã hoàn” thành “Đang hoàn” chưa đủ để đóng sự cố nếu yêu cầu gửi sang dịch vụ tiền vẫn sai số tiền?
3. Một khoản thu, nhiều lần nhận tin và nhiều mã đơn có quan hệ thế nào? Vì sao không thể suy số giao dịch tiền từ số mã hoặc số tin?
4. Khi mọi màn hình đã hiển thị thống nhất, điều gì vẫn cần kiểm chứng trước khi kết luận điểm đứt đã được xử lý?
5. Vì sao “không có bằng chứng giao” và “có bằng chứng chưa giao” cần được phân biệt trong bản bàn giao?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Báo cáo là một cách tổng hợp, không tự bảo đảm đúng tác động gốc.** Phải đối chiếu định danh, phạm vi và nguồn chứng minh kết quả. Trong ca mẫu, sổ 1.900.000 là dấu lỗi cần giải thích, còn một P-A 950.000 được hồ sơ dịch vụ tiền xác nhận mới chứng minh khoản thu thực tế của đề.
2. **Nhãn và yêu cầu tiền là hai lớp sai khác nhau.** Sửa nhãn tránh hứa sai nhưng RF-A1 300.000 vẫn có thể hoàn thành trong khi quyền chỉ là 270.000. Cần xác minh kết quả của chính RF-A1, giữ ngoại lệ và ngăn trùng; không coi thay chữ trên màn hình là đã sửa dòng tiền.
3. **Đó là các đơn vị đếm khác nhau.** Một khoản thu có thể có nhiều lần chuyển kết quả; một ý định đặt có thể có bản ghi trùng, hoặc có đơn con hợp lệ nếu mô hình cho phép. Cần nối từng khoản tiền với nghĩa vụ và tác động duy nhất của nó trước khi cộng, không nhân số tiền theo số tin hoặc mã đơn.
4. **Phải kiểm chứng tác động thực tế và những việc còn mở.** Cần đối soát lượng theo dòng/kiện, khoản thu/hoàn, quyền còn dành cho tác vụ đang xử lý, cùng lịch sử điều chỉnh và tiêu chí gửi lại. Các màn hình cùng đọc một tổng sai vẫn có thể nhất quán với nhau nhưng sai so với hàng và tiền thật.
5. **Một bên là thiếu thông tin, bên kia là kết luận có căn cứ trong phạm vi cụ thể.** Thiếu tin giao chưa đủ để khẳng định mất hàng, hủy hoặc giao lại; cần tìm bằng chứng. Nếu hồ sơ chứng minh kiện chưa bàn giao, có thể xác định nghĩa vụ giao còn mở. Cả hai phải ghi rõ phạm vi, nguồn và bước xác minh, không tự tạo giao bù chỉ để lấp chỗ trống.

</details>

## Checklist nghiệm thu

- [ ] Mỗi điểm đứt có đúng ý định đặt, bản giỏ đã chấp nhận, dòng và phần lượng bị ảnh hưởng.
- [ ] Tách thông báo khách đã thấy khỏi bằng chứng chấp nhận, giữ hàng, thu tiền, giao và hoàn.
- [ ] Truy được một kết quả mua hợp lệ qua các lần gửi lại; bản đơn trùng có danh sách tác động cần rà soát.
- [ ] Ca tranh chiếc cuối chỉ có một giữ hợp lệ trong cùng thời điểm; không lấy giữ của người thắng để hợp thức hóa người bị từ chối.
- [ ] Tổng thu được đối chiếu theo giao dịch và tác động tiền, không theo số tin hoặc tổng sổ đang bị nghi sai.
- [ ] Lượng đặt gốc, đã giao, đã nhận trả và còn giao được giữ riêng; kiện đầu không kéo cả đơn sang nhận đủ.
- [ ] Giá, ưu đãi và phí hoàn truy về bản chốt đơn, không lấy giỏ hoặc giá hiện tại để tính lại đơn cũ.
- [ ] Quyền hoàn, khoản đang xử lý và khoản hoàn thành được tách; cả lượng/tiền đang dành cho tác vụ được tính khi xét yêu cầu mới.
- [ ] Hàng trả cách ly không được cộng khả dụng khi chưa có quyết định phù hợp; kết quả tiền không thay bằng chứng chất lượng hàng.
- [ ] Bản bàn giao giữ dấu sửa và việc chưa rõ có người theo dõi; tiêu chí thử lại chứng minh không phát sinh thêm đơn, giữ, giao hoặc hoàn trùng.

## 8. Ghi nhớ khi bàn giao kết quả thực hành

Một điểm đứt gãy được mô tả tốt phải trả lời được: **đứt ở đâu, của dòng nào, bằng chứng nào chứng minh, khách đang được hứa điều gì và kết quả nào còn mở**. Đừng rút toàn bộ câu chuyện về một trạng thái đơn tổng hoặc một con số tiền.

Với cửa hàng mẫu, giỏ và từng dòng đơn là trục nối giá, ưu đãi, hàng được giữ và quyền hoàn. Khi có tồn cuối, gửi lại hoặc trả một phần, bảo toàn trục này quan trọng hơn việc làm màn hình trông có vẻ thành công. Chỉ chốt một phần hành trình khi bằng chứng của chính phần đó đã đủ; việc còn lại phải có phạm vi và đầu mối theo dõi rõ ràng.

## Tài liệu tham khảo

1. [Shopify Help Center — How order statuses work](https://help.shopify.com/en/manual/fulfillment/managing-orders/order-status). Tra cứu các chiều trạng thái đơn, thanh toán, thực hiện và trả hàng để rà lỗi lấy một nhãn tổng thay cho mọi nghĩa vụ. Đây là ví dụ mô hình trạng thái của nền tảng, không phải quy tắc mặc định cho cửa hàng Nắng.
2. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests). Tra cứu cách nhận diện lần gửi lại, xử lý nội dung không khớp và giới hạn lưu khóa để đặt câu hỏi về chống tác động trùng; không dùng khóa yêu cầu tiền thay cho định danh ý định đặt hoặc đơn vị trả của cửa hàng.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds). Tra cứu hoàn một phần, trạng thái chưa xong/thất bại và khả năng dừng hoàn tùy trường hợp; dùng để kiểm chứng vì sao khởi tạo yêu cầu không chứng minh tiền đã hoàn và không được hứa hủy/sửa khoản đang xử lý khi chưa có bằng chứng hỗ trợ.
