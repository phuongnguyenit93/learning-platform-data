# Phân biệt hàng chờ hồ sơ, chờ kiểm tra và đã được phép đi tiếp

> **Trọng tâm bài học:** Tách nguyên nhân chờ hồ sơ, chờ kiểm tra và quyền đi tiếp theo từng kiện, từng chặng để người vận hành biết việc cần xử lý và hàng nào được bàn giao. **Nguyên tắc cốt lõi:** Chỉ xác nhận xuất khi mọi điều kiện đang áp dụng có bằng chứng còn hiệu lực, đúng phạm vi; quyền đi tiếp không thay thế bằng chứng bàn giao hay bằng chứng rời kho.

## Mục tiêu học tập

- Phân biệt nguyên nhân chờ, kết quả xử lý và quyền thực hiện chặng tiếp theo.
- Xác định trạng thái đúng ở cấp kiện, vận đơn và đợt bàn giao.
- Dùng hồ sơ, kết quả kiểm tra, nhật ký quét và xác nhận bàn giao làm bằng chứng riêng biệt.
- Viết quy tắc và tiêu chí nghiệm thu không cho xuất hàng chỉ vì hết thời gian chờ hoặc nhận được một sự kiện đến muộn.
- Đối chiếu POD và bảng kê COD theo từng lần giao để tách giao một phần khỏi lệch đối soát tiền ở chặng cuối.

## Bài toán vận hành tại điểm nối xuyên biên giới

Tại một điểm nối xuyên biên giới, kiện đã đến kho không có nghĩa là hồ sơ đã đủ; hồ sơ đã đủ không có nghĩa là kiểm tra đã xong; kiểm tra đạt cũng không tự tạo quyền cho xe rời điểm nối. Nếu tất cả được gộp thành một trạng thái “đang xử lý”, nhân viên không biết phải bổ sung giấy tờ, đặt lịch kiểm tra hay tổ chức bàn giao. Ngược lại, nếu chỉ nhìn thấy “đã duyệt”, họ có thể xuất nhầm kiện vẫn còn một điều kiện chặn khác.

Bài học này xem xét cách nhà phân tích nghiệp vụ logistics tách các điều kiện đó, xác định bằng chứng chuyển trạng thái và thiết kế tiêu chí nghiệm thu để vận hành đúng khi chia kiện, quét trùng, nhận cập nhật sai thứ tự hoặc mất kết nối.

**Phạm vi tình huống:** tuyến A–B, điểm nối G1 và mọi mã dữ liệu dưới đây đều là giả định học tập. Hàng hóa chỉ gồm đồ dùng thông thường, trơ, không nguy hại. “Được phép đi tiếp” là quyền thực hiện một chặng vận hành cụ thể theo bộ quy tắc giả định đã thống nhất, không phải kết luận pháp lý về một lô hàng thực tế. Quy trình thực tế cần được đơn vị có trách nhiệm xác nhận; bài học không đưa ra yêu cầu chứng từ hay thủ tục của bất kỳ quốc gia nào.

## 1. Ba khái niệm không thay thế cho nhau

| Khái niệm | Câu hỏi nghiệp vụ | Ví dụ bằng chứng | Điều không được suy ra |
|---|---|---|---|
| Chờ hồ sơ | Còn thiếu, sai, hết hiệu lực hoặc chưa xác minh thông tin nào cần cho chặng này? | Phiếu yêu cầu bổ sung; kết quả đối chiếu mã kiện, số lượng; phiên bản hồ sơ đã xác minh | Nhận được một tệp không có nghĩa là hồ sơ đã hợp lệ |
| Chờ kiểm tra | Kiện thuộc diện kiểm tra nào và bước kiểm tra đang chờ điều gì? | Yêu cầu kiểm tra có phạm vi; lịch; biên bản thực hiện; kết quả được xác nhận | Có lịch hoặc đã đưa tới khu kiểm tra không có nghĩa là kiểm tra đạt |
| Đã được phép đi tiếp | Có xác nhận còn hiệu lực, đúng phạm vi cho đúng chặng tiếp theo, và đã hết các chặn liên quan chưa? | Bản xác nhận cho phép có mã, phiên bản, danh sách kiện, chặng và trạng thái hiệu lực | Được phép đi tiếp không có nghĩa là đã rời kho, đã bàn giao hoặc đã giao cho người nhận |

Cần phân biệt **hoạt động đã làm** với **kết quả đủ điều kiện**. “Đã tải hồ sơ”, “đã quét kiểm tra”, “đã in bảng kê” là sự kiện thao tác. Chúng chỉ làm thay đổi quyền vận hành nếu có quy tắc xác định bằng chứng đó đủ để hoàn tất điều kiện tương ứng.

Một kiện có thể đồng thời chờ hồ sơ và chờ kiểm tra. Không nên buộc hai nguyên nhân này thành hai giá trị loại trừ nhau. Khi màn hình chỉ cho phép một nhãn chính, nhãn đó vẫn phải đi kèm toàn bộ nguyên nhân chặn và người chịu trách nhiệm xử lý từng nguyên nhân.

## 2. Đặt trạng thái đúng đối tượng

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao

Trong mô hình giả định của bài:

- **Đơn hàng** thể hiện nhu cầu mua và giao của khách. Đơn O-71 có thể được đóng thành nhiều kiện.
- **Kiện hàng** là đơn vị vật lý được gắn mã để quét, lưu giữ và bàn giao. Hai kiện P-71A và P-71B có thể đi qua G1 ở các thời điểm khác nhau.
- **Vận đơn** là bản ghi dịch vụ vận chuyển. W-71 liên kết O-71 với P-71A và P-71B. Quyền đi tiếp có thể áp dụng cho từng kiện hoặc toàn bộ vận đơn, tùy phạm vi được xác nhận.
- **Lần giao** là một lần thực hiện giao ở chặng cuối, có thời điểm, người thực hiện và kết quả riêng. Việc một kiện được phép rời G1 chưa tạo ra lần giao thành công.

Không dùng mã vận đơn thay thế mã kiện trong nhật ký nếu quyết định xuất được đưa ra ở cấp kiện. Nếu hồ sơ cho phép không tách theo kiện, hệ thống cũng không được tự tách quyền chỉ vì vận đơn có nhiều mã kiện.

### 2.2. Những lớp dữ liệu cần tách

| Lớp dữ liệu | Ví dụ | Vì sao phải tách? |
|---|---|---|
| Vị trí và kiểm soát vật lý | Đã nhận tại G1, ô lưu giữ H2, bên đang giữ hàng | Một kiện có thể đủ điều kiện nhưng chưa được lấy khỏi ô lưu giữ |
| Mức đáp ứng hồ sơ | Thiếu, chờ xác minh, đạt theo phiên bản D3 | Hồ sơ có thể đổi mà kiện chưa di chuyển |
| Yêu cầu và kết quả kiểm tra | Chưa xác định, không cần có căn cứ, đang chờ, đang kiểm tra, đạt, chưa đạt | “Không có kết quả” không đồng nghĩa “không cần kiểm tra” |
| Quyền cho chặng tiếp theo | Chưa có, có hiệu lực, hết hiệu lực, bị thu hồi | Quyền có phạm vi và vòng đời riêng |
| Chặn vận hành khác | Không khớp mã kiện, sai số lượng, cần xác minh ngoại lệ | Có quyền trên giấy vẫn chưa đủ nếu kiện thực tế không khớp |
| Chuyển động và bàn giao | Đang chuẩn bị, đã xác nhận bàn giao, đã rời G1 | Đủ điều kiện là tiền đề, không phải bằng chứng đã thực hiện |

Nhờ tách lớp, khi kết quả kiểm tra đổi từ “chờ” sang “đạt”, hệ thống không buộc phải xóa thông tin “hồ sơ chưa xác minh” hay tự chuyển vị trí kiện sang “đã rời G1”.

### 2.3. Trạng thái tổng hợp của vận đơn

Trạng thái tổng hợp phải thể hiện số kiện và phạm vi, chẳng hạn:

> W-71: 1/2 kiện đủ điều kiện rời G1; P-71A đủ điều kiện; P-71B chờ xác minh hồ sơ và chờ kiểm tra. Chưa có kiện nào được xác nhận bàn giao.

Tránh nhãn “W-71 đã được phép đi tiếp” nếu chỉ một kiện được phép. Nếu toàn vận đơn bắt buộc đi cùng nhau theo cấu hình đã phê duyệt, trạng thái phải nêu “chờ đủ điều kiện toàn vận đơn”, dù một kiện đã đủ điều kiện riêng lẻ. Không đổi cấu hình giữ chung lô ngay trong thao tác xuất để làm cho hàng qua được.

## 3. Mô tả từng điều kiện chờ bằng nguyên nhân và bằng chứng kết thúc

### 3.1. Chờ hồ sơ

“Chờ hồ sơ” nên có mã nguyên nhân đủ cụ thể để chỉ ra việc tiếp theo:

| Mã nguyên nhân giả định | Ý nghĩa | Việc cần làm | Bằng chứng kết thúc chờ |
|---|---|---|---|
| DOC_MISSING | Thiếu một tài liệu được cấu hình cho chặng | Bộ phận hồ sơ yêu cầu bổ sung đúng danh mục | Tài liệu được tiếp nhận và xác minh đủ |
| DOC_MISMATCH | Mã kiện hoặc số kiện giữa hồ sơ và thực nhận không khớp | Đối chiếu với bên cung cấp, xác minh hàng thực tế | Phiên bản sửa hoặc kết quả xác minh có người chịu trách nhiệm |
| DOC_REVIEW | Đã nhận nhưng chưa kiểm tra tính phù hợp | Chuyển đúng người rà soát | Kết quả xác minh chỉ rõ hồ sơ và phạm vi |
| DOC_EXPIRED | Bằng chứng cần dùng không còn hiệu lực cho bước dự kiến | Xin phiên bản có hiệu lực hoặc xác minh lại theo quy trình | Bản thay thế được chấp nhận, liên kết bản cũ |

Mỗi yêu cầu bổ sung cần ghi đối tượng, tài liệu hoặc trường dữ liệu, lý do, đơn vị xử lý, thời điểm yêu cầu, hạn xử lý nội bộ và trạng thái. Hạn xử lý phục vụ cảnh báo; đến hạn không làm hồ sơ tự đạt.

Không thay tệp cũ âm thầm bằng tệp mới. Cần liên kết phiên bản để biết lần cho phép nào dựa trên hồ sơ nào, và việc sửa hồ sơ có buộc đánh giá lại quyền đang có hay không.

### 3.2. Chờ kiểm tra

Tách ba câu hỏi:

1. Kiện có cần kiểm tra cho chặng này không? Nếu chưa xác định, ai xác định và dựa vào bằng chứng nào?
2. Nếu cần, đang chờ phân công, chờ lịch, chờ đưa hàng tới vị trí kiểm tra, đang thực hiện hay chờ xác nhận kết quả?
3. Kết quả có đáp ứng yêu cầu đang áp dụng không, và có tạo yêu cầu xử lý tiếp không?

Yêu cầu kiểm tra phải liên kết đúng kiện hoặc danh sách kiện, lý do, phạm vi, bên thực hiện và mã tham chiếu. Một lần kiểm tra có thể không bao phủ mọi kiện của vận đơn. Không nhân bản kết quả của P-71A sang P-71B chỉ vì hai kiện cùng W-71.

“Không cần kiểm tra” cũng là một kết luận có nguồn xác nhận trong bộ quy tắc giả định; nó không được tạo từ việc thiếu sự kiện kiểm tra. “Kiểm tra chưa đạt” cần mở hướng xử lý ngoại lệ, không tự quay về nhãn mơ hồ “chờ” khiến người vận hành nghĩ chỉ cần đợi.

### 3.3. Đã được phép đi tiếp

Bản xác nhận cho phép cần trả lời tối thiểu:

- Ai hoặc hệ thống nguồn nào phát hành, với vai trò nào?
- Áp dụng cho kiện, vận đơn hay nhóm kiện nào?
- Áp dụng cho chặng nào, từ đâu đến đâu và hành động nào?
- Có hiệu lực từ khi nào; có điều kiện hết hiệu lực không?
- Dựa trên phiên bản hồ sơ và kết quả kiểm tra nào?
- Có bị thay thế, đình chỉ hoặc thu hồi không?

Không hiểu “được phép chuyển tới vị trí kiểm tra trong G1” thành “được phép rời G1”. Tương tự, quyền rời G1 tới trạm B1 không phải quyền giao cho người nhận cuối cùng. Phạm vi hành động phải là trường dữ liệu có thể đối chiếu, không chỉ là câu ghi chú tự do.

## 4. Quy tắc quyết định có cho thực hiện chặng kế tiếp hay không

### 4.1. Bộ quy tắc giả định tại G1

Trong tình huống này, thao tác `XUAT_G1_DEN_B1` chỉ được xác nhận khi đồng thời thỏa mãn:

- **D:** hồ sơ được xác minh đạt, đúng kiện và chặng, theo phiên bản được chấp nhận.
- **I:** kiểm tra được xác nhận không cần thực hiện, hoặc đã thực hiện và đạt đúng phạm vi.
- **G:** có bản cho phép còn hiệu lực cho `XUAT_G1_DEN_B1` của đúng kiện.
- **H:** có ít nhất một chặn khác còn mở liên quan tới thao tác xuất này; điều kiện xuất yêu cầu H là sai.
- **P:** kiện thực tế đang thuộc quyền kiểm soát của G1, đúng mã, khớp bảng kê và đủ điều kiện bàn giao vật lý.

```text
Được xác nhận xuất = D và I và G và không H và P
```

Đây là quy tắc vận hành minh họa, không phải công thức áp dụng mặc định cho mọi luồng xuyên biên giới. Nếu một nguồn xác nhận đã bao gồm nhiều điều kiện, đặc tả phải chỉ rõ dữ liệu nào là căn cứ cho từng điều kiện, thay vì tạo các dấu tích thủ công không có bằng chứng.

### 4.2. Bảng quyết định điển hình

| D | I | G | Có chặn H? | P | Kết luận |
|---|---|---|---|---|---|
| Chưa đạt | Đang chờ | Chưa có | Có | Có | Chờ hồ sơ và kiểm tra; không xác nhận xuất |
| Đạt | Đang chờ | Chưa có | Không | Có | Chờ kiểm tra và chờ quyền xuất |
| Đạt | Đạt | Chưa có | Không | Có | Hoàn tất điều kiện nội dung, nhưng chưa được phép xuất |
| Đạt | Không cần, có căn cứ | Có hiệu lực | Không | Có | Đủ điều kiện xác nhận xuất |
| Đạt | Đạt | Có hiệu lực | Có | Có | Vẫn chặn xuất; phải hiển thị nguyên nhân còn mở |
| Đạt | Đạt | Có hiệu lực | Không | Không | Đủ điều kiện xử lý, chưa đủ điều kiện bàn giao vật lý |
| Đạt | Đạt | Bị thu hồi | Không | Có | Không xác nhận xuất; chuyển xử lý ngoại lệ theo bản thu hồi |

Nếu một điều kiện chưa rõ, hệ thống không tự coi nó là “đạt”. Khi chưa có quyền xuất nhưng mọi điều kiện khác đã xong, cần hiển thị “chờ xác nhận cho phép”, không ép nhân viên chọn sai thành “chờ hồ sơ” hoặc “chờ kiểm tra”.

### 4.3. Phân biệt trạng thái đủ điều kiện và sự kiện đã thực hiện

Một chuỗi trạng thái vận hành dễ kiểm chứng là:

```mermaid
flowchart TD
    A["Đã nhận kiện tại G1"] --> B["Đánh giá hồ sơ, kiểm tra, quyền, chặn và kiện thực tế"]
    B --> C{"Đủ D, I, G, P và không có H?"}
    C -->|Chưa| D["Giữ hàng và giao việc theo từng nguyên nhân chờ"]
    D -->|Có bằng chứng mới| B
    C -->|Đủ| E["Đủ điều kiện cho chặng G1 đến B1"]
    E --> F{"Kiểm tra lại tại lúc xác nhận còn đạt?"}
    F -->|Không| D
    F -->|Có| G["Hai bên xác nhận danh sách kiện thực bàn giao"]
    G --> H{"Có bằng chứng thực rời G1?"}
    H -->|Chưa| I["Giữ trạng thái đã bàn giao, chưa xác nhận rời G1"]
    I -->|Có cập nhật| H
    H -->|Có| J["Ghi nhận đã rời G1 theo bằng chứng"]
```

Không có mũi tên trực tiếp từ “nhận đủ hồ sơ” sang “đã rời G1”. Nếu quyền bị thu hồi trước lúc xuất được xác nhận, khả năng xuất phải bị khóa lại. Nếu tin thu hồi tới khi hàng đã được bàn giao hoặc đã rời G1, không sửa lịch sử thành “chưa từng xuất”. Cần ghi nhận ngoại lệ, thông báo bộ phận điều phối được phân quyền và xử lý theo vị trí cùng trách nhiệm đang thực tế tồn tại.

## 5. Bằng chứng, vai trò và nhật ký cần đối chiếu

### 5.1. Ma trận trách nhiệm trong tình huống giả định

| Vai trò | Có thể xác nhận | Không tự xác nhận thay |
|---|---|---|
| Nhân viên tiếp nhận G1 | Kiện thực nhận, vị trí, chênh lệch quét | Hồ sơ đạt hay quyền xuất nếu không có phân quyền |
| Bộ phận hồ sơ | Kết quả đối chiếu và phiên bản hồ sơ được chấp nhận | Kết quả kiểm tra vật lý chưa thực hiện |
| Đầu mối kiểm tra được phân công | Tiến độ và kết quả trong phạm vi được giao | Quyền xuất ngoài phạm vi kết quả kiểm tra |
| Đầu mối xác nhận quyền theo quy trình giả định | Bản cho phép, thay thế hoặc thu hồi đúng thẩm quyền | Sự kiện bàn giao vật lý khi chưa có bằng chứng |
| Điều phối và tổ xuất hàng | Lập kế hoạch, chọn kiện đủ điều kiện, xác nhận bàn giao theo quyền | Tự bỏ chặn để đáp ứng giờ xe |
| Bên nhận bàn giao | Kiện, số lượng và thời điểm thực nhận | Tình trạng hồ sơ ở bước trước nếu không được giao trách nhiệm |

Một người có thể mang nhiều vai trò nếu cấu hình cho phép, nhưng nhật ký vẫn phải ghi vai trò đã dùng cho từng quyết định. Việc đặt một nút “duyệt” không đủ để xác định trách nhiệm.

### 5.2. Dữ liệu tối thiểu cho một sự kiện

Mỗi sự kiện ảnh hưởng đến điều kiện xuất cần có:

| Nhóm dữ liệu | Nội dung |
|---|---|
| Định danh | Mã sự kiện, hệ thống nguồn, mã tham chiếu nguồn |
| Đối tượng và phạm vi | Mã kiện, vận đơn liên quan, chặng, loại hành động; không chỉ mã đợt gom |
| Nội dung nghiệp vụ | Loại sự kiện, kết quả, lý do, liên kết sự kiện bị sửa hoặc thay thế |
| Bằng chứng | Mã và phiên bản hồ sơ, kết quả kiểm tra, bản cho phép hoặc bản thu hồi |
| Thời gian | Thời điểm thực hiện, thời điểm nguồn ghi nhận, thời điểm hệ thống nhận; thời điểm có hiệu lực nếu có |
| Trách nhiệm | Người hoặc dịch vụ phát sinh, vai trò, bên đang giữ kiện |
| Xử lý | Đã tiếp nhận, trùng, cần xác minh, chấp nhận áp dụng hay từ chối áp dụng; lý do |

Sự kiện được lưu không đồng nghĩa đã được chấp nhận để chuyển trạng thái. Một bản cho phép thiếu phạm vi có thể được lưu trong hàng đợi xác minh, nhưng không bật quyền xuất.

### 5.3. Ba loại bằng chứng ở ba thời điểm khác nhau

- **Nhật ký quét mã:** chứng minh thao tác quan sát mã tại một bước, kết hợp người quét, thiết bị và vị trí. Một lần quét không tự chứng minh đủ hồ sơ hay quyền xuất.
- **Xác nhận bàn giao:** ghi hai bên, danh sách kiện thực tế, số lượng, ngoại lệ và thời điểm chuyển trách nhiệm. Bảng kê dự kiến không thay thế xác nhận thực nhận.
- **Bằng chứng giao hàng (POD):** gắn với một lần giao và đối tượng thực giao ở chặng cuối. Nó không thay thế hồ sơ cho phép tại G1 và không được dùng để hợp thức hóa khoảng thiếu bằng chứng trước đó.

Nếu có COD, bảng kê thu hộ còn là lớp đối chiếu tiền. “Đã được phép đi tiếp” không có nghĩa là đã thu tiền; “giao thành công” cũng không tự chứng minh toàn bộ tiền đã đối soát. Cần nối chuỗi bằng mã kiện, mã lần giao và tham chiếu giao dịch, không dùng một cột “hoàn tất” cho cả hàng, quyền và tiền.

## 6. Sản phẩm mẫu: hai kiện cùng vận đơn nhưng khác nguyên nhân chờ

### 6.1. Dữ kiện

Đơn O-71 được đóng thành hai kiện đồ dùng thông thường P-71A và P-71B, thuộc W-71. Cả hai đã được G1 nhận đủ và đang ở khu lưu giữ được ghi nhận. Tuyến tiếp theo là G1 → B1. Bộ quy tắc giả định cho phép xuất từng kiện nếu bản cho phép nêu rõ kiện đó; không được xuất thay kiện khác.

- P-71A có hồ sơ D-A1 đã xác minh; kết luận I-A1 là không cần kiểm tra cho chặng G1 → B1, có nguồn xác nhận.
- P-71B có hồ sơ D-B1 sai mã kiện ở một trường đối chiếu. Yêu cầu kiểm tra I-B1 đang chờ thực hiện.
- Chưa kiện nào có bản cho phép xuất tại thời điểm đầu.
- Hai kiện không có COD trong ví dụ chính này.

### 6.2. Diễn biến và kết quả đúng

| Mốc | Sự kiện | P-71A | P-71B | Nhận định ở cấp W-71 |
|---|---|---|---|---|
| M1 | G1 xác nhận thực nhận cả hai kiện | Chờ quyền xuất | Chờ hồ sơ và kiểm tra, chưa có quyền xuất | 0/2 đủ điều kiện |
| M2 | Bản G-A1 có hiệu lực chỉ cho P-71A, G1 → B1 | Đủ điều kiện xuất | Không thay đổi | 1/2 đủ điều kiện; chưa có bàn giao |
| M3 | Nhận D-B2 sửa mã, chưa xác minh | Không đổi | Vẫn chờ xác minh hồ sơ và chờ kiểm tra | Vẫn 1/2; nhận tệp không hoàn tất điều kiện |
| M4 | D-B2 được xác minh; I-B1 có kết quả đạt | Không đổi | Chờ quyền xuất | Vẫn 1/2; kiểm tra đạt chưa tạo quyền |
| M5 | Hai bên xác nhận bàn giao P-71A trên bảng kê H-71A tại G1 | Đã bàn giao, chưa mặc định đã rời G1 | Chờ quyền xuất | Đã bàn giao 1/2; 1/2 còn tại G1 |
| M6 | Có G-B1 đúng phạm vi, các điều kiện khác còn đạt | Đã bàn giao | Đủ điều kiện xuất | Còn 1 kiện tại G1 có thể lập bàn giao |

Tại M2, P-71B không được đi theo bảng kê của P-71A. Bảng kê H-71A chỉ có P-71A; số kiện thực bàn giao là 1. Trách nhiệm chuyển cho bên nhận tại G1 theo xác nhận bàn giao thực tế, không suy từ quyền đã phát hành ở M2. Việc B1 nhận kiện ở đầu chặng sau cần bằng chứng nhận riêng.

