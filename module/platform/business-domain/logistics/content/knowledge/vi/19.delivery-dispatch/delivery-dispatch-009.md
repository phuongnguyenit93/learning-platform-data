# Theo dõi tuyến quá tải và hỗ trợ bàn giao giữa ca

> **Trọng tâm bài học:** Xác định tuyến cần hỗ trợ bằng thời gian, hạn nhận từng điểm và năng lực hợp lệ, không chia đều công việc chỉ theo số kiện. **Nguyên tắc cốt lõi:** Chỉ chuyển trách nhiệm theo tập kiện thực nhận và bằng chứng bàn giao; luôn tách phân công, người giữ hàng, nghĩa vụ COD chưa thu và tiền đã thu.

## Mục tiêu học tập

- Tính nhu cầu thời gian còn lại, phần thiếu hụt và dự phòng mà không cộng trùng các thành phần.
- Kiểm chứng một phương án hỗ trợ trên cả tuyến nguồn lẫn tuyến nhận, gồm hạn nhận, sức chứa và quyền thu hộ.
- Thiết kế tập kiện bàn giao và thời điểm chuyển trách nhiệm dựa trên quét mã, phiên bản phân công và xác nhận hai bên.
- Xử lý nhận thiếu, quét trùng, cập nhật sai thứ tự và mất kết nối mà không tạo hai quyền giao cùng một kiện.
- Đối chiếu bảng kê COD để phân biệt nghĩa vụ thu còn lại, tiền đang giữ và khoản chênh lệch khi kết ca.

Một tuyến có thể nhận ít kiện nhưng vẫn quá tải vì địa chỉ xa nhau, thời gian phục vụ dài hoặc nhiều điểm sắp hết khung giờ nhận hàng. Ngược lại, một tuyến nhiều kiện có thể còn dư năng lực nếu các kiện tập trung tại vài điểm. Vì vậy, điều phối không nên chỉ nhìn số kiện còn lại rồi chia đều cho nhân viên khác.

Bài học tập trung vào hai quyết định nghiệp vụ gắn với nhau: **khi nào tuyến cần hỗ trợ** và **làm sao chuyển phần việc giữa ca mà không làm mất dấu hàng, trách nhiệm hoặc tiền thu hộ**. Phạm vi là giao nhận hàng hóa thông thường, qua các nhân sự và phương tiện đã được đơn vị cho phép. Các ngưỡng, mã và số liệu dưới đây là dữ liệu giả định để phân tích, không phải định mức áp dụng cho mọi đơn vị logistics.

## 1. Đối tượng phải phân biệt khi theo dõi quá tải

| Đối tượng | Ý nghĩa trong điều phối | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách hàng hoặc người bán | Đếm một đơn là một lần dừng hoặc một kiện |
| Kiện hàng | Đơn vị vật lý có mã nhận diện để quét, xếp xe và bàn giao | Chuyển cả vận đơn khi thực tế chỉ nhận được một kiện |
| Vận đơn | Hồ sơ vận chuyển liên kết các kiện và điều kiện giao nhận | Nhân tổng COD của vận đơn lên theo số kiện |
| Lần giao | Một lượt thực hiện giao, có kết quả và bằng chứng riêng | Coi việc đổi người giao là đã phát sinh một lần giao thất bại |
| Điểm dừng | Một địa điểm ghé trong kế hoạch tuyến; có thể xử lý nhiều kiện | Ước lượng thời gian phục vụ bằng số kiện mà bỏ qua số điểm |
| Tuyến và phiên bản tuyến | Phần việc được sắp xếp cho một người hoặc tổ trong một khoảng vận hành | Giữ hai bản phân công cùng có hiệu lực cho một kiện |
| Ca | Khoảng làm việc với thời điểm kết thúc và quy định tiếp nhận phần việc | Xem thời gian của ca sau là phần kéo dài mặc nhiên của ca trước |
| Phiếu bàn giao | Hồ sơ xác nhận danh sách thực nhận, thời điểm và người chịu trách nhiệm | Dùng tin nhắn “đã chuyển” thay cho xác nhận thực nhận |

Một nhân viên có thể đồng thời có trách nhiệm với hàng đang mang, tiền đã thu và các lượt giao cần hoàn thiện bằng chứng. Chuyển hàng chưa giao sang người khác không tự chuyển số tiền đã thu hoặc xóa trách nhiệm bổ sung bằng chứng của những lần giao trước.

### Ba lớp trạng thái không thay thế nhau

- **Trạng thái giao nhận:** chưa giao, đang thực hiện, giao thành công, giao một phần hoặc kết quả không thành công theo quy tắc của dịch vụ.
- **Trạng thái phân công:** người/tuyến đang được giao thực hiện; có thể có đề xuất chuyển nhưng chưa có hiệu lực.
- **Trạng thái trách nhiệm giữ hàng:** ai đang giữ kiện thực tế, từ lúc nào, dựa trên bằng chứng bàn giao nào.

Ví dụ, kiện “đang giao” có thể chuyển từ ca ngày sang ca chiều mà vẫn chưa có kết quả giao. Sự kiện chuyển ca chỉ thay đổi phân công và người giữ hàng khi đủ điều kiện; nó không chứng minh khách đã nhận hàng.

## 2. Dữ liệu cần có để kết luận tuyến quá tải

Bảng điều phối phải thể hiện cả **khối lượng công việc**, **khả năng hoàn thành đúng hạn** và **độ tin cậy của dữ liệu**.

| Nhóm dữ liệu | Trường cần làm rõ | Mục đích sử dụng |
|---|---|---|
| Năng lực còn lại | Kết thúc ca, thời gian nghỉ chưa dùng, thời gian bắt buộc về điểm kết ca, giới hạn tiếp nhận phần việc | Xác định quỹ thời gian thực sự còn dùng được |
| Công việc còn lại | Điểm dừng, kiện thực tế chưa giao, lượt giao đang thực hiện, điểm hẹn đã xác nhận | Tránh bỏ sót việc đang làm hoặc đếm lại việc đã xong |
| Ràng buộc giao | Khung giờ nhận, cam kết dịch vụ, điều kiện giao đủ/giao một phần, yêu cầu thu hộ | Kiểm tra từng điểm thay vì chỉ tổng thời gian |
| Đường đi và phục vụ | Thời gian di chuyển còn lại, thời gian phục vụ dự kiến, thời gian bàn giao và kết ca | Ước lượng tải theo thời gian |
| Sức chứa | Khối lượng, thể tích, vị trí xếp và giới hạn phương tiện được sử dụng | Không giải bài toán thời gian bằng cách làm xe nhận quá tải |
| Sự kiện vận hành | Quét mã, vị trí nghiệp vụ, kết quả giao, bằng chứng giao hàng, lịch sử điều chỉnh | Xác minh hàng đã ở đâu và còn phải làm gì |
| COD | Số phải thu theo điều kiện giao, số đã thu, bảng kê tiền, số đã nộp và số đang giữ | Tách nghĩa vụ thu trong tương lai khỏi tiền thực có |
| Chất lượng dữ liệu | Thời điểm sự kiện xảy ra, thời điểm máy chủ nhận, lần đồng bộ cuối, sự kiện chờ xử lý | Không coi dữ liệu cũ là ảnh chụp hiện tại |

Quỹ thời gian còn lại phải trừ các khoảng chưa được tính trong dự báo. Nếu dự báo đã bao gồm thời gian về điểm kết ca thì không trừ lần thứ hai. Tương tự, chỉ cộng thời gian dự phòng một lần và ghi rõ đó là phần dự phòng, không phải thời gian phục vụ chắc chắn xảy ra.

### 2.1. Kiểm tra khả thi theo thời gian

Có thể dùng một quy tắc minh họa:

```text
Nhu cầu thời gian bảo vệ được
  = Di chuyển còn lại
  + Phục vụ tại các điểm còn lại
  + Việc kết ca bắt buộc
  + Bàn giao dự kiến, nếu có
  + Dự phòng được phê duyệt

Thiếu hụt thời gian
  = max(0, Nhu cầu thời gian bảo vệ được - Quỹ thời gian còn lại)
```

