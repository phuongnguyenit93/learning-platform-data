# Thực hành đối chiếu bảng kê lấy hàng với số kiện thực nhận

> Một bảng kê ghi sáu kiện và một thiết bị lưu tám dòng quét không có nghĩa nhân viên đã nhận sáu hoặc tám kiện. Đối chiếu đúng phải xác định từng vật thể, phạm vi vận đơn, kết quả hai bên chấp nhận và phần chưa được bàn giao, đồng thời giữ nguyên bằng chứng của từng lần nhận.

## Mục tiêu học tập

- Phân biệt số dòng quét, số sự kiện, danh tính kiện và tập kiện đã được hai bên chấp nhận nhận giữ.
- Lập bảng nhận, chưa nhận, hủy trước nhận và ngoài phạm vi theo từng vận đơn, đúng phiên bản bảng kê và mốc xét.
- Kiểm chứng kết quả nhận bổ sung bằng chứng từ riêng, đồng thời tách sự việc ngoài thực địa khỏi điều trung tâm biết tại một thời điểm.
- Thiết kế tiêu chí nghiệm thu cho nhãn thay thế, bản tin trùng, dữ liệu xung đột và sửa sai mà không xóa lịch sử.
- Đối chiếu COD kế hoạch, khoản thu hợp lệ và tiền quỹ thực nhận để xác định đúng phần chưa thu và chênh nộp.

Bài thực hành đặt người học vào vai người phân tích nghiệp vụ đang nghiệm thu quy trình lấy hàng tại kho người gửi. Nhiệm vụ không phải sửa số tổng cho khớp, mà là lập được hồ sơ giải thích vì sao số dự kiến, số được quan sát, số được nhận giữ và số còn mở khác nhau. Một quyết định tốt còn cho biết ai giữ từng kiện, người nào phải xử lý tiếp và dữ liệu đến muộn được áp dụng trong phạm vi nào.

Toàn bộ mã, thời điểm, khoản tiền và điều kiện dịch vụ trong bài là giả định. Các ngày D0, D1, D2 là những ngày liên tiếp trong tình huống học tập; mọi giờ dùng UTC+07:00. Các quy tắc nhận tách, bảo lưu ngoại quan và COD được chốt riêng cho dịch vụ này, không phải quy định chung của mọi doanh nghiệp.

## 1. Phạm vi và sản phẩm cần nộp

Người học cần đối chiếu một đợt lấy tại kho `KH-S`, sau đó theo dõi lần nhận bổ sung và kiểm tra tác động lên kết quả giao cùng tiền thu hộ. Kho có một khu bàn giao chung cho nhiều đơn, vì vậy hàng xuất hiện tại bàn kiểm chưa chắc thuộc đúng bảng kê đang thực hiện.

Bộ sản phẩm phân tích gồm:

1. Bảng kết quả từng kiện, có mã vật thể thống nhất, vận đơn, kết quả kiểm, quyết định nhận và bên đang giữ.
2. Bảng tổng theo vận đơn tại ba mốc: sau lần lấy đầu, sau nhận bổ sung và sau chấp thuận hủy phần chưa nhận.
3. Phiếu ngoại lệ cho các trường hợp chưa khớp; mỗi phiếu có câu hỏi cần xác minh, người xử lý, kiểm soát tạm và điều kiện đóng.
4. Quy tắc xử lý mã thay thế, quét trùng, dữ liệu đến muộn và thiết bị mất kết nối.
5. Một bảng riêng đối chiếu COD kế hoạch, COD gắn phần hàng nhận, tiền thực thu và tiền thực nộp.
6. Tiêu chí nghiệm thu có thể kiểm bằng chính nhật ký, không dựa vào câu khẳng định “hệ thống đã xử lý đúng”.

Không cần thiết kế màn hình, viết API hoặc lập trình thuật toán. Nếu dùng bảng tính hay truy vấn để hỗ trợ, trước hết phải xác định đúng ý nghĩa nghiệp vụ của từng cột; một phép cộng chính xác trên dữ liệu sai phạm vi vẫn cho kết luận sai.

## 2. Bộ dữ liệu đầu vào và quy tắc đã chốt

### 2.1. Bảng kê dự kiến BK-810/V1

Bảng kê được người gửi xác nhận lúc 08:00 D0. Đây là **danh sách dự kiến giao**, chưa có xác nhận nhân viên vận chuyển đã nhận kiện nào.

| Đơn hàng | Vận đơn | Kiện vật lý | Mã nhãn dự kiến | Khối lượng khai báo | COD phân bổ đã duyệt |
|---|---|---|---|---:|---:|
| DH-810 | VD-810 | K1 | N-001 | 4 kg | 300.000 đồng |
| DH-810 | VD-810 | K2 | N-002 | 3 kg | 200.000 đồng |
| DH-810 | VD-810 | K3 | N-003 | 2 kg | 100.000 đồng |
| DH-811 | VD-811 | K4 | N-004 | 5 kg | 250.000 đồng |
| DH-811 | VD-811 | K5 | N-005 | 1 kg | 150.000 đồng |
| DH-812 | VD-812 | K6 | N-006 | 6 kg | 400.000 đồng |
| **Tổng** | **3 vận đơn** | **6 kiện** | **6 danh tính kiện** | **21 kg khai báo** | **1.400.000 đồng** |

Đơn hàng biểu diễn nhu cầu thương mại. Vận đơn biểu diễn phạm vi dịch vụ vận chuyển. Kiện là vật thể đang được bàn giao. Lần giao là một lần thực hiện giao cho người nhận và chưa tồn tại chỉ vì nhân viên đã đến lấy hàng. Trong bài, mã `LL-01` chỉ **lần lấy**; không dùng nó làm mã lần giao cuối.

Khối lượng 21 kg là số khai báo để lập kế hoạch. Không có phiếu cân trong dữ liệu bài này, nên các tổng khối lượng phía sau chỉ đối chiếu **phạm vi khối lượng khai báo**, không xác nhận khối lượng cân thực tế. Nhận đủ mã kiện cũng không chứng minh đã mở kiểm đủ món hàng bên trong.

### 2.2. Chính sách của dịch vụ giả định

- Được phép nhận tách từng kiện trong vận đơn; phần chưa nhận phải có người chịu trách nhiệm xử lý và không bị đóng theo phần đã nhận.
- Nhân viên chỉ nhận giữ sau khi đối chiếu đúng kiện và hai bên xác nhận kết quả của chính kiện đó trong hồ sơ bàn giao. Một lần đọc mã riêng lẻ chưa chuyển nhận giữ.
- Với hàng thông thường có vết lõm nhẹ ở vỏ, quản lý được ủy quyền có thể duyệt nhận kèm ghi nhận ngoại quan. Quyết định đó không xác nhận nội dung bên trong nguyên vẹn và không tự kết luận trách nhiệm bồi thường.
- Kiện chưa xác định được danh tính không được ghép vào một dòng chỉ vì còn thiếu một dòng trên bảng kê. Nếu chưa được nhận giữ, bên gửi tiếp tục giữ kiện tại khu riêng đã ghi rõ.
- Kiện ngoài phạm vi bảng kê phải được xác minh bằng yêu cầu hợp lệ và thẩm quyền phù hợp trước một lần nhận khác. Không dùng kiện thừa để bù cho kiện thiếu.
- Người gửi được đề nghị hủy kiện chưa bàn giao; việc hủy chỉ có hiệu lực khi bộ phận có quyền chấp thuận, không chỉ khi yêu cầu được gửi đi.
- Dịch vụ cho phép giao từng kiện và chỉ thu COD của kiện người nhận thực sự chấp nhận. Phân bổ trong bảng đã được chủ hàng duyệt; nhân viên không tự chia đều COD theo số kiện.
- Phí vận chuyển được người gửi thanh toán theo kỳ riêng, không nằm trong các khoản COD ở bài này.
- Bản tin gửi lại giữ cùng định danh sự kiện. Mã nhãn thay thế chỉ được dùng làm cùng danh tính kiện sau khi hồ sơ thay nhãn được đối chiếu hợp lệ.

