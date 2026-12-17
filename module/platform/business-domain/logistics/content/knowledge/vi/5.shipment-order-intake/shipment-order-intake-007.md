# Sửa thông tin đơn trước và sau khi đã điều phối lấy hàng

> Sửa một yêu cầu chưa được giao việc khác với thay chỉ dẫn mà nhân viên đang thực hiện ngoài hiện trường. Thông tin mới chỉ được coi là đã áp dụng khi xác định được đúng phần hàng, công việc bị ảnh hưởng và bằng chứng tiếp nhận chỉ dẫn; việc sửa màn hình không làm hàng, chứng từ hoặc tiền đã phát sinh tự thay đổi.

## Mục tiêu học tập

- Phân biệt sửa nhu cầu chưa giao việc với thay chỉ dẫn đã phát hành, điều chỉnh phần đã nhận giữ và sửa sai sự kiện.
- Khoanh phạm vi được sửa theo từng kiện, công việc lấy, vận đơn và lần giao thay vì dùng một trạng thái đầu đơn.
- Lập kết quả trước/sau có phiên bản, người duyệt, điều kiện dừng quyền nhận cũ và bằng chứng người thực hiện tiếp nhận bản mới.
- Kiểm chứng quyết định khi bản tin đến muộn, gửi trùng hoặc thiết bị ngoại tuyến mà không tạo hai quyền nhận cùng phần hàng.
- Đối chiếu COD còn phải thu, tiền đã thực thu và tiền đã nộp sau thay đổi; xác định việc còn mở cùng chủ xử lý.

Một cửa hàng đổi điểm lấy hàng sau khi nhân viên đã xuất phát. Bộ phận tiếp nhận sửa địa chỉ trên đơn và báo “đã cập nhật”, trong khi thiết bị của nhân viên đang mất mạng vẫn hiển thị địa chỉ cũ. Nhân viên có thể đến sai nơi, hoặc đã nhận một phần hàng ở nơi cũ trước khi hệ thống biết. Nếu xóa nhiệm vụ cũ và tạo lại toàn bộ, doanh nghiệp còn có nguy cơ lấy hai lần, cấp thêm vận đơn hoặc mất dấu bên đang giữ kiện.

Bài học tập trung vào quy tắc nghiệp vụ của thay đổi, không hướng dẫn thiết kế biểu mẫu BA chung. Mọi mã, mốc giờ, số tiền, ngưỡng và quyền phê duyệt trong tình huống là giả định của một dịch vụ học tập. Chính sách thực tế cần được chốt với đơn vị vận hành, khách hàng và đối tác liên quan; không suy ra từ tên trạng thái trên phần mềm.

## 1. Xác định đang sửa yêu cầu nào và ảnh hưởng đến đối tượng nào

Trước khi xét có được sửa hay không, phải phân biệt bốn đối tượng:

| Đối tượng | Điều nó đại diện | Một thay đổi có thể tác động đến đâu? | Điều không được tự suy ra |
| --- | --- | --- | --- |
| Đơn hàng hoặc yêu cầu dịch vụ | Nhu cầu được khách gửi, phạm vi hàng và điều kiện đã chấp thuận | Điểm lấy, người liên hệ, dịch vụ, phần hàng cần thực hiện | Đơn đã sửa không chứng minh kiện đã chuyển địa điểm |
| Kiện hàng | Đơn vị vật lý có định danh đang được nhận giữ, di chuyển hoặc bàn giao | Phạm vi lấy một phần, điều kiện xử lý, nhãn và nơi giữ | Đổi một trường của đơn không tạo hoặc xóa kiện thực tế |
| Vận đơn | Phạm vi dịch vụ và liên kết theo dõi của bên vận chuyển | Tuyến, phạm vi kiện, điều kiện giao; có thể cần hồ sơ điều chỉnh theo dịch vụ | Tạo vận đơn mới không làm kiện cũ biến mất hoặc xóa lịch sử nhận giữ |
| Lần giao | Một lần thực hiện công việc giao cho người nhận, có phạm vi và kết quả | Chỉ dẫn trước lần giao tiếp theo, điều kiện nhận và số COD cần thu | Sửa chỉ dẫn không đổi kết quả của lần giao đã xảy ra |

Nhiệm vụ **lấy hàng** là một công việc riêng, không gọi nó là lần giao cuối. Một nhiệm vụ lấy có thể dự kiến ba kiện nhưng thực nhận hai kiện; một lần giao có thể kết thúc với một kiện được nhận và một kiện hẹn lại. Hồ sơ thay đổi phải ghi được phạm vi chi tiết đó, không chỉ tham chiếu số đơn ở đầu trang.

Ví dụ, “đổi địa chỉ của đơn DH-47” còn thiếu ba câu trả lời: đổi điểm lấy hay điểm giao, đổi cho những kiện nào, và áp dụng cho công việc chưa làm hay sửa thông tin của sự việc đã xảy ra? Đề nghị “sửa điểm lấy của K-C chưa nhận, chuyển sang kho B cho nhiệm vụ tiếp theo” mới đủ rõ để xét tác động vận hành.

Một giao dịch thương mại có thể được đổi số lượng, nhưng nếu hàng đã bàn giao vào mạng thì phần thay đổi phải đi qua quy trình xử lý hàng tương ứng. Không được giảm số kiện của đơn từ ba xuống hai chỉ để làm cho bảng kê thực nhận “khớp”, khi kiện thứ ba vẫn là một phần nhu cầu chưa được giải quyết.

## 2. Các mốc quyết định trước và sau điều phối

“Đã điều phối” không phải một ranh giới đủ chi tiết. Cần biết nhiệm vụ mới được tạo, đã gửi, bên thực hiện đã nhận, đã bắt đầu di chuyển hay đã nhận hàng vật lý. Mỗi mốc làm tăng số người và phần việc có thể bị ảnh hưởng.

| Mốc của phần việc lấy hàng | Căn cứ quan sát | Cách xử lý thay đổi phù hợp | Kết luận chưa được phép |
| --- | --- | --- | --- |
| Chưa có phân công | Không có nhiệm vụ hiệu lực cho phạm vi đó | Kiểm điều kiện, chốt bản yêu cầu mới và lập kế hoạch từ bản đó | Mọi trường đều sửa tự do, kể cả điều kiện đã được bên khác chấp thuận |
| Có kế hoạch nội bộ nhưng chưa phát hành | Có nhiệm vụ dự kiến, chưa giao người thực hiện | Đánh giá lại tuyến, thời gian, năng lực; thay hoặc hủy phần kế hoạch bị ảnh hưởng | Sửa đầu đơn là kế hoạch tự đồng bộ đầy đủ |
| Đã phát hành nhưng chưa xác nhận nhận | Có dấu gửi chỉ dẫn, chưa có xác nhận đủ căn cứ | Thu hồi hoặc thay thế có theo dõi; chưa coi “chưa thấy nhận” là “chắc chắn chưa đọc” | Có thể tạo thêm nhiệm vụ cho cùng phần hàng mà không kiểm nhiệm vụ cũ |
| Người thực hiện đã nhận hoặc đang đến | Có xác nhận, liên hệ hoặc dấu thực hiện | Phối hợp điều phối, xác nhận phạm vi dừng/thay; xem chi phí và giờ hẹn | Gửi thông báo là thay đổi đã có hiệu lực ngoài hiện trường |
| Đã nhận một phần hàng | Bằng chứng bàn giao chỉ rõ từng kiện, bên nhận và thời điểm | Giữ nguyên sự việc đã nhận; xét thay đổi riêng cho phần chưa nhận | Đổi điểm lấy chung để mọi kiện có cùng điểm xuất mới |
| Đã nhận đủ vào mạng | Có đủ xác nhận thực nhận trong phạm vi dịch vụ | Phân loại thành điều chỉnh chỉ dẫn vận chuyển/giao, chặn chuyển tiếp hoặc hoàn theo quy trình | Đơn vị vận chuyển không còn giữ hàng vì khách bấm hủy |
| Đã giao một phần hoặc toàn bộ | POD hợp lệ cho đúng kiện và lần giao | Chỉ xét phạm vi còn mở; tiền đã thu và kết quả đã xác nhận có quy trình sửa sai riêng | Sửa COD hay địa chỉ ở đầu đơn sẽ viết lại POD và khoản thu cũ |

