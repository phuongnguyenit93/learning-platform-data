# Quyền nhà thuốc đối với đơn thuốc và thông tin cấp phát cần thiết

> **Trọng tâm bài học:** phân tích quyền nhà thuốc theo đơn được giao, phiên bản hiện hành và dữ liệu thật sự cần cho việc cấp phát. **Nguyên tắc cốt lõi:** quyền xem đơn không phải quyền xem toàn bộ bệnh án, còn xác nhận cấp phát không phải xác nhận mọi bên đã thanh toán xong.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả, đơn thuốc và phiếu cấp phát khi xác định phạm vi truy cập.
- Thiết kế ma trận quyền theo vai trò, cơ sở, nhiệm vụ và trạng thái đối tượng, có kiểm tra lại lúc xác nhận.
- Kiểm chứng việc ngăn cấp trùng, xử lý phiên bản đơn thay đổi và gộp hồ sơ mà không mở rộng quyền ngoài nhiệm vụ.
- Tính phần người bệnh chờ hoàn và phần bảo hiểm cần điều chỉnh khi hủy phần chưa giao đã thu tiền.
- Viết tiêu chí nghiệm thu về điều chỉnh có lưu vết, xuất dữ liệu và thu hồi quyền bằng dữ liệu giả lập.

Nhà thuốc cần đủ thông tin để xác định đúng người nhận, tiếp nhận đúng đơn đang có hiệu lực, ghi nhận phần đã cấp và giải thích được khoản tiền liên quan. Điều đó không đồng nghĩa với quyền mở toàn bộ hồ sơ người bệnh. Một thiết kế quyền phù hợp phải trả lời đồng thời: **ai đang thao tác, thay mặt đơn vị nào, phục vụ công việc nào, được xem phần nào và được thay đổi trạng thái nào**.

Bài học tập trung vào phân tích vận hành và quyền dữ liệu trong cơ sở y tế, từ lượt khám đến đơn thuốc, cấp phát, viện phí và đối chiếu quyền lợi bảo hiểm. Không bàn về lựa chọn thuốc, liều dùng, chẩn đoán hay quyết định điều trị. Mọi mã, tên và số tiền dưới đây đều là giả lập. Các quy tắc quyền là mô hình minh họa cần được cơ sở phê duyệt, không phải khẳng định về quy định pháp luật áp dụng cho mọi nơi.

## 1. Nhà thuốc tham gia ở đâu trong dòng nghiệp vụ?

Một dòng nghiệp vụ rút gọn có thể là:

```mermaid
flowchart TD
    A["Hồ sơ người bệnh"] --> B["Lượt khám"]
    B --> C["Đơn đã phát hành và phiên bản"]
    C --> D{"Đúng quyền và đủ điều kiện?"}
    D -->|Không| E["Từ chối hoặc chờ làm rõ theo lý do"]
    D -->|Có| F["Giữ chỗ phần được phép cấp"]
    F --> G{"Kiểm tra lại quyền, phiên bản và phần còn lại"}
    G -->|Đã thay đổi| E
    G -->|Hợp lệ| H["Xác nhận giao nhận và ghi phiếu cấp"]
    H --> I["Cập nhật phần đã cấp và phần còn lại"]
    I --> K["Đối chiếu tiền theo từng bên chịu"]
```

Lịch hẹn giúp tổ chức việc đến khám nhưng không phải căn cứ tự thân để cấp thuốc. Chỉ định xét nghiệm, kết quả và đơn thuốc là những đối tượng khác nhau. Nhà thuốc có thể cần một phần thông tin liên quan đến đơn, nhưng không vì các đối tượng cùng nằm trong một lượt khám mà được xem tất cả.

### 1.1. Phân biệt các đối tượng cần quản lý

| Đối tượng | Câu hỏi nghiệp vụ mà đối tượng trả lời | Quyền nhà thuốc điển hình |
|---|---|---|
| Hồ sơ người bệnh | Đây là người nào, định danh chuẩn hiện tại là gì? | Xem bộ định danh tối thiểu để đối chiếu người nhận; không sửa nhân khẩu học |
| Lịch hẹn | Người bệnh dự kiến đến đâu, vào thời điểm nào? | Thường không cần xem; không dùng lịch hẹn để suy ra đơn có hiệu lực |
| Lượt khám | Đợt tiếp nhận nào sinh ra đơn? | Xem mã lượt, cơ sở, đơn vị phụ trách và trạng thái liên quan; không mở toàn bộ diễn biến khám |
| Chỉ định dịch vụ | Dịch vụ nào được yêu cầu thực hiện? | Chỉ xem liên kết cần thiết cho công việc được giao; không sửa hay hủy chỉ định |
| Kết quả dịch vụ | Nội dung nào được trả, phiên bản nào đang có hiệu lực? | Mặc định không mở toàn bộ; nếu được phép thì xem phần liên quan đã phê duyệt, có phiên bản |
| Đơn thuốc | Người có thẩm quyền đã phát hành nội dung gì và phiên bản nào đang có hiệu lực? | Xem đơn đủ nội dung phục vụ cấp phát trong phạm vi được giao; không sửa nội dung nguồn |
| Phiếu cấp phát | Nhà thuốc đã giao phần nào, cho ai, lúc nào? | Tạo và cập nhật theo trạng thái được phép; không xóa lịch sử đã hoàn tất |
| Khoản phải thu và quyền lợi bảo hiểm | Ai chịu khoản nào, đã thu hay còn chờ đối chiếu? | Xem phần tiền của thuốc liên quan; không mặc nhiên xem toàn bộ viện phí |

Ví dụ: mã lịch hẹn `HEN-G104`, mã lượt khám `LK-G104`, mã đơn `DT-G104` và mã phiếu cấp `CP-G104` không được dùng thay thế cho nhau. Một người bệnh có thể có nhiều lịch hẹn, nhiều lượt khám; một lượt có thể có nhiều đơn hoặc nhiều phiên bản đơn; một đơn có thể được cấp qua nhiều phiếu nếu quy trình cho phép cấp một phần.

### 1.2. Phạm vi nhà thuốc nội bộ và nhà thuốc ngoài cơ sở

- **Nhà thuốc nội bộ:** có thể được phân công xử lý đơn trong cơ sở hoặc cụm cơ sở xác định. Tài khoản cùng hệ thống không mặc nhiên có quyền trên mọi chi nhánh.
- **Nhà thuốc ngoài cơ sở:** chỉ nhận gói dữ liệu cần thiết của đơn được chuyển hợp lệ. Không được suy ra quyền tìm kiếm hồ sơ, xem lịch sử khám hoặc mở các kết quả không nằm trong phạm vi chuyển giao.
- **Đơn chuyển từ cơ sở khác:** phải có cách kiểm tra nguồn, trạng thái và phiên bản theo quy trình đã thống nhất. Nếu chưa xác minh được thì đưa vào hàng chờ, không tự coi bản chụp hay bản in cũ là bằng chứng về hiệu lực hiện tại.

Người phân tích cần xác định rõ nhà thuốc là đơn vị nào, quyền áp dụng cho cơ sở nào và bằng cách nào chứng minh đơn thuộc hàng đợi công việc của đơn vị đó.

## 2. Bộ dữ liệu tối thiểu để cấp phát

“Thông tin cần thiết” phải được mô tả thành trường dữ liệu và mục đích sử dụng, không dừng ở câu “nhà thuốc được xem hồ sơ”.

