# Ủy quyền theo ca làm việc và hết hiệu lực quyền khi đổi nhiệm vụ

> **Trọng tâm bài học:** Đặc tả ai được thao tác trên phần dữ liệu nào trong từng nhiệm vụ của ca làm việc, kể cả khi phiên đăng nhập vẫn mở. **Nguyên tắc cốt lõi:** Quyền tạm thời chỉ có hiệu lực khi đồng thời còn đủ căn cứ nguồn, điều kiện người nhận, phạm vi và thời hạn; kết thúc quyền không xóa lịch sử hay tự chuyển trách nhiệm công việc.

## Mục tiêu học tập

- Phân biệt vai trò, lịch ca, phân công thực tế và ủy quyền với việc bàn giao trách nhiệm.
- Xác định phạm vi hành động, đối tượng và trường dữ liệu trên hồ sơ người bệnh, lịch hẹn, lượt khám và chứng từ liên quan.
- Tính khoảng hiệu lực theo các mốc bắt đầu, kết thúc và sự kiện đổi nhiệm vụ; phân biệt hết hạn với thu hồi trước hạn.
- Thiết kế tiêu chí chấp nhận cho thao tác đúng mốc hết quyền, màn hình cũ và các căn cứ quyền độc lập.
- Kiểm chứng việc bàn giao công việc tồn mà vẫn bảo toàn chứng từ viện phí, phân bổ từng bên chịu, phiên bản kết quả và danh tính thực hiện.

## 1. Vấn đề nghiệp vụ cần giải quyết

Trong cơ sở y tế, người đang đăng nhập không nhất thiết còn là người được giao xử lý một lượt khám. Nhân viên có thể kết thúc ca, chuyển quầy, đổi khoa hoặc bàn giao một phần công việc trong khi phiên làm việc vẫn mở. Nếu hệ thống chỉ kiểm tra chức danh khi đăng nhập, quyền của nhiệm vụ cũ có thể tiếp tục tồn tại ngoài nhu cầu công việc.

Ủy quyền theo ca làm việc là việc cho một người khác thực hiện **một tập hành động xác định, trên một phạm vi dữ liệu xác định, trong một khoảng thời gian xác định**, theo quy trình được cơ sở phê duyệt. Người nhận sử dụng danh tính riêng; hệ thống luôn biết ai thực sự thực hiện hành động và dựa trên căn cứ quyền nào.

Bài học tập trung vào phân tích nghiệp vụ quyền dữ liệu cho luồng đặt lịch, tiếp nhận, quản lý lượt khám và các điểm giao với chỉ định, kết quả, cấp phát, viện phí, bảo hiểm. Không hướng dẫn chẩn đoán, điều trị hoặc diễn giải quy định pháp luật. Các vai trò, thời hạn và quy tắc dưới đây là thiết kế cho một cơ sở giả lập, không phải chính sách áp dụng mặc nhiên cho mọi cơ sở y tế.

## 2. Xác định đúng đối tượng và phạm vi dữ liệu

Không dùng một mã người bệnh để thay thế cho mọi phạm vi truy cập. Một người bệnh có thể có nhiều lịch hẹn, nhiều lượt khám ở các đơn vị khác nhau và nhiều đợt thanh toán độc lập.

| Đối tượng | Ý nghĩa trong quy trình | Hệ quả khi thiết kế ủy quyền |
|---|---|---|
| Hồ sơ người bệnh | Định danh và thông tin hành chính của một người bệnh | Quyền tiếp nhận một lượt không mặc nhiên cho xem toàn bộ lịch sử hoặc sửa thông tin định danh gốc |
| Lịch hẹn | Thỏa thuận về thời gian, nơi và loại dịch vụ dự kiến | Quyền đổi lịch hẹn không đồng nghĩa với quyền sửa lượt khám đã phát sinh |
| Lượt khám | Một lần tiếp nhận, tổ chức xử lý công việc tại cơ sở | Có thể là phạm vi bàn giao chính, gắn đơn vị, hàng đợi và nhóm phụ trách |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong lượt | Hủy, thay đổi hoặc xem chi tiết cần quyền riêng và phụ thuộc trạng thái |
| Kết quả | Sản phẩm trả về của chỉ định, có phiên bản và trạng thái công bố | Quyền xem hay đề nghị điều chỉnh không đồng nghĩa với quyền sửa kết quả đã công bố |
| Phiếu cấp phát | Giao dịch cấp phát gắn yêu cầu hợp lệ | Chuyển ca không tự cho phép tiếp tục cấp phát hoặc đảo giao dịch |
| Chứng từ viện phí và đối chiếu bảo hiểm | Khoản thu, nghĩa vụ thanh toán và phần từng bên chịu | Quyền tiếp nhận không tự mở quyền hoàn tiền hoặc điều chỉnh phần người bệnh, bên bảo hiểm và bên khác chịu |

Phạm vi cần có ít nhất ba chiều: **đối tượng nào**, **thao tác gì**, **những trường dữ liệu nào**. Ví dụ, nhân viên hỗ trợ tiếp nhận có thể xem mã lượt, giờ hẹn, trạng thái đến và một số thông tin hành chính cần thiết nhưng không được xem nội dung kết quả hoặc chi tiết quyền lợi bảo hiểm.

Khi cần xem dữ liệu liên kết để hoàn thành một thao tác, phải xác định rõ phần tối thiểu được phép đọc. Quyền trên lượt khám không kéo theo quyền đọc tất cả tài liệu có cùng mã người bệnh. Việc gộp hồ sơ trùng cũng không được làm cho một quyền vốn chỉ giới hạn trên lượt khám tự mở rộng sang toàn bộ lịch sử của hồ sơ sau gộp.

### Ba khái niệm không được gộp làm một

| Khái niệm | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Vai trò | Người này được thực hiện loại công việc nào? | Tiếp nhận, thu ngân, phụ trách trả kết quả |
| Phân công nhiệm vụ | Hiện tại người này chịu trách nhiệm ở đâu và với nhóm việc nào? | Quầy A, hàng đợi tiếp nhận, ca chiều |
| Ủy quyền | Trong giới hạn nào người này tạm thực hiện phần việc được giao từ nguồn khác? | Hỗ trợ tiếp nhận hai lượt cụ thể từ 14:00 đến 14:40 |

Bàn giao một danh sách việc chưa hoàn thành chỉ chuyển thông tin trách nhiệm. Người nhận vẫn phải có quyền hợp lệ. Ngược lại, cấp một quyền tạm thời không có nghĩa mọi việc của người ủy quyền đều đã được chuyển trách nhiệm.

## 3. Mô hình ủy quyền có thể kiểm soát

Một bản ghi ủy quyền không nên chỉ gồm người giao, người nhận và ghi chú “hỗ trợ ca”. Bản ghi phải đủ dữ kiện để quyết định cho phép hoặc từ chối một hành động sau này.

| Nhóm dữ kiện | Thông tin cần chốt |
|---|---|
| Nhận diện | Mã ủy quyền; người giao; người nhận; đơn vị; mã phân công nguồn và phân công người nhận |
| Căn cứ | Lý do; công việc cần bàn giao; quyền nguồn đang có; người hoặc quy trình phê duyệt |
| Phạm vi | Danh sách lượt hoặc hàng đợi; cơ sở; nhóm trường được đọc; hành động được làm; trạng thái chứng từ được tác động |
| Thời gian | Thời điểm bắt đầu; thời điểm kết thúc đề nghị; thời điểm kết thúc hiệu lực; múi giờ hiển thị |
| Kiểm soát | Trạng thái; phiên bản; thời điểm thu hồi; lý do thu hồi; cấm ủy quyền tiếp nếu chính sách không cho phép |
| Lưu vết | Ai tạo, duyệt, sửa, thu hồi; ai đã thực hiện hành động dựa trên quyền; kết quả kiểm tra |

