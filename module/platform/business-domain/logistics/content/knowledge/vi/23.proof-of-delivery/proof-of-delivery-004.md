# Vai trò và giới hạn của vị trí định vị trong chứng minh giao hàng

> **Trọng tâm bài học:** Phân tích vị trí như một tín hiệu hỗ trợ về địa điểm và thời gian của một lần giao, không phải bằng chứng độc lập rằng đã bàn giao đúng kiện cho đúng người. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái trên đúng phạm vi kiện có căn cứ được chấp nhận; tách kết quả giao nhận, mức đầy đủ của bằng chứng và đối soát COD, đồng thời giữ nguyên dữ liệu gốc khi xử lý ngoại lệ.

## Mục tiêu học tập

- Xác định vị trí đang hỗ trợ khẳng định nào và không hỗ trợ khẳng định nào.
- Gắn dữ liệu vị trí đúng với kiện hàng và lần giao, không suy từ một điểm thành kết quả của cả đơn.
- Xây dựng quy tắc kiểm tra vị trí có xét sai số, độ mới, điểm nhận thực tế và tình trạng kết nối.
- Phân biệt kết quả giao nhận, mức đủ của bằng chứng và kết quả đối soát COD.
- Viết tiêu chí nghiệm thu cho giao một phần, quét trùng, cập nhật sai thứ tự, mất kết nối và lệch tiền thu hộ.

## 1. Vị trí giúp trả lời câu hỏi nào?

Một điểm định vị gần địa chỉ nhận có thể cho biết thiết bị giao hàng đã được ghi nhận ở gần nơi dự kiến giao. Nó không tự chứng minh rằng một kiện cụ thể đã được bàn giao cho đúng người, đủ số lượng, đúng tình trạng và đã thu đúng số tiền.

Đây là khác biệt quan trọng khi phân tích **bằng chứng giao nhận** trong logistics. Nếu hệ thống đồng nhất “ở gần địa chỉ” với “đã giao hàng”, một lần ghé cổng tòa nhà, một lần giao không thành công hoặc một lần giao một phần có thể bị ghi thành giao thành công toàn bộ. Hậu quả không chỉ nằm ở màn hình theo dõi: kho có thể ngừng tìm kiện còn tồn, bộ phận chăm sóc khách hàng có thể trả lời sai, và đối soát thu hộ có thể bị đóng khi tiền chưa khớp.

Trong bài này, **bằng chứng giao hàng** hay **POD** được hiểu là tập thông tin được thu thập và gắn với một nghiệp vụ bàn giao cụ thể: kiện nào, lần giao nào, giao cho ai theo vai trò được chấp nhận, vào thời điểm nào, kết quả ra sao và có căn cứ gì hỗ trợ. Điểm định vị là một thành phần của tập thông tin ấy, không phải tên gọi khác của toàn bộ POD.

Các ngưỡng thời gian, khoảng cách và số tiền trong ví dụ là **giả định phục vụ học tập**, không phải chuẩn dùng chung cho mọi mạng lưới giao nhận. Hàng hóa trong các tình huống là hàng thông thường. Việc thu thập, sử dụng và cho xem bằng chứng đều phải nằm trong phạm vi được phép của quy trình vận hành.

## 2. Gắn vị trí đúng đối tượng nghiệp vụ

### 2.1. Bốn đối tượng không được đánh đồng

| Đối tượng | Ý nghĩa trong bài toán giao hàng | Vị trí có thể gắn với đối tượng thế nào? |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại của khách, có thể gồm nhiều mặt hàng | Địa chỉ nhận dự kiến là thông tin của yêu cầu; không phải bằng chứng đã giao từng kiện |
| Kiện hàng | Đơn vị vật lý được đóng gói, có mã để nhận diện và theo dõi | Một sự kiện quét có vị trí chỉ liên quan các kiện được liệt kê rõ trong sự kiện đó |
| Vận đơn | Hồ sơ vận chuyển theo cách tổ chức của đơn vị vận hành | Có thể tập hợp kết quả nhiều kiện; không nên kết luận toàn bộ chỉ từ vị trí của một kiện |
| Lần giao | Một lần thực hiện giao đối với phạm vi kiện xác định | Là ngữ cảnh chính để xét vị trí có đủ mới, đúng địa điểm và phù hợp diễn biến hay không |

Một đơn có thể được chia thành nhiều kiện. Một vận đơn trong mô hình của doanh nghiệp có thể quản lý một hoặc nhiều kiện. Một kiện có thể trải qua nhiều lần giao. Quan hệ cụ thể cần được xác nhận khi phân tích hệ thống, không suy đoán rằng chúng luôn là quan hệ một-một.

Ví dụ, vận đơn `VD-07` chứa `K-01` và `K-02`. Nhân viên đứng trước địa chỉ nhận và quét `K-01`. Nếu hệ thống tự áp dụng vị trí và trạng thái “đã giao” cho cả `VD-07`, `K-02` sẽ bị mất dấu nghiệp vụ dù có thể vẫn nằm trên xe.

**Quy tắc cần giữ:** vị trí thuộc một lần ghi nhận; kết quả giao thuộc phạm vi kiện được xác nhận bàn giao. Việc tổng hợp lên vận đơn và đơn hàng phải theo quy tắc riêng về độ đầy đủ.

### 2.2. Ba loại địa điểm khác nhau

Cần tách ít nhất ba khái niệm:

1. **Địa điểm nhận dự kiến:** địa chỉ khách cung cấp hoặc địa điểm đã được chấp thuận trên hồ sơ giao.
2. **Điểm tham chiếu để kiểm tra:** tọa độ dùng để so khoảng cách, có thể đại diện cho cổng, quầy tiếp nhận hoặc vị trí do hệ thống xác định từ địa chỉ.
3. **Vị trí thiết bị ghi nhận:** điểm đo được tại một thời điểm, đi kèm thông tin chất lượng nếu có.

Sai khác giữa chúng không tự động là sai phạm. Tọa độ của một khu công nghiệp có thể nằm ở cổng chính, còn nơi được phép bàn giao là kho nhận phía sau. Địa chỉ căn hộ có thể được định vị tại tâm tòa nhà, trong khi hàng được giao ở sảnh theo quy trình đã thống nhất.

Ngược lại, “cùng một tòa nhà” cũng không chứng minh “đúng người nhận”. Hai người khác nhau có thể nhận tại cùng sảnh; nhiều kiện của nhiều vận đơn có thể được giao trong cùng một điểm dừng. Dữ liệu vị trí không thay thế được việc nhận diện đúng kiện và vai trò người nhận.

### 2.3. Không chuyển vị trí giữa các lần giao

Một lần giao hôm trước và một lần giao hôm sau là hai ngữ cảnh khác nhau, kể cả cùng địa chỉ và cùng nhân viên. Vị trí của lần trước không được dùng như vị trí mới của lần sau chỉ để hồ sơ đủ trường.

Nếu không có vị trí mới, hệ thống phải thể hiện đúng là thiếu dữ liệu hoặc đang chờ bổ sung theo quy trình. Có thể giữ liên kết để tra cứu lịch sử, nhưng không biến lịch sử thành một lần đo mới. Tương tự, vị trí tại kho xuất không chứng minh điểm giao, và vị trí lúc nhận tuyến không chứng minh nơi xảy ra bàn giao cuối cùng.

## 3. Giá trị chứng minh của vị trí và các giới hạn

### 3.1. Dùng một ma trận khẳng định thay vì một nhãn “POD hợp lệ” mơ hồ

| Khẳng định cần xem xét | Vị trí có ích đến đâu? | Căn cứ cần kết hợp |
|---|---|---|
| Thiết bị ở gần điểm nhận vào thời điểm liên quan | Hỗ trợ trực tiếp nếu dữ liệu đủ mới, có chất lượng và gắn đúng sự kiện | Thời điểm đo, độ chính xác được báo, điểm tham chiếu, nguồn dữ liệu |
| Nhân viên đã đến khu vực giao | Hỗ trợ, nhưng vẫn là quan sát từ thiết bị | Phiên làm việc, phân công tuyến, nhật ký dừng và các sự kiện liên quan |
| Đã đưa đúng kiện ra bàn giao | Không đủ nếu đứng một mình | Mã kiện, sự kiện quét, nội dung xác nhận bàn giao |
| Đúng người hoặc đúng vai trò được phép đã nhận | Không xác nhận được chỉ bằng khoảng cách | Xác nhận người nhận, vai trò nhận thay và căn cứ được quy trình chấp nhận |
| Đã giao đủ các kiện của vận đơn | Không xác nhận được | Danh sách kiện, kết quả riêng từng kiện, quy tắc tổng hợp |
| Hàng được nhận trong tình trạng nhất định | Không xác nhận được | Ghi nhận tình trạng, lý do từ chối, bằng chứng được phép thu thập |
| Đã thu đủ tiền COD | Không xác nhận được | Số tiền phải thu được chốt, số thực thu và bảng kê thu hộ |
| Tiền đã được nộp và đối soát xong | Không liên quan trực tiếp | Bàn giao tiền, chứng từ nộp, kết quả đối soát |

