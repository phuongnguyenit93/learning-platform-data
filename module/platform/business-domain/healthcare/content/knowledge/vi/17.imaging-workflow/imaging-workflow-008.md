# Xử lý ca có ảnh nhưng thiếu báo cáo hoặc báo cáo chưa có ảnh

> **Trọng tâm bài học:** Phân loại đúng ca chưa khớp ảnh–báo cáo bằng đối soát hai chiều theo yêu cầu, nguồn, phiên bản, mốc và quyền quan sát, thay vì gom mọi trường hợp thành “thiếu dữ liệu”.
> **Nguyên tắc cốt lõi:** Chỉ đóng một phạm vi ngoại lệ khi có bằng chứng hợp lệ và đọc lại đúng quan hệ; việc phát hành, phản ánh hoặc đính chính dữ liệu không tự tạo dịch vụ mới, tất toán công nợ hay xác nhận hoàn tiền.

## Mục tiêu học tập

- Phân biệt thiếu đối tượng, thiếu liên kết, chưa phát hành, chưa đồng bộ và không đủ quyền quan sát.
- Lập đối soát hai chiều: từ danh mục ảnh tìm báo cáo liên quan và từ báo cáo kiểm tra tham chiếu ảnh.
- Chốt kết luận theo phạm vi yêu cầu, nguồn, phiên bản và mốc quan sát thay vì chỉ ghép tên người bệnh.
- Phân công chủ việc, xác định người được sửa nguồn và bằng chứng đọc lại trước khi đóng ngoại lệ.
- Đối chiếu phí, nghĩa vụ từng bên, tiền đã nhận và khoản phải hoàn mà không tạo dịch vụ mới từ một lần đồng bộ.

## 1. Phạm vi: đối chiếu bằng chứng, không làm cho màn hình hết cảnh báo bằng mọi giá

Một ca có dòng “đã có ảnh” chưa chắc đã có báo cáo được phát hành. Một báo cáo đã về cũng chưa chứng minh mọi tham chiếu ảnh đã được tiếp nhận, gắn đúng ca và có thể được người có quyền sử dụng. Ngược lại, việc một người không nhìn thấy ảnh có thể do giới hạn quyền hoặc bản chiếu chưa cập nhật, không phải dữ liệu ảnh không tồn tại.

Bài thuộc chương **Luồng hình ảnh** của `BUSINESS_DOMAIN_HEALTHCARE`, nối dữ liệu từ hồ sơ, lịch, lượt, chỉ định và công việc tới đầu ra cùng viện phí/bảo hiểm. Kiến thức BA nền tảng đã có trong `BUSINESS_ANALYSIS`; ở đây chỉ vận dụng vào ranh giới đối tượng, bằng chứng, phiên bản và trách nhiệm khi ảnh và báo cáo chưa khớp.

> **Giới hạn bắt buộc:** Toàn bộ mã, vai trò, giờ, giá và chính sách trong bài đều giả lập. “Ảnh” chỉ được biểu diễn bằng **tham chiếu và bản kê siêu dữ liệu trừu tượng**, không mở, đọc, tải hoặc diễn giải ảnh thật. “Báo cáo” chỉ được xét định danh, trạng thái phát hành, liên kết và phiên bản; không đọc kết luận chuyên môn. Bài không hướng dẫn vận hành thiết bị, lựa chọn dịch vụ, thông số, thủ thuật, chẩn đoán hoặc điều trị. Các xác nhận thuộc chuyên môn là đầu vào từ nguồn có thẩm quyền, không do phần mềm đối soát suy ra. Cảnh báo dữ liệu không phải quyết định dừng hay trì hoãn chăm sóc thực tế.

Sản phẩm BA mong đợi gồm hợp đồng đối chiếu, bảng ngoại lệ có chủ, dòng thời gian sửa sai và bộ tiêu chí nghiệm thu. Đây không phải hướng dẫn thực hiện một ca hình ảnh ngoài đời.

## 2. Một nhãn “thiếu” có thể che giấu nhiều nguyên nhân

Cần nói rõ **thiếu ở đâu, tại thời điểm nào, theo quyền nào và so với yêu cầu nào**. Không nên đưa mọi dòng vào một hàng đợi “bổ sung ảnh/báo cáo”.

| Điều đang quan sát | Kết luận có thể ghi | Điều chưa được phép kết luận |
|---|---|---|
| Bản kê ảnh đã được nguồn xác nhận, chưa tìm thấy báo cáo phát hành trong tập đối chiếu | Chưa có bằng chứng báo cáo phát hành ở phạm vi/mốc đã kiểm | Người phụ trách chuyên môn chưa làm việc hoặc phải tạo báo cáo mới ngay |
| Báo cáo còn nháp ở nguồn | Đã có bản nháp; chưa đủ bằng chứng phát hành theo chính sách ca | Bản nháp là đầu ra đã được phép phân phối |
| Báo cáo tham chiếu mã ảnh chưa có ở bản chiếu trung tâm | Tham chiếu chưa được đối chiếu với nguồn ảnh | Ảnh chắc chắn không tồn tại hoặc đã mất |
| Nguồn có siêu dữ liệu hợp lệ, người đối soát không có quyền xem nội dung | Có giới hạn quyền quan sát; chuyển xác minh cho vai trò được phép | Đối tượng không tồn tại; cần chia sẻ đường dẫn ngoài quyền |
| Mã ảnh và báo cáo đều tồn tại nhưng khác chỉ định/lượt/chủ thể | Có xung đột liên kết cần rà soát | Ghép được vì tên, ngày hoặc chuỗi mã gần giống |
| Một ca bị ghi nhận nhập nhầm hoặc đã hủy hợp lệ trước hoạt động | Cần kiểm tra lại phạm vi đầu ra còn phải có | Mọi ca trong danh sách đều phải được tạo đủ ảnh và báo cáo |

**Thiếu bằng chứng không đồng nghĩa bằng chứng về sự không tồn tại.** Khi nguồn không phản hồi, kết luận đúng là “chưa xác minh được”, kèm người theo dõi và lần kiểm tra tiếp theo. Không đổi thành “không có ảnh” chỉ để phân loại hết danh sách.

Một số luồng có thể có nhiều nhóm ảnh cho một báo cáo, hoặc nhiều báo cáo theo phạm vi khác nhau. Bài không đặt quy tắc phổ quát “một ca phải có đúng một ảnh và một báo cáo”. Quan hệ và điều kiện đầu ra phải do cơ sở xác định cho từng loại yêu cầu; ca học tập ở mục 10 công bố riêng giả định của nó.

## 3. Tách đúng đối tượng và hạt dữ liệu

| Đối tượng | Câu hỏi nghiệp vụ | Mã giả lập | Không được dùng thay |
|---|---|---|---|
| Hồ sơ người bệnh | Dữ liệu đang đại diện cho chủ thể nào theo nguồn nào? | `HS-I08` | Tên hiển thị hoặc mã lượt |
| Lịch hẹn | Cam kết thời gian nào đã được xác nhận? | `LH-I08` | Bằng chứng hoạt động đã xảy ra |
| Lượt phục vụ | Hoạt động tiếp nhận nào chứa yêu cầu? | `LK-I08` | Mã ca thực hiện hoặc tài khoản viện phí |
| Chỉ định/yêu cầu dịch vụ | Phạm vi nào được người có quyền yêu cầu? | `CD-A` | Phiếu in, bản báo cáo hoặc lần nhận thông điệp |
| Ca/công việc được giao | Đơn vị nào theo dõi phần việc nào? | `CA-A`, `CV-A` | Chỉ định hoặc trạng thái báo cáo |
| Bản kê nhóm ảnh | Bộ tham chiếu ảnh nào được nguồn khai báo? | `IMG-A/v1` | Nội dung ảnh hoặc bằng chứng đã đọc ảnh |
| Báo cáo và phiên bản | Bản phát hành nào thuộc phạm vi nào? | `RPT-A/v2` | Một dịch vụ mới mỗi khi thay phiên bản |
| Thông điệp/lần nhận | Dữ liệu được gửi và nhận bao nhiêu lần? | `MSG-A2`, `RCV-07` | Số ca hoặc số khoản phí |
| Hồ sơ ngoại lệ | Ai đang xử lý sự chưa khớp? | `EX-A/v1` | Đối tượng nguồn cần đính chính |
| Dòng phí/giao dịch | Căn cứ nghĩa vụ và tiền là gì? | `PG-A`, `THU-I08` | Số dòng trong danh sách ảnh |

