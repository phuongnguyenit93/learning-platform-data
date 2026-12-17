# Tiếp nhận danh sách hàng, số kiện dự kiến và yêu cầu thu hộ

> Danh sách hàng mô tả phần hàng khách muốn gửi, số kiện dự kiến mô tả cách đóng gói đang được đề nghị, còn COD mô tả yêu cầu thu tiền trong điều kiện đã được chấp thuận. Không dữ liệu nào trong ba nhóm đó tự chứng minh hãng đã nhận hàng, người nhận đã nhận hàng hoặc nhân viên đã thực thu tiền.

## Mục tiêu học tập

- Phân biệt lượng hàng theo dòng, số kiện dự kiến, số kiện thực nhận và số vận đơn để không dùng sai mẫu số khi nghiệm thu.
- Kiểm chứng bảng phân bổ hàng và COD theo đúng đơn vị, phạm vi, điều kiện giao một phần và phiên bản đã được chấp thuận.
- Thiết kế kết quả tiếp nhận nêu rõ phần đạt, phần chưa trình hoặc bị từ chối, bên đang giữ và công việc cần xử lý tiếp.
- Xử lý bản gửi lại, sửa kế hoạch và chỉ dẫn COD đến muộn mà không nhân lượng, nhận giữ, lần giao hoặc khoản thu.
- Đối chiếu khoản thực thu với tiền nộp cùng kỳ, tách chênh nộp khỏi COD chưa phát sinh và giữ dấu vết bằng chứng.

Một yêu cầu ghi “5 món, 3 kiện, COD 900.000 đồng” chưa đủ để tổ chức lấy hàng. Cần biết năm món thuộc những dòng hàng nào, món nào nằm trong kiện nào, ba kiện đã đóng thật hay mới là dự kiến, và số tiền nào được thu khi chỉ giao một phần. Nếu tiếp nhận bằng một cột số lượng và một ô ghi chú, lỗi sẽ xuất hiện muộn ở kho, ở lần giao hoặc khi đối soát tiền.

Bài học tập trung vào hợp đồng dữ liệu nghiệp vụ của công đoạn tiếp nhận: ghi đúng điều khách khai, kiểm tra tính nhất quán, chốt phần đã được chấp thuận và nối với bằng chứng thực hiện sau đó. Các mã, chính sách dịch vụ, số tiền và thời điểm minh họa đều là giả định học tập; không phải điều kiện chung của một hãng hoặc quy định bắt buộc cho mọi dịch vụ.

## 1. Ba lớp dữ liệu phải liên kết nhưng không nhập làm một

| Lớp | Câu hỏi nghiệp vụ | Ví dụ | Chưa được phép kết luận |
| --- | --- | --- | --- |
| Danh sách hàng | Khách yêu cầu xử lý loại hàng và lượng nào? | Dòng L1 gồm hai chiếc A; L2 gồm ba chiếc B | Hãng đã kiểm đủ năm chiếc |
| Kế hoạch kiện | Hàng dự kiến được đóng thành những đơn vị vật lý nào? | Ba kiện A, B, C; có bảng nội dung do người gửi lập | Có ba kiện đã được hãng thực nhận |
| Yêu cầu COD | Thu bao nhiêu, cho phần hàng nào, theo điều kiện nào? | Thu 900.000 VND; giao từng kiện theo phân bổ đã duyệt | Đã thu 900.000 VND hoặc có khoản thiếu nộp 900.000 VND |

Tại mỗi cổng nghiệp vụ phải giữ được **nguồn khai báo, phiên bản, phạm vi và mức xác nhận**. “Đã xác nhận yêu cầu” có thể chỉ nghĩa là người gửi đã chốt dữ liệu và hãng đã chấp thuận điều kiện tiếp nhận. “Đã nhận vận chuyển” cần bằng chứng tiếp nhận hàng theo quy tắc dịch vụ. Hai mốc không được dùng thay nhau.

Ba nhóm dữ liệu còn có thể hoàn thiện ở các thời điểm khác nhau. Khi đặt lịch lấy, khách có thể khai ba kiện dự kiến nhưng chưa có mã kiện. Trước lúc bàn giao, khách cung cấp mã và bản kê đóng gói. Khi hãng nhận, có thể chỉ chấp nhận hai kiện. Hệ thống phải giữ được quá trình đó thay vì buộc sửa con số dự kiến để làm dữ liệu hiện tại trông khớp.

Trong dịch vụ chỉ nhận kiện niêm phong, hãng có thể xác nhận mã kiện và tình trạng bên ngoài, không xác nhận từng món bên trong. Bảng nội dung vẫn có giá trị để phân giải yêu cầu nhưng phải được ghi là **người gửi kê khai**, không biến thành kết quả kiểm đếm của hãng.

## 2. Dòng hàng cần đủ rõ để phân bổ và xử lý chênh lệch

Danh sách hàng nên có định danh từng dòng. Tên sản phẩm giống nhau không bảo đảm cùng mã hàng, đơn vị tính hay yêu cầu xử lý; cũng không nên dùng số thứ tự hiển thị làm khóa nếu hệ thống cho phép sắp xếp lại dòng.

| Dữ liệu theo dòng | Ý nghĩa trong tiếp nhận | Điểm cần kiểm tra |
| --- | --- | --- |
| Mã dòng của nguồn và mã dòng nội bộ | Giữ liên kết khi tiếp nhận lại, sửa hoặc chia nguồn | Cùng mã đơn nhưng khác khách không được ghép chung |
| Mã hàng, mô tả đủ phân biệt | Biết đang yêu cầu xử lý loại hàng nào | Không suy đặc tính hàng chỉ từ tên viết tắt |
| Số lượng và đơn vị tính | Căn cứ phân bổ nội dung kiện | Hai thùng không tự tương đương hai chiếc |
| Quy cách quy đổi, nếu dùng | Nối thùng/hộp/chiếc có căn cứ | Có nguồn và phiên bản quy đổi; không tự mặc định |
| Lô, sê ri hoặc hạn dùng khi dịch vụ yêu cầu | Xác định phần hàng đặc thù cần truy vết | Thu thập theo mục đích thực tế, không ép mọi dòng phải có |
| Đặc tính ảnh hưởng xử lý | Chọn quy trình nhận, xếp dỡ, lưu giữ và giao | Hàng dễ vỡ, cồng kềnh hoặc có điều kiện riêng cần được xác minh |
| Nguồn và mức xác nhận | Phân biệt nội dung khai với nội dung đã kiểm | Có ai kiểm, ở công đoạn nào, bằng chứng gì |
| Giá trị phục vụ quy tắc COD, nếu áp dụng | Tính phần thu theo thỏa thuận | Không đồng nhất giá trị hàng, giá trị khai và COD |

Một dòng “Bộ cốc: 2” còn mơ hồ: hai bộ hay hai chiếc, mỗi bộ gồm bao nhiêu thành phần, có cho phép giao thiếu thành phần không? Cần làm rõ trước khi dùng lượng đó để phân bổ, không đẩy câu hỏi xuống cho người giao tự quyết tại cửa khách.

