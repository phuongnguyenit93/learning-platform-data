# Mẫu biểu theo phiên bản và người chịu trách nhiệm xác nhận nội dung

> **Trọng tâm bài học:** Kiểm soát đồng thời phiên bản mẫu, danh mục nguồn và người xác nhận của từng gói cung cấp hồ sơ. **Nguyên tắc cốt lõi:** Xác nhận chỉ có giá trị đối với đúng nội dung đã xem trong phạm vi được giao; đổi nguồn hoặc mẫu phải được đánh giá lại trước khi chốt, còn quyền giao cho người nhận là một quyết định riêng.

## Mục tiêu học tập

- Phân biệt được tám đối tượng từ họ mẫu đến lần giao và năm thực thể vận hành có thể xuất hiện trong phạm vi yêu cầu.
- Lập được bảng trách nhiệm tách người duyệt mẫu, người xác nhận nội dung và người cho phép giao trên một gói cụ thể.
- Xác định đúng phiên bản mẫu tại mốc chốt và quyết định tạo lần sửa mới khi nguồn hoặc mẫu thay đổi.
- Hoàn thiện được hồ sơ kiểm soát hành chính truy ngược từ lần giao tới bản bất biến, danh mục nguồn và từng xác nhận.
- Kiểm chứng được trường hợp đổi người nhận, giao lại và đối chiếu số tiền người bệnh đã nộp với khoản bảo hiểm còn phải trả mà không mở rộng quyền xem hồ sơ.

Trong quy trình cung cấp hồ sơ, một tệp mang tên “mẫu mới nhất” chưa đủ để chứng minh bản được giao đã dùng đúng biểu mẫu, lấy đúng dữ liệu và được đúng người xác nhận. Cơ sở y tế cần tái dựng được: **mẫu phiên bản nào, nguồn phiên bản nào, ai xác nhận phần nào, và bản cụ thể nào đã được phép giao cho người nhận nào**.

Bài học tập trung vào các quyết định nghiệp vụ đó trong `BUSINESS_DOMAIN_HEALTHCARE`, không lặp lại kỹ thuật BA nền tảng. Mọi mã, thời điểm, vai trò, mức phí và chính sách trong ví dụ đều giả lập. Nội dung chuyên môn y tế được coi là dữ liệu đóng, chỉ tham chiếu bằng mã và phiên bản; người xử lý cung cấp hồ sơ không diễn giải hay sửa nội dung này. Bài không hướng dẫn chẩn đoán, điều trị hoặc xác định quyền cung cấp hồ sơ theo pháp luật. Chính sách thực tế cần được cơ sở xác nhận với bộ phận có thẩm quyền trước khi cấu hình.

## 1. Tách mẫu biểu, dữ liệu nguồn và bản đã giao

Một yêu cầu cung cấp hồ sơ có thể tạo nhiều bản nháp, nhưng chỉ một số bản được xác nhận và phát hành. Cần phân biệt các đối tượng sau:

| Đối tượng | Ví dụ giả lập | Ý nghĩa nghiệp vụ |
|---|---|---|
| Họ mẫu biểu | `TPL-CCHS` | Nhóm mẫu phục vụ cùng mục đích cung cấp hồ sơ |
| Phiên bản mẫu | `TPL-CCHS/2.2` | Tập trường, nhãn, bố cục, quy tắc đưa dữ liệu và vị trí xác nhận đã được quản trị |
| Yêu cầu cung cấp | `REQ-078` | Mục đích, phạm vi được xét duyệt, người yêu cầu, người nhận dự kiến và kênh giao |
| Bản nguồn cụ thể | `RES-201/v2` | Phiên bản tài liệu nguồn được chọn; nội dung trong bài là dữ liệu đóng |
| Bản nháp gói cung cấp | `PKG-078/r3` | Kết quả ghép mẫu với một danh mục nguồn xác định; còn chịu kiểm soát sửa đổi |
| Xác nhận nội dung | `CONF-078-03` | Bằng chứng người có trách nhiệm đã xác nhận đúng bản và đúng phạm vi |
| Bản phát hành bất biến | `ISS-078/1` | Tệp đã chốt cùng danh mục nguồn, mẫu và dấu vết xác nhận |
| Lần giao | `DEL-078-01` | Bản nào được giao, cho ai, bằng kênh nào và kết quả giao |

Đổi phiên bản mẫu không tự đổi nội dung tài liệu nguồn. Nguồn có bản điều chỉnh cũng không tự thay thế tệp đã giao. Bản đã giao phải tiếp tục tái dựng được dù hệ thống nguồn hoặc thư viện mẫu thay đổi sau đó.

Cũng cần giữ ranh giới giữa các thực thể vận hành:

- **Hồ sơ người bệnh** xác định chủ thể và các liên kết định danh. Một hồ sơ không đồng nghĩa với một lượt khám.
- **Lịch hẹn** là kế hoạch phục vụ. Hai lịch hẹn trùng không chứng minh có hai lượt khám hay hai bộ kết quả.
- **Lượt khám** là ngữ cảnh phục vụ thực tế, được dùng để xác định phạm vi yêu cầu khi phù hợp.
- **Chỉ định dịch vụ** là yêu cầu thực hiện dịch vụ. Một chỉ định đã hủy không được trình bày như một dịch vụ đã hoàn tất.
- **Kết quả** là tài liệu có vòng đời, người chịu trách nhiệm và phiên bản riêng. Mẫu cung cấp chỉ dẫn chiếu hoặc đóng gói bản nguồn được phép, không tự xác nhận lại ý nghĩa chuyên môn.

Vì vậy, truy vấn theo mã người bệnh rồi xuất tất cả dữ liệu không phải một quy tắc chọn nội dung an toàn. Cần chọn theo phạm vi đã duyệt, liên kết đối tượng và phiên bản nguồn.

## 2. Ba loại trách nhiệm không nên nhập làm một

### 2.1. Người chịu trách nhiệm về mẫu

Chủ quản mẫu chịu trách nhiệm về cấu trúc, mục đích, đối tượng sử dụng và quy tắc ánh xạ trường. Người duyệt mẫu xác nhận phiên bản đó được phép sử dụng trong phạm vi, khoảng hiệu lực và điều kiện đã quy định.

Duyệt mẫu chỉ trả lời “mẫu này được dùng thế nào”. Nó không xác nhận rằng dữ liệu của `REQ-078` đã đúng, cũng không cho phép giao hồ sơ cho bất kỳ người nào cầm mẫu.

### 2.2. Người xác nhận nội dung

Người xác nhận nội dung chịu trách nhiệm trong phạm vi được giao, chẳng hạn:

- Bộ phận lưu trữ kiểm tra danh tính hành chính, phạm vi nguồn và sự khớp giữa danh mục nguồn với gói cung cấp.
- Đơn vị sở hữu tài liệu nguồn xác nhận trạng thái và phiên bản nguồn thuộc trách nhiệm của mình khi quy trình yêu cầu.
- Bộ phận tài chính xác nhận thông tin thu, hoàn, phân bổ trách nhiệm chi trả nếu các thông tin này nằm trong phạm vi gói.

