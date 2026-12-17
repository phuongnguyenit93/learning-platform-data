# Điều kiện đưa kiện vào khu chờ xuất

> **Trọng tâm:** xác định điều kiện cho phép từng kiện đi vào đúng khu chờ xuất và bằng chứng khép kín lần chuyển. **Nguyên tắc cốt lõi:** quyền được chuyển, hiện diện vật lý và xác nhận nhận hợp lệ là ba điều khác nhau; không dùng một lần quét để suy ra kiện đã rời kho, đã giao hàng hoặc đã thu COD.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt quyền chuyển, quan sát hiện diện và xác nhận nhận hợp lệ ở cấp kiện, vận đơn và đơn hàng.
- Lập bảng điều kiện cho phép, chờ hoặc chặn theo nhãn, lệnh giữ, tuyến, đích và thời hạn hiệu lực.
- Tính khả năng tiếp nhận theo vị trí, khối lượng và thể tích mà không đếm trùng phần giữ chỗ với phần đang sử dụng.
- Xử lý nhật ký quét trùng, sai thứ tự và đồng bộ ngoại tuyến mà vẫn giữ bằng chứng và trách nhiệm với kiện.
- Viết tiêu chí nghiệm thu cho tập kết một phần, thay đổi điều kiện và các tác động không được phát sinh lên kết quả giao hoặc tiền COD.

Trong nghiệp vụ xuất kho, khu chờ xuất là điểm tập kết có kiểm soát giữa công đoạn hoàn tất xử lý trong kho và công đoạn bàn giao để xếp hàng lên phương tiện. Một kiện đang nằm gần cửa xuất chưa chắc đã được phép xuất; một kiện đã có tên trong kế hoạch chuyến chưa chắc đã sẵn sàng để đưa tới cửa xuất. Nếu gộp hai điều này, kho có thể đưa hàng thiếu kiểm đếm, hàng sai tuyến hoặc hàng đang bị giữ vào cùng luồng với hàng hợp lệ.

Bài học tập trung vào việc phân tích **cổng nghiệp vụ cho phép đưa từng kiện vào khu chờ xuất**, bằng chứng xác nhận kiện thực sự được tiếp nhận tại đó và cách xử lý khi điều kiện thay đổi. Các quy tắc về thời hạn, sức chứa và thẩm quyền trong ví dụ là giả định của một kho vận chuyển hàng thông thường, không phải chuẩn áp dụng chung cho mọi doanh nghiệp.

## 1. Đặt đúng ranh giới của quyết định

Câu hỏi cần trả lời không chỉ là “kiện này đã đóng gói xong chưa?” mà là:

> Với thông tin và quyền xử lý đang có hiệu lực, kiện cụ thể này có được chuyển từ vị trí hiện tại đến đúng khu chờ xuất dự kiến, trong khoảng thời gian này, và ai chịu trách nhiệm cho đến khi bên nhận xác nhận?

Cần tách ba quyết định:

1. **Cho phép lập hoặc thực hiện việc chuyển kiện:** kiểm tra kiện, đích đến, thời hạn, sức chứa và các lệnh giữ.
2. **Xác nhận tiếp nhận vào khu chờ xuất:** đối chiếu kiện thực tế với lệnh chuyển và ghi nhận người nhận trách nhiệm tại đích.
3. **Cho phép xếp lên phương tiện và bàn giao xuất kho:** một cổng tiếp theo, có thể cần đối soát bảng kê, phương tiện, người nhận bàn giao và điều kiện chuyến.

Không dùng kết quả của quyết định trước để suy ra quyết định sau. Một kiện được phép di chuyển nhưng chưa có bằng chứng nhận tại đích không được tính là đã được khu chờ xuất tiếp nhận. Một kiện được tiếp nhận vào khu chờ xuất cũng chưa đồng nghĩa đã rời kho.

| Sự việc ghi nhận | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Kế hoạch chuyến có mã kiện | Kiện được dự kiến đi cùng một luồng vận chuyển | Kiện đã đóng gói xong hoặc đã nằm ở khu chờ xuất |
| Có lệnh chuyển hợp lệ | Có quyền thực hiện một lần chuyển trong phạm vi được duyệt | Việc chuyển đã xảy ra |
| Nhân viên quét mã tại nguồn | Có một quan sát hoặc một bước xác nhận ở nguồn | Đích đã nhận kiện |
| Khu chờ xuất nhận và đối chiếu thành công | Kiện đã vào khu chờ xuất theo quy trình quy định | Kiện đã được xếp xe, giao cho khách hoặc đã thu COD |
| Bảng kê dự kiến được in | Có phiên bản tài liệu để tổ chức công việc | Mọi dòng trong bảng kê đều là hàng hiện diện thực tế |

Khi khảo sát, BA cần chỉ rõ thời điểm nào là sự kiện nghiệp vụ và thời điểm nào chỉ là thao tác chuẩn bị. Đây là cơ sở để không đánh giá tiến độ xuất kho bằng số nhãn đã in hoặc số lệnh chuyển đã phát hành.

## 2. Xác định đúng đơn vị được xét điều kiện

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao không thay thế cho nhau

- **Đơn hàng** mô tả nhu cầu thương mại: mặt hàng, số lượng, người mua, cam kết và nghĩa vụ thanh toán. Một đơn có thể tách thành nhiều phần thực hiện.
- **Kiện hàng** là đơn vị vật lý được nhận diện và di chuyển trong kho. Cổng vào khu chờ xuất cần biết chính xác kiện nào được phép đi, không chỉ biết đơn hàng nào đã được duyệt.
- **Vận đơn** là hồ sơ hoặc mã theo dõi của nghiệp vụ vận chuyển theo mô hình của doanh nghiệp. Một vận đơn có thể gắn với một hoặc nhiều kiện nếu mô hình đó cho phép; phải xác định quan hệ này trong dữ liệu thực tế, không mặc định luôn là một-một.
- **Lần giao** là một lần thực hiện giao nhận ở chặng đến, có kết quả, thời điểm và bằng chứng riêng. Đưa kiện vào khu chờ xuất không tạo ra kết quả “giao thành công” cho một lần giao.

Ví dụ, đơn DH-731 có bốn kiện K1, K2, K3, K4. Vận đơn VD-731A chứa K1, K2; vận đơn VD-731B chứa K3, K4. K1 hoàn tất nhưng K2 đang chờ sửa nhãn thì không được lấy trạng thái “đơn đã đóng gói” để đưa cả hai kiện vào khu chờ xuất.

Nếu doanh nghiệp không cho xuất tách vận đơn, K1 có thể đạt điều kiện **ở cấp kiện** nhưng vẫn chưa được chuyển vì **điều kiện nhóm** chưa đạt. Nếu được tập kết tách nhưng không được xếp xe tách, K1 có thể vào khu chờ xuất trước, với dấu hiệu “chưa đủ bộ để bàn giao”. Hai chính sách này khác nhau và phải được xác nhận, không được tự suy ra từ việc hai kiện dùng chung vận đơn.

### 2.2. Phạm vi “sẵn sàng” phải có ngữ cảnh

Một câu xác nhận đủ dùng có dạng:

> K1 được phép chuyển từ PACK-02 đến STG-R17 cho kế hoạch R17 phiên bản 5, dùng nhãn phiên bản 2, theo lệnh MV-101 còn hiệu lực; đích đã được giữ chỗ theo chính sách sức chứa của kho.

Câu “K1 sẵn sàng” thiếu tuyến, vị trí, phiên bản và thời hạn sẽ rất nhanh mất ý nghĩa khi chuyến bị đổi, nhãn được in lại hoặc khu tập kết đóng nhận hàng. Trạng thái sẵn sàng không phải chứng nhận vĩnh viễn gắn với mã kiện.

## 3. Các nhóm điều kiện cần phân tích

Một cổng tốt phải kiểm tra cả kiện lẫn môi trường tiếp nhận. Chỉ kiểm tra mặt hàng và nhãn là chưa đủ.

### 3.1. Nhận diện kiện và dữ liệu đang có hiệu lực

Cần nhận diện được duy nhất kiện cần di chuyển, liên kết với đúng nội dung đóng gói và hồ sơ vận chuyển hiện hành. Những câu hỏi thực tế gồm:

- Mã trên kiện có đọc được và có trùng với mã đã cấp cho kiện khác không?
- Nhãn đang gắn có phải nhãn còn hiệu lực sau lần đổi địa chỉ, đổi tuyến hoặc tách kiện không?
- Nếu đã thay nhãn, nhãn cũ được vô hiệu hóa và xử lý vật lý ra sao để không quét nhầm?
- Mã kiện có còn hoạt động, hay đã bị hủy vì đóng gói lại và sinh kiện thay thế?
- Các số lượng, khối lượng, thể tích và đơn vị đo cần cho việc nhận hàng đã được xác nhận chưa?

Không nên quy định “có bản in nhãn là đủ”. Bản in có thể đúng về hình thức nhưng chứa thông tin đã hết hiệu lực. Ngược lại, mất kết nối với dịch vụ in không tự chứng minh hàng sai; đó là một tình huống cần cơ chế xác minh phù hợp, không phải lý do để nhân viên tự tạo mã khác.

### 3.2. Hoàn tất xử lý vật lý và đối chiếu nội dung

Đối với hàng thông thường trong bài này, điều kiện có thể bao gồm hoàn tất lấy hàng, kiểm đếm, đóng gói, đóng kín và dán nhãn theo quy trình nội bộ. Cần xác định chính xác:

- Sai lệch số lượng nào phải xử lý trước khi tập kết?
- Ai xác nhận đóng gói hoàn tất và bằng chứng nào chứng minh việc đó?
- Một thùng bị rách, bung băng dính hoặc không khớp thông tin cân có cần quay lại xử lý không?
- Nếu mở kiện để kiểm tra lại, xác nhận đóng gói cũ có còn hiệu lực không?
- Những khác biệt nào được chấp nhận bằng phê duyệt, ai có quyền phê duyệt và trong giới hạn nào?

Không biến mọi sai số thành một quyền “bỏ qua cảnh báo”. Ví dụ, thiếu một mặt hàng theo danh sách đóng gói khác bản chất với chênh lệch nhỏ do làm tròn khối lượng. Mỗi loại sai lệch cần lý do, người quyết định và hậu quả rõ ràng.

### 3.3. Chỉ định vận chuyển và điều kiện tuyến

Kiện cần có đích tập kết phù hợp với kế hoạch đang có hiệu lực: tuyến, nhóm chuyến, dịch vụ hoặc cửa xuất theo cách tổ chức của kho. Phải làm rõ trường hợp chưa gán phương tiện nhưng đã cho tập kết theo tuyến, và trường hợp chỉ được tập kết khi chuyến cụ thể được xác nhận.

Các điểm cần kiểm tra gồm:

- Tuyến và khu chờ xuất có tương thích với điểm đến và dịch vụ của kiện không?
- Kế hoạch bị đổi sau khi lệnh chuyển được cấp thì lệnh còn hiệu lực đến đâu?
- Mốc đóng nhận hàng đã qua chưa? Ngoại lệ quá mốc do ai duyệt?
- Khu chờ xuất có đang mở nhận cho luồng đó không?
- Có được gom kiện của nhiều vận đơn tại cùng vị trí, và phân biệt chúng bằng cách nào?

“Chưa có xe” không tự động là một câu trả lời chung. Một kho có thể cho tập kết theo tuyến trước khi điều xe; kho khác chỉ cho nhận khi cửa và chuyến đã sẵn sàng. BA phải mô tả chính sách thật, rồi xác định rủi ro tồn đọng tương ứng.

### 3.4. Lệnh giữ, quyền xuất và hồ sơ đi kèm

Trước khi di chuyển, cần kiểm tra các lệnh giữ có liên quan, chẳng hạn chờ xử lý thiếu hàng, chờ khách xác nhận địa chỉ, chờ giải quyết sai lệch hoặc tạm dừng theo yêu cầu có thẩm quyền. Với mỗi loại giữ, phải biết:

- Lệnh giữ áp dụng cho đơn hàng, vận đơn, kiện hay một phần nội dung?
- Lệnh chặn việc tập kết, chặn xếp xe hay chỉ chặn bàn giao ra khỏi kho?
- Ai được gỡ giữ, và cần bằng chứng gì?
- Khi gỡ giữ, kiện có cần chạy lại các kiểm tra khác không?

Một lệnh giữ bị gỡ không làm sống lại một kế hoạch tuyến đã hủy. Tương tự, một người có quyền đổi vị trí không mặc nhiên có quyền giải phóng kiện khỏi lệnh giữ. Quyền di chuyển vật lý và quyền quyết định xuất cần được phân định.

Hồ sơ đi kèm cũng phải được gọi đúng tên và trạng thái. Bản kê dự kiến có thể đủ để tổ chức tập kết nhưng không đủ cho một bước bàn giao chính thức. Không yêu cầu một chứng từ ở sai thời điểm chỉ vì bước sau cũng dùng chứng từ đó.

### 3.5. Vị trí nguồn, trách nhiệm và khả năng tiếp nhận

Hệ thống cần biết kiện đang ở đâu theo thông tin đã xác nhận gần nhất, ai đang giữ trách nhiệm và lệnh nào được phép di chuyển kiện đó. Tại đích, cần kiểm tra sức chứa, điều kiện mở nhận và quy tắc phân khu.

Sức chứa có thể được quản lý bằng số vị trí, khối lượng, thể tích hoặc tổ hợp các giới hạn. Đơn vị phải thống nhất, và kiện lớn có thể chiếm nhiều hơn một vị trí chuẩn. Không được dùng phép đếm “còn hai ô thì nhận hai kiện” nếu một kiện cần hai ô hoặc khu đó đã được giữ chỗ cho công việc khác.

Cũng không nên cấp hai lệnh di chuyển đang hoạt động cho cùng một kiện chỉ vì hai nhân viên cùng thấy vị trí còn trống. Kết quả nghiệp vụ mong muốn là một lần chuyển hợp lệ có nguồn, đích, người thực hiện và khả năng tiếp nhận đã được kiểm soát.

## 4. Thiết kế quyết định cho phép, chờ và chặn

Một cờ đúng/sai thường không đủ để nhân viên xử lý. Có thể phân loại kết quả kiểm tra theo bốn nhóm dưới đây. Tên gọi chỉ là ví dụ, cần thống nhất với vận hành.

| Kết quả | Ý nghĩa nghiệp vụ | Hành động được phép |
|---|---|---|
| Cho phép | Các điều kiện hiện tại đạt cho lần chuyển được chỉ định | Tạo hoặc thực hiện lệnh chuyển trong phạm vi và thời hạn cho phép |
| Chờ điều kiện | Chưa có yếu tố cần thiết nhưng chưa xác định hàng sai | Chờ bổ sung kế hoạch, chỗ tiếp nhận hoặc xác nhận; không tự đưa vào luồng hợp lệ |
| Bị giữ | Có quyết định hoặc sai lệch cần người có thẩm quyền giải quyết | Chuyển xử lý ngoại lệ theo quy trình, không vượt cổng bằng thao tác quét lại |
| Không hợp lệ với yêu cầu này | Mã, tuyến, vị trí hoặc phiên bản không phù hợp | Từ chối yêu cầu cụ thể, nêu rõ cần sửa yêu cầu hay đối chiếu kiện |

Một kiện có thể vướng nhiều lý do cùng lúc. Giao diện cần đủ thông tin để không xảy ra vòng lặp “sửa một lỗi rồi mới biết lỗi tiếp theo”. Tuy vậy, lý do chặn không được tiết lộ những dữ liệu mà vai trò thao tác không được xem.

Bảng quyết định minh họa:

| Điều kiện đang quan sát | Kết quả | Trách nhiệm tiếp theo | Có tự động chuyển trạng thái đã tập kết không? |
|---|---|---|---|
| Kiện hoàn tất, đúng nhãn, đúng luồng, không giữ, còn chỗ | Cho phép lập lệnh | Điều phối hoặc nhân viên được phân công | Không, còn phải thực hiện và xác nhận nhận |
| Thiếu xác nhận đóng gói cuối | Chờ điều kiện | Bộ phận đóng gói | Không |
| Có chênh lệch nội dung chưa xử lý | Bị giữ | Người xử lý sai lệch | Không |
| Mã nhãn đã bị thay thế | Không hợp lệ với nhãn này | Người đối chiếu và quản lý nhãn | Không |
| Khu chờ xuất đủ sức chứa nhưng đóng nhận tuyến đó | Chờ điều kiện hoặc yêu cầu đổi đích được duyệt | Điều phối | Không |
| Điều kiện kiện đạt nhưng không đủ chỗ | Chờ điều kiện | Người điều phối vị trí | Không |
| Một kiện cùng vận đơn chưa sẵn sàng | Phụ thuộc chính sách cho phép tập kết tách | Điều phối nhóm vận đơn | Không suy ra cho toàn vận đơn |
| Có lệnh hợp lệ nhưng đích quét thấy thùng rách | Ngoại lệ khi nhận | Bên giao và bên nhận phối hợp xác nhận | Không nhận thành công theo luồng bình thường |

