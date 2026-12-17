# Phân tích hàng đặt trước, hàng chờ bổ sung và hàng có ngày giao dự kiến

> Một sản phẩm được phép nhận đơn không có nghĩa là đang có hàng để giao. Phân tích điều kiện mở bán phải làm rõ khách đang mua quyền gì, số lượng được cam kết từ nguồn nào và mốc thời gian nào đã được thông báo cho từng dòng hàng.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt hàng đặt trước, hàng chờ bổ sung và thông tin ngày giao dự kiến mà không gộp chúng thành một trạng thái tồn kho.
- Xác định điều kiện nhận đơn, giữ chỗ và chuyển sang phân bổ hàng thực có theo từng dòng đơn hàng.
- Chuyển thông tin nguồn cung thành khoảng giao dự kiến, nhận diện thay đổi cần thông báo hoặc lấy lại lựa chọn của khách.
- Phân tích giỏ hàng hỗn hợp, thanh toán, hủy một phần và số tiền hoàn trên phần hàng chưa giao.
- Viết tiêu chí nghiệm thu cho tranh chấp suất cuối, yêu cầu gửi lại và chậm bổ sung hàng.

## 1. Ba khái niệm cần tách riêng

### 1.1. Hàng đặt trước: nhận đơn cho một đợt cung ứng trong tương lai

Hàng đặt trước, hay *pre-order*, thường được mở bán trước thời điểm sản phẩm hoặc một đợt hàng sẵn sàng xuất kho. Ví dụ: một phiên bản máy mới dự kiến về kho ngày 20/04 được nhận đơn từ ngày 02/04.

Một đợt đặt trước cần xác định ít nhất: biến thể/SKU, thời gian nhận đơn, hạn mức nhận, đợt hàng được dùng để thực hiện, điều kiện thanh toán và mức cam kết về thời gian. Một sản phẩm có thể có nhiều đợt đặt trước với hạn mức và khoảng giao khác nhau.

“Nhận đặt trước” không tự trả lời được những câu hỏi sau:

- Người mua đã có suất trong đợt hàng đầu hay mới nằm trong danh sách chờ?
- Tiền thu là toàn bộ, tiền đặt cọc hay chưa thu?
- Ngày công bố là ngày hàng về kho, ngày bắt đầu xuất hay ngày khách dự kiến nhận?
- Nếu khách hủy một phần, suất được trả lại đợt nào và tiền nào được hoàn?

### 1.2. Hàng chờ bổ sung: thiếu hàng hiện có nhưng vẫn được nhận nhu cầu

Hàng chờ bổ sung, hay *backorder*, thường là SKU đã kinh doanh nhưng số lượng sẵn bán không đủ. Doanh nghiệp có thể tiếp tục nhận đơn dựa trên nguồn bổ sung hoặc một chính sách chấp nhận chờ.

Cần phân biệt hai cách nhận:

| Cách nhận | Quyền của khách | Cách trình bày phù hợp |
|---|---|---|
| Nhận đơn trong hạn mức của đợt bổ sung đã xác nhận | Có lượng cam kết thuộc một đợt cụ thể theo chính sách | “Chờ đợt bổ sung ngày…; dự kiến nhận trong khoảng…” |
| Ghi nhận danh sách chờ khi nguồn cung chưa xác nhận | Chưa có suất hàng chắc chắn; chỉ có thứ tự hoặc quyền được mời mua | “Đăng ký chờ thông báo”, không hiển thị như đơn đã có hàng |

Không được âm thầm biến đăng ký quan tâm thành đơn hàng có nghĩa vụ thanh toán. Nếu doanh nghiệp cho thu tiền khi chưa chốt nguồn cung, phải định nghĩa riêng điều kiện, thông tin khách chấp nhận, thời hạn chờ và phương án hủy/hoàn; không mặc định đây là cùng chính sách với đơn đã có suất.

### 1.3. Ngày giao dự kiến: một thông tin về thời gian, không phải loại tồn kho

Ngày giao dự kiến có thể xuất hiện ở cả hàng sẵn có, đặt trước và chờ bổ sung. Nó phụ thuộc vào nguồn thực hiện, xử lý kho, tuyến vận chuyển, địa chỉ nhận và phương án tách chuyến.

| Trục phân tích | Ví dụ giá trị | Câu hỏi nghiệp vụ |
|---|---|---|
| Chế độ nhận đơn | Sẵn hàng / đặt trước / chờ bổ sung | Được nhận đơn theo chính sách nào? |
| Nguồn thực hiện | Kho HCM / đợt P-04 / đợt B-08 / chưa xác nhận | Dựa vào đâu để nhận số lượng này? |
| Quyền số lượng | Giữ tạm / đã cam kết / chưa được cấp suất | Khách đang có quyền với bao nhiêu đơn vị? |
| Tiến độ thực hiện | Chờ hàng / sẵn sàng xuất / đã giao một phần | Phần nào còn phải thực hiện? |
| Thông tin thời gian | Khoảng dự kiến / mốc cam kết theo chính sách | Khách đã được thông báo điều gì? |

Một dòng đặt trước đã về kho vẫn có lịch sử mua theo chính sách đặt trước, dù hiện tại có thể xuất. Ngược lại, một dòng “sẵn hàng” vẫn có thể có ngày giao dự kiến xa vì địa chỉ nhận hoặc lịch vận chuyển.

## 2. Xác định chính sách mở bán ở cấp SKU và đợt hàng

### 2.1. Hợp đồng nghiệp vụ tối thiểu

Bảng sau là khung phân tích một chính sách cụ thể, không phải danh sách trường giao diện bắt buộc.

| Nội dung phải chốt | Ví dụ quyết định rõ ràng | Mâu thuẫn cần tránh |
|---|---|---|
| Đối tượng áp dụng | SKU A-màu-đen, đợt P-04, kênh trực tuyến | Dùng hạn mức chung cho các biến thể không thay thế được nhau |
| Cửa sổ nhận đơn | Đến 23:59 ngày 10/04, múi giờ Asia/Ho_Chi_Minh | Trang vẫn cho mua sau khi đợt đã đóng |
| Nguồn và hạn mức | 10 đơn vị được phép cam kết cho P-04 | Lấy số lượng dự báo chưa được duyệt làm suất chắc chắn |
| Cách cấp suất | Hoàn tất xác nhận theo thứ tự, giữ tạm 15 phút | Nói “đã giữ chỗ” nhưng không giảm khả năng nhận đơn |
| Thanh toán | Thu đủ trước khi chuyển giữ tạm sang cam kết | Cùng một đợt nhưng không rõ người đặt cọc có giữ suất hay không |
| Giỏ hàng hỗn hợp | Tách chuyến; hiển thị lịch và phí từng nhóm | Ép chờ toàn bộ đơn nhưng vẫn hứa giao ngay hàng sẵn |
| Thay đổi và thoát chờ | Thông báo chậm; cho chọn tiếp tục hoặc hủy phần chưa giao | Tự chuyển sang đợt sau như thể khách đã đồng ý |
| Hết hạn hoặc hết suất | Chặn mua, hoặc mời đăng ký chờ riêng | Âm thầm nhận vượt hạn mức để xử lý sau |