Ma trận này giúp tránh một thiết kế nguy hiểm: chỉ có một cờ `pod_valid` nhưng không ai biết cờ ấy có nghĩa là gần địa chỉ, đủ bằng chứng bàn giao hay đủ điều kiện thanh toán.

### 3.2. Vị trí phù hợp là một tín hiệu hỗ trợ, không phải toàn bộ sự thật

Một điểm gần địa chỉ có thể làm hồ sơ nhất quán hơn. Tuy nhiên, nó không xác định được thiết bị ở tầng nào, trước hay sau cánh cửa, có mang theo kiện nào hoặc người đứng cạnh có quyền nhận hay không. Trong một điểm dừng có nhiều người nhận, cùng tọa độ có thể đi cùng nhiều kết quả giao khác nhau.

Vì vậy, quy tắc “nằm trong vùng cho phép thì tự động giao thành công” đã bỏ qua nghiệp vụ bàn giao. Nếu doanh nghiệp dùng vùng cho phép để giảm thao tác, nó chỉ nên bỏ qua một bước kiểm tra địa điểm đã được xác định rõ; không bỏ qua xác nhận kiện và kết quả bàn giao bắt buộc.

### 3.3. Vị trí không phù hợp là lý do kiểm tra, chưa phải kết luận gian lận

Có thể tồn tại các nguyên nhân vận hành khác nhau:

- Địa chỉ được chuyển thành tọa độ ở sai cổng hoặc sai khu nhà.
- Điểm nhận được thay đổi hợp lệ nhưng hồ sơ tham chiếu chưa cập nhật.
- Thiết bị ghi nhận dữ liệu kém trong một khu vực kín.
- Nhân viên thao tác sau khi rời điểm nhận, làm thời điểm vị trí không còn trùng với thời điểm bàn giao.
- Dữ liệu vị trí là lần đo cũ được hiển thị lại mà không chỉ rõ độ mới.
- Bằng chứng hoặc liên kết sự kiện có sai sót cần xác minh.

Những khả năng này cần đi vào danh sách kiểm tra. Không được dùng chúng làm lý do tự động hợp thức hóa mọi sai lệch. Cách xử lý đúng là giữ nguyên dữ liệu quan sát được, xác minh những căn cứ liên quan và ghi quyết định có người chịu trách nhiệm.

Nếu phát hiện dấu hiệu dữ liệu không nhất quán, hồ sơ nên được đánh dấu để rà soát theo quyền hạn. Không cần và không nên thiết kế hướng dẫn vượt kiểm tra vị trí, tạo dữ liệu thay thế hoặc chỉnh sửa bằng chứng cho khớp một kết quả mong muốn.

## 4. Đọc vị trí trong ngữ cảnh thời gian, chất lượng và điểm nhận

### 4.1. Tách các mốc thời gian

| Mốc thời gian | Câu hỏi mà mốc đó trả lời | Rủi ro nếu dùng nhầm |
|---|---|---|
| Thời điểm lấy vị trí | Thiết bị ghi nhận điểm này khi nào? | Dùng điểm cũ để hỗ trợ một lần giao mới |
| Thời điểm nghiệp vụ được ghi nhận | Nhân viên khai báo/quét sự kiện giao nhận khi nào? | Coi thời điểm khai báo muộn là thời điểm bàn giao chắc chắn |
| Thời điểm máy chủ nhận sự kiện | Hệ thống tiếp nhận dữ liệu khi nào? | Coi đồng bộ trễ là nhân viên đến trễ hoặc sắp lại sai diễn biến |
| Thời điểm kiểm tra hoặc phê duyệt | Ai đã kết luận hồ sơ đủ căn cứ, vào lúc nào? | Ghi đè lịch sử bằng thời điểm duyệt và mất diễn biến ban đầu |

Thời điểm nghiệp vụ có thể là ghi nhận của ứng dụng, không phải một phép đo độc lập xác nhận chính xác khoảnh khắc kiện đổi người giữ. Nếu đồng hồ thiết bị hoặc nguồn thời gian có vấn đề, phải nêu rõ độ tin cậy và trạng thái cần kiểm tra, không tính độ mới một cách máy móc từ các mốc không thể so sánh.

Cụm từ “vị trí lúc giao” trong yêu cầu phải được làm rõ. Nó là vị trí được đo khi bấm nút, khi quét kiện, khi chụp ảnh hay một điểm gần nhất trong khoảng thời gian được phép? Nếu không xác định, hai hệ thống cùng hiển thị “vị trí lúc giao” có thể đang dùng hai quy tắc khác nhau.

### 4.2. Độ chính xác và độ mới là hai trục độc lập

**Độ chính xác được báo** mô tả mức chất lượng của một lần đo theo nguồn cung cấp. Nó không phải lời bảo đảm tuyệt đối rằng vị trí thực nằm trong một đường tròn cố định. Cách diễn giải cụ thể phụ thuộc nguồn dữ liệu; giao diện không được biến một ước lượng thành điều chắc chắn.

**Độ mới** là mức gần nhau về thời gian giữa lần đo và sự kiện cần chứng minh, khi các mốc có thể so sánh đáng tin cậy.

- Một điểm được báo rất chính xác nhưng lấy trước khi đến địa chỉ vẫn có thể không phù hợp với lần bàn giao.
- Một điểm vừa được lấy nhưng có độ bất định lớn có thể không giúp phân biệt đúng khu nhận.
- Có cả hai thông tin vẫn chưa thay thế được xác nhận bàn giao.

Khi thiếu thông tin chất lượng, nên phân loại là “chưa đủ dữ liệu để đánh giá chất lượng”, không giả định rằng điểm đó chính xác cao.

### 4.3. Khoảng cách đến điểm tham chiếu không phải khoảng cách đến người nhận

Ví dụ, một chính sách giả định đặt vùng kiểm tra cách điểm tham chiếu không quá `100 m`. Ba hồ sơ cùng có điểm đo mới có thể được đọc như sau:

| Hồ sơ | Khoảng cách từ điểm đo đến điểm tham chiếu | Độ chính xác được báo | Cách đọc phục vụ vận hành |
|---|---:|---:|---|
| A | 35 m | 15 m | Có tín hiệu phù hợp về khu vực, nếu điểm tham chiếu đúng; vẫn phải kiểm tra nội dung bàn giao |
| B | 85 m | 60 m | Gần ranh giới và mức bất định lớn; không nên kết luận chỉ từ điểm trung tâm |
| C | 190 m | 15 m | Có chênh lệch cần xác minh; chưa đủ để kết luận giao sai hoặc dữ liệu gian dối |

Không nên áp dụng `100 m` này vào mọi nơi. Một điểm nhận trong nhà phố, cổng khu công nghiệp và bãi nhận hàng lớn tạo ra những nhu cầu khác nhau. Ngưỡng là một quyết định vận hành cần được thống nhất, có phiên bản và đánh giá bằng dữ liệu thực tế được phép sử dụng.

Nếu bản đồ hiển thị đường tròn chất lượng hoặc vùng chấp nhận, chú giải phải nói rõ từng lớp là gì. Không dùng cùng màu hoặc cùng tên khiến người xử lý hiểu rằng “vùng sai số” chính là “khu vực doanh nghiệp cho phép giao”.

### 4.4. Phiên bản điểm tham chiếu cũng là một phần của căn cứ

Giả sử hồ sơ được kiểm tra hôm qua với điểm tham chiếu ở cổng A. Hôm nay, bộ phận vận hành sửa điểm sang cổng B. Nếu báo cáo hôm qua âm thầm tính lại và đổi từ “ngoài vùng” thành “trong vùng”, người đối soát sẽ không biết quyết định ban đầu dựa vào dữ liệu nào.

Yêu cầu nghiệp vụ nên cho phép truy ra:

- Địa chỉ và điểm tham chiếu áp dụng cho lần giao đó.
- Nguồn hoặc người xác nhận thay đổi địa điểm trong phạm vi được phép.
- Phiên bản chính sách kiểm tra đã áp dụng.
- Kết quả đánh giá ban đầu và kết quả đánh giá lại, nếu có.

Sửa một điểm tham chiếu có thể là sửa dữ liệu hợp lệ. Nhưng việc sửa không được xóa dấu vết của căn cứ đã dùng trước đó, và không tự thay đổi phạm vi kiện thực sự được bàn giao.

## 5. Biến nhận định thành quy tắc vận hành

### 5.1. Tách ba kết quả trước khi thiết kế chuyển trạng thái

Một mô hình dễ kiểm soát nên tách:

1. **Kết quả giao nhận:** kiện đã giao, bị từ chối, chưa giao hoặc kết quả khác được doanh nghiệp định nghĩa.
2. **Tình trạng bằng chứng:** đủ theo chính sách, thiếu, có bất thường hoặc đang chờ xác minh.
3. **Tình trạng tiền thu hộ:** không áp dụng, chờ xác nhận, khớp hoặc đang chênh lệch.

Đây là cách phân tách khái niệm; không bắt buộc phải dùng đúng những nhãn trạng thái này trong mọi phần mềm. Doanh nghiệp vẫn cần định nghĩa nhãn và điều kiện chuyển phù hợp quy trình.

Một kiện có thể đã được bàn giao thực tế nhưng hồ sơ đang thiếu bằng chứng. Khi đó, có thể cần giữ kết quả bàn giao dưới dạng khai báo chờ xác minh hoặc một trạng thái riêng. Không được sửa sự thật thành “chưa hề giao” chỉ để làm sạch dữ liệu, cũng không được công nhận hoàn tất mọi nghiệp vụ chỉ vì nhân viên đã khai báo giao.

Ngược lại, một hồ sơ có vị trí đẹp và đủ ảnh nhưng người nhận từ chối kiện thì kết quả vẫn là không bàn giao. Mức đầy đủ của trường dữ liệu không quyết định thay kết quả vận hành.

### 5.2. Một trình tự đánh giá phù hợp

```mermaid
flowchart TD
    A["Xác định vận đơn, danh sách kiện và lần giao"] --> B["Đọc kết quả bàn giao và bằng chứng liên quan"]
    B --> C{"Có vị trí gắn đúng sự kiện?"}
    C -->|Có| D["Kiểm tra độ mới, chất lượng và điểm tham chiếu"]
    D --> E["Phân loại tín hiệu vị trí và xét bộ bằng chứng"]
    C -->|Không| F["Ghi thiếu hoặc sai liên kết; mở xử lý ngoại lệ"]
    E -->|Chưa đủ hoặc có chênh lệch| F
    F --> G["Người có thẩm quyền xác minh và ghi quyết định"]
    E -->|Đủ theo chính sách| H["Ghi kết quả và mức bằng chứng riêng từng kiện"]
    G --> H
    H --> I["Tổng hợp vận đơn theo các kiện đã được chấp nhận"]
    I --> J["Đối chiếu COD độc lập theo phạm vi giao đã chốt"]
```

Không nên đưa khoảng cách lên trước bước nhận diện đối tượng rồi dùng nó để suy ra kiện nào đã giao. Việc nhân viên ở đúng điểm dừng là điều kiện ngữ cảnh, không phải quan hệ bàn giao giữa kiện và người nhận.

### 5.3. Bảng quyết định mẫu

| Tình huống | Xử lý vị trí | Xử lý kết quả giao và bằng chứng |
|---|---|---|
| Điểm mới, chất lượng phù hợp, ở khu vực tham chiếu; có đủ xác nhận bàn giao theo chính sách | Ghi nhận tín hiệu hỗ trợ | Xét công nhận bàn giao cho đúng danh sách kiện, không lan sang kiện khác |
| Điểm phù hợp nhưng không có xác nhận người nhận cần thiết | Không dùng khoảng cách để bù thông tin thiếu | Giữ hồ sơ chưa đủ căn cứ theo quy trình; yêu cầu xác minh có thẩm quyền |
| Thiếu vị trí vì thao tác mất kết nối hoặc chưa lấy được điểm | Ghi rõ thiếu và nguyên nhân được khai báo, không tạo điểm giả | Áp dụng nhánh ngoại lệ đã được phê duyệt; nếu chính sách bắt buộc có vị trí thì chưa được tự công nhận đủ bằng chứng |
| Điểm đo cũ so với lần giao hiện tại | Đánh dấu không đủ mới | Không dùng điểm cũ như lần đo hiện tại; xem căn cứ khác và nhánh xử lý thiếu dữ liệu |
| Điểm ở ngoài vùng nhưng có bàn giao tại quầy nhận thay đã được cho phép | Kiểm tra điểm nhận và sự cho phép, không tự nới vùng | Người có thẩm quyền kết luận ngoại lệ, ghi lý do và căn cứ |
| Điểm trong vùng, người nhận từ chối kiện | Vị trí có thể hỗ trợ việc đã đến | Ghi thất bại/từ chối cho kiện đó, không ghi đã giao |
| Đã bàn giao một phần các kiện | Giữ vị trí của lần giao và liên kết từng sự kiện | Chỉ kiện thực giao được ghi đã giao; vận đơn phản ánh phần còn lại |
| Tiền thu hộ lệch dù điểm đo phù hợp | Không kết luận về tiền từ vị trí | Mở hoặc giữ chênh lệch COD theo bảng kê, không tự đóng đối soát |

Nhánh ngoại lệ phải nêu ai được quyết định, căn cứ thay thế nào được chấp nhận, việc nào còn bị giữ và thời điểm cần xử lý tiếp. “Cho qua nếu nhân viên giải thích” không đủ để trở thành quy tắc có thể nghiệm thu.

### 5.4. Ai chịu trách nhiệm ở từng bước?

- **Nhân viên giao nhận:** ghi đúng phạm vi kiện và kết quả; nêu lý do khi không lấy được vị trí hoặc khi có sai lệch; không chỉnh dữ liệu để trông như đủ điều kiện.
- **Điều phối hoặc giám sát giao nhận:** kiểm tra ngoại lệ, xác minh điểm nhận và cách xử lý các kiện chưa giao theo thẩm quyền.
- **Bộ phận đối soát:** kiểm tra số phải thu, số đã thu, số bàn giao tiền và chênh lệch; không lấy tình trạng bản đồ làm chứng từ tiền.
- **Người quản lý quy trình:** chốt tiêu chuẩn đủ bằng chứng, danh mục ngoại lệ, quyền xem và quyền duyệt; kiểm soát các thay đổi chính sách.
- **Người phân tích nghiệp vụ:** làm rõ các định nghĩa và điều kiện chuyển trạng thái, mô tả dữ liệu cần giữ để có thể giải thích một quyết định sau này.

Các vai trò trên có thể được gộp trong doanh nghiệp nhỏ, nhưng thẩm quyền và trách nhiệm vẫn cần rõ. Người nộp hồ sơ không nên có quyền âm thầm xóa dấu hiệu bất thường của chính hồ sơ đó.

## 6. Sản phẩm mẫu: giao một phần và đối soát không khớp

### 6.1. Dữ kiện

Đây là tình huống giả định độc lập, không dùng dữ liệu khách hàng thật.

- Đơn hàng `DH-07` có hai kiện `K-01`, `K-02`, cùng thuộc vận đơn `VD-07`.
- Lần giao `LG-01` được phân công cho cả hai kiện.
- Theo phương án giao một phần **đã được chấp thuận trước**, số COD phải thu khi giao `K-01` là `600.000 đồng`, khi giao `K-02` là `400.000 đồng`. Tổng nếu giao cả hai là `1.000.000 đồng`. Trong tình huống này không có khoản phí khác cần thu.
- Điểm nhận dự kiến là quầy tiếp nhận tại sảnh; người nhận tại quầy có vai trò nhận thay đã được chấp thuận cho lần giao.
- Một lần đo lúc `10:04` cách điểm tham chiếu `35 m`, độ chính xác được báo `18 m`.
- Lúc `10:05`, người nhận nhận `K-01`, từ chối `K-02` do bao bì móp. Hồ sơ có xác nhận bàn giao `K-01` và ghi nhận từ chối `K-02` theo quy trình.
- Nhân viên ghi số thực thu là `600.000 đồng`.
- Thiết bị mất kết nối. Sự kiện bàn giao `K-01` được máy chủ nhận lúc `10:22`; sự kiện đến điểm giao có thời điểm phát sinh `10:03` lại đến máy chủ lúc `10:25`.
- Sự kiện bàn giao `K-01` được gửi lại một lần với cùng mã sự kiện.
- Bảng kê thu hộ sau đó ghi `620.000 đồng` cho lần giao này.