| Nhóm dữ liệu | Thông tin có thể cần | Giới hạn phải thể hiện |
|---|---|---|
| Đối chiếu người nhận | Mã người bệnh chuẩn, tên hiển thị, một hoặc hai yếu tố đối chiếu đã được cơ sở chọn | Không tìm người chỉ bằng tên; không hiển thị định danh đầy đủ nếu phần che bớt đã đủ cho công việc |
| Nguồn đơn | Mã đơn, mã lượt, đơn vị phát hành, người phát hành, thời điểm phát hành, trạng thái và phiên bản | Hiển thị rõ bản hiện hành; bản cũ chỉ đọc trong lịch sử nếu được phép |
| Nội dung đơn | Các dòng thuốc và hướng dẫn đã được người có thẩm quyền phát hành, ghi chú dành cho cấp phát | Không cho phép nhà thuốc tự sửa nội dung kê đơn; bài học không mô phỏng chỉ dẫn sử dụng thuốc |
| Thông tin liên quan an toàn đã xác thực | Các cảnh báo hoặc thông tin liên quan được cơ sở phê duyệt cho vai trò dược sĩ | Không biến nhãn cảnh báo thành quyền xem toàn bộ bệnh án; ghi rõ nguồn và thời điểm cập nhật |
| Tiến độ cấp | Phần được phép cấp, phần đã cấp, phần còn lại, nơi đang giữ chỗ xử lý, lý do tạm dừng | Không tính phần còn lại chỉ từ màn hình cũ; cần đối chiếu giao dịch đã hoàn tất và đang giữ chỗ |
| Giao nhận | Người giao, người nhận hoặc đại diện hợp lệ, thời điểm và chứng từ giao nhận cần thiết | Không thu thêm giấy tờ hoặc ảnh nếu không có mục đích và căn cứ trong quy trình |
| Tiền thuốc | Giá trị dòng liên quan, phần người bệnh chịu, phần bên bảo hiểm hoặc bên khác chịu, trạng thái thu và đối chiếu | Không cho người cấp phát thay đổi mức quyền lợi hoặc tự ghi đã được bảo hiểm chấp nhận |

Một số thông tin sức khỏe có thể cần cho dược sĩ trong quy trình được giao. Cơ sở phải xác định riêng trường nào thực sự cần, ai được xem và khi nào. Không áp dụng cách “ẩn hết thông tin sức khỏe” khiến người có trách nhiệm không làm được việc; cũng không dùng mục tiêu an toàn để cấp quyền rộng không giới hạn.

**Quy tắc trình bày:** trong một đơn đã được phép mở, nếu người dùng không có quyền xem một trường, hệ thống thể hiện “Không được cấp quyền xem”, không giả thành giá trị rỗng hoặc “không có dữ liệu”. Nếu được phép biết có cảnh báo liên quan nhưng chi tiết bị hạn chế, cần có đường chuyển người có thẩm quyền xử lý. Với đối tượng hoàn toàn ngoài phạm vi, không tiết lộ cả sự tồn tại hoặc trạng thái hạn chế của đối tượng. Người dùng không được tự kết luận rằng không có cảnh báo.

## 3. Phân vai, phạm vi và quyền thay đổi

Tên chức danh chưa đủ để quyết định quyền. Hai dược sĩ có thể khác nhau về cơ sở công tác, ca trực, nhiệm vụ được giao và tình trạng tài khoản. Một quyền hiệu lực nên phụ thuộc ít nhất vào:

```text
Vai trò được phê duyệt
+ Đơn vị/cơ sở được phân công
+ Quan hệ với đơn hoặc hàng đợi công việc
+ Mục đích sử dụng
+ Trạng thái, phiên bản của đối tượng
+ Thời hạn và tình trạng tài khoản
= Tập thao tác được cho phép
```

Hệ thống phải kiểm tra quyền khi đọc, khi ghi và khi xác nhận giao dịch, không chỉ ẩn nút trên giao diện. Tải tệp, in, tìm kiếm, truy xuất qua tích hợp và thao tác hàng loạt cũng cần kiểm tra cùng phạm vi.

### 3.1. Ma trận quyền minh họa

Ký hiệu: **X** = xem có giới hạn; **T** = thực hiện trong phạm vi được giao; **—** = không có quyền mặc định. Đây không phải mẫu áp dụng nguyên trạng cho mọi cơ sở.

| Nghiệp vụ/dữ liệu | Dược sĩ phụ trách | Nhân viên hỗ trợ cấp phát | Thu ngân | Bộ phận phát hành đơn | Quản trị kỹ thuật |
|---|---|---|---|---|---|
| Bộ định danh tối thiểu và đơn đang xử lý | X | X, theo nhiệm vụ | X, phần đối chiếu thanh toán | X, theo quyền chuyên môn | — |
| Thông tin sức khỏe liên quan được duyệt | X | — hoặc phần hẹp đã duyệt | — | X, theo quyền chuyên môn | — |
| Tạo phiếu cấp ở trạng thái nháp | T | T nếu được phân công | — | — | — |
| Xác nhận giao thuốc | T | Theo quy trình phân quyền và giám sát đã phê duyệt | — | — | — |
| Sửa nội dung đơn đã phát hành | — | — | — | Theo quy trình sửa đổi có phiên bản | — |
| Ghi tiền đã thu, hoàn tiền | — | — | T, đúng quyền tài chính | — | — |
| Quyết định quyền lợi bảo hiểm | — | — | —, chỉ xử lý phần được giao | — | — |
| Xem toàn bộ hồ sơ và mọi kết quả | — | — | — | Không mặc nhiên; theo phạm vi riêng | — |
| Cấu hình tài khoản, thu hồi phiên | — | — | — | — | T; không kéo theo quyền đọc dữ liệu bệnh án |

Quyết định quyền lợi thuộc bộ phận hoặc hệ thống có thẩm quyền theo mô hình của cơ sở. Người cấp phát chỉ sử dụng kết quả đó để thực hiện quy trình. Quyền in nhãn, in chứng từ và xuất danh sách cần được tách riêng khỏi quyền xem trên màn hình.

### 3.2. Không gộp các quyền “sửa” thành một

Cần phân biệt:

1. Sửa phiếu cấp **nháp**, chưa giao nhận.
2. Xác nhận phiếu **đã cấp**.
3. Ghi một giao dịch điều chỉnh/hoàn trả liên kết phiếu cũ.
4. Đề nghị bên phát hành **sửa đơn**.
5. Ghi nhận thay đổi **công nợ hoặc khoản hoàn tiền**.

Năm việc này có chủ thể chịu trách nhiệm, điều kiện và dấu vết khác nhau. Quyền số 1 không kéo theo các quyền còn lại. Nhà thuốc có thể gửi yêu cầu làm rõ nội dung đơn nhưng không chỉnh đơn thay người phát hành; cũng không sửa kết quả xét nghiệm hoặc hồ sơ định danh để “cho khớp” với đơn.

## 4. Luồng xử lý và các điểm kiểm soát

### Bước 1: Nhận đơn đúng phạm vi

Nhân viên mở đơn từ hàng đợi được phân công hoặc tra cứu bằng mã đơn hợp lệ. Hệ thống kiểm tra cơ sở, trạng thái tài khoản và phạm vi đơn. Tìm không thấy và không có quyền xem cần có thông báo phù hợp, không làm lộ thông tin người bệnh ngoài phạm vi.

Đối chiếu người nhận bằng các yếu tố đã quy định. Cùng tên không có nghĩa là cùng người. Nếu người nhận là đại diện, áp dụng quy trình xác nhận đại diện; không tự thay người bệnh trên đơn.

### Bước 2: Kiểm tra bản hiện hành và các điều kiện nghiệp vụ

Màn hình phải cho biết đơn đã phát hành hay còn nháp, đã bị thay thế hay thu hồi, có phiếu đã cấp hay chưa, còn phần nào được xử lý, và có trở ngại về dữ liệu hoặc thanh toán cần giải quyết không. Dữ liệu tiền có thể là tạm tính; “đã duyệt nội bộ” không nhất thiết là “bảo hiểm đã chấp nhận thanh toán”.

Nếu có thông tin cần làm rõ, chuyển đơn sang **chờ làm rõ** với lý do, người tiếp nhận và bước tiếp theo. Đây là trạng thái xử lý cấp phát, không phải thao tác hủy đơn nguồn. Chỉ bộ phận có thẩm quyền mới giải quyết nội dung thuộc trách nhiệm của mình.

### Bước 3: Giữ chỗ xử lý, tránh hai nơi cấp cùng phần

Khi hai quầy cùng mở `DT-G104`, quyền xem đồng thời có thể được chấp nhận. Tuy nhiên, việc tạo giao dịch giữ chỗ hoặc xác nhận cấp phải bảo đảm không vượt phần còn lại. Cần quy định:

- Khi nào một phần của đơn được giữ chỗ, ai được giải phóng và khi nào hết hạn.
- Phiếu nháp có chiếm phần còn lại hay không; không để người dùng phải đoán.
- Cách xử lý khi một quầy mất kết nối hoặc giữ chỗ hết hạn trước lúc xác nhận.
- Khi người dùng bấm xác nhận lại, hệ thống nhận ra cùng một giao dịch, không tạo hai lần cấp.

Nếu dữ liệu đã thay đổi sau lúc mở màn hình, từ chối xác nhận dựa trên bản cũ và yêu cầu tải lại trạng thái. Không sử dụng cách “ai bấm trước thì ghi đè người sau”.

### Bước 4: Ghi nhận giao nhận

Trước khi hoàn tất, kiểm tra lại người nhận, đơn/phiên bản, phần được phép cấp, quyền xác nhận và điều kiện tài chính theo chính sách cơ sở. Ghi người thao tác, thời điểm, phạm vi giao nhận và chứng từ cần thiết. Không dùng tài khoản chung cho cả quầy.

Đã giao nhận là một sự kiện có trách nhiệm, không chỉ là nút đổi màu. Nếu bước ghi nhận bị lỗi sau khi đã giao thực tế, phải có luồng đối soát có người chịu trách nhiệm; không tự tạo lại một phiếu mới khi chưa kiểm tra giao dịch cũ.

### Bước 5: Đối chiếu và đóng phần việc

Cập nhật phần đã cấp, phần còn lại và trạng thái tổng hợp của đơn. Chuyển thông tin cần thiết sang viện phí và đối chiếu bảo hiểm. Hoàn tất cấp phát không tự động có nghĩa là mọi bên đã thanh toán xong.

Nếu còn phần chưa cấp, ghi rõ lý do và cách xử lý tiếp theo theo quy trình cơ sở. Không đổi “cấp một phần” thành “đã cấp đủ” để đóng hàng đợi.

## 5. Tách trạng thái đơn, cấp phát và tiền

Một lỗi mô hình phổ biến là dùng một trường `hoàn tất` cho mọi thứ. Cần ít nhất ba chiều độc lập:

| Chiều trạng thái | Ví dụ trạng thái | Câu hỏi cần trả lời |
|---|---|---|
| Đơn nguồn | Nháp, đã phát hành, bị thay thế, bị thu hồi | Đây có phải căn cứ hiện hành được phép xử lý không? |
| Cấp phát | Chưa xử lý, chờ làm rõ, đang giữ chỗ, đã cấp một phần, đã cấp đủ, có điều chỉnh | Thực tế đã giao phần nào, còn phần nào? |
| Tài chính | Chưa xác định, tạm tính, chờ thu, đã thu phần người bệnh, chờ đối chiếu, đã đối chiếu, chờ hoàn, đã hoàn | Ai còn phải trả, trả cho ai và khoản nào đã hoàn tất? |

Các trạng thái cấp phát tổng hợp phải được tính từ giao dịch còn hiệu lực, không được sửa tùy ý. Một phiếu đã hoàn tất không quay về nháp chỉ để sửa dữ liệu. Giao dịch điều chỉnh phải trỏ về phiếu gốc và giữ lại dấu vết trước đó.

### Khi đơn bị thay thế trong lúc nhà thuốc đang xử lý

Ví dụ, dược sĩ mở `DT-G104` phiên bản 1. Trước khi giao nhận, bên phát hành đưa ra phiên bản 2 và đánh dấu phiên bản 1 đã bị thay thế. Lần xác nhận trên phiên bản 1 phải bị chặn. Phiếu nháp được giữ lại làm dấu vết và chuyển về chờ xử lý lại, thay vì âm thầm chuyển nội dung sang phiên bản 2.

Nếu phiên bản 1 đã có một phần được cấp, phiên bản mới phải liên kết được phần lịch sử đó. Không tạo “đơn mới hoàn toàn chưa cấp gì” rồi để cấp lại toàn bộ. Người có thẩm quyền giải quyết phần tiếp theo; hệ thống chỉ bảo đảm liên kết và ngăn giao dịch mâu thuẫn.

## 6. Dữ liệu tiền thuốc và phần từng bên chịu

Nhà thuốc cần thấy số tiền liên quan đến phần thuốc đang xử lý, nhưng không nhất thiết cần thấy mọi khoản khám, xét nghiệm hay dịch vụ khác. Các trường tối thiểu nên gồm:

- Giá trị được ghi nhận cho phần thuốc liên quan.
- Phần người bệnh tự trả và trạng thái đã thu/chưa thu.
- Phần bên bảo hiểm hoặc bên thứ ba dự kiến chịu.
- Kết quả xác nhận/đối chiếu và khoản chênh lệch chưa được phân bổ.
- Số tiền đã hoàn và khoản đang chờ hoàn, liên kết chứng từ gốc.

### Ví dụ đối chiếu có số liệu

Trong tình huống giả lập `TC-G104`, giá trị nội bộ ghi nhận của phần thuốc là **600.000 đồng**; phần bảo hiểm vẫn là dự kiến:

| Bên chịu | Khoản phân bổ nội bộ | Tình trạng lúc giao nhận |
|---|---:|---|
| Người bệnh | 180.000 đồng | Đã thu đủ phần người bệnh |
| Bên bảo hiểm | 420.000 đồng | Dự kiến, chờ đối chiếu với bên bảo hiểm |
| Tổng | 600.000 đồng | Cấp phát có thể hoàn tất nếu các điều kiện khác đáp ứng và chính sách cho phép |

Phép kiểm: `180.000 + 420.000 = 600.000`. Không hiển thị “đã thanh toán toàn bộ” chỉ vì đã thu 180.000 đồng. Không cho nhà thuốc tự chuyển 420.000 đồng sang người bệnh khi đối chiếu phát sinh khác biệt. Bộ phận có thẩm quyền phải giải quyết chênh lệch, thông báo và ghi căn cứ theo quy trình.

Các số liệu trên là cơ cấu giả lập, không phải tỷ lệ hưởng bảo hiểm thực tế. Nếu chỉ có số tiền dự kiến thì phải gắn nhãn dự kiến ở từng phần, không trình bày như khoản đã được chấp nhận.

### Hủy phần chưa cấp nhưng đã thu tiền

Giả sử một dòng chưa cấp có giá trị **200.000 đồng**, trong đó người bệnh đã trả **60.000 đồng**, bên bảo hiểm dự kiến chịu **140.000 đồng**. Khi hủy được phê duyệt:

1. Nhà thuốc ghi nhận chưa giao và giải phóng phần giữ chỗ liên quan.
2. Đơn vị có thẩm quyền thực hiện hủy/điều chỉnh đúng đối tượng, giữ nguyên lịch sử đơn và phiếu.
3. Viện phí ghi khoản hoàn người bệnh 60.000 đồng và điều chỉnh yêu cầu thanh toán dự kiến 140.000 đồng.
4. Chỉ đánh dấu **đã hoàn 60.000 đồng** sau khi có bằng chứng giao dịch hoàn thành. Trước đó là **chờ hoàn**.

Không hoàn 200.000 đồng trực tiếp cho người bệnh vì không phải toàn bộ số đó do người bệnh trả. Nếu bên bảo hiểm đã thanh toán thay vì mới dự kiến, cần luồng điều chỉnh tương ứng; không coi như chỉ xóa một yêu cầu chưa gửi.

Nếu thuốc đã được giao thực tế, không dùng luồng “hủy phần chưa cấp”. Phải xử lý theo quy trình hoàn trả/điều chỉnh được cơ sở phê duyệt, tách xác nhận giao nhận, xử lý hàng và xử lý tiền. Bài học không xác định điều kiện chuyên môn để tiếp nhận lại thuốc.

## 7. Những tình huống dễ dẫn đến vượt quyền

### 7.1. Người bệnh có hai hồ sơ trùng

Dữ liệu giả lập:

- Hồ sơ `BN-G201` và `BN-G202` được tiếp nhận xác định là cùng một người.
- `DT-G201` gắn với `BN-G201`; phiếu `CP-G201` đã hoàn tất trước lúc gộp.
- Bộ phận quản lý định danh phê duyệt `BN-G201` là mã chuẩn; `BN-G202` trở thành mã tham chiếu cũ.