Điều kiện nào là bắt buộc phải đạt, điều kiện nào cho phép ngoại lệ và người duyệt nào có quyền vượt điều kiện phải được xác định trước. Không diễn đạt yêu cầu là “trưởng ca có thể cho qua mọi lỗi” vì điều đó không cho biết phạm vi trách nhiệm, bằng chứng hay tác động đến bước bàn giao tiếp theo.

## 5. Phân biệt quyền di chuyển với bằng chứng đã nhận

Có thể mô hình hóa một lần chuyển như sau:

```mermaid
flowchart TD
    A["Yêu cầu chuyển một kiện đã nhận diện"] --> B{"Đủ điều kiện tại nguồn?"}
    B -->|"Chưa đủ"| C["Ghi lý do và chuyển người xử lý"]
    B -->|"Đạt"| D{"Đúng đích, đúng luồng và có chỗ?"}
    D -->|"Không"| E["Chờ hoặc xin đổi đích có kiểm soát"]
    D -->|"Có"| F["Cấp lệnh chuyển và quyền sử dụng chỗ"]
    F --> G["Xác nhận giao ở nguồn, thực hiện di chuyển"]
    G --> H["Đích quan sát kiện và đối chiếu lệnh"]
    H --> I{"Nhận đúng kiện, đúng tình trạng?"}
    I -->|"Có"| J["Xác nhận nhận tại khu chờ xuất"]
    I -->|"Không"| K["Ghi hiện diện thực tế và mở ngoại lệ"]
    J --> L["Chờ cổng xếp và bàn giao xuất kho"]
```

Sơ đồ mô tả luồng nghiệp vụ, không bắt buộc mọi kho phải có hai người hay hai lần quét độc lập. Nếu một vai trò đảm nhiệm cả nguồn và đích, vẫn phải có quy tắc chứng minh việc di chuyển hoàn tất và trách nhiệm được ghi nhận rõ ràng.

### 5.1. Thông tin tối thiểu của một lần chuyển

| Nhóm dữ liệu | Ví dụ | Lý do cần |
|---|---|---|
| Nhận diện | Mã kiện, mã lệnh chuyển, vận đơn liên quan | Không nhầm đơn thương mại với đơn vị vật lý |
| Phạm vi nguồn và đích | Kho, vị trí nguồn, khu chờ xuất dự kiến | Xác định một lần chuyển cụ thể |
| Phiên bản dùng để quyết định | Nhãn, nội dung đóng gói, kế hoạch tuyến | Phát hiện quyết định dựa trên dữ liệu cũ |
| Điều kiện có hiệu lực | Trạng thái giữ, thời hạn quyền chuyển, quyền giữ chỗ | Biết lúc nào cần đánh giá lại |
| Người và trách nhiệm | Người thực hiện, bên giao, bên nhận theo quy trình | Không để kiện rơi vào khoảng trống trách nhiệm |
| Thời điểm | Thời điểm sự việc, thời điểm nhận dữ liệu, thời điểm chấp nhận | Phân biệt hàng di chuyển với dữ liệu đến muộn |
| Bằng chứng | Nhật ký quét, kết quả đối chiếu, ảnh khi có ngoại lệ | Hỗ trợ xác nhận, tra soát và giải quyết tranh chấp |
| Kết quả | Nhận thành công, chờ xác minh, nhận sai đích, từ chối có lý do | Không chỉ lưu một mã quét mà thiếu ý nghĩa nghiệp vụ |

Không phải dữ liệu nào cũng do nhân viên nhập tay. Yêu cầu nghiệp vụ cần nói thông tin nào phải xác định được và có nguồn đáng tin cậy; lựa chọn cách thu thập cần xét ảnh hưởng đến nhịp nhận hàng và khả năng vận hành khi có sự cố.

### 5.2. Không che giấu kiện đã di chuyển sai quy trình

Giả sử nhân viên đưa K9 vào STG-R17 dù chưa có lệnh hợp lệ. Hệ thống không được xác nhận “đã tập kết hợp lệ” chỉ để khớp vị trí. Nhưng cũng không được tiếp tục hiển thị chắc chắn K9 còn ở bàn đóng gói khi đã có quan sát đáng tin cậy rằng kiện ở STG-R17.

Cần tách:

- **Vị trí và bên giữ được xác nhận gần nhất** theo quy trình.
- **Hiện diện mới quan sát được**, kèm người quan sát, thời điểm, nguồn bằng chứng và mức cần xác minh.
- **Kết quả hợp lệ của lần chuyển**, có thể đang chờ giải quyết.

Ngoại lệ phải có người phụ trách đối chiếu và chốt trách nhiệm. Để trạng thái “đang chuyển” vô thời hạn không giải quyết được câu hỏi ai đang giữ kiện và có được lấy kiện ra để xếp xe hay không.

## 6. Khi nào phải kiểm tra lại điều kiện?

Điều kiện thường được kiểm tra lúc tạo lệnh và được đối chiếu lại ở những điểm có rủi ro thay đổi. Không cần lặp mọi thao tác thủ công, nhưng phải xác định sự kiện nào làm mất hiệu lực của quyết định trước.

| Thay đổi xảy ra | Hệ quả cần phân tích |
|---|---|
| Đổi địa chỉ, dịch vụ hoặc tuyến | Khu chờ xuất cũ có còn phù hợp? Có cần đổi nhãn và thu hồi lệnh cũ? |
| Mở kiện hoặc đóng gói lại | Xác nhận nội dung, khối lượng, kích thước, nhãn có cần lập lại? |
| Phát sinh lệnh giữ | Công việc chưa thực hiện phải dừng ở đâu? Kiện đang chuyển do ai tiếp nhận xử lý? |
| Hủy hoặc đổi kế hoạch chuyến | Kiện ở nguồn chờ lại hay được tập kết sang luồng khác? Kiện đã tập kết được di chuyển thế nào? |
| Hết thời hạn quyền chuyển | Có phải cấp lại quyền, kiểm tra lại chỗ và mốc nhận hàng? |
| Khu nhận bị đóng hoặc đầy do điều chỉnh sức chứa | Có cho hoàn tất những lệnh đang thực hiện không? Ai quyết định và giới hạn nào? |
| Phát hiện sai lệch sau xác nhận đóng gói | Thu hồi điều kiện sẵn sàng của đúng kiện hoặc đúng nhóm bị ảnh hưởng |

“Kiểm tra lại” không đồng nghĩa xóa lịch sử đạt trước đó. Một quyết định có thể đúng tại thời điểm ban hành nhưng không còn hiệu lực sau thay đổi. Cần giữ được cả điều kiện đã dùng, thời điểm đổi và cách xử lý công việc dở dang.

Nếu kiện đã được nhận vào khu chờ xuất rồi mới bị giữ, không đưa trạng thái về “chưa đóng gói” để chặn xuất. Hãy giữ sự thật kiện đã được nhận, đồng thời áp dụng trạng thái giữ và vị trí xử lý phù hợp. Trạng thái tiến trình vật lý và quyền tiếp tục di chuyển là hai chiều thông tin khác nhau.

## 7. Kiểm soát sức chứa mà không đếm sai hàng

Đối với một chỉ tiêu sức chứa, có thể mô tả lượng còn được cấp cho công việc mới như sau:

```text
Khả năng tiếp nhận còn lại
= Giới hạn đang được phép sử dụng
- Lượng đang chiếm chỗ theo nghiệp vụ
- Lượng đã giữ cho công việc chưa hoàn tất
```

Cần định nghĩa từng thành phần trước khi dùng công thức. “Đang chiếm chỗ” có thể bao gồm hàng chờ xử lý tại chỗ; “đã giữ” không được chứa lại chính phần hàng đã chuyển sang nhóm đang chiếm chỗ. Sức chứa thực tế cũng có thể cần điều chỉnh khi một vị trí không sử dụng được.

