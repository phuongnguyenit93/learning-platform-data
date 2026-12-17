# Thực hành xử lý bảng kê đã chốt nhưng một kiện còn nằm trong kho

> **Trọng tâm bài học:** Xử lý chênh lệch giữa bảng kê đã chốt, bằng chứng quét và kiện còn ở kho bằng kết luận có phạm vi, thời điểm và người xác nhận. **Nguyên tắc cốt lõi:** Giữ nguyên chứng từ gốc, chỉ chuyển trách nhiệm theo bằng chứng bàn giao hợp lệ và không đồng nhất hàng đã xuất với hàng đã giao hoặc tiền COD đã thu.

## Mục tiêu học tập

- Phân biệt tập kiện kê khai, tập mã quét duy nhất và phạm vi thực nhận có hiệu lực trong một đợt xuất kho.
- Tái dựng trạng thái từng kiện, đơn hàng và vận đơn tại thời điểm cắt số liệu từ nhật ký quét, kiểm đếm và xác nhận hai bên.
- Thiết kế hồ sơ điều chỉnh liên kết bảng kê gốc, sai lệch và đợt bổ sung mà không xóa lịch sử hoặc sửa lùi thời gian.
- Tính riêng số kiện, số đơn xuất đủ, nghĩa vụ COD theo phạm vi hàng và tiền thực thu.
- Viết tiêu chí nghiệm thu kiểm chứng được cho quét trùng, mất kết nối, sự kiện sai thứ tự và bàn giao bổ sung.

## 1. Bài toán: chứng từ đã đóng không có nghĩa hàng đã rời kho

Một nhân viên phát hiện kiện hàng ở khu chờ xuất sau khi bảng kê đã được chốt và xe đã rời bãi. Trên màn hình, kiện đó có thể đã mang trạng thái “đã xuất kho”. Trên bảng kê có thể còn có chữ ký xác nhận đủ số lượng. Nếu chỉ nhìn từng nguồn riêng lẻ, ba kết luận khác nhau đều có vẻ hợp lý: kho giữ hàng, nhà vận chuyển đã nhận hàng, hoặc hàng đã xuất nhưng bị đưa ngược vào kho.

Nhiệm vụ của người phân tích nghiệp vụ không phải chọn nguồn có chữ ký đẹp nhất hoặc sửa trạng thái cho hết cảnh báo. Cần xác định đúng đối tượng, thời điểm và phạm vi mà từng bằng chứng chứng minh; sau đó tổ chức xử lý sao cho hàng, trách nhiệm, chứng từ và dữ liệu có thể đối chiếu lại với nhau.

Bài thực hành tập trung vào một tình huống xuất kho có bảng kê đã chốt, một kiện chưa được bàn giao và một lỗi đếm quét mã. Người học cần tạo được:

- Kết luận tại thời điểm chốt đối soát: kiện nào đang ở đâu, ai giữ và bằng chứng nào hỗ trợ.
- Cách xử lý bảng kê gốc mà không xóa dấu vết hoặc sửa lùi thời gian.
- Quy tắc ngăn một kiện được ghi nhận xuất hai lần khi có quét trùng, mất kết nối hoặc sự kiện đến sai thứ tự.
- Tiêu chí nghiệm thu phân biệt rõ xuất kho, bàn giao vận chuyển, giao cho người nhận và thu tiền COD.

Các số liệu, mã chứng từ và cơ chế phê duyệt bên dưới là dữ liệu giả định phục vụ học tập. Đây là quy trình của tình huống, không phải quy tắc mặc định của mọi doanh nghiệp logistics.

## 2. Ranh giới nghiệp vụ cần giữ

### 2.1. Bốn đối tượng không được dùng thay cho nhau

| Đối tượng | Ý nghĩa trong tình huống | Điều không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách, có thể được đóng thành nhiều kiện | Một kiện rời kho không có nghĩa toàn bộ đơn đã xuất hoặc đã giao |
| Kiện hàng | Đơn vị vật lý có mã riêng, được quét và bàn giao | Quét mã không tự chứng minh kiện đã được bên kia nhận |
| Vận đơn | Hồ sơ vận chuyển gắn với phạm vi hàng được khai báo | Trạng thái tổng hợp của vận đơn không thay thế bằng chứng từng kiện |
| Lần giao | Một lần thực hiện giao hàng tới người nhận theo quy tắc của dịch vụ | Chuyến xe nhận hàng tại kho không phải lần giao tới người nhận |

Trong bộ dữ liệu của bài, một đơn hàng tương ứng một vận đơn và vận đơn có thể gồm nhiều kiện. Cách ánh xạ này được quy định riêng cho bài tập; không mở rộng thành quan hệ bắt buộc trong mọi hệ thống.

Bảng kê xuất kho là tập hợp các kiện dự kiến bàn giao trong một đợt. Cần phân biệt ít nhất ba tập:

- **Tập kê khai:** các mã kiện có trên phiên bản bảng kê đã chốt.
- **Tập có bằng chứng bàn giao hợp lệ:** các mã kiện được hai bên xác nhận theo quy trình.
- **Tập đang nằm trong kho:** các mã kiện được kiểm tra vật lý và gắn với vị trí, thời điểm, người xác nhận.

Ba tập này có thể không bằng nhau khi có sự cố. Không được làm chúng bằng nhau bằng cách sửa lịch sử hoặc xóa kiện khỏi chứng từ gốc.

### 2.2. Những việc không thuộc kết luận của ca này

Ca này chưa có hoạt động giao tới người nhận, chưa phát sinh bằng chứng giao hàng cuối chặng và chưa thu COD. Việc một kiện chưa rời kho không tự động tạo lần giao thất bại, không tạo hoàn hàng và cũng không chứng minh nhà vận chuyển làm mất hàng.

Nếu kho có bút toán tồn kho hoặc ghi nhận xuất kế toán tự động theo lúc chốt bảng kê, đó là một lớp ghi nhận riêng cần đối soát. Bài tập không giả định được phép sửa sổ hoặc đảo bút toán bằng cách đổi trạng thái kiện. Bất kỳ điều chỉnh nào cũng phải đi qua quy trình được người có thẩm quyền duyệt.

## 3. Sản phẩm mẫu: đối soát BK-1217-01 đến 09:45

### 3.1. Bối cảnh vận hành và quyền xử lý

Kho KHO-BD-01 chuẩn bị bàn giao hàng cho nhà vận chuyển VC-A trong chuyến CX-1217-01. Bảng kê BK-1217-01 phiên bản 1 được chốt lúc 09:05 ngày 17/12, theo giờ địa phương UTC+07:00. Xe rời cổng lúc 09:08. Lúc 09:10, nhân viên kiểm khu chờ xuất phát hiện một kiện vẫn ở vị trí STG-A03.

Quy tắc nội bộ của tình huống:

1. Bảng kê đã chốt phải được giữ nguyên phiên bản gốc. Không xóa dòng, không ghi đè chữ ký và không tự mở lại cả chuyến.
2. Mỗi mã kiện chỉ có một chuyển giao trách nhiệm có hiệu lực cho cùng một chặng tại một thời điểm. Quét lại có thể bổ sung bằng chứng nhưng không tạo bàn giao thứ hai.
3. Trưởng ca kho mở hồ sơ sai lệch. Người phụ trách đối soát được phân công tập hợp bằng chứng. Điều phối VC-A xác nhận phần việc của nhà vận chuyển.
4. Việc điều chỉnh phạm vi thực nhận cần xác nhận của đại diện kho và VC-A có thẩm quyền. Nếu hai bên chưa thống nhất, phần tranh chấp giữ trạng thái chờ xác minh, không tự kết luận trách nhiệm.
5. Kiện còn lại chỉ được bàn giao trong một đợt bổ sung sau khi đã được loại khỏi phạm vi thực nhận có hiệu lực của đợt đầu bằng hồ sơ điều chỉnh được duyệt. Việc này không xóa kiện khỏi bảng kê gốc.
6. Bộ phận tài chính xử lý riêng nếu có ghi nhận tồn kho hoặc nghĩa vụ tài chính cần điều chỉnh. Nhân viên kho không tự đổi số tiền hoặc xóa công nợ.

### 3.2. Danh sách kê khai trên bảng kê gốc

Trong bài, mã K01 đến K08 là tám mã kiện đầy đủ và duy nhất, không phải số lượng hàng bên trong. Mỗi kiện chứa hàng tiêu dùng thông thường. Số tiền dùng đơn vị đồng Việt Nam, không bao gồm phí vận chuyển.

| Đơn hàng | Vận đơn | Kiện | COD được phân bổ theo kiện | Ghi chú |
|---|---|---|---:|---|
| DH-01 | VD-01 | K01 | 0 | Đơn đã thanh toán |
| DH-01 | VD-01 | K02 | 0 | Cùng đơn DH-01 |
| DH-01 | VD-01 | K03 | 0 | Cùng đơn DH-01 |
| DH-02 | VD-02 | K04 | 250.000 | Cho phép giao và đối soát theo từng kiện |
| DH-02 | VD-02 | K05 | 350.000 | Cùng đơn DH-02 |
| DH-03 | VD-03 | K06 | 0 | Đơn đã thanh toán |
| DH-04 | VD-04 | K07 | 550.000 | Cho phép giao và đối soát theo từng kiện |
| DH-04 | VD-04 | K08 | 350.000 | Cùng đơn DH-04 |
| **Tổng** | **4 vận đơn** | **8 kiện** | **1.500.000** | **4 đơn hàng** |