Không suy ra rằng một nhân viên có thể xem tài liệu thì cũng có quyền xác nhận nội dung đó. Không cho người xử lý hành chính sửa nội dung nguồn để “khớp mẫu”. Nếu phát hiện nguồn có vấn đề, trả về đơn vị chịu trách nhiệm nguồn và tiếp nhận phiên bản mới theo quy trình riêng.

### 2.3. Người cho phép phát hành và người bàn giao

Người cho phép phát hành kiểm tra điều kiện giao, gồm phạm vi được duyệt, người nhận, kênh giao và tình trạng xác nhận. Người bàn giao thực hiện giao đúng bản đã được phép, ghi nhận kết quả và xử lý thất bại theo quy trình.

Một người có thể kiêm nhiều vai trò nếu chính sách nội bộ cho phép, nhưng hệ thống vẫn phải ghi rõ họ hành động với vai trò nào ở từng bước. Quy tắc tách người lập với người duyệt là một lựa chọn kiểm soát của cơ sở, không phải giả định áp dụng cho mọi nơi.

| Vai trò giả lập | Được thực hiện | Không mặc nhiên được thực hiện |
|---|---|---|
| Chủ quản mẫu | Đề xuất và quản lý phiên bản mẫu | Tự xác nhận mọi hồ sơ phát sinh |
| Người duyệt mẫu | Phê duyệt cấu trúc và hiệu lực mẫu | Cho phép giao một hồ sơ cụ thể |
| Nhân viên cung cấp hồ sơ | Lập gói, kiểm tra metadata và phạm vi được giao | Sửa kết quả nguồn hoặc duyệt vượt quyền |
| Người xác nhận nội dung | Xác nhận đúng phần được phân công trên bản cụ thể | Xác nhận phần thuộc đơn vị khác khi chưa được giao |
| Người cho phép phát hành | Cho phép giao bản đã đủ điều kiện | Bỏ qua xác nhận nguồn chỉ vì đã thu phí |
| Nhân viên thu ngân | Thu, hoàn, đối chiếu phần phí trong trách nhiệm | Xem toàn bộ hồ sơ chỉ vì xử lý thanh toán |
| Hệ thống | Kiểm tra điều kiện, dựng tệp và lưu vết | Tự thay thế trách nhiệm xác nhận của con người |

Nếu có ủy nhiệm nội bộ, cần lưu người giao, người được giao, phạm vi, thời hạn và mã căn cứ phân công. Không dùng tài khoản chung để ký thay. Tại thời điểm xác nhận phải kiểm tra người thực hiện còn thẩm quyền; trước giao phải kiểm tra các điều kiện phát hành hiện tại. Một xác nhận hợp lệ trong quá khứ không bị sửa mất khi người đó chuyển vị trí, nhưng sự thay đổi nhân sự hoặc thu hồi phân công có thể yêu cầu rà soát lại gói đang chờ theo chính sách của cơ sở.

## 3. Quản trị vòng đời mẫu theo phiên bản

### 3.1. Những gì phải nằm trong một phiên bản mẫu

Ngoài hình thức trình bày, một phiên bản mẫu nên mô tả được:

1. Mã họ mẫu, số phiên bản và loại yêu cầu áp dụng.
2. Ngôn ngữ, định dạng đầu ra và các phần của biểu mẫu.
3. Trường bắt buộc, trường tùy chọn, ý nghĩa của giá trị rỗng và phần không áp dụng.
4. Nguồn cung cấp từng trường, quy tắc lấy dữ liệu và cách hiển thị mã, ngày, đơn vị tiền.
5. Những trường chỉ được dẫn chiếu tới tài liệu nguồn thay vì sao chép thủ công.
6. Phần cần từng vai trò xác nhận, thứ tự xác nhận và điều kiện gửi trả.
7. Mã chính sách nội bộ, người duyệt, thời điểm duyệt, khoảng hiệu lực và phạm vi cơ sở áp dụng.
8. Hướng dẫn chuyển đổi từ phiên bản cũ, cách xử lý hồ sơ dở dang và quan hệ thay thế.
9. Mã định danh tệp mẫu và giá trị kiểm tra toàn vẹn của tệp được duyệt.

Không coi “chỉ đổi nhãn” là vô hại theo mặc định. Đổi nhãn từ “ngày lập gói” sang “ngày phát hành” có thể làm thay đổi ý nghĩa bằng chứng. Đổi vùng hiển thị có thể làm lộ thêm dữ liệu hoặc làm mất thông tin phiên bản nguồn. Các thay đổi đó phải được đánh giá và đưa vào phiên bản mới theo quy tắc của cơ sở.

### 3.2. Trạng thái và thời điểm áp dụng

Một vòng đời mẫu giả lập:

```mermaid
stateDiagram-v2
    [*] --> SoanThao
    SoanThao --> ChoDuyet: Gửi kèm thay đổi và phạm vi
    ChoDuyet --> SoanThao: Trả lại có lý do
    ChoDuyet --> DaDuyet: Đúng người và đủ bằng chứng
    DaDuyet --> HieuLuc: Đến thời điểm áp dụng
    HieuLuc --> DinhChi: Phát hiện vấn đề
    HieuLuc --> NgungDung: Hết hiệu lực hoặc có bản thay thế
    DinhChi --> NgungDung: Kết thúc sử dụng
```

Trong mô hình của bài, phiên bản đã duyệt được khóa nội dung. Muốn sửa phải tạo phiên bản mới. Trạng thái đình chỉ hoặc ngừng dùng chỉ thay đổi khả năng dùng cho lần phát hành tiếp theo, không xóa tệp và lịch sử đã phát hành.

Cần chốt rõ **mốc chọn mẫu có hiệu lực**. Các mốc có thể là lúc tiếp nhận yêu cầu, lúc lập gói hoặc lúc chốt bản; không được để các màn hình tự chọn khác nhau. Ví dụ xuyên suốt bài dùng quy tắc giả lập: **mẫu phải có hiệu lực tại thời điểm chốt bản phát hành**. Vì vậy một yêu cầu tiếp nhận khi mẫu 2.2 còn hiệu lực có thể phải chuyển sang 2.3 nếu chốt sau thời điểm 2.3 áp dụng.

Đối với bản nháp dở dang, chuyển mẫu phải tạo lần sửa mới và ghi nhận khác biệt. Không tự chuyển một bản đã được xác nhận sang mẫu mới rồi giữ nguyên toàn bộ xác nhận cũ. Với ngoại lệ cho phép tiếp tục dùng mẫu cũ, cần có quy tắc nội bộ rõ ràng, người cho phép, phạm vi và bằng chứng ngoại lệ; không dùng một nút “bỏ qua” không có trách nhiệm.

Khi không tìm được mẫu hợp lệ, hoặc có hai mẫu cùng phù hợp mà không có thứ tự ưu tiên, giữ yêu cầu ở trạng thái chờ xử lý. Nhân viên không được tự chọn theo tên tệp gần giống hoặc ngày sửa gần nhất.

## 4. Xác nhận phải gắn với đúng nội dung

### 4.1. Danh mục nguồn của gói

Trước khi gửi xác nhận, lập danh mục nguồn với các thông tin tối thiểu:

| Nhóm thông tin | Nội dung cần lưu |
|---|---|
| Chủ thể | Mã người bệnh đã đối chiếu, mã lượt khám liên quan; liên kết định danh trước và sau gộp nếu có |
| Phạm vi | Mã yêu cầu, mục đích, danh sách loại tài liệu được xét duyệt và giới hạn thời gian |
| Nguồn | Mã đối tượng nguồn, phiên bản, trạng thái sử dụng, đơn vị chịu trách nhiệm |
| Mẫu | Mã và phiên bản mẫu, phiên bản quy tắc ánh xạ hoặc dựng tệp nếu được quản trị riêng |
| Gói | Mã gói, lần sửa, số trang hoặc số tệp theo định dạng, dấu kiểm tra toàn vẹn |
| Xác nhận | Người thực hiện, vai trò, phần xác nhận, kết quả, thời điểm, lý do trả lại hoặc chấp thuận |
| Phát hành | Mã bản bất biến, mã quyết định cho phép giao, người nhận, kênh và lần giao |

Danh mục này giúp phân biệt “bản nguồn hiện tại” với “bản nguồn đã được chọn cho lần cung cấp trước”. Nếu mục đích là cung cấp bản lịch sử cụ thể, quy tắc chọn nguồn có thể khác việc cung cấp bản hiện hành. Nhân viên không được tự đổi giữa hai mục đích. Bài dùng giả định yêu cầu bản hiện hành trong phạm vi đã duyệt.

### 4.2. Nội dung xác nhận

Một bản ghi xác nhận cần trả lời được:

> Người `USR-31`, trong vai trò `SOURCE-REVIEWER` được phân công, đã xác nhận phần `SOURCE-MANIFEST` của `PKG-078/r3`, theo mẫu `TPL-CCHS/2.3`, dựa trên danh mục nguồn cụ thể, tại thời điểm xác định.

Thông tin “đã duyệt bởi phòng lưu trữ” không đủ nếu không biết cá nhân, vai trò, phiên bản và phần được xác nhận. Dấu ảnh chữ ký được chèn vào biểu mẫu cũng không tự chứng minh ai đã thực hiện hành động hay có thẩm quyền hay không. Cơ chế xác thực, chữ ký điện tử và yêu cầu hiệu lực áp dụng cần được thiết kế theo chính sách đã được xác nhận, không suy ra từ ví dụ này.

Giá trị kiểm tra toàn vẹn giúp phát hiện tệp thay đổi. Nó không tự xác minh danh tính, thẩm quyền, độ chính xác nội dung hay quyền được nhận hồ sơ. Bằng chứng cần kết hợp dữ liệu phiên bản, bản ghi xác nhận, quyền tại thời điểm thao tác và nhật ký sự kiện.

### 4.3. Những thay đổi làm mất điều kiện sử dụng xác nhận cũ

Trong mô hình giả lập, các thay đổi sau buộc gói quay lại bước rà soát tương ứng:

- Đổi mã người bệnh, lượt khám, nguồn hoặc phiên bản nguồn.
- Đổi phiên bản mẫu, ánh xạ trường hoặc nội dung tệp đầu ra.
- Thêm, bỏ tài liệu hoặc thay đổi phạm vi được cung cấp.
- Phát hiện tài liệu nguồn được lập nhầm, bị thay thế hoặc có thông báo cần rà soát.
- Đổi người nhận, mục đích hoặc kênh giao làm thay đổi điều kiện cung cấp.

Không nhất thiết mọi thay đổi hành chính đều làm lại mọi xác nhận trong mọi cơ sở. BA cần làm rõ phần nào bị ảnh hưởng và ai được quyết định. Bài chọn quy tắc bảo thủ: thay đổi tệp hoặc danh mục nguồn tạo lần sửa mới và xác nhận lại toàn bộ nội dung gói; thay đổi người nhận buộc duyệt lại điều kiện giao, đồng thời đánh giá lại phạm vi. Mọi quy tắc tái sử dụng xác nhận theo phần phải nêu rõ phần được giữ, lý do và bằng chứng không bị ảnh hưởng.

## 5. Tách vòng đời nội dung khỏi vòng đời giao

Hai trạng thái “nội dung đã xác nhận” và “đã giao” không đồng nghĩa:

| Lớp kiểm soát | Trạng thái minh họa | Điều kiện chuyển quan trọng |
|---|---|---|
| Nội dung gói | Nháp → Chờ xác nhận → Đã xác nhận; hoặc Trả lại | Đủ người xác nhận đúng lần sửa, đúng phần và đúng nguồn |
| Bản phát hành | Chưa chốt → Đã chốt; sau đó có thể được đánh dấu bị thay thế | Mẫu hợp lệ, nội dung đủ điều kiện, lưu được tệp bất biến |
| Điều kiện giao | Chờ rà soát → Được phép giao → Đã giao; hoặc Tạm giữ/Hủy | Kiểm tra phạm vi, người nhận và kênh theo chính sách hiện tại |
| Thanh toán | Chưa phát sinh → Đã ghi nhận khoản phải thu → Đã thu/Điều chỉnh/Hoàn | Xử lý theo nghĩa vụ chi trả đã xác nhận, không thay quyền cung cấp |

Bản nháp bị trả lại không có nghĩa yêu cầu bị hủy. Giao thất bại không có nghĩa nội dung phải được xác nhận lại nếu không đổi, nhưng lần giao tiếp theo vẫn phải kiểm tra điều kiện giao. Thu đủ tiền cũng không tự chuyển yêu cầu sang “được phép giao”.

Trước khi chốt bản, kiểm tra các phiên bản mà người xác nhận đã xem còn là các phiên bản được phép dùng. Nếu nguồn vừa thay đổi, hệ thống phải nhận diện xung đột và giữ gói để rà soát; không vừa lấy nguồn mới vừa giữ xác nhận của nguồn cũ.

Sau khi chốt, mọi lần in hoặc tải lại “bản đã phát hành” phải lấy đúng tệp bất biến đó. Không dựng lại âm thầm từ nguồn hiện tại, vì cùng mã phát hành có thể tạo nội dung khác nhau. Nếu cần thay đổi, tạo bản phát hành kế tiếp với liên kết thay thế hoặc bổ sung rõ ràng.

## 6. Sản phẩm mẫu: mẫu đổi trong khi nguồn đang điều chỉnh

### 6.1. Dữ kiện giả lập

Cơ sở `CS-SIM-A` nhận `REQ-078` để cung cấp một gói trong phạm vi `ENC-077` cho người nhận giả lập đã qua bước kiểm tra của quy trình. Gói chỉ chứa các loại tài liệu đã được xét duyệt. Các mã dưới đây không tương ứng với người thật.

