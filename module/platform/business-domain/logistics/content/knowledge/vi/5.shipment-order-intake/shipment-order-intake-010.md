# Thực hành xử lý đơn bị tạo trùng rồi đổi địa chỉ sau khi phân tuyến

> Hai hồ sơ đơn giống nhau không có nghĩa là có hai bộ hàng, còn địa chỉ đã sửa trên màn hình không có nghĩa người đang giữ kiện đã dừng tuyến cũ. Bài thực hành yêu cầu khép được cả hai việc: giữ một nghĩa vụ vận chuyển đúng và chuyển chỉ dẫn giao có kiểm soát, không làm mất dấu kiện, lần giao, bằng chứng hay tiền thu hộ.

## Mục tiêu học tập

- Phân biệt hồ sơ tạo trùng với bộ hàng vật lý độc lập bằng mã ý định và bằng chứng nhận giữ.
- Lập hồ sơ thu hồi các nhiệm vụ phát sinh từ đơn trùng mà vẫn giữ được lịch sử tra cứu.
- Xác định điều kiện kích hoạt chỉ dẫn mới khi tuyến cũ hoặc thiết bị chưa xác nhận dừng.
- Đối chiếu trạng thái đơn, vận đơn, kiện và lần giao tại từng mốc dữ liệu, không áp bản tin muộn như kết quả mới.
- Kiểm chứng tổng COD kế hoạch, thực thu, thực nộp và hồ sơ chênh lệch sau giao một phần.

## 1. Phạm vi bài thực hành

Bài này đặt người học vào vai trò phân tích nghiệp vụ của một mạng giao nhận nội địa. Sự cố bắt đầu ở khâu tiếp nhận: khách gửi lại cùng yêu cầu do không nhận được phản hồi, nhưng hệ thống lại tạo thêm đơn. Khi hàng đã được nhận và phân tuyến, khách yêu cầu đổi địa chỉ. Cách xử lý cần nối được dữ liệu tiếp nhận với hiện trạng vận hành, không dừng ở thao tác gộp dòng hoặc sửa một trường địa chỉ.

Tất cả mã, địa điểm, số tiền, thời điểm, vai trò và quy tắc dưới đây là **dữ liệu giả định cho bài học**, không phải chính sách của một nhà vận chuyển cụ thể. A và B chỉ là hai điểm giao quy ước, không phải địa chỉ thật. D1, D2 là hai ngày vận hành liên tiếp; mọi giờ trong đề cùng múi giờ UTC+07:00.

Bốn điều cần phân biệt xuyên suốt:

| Đối tượng | Ý nghĩa trong bài | Không được suy diễn |
|---|---|---|
| Đơn hàng | Hồ sơ yêu cầu dịch vụ của khách | Có hai hồ sơ không chứng minh có hai ý định đặt dịch vụ |
| Kiện hàng | Đơn vị vật lý được nhận giữ và bàn giao | Có thêm nhãn hoặc dòng dữ liệu không làm tăng số kiện thật |
| Vận đơn | Phạm vi dịch vụ vận chuyển gắn với các kiện | Mã vận đơn được tạo chưa chứng minh bên vận chuyển đã nhận hàng |
| Lần giao | Một lần thực hiện giao, có phạm vi kiện và kết quả chi tiết | Sửa địa chỉ hoặc gửi lại bản tin không tự tạo ra lần giao mới |

Bài học không yêu cầu xây dựng thuật toán chống trùng hay phần mềm điều phối. Sản phẩm cần tạo là **hồ sơ quyết định vận hành**: dữ kiện nào đủ để kết luận trùng, phần việc nào phải dừng, chỉ dẫn nào đang hiệu lực, ai giữ từng kiện và kết quả nào được phép công bố.

## 2. Bộ dữ liệu đầu vào và quy tắc dịch vụ

### 2.1. Yêu cầu gốc và hai hồ sơ được tạo

Khách hàng doanh nghiệp `KH-09` gửi yêu cầu từ kênh kết nối `KENH-S`. Phạm vi mã nguồn được xác định bằng tổ hợp **khách hàng + kênh + mã yêu cầu nguồn**. Các số tiền dưới đây tính bằng đồng Việt Nam.

| Trường | Giá trị đã xác nhận |
|---|---|
| Mã yêu cầu nguồn | `NG-901` |
| Mã ý định tạo mới | `TAO-901` |
| Phiên bản nội dung yêu cầu | `v1` |
| Điểm lấy | Kho người gửi `KHO-S` |
| Điểm giao ban đầu | Điểm A |
| Phần hàng thứ nhất | Một kiện `K-901-A`, COD 450.000 |
| Phần hàng thứ hai | Một kiện `K-901-B`, COD 350.000 |
| Tổng COD kế hoạch | 800.000 |
| Giao tách | Được phép theo từng kiện; thu đúng COD của kiện được nhận |
| Phí đổi điểm giao | Không phát sinh trong cấu hình giả định này |
| Quyền yêu cầu đổi địa chỉ | Đại diện đã đăng ký của `KH-09`; cần kiểm đúng phạm vi và thẩm quyền |

Khách gửi hai bản tin khác nhau về vận chuyển dữ liệu, nhưng cùng một ý định nghiệp vụ:

| Bản tin | Thời điểm gửi | Ý định và nội dung | Phản hồi quan sát được |
|---|---|---|---|
| `REQ-01` | D1 08:00 | `TAO-901`, `NG-901`, `v1`, hai kiện, COD 800.000 | Máy khách hết thời gian chờ, chưa biết kết quả |
| `REQ-02` | D1 08:01 | Gửi lại đúng `TAO-901` và nguyên nội dung `v1` | Nhận được một mã đơn mới |

Do lỗi tiếp nhận, phía vận chuyển đã tạo:

- `DH-901` từ `REQ-01`, vận đơn `VD-901`, chứa `K-901-A` và `K-901-B`.
- `DH-902` từ `REQ-02`, vận đơn `VD-902`, các dòng kiện dự kiến `DK-902-A` và `DK-902-B` được sinh từ cùng yêu cầu.

`DK-902-A` và `DK-902-B` chỉ là **dòng dự kiến của hồ sơ trùng**, chưa có bằng chứng nhận giữ và không được coi là hai kiện vật lý bổ sung. Hai kiện thật mang định danh `K-901-A`, `K-901-B`.

Không được chọn `DH-901` chỉ vì nó có số nhỏ hơn. Đề cung cấp thêm căn cứ: biên bản nhận hàng, nhãn đã đối chiếu tại kho và các hồ sơ bàn giao thực tế đều gắn với `VD-901`. Đây là một phần lý do chọn nó làm hồ sơ tiếp tục vận hành trong tình huống này.

### 2.2. Các bên và quyền quyết định

