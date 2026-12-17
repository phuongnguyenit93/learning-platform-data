# Phân tích hủy một thành phần làm thay đổi điều kiện của bộ

> **Trọng tâm bài học:** Xác định đúng bộ và phần số lượng bị hủy, rồi lần theo điều kiện giá bộ, mã giảm và quà để tính nghĩa vụ mới của từng dòng còn giữ. **Nguyên tắc cốt lõi:** Chỉ xác nhận thay đổi theo chính sách đã chốt và chấp thuận cần thiết; tiền hoàn dựa trên số thực thu cùng các khoản hoàn đã thành công hoặc đang chờ, không phải giá niêm yết của món bỏ đi.

## Mục tiêu học tập

- Phân biệt hủy thành phần chưa thực hiện, trả hàng đã giao và thay đổi cấu hình bộ; xác định đúng bộ, dòng và lượng có thể xử lý.
- Lập bảng phụ thuộc để chỉ ra giá bộ, mã theo ngưỡng, quà và những dòng còn giữ bị tác động bởi một yêu cầu hủy.
- Tính nghĩa vụ mới, số được hoàn hoặc cần thu thêm bằng bản chốt giao dịch và chính sách theo nguyên nhân hủy.
- Thiết kế báo giá, chấp thuận, phiên bản đơn và kết quả thực hiện tách biệt để không hủy hoặc hoàn trùng khi yêu cầu gửi lại.
- Viết tiêu chí nghiệm thu có số tiền, số lượng và trạng thái quan sát được cho hủy nối tiếp, tranh chấp tồn cuối và thanh toán đến muộn.

Một khách đã mua combo gồm máy xay và bình đựng. Sau đó khách muốn hủy riêng bình. Nếu hệ thống chỉ lấy giá bình rồi trừ khỏi tổng đơn, kết quả có thể sai: máy xay còn lại có thể không còn được hưởng giá combo, mã giảm theo ngưỡng có thể mất điều kiện, quà đi kèm có thể phải bỏ và tiền khách đã trả có thể khác số tiền cần hoàn.

Bài học tập trung vào quyết định nghiệp vụ ở thời điểm **hủy một phần trước khi hoàn tất giao phần đó**. Mục tiêu không phải tìm một công thức hoàn tiền dùng cho mọi cửa hàng, mà là đặc tả đủ rõ: phần nào được hủy, điều kiện nào phải xét lại, quyền lợi nào được bảo lưu, khách đồng ý với thay đổi nào và các dòng đơn hàng còn nghĩa vụ gì sau quyết định. Các chính sách trong ví dụ là giả định học tập của từng tình huống, không phải quy định áp dụng chung.

## 1. Hủy thành phần khác với xóa một dòng hàng

### 1.1. Bốn đối tượng phải phân biệt

| Đối tượng | Ví dụ | Vì sao quan trọng khi hủy |
|---|---|---|
| Bộ thương mại | Combo làm đồ uống có giá bán 900.000đ | Là cam kết về thành phần, giá và điều kiện mua cùng nhau |
| Thành phần của bộ | Một máy A và một bình B | Quyết định nghĩa vụ hàng, lượng giữ chỗ và khả năng hủy riêng |
| Dòng tiền của thành phần | A được phân bổ 540.000đ, B được phân bổ 360.000đ | Là căn cứ giải thích tiền của giao dịch gốc, không nhất thiết là giá sau khi phá bộ |
| Đơn vị thực hiện | A đã giao, B đang chờ kho xác nhận | Quyết định còn có thể hủy hay phải chuyển sang quy trình trả hàng |

Một dòng hiển thị “Combo A+B × 2” có thể đại diện cho hai bộ vật lý. Hủy một B không đồng nghĩa với hủy cả hai bộ, cũng không đương nhiên làm mất ưu đãi của B còn lại.

**Hủy** làm giảm nghĩa vụ cung cấp một phần hàng chưa được thực hiện, sau khi điều kiện hủy được chấp nhận. **Trả hàng** xử lý phần đã giao và được yêu cầu nhận lại. Khi khách gọi thao tác “hủy” nhưng hàng đã đến tay khách, hệ thống phải nhận biết trạng thái thực hiện thật; không được giải phóng lượng tồn đã xuất như thể hàng vẫn nằm trong kho.

### 1.2. Ba câu hỏi độc lập

1. **Có cho hủy riêng không?** Bộ có thể yêu cầu mua nguyên bộ, hoặc chỉ cho hủy riêng trước một mốc xử lý đã công bố.
2. **Sau khi hủy, phần còn lại được tính theo quyền nào?** Giữ giá phân bổ cũ, chuyển sang giá mua lẻ đã chốt theo chính sách, hay đưa vào một cấu hình bộ còn hợp lệ khác?
3. **Cần điều chỉnh tiền và hàng bao nhiêu?** Giảm giá trị đơn không đồng nghĩa với hoàn ngay đúng số đó, vì khách có thể chưa trả, chỉ trả một phần hoặc đang có khoản hoàn chờ xử lý.

Không gộp ba câu này thành một cờ `allowPartialCancel`. Cho phép gửi yêu cầu không có nghĩa là tự động chấp nhận mọi mức hoàn hoặc cho phép kho dừng phần đã giao cho đơn vị vận chuyển.

## 2. Chốt đơn vị bị tác động trước khi tính lại quyền lợi

### 2.1. Gắn mỗi thành phần vào đúng bộ

Giả sử đơn có hai bộ A+B, mỗi bộ giá 900.000đ. Cần mô tả được cấu trúc nghiệp vụ tương đương:

```text
Đơn O-208
  Bộ K1: A1 × 1, B1 × 1
  Bộ K2: A2 × 1, B2 × 1
Yêu cầu C-01: hủy B1 × 1 thuộc K1
```

Nếu hệ thống lưu số lượng gộp A × 2 và B × 2, vẫn phải có cách truy vết phần số lượng nào thuộc K1, phần nào thuộc K2. Không nhất thiết giao diện phải hiện mã từng đơn vị, nhưng phép tính và kết quả xử lý phải chỉ ra được bộ nào bị phá điều kiện.

Các lựa chọn như “hủy đơn vị chưa lấy hàng trước” hoặc “chọn cách còn hợp lệ có lợi nhất cho khách” là **quy tắc phân bổ yêu cầu hủy** cần được chốt. Không để thứ tự bản ghi trong hệ thống tự quyết định quyền lợi.

### 2.2. Phạm vi lan truyền của thay đổi

| Phạm vi điều kiện | Hủy một thành phần có thể làm thay đổi gì? | Không được tự suy diễn |
|---|---|---|
| Trong một bộ cụ thể | Bộ K1 không còn đủ A+B | K2 còn đủ hàng cũng phải mất giá bộ |
| Nhóm mua đủ số lượng | Nhóm còn ba món không còn mức giảm dành cho bốn món | Mọi sản phẩm trong đơn đều mất giảm |
| Quà theo bộ | Bộ không còn hợp lệ có thể mất suất quà của bộ đó | Thu hồi tất cả quà của những bộ khác |
| Mã giảm theo tổng tiền đủ điều kiện | Tổng tiền sau thay đổi có thể xuống dưới ngưỡng | Dùng cả phí giao hoặc mặt hàng bị loại để bù ngưỡng |
| Phí giao theo điều kiện thương mại | Phần hàng còn lại có thể không đạt ngưỡng miễn phí | Tự cộng phí mà chưa có chính sách và thông báo |

Cần đi theo **quan hệ điều kiện thực tế**, không theo việc các dòng cùng nằm trong một đơn. Khi một điều kiện cấp đơn bị mất, ảnh hưởng có thể vượt ra ngoài bộ bị hủy; đó là lý do phải lập đồ thị phụ thuộc quyền lợi, nhưng vẫn không được tính lại tất cả theo giá hiện hành.

## 3. Dùng cam kết đã chốt và xác định nguyên nhân hủy

### 3.1. Giữ dấu vết của giao dịch gốc

Tại thời điểm đặt hàng, cần có bản chốt đủ để giải thích:

- Thành phần, số lượng và cấu hình khách đã chọn trong từng bộ.
- Giá bán bộ, giá tham chiếu dùng cho cơ chế tách bộ nếu có, cách phân bổ xuống thành phần.
- Mã giảm, nhóm hàng được nhận giảm, nền xét ngưỡng và số giảm đã phân bổ.
- Quà tặng, điều kiện được quà và phương án xử lý khi điều kiện bị mất.
- Chính sách hủy riêng, thời điểm áp dụng, cách xử lý phí, thuế hoặc khoản khác trong phạm vi bán hàng.
- Sự chấp thuận liên quan của khách và phiên bản chính sách đã áp dụng.

Trong bài này, “giá mua lẻ theo bản chốt” là mức giá mà chính sách của giao dịch đã xác định để dùng nếu bộ bị tách. Nó **không mặc nhiên bằng** giá đang hiển thị hôm nay, cũng không nhất thiết bằng một giá gạch ngang phục vụ quảng cáo.

Ví dụ, A hiện tăng từ 600.000đ lên 650.000đ. Nếu chính sách khi mua quy định dùng giá tham chiếu 600.000đ khi khách chủ động tách bộ, yêu cầu hủy hôm nay vẫn phải tính bằng 600.000đ. Ngược lại, nếu giao dịch không hề chốt quyền chuyển sang giá mua lẻ, không được tự tạo quyền đó chỉ vì hệ thống có lưu giá lẻ.

### 3.2. Nguyên nhân là dữ liệu có ảnh hưởng tài chính

