# Giữ hàng chờ xác minh khi không thể suy ra trạng thái an toàn

> **Trọng tâm bài học:** Thiết kế quyết định giữ hàng chờ xác minh khi nhật ký quét, bàn giao hoặc bằng chứng giao hàng (POD) chưa đủ để cho phép bước tiếp theo. **Nguyên tắc cốt lõi:** Chặn đúng tác nghiệp trên đúng đối tượng, giữ nguyên dữ kiện đã xác nhận và chỉ mở giữ bằng bằng chứng cùng thẩm quyền rõ ràng, không bằng thời gian chờ hay việc mạng đã phục hồi.

## Mục tiêu học tập

- Phân biệt sự kiện chỉ đến muộn với mâu thuẫn cần chặn xuất, giao lại, hoàn hàng hoặc chốt COD.
- Xác định phạm vi giữ ở kiện, lần giao, vận đơn và khoản thu hộ mà không khóa nhầm toàn bộ đơn.
- Thiết kế hồ sơ giữ gồm người bảo quản, bằng chứng còn thiếu, quyền thao tác và điều kiện mở giữ.
- Tính riêng tiền phải thu, đã thu, đã bàn giao và chênh lệch khi giao một phần.
- Viết và kiểm chứng tiêu chí nghiệm thu cho quét trùng, dữ liệu sai thứ tự, quá hạn và bằng chứng mới đến lúc mở giữ.

Trong kho và giao nhận, một khoảng mất mạng có thể khiến sự kiện đúng đến muộn, sự kiện gửi lại xuất hiện nhiều lần, hoặc hai nơi cùng cho rằng mình đang giữ một kiện. Khi dữ kiện chưa đủ, hệ thống không nên tự chọn một trạng thái thuận tiện để luồng vận hành tiếp tục. Cần xác định thao tác nào phải dừng, ai bảo quản hàng, ai xác minh và bằng chứng nào cho phép tiếp tục.

Bài này tập trung vào **giữ hàng chờ xác minh trong quy trình logistics được phép và minh bạch**, với hàng hóa thông thường, không nguy hại. “An toàn” ở đây là đủ căn cứ để quyết định bước vận hành tiếp theo mà không giao nhầm, bàn giao hai lần, làm mất dấu trách nhiệm hoặc ghi nhận sai tiền thu hộ. Đây không phải bảo đảm về mọi đặc tính an toàn của hàng hóa và cũng không thay thế quy trình kiểm soát chuyên biệt.

## 1. Không suy ra được trạng thái an toàn nghĩa là gì?

Có hai câu hỏi cần tách biệt:

1. **Điều gì đã xảy ra với kiện hàng?** Ví dụ: đã rời kho, đang trên tuyến giao, đã giao người nhận, đã quay lại điểm khai thác.
2. **Với bằng chứng hiện có, được phép làm gì tiếp theo?** Ví dụ: được phân tuyến, được giao lại, chỉ được kiểm đếm và bảo quản, chưa được chốt thu hộ.

Không có câu trả lời chắc chắn cho câu hỏi thứ nhất không đồng nghĩa với việc mọi hoạt động phải dừng. Kho vẫn có thể kiểm đếm có chứng kiến, ghi nhận vị trí bảo quản và tiếp nhận sự kiện đồng bộ. Tuy nhiên, các bước làm thay đổi quyền kiểm soát hàng hoặc tạo nghĩa vụ tài chính có thể phải bị chặn.

Một trạng thái đủ căn cứ cần trả lời được các điểm liên quan đến tác nghiệp sắp làm:

| Câu hỏi nghiệp vụ | Bằng chứng thường cần | Rủi ro nếu tự suy đoán |
|---|---|---|
| Đây có đúng là kiện đang xét không? | Mã kiện, nhãn, quan hệ với vận đơn, đối chiếu vật lý theo quy trình | Giữ nhầm hoặc giao nhầm kiện |
| Hàng hiện ở đâu, ai đang trực tiếp bảo quản? | Kiểm tra thực tế, vị trí kho, người xác nhận tại điểm giữ | Điều xe đến nơi không có hàng, bỏ quên hàng |
| Lần bàn giao gần nhất đã được xác nhận chưa? | Bảng kê, người giao, người nhận, kết quả đối chiếu | Hai bên cùng bỏ hoặc cùng nhận trách nhiệm |
| Lần giao đã kết thúc thế nào? | Mã lần giao, kết quả từng kiện, bằng chứng giao hàng hoặc lý do chưa giao | Mở lần giao mới cho kiện thực tế đã giao |
| Khoản COD nào đã thu, đang do ai giữ? | Chứng từ thu, phân bổ theo kiện, bảng kê nộp tiền, xác nhận nhận tiền | Thu hai lần hoặc chốt thiếu tiền |

Không phải tác nghiệp nào cũng cần tất cả bằng chứng trong bảng. Chẳng hạn, chuyển kiện từ cửa nhận vào ô bảo quản có kiểm soát không đòi hỏi phải hoàn tất đối soát tiền của một kiện khác. BA phải xác định bằng chứng tối thiểu cho **từng quyết định**, không đặt điều kiện chung “đủ mọi hồ sơ” cho mọi bước.

## 2. Giữ đúng đối tượng và giữ đúng phạm vi

Các đối tượng logistics không được dùng thay nhau:

| Đối tượng | Ý nghĩa trong bài | Hệ quả với quyết định giữ |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách hàng, có thể được thực hiện qua nhiều kiện | Một kiện có vấn đề không tự động làm toàn bộ đơn chưa giao |
| Kiện hàng | Đơn vị vật lý có mã nhận diện, được quét và bàn giao | Thường là phạm vi giữ vật lý nhỏ nhất có thể thực hiện |
| Vận đơn | Hồ sơ vận chuyển liên kết hàng, hành trình và bên liên quan | Có thể mang cảnh báo tổng hợp, nhưng phải chỉ rõ kiện nào bị giữ |
| Lần giao | Một lần nhân viên thực hiện giao các kiện được giao nhiệm vụ | Không được sửa kết quả lần giao cũ để che mâu thuẫn hoặc tạo lần giao mới tùy tiện |
| Khoản thu hộ và bảng kê COD | Nghĩa vụ thu, tiền thực thu, bàn giao tiền và đối soát | Có thể bị chặn quyết toán dù luồng vật lý của kiện khác vẫn tiếp tục |

**Giữ vật lý** và **chặn nghiệp vụ** là hai cơ chế liên quan nhưng khác nhau:

- Giữ vật lý: kiện thực sự nằm tại điểm do đơn vị vận hành quản lý và được đưa vào khu vực chờ xác minh theo thẩm quyền.
- Chặn nghiệp vụ: không cho phép một số lệnh, chẳng hạn phát lệnh giao mới, xác nhận hoàn hàng hoặc chốt khoản COD đang tranh lệch.

Không thể coi kiện đã giao người nhận là “đang giữ tại kho” chỉ vì hệ thống vừa nhận một sự kiện cũ. Với kiện đã giao, có thể mở hồ sơ xác minh chứng từ hoặc tiền; việc đó không tự tạo quyền thu hồi hàng.

Nguyên tắc chọn phạm vi là **hẹp nhất nhưng đủ ngăn rủi ro đã xác định**. Chỉ mở rộng từ một kiện sang một túi, lồng hoặc vận đơn khi có quan hệ phụ thuộc thực tế, ví dụ chưa thể nhận diện riêng các kiện nằm trong đơn vị đóng chứa đang tranh lệch. Phải ghi lý do mở rộng, không lấy cùng tuyến giao làm lý do khóa hàng loạt.

## 3. Những dấu hiệu cần giữ và những dấu hiệu chưa đủ

Một sự kiện đến muộn không tự nó chứng minh luồng vận hành đã sai. Trước khi giữ, cần xác định có mâu thuẫn thực chất hay chỉ có độ trễ truyền dữ liệu.

