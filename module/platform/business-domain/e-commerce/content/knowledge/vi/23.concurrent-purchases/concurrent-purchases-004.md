# Xử lý hai yêu cầu mua nhiều món khi chỉ một món bị tranh chấp

> **Trọng tâm bài học:** Phân xử quyền với món chung khan hiếm, đồng thời chốt kết quả cho các dòng còn lại, ưu đãi và tiền của từng lần xác nhận mua. **Nguyên tắc cốt lõi:** Quyền từng nguồn phải an toàn và toàn bộ phương án phải đúng sự đồng ý của khách; giữ được vài món không cho phép tự chấp nhận một giỏ đã đổi giá hoặc thiếu phần bắt buộc.

## Mục tiêu học tập

- Khoanh vùng phần nguồn giao nhau của hai giỏ và phân biệt nó với nhóm phụ thuộc về sản phẩm, giá hoặc quyền lợi.
- Thiết kế kết luận trọn bộ, đề xuất mua thiếu hoặc chấp nhận một phần trong đúng điều kiện khách đã duyệt.
- Tính lại giá của phương án chưa chấp nhận và bảo toàn phân bổ đã chốt khi trả một phần đơn cũ.
- Đối chiếu giữ, giải phóng, xuất, nhận trả và thu–hoàn của từng lần mua sau cạnh tranh hoặc gửi lại.
- Viết tiêu chí nghiệm thu cho quyền dở dang, mất phản hồi và tác vụ cũ đến sau một lần mua mới.

## 1. Bài toán không chỉ là chọn người mua được món cuối

An muốn mua hai áo và một bình. Bình muốn mua một bình cùng hai cuốn sổ. Kho chỉ còn một bình, nhưng vẫn đủ áo và sổ. Hai khách có thể cùng thấy nút đặt hàng vì màn hình đang dùng một ảnh chụp tồn trước đó. Khi hai yêu cầu tới gần nhau, hệ thống phải quyết định ai có quyền với bình cuối, đồng thời giải thích số phận của áo, sổ, ưu đãi và tiền của từng khách.

Một cách xử lý thiếu đặc tả là “ai đến trước lấy trước, người còn lại báo hết hàng”. Câu này chưa trả lời được:

- “Đến trước” ở màn hình, lúc bắt đầu thanh toán, lúc nguồn tồn nhận lệnh hay lúc quyền giữ được cấp?
- Người thua bình có được mua những món khác không? Khách đã đồng ý mua thiếu chưa?
- Hai cuốn sổ đã giữ tạm cho người thua phải được giữ tiếp hay giải phóng?
- Bỏ bình có làm mất điều kiện dùng mã, thay đổi phí giao hoặc mất quà tặng không?
- Nếu tiền đã thu trước khi biết kết quả tồn, ai chịu trách nhiệm khôi phục hoặc hoàn?
- Nếu khách bấm lại, làm thế nào không tạo đơn thứ hai hoặc giữ thêm áo và sổ?

Đích phân tích là xây dựng **một kết quả nhất quán cho từng lần xác nhận mua**, không phải chỉ bảo đảm số dư của mã hàng tranh chấp không âm. Món không bị tranh chấp cũng có thể bị giữ treo, bán nhầm, đổi giá hoặc tính phí sai nếu luồng tổng thể không được chốt rõ.

Bài này dùng “giỏ” để nói về tập hàng khách đang cân nhắc, “bản xác nhận” để nói về tập hàng và giá khách đã đồng ý gửi đi, “quyền giữ” để nói về phần nguồn đã được bảo vệ, và “đơn được chấp nhận” để nói về cam kết bán đã qua cửa nghiệp vụ. Bốn đối tượng này không thay thế nhau.

## 2. Khoanh đúng phần giao nhau và phần không tranh chấp

### 2.1. So sánh theo nguồn có thể bán, không chỉ theo tên sản phẩm

Hai yêu cầu tranh nhau khi cùng tiêu thụ một nguồn khan hiếm có phạm vi trùng nhau. Nguồn có thể được xác định theo biến thể, kho, lô đủ chất lượng, kênh hoặc đợt nhận đơn. Hai khách cùng mua “bình xanh” chưa chắc tranh chấp nếu một đơn lấy kho A, đơn kia lấy kho B độc lập và mỗi kho đủ hàng. Ngược lại, hai tên kho hiển thị có thể cùng trỏ vào một nguồn vật lý và không tạo thêm bình.

Để phân tích một cặp yêu cầu, cần dựng bảng nguồn:

| Nội dung | Câu hỏi cần chốt | Hệ quả khi bỏ qua |
| :--- | :--- | :--- |
| Mã và biến thể | Có phải đúng cùng SKU, kích thước, màu và đơn vị bán? | Giữ nhầm biến thể khác để làm đủ số |
| Nguồn đủ điều kiện | Kho, lô, chất lượng, kênh và vùng giao nào được dùng? | Cộng nguồn không thể thực hiện cho khách |
| Hạt quyền | Giữ theo đơn vị hàng, phần dòng hay một bể chung? | Không biết lượng nào đã thắng và còn phải nhả |
| Phần đã bảo vệ | Các quyền hiện có đã trừ khỏi khả dụng chưa? | Trừ hai lần hoặc dùng lại hàng đã hứa |
| Thời điểm hiệu lực | Ảnh tồn là để tham khảo hay nguồn có quyền cấp giữ? | Coi việc nhìn thấy hàng là bằng chứng đã mua |

Trong ca chính, bình của hai khách đều là `BT-500`, cùng kho `K1`, cùng tình trạng đạt, cùng kênh web. Không có kho thay thế, không nhận chờ và không được thay sản phẩm. Vì vậy một bình thực sự là phần giao nhau của hai yêu cầu.

### 2.2. Dựng ma trận yêu cầu–nguồn

Gọi A là lần xác nhận của An, B là lần xác nhận của Bình. Số liệu sau là dữ kiện giả định của bài:

| Mã hàng tại K1 | Khả dụng đầu ca | Yêu cầu A | Yêu cầu B | Tổng yêu cầu | Nhận xét |
| :--- | ---: | ---: | ---: | ---: | :--- |
| AO-M | 2 | 2 | 0 | 2 | Đủ cho An, không giao nhau với Bình |
| BT-500 | 1 | 1 | 1 | 2 | Thiếu 1, cần phân xử |
| SO-A5 | 3 | 0 | 2 | 2 | Đủ cho Bình, không giao nhau với An |

Có ba lớp kết quả phải tách:

1. **Kết quả nguồn:** quyền giữ nào được cấp cho từng mã và lượng nào bị từ chối.
2. **Kết quả phương án mua:** tập hàng nào còn đáp ứng chính sách, điều kiện ưu đãi và sự đồng ý của khách.
3. **Kết quả lần xác nhận:** được chấp nhận toàn bộ, đang chờ khách xác nhận phương án mới, dừng không tạo cam kết, hoặc đang đối chiếu chưa thể kết luận.

Không lấy việc “giữ được áo” làm bằng chứng cả yêu cầu A đã thành công. Cũng không lấy việc “thua bình” làm lý do ghi mọi mặt hàng của B hết tồn.

## 3. Chốt chính sách trọn bộ hoặc mua một phần trước khi xử lý

### 3.1. Ba lựa chọn nghiệp vụ khác nhau

| Chính sách | Điều kiện chấp nhận | Cách xử lý khi thua bình | Điều không được tự làm |
| :--- | :--- | :--- | :--- |
| Trọn bản xác nhận | Đủ mọi phần bắt buộc của bản khách đã đồng ý | Dừng bản gốc; giải phóng các giữ tạm của bản gốc sau khi xác minh | Tạo đơn chỉ có phần còn hàng nhưng vẫn báo thành công trọn bộ |
| Cho phép đề xuất phần còn hàng | Bản gốc chỉ chấp nhận khi đủ; nếu thiếu thì đưa phương án mới | Tính lại tập hàng, ưu đãi, phí và xin xác nhận mới | Coi việc cho phép đề xuất là khách đã đồng ý với mọi giá mới |
| Cho phép chấp nhận một phần có điều kiện đã duyệt | Khách đã chấp thuận rõ phạm vi thiếu, giới hạn tiền và các thay đổi được phép | Chỉ chốt trong đúng điều kiện được duyệt; ngoài điều kiện thì hỏi lại | Suy rộng một ô “cho phép tách giao” thành quyền bỏ món hoặc tăng giá |