Các điều kiện này phải đi cùng dữ liệu khi giao bài cho người thực hiện. Nếu thiếu quyền nhận tách hoặc thiếu phân bổ COD, không được tự suy rằng kết quả nhận/giao một phần vẫn được xử lý giống tình huống mẫu.

### 2.3. Các bên và quyền trong đợt lấy

| Bên hoặc người | Vai trò trong tình huống | Phạm vi quyền |
|---|---|---|
| S | Nhân viên kho KH-S của người gửi | Xuất trình kiện, ghi tình trạng và xác nhận phần giao thực tế |
| M | Nhân viên vận chuyển thực hiện LL-01 | Kiểm đúng kiện, ghi quan sát và nhận trong điều kiện đã được duyệt |
| Q | Quản lý nhận gửi | Duyệt nhận K6 có ghi nhận ngoại quan trong phạm vi chính sách |
| CS | Bộ phận chăm sóc và điều phối có quyền tiếp nhận thay đổi | Xác minh đề nghị, ghi chấp thuận hủy phần chưa nhận và giao việc theo sau |
| R | Bộ phận nhận kho đích | Kiểm và xác nhận riêng tại lần bàn giao từ M về kho |
| F | Bộ phận đối soát tiền | Đối chiếu khoản thu, bảng kê nộp, tiền quỹ thực nhận và chênh lệch |

S không có quyền tự biến X1 thành kiện của DH-810. M không tự coi ghi chú ngoại quan là sự miễn trừ mọi trách nhiệm. F không được sửa giảm số khách đã trả để làm khớp tiền nhân viên nộp.

## 3. Nhật ký cần đối chiếu

### 3.1. Quan sát tại khu bàn giao

Lúc 08:35 D0, S đưa ra năm kiện thuộc bảng kê: K1, K2, K3, K4 và K6. K5 chưa được mang tới khu bàn giao, vẫn nằm ở kho người gửi. Ngoài ra, một kiện X1 nằm lẫn trên bàn; sau đó xác minh X1 thuộc yêu cầu của khách khác và không nằm trong BK-810/V1.

K2 có cả nhãn cũ `N-002` và nhãn thay `N-202`. Hồ sơ `DN-02` chứng minh đây là cùng một vật thể; việc thay nhãn không tách hoặc đóng lại hàng. Hai bên xác nhận ánh xạ `N-002 → K2` và `N-202 → K2` lúc 08:50, giữ lịch sử nhãn cũ thay vì tạo K2 lần thứ hai.

Nhãn K3 bị hỏng, chưa đọc được mã và chưa đủ căn cứ nối quan sát với đúng dòng K3. S chỉ khẳng định “đó là kiện còn thiếu của đơn”, nhưng khẳng định này chưa đủ cho M nhận. K6 có vết lõm ở một góc vỏ; M và S chụp ảnh trước bàn giao, ghi vị trí vết lõm và chờ Q quyết định.

### 3.2. Tám dòng dữ liệu quét thô

Thiết bị của M mất mạng từ 08:39 đến 09:10. Các dòng sau được lưu tại thiết bị; giờ máy chủ nhận là dữ kiện riêng.

| Dòng nhận dữ liệu | Mã sự kiện nguồn | Giờ phát sinh D0 | Mã đọc hoặc quan sát | Máy chủ nhận D0 | Ý nghĩa trước khi duyệt bàn giao |
|---|---|---|---|---|---|
| L01 | EV-01 | 08:40 | N-001 | 09:10 | Quan sát mã của K1 |
| L02 | EV-02 | 08:41 | N-002 | 09:10 | Quan sát nhãn cũ trên K2 |
| L03 | EV-03 | 08:42 | N-202 | 09:10 | Quan sát nhãn thay trên cùng K2 |
| L04 | EV-03 | 08:42 | N-202 | 09:12 | Gửi lại đúng EV-03, không phải lần đọc hay kiện mới |
| L05 | EV-04 | 08:43 | N-004 | 09:10 | Quan sát mã của K4 |
| L06 | EV-05 | 08:44 | N-006 | 09:10 | Quan sát mã của K6; còn chờ quyết định ngoại quan |
| L07 | EV-06 | 08:45 | X-901 | 09:10 | Quan sát X1 ngoài phạm vi, không phải K5 |
| L08 | EV-07 | 08:46 | Không đọc được mã, phiếu quan sát T-03 | 09:11 | Vật thể cần xác minh; chưa được tự nối thành K3 |

Có tám dòng tải lên nhưng chỉ bảy mã sự kiện khác nhau. Trong bảy sự kiện này, hai sự kiện EV-02/EV-03 đọc hai nhãn trên một K2. Các quan sát còn bao gồm X1 ngoài phạm vi và vật thể chưa xác minh. Vì vậy **cả tám dòng lẫn bảy sự kiện đều không phải số kiện được nhận giữ**.

L08 chỉ được nối với K3 sau khi có thêm căn cứ lúc 09:15. Báo cáo hồi cứu có thể trình bày liên kết đã xác minh đó, nhưng không được sửa ảnh chụp báo cáo lúc 08:52 thành “đã biết chắc K3” nếu khi ấy chưa có căn cứ.

### 3.3. Quyết định nhận và phần việc tiếp theo

| Giờ phát sinh D0 | Hồ sơ hoặc chứng từ | Sự việc được xác nhận |
|---|---|---|
| 08:50 | DN-02 | Xác nhận hai nhãn N-002/N-202 thuộc một K2 |
| 08:51 | QD-06 và bộ ảnh A-06 | Q duyệt nhận K6 kèm ghi nhận vết lõm ở góc vỏ; không mở kiểm nội dung |
| 08:52 | BG-01, gắn BK-810/V1 | S và M xác nhận nhận giữ K1, K2, K4, K6; K3 chưa đủ danh tính, K5 chưa xuất trình; X1 không thuộc phạm vi |
| 09:05 | YC-HUY-05 | Người gửi đề nghị hủy K5; CS mới nhận đề nghị, chưa chấp thuận |
| 09:10 | Đồng bộ thiết bị | Máy chủ nhận phần lớn dữ liệu quét và bản xác nhận BG-01 |
| 09:12 | Gửi lại EV-03 | Cùng nội dung, cùng định danh; không làm tăng số nhận |
| 09:15 | XM-03, DN-03, BG-02 | Đối chiếu hồ sơ hàng và vật thể, gắn nhãn đúng K3, đọc lại và hai bên xác nhận nhận bổ sung K3 |
| 09:25 | Đồng bộ BG-02 | Máy chủ mới nhận đủ bằng chứng của lần nhận bổ sung |
| 09:30 | CN-HUY-05 | CS chấp thuận hủy K5; xác nhận K5 chưa từng được M nhận giữ và vẫn ở người gửi |
| 10:00 | BG-KHO-01 | R nhận giữ K1, K2, K3, K4 và K6; K6 ở luồng ngoại lệ theo tình trạng vỏ đã ghi, không tự đưa vào xử lý thường |
| 11:00 | XL-K6 | Bộ phận có quyền xét hồ sơ K6, xác nhận điều kiện đi tiếp theo cấu hình dịch vụ và cho chuyển sang chặng giao; giữ nguyên ghi nhận vỏ, không xác nhận đã mở kiểm nội dung |

Trong BG-01, chữ ký của hai bên xác nhận **kết quả từng dòng**, không phải xác nhận sáu kiện đều được nhận. BG-02 là một lần nhận bổ sung cho K3. Không chỉnh đè BG-01 từ bốn kiện thành năm kiện để làm lịch sử trông gọn hơn.