Quy trình giả định cho phép lưu các sự kiện tại thiết bị trong lúc mất mạng rồi đồng bộ. Chất lượng thời gian của các sự kiện trong tình huống đã được xác minh là đủ dùng để dựng diễn biến. Đây không phải giả định mặc định cho mọi hồ sơ ngoại tuyến.

### 6.2. Diễn biến phải được hiểu thế nào?

| Quan sát | Điều có thể kết luận | Điều không được suy ra |
|---|---|---|
| Điểm đo mới, gần quầy nhận | Hỗ trợ sự phù hợp về địa điểm cho lần giao này theo chính sách giả định | Cả hai kiện đều đã giao |
| Có xác nhận nhận `K-01` | Căn cứ bàn giao phải được xét cho `K-01` | `K-02` cũng được nhận vì chung vận đơn |
| `K-02` bị từ chối | Kiện chưa đổi sang người nhận theo kết quả đã ghi; cần theo dõi nơi giữ tiếp theo | Được xem là đã trả về kho ngay khi bấm từ chối |
| Sự kiện đến điểm được máy chủ nhận sau | Cần dựng diễn biến từ các sự kiện đã xác minh, không chỉ thứ tự nhận | Nhân viên đến sau khi giao hoặc trạng thái phải lùi lại “đã đến” |
| Cùng sự kiện bàn giao được gửi lại | Đây là bản gửi lặp, không tạo thêm lần giao hay khoản thu | Có hai lần bàn giao `K-01` |
| Bảng kê ghi `620.000 đồng` | Có chênh lệch `20.000 đồng` so với số thực thu đã ghi và số phải thu của phần giao | Vị trí phù hợp đủ để kết luận bảng kê đúng |

### 6.3. Kết quả vận hành phù hợp

1. `K-01` được xét là đã giao theo bộ căn cứ được yêu cầu; vị trí chỉ hỗ trợ phần địa điểm.
2. `K-02` giữ kết quả từ chối/chưa giao theo bộ trạng thái của doanh nghiệp. Sau đó phải có sự kiện riêng cho việc giao lại, đưa về điểm lưu giữ hoặc hoàn về. Không suy ra một chặng bàn giao tiếp theo khi chưa xảy ra.
3. `VD-07` phản ánh giao một phần hoặc trạng thái tổng hợp tương đương, không đóng toàn bộ như giao đủ.
4. Sự kiện đến điểm bổ sung lịch sử nhưng không làm mất kết quả bàn giao đã được chấp nhận của `K-01`.
5. Bản gửi lặp không làm tăng số kiện giao, số lần giao hoặc số tiền thu.
6. Đối soát COD ghi nhận chênh lệch `20.000 đồng` và chuyển người có thẩm quyền xác minh. Không tự sửa `600.000` thành `620.000`, không phân bổ phần chênh lệch sang `K-02`.
7. Nếu cần sửa số tiền sau xác minh, phải giữ số cũ, lý do, người xử lý và liên kết chứng từ phù hợp. Thay đổi số tiền không được kéo theo thay đổi vị trí hay kết quả bàn giao không liên quan.

Việc chia COD theo kiện ở đây là dữ kiện đã được chấp thuận. Trong thực tế, không được tự chia tổng COD theo số kiện, trọng lượng hay tỷ lệ giá trị nếu hợp đồng và quy trình chưa quy định. Với doanh nghiệp không cho giao một phần, cùng tình huống phải đi vào nhánh ngoại lệ khác; vị trí gần địa chỉ không tạo quyền giao một phần.

### 6.4. Phiếu kết luận đầu-cuối để bàn giao cho vận hành

Phiếu dưới đây là sản phẩm đầu ra của việc phân tích `LG-01`, không phải bằng chứng bổ sung được tạo thay cho dữ liệu quan sát. Giả định chính sách của ví dụ chấp nhận chất lượng, độ mới và xác nhận người nhận đã nêu ở mục 6.1.

| Thành phần quyết định | Kết luận ghi trên phiếu | Căn cứ và tác động tiếp theo |
|---|---|---|
| Phạm vi | `DH-07` / `VD-07` / `LG-01`: `K-01`, `K-02` | Không mở rộng sang vận đơn hoặc lần giao khác |
| Địa điểm | Tín hiệu hỗ trợ: điểm `10:04`, cách tham chiếu `35 m`, độ chính xác được báo `18 m` | Giữ điểm, thời điểm đo và phiên bản tham chiếu; không coi vị trí là xác nhận người nhận |
| `K-01` | Đã giao; bộ bằng chứng được chấp nhận theo chính sách giả định | Xác nhận bàn giao tại `10:05` và vai trò nhận thay được phép; ghi nhận thực thu `600.000 đồng` một lần |
| `K-02` | Từ chối/chưa giao do bao bì móp; chưa có bàn giao tiếp theo | Ghi nhận từ chối; điều phối phải theo dõi người đang giữ kiện và chặng xử lý tiếp, chưa tự ghi đã hoàn kho |
| `VD-07` và `DH-07` | Giao một phần, còn `K-02` chưa hoàn tất | Tổng hợp từ kết quả hai kiện, không đóng giao đủ |
| Nhật ký | Một sự kiện bàn giao được áp dụng; bản gửi lại không phát sinh tác động mới | Sự kiện đến điểm `10:03` nhận lúc `10:25` chỉ bổ sung lịch sử; giữ mốc tiếp nhận `10:22` của bàn giao |
| Tiền thu hộ | Phải thu phần giao `600.000`; thực thu khai báo `600.000`; bảng kê `620.000`; bảng kê cao hơn `20.000 đồng` | Bộ phận đối soát giữ ngoại lệ mở để xác minh chứng từ; không coi phần chênh là tiền thu của `K-02` |
| Điểm kết thúc | Đã xử lý kết quả lần giao, chưa đóng mọi nghiệp vụ | Điều phối xử lý `K-02`; đối soát xử lý tiền. Mỗi nhánh chỉ đóng khi có quyết định hoặc chứng từ hợp lệ của chính nhánh đó |

Ba tiêu chí Given–When–Then có thể dùng để nghiệm thu phiếu:

- **SP-01:** Cho trước `VD-07` có hai kiện và chỉ `K-01` được nhận hợp lệ; khi duyệt `LG-01`; thì `K-01` được ghi đã giao, `K-02` còn từ chối/chưa giao và tổng hợp chỉ là giao một phần.
- **SP-02:** Cho trước tác động bàn giao đã được áp dụng; khi bản gửi lại nguyên trạng và sự kiện đến điểm cũ đến muộn; thì số kiện giao vẫn là một, tiền thực thu ghi nhận vẫn là `600.000 đồng`, lịch sử được bổ sung nhưng kết quả không lùi.
- **SP-03:** Cho trước bảng kê `620.000 đồng` khác số phải thu và thực thu phần giao `600.000 đồng`; khi rà soát COD; thì mở chênh lệch `20.000 đồng`, giao bộ phận đối soát, không sửa số tiền hay vị trí chỉ để hồ sơ khớp.

### 6.5. Lý do chọn thiết kế và nhánh ngoại lệ

1. **Kết luận theo kiện trước khi tổng hợp:** `K-02` vẫn nằm trong phạm vi theo dõi dù dùng chung vận đơn và điểm dừng với `K-01`. Cách này ngăn kho ngừng tìm một kiện chưa giao.
2. **Tách ba trục giao nhận, bằng chứng, tiền:** POD đủ cho `K-01` không che được bảng kê lệch. Mỗi bộ phận nhìn thấy đúng việc còn chờ mình, không bị một cờ “hoàn tất” đóng nhầm công việc.
3. **Giữ mã sự kiện và các mốc gốc:** bản gửi lại không nhân đôi tiền, còn sự kiện cũ đến muộn không hạ trạng thái. Có thể giải thích lại quyết định mà không dùng thứ tự tiếp nhận làm sự thật vận hành.
4. **Giữ dữ liệu gốc và phân quyền ngoại lệ:** nếu điểm `10:04` không đáp ứng chính sách thực tế, kết luận “bằng chứng được chấp nhận” ở phiếu phải chuyển thành “chờ xác minh”, không tự sửa điểm. Giám sát có thẩm quyền xét căn cứ thay thế được phép, lưu lý do và phiên bản chính sách; kết quả khai báo và ngoại lệ COD vẫn được giữ riêng. Đây là nhánh biên của cùng sản phẩm, không phải cách vượt kiểm tra vị trí.