“Tách giao” khác “mua thiếu”. Một đơn đủ ba món nhưng giao hai kiện vẫn là mua đủ. Một đơn bỏ bình là thay đổi nội dung thương mại, dù hai áo còn lại được giao trong một kiện.

Trong ca chính, cả hai bản gốc theo chính sách **trọn bản xác nhận**. Nếu không đủ, có thể đề xuất phần còn hàng nhưng phải để khách xác nhận bản mới với danh tính lần mua mới. Đây là lựa chọn minh họa, không phải quy tắc mặc định cho mọi cửa hàng.

### 3.2. Xác nhận một phần phải đủ cụ thể để kiểm chứng

Nếu sản phẩm thực sự hỗ trợ chấp nhận một phần từ đầu, bản xác nhận cần nêu ít nhất:

- Dòng nào được phép bỏ, dòng nào bắt buộc đi cùng nhau.
- Số lượng tối thiểu và tối đa có thể nhận cho mỗi dòng.
- Có chấp nhận mất ưu đãi hay không; mức tổng phải trả hoặc đơn giá tối đa nào đã duyệt.
- Có chấp nhận thay đổi phí, lịch giao, số kiện hoặc quà tặng không.
- Khoản trả trước thừa được xử lý thế nào; không tự tạo tín dụng nếu khách chưa đồng ý.
- Điều kiện nào khiến toàn bộ phương án phải dừng hoặc hỏi lại.

Một nhãn “mua phần còn hàng” không đủ khi bỏ bình khiến hai áo mất mã 10%. Phải có bằng chứng khách đồng ý với kết quả mới, không chỉ với số lượng ít hơn.

### 3.3. Giỏ vẫn có thể hiển thị món thiếu

Khách có thể muốn giữ bình trong giỏ để mua sau. Điều đó không có nghĩa bình nằm trong đơn vừa chấp nhận. Cần phân biệt trên màn hình:

- Phần đang được đề xuất để mua ngay.
- Phần không thể đáp ứng ở lần này.
- Phần còn ở giỏ để khách xem tiếp.
- Phần đã thuộc một đơn được chấp nhận và không nên gửi lại như mua mới.

Việc đưa lại món thiếu vào giỏ không tự tạo quyền giữ mới, không dùng lại mã và không sửa đơn cũ.

## 4. Món không tranh chấp có thể vẫn phụ thuộc món bị thiếu

### 4.1. Nhóm phụ thuộc là ranh giới quyết định

Một dòng không giao nhau về tồn vẫn có thể phụ thuộc dòng bị tranh chấp về giá hoặc tính sử dụng. Các nhóm cần nhận diện gồm:

| Loại phụ thuộc | Ví dụ | Cách phân tích phần còn hàng |
| :--- | :--- | :--- |
| Sản phẩm bán theo bộ | Một thiết bị và bộ sạc bắt buộc thuộc cùng bộ bán | Không giữ riêng bộ sạc rồi tạo đơn ngoài cấu trúc sản phẩm |
| Ưu đãi ngưỡng | Đơn từ 700.000 được giảm 10% tiền hàng | Bỏ món phải xét lại ngưỡng trước khi khách xác nhận phương án mới |
| Combo nhiều dòng | Hai mặt hàng đi cùng được giảm cố định | Xác định phần nào của quyền combo còn hợp lệ, không chia tùy tiện |
| Quà có điều kiện | Quà chỉ được nhận khi mua đủ nhóm hàng | Không giữ quà cho người đã không còn đủ điều kiện |
| Phí giao và thực hiện | Phí theo vùng, ngưỡng miễn phí hoặc số nhóm giao | Tính lại theo chính sách, không mặc định giảm lượng thì phí giảm |
| Số lượng sử dụng tối thiểu | Khách chỉ cần mua nếu có đủ hai món đi cùng | Cần sự chấp thuận cho nhóm, không hỏi rời từng dòng rồi suy ra cả nhóm |

Nhóm phụ thuộc không nhất thiết trùng nhóm giao. Hai món đi cùng ưu đãi có thể giao khác kho; một kiện cũng có thể chứa các dòng có quyền ưu đãi khác nhau.

### 4.2. Bảo toàn bản đã chấp nhận, tính lại bản chưa chấp nhận

Hai thời điểm dẫn tới hai cách xử lý khác nhau:

- **Trước chấp nhận:** tập hàng không còn như bản xác nhận, cần tạo phương án mới và tính lại theo các quy tắc của phương án đó.
- **Sau chấp nhận:** thiếu hàng là sự cố thực hiện cam kết. Không tự lấy giỏ rút gọn rồi chạy lại giá hiện tại để viết đè đơn; cần luồng sửa/hủy, sự đồng ý cần thiết và căn cứ quyền lợi của đơn đã chốt.

Ví dụ An chưa mua được bình nên chỉ muốn hai áo: bản mới có thể mất ưu đãi vì dưới ngưỡng. Nhưng nếu An đã được chấp nhận đủ đơn, sau giao trả một áo theo chính sách giữ phân bổ gốc của ca thì tiền hoàn tính từ 270.000 thực trả của áo đó. Hai phép tính không mâu thuẫn vì thuộc hai sự kiện và hai chính sách đã được nêu riêng.

## 5. Bảo vệ từng nguồn nhưng quyết định cả phương án

### 5.1. Quyền giữ không phải đơn đã chấp nhận

Trong quá trình chuẩn bị, A có thể đã giữ được áo nhưng chưa có bình. B có thể đã giữ được sổ nhưng chưa có bình. Các quyền tạm này giúp tránh hứa cùng phần nguồn cho nhiều người, nhưng chưa chứng minh một bản xác nhận trọn bộ đủ điều kiện.

Với một nguồn chỉ có một bình và không được nhận vượt tồn:

```text
Lượng quyền giữ có hiệu lực trên bình + lượng đã dùng nguồn chưa được phản ánh
không được vượt lượng nguồn có thể phân phối theo mô hình đã chốt.
```

Nếu số khả dụng đã trừ các quyền giữ hiện hành thì không trừ chúng thêm lần nữa. Nếu phân bổ xuống lô là con của quyền giữ cấp kho thì cũng không coi cha và con là hai nghĩa vụ hàng độc lập.

Ở cấp phương án, cần kiểm tra:

```text
Đủ quyền cho mọi phần bắt buộc
+ các quyền còn hiệu lực tại cửa chấp nhận
+ điều kiện ưu đãi và giá còn đúng với bản khách đã duyệt
+ điều kiện tiền theo mô hình bán đã thỏa
+ đúng một kết luận hiệu lực cho lần xác nhận
=> đủ điều kiện chấp nhận phương án.
```

Dấu cộng ở đây là các điều kiện đồng thời, không phải phép cộng số lượng giữa các mặt hàng.

### 5.2. Trình tự tham chiếu không áp đặt một kiến trúc kỹ thuật

Một luồng có thể đặc tả ở mức nghiệp vụ như sau:

```mermaid
flowchart TD
    A["Nhận bản xác nhận có danh tính và phiên bản"] --> B["Kiểm tra chủ thể và nội dung đã ràng buộc"]
    B --> C{"Đã có kết luận cho đúng bản?"}
    C -- "Có" --> D["Trả kết luận gốc và trạng thái hiện tại riêng"]
    C -- "Chưa" --> E["Bảo vệ từng nguồn và phân xử món chung"]
    E --> F{"Kết quả cấp quyền đã rõ?"}
    F -- "Chưa" --> G["Đối chiếu cùng danh tính, không cấp lặp"]
    F -- "Rõ" --> H{"Đủ mọi phần bắt buộc còn hiệu lực?"}
    H -- "Có" --> I{"Giá, ưu đãi và điều kiện tiền đúng bản đã duyệt?"}
    I -- "Có" --> J["Chấp nhận đúng một lần và chuyển quyền theo đơn"]
    H -- "Không" --> K["Không chấp nhận bản gốc và ghi nghĩa vụ dở dang"]
    I -- "Không" --> K
    K --> L["Xử lý quyền hàng, ưu đãi và tiền còn nghĩa vụ"]
    L --> M["Tính phương án phần còn hàng nếu được phép"]
    M --> N{"Khách xác nhận bản mới?"}
    N -- "Có" --> A
    N -- "Chưa" --> O["Không tạo đơn hoặc thu mới từ đề xuất"]
```