| Tình huống | Hướng xử lý nghiệp vụ | Có cần giữ không? |
|---|---|---|
| Cùng mã sự kiện được gửi lại, nội dung nghiệp vụ không đổi | Nhận diện lần gửi lại, không tạo thêm lần bàn giao hay khoản thu | Không, nếu không có mâu thuẫn khác |
| Quét xuất kho đến sau bằng chứng giao hàng; quan hệ bàn giao vẫn đầy đủ | Bổ sung lịch sử, không kéo trạng thái hiện tại lùi về xuất kho | Thường không |
| Mất mạng nhưng hàng và người bảo quản được xác nhận, thao tác kế tiếp nằm trong phạm vi ngoại tuyến đã cho phép | Tiếp tục theo quy trình ngoại tuyến, đồng bộ và đối chiếu sau | Không tự động giữ chỉ vì mất mạng |
| Một kiện được xác nhận xuất giao ở tuyến A nhưng có yêu cầu xuất giao tiếp tại tuyến B, chưa có bàn giao nối giữa hai tuyến | Chặn lệnh xuất thứ hai, xác minh hàng và chuỗi trách nhiệm | Có, đối với bước xuất giao chưa đủ căn cứ |
| Kết quả “đã giao” và “đã nhập hoàn” cùng gắn vào một kiện, không xác định được lần giao hoặc nhánh xử lý hợp lệ | Không tự chọn kết quả mới đến; kiểm tra định danh, bằng chứng và bàn giao | Có thể cần giữ kiện đang có trong mạng lưới và chặn kết luận cuối |
| Một mã quét trỏ tới hai kiện vật lý | Kiểm đếm và xác minh định danh; không tự hợp nhất hai kiện | Có, trong phạm vi các kiện bị ảnh hưởng |
| COD đã thu theo chứng từ nhưng bảng kê nộp tiền chưa khớp | Mở chênh lệch tài chính, xác minh người giữ tiền và phân bổ | Chặn chốt tiền liên quan; không mặc nhiên giữ mọi kiện |

Nếu kiện có lịch sử “đã giao” lại xuất hiện ở kho, đó có thể là hàng hoàn hợp lệ, nhầm nhãn hoặc ghi nhận sai. Dữ liệu “đã giao” không buộc hệ thống phủ nhận thực tế có một kiện ở kho. Ngược lại, sự có mặt ở kho không đủ căn cứ xóa kết quả giao cũ. Cần xác định quan hệ hoàn hàng hoặc sửa sai được phê duyệt.

Một quy tắc quan trọng: **hết thời gian chờ không biến dữ kiện thiếu thành dữ kiện đúng**. Hết hạn phải dẫn đến nhắc việc, chuyển cấp xử lý hoặc áp dụng phương án đã được người có thẩm quyền quyết định; không tự mở giữ để tránh quá hạn dịch vụ.

## 4. Lưu trạng thái đã xác nhận và trạng thái xác minh riêng

Không nên thay toàn bộ lịch sử của kiện bằng một nhãn duy nhất “HOLD”. Nếu chỉ có nhãn này, nhân viên không biết hàng bị giữ ở bước nào và sau khi mở giữ phải tiếp tục từ đâu.

Một mô hình nghiệp vụ có thể lưu song song:

- **Trạng thái thực hiện đã được xác nhận gần nhất:** chẳng hạn đã nhận tại kho H, đang giao hoặc đã giao một phần ở mức đơn.
- **Tình trạng xác minh:** không có hồ sơ mở, đang chờ xác minh hoặc đã đóng xác minh.
- **Vị trí vật lý quan sát được:** nơi vừa kiểm tra thấy kiện, thời điểm kiểm tra và người xác nhận. Đây có thể là thông tin mới chưa đủ để hoàn tất chuỗi bàn giao trước đó.
- **Chủ thể đang bảo quản:** người hoặc điểm vận hành chịu trách nhiệm giữ hàng thực tế trong thời gian xác minh.
- **Các thao tác bị chặn:** từng loại lệnh cụ thể và lý do.

Ví dụ, một kiện có thể được biểu diễn là:

```text
Kiện: K-204-B
Trạng thái thực hiện đã xác nhận: Đang giao theo LG-01
Quan sát hiện tại: Có mặt tại điểm H, ô chờ xác minh CX-02
Người bảo quản hiện tại: Ca trưởng H đã xác nhận tiếp nhận bảo quản
Hồ sơ xác minh: XM-031, đang mở
Điểm chưa khớp: Chưa khép bàn giao từ nhân viên giao về điểm H
Bị chặn: Xuất giao lần mới, xác nhận hoàn về người gửi
Được phép: Kiểm đếm, bảo quản, bổ sung bằng chứng, đối chiếu bàn giao
```

“Tiếp nhận bảo quản” trong ví dụ là một hành động có biên bản và thẩm quyền theo quy trình minh họa. Nó không được giả làm chữ ký bàn giao của người vắng mặt, không kết luận ngược rằng bàn giao cũ đã hoàn tất. Hồ sơ cần thể hiện rõ thời điểm và trách nhiệm thực tế mới được xác nhận.

### Dữ liệu tối thiểu của một hồ sơ giữ

| Nhóm thông tin | Nội dung cần lưu |
|---|---|
| Định danh | Mã hồ sơ, kiện bị ảnh hưởng, vận đơn, đơn hàng, lần giao và bảng kê liên quan nếu có |
| Căn cứ | Mã lý do, sự kiện mâu thuẫn hoặc còn thiếu, thao tác chưa đủ căn cứ để cho phép |
| Quyết định | Người hoặc quy tắc được ủy quyền đặt giữ, thời điểm có hiệu lực, phạm vi chặn |
| Hàng thực tế | Vị trí, tình trạng quan sát, người bảo quản và bằng chứng tiếp nhận bảo quản |
| Xử lý | Người phụ trách xác minh, bằng chứng cần bổ sung, hạn phản hồi và tuyến chuyển cấp |
| Thông tin dịch vụ | Ảnh hưởng dự kiến đến hành trình, người cần được thông báo, nội dung và thời điểm thông báo |
| Kết luận | Kết quả đối chiếu, người phê duyệt, các điều kiện đã đạt, thao tác được mở lại |
| Dấu vết | Lịch sử thay đổi, liên kết bản ghi bổ sung hoặc điều chỉnh, lý do và người thực hiện |

Không đưa chi tiết ảnh người nhận, chữ ký hoặc số điện thoại vào thông báo rộng rãi nếu người nhận thông báo không cần các dữ liệu đó để thực hiện công việc.

## 5. Quy trình giữ hàng từ phát hiện đến mở giữ

Sơ đồ sau thể hiện quyết định nghiệp vụ, không giả định một công nghệ đồng bộ cụ thể. Nhánh chưa đủ căn cứ quay về xác minh; nhánh tiếp tục vẫn phải kiểm tra quyền và kế hoạch đang có hiệu lực.

```mermaid
flowchart TD
    A["Nhận sự kiện hoặc đề nghị tác nghiệp"] --> B{"Chỉ là bản gửi lại không đổi?"}
    B -->|Có| C["Ghi nhận đã nhận, không tăng giao dịch"]
    B -->|Không| D{"Bằng chứng đủ cho bước kế tiếp?"}
    D -->|Đủ, không xung đột| E["Cập nhật lịch sử và xét tác nghiệp hợp lệ"]
    D -->|Chưa đủ hoặc xung đột| F["Đặt chặn hẹp và mở hồ sơ xác minh"]
    F --> G["Xác nhận vị trí, người bảo quản và phạm vi giữ"]
    G --> H["Đối chiếu quét mã, bàn giao, POD và COD liên quan"]
    H --> I{"Đã kết luận mọi lý do giữ và có phê duyệt?"}
    I -->|Chưa| J["Nhắc việc hoặc chuyển cấp, không tự mở"]
    J --> H
    I -->|Rồi| K{"Có mâu thuẫn mới hoặc lệnh hết hiệu lực?"}
    K -->|Mâu thuẫn mới| H
    K -->|Chỉ hết hiệu lực lệnh cũ| L["Ghi quyết định mở đúng phạm vi và lập kế hoạch mới"]
    K -->|Không| M["Ghi quyết định mở và xét bước tiếp theo"]
```

### Bước 1: Phát hiện và chặn đúng điểm quyết định

