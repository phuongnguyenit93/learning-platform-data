# Phân biệt vận đơn, bảng kê bàn giao, phiếu xuất và chứng từ thanh toán

> **Trọng tâm bài học:** Phân biệt phạm vi chứng minh của vận đơn, bảng kê bàn giao, phiếu xuất và chứng từ thanh toán khi nối một hồ sơ logistics. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái hàng hoặc tiền khi có xác nhận đúng đối tượng, đúng phạm vi và bằng chứng tương ứng; việc lập chứng từ không tự chứng minh nghiệp vụ đã hoàn tất.

## Mục tiêu học tập

- Phân biệt bốn loại chứng từ theo đối tượng quản lý, mức chi tiết và điểm chốt xác nhận.
- Nối đơn hàng, kiện hàng, vận đơn và lần giao với chứng từ mà không gộp nhầm vòng đời.
- Xác định trạng thái xuất kho, giữ hàng, giao nhận và COD từ các dòng thực tế đã được xác nhận.
- Tính riêng chênh lệch thu và chênh lệch nộp COD khi giao một phần.
- Viết tiêu chí nghiệm thu cho quét trùng, dữ liệu đến muộn, mất kết nối và điều chỉnh chứng từ có dấu vết.

Trong một chuyến giao hàng, bốn loại chứng từ có thể cùng nhắc đến một mã đơn nhưng trả lời những câu hỏi khác nhau: cần vận chuyển gì, ai đã nhận giữ hàng, kho đã xuất gì và tiền đã được ghi nhận đến đâu. Nếu hệ thống dùng một chứng từ để suy ra cả bốn câu trả lời, hàng có thể bị báo giao xong khi mới xuất kho, còn tiền thu hộ có thể bị báo đã quyết toán khi mới lập bảng kê.

Bài học này tập trung vào cách phân tích các chứng từ trong vận hành kho và giao nhận đối với hàng hóa thông thường. Các mã, số tiền và quy trình bên dưới đều là dữ liệu minh họa. “Vận đơn” được dùng theo nghĩa hồ sơ vận chuyển trong hệ thống logistics; bài không phân tích giá trị pháp lý của từng loại vận đơn chuyên ngành, quy định hóa đơn hay chế độ kế toán. Khi áp dụng, cần xác nhận tên gọi và điểm chốt nghiệp vụ thực tế của doanh nghiệp.

## 1. Bốn loại chứng từ, bốn trọng tâm kiểm soát

| Loại chứng từ | Câu hỏi chính | Đối tượng và mức chi tiết thường gặp | Sự kiện cần phân biệt với việc lập chứng từ | Không được tự suy ra |
|---|---|---|---|---|
| Vận đơn | Yêu cầu vận chuyển nào đang được thực hiện? | Lô gửi, dịch vụ, người gửi/nhận, các kiện liên quan, yêu cầu thu hộ và bên trả cước | Tiếp nhận hàng thực tế, khởi hành, giao từng kiện | Đã nhận đủ hàng, đã giao thành công hoặc đã thu đủ tiền |
| Bảng kê bàn giao | Bên nào giao, bên nào nhận, thực nhận những gì? | Một lần bàn giao, các dòng vận đơn hoặc kiện, chênh lệch và xác nhận hai bên | Hai bên kiểm đếm và chấp nhận từng dòng | Mọi dòng dự kiến đều đã được nhận; người nhận cuối đã nhận hàng |
| Phiếu xuất | Kho hoặc bộ phận xuất đã cho xuất/xác nhận xuất những mặt hàng, số lượng nào? | Dòng hàng, SKU, lô nếu có, đơn vị tính, kho/vị trí và tham chiếu đơn | Duyệt xuất, soạn hàng, kiểm đếm, xác nhận xuất theo điểm chốt đã định | Đơn vị vận chuyển đã nhận hàng; người mua đã nhận hàng |
| Chứng từ thanh toán | Khoản tiền nào đã phát sinh nghĩa vụ, đã thu, đã nộp hoặc đã được phân bổ? | Khoản phải thu/trả, giao dịch tiền, đối tượng trả/nhận và các tham chiếu phân bổ | Lập yêu cầu thu, thực thu, ngân hàng ghi nhận, đối soát và quyết toán | Một khoản ghi trên hóa đơn đã được trả; COD đã về người bán |

Điểm quan trọng là **chứng từ được tạo ra** và **nghiệp vụ được xác nhận** có thể xảy ra ở hai thời điểm khác nhau. Nhãn vận đơn có thể được in trước khi đóng gói. Bảng kê có thể lập trước giờ xe đến. Phiếu xuất có thể đang chờ duyệt. Bảng kê COD có thể đã gửi đối tác nhưng tiền chưa chuyển về.

Khi đọc một chứng từ, hãy xác định ít nhất ba yếu tố:

- Nó đang ở trạng thái nào: nháp, đã phát hành, đã xác nhận, có chênh lệch hay đã hủy?
- Dòng dữ liệu là dự kiến hay thực tế đã được chấp nhận?
- Ai xác nhận, xác nhận vào lúc nào và dựa trên bằng chứng nào?

Một tệp PDF có tiêu đề “bảng kê bàn giao” nhưng chưa có xác nhận nhận hàng chỉ thể hiện danh sách dự kiến theo quy trình minh họa này. Tên tệp không thay thế cho trạng thái nghiệp vụ.

## 2. Phân biệt đơn hàng, kiện hàng, vận đơn và lần giao trước khi nối chứng từ

### 2.1. Bốn đối tượng không có cùng vòng đời

**Đơn hàng** thể hiện nhu cầu mua hoặc yêu cầu phục vụ: khách đặt những mặt hàng nào, số lượng bao nhiêu và giá trị phải trả theo thỏa thuận. Một đơn có thể được chia thành nhiều đợt thực hiện.

**Kiện hàng** là đơn vị vật lý được đóng gói, gắn mã và theo dõi qua quét mã, phân loại, bàn giao. Một kiện có thể chứa nhiều dòng hàng. Muốn biết một kiện tương ứng bao nhiêu sản phẩm của đơn, phải có quan hệ nội dung đóng gói, không chỉ nhìn số kiện.

**Vận đơn** là hồ sơ vận chuyển gắn với yêu cầu và điều kiện phục vụ. Tùy mô hình, một vận đơn có thể quản lý nhiều kiện hoặc mỗi kiện có một mã vận đơn riêng dưới một mã lô gửi chung. Phân tích phải ghi rõ mô hình đang dùng thay vì mặc định “một đơn bằng một vận đơn bằng một kiện”.

**Lần giao** là một lần thực hiện giao nhận tại điểm nhận: ai đi giao, thời gian nào, những kiện nào được mang đi, kết quả từng kiện, số tiền cần thu và số tiền thực thu. Một vận đơn có thể cần nhiều lần giao; một lần giao có thể chỉ hoàn tất một phần số kiện.

Quan hệ minh họa trong bài:

```mermaid
flowchart LR
    O["Đơn DH-270"] --> W["Vận đơn VD-270"]
    W --> P1["Kiện K-271"]
    W --> P2["Kiện K-272"]
    W --> P3["Kiện K-273"]
    P1 --> A["LG-01: giao thành công hai kiện"]
    P2 --> A
    P3 --> E["LG-01: chưa giao được K-273"]
    A --> POD["POD-01 chỉ xác nhận K-271 và K-272"]
    E --> NEXT["Lần giao sau chỉ xử lý phần còn mở"]
```

Đây là một cấu hình minh họa, không phải quy tắc áp dụng cho mọi hãng vận chuyển.

### 2.2. Khóa tham chiếu cần phản ánh đúng đối tượng

Một mô hình dữ liệu phục vụ đối soát có thể cần:

| Tham chiếu | Dùng để nối thông tin gì? | Rủi ro nếu chỉ lưu mã đơn hàng |
|---|---|---|
| Mã vận đơn | Yêu cầu vận chuyển, dịch vụ, bên trả cước, yêu cầu COD | Gộp nhầm các đợt vận chuyển của cùng một đơn |
| Mã kiện | Quét mã, vị trí, tình trạng, bàn giao và POD của từng kiện | Không biết kiện nào thiếu hoặc chưa giao |
| Mã lần giao | Kết quả giao, lý do chưa hoàn tất và số thu tại từng lần | Ghi đè lần giao cũ hoặc cộng trùng số tiền khi giao lại |
| Mã bảng kê và mã dòng | Hai bên, phạm vi bàn giao và chênh lệch của từng dòng | Không xác định được lần chuyển trách nhiệm |
| Mã phiếu xuất và mã dòng | Mặt hàng, số lượng và điểm chốt xuất kho | Đồng nhất số sản phẩm với số kiện |
| Mã giao dịch thu/nộp và tham chiếu phân bổ | Khoản tiền thực tế được dùng để thanh toán cho nghĩa vụ nào | Một khoản tiền được tính cho nhiều vận đơn |

Không buộc mọi chứng từ chứa tất cả các mã. Cần có đường liên kết truy vết được. Chẳng hạn phiếu xuất ghi dòng hàng; bảng nội dung đóng gói nối dòng hàng đó với mã kiện; bảng kê bàn giao nối kiện với người nhận giữ hàng. Nếu thiếu bước đóng gói, không thể chứng minh “đã xuất 12 sản phẩm” tương ứng với “đã bàn giao đủ 3 kiện”.

## 3. Đọc đúng nội dung và điểm chốt của từng chứng từ

### 3.1. Vận đơn: yêu cầu và hồ sơ thực hiện vận chuyển

Các nhóm thông tin quan trọng đối với vận hành gồm:

- Mã vận đơn, mã đơn tham chiếu và quan hệ với các kiện.
- Điểm lấy, điểm giao, người liên hệ theo quyền truy cập được phép.
- Dịch vụ, yêu cầu xử lý và bên chịu cước.
- Số kiện dự kiến, số kiện tiếp nhận thực tế, khối lượng/kích thước khai báo và đo thực tế nếu quy trình có sử dụng.
- Tổng COD yêu cầu, cách xử lý khi giao một phần và phiên bản thỏa thuận đang có hiệu lực.
- Các sự kiện thực hiện: tiếp nhận, vào/ra điểm trung chuyển, phân công giao, kết quả giao và hoàn hàng nếu có.

Không nên sửa số kiện dự kiến thành số thực nhận rồi xóa mất dấu vết chênh lệch. Hai con số phục vụ hai câu hỏi khác nhau: khách yêu cầu bao nhiêu và đơn vị vận chuyển đã nhận bao nhiêu.

Một vận đơn “đã tạo” chỉ cho biết yêu cầu đã có trong hệ thống. Muốn chuyển sang “đã tiếp nhận hàng”, cần điều kiện xác nhận tiếp nhận phù hợp, ví dụ dòng bàn giao đã được bên nhận chấp nhận và gắn đúng mã kiện. Việc in lại nhãn cho kiện bị mờ mã không tạo ra kiện vật lý mới hoặc nghĩa vụ COD mới.

### 3.2. Bảng kê bàn giao: ranh giới trách nhiệm giữ hàng

Bảng kê có thể xuất hiện giữa kho và tài xế lấy hàng, giữa hai điểm trung chuyển, hoặc giữa bưu cục và nhân viên giao. Mỗi lần bàn giao phải làm rõ:

1. Bên giao và bên nhận là ai, thuộc đơn vị nào, có quyền xác nhận cho phạm vi nào.
2. Bàn giao ở đâu, thời điểm nghiệp vụ nào, trong ca/chuyến nào.
3. Danh sách dự kiến và danh sách thực nhận.
4. Tình trạng kiện: nguyên vẹn, hư hại, thiếu nhãn hoặc có ngoại lệ cần xử lý.
5. Dòng nào được chấp nhận, từ chối hoặc đang chờ xác minh; ai tiếp tục chịu trách nhiệm theo quy trình.
6. Cách ghi nhận xác nhận và bằng chứng đính kèm được phép.

Ví dụ bảng kê dự kiến 40 kiện nhưng bên nhận chỉ xác nhận 39 kiện. Hệ thống có thể chốt bảng kê ở trạng thái “đã xác nhận có chênh lệch”, đồng thời để một dòng ngoại lệ mở. Không được dùng trạng thái đầu bảng để chuyển cả 40 kiện sang “đã được bên nhận giữ”.

Nếu quy trình cho phép bên giao ghi nhận trước và bên nhận xác nhận sau, phải thể hiện rõ “đang chờ xác nhận nhận hàng”. Quét ở phía giao cho thấy một thao tác tại phía giao; nó chưa tự chứng minh phía nhận đã nhận đủ và chấp nhận tình trạng hàng.

Khi một kiện được bàn giao nhiều chặng, mỗi bảng kê ghi lại một mắt xích. Không ghi đè người giữ trước bằng người giữ sau mà làm mất lịch sử bàn giao. Khi xảy ra mất hàng, cần lần theo **lần nhận được xác nhận cuối cùng**, các sự kiện tiếp theo và các ngoại lệ chưa giải quyết, không kết luận chỉ từ vị trí hiển thị hiện tại.

### 3.3. Phiếu xuất: dòng hàng và nghiệp vụ của kho

Trong bài này, phiếu xuất là phiếu xuất kho hoặc phiếu nghiệp vụ xuất hàng của doanh nghiệp, không phải tờ khai hải quan xuất khẩu.

Phiếu thường cần xác định kho xuất, lý do xuất, đối tượng nhận theo nghiệp vụ, mặt hàng, đơn vị tính, số lượng yêu cầu và số lượng xác nhận. Nếu có quản lý lô, hạn dùng hoặc số sê-ri, thông tin tương ứng phải được giữ ở mức chi tiết mà kho kiểm soát.

BA cần hỏi chính xác “xác nhận xuất” xảy ra ở đâu trong quy trình:

- Khi nhân viên soạn đủ hàng từ vị trí lưu trữ?
- Khi bộ phận kiểm đếm nhận hàng tại khu chờ xuất?
- Khi hàng qua cổng hoặc bên vận chuyển xác nhận nhận?

Các doanh nghiệp có thể chọn điểm chốt khác nhau. Quy tắc tác động tồn kho, hàng chờ xuất và trách nhiệm nội bộ phải nhất quán với điểm chốt đã chọn. Nếu phiếu xuất được xác nhận tại khu chờ xuất, hàng vẫn có thể đang ở địa điểm kho và chưa được tài xế nhận.

Một phiếu xuất cũng có thể phục vụ điều chuyển kho hoặc xuất cho mục đích khác, không nhất thiết là giao một đơn bán hàng. Không dùng sự tồn tại của phiếu xuất làm bằng chứng duy nhất cho việc hoàn tất giao hàng.

Với giao một phần, cần giữ số lượng đã xuất, đã đóng gói, đã bàn giao và còn chờ theo từng phạm vi. Khi hàng quay lại, ghi nhận nghiệp vụ nhận lại/hoàn nhập theo quy trình được phê duyệt. Không tự tăng tồn chỉ vì ứng dụng giao hàng gửi trạng thái “khách từ chối”, vì hàng có thể vẫn trên đường hoàn về kho.

### 3.4. Chứng từ thanh toán: tách nghĩa vụ, giao dịch và phân bổ

“Chứng từ thanh toán” trong trao đổi vận hành thường được dùng khá rộng. Khi đặc tả, cần gọi rõ từng loại bản ghi thay vì gom tất cả vào một trường “đã thanh toán”.