Nhánh từ bản mới quay lại cửa bảo vệ nguồn chỉ khi đã có danh tính xác nhận mới và các nghĩa vụ cũ được xử lý theo cơ chế đã đặc tả. Đây không phải lệnh tự gửi lại bản gốc với một tập hàng khác. Nhánh đối chiếu chưa rõ cũng không cho phép người mua hoặc tác vụ nền tạo mã mới để xin thêm quyền.

Luồng này không có nghĩa phải dùng một giao dịch cơ sở dữ liệu bao mọi dịch vụ. Điều cần nghiệm thu là kết quả và bằng chứng: không hai người cùng có quyền hiệu lực trên bình cuối, không chấp nhận thiếu phần bắt buộc và mọi tác động dở dang có chủ thể chịu trách nhiệm xử lý.

Nếu hai yêu cầu giữ các nguồn theo thứ tự khác nhau, có thể xuất hiện quyền dở dang chờ nhau. Đặc tả cần có giới hạn chờ và cách xử lý thất bại, nhưng không chọn người thắng bằng việc âm thầm lấy quyền của đơn khác. Với nguồn đang chưa rõ kết quả, không kết luận chưa cấp để xin lại bằng danh tính mới.

### 5.3. Phải chọn người thắng bằng bằng chứng hiệu lực

Các chính sách như ưu tiên thành viên, thứ tự tiếp nhận hợp lệ hoặc bốc thứ tự theo đợt đều có thể tồn tại. BA cần ghi rõ chính sách được chọn và nơi có quyền phân xử. Không mặc nhiên dựa vào:

- Đồng hồ trên thiết bị khách.
- Thời điểm khách mở trang.
- Thứ tự thông báo về tới màn hình.
- Việc thẻ báo thành công sớm hơn khi chính sách chưa dùng điều đó làm quyền mua.

Trong ca chính, người thắng được xác định bằng **quyền giữ bình được nguồn K1 cấp thành công**, không phải bằng tên khách hay thứ tự bảng trình bày.

## 6. Ma trận kết quả khi chỉ bình bị tranh chấp

| Kết quả nguồn bình | Tình trạng các nguồn khác | Chính sách bản gốc | Kết luận có thể trả | Việc phải tiếp tục kiểm soát |
| :--- | :--- | :--- | :--- | :--- |
| A có quyền hiệu lực, B bị từ chối | A đủ áo, B đã giữ sổ | Cả hai trọn bộ | A có thể qua cửa chấp nhận; B không được chấp nhận trọn bộ | Nhả giữ tạm sổ của B hoặc chuyển sang phương án mới chỉ khi có quy tắc rõ |
| A có quyền nhưng áo của A vừa không còn đủ | B có đủ sổ | A trọn bộ | A chưa đủ điều kiện; phải xử lý quyền bình của A theo kết luận cuối | Không tự cấp bình cho B khi quyền A còn hiệu lực hoặc chưa rõ |
| Chưa rõ nguồn đã cấp bình cho ai | Các dòng khác đã có giữ tạm | Bất kỳ | Đang đối chiếu; không tạo thêm tác động cùng danh tính | Giữ theo chính sách chờ, hạn xử lý và đường tra cứu; không thông báo cả hai thành công |
| A có quyền rồi hết hạn trước chấp nhận | B sau đó được cấp quyền hợp lệ | A trọn bộ | A không được dùng quyền cũ; B có thể tiếp tục | Tiền A tới muộn không tự cướp quyền mới của B |
| B chấp nhận phần sổ bằng bản mới | Bản gốc của B đã dừng | Đề xuất phần còn hàng | Một đơn mới chỉ có sổ theo giá đã xác nhận | Giữ tham chiếu bản gốc để chống khách bấm lại tạo đơn thứ hai |
| A và B đều đã được báo thành công nhưng tổng quyền bình là 2 | Nguồn chỉ có 1 | Không nhận vượt tồn | Sự cố vượt cam kết, không phải kết quả hợp lệ | Chặn phát sinh thêm, đối chiếu và xử lý cam kết; không sửa log để giấu sai |

“Không còn bình” không có nghĩa mọi công việc của B đã xong. B có thể còn giữ sổ tạm, còn một quyền mã đang chờ giải phóng hoặc còn tiền phải hoàn. Kết quả cho khách và hồ sơ nghĩa vụ nội bộ cần phản ánh được điều đó mà không khiến khách tưởng đã mua thành công.

## 7. Ví dụ hoàn chỉnh: hai giỏ, một bình, hai cách mua hợp lệ

### 7.1. Dữ kiện và chính sách của ca chính

Toàn bộ số tiền dùng đồng Việt Nam, giá minh họa đã gồm các khoản thuế áp dụng trong ca; không cộng thuế thêm. Không có điểm, thẻ quà tặng hoặc phí ngoài các khoản nêu dưới đây.

| Yếu tố | An, bản A1 | Bình, bản B1 |
| :--- | :--- | :--- |
| Danh tính lần xác nhận | PI-A1 | PI-B1 |
| Dòng hàng | AO-M × 2 giá 300.000/áo; BT-500 × 1 giá 200.000 | BT-500 × 1 giá 200.000; SO-A5 × 2 giá 100.000/sổ |
| Tổng hàng trước giảm | 800.000 | 400.000 |
| Ưu đãi | Mã A10 giảm 10% tiền hàng khi từ 700.000; An đủ quyền dùng | Không dùng mã, không đủ ngưỡng A10 |
| Phí giao | 30.000 cho bản A1 | 20.000 cho bản B1 |
| Tổng khách đã duyệt | 750.000 | 420.000 |
| Chính sách thiếu hàng | Trọn bản xác nhận; có thể đề xuất bản mới | Trọn bản xác nhận; có thể đề xuất bản mới |

Các giả định bổ sung:

- Nguồn đầu ca là bảng ở mục 2; các số này cũng là lượng vật lý đạt điều kiện bán tại K1. Không có hàng không được bán, quyền giữ cũ, dự phòng hoặc nghĩa vụ khác chưa nêu.
- Quyền tạm của các bản đang xét chưa hết hạn trong diễn tiến chính.
- Cửa hàng chỉ khởi tạo thu tiền trong ca chính sau khi đã bảo vệ đủ nguồn cho bản trọn bộ; trạng thái trả trước phải đạt trước khi chấp nhận đơn. Việc chuẩn bị thanh toán không mặc nhiên là tiền đã thu.
- Khi một bản không thể chấp nhận, giải phóng chính các quyền tạm của bản đó; không phục hồi quyền đã dùng hoặc đụng quyền mới của người khác.
- Nếu khách chọn phần còn hàng sau khi bản gốc dừng, ca dùng bản xác nhận mới và danh tính mới có liên kết bản cũ. Không âm thầm chuyển một quyền cũ sang bản mới.
- Sau chấp nhận, việc tách giao không đổi giá hoặc nhân phí. Khi An trả hàng, chính sách ca hoàn theo tiền thực trả phân bổ gốc, không xét lại ngưỡng mã và không hoàn phí giao.

### 7.2. Quyền nguồn được phân xử

`H-A1` và `H-B1` là các hồ sơ quyền tạm của hai bản. Mỗi hồ sơ có dòng thành phần theo nguồn; một hồ sơ không có nghĩa giữ mọi món đã yêu cầu.

| Mốc | Tác động có bằng chứng | AO-M khả dụng | BT-500 khả dụng | SO-A5 khả dụng | Kết luận bản mua |
| :--- | :--- | ---: | ---: | ---: | :--- |
| T0 | Chưa cấp quyền trong ca | 2 | 1 | 3 | A1 và B1 mới là yêu cầu |
| T1 | H-A1 giữ AO-M × 2 | 0 | 1 | 3 | A1 chưa đủ vì chưa có bình |
| T2 | H-B1 giữ SO-A5 × 2 | 0 | 1 | 1 | B1 chưa đủ vì chưa có bình |
| T3 | K1 cấp BT-500 × 1 cho H-A1; từ chối phần bình của B1 | 0 | 0 | 1 | A1 đủ hàng; B1 không đủ trọn bộ |
| T4 | B1 chốt không chấp nhận, giải phóng SO-A5 × 2 của H-B1 | 0 | 0 | 3 | B1 kết thúc tạo đơn, không còn giữ tạm |
| T5 | A1 thỏa giá/tiền, được chấp nhận thành O-A1; quyền H-A1 chuyển theo đơn, không giữ thêm | 0 | 0 | 3 | An có đúng một đơn đủ 3 đơn vị |

