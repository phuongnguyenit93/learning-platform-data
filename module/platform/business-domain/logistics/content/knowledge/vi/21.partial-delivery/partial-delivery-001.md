# Phân biệt giao một số kiện với giao một số món trong kiện

> **Trọng tâm bài học:** Phân biệt kết quả nhận nguyên một số kiện với kết quả nhận một số món bên trong kiện để xác định đúng phạm vi hàng, bằng chứng giao và COD. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái từ kết quả đã được xác nhận ở đúng cấp; mọi phần chưa nhận phải giữ được số lượng, vị trí và bên chịu trách nhiệm, kể cả khi quét trùng hoặc đồng bộ muộn.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao khi mô tả một kết quả giao một phần.
- Xác định quyền mở kiện, bảng kê nội dung và phạm vi POD cần có cho từng hình thức nhận hàng.
- Tính số lượng đã nhận, phần còn lại và COD phải thu theo chính sách của từng lần giao.
- Thiết kế quy tắc chuyển trạng thái và bàn giao phần chưa nhận mà không tạo thêm hoặc làm mất hàng.
- Kiểm chứng các trường hợp quét trùng, bản tin sai thứ tự, mất kết nối và lệch COD bằng kết quả quan sát được.

Một đơn hàng gồm ba kiện, người nhận chỉ nhận hai kiện, khác với việc người nhận mở một kiện và chỉ nhận hai món bên trong. Cả hai có thể khiến đơn hàng được hiển thị là **giao một phần**, nhưng không thể dùng cùng một bằng chứng, cùng đơn vị đếm hay cùng cách xử lý phần còn lại.

Trong phân tích nghiệp vụ logistics, sự khác biệt này quyết định hệ thống cho nhân viên xác nhận điều gì, ai đang giữ hàng, số tiền cần thu là bao nhiêu và bước tiếp theo có còn giao tiếp được hay phải hoàn về. Bài học tập trung vào sự khác biệt đó từ tiếp nhận đơn, đóng gói tại kho, bàn giao trung chuyển đến giao nhận, thu hộ và hoàn hàng.

## 1. Bốn đối tượng phải tách trước khi nói “giao một phần”

| Đối tượng | Ý nghĩa trong vận hành | Ví dụ | Không được suy diễn |
|---|---|---|---|
| Đơn hàng | Nhu cầu giao hàng gồm các dòng hàng, số lượng và điều kiện thương mại | Đơn DH-510 có 2 sản phẩm A, 3 sản phẩm B và 1 sản phẩm C | Một lần giao thành công chưa có nghĩa toàn bộ đơn đã giao đủ |
| Kiện hàng | Đơn vị vật lý được đóng gói, gắn mã và bàn giao | K01 chứa 2 A; K02 chứa 3 B và 1 C | Quét mã kiện không chứng minh từng món trong kiện đã được người nhận chấp nhận |
| Vận đơn | Hồ sơ vận chuyển theo phạm vi mà dịch vụ quy định | VĐ-510 liên kết K01 và K02 | Một vận đơn không mặc nhiên chỉ có một kiện; phải xác định quy tắc của dịch vụ |
| Lần giao | Một lần tổ chức giao đến người nhận, có thời gian, người thực hiện và kết quả riêng | LG-01 mang K01, K02; LG-02 giao tiếp phần chưa nhận | Kết quả của lần giao trước không được ghi đè khi có lần giao sau |

Một dòng hàng có thể được chia vào nhiều kiện; một kiện có thể chứa nhiều dòng hàng. Vì vậy, ngoài mã đơn và mã kiện, cần quan hệ **kiện nào chứa bao nhiêu của dòng hàng nào**. Với hàng quản lý theo số sê-ri, còn phải biết từng đơn vị cụ thể. Với hàng quản lý theo lô hoặc hạn sử dụng, cần bảo toàn thông tin tương ứng nếu nghiệp vụ có yêu cầu.

Trong bài này, “món” được hiểu là **đơn vị hàng có thể xác nhận nhận hoặc không nhận** theo thỏa thuận. Món không luôn đồng nghĩa với một dòng hàng: dòng “áo, số lượng 3 chiếc” có thể gồm ba đơn vị nhận độc lập. Ngược lại, một bộ sản phẩm bán nguyên bộ không mặc nhiên được tách thành các linh kiện để giao riêng.

**Câu hỏi mở đầu đúng:** “Người nhận được phép chọn nhận ở cấp kiện hay cấp món, và bằng chứng nào xác định phần đã nhận?” Không nên bắt đầu bằng câu hỏi “cần thêm trạng thái giao một phần ở đâu?”.

## 2. Hai hình thức giao một phần

### 2.1. Giao một số kiện: ranh giới nhận nằm ở mã kiện

Đơn có nhiều kiện. Người nhận chấp nhận trọn vẹn một hoặc một số kiện, các kiện còn lại chưa được nhận. Trong phạm vi này, hệ thống không ghi nhận lựa chọn một phần nội dung của kiện đã nhận.

Ví dụ: người nhận nhận K01, không nhận K02. Nếu dịch vụ không cho mở kiện và không có ngoại lệ thiếu hàng, K01 được xác nhận đã giao theo danh sách đóng gói có hiệu lực của K01. K02 vẫn cần kết quả riêng: chưa mang đến, từ chối, hẹn giao lại, hư hỏng hoặc lý do khác.

Không phải lúc nào giao thiếu kiện cũng là lựa chọn của người nhận. Nếu kho chỉ xuất K01 còn K02 chưa đến điểm giao, đó là giao theo đợt hoặc thiếu kiện ở khâu vận chuyển. Không được ghi K02 là “khách từ chối” chỉ để hoàn tất lần giao.

Điểm kiểm soát chính:

- Danh sách mã kiện dự kiến, thực mang đi và thực giao phải tách biệt.
- Bằng chứng giao hàng phải chỉ rõ những mã kiện được nhận, không chỉ có chữ ký chung cho cả vận đơn.
- Kiện chưa giao cần có vị trí, người hoặc đơn vị đang giữ và hướng xử lý tiếp.
- Nếu không có thông tin đóng gói đáng tin cậy, chỉ nên kết luận giao được những kiện nào; không khẳng định chính xác các món đã giao từ việc quét mã kiện.

### 2.2. Giao một số món trong kiện: ranh giới nhận nằm trong nội dung kiện

Một kiện được mở theo chính sách cho phép. Người nhận chấp nhận một phần số lượng hoặc một số loại hàng, còn phần khác vẫn thuộc trách nhiệm vận chuyển hoặc phải hoàn lại.

Ví dụ: K02 chứa 3 B và 1 C. Người nhận lấy 2 B, không lấy 1 B và 1 C. K02 đã xuất hiện tại điểm giao nhưng **không được đánh dấu toàn bộ nội dung là đã giao**.

So với giao theo kiện, nghiệp vụ này cần thêm:

- Quyền mở kiện và quyền nhận một phần nội dung tại điểm giao.
- Danh sách hàng và số lượng chính xác theo từng kiện; số sê-ri nếu có.
- Kết quả nhận ở cấp dòng hàng hoặc đơn vị hàng, không chỉ một cờ cho mã kiện.
- Bằng chứng kiểm đếm, lý do không nhận và xác nhận phần đã nhận.
- Cách đóng lại, niêm phong, gắn mã, bàn giao và đối soát phần còn lại.
- Quy tắc tính lại COD và xử lý chênh lệch so với số tiền ban đầu.

Nếu dịch vụ chỉ cho chọn nhận nguyên kiện, yêu cầu nhận vài món trong kiện không thể được xử lý bằng cách chọn “giao một phần” rồi nhập số tiền tùy ý. Phải từ chối thao tác không được phép hoặc chuyển đúng luồng xin duyệt ngoại lệ; chưa được coi là đã có quyền mở và chia hàng.

### 2.3. Bảng phân biệt phục vụ thiết kế quy tắc