Các mốc trên cần đánh giá **theo từng phần hàng**, không chỉ lấy trạng thái cao nhất của đơn. Khi hai kiện đã nhận và một kiện chưa lấy, có thể tồn tại hai quyết định khác nhau trong cùng đề nghị: không đổi địa điểm nhận của hai kiện đã bàn giao, nhưng cho đổi điểm lấy của kiện còn lại sau khi giải quyết phân công cũ.

Cũng phải tách “sự việc đã xảy ra” khỏi “hệ thống đã biết”. Nhân viên nhận kiện lúc 08:18 khi mất mạng, còn máy chủ nhận dữ liệu lúc 08:35. Trong khoảng đó, bộ phận tiếp nhận có thể chưa đủ căn cứ xác định hàng chưa nhận. Nếu thay đổi cần bảo đảm dừng lấy, trạng thái thích hợp là chờ xác minh hoặc chờ xác nhận dừng, không phải tự kết luận việc lấy chưa xảy ra.

## 3. Phân loại trường sửa theo ảnh hưởng vận hành

Không nên áp dụng một luật duy nhất như “đơn chưa lấy thì được sửa mọi thứ” hoặc “đã điều phối là khóa toàn bộ”. Có thay đổi chỉ bổ sung hướng dẫn tiếp cận, có thay đổi làm chuyển tuyến và nghĩa vụ tiền.

| Nhóm thông tin | Câu hỏi phải kiểm | Ảnh hưởng có thể phát sinh | Quy tắc giữ dấu vết |
| --- | --- | --- | --- |
| Liên hệ, hướng dẫn vào kho | Có đổi người có quyền giao hàng, cổng nhận hay chỉ sửa lỗi gõ? | Nhân viên gọi nhầm, đi sai cổng, nhận từ người không được chỉ định | Giữ bản đã gửi và mốc chỉ dẫn mới được tiếp nhận |
| Điểm lấy, ngày hoặc khung giờ lấy | Hàng còn ở đâu, bên thực hiện đã đến chưa, điểm mới có phục vụ không? | Đổi tuyến, bỏ lỡ giờ chốt, thêm nhiệm vụ hoặc thay người lấy | Không sửa hồi tố địa điểm của biên bản thực nhận cũ |
| Điểm giao, người nhận | Có cùng vùng dịch vụ, điều kiện nhận, COD và người có quyền yêu cầu không? | Đổi tuyến/chặng cuối, lịch hẹn, phí và bằng chứng nhận | Bản điều chỉnh gắn đúng kiện; không thay người nhận trên POD đã chốt |
| Danh sách hàng, số kiện dự kiến | Có thay nhu cầu hay chỉ chỉnh kê khai? Hàng đã đóng, dán nhãn hay nhận giữ chưa? | Tách/gộp, thay nhãn, thay khả năng xếp dỡ, chênh kê khai | Giữ lượng ban đầu, phần bổ sung/loại trừ và kết quả thực nhận riêng |
| Khối lượng, kích thước, đặc tính hàng | Số mới là khai lại hay kết quả đo có bằng chứng? | Đổi điều kiện nhận, phương tiện, công đoạn, phí và an toàn xử lý | Không biến lời khai mới thành số đã kiểm đo |
| Dịch vụ và thời hạn | Có thay cam kết được chấp thuận, lịch làm việc hoặc đối tác không? | Phải kiểm năng lực, giá, giờ chốt và quyền sửa cam kết | Giữ cam kết gốc; ETA mới không tự thay thời hạn cũ |
| COD, bên trả phí, cách thanh toán | Khoản nào đã thu, nộp hoặc ghi đối soát? Ai được duyệt thay đổi? | Thu sai, thu trùng, làm mất dấu thiếu nộp | Tách COD dự kiến, số được phép thu ở lần tới và giao dịch đã phát sinh |

Việc sửa một số liên hệ cũng có thể quan trọng nếu số đó dùng để xác nhận bàn giao. Ngược lại, sửa lỗi chính tả của ghi chú không nhất thiết yêu cầu tính lại toàn bộ tuyến. Đơn vị vận hành cần chốt danh sách trường, mức rủi ro và người duyệt, thay vì để nhân viên tự đánh giá theo cảm tính.

Một đề nghị có thể gồm nhiều nhóm. Chẳng hạn đổi địa chỉ sang khu vực khác kèm đổi lịch và giảm COD. Cần nêu rõ các thay đổi có bắt buộc được duyệt cùng nhau không. Nếu người gửi chỉ chấp thuận phương án khi cả địa chỉ và giá mới được đáp ứng, hệ thống không được âm thầm áp dụng riêng địa chỉ rồi để phần giá chờ xử lý.

## 4. Hồ sơ thay đổi: đề nghị khác với hiệu lực thực hiện

Một hồ sơ thay đổi tốt không chỉ lưu giá trị trước/sau. Nó phải giải thích được **ai yêu cầu, yêu cầu sửa trên căn cứ nào, phần nào được chấp thuận và phần nào đã được người thực hiện áp dụng**.

Bộ thông tin tối thiểu có thể thống nhất như sau:

| Thành phần | Nội dung cần thể hiện | Ví dụ minh họa |
| --- | --- | --- |
| Danh tính đề nghị | Mã đề nghị ổn định và nguồn gửi | SR-4701-01 từ tài khoản cửa hàng S-47 |
| Đối tượng và phạm vi | Đơn, kiện, vận đơn, công việc liên quan; phần không bị sửa | Chỉ K-C chưa nhận; K-A/K-B giữ nguyên |
| Căn cứ ban đầu | Phiên bản người gửi đang xem và giá trị đang hiệu lực | Yêu cầu v1, điểm lấy WH-A |
| Nội dung đề nghị | Giá trị mới, lý do, điều kiện đi kèm | WH-B, 10:00–11:00, không đổi COD |
| Người có quyền | Người đề nghị, người kiểm, người duyệt theo loại thay đổi | Điều phối duyệt kế hoạch; chủ hàng duyệt thông tin tiền |
| Mốc thời gian | Gửi, tiếp nhận, duyệt, phát hành, bên thực hiện nhận, hiệu lực | Nhận đề nghị 08:15; áp dụng K-C khi xác nhận bản mới 08:45 |
| Tác động | Phân công, nhãn, tuyến, giờ chốt, phí, COD, cam kết bị ảnh hưởng | Đóng phần K-C ở LH-01; lập LH-02 |
| Kết quả theo phạm vi | Chấp nhận, từ chối, chờ xác minh, áp dụng một phần | Đổi nơi lấy K-C; không đổi sự việc nhận A/B |
| Bằng chứng và việc còn mở | Xác nhận dừng, bàn giao, chấp thuận và chủ công việc tiếp theo | ACK dừng K-C, xác nhận hàng ở WH-B |

