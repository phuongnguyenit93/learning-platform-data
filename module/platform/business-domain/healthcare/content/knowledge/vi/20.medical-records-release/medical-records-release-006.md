# Cấp kết quả qua quầy, cổng người bệnh và người được ủy quyền

> **Trọng tâm bài học:** Thiết kế chuỗi cấp kết quả để xác định đúng chủ thể, người nhận, phạm vi quyền, kênh và phiên bản thực sự được bàn giao. **Nguyên tắc cốt lõi:** Kiểm tra lại quyền và phiên bản ngay trước khi cấp; lưu riêng bằng chứng chuẩn bị, bàn giao, thông báo và truy cập thay vì gộp thành một cờ “đã trả kết quả”.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và lần cấp kết quả trong một yêu cầu nhận tài liệu.
- Xây dựng điều kiện cấp qua quầy, cổng người bệnh và người được ủy quyền mà không đồng nhất đăng nhập, thanh toán hoặc quan hệ gia đình với quyền nhận.
- Thiết kế các trạng thái chuẩn bị, sẵn sàng, bàn giao và thất bại theo từng kênh, kèm bằng chứng kiểm chứng được.
- Xử lý kết quả sửa đổi, thu hồi quyền nhận, nghi ngờ hồ sơ trùng và cấp lặp có lưu vết.
- Tính toán phí dịch vụ, trách nhiệm từng bên và khoản hoàn; đối chiếu riêng với quyết định quyền truy cập.

## 1. Phạm vi bài học

Cấp kết quả là quá trình đưa **đúng phiên bản kết quả được phép cung cấp** tới **đúng người nhận**, qua **đúng kênh**, với bằng chứng đủ để đối chiếu khi có sai lệch. Việc một kết quả đã được hoàn thành trong hệ thống nguồn chưa tự động có nghĩa là mọi người liên quan đều được xem, tải hoặc nhận bản in.

Bài học tập trung vào nghiệp vụ của cơ sở y tế: yêu cầu nhận kết quả, đối chiếu chủ thể, kiểm tra quyền nhận, chuẩn bị bản cung cấp, bàn giao và xử lý các thay đổi sau bàn giao. Không hướng dẫn đọc ý nghĩa chuyên môn của kết quả, chẩn đoán hoặc điều trị.

**Toàn bộ mã, dữ kiện, thời hạn và chính sách bên dưới là giả lập cho cơ sở học tập CS-MÔ-PHỎNG.** Đây là tình huống thiết kế nghiệp vụ, không phải tư vấn pháp lý hay quy định áp dụng chung. Điều kiện giấy tờ, hình thức ủy quyền, thời hạn lưu trữ và các trường hợp đặc thù phải do bộ phận có thẩm quyền của cơ sở xác định trước khi triển khai. Bài không dùng tên thật, thông tin định danh thật hoặc đường dẫn truy cập kết quả thật.

## 2. Những đối tượng phải tách biệt

| Đối tượng | Ý nghĩa trong cấp kết quả | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Chủ thể mà kết quả thuộc về; có thể có vấn đề trùng hoặc cần đối soát định danh | Hai hồ sơ có tên giống nhau không mặc nhiên là một người |
| Lịch hẹn | Dự kiến tiếp nhận người bệnh hoặc thực hiện dịch vụ | Có mã hẹn không đồng nghĩa có quyền nhận toàn bộ kết quả |
| Lượt khám | Ngữ cảnh phục vụ thực tế của cơ sở | Nhận một lượt không mặc nhiên cho phép nhận mọi lượt khác |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ cụ thể | Có chỉ định không có nghĩa đã có kết quả được phát hành |
| Kết quả | Tài liệu hoặc đối tượng kết quả, có phiên bản và trạng thái phát hành | Phiên bản vừa tạo chưa chắc là phiên bản được cấp |
| Yêu cầu cấp | Phạm vi tài liệu, người nhận, kênh và mục đích được ghi nhận cho một lần xử lý | Yêu cầu được tiếp nhận chưa phải quyết định cho phép |
| Quyền nhận | Căn cứ nghiệp vụ cho một người nhận trong phạm vi, kênh và thời hạn cụ thể | Người trả tiền hoặc người đi cùng chưa chắc có quyền nhận |
| Gói cấp | Tập phiên bản tài liệu thực tế đã được chốt để cung cấp | Danh sách tài liệu đang xem trên màn hình chưa phải gói đã bàn giao |
| Lần bàn giao | Một sự kiện cấp bản in, cho phép truy cập hoặc chuyển giao tài liệu theo kênh | Một thông báo gửi thành công không chứng minh người nhận đã đọc |

Ví dụ: hồ sơ `NB-MP-041` có lịch hẹn `LH-MP-071`, lượt khám `LK-MP-081`, hai chỉ định `CD-MP-091` và `CD-MP-092`. Kết quả `KQ-MP-101/v1` thuộc chỉ định thứ nhất đã được phép cấp; chỉ định thứ hai đã hủy trước thực hiện nên không có kết quả. Yêu cầu “nhận kết quả của lượt này” phải dựa trên tài liệu thực sự tồn tại và đủ điều kiện. Không tạo thêm một tài liệu kết quả chỉ vì chỉ định từng thuộc cùng lượt.

Các lần đặt trùng lịch cũng không phải các bằng chứng nhận kết quả khác nhau. Nếu hai lịch hẹn được xử lý về cùng một lượt thực tế, hệ thống vẫn phải dựa vào quan hệ hồ sơ, lượt, chỉ định và kết quả đã được xác nhận, thay vì lấy số lịch hẹn để tạo thêm quyền nhận.

## 3. Ba trục kiểm tra trước khi cấp

Một quyết định cấp cần trả lời ba câu hỏi độc lập.

### 3.1. Tài liệu nào được phép cấp?

- Kết quả thuộc hồ sơ và ngữ cảnh nào?
- Phiên bản nào đang có hiệu lực để cung cấp?
- Đã có trạng thái cho phép cấp từ quy trình nguồn chưa?
- Có yêu cầu tạm giữ, thay thế hoặc xử lý sai lệch đang hiệu lực không?
- Phạm vi yêu cầu là một kết quả, một nhóm tài liệu hay một giai đoạn cụ thể?

Nhân viên cấp không tự sửa nội dung chuyên môn hoặc tự chuyển một bản nháp thành bản được phép cấp. Nếu trạng thái nguồn không rõ, yêu cầu được chuyển tới vai trò có thẩm quyền xử lý phát hành, không được giải quyết bằng việc “in tạm”.

### 3.2. Ai được nhận?

Cần phân biệt **người yêu cầu**, **người thực hiện thao tác**, **người được nhận** và **người bệnh là chủ thể dữ liệu**. Bốn vai trò có thể trùng nhau nhưng không phải lúc nào cũng trùng.

Ví dụ một nhân viên quầy thực hiện yêu cầu do người bệnh tạo trên cổng; người được ủy quyền đến nhận bản in. Hồ sơ xử lý phải thể hiện cả ba người tham gia thay vì chỉ ghi tên nhân viên quầy.

### 3.3. Được nhận bằng cách nào và ở thời điểm nào?

Quyền nhận phải gắn với kênh được phép và còn hiệu lực tại thời điểm quyết định cấp. Một ủy quyền nhận bản in ở quầy không tự động trở thành quyền truy cập tài khoản cổng người bệnh. Một lần xem kết quả trên cổng cũng không tự động cho phép cấp bản sao cho một người khác.

Trong mô hình giả lập của bài:

