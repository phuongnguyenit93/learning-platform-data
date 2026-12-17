# Từ chối nhận hoặc nhận có ghi nhận bất thường theo thỏa thuận

> Quyết định nhận một kiện phải trả lời rõ hãng có chấp thuận đưa kiện vào dịch vụ hay chưa, ai đang giữ kiện và bất thường nào đã được xác nhận tại thời điểm bàn giao. Một dòng ghi chú không tự cho phép bỏ qua điều kiện nhận, còn việc từ chối cung cấp dịch vụ không làm hàng đã cầm giữ tự quay về người gửi.

## Mục tiêu học tập

- Phân biệt quyết định nhận dịch vụ, nhận giữ thực tế và kết quả bàn giao trả của một kiện bị từ chối.
- Lập hồ sơ bất thường đúng mức kiểm, phạm vi kiện, bằng chứng và thẩm quyền phê duyệt.
- Thiết kế bảng quyết định cho nhận bình thường, nhận có ghi nhận, chờ và từ chối mà không đi vòng điều kiện dịch vụ.
- Kiểm chứng kết quả theo từng kiện khi nhận tách, chứng từ đồng bộ muộn hoặc quyết định bị rút lại.
- Đối chiếu COD kế hoạch, thực thu và thực nộp để không quy tiền của kiện chưa nhận thành thiếu nộp.

Bài học phân tích điểm quyết định tại lấy hàng và tiếp nhận vào mạng logistics: nhận bình thường, nhận có ghi nhận bất thường, chưa quyết định hoặc từ chối. Đây là thiết kế nghiệp vụ cho hàng thông thường như sách, cốc sứ và vải; các chính sách, mã, thời điểm và số tiền trong ví dụ đều là giả định. Với hàng chưa rõ tính chất hoặc có dấu hiệu nguy hiểm, nhân viên không tự thử, mở, đóng lại hay vận chuyển để xác minh; chuyển cho đầu mối chuyên trách theo quy trình an toàn của đơn vị.

## 1. Phân biệt bốn kết quả quyết định và việc nhận giữ thực tế

Tên trạng thái phải diễn đạt được điều đã xảy ra, không dùng một nhãn “ngoại lệ” thay cho mọi tình huống.

| Kết quả | Ý nghĩa nghiệp vụ trong dịch vụ giả định | Hàng được đi tiếp? | Điều phải lưu |
|---|---|---|---|
| Nhận bình thường | Đã kiểm trong phạm vi quy định, đủ điều kiện nhận và có chấp nhận bàn giao | Theo phạm vi dịch vụ đã chốt | Kiện, mức kiểm, bên giao/nhận, thời điểm và chứng từ |
| Nhận có ghi nhận bất thường | Một bất thường cụ thể đã được mô tả; chính sách cho phép nhận trong tình trạng đó và đúng người đã phê duyệt | Chỉ trong phạm vi quyết định cho phép | Hiện trạng gốc, căn cứ, người xác nhận, điều kiện kèm theo và trách nhiệm xử lý |
| Chờ quyết định | Còn thiếu căn cứ, chấp thuận hoặc điều kiện để kết luận | Không tự đưa vào luồng khai thác | Điểm đang giữ, giới hạn thao tác, chủ việc và bước xác minh tiếp |
| Từ chối nhận | Không chấp thuận đưa phần hàng đó vào dịch vụ tại lần kiểm này | Không | Lý do, phạm vi, quyết định, thông báo và kết quả trả/không nhận thực tế |

Một kiện “chờ quyết định” có thể vẫn ở người gửi; cũng có thể đã được di chuyển vào khu giữ tạm theo thỏa thuận riêng. Hai trường hợp này phải phân biệt. Nếu kho đã giữ tạm, cần hồ sơ ai nhận giữ, để làm gì, tại đâu, được làm gì và bằng chứng kết thúc giữ tạm. Không tự đồng nhất giữ tạm với nhận vận chuyển, nhưng cũng không được xóa việc đã giữ hàng.

Tương tự, “từ chối” là kết quả xét dịch vụ, còn “đã trả lại người gửi” là kết quả bàn giao vật lý. Nếu kiện nằm trong khu giữ tạm và người gửi chưa đến nhận, hệ thống phải hiển thị cả hai: dịch vụ bị từ chối, kiện còn đang do đơn vị giữ tạm chờ bàn giao trả. Chỉ đóng việc giữ tạm khi bên nhận lại xác nhận đúng kiện.

### Ghi nhận bất thường không phải kết luận miễn trách nhiệm

Một dòng “thùng móp, khách tự chịu” không đủ làm hồ sơ quyết định. Nó không cho biết móp ở đâu, phần hàng nào bị ảnh hưởng, ai đã thấy tình trạng đó hoặc chính sách nào cho phép nhận. Bài học không suy ra hiệu lực pháp lý, mức bồi thường hay trách nhiệm gây hỏng từ ghi chú này.

Cần tách ba câu hỏi:

1. **Quan sát:** thực tế thấy điều gì ở đúng kiện, trong mức kiểm nào?
2. **Chấp thuận dịch vụ:** tình trạng đó có được nhận theo cấu hình đang áp dụng và có đủ thẩm quyền không?
3. **Giải quyết tổn thất:** nếu sau này có khiếu nại, những bằng chứng nào được sử dụng và ai có thẩm quyền kết luận?

Nhận có ghi nhận bất thường chỉ giải quyết câu hỏi thứ hai trên nền dữ kiện của câu hỏi thứ nhất. Nó không tự giải quyết trước câu hỏi thứ ba.

## 2. Chốt đúng đơn vị quyết định trước khi ghi nhận

Trong một đơn nhiều kiện, quyết định thường cần chi tiết theo kiện hoặc phần hàng được quản lý rõ, không chỉ theo đầu đơn.

| Đối tượng | Vai trò trong bài toán nhận gửi | Không được suy ra |
|---|---|---|
| Đơn hàng | Gom nhu cầu thương mại và chỉ dẫn của khách | Một kiện bị từ chối nghĩa là cả đơn bị hủy |
| Kiện hàng | Đơn vị vật lý được kiểm, tiếp nhận, bảo lưu hoặc từ chối | Nhìn bao bì ngoài là đã kiểm đủ nội dung |
| Vận đơn | Tham chiếu phạm vi dịch vụ và những kiện thuộc phạm vi đó | Nhãn đã in nghĩa là hãng đã nhận kiện |
| Lần giao | Một lượt thực hiện công việc giao đến người nhận | Nhật ký lấy hàng hoặc quét lại là một lần giao cuối |