Phát hiện có thể đến từ hệ thống đối chiếu hoặc nhân viên. Quy tắc phải nói rõ:

- Mâu thuẫn nào kích hoạt kiểm tra.
- Lệnh nào chưa được thực hiện trong lúc kiểm tra.
- Cách chống tạo nhiều hồ sơ giữ giống nhau khi sự kiện được gửi lại.
- Ai có quyền đặt giữ thủ công và phải ghi căn cứ gì.

Nếu một nhân viên đang thao tác xuất kiện trong lúc sự kiện mâu thuẫn đến, cần một kết quả rõ ràng tại điểm xác nhận xuất. Nếu xuất chưa được chốt, lệnh phải bị từ chối theo quy tắc giữ. Nếu kiện đã thực sự rời điểm trước khi quyết định giữ có hiệu lực, hệ thống phải ghi nhận tình huống đang phát sinh và yêu cầu đầu mối vận hành phối hợp; không hiển thị rằng kiện vẫn nằm ở ô giữ.

### Bước 2: Xác nhận hàng và bảo quản minh bạch

Người tại điểm có hàng thực hiện kiểm tra theo quy trình: đối chiếu mã, số lượng, nhãn và tình trạng bao gói cần thiết; ghi vị trí và người bảo quản. Nếu chưa tìm thấy hàng, dùng tình trạng “chưa xác định vị trí”, không đánh dấu “đã đưa vào khu chờ”.

Mọi chuyển vị trí bảo quản trong thời gian giữ vẫn phải được ghi nhận. Cho phép di chuyển nội bộ có kiểm soát không đồng nghĩa với cho phép bàn giao ra tuyến giao hoặc hoàn hàng. Bước tiếp nhận bảo quản chỉ dùng trong phạm vi được đơn vị vận hành cho phép, không thay thế các kiểm tra còn thiếu.

### Bước 3: Phân công xác minh và thu thập đúng bằng chứng

Người phụ trách xác minh không chỉ chờ mạng trở lại. Cần có danh sách câu hỏi mở cụ thể, ví dụ:

- Quét tại điểm H thuộc lần nhập nào, ai thực hiện, có đúng kiện không?
- Nhân viên giao có bàn giao kiện về điểm H không? Bảng kê nào ghi nhận?
- Bằng chứng giao hàng thể hiện kiện nào và số lượng nào?
- COD ghi nhận ở cấp đơn hay cấp kiện? Khoản tiền đã được phân bổ theo thỏa thuận chưa?

Có thể cần đối chiếu nhật ký quét, bảng kê bàn giao, kiểm kê tại điểm, bằng chứng giao hàng và bảng kê thu hộ. Không yêu cầu người xử lý “sửa trạng thái cho khớp” trước rồi mới bổ sung chứng từ sau.

### Bước 4: Kết luận và phê duyệt theo loại rủi ro

Điều kiện mở giữ phải đủ cụ thể để hai ca vận hành áp dụng giống nhau:

| Lý do giữ | Điều kiện kết luận tối thiểu trong quy trình minh họa | Vai trò cần tham gia |
|---|---|---|
| Thiếu xác nhận bàn giao | Định danh đúng kiện; đối chiếu số lượng và bên giao/nhận; ghi nhận ngoại lệ nếu không có xác nhận thông thường | Điều phối hoặc quản lý điểm theo thẩm quyền, các bên bàn giao |
| Hai nhánh hành trình xung đột | Xác định nhánh hợp lệ, liên kết sự kiện sai vào hồ sơ điều chỉnh, không còn hai lệnh đang hiệu lực cho cùng kiện | Đầu mối vận hành có quyền phân xử |
| Mã kiện không phân biệt được | Nhận diện lại từng kiện theo quy trình; lưu quan hệ mã cũ và mã được xác nhận; kiểm đếm khớp | Nhân viên kiểm đếm và người phê duyệt định danh |
| Kết quả giao không khớp | Xác định đúng lần giao, kiện và bằng chứng; xử lý quyền lợi dịch vụ theo phạm vi được phép | Điều phối giao nhận, bộ phận xử lý khiếu nại khi cần |
| Chênh lệch COD | Khoản phải thu, đã thu, đã bàn giao và còn phải bàn giao được giải thích, đối chiếu hoặc xử lý ngoại lệ có phê duyệt | Bộ phận đối soát tiền và người có thẩm quyền tài chính |

Các vai trò trên là thiết kế minh họa, không phải một cơ cấu tổ chức bắt buộc. BA cần gắn chúng với quyền thực tế của đơn vị. Nếu một hồ sơ có nhiều lý do giữ, mỗi lý do phải được kết luận. Việc khớp tiền không tự giải quyết thiếu bàn giao kiện, và ngược lại.

### Bước 5: Mở đúng quyền và đánh giá lại bước tiếp theo

Mở giữ không nên có nghĩa “khôi phục mọi lệnh trước đó”. Sau thời gian chờ, tuyến xe, ca làm việc hoặc cam kết giao có thể đã thay đổi. Hệ thống phải:

1. Kiểm tra các lý do giữ còn hiệu lực trên cùng kiện hoặc tác nghiệp.
2. Kiểm tra không có bằng chứng mâu thuẫn mới chưa xử lý.
3. Ghi người quyết định, căn cứ, thời điểm và phạm vi được mở.
4. Xác định tác nghiệp tiếp theo còn hợp lệ, ví dụ lập kế hoạch giao lại thay vì dùng lệnh xuất của ca cũ.
5. Thông báo cho các điểm bị ảnh hưởng và giữ nguyên dấu vết xử lý.

## 6. Đọc sự kiện ngoại tuyến mà không chọn nhầm “sự thật mới nhất”

Nhật ký cần phân biệt ít nhất ba mốc khi có liên quan:

- Thời điểm nghiệp vụ được khai báo là đã xảy ra.
- Thời điểm thiết bị ghi nhận cục bộ.
- Thời điểm hệ thống trung tâm nhận được sự kiện.

Đồng hồ thiết bị có thể lệch. Thứ tự hệ thống nhận không phải thứ tự bàn giao thực tế. Một số thứ tự chỉ có thể xác định bằng quan hệ nghiệp vụ: sự kiện thuộc lần giao nào, gắn với bảng kê nào, ai giao cho ai và bằng chứng nào xác nhận.

Ví dụ, việc nhận được bản ghi “xuất kho” lúc 16:00 sau bản ghi “giao thành công” lúc 15:00 không đủ để kéo kiện từ “đã giao” về “đang vận chuyển”. Ngược lại, nếu cả hai bản ghi thiếu định danh lần giao và có bằng chứng xung đột, không thể chỉ sắp xếp lại thời gian rồi coi như đã giải quyết.

### Các loại trùng và sửa sai phải được phân biệt

- **Gửi lại cùng một sự kiện:** ghi nhận việc đã nhận, không tạo thêm giao dịch vận hành hay khoản COD.
- **Hai lần quét khác nhau tại cùng công đoạn:** có thể là kiểm tra lại hoặc thao tác lặp. Cần xét mã tác nghiệp và kết quả; không mặc nhiên gộp chỉ vì cùng mã kiện.
- **Hai kết quả loại trừ nhau:** cần hồ sơ đối chiếu, không dùng quy tắc “bản sau thắng”.
- **Bản ghi điều chỉnh:** phải chỉ rõ điều chỉnh bản ghi nào, lý do, người có quyền và ảnh hưởng đến các bước đã chạy. Không xóa lịch sử gốc để tạo vẻ liền mạch.

Việc mở giữ phải xét trên tập bằng chứng hiện có tại thời điểm quyết định. Nếu bằng chứng mới làm phát sinh mâu thuẫn quan trọng sau khi đã mở, có thể mở hồ sơ xác minh tiếp nối và chặn các bước chưa thực hiện. Không âm thầm sửa lại quyết định cũ như thể thông tin mới đã có từ trước.

## 7. Sản phẩm mẫu: một đơn, hai kiện, không giữ nhầm toàn bộ

Các mã và số liệu sau được tạo riêng để minh họa, không phải dữ liệu của một hệ thống thực tế.