Không phải dịch vụ vận chuyển nào cũng cần bản kê SKU chi tiết như kho hoàn tất đơn. Có dịch vụ chỉ cần mô tả loại hàng và thông tin kiện; có dịch vụ cần đến lô/sê ri hoặc dòng thương mại. Người phân tích phải xác định **mức dữ liệu đủ cho dịch vụ** và giới hạn bằng chứng tương ứng. Nếu dữ liệu nội dung chỉ do người gửi cung cấp, báo cáo phải thể hiện đúng giới hạn đó.

Với tệp nhiều dòng, cần trả kết quả ở mức dòng: dòng hợp lệ, dòng chờ làm rõ, dòng không được chấp nhận và lý do cụ thể. Một thông báo “tệp thành công” chỉ xác nhận đã nhận tệp sẽ gây nhầm nếu người gửi hiểu rằng toàn bộ hàng đã được nhận vận chuyển.

## 3. Số kiện dự kiến là một kế hoạch có phiên bản

### 3.1. Tách số món, số kiện và đơn vị gom

- **Số món/số lượng hàng** bám vào dòng và đơn vị tính. Không cộng những đại lượng khác đơn vị thành một tổng dùng để nghiệm thu.
- **Số kiện** là số đơn vị vật lý được theo dõi trong phạm vi bàn giao. Một kiện có thể chứa nhiều dòng và nhiều món.
- **Bao, lồng, pallet hoặc container** có thể gom nhiều kiện. Một lần quét mã ngoài không đương nhiên chứng minh mọi kiện hoặc món bên trong đã được kiểm.
- **Số vận đơn** là số hồ sơ dịch vụ hoặc định danh vận chuyển theo mô hình đã chọn, không phải số kiện. Một vận đơn nhiều kiện không được nhận đủ chỉ vì quét được mã vận đơn một lần.

Khi đã có danh sách mã kiện dự kiến, số kiện dự kiến phải bằng số phần tử vật lý riêng biệt trong danh sách hợp lệ của phiên bản đó. Ba dòng chứa hai lần cùng mã K-A và một mã K-B không tạo thành ba kiện. Trường hợp một mã được phép xuất hiện ở nhiều vai trò phải mô tả rõ vai trò, không dùng phép đếm dòng thay cho phép đếm kiện.

### 3.2. Dự kiến, trình bàn giao, chấp nhận và từ chối

| Đại lượng | Căn cứ | Ý nghĩa |
| --- | --- | --- |
| Dự kiến theo yêu cầu | Phiên bản yêu cầu đã chốt | Khối lượng công việc khách dự định bàn giao |
| Trình bàn giao | Ghi nhận tại cuộc bàn giao | Những kiện thực sự được đưa ra để nhận |
| Được chấp nhận nhận giữ | Xác nhận của bên nhận theo phạm vi | Những kiện hãng đã nhận trách nhiệm vận hành tương ứng |
| Không chấp nhận/chờ xác minh | Kết quả kiểm và lý do | Phần có mặt nhưng chưa được nhận hợp lệ hoặc còn tranh chấp |
| Chưa trình bàn giao | Đối chiếu kế hoạch với thực tế | Phần dự kiến chưa xuất hiện, chưa thể gán hãng đã nhận |

Nếu dự kiến ba kiện, người gửi chỉ xuất trình hai và hãng nhận cả hai, nên thể hiện: **dự kiến 3, trình 2, chấp nhận 2, chưa trình 1**. Không ghi “hãng làm mất 1 kiện” khi chưa có bằng chứng hãng từng nhận; cũng không sửa dự kiến thành 2 để xóa phần cần theo dõi.

Nếu cả ba kiện đều có mặt nhưng một kiện bị từ chối vì không đáp ứng điều kiện nhận, kết quả khác: **dự kiến 3, trình 3, chấp nhận 2, từ chối 1**. Hồ sơ phải lưu ai đang giữ kiện bị từ chối, lý do và bước tiếp theo. Tên trạng thái giống “thiếu một kiện” không đủ phân biệt hai tình huống này.

### 3.3. Nội dung kiện và bảo toàn lượng

Khi dịch vụ cần liên kết nội dung, mỗi dòng phân bổ nên có: mã kiện, mã dòng hàng, lượng, đơn vị, nguồn kê khai và phiên bản. Với phần hàng không được hủy hay thay đổi đã duyệt:

```text
Lượng yêu cầu theo từng dòng, từng đơn vị
= Lượng đã phân bổ vào các kiện có hiệu lực
+ Lượng còn chưa phân bổ
```

Phép kiểm phải thực hiện từng dòng, không chỉ tổng toàn đơn. Phân bổ thiếu một chiếc A và thừa một chiếc B có thể vẫn cho tổng năm chiếc nhưng sai hoàn toàn nội dung cần thực hiện.

Đổi kế hoạch đóng từ ba kiện sang bốn kiện cần một bản thay đổi và đối chiếu lượng; không được thêm kiện mới rồi giữ nguyên cả phân bổ cũ như thể có thêm hàng. Đổi nhãn cho cùng một kiện cũng không tạo ra kiện vật lý thứ hai. Nếu chưa có bảng nội dung, không tự suy từ khối lượng hoặc chia đều số món để làm bảng trông đầy đủ.

## 4. Yêu cầu thu hộ cần một phạm vi và bộ điều kiện rõ ràng

COD trong bài là yêu cầu thu hộ theo dịch vụ minh họa. Việc dịch vụ nào được nhận, hình thức thanh toán nào dùng được và hạn mức cụ thể phụ thuộc cấu hình được chấp thuận; không suy từ khả năng của một hãng ở thị trường khác.

Trước khi chốt yêu cầu, cần xác định ít nhất các nội dung sau:

| Nội dung | Câu hỏi cần chốt | Ví dụ rủi ro nếu bỏ trống |
| --- | --- | --- |
| Số tiền và tiền tệ | Thu bao nhiêu, bằng đồng tiền nào? | “900” bị hiểu là 900 đồng hoặc 900 nghìn |
| Phạm vi khoản thu | Theo đơn, vận đơn, kiện hoặc phần hàng nào? | Cùng số tiền bị gắn cho ba kiện và thu ba lần |
| Điều kiện phát sinh thu | Thu trước/sau bước kiểm nào theo dịch vụ? | Bàn giao hàng trước khi xác nhận điều kiện thanh toán |
| Giao một phần | Có được giao từng kiện không; thu theo phần nào? | Nhân viên tự chia đều COD hoặc thu toàn đơn cho kiện đầu |
| Phí và khoản ngoài tiền hàng | Phí vận chuyển nằm trong COD hay thu riêng; ai chịu? | Thu trùng phí hoặc trừ thiếu tiền phải chuyển |
| Hình thức thanh toán | Tiền mặt, phương thức được hỗ trợ; chứng cứ xác nhận là gì? | Ảnh chuyển khoản bị coi là tiền hãng đã nhận dù chưa xác minh |
| Bên hưởng và kỳ chuyển | Tiền thu cho ai; điều kiện đối soát/chuyển trả? | Giao thành công bị coi là chủ hàng đã nhận tiền |
| Thẩm quyền thay đổi | Ai được tăng/giảm COD, áp dụng từ khi nào? | Tin nhắn không được xác thực làm thay số trên phiếu giao |
| Giao thất bại hoặc hoàn | Khoản nào chưa thu, đã thu cần xử lý thế nào? | Tạo khoản thu hoặc hoàn tiền không có giao dịch gốc |