| Nguyên nhân | Câu hỏi phải chốt | Ví dụ chính sách minh họa |
|---|---|---|
| Khách đổi ý | Có cho tách bộ không, có tính lại phần còn giữ không? | Cho hủy B trước khi lấy hàng; A chuyển về giá mua lẻ theo bản chốt nếu khách chấp thuận |
| Bên bán thiếu hoặc làm hỏng B | Có bảo lưu quyền lợi cho phần A còn giao được không? | Giữ giá ròng đã phân bổ cho A, hoàn phần B; không phạt khách vì lỗi bên bán |
| Một phần không đủ điều kiện giao | Có phương án thay thế hoặc giao phần còn lại không? | Đưa ra báo giá mới và phương án hủy toàn bộ phần chưa thực hiện |
| Khách sửa biến thể B | Đây là hủy B và đặt B mới, hay thay trong bộ cùng điều kiện? | Chỉ giữ giá bộ nếu biến thể mới thuộc cấu hình hợp lệ và được chấp nhận trước khi thay |

Đây là những **phương án cần được doanh nghiệp phê duyệt**, không phải thuật toán được quyền chọn tùy tình huống. Nếu chính sách phân biệt nguyên nhân, cần lưu người xác nhận nguyên nhân và bằng chứng đủ cho đối soát. Không đổi mã từ “thiếu hàng” thành “khách yêu cầu” chỉ để áp dụng một mức hoàn thấp hơn.

### 3.3. Khuyến mãi hết hạn không tự làm mất quyền đã mua

Việc chiến dịch kết thúc sau thời điểm đặt đơn không tự động hủy ưu đãi của đơn cũ. Cần phân biệt:

- Điều kiện phải đúng **khi đặt hàng**, như chiến dịch đang mở.
- Điều kiện phải còn đúng **sau khi khách chủ động sửa đơn**, như giữ đủ cặp A+B theo chính sách đã chốt.
- Điều kiện được **bảo lưu theo nguyên nhân**, như thiếu hàng từ bên bán.

Một yêu cầu hủy có thể kích hoạt xét lại điều kiện thứ hai mà không cho phép áp lại toàn bộ điều kiện thứ nhất bằng dữ liệu hiện tại.

## 4. Chọn rõ chính sách xử lý bộ không còn hợp lệ

### 4.1. Bốn cơ chế thường cần phân biệt

| Cơ chế | Phần khách giữ lại được tính thế nào? | Hệ quả đối với đặc tả |
|---|---|---|
| Bảo lưu giá ròng đã phân bổ | Giữ tiền của những thành phần không hủy | Dễ đối chiếu; phải nêu rõ ưu đãi nào được bảo lưu ở cấp đơn |
| Tính lại theo giá mua lẻ đã chốt | Bỏ cấu hình bộ của phần bị phá, xác định lại giá phần còn giữ | Phải công bố giá thay thế, thứ tự tính và quyền chấp thuận |
| Chuyển sang cấu hình bộ còn hợp lệ | Tìm một cấu hình khác được phép theo chính sách giao dịch | Phải quy định có tự chuyển không, ưu tiên nào và dùng phiên bản giá nào |
| Không cho hủy riêng | Từ chối phạm vi yêu cầu, đề xuất phương án được phép | Không được giải phóng một phần hàng hoặc hoàn một phần khi quyết định vẫn là từ chối |

“Mất giá combo” mới là mô tả hiện tượng, chưa phải quy tắc đủ để phát triển và nghiệm thu. Cần biết giá nào thay thế, có xét lại mã cấp đơn không, phần đã giao xử lý ra sao và khách nhìn thấy mức điều chỉnh ở đâu.

### 4.2. Thứ tự tính phải có điểm kết thúc

Với chính sách tính lại, có thể đặc tả trình tự sau:

1. Trừ số lượng được chấp nhận hủy khỏi các bộ và dòng liên quan.
2. Xác định từng bộ còn hợp lệ hay bị phá theo cấu hình đã chốt.
3. Áp cơ chế giữ giá, tách bộ hoặc chuyển cấu hình đã được phép.
4. Tính nền tiền đủ điều kiện của phần hàng còn lại.
5. Xét lại các ưu đãi cấp đơn được phép xét lại; phân bổ kết quả mới cho phần còn lại.
6. Xử lý quà, phí và khoản liên quan theo đúng phiên bản chính sách.
7. Xác định tổng nghĩa vụ mới và đối chiếu số tiền thực thu, hoàn thành công, hoàn đang chờ.

Nền xét ngưỡng phải được xác định ở một bước cụ thể. Ví dụ: ngưỡng mã được xét **sau giá bộ, trước chính mã đó**, chỉ trên hàng đủ điều kiện. Không vừa dùng kết quả sau giảm để xét lại ngưỡng của chính mã theo một vòng lặp không có quy tắc dừng, vừa cho ra kết quả khác giữa màn hình và sổ đơn.

Đối với cơ chế bảo lưu, không áp lại bước 5 một cách máy móc. Nếu chính sách đã bảo lưu cả phần mã được phân bổ cho những dòng còn giữ, phải giữ đúng phần đó. Nếu chỉ bảo lưu giá bộ nhưng mã cấp đơn vẫn phải xét lại, cần ghi thành một nhánh khác, không gọi chung là “giữ nguyên giá”.

## 5. Ví dụ hoàn chỉnh: hủy B làm mất giá bộ và mất ngưỡng mã

### 5.1. Dữ kiện gốc

Tình huống độc lập sau đây dùng tiền Việt Nam nguyên đồng. Không có phí giao, thuế tách riêng, điểm thưởng, thẻ quà tặng hoặc khoản điều chỉnh khác.

- Bộ K1 gồm A × 1 và B × 1.
- Giá mua lẻ theo bản chốt: A = 600.000đ, B = 400.000đ.
- Giá bán bộ = 900.000đ, phân bổ theo tỷ trọng 600:400 nên A = 540.000đ, B = 360.000đ.
- Ngoài bộ có C × 1, giá 300.000đ; C cũng thuộc phạm vi được dùng mã.
- Mã M120 giảm 120.000đ nếu nền hàng đủ điều kiện sau giá bộ, trước mã đạt ít nhất 1.200.000đ.
- Khoản giảm cấp đơn được phân bổ theo tỷ trọng nền nhận giảm.
- Khách đã trả đủ. Tất cả hàng chưa lấy khỏi vị trí kho và yêu cầu hủy đang trong thời hạn cho phép.
- Chính sách khách chủ động tách bộ: dùng giá mua lẻ theo bản chốt cho thành phần còn giữ của bộ bị phá; xét lại M120; cần khách chấp thuận báo giá trước khi xác nhận.

Nền nhận mã ban đầu: 900.000 + 300.000 = 1.200.000đ, đạt đúng ngưỡng.

| Dòng | Giá sau cơ chế bộ, trước mã | Phần M120 | Tiền ròng gốc |
|---|---:|---:|---:|
| A thuộc K1 | 540.000đ | 54.000đ | 486.000đ |
| B thuộc K1 | 360.000đ | 36.000đ | 324.000đ |
| C mua riêng | 300.000đ | 30.000đ | 270.000đ |
| **Tổng** | **1.200.000đ** | **120.000đ** | **1.080.000đ** |

Không cộng thêm dòng giá bộ 900.000đ vào bảng trên, vì 540.000đ + 360.000đ đã chính là giá bộ. Dòng bộ trên giao diện có thể là dòng cha; không vì vậy mà tạo nghĩa vụ tiền lần thứ hai.

### 5.2. Khách yêu cầu hủy B

K1 còn A nên không còn đủ cấu hình A+B. Theo chính sách đã nêu:

```text
A còn giữ: giá mua lẻ theo bản chốt = 600.000đ
C không bị hủy:                         300.000đ
Nền xét lại M120:                       900.000đ
900.000đ < 1.200.000đ => M120 không còn áp dụng
Tổng nghĩa vụ mới:                      900.000đ
Đã thu:                              1.080.000đ
Hoàn thêm:                             180.000đ
```

Khách không được hoàn 400.000đ chỉ vì đó là giá mua lẻ của B. Khách cũng không được hoàn 324.000đ trong **nhánh chính sách tính lại này**, vì 324.000đ là tiền ròng gốc của B, chưa tính phần quyền lợi mất trên những món còn giữ.

Giải thích chênh lệch bằng một cầu nối đối soát:

| Thành phần điều chỉnh | Số tiền |
|---|---:|
| Tiền ròng gốc của B được bỏ | 324.000đ |
| A chuyển từ nền giá bộ 540.000đ về giá mua lẻ 600.000đ | Trừ khỏi mức hoàn 60.000đ |
| Phần mã cũ của A không còn được giữ | Trừ khỏi mức hoàn 54.000đ |
| Phần mã cũ của C không còn được giữ | Trừ khỏi mức hoàn 30.000đ |
| **Hoàn thực tế** | **180.000đ** |

Phần mã 36.000đ của B đã nằm trong cách tính tiền ròng B = 360.000 − 36.000 = 324.000đ. Không được trừ thêm 36.000đ lần nữa. Tương tự, không được trừ cả ưu đãi bộ 100.000đ: phần 40.000đ tương ứng với B không còn là quyền lợi của hàng khách giữ.

Màn hình xác nhận nên cho thấy B được hủy, A tăng nghĩa vụ 114.000đ, C tăng nghĩa vụ 30.000đ và số hoàn cuối cùng 180.000đ. Chỉ hiển thị “hủy B: hoàn 180.000đ” không đủ giải thích vì sao số tiền khác tiền ròng B trong đơn gốc.

### 5.3. Nếu B bị bên bán thiếu hàng

Xét **cùng giao dịch gốc**, nhưng nguyên nhân thay đổi và chính sách minh họa quy định bảo lưu cả tiền ròng của A, C cho khách khi bên bán thiếu B:

```text
A còn giữ theo tiền ròng gốc: 486.000đ
C còn giữ theo tiền ròng gốc: 270.000đ
Nghĩa vụ còn lại:             756.000đ
Hoàn: 1.080.000 − 756.000 =   324.000đ
```