Phiếu nhận gửi cần nối được đơn, mã kiện và vận đơn nhưng không làm mất kết quả riêng. Ví dụ, vận đơn có ba kiện dự kiến, chỉ hai kiện được nhận: kết quả là “nhận 2/3 kiện dự kiến”, kèm danh sách nhận và danh sách từ chối. Không tự ghi “đã nhận đủ” từ mã vận đơn chung hoặc đổi số dự kiến từ ba xuống hai chỉ để số liệu nhìn khớp.

Nếu doanh nghiệp chỉ cung cấp dịch vụ nhận cả bộ, không cho nhận tách, cần chờ quyết định cho toàn phạm vi liên quan. Khả năng nhận tách phải là một điều kiện đã chốt, không phải lựa chọn tùy hứng của người lấy hàng. Khi khách đồng ý thay phạm vi yêu cầu, lưu phiên bản mới và quan hệ với bản cũ; không xóa dấu vết kiện bị từ chối ở lần trước.

## 3. Phạm vi kiểm và ngôn ngữ mô tả bất thường

Bất thường cần được mô tả ở mức nhân viên có thể chứng minh. Không viết mạnh hơn những gì đã kiểm.

| Dữ kiện quan sát | Cách ghi có thể đối chiếu | Cách ghi vượt căn cứ |
|---|---|---|
| Một góc thùng bị móp, nhãn vẫn đọc được | “K-B: góc trên bên nhãn bị móp; ảnh HT-B-01, chụp cùng mã kiện” | “Hàng bên trong chắc chắn đã vỡ” |
| Băng dán ngoài có dấu mở lại | “Đường dán mặt trên có hai lớp băng; chưa mở kiểm nội dung” | “Người gửi đã thay hàng” |
| Nhãn và bảng kê không cùng mã kiện | “Nhãn K-C, dòng kê K-D; chưa phân giải được danh tính” | “Đã nhận K-C theo mã gần giống” |
| Bề mặt thùng sách bị ướt | “Vùng ướt mặt đáy, ảnh HT-C-01; chưa kiểm nội dung” | “Mười quyển sách đều hỏng” |
| Mức kiểm chỉ gồm đếm mã kiện | “Đã đối chiếu hai mã kiện và bao bì ngoài” | “Đủ và đúng toàn bộ sản phẩm” |

Một hồ sơ bất thường tốt có bảy thành phần:

- Mã hồ sơ, đúng mã kiện và vị trí quan sát trên kiện.
- Thời điểm phát sinh/quan sát, địa điểm, người thực hiện và nguồn ghi nhận.
- Mô tả trung tính, không tự kết luận nguyên nhân hoặc bên gây ra.
- Mức kiểm: chỉ bên ngoài, kiểm chứng từ hay mở kiểm được cho phép.
- Bằng chứng có liên kết rõ với kiện: ảnh, biên bản, xác nhận hoặc kết quả kiểm liên quan.
- Ý kiến các bên, kể cả trường hợp chưa đồng ý với mô tả.
- Quyết định áp dụng: nhận, nhận có ghi nhận, chờ hay từ chối; ai phê duyệt và điều kiện nào phải thực hiện tiếp.

Ảnh một thùng méo không có mã, thời điểm và quan hệ với bàn giao chỉ là dữ liệu cần xác minh, chưa đủ để gắn vào mọi kiện của vận đơn. Không chụp hoặc lưu thông tin người nhận không cần thiết cho mục đích nhận gửi; quyền xem bằng chứng nên theo vai trò công việc.

Nếu hai bên bất đồng, lưu cả nội dung khai báo và kết quả đã được xác minh. Việc người gửi không ký không tự biến kiện thành “tốt”, cũng không tự chứng minh họ có lỗi. Chính sách phải nêu bước chờ, người xử lý và cách bàn giao lại hàng đang giữ; nhân viên không sửa mô tả chỉ để lấy được chữ ký.

## 4. Bảng quyết định: khi nào được nhận có ghi nhận bất thường?

Doanh nghiệp cần xác định trước những tình trạng được phép xử lý bằng ghi nhận và những tình trạng buộc dừng. Không dùng ghi nhận như đường đi vòng qua chính sách.

| Tình trạng của kiện và căn cứ | Chính sách/thẩm quyền | Kết quả đề xuất | Công việc còn mở |
|---|---|---|---|
| Khớp định danh, đủ mức kiểm, không có bất thường thuộc phạm vi kiểm | Đủ điều kiện nhận | Nhận bình thường | Bàn giao vào mạng theo kế hoạch |
| Bất thường bao bì đã mô tả đủ; chính sách cho phép nhận với điều kiện cụ thể | Đúng người duyệt; các bên đã xác nhận theo quy trình | Nhận có ghi nhận bất thường | Chuyển hồ sơ hiện trạng cùng kiện và kiểm điều kiện ở chặng sau |
| Có bất thường thuộc diện phải khắc phục trước nhận | Chưa có kết quả khắc phục được nghiệm thu | Chờ hoặc từ chối tại lần kiểm | Người gửi khắc phục; hẹn kiểm lại nếu còn nhu cầu |
| Danh tính kiện hoặc phạm vi chứng từ chưa khớp | Chưa đủ căn cứ | Chờ xác minh | Phân giải danh tính, không nhận sang mã đoán |
| Tình trạng ngoài phạm vi được phép nhận có ghi nhận | Người gửi đồng ý nhưng nhân viên không có quyền ngoại lệ | Không tự nhận | Chuyển người có thẩm quyền hoặc từ chối theo chính sách |
| Hàng đã ở khu giữ tạm, xét dịch vụ không đạt | Có quyết định từ chối | Từ chối dịch vụ, giữ riêng trạng thái đang giữ tạm | Bàn giao trả đúng bên, đúng kiện và chứng từ |
| Hàng đã được nhận vào mạng rồi mới phát hiện bất thường | Đã phát sinh nhận giữ hợp lệ | Mở ngoại lệ sau nhận, không giả lập chưa từng nhận | Kiểm soát vị trí, xác minh và quyết định tiếp tục/khắc phục/hoàn |