Nếu trước M5 xuất hiện một bản thu hồi G-A1 có hiệu lực, điều kiện G của P-71A phải được đánh giá lại. Lịch xe và việc bảng kê đã in không giữ nguyên quyền xuất. Nếu bản thu hồi đến sau M5, cần xem hiệu lực, thứ tự nguồn và thực tế bàn giao để xác định ngoại lệ; không xóa M5 hoặc sửa thời điểm để tạo lịch sử tưởng như không có sai lệch.

### 6.3. Lời giải nghiệp vụ rút ra

Ba phép đếm sau đều có thể khác nhau tại cùng thời điểm:

1. Số kiện hoàn tất hồ sơ.
2. Số kiện đủ điều kiện đi tiếp.
3. Số kiện đã bàn giao hoặc thực rời G1.

Báo cáo không nên dùng số (1) thay cho số (2), hoặc số (2) thay cho số (3). Đối với W-71, “giao một phần” tại điểm nối nên được gọi rõ là **bàn giao một phần ở chặng G1 → B1**, tránh nhầm với giao một phần cho người nhận cuối cùng.

### 6.4. Sản phẩm bàn giao cho nhóm vận hành và kiểm thử

Bảng M1–M6 là nhật ký đầu-cuối của ca này, từ thực nhận đến bàn giao một phần và chuẩn bị kiện còn lại. Bộ đầu ra dưới đây chốt quyết định tại M5; người triển khai có thể dùng nó để đối chiếu màn hình, bảng kê và dấu vết sự kiện, thay vì chỉ so sánh một nhãn trạng thái. Để hoàn chỉnh bản ghi minh họa, quy ước mã xác nhận là E-H71A-M5, bên giao là G1, bên nhận là tổ vận chuyển T-B1; hai người xác nhận lần lượt mang mã G1-01 và TB1-01. M5 là mốc thời điểm thực hiện trong nhật ký giả định, không phải thời điểm đến B1.

| Thành phần đầu ra | Giá trị phải ghi nhận tại M5 |
|---|---|
| Đối tượng và phạm vi | O-71 / W-71; hành động XUAT_G1_DEN_B1; H-71A chỉ gồm P-71A |
| Căn cứ hồ sơ và kiểm tra của P-71A | D-A1 đã xác minh; I-A1 xác nhận không cần kiểm tra đúng chặng |
| Căn cứ quyền của P-71A | G-A1 còn hiệu lực, đúng P-71A và G1 → B1 tại thời điểm xác nhận |
| Điều kiện vật lý và chặn | Trước khi bàn giao: P-71A do G1 kiểm soát, quét khớp H-71A, không có chặn mở cho hành động này |
| Bằng chứng thực hiện | E-H71A-M5 xác nhận H-71A, thực nhận đúng P-71A tại G1 ở M5; G1-01 xác nhận bên giao G1, TB1-01 xác nhận bên nhận T-B1; không có P-71B trong phần đã bàn giao |
| Kết quả P-71A | Đã bàn giao cho T-B1 trên H-71A; T-B1 nhận trách nhiệm giữ kiện theo xác nhận; chưa báo đã rời G1 vì chưa có bằng chứng rời riêng |
| Kết quả P-71B | D-B2 đã xác minh, I-B1 đạt, chưa có quyền xuất; chưa bàn giao và vẫn do G1 giữ |
| Tổng hợp W-71 | 1/2 kiện đã bàn giao, 1/2 chưa bàn giao; không đánh dấu toàn vận đơn đã hoàn tất |
| Liên kết kiểm toán | Liên kết sự kiện xác nhận với H-71A, G-A1, D-A1, I-A1; giữ cả thời điểm thực hiện và thời điểm hệ thống nhận |

**Ba quyết định thiết kế và lý do:**

1. **Khóa phạm vi theo mã kiện và hành động:** G-A1 chỉ làm đủ điều kiện cho P-71A trên chặng được ghi nhận. Nhờ vậy, chọn cả W-71 trên màn hình không thể kéo theo quyền cho P-71B.
2. **Tách đủ điều kiện khỏi đã thực hiện:** trước M5 là kiểm tra D/I/G/H/P; tại M5 là xác nhận thực nhận trên H-71A. Điều này giúp số kiện sẵn sàng không bị dùng nhầm làm số kiện đã chuyển trách nhiệm.
3. **Lưu căn cứ theo phiên bản tại lúc quyết định:** ghi quyền và bằng chứng thực dùng, không chỉ tra bản mới nhất khi xem lại. Khi có thu hồi hoặc sửa hồ sơ, nhóm điều phối xác định được quyết định nào bị ảnh hưởng mà không viết lại lịch sử.

**Nhánh ngoại lệ và tiêu chí chấp nhận:**

- **Given** P-71A có tên trên H-71A dự kiến nhưng G-A1 đã bị thu hồi trước lúc xác nhận; **When** nhân viên yêu cầu xác nhận bàn giao; **Then** hệ thống chặn xác nhận, nêu bản thu hồi, không tăng số kiện bàn giao và giữ người đang giữ kiện thực tế.
- **Given** M5 đã được xác nhận hợp lệ và sau đó nhận bản thu hồi; **When** xử lý bản thu hồi có liên hệ với G-A1; **Then** giữ nguyên H-71A và thời điểm bàn giao, mở ngoại lệ theo hiệu lực của bản thu hồi và giao đầu mối được phân quyền đối chiếu bên đang giữ kiện. Không tạo phê duyệt lùi ngày hoặc tự xóa lần bàn giao.
- **Given** M5 đã được áp dụng và cùng định danh sự kiện từ cùng nguồn được gửi lại; **When** tiếp nhận bản gửi lại; **Then** trả kết quả xử lý cũ và ghi dấu nhận lặp, tổng bàn giao W-71 vẫn là 1/2.

## 7. Xử lý ngoại lệ làm sai lệch trạng thái

### 7.1. Quét trùng hoặc gửi lại cùng sự kiện

Một thiết bị mất phản hồi rồi gửi lại cùng mã sự kiện không được tạo hai lần nhận kiện, hai lần bàn giao hoặc hai khoản phải thu. Hệ thống cần nhận diện lần gửi lại từ định danh sự kiện và nguồn, giữ liên kết bản nhận trùng, trả lại kết quả đã xử lý khi phù hợp.

Tuy vậy, cùng mã kiện được quét hai lần không chắc là sự kiện trùng. Có thể kiện được đưa ra rồi trả lại khu lưu giữ, hoặc được quét ở hai điểm kiểm soát khác nhau. Phải xét loại nghiệp vụ, vị trí, người thực hiện, tham chiếu bàn giao và định danh nguồn. Không xóa mọi lần quét gần nhau chỉ bằng một khoảng thời gian tùy ý.

**Quy tắc cần nghiệm thu:** bản gửi lại không cộng thêm số kiện; quan sát mới hợp lệ vẫn được giữ; lần quét nghi ngờ không được tự đổi thành xác nhận xuất.

### 7.2. Cập nhật sai thứ tự

Giả sử nguồn đã phát hành G-A1 rồi phát hành bản thu hồi R-A1. Hệ thống nhận R-A1 trước, G-A1 sau vì đường truyền chậm. Khi G-A1 đến, không được ghi đè trạng thái thành “được phép” chỉ vì nó là bản nhận sau.

Cần dùng quan hệ thay thế hoặc thu hồi, phiên bản và thứ tự do nguồn xác nhận để xác định hiệu lực. Thời điểm nhận phục vụ chẩn đoán độ trễ, không phải bằng chứng duy nhất về thứ tự nghiệp vụ. Nếu các nguồn mâu thuẫn hoặc không có cách xác định thứ tự tin cậy, giữ chặn và mở việc xác minh, thay vì tự chọn thông điệp có giờ lớn nhất.

Một sự kiện “đã kiểm tra” đến muộn cũng không tự mở lại quyền đã hết hiệu lực. Kết quả kiểm tra và quyền xuất là hai bản ghi khác nhau.

### 7.3. Mất kết nối tại cổng xuất