Nhà thuốc không tự gộp hồ sơ. Sau thao tác được phê duyệt, tìm bằng mã cũ có thể dẫn về mã chuẩn theo quyền, nhưng vẫn hiển thị được nguồn liên kết và lịch sử gộp cần thiết. Đơn và phiếu cấp không bị nhân đôi, phiếu cũ không biến thành “chưa cấp”. Giữ nguyên mã người bệnh tại thời điểm giao dịch cùng liên kết tới định danh chuẩn hiện tại.

**Điểm phân quyền quan trọng:** quyền trên một hồ sơ trước khi gộp không tự động mở toàn bộ lịch sử của hồ sơ còn lại. Sau gộp phải đánh giá lại phạm vi xem. Khi còn tranh chấp định danh, đưa giao dịch vào hàng chờ xác minh, không sửa tên hoặc ngày sinh trên đơn để vượt qua kiểm tra.

### 7.2. Đặt trùng lịch hoặc tiếp nhận hai lượt

Hai lịch `HEN-G301` và `HEN-G302` cùng liên quan một người không tạo ra quyền cấp hai lần. Lịch hẹn trùng được bộ phận đặt lịch xử lý; nhà thuốc đối chiếu đơn, phiên bản, lượt khám nguồn và giao dịch cấp phát.

Nếu hai lượt đều có đơn riêng nhưng hệ thống báo nghi trùng, không tự gộp hay hủy đơn vì trông giống nhau. Nhà thuốc gửi yêu cầu làm rõ đến bộ phận phát hành và giữ trạng thái chờ. Trường hợp này kiểm chứng rằng quyền đặt lịch, quản lý lượt và cấp phát được tách biệt.

### 7.3. Kết quả dịch vụ được điều chỉnh sau khi đơn phát hành

Giả sử kết quả `KQ-G401` phiên bản 1 đã được thay bằng phiên bản 2. Nhà thuốc không được sửa kết quả, không tự điều chỉnh đơn và không được thông báo rằng phiên bản cũ chưa từng tồn tại.

Theo phạm vi đã phê duyệt, hệ thống có thể hiển thị: kết quả liên quan đã thay đổi, thời điểm thay đổi, người/bộ phận xử lý và yêu cầu rà soát. Nếu nội dung kết quả không nằm trong quyền xem, chỉ hiển thị thông báo nghiệp vụ đủ để chuyển việc. Khi chính sách quy định tạm dừng, chặn bước xác nhận cấp và đưa về người có thẩm quyền làm rõ. Không tự suy luận quyết định chuyên môn từ phiên bản kết quả mới.

Với phiếu đã cấp trước khi điều chỉnh, giữ nguyên lịch sử và tạo nhiệm vụ xử lý tiếp theo có người nhận, thời hạn và trạng thái. Không sửa hồi tố phiếu để khiến nó có vẻ đã căn cứ vào phiên bản mới.

### 7.4. Nhân viên chuyển ca, nghỉ việc hoặc đổi cơ sở

Quyền cấp phát phải hết hiệu lực theo thời hạn/phân công. Đơn đang giữ chỗ cần có cơ chế bàn giao có dấu vết, không chuyển bằng cách chia sẻ mật khẩu. Khi thu hồi quyền, phải ngăn cả xác nhận đang mở trên màn hình cũ và truy xuất tiếp qua phiên làm việc cũ.

Quyền quản trị tài khoản không nên đồng thời cho phép đọc nội dung bệnh án. Khi cần hỗ trợ kỹ thuật, ưu tiên dữ liệu giả lập hoặc thông tin đã che phù hợp với vấn đề; không xuất cả hồ sơ người bệnh để giải thích một lỗi màn hình.

### 7.5. Truy cập ngoại lệ

Nếu cơ sở cho phép truy cập ngoại lệ, phải định nghĩa người được dùng, trường hợp được dùng, phạm vi dữ liệu, lý do bắt buộc, thời hạn và người kiểm tra sau đó. Không coi nút “khẩn cấp” là quyền xem mọi thứ hoặc quyền sửa đơn, sửa tiền. Một quyền đọc ngoại lệ không cho phép bỏ qua điều kiện xác nhận cấp phát.

## 8. Lưu vết, in ấn và chuyển giao dữ liệu

### 8.1. Nhật ký cần giải thích được điều gì?

Đối với hành động nhạy cảm, nhật ký phải cho phép trả lời:

- Tài khoản nào, trong vai trò và đơn vị nào, đã tác động lên đối tượng nào?
- Là xem, in, xuất, tạo phiếu, xác nhận, điều chỉnh hay truy cập ngoại lệ?
- Hành động diễn ra lúc nào, trên phiên bản đơn nào, với kết quả thành công hay bị từ chối?
- Lý do và căn cứ phê duyệt là gì, nếu hành động cần phê duyệt?
- Phiếu điều chỉnh liên kết phiếu gốc nào; giá trị trước/sau được lưu ở đâu theo quyền kiểm tra?

Không đưa nguyên nội dung sức khỏe hoặc định danh đầy đủ vào mọi dòng nhật ký. Có thể tham chiếu mã đối tượng và bản ghi chi tiết được bảo vệ riêng. Người được xem nhật ký cũng phải có phạm vi quyền; quyền kiểm tra truy cập không tự động cho phép xem toàn bộ nội dung hồ sơ.

### 8.2. Dữ liệu rời màn hình vẫn phải đúng phạm vi

Bản in phục vụ giao nhận không nên chứa lịch sử khám không liên quan. Tệp xuất báo cáo cấp phát nên dùng mã và các trường cần cho đối chiếu; không thêm thông tin nhạy cảm “phòng khi cần”. Kênh chuyển đơn cho nhà thuốc ngoài cơ sở phải xác định người nhận, phạm vi, mục đích và cơ chế xử lý khi chuyển sai.

Ghi nhận số lần in lại và phân biệt bản in với trạng thái hiện hành trên hệ thống. Không coi bản in cũ là quyền bỏ qua kiểm tra đơn đã bị thay thế hay thu hồi. Quy định lưu giữ, hủy bản in và thời hạn dữ liệu cần được cơ sở xác nhận theo bối cảnh áp dụng.

## 9. Bộ tình huống kiểm chứng quyền và luồng

Dùng dữ liệu giả lập hoàn toàn, tài khoản thử nghiệm riêng và không kết nối giao dịch thật. Mục tiêu kiểm chứng là quan hệ dữ liệu, trạng thái, phạm vi xem và dấu vết; không kiểm chứng nội dung điều trị.

| Mã | Dữ kiện và hành động thử | Kết quả nghiệp vụ mong đợi |
|---|---|---|
| KT-01 | Dược sĩ cơ sở `CS-G01` mở đơn đang được giao cho cơ sở này | Xem được bộ dữ liệu cần thiết; không tự mở mọi lượt khám trước đó |
| KT-02 | Cùng tài khoản mở đơn của `CS-G02`, không có phân công liên cơ sở | Bị từ chối; không lộ chi tiết người bệnh trong thông báo |
| KT-03 | Thu ngân mở màn hình thu phần tiền thuốc | Thấy định danh tối thiểu và tiền liên quan; không thấy ghi chú sức khỏe dành riêng dược sĩ |
| KT-04 | Nhân viên hỗ trợ thử sửa nội dung đơn đã phát hành | Bị chặn; vẫn có đường tạo yêu cầu làm rõ theo quyền |
| KT-05 | Hai quầy cùng xác nhận phần còn lại của một đơn | Chỉ giao dịch hợp lệ được ghi nhận; phần đã cấp và giữ chỗ không vượt phần được phép |
| KT-06 | Bấm lại xác nhận sau lỗi phản hồi mạng | Nhận lại kết quả giao dịch đã có hoặc trạng thái cần đối soát; không sinh phiếu trùng |
| KT-07 | Phiên bản 1 bị thay thế sau lúc quầy mở đơn nhưng trước xác nhận | Chặn xác nhận bản cũ, giữ lịch sử và yêu cầu tải lại/làm rõ |
| KT-08 | Có hai lịch hẹn cho một người, một đơn hợp lệ đã cấp đủ | Không tạo quyền cấp thêm từ lịch hẹn thứ hai |
| KT-09 | Gộp hai hồ sơ trong ví dụ `BN-G201`/`BN-G202` | Đơn và phiếu không nhân đôi; mã cũ tra được theo quy trình; không tự mở rộng quyền lịch sử |
| KT-10 | Hủy dòng chưa cấp đã thu 60.000 đồng của người bệnh | Chờ hoàn 60.000 đồng, điều chỉnh 140.000 đồng dự kiến bảo hiểm; không xóa chứng từ gốc |
| KT-11 | Kết quả liên quan có phiên bản điều chỉnh | Giữ phiên bản cũ; gửi đúng nhiệm vụ rà soát; nhà thuốc không sửa kết quả hoặc đơn |
| KT-12 | Tài khoản bị thu hồi quyền khi đang mở phiếu nháp | Lần đọc/xác nhận tiếp theo bị kiểm tra lại; không dùng màn hình cũ để tiếp tục |
| KT-13 | Người chỉ có quyền xem thử xuất toàn bộ dữ liệu | Bị từ chối nếu chưa được cấp quyền xuất; phạm vi xuất không vượt phạm vi xem hợp lệ |
| KT-14 | Trong đơn được phép mở, trường cảnh báo bị hạn chế quyền xem | Nếu được phép biết trạng thái hạn chế, hiển thị trạng thái đó và cách chuyển người có quyền; không diễn giải là không có cảnh báo |

