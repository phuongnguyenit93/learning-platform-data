# Quản lý dịch vụ khám, xét nghiệm, hình ảnh và cấp phát theo nhóm

> **Trọng tâm bài học:** Phân nhóm dịch vụ để định tuyến yêu cầu đến đúng đơn vị, đúng đầu ra và đúng điều kiện vận hành, đồng thời liên kết được với lịch, lượt khám và viện phí. **Nguyên tắc cốt lõi:** Nhóm chỉ là một trục phân loại; phiên bản danh mục, chỉ định, kết quả/cấp phát và phần tiền từng bên chịu phải có định danh, trạng thái và dấu vết riêng.

## Mục tiêu học tập

- Phân biệt nhóm dịch vụ, mã dịch vụ, mặt hàng cấp phát, hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và dòng viện phí.
- Thiết kế thuộc tính dùng chung và cấu hình riêng cho bốn nhóm khám, xét nghiệm, hình ảnh và cấp phát.
- Xác định quy tắc hiệu lực, chọn giá và giữ phiên bản lịch sử khi thay đổi danh mục.
- Tính và đối chiếu tổng phí, phần bảo hiểm dự kiến, phần người bệnh chịu và khoản hoàn bằng dữ liệu giả lập.
- Kiểm chứng đặt trùng lịch, gộp hồ sơ, hủy dịch vụ đã thu và điều chỉnh kết quả theo đúng quyền truy cập, có lưu vết.

## 1. Bối cảnh và ranh giới của bài học

Danh mục dịch vụ là nền dùng chung để cơ sở y tế biết có thể tiếp nhận yêu cầu nào, đơn vị nào thực hiện, điều kiện vận hành nào phải được kiểm tra và khoản phí nào cần được xác định. Một danh mục tốt giúp quầy tiếp nhận, bộ phận thực hiện, kho cấp phát, thu ngân và bộ phận đối chiếu bảo hiểm cùng hiểu một dịch vụ theo cùng một cách.

Trong phạm vi **BUSINESS_DOMAIN_HEALTHCARE**, bài này tập trung vào cách phân nhóm và quản lý dịch vụ từ đặt lịch đến thực hiện, trả kết quả, cấp phát và đối chiếu viện phí. Kiến thức BA cơ bản đã có trong module **BUSINESS_ANALYSIS**; ở đây chỉ áp dụng vào đối tượng, quy tắc và ngoại lệ của vận hành cơ sở y tế.

Bài không hướng dẫn chẩn đoán, lựa chọn dịch vụ cho bệnh cụ thể, kỹ thuật xét nghiệm, kỹ thuật chụp, kê đơn, liều dùng hoặc điều trị. Mọi mã, tên dịch vụ, giá và quy tắc quyền lợi dưới đây đều là **dữ liệu giả lập phục vụ phân tích hệ thống**, không phải danh mục hay chính sách thanh toán thực tế. Những điều kiện chuyên môn cần có trong sản phẩm phải được đơn vị có thẩm quyền cung cấp; BA không tự suy ra từ tên nhóm.

## 2. Nhìn đúng các đối tượng trước khi phân nhóm

### 2.1. Danh mục không phải là giao dịch

Một mã dịch vụ là định nghĩa có thể được sử dụng nhiều lần. Một chỉ định là yêu cầu thực hiện cụ thể cho một người bệnh trong một ngữ cảnh cụ thể. Kết quả, cấp phát và thu tiền phát sinh từ yêu cầu đó chứ không phát sinh trực tiếp từ tên nhóm.

| Đối tượng | Câu hỏi nó trả lời | Ví dụ giả lập | Không được đồng nhất với |
|---|---|---|---|
| Hồ sơ người bệnh | Đây là ai trong hệ thống? | `NB-1001` | Lịch hẹn hoặc một lần đến khám |
| Lịch hẹn | Ai dự kiến đến vào khung nào, dùng nguồn lực nào? | `LH-2001` | Lượt khám đã tiếp nhận |
| Lượt khám | Lần tiếp nhận cụ thể đang quản lý là lần nào? | `LK-3001` | Toàn bộ hồ sơ của người bệnh |
| Nhóm dịch vụ | Dịch vụ thuộc loại vận hành nào? | `NH-XN` | Một chỉ định hoặc một khoản thu |
| Dịch vụ trong danh mục | Cơ sở cho phép yêu cầu việc gì? | `XN-001` | Kết quả của một lần thực hiện |
| Chỉ định dịch vụ | Ai yêu cầu dịch vụ gì, cho lượt nào? | `CD-4001` | Lịch hẹn hoặc kết quả |
| Hồ sơ thực hiện/kết quả | Đơn vị đã xử lý yêu cầu nào, phiên bản nào được công bố? | `KQ-5001` | Định nghĩa trong danh mục |
| Yêu cầu và giao dịch cấp phát | Đã yêu cầu, xuất, hoàn bao nhiêu mặt hàng? | `YC-6001`, `XP-6001` | Chỉ tên dịch vụ cấp phát |
| Dòng viện phí | Khoản tiền nào được ghi nhận, bên nào chịu? | `VP-7001` | Chỉ định hoặc trạng thái hoàn thành |

Một lịch hẹn có thể chưa tạo lượt khám. Một lượt khám có thể có nhiều chỉ định ở nhiều nhóm. Một chỉ định có thể chưa có kết quả; một kết quả có thể có nhiều phiên bản. Việc gộp hồ sơ người bệnh không làm các đối tượng đó biến thành một giao dịch duy nhất.

### 2.2. Tách nhóm vận hành khỏi các trục phân loại khác

Nên giữ một **nhóm vận hành chính** để áp dụng luồng xử lý rõ ràng, đồng thời cho phép các nhãn hoặc quan hệ khác phục vụ tìm kiếm và báo cáo.

Ví dụ, `HA-001` có thể có:

- Nhóm vận hành chính: `NH-HA`.
- Đơn vị thực hiện: `DV-HA-A`.
- Cơ sở được phép cung cấp: `CS-A`.
- Nhãn tìm kiếm: `Hẹn trước`, `Có kết quả đính kèm`.
- Một hay nhiều cấu hình giá và quyền lợi theo thời gian.

Không tạo một nhóm hỗn hợp như “Hình ảnh giá 200.000 có bảo hiểm tại cơ sở A”. Giá, quyền lợi và địa điểm là các trục có thể thay đổi độc lập. Nếu nhét chúng vào cây nhóm, mỗi lần đổi giá hoặc mở thêm cơ sở sẽ phải tạo lại nhiều nhánh và dễ làm sai báo cáo lịch sử.

## 3. Thiết kế cấu trúc nhóm dịch vụ

### 3.1. Bốn nhóm vận hành chính

| Mã nhóm giả lập | Nhóm | Trọng tâm quản lý | Đầu ra vận hành cần theo dõi |
|---|---|---|---|
| `NH-KH` | Khám | Đặt lịch, tiếp nhận, hàng đợi và đơn vị phụ trách | Ghi nhận hoàn thành bước khám hoặc hồ sơ đầu ra được phê duyệt |
| `NH-XN` | Xét nghiệm | Tiếp nhận chỉ định, chuyển đến bộ phận thực hiện và theo dõi kết quả | Trạng thái thực hiện và phiên bản kết quả được công bố |
| `NH-HA` | Hình ảnh | Khung thực hiện, nguồn lực, tiếp nhận yêu cầu và trả kết quả | Hồ sơ kết quả, liên kết tệp và phiên bản công bố |
| `NH-CP` | Cấp phát | Tiếp nhận yêu cầu được phép cấp, xuất kho, giao nhận, hoàn trả | Giao dịch xuất/hoàn và xác nhận cấp phát |

Bảng chỉ nói về nghiệp vụ quản lý. Nó không xác định người bệnh nào cần một dịch vụ hoặc cách tiến hành dịch vụ đó.

Nhóm cấp phát cần đặc biệt rõ ràng: **dịch vụ xử lý cấp phát** và **mặt hàng được cấp phát** là hai loại đối tượng khác nhau. `CP-001` có thể đại diện cho bước xử lý yêu cầu, nhưng không thay thế mã mặt hàng, đơn vị tính, tồn kho hoặc dòng viện phí của mặt hàng. Không tự cộng một khoản phí cấp phát chỉ vì nhóm có tên “Cấp phát”. Nếu cơ sở có khoản phí xử lý riêng, khoản đó phải có định nghĩa và quy tắc thu được phê duyệt riêng.

### 3.2. Cây nhóm phục vụ vận hành, không thay thế quyền truy cập

Một cấu trúc đơn giản có thể là:

```text
Danh mục dịch vụ
├── NH-KH: Khám
│   └── KH-001: Dịch vụ khám giả lập A
├── NH-XN: Xét nghiệm
│   ├── XN-001: Dịch vụ xét nghiệm giả lập A
│   └── XN-002: Dịch vụ xét nghiệm giả lập B
├── NH-HA: Hình ảnh
│   └── HA-001: Dịch vụ hình ảnh giả lập A
└── NH-CP: Cấp phát
    └── CP-001: Xử lý yêu cầu cấp phát giả lập
```