Việc phân bổ COD trên từng kiện của DH-02 và DH-04 đã được phê duyệt từ trước trong dữ liệu đầu vào. Người xử lý sự cố không tự chia COD bằng cách chia đều hoặc lấy tiền còn thiếu để gán cho kiện còn lại. Nếu hợp đồng thực tế chỉ cho thu một lần theo toàn vận đơn, phải dùng chính sách đó thay vì áp dụng bảng phân bổ trong bài.

### 3.3. Nhật ký quét và các mốc thời gian

Bảng dưới đã rút gọn các bản ghi không liên quan. `event_id` nhận diện bản ghi nghiệp vụ; thời gian phát sinh là lúc thiết bị ghi nhận hành động, thời gian tiếp nhận là lúc hệ thống trung tâm nhận bản ghi.

| event_id | Thời gian phát sinh | Thời gian tiếp nhận | Kiện | Loại sự kiện | Nội dung quan sát |
|---|---|---|---|---|---|
| EV-201 | 08:55 | 08:55 | K01 | HANDOVER_SCAN | Quét tại bàn giao |
| EV-202 | 08:56 | 08:56 | K02 | HANDOVER_SCAN | Quét tại bàn giao |
| EV-203 | 08:57 | 08:57 | K03 | HANDOVER_SCAN | Quét tại bàn giao |
| EV-204 | 08:58 | 08:58 | K04 | HANDOVER_SCAN | Lần quét thứ nhất |
| EV-205 | 08:58 | 08:58 | K04 | HANDOVER_SCAN | Lần quét lại sau cảnh báo âm thanh không rõ |
| EV-206 | 08:59 | 08:59 | K05 | HANDOVER_SCAN | Quét tại bàn giao |
| EV-207 | 09:00 | 09:00 | K06 | HANDOVER_SCAN | Quét tại bàn giao |
| EV-208 | 09:01 | 09:01 | K07 | HANDOVER_SCAN | Quét tại bàn giao |
| EV-209 | 08:54 | 09:12 | K08 | STAGED | Đưa vào khu chờ xuất, thiết bị khi đó mất kết nối |

Có tám bản ghi `HANDOVER_SCAN` nhưng chỉ có bảy mã kiện khác nhau. EV-205 là thao tác quét lại có bản ghi riêng, không phải một kiện mới. EV-209 không phải quét bàn giao, dù được hệ thống nhận sau thời điểm xe rời kho.

### 3.4. Bằng chứng và trạng thái màn hình

| Mốc giờ | Sự việc hoặc bằng chứng | Giới hạn của bằng chứng |
|---|---|---|
| 09:05 | Hệ thống cho chốt bảng kê vì đếm đủ 8 bản ghi quét; bản giấy ghi 8 kiện và có chữ ký hai bên | Chưa có đối chiếu duy nhất từng mã kiện; chữ ký tổng lượng đang có sai lệch cần làm rõ |
| 09:08 | Nhật ký cổng ghi xe CX-1217-01 rời bãi | Chỉ chứng minh xe rời bãi, không chứng minh từng kiện có trên xe |
| 09:10 | Hai nhân viên kho kiểm K08 tại STG-A03, chụp ảnh mã kiện và lập biên bản kiểm đếm | Chứng minh K08 ở vị trí đó lúc kiểm tra; riêng ảnh không đủ xác định mọi diễn biến trước đó |
| 09:12 | EV-209 đồng bộ lên; màn hình K08 hiển thị “đã xuất kho” do ánh xạ sai loại STAGED | Đây là kết quả xử lý dữ liệu sai, không phải bằng chứng bàn giao mới |
| 09:18 | Kho mở hồ sơ sai lệch SL-1217-01, gắn bảng kê gốc, nhật ký và kiểm đếm | Đây là hồ sơ điều tra, chưa phải phán quyết trách nhiệm |
| 09:35 | Đại diện được ủy quyền của kho và VC-A hoàn tất đối chiếu, xác nhận đợt đầu thực nhận K01–K07; K08 chưa bàn giao | Xác nhận chỉ có hiệu lực trong phạm vi chuyến CX-1217-01 và đợt bàn giao này |
| 09:40 | Hồ sơ điều chỉnh DC-1217-01 được duyệt, liên kết bảng kê gốc và SL-1217-01 | Xác lập phạm vi thực nhận là 7 kiện; không làm mất bản kê khai 8 kiện ban đầu |
| 09:45 | Thời điểm cắt số liệu yêu cầu báo cáo | Chưa có chuyến bổ sung; K08 vẫn ở kho; chưa có lần giao tới người nhận hoặc thu COD |

Đề bài đã cho kết quả xác minh hai bên lúc 09:35 và phê duyệt lúc 09:40 để người học có thể đưa ra kết luận cuối ca. Khi phân tích các mốc sớm hơn, không được sử dụng kết quả 09:35 như thể nó đã có từ 09:10.

### 3.5. Đặc tả đầu ra của sản phẩm mẫu

Bộ xử lý cần có sáu đầu ra để đội vận hành thực hiện và người phân tích kiểm chứng:

1. **ĐR-1.** Xác định sai lệch về số kiện, trạng thái và chứng từ lúc 09:12; phân biệt điều đã biết với điều còn cần xác minh ở thời điểm đó.
2. **ĐR-2.** Lập bảng trạng thái có hiệu lực lúc 09:45 cho K01–K07, K08, DH-04, VD-04 và bảng kê BK-1217-01.
3. **ĐR-3.** Nêu cách bảo toàn bảng kê gốc và liên kết DC-1217-01. Không giải quyết bằng việc xóa K08 khỏi bản gốc.
4. **ĐR-4.** Chọn điều kiện để K08 được đưa vào đợt bàn giao bổ sung. Giải thích cách ngăn xuất trùng.
5. **ĐR-5.** Tính số kiện, số đơn xuất đủ, COD theo phạm vi bàn giao và số tiền thực thu. Chưa có thông tin thì phải ghi rõ chưa phát sinh hoặc chưa xác định, không tự suy đoán.
6. **ĐR-6.** Viết ít nhất sáu tiêu chí nghiệm thu bao phủ quét trùng, đồng bộ muộn, xác nhận hai bên, phân quyền và bàn giao bổ sung.

### 3.6. Bộ kết quả mẫu theo từng đầu ra

<details>
<summary>Xem sản phẩm hoàn chỉnh cho ĐR-1 đến ĐR-6</summary>

1. **ĐR-1 — Kết luận 09:12:** Bảng kê khai 8 kiện nhưng 8 HANDOVER_SCAN chỉ có 7 mã duy nhất; K04 bị quét lại, K08 thiếu quét bàn giao và được kiểm thấy ở STG-A03 lúc 09:10. Màn hình đã xuất của K08 do diễn giải sai STAGED, không chứng minh chuyển giao. Phạm vi thực nhận còn phải xác nhận hai bên; chưa được kết luận VC-A gây lỗi.
2. **ĐR-2 — Trạng thái 09:45:** K01–K07 đã bàn giao cho VC-A; K08 chưa bàn giao, kho còn kiểm soát. DH-04/VD-04 xuất một phần 1/2 kiện. BK-1217-01 vẫn giữ bản chốt kê khai 8, kèm phạm vi thực nhận có hiệu lực 7 sau điều chỉnh; SL-1217-01 còn theo dõi phương án cho K08.
3. **ĐR-3 — Chứng từ:** Giữ phiên bản 1 và chữ ký lúc 09:05. DC-1217-01 liên kết BK-1217-01/CX-1217-01 và SL-1217-01, ghi K08 chưa nhận, K01–K07 thực nhận, bằng chứng, người duyệt và giờ duyệt 09:40. Vì điều chỉnh là lớp thông tin mới nên không cần xóa dòng gốc để giải thích sai lệch.
4. **ĐR-4 — Đợt bổ sung:** Chỉ cho chuyển giao thật khi K08 đã ra khỏi phạm vi thực nhận có hiệu lực của đợt đầu bằng điều chỉnh được duyệt, không có chuyển giao xung đột, đúng kiện và đủ điều kiện vận hành. Tạo chứng từ có mã riêng, liên kết hồ sơ cũ, ghi thời gian thật và xác nhận bên nhận; kiểm tra chống trùng cả lúc lập danh sách, xác nhận đồng thời và đồng bộ lại.
5. **ĐR-5 — Chỉ tiêu:** Kê khai 8, thực nhận 7, chưa bàn giao 1; xuất đủ 3 đơn và xuất một phần 1 đơn. COD toàn bộ 1.500.000 đồng = 1.150.000 gắn hàng đã bàn giao + 350.000 gắn K08. Lần giao tới người nhận 0, thực thu 0, nộp về 0 vì chưa phát sinh giao/thu ở ca chính; không ghi 1.150.000 là thiếu tiền.
6. **ĐR-6 — Bộ nghiệm thu tối thiểu:** (a) K04 quét hai lần vẫn tính một kiện; (b) STAGED muộn không xuất K08; (c) chưa thống nhất thì giữ chờ xác minh; (d) tài khoản kiểm đếm không sửa bản đã ký; (e) điều chỉnh duyệt giữ bản gốc 8 và thực nhận 7; (f) bổ sung chưa đủ điều kiện bị chặn; (g) gửi lại hoặc xác nhận đồng thời không tạo chuyển giao thứ hai. Mục 12 diễn đạt đầy đủ dữ kiện và kết quả quan sát cho từng tiêu chí.