```text
CÓ_THỂ_CẤP = đúng_chủ_thể
          VÀ kết_quả_được_phép_cấp
          VÀ đúng_phiên_bản
          VÀ người_nhận_hợp_lệ
          VÀ quyền_còn_hiệu_lực
          VÀ phạm_vi_bao_phủ_tài_liệu
          VÀ kênh_được_cho_phép
          VÀ không_có_chặn_đang_hiệu_lực
```

Đây là quy tắc nghiệp vụ minh họa, không phải công thức thay thế phê duyệt cho mọi tình huống thực tế. Thanh toán và đối soát bảo hiểm được kiểm tra theo quy trình tài chính riêng, không thay thế bất kỳ điều kiện quyền nhận nào trong biểu thức trên.

## 4. Tác nhân và giới hạn trách nhiệm

| Vai trò | Trách nhiệm trong bài | Giới hạn |
|---|---|---|
| Người bệnh | Tạo yêu cầu, chọn tài liệu, chọn kênh; thiết lập hoặc thu hồi ủy quyền theo quy trình được chấp thuận | Không tự thay đổi trạng thái phát hành của kết quả |
| Người được ủy quyền | Nhận đúng phạm vi, kênh, số lần và thời hạn đã ghi nhận | Không dùng việc đã nhận một tài liệu để mở rộng sang tài liệu khác |
| Nhân viên quầy | Đối chiếu yêu cầu, xác minh người nhận theo quy trình cơ sở, chuẩn bị và bàn giao | Không tự thêm tài liệu, bỏ qua quyền hoặc sửa kết quả |
| Bộ phận quản lý hồ sơ/cấp tài liệu | Xử lý trường hợp cần xem xét, phạm vi không rõ hoặc thông tin mâu thuẫn | Phải lưu lý do và căn cứ quyết định, không hợp thức hóa cấp sai bằng sửa lịch sử |
| Vai trò phát hành kết quả | Xác lập trạng thái có thể cung cấp, điều chỉnh và phiên bản thay thế theo phân công | Không đồng nhất phát hành kết quả với xác nhận người nhận đã được bàn giao |
| Bộ phận tài chính | Đối chiếu phí, hoàn tiền và phần nghĩa vụ từng bên | Không có quyền nhận kết quả chỉ vì đang xử lý viện phí |
| Quản trị quyền và hỗ trợ cổng | Hỗ trợ trạng thái tài khoản, quyền truy cập và sự cố theo phân công | Không tự nhận quyền đọc nội dung chỉ vì có quyền quản trị kỹ thuật |
| Kiểm soát/kiểm toán được phân quyền | Đối chiếu quyết định và sự kiện cấp trong phạm vi nhiệm vụ | Không mặc nhiên cần xem toàn bộ nội dung kết quả |

Các trường hợp người đại diện theo căn cứ khác với ủy quyền, người chưa thành niên, người mất khả năng tự thực hiện hoặc yêu cầu từ bên thứ ba không được ép vào luồng ủy quyền đơn giản của bài. Hệ thống cần tuyến xem xét riêng và quy tắc đã được cơ sở phê duyệt; bài không kết luận ai đương nhiên có quyền trong các trường hợp đó.

## 5. Quy trình chung và các điểm chốt

```mermaid
flowchart TD
    A[Tiếp nhận yêu cầu và phạm vi tài liệu] --> B[Đối chiếu chủ thể hồ sơ]
    B --> C{Chủ thể đã rõ?}
    C -- Chưa --> H[Tạm giữ để xem xét hồ sơ]
    C -- Rồi --> D[Kiểm tra người nhận và căn cứ quyền]
    D --> E{Quyền bao phủ tài liệu và kênh?}
    E -- Không --> I[Từ chối hoặc yêu cầu bổ sung có lý do]
    E -- Có --> F[Kiểm tra trạng thái và phiên bản kết quả]
    F --> G{Có tài liệu đủ điều kiện?}
    G -- Chưa --> J[Ghi nhận chờ phát hành]
    G -- Có --> K[Chuẩn bị gói và liệt kê phần chưa cấp]
    K --> L[Kiểm tra lại quyền và phiên bản trước khi cấp]
    L --> M{Còn đủ điều kiện?}
    M -- Không --> N[Dừng gói hoặc chuẩn bị lại]
    M -- Có --> O[Cấp qua kênh đã chọn]
    O --> P[Ghi nhận bằng chứng theo kênh]
    P --> Q[Đối chiếu và xử lý cấp thiếu hoặc thất bại]
```

### Điểm chốt 1: trước khi tạo gói

Tập tài liệu phải được chọn theo mã quan hệ đã xác nhận, không theo tên hiển thị hoặc một danh sách tìm kiếm chưa đối chiếu. Nếu hồ sơ đang bị nghi ngờ gắn nhầm kết quả, chuyển sang xem xét. Không gộp hồ sơ chỉ để làm cho yêu cầu cấp đi tiếp.

### Điểm chốt 2: ngay trước hành động cấp

Khoảng thời gian từ lúc nhân viên chuẩn bị đến lúc bàn giao có thể phát sinh bản sửa hoặc thu hồi quyền. Vì vậy kiểm tra ở bước tiếp nhận là chưa đủ. Khi quyền hoặc phiên bản đổi, gói đang chuẩn bị phải bị dừng hoặc tạo lại theo quy trình, không tiếp tục dùng quyết định cũ.

### Điểm chốt 3: sau hành động cấp

Ghi lại kết quả thực tế của kênh. Không gộp “đã in”, “đã đưa vào cổng”, “đã gửi thông báo” và “đã nhận” thành một nhãn hoàn tất. Một yêu cầu có nhiều tài liệu có thể được cấp một phần; phần còn lại phải có trạng thái và lý do riêng.

## 6. Cấp qua quầy

### 6.1. Trình tự nghiệp vụ

1. Nhân viên tìm yêu cầu hoặc lập yêu cầu theo thông tin đã được đối chiếu. Không đọc to nội dung kết quả hoặc để tài liệu của người khác lẫn trong tập chờ.
2. Đối chiếu người đến nhận theo quy trình cơ sở; ghi kết quả xác minh và tham chiếu bằng chứng cần thiết trong phạm vi được phân quyền. Tránh thu thập thêm bản sao giấy tờ khi không có nhu cầu đã được xác định.
3. Kiểm tra người đó là người bệnh hay người nhận theo ủy quyền. Nếu là người được ủy quyền, áp dụng kiểm tra riêng ở mục 8.
4. Chốt danh sách tài liệu và phiên bản. Màn hình cần cho thấy tài liệu chưa đủ điều kiện để nhân viên không nói nhầm rằng đã cấp toàn bộ.
5. Chuẩn bị bản in từ gói đã chốt; kiểm tra số tài liệu, số trang và mã gói theo quy trình bàn giao. Số trang dùng để đối chiếu tính đầy đủ, không chứng minh đúng người nhận.
6. Kiểm tra lại quyền và hiệu lực phiên bản tại thời điểm cấp, rồi bàn giao theo quy trình xác nhận nhận của cơ sở.
7. Ghi nhận lần bàn giao, người thực hiện, người nhận, gói tài liệu và kết quả. Nếu người nhận không nhận hoặc máy in lỗi, ghi đúng trạng thái thực tế.

### 6.2. Sự cố đặc trưng