Chỉ thêm nhóm con khi có lý do vận hành hoặc báo cáo đủ rõ. Không tạo các nhánh sâu chỉ để mô phỏng sơ đồ tổ chức. Một dịch vụ có thể được nhiều đơn vị thực hiện, nên quan hệ dịch vụ với đơn vị thường không được biểu diễn đầy đủ bằng một vị trí trong cây.

Nếu dùng cây, phải có quy tắc chống vòng lặp, xác định các nút cho phép gán dịch vụ và xử lý khi nhóm cha bị ngừng dùng. Một quy tắc dễ kiểm soát là chỉ gán dịch vụ vào nhóm lá đã được duyệt; nhóm cha dùng để tổng hợp. Thay đổi nhóm cha không được tự làm biến mất các dịch vụ con đang có giao dịch.

### 3.3. Quy tắc nhận diện và chống trùng

- Mã dịch vụ là khóa nghiệp vụ ổn định, duy nhất trong phạm vi tổ chức đã xác định. Tên hiển thị có thể thay đổi và không phải khóa duy nhất.
- Không tái sử dụng mã đã ngừng cho một dịch vụ có ý nghĩa khác.
- Tên viết tắt, tên cũ và tên tìm kiếm nên là bí danh của cùng mã nếu thực sự cùng một dịch vụ.
- Hai dịch vụ cùng tên nhưng khác đơn vị tính, đầu ra hoặc quy trình không được tự gộp.
- Chuyển nhóm là thay đổi cần đánh giá ảnh hưởng. Nếu chuyển nhóm làm đổi bản chất từ “có kết quả” sang “có xuất kho”, chỉ sửa nhãn nhóm là không đủ; cần xác định lại dịch vụ và cách chuyển tiếp đã được duyệt.

Phát hiện trùng danh mục và phát hiện trùng hồ sơ người bệnh là hai bài toán riêng. Không dùng chức năng gộp hồ sơ để giải quyết hai mã dịch vụ bị tạo trùng.

## 4. Thuộc tính danh mục: cái gì dùng chung, cái gì tách riêng?

### 4.1. Phần dùng chung cho mọi nhóm

| Thuộc tính | Ý nghĩa nghiệp vụ | Điểm phải làm rõ |
|---|---|---|
| Mã dịch vụ và mã phiên bản | Nhận diện ổn định và cấu hình theo thời gian | Một mã không được mang hai cấu hình hiệu lực chồng nhau ngoài quy tắc đã duyệt |
| Tên, bí danh, mô tả phạm vi | Giúp tìm đúng mã | Không dùng mô tả thay cho điều kiện vận hành có cấu trúc |
| Nhóm chính | Chọn loại luồng xử lý | Phải nhất quán với đầu ra và cấu hình bắt buộc |
| Đơn vị tính | Xác định số lượng được yêu cầu và thanh toán | Không đổi từ “lần” sang “đơn vị hàng” mà vẫn coi giao dịch cũ như nhau |
| Đơn vị/cơ sở thực hiện | Nơi tiếp nhận yêu cầu | Phân biệt nơi đặt yêu cầu, nơi thực hiện và nơi thu tiền |
| Trạng thái và khoảng hiệu lực | Cho biết khi nào được dùng cho giao dịch mới | Cần quy tắc cho chỉ định đã tạo trước ngày ngừng |
| Có thể đặt lịch, yêu cầu khung/nguồn lực | Liên kết với đặt lịch | Dịch vụ hoạt động không có nghĩa là còn khung trống |
| Loại đầu ra | Hồ sơ hoàn thành, kết quả hay giao dịch cấp phát | Không buộc mọi nhóm có cùng một mẫu kết quả |
| Chính sách hủy và sửa | Các bước được phép theo trạng thái | Tách quyền hủy chỉ định, hoàn tiền và điều chỉnh kết quả |
| Thông tin kiểm soát | Người đề xuất, duyệt, thời điểm và lý do | Không chỉ lưu người sửa cuối cùng |

Có thể lưu cờ `Có tính phí` để phân biệt một bước xử lý với một khoản phải thu. Cờ đó không quyết định giá cụ thể, bên chi trả hoặc việc người bệnh đã thanh toán.

### 4.2. Phần riêng theo nhóm

| Nhóm | Cấu hình riêng cần lấy yêu cầu | Kiểm tra vận hành điển hình |
|---|---|---|
| Khám | Cho đặt hẹn hay tiếp nhận trực tiếp; nơi xếp hàng; loại nguồn lực; loại hồ sơ hoàn thành | Không đặt hai lịch chiếm cùng một nguồn lực trong cùng thời gian theo chính sách |
| Xét nghiệm | Đơn vị nhận chỉ định; mẫu hồ sơ kết quả; vai trò được công bố; quy tắc chuyển giao | Kết quả phải gắn đúng chỉ định và đúng lượt; không công bố từ bản nháp |
| Hình ảnh | Nơi thực hiện; yêu cầu đặt khung; nguồn lực; loại tệp/liên kết kết quả; quyền xem | Không cấp quyền truy cập tệp chỉ vì người dùng thấy được dòng viện phí |
| Cấp phát | Loại yêu cầu hợp lệ; kho được phép xuất; danh mục mặt hàng và đơn vị xuất; quy tắc giao nhận/hoàn | Số lượng xuất, hoàn và còn được cấp phải đối chiếu được với yêu cầu đã được phép xử lý |

Những trường dùng để theo dõi bước xử lý chuyên môn chỉ mô tả yêu cầu dữ liệu và trách nhiệm kiểm soát. Nội dung mẫu chuyên môn, tiêu chí hợp lệ của yêu cầu và người có thẩm quyền phê duyệt cần được bên có trách nhiệm xác nhận; không để BA hoặc quản trị danh mục tự đặt ra.

### 4.3. Giá, quyền lợi và kho là các lớp liên kết

Không đặt một cột “giá bảo hiểm” duy nhất trong nhóm rồi áp dụng cho tất cả dịch vụ. Cần phân biệt:

1. **Bảng giá:** dịch vụ/mặt hàng, đơn vị tính, cơ sở hoặc đối tượng áp dụng, số tiền, tiền tệ và khoảng hiệu lực.
2. **Quy tắc bên chịu phí:** phạm vi quyền lợi, điều kiện áp dụng, tỷ lệ hoặc mức giả định, giới hạn nếu có, bên bảo lãnh và phần còn lại người bệnh chịu.
3. **Dòng viện phí thực tế:** số lượng, giá được chọn, khoản điều chỉnh, số tiền phân bổ từng bên và trạng thái đối chiếu.
4. **Dữ liệu kho:** mã mặt hàng, đơn vị tồn/xuất, kho và các giao dịch xuất/hoàn; chỉ dùng khi có nghiệp vụ vật chất tương ứng.

Quyền lợi đủ điều kiện, bảo lãnh dự kiến và khoản đã được bên bảo hiểm chấp nhận là các trạng thái khác nhau. Không đánh dấu “đã được bảo hiểm thanh toán” chỉ từ việc dịch vụ có mã liên kết quyền lợi.

Nếu một gói thương mại chứa nhiều dịch vụ, phải mô hình hóa cấu phần, quy tắc chọn, phân bổ phí và hủy phần lẻ. Không dùng nhóm phân loại như một gói thu tiền, vì chuyển dịch vụ sang nhóm khác không được vô tình đổi nội dung gói đã bán.

## 5. Ví dụ danh mục và mô hình liên kết tối thiểu

### 5.1. Bộ dữ liệu giả lập

Toàn bộ ví dụ sử dụng cơ sở `CS-A`, tiền tệ VND, ngày hiệu lực từ `01/04/2030`. Số tiền chỉ dùng để kiểm chứng phép tính và luồng nghiệp vụ.

| Mã | Tên hiển thị | Nhóm | Đơn vị | Đơn vị thực hiện | Có tính phí | Giá giả lập |
|---|---|---|---|---|---|---:|
| `KH-001` | Dịch vụ khám giả lập A | `NH-KH` | lần | `DV-KH-A` | Có | 120.000 |
| `XN-001` | Dịch vụ xét nghiệm giả lập A | `NH-XN` | lần | `DV-XN-A` | Có | 80.000 |
| `XN-002` | Dịch vụ xét nghiệm giả lập B | `NH-XN` | lần | `DV-XN-A` | Có | 60.000 |
| `HA-001` | Dịch vụ hình ảnh giả lập A | `NH-HA` | lần | `DV-HA-A` | Có | 200.000 |
| `CP-001` | Xử lý yêu cầu cấp phát giả lập | `NH-CP` | yêu cầu | `DV-CP-A` | Không | Không tạo dòng thu |

Danh mục mặt hàng riêng có `MH-001`, tên “Mặt hàng cấp phát giả lập A”, đơn vị “đơn vị”, giá giả lập 10.000 VND/đơn vị. Ví dụ này không đại diện cho một thuốc thực tế. Số lượng dùng để kiểm tra kho và phí, không phải hướng dẫn sử dụng hay liều dùng.