“Bảo vệ được” ở đây nghĩa là kế hoạch đã chừa phần dự phòng theo chính sách nội bộ. Nó không phải bảo đảm tuyệt đối rằng tuyến sẽ hoàn thành đúng giờ. Khi có khoảng dự báo thay vì một giá trị duy nhất, điều phối cần thấy cả giá trị trung tâm và phần rủi ro, không chỉ một số ETA có vẻ chính xác.

Tổng thời gian đủ vẫn chưa có nghĩa tuyến khả thi. Phải kiểm tra thêm:

1. ETA của từng điểm so với thời hạn của chính điểm đó.
2. Sức chứa thực tế của phương tiện nhận hỗ trợ tại thời điểm nhận thêm hàng.
3. Khả năng thu hộ và hoàn tất bằng chứng theo quyền hạn của người nhận.
4. Khả năng tiếp cận địa điểm, điểm hẹn và điều kiện của ca nhận.
5. Việc hỗ trợ có làm trễ các điểm đã có trên tuyến nhận hay không.

### 2.2. Tín hiệu và mức xử lý

Một cách phân loại có thể là:

- **Cần theo dõi:** dự phòng sắp hết, số điểm chưa hoàn tất tăng hoặc ETA biến động lớn.
- **Cần điều phối:** dự kiến vượt ca, có điểm sẽ quá hạn, hoặc phần việc không còn phù hợp với năng lực của người/phương tiện đang nhận.
- **Cần xác minh dữ liệu:** lâu chưa đồng bộ, nhiều sự kiện ngược thứ tự, không khớp số kiện thực tế hoặc không biết vị trí giữ hàng.

Mức “cần xác minh” không được tự động hạ thành “bình thường” chỉ vì trên màn hình còn ít kiện. Có thể người giao đã xử lý xong nhưng chưa đồng bộ; cũng có thể hàng chưa được cập nhật. Cần giữ rõ điều chưa biết trước khi điều phối thêm việc.

Ngưỡng cảnh báo, chu kỳ tính lại và khoảng dữ liệu được coi là cũ phải được chủ vận hành phê duyệt. Cần có cơ chế tránh cảnh báo bật/tắt liên tục khi dự báo dao động sát ngưỡng, đồng thời cho phép cảnh báo lại ngay khi xuất hiện một vi phạm mới đáng kể.

## 3. Chọn cách hỗ trợ thay vì chỉ chia lại số kiện

Khi có cảnh báo, điều phối xác minh dữ liệu rồi so sánh các phương án trong phạm vi được phép.

| Phương án | Khi có thể phù hợp | Điểm phải kiểm tra |
|---|---|---|
| Sắp lại thứ tự điểm | Chưa cần đổi người giữ hàng, có thể cứu khung giờ nhận | Không làm mất điểm hẹn đã cam kết hoặc đẩy điểm khác quá hạn |
| Chuyển một cụm điểm | Có người hỗ trợ gần khu vực và đủ năng lực | Thời gian gặp, kiểm đếm, đường vòng và phần việc gốc của người nhận |
| Bàn giao phần còn lại sang ca sau | Ca hiện tại kết thúc, ca sau nhận đúng dịch vụ và khu vực | Cam kết của khách, thời hạn, nơi lưu giữ giữa ca và trách nhiệm trong khoảng chờ |
| Đưa phần chưa giao về điểm xử lý | Không có phương án giao tiếp khả thi hoặc có ngoại lệ cần xử lý tại điểm | Thời gian, quét nhập lại, lý do và việc không được đánh dấu nhầm là hoàn hàng cho người bán |
| Xin quyết định ngoại lệ | Mọi phương án chuẩn đều vi phạm ít nhất một ràng buộc | Người có quyền phê duyệt, tác động khách hàng, cách ghi nhận và thời hạn xử lý |

Không mặc định tăng tốc độ di chuyển, bỏ nghỉ hoặc kéo dài ca để làm phương án “đạt”. Mục tiêu là phân bổ việc trong năng lực hợp lệ. Nếu không có phương án đáp ứng cam kết, hệ thống phải nêu rõ điểm không thể đáp ứng và đưa vào luồng xử lý ngoại lệ, thay vì sửa ETA để che quá tải.

### Điều kiện cho một đề xuất chuyển tuyến

Đề xuất nên lưu được:

- Tuyến nguồn, tuyến nhận, phiên bản phân công và ca liên quan.
- Danh sách **mã kiện cụ thể**, liên kết vận đơn, điểm dừng và điều kiện giao.
- Phần việc đang thực hiện nào không được đưa vào chuyển giao.
- Dự báo trước/sau của cả hai tuyến, gồm thời gian bàn giao.
- Địa điểm, khoảng thời gian hẹn, người giao và người nhận có quyền xác nhận.
- Nghĩa vụ COD chưa thực hiện, tiền mặt nếu có bàn giao riêng, chứng từ và thiết bị cần chuyển.
- Lý do hỗ trợ, thời hạn chấp nhận và cách xử lý khi người nhận từ chối hoặc không đến.

Phân công đề xuất chưa phải phân công có hiệu lực. Trong thời gian chờ, tuyến nguồn vẫn chịu trách nhiệm theo trạng thái hiện có; hệ thống cần ngăn người nguồn tiếp tục xử lý một kiện đang kiểm đếm bàn giao mà không hủy hoặc cập nhật đề xuất tương ứng.

## 4. Quy trình bàn giao giữa ca có thể kiểm soát

### Bước 1: Chốt ảnh chụp nghiệp vụ

Điều phối lấy danh sách kiện còn mở theo phiên bản phân công hiện hành, đối chiếu sự kiện gần nhất và phần việc đang thực hiện. Chỉ đưa vào đề xuất những kiện còn đủ điều kiện chuyển. Kết quả giao đang chờ đồng bộ hoặc tranh chấp phải được chỉ rõ, không im lặng gộp vào kiện “chưa giao”.

Tại thời điểm này, ghi riêng:

- Số kiện dự kiến chuyển và số vận đơn liên quan.
- Số kiện vẫn do ca cũ tiếp tục xử lý.
- Tiền đã thu ca cũ đang giữ, theo bảng kê.
- Nghĩa vụ thu hộ của phần việc chưa giao.
- Bằng chứng còn thiếu và ngoại lệ cần người phụ trách tiếp nhận xử lý.

### Bước 2: Ca nhận đánh giá và chấp nhận đề xuất

Ca nhận xác nhận có đủ thời gian, sức chứa, quyền xử lý COD và điều kiện phục vụ. Điều phối kiểm tra lại dự báo của cả tuyến nguồn và tuyến nhận. Chấp nhận đề xuất không có nghĩa đã nhận đủ hàng; đây mới là bước đồng ý tham gia bàn giao.

Nếu đề xuất hết hạn hoặc có sự kiện mới làm đổi tập kiện, phải đánh giá lại. Không dùng một lần chấp nhận cũ cho danh sách đã thêm kiện hoặc tăng tiền thu hộ.

### Bước 3: Kiểm đếm tại điểm bàn giao

Hai bên đối chiếu từng mã kiện và tình trạng thực tế. Nhật ký cần thể hiện mã phiếu, mã kiện, người thực hiện, thời điểm, địa điểm nghiệp vụ và kết quả đối chiếu. Một bao chứa nhiều kiện chỉ được dùng thay cho quét từng kiện nếu nghiệp vụ cho phép kế thừa danh sách đóng bao đã niêm phong và còn hiệu lực; nếu không, quét bao không chứng minh đã nhận đủ từng kiện.

Các kiện thừa, thiếu, sai mã hoặc có dấu hiệu bất thường phải được ghi riêng. Không cho đóng phiếu “đủ” bằng cách sửa số dự kiến thành số vừa quét được. Nếu cho phép nhận một phần, danh sách thực nhận và phần còn lại phải được xác nhận rõ, đồng thời tính lại kế hoạch tuyến.

### Bước 4: Xác nhận hiệu lực và trách nhiệm

Trong luồng trực tuyến thông thường, chỉ xác lập chuyển giao khi danh sách thực nhận, hai bên xác nhận và phiên bản phân công còn phù hợp. Hệ thống phải thể hiện cùng một kết quả nghiệp vụ:

```text
Kiện thực nhận -> người giữ hàng mới + tuyến nhận có hiệu lực
Kiện chưa nhận -> người giữ hàng cũ + phần việc còn mở
Phiếu bàn giao -> hoàn tất hoặc hoàn tất một phần theo quyền được phép
```

Không được có khoảng trống “không ai giữ” hoặc hai tuyến cùng được quyền giao một kiện. Nếu cập nhật qua nhiều hệ thống không hoàn thành cùng lúc, phải có trạng thái chờ đối soát và người chịu trách nhiệm rõ ràng; không hiển thị như chuyển giao đã hoàn tất ở mọi nơi.

Thời điểm chuyển trách nhiệm phải do quy trình quy định và được ghi trên bằng chứng. Với quy trình dự phòng mất mạng đã được phê duyệt, hai bên có thể ký phiếu có mã trước tại thời điểm giao nhận thực tế; khi đó phải lưu cả thời điểm hiệu lực trên phiếu và thời điểm nhập hệ thống sau này. Không được lấy giờ đồng bộ thay cho giờ thực tế hoặc coi một lần quét một phía là đủ bằng chứng hai bên đã nhận hàng.

### Bước 5: Đối soát COD và chứng từ riêng với đối soát hàng

Phải tách hai luồng:

1. **COD chưa thu:** nghĩa vụ thu khi giao phần việc mới. Khi chuyển kiện, hệ thống mang theo quy tắc thu hợp lệ, không tạo giao dịch “đã thu”.
2. **Tiền đã thu:** số tiền thực tế đang giữ. Chỉ đổi người chịu trách nhiệm tiền khi có bàn giao tiền riêng được phép, gồm số tiền theo bảng kê, số thực đếm, người nhận và bằng chứng xác nhận.

Một vận đơn nhiều kiện không được tự chia đều COD theo số kiện. Nếu giao một phần được phép, phải có quy tắc xác định số phải thu của phần giao đó và cách trừ phần đã thu. Nếu chưa có quy tắc, cần chặn thao tác tạo kết quả giao/thu không xác định; có thể chuyển cả nhóm kiện như một nhóm ràng buộc nếu điều kiện dịch vụ cho phép.

Nếu tiền thực đếm khác bảng kê, giữ số gốc, ghi chênh lệch và mở đối soát. Không điều chỉnh kết quả giao hoặc số COD phải thu chỉ để làm bảng kê cân. Bàn giao hàng có thể hoàn tất độc lập với tiền khi chính sách cho phép, nhưng tiền còn lệch phải có người chịu trách nhiệm và trạng thái riêng.

### Bước 6: Theo dõi sau bàn giao và kết ca

Sau khi chuyển có hiệu lực, tuyến nhận phải thấy danh sách mới và các ràng buộc cần thực hiện; tuyến nguồn thấy phần đã rời trách nhiệm cùng phần còn giữ. Điều phối theo dõi ETA mới, kiện chưa có sự kiện tiếp theo và ngoại lệ phát sinh sau điểm hẹn.

Kết ca không đồng nghĩa mọi vận đơn đã giao xong. Có thể kết thúc một tuyến nhưng vẫn còn hồ sơ COD hoặc bằng chứng phải bổ sung theo quy trình. Trạng thái kết ca cần chỉ rõ: hàng đã được xử lý hết trách nhiệm giữ hàng hay chưa, tiền đã quyết toán chưa, còn hồ sơ nào do ai tiếp tục xử lý. Không đóng sạch tất cả chỉ từ thao tác “kết ca”.

### Sơ đồ kiểm soát quyết định và bàn giao

```mermaid
flowchart TD
    A["Phát hiện nguy cơ quá tải"] --> B["Xác minh dữ liệu và tập kiện còn mở"]
    B --> C{"Dữ liệu đủ tin cậy?"}
    C -->|Chưa| D["Xác minh quét mã, bằng chứng giao và đồng bộ"]
    D --> B
    C -->|Có| E["Lập phương án và kiểm tra hai tuyến"]
    E --> F{"Đủ hạn nhận, năng lực và quyền xử lý?"}
    F -->|Không| G["Chọn phương án khác hoặc xin quyết định ngoại lệ"]
    G --> E
    F -->|Có| H["Ca nhận chấp nhận đề xuất đúng phiên bản"]
    H --> I["Hai bên kiểm đếm và đối chiếu mã kiện"]
    I --> J{"Thực nhận khớp và đủ điều kiện?"}
    J -->|Không| K["Ghi thiếu hoặc sai; xác minh, sửa tập nhận và tính lại tải"]
    K --> E
    J -->|Có| L["Xác nhận hiệu lực phân công và người giữ từng kiện"]
    L --> M["Đối soát COD và tiền theo luồng riêng"]
    M --> N["Theo dõi sau chuyển, kết ca và ngoại lệ còn mở"]
```

Sơ đồ mô tả luồng trực tuyến. Nhánh nhận một phần chỉ được quay lại xác nhận sau khi đã được phép, cập nhật tập kiện và kiểm tra tải mới. Khi mất mạng, luồng dự phòng đã phê duyệt phải giữ bằng chứng hai bên và thời điểm thực tế như Bước 4, không coi việc máy chủ chưa nhận tin là không có người giữ hàng.

## 5. Xử lý sự kiện khó mà không mất dấu trách nhiệm

| Tình huống | Quy tắc nghiệp vụ cần có | Dấu vết phải giữ |
|---|---|---|
| Quét trùng cùng kiện trên cùng phiếu | Ghi nhận một lần thực nhận; lần lặp không tăng số lượng hoặc COD | Mã sự kiện hoặc khóa nghiệp vụ chống lặp, số lần quét và kết quả bỏ qua |
| Cùng kiện xuất hiện trên hai phiếu chuyển đang mở | Chỉ một đề xuất được tiếp tục theo quy tắc giữ chỗ; kiểm tra lại khi xác nhận | Phiếu đang giữ chỗ, phiên bản phân công, lý do từ chối phiếu còn lại |
| Sự kiện đến sai thứ tự | Không lấy “bản tin đến sau” làm trạng thái đúng mặc định; so quan hệ sự kiện, phiên bản và bằng chứng | Giờ xảy ra, giờ nhận, nguồn, người xử lý xung đột |
| Kết quả giao được gửi lên sau khi đã lập đề xuất chuyển | Xác minh kết quả và loại kiện đã giao khỏi đề xuất chưa có hiệu lực; nếu mâu thuẫn chuyển giao đã ký thì mở ngoại lệ | Bằng chứng giao hàng, người thực hiện, diễn tiến phân công và quyết định điều chỉnh |
| Mất kết nối khi bàn giao | Chỉ dùng phương án dự phòng đã được phép; không phát hai bản phân công trực tuyến có hiệu lực để “đề phòng” | Mã phiếu dự phòng, danh sách, xác nhận hai bên, giờ thực tế và giờ đồng bộ |
| Nhận thiếu một phần danh sách | Không tự nhận đủ; nhận một phần chỉ khi được phép, giữ rõ người giữ phần còn lại | Tập dự kiến, tập thực nhận, tập thiếu, lý do, dự báo tải mới |
| Một vận đơn giao một phần | Đánh giá trên từng kiện và điều kiện dịch vụ; không đổi toàn bộ vận đơn sang đã giao | Kiện đã giao, kiện còn lại, bằng chứng và khoản phải thu hợp lệ |
| Chênh tiền khi kết ca | Tách chênh lệch khỏi tải hàng; không xóa hoặc nhân đôi giao dịch đã thu | Bảng kê, tiền thực đếm, tiền đã nộp/chuyển có xác nhận, hồ sơ đối soát |
| Người nhận không đến hoặc từ chối | Đề xuất hết hiệu lực theo quy tắc; người giữ hàng hiện tại vẫn được chỉ rõ | Lý do, thời hạn chờ, quyết định điều phối tiếp theo |

Đối với cập nhật sai thứ tự, đồng hồ thiết bị có thể lệch nên thời điểm thiết bị chỉ là một căn cứ. Cần xét bằng chứng giao hàng, phiếu bàn giao và người có quyền xử lý ngoại lệ. Kết quả điều chỉnh phải giữ lịch sử cũ để truy vết, không xóa bản ghi gốc khiến hành trình có vẻ như chưa từng có mâu thuẫn.