| Tình huống | Xử lý nghiệp vụ mong đợi |
|---|---|
| Máy in báo lỗi sau khi đã xuất một số trang | Ghi lần in lỗi, đối chiếu và xử lý bản in dở theo quy trình; chưa đánh dấu bàn giao |
| Người nhận rời quầy trước khi nhận | Giữ trạng thái chờ/không bàn giao; bảo quản tài liệu theo phân công, không để người khác tự lấy |
| Đã in nhưng quyền vừa bị thu hồi trước bàn giao | Dừng giao; xử lý bản in đã tạo theo quy trình; lưu lý do dừng |
| In lại do bản in chưa bàn giao bị lỗi | Liên kết lần in lại với lần lỗi, không tạo giả một lần nhận mới |
| Yêu cầu bản sao sau khi đã nhận | Tạo lần cấp bổ sung có căn cứ và quan hệ với lần trước; kiểm tra quyền hiện hành |
| Không xác định chắc đã bàn giao hay chưa | Chuyển trạng thái cần đối chiếu; không tự ghi “chưa nhận” để cấp lại cho nhanh |

Phiếu thu, phiếu hẹn hoặc mã yêu cầu có thể hỗ trợ tìm đúng giao dịch. Chúng không tự thay thế việc xác minh người nhận và quyền nhận theo quy trình cơ sở.

## 7. Cấp qua cổng người bệnh

### 7.1. Những trạng thái cần tách

Trong cổng giả lập, các sự kiện được ghi riêng:

- **Được phép hiển thị:** tài liệu đã đáp ứng điều kiện cấp cho tài khoản có quan hệ chủ thể hợp lệ.
- **Sẵn sàng trên cổng:** tài liệu đã được đặt vào vùng truy cập của đúng người nhận.
- **Thông báo đã gửi:** đã gửi thông báo có tài liệu sẵn sàng, nhưng không gửi kèm nội dung kết quả trong thông báo của tình huống này.
- **Có truy cập được ghi nhận:** hệ thống ghi nhận thao tác xem theo khả năng của cổng.
- **Có tải bản sao được ghi nhận:** ghi nhận thao tác tải; không suy ra rằng người bệnh đã hiểu nội dung hay đã chuyển bản sao cho ai.

Đăng nhập thành công chỉ cho biết tài khoản đã qua bước đăng nhập của hệ thống. Quyết định cho tài khoản đó xem tài liệu vẫn cần quan hệ chủ thể, phạm vi quyền và hiệu lực tài liệu. Nếu quan hệ tài khoản với hồ sơ chưa rõ, tuyến hỗ trợ phải xác minh trước khi mở quyền; không chọn hồ sơ dựa trên tên gần giống.

### 7.2. Thông báo và cấp tài liệu là hai công việc

Một thông báo có thể thất bại trong khi tài liệu đã sẵn sàng trên cổng. Ngược lại, thông báo được gửi nhưng tài liệu chưa truy cập được là một lỗi cần đối chiếu. Thiết kế cần theo dõi riêng hai việc để không gửi lặp thông báo hoặc cấp lặp tài liệu khi xử lý lại.

Trong bài, nội dung thông báo chỉ nêu có tài liệu cần xem và hướng dẫn dùng cổng đã biết của cơ sở. Không chứa nội dung kết quả, mã truy cập có thể sử dụng, số định danh thật hoặc đường dẫn thật. Việc người dùng đổi địa chỉ liên hệ không tự đổi chủ thể của hồ sơ hay quyền nhận đã thiết lập.

### 7.3. Cấp qua cổng khi có người được ủy quyền

Nếu cơ sở giả lập chưa cung cấp cơ chế tài khoản đại diện được phê duyệt thì ủy quyền nhận tại quầy **không thể** dùng để mở truy cập cổng cho người được ủy quyền. Không hướng dẫn dùng chung tài khoản hoặc mật khẩu người bệnh.

Nếu sau này bổ sung cơ chế đại diện trên cổng, đó là một kênh quyền riêng cần đặc tả: tài khoản người nhận được xác định độc lập, phạm vi tài liệu, thời hạn, hành động được phép và cách chấm dứt quyền. Không sao chép nguyên quyền người bệnh sang tài khoản đại diện.

## 8. Nhận bởi người được ủy quyền

Ủy quyền là căn cứ có phạm vi, không phải một nhãn “được lấy hộ” áp dụng vĩnh viễn. Bộ dữ liệu nghiệp vụ giả lập có thể gồm:

| Thuộc tính | Ví dụ giả lập | Ý nghĩa kiểm tra |
|---|---|---|
| Mã quyền | `UQ-MP-201` | Liên kết quyết định cấp với căn cứ cụ thể |
| Chủ thể dữ liệu | `NB-MP-041` | Hồ sơ mà quyền áp dụng |
| Người nhận | `NN-MP-051` | Người đã được xác minh độc lập tại quầy |
| Phạm vi | Chỉ `KQ-MP-101`, phiên bản hiện hành được phép cấp | Không bao phủ kết quả khác của cùng lượt |
| Kênh | Quầy | Không bao phủ truy cập cổng |
| Hành động | Nhận một gói bản in | Không phải quyền sửa hoặc yêu cầu toàn bộ hồ sơ |
| Thời gian hiệu lực | 08:00 ngày mô phỏng N đến 17:00 ngày N | Đối chiếu tại thời điểm bàn giao theo giờ cơ sở |
| Giới hạn | Một lần bàn giao thành công | Chuẩn bị hoặc in lỗi chưa tiêu hao lượt nhận trong bài |
| Trạng thái | Hiệu lực, thu hồi, hết hạn, đã sử dụng | Không chỉ kiểm tra sự tồn tại của mã quyền |
| Căn cứ xác nhận | Tham chiếu hồ sơ xác minh giả lập | Truy vết quyết định, không đưa dữ liệu nhạy cảm vào màn hình đại trà |

Ở CS-MÔ-PHỎNG, phạm vi “phiên bản hiện hành được phép cấp của `KQ-MP-101`” bao phủ bản sửa cùng đối tượng kết quả. Nếu ủy quyền chỉ rõ đúng `v1`, không tự đổi thành `v2`; phải chuyển xem xét hoặc bổ sung quyền. Quy tắc này cần được nêu rõ trong yêu cầu, không để nhân viên tự hiểu chữ “kết quả” theo cách khác nhau.

Khi hai quầy đồng thời chuẩn bị cùng quyền một lần, hệ thống phải ngăn hai lần bàn giao cùng tiêu thụ một quyền. Cách người học cần đặc tả là kết quả nghiệp vụ: chỉ một lần được xác nhận thành công; lần còn lại nhận được trạng thái đã sử dụng/cần đối chiếu, không phải gợi ý bỏ qua kiểm tra để tiếp tục.

Nếu người đến nhận nói mình là người thân, người trả tiền hoặc được nhờ bằng lời nhưng chưa có căn cứ phù hợp với quy trình đã chấp thuận, nhân viên không tự mở rộng quyền. Ghi nhận yêu cầu bổ sung hoặc tuyến xem xét và chỉ thông báo lý do ở mức cần thiết, không tiết lộ rằng người bệnh đang có loại kết quả nào cho người chưa được xác minh quyền.

## 9. Mô hình dữ liệu và trạng thái phục vụ đối chiếu

### 9.1. Dữ liệu tối thiểu ở mức nghiệp vụ

Một yêu cầu cấp cần liên kết được:

- Mã yêu cầu, hồ sơ chủ thể, lượt và chỉ định liên quan khi cần giới hạn phạm vi.
- Người yêu cầu, người nhận dự kiến và kênh yêu cầu.
- Từng tài liệu được yêu cầu, quyết định đủ/chưa đủ điều kiện và lý do.
- Căn cứ quyền nhận, kết quả kiểm tra, thời điểm và vai trò kiểm tra.
- Mã gói, danh sách cặp mã kết quả/phiên bản, thời điểm chốt gói.
- Từng lần cấp hoặc thử cấp, kênh thực tế, người thao tác và bằng chứng theo kênh.
- Liên hệ với lần cấp trước, bản sửa, sự kiện thu hồi quyền hoặc sự cố nếu có.