Các ví dụ trong bài là **chính sách giả định để học phân tích**, không phải quy định pháp luật hay chính sách của một sàn cụ thể. Khi áp dụng thực tế, quyền hủy, đặt cọc và hoàn phí phải được đối chiếu với chính sách được phê duyệt và yêu cầu pháp lý tương ứng.

### 2.2. Quyết định ở thời điểm xác nhận đơn

Khả năng nhận đơn phải được kiểm tra lại với lựa chọn cuối của khách: SKU, số lượng, địa chỉ nhận, phương thức vận chuyển, phương thức thanh toán và đợt hàng. Thông tin còn suất trên trang sản phẩm chỉ có tính thời điểm, không thay thế kết quả xác nhận.

Một quyết định nhận dòng hàng có thể đi theo thứ tự:

1. SKU và kênh còn được phép bán; đợt nhận đơn còn mở.
2. Địa chỉ và phương án vận chuyển được hỗ trợ cho loại hàng này.
3. Số lượng yêu cầu không vượt giới hạn mua và lượng có thể nhận thêm.
4. Khách đã thấy lịch giao, điều kiện thanh toán và lựa chọn tách/gộp chuyến áp dụng.
5. Giá và ưu đãi của giỏ được tính lại trên phương án đã chọn.
6. Cấp giữ chỗ thành công; nếu không, trả về thay đổi để khách quyết định, không tự giảm số lượng hay đổi đợt.

Nếu đơn gồm nhiều dòng, chính sách phải nói rõ: không giữ được một dòng thì hủy toàn bộ lần xác nhận, hay cho khách chọn bỏ dòng đó rồi tính lại giỏ. Không dùng từ “thành công một phần” mà để khách tưởng cả đơn đã được nhận.

## 3. Giữ chỗ nguồn cung tương lai khác với giữ tồn kho thực có

### 3.1. Hai lượng khả dụng, hai loại quyền

Đối với một nguồn vật lý xác định, có thể mô tả lượng sẵn bán bằng:

```text
Khả dụng vật lý = max(0,
  Tồn đủ điều kiện bán
  - Lượng đã phân bổ cho đơn
  - Lượng giữ tạm còn hiệu lực
  - Dự phòng chưa được phép bán)
```

Với một đợt cung ứng tương lai:

```text
Suất còn nhận = max(0,
  Hạn mức đợt được duyệt
  - Suất đã cam kết
  - Suất giữ tạm còn hiệu lực
  - Phần hạn mức bảo lưu chưa mở bán)
```

Các thành phần trừ phải không chồng lặp. Nếu “hạn mức được duyệt” đã loại phần bảo lưu thì không trừ lại lần nữa. Đây là công thức mô tả nghiệp vụ để thống nhất cách đếm, không phải một thiết kế dữ liệu duy nhất.

Ví dụ: đợt P-04 có hạn mức 10, đã cam kết 7, không còn giữ tạm hay bảo lưu, thì còn 3 suất. Nhận thêm 2 suất làm lượng còn nhận giảm xuống 1, nhưng **không làm xuất hiện 2 sản phẩm trong kho**.

### 3.2. Các chuyển động cần theo dõi

| Sự kiện | Quyền số lượng thay đổi | Điều không được suy ra |
|---|---|---|
| Xác nhận đặt mua, đang chờ thanh toán | Tạo giữ tạm có thời hạn theo nguồn tương ứng | Chưa có nghĩa đã thu được tiền |
| Thanh toán được xác nhận khi giữ tạm còn hiệu lực | Chuyển giữ tạm thành cam kết, không trừ suất lần thứ hai | Không giữ thêm một bản sao cùng lượng |
| Hết hạn giữ tạm chưa đủ điều kiện xác nhận | Giải phóng lượng còn giữ đúng một lần | Không giải phóng cả lượng đã chuyển cam kết |
| Hủy phần chưa thực hiện được chấp nhận | Giảm cam kết/giữ chỗ đúng số lượng được hủy | Không giảm lượng đã giao của phần còn lại |
| Đợt hàng được tiếp nhận và kiểm nhận | Chuyển quyền tương lai đủ điều kiện sang phân bổ hàng thực có | Không cộng lượng này thành hàng tự do bán lần nữa |
| Thiếu hoặc hỏng khi nhận hàng | Phân bổ theo quy tắc đã công bố; nhận diện phần thiếu | Không đánh dấu đủ hàng chỉ vì nhà cung cấp báo đã gửi |

Nếu đợt có 10 suất nhưng chỉ nhận được 8 sản phẩm đạt kiểm nhận, phải xác định những dòng nào được cấp hàng và xử lý 2 suất thiếu. Quy tắc có thể theo thứ tự cam kết hợp lệ hoặc nhóm ưu tiên đã công bố. Không để nhân viên chọn tùy ý mà không có căn cứ truy vết.

### 3.3. Tranh chấp suất cuối và yêu cầu gửi lại

Giả sử chỉ còn 1 suất trong B-08, hai khách đồng thời mua 1. Kết quả hợp lệ là nhiều nhất một khách được giữ suất ấy. Khách còn lại nhận thông báo hết suất hoặc lựa chọn chờ khác đã được giải thích; không được cùng nhận xác nhận rồi mới tìm cách bù nguồn.

Nếu cùng một khách gửi lại đúng yêu cầu xác nhận do mất kết nối, kết quả phải trỏ về lần xử lý đã có: một đơn, một bộ giữ chỗ và một nghĩa vụ thanh toán. Yêu cầu mới có số lượng hoặc phương án khác không được coi là bản lặp im lặng của yêu cầu cũ.