## 4. Đề bài: tự lập kết quả trước khi xem phần đối chiếu

Hãy làm trên bản chụp BK-810/V1 và các dữ kiện ở mục 2–3, không tự bổ sung tình tiết cho kiện chưa có bằng chứng.

1. Tại 08:52, xác định số kiện đã được M nhận giữ, tổng khối lượng **khai báo tương ứng**, số kiện còn mở và trường hợp ngoài phạm vi. Giải thích vì sao tám dòng quét không làm kết quả tăng lên tám.
2. Lập bảng riêng cho VD-810, VD-811 và VD-812. Với từng vận đơn, nêu phần đã nhận, phần chưa nhận và bên đang giữ từng phần.
3. Tại 09:20 ngoài thực địa và tại 09:20 trên hệ thống trung tâm, số kiện đã có căn cứ được biết có thể khác nhau như thế nào? Không dùng kiến thức được hệ thống biết lúc 09:25 để viết lại báo cáo cũ.
4. Sau 09:30, đối chiếu sáu kiện ban đầu với số đã nhận và số hủy trước nhận. Nêu rõ cách biểu diễn tập còn phải lấy mà không xóa mẫu số ban đầu.
5. Thiết kế phiếu ngoại lệ cho T-03/K3, K5, K6 và X1. Chọn đúng câu hỏi cần giải quyết, không dùng chung một nhãn “lỗi đơn”.
6. Viết ít nhất sáu tiêu chí nghiệm thu, trong đó có một tiêu chí cho quét lại, một cho nhận bổ sung và một cho dữ liệu đến muộn.

Sản phẩm cuối phải cho người đối soát truy ngược từng con số tới một tập mã kiện và một căn cứ. Nếu chỉ nộp “đã nhận năm, hủy một” mà không có mốc thời gian, bảng đó chưa đủ để kiểm tra việc nhận tách.

## 5. Cách làm và sản phẩm mẫu

### 5.1. Khóa phạm vi trước khi so số lượng

Bắt đầu bằng tập dự kiến ở phiên bản gốc:

```text
P0 = {K1, K2, K3, K4, K5, K6}

Sau BG-01:
A1 = {K1, K2, K4, K6}          -- đã được nhận giữ có căn cứ
O1 = {K3, K5}                   -- còn mở trong phạm vi gốc
U1 = {X1}                       -- ngoài phạm vi gốc, theo dõi riêng

Sau BG-02:
A2 = {K1, K2, K3, K4, K6}
O2 = {K5}

Sau CN-HUY-05:
A3 = A2
C3 = {K5}                       -- hủy được chấp thuận trước nhận
O3 = tập rỗng
```

Quan hệ kiểm tra theo phạm vi gốc là `P0 = A3 ∪ C3` và `A3 ∩ C3` rỗng: sáu kiện bằng năm kiện đã nhận cộng một kiện hủy trước nhận. X1 không có trong P0 nên không được cộng vào bất kỳ vế nào để bù cho K3 hoặc K5.

Tập công việc còn phải lấy có thể giảm sau quyết định hủy, nhưng lịch sử nghĩa vụ không biến mất. Có thể lưu một danh sách công việc hiện tại gồm năm kiện đã hoàn tất nhận và không còn kiện chờ; vẫn giữ P0 cùng quyết định CN-HUY-05 để giải thích vì sao số cần lấy hiện tại khác số kế hoạch gốc.

Nếu tại mốc 09:05 chỉ có YC-HUY-05, K5 vẫn là phần còn mở. Không đưa nó vào C3 trước 09:30. “Đã gửi đề nghị hủy” và “đã chấp thuận hủy trước nhận” là hai kết luận khác nhau.

### 5.2. Bảng kết quả từng kiện tại lần nhận đầu

| Kiện hoặc vật thể | Thuộc phạm vi nào? | Bằng chứng đủ tại 08:52 | Kết quả lần LL-01/BG-01 | Bên giữ ngay sau lần nhận đầu | Việc tiếp theo |
|---|---|---|---|---|---|
| K1 | VD-810/DH-810 | Đối chiếu N-001 và dòng chấp nhận BG-01 | Nhận | M | Đưa vào danh sách hàng thực giữ |
| K2 | VD-810/DH-810 | DN-02 nối hai nhãn với một vật thể; BG-01 | Nhận một kiện | M | Giữ nhãn có hiệu lực và lịch sử nhãn cũ |
| K3/T-03 | Dòng K3 có trong BK-810/V1; quan sát T-03 chưa đủ nối | Chưa đủ danh tính tại mốc xét | Chưa nhận K3 | S/người gửi | Xác minh vật thể và nhãn trước lần nhận bổ sung |
| K4 | VD-811/DH-811 | N-004 và dòng chấp nhận BG-01 | Nhận | M | VD-811 chỉ nhận một phần |
| K5 | VD-811/DH-811 | Không được xuất trình | Chưa nhận | Người gửi | Chờ bàn giao hoặc quyết định thay đổi hợp lệ |
| K6 | VD-812/DH-812 | QD-06, A-06 và chấp nhận BG-01 | Nhận kèm ghi nhận ngoại quan | M | Chuyển cùng dấu vết tình trạng sang bộ phận nhận kho |
| X1 | Yêu cầu khác, không thuộc BK-810/V1 | Xác minh nguồn X-901 | Không nhận trong đợt này | Người gửi | Tách khỏi bàn giao hiện tại, chuyển đúng người xử lý yêu cầu khác |

K3 có hai chiều phải giữ rõ: dòng dự kiến K3 chưa được nhận; vật thể T-03 đang chờ xác minh danh tính. Sau XM-03 mới nối được hai hồ sơ. Cách trình bày này tránh vừa ghi “chưa biết kiện nào” vừa lặng lẽ tính vật thể đó vào số đã nhận của VD-810.

K6 được tính vào số nhận giữ ngay trong A1 vì chính sách cho phép và có quyết định cùng xác nhận thực nhận. Bảo lưu ngoại quan là thuộc tính của lần nhận này, không phải một kiện thứ hai hay lý do để bỏ nó khỏi tập hàng M đang giữ.

### 5.3. Tổng theo vận đơn tại các mốc nghiệp vụ

| Mốc nghiệp vụ | VD-810, 3 kiện dự kiến | VD-811, 2 kiện dự kiến | VD-812, 1 kiện dự kiến | Tổng đã nhận | Khối lượng khai báo của phần đã nhận |
|---|---|---|---|---:|---:|
| 08:52 sau BG-01 | Nhận K1/K2; K3 còn mở | Nhận K4; K5 còn mở | Nhận K6 kèm ngoại quan | 4 | 4+3+5+6 = 18 kg |
| 09:15 sau BG-02 tại thực địa | Nhận đủ K1/K2/K3 qua hai lần | Nhận K4; K5 còn mở | Không đổi | 5 | 18+2 = 20 kg |
| 09:30 sau chấp thuận hủy K5 | Nhận đủ ba kiện | Một nhận, một hủy trước nhận; không phải “nhận đủ hai” | Một nhận có ghi nhận | 5 | 20 kg; K5 có 1 kg khai báo không được nhận |

Tại mốc cuối, `21 kg khai báo gốc = 20 kg khai báo của phần đã nhận + 1 kg khai báo của phần hủy trước nhận`. Đây không phải kiểm định khối lượng thực tế. Nếu cần nghiệm thu cân, phải có hồ sơ cân đúng kiện, đúng đơn vị và cùng cơ sở bao bì.