Không dùng một cờ “đã sửa” để biểu đạt toàn bộ vòng đời. Có thể cần phân biệt:

- **Đã tiếp nhận:** có hồ sơ để xử lý, chưa cam kết kết quả.
- **Đủ điều kiện hoặc đã duyệt:** phương án hợp lệ về quyền, dịch vụ và chi phí trong phạm vi xét.
- **Đã phát hành:** chỉ dẫn được gửi tới những bên phải thực hiện.
- **Chờ tiếp nhận chỉ dẫn:** chưa có đủ căn cứ rằng bên đang làm đã nhận và xử lý phần cũ.
- **Đã áp dụng:** các điều kiện hiệu lực của đúng phần hàng được đáp ứng.
- **Áp dụng một phần:** có bảng kết quả chi tiết và phần chưa áp dụng có người xử lý.
- **Không áp dụng hoặc bị rút:** có lý do, thời điểm và điều kiện kết thúc; không xóa lịch sử đã thực hiện.

Tên trạng thái có thể khác giữa các doanh nghiệp. Điều quan trọng là mỗi nhãn trả lời được kết quả nào đã chắc chắn và việc nào còn phải làm. Giao diện nên nói “đã ghi nhận yêu cầu đổi điểm lấy, đang chờ xác nhận nhân viên” thay vì “đổi thành công” nếu ngoài hiện trường chưa xác nhận.

## 5. Quy trình ra quyết định và chuyển chỉ dẫn

```mermaid
flowchart TD
    A["Nhận đề nghị và xác định quyền yêu cầu"] --> B["Khoanh phần hàng cùng phiên bản căn cứ"]
    B --> C["Đối chiếu phân công và bằng chứng thực nhận"]
    C --> D{"Đủ căn cứ xác định phạm vi còn sửa?"}
    D -->|Chưa| E["Chờ xác minh, giao người xử lý"]
    E --> C
    D -->|Đủ| F["Kiểm vùng, lịch, năng lực, giá và COD"]
    F --> G{"Phương án được chấp thuận?"}
    G -->|Không| H["Trả kết quả có lý do, giữ phần đang hiệu lực"]
    G -->|Có| I["Thu hồi hoặc giới hạn chỉ dẫn cũ bị ảnh hưởng"]
    I --> J["Xác nhận bên thực hiện đã xử lý phần cũ"]
    J --> K["Phát hành chỉ dẫn mới đúng phạm vi"]
    K --> L["Ghi hiệu lực, bản đã nhận và công việc liên quan"]
    L --> M["Đối chiếu việc thực hiện, giữ ngoại lệ còn mở"]
```

Sơ đồ thể hiện một cơ chế giả định dùng xác nhận để kiểm soát chuyển chỉ dẫn. Không phải mọi thay đổi đều phải chờ thu hồi toàn nhiệm vụ: bổ sung hướng dẫn cổng vào có thể chỉ cần phát hành bản mới; bỏ một kiện khỏi kế hoạch lấy có thể cần xác nhận hủy đúng chi tiết. Quy tắc cụ thể phải tương xứng với nguy cơ lấy nhầm, lấy hai lần hoặc giao sai.

### 5.1. Trước khi phát hành phân công

Khi chưa có bên thực hiện nhận việc, vẫn phải kiểm các thỏa thuận đã chốt. Nếu đổi khung giờ làm lỡ giờ chốt tuyến, cần tính lại phương án và xin chấp thuận điều kiện mới. Bản yêu cầu mới là căn cứ của nhiệm vụ được phát hành; không để nhiệm vụ ghi lịch v1 trong khi nhãn hoặc phiếu lấy chỉ thể hiện v2.

Tối thiểu cần kiểm rằng không có công việc hiệu lực dựa trên bản cũ, danh sách kiện dự kiến nhất quán, điểm lấy mới được xác minh và kết quả giá/lịch được áp dụng đúng. Một bản kế hoạch chưa phát hành có thể được thay thế, nhưng vẫn giữ dấu vết để giải thích vì sao lịch dự kiến trước đó không còn dùng.

### 5.2. Sau khi đã phát hành hoặc người lấy đang thực hiện

Điều phối cần biết ai đang sở hữu phần việc và bằng chứng nhận chỉ dẫn gần nhất. Nếu nhiệm vụ cũ giao cho đối tác, không mặc định rằng cập nhật trong hệ thống nội bộ đã đổi được kế hoạch của đối tác. “Gửi thành công” chỉ xác nhận một bước truyền, không chứng minh đối tác đã hủy chuyến hoặc nhân viên không nhận hàng.

Tùy chính sách, có thể giữ nhiệm vụ cũ với chi tiết được thay, thu hồi phần chưa thực hiện rồi cấp nhiệm vụ mới, hoặc dừng để người phụ trách xác minh. Cách nào cũng phải tránh hai công việc cùng được phép nhận cùng phần hàng mà không có quy tắc phối hợp. Những kiện đã nhận không bị kéo trở lại “chưa lấy” chỉ vì nhiệm vụ gốc có phần bị hủy.

Nếu không thể liên hệ và dữ liệu hiện trường chưa đủ, không tự mở nhiệm vụ thứ hai để lấp chỗ trống. Cần ghi rõ điều chưa biết, người xử lý, thời hạn chuyển cấp và hành động tạm được phép. Chính sách có thể cho bố trí phương án dự phòng, nhưng phương án dự phòng chưa được quyền nhận hàng cho đến khi điều kiện ngăn nhận hai lần được đáp ứng.

### 5.3. Sau khi hàng đã vào mạng

Đổi điểm lấy của một kiện đã nhận là thay đổi thông tin lịch sử nếu mục đích là làm mọi hồ sơ trông giống kế hoạch mới. Điều đó không được thực hiện như sửa chỉ dẫn tương lai. Nếu ghi nhầm địa điểm thực nhận, phải có căn cứ sửa sự kiện, quyền phê duyệt và dấu vết giữ lại bản gốc; không lấy lời đề nghị mới làm bằng chứng sự việc cũ đã sai.

Đổi địa chỉ giao, đổi người nhận hoặc yêu cầu chặn chuyển tiếp lúc này có thể vẫn được xét theo dịch vụ. Cần kiểm điểm hàng hiện tại, công đoạn có thể can thiệp, quyền yêu cầu và việc người thực hiện đã tiếp nhận chỉ dẫn hay chưa. Nếu không đáp ứng, phải trả kết quả không áp dụng hoặc một phương án khác để bên có quyền lựa chọn, không ghi “đã đổi” rồi để hiện trường tự xoay xở.

## 6. Phiên bản, gửi lại và mất kết nối

Mỗi thay đổi cần một căn cứ phiên bản và phạm vi có hiệu lực. Nếu hai người cùng sửa trên v1, đề nghị thứ hai không được tự ghi đè kết quả của đề nghị thứ nhất chỉ vì đến máy chủ muộn hơn. Bộ phận xử lý phải so phần đã thay, phần còn giữ và điều kiện phụ thuộc trước khi duyệt.