### Bối cảnh và quy ước

- Đơn `DH-204` có hai kiện hàng thông thường `K-204-A` và `K-204-B`, cùng thuộc vận đơn `VD-204`.
- Cho phép giao từng kiện. Thỏa thuận thu hộ được phân bổ rõ: kiện A là **300.000 đồng**, kiện B là **200.000 đồng**, tổng **500.000 đồng**. Không có khoản phí thu thêm trong ví dụ.
- Lần giao `LG-01` giao cả hai kiện cho nhân viên N. Bảng kê xuất giao được hai bên xác nhận.
- Quy trình minh họa cho phép quản lý điểm H xác nhận tiếp nhận bảo quản khi có kiện thực tế nhưng thiếu xác nhận bàn giao về; hồ sơ này không thay cho kết luận về bàn giao còn thiếu.
- Việc giao lại kiện B cần kết thúc, đối chiếu lần giao trước và có lệnh giao mới được duyệt.

### Các dữ kiện nhận được

| Mã | Nội dung nghiệp vụ | Tình trạng bằng chứng |
|---|---|---|
| E01 | Xuất cả A và B theo LG-01 cho N | Có bảng kê hai bên xác nhận |
| E02 | Giao A cho người nhận, thu 300.000 đồng | Có bằng chứng giao hàng gắn đúng A và LG-01; sự kiện đồng bộ sau khoảng mất mạng |
| E03 | N khai báo chưa giao được B trong LG-01 | Chưa có bằng chứng bàn giao B về điểm H |
| E04 | Điểm H quét nhận B | Bản ghi ngoại tuyến đến muộn, chưa có xác nhận phía giao; không thể dùng đồng hồ thiết bị để khép thứ tự |
| E05 | Bảng kê nộp tiền của N ghi nhận 280.000 đồng, đã được đối soát tiếp nhận | Liên kết với khoản thu của A; chưa có khoản 20.000 đồng còn lại được giải thích |
| E06 | Ca tại H đề nghị đưa B vào lần giao mới LG-02 | Lệnh chưa được chốt |

Kiểm tra thực tế tại H xác nhận đúng kiện B còn nguyên bao gói trong phạm vi quan sát, không có sự kiện giao thành công của B. Ca trưởng H lập ghi nhận tiếp nhận bảo quản tại ô `CX-02`. Khoảng bàn giao từ N về H vẫn chưa được khép.

### Quyết định hợp lý

**Đối với kiện A:** giữ kết quả giao đã được xác nhận. Sự kiện E02 đến muộn không làm nó mất giá trị chỉ vì đến sau một quét khác. Không đánh dấu A đang giữ tại H và không tạo lệnh thu COD lần nữa.

**Đối với kiện B:** mở hồ sơ chờ xác minh bàn giao về. Bảo quản tại `CX-02`, chặn chốt LG-02 và chặn hoàn về người gửi khi chưa có kết luận. Tiếp tục cho phép bổ sung chứng từ, kiểm đếm và ghi nhận chuyển vị trí nội bộ có kiểm soát.

**Đối với đơn và vận đơn:** thể hiện đã giao một phần, A đã giao, B đang chờ xác minh tại H. Không hiển thị “đã giao toàn bộ” hoặc “toàn bộ đơn nằm tại H”.

**Đối với tiền:**

```text
COD phải thu của toàn đơn                     500.000 đồng
Đã thu ở kiện A theo bằng chứng               300.000 đồng
Chưa thu ở kiện B do chưa giao                200.000 đồng
Tiền từ A đã được đối soát tiếp nhận          280.000 đồng
Chênh lệch cần xác minh của khoản A            20.000 đồng
```

Khoản 200.000 đồng của B là **chưa đến kết quả thu theo lần giao này**, không phải tiền N đã thu rồi làm thiếu. Khoản 20.000 đồng là chênh lệch giữa tiền đã thu của A và tiền đã được tiếp nhận đối soát; cần xác minh nguyên nhân, không tự kết luận trách nhiệm cá nhân hoặc tự ghi thành khoản giảm trừ. Việc mở giữ vật lý B không phụ thuộc vào bù 20.000 đồng, trừ khi đơn vị có một quy định liên quan riêng được xác lập và áp dụng đúng thẩm quyền.

### Bằng chứng để B tiếp tục

Hồ sơ phải làm rõ lần trả B từ N về H, đối chiếu định danh và số lượng, ghi nhận xác nhận hoặc phương án ngoại lệ được phê duyệt. Nếu đã khép được trách nhiệm, không còn lý do giữ khác và kế hoạch giao còn hợp lệ, người có quyền có thể mở bước lập lần giao mới cho B.

Nếu sau đó bản đồng bộ của E04 xuất hiện thêm một lần với cùng định danh sự kiện, không tạo hồ sơ giữ mới, không nhập thêm một kiện B và không khép lại bàn giao thêm lần nữa.

### Sản phẩm đầu ra: bộ quyết định và hồ sơ bàn giao ca

Bảng sau là đặc tả nghiệp vụ dùng cùng các AC ở mục 9. Mỗi dòng được đánh giá theo đối tượng, không lấy một trạng thái tổng hợp của đơn để thay thế.

| Quy tắc | Điều kiện đầu vào | Quyết định và dấu vết bắt buộc |
|---|---|---|
| Q1 | E02 có bằng chứng đúng A và LG-01; không có xung đột của A | A đã giao; ghi đã thu 300.000 đồng; không phát lệnh giao hoặc thu lại A |
| Q2 | B có thật tại H, thiếu khép bàn giao từ N | Mở XM-031 cho B; ghi H/CX-02 và ca trưởng bảo quản; chặn chốt LG-02, chặn hoàn B; liên kết E03–E04 |
| Q3 | Khoản A đã thu 300.000 đồng nhưng tiếp nhận đối soát 280.000 đồng | Mở chênh lệch 20.000 đồng trên khoản A; giao đầu mối đối soát; không gọi 200.000 đồng của B là tiền thất thoát |
| Q4 | E04 gửi lại nguyên định danh và nội dung | Giữ một hiệu lực nghiệp vụ; lưu dấu tiếp nhận bản gửi lại, không tăng tồn hoặc số hồ sơ |
| Q5 | Cùng định danh E04 nhưng nội dung khác | Lưu bản nhận xung đột để kiểm tra nguồn; không ghi đè bản gốc, không tự mở XM-031 |
| Q6 | Đã xác minh bàn giao B, phê duyệt hợp lệ, không còn lý do giữ; lệnh cũ hết hiệu lực | Đóng lý do bàn giao của XM-031 có căn cứ; mở quyền lập kế hoạch mới, không khôi phục lệnh cũ |

Để khép kịch bản đầu-cuối, giả định trong ca sau N và H đối chiếu được bảng kê trả B mã BK-TRA-204, định danh và số lượng đều khớp; quản lý điểm H được ủy quyền ghi kết luận sau khi kiểm tra B tại CX-02; không có bằng chứng xung đột mới. LG-02 đã hết hiệu lực. Hồ sơ bàn giao ca khi đó phải hoàn chỉnh như sau:

```text
Hồ sơ XM-031 / kiện K-204-B / vận đơn VD-204 / đơn DH-204
Kết luận: Khép thiếu xác nhận bàn giao B từ N về H theo bảng kê đã đối chiếu.
Bằng chứng: E03, E04 và BK-TRA-204 đã có xác nhận của N và H.
Người phê duyệt: Quản lý điểm H, có quyền mở lý do thiếu bàn giao theo ví dụ.
Mốc quyết định: Ca sau, sau đối chiếu BK-TRA-204 và kiểm tra B tại CX-02.
Phạm vi mở: Chặn do thiếu bàn giao B được gỡ; không có lý do giữ khác trên B.
Vị trí trước tác nghiệp mới: H / CX-02, ca trưởng H chịu trách nhiệm bảo quản.
Tác nghiệp kế tiếp: Lập và duyệt kế hoạch giao mới; LG-02 cũ không còn hiệu lực.
Kết quả giao: A đã giao, B chưa giao; DH-204 vẫn đã giao một phần.
COD: A đã thu 300.000, đã tiếp nhận 280.000, còn chênh lệch mở 20.000 đồng.
COD: B còn phải thu 200.000 đồng khi giao theo thỏa thuận; chưa ghi đã thu.
Bàn giao công việc: Điều phối H nhận lập kế hoạch mới cho B.
Theo dõi tiền: Bộ phận đối soát tiếp tục xử lý chênh lệch khoản A.
```