Bản ghi cấp phải giữ danh sách phiên bản đã cấp tại thời điểm đó. Không chỉ lưu một liên kết luôn trỏ về “bản mới nhất”, vì khi bản mới xuất hiện sẽ mất câu trả lời “lúc trước đã cấp gì?”. Nhật ký không cần chép toàn bộ nội dung kết quả; quyền đọc nhật ký và nội dung phải được phân tách theo nhiệm vụ.

### 9.2. Trạng thái yêu cầu

| Trạng thái giả lập | Khi dùng | Có chứng minh đã nhận không? |
|---|---|---|
| Tiếp nhận | Đã ghi được yêu cầu và phạm vi ban đầu | Không |
| Chờ xác minh | Chưa rõ người nhận, quyền hoặc chủ thể | Không |
| Chờ phát hành | Quyền có thể hợp lệ nhưng tài liệu chưa được phép cấp | Không |
| Sẵn sàng | Đã có gói đủ điều kiện, chưa hoàn tất cấp theo kênh | Không |
| Cấp một phần | Một số tài liệu đã được cấp; số khác còn lý do chờ | Chỉ đối với phần đã cấp với bằng chứng tương ứng |
| Hoàn tất cấp theo kênh | Các tài liệu trong phạm vi đã đạt sự kiện hoàn tất được định nghĩa cho kênh | Không tự chứng minh đã đọc hoặc hiểu |
| Từ chối/đóng yêu cầu | Có lý do kết thúc mà không cấp phần tương ứng | Không |
| Cần đối chiếu | Trạng thái thực tế hoặc bằng chứng bàn giao chưa rõ | Chưa được kết luận |

Điều kiện “hoàn tất” cần được diễn đạt theo từng kênh. Ở quầy là xác nhận bàn giao theo quy trình. Ở cổng, có thể là sẵn sàng cho người nhận truy cập theo chính sách đã công bố; sự kiện xem và tải vẫn được lưu riêng. Không cộng các trạng thái đó thành một chỉ số “người bệnh đã nhận và đọc”.

Một yêu cầu đóng không xóa các lần bàn giao trước đó. Một quyền hết hạn cũng không làm biến mất lịch sử cấp hợp lệ khi quyền còn hiệu lực.

## 10. Kết quả sửa đổi, thu hồi quyền và hồ sơ trùng

### 10.1. Kết quả sửa đổi

Giả sử `KQ-MP-101/v2` thay thế `v1` sau khi `v1` đã được cung cấp:

1. Giữ nguyên bằng chứng lần cấp `v1`, gắn quan hệ `v2` thay thế `v1` và thời điểm hiệu lực theo hệ thống nguồn.
2. Các yêu cầu chưa bàn giao phải được đánh giá lại; gói `v1` đang chờ không được âm thầm tiếp tục như không có thay đổi.
3. Trên cổng, bản hiện hành phải nhận diện rõ; việc xem bản lịch sử nếu được phép phải có nhãn không còn hiện hành theo thiết kế được duyệt.
4. Tạo công việc xử lý bản sửa cho những lần cấp bị ảnh hưởng. Chọn người nhận và kênh liên hệ theo quyền hiện hành, không mặc nhiên gửi lại cho mọi người từng nhận.
5. Ghi kết quả thông báo hoặc cấp bản sửa tách khỏi sự kiện phát hành bản sửa.

Bản giấy hoặc bản sao đã tải nằm ngoài khả năng thu hồi tuyệt đối của hệ thống. Trạng thái “không còn được phép tải” không được diễn đạt thành “mọi bản cũ đã bị xóa”. Bài chỉ yêu cầu lưu vết, hạn chế lần cấp tiếp theo và thực hiện quy trình xử lý bản sửa/sự cố của cơ sở, không yêu cầu nhân viên cấp diễn giải thay đổi chuyên môn.

### 10.2. Thu hồi hoặc hết hạn quyền

Thu hồi quyền tác động đến hành động còn chưa thực hiện và quyền truy cập còn có thể kiểm soát theo thiết kế. Cần ghi thời điểm có hiệu lực, phạm vi và yêu cầu bị ảnh hưởng. Nếu một bản in đã bàn giao hợp lệ trước đó, giữ sự thật lịch sử; nếu việc cấp xảy ra sau mốc thu hồi hoặc thời điểm không xác định được, chuyển xem xét thay vì sửa lùi thời gian.

### 10.3. Nghi ngờ hồ sơ trùng

Nếu `NB-MP-041` và `NB-MP-042` bị nghi trùng, không cấp tài liệu của cả hai để “tránh thiếu”. Quy trình xác nhận và gộp hồ sơ phải có người có thẩm quyền phê duyệt, quan hệ nguồn và dấu vết thay đổi. Sau khi gộp, cần đánh giá lại liên kết tài khoản, quyền nhận và phạm vi từng yêu cầu. Gộp định danh không mặc nhiên mở rộng một ủy quyền vốn chỉ bao phủ một kết quả cụ thể.

## 11. Tách quyền nhận khỏi viện phí và bảo hiểm

Tình huống tài chính giả lập có hai dịch vụ trong lượt `LK-MP-081`:

| Khoản | Giá ban đầu | Người bệnh chịu | Bên bảo hiểm giả lập chịu | Trạng thái |
|---|---:|---:|---:|---|
| Dịch vụ A | 500.000 đồng | 200.000 đồng | 300.000 đồng | Đã thực hiện, có kết quả A |
| Dịch vụ B | 300.000 đồng | 300.000 đồng | 0 đồng | Đã thu người bệnh, sau đó hủy trước thực hiện |

Người bệnh đã nộp tổng cộng 500.000 đồng. Khi dịch vụ B được hủy hợp lệ và khoản 300.000 đồng đã hoàn thành hoàn tiền, số thu ròng từ người bệnh còn 200.000 đồng. Tổng giá trị dịch vụ còn lại là 500.000 đồng, phân bổ 200.000 đồng cho người bệnh và 300.000 đồng cho bên bảo hiểm giả lập. Phần bảo hiểm được phân bổ chưa tự chứng minh đã được thanh toán; nếu chưa có khoản nhận, phải ghi là còn đối chiếu/chưa thu theo dữ kiện tài chính.

Hệ quả đối với cấp kết quả:

- Không được tạo hoặc cấp một “kết quả B” chỉ vì dịch vụ B từng xuất hiện trên phiếu thu.
- Nếu tiền hoàn còn đang xử lý thì theo dõi khoản phải hoàn, không làm giả rằng đã hoàn xong. Trạng thái hoàn tiền không tự xác định quyền nhận kết quả A.
- Người đã trả thay 500.000 đồng không tự được xem kết quả A.
- Bên bảo hiểm chịu 300.000 đồng không tự được cấp toàn bộ kết quả qua luồng người bệnh. Yêu cầu từ bên thứ ba cần quy trình và căn cứ riêng.
- Nếu có phí bản sao hoặc phí cấp tài liệu, phải có chính sách cơ sở được phê duyệt, báo rõ khoản đó và ghi chứng từ riêng. Không tự đặt ra “phí mở quyền” trong luồng này.

Bài không đưa ra quy tắc chung về việc được hay không được giữ tài liệu vì công nợ. Nếu cơ sở có điều kiện tài chính ảnh hưởng đến cung cấp tài liệu, điều kiện đó phải được xác minh và phê duyệt phù hợp trước khi đặc tả; nhân viên không tự suy từ cột “chưa thanh toán” thành quyết định từ chối.