| Bản ghi/chứng từ | Nội dung cần hiểu trong luồng logistics | Giới hạn khi suy luận |
|---|---|---|
| Hóa đơn hoặc chứng từ ghi nhận khoản phải trả theo quy trình | Khoản tiền được tính cho bên trả, nội dung dịch vụ/hàng hóa và kỳ liên quan | Không mặc định là tiền đã được thu |
| Phiếu thu/biên nhận thu tiền | Bên nào nhận tiền từ ai, số thực nhận, thời điểm, phương thức và tham chiếu | Thu từ người nhận hàng chưa đồng nghĩa đã nộp về đơn vị vận chuyển hoặc đã chuyển người bán |
| Chứng từ chuyển khoản, thông báo giao dịch ngân hàng | Giao dịch chuyển hoặc ghi nhận tiền theo trạng thái của nguồn chứng từ | Lệnh chuyển đang chờ xử lý chưa tương đương tiền đã được bên hưởng ghi nhận |
| Bảng kê COD/đối soát | Các vận đơn, lần giao, số phải thu, thực thu, điều chỉnh, số cần nộp/chuyển và chênh lệch | Lập hoặc xác nhận bảng kê không tự chứng minh đã chuyển tiền |
| Bản ghi phân bổ và quyết toán | Giao dịch tiền nào được đối ứng với khoản nào, còn số dư hay tranh chấp không | Có tiền vào tài khoản nhưng chưa phân bổ đúng vẫn có thể chưa đóng được khoản phải thu |

Trong thực tế, một biểu mẫu có thể kết hợp nhiều nội dung. Khi đó vẫn phải phân biệt các xác nhận bên trong biểu mẫu. Chữ ký xác nhận danh sách đối soát không mặc định là xác nhận đã nhận tiền nếu quy trình và nội dung không nói như vậy.

Cần tách ít nhất ba dòng tiền:

- **Tiền hàng/COD:** số tiền người vận chuyển được yêu cầu thu hộ theo thỏa thuận.
- **Cước và phụ phí vận chuyển:** khoản dịch vụ do bên chịu cước thanh toán.
- **Tiền nộp/chuyển và hoàn trả:** dòng tiền giữa nhân viên, đơn vị vận chuyển, người bán hoặc bên được hoàn tiền.

COD có thể được cấu hình bao gồm một khoản nào đó theo thỏa thuận, nhưng không được tự suy ra từ tên trường. Nếu có khấu trừ cước vào COD chuyển người bán, phải thể hiện khoản khấu trừ đã được cho phép, nguồn chứng từ và phép tính riêng. Chênh lệch tiền không được làm biến mất bằng cách giảm số COD đã thu.

## 4. Sản phẩm mẫu: lần theo một hồ sơ từ xuất kho đến đối soát

### 4.1. Dữ kiện và quy tắc của tình huống

Đơn `DH-270` gồm đồ dùng văn phòng thông thường, được đóng thành ba kiện thuộc vận đơn `VD-270`:

| Kiện | Nội dung minh họa | COD phân bổ đã được duyệt |
|---|---|---:|
| K-271 | Sổ tay | 240.000 đồng |
| K-272 | Bút và hộp bút | 360.000 đồng |
| K-273 | Bìa hồ sơ | 300.000 đồng |
| **Tổng** | **3 kiện** | **900.000 đồng** |

Các giả định chỉ áp dụng cho ví dụ này:

- Cho phép giao một phần theo từng kiện. COD phải thu của một lần giao bằng tổng COD phân bổ của các kiện được chấp nhận giao trong lần đó.
- Phân bổ COD do bên có thẩm quyền xác nhận trước khi giao; nhân viên giao không tự chia lại theo trọng lượng, số kiện hoặc cảm tính.
- Cước 45.000 đồng do người gửi trả theo kỳ riêng, không thu người nhận và không khấu trừ vào COD của ví dụ.
- Phiếu xuất `PX-270` chốt khi tổ xuất kho đã chuyển đủ hàng sang khu chờ bàn giao. Đây chưa phải xác nhận tài xế nhận hàng.
- Bàn giao cần xác nhận nhận theo từng kiện. Dòng thiếu phải giữ ngoại lệ.
- Trong kỳ đối soát đang xét chỉ có khoản COD của lần giao `LG-01`; không có số dư đầu kỳ, hoàn tiền hay điều chỉnh được duyệt.

### 4.2. Chuỗi ghi nhận

| Thời điểm nghiệp vụ | Bản ghi | Nội dung quan sát được | Kết luận được phép |
|---|---|---|---|
| 08:00 | PX-270 được xác nhận | Đủ dòng hàng của 3 kiện đã chuyển đến khu chờ bàn giao theo điểm chốt của kho | Nghiệp vụ xuất vào khu chờ đã hoàn tất; chưa suy ra tài xế đã nhận |
| 08:10 | BK-01 dự kiến 3 kiện | Bên nhận chỉ chấp nhận K-271, K-272; K-273 còn tại khu chờ | Hai kiện đã được bàn giao; một kiện chưa bàn giao, không gọi là đã mất |
| 08:35 | BK-02 nhận K-273 | Hai bên xác nhận trên thiết bị đang mất kết nối; dữ liệu chưa về trung tâm | Có bằng chứng nhận cục bộ; trạng thái trung tâm cần thể hiện chưa đồng bộ/chờ kiểm tra |
| 08:50 | Quét K-273 tại điểm trung chuyển | Sự kiện này về trung tâm lúc 08:51, trước dữ liệu BK-02 | Có sự kiện đến điểm trung chuyển nhưng còn thiếu mắt xích bàn giao trong dữ liệu trung tâm |
| 09:10 | Đồng bộ BK-02 | Thời điểm nhận thực tế vẫn là 08:35, thời điểm hệ thống nhận là 09:10 | Kiểm tra chuỗi sự kiện theo thời điểm nghiệp vụ và bằng chứng; không ghi đè lịch sử bằng thứ tự tin đến |
| 13:00 | LG-01 và POD-01 | Người nhận nhận K-271, K-272; K-273 chưa giao được; bằng chứng giao ghi rõ hai kiện | Vận đơn giao một phần, COD đến hạn thu trong lần này là 600.000 đồng |
| 13:05 | Biên nhận thu TH-01 | Thực thu người nhận 600.000 đồng cho LG-01 | Thu đủ khoản phải thu của lần giao; chưa chứng minh tiền đã nộp về |
| Cuối kỳ | Bảng kê COD CK-01 và chứng từ nộp NP-01 | Phải nộp 600.000 đồng, tiền thực nhận đối ứng là 590.000 đồng | Thiếu nộp 10.000 đồng; mở chênh lệch, chưa chốt đủ tiền |

POD là bằng chứng giao hàng, ví dụ xác nhận nhận hàng và tài liệu kèm theo mà quy trình cho phép. Phạm vi POD phải chỉ rõ những kiện nào được nhận. Một chữ ký ở cấp vận đơn nhưng không thể hiện giao hai hay ba kiện là điểm thiếu trong thiết kế bằng chứng, không phải căn cứ để tự chọn kết quả có lợi.

### 4.3. Đối chiếu hàng và tiền ở cùng một thời điểm cắt

Sau `LG-01`, hồ sơ cần thể hiện đồng thời:

- Xuất theo `PX-270`: đủ hàng của ba kiện theo điểm chốt đã nêu.
- Bàn giao cho luồng vận chuyển: K-271 và K-272 qua BK-01; K-273 qua BK-02 sau khi xác minh dữ liệu đồng bộ.
- Giao người nhận: hai kiện thành công, một kiện chưa thành công. Vận đơn chưa giao đủ.
- COD gốc: 900.000 đồng; phần gắn với hai kiện đã giao là 600.000 đồng; phần của K-273 là 300.000 đồng và chưa phát sinh nghĩa vụ thu tại một lần giao thành công trong tình huống này.
- Thực thu từ người nhận: 600.000 đồng. Thực nộp đã đối ứng trong kỳ: 590.000 đồng. Thiếu nộp: 10.000 đồng.
- Cước 45.000 đồng theo dõi riêng, không giải thích cho thiếu nộp 10.000 đồng.

Phép tính của kỳ đang xét:

```text
COD phải thu LG-01 = 240.000 + 360.000 = 600.000 đồng
Chênh lệch thu     = thực thu - phải thu = 600.000 - 600.000 = 0 đồng
COD phải nộp       = 600.000 đồng
Chênh lệch nộp     = tiền đã nhận đối ứng - phải nộp
                  = 590.000 - 600.000 = -10.000 đồng
```

Không gọi 300.000 đồng của K-273 là “nhân viên thu thiếu” khi kiện này chưa giao thành công và quy tắc chưa yêu cầu thu. Cũng không sửa tổng COD gốc của vận đơn xuống 600.000 đồng chỉ để khớp lần giao đầu. Phần còn lại phải tiếp tục được theo dõi cho lần giao sau hoặc xử lý khác đã được cho phép.

### 4.4. Bộ quy tắc đầu ra và lý do thiết kế

BA có thể bàn giao bảng quy tắc sau cùng dữ kiện, chuỗi chứng từ và phép tính trên. Đây là đầu ra hoàn chỉnh tại cuối kỳ đang xét, không phải cam kết rằng toàn vận đơn đã kết thúc.

| Mã quy tắc | Điều kiện đã kiểm chứng | Kết quả phải ghi nhận trong hồ sơ VD-270 | Việc còn mở hoặc xử lý ngoại lệ |
|---|---|---|---|
| QT-01 | PX-270 xác nhận đủ dòng hàng tại khu chờ | Trục xuất kho hoàn tất theo phạm vi phiếu; truy vết nội dung đóng gói của ba kiện | Không tự tạo xác nhận tài xế nhận |
| QT-02 | BK-01 chấp nhận K-271, K-272; BK-02 có bằng chứng hợp lệ cho K-273 | Giữ hai lần bàn giao và xác nhận thực nhận riêng; K-273 có thời điểm nghiệp vụ 08:35, thời điểm nhận dữ liệu 09:10 | Trước khi BK-02 được kiểm tra, hiển thị thiếu mắt xích thay vì tự nhận đủ |
| QT-03 | POD-01 xác nhận hai kiện tại LG-01 | K-271, K-272 đã giao; VD-270 giao một phần; COD phải thu LG-01 là 600.000 đồng | K-273 còn mở với COD phân bổ 300.000 đồng; không tính là thu thiếu của LG-01 |
| QT-04 | TH-01 hợp lệ ghi 600.000 đồng | Thu đủ LG-01; nghĩa vụ nộp phát sinh 600.000 đồng; gửi lại TH-01 không tăng thực thu | Nếu số tiền hoặc phạm vi khác với bản đã xác nhận, mở xác minh thay vì ghi đè |
| QT-05 | NP-01 đã xác nhận và phân bổ 590.000 đồng vào CK-01 | Đã nộp đối ứng 590.000 đồng; thiếu nộp 10.000 đồng | CK-01 còn chênh lệch; cước 45.000 đồng vẫn ở kỳ riêng, không tự bù trừ |

Các lựa chọn thiết kế cần giải thích khi nghiệm thu:

1. **Giữ mức chi tiết khác nhau:** phiếu xuất quản lý dòng hàng, bàn giao/POD quản lý kiện, thu tiền gắn lần giao. Nhờ bảng nội dung đóng gói và các khóa liên kết, người xử lý lần ngược được số tiền tới đúng hai kiện đã giao mà không coi ba kiện đã xuất là ba kiện đã giao.
2. **Giữ nhiều trục trạng thái:** kết quả xuất đủ, giao một phần, thu đủ lần giao và nộp thiếu có thể cùng đúng. Bộ phận kho không phải đảo kết quả xuất chỉ để phản ánh một ngoại lệ tiền tại bộ phận đối soát.
3. **Giữ hai thời điểm và dấu vết gửi lại:** BK-02 đến muộn vẫn bổ sung lịch sử hợp lệ, không làm vị trí hiện tại lùi về khu chờ. Bản gửi lại TH-01 chỉ được tính một lần nên không tạo thêm nghĩa vụ nộp giả.
4. **Đóng đúng phạm vi:** có thể hoàn tất đối chiếu thu của LG-01 nhưng chưa đóng VD-270 hoặc chênh lệch CK-01. Người xử lý phải xem được căn cứ và việc còn mở, không chỉ một nhãn “hoàn tất”.

## 5. Xây quy tắc chuyển trạng thái từ bằng chứng, không từ tên chứng từ

### 5.1. Tách các trục trạng thái

Một nhãn tổng hợp như “hoàn tất” dễ che khuất nghĩa vụ còn mở. Nên xác định ít nhất các trục sau:

| Trục | Ví dụ trạng thái | Bằng chứng/điều kiện đóng phù hợp |
|---|---|---|
| Thực hiện kho | Chờ xuất, xuất một phần, đã xuất theo phạm vi phiếu | Xác nhận số lượng thực xuất tại điểm chốt quy định |
| Bàn giao giữ hàng | Chờ nhận, nhận một phần, nhận đủ, có ngoại lệ | Các dòng thực nhận và xác nhận của bên nhận |
| Giao người nhận | Chưa giao, giao một phần, giao đủ, đang hoàn | Kết quả từng kiện và POD theo quy trình |
| Thu COD | Chưa đến hạn thu, cần thu, thu đủ, thu thiếu, cần xác minh | Khoản phải thu của lần giao và giao dịch thực thu hợp lệ |
| Nộp/chuyển COD | Chưa nộp, nộp một phần, đã đối ứng đủ, có chênh lệch | Giao dịch tiền được xác nhận và phân bổ vào đúng nghĩa vụ |
| Đồng bộ/chất lượng hồ sơ | Đã đồng bộ, chờ đồng bộ, thiếu sự kiện, chờ xác minh | Nhật ký sự kiện, bằng chứng liên quan và kết quả xử lý ngoại lệ |

Các trạng thái trên là gợi ý phân tích, cần đổi theo thuật ngữ của doanh nghiệp. Không nhất thiết hiển thị tất cả trên mọi màn hình, nhưng người vận hành phải xem được vì sao hồ sơ chưa đóng.

Với `VD-270`, “giao một phần; thu đủ cho LG-01; nộp thiếu 10.000 đồng” là một kết quả nhất quán. Ép thành một trạng thái duy nhất “đã thanh toán” hoặc “chưa hoàn tất” sẽ làm mất thông tin cần xử lý.

### 5.2. Quy tắc cho các sự kiện hay gây nhầm lẫn

**Lập vận đơn:** tạo yêu cầu vận chuyển. Không tạo xác nhận nhận kiện, bút toán thu tiền hay POD.

**Xác nhận bảng kê:** chỉ chuyển trách nhiệm cho những dòng được chấp nhận và theo thời điểm hiệu lực đã xác định. Với dòng thiếu, hệ thống giữ bên đang chịu trách nhiệm theo quy trình và mở việc xác minh. Không tự kết luận lỗi của bên nào chỉ vì dữ liệu thiếu.

**Xác nhận phiếu xuất:** chỉ tác động các số lượng và vị trí theo nghiệp vụ xuất đã đặc tả. Không tự hoàn tất bàn giao bên ngoài nếu chưa có bằng chứng tương ứng. Nếu doanh nghiệp dùng một thao tác để xác nhận cả xuất và bàn giao, cần nêu rõ hai kết quả, điều kiện từng kết quả và cách xử lý khi chỉ một phần thành công.

**Ghi nhận giao thành công:** cần danh sách kiện, lần giao, người nhận/xác nhận theo quy trình và POD phù hợp. Trạng thái vận đơn tổng hợp từ kết quả các kiện còn hiệu lực. Khi giao một phần, phần còn lại tiếp tục ở trạng thái phù hợp, không bị đóng theo đầu vận đơn.

**Ghi nhận thu tiền:** cần số thực thu, phương thức, người thu, lần giao và mã giao dịch. POD không thay cho biên nhận tiền nếu POD không ghi nhận việc thu. Một lần giao thành công vẫn có thể có ngoại lệ thu tiền cần xử lý riêng.