Khi giải phóng giữ chỗ, xử lý hủy hoặc nhận thông báo thanh toán bị gửi lặp, tổng lượng không được tăng/giảm lần nữa. Cần phân biệt **lặp cùng sự kiện** với **sự kiện mới làm thay đổi số lượng**.

## 4. Từ lịch hàng về đến khoảng khách nhận

### 4.1. Không gọi mọi ngày là “ngày giao”

| Mốc | Ý nghĩa | Ví dụ thông báo không gây nhầm |
|---|---|---|
| Dự kiến hàng về | Nguồn hàng dự kiến đến nơi tiếp nhận | “Dự kiến về kho 20/04” |
| Dự kiến sẵn sàng xuất | Đã tính thời gian kiểm nhận và xử lý | “Dự kiến xuất kho từ 22/04” |
| Khoảng dự kiến khách nhận | Đã tính tuyến giao và phương án thực hiện | “Dự kiến nhận 24–25/04 tại địa chỉ đã chọn” |
| Mốc đã cam kết theo chính sách | Mốc mà doanh nghiệp nhận trách nhiệm cụ thể | Nêu rõ mốc, điều kiện và cách xử lý nếu không đạt |

Một cách tính minh họa:

```text
Ngày sẵn sàng xuất = Ngày hàng đạt điều kiện tiếp nhận + Thời gian xử lý
Khoảng nhận dự kiến = Ngày sẵn sàng xuất + Khoảng thời gian vận chuyển
```

Trong thực tế còn phải chốt lịch làm việc, ngày nghỉ, giờ chốt đơn, múi giờ, thời gian đặt lịch vận chuyển và giới hạn địa bàn. Không cộng số “ngày làm việc” như “ngày lịch”. Với giỏ gộp chuyến, ngày sẵn sàng của nhóm thường phụ thuộc dòng sẵn sàng muộn nhất, không phải dòng sớm nhất.

### 4.2. Lưu cả lời hứa ban đầu và dự báo hiện tại

Đối với từng dòng hoặc nhóm giao, cần truy vết:

- Nguồn/đợt dùng để đưa ra dự kiến và phiên bản thông tin tại lần xác nhận.
- Khoảng nhận đã hiển thị và lựa chọn khách đã chấp nhận.
- Khoảng nhận dự kiến hiện tại cùng lý do thay đổi.
- Thời điểm thông báo, lựa chọn tiếp tục/hủy và trạng thái xử lý lựa chọn đó.

Không ghi đè khoảng ban đầu rồi kết luận “không trễ” dựa trên khoảng vừa dời. Đồng thời, không gọi mọi dự báo là cam kết chắc chắn nếu chính sách không định nghĩa như vậy. Dù là dự kiến, thay đổi ảnh hưởng đáng kể đến khách vẫn cần cách thông báo và xử lý được xác định.

### 4.3. Các thay đổi cần phân tích

| Thay đổi | Tác động phải kiểm tra | Quyết định cần có |
|---|---|---|
| Nhà cung cấp dời ngày hoặc giảm lượng | Dòng nào mất khoảng nhận hoặc mất suất? | Tiếp tục chờ, chuyển đợt có đồng ý, hay hủy/hoàn |
| Khách đổi địa chỉ | Tuyến mới có hỗ trợ và lịch còn phù hợp? | Báo lại phí/lịch trước khi áp dụng |
| Một phần về sớm | Có được giao tách? Phí ai chịu? | Không tự tạo thêm phí khách chưa chấp nhận |
| Khách chọn gộp chuyến | Hàng sẵn có phải chờ bao lâu? | Hiển thị lịch nhóm mới và điều kiện giữ hàng |
| Hàng kiểm nhận không đạt | Có nguồn thay thế thật sự? | Không coi thông báo “đã về kho” là đủ điều kiện xuất |

## 5. Giỏ hàng hỗn hợp: giá, ưu đãi và tiền không đi cùng một trạng thái

Một đơn có thể đồng thời gồm dòng đã giao, dòng đang chờ bổ sung và dòng đặt trước. Vì vậy, “đã thanh toán” không đồng nghĩa “đã có đủ hàng”, còn “giao một phần” không đồng nghĩa phần còn lại đã hủy.

### 5.1. Tính giá trên phương án khách chấp nhận

Chính sách cần chỉ rõ thời điểm khóa giá, ưu đãi có áp dụng cho hàng đặt trước/chờ bổ sung hay không, cách phân bổ giảm giá xuống dòng/đơn vị và phí cho từng nhóm giao. Nếu đổi phương án giao làm giỏ mất điều kiện ưu đãi, phải cho khách thấy tổng mới trước khi xác nhận thay đổi.

Không suy ra rằng ngày giao xa hơn sẽ giữ giá vô thời hạn, hoặc ngày giá niêm yết tăng sẽ làm đơn đã chốt tự tăng giá. Những điều này phải được quyết định bởi chính sách của đợt mua, không phải bằng trạng thái tồn kho.

### 5.2. Ba mô hình thanh toán thường cần phân biệt

| Mô hình | Điều kiện cần phân tích | Rủi ro nếu mô tả thiếu |
|---|---|---|
| Thu toàn bộ khi xác nhận | Hạn giữ chỗ, điều kiện chuyển thành cam kết, hủy và hoàn | Đã thu tiền nhưng không cấp được suất |
| Thu đặt cọc, thu phần còn lại sau | Số tiền, hạn trả tiếp, quyền giữ suất, hậu quả không trả tiếp | Thu trùng phần còn lại hoặc tự mất cọc không có quy tắc |
| Chỉ thu khi chuẩn bị giao | Quyền giữ suất, điều kiện xác nhận phương thức thanh toán, thời điểm thu | Đồng nhất giữ suất với thu tiền thành công |

Một khoản được ủy quyền thanh toán chưa chắc đã được thu thực tế. Khi xem quyền hoàn tiền, phải dựa trên số đã thu và số đã hoàn, không dựa trên giá trị ủy quyền hoặc tổng đơn còn phải trả.

Trong chính sách minh họa của bài, giữ tạm hết sau 15 phút nếu chưa xác nhận thanh toán thành công. Khoản thu được hệ thống tiếp nhận sau khi suất đã giải phóng không tự làm sống lại cam kết: đưa vào đối soát và xử lý hoàn hoặc xin khách chấp nhận một phương án mới. Không lấy suất đã thuộc khách khác để chữa một thông báo thanh toán muộn.

### 5.3. Hủy một phần và tính quyền hoàn

Phải tách ba việc:

1. **Số lượng:** phần nào được hủy; có giải phóng cam kết tương lai hay giữ hàng vật lý không?
2. **Quyền tiền:** số tiền được hoàn theo giá đã phân bổ và chính sách phí của phần đó là bao nhiêu?
3. **Thực hiện tiền:** hoàn đang chờ xử lý hay đã thành công; số đã hoàn có vượt quyền còn lại không?

Công thức đối chiếu cho phần đủ điều kiện, trong mô hình đã thu đủ:

```text
Quyền hoàn = Giá ròng đã phân bổ cho phần được chấp nhận hủy/trả
             + Phí được hoàn theo chính sách
             - Khoản khấu trừ được phép áp dụng, nếu có

Quyền hoàn còn lại = Quyền hoàn đã được xác định - Số đã hoàn thành công
```

Khoản hoàn đang xử lý phải được quản lý để không tạo yêu cầu hoàn thứ hai cho cùng quyền tiền, dù chưa được tính là đã hoàn thành công. Không tính lại bằng giá niêm yết hiện tại và không lấy toàn bộ giảm giá của đơn trừ thêm vào một dòng. Việc xét lại điều kiện ưu đãi sau hủy/trả, nếu có, phải là quy tắc rõ ràng, hiển thị được và không áp dụng ngoài chính sách khách đã chấp nhận.

## 6. Ví dụ hoàn chỉnh: một đơn, ba nguồn thực hiện

### 6.1. Dữ kiện và chính sách giả định

Cửa hàng nhận đơn ngày **02/04/2027**, múi giờ **Asia/Ho_Chi_Minh**. Các khoảng thời gian trong tình huống đều dùng **ngày lịch**, không trừ cuối tuần/ngày nghỉ. Thời gian vận chuyển là 2–3 ngày sau ngày sẵn sàng xuất. Các giá trị là dữ liệu học tập, không mô phỏng lịch vận hành của đơn vị vận chuyển cụ thể.

| Dòng | Loại nhận đơn và nguồn | Lượng còn nhận trước đơn | Khách mua | Đơn giá |
|---|---|---:|---:|---:|
| A | Đặt trước, P-04: hạn mức 10, đã cam kết 7 | 3 suất | 2 | 1.200.000đ |
| B | Chờ bổ sung, B-08: hạn mức 5, đã cam kết 4 | 1 suất | 1 | 800.000đ |
| C | Sẵn hàng tại kho HCM | 1 sản phẩm | 1 | 600.000đ |

Không có giữ tạm hay phần bảo lưu khác. Khách chọn ba nhóm giao độc lập, được xem và chấp nhận trước khi trả tiền:

| Nhóm | Nguồn hàng dự kiến đủ điều kiện | Xử lý | Sẵn sàng xuất | Khoảng khách nhận | Phí |
|---|---|---:|---|---|---:|
| A | P-04 về và đạt kiểm nhận 20/04 | 2 ngày | 22/04 | 24–25/04 | 30.000đ |
| B | B-08 về và đạt kiểm nhận 08/04 | 1 ngày | 09/04 | 11–12/04 | 20.000đ |
| C | Có sẵn ngày 02/04 | 1 ngày | 03/04 | 05–06/04 | 30.000đ |

Cửa hàng thu đủ khi xác nhận; giữ tạm 15 phút. Mã giảm 10% áp dụng cho cả ba dòng, không giảm phí vận chuyển. Giảm giá được phân bổ theo giá trị hàng; hủy một phần không xét lại ngưỡng mã trong tình huống này. Mỗi đơn vị cùng dòng có giá ròng bằng nhau. Hủy phần chưa giao được hoàn giá ròng; phí nhóm chỉ hoàn khi hủy hết nhóm và nhóm chưa bàn giao vận chuyển. Các giả định này phải được giữ nhất quán khi giải bài.

### 6.2. Số phải trả và quyền số lượng sau xác nhận

| Dòng | Tiền hàng trước giảm | Giảm 10% | Giá ròng dòng | Giá ròng mỗi đơn vị |
|---|---:|---:|---:|---:|
| A, 2 đơn vị | 2.400.000đ | 240.000đ | 2.160.000đ | 1.080.000đ |
| B, 1 đơn vị | 800.000đ | 80.000đ | 720.000đ | 720.000đ |
| C, 1 đơn vị | 600.000đ | 60.000đ | 540.000đ | 540.000đ |
| **Tổng** | **3.800.000đ** | **380.000đ** | **3.420.000đ** | |

Tổng phí = 30.000 + 20.000 + 30.000 = **80.000đ**. Tổng phải thu = 3.420.000 + 80.000 = **3.500.000đ**.

Khi giữ tạm thành công, A còn nhận 1 suất, B còn nhận 0 suất, C còn bán 0 sản phẩm. Khi khoản thanh toán được xác nhận trong hạn, những lượng giữ tạm chuyển thành cam kết/phân bổ; lượng còn nhận không giảm thêm. A và B chưa thành hàng tồn kho vật lý. Nếu khách gửi lại yêu cầu xác nhận, không được có một đơn thứ hai hoặc một lần thu 3.500.000đ nữa.

### 6.3. Khách hủy một trong hai đơn vị A

Giả sử việc hủy được chấp nhận trước khi xuất nhóm A:

- Giảm cam kết của A trong P-04 từ 2 xuống 1, giải phóng đúng 1 suất. Nếu đợt vẫn còn mở và không có sự kiện mới khác, tổng suất còn nhận của P-04 tăng từ 1 lên 2.
- Quyền hoàn tiền hàng là **1.080.000đ**. Nhóm A còn một đơn vị nên không hoàn phí 30.000đ.
- Khoản đã thu là 3.500.000đ. Nếu hoàn thành công 1.080.000đ, số thu ròng còn **2.420.000đ**.
- Phần hàng còn thực hiện có giá ròng 1.080.000 + 720.000 + 540.000 = **2.340.000đ**, cộng phí 80.000đ = **2.420.000đ**.

Khi yêu cầu hủy hoặc thông báo hoàn được gửi lặp, không giải phóng thêm 1 suất và không hoàn thêm 1.080.000đ. Nếu việc hoàn chưa thành công, phải hiển thị “đang hoàn”, không báo rằng tiền đã về khách.

### 6.4. Đợt B-08 bị dời ngày

Nhà cung cấp cập nhật mốc đạt điều kiện tiếp nhận của B từ 08/04 sang 15/04. Với cùng giả định xử lý và vận chuyển, B sẵn sàng xuất 16/04, dự kiến nhận **18–19/04**.