Ví dụ, người A đổi điểm lấy từ WH-A sang WH-B trên v1. Người B đồng thời đổi lịch từ 09:00 sang 14:00, cũng dựa trên v1. Nếu lịch 14:00 chỉ phù hợp WH-A thì không thể ghép tự động thành WH-B lúc 14:00. Cần kiểm lại vùng, giờ mở kho, năng lực tuyến và điều kiện khách đã đồng ý. Với thay đổi không xung đột, doanh nghiệp có thể cho kết hợp nhưng vẫn phải ghi căn cứ và bản cuối được phát hành.

| Tình huống | Cách xử lý nghiệp vụ cần chốt | Điều bị chặn |
| --- | --- | --- |
| Khách gửi lại cùng mã đề nghị, cùng nội dung | Trả kết quả và hồ sơ đã có; ghi lần tiếp nhận lại để tra soát nếu cần | Tạo thêm nhiệm vụ hoặc trừ COD lần thứ hai |
| Cùng mã đề nghị nhưng nội dung khác | Xác định xung đột, yêu cầu căn cứ sửa hợp lệ hoặc mã thay đổi mới | Âm thầm coi lần gửi sau là nội dung đúng |
| Đề nghị cũ đến sau khi v2 đã áp dụng | Kiểm phạm vi và căn cứ; không tự hạ về v1 | Dùng thứ tự nhận bản tin để chọn chỉ dẫn hiện hành |
| Thiết bị mất mạng vẫn giữ nhiệm vụ cũ | Lưu bản thiết bị đang có; kiểm xác nhận dừng/thay theo cơ chế đã chốt | Ghi đã áp dụng mới chỉ vì màn hình văn phòng hiển thị v2 |
| Xác nhận nhận hàng đến muộn | Đối chiếu thời điểm xảy ra, phạm vi, bên bàn giao và căn cứ chấp nhận | Xóa xác nhận vì nhiệm vụ đã bị sửa trên máy chủ |
| Bản quét cùng sự việc được tải hai lần | Giữ dấu vết gửi lại, chỉ áp dụng một hiệu lực đã xác minh | Tăng số kiện thực nhận hoặc số lần giao |
| Thay đổi chưa đủ hiệu lực nhưng đã phát sinh hành động | Mở ngoại lệ, bảo toàn hàng và chứng cứ; người có quyền quyết định xử lý | Lùi thời điểm áp dụng để che việc thực hiện không đúng chỉ dẫn |

Cần lưu tối thiểu ba mốc khác nhau: sự việc ngoài hiện trường xảy ra lúc nào, máy chủ nhận dữ liệu lúc nào, và kết luận được chấp nhận hoặc thay đổi chỉ dẫn có hiệu lực lúc nào. Nếu chưa có bằng chứng đáng tin về thời điểm, ghi rõ mức chưa xác định; không buộc chọn thời gian thuận tiện chỉ để bảng lịch sử thành một chuỗi đẹp.

Thông báo cũng cần gắn phiên bản và phạm vi. Nhân viên xác nhận đã đọc “thay K-C sang WH-B” không đồng nghĩa đã nhận chỉ dẫn giảm COD của K-B sau đó. Cần biết người xác nhận đang xác nhận bản nào và phần việc nào, đặc biệt khi nhiều đề nghị liên tiếp cùng tác động một đơn.

## 7. Ví dụ hoàn chỉnh: đổi điểm lấy sau điều phối và sửa COD của phần chưa giao

### 7.1. Dữ kiện và chính sách đã chốt

Khách S-47 tạo đơn `DH-4701` cho ba kiện, ban đầu cùng lấy tại `WH-A` và giao tại `D-47`:

| Kiện | COD ban đầu | Phạm vi dịch vụ |
| --- | ---: | --- |
| K-A | 300.000 đồng | Được giao riêng từng kiện |
| K-B | 200.000 đồng | Được giao lại khi có chỉ dẫn hợp lệ |
| K-C | 100.000 đồng | Phần chưa nhận có thể đổi điểm lấy khi được duyệt |
| Tổng | 600.000 đồng | Phí vận chuyển được trả riêng, không nằm trong COD |

Trong dịch vụ giả định này:

- Bên nhận giữ chỉ được xác nhận cho các mã kiện bên giao và bên nhận cùng chấp nhận.
- Đổi điểm lấy sau điều phối cần xác minh vị trí hàng, xử lý quyền nhận của nhiệm vụ cũ và xác nhận chỉ dẫn mới. Một đề nghị được phép áp dụng một phần nếu khách chấp thuận phạm vi đó.
- COD được phân bổ theo kiện; chỉ phần chưa giao, chưa thu mới được điều chỉnh bằng đề nghị có quyền và chỉ dẫn hiệu lực trước khi thu. Số đã thu không bị sửa bằng chức năng sửa đơn.
- Không sửa ngược kết quả lấy hàng, POD hoặc khoản thu để làm chúng khớp bản yêu cầu mới.
- Mỗi công việc liên quan giữ tham chiếu bản chỉ dẫn đã dùng. Phiên bản đơn không thay thế bằng chứng công đoạn.

### 7.2. Nhật ký đổi điểm lấy

Các giờ dưới đây thuộc cùng ngày D, múi giờ UTC+07. Cột máy chủ biết chỉ thể hiện khi nào dữ liệu đã đến hệ thống, không thay cho thời điểm sự việc.

| Mốc xảy ra | Máy chủ biết | Sự việc và bằng chứng | Quyết định đúng phạm vi |
| --- | --- | --- | --- |
| 08:00 | 08:00 | Yêu cầu v1: ba kiện lấy WH-A, khung 08:00–09:00 | Đây là kế hoạch nhận, chưa có kiện thực nhận |
| 08:10 | 08:10 | Điều phối phát hành LH-01; nhân viên xác nhận nhận bản v1 rồi tạm mất mạng | Đã có công việc hiệu lực, không sửa như đơn chưa giao việc |
| 08:15 | 08:15 | Khách gửi SR-01, muốn chuyển toàn bộ sang WH-B lúc 10:00–11:00 | Tiếp nhận đề nghị, chờ xác minh khả năng dừng và vị trí hàng |
| 08:18 | 08:35 | Tại WH-A, hai bên ký BG-01 nhận K-A và K-B; K-C chưa giao cho nhân viên | A/B đã nhận giữ tại WH-A; không thể coi cả ba chưa lấy vì máy chủ chưa thấy |
| 08:22 | 08:22 | Văn phòng chưa liên hệ được nhân viên, chưa có xác nhận dừng LH-01 | SR-01 vẫn chờ; không cấp quyền lấy ba kiện cho nhiệm vụ mới |
| 08:35 | 08:35 | BG-01 và hai mã kiện tải lên, sau đó cùng bản quét được gửi lại | Chấp nhận một lần nhận A/B nếu chứng cứ đạt; không nhận hai lần |
| 08:40 | 08:40 | Khách xác nhận chỉ chuyển điểm lấy K-C; kho xác nhận K-C hiện ở WH-B bằng hồ sơ điều chuyển của khách | Phạm vi SR-01 được chốt lại là K-C, A/B không đổi lịch sử |
| 08:42 | 08:42 | Điều phối nhận xác nhận LH-01 không còn quyền lấy K-C; A/B là phần đã thực hiện | Giữ LH-01 với kết quả A/B và chi tiết C đã dừng; chốt phạm vi v2, chưa coi LH-02 đã tiếp nhận chỉ dẫn |
| 08:45 | 08:45 | Phát hành LH-02 cho K-C tại WH-B, 10:00–11:00; người thực hiện xác nhận bản mới | Có một phương án được phép nhận C tại điểm mới |
| 10:05 | 10:06 | BG-02 xác nhận nhận K-C tại WH-B; cùng bản tin gửi lại lúc 10:07 | Chỉ một kết quả nhận K-C, không phát sinh kiện hoặc lượt lấy mới từ gửi lại |