**Chốt COD:** cần đối chiếu khoản phải nộp/chuyển, giao dịch tiền và phân bổ. Nếu quy trình có cho phép chốt có chênh lệch, phải phân biệt với “đã đủ tiền”, kèm phê duyệt và khoản còn phải xử lý. Không xóa chênh lệch khỏi lịch sử.

### 5.3. Sửa sai có dấu vết

Sau khi chứng từ đã xác nhận hoặc đã dùng cho đối soát, sửa trực tiếp số lượng, số tiền hay mã kiện có thể khiến các bộ phận cùng nhìn một mã nhưng hiểu hai nội dung khác nhau. Cần xác định:

- Nội dung nào còn được sửa khi nháp; nội dung nào phải lập điều chỉnh hoặc phiên bản mới.
- Ai có quyền đề nghị và ai có quyền duyệt.
- Lý do, giá trị trước/sau, thời điểm hiệu lực và các hồ sơ bị ảnh hưởng.
- Cách thông báo cho ca kho, giao nhận và đối soát đang sử dụng chứng từ.

Ví dụ thu nhầm 620.000 đồng cho lần giao phải thu 600.000 đồng: ghi nhận thực thu 620.000 đồng và mở khoản thừa cần xử lý; không sửa biên nhận thành 600.000 đồng nếu thực tế chưa hoàn lại 20.000 đồng. Khi có hoàn tiền được duyệt, ghi giao dịch hoàn riêng và liên kết với giao dịch gốc.

## 6. Các tình huống ngoại lệ cần thiết kế ngay từ đầu

### 6.1. Quét trùng và gửi lại dữ liệu

Máy quét có thể phát cùng một sự kiện nhiều lần khi người dùng bấm lại hoặc thiết bị gửi lại sau mất kết nối. Nếu mỗi bản tin đều tăng số nhận, số kiện trên bảng kê sẽ vượt hàng thực tế; nếu mỗi lần gửi lại biên nhận đều tăng COD thực thu, hệ thống sẽ tạo ra tiền không có thật.

Cần tách:

- **Cùng sự kiện được gửi lại:** cùng mã sự kiện hoặc cùng tham chiếu giao dịch được quy trình nhận diện là bản gửi lại. Chỉ tính một lần vào số lượng hoặc tiền, nhưng vẫn truy vết được các lần nhận dữ liệu.
- **Sự kiện nghiệp vụ mới:** cùng một kiện được quét nhận tại chặng kế tiếp hoặc cùng nhân viên giao lại vào lần khác. Không loại chỉ vì trùng mã kiện.
- **Hai ghi nhận mâu thuẫn:** cùng kiện, cùng lần bàn giao nhưng một bản nhận đủ, một bản từ chối. Đưa vào xác minh, không mặc định lấy bản mới nhất.

Quy tắc chống tính trùng phải dựa trên danh tính sự kiện và phạm vi nghiệp vụ, không chỉ dựa trên khoảng thời gian gần nhau. Một cảnh báo quét trùng nên giúp nhân viên biết kiện đã có trong bảng kê nào, thay vì chỉ báo lỗi chung làm họ tạo mã mới.

### 6.2. Cập nhật sai thứ tự

Trong ví dụ, dữ liệu nhận K-273 lúc 08:35 về sau dữ liệu quét trung chuyển lúc 08:50. Cần lưu riêng thời điểm nghiệp vụ và thời điểm hệ thống tiếp nhận. Tuy nhiên, giờ do thiết bị ghi có thể sai; thời điểm nghiệp vụ không phải lý do để bỏ qua kiểm tra chuỗi bàn giao, người xác nhận và sai lệch đồng hồ.

Cách xử lý nên được đặc tả theo kết quả vận hành:

1. Khi thiếu mắt xích, hiển thị thiếu dữ liệu/chờ xác minh thay vì tự tạo xác nhận bàn giao.
2. Khi bản ghi đến muộn, kiểm tra quan hệ kiện, chuyến, hai bên và bằng chứng.
3. Nếu chuỗi hợp lệ, bổ sung lịch sử tại vị trí phù hợp; không làm kiện đang ở chặng sau bị lùi về “mới nhận kho” chỉ vì bản tin nhận kho đến sau.
4. Nếu mâu thuẫn với một bàn giao đã xác nhận, giữ ngoại lệ để người có thẩm quyền giải quyết.

Báo cáo chốt ca cần nêu thời điểm cắt dữ liệu. Khi dữ liệu đến muộn làm thay đổi số đã báo cáo, phải thấy được điều chỉnh sau chốt, không âm thầm thay số cũ mà không giải thích.

### 6.3. Mất kết nối khi bàn giao hoặc giao hàng

Mất kết nối là tình trạng kỹ thuật, không chứng minh hàng chưa được giao hoặc đã được giao. Phân tích cần làm rõ công việc nào được phép thực hiện ngoại tuyến và công việc nào phải chờ xác minh:

- Thiết bị lưu mã kiện, lần giao/bàn giao, người thao tác, thời điểm nghiệp vụ, số tiền và bằng chứng nào?
- Nhân viên tại hiện trường nhìn thấy “đã lưu trên thiết bị” hay “đã được trung tâm xác nhận”?
- Sau đồng bộ, xử lý ra sao nếu kiện đã được phân công cho người khác hoặc chứng từ đã bị hủy?
- Nếu thiết bị gửi lại nhiều lần, số lượng và tiền có giữ nguyên không?
- Có đường xử lý chứng từ dự phòng được phê duyệt và nhập bù có nguồn gốc không?

Không tạo giao dịch thu tiền thứ hai chỉ vì màn hình chưa nhận được phản hồi cho giao dịch đầu. Cũng không khóa vĩnh viễn cả hồ sơ khi chỉ một bằng chứng cần được bổ sung; cần chỉ rõ phần đã ghi nhận và phần chờ xác minh để ca tiếp theo tiếp tục công việc an toàn.

### 6.4. Lệch tiền thu hộ

Trước khi xử lý, xác định lệch ở bước nào:

| Loại lệch | So sánh | Hướng xác minh ban đầu |
|---|---|---|
| Thu người nhận thiếu/thừa | Thực thu so với COD phải thu của lần giao | Phạm vi kiện đã giao, phiên bản COD, biên nhận, khoản trả trước hoặc điều chỉnh được duyệt |
| Nộp tiền thiếu/thừa | Tiền đơn vị nhận đã đối ứng so với nghĩa vụ nộp của người thu | Giao dịch nộp, thời điểm cắt, tham chiếu phân bổ, tiền còn giữ và khoản điều chỉnh được phép |
| Chuyển người bán thiếu/thừa | Tiền người bán được ghi nhận so với khoản phải chuyển theo đối soát | Phân bổ giao dịch, khoản khấu trừ được chấp thuận, trạng thái xử lý ngân hàng |
| Lệch do hồ sơ | Báo cáo các hệ thống không khớp dù chưa chứng minh lệch tiền thực | Sự kiện trùng, dữ liệu chưa đồng bộ, sai mã vận đơn, phân bổ một khoản vào hai nghĩa vụ |

Bảng kê COD phải thể hiện rõ phạm vi kỳ, các giao dịch đưa vào và các khoản còn mở. Một khoản chuyển gộp cho nhiều vận đơn cần bảng phân bổ; một vận đơn được thanh toán qua nhiều giao dịch cần cộng phần đã đối ứng hợp lệ. Không chỉ so tổng cuối cùng, vì hai khoản sai ngược chiều có thể làm tổng trông như khớp.

## 7. Tiêu chí nghiệm thu gắn với chứng từ và bằng chứng

Các tiêu chí dưới đây dùng để kiểm tra kết quả nghiệp vụ, không ràng buộc một kiến trúc kỹ thuật cụ thể.