- Chủ thể hiện hành là `PAT-017`. Hồ sơ `PAT-442` trước đó đã được gộp vào `PAT-017` theo quyết định `MRG-009`, có người duyệt và lịch sử liên kết; việc gộp không xóa mã nguồn cũ.
- `APT-101` và `APT-102` từng bị phát hiện đặt trùng. `APT-102` đã hủy; chỉ có lượt thực tế `ENC-077`. Không sinh một bộ hồ sơ cung cấp thứ hai chỉ vì có hai lịch hẹn.
- `ORD-201` hoàn tất, có kết quả đóng `RES-201/v1`. Đơn vị nguồn có quyền công bố `RES-201/v2` thay thế v1; bài không mô tả nội dung kết quả.
- `ORD-202` đã thu tiền nhưng bị hủy trước thực hiện. Nguồn hành chính có bản ghi hủy và yêu cầu hoàn riêng, không có kết quả hoàn tất để đưa vào gói.
- `TPL-CCHS/2.2` hết hiệu lực lúc 09:00 ngày giả lập 15/04/2030. `TPL-CCHS/2.3` đã được duyệt, bắt đầu hiệu lực đúng lúc đó. Khoảng hiệu lực của 2.2 kết thúc ngay trước 09:00, không chồng lên 2.3.
- Theo chính sách giả lập, mẫu phải hợp lệ lúc chốt; mọi thay đổi tệp hoặc danh mục nguồn phải xác nhận lại toàn bộ gói.
- `USR-31` chịu trách nhiệm xác nhận nội dung theo phân công; `USR-41` chịu trách nhiệm cho phép giao. Đây là hai quyết định riêng.

### 6.2. Diễn tiến và quyết định cần lưu

| Thời điểm giả lập | Sự kiện | Quyết định nghiệp vụ và dấu vết |
|---|---|---|
| 08:10 | Nhân viên lập `PKG-078/r1` bằng mẫu 2.2, chọn `RES-201/v1` | Lưu phiên bản mẫu và danh mục nguồn; chưa có bản phát hành |
| 08:20 | `USR-31` xác nhận r1 | Lưu xác nhận gắn với r1 và v1, không chỉ gắn với mã yêu cầu |
| 08:25 | Đơn vị nguồn công bố `RES-201/v2` thay thế v1 | Giữ r1 làm lịch sử; đánh dấu r1 không còn đủ điều kiện chốt theo yêu cầu bản hiện hành; tạo r2 dùng v2 |
| 08:40 | `USR-31` xác nhận r2 theo mẫu 2.2 | Xác nhận mới gắn với r2; không chuyển dấu duyệt từ r1 |
| 09:05 | Nhân viên yêu cầu chốt bản | Mẫu 2.2 đã hết hiệu lực; hệ thống giữ gói và yêu cầu chuyển theo quy tắc đã định |
| 09:10 | Tạo r3 theo mẫu 2.3 | Giữ nguồn v2 và phạm vi đã duyệt; ghi khác biệt mẫu; kiểm tra ánh xạ, vị trí xác nhận, số trang |
| 09:20 | `USR-31` xác nhận r3; hệ thống kiểm tra lại nguồn và mẫu | Chỉ r3 đủ điều kiện chốt nếu không còn xung đột và các phân công vẫn phù hợp |
| 09:25 | Chốt `ISS-078/1` | Lưu tệp bất biến cùng mẫu 2.3, danh mục nguồn chứa v2, r3 và bằng chứng xác nhận |
| 09:30 | `USR-41` duyệt giao cho người nhận và kênh đã kiểm tra | Lưu quyết định phát hành; không cho đổi người nhận mà giữ quyết định này |
| 09:35 | Bàn giao thành công | Ghi `DEL-078-01`, đúng `ISS-078/1`, người thực hiện và bằng chứng giao theo quy trình |

Kết quả mong đợi là một yêu cầu, ba lần sửa gói và một bản phát hành đã giao. V1 và v2 là hai phiên bản của một kết quả, không được đếm thành hai dịch vụ đã thực hiện. Việc gộp định danh và hủy lịch hẹn không làm phát sinh lượt khám mới. Gói cần hiển thị định danh phù hợp phạm vi và giữ liên kết truy vết; không đưa mọi mã cũ vào bản giao nếu không cần thiết.

### 6.3. Phần tài chính có liên quan

Dữ liệu sau chỉ để kiểm chứng trách nhiệm chi trả, độc lập với nội dung chuyên môn và không phải biểu phí thực tế:

| Khoản giả lập | Giá trị ban đầu | Người bệnh chịu | Bảo hiểm chịu | Điều chỉnh |
|---|---:|---:|---:|---|
| `ORD-201` | 1.000.000 đồng | 200.000 đồng | 800.000 đồng | Không đổi |
| `ORD-202` đã hủy | 200.000 đồng | 200.000 đồng | 0 đồng | Hoàn 200.000 đồng cho người đã nộp theo đối chiếu được duyệt |
| Phí cung cấp `REQ-078` | 30.000 đồng | 30.000 đồng | 0 đồng | Khoản riêng theo chính sách giả lập |

Ban đầu người bệnh đã nộp 400.000 đồng cho hai dịch vụ. Sau khi hoàn 200.000 đồng và thu riêng 30.000 đồng phí cung cấp, thu ròng từ người bệnh là **230.000 đồng**. Bảo hiểm chịu **800.000 đồng**, giả định chưa thanh toán nên là khoản phải thu riêng. Tổng sau điều chỉnh là **1.030.000 đồng = 230.000 + 800.000**. Không gọi khoản phải thu bảo hiểm là tiền đã nhận.

Nếu phạm vi cung cấp có chứng từ tài chính, bộ phận tài chính xác nhận đúng trạng thái thu, hoàn và phần mỗi bên chịu. Nếu không thuộc phạm vi, không đưa thêm chúng vào gói. Tư cách bên chi trả không tự tạo quyền xem toàn bộ hồ sơ; quyền tiếp cận của người bệnh, đại diện, bảo hiểm và đơn vị nội bộ phải được kiểm tra độc lập theo mục đích và phạm vi đã được cơ sở xác nhận.

### 6.4. Hồ sơ kiểm soát hành chính đã hoàn thiện

Đây là sản phẩm đầu ra để nghiệm thu quy trình của tình huống, không phải mẫu hồ sơ y tế hay văn bản có hiệu lực pháp lý. Các mã bổ sung dưới đây cũng giả lập. Với ca này, phạm vi `SCP-078/1` chỉ cho phép cung cấp tài liệu kết quả của `ORD-201` trong `ENC-077`, dùng bản nguồn hiện hành; chứng từ tài chính nằm ngoài gói. `RCV-SIM-08` là người nhận đã qua kiểm tra, kênh `KENH-NOI-BO-01` là kênh được cơ sở giả lập chấp thuận, không phải địa chỉ liên hệ thực.

