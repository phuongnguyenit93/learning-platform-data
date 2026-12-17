# Giao hàng đổi mới gắn với việc thu lại hàng cũ theo thỏa thuận

> **Trọng tâm bài học:** Chuyển thỏa thuận giao mới, thu cũ thành điều kiện vận hành kiểm chứng được cho từng dòng cặp đổi, từng kiện và từng lần thực hiện. **Nguyên tắc cốt lõi:** Ghi nhận riêng hai chiều bàn giao và khoản tiền thực tế; chỉ tổng hợp hoàn tất khi các nghĩa vụ bắt buộc có đủ bằng chứng, không dùng một trạng thái thành công để che phần còn thiếu.

## Mục tiêu học tập

- Phân biệt yêu cầu đổi, đơn hàng, kiện hàng, vận đơn và lần giao/thu trong cùng một nghiệp vụ đổi hàng.
- Thiết kế điều kiện giao mới gắn với phạm vi nhận hàng cũ, phiên bản thỏa thuận và khoản tiền được phép thu.
- Xác định người giữ từng kiện qua nhật ký quét mã và bằng chứng tại khách, trạm và kho tiếp nhận.
- Kiểm chứng cách xử lý giao một phần, quét trùng, sự kiện đến sai thứ tự và mất kết nối mà không làm sai lịch sử bàn giao.
- Tính riêng chênh lệch thiếu thu và chênh lệch nộp tiền, rồi viết tiêu chí nghiệm thu cho phần nghĩa vụ còn mở.

Một chuyến đổi hàng có thể được khách hàng nhìn nhận là một lần trao đổi, nhưng trong vận hành logistics đó là ít nhất hai luồng vật chất: đưa hàng mới đến khách và đưa hàng cũ vào luồng hoàn. Hai luồng liên quan chặt chẽ nhưng không phải cùng một kiện, cùng một vận đơn hoặc cùng một trạng thái.

Điểm khó không nằm ở thao tác chọn “đổi thành công”. Điểm khó là xác định đúng điều kiện được giao hàng mới, chứng minh đã nhận đúng hàng cũ, quản lý trách nhiệm trong khoảng giữa hai lần bàn giao và đối soát tiền theo đúng thỏa thuận. Bài học này xét hàng tiêu dùng thông thường, không nguy hại, không sinh học, trong quy trình đổi hàng đã được các bên cho phép. Các mã, mức tiền và thời gian dưới đây là dữ liệu minh họa, không phải chính sách mặc định của một đơn vị vận chuyển.

## 1. Đọc thỏa thuận đổi hàng như một điều kiện vận hành

“Giao mới, thu cũ” chưa đủ để điều phối một chuyến đi. Người phân tích nghiệp vụ cần làm rõ nội dung đã được chủ hàng phê duyệt và chuyển thành chỉ dẫn mà kho, điều phối, nhân viên giao nhận và đối soát cùng hiểu được.

| Nội dung của thỏa thuận | Câu hỏi cần chốt trước khi xuất kho |
|---|---|
| Phạm vi hàng đổi | Giao mã hàng nào, bao nhiêu đơn vị; thu mã hàng nào, phụ kiện nào; có yêu cầu số sê-ri không? |
| Điều kiện giao mới | Phải nhận được hàng cũ trước, được giao mới sau khi kiểm tra sơ bộ, hay được giao trước theo ngoại lệ đã duyệt? |
| Mức kiểm tra tại cửa | Chỉ đối chiếu mã và số lượng, hay còn đối chiếu số sê-ri, phụ kiện và tình trạng nhìn thấy được? |
| Mức kiểm tra tại kho | Những kết luận nào chỉ kho hoặc bộ phận chuyên trách được xác nhận? |
| Thu tiền | Có thu chênh lệch, phí hoặc khoản COD nào không; số tiền và phương thức được duyệt là gì? |
| Giao hoặc thu một phần | Được phép theo từng cặp hàng nào; có cần phê duyệt riêng; tiền thay đổi ra sao? |
| Khi không thu được hàng cũ | Giữ hàng mới, hẹn lại, hủy lần đổi hay giao theo một ngoại lệ cụ thể? |
| Chuyến đi không hoàn tất | Hàng mới và hàng cũ sẽ ở đâu, ai giữ, có được trả lại hàng cũ ngay không? |
| Bằng chứng | Cần những lần quét, xác nhận bàn giao, ảnh tình trạng, mã niêm phong và bảng kê tiền nào? |

Thỏa thuận phải có mã phiên bản áp dụng. Nếu chủ hàng sửa điều kiện trong lúc nhân viên đang đi giao, hệ thống không được âm thầm thay yêu cầu đang có hiệu lực trên thiết bị. Cần ghi nhận bản sửa, người duyệt, thời điểm có hiệu lực và việc nhân viên đã nhận được chỉ dẫn mới. Khi chưa xác định được phiên bản phải thực hiện, tạm dừng bước chịu ảnh hưởng và xin hướng dẫn, không tự chọn điều kiện dễ hoàn thành hơn.

### Ba cách tổ chức dễ bị nhầm lẫn

- **Đổi có điều kiện tại cùng điểm dừng:** chỉ giao hàng mới sau khi hàng cũ đạt yêu cầu nhận sơ bộ và đã được bàn giao cho nhân viên. Đây là biến thể chính của bài học.
- **Giao trước, thu sau:** được phép giao hàng mới mà chưa thu hàng cũ. Đây là điều kiện riêng, cần hạn thu, người chịu trách nhiệm và cách xử lý nếu quá hạn. Không được suy ra từ việc khách đã đồng ý đổi hàng.
- **Thu trước, giao sau:** hàng cũ được đưa về kho trước, hàng mới chỉ xuất hoặc giao sau một mốc được chỉ định. Không được thông báo là “đổi ngay tại cửa”.

Cùng có một mã yêu cầu đổi nhưng ba cách trên dẫn đến quy tắc chuyển trạng thái, bố trí chuyến đi và tiêu chí hoàn tất khác nhau.

## 2. Phân biệt các đối tượng cần theo dõi

Một mô hình dữ liệu tối thiểu nên giữ riêng các đối tượng sau:

| Đối tượng | Vai trò trong chuyến đổi |
|---|---|
| Yêu cầu đổi | Hồ sơ liên kết thỏa thuận, các dòng hàng đổi, điều kiện, tiền và ngoại lệ |
| Đơn hàng gốc | Giao dịch ban đầu để tham chiếu quyền đổi và hàng đã bán; không phải bằng chứng hàng cũ đã được thu |
| Đơn giao thay thế | Chỉ dẫn thực hiện hàng mới; có thể là đơn con hoặc chứng từ tương đương tùy hệ thống |
| Dòng cặp đổi | Liên kết một phạm vi hàng mới với một phạm vi hàng cũ được phép trao đổi |
| Kiện hàng mới | Đơn vị vật lý đi từ kho đến khách, có mã kiện riêng |
| Kiện hàng cũ | Đơn vị vật lý được nhận lại, có mã kiện hoàn riêng; có thể được đóng gói tại điểm thu |
| Vận đơn giao mới | Theo dõi luồng vận chuyển hàng mới |
| Vận đơn thu cũ | Theo dõi luồng vận chuyển hàng cũ về điểm nhận được chỉ định |
| Lần giao/thu | Một lần thực hiện tại địa điểm và thời gian cụ thể; một yêu cầu có thể cần nhiều lần |
| Bàn giao | Sự kiện thay đổi người giữ một kiện; ghi rõ bên giao, bên nhận và bằng chứng |

Một số hệ thống dùng một mã vận đơn hiển thị cho cả dịch vụ đổi. Khi đó vẫn phải phân biệt hai chặng nghiệp vụ và hai mã kiện bên trong. Một lần quét mã tổng không thể chứng minh hai kiện đã đi theo hai hướng.

Ví dụ ánh xạ cho một yêu cầu:

```text
Yêu cầu đổi: EX-051
Thỏa thuận: AGR-051, phiên bản 2
Đơn hàng gốc: ORD-310
Đơn giao thay thế: REP-051
Dòng cặp đổi: EX-051-L1, 1 hàng mới ↔ 1 hàng cũ

Luồng giao mới: vận đơn WN-051, kiện PN-051
Luồng thu cũ:   vận đơn WO-051, kiện PO-051
Lần thực hiện tại khách: ATT-051-01

WN-051 + WO-051 cùng liên kết EX-051
PN-051 không bao giờ được dùng thay mã PO-051
```