</details>

### 3.7. Vì sao chọn thiết kế này và xử lý nhánh biên

- **Tách kê khai khỏi thực nhận:** Chứng từ gốc là bằng chứng về điều đã khai/ký, còn thực nhận sau xác minh là phạm vi trách nhiệm có hiệu lực. Giữ cả hai giải thích được số 8 trên bản giấy và số 7 trên báo cáo mà không tạo hai lịch sử mâu thuẫn.
- **Kiểm chứng theo kiện trước khi tổng hợp:** K07 và K08 cùng DH-04/VD-04 nhưng có diễn biến khác nhau. Tổng hợp từ bằng chứng từng kiện giữ được trạng thái xuất một phần và không phát sinh tiền thu giả.
- **Chống trùng hai lớp:** Nhận diện cùng event_id ngăn áp dụng lại một bản ghi; nhận diện cùng kiện/chặng/chuyển giao ngăn hai lượt quét có mã sự kiện khác nhau tạo hai lần nhận. Quy tắc phải cho phép các chặng hợp lệ tiếp theo của cùng kiện.
- **Nhánh biên — hai bên chưa thống nhất:** Nếu không có xác nhận 09:35 thì không được sử dụng kết luận 7 thực nhận như đã được duyệt. K08 tiếp tục được kiểm soát, hồ sơ chờ người có thẩm quyền xử lý; chỉ chuẩn bị phương án bổ sung, chưa xác nhận xuất mới hoặc sửa lịch sử theo ý một bên.

Các mục 4–14 giải thích chi tiết bộ sản phẩm này. Bài tự luyện độc lập và đáp án được tách riêng ở cuối bài; các nhánh mở rộng không thay đổi kết quả ca chính tại 09:45.

## 4. Khung đối soát bằng chứng

Bắt đầu bằng hai câu hỏi độc lập: “Tôi có bằng chứng nào về vị trí của K08?” và “Tôi có quyền kết luận phạm vi bên vận chuyển đã nhận chưa?”. Việc tìm thấy kiện trong kho giúp bảo vệ kiện và mở sai lệch, nhưng không cho phép tự sửa một chứng từ đã có chữ ký của bên khác.

Sau đó, hãy đếm mã kiện khác nhau chứ không đếm số dòng nhật ký. Với mỗi kết luận, ghi thời điểm có thể sử dụng kết luận đó. Sau cùng mới tính số đơn đủ, COD và trạng thái tổng hợp; không đi ngược từ mong muốn “đủ tám kiện” để hợp thức hóa dữ liệu.

Có thể dùng mẫu bảng sau:

| Đối tượng | Kê khai hoặc kỳ vọng | Bằng chứng hiện có | Kết luận tại mốc giờ | Người cần xác nhận |
|---|---|---|---|---|
| Kiện cụ thể | Mã, chuyến, phạm vi dự kiến | Quét, kiểm vật lý, xác nhận nhận hàng | Đã rõ hoặc đang tranh chấp | Theo loại sai lệch |
| Bảng kê | Phiên bản đã chốt | Bản gốc và hồ sơ điều chỉnh | Chốt có sai lệch hoặc đã đối soát | Đại diện có thẩm quyền |
| COD | Nghĩa vụ theo phạm vi hàng | Phân bổ đã duyệt, thu thực tế, bảng kê tiền | Chưa phát sinh thu hoặc có khoản cần đối soát | Vận hành và tài chính |

## 5. Kiểm soát hiện trường trước

### 5.1. Xử lý lúc phát hiện

Ngay lúc 09:10, kho cần đưa K08 vào vị trí kiểm soát rõ ràng, không để nhân viên tiếp tục nhặt hoặc xếp vào một chuyến khác theo thói quen. Ghi nhận vị trí, mã kiện, tình trạng bao bì quan sát được, thời điểm và người kiểm. Không thay nhãn hoặc sinh mã kiện mới chỉ để vượt cảnh báo đã xuất.

Việc giữ kiểm soát này phải có phạm vi và người chịu trách nhiệm. Một nhãn “chờ xác minh xuất kho” không có chủ xử lý và thời hạn sẽ tạo ra hàng tồn bị quên. Trong bài, trưởng ca kho là người bảo đảm kiện không được giao đi trước khi phạm vi đợt đầu được xử lý; người phụ trách SL-1217-01 theo dõi tiến độ đối soát.

Các bước độc lập có thể tiến hành song song:

- Kiểm tra K08 có đúng mã và đúng vận đơn, không chỉ giống kích thước hoặc tên người nhận.
- Bảo toàn bản bảng kê đã ký, nhật ký quét gốc và lịch sử thay đổi trạng thái.
- Đối chiếu phạm vi chuyến, thiết bị, tài khoản thao tác và khu vực quét.
- Đề nghị phía VC-A xác minh danh sách kiện thực nhận theo quy trình đã được phân quyền.
- Chặn thao tác bàn giao mới riêng K08 trong lúc đang điều tra, thay vì khóa toàn bộ bảy kiện đã đi nếu không có căn cứ.

Ảnh hiện trường chỉ nên chứa dữ liệu cần thiết. Nếu nhãn có số điện thoại hoặc địa chỉ người nhận, không đưa ảnh đó vào nhóm trao đổi rộng hơn phạm vi xử lý được phép. Hồ sơ đối soát có thể dùng mã kiện và bản bằng chứng được che thông tin không liên quan.

### 5.2. Kết luận được phép tại 09:12

Tại 09:12, có thể nói chắc rằng hệ thống đếm tám bản ghi bàn giao nhưng chỉ có bảy mã kiện duy nhất; K08 được kiểm thấy trong kho lúc 09:10; và STAGED không được phép làm phát sinh trạng thái đã xuất kho. Có sai lệch giữa kê khai, quét, hiện trường và màn hình.

Chưa thể dùng những dữ kiện đó để đơn phương khẳng định bản giấy có chữ ký là vô hiệu hoàn toàn hoặc khẳng định nhà vận chuyển đã gây ra sự cố. Cần xác nhận phạm vi thực nhận của đợt bàn giao và diễn biến có liên quan. Nếu hai bên chưa thống nhất, hồ sơ giữ trạng thái chờ xác minh; màn hình phải thể hiện cảnh báo đang đối soát thay vì hiển thị một kết luận trách nhiệm đã được duyệt.

Một bản tóm tắt đúng ở mốc này là:

> Phát hiện K08 tại STG-A03, đang kiểm soát tại kho. Bảng kê gốc khai 8 kiện nhưng quét bàn giao chỉ bao phủ 7 mã kiện khác nhau. Trạng thái đã xuất của K08 có dấu hiệu được cập nhật sai từ sự kiện chờ xuất đến muộn. Phạm vi thực nhận cần được hai bên xác minh và ghi vào hồ sơ sai lệch.

Không nên ghi “đã xuất đủ, chờ chuyển nốt K08” vì câu đó vừa xác nhận đủ vừa thừa nhận thiếu. Cũng không ghi “VC-A trả lại K08” nếu chưa hề có bằng chứng K08 được VC-A nhận rồi trả về.

## 6. Tái dựng phạm vi bàn giao bằng tập hợp

### 6.1. Đếm đúng đại lượng

Đặt:

```text
E = tập kiện kê khai trên BK-1217-01 phiên bản 1
S = tập mã kiện duy nhất có HANDOVER_SCAN trong phạm vi chuyến
A = tập kiện được xác nhận thực nhận có hiệu lực sau đối soát
W = tập kiện được xác nhận đang ở kho tại thời điểm cắt số liệu
```

Kết quả theo dữ liệu của bài:

```text
E = {K01, K02, K03, K04, K05, K06, K07, K08}
S = {K01, K02, K03, K04, K05, K06, K07}
A = {K01, K02, K03, K04, K05, K06, K07}
W liên quan đến bảng kê này = {K08}
E trừ A = {K08}
A ngoài E = tập rỗng
```

Tập S hỗ trợ kiểm tra, nhưng không tự thay thế tập A. Trong ca này chúng bằng nhau sau khi hai bên xác nhận. Ở ca khác, quét đủ có thể vẫn chưa có bàn giao hợp lệ, hoặc hàng đã được nhận nhưng thiết bị chưa đồng bộ; quy trình phải xử lý bằng chứng chứ không mặc định quét là chân lý cuối cùng.

Chỉ so sánh `8 bản ghi quét = 8 dòng bảng kê` đã bỏ qua lỗi cốt lõi. Điều kiện bao phủ theo mã phải phát hiện đồng thời:

- Thiếu K08 trong tập mã bàn giao.
- Lặp K04 trong nhật ký thao tác.
- Không có mã kiện lạ ngoài bảng kê.
- STAGED của K08 là một loại sự kiện khác, không tham gia số lượng bàn giao.

### 6.2. Sai lệch nào cần một hồ sơ, sai lệch nào chỉ là bằng chứng

SL-1217-01 là hồ sơ điều phối xử lý sai lệch. EV-205 không cần biến thành một kiện hoặc một lần bàn giao mới; nó là bằng chứng quét lại cần được phân loại. EV-209 cần được giữ nguyên loại STAGED và gắn vào phân tích lỗi ánh xạ trạng thái, không đổi nội dung gốc thành HANDOVER_SCAN để “khớp quy trình”.

Nếu sự kiện gửi lại có cùng `event_id`, lớp tiếp nhận phải nhận biết đây là cùng bản ghi và không áp dụng tác động lần nữa. Nếu hai lượt quét có `event_id` khác nhau như EV-204 và EV-205, vẫn cần quy tắc nghiệp vụ nhận diện cùng mã kiện, cùng chặng và cùng phạm vi bàn giao. Chống trùng ở mức bản ghi không đủ để chống trùng ở mức bàn giao.

Mã bảng kê hoặc chuyến không nên được dùng đơn độc làm khóa chống trùng. Cùng một bảng kê có nhiều kiện hợp lệ. Ngược lại, cùng một kiện có thể có các chặng khác nhau trong vòng đời; quy tắc chống trùng phải xét chặng và chuyển giao trách nhiệm đang xử lý, không cấm mọi sự kiện tương lai của kiện.

## 7. Kết luận tại thời điểm 09:45

### 7.1. Bảng trạng thái nghiệp vụ có hiệu lực

| Đối tượng | Kết luận lúc 09:45 | Căn cứ và lưu ý |
|---|---|---|
| K01–K07 | Đã bàn giao cho VC-A trong đợt đầu | Hai bên xác nhận lúc 09:35; DC-1217-01 duyệt lúc 09:40 |
| K08 | Chưa bàn giao, đang được kho kiểm soát để xử lý đợt bổ sung | Kiểm vật lý và kết quả đối soát; chưa có đợt bàn giao mới |
| DH-01 / VD-01 | Đã xuất đủ 3/3 kiện theo phạm vi bàn giao kho | Không đồng nghĩa người nhận đã nhận hàng |
| DH-02 / VD-02 | Đã xuất đủ 2/2 kiện theo phạm vi bàn giao kho | COD chưa thu |
| DH-03 / VD-03 | Đã xuất đủ 1/1 kiện theo phạm vi bàn giao kho | Không có COD |
| DH-04 / VD-04 | Xuất một phần: 1/2 kiện; K07 đã bàn giao, K08 chưa bàn giao | Không gán trạng thái đã xuất đủ cho cả vận đơn |
| BK-1217-01 phiên bản 1 | Đã chốt; kê khai gốc 8 kiện; đã có điều chỉnh được duyệt về phạm vi thực nhận 7 kiện | Bản gốc không bị xóa hoặc viết lại |
| SL-1217-01 | Đã xác minh và có điều chỉnh được duyệt; còn theo dõi xử lý K08 | Chưa đóng toàn bộ nếu điều kiện đóng còn yêu cầu bàn giao bù hoặc phương án khác |

Tên hiển thị của trạng thái có thể khác giữa các hệ thống. Điều bắt buộc là ý nghĩa và bằng chứng: không để một nhãn tổng hợp che khuất chuyện một trong hai kiện của DH-04 chưa rời kho.

### 7.2. Các con số phải báo cáo riêng

| Chỉ tiêu | Giá trị lúc 09:45 | Cách tính hoặc diễn giải |
|---|---:|---|
| Kiện kê khai gốc | 8 | Giữ nguyên trên phiên bản 1 |
| Bản ghi HANDOVER_SCAN | 8 | Có một lượt quét lại K04 |
| Mã kiện duy nhất có HANDOVER_SCAN | 7 | K01–K07 |
| Kiện thực nhận được duyệt của đợt đầu | 7 | Phạm vi có hiệu lực sau DC-1217-01 |
| Kiện chưa bàn giao | 1 | K08 |
| Đơn xuất đủ | 3 | DH-01, DH-02, DH-03 |
| Đơn xuất một phần | 1 | DH-04 |
| Lần giao tới người nhận đã phát sinh | 0 | Không có dữ kiện giao cuối chặng |
| COD của toàn bộ hàng kê khai | 1.500.000 | 600.000 của DH-02 và 900.000 của DH-04 |
| COD gắn với 7 kiện đã bàn giao | 1.150.000 | K04 250.000 + K05 350.000 + K07 550.000 |
| COD gắn với K08 chưa bàn giao | 350.000 | Theo phân bổ đã được duyệt |
| COD thực thu | 0 | Chưa có giao và thu tiền |
| COD đã nộp về | 0 | Chưa có khoản thu để nộp trong ca này |

Hai dòng “COD gắn với hàng đã bàn giao” và “COD thực thu” không cùng một chỉ tiêu. 1.150.000 đồng là nghĩa vụ thu dự kiến theo hàng trong phạm vi chặng tiếp theo, không phải tiền VC-A đã thu hoặc tiền đang thiếu. Việc đẩy nhầm số này sang báo cáo tiền thu sẽ tạo lệch quỹ giả.

Không có cơ sở tính tiền bồi thường, mức phạt trễ hay số ngày chậm từ bộ dữ liệu này. Nếu cần đánh giá hạn cam kết, phải có thời hạn dịch vụ và phương án xử lý được phê duyệt; không lấy giờ phát hiện làm giờ vi phạm hợp đồng theo suy đoán.

## 8. Điều chỉnh chứng từ mà không viết lại lịch sử

### 8.1. Giữ ba lớp thông tin

Một cách tổ chức có thể đối soát được gồm ba lớp:

1. **Sự thật kê khai ban đầu:** BK-1217-01 phiên bản 1 ghi tám kiện, chốt lúc 09:05 và có chữ ký. Đây là lịch sử đã xảy ra.
2. **Hồ sơ sai lệch:** SL-1217-01 ghi ai phát hiện, các bằng chứng, câu hỏi cần xác minh, ý kiến hai bên và kết quả đối chiếu.
3. **Điều chỉnh được duyệt:** DC-1217-01 ghi phạm vi thực nhận của đợt đầu là K01–K07, K08 chưa bàn giao, người phê duyệt và thời điểm có hiệu lực.

Màn hình có thể trình bày “kê khai 8, thực nhận sau điều chỉnh 7, chờ xử lý 1” cùng liên kết tới ba lớp. Không nên thay số 8 bằng số 7 ở mọi nơi vì như vậy người đọc không còn giải thích được vì sao bản giấy cũ ghi tám.

### 8.2. Nội dung tối thiểu của DC-1217-01

| Trường | Giá trị hoặc yêu cầu trong ca |
|---|---|
| Tham chiếu gốc | BK-1217-01, phiên bản 1, CX-1217-01 |
| Hồ sơ sai lệch | SL-1217-01 |
| Phạm vi điều chỉnh | Chỉ K08 và số lượng thực nhận của đợt đầu |
| Giá trị trước điều chỉnh | Kê khai 8 kiện; trạng thái hiển thị của K08 không phản ánh đúng hiện trường |
| Kết luận có hiệu lực | Thực nhận K01–K07; K08 chưa bàn giao |
| Bằng chứng | Nhật ký quét, kiểm đếm kho, xác nhận đối soát hai bên |
| Người đề nghị và người duyệt | Theo phân quyền, ghi danh tính và vai trò |
| Thời điểm | Thời gian phát hiện, thời gian xác minh và thời gian duyệt được lưu riêng |
| Tác động liên quan | Cảnh báo vận đơn xuất một phần; rà soát ghi nhận tồn kho nếu có |
| Liên kết tiếp theo | Đợt bổ sung hoặc quyết định xử lý khác khi được tạo |

Một công cụ có thể gọi hồ sơ này là phụ lục, biên bản điều chỉnh hoặc giao dịch hiệu chỉnh. Tên gọi ít quan trọng hơn khả năng giữ nguyên bản gốc, thể hiện chênh lệch, xác định người có quyền và truy nguyên về từng kiện.

### 8.3. Không sửa lùi giờ để làm đẹp tiến độ

DC-1217-01 được duyệt lúc 09:40. Có thể ghi rằng phạm vi thực nhận của đợt 09:05 được xác minh là bảy kiện, nhưng không được giả lập một chữ ký mới lúc 09:05. Thời gian sự kiện nghiệp vụ và thời gian ghi nhận, duyệt điều chỉnh phải được lưu tách biệt.

Tương tự, nếu K08 được bàn giao thật vào buổi chiều, mốc đó là một lần chuyển giao trách nhiệm mới. Không ghi nó là đã đi theo xe 09:08 để bảng kê đầu trông đủ hàng. Làm vậy khiến điều tra vị trí, cam kết vận chuyển và trách nhiệm giữ hàng đều sai.