| Vai trò | Phạm vi được làm | Không được tự làm |
|---|---|---|
| Đại diện `KH-09` | Xác nhận cùng một ý định; gửi đề nghị đổi điểm giao | Xác nhận hàng đã được nhà vận chuyển dừng hoặc bàn giao |
| Tiếp nhận/chăm sóc khách | Tập hợp bản tin, xác thực yêu cầu, mở hồ sơ xử lý | Xóa hồ sơ trùng hoặc quyết định thay người giữ kiện bằng cách sửa dữ liệu |
| Điều phối | Dừng nhiệm vụ, kiểm năng lực tuyến mới và giao nhiệm vụ có hiệu lực | Khẳng định lái xe đã đọc chỉ dẫn khi thiết bị chưa phản hồi |
| Người giữ kiện | Xác nhận thực trạng và bàn giao đúng kiện | Tự đổi COD, tự chọn địa chỉ khác hoặc giao theo một cuộc gọi chưa được chấp thuận |
| Người duyệt thay đổi | Chấp thuận phạm vi, điều kiện và điểm hiệu lực | Biến yêu cầu chờ thành kết quả giao đã xảy ra |
| Thu quỹ/đối soát | Đối chiếu khoản thu và số thực nhận | Sửa POD hoặc số khách đã trả để che chênh lệch nộp tiền |

### 2.3. Quy tắc riêng của tình huống

1. Gửi lại cùng mã ý định và nội dung không tạo thêm nghĩa vụ vận chuyển, kiện vật lý hoặc COD. Cùng mã mà nội dung khác phải được nhận diện là xung đột hoặc yêu cầu sửa, không tự chọn bản đến sau.
2. Trước khi hợp nhất hiển thị, phải xác định hồ sơ nào có nhận giữ, nhiệm vụ, nhãn hoặc kết quả thực tế. Không xóa lịch sử của hồ sơ bị xác định trùng.
3. Sau khi hàng được nhận, thay địa chỉ là một yêu cầu điều chỉnh dịch vụ có kiểm soát. Không dùng thao tác sửa dữ liệu đầu vào để lách việc dừng tuyến, bàn giao hoặc phê duyệt.
4. Phê duyệt đổi địa chỉ và kích hoạt nhiệm vụ giao mới là hai mốc khác nhau. Tuyến mới chỉ được mở sau khi phạm vi cũ đã bị thu hồi và người có trách nhiệm xác nhận không còn thực hiện giao theo chỉ dẫn cũ.
5. Nếu thiết bị ngoại tuyến, lệnh đã gửi chỉ chứng minh đã phát yêu cầu. Điều phối phải theo dõi việc dừng thực tế bằng kênh được chấp nhận; chưa đủ căn cứ thì giữ phần hàng ở trạng thái chờ điều chỉnh và không giao thêm người thứ hai.
6. COD được giữ nguyên: 450.000 cho A, 350.000 cho B. Địa chỉ mới không tạo lại khoản phải thu và không làm hàng đã giao được giao lần nữa.
7. Một bản tin kết quả gửi lại với cùng căn cứ không được tạo thêm POD, lần giao hoặc giao dịch thu. Sự kiện đến muộn phải được xét theo thời điểm sự việc và quan hệ với bằng chứng đã chấp nhận, không theo thứ tự nhận đơn thuần.
8. Chỉ xác nhận giao cho đúng phần hàng có bằng chứng người nhận hợp lệ. Tiền khách đã trả, tiền nhân viên nộp và tiền chuyển cho chủ hàng là các mốc khác nhau.

## 3. Nhật ký sự việc cần xử lý

### 3.1. Từ tạo trùng đến phát hiện hai tuyến

| Mốc D1 | Dữ kiện có trong đề | Căn cứ cần lưu |
|---|---|---|
| 08:00–08:01 | Hai bản tin `REQ-01`, `REQ-02` có cùng ý định và nội dung | Mã nguồn, mã ý định, nội dung gốc và kết quả từng bản tin |
| 08:02 | Hệ thống đã tồn tại cả `DH-901` và `DH-902` | Lịch sử tạo hai hồ sơ, không tự sửa hồi tố thành chỉ có một |
| 08:30 | `KHO-S` và nhân viên nhận đủ hai kiện thật của `VD-901` | Biên bản `BG-01`, danh sách hai mã kiện và xác nhận bên nhận |
| 08:40 | Hai kiện được phân nhiệm vụ `TT-01`; `NV-01` kiểm và xác nhận nhận đủ theo `BG-01B`, hướng điểm A | Phạm vi nhiệm vụ, chỉ dẫn `v1` và bằng chứng nhận giữ |
| 08:45 | Hồ sơ trùng `DH-902` sinh nhiệm vụ dự kiến `TT-02` cho `NV-03` | Chưa có xác nhận nhận hai kiện dự kiến của hồ sơ này |
| 08:50 | Tiếp nhận phát hiện hai đơn cùng nguồn; đại diện khách xác nhận chỉ gửi một bộ hai kiện, nhãn `VD-902` chưa dán; báo điều phối | Hồ sơ sự cố `SC-TRUNG-01` và xác nhận khách/kho |
| 08:55 | Điều phối và `NV-03` xác nhận dừng `TT-02`; chưa nhận kiện nào | Kết quả thu hồi nhiệm vụ, không chỉ trạng thái gửi lệnh |

Tại 08:50, chưa được gộp cả hai nhiệm vụ thành một dòng “đang giao”. Cần trả lời: `NV-03` đã nhận hàng chưa, nhãn trùng có được dán không, một đối tác khác có nhận yêu cầu lấy/giao không? Đề xác nhận `TT-02` chỉ là dự kiến và `NV-03` chưa nhận hàng, nên có thể thu hồi phạm vi đó mà không giả vờ đã nhận hoàn hàng.

### 3.2. Đổi điểm giao khi tuyến cũ đang có hiệu lực

| Mốc D1 | Sự việc | Kết luận được phép tại mốc đó |
|---|---|---|
| 09:05 | Đại diện hợp lệ của `KH-09` yêu cầu chuyển cả hai kiện sang điểm B | Có đề nghị `DC-01`; chưa có điểm giao mới đã được kích hoạt |
| 09:08 | Điểm B, người liên hệ, giờ tiếp cận và năng lực tuyến đã được kiểm; dịch vụ cho phép đổi | Đủ căn cứ trình duyệt phương án, không chứng minh đã dừng tuyến cũ |
| 09:10 | Người có quyền duyệt phương án `v2` cho hai kiện, COD không đổi; phát yêu cầu dừng `TT-01` | Phương án đã duyệt, nhưng việc thực hiện đổi còn chờ xác nhận dừng và kiểm nhận |
| 09:12 | Thiết bị `NV-01` mất mạng, lệnh dừng chưa có xác nhận trên thiết bị | Không được báo hoàn tất đổi địa chỉ; cần kiểm soát nguy cơ giao theo chỉ dẫn cũ |
| 09:25 | `NV-01` trở về điểm kiểm soát `BC-X`, dừng thực hiện giao; xác nhận đã nhận chỉ dẫn dừng | Có căn cứ dừng phần việc cũ; chưa coi bàn giao xong nếu chưa kiểm nhận kiện |
| 09:26–09:27 | `BC-X` kiểm đúng hai kiện và chấp nhận nhận giữ theo `BG-02` | Hai kiện do `BC-X` giữ; `TT-01` đã được kết thúc theo lý do điều chỉnh, không phải giao thành công |
| 09:30 | Điều phối kích hoạt chỉ dẫn B `v2`, tạo `TT-03`; không còn nhiệm vụ giao cũ đang hiệu lực với hai kiện | Được đưa phương án mới vào thực hiện |
| 09:35 | `NV-02` kiểm và nhận đủ hai kiện từ `BC-X` theo `BG-03` | `NV-02` giữ hai kiện để giao theo `TT-03` và chỉ dẫn `v2` |