Trong bộ quy tắc giả định này, **không xác nhận xuất G1 → B1 khi không thể kiểm tra trạng thái quyền hiện hành**. Thiết bị có thể lưu tạm thao tác quan sát để đồng bộ sau, nhưng màn hình phải ghi “chưa xác nhận”, không hiện “đã xuất thành công”. Bản cho phép lưu trên thiết bị có thể đã bị thu hồi từ nơi khác.

Khi có mạng trở lại:

1. Gửi các sự kiện tạm với định danh ổn định để chống xử lý lặp.
2. Đối chiếu quyền và các chặn hiện hành trước khi xác nhận thao tác còn chưa thực hiện.
3. Với hàng thực tế đã dịch chuyển ngoài quy tắc, ghi nhận đúng sự thật, giữ thời điểm quan sát và thời điểm tiếp nhận riêng; mở ngoại lệ trách nhiệm thay vì tạo phê duyệt lùi ngày.
4. Đối chiếu tồn vật lý, bảng kê và bên đang giữ kiện.

Nếu doanh nghiệp muốn hỗ trợ xuất ngoại tuyến, đó là thay đổi chính sách rủi ro cần được thiết kế và phê duyệt riêng, gồm điều kiện áp dụng, thời hạn dữ liệu, cơ chế thu hồi và xử lý xung đột. Không coi tính năng lưu tạm là quyền xuất ngoại tuyến đã được chấp thuận.

### 7.4. Không khớp kiện với hồ sơ hoặc bảng kê

Có G-A1 cho P-71A nhưng nhân viên quét P-71B thì thao tác phải bị chặn vì sai đối tượng. Không cho phép nhập mã P-71A bằng tay để thay cho kiện đang cầm. Việc sửa mã kiện hoặc liên kết hồ sơ phải theo luồng xác minh, để lại người sửa, lý do và bằng chứng.

Nếu bảng kê dự kiến có hai kiện mà thực tế chỉ nhận được một, bên nhận xác nhận đúng một kiện và ghi ngoại lệ kiện thiếu. Không tự xác nhận đủ để làm sạch số liệu. Kiện còn lại tiếp tục có trạng thái và trách nhiệm riêng.

### 7.5. Giao một phần và lệch COD ở chặng sau

Ví dụ độc lập: đơn O-82 có hai kiện, đã có đủ bằng chứng xử lý qua G1. Tổng COD là **600.000 đơn vị tiền giả định T**. Theo quy tắc hợp đồng của riêng ví dụ, COD đã được phân bổ rõ trước giao: P-82A là 350.000 T, P-82B là 250.000 T; được phép giao và thu theo từng kiện. Không áp dụng cách phân bổ này cho hợp đồng chỉ cho thu trọn đơn.

Lần giao L-82A có POD chỉ cho P-82A; P-82B chưa được giao. Nhân viên ghi đã thu 350.000 T cho L-82A, nhưng bảng kê đối soát mới xác nhận 330.000 T. Kết quả phân tích:

- O-82 mới giao một phần, không được đóng toàn bộ đơn vì P-82A có POD.
- Giao dịch của L-82A có chênh lệch 20.000 T giữa số đã ghi thu và số đã xác nhận đối soát. Cần xác minh nguyên nhân; không tự kết luận thất thoát hay tự trừ vào tiền khách còn nợ.
- 250.000 T phân bổ cho P-82B chưa giao không được gộp với chênh lệch 20.000 T thành một loại “thiếu tiền”. Hai khoản khác bản chất.
- Hồ sơ cho phép tại G1 không chứng minh 350.000 T đã được thu, và lệch đối soát không xóa POD đã xác nhận giao P-82A.

Nếu chính sách yêu cầu chặn giao hoặc giữ hàng vì vấn đề thanh toán, cần nêu chặn đó cho đúng chặng và đúng phạm vi. Không mặc định mọi lệch COD ở chặng cuối đều thu hồi quyền xuất xuyên biên giới trước đó.

## 8. Thiết kế màn hình và báo cáo để người vận hành quyết định đúng

### 8.1. Một dòng kiện nên cho thấy gì?

Ví dụ hiển thị:

```text
P-71B | W-71 | Đang tại G1 / ô H2
Chặng đang xét: G1 → B1 | Hành động: XUAT_G1_DEN_B1
Hồ sơ: chờ xác minh D-B2 | Phụ trách: Nhóm hồ sơ
Kiểm tra: chờ thực hiện I-B1 | Phụ trách: Đầu mối kiểm tra
Quyền xuất: chưa có | Chặn đang mở: DOC_REVIEW, INSPECTION_PENDING
Bàn giao: chưa có | Đồng bộ: đã cập nhật tại mốc hiển thị
Kết quả: Không được xác nhận xuất
```

Mốc đồng bộ phải giúp người dùng nhận ra dữ liệu có thể đã cũ; không chỉ đổi màu xanh vì thiết bị đang hiển thị bản nhớ tạm. Khi nút xuất bị khóa, cần hiển thị điều kiện chưa đạt và đầu mối xử lý, thay vì thông báo chung “không hợp lệ”.

### 8.2. Danh sách công việc theo nguyên nhân

- Hàng chờ hồ sơ: nhóm theo lý do thiếu hoặc sai, người xử lý và tuổi yêu cầu đang mở.
- Hàng chờ kiểm tra: nhóm theo công đoạn đang đợi, lịch và thời gian từ lúc đủ điều kiện đưa đi kiểm tra.
- Hàng đã đủ điều kiện nhưng chưa bàn giao: phục vụ tổ chức lấy hàng, lập bảng kê và điều phối.
- Hàng chờ quyền xuất: tách khỏi hồ sơ thiếu để tránh giao nhầm việc cho nhóm hồ sơ.
- Ngoại lệ sau bàn giao: thu hồi đến muộn, sai kiện, nhận thiếu, lệch bên giữ hàng.

Một kiện có thể xuất hiện ở nhiều hàng đợi nguyên nhân, nhưng tổng tồn vật lý phải đếm kiện duy nhất. Nếu báo cáo cần một nguyên nhân chính, phải công bố quy tắc chọn và vẫn cho xem các nguyên nhân còn lại.

### 8.3. Chỉ số không được trộn

| Chỉ số | Cách hiểu trong tình huống | Cảnh báo khi đọc |
|---|---|---|
| Thời gian chờ hồ sơ | Từ lúc mở yêu cầu đến lúc điều kiện hồ sơ được xác nhận đạt; các lần mở lại được lưu riêng | Không tính “đã tải tệp” là kết thúc |
| Thời gian chờ kiểm tra | Khoảng chờ theo công đoạn đã định nghĩa, ví dụ từ yêu cầu hợp lệ đến bắt đầu thực hiện | Phải tách chờ do chưa sẵn sàng và chờ năng lực xử lý nếu cần phân tích nguyên nhân |
| Thời gian chờ quyền | Từ lúc đủ điều kiện yêu cầu đến khi nhận quyền có hiệu lực | Không gộp vào thời gian kiểm tra nếu hai việc khác nhau |
| Thời gian sẵn sàng nhưng chưa rời G1 | Từ lúc đủ mọi điều kiện đến sự kiện rời G1, tách khoảng bị chặn lại | Không quy toàn bộ cho điều phối nếu quyền đã bị thu hồi giữa chừng |
| Tồn tại G1 | Kiện thực nhận trừ kiện đã chuyển quyền giữ hoặc rời theo định nghĩa tồn của báo cáo | Không lấy số kiện được phép làm số kiện đã ra |

Các khoảng chờ có thể chồng lấn. Một kiện chờ hồ sơ 4 giờ và kiểm tra 3 giờ trong cùng khoảng 5 giờ không mặc nhiên có tổng thời gian lưu 7 giờ. Muốn tính thời gian lưu phải dùng mốc nhận và mốc ra phù hợp; muốn phân tích nguyên nhân phải xử lý phần giao nhau rõ ràng.

## 9. Tiêu chí nghiệm thu trọng tâm

Các tiêu chí dưới đây dùng bộ quy tắc giả định tại G1, không phải bộ kiểm thử thủ tục pháp lý.