Ví dụ, khi lệnh MV-101 giữ một chỗ cho K1, khu chờ xuất có một lượng giữ chỗ. Khi K1 được nhận, phần giữ đó phải được chuyển thành phần đang sử dụng, không cộng thêm một lần nữa. Khi chỉ mới nhận được dữ liệu “sẽ hủy lệnh”, không nên giải phóng chỗ nếu kiện có thể đã rời nguồn và đang đến đích.

Các quy tắc cần thống nhất:

1. Hai yêu cầu đến gần nhau không được cùng được cấp phần sức chứa cuối cùng nếu tổng vượt giới hạn.
2. Cấp lại quyền hoặc gửi lại cùng một yêu cầu không được giữ thêm chỗ cho cùng lần chuyển.
3. Hủy việc giữ chỗ phải xét giai đoạn thực hiện; công việc đã bắt đầu cần có cách kết thúc hoặc đổi đích an toàn cho dòng hàng.
4. Hàng rời khu chờ xuất chỉ giải phóng sức chứa theo mốc xác nhận đã quy định, không theo thời điểm in bảng kê xuất.
5. Quan sát hàng ngoài hệ thống phải được phản ánh để tránh cấp thêm chỗ dựa trên một con số đẹp nhưng sai thực tế.

Đây là yêu cầu về kết quả vận hành. BA không cần biến bài toán thành hướng dẫn lập trình khóa dữ liệu; cần nêu được tình huống đồng thời, kết quả chấp nhận và bằng chứng để kiểm chứng.

## 8. Sản phẩm mẫu: nhận một phần của đơn nhiều kiện

### 8.1. Dữ kiện và chính sách giả định

Kho HN-01 xử lý hàng gia dụng thông thường. Đơn DH-731 tách thành bốn kiện đi cùng luồng R17. Chính sách của kho cho phép **tập kết từng kiện độc lập**, nhưng việc bàn giao xuất của mỗi vận đơn sẽ được kiểm tra riêng ở bước tiếp theo. Việc cho một kiện vào khu chờ xuất không tự duyệt bàn giao thiếu bộ.

STG-R17 đang mở nhận. Giới hạn đang sử dụng là 4 vị trí chuẩn, 40 kg và 0,40 m³. Trong tình huống này, mỗi kiện nêu dưới đây chiếm đúng 1 vị trí chuẩn. Đang có hàng khác chiếm 1 vị trí, 10 kg, 0,08 m³; một lệnh khác còn hiệu lực đã giữ 1 vị trí, 6 kg, 0,06 m³. Các lượng giữ và lượng sử dụng không trùng nhau.

| Kiện | Vận đơn | Khối lượng | Thể tích | Kết quả xử lý trước tập kết | COD dự kiến phân bổ theo chính sách ví dụ |
|---|---|---:|---:|---|---:|
| K1 | VD-731A | 8 kg | 0,10 m³ | Hoàn tất, nhãn hiệu lực, không giữ | 350.000 đồng |
| K2 | VD-731A | 6 kg | 0,08 m³ | Nhãn trên kiện đã hết hiệu lực sau đổi nhãn | 250.000 đồng |
| K3 | VD-731B | 5 kg | 0,06 m³ | Đang giữ vì lệch nội dung kiểm đếm | 180.000 đồng |
| K4 | VD-731B | 7 kg | 0,09 m³ | Hoàn tất, nhãn hiệu lực, không giữ | 220.000 đồng |

Phân bổ COD ở bảng chỉ phục vụ việc theo dõi nghĩa vụ thu theo kiện trong ví dụ, không phải tiền đã thu. Tổng dự kiến VD-731A là 600.000 đồng, VD-731B là 400.000 đồng; toàn đơn là 1.000.000 đồng. Doanh nghiệp có thể có chính sách phân bổ khác và không được tự chia đều khi chưa có quy tắc.

### 8.2. Xét điều kiện trước khi cấp lệnh

Khả năng còn có thể cấp mới của STG-R17:

- Vị trí: 4 − 1 − 1 = **2 vị trí**.
- Khối lượng: 40 − 10 − 6 = **24 kg**.
- Thể tích: 0,40 − 0,08 − 0,06 = **0,26 m³**.

K1 và K4 cùng cần 2 vị trí, 15 kg, 0,19 m³, đều nằm trong phần còn lại. Nếu những điều kiện khác đạt, có thể cấp hai lệnh MV-101 và MV-104, giữ đúng lượng cần thiết và xác định người thực hiện.

K2 chưa được phép đi bằng nhãn cũ. Cần xử lý nhãn và đối chiếu lại thông tin hiện hành trước khi xin quyền chuyển. K3 tiếp tục theo luồng xử lý sai lệch. Không được gọi K2 và K3 là “thiếu xe” hoặc “hết chỗ” chỉ vì chúng chưa được nhận, bởi nguyên nhân chính của từng kiện khác nhau.

Ngay sau khi cấp hai lệnh, tổng phần sử dụng cộng giữ chỗ của khu là 4 vị trí, 31 kg, 0,33 m³. Không còn vị trí để cấp thêm một kiện chuẩn, dù vẫn còn 9 kg và 0,07 m³. Một chỉ tiêu đạt không bù được chỉ tiêu khác đã hết.

### 8.3. Thực hiện và xác nhận

Theo giả định quy trình, nguồn xác nhận giao từng kiện theo lệnh, đích kiểm tra mã và tình trạng thực tế trước khi nhận. K1 và K4 được nhận thành công, phần giữ của hai lệnh chuyển thành phần chiếm chỗ. Tổng sử dụng cộng giữ vẫn là 4 vị trí, 31 kg, 0,33 m³, không tăng gấp đôi.

Kết quả phải thể hiện được:

| Cấp tổng hợp | Thông tin đúng sau khi nhận K1 và K4 |
|---|---|
| Kiện | K1, K4 đã được nhận ở STG-R17; K2, K3 chưa được nhận hợp lệ |
| VD-731A | 1/2 kiện đã tập kết; không tự đánh dấu cả vận đơn đã tập kết đủ |
| VD-731B | 1/2 kiện đã tập kết; K3 còn bị giữ |
| DH-731 | 2/4 kiện đã tập kết; không phải 2/4 mặt hàng và không phải đơn đã giao |
| COD | 1.000.000 đồng vẫn là nghĩa vụ thu dự kiến theo dữ liệu giả định; chưa phát sinh tiền thu thực tế từ việc tập kết |

Nếu K2 được sửa nhãn sau đó, cổng vẫn phải xét lại tuyến, lệnh giữ, thời hạn và sức chứa. K2 không được nhận tự động chỉ vì nguyên nhân nhãn cũ đã giải quyết. Trong dữ kiện hiện tại, còn thiếu một vị trí nhận; cần chờ chỗ được giải phóng thật hoặc được điều phối sang một đích phù hợp đã được duyệt.

### 8.4. Liên hệ với giao một phần ở chặng sau

Giả sử sau các bước xuất và vận chuyển hợp lệ, chỉ K1 được giao thành công ở lần giao LG-01, K2 chưa giao được. Bằng chứng giao hàng của K1 phải nhận diện được phần đã giao, không dùng một dấu xác nhận chung của vận đơn để suy ra K2 cũng đã giao.

Nếu chính sách thu theo phần giao trong ví dụ cho phép thu 350.000 đồng cho K1, kết quả giao và bằng chứng thu sẽ là đầu vào đối soát sau đó. Không lấy 600.000 đồng của cả VD-731A làm tiền đã thu chỉ vì K1 đã tập kết hoặc đã giao. Nếu bảng kê COD có hai dòng trùng cùng một giao dịch 350.000 đồng thì số cộng thô 700.000 đồng không phải bằng chứng đã thu gấp đôi; cần nhận diện giao dịch trùng và đối chiếu chứng từ. Nếu có hai giao dịch độc lập thật, phải xử lý chênh lệch chứ không tự loại một dòng cho khớp dự kiến.

Mối liên hệ này cho thấy vì sao việc nhận đúng từng kiện và lưu lịch sử chuyển trạng thái từ kho có ý nghĩa đến cuối chuỗi: sai đơn vị tổng hợp ở khu chờ xuất có thể lan thành sai kết quả giao và sai nghĩa vụ COD.