Trong các dòng trên, thông báo cho khách là một công việc cần xác nhận kết quả. “Đã gửi thông báo” không mặc định khách đã chấp thuận phạm vi hay điều kiện mới. Nếu quyết định cần chấp thuận, lưu nội dung được trình, người có quyền chấp thuận, thời điểm và phiên bản; phản hồi của người không có quyền chỉ là thông tin bổ sung.

### Ba giới hạn cần giữ khi thiết kế ngoại lệ

**Giới hạn hàng:** quyết định chỉ áp dụng cho kiện nêu trong hồ sơ, không lan sang kiện khác có cùng vận đơn.

**Giới hạn hành động:** được nhận giữ chưa chắc được mở kiểm, được chuyển chặng hoặc được giao người nhận. Mỗi điều kiện cần gắn với hành động được phép tiếp theo.

**Giới hạn thời gian và phiên bản:** người duyệt cho nhận sau khi đóng lại phải gắn với lần đóng đã đối chiếu. Không dùng quyết định của bao bì cũ cho một kiện đã đổi cấu trúc hoặc thay nội dung.

## 5. Luồng nhận gửi có kiểm soát và điểm bàn giao

```mermaid
flowchart TD
    A["Xác định kiện và yêu cầu dịch vụ"] --> B["Kiểm trong phạm vi được phép"]
    B --> C["Ghi hiện trạng và bằng chứng"]
    C --> D{"Đủ điều kiện nhận bình thường?"}
    D -->|Có| E["Xác nhận bàn giao từng kiện"]
    D -->|Không| F["Đối chiếu chính sách và quyền quyết định"]
    F --> G{"Được nhận có ghi nhận bất thường?"}
    G -->|Có| H["Chốt điều kiện và xác nhận các bên"]
    H --> E
    G -->|Chưa đủ căn cứ| I["Chờ xác minh có người xử lý"]
    G -->|Không| J["Từ chối đúng phạm vi"]
    I --> F
    J --> K["Xác nhận hàng chưa nhận hoặc bàn giao trả"]
    E --> L["Chuyển kiện cùng hồ sơ hiện trạng"]
    L --> M["Đối chiếu tại chặng tiếp theo"]
    M --> N["Giao hoặc hoàn theo bằng chứng riêng"]
```

Điểm chuyển nhận giữ trong ví dụ là lúc bên nhận chấp nhận từng kiện theo phiếu bàn giao, không phải lúc tạo phiếu, đến địa điểm hay quét thử mã. Với quyết định nhận có ghi nhận bất thường, phiếu bàn giao phải tham chiếu hồ sơ hiện trạng và điều kiện đi tiếp. Không chỉ để ghi chú trên màn hình chăm sóc khách hàng trong khi kho và đối tác không thấy.

Khi chặng sau nhận kiện, họ cần biết hiện trạng đã ghi ở nguồn và mức kiểm trước đó. Nếu phát hiện dấu hiệu khác, tạo quan sát mới với mốc thật; không sửa ảnh hay ghi chú ở đầu nguồn để biến tình trạng mới thành “đã có sẵn”. Mặt khác, nhân viên không được kết luận bên trước gây hỏng chỉ vì chặng sau là người phát hiện. Hệ thống giữ chuỗi bằng chứng cho người có thẩm quyền đánh giá.

Đối với kiện bị từ chối khi vẫn ở người gửi, không phát sinh tuyến nhận giữ trong mạng. Nếu có chi phí kiểm hoặc lấy hụt theo thỏa thuận, theo dõi ở hồ sơ phí riêng, không biến thành COD đã thu. Với kiện đã nhận rồi cần trả về, dùng luồng hoàn/bàn giao trả tương ứng; không xóa sự kiện nhận để giảm công việc.

## 6. Ví dụ hoàn chỉnh: nhận hai kiện, từ chối một kiện và giữ dấu vết bất thường

### 6.1. Dữ kiện và chính sách giả định

Khách gửi S-09 tạo đơn `DH-903`, vận đơn `VD-903`, dự kiến ba kiện. Các khoản COD được khách phê duyệt phân bổ theo kiện; phí vận chuyển được thanh toán riêng, không nằm trong COD.

| Kiện | Hàng khai báo | COD dự kiến | Quan sát tại lấy hàng |
|---|---|---:|---|
| K-A | Sách | 300.000 đồng | Thùng khô, nhãn khớp, không thấy bất thường bên ngoài |
| K-B | Cốc sứ | 450.000 đồng | Một góc thùng móp; chưa mở kiểm nội dung |
| K-C | Vải | 250.000 đồng | Đáy thùng bị ướt; chưa kiểm nội dung |
| Tổng | Ba kiện dự kiến | 1.000.000 đồng | Chưa phải tổng hàng hãng đã nhận |

Dịch vụ học tập đã chốt các điều kiện:

1. Được nhận tách từng kiện. Chỉ kiện thực nhận mới được đưa vào mạng; không tự xóa kiện chưa nhận khỏi phiên bản yêu cầu gốc.
2. Tình trạng móp góc ngoài như K-B chỉ được nhận khi giám sát duyệt dựa trên mức kiểm đã quy định, có hồ sơ hiện trạng được xác nhận và kiện vẫn đáp ứng điều kiện dịch vụ. Không suy ra hàng bên trong nguyên vẹn.
3. Thùng có vùng ướt như K-C không được nhận vào dịch vụ trong lần kiểm này; nhân viên không có quyền bỏ qua bằng ghi chú. Khách giữ kiện và có thể đề nghị kiểm lại sau khi khắc phục bằng yêu cầu tiếp theo.
4. Nhận giữ có hiệu lực khi nhân viên và người gửi xác nhận danh sách từng kiện trên phiếu bàn giao. Quét “đến điểm lấy” không chuyển nhận giữ.
5. COD chỉ ghi thực thu khi có kết quả giao tương ứng và bằng chứng khoản thu. Nhận gửi, nhận có ghi nhận bất thường và từ chối không tự tạo khoản thu của người nhận.

Đây là điều kiện của tình huống, không phải quy định chung về mọi vết móp, mọi hàng vải hoặc mọi hãng vận chuyển.