Một dòng báo cáo tiến độ có thể đại diện cho **một phạm vi đầu ra của một yêu cầu**, không nhất thiết một tệp. Nếu ghép một dòng phí với hai phiên bản báo cáo và nhiều lần nhận thông điệp rồi cộng tổng, số tiền sẽ bị nhân lên dù không phát sinh dịch vụ.

BA nên giữ riêng ít nhất ba bảng:

1. Sổ đối tượng và quan hệ hiện hành có nguồn, phiên bản.
2. Sổ nhận/truyền và bằng chứng đối soát theo lần chạy.
3. Sổ phí, phân bổ trách nhiệm và giao dịch tiền.

Chỉ nối các bảng bằng khóa đã công bố; không lấy việc “cộng ra cùng một tổng” làm bằng chứng liên kết đúng.

## 4. Hợp đồng đối chiếu cần có trước khi chạy danh sách thiếu

### 4.1. Phạm vi đầu ra được kỳ vọng

Với mỗi loại yêu cầu trong mô hình, cần chốt:

- Đơn vị cần đối chiếu là yêu cầu, ca, phần công việc hay nhóm đầu ra nào?
- Có đòi hỏi bản kê ảnh, báo cáo phát hành hay cả hai trong phạm vi đó không?
- Trạng thái nào đủ điều kiện được tính là có bằng chứng, nguồn nào xác nhận?
- Quan hệ nhiều–nhiều nào được phép, có cần xác nhận liên kết riêng không?
- Ca hủy, nhập nhầm, chuyển đối tác hoặc ngoài phạm vi được trình bày thế nào?
- Khi không đủ quyền quan sát, ai là người xác minh thay theo quy trình được duyệt?

Quyết định đòi hỏi đầu ra chuyên môn nào là đầu vào đã được người có thẩm quyền cung cấp. BA không suy ra từ triệu chứng, nội dung ảnh hoặc kết luận báo cáo.

### 4.2. Khóa đối chiếu

Một hợp đồng tối thiểu có thể dùng:

| Nhóm dữ kiện | Nội dung cần giữ | Ví dụ lỗi nếu thiếu |
|---|---|---|
| Nguồn và phạm vi | Hệ thống cấp mã, cơ sở, loại đối tượng | Hai nơi cùng cấp `A001` bị coi là một ca |
| Chủ thể/lượt | Tham chiếu hồ sơ đã được xác minh và mã lượt | Cùng người nhưng khác lượt bị ghép chung |
| Yêu cầu/phần việc | Mã chỉ định, ca, phạm vi dòng dịch vụ | Báo cáo của một phần bị dùng đóng toàn yêu cầu |
| Quan hệ đầu ra | Mã báo cáo, bản kê ảnh và liên kết nguồn | Hai đối tượng tồn tại riêng bị giả là đã khớp |
| Phiên bản | Phiên bản hiện hành và phiên bản đã đối chiếu | ACK cho v1 được dùng xác nhận v2 |
| Trạng thái | Nguồn xác nhận phát hành, hiệu lực liên kết, khả năng quan sát | Có bản nháp bị báo là đã có báo cáo phát hành |
| Bằng chứng | Mã sự kiện, người/nguồn xác nhận, thời điểm | Không biết kết luận dựa trên dữ liệu nào |

“Cùng tên và cùng ngày” chỉ là dấu hiệu hỗ trợ tìm kiếm trong phạm vi quyền, không phải khóa xác nhận. Việc ánh xạ hoặc gộp hồ sơ trùng phải theo quyết định riêng; một cảnh báo ảnh–báo cáo không cho phép nhân viên đối soát tự gộp hồ sơ.

## 5. Năm trục trạng thái phải được giữ riêng

| Trục | Ví dụ trạng thái nội bộ của ca học tập | Ý nghĩa không bao gồm |
|---|---|---|
| Yêu cầu và phạm vi | Còn hiệu lực, hủy đã xác nhận, nhập nhầm được ghi nhận | Không khẳng định có đủ đầu ra |
| Bản kê ảnh | Chưa được nguồn xác minh, đã có xác nhận siêu dữ liệu, đang tranh chấp | Không khẳng định mọi người được xem nội dung |
| Báo cáo | Chưa thấy bản phát hành, có nháp, phát hành hợp lệ, bản đã được thay thế | Không khẳng định liên kết ảnh đã đúng |
| Quan hệ/ngoại lệ | Chưa đối chiếu, khớp theo mốc, lệch liên kết, chờ nguồn, cần xác minh quyền | Không thay trạng thái nguồn |
| Tài chính | Đang đối soát, còn phải thu, chờ hoàn, đã hoàn có chứng từ | Không xác nhận thực hiện hay phát hành |

Các trạng thái trong bảng là **thiết kế giả lập**, không phải tập mã FHIR để sao chép nguyên vào hệ thống. Một ca có thể “đã khớp quan hệ dữ liệu, còn chờ hoàn tiền”. Một bản báo cáo có thể “đã phát hành tại nguồn, liên kết địa phương đang tranh chấp”. Gộp chúng vào một cờ “xong” làm mất thông tin cần hành động.

Cần phân biệt thêm:

- **Hiệu lực nguồn:** nguồn nào tuyên bố đối tượng/phiên bản có giá trị?
- **Khả năng sử dụng theo quyền:** đối tượng có được cung cấp cho đúng vai trò trong đúng phạm vi không?
- **Phản ánh tại trung tâm:** trung tâm đã nhận và áp dụng đúng phiên bản chưa?

Không có quyền xem nội dung không cho phép kết luận nội dung không có. Ngược lại, một đường dẫn còn tồn tại cũng không chứng minh liên kết thuộc đúng lượt hoặc còn được cấp quyền.

## 6. Mốc thời gian và ảnh chụp đối soát

Giữ riêng bốn mốc khi có dữ liệu:

1. Thời điểm sự kiện hoặc phiên bản có hiệu lực theo nguồn.
2. Thời điểm nguồn phát hành/gửi thông điệp.
3. Thời điểm hệ thống đối soát nhận và ghi dữ liệu.
4. Thời điểm lần đối soát kết luận trên tập dữ liệu đã quan sát.

Cùng một mốc nghiệp vụ có thể có hai lần chạy do dữ liệu đến muộn. Báo cáo phải ghi mốc và thời điểm trích xuất, không chỉ ghi “hôm nay”.

Ví dụ độc lập: nguồn phát hành `RPT-Z/v2` lúc 10:05, trung tâm nhận 10:07. Lần chạy chốt 10:00 không thể chứa v2. Lần chạy lúc 10:10 có thể biết v2, nhưng không sửa kết luận cũ thành “đã có báo cáo từ 10:00”. Nếu nguồn đính chính giờ hiệu lực về trước, vẫn cần giữ thời điểm trung tâm biết việc đính chính ấy.

| Ảnh chụp | Cách mô tả đúng | Cách mô tả sai |
|---|---|---|
| Chốt 10:00, dữ liệu nhận tới 10:00 | Chưa có bằng chứng bản phát hành tại trung tâm ở mốc này | Chắc chắn nguồn chưa có báo cáo |
| Chạy lại 10:10, nhận v2 lúc 10:07 | Đã quan sát bản phát hành v2 và đối chiếu ở lần mới | Ghi đè kết luận của đợt 10:00 |
| Nguồn mất kết nối | Chưa xác minh thêm được; giữ bằng chứng đã có và chủ việc | Xóa xác nhận hợp lệ cũ hoặc tự đoán trạng thái mới |

Các mốc rà soát trong bài là thời hạn hành chính giả lập, không phải thời hạn chuyên môn hoặc đánh giá mức khẩn cấp của người bệnh.

## 7. Đối soát hai chiều để không bỏ lọt đầu ra mồ côi

### 7.1. Chiều từ bản kê ảnh tới báo cáo

Trong phạm vi đã duyệt, với mỗi bản kê ảnh hiện hành:

1. Xác định nguồn, chủ thể, lượt, yêu cầu và ca liên quan.
2. Kiểm tra phạm vi này có kỳ vọng báo cáo phát hành hay không.
3. Tìm bản báo cáo hiện hành đủ trạng thái và đúng quan hệ.
4. Nếu chưa đủ bằng chứng, ghi rõ thiếu phát hành, thiếu liên kết, thiếu đồng bộ hay thiếu khả năng quan sát.
5. Giao đúng đầu mối; không tự tạo báo cáo hoặc sao chép báo cáo của ca gần giống.

### 7.2. Chiều từ báo cáo tới bản kê ảnh

Với mỗi báo cáo đủ trạng thái thuộc phạm vi đối chiếu:

1. Kiểm tra bộ tham chiếu chủ thể–lượt–yêu cầu–ca tại nguồn.
2. Xác định quan hệ tới bản kê ảnh có được kỳ vọng và được xác nhận hay không.
3. Đối chiếu từng tham chiếu bắt buộc theo chính sách của ca, không chỉ tham chiếu đầu tiên.
4. Phân loại chưa thấy siêu dữ liệu, sai quan hệ, bản đã bị thay thế hoặc hạn chế quyền.
5. Giữ hồ sơ rà soát và người chịu trách nhiệm cho tới khi có bằng chứng phù hợp.

Không chỉ bắt đầu từ danh sách chỉ định đã khớp. Cách ấy có thể làm biến mất một báo cáo đang gắn nhầm hoặc một bản kê chưa được nối vào yêu cầu.

```mermaid
flowchart TD
    A[Chốt phạm vi và mốc đối soát] --> B[Đọc các tập siêu dữ liệu được cấp quyền]
    B --> C[Chiều bản kê ảnh tới báo cáo]
    B --> D[Chiều báo cáo tới bản kê ảnh]
    C --> E[Đối chiếu định danh quan hệ phiên bản]
    D --> E
    E --> F{Đủ căn cứ trong phạm vi?}
    F -- Có --> G[Lưu bằng chứng khớp theo mốc]
    F -- Chưa --> H[Tạo ngoại lệ có chủ việc]
    H --> I[Xác minh tại nguồn có thẩm quyền]
    I --> J[Đính chính hoặc bổ sung bằng chứng được duyệt]
    J --> K[Đọc lại và đối soát phần bị ảnh hưởng]
    K --> F
```

Sơ đồ chỉ mô tả quản trị dữ liệu mô phỏng. Không có bước điều khiển thiết bị hoặc đánh giá nội dung ảnh/báo cáo.

## 8. Chủ việc, quyền sửa và giới hạn dữ liệu

| Vai trò giả lập | Trách nhiệm | Không được làm chỉ nhờ vai trò này |
|---|---|---|
| Điều phối `DP-08` | Tiếp nhận cảnh báo, giữ chủ vụ việc, hẹn rà soát và tổng hợp phản hồi | Duyệt báo cáo, sửa ảnh nguồn hoặc hoàn tiền |
| Quản trị tham chiếu ảnh `IM-08` | Xác minh siêu dữ liệu, quan hệ và phiên bản tại nguồn ảnh | Diễn giải báo cáo hoặc sửa nghĩa vụ tiền |
| Đầu mối báo cáo `RP-08` | Xác nhận trạng thái phát hành và xử lý yêu cầu sửa liên kết theo quyền | Bỏ qua thẩm quyền phát hành hoặc ghi thực thu |
| Quản trị hồ sơ `ID-08` | Xử lý bất đồng định danh theo quy trình riêng | Gộp hồ sơ chỉ từ một cảnh báo giống tên |
| Viện phí `FIN-08` | Đối chiếu chứng từ, trình điều chỉnh và theo dõi thu/hoàn | Đổi trạng thái chuyên môn để khớp tiền |
| Người duyệt/chi hoàn | Duyệt trong hạn mức, xác minh người nhận và giao dịch | Dùng việc đóng ngoại lệ dữ liệu thay chứng từ chi |
| Kiểm soát `AUD-08` | Xem dấu vết được phép và kiểm tra bằng chứng | Tự sửa nguồn để đóng phát hiện |

Quyền cần có hành động, đối tượng, cơ sở/phạm vi, thời hạn và phiên bản phân công. “Xem được danh sách” không mặc nhiên cho phép xuất mọi siêu dữ liệu; ngay mã ca và quan hệ cũng có thể nhạy cảm.

Khi người đối soát không đủ quyền, chuyển yêu cầu xác minh tối thiểu tới đầu mối có quyền trong mô hình; không yêu cầu họ gửi ảnh hoặc nội dung báo cáo qua kênh riêng để vượt giới hạn. Phản hồi có thể chỉ là xác nhận có căn cứ rằng quan hệ/phạm vi hợp lệ, với tham chiếu bằng chứng mà người dùng được phép xem.

Chủ vụ việc không biến mất khi chuyển một tác vụ. `DP-08` vẫn theo dõi cho tới khi đầu mối nhận hợp lệ đúng phạm vi; từng việc con có người xử lý và mốc rà soát riêng. Quá hạn hoặc gửi thông báo thành công không tự đóng ngoại lệ.

## 9. Sửa sai ở đúng nguồn và đọc lại phần bị ảnh hưởng

Cần tách ít nhất ba loại can thiệp:

- **Bổ sung phản ánh:** nguồn đã có dữ liệu hợp lệ nhưng bản chiếu chưa nhận. Ghi nhận lại đúng sự kiện/phiên bản, không tạo một đối tượng nghiệp vụ mới.
- **Đính chính liên kết:** nguồn hoặc ánh xạ địa phương sai; người có quyền xác minh, duyệt và tạo phiên bản/quan hệ mới, giữ bản cũ có giới hạn quyền phù hợp.
- **Thay đổi phạm vi yêu cầu:** có quyết định riêng như hủy hoặc ghi nhận nhập nhầm; xử lý theo vòng đời yêu cầu và kiểm tra tác động tới đầu ra, quyền, viện phí.

Trước mỗi thao tác phải biết phiên bản đã được đối chiếu. Nếu có thay đổi liên quan khi người dùng đang mở màn hình, không tự áp kết luận cũ lên bản mới. Cần đọc lại phần thay đổi và xác nhận lại theo quyền.

Sau sửa, kiểm tra tối thiểu:

1. Định danh và quan hệ hiện hành đã đúng ở nguồn chịu trách nhiệm.
2. Bản chiếu đã phản ánh đúng phiên bản; bản cũ vẫn truy vết được theo quyền.
3. Cả hai chiều đối soát không còn mâu thuẫn trong phạm vi cần đóng.
4. Công việc theo dõi phiên bản, thông báo hoặc quyền còn mở không bị che mất.
5. Số đối tượng và sổ phí không tăng chỉ do nhận lại dữ liệu.

Không dùng thao tác cập nhật màu cảnh báo như một phương án sửa. Một màn hình hết đỏ nhưng nguồn vẫn sai chưa phải kết quả được nghiệm thu.

## 10. Sản phẩm mẫu: ba dòng chưa khớp, ba cách kết luận khác nhau

### 10.1. Dữ kiện đóng của tình huống

Cơ sở giả lập `CS-I08` có hồ sơ `HS-I08`, lượt `LK-I08`, ba yêu cầu A/B/C, mỗi yêu cầu có ca và công việc riêng. Mọi mốc dùng UTC+07:00 trong ngày giả lập D.

Chính sách học tập `OUT-I08/v3` yêu cầu A/B có cả bản kê ảnh được nguồn xác nhận và báo cáo phát hành được liên kết hợp lệ trước khi đóng **phạm vi đối soát cặp đầu ra**. Chính sách không nói rằng đóng đối soát là quyết định an toàn/chuyên môn, và không áp dụng thành quy tắc chung cho mọi dịch vụ. C phải được xác minh phạm vi trước khi kết luận đầu ra còn thiếu.

Các đầu vào chuyên môn chỉ có nhãn xác nhận từ nguồn hợp lệ; bài không mô tả hoạt động tạo ra chúng. Không mở nội dung ảnh hoặc báo cáo.