Một quan sát lúc 09:25 được thiết bị ghi thành `EV-VE-BC` nhưng đến **10:06** mới xuất hiện ở máy chủ. Biên bản `BG-02` đã được tiếp nhận và chấp nhận lúc 09:27 qua kênh xác nhận tại bưu cục. Do đó, việc thiết bị đồng bộ muộn không làm mất căn cứ của quyết định 09:30.

Tuy nhiên, nếu không có `BG-02` hay căn cứ tương đương tại 09:30, không thể lấy dữ liệu xuất hiện lúc 10:06 để tuyên bố rằng người điều phối đã có đủ thông tin tại 09:30. Cần phân biệt **hồi dựng sự việc** với **đánh giá quyết định dựa trên dữ liệu đã biết**.

### 3.3. Giao một phần và đối soát COD

Lần giao `LG-901-01` tại điểm B có phạm vi hai kiện; kết quả được ghi theo từng kiện. Lần giao tiếp theo chỉ chứa phần còn mở.

| Mốc | Sự việc và bằng chứng | Kết quả hàng | Kết quả tiền |
|---|---|---|---|
| D1 10:00 | Người nhận chấp nhận `K-901-A`, POD `POD-A1`, sự kiện `EV-GIAO-A` | A giao thành công trong `LG-901-01` | Khoản thu `THU-A1` 450.000 |
| D1 10:02 | Người nhận chưa thể nhận B; kết quả có lý do và người tiếp tục giữ | B chưa giao; vẫn ở `NV-02` theo quy trình sau lần giao | Chưa thu 350.000 của B |
| D1 10:05 | Máy chủ tiếp nhận, kiểm và chấp nhận `EV-GIAO-A` | Được ghi kết quả giao A; vận đơn giao một phần | Ghi đúng một khoản thu 450.000 |
| D1 10:06 | Gửi lại `EV-GIAO-A` và đồng thời nhận `EV-VE-BC` cũ | Không tạo giao A lần thứ hai; không kéo A về bưu cục | Không tạo thêm `THU-A1` |
| D1 10:07 | Kết quả chưa giao B được kiểm và chấp nhận | Đóng chi tiết của lần giao đầu cho B; B chờ giao lại | Không ghi “thiếu nộp 350.000” vì tiền này chưa từng được thu |
| D2 11:00 | `LG-901-02` chỉ giao B; POD `POD-B2` hợp lệ | B giao thành công, A không có lần giao mới | Khoản thu `THU-B2` 350.000 |
| D2 16:00 | Quỹ xác nhận thực nhận 790.000 cho hai khoản thu trên | Không thay đổi POD hoặc kết quả nhận hàng | Phải nộp 800.000, thực nộp 790.000, chênh 10.000 cần xử lý |

Đề chỉ xác nhận tiền nhân viên bàn giao cho quỹ, **chưa cung cấp chứng từ chuyển trả chủ hàng**. Không được báo chủ hàng đã nhận đủ tiền.

## 4. Đề bài và sản phẩm cần nộp

Người học cần xây dựng một bộ hồ sơ có thể được dùng trong buổi nghiệm thu với vận hành, tiếp nhận và đối soát. Không chỉ trả lời bằng tên trạng thái.

1. **Kết luận sự cố trùng:** nêu căn cứ, hồ sơ được tiếp tục vận hành, hồ sơ bị đánh dấu trùng, các liên kết phải bảo toàn và những hậu quả đã phát sinh cần thu hồi.
2. **Bảng kiểm soát đổi địa chỉ:** liệt kê các mốc đề nghị, xác minh, duyệt, dừng cũ, nhận giữ, kích hoạt mới và bàn giao mới. Mỗi mốc phải có phạm vi kiện và căn cứ.
3. **Bảng đối tượng tại ba mốc:** D1 09:12, D1 10:07 và D2 16:00. Tách đơn, vận đơn, kiện, lần giao, nhiệm vụ và COD.
4. **Bảng xử lý sự kiện:** diễn đạt kết quả với bản tin tạo lại, sự kiện giao gửi lại và sự kiện trở về bưu cục đến muộn. Phân biệt giữ lịch sử với áp hiệu lực hiện tại.
5. **Tiêu chí nghiệm thu:** mô tả đầu vào, thao tác/sự kiện và kết quả quan sát được, bao gồm ít nhất các ca chặn tạo trùng, chặn tuyến mới khi chưa dừng cũ và chặn thu COD kép.

Hãy tự làm trước khi đọc phần đối chiếu. Mọi kết luận vượt dữ kiện, chẳng hạn “khách gian lận” hoặc “nhân viên làm mất 10.000”, đều không được chấp nhận trong sản phẩm này.

## 5. Sản phẩm mẫu: hồ sơ xử lý tạo trùng và đổi điểm giao

### 5.1. Căn cứ kết luận và lựa chọn hồ sơ tiếp tục

Hai yêu cầu khớp mã ý định, nguồn, khách và nội dung; khách xác nhận chỉ có một ý định gửi hai kiện. Kho chỉ bàn giao hai kiện gắn với `VD-901`. Nhiệm vụ `TT-02` của hồ sơ kia chưa nhận hàng. Với dữ kiện này, xác định `DH-902` là hồ sơ tạo trùng, không phải đơn mới có hàng độc lập.

Bảng quyết định tối thiểu:

| Phạm vi | Cách xử lý | Bằng chứng sau xử lý |
|---|---|---|
| `REQ-01`, `REQ-02` | Giữ cả hai bản tin cùng quan hệ gửi lại | Tra được mỗi lần gửi và phản hồi đã trả |
| `DH-901` | Tiếp tục là hồ sơ vận hành của yêu cầu `NG-901` | Liên kết `VD-901`, hai kiện, biên bản và nhiệm vụ thực tế |
| `DH-902` | Đánh dấu tạo trùng, dẫn đến `DH-901`, không cho tiếp tục sinh nghĩa vụ | Lý do, người duyệt, thời điểm và phạm vi xử lý |
| `VD-902`, dòng `DK-902-*` | Vô hiệu hóa phần dự kiến chưa thực hiện theo quy trình | Không có bằng chứng nhận giữ bị xóa hoặc tạo giả |
| `TT-02` | Thu hồi và xác nhận `NV-03` chưa nhận/thực hiện | Quyết định dừng và phản hồi người được giao |
| Nhãn dự kiến của hồ sơ trùng | Ngăn sử dụng; kiểm số đã in và số đã dán | Trong đề: nhãn trùng chưa dán, hai kiện thật giữ định danh gốc |
| COD của `DH-902` | Không cộng thêm 800.000 vào nghĩa vụ gốc | Tổng kế hoạch của yêu cầu vẫn 800.000 |