| Khía cạnh | Giao một số kiện | Giao một số món trong kiện |
|---|---|---|
| Đơn vị xác nhận nhận | Mã kiện và toàn bộ phạm vi nội dung được kiện đại diện | Dòng hàng, số lượng hoặc đơn vị hàng cụ thể trong kiện |
| Cần mở kiện để chọn hàng | Không cần trong luồng nhận nguyên kiện | Có, và phải được cho phép |
| Ý nghĩa của quét mã kiện | Xác định kiện đang được xử lý | Chỉ xác định vỏ chứa; chưa biết những món nào được nhận |
| Bằng chứng trọng tâm | Danh sách kiện nhận/không nhận và xác nhận của người nhận | Bảng kê món nhận/không nhận, kiểm đếm và xác nhận phù hợp |
| Phần còn lại | Các kiện chưa giao, thường còn nguyên đơn vị bao gói | Hàng còn lại trong kiện đã mở, có thể phải đóng lại thành kiện mới |
| COD | Tính theo phần nghĩa vụ được phân bổ cho các kiện nhận | Tính theo phần hàng thực nhận và chính sách giá, phí, giảm trừ liên quan |
| Bàn giao tiếp | Bàn giao từng mã kiện chưa giao | Bàn giao cả số lượng hàng tồn và đơn vị bao gói đang chứa chúng |
| Rủi ro điển hình | Nhầm “một kiện đã giao” thành “cả vận đơn đã giao” | Không rõ phần hàng còn lại thuộc ai, thất thoát nội dung hoặc thu sai tiền |

## 3. Điều kiện từ kho để giao một phần có thể kiểm soát

Không thể đợi đến điểm giao mới bổ sung toàn bộ thông tin chia hàng. Khi tiếp nhận đơn và đóng gói, BA cần làm rõ các điều kiện đầu vào sau.

### 3.1. Chính sách đi cùng lô hàng, không chỉ nằm trong lời dặn

Hồ sơ cần cho biết có cho phép giao nguyên một số kiện không, có cho nhận một số món trong kiện không, ai được phê duyệt ngoại lệ và người nhận có được kiểm tra hàng trước khi xác nhận không. Đây là các quyền khác nhau.

Ví dụ, “được kiểm hàng” có thể chỉ cho phép xem hàng trước khi quyết định nhận toàn bộ, không bao gồm quyền lấy hai trong ba sản phẩm. “Được giao theo đợt” cũng không tự động cho phép mở bao bì tại điểm giao.

Chính sách nên được xác định theo dịch vụ hoặc thỏa thuận đã áp dụng cho đơn. Nếu chính sách thay đổi giữa chặng, phải biết phiên bản nào có hiệu lực với lần giao đang xử lý, thay vì âm thầm dùng cấu hình mới để sửa lịch sử.

### 3.2. Danh sách đóng gói phải phản ánh thực tế

Một bảng kê tối thiểu có thể gồm:

| Mã kiện | Dòng hàng | Hàng hóa | Số lượng đóng | Đơn vị | Thuộc tính cần theo dõi |
|---|---|---|---:|---|---|
| K01 | D01 | A | 2 | chiếc | Không quản lý sê-ri trong ví dụ |
| K02 | D02 | B | 3 | chiếc | Không quản lý sê-ri trong ví dụ |
| K02 | D03 | C | 1 | chiếc | Không quản lý sê-ri trong ví dụ |

Tổng số lượng đóng theo mỗi dòng phải khớp phạm vi xuất kho thực tế; hàng chưa xuất hoặc được chia sang đợt khác phải có trạng thái riêng. Khi đóng lại hoặc đổi kiện ở điểm trung chuyển, quan hệ nội dung phải được cập nhật có lịch sử. Không được tiếp tục lấy bảng đóng gói cũ để suy ra nội dung hiện tại.

Nếu người nhận báo “chỉ thấy 2 B” trong khi bảng kê K02 ghi 3 B, cần phân biệt:

- **Nhận một phần có chủ ý:** ba B đã được kiểm đếm, khách chọn hai B và một B còn lại được bàn giao rõ ràng.
- **Thiếu hàng khi mở kiện:** chỉ tìm thấy hai B; đơn vị B còn thiếu chưa được xác định ở đâu.

Trường hợp thứ hai là ngoại lệ thiếu hàng cần điều tra trách nhiệm, không phải bằng chứng rằng người giao đang giữ một B để giao lại.

### 3.3. Tách hoàn thành hàng hóa khỏi hoàn thành tiền

Có thể hàng đã được người nhận chấp nhận nhưng tiền COD chưa nộp về; cũng có thể tiền đã ghi nhận nhưng hàng chưa đủ bằng chứng giao. Hai trục này phải kiểm tra riêng.

- Trục hàng hóa: hàng nào đã nhận, hàng nào còn ở đâu, hàng nào cần xử lý ngoại lệ.
- Trục tiền: phải thu bao nhiêu cho phần đã nhận, thực thu bao nhiêu, đã bàn giao/nộp bao nhiêu, còn chênh lệch nào.

Không mở lại quyền giao cùng một món chỉ vì người giao chưa nộp COD. Ngược lại, một giao dịch thu tiền không tự làm toàn bộ kiện thành đã giao.

## 4. Sản phẩm mẫu: cùng đơn, hai kết quả khác nhau

Các số liệu sau là giả định minh họa, không phải bảng giá hay quy định bắt buộc của dịch vụ.

Đơn DH-510, vận đơn VĐ-510 gồm:

- K01: 2 A, mỗi A giá 200.000 đồng, tổng 400.000 đồng.
- K02: 3 B, mỗi B giá 100.000 đồng, và 1 C giá 300.000 đồng, tổng 600.000 đồng.
- Tổng tiền hàng: 1.000.000 đồng. Chưa trả trước, không giảm giá.
- Phí giao 30.000 đồng do người nhận trả, thu một lần ở lần đầu có hàng được chấp nhận. Không thu lại ở lần giao tiếp trong ví dụ.
- COD dự kiến cho cả đơn: 1.030.000 đồng. Không có phí hoàn trong phép tính minh họa.

Hai nhánh dưới đây **độc lập**, đều bắt đầu từ lúc chưa giao món nào và chưa thu tiền. Không cộng kết quả nhánh A vào nhánh B.

### Nhánh A: chỉ nhận K01

Người giao mang đủ K01, K02. Người nhận chấp nhận K01 nguyên kiện, chưa nhận K02 và hẹn giao tiếp.

| Nội dung | Kết quả |
|---|---|
| Kiện đã giao đủ | K01 |
| Kiện chưa giao | K02, vẫn chứa 3 B và 1 C |
| Hàng đã giao suy ra từ bảng kê hợp lệ | 2 A |
| COD cần thu lần này | 400.000 + 30.000 = 430.000 đồng |
| Tiền hàng còn có thể thu ở lần giao tiếp | 600.000 đồng nếu nhận hết K02 |
| Phần còn lại cần bàn giao | Một kiện K02, kèm lý do và kế hoạch giao lại |

Bằng chứng giao hàng phải nêu K01 được nhận và K02 chưa nhận. Chữ ký ghi chung “nhận đủ VĐ-510” sẽ mâu thuẫn với kết quả thực tế.

### Nhánh B: nhận K01 và nhận hai B trong K02

Giả sử chính sách cho phép mở K02 và nhận từng món. Người nhận chấp nhận nguyên K01 và 2 B trong K02; 1 B và 1 C không được nhận. Kiểm đếm xác nhận phần không nhận vẫn còn đủ để bàn giao lại.