Không đổi trạng thái đơn hàng gốc thành “chưa giao” chỉ vì phát sinh đổi hàng. Lịch sử giao ban đầu vẫn phải được giữ; hoạt động đổi là nghiệp vụ phát sinh có liên kết.

## 3. Chuẩn bị ở kho và khi điều phối

Kho không chỉ lấy đúng hàng mới. Kho còn phải bảo đảm nhân viên mang đủ thông tin và phương tiện ghi nhận để thu hàng cũ đúng cách.

1. **Xác nhận yêu cầu đủ điều kiện thực hiện:** thỏa thuận đã duyệt, địa điểm thu/giao, người liên hệ, phạm vi kiểm tra và số tiền cần thu không còn ở trạng thái dự thảo.
2. **Giữ và soạn hàng mới:** đối chiếu mã hàng, biến thể, số lượng; ghi số sê-ri nếu thỏa thuận yêu cầu. Hàng mới thiếu hoặc sai thì chưa bàn giao đi tuyến.
3. **Tạo định danh cho luồng thu cũ:** mã vận đơn thu và mã kiện hoàn cần sẵn sàng trước khi nhận hàng. Nếu cấp mã tại cửa, phải có cơ chế cấp không trùng và đồng bộ về đúng yêu cầu.
4. **Chuẩn bị bao gói, tem và chỉ dẫn thu:** xác định ai đóng gói, ai cung cấp vật tư, cách ghi nhận phụ kiện và tình trạng bao bì. Không mặc định khách phải giữ nguyên hộp nếu thỏa thuận không có điều kiện đó.
5. **Gắn hai luồng vào nhiệm vụ thực hiện:** điều phối thấy cả giao mới và thu cũ, không chỉ một điểm giao thông thường.
6. **Bàn giao đi tuyến:** nhân viên nhận thực tế kiện mới PN-051; bảng kê ghi hàng cũ là nhiệm vụ cần thu, không phải kiện đã nhận tại kho.
7. **Thông báo yêu cầu chuẩn bị đã được duyệt:** chỉ dẫn cho khách cần nhất quán với thỏa thuận. Không để nhân viên tự thêm điều kiện để giảm rủi ro cho cá nhân.

Bảng kê xuất tuyến có thể ghi “cần thu 1 kiện cũ”, nhưng tồn giữ của nhân viên đối với kiện cũ vẫn bằng 0 cho đến khi có bàn giao thật. Đây là ranh giới quan trọng để tránh báo mất một kiện chưa từng nhận.

## 4. Trình tự tại điểm đổi có điều kiện

Sau đây là trình tự minh họa cho chính sách: **chỉ giao mới sau khi đã nhận đúng hàng cũ ở mức kiểm tra sơ bộ; kết luận chất lượng cuối cùng do kho tiếp nhận thực hiện**.

### Bước 1: Đúng khách, đúng nhiệm vụ, đúng phiên bản

Nhân viên mở đúng EX-051 và ATT-051-01, đối chiếu địa điểm, người được phép nhận/giao và điều kiện đang có hiệu lực. Quét PN-051 để tránh giao nhầm kiện mới của điểm dừng khác.

Việc khách đang có mặt không tự chứng minh họ là người được phép bàn giao hoặc nhận hàng. Cách xác nhận phải theo thỏa thuận và hướng dẫn của đơn vị, không thu thập thêm giấy tờ không cần thiết.

### Bước 2: Đối chiếu hàng cũ trước khi nhận

Đối chiếu đúng phạm vi được giao: mã hàng, số lượng, số sê-ri hoặc phụ kiện khi có yêu cầu, và tình trạng nhìn thấy được. Ghi rõ chỗ không khớp thay vì gán một mã chung “khách không hợp tác”.

Nhân viên giao nhận không tự kết luận hàng đã qua kiểm định kỹ thuật nếu nhiệm vụ chỉ là kiểm tra sơ bộ. “Đã thu hàng cũ” không có nghĩa là “đã duyệt hoàn tiền” hoặc “đã chấp nhận bảo hành”.

Nếu không khớp điều kiện bắt buộc, giữ hàng mới và thực hiện nhánh ngoại lệ được duyệt. Không lấy một món khác “gần giống” để đủ số lượng.

### Bước 3: Nhận hàng cũ và xác lập người giữ

Gán hoặc quét PO-051, ghi số lượng nhận, tình trạng, phụ kiện và mã niêm phong nếu có. Hoàn thành xác nhận bàn giao hàng cũ theo phương thức được chấp thuận. Từ mốc này, người giữ thực tế và trách nhiệm vận chuyển đối với hàng cũ phải được theo dõi.

Nếu đổi theo nhiều dòng cặp, chỉ ghi nhận dòng nào đã nhận đủ. Không dùng tổng số kiện để thay thế đối chiếu nội dung từng cặp.

### Bước 4: Thu khoản tiền được phép thu

Thu đúng số tiền hiển thị từ phiên bản thỏa thuận hợp lệ. Trong biến thể minh họa, phải xác nhận thu đủ khoản bắt buộc trước khi giao mới. Nếu thỏa thuận quy định cách khác, quy tắc phải phản ánh đúng cách đó.

Trạng thái khách thông báo đã chuyển tiền và trạng thái bên có thẩm quyền xác nhận đã nhận tiền cần được phân biệt. Ảnh màn hình do khách đưa ra không tự làm cho khoản tiền thành đã đối soát.

### Bước 5: Giao mới và ghi bằng chứng riêng

Xác nhận PN-051 đã được giao đúng người, đúng số lượng. Bằng chứng giao hàng mới phải liên kết ATT-051-01 và dòng cặp tương ứng. Có thể dùng chung một phiếu trao đổi nếu phiếu đó thể hiện rõ hai chiều, nhưng không dùng một ô “hoàn tất” mơ hồ để thay cả hai xác nhận.

### Bước 6: Đóng lần thực hiện, không đóng nhầm toàn bộ yêu cầu

Sau khi giao mới và thu cũ, ứng dụng có thể hiển thị “Đã đổi tại điểm nhận, hàng cũ đang chuyển về”. EX-051 chưa nhất thiết hoàn tất vì hàng cũ còn phải bàn giao qua tuyến, được kho tiếp nhận và tiền còn phải đối soát.

## 5. Mô hình trạng thái hai luồng và điều kiện chuyển

Sơ đồ dưới đây thể hiện luồng chuẩn có điều kiện. Nhánh không đạt giữ nguyên sự thật về hàng đã nhận; nhánh sau bàn giao theo dõi cả hàng cũ và tiền trước khi đóng yêu cầu.

```mermaid
flowchart TD
    A["Thỏa thuận có hiệu lực, soạn đúng kiện mới"] --> B["Bàn giao kiện mới cho nhân viên đi tuyến"]
    B --> C["Đối chiếu hàng cũ tại khách"]
    C --> D{"Hàng cũ đạt phạm vi kiểm tra tại cửa?"}
    D -->|Không| X["Giữ hàng mới, ghi sai lệch và xử lý theo thẩm quyền"]
    D -->|Có| E["Nhận kiện cũ, ghi người giữ và bằng chứng"]
    E --> F{"Đủ điều kiện tiền bắt buộc?"}
    F -->|Không| Y["Chưa giao mới, xử lý quyền giữ hoặc bàn giao trả cũ có bằng chứng"]
    F -->|Có| G["Giao kiện mới, ghi bằng chứng riêng"]
    G --> H["Bàn giao kiện cũ qua trạm đến điểm nhận chỉ định"]
    G --> I["Đối soát số đã thu với nghĩa vụ và bảng kê nộp"]
    H --> J{"Đủ nghĩa vụ hoàn tất đã thỏa thuận?"}
    I --> J
    J -->|Chưa| K["Giữ hồ sơ mở, giao người xử lý phần còn thiếu"]
    J -->|Đủ| L["Đóng yêu cầu, bảo toàn lịch sử hai luồng"]
```