Bảng chọn một thứ tự minh họa để dễ đối chiếu. Nếu T1 và T2 đảo nhau mà kết quả cấp bình vẫn thuộc H-A1, kết luận chính không đổi. Nếu nguồn cấp bình cho B1 trước thì phải đi nhánh người thắng ngược ở mục 8, không dùng hai bảng của hai nhánh cộng vào nhau.

Tại T4, giải phóng sổ là nhả một quyền trên nguồn vẫn đang tồn tại. Không có tác động “cộng một bình cho B1” vì B1 chưa từng được cấp bình. Cũng không giải phóng hai áo của An để bù cho thất bại của Bình.

### 7.3. Chốt giá và tiền của O-A1

Giảm 10% trên 800.000 bằng 80.000. Ca phân bổ theo giá trị hàng:

| Dòng | Trước giảm | Phần giảm | Thực trả tiền hàng | Giá trị từng đơn vị để hoàn |
| :--- | ---: | ---: | ---: | ---: |
| AO-M × 2 | 600.000 | 60.000 | 540.000 | 270.000/áo |
| BT-500 × 1 | 200.000 | 20.000 | 180.000 | 180.000/bình |
| Tổng hàng | 800.000 | 80.000 | 720.000 | Không cộng lại mức giảm đầu đơn |
| Phí giao | 30.000 | 0 | 30.000 | Không hoàn trong ca |
| Tổng phải trả | 830.000 | 80.000 | 750.000 | Một nghĩa vụ trả tiền của O-A1 |

Khoản thu `C-A1` thành công 750.000 được liên kết đúng PI-A1/O-A1. Thông báo thành công gửi lại không làm tổng đã thu tăng thành 1.500.000. Mã A10 chỉ tiêu thụ một lượt cho đơn được chấp nhận theo chính sách ca.

Nếu khách An không nhận được phản hồi T5 rồi bấm lại cùng PI-A1, hệ thống trả lại kết quả tạo O-A1 hoặc tình trạng đối chiếu của chính lần mua đó. Không giữ thêm hai áo, không xin thêm bình và không dùng mã lần nữa. Trạng thái giao hiện tại có thể mới hơn kết quả chấp nhận, nhưng lịch sử quyết định tạo đơn không bị viết lại thành lần mua mới.

### 7.4. Bình chọn hai cuốn sổ bằng bản B2

Bình được thông báo rõ B1 chưa tạo đơn vì không giữ được bình. Có thể chọn hai sổ đang còn hàng, nhưng hệ thống không tự thực hiện lựa chọn thay khách.

Sau T4, khách xác nhận bản B2:

| Thuộc tính | Giá trị đã được khách Bình xác nhận |
| :--- | :--- |
| Danh tính mới | PI-B2, liên kết PI-B1 là bản trước không được chấp nhận |
| Dòng hàng | SO-A5 × 2 |
| Tiền hàng | 200.000 |
| Phí giao | 20.000 |
| Tổng phải trả | 220.000 |
| Ưu đãi | Không có |
| Điều không nằm trong đơn | BT-500, không phải món đang chờ giao |

Khi nguồn cấp H-B2 giữ hai sổ, khả dụng sổ từ 3 về 1. `C-B2` thu thành công 220.000; sau khi đủ điều kiện tiền, B2 được chấp nhận thành O-B2. B1 vẫn không có đơn được chấp nhận. Nếu khách gửi lại B1 thì không được biến nó thành một đơn sổ thứ hai hoặc phục hồi bình đã thuộc An.

Nếu Bình không trả lời đề xuất thì không có O-B2. Nếu đến lúc Bình xác nhận B2 hai sổ đã không còn đủ, cần trả kết quả theo nguồn hiện tại; đề xuất cũ không phải quyền giữ vô thời hạn.

### 7.5. Tách giao, trả hàng và đối chiếu cuối

Ca tiếp tục để kiểm chứng quyền ban đầu không bị nhân đôi trong các bước sau:

- O-A1 giao hai áo trong kiện A-S1 và một bình trong kiện A-S2; cả hai kiện đều gắn dòng và số lượng nguồn.
- O-B2 giao hai sổ trong kiện B-S1.
- An trả một áo thuộc A-S1. Hồ sơ nhận trả và kiểm tra xác nhận áo đạt điều kiện bán lại.
- Quyết định hoàn `R-A1` duyệt 270.000 theo phân bổ gốc; khoản hoàn `RF-A1` thành công đúng một lần.
- Không phục hồi lượt mã A10 trong ca; không tạo lại quyền giữ H-A1 đã dùng. Áo trả đạt làm tăng nguồn bán lại qua chứng từ nhập trả riêng.

| Đối tượng | Đã thu | Đã hoàn thành công | Thu ròng | Căn cứ |
| :--- | ---: | ---: | ---: | :--- |
| O-A1 | 750.000 | 270.000 | 480.000 | Áo còn giữ 270.000 + bình 180.000 + phí 30.000 |
| O-B2 | 220.000 | 0 | 220.000 | Hai sổ 200.000 + phí 20.000 |
| B1 không được chấp nhận | 0 | 0 | 0 | Không tạo nghĩa vụ tiền trong diễn tiến chính |
| Tổng ca chính | 970.000 | 270.000 | 700.000 | Không cộng các nhánh ngoại lệ độc lập |

| Mã hàng | Vật lý đầu | Xuất cho các đơn | Nhận trả đạt | Vật lý cuối | Giữ còn hiệu lực cuối | Khả dụng cuối |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| AO-M | 2 | 2 | 1 | 1 | 0 | 1 |
| BT-500 | 1 | 1 | 0 | 0 | 0 | 0 |
| SO-A5 | 3 | 2 | 0 | 1 | 0 | 1 |

Nếu áo trả không đạt, số vật lý cuối của áo vẫn 1 nhưng phần không được bán là 1, nên khả dụng áo là 0. Quyền hoàn không tự thay đổi chỉ vì phân loại tồn khác, trừ khi chính sách trả của ca có điều kiện chất lượng khác đã được công bố. Đây là nhánh thay thế kết quả kiểm tra, không cộng thêm một áo trả vào ca chính.

### 7.6. Bản bàn giao và lý do chọn thiết kế

Một bản bàn giao của ca chính cần thể hiện đồng thời các kết luận sau, kèm đường dẫn chứng từ nội bộ tương ứng trong hệ thống được đặc tả:

| Phạm vi | Kết quả phải chứng minh | Điểm kiểm chứng khi gửi lại hoặc đến muộn |
| :--- | :--- | :--- |
| PI-A1 và bình cuối | H-A1 được K1 cấp đúng BT-500 × 1; O-A1 chỉ được nhận khi đủ cả AO-M × 2 | Bản truyền lại A1 không xin thêm bình hoặc áo |
| PI-B1 không đủ trọn bộ | B1 không có đơn được chấp nhận; chỉ có quyền sổ đã cấp cần nhả | Nhả H-B1/SO-A5 × 2 một lần, không nhả một bình chưa từng có |
| PI-B2 mua mới | Khách xác nhận riêng SO-A5 × 2, tổng 220.000; nguồn cấp H-B2 trước chấp nhận O-B2 | Lệnh nhả cũ B1 không tác động H-B2 dù cùng khách và mã hàng |
| Giá và quyền A10 | O-A1 chốt 750.000; giảm 80.000 được phân bổ áo 60.000 và bình 20.000; dùng một lượt mã | Tách kiện hoặc gửi lại không đổi phân bổ, phí hay số lượt mã |
| Thu và hoàn | C-A1 750.000, C-B2 220.000; RF-A1 thành công 270.000; thu ròng cả ca 700.000 | Một giao dịch báo lại không thành một khoản thu/hoàn mới |
| Thực hiện và nhận trả | Áo/bình/sổ cuối có vật lý và khả dụng 1/0/1 trong nhánh trả đạt; không còn quyền giữ hiệu lực | Chứng từ nhập trả riêng tăng đúng một áo, không mở lại H-A1 đã xuất |

Bốn lựa chọn thiết kế giải thích vì sao bộ kết quả này nhất quán:

1. **Phân xử từng nguồn nhưng kiểm tra cả bản:** K1 cấp bình cho A không đủ để chấp nhận A nếu áo hoặc điều kiện tiền còn thiếu. Cửa cuối bảo vệ lời hứa trọn bộ mà không biến mọi món thành cùng một nguồn tồn.
2. **Tách B1 khỏi B2:** danh tính và sự xác nhận mới chứng minh Bình chỉ mua sổ ở giá 220.000; giữ nguyên B1 giúp trả lời lần bấm cũ mà không phát sinh thêm đơn sổ hoặc hồi sinh bình đã thua.
3. **Ràng buộc tác động vào quyền gốc:** nhả H-B1 chỉ kết thúc phần sổ của bản đó. Nếu dùng khách và SKU làm phạm vi, tác vụ đến muộn có thể làm mất quyền của H-B2 và bán chồng cùng sổ.
4. **Giữ phân bổ giá và sổ tiền riêng:** trả áo dùng 270.000 đã chốt, còn việc nhập bán lại cần bằng chứng chất lượng. Một tác vụ hoàn không chứng minh hàng đã quay về và một chứng từ trả không chứng minh tiền đã hoàn.

**Nhánh ngoại lệ của chính ca:** T4 đã gửi nhả H-B1 nhưng mất phản hồi. B1 vẫn không được chấp nhận, còn nghĩa vụ nhả hiển thị chưa rõ; không nói “đã giải phóng” hoặc nhận B2 theo nguồn giả định. Với cách xử lý của ca, tra cứu hoặc gửi lại cùng căn cứ để xác minh nhả thành công rồi mới cho B2 đi qua kiểm tra nguồn. Nếu nguồn xác nhận đã nhả, thông báo T4 tới lại không nâng khả dụng thêm hai sổ; nếu chưa nhả thì tiếp tục xử lý đúng H-B1, không lấy H-B2 hoặc quyền của khách khác bù vào.

## 8. Nhánh ngược: Bình thắng bình và An muốn mua phần còn hàng

Giữ nguyên dữ kiện ban đầu nhưng nguồn cấp bình cho B1 trước. Khi ấy B1 đủ một bình và hai sổ, có thể được chấp nhận với tổng 420.000 nếu thỏa điều kiện tiền. A1 không đủ trọn bộ và không được biến thành đơn hai áo một cách âm thầm.

An có thể được đề xuất A2 gồm AO-M × 2. Vì tiền hàng còn 600.000, thấp hơn ngưỡng 700.000 nên A10 không áp dụng cho A2:

```text
Tiền hàng A2 = 2 × 300.000 = 600.000
Giảm A10 của A2 = 0
Phí giao A2 = 30.000
Tổng A2 = 630.000
```

Không lấy hai áo đã giảm 540.000 trong bản A1 rồi cộng phí để báo 570.000, vì A1 chưa được chấp nhận và điều kiện mã của phương án mới không còn. Cũng không nói “rẻ hơn 120.000” mà giấu việc giá thực trả mỗi áo tăng từ 270.000 trong báo giá đủ hàng lên 300.000 trong phương án thiếu bình.

Nếu An đồng ý A2, cần xác minh áo còn đủ và cấp quyền theo cơ chế đã chốt. Nếu ca chọn giải phóng A1 trước khi đề xuất lại thì không hứa áo vẫn được bảo vệ trong thời gian khách cân nhắc. Nếu muốn chuyển giữ tạm A1 sang A2 thì phải đặc tả rõ thao tác chuyển quyền, điều kiện hiệu lực và một cách tính duy nhất; không vừa giữ mới vừa quên giữ cũ.

Nếu A1 đã có khoản thu 750.000 dù chưa tạo cam kết, phải xử lý nó riêng. Bài này không mặc định được tự dùng 630.000 từ khoản cũ cho A2 hoặc hoàn chênh 120.000. Có thể thiết kế chuyển nghĩa vụ có xác nhận hoặc hoàn toàn bộ rồi thu mới, nhưng phải chốt một phương án, liên kết chứng từ và không thực hiện cả hai. Kết quả “thu thành công” không tự trao lại bình cho An.

## 9. Giải quyết tác động dở dang theo đúng chủ sở hữu

### 9.1. Bảng trách nhiệm tối thiểu

| Tác động dở dang | Cần xác minh | Kết quả hợp lệ | Sai lầm cần chặn |
| :--- | :--- | :--- | :--- |
| B đã giữ sổ nhưng không giữ được bình | Bản B đã chấp nhận chưa; quyền sổ nào còn hiệu lực | Dừng bản gốc và nhả đúng quyền tạm, hoặc đi phương án chuyển quyền đã đặc tả | Nhả cả quyền sổ mới của B2 vì cùng khách |
| A đã giữ bình nhưng còn thiếu điều kiện tiền | Thời hạn, trạng thái tiền, cửa chấp nhận và mô hình giữ | Chờ trong giới hạn hoặc dừng có bằng chứng, không hứa quá hạn | Giữ bình vô hạn chỉ vì khách còn mở trang |
| Có quyền mã tạm nhưng bản không được chấp nhận | Danh tính quyền, nguồn hạn mức và trạng thái dùng | Giải phóng đúng phần chưa tiêu thụ theo chính sách | Tăng lượt mã sau khi đơn đã dùng chỉ do một phản hồi cũ |
| Có khoản thu nhưng không thể chấp nhận | Khoản thu thật, trạng thái, nghĩa vụ hoàn và hướng xử lý đã chọn | Phục hồi được phép bằng nguồn mới, hoặc hoàn theo nghĩa vụ | Vừa phục hồi giao vừa hoàn toàn bộ vì hai tác vụ chạy độc lập |
| Không rõ lệnh giữ/nhả đã áp dụng | Tham chiếu nguồn, kết quả truy vấn, lần thử | Đối chiếu cùng danh tính; ghi chưa rõ đến khi có căn cứ | Tạo mã mới để “thử lại cho chắc” |

### 9.2. Phân biệt dừng tạo đơn và đóng mọi nghĩa vụ

B1 có thể đã dừng không tạo đơn nhưng vẫn còn tác vụ nhả sổ chưa xác nhận. Hệ thống có thể thông báo kết luận thương mại cho khách, đồng thời theo dõi nghĩa vụ nội bộ chưa xong. Không dùng nhãn “thất bại” để bỏ quên giữ treo.

Một hồ sơ có thể ghi:

```text
Kết luận lần mua: Không chấp nhận trọn bản B1
Nguyên nhân: Không được cấp quyền BT-500 × 1
Cam kết đơn: Không có
Giữ sổ: Đã yêu cầu giải phóng H-B1/SO-A5 × 2, đang chờ xác nhận
Tiền: Chưa thu
Phương án tiếp theo: Có thể đề xuất B2 sau khi kiểm tra điều kiện nguồn
```

Nếu hệ thống cho đề xuất khi tác vụ nhả cũ đang chờ, phải chống tổng giữ chồng của B1 và B2. Cách đơn giản trong ca chính là chỉ tạo B2 sau khi xác minh nhả B1 xong; hệ thống có thiết kế khác cần chứng minh không dùng hai quyền độc lập cho cùng phần mua.

## 10. Gửi lại, thay giỏ và sự kiện đến sai thứ tự

### 10.1. Danh tính mua khác danh tính từng lần truyền

| Tình huống | Cách hiểu đúng | Kết quả cần bảo vệ |
| :--- | :--- | :--- |
| PI-A1 gửi hai lần, cùng dữ kiện | Một lần xác nhận, nhiều lần truyền | Một kết luận, một bộ quyền hàng, một lượt mã, không khởi tạo thu lặp |
| PI-B1 gửi lại sau khi đã bị từ chối bình | Hỏi lại kết quả bản gốc | Không tự mua phần sổ hoặc giành bình bằng cách xét lại âm thầm |
| PI-B1 dùng lại nhưng bỏ bình | Cùng danh tính, nội dung nghiệp vụ khác | Báo xung đột; không sửa bản gốc |
| PI-B2 được khách xác nhận riêng | Một lần mua mới có liên kết bản trước | Kiểm tra nguồn/giá/quyền hiện tại; không coi là bản truyền lại B1 |
| Cùng khoản thu có thông báo mới | Một giao dịch thật có nhiều lần báo | Không cộng thêm tiền hoặc tạo lại đơn |

Không nhận diện mua mới chỉ bằng việc có mã khác. Một lỗi giao diện có thể sinh mã mới cho mỗi lần bấm lại. Cần thiết kế hành trình để khách biết đang chờ kết quả, xem đơn đã có hoặc xác nhận rõ mua thêm; khi bằng chứng chưa đủ thì không tự gộp hai ý định thật và cũng không tự coi mọi mã khác là hai ý định thật.