Không cần biến mọi dữ liệu này thành một biểu mẫu dài duy nhất. Có thể tham chiếu hồ sơ khách và phiên bản dịch vụ, nhưng tại thời điểm quyết định phải truy được điều kiện thực sự đã áp dụng. Chỉ ghi “theo hợp đồng” mà không xác định được bản nào sẽ không giải thích được một lần giao đang có tranh chấp.

**COD bằng 0 phải khác COD chưa được cung cấp.** Giá trị 0 đã được xác nhận có thể là dịch vụ không thu hoặc hàng đã thanh toán theo thông tin đã được chấp thuận. Giá trị rỗng là chưa biết; không được tự thay bằng 0 để cho qua cổng phân công.

Đối với tiền VND trong ví dụ, lưu số nguyên đồng và hiển thị rõ đơn vị. “300.000” là cách trình bày 300000 đồng, không phải số thập phân dùng làm tỷ giá. Với tiền tệ khác, quy tắc số lẻ và làm tròn phải theo cấu hình được thống nhất, không dùng phép tính gần đúng tùy ý.

## 5. Phân bổ COD không được nhân nghĩa vụ thu khi chia kiện

Chia một yêu cầu thành nhiều kiện hoặc vận đơn chỉ phân tách cách thực hiện, không tự làm tăng nghĩa vụ thu của người nhận. Cần có một phạm vi thu duy nhất được tham chiếu bởi các phần việc, hoặc một bảng phân bổ đã chốt để tránh ghi lại tổng đơn trên từng nhãn.

Với dịch vụ cho giao từng kiện và có phân bổ cố định:

```text
COD của phạm vi yêu cầu đã chấp thuận
= Tổng COD phân bổ cho các kiện/phần hàng có hiệu lực
+ Phần COD chưa phân bổ, nếu cấu hình cho phép còn chờ
```

Nếu yêu cầu là 900.000 đồng nhưng ba kiện được nhập lần lượt 300.000, 400.000 và 300.000, phải báo chênh 100.000 trước cổng áp dụng. Không tự giảm kiện cuối cho vừa tổng mà không có căn cứ; có thể dữ liệu gốc, chiết khấu hoặc nội dung kiện đang sai.

Có nhiều cách thu hợp lệ tùy dịch vụ, chẳng hạn thu toàn bộ khi giao đồng thời đủ bộ, hoặc thu từng phần theo bảng được chủ hàng duyệt. Không được trộn hai cách trong cùng yêu cầu. Nếu quy tắc là giao đủ bộ, không tự áp dụng phân bổ theo kiện để cho phép giao tách. Nếu cho giao tách nhưng không có căn cứ phân bổ, phải chờ làm rõ trước khi phát hành chỉ dẫn thu có hiệu lực.

Giá bán chỉ là một đầu vào có thể dùng. Đơn có thanh toán trước, giảm giá toàn đơn, phụ phí hoặc khoản người gửi chịu sẽ làm COD khác tổng giá niêm yết. Người giao không được tự tính lại theo giá hàng nhìn thấy trên ứng dụng. Cần giữ bản số tiền đã chốt và lý do điều chỉnh.

Khi chỉ một phần yêu cầu được nhận vận chuyển, hiển thị riêng COD kế hoạch toàn yêu cầu và COD gắn với phần hãng đã nhận. Phần chưa nhận chưa biến thành khoản tiền nhân viên phải nộp. Nếu nội dung kiện thay đổi, xem xét đồng thời lượng hàng, phân bổ tiền và hiệu lực chỉ dẫn; sửa một trường mà không xem quan hệ có thể tạo giao đúng hàng nhưng thu sai tiền.

## 6. Kiểm tra theo cổng: không chấp thuận một lần cho mọi công đoạn

Một luồng tiếp nhận có thể được tổ chức như sau:

```mermaid
flowchart TD
    A["Nhận danh sách hàng và thông tin nguồn"] --> B["Lưu bản gốc và nhận diện yêu cầu"]
    B --> C["Kiểm dòng hàng, lượng và đơn vị"]
    C --> D["Đối chiếu kế hoạch kiện và phần chưa phân bổ"]
    D --> E["Kiểm yêu cầu COD và điều kiện giao từng phần"]
    E --> F{"Đủ căn cứ chấp thuận?"}
    F -->|Chưa| G["Giữ chờ và trả lỗi đúng dòng hoặc phạm vi"]
    G --> C
    F -->|Đủ| H["Chốt phiên bản yêu cầu và chỉ dẫn có hiệu lực"]
    H --> I["Kiểm nhận thực tế từng kiện khi bàn giao"]
    I --> J["Nhận phần đạt, ghi phần thiếu hoặc từ chối"]
    J --> K["Giao theo kiện và lần giao cùng bằng chứng"]
    K --> L["Đối chiếu thực thu, nộp tiền và phần việc còn mở"]
```

Cổng chấp thuận dữ liệu không thay cổng nhận hàng. Cổng nhận hàng không thay cổng xác nhận giao, còn POD không thay chứng từ nhận tiền và bảng kê đối soát.

Một bộ kết quả kiểm tra cần chỉ rõ:

1. **Phạm vi đạt:** dòng nào, kiện nào, bản COD nào đã có thể áp dụng.
2. **Phạm vi chưa đạt:** dữ liệu thiếu hoặc mâu thuẫn nằm ở đâu, không dùng thông báo chung cho cả đơn nếu chỉ một phần vướng.
3. **Quyết định vận hành:** được đặt lịch, được nhận một phần, chưa được phát hành chỉ dẫn thu hay phải chờ xác minh.
4. **Người xử lý và căn cứ đóng:** ai hỏi người gửi, ai duyệt phương án, bằng chứng nào cho phép chạy tiếp.
5. **Điều kiện bảo toàn:** không tạo thêm nhận giữ, giao hoặc khoản thu chỉ vì thử lại thao tác tiếp nhận.

Ví dụ, một dòng hàng thiếu đơn vị tính có thể chặn bước lập bảng nội dung nhưng chưa nhất thiết chặn giữ một yêu cầu nháp. Ngược lại, COD chưa được xác định mà dịch vụ cần thu khi giao có thể chặn phát hành nhiệm vụ giao. Quy tắc cụ thể phải được định nghĩa rõ, không để mỗi bộ phận tự hiểu một kiểu “đã hợp lệ”.