Số đơn đã hoàn tất công việc lấy cũng không đồng nhất với số đơn giao thành công. Sau 09:30, DH-811 có công việc lấy đã có kết quả cho mọi phần: K4 nhận, K5 hủy. Không thể báo “DH-811 đã được người nhận chấp nhận đủ hàng”.

### 5.4. Báo cáo theo điều thực sự được biết

| Ảnh chụp báo cáo | Căn cứ được phép dùng | Kết quả có thể khẳng định |
|---|---|---|
| Thực địa 08:52, sau ký BG-01 | Hồ sơ tại điểm lấy có chữ ký đúng phạm vi | M nhận bốn kiện; K3/K5 chưa nhận; X1 ngoài phạm vi |
| Trung tâm 09:00 | Chưa có đồng bộ BG-01 theo dữ kiện | Chưa có kết quả nhận được trung tâm xác minh; không kết luận thực tế bằng không |
| Trung tâm 09:20 | Đã nhận và kiểm được BG-01 lúc 09:10; BG-02 chưa đến | Được biết bốn kiện đã nhận; K3 còn chờ kết quả nhận bổ sung; đề nghị hủy K5 chưa thành chấp thuận |
| Thực địa 09:20 | BG-02 đã ký lúc 09:15 | Thực tế đã nhận năm kiện; bản trung tâm còn thiếu dữ liệu |
| Trung tâm sau 09:30 | BG-02 nhận lúc 09:25, CN-HUY-05 lúc 09:30 | Năm nhận, một hủy trước nhận; không còn phần chờ lấy |

Không dùng “0 đã nhận” để thay cho “chưa biết kết quả” ở trung tâm lúc 09:00. Ngược lại, cũng không mặc định nguồn ngoài hiện trường đúng nếu chưa có đủ hồ sơ hoặc xuất hiện xung đột. Khi thiếu dữ liệu, báo phần chưa biết, người cần xác nhận và thời hạn xử lý.

Một báo cáo hồi cứu lập sau 09:30 có thể kết luận K3 được M nhận lúc 09:15, với dữ liệu đến trung tâm 09:25. Nó không được làm như trung tâm đã biết điều đó lúc 09:20. Hai loại báo cáo trả lời hai câu hỏi khác nhau: sự việc xảy ra khi nào và tại thời điểm đó hệ thống đã biết đến đâu.

### 5.5. Bốn lựa chọn thiết kế và lý do

1. **Danh tính kiện ổn định, mã nhãn là tham chiếu có căn cứ:** K2 không tăng số lượng vì in thay nhãn. DN-02 giữ được cả đường tra cứu cũ và đường hiện tại mà không tạo hàng giả.
2. **Kết quả nhận ở cấp dòng, chữ ký gắn bản kết quả:** BG-01 có thể xác nhận bốn nhận và hai chưa nhận trong cùng bảng. Không cần ép mọi dòng cùng một trạng thái để ký biên bản.
3. **Nhận bổ sung là sự việc mới:** BG-02 giải thích K3 đổi người giữ lúc 09:15. Nếu chỉ sửa số tổng BG-01, không còn phân biệt được ai giữ K3 trong khoảng 08:52–09:15.
4. **Hủy là quyết định có hiệu lực và phạm vi:** K5 không được xóa khỏi bảng gốc; CN-HUY-05 giải thích việc kết thúc công việc chưa nhận. Nếu phát hiện thực tế K5 đã bị lấy, phải mở xác minh chứ không sử dụng luồng “hủy trước nhận” nữa.

Nhánh biên cần thử: nếu báo cáo BG-02 đến với cùng mã sự kiện nhưng nội dung đổi từ K3 sang K5, đây không còn là bản gửi lại giống nhau. Giữ cả dữ liệu nguồn, báo xung đột cho người có quyền và không tự chọn bản tới sau; nếu có bằng chứng M đang giữ hàng thì vẫn theo dõi trách nhiệm giữ thực tế trong lúc xác minh.

## 6. Quy trình đối chiếu có kiểm soát

```mermaid
flowchart TD
    A["Chốt bảng kê và phiên bản dự kiến"] --> B["Xuất trình từng vật thể tại điểm lấy"]
    B --> C["Đối chiếu mã, vận đơn và phạm vi quyền"]
    C --> D{"Danh tính và phạm vi đã rõ?"}
    D -->|Chưa| E["Giữ ngoài tập nhận, giao người xác minh"]
    D -->|Rõ| F["Kiểm ngoại quan trong mức được phép"]
    F --> G{"Đủ điều kiện nhận hoặc có duyệt bảo lưu?"}
    G -->|Chưa| E
    G -->|Đủ| H["Hai bên xác nhận kết quả đúng kiện"]
    H --> I["Chốt tập hàng thực giữ và bên giữ"]
    I --> J["Đối chiếu thiếu, thừa và phần còn mở"]
    J --> K["Nhận bổ sung hoặc hủy theo căn cứ mới"]
    K --> L["Tổng hợp từng vận đơn tại mốc xét"]
    L --> M["Bàn giao kho bằng chứng từ riêng"]
    M --> N["Theo dõi giao cuối và đối soát COD riêng"]
    E --> C
```

Luồng có điểm dừng thật: E không phải nhánh để tự nhận tạm mọi kiện rồi sửa sau. Nếu có thỏa thuận giữ tạm hợp lệ, phải ghi đó là một loại nhận giữ khác với tiếp nhận vận chuyển và chỉ ra ai đã chấp nhận, phạm vi nào và điều kiện đi tiếp. Tình huống chính không phát sinh nhận giữ tạm K3 hoặc X1; chúng vẫn do người gửi giữ.

Bốn bước kiểm định một báo cáo tổng:

- **Đúng phạm vi:** danh sách kiện thuộc đúng bảng kê/phiên bản; tách vật thể ngoài phạm vi.
- **Đúng danh tính:** mỗi kiện chỉ xuất hiện một lần trong tập nhận, dù có nhiều nhãn hoặc sự kiện.
- **Đúng hiệu lực:** có quyết định phù hợp và xác nhận thực nhận; còn mở không bị biến thành hủy chỉ do thiếu dữ liệu.
- **Đúng thời điểm:** kết quả gắn mốc phát sinh và mốc được biết; sửa sai không xóa lịch sử cũ.

Nếu một bước chưa đạt, không chốt “nhận đủ”. Ghi rõ phần chắc chắn, phần đang xác minh và tác vụ cụ thể, thay vì khóa toàn bộ các kiện đã đủ căn cứ hoặc cho mọi kiện đi tiếp để khỏi chậm chuyến.

## 7. Xử lý quét trùng, sai thứ tự và mất kết nối

| Tình huống | Điều phải giữ | Quyết định đúng trong bài | Hành vi phải chặn |
|---|---|---|---|
| L04 gửi lại EV-03 | Mã sự kiện và nội dung gốc, dấu vết lần tiếp nhận lại | Ghi nhận bản gửi lại; tập nhận vẫn bốn sau BG-01 | Cộng thêm một kiện hoặc tạo thêm lần lấy |
| EV-02 và EV-03 có mã sự kiện khác nhau | Hai quan sát nhãn, ánh xạ DN-02 về cùng K2 | Hai sự kiện hợp lệ nhưng chỉ một danh tính kiện | Dùng số sự kiện khác nhau làm số kiện |
| BG-01 đến trung tâm sau giờ ký | Giờ ký 08:52 và giờ nhận 09:10 | Cập nhật sau xác minh; thời điểm nhận giữ vẫn là mốc được chứng từ xác nhận | Chuyển mốc nhận giữ sang 09:10 chỉ để trùng giờ máy chủ |
| Quan sát T-03 đến trước XM-03 | Dữ liệu chưa xác minh cùng liên kết bổ sung | Trước xác minh chưa nhận; sau có căn cứ mới nối được với K3 | Tự gán mã dựa trên dòng còn thiếu |
| Sự kiện lấy cũ đến sau BG-KHO-01 | Lịch sử lấy, hồ sơ kho và quan hệ trước/sau | Bổ sung lịch sử, không chuyển người giữ từ R quay lại M | “Bản tin mới tới thắng” làm hành trình đi lùi |
| Hai báo cáo cùng ID khác nội dung | Cả nội dung nguồn và trạng thái xung đột | Chờ người có quyền xử lý, giữ phần đã có căn cứ | Đè bản cũ hoặc tính cả hai như hai kiện |