Đây là mẫu nội dung đã điền theo dữ kiện tình huống, không phải chứng từ phê duyệt thực tế. Khi triển khai, các liên kết chứng từ, danh tính người duyệt và mốc quyết định phải được ghi từ tác nghiệp thật; thiếu các dữ liệu bắt buộc đó thì chưa được xác nhận mở trên hệ thống.

**Vì sao chọn thiết kế này:**

1. Tách kết quả giao A khỏi giữ B để người nhận không bị giao hoặc thu lặp; tổng đơn vẫn phản ánh giao một phần.
2. Tách quan sát vị trí B khỏi kết luận bàn giao để bảo quản được hàng ngay mà không tạo xác nhận thay người vắng mặt.
3. Tách hồ sơ tiền của A khỏi quyền xuất B để 20.000 đồng chưa giải thích không bị che lấp khi B tiếp tục hành trình.
4. Kiểm tra lại hiệu lực kế hoạch tại lúc mở giữ để không phát sinh xuất theo ca cũ; bản gửi lại E04 không thay đổi quyết định, nhưng bản xung đột phải được xét lại.

## 8. Ma trận quyền trong thời gian giữ

Một nút “mở khóa” không đủ mô tả quyền vận hành. BA cần chỉ rõ thao tác và điều kiện áp dụng.

| Thao tác | Khi đang giữ chờ xác minh bàn giao | Điều kiện hoặc lý do |
|---|---|---|
| Xem hồ sơ và bằng chứng | Cho phép theo quyền truy cập | Các bên thấy đủ thông tin để xử lý, không phát tán dữ liệu người nhận |
| Bổ sung sự kiện ngoại tuyến | Cho phép tiếp nhận | Vẫn kiểm tra trùng, định danh và nguồn; nhận dữ liệu không có nghĩa tự mở giữ |
| Kiểm kê, chụp tình trạng cần thiết | Cho phép theo quy trình | Lưu người thực hiện, thời điểm và kết quả |
| Chuyển ô bảo quản nội bộ | Cho phép có kiểm soát | Cập nhật vị trí và người bảo quản; không chuyển thành xuất giao |
| Chốt xuất giao lần mới | Chặn | Chưa khép điều kiện bàn giao và kế hoạch tiếp theo |
| Xác nhận hoàn về người gửi | Chặn nếu phụ thuộc mâu thuẫn đang mở | Không dùng hoàn hàng làm lối thoát cho hồ sơ chưa xác minh |
| Sửa hoặc xóa sự kiện gốc | Không cho phép xóa dấu vết để giải quyết mâu thuẫn | Dùng bản ghi điều chỉnh có thẩm quyền và liên kết bản gốc |
| Mở giữ | Chỉ người được ủy quyền, khi đủ điều kiện | Kiểm tra mọi lý do giữ còn hiệu lực và ghi quyết định |
| Chốt COD không liên quan | Xét độc lập theo quy tắc tiền | Không khóa toàn bộ chỉ vì cùng đơn hoặc cùng ca |

Trong thời gian mất mạng, điểm giữ có thể dùng danh sách kiểm soát và bàn giao ca theo quy trình dự phòng được phép. Khi có mạng trở lại, phải đối chiếu danh sách đó với các quyết định trung tâm. Kết nối phục hồi chỉ cho phép đồng bộ; nó không tự chứng minh hồ sơ đã đủ điều kiện mở giữ.

## 9. Tiêu chí nghiệm thu nên kiểm tra được tại hiện trường

Các tiêu chí sau minh họa hành vi cần thống nhất giữa vận hành, đối soát và hệ thống.

### AC1: Không kéo lùi trạng thái vì sự kiện cũ đến muộn

- **Cho trước:** A đã giao, bằng chứng đúng kiện và lần giao; chuỗi bàn giao không có mâu thuẫn.
- **Khi:** bản ghi xuất kho của A đến sau do mất mạng và được đối chiếu là sự kiện lịch sử hợp lệ.
- **Thì:** A vẫn là đã giao; lịch sử được bổ sung đúng quan hệ; không tạo giữ hoặc lệnh giao mới chỉ từ độ trễ này.

### AC2: Chặn xuất mới cho kiện đang tranh lệch bàn giao

- **Cho trước:** B có hồ sơ giữ đang hiệu lực, hàng đang được bảo quản tại H.
- **Khi:** ca tại H xác nhận xuất B theo LG-02.
- **Thì:** lệnh không được chốt; màn hình nêu mã hồ sơ, lý do chặn và đầu mối xử lý; không sinh bảng kê xuất có hiệu lực.

### AC3: Gửi lại không làm tăng số lượng hay số hồ sơ

- **Cho trước:** E04 đã được nhận và liên kết vào hồ sơ xác minh của B.
- **Khi:** E04 được gửi lại với cùng định danh và nội dung.
- **Thì:** không nhập thêm kiện, không mở thêm hồ sơ cùng nguyên nhân và không tăng số lần bàn giao.
- **Và:** nếu cùng định danh nhưng nội dung khác, hệ thống ghi nhận xung đột để xử lý, không âm thầm ghi đè.

### AC4: Giao một phần không biến thành giữ toàn đơn

- **Cho trước:** A đã giao 300.000 đồng COD, B chưa giao và đang giữ.
- **Khi:** xem đơn DH-204 hoặc vận đơn VD-204.
- **Thì:** thấy kết quả riêng từng kiện; tổng COD đã thu là 300.000 đồng, phần của B chưa thu là 200.000 đồng; không có lệnh thu lại tiền của A.

### AC5: Giải quyết một lý do không mở mọi chặn

- **Cho trước:** B vừa thiếu xác nhận bàn giao, vừa có một vấn đề định danh riêng còn mở.
- **Khi:** người phụ trách bổ sung đủ xác nhận bàn giao.
- **Thì:** lý do bàn giao được đóng có dấu vết, nhưng lệnh xuất vẫn bị chặn bởi vấn đề định danh; giao diện cho biết lý do còn lại.

### AC6: Hết hạn phải chuyển cấp, không tự xuất

- **Cho trước:** hồ sơ đã quá hạn xử lý và chưa đủ bằng chứng.
- **Khi:** chạy nhắc việc hoặc đổi ca.
- **Thì:** chuyển việc tới vai trò chịu trách nhiệm, cập nhật thời gian chờ và thông báo cần thiết; kiện vẫn ở trạng thái hạn chế đã xác định, không tự chuyển sang sẵn sàng xuất.

### AC7: Mở giữ có kiểm tra quyết định mới nhất

- **Cho trước:** hồ sơ chuẩn bị mở giữ, nhưng một bằng chứng mâu thuẫn mới đã được tiếp nhận trước khi xác nhận mở.
- **Khi:** người có quyền xác nhận mở giữ.
- **Thì:** điều kiện phải được đánh giá lại; không cho mở chỉ theo kết quả kiểm tra cũ; quyết định cuối cùng và bằng chứng được dùng phải được lưu.

### AC8: Hàng chưa tìm thấy không được báo là đã giữ vật lý

- **Cho trước:** hệ thống chặn xuất một kiện nhưng chưa ai xác nhận vị trí thực tế.
- **Khi:** nhân viên xem danh sách hàng chờ xác minh.
- **Thì:** thấy “chưa xác định vị trí”, người phụ trách truy tìm và bước đang bị chặn; không thấy một ô bảo quản được tự điền như thể đã kiểm tra.

### AC9: Mạng trở lại không tự gỡ chặn tại điểm

- **Cho trước:** ca kho đã lập danh sách giữ theo quy trình dự phòng, chưa đối chiếu xong với trung tâm.
- **Khi:** thiết bị kết nối lại.
- **Thì:** dữ liệu được đồng bộ và đối chiếu; nhân viên không được chốt xuất kiện đang giữ chỉ vì thiết bị báo đã có mạng.