`CP-001` điều phối yêu cầu cấp phát; khi xuất `MH-001`, dòng vật chất và dòng viện phí tham chiếu `MH-001`. Không ghi thêm một khoản thu cho `CP-001` trong bộ dữ liệu này.

### 5.2. Quan hệ dữ liệu ở mức nghiệp vụ

```text
Hồ sơ người bệnh 1 ── 0..n Lịch hẹn
Hồ sơ người bệnh 1 ── 0..n Lượt khám
Lịch hẹn 0..1 ── 0..1 Lượt khám được tạo từ lịch đó
Lượt khám 1 ── 0..n Chỉ định dịch vụ
Chỉ định n ── 1 Dịch vụ + phiên bản danh mục được áp dụng
Dịch vụ n ── 1 Nhóm vận hành chính theo thời điểm
Chỉ định 1 ── 0..n Bản ghi thực hiện/kết quả hoặc giao dịch cấp phát
Chỉ định 1 ── 0..n Dòng viện phí/điều chỉnh theo quy tắc kế toán
Dòng viện phí 1 ── n Phần phân bổ cho các bên chịu phí
```

Quan hệ lịch hẹn với lượt khám ở trên là giả định thiết kế của ví dụ: một lịch được dùng để mở tối đa một lượt; lượt tiếp nhận trực tiếp không cần lịch. Nếu cơ sở có mô hình khác, cần ghi rõ thay vì coi quan hệ này là chuẩn bắt buộc cho mọi nơi.

Một kết quả trong mô hình bài học gắn với một chỉ định. Nếu một hồ sơ kết quả tổng hợp nhiều chỉ định, hệ thống phải có quan hệ liên kết tường minh cho từng chỉ định; không nối bằng chuỗi tên hoặc nhóm chung. Với cấp phát, một yêu cầu có thể có nhiều lần xuất hoặc hoàn, mỗi lần có mã giao dịch riêng.

Thông tin quan trọng cần được giữ trên giao dịch hoặc truy xuất từ phiên bản bất biến: mã, tên tại thời điểm ghi nhận, nhóm áp dụng, đơn vị tính, giá được chọn và quy tắc phân bổ. Khi báo cáo cần phân biệt hai góc nhìn: “nhóm tại thời điểm phát sinh” và “cơ cấu nhóm hiện hành”. Không âm thầm phân loại lại số liệu quá khứ khi quản trị viên chuyển nhóm hôm nay.

## 6. Luồng sử dụng danh mục từ tiếp nhận đến kết thúc

### 6.1. Tìm và chọn dịch vụ

Khi tiếp nhận yêu cầu mới, hệ thống lọc các dịch vụ được phép dùng theo thời điểm, cơ sở, đơn vị và quyền của người thao tác. Tìm theo tên hoặc bí danh có thể trả về nhiều mã; giao diện cần hiển thị thêm nhóm, đơn vị tính và cơ sở để tránh chọn nhầm.

Dịch vụ còn hiệu lực nhưng không có khung trống vẫn có thể không đặt lịch được. Dịch vụ không nhận đặt hẹn có thể vẫn được chọn trong luồng được phép khác. Hai khái niệm **có trong danh mục** và **sẵn sàng cung cấp tại thời điểm yêu cầu** phải được tách ra.

### 6.2. Tạo chỉ định và chuyển đến đơn vị thực hiện

Khi một vai trò được phép tạo yêu cầu:

1. Xác định hồ sơ người bệnh và lượt khám đúng.
2. Chọn dịch vụ và phiên bản đủ điều kiện tại mốc thời gian đã quy định.
3. Kiểm tra cơ sở, đơn vị nhận, quyền thao tác và các trường vận hành bắt buộc.
4. Ghi chỉ định có mã duy nhất; lưu người yêu cầu và thời điểm.
5. Gửi đến hàng đợi hoặc phân hệ phù hợp với nhóm.
6. Xác định dòng phí dự kiến hoặc chính thức theo chính sách, không tự coi đây là khoản đã thu.

Mốc chọn phiên bản danh mục và mốc chọn giá có thể khác nhau. Ví dụ, cơ sở chọn cấu hình theo lúc tạo chỉ định nhưng chốt giá theo lúc tiếp nhận dịch vụ. Nếu dùng cách đó, cần hiển thị khả năng thay đổi giá và quy tắc cho chỉ định chuyển tiếp; không để việc chọn mốc xảy ra ngầm.

### 6.3. Theo dõi các trạng thái độc lập

| Trục trạng thái | Ví dụ trạng thái giả lập | Không được suy ra trực tiếp |
|---|---|---|
| Danh mục | Nháp, Chờ duyệt, Có hiệu lực, Ngừng nhận mới | Giao dịch cũ đã hủy |
| Chỉ định/thực hiện | Mới tạo, Đã tiếp nhận, Đang xử lý, Hoàn thành, Đã hủy | Đã thanh toán hoặc có kết quả được công bố |
| Kết quả | Nháp, Đã kiểm soát, Đã công bố, Có phiên bản điều chỉnh | Đã thu tiền hoặc hồ sơ người bệnh đã hợp nhất |
| Cấp phát | Chưa xuất, Xuất một phần, Đã xuất đủ, Có hoàn trả | Người bệnh đã chịu toàn bộ chi phí |
| Tài chính | Chưa ghi phí, Đã ghi phí, Thu một phần, Đã thu, Đang hoàn, Đã hoàn | Dịch vụ đã thực hiện xong |
| Quyền lợi | Chưa kiểm tra, Dự kiến, Chờ đối chiếu, Chấp nhận, Từ chối/điều chỉnh | Tiền đã về tài khoản cơ sở |

Đây là các trục mô tả, không phải một chuỗi trạng thái chung áp dụng nguyên xi cho mọi nhóm. Mỗi chuyển trạng thái cần điều kiện, người được phép thực hiện và sự kiện được lưu. Chẳng hạn “Hoàn thành” của cấp phát phải dựa trên giao nhận hợp lệ; không lấy việc đã in phiếu thu làm bằng chứng đã giao hàng.

## 7. Quản lý hiệu lực và thay đổi danh mục

### 7.1. Vòng đời của một cấu hình

Một luồng kiểm soát phù hợp cho ví dụ là:

```mermaid
flowchart LR
    D["Nháp"] --> P["Chờ duyệt"]
    P -->|Không đạt| R["Trả lại để sửa"]
    R --> D
    P -->|Đạt điều kiện duyệt| A["Được duyệt, chờ hiệu lực"]
    A -->|Đến mốc áp dụng| E["Có hiệu lực"]
    E -->|Quyết định ngừng có hiệu lực| S["Ngừng nhận mới"]
```

Bản nháp không xuất hiện trong màn hình tạo chỉ định thật. Người đề xuất thay đổi không tự duyệt thay đổi của mình nếu cơ sở áp dụng phân tách trách nhiệm. Ngừng nhận mới chặn yêu cầu mới từ mốc hiệu lực, nhưng vẫn cho phép người có quyền xem và xử lý giao dịch cũ theo chính sách chuyển tiếp.

Mỗi đề nghị thay đổi cần nêu loại thay đổi: sửa lỗi hiển thị, đổi nơi thực hiện, đổi nhóm, thay đầu ra, đổi giá hay đổi quyền lợi. Không gom mọi loại thành một thao tác “sửa dịch vụ” không có đánh giá ảnh hưởng.

### 7.2. Ví dụ đổi giá không sửa số tiền cũ

Giả sử `XN-001` có hai phiên bản giá không chồng lấn:

| Mã giá | Khoảng áp dụng theo giả định | Giá |
|---|---|---:|
| `G-XN001-V1` | Từ 01/04/2030 đến trước 01/05/2030 | 80.000 |
| `G-XN001-V2` | Từ 01/05/2030 trở đi | 90.000 |

Trong tình huống này, **giá được chốt khi tạo chỉ định**. Chỉ định tạo ngày 30/04/2030 giữ giá 80.000 VND kể cả khi thu vào ngày 02/05/2030. Chỉ định mới tạo ngày 02/05/2030 dùng giá 90.000 VND. Nếu cơ sở muốn áp dụng chính sách khác, cần yêu cầu thay đổi rõ ràng và xử lý các chỉ định đã tồn tại; không chạy cập nhật hàng loạt chỉ để bảng giá hiện hành trông đồng nhất.

Đối với đổi nhóm, cần kiểm tra các mẫu kết quả, hàng đợi, quyền truy cập, báo cáo, giao dịch chưa hoàn thành và các cấu hình giá liên quan. Nếu không có cách chuyển tiếp an toàn, có thể ngừng nhận mới mã cũ và tạo mã mới theo quyết định đã duyệt; lịch sử cũ vẫn được giữ.

## 8. Quyền truy cập và lưu vết

Nhìn thấy một mã dịch vụ không đồng nghĩa được xem nội dung kết quả hoặc được hoàn tiền. Quyền cần kết hợp **vai trò + cơ sở/đơn vị + đối tượng + hành động + trạng thái**, thay vì chỉ cấp theo nhóm.