## 9. Bàn giao bổ sung K08: điều kiện và điểm chặn

### 9.1. Khi nào được tạo đợt mới

Tại 09:45 chưa có đợt bổ sung. Kho có thể chuẩn bị phương án nhưng chỉ được ghi nhận bàn giao thật khi đủ các điều kiện tương ứng:

- K08 đúng mã, đúng hàng và đang ở vị trí kiểm soát của kho; không có dấu hiệu phải mở một quy trình xử lý chất lượng khác.
- Kết luận đợt đầu đã được duyệt, K08 không còn thuộc phạm vi thực nhận có hiệu lực của đợt đầu.
- Không tồn tại một chuyển giao đang chờ xác nhận khác cho chính K08 trên cùng chặng có thể gây xuất trùng.
- Điều phối xác định chuyến, tuyến hoặc đợt lấy hàng phù hợp; người có thẩm quyền duyệt theo quy trình của kho.
- Chứng từ bổ sung có mã riêng và liên kết BK-1217-01, DC-1217-01, SL-1217-01.
- Bên nhận kiểm tra và xác nhận riêng K08; có mốc bàn giao thật và danh tính người giao, người nhận.

Nếu dùng lại VD-04 cho K08, phải giữ quan hệ đúng với K07 và phạm vi đa kiện đã có. Không tạo một đơn hàng hoặc vận đơn giả khác chỉ để vượt giới hạn màn hình. Chỉ lập vận đơn mới nếu chính sách nghiệp vụ thực sự yêu cầu và có cơ chế liên kết, vô hiệu hóa hoặc thay thế nghĩa vụ cũ được phê duyệt.

### 9.2. Ba điểm kiểm soát chống xuất trùng

**Khi đưa vào danh sách bổ sung:** hệ thống kiểm K08 chưa có bàn giao có hiệu lực cho cùng chặng và đợt đang xét. Nếu dữ liệu đối soát đợt đầu chưa xong, chuyển sang chờ xác minh, không cho người thao tác bỏ qua bằng lời ghi chú tự do.

**Khi hai thiết bị cùng xác nhận:** chỉ một giao dịch chuyển giao có hiệu lực được chấp nhận. Thiết bị còn lại nhận kết quả đã xử lý hoặc cần đối soát, không tạo số lượng tăng thêm. Ý nghĩa vận hành là bãi xuất không được thấy “bàn giao thành công” ở hai quầy cho cùng kiện.

**Khi đồng bộ lại:** bản ghi cũ gửi lại không được làm K08 quay về đợt đầu hoặc làm tăng thêm kiện thực nhận. Bản ghi vẫn có thể được giữ để giải thích lịch sử thiết bị, nhưng tác động trạng thái phải tuân theo phạm vi có hiệu lực và hồ sơ điều chỉnh đã duyệt.

### 9.3. Luồng xử lý rút gọn

```mermaid
flowchart TD
    A["Phát hiện kiện còn tại kho"] --> B["Kiểm soát kiện và mở hồ sơ sai lệch"]
    B --> C["Đối chiếu bảng kê gốc, quét và thực nhận"]
    C --> D{"Hai bên thống nhất phạm vi?"}
    D -->|Chưa| E["Giữ chờ xác minh và chuyển người có thẩm quyền"]
    E --> C
    D -->|Có| F["Duyệt điều chỉnh, giữ nguyên bản gốc"]
    F --> G{"Kiện đủ điều kiện đợt bổ sung?"}
    G -->|Chưa| H["Theo dõi việc còn mở và người chịu trách nhiệm"]
    G -->|Có| I["Tạo chứng từ bổ sung có liên kết"]
    I --> J["Bàn giao thật và xác nhận riêng từng kiện"]
    J --> K["Đối soát lại hàng, chứng từ và trạng thái"]
```

Sơ đồ không có đường đi từ “phát hiện kiện” thẳng tới “đã xuất bổ sung”. Phê duyệt điều chỉnh phạm vi cũ và xác nhận chuyển giao mới là hai việc khác nhau.

## 10. Sự kiện muộn, sai thứ tự và sửa trạng thái

### 10.1. STAGED đến muộn không được đẩy thành đã xuất

EV-209 phát sinh lúc 08:54 nhưng tới trung tâm lúc 09:12. Hệ thống cần lưu cả hai mốc. Đến muộn không làm thay đổi ý nghĩa của loại sự kiện: đưa vào khu chờ xuất vẫn là đưa vào khu chờ xuất.

Quy tắc chuyển trạng thái cần xét ít nhất mã kiện, loại sự kiện, chặng, đợt bàn giao, trạng thái hiện hành và phạm vi quyền của người thao tác. Không dùng quy tắc “bản ghi nhận sau cùng thắng” cho mọi loại dữ liệu. Nếu làm vậy, một lượt quét cũ có thể xóa kết quả đối soát mới hoặc một sự kiện chuẩn bị có thể giả thành chuyển giao trách nhiệm.

Việc sửa trạng thái K08 phải có dấu vết hiệu chỉnh: trạng thái trước, trạng thái sau, lý do, người duyệt, hồ sơ liên quan và thời gian thực hiện. Không đổi EV-209 gốc; hãy sửa cách diễn giải sai và ghi sự kiện hiệu chỉnh theo cơ chế có thể kiểm toán.

### 10.2. Mất kết nối trong đợt bổ sung

Giả sử thiết bị quét K08 trong một đợt bổ sung nhưng mất mạng ngay trước khi nhận xác nhận từ trung tâm. Đây chỉ là nhánh tình huống mở rộng, chưa xảy ra trong kết quả 09:45.

Giao diện cần phân biệt:

- Đã lưu thao tác cục bộ, chưa được trung tâm xác nhận.
- Trung tâm đã nhận bản ghi nhưng đang kiểm điều kiện hoặc chờ đối soát.
- Chuyển giao đã được xác nhận có hiệu lực.
- Thao tác bị từ chối hoặc phát hiện xung đột.

Không hiển thị “bàn giao thành công” chỉ vì có tiếng bíp của máy quét. Khi không thể xác nhận trực tuyến, kho phải dùng phương án dự phòng được duyệt, chẳng hạn chứng từ kiểm đếm có xác nhận hai bên và cơ chế đối soát khi kết nối lại. Bài không giả định mọi kho đều cho phép xe rời đi ở trạng thái này.

### 10.3. Cập nhật sai thứ tự không tạo một vòng đời giả

Nếu sau khi K08 được bàn giao bổ sung hợp lệ, hệ thống mới nhận một bản STAGED cũ, bản cũ không được kéo K08 về “chờ xuất”. Ngược lại, khi kho chưa có bàn giao bổ sung, một thông điệp “đã đến điểm giao” không rõ nguồn không được tự động hợp thức hóa thiếu sót. Cần xác định nguồn, chặng và tính hợp lệ, đưa vào hàng chờ đối soát khi mâu thuẫn.

Thứ tự thời gian là một phần của kiểm tra, không phải toàn bộ quy tắc. Một sự kiện ghi giờ sớm có thể đáng ngờ do đồng hồ thiết bị sai; một sự kiện tới muộn có thể hoàn toàn hợp lệ. Người phân tích cần yêu cầu giữ bằng chứng nguồn và cách xử lý xung đột, thay vì chỉ đề nghị sắp xếp lại nhật ký theo một cột giờ.

## 11. Bằng chứng giao hàng và COD ở các chặng sau

### 11.1. Không nhảy từ xuất một phần sang giao thành công toàn bộ

Sau này, nếu K07 được giao cho người nhận nhưng K08 còn ở kho, bằng chứng giao hàng phải chỉ rõ phạm vi K07, người nhận, thời gian và cách xác nhận theo dịch vụ. Chữ ký hoặc ảnh của K07 không được tự động xác nhận K08 đã giao. DH-04 và VD-04 phải tiếp tục phản ánh chưa hoàn tất toàn bộ nếu quy tắc tổng hợp yêu cầu đủ hai kiện.

Mỗi lần giao được tạo và kết thúc theo diễn biến thực tế của việc giao tới người nhận. Việc xe rời kho thiếu K08 không được ghi thành một lần giao thất bại của K08, vì người nhận chưa hề được phục vụ trong ca đó.

### 11.2. Bảng kê tiền không thay thế bảng kê kiện

Theo phân bổ đã duyệt trong đề, nếu ở một ca sau K07 giao thành công và thu đúng 550.000 đồng thì chỉ phần nghĩa vụ đó được đối chiếu với khoản thu tương ứng. K08 vẫn mang nghĩa vụ 350.000 đồng chưa thực hiện. Đây là ví dụ điều kiện, không cộng vào các chỉ tiêu lúc 09:45.

Khi nhận bảng kê COD của nhà vận chuyển, cần ghép khoản thu với mã kiện hoặc phạm vi vận đơn được thỏa thuận, lần giao liên quan, mã giao dịch thu và kỳ đối soát. Một dòng lặp trên bảng kê tiền có thể là bản ghi gửi lại, không tự động là đã thu tiền hai lần. Ngược lại, hai giao dịch thu thực sự khác nhau không được bỏ một chỉ vì cùng vận đơn.