Nếu được duyệt giao trước, thu sau thì cần mô hình nhánh riêng theo ngoại lệ. Không tự nối từ bước kiểm tra không đạt sang giao mới trong luồng chuẩn này.

Không nên dùng một chuỗi trạng thái duy nhất cho mọi sự kiện. Một mô hình tham khảo gồm:

```text
Luồng hàng mới:
Đã chuẩn bị → Đã bàn giao đi tuyến → Đang thực hiện
           → Đã giao mới
           hoặc Chưa giao → Chờ thực hiện lại / Đang hoàn về → Kho đã nhận lại

Luồng hàng cũ:
Chờ thu → Đã nhận tại khách → Đang chuyển hoàn
       → Điểm nhận đã tiếp nhận → Đã xử lý theo quyết định được duyệt

Theo từng lần thực hiện:
Đã phân công → Đang thực hiện → Hoàn thành tại điểm / Không hoàn thành / Cần xử lý

Theo tài chính:
Không phát sinh thu / Chờ thu → Đã ghi nhận thu → Đã đối soát
                                          hoặc Có chênh lệch cần xử lý
```

Đây là tên trạng thái minh họa. Khi áp dụng vào hệ thống hiện có, cần ánh xạ về trạng thái thực tế mà vẫn giữ được ý nghĩa và ranh giới bằng chứng.

| Sự kiện | Điều kiện cho phép | Dữ liệu làm bằng chứng | Điều không được suy ra |
|---|---|---|---|
| Nhận hàng cũ tại khách | Đúng nhiệm vụ, hàng đạt mức kiểm tra tại cửa, có bàn giao thật | Mã kiện cũ, dòng hàng, người giữ, xác nhận bàn giao | Kho đã kiểm định hoặc đã nhập tồn bán được |
| Giao mới có điều kiện | Đã nhận hàng cũ đúng phạm vi; điều kiện tiền đã đạt; không có lệnh giữ có hiệu lực | Mã kiện mới, bằng chứng giao, tham chiếu sự kiện thu cũ hoặc ngoại lệ | Kho đã nhận hàng cũ |
| Nhận hàng cũ tại trạm | Trạm thực nhận, đối chiếu bảng kê và kiện | Quét tiếp nhận, bên bàn giao, niêm phong/tình trạng | Khách đã được hoàn tiền |
| Kho tiếp nhận hàng cũ | Đúng điểm nhận, thực nhận và đối chiếu số lượng | Phiếu nhận, sai lệch nếu có | Hàng cũ được đưa ngay vào tồn khả dụng |
| Đối soát khoản thu | Khớp nghĩa vụ đã duyệt, biên nhận thu và bảng kê nộp tiền | Khoản thu theo yêu cầu, số đã nộp, mã đối soát | Chênh lệch tiền được xóa vì đổi hàng xong |

Với chính sách có điều kiện, quy tắc theo một dòng cặp có thể diễn đạt như sau:

```text
Cho phép giao mới cho dòng L khi:
- nhiệm vụ và phiên bản thỏa thuận của L còn hiệu lực;
- số lượng cũ đã nhận hợp lệ đáp ứng phạm vi đổi của L;
- các điều kiện tiền bắt buộc cho L đã được xác nhận;
- kiện mới đúng L và đang thuộc quyền giữ của người thực hiện;
- không có chặn giao đang có hiệu lực.

Nếu thiếu điều kiện thu cũ:
chỉ được tiếp tục khi có ngoại lệ được duyệt, đúng phạm vi L,
có người duyệt, lý do và thời điểm hiệu lực để truy vết.
```

Trạng thái tổng hợp của yêu cầu được tính từ các luồng, không được ghi đè ngược chúng. Định nghĩa “hoàn tất” cũng phải được chốt: chẳng hạn giao mới xong, hàng cũ đã được điểm nhận chỉ định tiếp nhận, mọi sai lệch bắt buộc đã giải quyết và khoản thu đã đối soát. Nếu công việc đánh giá chất lượng nằm ngoài dịch vụ vận chuyển, hệ thống có thể đóng phần vận chuyển khi bàn giao xong, đồng thời giữ hồ sơ xử lý hàng cũ riêng chưa đóng.

## 6. Ngoại lệ không được che bằng một trạng thái thành công

| Tình huống tại điểm đổi | Cách xử lý theo chính sách minh họa có điều kiện | Ghi nhận cần có |
|---|---|---|
| Khách không có hàng cũ để giao | Không giao mới; hẹn lại hoặc kết thúc lần thực hiện theo hướng dẫn | Chưa thu, chưa giao, lý do, vị trí kiện mới sau lần thực hiện |
| Hàng cũ sai mã/sê-ri bắt buộc | Dừng đổi cho dòng liên quan; không tự thay điều kiện | Giá trị mong đợi, giá trị quan sát được, ảnh nếu được phép, người quyết định |
| Thiếu phụ kiện | Phân loại phụ kiện bắt buộc hay không theo thỏa thuận; chỉ xin ngoại lệ khi cần | Phụ kiện thiếu và phạm vi ngoại lệ; không ghi đủ hàng nếu thực tế thiếu |
| Kiện mới sai hoặc hư hỏng trước bàn giao | Không giao như hàng đạt yêu cầu; tổ chức hàng thay thế theo quyết định | Tình trạng kiện mới, người giữ, nhiệm vụ tiếp theo cho hai luồng |
| Khách từ chối trả khoản bắt buộc | Không giao mới; nếu đã nhận hàng cũ thì xử lý quyền giữ theo phương án đã duyệt | Khoản chưa thu, tình trạng hàng cũ và hàng mới, xác nhận tiếp theo |
| Khách từ chối nhận sau khi hàng cũ đã bàn giao | Không tự bấm đã giao; giữ hoặc hoàn trả hàng cũ theo quyền hạn và sự đồng ý hợp lệ | Hai mốc bàn giao thực tế nếu có trả lại; không xóa lần đã nhận |
| Giao mới đã xảy ra nhưng không thu cũ đúng điều kiện | Ghi nhận vi phạm/ngoại lệ cần xử lý, không làm giả sự kiện thu cũ | Người đang giữ hàng mới, nghĩa vụ còn thiếu, người xử lý, hạn xử lý được giao |
| Khách yêu cầu đổi sang địa điểm khác | Kiểm tra phạm vi phục vụ và phê duyệt thay đổi trước khi điều chuyển | Địa điểm mới, người cho phép, liên kết nhiệm vụ/lần thực hiện mới |

### Vì sao không thể coi hai chiều là một giao dịch “hoặc đủ cả hai hoặc không có gì”?

Về vật chất, nhân viên có thể đã nhận hàng cũ rồi phát hiện kiện mới không giao được. Không thể hoàn tác thời gian bằng cách xóa hai bản ghi. Nếu hàng cũ được trả lại ngay, đó là **một lần bàn giao ngược thực sự**, cần người nhận và bằng chứng. Nếu tiếp tục giữ để chờ xử lý, phải chỉ rõ ai giữ, khách đã được thông tin gì và cơ sở cho phép giữ.

Thiết kế tốt ngăn lỗi trước khi bàn giao, nhưng vẫn ghi đúng sự thật khi lỗi xảy ra. Các bước xử lý bù khắc phục hậu quả, không viết lại quá khứ thành “chưa từng nhận hàng”.

### Đổi một phần phải gắn được cặp

Giả sử yêu cầu có hai dòng độc lập, mỗi dòng đổi một hàng mới lấy một hàng cũ. Thỏa thuận cho phép thực hiện từng dòng. Khách chỉ giao được hàng cũ của dòng 1 thì có thể giao hàng mới của dòng 1, giữ hàng mới của dòng 2. Dòng 2 vẫn chờ thực hiện; yêu cầu tổng chưa hoàn tất.

Ngược lại, nếu một bộ hàng mới chỉ được đổi khi nhận đủ cả bộ cũ, không được tự chia bộ vì tổng số món đã thu “gần đủ”. Khoản tiền áp dụng khi đổi một phần phải được duyệt theo từng dòng hoặc quy tắc phân bổ đã xác định. Không chia đều phí theo số kiện khi chưa có quy tắc đó.