| Vai trò giả lập | Quyền phù hợp trong bài toán | Giới hạn quan trọng |
|---|---|---|
| Quản trị danh mục | Tạo bản nháp, đề xuất nhóm và cấu hình | Không mặc nhiên xem kết quả cá nhân, duyệt quyền lợi hoặc tự duyệt thay đổi của mình |
| Người duyệt danh mục | Duyệt hoặc trả lại thay đổi trong phạm vi được giao | Không dùng quyền danh mục để sửa khoản thu đã hạch toán |
| Tiếp nhận | Tìm dịch vụ, tạo lịch/lượt theo quyền | Không sửa nội dung kết quả; chỉ thấy dữ liệu cần cho tiếp nhận |
| Người được phép tạo chỉ định | Tạo hoặc yêu cầu hủy chỉ định theo trạng thái | Không mặc nhiên được duyệt hoàn tiền hoặc điều chỉnh giá |
| Bộ phận thực hiện | Tiếp nhận, ghi nhận xử lý, lập hồ sơ đầu ra trong phạm vi được phân công | Không truy cập mọi kết quả của mọi người bệnh |
| Người kiểm soát/công bố kết quả | Công bố hoặc lập phiên bản điều chỉnh theo phân quyền | Không xóa dấu vết phiên bản đã công bố |
| Bộ phận cấp phát | Xử lý yêu cầu, ghi xuất/hoàn tại kho được phép | Không tự đổi yêu cầu nguồn hoặc sửa quy tắc quyền lợi |
| Thu ngân | Thu, ghi nhận yêu cầu hoàn trong phạm vi được phép | Không sửa nội dung kết quả hay tự xác nhận bảo hiểm chấp nhận |
| Đối chiếu quyền lợi | Xem phần dữ liệu cần đối chiếu, ghi nhận phân bổ và phản hồi | Không dùng quyền tài chính để thay nội dung chuyên môn |
| Kiểm soát/kiểm toán | Xem lịch sử và chứng từ trong phạm vi được giao | Quyền xem không tự bao gồm quyền sửa |

Nhật ký thay đổi cần có: đối tượng và mã giao dịch, hành động, giá trị trước/sau hoặc phiên bản liên quan, người thực hiện, thời điểm, lý do, người phê duyệt nếu cần và mã liên kết xuyên các phân hệ. Nhật ký không chỉ ghi “đã cập nhật thành công”. Việc xem hoặc tải hồ sơ nhạy cảm cũng cần được kiểm soát và lưu vết theo chính sách của cơ sở.

Với kết quả đã công bố, thay đổi phải tạo phiên bản có quan hệ thay thế, không ghi đè làm mất bản cũ. Với tài chính đã ghi nhận, sửa sai bằng chứng từ điều chỉnh hoặc đảo phù hợp với quy trình đã duyệt, không xóa khoản thu để giả lập rằng giao dịch chưa từng xảy ra.

## 9. Phân bổ viện phí: nhóm dịch vụ không quyết định ai trả

Giả định quyền lợi sau chỉ dùng cho ví dụ:

- `KH-001`: bên bảo hiểm dự kiến chịu 50%, người bệnh chịu 50%.
- `XN-001`: bên bảo hiểm dự kiến chịu 75%, người bệnh chịu 25%.
- `HA-001`: người bệnh tự chịu 100%.
- `MH-001`: người bệnh tự chịu 100%.
- Chưa có giảm giá, không có bên bảo lãnh thứ ba, chưa xét khoản thu hoặc hoàn.

Một lượt có một `KH-001`, một `XN-001`, một `HA-001` và hai đơn vị `MH-001`:

| Dòng | Thành tiền | Bảo hiểm dự kiến | Người bệnh chịu |
|---|---:|---:|---:|
| `KH-001` | 120.000 | 60.000 | 60.000 |
| `XN-001` | 80.000 | 60.000 | 20.000 |
| `HA-001` | 200.000 | 0 | 200.000 |
| `MH-001` × 2 | 20.000 | 0 | 20.000 |
| **Tổng** | **420.000** | **120.000** | **300.000** |

Hai đơn vị mặt hàng ở đây chỉ là số lượng giao dịch giả lập. `CP-001` không tạo thêm khoản thu.

Trong mô hình đơn giản này:

```text
Thành tiền sau điều chỉnh = phần bảo hiểm + phần người bệnh + phần bên khác
Số người bệnh còn phải trả = nghĩa vụ người bệnh − tiền đã thu thuần của người bệnh
Tiền đã thu thuần = tiền đã thu − tiền đã hoàn
```

Nếu kết quả số còn phải trả âm, phải hiển thị thành khoản cần hoàn hoặc khoản có của người bệnh theo chính sách, không che bằng số 0. Mỗi dòng điều chỉnh phải làm cho các phần phân bổ vẫn đối chiếu được với tổng dòng.

Các tỷ lệ trên không được suy ra từ nhóm `NH-KH` hoặc `NH-XN`. `XN-002` không tự được hưởng quyền lợi chỉ vì cùng nhóm với `XN-001`. Khi phản hồi đối chiếu khác dự kiến, phải lưu cả phân bổ dự kiến, phân bổ được chấp nhận, phần chênh lệch và lý do. Cách xử lý chênh lệch cần được người có thẩm quyền phê duyệt, không tự chuyển khoản bị từ chối sang người bệnh mà không theo quy tắc đã thống nhất.

## 10. Bốn tình huống kiểm chứng liên phân hệ

Các tình huống dưới đây **độc lập**, không cộng dồn số tiền hoặc dữ liệu giữa các ca. Chúng kiểm tra tác động vận hành của danh mục, không dùng để ra quyết định chuyên môn.

### Tình huống A: Đặt trùng lịch của dịch vụ cùng nhóm

**Dữ kiện:** `KH-001` cần một nguồn lực `NL-KH-A`. Quy tắc giả lập là nguồn lực có sức chứa một lịch trong mỗi khoảng; thời gian bắt đầu bao gồm, thời gian kết thúc không bao gồm. Ngày 10/04/2030, lịch `LH-2001` đã giữ `NL-KH-A` từ 09:00 đến 09:20. Nhân viên tạo thêm lịch 09:10–09:30 cho nguồn lực đó. Một yêu cầu khác tạo lịch 09:20–09:40. Không có quyền vượt chỗ trong ca này.

**Cần xác định:** Quy tắc kiểm tra dựa trên mã nhóm, mã dịch vụ hay nguồn lực? Nếu hai nhân viên cùng đặt khung còn trống thì điều gì bảo đảm chỉ một người thành công?

**Tự đối chiếu:** Lịch 09:10–09:30 phải bị chặn vì chồng thời gian trên cùng nguồn lực. Lịch 09:20–09:40 không chồng theo quy ước đã nêu và có thể được tạo nếu các điều kiện khác đều đạt. Hai yêu cầu đồng thời phải được kiểm tra tại thời điểm ghi giữ chỗ, không chỉ khi tải danh sách khung trống. Không chặn tất cả dịch vụ cùng `NH-KH` trên toàn cơ sở, vì các nguồn lực độc lập có thể phục vụ đồng thời. Cũng không coi cùng nhóm là bằng chứng hai yêu cầu thực sự trùng nhau.

### Tình huống B: Gộp hồ sơ người bệnh trùng

**Dữ kiện:** Qua quy trình xác minh riêng, người có thẩm quyền đã kết luận `NB-1001` và `NB-1009` là cùng một người. `NB-1001` có `LK-3001`, chỉ định `CD-4001` dùng `XN-001` và kết quả `KQ-5001`. `NB-1009` có lịch tương lai `LH-2009` dùng `KH-001`. Chọn `NB-1001` làm hồ sơ chính.

**Cần xác định:** Sau gộp, có đổi mã chỉ định hoặc mất nguồn gốc kết quả không? Lịch tương lai được xử lý thế nào? Nhân viên danh mục có được tự quyết định gộp không?

**Tự đối chiếu:** Quan hệ được quy về hồ sơ chính bằng cơ chế liên kết hoặc chuyển tham chiếu có lưu vết. Giữ nguyên mã lượt, chỉ định, kết quả, lịch và lịch sử người tạo; lưu mã hồ sơ cũ, lý do, người duyệt và thời điểm gộp. `LH-2009` vẫn tồn tại, được gắn đúng hồ sơ chính và được kiểm tra lại xung đột lịch nếu phát sinh. Không gộp các chỉ định `XN-001` chỉ vì chúng cùng mã dịch vụ. Quyền quản trị danh mục không mặc nhiên bao gồm quyền gộp người bệnh. Chức năng tra cứu mã cũ phải đưa về hồ sơ chính mà không làm mất khả năng truy vết nguồn gốc.

### Tình huống C: Hủy dịch vụ đã thu tiền

**Dữ kiện:** Một chỉ định `HA-001` có giá 200.000 VND, người bệnh tự chịu toàn bộ và đã trả đủ. Đơn vị thực hiện xác nhận chưa bắt đầu, chưa có kết quả. Chính sách giả lập cho phép hủy không mất phí trong trạng thái này. Người có thẩm quyền đã duyệt yêu cầu hủy và hoàn.