## 7. Nhật ký và dữ liệu tối thiểu để giải thích được quyết định

### 7.1. Dữ liệu cần thiết theo mục đích

Mục tiêu không phải thu càng nhiều càng tốt. Mục tiêu là giữ đủ căn cứ để trả lời nghiệp vụ trong phạm vi được phép.

| Nhóm thông tin | Nội dung cần làm rõ trong yêu cầu | Giá trị khi điều tra sai lệch |
|---|---|---|
| Liên kết đối tượng | Mã sự kiện, lần giao, vận đơn, danh sách mã kiện | Ngăn áp nhầm POD từ kiện hoặc lần giao khác |
| Kết quả | Kết quả riêng từng kiện, lý do từ chối hoặc chưa giao | Phân biệt có đến với có bàn giao |
| Vị trí | Điểm đo, thời điểm đo, chất lượng/độ chính xác được báo, nguồn và tình trạng thiếu nếu có | Biết dữ liệu có phù hợp ngữ cảnh không |
| Điểm tham chiếu | Điểm nhận áp dụng và phiên bản liên quan | Giải thích khoảng cách được tính dựa trên đâu |
| Thời gian | Thời điểm sự kiện, tiếp nhận, đồng bộ; dấu hiệu thời gian không đáng tin nếu có | Xử lý ngoại tuyến và cập nhật sai thứ tự |
| Bằng chứng liên quan | Tham chiếu tới xác nhận bàn giao, ghi nhận người nhận theo vai trò, ảnh hoặc chứng từ được phép | Ghép địa điểm với nội dung bàn giao mà không sao chép tràn lan dữ liệu |
| Tính truy vết | Người/phiên nộp, quyết định kiểm tra, người duyệt, phiên bản chính sách | Biết ai đã kết luận và dựa vào quy tắc nào |
| COD | Số phải thu được chốt cho phạm vi giao, số thực thu, liên kết bảng kê và chênh lệch | Tách việc giao hàng khỏi việc thu và bàn giao tiền |

Không phải màn hình nào cũng cần hiển thị tất cả dữ liệu. Ví dụ, bộ phận chăm sóc khách hàng có thể chỉ cần biết “đã ghi nhận tại khu vực giao, hồ sơ đang xác minh”, trong khi người xử lý khiếu nại được phân quyền mới xem chi tiết có liên quan.

### 7.2. Nhật ký quét mã không thay thế bằng chứng bàn giao

Một lần quét mã thường xác định kiện được thao tác và gắn nó vào ngữ cảnh vận hành. Muốn dùng làm căn cứ giao, phải biết đó là thao tác gì: quét lên xe, quét đến điểm hay quét xác nhận bàn giao. Ba thao tác cùng đọc một mã nhưng mang ý nghĩa khác nhau.

Sự kiện quét nên thể hiện rõ:

- Đối tượng được quét và loại nghiệp vụ.
- Lần giao hoặc chặng vận hành liên quan.
- Kết quả áp dụng cho kiện đó.
- Vị trí gắn với chính sự kiện hay được tham chiếu từ điểm dừng nào, kèm thời gian và giới hạn sử dụng.

Nếu nhiều kiện được xác nhận trong một thao tác tập hợp, danh sách kiện phải rõ ràng và quy trình phải cho phép thao tác ấy. Không dùng việc cùng tọa độ để tự suy ra danh sách kiện đã bàn giao.

### 7.3. Gửi lặp và sự kiện khác nhau nhưng giống nội dung

Cần phân biệt hai trường hợp:

- **Cùng mã sự kiện được gửi lại:** xử lý như bản gửi lặp của cùng nghiệp vụ; không áp dụng tác động lần thứ hai. Trạng thái và số tiền không được tăng lặp.
- **Hai mã sự kiện khác nhau cùng khai báo giao một kiện trong cùng lần giao:** không thể chỉ dựa vào khoảng cách hoặc giờ gần nhau để mặc nhiên coi là bản gửi lặp. Cần kiểm tra xung đột, phiên sửa hoặc quan hệ thay thế theo quy trình.

Nếu cùng mã sự kiện nhưng nội dung thay đổi, chẳng hạn lần đầu ghi `600.000 đồng` còn lần gửi sau ghi `620.000 đồng`, đó không còn là bản gửi lại nguyên trạng. Phải ghi nhận xung đột hoặc phiên điều chỉnh có kiểm soát; không ghi đè âm thầm bằng bản đến sau.

### 7.4. Ngoại tuyến không đồng nghĩa không có định vị

Mất kết nối truyền dữ liệu và không lấy được vị trí là hai tình trạng khác nhau. Thiết bị có thể đã lưu một điểm trong lúc chưa đồng bộ được, hoặc có mạng nhưng chưa có dữ liệu vị trí đủ dùng. Biểu mẫu nên ghi riêng từng tình trạng, tránh một lý do chung “lỗi mạng” che hết mọi nguyên nhân.

Khi dữ liệu được gửi lên muộn:

- Giữ thời điểm đo và thời điểm nghiệp vụ ban đầu cùng thời điểm tiếp nhận.
- Đánh giá độ mới của điểm theo sự kiện cần chứng minh, không theo giờ máy chủ nhận.
- Không thay điểm cũ bằng vị trí hiện tại của thiết bị để lấp chỗ trống trong sự kiện cũ.
- Kiểm tra xung đột với kết quả đã được chấp nhận trước đó.
- Bổ sung lịch sử mà không hạ trạng thái theo kiểu “bản đến cuối cùng luôn thắng”.

Không phải mọi sự kiện có thời điểm cũ hơn đều bị bỏ qua. Một xác nhận bàn giao đến muộn có thể là căn cứ còn thiếu để hoàn thiện hồ sơ. Việc có được áp dụng hay không phải dựa trên loại sự kiện, tính hợp lệ, quan hệ với lần giao và thẩm quyền xử lý xung đột.

## 8. Bảo vệ dữ liệu và xử lý ngoại lệ có trách nhiệm

### 8.1. Thu đúng mục đích của bằng chứng giao hàng

Vị trí giao hàng có thể làm lộ thông tin về nơi ở, nơi làm việc và hoạt động của người nhận hoặc nhân viên. Vì vậy, yêu cầu nghiệp vụ phải xác định rõ mục đích, thời điểm thu, phạm vi xem và thời hạn giữ theo chính sách đã được phê duyệt.

Để chứng minh một lần giao, việc ghi một vị trí tại sự kiện có thể phù hợp hơn việc lưu toàn bộ hành trình. Nếu một bài toán điều phối thực sự cần theo dõi hành trình, đó là mục đích riêng cần được xác định và cho phép riêng, không tự mở rộng từ yêu cầu POD.

Các nguyên tắc vận hành cần đưa vào thiết kế:

- Chỉ lấy dữ liệu mà quy trình được phép thu; không dùng theo dõi bí mật để bù cho hồ sơ thiếu.
- Không mặc định yêu cầu giấy tờ tùy thân, ảnh khuôn mặt, nội thất nhà hoặc thông tin người xung quanh khi chúng không cần thiết và chưa được phép.
- Tách quyền xem bản đồ chi tiết với quyền xem trạng thái giao tổng quát.
- Khi chia sẻ hồ sơ khiếu nại, chỉ chia sẻ phạm vi cần thiết cho đúng người được phép xem; không gửi toàn bộ hành trình hoặc bằng chứng của người nhận khác.
- Quy định cách hạn chế, xóa hoặc lưu giữ dữ liệu khi hết mục đích hoặc khi có nhu cầu xử lý khiếu nại đã được phê duyệt. Không tự đặt một thời hạn chung cho mọi loại hồ sơ.
- Giữ dấu vết truy cập và quyết định điều chỉnh ở mức cần thiết để giải trình.

### 8.2. Sửa dữ liệu không được biến thành sửa bằng chứng

Cần phân biệt:

- Sửa một địa chỉ gõ sai cho **lần giao sắp tới**.
- Ghi bổ sung giải thích rằng điểm nhận thực tế của **lần giao đã xảy ra** là quầy nhận khác.
- Điều chỉnh kết quả nghiệp vụ sau khi có xác minh.
- Thay thế điểm đo gốc để nó nằm trong vùng mong muốn.

Ba việc đầu có thể là quy trình hợp lệ khi được phân quyền và lưu dấu vết. Việc cuối làm mất giá trị của căn cứ gốc và không được coi là cách hoàn thiện POD.

Nếu phải loại một điểm khỏi đánh giá vì xác nhận được dữ liệu lỗi, cần giữ bản ghi gốc theo chính sách, đánh dấu lý do không sử dụng và chỉ rõ căn cứ thay thế. Không được trình bày điểm do người xử lý nhập sau như một lần đo tự động ban đầu.

### 8.3. Hồ sơ ngoại lệ phải kết thúc bằng một quyết định cụ thể

Một hồ sơ tốt không chỉ có nhãn “ngoài vùng”. Nó cần cho người có thẩm quyền biết:

1. Chênh lệch nào đang tồn tại: địa điểm, độ mới, chất lượng hay liên kết sai đối tượng?
2. Kiện nào và lần giao nào bị ảnh hưởng?
3. Những căn cứ nào đã có và căn cứ nào còn thiếu?
4. Việc nào đang bị giữ: công nhận đủ bằng chứng, đóng vận đơn, thanh toán hay đối soát COD?
5. Ai xử lý tiếp, trong thời hạn nội bộ nào và kết quả nào sẽ kết thúc ngoại lệ?

Quyết định có thể là chấp nhận căn cứ thay thế theo chính sách, yêu cầu xác minh thêm hoặc bác hồ sơ và mở xử lý sai lệch. Dù kết quả nào, cần giữ được mối liên hệ từ quan sát ban đầu đến kết luận cuối cùng.

## 9. Tiêu chí nghiệm thu mẫu

Các tiêu chí dưới đây kiểm tra ý nghĩa nghiệp vụ, không áp đặt công nghệ triển khai hay một bộ tên trạng thái duy nhất.

| Mã | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| VT-01 | Một lần giao có điểm mới, phù hợp khu vực nhưng chưa có xác nhận bàn giao bắt buộc | Hệ thống không tự đánh dấu đủ bằng chứng chỉ vì khoảng cách đạt; chỉ rõ phần đang thiếu |
| VT-02 | Hai kiện cùng vận đơn, chỉ một kiện có xác nhận nhận hợp lệ | Chỉ kiện đó được công nhận giao; vận đơn không hiển thị giao đủ |
| VT-03 | Người nhận từ chối kiện dù điểm đo nằm trong vùng | Ghi kết quả từ chối/chưa giao; không bị quy tắc vị trí ghi đè thành đã giao |
| VT-04 | Điểm đo thuộc lần giao trước được tham chiếu trong lần giao mới | Hệ thống phát hiện không đủ điều kiện dùng như vị trí hiện tại; không đổi thời điểm điểm đo thành giờ mới |
| VT-05 | Điểm nằm gần ranh giới, chất lượng không đạt chính sách | Hiển thị chưa đủ căn cứ đánh giá hoặc yêu cầu xác minh; không khẳng định chắc chắn trong vùng từ điểm trung tâm |
| VT-06 | Thiếu thông tin chất lượng vị trí | Không gán mặc định là chất lượng cao; kết quả đánh giá nêu được phần thiếu |
| VT-07 | Thiết bị lưu sự kiện ngoại tuyến và gửi muộn | Giữ các mốc gốc cùng thời điểm tiếp nhận; đánh giá vị trí theo sự kiện; không thay bằng vị trí lúc đồng bộ |
| VT-08 | Cùng mã sự kiện bàn giao được gửi lại nguyên trạng | Không tăng số lần giao, số kiện giao hoặc số tiền thu; trạng thái đã có được giữ đúng |
| VT-09 | Cùng mã sự kiện gửi lại nhưng khác số tiền hoặc phạm vi kiện | Ghi nhận xung đột/điều chỉnh theo quy trình, không âm thầm thay bản trước |
| VT-10 | Sự kiện “đến điểm” phát sinh trước nhưng được nhận sau một bàn giao đã chấp nhận | Bổ sung lịch sử phù hợp; không đưa kiện đã giao trở lại trạng thái chỉ mới đến điểm |
| VT-11 | Một xác nhận bàn giao hợp lệ đến muộn, hồ sơ trước đó còn thiếu | Có thể được xét bổ sung theo quy tắc; không bị loại chỉ vì thời điểm tiếp nhận muộn |
| VT-12 | Điểm tham chiếu được sửa sau khi đã đánh giá một hồ sơ | Tra được dữ liệu và kết quả cũ; đánh giá lại có phiên bản, không biến thành một điểm đo khác |
| VT-13 | Điểm ngoài vùng, có yêu cầu chấp nhận ngoại lệ | Chỉ người được phân quyền quyết định; lưu căn cứ, lý do và việc được giải phóng khỏi trạng thái chờ |
| VT-14 | Hồ sơ giao phù hợp nhưng bảng kê COD khác số thực thu | Giữ chênh lệch tiền để xử lý; không tự công nhận đối soát khớp dựa vào POD |
| VT-15 | Người dùng không có quyền xem vị trí chi tiết mở hồ sơ | Chỉ được thấy thông tin phù hợp vai trò; không lộ tọa độ, ảnh hoặc liên kết chi tiết ngoài quyền |
| VT-16 | Nhân viên không lấy được vị trí nhưng quy trình có nhánh ngoại lệ được phép | Có thể nộp hồ sơ thiếu dữ liệu theo nhánh đó, với trạng thái và bước xử lý rõ; không tự sinh vị trí thay thế |

Một tiêu chí chỉ nói “hiển thị thông báo khi GPS sai” chưa đủ. Cần chỉ ra “sai” là thiếu, cũ, chất lượng kém hay khác vùng; thông báo ảnh hưởng kiện nào; hành động tiếp theo là gì và quyền quyết định thuộc ai.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Trong vùng là tự đóng “đã giao đủ” cho cả vận đơn | Nhầm tín hiệu địa điểm với bàn giao; kiện chưa giao biến mất khỏi danh sách cần xử lý | Sai: vị trí `K-01` đóng cả `VD-07`. Đúng: xét xác nhận từng kiện rồi tổng hợp; `K-02` bị từ chối khiến vận đơn chỉ giao một phần |
| Điểm mới nhưng thiếu thông tin chất lượng vẫn được coi chính xác cao | Biểu mẫu coi thiếu dữ liệu là đạt; người duyệt không thấy mức bất định gần ranh giới | Tách “không có độ chính xác được báo” khỏi “đạt chất lượng”; yêu cầu xác minh theo nhánh thiếu dữ liệu, không tự điền một giá trị thuận lợi |
| Dùng tọa độ lúc đồng bộ thay điểm của lần bàn giao ngoại tuyến | Nhầm giờ tiếp nhận với giờ nghiệp vụ; bằng chứng thể hiện nơi nhân viên đứng sau đó chứ không phải lúc giao | Giữ thời điểm đo, sự kiện, tiếp nhận riêng; điểm thiếu hoặc cũ được đánh dấu và chuyển giám sát, không lấy điểm mới lấp vào sự kiện cũ |
| Áp dụng lại bản gửi lặp hoặc để sự kiện “đến điểm” cũ hạ trạng thái | Dùng mỗi yêu cầu nhận được như một nghiệp vụ mới hoặc cho bản đến cuối thắng; số kiện/tiền tăng lặp, diễn biến bị đảo | Bản cùng mã và nguyên nội dung chỉ có tác động một lần; bản cùng mã khác nội dung mở xung đột. Sự kiện đến muộn được xét theo loại, thời gian gốc và kết quả đã chấp nhận |
| POD đủ nên tự đóng chênh lệch COD hoặc dồn chênh sang kiện chưa giao | Dùng một cờ hoàn tất cho cả giao hàng và tiền; báo cáo công nợ có thể sai dù bản đồ phù hợp | Giữ riêng phải thu, thực thu và bảng kê; chênh `20.000 đồng` trong ví dụ được giao đối soát, không dùng tọa độ hay phân bổ tự đặt để làm khớp |
| Sửa điểm đo cho gần cổng mới hoặc gửi toàn bộ hành trình cho người hỏi khiếu nại | Không phân biệt dữ liệu tham chiếu, dữ liệu quan sát và quyền xem; mất khả năng giải trình, lộ thông tin không cần thiết | Chỉ sửa tham chiếu có phiên bản và lưu đánh giá lại; giữ quan sát gốc. Người xử lý chỉ nhận phần bằng chứng của kiện/lần giao được phân quyền, không nhận hành trình không liên quan |

