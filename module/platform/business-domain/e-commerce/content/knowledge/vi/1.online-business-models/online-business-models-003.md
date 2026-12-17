# Phân biệt hàng sở hữu, hàng ký gửi và hàng bán theo đặt trước

> Trọng tâm bài học là phân biệt quan hệ sở hữu nguồn hàng với cách nhận đơn trước khi hàng sẵn sàng. Nguyên tắc cốt lõi là mỗi dòng đơn phải nối được tới đúng nguồn hoặc đợt cung ứng, quyền dùng ưu đãi, lượng được giữ và tiền thực sự đã thu để không hứa giao quá khả năng hoặc hoàn sai cho khách.

## Mục tiêu học tập

- Phân loại một giao dịch theo ba trục: quan hệ nguồn hàng, cách đáp ứng và trách nhiệm thực hiện; biểu diễn được trường hợp ký gửi đồng thời đặt trước.
- Xác định tài nguyên cần giữ cho từng dòng đơn và tính lượng còn được nhận mới mà không trừ phân bổ hai lần.
- Tính giá sau ưu đãi, số thu từng đợt và số hoàn của phần đơn bị hủy hoặc được chấp nhận trả.
- Thiết kế kết quả nghiệp vụ khi hai khách tranh phần hàng cuối, khách gửi lại yêu cầu hoặc nguồn đặt trước không thể cung ứng.
- Viết tiêu chí nghiệm thu tách biệt trạng thái nguồn hàng, thanh toán và đáp ứng để kiểm chứng cam kết với khách.

Hàng đang nằm trong kho chưa chắc thuộc sở hữu của đơn vị bán. Ngược lại, hàng chưa về kho vẫn có thể được nhận đặt trước nếu đã có hạn mức cung ứng và cam kết rõ ràng với khách. Phân biệt ba trường hợp này giúp thiết kế đúng giá phải trả, quyền hưởng ưu đãi, giữ hàng, xử lý thiếu hàng và hoàn tiền ở từng dòng đơn.

Các số liệu và chính sách dưới đây là giả định cho việc phân tích nghiệp vụ, không phải quy định kế toán hay pháp lý áp dụng chung. Quyền sở hữu thực tế, thời điểm chuyển quyền, trách nhiệm với khách và cách thanh toán cho đối tác phải được xác định từ thỏa thuận của mô hình đang phân tích.

## 1. Ba khái niệm không nằm trên cùng một trục

### 1.1. Hàng sở hữu

Trong phạm vi bài học, **hàng sở hữu** là hàng mà đơn vị bán đã mua và có quyền sở hữu theo thỏa thuận áp dụng. Đơn vị bán quyết định bán hàng trong phạm vi quyền của mình và thường chịu rủi ro thương mại đối với lượng đã mua, chẳng hạn bán chậm hoặc phải giảm giá.

Hàng sở hữu có thể ở kho của đơn vị bán, kho thuê hoặc một địa điểm khác. Chỉ nhãn “sở hữu” không chứng minh rằng hàng đang có thể giao ngay: hàng có thể đang vận chuyển, hỏng, bị giữ cho đơn khác hoặc chưa đủ điều kiện bán.

### 1.2. Hàng ký gửi

**Hàng ký gửi** là hàng được một bên giao cho bên khác bán theo thỏa thuận ký gửi. Trong giả định dùng ở bài này, bên giao ký gửi còn sở hữu hàng cho tới một sự kiện chuyển quyền được thỏa thuận; bên nhận ký gửi quản lý việc bán và đối soát với bên giao.

Điểm cần phân tích không chỉ là “ai có hàng”, mà còn là:

- Bên nào được phép niêm yết và thay đổi giá?
- Bên nào tài trợ ưu đãi và chịu phần giảm giá?
- Hàng nào đã được giao hoặc xác nhận cấp riêng cho kênh bán này?
- Sự kiện nào tạo khoản phải thanh toán cho bên giao ký gửi?
- Khi khách hủy hoặc trả hàng, hàng và khoản đối soát được đảo như thế nào?

Không suy ra rằng bên nhận ký gửi chỉ thu hoa hồng, hay tiền thu từ khách luôn là doanh thu của bên nhận. Cấu trúc giá, phí và nghĩa vụ phụ thuộc mô hình đã chốt. Ở cấp nghiệp vụ, trước hết phải ghi được tiền khách trả, tiền đã hoàn và nghĩa vụ đối tác riêng biệt.

### 1.3. Hàng bán theo đặt trước

**Bán theo đặt trước** mô tả cách nhận nhu cầu trước thời điểm hàng sẵn sàng cung ứng theo cam kết. Đơn vị bán có thể nhận tiền toàn bộ, nhận một phần hoặc chưa nhận tiền, tùy chính sách đã công bố và được khách chấp nhận.

Đặt trước không tự nói lên quyền sở hữu. Một mặt hàng đặt trước có thể là:

- Hàng đơn vị bán đã mua nhưng còn đang trên đường về.
- Hàng sẽ mua theo số lượng đơn được xác nhận.
- Hàng thuộc chương trình ký gửi, sẽ được đối tác cấp trong đợt phát hành.

Vì vậy, không nên thiết kế một trường duy nhất có ba giá trị loại trừ nhau `OWNED`, `CONSIGNED`, `PREORDER`. Cách đó không biểu diễn được trường hợp **ký gửi và đặt trước đồng thời**.

### 1.4. Bảng phân biệt phục vụ quyết định nghiệp vụ