Khi ghi bằng chứng kiểm thử, lưu vai trò, cơ sở, đối tượng, phiên bản, trạng thái trước/sau và nhật ký liên quan. Một ảnh chụp màn hình “không thấy nút” chưa chứng minh hệ thống đã chặn được thao tác bằng các kênh khác.

## 10. Sản phẩm mẫu: đặc tả quyền cho một lần cấp phát

### Bối cảnh và đầu vào

Ca giả lập độc lập `CA-G601` tại `CS-G01`: dược sĩ `DS-G601` được giao xử lý đơn `DT-G601` phiên bản 1, thuộc người bệnh `BN-G601` và lượt `LK-G601`. Đơn đã phát hành, chưa bị thu hồi, chưa có phiếu hoàn tất; phần đang xét chỉ mang mã dòng `TH-G601`, không mô phỏng thuốc hoặc hướng dẫn sử dụng. Thu ngân `TN-G601` đã ghi thu **180.000 đồng** của người bệnh, bên bảo hiểm dự kiến chịu **420.000 đồng**, tổng tạm phân bổ **600.000 đồng**. Quy tắc cơ sở giả lập cho phép giao nhận sau khi đã thu đủ phần người bệnh, dù phần bảo hiểm còn chờ đối chiếu; đây không phải chính sách bảo hiểm thực tế.

Nhân viên hỗ trợ `HT-G601` chỉ được chuẩn bị phiếu nháp theo nhiệm vụ, không được xác nhận giao nhận hoặc mở kết quả dịch vụ. Mọi tài khoản nêu ở đây là tài khoản thử nghiệm, chỉ có quyền tại `CS-G01`.

### Đầu ra bàn giao: bộ quy tắc và tiêu chí nghiệm thu

| Mã | Điều kiện kiểm tra | Quyết định và trạng thái phải ghi | Bằng chứng tối thiểu |
|---|---|---|---|
| QT-01 | Tài khoản hiệu lực, đúng cơ sở và đơn thuộc nhiệm vụ | Cho xem định danh tối thiểu, nguồn đơn, phần cấp và tiền liên quan; không mở rộng sang mọi kết quả | Tài khoản, cơ sở, mục đích, đối tượng và quyết định quyền |
| QT-02 | Sai cơ sở, hết phân công hoặc không có quyền hành động | Từ chối thao tác; không trả chi tiết đơn hay người bệnh trong thông báo | Quyết định từ chối và mã lý do trong nhật ký được bảo vệ |
| QT-03 | `HT-G601` chuẩn bị phiếu trong phạm vi được giao | Cho lưu nháp; từ chối xác nhận giao nhận và xem kết quả | Phiếu nháp cùng người tạo; các hành động bị từ chối |
| QT-04 | Bản 1 còn hiện hành, phần xét chưa cấp, chưa có giữ chỗ xung đột | Tạo giữ chỗ `GC-G601` cho `DS-G601`; không sửa đơn nguồn | Mã giữ chỗ, phần được giữ, chủ thể, thời hạn theo cấu hình |
| QT-05 | Xác nhận trong lúc quyền, bản đơn, giữ chỗ và điều kiện tiền vẫn hợp lệ | Ghi một phiếu `CP-G601` gắn bản 1, đánh dấu phần đã giao; cập nhật phần còn lại trong cùng giao dịch nghiệp vụ nhất quán | Người giao/nhận hợp lệ, mốc giao nhận, mã giao dịch `GD-G601`, liên kết đơn và chứng từ |
| QT-06 | Gửi lại đúng yêu cầu `GD-G601` sau lỗi phản hồi | Trả kết quả giao dịch đã có sau kiểm tra quyền; không tạo phiếu mới. Nếu chưa rõ đã ghi hay chưa, chuyển đối soát trước khi làm tiếp | Một phiếu hiệu lực, các lần yêu cầu liên kết cùng mã giao dịch |
| QT-07 | Đơn bị thay thế, giữ chỗ hết hạn hoặc quyền bị thu hồi trước xác nhận | Không ghi nhận cấp mới; giữ nháp và lý do chờ xử lý. Giải phóng/bàn giao giữ chỗ theo quy trình có vết | Trạng thái trước/sau, bản đã mở và bản hiện hành, nhiệm vụ xử lý tiếp |
| QT-08 | Đã giao nhận thành công, tiền bảo hiểm chưa đối chiếu | Hoàn tất phần cấp phát; tiền người bệnh là đã thu 180.000 đồng, tiền bảo hiểm là dự kiến 420.000 đồng chờ đối chiếu | Liên kết khoản thu và hồ sơ đối chiếu, không gắn nhãn đã thanh toán toàn bộ |

Các điều kiện từ chối được đánh giá trước cho phép. QT-05 chỉ thành công khi **tất cả** điều kiện cùng hợp lệ tại thời điểm ghi nhận, không dựa vào kết quả kiểm tra lúc mở màn hình.

**Tiêu chí nghiệm thu Given–When–Then:**

1. **Given** `DS-G601` có nhiệm vụ và đơn hợp lệ; **When** mở đơn; **Then** thấy đúng bộ trường đã duyệt, không thấy kết quả ngoài phạm vi và có dấu vết truy cập.
2. **Given** `HT-G601` đã lưu nháp; **When** yêu cầu xác nhận giao nhận; **Then** bị từ chối, phiếu vẫn nháp, không có sự kiện đã giao.
3. **Given** `GC-G601` còn hiệu lực và chưa có cấp phát; **When** hai quầy cùng yêu cầu xử lý trọn phần `TH-G601`; **Then** chỉ giao dịch đủ điều kiện với giữ chỗ hợp lệ được ghi, quầy kia nhận trạng thái cần tải lại/chờ, không có hai phiếu cùng hoàn tất phần đó.
4. **Given** giao nhận `GD-G601` đã ghi nhưng phản hồi bị mất; **When** gửi lại đúng yêu cầu với cùng mã; **Then** nhận kết quả `CP-G601`, số phiếu hiệu lực vẫn là một và không cộng thêm phần đã cấp.
5. **Given** bản 2 thay bản 1 trước giao nhận; **When** xác nhận nháp đang gắn bản 1; **Then** từ chối, giữ lịch sử, không đổi liên kết phiếu sang bản 2 một cách âm thầm.
6. **Given** cấp phát đã hoàn tất và chưa có kết quả đối chiếu; **When** xem trạng thái tiền; **Then** phân biệt đã thu 180.000 đồng với 420.000 đồng dự kiến, không tự chuyển phần bảo hiểm sang người bệnh.

### Diễn tiến đầu-cuối và trạng thái cuối

Luồng thường của ca `CA-G601`: mở hàng đợi được phân công → đối chiếu người nhận và bản 1 → tạo `GC-G601` → kiểm tra khoản thu và các điều kiện lại → ghi giao nhận bằng `GD-G601` → tạo `CP-G601` và kết thúc giữ chỗ → chuyển phần bảo hiểm sang hàng chờ đối chiếu có bộ phận phụ trách. Thu ngân không cần mở thông tin sức khỏe để xác nhận khoản thu; dược sĩ không được sửa kết quả quyền lợi bảo hiểm.