### 10.2. Kết quả cũ không được xóa quyền mới

Một tác vụ giải phóng B1 đến sau khi B2 đã được chấp nhận chỉ được tác động quyền gốc H-B1 còn được phép nhả. Không dùng khóa “khách Bình + SO-A5” rồi trừ/nhả mọi quyền của khách đó.

Tương tự, tác vụ hết hạn tạm của A1 không được nhả quyền đã chuyển thành quyền theo O-A1. Phải kiểm tra đúng quyền, phần số lượng, phiên bản và kết luận hiệu lực. Một mốc thời gian cũ không mạnh hơn một quyết định mới đã được chấp nhận đúng thẩm quyền.

### 10.3. Cùng món cuối có thể có nhiều người mua nối tiếp, không được chồng quyền

Nếu An hủy bình trước khi xuất và quyền được giải phóng hợp lệ, Bình có thể mua bình bằng một lần xác nhận mới. Lịch sử có hai bản mua liên quan bình không tự là lỗi. Lỗi là hai quyền hiệu lực chồng lên cùng nguồn hoặc bán hàng đã xuất mà chưa có nguồn bổ sung.

Bản B1 từng bị từ chối không tự hồi sinh khi bình vừa được nhả. Muốn có danh sách chờ hoặc tự đề nghị lại cần một chính sách riêng và bằng chứng chấp thuận; không suy từ việc B1 từng tới trước.

## 11. Hồ sơ bàn giao và thông điệp theo từng người nhận

### 11.1. Dữ liệu cần để trả lời “vì sao tôi chỉ mua được phần này?”

| Nhóm dữ liệu | Thông tin cần giữ | Câu hỏi giải thích được |
| :--- | :--- | :--- |
| Bản xác nhận | Danh tính, phiên bản, chủ thể, dòng, lượng, giá và sự đồng ý | Khách thực sự đồng ý mua tập hàng nào? |
| Nguồn và quyết định quyền | Nguồn đủ điều kiện, quyền cấp/từ chối, phạm vi lượng, hiệu lực | Ai có quyền với món bị tranh chấp? |
| Kết luận phương án | Trọn bộ/một phần, lý do, điều kiện bị thiếu | Vì sao giữ được sổ nhưng chưa tạo đơn? |
| Quan hệ bản mới | B2 thay đề xuất nào của B1, sự xác nhận mới | Vì sao tổng mới 220.000 không phải 420.000? |
| Giá và ưu đãi | Kết quả đủ điều kiện, phân bổ, phí, phiên quy tắc | Bỏ bình có làm mất mã hoặc đổi phí không? |
| Giữ–nhả–dùng | Tham chiếu quyền gốc, chứng từ từng tác động, số dư | Có giữ treo hoặc nhả hai lần không? |
| Tiền và hậu mãi | Nguồn thu, nghĩa vụ hoàn, lần thử và kết quả thật | Khách đã trả/được hoàn bao nhiêu, còn khoản nào chờ? |

Một phản hồi tạo đơn không nhất thiết phải mang toàn bộ lịch sử nội bộ. Nhưng phía vận hành phải lần được từ kết quả hiển thị về bằng chứng tương ứng; không dùng lời ghi chú thay cho trạng thái quyền hàng hay tiền.

### 11.2. Thông báo cho khách phải đúng phạm vi

Ví dụ phản hồi B1:

> Không thể xác nhận giỏ này vì bình BT-500 vừa hết phần hàng có thể cấp cho lần mua. Hai cuốn sổ chưa được đặt thành đơn. Bạn có thể kiểm tra phương án chỉ mua sổ trước khi xác nhận lại.

Khi đề xuất B2, cần hiển thị hai sổ, tổng 220.000, phí 20.000, bình bị loại khỏi đơn mới và thời điểm phải kiểm tra lại nguồn. Không nói “đã giữ chắc hai sổ” nếu quyền chưa được cấp hoặc đang chờ nhả của bản cũ.

Nhân viên hỗ trợ có thể xem trạng thái nhả H-B1, nhưng khách An không cần biết tên, số điện thoại hay nội dung giỏ của Bình. Bằng chứng tranh chấp không trao quyền truy cập dữ liệu của người mua khác.

## 12. Bộ tiêu chí nghiệm thu cho hai giỏ nhiều món

Mỗi ca kiểm thử cần khai báo nguồn ban đầu, chính sách mua thiếu, quy tắc ưu đãi, điều kiện tiền và điểm gián đoạn. Không chỉ kiểm tra một con số tổng cuối.

| # | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| 1 | Hai bản cùng yêu cầu một bình cuối | Cả hai đi qua cửa cấp quyền | Tổng quyền bình hiệu lực không vượt 1; mỗi bên có kết quả tra cứu được |
| 2 | A giữ áo nhưng chưa có bình, A trọn bộ | Phần BT-500 của A bị từ chối | A không được chấp nhận như đủ bản; xử lý đúng giữ tạm áo |
| 3 | B giữ sổ, không được cấp bình | B1 chốt dừng và lệnh nhả thành công | Chỉ H-B1/SO-A5 giảm 2; khả dụng sổ tăng 2, bình của A không đổi |
| 4 | H-B1 đã nhả 2 sổ | Cùng căn cứ nhả được gửi lại | Không tăng khả dụng thêm 2 lần nữa |
| 5 | B1 không được chấp nhận | Khách chưa xác nhận đề xuất B2 | Không có đơn sổ được chấp nhận hoặc khoản thu 220.000 mới |
| 6 | B2 đã được xác nhận riêng | Nguồn không còn đủ hai sổ | Không chấp nhận dựa trên đề xuất cũ; trả kết quả theo chính sách đã công bố |
| 7 | An mất bình trước chấp nhận, chọn A2 chỉ hai áo | Tính giá A2 với ngưỡng 700.000 | Tổng 630.000, không giữ ưu đãi 10% của giỏ chưa chấp nhận |
| 8 | O-A1 đã chấp nhận 750.000 | Kho tách thành hai kiện | Không tạo thêm đơn hoặc nhân phí 30.000 theo kiện |
| 9 | PI-A1 đã có O-A1 | Phản hồi mất rồi gửi lại cùng bản | Trả về O-A1, không giữ thêm, không trừ mã/khởi tạo thu lần hai |
| 10 | PI-B1 đã dừng với bình và sổ | Gửi lại PI-B1 nhưng bỏ bình | Trả xung đột nội dung, không viết đè kết luận B1 |
| 11 | Kết quả giữ bình chưa rõ | Nhận lần truyền lại | Tra cùng danh tính, không cấp thêm bằng mã mới hoặc báo chắc chắn chưa giữ |
| 12 | Quyền tạm A đã chuyển theo đơn | Tác vụ hết hạn của phiên tạm tới muộn | Không nhả quyền đang bảo vệ O-A1 |
| 13 | H-B1 đã đóng, H-B2 đang có hiệu lực | Tác vụ nhả cũ B1 tới lại | H-B2 không bị tác động dù cùng khách và SKU |
| 14 | B thua bình nhưng có khoản thu thật tới muộn | Đối chiếu tiền | Không tự lấy bình của A; theo một hướng phục hồi được phép hoặc hoàn, không cả hai |
| 15 | An trả một áo theo ca chính | Hoàn được xác nhận thành công rồi báo lại | Tổng hoàn vẫn 270.000; thu ròng O-A1 là 480.000 |
| 16 | Áo trả đã nhận nhưng chưa kiểm tra | Kho chưa có kết quả đạt | Không tăng khả dụng bán; tiền và trạng thái quyền giữ được theo dõi riêng |