| Câu hỏi | Hàng sở hữu | Hàng ký gửi | Hàng bán theo đặt trước |
|---|---|---|---|
| Thông tin chính được mô tả | Nguồn quyền sở hữu | Quan hệ giao hàng để bán | Cách nhận đơn trước khi hàng sẵn sàng |
| Có chắc giao được ngay không? | Không; phải kiểm tra trạng thái hàng | Không; phải kiểm tra lượng được phép bán | Không; phải có lịch và điều kiện cung ứng |
| Nguồn hạn mức để nhận đơn | Lượng đủ điều kiện bán hoặc nguồn cung đã xác nhận | Lượng ký gửi đã nhận hoặc được cấp riêng có xác nhận | Hạn mức đợt đặt trước đã phê duyệt |
| Có thể áp dụng ưu đãi không? | Theo chính sách và nguồn tài trợ | Phải phù hợp quyền giảm giá và đối soát | Theo chính sách của chương trình đặt trước |
| Khi hủy đơn cần xử lý gì? | Giải phóng phần giữ/đã phân bổ, xử lý tiền | Thêm việc điều chỉnh nghĩa vụ đối tác nếu đã phát sinh | Trả hạn mức nếu còn được nhận đơn, xử lý tiền đã thu và phần chưa thu |
| Khi khách trả hàng có bán lại ngay không? | Chỉ sau kiểm nhận và xác định đủ điều kiện bán | Thêm điều kiện tiếp nhận lại theo thỏa thuận ký gửi | Không tự động mở lại đợt đặt trước đã đóng |

## 2. Tách ba trục khi mô tả sản phẩm và dòng đơn

Một bộ thông tin phân tích tối thiểu nên tách:

1. **Quan hệ nguồn hàng:** sở hữu hay ký gửi; gắn đối tác, lô hàng và thỏa thuận nếu có.
2. **Cách đáp ứng:** giao từ lượng sẵn sàng hay đặt trước theo đợt cung ứng.
3. **Trách nhiệm thực hiện:** bên chốt cam kết với khách, bên thu tiền và bên tổ chức giao, nhận trả.

Việc tách trục không có nghĩa mọi dữ liệu đều phải là trường trực tiếp trên sản phẩm. Một sản phẩm có thể được cấp từ nhiều lô; chính sách có thể thuộc chương trình bán; dòng đơn phải lưu được lựa chọn đã áp dụng cho giao dịch đó.

Ví dụ cùng mã tai nghe `HP-01` có 4 chiếc sở hữu và 3 chiếc ký gửi. Khách mua 5 chiếc không đồng nghĩa 5 chiếc đều là hàng ký gửi hay sở hữu. Nếu quy tắc ưu tiên lấy từ lô sở hữu trước, dòng đơn có thể có hai phần phân bổ: 4 chiếc từ lô sở hữu, 1 chiếc từ lô ký gửi. Nếu điều kiện giá hoặc đổi trả khác nhau, cần tách dòng bán hoặc thể hiện riêng các phần để khách thấy đúng điều kiện. Không gắn một nhãn duy nhất lên mã sản phẩm rồi làm mất nguồn gốc phân bổ.

Các thuật ngữ sau cũng không thay thế cho nhau:

- **Sàn nhiều nhà bán** mô tả cách tổ chức bên bán và giao dịch; không mặc nhiên là ký gửi.
- **Giao thẳng từ đối tác** mô tả cách thực hiện giao hàng; không đủ để kết luận ai sở hữu hàng.
- **Đặt trước** không phải là cho phép tồn kho âm vô hạn.
- **Nhận tiền trước** không tự biến hàng thành sẵn sàng giao hoặc biến một yêu cầu thành đơn đã xác nhận.

## 3. Thông tin cần giữ từ giỏ hàng sang dòng đơn

Giỏ hàng thường là bản dự tính có thể thay đổi. Tại điểm chốt, phải kiểm tra lại giá, ưu đãi, nguồn cung và điều kiện đặt trước, rồi lưu phiên bản đã được khách chấp nhận. Không âm thầm đổi mô hình nguồn hàng để giữ đơn nếu việc đổi đó làm khác thời hạn giao, điều kiện hủy hoặc quyền lợi khách.

| Nhóm thông tin | Dữ liệu cần phân tích | Lý do cần giữ ở cấp dòng/phần phân bổ |
|---|---|---|
| Định danh | Mã dòng, SKU/biến thể, số lượng | Đối chiếu đúng phần hàng được giữ, giao, hủy hoặc trả |
| Nguồn cung | Loại nguồn, lô/đối tác, mã phân bổ | Phân biệt tồn sở hữu với lượng ký gửi được cấp |
| Đặt trước | Đợt, hạn mức, khoảng giao dự kiến, điều kiện xác nhận | Tránh dùng một ngày dự kiến chung cho mọi mặt hàng |
| Giá | Đơn giá đã chốt, thành tiền trước giảm | Không lấy giá niêm yết hiện tại để tính lại giao dịch cũ |
| Ưu đãi | Quy tắc, điều kiện, mức phân bổ vào dòng, bên tài trợ | Tính số phải trả và hoàn tiền đúng phần quyền lợi đã dùng |
| Tiền | Số phải trả cuối cùng, số phải thu ở mỗi đợt, số đã thu phân bổ, số đã hoàn | Phân biệt đặt cọc, thanh toán tiếp và hoàn tiền |
| Cam kết | Phiên bản chính sách, sự chấp thuận của khách, sự kiện chốt | Có bằng chứng khi thay đổi ngày giao hoặc hủy |
| Thực hiện | Lượng giữ tạm, đã cam kết, đã giao, đã hủy, đã nhận trả | Không dùng một trạng thái đơn chung thay cho tiến độ từng dòng |

Phí vận chuyển có thể thuộc nhóm giao thay vì từng dòng sản phẩm. Dù chọn cách nào, phải có quy tắc rõ cho việc giữ, giảm hoặc hoàn phí khi một phần đơn bị hủy. Không hoàn tiền hàng theo giá sau giảm rồi vô tình hoàn lại toàn bộ mã giảm giá của cả đơn lần nữa.

## 4. Giữ chỗ phải dựa vào đúng tài nguyên

### 4.1. Hàng sẵn sàng: giữ lượng có thể bán

Giả sử hệ thống đang quản lý tổng lượng hàng đạt điều kiện bán tại một nguồn, bao gồm cả lượng đang được giữ hoặc đã cam kết nhưng chưa xuất. Khi đó:

```text
Lượng còn được nhận giữ mới
= Tổng lượng đạt điều kiện bán đang có
- Lượng đang giữ tạm còn hiệu lực
- Lượng đã cam kết cho đơn nhưng chưa xuất
- Lượng dự phòng không bán
```

Bốn đại lượng phải cùng phạm vi nguồn/lô/địa điểm và cùng thời điểm. Nếu hệ thống tồn kho đã cung cấp sẵn “lượng khả dụng sau phân bổ”, không trừ giữ chỗ lần thứ hai.

Với hàng ký gửi, chỉ đưa vào lượng được nhận giữ mới phần mà kênh này thực sự được phép phân bổ. Một số lượng do đối tác thông báo chung cho nhiều kênh không phải bảo đảm cấp riêng cho đơn của mình.

### 4.2. Đặt trước: giữ hạn mức cung ứng

Hạn mức đặt trước có thể quản lý theo đợt, biến thể hoặc suất cấp. Đây không phải tồn vật lý đã có trong kho.

```text
Suất đặt trước còn nhận mới
= Hạn mức đợt được duyệt
- Suất giữ tạm còn hiệu lực
- Suất đã cam kết chưa được trả lại hạn mức theo chính sách
```

Các suất đã giao vẫn là phần đã sử dụng của đợt, không tự được trả lại hạn mức chỉ vì nghĩa vụ giao đã hoàn tất. Chỉ sự kiện hủy hoặc điều chỉnh được chính sách cho phép mới trả suất về phần được nhận mới; tổng hạn mức của một đợt không phải vòng quay tồn kho.

Khi hàng về, cần liên kết lượng nhận thực tế với các cam kết đặt trước và chuyển trạng thái có kiểm soát. Không vừa giữ suất đặt trước vừa tự nhận thêm một cam kết tồn kho độc lập khiến một khách bị tính hai lần vào năng lực cung ứng. Nếu đợt đã đóng, việc hủy một đơn không nhất thiết mở lại suất cho khách mới; đó là một quyết định chính sách riêng.

### 4.3. Chống bán vượt và gửi lại yêu cầu

Khi chỉ còn một chiếc ký gửi được cấp cho kênh bán, hai khách cùng đặt không được cùng nhận xác nhận thành công cho chiếc đó. Kiểm tra và ghi nhận giữ chỗ phải là một quyết định nhất quán tại nguồn quản lý số lượng; màn hình còn hàng chỉ là thông tin tại thời điểm xem.

Một lần gửi lại yêu cầu chốt giỏ cũng không được tạo thêm giữ chỗ, thêm suất đặt trước hay thêm yêu cầu thu tiền. Cần định danh ý định giao dịch và lưu kết quả để trả lại khi yêu cầu trùng được gửi lại. Nếu cùng định danh nhưng khách đổi số lượng hoặc nội dung giỏ, hệ thống phải nhận diện khác biệt, không trả kết quả cũ như thể cùng một giao dịch.

Nếu đơn trộn hàng sẵn sàng và đặt trước, phải chọn rõ cách xử lý khi chỉ giữ được một phần:

- Chỉ xác nhận toàn bộ khi mọi phần cần thiết đều được giữ thành công; hoặc
- Cho khách xác nhận phần khả dụng và chấp nhận việc tách/hủy phần còn lại.

Không tự đổi từ phương án toàn bộ sang phương án một phần sau khi khách đã thanh toán.

## 5. Ví dụ hoàn chỉnh: một giỏ có ba kiểu đáp ứng

### 5.1. Chính sách và dữ kiện

Cửa hàng minh họa bán ba mặt hàng. Tất cả giá dưới đây là giá khách phải trả trước ưu đãi trong mô hình giả định; không tách thêm thuế. Mỗi mặt hàng được mua 1 đơn vị.

| Dòng | Hàng | Nguồn và cách đáp ứng | Giá trước giảm | Năng lực trước giao dịch |
|---|---|---|---:|---|
| L1 | Bình giữ nhiệt A | Sở hữu, sẵn sàng giao | 300.000 đồng | 2 chiếc khả dụng |
| L2 | Đèn bàn B | Ký gửi, sẵn sàng giao | 400.000 đồng | 3 chiếc được cấp riêng, khả dụng |
| L3 | Tai nghe C | Sẽ mua theo đợt, bán đặt trước | 500.000 đồng | 5 suất khả dụng |

Chính sách của giao dịch này:

- Giảm 10% cho L1 và L2; L3 không đủ điều kiện. Đối tác ký gửi đã chấp thuận giảm giá cho B theo chương trình; nghĩa vụ đối tác được đối soát theo thỏa thuận riêng.
- Ưu đãi được chốt vào từng dòng. Hủy một dòng không thu hồi ưu đãi của các dòng còn lại trong ví dụ này.
- L1 và L2 giao chung, phí nhóm giao là 30.000 đồng. Nếu còn L1 được giao, phí này giữ nguyên. Phí giao L3 riêng là 20.000 đồng.
- L1, L2 và phí nhóm giao của chúng được thu toàn bộ ngay. L3 thu trước 40% tiền hàng, phần tiền hàng còn lại và phí giao L3 chỉ thu khi đến bước xác nhận giao L3.
- Nếu không thể cung ứng C, cửa hàng hoàn toàn bộ tiền hàng C đã thu, xóa yêu cầu thu phần còn lại và không thu phí giao C. Đây là chính sách giả định đã được khách chấp nhận, không phải kết luận về mọi chương trình đặt trước.

### 5.2. Chốt giá và nghĩa vụ thanh toán

| Khoản | Trước giảm | Giảm được phân bổ | Phải trả cả vòng đời nếu thực hiện đủ | Thu ban đầu | Còn thu |
|---|---:|---:|---:|---:|---:|
| L1 | 300.000 | 30.000 | 270.000 | 270.000 | 0 |
| L2 | 400.000 | 40.000 | 360.000 | 360.000 | 0 |
| L3 | 500.000 | 0 | 500.000 | 200.000 | 300.000 |
| Giao L1 và L2 | 30.000 | 0 | 30.000 | 30.000 | 0 |
| Giao L3 | 20.000 | 0 | 20.000 | 0 | 20.000 |
| **Tổng** | **1.250.000** | **70.000** | **1.180.000** | **860.000** | **320.000** |