| Nội dung | Kết quả |
|---|---|
| Kiện đã giao đủ nội dung | K01 |
| Kiện có nội dung được giao một phần | K02 |
| Hàng đã giao | 2 A và 2 B |
| Hàng chưa giao | 1 B và 1 C |
| COD cần thu lần này | 400.000 + 200.000 + 30.000 = 630.000 đồng |
| Tiền hàng còn có thể thu nếu giao hết phần còn lại | 100.000 + 300.000 = 400.000 đồng |
| Phần còn lại cần bàn giao | 1 B và 1 C trong bao gói được kiểm soát, không chỉ ghi “còn K02” |

Nếu chỉ đếm số kiện đã xuất hiện tại điểm giao, cả K01 và K02 đều đã đến. Nếu đếm kiện đã giao đủ, chỉ có K01. Nếu đếm đơn vị hàng đã nhận, kết quả là bốn trên sáu đơn vị. Ba chỉ số này trả lời ba câu hỏi khác nhau, không được thay thế cho nhau.

### Kiểm tra cân bằng

Ở nhánh A, 430.000 đồng đã phải thu cộng 600.000 đồng dự kiến còn thu bằng 1.030.000 đồng. Ở nhánh B, 630.000 đồng cộng 400.000 đồng cũng bằng 1.030.000 đồng.

Phép cộng này đúng vì ví dụ đã cố định giá, không giảm trừ và chỉ thu một lần phí giao. Trong nghiệp vụ thật, nhận một phần có thể làm thay đổi giảm giá theo bộ, phân bổ tiền trả trước hoặc phí hoàn. Khi đó phải có quy tắc được chủ hàng chấp thuận, không tự chia COD ban đầu theo số kiện hay tự lấy tổng tiền chia đều cho số món.


### Hồ sơ đầu-cuối và đầu ra để triển khai nhánh B

Phần này tiếp nối **chỉ nhánh B**, không cộng dữ liệu nhánh A. Kho xác nhận bảng kê K01/K02 như trên trước khi xuất và ghi người giao tiếp nhận đủ hai kiện cho LG-01. LG-01 được áp dụng chính sách cho chọn món; người nhận xác nhận 2 A và 2 B, người giao kiểm đếm còn 1 B và 1 C. Giả định người giao thực thu đủ 630.000 đồng, không có điều chỉnh giá, phí hoặc tiền trả trước.

Người giao đóng 1 B và 1 C vào K03 theo quy trình, lưu liên kết từ K02 và bàn giao về kho. Kho ký nhận đủ nội dung K03; chủ hàng quyết định hoàn thay vì giao tiếp và sau đó xác nhận nhận lại đủ 1 B, 1 C. Người giao nộp đủ 630.000 đồng, được đối chiếu trong bảng kê COD BK-510. Các xác nhận nhận kho, nhận hoàn và nhận tiền là ba bằng chứng khác nhau, không thay thế cho nhau.

**Phiếu quy tắc nghiệp vụ mẫu:** các mã dưới đây dùng để truy vết yêu cầu, không phải mã chuẩn ngành.

| Mã | Điều kiện / sự kiện | Hiệu lực được phép | Chặn hoặc chuyển xử lý nếu không đạt |
|---|---|---|---|
| PD-01 | LG-01 mang K01/K02; phiên bản chính sách cho nhận món và bảng kê có hiệu lực | Cho nhập số nhận theo dòng của K02; số nhận không vượt số đang được phép giao | Thiếu quyền hoặc thiếu bảng kê: chưa xác nhận chia món, không nhập COD tùy ý để thay kết quả hàng |
| PD-02 | POD liên kết LG-01, nhận nguyên K01 và 2 B của K02 | Xác nhận 2 A, 2 B đã giao; K02 giao một phần nội dung; phần chưa nhận là 1 B, 1 C | POD ghi nhận đủ toàn vận đơn: yêu cầu xác nhận đúng phạm vi trước khi chấp nhận kết quả |
| PD-03 | Kết quả PD-02 hợp lệ; phí lần đầu 30.000 đồng chưa thu | Phải thu 630.000 đồng; ghi thực thu riêng theo chứng từ | Thực thu khác phải thu: mở chênh lệch, không tự đổi số lượng giao hoặc miễn phí |
| PD-04 | Kiểm đếm K03 có 1 B, 1 C từ K02 và hai bên xác nhận bàn giao | Chuyển bên giữ từ người giao sang kho; số lượng hàng toàn đơn không tăng | Chỉ có quét của người giao, chưa có nhận kho: giữ trách nhiệm bên giao và theo dõi chờ đối chiếu |
| PD-05 | Chủ hàng chọn hoàn; có xác nhận nhận lại đủ phần còn lại và COD BK-510 đã đối chiếu | Kết thúc xử lý: giao một phần, hoàn phần còn lại; hoàn tất riêng trục tiền | Có quyết định hoàn nhưng chưa nhận lại: chưa đóng trách nhiệm hàng đang hoàn |
| PD-06 | Cùng mã sự kiện kết quả LG-01 được gửi lại, hoặc bản tin đang giao cũ tới muộn | Không tăng số lượng/tiền; không làm lùi kết quả giao đã xác nhận; giữ nhật ký để truy vết | Cùng mã sự kiện nhưng nội dung khác: báo xung đột, không chọn ngẫu nhiên một bản làm kết quả |

**Bản kết quả cuối cùng để đối chiếu nghiệm thu:**

| Phạm vi | Kết quả hàng và trách nhiệm | Kết quả tiền / bằng chứng |
|---|---|---|
| LG-01 | Đã kết thúc; 2 A và 2 B được nhận; 1 B, 1 C chuyển hoàn sau kiểm đếm | POD chỉ rõ phần nhận; phải thu = thực thu = 630.000 đồng |
| K01 | Đã giao đủ 2 A | Bảng kê đóng gói và POD liên kết K01 |
| K02 / K03 | K02 giữ lịch sử 2 B đã giao; K03 chứa 1 B, 1 C chuyển từ K02 và đã hoàn chủ hàng | Biên bản đóng lại, xác nhận kho nhận và chủ hàng nhận hoàn truy được về K02 |
| DH-510 / VĐ-510 | Đã xử lý xong với kết quả giao một phần và hoàn phần còn lại, không phải giao đủ | BK-510: phải thu 630.000; thực thu 630.000; đã nộp 630.000; lệch thu và lệch nộp đều 0 đồng |
| Kiểm soát toàn phạm vi xuất | A: xuất 2 = giao 2; B: xuất 3 = giao 2 + hoàn 1; C: xuất 1 = giao 0 + hoàn 1; không còn hàng đang chờ xử lý | 400.000 đồng hàng chưa nhận không phải tiền người giao đã thu hoặc đang nợ; không tạo lần thu mới sau quyết định hoàn |

**Ba lựa chọn thiết kế và lý do:**

1. Dùng kết quả dòng hàng cho K02 nhưng vẫn cho nhận nguyên K01, vì cùng một lần giao có thể chứa hai cấp xác nhận. Cờ “giao một phần” duy nhất không đủ để biết 2 B đã nhận hay còn trong kiện.
2. Lưu quan hệ chuyển nội dung K02 → K03 và xác nhận hai bên, vì đổi bao gói chỉ đổi nơi chứa/bên giữ, không tạo một đơn hàng hoặc thêm 1 B, 1 C mới.
3. Đối soát hàng và tiền riêng, liên kết bằng LG-01/POD/BK-510, vì hoàn 400.000 đồng giá trị hàng chưa nhận không đồng nghĩa người giao thiếu 400.000 đồng tiền mặt.

**Ngoại lệ của hồ sơ mẫu:** nếu khi mở K02 chỉ thấy 2 B và 1 C, không xác nhận một B “còn lại” trong K03. K03 lúc đó chỉ được ghi nội dung thực kiểm đếm là 1 C sau khi người nhận lấy 2 B; một B thiếu phải được ghi ngoại lệ điều tra. Hàng thiếu không đủ điều kiện giao lại hoặc xác nhận hoàn; chưa thể dùng bản kết quả đóng trách nhiệm ở bảng trên. Nếu LG-01 được ghi ngoại tuyến, phải giữ POD và thực thu cục bộ, hiển thị chờ đồng bộ; chỉ áp dụng hiệu lực sau khi máy chủ kiểm tra xung đột và không cộng lại khi gửi lại cùng sự kiện.