## 7. Nhật ký quét mã, bằng chứng và thứ tự sự kiện

Nhật ký phải giúp trả lời được ba câu hỏi: **kiện nào, đang do ai giữ, căn cứ vào lần bàn giao nào?** Chỉ một mốc thời gian và một nhãn “đổi thành công” không đủ.

Các trường nên có cho sự kiện nghiệp vụ:

- Mã sự kiện duy nhất; mã yêu cầu đổi, dòng cặp và lần thực hiện.
- Loại sự kiện; mã vận đơn, mã kiện và chiều giao mới/thu cũ.
- Số lượng thực tế, mã hàng/sê-ri khi cần, kết quả kiểm tra trong phạm vi được giao.
- Người thực hiện, bên giao, bên nhận và điểm vận hành.
- Thời điểm thao tác trên thiết bị, thời điểm máy chủ nhận, thứ tự cục bộ và trạng thái đồng bộ.
- Mã phiên bản thỏa thuận và mã ngoại lệ được duyệt nếu có.
- Tham chiếu bằng chứng, khoản thu liên quan và sự kiện tiền đề.

Không cần đính kèm mọi dữ liệu cá nhân vào mọi lần quét. Chỉ thu và cho phép truy cập những bằng chứng cần cho bàn giao, giải quyết tranh chấp và đối soát theo phạm vi được phép.

### Quét trùng

Hai bản truyền của cùng một sự kiện thu PO-051 không được tạo hai kiện cũ hoặc tăng số lượng thu lên hai. Hệ thống nhận diện việc gửi lại bằng mã sự kiện/khóa chống xử lý lặp, trả về kết quả đã ghi nhận.

Nếu cùng kiện được quét lại bằng một mã sự kiện khác, cần kiểm tra trạng thái và bối cảnh: có thể là quét lặp tại cùng bước hoặc là một bàn giao mới thật sự. Không xóa mọi lần xuất hiện lặp của mã kiện, vì một kiện hợp lệ sẽ được quét qua nhiều điểm vận hành.

### Cập nhật đến sai thứ tự

Ví dụ thực tế nhận cũ trước, giao mới sau, nhưng máy chủ nhận sự kiện giao mới trước do đường truyền. Không được kết luận nhân viên đã giao sai chỉ dựa trên thứ tự nhận dữ liệu, cũng không được chấp nhận ngay nếu thiếu bằng chứng thu cũ.

Sự kiện giao mới có thể được lưu ở trạng thái chờ xác minh tiền đề. Khi sự kiện thu cũ và bằng chứng liên quan đến đủ, hệ thống đối chiếu quan hệ giữa hai sự kiện, lần thực hiện, phiên bản thỏa thuận và người giữ. Nếu không khớp hoặc quá hạn xử lý theo quy định nội bộ, chuyển việc cần xác minh cho người có trách nhiệm. Đồng hồ thiết bị là một nguồn tham khảo, không phải chứng cứ duy nhất về thứ tự.

### Mất kết nối

Chính sách phải nói rõ bước nào được làm ngoại tuyến. Nếu cho phép, thiết bị cần lưu nhiệm vụ và phiên bản thỏa thuận đã được xác nhận, kiểm tra mã kiện, ghi bền vững hai chiều bàn giao và khoản thu, rồi hiển thị rõ “đã ghi trên thiết bị, chưa đồng bộ”. Nếu không có dữ liệu hợp lệ hoặc không xác nhận được điều kiện bắt buộc, dừng bước liên quan thay vì đoán.

Khi kết nối lại, gửi theo mã sự kiện ổn định để không nhân đôi. Nếu yêu cầu đã bị hủy hoặc điều kiện đã thay đổi trong lúc thiết bị mất mạng, đưa vào xử lý xung đột; không âm thầm hủy sự kiện bàn giao đã thực sự xảy ra. Phải có người xử lý trạng thái hàng và tiền theo bằng chứng.

## 8. Theo dõi hàng cũ qua từng lần bàn giao về kho

Thu hàng tại cửa chỉ là điểm bắt đầu của luồng hoàn. Cần tiếp tục đối chiếu:

```text
Khách → Nhân viên thu → Trạm tập kết → Chặng trung chuyển → Kho/điểm nhận
```

Mỗi mũi tên là một bàn giao có thể xác định người giao, người nhận, kiện thực nhận và sai lệch. Nếu tuyến thực tế bỏ qua một điểm thì không sinh một sự kiện giả để đủ sơ đồ.

Khi gộp nhiều kiện hoàn vào bao hoặc lồng chứa, giữ quan hệ kiện con với vật chứa. Quét mã bao chỉ xác nhận các kiện con theo cơ chế đối chiếu đã được chấp thuận, không mặc nhiên chứng minh một kiện không có trong danh sách đã được nhận. Chuyển vật chứa hoặc thay niêm phong phải có lịch sử tương ứng.

Tại điểm nhận, ít nhất cần tách:

- **Đã nhận kiện:** có kiện thực tế, đối chiếu với bảng kê, ghi tình trạng bao gói.
- **Đã kiểm đếm nội dung:** xác nhận số lượng và danh tính hàng trong phạm vi kiểm đếm.
- **Chờ đánh giá/xử lý:** hàng được lưu ở khu vực dành cho hàng hoàn; chưa phải tồn sẵn sàng bán.
- **Đã có quyết định xử lý:** chuyển tiếp theo quyết định đã duyệt và quyền hạn của bộ phận phụ trách.

Ví dụ bảng kê nói PO-051 có mặt nhưng kho không tìm thấy kiện thì ghi thiếu tại bàn giao, không ghi kho đã nhận để đóng chuyến. Nếu kiện có mặt nhưng sai số sê-ri, ghi sai lệch nội dung và mở xử lý với bằng chứng tại cửa, tại trạm và tại kho. Không tự quy trách nhiệm chỉ vì một bên là người cập nhật cuối cùng trên hệ thống.

## 9. COD và tiền chênh lệch: ba phép đối chiếu khác nhau

Cần phân biệt:

1. **Nghĩa vụ phải thu:** số tiền theo phiên bản thỏa thuận đã được duyệt, gồm đúng các thành phần được phép.
2. **Số đã thu thực tế:** khoản nhân viên đã nhận từ khách, có phương thức và chứng từ.
3. **Số đã nộp/đã xác nhận về đơn vị:** khoản khớp với bảng kê và giao dịch thanh toán tương ứng.

Không lấy giá trị hàng cũ tự động trừ giá hàng mới để ra COD. Hàng cũ có thể thuộc một quy trình đánh giá hoặc hoàn tiền riêng. Chỉ bù trừ khi thỏa thuận cho phép và có cách đối soát rõ ràng; không thu thêm theo đề nghị miệng ngoài phạm vi được duyệt.

Ví dụ EX-051 quy định thu chênh lệch hàng 100.000 đồng và phí dịch vụ 20.000 đồng, tổng COD phải thu là **120.000 đồng**. Không có khoản hoàn tiền tự động khi thu cũ. Nếu nhân viên ghi nhận đã thu tiền mặt 120.000 đồng nhưng bảng kê nộp chỉ có 100.000 đồng:

```text
Phải thu theo thỏa thuận:      120.000 đồng
Đã ghi nhận thu từ khách:      120.000 đồng
Đã nộp được xác nhận:          100.000 đồng
Chênh lệch thu so với phải thu:      0 đồng
Chênh lệch nộp so với đã thu:   -20.000 đồng
```

Đây là chênh lệch nộp tiền, không phải căn cứ để báo khách còn thiếu 20.000 đồng. Giao mới và thu cũ có thể đã hoàn thành về vật chất, trong khi tài chính vẫn “cần xử lý”. Khoản chênh lệch phải có người phụ trách, chứng từ điều chỉnh nếu có và kết quả giải quyết; không sửa số đã thu thành 100.000 đồng chỉ để bảng kê tự khớp.

Tương tự, nếu nghĩa vụ là 120.000 đồng nhưng thực tế chỉ thu 100.000 đồng, hệ thống cần thể hiện thiếu thu 20.000 đồng. Không chuyển sang “đã thu đủ” chỉ vì nhân viên đã nộp đủ toàn bộ 100.000 đồng đang giữ.