## Bài thực hành

Bốn bài dưới đây là bốn tình huống độc lập, không cộng dồn dữ kiện. Ngưỡng đều là giả định đã được vận hành phê duyệt trong từng bài; chỉ sử dụng bằng chứng được phép thu.

1. **Phân loại một hồ sơ đơn giản.** `VD-11` có một kiện `K-11`, lần giao `LG-11`, không có COD. Nhân viên khai báo bàn giao lúc `11:01:00`; điểm đo lúc `11:00:00` cách điểm nhận đúng `25 m`, độ chính xác được báo `12 m`. Chính sách chấp nhận tuổi điểm không quá `60 giây`, độ chính xác được báo không quá `30 m`, khoảng cách không quá `100 m`; các mốc thời gian tin cậy. Xác nhận người nhận là bắt buộc nhưng đang thiếu.

   **Đầu ra:** Tính tuổi điểm, phân loại tín hiệu vị trí và ghi riêng ba kết quả giao nhận, bằng chứng, COD; nêu việc còn thiếu trước khi công nhận giao hoàn tất.

2. **Đánh giá điểm cũ trong hồ sơ ngoại tuyến.** `K-12` thuộc `VD-12`, được khai báo bàn giao hợp lệ cho người nhận được phép trong `LG-12` lúc `09:08`. Điểm duy nhất đo lúc `09:00`, cách đúng điểm tham chiếu `40 m`, độ chính xác được báo `20 m`; các mốc tin cậy. Máy chủ nhận hồ sơ lúc `09:40`. Chính sách yêu cầu tuổi điểm không quá `120 giây`, độ chính xác được báo không quá `30 m`, khoảng cách không quá `100 m`. Có nhánh giám sát duyệt căn cứ thay thế được phép khi thiếu điểm phù hợp, nhưng hồ sơ chưa có quyết định duyệt. Không có COD.

   **Đầu ra:** Tính tuổi điểm tại sự kiện và thời gian đồng bộ trễ; kết luận trục nào chưa đạt, việc gì được giữ nguyên, ai xử lý tiếp và vì sao không được thay bằng tọa độ tại `09:40`.

3. **Dựng kết quả từ nhật ký, POD và bảng kê.** `DH-13` có `VD-13`, hai kiện `K-13A`, `K-13B`; `LG-13` cho phép giao một phần, COD đã chốt lần lượt `300.000` và `200.000 đồng`, không có phí khác. Sự kiện `EV-13` phát sinh `14:05`, ghi `K-13A` được nhận, `K-13B` bị từ chối, thực thu `300.000 đồng`; POD và vị trí đều đã được xác minh phù hợp. Máy chủ nhận `EV-13` lúc `14:25`, nhận lại nguyên trạng cùng mã lúc `14:26`. Sự kiện đến điểm lúc `14:03` được nhận lúc `14:28`; thời gian gốc tin cậy. Bảng kê ghi `310.000 đồng` cho `LG-13`.

   **Đầu ra:** Lập bảng kết quả từng kiện và vận đơn; nêu tác động được áp dụng bao nhiêu lần, cách xử lý sự kiện đến điểm nhận muộn, chênh lệch COD và người chịu trách nhiệm tiếp theo.

4. **Thiết kế kiểm soát thay đổi điểm nhận và quyền xem.** `K-14` thuộc `VD-14`, lần giao `LG-14` ghi bàn giao tại quầy kho đã được cho phép bằng hồ sơ trước khi giao. POD nhận hàng theo vai trò hợp lệ đã có, không có COD. Điểm đo mới `20 giây`, độ chính xác được báo `10 m`; cách tham chiếu cũ `REF-1` tại cổng chính `180 m`, cách quầy kho `15 m`. Chính sách `v1` dùng `REF-1`, vùng `100 m`, tuổi điểm tối đa `120 giây`, độ chính xác được báo tối đa `30 m`; giám sát được duyệt ngoại lệ địa điểm nếu có hồ sơ cho phép. Ngày hôm sau quản trị mới cập nhật quầy kho thành `REF-2` ở phiên bản `v2`; không có hiệu lực hồi tố tự động. Một tài khoản chăm sóc khách hàng chỉ được xem kết quả tổng quát, không có quyền xem tọa độ hay ảnh.

   **Đầu ra:** Viết bảng quyết định ít nhất ba dòng và ba tiêu chí Given–When–Then, phủ đánh giá gốc, xét lại có thẩm quyền và quyền xem. Chỉ rõ dữ liệu được giữ, quyết định được bổ sung, điều không được tự thay đổi.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** Tuổi điểm là `60 giây`, đạt ngưỡng bao gồm biên; khoảng cách `25 m` và độ chính xác được báo `12 m` cũng đạt chính sách. Vị trí vì thế là tín hiệu hỗ trợ địa điểm, không phải kết luận giao xong. Giao nhận giữ **khai báo bàn giao/chờ xác minh** thay vì công nhận hoàn tất; bằng chứng **thiếu xác nhận người nhận bắt buộc**; COD **không áp dụng**. Cần bổ sung hoặc xác minh xác nhận được chấp nhận theo quy trình, vì không thể suy ra người nhận từ tọa độ.

2. **Bài 2:** Tuổi điểm tại sự kiện là `8 phút = 480 giây`, vượt `120 giây`; đồng bộ sau sự kiện `32 phút`, là một độ trễ khác. Khoảng cách và chất lượng đạt nhưng độ mới không đạt, nên bộ bằng chứng **chờ giám sát xác minh/duyệt ngoại lệ**, không tự đủ. Giữ khai báo bàn giao và xác nhận người nhận, điểm `09:00`, giờ nghiệp vụ `09:08`, giờ tiếp nhận `09:40`; COD không áp dụng. Giám sát xét căn cứ thay thế được chính sách cho phép và ghi quyết định. Tọa độ lấy tại `09:40` không chứng minh địa điểm bàn giao `09:08`, nên không được dùng để giả làm điểm đo khi giao.

3. **Bài 3:** Kết quả đúng được ghi theo phạm vi sau:

   | Đối tượng | Kết quả | Việc tiếp theo |
   |---|---|---|
   | `K-13A` | Đã giao, POD phù hợp; phải thu/thực thu ghi nhận `300.000 đồng` | Không ghi lần giao hoặc khoản thu thứ hai khi gửi lại |
   | `K-13B` | Từ chối/chưa giao; không ghi đã thu `200.000 đồng` | Điều phối xác định người giữ và phương án xử lý; chưa coi là đã nhập kho hoàn |
   | `VD-13`, `DH-13` | Giao một phần, một kiện đã giao | Chưa đóng giao đủ |
   | `LG-13` về tiền | Bảng kê cao hơn thực thu và phải thu phần giao `310.000 - 300.000 = 10.000 đồng` | Đối soát xác minh bảng kê và chứng từ, giữ chênh lệch mở |

   `EV-13` chỉ áp dụng tác động một lần, nên số kiện giao là một và thực thu ghi nhận vẫn `300.000 đồng`. Sự kiện đến điểm `14:03` bổ sung lịch sử trước bàn giao `14:05`, không hạ `K-13A` về “đã đến”. Lý do là bản gửi lại và giờ tiếp nhận không tạo thêm nghiệp vụ bàn giao; điểm phù hợp cũng không xác nhận đúng số tiền bảng kê.