**Cần xác định:** Hủy chỉ định có đồng nghĩa hoàn tiền đã xong không? Có được xóa dịch vụ khỏi danh mục để ngăn nó xuất hiện trên viện phí không?

**Tự đối chiếu:** Ghi hủy chỉ định có lý do; tạo liên kết điều chỉnh giảm nghĩa vụ 200.000 VND và yêu cầu hoàn 200.000 VND. Trong lúc tiền chưa hoàn, hiển thị trạng thái tài chính đang chờ hoàn, không ghi đã hoàn. Chỉ ghi đã hoàn sau khi có giao dịch/chứng từ xác nhận theo kênh thanh toán. Khi hoàn đủ, nghĩa vụ còn lại và tiền thu thuần của ca này đều bằng 0. Giữ chứng từ thu gốc và liên kết chứng từ hoàn. Danh mục `HA-001` không bị xóa hoặc ngừng chỉ vì một chỉ định bị hủy. Nếu đã bắt đầu thực hiện, phải chuyển sang quy tắc ngoại lệ được duyệt, không áp dụng tự động quy tắc của ca chưa bắt đầu.

### Tình huống D: Điều chỉnh kết quả đã công bố

**Dữ kiện:** Chỉ định `CD-4010` dùng `XN-001`, có kết quả `KQ-5010-V1` đã công bố. Bộ phận có thẩm quyền yêu cầu sửa một trường mô tả trong hồ sơ kết quả. Bài học không cung cấp nội dung chuyên môn của trường đó. Không có thay đổi giá hoặc yêu cầu hoàn tiền trong ca này.

**Cần xác định:** Đổi mẫu kết quả trong danh mục có sửa được bản đã công bố không? Thu ngân có được sửa trực tiếp để hoàn tất yêu cầu không?

**Tự đối chiếu:** Tạo `KQ-5010-V2` liên kết bản V1, lưu lý do, người lập, người kiểm soát và mốc công bố. V1 vẫn truy vết được và được chỉ rõ là bản đã được thay thế, không còn là bản hiện hành. Màn hình và tệp được chia sẻ theo hệ thống phải thể hiện đúng phiên bản; việc thông báo có bản điều chỉnh phải theo luồng được duyệt và lưu trạng thái gửi/nhận nếu có. Thay mẫu danh mục chỉ tác động các hồ sơ theo phạm vi hiệu lực đã xác định, không phải cách sửa bản kết quả cũ. Thu ngân không có quyền sửa nội dung. Trạng thái phí không đổi chỉ vì có V2 trong ca này.

## 11. Yêu cầu nghiệp vụ và tiêu chí nghiệm thu minh họa

Một yêu cầu đủ dùng cần chỉ ra điều kiện, hành động và kết quả quan sát được. Các tiêu chí dưới đây có thể đưa vào bộ kiểm thử nghiệp vụ của bài toán giả lập.

| Mã | Yêu cầu | Tiêu chí nghiệm thu chính |
|---|---|---|
| `CAT-01` | Mỗi dịch vụ dùng một nhóm vận hành chính có hiệu lực | Không lưu bản được duyệt khi thiếu nhóm hợp lệ; các nhãn phụ không thay đổi luồng xử lý |
| `CAT-02` | Không tạo yêu cầu mới từ cấu hình ngoài hiệu lực | Dịch vụ ngừng nhận mới không chọn được cho chỉ định mới; giao dịch cũ vẫn xem và xử lý theo chính sách chuyển tiếp |
| `CAT-03` | Lưu phiên bản áp dụng trên giao dịch | Đổi tên hoặc giá hiện hành không làm thay tên lịch sử hay số tiền đã chốt của chỉ định cũ |
| `CAT-04` | Tách cấp phát khỏi mặt hàng và thu phí | Xuất hai đơn vị `MH-001` ghi đúng hai đơn vị và 20.000 VND; không sinh phí cho `CP-001` trong bộ dữ liệu này |
| `CAT-05` | Kiểm soát đặt lịch theo nguồn lực | Chặn ca chồng giờ ở tình huống A, cho phép ca liền kề nếu các điều kiện khác đạt; xử lý đúng hai yêu cầu đồng thời |
| `CAT-06` | Gộp hồ sơ không mất liên kết giao dịch | Sau tình huống B, tra hồ sơ chính thấy đúng các lịch/lượt; mã nguồn và lịch sử gộp còn truy vết được |
| `CAT-07` | Hủy chỉ định và hoàn tiền là các bước liên kết, độc lập | Tình huống C không báo đã hoàn khi mới duyệt; khi hoàn xong có chứng từ và số tiền đúng |
| `CAT-08` | Kết quả công bố được điều chỉnh theo phiên bản | Tình huống D có V2 hợp lệ; V1 không bị xóa; người không có quyền bị từ chối và ghi nhận theo chính sách |
| `CAT-09` | Quyền lợi áp dụng ở mức dịch vụ/giao dịch | `XN-002` không tự nhận tỷ lệ của `XN-001`; tổng 420.000 VND được tách đúng 120.000 và 300.000 trong ví dụ |
| `CAT-10` | Thay đổi danh mục được kiểm soát | Bản nháp không dùng để tạo chỉ định thật; thao tác duyệt/ngừng có người thực hiện, thời điểm và lý do |

Bổ sung ca âm và ca biên: mã đã tồn tại, hai khoảng hiệu lực chồng nhau, nhóm cha tự tham chiếu, dịch vụ có nhóm nhưng chưa có đơn vị cung cấp, người dùng ngoài cơ sở, giá thiếu tại mốc áp dụng, xuất vượt phần còn được cấp, hoàn vượt số đã xuất, hoàn tiền vượt khoản được duyệt, và kết quả điều chỉnh chưa được công bố.

Khi gửi lại yêu cầu vì mất kết nối, hệ thống phải nhận diện lần gửi lại của cùng giao dịch theo khóa yêu cầu, không tạo hai chỉ định, hai lần xuất kho hoặc hai lần hoàn tiền. Tuy nhiên hai chỉ định cùng mã có thể là hai yêu cầu hợp lệ độc lập; không tự xóa “trùng” chỉ dựa trên người bệnh, dịch vụ và cùng ngày.

## 12. Các điểm BA phải chốt với chủ nghiệp vụ

Trước khi khóa đặc tả, cần có câu trả lời và người chịu trách nhiệm cho các điểm sau:

1. **Phân nhóm:** một nhóm chính hay nhiều nhóm; dùng cây ở mức nào; trường hợp chuyển nhóm có làm đổi bản chất dịch vụ không?
2. **Cung cấp:** dịch vụ nào ở cơ sở nào, đơn vị nào nhận, có cần khung hoặc nguồn lực, sức chứa và quyền vượt chỗ ra sao?
3. **Hiệu lực:** mốc nào chọn cấu hình và giá; xử lý lịch hoặc chỉ định tồn trước ngày ngừng; ai duyệt thay đổi và ai được sửa khẩn cấp?
4. **Đầu ra:** từng nhóm hoàn thành khi nào; ai được lập, kiểm soát, công bố và điều chỉnh; tệp kết quả được bảo vệ như thế nào?
5. **Cấp phát:** yêu cầu nguồn nào hợp lệ, mặt hàng và đơn vị được quản lý ở đâu, xuất từng phần/hoàn trả tác động kho và viện phí thế nào?
6. **Tài chính:** ai chịu phí, ai bảo lãnh, phần nào chỉ là dự kiến; ai duyệt điều chỉnh và hoàn; dùng chứng từ nào để đối chiếu?
7. **Ngoại lệ:** đặt trùng, hồ sơ trùng, mất kết nối, hủy sau thu tiền và sửa kết quả đi theo nhánh nào; khi nào cần người quyết định thay vì tự động hóa?
8. **Báo cáo:** thống kê theo nhóm lịch sử hay hiện hành; phân biệt số chỉ định, số dịch vụ hoàn thành, số lần xuất kho và doanh thu; không đếm chúng như cùng một chỉ số.

Kết quả phân tích nên cho thấy được đường đi của một mã dịch vụ qua lịch hẹn, lượt khám, chỉ định, thực hiện, kết quả/cấp phát và viện phí. Giá trị của phân nhóm không nằm ở việc có một cây đẹp, mà ở chỗ mỗi bộ phận nhận đúng việc, mỗi thay đổi có hiệu lực rõ ràng, mỗi khoản tiền có bên chịu trách nhiệm và mọi điều chỉnh đều truy vết được.

## 13. Sản phẩm mẫu: một lượt sử dụng bốn nhóm dịch vụ

### 13.1. Bối cảnh và dữ kiện đầu vào

Tại `CS-A` ngày 12/04/2030, nhân viên chuẩn bị tạo lịch `LH-2101` cho hồ sơ giả lập `NB-1101`, dịch vụ `KH-001`, nguồn lực `NL-KH-A`, khung 08:00–08:20 đang trống. Sau tiếp nhận, hệ thống tạo `LK-3101`. Bộ yêu cầu đã được người có thẩm quyền xác nhận trước gồm một `KH-001`, một `XN-001`, một `HA-001` và yêu cầu `YC-6101` cấp hai đơn vị `MH-001` qua `CP-001`. Đây là đầu vào được giao để kiểm chứng hệ thống, không phải gợi ý lựa chọn dịch vụ.