| Dòng | Dữ liệu được phép quan sát lúc 10:00 | Vấn đề đang thấy | Chủ ban đầu |
|---|---|---|---|
| A: `CD-A/CA-A` | Hoạt động có xác nhận nguồn; `IMG-A/v1` được xác nhận siêu dữ liệu; nguồn báo cáo chỉ xác nhận có nháp `RPT-A/v1`, chưa có bản phát hành trong tập đối chiếu | Có tham chiếu ảnh, chưa đủ báo cáo phát hành | `DP-08`, tác vụ phát hành thuộc `RP-08` theo quyền |
| B: `CD-B/CA-B` | `RPT-B/v1` đã phát hành, tham chiếu `IMG-B/v1`; trung tâm chưa có bằng chứng đối chiếu được tham chiếu ấy | Có báo cáo, chưa đối chiếu được bản kê ảnh ở trung tâm | `DP-08`, tác vụ siêu dữ liệu thuộc `IM-08` |
| C: `CD-C/CA-C` | Một ánh xạ địa phương gắn `RPT-X/v1` vào C, nhưng bộ tham chiếu chủ thể/lượt/yêu cầu không khớp theo nguồn | Sai liên kết, chưa được phép coi báo cáo X là của C | `DP-08`, `RP-08` và `ID-08` phối hợp phần được giao |

Mã `RPT-X` chỉ dùng để chỉ ra xung đột. Người đối soát không nhận nội dung hay thông tin định danh ngoài phạm vi của X. Phần bằng chứng nhạy cảm do vai trò có quyền quản lý.

### 10.2. Trình tự xử lý có bằng chứng

| Mốc | Sự kiện được nguồn có quyền xác nhận | Cập nhật được phép | Điều không được suy ra |
|---|---|---|---|
| 10:00 | Chốt `DS-I08/v1` với các dữ kiện trên | Lưu A/B/C và chủ ngoại lệ riêng | Mọi nguồn đều không có dữ liệu khác |
| 10:05 nguồn, 10:07 trung tâm nhận | `RPT-A/v2` được phát hành hợp lệ, thay nháp v1, liên kết đúng `CD-A/CA-A/IMG-A/v1` | Đối chiếu lại A; `EX-A` đóng phạm vi cặp đầu ra sau đọc lại | v2 đã hiện diện ở ảnh chụp 10:00 hoặc phát sinh dịch vụ mới |
| 10:08 | Bản kê `IMG-B/v1` được phản ánh tại trung tâm, nguồn khai báo đã có từ 09:35 | Lưu giờ nguồn và giờ nhận riêng; chưa tự đóng B chỉ vì có mã | Ảnh đã được người dùng đọc hoặc có quyền mở nội dung |
| 10:10–10:12 | `IM-08` xác minh bộ tham chiếu và phạm vi sử dụng; bản chiếu được đọc lại đúng phiên bản | Đóng `EX-B` lúc 10:12 trong phạm vi dữ liệu | Đóng mọi quyền/thông báo hoặc công nợ của B |
| 10:15 | Người có quyền duyệt đính chính ánh xạ địa phương C theo nguồn xác minh | Tạo ánh xạ mới, không dùng `RPT-X` làm đầu ra của C; giữ lịch sử hạn chế quyền | Xóa báo cáo X ở nguồn hoặc đổi chủ thể cho khớp C |
| 10:16 | Tiếp nhận quyết định hợp lệ xác nhận C nhập nhầm, không có hoạt động thực hiện; yêu cầu hủy được xác nhận theo quy trình ca | Giữ lịch sử C, điều chỉnh phạm vi kỳ vọng đầu ra | Phải tạo ảnh hoặc báo cáo mới để C đủ cặp |
| 10:18 | Đọc lại ánh xạ và phạm vi C, bằng chứng phù hợp | Đóng `EX-C` với kết luận “sai liên kết đã đính chính; C không còn phạm vi đầu ra theo quyết định” | C là một ca đã hoàn thành dịch vụ |
| 10:20–10:22 | Duyệt điều chỉnh tài chính C rồi ghi chứng từ liên kết dòng phí gốc | Giảm nghĩa vụ theo ca; lập phải hoàn NB, giao việc theo dõi | Đã chi tiền chỉ vì đã duyệt |
| 10:30 nguồn, 10:31 trung tâm nhận | Nguồn thanh toán xác nhận hoàn đúng giao dịch/người nhận, đủ số 120.000 | Ghi thực hoàn sau đối soát; cập nhật ảnh chụp tài chính mới | Ảnh chụp 10:25 đã biết kết quả giao dịch |

Bản nháp A/v1 vẫn là lịch sử của báo cáo A, không bị biến thành một báo cáo phát hành độc lập. B được khắc phục bằng phản ánh và xác minh dữ liệu đã có, không tạo thêm ca. C được xử lý bằng đính chính và quyết định phạm vi, không “bổ sung cho đủ” đầu ra không còn phải có.

### 10.3. Biên bản kết luận cần giữ các phạm vi riêng

Ở `DS-I08/v2` chốt 10:25:

| Phạm vi | Kết luận được phép | Bằng chứng | Điều còn mở |
|---|---|---|---|
| A | Cặp đầu ra khớp theo `OUT-I08/v3` | `IMG-A/v1`, `RPT-A/v2`, liên kết và quyền được xác minh, đọc lại 10:07 | Không kết luận tất toán tài khoản |
| B | Cặp đầu ra khớp sau phản ánh dữ liệu | `IMG-B/v1`, `RPT-B/v1`, xác nhận 10:10, đọc lại 10:12 | Không khẳng định người dùng đã đọc nội dung |
| C | Sai liên kết đã được xử lý; yêu cầu nhập nhầm/hủy có lịch sử | Phiên bản ánh xạ mới, quyết định 10:16, đọc lại 10:18 | Việc hoàn NB chưa có bằng chứng thành công tại mốc 10:25 |
| Viện phí | Điều chỉnh đã ghi, còn phải hoàn và công nợ theo bên | Chứng từ 10:22, sổ thu trước đó | Theo dõi chi hoàn và thu BH riêng |

Biên bản sau 10:31 bổ sung kết quả chi hoàn bằng tham chiếu mới; không ghi đè `DS-I08/v1` hoặc giả rằng `DS-I08/v2` đã biết sự kiện tương lai. Báo cáo vận hành cần nói **đã khớp phạm vi dữ liệu**, không nói **toàn bộ dịch vụ và tài chính đã hoàn tất**.

### 10.4. Bộ quy tắc bàn giao dùng được cho ca I08

Đây là sản phẩm BA của tình huống, đi cùng bảng dữ kiện, dòng thời gian và biên bản ở trên. Mỗi quy tắc chỉ ra quyết định, người giữ việc và điều kiện kết thúc; không cần nội dung ảnh/báo cáo để thực hiện phép kiểm hành chính.

| Quy tắc | Điều kiện tại mốc đang kiểm | Quyết định và tác vụ | Điều kiện kết thúc phạm vi | Chủ việc và phần còn theo dõi |
|---|---|---|---|---|
| DT-A | Có `IMG-A/v1`; báo cáo nguồn mới là nháp v1 | Giữ `EX-A` mở, yêu cầu đầu mối phát hành xác minh trạng thái; không biến nháp thành đầu ra đã phát hành | Đã nhận `RPT-A/v2`, kiểm đúng `CD-A/CA-A/IMG-A/v1`, quyền và đọc lại 10:07 | `DP-08` giữ ngoại lệ, `RP-08` nhận phần phát hành; phí A không tăng |
| DT-B | `RPT-B/v1` đã phát hành; trung tâm chưa đối chiếu được `IMG-B/v1` | Giữ `EX-B` là thiếu bằng chứng phản ánh/liên kết, không kết luận mất ảnh; `IM-08` xác minh nguồn và bản chiếu | Đủ tham chiếu, phiên bản, phạm vi sử dụng và đọc lại 10:12; thông báo “đã gửi” không đủ | `DP-08` tổng hợp, `IM-08` xử lý phần được giao; không xác nhận người dùng đã đọc nội dung |
| DT-C | Ánh xạ địa phương dùng `RPT-X/v1` không khớp C | Hạn chế thông tin ngoài phạm vi, đính chính ánh xạ theo quyền, lưu lịch sử; tiếp nhận quyết định nhập nhầm/hủy C | Ánh xạ và phạm vi đã đọc lại 10:18; không yêu cầu tạo đầu ra không còn phải có | `DP-08` phối hợp `RP-08/ID-08` theo phạm vi; `FIN-08` tiếp nhận việc tiền riêng |
| DT-F | Điều chỉnh C đã ghi nhưng hoàn mới được duyệt | Tại 10:25, lưu nghĩa vụ ròng 1.300.000, tiền theo sổ 840.000, phải thu BH 580.000, phải hoàn NB 120.000 | Chỉ ghi thực hoàn khi nguồn xác nhận đúng giao dịch/người nhận; sau đối soát 10:31 tiền ròng 720.000 | `FIN-08` theo dõi phải thu BH 580.000 kể cả sau hoàn; người có quyền chi hoàn giữ phần chi |