| Mã | Điều kiện ban đầu và hành động | Kết quả phải quan sát được |
|---|---|---|
| AC-01 | Một kiện thiếu hồ sơ và có yêu cầu kiểm tra chưa xong; mở màn hình xử lý | Hiển thị cả hai nguyên nhân, người xử lý và không cho xác nhận xuất |
| AC-02 | Nhận tài liệu bổ sung nhưng chưa có kết quả xác minh | Lưu được tài liệu và phiên bản; hồ sơ vẫn chờ xác minh; quyền xuất không tự bật |
| AC-03 | Hồ sơ đạt, kiểm tra đạt, chưa có bản cho phép | Hiện “chờ xác nhận cho phép”; không chuyển thành đã được phép đi tiếp |
| AC-04 | Có quyền chỉ cho P-71A; quét P-71B để xuất cùng W-71 | Chặn P-71B, nêu sai phạm vi; không đánh dấu cả vận đơn đã được phép |
| AC-05 | P-71A đủ điều kiện; hai bên xác nhận bàn giao một kiện trong W-71 | Cho lập bàn giao một phần theo quy tắc; số kiện bàn giao bằng 1; P-71B vẫn ở G1 |
| AC-06 | Cùng sự kiện xác nhận bàn giao được nguồn gửi lại | Không tăng số kiện hoặc tạo bàn giao thứ hai; có dấu vết nhận lặp |
| AC-07 | Hai lần quét cùng kiện là hai quan sát khác nhau, một tại ô lưu giữ và một tại cổng | Giữ được cả hai quan sát hợp lệ; không gộp mù vì trùng mã kiện |
| AC-08 | Nhận bản thu hồi rồi mới nhận bản cho phép cũ có quan hệ rõ ràng | Quyền vẫn bị thu hồi; bản cũ không mở xuất trở lại |
| AC-09 | Không xác định được thứ tự hai bản xác nhận mâu thuẫn | Tạo việc xác minh, giữ chặn, không tự chọn theo giờ nhận |
| AC-10 | Thiết bị mất kết nối khi quét cổng | Chỉ lưu thao tác tạm nếu được hỗ trợ; không thông báo đã xuất; khi đồng bộ không tự phê duyệt lùi thời gian |
| AC-11 | Quyền bị thu hồi sau khi in bảng kê nhưng trước lúc xác nhận xuất | Kiểm tra lại thấy quyền không còn; chặn xuất dù bảng kê đã in |
| AC-12 | Bản thu hồi đến sau khi đã bàn giao | Giữ lịch sử bàn giao, ghi nhận ngoại lệ và bên đang giữ hàng; không xóa sự kiện cũ |
| AC-13 | Hết hạn xử lý nội bộ nhưng chưa đủ hồ sơ | Cảnh báo quá hạn và chuyển cấp đúng trách nhiệm; không tự cho đi tiếp |
| AC-14 | Quyền cho phép chuyển trong G1, nhân viên yêu cầu rời G1 đến B1 | Từ chối vì khác hành động hoặc chặng; giữ đúng phạm vi cho phép ban đầu |
| AC-15 | P-82A có POD và ghi thu 350.000 T; bảng kê xác nhận 330.000 T, P-82B chưa giao | Đơn giao một phần; mở lệch 20.000 T cho lần giao; không gộp 250.000 T chưa phát sinh thu thành chênh lệch đối soát |

Ngoài kết quả trên màn hình, nghiệm thu cần kiểm tra dấu vết: sự kiện nguồn nào được áp dụng, bản nào bị coi là lặp hoặc mâu thuẫn, phiên bản quyền được dùng lúc xác nhận và trách nhiệm giữ kiện sau thao tác. Không chỉ nghiệm thu bằng một nhãn màu xanh.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Một kiện chỉ được chọn một nhãn chờ hồ sơ hoặc chờ kiểm tra | Mô hình coi các nguyên nhân là loại trừ nhau; giải quyết xong một việc làm nhân viên tưởng hết chặn | Lưu tập nguyên nhân độc lập, người xử lý và bằng chứng kết thúc từng nguyên nhân; nhãn chính chỉ là cách trình bày |
| Tải D-B2 lên là chuyển hồ sơ sang đạt | Trộn tiếp nhận với xác minh; phiên bản sai vẫn có thể được dùng để xin xuất | Tách sự kiện nhận tệp và kết quả xác minh; chỉ cập nhật D khi người đúng vai trò xác nhận đúng phiên bản |
| Kiểm tra đạt là bật quyền xuất | Coi kết quả nội dung như quyền cho một hành động; hàng bị xuất khi chưa có bản cho phép | Giữ I và G độc lập; I đạt nhưng G chưa có phải hiện chờ quyền, không mở nút xác nhận |
| G-A1 cho P-71A nhưng đánh dấu cả W-71 được đi tiếp | Dùng vận đơn làm đơn vị quyết định thay cho kiện; P-71B có thể bị đưa vào bảng kê xuất sai | Đối chiếu danh sách kiện và chặng của quyền; tổng hợp theo số kiện, chỉ chọn kiện đủ điều kiện vào bàn giao thực tế |
| Bản cho phép nhận sau ghi đè bản thu hồi nhận trước | Dùng thứ tự nhận thay cho quan hệ nguồn; mở lại một quyền đã bị thu hồi | Đối chiếu bản bị thu hồi, phiên bản và hiệu lực; nếu chưa phân xử được thì giữ chặn, mở xác minh |
| Thiết bị mất mạng nhưng vẫn báo đã xuất do có bản cho phép lưu tạm | Không biết có thu hồi mới hay không; người vận hành tưởng đã chuyển trách nhiệm thành công | Trong chính sách của bài, chỉ lưu quan sát chưa xác nhận; nối mạng kiểm tra lại trước xác nhận, không biến đồng bộ thành phê duyệt lùi ngày |
| Một POD làm đóng cả đơn và xóa lệch COD | Trộn kiện thực giao, lần giao và đối soát tiền; mất dấu kiện chưa giao hoặc khoản lệch tiền | Gắn POD với kiện và lần giao; tính lệch ghi thu so với bảng kê riêng, giữ trạng thái giao một phần và việc xác minh COD độc lập |

## Bài thực hành

Bốn bài là các tình huống độc lập. Mọi mã, tuyến, mốc giờ và đơn vị tiền dưới đây đều giả định; không cộng hàng hoặc tiền giữa các bài. Áp dụng quy tắc D và I và G và không H và P của bài học, không có quyền ngoại tuyến.

### Bài 1 — Phân loại điều kiện cơ bản

W-104 gồm P-104A và P-104B, đều do G1 giữ, đã đối chiếu đúng mã và đủ điều kiện bàn giao vật lý. Không có yêu cầu giữ chung vận đơn và không có COD.

| Kiện | Hồ sơ | Kiểm tra | Quyền cho G1 → B1 | Chặn khác |
|---|---|---|---|---|
| P-104A | D-104A đã xác minh đạt | I-104A xác nhận không cần kiểm tra đúng phạm vi | G-104A còn hiệu lực, đúng kiện | Không |
| P-104B | Đã nhận D-104B, chưa xác minh | I-104B đang chờ thực hiện | Chưa có | Không |

**Đầu ra:** lập bảng năm điều kiện cho từng kiện, kết luận kiện nào có thể đưa vào bàn giao thực tế và viết một dòng tổng hợp W-104 trước khi có xác nhận bàn giao. Nêu việc tiếp theo và đầu mối xử lý cho B.

### Bài 2 — Bảng kê in sẵn và thiết bị mất kết nối

P-105A thuộc W-105 có hồ sơ đạt, kiểm tra đạt, không chặn khác và do G1 giữ. G-105A chỉ có hiệu lực đến 09:30 của ngày giả định đang xét cho G1 → B1. Lúc 09:25 nhân viên in bảng kê dự kiến H-105A. Lúc 09:35 thiết bị không kết nối được nguồn quyền và lưu quan sát quét E-105A với kết quả chưa xác nhận; hàng chưa được bàn giao hay dịch chuyển. Lúc 09:40 nối mạng lại, nguồn xác nhận G-105A đã hết hiệu lực lúc 09:30; thiết bị gửi hai lần cùng E-105A. Không có bản cho phép mới.