## 7. Lưu bản sửa đổi và xử lý dữ liệu đến không đúng thứ tự

Một hồ sơ tiếp nhận nên nối được mã khách, mã yêu cầu nguồn, bản sửa đổi nguồn, bản nội bộ đã chấp thuận và thời điểm có hiệu lực. Cùng mã nguồn có thể chỉ là cùng chuỗi ký tự do hai khách khác nhau cấp; phải giải trong đúng phạm vi của bên gửi.

| Tình huống | Cách xử lý nghiệp vụ cần mô tả | Điều không được làm |
| --- | --- | --- |
| Gửi lại cùng yêu cầu, cùng phiên bản và nội dung | Trả lại kết quả đã có hoặc ghi nhận lần tiếp nhận lại | Tạo yêu cầu lấy hàng và nghĩa vụ COD lần thứ hai |
| Cùng phiên bản nhưng nội dung khác | Giữ dấu vết hai bản, chặn tự áp dụng và yêu cầu xác minh | Lấy bản đến sau ghi đè không để lại căn cứ |
| Bản mới thay số kiện trước bàn giao | Kiểm lượng, tiền và điều kiện dịch vụ rồi chốt bản hiệu lực | Chỉ sửa tổng số kiện, giữ phân bổ cũ bị nhân đôi |
| Bản sửa COD đến sau khi kiện đã phân công giao | Xác minh thẩm quyền và xác nhận việc chỉ dẫn mới tới nơi thực hiện | Coi sửa trên máy chủ là thiết bị ngoại tuyến đã nhận |
| Bản cũ tới sau khi bản mới được duyệt | Lưu để giải trình, không tự hạ về kế hoạch cũ | Chọn theo thứ tự máy chủ nhận bản tin |
| Sửa sau khi đã có khoản thu thực tế | Giữ khoản đã thu, lập hồ sơ điều chỉnh phù hợp với chứng cứ | Sửa số tiền lịch sử cho khớp mong muốn mới |

Các mốc cần tách gồm lúc người gửi chốt yêu cầu, lúc hệ thống nhận bản tin, lúc bên có quyền chấp thuận và lúc chỉ dẫn bắt đầu có hiệu lực đối với phạm vi cụ thể. Mất mạng có thể làm những mốc này cách xa nhau. Nếu chưa xác định được nhân viên đã thực hiện theo bản nào, cần mở xác minh thay vì mặc định bản mới nhất trên màn hình là bản họ đã biết.

Quét trùng cũng không phải luôn cùng một loại lỗi. Có thể cùng bản tin được gửi lại, hoặc hai người quét cùng kiện ở hai công đoạn hợp lệ. Cần xét định danh sự kiện, mục đích, nơi quét, người thao tác và quan hệ với bàn giao. Không loại bỏ mọi quét trùng mã kiện; chỉ ngăn một bằng chứng bị tính nhiều lần cho cùng kết quả.

## 8. Ví dụ hoàn chỉnh: ba kiện dự kiến, hai kiện được nhận và một khoản thiếu nộp

### 8.1. Dữ kiện và điều kiện đã chốt

Người gửi CH-51 lập yêu cầu YCG-510, tham chiếu đơn thương mại DH-510. Bản yêu cầu R1 có hai dòng; đơn vị tính đều là chiếc:

| Dòng | Mã hàng | Lượng yêu cầu | Giá trị dùng trong phương án COD minh họa |
| --- | --- | ---: | ---: |
| L1 | HANG-A | 2 | 300.000 đồng mỗi chiếc |
| L2 | HANG-B | 3 | 100.000 đồng mỗi chiếc |
| Tổng theo dữ kiện này | Hai mã hàng | 5 chiếc | 900.000 đồng |

Không có giảm giá, trả trước hoặc phụ phí trong COD. Phí vận chuyển do người gửi thanh toán riêng. Dịch vụ giả định chấp nhận giao từng kiện nguyên vẹn, không mở kiện tại cửa người nhận để giao một phần nội dung. Bảng đóng gói do người gửi kê khai như sau:

| Kiện dự kiến | Nội dung kê khai | Lượng | COD đã phân bổ và được chấp thuận |
| --- | --- | ---: | ---: |
| K-51A | L1 | 1 chiếc A | 300.000 đồng |
| K-51B | L1 và L2 | 1 chiếc A, 1 chiếc B | 400.000 đồng |
| K-51C | L2 | 2 chiếc B | 200.000 đồng |
| Tổng | L1 = 2; L2 = 3 | 5 chiếc trong 3 kiện | 900.000 đồng |

Tổng lượng và tổng tiền khớp. Tuy nhiên đây vẫn là kế hoạch và nội dung do người gửi khai. Hãng nhận kiện niêm phong, kiểm mã và tình trạng ngoài, không mở kiểm đếm số món. K-51A và K-51B dự kiến nằm trong vận đơn VD-51AB; K-51C có hồ sơ dự kiến VD-51C. Mã vận đơn được tạo trước không làm phát sinh xác nhận đã nhận kiện.

Các mốc D0 và D1 là hai ngày minh họa liên tiếp, dùng cùng múi giờ UTC+07. Bảng dưới ghi rõ sự việc và thời điểm hệ thống nhận biết.

### 8.2. Nhật ký và kết quả theo phạm vi

| Mốc | Sự việc/bằng chứng | Kết quả được phép ghi | Phần còn mở |
| --- | --- | --- | --- |
| D0 08:00 | CH-51 chốt R1; hãng chấp thuận điều kiện và bảng COD | Yêu cầu ba kiện, COD kế hoạch 900.000 | Chưa nhận kiện, chưa có tiền thực thu |
| D0 09:00 | Tại bàn giao, người gửi chỉ trình A và B; hãng xác nhận nhận đủ hai mã trong BG-51 | Đã nhận A và B; COD gắn phần nhận 700.000 | C chưa trình, vẫn do người gửi quản lý theo hồ sơ; không ghi hãng nhận C |
| D0 09:20 | Nhân viên quét A lần nữa ở bước nhập tuyến | Có quan sát mới hoặc bản quét theo công đoạn | Không tăng số kiện thực nhận từ 2 lên 3 |
| D0 14:10 | LG-A-01 giao A, POD-A hợp lệ; khoản thu THU-A là 300.000; thiết bị mất mạng | Sự việc giao/thu đã phát sinh ngoài thực tế | Hệ thống chưa thể chấp nhận nếu chưa nhận đủ bằng chứng |
| D0 14:30 | LG-B-01 không giao được vì người nhận vắng; chưa bàn giao B, chưa thu tiền | Lần giao B thất bại, B tiếp tục do bên giao giữ theo quy trình | B chờ giao lại; C vẫn chưa được nhận vào mạng |
| D0 16:00 | Máy chủ nhận đủ POD-A và THU-A, kiểm hợp lệ | A đã giao; thực thu được chấp nhận 300.000 | Chưa suy ra tiền đã nộp hoặc chuyển cho người gửi |
| D0 16:05 | Thiết bị gửi lại đúng sự kiện/khoản thu A | Ghi nhận gửi lại và trả kết quả đã xử lý | Không tạo thêm 300.000 hoặc lần giao A mới |
| D0 16:10 | Bản cấp phát A xảy ra lúc 13:50 mới đến máy chủ | Bổ sung lịch sử liên quan LG-A-01 | Không kéo A về đang giao sau POD hợp lệ |
| D1 10:00 | LG-B-02 giao B, POD-B hợp lệ; thu THU-B 400.000 | B đã giao, có hai lần giao B với hai kết quả | Tiền thu A+B là 700.000, C chưa phát sinh thu |
| D1 17:00 | Kỳ nộp BK-51 bao gồm đúng THU-A và THU-B; quỹ xác nhận nhận 690.000 | Phải nộp theo hai khoản 700.000; chênh thiếu nộp 10.000 | Mở đối chiếu với bên nộp; chưa có căn cứ gọi là phí hay gian lận |