**Bốn lựa chọn thiết kế và lý do:**

1. **Đối soát hai chiều theo kỳ vọng đã duyệt:** phía bản kê phát hiện A chưa đủ báo cáo; phía báo cáo phát hiện tham chiếu B chưa được đối chiếu và X không được ghép vào C. Nếu chỉ quét một danh sách đã nối thành công, các quan hệ mồ côi bị bỏ lọt.
2. **Giữ phiên bản nguồn và các mốc riêng:** v2 của A đến sau mốc 10:00 nên tạo căn cứ cho lần đối soát sau, không sửa lịch sử; giờ nhận không thay thế thứ tự phiên bản được nguồn xác nhận.
3. **Tách người giữ ngoại lệ với người có quyền sửa:** điều phối chịu trách nhiệm theo dõi nhưng không tự phát hành báo cáo, sửa chủ thể hoặc mở nội dung ngoài quyền. Tác vụ chỉ được bàn giao khi người nhận chấp nhận phạm vi và có bằng chứng nhận việc.
4. **Đóng theo phạm vi, không đóng mọi sổ cùng lúc:** dữ liệu A/B khớp, C được giải quyết bằng quyết định phạm vi; việc hoàn và thu BH vẫn có trạng thái riêng. Nhờ vậy số phiên bản/thông điệp không trở thành số dịch vụ hoặc phí mới.

### 10.5. Bộ kiểm chứng Given–When–Then cho sản phẩm mẫu

| Mã | Given — Dữ kiện ban đầu | When — Sự kiện kiểm | Then — Kết quả phải quan sát được |
|---|---|---|---|
| GWT-1 | `DS-I08/v1` đã chốt 10:00, A mới có nháp v1 | V2 phát hành 10:05, trung tâm nhận và đọc lại đúng quan hệ 10:07 | Lần đối soát sau ghi A khớp với v2; ảnh chụp 10:00 không đổi, không sinh phí mới |
| GWT-2 | B có báo cáo hợp lệ nhưng chưa đối chiếu được bản kê tại trung tâm | Nhận thông báo đã gửi, sau đó nhận bản chiếu và xác minh/đọc lại 10:12 | Thông báo đơn lẻ không đóng B; bằng chứng đủ mới đóng phạm vi dữ liệu, không mở rộng quyền nội dung |
| GWT-3 | C đang sai liên kết với X | Quyết định đính chính và nhập nhầm/hủy được chấp nhận, đọc lại 10:18 | C không còn dùng X; lịch sử còn theo quyền; không tạo ảnh/báo cáo giả, không nói C đã hoàn thành dịch vụ |
| GWT-4 | Điều chỉnh đã ghi, tại 10:25 chưa có xác nhận hoàn | Xuất biên bản tại mốc chốt | Giữ 1.300.000 = 840.000 + 580.000 − 120.000; ghi rõ phải hoàn, không ghi giao dịch tương lai |
| GWT-5 | `HOAN-C` đã được xác nhận/đối soát 10:31 | Cùng xác nhận được gửi lại | Chỉ một thực hoàn 120.000; 1.300.000 = 720.000 + 580.000; công nợ BH không bị đóng nhầm |

**Nhánh biên của DT-B:** nếu quyền xác nhận bị thu hồi hoặc nguồn phát hành bản mới ngay trước lúc chốt, người xử lý giữ bằng chứng lần kiểm cũ, đánh dấu kết luận chưa được xác nhận tại mốc mới và giao người có quyền xác minh phần bị ảnh hưởng. Không dùng tài khoản người khác, không lấy nội dung thật để lấp khoảng quan sát, không tự đóng chỉ vì lần xem trước từng khớp. Lần đối soát mới có mã/mốc riêng và không ghi đè biên bản đã phát hành.

## 11. Đối soát tài chính: thiếu cặp dữ liệu không tự quyết định khoản phải trả

### 11.1. Sổ trước xử lý

Mọi giá và phân bổ là giả định học tập. A/B có bằng chứng hoạt động hợp lệ được nguồn có thẩm quyền cung cấp; C có phí tạm ghi rồi được xác nhận nhập nhầm, hủy toàn bộ trước hoạt động theo quyết định riêng. Không có phí hủy, giảm giá khác, thuế hoặc khoản ngoài phạm vi.

| Dòng | Phí ban đầu | NB chịu | BH chịu | NB thực nộp | BH thực nộp |
|---|---:|---:|---:|---:|---:|
| A | 800.000 | 320.000 | 480.000 | 320.000 | 200.000 |
| B | 500.000 | 200.000 | 300.000 | 200.000 | 0 |
| C | 300.000 | 120.000 | 180.000 | 120.000 | 0 |
| **Tổng** | **1.600.000** | **640.000** | **960.000** | **640.000** | **200.000** |

BH giả lập đã xác nhận trách nhiệm theo quyết định của ca; số thực nhận vẫn chỉ 200.000. Không dùng xác nhận quyền lợi dự kiến như chứng từ đã trả tiền.

### 11.2. Sau điều chỉnh C, trước xác nhận hoàn

`DC-C` ghi giảm 300.000 tham chiếu phí gốc: NB giảm 120.000, BH giảm 180.000. Giữ cả phí gốc và điều chỉnh; không xóa dòng C hoặc viết lại phiếu thu 640.000 thành 520.000.

| Bên | Nghĩa vụ hiện hành | Đã nhận | Đã hoàn có xác nhận | Tiền ròng theo sổ | Phải thu | Phải hoàn |
|---|---:|---:|---:|---:|---:|---:|
| NB | 520.000 | 640.000 | 0 | 640.000 | 0 | 120.000 |
| BH | 780.000 | 200.000 | 0 | 200.000 | 580.000 | 0 |
| **Tổng tại 10:25** | **1.300.000** | **840.000** | **0** | **840.000** | **580.000** | **120.000** |

Đối chiếu: **1.300.000 = 840.000 + 580.000 − 120.000**.

Khoản 180.000 của C thuộc nghĩa vụ BH chưa thu cần giảm, không phải tiền hoàn cho BH. Khoản hoàn NB phải gắn người có quyền nhận theo chứng từ và phê duyệt; không tự trả cho bất kỳ ai cầm cùng mã hồ sơ.

### 11.3. Sau xác nhận hoàn thành công

Khi `HOAN-C` được xác nhận và đối soát lúc 10:31, ghi thực hoàn 120.000. Tiền NB ròng = 640.000 − 120.000 = 520.000. Tổng tiền ròng = 520.000 + 200.000 = 720.000.

**1.300.000 = 720.000 + 580.000**; công nợ BH vẫn mở và có người theo dõi. Hoàn tiền không tạo lần giảm phí thứ hai. Nhận lại xác nhận `HOAN-C` không chi hoặc trừ tiền lần nữa.

A/v2 được phát hành và B được phản ánh bản kê không sinh thêm phí A/B. Nếu có đề xuất phí do thông điệp lặp, phải xác minh theo sự kiện nguồn; đề xuất chưa ghi sổ chỉ cần bị giữ/từ chối có căn cứ, không lập khoản giảm như thể phí đã được ghi.

Nếu kết quả chi hoàn chưa rõ, báo **số đang ghi sổ và nghĩa vụ còn theo dõi**. Không khẳng định chắc chắn tiền chưa rời nguồn chi, không trừ tiền trước bằng chứng, không tạo mã lệnh khác để vượt việc đang đối soát.

## 12. Ngoại lệ phiên bản, gửi lặp và quyền thay đổi