| Thành phần hồ sơ kiểm soát | Giá trị đã chốt cho ca `REQ-078` |
|---|---|
| Căn cứ phạm vi | `SCP-078/1`: chủ thể `PAT-017`, lượt `ENC-077`, loại tài liệu kết quả thuộc `ORD-201`, chọn nguồn hiện hành; không kèm chứng từ tài chính |
| Đối chiếu định danh | Liên kết nội bộ `PAT-442 → PAT-017`, căn cứ `MRG-009`; không xuất mã cũ nếu phạm vi không yêu cầu |
| Gói cuối và mẫu | `PKG-078/r3`, `TPL-CCHS/2.3`; thay r2 do mẫu 2.2 hết hiệu lực; r2 thay r1 do nguồn v1 được thay bằng v2 |
| Danh mục được chọn | `MAN-078/r3`: một tài liệu nguồn đóng `RES-201/v2` thuộc `ORD-201`; không kèm nội dung chuyên môn trong bảng kiểm soát này |
| Loại trừ có lý do | `RES-201/v1` không được chọn vì có v2 hiện hành; `ORD-202` đã hủy, không có kết quả hoàn tất; `APT-102` không phải lượt khám |
| Xác nhận nội dung | `CONF-078-03`: `USR-31`, vai trò `SOURCE-REVIEWER`, phần `SOURCE-MANIFEST` của r3, gồm sự khớp giữa gói và danh mục; chấp thuận lúc 09:20 ngày giả lập 15/04/2030 theo phân công còn hiệu lực |
| Bản đã chốt | `ISS-078/1`, chốt lúc 09:25 cùng ngày, tệp bất biến `ART-078-01`; liên kết tới r3, mẫu 2.3, `MAN-078/r3`, `CONF-078-03` |
| Kiểm soát tệp | Một tệp; biên bản kiểm tra `INT-078-01` ghi thuật toán và giá trị kiểm tra toàn vẹn thực tế của tệp giả lập tại lúc chốt; khi lấy lại phải đối chiếu khớp, không dùng một chuỗi minh họa làm bằng chứng |
| Cho phép giao | `REL-078-01`: `USR-41` chấp thuận lúc 09:30 cho đúng `ISS-078/1`, `SCP-078/1`, `RCV-SIM-08`, `KENH-NOI-BO-01`; ghi kết quả kiểm tra quyền, người nhận và kênh |
| Bàn giao | `DEL-078-01`: thành công lúc 09:35, bản `ISS-078/1`, quyết định `REL-078-01`, người thực hiện `USR-51` có phân công bàn giao; chứng cứ giao giả lập `ACK-078-01` |
| Đối chiếu phí riêng | Sổ tài chính tham chiếu `REQ-078`: thu người bệnh 400.000, hoàn 200.000, thu thêm phí 30.000; thu ròng 230.000 đồng; bảo hiểm chịu và còn phải trả 800.000 đồng, chưa nhận tiền |

Trong bài học, `INT-078-01` là mã bằng chứng cần tạo bằng tệp thử nghiệm khi nghiệm thu hệ thống, không phải khẳng định bài đã tạo hay kiểm tra một tệp hồ sơ thật. Bộ sản phẩm mẫu gồm bảng hồ sơ kiểm soát này, diễn tiến tại 6.2 và bộ tiêu chí AC-01 đến AC-10 tại mục 8. Kiểm thử phải truy được chuỗi `DEL-078-01 → REL-078-01 → ISS-078/1 → PKG-078/r3 → MAN-078/r3 + CONF-078-03`, đồng thời lấy lại đúng tệp đã chốt.

### 6.5. Vì sao chọn các điểm thiết kế này?

1. **Gắn xác nhận với lần sửa và danh mục cố định:** Có thể chứng minh `USR-31` đã xem nguồn nào. Vì r1 dùng v1, không chuyển `CONF` của r1 sang r3 chỉ vì cùng `REQ-078`.
2. **Chốt mẫu theo thời điểm đã thống nhất:** Mốc 09:25 dùng mẫu 2.3; thử lại đúng 09:00 cũng không được dùng 2.2. Quy tắc khoảng hiệu lực loại bỏ việc mỗi màn hình tự chọn một bản.
3. **Tách bản bất biến và quyết định giao:** Bản đã chốt vẫn được nhận diện dù lần giao thất bại. Đổi người nhận buộc rà soát lại phạm vi và quyết định giao, không sửa metadata cũ rồi giao tiếp.
4. **Tách bằng chứng nghiệp vụ khỏi dữ liệu chuyên môn và sổ tiền:** Danh mục chỉ mang mã, phiên bản và trách nhiệm. Bộ phận tài chính đối chiếu 230.000 đồng đã nhận ròng với 800.000 đồng phải thu mà không được suy ra quyền mở nội dung nguồn.

Nhánh biên ngay trong ca là thao tác chốt 09:05 bị giữ vì mẫu hết hiệu lực, dù r2 đã được xác nhận. Nếu sau 09:30 người nhận đổi sang `RCV-SIM-09`, giữ giao, rà lại `SCP-078/1` và cấp quyết định giao mới nếu đủ điều kiện; không dùng `REL-078-01` của người nhận cũ. Nếu đánh giá cho thấy phải đổi tài liệu trong gói, tạo lần sửa và bản phát hành kế tiếp sau xác nhận lại, giữ quan hệ với bản cũ.

## 7. Nhánh ngoại lệ phải được mô tả riêng

### Nguồn đổi sau xác nhận nhưng trước chốt

Giữ bản nháp và xác nhận cũ làm lịch sử. Tạo lần sửa mới hoặc trả lại gói theo chính sách, xác định lại nguồn được dùng và gửi xác nhận lại. Không sửa trực tiếp tệp mà người xác nhận đã xem.

### Nguồn đổi sau chốt nhưng trước giao

Tạm giữ giao khi thay đổi có thể ảnh hưởng tính phù hợp của gói. Người có trách nhiệm đánh giá phạm vi ảnh hưởng. Nếu cần sửa, tạo bản phát hành mới và liên kết với bản trước; giữ bản trước trong lịch sử có kiểm soát. Không gắn nhãn “chưa giao” để biện minh cho việc ghi đè tệp đã chốt.

### Phát hiện sai sau khi đã giao

Mở hồ sơ xử lý sai lệch, xác định bản đã giao và người nhận liên quan theo quyền được giao. Quyết định đánh dấu bản cũ, phát hành bản thay thế hoặc bổ sung, và cách thông báo phải do người có thẩm quyền xác nhận theo quy trình của cơ sở. Lưu quan hệ giữa hai bản cùng các lần giao. Không tự động xóa lịch sử, không giả định có thể thu hồi bản đã ra ngoài hệ thống. Nội dung điều chỉnh chuyên môn chỉ được tiếp nhận từ đơn vị nguồn có trách nhiệm.

### Thiếu người xác nhận hoặc phân công hết hạn

Đưa vào hàng chờ điều phối, nêu rõ phần còn thiếu. Người quản trị kỹ thuật không xác nhận hộ chỉ để giải phóng hàng chờ. Nếu có phân công thay thế hợp lệ, lưu căn cứ và người thực hiện mới; không sửa tên người xác nhận cũ.

### Chỉ một phần nội dung được chấp thuận

Không phát hành toàn bộ gói chỉ vì phần lớn đã được xác nhận. Nếu quy trình cho phép cung cấp một phần, phải duyệt phạm vi một phần rõ ràng, lập gói mới tương ứng và thể hiện phần không được cung cấp theo chính sách. Không để người nhận hiểu rằng đây là toàn bộ hồ sơ trong yêu cầu ban đầu.

### Giao thất bại hoặc yêu cầu giao lại

Lưu lần giao thất bại riêng. Giao lại đúng bản bất biến có thể không cần tạo nội dung mới, nhưng vẫn kiểm tra người nhận, phạm vi và kênh. Phân biệt bản sao của `ISS-078/1` với một bản phát hành đã sửa; không tăng số phiên bản nội dung chỉ để đếm số lần tải.