| Đối tượng | Trạng thái sau luồng thường |
|---|---|
| `DT-G601` bản 1 | Vẫn lưu căn cứ nguồn đã phát hành; tiến độ cấp được theo dõi riêng |
| `CP-G601` | Đã giao phần `TH-G601`, gắn `GD-G601`, bản 1 và người xác nhận |
| `GC-G601` | Kết thúc do đã sử dụng; lịch sử giữ chỗ không bị xóa |
| Phần còn lại của ca này | Không còn phần chưa cấp trong phạm vi đang xét |
| Tiền người bệnh | Đã thu 180.000 đồng, có liên kết chứng từ |
| Phần bảo hiểm | Dự kiến 420.000 đồng, chờ đối chiếu; chưa coi là đã thu |

**Nhánh ngoại lệ độc lập:** nếu bản 2 xuất hiện **trước giao nhận**, dừng tại QT-07: không có `CP-G601` hoàn tất, nháp bản 1 và lịch sử giữ chỗ còn truy được, tạo nhiệm vụ làm rõ cho bên phát hành. Không dùng trạng thái cuối của luồng thường cho nhánh này; việc xử lý tiền tiếp theo do bộ phận tài chính quyết định theo giao dịch thực tế, không tự động hoàn chỉ vì đơn đổi bản.

**Vì sao chọn thiết kế này?**

1. Gắn quyền với cơ sở và nhiệm vụ thay vì chỉ chức danh giúp hai tài khoản cùng là dược sĩ không mặc nhiên thấy đơn của nhau ở mọi nơi.
2. Liên kết phiếu với bản đơn cùng kiểm tra lại lúc ghi nhận giữ được căn cứ lịch sử, ngăn xác nhận trên nội dung đã bị thay thế.
3. Mã giao dịch nghiệp vụ ổn định cho lần xác nhận và việc đối soát tách khỏi thao tác bấm nút giúp phản hồi mạng bị mất không sinh cấp phát trùng.
4. Tách tiền người bệnh, phần dự kiến bảo hiểm và tiến độ giao nhận giúp đóng công việc cấp phát mà không tuyên bố sai rằng mọi khoản đã thanh toán.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Cấp quyền “dược sĩ được xem hồ sơ” không có giới hạn cơ sở | Chỉ xét tên chức danh, làm lộ lượt khám và kết quả không thuộc nhiệm vụ | Định nghĩa bộ trường, cơ sở và hàng đợi được giao. Sai: xem mọi hồ sơ → Đúng: xem phần của đơn được phân công, kiểm tra quyền mỗi lần truy cập |
| Trường bị hạn chế hiển thị như rỗng hoặc “không có cảnh báo” | Nhầm thiếu quyền với không có dữ liệu, khiến người xử lý bỏ qua bước làm rõ | Phân biệt trạng thái hạn chế khi có quyền biết trạng thái đó và đường chuyển người có quyền; ngoài phạm vi thì thông báo chung không lộ sự tồn tại hồ sơ |
| Ẩn nút xác nhận nhưng các kênh khác vẫn ghi được | Coi giao diện là nơi quyết định quyền, thao tác sai vai trò có thể vẫn thành công | Kiểm tra quyền trên mọi kênh đọc/ghi được cho phép; nghiệm thu bằng tài khoản thử và nhật ký từ chối, không chỉ ảnh màn hình |
| Mở lại nháp cũ rồi xác nhận sau khi đơn đổi bản hoặc tài khoản bị thu hồi | Tin dữ liệu lúc mở màn hình; sinh phiếu không còn căn cứ hợp lệ | Kiểm tra lại bản nguồn, quyền, giữ chỗ và phần còn lại ngay tại bước ghi; đưa về chờ làm rõ, giữ nháp cũ |
| Nhấn xác nhận lần hai tạo phiếu thứ hai hoặc ghi đè giao dịch quầy khác | Không nhận diện cùng giao dịch và không kiểm soát phần đang giữ | Dùng mã giao dịch cho cùng yêu cầu, giữ chỗ có chủ thể/thời hạn; tải lại hoặc đối soát nếu chưa rõ kết quả, không cấp lại ngay |
| Gộp hồ sơ làm đơn cũ thành chưa cấp và mở toàn bộ lịch sử được gộp | Gộp định danh bị nhầm thành tạo lại đơn và cấp thêm quyền dữ liệu | Giữ liên kết phiếu gốc, mã định danh tại giao dịch và mã chuẩn hiện tại; tính lại phạm vi xem theo nhiệm vụ, không theo toàn bộ lịch sử mới liên kết |
| Hủy phần chưa giao rồi hoàn cả phần bảo hiểm cho người bệnh hoặc ghi “đã hoàn” ngay khi tạo yêu cầu | Gộp tổng giá trị với tiền người bệnh đã trả; không tách yêu cầu hoàn khỏi giao dịch hoàn thành | Đối chiếu từng bên: dòng 200.000 đồng chỉ chờ hoàn 60.000 đồng cho người bệnh và điều chỉnh 140.000 đồng dự kiến bảo hiểm; chỉ đổi đã hoàn khi có chứng từ |

## Bài thực hành

### Dữ liệu dùng cho các bài độc lập

Cơ sở giả lập `CS-G01` có dược sĩ `DS-G01`, nhân viên hỗ trợ `HT-G01`, thu ngân `TN-G01` và tài khoản quản lý định danh `DD-G01`. Đơn `DT-G501` phiên bản 1 của người bệnh `BN-G501` đang ở trạng thái đã phát hành, chưa có phiếu hoàn tất. Thu ngân đã ghi thu **90.000 đồng** của người bệnh. Phần bên bảo hiểm dự kiến chịu là **210.000 đồng**. Tổng giá trị phần đang xét là **300.000 đồng**.

Các bài diễn ra độc lập để kiểm thử, mỗi bài bắt đầu từ dữ liệu trên trừ khi đề nêu rõ trạng thái khác; **không cộng dồn các ca**. Chỉ dùng tài khoản thử nghiệm và dữ liệu giả lập, không kết nối hệ thống giao nhận, thu tiền hoặc bảo hiểm thật.

### Bài 1. Khoanh phạm vi theo nhiệm vụ

**Đầu vào:** `HT-G01` chỉ được chuẩn bị nháp và xem thông tin đối chiếu tối thiểu của `DT-G501`, nhưng muốn mở toàn bộ kết quả lượt khám; `TN-G01` chỉ được xử lý tiền liên quan. Cả hai không có quyền xem nội dung sức khỏe.

**Yêu cầu đầu ra:** lập bảng 2 vai trò × 3 nhóm dữ liệu gồm định danh tối thiểu, nội dung kết quả, tiền thuốc liên quan; xác định được xem/không được xem, lý do và người nhận yêu cầu làm rõ. Chỉ rõ một bằng chứng từ chối cần lưu mà không sao chép nội dung kết quả vào nhật ký.

### Bài 2. Hai quầy và yêu cầu gửi lại

**Đầu vào:** `DS-G01` có giữ chỗ hợp lệ cho toàn bộ phần chưa cấp; quầy thứ hai cùng cơ sở cũng có quyền xem đơn và muốn xác nhận cùng phần đó. Sau khi giao dịch của `DS-G01` được ghi thành công, phản hồi mạng mất; dược sĩ gửi lại đúng yêu cầu cùng mã `GD-G501`.

**Yêu cầu đầu ra:** viết ba tiêu chí Given–When–Then cho quầy giữ chỗ, quầy thứ hai và lần gửi lại. Ghi số phiếu hiệu lực mong đợi cùng dữ liệu cần đối chiếu để chứng minh không cấp trùng.

### Bài 3. Đơn thay phiên bản trước giao nhận

**Đầu vào:** `DS-G01` đã mở phiếu nháp gắn bản 1; bên phát hành thay bản 1 bằng bản 2 trước khi giao nhận. Bản 2 chưa được nhà thuốc rà soát và chưa có phiếu hoàn tất nào.