Mất mạng không tự tước quyền của M và không chứng minh M chưa nhận hàng. Tuy nhiên, cũng không cho phép M tự bỏ điều kiện kiểm hoặc tự sửa danh sách ngoài phạm vi đã duyệt. Chính sách ngoại tuyến phải chỉ rõ tác vụ nào được làm, chứng từ tối thiểu cần giữ và khi nào phải dừng để xác minh.

Người phân tích cần thử cả bản gửi lại **trước** và **sau** khi máy chủ đã áp dụng kết quả. Nếu lần gửi đầu đã được xử lý nhưng phản hồi mất, lần gửi lại phải trả kết quả liên quan tới sự việc cũ; không tạo thêm biên bản, thêm lượng nhận hoặc thêm khoản thu. Việc giữ nhiều dòng vận chuyển dữ liệu là bình thường, miễn số sự việc có hiệu lực không bị nhân lên.

## 8. Theo dõi POD và COD mà không lấy số kiện để suy tiền

Sau khi kho đã nhận đủ năm kiện, dữ kiện giả định tiếp tục như sau:

- K6 chỉ đi sang chặng giao sau XL-K6 lúc 11:00 D0; việc chuyển tiếp không xóa ghi nhận ngoại quan hoặc biến thành kết luận hàng bên trong không có vấn đề.
- D1: K1, K2, K3 và K4 được người nhận chấp nhận trong các lần giao có mã riêng. Mỗi kiện có POD đúng phạm vi và một khoản thực thu tương ứng bảng phân bổ.
- K6 có lần giao `LG-6-01` không thành công vì người nhận vắng. D2, lần `LG-6-02` bị từ chối; người gửi phê duyệt hoàn. Trong phạm vi dữ liệu này chưa có xác nhận người gửi đã nhận hoàn.
- K5 chưa từng được nhận giữ vào mạng và đã hủy trước nhận; không có lần giao hoặc khoản thu COD của K5.
- Bảng kê tiền nguồn có hai dòng cùng mã phiếu thu PT2 cho K2, do gửi lại dữ liệu sau mất kết nối. Đối chiếu xác nhận đó là cùng một khoản thực thu, không phải hai lần khách trả.

| Dòng bảng kê tiền | Kiện | Phiếu thu | Giá trị | Kết quả đối chiếu |
|---|---|---|---:|---|
| T01 | K1 | PT1 | 300.000 | Một khoản thực thu có căn cứ |
| T02 | K2 | PT2 | 200.000 | Một khoản thực thu có căn cứ |
| T03 | K2 | PT2 | 200.000 | Dòng gửi lại của T02; không cộng lần hai |
| T04 | K3 | PT3 | 100.000 | Một khoản thực thu có căn cứ |
| T05 | K4 | PT4 | 250.000 | Một khoản thực thu có căn cứ |
| **Tổng dòng thô** | | | **1.050.000** | Chưa loại trùng |
| **Tổng thực thu hợp lệ** | | | **850.000** | 1.050.000 − 200.000 |

Quỹ xác nhận thực nhận **840.000 đồng** theo bảng kê nộp NT-01. Không có phí khấu trừ, hoàn tiền hay khoản điều chỉnh được duyệt trong NT-01. Vì vậy chênh lệch cần xử lý là `850.000 − 840.000 = 10.000 đồng`.

| Đại lượng | Giá trị | Ý nghĩa và giới hạn |
|---|---:|---|
| COD kế hoạch gốc của sáu kiện | 1.400.000 | Không phải tiền đã thu |
| COD kế hoạch gắn năm kiện được nhận vào mạng | 1.250.000 | Loại 150.000 của K5 hủy trước nhận; vẫn chưa phải thực thu |
| COD của K6 chưa giao, được phê duyệt hoàn | 400.000 | Chưa phát sinh thực thu; không gọi là tiền nhân viên thu rồi làm mất |
| COD thực thu theo bốn khoản hợp lệ | 850.000 | Có căn cứ thu; loại dòng PT2 lặp |
| Tiền quỹ xác nhận thực nhận | 840.000 | Mốc nộp riêng với mốc khách trả |
| Chênh nộp chưa giải quyết | 10.000 | Có chủ hồ sơ và bước xử lý; không tự quy là phí hay gian lận |

Có thể đối chiếu `1.400.000 = 150.000 hủy trước nhận + 400.000 chưa thu của K6 + 850.000 đã thu`. Không gọi toàn bộ 550.000 chênh giữa kế hoạch gốc và thực thu là thiếu nộp. Chỉ 10.000 chênh giữa các khoản đã thu phải nộp và quỹ thực nhận là vấn đề nộp tiền theo dữ kiện này.

POD của bốn kiện được giữ nguyên khi xử lý thiếu nộp. Không đảo bốn kết quả giao hợp lệ để “trạng thái hàng và tiền cùng chưa xong”. Tương tự, phê duyệt hoàn K6 chưa phải bằng chứng đã nhận hoàn; hồ sơ hàng K6 còn mở trong khi hồ sơ tiền của bốn kiện khác có chênh riêng.

## 9. Hồ sơ ngoại lệ và tiêu chí nghiệm thu

### 9.1. Phiếu ngoại lệ cần có

| Hồ sơ | Câu hỏi cần xác minh | Người xử lý và kiểm soát tạm | Điều kiện kết thúc trong dữ liệu bài |
|---|---|---|---|
| XM-03 cho T-03/K3 | Vật thể trước mặt có đúng phần hàng K3 không? | S cung cấp căn cứ; M không nhận trước đối chiếu, S tiếp tục giữ | XM-03 nối đúng danh tính, nhãn đọc lại và BG-02 xác nhận nhận bổ sung |
| YC-HUY-05 | K5 có được phép kết thúc công việc trước nhận không? | CS xét quyền và tình trạng; K5 còn ở người gửi | CN-HUY-05 có hiệu lực và xác nhận không có nhận giữ trước đó |
| NT-K6 | Ngoại quan K6 được nhận trong phạm vi nào? | Q duyệt; M/R giữ dấu vết ảnh và xử lý đúng luồng | Quyết định nhận có ghi nhận và bàn giao kho khớp; không tự đóng mọi sự cố tương lai |
| NP-X1 | X1 thuộc yêu cầu nào, có nằm trong lần bàn giao này không? | Người gửi tách kiện; điều phối yêu cầu khác xử lý | Xác định ngoài BK-810/V1, có người tiếp nhận việc theo yêu cầu khác; không cộng vào số nhận của LL-01 |
| DS-NT01 | Vì sao nộp ít hơn các khoản thực thu phải nộp 10.000? | F đối chiếu phiếu gốc và tiền quỹ; giữ nguyên POD/PT hợp lệ | Có chứng từ nộp bổ sung hoặc quyết định xử lý đúng thẩm quyền; bài chưa cho dữ kiện hoàn tất |

Không phải mọi hồ sơ đều đóng cùng thời điểm. Việc xác nhận X1 ngoài phạm vi chỉ kết thúc câu hỏi “có thuộc bảng kê này không”; không chứng minh yêu cầu vận chuyển khác của X1 đã được phục vụ. Việc nhận K6 có bảo lưu không tự giải quyết nhánh khách từ chối ở lần giao sau.