## 8. Yêu cầu nghiệp vụ có thể nghiệm thu

Các điều kiện sau là gợi ý để đặc tả chức năng, không thay cho quy trình pháp lý hoặc chuyên môn của cơ sở:

| Mã | Điều kiện đầu vào và thao tác | Kết quả cần quan sát |
|---|---|---|
| AC-01 | Gói dùng mẫu 2.2, thao tác chốt lúc 09:05 theo quy tắc của tình huống | Không chốt; nêu lý do hết hiệu lực và ghi nhận yêu cầu chuyển mẫu, không tự đổi âm thầm |
| AC-02 | R1 đã được xác nhận, danh mục nguồn được đổi từ v1 sang v2 | Tạo lần sửa mới; xác nhận r1 không được dùng để chốt lần sửa mới |
| AC-03 | Nhân viên có quyền đọc nguồn nhưng không có vai trò xác nhận | Không cho xác nhận; ghi sự kiện bị từ chối mà không lộ thêm nội dung |
| AC-04 | Người có quyền duyệt mẫu mở yêu cầu cụ thể nhưng không có quyền cho phép giao | Không coi quyền duyệt mẫu là quyền phát hành hồ sơ |
| AC-05 | Chốt gói đủ điều kiện | Tái dựng được tệp đầu ra, mẫu, nguồn từng phiên bản, người xác nhận và quyết định giao |
| AC-06 | In lại một bản đã phát hành sau khi nguồn có phiên bản mới | Trả đúng tệp đã phát hành; không trộn dữ liệu mới vào cùng mã phát hành |
| AC-07 | `ORD-202` đã hủy và có khoản hoàn | Không đưa kết quả hoàn tất giả vào gói; chứng từ tài chính nếu được phép phải thể hiện khoản hủy, hoàn đúng nguồn |
| AC-08 | Nhận hai yêu cầu chốt đồng thời cho cùng lần sửa | Không tạo hai bản phát hành trùng ngoài chủ đích; lần xử lý lặp nhận lại mã bản đã tạo hoặc kết quả xung đột rõ ràng |
| AC-09 | Người nhận thay đổi sau khi đã được phép giao | Giữ giao để kiểm tra lại điều kiện và phạm vi; không kế thừa tự động quyết định cho người nhận cũ |
| AC-10 | Người dùng xem lịch sử sau gộp hồ sơ | Truy được mã gốc và quyết định gộp trong phạm vi được phép, không đếm lịch hẹn hủy thành lượt thực tế |

Đối với thao tác chốt, điều kiện về phiên bản, trạng thái và quyền phải được đánh giá cùng quyết định tạo bản. Nếu một nguồn đổi trong khoảng đó, trả kết quả xung đột để rà soát hoặc dùng cơ chế nhất quán đã thống nhất; không cho phép một tệp chứa dữ liệu khác với danh mục mà người xác nhận đã xem.

## 9. Những câu hỏi cần chốt với cơ sở

- Mỗi loại yêu cầu dùng họ mẫu nào? Ai chịu trách nhiệm về cấu trúc và ai chịu trách nhiệm về nội dung từng phần?
- Mốc nào quyết định phiên bản mẫu? Hồ sơ đang chờ khi mẫu đổi được chuyển đổi, tiếp tục hay tạm giữ theo điều kiện nào?
- Khi nguồn có nhiều phiên bản, yêu cầu cần bản hiện hành hay một bản lịch sử? Ai được quyết định ngoại lệ?
- Những thay đổi nào làm xác nhận cũ không còn dùng được? Có xác nhận theo phần không, và làm sao chứng minh phần đó không đổi?
- Ai được thay người xác nhận vắng mặt? Giới hạn phân công và căn cứ kiểm tra là gì?
- Những dữ liệu nào thực sự cần hiện trên biểu mẫu? Bên chi trả, người nhận và người yêu cầu có thể là các chủ thể khác nhau không?
- Chốt nội dung, cho phép giao, giao thành công và thu phí được biểu diễn bằng các trạng thái riêng như thế nào?
- Bản sai đã giao được đánh dấu và liên kết với bản thay thế ra sao? Ai quyết định phạm vi cần rà soát và việc thông báo?

Các câu trả lời phải trở thành quy tắc, trạng thái, quyền và bằng chứng có thể kiểm chứng. Một ô “người duyệt” chung không thể thay thế toàn bộ mô hình trách nhiệm.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chọn tệp có tên “mẫu mới nhất” theo ngày sửa | Không quản trị hiệu lực nên chốt nhầm mẫu nháp hoặc mẫu hết hạn | Dùng mã, phiên bản, trạng thái và khoảng hiệu lực; trong ca mẫu 2.2 tại 09:05 phải bị giữ, chuyển sang r3 theo mẫu 2.3 |
| Giữ dấu xác nhận r1 sau khi thay v1 bằng v2 | Xác nhận chỉ gắn mã yêu cầu; không chứng minh được người xác nhận đã xem v2 | Lập lần sửa mới, lưu danh mục nguồn riêng và yêu cầu xác nhận lại; giữ xác nhận r1 làm lịch sử |
| Cho người duyệt mẫu quyền giao mọi gói | Gộp quyền quản trị thư viện mẫu với quyền cung cấp hồ sơ cụ thể | Kiểm tra phân công theo hành động và phạm vi; người duyệt mẫu không được thực hiện `REL-078-01` nếu không có vai trò phù hợp |
| In lại `ISS-078/1` bằng cách truy vấn dữ liệu mới | Đánh đồng bản phát hành với thao tác dựng tệp; cùng mã nhưng nội dung khác nhau | Lấy đúng `ART-078-01` bất biến và đối chiếu bằng chứng toàn vẹn; cần đổi nội dung thì phát hành bản mới có liên kết |
| Đổi người nhận trên bản ghi đã duyệt giao | Xem người nhận chỉ là ô liên hệ, làm mất căn cứ của quyết định cho người cũ | Giữ lịch sử quyết định, tạm giữ giao, rà phạm vi và tạo quyết định mới nếu được phép; đánh giá riêng tác động tới gói |
| Thêm kết quả trống cho chỉ định hủy để đủ biểu mẫu | Ép dữ liệu nguồn vào mẫu; có thể khiến người nhận tưởng dịch vụ đã hoàn tất | Dùng lý do loại trừ trong hồ sơ kiểm soát; chỉ kèm chứng từ hủy hoặc hoàn khi đúng phạm vi, không tạo kết quả giả |
| Coi bảo hiểm chịu 800.000 đồng là đã nhận và cho xem toàn bộ gói | Trộn nghĩa vụ chi trả, dòng tiền và quyền truy cập | Tách số chịu, số đã thu và số còn phải thu; kiểm tra quyền xem theo mục đích và phạm vi, độc lập vai trò bên trả tiền |

## Bài thực hành

Các bài độc lập, chỉ dùng mã và dữ liệu giả lập của từng bài; không cộng số tiền hoặc suy diễn nội dung chuyên môn giữa các bài. Với các bài có mẫu đổi, áp dụng quy tắc mẫu hợp lệ tại lúc chốt, khoảng hiệu lực dạng bắt đầu bao gồm và kết thúc không bao gồm.