### 8.5. Giải thích các lựa chọn thiết kế

1. **Duyệt theo kiện nhưng tổng hợp theo vận đơn:** K1 và K4 đạt riêng nên được tập kết theo chính sách đã nêu; VD-731A và VD-731B vẫn chỉ đạt 1/2. Cách này không để một kiện chờ nhãn làm mất khả năng xử lý kiện tốt, đồng thời không duyệt nhầm bàn giao thiếu bộ.
2. **Áp dụng đồng thời ba giới hạn:** sau cấp lệnh, số vị trí đã đầy dù khối lượng và thể tích chưa đầy. Chọn một chỉ tiêu còn dư để bỏ qua chỉ tiêu khác sẽ tạo quyết định không thể thực hiện tại hiện trường.
3. **Chuyển phần giữ thành phần dùng khi nhận, không cộng mới:** lệnh đã giữ chỗ cho chính kiện đó. Ghi nhận nhận thành công chỉ thay đổi loại sử dụng của cùng phần sức chứa, tránh từ 4 vị trí bị báo thành 6.
4. **Tách dữ liệu COD và kết quả tập kết:** tổng 1.000.000 đồng là nghĩa vụ dự kiến, không phải giao dịch tiền. Nhờ vậy, nhận thêm kiện hoặc gửi lại sự kiện nhận không làm tăng tiền COD thực thu; chênh lệch chỉ được giải quyết bằng chứng từ của giao dịch thật.

Sản phẩm bàn giao của ca này gồm bảng quyết định K1/K4 được cấp lệnh, K2 chờ xử lý nhãn rồi xét lại chỗ, K3 bị giữ; số tổng hợp 2/4 kiện đã nhận; và bảng sử dụng cộng giữ 4 vị trí/31 kg/0,33 m³. Các mẫu nghiệm thu ở mục 11 kiểm chứng cả luồng nhận hợp lệ lẫn nhánh nhãn cũ, quét trùng, tranh chỗ và gỡ giữ nhưng vẫn hết chỗ.

## 9. Nhật ký quét mã: bằng chứng cần diễn giải, không phải mệnh lệnh tuyệt đối

Một bản ghi quét nên được hiểu trong ngữ cảnh của kiện, vị trí, lệnh chuyển, người thực hiện và phiên bản dữ liệu. Không phải cứ nhận được mã sự kiện là cho tiến thêm một trạng thái.

### 9.1. Quét trùng

Ví dụ E-101 là xác nhận nhận K1 theo MV-101. Do thiết bị gửi lại, cùng sự kiện E-101 đến hệ thống hai lần. Kết quả nghiệp vụ vẫn chỉ có một lần nhận K1, một lần chuyển phần giữ thành phần chiếm chỗ và một dấu xác nhận vào khu chờ xuất.

Tuy nhiên, hai bản ghi khác mã không đương nhiên là hai hành động khác nhau, và hai lần quét cùng mã kiện không đương nhiên là trùng. Nhân viên có thể quét kiểm tra lại hoặc thực hiện một lần chuyển mới sau khi kiện đã rời khu. Quy tắc cần xét định danh sự kiện, lệnh chuyển, loại hành động và ngữ cảnh; không được loại mọi lần quét thứ hai của một kiện trong cả ngày.

Nếu hai sự kiện cùng tuyên bố nhận K1 nhưng ở hai khu khác nhau, đó là xung đột cần đối chiếu, không phải trường hợp “giữ dòng đến trước” cho đơn giản.

### 9.2. Dữ liệu đến sai thứ tự

Giả sử đích gửi xác nhận nhận K4 trước khi hệ thống nhận được xác nhận giao ở nguồn, do độ trễ truyền dữ liệu. Cần ghi nhận bằng chứng đến đích và trạng thái chờ đối chiếu theo chính sách, thay vì xóa sự kiện hoặc tự dựng một lần giao nguồn chưa có căn cứ.

Khi dữ liệu nguồn đến sau, phải xét chúng có thuộc cùng MV-104, cùng kiện, cùng phiên bản và có quan hệ hợp lý không. Chỉ sắp xếp theo giờ trên thiết bị là chưa đủ vì đồng hồ có thể lệch. Thời điểm xảy ra, thời điểm tiếp nhận, quan hệ với lệnh và bằng chứng vật lý cùng góp phần xác định kết quả.

Khi không thể khép chuỗi, cần người phụ trách xác minh trong thời hạn vận hành đã thống nhất. Kiện đang hiện diện ở đích không được tiếp tục bị coi là hàng còn ở nguồn để cấp một lệnh di chuyển thứ hai.

### 9.3. Mất kết nối và đồng bộ muộn

Kho cần chọn rõ một trong các cơ chế được phép cho công việc khi mất kết nối. Ví dụ: chỉ tiếp tục những lệnh đã cấp và được lưu hợp lệ trên thiết bị, hoặc dừng nhận mới và dùng quy trình ngoại lệ có kiểm soát. Không cho nhân viên tự hiểu “mất mạng thì mọi kiện đều được chuyển trước”.

Khi dữ liệu được đồng bộ:

- Giữ cả thời điểm thao tác tại hiện trường lẫn thời điểm hệ thống nhận được dữ liệu.
- Đánh giá hiệu lực lệnh, nhãn và kế hoạch tại thời điểm liên quan theo chính sách đã phê duyệt.
- Kiểm tra xung đột với lệnh giữ, đổi tuyến hoặc công việc khác xảy ra trong thời gian mất kết nối.
- Không lùi thời điểm ghi nhận để tạo cảm giác kiện đã được xử lý trước mốc nhận hàng.
- Nếu thực tế khác quyền đã cấp, ghi nhận sự thật vật lý và mở xử lý ngoại lệ thay vì hợp thức hóa tự động.

Quyền làm việc ngoại tuyến cũng cần giới hạn phạm vi: khu nào, loại công việc nào, ai chịu trách nhiệm, dữ liệu tối đa cũ bao lâu và cách dừng khi không còn đủ căn cứ. Các ngưỡng cụ thể là quyết định của doanh nghiệp sau khi cân nhắc rủi ro và khả năng vận hành.

## 10. Ngoại lệ và trách nhiệm giải quyết

| Ngoại lệ | Việc cần làm tại hiện trường | Điều không được suy diễn |
|---|---|---|
| Quét nhầm khu chờ xuất | Xác minh vị trí thực, dừng luồng xếp liên quan và thực hiện đổi đích theo quyền | Không đổi tuyến của cả vận đơn chỉ để khớp lần quét |
| Kiện không có trong lệnh hoặc bảng kê dự kiến | Ghi nhận hiện diện, cô lập khỏi nhóm đã sẵn sàng theo quy trình và đối chiếu nguồn | Không thêm vào bảng kê như một dòng hợp lệ mà không xét điều kiện |
| Khu chờ xuất đủ tải trong lúc kiện đang chuyển | Giao người điều phối quyết định nơi nhận phù hợp, giữ rõ bên chịu trách nhiệm | Không bỏ kiện ở một vị trí bất kỳ rồi đánh dấu nhận thành công |
| Kiện hỏng bao bì khi đích nhận | Ghi nhận tình trạng, bằng chứng, người giao và người nhận; chuyển xử lý | Không xóa xác nhận đóng gói cũ để che mất thời điểm phát hiện |
| Lệnh giữ mới xuất hiện khi kiện đã vào khu | Chặn bước tiếp theo theo phạm vi giữ và chỉ định nơi xử lý nếu cần | Không coi kiện chưa từng vào khu chờ xuất |
| Kế hoạch đổi sau khi tập kết | Lập danh sách kiện bị ảnh hưởng và công việc tái phân luồng | Không sửa hồi tố mọi lịch sử thành tuyến mới |
| Không tìm thấy kiện đã được xác nhận ở đích | Đối chiếu lần quan sát và bàn giao gần nhất, xác định người xử lý tra soát | Không xác nhận kiện đã rời kho chỉ vì khu không còn thấy kiện |

Mỗi loại ngoại lệ cần có chủ sở hữu, bước khôi phục, bằng chứng kết thúc và tác động đến sức chứa. Một kiện bị giữ ngay trong khu vẫn có thể đang chiếm chỗ vật lý. Nếu muốn giải phóng chỗ bằng cách chuyển sang khu xử lý, cần xác nhận lần chuyển đó, không chỉ đổi trạng thái trên màn hình.