### 9.2. Bộ tiêu chí kiểm được bằng dữ liệu

| Mã | Điều kiện đầu vào và hành động | Kết quả cần quan sát |
|---|---|---|
| AC-01 | Có BK-810/V1 sáu kiện, BG-01 chỉ nhận K1/K2/K4/K6 | Tổng nhận đầu bốn; K3/K5 còn mở; VD-810/VD-811 có kết quả nhận một phần |
| AC-02 | N-002 và N-202 được DN-02 nối cùng K2 | Tập nhận có đúng một K2, giữ hai đường tra cứu cùng căn cứ |
| AC-03 | Gửi lại EV-03 cùng nội dung | Không tăng số kiện, không tạo BG mới, không đổi phạm vi chấp nhận |
| AC-04 | L08 không đọc được mã, chưa có XM-03 | Không tự gán vào K3 hoặc K5; hồ sơ chưa xác minh giữ nguyên |
| AC-05 | Q duyệt và BG-01 nhận K6 có vết lõm vỏ | K6 thuộc tập M giữ; ghi tình trạng và giới hạn kiểm, không suy nội dung nguyên vẹn |
| AC-06 | BG-02 nhận K3 lúc 09:15, trung tâm nhận 09:25 | Giữ hai mốc; bản trung tâm 09:20 không có kết quả mới, báo cáo hồi cứu không sửa ảnh cũ |
| AC-07 | Có đề nghị hủy K5 lúc 09:05 nhưng chưa chấp thuận | K5 vẫn còn mở; chỉ CN-HUY-05 lúc 09:30 mới chuyển thành hủy trước nhận |
| AC-08 | X1 ngoài phạm vi xuất hiện trên bàn | Không bù cho K5; không tăng số nhận của bất kỳ vận đơn nào trong BK-810/V1 |
| AC-09 | BG-KHO-01 nhận năm kiện, sau đó bản quét lấy cũ mới tới | Lịch sử được bổ sung; nhận giữ hiện tại không tự quay từ R sang M |
| AC-10 | Hai dòng cùng PT2 được xác nhận là một khoản thu | COD thực thu 850.000, không phải 1.050.000; vẫn giữ dấu vết dòng gửi lại |
| AC-11 | Quỹ thực nhận 840.000, không có khấu trừ được duyệt | Mở chênh 10.000, không sửa giảm PT hoặc đảo POD hợp lệ |
| AC-12 | K6 được phê duyệt hoàn nhưng chưa có chứng từ nhận hoàn | Không ghi K6 đã hoàn tất hoàn; không tạo khoản COD thực thu 400.000 |

Mỗi tiêu chí phải được thử với một mốc chốt rõ ràng. Khi sửa dữ liệu nguồn hoặc phát hiện liên kết sai, ghi lý do, người quyết định, phạm vi bị ảnh hưởng và kết quả tính lại. Không xóa bản gốc để đạt một kết quả tổng đẹp hơn.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa trong yêu cầu nghiệp vụ |
|---|---|---|
| Cộng mọi dòng quét thành số kiện nhận | L04 gửi lại và hai nhãn K2 làm tăng giả số lượng | Đếm tập danh tính kiện đã có chấp nhận; giữ bản tin và quan sát ở các lớp riêng |
| Có chữ ký cuối bảng là coi mọi dòng đã nhận | K3/K5 mất người xử lý dù chưa bàn giao | Gắn chữ ký với bản kết quả từng dòng và bản chụp có phiên bản |
| Dùng X1 bù K5 để tổng “đủ sáu” | Lấy sai hàng và sai khách; mất dấu cả hai yêu cầu | Đối chiếu thành viên tập, không đối chiếu chỉ số lượng bằng nhau |
| Nhận K6 có vết lõm nhưng không lưu giới hạn kiểm | Bên sau tưởng đã xác nhận hàng bên trong nguyên vẹn | Lưu ảnh, vị trí, quyết định có quyền và mức kiểm; chuyển đủ thông tin cùng kiện |
| Sửa BG-01 từ bốn thành năm sau khi nhận K3 | Không xác định được lúc K3 chuyển nhận giữ | Tạo nhận bổ sung BG-02, giữ BG-01 và quan hệ tổng hợp |
| Đánh dấu hủy ngay khi gửi đề nghị | Công việc bị dừng trước chấp thuận; có thể xóa trách nhiệm nếu hàng đã nhận | Tách đề nghị/chấp thuận/kết quả hàng; kiểm tình trạng thực tế trước chọn nhánh |
| Lấy thời điểm máy chủ nhận làm mọi thời điểm nghiệp vụ | Số liệu hồi cứu và báo cáo vận hành bị trộn | Lưu mốc phát sinh, tiếp nhận và chấp nhận; chỉ rõ mốc chốt từng báo cáo |
| Gọi chênh COD kế hoạch và thực thu là thiếu nộp | Gán sai 550.000 vào trách nhiệm tiền của nhân viên | Tách 150.000 hủy, 400.000 chưa thu và 850.000 đã thu; chỉ đối chiếu nộp 840.000 với thực thu hợp lệ |

## Bài thực hành

Bốn bài dưới đây dùng dữ kiện riêng, không cộng các kiện hoặc khoản tiền vào tình huống BK-810. Mỗi bài cần một bảng kết quả ngắn và lý do cho các dòng chưa thể kết luận.

### Bài 1 — Cùng số lượng nhưng sai tập kiện

Bảng kê `BK-A/V1` dự kiến A1, A2, A3 và A4 của hai vận đơn: VA gồm A1/A2, VB gồm A3/A4. Tại điểm lấy có A1, A2, A4 và Z1. Z1 được xác nhận thuộc một khách khác. A2 có hai nhãn hợp lệ nối cùng một vật thể; thiết bị ghi năm dòng quét vì đọc cả hai nhãn. Hai bên ký nhận đúng A1, A2, A4 lúc 10:10; A3 chưa xuất trình, Z1 vẫn do người gửi giữ. Khối lượng khai báo tương ứng A1/A2/A3/A4 là 2/3/4/5 kg. Dịch vụ cho nhận tách.

Yêu cầu: lập tổng theo VA/VB, tập còn mở và phần ngoài phạm vi; tính khối lượng khai báo của phần nhận. Viết hai tiêu chí ngăn kết luận “đủ bốn vì có bốn vật thể trên bàn” và ngăn đếm A2 hai lần.

### Bài 2 — Nhận bổ sung trước khi dữ liệu về trung tâm

Bảng kê `BK-B/V1` gồm B1/B2/B3. BG-B1 xác nhận nhận B1/B2 lúc 13:00, được trung tâm kiểm nhận 13:02. B3 vẫn ở người gửi vì nhãn chưa rõ. Lúc 13:15, hai bên xác minh đúng B3 và ký BG-B2; thiết bị ngoại tuyến nên trung tâm chỉ nhận BG-B2 lúc 14:00. Người gửi đề nghị hủy B3 lúc 13:20, đề nghị đến trung tâm 13:21, chưa có quyết định chấp thuận. Trung tâm lập báo cáo tại 13:30 dựa trên dữ liệu đã nhận. Đến 14:05 có đủ hồ sơ nêu trên.

Yêu cầu: lập báo cáo trung tâm 13:30 và báo cáo hồi cứu 14:05; chỉ ra ai thực sự giữ B3 từ 13:15 và quyết định nào không được tự thực hiện từ đề nghị hủy. Viết ít nhất ba tiêu chí cho nhận bổ sung, thứ tự dữ liệu và phạm vi hủy.

### Bài 3 — Hàng và COD không cùng một số tổng