## 5. Ghi nhận kết quả, bằng chứng và trách nhiệm bàn giao

### 5.1. Một lần giao cần ghi đủ phạm vi

Kết quả lần giao nên xác định được:

- Mã lần giao, vận đơn, người giao và danh sách kiện thực mang đến.
- Với giao theo kiện: từng kiện được nhận hay chưa nhận, lý do tương ứng.
- Với giao theo món: từng dòng hàng hoặc đơn vị hàng, số lượng đã nhận, số lượng chưa nhận và lý do; gắn với kiện nguồn.
- Bằng chứng nhận hàng có phạm vi phù hợp, thời điểm nghiệp vụ xảy ra và thời điểm hệ thống nhận dữ liệu.
- Số tiền được phép thu, số tiền thực thu, phương thức thu và tham chiếu giao dịch nếu có.
- Người đang giữ phần chưa giao, địa điểm tiếp nhận tiếp theo và kế hoạch giao lại, hoàn hoặc chờ xử lý.

Không cần mọi kết quả chưa nhận đều có cùng lý do. Trong một lần giao, một kiện có thể bị khách từ chối, kiện khác chưa được mang đi do còn tại kho. Gom tất cả vào “giao thất bại” sẽ che mất hành động vận hành cần làm.

### 5.2. Bằng chứng giao hàng phải trả lời “đã nhận cái gì?”

Bằng chứng giao hàng, thường gọi là POD, có thể là xác nhận điện tử, chữ ký, mã xác nhận hoặc hình ảnh theo dịch vụ. Giá trị nghiệp vụ không nằm ở việc có một tệp ảnh hay một chữ ký, mà ở việc bằng chứng đó liên kết với phạm vi hàng được nhận.

Với nhánh A, nội dung xác nhận phải thể hiện K01 được nhận, K02 chưa nhận. Với nhánh B, cần thể hiện cả 2 A và 2 B được nhận, còn 1 B và 1 C không được nhận. Nếu bằng chứng được lấy trước khi khách chọn bỏ bớt hàng, phải lấy lại hoặc bổ sung xác nhận theo quy trình; không dùng xác nhận “nhận đủ” cho kết quả đã thay đổi.

Ảnh vỏ kiện hỗ trợ kiểm tra tình trạng bao gói nhưng không tự chứng minh số lượng món bên trong. Nhật ký quét chứng minh thao tác với mã hàng hoặc mã kiện, không tự thay thế ý chí chấp nhận của người nhận. Chỉ thu thập thông tin người nhận và hình ảnh cần thiết cho giao hàng, đối soát, xử lý tranh chấp theo chính sách áp dụng.

### 5.3. Phần không nhận phải có chuỗi trách nhiệm liên tục

Sau giao một phần, trách nhiệm không kết thúc ở dòng “khách không nhận”. Luồng kiểm soát cần nối tiếp:

```mermaid
flowchart TD
    A["Xác định phần không nhận theo kiện hoặc món"] --> B["Kiểm đếm số lượng và tình trạng"]
    B --> C{"Số lượng thực tế khớp bảng kê?"}
    C -->|Không| X["Ghi ngoại lệ thiếu hoặc thừa và bên đang giữ"]
    C -->|Có| D["Đóng lại, niêm phong và liên kết mã bao gói"]
    D --> E["Bên giao lập bảng kê bàn giao"]
    E --> F{"Bên nhận đối chiếu và xác nhận đủ?"}
    F -->|Không| X
    F -->|Có| G["Chuyển trách nhiệm giữ hàng sang bên nhận"]
    G --> H{"Quyết định cho phần còn lại"}
    H -->|Giao tiếp| I["Lập lần giao mới cho đúng phần còn lại"]
    H -->|Hoàn| J["Theo dõi hoàn đến xác nhận chủ hàng nhận lại"]
    X --> K["Đối soát và xử lý có thẩm quyền trước khi đóng trách nhiệm"]
```

Ở nhánh A, có thể tiếp tục bàn giao K02 nguyên kiện, kiểm tra mã và niêm phong. Ở nhánh B, K02 đã mở nên cần ghi 1 B và 1 C còn lại cùng tình trạng bao gói. Nếu đóng thành kiện mới K03, phải lưu quan hệ K03 chứa phần còn lại từ K02. Không tạo K03 như một lô hàng mới độc lập làm tăng thêm tồn hàng.

Mã K02 vẫn giữ lịch sử hàng từng chứa và hàng đã giao. Khi K03 được quét tại kho, không được làm mất việc 2 B đã giao thành công từ K02. Nếu giữ mã K02 cho phần hàng còn lại theo quy định nội bộ, cũng phải có phiên bản nội dung sau mở kiện và dấu vết kiểm đếm, tránh để người sau hiểu K02 vẫn chứa đủ 3 B và 1 C.

Trước khi điểm tiếp nhận xác nhận bàn giao, phần còn lại vẫn phải có bên chịu trách nhiệm đang giữ. Quét “đã về kho” từ thiết bị người giao không đủ thay cho xác nhận nhận lại của kho nếu quy trình yêu cầu đối chiếu hai bên.

## 6. Quy tắc trạng thái và số lượng để tránh giao trùng

### 6.1. Tách trạng thái tổng hợp khỏi sự kiện thực tế

Một trạng thái tổng “giao một phần” ở vận đơn hoặc đơn hàng hữu ích cho tra cứu, nhưng phải được tổng hợp từ kết quả có căn cứ ở cấp thấp hơn.

Ví dụ diễn giải trạng thái, không phải danh sách bắt buộc dùng chung cho mọi hệ thống:

| Cấp theo dõi | Nhánh A | Nhánh B |
|---|---|---|
| Lần giao LG-01 | Kết thúc, có hàng được nhận và có phần chưa nhận | Kết thúc, có hàng được nhận và có phần chưa nhận |
| K01 | Đã giao đủ | Đã giao đủ |
| K02 | Chưa giao | Đã giao một phần nội dung |
| Đơn/vận đơn | Đã giao một phần, còn phần cần xử lý | Đã giao một phần, còn phần cần xử lý |
| COD | Phải thu 430.000 đồng cho kết quả hiện tại | Phải thu 630.000 đồng cho kết quả hiện tại |

“Lần giao đã kết thúc” không đồng nghĩa “đơn đã giao đủ”. Nếu khách sau đó không nhận phần còn lại và hàng được hoàn chủ hàng, đơn có thể kết thúc xử lý với kết quả giao một phần và hoàn phần còn lại. Không đổi toàn bộ thành “đã giao đủ” chỉ vì không còn việc giao tiếp.

### 6.2. Cân bằng hàng ở cùng một phạm vi đếm

Trong một phạm vi hàng đã xuất xác định, tại cùng một thời điểm, mỗi đơn vị phải thuộc đúng một nhóm loại trừ nhau, chẳng hạn:

```text
Số lượng đã xuất của dòng hàng
= Đã giao được xác nhận
+ Đang chờ giao/giao lại trong chuỗi vận chuyển
+ Đang hoàn
+ Đã hoàn chủ hàng
+ Đang xử lý ngoại lệ thiếu/mất/hỏng theo quy định
```

Đây là cách kiểm tra bảo toàn số lượng; tên nhóm thực tế tùy quy trình. Không cộng “đã xuất” và “đang giao” như hai lượng tồn độc lập. Hàng đã về kho nhưng đang chờ hoàn chưa được tính đồng thời vào “chờ giao lại” và “đang hoàn”. Hàng được phát hiện thiếu cần vào luồng ngoại lệ, không tạo số lượng còn lại giả để cân bằng.