Đây là **nhánh thay thế**, không cộng 324.000đ vào 180.000đ của nhánh khách đổi ý. Cũng không kết luận mọi trường hợp thiếu hàng đều phải dùng con số này: kết quả đúng vì bài đã nêu rõ chính sách bảo lưu tương ứng.

### 5.4. Nếu khách không đồng ý báo giá mới

Không xác nhận hủy B, không giải phóng chỗ giữ B, không tạo hoàn 180.000đ. Đưa khách về trạng thái có thể lựa chọn: giữ yêu cầu mua ban đầu nếu vẫn thực hiện được, hoặc đề nghị một phạm vi hủy khác còn được phép. Nếu một phần đã được kho xử lý trong lúc khách cân nhắc, phải báo giá và kiểm tra khả năng hủy lại; không giữ quyền chấp thuận vô thời hạn trên trạng thái cũ.

### 5.5. Sản phẩm mẫu: sổ quyết định từ yêu cầu đến đối soát xong

Bổ sung định danh cho **đúng nhánh khách chủ động ở mục 5.2**: đơn O-CS05 phiên bản 7, bộ K1, yêu cầu C-CS05, báo giá Q-CS05. B là đơn vị cuối đang được giữ cho O-CS05; A, B, C đều chưa được lấy. Chỉ có một khoản thu thành công 1.080.000đ, chưa có khoản hoàn nào. Các mốc dưới đây là một lịch sử nối tiếp, không phải nhiều ca để cộng các mức hoàn lại với nhau. Trong cột tiền, D là tổng nghĩa vụ; C là tổng tiền đã thu thành công (khác với tên sản phẩm C); S là tiền hoàn đã thành công; P là tiền hoàn đang chờ có giữ ngân sách, không tính trùng trong S.

| Mốc | Quyết định và trạng thái đơn | Nghĩa vụ hàng, tồn và quyền lợi | Đối soát tiền |
|---|---|---|---|
| T0 — giao dịch gốc | O-CS05 v7 có hiệu lực | K1 đủ A+B; C còn nguyên; M120 còn áp dụng; A/B/C đang giữ | D = 1.080.000đ; C = 1.080.000đ; S = 0đ; P = 0đ |
| T1 — nhận C-CS05 | Kiểm tra quyền hủy, tạo Q-CS05 dựa trên v7; chờ khách | B vẫn phải được giữ và chưa bị hủy; chưa mất mã trong đơn có hiệu lực | Đề xuất D mới 900.000đ và hoàn 180.000đ; **chưa tạo khoản hoàn** |
| T2 — khách chấp thuận Q-CS05 | Kiểm tra lại v7 và khả năng chặn B; xác nhận C-CS05 thành v8 | B × 1 bị hủy; K1 không còn đủ bộ; A = 600.000đ, C = 300.000đ; M120 mất; phát nghĩa vụ giải phóng giữ B | D = 900.000đ; C = 1.080.000đ; S = 0đ; dành P = 180.000đ cho một yêu cầu hoàn R-CS05 |
| T3 — kho xác nhận giải phóng | v8 không đổi; ghi nhận kết quả giải phóng theo C-CS05 | B hết giữ cho O-CS05, khả dụng tăng đúng 1; A và C vẫn giữ, không đổi số lượng | R-CS05 vẫn chờ; không tạo hoàn thứ hai vì bước kho hoàn tất |
| T4 — khách gửi lại C-CS05 | Trả kết quả v8 và trạng thái R-CS05 | Không hủy thêm B; không tăng khả dụng thêm 1; không tính giá theo danh mục mới | C = 1.080.000đ; S = 0đ; P = 180.000đ; hoàn **thêm** = 0đ |
| T5 — R-CS05 thành công | Ghi kết quả thành công một lần | Không phục hồi B; A và C tiếp tục được thực hiện | S = 180.000đ, P = 0đ; C − S = 900.000đ = D |
| T6 — giao A và C hoàn tất | O-CS05 v8 hoàn tất phần còn lại | A và C đã giao; B vẫn bị hủy; lượng giữ A/C được kết thúc theo xuất hàng, không phải do hủy B | Giữ ròng 900.000đ; không còn hoàn chờ hoặc số cần thu cho lịch sử này |

Ở T2, xác nhận thay đổi đơn và dành ngân sách hoàn là một kết quả nghiệp vụ phải chống lặp; không yêu cầu mọi hệ thống kho và thanh toán bên ngoài cùng trả lời trong một bước tức thời. Khi một hệ thống chưa phản hồi, giữ trạng thái chờ và mã tham chiếu đến cùng nghĩa vụ. Chỉ gọi giải phóng/hoàn **thành công** khi có kết quả tương ứng; trạng thái đơn v8 không bị đảo ngược chỉ vì R-CS05 còn chờ.

Bản xác nhận cho khách cần ghi đủ: “Hủy B × 1 thuộc K1; A còn lại 600.000đ, C 300.000đ; M120 không còn đủ ngưỡng; tổng mới 900.000đ; số hoàn 180.000đ đang xử lý theo R-CS05.” Thông báo thành công sau T5 mới được ghi “đã hoàn 180.000đ”. Bản ghi phục vụ kho chỉ rõ B × 1 phải dừng và mã phần giữ cần giải phóng, không buộc kho suy ra mặt hàng từ số tiền.

### 5.6. Vì sao chọn các điểm thiết kế này?

1. **Chốt bộ và số lượng trước tiền:** C-CS05 chỉ nhắm B thuộc K1. Cách này ngăn hủy nhầm B của bộ khác hoặc tính lại giá của một bộ còn nguyên; mã K1 phải tồn tại trong đối soát dù giao diện gộp dòng.
2. **Báo giá là đề xuất, v8 mới là quyết định:** tách T1 khỏi T2 giữ đúng quyền lựa chọn của khách. Nếu dùng ngay kết quả tính thử để nhả B hoặc tạo hoàn, khách từ chối vẫn có thể mất hàng và nhận tiền không mong muốn.
3. **Giữ phiên bản chính sách và phiên bản đơn riêng:** chính sách xác định vì sao A dùng 600.000đ; phiên bản v7 xác định báo giá dựa trên lượng/trạng thái nào. Đúng chính sách nhưng sai phiên bản đơn vẫn có thể hủy một B đã bàn giao.
4. **Dành P trước khi gửi lại được xem là khoản mới:** R-CS05 chiếm ngân sách 180.000đ khi còn chờ; khi thành công chỉ chuyển từ P sang S. Vì vậy thông báo lặp hoặc kết quả chưa rõ không mở thêm quyền hoàn, và sổ tiền vẫn giải thích được mọi đồng.

### 5.7. Tiêu chí Given–When–Then và nhánh biên của sản phẩm mẫu

| Mã | Given — điều kiện | When — hành động | Then — kết quả phải quan sát được |
|---|---|---|---|
| CS01 | T0, B còn hủy được, chưa có C-CS05 | Tính Q-CS05 | Báo A 600.000đ, C 300.000đ, mất M120, D mới 900.000đ, hoàn 180.000đ; v7 và lượng giữ chưa đổi |
| CS02 | Q-CS05 vẫn dựa trên v7, B còn dừng được | Khách chấp thuận và hệ thống xác nhận | Một C-CS05 có hiệu lực, đơn v8, B hủy × 1; một nghĩa vụ giải phóng B và một R-CS05 180.000đ, chưa báo hoàn thành công |
| CS03 | C-CS05 đã xác nhận, R-CS05 đang chờ | Cùng C-CS05 hoặc thông báo giải phóng được gửi lặp | Trả kết quả cũ/trạng thái mới của cùng hồ sơ; không hủy, giải phóng hay hoàn thêm |
| CS04 | R-CS05 đang chờ, S = 0đ, P = 180.000đ | Nhận kết quả R-CS05 thành công hai lần | Chỉ ghi S = 180.000đ và P = 0đ một lần; tiền ròng 900.000đ, không thành S = 360.000đ |
| CS05 | Nhánh độc lập từ T1: khách chưa đồng ý | Khách từ chối Q-CS05 | Giữ v7, B chưa hủy và vẫn giữ; không có R-CS05 hoặc khoản phải thu mới do Q-CS05 |
| CS06 | Nhánh độc lập từ T1: kho đã bàn giao B qua mốc không còn được hủy trực tiếp | Khách chấp thuận Q-CS05 cũ | Không áp v8 theo báo giá cũ; chuyển kiểm tra chặn giao/ngoại lệ đúng chính sách, không giải phóng hàng đã xuất như hàng còn kho |
| CS07 | Nhánh độc lập sau T3: khách khác đã giữ B; R-CS05 còn chờ; có **khoản thu bổ sung thực sự**, khác giao dịch gốc, 100.000đ từ luồng thanh toán cũ | Đối soát khoản thu muộn | Không phục hồi B hoặc chiếm hàng của khách sau; C mới = 1.180.000đ, D = 900.000đ, S = 0đ, P = 180.000đ, chỉ còn quyền tạo hoàn thêm 100.000đ; R-CS05 không bị lặp |

CS07 minh họa một khoản thu **mới có định danh giao dịch khác**. Nếu đó chỉ là thông báo lặp của khoản thu gốc 1.080.000đ thì C không tăng, khoản hoàn thêm vẫn bằng 0đ. Các nhánh CS05–CS07 không cộng vào lịch sử thành công T0–T6. Nhánh bên bán thiếu B ở mục 5.3 vẫn là nhánh thay thế bảo lưu và hoàn 324.000đ, không trở thành khoản hoàn thứ hai sau 180.000đ.

## 6. Hủy một thành phần trong nhiều bộ hoặc hủy nhiều lần

### 6.1. Chỉ phá đúng bộ bị tác động