### Bài 1. Chọn mẫu và gắn trách nhiệm

`REQ-SIM-A` lập gói `PKG-A/r1` lúc 10:40 ngày giả lập 20/05/2030. Mẫu `TPL-A/1` có hiệu lực trước 11:00; `TPL-A/2` đã duyệt và có hiệu lực từ 11:00, không chồng nhau. Nhân viên đề nghị chốt r1 theo mẫu 1 đúng 11:00. Người M chỉ có quyền duyệt mẫu, người N được phân công xác nhận danh mục nguồn, người P có quyền cho phép giao; cả ba phân công còn hiệu lực.

**Đầu ra:** Lập bốn dòng quyết định gồm mẫu được dùng tại mốc chốt, xử lý r1, người xác nhận lần sửa mới và người cho phép giao. Nêu vì sao M không được thay N hay P chỉ dựa vào quyền hiện có.

### Bài 2. Nguồn thay đổi và dấu vết sau giao

Trong một ca khác, `PKG-B/r4` được người N có phân công hợp lệ xác nhận theo `RES-B/v3`; `ISS-B/1` đã chốt, giao thành công trong `DEL-B-01`. Sau đó đơn vị nguồn công bố `RES-B/v4` thay thế v3 và yêu cầu bộ phận có trách nhiệm rà soát ảnh hưởng. Người nhận đề nghị tải lại “bản đã giao”, còn nhân viên đề xuất dựng lại cùng mã bằng v4.

**Đầu ra:** Viết hai nhánh: xử lý đề nghị lấy đúng bản đã giao và xử lý khi người có thẩm quyền kết luận cần phát hành bản thay thế. Mỗi nhánh nêu tệp được dùng hoặc bị giữ, người ra quyết định, quan hệ phiên bản và bằng chứng phải lưu; không viết nội dung kết quả.

### Bài 3. Đối chiếu phí mà không mở rộng quyền

`ORD-C1` hoàn tất với phí 900.000 đồng: người bệnh chịu 270.000, bảo hiểm chịu 630.000. `ORD-C2` đã thu người bệnh 150.000 nhưng hủy trước thực hiện; khoản hoàn 150.000 đã được duyệt và chi trả. Người bệnh trước đó đã nộp đủ 420.000 đồng cho hai chỉ định, sau đó nộp thêm phí cung cấp 25.000 đồng. Bảo hiểm đã trả 400.000 đồng cho C1. Yêu cầu cung cấp chỉ gồm kết quả C1, không có chứng từ tài chính. Thu ngân chỉ được truy cập sổ phí.

**Đầu ra:** Tính tổng nghĩa vụ sau hủy, thu ròng người bệnh, tiền bảo hiểm đã nhận, khoản bảo hiểm còn phải thu và tổng tiền cơ sở đã nhận ròng. Nêu nguồn tài liệu được đưa vào gói và xử lý đề nghị của thu ngân muốn xem toàn bộ kết quả để kiểm tra tiền.

### Bài 4. Thiết kế bộ kiểm thử chốt và giao lại

`PKG-D/r2` dùng mẫu còn hiệu lực và danh mục `MAN-D/r2` chứa nguồn `RES-D/v1`; người N được phân công xác nhận danh mục, xác nhận của N còn phù hợp. Yêu cầu cần bản nguồn hiện hành. Hai nhân viên cùng đề nghị chốt r2. Nếu chốt thành công, người có quyền duyệt giao đã cho phép giao `ISS-D/1` cho `RCV-D1` qua kênh K, nhưng lần giao đầu thất bại. Người xử lý sau đó muốn đổi sang `RCV-D2`. Chính sách giả lập cho phép giao lại đúng bản không đổi sau khi kiểm tra điều kiện giao; không tự kế thừa duyệt giao cho người nhận khác.

**Đầu ra:** Viết bốn tiêu chí Given–When–Then cho: hai yêu cầu chốt cùng r2; nguồn đổi sang v2 trong lúc chốt; giao lại đúng bản cho D1; đổi sang D2. Mỗi tiêu chí nêu kết quả trạng thái và bằng chứng, bao gồm trường hợp cần tạo lần sửa mới.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bốn dòng cần có: (1) dùng `TPL-A/2` tại 11:00 vì đó là đầu khoảng hiệu lực của bản 2; (2) không chốt r1 theo mẫu 1, tạo r2 theo mẫu 2 và lưu khác biệt; (3) N xác nhận lại r2 sau kiểm tra sự khớp dữ liệu và mẫu; (4) P kiểm tra điều kiện và cho phép giao đúng bản đã chốt. M chỉ quản trị phê duyệt mẫu; không có bằng chứng phân công xác nhận danh mục hay duyệt giao, nên không thay N hoặc P.

**Bài 2.** Với đề nghị lấy bản đã giao, phải nhận diện `ISS-B/1` và tệp bất biến gốc dùng v3, không tái dựng bằng v4. Do có yêu cầu rà soát ảnh hưởng, giữ lần giao mới trong khi người có trách nhiệm đánh giá điều kiện giao; chỉ giao lại bản gốc nếu quyết định cho phép, lưu lần giao riêng và quyết định đó. Nếu cần thay thế, lập r5 chọn v4, xác nhận nội dung lại, chốt `ISS-B/2` liên kết thay thế `ISS-B/1`, rồi duyệt giao và ghi lần giao mới. Lưu quyết định xử lý sai lệch, danh mục, xác nhận và quan hệ hai bản; không xóa bằng chứng đã giao bản 1 hay tự sửa nội dung nguồn.

**Bài 3.** Tổng nghĩa vụ sau hủy là `900.000 + 25.000 = 925.000 đồng`; người bệnh chịu và đã trả ròng `420.000 − 150.000 + 25.000 = 295.000 đồng`. Bảo hiểm chịu 630.000, đã trả 400.000, còn phải thu `230.000 đồng`. Cơ sở đã nhận ròng `295.000 + 400.000 = 695.000 đồng`; kiểm tra `695.000 + 230.000 = 925.000 đồng`. Gói chỉ chọn phiên bản kết quả C1 được phép theo phạm vi, không tạo kết quả C2 và không tự kèm sổ hoàn. Thu ngân dùng sổ phí được phân công; từ chối mở toàn bộ kết quả vì kiểm tra tiền không tự tạo quyền xem nội dung.

**Bài 4.** Bốn tiêu chí có thể viết:

1. **Given** r2 đã xác nhận và mẫu, nguồn còn phù hợp, **When** hai đề nghị chốt cùng đến, **Then** tạo đúng một bản; đề nghị còn lại nhận cùng mã hoặc xung đột rõ ràng, lưu dấu vết xử lý lặp, không chốt hai bản ngoài chủ đích.
2. **Given** xác nhận r2 gắn v1, **When** nguồn v2 được công bố trước quyết định chốt theo quy tắc bản hiện hành, **Then** chưa tạo bản dựa trên xác nhận cũ; báo xung đột, giữ r2 làm lịch sử, tạo r3 dùng v2 và xác nhận lại. Nếu bản đã chốt trước khi nguồn đổi, chuyển sang quy trình rà soát bản sau chốt, không ghi đè.
3. **Given** `ISS-D/1` không đổi và lần giao đầu thất bại, **When** giao lại cho D1 qua K sau khi kiểm tra điều kiện hiện tại đạt, **Then** dùng lại đúng tệp bất biến, lưu lần giao mới và bằng chứng kiểm tra, không tăng phiên bản nội dung chỉ vì giao lại.
4. **Given** quyết định giao cũ chỉ dành cho D1, **When** chọn D2, **Then** tạm giữ giao, ghi yêu cầu đổi người nhận, đánh giá phạm vi và lập quyết định giao mới nếu đủ điều kiện. Nếu việc đổi người nhận làm thay đổi tài liệu được cung cấp, tạo lần sửa/gói mới, xác nhận và chốt bản mới; không kế thừa tự động quyết định cũ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một yêu cầu có thể có nhiều lần sửa nhưng chỉ một bản phát hành đã giao? Lần giao nằm ở cấp đối tượng nào?
2. Quyền đọc nguồn, quyền xác nhận và quyền cho phép giao khác nhau ở quyết định nào?
3. Giá trị kiểm tra toàn vẹn có chứng minh người xác nhận có thẩm quyền không? Còn cần bằng chứng gì?
4. Mẫu bị ngừng dùng có làm cho tệp đã phát hành tự đổi hoặc bị xóa không? Vì sao?
5. Vì sao không đếm hai lịch hẹn trùng thành hai lượt và hai phiên bản kết quả thành hai dịch vụ?
6. Khi chỉ một phần gói được chấp thuận, có được giao cả gói rồi giải thích sau không? Nếu cho phép cung cấp một phần thì cần làm gì?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Lần sửa ghi các bước làm lại gói, còn chỉ bản đủ điều kiện mới được chốt và được phép giao. Lần giao tham chiếu một bản phát hành cụ thể, không chỉ tham chiếu yêu cầu; vì vậy nhiều lần sửa không đồng nghĩa nhiều bản đã giao.
2. Quyền đọc cho phép truy cập dữ liệu trong phạm vi; quyền xác nhận chịu trách nhiệm về phần được giao trên lần sửa cụ thể; quyền giao đánh giá người nhận, kênh và điều kiện cung cấp của bản đã chốt. Một quyền không tự sinh hai quyền còn lại vì các trách nhiệm khác nhau.
3. Không. Nó giúp phát hiện tệp có khác với tệp đã ghi nhận hay không; cần thêm danh tính, vai trò và phân công còn phù hợp tại lúc xác nhận, bản/ phần đã xem, thời điểm, kết quả và nhật ký để chứng minh hành động có trách nhiệm.
4. Không. Ngừng dùng điều chỉnh khả năng chọn mẫu cho lần chốt tiếp theo theo chính sách; tệp bất biến và lịch sử cũ phải còn truy được. Nếu cần xử lý bản đã phát hành, người có thẩm quyền mở quy trình rà soát riêng, không tự ghi đè hoặc xóa.
5. Lịch hẹn là kế hoạch, còn lượt là phục vụ thực tế; kết quả có phiên bản nhưng chỉ định dịch vụ vẫn có định danh riêng. Đếm theo số lịch hoặc phiên bản sẽ làm sai phạm vi cung cấp và có thể làm sai đối chiếu viện phí.
6. Không, phần chưa được xác nhận vẫn chưa đạt điều kiện. Nếu chính sách cho phép cung cấp một phần, duyệt phạm vi mới rõ ràng, tạo gói tương ứng và ghi giới hạn phần được cung cấp; cách này tránh gây hiểu nhầm rằng người nhận đã nhận toàn bộ hồ sơ ban đầu.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt được mã yêu cầu, lần sửa gói, bản phát hành và lần giao; không dùng một mã thay tất cả trạng thái.
- [ ] Mỗi bản chốt dẫn đúng mẫu đã duyệt và khoảng hiệu lực tại mốc quy định, có thử đúng thời điểm chuyển mẫu.
- [ ] Danh mục nguồn ghi đủ mã, phiên bản và liên kết lượt; không coi lịch hẹn hủy hoặc chỉ định hủy là kết quả hoàn tất.
- [ ] Mỗi xác nhận gắn đúng cá nhân, vai trò, phân công, phần nội dung, lần sửa và thời điểm; không sao chép dấu duyệt khi đổi mẫu/nguồn.
- [ ] Đã thử nguồn đổi trước chốt và sau chốt, có trạng thái giữ và trách nhiệm xử lý xung đột, không ghi đè lịch sử.
- [ ] Lấy lại bản đã phát hành trả đúng tệp bất biến và đối chiếu bằng chứng toàn vẹn, không dựng từ nguồn hiện tại.
- [ ] Quyết định giao ghi đúng bản, phạm vi, người nhận và kênh; đổi người nhận bắt buộc được rà soát lại.
- [ ] Giao thất bại và giao lại có các lần giao riêng; xử lý lặp thao tác chốt không tạo bản trùng ngoài chủ đích.
- [ ] Bảng đối chiếu tách rõ nghĩa vụ, số tiền đã nhận, hoàn và còn phải thu cho người bệnh/bảo hiểm; tư cách trả tiền không mở rộng quyền xem.
- [ ] Tất cả ví dụ dùng định danh giả lập, nội dung chuyên môn đóng; quy tắc cơ sở và giả định được nhận diện, không diễn giải thành tư vấn pháp lý hay chẩn đoán/điều trị.

## Ghi nhớ

Quy trình mẫu theo phiên bản chỉ thực sự kiểm soát được khi cơ sở biết **ai chịu trách nhiệm xác nhận nội dung cụ thể** và **xác nhận đó đang gắn với bản nào**. Biểu mẫu đẹp hoặc có đủ chỗ ký chưa đáp ứng được hai yêu cầu này.

## Tài liệu tham khảo

Các nguồn sau được dùng để đối chiếu khái niệm tài liệu, phiên bản và nguồn gốc; không được coi là quy trình bắt buộc cho mọi cơ sở:

- [HL7 FHIR R4 — DocumentReference](https://hl7.org/fhir/R4/documentreference.html): mô tả metadata của tài liệu, tác giả, bên xác thực, đơn vị quản lý và quan hệ giữa các tài liệu. Khi tích hợp cần phân biệt trạng thái bản tham chiếu với trạng thái tài liệu. Các mã nội bộ trong bài không phải ánh xạ FHIR có sẵn.
- [HL7 FHIR R4 — Composition](https://hl7.org/fhir/R4/composition.html): cung cấp khái niệm tập hợp nội dung có ngữ cảnh và người xác nhận; một Composition riêng lẻ chưa cấu thành tài liệu FHIR đầy đủ. Bài chỉ vận dụng sự tách biệt giữa nội dung đang xử lý và bản tài liệu được chốt, không yêu cầu dùng FHIR làm định dạng xuất.
- [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): hỗ trợ mô tả chủ thể, hoạt động và đầu vào tạo hoặc sửa một phiên bản. Nguồn gốc tạo nội dung và nhật ký ai đã xem hoặc giao là hai nhu cầu liên quan nhưng khác nhau; không dùng một tên tài khoản trong tệp để thay cho cả hai.