Số lượng giao thêm ở một lần giao không được vượt số lượng còn được phép giao của dòng tương ứng. Khi nghiệp vụ có số sê-ri, kiểm tra trên từng sê-ri, không chỉ tổng số chiếc. Chỉnh sửa kết quả phải có quyền, lý do và dấu vết điều chỉnh; không xóa sự kiện giao cũ để làm cho báo cáo trông khớp.

### 6.3. Quét trùng không được tạo thêm hàng đã giao hoặc tiền phải thu

Người giao có thể quét K01 hai lần vì màn hình chưa phản hồi. Nếu cùng một sự kiện được gửi lại, hệ thống chỉ áp dụng hiệu lực một lần. Nhật ký vẫn có thể lưu dấu lần gửi lại để tra cứu kỹ thuật, nhưng số lượng giao và COD không tăng lần hai.

Cần phân biệt:

- Gửi lại cùng kết quả của LG-01: không sinh thêm giao nhận hoặc nghĩa vụ thu tiền.
- LG-02 thực sự giao phần còn lại: là nghiệp vụ mới, chỉ được xử lý phần còn đủ điều kiện.
- Quét lại K01 để kiểm tra hoặc bàn giao nội bộ: không phải một xác nhận người nhận nhận hàng mới.

Không nên chỉ chặn mọi lần quét lặp cùng mã kiện. Một kiện có thể được quét hợp lệ ở nhiều chặng và nhiều lần giao. Phải biết mã sự kiện, loại thao tác, lần giao và phạm vi hàng mà thao tác tác động.

### 6.4. Cập nhật sai thứ tự không được làm lùi kết quả đã xác nhận

Ví dụ, LG-01 đã xác nhận giao K01; sau đó hệ thống mới nhận một bản tin cũ “K01 đang đi giao” từ thiết bị trung chuyển. Nếu dùng bản tin đến sau để ghi đè đơn giản, K01 sẽ quay về trạng thái có thể giao lại.

Quy tắc nghiệp vụ cần yêu cầu:

1. Giữ cả thời điểm thao tác và thời điểm nhận bản tin.
2. Kiểm tra quan hệ sự kiện, lần giao và phiên bản kết quả đang có hiệu lực.
3. Bản tin vận hành cũ không tự đảo xác nhận giao hoặc tạo thêm phần hàng có thể giao.
4. Khi dữ liệu mâu thuẫn, đưa vào xử lý ngoại lệ hoặc điều chỉnh có thẩm quyền, không tự chọn bản tin đến cuối.

Thời gian trên thiết bị có thể sai, nên chỉ sắp xếp theo đồng hồ thiết bị cũng chưa đủ. Mục tiêu là bảo toàn kết quả giao đã được xác minh, đồng thời vẫn giữ lịch sử để đối soát.

### 6.5. Mất kết nối: tách ghi nhận tại chỗ và kết quả đã đồng bộ

Khi cho phép làm việc ngoại tuyến, ứng dụng phải thể hiện rõ kết quả còn chờ đồng bộ. Thiết bị lưu được mã sự kiện, nội dung nhận hàng, bằng chứng và tiền thực thu để khi gửi lại không tạo bản ghi giao mới.

Không cho chọn nhận từng món nếu thiết bị không có danh sách nội dung kiện và chính sách còn hiệu lực cần thiết. Khi kết nối lại, kiểm tra số lượng còn được phép giao và xung đột với các kết quả khác trước khi chấp nhận cập nhật. Nếu cùng một phần hàng đã được thiết bị khác xác nhận, phải xử lý xung đột, không âm thầm cộng dồn.

Tiền mặt đã thực thu ngoại tuyến là sự kiện cần đối soát, kể cả khi kết quả hàng bị xung đột. Không xóa số tiền thực thu để “khớp” trạng thái máy chủ; ghi rõ chênh lệch và giải quyết theo trách nhiệm được phân công.

## 7. COD và đối soát khi phần nhận nhỏ hơn phần mang đi

### 7.1. Không đồng nhất ba con số

- **COD dự kiến ban đầu:** số tiền theo phương án giao ban đầu.
- **COD phải thu cho phần được nhận:** tính lại từ kết quả nhận và quy tắc đã được duyệt.
- **COD thực thu:** số tiền người nhận thực tế đã trả.

Sau đó còn số tiền người giao đã nộp hoặc bàn giao, vốn là bước đối soát nội bộ khác. Giao một phần không phải lý do cho phép tùy ý sửa tiền thực thu hay tự xóa khoản thiếu.

Một cách biểu diễn quy tắc tính phải thu là:

```text
Phải thu cho phần nhận
= Giá trị hàng thực nhận theo giá áp dụng
- Giảm giá được phân bổ hợp lệ cho phần đó
+ Phí người nhận phải trả ở lần này
- Tiền đã trả/đã thu trước được cấn trừ hợp lệ vào nghĩa vụ này
```

Cần quy định rõ từng khoản để không trừ tiền trả trước hai lần. Đơn vị vận chuyển không tự quyết thay chủ hàng cách phân bổ khuyến mại, giá bộ, tiền cọc hoặc phần cần hoàn lại cho khách.

### 7.2. Bảng kê COD phải nối được với bằng chứng giao

Tối thiểu, một dòng đối soát cần truy ngược được vận đơn, lần giao, phạm vi hàng nhận, số phải thu, số thực thu, người giữ tiền, tham chiếu thanh toán và trạng thái nộp tiền. Với nhánh B, chỉ ghi “K02 giao một phần, COD 630.000” là chưa đủ nếu không nhìn ra 630.000 đồng gồm K01, 2 B và phí giao.

Ví dụ ở nhánh B, hệ thống tính phải thu 630.000 đồng nhưng người giao ghi thực thu 600.000 đồng:

- Giữ nguyên kết quả hàng nếu POD đã xác minh người nhận nhận đúng 2 A và 2 B.
- Ghi thiếu thu 30.000 đồng và chuyển xử lý theo quy trình; không tự coi phí giao đã được miễn.
- Không đổi kết quả thành chỉ giao ít hàng hơn để ép số phải thu về 600.000 đồng.
- Khi có phê duyệt miễn phí hoặc khoản bổ sung được thu, ghi điều chỉnh/giao dịch liên quan và giữ dấu vết nguyên nhân.

Ngược lại, thu đủ COD ban đầu 1.030.000 đồng ở nhánh B là thừa so với 630.000 đồng phải thu của lần này theo giả định. Cần ghi nhận chênh lệch và xử lý hoàn/cấn trừ được phê duyệt, không tự coi phần chưa nhận đã được giao vì khách đã trả tiền.

### 7.3. Khi phần còn lại chuyển sang hoàn

Nếu 1 B và 1 C ở nhánh B được hoàn thay vì giao tiếp, khoản 400.000 đồng là tiền hàng chưa thu trong ví dụ, không mặc nhiên là khoản người giao đang nợ. Phí hoàn, nếu có, thuộc nghĩa vụ của bên nào phải xét riêng theo hợp đồng.

Việc hoàn cần bảng kê và xác nhận nhận lại. Không đóng trách nhiệm phần hàng còn lại chỉ bằng quyết định “không giao tiếp”; phải biết hàng đã về đúng nơi hay vẫn đang vận chuyển về.

## 8. Các tiêu chí nghiệm thu thể hiện đúng hai hình thức

Các tình huống dưới đây dùng lại giả định của DH-510. Mỗi tình huống bắt đầu từ dữ liệu đầu vào phù hợp của chính nó, không mặc nhiên cộng dồn tất cả các tình huống thành một hành trình.