## 12. Sản phẩm mẫu: một kết quả, ba tình huống nhận

### 12.1. Dữ kiện

Tất cả sự kiện diễn ra trong ngày mô phỏng N, theo giờ cơ sở; các mã không đại diện cho người thật.

- Chủ thể `NB-MP-041`, tài khoản cổng đã đối chiếu `TK-MP-061`, lượt `LK-MP-081`.
- Dịch vụ A có kết quả `KQ-MP-101/v1`, được phép cấp lúc 09:00.
- Dịch vụ B đã hủy trước thực hiện và không có kết quả; tài chính theo mục 11.
- Quyền `UQ-MP-201` cho `NN-MP-051` nhận một gói bản in tại quầy trong ngày N, phạm vi là **phiên bản hiện hành được phép cấp của `KQ-MP-101`**. Quyền không bao phủ cổng hoặc kết quả khác.
- Quy trình nguồn phát hành `KQ-MP-101/v2` thay `v1` lúc 09:30. Không yêu cầu người học xác định nội dung sửa đổi chuyên môn.
- Ba nhánh dưới đây độc lập khi có ghi rõ đặt lại trạng thái, không cộng thành ba lần sử dụng cùng một quyền một lần.

### 12.2. Nhánh A: người được ủy quyền nhận tại quầy

| Mốc mô phỏng | Sự kiện | Kết quả nghiệp vụ cần có |
|---|---|---|
| 09:10 | Tiếp nhận `YC-MP-301`, xác minh người nhận và quyền | Chỉ chọn kết quả A; B được ghi là không có kết quả do hủy |
| 09:20 | Chuẩn bị `GC-MP-401` chứa `KQ-MP-101/v1` | Chưa có bàn giao, chưa tiêu hao quyền một lần |
| 09:30 | `v2` được phát hành thay `v1` | Gói `GC-MP-401` phải bị dừng trước bàn giao |
| 09:35 | Kiểm tra lại, tạo `GC-MP-402` chứa `v2` | Quyền còn hiệu lực và bao phủ bản hiện hành, có thể đi tiếp |
| 09:40 | Bàn giao bản in của `GC-MP-402` thành công | Ghi lần bàn giao, người nhận, nhân viên, phiên bản; quyền được đánh dấu đã sử dụng |
| 09:45 | Có yêu cầu nhận thêm bằng chính quyền đó | Không cấp tự động; ghi lý do đã sử dụng và hướng xử lý yêu cầu bổ sung |

Điểm chấp nhận: người nhận không nhận `v1` lúc 09:40; lịch sử gói `v1` bị dừng vẫn tồn tại; không thêm kết quả B; không tạo hai lần bàn giao thành công từ một quyền một lần. Nếu nhân viên đã in `v1` lúc 09:20, bản in đó được xử lý theo quy trình tài liệu không bàn giao của cơ sở.

### 12.3. Nhánh B: chủ thể xem qua cổng

Đây là một yêu cầu độc lập của chính người bệnh, không sử dụng quyền `UQ-MP-201`.

- Lúc 09:15, `v1` đã sẵn sàng trong vùng truy cập của `TK-MP-061`. Thông báo gửi thất bại. Hệ thống giữ “sẵn sàng trên cổng” và “thông báo thất bại” riêng nhau.
- Lúc 09:18, có sự kiện tải `v1` được ghi nhận. Không kết luận người bệnh đã đọc hoặc hiểu kết quả.
- Lúc 09:30, `v2` được phát hành. Quy trình cập nhật bản hiện hành và tạo công việc xử lý bản sửa cho lần tải `v1`.
- Nếu thông báo bản sửa gửi thành công lúc 09:45 nhưng chưa có sự kiện truy cập `v2`, ghi đúng hai sự kiện đó. Không báo rằng `v2` đã được đọc.

Điểm chấp nhận: có thể tra cứu rằng tài khoản đã tải `v1` trước khi có `v2`; tài liệu hiện hành không bị nhầm với bản cũ; thử gửi lại thông báo không tạo thêm một kết quả nghiệp vụ hoặc thêm quyền cho người khác.

### 12.4. Nhánh C: quyền bị thu hồi trước bàn giao

Nhánh này đặt lại quyền `UQ-MP-201` về chưa sử dụng, thay cho nhánh A. Gói đã chuẩn bị chứa `v2` nhưng quyền bị thu hồi có hiệu lực lúc 09:36. Nhân viên chuẩn bị bàn giao lúc 09:40.

Kết quả mong đợi: kiểm tra lại nhận biết quyền đã thu hồi, dừng bàn giao và lưu lý do. Một lần xác minh quyền thành công lúc 09:10 không đủ cho quyết định lúc 09:40. Không tiết lộ nội dung kết quả để giải thích việc dừng với người không còn quyền. Nếu người đến nhận yêu cầu xem xét, chuyển theo tuyến đã phân công, không sửa trạng thái quyền để cho qua.

### 12.5. Hồ sơ đầu ra hoàn chỉnh và lựa chọn thiết kế

Sau nhánh A, bộ phận quản lý hồ sơ có thể đối chiếu bản ghi bàn giao dưới đây mà không cần sao chép nội dung kết quả vào nhật ký. Các mã nhân viên và bằng chứng cũng là mã giả lập, không phải địa chỉ truy cập tài liệu.

| Thành phần đầu ra | Giá trị chốt ở nhánh A | Ý nghĩa kiểm chứng |
|---|---|---|
| Yêu cầu và chủ thể | `YC-MP-301`, `NB-MP-041`, lượt `LK-MP-081` | Không suy ra chủ thể từ người trả tiền hoặc tên hiển thị |
| Người nhận và người thao tác | `NN-MP-051`; nhân viên quầy `NVQ-MP-01` | Tách người được cấp khỏi người thực hiện thao tác |
| Căn cứ và kiểm tra cuối | `UQ-MP-201`, còn hiệu lực, đúng người nhận, kênh quầy, phạm vi bản hiện hành; kiểm tra lại lúc 09:40 ngày N ngay trước giao | Không dùng riêng lần kiểm tra lúc 09:10 để kết luận quyền tại lúc giao |
| Gói được cấp | `GC-MP-402`: chỉ `KQ-MP-101/v2` | Danh sách phiên bản cố định, không phải một liên kết “mới nhất” |
| Gói không bàn giao | `GC-MP-401`: `KQ-MP-101/v1`, dừng vì có bản thay thế lúc 09:30 | Giữ lý do dừng và quan hệ với gói được chuẩn bị lại |
| Sự kiện và bằng chứng | `BG-MP-501`: bàn giao thành công 09:40 ngày N; bằng chứng xác nhận nhận theo quy trình giả lập `XN-MP-501` | Chứng minh hành động bàn giao, không chứng minh đã đọc hoặc hiểu |
| Quyền sau giao | Đã sử dụng một lần thành công; yêu cầu thêm lúc 09:45 chuyển xem xét | Không cấp lần hai tự động bằng quyền đã tiêu hao |
| Phần không có tài liệu | Dịch vụ B: hủy trước thực hiện, không có kết quả; không đưa vào gói | Không coi đây là tài liệu đang chờ phát hành hay một lần cấp thiếu |
| Đối chiếu tài chính riêng | A còn 500.000 đồng: người bệnh chịu 200.000 đồng, bảo hiểm giả lập chịu 300.000 đồng; thu ròng người bệnh 200.000 đồng sau hoàn B | Phân bổ bảo hiểm không chứng minh khoản tiền đã nhận và không cấp thêm quyền |