## 10. Sản phẩm mẫu: một lần đổi đã xong tại cửa nhưng chưa xong hồ sơ

### Dữ kiện

EX-051 đổi một thiết bị gia dụng thông thường mới lấy một thiết bị cũ đúng mã hàng và số sê-ri đã được đăng ký. Kiểm tra tại cửa chỉ gồm danh tính hàng, số lượng một chiếc và phụ kiện bắt buộc; không kiểm định chức năng. Hàng mới PN-051 đi theo WN-051; hàng cũ đóng thành PO-051 đi theo WO-051. Phiên bản 2 của AGR-051 yêu cầu nhận hàng cũ và thu đủ 120.000 đồng trước khi giao mới; không cho phép đổi một phần. Điểm nhận hàng cũ là kho K-1.

Nhật ký dưới đây dùng giờ minh họa trong cùng một ngày:

| Giờ thực hiện | Giờ máy chủ nhận | Sự kiện |
|---|---|---|
| 09:00 | 09:00 | Nhân viên nhận PN-051 từ kho đi tuyến |
| 10:00 | 10:18 | Nhận PO-051 từ khách, đối chiếu đúng phạm vi, bằng chứng nằm trên thiết bị |
| 10:02 | 10:19 | Thu tiền mặt 120.000 đồng, có biên nhận |
| 10:05 | 10:17 | Giao PN-051 cho khách, tham chiếu lần nhận PO-051 và biên nhận tiền |
| 10:05 | 10:20 | Thiết bị gửi lại đúng sự kiện giao mới do chưa nhận phản hồi |
| 14:00 | 14:00 | Trạm thực nhận PO-051, niêm phong khớp |
| 17:00 | 17:00 | K-1 thực nhận và kiểm đếm PO-051, đưa vào khu chờ đánh giá |
| 18:00 | 18:00 | Đối soát xác nhận nhân viên mới nộp 100.000 đồng cho khoản thu này |

### Cách đọc kết quả

- Lúc 10:17, máy chủ mới có sự kiện giao mới nhưng chưa đủ các tiền đề đã khai báo. Cần giữ dấu vết sự kiện và trạng thái chờ đối chiếu, không tự tạo thu cũ/thu tiền thay thế.
- Đến 10:19, có thể xác minh chuỗi nhận cũ → thu tiền → giao mới bằng các sự kiện, liên kết và bằng chứng tương ứng. Không chỉ sắp xếp theo giờ máy chủ nhận.
- Bản gửi lại lúc 10:20 không làm tăng số hàng mới đã giao. Một sự kiện giao được xử lý một lần.
- Đến 14:00, PO-051 do trạm giữ; kho K-1 chưa được xem là đã nhận.
- Đến 17:00, luồng vận chuyển hàng cũ đã tới đúng điểm nhận nhưng hàng vẫn chờ đánh giá. Không cộng một chiếc vào tồn bán được.
- Đến 18:00, còn chênh lệch nộp tiền 20.000 đồng. Có thể hiển thị phần đổi tại cửa và phần vận chuyển đã xong, phần tài chính chưa đóng. Nếu quy tắc hoàn tất EX-051 yêu cầu đối soát đủ thì yêu cầu tổng vẫn chưa hoàn tất.

Một bảng theo dõi tốt phải chỉ ra phần còn thiếu thay vì ép người vận hành chọn giữa “thành công tất cả” và “thất bại tất cả”.

### Đầu ra hoàn chỉnh để bàn giao cho vận hành và kiểm thử

Với EX-051, thống nhất định nghĩa đóng yêu cầu là: đã giao PN-051 đúng người, K-1 đã nhận và kiểm đếm PO-051, các sai lệch bắt buộc đã giải quyết và khoản thu 120.000 đồng đã đối soát đủ. Đánh giá chức năng và quyết định xử lý hàng cũ là hồ sơ riêng, không tự động nhập tồn bán được khi đóng phần vận chuyển.

**Bảng kết quả sau mốc 18:00:**

| Phạm vi | Trạng thái có căn cứ | Người giữ / số tiền | Căn cứ và việc còn mở |
|---|---|---|---|
| Lần thực hiện ATT-051-01 | Hoàn thành đổi tại khách, sau khi xác minh tiền đề | Khách giữ PN-051; đã thu 120.000 đồng | Bằng chứng nhận cũ, biên nhận tiền và bằng chứng giao mới cùng lần thực hiện, phiên bản 2 |
| WN-051 / PN-051 | Đã giao một kiện mới | Khách | Sự kiện 10:05 chỉ xử lý một lần dù gửi lại lúc 10:20 |
| WO-051 / PO-051 | K-1 đã tiếp nhận, kiểm đếm; chờ đánh giá | Kho K-1 | Phiếu nhận 17:00 và lịch sử bàn giao qua trạm; không đưa vào tồn bán được |
| Khoản thu EX-051 | Chênh lệch nộp cần xử lý | Phải thu 120.000; đã thu 120.000; đã nộp 100.000 đồng | Thiếu nộp 20.000 đồng; bộ phận đối soát mở hồ sơ với nhân viên và chứng từ liên quan |
| Yêu cầu EX-051 | Chưa hoàn tất theo định nghĩa đã chốt | Không phải một người giữ chung cho hai kiện | Chỉ đóng sau khi có kết quả giải quyết chênh lệch và đủ điều kiện đối soát, không thu lại khách phần đã trả |

**Bộ quy tắc nghiệm thu của ca:**

| Mã | Given — Điều kiện đầu vào | When — Sự kiện | Then — Kết quả bắt buộc |
|---|---|---|---|
| EX51-01 | AGR-051 phiên bản 2 có hiệu lực; PN-051 đã bàn giao cho nhân viên | Máy chủ nhận giao mới trước sự kiện nhận cũ và thu tiền | Lưu sự kiện chờ xác minh; chưa công nhận hoàn tất tại cửa; không sinh nhận cũ hay thu tiền giả |
| EX51-02 | Giao mới đang chờ; các sự kiện nhận PO-051 và thu đủ tiền đến sau | Đối chiếu khớp lần thực hiện, dòng cặp, phiên bản và bằng chứng | Công nhận chuỗi hợp lệ theo quan hệ tiền đề; chỉ tăng số lượng nhận cũ và giao mới một lần |
| EX51-03 | Sự kiện giao mới đã được xử lý | Thiết bị gửi lại cùng mã sự kiện | Trả kết quả đã có; không tạo lần giao mới, không tăng số lượng hoặc nghĩa vụ tiền |
| EX51-04 | Trạm đã nhận PO-051 nhưng chưa có xác nhận K-1 | Người vận hành xem tiến độ lúc 14:00 | Hiện trạm giữ hàng; chặn suy diễn kho đã nhận và chưa thỏa điều kiện đóng yêu cầu |
| EX51-05 | K-1 nhận đủ; phải thu và đã thu đều 120.000 đồng | Đối soát xác nhận nộp 100.000 đồng | Mở chênh lệch nộp 20.000 đồng; giữ tài chính và yêu cầu tổng chưa đóng; không báo khách thiếu thu |

Ba lựa chọn thiết kế có chủ đích:

1. **Tách trạng thái lần thực hiện, hai vận đơn và tài chính:** vận hành nhìn được việc đã xong ở cửa trong khi đối soát còn việc phải làm, thay vì phủ nhận cả chuyến hoặc đóng quá sớm.
2. **Gắn sự kiện với tiền đề và mã ổn định:** thứ tự nhận mạng không thay thế thứ tự bàn giao; gửi lại không sinh thêm hàng hay tiền. Quan hệ này phải đi kèm bằng chứng, không chỉ dựa vào giờ thiết bị.
3. **Chỉ đổi người giữ khi có bàn giao thực tế:** bảng kê dự kiến không làm K-1 nhận hàng; phiếu tiếp nhận 17:00 mới là căn cứ cho mốc đó, giúp xác định điểm cần điều tra khi thiếu kiện.

Nhánh biên của ca là sự kiện giao mới tới máy chủ trước tiền đề. Nếu đến lúc hết hạn xác minh theo chính sách nội bộ mà không có bằng chứng thu cũ hợp lệ, không áp dụng EX51-02: giữ dấu vết giao mới đã xảy ra, mở vi phạm/ngoại lệ cho người có thẩm quyền và xác định vị trí hai kiện. Không bổ sung một lần thu giả để hợp thức hóa hồ sơ.