Tại D0 15:00, một báo cáo chỉ dùng dữ liệu đã nhận và chấp nhận có thể chưa kết luận giao A thành công. Sau D0 16:00, hồi cứu có thể xác nhận sự việc giao xảy ra 14:10. Hai báo cáo khác mốc dữ liệu không nhất thiết mâu thuẫn; cần ghi rõ đang trả lời “đã biết gì tại lúc chốt” hay “sau này xác minh sự việc xảy ra khi nào”.

### 8.3. Hồ sơ đầu ra tại D1 17:10

| Phạm vi | Kết quả hàng hoặc công việc | Kết quả tiền và giới hạn kết luận |
| --- | --- | --- |
| YCG-510 R1 | Dự kiến 3; đã trình và nhận 2; C chưa trình | COD kế hoạch R1 là 900.000; chưa tự sửa thành 700.000 |
| K-51A | Nhận BG-51, giao LG-A-01 theo POD-A | Một khoản THU-A 300.000 được chấp nhận |
| K-51B | Nhận BG-51; LG-B-01 thất bại, LG-B-02 thành công | Một khoản THU-B 400.000 được chấp nhận |
| K-51C | Chưa có bằng chứng hãng nhận | 200.000 chưa thu theo kế hoạch; không phải tiền đã thu rồi bị thiếu nộp |
| VD-51AB | Hai kiện thuộc phạm vi đã giao; lịch sử lần giao giữ riêng | Thực thu 700.000; đối soát kỳ BK-51 còn chênh |
| DH-510 | Chưa thể coi thực hiện đủ toàn bộ yêu cầu gốc; phần của C còn mở | Giao thành công A và B không xóa phần yêu cầu chưa thực hiện |
| BK-51 | Hai khoản thu thuộc kỳ đã được xác định | 700.000 phải nộp − 690.000 thực nhận = 10.000 chưa giải thích |

Không lấy 900.000 trừ 690.000 rồi gọi 210.000 là thiếu nộp. Khoản 200.000 của C chưa từng được thu trong bộ dữ liệu; chỉ 10.000 là chênh giữa khoản đã thu thuộc kỳ và khoản nộp được xác nhận. Cũng chưa biết CH-51 đã được chuyển trả bao nhiêu, vì ví dụ chưa có chứng từ của mốc đó.

### 8.4. Quyết định thiết kế và nhánh phát sinh

1. **Giữ R1 thay vì sửa tổng xuống hai kiện:** cho phép bộ phận lấy hàng tiếp tục hỏi về C và giải thích vì sao kế hoạch khác thực nhận. Khi người gửi điều chỉnh chính thức, tạo bản mới và quan hệ thay thế đúng phạm vi.
2. **Gắn COD theo kiện được phép giao tách:** A thu 300.000, B thu 400.000; không chia 900.000 thành ba phần đều nhau và không gán cả 900.000 lên từng nhãn.
3. **Tách mức xác nhận bên ngoài với nội dung khai:** BG-51 chứng minh hãng nhận hai kiện theo phạm vi kiểm, không là chứng nhận đã kiểm từng món trong B hoặc đủ toàn bộ năm chiếc.
4. **Giữ danh tính lần giao và khoản thu:** gửi lại THU-A không tăng tổng; LG-B-02 là lần thực hiện mới, khác với bản tin gửi lại của LG-B-01.
5. **Tách chênh tiền khỏi kết quả giao:** thiếu nộp 10.000 không làm POD-A/POD-B mất hiệu lực và không được chữa bằng sửa số khách đã trả.

Nhánh độc lập: giả sử sau mốc trên CH-51 yêu cầu bỏ phần C vì khách không còn nhận. Phải kiểm quyền chỉ dẫn, phần hàng, tình trạng chưa tiếp nhận và điều kiện sửa dịch vụ. Nếu được duyệt, R2 ghi giảm riêng hai chiếc B và 200.000 trong kế hoạch tương lai, giữ nguyên R1, BG-51, hai POD và khoản chênh BK-51. Việc này không tạo giao hoàn C vì hãng chưa nhận C, không tạo hoàn 200.000 cho khách vì chưa có thu, và không tự đóng thiếu nộp 10.000 của A+B. Nhánh này là quyết định giả định sau mốc chốt, không cộng vào kết quả gốc khi chưa được duyệt.

## 9. Bộ tiêu chí nghiệm thu cho công đoạn tiếp nhận

Các tiêu chí sau kiểm được bằng hồ sơ và kết quả hiển thị, không chỉ bằng việc biểu mẫu lưu thành công:

| Mã | Dữ kiện kiểm thử | Kết quả phải quan sát được |
| --- | --- | --- |
| TN-01 | Hai dòng có lượng nhưng một dòng thiếu đơn vị | Lưu nháp được nếu thiết kế cho phép; cổng cần đơn vị bị chặn với lỗi đúng dòng |
| TN-02 | Ba dòng danh sách kiện chứa hai lần mã A | Không báo có ba kiện riêng biệt; yêu cầu xử lý trùng mã |
| TN-03 | Kế hoạch ba kiện nhưng thực nhận chỉ A và B | Giữ dự kiến 3/nhận 2/chưa trình 1; không tự nhận C |
| TN-04 | Các phân bổ một dòng vượt lượng yêu cầu | Nêu dòng và chênh; không cho áp dụng bản phân bổ sai |
| TN-05 | Yêu cầu COD rỗng so với COD = 0 đã xác nhận | Hai trường hợp có trạng thái kiểm tra khác nhau |
| TN-06 | Tổng COD phân bổ khác tổng đã chấp thuận | Chặn cổng phát hành chỉ dẫn thu đến khi có căn cứ sửa |
| TN-07 | Giao một phần không được dịch vụ cho phép | Không tự dùng phân bổ để hợp thức hóa giao tách |
| TN-08 | Cùng yêu cầu/bản gửi lại không đổi nội dung | Không sinh thêm lấy hàng, nhận giữ hoặc nghĩa vụ COD |
| TN-09 | Cùng phiên bản nguồn nhưng đổi COD | Mở xung đột, giữ cả dấu vết; không âm thầm áp dụng |
| TN-10 | POD A và bản cấp phát cũ đến đảo thứ tự | Không hạ kết quả giao hợp lệ, không tăng lần giao hoặc thu |
| TN-11 | Thực thu A+B 700.000, thực nộp trong cùng kỳ 690.000 | Chênh 10.000, không cộng 200.000 chưa thu của C vào thiếu nộp |
| TN-12 | Bản giảm COD được duyệt sau khoản đã thu | Lịch sử thu không bị sửa; có việc xử lý tiếp theo đúng phạm vi |