### Ví dụ dòng sự kiện có xung đột

```text
14:05  Lập đề xuất chuyển kiện K-203 từ T-27 sang S-08, chưa có hiệu lực.
14:10  Máy chủ nhận kết quả giao K-203, thiết bị ghi nhận xảy ra lúc 13:55.
14:15  Hai bên mở phiếu kiểm đếm tại điểm hẹn.
```

Không được tiếp tục yêu cầu S-08 nhận K-203 chỉ vì danh sách lúc 14:05 còn kiện đó. Cần kiểm tra bằng chứng của kết quả 13:55. Nếu được xác nhận hợp lệ, đề xuất phải giảm K-203 và tính lại tải, không phát sinh lần giao thất bại cho ca nhận. Nếu bằng chứng chưa đủ và kiện không có tại điểm hẹn, ghi ngoại lệ chứ không gắn nhãn “đã nhận” cho đủ phiếu.

## 6. Sản phẩm mẫu: cứu tải nhưng không chuyển nhầm tiền

### 6.1. Dữ kiện lúc 14:00

Ca của tuyến T-27 kết thúc lúc 16:00. Nhân viên đang giữ 18 kiện chưa giao tại 14 điểm dừng. Dữ liệu đã đồng bộ và được kiểm tra không có kết quả giao chờ xử lý. Dự báo phần còn lại:

| Thành phần | Thời gian |
|---|---:|
| Di chuyển | 55 phút |
| Phục vụ 14 điểm, mỗi điểm 4 phút | 56 phút |
| Việc kết ca bắt buộc | 10 phút |
| Dự phòng | 10 phút |
| Tổng nhu cầu có dự phòng | **131 phút** |

Quỹ thời gian là 120 phút, nên thiếu 11 phút theo quy tắc có dự phòng. Chưa tính dự phòng, thời gian thực hiện dự kiến là 121 phút, kết thúc lúc 16:01. Có dự phòng, mốc kế hoạch cần bảo vệ là 16:11. Hai mốc này phải được gắn nhãn khác nhau trên bảng điều phối.

Đề xuất chuyển một cụm gồm 5 điểm, 6 kiện sang S-08. Giả định đã kiểm tra:

- S-08 còn dư 55 phút sau khi hoàn thành kế hoạch gốc đã có dự phòng.
- Phương tiện S-08 nhận được số kiện, khối lượng và thể tích này trong giới hạn cho phép; nhân viên có quyền thực hiện thu hộ.
- Cụm chuyển giúp T-27 bớt 12 phút di chuyển và 20 phút phục vụ.
- Mỗi bên mất thêm 8 phút gặp và kiểm đếm; không có thời gian chờ khác ngoài số đã tính.
- S-08 tốn thêm 12 phút đường vòng, 20 phút phục vụ, 8 phút bàn giao và 5 phút dự phòng cho phần nhận thêm.
- Sau khi kiểm tra thứ tự điểm, T-27 vẫn dự kiến tới điểm có hạn nhận 14:40 lúc 14:35; các điểm chuyển có hạn nhận từ 15:30 trở đi, S-08 dự kiến hoàn tất chúng trước 15:25. Các điểm gốc của S-08 vẫn đạt hạn.

### 6.2. Tính lại tải hai bên

T-27 sau chuyển có 9 điểm, 12 kiện:

```text
Di chuyển mới       = 55 - 12 = 43 phút
Phục vụ mới         = 56 - 20 = 36 phút
Kết ca              = 10 phút
Bàn giao            =  8 phút
Dự phòng            = 10 phút
Tổng                = 107 phút
```

Thời gian thực hiện dự kiến, chưa dùng dự phòng, là 97 phút: dự kiến kết thúc 15:37. Mốc có dự phòng là 15:47, còn cách cuối ca 13 phút.

S-08 nhận thêm gánh nặng thời gian có dự phòng:

```text
12 + 20 + 8 + 5 = 45 phút
Dư sau hỗ trợ = 55 - 45 = 10 phút
```

Không lấy 6/18 số kiện nhân với toàn bộ 131 phút để ước lượng phần giảm tải. Phục vụ, đường đi, kết ca và bàn giao thay đổi theo các cách khác nhau. Phương án này chỉ được xem là khả thi vì đã qua cả kiểm tra thời gian, từng hạn nhận, sức chứa và quyền thu hộ, không phải vì hai tuyến có số kiện “đều hơn”.

### 6.3. Danh sách dự kiến chuyển và COD

| Kiện | Vận đơn | Nghĩa vụ COD chưa thu | Điều kiện |
|---|---|---:|---|
| K-201, K-202 | VD-052 | 600.000 đồng cho cả vận đơn | Phải giao đủ hai kiện; chưa cho phép chia COD |
| K-203 | VD-053 | 0 đồng | Không thu hộ |
| K-204 | VD-054 | 250.000 đồng | Thu khi giao hợp lệ |
| K-205, K-206 | VD-055 | 400.000 đồng cho cả vận đơn | Phải giao đủ hai kiện; chưa cho phép chia COD |

Sáu kiện thuộc bốn vận đơn; tổng COD chưa thu là **1.250.000 đồng**. Không được cộng 600.000 đồng hai lần cho K-201 và K-202, hoặc 400.000 đồng hai lần cho K-205 và K-206.

T-27 còn giữ 900.000 đồng đã thu từ các lần giao trước đó. Phương án đang xét **chỉ chuyển hàng chưa giao**, không chuyển tiền mặt. Vì vậy:

- Sau bàn giao đủ, S-08 nhận trách nhiệm giữ 6 kiện và thực hiện nghĩa vụ thu tối đa 1.250.000 đồng khi các điều kiện giao tương ứng được đáp ứng.
- T-27 vẫn chịu trách nhiệm đối soát và nộp 900.000 đồng đã thu.
- Không ghi S-08 đã nhận tiền 1.250.000 đồng hoặc đã giữ 2.150.000 đồng. Nghĩa vụ thu trong tương lai không phải tiền đang giữ.

Nếu sau đó S-08 chỉ giao thành công K-203 và K-204 thì kết quả tương ứng là 2 kiện thuộc 2 vận đơn, với 250.000 đồng đã thu nếu có bằng chứng thu hợp lệ. Hai vận đơn còn lại vẫn mở theo tình trạng thực tế, không tự ghi đã giao hoặc đã thu phần còn lại.

### 6.4. Nhánh ngoại lệ: quét thiếu trong lúc bàn giao

Xét riêng một nhánh thay thế, không cộng với kết quả bàn giao đủ ở trên: tại điểm hẹn chỉ có 5 kiện, thiếu K-206. Không được cho S-08 xác nhận đủ 6 kiện hoặc giữ nguyên kết luận phương án đã được thực hiện đầy đủ.

Vì VD-055 cần giao đủ K-205 và K-206, cần chọn cách xử lý được phép: giữ cả hai kiện của nhóm này ở tuyến nguồn, hoặc nhận một kiện để giữ hộ với trạng thái không được giao đơn lẻ nếu quy trình cho phép. Trong cả hai cách, điều phối phải xác minh vị trí K-206, ghi rõ người chịu trách nhiệm, sửa tập thực nhận và tính lại tải. Các con số 107 phút và 45 phút chỉ đúng cho phương án chuyển đủ cụm ban đầu; không tự dùng lại sau khi phạm vi chuyển thay đổi.

### 6.5. Sản phẩm đầu ra cho nhánh bàn giao đủ

Đây là mẫu kết quả nghiệp vụ hoàn chỉnh cho **nhánh bàn giao đủ**, độc lập với nhánh thiếu K-206 ở mục 6.4. Giả định phiếu BG-027-008 được hai bên xác nhận trực tuyến tại điểm bàn giao BG-A đã được phê duyệt lúc 14:08; đây là mốc kết thúc 8 phút gặp và kiểm đếm trong kế hoạch. Phiên bản phân công được kiểm tra lại ngay khi xác nhận và không có sự kiện mới làm đổi tập kiện.