**Yêu cầu đầu ra:** lập bảng trước/sau cho bản đơn, phiếu nháp và giữ chỗ khi người dùng bấm xác nhận; nêu người chịu trách nhiệm làm rõ và hai dữ kiện nhật ký bắt buộc. Không tự xác định nội dung chuyên môn cần thay đổi.

### Bài 4. Hủy phần chưa giao đã thu tiền

**Đầu vào:** toàn bộ phần 300.000 đồng của `DT-G501` chưa giao và được hủy hợp lệ; đã thu 90.000 đồng của người bệnh, phần bảo hiểm **dự kiến**, chưa thanh toán, là 210.000 đồng. Yêu cầu hoàn tiền đã tạo nhưng chưa có chứng từ hoàn thành.

**Yêu cầu đầu ra:** tính tiền chờ hoàn người bệnh và khoản yêu cầu bảo hiểm cần điều chỉnh; phân công bước cho nhà thuốc và viện phí. Ghi trạng thái hiện tại, điều kiện để đổi sang đã hoàn và một thao tác không được phép làm trên chứng từ gốc.

### Bài 5. Gộp định danh nhưng không gộp quyền

**Đầu vào riêng của bài này:** `CP-G501` đã hoàn tất trước khi gộp; `DD-G01` được phê duyệt gộp `BN-G502` vào mã chuẩn `BN-G501`. Hồ sơ `BN-G502` có lịch sử không thuộc nhiệm vụ nhà thuốc, còn phiếu `CP-G501` đã gắn `BN-G501` từ đầu.

**Yêu cầu đầu ra:** liệt kê ít nhất bốn liên kết/dấu vết cần giữ; viết hai tiêu chí nghiệm thu chứng minh phiếu không bị nhân đôi và quyền không mở rộng. Nêu cách xử lý nếu tra mã cũ gặp định danh đang tranh chấp.

### Bài 6. Thiết kế kiểm chứng liên đối tượng

**Đầu vào riêng của bài này:** hai lịch giả lập `HEN-G501A` và `HEN-G501B` cùng người bệnh, chỉ có một lượt `LK-G501` và một đơn `DT-G501` đã cấp đủ bằng `CP-G501`. Sau cấp phát, bộ phận kết quả điều chỉnh `KQ-G501` từ bản 1 sang bản 2. Chính sách thử nghiệm yêu cầu tạo nhiệm vụ rà soát cho bên phát hành và người phụ trách nhà thuốc; nhà thuốc chỉ được biết có thay đổi, không được xem nội dung kết quả. Chính sách không cho tạo lại phiếu cấp tự động.

**Yêu cầu đầu ra:** viết ba ca kiểm thử về lịch trùng, thông báo kết quả thay đổi và bảo toàn phiếu lịch sử. Mỗi ca phải có đối tượng nguồn, vai trò xử lý, kết quả mong đợi và bằng chứng; đề xuất tiêu chí đóng nhiệm vụ rà soát mà không suy luận điều trị.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Bài 1:** `HT-G01` xem định danh tối thiểu và phần chuẩn bị nháp, không xem kết quả hoặc chi tiết tiền nếu chưa được giao quyền đó; `TN-G01` xem định danh đối chiếu cùng tiền liên quan, không xem kết quả. Không cấp quyền mở toàn bộ kết quả chỉ để chuẩn bị phiếu. Yêu cầu làm rõ chuyển dược sĩ phụ trách hoặc bộ phận được cơ sở chỉ định, chỉ chuyển các mã cần thiết. Nhật ký lưu tài khoản, đối tượng yêu cầu, hành động, mã lý do từ chối và thời điểm; không chép kết quả vào đó. Cách này giữ đúng nhiệm vụ mà vẫn có đường xử lý khi thiếu thông tin.
2. **Bài 2:** (a) Given giữ chỗ của `DS-G01` còn hiệu lực và mọi điều kiện hợp lệ, When xác nhận, Then ghi một phiếu gắn `GD-G501` và cập nhật phần đã cấp; (b) Given quầy hai chỉ có quyền xem và không có giữ chỗ hợp lệ cho phần đang xét, When xác nhận cùng phần, Then từ chối/chờ tải lại, không ghi đè; (c) Given `GD-G501` đã ghi, When gửi lại đúng yêu cầu, Then trả kết quả cũ sau kiểm tra quyền, không tạo phiếu thứ hai. Kết thúc có **một phiếu hiệu lực**, không phải hai. Bằng chứng gồm mã đơn, bản, phần xét, giữ chỗ, mã giao dịch và lịch sử các lần xác nhận; nhờ đó phân biệt được việc gửi lại với một giao dịch mới.
3. **Bài 3:** trước xác nhận, bản 1 đã bị thay thế, bản 2 hiện hành; nháp vẫn trỏ bản 1, giữ chỗ có lịch sử chủ thể và thời hạn. Sau yêu cầu, không có phiếu hoàn tất mới; nháp bản 1 chuyển chờ xử lý, giữ chỗ được giải phóng hoặc hết hạn/bàn giao theo chính sách có ghi vết. Phiên bản 1 không còn là căn cứ xác nhận. Bên phát hành chịu trách nhiệm làm rõ; nhà thuốc chỉ xử lý tiếp khi căn cứ hợp lệ đã được rà soát. Nhật ký tối thiểu lưu bản đã mở so với bản hiện hành và kết quả từ chối kèm tài khoản/thời điểm. Không tự chuyển nội dung phiếu sang bản 2, vì làm vậy sẽ che việc người thao tác chưa xác nhận căn cứ mới.
4. **Bài 4:** khoản người bệnh **chờ hoàn 90.000 đồng**; khoản bảo hiểm dự kiến cần điều chỉnh **210.000 đồng**, với `90.000 + 210.000 = 300.000`. Nhà thuốc xác nhận chưa giao và giải phóng giữ chỗ theo quyền; viện phí tạo/xử lý hoàn, điều chỉnh yêu cầu bảo hiểm và đối chiếu chứng từ. Trạng thái hiện tại là **chờ hoàn**, chỉ đổi **đã hoàn 90.000 đồng** khi có bằng chứng giao dịch hoàn thành. Không xóa khoản thu gốc và không hoàn 300.000 đồng cho người bệnh, vì người bệnh chỉ thực trả 90.000 đồng.
5. **Bài 5:** chỉ vai trò quản lý định danh thực hiện gộp theo phê duyệt. Giữ mã chuẩn `BN-G501`, mã cũ `BN-G502`, người/thời điểm/căn cứ gộp, mã định danh tại giao dịch và liên kết `DT-G501`–`CP-G501`. Tiêu chí thứ nhất: tra mã cũ theo quyền dẫn đến cùng mã chuẩn, số phiếu vẫn một, phiếu vẫn đã cấp; thứ hai: khi mở lịch sử mới liên kết ngoài nhiệm vụ, nhà thuốc vẫn bị từ chối và có vết kiểm tra quyền. Vì gộp định danh không phải tạo lại giao dịch hay cấp thêm quyền. Nếu có tranh chấp, đưa vào hàng chờ xác minh, không sửa nhân khẩu học trên đơn để tiếp tục.
6. **Bài 6:** ca lịch trùng dùng hai mã lịch và `DT-G501` làm nguồn; bộ phận đặt lịch xử lý trùng, nhà thuốc không tạo cấp thêm vì `CP-G501` đã hoàn tất. Bằng chứng là quan hệ hai lịch–một lượt cùng số phiếu không đổi. Ca thay đổi kết quả dùng `KQ-G501` bản 1/bản 2; bộ phận kết quả giữ lịch sử điều chỉnh, gửi thông báo tối thiểu và nhiệm vụ tới đúng người phụ trách, không tiết lộ nội dung cho nhà thuốc. Bằng chứng gồm phiên bản, thời điểm, người sửa và người nhận nhiệm vụ. Ca bảo toàn phiếu kiểm tra `CP-G501` còn gắn căn cứ tại lúc giao nhận, không bị sửa hồi tố hoặc tạo lại. Chỉ đóng nhiệm vụ khi người có thẩm quyền ghi nhận đã rà soát, quyết định nghiệp vụ tiếp theo và người nhận việc tiếp theo nếu còn việc; không kết luận chuyên môn thay họ.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao quyền xem đơn đang xử lý không kéo theo quyền xem toàn bộ kết quả trong cùng lượt khám?
2. Hai nhân viên cùng có vai trò dược sĩ có nhất thiết thấy được cùng tập đơn không? Cần kiểm tra thêm những yếu tố nào?
3. “Không có cảnh báo” khác gì “không được xem chi tiết cảnh báo” và hệ thống nên cho biết điều này trong trường hợp nào?
4. Vì sao cần kiểm tra lại quyền và phiên bản khi xác nhận, dù người dùng đã mở được đơn trước đó?
5. Một phiếu đã cấp đủ có đồng nghĩa đã thu đủ toàn bộ tiền của các bên không? Trạng thái nào cần tách riêng?
6. Quyền xem trên màn hình có đủ để được in, xuất hoặc chuyển dữ liệu cho nhà thuốc ngoài cơ sở không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đơn và kết quả là đối tượng khác nhau, có mục đích và phạm vi quyền riêng. Chỉ mối liên kết cùng lượt không chứng minh nhà thuốc cần tất cả nội dung; chỉ cung cấp phần được phê duyệt phục vụ nhiệm vụ.
2. Không. Phải xét cơ sở, phân công/hàng đợi, mục đích, trạng thái tài khoản, thời hạn cùng trạng thái và phiên bản đối tượng. Cùng chức danh không tạo ra cùng quan hệ với mọi đơn.
3. Không có cảnh báo là một kết luận về dữ liệu được kiểm chứng, còn bị hạn chế là kết luận về quyền. Trong đối tượng đã được phép mở và được phép biết trạng thái hạn chế, phải thể hiện khác nhau và có đường chuyển việc; ngoài phạm vi thì không tiết lộ sự tồn tại dữ liệu.
4. Quyền có thể bị thu hồi và đơn có thể bị thay thế sau lúc mở. Kiểm tra tại bước ghi nhận ngăn màn hình cũ trở thành căn cứ cho một giao dịch nay không còn hợp lệ.
5. Không. Cần tách tiến độ cấp, trạng thái đơn nguồn, khoản đã thu của người bệnh, khoản dự kiến/đã xác nhận của bảo hiểm và tiến độ đối chiếu/hoàn. Giao nhận hoàn tất không chứng minh bên bảo hiểm đã thanh toán.
6. Không. In, xuất và chuyển ra ngoài là hành động riêng cần quyền, người nhận, mục đích và bộ trường phù hợp. Dữ liệu đã rời màn hình vẫn có thể tiết lộ quá phạm vi dù thao tác xem ban đầu hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Mỗi quyền nêu rõ vai trò, cơ sở, nhiệm vụ, hành động và bộ trường; có kết quả từ chối khi thiếu một điều kiện bắt buộc.
- [ ] Mã hồ sơ, lịch, lượt, chỉ định, kết quả, đơn và phiếu cấp không được thay thế lẫn nhau trong đặc tả và kiểm thử.
- [ ] Dược sĩ thấy đủ dữ liệu đã phê duyệt cho công việc; hỗ trợ, thu ngân và quản trị không mặc nhiên thấy nội dung sức khỏe ngoài nhiệm vụ.
- [ ] Đơn thay phiên bản hoặc quyền bị thu hồi trước xác nhận làm giao dịch cũ bị chặn, giữ được nháp và dấu vết.
- [ ] Hai quầy cùng xử lý và lần gửi lại sau lỗi mạng không tạo hai phiếu cho cùng phần; phần còn lại khớp giao dịch hiệu lực và giữ chỗ.
- [ ] Hai lịch hẹn trùng không tạo quyền cấp thêm; nghi trùng đơn được đưa đúng hàng chờ, không tự gộp hoặc hủy.
- [ ] Gộp hồ sơ giữ mã nguồn, mã chuẩn và phiếu lịch sử; kiểm thử chứng minh không nhân đôi đơn/phiếu và không mở rộng quyền lịch sử.
- [ ] Điều chỉnh kết quả giữ bản cũ, nguồn thay đổi và nhiệm vụ rà soát; không sửa hồi tố phiếu hoặc tiết lộ nội dung kết quả ngoài quyền.
- [ ] Hủy phần chưa giao đã thu tiền tách đúng tiền người bệnh và bảo hiểm; yêu cầu hoàn chưa hoàn thành không được ghi đã hoàn.
- [ ] Bản in, tệp xuất và gói chuyển ra ngoài dùng đúng quyền, bộ trường và người nhận; nhật ký kiểm chứng được cả cho phép lẫn từ chối mà không chứa dư dữ liệu sức khỏe.