| Tình huống kiểm tra | Kết quả cần quan sát |
|---|---|
| Chỉ tạo vận đơn và in nhãn cho 3 kiện | Hệ thống có yêu cầu vận chuyển; không tự tạo xác nhận thực nhận, POD hoặc thực thu COD |
| PX-270 đã xác nhận theo điểm chốt khu chờ, chưa có bên vận chuyển nhận | Theo dõi được nghiệp vụ xuất; chưa báo đã bàn giao bên vận chuyển |
| BK-01 dự kiến 3 kiện nhưng bên nhận chấp nhận 2 | Chỉ K-271, K-272 chuyển sang đã nhận theo BK-01; K-273 còn ngoại lệ; tổng dự kiến và thực nhận cùng tồn tại |
| Cùng sự kiện nhận K-271 được gửi lại | Số nhận không tăng lần hai; vẫn xem được nguồn sự kiện và lịch sử gửi lại |
| K-271 được bàn giao hợp lệ tại chặng kế tiếp | Sự kiện mới được ghi nhận trong đúng bảng kê/chặng; không loại do đã từng quét mã kiện này |
| Sự kiện nhận K-273 đến trung tâm sau sự kiện trung chuyển | Lịch sử lưu hai thời điểm; không tự lùi trạng thái hiện tại; dữ liệu thiếu/mâu thuẫn được nhận diện và xử lý theo quy tắc |
| LG-01 có POD cho K-271, K-272 và thất bại với K-273 | Vận đơn giao một phần; POD truy về đúng hai kiện; COD phải thu LG-01 là 600.000 đồng, phần K-273 vẫn theo dõi riêng |
| Biên nhận thu 600.000 đồng được gửi lại sau mất kết nối | Thực thu vẫn 600.000 đồng, không thành 1.200.000 đồng; nhân viên nhìn thấy trạng thái đồng bộ |
| Có thực thu 600.000 đồng nhưng nộp đối ứng 590.000 đồng | Thể hiện thiếu nộp 10.000 đồng và khoản cần xử lý; không đổi kết quả giao hai kiện, không tự trừ cước |
| Chỉ lập bảng kê đối soát hoặc lệnh chuyển đang chờ | Không báo tiền đã được bên hưởng nhận đủ; hiển thị đúng bước đang chờ |
| Sửa COD sau khi đã có biên nhận | Người dùng không được âm thầm ghi đè chứng từ đã xác nhận; có điều chỉnh, thẩm quyền và liên kết hồ sơ bị ảnh hưởng |
| Chứng từ dự kiến được hủy trước khi có nhận thực tế | Không còn được dùng làm căn cứ tiếp nhận; nếu đã có sự kiện thực tế liên quan, chuyển xử lý ngoại lệ thay vì xóa lịch sử |

Có thể diễn đạt một tiêu chí thành kịch bản cụ thể:

```text
Cho trước:
- VD-270 gồm K-271, K-272, K-273 với phân bổ COD đã duyệt.
- LG-01 chỉ giao thành công K-271 và K-272.
- TH-01 ghi thực thu 600.000 đồng, chưa có giao dịch nộp được đối ứng.

Khi:
- Người đối soát mở hồ sơ LG-01.

Thì:
- Thấy COD phải thu và thực thu đều bằng 600.000 đồng.
- Thấy nghĩa vụ nộp 600.000 đồng vẫn mở.
- Không thấy vận đơn được đánh dấu giao đủ 3 kiện.
- Có thể truy từ số tiền về TH-01, LG-01, POD-01 và hai kiện đã giao.
```

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Có PX đã xác nhận nên báo “đã giao khách” | Nhầm điểm chốt xuất kho với điểm chốt giao người nhận; kiện còn khu chờ có thể biến mất khỏi danh sách cần bàn giao | Sai: lấy PX làm POD. Đúng: PX chỉ đóng nghiệp vụ xuất đã định; giao khách cần POD đúng lần giao và phạm vi kiện |
| BK dự kiến 40 kiện, nhận 39 nhưng đánh dấu cả 40 đã nhận | Dùng trạng thái đầu bảng thay kết quả từng dòng; chuyển sai trách nhiệm giữ kiện còn thiếu | Lưu cả dự kiến 40 và thực nhận 39; chốt có chênh lệch, chỉ chuyển 39 dòng đã chấp nhận; giữ dòng còn lại để xác minh |
| POD ghi mỗi mã vận đơn nên mặc định giao đủ mọi kiện | Không định nghĩa phạm vi bằng chứng; giao hai trong ba kiện vẫn bị đóng toàn bộ | Bổ sung danh sách kiện đã nhận, lần giao và xác nhận theo quy trình; nếu POD thiếu phạm vi thì chờ xác minh, không tự chọn “đủ” |
| Cứ nhận bản tin quét/thu tiền là cộng thêm số lượng hoặc COD | Nhầm lần gửi dữ liệu với sự kiện thực tế; mất kết nối và gửi lại làm tăng số nhận hoặc tiền không có thật | Nhận diện sự kiện theo mã và phạm vi; cùng TH-01 gửi lại vẫn 600.000 đồng, còn quét ở chặng mới có sự kiện mới được giữ |
| Tin đến sau luôn ghi đè trạng thái hiện tại | Không tách thời điểm nghiệp vụ, thời điểm nhận và bằng chứng; kiện tại trung chuyển bị kéo về trạng thái nhận kho | Kiểm tra sự kiện đến muộn, chèn vào lịch sử nếu hợp lệ; giữ trạng thái hiện tại phù hợp với chuỗi đã xác minh và mở ngoại lệ nếu mâu thuẫn |
| Có bảng kê COD hoặc lệnh chuyển là báo người bán đã nhận đủ | Nhầm danh sách đối soát/yêu cầu chuyển với tiền thực tế và phân bổ; đóng sớm khoản còn phải chuyển | Chỉ xác nhận đủ khi giao dịch tiền đã được nguồn có thẩm quyền ghi nhận và đối ứng đúng nghĩa vụ; giữ trạng thái chờ khi lệnh còn xử lý |
| Thu 600.000 đồng, nộp 590.000 đồng nhưng sửa thực thu xuống 590.000 đồng cho khớp | Xóa dấu vết khoản tiền đã thu và che thiếu nộp; báo cáo giao nhận và đối soát không còn truy vết được | Giữ TH-01 là 600.000 đồng, NP-01 là 590.000 đồng; mở thiếu nộp 10.000 đồng, điều chỉnh/khấu trừ chỉ khi được duyệt và có bản ghi riêng |

## Bài thực hành

Bốn bài dưới đây độc lập, không cộng số liệu giữa các bài hoặc với sản phẩm mẫu. Đều dùng hàng thông thường, hồ sơ được phép truy cập; các khoản không nêu thì không tự bổ sung.

### Bài 1. Xác định giới hạn chứng minh của chứng từ

Hồ sơ VD-510 gồm một kiện K-511. Vận đơn đã tạo; PX-510 đã xác nhận khi hàng vào khu chờ; BK-510 mới là danh sách dự kiến, chưa có bên nhận xác nhận; bảng kê cước 30.000 đồng vừa lập, chưa có giao dịch tiền. Không có POD.

**Đầu ra:** Lập bảng bốn dòng tương ứng vận đơn, phiếu xuất, bảng kê bàn giao và bảng kê cước. Mỗi dòng ghi một kết luận được phép và một kết luận chưa có căn cứ; cuối bảng xác định kiện đã được chứng minh đang ở khâu nào.

### Bài 2. Phân biệt gửi lại với sự kiện mới

Trong cùng ca, nhật ký hợp lệ có các dòng sau. Cùng mã sự kiện là cùng nội dung được gửi lại; các dòng khác mã không mâu thuẫn.

| Mã sự kiện | Nghiệp vụ và phạm vi | Số lần hệ thống nhận bản tin |
|---|---|---:|
| EVT-61 | Bên nhận xác nhận K-611 trong BK-611 tại kho A | 3 |
| EVT-62 | Bên nhận tại trung chuyển B xác nhận K-611 trong BK-612 | 1 |
| TH-611 | Thực thu 180.000 đồng cho LG-611, có biên nhận hợp lệ | 2 |