## 11. Tiêu chí nghiệm thu theo tình huống vận hành

Các tiêu chí dưới đây cần được cụ thể hóa bằng tên trạng thái và quyền hạn của hệ thống đang triển khai.

| Tình huống kiểm thử | Kết quả cần quan sát được |
|---|---|
| Đúng hàng cũ, đủ tiền, đúng kiện mới | Ghi nhận riêng hai chiều bàn giao, khoản thu và liên kết cùng lần thực hiện; giữ lịch sử kiện của mỗi chiều |
| Chưa thu hàng cũ, không có ngoại lệ | Chặn xác nhận giao mới theo chính sách có điều kiện; không thay đổi luồng thu thành đã thu |
| Có ngoại lệ giao trước được duyệt | Cho phép đúng phạm vi được duyệt; lưu ngoại lệ; nghĩa vụ thu cũ vẫn còn và được theo dõi riêng |
| Sai số sê-ri bắt buộc | Không hoàn thành dòng đổi theo luồng thường; ghi đúng sai lệch và quyết định xử lý |
| Hai dòng cho phép đổi từng dòng, chỉ đủ hàng cũ của dòng 1 | Chỉ dòng 1 được chuyển trạng thái tương ứng; dòng 2 và khoản tiền liên quan không bị hoàn tất theo |
| Gửi lại cùng sự kiện nhận hàng cũ | Chỉ ghi một lần nhận, một số lượng; lịch sử vẫn có thể cho biết có lần truyền lại |
| Cùng kiện được bàn giao tiếp ở trạm | Chấp nhận bàn giao mới hợp lệ, không loại nhầm thành quét trùng ở khách |
| Sự kiện giao đến trước sự kiện thu | Lưu chờ tiền đề; sau khi đối chiếu đủ thì xử lý một lần; không bịa sự kiện thiếu |
| Không có mạng khi thực hiện | Chỉ cho phép theo chính sách ngoại tuyến; phân biệt dữ liệu tại thiết bị và đã đồng bộ; không mất bằng chứng khi gửi lại |
| Yêu cầu đổi bị hủy khi thiết bị đang ngoại tuyến | Khi đồng bộ phải phát hiện xung đột và giao xử lý, không xóa sự thật đã bàn giao |
| Đã nhận cũ nhưng không thể giao mới | Không ghi thành đổi thành công; hàng cũ có người giữ xác định hoặc có bàn giao trả lại thật |
| Thiếu kiện khi bàn giao về kho | Ghi số thực nhận và sai lệch; không đóng bằng số dự kiến của bảng kê |
| Hàng cũ đã về kho nhưng chưa đánh giá | Không tự nhập tồn khả dụng và không tự kích hoạt hoàn tiền ngoài điều kiện đã duyệt |
| Đã thu 120.000, đã nộp 100.000 đồng | Hiện chênh lệch nộp 20.000 đồng; không báo khách thiếu thu; tài chính chưa hoàn tất |
| Sửa số liệu sau đối soát | Có điều chỉnh truy vết được, lý do và quyền hạn; không ghi đè mất số liệu gốc |

Ngoài màn hình tác nghiệp, cần kiểm tra báo cáo và tích hợp. Một tích hợp chỉ phát ra “đã giao” có thể làm chủ hàng hiểu nhầm rằng hàng cũ đã về kho. Thông điệp nên có loại mốc cụ thể, định danh luồng, kiện, dòng cặp và phần nghĩa vụ còn mở để bên nhận không phải đoán.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Dùng một ô “đổi thành công” để đóng cả giao mới, thu cũ và tài chính | Gộp các nghĩa vụ khác thời điểm; hàng cũ chưa về kho và tiền thiếu nộp có thể biến mất khỏi danh sách xử lý | Tách trạng thái từng luồng và điều kiện đóng tổng. Sai: giao PN-051 là đóng EX-051 → Đúng: ghi giao xong, tiếp tục theo WO-051 và đối soát |
| 2 | Bảng kê ghi cần thu một kiện thì cộng ngay một kiện cũ vào tồn giữ nhân viên | Nhầm nhiệm vụ dự kiến với bàn giao thật, tạo thiếu kiện giả trước khi đến khách | Chỉ tăng tồn giữ khi có sự kiện nhận thực tế kèm mã PO và bằng chứng; trước đó ghi “chờ thu”, số đã nhận bằng 0 |
| 3 | Hai lần gửi cùng mã sự kiện nhận cũ được cộng thành hai đơn vị | Không chống xử lý lặp ở cấp sự kiện, làm đủ điều kiện giao thêm hàng mới sai phạm vi | Mã sự kiện ổn định khi gửi lại; trả kết quả cũ, số đã thu vẫn một. Vẫn cho phép sự kiện bàn giao trạm mới có bên nhận và bằng chứng riêng |
| 4 | Xếp theo giờ máy chủ rồi kết luận giao trước thu, hoặc tự tạo thu để khớp | Nhầm thứ tự truyền với quan hệ nghiệp vụ, dễ quy lỗi sai hay che vi phạm thật khi mất mạng | Lưu giao mới chờ xác minh; đối chiếu tiền đề, lần thực hiện, phiên bản và bằng chứng. Không đủ căn cứ thì giao người xác minh, không sửa lịch sử |
| 5 | Thu 120.000, nộp 100.000 đồng nhưng báo khách còn nợ 20.000 đồng | Trộn phải thu, đã thu và đã nộp; có nguy cơ thu khách lần nữa và bỏ sót thiếu nộp | Giữ ba cột riêng, tính chênh lệch theo từng cặp. Trường hợp này thiếu nộp 20.000 đồng, không thiếu thu; mở xử lý đối soát với chứng từ |
| 6 | Đã nhận cũ nhưng không giao được mới thì xóa sự kiện nhận cũ | Coi trao đổi vật chất như thao tác có thể hoàn tác, làm mất người giữ chịu trách nhiệm | Giữ sự kiện nhận; nếu trả lại phải có bàn giao ngược và bằng chứng khách nhận, nếu tiếp tục giữ phải có phương án được duyệt |

## Bài thực hành

Các bài độc lập, dùng dữ liệu giả định riêng; không cộng số lượng hoặc tiền giữa các bài. Độ khó đi từ nhận diện đối tượng đến xử lý ngoại lệ và tổng hợp.

### 1. Lập bản đồ hai chiều cho một yêu cầu

EX-061 tham chiếu đơn gốc ORD-610 và đơn giao thay thế REP-061. Một dòng L1 đổi một máy xay gia dụng mới lấy một máy cũ; không thu tiền. Kiện mới PN-061 theo WN-061, kiện cũ PO-061 theo WO-061; lần tại khách là ATT-061-01. Chính sách yêu cầu thu cũ trước giao mới. Hiện nhân viên đã nhận PN-061 từ kho, chưa đến khách, chưa nhận hàng cũ.

**Đầu ra:** Lập bảng gồm đối tượng, mã, vai trò và trạng thái/người giữ hiện tại cho hai kiện, hai vận đơn và lần thực hiện. Nêu liên kết đến đơn hàng, yêu cầu đổi và một điều kiện phải đạt trước khi được giao PN-061; không suy diễn mã vận đơn là mã kiện.

### 2. Đã nhận cũ nhưng chưa thể giao mới

EX-062 đổi một máy hút bụi mới lấy một máy cũ, không COD; không cho giao một phần. Nhân viên đã nhận đúng PO-062 từ khách, có xác nhận bàn giao. Trước khi giao PN-062, nhân viên phát hiện kiện mới hư hỏng nên chưa giao. Phương án đã được duyệt cho tình huống này là: nếu khách đồng ý, bàn giao trả PO-062 tại chỗ và lập xác nhận trả; nếu khách không đồng ý hoặc không thể xác nhận, tiếp tục giữ hàng cũ theo hồ sơ xử lý có người phụ trách. Không có quyền xóa sự kiện hoặc tự đổi sang kiện mới khác.