Kiểm tra phép tính: `270.000 + 360.000 + 500.000 + 30.000 + 20.000 = 1.180.000`; `860.000 + 320.000 = 1.180.000`. Khoản 200.000 đồng của C là một phần trong giá 500.000 đồng, không cộng thêm vào giá.

Trước khi xác nhận đơn, hệ thống giữ 1 chiếc A, 1 chiếc B thuộc nguồn ký gửi đã cấp và 1 suất C. Theo giả định không có giao dịch khác, năng lực còn nhận giữ mới lần lượt là 1 chiếc A, 2 chiếc B và 4 suất C. Sau khi nhận kết quả thu tiền ban đầu thành công và hoàn tất điều kiện chốt, các phần giữ được chuyển thành cam kết cho chính đơn này, không trừ thêm số lượng lần nữa.

### 5.3. Phân tích quyết định thiết kế

**Tách nguồn hàng khỏi cách đáp ứng.** C được biểu diễn là dòng đặt trước có đợt cung ứng; không giả lập bằng cách cho tồn kho của C âm. Nếu một đợt C khác là ký gửi, vẫn có thể biểu diễn mà không đổi định nghĩa đặt trước.

**Chốt quyền dùng ưu đãi ở cấp dòng.** B chỉ được giảm vì chương trình cho phép và đã có nguồn tài trợ được xác định. Tiền khách trả B là 360.000 đồng, không thể lấy giá trước giảm 400.000 đồng để tính hoàn tiền. Phần nghĩa vụ với bên giao ký gửi có thể khác, nên không dùng nó thay cho số hoàn khách.

**Tách ba loại cam kết.** Giữ hàng/suất, thu tiền và hẹn giao là các sự kiện khác nhau. Thu được 200.000 đồng cho C không chứng minh có hàng vật lý để giao ngay; vẫn phải theo dõi đợt cung ứng và cam kết đã nhận với khách.

**Giữ giá và chính sách giao dịch.** Nếu đơn giá C trên trang sản phẩm đổi sau khi đơn đã chốt, không tự tăng số còn thu của đơn cũ. Mọi thay đổi có ảnh hưởng tới quyền lợi phải đi qua quy tắc thay đổi cam kết và sự chấp thuận cần thiết.

### 5.4. Nhánh ngoại lệ: hủy hàng ký gửi và không cung ứng được hàng đặt trước

Giả sử 860.000 đồng ban đầu đã được thu thành công. Trước khi giao, khách hủy L2; A vẫn giao theo kế hoạch. Sau đó đợt C không thể cung ứng. Trong nhánh này chưa có khoản thu thứ hai.

| Sự kiện | Tác động số lượng | Tác động tiền khách | Tác động khác |
|---|---|---|---|
| Hủy L2 trước giao | Giải phóng 1 chiếc B khỏi cam kết của đơn | Hoàn 360.000 đồng | Giữ phí giao chung 30.000 đồng vì A vẫn giao; đảo khoản đối tác nếu nó đã phát sinh theo thỏa thuận |
| Xác nhận không cung ứng được L3 | Kết thúc cam kết 1 suất C; đợt không cung ứng được nên không mở bán lại suất này | Hoàn 200.000 đồng đã thu cho C | Xóa 300.000 đồng tiền hàng chưa thu và 20.000 đồng phí giao chưa thu |
| Hoàn tất giao L1 | Xuất đúng 1 chiếc A đã cam kết | Không thu thêm trong nhánh này | A hoàn tất nghĩa vụ giao, không bị hủy cùng hai dòng kia |

Tổng hoàn cho khách là `360.000 + 200.000 = 560.000 đồng`. Số tiền giữ lại sau hai lần hoàn thành công là `860.000 − 560.000 = 300.000 đồng`, đúng bằng tiền A sau giảm 270.000 đồng và phí giao A còn áp dụng 30.000 đồng. Không hoàn 500.000 đồng cho C vì mới thu 200.000 đồng. Không ghi 320.000 đồng chưa thu là khoản đã hoàn; đó là phần yêu cầu thanh toán bị hủy.

Nếu thông báo hoàn tiền được gửi lại, hệ thống nhận diện chính giao dịch hoàn cũ và không hoàn lần hai. Nếu hoàn đang chờ kết quả, phải hiển thị “đang xử lý hoàn”, chưa coi là tiền đã đến khách. Trạng thái giao A, xử lý L2 và hoàn C phải theo dõi độc lập.

## 6. Sự kiện nghiệp vụ cần theo dõi

Sơ đồ sau mô tả luồng khái quát của một dòng, không phải quy định rằng mọi mô hình phải có đúng các tên trạng thái này:

```mermaid
flowchart TD
    A["Khách yêu cầu chốt dòng"] --> B["Kiểm tra giá, ưu đãi và nguồn cung"]
    B --> C{"Sẵn sàng hay đặt trước?"}
    C -->|Sẵn sàng| D["Giữ lượng từ nguồn được phép bán"]
    C -->|Đặt trước| E["Giữ suất theo đợt và điều kiện đã chấp nhận"]
    D --> F["Xác nhận cam kết và lịch thu tiền"]
    E --> F
    F --> G{"Nguồn hàng đáp ứng cam kết?"}
    G -->|Có| H["Hoàn tất điều kiện giao và giao hàng"]
    G -->|Không| I["Xử lý thay đổi hoặc hủy theo chính sách"]
    H --> J["Xác nhận hoàn tất hoặc tiếp nhận yêu cầu trả"]
    I --> K["Giải phóng đúng tài nguyên và xử lý tiền"]
    J -->|Phát sinh trả hàng| L["Kiểm nhận hàng trả trước khi quyết định khả dụng"]
```

Cần tách tối thiểu ba chiều trạng thái:

- **Đáp ứng dòng:** đang giữ, đã cam kết, đang chờ nguồn, đã giao, đã hủy hoặc đã nhận trả; nếu giao một phần thì có số lượng cho từng phần.
- **Thanh toán:** chưa thu, đã thu một phần, đã thu đủ, đang hoàn hoặc đã hoàn; gắn với số tiền và giao dịch cụ thể.
- **Nguồn và đối tác:** cấp hàng, giao nhận ký gửi, chấp nhận điều chỉnh, đối soát; không mặc định cập nhật cùng lúc với trạng thái của khách.

Một dòng có thể đã hủy nhưng tiền hoàn còn chờ. Một đơn trộn nguồn có thể đã giao A trong khi C còn chờ nguồn. Không dùng duy nhất nhãn “đơn hoàn tất” để xóa các nghĩa vụ chưa kết thúc.

## 7. Các trường hợp biên làm thay đổi quyền lợi

### 7.1. Hết hạn giữ trước khi thanh toán về

Nếu giữ hàng đã hết hạn và chiếc cuối cùng đã được cam kết cho khách khác, một thông báo thanh toán đến muộn không được tự chuyển đơn đầu thành đã xác nhận. Cần theo chính sách đã thiết kế: kiểm tra lại khả năng cấp, thông báo tình trạng và xử lý khoản tiền đã thu. Không tạo lượng hàng giả để làm khớp trạng thái thanh toán.

### 7.2. Đối tác báo cùng một lượng ký gửi cho nhiều kênh

Nếu cửa hàng chỉ có quyền yêu cầu đối tác xác nhận sau khi khách đặt, trạng thái phù hợp có thể là chờ xác nhận nguồn, không phải đã có hàng chắc chắn. Cần quy định thời hạn phản hồi, mốc được phép thu tiền hoặc xử lý khi từ chối, và thông tin cho khách. Chỉ đưa lượng có bảo đảm phân bổ vào hạn mức bán chắc chắn.

### 7.3. Khách trả một phần hàng đã giao

Giả sử một dòng mua 2 chiếc cùng điều kiện, đơn giá 400.000 đồng, giảm cố định theo dòng 80.000 đồng và đã thanh toán đủ. Nếu chính sách phân bổ đều, giá sau giảm của mỗi chiếc là `(800.000 − 80.000) / 2 = 360.000 đồng`. Khi 1 chiếc được chấp nhận trả toàn bộ tiền hàng theo chính sách này, hoàn 360.000 đồng, không hoàn 400.000 đồng và cũng không hoàn toàn bộ 720.000 đồng của dòng.

Hàng nhận trả không tự tăng khả dụng bán. Cần kiểm nhận tình trạng, xác định thuộc lô nào và có được bán lại hay trả cho bên giao ký gửi. Việc đảo nghĩa vụ đối tác là dòng xử lý riêng; không trì hoãn hoặc thay đổi quyền hoàn khách chỉ vì thao tác đối soát nội bộ chưa xong, trừ khi chính sách áp dụng đã xác định khác và hợp lệ cho giao dịch.

### 7.4. Đặt trước bị trễ, nhưng khách vẫn muốn mua

Giữ nguyên đơn vô thời hạn không phải là xử lý hoàn chỉnh. Phải xác định ai đề xuất lịch mới, điều kiện cần khách chấp thuận, thời hạn phản hồi và phương án nếu khách không chấp nhận. Khách đồng ý lịch mới cần có phiên bản cam kết mới; không sửa lịch cũ rồi làm mất lịch sử đã hứa.

## 8. Tiêu chí nghiệm thu mẫu

| Mã | Given — Điều kiện | When — Sự kiện | Then — Kết quả cần kiểm chứng |
|---|---|---|---|
| AC-01 | B có đúng 1 chiếc ký gửi được cấp riêng, chưa giữ cho ai | Hai khách cùng yêu cầu giữ chiếc đó | Chỉ một yêu cầu nhận được giữ thành công; yêu cầu còn lại không được xác nhận có hàng |
| AC-02 | Một yêu cầu chốt giỏ đã thành công, có giữ hàng và lịch thu tiền | Khách gửi lại cùng định danh và cùng nội dung | Trả lại kết quả giao dịch cũ; không tạo đơn, giữ hàng hoặc yêu cầu thu tiền mới |
| AC-03 | Giỏ có L1, L2, L3 và chính sách ở mục 5 | Khách chốt đủ điều kiện | Tổng vòng đời là 1.180.000 đồng, thu ban đầu 860.000 đồng, còn thu 320.000 đồng; L3 không được hưởng giảm 10% |
| AC-04 | L2 đã thu 360.000 đồng, chưa giao; A vẫn được giao | L2 được hủy theo nhánh mẫu | Hoàn đúng 360.000 đồng, giữ phí nhóm 30.000 đồng và xử lý giải phóng đúng nguồn ký gửi |
| AC-05 | L3 mới thu 200.000 đồng, đợt cung ứng bị hủy | Xác nhận không thể cung ứng C | Hoàn 200.000 đồng; xóa yêu cầu thu 320.000 đồng còn lại, không ghi chúng là tiền đã hoàn và không mở lại suất của đợt bị hủy |
| AC-06 | Yêu cầu hoàn L2 đã có mã giao dịch, đang xử lý | Cùng yêu cầu được gửi lại hoặc thông báo kết quả bị lặp | Không phát sinh khoản hoàn thứ hai; ghi nhận kết quả vào cùng giao dịch |
| AC-07 | Một chiếc ký gửi đã giao được nhận trả, chưa kiểm nhận | Kho tiếp nhận kiện trả | Ghi nhận hàng chờ kiểm, chưa tự tăng lượng bán được; giữ liên kết tới nguồn ký gửi |
| AC-08 | L3 đã chốt giá và lịch, sau đó lịch giao cần thay đổi | Đơn vị bán đề xuất lịch mới | Không ghi đè cam kết cũ; lưu đề xuất, phản hồi khách và phương án xử lý theo chính sách |