Đơn `DH-C` có C1/C2/C3, COD đã duyệt lần lượt 250.000/350.000/200.000 đồng. C1/C2 được nhân viên nhận giữ; C3 hủy trước nhận bằng quyết định hợp lệ. Dịch vụ cho giao từng kiện. C1 được giao, có một phiếu thu 250.000; phiếu đó bị gửi lại nên xuất hiện hai dòng trên bảng kê thô. C2 có lần giao thất bại và được phê duyệt hoàn, chưa có xác nhận nhận hoàn, chưa thực thu COD. Quỹ nhận 240.000 từ khoản đã thu của C1, không có phí khấu trừ hay điều chỉnh khác.

Yêu cầu: đối chiếu số kiện, COD kế hoạch gốc, phần hủy, phần chưa thu, tổng dòng thô, thực thu và chênh nộp. Nêu trạng thái còn mở của C2 và viết ba tiêu chí ngăn sửa POD, đếm khoản thu trùng hoặc ghi đã hoàn khi mới được duyệt.

### Bài 4 — Hồ sơ nhận bổ sung bị gửi lại với nội dung xung đột

Bảng kê `BK-D/V1` gồm D1/D2 thuộc VD-D1 và D3/D4 thuộc VD-D2. Khối lượng khai báo lần lượt là 2/3/4/5 kg; COD được duyệt lần lượt 120.000/180.000/240.000/300.000 đồng. Dịch vụ cho nhận và giao từng kiện. Không có phí khấu trừ trong số tiền dưới đây.

- BG-D1 được hai bên ký lúc 09:10, xác nhận M nhận D1/D2/D4; D3 còn ở người gửi vì chưa đủ danh tính. Trung tâm kiểm nhận BG-D1 lúc 09:15.
- Sau khi xác minh, hai bên ký BG-D2 lúc 09:40, nhận bổ sung đúng D3. Thiết bị ngoại tuyến; trung tâm chỉ nhận và kiểm được chứng từ gốc lúc 10:10. Người gửi đề nghị hủy D3 lúc 09:45; trung tâm nhận đề nghị lúc 09:46, chưa chấp thuận.
- Lúc 10:12, một bản tin mang cùng ID BG-D2 lại ghi đối tượng D4. Bản này chưa có chữ ký hoặc bằng chứng sửa được chấp thuận. Quy tắc giả định yêu cầu giữ chứng từ gốc đã kiểm, cách ly bản tin xung đột và chỉ rút kết luận cũ bằng quyết định có thẩm quyền; không tự chọn nội dung đến sau.
- Lúc 11:00, kho R kiểm đúng bốn kiện và ký nhận từ M. Bản quét lấy cũ của D1, phát sinh 09:11, tới trung tâm lúc 11:10.
- Ngày tiếp theo, D1/D4 giao thành công và thực thu đúng phân bổ; D2/D3 còn chờ giao, chưa thu. Phiếu thu D4 xuất hiện hai dòng do gửi lại; quỹ thực nhận 410.000 đồng, chưa có điều chỉnh khác.

Yêu cầu: lập bảng kết quả theo vận đơn tại báo cáo trung tâm 10:00 và hồi cứu 10:15; tính khối lượng khai báo phần nhận và xác định bên giữ theo sự việc. Nêu cách xử lý bản BG-D2 xung đột, đề nghị hủy và bản quét cũ lúc 11:10. Đối chiếu COD gốc, phần chưa thu, dòng tiền thô, thực thu và chênh nộp. Viết ba tiêu chí kiểm cho bản tin xung đột, nhận giữ kho và tiền gửi lại.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Đếm đúng tập được chấp nhận.** Kết quả theo vận đơn:

   | Phạm vi | Nhận có căn cứ | Còn mở | Khối lượng khai báo phần nhận |
   |---|---|---|---:|
   | VA | A1/A2 | Không | 2+3 = 5 kg |
   | VB | A4 | A3 | 5 kg |
   | Tổng BK-A/V1 | Ba kiện | Một kiện | 10 kg |
   | Ngoài phạm vi | Z1 không được nhận trong đợt này | Theo yêu cầu khác | Không cộng |

   A2 có hai nhãn nhưng một vật thể; năm dòng quét không đổi tập ba kiện. Hai tiêu chí: khi Z1 xuất hiện, không bù dòng A3 và không gán Z1 vào VB; khi đọc lại nhãn thứ hai của A2, tập nhận và tổng 10 kg không tăng. Không kết luận đã cân 10 kg vì đầu vào chỉ là khai báo. Z1 vẫn do người gửi giữ, không bị biến thành hàng hãng nhận chỉ vì nằm trên cùng bàn.

2. **Bài 2 — Giữ riêng sự việc và điều được biết.** Hai báo cáo trả lời hai câu hỏi khác nhau:

   | Báo cáo | Căn cứ trung tâm được dùng | Kết quả |
   |---|---|---|
   | Trung tâm 13:30 | BG-B1 đã kiểm; đề nghị hủy đến 13:21; BG-B2 chưa tới | Biết hai nhận; B3 chờ kết quả, chưa được ghi đã hủy |
   | Hồi cứu 14:05 | BG-B1 và BG-B2 đã đối chiếu | Ba kiện đã nhận; B3 chuyển sang nhân viên lúc 13:15, dữ liệu về 14:00 |

   Nhân viên thực sự giữ B3 từ khi hai bên chấp nhận lúc 13:15. Đề nghị hủy lúc 13:20 không thể tự tạo kết quả hủy trước nhận; nếu cần thu hồi/hoàn, phải xét theo phần hàng đã nhận và có quyết định cùng bàn giao tiếp theo. Ba tiêu chí: BG-B2 không sửa BG-B1 từ hai thành ba; nhận BG-B2 muộn phải giữ mốc thực nhận 13:15 và không sửa ảnh báo cáo 13:30; đề nghị hủy không xóa B3 khỏi lịch sử nhận hoặc tự chuyển kiện về người gửi.

3. **Bài 3 — Đối chiếu hàng và các lớp tiền riêng.** Ba kiện dự kiến bằng hai đã nhận cộng một hủy trước nhận; C2 vẫn ở luồng xử lý hoàn, chưa có bằng chứng người gửi nhận lại.

   | Đại lượng | Kết quả | Lý do |
   |---|---:|---|
   | COD gốc | 800.000 | 250.000+350.000+200.000 |
   | Hủy trước nhận C3 | 200.000 | Chưa phát sinh khoản thu |
   | Chưa thu C2 | 350.000 | Chưa giao thành công; phê duyệt hoàn không tạo thực thu |
   | Tổng dòng tiền thô | 500.000 | Hai dòng cùng phiếu C1 |
   | Thực thu hợp lệ | 250.000 | Chỉ một khoản khách trả |
   | Quỹ thực nhận | 240.000 | Căn cứ nộp riêng |
   | Chênh nộp | 10.000 | 250.000−240.000 |

   Phương trình nghĩa vụ là 800.000=200.000 hủy+350.000 chưa thu+250.000 đã thu. Ba tiêu chí: gửi lại phiếu C1 không tăng thực thu; ghi quỹ 240.000 mở chênh 10.000, không đảo POD hay giảm khoản khách đã trả; duyệt hoàn C2 chỉ mở/tiếp tục công việc hoàn, không ghi đã nhận hoàn.