Việc điều chỉnh sai phải có lý do và dấu vết. Ví dụ, kết quả “nhận nhầm mã K1” được điều chỉnh thành “quan sát K7, chờ đối chiếu”, nhưng bản ghi gốc, người sửa, thời điểm sửa và hệ quả đối với K1 phải còn tra được. Không cho phép xóa sạch lần quét sai rồi coi như không từng có gián đoạn trách nhiệm.

## 11. Diễn đạt quy tắc và tiêu chí nghiệm thu

Yêu cầu nên mô tả điều kiện đầu vào, kết quả vận hành và những tác động không được phát sinh. Dưới đây là các mẫu dựa trên tình huống giả định, không phải cấu hình mặc định cho mọi kho.

### Trường hợp A: nhận kiện hợp lệ

**Cho trước:** K1 đạt điều kiện, MV-101 còn hiệu lực, đích là STG-R17, phần sức chứa đã được giữ đúng một lần, không có thay đổi làm mất quyền chuyển.

**Khi:** người có quyền xác nhận nhận đúng K1 tại STG-R17 và đối chiếu đạt.

**Thì:** ghi nhận K1 đã được nhận theo MV-101; lưu người nhận, thời điểm và bằng chứng; chuyển đúng phần giữ sang phần chiếm chỗ; không đánh dấu vận đơn đã đủ bộ nếu K2 chưa được nhận; không tạo tiền thu COD thực tế hoặc kết quả giao hàng cho khách.

### Trường hợp B: nhãn cũ hoặc kiện đã thay thế

**Cho trước:** nhãn phiên bản 1 đã bị thay bởi phiên bản 2, hoặc mã kiện đã được đóng lại thành kiện thay thế có quan hệ truy vết.

**Khi:** nhân viên dùng nhãn cũ yêu cầu đưa kiện vào khu chờ xuất.

**Thì:** không cấp quyền chuyển dựa trên nhãn đó; giải thích mã/phiên bản cần đối chiếu; không tự gắn sự kiện của nhãn cũ sang kiện mới chỉ vì cùng đơn hàng. Nếu kiện đã hiện diện ở đích, lưu quan sát và mở ngoại lệ vị trí.

### Trường hợp C: nhận lại cùng một sự kiện

**Cho trước:** E-101 đã làm K1 được nhận thành công theo MV-101.

**Khi:** E-101 được gửi lại mà không thay đổi nội dung.

**Thì:** kết quả nhận không thay đổi; không tăng số kiện tập kết, không tăng lượng chiếm chỗ, không tạo bàn giao thứ hai; có thể theo dõi việc nhận lại dữ liệu để tra soát kỹ thuật nhưng không biến nó thành nghiệp vụ mới.

### Trường hợp D: hai yêu cầu tranh phần chỗ cuối

**Cho trước:** khu còn đúng một vị trí có thể cấp mới và mỗi yêu cầu cần một vị trí; hai kiện đều đạt các điều kiện khác.

**Khi:** hai yêu cầu xin giữ chỗ đến gần nhau.

**Thì:** tối đa một yêu cầu được cấp phần chỗ đó; yêu cầu còn lại nhận kết quả chờ hoặc đích thay thế đã duyệt. Sau khi xử lý, tổng lượng sử dụng và giữ hợp lệ không vượt giới hạn theo chính sách. Không dựa vào việc ai nhìn thấy màn hình trước để chấp nhận cả hai.

### Trường hợp E: dữ liệu nhận đến trước dữ liệu nguồn

**Cho trước:** có quan sát K4 ở đích nhưng xác nhận nguồn của MV-104 chưa tới.

**Khi:** hệ thống nhận sự kiện đích.

**Thì:** bảo toàn bằng chứng, thể hiện trạng thái cần đối chiếu, ngăn công việc mâu thuẫn đối với cùng kiện và áp dụng chính sách quản lý chỗ khi kiện đã hiện diện. Khi dữ liệu nguồn tới, đối chiếu đúng lệnh và phiên bản trước khi chốt; không âm thầm tự thêm một sự kiện nguồn giả.

### Trường hợp F: gỡ giữ nhưng vẫn chưa đủ điều kiện khác

**Cho trước:** K3 đã được giải quyết lệch kiểm đếm và gỡ giữ, nhưng STG-R17 vẫn không còn vị trí để cấp mới.

**Khi:** điều phối xin chuyển K3.

**Thì:** không còn dùng lý do lệch nội dung để chặn, nhưng vẫn chưa cấp lệnh nếu thiếu chỗ; nêu rõ lý do đang có hiệu lực. Gỡ giữ không làm phát sinh một lần nhận tại khu chờ xuất.

Các tiêu chí nên được thử ở cấp kiện rồi mới kiểm tra số tổng hợp ở vận đơn, đơn hàng và khu. Nếu chỉ thử thông báo “thành công” trên màn hình, có thể bỏ sót việc sức chứa hoặc tổng số kiện bị cộng hai lần.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Nguyên nhân hoặc hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| “Đơn đã hoàn tất đóng gói nên mọi kiện đều được đi” | Một kiện có thể mới bị mở kiểm tra lại hoặc đổi nhãn; trạng thái chung che mất điều kiện chưa đạt | Xét đúng mã kiện và phiên bản; kiện bị mở phải có xác nhận hoàn tất mới trước khi xin chuyển |
| “Có tên trên bảng kê nghĩa là hàng đã nằm ở cửa xuất” | Bảng kê có thể chỉ là kế hoạch, khiến báo cáo ghi nhận hàng chưa tới | Tách dự kiến khỏi đã nhận; chỉ ghi đã nhận khi có bằng chứng tiếp nhận thực tế gắn đúng lệnh và phiên bản bảng kê |
| “Quét được thì nhận được” | Mã đọc được chưa chứng minh đúng khu, đủ quyền và đúng tình trạng, nên có thể nhận nhầm luồng | Dùng lần quét làm đầu vào để đối chiếu kiện, lệnh, đích và tình trạng; nếu không đạt thì lưu lý do hoặc ngoại lệ |
| “Đưa vào khu trước rồi cập nhật sau cho nhanh” | Không có cơ chế ngoại tuyến được duyệt sẽ tạo khoảng trống trách nhiệm và có thể cấp quá chỗ | Chỉ tiếp tục trong phạm vi quyền ngoại tuyến đã duyệt; nếu vượt phạm vi thì dừng hoặc nhận diện ngoại lệ cùng người phụ trách, không tự xác nhận hợp lệ |
| “Chỉ cần lấy bản ghi cuối cùng” | Bản ghi nhận sau có thể là sự việc xảy ra trước hoặc lần quét nhầm, làm vị trí và quyền chuyển bị ghi đè sai | Đối chiếu định danh sự kiện, lệnh, phiên bản và chuỗi bằng chứng; mọi điều chỉnh phải giữ bản gốc, lý do, người và thời điểm sửa |
| “Nhận một kiện thì cả vận đơn đã sẵn sàng” | Mô hình nhiều kiện bị tổng hợp quá mức, dễ bàn giao thiếu bộ | Hiển thị số đã nhận/tổng và danh sách chưa nhận; áp dụng riêng chính sách tập kết tách và chính sách bàn giao đủ bộ |
| “COD trên kiện là tiền kho đã thu” | Nghĩa vụ dự kiến bị biến thành tiền thực thu dù chưa có giao dịch | Tách trường dự kiến với thực thu; chỉ ghi nhận tiền theo giao dịch và chứng từ được đối soát, không theo sự kiện tập kết |
| “Hủy lệnh là vị trí trống ngay” | Kiện có thể đang chuyển hoặc đã hiện diện mà dữ liệu chưa tới, nên chỗ bị cấp lần nữa | Xác định vị trí và khép trách nhiệm công việc trước khi giải phóng phần chỗ có nguy cơ còn sử dụng; ghi quan sát tới muộn thành ngoại lệ cần xử lý |

## Bài thực hành

### 1. Cổng đạt ở cấp kiện nhưng vướng điều kiện nhóm

Một vận đơn có ba kiện A, B, C. A và B đã đóng gói hoàn tất, nhãn hợp lệ; C chờ kiểm đếm lại. Cả ba cùng đi khu STG-N2, khu này còn đủ chỗ. Doanh nghiệp đang cân nhắc hai chính sách độc lập:

- Chính sách X: chỉ được tập kết khi cả vận đơn đủ điều kiện.
- Chính sách Y: được tập kết từng kiện, nhưng không bàn giao xuất khi chưa đủ bộ.

Hãy lập kết quả xử lý A, B, C theo từng chính sách, nêu thông tin tổng hợp trên vận đơn và thông điệp cần hiển thị cho người điều phối. Xác định một bằng chứng bắt buộc khi A thực sự được nhận tại đích, thay vì mới được cho phép di chuyển.

### 2. Giới hạn sức chứa và lệnh đang thực hiện

STG-S3 có giới hạn 6 vị trí và 90 kg. Hàng đã nhận chiếm 3 vị trí, 42 kg. Lệnh đang chuyển chiếm phần giữ 2 vị trí, 28 kg. Hai kiện mới D và E lần lượt cần 1 vị trí/12 kg và 1 vị trí/9 kg. Mỗi kiện mới đều đạt điều kiện hàng, tuyến và hồ sơ. Không được ghép chung hai kiện vào một vị trí trong bài tập này.

Hãy xác định khả năng cấp mới, kết quả có thể chấp nhận nếu hai yêu cầu đến gần nhau và vì sao chưa thể tự giải phóng chỗ của một lệnh đang chuyển chỉ vì người điều phối bấm hủy. Nêu cách ghi nhận nếu kiện của lệnh bị hủy được quan sát thấy tại đích sau đó.

### 3. Bằng chứng đến muộn và kết luận sai về COD

Kiện F có COD dự kiến 420.000 đồng. Một lệnh chuyển hợp lệ đã được cấp khi nhãn phiên bản 2 còn hiệu lực. Trong thời gian thiết bị mất kết nối, tuyến của F được đổi và nhãn phiên bản 3 được ban hành theo quy trình. Sau đó hệ thống nhận hai bản gửi lại của cùng sự kiện nhận F ở khu cũ, đều tham chiếu nhãn phiên bản 2. Nhân viên báo đã thấy F ở khu cũ nhưng chưa đối chiếu lại kiện.

Hãy đề xuất kết quả tiếp nhận dữ liệu, cách thể hiện hiện diện/trách nhiệm đang chờ xác minh, người cần xử lý và điều kiện trước khi F được đưa tiếp vào luồng xuất. Một báo cáo đã cộng 420.000 đồng vào “COD đã thu tại kho” ngay khi nhận sự kiện trên; giải thích vì sao cần điều chỉnh cách tính và cần bằng chứng gì để ghi nhận tiền thu thực tế.

### 4. Thiết kế kết quả xử lý một chuỗi nhận có xung đột

STG-T4 có giới hạn 3 vị trí/30 kg, đang sử dụng 1 vị trí/7 kg. Hai lệnh MG và MH đã giữ riêng cho kiện G là 1 vị trí/10 kg và kiện H là 1 vị trí/8 kg; chưa có hàng khác. G và H thuộc cùng vận đơn VGH, kho cho phép tập kết từng kiện. Nhãn và tuyến của G không thay đổi.

Nhật ký gồm các dữ kiện sau, theo thứ tự hệ thống nhận được:

- Sự kiện DG xác nhận người nhận đã đối chiếu đạt G tại STG-T4 lúc 08:10, theo MG. Hệ thống nhận lúc 08:11 rồi nhận lại đúng DG không đổi nội dung lúc 08:12; xác nhận nguồn chưa tới.
- Lúc 08:13, hệ thống nhận lệnh giữ H có hiệu lực từ 08:09, chặn nhận hợp lệ và bước xuất tiếp theo. H đã rời nguồn lúc 08:08 theo MH và được quan sát tại STG-T4 lúc 08:14, chưa đối chiếu nhận.
- Lúc 08:15, xác nhận nguồn của G tới, chứng minh G rời nguồn lúc 08:05, đúng MG và cùng phiên bản. Không có xung đột khác với G.

Chính sách ca này: bằng chứng đích đến trước nguồn được lưu chờ đối chiếu; chỉ chốt nhận khi khép đúng chuỗi. Không giải phóng phần giữ của kiện đang hiện diện chờ xử lý; phần đó vẫn được tính đúng một lần vào sức chứa. Trưởng ca phụ trách H và phải đối chiếu, quyết định xử lý trước khi khép MH; nhân viên quét không có quyền gỡ giữ. Không kiện nào đã qua cổng bàn giao xuất hoặc có giao dịch COD.

Yêu cầu: lập bảng kết quả sau từng dữ kiện; tính sức chứa còn cấp mới lúc cuối; nêu số kiện nhận hợp lệ trên VGH; viết ba tiêu chí Cho trước–Khi–Thì cho DG gửi lại, khép chuỗi G và H tới đích khi đã bị giữ. Chỉ rõ tác động nào không được phát sinh.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Điều kiện nhóm:** theo X, A/B đạt cấp kiện nhưng cả ba chưa được tập kết vì C chưa đạt; vận đơn có 0/3 kiện được nhận nếu chưa có chuyển động nào. Thông điệp cho A/B là “chờ đủ bộ do C chờ kiểm đếm”, không phải bản thân A/B đóng gói lỗi. Theo Y, A/B được xin lệnh và chuyển khi các điều kiện còn lại đạt; C chờ kiểm đếm. Trước khi nhận thực tế vẫn là 0/3; sau khi A/B đã được đối chiếu nhận thì là 2/3, còn C, chưa đủ điều kiện bàn giao xuất. Bằng chứng nhận A phải gắn mã A, lệnh chuyển, đích STG-N2, người nhận, thời điểm và kết quả đối chiếu. Lý do là quyền chuyển không chứng minh chuyển đã hoàn tất.

2. **Sức chứa:** còn 6 − 3 − 2 = **1 vị trí**, 90 − 42 − 28 = **20 kg**. D hoặc E đều đủ nếu xét riêng nhưng chỉ được cấp tối đa một yêu cầu; nếu D được cấp trước thì phần dùng cộng giữ là 6 vị trí/82 kg, nếu E được cấp thì là 6 vị trí/79 kg. Bài không quy định ưu tiên nên chấp nhận một trong hai kết quả có căn cứ, không tự chọn nhẹ hơn. Bấm hủy chưa chứng minh hàng đã quay về nguồn hoặc không còn chiếm chỗ, vì lệnh đang thực hiện. Nếu kiện tới đích, lưu quan sát thực tế, giữ rõ người chịu trách nhiệm, chưa tự xác nhận hợp lệ và chưa giải phóng phần sức chứa có nguy cơ vẫn dùng; điều phối phải chốt nhận, đổi đích hoặc hoàn về có bằng chứng.

3. **Ngoại tuyến và COD:** nhận hai bản gửi lại thành một sự kiện nghiệp vụ, giữ dấu vết lần truyền lại nhưng không nhân số lần nhận hoặc sức chứa. Không đủ dữ kiện kết luận quyền ngoại tuyến còn hợp lệ sau đổi tuyến/nhãn; phải đối chiếu chính sách và thời điểm thay đổi, xác minh đúng kiện cùng vị trí quan sát, giao điều phối tuyến và trưởng ca xử lý. Hiển thị F được quan sát ở khu cũ, còn chờ xác minh và không sẵn sàng cho bước xuất; không che giấu bằng việc giữ chắc chắn vị trí nguồn. Trước khi đi tiếp phải có kết luận về tuyến/nhãn hiện hành, lệnh hợp lệ hoặc công việc khắc phục được duyệt, sức chứa đích và trách nhiệm được xác nhận. Báo cáo COD phải loại căn cứ tính “đã thu” từ sự kiện tập kết, vẫn giữ 420.000 đồng ở nghĩa vụ dự kiến nếu chưa có thay đổi được duyệt. Tiền thực thu cần giao dịch có định danh, số tiền, người/thời điểm thu, bằng chứng và đối soát; thiếu các bằng chứng đó thì không được bịa một giao dịch để khớp báo cáo.