Nếu bảng kê COD ghi 900.000 đồng cho DH-04 trong khi bằng chứng chỉ hỗ trợ giao và thu K07 550.000 đồng, không tự sửa nghĩa vụ K08 về 0 cho khớp tiền. Khoản chênh 350.000 đồng phải được giữ ở hàng chờ đối soát, xác minh phạm vi giao, số tiền người nhận thực trả và mã giao dịch. Chỉ kết luận thu thừa, thiếu, ghi trùng hay phân bổ sai khi có đủ bằng chứng.

Cần tách bốn đại lượng: phải thu theo phạm vi hàng, đã thu từ người nhận, đã kê khai trên bảng kê COD và đã nộp về. Một bút toán điều chỉnh xuất kho không tự động điều chỉnh cả bốn.

## 12. Tiêu chí nghiệm thu cho quy trình và hệ thống

Các tiêu chí dưới đây dùng dữ liệu ca chính, trừ dòng ghi rõ nhánh giả định. Chúng kiểm tra kết quả vận hành có thể quan sát, không chỉ kiểm tra thông báo thành công trên màn hình.

| Mã | Điều kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| NT-01 | Bảng kê có K01–K08; có 8 HANDOVER_SCAN nhưng K04 xuất hiện hai lần và thiếu K08 | Không cho coi đã phủ đủ tám kiện; chỉ ra K08 thiếu và K04 quét lại |
| NT-02 | EV-205 là bản ghi riêng nhưng cùng K04, cùng chặng và phạm vi bàn giao | Nhật ký vẫn giữ hai thao tác; số kiện được tính một lần; không tạo nghĩa vụ COD thứ hai |
| NT-03 | EV-209 loại STAGED phát sinh 08:54, tiếp nhận 09:12 | Lưu hai mốc giờ; không tạo bàn giao K08 hoặc trạng thái đã xuất từ sự kiện này |
| NT-04 | Người dùng chỉ có quyền kiểm đếm muốn sửa bảng kê đã ký | Không được xóa dòng K08, sửa chữ ký hoặc mở lại cả chuyến; có thể gửi đề nghị theo quyền |
| NT-05 | K08 được thấy tại kho nhưng hai bên chưa thống nhất thực nhận | Hiển thị đang đối soát; không tự gán lỗi cho VC-A hoặc coi hồ sơ đã đóng |
| NT-06 | DC-1217-01 được người có quyền duyệt lúc 09:40 | Giữ bản gốc kê khai 8; hiển thị thực nhận có hiệu lực 7; có liên kết và lịch sử phê duyệt |
| NT-07 | Xem DH-04 và VD-04 lúc 09:45 | Thể hiện xuất một phần 1/2 kiện, biết K07 đã bàn giao và K08 còn tại kho |
| NT-08 | Lập báo cáo COD lúc 09:45 | Hiện 1.150.000 gắn với hàng đã bàn giao, 350.000 chưa bàn giao, thực thu 0; không ghi 1.150.000 là tiền thiếu |
| NT-09 | Đưa K08 vào đợt bổ sung trước khi giải quyết xung đột phạm vi đợt đầu | Chặn xác nhận bàn giao mới hoặc chuyển chờ xác minh theo quy trình; không xuất trùng |
| NT-10 | Nhánh giả định: hai thiết bị cùng xác nhận K08 ở một đợt bổ sung hợp lệ | Chỉ một chuyển giao có hiệu lực; thao tác còn lại nhận kết quả phù hợp, số kiện không tăng hai lần |
| NT-11 | Nhánh giả định: gửi lại đúng bản ghi đã xử lý sau mất mạng | Không lặp tác động xuất hoặc tiền; vẫn truy ra được trạng thái xử lý của bản ghi |
| NT-12 | Nhánh giả định: STAGED cũ đến sau bàn giao bổ sung hợp lệ | Không lùi trạng thái về chờ xuất; lưu sự kiện và cách xử lý theo quy tắc xung đột |
| NT-13 | Truy vết K08 từ màn hình hiện hành | Mở được bảng kê gốc, hồ sơ sai lệch, điều chỉnh và đợt bổ sung nếu có; không đứt liên kết |
| NT-14 | Nhánh giả định: có bằng chứng giao K07, chưa có bằng chứng giao K08 | Không đóng toàn bộ DH-04 hoặc VD-04 là giao đủ; tiền thu phải theo phạm vi được chứng minh |

Một tiêu chí nghiệm thu đủ tốt phải xác định dữ kiện đầu vào và kết quả cụ thể. “Hệ thống xử lý đúng trường hợp quét trùng” chưa đủ, vì đội phát triển và kho có thể hiểu khác nhau về việc giữ nhật ký, tính số kiện và cập nhật tiền.

## 13. Phân công xử lý và điều kiện kết thúc

### 13.1. Ai chịu trách nhiệm việc gì

| Vai trò | Việc phải làm | Không tự làm |
|---|---|---|
| Nhân viên kiểm kho | Kiểm đúng K08, ghi hiện trường, bảo vệ vị trí kiểm soát | Sửa bảng kê đã chốt hoặc tạo nhãn khác để xuất |
| Trưởng ca kho | Mở và phân công hồ sơ; kiểm soát kiện; điều phối xử lý theo quyền | Tự xác nhận thay phần thực nhận của VC-A |
| Người đối soát | Ghép chứng từ, quét, kiểm đếm và xác nhận; nêu điểm còn mâu thuẫn | Bỏ bằng chứng bất lợi hoặc chỉnh giờ cho khớp |
| Đại diện VC-A có thẩm quyền | Xác minh thực nhận và xác nhận phạm vi điều chỉnh của bên nhận | Dùng trạng thái trên màn hình thay mọi kiểm tra |
| Người duyệt điều chỉnh | Kiểm tra đủ căn cứ và đúng phạm vi trước khi duyệt | Phê duyệt cả chuyến ngoài phần sai lệch không được đề nghị |
| Điều phối vận chuyển | Sắp xếp phương án đợt bổ sung được cho phép | Báo hàng đã đi khi mới có kế hoạch |
| Tài chính hoặc kiểm soát tồn liên quan | Rà soát tác động sổ và COD theo bằng chứng, nếu có | Tự coi điều chỉnh số kiện là tiền đã thu hoặc đã hoàn |
| Nhóm quản trị hệ thống | Khắc phục lỗi đếm quét và ánh xạ STAGED theo yêu cầu được duyệt | Sửa trực tiếp dữ liệu để xóa dấu vết sự cố |

Bảng này là phân công của tình huống. Trong doanh nghiệp thực, một người có thể giữ nhiều vai trò nhưng phải bảo đảm các bước phê duyệt và kiểm soát độc lập theo chính sách được áp dụng.

### 13.2. Không đóng hồ sơ chỉ vì trạng thái hết đỏ

Tại 09:45, phần xác minh phạm vi đợt đầu đã có kết quả nhưng K08 chưa được xử lý xong về vận hành. Hồ sơ có thể chuyển sang bước “theo dõi thực hiện” thay vì đóng toàn bộ.

Điều kiện đóng cuối cùng cần được định nghĩa rõ từ đầu. Một bộ điều kiện phù hợp cho ca này là:

- Bảng kê gốc được bảo toàn; điều chỉnh đã duyệt và truy nguyên được.
- Vị trí, bên giữ và trạng thái có hiệu lực của tất cả tám kiện đều rõ.
- K08 được bàn giao bổ sung hợp lệ hoặc có một quyết định khác được phê duyệt, chẳng hạn hủy xuất theo yêu cầu có thẩm quyền; không để trống phương án.
- Trạng thái đơn, vận đơn và báo cáo số lượng phản ánh đúng phạm vi từng kiện.
- Tác động tồn kho, sổ và COD liên quan đã được đối soát hoặc chuyển sang hồ sơ chuyên trách có người nhận và tham chiếu rõ.
- Lỗi hệ thống có đầu việc xử lý riêng và biện pháp tạm thời còn hiệu lực; không phải đợi sửa toàn bộ phần mềm mới được xác nhận tình trạng hàng.

“Đóng sai lệch bàn giao” không nhất thiết đồng nghĩa “kết thúc vận chuyển” hoặc “đã đối soát tiền toàn đơn”. Nếu các quy trình kết thúc ở thời điểm khác nhau, trạng thái của từng quy trình phải thể hiện đúng ranh giới đó.

## 14. Mẫu kết quả bàn giao cho đội vận hành

Mẫu sau tóm tắt ca chính tại 09:45; không thay thế hồ sơ bằng chứng:

> **SL-1217-01 — Kết quả đối soát đến 09:45 ngày 17/12, UTC+07:00**
>
> BK-1217-01 phiên bản 1 kê khai 8 kiện. Đối chiếu nhật ký cho thấy 8 bản ghi HANDOVER_SCAN chỉ bao phủ 7 mã kiện, do K04 có hai lượt quét. EV-209 của K08 là STAGED phát sinh lúc 08:54, nhận lúc 09:12, không phải bằng chứng bàn giao.
>
> Hai bên xác nhận lúc 09:35: đợt đầu của CX-1217-01 thực nhận K01–K07. DC-1217-01 được duyệt lúc 09:40, giữ nguyên bảng kê gốc và xác lập phạm vi thực nhận 7 kiện. K08 chưa bàn giao, đang được kho kiểm soát tại vị trí đã ghi nhận; chưa có đợt bổ sung.
>
> DH-01, DH-02, DH-03 xuất đủ theo phạm vi kho. DH-04/VD-04 xuất một phần 1/2 kiện. COD gắn với hàng đã bàn giao là 1.150.000 đồng; 350.000 đồng gắn với K08 chưa bàn giao. Chưa có lần giao tới người nhận, thực thu COD 0 đồng, nộp về 0 đồng.
>
> Trưởng ca kho tiếp tục kiểm soát K08; điều phối chuẩn bị phương án bổ sung theo quyền. Chỉ xác nhận bàn giao mới khi đủ điều kiện và có chứng từ liên kết. Đầu việc lỗi đếm quét và ánh xạ STAGED được theo dõi riêng; không xóa nhật ký hoặc sửa giờ bàn giao cũ.

Điểm cốt lõi của bài không phải “thiếu một thì giao bù một”. Một cách xử lý đúng phải giải thích được đồng thời tám kiện đã kê khai, bảy kiện thực nhận, một kiện còn tại kho, chữ ký ban đầu, các sự kiện đến muộn và nghĩa vụ COD chưa trở thành tiền thu. Khi từng kết luận đều có phạm vi, thời điểm và bằng chứng, việc xử lý tiếp mới không tạo thêm một sai lệch mới.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Vì sao không chấp nhận | Cách thay thế |
|---|---|---|
| Xóa K08 khỏi bảng kê gốc rồi in lại | Làm mất nội dung đã ký và dấu vết sai lệch | Giữ phiên bản gốc, dùng điều chỉnh có liên kết |
| Cho K08 đi chuyến sau nhưng ghi giờ chuyến đầu | Làm sai trách nhiệm giữ hàng và tiến độ | Ghi đợt bổ sung với thời gian bàn giao thật |
| Tạo mã kiện hoặc vận đơn khác cho dễ quét | Có thể nhân đôi hàng, nghĩa vụ vận chuyển hoặc COD | Giữ định danh, xử lý xung đột theo cơ chế được duyệt |
| Coi tám tiếng bíp là tám kiện | Không phát hiện quét trùng và thiếu mã | So tập mã duy nhất, kiểm loại sự kiện và phạm vi |
| Ghi K08 là hàng hoàn về kho | Chưa có bằng chứng đã bàn giao rồi trả lại | Ghi chưa bàn giao hoặc đang xác minh theo bằng chứng |
| Gán mọi lỗi cho người ký bảng kê | Chưa phân biệt lỗi kiểm đếm, quy trình, thiết bị và hiển thị | Kết luận sự kiện trước, xác định nguyên nhân và trách nhiệm theo thẩm quyền |
| Đẩy 1.150.000 vào tiền COD đã thu | Nhầm nghĩa vụ dự kiến với tiền thật | Tách phải thu, thực thu, kê khai và nộp về |
| Đóng DH-04 vì K07 đã rời kho | Che giấu K08 chưa được phục vụ | Tổng hợp đa kiện theo điều kiện đủ của đơn hoặc vận đơn |

## Bài thực hành

Bốn bài dưới đây độc lập: mỗi bài chỉ áp dụng dữ kiện được nêu trong chính bài đó và các quy tắc ca chính được dẫn rõ. Không cộng kết quả của bài này sang bài khác hoặc vào báo cáo 09:45.

### Bài 1. Phân biệt quét lại với bản ghi gửi lại

**Đầu vào:** BK-1217-01 kê khai K01–K08. Nhật ký bàn giao có EV-201/K01, EV-202/K02, EV-203/K03, EV-204/K04, một bản gửi lại đúng EV-204/K04, EV-206/K05, EV-207/K06 và EV-208/K07. Đây là nhánh thay thế EV-205 của ca chính; không có quét K08. Chưa có xác nhận thực nhận hai bên trong dữ liệu bài này.

**Yêu cầu:** Lập bảng bốn chỉ tiêu: số lần tiếp nhận, số event_id nghiệp vụ duy nhất, số mã kiện quét duy nhất và tập kiện thiếu quét. Nêu chỉ tiêu nào không được tăng khi EV-204 được gửi lại và liệu đủ căn cứ chốt thực nhận 8 hay chưa.

### Bài 2. Hai bên chưa thống nhất phạm vi thực nhận

**Đầu vào:** Lúc 09:35, VC-A chưa xác nhận chỉ nhận 7 kiện và cho rằng bản giấy 8 kiện vẫn đúng. Kho kiểm thấy K08 tại STG-A03, chưa xác minh toàn bộ diễn biến trước đó. Theo quy tắc tình huống, điều chỉnh cần xác nhận hai bên có thẩm quyền; chưa có DC được duyệt.

**Yêu cầu:** Viết quyết định 4–6 câu gồm trạng thái hồ sơ, bên đang kiểm soát K08, việc được phép chuẩn bị, điểm chặn xuất mới và đầu mối giải quyết tranh chấp. Giải thích vì sao chưa được tự điều chỉnh thực nhận về 7 để đưa K08 đi chuyến khác.

### Bài 3. K07 đã giao nhưng bảng kê COD có dòng lặp

**Đầu vào:** Trong một ca sau độc lập, bằng chứng giao hàng xác nhận chỉ K07 đã giao; người nhận trả 550.000 đồng đúng một lần, mã giao dịch TH-07. Bảng kê COD gửi hai dòng cùng TH-07, mỗi dòng 550.000 đồng. K08 chưa bàn giao, nghĩa vụ phân bổ đã duyệt là 350.000 đồng. Chưa có bằng chứng nộp tiền về.

**Yêu cầu:** Lập bảng gồm tổng tiền thô trên hai dòng, tiền thực thu được chứng minh, phần chênh cần đối soát, nghĩa vụ K08 và tình trạng nộp về. Nêu cách xử lý dòng lặp và trạng thái tổng hợp DH-04/VD-04; không tự bù tiền cho K08.

### Bài 4. Thiết kế phương án ngoại lệ khi thiếu chức năng điều chỉnh

**Đầu vào:** Kho chỉ có nút mở lại toàn bộ bảng kê, không có phụ lục điện tử. K08 vẫn được kho kiểm soát; hai bên đã xác nhận K01–K07 thực nhận, nhưng chưa có hồ sơ điều chỉnh được duyệt theo phương án thay thế. Quy tắc giữ bản gốc, đúng quyền và không xuất trùng vẫn có hiệu lực. Nhân viên đề xuất dùng tài khoản quản trị sửa nhanh cho kịp ca; phương án bổ sung có thể phải quét lúc mất mạng.

**Yêu cầu:** Thiết kế quy trình ngoại lệ 5–7 bước, ghi rõ ai duyệt, định danh/liên kết chứng từ, điều kiện giải phóng K08 và việc đối soát sau đó. Viết 3 tiêu chí Given–When–Then cho thiếu phê duyệt, xác nhận đồng thời và gửi lại sau mất mạng. Phân biệt kế hoạch bổ sung với bàn giao đã có hiệu lực.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