| Thành phần đầu ra | Giá trị phải lưu hoặc hiển thị |
|---|---|
| Căn cứ hỗ trợ | T-27 thiếu 11 phút theo kế hoạch có dự phòng; dữ liệu tại 14:00 đã được xác minh |
| Phiếu và hiệu lực | BG-027-008; nguồn T-27, nhận S-08; giờ thực tế và giờ máy chủ nhận đều 14:08 trong nhánh trực tuyến này; người giao NV-T27, người nhận NV-S08, địa điểm BG-A; phiên bản T-27 từ 12 sang 13, S-08 từ 7 sang 8 (các mã/phiên bản giả định của ví dụ) |
| Tập dự kiến và thực nhận | Cùng gồm K-201, K-202, K-203, K-204, K-205, K-206; 6 mã duy nhất; tập thiếu và tập thừa đều rỗng; lưu kết quả quét từng mã |
| Phân công và người giữ hàng | S-08 có hiệu lực với đúng 6 kiện từ 14:08; T-27 không còn quyền giao 6 kiện này và giữ trách nhiệm với 12 kiện còn lại |
| Trạng thái giao | Bàn giao giữa nhân viên, chưa có bằng chứng khách nhận; không tạo kết quả giao thành công hoặc lần giao thất bại mới chỉ vì chuyển tuyến |
| COD phải thực hiện | VD-052: 600.000 đồng khi giao đủ cặp; VD-053: 0 đồng; VD-054: 250.000 đồng; VD-055: 400.000 đồng khi giao đủ cặp. Tổng nghĩa vụ chưa thu: 1.250.000 đồng |
| Tiền đã thu | T-27 tiếp tục giữ và phải đối soát 900.000 đồng; phiếu này không có bàn giao tiền mặt, không tạo tiền đã thu cho S-08 |
| Tải sau chuyển | T-27: 107 phút có dự phòng, mốc 15:47; S-08: dùng thêm 45 phút, còn dư 10 phút; lưu các kiểm tra hạn nhận đã nêu ở mục 6.1 |
| Kết quả theo dõi tiếp | Trong nhánh tiếp diễn chỉ giao K-203 và K-204: lưu hai kết quả giao kèm bằng chứng riêng, VD-054 có khoản thu hợp lệ 250.000 đồng; K-201, K-202, K-205, K-206 vẫn mở và nghĩa vụ chưa thu còn 1.000.000 đồng |

Bốn quyết định thiết kế cần giải thích khi bàn giao đặc tả:

1. **Chốt theo mã kiện nhưng giữ ràng buộc vận đơn:** Danh sách 6 mã giúp đối chiếu hàng vật lý; hai cặp giao đủ bảo vệ điều kiện dịch vụ và tránh nhân hoặc chia sai COD. Một dòng tổng “6 kiện” không đủ để xác định thiếu kiện nào.
2. **Chuyển phân công cùng trách nhiệm giữ hàng theo bằng chứng:** Đề xuất và chấp nhận chưa làm nhẹ tải thực tế. Chỉ xác nhận đủ điều kiện mới khiến S-08 được giao, ngăn cả hai bên đồng thời giao một kiện.
3. **Tách sổ tiền khỏi danh sách hàng:** 1.250.000 đồng là nghĩa vụ tương lai của phần việc mới, còn 900.000 đồng là tiền ca cũ đã thu. Tách hai khoản cho phép đối soát chênh lệch mà không sửa kết quả giao hoặc tạo tiền giả.
4. **Tính lại phương án khi tập nhận thay đổi:** Lợi ích giảm đường đi và thời gian phục vụ phụ thuộc cụm điểm. Thiếu một kiện có thể khiến phải giữ lại cả nhóm, nên không nội suy lại 107 phút chỉ bằng tỷ lệ số kiện.

Các tiêu chí Given–When–Then gắn với sản phẩm:

| Mã | Given — Điều kiện | When — Sự kiện | Then — Kết quả nghiệm thu |
|---|---|---|---|
| BG-AC-01 | Phiên bản còn đúng, sáu kiện đủ, hai bên có quyền xác nhận | Hai bên hoàn tất BG-027-008 | Đúng sáu kiện đổi người giữ sang S-08; phần chưa chuyển vẫn thuộc T-27; lưu được bằng chứng và phiên bản |
| BG-AC-02 | Đã thực nhận đủ sáu mã duy nhất, K-204 có một lần ghi nhận trên phiếu | Thiết bị gửi lại cùng sự kiện hoặc quét lặp mã đó | Tập thực nhận vẫn có sáu mã; COD chưa thu vẫn 1.250.000 đồng; lần lặp không tạo giao dịch thu |
| BG-AC-03 | Đang ở nhánh thay thế thiếu K-206, chưa xác nhận | Người nhận yêu cầu hoàn tất đủ sáu kiện | Từ chối hoàn tất đủ; ghi thiếu và xác minh vị trí K-206; không mở quyền giao đơn lẻ K-205; nếu nhận một phần hợp lệ phải tính lại tải và chỉ chuyển trách nhiệm phần thực nhận |
| BG-AC-04 | Sau chuyển, S-08 chỉ giao K-203 và K-204, có bằng chứng giao và thu hợp lệ | Đồng bộ kết quả của hai lần giao | Có hai kiện hoàn tất, đã thu 250.000 đồng; bốn kiện còn mở, COD chưa thu 1.000.000 đồng; 900.000 đồng của T-27 không đổi |

Nhánh biên bổ sung: nếu kết quả giao K-203 xảy ra trước bàn giao nhưng đến máy chủ muộn, không tự cộng thêm một lần giao hoặc tự phục hồi quyền giao ở T-27. Đối chiếu bằng chứng giao, quét kiểm đếm và hiệu lực phiếu; nếu có mâu thuẫn, giữ lịch sử và chuyển cho người có quyền xử lý trước khi phát hành lại kế hoạch.

## 7. Yêu cầu nghiệp vụ và tiêu chí nghiệm thu trọng tâm

Các yêu cầu dưới đây gắn trực tiếp với vận hành giao nhận, không thay thế đặc tả chung về giao diện hoặc phân quyền.

| Mã | Yêu cầu | Tiêu chí nghiệm thu quan sát được |
|---|---|---|
| QTT-01 | Phát hiện tuyến có rủi ro quá tải theo thời gian và ràng buộc | Với dữ kiện T-27, hiển thị thiếu 11 phút theo kế hoạch có dự phòng, quỹ còn lại 120 phút và nguồn/thời điểm dữ liệu |
| QTT-02 | Không kết luận đủ tải chỉ từ số kiện | Tuyến có tổng thời gian phù hợp nhưng một điểm dự kiến quá hạn vẫn có cảnh báo nêu rõ điểm và độ trễ dự kiến |
| QTT-03 | Đánh giá ảnh hưởng hai chiều của hỗ trợ | Phương án chuyển đủ cụm hiển thị T-27 cần 107 phút, S-08 dùng thêm 45 phút; bao gồm thời gian bàn giao, không chỉ phần giao hàng |
| QTT-04 | Chỉ chuyển kiện đủ điều kiện và đúng phiên bản | Nếu một kiện đã có kết quả giao hợp lệ hoặc phân công thay đổi trước xác nhận, hệ thống không áp dụng đề xuất cũ cho kiện đó; yêu cầu cập nhật lại danh sách |
| QTT-05 | Quét trùng không làm tăng thực nhận | Quét K-201 hai lần trên cùng phiếu vẫn chỉ có một K-201; tổng kiện và nghĩa vụ COD không đổi |
| QTT-06 | Không hoàn tất giả khi thiếu hàng | Thiếu K-206 thì không xác nhận đủ 6 kiện; nếu có quyền nhận một phần, phải lưu được tập còn thiếu và trách nhiệm giữ hàng còn mở |
| QTT-07 | Tách hàng, COD chưa thu và tiền đã thu | Bàn giao đủ cụm không đổi người giữ 900.000 đồng; S-08 chưa phát sinh tiền đã thu cho đến khi có giao dịch thu hợp lệ |
| QTT-08 | Không nhân tiền theo kiện | VD-052 hai kiện hiển thị tổng phải thu 600.000 đồng theo điều kiện giao đủ, không phải 1.200.000 đồng |
| QTT-09 | Giữ lịch sử khi sự kiện đến muộn | Kết quả giao đến sau đề xuất được đưa vào xác minh; không tự hạ kiện đã giao hợp lệ về chưa giao bằng một sự kiện phân công |
| QTT-10 | Có trách nhiệm rõ khi làm dự phòng mất mạng | Phiếu dự phòng hợp lệ lưu hai bên, mã kiện, giờ thực tế và giờ nhập; dữ liệu mâu thuẫn khi đồng bộ được treo đối soát, không tạo hai quyền giao đồng thời |
| QTT-11 | Không cân tiền bằng sửa kết quả giao | Khi tiền thực đếm lệch bảng kê, xuất hiện hồ sơ chênh lệch và người phụ trách; số đã thu có bằng chứng không tự bị ghi lại để xóa chênh lệch |
| QTT-12 | Kết ca không xóa ngoại lệ | Màn hình kết ca thể hiện riêng hàng còn trách nhiệm, tiền chưa đối soát và bằng chứng còn thiếu, cùng người tiếp tục xử lý |