Giữ hồ sơ trùng để truy được vì sao khách thấy hai mã và vì sao một nhiệm vụ bị dừng. Không đổi nhãn “tạo trùng” thành “đã hoàn hàng”: hồ sơ trùng chưa từng được nhận hai kiện riêng để có thể xác nhận hoàn.

### 5.2. Nếu phát hiện đã có vận hành ở cả hai hồ sơ

Đây là **nhánh độc lập**, không cộng thêm vào dòng sự việc chính. Nếu `TT-02` cũng có xác nhận nhận giữ, chưa được hủy chỉ vì nội dung đơn giống nhau. Phải kiểm đếm từng mã kiện thật, đối chiếu ảnh/nhãn và hỏi khách liệu có lần gửi bổ sung. Có thể là hàng thật thứ hai, một sự kiện gắn sai mã hoặc hai bên cùng khai nhận cùng hai kiện.

Phần không đủ căn cứ phải có người xử lý và biện pháp ngăn giao kép. Không được giữ mọi hàng trên mạng vô thời hạn bằng một cờ chung, cũng không cho hai tuyến tiếp tục để “giao xong rồi tính”. Cần khoanh đúng kiện và hậu quả liên quan, xác định ai có thể dừng, ai đang giữ và ai có quyền chốt sự cố.

### 5.3. Thay chỉ dẫn mà không giao kép

#### 5.3.1. Hai lớp trạng thái của yêu cầu thay đổi

`DC-01` có thể đã **được duyệt** nhưng vẫn **chưa hoàn tất triển khai**. Nếu chỉ lưu một trạng thái “thành công”, màn hình sẽ che mất giai đoạn 09:10–09:30, khi tuyến cũ còn cần được dừng và hàng cần được nhận kiểm soát.

| Giai đoạn | Quyết định dịch vụ | Tình trạng thực hiện | Thông điệp vận hành phù hợp |
|---|---|---|---|
| 09:05 | Mới có đề nghị | Chưa kiểm điều kiện | Đã nhận đề nghị đổi điểm giao |
| 09:08 | Phương án khả thi | Chờ duyệt và triển khai | Đã xác minh điều kiện, chưa hoàn tất đổi |
| 09:10–09:12 | Phương án B đã được duyệt | Chưa xác nhận dừng cũ; có rủi ro ngoại tuyến | Đang thu hồi chỉ dẫn cũ; chưa thể xác nhận giao theo B |
| 09:27 | Phê duyệt vẫn hợp lệ | Cũ đã dừng, hai kiện tại `BC-X` có kiểm nhận | Đủ căn cứ chuẩn bị kích hoạt mới |
| 09:30–09:35 | Chỉ dẫn B `v2` có hiệu lực | Nhiệm vụ mới được tạo, sau đó bàn giao thật | Đang thực hiện theo B; vị trí/nhận giữ theo biên bản |

Sau 09:10, không được hiểu “chưa ACK” là mặc nhiên cho phép giao tiếp ở A. Quyết định thu hồi phải được đưa vào kiểm soát rủi ro ngay, còn **khả năng thực thi quyết định** cần được xác minh. Nếu chưa liên hệ được người giữ, phải báo tình trạng chưa kiểm soát được thay vì nói chỉ dẫn cũ đã được thay trên thiết bị.

#### 5.3.2. Dòng chuyển giao có điểm dừng rõ ràng

```mermaid
flowchart TD
    A["Phát hiện hai hồ sơ cùng ý định"] --> B["Kiểm mã nguồn, hàng thật và phần việc đã phát sinh"]
    B --> C["Chọn hồ sơ tiếp tục và khóa phần trùng có căn cứ"]
    C --> D["Thu hồi nhiệm vụ trùng và xác nhận chưa nhận hàng"]
    D --> E["Nhận đề nghị đổi địa chỉ đúng thẩm quyền"]
    E --> F["Kiểm địa bàn, điểm giao, lịch và COD"]
    F --> G["Duyệt phương án và yêu cầu dừng cũ"]
    G --> H{"Đã dừng và kiểm nhận đúng kiện?"}
    H -->|Chưa| I["Giữ chờ, giao người kiểm soát rủi ro ngoại tuyến"]
    I --> H
    H -->|Rồi| J["Kích hoạt chỉ dẫn mới và thu hồi quyền cũ"]
    J --> K["Bàn giao thực tế cho người giữ mới"]
    K --> L["Ghi kết quả từng kiện và lần giao"]
    L --> M["Đối chiếu COD, giữ ngoại lệ còn mở"]
```

Sơ đồ là luồng quyết định của tình huống, không khẳng định mọi doanh nghiệp phải đưa kiện về bưu cục khi đổi địa chỉ. Một dịch vụ khác có thể chuyển chỉ dẫn ngay trên tuyến nếu có đủ kiểm soát. Khi đó cần thay bằng các bằng chứng tương đương về nhận chỉ dẫn, quyền thực hiện và nơi giữ, không bỏ qua những câu hỏi này.

#### 5.3.3. Vì sao cần giữ riêng các mốc?

- **Giữ định danh kiện:** cùng hai kiện vẫn là `K-901-A/B`, dù tuyến, người giữ và địa chỉ thay đổi. Tạo kiện mới sẽ làm tăng giả số hàng và có thể lặp COD.
- **Giữ lịch sử chỉ dẫn:** `v1` giải thích vì sao hàng từng được phân về A; `v2` giải thích phạm vi thay đổi. Sửa đè A thành B sẽ khiến lịch sử tuyến cũ trông như đã đi sai ngay từ đầu.
- **Giữ quyền thực hiện:** ngừng `TT-01` trước khi `TT-03` có hiệu lực ngăn hai người cùng có quyền giao một kiện. Lệnh đã phát khác với nhiệm vụ đã dừng.
- **Giữ bằng chứng chuyển nhận giữ:** `BG-02` và `BG-03` trả lời ai chịu trách nhiệm xử lý tiếp tại các khoảng chuyển tiếp. Một lần quét “về bưu cục” chưa thay toàn bộ bằng chứng chấp nhận nhận giữ.
- **Giữ mốc biết dữ liệu:** quyết định lúc 09:30 dựa trên `BG-02` đã có, không dựa vào bản quét chỉ đến lúc 10:06. Điều này giúp kiểm tra quyết định mà không viết lại quá khứ.

### 5.4. Bảng kết quả theo mốc chốt

#### 5.4.1. D1 09:12: phương án mới đã duyệt, chưa kiểm soát xong tuyến cũ