Cần bổ sung nhánh chưa đủ bằng chứng: nếu quỹ chưa xác nhận 690.000 mà chỉ có người nộp tự khai, phải ghi mức xác nhận và chờ đối chiếu. Không được xuất báo cáo “quỹ đã nhận” dựa trên thông báo một phía.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Dùng một trường quantity cho món, kiện và pallet | Đối chiếu có vẻ khớp nhưng đang so các đại lượng khác nhau | Lưu loại đại lượng, đơn vị, cấp bao gói và phạm vi; so cùng cơ sở |
| Quét được vận đơn thì nhận toàn bộ kiện dự kiến | Gán hãng đã giữ kiện chưa từng được bàn giao | Nhận theo tập kiện được bên nhận xác nhận; giữ phần chưa trình/từ chối |
| Sửa số kiện dự kiến xuống bằng thực nhận | Xóa yêu cầu lấy phần còn lại và mất dấu sai lệch | Giữ bản kế hoạch, lưu thực nhận riêng và bản điều chỉnh nếu được duyệt |
| Lấy số món chia đều cho số kiện | Tạo nội dung kiện không có căn cứ, làm sai giao tách và COD | Yêu cầu bản phân bổ hoặc ghi rõ chưa có dữ liệu; không bịa lượng |
| Sao chép COD toàn đơn sang từng nhãn | Nhân nghĩa vụ thu hoặc làm người giao thu sai | Tham chiếu phạm vi thu duy nhất hoặc bảng phân bổ có tổng kiểm |
| Coi COD rỗng là 0 và cho giao | Giao hàng không thu khi số tiền chưa được xác nhận | Phân biệt chưa xác định/không thu/số tiền đã chốt và chặn đúng cổng |
| Báo tiền thiếu bằng kế hoạch trừ tiền nộp | Gộp phần chưa giao/chưa thu vào lỗi nộp tiền | Đối chiếu khoản thu thực tế thuộc cùng kỳ với thực nộp được xác nhận |
| Chọn bản tin đến sau làm bản đúng | Bản cũ làm lùi kế hoạch hoặc POD trùng tạo thu kép | Xét phiên bản, hiệu lực, quan hệ sự kiện và bằng chứng; giữ lịch sử |

## Bài thực hành

### Bài 1 — Dự kiến khác với trình bàn giao

Yêu cầu R1 có bốn kiện dự kiến P1–P4. Người gửi chỉ đưa P1–P3 ra bàn giao. Nhân viên hãng chấp nhận P1 và P2; P3 bị từ chối vì bao bì không đáp ứng điều kiện đã chốt và vẫn do người gửi giữ. P4 chưa có mặt. Dịch vụ cho nhận một phần, chưa có quyết định hủy phần nào.

Hãy lập bảng năm đại lượng: dự kiến, trình bàn giao, chấp nhận, từ chối và chưa trình. Viết thông báo cho điều phối thể hiện rõ phần đã nhận và việc còn mở. Cho biết có được chuyển trạng thái cả yêu cầu thành “hãng đã nhận đủ” không và vì sao.

### Bài 2 — Phân bổ COD và nhận một phần

Đơn có dòng M gồm hai chiếc, giá dùng trong phương án thu là 250.000 đồng/chiếc; dòng N một chiếc, 180.000 đồng. Không có giảm giá, trả trước hay phí trong COD. Q1 chứa một chiếc M; Q2 chứa một chiếc M và một chiếc N. Dịch vụ cho giao theo từng kiện nguyên vẹn. Người gửi xác nhận tổng COD 680.000 nhưng tệp nhập ghi Q1 = 300.000, Q2 = 430.000. Chưa có bản phân bổ nào được duyệt và chưa giao kiện.

Chỉ ra chênh tổng, dữ kiện cần xác nhận trước khi đưa chỉ dẫn cho người giao và một phương án dự thảo có căn cứ từ dữ kiện giá/đóng gói. Sau khi phương án đúng được người có quyền chấp thuận, giả sử chỉ Q1 được nhận vận chuyển và giao thành công. Tính tiền thu theo phạm vi Q1; phân biệt tiền chưa thu của Q2 với thiếu nộp. Không coi phương án dự thảo tự động là chỉ dẫn đã được duyệt.

### Bài 3 — Bản gửi lại, sửa COD và chênh kỳ nộp

Dịch vụ giả định yêu cầu nhân viên phải nhận và xác nhận chỉ dẫn mới trước lúc áp dụng cho lần giao. Phiên bản R1 của một kiện quy định COD 420.000. Tại 10:00, nhân viên đang ngoại tuyến giao kiện theo R1, có POD và thu 420.000. Tại 10:05, người có quyền duyệt R2 giảm COD xuống 400.000; hệ thống chưa nhận thông tin giao lúc 10:00. Tại 11:00, nhận đủ POD và khoản thu R1, kiểm hợp lệ; cùng sự kiện được gửi lại lúc 11:03. Kỳ nộp chỉ gồm khoản thu này; quỹ xác nhận nhận 410.000 lúc 17:00. Không có chứng từ hoàn 20.000 cho khách hoặc khoản khấu trừ được duyệt.

Hãy lập bảng những điều chắc chắn theo chứng cứ: số khoản thu hợp lệ, thực thu, thực nộp và chênh nộp. Viết cách xử lý R2 mà không sửa khoản thu lịch sử. Nêu tối thiểu hai đầu việc cần chủ thể và căn cứ đóng, đồng thời giải thích vì sao không được coi chênh nộp chỉ là 10.000 “phí mặc định”.

### Bài 4 — Tách kế hoạch kiện mà không nhân hàng hoặc COD

Bản R1 của yêu cầu Y-88 có X = 3 chiếc, giá dùng tính COD 120.000 đồng/chiếc, và Y = 2 chiếc, 90.000 đồng/chiếc. Không có phí, giảm giá hoặc trả trước trong COD. K-A chứa 1 X + 2 Y, COD 300.000; K-B chứa 2 X, COD 240.000. Dịch vụ cho giao từng kiện nguyên vẹn, không mở tại cửa người nhận.