### AC10: Có thể mở luồng vật lý nhưng vẫn còn đối soát tiền

- **Cho trước:** điều kiện mở giữ B đã đủ, còn khoản chênh lệch 20.000 đồng của A chưa được giải thích.
- **Khi:** người có quyền mở giữ B theo phạm vi được phép.
- **Thì:** B có thể được xem xét cho kế hoạch giao mới; chênh lệch tiền của A vẫn mở, không bị đánh dấu đã khớp theo việc mở giữ B.

## 10. Thông tin cần hiển thị và theo dõi vận hành

Một danh sách “hàng HOLD” chỉ có mã kiện và tuổi tồn không giúp ca sau xử lý. Danh sách vận hành nên cho biết:

- Kiện nào, đang được xác nhận ở đâu, ai đang bảo quản.
- Lý do giữ và thao tác đang bị chặn.
- Bằng chứng nào còn thiếu, ai đang phụ trách và hạn phản hồi.
- Mốc kiểm tra thực tế gần nhất, không chỉ mốc nhận dữ liệu gần nhất.
- Ảnh hưởng đến giao hàng, thu hộ hoặc hoàn hàng và lần thông báo gần nhất.
- Quyết định tiếp theo phải được ai phê duyệt.

Thông báo cho khách hàng nên mô tả đúng điều đã biết, chẳng hạn: “Kiện B đang được giữ tại điểm H để đối chiếu thông tin bàn giao; thời gian giao lại chưa được xác nhận.” Không hứa ngày giao mới khi chưa có kế hoạch, không thông báo “thất lạc” khi mới chỉ thiếu dữ liệu và không che giấu tình trạng chờ xác minh bằng một trạng thái “đang vận chuyển” chung chung.

Các chỉ số giúp đánh giá quy trình gồm:

| Chỉ số | Mục đích và lưu ý |
|---|---|
| Số hồ sơ mở theo lý do, điểm và người phụ trách | Nhìn ra khâu thường thiếu bàn giao; không chỉ đếm tổng |
| Thời gian từ phát hiện đến xác nhận vị trí thực tế | Phân biệt chậm tìm hàng với chậm hoàn tất hồ sơ |
| Tuổi hồ sơ chưa đóng | Theo dõi cả hồ sơ còn mở, tránh chỉ báo thời gian của hồ sơ đã xử lý xong |
| Tỷ lệ phải mở lại sau khi đã mở giữ | Phát hiện tiêu chí mở giữ chưa đủ hoặc bằng chứng đến muộn chưa được xử lý tốt |
| Số lần chặn nhầm do bản gửi lại | Kiểm tra quy tắc nhận diện trùng, tránh tạo tồn giả |
| Số quyết định mở theo ngoại lệ và căn cứ | Theo dõi chất lượng quản trị, không biến ngoại lệ thành đường đi mặc định |
| Chênh lệch COD chưa giải thích | Theo dõi riêng tiền và hàng, có liên kết nhưng không cộng lẫn |

Không thưởng riêng cho việc giảm số kiện chờ xác minh nếu cách đạt được là chuyển chúng sang trạng thái khác mà chưa giải quyết nguyên nhân.

## 11. Những câu hỏi BA phải chốt trước khi đưa vào vận hành

- Mỗi loại mâu thuẫn chặn đúng những lệnh nào, ở cấp kiện hay cấp tác nghiệp?
- Ai có quyền đặt giữ, xác nhận bảo quản, phân xử và mở giữ? Khi thiếu người trong ca thì chuyển cho ai?
- Những bằng chứng nào bắt buộc, trường hợp nào được dùng quy trình ngoại lệ và ai phê duyệt ngoại lệ đó?
- Làm sao nhận biết một bản gửi lại, một lần quét kiểm tra mới và một bản ghi điều chỉnh?
- Khi sự kiện đến muộn sau khi mở giữ, điều kiện nào khiến phải xác minh tiếp, ai xử lý các bước đã thực hiện?
- Nếu hàng không ở điểm hệ thống dự kiến, ai chịu trách nhiệm tìm và báo tiến độ?
- Nếu quá hạn, cơ chế chuyển cấp và thông báo nào được dùng mà không tự mở giữ?
- Khi mở giữ, có còn lý do khác hoặc lệnh cũ đã hết hiệu lực không?
- COD được phân bổ thế nào khi giao một phần, và tiền thu, tiền nộp, chênh lệch được đối soát riêng ra sao?

Điểm cốt lõi là không dùng một nhãn “chờ xác minh” để che phần chưa hiểu. Một luồng giữ hàng tốt phải chỉ rõ **đang thiếu điều gì, hàng thực tế do ai bảo quản, bước nào chưa được làm và bằng chứng nào cho phép tiếp tục**. Khi các câu hỏi đó được trả lời, mất mạng hoặc sự kiện sai thứ tự trở thành một ngoại lệ có thể quản lý, thay vì một lý do để tự đoán trạng thái của hàng và tiền.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Sự kiện nào đến cuối thì thay trạng thái hiện tại | Nhầm thời điểm nhận với quan hệ bàn giao; quét xuất muộn kéo kiện đã giao về đang giao | Xét đúng kiện, lần giao, bảng kê và bằng chứng. Sai: xuất đến sau nên giao lại A. Đúng: bổ sung xuất vào lịch sử, A vẫn đã giao nếu chuỗi đã khớp |
| Một kiện thiếu bàn giao thì khóa cả đơn | Không tách cấp đơn và kiện; cản giao kiện không liên quan hoặc báo sai vị trí | Gắn phạm vi chặn vào mã kiện và lệnh cụ thể; đơn hiển thị kết quả từng kiện, chỉ mở rộng phạm vi khi có phụ thuộc được ghi rõ |
| Có nhãn HOLD thì mặc định hàng đang trong kho | Trộn chặn hệ thống với giữ vật lý; ca sau bỏ truy tìm vì tưởng đã có người giữ | Ghi riêng vị trí đã kiểm tra, người bảo quản và thời điểm; chưa tìm thấy thì ghi chưa xác định vị trí, vẫn chỉ định người xử lý |
| Mạng trở lại hoặc hết hạn thì tự mở giữ | Dùng tình trạng kết nối hoặc tuổi hồ sơ thay cho bằng chứng; lệnh xuất chưa đủ căn cứ vẫn chạy | Phục hồi mạng chỉ kích hoạt đồng bộ và đối chiếu; hết hạn chuyển cấp. Mở giữ phải qua mọi điều kiện đã định và đúng người duyệt |
| Đã nhập B về thì xóa sự kiện đang giao cho gọn | Muốn làm liền lịch sử trước khi xác minh; mất dấu người chịu trách nhiệm ở khoảng bàn giao | Giữ bản gốc, thêm quan sát thực tế và hồ sơ ngoại lệ; chỉ điều chỉnh bằng bản ghi liên kết, lý do và người có quyền |
| Đánh dấu thiếu COD 220.000 đồng vì mới tiếp nhận 280.000 trên tổng 500.000 | Cộng tiền B chưa thu với tiền A đã thu chưa bàn giao; gây kết luận sai và nguy cơ thu lặp | Tách 200.000 của B chưa thu khỏi 20.000 chênh lệch A; đối chiếu khoản thu theo kiện và lần giao trước khi chốt tiền |
| Đóng một lý do giữ rồi khôi phục toàn bộ lệnh cũ | Bỏ sót lý do giữ khác hoặc kế hoạch hết hiệu lực; phát sinh xuất trái điều kiện hiện tại | Đánh giá tất cả lý do còn mở ngay lúc xác nhận, kiểm tra lệnh và ca còn hiệu lực; chỉ mở đúng phạm vi được duyệt |

## Bài thực hành

Các bài dưới đây độc lập về mã và tiền. Không cộng dồn dữ kiện của bài này vào bài khác. Chính sách, vai trò và quyền trong đề đều là giả định dùng cho bài học.

### Bài 1 — Mở giữ không đồng nghĩa xuất giao