4. **Chuỗi tổng hợp:** bảng dưới đây là đầu ra mong đợi; phần sức chứa của H chưa được nhận hợp lệ nhưng vẫn bị tính một lần theo chính sách đề bài.

   | Sau dữ kiện | G | H | Tổng sử dụng cộng giữ |
   |---|---|---|---|
   | DG lần đầu | Quan sát/đối chiếu đích đạt, chờ nguồn, chưa chốt nhận | Đang chuyển theo MH | 3 vị trí/25 kg |
   | DG gửi lại | Giữ nguyên, không có nhận thứ hai | Không đổi | 3 vị trí/25 kg |
   | Lệnh giữ và quan sát H | Vẫn chờ khép chuỗi | Hiện diện STG-T4, bị giữ, chưa nhận hợp lệ; trưởng ca xử lý | 3 vị trí/25 kg |
   | Nguồn G tới đúng chuỗi | Chốt nhận G theo MG; chuyển giữ của G thành sử dụng | Giữ nguyên ngoại lệ và phần sức chứa của H | 3 vị trí/25 kg |

   Cuối ca còn **0 vị trí/5 kg** có thể cấp mới; vì hết vị trí nên chưa cấp thêm kiện chuẩn. VGH có **1/2 kiện nhận hợp lệ**, không phải cả vận đơn đã sẵn sàng xuất. Ba tiêu chí nghiệm thu:

   - Cho trước DG đã được lưu, khi đúng DG gửi lại không đổi nội dung, thì giữ nguyên kết quả chờ đối chiếu và sức chứa, không tạo lần nhận hoặc bàn giao thứ hai.
   - Cho trước DG chờ nguồn và không có thay đổi khác, khi xác nhận nguồn đúng G/MG/phiên bản tới, thì khép chuỗi, ghi nhận G nhận hợp lệ đúng một lần và đổi phần giữ thành phần sử dụng, không cộng thêm chỗ.
   - Cho trước H bị giữ chặn nhận từ 08:09 và được quan sát ở đích lúc 08:14, khi xử lý quan sát đó, thì lưu hiện diện cùng bằng chứng, giao trưởng ca giải quyết, vẫn chặn nhận hợp lệ và xuất; không tự gỡ giữ hay giải phóng phần chỗ của H. Cả ba trường hợp không tạo kết quả giao cho khách hoặc tiền COD thực thu vì chưa có nghiệp vụ tương ứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lệnh chuyển hợp lệ không đủ để kết luận kiện đã được khu chờ xuất nhận?
2. Một kiện hoàn tất trong vận đơn chưa đủ bộ có luôn bị chặn tập kết không? Hai chính sách nào cần tách rõ?
3. Vì sao khi nhận kiện, phần giữ chỗ phải chuyển thành phần sử dụng thay vì cộng thêm một lần?
4. Hai lần quét cùng mã kiện có luôn là quét trùng không? Cần xét thêm những gì?
5. Nếu lệnh giữ phát sinh sau khi kiện được nhận hợp lệ, có nên đổi lịch sử thành “chưa từng tập kết” không?
6. Nhật ký nhận kiện ở khu chờ xuất có chứng minh đã giao một phần cho khách hoặc đã thu phần COD tương ứng không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lệnh chỉ cấp quyền cho một lần chuyển có nguồn, đích và hiệu lực cụ thể. Muốn kết luận đã nhận cần bằng chứng thực hiện và đối chiếu tại đích theo quy trình; nếu không, hàng có thể vẫn ở nguồn hoặc đang chuyển.
2. Không luôn bị chặn. Cần tách chính sách cho tập kết từng kiện với chính sách đủ bộ để bàn giao xuất; kho có thể cho kiện tốt tập kết trước nhưng vẫn chặn bàn giao thiếu bộ, hoặc chặn cả tập kết khi nhóm chưa đủ.
3. Cả hai lượng cùng đại diện cho chỗ của chính kiện đó ở hai giai đoạn. Cộng thêm mà không hết phần giữ sẽ đếm hai lần và báo đầy giả, trong khi giải phóng trước khi xác nhận sử dụng có thể tạo chỗ trống giả.
4. Không. Cần xét định danh sự kiện, lệnh chuyển, loại hành động, đích, phiên bản và lần di chuyển; lần quét sau có thể là kiểm tra lại hoặc một lần chuyển mới hợp lệ, không phải bản gửi lại của sự kiện trước.
5. Không. Lịch sử nhận hợp lệ vẫn là sự thật đã xảy ra; áp dụng giữ cho bước tiếp theo, giữ rõ vị trí và người chịu trách nhiệm. Xóa lịch sử sẽ làm mất căn cứ tra soát và có thể giải phóng nhầm sức chứa.
6. Không. Tập kết chỉ mô tả xử lý trong kho; giao một phần cần kết quả và bằng chứng của đúng lần giao, đúng kiện. COD thực thu cần giao dịch tiền và bằng chứng đối soát, không thể suy ra từ COD dự kiến hoặc một lần quét kho.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quyết định chỉ rõ kiện, lệnh, nguồn, đích, phiên bản và khoảng hiệu lực được áp dụng.
- [ ] Phân biệt quyền chuyển với quan sát hiện diện và xác nhận nhận hợp lệ trong trạng thái lẫn báo cáo.
- [ ] Xét nhãn hiện hành, hoàn tất đóng gói, lệnh giữ, tuyến và cửa/khu đang mở nhận trước khi cho phép.
- [ ] Chính sách tập kết tách được ghi riêng với điều kiện đủ bộ để bàn giao xuất.
- [ ] Tính đồng thời các chỉ tiêu sức chứa, không cấp trùng phần chỗ cuối cho hai yêu cầu.
- [ ] Nhận thành công chuyển đúng phần giữ thành phần sử dụng, không đếm hai lần.
- [ ] Gửi lại cùng sự kiện không làm tăng số kiện, sức chứa hoặc số lần bàn giao.
- [ ] Bằng chứng sai thứ tự hoặc ngoại tuyến được giữ nguyên nguồn gốc, xét lại hiệu lực và có người đối chiếu khi chưa khép chuỗi.
- [ ] Kiện di chuyển sai quyền vẫn có vị trí quan sát và chủ xử lý; không bị hợp thức hóa hoặc biến mất khỏi trách nhiệm.
- [ ] Thay đổi nhãn, tuyến hoặc lệnh giữ làm phát sinh kiểm tra lại đúng phạm vi, không sửa hồi tố lịch sử tốt.
- [ ] Số tổng hợp vận đơn/đơn hàng truy được về danh sách kiện đã nhận và chưa nhận.
- [ ] Tập kết không tạo kết quả giao khách hay COD thực thu; chỉ chứng từ nghiệp vụ tương ứng mới làm căn cứ ghi nhận.

## Kết luận

Điều kiện đưa kiện vào khu chờ xuất là một cam kết có phạm vi: **đúng kiện, đúng phiên bản, đủ điều kiện xử lý, đúng luồng, có khả năng tiếp nhận và có người chịu trách nhiệm**. Quyền chuyển, sự hiện diện vật lý và xác nhận nhận hợp lệ cần liên quan chặt chẽ nhưng không được đánh đồng.

Một mô hình nghiệp vụ tốt cho biết không chỉ kiện nào được đi, mà còn kiện nào chưa được đi vì lý do gì, ai xử lý, khi nào cần xét lại và bằng chứng nào khép kín lần chuyển. Giữ đúng ranh giới đó giúp bước tập kết không làm sai trạng thái vận đơn, kết quả giao một phần hay số tiền COD ở các chặng sau.

## Tài liệu tham khảo

1. [GS1 UK — Creating SSCCs and logistics labels](https://www.gs1uk.org/knowledge-hub/barcodes/how-do-i-create-ssccs-and-logistics-labels): tra cứu nhận diện đơn vị logistics và liên kết nhãn với thông tin gửi trước cho bên nhận, phục vụ đối chiếu đúng kiện.
2. [GS1 — EPCIS and CBV Implementation Guideline 2.0](https://ref.gs1.org/guidelines/epcis-cbv/2.0.0/): tra cứu cách diễn giải sự kiện, thời điểm ghi nhận, điểm đọc và vị trí nghiệp vụ khi phân tích nhật ký quét tại nguồn/đích.
3. [Oracle Fusion Cloud — How the Reserve, Pick, and Confirm Shipments Process Works](https://docs.oracle.com/en/cloud/saas/supply-chain-and-manufacturing/26d/faims/how-the-reserve-pick-and-confirm-shipments-process-works.html): đối chiếu một mô hình sản phẩm cụ thể về yêu cầu chuyển hàng vào khu staging và bước xác nhận xuất riêng; không coi cấu hình Oracle là chính sách chung cho mọi kho.