Tình huống độc lập: khách mua hai bộ A+B, mỗi bộ giá 900.000đ; giá tham chiếu A = 600.000đ, B = 400.000đ, phân bổ mỗi bộ A = 540.000đ và B = 360.000đ. Không có mã cấp đơn hay phí. Đã trả đủ 1.800.000đ. Chính sách cho khách chủ động tách bộ theo giá mua lẻ đã chốt.

Khách hủy B1 trong K1; K2 vẫn đủ A2+B2:

| Phần còn lại | Cách tính | Tiền |
|---|---|---:|
| K1 bị phá, chỉ giữ A1 | Giá mua lẻ theo bản chốt | 600.000đ |
| K2 còn nguyên A2+B2 | Giữ giá bộ | 900.000đ |
| **Nghĩa vụ mới** | | **1.500.000đ** |
| **Hoàn** | 1.800.000 − 1.500.000 | **300.000đ** |

300.000đ = 360.000đ tiền B1 ban đầu − 60.000đ quyền giá bộ của A1 bị mất. Nếu hệ thống tính hai A về giá mua lẻ và tính B2 về giá lẻ, nó đã làm thay đổi cả K2 dù K2 không mất điều kiện.

### 6.2. Không hoàn lại cùng một chênh lệch qua nhiều yêu cầu

Tiếp tục đúng tình huống trên, sau khi đã hủy B1 và hoàn thành công 300.000đ:

- Nghĩa vụ đơn hiện tại là 1.500.000đ, gồm A1 = 600.000đ và K2 = 900.000đ.
- Khách tiếp tục hủy A1 trước khi lấy hàng và chính sách cho phép.
- Nghĩa vụ mới chỉ còn K2 = 900.000đ.
- Tiền ròng đang giữ sau lần hoàn trước là 1.500.000đ; lần này hoàn 600.000đ.
- Tổng hoàn của hai lần = 900.000đ, đúng giá một bộ gốc đã bỏ hết.

Không lấy A1 theo tiền phân bổ cũ 540.000đ để hoàn lần hai trong khi lần một đã thu hồi 60.000đ ưu đãi của A1. Cũng không lấy 1.800.000 − 900.000 = 900.000đ làm **khoản hoàn mới**, vì 300.000đ đã được hoàn trước đó.

Nếu lần đầu mới ở trạng thái chờ hoàn 300.000đ, lần thứ hai phải trừ cả khoản đang được dành cho lần đầu. Kết quả cộng dồn vẫn chỉ được hoàn 900.000đ. Không tạo hai yêu cầu cùng được tính từ số thu gốc chưa trừ cam kết hoàn đang chạy.

### 6.3. Đơn nhiều số lượng cùng dòng

Với bộ “mua A × 2 và B × 1”, hủy A × 1 làm bộ thiếu điều kiện, còn với “chọn bất kỳ ba món trong nhóm”, hủy một A có thể vẫn giữ được bộ nếu còn đủ ba món khác được phép. Đặc tả phải nêu:

- Số lượng tối thiểu, tối đa và quan hệ bắt buộc giữa thành phần.
- Số lượng hủy lấy từ phần chưa thực hiện nào.
- Có cho ghép lại các đơn vị giữa những bộ đã chốt hay không.
- Có được đổi cấu hình tự động không, hay cần khách chọn và chấp thuận.
- Khi nhiều cách ghép đều hợp lệ, cách nào là kết quả chính thức và vì sao.

Không ghép lại tùy ý để làm tăng hoặc giảm quyền lợi sau khi đã có phần giao, phần hoàn hay số tiền được chấp thuận theo một cấu trúc khác.

## 7. Quà tặng không còn điều kiện: tách quyền được quà khỏi tiền hoàn

### 7.1. Quà chưa thực hiện

Tình huống độc lập: giày 800.000đ và tất 200.000đ, không có giảm khác. Tổng hàng trả tiền 1.000.000đ; khách được một quà G có giá khách trả là 0đ nếu còn giữ hàng đủ điều kiện từ 900.000đ. Khách đã trả 1.000.000đ. Chính sách ghi rõ xét lại điều kiện quà khi khách chủ động hủy; G chưa được lấy hàng.

Khách hủy tất:

- Nền còn lại 800.000đ, dưới ngưỡng nhận G.
- Hủy tất 200.000đ và hủy nghĩa vụ giao G 0đ trong cùng quyết định đã xác nhận.
- Nghĩa vụ mới 800.000đ; hoàn 200.000đ.
- Giải phóng lượng giữ của tất và G đúng một lần nếu cả hai đang được giữ và việc hủy đã được xác nhận.

Không hoàn thêm giá niêm yết của G. Cũng không trừ giá G khỏi 200.000đ chỉ vì màn hình danh mục hiển thị G có giá bán. **Giá niêm yết, giá khách trả và giá trị phân bổ kế toán không phải một khái niệm.** Ví dụ này đang dùng quà có tiền khách trả bằng 0đ; một mô hình có phân bổ tiền giao dịch cho quà phải được đặc tả riêng từ bản chốt, không trộn ngầm vào ví dụ.

### 7.2. Quà đã giao hoặc không thể chặn giao

Khi G đã giao, không được đặt `G = đã hủy` rồi tăng tồn khả dụng ngay. Cần một nhánh thực hiện phù hợp với chính sách đã được phê duyệt, chẳng hạn:

| Phương án | Hệ quả cần thể hiện |
|---|---|
| Cho khách giữ quà, bảo lưu lợi ích | G vẫn là quà đã giao; hoàn tiền hàng theo phương án được duyệt, không có khoản thu ngầm |
| Khách đồng ý mua G để giữ lại | Có mức giá chuyển đổi được thông báo và chấp thuận; G trở thành nghĩa vụ tiền mới có dấu vết, không còn chỉ là dòng 0đ |
| Nhận lại G theo quy trình cho phép | Theo dõi yêu cầu nhận lại và kết quả thật; thời điểm xử lý tiền theo chính sách hợp lệ, không giả định quà đã về kho |
| Chưa có phương án được chấp thuận | Chuyển xử lý ngoại lệ có người chịu trách nhiệm, không tự chọn mức khấu trừ hoặc tự thu tiền |

Nếu phương án khách đồng ý mua G có giá 100.000đ, phần còn lại trong ví dụ là giày 800.000đ + G 100.000đ = 900.000đ, mức hoàn là 100.000đ. Đây là **kịch bản thay thế có chấp thuận rõ**, không phải mặc định lấy “giá quà” để phạt khách. Chính sách hoàn, giữ quà và các giới hạn áp dụng cần được doanh nghiệp kiểm tra trước khi triển khai; hệ thống không được tự suy ra quyền khấu trừ từ một trường giá sản phẩm.

### 7.3. Một quà chỉ thuộc đúng một quyền

Nếu mỗi bộ đủ điều kiện có một suất quà, phải biết G1 thuộc K1, G2 thuộc K2. Hủy thành phần K1 không được thu hồi G2. Nếu quà theo đơn chỉ có một suất, việc nhiều bộ cùng đạt điều kiện không làm phát sinh nhiều suất. Khi một bộ bị hủy mà đơn vẫn còn đạt điều kiện quà cấp đơn, G vẫn có thể được giữ theo chính sách.

## 8. Tách thay đổi nghĩa vụ khỏi thao tác hoàn và thu tiền

### 8.1. Tổng đơn mới là một kết quả, tiền chuyển ra là kết quả khác

Với một bản sửa đơn đã được chấp thuận, đặt:

- `D`: tổng nghĩa vụ tiền mới của toàn đơn theo phiên bản mới.
- `C`: tổng tiền đã thu thành công, không gồm phần chỉ mới được cho phép thu.
- `S`: tổng tiền đã hoàn thành công trước đó.
- `P`: tổng tiền hoàn đang chờ có hiệu lực giữ chỗ, chưa được tính trong `S`.

Trong phạm vi ví dụ chỉ có hàng trả bằng tiền, số tiền còn có thể tạo yêu cầu hoàn thêm để đưa tiền giữ về đúng nghĩa vụ là:

```text
Tiền đã thu ròng trước khoản hoàn đang chờ = C − S
Tiền chưa dành cho các khoản hoàn trước   = C − S − P
Khoản hoàn thêm dự kiến                  = max(0, C − S − P − D)
```

Đây là quy tắc đối soát ở thời điểm được kiểm soát phiên bản. Không dùng nó để bỏ qua trạng thái hoàn, chia phương thức thanh toán, chính sách hoàn hoặc tranh chấp ngoài phạm vi ví dụ. Nếu khoản hoàn đang chờ đã trở thành thành công thì chuyển từ `P` sang `S`, không trừ cả hai nơi. Nếu đã thất bại dứt điểm thì xử lý giải phóng phần giữ chỗ theo quy tắc; trạng thái chưa rõ không được xem như đã thất bại chỉ để gửi khoản thứ hai.

### 8.2. Áp vào nhánh hủy B ở mục 5

Nghĩa vụ mới đều là 900.000đ, không có khoản hoàn trước:

| Tình trạng thu tiền | Kết quả tiền | Không được làm |
|---|---|---|
| Đã thu đủ 1.080.000đ | Hoàn 180.000đ | Hoàn 324.000đ rồi thu lại 144.000đ một cách ngầm định |
| COD chưa thu đồng nào | Cập nhật số cần thu còn 900.000đ; không hoàn tiền mặt | Ghi đã hoàn 180.000đ dù chưa hề thu |
| Mới thu thành công 500.000đ | Chưa phát sinh hoàn; nghĩa vụ còn thiếu 400.000đ | Vẫn hoàn 180.000đ vì tổng giá trị đơn đã giảm từng đó |
| Đã thu 1.000.000đ | Hoàn 100.000đ để tiền giữ còn 900.000đ | Hoàn 180.000đ mà bỏ qua 80.000đ chưa từng được thu |
| Chỉ mới được cho phép thu 1.080.000đ, chưa thu | Điều chỉnh hoặc giải phóng phần cho phép thu theo khả năng thanh toán được hỗ trợ | Gọi thao tác hoàn trên số chưa thu |