Ngoài từng dòng, cần đối chiếu toàn ca: chỉ O-A1 và O-B2 được chấp nhận; B1 không thành một đơn thứ ba; tổng thu thực tế 970.000, hoàn 270.000, ròng 700.000; khả dụng cuối áo/bình/sổ lần lượt 1/0/1 trong nhánh trả đạt.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cần ghi vào yêu cầu |
| :--- | :--- | :--- |
| Thua một món thì báo cả giỏ hết hàng | Khách bỏ lỡ phần còn có thể mua và không hiểu kết quả | Hiển thị theo dòng, tách phần thiếu khỏi phương án mua mới |
| Giữ được vài món thì tự tạo đơn vài món | Khách không đồng ý mua thiếu hoặc chịu giá mới | Chốt chính sách và sự đồng ý trước khi chấp nhận phần còn hàng |
| Dùng cùng giá đã giảm của giỏ đủ hàng cho giỏ rút gọn | Sai ngưỡng mã, sai quà và sai tiền hoàn về sau | Tính phương án mới theo đúng điều kiện; giữ snapshot bản cũ để giải thích |
| Tách giao được coi là được bỏ món | Thay đổi cam kết thương mại không có căn cứ | Tách quyền đồng ý chia kiện khỏi quyền đồng ý giảm hàng |
| Nhả tồn theo khách và SKU | Tác vụ cũ phá quyền mới hoặc đơn khác cùng khách | Gắn đúng quyền gốc, phần lượng, nguồn và phiên hiệu lực |
| Nhả cả lượng yêu cầu dù chưa từng được cấp | Tạo hàng ảo cho bình đã bị từ chối | Nhả tối đa phần còn hiệu lực của quyền đã cấp, không theo mong muốn ban đầu |
| Đổi giữ tạm sang đơn bằng lệnh giữ mới độc lập | Món không tranh chấp bị trừ hai lần | Chứng minh chuyển quyền hoặc quan hệ bao hàm, chỉ một lần bảo vệ nguồn |
| Thấy phản hồi lỗi thì tạo danh tính mới để thử | Có thể tạo hai đơn, hai lần giữ hoặc hai lần thu | Khôi phục kết quả cùng ý định trước; mua mới cần xác nhận rõ |
| Chọn người thắng bằng thông báo tiền tới trước | Tiền đến chậm có thể phá quyền nguồn đã cấp hợp lệ | Dùng chính sách phân xử và nguồn có thẩm quyền đã chốt |
| Hết hạn mua gốc được coi là mọi nghĩa vụ đã xong | Giữ treo, mã treo hoặc tiền chưa hoàn bị bỏ quên | Theo dõi kết luận thương mại riêng với từng nghĩa vụ còn mở |
| Nhận trả là phục hồi giữ cũ | Khả dụng tăng sai hoặc phần hàng trở lại bị giữ vô hạn | Nhập trả và kiểm tra bằng chứng riêng, không mở lại quyền đã dùng |
| Chỉ kiểm tra không âm ở đầu đơn | Che lấp sai theo SKU, kho hoặc tác động tiền | Đối chiếu từng nguồn và từng sổ đơn–giữ–ưu đãi–thu/hoàn |

## Bài thực hành

Các bài dưới đây độc lập với ca An–Bình, không cộng số lượng hoặc tiền giữa các bài.

### Bài 1. Một nguồn giao nhau và ba quyền tạm

Kho có X = 1, Y = 4, Z = 3, không có dự phòng hoặc quyền cũ. Khách C yêu cầu X × 1 và Y × 2; khách D yêu cầu X × 1 và Z × 2. Cả hai chọn trọn bản xác nhận. H-C đã giữ Y × 2, H-D đã giữ Z × 2; nguồn cấp X × 1 cho H-D và từ chối C. Chưa xuất hàng, chưa thu tiền và không có ưu đãi.

Yêu cầu: ghi kết luận cho C/D; tính khả dụng sau khi C đã nhả đúng quyền; nêu tác động của lệnh nhả C gửi lại; giải thích vì sao không nhả X × 1 cho C.

<details>
<summary>Tự đối chiếu bài 1</summary>

D có đủ X1/Z2 và có thể tiếp tục qua các điều kiện còn lại của cửa chấp nhận. C không đủ trọn bản nên chưa được chấp nhận một đơn Y2. Nếu C dừng, nhả H-C/Y2; C không có quyền X nên không có gì để nhả trên X.

Sau khi nhả C, khả dụng X/Y/Z = 0/4/1. Quyền hiệu lực H-D vẫn là X1/Z2. Lệnh nhả lại cùng quyền và căn cứ phải trả kết quả đã xử lý, không nâng Y lên 6. Đây là bảo toàn nguồn, không phải quyết định cho C được tự mua Y bằng bản cũ.

</details>

### Bài 2. Bỏ món khan hiếm làm mất điều kiện giảm

Khách E xác nhận hai sản phẩm P giá 250.000 mỗi chiếc và một Q giá 200.000. Mã giảm 70.000 chỉ áp dụng khi tiền hàng từ 650.000; ca phân bổ mức giảm theo giá trị hàng. Phí giao cố định 20.000. E chưa được chấp nhận đơn và chưa thu tiền. Q cuối thuộc người khác; E muốn xem phương án chỉ mua P × 2.

Yêu cầu: tính tổng của giỏ gốc và bản rút gọn; chỉ ra dữ kiện phải xác nhận lại; có được lấy phần giảm 50.000 dự kiến của hai P để tiếp tục dùng không? Nếu E đồng ý và mua bản mới rồi trả một P, chính sách bản mới hoàn theo giá thực trả, không hoàn phí, hãy tính hoàn.

<details>
<summary>Tự đối chiếu bài 2</summary>

Giỏ gốc có tiền hàng 700.000, giảm 70.000 và phí 20.000, tổng 650.000. Phân bổ dự kiến của P là 50.000 và Q là 20.000, nhưng bản gốc chưa thành cam kết.

Bản mới chỉ P2 có tiền hàng 500.000, dưới 650.000 nên không dùng mã; tổng mới 520.000. Không được giữ mức giảm 50.000 của tập hàng chưa chấp nhận. Cần khách xác nhận số lượng, mã không còn áp dụng, tiền hàng 500.000, phí 20.000, tổng 520.000 và điều kiện nguồn còn hiệu lực.

Sau khi bản mới được chấp nhận, mỗi P thực trả 250.000. Trả một P đủ điều kiện hoàn 250.000, không phải 225.000 dự kiến của giỏ gốc. Nếu đã thu 520.000 và hoàn thành công, thu ròng còn 270.000 = P còn giữ 250.000 + phí 20.000.

</details>

### Bài 3. Không phải phần còn hàng nào cũng được mua rời

Nguồn chung chỉ còn một bộ điều khiển M. Khách F muốn M1, cảm biến N2 và túi T1; khách G muốn M1 và pin B3. Nguồn N/T/B đều đủ. Quy tắc cửa hàng nêu N chỉ bán trong bộ M + N2, không bán rời; túi T bán riêng. F chỉ chấp thuận đủ bộ M + N2 hoặc không mua bộ; F cho phép đề xuất túi riêng nhưng chưa đồng ý giá mới. G thắng quyền M.

Yêu cầu: xác định nhóm không thể tiếp tục của F; một đơn F chỉ có N2/T1 có hợp lệ không; nếu N2/T1 đã giữ tạm thì xử lý thế nào khi dừng bản gốc; viết hai tiêu chí nghiệm thu bảo vệ ý định của F.

<details>
<summary>Tự đối chiếu bài 3</summary>

M + N2 là nhóm bắt buộc. F không có M nên không thể chấp nhận N2 như phần mua còn lại. Túi là một phương án độc lập có thể đề xuất, nhưng chưa là đơn được khách đồng ý. Đơn N2/T1 không hợp lệ vì vừa phá quy tắc sản phẩm, vừa không có sự chấp thuận phù hợp.

Khi bản gốc dừng, phải xử lý các quyền tạm N2 và T1 của chính bản đó. Trong mô hình giải phóng rồi xác nhận mới, nhả cả hai phần, sau đó kiểm tra lại nguồn khi F xác nhận túi. Nếu thiết kế giữ tiếp T1 cho đề xuất cần quy tắc và thời hạn riêng; không để giữ vô hạn.

Hai tiêu chí mẫu:

- Cho trước G đã có M và F không có quyền M, khi đánh giá phương án F, thì không có đơn được chấp nhận chứa N2 đứng riêng, vì N phụ thuộc bộ.
- Cho trước túi chỉ là đề xuất và F chưa xác nhận, khi phản hồi đề xuất được phát hành hoặc gửi lại, thì không tạo đơn/thu tiền túi; bản gốc và quyền tạm được theo dõi đúng kết luận đã chốt.

</details>

### Bài 4. Tiền đã thu của người thua và một phương án mua mới

Khách H muốn hai áo cùng một bình cuối; giá đủ hàng đã duyệt là 750.000 theo chính sách của ca chính. Nguồn chỉ cấp hai áo tạm cho H, bình thuộc khách J. Một lỗi trình tự khiến khoản `C-H1` đã thu thật 750.000 trước khi kết luận H không đủ hàng. Cửa hàng chốt hướng xử lý: dừng bản H1, giải phóng quyền áo H1, hoàn toàn bộ khoản thu H1; không dùng khoản đó chuyển sang bản mới. H muốn mua riêng hai áo với tổng 630.000, nhưng chưa xác nhận lần mua mới. Lệnh hoàn RF-H1 đang chờ, có một thông báo “thu thành công” cũ đến lại.