| Phạm vi | Kết quả đúng | Kết luận phải chặn |
|---|---|---|
| Đơn | Một yêu cầu thật; `DH-901` tiếp tục, `DH-902` bị đánh dấu trùng | Hai đơn đang phát sinh hai lần COD 800.000 |
| Kiện | Hai kiện thật đã nhận, còn do `NV-01` giữ theo căn cứ gần nhất | Tự chuyển người giữ sang `NV-02` vì đã chọn tuyến mới trên màn hình |
| Nhiệm vụ | `TT-02` đã thu hồi; `TT-01` đang chờ xác nhận dừng thực tế | “Mọi nhiệm vụ cũ đã hủy thành công” khi chưa có căn cứ |
| Điều chỉnh | B `v2` đã duyệt, chờ triển khai; cần người theo dõi ngoại tuyến | Địa chỉ đã đổi hoàn tất và chắc chắn không còn nguy cơ giao ở A |
| Lần giao | Chưa có kết quả giao người nhận | Tính một lần giao thất bại chỉ vì đổi phân tuyến |
| COD | Kế hoạch 800.000, chưa có khoản thực thu | Ghi tiền phải nộp hoặc thiếu nộp 800.000 |

#### 5.4.2. D1 10:07: vận đơn có kết quả hỗn hợp

| Phạm vi | Kết quả đúng |
|---|---|
| Đơn/vận đơn | Một phần đã giao, phần B còn mở; không đóng toàn bộ dịch vụ |
| A | Giao thành công theo `POD-A1`, chỉ dẫn B `v2`, một khoản `THU-A1` |
| B | Chưa giao trong lần đầu, có lý do và người tiếp tục giữ; chờ phương án giao lại |
| Lần giao | `LG-901-01` có hai chi tiết kết quả khác nhau; bản gửi lại không làm tăng lượt |
| Chỉ dẫn/nhiệm vụ | Luồng cũ đã dừng; lịch sử A `v1` vẫn tra được nhưng không có quyền thực hiện hiện tại |
| COD | Đã thu 450.000; phần 350.000 của B chưa thu, không phải thiếu nộp |
| Sự kiện muộn | `EV-VE-BC` bổ sung lịch sử trước bàn giao mới; không ghi nhận A hiện quay về `BC-X` |

#### 5.4.3. D2 16:00: hàng đã giao nhưng tiền còn chênh

| Phạm vi | Kết quả đúng |
|---|---|
| Hai kiện | Đều có kết quả giao hợp lệ; không mở thêm lần giao cho A |
| Hai lần giao | Lần đầu gồm A và B; lần hai chỉ gồm B, giữ kết quả lần đầu |
| Tổng thực thu khách | 450.000 + 350.000 = **800.000** |
| Quỹ thực nhận | **790.000** theo chứng từ nhận tiền |
| Chênh lệch | **10.000** cần xác minh/xử lý với bên có nghĩa vụ nộp |
| Hồ sơ trùng | Vẫn liên kết đến yêu cầu thật và dấu vết thu hồi; không phát sinh khoản thu riêng |
| Trạng thái chung | Giao hàng hoàn tất theo phạm vi; đối soát tiền chưa hoàn tất |

Không coi khoản 10.000 là phí đổi địa chỉ, vì cấu hình của đề ghi phí bằng không. Cũng không tự quy kết nguyên nhân thiếu tiền. Phải giữ số thực thu, số thực nộp và giao hồ sơ chênh lệch cho người có trách nhiệm giải thích.

### 5.5. Quy tắc nghiệm thu từ tình huống

Các tiêu chí dưới đây diễn đạt kết quả có thể quan sát bằng hồ sơ, không phụ thuộc tên nút trên giao diện.

| Mã | Dữ kiện và sự kiện kiểm thử | Kết quả phải quan sát được |
|---|---|---|
| NT-01 | Nhận lại `TAO-901` cùng nội dung sau khi lần đầu đã có kết quả | Trả quan hệ về cùng yêu cầu, không tạo nghĩa vụ hoặc COD thứ hai |
| NT-02 | Cùng ý định nhưng COD hoặc điểm giao khác bản đã tiếp nhận | Nêu xung đột/đề nghị sửa với phiên bản, không im lặng coi là gửi lại giống hệt |
| NT-03 | Phát hiện `DH-902` trùng sau khi đã sinh `TT-02` | Có thu hồi và xác nhận trạng thái nhiệm vụ; tra được hồ sơ nguồn lẫn đích |
| NT-04 | Người không có quyền yêu cầu đổi B | Giữ đề nghị chờ xác thực, không đổi chỉ dẫn giao có hiệu lực |
| NT-05 | Phương án B đã duyệt nhưng `NV-01` chưa xác nhận dừng | Không tạo nhiệm vụ giao mới có quyền thực hiện; có đầu mối xử lý rủi ro |
| NT-06 | `BG-02` kiểm đủ hai kiện và nhiệm vụ cũ đã dừng | Cho phép kích hoạt `v2`; không đổi định danh hai kiện |
| NT-07 | Thiết bị gửi lại `EV-GIAO-A` | Giữ dấu vết nhận lại nhưng chỉ có một kết quả, một POD và một khoản thu |
| NT-08 | `EV-VE-BC` xảy ra trước giao nhưng được tiếp nhận sau POD | Bổ sung lịch sử nếu hợp lệ, không hạ trạng thái giao A hoặc đổi người giữ hiện tại |
| NT-09 | Chỉ A có POD thành công | Vận đơn là giao một phần; B không bị đóng theo A |
| NT-10 | Giao B ở lần thứ hai | Chỉ tạo chi tiết cho B; không thu lại 450.000 của A |
| NT-11 | Thu khách 800.000, quỹ nhận 790.000 | Mở chênh 10.000, không sửa kết quả giao hoặc tự sinh phí |
| NT-12 | Người tra cứu từ mã `DH-902` hoặc phản hồi của `REQ-02` | Được dẫn đúng đến yêu cầu tiếp tục và thấy lý do, lịch sử xử lý phù hợp quyền truy cập |

Cần giữ cả ca không thuận lợi trong nghiệm thu. Chỉ kiểm đường “đổi thành công” sẽ bỏ lọt khoảng thời gian thiết bị ngoại tuyến, nơi rủi ro giao kép hoặc giao theo địa chỉ đã thu hồi lớn nhất.

## Lỗi thường gặp và cách sửa