### 6.2. Nhật ký sự việc và quyết định

Các mốc giờ thuộc ngày D0, trừ các dòng D1.

| Mốc | Sự việc và bằng chứng | Kết quả được ghi |
|---|---|---|
| 08:00 | Nhân viên đến điểm lấy, mở công việc PC-91 | Công việc lấy đang thực hiện; chưa nhận kiện nào |
| 08:05 | Quét ba mã để đối chiếu với bảng kê dự kiến | Biết ba kiện được xuất trình; chưa chấp nhận bàn giao |
| 08:10 | Ghi HT-B-01: góc thùng K-B móp, ảnh gắn mã kiện; người gửi xác nhận mô tả, chưa mở nội dung | Có hiện trạng quan sát của K-B, chưa tự kết luận nguyên nhân/hư hỏng bên trong |
| 08:15 | Giám sát duyệt QD-B-01 cho K-B theo chính sách trên; nhân viên nhận thông tin duyệt | K-B được phép nhận có ghi nhận, còn phải xác nhận bàn giao |
| 08:20 | Phiếu BG-91 được hai bên xác nhận chỉ có K-A và K-B; thiết bị tạm ngoại tuyến | Nhân viên đã nhận giữ A và B; B liên kết HT-B-01/QD-B-01 |
| 08:22 | Hồ sơ TC-C-01 ghi K-C bị từ chối; người gửi xác nhận vẫn giữ C | C không được đưa vào mạng; công việc nhận C kết thúc bằng từ chối ở lần này |
| 09:10 | Thiết bị gửi BG-91 và các hồ sơ quyết định lên hệ thống | Hệ thống có căn cứ chấp nhận mốc nhận giữ 08:20, không đổi mốc sự việc thành 09:10 |
| 09:12 | Gửi lại cùng BG-91 do chưa nhận phản hồi | Không tạo thêm hai kiện thực nhận, không thêm phiếu bàn giao mới |
| 09:15 | Bản quét 08:05 của K-C đến muộn | Bổ sung lịch sử đối chiếu; không đổi từ chối thành đã nhận |
| 10:10 | Kho H-01 nhận A và B theo BG-92; xác nhận tình trạng ngoài, tham chiếu hồ sơ B | Chuyển nhận giữ đúng hai kiện; giữ nguyên hiện trạng nguồn, không tự xác nhận nội dung B |
| D1 14:00 | LG-A-01 giao A, POD-A-01 hợp lệ, khoản TH-A-01 là 300.000 đồng | A giao thành công, thực thu 300.000 đồng |
| D1 14:20 | LG-B-01 không giao được vì người nhận vắng; chưa thu tiền | B còn ở luồng giao; giữ lượt thất bại, không coi hiện trạng thùng là nguyên nhân thất bại |
| D1 16:00 | LG-B-02 giao B, POD-B-02 và khoản TH-B-02 là 450.000 đồng được chấp nhận | B giao thành công tại lượt hai; thực thu tổng A+B là 750.000 đồng |
| D1 theo kỳ nộp | Bảng kê BK-91 có hai khoản thu trên; quỹ thực nhận 740.000 đồng | Chênh nộp 10.000 đồng, mở hồ sơ tiền riêng |

POD-B-02 xác nhận kết quả của lần giao B theo mức kiểm của dịch vụ. Nó không tự chứng minh rằng toàn bộ hàng bên trong từng được mở kiểm ở điểm gửi, cũng không xóa HT-B-01. Nếu phát sinh khiếu nại sau giao, lập hồ sơ riêng, liên kết chứng từ trước/sau; không kết luận sẵn quyền lợi chỉ từ việc có ghi nhận ở nguồn.

### 6.3. Sản phẩm đầu ra: bảng phạm vi và trạng thái cuối

| Phạm vi | Kết quả nhận gửi | Bên giữ/kết quả hàng tại mốc cuối | Tiền |
|---|---|---|---|
| K-A | Nhận bình thường tại BG-91 | Người nhận đã nhận theo LG-A-01/POD-A-01 | Thu 300.000 đồng |
| K-B | Nhận có ghi nhận HT-B-01, duyệt QD-B-01 | Người nhận đã nhận theo LG-B-02/POD-B-02; lịch sử LG-B-01 được giữ | Thu 450.000 đồng |
| K-C | Từ chối tại TC-C-01 | Người gửi vẫn giữ; chưa có nhận giữ vào mạng | Chưa thu 250.000 đồng, không phải thiếu nộp |
| VD-903 | Nhận 2/3 kiện dự kiến; phạm vi thực nhận là A+B | Hai kiện thực nhận đã giao, còn lịch sử từ chối C của yêu cầu gốc | Thực thu 750.000 đồng; thực nộp 740.000 đồng; chênh 10.000 đồng |
| DH-903 | Nhu cầu C chưa được thực hiện trong luồng này | Không gọi toàn bộ nhu cầu thương mại là đã giao đủ | Không cộng COD kế hoạch của C vào tiền thất thoát |

Kiểm tra số học:

- COD kế hoạch gốc: 300.000 + 450.000 + 250.000 = **1.000.000 đồng**.
- COD thuộc hai kiện thực nhận và đã giao: 300.000 + 450.000 = **750.000 đồng**.
- Phần kế hoạch chưa từng thu của C: **250.000 đồng**; không gộp vào chênh nộp.
- Chênh giữa thực thu và thực nộp: 750.000 − 740.000 = **10.000 đồng**.

Hồ sơ không kết luận 10.000 đồng là phí, mất cắp hoặc tiền được phép khấu trừ. Chủ hồ sơ đối soát phải xác minh theo chứng từ/thỏa thuận, trong khi kết quả giao A/B vẫn được giữ nếu bằng chứng không bị bác bỏ.

### 6.4. Vì sao chọn thiết kế này?

**Quyết định theo kiện:** giữ được cả nhận có ghi nhận B và từ chối C mà không buộc A phải mang trạng thái sai. Nếu khách không cho nhận tách, luồng phải chuyển về chờ quyết định toàn phần tương ứng.

**Tách điều kiện cho nhận khỏi bàn giao thật:** QD-B-01 chỉ cho phép nhận. BG-91 mới chứng minh lúc nào bên nhận thực sự nhận giữ; nếu khách mang B về trước bàn giao, không có nhận giữ giả.