### Quyền quyết định cần thống nhất

- **Điều phối:** được đề xuất, thay đổi kế hoạch trong phạm vi cho phép và xử lý đề xuất hết hạn; không được thay người nhận xác nhận thực nhận.
- **Người giao và người nhận:** xác nhận hàng thực tế theo vai trò; không tự xóa kiện thiếu khỏi lịch sử phiếu.
- **Người kiểm soát/đối soát:** giải quyết mâu thuẫn, lệch tiền hoặc bằng chứng không khớp theo thẩm quyền; quyết định phải có lý do và lịch sử.

Nếu một người được kiêm nhiều vai trò, vẫn cần lưu họ đã xác nhận với vai trò nào. Những bước phải có hai bên hoặc phải có phê duyệt độc lập không được bỏ chỉ vì giao diện dùng chung một tài khoản ca.

## 8. Bảng theo dõi và chỉ số để cải thiện điều phối

Một dòng tuyến trên bảng theo dõi nên cho biết: ca kết thúc lúc nào, điểm/kiện còn mở, dự báo hoàn tất, mốc có dự phòng, điểm có nguy cơ quá hạn, lần đồng bộ cuối, đề xuất hỗ trợ đang chờ và người phụ trách. Nhấn vào cảnh báo phải xem được danh sách tạo nên cảnh báo, không chỉ một màu đỏ.

Đối với bàn giao, cần tách số **đề xuất**, **đã hẹn**, **đã thực nhận**, **chờ đồng bộ** và **có chênh lệch**. Nếu gộp các trạng thái này thành “đã chuyển”, điều phối có thể tưởng tuyến nguồn đã nhẹ tải dù hàng vẫn nằm trên xe nguồn.

Một số chỉ số hữu ích:

- Tỷ lệ tuyến được cảnh báo nhưng không cần hỗ trợ sau khi xác minh, kèm lý do như dữ liệu cũ hoặc ước lượng phục vụ sai.
- Thời gian từ cảnh báo có căn cứ đến quyết định hỗ trợ, tách khỏi thời gian từ quyết định đến thực nhận.
- Số phút bàn giao thực tế so với dự kiến, theo loại điểm hẹn và quy mô cụm.
- Tỷ lệ phiếu có thiếu/thừa/sai mã, tính trên số phiếu đã thực hiện, không tính đề xuất đã hủy.
- Số kiện không xác định được người giữ sau chuyển, số xung đột phân công và tuổi của hồ sơ chưa xử lý.
- Tỷ lệ điểm đúng hạn sau hỗ trợ của cả tuyến nguồn lẫn tuyến nhận; không chỉ đo kết quả đẹp lên ở tuyến nguồn.
- Chênh lệch COD và thời gian xử lý chênh lệch, phân biệt tiền chưa thu, đã thu nhưng chưa nộp và tiền đã bàn giao có xác nhận.

Khi so sánh các ca, phải dùng cùng định nghĩa và ghi rõ mẫu số. Không lấy số phiếu bàn giao nhiều làm thành tích nếu phần lớn phát sinh do chia tuyến ban đầu không phù hợp. Mục tiêu là giao đúng cam kết với trách nhiệm rõ ràng, không phải tối đa hóa số lần chuyển hàng.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Chia đều 18 kiện cho hai người rồi kết luận hết quá tải | Số điểm, đường đi và thời gian phục vụ không tỷ lệ với số kiện; tuyến ít kiện vẫn trễ hạn | Sai: dùng 6/18 nhân 131 phút. Đúng: tách đường đi, phục vụ, kết ca, bàn giao, dự phòng và kiểm tra ETA từng điểm |
| 2 | Đánh dấu đã chuyển ngay khi ca nhận chấp nhận đề xuất | Nhầm đồng ý nhận việc với thực nhận; tuyến nguồn vẫn cầm hàng nhưng màn hình báo nhẹ tải | Giữ trạng thái đề xuất đến khi đủ bằng chứng bàn giao; chỉ đổi người giữ đúng tập thực nhận và đúng phiên bản |
| 3 | Quét lặp K-204 làm tăng thực nhận hoặc tăng thêm 250.000 đồng | Không nhận diện sự kiện lặp và không đối chiếu tập mã duy nhất | Xử lý lặp theo mã sự kiện/khóa nghiệp vụ và cặp phiếu–kiện; lưu dấu lần lặp nhưng không đổi số kiện hay tạo giao dịch thu |
| 4 | Bản tin đến sau ghi đè kết quả đã giao thành chưa giao | Nhầm thứ tự nhận tin với thứ tự nghiệp vụ; có thể phát hai quyền giao và mất bằng chứng | So giờ xảy ra, phiên bản, nguồn và bằng chứng; mâu thuẫn phải có người xử lý, không xóa lịch sử gốc |
| 5 | Chia đôi COD 400.000 đồng để cho giao một trong K-205, K-206 | Tự tạo quy tắc giao một phần trái điều kiện giao đủ của VD-055 | Khóa giao đơn lẻ; giữ nhóm ràng buộc hoặc chỉ nhận giữ hộ khi được phép; chưa có quy tắc thu thì không tạo số phải thu suy đoán |
| 6 | Coi 1.250.000 đồng chưa thu là tiền S-08 đã nhận; trừ tiền thiếu của ca cũ vào đó | Trộn nghĩa vụ khách hàng với trách nhiệm tiền mặt của nhân viên; bảng kê mất dấu nguồn chênh lệch | Tách tiền chưa thu, đã thu, đã nộp và đã chuyển có xác nhận; chênh tiền phải có hồ sơ riêng, không đổi COD của cụm chuyển |
| 7 | Mất mạng thì mỗi thiết bị tự phát một phân công có hiệu lực | Hai bên có thể đồng thời được giao cùng kiện; giờ đồng bộ che mất thời điểm thực nhận | Dùng phiếu dự phòng đã được phép, mã phiếu duy nhất, xác nhận hai bên và giờ thực tế; khi đồng bộ giữ xung đột chờ đối soát thay vì tự ghi đè |
| 8 | Đóng ca là xóa hết hàng mở, tiền lệch và hồ sơ thiếu bằng chứng | Nhầm kết thúc thời gian làm việc với hoàn tất trách nhiệm; không còn người tiếp tục xử lý | Kiểm riêng tồn trách nhiệm hàng, bảng kê tiền và bằng chứng; mỗi mục mở phải có chủ xử lý và trạng thái tiếp theo trước khi kết ca theo quyền |

## Bài thực hành

Các bài độc lập; số liệu ở mỗi bài chỉ dùng cho bài đó. Bài 1 luyện tính tải, bài 2 kiểm soát sự kiện biên, bài 3 xử lý tập kiện và tiền, bài 4 tổng hợp quyết định hỗ trợ.

### Bài 1. Tuyến ít kiện vẫn thiếu thời gian

Lúc 15:00, tuyến E-11 còn 7 kiện tại 6 điểm, kết ca 16:30. Dự báo còn 38 phút di chuyển, 6 phút phục vụ mỗi điểm, 10 phút kết ca và 12 phút dự phòng. Các thành phần không trùng nhau, chưa có bàn giao. Một điểm chỉ nhận đến 15:45 nhưng ETA hiện tại là 15:50; các điều kiện khác đã được kiểm tra đạt.