Trước bàn giao, người gửi mở K-B để đóng lại thành K-B1 và K-B2, mỗi kiện 1 X và COD 120.000. Tệp đề xuất vẫn giữ K-B, K-B1 và K-B2 cùng hiệu lực. Tại 09:00, người có quyền chốt R2 sau khi xử lý bảng phân bổ: K-A, K-B1, K-B2 là ba kiện hiệu lực; K-B là nguồn đã được thay thế, không còn là kiện để nhận/giao. Lúc 09:10, hãng chấp nhận A và B1; B2 chưa trình. Bản R1 được gửi lại lúc 09:30. Sau đó A có POD hợp lệ, thu đúng 300.000; B1 chưa giao. Kỳ nộp chỉ chứa khoản thu A và quỹ đã xác nhận nhận 295.000. Chưa có khoản thu, hoàn hoặc khấu trừ nào khác.

Hãy lập: (a) bảng lượng/COD của tệp đề xuất sai và bản hiệu lực đã sửa; (b) bảng điều hành gồm dự kiến, thực nhận, chưa trình, COD gắn phần nhận, thực thu, thực nộp và chênh nộp; (c) quyết định với bản R1 đến muộn. Viết hai tiêu chí Given–When–Then: một về nhận mã B đã hết hiệu lực và một về gửi lại khoản thu A. Không tự đổi tổng yêu cầu xuống bằng phần đã nhận.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Phạm vi nhận:** bảng đối chiếu như sau.

   | Đại lượng | Số kiện | Phạm vi |
   | --- | ---: | --- |
   | Dự kiến | 4 | P1–P4 |
   | Trình bàn giao | 3 | P1–P3 |
   | Chấp nhận | 2 | P1, P2 |
   | Từ chối | 1 | P3, do bao bì và vẫn ở người gửi |
   | Chưa trình | 1 | P4 |

   Thông báo mẫu: “Đã nhận P1/P2; P3 chưa được chấp nhận do bao bì, người gửi tiếp tục giữ; P4 chưa trình. Điều phối giữ riêng việc khắc phục P3 và xác nhận lịch trình P4.” Không được ghi hãng nhận đủ vì hai phần còn mở chưa có bằng chứng chấp nhận; cũng không sửa dự kiến từ 4 xuống 2.

2. **Bài 2 — Tổng kiểm và quyền duyệt:** 300.000 + 430.000 = 730.000, vượt tổng 680.000 là 50.000. Theo dữ kiện giá/đóng gói, dự thảo có căn cứ là Q1 = 250.000, Q2 = 250.000 + 180.000 = 430.000. Trước hiệu lực cần xác nhận bản kê Q1/Q2, đơn vị tiền, tổng đã chốt và việc không có phí/giảm/trả trước, chính sách giao từng kiện, người có quyền duyệt phân bổ cùng phiên bản áp dụng. Không tự lấy số tiền khớp tổng làm chỉ dẫn đã được duyệt.

   Sau khi phương án được chấp thuận, Q1 giao thành công theo điều kiện thu thì tiền thu đúng là 250.000; Q2 còn 430.000 chưa thu. Chưa có dữ liệu tiền nộp nên chưa tính được thiếu nộp; không lấy 680.000 làm số nhân viên phải nộp cho lần giao Q1.

3. **Bài 3 — Giữ giao dịch đã xảy ra:** kết quả theo chứng cứ là:

   | Chỉ tiêu | Kết quả |
   | --- | --- |
   | Khoản thu hợp lệ | 1 khoản; lần gửi lại 11:03 không tạo khoản mới |
   | Thực thu | 420.000 theo R1 tại 10:00, được kiểm chấp nhận 11:00 |
   | Thực nộp cùng kỳ | 410.000 do quỹ xác nhận 17:00 |
   | Chênh thiếu nộp | 420.000 − 410.000 = 10.000 |

   R2 duyệt 10:05 không thay việc đã xảy ra trước lúc duyệt; nhân viên cũng chưa nhận/chấp nhận chỉ dẫn đó để thực hiện lần giao. Giữ khoản thu 420.000, kiểm phạm vi R2 và lập xử lý khoản 20.000 nếu có quyết định phù hợp; không tự ghi khách đã được hoàn.

   Chủ hồ sơ yêu cầu/đơn vị có quyền điều chỉnh phải làm rõ R2 còn áp dụng thế nào và đóng việc bằng quyết định cùng chứng từ thực hiện nếu có. Bộ phận đối soát và bên nộp xử lý 10.000 bằng chứng từ nhận/nộp bổ sung hoặc quyết định hợp lệ khác. Hai việc độc lập; không có căn cứ gọi 10.000 là phí hay khấu trừ mặc định, cũng không dùng khoản 20.000 dự kiến để tự cấn chênh nộp.

4. **Bài 4 — Bảo toàn sau tách:** khi giữ cả B và hai đầu ra cùng hiệu lực, tệp đang tính hai chiếc X cũ thêm một lần. Bản sửa phải ngừng dùng B cho công việc tương lai, giữ liên kết B → B1/B2 để truy vết, không xóa lịch sử đóng gói.

   | Bản/cơ sở | X | Y | Kiện hiệu lực để bàn giao | Tổng COD |
   | --- | ---: | ---: | --- | ---: |
   | R1 hợp lệ trước khi tách | 3 chiếc | 2 chiếc | A, B | 540.000 |
   | Tệp đề xuất sai: giữ cả nguồn và đầu ra | 5 chiếc | 2 chiếc | A, B, B1, B2 | 780.000 |
   | R2 đã chấp thuận | 3 chiếc | 2 chiếc | A, B1, B2 | 540.000 |

   Sau các mốc đã nêu, kết quả điều hành là:

   | Chỉ tiêu | Giá trị và căn cứ |
   | --- | --- |
   | Dự kiến theo R2 | 3 kiện, COD kế hoạch 540.000 |
   | Đã nhận | 2 kiện A/B1 theo xác nhận 09:10 |
   | Chưa trình | 1 kiện B2; không gán hãng đã giữ |
   | COD gắn phần nhận | 300.000 + 120.000 = 420.000 |
   | Thực thu được chấp nhận | 300.000, chỉ khoản của A |
   | Thực nộp cùng kỳ | 295.000 được quỹ xác nhận |
   | Chênh nộp | 5.000, cần đối chiếu với bên nộp |
   | COD chưa thu | B1 = 120.000 đã nhận/chưa giao; B2 = 120.000 chưa trình; hai phần này không phải thiếu nộp |

   Bản R1 đến muộn được lưu và liên kết với lịch sử yêu cầu, không thay thế R2 hay kích hoạt lại B. Chủ hồ sơ tiếp nhận kiểm bằng chứng thay thế; điều phối tiếp tục xử lý B2 chưa trình; bộ phận đối soát giao chủ thể và căn cứ đóng cho chênh 5.000. Chưa có chứng từ chuyển trả chủ hàng nên không suy ra tiền họ đã nhận.

   - **Given** R2 đã thay B bằng B1/B2, **When** quét B để nhận theo kế hoạch cũ, **Then** không tăng tập kiện thực nhận; trả lỗi mã nguồn đã hết hiệu lực, giữ bản quét và chuyển người có quyền xác minh. Lý do: một mã lịch sử còn tra được không đồng nghĩa còn là kiện để nhận.
   - **Given** khoản thu A đã được chấp nhận một lần với 300.000, **When** cùng khoản và bằng chứng được gửi lại, **Then** trả kết quả đã xử lý, vẫn một khoản 300.000 và chênh kỳ nộp 5.000; không tăng tiền hoặc số lần giao. Lý do: lần gửi là thông điệp, không phải giao dịch thu mới.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thể lấy tổng số món để suy số kiện khi yêu cầu chưa có bản kê đóng gói?