| Cách xử lý sai | Hệ quả vận hành | Cách sửa |
|---|---|---|
| Xóa đơn trùng rồi coi như chưa xảy ra | Mất mã khách đã nhận, nhiệm vụ đã phát sinh và căn cứ điều tra | Giữ hồ sơ, đánh dấu trùng, liên kết đến yêu cầu tiếp tục và thu hồi từng hậu quả |
| Chọn hồ sơ có mã nhỏ nhất làm đúng mà không kiểm hàng | Có thể bỏ nhầm hồ sơ đang có nhận giữ, POD hoặc giao dịch tiền thật | Chọn theo căn cứ của đúng phạm vi, giải thích quyết định và xử lý xung đột trước |
| Chỉ sửa địa chỉ đầu đơn, bỏ qua nhiệm vụ đã tải xuống | Người giao vẫn đi A trong khi chăm sóc khách báo đã đổi B | Tách duyệt thay đổi với triển khai, thu hồi quyền cũ và xác nhận nhận chỉ dẫn |
| Giao tuyến mới ngay khi đã gửi lệnh dừng cũ | Hai người có thể cùng có nhiệm vụ với một kiện; không rõ ai giữ | Chờ bằng chứng dừng và kiểm nhận/chuyển giao theo cấu hình trước khi kích hoạt mới |
| Tạo kiện hoặc vận đơn mới như một lần gửi mới khi đổi địa chỉ | Tăng số hàng giả, lặp lượt và lặp COD | Giữ định danh vật lý; nếu cần đổi nhãn, có ánh xạ và lịch sử, không tạo nghĩa vụ mới |
| Lấy bản tin tới sau làm trạng thái mới nhất | Sự kiện cũ kéo hàng đã giao về bưu cục | Xét thời điểm sự việc, quan hệ bằng chứng và hiệu lực; vẫn giữ lịch sử tiếp nhận |
| Giao A xong thì đóng cả vận đơn | B bị mất khỏi hàng chờ, khách không biết còn phần nào | Tổng hợp từng kiện và giữ kết quả hỗn hợp cho đến khi mọi phần được giải quyết |
| Dùng thiếu nộp 10.000 để sửa COD hoặc thêm phí | Che sai lệch tiền và làm thay điều kiện đã chốt | Giữ nghĩa vụ/thu/nộp riêng, mở hồ sơ chênh lệch có đầu mối và quyết định xử lý |

## Bài thực hành

Các bài dưới đây là biến thể riêng. Không cộng hàng, tiền hoặc sự kiện của chúng vào tình huống D1–D2 ở trên.

### Bài 1 — Cùng tham chiếu khách nhưng chưa đủ căn cứ là trùng

Khách `KH-X` gửi hai yêu cầu có cùng tham chiếu thương mại `PO-77`, nhưng mã ý định lần lượt `TAO-X1`, `TAO-X2`. Yêu cầu thứ nhất gồm một kiện hàng thay thế COD 0; yêu cầu thứ hai gồm một kiện mua mới COD 220.000. Hai kiện đã được kho chụp và nhận theo hai biên bản khác nhau. Nhân viên thấy cùng `PO-77` nên muốn hủy đơn thứ hai.

**Yêu cầu:** Lập bảng căn cứ xác định đúng/sai của đề xuất; nêu dữ kiện cần xác minh, phần việc nào chưa được hủy và thông báo cần ghi cho người xử lý. Viết hai tiêu chí nghiệm thu ngăn gộp nhầm.


### Bài 2 — A đã được giao trước khi yêu cầu đổi đến

Một vận đơn có hai kiện `K-X` COD 300.000 và `K-Y` COD 200.000, được giao tách. `K-X` đã giao lúc 10:00 với POD hợp lệ và ghi nhận thực thu 300.000, nhưng thiết bị đến 10:20 mới đồng bộ. Lúc 10:05 khách đề nghị đổi địa chỉ cho “cả đơn”; điều phối biết chưa đủ hiện trạng nên mở chờ xác minh, chưa kích hoạt tuyến mới. Lúc 10:22 đã xác minh POD của X và Y vẫn do người giao giữ, chưa giao.

**Yêu cầu:** Trả lời phạm vi nào còn có thể điều chỉnh cho tương lai; lập bảng chỉ dẫn trước/sau cùng tổng tiền đã thu/chưa thu. Nêu cách lưu đề nghị ban đầu và cách xin chấp thuận phạm vi sửa đổi. Không tự giả định người nhận trả lại X.


### Bài 3 — Hồ sơ trùng đã có kết quả đối tác chưa rõ

Một yêu cầu thật có hai kiện COD tổng 600.000. Sau lỗi tạo trùng, cả hai hồ sơ đều từng gửi sang nhà thầu. Hồ sơ thứ nhất đã có xác nhận nhận hai kiện; hồ sơ thứ hai chỉ có trạng thái “đã nhận yêu cầu”, chưa có phản hồi dừng. Nhà thầu tạm mất kết nối. Khách đồng thời xin đổi điểm giao, nhưng chưa cung cấp giờ nhận tại điểm mới. Nhân viên đề xuất tạo thêm một mã thứ ba để “đi đường mới cho nhanh”.

**Yêu cầu:** Thiết kế bảng công việc chờ với người chịu trách nhiệm, căn cứ đóng từng việc và hành động bị chặn. Nêu điều kiện để được tạo nhiệm vụ theo địa chỉ mới; viết ba tiêu chí nghiệm thu. Không bịa hiện trạng hai kiện ngoài thông tin đề cho.


### Bài 4 — Gửi lại kết quả đổi địa chỉ và bản sửa COD đến muộn

Một yêu cầu có hai kiện độc lập: `K-88-A` COD 120.000 và `K-88-B` COD 180.000. Tổng 300.000, cho giao tách, không có phí đổi địa chỉ. Lúc 14:00, phương án `DC-88` với chỉ dẫn `v2` chuyển từ điểm P sang Q đã được duyệt; có căn cứ nhiệm vụ cũ `TT-88-1` đã dừng, hai kiện được kiểm nhận và nhiệm vụ mới `TT-88-2` có hiệu lực từ 14:10. Kiện A giao tại Q lúc 14:20, POD và khoản thu 120.000 đã được chấp nhận. B vẫn do người giao của nhiệm vụ mới giữ, chưa giao, chưa thu.

Phản hồi hoàn tất đổi của `DC-88` bị thất lạc, nên khách gửi lại đúng mã thay đổi và nội dung lúc 14:25. Lúc 14:26, hệ thống nhận bản đề nghị sửa được soạn từ 13:50 trên cơ sở `v1`: đổi COD thành 100.000 cho mỗi kiện. Bản đề nghị này chưa từng được người có thẩm quyền chấp thuận. Nhân viên muốn tạo một nhiệm vụ giao mới cho lần gửi lại và ghi đè COD vì bản sửa đến sau.