**Bảo toàn hiện trạng theo mốc:** HT-B-01 là dữ kiện đầu nguồn. Chặng sau tạo quan sát của mình, không thay mô tả gốc; nhờ đó có thể đối chiếu khi nảy sinh tranh chấp.

**Độc lập hàng và tiền:** COD dự kiến của C chưa thu không bị gán cho nhân viên như tiền thiếu nộp. Hai khoản thu thật mới được nối vào BK-91 và đối chiếu với 740.000 đồng quỹ xác nhận.

**Giữ hai loại thời điểm:** 08:20 là sự việc, 09:10 là lúc hệ thống biết. Báo cáo lịch sử tại 08:45 có thể chưa biết kết quả, nhưng báo cáo hồi cứu sau khi chứng từ được kiểm chấp nhận phải diễn đạt được mốc thực tế mà không giả vờ hệ thống biết sớm hơn.

### 6.5. Nhánh biên độc lập: từ chối dịch vụ khi đang giữ tạm

Nhánh này thay cho diễn biến K-C trong luồng chính, không cộng thêm kiện hay COD vào kết quả trên.

Giả sử người gửi đồng ý cho điểm lấy giữ tạm K-C để chờ giám sát xét, có phiếu GT-C-01 nêu rõ không được đưa vào mạng. Sau đó giám sát từ chối. Trạng thái đúng là: dịch vụ bị từ chối, K-C vẫn trong khu giữ tạm, chờ người gửi nhận lại. Nhân viên không đánh dấu “chưa từng nhận giữ” hoặc “đã trả” ngay khi bấm từ chối.

Khi người gửi nhận lại đúng K-C và xác nhận BT-C-01, mới kết thúc giữ tạm. Nếu người nhận lại không có quyền hoặc mã kiện không khớp, chưa bàn giao; hồ sơ tiếp tục có chủ việc. Quyết định từ chối đã có không thay thế bằng chứng trả vật lý.

## 7. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

| Mã | Điều kiện kiểm thử từ góc nhìn vận hành | Kết quả cần quan sát |
|---|---|---|
| NG-01 | Cùng vận đơn có A nhận bình thường, B nhận có ghi nhận, C từ chối | Mỗi kiện có kết quả riêng; vận đơn không tự ghi nhận đủ ba |
| NG-02 | Người gửi đồng ý nhận B nhưng thiếu quyền duyệt theo chính sách | B chưa được xuất vào mạng chỉ nhờ chữ ký người gửi |
| NG-03 | Đã duyệt cho nhận B nhưng chưa có bàn giao thực tế | Không gán nhân viên là bên đã nhận giữ B |
| NG-04 | BG-91 xác nhận A+B rồi được gửi lại cùng định danh | Danh sách thực nhận vẫn hai kiện; không sinh thêm lần nhận hoặc khoản thu |
| NG-05 | Quét đối chiếu của C đến sau hồ sơ từ chối | Lưu lịch sử quét; kết quả dịch vụ không tự đổi thành đã nhận |
| NG-06 | Hàng ở giữ tạm và giám sát từ chối dịch vụ | Giữ riêng việc bàn giao trả; chỉ đóng sau xác nhận đúng kiện |
| NG-07 | Kho sau có quan sát mới khác hiện trạng nguồn | Tạo hồ sơ quan sát mới, giữ nguyên bản nguồn và mở xác minh nếu cần |
| NG-08 | A giao thành công, B mới thất bại lần một | Không kéo B sang đã giao; COD thực thu chỉ 300.000 đồng ở mốc này |
| NG-09 | Sau giao B, quỹ nhận 740.000 đồng | Mở chênh nộp 10.000 đồng, không cộng 250.000 đồng của C |
| NG-10 | Nhân viên sửa ghi chú bất thường sau bàn giao | Có lịch sử sửa, căn cứ và người duyệt; không thay lặng lẽ hiện trạng gốc |
| NG-11 | C được kiểm lại ngày sau và đủ điều kiện | Tạo lần xét/kết quả mới nối hồ sơ trước, không xóa việc từng từ chối |
| NG-12 | Khách đổi phạm vi hoặc rút đồng ý trong lúc thiết bị ngoại tuyến | Đối chiếu hiệu lực chỉ dẫn với bằng chứng thực tế; không giả lập thu hồi hàng đã nhận |

Các mã NG trên là quy tắc của tình huống. Khi triển khai, cần hỏi rõ ai được phê duyệt từng loại ngoại lệ, cơ chế nhận tách, bước chứng minh chấp thuận, giới hạn giữ tạm và đường chuyển cấp khi hai bên chưa thống nhất. Không để một quyền “sửa trạng thái” chung bao trùm cả quyết định nhận giữ, kết quả giao và đối soát tiền.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong vận hành | Cách sửa cụ thể |
|---|---|---|
| Ghi “nhận có ghi chú” cho mọi tình trạng không đạt | Đi vòng điều kiện nhận, không biết ai đã chấp nhận rủi ro vận hành | Chỉ cho chọn khi có loại bất thường được phép, căn cứ và đúng người duyệt |
| Người gửi ký là tự động hãng phải nhận | Bỏ qua thẩm quyền nhận của hãng và khả năng khai thác | Tách xác nhận mô tả của người gửi với phê duyệt nhận và bàn giao thực tế |
| Ghi “móp thùng, miễn trách nhiệm” thay hiện trạng cụ thể | Không truy được mức kiểm, vị trí, thời điểm hoặc căn cứ giải quyết khiếu nại | Lưu quan sát trung tính, bằng chứng và giới hạn kiểm; không tự kết luận pháp lý |
| Từ chối trên màn hình rồi coi kiện đã trả | Hàng còn ở kho nhưng không có người chịu trách nhiệm giữ | Theo dõi trạng thái vật lý và chứng từ bàn giao trả độc lập |
| Một mã vận đơn được quét là nhận đủ mọi kiện | Che mất kiện bị từ chối/thiếu trong bàn giao | So sánh tập mã thực nhận với tập dự kiến, trả kết quả chi tiết |
| Bản tin đến sau được phép đè kết quả đã chấp nhận | Quét kiểm ban đầu làm C quay thành nhận; mất hiện trạng B | Kiểm loại sự kiện, phạm vi, hiệu lực và bằng chứng trước khi áp dụng |
| Nhận có ghi nhận bị coi là xác nhận hàng bên trong tốt | Vượt mức kiểm thực tế, tạo cam kết không có căn cứ | Hiển thị rõ bên ngoài/chứng từ/nội dung và chỉ xác nhận mức đã kiểm |
| COD của kiện từ chối bị cộng vào tiền thiếu nộp | Quy trách nhiệm tiền sai và che chênh thực tế | Tách tiền kế hoạch/chưa thu, thực thu, thực nộp và khoản đang xác minh |