Khoảng 11–12/04 tại lúc xác nhận phải được giữ trong lịch sử, còn khoảng 18–19/04 là dự báo mới. C chỉ thuộc nhóm riêng nên không bị dời theo B. Hệ thống cho biết B vẫn có một suất trong đợt cập nhật, nhưng ngày thay đổi; thông báo nêu lựa chọn tiếp tục chờ hoặc hủy B theo chính sách giả định.

Nếu khách hủy B trước bàn giao và hủy hết nhóm B, quyền hoàn là 720.000 + 20.000 = **740.000đ**. Đây là quyền hoàn bổ sung, không bao gồm khoản hủy A đã xử lý. Sau cả hai khoản hoàn thành công, số thu ròng còn **1.680.000đ**, bằng hàng A còn lại 1.080.000 + C 540.000 + phí A/C 60.000.

Không tự coi việc khách chưa trả lời thông báo là đã chấp nhận mọi thay đổi. Thời hạn phản hồi và hành động khi quá hạn phải có quy tắc riêng; bài không giả định một cơ chế mặc định.

### 6.5. Vì sao chọn các quyết định thiết kế này?

Sản phẩm phân tích của ví dụ gồm bảng nguồn và lịch ở mục 6.1, bảng giá ròng ở mục 6.2, hai phép đối soát hủy/hoàn ở mục 6.3–6.4 và bộ tiêu chí nghiệm thu ở mục 8. Các phần phải dùng chung một chính sách, không được xét từng bảng tách rời.

1. **Gắn quyền lượng với từng nguồn:** A giữ suất P-04, B giữ suất B-08, C giữ hàng HCM. Cách này giải thích được vì sao hủy A không giải phóng B và vì sao nhận hàng về không tạo thêm lượng bán tự do cho phần đã cam kết.
2. **Phân bổ giảm giá trước khi phát sinh hủy/trả:** giá ròng A là 1.080.000đ/đơn vị tạo cơ sở hoàn một trong hai đơn vị. Nếu chỉ lưu tổng giảm 380.000đ ở đầu đơn, người xử lý không có căn cứ nhất quán để tính quyền hoàn từng phần.
3. **Tách nhóm giao và quyền phí:** B trễ không kéo C trễ; hủy hết B trước bàn giao mới hoàn phí B. Đây là lý do không thể dùng một ngày nhận hoặc một cờ hoàn phí chung cho toàn đơn.
4. **Giữ lời hứa ban đầu cùng dự báo mới:** lịch B 11–12/04 vẫn truy vết được sau khi chuyển dự báo sang 18–19/04. Nhờ đó có thể giải thích thay đổi và đối chiếu lựa chọn của khách, thay vì xóa dấu vết trễ bằng cách ghi đè.

**Nhánh biên cần chặn:** nếu B đã hết suất trước khi cấp giữ chỗ, không xác nhận nguyên giỏ A/B/C là thành công. Với chính sách nhận cả giỏ hoặc không nhận, phải bỏ mọi giữ tạm mới thuộc chính lần xác nhận thất bại; không thu 3.500.000đ rồi tự loại B. Nếu cho khách bỏ B để mua A/C, phải trình lại tổng giá, phí và lịch của phương án mới trước khi khách xác nhận.

## 7. Diễn biến trạng thái ở từng dòng hàng

Sơ đồ sau chỉ mô tả quyền lượng và tiến độ thực hiện; trạng thái thanh toán và hoàn tiền được theo dõi riêng.

```mermaid
stateDiagram-v2
    [*] --> GiuTam: Nhan yeu cau va cap du luong
    GiuTam --> DaCamKet: Du dieu kien xac nhan trong han
    GiuTam --> DaGiaiPhong: Het han hoac huy giu
    DaCamKet --> ChoNguonHang: Dat truoc / cho bo sung
    DaCamKet --> SanSangXuat: Hang vat ly du dieu kien
    ChoNguonHang --> SanSangXuat: Da nhan va phan bo hang dat kiem nhan
    ChoNguonHang --> ChoLuaChon: Thieu hang / doi lich can xu ly
    ChoLuaChon --> ChoNguonHang: Tiep tuc theo phuong an duoc chap nhan
    ChoLuaChon --> DaHuy: Huy phan chua thuc hien
    DaCamKet --> DaHuy: Chap nhan huy
    SanSangXuat --> DaBanGiao: Ban giao van chuyen
    DaBanGiao --> DaGiao: Xac nhan giao thanh cong
```

Với dòng có số lượng lớn hơn 1, không ép tất cả đơn vị đi qua cùng một nhãn. Ví dụ dòng A ban đầu có 2, sau hủy có `đã hủy = 1`, `còn cam kết = 1`; không thể đánh dấu cả dòng “đã hủy”. Nếu sau đó giao 1, tổng mua ban đầu vẫn đối chiếu được với 1 đã hủy và 1 đã giao.

Nếu có trả hàng, lượng đã giao được tách tiếp thành phần chưa trả và phần trả đã chấp nhận. Quyền hoàn phát sinh từ phần đủ điều kiện; trả hàng không tự tạo lại suất P-04 đã đóng. Hàng nhận trả chỉ được cộng vào nguồn bán phù hợp sau khi kiểm nhận theo chính sách riêng.

## 8. Tiêu chí nghiệm thu trọng yếu

Những tiêu chí dưới đây dùng dữ kiện tình huống, trừ khi có giả định riêng được nêu trong hàng đó.