Việc điều chỉnh số COD phải theo dõi khả năng cập nhật thật với bên thực hiện. Nếu hàng còn lại đã được giao cho vận chuyển với số thu cũ và chưa nhận được xác nhận đổi số thu, đơn không thể báo chắc chắn “sẽ thu 900.000đ” chỉ vì hệ thống nội bộ đã đổi. Cần trạng thái chờ xác nhận hoặc ngoại lệ để không thu thừa rồi xử lý bù một cách mất dấu.

### 8.3. Khi tính lại làm phát sinh tiền phải trả thêm

Tình huống độc lập: bộ gồm A giá tham chiếu 330.000đ và B giá tham chiếu 170.000đ; bộ bán 300.000đ, phân bổ A = 198.000đ, B = 102.000đ theo tỷ trọng 330:170. Không có ưu đãi khác; khách đã trả đủ 300.000đ.

Nếu khách hủy B và chính sách tách bộ đưa A về giá tham chiếu 330.000đ thì nghĩa vụ còn lại lớn hơn tiền gốc 30.000đ. Hệ thống không được hiển thị “hoàn −30.000đ”, cũng không được tự thu thêm 30.000đ trên phương thức cũ.

Cần nhận diện đây là **phương án tạo nghĩa vụ bổ sung**, yêu cầu báo giá và chấp thuận phù hợp. Nếu khách không chấp thuận, không áp dụng thay đổi; có thể đề xuất hủy cả bộ nếu trạng thái thực hiện và chính sách cho phép, hoặc xử lý ngoại lệ. Nếu việc thiếu B là lỗi bên bán và chính sách bảo lưu giá ròng của A, nhánh đó sẽ giữ A = 198.000đ và hoàn B = 102.000đ; không dùng giá 330.000đ để chuyển lỗi bên bán thành khoản khách phải trả thêm.

## 9. Điều phối hủy, tồn kho và thanh toán thành một quyết định nhất quán

### 9.1. Báo giá không phải là hủy thành công

Luồng nghiệp vụ nên thể hiện được các mốc:

```mermaid
flowchart TD
    A["Nhận mã yêu cầu và phạm vi bộ, thành phần, lượng"] --> B{"Yêu cầu đã có kết quả?"}
    B -->|Có| C["Trả kết quả hoặc trạng thái của cùng hồ sơ"]
    B -->|Chưa| D{"Phần hàng còn quyền hủy?"}
    D -->|Không| E["Từ chối hủy trực tiếp hoặc chuyển nhánh chặn giao"]
    D -->|Có| F["Tính lại điều kiện và nghĩa vụ bằng bản chốt"]
    F --> G["Lập báo giá gắn phiên bản đơn và hạn hiệu lực"]
    G --> H{"Đã có chấp thuận cần thiết?"}
    H -->|Từ chối hoặc chưa có| I["Giữ cam kết cũ, chưa nhả hàng và chưa hoàn"]
    H -->|Có| J{"Phiên bản và khả năng dừng còn đúng?"}
    J -->|Không| K["Đọc lại trạng thái và lập phương án mới"]
    K --> D
    J -->|Có| L["Xác nhận thay đổi đúng một lần"]
    L --> M["Phát nghĩa vụ dừng hàng và giải phóng lượng giữ"]
    L --> N["Đối soát thực thu, hoàn trước và hoàn đang chờ"]
    N --> O{"Kết quả tiền cần thực hiện?"}
    O -->|Có số hoàn thêm| P["Dành ngân sách và theo dõi cùng yêu cầu hoàn"]
    O -->|Còn cần thu| Q["Ghi số còn thiếu, không tự thu trên phương thức cũ"]
    O -->|Đã khớp| R["Không tạo giao dịch tiền mới"]
    M --> S["Theo dõi từng kết quả thật và ngoại lệ đến đối soát xong"]
    P --> S
    Q --> S
    R --> S
```

Báo giá nên có hạn hiệu lực và gắn với phiên bản đơn. Nếu trong lúc khách đọc báo giá, kho đã lấy B và chuyển sang mốc không còn cho hủy, không được áp báo giá cũ như một quyền ưu tiên vô điều kiện. Nếu chính sách cho tiếp nhận hủy sau mốc đó bằng cách chặn giao, trạng thái phải là chờ chặn giao cho đến khi có kết quả thật.

### 9.2. Trạng thái phải tách theo trách nhiệm

| Miền trạng thái | Ví dụ | Ý nghĩa |
|---|---|---|
| Yêu cầu thay đổi | Đề nghị, chờ chấp thuận, bị từ chối, đã xác nhận | Quyết định thương mại đã có hiệu lực hay chưa |
| Thành phần thực hiện | Chưa lấy, đã lấy, đã bàn giao, đã giao | Có thể dừng nghĩa vụ hàng theo cách nào |
| Giữ chỗ | Đang giữ, chờ giải phóng, đã giải phóng | Hàng có thực sự có thể cấp cho đơn khác không |
| Hoàn tiền | Chưa yêu cầu, đang chờ, thành công, thất bại, chưa rõ kết quả | Tiền đã thực sự rời giao dịch hay vẫn cần theo dõi |
| Cập nhật COD | Chưa gửi, chờ xác nhận, được chấp nhận, không cập nhật được | Số sẽ thu từ khách có nhất quán với đơn sửa hay không |

Không chỉ dùng nhãn “đã hủy” cho toàn bộ những thứ trên. Hủy thương mại có thể đã được xác nhận nhưng hoàn còn chờ; việc hoàn chậm không được tự phục hồi B để kho giao tiếp. Ngược lại, một báo giá được tạo không cho phép giải phóng B trước khi hủy được chấp nhận.

### 9.3. Gửi lại và xử lý đồng thời

Cần các bất biến nghiệp vụ sau, dù hệ thống dùng công nghệ nào:

1. Cùng một yêu cầu hủy được gửi lại phải trả kết quả đã có hoặc trạng thái đang xử lý, không tạo thêm lượng hủy hay khoản hoàn.
2. Hai yêu cầu khác nhau cùng hủy B × 1 không được làm số lượng đã hủy vượt phần có thể hủy.
3. Hai báo giá cùng dựa trên một phiên bản đơn không được cùng ghi đè thành hai kết quả tài chính độc lập.
4. Một phần giữ chỗ chỉ được giải phóng theo lượng hủy đã xác nhận một lần; thông báo lặp không làm tăng tồn hai lần.
5. Hàng đã xuất không trở lại tồn khả dụng chỉ vì yêu cầu hủy được gửi; cần kết quả chặn hoặc nhận lại thật tương ứng.
6. Khoản hoàn đang chờ phải chiếm phần ngân sách hoàn liên quan, tránh tạo khoản mới khi kết quả cũ chưa rõ.
7. Thanh toán thành công đến muộn không tự phục hồi thành phần đã hủy và không tự giữ lại hàng đã cấp cho đơn khác.

Ví dụ: B là đơn vị cuối cùng còn giữ cho O-208. Sau khi hủy được xác nhận, B được giải phóng và khách khác mua được. Nếu thông báo thanh toán cũ của O-208 đến muộn, không được lấy lại B từ khách sau để phục hồi bộ. Cần đối soát khoản thu muộn với nghĩa vụ mới: xác định giữ bao nhiêu, cần hoàn bao nhiêu và không tạo hoàn trùng với khoản đang chờ.

Trường hợp dịch vụ thanh toán trả kết quả chưa rõ cần truy vấn hoặc chờ đối soát theo quy trình được hỗ trợ. Gửi lại cùng yêu cầu nghiệp vụ không đồng nghĩa với tạo một khoản hoàn mới mang định danh khác.

## 10. Dữ liệu cần giữ để khách và vận hành giải thích cùng một kết quả

### 10.1. Bản ghi thay đổi tối thiểu

| Nhóm dữ liệu | Nội dung cần lưu |
|---|---|
| Định danh và phiên bản | Đơn, bộ, thành phần, phần số lượng, yêu cầu hủy, phiên bản trước/sau |
| Căn cứ | Nguyên nhân, bên chịu trách nhiệm, mốc thực hiện, phiên bản chính sách và dữ liệu giá đã chốt |
| Trước thay đổi | Giá và phân bổ gốc, các thay đổi đã xác nhận trước đó, tổng nghĩa vụ đang có hiệu lực |
| Kết quả điều kiện | Bộ nào bị phá, ưu đãi nào mất hoặc được giữ, nền ngưỡng cũ/mới, quyền quà cũ/mới |
| Kết quả tiền | Từng dòng còn lại, phần tiền bỏ, phần quyền lợi điều chỉnh, tổng nghĩa vụ mới, tiền thu/hoàn/chờ hoàn |
| Chấp thuận | Báo giá nào, hiệu lực đến khi nào, ai đồng ý, ai có thẩm quyền thay thế quyết định nếu có |
| Kết quả thực hiện | Lượng dừng giao, lượng giữ đã giải phóng, số COD được xác nhận, từng khoản hoàn và trạng thái thật |
| Ngoại lệ | Bước nào chưa xong, ai xử lý, thông tin cần đối soát và kết quả cuối |

Không sửa xóa bản chốt gốc để làm nó giống đơn sau hủy. Cần giữ cả lịch sử giá trị gốc và các bút toán nghiệp vụ điều chỉnh. Sau một tháng, nhân viên vẫn phải giải thích được vì sao B ban đầu 324.000đ nhưng lần hủy chỉ hoàn 180.000đ.

### 10.2. Tiền nguyên đồng và bảo toàn tổng