**Đầu ra:** Xác định người giữ hai kiện trước khi xử lý; mô tả hai nhánh xử lý theo sự đồng ý của khách và trạng thái lần thực hiện. Viết hai tiêu chí Given–When–Then cho nhánh trả hàng cũ thành công và nhánh chưa trả được.

### 3. Đối chiếu mất mạng, đến sai thứ tự và quét trùng

EX-063 có thỏa thuận AGR-063 phiên bản 1 còn hiệu lực; cho phép làm ngoại tuyến với nhiệm vụ đã tải hợp lệ, bắt buộc nhận một hàng cũ và thu tiền mặt 50.000 đồng trước giao một hàng mới. Không có thay đổi/hủy nhiệm vụ hoặc ngoại lệ. Nhân viên có PN-063 hợp lệ; các bằng chứng đã lưu bền vững trên thiết bị và khớp cùng ATT-063-01:

| Mã sự kiện | Giờ thao tác | Nội dung thực tế | Thứ tự máy chủ nhận |
|---|---|---|---|
| E-R63 | 11:00 | Nhận đủ PO-063 đúng phạm vi từ khách | 2 và 3, gửi lại cùng mã |
| E-C63 | 11:02 | Thu tiền mặt 50.000 đồng, có biên nhận | 4 |
| E-D63 | 11:04 | Giao PN-063, tham chiếu E-R63 và E-C63 | 1 |

Chưa có bàn giao hàng cũ cho trạm, chưa có bảng kê xác nhận nộp tiền. **Đầu ra:** Lập bảng kết quả sau mỗi lần máy chủ nhận: giao mới đang chờ hay đã được xác minh, số nhận cũ có hiệu lực, số giao mới được công nhận và tình trạng tiền. Chỉ rõ người giữ hàng, tiền sau khi đối chiếu đủ và hai điều kiện còn thiếu để đóng yêu cầu nếu quy tắc đóng đòi hàng cũ tới kho cùng tiền đã đối soát.

### 4. Tổng hợp đổi một phần và nghĩa vụ còn mở

Một yêu cầu đổi có hai dòng độc lập, mỗi dòng một hàng mới đổi một hàng cũ. Chính sách cho phép đổi theo từng dòng, yêu cầu thu cũ trước giao mới. Dòng A có COD 80.000 đồng, dòng B có COD 40.000 đồng; đây là số tiền đã được duyệt riêng cho từng dòng, không có phí chung hoặc hoàn tiền. Tại lần thực hiện thứ nhất:

- Khách bàn giao đúng hàng cũ của A; hàng cũ của B chưa sẵn sàng.
- Nhân viên nhận hàng cũ A, thu đủ 80.000 đồng và giao hàng mới A.
- Hàng mới B vẫn do nhân viên giữ để hoàn về kho; chưa có bàn giao trả kho.
- Sự kiện nhận hàng cũ A bị gửi hai lần với cùng mã sự kiện.
- Trạm nhận hàng cũ A trong ngày; điểm nhận cuối cùng chưa nhận.
- Bảng kê xác nhận nhân viên đã nộp 80.000 đồng của dòng A.

**Đầu ra:** Xác định trạng thái của mỗi dòng, người giữ từng phần hàng và nghĩa vụ tiền còn mở; nêu điều kiện để đóng toàn bộ yêu cầu. Liệt kê ít nhất bốn điều tuyệt đối không được suy ra từ trạng thái “đã giao A”.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

1. **Bài 1 — Bản đồ định danh và quyền giữ.**

   | Đối tượng | Mã | Vai trò và hiện trạng |
   |---|---|---|
   | Kiện mới | PN-061 | Vật lý đi đến khách, hiện nhân viên giữ do đã nhận từ kho |
   | Kiện cũ | PO-061 | Vật lý dự kiến thu, hàng cũ vẫn ở khách; chưa có bằng chứng nhân viên nhận |
   | Vận đơn giao mới | WN-061 | Theo dõi luồng PN-061, đã đi tuyến nhưng chưa giao |
   | Vận đơn thu cũ | WO-061 | Theo dõi luồng PO-061, chờ thu, không phải đã nhận tại kho |
   | Lần thực hiện | ATT-061-01 | Nhiệm vụ tại khách, chưa thực hiện bàn giao tại khách |

   Cả hai vận đơn và ATT-061-01 liên kết EX-061, dòng L1; ORD-610 chỉ tham chiếu giao dịch gốc, REP-061 chỉ dẫn hàng mới. Trước giao PN-061 phải có bằng chứng nhận đủ hàng cũ hợp lệ của L1, ngoài việc đúng nhiệm vụ/phiên bản và kiện mới. Không thu tiền không có nghĩa được bỏ điều kiện thu cũ. Lịch sử đơn gốc không đổi thành chưa giao.

2. **Bài 2 — Xử lý bù có bằng chứng, không xóa lịch sử.** Trước xử lý, nhân viên giữ cả PO-062 và PN-062; PN chưa giao và lần đổi chưa hoàn thành. Nếu khách đồng ý, trả PO-062 bằng một bàn giao ngược, sau đó khách giữ hàng cũ, nhân viên vẫn giữ hàng mới hỏng để bàn giao tiếp theo quyết định. Nếu chưa trả được, nhân viên tiếp tục giữ cả hai kiện trong hồ sơ cần xử lý, có người phụ trách; không thể báo chưa từng nhận hàng cũ.

   - Given đã nhận PO-062 và khách đồng ý nhận lại, When trả đúng kiện và khách xác nhận nhận thực tế, Then lưu bàn giao trả liên kết lần nhận trước, chuyển người giữ PO về khách, PN vẫn chưa giao và lần đổi không hoàn thành. Có xác nhận trả mới chứng minh trách nhiệm giữ hàng đã chuyển lại.
   - Given PO-062 đã nhận, PN-062 không thể giao và chưa có bàn giao trả hợp lệ, When đóng tác nghiệp tại điểm, Then ghi lần thực hiện cần xử lý/chưa hoàn thành, nhân viên vẫn giữ cả hai kiện và liên kết hồ sơ xử lý. Thiếu bằng chứng trả không được giảm tồn giữ nhân viên.

3. **Bài 3 — Bốn lần nhận dữ liệu không phải bốn bàn giao.**

   | Sau lần máy chủ nhận | Giao mới | Số nhận cũ có hiệu lực | Số giao mới được công nhận | Tiền |
   |---|---|---:|---:|---|
   | 1: E-D63 | Lưu chờ hai tiền đề | 0 | 0 | Chưa có dữ liệu thu trên máy chủ |
   | 2: E-R63 | Vẫn chờ E-C63 | 1 | 0 | Chưa có dữ liệu thu trên máy chủ |
   | 3: E-R63 gửi lại | Vẫn chờ E-C63 | 1 | 0 | Không thay đổi |
   | 4: E-C63, đối chiếu đủ | Đã xác minh | 1 | 1 | Đã ghi nhận thu 50.000 đồng; chưa đối soát nộp |

   Số 0 giao mới được công nhận ở các dòng đầu không phủ nhận hàng đã thực giao: giao mới đã có dấu vết nhưng đang chờ căn cứ. Sau đối chiếu đủ, khách giữ PN-063, nhân viên giữ PO-063 và khoản tiền mặt 50.000 đồng đã thu theo bằng chứng hiện có. Cần bàn giao hàng cũ tới kho được chỉ định và xác nhận nộp/đối soát khoản thu; chưa có dữ liệu này thì không suy ra đã hoàn tất. Gửi lại E-R63 không tạo lần nhận thứ hai vì cùng một mã và nội dung sự kiện.