Dùng cấu hình đang hiệu lực từ 01/04/2030 và giá ở mục 5, không dùng phiên bản giá tháng 5. Các tỷ lệ dự kiến ở mục 9 được áp dụng riêng cho ca này; chưa có giảm giá hoặc bên chi trả khác. Giả định đầu kỳ chưa thu tiền, chưa xuất hàng; mọi bước thực hiện sau đó đều có xác nhận hợp lệ của bộ phận phụ trách.

### 13.2. Bộ quy tắc và kết quả đầu-cuối hoàn chỉnh

| Bước | Quy tắc áp dụng | Bản ghi đầu ra có thể kiểm chứng |
|---|---|---|
| 1. Giữ lịch | Kiểm tra hiệu lực dịch vụ, cơ sở, quyền và chỗ trống trên nguồn lực tại lúc ghi | `LH-2101` giữ đúng khung, liên kết `NB-1101`; chưa coi là lượt đã tiếp nhận |
| 2. Tiếp nhận | Dùng lịch còn hợp lệ để mở đúng một lượt trong giả định mô hình bài học | `LK-3101` liên kết hồ sơ và lịch; giữ nguyên các mã nguồn |
| 3. Ghi yêu cầu | Chốt phiên bản danh mục, giá và quy tắc phân bổ; định tuyến theo nhóm chính | `CD-4101` → `KH-001`/`DV-KH-A`; `CD-4102` → `XN-001`/`DV-XN-A`; `CD-4103` → `HA-001`/`DV-HA-A`; `CD-4104` → `CP-001`/`DV-CP-A` |
| 4. Xử lý đầu ra | Mỗi nhóm có bằng chứng hoàn thành riêng, không dùng phiếu thu thay thế | `CD-4101` có hồ sơ hoàn thành; `KQ-5102-V1` gắn `CD-4102`, `KQ-5103-V1` gắn `CD-4103`, đều được công bố bởi vai trò được phép |
| 5. Cấp phát | `CD-4104` liên kết `YC-6101`; kiểm tra yêu cầu và phần còn được cấp trước khi xuất | `XP-6101` xuất/giao đủ hai đơn vị `MH-001`, liên kết yêu cầu, lượt, kho và người giao nhận; không có hướng dẫn sử dụng mặt hàng |
| 6. Ghi phí và thu | Tính theo dịch vụ/mặt hàng, không thu thêm cho `CP-001` | Bốn dòng `VP-7101` đến `VP-7104` lần lượt là 120.000, 80.000, 200.000 và 20.000 VND; tổng 420.000 VND. Chứng từ `TH-8101` xác nhận đã thu của người bệnh 300.000 VND |
| 7. Đối chiếu quyền lợi | Tách phản hồi chấp nhận khỏi việc nhận tiền | Phản hồi giả lập chấp nhận 120.000 VND, không có chênh lệch. Chỉ sau giao dịch nhận tiền `DT-8101` được xác nhận mới ghi bảo hiểm đã trả 120.000 VND |
| 8. Rà soát cuối lượt | Đối chiếu đối tượng, tiền và lịch sử thay vì một cờ “xong” duy nhất | Có bốn chỉ định thuộc bốn nhóm, hai hồ sơ kết quả công bố, một giao dịch xuất hai đơn vị hàng và bốn dòng phí; người bệnh còn phải trả 0, bảo hiểm còn phải trả 0 |

Sổ phân bổ cuối ca phải tái dựng được như sau; số tiền đều là VND:

| Dòng phí | Đối tượng tính phí | Tổng dòng | Bảo hiểm chịu | Người bệnh chịu |
|---|---|---:|---:|---:|
| `VP-7101` | `KH-001`, một lần | 120.000 | 60.000 | 60.000 |
| `VP-7102` | `XN-001`, một lần | 80.000 | 60.000 | 20.000 |
| `VP-7103` | `HA-001`, một lần | 200.000 | 0 | 200.000 |
| `VP-7104` | `MH-001`, hai đơn vị từ `XP-6101` | 20.000 | 0 | 20.000 |
| **Tổng** | Không có dòng thu cho `CP-001` | **420.000** | **120.000** | **300.000** |

Ba tiêu chí nghiệm thu cho sản phẩm này:

- **Cho trước** các cấu hình còn hiệu lực và yêu cầu hợp lệ, **khi** ghi bốn chỉ định, **thì** mỗi chỉ định giữ đúng phiên bản và vào đúng đơn vị nhận, không lấy giá từ tên nhóm.
- **Cho trước** đã thu người bệnh 300.000 VND nhưng mới có phản hồi bảo hiểm chấp nhận, **khi** rà soát tài chính, **thì** bảo hiểm còn phải trả 120.000 VND; chỉ giao dịch nhận tiền xác nhận mới làm số này về 0.
- **Cho trước** `TH-8101` đã ghi nhận thành công, **khi** cùng yêu cầu thu được gửi lại với cùng khóa yêu cầu, **thì** trả lại tham chiếu chứng từ cũ, không ghi thêm 300.000 VND.

### 13.3. Vì sao chọn thiết kế này và nhánh ngoại lệ

1. **Giữ phiên bản tại giao dịch:** tên, nhóm, giá và quy tắc phân bổ phải tái dựng được sau thay đổi danh mục. Nhờ vậy tổng phí của lượt không phụ thuộc bảng cấu hình hiện hành lúc xem lại.
2. **Tách dịch vụ cấp phát khỏi mặt hàng:** một yêu cầu xử lý không bằng một đơn vị hàng. Bốn chỉ định không đồng nghĩa bốn kết quả hoặc bốn lần xuất; cách tách này tránh đếm sai báo cáo và thu phí kép.
3. **Tách thực hiện, tiền và quyền lợi:** công bố kết quả, giao hàng, thu tiền và bảo hiểm chấp nhận là bốn bằng chứng khác nhau. Một bước thành công không tự nâng trạng thái các bước còn lại.
4. **Liên kết và chống ghi lặp theo yêu cầu:** nhật ký giữ người thao tác, thời điểm, đối tượng, giá trị trước/sau và lý do; khóa yêu cầu chống ghi lặp khi gửi lại, không cấm các yêu cầu hợp lệ khác cùng mã dịch vụ.

**Nhánh thay thế, không cộng vào ca chuẩn:** trong nhánh này, bước thu diễn ra trước xử lý hình ảnh, các dịch vụ còn lại theo ca chuẩn. Sau khi thu 300.000 VND nhưng trước khi thực hiện `HA-001`, chỉ định `CD-4103` được xác nhận chưa bắt đầu và được duyệt hủy không phí. Nhánh này thay thế bước thực hiện hình ảnh và không tạo `KQ-5103-V1`. Ghi điều chỉnh giảm 200.000 VND gắn `VP-7103`, không xóa dòng gốc. Tổng phí sau điều chỉnh là 220.000 VND, bảo hiểm vẫn chịu 120.000 VND, người bệnh chịu 100.000 VND. Trước hoàn, tiền người bệnh đã thu thuần vẫn là 300.000 VND nên có khoản phải hoàn 200.000 VND. Chỉ sau chứng từ hoàn 200.000 VND được xác nhận mới có thu thuần 100.000 VND và số còn phải trả bằng 0. Nếu đơn vị đã bắt đầu thực hiện hoặc chưa rõ trạng thái, dừng nhánh tự động này, chuyển người có thẩm quyền quyết định theo chính sách khác; không tự hứa hoàn đủ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Tạo nhóm “Hình ảnh, cơ sở A, giá 200.000” rồi nhân bản khi đổi giá | Trộn nhóm với nơi cung cấp và giá; cây tăng nhanh, khó giữ báo cáo lịch sử | Sai: đổi giá bằng chuyển nhóm. Đúng: giữ `NH-HA`, liên kết cấu hình cung cấp và phiên bản giá riêng |
| Cộng phí cho cả `CP-001` và hai đơn vị `MH-001` dù không có phí xử lý được duyệt | Nhầm yêu cầu xử lý với mặt hàng; ca giả lập bị thu thừa | `CP-001` không sinh dòng thu; chỉ ghi `MH-001` × 2 = 20.000 VND trong dữ liệu này |
| Đổi bảng giá hiện hành rồi tính lại mọi chỉ định cũ | Không lưu phiên bản và mốc chọn giá; làm biến động nghĩa vụ đã chốt | Lưu mã giá trên chỉ định, dùng khoảng hiệu lực không chồng; `XN-001` tạo 30/04/2030 giữ 80.000 VND theo quy tắc mục 7 |
| Gán bảo hiểm 75% cho toàn bộ `NH-XN` | Lấy phân loại vận hành thay cho điều kiện quyền lợi; `XN-002` bị gán quyền lợi chưa có căn cứ | Tra quy tắc theo dịch vụ/giao dịch và điều kiện đã xác nhận; thiếu quy tắc thì đánh dấu chờ kiểm tra, không tự áp tỷ lệ hoặc tự kết luận tự chi trả |
| Thấy chỉ định đã hủy thì xóa khoản thu và ghi “đã hoàn” | Gộp trạng thái vận hành với tiền; mất chứng từ và có thể hoàn hai lần khi gửi lại | Giữ chứng từ gốc, ghi điều chỉnh và yêu cầu hoàn liên kết; chỉ xác nhận đã hoàn khi có bằng chứng thanh toán, chống ghi lặp theo khóa yêu cầu |
| Cho mọi người thấy mã dịch vụ được mở tệp kết quả, hoặc cho thu ngân sửa V1 | Cấp quyền theo nhóm quá rộng; lộ dữ liệu và mất lịch sử công bố | Kiểm tra vai trò, cơ sở, đối tượng và hành động ở cả màn hình lẫn tệp; người được phép tạo V2 liên kết V1, không ghi đè |
| Tự gộp hai chỉ định cùng người bệnh, cùng dịch vụ và cùng ngày | Nhầm trùng mã với trùng yêu cầu; có thể làm mất một giao dịch hợp lệ | Chỉ chống lặp của cùng khóa yêu cầu; gộp hồ sơ theo quyết định xác minh riêng, giữ mã lượt/chỉ định/kết quả và nguồn gốc |