**Đầu ra:** Ghi số sự kiện bàn giao có hiệu lực, số kiện được tính thực nhận trên từng bảng kê và tổng thực thu. Viết hai quy tắc nghiệm thu phân biệt gửi lại với bàn giao chặng mới, đồng thời chỉ rõ lịch sử nào cần giữ.

### Bài 3. Chốt trạng thái khi dữ liệu về sai thứ tự

K-711 được bên nhận xác nhận trong BK-711 lúc 09:05 trên thiết bị ngoại tuyến. Sự kiện quét tại trung chuyển B lúc 09:30 về trung tâm lúc 09:31; bản ghi BK-711 về lúc 10:00. Khi về, BK-711 có đúng kiện, hai bên, chuyến, bằng chứng và giờ thiết bị đã được kiểm tra hợp lệ; không có bàn giao mâu thuẫn.

**Đầu ra:** Lập bảng kết quả tại 09:31 và 10:00, phân biệt “có sự kiện đến B” với “chuỗi bàn giao đã xác minh”. Viết một tiêu chí Given–When–Then cho bản ghi đến muộn hợp lệ và một nhánh ngoại lệ nếu bản đến muộn lại tham chiếu chứng từ đã hủy trước thời điểm bàn giao.

### Bài 4. Tổng hợp chứng từ, hàng và hai chênh lệch COD

Không cộng số liệu của bài tập này với tình huống `DH-270`.

Đơn `DH-410` được đóng thành hai kiện `K-411` và `K-412` thuộc vận đơn `VD-410`. COD phân bổ đã được duyệt lần lượt là 200.000 đồng và 250.000 đồng. Cho phép giao từng kiện; cước do người gửi trả riêng; không có trả trước, khấu trừ hoặc điều chỉnh COD.

Tại thời điểm cắt dữ liệu:

- Phiếu xuất `PX-410` xác nhận đủ dòng hàng của hai kiện theo điểm chốt của kho.
- Bảng kê `BK-410` dự kiến hai kiện, bên nhận mới xác nhận `K-411`; `K-412` được xác minh vẫn ở khu chờ của kho.
- Lần giao `LG-410-1` có POD hợp lệ chỉ cho `K-411`.
- Biên nhận `TH-410-1` ghi thực thu 195.000 đồng cho lần giao đó. Không có khoản thu bổ sung được xác nhận.
- Bảng kê COD ghi số phải thu 200.000 đồng và số thực thu 195.000 đồng.
- Một giao dịch nộp 195.000 đồng đã được bên nhận tiền xác nhận và phân bổ đầy đủ vào nghĩa vụ nộp khoản thực thu này. Quy trình bài tập yêu cầu nộp toàn bộ tiền thực thu; phần thu thiếu phải mở riêng.
- Một nhân viên đề nghị đánh dấu vận đơn “giao đủ, đủ tiền” vì đã có phiếu xuất, POD và chứng từ nộp tiền.

Hãy trả lời:

1. Chứng từ nào chứng minh phạm vi xuất kho, phạm vi bàn giao, phạm vi giao thành công và tiền đã nộp?
2. Trạng thái hàng của hai kiện nên là gì? Có đủ căn cứ nói K-412 đã mất không?
3. Có thu thiếu không? Có nộp thiếu khoản thực thu không? Tính từng chênh lệch.
4. Vì sao không chấp nhận đề nghị “giao đủ, đủ tiền”? Cần giữ những khoản việc nào còn mở?
5. Nếu bản tin `TH-410-1` được gửi lại hai lần, số thực thu phải thay đổi ra sao?

**Đầu ra:** Trả lời đủ năm câu; trình bày riêng trạng thái kiện, chênh lệch thu, chênh lệch nộp và các việc còn mở để người đối soát kiểm tra được căn cứ.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Bài 1

| Chứng từ | Được phép kết luận | Chưa có căn cứ kết luận |
|---|---|---|
| VD-510 | Có yêu cầu vận chuyển cho K-511 | Đơn vị vận chuyển đã nhận hàng |
| PX-510 | Đã xác nhận xuất vào khu chờ theo điểm chốt | Đã bàn giao tài xế hoặc giao khách |
| BK-510 dự kiến | Có kế hoạch bàn giao một kiện | Bên nhận đã chấp nhận giữ kiện |
| Bảng kê cước | Có danh sách khoản cước 30.000 đồng được lập | Đã thu hoặc nhận được 30.000 đồng |

Khâu đã chứng minh là hàng vào khu chờ theo PX-510. Không có xác nhận bàn giao/POD nên không nâng trạng thái vượt khâu đó chỉ bằng sự tồn tại các chứng từ dự kiến.

### Bài 2

Có **hai sự kiện bàn giao** có hiệu lực: EVT-61 và EVT-62. BK-611 nhận một kiện; BK-612 nhận một kiện ở chặng sau, không phải hai kiện vật lý khác nhau. TH-611 ghi thực thu **180.000 đồng**, không phải 360.000 đồng.

- Given EVT-61 đã được tính cho BK-611, When nhận lại cùng mã và nội dung hai lần, Then BK-611 vẫn nhận một kiện và xem được ba lần tiếp nhận dữ liệu. Vì gửi lại không tạo bàn giao mới.
- Given K-611 đã nhận tại A, When EVT-62 xác nhận hợp lệ tại B trong BK-612, Then ghi thêm mắt xích B và giữ mắt xích A. Vì cùng mã kiện ở hai chặng không đồng nghĩa cùng sự kiện.

Giữ nguồn, thời điểm nghiệp vụ/tiếp nhận và liên kết các lần gửi lại với sự kiện gốc để điều tra mà không cộng trùng hàng/tiền.

### Bài 3

| Thời điểm kiểm tra | Kết quả quan sát | Phần chưa được suy ra |
|---|---|---|
| 09:31 | Có sự kiện quét K-711 tại B; trung tâm còn thiếu BK-711, gắn cờ thiếu mắt xích | Không tự tạo xác nhận nhận tại 09:05 chỉ từ quét B |
| 10:00 | BK-711 đã xác minh; lịch sử nhận 09:05 rồi đến B 09:30; lưu thời điểm nhận dữ liệu BK là 10:00 | Không lùi trạng thái hiện tại về nhận tại kho vì BK đến sau |

Given trung tâm đã có quét tại B và còn thiếu BK-711, When BK-711 đến muộn và vượt các kiểm tra đã nêu, Then bổ sung mắt xích nhận 09:05, gỡ cờ thiếu mắt xích và giữ kết quả hiện tại phù hợp chuỗi đã xác minh. Cần cả bằng chứng và phạm vi đúng, không chỉ sắp theo giờ thiết bị.

Nếu BK tham chiếu chứng từ đã hủy trước khi bàn giao, giữ bản đến muộn trong hồ sơ ngoại lệ, không tự công nhận chuyển trách nhiệm hoặc xóa quét tại B. Người có thẩm quyền phải đối chiếu bằng chứng thực tế và quyết định xử lý có dấu vết vì chứng từ hủy làm điều kiện tiếp nhận không còn tự động hợp lệ.

### Bài 4