| Mã | Điều kiện và hành động | Kết quả quan sát được |
|---|---|---|
| AC-01 | P-04 còn 3 suất; xác nhận A số lượng 2 | Giữ đúng 2 suất, còn 1; hiển thị đợt P-04 và khoảng 24–25/04; chưa tăng tồn vật lý |
| AC-02 | B-08 còn 1 suất; hai yêu cầu độc lập cùng mua B số lượng 1 | Nhiều nhất một giữ chỗ thành công; yêu cầu còn lại không có xác nhận đơn với suất B-08 |
| AC-03 | Gửi lặp cùng yêu cầu xác nhận đơn A/B/C sau khi đã thành công | Trả lại kết quả đơn đã có; lượng và khoản thu không phát sinh bản thứ hai |
| AC-04 | Giữ tạm hết hạn, chưa đủ điều kiện xác nhận; sự kiện hết hạn bị lặp | Giải phóng đúng lượng còn giữ một lần; phần đã cam kết của khách khác không đổi |
| AC-05 | Khách thanh toán 3.500.000đ trong hạn, sau đó hủy 1 A được chấp nhận | A còn cam kết 1; quyền hoàn 1.080.000đ; phí A giữ nguyên; phân biệt đang hoàn và đã hoàn |
| AC-06 | B đổi mốc tiếp nhận sang 15/04 | Dự báo B đổi 18–19/04; lịch ban đầu vẫn truy vết được; C không bị đổi theo; có lựa chọn xử lý cho B |
| AC-07 | Sau AC-05, khách hủy hết B trước bàn giao theo chính sách tình huống | Quyền hoàn thêm 740.000đ; giải phóng 1 suất B; không lặp khoản hoàn A; thu ròng sau cả hai hoàn là 1.680.000đ |
| AC-08 | P-04 về đủ hàng đạt kiểm nhận và chuyển suất A còn lại sang phân bổ vật lý | A chỉ có 1 quyền lượng đang thực hiện; lượng tương ứng không đồng thời được mở bán tự do |
| AC-09 | Thanh toán đến sau khi giữ tạm đã giải phóng và suất đã cấp cho người khác | Không tự khôi phục suất cũ hoặc tạo tồn âm; ghi nhận khoản thu để đối soát/hoàn hoặc xử lý phương án mới có chấp nhận |
| AC-10 | Khách chọn gộp hàng sẵn với hàng chờ thay cho tách chuyến | Trước xác nhận thay đổi phải thấy lịch và phí nhóm mới; không tiếp tục hứa lịch giao riêng của hàng sẵn |

Ngoài kết quả thành công, dữ liệu nghiệm thu cần thể hiện số lượng trước/sau theo nguồn, giá ròng phân bổ, quyền hoàn, số đã hoàn và lý do thay đổi lịch. Chỉ kiểm tra nhãn “đặt trước” hoặc “đã thanh toán” là chưa đủ chứng minh các quyền lợi đã được xử lý đúng.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách làm rõ |
|---|---|---|
| Xem “có ngày dự kiến” là một trạng thái tồn kho | Không biết lượng lấy từ nguồn nào | Tách chế độ nhận đơn, nguồn, quyền lượng và lịch |
| Nhầm ngày hàng về thành ngày khách nhận | Hứa thời gian không có đủ công đoạn | Tách tiếp nhận, sẵn sàng xuất và khoảng nhận |
| Dùng một hạn mức cho nhiều đợt mà không chỉ định | Cấp suất đợt đầu cho người thuộc đợt sau | Gắn cam kết với nguồn/đợt có giới hạn rõ |
| Chỉ kiểm tra lúc thêm vào giỏ | Hai người cùng mua suất cuối | Kiểm tra và cấp quyền lượng tại xác nhận |
| Chuyển giữ tạm thành cam kết rồi trừ thêm | Mất khả năng bán dù nguồn chưa dùng hết | Theo dõi chuyển loại quyền, không tạo tiêu thụ kép |
| Hàng về thì cộng tất cả vào hàng tự do | Bán lại hàng vốn đã dành cho đơn chờ | Chuyển quyền tương lai sang phân bổ trước khi xác định lượng còn tự do |
| Dời toàn bộ đơn khi một dòng chậm | Làm trễ hàng không liên quan | Dùng nhóm giao và lựa chọn tách/gộp đã chấp nhận |
| Hoàn tiền theo giá gốc hoặc tổng đơn | Hoàn quá mức sau giảm giá hoặc sau lần hoàn trước | Theo giá ròng phân bổ và quyền hoàn còn lại |
| Tự đổi đợt, đổi SKU hoặc tăng phí | Khách nhận phương án chưa đồng ý | Cho thấy tác động và thu nhận lựa chọn khi cần |
| Gộp “được hoàn” với “đã hoàn” | Báo sai quyền lợi và dễ hoàn lặp | Tách quyết định quyền tiền với thực hiện khoản hoàn |

## Bài thực hành

### Bài 1 — Không đủ số lượng cho cả dòng

P-04 còn 1 suất, khách yêu cầu 2 đơn vị A. Chính sách đợt không tự tách dòng sang đợt khác và không tự nhận thiếu số lượng. Hãy nêu: kết quả xác nhận; lượng còn nhận sau yêu cầu; thông tin cần trả để khách có thể chọn lại.

### Bài 2 — Hoàn một phần sau giao một phần

Dùng đơn A/B/C trong tình huống. Khách đã hủy 1 A và nhận hoàn 1.080.000đ thành công; C đã giao. Khách tiếp tục trả 1 C và được chấp nhận hoàn toàn bộ giá ròng C. Giả định riêng cho bài: phí giao C không hoàn; A còn lại và B vẫn giữ nguyên, không có khoản hủy B. Tính quyền hoàn mới, tổng đã hoàn sau khi khoản mới thành công và số thu ròng còn lại. Việc trả C có mở lại suất A hoặc B không?

### Bài 3 — Nhận thiếu hàng ở đợt bổ sung

B-08 có 5 cam kết đã xác nhận, mỗi cam kết 1 đơn vị, theo thứ tự K1 đến K5. Đợt chỉ nhận được 3 đơn vị đạt kiểm nhận. Chính sách cấp hàng theo thứ tự cam kết hợp lệ; không có nguồn khác và không tự chuyển đợt. Nêu ai được phân bổ, ai cần xử lý chờ/hủy, lượng còn được mở bán tự do từ lô vừa nhận và thông tin cần giữ để giải thích quyết định.

### Bài 4 — Đặc tả vòng đời suất cuối có thanh toán đến muộn

Đợt D-09 còn đúng 1 suất, chưa có giữ tạm. Một đơn vị có giá 500.000đ, không ưu đãi; phí nhóm là 20.000đ. Chính sách thu đủ 520.000đ để cam kết; giữ tạm 15 phút, tại đúng hạn thì không còn hiệu lực. Nếu tiền được thu sau khi hết giữ tạm và suất đã thuộc khách khác, không có nguồn thay thế: ghi nhận khoản thu và tạo quyền hoàn toàn bộ 520.000đ, không khôi phục suất.

M nhận giữ tạm lúc 09:00, N bị từ chối vì hết suất lúc 09:01. M gửi lại cùng yêu cầu lúc 09:02. Đến 09:15 M chưa thanh toán; N gửi yêu cầu mới lúc 09:16 và được xác nhận thu đủ lúc 09:17. M bị thu tiền muộn lúc 09:18; sự kiện khoản thu này được gửi lặp lúc 09:19. Không có sự kiện khác.