4. **Bài 4:** Bảng quyết định có thể gồm ba dòng sau:

   | Điều kiện | Quyết định | Dữ liệu và phạm vi giữ lại |
   |---|---|---|
   | Đánh giá gốc theo `v1`, khoảng cách `180 m` tới `REF-1` | Ghi chênh lệch địa điểm, chờ xét ngoại lệ; độ mới và chất lượng đạt | Giữ điểm đo gốc, `REF-1`, `v1` và kết quả gốc; không tự kết luận giao sai |
   | Giám sát xác minh hồ sơ cho phép quầy kho và đủ căn cứ theo nhánh ngoại lệ `v1` | Có thể chấp nhận ngoại lệ cho `K-14`/`LG-14`, lưu người duyệt và lý do; không tự quyết chỉ vì đã có `v2` | Thêm quyết định liên kết hồ sơ cho phép. Nếu tính lại theo `REF-2` ra `15 m`, lưu riêng là đánh giá lại theo `v2`, không ghi đè đánh giá gốc |
   | Tài khoản chỉ có quyền xem kết quả tổng quát mở hồ sơ | Chỉ hiển thị trạng thái và thông tin ngoại lệ tổng quát phù hợp quyền | Không trả tọa độ, ảnh hoặc liên kết chi tiết có thể mở ngoài quyền |

   - **GWT-1:** Cho trước đánh giá `v1` ngoài vùng còn lưu; khi cập nhật `REF-2`/`v2`; thì kết quả cũ và điểm đo không đổi, đánh giá lại nếu có là bản riêng. Điều này giữ được căn cứ của quyết định ban đầu.
   - **GWT-2:** Cho trước POD hợp lệ và hồ sơ cho phép quầy kho trước khi giao; khi giám sát được phân quyền chấp nhận ngoại lệ theo `v1`; thì bổ sung quyết định có người duyệt, lý do, căn cứ và phạm vi `K-14`/`LG-14`. Chỉ thay kết luận bằng chứng được phép, không tạo điểm đo mới hay tự áp dụng cho lần giao khác.
   - **GWT-3:** Cho trước tài khoản chăm sóc khách hàng không có quyền chi tiết; khi mở hồ sơ; thì chỉ thấy kết quả tổng quát, không lấy được tọa độ hoặc ảnh qua liên kết. Vì mục đích trả lời trạng thái không mặc nhiên cho quyền xem toàn bộ POD.

</details>

## Câu hỏi tự kiểm tra

Dùng tình huống `DH-07` ở mục 6 để tự kiểm tra nhanh; không dùng dữ kiện của bốn bài thực hành độc lập ở trên.

1. Vị trí lúc `10:04` hỗ trợ khẳng định nào trong hồ sơ `LG-01`? Nó không chứng minh được ít nhất ba việc gì?
2. Hệ thống cần giữ kết quả riêng của `K-01`, `K-02` và `VD-07` như thế nào?
3. Khi sự kiện đến điểm tới máy chủ lúc `10:25`, có được thay trạng thái của `K-01` thành “đã đến điểm” không? Vì sao?
4. Tác động nào của sự kiện bàn giao phải được bảo vệ khỏi việc áp dụng lặp?
5. Số tiền chênh lệch là bao nhiêu? Có được dùng vị trí phù hợp để đóng chênh lệch không?
6. Nếu ngày mai giao lại `K-02`, dữ liệu vị trí hôm nay được dùng với vai trò nào?
7. Nếu chỉ điểm tham chiếu trên bản đồ được xác nhận là sai cổng, có được sửa điểm đo gốc để hồ sơ nằm trong vùng không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Điểm đo hỗ trợ việc thiết bị ở gần khu vực nhận vào thời gian liên quan, khi chất lượng và độ mới đáp ứng chính sách. Nó không tự chứng minh đúng kiện đã giao, đúng người đã nhận, đủ hai kiện, đúng tình trạng hoặc đã thu đủ tiền.
2. `K-01` có kết quả giao theo xác nhận hợp lệ; `K-02` có kết quả từ chối/chưa giao và vẫn cần theo dõi trách nhiệm giữ hàng. `VD-07` phản ánh giao một phần, chưa giao đủ toàn bộ.
3. Không. Sự kiện đến điểm là diễn biến trước đó đến muộn; giờ tiếp nhận không biến nó thành diễn biến mới nhất. Lịch sử được bổ sung nhưng không được ghi đè kết quả bàn giao đã được chấp nhận.
4. Số lần bàn giao, số kiện đã giao, trạng thái tổng hợp, ghi nhận tiền và các tác động phát sinh liên quan không được nhân đôi vì cùng sự kiện được gửi lại.
5. `620.000 - 600.000 = 20.000 đồng`. Vị trí không giải thích được khoản chênh lệch; hồ sơ phải tiếp tục được đối soát và xác minh theo chứng từ tiền.
6. Điểm hôm nay là thông tin lịch sử của `LG-01`, không phải vị trí của lần giao mới. Lần giao lại cần căn cứ của chính nó hoặc nhánh xử lý thiếu dữ liệu được phép.
7. Không. Có thể điều chỉnh điểm tham chiếu có kiểm soát và đánh giá lại theo phiên bản, nhưng phải giữ nguyên bản chất và nguồn của điểm đo gốc.

</details>

## Checklist nghiệm thu

- [ ] Mỗi điểm được liên kết đúng mã sự kiện, lần giao và danh sách kiện; không lan POD sang kiện khác chỉ vì chung vận đơn.
- [ ] Kiểm tra trong vùng nhưng thiếu xác nhận người nhận vẫn trả về thiếu bằng chứng, không tự công nhận giao hoàn tất.
- [ ] Tuổi điểm được tính từ thời điểm đo đến sự kiện với nguồn thời gian đủ tin cậy; có ca kiểm tra đúng bằng ngưỡng và vượt ngưỡng.
- [ ] Thiếu chất lượng, điểm cũ hoặc điểm gần ranh giới được phân loại rõ; giao diện không trình bày độ bất định như một bảo đảm tuyệt đối.
- [ ] Giao một phần giữ riêng kiện đã nhận, kiện từ chối, trách nhiệm giữ kiện còn lại và trạng thái tổng hợp chưa giao đủ.
- [ ] Bản gửi lại cùng mã/nguyên nội dung không tăng số kiện, số lần giao hoặc tiền; cùng mã khác nội dung tạo xung đột thay vì ghi đè.
- [ ] Sự kiện đến điểm cũ nhận muộn chỉ bổ sung lịch sử; bàn giao hợp lệ đến muộn vẫn được xét theo quy trình, không loại theo giờ tiếp nhận đơn thuần.
- [ ] Hồ sơ ngoại tuyến giữ thời điểm đo, sự kiện và tiếp nhận riêng; không thay vị trí của sự kiện cũ bằng vị trí lúc đồng bộ.
- [ ] Bảng kê COD khác số phải thu hoặc thực thu vẫn giữ chênh lệch mở, ghi rõ người đối soát; vị trí đạt không tự đóng tiền.
- [ ] Thay tham chiếu hoặc xét ngoại lệ giữ dữ liệu/đánh giá gốc, phiên bản chính sách, căn cứ, người quyết định và phạm vi được giải quyết.
- [ ] Tài khoản không có quyền chi tiết không xem được tọa độ, ảnh hoặc đường dẫn bằng chứng; dữ liệu thu và thời hạn giữ có mục đích được phê duyệt.

## Kết luận

Vị trí định vị có giá trị khi được dùng đúng câu hỏi: **dữ liệu có hỗ trợ việc thiết bị ở khu vực phù hợp trong thời gian liên quan đến lần giao này không?** Nó không thay lời xác nhận bàn giao, không nhận diện thay mã kiện và không phải bằng chứng thu tiền.

Một quy trình tốt nối được vị trí với nhật ký quét mã, phạm vi kiện, người nhận theo vai trò được chấp nhận, kết quả giao và bảng kê COD. Nó cũng cho phép nói trung thực “chưa đủ căn cứ” khi dữ liệu thiếu hoặc mâu thuẫn. Nhờ vậy, việc chuyển trạng thái phản ánh đúng vận hành, ngoại lệ được giao đúng người xử lý và bằng chứng vẫn có thể giải thích khi phát sinh khiếu nại.

## Tài liệu tham khảo

- [W3C — Geolocation](https://www.w3.org/TR/geolocation/): Tra cứu ý nghĩa thời điểm đo, tọa độ, thông tin độ chính xác và các lưu ý về quyền riêng tư khi ứng dụng dùng vị trí; không dùng đặc tả này để tự đặt chuẩn giao hàng thành công.
- [GPS.gov — Thông tin chính thức về GPS](https://www.gps.gov/): Tra cứu chủ đề GPS Accuracy về giới hạn độ chính xác và ảnh hưởng của điều kiện môi trường; dùng để giải thích vì sao điểm thiết bị không phải xác nhận chắc chắn về nơi bàn giao.
- [GS1 — EPCIS](https://www.gs1.org/standards/epcis): Tra cứu mô hình sự kiện truy xuất hàng hóa, thời điểm, địa điểm và ngữ cảnh nghiệp vụ; dùng khi xác định liên kết nhật ký quét với kiện và lần giao, không thay thế chính sách chấp nhận POD của doanh nghiệp.