Yêu cầu: lập trạng thái đơn–hàng–tiền hiện tại của H; xác định những gì thông báo thu cũ không được làm; tính tổng thu/hoàn/ròng nếu sau đó RF-H1 thành công, H xác nhận H2 riêng và H2 thu thành công 630.000; nêu kiểm soát đối với lần gửi lại RF-H1 và H2.

<details>
<summary>Tự đối chiếu bài 4</summary>

H1 có kết luận không chấp nhận trọn bản, không có quyền với bình. Quyền áo tạm phải được giải phóng theo đúng H1 và xác minh kết quả, không mặc định nhả đã xong chỉ vì đã gửi lệnh. C-H1 là khoản thu thật 750.000; nghĩa vụ hoàn 750.000 còn mở, RF-H1 đang chờ. H2 mới là ý định đang cân nhắc nên chưa có đơn mới hoặc khoản thu mới được phép suy ra từ đề xuất.

Thông báo cũ của C-H1 không tạo thêm thu, không làm H1 được chấp nhận, không lấy bình của J và không hủy hướng hoàn đã chốt. Không tạo RF khác độc lập trong khi RF-H1 chưa rõ kết quả chỉ để thử lại.

Trong diễn tiến sau đã nêu, tổng thu thành công là 750.000 + 630.000 = 1.380.000; tổng hoàn thành công là 750.000; thu ròng là 630.000, thuộc nghĩa vụ H2. Không vừa hoàn toàn bộ H1 vừa chỉ thu chênh hoặc coi 630.000 đã được chuyển từ H1, vì như vậy hồ sơ không còn khớp hướng xử lý đã chọn.

RF-H1 gửi lại phải giữ đúng nghĩa vụ và hạn mức; thông báo thành công lặp không làm tổng hoàn vượt 750.000. H2 gửi lại cùng danh tính và dữ kiện trả đúng kết quả H2, không giữ thêm áo hoặc thu thêm 630.000. H2 có đủ nguồn mới và giá khách duyệt mới là điều kiện để được chấp nhận, không phải việc H1 từng giữ được áo.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai món không giao nhau về tồn vẫn có thể không được chấp nhận độc lập khi món chung bị thiếu?
2. Sự đồng ý tách giao có đủ để bỏ một sản phẩm và chốt giá mới không? Cần kiểm tra căn cứ nào?
3. Một quyền bình đã cấp cho A có bảo đảm A được chấp nhận toàn giỏ không? Vì sao?
4. Vì sao cần giữ kết luận B1 ngay cả sau khi B2 đã mua sổ thành công?
5. Thông báo nhả quyền cũ đến sau một lần mua mới phải được giới hạn theo dữ liệu nào?
6. Vì sao trường hợp bỏ bình trước chấp nhận có thể làm áo mất giảm giá, trong khi trả áo của đơn đã chấp nhận vẫn hoàn theo phân bổ gốc?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Khả dụng chỉ trả lời nguồn có đủ hay không. Hai món có thể thuộc cùng bộ bắt buộc, cùng điều kiện ưu đãi hoặc cùng giới hạn khách chấp thuận; phải kiểm tra nhóm phụ thuộc và phương án mua, không chỉ giữ được từng SKU.
2. Không. Tách giao giữ nguyên tập hàng đã mua, còn bỏ món làm thay đổi cam kết. Cần sự đồng ý mua thiếu, điều kiện giá/ưu đãi/phí và giới hạn thay đổi đã được duyệt; vượt giới hạn phải xác nhận lại.
3. Không. A còn cần đủ quyền hiệu lực cho áo, đúng giá và quyền ưu đãi, thỏa điều kiện tiền và đúng bản xác nhận. Quyền với một nguồn không thay thế cửa chấp nhận cả phương án.
4. B1 giải thích vì sao lần xác nhận gốc không được nhận và quyền dở dang nào thuộc bản đó. Nếu viết đè B1 thành B2, bản gửi lại cũ có thể thành mua mới hoặc khiến người vận hành nhầm bình vẫn thuộc một đơn đang chờ.
5. Phải gắn quyền gốc, phần số lượng, nguồn, căn cứ nghiệp vụ và phiên hiệu lực. Cùng khách và SKU không đủ vì B1 và B2 có thể dùng hai quyền khác nhau; tác vụ cũ không được nhả quyền bảo vệ bản mới.
6. Trước chấp nhận, tập hàng mới phải được định giá và xác nhận theo điều kiện còn hiệu lực. Sau chấp nhận, tiền hoàn theo cam kết và chính sách trả của đơn; trong ca này chính sách giữ phân bổ gốc nên không xét lại ngưỡng mã. Không dùng một quy tắc cho cả hai thời điểm.

</details>

## Checklist nghiệm thu

- [ ] Khoanh đúng SKU, kho và bể nguồn giao nhau; không cộng hai tên kho cùng trỏ một nguồn vật lý.
- [ ] Mỗi bản xác nhận ghi rõ trọn bộ hoặc phạm vi mua một phần khách đã chấp thuận, không suy từ quyền tách giao.
- [ ] Nhận diện nhóm sản phẩm, combo và điều kiện ưu đãi bắt buộc đi cùng trước khi đề xuất phần còn hàng.
- [ ] Cửa chấp nhận kiểm tra đủ mọi quyền bắt buộc còn hiệu lực, giá đã duyệt và điều kiện tiền, không chỉ món tranh chấp.
- [ ] Tổng quyền hiệu lực trên món cuối không vượt nguồn được phép phân phối; phần giữ tạm và quyền theo đơn không bị trừ chồng.
- [ ] Bản bị từ chối ghi kết quả từng dòng và nghĩa vụ còn mở; chỉ nhả phần đã được cấp của đúng quyền gốc.
- [ ] Đề xuất mua thiếu tính lại hàng, mã, quà và phí; chưa có xác nhận phù hợp thì không tự tạo đơn hoặc thu mới.
- [ ] Bản mua mới liên kết bản cũ nhưng được kiểm tra lại nguồn; bản gửi lại cũ vẫn trả đúng kết luận cũ.
- [ ] Ca mất phản hồi giữ/nhả có đường đối chiếu cùng danh tính; không dùng mã mới để thực hiện thêm tác động chưa rõ.
- [ ] Tác vụ hết hạn hoặc nhả cũ không tác động quyền đã chuyển theo đơn hoặc quyền mới của cùng khách/SKU.
- [ ] Ca tiền muộn chốt một hướng xử lý có bằng chứng; hoàn đang chờ không tạo quyền hoàn độc lập thứ hai và không lấy hàng đã hứa cho người khác.
- [ ] Đối chiếu ca chính thu 970.000, hoàn 270.000, ròng 700.000 và khả dụng áo/bình/sổ 1/0/1; nhánh khác được tính riêng.

## Ghi nhớ

Một bản đặc tả đạt yêu cầu phải giải thích được cả món tranh chấp lẫn phần còn lại của mỗi giỏ: khách đồng ý mua gì, quyền nào thực sự được cấp, khi nào bản mua được chấp nhận, thay đổi nào cần xác nhận lại và tác động dở dang nào còn phải xử lý. Bảo vệ bình cuối là một điều kiện; bảo vệ trọn vẹn hàng, tiền và quyền lợi của cả hai lần mua mới là kết quả cần bàn giao.

## Tài liệu tham khảo

1. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra cách phân biệt hàng sẵn bán, đã cam kết và không được bán để đối chiếu phạm vi nguồn khi hai giỏ dùng chung một món; không suy chính sách mua thiếu của cửa hàng từ tên trạng thái nền tảng.
2. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra cách phân biệt yêu cầu gửi lại với nội dung đã thay đổi và phạm vi chống tác động lặp. Bảo đảm của API không thay thế danh tính lần mua, sổ giữ tồn hoặc hạn lưu bằng chứng nghiệp vụ của nhà bán.
3. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra hoàn một phần, giới hạn theo khoản thu gốc và kết quả hoàn để đối chiếu tiền của bản mua không được chấp nhận. Các con số ưu đãi, phí và chính sách trả của bài là giả định ca, không phải quy tắc của Stripe.