Yêu cầu: tính tổng thời gian có/không dự phòng, mốc hoàn tất tương ứng và số phút thiếu so với ca. Kết luận có được xếp tuyến bình thường không, nêu lý do và một hướng hỗ trợ cần đánh giá.

### Bài 2. Kết quả giao đến muộn trước lúc kiểm đếm

Phiếu đề xuất P-31 lúc 14:05 có X-07, X-08, X-09 từ R-1 sang R-2, chưa có hiệu lực. Lúc 14:10, máy chủ nhận kết quả giao X-07, thiết bị ghi xảy ra 13:55, kèm bằng chứng giao hợp lệ đã được người có quyền xác minh. Lúc 14:15, hai bên kiểm đếm chỉ có X-08 và X-09; X-08 được quét hai lần. Không có COD và không có bằng chứng bàn giao nào trước đó.

Yêu cầu: xác định tập kiện đủ điều kiện tiếp tục chuyển, số kiện thực nhận duy nhất, trạng thái/trách nhiệm của X-07 và những cập nhật phải làm trước khi R-2 được quyền giao. Viết một tiêu chí Given–When–Then chống cập nhật sai thứ tự.

### Bài 3. Thiếu một kiện trong nhóm giao đủ và lệch bảng kê tiền

H-41 dự kiến chuyển A-01, A-02 thuộc V-A với COD 480.000 đồng cho cả cặp, chỉ giao đủ; A-03 thuộc V-B có COD 120.000 đồng. Thực tế chỉ có A-01 và A-03. Chính sách bài này không cho nhận giữ hộ kiện lẻ của nhóm giao đủ; cho phép chuyển một phần danh sách sau phê duyệt và tính lại tải. Chưa kiện nào có kết quả giao. Tuyến nguồn có bảng kê 700.000 đồng đã thu ở các lần giao trước, nay nộp được 650.000 đồng; không có chi, hoàn tiền hay bàn giao tiền khác.

Yêu cầu: nêu tập có thể đề xuất thực nhận, tập còn thuộc trách nhiệm nguồn và COD chưa thu chuyển theo phần thực nhận. Liệt kê việc cần xác minh với A-02 và cách ghi nhận 50.000 đồng chênh lệch. Nêu rõ có được khẳng định tải sau chuyển đạt từ số kiện hay không.

### Bài 4. Thời gian bàn giao tăng sát giới hạn

T-27 từ 14:00 còn quỹ 120 phút đến cuối ca, 18 kiện/14 điểm. Phương án chuyển 6 kiện tại 5 điểm sang S-08 làm phần còn lại của T-27 có: 43 phút di chuyển, 36 phút phục vụ, 10 phút kết ca, 10 phút dự phòng. S-08 dư 55 phút sau kế hoạch gốc; phần nhận thêm cần 12 phút đường vòng, 20 phút phục vụ, 5 phút dự phòng. Ban đầu mỗi bên tính bàn giao 8 phút; ngay trước xác nhận, thời gian đó tăng thành **18 phút cho mỗi bên**. Chưa bên nào nhận hàng thực tế.

Sáu kiện là K-201, K-202 thuộc VD-052 (600.000 đồng, giao đủ cặp); K-203 thuộc VD-053 (không COD); K-204 thuộc VD-054 (250.000 đồng); K-205, K-206 thuộc VD-055 (400.000 đồng, giao đủ cặp). T-27 vẫn chịu trách nhiệm 900.000 đồng đã thu từ trước và phương án không chuyển tiền mặt. Với kế hoạch 8 phút ban đầu, T-27 đến điểm hạn 14:40 lúc 14:35; S-08 hoàn tất các điểm nhận thêm trước 15:25, hạn nhận từ 15:30; các điểm gốc của S-08 đạt hạn. Các điều kiện sức chứa và quyền thu hộ đã đạt.

Yêu cầu đầu ra là một kết luận điều phối có bốn phần:

**4.1.** Tính lại tổng nhu cầu có dự phòng của T-27 và phần thời gian S-08 phải dùng thêm. Hai tuyến còn dư bao nhiêu phút?

**4.2.** Có được kết luận phương án hoàn toàn khả thi chỉ từ hai tổng thời gian không? Cần kiểm tra lại điều gì?

**4.3.** Nếu sau đó S-08 xác nhận nhận đủ thật 6 kiện, đủ điều kiện chuyển và quét trùng K-204 một lần, hệ thống phải ghi nhận bao nhiêu kiện và bao nhiêu COD chưa thu?

**4.4.** Nếu T-27 nộp được 850.000 đồng trong khi bảng kê tiền đã thu còn trách nhiệm là 900.000 đồng và không có khoản chi, hoàn tiền hay bàn giao tiền nào khác, phải ghi nhận việc gì? Có được trừ 50.000 đồng vào COD của cụm chuyển không?

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.** Phục vụ là 6 × 6 = 36 phút. Không dự phòng: 38 + 36 + 10 = 84 phút, dự kiến kết thúc 16:24. Có dự phòng: 84 + 12 = 96 phút, mốc bảo vệ 16:36. Quỹ 90 phút nên thiếu 6 phút theo kế hoạch có dự phòng. Tuyến không bình thường: ngoài thiếu dự phòng còn có điểm dự kiến trễ 5 phút. Có thể đánh giá đổi thứ tự để cứu hạn 15:45 hoặc chuyển cụm điểm cho tuyến hợp lệ, nhưng phải kiểm lại tải cả hai bên; số 7 kiện không đủ để kết luận nhẹ tải.

**Bài 2.** Chỉ X-08 và X-09 còn đủ điều kiện tiếp tục xem xét; hai mã duy nhất, không phải ba lượt quét. X-07 giữ kết quả đã giao được xác minh, gắn người thực hiện lần giao và bằng chứng, không có trách nhiệm giữ hàng mới ở R-2. Đề xuất chưa có hiệu lực phải được cập nhật tập kiện, phiên bản và tải của cả hai tuyến; R-2 cần chấp nhận bản mới rồi hai bên xác nhận thực nhận theo quy trình. Given X-07 có kết quả giao hợp lệ xảy ra trước đề xuất, When bản tin phân công cũ hoặc sự kiện đến muộn được xử lý, Then không hạ X-07 về chưa giao, không giao lại cho R-2, giữ lịch sử và bằng chứng. Thứ tự nhận tin không thay được hiệu lực nghiệp vụ.

**Bài 3.** Chỉ đề xuất thực nhận A-03, và chỉ xác nhận sau phê duyệt, tính lại tải. A-01 không được giao đơn lẻ hoặc chuyển giữ hộ theo chính sách bài; A-01 và trách nhiệm làm rõ A-02 vẫn ở tuyến nguồn, không gắn A-02 cho người nhận khi chưa có hàng. COD chưa thu theo A-03 là 120.000 đồng; 480.000 đồng của V-A vẫn mở nguyên nhóm, không chia đôi. Đối chiếu lần quét, người giữ cuối, vị trí vật lý và phiếu liên quan để tìm A-02, mở ngoại lệ nếu chưa xác định; không gọi A-02 đã mất khi chưa xác minh. Ghi đã nộp 650.000 đồng, còn 50.000 đồng phải nộp/giải trình gắn người chịu trách nhiệm và bằng chứng đối soát; không trừ vào 120.000 đồng chưa thu. Không đủ dữ kiện để khẳng định tải mới vì bỏ cả nhóm có thể thay đổi số điểm và đường đi.

**Bài 4.**

**4.1.** T-27: 43 + 36 + 10 + 18 + 10 = **117 phút**, dư **3 phút** so với cuối ca. S-08: 12 + 20 + 18 + 5 = **55 phút**, dùng hết quỹ dư 55 phút, còn **0 phút**. Phần dự phòng đã nằm trong các tổng này, không cộng thêm lần nữa.

**4.2.** Chưa đủ. Phải tính lại ETA từng điểm và ảnh hưởng đến phần việc gốc của S-08 vì thời gian bàn giao tăng. Đặc biệt kiểm tra điểm hạn 14:40 của T-27, các điểm chuyển và giờ thực tế có thể bắt đầu bàn giao. Không mặc định cộng cùng một mức trễ cho mọi điểm khi thứ tự tuyến có thể đổi. S-08 không còn khoảng linh hoạt ngoài dự phòng đã tính, nên cần đánh giá lại rủi ro trước khi quyết định.