Ở nhánh B độc lập, chọn tình huống thông báo bản sửa gửi thành công lúc 09:45 thì hồ sơ đầu ra phải giữ đủ ba sự kiện khác nhau: `v1` sẵn sàng lúc 09:15, có tải `v1` lúc 09:18 và thông báo bản sửa gửi thành công lúc 09:45. Chưa có dữ kiện truy cập `v2`; báo cáo không được ghi đã xem `v2`. Ở nhánh C thay cho A, không có `BG-MP-501` thành công: đầu ra là gói dừng, mốc thu hồi 09:36 và lý do không bàn giao lúc 09:40. Không trộn lịch sử của ba nhánh.

Bốn lựa chọn thiết kế cần giải thích khi nghiệm thu:

1. **Chốt danh sách phiên bản trong gói:** cho phép trả lời chính xác đã cấp gì, ngay cả sau khi có bản sửa; lịch sử `v1` không bị ghi đè bởi `v2`.
2. **Kiểm tra lại sát thời điểm cấp:** xử lý khoảng trống giữa chuẩn bị và bàn giao. Bản sửa hoặc thu hồi phải dẫn tới dừng/đánh giá lại thay vì để gói cũ đi tiếp.
3. **Quyền theo tài liệu, kênh và số lần:** ngăn quyền quầy biến thành quyền cổng hoặc một lần nhận biến thành nhiều lần; in lỗi không bị tính nhầm là đã nhận.
4. **Tách bằng chứng theo kênh và tài chính:** một thông báo không chứng minh đã đọc, một khoản thu không chứng minh được nhận; mỗi sai lệch có đúng bộ phận xử lý.

Ba tiêu chí chấp nhận gắn trực tiếp với đầu ra:

| Mã | Given — Điều kiện | When — Sự kiện | Then — Kết quả quan sát được |
|---|---|---|---|
| SP-01 | Gói `v1` chưa giao, quyền bao phủ bản hiện hành | `v2` thay `v1` trước bàn giao | Dừng gói cũ, kiểm tra lại và cấp gói `v2` nếu còn đủ điều kiện; giữ lịch sử cả hai gói |
| SP-02 | Quyền quầy một lần đã có bàn giao thành công | Có yêu cầu cấp tiếp bằng cùng quyền | Không có bàn giao thành công thứ hai; lưu lý do và tuyến xem xét bổ sung |
| SP-03 | Nhánh C chưa giao và quyền thu hồi có hiệu lực 09:36 | Nhân viên chuẩn bị giao lúc 09:40 | Không bàn giao, lưu mốc thu hồi và lý do dừng; không tiết lộ nội dung cho người không còn quyền |

## 13. Tiêu chí nghiệm thu nghiệp vụ theo kênh

| Mã | Điều kiện kiểm chứng | Kết quả cần quan sát |
|---|---|---|
| CN-01 | Nhân viên chỉ chọn mã lịch hẹn, chưa đối chiếu hồ sơ và lượt | Chưa cho bàn giao tài liệu |
| CN-02 | Người nhận có phiếu thu nhưng không có quyền nhận phù hợp | Không tự cấp; ghi trạng thái và lý do cần xác minh |
| CN-03 | Quầy in xong nhưng chưa bàn giao | Có sự kiện chuẩn bị/in, chưa có sự kiện nhận |
| CN-04 | Cổng có tài liệu nhưng gửi thông báo thất bại | Không xóa tài liệu hoặc giả ghi đã thông báo thành công |
| CN-05 | Quyền chỉ cho quầy nhưng yêu cầu xem qua cổng đại diện | Không mở quyền cổng từ quyền quầy |
| CN-06 | Có bản sửa giữa chuẩn bị và bàn giao | Dừng gói cũ; xác định bản và quyền phù hợp trước khi cấp tiếp |
| CN-07 | Quyền bị thu hồi trước bàn giao | Không bàn giao bằng kết quả xác minh cũ |
| CN-08 | Một tài liệu sẵn sàng, tài liệu khác chưa phát hành | Nếu được cấp một phần theo chính sách giả lập, liệt kê rõ phần đã cấp và phần còn chờ |
| CN-09 | Nhân viên xử lý lại một thao tác có kết quả bàn giao chưa rõ | Cần đối chiếu, không tạo thêm bàn giao thành công theo suy đoán |
| CN-10 | Bản sửa xuất hiện sau khi đã tải bản cũ | Giữ lịch sử tải bản cũ, cập nhật bản hiện hành và theo dõi xử lý bản sửa |
| CN-11 | Hai hồ sơ bị nghi trùng nhưng chưa được phê duyệt gộp | Không gom tài liệu cả hai vào gói cấp |
| CN-12 | Gộp hồ sơ đã được phê duyệt | Đánh giá lại quan hệ tài khoản và quyền; không tự mở rộng phạm vi |

Các tiêu chí này kiểm tra kết quả vận hành, không hướng dẫn vượt kiểm soát truy cập hoặc khai thác hệ thống.

## Lỗi thường gặp và cách sửa

**Chỉ có một cờ “đã trả kết quả”.** Không xác định được đã in, đã bàn giao, đã có trên cổng hay đã xem. Cách sửa là định nghĩa sự kiện và bằng chứng theo kênh, rồi tổng hợp trạng thái yêu cầu từ từng tài liệu.

**Mặc định người nhà hoặc người đóng tiền được lấy.** Bỏ qua người nhận và phạm vi căn cứ có thể dẫn tới cấp cho người chưa có quyền hoặc cấp vượt phạm vi. Cách sửa là tách thông tin thanh toán, quan hệ tự khai và quyết định quyền; mọi lần cấp đều liên kết quyền hợp lệ.

**Gói tài liệu luôn lấy bản mới nhất khi mở lại.** Lịch sử không còn thể hiện bản đã cấp trước đó. Cách sửa là lưu danh sách mã kết quả và phiên bản cố định cho từng gói, đồng thời liên kết gói sửa/thay thế.

**Chỉ kiểm tra quyền ở đầu quy trình.** Gói cũ có thể được cấp sau thu hồi hoặc sau khi có bản sửa. Cách sửa là xác định một điểm kiểm tra lại ngay trước sự kiện cấp và cách dừng công việc đang chờ.

**Xử lý lỗi bằng cách bấm cấp lại.** Có thể sinh thêm lần nhận hoặc tiêu hao quyền một lần sai. Cách sửa là theo dõi trạng thái thật của từng lần thử, đối chiếu trường hợp chưa rõ và phân biệt in lại với cấp thêm.

**Nhật ký chứa quá nhiều nội dung kết quả.** Người chỉ cần đối chiếu bàn giao lại nhìn thấy dữ liệu không cần cho nhiệm vụ. Cách sửa là ưu tiên tham chiếu tài liệu, phiên bản và quyết định; phân quyền xem chi tiết riêng.

**Dùng hoàn tiền để xác định tài liệu có tồn tại.** Dịch vụ hủy, khoản hoàn và kết quả thuộc các đối tượng khác nhau. Cách sửa là lấy trạng thái kết quả từ nguồn phát hành, còn tiền thu/hoàn từ sổ tài chính; liên kết để đối chiếu chứ không thay thế lẫn nhau.

## Bài thực hành

Mỗi bài dùng bộ dữ kiện riêng, không cộng dồn tiền, quyền hoặc lịch sử với sản phẩm mẫu hay bài khác. Các bài đi từ phân loại trạng thái đến đối chiếu tiền, xử lý thay phiên bản và thiết kế sau gộp hồ sơ.