### Quyền hiệu lực là phần giao của nhiều điều kiện

Trong mô hình giả lập của bài, quyền ủy quyền gắn với nhiệm vụ của người giao. Người nhận phải đáp ứng điều kiện vai trò và phân công phù hợp. Có thể biểu diễn ý nghĩa nghiệp vụ như sau:

```text
Quyền được dùng qua ủy quyền tại thời điểm t
  = hành động và dữ liệu được ghi trong ủy quyền
    ∩ phần quyền nguồn còn hợp lệ của người giao
    ∩ điều kiện được nhận ủy quyền của người nhận
    ∩ phạm vi nhiệm vụ hiện tại của cả hai bên
    ∩ giới hạn trạng thái đối tượng và các điều kiện kiểm soát khác
```

Người nhận không cần vốn đã có quyền trực tiếp trên chính hai lượt được bàn giao; nếu đã có toàn bộ quyền đó thì ủy quyền không tạo thêm khả năng cần thiết. Tuy nhiên, người nhận vẫn phải thuộc nhóm đủ điều kiện thực hiện loại thao tác được giao. Không thể dùng ủy quyền để biến một nhân viên tiếp nhận thành người có quyền công bố kết quả hoặc phê duyệt hoàn tiền.

Một cá nhân có thể đồng thời có quyền trực tiếp và quyền ủy quyền. Khi một ủy quyền hết hiệu lực, hệ thống đánh giá lại mọi căn cứ còn hợp lệ, không xóa nhầm quyền trực tiếp độc lập. Nếu tổ chức có hạn chế bắt buộc như khóa tài khoản hoặc cấm xử lý một nhóm dữ liệu, hạn chế đó không được bỏ qua chỉ vì tồn tại một căn cứ quyền khác.

Trong bài này không cho ủy quyền tiếp. Nếu cơ sở cần mô hình phân công do trưởng đơn vị quản lý, phải định nghĩa riêng nguồn quyền của đơn vị và người có thẩm quyền giao việc. Không giả dạng mô hình đó thành một chuỗi người này ủy quyền tiếp cho người khác.