## Bài thực hành

### Bài 1 — Từ chối một phần, không làm sai tổng tiền

Một vận đơn có ba kiện P1, P2, P3 với COD phân bổ lần lượt 200.000, 350.000 và 150.000 đồng. Chính sách cho nhận tách; P1 nhận bình thường, P2 được duyệt nhận có ghi nhận thùng rách góc, P3 bị từ chối và vẫn ở người gửi. P1 đã giao và thu đủ; P2 giao lần đầu thất bại, chưa thu tiền. Bảng kê nộp của nhân viên hiện có 200.000 đồng và quỹ đã xác nhận thực nhận đủ khoản này.

Yêu cầu lập bảng từng kiện gồm kết quả nhận, kết quả giao, tiền đã thu, tiền chưa thu và việc còn mở. Nêu nhãn vận đơn phù hợp tại mốc này; giải thích vì sao không được coi 500.000 đồng còn lại là tiền nhân viên thiếu nộp.

### Bài 2 — Giữ tạm rồi từ chối

Kho X giữ tạm kiện T1 lúc 09:00 theo GT-10 để chờ kiểm chứng từ. Lúc 09:20 giám sát từ chối dịch vụ; 09:25 nhân viên gửi thông báo cho cửa hàng. Cửa hàng nói sẽ cử người nhận lại nhưng đến 10:00 chưa ai tới. Lúc 10:10 một người đến, cung cấp đúng mã T1 nhưng chưa có căn cứ được cửa hàng chỉ định.

Yêu cầu mô tả trạng thái T1 tại 09:30 và 10:10, người phải xử lý, những dữ kiện cần có trước khi bàn giao trả và bằng chứng kết thúc giữ tạm. Viết hai tiêu chí nghiệm thu ngăn “từ chối = đã trả”.

### Bài 3 — Quét muộn và ghi nhận khác ở chặng sau

Kiện M1 được nhận có ghi nhận góc ngoài bị móp tại nguồn lúc 08:00, phiếu BG-M-01 hợp lệ. Kho đích nhận M1 lúc 13:00, quan sát vết rách ở mặt đáy mà hồ sơ nguồn không đề cập. Đến 13:10, bản quét “đã đến điểm lấy” lúc 07:45 mới được tải lên. Người vận hành đề nghị sửa mô tả nguồn thành “móp và rách” cho đồng bộ, rồi đóng hồ sơ bất thường.

Yêu cầu quyết định đối với bản tin muộn, cách lưu quan sát mới, kết luận nào chưa đủ căn cứ và ba dữ kiện cần đối chiếu trước khi xác định hướng xử lý. Không giả định thời điểm phát hiện là thời điểm vết rách xuất hiện.

### Bài 4 — Rút quyết định khi kiện đang được giữ ngoại tuyến

Dịch vụ giả định cho nhận tách và có luồng giữ tạm riêng. Hai kiện Q1 (sách, COD 180.000 đồng) và Q2 (vải, COD 220.000 đồng) được xuất trình lúc 09:00. Q1 đủ điều kiện nhận bình thường. Q2 có bất thường bao bì; lúc 09:05, giám sát duyệt QD-Q2 cho nhận có ghi nhận nhưng quyết định chỉ được dùng nếu chưa bị rút trước lúc xác nhận bàn giao. Người gửi đồng ý rằng nếu chưa xác định được hiệu lực quyết định, đơn vị chỉ giữ tạm Q2, chưa đưa vào mạng.

Lúc 09:08, giám sát rút QD-Q2 vì cần kiểm thêm; hệ thống có bằng chứng rút đúng thẩm quyền, áp dụng cho Q2 từ 09:08. Thiết bị của nhân viên ngoại tuyến nên chưa nhận thông tin này. Lúc 09:10, nhân viên và người gửi xác nhận phiếu BG-Q có Q1 và Q2; hai kiện thật sự nằm trong khu giữ của điểm lấy. Lúc 10:00, hệ thống nhận phiếu BG-Q và cả bản gửi lại cùng định danh. Sau đối chiếu, giám sát xác nhận Q1 tiếp tục vào mạng; Q2 chỉ ở giữ tạm theo thỏa thuận đã có, không được coi là đã chấp thuận vận chuyển. Lúc 10:05, giám sát từ chối dịch vụ Q2 và giao chủ việc bàn giao trả. Lúc 10:20, một người đến biết mã Q2 nhưng chưa chứng minh được quyền nhận lại, nên chưa có bàn giao trả. Ngày D1, Q1 được giao với POD hợp lệ, thực thu và quỹ nhận đều 180.000 đồng; Q2 vẫn chưa có kết quả bàn giao trả hoặc khoản thu nào.