**Yêu cầu:** Lập bảng quyết định cho hai bản tin và bảng kết quả riêng cho A, B tại 14:26; ghi rõ tiền đã thu/chưa thu, phần cần xin quyết định và bằng chứng trả kết quả. Viết ba tiêu chí nghiệm thu về tạo nhiệm vụ, phiên bản và tiền. Không suy rằng người thu đã nộp tiền cho quỹ.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Không gộp theo tham chiếu thương mại.** Cùng tham chiếu thương mại không phải cùng ý định gửi hàng. Nội dung, mã ý định và bằng chứng hai kiện khác nhau đang phản bác kết luận trùng. Cần giữ hai luồng trong lúc làm rõ với người có quyền; không xóa một khoản COD thật chỉ vì tham chiếu giống nhau. Tiêu chí nên kiểm cả trường hợp nhiều yêu cầu hợp lệ cùng một PO và trường hợp gửi lại đúng ý định không tạo thêm nghĩa vụ.

   | Căn cứ | Đánh giá và kết quả được phép |
   |---|---|
   | Cùng `PO-77` | Chỉ chung tham chiếu thương mại, chưa đủ căn cứ trùng |
   | `TAO-X1` khác `TAO-X2`, hàng thay thế khác hàng mua mới | Có hai ý định và nghĩa vụ khác nhau theo dữ kiện |
   | Hai biên bản nhận và hai kiện đã được chụp | Không được hủy phần đang có nhận giữ như một dòng dự kiến |
   | COD 0 và 220.000 | Giữ riêng, không xóa khoản phải thu của hàng mua mới |

   Tiếp nhận phải xác minh với người có quyền rằng hai ý định vẫn được duy trì và đối chiếu mã kiện trong từng biên bản; không tự đóng nhiệm vụ nào trong lúc thiếu kết luận. Thông báo cho người xử lý: “Chung PO, có hai ý định và hai nhận giữ; chưa có căn cứ xác định trùng”. Hai tiêu chí: cùng PO nhưng khác ý định/hàng nhận phải giữ được hai luồng; gửi lại đúng một trong hai ý định với nội dung không đổi phải trả về cùng hồ sơ, không sinh kiện hoặc COD thứ ba.

2. **Bài 2 — Sửa tương lai, không đảo kết quả đã xảy ra.** Kết quả giao X không bị hủy vì có yêu cầu đổi đến sau sự việc. Tại 10:05, quyết định chờ là phù hợp với thiếu thông tin; khi có POD cần đối chiếu và giới hạn phương án còn lại cho Y, được người có quyền chấp thuận. X có thực thu 300.000, Y chưa thu 200.000; đổi Y không phát sinh lại COD của X. Nếu khách muốn lấy lại X, đó là nghiệp vụ mới với điều kiện riêng, không phải sửa địa chỉ hồi tố.

   | Phạm vi | Trước khi xác minh | Phương án sau khi xác minh lúc 10:22 |
   |---|---|---|
   | X | Đã giao thực tế 10:00, hệ thống còn chờ dữ liệu tới 10:20 | Giữ POD và chỉ dẫn áp dụng cho lần giao đã kết thúc; không đổi địa chỉ hồi tố |
   | Y | Chỉ dẫn cũ đang áp dụng, chưa giao | Được lập phương án thay đổi cho tương lai, chưa coi đã kích hoạt |
   | Đề nghị “cả đơn” | Tiếp nhận lúc 10:05, đang chờ hiện trạng | Giữ nguyên đề nghị nguồn; trình lại phạm vi Y để được người có quyền chấp thuận |
   | Tiền | Chưa thể suy thực thu từ tổng kế hoạch | X thực thu 300.000; Y chưa thu 200.000; không có căn cứ về nộp quỹ |

   Trước khi cho Y chạy theo điểm mới, phải có phương án phù hợp được duyệt và xác nhận quyền thực hiện cũ đã được thu hồi theo quy trình; không tạo nhiệm vụ mới cho X. Việc lưu cả thời điểm xảy ra và thời điểm biết POD giải thích được vì sao lúc 10:05 chỉ có thể chờ, còn lúc 10:22 phải giới hạn phạm vi thay đổi.

3. **Bài 3 — Chờ có chủ thể, không tạo mã thứ ba.** Không tạo thêm yêu cầu vận chuyển thứ ba. Cần làm rõ kết quả của hồ sơ thứ hai, kiểm soát không phát thêm nhiệm vụ, xác nhận người giữ của hai kiện và bổ sung điều kiện điểm giao mới. “Đã nhận yêu cầu” không chứng minh nhận giữ nhưng cũng không chứng minh nhà thầu chưa sinh nhiệm vụ. Khi chưa có phản hồi dừng, phải duy trì hồ sơ chờ có hạn xử lý/chuyển cấp theo quy trình, không tự tuyên bố đã thu hồi. Chỉ kích hoạt nhiệm vụ mới sau khi phương án đầy đủ được duyệt và quyền thực hiện cũ trong đúng phạm vi đã được thu hồi có căn cứ.

   | Công việc còn mở | Đầu mối theo vai trò | Căn cứ để đóng việc | Hành động phải chặn |
   |---|---|---|---|
   | Làm rõ hồ sơ thứ hai đã phát sinh gì tại nhà thầu | Điều phối phối hợp đầu mối nhà thầu | Danh sách nhiệm vụ/kết quả và xác nhận thu hồi phạm vi trùng | Báo “chưa nhận hàng” hoặc “đã dừng” từ trạng thái nhận yêu cầu |
   | Xác minh người giữ và mã hai kiện | Vận hành phụ trách bàn giao | Biên bản/kiểm nhận đối chiếu được cùng hai kiện | Suy có bốn kiện chỉ vì hai hồ sơ |
   | Hoàn thiện giờ và điều kiện điểm mới | Tiếp nhận cùng đại diện khách | Dữ kiện đã xác minh và phương án được duyệt | Kích hoạt điểm mới với giờ còn thiếu |
   | Theo dõi phản hồi khi mất kết nối | Điều phối chịu trách nhiệm hồ sơ | Phản hồi qua kênh được chấp nhận; quá hạn thì chuyển cấp có người nhận | Đóng chờ theo một khoảng im lặng tự đặt |

   Ba tiêu chí: gửi lại yêu cầu đang chờ không tạo mã dịch vụ thứ ba; thiếu xác nhận thu hồi cũ thì không mở nhiệm vụ giao mới có quyền thực hiện; chỉ khi đủ điểm/giờ, phê duyệt và căn cứ thu hồi đúng phạm vi mới cho phép kích hoạt, không thay định danh hay COD 600.000. Mốc hạn phản hồi cụ thể do quy trình dịch vụ cung cấp, đề không cho số phút để tự gán.

4. **Bài 4 — Kết quả đã có không được thực hiện lại.** Hai bản tin phải được giải quyết theo ý nghĩa và căn cứ, không theo thứ tự đến.

   | Bản tin | Quyết định tại 14:26 | Bằng chứng và việc tiếp theo |
   |---|---|---|
   | Gửi lại `DC-88` cùng nội dung | Trả lại kết quả của cùng thay đổi; không tạo nhiệm vụ mới | Dẫn `v2`, xác nhận dừng `TT-88-1`, kiểm nhận và `TT-88-2` đang hiệu lực |
   | Đề nghị COD dựa trên `v1` chưa được duyệt | Không ghi đè và không tự coi là sửa có hiệu lực | Lưu đề nghị, báo căn cứ đã cũ, giao người có quyền xác minh phạm vi còn có thể sửa |

   | Kiện | Chỉ dẫn và công việc | Kết quả hàng | Kết quả tiền |
   |---|---|---|---|
   | A | `v2`; giữ kết quả của lần giao đã xảy ra | Đã giao có POD; không mở lần giao mới | Thực thu 120.000, không sửa thành 100.000; chưa có căn cứ nộp quỹ |
   | B | `v2`; người giao `TT-88-2` còn giữ | Chưa giao; đề nghị sửa không tự đổi công việc | COD hiện tại 180.000, chưa thu; chưa tạo thiếu nộp |

   Tổng kế hoạch vẫn 300.000, thực thu được chấp nhận 120.000 và phần chưa thu 180.000. Nếu sau đó muốn sửa nghĩa vụ tương lai của B, cần quyết định mới đúng phạm vi, căn cứ phiên bản và điều kiện dịch vụ; không sửa tiền đã thu của A bằng một đề nghị cũ. Ba tiêu chí: gửi lại `DC-88` không sinh thêm nhiệm vụ/lần giao; đề nghị căn cứ `v1` không ghi đè `v2` khi chưa được duyệt; POD/thu A chỉ được tính một lần, B chưa giao không phát sinh khoản thực thu hoặc tiền phải nộp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai mã đơn và hai vận đơn chưa chứng minh có hai bộ hàng thật?