**Đầu vào:** DH-204 có A và B thuộc VD-204, được giao từng kiện. A đã giao trong LG-01 với bằng chứng hợp lệ, COD đã thu 300.000 đồng, đối soát tiếp nhận 280.000 đồng. B có COD 200.000 đồng chưa thu, từng giữ vì thiếu bàn giao về H; hiện N và H đã xác nhận bảng kê, đúng định danh và số lượng. B đang tại CX-02 do ca trưởng H bảo quản, không có lý do giữ khác. Người có quyền đã kết luận đủ điều kiện mở. Kế hoạch LG-02 cũ hết hiệu lực, chưa có kế hoạch mới được chốt. E04 quét nhận B được gửi lại nguyên định danh, nguyên nội dung. Chênh lệch 20.000 đồng của A vẫn chưa được giải thích.

**Đầu ra:** Lập quyết định về mở giữ B, quyền xuất theo LG-02 và bản gửi lại E04; ghi trạng thái đơn và bốn số tiền phải thu/đã thu/đã tiếp nhận/chênh lệch; liệt kê nội dung bàn giao ca.

### Bài 2 — Phân biệt gửi lại với xung đột cùng mã

**Đầu vào:** Kiện K-315 có một hồ sơ giữ XM-315 vì chưa xác nhận bên giao; vị trí kho T và người bảo quản đã được kiểm tra. Trung tâm đã nhận quét E315: K-315 nhập kho T, gắn bảng kê BK-315. Lần nhận tiếp theo vẫn là E315 với cùng nội dung. Lần nhận sau nữa cũng mang E315 nhưng ghi kho U. Chưa có xác nhận giải thích sự khác nhau; chưa đủ bằng chứng khép bàn giao.

**Đầu ra:** Viết ba dòng quyết định cho bản đầu, bản gửi lại và bản khác nội dung, nêu số hiệu lực nhập kiện và hồ sơ giữ do chuỗi bản tin này tạo ra; xác định thao tác tiếp tục được phép, thao tác bị chặn và bằng chứng cần bổ sung.

### Bài 3 — Tiền chưa nộp không phải hàng chưa giao

**Đầu vào:** DH-418 có C và D, thuộc VD-418, cho phép giao một phần. COD C là 450.000 đồng, D là 150.000 đồng. C đã giao có POD đúng C và LG-418, đã thu 450.000 đồng; đã tiếp nhận đối soát 420.000 đồng, chưa có chứng từ giải thích số còn lại. D chưa giao, đúng định danh, đang ở kho V, bàn giao đầy đủ, kế hoạch giao còn hiệu lực. Một bản quét xuất C thuộc LG-418 đến sau POD do mất mạng nhưng được xác nhận là lịch sử hợp lệ. Không có quy định liên kết chặn xuất D với chênh lệch tiền C.

**Đầu ra:** Tính tổng COD phải thu, đã thu, chưa thu, đã tiếp nhận và chênh lệch cần xác minh. Quyết định trạng thái C, D, đơn và phạm vi chặn tiền/hàng; viết hai tiêu chí Cho trước–Khi–Thì để ngăn thu lặp và giữ nhầm D.

### Bài 4 — Hai lý do giữ và bằng chứng mới khi xác nhận mở

**Đầu vào:** Kiện K-522 tại kho W có hai lý do giữ: H1 thiếu bàn giao và H2 chưa phân biệt nhãn. Xuất giao và xác nhận hoàn đang bị chặn. Theo quyền trong đề, quản lý điểm duyệt H1 sau đối chiếu hai bên; H2 cần kiểm đếm có chứng kiến và quản lý định danh phê duyệt. H1 đã đủ bằng chứng, H2 chưa xong. Sau đó H2 cũng được xác nhận đạt và người có quyền chuẩn bị mở; trước lúc xác nhận cuối, một bằng chứng mới mâu thuẫn vị trí được tiếp nhận. Quá hạn phản hồi phải chuyển cấp điều phối, không tự mở. Nếu cuối cùng đủ điều kiện, lệnh xuất ca cũ đã hết hiệu lực.

**Đầu ra:** Thiết kế bảng quyết định ít nhất bốn tình huống: chỉ H1 đã đóng, cả hai đủ nhưng có bằng chứng mới, quá hạn chưa giải quyết, và đủ căn cứ cuối cùng. Với mỗi tình huống ghi quyền xuất/hoàn, đầu mối, bằng chứng hoặc quyết định tiếp theo và dấu vết cần lưu. Bổ sung một AC ngăn kiểm tra cũ được dùng để mở sau khi đã có mâu thuẫn mới.

## Đáp án gợi ý

<details>
<summary>Đáp án bài thực hành 1–4</summary>

### Bài 1

B có thể được mở giữ bàn giao vì các điều kiện đã được xác nhận và không còn lý do giữ khác. Tuy nhiên, không được tự xuất theo LG-02 đã hết hiệu lực; phải lập hoặc duyệt kế hoạch còn hiệu lực theo quy trình.

E04 gửi lại không tạo sự kiện bàn giao mới và không làm mở lại hồ sơ nếu không có nội dung mâu thuẫn mới. Đơn vẫn đã giao một phần vì B chưa được giao cho người nhận.

COD của A vẫn đã thu 300.000 đồng, đã đối soát tiếp nhận 280.000 đồng, còn chênh lệch 20.000 đồng cần giải thích. COD của B là 200.000 đồng chưa thu, không được chuyển thành đã thu chỉ vì kiện đã mở giữ. Tổng phải thu theo thỏa thuận của đơn vẫn là 500.000 đồng; các khoản thu và bàn giao tiền không tăng theo số lần gửi lại sự kiện.

Ca tiếp theo cần nhận được kết luận mở giữ, căn cứ, người phê duyệt, vị trí và người bảo quản B, yêu cầu lập kế hoạch mới, cùng đầu mối tiếp tục xử lý chênh lệch COD của A. Thông tin “đã mở giữ” không thay cho xác nhận “đã xuất giao”.

Bảng số tiền tóm tắt: phải thu toàn đơn 500.000 đồng; đã thu 300.000 đồng; chưa thu 200.000 đồng; đã tiếp nhận 280.000 đồng; chênh lệch tiền đã thu cần xác minh 20.000 đồng. Phải ghi riêng khoản chưa thu vì nó chưa là tiền đang được bàn giao.

### Bài 2

| Bản nhận | Quyết định | Hiệu lực và hồ sơ |
|---|---|---|
| E315 đầu, kho T/BK-315 | Liên kết quét vào XM-315; chưa khép bàn giao chỉ bằng một phía quét | Một hiệu lực nhập được nhận theo dữ kiện, một hồ sơ XM-315 |
| E315 lặp nguyên nội dung | Ghi dấu nhận lại, không thêm nhập kiện hoặc hồ sơ | Vẫn một hiệu lực nhập, một XM-315 |
| E315 nhưng ghi U | Lưu xung đột, không ghi đè T, không phát sinh nhập có hiệu lực ở U | Vẫn một hiệu lực nhập đã nhận; xung đột nằm trong XM-315, không tạo hồ sơ trùng cùng vụ việc |

Tiếp tục bảo quản, kiểm đếm, đối chiếu nhật ký gốc và bảng kê, xác minh người quét và vị trí thực tế hiện tại. Chặn xuất mới và hoàn nếu phụ thuộc bàn giao đang tranh lệch. Bản thứ ba không phải gửi lại vô hại vì nội dung đã thay đổi; người có thẩm quyền phải kết luận nguồn nào đúng, đồng thời khép xác nhận hai bên còn thiếu.

### Bài 3

Tổng phải thu 600.000 đồng; đã thu 450.000 đồng; chưa thu 150.000 đồng; đã tiếp nhận 420.000 đồng; chênh lệch cần xác minh 30.000 đồng. C vẫn đã giao, D chưa giao và đủ điều kiện xét xuất theo kế hoạch hiện hành; đơn đã giao một phần. Mở chênh lệch trên khoản tiền C, không tự chặn D và không kéo trạng thái C lùi vì quét đến muộn.