## Bài thực hành

Các bài dưới đây độc lập, đều dùng dữ liệu giả lập, không cộng dồn với nhau hoặc với sản phẩm mẫu.

### Bài 1. Phân loại danh mục và giao dịch

**Đầu vào:** `NH-CP` là nhóm, `CP-001` là dịch vụ xử lý không tính phí, `MH-001` là mặt hàng giá 10.000 VND/đơn vị. `CD-9101` yêu cầu `CP-001` cho `NB-9101` trong `LK-9101`; `XP-9101` xuất/giao hai đơn vị `MH-001` theo yêu cầu đó; `VP-9101` là dòng phí 20.000 VND tham chiếu mặt hàng và lần xuất. Chưa có thu hoặc hoàn.

**Đầu ra:** Lập bảng phân loại sáu mã `NH-CP`, `CP-001`, `MH-001`, `CD-9101`, `XP-9101`, `VP-9101` thành nhóm/dịch vụ/mặt hàng/chỉ định/xuất kho/viện phí; chỉ rõ mã nào là cấu hình dùng lại, mã nào là giao dịch. Nêu số chỉ định, số giao dịch xuất, số đơn vị hàng và tổng phí; xác định có được thêm phí `CP-001` không.

### Bài 2. Chọn phiên bản và phân bổ phí

**Đầu vào:** `XN-001` có giá V1 là 80.000 VND từ 01/04/2030 đến trước 01/05/2030; V2 là 90.000 VND từ 01/05/2030. Chốt giá lúc tạo chỉ định. `CD-9201` tạo 30/04/2030, `CD-9202` tạo 02/05/2030, mỗi chỉ định một lần; dự kiến thu tiền cho cả hai chỉ định vào ngày 03/05/2030. Tên V1 là “Dịch vụ xét nghiệm giả lập A”, tên V2 là “Dịch vụ xét nghiệm giả lập A (mới)”, cùng nhóm `NH-XN`. Quy tắc giả lập được xác nhận cho cả hai ngày: bảo hiểm dự kiến 75%, người bệnh 25%; không giảm giá, chưa thu tiền hoặc hoàn.

**Đầu ra:** Lập hai dòng giữ đúng mã giá, tên lịch sử, thành tiền và phần từng bên chịu; tính tổng. Giải thích có được dùng tên V2 và giá V2 cho cả hai chỉ định khi xem ngày 03/05 không, và phản hồi quyền lợi chưa có phải hiển thị thế nào.

### Bài 3. Nhóm dịch vụ và xung đột nguồn lực

**Đầu vào:** Ngày 11/04/2030, `NL-KH-A` có một lịch 10:00–10:20; `NL-KH-B` chưa có lịch. Mỗi nguồn lực có sức chứa một, khoảng kết thúc không bao gồm, không có quyền vượt chỗ. Các yêu cầu đều dùng `KH-001` thuộc `NH-KH`, đủ hiệu lực và quyền: `R1` đặt A 10:10–10:30; `R2` đặt A 10:20–10:40; `R3` đặt B 10:10–10:30. Hai yêu cầu khác `R4`, `R5` có khóa khác nhau cùng đặt A 11:00–11:20 đồng thời; khung này chưa có lịch. Sau khi `R2` thành công, máy khách gửi lại đúng `R2` với cùng khóa.

**Đầu ra:** Lập bảng cho phép/từ chối/đã xử lý cho từng yêu cầu; nêu kết quả hợp lệ của cặp đồng thời, điều kiện kiểm tra tại lúc ghi và cách trả lời lần gửi lại. Giải thích vì sao không khóa toàn bộ nhóm `NH-KH`.

### Bài 4. Đặc tả hủy sau thu và hoàn có kiểm soát

**Đầu vào:** `CD-9401` dùng `HA-001`, giá 200.000 VND, thuộc `NB-9401`/`LK-9401`, người bệnh chịu 100%. `TH-9401` đã thu đủ 200.000 VND. Bộ phận thực hiện xác nhận chưa bắt đầu, chưa có kết quả; chính sách giả lập cho phép hủy không phí. Hủy và hoàn 200.000 VND đã được duyệt, nhưng chưa ghi điều chỉnh và chưa chuyển tiền. Quản trị danh mục không có quyền hoàn; người xử lý hoàn có quyền tại `CS-A` chỉ được xác nhận “đã hoàn” khi có bằng chứng giao dịch thành công. Hai lần gửi cùng khóa `REQ-HT-9401` là một yêu cầu. Sau đó có xác nhận hoàn thành công cho `HT-9401` đúng 200.000 VND.

**Đầu ra:** Lập bảng ba mốc: trước hủy, sau điều chỉnh nhưng trước xác nhận hoàn, sau xác nhận hoàn. Mỗi mốc có nghĩa vụ người bệnh, thu thuần, số còn phải trả/hoàn và trạng thái tài chính. Viết ba tiêu chí Cho trước–Khi–Thì để kiểm tra quyền, không ghi hoàn sớm và không hoàn lặp; liệt kê dữ liệu lưu vết tối thiểu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** `NH-CP` = nhóm, `CP-001` = dịch vụ, `MH-001` = mặt hàng: ba bản ghi cấu hình dùng lại. `CD-9101` = chỉ định, `XP-9101` = giao dịch xuất, `VP-9101` = dòng viện phí: ba bản ghi giao dịch. Có một chỉ định, một lần xuất, hai đơn vị hàng và tổng phí 20.000 VND, không có khoản thu cho `CP-001`. Số yêu cầu, số lần xuất và số lượng hàng là ba đại lượng khác nhau; cờ không tính phí của dịch vụ không làm mặt hàng trở thành miễn phí.

**Bài 2.** Bảng kết quả, số tiền là VND:

| Chỉ định | Mã giá và tên phải giữ | Thành tiền | Bảo hiểm dự kiến | Người bệnh chịu |
|---|---|---:|---:|---:|
| `CD-9201` | V1; Dịch vụ xét nghiệm giả lập A | 80.000 | 60.000 | 20.000 |
| `CD-9202` | V2; Dịch vụ xét nghiệm giả lập A (mới) | 90.000 | 67.500 | 22.500 |
| **Tổng** | Hai phiên bản khác nhau | **170.000** | **127.500** | **42.500** |

Ngày thu không thay mốc giá đã chốt. Không ghi đè tên/giá của `CD-9201` bằng V2; có thể hiển thị tên hiện hành ở một trường riêng được ghi nhãn rõ. Phần bảo hiểm vẫn là dự kiến/chờ đối chiếu, không phải đã chấp nhận hoặc đã trả, vì chưa có phản hồi và chưa có giao dịch tiền.

**Bài 3.** `R1` bị từ chối do chồng lịch trên A; `R2` được nhận vì liền kề không giao nhau; `R3` được nhận vì dùng B độc lập. Trong `R4`/`R5`, chỉ một yêu cầu được giữ chỗ, yêu cầu còn lại nhận thông báo hết chỗ; không cần ấn định trước ai thắng. Hệ thống phải bảo đảm kiểm tra và ghi giữ chỗ không cho hai yêu cầu cùng chiếm sức chứa một, kể cả khi cả hai cùng nhìn thấy khung trống trước đó. Gửi lại `R2` trả lịch đã tạo, không tạo lịch thứ hai. Nhóm `NH-KH` dùng định tuyến/phân loại, không phải một nguồn lực chung của mọi lịch.

**Bài 4.** Bảng kết quả, số tiền là VND:

| Mốc | Nghĩa vụ người bệnh | Thu thuần | Số còn phải trả/hoàn | Trạng thái |
|---|---:|---:|---|---|
| Trước hủy | 200.000 | 200.000 | Còn phải trả 0 | Đã thu đủ |
| Sau điều chỉnh, chưa xác nhận hoàn | 0 | 200.000 | Cần hoàn 200.000, tương ứng số dư −200.000 | Chờ hoàn, không phải đã hoàn |
| Sau xác nhận `HT-9401` | 0 | 0 | Còn phải trả 0, không còn cần hoàn | Đã hoàn 200.000 |

Ba tiêu chí có thể viết:

1. **Cho trước** tài khoản chỉ có quyền quản trị danh mục, **khi** yêu cầu thực hiện hoàn `CD-9401`, **thì** hệ thống từ chối, không phát sinh chuyển tiền và ghi nhận lần bị từ chối theo chính sách.
2. **Cho trước** đã duyệt hủy/hoàn và đã ghi giảm nghĩa vụ nhưng chưa có xác nhận giao dịch, **khi** xem viện phí, **thì** hiện chờ hoàn 200.000 VND, giữ `TH-9401`, không ghi “đã hoàn”.
3. **Cho trước** yêu cầu `REQ-HT-9401` đã được xử lý, **khi** gửi lại cùng khóa, **thì** trả lại cùng yêu cầu/chứng từ; tổng hoàn thành công chỉ 200.000 VND, không tạo lần hoàn thứ hai.

Lưu liên kết `NB-9401`/`LK-9401`/`CD-9401`, dòng phí gốc, `TH-9401`, dòng điều chỉnh, yêu cầu và `HT-9401`; kèm khóa yêu cầu, số tiền, tiền tệ, lý do, xác nhận chưa thực hiện, người thao tác/phê duyệt, thời điểm, trạng thái trước/sau và bằng chứng thanh toán. Cần các dữ liệu này để phân biệt phê duyệt, điều chỉnh nghĩa vụ và chuyển tiền thực tế; không xóa mã `HA-001` khỏi danh mục.

</details>

## Câu hỏi tự kiểm tra

1. Hai dịch vụ cùng nhóm vận hành chính có bắt buộc cùng bảng giá, cùng quyền lợi và cùng đơn vị cung cấp không? Vì sao?
2. Một dịch vụ có trạng thái đang hoạt động có đủ để khẳng định người bệnh đặt được lịch ngay không?
3. Vì sao không dùng số chỉ định hoàn thành làm số hồ sơ kết quả công bố hoặc số lần cấp phát?
4. Khi gộp hai hồ sơ người bệnh đã được xác minh là một người, có được gộp luôn các chỉ định cùng mã dịch vụ không? Cần giữ điều gì?
5. Kết quả V2 mới ở trạng thái nháp có được tự thay V1 đã công bố trên màn hình trả kết quả không? Quyền thu ngân có giải quyết được việc này không?
6. Vì sao nhóm danh mục hiện hành và nhóm tại thời điểm phát sinh cần là hai góc nhìn báo cáo riêng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không bắt buộc.** Nhóm chọn luồng vận hành; giá, điều kiện quyền lợi và cấu hình cung cấp là các quan hệ độc lập, có phạm vi và hiệu lực riêng. Suy từ nhóm sẽ làm áp sai điều kiện cho dịch vụ khác.
2. **Chưa đủ.** Phải còn chỗ trên nguồn lực/khung, cơ sở cung cấp phù hợp và người thao tác có quyền tại thời điểm giữ lịch. Danh mục hoạt động không phải bằng chứng còn công suất.
3. **Vì đơn vị đếm khác nhau.** Chỉ định có thể có đầu ra không phải kết quả; một hồ sơ kết quả có phiên bản; một yêu cầu cấp phát có thể xuất nhiều lần. Báo cáo phải nêu rõ đối tượng và trạng thái được đếm.
4. **Không tự gộp chỉ định.** Chúng có thể là các yêu cầu độc lập hợp lệ. Giữ mã lịch/lượt/chỉ định/kết quả, liên kết hồ sơ chính, mã hồ sơ cũ, người duyệt, thời điểm và lý do để truy được nguồn gốc sau gộp.
5. **Không.** Bản nháp chưa phải bản được phép trả; V1 vẫn là bản công bố hiện hành cho đến khi V2 hoàn tất luồng kiểm soát/công bố được duyệt. Khi V2 công bố phải chỉ rõ quan hệ thay thế, giữ V1; thu ngân không có quyền sửa/công bố kết quả chỉ nhờ quyền thu tiền.
6. **Vì trả lời hai câu hỏi khác nhau.** Nhóm lịch sử phản ánh cơ cấu áp dụng khi phát sinh; nhóm hiện hành phục vụ phân tích theo tổ chức mới. Phải ghi nhãn góc nhìn và dùng phiên bản thích hợp, nếu không cùng một báo cáo quá khứ có thể đổi số khi chuyển nhóm hôm nay.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mã dịch vụ có nhóm chính hợp lệ, đơn vị tính và phiên bản; thử nhóm cha tự tham chiếu phải bị chặn nếu dùng cây.
- [ ] Tên/bí danh tìm kiếm không làm gộp các mã khác bản chất; mã đã ngừng không được tái sử dụng cho dịch vụ khác.
- [ ] Kiểm tra cấu hình cung cấp theo cơ sở/đơn vị và hiệu lực; dịch vụ ngoài hiệu lực không nhận chỉ định mới nhưng lịch sử vẫn tra được.
- [ ] Mốc chọn phiên bản và giá được nêu rõ; thử hai khoảng giá chồng nhau và trường hợp thiếu giá tại mốc áp dụng phải có kết quả kiểm soát.
- [ ] Lịch hẹn, lượt khám, hồ sơ người bệnh, chỉ định và kết quả có mã riêng; gộp hồ sơ đã xác minh không làm mất mã nguồn hoặc tự gộp chỉ định.
- [ ] Ca đặt trùng, ca liền kề và hai yêu cầu đồng thời giữ cùng nguồn lực được kiểm tra tại lúc ghi; gửi lại cùng khóa không tạo lịch mới.
- [ ] `CP-001` tách khỏi `MH-001`; số lượng xuất/hoàn không vượt phạm vi được phép và không tự tạo phí xử lý trong bộ dữ liệu giả lập.
- [ ] Mỗi dòng phí có tổng bằng tổng phần các bên chịu; quyền lợi dự kiến, chấp nhận và tiền nhận thực tế được phân biệt, chênh lệch có người xử lý được chỉ định.
- [ ] Hủy sau thu giữ chứng từ gốc, liên kết dòng điều chỉnh/hoàn; không báo đã hoàn trước xác nhận, không hoàn vượt số được duyệt hoặc hoàn lặp.
- [ ] Vai trò chỉ thấy danh mục/viện phí không tự mở được tệp kết quả; thử truy cập ngoài cơ sở và thao tác không đúng quyền phải bị từ chối.
- [ ] Điều chỉnh kết quả tạo phiên bản liên kết, không ghi đè; bản nháp chưa thay bản công bố, khi công bố bản mới vẫn truy được bản cũ và lịch sử xử lý.
- [ ] Sản phẩm mẫu đối chiếu được 420.000 = 120.000 + 300.000 VND; các ca giả lập được gắn nhãn và không bị dùng như danh mục thật, quyết định quyền lợi thật hoặc hướng dẫn chuyên môn.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức **HL7 FHIR R4 v4.0.1**, dùng để tra ranh giới dữ liệu và quan hệ nghiệp vụ. Bốn nhóm, mã nội bộ, giá, mốc chốt giá và tỷ lệ trong bài là lựa chọn thiết kế giả lập, không phải quy tắc do HL7 áp đặt. Bài không ánh xạ một-một mọi mã sang tài nguyên FHIR và không dùng các nguồn này thay quy định viện phí hoặc quyết định quyền lợi bảo hiểm tại Việt Nam.

1. [HL7 FHIR R4 — HealthcareService](https://hl7.org/fhir/R4/healthcareservice.html) — Tra `category`, `type`, tổ chức/địa điểm cung cấp và ranh giới giữa mô tả dịch vụ với khả năng đặt lịch thực tế.
2. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html) — Tra yêu cầu dịch vụ cho một đối tượng cụ thể và liên kết đến hồ sơ đầu ra; đối chiếu vì sao mã danh mục không phải một chỉ định hoặc kết quả.
3. [HL7 FHIR R4 — SupplyDelivery](https://hl7.org/fhir/R4/supplydelivery.html) — Tra sự kiện giao vật tư, liên kết yêu cầu, mặt hàng và số lượng; hỗ trợ phân biệt bước xử lý cấp phát với giao dịch giao hàng, không dùng để xác định cách sử dụng hàng.
4. [HL7 FHIR R4 — ChargeItemDefinition](https://hl7.org/fhir/R4/chargeitemdefinition.html) — Tra ranh giới giữa định nghĩa/quy tắc tính phí và khoản phí phát sinh; tham chiếu cách tách điều kiện áp dụng khỏi mã phân loại dịch vụ.
5. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html) — Tra nguồn gốc và tác nhân của việc tạo/sửa phiên bản, liên kết với đối tượng nguồn; phân biệt thông tin nguồn gốc với nhật ký sự kiện truy cập/xử lý.