| Tình huống kiểm tra | Kết quả phải quan sát được |
|---|---|
| Nhận nguyên K01, K02 hẹn giao lại | Ghi K01 đã giao; K02 chưa giao và có lý do hẹn lại; COD phải thu 430.000 đồng; đơn/vận đơn chưa giao đủ |
| Nhận K01 và 2 B trong K02, chính sách cho phép | Ghi 2 A và 2 B đã nhận; 1 B và 1 C chưa nhận; K02 không bị đánh dấu giao đủ; COD phải thu 630.000 đồng |
| Chỉ cho nhận nguyên kiện nhưng thao tác chọn 2 B | Không chấp nhận kết quả chia món như giao hợp lệ; hướng sang quy trình được phép hoặc xin duyệt ngoại lệ |
| K02 chưa đến điểm giao nhưng nhân viên chọn khách từ chối | Không được ghi lý do sai với phạm vi thực mang đến; phải phản ánh K02 chưa được mang đi/giao theo đợt |
| Gửi lại cùng sự kiện xác nhận K01 | Chỉ tính một lần giao 2 A và một lần nghĩa vụ tiền tương ứng; không tăng COD vì gửi lại |
| Bản tin “đang giao K01” cũ đến sau POD nhận K01 | Không làm K01 quay lại số lượng có thể giao; vẫn truy vết được bản tin cũ |
| Ghi nhận nhánh B ngoại tuyến rồi đồng bộ lại nhiều lần | Giữ đủ bằng chứng, số lượng và tiền thực thu; chỉ một hiệu lực nghiệp vụ; xung đột nếu có được đưa ra xử lý rõ ràng |
| Nhánh B đóng 1 B và 1 C vào K03 | Truy được K03 từ K02, không tạo thêm số lượng hàng; khi nhận kho phải đối chiếu đủ 1 B và 1 C |
| Bảng kê ghi K02 có 3 B nhưng mở ra chỉ thấy 2 B | Phân biệt thiếu hàng với khách chọn không nhận; không tự sinh 1 B “còn chờ giao” khi chưa xác định tồn tại |
| Phải thu 630.000 đồng nhưng thực thu 600.000 đồng | Báo chênh lệch 30.000 đồng; không tự đổi hàng đã nhận hoặc miễn phí để cân bằng |
| Giao tiếp sau nhánh A và khách nhận hết K02 | Chỉ thêm 3 B và 1 C đã giao, phải thu thêm 600.000 đồng; không thu lại phí 30.000 đồng theo giả định |
| Hoàn phần còn lại sau nhánh B | Giữ kết quả 2 A và 2 B đã giao; theo dõi hoàn 1 B và 1 C đến xác nhận nhận lại; không đổi thành giao đủ |

Khi nghiệm thu, cần xem đồng thời màn hình tác nghiệp, nhật ký quét, POD, quan hệ đóng gói và bảng kê COD. Một nhãn “giao một phần” hiển thị đúng chưa chứng minh các số lượng, tiền và trách nhiệm bên dưới đã đúng.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | “Vận đơn có hai kiện, quét một kiện thành công thì đã giao một nửa giá trị.” | Nhầm số bao gói với giá trị hàng; K01 và K02 lần lượt có giá trị 400.000 và 600.000 đồng, còn phí không mặc định chia theo số kiện | Sai: thu 515.000 đồng cho K01. Đúng: tra nội dung/giá và phí có hiệu lực, thu 400.000 + 30.000 = 430.000 đồng theo nhánh A |
| 2 | “Khách ký nhận rồi thì được đánh dấu cả kiện.” | Chữ ký có thể chỉ phủ một phần nội dung; đánh dấu cả K02 sẽ làm mất 1 B và 1 C chưa nhận khỏi phần phải quản lý | Sai: dùng xác nhận nhận đủ VĐ-510 cho nhánh B. Đúng: POD thể hiện 2 A, 2 B đã nhận và phần 1 B, 1 C không nhận; xác nhận lại nếu kết quả thay đổi |
| 3 | “Còn vỏ kiện là còn hàng để hoàn.” | Mã bao gói không bảo đảm nội dung sau mở kiện; có thể xác nhận hoàn cho hàng không thực sự tồn tại | Sai: chuyển nguyên bảng kê 3 B, 1 C sang K03. Đúng: kiểm đếm 1 B, 1 C còn thật, lập quan hệ chuyển từ K02, có bên nhận đối chiếu; thiếu thực tế thì mở ngoại lệ |
| 4 | “Đơn hết việc giao là đơn đã giao đủ.” | Nhầm kết thúc xử lý với giao đủ; phần còn lại có thể đang hoàn hoặc điều tra thiếu/mất, khiến trách nhiệm bị đóng sớm | Sai: đổi DH-510 thành giao đủ khi khách từ chối phần còn lại. Đúng: giữ 2 A, 2 B đã giao; theo dõi 1 B, 1 C đến xác nhận hoàn rồi kết thúc với kết quả giao một phần, hoàn phần còn lại |
| 5 | “Chỉ cần cho nhập số tiền thu là xử lý được giao một phần.” | Không biết hàng nào được nhận, ai giữ phần còn lại và tiền dựa trên quy tắc nào; không xử lý được tranh chấp hoặc tổ chức giao tiếp | Sai: sửa phải thu từ 630.000 xuống 600.000 vì thực thu 600.000. Đúng: lưu riêng phần nhận, tính phải thu 630.000, ghi thiếu thu 30.000 và chuyển xử lý chênh lệch có dấu vết |
| 6 | Gửi lại kết quả vì mất mạng rồi cộng thêm số giao, hoặc lấy bản tin đến cuối ghi đè mọi trạng thái | Nhầm lần gửi dữ liệu với lần giao thực; tạo giao trùng/COD trùng hoặc làm hàng đã giao quay lại chờ giao | Sai: gửi lại sự kiện E01 làm thêm 2 B đã giao. Đúng: cùng E01 chỉ một hiệu lực; đối chiếu mã lần giao, phiên bản và quan hệ sự kiện, giữ nhật ký bản tin cũ nhưng không làm lùi POD đã xác nhận |

## Bài thực hành

Mỗi bài là **một tình huống độc lập**, không nối số lượng hoặc tiền của bài trước. Số liệu và quy tắc dưới đây là giả định cho học tập.

### Bài 1. Phân loại kết quả và tính phần phải thu

Đơn DH-611 có vận đơn VĐ-611 gồm P01 chứa 2 X, giá 150.000 đồng/chiếc; P02 chứa 1 Y, giá 500.000 đồng. Chưa trả trước, không giảm giá; phí giao 20.000 đồng chỉ thu ở lần đầu có hàng được nhận. Chính sách chỉ cho chọn nhận nguyên kiện. Người giao mang đủ P01/P02 trong LG-611; người nhận chỉ nhận P02, P01 được hẹn giao lại, người giao vẫn giữ nguyên P01.

**Yêu cầu:** (a) xác định hình thức giao một phần; (b) lập kết quả từng kiện, hàng nhận/hàng còn lại và COD lần này; (c) viết một câu xác nhận phạm vi POD và một yêu cầu bàn giao phần còn lại.

### Bài 2. Nhận món và bảo toàn phần đóng lại

Đơn DH-612 chỉ có P10, chứa 4 M giá 80.000 đồng/chiếc và 2 N giá 120.000 đồng/chiếc. Dịch vụ cho nhận từng món; chưa trả trước, không phí và giảm giá. Bảng kê và kiểm đếm đều xác nhận đủ hàng. Tại LG-612, người nhận nhận 3 M và 1 N, trả đủ tiền theo phần nhận. Phần không nhận được đóng vào P11, có xác nhận kho nhận lại đúng nội dung; chưa quyết định giao tiếp hay hoàn.

**Yêu cầu:** lập kết quả trước/sau đóng lại cho M, N; tính phải thu/thực thu; mô tả liên kết P10/P11, trạng thái của đơn và ai giữ phần còn lại. Nêu điều kiện trước khi chuyển phần này sang lần giao mới.

### Bài 3. Quét trùng, cập nhật cũ và xung đột ngoại tuyến