| Ngoại lệ | Cách giữ đúng dữ liệu và trách nhiệm | Bằng chứng trước khi kết thúc |
|---|---|---|
| `RPT-A/v1` đến sau v2 | Giữ lịch sử, không hạ bản hiện hành về v1 | Chuỗi nguồn xác nhận v2 thay v1 và bản chiếu đúng |
| Cùng mã thông điệp, khác bộ tham chiếu | Mở xung đột nội dung, không ghi đè hay cộng đối tượng | Kết luận nguồn có quyền, phiên bản thông điệp và quyết định xử lý |
| Phản hồi xác minh chỉ nói “đã gửi ảnh” | Giữ ngoại lệ; gửi chưa chứng minh đúng quan hệ hoặc đã áp dụng | Xác nhận đúng mã/phạm vi/phiên bản và đọc lại |
| Nguồn báo cáo phát hành v3 trong lúc đang chốt v2 | Giữ mốc chốt; xác định phần ảnh hưởng và lập lần đối chiếu mới | Biên bản cũ còn nguyên, bản mới có bằng chứng phù hợp |
| Quyền bị thu hồi sau khi mở danh sách | Kiểm quyền lại khi xác nhận/xuất, không dùng màn hình cũ vượt quyền | Từ chối phù hợp và bàn giao đầu mối được phép |
| Bản kê có nhưng quyền quan sát nguồn chưa đủ | Đánh dấu giới hạn quan sát, không kết luận đối tượng không có | Vai trò được phép xác minh tối thiểu và phản hồi có phạm vi |
| Một báo cáo liên quan nhiều nhóm ảnh | Kiểm từng quan hệ bắt buộc trong phạm vi đã duyệt | Ma trận quan hệ hiện hành, không đóng theo tham chiếu đầu tiên |
| C có quyết định nhập nhầm nhưng viện phí chưa nhận việc | Đóng đúng ngoại lệ dữ liệu nếu đủ; viện phí vẫn có chủ và hàng đợi | ACK nhận việc tài chính, chứng từ và trạng thái theo dõi riêng |
| Đã chi hoàn rồi nguồn đính chính quyết định | Không xóa giao dịch hoặc tự thu lại tiền | Hồ sơ rà soát mới, quyền xử lý và chứng từ được duyệt |

Một ngoại lệ có thể tách thành nhiều việc con, nhưng cần một đầu mối tổng hợp biết việc nào đã được nhận và việc nào còn vô chủ. Không dùng số thông báo đã gửi để thay cho bằng chứng chuyển trách nhiệm.

## 13. Nhật ký và báo cáo phải giải thích được kết luận

Ba lớp bằng chứng cần liên hệ nhưng không đồng nhất:

1. **Dấu vết nghiệp vụ:** phát hiện gì, ai nhận, quyết định nào, đóng phạm vi nào.
2. **Nguồn gốc dữ liệu:** nguồn tạo/cập nhật, phiên bản trước/sau và quan hệ thay thế.
3. **Nhật ký truy cập:** ai xem/xuất/sửa theo quyền nào, thành công hay bị từ chối.

Một dòng nhật ký giả lập có thể được trình bày ở mức nghiệp vụ:

```text
Ngoại lệ: EX-C
Đợt đối soát: DS-I08/v2, chốt 10:25 ngày D, UTC+07:00
Phạm vi: liên kết địa phương của CD-C/CA-C
Nguồn căn cứ: quyết định đính chính và xác nhận phạm vi 10:16
Người duyệt: vai trò được phân công, quyền còn hiệu lực tại lúc lưu
Thay đổi: quan hệ hiện hành không dùng RPT-X cho C
Lịch sử: bản liên kết trước giữ lại với quyền tra cứu hạn chế
Đọc lại: 10:18, đúng phiên bản và phạm vi
Kết luận: đóng EX-C về dữ liệu; việc hoàn thuộc FIN-08 còn mở ở mốc chốt
```

Không ghi nội dung ảnh/báo cáo vào nhật ký điều phối chỉ vì có trường ghi chú. Khi chia sẻ báo cáo ngoại lệ, cần kiểm cả siêu dữ liệu, lịch sử cũ và liên kết đi kèm, không chỉ phần chữ đang hiển thị.

Chỉ số nên có mẫu số và mốc:

- Số phạm vi đầu ra đã được kiểm so với tổng phạm vi đủ điều kiện kiểm.
- Số ngoại lệ theo nguyên nhân chính: sai liên kết, thiếu phát hành, thiếu phản ánh, giới hạn quan sát, chưa đủ căn cứ.
- Số ngoại lệ có chủ/hạn và số quá hạn hành chính chưa có phản hồi.
- Số ngoại lệ đóng có đủ bằng chứng đọc lại.
- Số trường hợp tài chính còn mở sau khi dữ liệu đã khớp.

Trong ca lúc 10:00 có ba dòng cần rà soát, nhưng kết thúc không phải “ba ca hoàn thành dịch vụ”: A/B khớp cặp đầu ra; C được giải quyết bằng đính chính và thay đổi phạm vi hợp lệ. Không đổi mẫu số để làm tăng tỷ lệ hoàn thành hoặc dùng việc C hủy để xóa phát hiện ban đầu.

## 14. Tiêu chí nghiệm thu gợi ý

| Mã | Dữ kiện và thao tác kiểm chứng | Kết quả mong đợi |
|---|---|---|
| AC-01 | Có `IMG-A/v1`, chỉ có nháp A/v1 lúc 10:00 | A được ghi thiếu bằng chứng báo cáo phát hành; có chủ và nguồn xác minh |
| AC-02 | A/v2 được phát hành và trung tâm nhận 10:07 | Đợt mới nhận v2 đúng liên kết; đợt 10:00 vẫn giữ kết luận cũ |
| AC-03 | B có báo cáo, trung tâm chưa có bản kê | Ghi chưa đối chiếu được, không khẳng định ảnh không tồn tại |
| AC-04 | Chỉ có thông báo “đã gửi IMG-B” | Không đóng B cho tới khi có xác nhận quan hệ và đọc lại trong quyền |
| AC-05 | Vai trò chỉ xem danh sách không được mở nội dung | Không phát sinh yêu cầu vượt quyền; kết luận nêu giới hạn quan sát và đầu mối xác minh |
| AC-06 | RPT-X đang gắn C nhưng bộ tham chiếu nguồn khác | Không ghép theo tên; mở sai liên kết và hạn chế phát tán dữ liệu ngoài phạm vi |
| AC-07 | Đính chính C được duyệt và đọc lại | Quan hệ mới đúng; lịch sử cũ còn truy được theo quyền; không xóa X ở nguồn |
| AC-08 | C có quyết định nhập nhầm/hủy hợp lệ trước hoạt động | Không tạo đầu ra giả cho C; đóng đúng phạm vi với lý do và quyết định |
| AC-09 | C mới duyệt hoàn, chưa có giao dịch thành công | Tại 10:25: tiền theo sổ 840.000, phải thu 580.000, phải hoàn 120.000 |
| AC-10 | Hoàn C thành công và cùng phản hồi nhận hai lần | Chỉ ghi một lần 120.000; tiền ròng 720.000, phải thu 580.000 |
| AC-11 | V1 cũ đến sau bản hiện hành | Giữ lịch sử nhưng không hạ phiên bản hoặc sinh phí |
| AC-12 | Một dòng phí nối nhiều thông điệp/phiên bản | Phí ròng ca vẫn 1.300.000, không nhân theo số dòng truyền |
| AC-13 | Nguồn không phản hồi trong lần chạy | Giữ điều đã biết, nêu điều chưa xác minh và người theo dõi; không suy ra không có dữ liệu |
| AC-14 | Đóng ngoại lệ dữ liệu trong khi BH còn phải thu | Báo dữ liệu khớp đúng phạm vi, tài chính chưa tất toán, công nợ có chủ |