**Đầu ra:** viết bốn dòng đối chiếu tại 09:25, 09:35, lần đồng bộ đầu và lần gửi lại; mỗi dòng có trạng thái quyền, trạng thái bàn giao và kết quả xử lý. Nêu bằng chứng cần có trước một lần xác nhận bàn giao mới, không tự giả định quyền được gia hạn.

### Bài 3 — Thu hồi đến trước bản cho phép và quét trùng

Tình huống độc lập tại G1: vận đơn W-93 gồm ba kiện vật dụng thông thường P-93A, P-93B, P-93C. Cả ba đã được thực nhận tại G1. Bộ quy tắc cho phép bàn giao từng kiện nếu đủ điều kiện; không có COD.

- P-93A: hồ sơ đạt, kết quả xác nhận không cần kiểm tra, bản cho phép G-93A có hiệu lực cho G1 → B1, không còn chặn khác.
- P-93B: hồ sơ đã nhận nhưng chưa xác minh; kiểm tra đạt; bản cho phép chưa có.
- P-93C: hồ sơ đạt, kiểm tra đạt. Nguồn phát hành G-93C rồi R-93C thu hồi G-93C; quan hệ này được xác nhận. Hệ thống nhận R-93C trước, nhận G-93C sau.
- Nhân viên lập bảng kê dự kiến cả ba kiện. Thiết bị gửi hai lần cùng sự kiện quét P-93A, chưa có xác nhận bàn giao từ hai bên.

Hãy xác định:

1. Kiện nào đủ điều kiện xác nhận xuất và cần sửa bảng kê thế nào?
2. Nhãn cùng nguyên nhân chờ của từng kiện là gì?
3. Số kiện được phép đi tiếp, số kiện đã bàn giao và số kiện còn thực tế ở G1 có bằng nhau không?
4. Hai lần gửi sự kiện quét P-93A có tạo hai kiện đã xử lý không?
5. Cần thêm bằng chứng nào để báo cáo “đã bàn giao một phần”?

**Đầu ra:** bảng kết luận theo ba kiện, bảng kê được chọn lại, ba số đếm và danh sách bằng chứng còn thiếu theo năm yêu cầu trên.

### Bài 4 — Thiết kế nghiệm thu giao một phần và đối soát COD

O-106 có hai kiện P-106A và P-106B thuộc W-106; cả hai đã qua G1 với quyền và bàn giao hợp lệ, không có bản thu hồi. Hợp đồng giả định cho phép giao và thu COD từng kiện: A là 540.000 T, B là 360.000 T, tổng 900.000 T. Lần giao L-106A có POD xác nhận chỉ giao A và ghi thu 540.000 T; B chưa có lần giao hay POD. Bảng kê K-106 xác nhận đối soát 515.000 T cho giao dịch thu của L-106A. Cùng sự kiện xác nhận K-106 từ cùng nguồn được gửi lại một lần; không có giao dịch thu bổ sung hay hoàn tiền.

**Đầu ra:** xác định trạng thái A, B và O-106; tính số COD chưa phát sinh thu theo dữ kiện, số chênh đối soát và số đã được bảng kê xác nhận. Viết bốn tiêu chí Given–When–Then bao phủ giao một phần, lệch tiền, nhận lặp bảng kê và việc không dùng POD thay quyền tại G1. Không tự quy khoản chênh thành nợ thêm của khách.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Kiện | D | I | G | H | P | Kết luận |
|---|---|---|---|---|---|---|
| P-104A | Đạt | Đạt: không cần kiểm tra, có căn cứ | Có hiệu lực | Không | Có | Đủ điều kiện, có thể chọn vào bàn giao rồi kiểm tra lại tại lúc xác nhận |
| P-104B | Chưa đạt | Đang chờ | Chưa có | Không | Có | Không xác nhận xuất |

W-104: 1/2 kiện đủ điều kiện, 0/2 đã bàn giao, 2/2 vẫn do G1 giữ. B cần nhóm hồ sơ xác minh D-104B, đầu mối kiểm tra hoàn tất I-104B và đầu mối có thẩm quyền xác nhận quyền đúng phạm vi khi đủ điều kiện. Không mặc định xong hai việc đầu là có quyền; các điều kiện độc lập.

### Bài 2

| Mốc xử lý | Quyền | Bàn giao | Kết quả |
|---|---|---|---|
| 09:25 | Còn hiệu lực theo dữ kiện | Chưa có | H-105A chỉ là bảng kê dự kiến; in không làm chuyển trách nhiệm |
| 09:35 | Bản đã biết chỉ có hiệu lực đến 09:30; không kiểm tra trực tuyến được trạng thái hiện hành | Chưa có | Không xác nhận; E-105A chỉ là quan sát lưu tạm, không dùng bản đã quá hạn |
| Đồng bộ đầu lúc 09:40 | Nguồn xác nhận đã hết hiệu lực | Chưa có | Lưu E-105A với thời điểm quan sát gốc; giữ chặn xuất, không biến sự kiện thành bàn giao |
| Gửi lại E-105A | Không đổi | Vẫn chưa có | Nhận diện cùng định danh và nguồn; không thêm quan sát nghiệp vụ hoặc thêm kiện đã bàn giao, giữ dấu tiếp nhận lặp |

Muốn xác nhận mới phải có quyền mới còn hiệu lực cho đúng kiện và chặng, các điều kiện D/I/không H/P vẫn đạt tại thời điểm đó, đối chiếu bảng kê và xác nhận thực nhận của hai bên. Không sửa giờ quét thành 09:25 để dùng lại G-105A vì như vậy làm sai lịch sử và hiệu lực quyết định.

### Bài 3

1. Chỉ P-93A đủ điều kiện. Bảng kê bàn giao thực tế chỉ được chọn kiện đủ điều kiện; B và C phải loại khỏi lần bàn giao này, giữ lý do rõ ràng. Không sửa dữ liệu hồ sơ hay quyền để khớp bảng kê dự kiến.
2. A đủ điều kiện cho G1 → B1; B chờ xác minh hồ sơ và chờ quyền; C không được xuất vì bản cho phép đã bị thu hồi. Việc G-93C đến sau không làm nó có hiệu lực trở lại.
3. Có 1/3 kiện đủ điều kiện, 0/3 kiện đã xác nhận bàn giao và 3/3 kiện đang thực tế ở G1 theo dữ kiện đề. Chưa có bằng chứng cho chuyển trách nhiệm hay rời kho.
4. Không. Cùng định danh sự kiện chỉ được áp dụng nghiệp vụ một lần. Nhật ký vẫn có thể lưu dấu vết hai lần tiếp nhận thông điệp.
5. Cần xác nhận bàn giao có danh sách P-93A thực nhận, hai bên, thời điểm và ngoại lệ nếu có. Nếu muốn báo cáo “đã rời G1”, cần thêm bằng chứng rời điểm nối theo quy trình; không lấy sự kiện quét dự kiến để thay thế.

Bảng kê được chọn lại chỉ có P-93A. Bảng kết luận theo kiện là: A đủ điều kiện; B còn thiếu kết quả xác minh hồ sơ và quyền; C có quyền đã bị thu hồi. Ba số đếm khác nhau vì điều kiện sẵn sàng, chuyển trách nhiệm và hiện diện vật lý là ba lớp dữ liệu riêng.

### Bài 4

A đã giao theo POD của L-106A; B chưa giao; O-106 giao một phần. Bảng kê xác nhận 515.000 T, chênh giữa ghi thu và xác nhận là 540.000 − 515.000 = **25.000 T** cần xác minh; COD 360.000 T phân bổ cho B chưa phát sinh thu theo dữ kiện. Không cộng 360.000 T và 25.000 T thành một khoản cùng loại, cũng không kết luận nguyên nhân chênh khi chưa có bằng chứng.