Việc kho khách chuyển K-C sang WH-B không được ghi như chặng vận chuyển do đơn vị dịch vụ đã thực hiện. Hồ sơ điều chuyển chỉ là căn cứ xác minh điểm hàng đang ở trước khi lấy; chuỗi nhận giữ của đơn vị vận chuyển đối với C bắt đầu từ BG-02 theo chính sách của tình huống.

Ở 08:22, hệ thống **chưa biết** A/B đã được nhận. Sau 08:35 có thể giải thích hồi cứu rằng sự việc nhận A/B xảy ra 08:18; không được sửa báo cáo “đã biết tại 08:22” thành đã có chứng cứ lúc đó. Lịch sử tiếp nhận giúp phân tích vì sao quyết định chờ là phù hợp với dữ liệu khi ấy.

### 7.3. Sửa COD khi một phần hàng đã giao

A/B đi theo vận đơn `VD-47A`, C theo `VD-47B`. Các vận đơn tham chiếu đúng kiện đã nhận, không tạo lại K-A/K-B khi yêu cầu đơn sang v2. Nhật ký giao nhận tiếp tục như sau:

| Mốc | Sự việc và căn cứ | Kết quả hàng | Kết quả tiền |
| --- | --- | --- | --- |
| 13:00 | LG-A-01 có POD hợp lệ cho K-A và khoản thu THU-A-01 | K-A đã giao | Đã thu 300.000 đồng |
| 13:05 | LG-B-01 không giao được vì người nhận chưa sẵn sàng | K-B còn mở, chưa có POD thành công | Chưa thu 200.000 đồng |
| 13:10 | Khách gửi SR-02 muốn tổng COD còn 450.000 đồng, phân bổ A=300.000, B=100.000, C=50.000 | Chỉ xét nghĩa vụ chưa giao B/C; A giữ nguyên | Chưa được thu theo mức mới chỉ vì đề nghị đã gửi |
| 13:20 | Người có quyền của khách và bộ phận phụ trách chấp thuận phân bổ; kiểm chưa có khoản thu B/C | B/C tiếp tục hành trình theo phạm vi không đổi | Chốt chỉ dẫn v3 cho khoản phải thu tương lai B/C |
| 13:25 | Người thực hiện B/C xác nhận mức thu mới; lịch sử giữ cả bản cũ và căn cứ thay | Có thể thực hiện lần giao sau theo điều kiện mới | B được phép thu 100.000; C được phép thu 50.000 |
| 14:20 | LG-B-02 giao B, POD hợp lệ và THU-B-01 ghi 100.000; dữ liệu gửi lại hai lần | K-B đã giao một lần ở LG-B-02 | Tổng thực thu hợp lệ A/B là 400.000, không phải 500.000 |
| 15:00 | K-C bị từ chối; khách chấp thuận chuyển hoàn theo hồ sơ HOAN-C-01 | C vào luồng hoàn, chưa gọi đã nhận hoàn | 50.000 chưa từng được thu, không phải tiền người giao làm thiếu |
| 17:00 | Quỹ xác nhận nhận 390.000 theo bảng kê BK-TIEN-47 cho THU-A-01 và THU-B-01 | Không sửa POD A/B để cân quỹ | Thiếu nộp 10.000, mở hồ sơ đối soát riêng |

Tình huống kết thúc ở mốc 17:00 với C **đang hoàn**, không tự suy ra người gửi đã nhận lại C. Tổng COD của bản v3 là 450.000 đồng, nhưng chỉ 400.000 đã thực thu. Phần 50.000 của C chưa thu khác với 10.000 đã thu từ A/B nhưng chưa nộp đủ. Không gộp thành “thiếu COD 60.000” vì sẽ giao sai trách nhiệm xử lý.

Nếu khách đề nghị giảm tổng xuống 250.000 sau khi A đã thu 300.000, đề nghị không thể được thực hiện bằng việc đặt tổng COD mới rồi phân bổ âm cho B/C. Cần báo phạm vi xung đột và, nếu khách có nhu cầu hoàn tiền, tách quy trình tài chính được phê duyệt; khoản thu cũ vẫn là một sự việc có chứng từ.

### 7.4. Sản phẩm đầu ra của hồ sơ thay đổi

| Phạm vi | Chỉ dẫn hoặc kết quả được giữ | Việc đã thay | Việc còn mở tại 17:00 |
| --- | --- | --- | --- |
| K-A | Nhận WH-A theo BG-01; giao theo LG-A-01/POD-A; thu 300.000 | Không đổi điểm lấy lịch sử hoặc khoản thu | Đối soát phần liên quan theo bảng kê tiền |
| K-B | Nhận WH-A; giữ thất bại LG-B-01 và thành công LG-B-02 | Mức phải thu tương lai đổi 200.000 → 100.000 theo SR-02 | Đối soát, không xóa lần giao thất bại |
| K-C | Nhận WH-B theo BG-02, sau khi LH-01 dừng đúng phần C | Điểm/lịch lấy theo SR-01; COD tương lai 100.000 → 50.000 theo SR-02 | Theo dõi nhận giữ và kết quả hoàn; chưa có thu COD |
| LH-01 | Nhận A/B là phần đã thực hiện có bằng chứng | Chấm dứt quyền lấy phần C chưa thực hiện | Không tạo quyền nhận C trở lại khi bản tin v1 tới muộn |
| DH-4701 | Giữ v1, kết quả SR-01, bản v2 và thay đổi v3 theo phạm vi | Cập nhật phần còn thực hiện, không viết lại sự việc | Kết quả hỗn hợp hàng; chênh tiền có chủ xử lý riêng |

Bốn lựa chọn thiết kế giúp hồ sơ dùng được trong vận hành:

1. **Xét theo kiện thay vì khóa nguyên đơn:** cho phép giải quyết K-C mà không xóa nhận giữ A/B, nhưng vẫn giữ quan hệ với cùng nhu cầu khách.
2. **Tách duyệt với áp dụng chỉ dẫn:** ngăn văn phòng báo thành công khi người thực hiện chưa biết nhiệm vụ cũ đã hết quyền ở phần C.
3. **Tách bản yêu cầu với bằng chứng sự việc:** địa điểm và giờ của BG-01/POD không bị thay bởi phiên bản đơn mới; có thể tái dựng diễn biến thực tế.
4. **Tách kế hoạch tiền với khoản thu và nộp:** giảm COD tương lai không che thiếu nộp, gửi lại không tạo khoản thu thứ hai, kiện hoàn chưa thu không bị quy thành tiền thất thoát.

Nhánh biên quan trọng là nếu BG-02 đến trước xác nhận dừng C của LH-01. Khi đó phải kiểm thực tế có hai người cùng nhận, cùng một bản tin bị đổi mã hay một trong các khai báo sai. Giữ các nguồn và bằng chứng, giao người xử lý xác minh; không chọn bản “đẹp hơn” rồi xóa bản kia. Nếu chỉ là thứ tự nhận dữ liệu khác thứ tự xảy ra và bằng chứng đủ rõ, cập nhật kết luận với căn cứ; nếu chưa đủ, giữ phần C chờ xác minh mà không làm A/B mất kết quả hợp lệ.