Các tiêu chí này cần được cụ thể hóa bằng chính sách thực tế của mô hình. Đặc biệt, không sao chép quy tắc giữ phí, hoàn tiền hay đổi lịch của ví dụ sang mọi ngành hàng mà không xác nhận phạm vi.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng một trường có ba giá trị `OWNED`, `CONSIGNED`, `PREORDER` và bắt buộc chọn một | Gộp hai trục khác nhau nên không biểu diễn được hàng ký gửi đang nhận đặt trước; mất thông tin đối tác hoặc lịch cung ứng | Tách quan hệ nguồn và cách đáp ứng. Ví dụ đúng: nguồn `CONSIGNED`, đáp ứng `PREORDER`, kèm đối tác và mã đợt; xác định riêng bên chịu trách nhiệm với khách |
| Coi 10 chiếc đối tác thông báo là 10 chiếc cấp riêng cho cửa hàng | Nhầm tồn chung với quyền phân bổ; nhiều kênh có thể cùng hứa bán một lượng hàng | Lưu phạm vi cấp và bằng chứng xác nhận. Nếu chỉ 2 chiếc được cấp riêng thì chỉ 2 chiếc thuộc hạn mức chắc chắn; phần còn lại chờ đối tác xác nhận, không tự nhận cam kết giao |
| Trừ 1 chiếc khi giữ tạm, rồi trừ thêm 1 chiếc khi xác nhận chính đơn đó | Đồng nhất chuyển trạng thái với tiêu thụ tài nguyên lần mới, làm thiếu khả dụng giả | Chuyển cùng mã phân bổ từ giữ tạm sang cam kết, không tạo phân bổ thứ hai. Từ 3 chiếc ban đầu, giữ 1 rồi chốt vẫn chỉ sử dụng 1, còn nhận mới 2 nếu không có sự kiện khác |
| Hủy hàng đặt trước mới thu 200.000 đồng nhưng hoàn theo giá đầy đủ 500.000 đồng | Nhầm tiền chưa thu với tiền đã nhận; làm khách nhận vượt khoản đã trả | Tách số đã thu, số đã hoàn và yêu cầu thu còn lại. Với nhánh L3 ở mục 5: hoàn 200.000 đồng, xóa 300.000 đồng tiền hàng và 20.000 đồng phí chưa thu; không tạo hoàn 520.000 đồng |
| Khi trả một chiếc, lấy giá niêm yết hiện tại hoặc khoản đối soát cho bên giao ký gửi để hoàn | Không bám phiên bản ưu đãi và tiền khách đã trả; hoàn thiếu/thừa hoặc thay đổi quyền lợi sau mua | Tính theo lượng được chấp nhận trả và phân bổ ưu đãi đã chốt, trừ phần đã hoàn tương ứng. Ví dụ ở mục 7.3 hoàn 360.000 đồng; xử lý nghĩa vụ đối tác trong luồng riêng |
| Đơn hủy hoặc webhook lặp làm mở lại suất và hoàn tiền thêm một lần | Không định danh giao dịch và không xét trạng thái đợt; vừa hoàn trùng vừa nhận đơn vào nguồn đã đóng | Định danh yêu cầu chốt, phân bổ và hoàn theo cùng ý định giao dịch. Gửi lại đúng nội dung trả kết quả cũ; nội dung khác phải được phát hiện. Đợt bị hủy chỉ kết thúc cam kết cũ, không mở bán lại dù có suất vừa được giải phóng |

## Bài thực hành

Các bài dưới đây độc lập, không cộng dồn số liệu giữa các bài. Bài 1–2 kiểm tra phân loại và tính tiền; bài 3–4 yêu cầu xử lý ngoại lệ và thiết kế tiêu chí nghiệm thu.

### Bài 1 — Phân loại không mất thông tin

Một cửa hàng đã mua 20 cuốn sách nhưng sách đang vận chuyển; cửa hàng chỉ nhận tối đa 15 suất đặt trước trong đợt này, mỗi suất 1 cuốn. Một lô 8 cuốn khác do nhà phát hành ký gửi đã có trong kho. Hãy mô tả hai nguồn hàng theo ba trục ở mục 2 và chỉ ra tài nguyên nào được giữ cho mỗi loại đơn. Nêu thông tin còn thiếu để xác định trách nhiệm thực hiện. Không suy rằng 20 cuốn đã mua đều được nhận đặt trước nếu hạn mức chỉ là 15.

### Bài 2 — Tính tiền khi trả một phần

Dòng ký gửi có 3 sản phẩm cùng điều kiện, giá mỗi sản phẩm 200.000 đồng. Dòng được giảm tổng cộng 60.000 đồng, phân bổ đều, đã thu đủ. Chính sách cho hoàn toàn bộ tiền hàng sau giảm của phần được chấp nhận trả. Khách trả 1 sản phẩm; phí giao đã thực hiện không được hoàn trong bài này. Xác định số hoàn và số tiền hàng còn giữ lại; nêu vì sao không dùng nghĩa vụ phải trả bên giao ký gửi để thay cho số hoàn khách.

### Bài 3 — Lập quy tắc cho đợt đặt trước bị hủy

Một đợt có 10 suất, đã cam kết 6 suất và có 1 suất giữ tạm còn hiệu lực. Đối tác xác nhận hủy toàn bộ đợt. Khách K đã được thu 150.000 đồng trên giá chốt 600.000 đồng, chưa có phí giao nào được thu. Hãy liệt kê việc phải xử lý đối với giữ tạm, cam kết, số đã thu, số chưa thu và khả năng tiếp tục nhận đơn. Không chỉ tính `10 − 6 − 1` rồi kết luận còn bán được 3 suất sau khi đợt đã bị hủy.

Chính sách giả định của riêng bài 3: hủy đợt thì hoàn toàn bộ số tiền hàng đã thu và xóa mọi yêu cầu thu chưa thực hiện; không tự chuyển khách sang đợt khác. Đầu ra gồm bảng tác động tới năm nhóm trên và hai tiêu chí nghiệm thu cho K; không suy đoán số tiền của các khách khác.

### Bài 4 — Thiết kế xử lý tranh chấp phần hàng cuối và gửi lại