### Bài 1: thông báo không phải bằng chứng nhận

Tài liệu của `NB-BT-012` đã sẵn sàng trên cổng lúc 10:00 ngày M. Thông báo gửi thành công lúc 10:02. Chưa có sự kiện xem hoặc tải. Lúc 10:05 bộ phận hỗ trợ nhận yêu cầu “gửi lại vì chưa thấy thông báo”.

Hãy tách trạng thái tài liệu, thông báo và tương tác; đề xuất cách ghi nhận lần gửi lại mà không tạo thêm kết quả hoặc báo sai đã đọc. Không viết nội dung kết quả vào thông báo.

### Bài 2: tiền thu và quyền nhận

Dịch vụ A có phí 600.000 đồng, người bệnh chịu 250.000 đồng, bên bảo hiểm giả lập chịu 350.000 đồng; đã có kết quả được phép cấp. Dịch vụ B có phí 200.000 đồng do người bệnh chịu, đã thu nhưng bị hủy trước thực hiện và đã hoàn đủ. Người trả thay toàn bộ phần người bệnh đến quầy yêu cầu nhận A, nhưng chưa có căn cứ quyền nhận.

Hãy tính số thu ròng từ người bệnh, tổng phí dịch vụ còn lại và phần bảo hiểm chịu; xác định điều gì còn thiếu để quyết định cấp. Không coi số phân bổ cho bảo hiểm là khoản tiền đã nhận nếu đề không nêu.

### Bài 3: cấp một phần và quyền hẹp

Hồ sơ giả lập `NB-BT-011` có hai kết quả `KQ-BT-021/v1` đã được phép cấp và `KQ-BT-022/v1` chưa phát hành. Yêu cầu đề nghị nhận cả hai; quyền `UQ-BT-031` chỉ cho người nhận `NN-BT-041` nhận bản in của `KQ-BT-021/v1` tại quầy trong ngày mô phỏng M. Chính sách giả lập cho phép cấp một phần. Trước bàn giao, `KQ-BT-021/v2` được phát hành thay `v1`.

Hãy nêu: tài liệu nào có thể bàn giao ngay; vì sao không thể tự thay `v1` bằng `v2` với phạm vi quyền đã cho; trạng thái của yêu cầu; thông tin cần chuyển xem xét cho từng tài liệu. Không tự bổ sung một quyền mới trong lời giải và không coi “chưa cấp tài liệu nào” là “đã cấp một phần”.

### Bài 4: thiết kế quyết định sau gộp hồ sơ

Trong ngày mô phỏng P, `NB-BT-013` và `NB-BT-014` ban đầu bị nghi trùng. `KQ-BT-023/v1` thuộc hồ sơ thứ hai, đang được phép cấp. Quyền `UQ-BT-034` cho `NN-BT-044` nhận đúng kết quả này, một lần tại quầy, còn hiệu lực đến hết ngày P. Chưa có lần giao thành công. Cơ sở giả lập không có cơ chế tài khoản đại diện trên cổng.

Lúc 13:00, bộ phận có thẩm quyền phê duyệt gộp về `NB-BT-013`, có dấu vết nguồn và ánh xạ `KQ-BT-023/v1`. Đến 13:10, bộ phận quản lý hồ sơ đã đối chiếu lại quan hệ chủ thể của kết quả, xác nhận quyền trên vẫn hợp lệ cho đúng tài liệu và kênh quầy; chưa đối chiếu xong liên kết tài khoản cổng của người bệnh. Người được ủy quyền đề nghị được xem toàn bộ kết quả qua cổng vì “đã gộp rồi”. Không có tài liệu hoặc quyền nào khác được bổ sung.

Hãy lập bảng ba quyết định: trước phê duyệt gộp; sau đối chiếu lúc 13:10 tại quầy; yêu cầu mở cổng. Mỗi dòng nêu được/không được đi tiếp, điều kiện còn phải kiểm tra tại lúc cấp, đầu ra lưu vết và vai trò xử lý. Viết thêm hai tiêu chí Given–When–Then để ngăn việc gộp định danh tự mở rộng quyền và để kiểm tra khi quyền bị thu hồi trước bàn giao. Chỉ đặc tả kết quả nghiệp vụ, không mô tả thao tác vượt quyền hoặc dùng chung tài khoản.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

- **Bài 1:** Tài liệu sẵn sàng, thông báo đã gửi thành công, tương tác chưa được ghi nhận. Lần gửi lại là sự kiện thông báo mới liên kết cùng tài liệu/yêu cầu, không phải lần phát hành kết quả mới. Lưu thời điểm, kết quả gửi lại và lý do hỗ trợ. Chưa có cơ sở báo người bệnh đã xem hoặc đọc vì không có sự kiện tương tác.
- **Bài 2:** Người bệnh đã nộp 450.000 đồng và được hoàn 200.000 đồng, còn thu ròng 250.000 đồng. Tổng phí còn lại 600.000 đồng, gồm 250.000 đồng người bệnh chịu và 350.000 đồng bên bảo hiểm giả lập chịu. Chưa có dữ kiện đã thu khoản bảo hiểm. Người trả thay còn thiếu căn cứ quyền nhận phù hợp, dù tiền đã đối chiếu đúng; tiếp tục xác minh người nhận, phạm vi, kênh và hiệu lực trước cấp.
- **Bài 3:** Không bàn giao ngay tài liệu nào: `v1` đã bị thay thế, còn quyền chỉ đích danh `v1` không tự bao phủ `v2`. `KQ-BT-022` vừa chưa phát hành vừa nằm ngoài quyền đã cho. Yêu cầu ở trạng thái chờ xác minh phạm vi; từng tài liệu có lý do riêng. Chuyển bộ phận quản lý hồ sơ xem xét quyền đối với `v2` và phạm vi kết quả thứ hai; bộ phận nguồn xử lý tình trạng chưa phát hành theo phân công. Chưa có bàn giao nên không ghi “cấp một phần”. Chính sách cho cấp một phần không làm mất điều kiện phiên bản và quyền.
- **Bài 4:** Bảng quyết định và tiêu chí có thể như sau:

| Giai đoạn | Quyết định và kiểm tra còn lại | Lưu vết và vai trò |
|---|---|---|
| Trước phê duyệt gộp | Chưa cấp bằng cách gom hai hồ sơ; chủ thể còn cần xác nhận | Bộ phận quản lý hồ sơ ghi tạm giữ, lý do nghi trùng, chuyển tuyến phê duyệt gộp; không tự sửa quan hệ để cấp |
| Sau đối chiếu 13:10, kênh quầy | Có thể tiếp tục chuẩn bị riêng `KQ-BT-023/v1`; ngay trước giao vẫn kiểm tra người nhận, quyền chưa dùng/còn hiệu lực, phiên bản hiện hành và chặn phát sinh | Nhân viên quầy lưu quyết định đối chiếu 13:10, quyền, gói phiên bản và sự kiện bàn giao thực tế; bộ phận quản lý hồ sơ giữ ánh xạ nguồn sau gộp |
| Đề nghị xem toàn bộ qua cổng | Không mở cổng cho người được ủy quyền bằng quyền quầy; liên kết tài khoản người bệnh chưa rõ cũng không được mở dựa trên gộp | Ghi kênh/phạm vi không phù hợp; tuyến quản lý hồ sơ và hỗ trợ cổng xử lý đúng phân công, không tạo tài khoản đại diện ngoài chính sách |

  - **Given** gộp đã phê duyệt và quyền chỉ cho một kết quả tại quầy, **When** có yêu cầu xem toàn bộ qua cổng, **Then** không có quyền cổng mới và không thêm tài liệu vào phạm vi. Gộp sửa quan hệ định danh, không sinh thêm quyền.
  - **Given** gói quầy chưa giao, **When** quyền bị thu hồi có hiệu lực trước lúc giao, **Then** dừng giao và lưu mốc thu hồi, lý do, vai trò quyết định; không ghi bàn giao thành công. Đối chiếu hợp lệ lúc 13:10 không bảo đảm quyền vẫn hợp lệ lúc sau.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã lịch hẹn và phiếu thu không đủ để xác định người có quyền nhận kết quả?