1. `PX-410` xác nhận nghiệp vụ xuất theo phạm vi phiếu; `BK-410` xác nhận bàn giao thực nhận một kiện; POD của `LG-410-1` xác nhận giao `K-411`; giao dịch nộp đã xác nhận và phân bổ chứng minh nộp 195.000 đồng. Mỗi kết luận có phạm vi riêng.
2. `K-411` đã bàn giao và giao thành công. `K-412` chưa bàn giao, còn ở khu chờ theo dữ kiện, nên không kết luận mất. Vận đơn mới giao một phần.
3. COD phải thu lần này là 200.000 đồng. Chênh lệch thu bằng 195.000 − 200.000 = −5.000 đồng, tức thu thiếu 5.000 đồng. Nghĩa vụ nộp khoản thực thu là 195.000 đồng và đã nộp đối ứng 195.000 đồng, nên chênh lệch nộp bằng 0. Hai kết luận này không mâu thuẫn.
4. Vẫn còn `K-412` cần bàn giao/giao tiếp theo quy trình và khoản thu thiếu 5.000 đồng cần xử lý có thẩm quyền. Phần COD 250.000 đồng của `K-412` chưa trở thành khoản thu thiếu tại lần giao này. Hồ sơ nộp đủ khoản thực thu không đóng thay hai việc còn mở đó.
5. Nếu là cùng sự kiện/giao dịch gửi lại, số thực thu vẫn 195.000 đồng; không tăng thành 390.000 hoặc 585.000 đồng. Các lần nhận lại dữ liệu chỉ bổ sung dấu vết đồng bộ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng một mã đơn hàng trên bốn chứng từ chưa đủ để kết luận chúng cùng một phạm vi hàng và tiền?
2. “Bảng kê đã chốt có chênh lệch” khác “mọi dòng đã nhận đủ” ở điểm nào?
3. Vì sao POD ghi “đã nhận hàng” nhưng không chỉ ra kiện có thể chưa đủ cho vận đơn nhiều kiện?
4. Tại sao không nên nhận diện quét trùng chỉ bằng việc hai lần quét ở gần nhau về thời gian?
5. Nếu sự kiện đến muộn làm thay đổi báo cáo đã chốt ca, cần giữ thông tin gì để người đọc không hiểu sai số cũ?
6. Khi doanh nghiệp cho phép chốt đối soát có chênh lệch được duyệt, vì sao vẫn không nên hiển thị “đã đủ tiền”?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Một đơn có thể chia nhiều đợt, vận đơn, kiện và lần giao. Cần khóa đúng cấp và đường liên kết dòng hàng–kiện–lần bàn giao/lần giao–giao dịch tiền; mã đơn chung chỉ thể hiện quan hệ tham chiếu chứ không chứng minh cùng phạm vi đã hoàn tất.
2. Chốt có chênh lệch là xác nhận kết quả kiểm đếm, bao gồm dòng thiếu/từ chối còn mở. Nhận đủ mọi dòng đòi từng dòng trong phạm vi đều được chấp nhận; trạng thái đầu bảng không thay thế xác nhận từng dòng.
3. Người nhận có thể chỉ nhận một phần. Nếu POD không xác định các kiện được chấp nhận, hệ thống không có căn cứ tổng hợp giao đủ hay tính COD đúng phạm vi; cần bổ sung hoặc xác minh bằng chứng theo quy trình.
4. Hai lần gần nhau có thể là thao tác mới hợp lệ, còn bản gửi lại sau mất mạng có thể đến rất muộn. Danh tính sự kiện và phạm vi nghiệp vụ mới quyết định có tính thêm hay không, tránh vừa loại nhầm vừa cộng trùng.
5. Giữ thời điểm cắt dữ liệu, thời điểm nghiệp vụ và tiếp nhận sự kiện, phiên bản/kết quả báo cáo trước chốt và điều chỉnh sau chốt cùng lý do. Nhờ đó người đọc phân biệt số biết tại lúc chốt với số đã được bổ sung sau đó.
6. Quyết định chốt công việc đối soát không làm tiền thiếu tự xuất hiện. Phải hiển thị chốt có chênh lệch, phê duyệt và khoản cần xử lý để không xóa nghĩa vụ còn tồn tại hoặc báo sai cho người hưởng tiền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi loại chứng từ có điểm chốt rõ: lập, xác nhận hay giao dịch thực tế; không dùng tên biểu mẫu để suy ra kết quả khác.
- [ ] Truy từ dòng phiếu xuất qua nội dung đóng gói tới đúng kiện, vận đơn và lần giao được kiểm tra.
- [ ] Bảng kê giữ được cả số dự kiến, số thực nhận và kết quả từng dòng; dòng thiếu không tự chuyển trách nhiệm.
- [ ] POD chỉ rõ phạm vi kiện đã giao và lần giao; giao một phần không đóng các kiện còn mở.
- [ ] COD phải thu được tính theo phân bổ/phạm vi giao đã duyệt, không chia lại tùy ý và không tự trộn cước.
- [ ] Biên nhận thu, nghĩa vụ nộp và tiền nộp đã đối ứng có số riêng; tính ra được cả chênh lệch thu và nộp.
- [ ] Gửi lại cùng sự kiện không tăng hàng/tiền; sự kiện hợp lệ cùng kiện ở chặng khác vẫn được ghi nhận.
- [ ] Sự kiện đến muộn lưu hai thời điểm, kiểm tra bằng chứng và không tự lùi trạng thái hiện tại theo thứ tự tin đến.
- [ ] Thiết bị ngoại tuyến phân biệt đã lưu cục bộ với đã đồng bộ/xác nhận; bản ghi mâu thuẫn hoặc tham chiếu chứng từ hủy có luồng xác minh.
- [ ] Chứng từ đã xác nhận chỉ điều chỉnh có thẩm quyền và giữ giá trị trước/sau, lý do, nguồn cùng hồ sơ bị ảnh hưởng.
- [ ] Chốt ca/đối soát thể hiện phạm vi kỳ, thời điểm cắt, khoản còn mở và điều chỉnh sau chốt; không lấy tổng khớp để che sai từng dòng.
- [ ] Màn hình/báo cáo chỉ hiển thị chứng từ và bằng chứng được phép cho vai trò tương ứng; dữ liệu minh họa nghiệm thu không dùng thông tin cá nhân thật.

## Kết luận

Vận đơn tổ chức yêu cầu vận chuyển; bảng kê bàn giao ghi nhận việc chuyển giữ hàng theo phạm vi được chấp nhận; phiếu xuất kiểm soát nghiệp vụ xuất của kho; chứng từ thanh toán và đối soát theo dõi nghĩa vụ cùng dòng tiền. Chất lượng phân tích nằm ở chỗ nối đúng các chứng từ mà vẫn giữ ranh giới của chúng.

Một thiết kế đáng tin cậy cho phép trả lời đồng thời: hàng nào đã xuất, kiện nào ai đang giữ, lần giao nào giao được phần nào, khoản tiền nào đã thu và đã nộp/chuyển đến đâu. Khi có giao một phần, quét trùng, dữ liệu đến muộn hoặc lệch COD, hệ thống phải giữ được những câu trả lời riêng đó cùng bằng chứng và các ngoại lệ còn mở.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra thuật ngữ, mức chi tiết và cấu trúc trao đổi chứng từ. Điểm chốt, cách phân bổ COD và quy tắc nghiệm thu trong bài là giả định vận hành cần được doanh nghiệp xác nhận, không phải quy định pháp lý được suy ra từ các chuẩn này.

1. [GS1 Standards: Logistic Label và SSCC](https://www.gs1.org/standards)  
   Tra hướng dẫn nhãn logistics và mã định danh đơn vị logistics để phân biệt một đơn vị vật lý được theo dõi với số đơn hàng hoặc hồ sơ vận chuyển.
2. [UNECE/UN/CEFACT: UN/EDIFACT DESADV và RECADV](https://unece.org/trade/uncefact)  
   Tra thông điệp thông báo gửi hàng và thông báo nhận hàng để đối chiếu dữ liệu dự kiến với dữ liệu nhận thực tế, tham chiếu và chênh lệch ở mức dòng.
3. [UNECE/UN/CEFACT: UN/EDIFACT INVOIC và REMADV](https://unece.org/trade/uncefact)  
   Tra cấu trúc hóa đơn và thông báo thanh toán để tách nội dung yêu cầu/đối chiếu thanh toán khỏi bằng chứng giao dịch tiền đã được ghi nhận; thông báo không tự chứng minh bên hưởng đã nhận đủ tiền.