2. Khi chọn hồ sơ tiếp tục, mã nhỏ hơn có phải căn cứ đủ không? Cần đối chiếu gì?
3. Phê duyệt địa chỉ mới và hoàn tất triển khai đổi địa chỉ khác nhau ở đâu?
4. Một sự kiện về bưu cục đến sau POD có thể tự kéo kiện đã giao về trạng thái cũ không? Vì sao?
5. Vì sao phần COD của kiện chưa giao không được ghi là thiếu nộp?
6. Báo cáo tại 09:30 có được viện một chứng từ chỉ được biết lúc 10:06 để khẳng định quyết định khi ấy đủ căn cứ không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Mã là hồ sơ dữ liệu; chúng có thể cùng sinh từ một ý định gửi lại. Phải đối chiếu mã nguồn, nội dung, xác nhận khách và nhận giữ từng kiện để xác định lượng hàng thật, không đếm số hồ sơ thay số kiện.
2. Không. Cần đối chiếu biên bản nhận, nhãn thực tế, nhiệm vụ, POD và khoản tiền liên quan; chọn theo bằng chứng của phạm vi, đồng thời xử lý các hậu quả của hồ sơ còn lại. Mã nhỏ hơn không bảo đảm đang chứa căn cứ đúng.
3. Phê duyệt cho phép phương án; triển khai còn cần kiểm soát quyền giao cũ, nhận giữ và chỉ dẫn mới thực sự có hiệu lực. Khi thiết bị chưa xác nhận dừng, chỉ được nói phương án đã duyệt nhưng còn chờ triển khai, không báo đã đổi hoàn tất.
4. Không. Sự kiện cũ có thể bổ sung lịch sử nếu hợp lệ nhưng không tự phủ nhận kết quả giao mới hơn đã có bằng chứng. Cần xét thời điểm sự việc, phạm vi và quan hệ với nhận giữ/POD, không lấy thứ tự nhận dữ liệu làm thứ tự vận hành.
5. Vì chưa có khoản thực thu để phát sinh nghĩa vụ nộp tương ứng. Phải tách COD kế hoạch, thực thu và thực nộp; trong tình huống chính, 350.000 của B tại D1 10:07 là chưa thu, còn chênh 10.000 ở D2 16:00 dựa trên 800.000 đã thu so với 790.000 nộp quỹ.
6. Không. Chứng từ đến sau có thể giúp hồi dựng sự việc, nhưng không làm người điều phối biết nó sớm hơn. Muốn đánh giá quyết định 09:30 đủ căn cứ phải chỉ ra bằng chứng đã sẵn có khi đó, như BG-02 được chấp nhận 09:27 trong tình huống chính.

</details>

## Checklist nghiệm thu

- [ ] Mỗi bản tin nguồn truy được khách, kênh, mã yêu cầu, ý định và nội dung phiên bản đã tiếp nhận.
- [ ] Kết luận trùng chỉ rõ căn cứ một ý định/một bộ hàng, không chỉ dựa vào địa chỉ hoặc tham chiếu giống nhau.
- [ ] Hồ sơ tiếp tục nối được nhận giữ và kiện thật; hồ sơ trùng giữ lý do cùng liên kết tra cứu.
- [ ] Mọi nhiệm vụ/nhãn dự kiến từ hồ sơ trùng có kết quả thu hồi được xác nhận, không xóa lịch sử vận hành.
- [ ] Đề nghị đổi, phê duyệt và triển khai chỉ dẫn được ghi thành các mốc phân biệt với phạm vi từng kiện.
- [ ] Tuyến mới chỉ có quyền thực hiện khi đã có căn cứ kiểm soát tuyến cũ và người giữ đúng phạm vi.
- [ ] Bàn giao mới xác nhận mã kiện, bên giao/nhận và bằng chứng; sửa địa chỉ không tự đổi người giữ.
- [ ] Bản gửi lại không tăng số kiện, lần giao, POD hoặc khoản thu; bản tin muộn không tự đảo kết quả hiện tại.
- [ ] Kết quả vận đơn/đơn tổng hợp theo từng kiện, giữ rõ phần chưa giao và phần đã có POD.
- [ ] COD kế hoạch, thực thu, thực nộp và chuyển chủ hàng tách biệt; chênh lệch có đầu mối, không được che bằng phí tự sinh.

## 6. Ghi nhớ khi nghiệm thu tình huống tương tự

Một phương án xử lý dùng được phải cho người vận hành lần theo chuỗi: **ý định nguồn → hồ sơ tiếp tục → kiện thật → chỉ dẫn và nhiệm vụ có hiệu lực → nhận giữ → lần giao và POD → khoản thu/nộp**. Mỗi mắt xích cần chỉ rõ phạm vi và bằng chứng, nhất là khi hệ thống có hai mã đơn nhưng chỉ có một bộ hàng.

Hủy phần trùng là thu hồi những hậu quả chưa được phép tiếp tục, không phải xóa lịch sử. Đổi điểm giao là thay công việc tương lai có kiểm soát, không phải viết lại hàng đã đi và tiền đã thu. Chỉ khi cả hai nguyên tắc được bảo toàn mới có thể giải thích kết quả giao một phần, dữ liệu trùng/muộn và hồ sơ COD còn mở mà không tạo ra hàng hoặc tiền giả.

## Tài liệu tham khảo

- [UPS — Delivery Intercept](https://www.ups.com/us/en/support/tracking-support/change-delivery-options/delivery-intercept): đối chiếu ví dụ dịch vụ cho phép đề nghị thay đổi giao nhận khi đáp ứng điều kiện; không lấy các lựa chọn của UPS làm quy tắc bắt buộc của tình huống giả định.
- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra cứu cấu trúc mô tả sự kiện đối tượng, thời điểm ghi nhận và liên kết ngữ cảnh; dùng để phân biệt dữ kiện sự việc với thời điểm tiếp nhận, không suy ra quy tắc COD của doanh nghiệp.
- [GS1 — System Architecture](https://ref.gs1.org/architecture/system-architecture/): tham khảo quan hệ giữa định danh, dữ liệu sự kiện và kết quả trạng thái được suy ra từ nhiều sự kiện; các mã và hồ sơ xử lý trong bài là mô hình học tập riêng.