Khi phân bổ giảm theo tỷ trọng, phải có quy tắc làm tròn, cách cấp số dư và thứ tự xác định duy nhất. Ví dụ tổng giảm 100.000đ chia cho ba dòng có thể là 33.334đ, 33.333đ, 33.333đ; tổng vẫn phải đúng 100.000đ.

Hủy một dòng không phải cơ hội tính lại lịch sử phân bổ gốc với một thứ tự khác. Nếu chính sách yêu cầu tính lại quyền lợi cho phần còn giữ, đó là **phân bổ phiên bản mới** được lưu riêng. Giá trị hoàn lũy kế cộng phần tiền giữ phải khớp số thực thu sau các điều chỉnh được chấp thuận, không chênh một đồng vì mỗi màn hình làm tròn độc lập.

### 10.3. Những thông tin cần hiển thị cho khách

Một bản xác nhận tốt cần cho thấy:

- Đúng tên, biến thể và số lượng muốn hủy; bộ nào bị ảnh hưởng.
- Những dòng vẫn được giữ và giá phải trả sau thay đổi.
- Quyền lợi được bảo lưu hoặc bị thay đổi, cùng lý do trực tiếp.
- Số hoàn dự kiến, số cần thu còn lại hoặc khoản phát sinh phải chấp thuận; không gọi ba loại này cùng là “tiền chênh lệch”.
- Tình trạng thực hiện thật: đang chờ chặn giao, đã hủy, hoàn đang xử lý hay đã hoàn thành công.

Đối với nhân viên hỗ trợ, cần thêm cầu nối đối soát và mã yêu cầu, nhưng không hiển thị thông tin kỹ thuật khó hiểu thay cho giải thích thương mại. Đối với kho, chỉ thị phải là lượng và phần hàng cụ thể cần dừng hoặc tiếp tục, không bắt kho tự suy từ một số tiền hoàn.

## 11. Các tình huống nghiệm thu quyết định tính đúng

Các ca dưới đây dùng lại đúng dữ kiện của mục được chỉ dẫn. Không cộng tiền hoặc số lượng giữa các tình huống độc lập.

| Mã | Điều kiện và hành động | Kết quả cần chứng minh |
|---|---|---|
| H01 | Mục 5: khách chủ động hủy B, đồng ý báo giá, chưa lấy hàng | K1 bị phá; A 600.000đ, C 300.000đ; M120 mất; nghĩa vụ 900.000đ; hoàn 180.000đ |
| H02 | Như H01 nhưng khách từ chối báo giá | Không hủy B, không giải phóng giữ chỗ, không tạo khoản hoàn do báo giá này |
| H03 | Mục 5: bên bán thiếu B, chính sách bảo lưu tiền ròng A và C | A 486.000đ, C 270.000đ; hoàn 324.000đ; không áp nhánh khách đổi ý |
| H04 | Như H01 nhưng A hiện tại đã có giá bán mới 650.000đ | Vẫn dùng giá tham chiếu 600.000đ đã chốt theo chính sách của giao dịch |
| H05 | Mục 6: hai bộ, chỉ hủy B1 | K2 giữ 900.000đ; A1 600.000đ; hoàn 300.000đ; không mất ưu đãi của K2 |
| H06 | Sau H05 đã hoàn 300.000đ, tiếp tục hủy A1 được phép | Hoàn thêm 600.000đ; tổng hoàn 900.000đ, K2 còn 900.000đ |
| H07 | Gửi lại đúng yêu cầu H05 ba lần | Một quyết định, một lượng hủy B1, một phần giữ chỗ được giải phóng, không tạo ba khoản hoàn |
| H08 | Hai yêu cầu khác nhau cùng hủy B1 trên phiên bản cũ | Chỉ một thay đổi tương thích được xác nhận; yêu cầu sau phải đọc lại trạng thái, không hủy quá lượng |
| H09 | Mục 7: hủy tất khi G còn giữ trong kho | Bỏ tất và quyền G; hoàn 200.000đ; giải phóng mỗi lượng giữ đúng một lần |
| H10 | Mục 7: G đã giao, chưa có chấp thuận mua G hoặc phương án nhận lại | Không tăng tồn G, không tự khấu trừ giá niêm yết; chuyển đúng nhánh xử lý ngoại lệ |
| H11 | Mục 5 nhưng COD chưa thu | Cần thu còn 900.000đ; số hoàn bằng 0; theo dõi xác nhận đổi COD nếu đã gửi đi |
| H12 | Mục 5 nhưng mới thu 500.000đ | Không hoàn; nghĩa vụ còn 900.000đ và còn thiếu 400.000đ |
| H13 | Mục 8.3: tách bộ làm A còn lại thành 330.000đ trong khi đã thu 300.000đ | Báo rõ khoản phải trả thêm 30.000đ; không tự thu, không hiển thị hoàn âm, không áp khi chưa chấp thuận |
| H14 | B vượt mốc cho phép hủy trong lúc báo giá còn trên màn hình | Kiểm tra lại trạng thái; không dùng báo giá cũ để hủy/giải phóng phần đã xuất |
| H15 | B đã giải phóng, thông báo thanh toán cũ đến muộn | Không phục hồi bộ và không chiếm lại B; đối soát tiền thu với nghĩa vụ mới và khoản hoàn đang chờ |
| H16 | Khoản hoàn trước chưa rõ kết quả, người dùng nhấn thử lại | Giữ dấu vết cùng yêu cầu và ngân sách hoàn; không tạo khoản thứ hai độc lập |

Một ca đạt không chỉ là tổng tiền đúng. Cần chứng minh đồng thời lượng hàng, quyền lợi, chấp thuận, trạng thái thanh toán và lịch sử giải thích đều thống nhất. Màn hình báo “đã hoàn” khi chỉ mới tạo yêu cầu là lỗi dù số 180.000đ được tính đúng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Hoàn luôn giá lẻ của món bị hủy | Nhầm giá tham chiếu với tiền giao dịch; mục 5 sẽ hoàn 400.000đ thay vì 180.000đ | Tính nghĩa vụ còn giữ trước, rồi đối chiếu thực thu; hiện cầu nối 324.000 − 60.000 − 54.000 − 30.000 = 180.000đ |
| Mất một B thì tách giá cả hai bộ K1 và K2 | Không gắn phần lượng vào bộ; K2 còn đủ cũng bị mất quyền lợi | Lưu phạm vi C-01 theo K1 và lượng B1; mục 6 chỉ đổi A1 thành 600.000đ, K2 vẫn 900.000đ |
| Lấy giá hiện hành hoặc chiến dịch hiện hành để tính đơn cũ | Mất bản chốt; cùng yêu cầu hôm nay và ngày mai ra tiền khác nhau | Dùng phiên bản giá/chính sách hợp lệ của giao dịch; lưu kết quả mới như một phiên bản, không sửa lịch sử gốc |
| Nhả B ngay khi tạo báo giá | Coi tính thử là xác nhận; khách từ chối nhưng món cuối đã bán cho người khác | Chỉ tạo nghĩa vụ giải phóng sau chấp thuận và kiểm tra trạng thái/phiên bản thành công |
| Gọi hoàn do tổng đơn giảm dù COD chưa thu | Nhầm thay đổi nghĩa vụ với dòng tiền; ghi tiền ra chưa từng thu vào | Phân loại riêng số hoàn, số phải thu và điều chỉnh phần cho phép thu; COD C = 0đ không có khoản hoàn tiền |
| Trừ cả P lẫn S cho cùng khoản đã chuyển sang thành công, hoặc bỏ hẳn P khi thử lại | Đếm đôi làm thiếu hoàn, bỏ P làm hoàn vượt quyền | Mỗi khoản chỉ thuộc một trạng thái tiền có hiệu lực; chuyển P sang S theo cùng định danh, không tạo mới khi kết quả cũ chưa rõ |
| Tăng tồn quà đã giao hoặc tự lấy giá niêm yết quà trừ số hoàn | Nhầm quyền quà mất với hàng đã về kho và quyền thu tiền mới | Theo dõi phương án nhận lại/giữ/mua quà đã được chấp thuận; không đổi tồn khi chưa có kết quả hàng thật |
| Áp Q-CS05 cũ sau khi kho đã chuyển B, hoặc phục hồi bộ khi nhận thông báo thu muộn | Không kiểm tra phiên bản và thực hiện; cấp trùng món cuối | Kiểm tra lại ở điểm xác nhận; báo giá hết phù hợp phải lập lại; đối soát khoản thu muộn theo nghĩa vụ mới thay vì lấy lại B |

## Bài thực hành

### Bài 1. Phân tích tiền gốc và phân nhánh theo nguyên nhân

Một đơn độc lập gồm bộ K1 có X × 1 và Y × 1. Giá tham chiếu đã chốt X = 700.000đ, Y = 300.000đ; giá bộ 800.000đ và phân bổ theo tỷ trọng 700:300. Đơn có thêm Z giá 200.000đ. Mã M100 giảm 100.000đ khi nền hàng đủ điều kiện sau giá bộ, trước mã đạt từ 1.000.000đ; tất cả hàng đều thuộc phạm vi mã. Mã phân bổ theo nền nhận giảm. Không có phí, thuế tách riêng, quà, điểm hoặc phương thức phi tiền mặt. Khách đã trả đủ; mọi phần hàng chưa lấy.

Chính sách đã công bố và chốt: khách chủ động hủy riêng một thành phần thì thành phần còn giữ trong bộ chuyển sang giá tham chiếu của giao dịch; xét lại mã; cần đồng ý báo giá. Nếu bên bán thiếu hàng thì bảo lưu toàn bộ tiền ròng gốc của những dòng còn giữ.

Yêu cầu phân tích:

1. Lập bảng tiền gốc của X, Y, Z, nêu rõ nền giá bộ, giảm mã và tiền ròng.
2. Khách chủ động hủy Y và chấp thuận: tính nghĩa vụ mới, số hoàn và cầu nối từ tiền ròng Y sang số hoàn thực tế.
3. Thay nguyên nhân bằng bên bán thiếu Y, dùng nhánh bảo lưu đã nêu: tính lại kết quả, không cộng với câu 2.
4. Với nhánh câu 2 nhưng thực tế chỉ mới thu 600.000đ, xác định khoản hoàn và nghĩa vụ còn thiếu.
5. Nêu kết quả nghiệp vụ khi cùng yêu cầu được gửi lại, và khi Y đã bị bàn giao trong lúc khách chưa xác nhận báo giá.

<details>
<summary>Đáp án gợi ý Bài 1 — năm yêu cầu phân tích</summary>

1. Giá bộ 800.000đ phân bổ X = 560.000đ, Y = 240.000đ. Cộng Z = 200.000đ tạo nền 1.000.000đ, đạt ngưỡng M100. Mã phân bổ X = 56.000đ, Y = 24.000đ, Z = 20.000đ. Tiền ròng lần lượt là X = 504.000đ, Y = 216.000đ, Z = 180.000đ; tổng 900.000đ.

2. Khách chủ động hủy Y: X trở về 700.000đ, Z 200.000đ, nền còn 900.000đ nên không đạt ngưỡng M100. Nghĩa vụ mới 900.000đ, bằng đúng số đã trả, vì vậy **không có tiền hoàn**. Cầu nối: tiền ròng Y 216.000đ trừ 140.000đ tăng nền giá X, trừ 56.000đ mã cũ của X, trừ 20.000đ mã cũ của Z = 0đ. Hủy một món không bảo đảm có số hoàn dương; kết quả này phải được trình bày trước khi khách chấp thuận.

3. Nếu bên bán thiếu Y và bảo lưu tiền ròng X, Z theo chính sách của đề: nghĩa vụ còn 504.000 + 180.000 = 684.000đ, hoàn 900.000 − 684.000 = 216.000đ.

4. Nếu khách chủ động hủy Y nhưng chỉ mới trả 600.000đ: nghĩa vụ mới vẫn 900.000đ; không hoàn, còn thiếu 300.000đ. Không lấy tiền ròng Y gốc để tạo hoàn khi số thực thu chưa đủ nghĩa vụ hàng còn giữ.

5. Gửi lại cùng yêu cầu không được tạo thêm thay đổi, thêm lượng giải phóng hoặc khoản hoàn. Nếu Y đã qua mốc không còn cho hủy, báo giá phải được đánh giá lại theo trạng thái thực; chỉ có thể chuyển sang nhánh chặn giao hoặc quy trình khác nếu chính sách và khả năng thực hiện thật cho phép. Không biến trạng thái “khách đang cân nhắc” thành quyền giữ nguyên một khả năng hủy đã mất.

</details>

### Bài 2. Hủy nối tiếp khi khoản hoàn đầu còn chờ

Đơn độc lập có K1 = P1+Q1 và K2 = P2+Q2. Mỗi bộ bán 800.000đ, giá tham chiếu đã chốt P = 600.000đ, Q = 400.000đ; phân bổ mỗi bộ P = 480.000đ và Q = 320.000đ. Không có mã, quà, phí hay thuế tách riêng. Đã thu đủ 1.600.000đ; các phần chưa lấy hàng. Chính sách cho tách bộ theo giá tham chiếu khi khách chủ động hủy và đồng ý.

Yêu cầu C1 hủy Q1 đã được xác nhận, tạo R1 nhưng R1 còn chờ. Tiếp đó khách gửi yêu cầu C2 khác, hủy P1; vẫn được phép và đã chấp thuận. C2 được gửi lại hai lần. Sau cùng R1 báo thành công, còn khoản hoàn của C2 vẫn chờ.

1. Tính nghĩa vụ và tiền hoàn sau C1, chỉ ra phần lượng nào bị hủy và bộ nào không bị tính lại.
2. Tính khoản hoàn **thêm** sau C2 với khoản R1 còn chờ; đối chiếu tổng hoàn cuối cùng với hàng còn giữ.
3. Lập sổ C, S, P sau thông báo R1 thành công; nêu kết quả hai lần gửi lại C2 và một thông báo giải phóng Q1 bị lặp.

<details>
<summary>Đáp án gợi ý Bài 2 — hủy nối tiếp và ngân sách hoàn</summary>

1. Sau C1, K1 chỉ còn P1 = 600.000đ; K2 vẫn 800.000đ. D = 1.400.000đ; R1 = 1.600.000 − 1.400.000 = 200.000đ. Chỉ hủy Q1 × 1 và giải phóng phần giữ của Q1 đúng một lần; P1 còn và toàn bộ K2 không đổi lượng.
2. Sau C2, chỉ còn K2 với D = 800.000đ. Vì S = 0đ và P của R1 = 200.000đ, khoản mới R2 = 1.600.000 − 0 − 200.000 − 800.000 = 600.000đ. Tổng R1+R2 = 800.000đ, đúng giá bộ K1 bỏ hết; không lấy tiền phân bổ P1 gốc 480.000đ và không hoàn mới 800.000đ lần thứ hai.
3. Khi R1 thành công: C = 1.600.000đ, S = 200.000đ, P = 600.000đ của R2; D = 800.000đ nên không còn quyền tạo hoàn thêm. C2 lặp chỉ trả hồ sơ C2/R2 cũ, không hủy thêm P1 hoặc hoàn thêm. Thông báo giải phóng Q1 lặp không làm tồn tăng thêm lần nữa vì nghĩa vụ giải phóng đã có kết quả.

</details>

### Bài 3. Quà đã giao nhưng thành phần mua chưa giao

Đơn độc lập có bộ U+V, giá tham chiếu U = 600.000đ, V = 200.000đ; giá bộ 720.000đ, phân bổ U = 540.000đ, V = 180.000đ. Có quà G giá khách trả 0đ, quyền quà yêu cầu còn giữ đủ bộ U+V. Đã thu đủ 720.000đ, không có khoản khác. U/V chưa lấy hàng, nhưng G đã giao và chưa có yêu cầu nhận lại.

Chính sách giả định đã chốt cho tình huống này: khách được chủ động hủy riêng V nếu đồng ý tính U theo giá tham chiếu; nếu quyền quà mất trong lần sửa này thì cho giữ G miễn phí, không phát sinh nghĩa vụ nhận lại. Nếu bên bán thiếu V thì bảo lưu tiền ròng U cùng G. Hai nguyên nhân là hai nhánh độc lập từ đơn gốc.

1. Tính nghĩa vụ mới và số hoàn khi khách chủ động hủy V; mô tả riêng trạng thái đủ điều kiện quà và thực hiện G.
2. Tính lại nhánh bên bán thiếu V, nêu vì sao không cộng khoản hoàn của hai nhánh.
3. Nếu thay giả định bằng “chưa có chính sách đã phê duyệt cho G đã giao”, chỉ ra quyết định nào chưa đủ căn cứ để tự xác nhận; nêu ba việc hệ thống không được tự làm.

<details>
<summary>Đáp án gợi ý Bài 3 — tiền và quà là hai sổ khác nhau</summary>

1. Với khách chủ động và đồng ý, U = 600.000đ, V hủy, G được giữ miễn phí theo ngoại lệ đã chốt: D = 600.000đ, hoàn 120.000đ. Bộ không còn đạt điều kiện quà thông thường, nhưng quyền giữ G của lần sửa này được bảo lưu có căn cứ. G vẫn là đã giao, tiền khách trả G = 0đ; không ghi G “đã hủy” hoặc tăng tồn G.
2. Với lỗi bên bán, D = 540.000đ của U và G vẫn 0đ; hoàn 180.000đ. Đây là nhánh thay thế theo nguyên nhân, không phải hoàn 120.000đ rồi hoàn thêm 180.000đ; làm vậy tiền ròng còn 420.000đ, sai nghĩa vụ của cả hai nhánh.
3. Khi chưa có chính sách cho G, chưa đủ căn cứ tự chốt một phương án hủy có tác động đến nghĩa vụ quà; phải đưa phương án hợp lệ qua người có thẩm quyền/chấp thuận cần thiết. Không tự trừ giá niêm yết G vào tiền hoàn, không tự ghi đã nhận lại G/tăng tồn, và không tự thu tiền mua G trên phương thức cũ. Có thể ghi nhận yêu cầu và dữ liệu hàng thực tế trong lúc chờ, nhưng không giả báo phương án cuối đã được duyệt.

</details>

### Bài 4. Đặc tả khi hủy làm tăng nghĩa vụ và báo giá có thể lỗi thời

Đơn độc lập v4 có một bộ H+J giá 360.000đ; giá tham chiếu H = 450.000đ, J = 150.000đ; phân bổ H = 270.000đ, J = 90.000đ. Ngoài bộ có T giá 50.000đ. Không mã, quà, phí hay thuế tách riêng; đã thu đủ 410.000đ, chưa hoàn. Các phần chưa lấy hàng. Khách yêu cầu hủy J; chính sách cho tách bộ theo giá tham chiếu, nhưng mọi nghĩa vụ tăng phải có báo giá và chấp thuận, không tự thu. Hệ thống tạo Q4 theo v4. Trước khi khách bấm đồng ý, kho có thể chuyển J sang mốc không còn hủy trực tiếp.