Kênh bán được cấp riêng đúng 1 chiếc ký gửi `C-09`, sẵn sàng giao, giá chốt 600.000 đồng; ưu đãi hợp lệ giảm 10%, không có phí giao. Khách M và N cùng yêu cầu giữ 1 chiếc. Chính sách chỉ cho tạo yêu cầu thu tiền sau khi giữ thành công. Nếu M thắng, M gửi lại cùng mã yêu cầu và cùng nội dung hai lần; sau đó một yêu cầu mang chính mã đó nhưng đổi số lượng thành 2 được gửi tới. Giả sử không có hủy hoặc hết hạn giữ trong chuỗi này và chưa có thu tiền thành công.

Hãy lập bảng kết quả từng yêu cầu, tính số còn khả dụng và số tiền được yêu cầu thu cho M; viết ít nhất bốn tiêu chí Given–When–Then chứng minh không bán vượt, không nhân đôi giữ chỗ hoặc yêu cầu thu, và phát hiện nội dung thay đổi. Không coi gửi lại cùng mã là căn cứ thu tiền lần mới.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Lô 20 cuốn là nguồn sở hữu nhưng chưa sẵn sàng giao; đơn trong đợt dùng cách đáp ứng đặt trước và giữ suất trong hạn mức 15, không giữ 20 chiếc có thể giao ngay. Lô 8 cuốn là nguồn ký gửi đã ở kho; chỉ dùng lượng đủ điều kiện và được quyền bán làm tài nguyên giữ cho đơn giao sẵn. Việc có mặt ở kho chưa tự chứng minh cả 8 cuốn đều khả dụng. Cần làm rõ ai chốt cam kết với khách, ai thu tiền, ai giao/nhận trả, phạm vi quyền bán lô ký gửi và lịch cung ứng đợt đặt trước. Tách các trục giúp không bỏ sót trách nhiệm chỉ vì đã biết nguồn hàng.

**Bài 2.** Tiền trước giảm là `3 × 200.000 = 600.000 đồng`; sau giảm còn `540.000 đồng`. Phân bổ đều tạo giá sau giảm `180.000 đồng/chiếc`. Hoàn 1 chiếc là **180.000 đồng**, tiền hàng giữ lại **360.000 đồng** cho 2 chiếc, phí giao không hoàn theo giả định. Khoản phải đối soát bên giao ký gửi có thể khác do phí hoặc nguồn tài trợ ưu đãi, nên không thay thế được căn cứ tiền khách đã trả.

**Bài 3.** Bảng tác động theo chính sách đã cho:

| Nhóm cần xử lý | Kết quả |
|---|---|
| Giữ tạm | Kết thúc giữ tạm 1 suất theo đúng mã, không mở lại nhận đơn vào đợt đã hủy |
| Cam kết | Kết thúc cam kết 6 suất và ghi rõ lý do hủy; không tự chuyển các đơn sang đợt khác |
| Số đã thu của K | Lập hoàn **150.000 đồng**; chờ kết quả để ghi nhận đã hoàn, không suy đoán tiền của khách khác |
| Số chưa thu của K | Xóa yêu cầu thu **450.000 đồng** tiền hàng; không tạo một khoản hoàn cho tiền chưa thu. Không có phí đã thu để hoàn |
| Khả năng nhận đơn mới | Dừng nhận vào đợt bị hủy; không coi lượng vừa kết thúc cam kết là suất được bán tiếp |

Hai tiêu chí mẫu:

1. Given K có số thu thành công 150.000 đồng và chưa hoàn; When xác nhận hủy đợt theo chính sách; Then tạo một giao dịch hoàn 150.000 đồng, xóa yêu cầu thu 450.000 đồng và hiển thị chờ hoàn cho tới khi có kết quả thành công; thông báo lặp không tạo hoàn thứ hai.
2. Given đợt ở trạng thái hủy và các giữ/cam kết cũ đã được kết thúc; When khách mới yêu cầu đặt; Then không nhận giữ hay cam kết mới, dù phép trừ số học trước hủy từng cho kết quả 3 suất.

**Bài 4.** Với giả định M thắng, bảng kết quả tối thiểu là:

| Yêu cầu | Kết quả | Tác động lượng và tiền |
|---|---|---|
| M giữ lần đầu | Thành công, trả mã phân bổ | Giữ 1 chiếc, khả dụng còn 0; một yêu cầu thu `600.000 × 90% = 540.000 đồng` |
| N tranh cùng chiếc | Không giữ được | Không tạo giữ hoặc yêu cầu thu cho N |
| M gửi lại cùng mã, cùng nội dung hai lần | Trả đúng kết quả đã lưu | Vẫn chỉ một giữ và một yêu cầu thu; khả dụng vẫn 0 |
| Cùng mã của M nhưng số lượng 2 | Phát hiện xung đột nội dung, không xử lý như yêu cầu cũ hợp lệ | Không đổi phân bổ 1 chiếc, không lập thêm yêu cầu thu; hướng tới luồng thay đổi giao dịch được kiểm soát |