Lập bảng cho Q1/Q2 tại 10:10 và 10:25 gồm quyết định dịch vụ, nhận giữ được xác minh, việc được phép làm và bằng chứng còn thiếu. Lập bảng tiền tại D1, chỉ ra cách xử lý BG-Q gửi lại, lưu dấu vết bất đồng giữa phiếu nguồn và kết luận, rồi viết ba tiêu chí nghiệm thu. Không sửa phiếu gốc thành chỉ có Q1 và không giả định việc rút quyết định tự hoàn trả Q2.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Từ chối một phần:** bảng tại mốc đề bài như sau. Số tiền chưa thu không phải tiền đã thu nhưng chưa nộp, vì chỉ P1 có kết quả giao và khoản thu được xác nhận.

   | Kiện | Kết quả nhận | Kết quả giao | Đã thu | Chưa thu theo kế hoạch | Việc còn mở |
   |---|---|---|---:|---:|---|
   | P1 | Nhận bình thường | Đã giao | 200.000 | 0 | Giữ liên kết POD/khoản thu; quỹ đã nhận đủ |
   | P2 | Nhận có ghi nhận thùng rách góc | Lần đầu thất bại | 0 | 350.000 | Xử lý giao tiếp theo chính sách; giữ hiện trạng nguồn |
   | P3 | Từ chối, người gửi giữ | Chưa thực hiện | 0 | 150.000 | Người gửi quyết định khắc phục hoặc điều chỉnh nhu cầu |

   Nhãn vận đơn nên thể hiện **đã nhận 2/3 kiện dự kiến, giao thành công một phần của phạm vi thực nhận**, kèm chi tiết P2 còn mở và P3 bị từ chối. Kế hoạch gốc là 700.000 đồng, thực thu 200.000 đồng, quỹ nhận 200.000 đồng: chênh nộp bằng 0. Phần 500.000 đồng còn lại gồm 350.000 đồng chưa thu của P2 và 150.000 đồng của phần chưa nhận P3, không phải thiếu nộp.

2. **Bài 2 — Giữ tạm rồi từ chối:** tại 09:30, dịch vụ đã bị từ chối nhưng kho X còn giữ T1 theo GT-10, chờ bàn giao trả. Tại 10:10, chưa xác minh được người đến có quyền nhận, nên trạng thái nhận giữ không đổi; chủ việc của kho phối hợp cửa hàng xác nhận người được chỉ định theo quy trình. Trước bàn giao phải đối chiếu quyền nhận, đúng T1, tình trạng và phạm vi xác nhận; phiếu trả ghi người giao/nhận, mốc thực tế và liên kết GT-10/quyết định từ chối mới chứng minh kết thúc giữ tạm. Hai tiêu chí: **(a)** gửi quyết định từ chối/thông báo không tự tạo kết quả đã trả; **(b)** người chỉ biết mã mà thiếu căn cứ quyền nhận bị chặn bàn giao, hồ sơ vẫn có chủ việc. Vì vậy, biết mã hoặc đã báo khách đều không thay thế xác nhận chuyển giữ.

3. **Bài 3 — Quét muộn và quan sát mới:** lưu bản quét 07:45 như lịch sử, không hạ kết quả nhận giữ có BG-M-01 lúc 08:00. Lập quan sát tại kho đích lúc 13:00 cho vết rách đáy, gắn đúng M1, người kiểm, mức kiểm và ảnh/chứng từ; giữ nguyên hồ sơ góc móp tại nguồn. Ba nhóm dữ kiện cần đối chiếu là **mức kiểm/ảnh nguồn**, **tình trạng và phạm vi từng bàn giao trung gian**, **bằng chứng kiểm tại đích**. Chưa đủ căn cứ xác định vết rách xuất hiện lúc nào, ai gây ra hoặc quyền bồi thường. Không đóng ngoại lệ chỉ vì đã thống nhất cách viết: quan sát mới phải được xử lý bằng quyết định có căn cứ, không bằng sửa lùi mô tả nguồn.

4. **Bài 4 — Quyết định bị rút và nhận giữ thực tế:** bảng kết quả phải giữ cả sự việc vật lý và quyết định được xác minh, thay vì chọn một bên để xóa bên còn lại.

   | Mốc | Kiện | Quyết định dịch vụ | Nhận giữ được xác minh | Được làm tiếp | Căn cứ còn thiếu để kết thúc phần đang mở |
   |---|---|---|---|---|---|
   | 10:10 | Q1 | Nhận bình thường | Điểm lấy đã nhận lúc 09:10 theo BG-Q | Tiếp tục bàn giao vào mạng đúng quy trình | Xác nhận bên nhận của chặng tiếp theo; chưa có giao cuối |
   | 10:10 | Q2 | Từ chối lúc 10:05; QD-Q2 đã bị rút từ 09:08 | Điểm lấy đang giữ tạm từ sự việc 09:10 | Giữ đúng phạm vi thỏa thuận, tổ chức bàn giao trả | Người có quyền nhận lại và chứng từ bàn giao trả |
   | 10:25 | Q1 | Không có thay đổi từ dữ kiện mới | Giữ mốc nhận được xác minh; không tự giả định đã giao chặng | Tiếp tục công việc đã được phép | Bằng chứng của công đoạn thực sự tiếp theo |
   | 10:25 | Q2 | Vẫn từ chối | Vẫn ở giữ tạm, chưa trả | Chủ việc xác minh quyền người đến nhận | Căn cứ chỉ định hợp lệ, đối chiếu kiện và xác nhận trả |

   | Phạm vi tại D1 | COD kế hoạch gốc | Thực thu được chấp nhận | Quỹ thực nhận | Chênh nộp | Việc còn mở |
   |---|---:|---:|---:|---:|---|
   | Q1 | 180.000 | 180.000 | 180.000 | 0 | Không suy ra đã chuyển tiền cho người gửi nếu chưa có chứng từ |
   | Q2 | 220.000 | 0 | 0 | Không phát sinh từ dữ kiện này | Bàn giao trả kiện đang giữ tạm |
   | Tổng | 400.000 | 180.000 | 180.000 | 0 | Tách 220.000 chưa thu khỏi tiền đã thu |

   BG-Q gốc vẫn ghi hai kiện đã được giao vật lý và bối cảnh nhân viên chưa nhận bản rút. Hồ sơ đối chiếu phải nối BG-Q, QD-Q2, quyết định rút/hiệu lực 09:08 và kết luận chỉ giữ tạm Q2; không dùng phiếu nguồn để hợp thức hóa vận chuyển sau khi điều kiện đã mất hiệu lực, cũng không xóa việc điểm lấy đang giữ kiện. Bản gửi lại cùng BG-Q chỉ bổ sung dấu vết truyền, không tạo nhận giữ lần hai. Ba tiêu chí nghiệm thu: **(a)** bản tin BG-Q trùng không tăng số kiện/phiếu; **(b)** Q2 không được xuất vào mạng hoặc gắn đã trả chỉ vì đã rút/từ chối dịch vụ; **(c)** trả Q2 chỉ hoàn tất sau khi xác minh đúng người/kiện và đọc lại chứng từ bàn giao trả, trong khi COD chưa thu của Q2 không thành thiếu nộp. Các kết luận này dựa vào điều kiện hiệu lực và thỏa thuận giữ tạm đã cho trong đề, không phải quy tắc pháp lý chung.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ghi nhận người gửi đã ký mô tả thùng móp chưa đủ để cho kiện vào mạng?