2. “Sẵn sàng trên cổng”, “đã gửi thông báo” và “có tải được ghi nhận” khác nhau ở bằng chứng nào?
3. Nếu quyền cho phép “bản hiện hành” thay vì chỉ đích danh `v1`, bản sửa có làm mất nhu cầu kiểm tra lại trước giao không? Vì sao?
4. Khi không rõ một lần bàn giao đã thành công hay chưa, tại sao không nên tự đặt “chưa nhận” rồi cấp lại?
5. Thu hồi quyền có đồng nghĩa bản giấy đã giao hoặc bản sao đã tải trước đó bị xóa hết không?
6. Nhật ký quyết định cấp và nội dung kết quả có cần cùng phạm vi truy cập cho mọi nhân viên không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mã hẹn chỉ hỗ trợ xác định việc dự kiến phục vụ, phiếu thu chỉ phản ánh giao dịch tiền. Không tài liệu nào tự xác minh người nhận, phạm vi tài liệu, kênh và hiệu lực quyền; phải đối chiếu chuỗi chủ thể–kết quả–quyền.
2. Sẵn sàng chứng minh trạng thái khả dụng cho đúng tài khoản theo định nghĩa kênh; gửi thông báo chứng minh hoạt động thông tin; sự kiện tải chứng minh thao tác được hệ thống ghi nhận. Cả ba không tự chứng minh đã đọc hoặc hiểu nội dung.
3. Không. Phạm vi “bản hiện hành” trong chính sách giả lập có thể bao phủ bản sửa, nhưng phải xác định bản thực sự hiện hành và kiểm tra quyền còn hiệu lực, chưa dùng, đúng kênh tại lúc giao. Không được sửa lịch sử gói cũ thành bản mới.
4. Trạng thái chưa rõ có thể che một lần giao thật. Cấp lại ngay có nguy cơ tạo hai lần giao hoặc dùng quá quyền một lần; ghi cần đối chiếu và kiểm tra bằng chứng trước khi quyết định xử lý tiếp.
5. Không. Hệ thống chỉ kiểm soát được hành động hoặc truy cập còn trong phạm vi thiết kế. Giữ lịch sử cấp trước thu hồi và xử lý bản cũ theo quy trình, không hứa thu hồi tuyệt đối bản sao đã ra ngoài.
6. Không. Người đối chiếu có thể chỉ cần mã phiên bản, quyết định, vai trò và thời điểm. Phân quyền theo nhiệm vụ giảm lộ dữ liệu không cần thiết; nhật ký không phải bản sao đầy đủ nội dung kết quả.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi yêu cầu phân biệt được chủ thể, người yêu cầu, người nhận và người thao tác bằng mã giả lập.
- [ ] Quan hệ hồ sơ–lượt–chỉ định–kết quả đã đối chiếu; đặt trùng lịch không tạo quyền hoặc tài liệu mới.
- [ ] Gói cấp chốt từng cặp kết quả/phiên bản, giữ cả gói dừng và quan hệ gói thay thế khi có bản sửa.
- [ ] Quyết định cấp kiểm tra phạm vi, người nhận, kênh, hiệu lực và số lần ngay trước sự kiện cấp; có đầu ra dừng khi điều kiện đổi.
- [ ] Bằng chứng ở quầy tách in/chuẩn bị khỏi bàn giao; in lỗi hoặc chưa rõ bàn giao không bị ghi thành nhận thành công.
- [ ] Cổng tách sẵn sàng, gửi thông báo, xem và tải; quyền quầy không tự mở quyền cổng hoặc dùng chung tài khoản.
- [ ] Quyền một lần không có hai bàn giao thành công; lần thử chưa rõ được chuyển đối chiếu thay vì tự cấp lại.
- [ ] Bản sửa sau cấp giữ lịch sử bản cũ và công việc xử lý liên quan; thu hồi không bị mô tả là xóa được mọi bản sao ngoài hệ thống.
- [ ] Nghi trùng hồ sơ chuyển xem xét; gộp chỉ sau phê duyệt có dấu vết và phải đối chiếu lại liên kết quyền/tài khoản.
- [ ] Dịch vụ hủy không sinh kết quả giả; thu, hoàn, phân bổ người bệnh/bảo hiểm và tiền thực nhận được đối chiếu riêng với quyền nhận.
- [ ] Đầu ra đủ mã gói, người nhận, người thao tác, thời điểm, quyền và bằng chứng; nhật ký không chép nội dung không cần thiết.
- [ ] Tình huống chỉ chứa dữ liệu giả lập, không có liên kết cấp tài liệu thật; điều kiện giấy tờ/chính sách chưa phê duyệt được chuyển tuyến có thẩm quyền, không đưa lời khuyên pháp lý hay chuyên môn y tế.

## 14. Kết luận

Cấp kết quả qua nhiều kênh cần duy trì cùng một chuỗi kiểm soát: **chủ thể hồ sơ → tài liệu và phiên bản → người nhận và căn cứ quyền → kênh → bằng chứng cấp**. Mỗi kênh có điểm hoàn tất riêng nhưng không được làm thay đổi phạm vi quyền hoặc xóa lịch sử phiên bản.

Trong phân tích nghiệp vụ, hãy luôn trả lời được: “Ai đã được cấp tài liệu nào, phiên bản nào, theo quyền gì, qua đâu, khi nào và bằng chứng nào xác nhận?”. Nếu chưa trả lời được một mắt xích, yêu cầu cần được làm rõ hoặc đối chiếu, thay vì bù bằng một nhãn chung “đã trả kết quả”.

## Tài liệu tham khảo

Các liên kết dưới đây là tài liệu chuẩn công khai, không phải liên kết lấy kết quả. Bài dùng phiên bản FHIR R4 4.0.1 làm điểm tham chiếu khái niệm; các mã, trạng thái cấp theo kênh, quyền một lần và chính sách cơ sở trong ví dụ là thiết kế giả lập, không phải quy định pháp lý hoặc yêu cầu nguyên bản của FHIR.

1. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html). Tra cứu chủ thể, liên hệ yêu cầu và trạng thái của báo cáo kết quả; chỉ dùng để phân biệt đối tượng nghiệp vụ, không diễn giải nội dung chuyên môn.
2. [HL7 FHIR R4 — DocumentReference](https://hl7.org/fhir/R4/documentreference.html). Tra cứu siêu dữ liệu tài liệu, trạng thái hiện hành/thay thế và liên hệ giữa các tài liệu khi phân tích gói cung cấp có lưu vết.
3. [HL7 FHIR R4 — Consent](https://hl7.org/fhir/R4/consent.html). Tra cứu cách biểu diễn lựa chọn cho phép hoặc hạn chế theo người nhận, hành động, mục đích và thời gian; không dùng sự tồn tại bản ghi để tự kết luận ủy quyền có hiệu lực pháp lý.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra cứu bản ghi sự kiện, tác nhân, thời điểm và kết quả hành động để đặc tả dấu vết truy cập/cấp; phân biệt nhật ký đối chiếu với nội dung tài liệu được cấp.