- **AC ngăn thu lặp:** Cho trước C đã giao và thu 450.000 đồng với POD hợp lệ; khi nhận quét xuất lịch sử đúng LG-418; thì chỉ bổ sung lịch sử, không sinh lệnh thu hoặc giao lại C. Quan hệ lần giao và bằng chứng quyết định ý nghĩa sự kiện, không phải thứ tự đến.
- **AC ngăn giữ nhầm:** Cho trước D đủ bàn giao, định danh và kế hoạch, chỉ có khoản C lệch 30.000 đồng; khi xét xuất D; thì không từ chối chỉ vì chênh lệch C, đồng thời hồ sơ tiền C vẫn mở. Hai phạm vi không có phụ thuộc theo đề.

### Bài 4

| Tình huống | Xuất/hoàn | Đầu mối và bước tiếp theo | Dấu vết cần lưu |
|---|---|---|---|
| Chỉ H1 đóng | Vẫn chặn cả hai theo H2 | Quản lý định danh nhận kiểm đếm có chứng kiến và kết luận H2 | Bằng chứng đóng H1; lý do H2 còn hiệu lực; vị trí và người bảo quản |
| H1, H2 đủ nhưng có mâu thuẫn mới trước xác nhận | Chưa cho xuất/hoàn | Đầu mối xác minh đối chiếu bằng chứng vị trí mới và các bên liên quan; người duyệt xét lại tập bằng chứng | Thời điểm nhận bằng chứng mới, phạm vi chặn, việc chưa xác nhận mở và người nhận xử lý |
| Quá hạn chưa giải quyết | Giữ nguyên chặn đang cần thiết | Chuyển cấp điều phối theo đề, không dùng hết hạn làm căn cứ mở | Thời điểm quá hạn, người nhận chuyển cấp, phản hồi và lần thông báo |
| Đã giải quyết cả mâu thuẫn mới, có phê duyệt cuối | Mở đúng phạm vi; chưa được tự xuất/hoàn | Người có quyền ghi quyết định, điều phối lập kế hoạch mới; tác nghiệp hoàn chỉ được xét nếu có yêu cầu hợp lệ riêng | Căn cứ cho từng lý do, người duyệt, thời điểm và phạm vi mở; lệnh cũ hết hiệu lực |

**AC:** Cho trước kết quả kiểm tra cũ cho thấy H1 và H2 đã đủ nhưng bằng chứng vị trí xung đột đã đến trước lúc xác nhận; khi người duyệt xác nhận mở; thì hệ thống đánh giá lại tập bằng chứng, không chốt mở theo kết quả cũ và giao xử lý mâu thuẫn mới có dấu vết. Điều này ngăn khoảng hở giữa lúc kiểm tra và lúc quyết định được ghi nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao vị trí vật lý vừa kiểm tra được và trạng thái thực hiện đã xác nhận có thể khác nhau mà không phải xóa một trong hai?
2. Một bản quét cũ đến sau POD có luôn khiến phải giữ hàng không? Điều kiện nào quyết định?
3. Hai bản tin cùng mã nhưng khác nội dung có được coi là gửi lại không đổi không?
4. Vì sao chưa thu COD của kiện chưa giao khác với chênh lệch tiền đã thu nhưng chưa bàn giao đủ?
5. Mở một lý do giữ có đồng nghĩa được phát lệnh xuất ngay không?
6. Khi mạng phục hồi và khi hồ sơ quá hạn, hai sự kiện này thay đổi trách nhiệm xử lý thế nào mà không thay bằng chứng mở giữ?

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Vị trí là quan sát hiện tại có người xác nhận, còn trạng thái thực hiện phản ánh bước đã có đủ căn cứ. Lưu cả hai cùng hồ sơ khoảng bàn giao chưa khép giúp bảo quản đúng mà không giả tạo xác nhận quá khứ.
2. Không. Nếu đúng kiện, đúng lần giao, chuỗi bàn giao và POD nhất quán thì bổ sung lịch sử, giữ kết quả giao; nếu có xung đột thực chất hoặc thiếu căn cứ cho bước kế tiếp thì xét chặn đúng phạm vi.
3. Không. Cùng định danh khác nội dung là xung đột cần lưu và xác minh nguồn, không được âm thầm ghi đè hoặc tạo hai hiệu lực nhập; quy tắc chống trùng không phải quyền bỏ qua mâu thuẫn.
4. Chưa thu là nghĩa vụ còn chưa được thực hiện theo kết quả giao, còn chênh lệch là phần tiền đã thu chưa giải thích đủ trong bàn giao/đối soát. Gộp chúng gây quy trách nhiệm sai và có thể thu lặp người nhận.
5. Không. Phải xét lý do giữ khác, bằng chứng mới, phạm vi phê duyệt và hiệu lực kế hoạch. Mở chặn chỉ bỏ hạn chế đã kết luận, không tự tạo một lần xuất hoặc lần hoàn hợp lệ.
6. Mạng phục hồi cho phép tiếp nhận và đối chiếu dữ liệu dự phòng; quá hạn kích hoạt nhắc việc hoặc chuyển cấp theo quyền. Cả hai không xác nhận bàn giao, định danh hay tiền nên không tự thỏa điều kiện mở.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lý do giữ chỉ rõ kiện hoặc tác nghiệp bị ảnh hưởng, không mặc định khóa cả đơn/vận đơn.
- [ ] Trạng thái thực hiện, vị trí đã kiểm tra, người bảo quản và tình trạng xác minh được hiển thị tách biệt.
- [ ] Kiện chưa tìm thấy không bị ghi là đã vào một ô giữ; có đầu mối truy tìm và cập nhật.
- [ ] Bản gửi lại nguyên nội dung không tăng tồn, số bàn giao, hồ sơ giữ hay khoản COD; cùng mã khác nội dung được đưa vào xác minh.
- [ ] Quét lịch sử đến sau POD hợp lệ không kéo lùi kết quả giao hoặc tạo lệnh thu lại.
- [ ] Mỗi lệnh xuất/giao lại/hoàn/chốt tiền bị chặn có lý do, hồ sơ và đầu mối giải quyết tra được tại điểm quyết định.
- [ ] Điều kiện mở được kiểm tra cho tất cả lý do còn hiệu lực, kể cả bằng chứng mới nhận trước xác nhận cuối.
- [ ] Mở giữ ghi rõ người có quyền, căn cứ, thời điểm và phạm vi; lệnh hết hiệu lực không tự khôi phục.
- [ ] Giao một phần thể hiện từng kiện; tiền phải thu, đã thu, đã tiếp nhận và chênh lệch được đối chiếu riêng.
- [ ] Mất mạng, phục hồi mạng, đổi ca và quá hạn đều có bước tiếp nhận/chuyển cấp nhưng không tự mở giữ.
- [ ] Bản gốc và bản điều chỉnh được liên kết, không xóa dấu vết; thông báo chỉ chia sẻ dữ liệu người nhận cần thiết cho đúng vai trò.

## Tài liệu tham khảo

Các nguồn dưới đây hỗ trợ chuẩn hóa định danh, ngữ nghĩa sự kiện và hồ sơ quan sát. Chúng không tự quyết định quyền giữ/mở hàng, phân bổ COD hay thẩm quyền phê duyệt của một doanh nghiệp; các quy tắc đó phải được thống nhất trong quy trình vận hành.

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu mô hình chia sẻ sự kiện truy xuất về đối tượng, thời gian, địa điểm và ngữ cảnh nghiệp vụ để thiết kế bằng chứng bàn giao và quan sát tại điểm giữ.
2. [GS1 — Core Business Vocabulary (CBV)](https://ref.gs1.org/standards/cbv/): Tra cứu bộ từ vựng chuẩn cho bước nghiệp vụ và tình trạng liên quan sự kiện; hỗ trợ thống nhất cách hiểu thay vì gom mọi vấn đề vào một nhãn HOLD.
3. [Cloud Native Computing Foundation — CloudEvents Specification](https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md): Tra cứu thuộc tính định danh và nguồn của sự kiện khi mô tả bản gửi lại, nguồn ghi nhận và tiếp nhận dữ liệu; vẫn cần quy tắc logistics riêng để kết luận hiệu lực bàn giao.