Đơn DH-613 có P20 chứa 2 Q; mỗi Q giá 90.000 đồng, không phí, giảm giá hoặc trả trước. Cho nhận theo món. Thiết bị người giao ghi E21 cho LG-613 ngoại tuyến: nhận 1 Q, POD tương ứng, thực thu 90.000 đồng; 1 Q được người giao giữ và đã kiểm đếm. Máy chủ sau đó chấp nhận E21. Thiết bị gửi lại **đúng cùng nội dung** E21 hai lần, rồi một bản tin cũ báo P20 đang đi giao mới tới máy chủ.

Một bản ghi E22 từ thiết bị khác tiếp tục yêu cầu xác nhận chính đơn vị Q đã nhận trong E21; chưa có bằng chứng bàn giao hàng hoặc phê duyệt điều chỉnh. E22 còn ghi đã thu thêm 90.000 đồng. Các Q được phân biệt bằng mã đơn vị trong tình huống này.

**Yêu cầu:** nêu hiệu lực được giữ của E21 và bản tin cũ; quyết định chấp nhận hay mở xung đột E22; lập số lượng đã giao/còn lại và nghĩa vụ COD không bị trùng. Nêu cách xử lý báo cáo tiền E22 khi chưa xác minh thực thu, không tự xóa hoặc coi là lần giao hợp lệ.

### Bài 4. Phân biệt không nhận với thiếu hàng

Đơn DH-614 có P30 theo bảng kê gồm 3 R và 1 S; cho mở kiện và nhận món. Lúc mở tại LG-614, hai bên chỉ kiểm đếm thấy 2 R và 1 S. Người nhận nhận 2 R, không nhận 1 S. Giá R là 100.000 đồng/chiếc, S là 250.000 đồng; không phí, giảm giá hoặc trả trước; thực thu 200.000 đồng. Chưa xác định R còn thiếu ở đâu. S được đóng vào P31, người giao giữ chờ bàn giao.

**Yêu cầu:** lập cân bằng riêng từng dòng R/S; ghi nội dung hợp lệ của P31, số phải thu và thực thu; nêu trách nhiệm còn mở và ít nhất hai dữ liệu cần đối chiếu để điều tra. Không được quy kết sẵn bên làm mất hàng.

### Bài 5. Thiết kế nghiệm thu giao tiếp và đối soát

Đơn DH-615 gồm P40 chứa 1 U giá 400.000 đồng và P41 chứa 2 V giá 150.000 đồng/chiếc. Chỉ cho nhận nguyên kiện; phí 30.000 đồng thu một lần ở lần đầu có hàng nhận; không giảm giá, trả trước hoặc phí hoàn. LG-615-1 mang đủ hai kiện, chỉ giao P40 có POD, thực thu 400.000 đồng; kho ký nhận lại nguyên P41 để giao tiếp. Không có phê duyệt miễn phí. LG-615-2 giao đủ P41 có POD, thực thu 300.000 đồng. Người giao nộp tổng cộng 700.000 đồng và được ghi nhận đủ số nộp.

**Yêu cầu:** lập bảng phải thu/thực thu/đã nộp toàn đơn và chênh lệch; kết luận riêng về hàng và tiền; viết 4 tiêu chí Given–When–Then bao phủ lần giao đầu, giao tiếp không thu lại phí, gửi lại kết quả và đóng trục hàng nhưng chưa tất toán tiền.

## Câu hỏi tự kiểm tra

1. Vì sao vận đơn có hai kiện không đồng nghĩa mỗi kiện đại diện một nửa giá trị COD?
2. Quyền kiểm hàng khác quyền nhận một phần món như thế nào?
3. Vì sao một ảnh vỏ kiện hoặc một lần quét mã chưa đủ chứng minh người nhận đã nhận các món bên trong?
4. Khi đổi bao gói phần chưa nhận sang mã kiện mới, điều gì phải được giữ lại để tránh tăng tồn hoặc mất lịch sử?
5. Vì sao không chặn mọi lần quét lặp cùng mã kiện, dù vẫn phải ngăn áp dụng trùng một sự kiện giao?
6. Khi hàng đã giao đủ nhưng COD chưa được nộp hết, điều gì được kết thúc và điều gì vẫn phải mở?

## Đáp án gợi ý

<details>
<summary>Đáp án Bài thực hành 1–5</summary>

### Bài 1

(a) Đây là giao một số kiện, không phải chia nội dung kiện, vì P02 được nhận trọn vẹn và P01 còn nguyên. (b) P02 đã giao đủ 1 Y; P01 chưa giao 2 X, lý do hẹn lại; VĐ-611 giao một phần. Phải thu lần này = 500.000 + 20.000 = **520.000 đồng**; tiền hàng còn lại 300.000 đồng chưa phải khoản đã thu. (c) POD có thể ghi: “LG-611 nhận nguyên P02 chứa 1 Y; P01 chứa 2 X chưa nhận, hẹn lại.” P01 vẫn do người giao giữ cho đến xác nhận bên tiếp nhận; bảng kê bàn giao phải có mã P01, tình trạng niêm phong, người giao/nhận và xác nhận thực tế. Cách này không biến chữ ký cho P02 thành xác nhận nhận đủ cả vận đơn.

### Bài 2

M: 4 = đã nhận 3 + còn 1; N: 2 = đã nhận 1 + còn 1. Phải thu = 3 × 80.000 + 1 × 120.000 = **360.000 đồng**, thực thu cũng 360.000 đồng, lệch thu 0. P10 có kết quả giao một phần, không được chuyển toàn bộ thành giao đủ. P11 chỉ chứa 1 M, 1 N từ P10; chuyển bao gói không cộng thêm số hàng xuất. Sau xác nhận nhận kho, kho chịu trách nhiệm giữ phần này; đơn vẫn giao một phần, phần còn lại chờ quyết định, chưa được ghi đã hoàn. Chỉ lập lần giao mới khi phần tồn được xác minh, có quyết định giao tiếp và thuộc phạm vi còn được phép giao; POD trước vẫn giữ 3 M, 1 N đã nhận để không giao trùng.

### Bài 3

E21 chỉ một hiệu lực dù gửi lại hai lần: đã giao 1 Q, còn 1 Q do người giao giữ, phải thu hợp lệ **90.000 đồng**. Bản tin đang đi giao cũ vẫn được lưu nhưng không đảo kết quả POD hoặc đưa Q đã nhận trở lại phần chờ giao. E22 phải mở xung đột vì trỏ vào đúng đơn vị Q đã nhận; không cộng thêm hàng giao hay nghĩa vụ COD. Giữ báo cáo thu 90.000 đồng của E22 ở trạng thái cần xác minh, truy POD/chứng từ thanh toán/người ghi nhận. Nếu là thu thêm thật thì tổng thực thu 180.000 so với phải thu 90.000 tạo thừa thu 90.000 cần xử lý được phê duyệt; nếu là ghi trùng tiền thì điều chỉnh có dấu vết. Chưa đủ dữ liệu thì không công bố một con số thực thu cuối cùng, không xóa báo cáo tiền để làm khớp hàng.

### Bài 4

R: xuất theo bảng kê 3 = đã giao 2 + ngoại lệ thiếu 1; không có R đã xác minh còn để giao/hoàn. S: 1 = đã giao 0 + chờ bàn giao 1. P31 chỉ chứa **1 S**, không chứa R thiếu. Phải thu = 2 × 100.000 = **200.000 đồng**, thực thu 200.000, lệch thu 0; đây không phải xác nhận dòng R đã được xử lý hết. Người giao vẫn chịu trách nhiệm giữ S trước xác nhận bên nhận; ngoại lệ một R cần bên xử lý điều tra, chưa quy kết trách nhiệm mất hàng. Đối chiếu bảng kê đóng gói/phiên bản nội dung, nhật ký nhận–xuất và các lần bàn giao, tình trạng niêm phong/POD kiểm đếm tại điểm mở. Những dữ liệu này giúp khoanh thời điểm lệch thay vì ghi giả “khách không nhận một R”.

### Bài 5