2. Nhận có ghi nhận bất thường có đồng nghĩa đã xác định nguyên nhân tổn thất hoặc miễn trách nhiệm không?
3. Một kiện bị từ chối có nhất thiết nghĩa là đơn vị chưa từng nhận giữ kiện đó không?
4. Vì sao quét đối chiếu mã kiện không thay thế phiếu xác nhận bàn giao?
5. Khi phát hiện vết rách ở chặng sau, phải sửa hồ sơ nguồn hay tạo quan sát mới? Vì sao?
6. Nếu kiện không nhận có COD kế hoạch 250.000 đồng, còn kiện đã giao thu 750.000 và quỹ nhận 740.000, chênh nộp cần xác minh là bao nhiêu?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Chưa đủ:** chữ ký có thể chỉ xác nhận hiện trạng. Vẫn phải kiểm chính sách cho phép nhận, thẩm quyền phê duyệt, điều kiện kèm theo và bàn giao thực tế của đúng kiện.
2. **Không:** hồ sơ ghi điều đã quan sát và điều kiện chấp thuận dịch vụ. Xác định nguyên nhân, trách nhiệm hoặc quyền lợi khiếu nại cần quy trình và người có thẩm quyền riêng, không suy ra từ một ghi chú.
3. **Không:** kiện có thể đang do đơn vị giữ tạm theo thỏa thuận trước khi bị từ chối dịch vụ. Phải theo dõi bàn giao trả, vì quyết định từ chối không di chuyển hàng vật lý.
4. **Vì khác ý nghĩa:** quét chứng minh việc đọc/đối chiếu mã trong bối cảnh đã ghi, còn phiếu bàn giao được chấp nhận mới xác nhận phạm vi và mốc chuyển nhận giữ theo chính sách của tình huống.
5. **Tạo quan sát mới:** giữ thời điểm, mức kiểm và bằng chứng của từng chặng để đối chiếu. Sửa lùi nguồn sẽ làm mất khả năng biết tình trạng nào thật sự được nhìn thấy ở đâu.
6. **10.000 đồng:** 750.000 − 740.000. Khoản 250.000 chưa thu của kiện bị từ chối là phần kế hoạch chưa thực hiện, không cộng vào thiếu nộp; chưa được tự coi chênh 10.000 là phí hay gian lận.

</details>

## Checklist nghiệm thu

- [ ] Kết quả nhận/từ chối được ghi đến đúng kiện hoặc phần hàng có định danh, không chỉ ở đầu vận đơn.
- [ ] Hồ sơ tách quyết định dịch vụ khỏi nhận giữ thực tế, giữ tạm và kết quả bàn giao trả.
- [ ] Mỗi bất thường có mô tả trung tính, mức kiểm, mốc quan sát, người thực hiện và bằng chứng đúng kiện.
- [ ] Nhận có ghi nhận chỉ áp dụng khi chính sách, người duyệt và điều kiện đi tiếp đều được xác minh.
- [ ] Trường hợp không đủ căn cứ, không an toàn hoặc vượt thẩm quyền có chủ việc/chuyển cấp, không được đi vòng bằng ghi chú.
- [ ] Phạm vi nhận tách và danh sách kiện thực nhận được đối chiếu với phiên bản yêu cầu, không xóa phần từ chối.
- [ ] Quyết định rút/sửa có hiệu lực và dấu vết nguồn; không làm mất bằng chứng hàng đã được giữ thực tế.
- [ ] Bản tin trùng không thêm kiện, bàn giao hoặc khoản thu; bản tin muộn không tự lùi kết quả đã xác minh.
- [ ] Giao/hoàn và POD gắn đúng kiện, lần thực hiện; quan sát chặng sau không sửa lùi hiện trạng nguồn.
- [ ] COD kế hoạch/chưa thu, thực thu, thực nộp và chênh lệch có đối chiếu riêng, không gán tiền của kiện từ chối thành thiếu nộp.

## 8. Ghi nhớ khi chốt hồ sơ nhận gửi

Một quyết định dùng được cần nối được **kiện cụ thể → mức kiểm và hiện trạng → chính sách/thẩm quyền → kết quả chấp thuận → bàn giao vật lý → công việc còn mở**. Trong chuỗi đó, nhận có ghi nhận không phải nhận vô điều kiện, từ chối dịch vụ không phải đã trả hàng, và phản hồi đồng bộ không phải một lần bàn giao mới.

Khi thấy một số tổng hoặc nhãn tổng, quay lại kiểm phạm vi. Hai kiện đã nhận không làm kiện thứ ba được nhận; hàng đã giao không chứng minh tiền đã nộp; quan sát bất thường không tự xác định bên gây ra. Hồ sơ đúng giữ được những ranh giới này cả khi nhận tách, dữ liệu gửi lại, cập nhật đến muộn hoặc phải giải quyết việc trả hàng sau từ chối.

## Tài liệu tham khảo

- [GS1 — Core Business Vocabulary: inspecting](https://ref.gs1.org/cbv/BizStep-inspecting): tra cứu cách phân biệt hoạt động kiểm tra đối tượng với các bước nghiệp vụ khác; các nhãn quyết định trong bài là thiết kế dịch vụ giả định, không phải ánh xạ bắt buộc từng trạng thái vào CBV.
- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): tham khảo mô hình sự kiện về đối tượng, địa điểm, thời điểm và bối cảnh, hỗ trợ giữ dấu vết nguồn khi chia sẻ dữ liệu xuyên các bên. Chuẩn không tự quyết định thẩm quyền nhận, mức bồi thường hay chính sách COD của ví dụ.
- [UPS Việt Nam — Supporting Documents Required for Claims](https://www.ups.com/vn/en/support/file-a-claim/supporting-documents): xem ví dụ chính thức về hồ sơ mô tả hàng và bằng chứng ảnh phục vụ xác minh khiếu nại; không lấy yêu cầu riêng của UPS làm điều kiện nhận gửi chung cho mọi doanh nghiệp.