Hãy lập bảng theo từng mốc gồm: lượng giữ tạm theo khách, lượng đã cam kết, suất còn nhận và quyền tiền của M/N. Viết ít nhất 5 tiêu chí Given–When–Then phủ yêu cầu lặp, hết hạn, cấp lại suất, thanh toán muộn và sự kiện tiền lặp; chỉ rõ khoản nào cần đối soát để hoàn, không gọi quyền hoàn là hoàn thành công.

<details>
<summary>Gợi ý đáp án và cách đối chiếu</summary>

**Bài 1:** Không xác nhận dòng 2 đơn vị; không cấp một suất ngầm rồi báo thành công cả dòng. P-04 vẫn còn 1 suất nếu không có sự kiện cạnh tranh khác. Trả về lượng tối đa hiện còn, đợt và lịch tương ứng để khách tự chọn mua 1 hoặc dừng. Nếu khách chọn lại thì đó là phương án cần xác nhận lại theo lượng khả dụng lúc ấy, không phải quyền giữ suất chỉ vì đã xem thông báo.

**Bài 2:** Quyền hoàn mới của C là **540.000đ**; phí 30.000đ không hoàn theo giả định. Tổng hoàn thành công = 1.080.000 + 540.000 = **1.620.000đ**. Thu ròng còn = 3.500.000 − 1.620.000 = **1.880.000đ**. Đối chiếu: giá ròng A còn lại 1.080.000 + B 720.000 + toàn bộ phí 80.000 = 1.880.000đ. Trả C không giải phóng suất A/B; hai nguồn này không liên quan. Hàng C nhận trả chưa tự thành hàng bán được trước kiểm nhận.

**Bài 3:** K1, K2, K3 được phân bổ một đơn vị mỗi cam kết; K4, K5 vẫn có phần thiếu cần thông báo và lựa chọn xử lý theo chính sách. Lượng tự do mở bán từ 3 đơn vị vừa nhận là **0**, không phải 3. Cần giữ thứ tự cam kết, số nhận đạt kiểm nhận, lượng phân bổ từng cam kết, phần thiếu, khoảng giao cũ/mới nếu xác định được và phản hồi khách. Không tự hoàn khi chưa xác định quyền/điều kiện, cũng không tuyên bố K4/K5 đã nhận hàng.

**Bài 4:** Bảng kết quả dưới đây tách quyền lượng khỏi quyền tiền; mỗi hàng là trạng thái sau sự kiện.

| Mốc | Giữ tạm M/N | Cam kết M/N | Suất còn nhận | Quyền tiền |
|---|---|---|---:|---|
| Trước 09:00 | 0/0 | 0/0 | 1 | Chưa thu |
| 09:00 | 1/0 | 0/0 | 0 | M cần thanh toán 520.000đ trong hạn |
| 09:01 | 1/0 | 0/0 | 0 | N chưa có đơn được nhận, không phát sinh khoản thu |
| 09:02 | 1/0 | 0/0 | 0 | Yêu cầu lặp M không tạo nghĩa vụ trả tiền thứ hai |
| 09:15 | 0/0 | 0/0 | 1 | M chưa bị thu tiền; giữ tạm đã hết |
| 09:16 | 0/1 | 0/0 | 0 | N cần thanh toán 520.000đ |
| 09:17 | 0/0 | 0/1 | 0 | N đã thu 520.000đ, đủ điều kiện cam kết |
| 09:18 | 0/0 | 0/1 | 0 | M đã thu muộn 520.000đ; quyền hoàn 520.000đ, chưa xác nhận hoàn thành công |
| 09:19 | 0/0 | 0/1 | 0 | Sự kiện lặp không ghi nhận thêm khoản thu hoặc quyền hoàn |

Năm tiêu chí tối thiểu có thể viết:

1. **Given** M đã giữ 1 suất, **When** gửi lặp cùng yêu cầu, **Then** trả lại cùng kết quả; không thêm giữ chỗ, đơn hoặc khoản phải trả. Lý do: bản lặp không phải nhu cầu mới.
2. **Given** M chưa đủ điều kiện cam kết, **When** đến 09:15, **Then** giải phóng đúng 1 suất; sự kiện hết hạn lặp không giải phóng lần nữa. Lý do: hạn giữ có điểm kết thúc xác định.
3. **Given** suất đã được giải phóng, **When** N được giữ lúc 09:16 và thu đủ lúc 09:17, **Then** chuyển đúng 1 giữ tạm thành 1 cam kết; còn nhận vẫn bằng 0. Lý do: chuyển loại quyền không tiêu thụ suất hai lần.
4. **Given** N đang có cam kết và M đã hết giữ, **When** thu tiền M lúc 09:18, **Then** không lấy suất N, ghi nhận khoản thu muộn và quyền hoàn 520.000đ cho M theo chính sách đề bài. Lý do: thu tiền không tự tạo nguồn cung.
5. **Given** khoản thu muộn M đã ghi nhận, **When** nhận lại cùng sự kiện lúc 09:19, **Then** khoản thu vẫn 520.000đ, quyền hoàn vẫn 520.000đ và không tạo yêu cầu hoàn trùng. Lý do: đối soát phải theo cùng giao dịch và cùng quyền tiền; chỉ khi có kết quả hoàn thành công mới cập nhật số đã hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một SKU có ngày nhận dự kiến vẫn chưa đủ bằng chứng để khẳng định còn được nhận đơn?
2. Giữ suất của đợt cung ứng tương lai khác phân bổ hàng vật lý ở điểm nào? Khi hàng về, điều gì phải được chuyển thay vì cộng thêm?
3. Vì sao cần giữ cả khoảng nhận lúc xác nhận và khoảng dự báo mới, dù cửa hàng chỉ công bố thời gian dự kiến?
4. Khách đã được ủy quyền thanh toán 700.000đ nhưng chưa thu tiền. Có thể báo khách “đã hoàn 700.000đ” khi bỏ đơn không? Vì sao?
5. Khách trả một sản phẩm đã giao có làm sống lại một suất đặt trước của đợt đã đóng không? Cần kiểm tra gì trước khi mở bán lại hàng nhận trả?
6. Đã xác định quyền hoàn 400.000đ, trong đó 150.000đ đã hoàn thành công và 250.000đ đang xử lý. Có nên tạo thêm yêu cầu hoàn 250.000đ khi khách bấm lại? Phân biệt hai con số cần quản lý.

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. **Chưa đủ.** Ngày dự kiến chỉ là thông tin thời gian; cần kiểm tra SKU/kênh còn mở, nguồn và hạn mức còn nhận, địa chỉ, điều kiện thanh toán và việc cấp giữ chỗ ở lần xác nhận. Lịch hiển thị không cấp quyền lượng.
2. **Giữ suất tương lai dựa vào hạn mức đợt, không phải một sản phẩm đã đủ điều kiện trong kho.** Khi hàng đạt kiểm nhận phải chuyển quyền tương lai sang phân bổ vật lý cho các cam kết được đáp ứng. Không mở bán tự do cùng lượng vốn đã dành cho khách chờ.
3. **Để đối chiếu điều khách đã thấy với tình hình hiện tại.** Ghi đè lịch cũ sẽ che mất mức thay đổi, khó giải thích thông báo, lựa chọn hủy/chờ và kết quả thực hiện. Giữ lịch sử không đồng nghĩa biến mọi dự kiến thành bảo đảm chắc chắn.
4. **Không.** Chưa thu thì không có 700.000đ đã thu để hoàn; cần hủy hoặc giải phóng ủy quyền theo khả năng của phương thức thanh toán và kiểm tra kết quả. Hành động đó khác hoàn một khoản đã thu. Nếu sau đó phát hiện khoản thu thực tế, phải đối soát theo giao dịch ấy.
5. **Không.** Trả hàng là một diễn biến khác với hủy suất tương lai. Hàng nhận trả phải được kiểm nhận, xác định tình trạng bán được và nguồn được phép nhập lại theo chính sách; không tự tăng hạn mức của đợt đã đóng.
6. **Không tạo thêm yêu cầu cho cùng phần đang xử lý.** Quyền chưa hoàn thành công còn 400.000 − 150.000 = 250.000đ, nhưng phần chưa được gắn với yêu cầu hoàn còn hiệu lực là 0đ vì toàn bộ 250.000đ đã đang xử lý. Cần theo dõi kết quả yêu cầu hiện có; nếu thất bại, chỉ xử lý lại sau khi xác minh trạng thái và tránh trùng giao dịch.