| Phạm vi | Phải thu | Thực thu | Kết luận |
|---|---:|---:|---|
| LG-615-1 | 430.000 | 400.000 | Thiếu thu 30.000; không tự miễn phí |
| LG-615-2 | 300.000 | 300.000 | Không thu lại phí; không dùng khoản này che thiếu thu lần đầu |
| Toàn đơn | 730.000 | 700.000 | Thiếu thu 30.000 |
| Đối soát nộp tiền | Thực thu cần nộp 700.000 | Đã nộp 700.000 | Lệch nộp so với thực thu 0, nhưng chưa tất toán nghĩa vụ phải thu |

P40/P41 và toàn bộ 1 U, 2 V đã được giao đủ theo POD; không cần mở lại quyền giao để xử lý tiền. Bốn tiêu chí mẫu:

1. **Given** LG-615-1 mang đủ P40/P41 và chưa thu phí; **When** chỉ P40 được chấp nhận; **Then** ghi 1 U đã giao, P41 chưa giao và phải thu 430.000 đồng, thực thu 400.000 đồng, báo thiếu 30.000 đồng.
2. **Given** P41 đã được kho nhận lại và có lần giao LG-615-2 hợp lệ; **When** khách nhận trọn P41; **Then** ghi thêm 2 V đã giao, phải thu 300.000 đồng, không áp phí 30.000 đồng lần nữa và không tự xóa thiếu thu LG-615-1.
3. **Given** kết quả LG-615-2 đã có hiệu lực; **When** thiết bị gửi lại đúng cùng mã/nội dung sự kiện; **Then** tổng giao vẫn 1 U, 2 V, tổng phải thu 730.000 và thực thu 700.000 đồng, không sinh thu/giao mới.
4. **Given** đủ POD hàng và đã nộp 700.000 đồng khớp thực thu; **When** yêu cầu kết thúc đối soát; **Then** trục hàng được đánh dấu giao đủ, trục tiền còn thiếu thu 30.000 đồng; chỉ tất toán sau xử lý hợp lệ có chứng từ, không đồng nhất nộp đủ tiền đang giữ với thu đủ nghĩa vụ.

</details>

<details>
<summary>Đáp án Câu hỏi tự kiểm tra 1–6</summary>

1. **Giá trị phụ thuộc nội dung và chính sách, không phụ thuộc số vỏ kiện.** Hai kiện có thể chứa hàng khác giá; phí, tiền trả trước và giảm trừ cũng có quy tắc riêng nên chia đôi COD sẽ thu sai.
2. **Kiểm hàng cho phép xem/đối chiếu trước khi quyết định; nhận một phần cho phép tách kết quả bên trong kiện.** Có quyền thứ nhất không suy ra quyền thứ hai; cần kiểm chính sách áp dụng trước khi mở thao tác chọn món.
3. **Ảnh/quét chỉ phản ánh một phần tình trạng hoặc thao tác với mã.** Cần POD xác định phạm vi người nhận thực sự chấp nhận, kết hợp bảng kê nội dung và kiểm đếm nếu nhận theo món, mới suy ra được món đã giao.
4. **Giữ liên kết kiện nguồn–kiện mới, số lượng từng dòng chuyển đi, tình trạng và xác nhận bàn giao.** Hàng đã nhận phải ở lại lịch sử kiện nguồn; chuyển vỏ không tạo tồn mới hoặc làm mất nghĩa vụ theo dõi phần còn lại.
5. **Một kiện có nhiều lần quét hợp lệ ở các chặng, loại thao tác và lần giao khác nhau.** Cần chống áp dụng trùng cùng sự kiện bằng định danh/phạm vi/ngữ cảnh, không chặn mọi lần xuất hiện cùng mã khiến kho không thể nhận lại kiện.
6. **Có thể kết thúc kết quả giao hàng khi đủ bằng chứng và không còn phần hàng mở; đối soát tiền vẫn mở.** Không mở quyền giao thêm hàng chỉ vì chưa nộp đủ tiền, và không báo tất toán chung trước khi xử lý thiếu thu, thiếu nộp hoặc điều chỉnh hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt được mã đơn, vận đơn, kiện và lần giao; một sự kiện kết quả truy đúng các đối tượng liên quan.
- [ ] Chính sách phân biệt nhận nguyên kiện, quyền kiểm hàng và quyền nhận món; biết phiên bản áp dụng cho lần giao.
- [ ] Danh sách kiện dự kiến, thực mang đến và thực được nhận tách riêng; không gán khách từ chối cho kiện chưa đến.
- [ ] Bảng kê nội dung và phiên bản sau đóng lại khớp số lượng từng dòng; hàng thiếu không biến thành hàng còn chờ giao giả.
- [ ] POD khớp chính xác kiện/món và số lượng đã nhận, không dùng xác nhận nhận đủ cho kết quả nhận một phần.
- [ ] Mỗi đơn vị thuộc đúng một nhóm hàng hiện tại; số đã giao cộng các nhóm còn lại bằng phạm vi đã xuất, không tính hai lần.
- [ ] Phần không nhận có lý do, bên đang giữ, vị trí và hướng xử lý; chỉ chuyển trách nhiệm khi có xác nhận nhận phù hợp.
- [ ] Đổi mã bao gói truy được kiện nguồn và số lượng chuyển; không tăng hàng xuất hoặc xóa lịch sử món đã giao.
- [ ] Gửi lại cùng sự kiện không tăng hàng/tiền; cùng mã nhưng khác nội dung được báo xung đột; bản tin cũ không tự đảo kết quả POD.
- [ ] Khi mất mạng, giữ kết quả/POD/thực thu và trạng thái chờ đồng bộ; kiểm xung đột trước khi áp dụng, không bỏ báo cáo tiền bị lệch.
- [ ] Bảng kê COD tách phải thu, thực thu, đã nộp, lệch thu và lệch nộp; liên kết lần giao/POD và không thu lại phí trái chính sách.
- [ ] Chỉ đóng phần hoàn khi có xác nhận nhận lại; kết thúc xử lý giao một phần không được hiển thị sai thành giao đủ.

## Ghi nhớ

Giao một số kiện là lựa chọn giữa các đơn vị bao gói; giao một số món trong kiện là chia kết quả bên trong đơn vị bao gói. Phân tích đúng phải giữ được cùng lúc ba sự thật: **phần hàng nào đã được nhận, ai chịu trách nhiệm với phần chưa nhận và tiền nào đã phải thu/thực thu**. Trạng thái tổng hợp chỉ có ý nghĩa khi truy ngược được ba sự thật này.

## Tài liệu tham khảo

Các nguồn chuẩn dưới đây hỗ trợ thiết kế định danh, sự kiện và chứng từ nhận hàng; không tự quy định khách được chọn món hay mức COD. Các quyền nhận hàng, giá và phí vẫn phải chốt theo thỏa thuận dịch vụ áp dụng.

1. [GS1 — What is an SSCC and how is it allocated and structured?](https://support.gs1.org/support/solutions/articles/43000734330-what-is-an-sscc-and-how-is-it-allocated-and-structured-)
   - Tra cứu định danh đơn vị logistics để phân biệt mã kiện với mã hàng bên trong; không suy diễn quét mã đơn vị logistics thành xác nhận nhận mọi món.
2. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis)
   - Tra cứu mô hình sự kiện về đối tượng, thời gian, địa điểm và ngữ cảnh nghiệp vụ; dùng khi thiết kế nhật ký quét và truy vết liên kết bao gói qua các lần bàn giao.
3. [UNECE — UN/EDIFACT D.18A, Receiving advice (RECADV)](https://service.unece.org/trade/untdid/d18a/trmd/recadv_c.htm)
   - Tra cứu thông báo nhận hàng và báo cáo chênh lệch so với thông báo gửi DESADV; tham chiếu nội dung về bao gói, dòng hàng và số lượng để thiết kế đối chiếu phần nhận/phần còn lại.