4. **Bài 4 — Không để bản tin xung đột thay chứng từ gốc.** Bảng theo phạm vi nhận:

   | Mốc báo cáo | VD-D1 | VD-D2 | Tổng được trung tâm biết | Khối lượng khai báo |
   |---|---|---|---:|---:|
   | Trung tâm 10:00 | Nhận D1/D2 | Nhận D4; D3 chờ kết quả | 3 | 2+3+5 = 10 kg |
   | Hồi cứu 10:15 | Nhận D1/D2 lúc 09:10 | D4 lúc 09:10; D3 bổ sung lúc 09:40 | 4 | 14 kg |

   Theo sự việc, M giữ bốn kiện từ 09:40 đến bàn giao kho 11:00; R giữ sau xác nhận 11:00. Tại 10:00 trung tâm chưa biết kết quả D3, nhưng không được dùng sự thiếu dữ liệu đó để kết luận M chưa nhận thực tế. Đề nghị hủy chưa có quyết định và D3 đã được nhận trước khi đề nghị; không chọn nhánh hủy trước nhận.

   Bản BG-D2 mang D4 lúc 10:12 phải được giữ như dữ liệu xung đột, giao người có quyền đối chiếu nguồn; nó không có căn cứ rút chứng từ gốc D3 đã kiểm. Vì quy tắc đề cho giữ kết luận đã có căn cứ khi chưa có quyết định rút, báo cáo hồi cứu vẫn nhận bốn, kèm hồ sơ xung đột còn mở. Không đếm D4 thêm, không tự gán lại ID hoặc xóa BG-D2 gốc. Bản quét 09:11 tới lúc 11:10 chỉ bổ sung lịch sử, không đưa người giữ D1 từ R quay lại M.

   | Lớp tiền | Giá trị | Phạm vi |
   |---|---:|---|
   | COD gốc | 840.000 | Bốn kiện |
   | Chưa thu | 420.000 | D2 180.000+D3 240.000 |
   | Dòng tiền thô | 720.000 | D1 120.000+D4 300.000+D4 lặp 300.000 |
   | Thực thu | 420.000 | Một khoản D1 và một khoản D4 |
   | Quỹ nhận | 410.000 | Chứng từ nộp riêng |
   | Chênh nộp | 10.000 | 420.000−410.000 |

   Ba tiêu chí: nhận BG-D2 cùng ID khác đối tượng mở xung đột nhưng không tự tăng/giảm tập đã có căn cứ; nhận bản quét lấy cũ sau BG kho giữ R là bên nhận giữ đã xác nhận; gửi lại phiếu D4 giữ thực thu 420.000 và chênh nộp 10.000. D2/D3 chưa thu không phải tiền thất thoát, nên không gộp 420.000 này vào thiếu nộp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tám dòng tải lên và bảy sự kiện khác nhau đều chưa phải số kiện nhận?
2. Hai nhãn hợp lệ của cùng K2 có làm phát sinh hai căn cứ nhận giữ độc lập không?
3. Chữ ký BG-01 xác nhận bốn nhận và hai chưa nhận có mâu thuẫn với bảng kê dự kiến sáu kiện không?
4. Khi BG-02 tới trung tâm lúc 09:25, có được sửa ảnh báo cáo trung tâm 09:20 thành đã biết năm nhận không?
5. Nhận K6 có ghi nhận vết lõm vỏ cho phép kết luận gì, và không cho phép kết luận gì?
6. Vì sao 550.000 chênh giữa COD gốc và thực thu không phải toàn bộ là thiếu nộp?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Dòng tải lên có gửi lại; các sự kiện khác ID có thể quan sát hai nhãn cùng vật thể, kiện ngoài phạm vi hoặc vật thể chưa rõ. Số nhận phải đếm tập danh tính đã có chấp nhận, không đếm dấu vết dữ liệu.
2. Không. DN-02 nối cả hai nhãn với một K2; BG-01 chỉ xác nhận một lần nhận vật thể đó trong phạm vi bàn giao. Quan sát nhiều nhãn tăng dấu vết, không tăng hàng hay nghĩa vụ COD.
3. Không. Bảng kê là dự kiến, chữ ký gắn với kết quả từng dòng tại một mốc. Hai phần chưa nhận còn người xử lý và bên giữ riêng; không cần ép tất cả thành nhận để ký.
4. Không. Có thể lập báo cáo hồi cứu bằng căn cứ mới, ghi rõ thực nhận K3 lúc 09:15 và biết lúc 09:25. Ảnh 09:20 phải giữ điều đã biết khi ấy để không làm sai dấu vết quyết định.
5. Có thể kết luận đã nhận giữ đúng K6 với tình trạng vỏ và phạm vi duyệt đã ghi. Không thể suy nội dung nguyên vẹn, miễn mọi trách nhiệm hay cho đi mọi công đoạn khi còn điều kiện riêng chưa đạt.
6. 550.000 gồm 150.000 K5 hủy trước nhận và 400.000 K6 chưa thu, không phải các khoản nhân viên đã thu. Thiếu nộp phải so 850.000 thực thu hợp lệ với quỹ nhận 840.000, cho chênh 10.000.

</details>

## Checklist nghiệm thu

- [ ] Mỗi tổng nhận truy được tới tập mã kiện, vận đơn, phiên bản bảng kê và mốc xét cụ thể.
- [ ] Dòng dữ liệu, sự kiện và danh tính vật thể được tách; gửi lại EV-03 không tăng số kiện.
- [ ] DN-02 cho tra hai nhãn K2 nhưng tập nhận chỉ chứa một K2.
- [ ] Chữ ký BG-01 giữ bốn nhận/hai chưa nhận; BG-02 là hồ sơ bổ sung riêng, không sửa lịch sử.
- [ ] T-03 chỉ nối với K3 sau XM-03; X1 không bù kiện thiếu hoặc nằm trong tổng của BK-810.
- [ ] K6 có ảnh, quyết định đúng quyền và giới hạn kiểm; điều kiện đi tiếp có căn cứ riêng.
- [ ] Đề nghị hủy K5 chưa được tính là chấp thuận; sau quyết định vẫn giữ phạm vi gốc và căn cứ chưa nhận.
- [ ] Báo cáo trung tâm và hồi cứu giữ riêng mốc phát sinh/biết dữ liệu; bản quét cũ không kéo lùi nhận giữ kho.
- [ ] COD thô 1.050.000 được loại đúng PT2 lặp; 850.000 thực thu, 840.000 nộp và 10.000 chênh được trình bày riêng.
- [ ] K6 chưa có nhận hoàn và hồ sơ chênh tiền chưa được đóng khi chỉ có phê duyệt hoặc lời hứa bổ sung.

## 10. Ghi nhớ khi nghiệm thu

Một bảng đối chiếu dùng được phải giải thích được **tập kiện nào, tại mốc nào, được ai chấp nhận, có căn cứ gì và phần nào còn mở**. Số tổng chỉ là đầu ra của chuỗi quyết định đó, không phải một giá trị để người vận hành sửa cho trùng bảng kê.

Trong BK-810, bốn nhận đầu, một nhận bổ sung và một hủy trước nhận tạo thành kết quả cuối năm nhận/một hủy. K2 có hai nhãn, K6 có ghi nhận ngoại quan và dữ liệu máy chủ đến muộn không làm thay đổi số vật thể. Chuỗi giao cuối và COD tiếp tục dùng đúng phạm vi: 850.000 thực thu, 840.000 thực nộp và 10.000 chênh, không lấy số kiện hoặc COD kế hoạch để thay cho chứng từ tiền.

## Tài liệu tham khảo

- [GS1 Logistic Label Guideline](https://www.gs1.org/docs/tl/GS1_Logistic_Label_Guideline.pdf): tra cứu liên kết định danh đơn vị logistics với thông tin gửi/nhận và việc phản hồi kết quả nhận. Quy tắc ký nhận, hủy và COD trong bài là giả định riêng.
- [GS1: What is a Logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-): đối chiếu khái niệm đơn vị logistics và định danh SSCC; các mã K1–K6 là mã minh họa nội bộ, không giả làm SSCC chuẩn.
- [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tham khảo mô hình sự kiện cùng các mốc eventTime/recordTime khi phân tích dữ liệu gửi lại và đến muộn; không dùng chuẩn này để suy ra sự chấp thuận nghiệp vụ thay cho chứng từ của hai bên.