</details>

## Checklist nghiệm thu

- [ ] Phân biệt rõ chế độ nhận đơn, nguồn hàng, quyền lượng, tiến độ giao và thông tin thời gian; không dùng một trạng thái thay cho tất cả.
- [ ] Mỗi SKU/đợt có hạn mức và thành phần trừ không chồng lặp; tính được lượng còn nhận trước/sau mỗi sự kiện.
- [ ] Kiểm thử hai khách tranh suất cuối; tổng giữ tạm còn hiệu lực và cam kết không vượt hạn mức được phép dùng.
- [ ] Gửi lặp cùng yêu cầu đặt hàng không tạo thêm đơn, giữ chỗ hoặc nghĩa vụ thanh toán.
- [ ] Kiểm thử hết hạn và thanh toán muộn; tiền đến muộn không khôi phục quyền lượng đã cấp cho khách khác.
- [ ] Hàng đạt kiểm nhận được phân bổ cho cam kết trước khi tính lượng tự do; nhận thiếu có thứ tự cấp hàng và phương án xử lý phần thiếu.
- [ ] Khoảng khách nhận được tính từ tiếp nhận, xử lý và vận chuyển theo lịch/múi giờ đã định nghĩa, không đánh đồng ngày về với ngày nhận.
- [ ] Lưu được lịch ban đầu, dự báo mới, lý do thay đổi và lựa chọn khách; không kéo trễ các nhóm giao độc lập khi một nhóm chậm.
- [ ] Giỏ hỗn hợp hiển thị giá, ưu đãi, phí và lịch của từng phương án trước xác nhận; không tự đổi đợt hoặc tăng phí.
- [ ] Hủy/trả một phần đối chiếu được số lượng theo nguồn và giá ròng đã phân bổ; áp dụng đúng điều kiện hoàn phí của nhóm.
- [ ] Quyền hoàn, khoản đang xử lý và số hoàn thành công được tách riêng; thử sự kiện hủy/hoàn lặp không giải phóng hoặc chi tiền thêm.
- [ ] Thu ròng sau hoàn khớp giá trị hàng giữ lại và phí không hoàn; không hoàn vượt quyền được xác định hoặc số thực tế đã thu còn có thể hoàn.

## Kết luận

Phân tích hàng đặt trước và chờ bổ sung là phân tích quyền nhận hàng dựa trên một nguồn chưa sẵn sàng, không chỉ thêm nhãn lên sản phẩm. Một đặc tả dùng được phải nối được: **điều kiện nhận đơn → quyền số lượng theo nguồn → giá và thanh toán → lịch từng nhóm giao → thay đổi, hủy và hoàn từng phần**. Điểm kiểm tra quan trọng nhất là cùng một đơn vị hàng không được cam kết cho hai khách, còn một quyền hoàn không được thực hiện hai lần.

## Tài liệu tham khảo

- [Google Merchant Center — Availability](https://support.google.com/merchants/answer/6324448?hl=en): tra cứu ý nghĩa `preorder`, `backorder` và yêu cầu nhất quán tình trạng nhận mua giữa dữ liệu sản phẩm, trang đích và thanh toán. Cần lập ánh xạ riêng nếu thuật ngữ nội bộ rộng hơn định nghĩa của Google.
- [Google Merchant Center — Availability date](https://support.google.com/merchants/answer/6324470?hl=en): tra cứu mốc sản phẩm đặt trước/chờ bổ sung sẵn sàng được gửi và định dạng thời gian/múi giờ; không dùng trường này thay cho khoảng khách dự kiến nhận.
- [Shopify Help Center — Setting up pre-orders](https://help.shopify.com/en/manual/products/purchase-options/pre-orders/setup): tham khảo cách trình bày điều kiện đặt trước, tiền cọc/phần còn lại và xác nhận lựa chọn khi thanh toán. Đây là ví dụ nền tảng, không phải chính sách mặc định của mọi cửa hàng.
- [Stripe Documentation — Refund and cancel payments](https://docs.stripe.com/refunds): tra cứu khác biệt hủy khoản chưa thu với hoàn khoản đã thu, hoàn một phần và trạng thái xử lý hoàn; dùng để đối chiếu quyền hoàn nghiệp vụ với kết quả dịch vụ thanh toán.