1. **Bài 1:** Số lần tiếp nhận = 8; event_id nghiệp vụ duy nhất = 7; mã kiện quét duy nhất = 7; thiếu quét = {K08}. Bản gửi lại EV-204 không tăng số sự kiện nghiệp vụ, kiện, chuyển giao hay nghĩa vụ COD; chỉ có thể tăng bộ đếm tiếp nhận kỹ thuật. Không đủ căn cứ chốt thực nhận 8: còn thiếu K08 và chưa có xác nhận thực nhận hai bên. Số quét duy nhất cũng không tự thay thế số thực nhận có hiệu lực.
2. **Bài 2:** Hồ sơ giữ chờ xác minh/tranh chấp, không tự kết luận bên gây lỗi. Kho tiếp tục kiểm soát K08 và giữ bằng chứng hiện trường cùng chứng từ đã ký. Trưởng ca phân công người đối soát làm việc với đại diện VC-A có thẩm quyền để làm rõ diễn biến và phạm vi. Có thể chuẩn bị lịch/phương án bổ sung nhưng chưa xác nhận xuất mới khi xung đột phạm vi cũ chưa được giải quyết hoặc chưa có phương án ngoại lệ được duyệt rõ ràng. Không được đơn phương sửa thực nhận về 7 vì kết quả kiểm tại một thời điểm chưa đủ thay thế toàn bộ diễn biến và xác nhận có chữ ký của bên kia.
3. **Bài 3:** Tổng thô trên bảng kê = 1.100.000 đồng; thực thu có bằng chứng = 550.000 đồng; chênh bảng kê so với thực thu = 550.000 đồng cần đối soát dòng lặp, chưa phải một khoản thiếu quỹ được kết luận. K08 còn nghĩa vụ 350.000 đồng chưa thực hiện. Nộp về: chưa được xác minh, không được coi 550.000 đã nộp chỉ vì đã thu. Giữ bản kê thô, đánh dấu cùng TH-07 và đối chiếu giao dịch trước khi chấp nhận một khoản vào kỳ đối soát; không ghi 1.100.000 rồi bù K08. DH-04/VD-04 chưa hoàn tất giao đủ hai kiện vì bằng chứng chỉ bao phủ K07.
4. **Bài 4:** Quy trình 6 bước: (1) trưởng ca kiểm soát K08, giữ bảng kê gốc và mở/phân công hồ sơ; (2) người đối soát tập hợp kiểm đếm, nhật ký và xác nhận có thẩm quyền hai bên; (3) lập biên bản ngoại lệ có mã riêng, tham chiếu BK/CX/SL, phạm vi K08, thực nhận K01–K07, thời gian và danh tính; (4) người có thẩm quyền theo quy trình kho và đại diện bên nhận phê duyệt/xác nhận phần thuộc quyền, nêu rõ phương án tạm thay chức năng thiếu và điểm được phép xuất tiếp; (5) chỉ khi giải phóng xung đột và kiểm đủ điều kiện mới tạo chứng từ bổ sung liên kết, bàn giao thật theo phương án trực tuyến hoặc dự phòng được duyệt; (6) phân công cập nhật chính thức, đối soát hàng/chứng từ/trạng thái khi có kết nối và rà soát tác động tồn/COD nếu có. Không dùng tài khoản quản trị để bỏ kiểm soát; biên bản ngoài hệ thống không tự cấp quyền xuất.
   - **Given** chưa có phê duyệt phương án điều chỉnh thay thế, **When** yêu cầu xác nhận K08 xuất bổ sung, **Then** bị chặn/chuyển chờ xác minh và không phát sinh chuyển giao mới, vì phạm vi đợt đầu chưa được giải phóng hợp lệ.
   - **Given** đủ điều kiện và hai thiết bị cùng xác nhận K08 trên cùng chặng, **When** tiếp nhận hai thao tác, **Then** chỉ một chuyển giao có hiệu lực, thao tác còn lại nhận kết quả đã xử lý/xung đột và số kiện không tăng hai lần.
   - **Given** thao tác đã được tiếp nhận có hiệu lực nhưng thiết bị chưa nhận phản hồi, **When** gửi lại đúng bản ghi sau mất mạng, **Then** trả kết quả đã xử lý, không xuất/thu tiền lần nữa và giữ dấu vết; nếu mới lưu cục bộ thì chỉ hiển thị chờ xác nhận. Có lịch bổ sung chưa phải đã bàn giao.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chữ ký tổng 8 kiện trên bảng kê không đủ để tự khẳng định riêng K08 đã được VC-A nhận trong ca này?
2. Quét lại cùng kiện với event_id khác và gửi lại cùng event_id cần hai lớp kiểm tra nào? Vì sao chỉ một lớp là chưa đủ?
3. Khi nào DH-04/VD-04 được tổng hợp là xuất đủ? Điều đó có đồng nghĩa giao đủ hoặc thu đủ COD không?
4. Sự kiện STAGED tới sau giờ xe rời kho có được ưu tiên làm trạng thái hiện hành chỉ vì được nhận sau cùng không?
5. Vì sao báo cáo phải giữ cả số kê khai 8 và thực nhận sau điều chỉnh 7 thay vì đổi mọi màn hình về 7?
6. Đóng sai lệch bàn giao khác gì kết thúc vận chuyển và hoàn tất đối soát COD?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. **Câu 1:** Chữ ký đang xác nhận tổng lượng có dấu hiệu sai lệch, trong khi quét chỉ bao phủ K01–K07 và kho kiểm thấy K08. Cần đối chiếu phạm vi từng kiện, thời điểm và xác nhận hai bên có thẩm quyền; không bỏ qua chữ ký nhưng cũng không dùng nó để phủ nhận mọi bằng chứng khác.
2. **Câu 2:** Cùng event_id phải không lặp tác động của một bản ghi gửi lại. Khác event_id vẫn phải kiểm tra cùng kiện, chặng và phạm vi chuyển giao để hai thao tác không tạo hai lần nhận. Chỉ chống trùng mã sự kiện sẽ bỏ lọt ca EV-204/EV-205; chỉ nhìn mã kiện trên toàn vòng đời lại có thể cấm nhầm các chặng hợp lệ sau này.
3. **Câu 3:** Cần cả K07 và K08 có bằng chứng bàn giao có hiệu lực trong phạm vi xuất kho cần hoàn tất, kể cả các đợt hợp lệ khác nhau. Giao tới người nhận và thu COD là các bước có bằng chứng riêng, nên xuất đủ không cho phép tự đóng hai bước đó.
4. **Câu 4:** Không. Thời gian tiếp nhận chỉ là một thuộc tính; ý nghĩa STAGED vẫn là chờ xuất. Phải xét loại sự kiện, thời gian phát sinh, nguồn, chặng và trạng thái có hiệu lực để sự kiện cũ không đẩy sai hoặc kéo lùi vòng đời.
5. **Câu 5:** Số 8 giải thích nội dung bản gốc đã ký; số 7 giải thích trách nhiệm thực nhận đã được duyệt. Giữ chênh lệch cùng DC/SL cho phép truy nguyên sai lệch, trong khi ghi đè toàn bộ về 7 làm mất căn cứ hiểu bản giấy và quy trình phê duyệt.
6. **Câu 6:** Sai lệch bàn giao kết thúc khi chứng từ, phạm vi trách nhiệm và phương án kiện còn lại được xử lý theo điều kiện đóng. Vận chuyển còn phụ thuộc các chặng/giao nhận sau đó; COD còn cần bằng chứng thu, kê khai và nộp/đối soát tiền. Các quy trình có thể kết thúc khác thời điểm nên không dùng một nhãn đóng chung để thay tất cả.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu đủ tám mã kiện kê khai với mã quét duy nhất; chỉ rõ K04 quét lại và K08 thiếu quét bàn giao.
- [ ] Giữ riêng số lần tiếp nhận, số event_id duy nhất, số kiện và số chuyển giao có hiệu lực; gửi lại không tăng tác động nghiệp vụ.
- [ ] Xác định bên giữ, vị trí, thời điểm và bằng chứng của K08; không dùng ảnh hiện tại để suy đoán toàn bộ lịch sử.
- [ ] Bảo toàn BK-1217-01 phiên bản 1 và chữ ký; truy cập được liên kết SL-1217-01/DC-1217-01 cùng danh tính và giờ duyệt.
- [ ] Khi chưa có xác nhận hai bên, hồ sơ hiển thị chờ xác minh và K08 không bị coi là đã giải phóng cho đợt bổ sung.
- [ ] Tại 09:45 hiển thị K01–K07 đã bàn giao, K08 còn kho và DH-04/VD-04 xuất một phần 1/2 kiện.
- [ ] Sự kiện STAGED muộn không tạo xuất kho; sự kiện cũ sau bàn giao hợp lệ không kéo lùi trạng thái và vẫn được giữ để truy vết.
- [ ] Kiểm tra quyền sửa/duyệt: tài khoản kiểm đếm không sửa bản đã ký; mọi hiệu chỉnh có trước/sau, lý do, người duyệt và tham chiếu.
- [ ] Đợt bổ sung có chứng từ riêng liên kết hồ sơ gốc, kiểm tra xung đột, xác nhận bên nhận và thời gian bàn giao thật.
- [ ] Kiểm thử hai thiết bị cùng xác nhận và gửi lại sau mất mạng: chỉ một chuyển giao hiệu lực; giao diện tách lưu cục bộ, chờ xử lý và đã xác nhận.
- [ ] Báo cáo tách 1.150.000 đồng COD gắn hàng đã bàn giao, 350.000 đồng chưa bàn giao và thực thu 0 ở ca chính; không gán POD của K07 cho K08.
- [ ] Điều kiện đóng hồ sơ có người theo dõi K08, đầu việc lỗi hệ thống và đối soát tồn/COD liên quan; ảnh chứng từ chỉ được chia sẻ trong phạm vi cần thiết, che dữ liệu người nhận không liên quan.

## Tài liệu tham khảo

Các chuẩn dưới đây dùng để tra cứu mô hình sự kiện, từ vựng nghiệp vụ và trao đổi chứng từ. Chúng không tự quy định quyền sửa bảng kê, điều kiện xe rời kho hoặc chính sách COD của tình huống; các phần đó phải được doanh nghiệp phê duyệt riêng.

1. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/)
   Tra cứu mô hình sự kiện truy xuất, thời điểm xảy ra/ghi nhận, địa điểm và ngữ cảnh nghiệp vụ để thiết kế nhật ký kiểm chứng hành trình kiện.
2. [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/)
   Tra cứu từ vựng chuẩn về bước nghiệp vụ và trạng thái, làm cơ sở phân biệt đưa vào khu chờ xuất, xuất và nhận; không dùng một loại sự kiện thay cho mọi chuyển trạng thái.
3. [UNECE — UN/EDIFACT, thông điệp DESADV và RECADV](https://unece.org)
   Tìm bộ đặc tả UN/EDIFACT và các thông điệp thông báo gửi hàng/nhận hàng để tham khảo cách tách hàng kê khai gửi với kết quả thực nhận, tham chiếu chứng từ và sai lệch.