2. COD bằng 0 đã xác nhận khác COD chưa được cung cấp ở cổng phát hành nhiệm vụ như thế nào?
3. Một vận đơn đã có mã nhãn có đủ chứng minh hãng đã nhận mọi kiện thuộc kế hoạch không?
4. Khi tổng COD phân bổ khớp tổng yêu cầu, còn cần kiểm gì trước khi cho giao từng kiện?
5. Hai lần quét cùng mã kiện có nhất thiết là bản tin trùng phải loại bỏ không?
6. Vì sao thiếu tiền nộp không làm bằng chứng giao hợp lệ tự mất hiệu lực?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Số món bám từng dòng và đơn vị tính; một kiện có thể chứa nhiều món, nhiều dòng, còn một dòng có thể chia nhiều kiện. Phải có dữ kiện đóng gói hoặc ghi rõ chưa xác định, vì phép chia đều tự tạo ra một cấu trúc vật lý chưa được chứng minh.
2. Số 0 đã được người có quyền xác nhận là một chỉ dẫn có nội dung, chẳng hạn không thu theo dịch vụ đã chọn. Rỗng là thiếu dữ kiện; nếu lần giao cần COD thì phải chặn đúng cổng và nêu người làm rõ, không thay bằng 0 để cho giao.
3. Không. Nhãn có thể được phát hành trước bàn giao; cần xác nhận nhận giữ với tập mã kiện, bên giao/nhận và phạm vi kiểm. Kiện chưa trình hoặc bị từ chối vẫn phải được theo dõi riêng dù có chung vận đơn.
4. Cần kiểm quyền cho giao một phần, nội dung và COD của từng phạm vi, nguồn và hiệu lực bản phân bổ, đơn vị tiền, phí/giảm giá/trả trước, đồng thời việc chỉ dẫn đã tới bên thực hiện. Tổng khớp chỉ là một kiểm tra số học, chưa chứng minh mỗi phần được phép thu đúng như vậy.
5. Không. Cùng kiện có thể được quét ở nhiều công đoạn hợp lệ; gửi lại cùng sự kiện chỉ là một khả năng. Phải xét mã sự kiện, bước nghiệp vụ, nơi/người/thời điểm và bằng chứng bàn giao; ngăn tính kép kết quả mà vẫn giữ những quan sát thật khác nhau.
6. POD xác nhận phần hàng và kết quả giao trong phạm vi của nó, còn bảng kê/quỹ xác nhận mốc tiền khác. Nếu POD không bị chứng cứ mới bác bỏ, chênh nộp phải có hồ sơ, người xử lý và quyết định riêng; đảo giao để làm khớp tiền sẽ làm sai cả lịch sử hàng lẫn tiền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng hàng có định danh, lượng và đơn vị đủ rõ cho cổng đang xét; mọi quy đổi có căn cứ.
- [ ] Nguồn kê khai và mức kiểm thực tế được hiển thị riêng; nhận kiện niêm phong không tự thành kiểm đủ món.
- [ ] Danh sách mã kiện hiệu lực được đếm theo đơn vị riêng biệt, không đếm số dòng hoặc số lượt quét.
- [ ] Dự kiến, trình bàn giao, chấp nhận, từ chối/chờ và chưa trình có phạm vi đối chiếu cùng phiên bản.
- [ ] Bảng phân bổ bảo toàn lượng của từng dòng; nguồn đã tách/thay không bị tính cùng đầu ra cho công việc mới.
- [ ] COD có số tiền, tiền tệ, phạm vi, điều kiện giao một phần và thẩm quyền chốt; giá trị rỗng không bị coi là 0.
- [ ] Tổng COD và phân bổ khớp có căn cứ; không ghi tổng yêu cầu lên mỗi nhãn hoặc tự chia đều khi chưa được duyệt.
- [ ] Bản gửi lại, xung đột cùng phiên bản và bản cũ đến muộn có kết quả rõ ràng, không tạo thêm hàng, nhận giữ hoặc khoản thu.
- [ ] Chỉ dẫn sửa sau phân công có hiệu lực và xác nhận đến bên thực hiện; khoản đã thu giữ lịch sử cùng việc điều chỉnh riêng.
- [ ] Đối soát chỉ dùng khoản thu thuộc cùng kỳ và tiền nộp có xác nhận; COD chưa thu, tiền thiếu nộp và tiền chuyển trả không bị nhập làm một.

## 10. Ghi nhớ khi chốt yêu cầu tiếp nhận

Hồ sơ dùng được phải giữ đồng thời bốn câu trả lời: **khách đã khai gì, hai bên đã chấp thuận bản nào, hãng đã nhận phần vật lý nào và đã có khoản tiền thực tế nào**. Danh sách hàng, cấu trúc kiện và COD phải khớp trong từng phạm vi nhưng không được dùng làm bằng chứng thay nhau.

Khi gặp sai lệch, trước tiên xác định đang thiếu dữ liệu, thiếu kiện thực nhận, thiếu bằng chứng giao hay thiếu tiền đã thu trong kỳ. Giữ bản gốc, ghi quyết định sửa đúng phạm vi và giao người xử lý phần còn mở. Cách đó ngăn một thao tác “sửa cho khớp” ở đầu vào che mất trách nhiệm ở kho, tại lần giao hoặc trong đối soát COD.

## Tài liệu tham khảo

- [GS1 — What is a Logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-): tra cứu khái niệm đơn vị logistics và liên kết định danh vật lý với thông tin giao dịch. Các mã K/P/Q trong bài là mã học tập, không được tuyên bố là SSCC hợp chuẩn.
- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): tham khảo mô hình dữ liệu sự kiện và các lớp thời điểm, đối tượng, bối cảnh khi thiết kế dấu vết nhận/giao. Bài học không yêu cầu triển khai EPCIS và không suy ra chính sách COD từ chuẩn này.
- [UPS WorldShip — Shipment, Package, and Pallet Options](https://www.ups.com/worldshiphelp/WSA/ENU/AppHelp/mergedProjects/CORE/Codes/Shipment_and_Package_Options.htm): tham khảo mô tả tùy chọn Collect on Delivery và dữ liệu khoản thu trong một sản phẩm cụ thể. Điều kiện từng thị trường phải được tra cứu riêng; số tiền, quy tắc giao tách và đối soát trong bài là giả định của tình huống.