1. Lập báo giá Q4: giá từng phần còn giữ, nghĩa vụ mới, số hoàn và số cần thu bổ sung. Nêu trạng thái đơn khi khách chưa đồng ý.
2. Viết bốn Given–When–Then cho: chấp thuận khi v4 còn đúng; khách từ chối; chấp thuận sau khi J qua mốc; gửi lại yêu cầu đã có kết quả.
3. Thiết kế ít nhất sáu nhóm dữ liệu để hỗ trợ báo giá, xác nhận, tiền và kết quả kho; nêu điểm phải kiểm tra lại trước xác nhận.
4. Xét nhánh độc lập từ v4 nhưng COD chưa thu: sau chấp thuận hợp lệ, cần thu bao nhiêu, có khoản hoàn hay tự thu ngay không? Không cộng tiền nhánh COD vào nhánh đã trả đủ.

<details>
<summary>Đáp án gợi ý Bài 4 — báo giá và kiểm soát xác nhận</summary>

1. H chuyển thành 450.000đ; T 50.000đ; D mới = 500.000đ. C đã thu = 410.000đ, không có S/P nên số hoàn = 0đ, cần bổ sung 90.000đ. Đây không phải “hoàn −90.000đ”. Khi khách chưa đồng ý, v4 vẫn D = 410.000đ với H/J/T và phần giữ cũ; Q4 chưa được làm đơn phát sinh nợ có hiệu lực hoặc tự giải phóng J.
2. Bộ GWT tối thiểu: (a) Given v4 và J còn hủy được, When khách chấp thuận Q4 và kiểm tra lại đạt, Then chỉ một bản sửa có hiệu lực, hủy J × 1, D = 500.000đ, ghi còn thiếu 90.000đ, chưa tự thu; (b) Given Q4 chưa xác nhận, When khách từ chối, Then v4, J và tiền không đổi; (c) Given kho đã qua mốc khiến Q4 không còn khả thi, When bấm đồng ý, Then không áp Q4/không nhả J như hàng còn kho, chuyển kiểm tra chặn giao hoặc phương án mới theo chính sách; (d) Given yêu cầu đã có quyết định, When gửi lại cùng mã, Then trả cùng kết quả/trạng thái, không tăng lượng hủy hoặc khoản cần thu.
3. Cần lưu: định danh yêu cầu/bộ/thành phần và lượng; phiên bản đơn; giá và chính sách đã chốt cùng nguyên nhân; báo giá Q4/hạn hiệu lực/chấp thuận; bảng tiền trước/sau và số thực thu/hoàn/chờ hoàn; trạng thái thực hiện và nghĩa vụ giải phóng hàng. Có thể thêm mã giao dịch tiền và hồ sơ ngoại lệ. Ngay điểm xác nhận phải kiểm tra phiên bản, lượng còn hủy được, khả năng chặn thực hiện và chấp thuận đúng báo giá; đủ dữ liệu không thay cho kiểm tra trạng thái đang có hiệu lực.
4. Với C = 0đ của nhánh COD, sau chấp thuận D = 500.000đ, cần thu 500.000đ và hoàn 0đ. Không ghi cần thu 410.000đ **cộng thêm một lần nữa** 500.000đ, không tự thu khi chưa có sự kiện thu thật; nếu đã bàn giao số COD cũ thì theo dõi xác nhận điều chỉnh với bên thực hiện.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tiền ròng gốc của B có thể là 324.000đ nhưng số hoàn khi hủy B chỉ là 180.000đ mà không phải tính sai?
2. Khác nhau thế nào giữa bản chốt chính sách giao dịch và phiên bản hiện tại của đơn? Vì sao cần cả hai?
3. Vì sao giảm tổng nghĩa vụ không luôn dẫn đến một khoản tiền hoàn, kể cả hủy đã được xác nhận?
4. Khi khoản hoàn đang chờ trở thành thành công, thay đổi S và P thế nào để không đếm hai lần?
5. Một món đã giao bị ghi “đã hủy” có làm nó trở lại tồn khả dụng không? Dữ kiện nào còn thiếu?
6. Thông báo thanh toán cũ đến muộn khác gì thông báo lặp của giao dịch gốc? Điều đó ảnh hưởng ra sao đến B và ngân sách hoàn?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra — 1 đến 6</summary>

1. Bỏ B làm mất quyền trên hàng còn giữ theo chính sách đã chấp thuận: A tăng 60.000đ nền giá và mất 54.000đ mã, C mất 30.000đ mã. Vì vậy 324.000 − 60.000 − 54.000 − 30.000 = 180.000đ. Con số đúng phụ thuộc nhánh tính lại; nhánh bảo lưu lỗi bên bán có thể cho 324.000đ.
2. Bản chốt chính sách nêu quyền tính giá, tách bộ, bảo lưu và nguyên nhân; phiên bản đơn nêu lượng, giá trị và trạng thái mà báo giá dựa vào. Đúng chính sách mà dùng phiên bản cũ có thể hủy phần đã bàn giao; đúng phiên bản mà dùng giá/chính sách tùy ý lại sai quyền lợi.
3. Hoàn là dòng tiền từ số thực thu. COD chưa thu không có tiền để hoàn; thu một phần có thể vẫn còn thiếu cho hàng giữ. Phải đối chiếu C, S, P với D, không lấy chênh lệch tổng đơn làm lệnh hoàn bất kể thanh toán.
4. Chuyển cùng số tiền từ P sang S theo một khoản có định danh duy nhất. Ví dụ 180.000đ chờ thành công làm P giảm 180.000đ và S tăng 180.000đ; tổng S+P không đổi, không mở thêm quyền hoàn do cùng thông báo.
5. Không. Nhãn thương mại không chứng minh hàng đã nhận lại hoặc đủ điều kiện bán. Cần kết quả chặn giao/nhận lại thật, số lượng và tình trạng được phép nhập bán theo quy trình tương ứng; hủy phần chưa xuất khác với trả món đã giao.
6. Thông báo lặp không tăng C; khoản thu mới thực sự phải có định danh riêng và tăng C một lần sau xác minh. Cả hai đều không tự phục hồi B đã hủy hay chiếm lại hàng của khách khác; chỉ khoản thu mới làm thay đổi số tiền cần đối soát, vẫn phải trừ S và P trước khi tạo hoàn thêm.

</details>

## Checklist nghiệm thu

- [ ] Chỉ ra đúng bộ, thành phần và phần lượng còn được hủy; không sửa giá của bộ còn nguyên khi không có quan hệ điều kiện.
- [ ] Phân biệt hủy, chặn giao và trả hàng bằng trạng thái thực hiện thật, không tăng tồn cho hàng đã xuất chỉ bằng nhãn “đã hủy”.
- [ ] Có bản chốt giá/chính sách, nguyên nhân và căn cứ bảo lưu hoặc tính lại; không dùng giá danh mục mới ngầm định.
- [ ] Lần theo giá bộ, nền mã theo ngưỡng, phân bổ và quà; bảo toàn tổng nguyên đồng và không trừ cùng ưu đãi hai lần.
- [ ] Báo giá cho biết giá từng phần còn giữ, quyền lợi thay đổi, số hoàn hoặc số cần thu; ghi chấp thuận khi cần.
- [ ] Tính thử hoặc báo giá bị từ chối không làm hủy, giải phóng giữ, thu hoặc hoàn có hiệu lực.
- [ ] Kiểm tra phiên bản, lượng và khả năng dừng thực hiện tại điểm xác nhận; xử lý được báo giá lỗi thời.
- [ ] Đối soát C, S, P và D riêng; không hoàn trên số chưa thu, không đếm đôi khoản chuyển từ chờ sang thành công.
- [ ] Hai lần hủy nối tiếp và các yêu cầu đồng thời không làm hoàn vượt phần tiền đúng hoặc hủy vượt lượng còn được phép.
- [ ] Cùng yêu cầu và thông báo giải phóng/thu/hoàn bị gửi lặp chỉ có một kết quả nghiệp vụ tương ứng.
- [ ] Quà đã giao có phương án rõ; không tự khấu trừ giá niêm yết, tự thu hoặc tự tăng tồn khi chưa đủ căn cứ.
- [ ] Thanh toán muộn và kết quả COD/hoàn chưa rõ có hồ sơ đối soát, không phục hồi bộ hoặc báo thành công sai thực tế.

## Kết luận

Hủy một thành phần có thể đồng thời phá cấu hình bộ, làm mất ngưỡng ưu đãi, thay đổi quyền quà và tác động đến những dòng khách vẫn giữ. Phân tích đúng phải bắt đầu từ phạm vi số lượng và cam kết đã chốt, chọn đúng chính sách theo nguyên nhân, rồi mới tính tổng nghĩa vụ mới và đối soát tiền thực thu. Quyết định chỉ đáng tin khi hàng không bị giải phóng hai lần, tiền không bị hoàn hai lần, khách đã chấp thuận phần thay đổi cần chấp thuận và lịch sử vẫn giải thích được mọi đồng chênh lệch.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khả năng và giới hạn của nền tảng, không thay thế chính sách thương mại đã được phê duyệt. Bản chốt giá, quy tắc bảo lưu và các số tiền trong bài là thiết kế tình huống học tập; không suy ra mọi nền tảng tự hỗ trợ nguyên trạng các cơ chế này.

1. [Shopify Help Center — Considerations for editing orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/editing-orders/considerations). Tra cứu giới hạn sửa dòng đã thực hiện, đơn chứa bundle, tính lại giảm giá và khả năng hệ thống kho hoặc vận chuyển nhận đúng thay đổi.
2. [Shopify Help Center — Refunding orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/refunding-orders). Tra cứu hoàn toàn phần/một phần, phần tiền có thể hoàn và lựa chọn nhập lại hàng; dùng để phân biệt kết quả tiền với quyết định xử lý hàng.
3. [commercetools — Order Edits](https://docs.commercetools.com/api/projects/order-edits). Tra cứu thay đổi tài chính của đơn đã đặt, kết quả xem trước, áp dụng và phần trích trước/sau; đối chiếu thiết kế báo giá, phiên bản đơn và dấu vết điều chỉnh.