1. **Given** POD chỉ bao phủ P-106A; **When** cập nhật L-106A; **Then** A đã giao, B chưa giao và O-106 giao một phần. Phạm vi POD quyết định phạm vi hoàn tất, không phải chỉ mã đơn.
2. **Given** ghi thu 540.000 T và K-106 xác nhận 515.000 T; **When** đối chiếu giao dịch L-106A; **Then** mở chênh 25.000 T với tham chiếu hai bằng chứng, không tự tăng nghĩa vụ khách hoặc xóa POD. Đối soát tiền không thay đổi sự thật đã giao hàng.
3. **Given** sự kiện K-106 đã áp dụng; **When** cùng nguồn gửi lại cùng định danh; **Then** tổng xác nhận vẫn là 515.000 T, có dấu vết nhận lặp. Đây là gửi lại chứ không phải giao dịch tiền thứ hai.
4. **Given** quyền và bàn giao tại G1 đã được lưu đúng phạm vi; **When** nhận POD L-106A; **Then** liên kết POD vào chuỗi lần giao, giữ nguyên căn cứ lịch sử ở G1, không tạo hoặc thay thế quyền bằng POD. Bằng chứng giao cuối không có chức năng phê duyệt chặng trước.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không thấy sự kiện kiểm tra chưa đủ để kết luận kiện không cần kiểm tra?
2. Một bản cho phép chuyển kiện tới khu kiểm tra trong G1 có dùng để xuất G1 → B1 được không? Trường nào cần đối chiếu?
3. Một kiện xuất hiện đồng thời trong hàng đợi chờ hồ sơ và chờ kiểm tra có làm tổng tồn vật lý tăng hai lần không? Vì sao?
4. POD và xác nhận bàn giao tại G1 trả lời hai câu hỏi trách nhiệm khác nhau như thế nào?
5. Vì sao cần lưu cả thời điểm thực hiện và thời điểm hệ thống nhận sự kiện, thay vì chỉ giữ một mốc?
6. Nếu bản thu hồi đến sau bàn giao, vì sao không sửa trạng thái lịch sử thành chưa từng bàn giao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Thiếu sự kiện có thể do chưa xác định yêu cầu, chưa thực hiện hoặc chưa đồng bộ. Kết luận không cần kiểm tra phải có nguồn và phạm vi được xác nhận; sự im lặng không phải bằng chứng đạt điều kiện I.
2. Không. Cần đối chiếu mã kiện, hành động, điểm đi–điểm đến hoặc chặng và hiệu lực. Quyền cho chuyển nội bộ không bao phủ rời G1, dù cùng một kiện.
3. Không. Hai hàng đợi thể hiện hai việc đang mở trên cùng đối tượng; tổng tồn đếm mã kiện duy nhất theo định nghĩa tồn. Cộng thẳng hai hàng đợi sẽ đếm lặp và làm sai nhu cầu diện tích kho.
4. Xác nhận bàn giao G1 cho biết ai nhận kiện ở chặng nối và khi nào chuyển trách nhiệm giữ hàng theo quy trình. POD gắn với lần giao và đối tượng thực giao ở chặng cuối; không dùng bằng chứng sau để lấp thiếu xác nhận trước.
5. Thời điểm thực hiện mô tả diễn biến thực tế, thời điểm nhận cho biết hệ thống biết sự việc khi nào và độ trễ đồng bộ. Cần cả hai để tái dựng trách nhiệm; hiệu lực quyền vẫn phải xét thêm quan hệ nguồn, phiên bản và thời điểm hiệu lực, không chỉ chọn đồng hồ lớn nhất.
6. Việc đã bàn giao là sự kiện có bằng chứng, không bị xóa bởi tin đến sau. Phải giữ lịch sử, xác định bên đang giữ kiện và mở ngoại lệ theo phạm vi, hiệu lực thu hồi; sửa lịch sử sẽ che mất sai lệch và làm hỏng đối chiếu trách nhiệm.

</details>

## Checklist nghiệm thu

- [ ] Kiểm thử một kiện đồng thời chờ hồ sơ và kiểm tra; cả hai nguyên nhân, người xử lý và việc tiếp theo đều hiển thị.
- [ ] Nhận tệp mới không tự hoàn tất hồ sơ; chỉ phiên bản được xác minh đúng vai trò mới làm D đạt.
- [ ] Kết luận không cần kiểm tra có nguồn và phạm vi; thiếu sự kiện không tự làm I đạt.
- [ ] Quyết định xuất đối chiếu đủ D/I/G/không H/P cho đúng kiện và hành động tại lúc xác nhận, không chỉ lúc in bảng kê.
- [ ] Thử quyền chỉ cho một kiện hoặc chặng nội bộ; hệ thống không mở quyền cho kiện khác hay chặng G1 → B1 ngoài phạm vi.
- [ ] Thử bàn giao một phần: bảng kê thực nhận, tổng hợp vận đơn và bên giữ kiện còn lại đều khớp; chưa có bằng chứng rời thì chưa báo đã rời G1.
- [ ] Gửi lại cùng định danh sự kiện từ cùng nguồn không tăng số kiện, số lần bàn giao hoặc số tiền; hai quan sát hợp lệ khác nhau vẫn được giữ.
- [ ] Nhận bản thu hồi trước bản cho phép cũ không mở lại quyền; xung đột chưa phân xử được giữ chặn và có việc xác minh.
- [ ] Mất kết nối chỉ lưu quan sát chưa xác nhận trong chính sách của bài; nối lại không tạo xác nhận lùi ngày hoặc dùng quyền hết hiệu lực.
- [ ] Thu hồi đến sau bàn giao giữ nguyên lịch sử, tạo ngoại lệ có đầu mối và đối chiếu bên thực giữ kiện.
- [ ] POD chỉ cập nhật kiện và lần giao trong phạm vi; COD chưa thu của kiện chưa giao tách khỏi lệch giữa ghi thu và bảng kê xác nhận.
- [ ] Dấu vết truy ra sự kiện nguồn, phiên bản bằng chứng, vai trò quyết định, thời điểm thực hiện, thời điểm nhận và phạm vi quyền cho từng lần xác nhận.

## Kết luận

“Chờ hồ sơ”, “chờ kiểm tra” và “đã được phép đi tiếp” trả lời ba câu hỏi khác nhau. Mô hình tốt giữ riêng nguyên nhân chặn, bằng chứng đạt điều kiện, phạm vi quyền và sự kiện dịch chuyển thực tế. Phân tích đúng ở cấp kiện giúp xuất một phần mà không mở nhầm cả vận đơn; nhật ký có nguồn, phiên bản và thời điểm giúp xử lý quét trùng, cập nhật muộn và mất kết nối mà không làm sai lịch sử. POD và bảng kê COD tiếp nối chuỗi trách nhiệm ở chặng cuối, nhưng không thay thế bằng chứng cho phép đi tiếp tại điểm nối.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây dùng để tra khái niệm và mô hình dữ liệu; không biến bộ quy tắc giả định tại G1 thành hướng dẫn thủ tục hiện hành của một quốc gia. Khi áp dụng thực tế, đơn vị có trách nhiệm phải xác nhận phạm vi và hiệu lực của từng nguồn quyền.

1. [World Customs Organization — Revised Kyoto Convention](https://www.wcoomd.org/): tra General Annex, Chapter 2 về thuật ngữ và Chapter 3 về thủ tục, clearance và release; dùng để nhận diện sự khác nhau giữa xử lý hồ sơ, kiểm tra và quyền cho hàng đi tiếp, không suy từ một thao tác nội bộ thành quyết định có thẩm quyền.
2. [UNECE / UN/CEFACT — Recommendation No. 33, Single Window](https://unece.org/): tra cơ chế tiếp nhận thông tin, tài liệu qua đầu mối một cửa; dùng để phân biệt việc nộp hoặc tiếp nhận dữ liệu với kết quả xác nhận của bên có trách nhiệm trong luồng xuyên biên giới.
3. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/): tra mô hình sự kiện quan sát hàng hóa, thời điểm, vị trí, bước nghiệp vụ và trạng thái; dùng khi đặc tả nhật ký quét, liên kết đối tượng và các bước bàn giao thay vì gom mọi dấu vết thành một trạng thái hoàn tất.