Các phép kiểm dùng bản ghi giả lập và bằng chứng mô phỏng. Không cần truy cập nội dung ảnh, thực hiện ca mới hay liên hệ đối tác thật để hoàn thành bài học.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa mô hình |
|---|---|---|
| Tìm không thấy trên màn hình là kết luận không tồn tại | Tạo việc hoặc báo cáo trùng, bỏ qua lỗi quyền/đồng bộ | Nêu tập nguồn, mốc và khả năng quan sát; phân biệt chưa thấy với xác nhận không có |
| Lấy bản nháp thay báo cáo phát hành | Phân phối đầu ra chưa đúng thẩm quyền | Lưu riêng trạng thái nguồn và phạm vi phát hành |
| Ghép theo tên, ngày hoặc phần gần giống của mã | Gắn nhầm hồ sơ/lượt và phát tán sai dữ liệu | Kiểm không gian mã, quan hệ và ánh xạ được duyệt |
| Bắt mọi ca có đúng một ảnh/một báo cáo | Báo sai các quan hệ nhiều–nhiều hoặc ca ngoài phạm vi | Chốt kỳ vọng đầu ra theo loại yêu cầu và quyết định có thẩm quyền |
| Chỉ đối chiếu từ phía chỉ định đã khớp | Không thấy báo cáo/bản kê mồ côi | Đối soát hai chiều và giữ nhóm thiếu ánh xạ |
| Sửa bản chiếu nhưng không sửa quan hệ nguồn sai | Cảnh báo xuất hiện lại hoặc nguồn khác vẫn sai | Chỉ rõ người sửa, nơi sửa, phiên bản và đọc lại phần ảnh hưởng |
| Nhận bản cũ sau bản mới thì cập nhật theo giờ đến | Bản hiện hành bị thay lùi | Dùng phiên bản/căn cứ nguồn và lưu giờ nhận riêng |
| Gửi lại làm tăng số ca, số báo cáo hoặc phí | Nhân đôi nghĩa vụ và khó truy nguyên | Tách đối tượng, phiên bản, thông điệp, lần nhận và sự kiện tính phí |
| Đóng ngoại lệ là công bố đã thanh toán đủ | Che khoản phải thu hoặc phải hoàn | Tách điều kiện đóng dữ liệu, thu tiền và hoàn tiền |
| Đổi/xóa hồ sơ gốc cho dễ khớp | Mất lịch sử và làm sai liên kết tiền | Dùng quyết định ánh xạ/đính chính có quyền; giữ bản cũ và chứng từ |

## Bài thực hành

Các bài dưới đây độc lập với ca I08 và với nhau. Không cộng tiền hay số đối tượng giữa các bài.

### Bài A — Có nháp nhưng chưa có bản phát hành

`CD-EX-A` thuộc `HS-EX-A/LK-EX-A`, có `IMG-EX-A/v1` đã được nguồn xác nhận. Tại mốc 11:00, nguồn báo cáo chỉ xác nhận có `RPT-EX-A/v1` trạng thái nháp. Lúc 11:05 phát hành v2, trung tâm nhận 11:09. Chính sách giả lập yêu cầu bản kê và báo cáo phát hành, liên kết đúng ca; điều phối có quyền xem siêu dữ liệu, không đọc nội dung.

Hãy lập hai dòng kết luận tại 11:00 và 11:10; nêu chủ việc, bằng chứng và điều không được suy ra. Viết một tiêu chí kiểm chứng bản v1 đến muộn sau v2.

### Bài B — Báo cáo có mã ảnh nhưng chưa đủ khả năng quan sát

`RPT-EX-B/v1` đã phát hành và tham chiếu `IMG-EX-B/v3`. Trung tâm chỉ giữ siêu dữ liệu v2, không biết v3 đã được áp dụng chưa. Nguồn ảnh tạm không phản hồi; nhân viên đề nghị dùng tài khoản của người khác để tải nội dung rồi đánh dấu đã khớp. Điều phối có quyền lập ngoại lệ, đầu mối `IM-B` có quyền xác minh siêu dữ liệu nguồn khi dịch vụ phục hồi.

Hãy phân loại vấn đề, đề xuất bản ghi ngoại lệ tối thiểu, xác định người giữ việc trong lúc chờ và nêu bằng chứng cần có trước khi đóng. Giải thích vì sao không thể ghi “ảnh không tồn tại”.

### Bài C — Giảm nghĩa vụ không phải hoàn toàn bộ

Ca riêng có phí A 500.000 và B 250.000. A hợp lệ; B được quyết định hủy toàn bộ trước hoạt động, không phí hủy. Mỗi dòng NB chịu 40%, BH giả lập chịu 60%, trách nhiệm đã được xác nhận. NB đã nộp 300.000; BH đã trả 100.000 cho A. Chưa có giao dịch hoàn, chưa có khoản khác.

Hãy tính nghĩa vụ sau hủy, phải thu từng bên, phải hoàn và tiền theo sổ trước hoàn. Tính lại sau khi hoàn đủ thành công. Nêu vì sao không hoàn 250.000 hoặc trả lại tiền BH chỉ từ quyết định hủy B.

### Bài D — Một ảnh chụp không được biết trước tương lai

Trong ca riêng, `DS-Z/v1` chốt 14:00 với một báo cáo tham chiếu sai ca, có chủ ngoại lệ. Nguồn đính chính lúc 14:05, trung tâm nhận 14:08, người có quyền đọc lại đúng liên kết 14:10. Giao dịch hoàn liên quan mới được duyệt 14:12, xác nhận thành công 14:20. Việc đính chính không tạo hoạt động dịch vụ mới.

Thiết kế ba dòng kết luận tại 14:00, 14:15 và 14:25; ghi phạm vi dữ liệu và tài chính riêng. Nêu ít nhất sáu trường truy vết cùng hai điều kiện ngăn việc đính chính làm tăng phí hoặc xóa lịch sử.

<details>
<summary>Đáp án gợi ý cho Bài A–D</summary>

**Bài A:** 11:00 chưa có bằng chứng bản phát hành; điều phối giữ ngoại lệ và giao người có quyền phát hành xác minh tại nguồn, không tự phát hành thay. 11:10 có thể đối chiếu v2 sau kiểm đúng quan hệ/quyền; v1 vẫn là lịch sử, không tạo thêm một dịch vụ. Không ghi v2 vào ảnh chụp 11:00. Tiêu chí bản cũ cần kiểm rằng nhận lại v1 chỉ thêm dấu vết, bản hiện hành vẫn v2 và số dòng phí không đổi.

**Bài B:** Đây là thiếu bằng chứng phiên bản/khả năng quan sát, không phải kết luận mất ảnh. Ghi mã ngoại lệ, yêu cầu/ca, RPT/v1, tham chiếu IMG/v3, bản đang quan sát v2, mốc kiểm, nguồn đang thiếu, chủ và hạn rà soát. Điều phối giữ việc khi chờ nguồn, chỉ bàn giao phần xác minh khi `IM-B` xác nhận nhận việc đúng phạm vi; không bỏ trống người tổng hợp. Không dùng tài khoản người khác. Khi nguồn phục hồi, `IM-B` xác minh đúng v3, quan hệ và phạm vi được cấp quyền; sau đó đọc lại bản chiếu cần thiết. Không buộc người đối soát xem nội dung để chứng minh một quan hệ siêu dữ liệu.

**Bài C:** Phí ròng còn 500.000, NB chịu 200.000, BH chịu 300.000. NB đã nộp 300.000 nên phải hoàn 100.000; BH đã trả 100.000 nên còn phải thu 200.000. Trước hoàn: tiền theo sổ 400.000, phải thu 200.000, phải hoàn 100.000; `500.000 = 400.000 + 200.000 − 100.000`. Sau hoàn: tiền ròng 300.000, phải thu 200.000; `500.000 = 300.000 + 200.000`. Phần BH của B là 150.000 chưa thu cần giảm nghĩa vụ, không phải chi hoàn. Tổng giá trị hủy không bằng tiền NB đã nộp cho dòng ấy.

**Bài D:** 14:00 giữ lệch liên kết và chủ việc; 14:15 dữ liệu đã đọc lại đúng nhưng hoàn mới duyệt, chưa báo đã chi; 14:25 có thể ghi xác nhận giao dịch thành công theo bằng chứng, không sửa ảnh chụp cũ. Trường truy vết gồm mã đợt, mốc/trích xuất, hệ thống nguồn, mã đối tượng/phiên bản, bộ tham chiếu, quyết định, người thao tác/quyền, đọc lại và chứng từ liên quan. Một bản đính chính phải giữ quan hệ thay thế; khóa sự kiện tính phí độc lập với số phiên bản và lần truyền.