## 8. Bộ quy tắc nghiệm thu cho chức năng sửa đơn

| Mã | Dữ kiện và thao tác kiểm | Kết quả đạt |
| --- | --- | --- |
| NT-01 | Đổi điểm lấy khi chưa phát hành phân công nhưng có lịch/giá đã chốt | Kiểm lại điều kiện bị ảnh hưởng; không tự giữ cam kết cũ nếu không còn đáp ứng |
| NT-02 | Nhiệm vụ đã gửi, chưa nhận được xác nhận ngoài hiện trường | Hiển thị đúng chờ xử lý; không coi “chưa có ACK” là bằng chứng chưa nhận hàng |
| NT-03 | Đề nghị đổi toàn đơn trong khi bằng chứng xác nhận nhận hai trong ba kiện | Giữ kết quả hai kiện; có thể chấp thuận phạm vi một kiện còn lại theo chính sách |
| NT-04 | Duyệt đổi điểm lấy nhưng chưa có xác nhận xử lý quyền nhận của nhiệm vụ cũ | Không cấp hai quyền nhận độc lập cho cùng phần hàng |
| NT-05 | Gửi lại cùng đề nghị, cùng nội dung sau khi đã áp dụng | Trả cùng kết quả; không tạo thêm nhiệm vụ, kiện hoặc điều chỉnh tiền |
| NT-06 | Cùng mã đề nghị nhưng nội dung/đối tượng khác | Ghi xung đột và không ghi đè âm thầm |
| NT-07 | Bằng chứng lấy theo bản cũ đến sau đề nghị mới | Xét thời điểm, phạm vi và hiệu lực; giữ lịch sử, không tự xóa kết quả thực nhận |
| NT-08 | Sửa thông tin đơn nhưng nhãn, nhiệm vụ hoặc đối tác chưa nhận bản liên quan | Báo đúng bên/bản còn chờ; không tuyên bố đồng bộ hoàn tất |
| NT-09 | Giảm COD B/C sau khi A đã giao và đã thu | Chỉ đổi nghĩa vụ chưa thực hiện có căn cứ; POD và khoản thu A giữ nguyên |
| NT-10 | Quỹ nộp thiếu trong khi có yêu cầu sửa COD | Hồ sơ chênh nộp vẫn tồn tại; không sửa thực thu để cân bảng kê |
| NT-11 | Hủy yêu cầu sau khi kiện đã nhận giữ | Không xóa chuỗi giữ hàng; chuyển sang quyết định xử lý/chặn/hoàn đúng quyền và dịch vụ |
| NT-12 | Hai đề nghị cùng căn cứ v1, một đổi điểm lấy và một đổi lịch | Kiểm xung đột/phụ thuộc; bản được phát hành cuối có đầy đủ căn cứ và chấp thuận |

Có thể viết tiêu chí cụ thể dưới dạng: **Cho trước** K-A đã có POD và thu 300.000, K-B chưa giao; **khi** đề nghị giảm tổng COD được chấp thuận với phân bổ chỉ đổi K-B; **thì** lần giao sau của B nhận mức mới, khoản thu A giữ nguyên, lịch sử hiển thị cả bản trước/sau và quyền áp dụng. Không đạt nếu chỉ kiểm rằng ô tổng COD đã thay đổi trên màn hình.

Đối với giao diện tác nghiệp, kết quả cần chỉ rõ phần áp dụng, phần từ chối và phần chờ, không chỉ một thông báo màu xanh. Với báo cáo, cần có khả năng đọc “bản kế hoạch có hiệu lực hiện tại”, “bản dùng khi thực hiện” và “kết quả thực tế” như ba câu hỏi khác nhau.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Sửa địa chỉ trên đầu đơn rồi thông báo đã đổi thành công | Nhân viên hoặc đối tác vẫn thực hiện theo bản cũ | Tách tiếp nhận/duyệt/phát hành/áp dụng; biết ai đã nhận bản nào |
| Khóa mọi trường ngay khi tạo phân công | Không xử lý được thay đổi hợp lệ nhỏ hoặc phần hàng chưa làm | Phân loại theo trường, rủi ro, phạm vi và mốc thực tế; giữ kiểm soát ở phần bị ảnh hưởng |
| Xóa nhiệm vụ lấy cũ khi tạo nhiệm vụ mới | Mất kết quả nhận một phần hoặc mở hai quyền nhận cùng kiện | Giữ nhiệm vụ và chi tiết đã làm; dừng/thay đúng phần chưa làm có xác nhận |
| Lấy trạng thái đơn đại diện cho mọi kiện | Kiện đã nhận bị coi chưa nhận, hoặc phần chưa lấy bị coi đã vào mạng | Xét bằng chứng nhận giữ ở cấp kiện rồi tổng hợp đúng phạm vi |
| Dùng bản tin nhận sau cùng làm chỉ dẫn đúng nhất | Đề nghị cũ hoặc thiết bị ngoại tuyến làm lùi kế hoạch và kết quả | Kiểm phiên bản căn cứ, hiệu lực và quan hệ giữa các đề nghị |
| Giảm tổng COD sau giao để làm bảng kê cân | Che thiếu nộp hoặc sửa ngược số khách đã trả | Giữ giao dịch thực thu; chỉ sửa nghĩa vụ tương lai đúng quyền, xử lý tài chính riêng |
| Chép địa chỉ mới vào biên bản nhận cũ | Không truy được nơi nhận thật và ai giữ hàng ở từng mốc | Giữ bằng chứng gốc; sửa sai sự kiện bằng hồ sơ có căn cứ nếu thực sự nhập sai |
| Coi gửi thông báo cho đối tác là đã thu hồi công việc | Đối tác vẫn có thể tới lấy hoặc giao theo chỉ dẫn cũ | Chốt điều kiện xác nhận theo hợp tác; giữ việc chờ và người xử lý khi chưa đủ căn cứ |

## Bài thực hành

### Bài 1 — Đổi giờ trước khi phát hành công việc

Khách H-11 có hai kiện K-11A/K-11B, dự kiến lấy 09:00–10:00 tại kho W-11. Chưa có công việc phát hành. Dịch vụ giả định chốt chuyến 11:00; hàng nhận sau giờ chốt phải xét lại lịch giao. Khách yêu cầu đổi khung lấy thành 14:00–15:00 và giữ nguyên hạn giao đã được xác nhận trước đó. Điều phối chưa có bằng chứng chuyến bổ sung đáp ứng hạn cũ.

**Yêu cầu:** lập kết quả xử lý đề nghị, chỉ ra điều được sửa và điều chưa thể xác nhận; nêu hai hồ sơ phải nhất quán khi phát hành công việc lấy. Không tự thêm một chuyến hoặc cam kết mới.



### Bài 2 — Người lấy mất mạng và đề nghị chuyển kho

Đơn DH-22 có K-22A/K-22B, nhiệm vụ LH-22 được xác nhận 08:00 tại W-A. Nhân viên mất mạng từ 08:05. Khách yêu cầu chuyển toàn bộ sang W-B lúc 08:10. Hai bên thực tế ký nhận K-22A tại W-A lúc 08:12; máy chủ chỉ nhận biên bản lúc 08:40. K-22B còn ở kho khách, chưa có xác nhận rằng được chuyển tới W-B. Chính sách yêu cầu xác nhận xử lý quyền nhận cũ trước khi phát hành quyền lấy thay thế.