4. **Bài 4 — Tách kết quả từng dòng.**

   Dòng A đã hoàn thành trao đổi tại khách và đã đối soát khoản thu của dòng đó, nhưng luồng hoàn hàng cũ A chưa đến điểm nhận cuối cùng. Hàng cũ A do trạm giữ; một sự kiện bị gửi lại không tạo thêm một hàng đã thu. Hàng mới A do khách giữ.

   Dòng B chưa thu cũ, chưa giao mới. Hàng cũ B vẫn ở khách, hàng mới B vẫn thuộc quyền giữ thực tế của nhân viên cho đến khi có bàn giao tiếp theo. Chỉ có kế hoạch hoàn về kho thì chưa thể ghi kho đã nhận lại. COD 40.000 đồng của B là nghĩa vụ gắn với lần đổi B chưa thực hiện, không tự coi là khách trả thiếu trong lần A đã hoàn thành hợp lệ.

   Yêu cầu tổng chưa hoàn tất. Cần tiếp tục xử lý dòng B theo thỏa thuận hoặc có quyết định kết thúc hợp lệ; đồng thời hoàn thành bàn giao hàng cũ A về đúng điểm nhận và giải quyết các nghĩa vụ còn lại theo định nghĩa hoàn tất. “Đã giao A” không chứng minh đã giao B, đã thu cũ B, hàng cũ A đã về kho hoặc toàn bộ yêu cầu đã xong.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phát sinh yêu cầu đổi không làm lịch sử đơn hàng gốc trở thành “chưa giao”?
2. “Nhân viên đã nhận hàng cũ đúng phạm vi tại cửa” khác gì “kho đã chấp nhận hàng cũ vào tồn bán được”?
3. Một phê duyệt giao mới trước khi thu cũ cần xác định những gì để không trở thành quyền bỏ qua điều kiện cho mọi lần đổi?
4. Vì sao quét mã bao hoàn tại trạm không mặc nhiên chứng minh trạm đã nhận mọi kiện được kỳ vọng?
5. Vì sao ảnh chuyển tiền của khách chưa đủ để kết luận khoản tiền đã được bên có thẩm quyền xác nhận và đối soát?
6. Khi thiết bị hiển thị “đã ghi, chưa đồng bộ”, vì sao không nên hiển thị cho chủ hàng rằng toàn bộ yêu cầu đã hoàn tất?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Giao ban đầu là sự kiện đã xảy ra, còn đổi hàng là nghiệp vụ phát sinh liên kết với nó. Đảo lịch sử đơn gốc sẽ làm sai bằng chứng giao và khó phân biệt hàng bán ban đầu với hàng thay thế.
2. Nhận tại cửa chỉ xác nhận bàn giao trong phạm vi kiểm tra được giao cho nhân viên. Kho còn phải thực nhận, kiểm đếm và xử lý theo quyền hạn; ngay cả đã nhận kho cũng chưa đủ căn cứ nhập tồn bán được nếu còn chờ đánh giá.
3. Phải có người có thẩm quyền duyệt, yêu cầu/dòng cặp và lần áp dụng, điều kiện được miễn, lý do và hiệu lực; đồng thời có hạn thu, người chịu trách nhiệm và cách xử lý quá hạn cho nghĩa vụ thu sau. Phê duyệt có phạm vi rõ mới ngăn bị dùng lại cho nhiệm vụ khác.
4. Bao chỉ đại diện cho danh sách kiện con theo cơ chế đối chiếu được duyệt; kiện thiếu hoặc chưa được gắn quan hệ không tự xuất hiện nhờ quét bao. Cần đối chiếu quan hệ bao–kiện, niêm phong và sai lệch thực nhận để giữ đúng trách nhiệm bàn giao.
5. Ảnh chỉ là thông tin do khách cung cấp, có thể chưa khớp giao dịch nhận tiền và nghĩa vụ của đúng yêu cầu. Cần trạng thái xác nhận từ nguồn có thẩm quyền và đối chiếu chứng từ/bảng kê; không nhập “đã đối soát” chỉ vì có ảnh.
6. Dữ liệu trên thiết bị chưa chắc đã được máy chủ đối chiếu tiền đề, phát hiện xung đột hoặc gửi cho bên nhận. Cần phân biệt thực tế đã ghi tại điểm với dữ liệu đã xác minh; ngoài ra còn bàn giao về kho và tài chính theo định nghĩa đóng tổng.

</details>

## Checklist nghiệm thu

- [ ] Thỏa thuận có mã phiên bản, hiệu lực, phạm vi kiểm tra tại cửa và điểm nhận hàng cũ; nhiệm vụ không dùng điều kiện dự thảo.
- [ ] Yêu cầu đổi liên kết được đơn gốc, đơn thay thế, dòng cặp, hai chiều vận đơn/kiện và từng lần thực hiện mà không dùng lẫn mã.
- [ ] Thử xác nhận giao mới khi chưa thu cũ hoặc thiếu khoản tiền bắt buộc: hệ thống chặn, trừ đúng ngoại lệ đã được duyệt và lưu dấu vết.
- [ ] Thử đổi một phần: chỉ dòng được phép và đủ điều kiện chuyển trạng thái; dòng còn lại, người giữ hàng mới và nghĩa vụ tiền vẫn hiển thị đúng.
- [ ] Gửi lại cùng mã sự kiện: số lượng giao, thu và tiền không tăng; bàn giao hợp lệ tiếp theo tại trạm vẫn ghi nhận được bằng sự kiện riêng.
- [ ] Gửi giao mới đến trước tiền đề: sự kiện được lưu chờ xác minh; không phát sinh sự kiện thu cũ hoặc thu tiền giả để tự khớp.
- [ ] Thử mất mạng và thay đổi/hủy nhiệm vụ: chỉ bước được phép mới thực hiện ngoại tuyến, dữ liệu lưu bền vững và xung đột được giao xử lý khi đồng bộ.
- [ ] Đã thu cũ nhưng chưa giao mới: tra được người giữ hiện tại; nếu trả lại khách thì có bàn giao ngược và bằng chứng, không xóa lần nhận.
- [ ] Đối chiếu tại trạm/kho bằng số thực nhận và quan hệ bao–kiện; kiện thiếu không được đánh dấu đã nhận chỉ từ bảng kê dự kiến.
- [ ] Phải thu, đã thu và đã nộp có chứng từ riêng; ca thu 120.000, nộp 100.000 đồng hiển thị thiếu nộp 20.000 đồng, không báo khách thiếu thu.
- [ ] Đóng yêu cầu chỉ khi đạt định nghĩa đã chốt; màn hình và thông điệp tích hợp không biến “đổi tại cửa xong” thành “kho nhận và tài chính đã xong”.
- [ ] Bằng chứng có phân quyền và chỉ chứa dữ liệu cần thiết; sửa sai giữ số liệu gốc, lý do, người duyệt và liên kết điều chỉnh.

## Kết luận

Giao đổi mới gắn với thu cũ phải được thiết kế như hai luồng hàng có điều kiện liên kết, không phải một nút xác nhận duy nhất. Người phân tích nghiệp vụ cần làm rõ thỏa thuận trước khi xuất tuyến, giữ riêng đơn hàng, kiện, vận đơn và lần thực hiện, rồi dùng nhật ký quét mã, bằng chứng bàn giao và bảng kê COD để xác định sự thật. Quy trình đạt yêu cầu khi biết rõ từng kiện đang ở đâu, ai đang giữ, điều kiện nào đã đạt và phần hàng hoặc tiền nào vẫn còn phải xử lý.

## Tài liệu tham khảo

1. [UPS — Glossary, mục UPS Returns Exchange](https://www.pld-certify.ups.com/CerttoolHelp/PLD0200/WebHelp_pld0200/Glossary.htm). Tra cứu ví dụ dịch vụ theo hợp đồng kết hợp giao hàng thay thế với thu hàng hoàn và kiểm tra sơ bộ trước khi giao. Đây là tham chiếu mô hình dịch vụ, không phải khẳng định dịch vụ khả dụng tại mọi nơi hay chính sách mặc định cho EX-051.
2. [GS1 — EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/2.0.0/). Tra cứu mô hình sự kiện truy xuất hàng hóa, thời điểm sự kiện/thời điểm ghi nhận, đối tượng, địa điểm và bên giao–nhận để thiết kế bằng chứng cho hai luồng hàng.
3. [GS1 — Core Business Vocabulary Standard, Release 2.0](https://ref.gs1.org/standards/cbv/2.0.0/). Tra cứu ý nghĩa bước nghiệp vụ và tình trạng sau sự kiện khi ánh xạ nhận hàng, vận chuyển, kiểm tra và bàn giao; không dùng từ vựng trạng thái để thay thế điều kiện đổi hoặc quy tắc COD đã thỏa thuận.