</details>

## 15. Những câu hỏi cần chốt với cơ sở

Khi làm rõ yêu cầu với cơ sở, cần chốt tiếp:

1. Phạm vi nào thực sự yêu cầu cả bản kê ảnh và báo cáo, ai xác nhận kỳ vọng ấy?
2. Nguồn nào có quyền xác nhận trạng thái, quan hệ và khả năng sử dụng theo phạm vi?
3. Bản chiếu nào đầy đủ, bản nào chỉ là tập thay đổi hoặc bị lọc quyền?
4. Nhận dữ liệu khác với phát hành cho người dùng ở những điểm nào?
5. Ngoại lệ được đóng bằng sự kiện nào và ai nhận phần việc tài chính còn mở?
6. Mỗi chỉ số có giữ nguyên mẫu số, mốc và nhóm bị loại có lý do hay không?

## Câu hỏi tự kiểm tra

1. Vì sao “không thấy ở trung tâm” không đủ để kết luận “nguồn không có”, ngay cả khi người xem có quyền mở danh sách?
2. Một báo cáo có ba quan hệ bản kê bắt buộc nhưng chỉ hai quan hệ đã được xác minh. Có thể đóng phạm vi cặp đầu ra chỉ vì mã báo cáo hợp lệ không? Vì sao?
3. Nguồn phát hành v3 trong lúc đang xác nhận biên bản dựa trên v2. Cần giữ và kiểm lại những gì để không sửa lịch sử?
4. Sau khi ngoại lệ dữ liệu được đóng, ai chịu trách nhiệm khi phần phải thu hoặc phải hoàn chưa kết thúc? Một thông báo đã gửi đã đủ để chuyển trách nhiệm chưa?
5. Nhật ký truy cập thành công có thay thế bằng chứng phát hành báo cáo và bằng chứng tiền đã hoàn không? Nêu ranh giới của nhật ký này.
6. Vì sao tăng số thông điệp nhận hoặc số phiên bản báo cáo không làm tăng số dịch vụ tính phí? Nêu phép kiểm chống nhân tiền khi tổng hợp.

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. **Danh sách là một phạm vi quan sát, không phải toàn bộ nguồn.** Nó có thể bị lọc quyền, cập nhật chậm hoặc thiếu phiên bản. Phải ghi rõ tập nguồn, mốc, quyền và phần chưa xác minh; người có quyền xác minh tối thiểu tại nguồn mới bổ sung được căn cứ.
2. **Chưa thể đóng toàn phạm vi ba quan hệ.** Mã báo cáo hợp lệ chỉ chứng minh một đối tượng; cần kiểm đủ từng quan hệ bắt buộc theo kỳ vọng được duyệt. Có thể ghi hai quan hệ đã khớp và một quan hệ còn ngoại lệ có chủ, thay vì làm mất phần chưa đủ bằng chứng.
3. **Giữ biên bản/mốc và bằng chứng v2 nguyên vẹn, rồi xác minh thẩm quyền, quan hệ thay thế và phần bị ảnh hưởng của v3.** Tạo lần đối soát hoặc phiên bản kết luận mới, kiểm quyền tại lúc lưu và đọc lại; không đưa sự kiện v3 vào ảnh chụp trước khi nó đến.
4. **Chủ tài chính/người chi hoàn được phân công vẫn giữ phần việc tiền, điều phối vẫn bảo đảm không có việc vô chủ.** Chuyển trách nhiệm cần người nhận chấp nhận rõ đối tượng, phạm vi và hạn theo dõi; thông báo đã gửi không chứng minh việc đã được tiếp nhận.
5. **Không.** Nhật ký truy cập cho biết sự kiện truy cập và kết quả theo quyền, không chứng minh trạng thái phát hành, liên kết đã đúng hoặc giao dịch thanh toán đã thành công. Các kết luận đó cần bằng chứng từ nguồn tương ứng và đọc lại/đối soát riêng.
6. **Thông điệp và phiên bản là dấu vết của đối tượng, không phải hoạt động dịch vụ mới.** Tổng hợp theo sự kiện tính phí/dòng phí duy nhất, tách lịch sử nhận và đối soát gốc–điều chỉnh–thu–hoàn. Với I08, nhận lại v1/v2 hoặc `HOAN-C` không làm đổi phí ròng 1.300.000 và không ghi thêm thực hoàn.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ kỳ vọng đầu ra theo loại yêu cầu và quyết định có thẩm quyền; không áp quy tắc một ảnh–một báo cáo cho mọi ca.
- [ ] Kiểm cả chiều bản kê tới báo cáo và chiều báo cáo tới từng tham chiếu bắt buộc, kể cả đối tượng chưa có ánh xạ.
- [ ] Phân biệt thiếu phát hành, thiếu phản ánh, sai liên kết, thiếu phiên bản và thiếu quyền; kết luận không vượt tập bằng chứng.
- [ ] Dùng khóa nguồn–chủ thể–lượt–yêu cầu–ca cùng quan hệ được duyệt; không ghép bằng tên/ngày gần giống.
- [ ] Mỗi kết luận có mã đợt, mốc chốt, phiên bản, giờ nguồn/nhận/đọc lại; không chứa bằng chứng tương lai.
- [ ] Mỗi ngoại lệ có người giữ việc, người có quyền sửa, hạn rà soát và bằng chứng người nhận đã chấp nhận phạm vi.
- [ ] Kiểm lại quyền tại lúc xem, xác nhận và chia sẻ; không đưa nội dung ảnh/báo cáo hoặc liên kết vượt quyền vào nhật ký điều phối.
- [ ] Sửa quan hệ tại nơi có thẩm quyền, giữ lịch sử/tham chiếu thay thế và đọc lại phần bị ảnh hưởng trước khi đóng.
- [ ] Ca C được xử lý theo quyết định nhập nhầm/hủy trước hoạt động, không tạo đầu ra giả hoặc công bố hoàn thành dịch vụ.
- [ ] Tại 10:25 đối chiếu đúng 1.300.000 = 840.000 + 580.000 − 120.000; tách phải thu BH với phải hoàn NB.
- [ ] Sau xác nhận hoàn 10:31 chỉ ghi một lần 120.000, kiểm 1.300.000 = 720.000 + 580.000 và giữ chủ công nợ BH.
- [ ] Kiểm bản cũ đến muộn, gửi lặp, nguồn không phản hồi và đổi quyền; kết quả không hạ phiên bản, nhân phí hoặc xóa biên bản cũ.

## Tài liệu tham khảo

Các nguồn dưới đây đã được mở đối chiếu; chỉ dùng để tham khảo mô hình bản ghi, quan hệ và dấu vết. Quy trình, phân quyền, giá và điều kiện đóng trong bài là giả lập, không được quy thành yêu cầu bắt buộc của FHIR hay chính sách pháp lý thực tế.

1. [HL7 FHIR R4 — ImagingStudy](https://hl7.org/fhir/R4/imagingstudy.html): tham khảo đối tượng mô tả một study và các tham chiếu liên quan; tài nguyên không đồng nhất với toàn bộ nội dung ảnh được lưu ở hệ thống khác. Bài chỉ dùng ý nghĩa ranh giới dữ liệu, không chỉ dẫn lấy ảnh hoặc vận hành thiết bị.
2. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): tham khảo bản ghi báo cáo, các tham chiếu tới yêu cầu và thông tin liên quan; không suy từ tài nguyên này rằng mọi báo cáo phải có đúng một nhóm ảnh.
3. [HL7 FHIR R4 — ServiceRequest](https://hl7.org/fhir/R4/servicerequest.html): tham khảo sự phân biệt giữa yêu cầu dịch vụ với hoạt động/đầu ra, giúp tránh dùng trạng thái một đối tượng thay cho toàn chuỗi.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tham khảo nguồn gốc, hoạt động và chủ thể liên quan tới việc tạo hoặc thay đổi phiên bản dữ liệu; không thay thế phê duyệt nghiệp vụ.
5. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tham khảo bản ghi sự kiện phục vụ kiểm toán và truy cập; nhật ký không tự chứng minh báo cáo đã phát hành, liên kết đã đúng hay tiền đã được chi.