Bốn tiêu chí nghiệm thu tương ứng: (1) Given còn 1 chiếc, When M và N tranh giữ, Then tổng giữ thành công không vượt 1; (2) Given N không giữ được, When xử lý kết quả, Then N không có yêu cầu thu; (3) Given M đã giữ, When gửi lại hai lần đúng nội dung, Then giữ và yêu cầu thu vẫn chỉ một; (4) Given mã đã gắn số lượng 1, When cùng mã mang số lượng 2, Then báo xung đột và không thay đổi cam kết đã có. Không ghi “đã thu 540.000 đồng” vì bài chỉ cho phép lập yêu cầu thu, chưa có kết quả thu thành công.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ký gửi và đặt trước có thể cùng mô tả một dòng đơn thay vì loại trừ nhau?
2. Một lô hàng thuộc sở hữu cửa hàng nhưng đang vận chuyển có đủ căn cứ để xác nhận giao ngay không? Cần phân biệt thông tin nào?
3. Vì sao không được trừ giữ chỗ lần nữa khi chuyển cùng phân bổ sang trạng thái cam kết?
4. Vì sao số tiền hoàn cho khách và nghĩa vụ phải điều chỉnh với bên giao ký gửi phải theo dõi riêng?
5. Khi một suất được giao xong hoặc một đơn bị hủy, tại sao không luôn cộng suất đó vào hạn mức nhận đặt trước mới?
6. Khách đã thanh toán nhưng giữ hàng hết hạn có đồng nghĩa dòng đơn được phép tự chuyển sang xác nhận có hàng không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Ký gửi là quan hệ nguồn hàng; đặt trước là cách nhận cam kết trước khi sẵn sàng.** Đối tác có thể giữ quyền sở hữu trong khi cửa hàng nhận đơn cho một đợt cấp hàng tương lai. Bởi vậy cần lưu cả nguồn/đối tác và đợt/cách đáp ứng, không ép chọn một nhãn.
2. **Chưa đủ.** Quyền sở hữu không thay thế vị trí, tình trạng, lượng chưa phân bổ và quyền giao thực tế. Hàng đang vận chuyển có thể dùng trong một đợt đặt trước được phê duyệt, nhưng không biến thành lượng giao ngay chỉ vì đã mua.
3. **Đó là cùng một lượng tài nguyên chuyển trạng thái, không phải một nhu cầu mới.** Trừ lần nữa khiến khả dụng thấp sai, dù khách chỉ mua một chiếc. Liên kết giữ tạm và cam kết bằng mã phân bổ giúp chứng minh không sử dụng tài nguyên hai lần.
4. **Hai khoản có đối tượng và căn cứ khác nhau.** Hoàn khách bám tiền đã thu, ưu đãi và lượng được trả/hủy theo chính sách; điều chỉnh với đối tác bám thỏa thuận ký gửi. Dùng một khoản thay khoản kia có thể làm khách bị hoàn sai dù đối soát nội bộ vẫn cân.
5. **Hạn mức đợt là giới hạn nhận cam kết, không phải tồn quay vòng.** Suất đã giao đã tiêu thụ năng lực đợt. Đơn hủy chỉ có thể trả suất cho bán mới khi đợt còn mở và chính sách cho phép; đợt bị đóng hoặc hủy không tự được mở lại.
6. **Không.** Kết quả thanh toán chỉ chứng minh dòng tiền, trong khi chiếc hàng có thể đã cam kết cho người khác. Phải kiểm tra nguồn và thực hiện phương án đã chấp nhận với khách, kể cả xử lý khoản tiền thu muộn; không tạo hàng giả hoặc chiếm cam kết khác để làm khớp thanh toán.

</details>

## Checklist nghiệm thu

- [ ] Một dòng ký gửi đồng thời đặt trước được biểu diễn mà không mất nguồn hàng, đối tác hoặc đợt cung ứng.
- [ ] Mỗi phần phân bổ giữ được liên kết tới lô/nguồn được phép bán; tồn chung của đối tác không bị coi là cấp riêng.
- [ ] Công thức khả dụng có phạm vi và thời điểm rõ ràng, không trừ giữ tạm hoặc cam kết hai lần.
- [ ] Hai yêu cầu tranh phần hàng cuối không thể cùng được xác nhận sử dụng vượt lượng được cấp.
- [ ] Gửi lại cùng mã và nội dung không tạo thêm đơn, phân bổ hay yêu cầu thu; cùng mã nhưng nội dung khác được phát hiện.
- [ ] Giá và ưu đãi từng dòng có phiên bản đã chốt, xác định quyền áp dụng và căn cứ phân bổ khi trả một phần.
- [ ] Các khoản phải thu, đã thu, đã hoàn và chưa thu bị hủy được phân biệt; hoàn không vượt phần tiền đã thu còn được phép hoàn.
- [ ] Hủy/đổi trả chỉ giải phóng đúng tài nguyên, không mở lại đợt đã đóng và không bán hàng trả trước khi kiểm nhận.
- [ ] Quy tắc phí giao được kiểm tra khi một phần đơn bị hủy; không hoàn phí hai lần cùng ưu đãi.
- [ ] Trạng thái đáp ứng, thanh toán và nghĩa vụ đối tác được theo dõi độc lập cho tới khi từng nghĩa vụ kết thúc.

## Ghi nhớ

Hàng sở hữu và hàng ký gửi chủ yếu giúp xác định nguồn hàng, quyền bán và nghĩa vụ đối tác; đặt trước giúp xác định cách nhận cam kết trước khi hàng sẵn sàng. Muốn thiết kế đúng thương mại điện tử phải nối các thông tin đó với **dòng đơn, phiên bản giá/ưu đãi, tài nguyên được giữ, lịch thu tiền và điều kiện giao/hoàn**. Không gộp số lượng, số tiền và trạng thái của các dòng khác nhau chỉ để có một nhãn đơn hàng đơn giản.

## Tài liệu tham khảo

Các nguồn dưới đây minh họa cách hệ thống thực tế thể hiện nguồn hàng, trạng thái tồn và đặt trước; chúng không thay thế thỏa thuận ký gửi hoặc chính sách áp dụng của doanh nghiệp trong bài. Không mặc định mọi nền tảng đều hỗ trợ nguyên bộ quy tắc mẫu.

1. [Odoo 19.0 — Consignment: buy and sell stock without owning it](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/shipping_receiving/daily_operations/owned_stock.html): tra cứu mô hình theo dõi chủ sở hữu của hàng ký gửi riêng với nơi lưu hàng và lịch sử dịch chuyển.
2. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): đối chiếu lượng đang có, lượng có thể bán, lượng đã cam kết, chưa được bán và đang về; tránh lấy tổng tồn vật lý làm hạn mức nhận mới.
3. [Shopify Help Center — Setting up pre-orders](https://help.shopify.com/en/manual/products/purchase-options/pre-orders/setup): tra cứu thông tin đặt trước tại điểm thanh toán, khoản thu trước một phần, số còn phải thu và việc khách xác nhận điều kiện mua.