**4.3.** Vẫn là **6 kiện** và tổng nghĩa vụ COD chưa thu **1.250.000 đồng**. Quét trùng không tạo kiện thứ bảy, không tạo tiền đã thu và không cộng thêm 250.000 đồng.

**4.4.** Ghi khoản đã nộp **850.000 đồng** và **50.000 đồng** còn phải giải trình/nộp, gắn người chịu trách nhiệm và bằng chứng đối soát. Không được trừ vào nghĩa vụ COD chưa thu của khách ở cụm chuyển vì hai khoản có nguồn gốc và trách nhiệm khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tổng nhu cầu thời gian thấp hơn quỹ ca vẫn chưa chứng minh mọi điểm sẽ được phục vụ đúng hạn?
2. Chấp nhận đề xuất chuyển tuyến khác xác nhận thực nhận ở điểm nào; trong lúc chờ, ai chịu trách nhiệm với kiện đang giữ?
3. Một vận đơn có nhiều kiện thì có luôn được chia đều COD để giao một phần không? Cần căn cứ nào?
4. Vì sao phải lưu cả giờ sự kiện xảy ra và giờ máy chủ nhận, nhưng không được chỉ dùng giờ thiết bị để quyết định mọi xung đột?
5. Quét trùng cùng kiện trong một phiếu khác gì cùng kiện xuất hiện ở hai phiếu đang mở?
6. Bàn giao hàng qua phiếu dự phòng lúc mất mạng cần giữ bằng chứng nào để không tạo khoảng trống trách nhiệm khi đồng bộ?
7. Có thể kết thúc ca mà hồ sơ COD hoặc bằng chứng giao hàng vẫn mở không; điều kiện kiểm soát tối thiểu là gì?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–7</summary>

1. Tổng thời gian chỉ kiểm quỹ chung, còn mỗi điểm có hạn riêng và thứ tự phục vụ riêng. Một điểm có thể trễ dù tuyến kết thúc trước giờ; phải tính ETA từng điểm và kiểm cả tuyến nhận hỗ trợ.
2. Chấp nhận là đồng ý tham gia phương án đúng phiên bản, chưa chứng minh hàng đã đổi tay. Người giữ hiện tại vẫn chịu trách nhiệm theo trạng thái/bằng chứng đang có cho đến mốc chuyển trách nhiệm hợp lệ, không phải mặc nhiên do người nhận đề xuất chịu.
3. Không. Phải căn cứ điều kiện giao đủ/giao một phần và quy tắc thu được phê duyệt theo phần hàng. Nếu chưa có quy tắc thì chặn việc tạo số phải thu không xác định; không lấy số kiện làm căn cứ chia tiền.
4. Hai thời điểm giúp nhận diện sự kiện đến muộn, độ trễ và dữ liệu cũ. Đồng hồ thiết bị có thể sai, nên vẫn phải xét phiên bản phân công, quan hệ sự kiện và bằng chứng giao/bàn giao; mâu thuẫn cần người có quyền giải quyết.
5. Quét trùng trong một phiếu là vấn đề chống lặp: không tăng tập mã duy nhất hay COD. Hai phiếu là xung đột giữ chỗ/phân công: phải chọn phiếu được phép tiếp tục, kiểm lại phiên bản và không để cả hai cùng chuyển quyền giao.
6. Cần mã phiếu dự phòng duy nhất, tập kiện thực nhận, người giao/nhận và xác nhận hai bên, địa điểm, giờ hiệu lực thực tế; khi nhập lưu thêm giờ máy chủ nhận. Chỉ dùng quy trình đã được phép và xử lý xung đột trước khi phát sinh quyền giao chồng lấn, vì giờ đồng bộ không đại diện cho giờ đổi người giữ.
7. Có thể theo quy trình cho phép, vì hết ca không đồng nghĩa hoàn tất mọi trách nhiệm. Cần chỉ rõ hàng còn ai giữ, khoản tiền nào chưa đối soát, bằng chứng nào còn thiếu, ai tiếp tục xử lý và mốc xử lý; không đóng sạch hồ sơ từ một thao tác kết ca.

</details>

## Checklist nghiệm thu

- [ ] Công thức tải nêu đủ đường đi, phục vụ, kết ca, bàn giao và dự phòng; không cộng/trừ trùng một thành phần.
- [ ] Bảng tuyến hiển thị riêng dự kiến hoàn tất, mốc có dự phòng, quỹ còn lại và thời điểm dữ liệu được xác minh.
- [ ] Mỗi phương án hỗ trợ được kiểm ETA từng điểm, sức chứa, quyền thu hộ và ảnh hưởng đến phần việc gốc của tuyến nhận.
- [ ] Phiếu chuyển có tập mã kiện, liên kết vận đơn, nhóm giao đủ và phiên bản phân công được kiểm lại khi xác nhận.
- [ ] Chấp nhận đề xuất không tự đổi người giữ; đúng tập thực nhận chỉ đổi trách nhiệm khi đủ xác nhận hoặc bằng chứng dự phòng hợp lệ.
- [ ] Kiểm thử quét trùng cho thấy số kiện duy nhất và nghĩa vụ COD không tăng; nhật ký vẫn lưu dấu sự kiện lặp.
- [ ] Kiểm thử thiếu kiện không cho hoàn tất đủ; phần chưa nhận có người chịu trách nhiệm, nhóm ràng buộc không bị giao đơn lẻ trái phép.
- [ ] Kết quả giao đến muộn được kiểm cùng bằng chứng và phiên bản; bản tin phân công không tự hạ một kết quả đã giao hợp lệ.
- [ ] Luồng mất mạng lưu giờ thực tế và giờ nhập riêng, bằng chứng hai bên; không tạo hai quyền giao đồng thời khi đồng bộ.
- [ ] COD chưa thu, tiền đã thu, đã nộp và đã chuyển có xác nhận được đối chiếu riêng; lệch tiền mở hồ sơ thay vì sửa kết quả giao.
- [ ] Nếu tập chuyển hoặc thời gian bàn giao đổi, hệ thống yêu cầu tính lại tải và hạn nhận của cả hai tuyến trước khi áp dụng.
- [ ] Kết ca thể hiện hàng, tiền, bằng chứng còn mở cùng chủ xử lý; chỉ số bàn giao phân biệt đề xuất, thực nhận và chờ đối soát.

## Tổng kết

Một quyết định hỗ trợ chỉ hoàn tất về nghiệp vụ khi **tải sau chuyển khả thi, tập kiện thực nhận chính xác, trách nhiệm giữ hàng liên tục và dòng tiền không bị trộn lẫn**. Cảnh báo quá tải giúp bắt đầu quyết định; nhật ký quét, bằng chứng giao hàng và bảng kê COD mới giúp chứng minh quyết định đã được thực hiện đúng.

## Tài liệu tham khảo

Các tiêu chuẩn dưới đây hỗ trợ mô hình dữ liệu và truy vết, không tự quy định ngưỡng quá tải, ca làm hoặc cách chia COD của doanh nghiệp. Tra cứu theo tên tiêu chuẩn tại cổng chính thức; quy tắc vận hành cụ thể vẫn phải được đơn vị phê duyệt.

1. [GS1 — EPCIS, phiên bản 2.0](https://www.gs1.org/): Tra cứu cấu trúc sự kiện truy vết, thời điểm xảy ra/ghi nhận, địa điểm và bên liên quan để thiết kế nhật ký quét và bằng chứng bàn giao.
2. [GS1 — Core Business Vocabulary, phiên bản 2.0](https://www.gs1.org/): Tra cứu từ vựng bước nghiệp vụ, trạng thái và giao dịch liên quan, giúp phân biệt sự kiện giao hàng với chuyển phân công hoặc chuyển người giữ hàng.
3. [GS1 — Global Traceability Standard](https://www.gs1.org/): Tra cứu sự kiện theo dõi trọng yếu và dữ liệu cần giữ qua các bên trong chuỗi cung ứng, dùng rà soát khả năng truy trách nhiệm khi nhận thiếu hoặc bàn giao giữa ca.