Đây là cách vận dụng mô hình đánh giá thuộc tính của chủ thể, đối tượng, thao tác và bối cảnh trong [NIST SP 800-162 về ABAC](https://csrc.nist.gov/pubs/sp/800/162/upd2/final). Các điều kiện gắn với hai phân công và việc cấm ủy quyền tiếp là lựa chọn thiết kế của tình huống, không phải quy tắc ca làm việc được tài liệu này quy định sẵn.

## 4. Hiệu lực theo thời gian và theo sự kiện

### 4.1. Ca là một điều kiện, không phải nguồn quyền duy nhất

Lịch nhân sự có thể cho biết nhân viên dự kiến làm từ 07:00 đến 15:00. Hệ thống nghiệp vụ vẫn cần biết nhân viên đã nhận nhiệm vụ nào, thời điểm có hiệu lực và sự thay đổi thực tế. Có tên trong lịch ca không mặc nhiên được đọc dữ liệu của toàn cơ sở.

Với mô hình gắn quyền nguồn của bài, giới hạn thời gian được tính theo quy tắc:

```text
Bắt đầu hiệu lực = thời điểm muộn nhất trong các mốc bắt đầu bắt buộc
Kết thúc dự kiến = thời điểm sớm nhất trong:
  - kết thúc ủy quyền được duyệt;
  - kết thúc ca nguồn;
  - kết thúc ca người nhận;
  - kết thúc phân công hoặc quyền nguồn đã biết trước;
  - giới hạn tối đa do chính sách cơ sở quy định.
```

Nếu bắt đầu không sớm hơn kết thúc, không tồn tại khoảng hiệu lực hợp lệ. Các sự kiện phát sinh sau đó, như đổi nhiệm vụ sớm hoặc khóa tài khoản, có thể kết thúc quyền trước mốc dự kiến.

### 4.2. Quy ước thời điểm phải rõ ràng

Khoảng hiệu lực dùng quy ước **[bắt đầu, kết thúc)**: được dùng tại thời điểm bắt đầu, không được dùng từ đúng thời điểm kết thúc. Quyết định dựa trên đồng hồ chuẩn của hệ thống, không dựa vào giờ người dùng nhập trên máy cá nhân.

Ví dụ, quyền từ 14:00 đến 14:40 có thể hợp lệ ở 14:39:59, nhưng không hợp lệ ở 14:40:00. Nếu người nhận đổi nhiệm vụ lúc 14:20, quyền của nhiệm vụ cũ dừng lúc 14:20, không chờ tới 14:40.

Ca qua ngày phải chứa ngày đầy đủ. Ca 22:00 ngày 12/08/2026 đến 06:00 ngày 13/08/2026 tại múi giờ Asia/Ho_Chi_Minh là một khoảng liên tục, không phải “06:00 nhỏ hơn 22:00 nên vô hạn”. Dữ liệu trao đổi cần giữ được thời điểm tuyệt đối; màn hình hiển thị ngày, giờ và múi giờ phù hợp để người vận hành không hiểu nhầm.

### 4.3. Các sự kiện làm mất hoặc thu hẹp hiệu lực

| Sự kiện | Xử lý quyền cần có | Việc không được suy diễn |
|---|---|---|
| Đến mốc kết thúc | Chuyển trạng thái hết hạn, từ chối thao tác mới qua căn cứ này | Không gia hạn chỉ vì còn phiên đăng nhập |
| Người giao kết thúc hoặc bị rút khỏi nhiệm vụ nguồn | Thu hồi phần ủy quyền phụ thuộc nhiệm vụ đó | Không hủy tất cả quyền độc lập ở nhiệm vụ khác |
| Người nhận chuyển quầy hoặc nhóm nhiệm vụ | Kết thúc hoặc thu hẹp quyền gắn với phân công cũ theo chính sách đã chốt | Không giữ quyền chỉ vì chức danh vẫn giống nhau |
| Tài khoản một bên bị khóa | Không cho dùng quyền phụ thuộc tài khoản đó | Không chuyển giao danh tính cho người khác dùng tiếp |
| Lượt khám rời khỏi phạm vi hàng đợi được giao | Đánh giá lại phạm vi và chuyển trách nhiệm đúng quy trình | Không tự giữ quyền chỉ do từng nhìn thấy lượt đó |
| Người có thẩm quyền thu hồi | Có hiệu lực tại mốc thu hồi; ghi lý do và người thực hiện | Không xóa bản ghi ủy quyền và lịch sử hành động |
| Chứng từ đổi sang trạng thái cần quyền cao hơn | Kiểm tra lại quyền cho thao tác tiếp theo | Không cho sửa chỉ vì đã mở màn hình khi chứng từ còn nháp |

Gia hạn là một quyết định mới có lưu vết và phải còn đủ căn cứ. Kéo dài lịch ca hoặc chỉnh giờ kết thúc không được âm thầm khôi phục một ủy quyền đã bị thu hồi do đổi nhiệm vụ. Nếu muốn cho làm tiếp, cần phê duyệt hoặc cấp lại theo quy trình được chọn.

## 5. Vòng đời và luồng bàn giao

Một vòng đời có thể dùng cho mô hình này:

```mermaid
flowchart TD
    A["Nháp"] -->|Gửi đề nghị| B["Chờ duyệt"]
    A -->|Rút đề nghị| F["Đã hủy"]
    B -->|Không chấp thuận| G["Bị từ chối"]
    B -->|Rút đề nghị| F
    B -->|Duyệt đúng giới hạn| C["Đã duyệt, chưa đến giờ"]
    C -->|Đến giờ và đủ điều kiện| D["Đang hiệu lực"]
    C -->|Thu hồi trước giờ bắt đầu| H["Đã thu hồi"]
    D -->|Đến mốc kết thúc| E["Hết hạn"]
    D -->|Đổi nhiệm vụ sớm hoặc có lệnh thu hồi| H
    E --> I["Đối chiếu việc tồn và người nhận hợp lệ"]
    H --> I
```

Cơ sở có thể cho tự động duyệt một số phạm vi hẹp, nhưng phải xác định tiêu chí rõ ràng. Không coi thao tác tạo bản ghi là đủ để có quyền. Trạng thái “đang hiệu lực” trên màn hình cũng không thay thế việc kiểm tra các điều kiện động tại thời điểm sử dụng.

### Trình tự đề nghị

1. **Chọn việc cần bàn giao.** Người giao hoặc quản lý xác định lượt, hàng đợi, thao tác và những phần không chuyển. Tách công việc thường lệ khỏi tác vụ có yêu cầu phê duyệt riêng.
2. **Chọn người nhận đủ điều kiện.** Kiểm tra đơn vị, ca, phân công, vai trò và hạn chế dữ liệu. Không dùng tài khoản chung để thay thế bước này.
3. **Đặt khoảng thời gian.** Hệ thống tính giới hạn hiệu lực, hiển thị nếu đề nghị dài hơn ca hoặc nhiệm vụ nguồn. Trong thiết kế này, khoảng vượt giới hạn bị yêu cầu sửa và duyệt lại, không âm thầm cấp vượt.
4. **Duyệt và nhận bàn giao.** Người nhận thấy danh sách việc và giới hạn quyền, xác nhận theo chính sách cơ sở. Bản ghi bàn giao tham chiếu bản ghi ủy quyền, không chứa thêm dữ liệu người bệnh không cần thiết.
5. **Thực hiện bằng danh tính người nhận.** Mỗi thao tác được kiểm tra phạm vi, trạng thái đối tượng và hiệu lực hiện tại. Nhật ký ghi cả người thực hiện lẫn nguồn ủy quyền.
6. **Theo dõi việc chưa xong.** Trước kết thúc có thể cảnh báo để chuyển tiếp công việc. Cảnh báo chỉ phục vụ vận hành, không phải điều kiện để việc hết hạn xảy ra.
7. **Kết thúc và đối chiếu.** Quyền chấm dứt đúng thời điểm; công việc còn tồn được đưa vào hàng đợi trách nhiệm của người hoặc nhóm hợp lệ. Ghi nhận việc đã giao, đã nhận và chưa có người nhận.

Cần tránh hai kiểu nhầm lẫn: “đã gửi thông báo” không có nghĩa “đã thu hồi quyền”, và “đã thu hồi quyền” không có nghĩa “đã có người tiếp nhận công việc”. Hai kết quả phải được kiểm chứng riêng.

## 6. Kiểm soát tại điểm sử dụng quyền

### Phiên đăng nhập không phải giấy phép cho cả ca

Kiểm tra quyền phải áp dụng cho việc mở danh sách, tìm kiếm, xem chi tiết, lưu sửa đổi, xuất dữ liệu, tải tệp và thực hiện tác vụ hàng loạt. Đường dẫn cũ, tab đang mở hoặc tác vụ được tạo trước giờ hết hạn không tự tạo quyền mới.

Khi đổi nhiệm vụ, giao diện cần cập nhật phạm vi; phần máy chủ phải ngăn mọi truy cập mới dựa trên nhiệm vụ cũ. Dữ liệu đã hiển thị, đã in hoặc đã tải trước đó không thể được coi là tự biến mất khỏi mọi nơi. Vì vậy, hạn chế tải xuống, quản lý tài liệu đã xuất và quy tắc sử dụng sau bàn giao là một lớp kiểm soát bổ sung, không phải lời hứa rằng thu hồi quyền sẽ thu hồi được mọi bản sao.

### Giao dịch bắt đầu trước, hoàn tất sau mốc kết thúc

Giả sử nhân viên mở phiếu lúc 14:19:50 nhưng nhấn lưu lúc 14:20:05, sau khi đổi nhiệm vụ lúc 14:20. Chính sách của bài là **kiểm tra lại ngay tại điểm chấp nhận thay đổi nghiệp vụ**. Hệ thống không chấp nhận lưu dựa trên quyền cũ. Bản nháp có thể được giữ ở nơi được kiểm soát để người có quyền tiếp tục, nhưng người đã mất quyền không được đọc hoặc sửa tiếp bản nháp đó.

Kiểm tra quyền và chấp nhận thay đổi phải được phối hợp sao cho không có khoảng trống: yêu cầu được kiểm tra trước sự kiện thu hồi nhưng lại ghi dữ liệu sau khi sự kiện đã có hiệu lực. Đặc tả cần nêu cách nhận biết phiên bản phân công/quyền đã thay đổi và thứ tự quyết định khi hai sự kiện trùng thời điểm. Không nhất thiết yêu cầu một công nghệ cụ thể, nhưng phải có kết quả nghiệp vụ nhất quán và nhật ký giải thích được quyết định.

Một giao dịch đã được chấp nhận hợp lệ trước mốc kết thúc không bị đảo tự động chỉ vì nhân viên hết ca. Nếu cần hoàn hoặc điều chỉnh, dùng quy trình chứng từ tương ứng.

### Đồng bộ chậm hoặc mất liên lạc

- Hệ thống không được dựa duy nhất vào một tác vụ quét định kỳ để nhận biết hết hạn. Ngay khi xử lý yêu cầu, điều kiện thời gian vẫn phải được đánh giá.
- Khi không xác nhận được quyền hiện tại, mô hình này dừng các thao tác cần ủy quyền và báo trạng thái rõ ràng; không coi dữ liệu quyền cũ là đủ cho việc tiếp tục.
- Các bản sao dữ liệu quyền dùng để tăng tốc phải có cơ chế hết hiệu lực, cập nhật và kiểm soát độ trễ. Chỉ đóng cửa sổ trên máy trạm là không đủ.
- Tác vụ nền chưa xử lý xong phải xác định quyền được kiểm tra tại lúc nào. Tác vụ xuất dữ liệu cần kiểm tra lại tại lúc tạo và lúc giao kết quả; không gửi một tệp chứa dữ liệu đã ngoài quyền chỉ vì yêu cầu xuất được tạo trước đó.
- Nếu cơ sở cần phương án duy trì vận hành khi hệ thống gián đoạn, phải định nghĩa riêng người có thẩm quyền, phạm vi, thời hạn và hậu kiểm. Không dùng lý do “đang có người chờ” để tự gia hạn quyền đã mất.

## 7. Sản phẩm mẫu: hỗ trợ tiếp nhận rồi chuyển quầy

Toàn bộ mã, nhân sự, thời gian và số tiền ở phần này là dữ liệu giả lập. Không có thông tin chẩn đoán hoặc điều trị.

### 7.1. Dữ kiện

Ngày 12/08/2026, cơ sở `CS-GL-01` dùng múi giờ Asia/Ho_Chi_Minh, UTC+07:00.

| Thành phần | Dữ kiện |
|---|---|
| Nhân viên `NV-A17` | Tiếp nhận quầy A, ca 07:00–15:00; có quyền tiếp nhận trong phạm vi được phân công |
| Nhân viên `NV-B24` | Ca 14:00–22:00; được phân công hỗ trợ quầy A từ 14:00 đến 14:20, sau đó chuyển quầy B |
| Người duyệt `QL-03` | Có thẩm quyền duyệt ủy quyền tiếp nhận trong đơn vị; không thực hiện nghiệp vụ thay người nhận |
| Ủy quyền `UQ-061` | Do `NV-A17` giao `NV-B24`, được duyệt trước 14:00; đề nghị 14:00–14:40, chỉ hai lượt `LK-101`, `LK-102` |
| Nhiệm vụ nguồn | Quầy A của `NV-A17`, kết thúc 15:00 |
| Nhiệm vụ nhận | Hỗ trợ quầy A của `NV-B24`, kết thúc 14:20 |

Ngay từ lúc duyệt, kết thúc hiệu lực của `UQ-061` phải là **14:20**, không phải 14:40. Trong thiết kế yêu cầu sửa đề nghị, người tạo sửa mốc cuối thành 14:20 trước khi người duyệt chấp thuận. Màn hình lưu cả đề nghị cũ trong lịch sử sửa đổi để giải thích chênh lệch.

Phạm vi dữ liệu liên quan:

| Người bệnh | Lịch hẹn | Lượt khám | Đơn vị/phạm vi | Liên kết đáng chú ý |
|---|---|---|---|---|
| `BN-101` | `LH-101` | `LK-101` | Quầy A, thuộc `UQ-061` | Có chỉ định `CD-101`, kết quả `KQ-101`, chứng từ `HD-101` |
| `BN-102` | `LH-102` | `LK-102` | Quầy A, thuộc `UQ-061` | Đang chờ hoàn thành tiếp nhận |
| `BN-103` | `LH-103` | `LK-103` | Quầy B, không thuộc `UQ-061` | Chỉ được xử lý nếu có căn cứ quyền riêng phù hợp |
| `BN-101` | `LH-099` | `LK-099` | Lượt cũ ở đơn vị khác | Không thuộc `UQ-061` dù cùng hồ sơ người bệnh |

Quyền được giao gồm: đọc thông tin hành chính tối thiểu của hai lượt; xem giờ hẹn; đánh dấu đã đến; cập nhật ghi chú hàng đợi. Không gồm: đổi định danh gốc, gộp hồ sơ, đổi lịch hẹn khác, sửa chỉ định, đọc nội dung kết quả, duyệt điều chỉnh kết quả, cấp phát, hoàn tiền hoặc sửa phân bổ viện phí.

### 7.2. Diễn biến cần quan sát

| Thời điểm | Hành động/sự kiện | Kết quả mong đợi và căn cứ |
|---|---|---|
| 13:59 | `NV-B24` mở `LK-101` bằng căn cứ `UQ-061` | Từ chối vì chưa đến giờ, dù bản ghi đã được duyệt |
| 14:00 | `NV-B24` xem phần tiếp nhận của `LK-101` | Cho phép đúng trường dữ liệu được giao |
| 14:05 | `NV-B24` đánh dấu `LK-102` đã đến | Cho phép nếu trạng thái lượt còn phù hợp; lưu người thực hiện là `NV-B24` |
| 14:08 | `NV-B24` xem `LK-099` qua liên kết hồ sơ `BN-101` | Từ chối qua `UQ-061`; không suy rộng từ cùng người bệnh |
| 14:10 | `NV-B24` đề nghị xử lý một dịch vụ đã thu tiền ở `LK-101` | Chỉ được ghi nhận yêu cầu theo phần việc được giao; không được hủy chứng từ hoặc duyệt hoàn tiền |
| 14:19:50 | `NV-B24` mở ghi chú hàng đợi của `LK-101` | Có thể mở khi quyền còn hiệu lực |
| 14:20:00 | Phân công hỗ trợ A kết thúc, phân công B bắt đầu | `UQ-061` hết hiệu lực đúng mốc; quyền B được đánh giá theo căn cứ riêng |
| 14:20:05 | `NV-B24` lưu ghi chú đang mở của `LK-101` | Từ chối thay đổi qua `UQ-061`, không ghi một phần dữ liệu |
| 14:21 | `NV-B24` yêu cầu nội dung `KQ-101` | Từ chối; thao tác này chưa từng nằm trong ủy quyền, không chỉ sai về thời gian |
| 14:25 | `NV-A17` tiếp tục `LK-102` ở quầy A | Có thể cho phép qua phân công trực tiếp còn hiệu lực của `NV-A17`; việc `UQ-061` hết hạn không thu hồi quyền nguồn này |
| 15:00 | Ca và phân công A của `NV-A17` kết thúc | Đánh giá lại quyền nguồn; công việc tồn phải có người nhận hợp lệ, không tự hồi sinh `UQ-061` |

Nếu `NV-B24` vẫn còn một quyền trực tiếp hợp lệ trên `LK-101`, kết quả tổng thể ở 14:20:05 có thể khác. Dữ kiện bài này giả định không có quyền độc lập đó. Khi kiểm thử thực tế, cần kiểm kê mọi căn cứ quyền để không kết luận sai rằng thu hồi thất bại hoặc đã thu hồi toàn bộ.

### 7.3. Điểm giao với viện phí và kết quả

`HD-101` ghi tổng 500.000 đồng, gồm phần người bệnh chịu 300.000 đồng và phần bên bảo hiểm chịu 200.000 đồng theo dữ liệu đã được xác nhận trong tình huống. Tổng kiểm tra: 300.000 + 200.000 = 500.000 đồng. Đây là số liệu minh họa, không phải quy tắc xác định mức hưởng.

Nhân viên tiếp nhận chỉ thấy chỉ báo “đã thu” để chuyển yêu cầu đúng nơi, không mặc nhiên thấy toàn bộ khoản chi tiết. Người có quyền viện phí phải xử lý trạng thái dịch vụ, chứng từ và phần từng bên chịu theo luồng được duyệt. Hủy một dịch vụ đã thu tiền không đồng nghĩa tự hoàn 500.000 đồng cho người bệnh, vì số tiền từng bên chịu khác nhau và còn phải xác định chứng từ cần điều chỉnh. Hết ca của người nhập cũng không làm mất chứng từ hoặc đổi nghĩa vụ thanh toán.

Tương tự, `KQ-101` đã công bố không được sửa đè vì có bàn giao ca. Nếu phát sinh yêu cầu điều chỉnh, người có quyền phù hợp thực hiện theo quy trình phiên bản, lý do và phê duyệt riêng. Phiên bản trước, người tạo và thời điểm công bố vẫn được bảo toàn. Ủy quyền tiếp nhận không cấp quyền thực hiện bước này.

### 7.4. Đặc tả đầu ra và phân tích thiết kế

Bộ đầu ra mẫu gồm bản ghi `UQ-061` đã được sửa và duyệt cho khoảng **[14:00, 14:20)** ngày 12/08/2026, ma trận phạm vi ở mục 7.1, bảng quyết định ở mục 7.2 và các tiêu chí chấp nhận dưới đây. Bản ghi giữ người giao `NV-A17`, người nhận `NV-B24`, người duyệt `QL-03`, phạm vi `LK-101`/`LK-102`, nhóm trường tiếp nhận tối thiểu và lịch sử đề nghị cũ kết thúc 14:40. Không phát sinh quyền ủy quyền tiếp.

| Kiểm chứng | Dữ kiện kiểm tra | Kết quả cần chứng minh |
|---|---|---|
| Chưa bắt đầu | Yêu cầu qua `UQ-061` lúc 13:59 | Không trả dữ liệu lượt qua căn cứ này; thông báo không tiết lộ nội dung ngoài quyền |
| Đúng phạm vi | Tiếp nhận `LK-102` trong khoảng hiệu lực | Chỉ cập nhật trường cho phép, nhật ký đúng người thực hiện |
| Sai đối tượng | Truy cập `LK-099` hoặc lịch hẹn khác | Không suy rộng quyền từ cùng người bệnh |
| Đúng mốc kết thúc | Yêu cầu lúc 14:20:00 | Không còn được phép nhờ `UQ-061` |
| Màn hình cũ | Lưu sau 14:20 từ tab mở trước đó | Không ghi thay đổi bằng căn cứ đã mất hiệu lực |
| Không vượt loại thao tác | Đề nghị hoàn tiền hoặc sửa kết quả | Không thực hiện bằng quyền tiếp nhận |
| Quyền độc lập | Thu hồi ủy quyền nhưng còn quyền trực tiếp hợp lệ | Đánh giá đúng nguồn còn hiệu lực, không thu hồi lan ngoài phạm vi |
| Công việc tồn | `LK-102` chưa xong khi chuyển ca | Có nơi chịu trách nhiệm nhận tiếp, không kéo dài quyền cũ |
| Chứng từ và lưu vết | Kiểm tra `HD-101`, `KQ-101` sau hết ca | Giữ nguyên chứng từ, phân bổ và phiên bản nếu không có nghiệp vụ điều chỉnh hợp lệ |

Để hoàn tất đầu-cuối, bổ sung đầu ra bàn giao giả lập `BG-061`: lúc 14:20, `LK-102` được đưa vào hàng đợi tiếp nhận quầy A, đầu mối chịu trách nhiệm là `NV-A17` qua phân công trực tiếp còn hiệu lực. `NV-A17` xác nhận nhận việc lúc 14:21 và tiếp tục lúc 14:25 như bảng diễn biến. Ghi chú `LK-101` gửi lúc 14:20:05 bị từ chối, không trở thành bản cập nhật đã lưu; nếu có bản nháp được bảo quản, chỉ người có quyền hiện tại được tiếp tục. `UQ-061` hết hạn, nhưng `HD-101` và các phiên bản `KQ-101` vẫn còn nguyên; việc còn tồn lúc 15:00 phải được bàn giao tiếp theo quy trình.

Các lựa chọn thiết kế cần giải thích được:

1. **Gắn hai phân công thay vì chỉ gắn chức danh:** `NV-B24` vẫn là nhân viên tiếp nhận khi sang B, nhưng không còn nhiệm vụ hỗ trợ A. Vì vậy mốc 14:20 giới hạn quyền đúng nhu cầu, không phải khóa toàn bộ tài khoản.
2. **Khoanh theo lượt và trường dữ liệu:** tiếp nhận hai lượt chỉ cần dữ liệu hành chính tối thiểu. Cùng `BN-101` không mở thêm `LK-099`, kết quả hay quyền hoàn tiền; gộp hồ sơ cũng không được làm phình phạm vi.
3. **Quyết định tại điểm chấp nhận thay đổi:** quyền được kiểm tra lúc mở màn hình không đủ cho lần lưu sau đổi nhiệm vụ. Kết quả từ chối phải đi cùng bằng chứng không ghi một phần dữ liệu và nhật ký nêu đúng căn cứ hết hiệu lực.
4. **Tách kết thúc quyền khỏi nhận việc tồn:** nếu nhánh ngoại lệ là `NV-A17` không còn đủ điều kiện nhận `LK-102`, `BG-061` phải thể hiện việc chưa có người nhận và cảnh báo quản lý. Không thay đầu mối bằng tài khoản chung, không gia hạn `UQ-061` để che khoảng trống trách nhiệm.

## 8. Quyền và trách nhiệm khi công việc còn dang dở

| Công việc tồn | Trách nhiệm cần bàn giao | Giới hạn quyền phải giữ |
|---|---|---|
| Tiếp nhận chưa hoàn tất | Danh sách lượt, bước đang chờ, người/nhóm nhận tiếp | Không giao cả hồ sơ người bệnh nếu chỉ cần xử lý phần hành chính |
| Lịch hẹn có dấu hiệu trùng | Cờ cảnh báo và yêu cầu kiểm tra theo quy trình | Không tắt kiểm tra đặt trùng hoặc tự gộp hai lượt để giải quyết nhanh |
| Hồ sơ nghi trùng | Yêu cầu xác minh gửi tới người được phân quyền | Không cho người hỗ trợ tiếp nhận tự gộp hồ sơ; sau gộp vẫn phải giữ giới hạn quyền theo lượt |
| Dịch vụ đã thu tiền có yêu cầu hủy | Trạng thái dịch vụ, yêu cầu hủy, nơi chịu trách nhiệm chứng từ | Không biến quyền nhận yêu cầu thành quyền duyệt hoàn và thay đổi khoản từng bên chịu |
| Kết quả có yêu cầu điều chỉnh | Mã yêu cầu, phiên bản và người/nhóm xử lý | Không cho người hết quyền tiếp tục chỉnh bản nháp hay bản đã công bố |
| Cấp phát chưa hoàn tất | Trạng thái giao dịch và đầu mối nhận tiếp | Không đổi người thực hiện trên lịch sử hoặc cấp phát lặp chỉ vì chuyển ca |

Bàn giao nên ghi mã đối tượng, trạng thái và bước chờ; chỉ đưa nội dung nhạy cảm khi cần và người nhận có quyền tương ứng. Việc nhận bàn giao có thể cần xác nhận của người nhận hoặc quản lý, nhưng không được để trạng thái “chờ xác nhận” kéo dài quyền của người giao ngoài thời hạn.

Nếu chưa có người nhận hợp lệ, quản lý phải thấy cảnh báo công việc tồn. Cách giải quyết là phân công lại và cấp quyền đúng quy trình, không giữ tài khoản cũ mở cho người tiếp theo hoặc mượn danh tính để hoàn tất hồ sơ.

## 9. Nhật ký và bằng chứng kiểm soát

Nhật ký phải trả lời được: ai thực hiện, dùng quyền nào, trên đối tượng nào, vào thời điểm nào, tại sao được hoặc không được phép.

Ví dụ một bản ghi quyết định từ chối trong tình huống:

```text
Thời điểm quyết định: 2026-08-12T14:20:05+07:00
Người thực hiện: NV-B24
Hành động: cập nhật ghi chú hàng đợi
Đối tượng: LK-101
Căn cứ đề nghị: UQ-061
Phân công được tham chiếu: hỗ trợ quầy A
Kết quả: từ chối
Lý do nghiệp vụ: phân công nhận đã kết thúc lúc 14:20
Dữ liệu nghiệp vụ đã ghi: không
Mã tương quan: YC-GL-142005
```

Ngoài nhật ký thao tác, cần lưu lịch sử tạo, duyệt, sửa, thu hồi và hết hạn của ủy quyền. Không ghi đè người thực hiện thành người ủy quyền. Không ghi toàn bộ nội dung kết quả hoặc thông tin nhạy cảm vào nhật ký chỉ để chứng minh có truy cập; ưu tiên mã, loại thao tác và dữ kiện kiểm soát cần thiết. Người được xem nhật ký cũng phải có phạm vi được cấp riêng.

Một bộ bằng chứng vận hành hữu ích gồm:

- Danh sách ủy quyền đang hiệu lực và căn cứ nhiệm vụ còn tồn tại.
- Danh sách nhiệm vụ đã kết thúc nhưng còn ủy quyền chưa kết thúc đúng mốc.
- Các hành động bị từ chối do hết hạn hoặc đổi nhiệm vụ, phân biệt với lỗi trạng thái chứng từ.
- Công việc chưa có người nhận sau chuyển ca.
- Các lần sửa mốc thời gian, thu hồi rồi cấp lại, hoặc thay đổi phạm vi bất thường.

Cần phân biệt thời điểm sự kiện có hiệu lực với thời điểm hệ thống nhận được sự kiện. Nếu thông tin đổi ca được nhập muộn, lưu cả hai để điều tra tác động; không xóa hoặc sửa lịch sử nhằm làm như quyền đã được kiểm soát đúng từ đầu. Các hành động trong khoảng lệch cần được rà soát theo quy trình, không tự đảo giao dịch hàng loạt.

Khi đặc tả bằng chứng, có thể đối chiếu cách [HL7 FHIR R5 AuditEvent](https://hl7.org/fhir/R5/auditevent.html) mô tả người tham gia, đối tượng, thời điểm xảy ra, thời điểm ghi nhận và kết quả sự kiện. Việc tham khảo cấu trúc nhật ký không tự tạo cơ chế cấp quyền, cũng không bắt buộc bài phân tích nghiệp vụ phải triển khai FHIR.

## 10. Các quyết định BA phải chốt với đơn vị vận hành

Những câu hỏi dưới đây là quyết định đặc thù quyền theo ca, không phải danh sách kỹ thuật chung:

1. **Nguồn phân công nào có thẩm quyền?** Lịch nhân sự, trưởng quầy hay hệ thống điều phối xác định thời điểm nhận và kết thúc nhiệm vụ? Ai được sửa một ca đã có giao dịch?
2. **Ủy quyền có phụ thuộc người giao còn làm nhiệm vụ không?** Mô hình bài này trả lời có. Nếu dùng quyền phân công của đơn vị thay vì của cá nhân, phải tách thành căn cứ khác và quy định người cấp rõ ràng.
3. **Phạm vi là danh sách cố định hay hàng đợi động?** Danh sách cố định chỉ gồm các lượt đã chọn. Hàng đợi động phải có tiêu chí gia nhập, rời khỏi và cách xử lý một lượt đang mở khi chuyển nơi xử lý.
4. **Thao tác nào không được ủy quyền?** Cần chốt riêng cho gộp hồ sơ, thay định danh, công bố/điều chỉnh kết quả, hoàn tiền, sửa phân bổ viện phí, cấp phát và xuất dữ liệu.
5. **Tác vụ dang dở được chấp nhận tại điểm nào?** Quy định mốc kiểm tra quyền cho lưu nháp, xác nhận cuối, tác vụ nền và giao tệp xuất.
6. **Ai được biết thông tin bàn giao?** Quản lý điều phối có thể chỉ cần mã và trạng thái, không cần thấy nội dung chuyên môn hoặc toàn bộ dữ liệu bảo hiểm.
7. **Khi một nguồn dữ liệu quyền chậm cập nhật thì làm gì?** Chốt hành động bị dừng, thông báo cho vận hành và người có thẩm quyền xử lý, thay vì để từng nhóm phần mềm tự quyết.
8. **Làm sao biết công việc không bị bỏ sót?** Có hàng đợi công việc chưa nhận, đầu mối chịu trách nhiệm và cơ chế đối chiếu sau chuyển ca.

Đầu ra phân tích nên thể hiện được ma trận hành động–đối tượng–trường dữ liệu, trạng thái và sự kiện của ủy quyền, quy tắc thời điểm, luồng bàn giao, nhật ký và các kết quả mong đợi khi đổi nhiệm vụ. Một yêu cầu chỉ ghi “tự khóa khi hết ca” chưa đủ để triển khai nhất quán.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ kiểm tra chức danh lúc đăng nhập, tab cũ vẫn lưu được sau đổi quầy | Đồng nhất phiên đăng nhập với nhiệm vụ; người đã rời A vẫn sửa dữ liệu A | Kiểm tra căn cứ quyền hiện tại tại điểm chấp nhận nghiệp vụ. Sai: mở lúc 14:10 nên lưu lúc 14:22; đúng: từ chối qua `UQ-061` sau 14:20 |
| Duyệt đề nghị đến 14:40 dù phân công nhận chỉ đến 14:20 | Không giao các giới hạn thời gian; tạo khoảng quyền không có nhiệm vụ bảo đảm | Hiển thị giới hạn 14:20, yêu cầu sửa đề nghị rồi duyệt lại; kiểm thử ngay trước và đúng mốc kết thúc |
| Chọn cả hồ sơ `BN-101` vì được giao `LK-101` | Dùng quan hệ liên kết làm căn cứ cấp quyền; lộ lượt cũ, kết quả và dữ liệu bảo hiểm | Ghi rõ lượt, thao tác, nhóm trường; thử cả `LK-099`, lịch mới và hồ sơ sau gộp để chứng minh không nới phạm vi |
| Thu hồi `UQ-061` bằng cách xóa mọi quyền của `NV-B24` | Không phân biệt căn cứ độc lập; nhân viên không thể tiếp nhận tại quầy B dù được phân công đúng | Chấm dứt căn cứ phụ thuộc A, giữ và kiểm tra riêng căn cứ B; hạn chế bắt buộc như khóa tài khoản vẫn phải được áp dụng |
| Dùng tài khoản người giao hoặc sửa tên tác giả thành người nhận ca | Đánh đồng chuyển trách nhiệm với chuyển danh tính; không thể giải trình ai đã làm | Người nhận dùng tài khoản riêng; lưu người thực hiện, mã ủy quyền và phiên bản phân công; giữ nguyên tác giả chứng từ cũ |
| Xóa ủy quyền hết hạn hoặc tự hủy chứng từ khi đóng ca | Nhầm kết thúc quyền với kết thúc hồ sơ nghiệp vụ; mất bằng chứng, sai tiền hoàn và mất phiên bản kết quả | Giữ lịch sử hết hạn/thu hồi, bàn giao việc tồn; chỉ điều chỉnh dịch vụ, khoản từng bên chịu và kết quả theo quyền, quy trình riêng |
| Chờ thông báo hoặc tác vụ quét hết hạn rồi mới chặn thao tác | Trạng thái hiển thị chậm trở thành căn cứ cấp quyền; xuất tệp hoặc lưu sửa ngoài thời hạn | Đánh giá thời gian và phân công ở mỗi điểm sử dụng; khi không xác nhận được quyền thì dừng thao tác cần ủy quyền, không tự kéo dài |

## Bài thực hành

Tất cả dữ kiện đều giả lập. Mỗi bài độc lập, mỗi nhánh trong một bài cũng độc lập; giữ dữ kiện mục 7 nếu không có thay đổi được nêu rõ. Không cộng dồn sự kiện giữa các nhánh.

1. **Tính giới hạn hiệu lực.** Nhánh A: `NV-B24` chuyển quầy B lúc 14:12 thay vì 14:20, còn `NV-A17` làm A đến 15:00. Nhánh B: `NV-B24` hỗ trợ A tới 16:00, ca nguồn vẫn kết thúc 15:00, đề nghị ủy quyền 14:00–15:30 và chưa có giới hạn ngắn hơn khác. Đầu ra: khoảng hiệu lực từng nhánh, quyết định cho yêu cầu lúc 14:15 ở A và đề nghị 15:30 ở B; nêu căn cứ chặn và cách sửa đề nghị.
2. **Đối chiếu tab cũ và căn cứ độc lập.** Nhánh A: `NV-B24` mở `LK-101` lúc 14:10, gửi cập nhật lúc 14:22, không có quyền khác trên lượt đó. Nhánh B: quản lý thu hồi `UQ-061` lúc 14:11; lúc 14:12, quyền trực tiếp `QTT-024` vẫn cho `NV-B24` xem một số trường hành chính của `LK-101`, không cho sửa và không có hạn chế bắt buộc khác. Đầu ra: bảng quyết định cho lưu ở A, xem và sửa ở B; liệt kê dữ kiện phải kiểm tra và nội dung nhật ký đủ phân biệt thu hồi đúng với thu hồi thất bại.
3. **Bảo toàn tác giả khi điều chỉnh kết quả.** `KQ-101` phiên bản 1 do `NV-K11` tạo lúc 13:30 và công bố lúc 13:40. Sau bàn giao, `NV-K22` có quyền phù hợp và nhận yêu cầu điều chỉnh `DC-101` lúc 14:25; lý do và phê duyệt sẽ được ghi qua quy trình riêng. Đầu ra: ba tiêu chí chấp nhận về phiên bản cũ, phiên bản điều chỉnh và quyền tại thời điểm thực hiện; trả lời có được đổi tác giả phiên bản 1 sang `NV-K22` không. Chỉ đặc tả lưu vết, không viết nội dung chuyên môn của kết quả.
4. **Bàn giao dịch vụ đã thu tiền.** Lúc 14:20, `UQ-061` hết hiệu lực; có yêu cầu hủy `CD-101` chưa được duyệt. `HD-101` đã thu, tổng 500.000 đồng gồm người bệnh 300.000 đồng và bảo hiểm 200.000 đồng; ghi chú hàng đợi có bản nháp chưa lưu. Đầu ra: bản bàn giao nêu trạng thái của chỉ định, chứng từ, bản nháp; phần từng bên chịu; vai trò cần nhận yêu cầu. Giải thích vì sao không tự hủy dịch vụ, hoàn 500.000 đồng cho người bệnh hoặc xóa bản nháp khi đóng ca.
5. **Giữ phạm vi khi trùng lịch và gộp hồ sơ.** Trong biến thể này, `LH-101` hẹn `BN-101` lúc 14:30 tại đơn vị A; lịch mới `LH-104` của cùng người bệnh cũng lúc 14:30 tại đơn vị C. Hồ sơ `BN-101D` nghi trùng sau đó được người có thẩm quyền xác minh và gộp vào `BN-101`, kéo theo liên kết lượt cũ `LK-088`. `UQ-061` vẫn chỉ định danh `LK-101`, `LK-102` và `NV-B24` không có quyền khác. Đầu ra: quyết định truy cập lịch mới và `LK-088` trước/sau gộp; hai yêu cầu kiểm chứng cảnh báo trùng lịch và giới hạn quyền sau gộp; chỉ rõ việc phải chuyển cho đầu mối được phân quyền, không tự gộp hay tắt kiểm tra lịch.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Giới hạn hiệu lực:** Nhánh A là [14:00, 14:12); từ chối yêu cầu 14:15 qua `UQ-061` vì phân công nhận đã kết thúc. Người giao còn làm việc không đủ duy trì quyền của người nhận đã chuyển nhiệm vụ. Nhánh B có thể đề nghị tối đa [14:00, 15:00) sau khi sửa và được duyệt; từ chối duyệt đến 15:30 vì vượt ca/quyền nguồn. Kéo dài ca người nhận không mở rộng nguồn quyền. Nếu đổi nhiệm vụ ở A phát sinh sau duyệt, phải lưu mốc thu hồi trước hạn 14:12 và lý do, không sửa xóa khoảng dự kiến cũ.
2. **Tab cũ và căn cứ độc lập:** A: từ chối lưu lúc 14:22, không ghi một phần; kiểm tra danh tính, phân công hiện tại, mọi căn cứ còn hiệu lực, lượt, trường, hành động và trạng thái tại điểm chấp nhận thay đổi. B: xem đúng trường được phép qua `QTT-024`; sửa bị từ chối vì `QTT-024` không cho sửa và `UQ-061` đã thu hồi. Xem được không chứng minh thu hồi thất bại. Nhật ký phải thể hiện người thực hiện `NV-B24`, thời điểm, đối tượng `LK-101`, hành động, căn cứ thực sự dùng hoặc căn cứ bị từ chối, phiên bản phân công, kết quả và lý do; không ghi như thể việc xem được phép nhờ `UQ-061`.
3. **Kết quả:** Tiêu chí 1: phiên bản 1 vẫn giữ `NV-K11`, các mốc tạo/công bố và nội dung cũ, vì người nhận ca không phải tác giả hồi tố. Tiêu chí 2: nếu điều chỉnh được chấp thuận, phiên bản mới liên kết phiên bản trước và `DC-101`, lưu `NV-K22`, lý do, phê duyệt và thời điểm mới, không sửa đè. Tiêu chí 3: kiểm tra quyền điều chỉnh/công bố phù hợp của người thực hiện tại từng bước cần quyền, không dựa vào `UQ-061` tiếp nhận hoặc việc có tên trong bàn giao. Đề nghị điều chỉnh chưa đồng nghĩa đã được phép công bố phiên bản mới.
4. **Dịch vụ và tiền:** Bản bàn giao giữ `CD-101` với yêu cầu hủy đang chờ, `HD-101` đã thu và phân bổ 300.000 + 200.000 = 500.000 đồng, bản nháp ở nơi được kiểm soát và đầu mối nhận tiếp. Chuyển yêu cầu đến vai trò có quyền xử lý dịch vụ và viện phí; chỉ cung cấp trường cần thiết cho mỗi bên. Hết quyền không phải phê duyệt hủy, hoàn tiền hay xóa dữ liệu. Không coi phần bảo hiểm chịu là tiền hoàn cho người bệnh; số điều chỉnh/hoàn chỉ xác định theo chứng từ và quy trình được duyệt. Người hết quyền không được tiếp tục đọc/sửa bản nháp dù bản nháp được bảo quản cho người nhận hợp lệ.
5. **Trùng lịch và gộp hồ sơ:** `LH-104` và `LK-088` không được mở bằng `UQ-061`, cả trước lẫn sau gộp; không có căn cứ liên quan để cho truy cập. Kiểm chứng 1: tạo dữ liệu lịch 14:30 trùng thời điểm cho cùng người bệnh phải được đưa vào kiểm tra/cảnh báo theo quy tắc đặt lịch của cơ sở, chỉ đầu mối có quyền được xem đủ chi tiết và quyết định xử lý; cảnh báo không tự cho phép người hỗ trợ đổi lịch ngoài phạm vi. Kiểm chứng 2: sau gộp do người có thẩm quyền thực hiện, thử truy cập `LK-088` phải vẫn bị từ chối qua ủy quyền chỉ gồm hai lượt ban đầu. Giữ liên kết gộp và lịch sử quyết định để chứng minh không có việc mở rộng quyền từ quan hệ cùng hồ sơ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có tên trong lịch ca và giữ chức danh tiếp nhận chưa đủ để đọc mọi hàng đợi?
2. Một bản bàn giao đã gửi và một bản ủy quyền đã duyệt nhưng chưa tới giờ bắt đầu chứng minh được những điều gì, và chưa chứng minh được điều gì?
3. Hết hạn khác thu hồi trước hạn thế nào? Kéo dài lịch ca có tự phục hồi một ủy quyền đã thu hồi không?
4. Vì sao không thể cam kết rằng thu hồi quyền sẽ làm biến mất mọi bản in hoặc tệp đã tải hợp lệ trước đó?
5. Nếu hệ thống nhận thông tin đổi nhiệm vụ muộn, vì sao cần lưu cả thời điểm hiệu lực và thời điểm nhận/ghi sự kiện?
6. Vì sao người vận hành cần quyền riêng để xem nhật ký, và nhật ký không nên sao chép toàn bộ nội dung kết quả?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Lịch ca là kế hoạch nhân sự, chức danh xác định loại công việc; còn quyền cần phân công thực tế, phạm vi dữ liệu, thao tác và điều kiện tại thời điểm dùng. Nếu bỏ qua các điều kiện này, cùng chức danh có thể đọc dữ liệu không liên quan nhiệm vụ.
2. Bản bàn giao đã gửi chỉ cho thấy thông tin công việc đã được chuyển, chưa chứng minh có người nhận hợp lệ. Bản ủy quyền đã duyệt cho thấy được chấp thuận về điều kiện, nhưng chưa tới giờ vẫn không tạo quyền đang hiệu lực. Cần kiểm tra riêng nhận trách nhiệm và quyền truy cập tại thời điểm thực hiện.
3. Hết hạn xảy ra tại mốc cuối đã xác định; thu hồi làm quyền dừng bởi sự kiện hoặc quyết định trước mốc đó và cần lưu lý do. Kéo dài lịch ca không tự phục hồi quyền đã thu hồi, vì căn cứ cũ đã bị chấm dứt; muốn làm tiếp phải có quyết định cấp lại/phê duyệt phù hợp.
4. Bản sao đã rời hệ thống có thể vẫn tồn tại dù truy cập mới đã bị chặn. Vì vậy cần hạn chế xuất theo nhu cầu, quy tắc lưu giữ và xử lý bản sao đã xuất; không hứa thu hồi quyền có thể xóa mọi bản sao từ xa.
5. Hai mốc phản ánh sự kiện có hiệu lực khi nào và hệ thống biết khi nào. Chênh lệch giúp nhận diện hành động phải rà soát và độ trễ kiểm soát; sửa lịch sử cho hai mốc trùng nhau sẽ che mất bằng chứng thay vì khắc phục sai lệch.
6. Nhật ký có mã người bệnh, quan hệ công việc và dấu vết truy cập nên bản thân nó cũng cần bảo vệ. Mã đối tượng, thao tác, người thực hiện, căn cứ và kết quả thường đủ để điều tra; sao chép cả kết quả nhạy cảm làm tăng dữ liệu bị phơi lộ mà không cần thiết cho mục đích kiểm soát.

</details>

## Checklist nghiệm thu

- [ ] Người giao, người nhận và người duyệt có danh tính riêng; nhật ký không thay người thực hiện bằng người ủy quyền.
- [ ] Bản ghi ủy quyền tham chiếu đúng phân công nguồn, phân công nhận và điều kiện vai trò; không cho ủy quyền tiếp trong mô hình này.
- [ ] Khoảng [bắt đầu, kết thúc) dùng mốc muộn nhất/sớm nhất phù hợp; đề nghị vượt giới hạn phải sửa và duyệt lại, không cấp ngầm phần vượt.
- [ ] Kiểm thử chưa tới giờ, ngay trước và đúng mốc kết thúc, ca qua ngày có ngày/múi giờ, đổi nhiệm vụ sớm và khóa tài khoản.
- [ ] Ma trận ghi rõ lượt, hành động, trường dữ liệu; liên kết cùng người bệnh, lịch hẹn mới và gộp hồ sơ không tự mở thêm phạm vi.
- [ ] Khi thu hồi một căn cứ, quyền trực tiếp độc lập được đánh giá riêng; hạn chế bắt buộc không bị bỏ qua bởi căn cứ khác.
- [ ] Tab cũ, lưu sau đổi ca, thao tác hàng loạt, tạo/giao tệp xuất đều được kiểm tra quyền hiện tại; không xác nhận được quyền thì dừng thao tác cần ủy quyền.
- [ ] Công việc tồn có hàng đợi, đầu mối và trạng thái nhận; chưa có người nhận tạo cảnh báo, không kéo dài quyền người cũ hoặc dùng tài khoản chung.
- [ ] Hết quyền không tự hủy chỉ định, xóa bản nháp, ghi đè kết quả hay thay khoản từng bên chịu; dữ liệu giả lập xác nhận 300.000 + 200.000 = 500.000 đồng, không mặc định hoàn toàn bộ cho người bệnh.
- [ ] Lịch sử duyệt/sửa/thu hồi/hết hạn và quyết định cho phép/từ chối có căn cứ, mốc hiệu lực lẫn mốc ghi nhận; quyền đọc nhật ký được kiểm soát và không ghi thừa dữ liệu nhạy cảm.

## 11. Kết luận

Quyền theo ca phải bám nhiệm vụ đang có hiệu lực, không bám việc một người còn đăng nhập hoặc còn giữ màn hình cũ. Một thiết kế tốt thu hồi đúng quyền, đúng thời điểm và đúng phạm vi; đồng thời giữ nguyên lịch sử và làm rõ ai nhận công việc còn lại.

Điểm kiểm tra quyết định là: **sau khi đổi nhiệm vụ, ai còn được làm gì trên đối tượng nào, căn cứ vào đâu, và việc chưa xong được chuyển cho ai?** Nếu chưa trả lời được cả bốn phần, quy trình ủy quyền vẫn còn khoảng trống vận hành.

## Tài liệu tham khảo

Các nguồn sau dùng để tra cứu nguyên tắc thiết kế và bằng chứng kiểm soát. Quy tắc ca, phê duyệt và phạm vi chi tiết trong bài là chính sách giả lập cần cơ sở xác nhận; các nguồn này không thay thế việc đối chiếu quy định áp dụng tại Việt Nam.

1. [NIST SP 800-162: Guide to Attribute Based Access Control (ABAC) Definition and Considerations](https://csrc.nist.gov/pubs/sp/800/162/upd2/final). Tra cứu mô hình quyết định quyền theo thuộc tính chủ thể, đối tượng, thao tác và bối cảnh, làm cơ sở phân tích phân công và thời điểm sử dụng quyền.
2. [NIST SP 800-53 Rev. 5: Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/Pubs/sp/800/53/r5/upd1/Final). Tra cứu AC-2 về quản lý tài khoản gắn thay đổi nhân sự, AC-3 về thực thi quyền, AC-6 về đặc quyền tối thiểu và AU-3 về nội dung bản ghi kiểm toán; trang xuất bản cũng dẫn các bản cập nhật kiểm soát.
3. [HL7 FHIR R5: AuditEvent](https://hl7.org/fhir/R5/auditevent.html). Tra cứu cách biểu diễn người tham gia, đối tượng, quyết định truy cập, thời điểm xảy ra/ghi nhận và kết quả sự kiện trong bối cảnh dữ liệu y tế; không coi tài nguyên nhật ký là cơ chế cấp quyền.