**Yêu cầu:** viết quyết định tại 08:15 và sau 08:40, phân biệt điều biết lúc đó với kết luận hồi cứu; liệt kê điều kiện còn thiếu để cho lấy K-22B ở W-B. Giải thích vì sao không đổi toàn bộ điểm lấy trong biên bản đã ký.



### Bài 3 — Sửa COD khi một kiện đã giao

Đơn DH-33 có K-33A COD 250.000 và K-33B COD 150.000 đồng. A đã giao, có POD và thực thu 250.000; B chưa giao, chưa thu. Khách có quyền đề nghị giảm tổng COD còn 350.000, phân bổ A giữ 250.000 và B còn 100.000. Dịch vụ cho đổi khoản chưa thực hiện nếu chỉ dẫn mới đã được người giao tiếp nhận. Sau khi B giao với mức mới, quỹ xác nhận nộp 340.000 cho toàn bộ hai khoản thu. Không có phí khấu trừ trong tình huống. Một bản gửi lại của SR-33 đến sau khi đã áp dụng, cùng mã và cùng nội dung.

**Yêu cầu:** lập bảng tiền trước/sau, chỉ ra điều kiện để B được thu mức mới, xử lý bản gửi lại và khoản quỹ chưa khớp. Nêu hai kết quả không được sửa bằng chức năng sửa đơn.



### Bài 4 — Hai thay đổi phụ thuộc và một chỉ dẫn đã có hiệu lực

Đơn DH-44 có hai kiện K-44A/K-44B, đều chưa nhận giữ; mỗi kiện COD 200.000 đồng. Nhiệm vụ LH-44 đã được nhân viên tiếp nhận theo v1 tại W-A, khung 09:00–10:00. Lúc 08:20, đề nghị SR-X muốn chuyển cả hai sang W-B và giảm tổng COD từ 400.000 còn 300.000; khách ghi rõ chỉ chấp nhận nếu cả hai điều kiện cùng được đáp ứng. Điều phối xác minh W-B có thể phục vụ, nhưng người có quyền duyệt tiền chưa chấp thuận mức mới. Lúc 08:25, đề nghị độc lập SR-Y dựa trên v1 bổ sung cổng số 2 tại W-A, không đổi lịch hoặc COD; SR-Y được duyệt, nhân viên xác nhận tiếp nhận lúc 08:28, tạo v2. Chưa có bằng chứng lấy hàng. Lúc 08:30, người duyệt chấp thuận COD của SR-X là 150.000 cho mỗi kiện. Giả sử khả năng phục vụ W-B vẫn hợp lệ, nhưng nhân viên chưa xác nhận dừng quyền nhận tại W-A; một bản gửi lại SR-X cùng mã/cùng nội dung tới lúc 08:31. Mọi thời điểm cùng ngày, UTC+07.

**Yêu cầu:** lập bảng hiệu lực tại 08:22, 08:28 và 08:31 cho điểm/cổng, COD và quyền nhận; nêu các điều kiện còn thiếu để phát hành phương án SR-X. Đề xuất ba tiêu chí nghiệm thu chống áp dụng một nửa, ghi đè v2 và nhân đôi công việc. Không tự coi chấp thuận COD là xác nhận nhân viên đã dừng lấy.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Đổi giờ chưa phát hành:** chưa phát hành công việc không có nghĩa được giữ cam kết mà bỏ qua giờ chốt. Có thể ghi nhận phương án lấy mới nhưng chỉ chốt lịch dịch vụ khi có căn cứ và chấp thuận; nêu rõ phần hạn cũ chưa được bảo đảm, không báo đổi hoàn tất toàn bộ. Bản yêu cầu/chấp thuận và bản nhiệm vụ được phát hành phải dùng cùng phạm vi hai kiện, điểm lấy và lịch hiệu lực; việc giá/hạn còn chờ phải được hiển thị đúng, không bị nhãn “đã sửa” che mất.

2. **Bài 2 — Phạm vi nhận giữ và dữ liệu muộn:** ở 08:15 cần giữ đề nghị chờ xác minh, không chắc chắn khẳng định cả hai chưa lấy và không mở quyền nhận trùng. Sau 08:40, nếu chứng cứ đạt, ghi A đã nhận tại W-A từ 08:12 và giữ công việc còn mở của B. Muốn chuyển B cần căn cứ vị trí/điều kiện điểm mới, chấp thuận phạm vi, xử lý quyền nhận của LH-22 và bản nhiệm vụ mới được tiếp nhận. Sửa lịch sử nhận A sẽ làm sai sự việc, không giải quyết được nhu cầu tương lai của B. Tại 08:15 chưa được kết luận hồi cứu rằng văn phòng đã biết A được nhận lúc 08:12. Hai điều kiện riêng cần kiểm là B thực sự ở điểm W-B và LH-22 không còn quyền nhận B; chỉ một trong hai điều kiện đạt chưa đủ cho phương án mới.

3. **Bài 3 — COD và khoản nộp:** sau khi đổi có hiệu lực, khoản đã thu A vẫn 250.000, B được thu 100.000, tổng thực thu sau giao B là 350.000. Bản gửi lại trả lại kết quả của SR-33, không giảm thêm 50.000 và không sinh lần giao mới. Quỹ nhận 340.000 tạo chênh nộp 10.000 cần hồ sơ và chủ xử lý; không sửa POD hoặc số thực thu của A/B để cân quỹ. Trước khi có bằng chứng chỉ dẫn mới đủ hiệu lực, chưa được suy rằng người giao đã được phép dùng mức 100.000. Bảng đối chiếu cần thể hiện:

   | Phạm vi | Kế hoạch ban đầu | Chỉ dẫn sau duyệt có hiệu lực | Thực thu sau giao B |
   | --- | ---: | ---: | ---: |
   | K-33A | 250.000 | Giữ sự việc đã giao/thu | 250.000 |
   | K-33B | 150.000 | 100.000 | 100.000 |
   | Tổng | 400.000 | 350.000 | 350.000 |

   Quỹ thực nhận 340.000; chênh nộp 350.000 − 340.000 = 10.000 đồng. Bảng mức thu mới và bằng chứng người giao tiếp nhận phải liên kết được với SR-33. Hai kết quả không sửa bằng chức năng sửa đơn là POD đã có hiệu lực và khoản thực thu có chứng từ; nhu cầu sửa sai thật sự phải đi qua hồ sơ chuyên biệt, không xóa chúng để cân quỹ.