## 11. Những quyết định phải chốt với cơ sở

Trước khi nghiệm thu phạm vi quyền nhà thuốc, cần có câu trả lời rõ cho các điểm sau:

- Đơn nào thuộc hàng đợi của nhà thuốc và điều kiện chuyển sang nhà thuốc khác là gì?
- Vai trò nào được xem nội dung sức khỏe liên quan, vai trò nào chỉ được xem định danh và tiền?
- Ai được xác nhận cấp, bàn giao giữ chỗ, tạo điều chỉnh và phê duyệt ngoại lệ?
- Phần còn lại được tính từ giao dịch nào; giải quyết đơn bị thay thế hoặc nghi trùng ra sao?
- Điều kiện tài chính nào chặn cấp, điều kiện nào chỉ cảnh báo, ai được phê duyệt xử lý ngoại lệ?
- Khoản người bệnh, bảo hiểm và bên khác chịu có nguồn xác nhận nào; ai giải quyết chênh lệch?
- Khi gộp hồ sơ, điều chỉnh kết quả, thu hồi đơn hoặc thu hồi tài khoản, hệ thống chặn thao tác cũ tại bước nào?
- Bản in, dữ liệu xuất và dữ liệu chuyển ra ngoài có được giới hạn như trên màn hình không?
- Ai kiểm tra nhật ký và ai chịu trách nhiệm kết thúc các hàng chờ làm rõ, hoàn tiền, đối soát?

**Nguyên tắc chốt:** nhà thuốc được quyền xử lý phần việc cấp phát, không được mặc nhiên sở hữu toàn bộ hồ sơ. Thiết kế tốt giữ được cả ba điều: đủ dữ liệu cho người chịu trách nhiệm, không mở rộng quyền không cần thiết và mọi thay đổi quan trọng đều truy được nguồn, phiên bản cùng người thực hiện.

## Tài liệu tham khảo

Các tài liệu HL7 dưới đây được chọn theo phiên bản **FHIR R4 v4.0.1** để tra cứu nhất quán. Đây là nguồn tham khảo mô hình dữ liệu và bảo vệ thông tin, không phải bảng phân quyền pháp lý của nhà thuốc hoặc quy định về tỷ lệ bảo hiểm. Các quy tắc nghiệp vụ, mã trạng thái và số tiền giả lập trong bài không phải ánh xạ FHIR đã triển khai.

1. [HL7 FHIR R4 – MedicationRequest](https://hl7.org/fhir/R4/medicationrequest.html). Tra cứu phạm vi đối tượng yêu cầu thuốc và quan hệ với hoạt động cấp phát; dùng để phân biệt căn cứ nguồn với sự kiện giao nhận, không dùng làm hướng dẫn kê đơn.
2. [HL7 FHIR R4 – MedicationDispense](https://hl7.org/fhir/R4/medicationdispense.html). Tra cứu thông tin sự kiện cấp phát, chủ thể thực hiện, trạng thái và liên kết tới yêu cầu nguồn; hỗ trợ xác định dữ liệu tối thiểu cần lưu cho phiếu cấp.
3. [HL7 FHIR R4 – Security](https://hl7.org/fhir/R4/security.html). Tra cứu sự tách biệt giữa xác thực, quyết định quyền truy cập và nhật ký; FHIR không tự cung cấp chính sách phân quyền hoàn chỉnh cho cơ sở.
4. [HL7 FHIR R4 – AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Tra cứu mô hình sự kiện kiểm tra bảo mật với chủ thể, đối tượng, thời điểm và kết quả; dùng khi đặc tả bằng chứng truy cập và bảo vệ nhật ký.