4. **Bài 4 — Phụ thuộc và căn cứ phiên bản:** bảng kết quả đúng phạm vi là:

   | Mốc | Điểm/cổng đang có hiệu lực | COD của hai kiện | Quyền nhận hàng |
   | --- | --- | --- | --- |
   | 08:22 | W-A theo v1 | 200.000 mỗi kiện | LH-44 vẫn là quyền nhận đang hiệu lực; SR-X chờ cả gói điều kiện |
   | 08:28 | W-A, cổng số 2 theo v2 | 200.000 mỗi kiện | LH-44 theo chỉ dẫn v2 đã được xác nhận; chưa có quyền nhận tại W-B |
   | 08:31 | W-A, cổng số 2 vẫn là căn cứ hiện hành | Mức hiện hành vẫn 200.000; mức đề nghị 150.000 đã được duyệt nhưng chưa áp dụng cả gói | Chưa có xác nhận dừng W-A, không cấp thêm quyền nhận độc lập tại W-B |

   SR-X phải được đánh giá lại trên v2: cổng số 2 gắn với W-A, không tự chép sang W-B; xác minh hướng dẫn tiếp cận thích hợp cho W-B, kiểm lại phạm vi và điều kiện còn hiệu lực, ghi chấp thuận bản cuối, xử lý quyền nhận cũ và lấy xác nhận người thực hiện theo chính sách trước khi chốt áp dụng. Không được bỏ mất lịch sử SR-Y dù cổng W-A không còn dùng trong phương án sau. Cùng mã/cùng nội dung lúc 08:31 chỉ trả lại tiến độ SR-X, không tạo nhiệm vụ hoặc lần giảm COD khác.

   Ba tiêu chí kiểm: (a) khi chưa đủ điều kiện SR-X thì cả điểm mới và mức COD mới đều chưa được công bố là đã áp dụng; (b) xử lý SR-X dựa trên v2 phải giữ dấu vết SR-Y và chỉ rõ cổng nào áp dụng ở W-B, không hạ về v1; (c) gửi lại SR-X nhiều lần trước/sau áp dụng vẫn chỉ có một kết quả thay đổi và không có hai quyền nhận cùng K-44A/K-44B. Những kiểm tra này chặn việc một ô hiển thị mới bị hiểu thành chỉ dẫn đã tới hiện trường.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “chưa thấy xác nhận nhận nhiệm vụ” khác với “nhân viên chắc chắn chưa nhận chỉ dẫn”?
2. Khi hai trong ba kiện đã nhận giữ, đề nghị đổi điểm lấy cả đơn cần được chia phạm vi như thế nào?
3. Một đề nghị đã được duyệt có đủ để báo “đã áp dụng” cho khách chưa? Còn thiếu loại căn cứ nào?
4. Bản yêu cầu mới có được thay địa điểm trong biên bản nhận cũ không? Khi nào cần quy trình sửa sai sự kiện riêng?
5. Nếu mức COD tương lai đã giảm nhưng quỹ nộp thiếu, vì sao không giảm tiếp COD để làm bảng kê khớp?
6. Hai đề nghị cùng dựa trên v1 nhưng đến khác thứ tự có thể tự ghép thành v3 không? Cần kiểm gì trước?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Không có phản hồi chỉ cho biết hệ thống thiếu căn cứ, có thể do mất mạng hoặc phản hồi đến muộn. Chưa được dùng điều đó để cấp quyền nhận thứ hai; cần xác minh việc thực hiện và điều kiện thu hồi/thay chỉ dẫn.
2. Giữ bằng chứng nhận của hai kiện với nơi và thời điểm thật; xét điểm lấy tương lai của kiện chưa nhận riêng. Chỉ chấp thuận phần tách khi khách và chính sách cho phép, đồng thời giải quyết quyền của nhiệm vụ cũ đối với phần đó.
3. Chưa đủ: duyệt chứng minh phương án được phép trong phạm vi đã xét, không chứng minh bên thực hiện đã dừng bản cũ hoặc tiếp nhận bản mới. Cần căn cứ hiệu lực theo quy trình, phạm vi kết quả và các bên còn chờ phải được hiển thị rõ.
4. Không được dùng nhu cầu mới để thay sự việc cũ. Nếu có bằng chứng biên bản nhập sai thực sự, cần hồ sơ sửa sai với quyền duyệt và dấu vết trước/sau; việc đổi kế hoạch không tự chứng minh lịch sử sai.
5. COD tương lai là nghĩa vụ chưa thực hiện, còn thiếu nộp là phần tiền đã thu nhưng chưa được quỹ xác nhận đủ. Giảm nghĩa vụ không làm tiền cũ chưa từng thu; phải giữ giao dịch cùng hồ sơ chênh và chủ xử lý riêng.
6. Không mặc định tự ghép hoặc chọn bản tới sau. Phải kiểm phần thay đổi/phần còn giữ, phụ thuộc điểm–lịch–dịch vụ–tiền, quyền chấp thuận và bản người thực hiện đang có; bản cuối được phát hành cần đủ căn cứ tương thích.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ ghi rõ sửa điểm lấy hay điểm giao, loại công việc và danh sách kiện bị ảnh hưởng.
- [ ] Bằng chứng thực nhận được đối chiếu theo từng kiện; phần chưa rõ có người xử lý, không mặc định chưa lấy.
- [ ] Phiên bản căn cứ, giá trị trước/sau, lý do, quyền yêu cầu và quyền duyệt truy vết được.
- [ ] Tác động đến vùng, lịch/giờ chốt, năng lực, nhãn, phí và cam kết được kiểm lại ở phần liên quan.
- [ ] Điều kiện phụ thuộc của khách được giữ; không tự áp dụng riêng một phần của phương án phải đi cùng nhau.
- [ ] Quyền nhận cũ được xử lý theo phạm vi trước khi cấp quyền thay thế; không có hai nhiệm vụ độc lập cùng được phép nhận một kiện.
- [ ] Chỉ dẫn phát hành gắn bản hiệu lực và có căn cứ người thực hiện/đối tác tiếp nhận đúng phần thay đổi.
- [ ] Thời điểm xảy ra, tiếp nhận dữ liệu và hiệu lực quyết định được tách; bản tin trùng/muộn không làm lùi kết quả đã có căn cứ.
- [ ] COD được phép thu tương lai, khoản thực thu và nộp quỹ được đối chiếu riêng; không sửa POD hay tiền cũ để cân bảng kê.
- [ ] Kết quả chỉ rõ phần áp dụng/từ chối/chờ, bảo toàn lịch sử và gắn chủ công việc còn mở tới khi có xác nhận thực hiện thực tế.

## 9. Ghi nhớ

Sửa đơn là điều phối một thay đổi trên nghĩa vụ và công việc còn mở, không phải viết lại thực tế. Hãy khoanh đúng kiện và mốc thực hiện, đối chiếu phiên bản người thực hiện đang có, kiểm tác động dịch vụ/tiền rồi mới chốt phạm vi áp dụng. Khi dữ liệu đến muộn hoặc mất kết nối, giữ rõ điều đã biết và điều đang chờ; khi hàng hay tiền đã phát sinh, bảo toàn chứng từ cùng trách nhiệm xử lý thay vì làm mọi dữ liệu giống bản kế hoạch mới.

## Tài liệu tham khảo

- [UPS — Delivery Intercept](https://www.ups.com/us/en/support/tracking-support/change-delivery-options/delivery-intercept): tham khảo ví dụ một dịch vụ xét đổi địa chỉ, ngày giao, giữ tại điểm hoặc chuyển về theo điều kiện đủ tư cách và thời điểm trước giao. Không lấy điều kiện của UPS làm quy tắc chung cho mọi mạng vận chuyển hoặc cho tình huống giả định của bài.
- [DHL — How to Schedule Delivery Pickup & Estimate Transit Time](https://www.dhl.com/discover/en-tr/ship-with-dhl/export-with-dhl/courier-pickup): đối chiếu dữ liệu địa điểm, liên hệ và khung lấy khi xem xét việc sửa hoặc đặt lại lịch lấy; phạm vi hướng dẫn thuộc sản phẩm/thị trường được trang mô tả, không thay thế quy trình riêng của doanh nghiệp.
- [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tra cứu mô hình sự kiện, sự phân biệt thời điểm sự việc/ghi nhận và dấu vết khai báo sai khi phân tích bằng chứng đến muộn hoặc sửa sai. Đây không phải schema bắt buộc cho hồ sơ sửa đơn, quyền phê duyệt hay quy tắc COD của bài.
