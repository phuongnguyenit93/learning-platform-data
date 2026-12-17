# Khóa liên kết người bệnh, lượt khám, chỉ định và kết quả giữa các hệ thống

> **Trọng tâm bài học:** Xác nhận một chuỗi liên thông cần tách khóa có phạm vi, quan hệ tương ứng giữa nguồn, quan hệ cha–con và phiên bản. **Nguyên tắc cốt lõi:** Chỉ dùng quyết định hành chính đã được phê duyệt trong đúng phạm vi; không suy rằng gộp hồ sơ sẽ tự xác nhận lịch hẹn, lượt, chỉ định hoặc kết quả bên dưới.

## Mục tiêu học tập

- Phân biệt năm loại đối tượng hành chính và bốn vai trò của khóa, liên kết, quan hệ cha–con, tham chiếu phiên bản.
- Lập bảng đối chiếu có nguồn, loại, nhãn niêm phong, trạng thái và quyết định xác nhận cho từng cặp cùng loại.
- Kiểm chứng chuỗi cha–con, nhận diện liên kết chờ phụ thuộc hoặc tranh chấp mà không tự suy thêm quan hệ.
- Đối chiếu phiên bản hiện hành với lịch sử và kiểm tra việc nhận lặp không làm đổi số đối tượng hoặc điểm giả lập của từng bên.
- Tính độ phủ với mẫu số công bố rõ ràng và xác định giới hạn quyền của vai trò xử lý liên kết.

## 1. Phạm vi của bài

Trong chương **Liên thông dữ liệu**, bài này tập trung vào một câu hỏi nghiệp vụ: khi các hệ thống dùng những mã riêng, dựa vào đâu để xác nhận chúng đang nói về cùng một đối tượng và giữ đúng quan hệ giữa các đối tượng?

Phạm vi là chất lượng liên kết hành chính của module BUSINESS_DOMAIN_HEALTHCARE. Bài không lặp lại kỹ thuật BA nền tảng đã có ở BUSINESS_ANALYSIS. Người học cần phân biệt được hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả; mô tả được trách nhiệm xác nhận liên kết; đồng thời giữ được dấu vết khi có hồ sơ trùng, lịch hẹn trùng, hủy dịch vụ hoặc điều chỉnh phiên bản.

> **Ranh giới dữ liệu:** Mọi tham chiếu trong bài là nhãn giả lập, bất khả diễn giải, được xem như niêm phong. Ký hiệu `⟦p7d⟧` không chứa thông tin về một người, không truy tìm được và không đại diện cho bất kỳ bản ghi thật nào. Chỉ thảo luận loại đối tượng, quan hệ, trạng thái, phiên bản và quyết định hành chính. Không có dữ liệu cá nhân, sinh trắc học, nội dung kết quả, dữ liệu y khoa, thủ thuật, mẫu vật, tác nhân gây bệnh, thông điệp tích hợp thật hay địa chỉ kết nối. Các điểm trong ví dụ không quy đổi, không thanh toán và không dùng để suy ra quyền lợi hoặc nghĩa vụ tài chính thực tế.

Sau bài học, người học có thể lập một bảng quan hệ để chỉ ra: đối tượng nào đang được liên kết, nguồn nào cấp mã, ai xác nhận, liên kết còn hiệu lực hay không và phiên bản nào từng được sử dụng. Mọi quy tắc bên dưới là **hợp đồng nghiệp vụ giả lập của bài học**, không phải chính sách chung bắt buộc cho mọi cơ sở y tế.

## 2. Tách đối tượng trước khi nối mã

Một sai sót thường gặp là dùng một mã thuận tiện làm mã đại diện cho cả chuỗi công việc. Khi đó, sửa quan hệ ở một nơi có thể khiến nơi khác hiểu nhầm rằng nhiều sự kiện độc lập là một.

| Đối tượng | Ý nghĩa hành chính trong bài | Điều không được suy ra chỉ từ mã |
|---|---|---|
| Hồ sơ người bệnh | Đối tượng hồ sơ được quản trị như một đơn vị riêng tại một nguồn | Hai hồ sơ có cùng chuỗi ký tự là của cùng một người |
| Lịch hẹn | Bản ghi kế hoạch đặt chỗ, trước khi xác nhận việc tiếp nhận | Có lịch hẹn đồng nghĩa đã phát sinh lượt khám |
| Lượt khám | Đơn vị theo dõi một lần tiếp nhận theo hợp đồng nghiệp vụ | Các lượt của cùng hồ sơ là cùng một lượt |
| Chỉ định | Đối tượng yêu cầu công việc; bài chỉ dùng lớp vỏ hành chính niêm phong | Cùng lượt thì mọi chỉ định có thể gộp thành một |
| Kết quả | Đối tượng đầu ra được quản trị bằng tham chiếu và phiên bản; không mở nội dung | Mã kết quả xác định được ngay phiên bản đang có hiệu lực |

Ví dụ, hai lượt thuộc cùng một hồ sơ vẫn là hai lượt độc lập. Hai chỉ định cùng nằm trong một lượt vẫn giữ hai tham chiếu riêng. Một kết quả đã được điều chỉnh vẫn cần truy lại phiên bản trước đó khi đối chiếu lịch sử phát hành.

Lịch hẹn được tách khỏi chuỗi chính để không dùng việc có lịch làm bằng chứng thay thế cho việc có lượt. Trong mô hình giả lập này, một lịch hẹn được xác nhận liên quan tối đa một lượt; một lượt có thể không xuất phát từ lịch hẹn. Nếu phạm vi khác cho phép quan hệ khác, người phân tích phải ghi rõ thay vì mặc nhiên sao chép quy tắc của bài.

## 3. Một chuỗi ký tự chưa đủ làm khóa liên thông

### 3.1. Danh tính phải có phạm vi

Ở mức nghiệp vụ, tham chiếu có nghĩa khi đi cùng ba thành phần:

**Nguồn cấp mã + loại đối tượng + nhãn niêm phong.**

Đây là cách đọc một bảng đặc tả, không phải cấu trúc thông điệp hay hướng dẫn triển khai hệ thống. Hai ô có cùng nhãn nhưng khác nguồn hoặc khác loại chưa đủ bằng chứng để xác nhận đồng nhất.

| Nguồn | Loại đối tượng | Nhãn giả lập | Kết luận được phép |
|---|---|---|---|
| A | Hồ sơ | `⟦p7d⟧` | Một hồ sơ tại A |
| B | Hồ sơ | `⟦p7d⟧` | Một hồ sơ tại B; chưa biết có tương ứng với hồ sơ tại A không |
| A | Lượt khám | `⟦p7d⟧` | Một lượt tại A; không phải hồ sơ ở dòng đầu |

Bảng chỉ minh họa tính có phạm vi. Không dùng tên, ngày sinh, địa chỉ, số điện thoại, giấy tờ hoặc thuộc tính sinh học để suy ra liên kết trong bài. Không tạo khóa bằng cách ghép, băm hay biến đổi những dữ liệu đó.

### 3.2. Phân biệt bốn vai trò

| Khái niệm | Câu hỏi nó trả lời | Quy tắc của bài |
|---|---|---|
| Khóa đối tượng tại nguồn | Đây là đối tượng nào trong phạm vi nguồn? | Giữ ổn định; không tái cấp cho đối tượng khác |
| Liên kết tương ứng giữa nguồn | Hai tham chiếu có cùng đại diện một đối tượng nghiệp vụ không? | Có trạng thái, bằng chứng hành chính và phê duyệt riêng |
| Quan hệ cha–con | Đối tượng này thuộc hoặc liên quan tới đối tượng nào? | Xác nhận bằng quan hệ được cấp thẩm quyền công nhận, không suy từ phần giống nhau của mã |
| Tham chiếu phiên bản | Trạng thái đã được ghi nhận nào của đối tượng đang được nói đến? | Giữ được đường nối về phiên bản trước và quyết định thay thế |

Khóa dùng trong một nguồn có thể ổn định trong khi trạng thái liên kết thay đổi. Ngược lại, một quan hệ tương ứng đúng không cho phép sửa khóa nguồn của hai hệ thống thành cùng một chuỗi.

### 3.3. Không bắt buộc có một mã chung duy nhất

Một mô hình liên thông có thể dùng mã chung hoặc bảng đối chiếu. Bài chọn **bảng đối chiếu**, để nhìn rõ nguồn gốc của từng tham chiếu. Không giả định rằng một nguồn nắm toàn bộ quyền quyết định cho mọi loại đối tượng.

Nếu bổ sung mã chung trong một thiết kế khác, cần tách mã chung khỏi mã nguồn, có đơn vị chịu trách nhiệm cấp và có quy tắc lưu lịch sử. Việc có mã chung không tự giải quyết được liên kết sai, sai loại, sai lượt hoặc sai phiên bản.

## 4. Hai lớp quan hệ phải kiểm tra độc lập

### 4.1. Lớp tương ứng giữa các hệ thống

Một hàng đối chiếu mô tả hai tham chiếu cùng loại đã được xác nhận là tương ứng. Hàng này không có nghĩa là hai bản ghi đã bị xóa hoặc nhập vật lý vào nhau.

Các thông tin tối thiểu ở mức nghiệp vụ:

- Tham chiếu có phạm vi ở hai phía và loại quan hệ được đề nghị.
- Trạng thái liên kết, phạm vi hiệu lực và số phiên bản của quyết định liên kết.
- Nhãn niêm phong của quyết định xác nhận, lý do được phân loại và vai trò phê duyệt.
- Nguồn chịu trách nhiệm trả lời tranh chấp.
- Quan hệ thay thế hoặc thu hồi nếu quyết định trước không còn được dùng.

Một hàng đối chiếu đang chờ xác nhận không được trình bày cho hệ thống nhận như một liên kết đã được chấp nhận.

### 4.2. Lớp quan hệ nghiệp vụ bên trong chuỗi

Mô hình học tập sử dụng các ràng buộc sau:

| Quan hệ | Ràng buộc trong phạm vi bài | Ngoại lệ cần đưa ra quyết định riêng |
|---|---|---|
| Hồ sơ → lượt khám | Một hồ sơ có thể có nhiều lượt; mỗi lượt đang hiệu lực được gắn một hồ sơ hành chính đã xác nhận | Chuyển gắn hồ sơ do sửa nhầm phải có quyết định và lịch sử |
| Lượt khám → chỉ định | Một lượt có thể có nhiều chỉ định; một chỉ định trong bài thuộc một lượt | Không tự chia sẻ chỉ định cho lượt khác |
| Chỉ định → kết quả | Một chỉ định có thể chưa có kết quả hoặc có nhiều đối tượng kết quả riêng | Đầu ra tổng hợp nhiều chỉ định nằm ngoài ví dụ; không ép vào quan hệ một–một |
| Kết quả → phiên bản | Một kết quả có một hoặc nhiều phiên bản; tối đa một phiên bản được đánh dấu hiện hành trong phạm vi phát hành đã định nghĩa | Tranh chấp phiên bản làm dừng việc chọn bản hiện hành tự động |

Một kết quả có nhiều phiên bản không làm tăng số đối tượng kết quả logic. Một chỉ định bị hủy cũng không biến thành chưa từng tồn tại. Những khác biệt này quyết định cách đếm, truy vết và đối chiếu.

```mermaid
flowchart LR
    HA["Hồ sơ tại A"] --> VA["Lượt tại A"]
    VA --> OA["Chỉ định tại A"]
    OA --> RA["Kết quả tại A"]
    HB["Hồ sơ tại B"] --> VB["Lượt tại B"]
    VB --> OB["Chỉ định tại B"]
    OB --> RB["Kết quả tại B"]
    HA -. "tương ứng đã xác nhận" .-> HB
    VA -. "tương ứng đã xác nhận" .-> VB
    OA -. "tương ứng đã xác nhận" .-> OB
    RA -. "tương ứng đã xác nhận" .-> RB
    RB --> R1["Phiên bản trước"]
    RB --> R2["Phiên bản hiện hành"]
```

Các mũi tên ngang liền là quan hệ nghiệp vụ. Các mũi tên chấm là quan hệ tương ứng. Không đi tắt từ việc hai hồ sơ tương ứng sang kết luận mọi lượt, chỉ định hoặc kết quả bên dưới cũng tương ứng.

## 5. Vòng đời một quyết định liên kết

Để tránh nhầm giữa “đã có hàng trong bảng” và “được phép sử dụng”, bài quy định các trạng thái sau:

| Trạng thái | Ý nghĩa | Cách sử dụng trong đối chiếu |
|---|---|---|
| Đề nghị | Có yêu cầu xác nhận nhưng chưa được chấp thuận | Chỉ nằm trong danh sách xử lý hành chính |
| Đã xác nhận | Đủ quyết định và thẩm quyền theo hợp đồng giả lập | Được dùng trong đúng phạm vi đã xác nhận |
| Tạm dừng | Có nghi vấn, đang chờ giải quyết | Không dùng để mở rộng liên kết sang đối tượng khác |
| Bị bác bỏ | Đề nghị được kết luận không đúng | Giữ lịch sử; không coi là liên kết hiện hành |
| Được thay thế | Có quyết định mới thay thế quyết định cũ | Dùng quyết định mới cho hiện tại, quyết định cũ cho truy vết lịch sử phù hợp |

Không xóa lịch sử rồi tạo lại một hàng trông như chưa từng có tranh chấp. Chuyển từ “tạm dừng” trở lại “đã xác nhận” cần một quyết định mới có người chịu trách nhiệm; việc một bản tin đến lại không có giá trị thay thế quyết định đó.

Một phiên bản quyết định liên kết và một phiên bản kết quả là hai trục khác nhau. Liên kết có thể được sửa trong khi phiên bản kết quả giữ nguyên, hoặc kết quả có phiên bản mới trong khi đối chiếu khóa không đổi. Đặc tả phải gọi tên rõ cả hai khi truy lại một lần phát hành.

## 6. Các bất biến chất lượng cần ghi trong hợp đồng nghiệp vụ

1. **Đúng loại:** Hồ sơ chỉ được đối chiếu tương ứng với hồ sơ; lượt với lượt; chỉ định với chỉ định; kết quả với kết quả. Quan hệ khác loại phải được gọi đúng tên, không đánh dấu là đồng nhất.
2. **Không tái sử dụng khóa:** Một tham chiếu đã cấp cho đối tượng này không trở thành tham chiếu cho đối tượng khác sau khi hủy hoặc ngừng dùng.
3. **Không bỏ mất cha:** Một quan hệ đang được chấp nhận phải có đối tượng cha hợp lệ trong phạm vi được kiểm tra. Nếu thông tin cha chưa tới, ghi là chờ phụ thuộc, không tự đoán.
4. **Không mâu thuẫn chuỗi:** Một chỉ định có quan hệ với lượt X không được nối sang kết quả đã được xác nhận thuộc chỉ định của lượt Y chỉ vì nhãn giống nhau.
5. **Không dùng lại quyết định hết hiệu lực cho hiện tại:** Truy vấn lịch sử và đối chiếu hiện tại có mục đích khác nhau; cần ghi rõ đang kiểm tra theo thời điểm hiệu lực nào.
6. **Không biến gửi lại thành đối tượng mới:** Cùng một sự kiện hành chính được nhận lại không làm tăng số chỉ định, kết quả, quyết định hoặc số điểm giả lập.
7. **Không đổi lịch sử bằng cách ghi đè:** Sửa sai tạo quyết định hoặc phiên bản thay thế, có liên hệ với trạng thái trước đó.
8. **Không suy quyền từ khả năng biết mã:** Biết tham chiếu niêm phong không đồng nghĩa được xem nội dung hoặc thay đổi liên kết.

Các bất biến trên là điều kiện để ghi nhận một chuỗi là đối chiếu thành công. Nếu không đáp ứng, kết quả kiểm tra phải ghi “chưa xác nhận” hoặc “đang tranh chấp”, thay vì vẫn cộng vào tỷ lệ hoàn tất.

## 7. Sản phẩm mẫu: đối chiếu chuỗi liên kết giả lập

### 7.1. Dữ kiện được cung cấp

A và B là hai miền lưu giữ hành chính tưởng tượng. Không gắn với phần mềm, tổ chức hoặc kết nối thật. Các bảng sau chỉ là bảng đặc tả cho người học, không phải dữ liệu tải vào hệ thống.

| Loại | Tham chiếu tại A | Tham chiếu tại B | Trạng thái đầu bài |
|---|---|---|---|
| Hồ sơ | `⟦p7d⟧` | `⟦z4k⟧` | Hai hồ sơ được đưa vào diện xem xét trùng; chưa được gộp |
| Lịch hẹn | `⟦v2n⟧` | `⟦q8l⟧` | Hai kế hoạch có một cờ xung đột đặt chỗ giả lập; chưa kết luận trùng |
| Lượt khám | `⟦j6s⟧` | `⟦n4u⟧` | Chưa có quyết định đối chiếu tương ứng |
| Chỉ định thứ nhất | `⟦c9f⟧` | `⟦k2h⟧` | Chưa có quyết định đối chiếu tương ứng |
| Kết quả logic | `⟦s7v⟧` | `⟦b3t⟧` | Chỉ biết lớp vỏ hành chính; nội dung luôn niêm phong |
| Chỉ định thứ hai | `⟦d4x⟧` | Không có bản tương ứng trong ví dụ | Có ghi nhận điểm giả lập; chưa có kết quả |

Các quan hệ tại nguồn đã được cung cấp như dữ kiện độc lập:

- Tại A: lượt `⟦j6s⟧` thuộc hồ sơ `⟦p7d⟧`; hai chỉ định `⟦c9f⟧`, `⟦d4x⟧` thuộc lượt này; kết quả `⟦s7v⟧` thuộc chỉ định `⟦c9f⟧`.
- Tại B: lượt `⟦n4u⟧` thuộc hồ sơ `⟦z4k⟧`; chỉ định `⟦k2h⟧` thuộc lượt này; kết quả `⟦b3t⟧` thuộc chỉ định `⟦k2h⟧`.
- Hai phiên bản của kết quả logic tại B có nhãn riêng: `⟦m5y⟧` là bản trước, `⟦a8r⟧` là bản thay thế sau khi điều chỉnh một nhãn hành chính. Không cung cấp hoặc đánh giá nội dung y khoa.
- Chỉ định thứ hai có 100 điểm kiểm thử được ghi nhận: Bên U chịu 30 điểm và Bên V chịu 70 điểm. Hai bên chỉ là vai trò phân bổ giả lập, không phải người bệnh hay đơn vị bảo hiểm thật. Không có tỷ giá hoặc đơn vị tiền.

Các nhãn `⟦w5p⟧`, `⟦t8c⟧`, `⟦f2r⟧`, `⟦g6n⟧`, `⟦r9b⟧`, `⟦e3q⟧`, `⟦y4h⟧` dưới đây là những quyết định hành chính giả lập độc lập. Mỗi quyết định đã được người có vai trò phù hợp phê duyệt trong bối cảnh bài; người học không cần và không được tìm thông tin để nhận dạng người phê duyệt.

### 7.2. Nhánh hồ sơ trùng

Quyết định `⟦w5p⟧` xác nhận hai hồ sơ tương ứng và cho phép xem hồ sơ tại A là tham chiếu ưu tiên của cụm hành chính giả lập. Quyết định này không phải kết quả suy đoán từ thuộc tính cá nhân.

Bảng đối chiếu chuyển từ “đề nghị” sang “đã xác nhận”. Tham chiếu `⟦z4k⟧` của B vẫn được giữ trong lịch sử và được nhận biết là tham chiếu cũ thuộc phạm vi quyết định đó. Không cấp tham chiếu này cho hồ sơ khác. Các lượt, chỉ định và kết quả vẫn phải được kiểm tra riêng.

Điểm cần đối chiếu: khi xem lịch sử một lượt được ghi nhận trước quyết định gộp, người đọc còn xác định được tham chiếu nguồn lúc đó hay không? Nếu chỉ thấy mã ưu tiên hiện tại và không biết quyết định chuyển liên kết, dấu vết chưa đủ.

### 7.3. Nhánh đặt trùng lịch

Cờ xung đột của hai lịch hẹn chỉ đưa chúng vào diện chờ xử lý. Quyết định `⟦t8c⟧` sau đó xác nhận hai lịch là bản ghi trùng của cùng kế hoạch trong ví dụ. Một kế hoạch được giữ hiệu lực, bản còn lại được đánh dấu đã thay thế; cả hai tham chiếu còn để đối chiếu.

Quyết định này không xác nhận hai lượt là một lượt. Sau kiểm tra độc lập, quyết định `⟦f2r⟧` mới xác nhận `⟦j6s⟧` tại A và `⟦n4u⟧` tại B là hai bản tương ứng của một lượt nghiệp vụ. Đếm lượt logic không cộng hai bản sao thành hai lượt. Ngược lại, nếu `⟦f2r⟧` chưa có, không được dùng quyết định về lịch hẹn để tự giảm số lượt.

### 7.4. Nhánh chỉ định và kết quả

Quyết định `⟦g6n⟧` xác nhận cặp chỉ định thứ nhất sau khi kiểm tra quan hệ với lượt đã được xác nhận. Quyết định `⟦r9b⟧` xác nhận cặp kết quả logic sau khi kiểm tra quan hệ với cặp chỉ định đó.

Thứ tự kiểm tra giúp phát hiện một lỗi kín đáo: hai kết quả có thể trông như đã nối đúng ở mức nhãn nhưng chuỗi cha lại dẫn về hai lượt khác nhau. Khi đó không đủ điều kiện xác nhận cả chuỗi; phải chuyển liên kết liên quan sang chờ xử lý, không sửa các quan hệ cha để làm cho bảng “khớp”.

Sau khi có quyết định điều chỉnh `⟦e3q⟧`, phiên bản `⟦a8r⟧` thay thế `⟦m5y⟧` trong phạm vi phát hành đã định nghĩa. Số đối tượng kết quả logic vẫn là một ở mỗi nguồn. Số phiên bản đã nêu tại B là hai. Bản trước không bị xóa, không còn được trình bày như bản hiện hành, và vẫn xuất hiện khi đối chiếu lần phát hành lịch sử có liên quan.

### 7.5. Nhánh hủy sau ghi nhận điểm

Nhánh này mô phỏng riêng yêu cầu nghiệp vụ “hủy dịch vụ đã thu tiền” bằng **điểm kiểm thử không quy đổi**. Không mô tả giao dịch tiền, điều kiện hoàn tiền hoặc quyền lợi bảo hiểm thực tế.

Quyết định `⟦y4h⟧` chấp thuận hủy chỉ định thứ hai `⟦d4x⟧` và ghi nhận phần đảo điểm giả lập tương ứng. Giữ nguyên tham chiếu chỉ định và bản ghi gốc. Hai phần đảo được liên kết tới cùng quyết định hủy và đúng bên phân bổ:

| Vai trò giả lập | Điểm đã ghi nhận | Điểm đảo theo quyết định của đề | Điểm ròng trong nhánh này |
|---|---:|---:|---:|
| Bên U | 30 | 30 | 0 |
| Bên V | 70 | 70 | 0 |
| Tổng | 100 | 100 | 0 |

Các con số chỉ dùng kiểm tra rằng việc nối khóa không chuyển phần của Bên U sang Bên V, không đảo nhầm chỉ định thứ nhất và không ghi nhận hai lần khi cùng quyết định được gửi lại. Nhánh chỉ định thứ nhất cùng kết quả của nó không thay đổi. Việc hủy không xóa hồ sơ, lượt hay chỉ định khỏi chuỗi lịch sử.

### 7.6. Trạng thái đối chiếu cuối tình huống

| Hạng mục | Bằng chứng hành chính giả lập | Kết quả mong đợi |
|---|---|---|
| Cặp hồ sơ | `⟦w5p⟧` | Tương ứng đã xác nhận; bảo toàn tham chiếu nguồn và lịch sử |
| Cặp lịch hẹn | `⟦t8c⟧` | Một kế hoạch còn hiệu lực; bản trùng được giữ dấu vết |
| Cặp lượt | `⟦f2r⟧` | Một lượt logic, không đếm bản sao là lượt mới |
| Cặp chỉ định thứ nhất | `⟦g6n⟧` | Cùng lượt logic và cùng phạm vi đã phê duyệt |
| Cặp kết quả logic | `⟦r9b⟧` | Quan hệ đúng với cặp chỉ định thứ nhất |
| Phiên bản kết quả tại B | `⟦e3q⟧` | Hai phiên bản lịch sử; một bản hiện hành trong phạm vi bài |
| Chỉ định thứ hai | `⟦y4h⟧` | Trạng thái hủy; điểm ròng 0 cho từng bên; không phát sinh kết quả |

Bảy quyết định có bảy mục đích. Không lấy quyết định gộp hồ sơ làm bằng chứng thay thế cho sáu mục còn lại.

### 7.7. Lựa chọn thiết kế và tiêu chí nghiệm thu

Bộ đầu ra của tình huống gồm bảng trạng thái tại mục 7.6, bảng điểm tại mục 7.5 và các tiêu chí dưới đây. Ba lựa chọn thiết kế quan trọng là:

1. **Giữ hai lớp quan hệ độc lập:** Quyết định tương ứng hồ sơ không thay cho quyết định về lượt; cạnh chỉ định–lượt còn phải khớp riêng. Nhờ vậy, một cặp hồ sơ đúng không che khuất một liên kết con sai.
2. **Tách đối tượng logic khỏi phiên bản:** Cặp kết quả vẫn đại diện một đối tượng logic ở mỗi nguồn, còn hai phiên bản tại B thể hiện lịch sử hành chính. Cách này vừa giữ đúng số lượng vừa truy lại được bản từng phát hành.
3. **Giữ nguyên tham chiếu khi sửa hoặc hủy:** Quyết định thay thế và phần đảo điểm gắn về đúng đối tượng gốc, đúng bên. Nhờ vậy có thể đối chiếu trước–sau và nhận biết cùng quyết định được nhận lại mà không ghi nhận thêm điểm.

Các tiêu chí chỉ kiểm tra đặc tả bằng bảng giả lập, không yêu cầu kết nối hoặc thao tác một hệ thống thật.

| Mã | Cho trước | Khi đối chiếu | Kết quả nghiệm thu |
|---|---|---|---|
| AC1 | Chỉ có quyết định hồ sơ `⟦w5p⟧` | Xét bốn cặp hồ sơ, lượt, chỉ định thứ nhất và kết quả logic | Chỉ cặp hồ sơ được xác nhận; ba cặp còn lại không tự chuyển trạng thái; độ phủ là 1/4 |
| AC2 | Đã có đủ `⟦w5p⟧`, `⟦f2r⟧`, `⟦g6n⟧`, `⟦r9b⟧` và các cạnh cha–con nhất quán | Xét cùng phạm vi bốn cặp | Bốn cặp đã xác nhận, độ phủ 4/4; hai bản nguồn của lượt được tính là một lượt logic |
| AC3 | `⟦e3q⟧` cho phép `⟦a8r⟧` thay `⟦m5y⟧` trong phạm vi phát hành của đề | Đối chiếu hiện tại và một lần phát hành trước điều chỉnh | Hiện tại chọn `⟦a8r⟧`; lịch sử còn truy lại `⟦m5y⟧`; tại B vẫn một kết quả logic, hai phiên bản |
| AC4 | `⟦y4h⟧` đã được ghi nhận đúng cho `⟦d4x⟧` | Cùng quyết định được nhận lại | Vẫn chỉ đảo tổng 100 điểm, gồm U 30 và V 70; mỗi bên ròng 0; chỉ định thứ nhất và kết quả của nó không đổi |
| AC5 | Một nhánh kiểm tra độc lập phát hiện hai nguồn khai báo cha của chỉ định không tương ứng | Xét cặp chỉ định và cặp kết quả phụ thuộc | Đánh dấu tranh chấp đúng cạnh; không công bố toàn chuỗi đã xác nhận, không tự đổi cha hoặc mở nội dung niêm phong |
| AC6 | Vai trò đối chiếu điểm chỉ được xem phần của Bên U | Rà soát nhánh hủy | Chỉ cung cấp tham chiếu và phần điểm trong quyền của U; không mở phần của V hoặc nội dung kết quả chỉ vì có liên kết |

AC5 là nhánh ngoại lệ độc lập, không cộng dồn vào kết thúc thành công ở mục 7.6. Khi ngoại lệ chưa được giải quyết, báo lại độ phủ theo trạng thái thực tế của đúng phạm vi; không giữ 4/4 chỉ vì từng có bốn quyết định trước đó.

## 8. Chờ phụ thuộc, nhận lặp và tranh chấp

Một bảng khóa không chỉ phục vụ trạng thái lý tưởng. Hợp đồng cần giải thích được các tình huống không đủ căn cứ:

| Tình huống | Cách biểu diễn nghiệp vụ trong bài | Điều phải tránh |
|---|---|---|
| Tham chiếu con xuất hiện trước khi xác nhận cha | Giữ ở danh sách chờ phụ thuộc, nêu loại quan hệ còn thiếu | Tạo cha giả hoặc chọn một cha gần giống |
| Cùng quyết định được nhận lại | Nhận biết là cùng sự kiện hành chính; không tăng số đối tượng hoặc số điểm | Coi mỗi lần nhận là một quyết định mới |
| Quyết định cũ đến sau quyết định thay thế | Lưu dấu nhận; đối chiếu thứ tự phiên bản và hiệu lực đã được phê duyệt | Dùng thứ tự nhận làm tiêu chí duy nhất chọn hiện hành |
| Hai nguồn báo quan hệ cha khác nhau | Đánh dấu tranh chấp đúng cạnh quan hệ; chuyển người có thẩm quyền | Sửa một phía chỉ để đạt tỷ lệ khớp cao |
| Thu hồi liên kết hồ sơ từng xác nhận | Lưu quyết định thu hồi; khoanh vùng các liên kết phụ thuộc cần xem xét | Tự động chia lại mọi lượt và mọi kết quả |
| Đã biết đối tượng nhưng chưa có quyền xem | Giữ nguyên giới hạn quyền; chỉ công bố thông tin trạng thái tối thiểu được phép | Dùng mã liên thông như một quyền truy cập |

“Chưa đối chiếu được” khác với “đã đối chiếu và không tương ứng”. Phân biệt hai trạng thái này giúp điều phối công việc mà không tạo cảm giác chắc chắn giả.

## 9. Quyền truy cập và trách nhiệm xác nhận

Bảng đối chiếu hành chính vẫn có thể làm lộ quan hệ giữa các đối tượng. Vì vậy, chỉ biết nhãn niêm phong không mặc nhiên cho phép xem toàn bộ chuỗi.

| Vai trò học tập | Phạm vi công việc | Giới hạn |
|---|---|---|
| Người quản trị liên kết | Xem loại, nguồn, trạng thái và hàng đối chiếu thuộc phạm vi được giao | Không mở nội dung niêm phong; không tự phê duyệt đề nghị của mình |
| Người phê duyệt hành chính | Chấp thuận, bác bỏ hoặc thay thế quyết định trong thẩm quyền | Không suy rộng quyết định sang loại đối tượng khác |
| Người đối chiếu điểm | Xem tham chiếu chỉ định, quyết định hủy và phần điểm của bên thuộc phạm vi được giao | Không cần xem nội dung kết quả; không đổi liên kết hồ sơ |
| Người kiểm tra dấu vết | Truy lại chuỗi quyết định và phiên bản trong phạm vi kiểm tra đã cho phép | Không biến quyền kiểm tra thành quyền sửa |

Đây là phân công giả lập để làm rõ tách trách nhiệm, không phải mẫu phân quyền áp dụng trực tiếp cho một cơ sở thật. Trong đặc tả, mỗi quyền cần gắn loại đối tượng, hành động, phạm vi và quyết định có hiệu lực. Nhật ký thể hiện vai trò thực hiện, tham chiếu quyết định, quan hệ trước–sau và kết quả hành chính; ví dụ học tập không ghi danh tính người thật.

## 10. Thước đo chất lượng liên kết

Chỉ đếm số hàng trong bảng đối chiếu không cho biết chất lượng. Có thể dùng các thước đo sau trong tập kiểm thử giả lập:

- **Độ phủ được xác nhận:** số quan hệ cần liên thông đã có quyết định hợp lệ chia cho tổng quan hệ bắt buộc của phạm vi kiểm thử. Phải công bố mẫu số; không gộp “đề nghị” vào tử số.
- **Quan hệ mồ côi:** số cạnh đang được đánh dấu hợp lệ nhưng không tìm được đối tượng cha hợp lệ. Danh sách chờ phụ thuộc được báo riêng, không che trong chỉ số này.
- **Xung đột hiện hành:** số đối tượng có nhiều quyết định hoặc nhiều phiên bản cùng được coi là hiện hành trong một phạm vi không cho phép điều đó.
- **Khả năng truy vết:** số lần phát hành mẫu truy lại đủ tham chiếu nguồn, quan hệ cha, phiên bản và quyết định liên kết, trên tổng số lần phát hành được kiểm tra.
- **Hiệu ứng nhận lặp:** chênh lệch số đối tượng và điểm ròng khi nhận lại cùng sự kiện. Theo hợp đồng của bài, chênh lệch phải bằng 0.

Trong bảng cuối tình huống, nếu phạm vi đo chỉ gồm bốn cặp hồ sơ, lượt, chỉ định thứ nhất và kết quả logic thì độ phủ là 4/4 sau khi đủ bốn quyết định tương ứng. Không đưa cặp lịch hẹn, phiên bản hoặc nhánh hủy vào mẫu số đó. Đổi phạm vi đo phải công bố lại mẫu số, không giữ tên chỉ số rồi âm thầm đổi cách đếm.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả ở mức nghiệp vụ | Cách sửa đặc tả |
|---|---|---|
| Chỉ lưu mã, bỏ nguồn và loại | Không phân biệt được các tham chiếu có nhãn trùng | Mỗi hàng mô tả đầy đủ phạm vi của hai đầu liên kết |
| Coi trùng hồ sơ là trùng lượt | Xóa nhầm khác biệt giữa nhiều lần tiếp nhận | Xác nhận quan hệ cho từng tầng đối tượng |
| Coi trùng lịch là đã có cùng lượt | Số lượt bị thay đổi khi chưa đủ căn cứ | Tách quyết định về kế hoạch khỏi quyết định về lượt |
| Gộp hồ sơ bằng cách sửa tất cả mã cũ | Không truy lại được nguồn của liên kết trước đây | Giữ tham chiếu nguồn, lịch sử ưu tiên và quyết định gộp |
| Ghi đè phiên bản kết quả | Không chứng minh được bản nào từng được phát hành | Giữ phiên bản cũ và quan hệ thay thế ở lớp vỏ hành chính |
| Hủy chỉ định bằng cách xóa | Mất liên hệ với điểm đã ghi nhận và phần của từng bên | Giữ đối tượng, trạng thái hủy và quyết định đảo điểm riêng |
| Đồng nhất “mới nhận” với “hiện hành” | Quyết định cũ có thể chiếm chỗ quyết định mới | Tách thứ tự nhận khỏi hiệu lực và thứ tự phiên bản |
| Công bố đã khớp khi còn tranh chấp | Số liệu hoàn tất đẹp nhưng không đáng tin | Báo riêng chờ phụ thuộc, tranh chấp và đã xác nhận |

## Bài thực hành

### Bài 1. Lập bảng và đo độ phủ

Dùng duy nhất các nhãn giả lập sau; không bổ sung thông tin nhận dạng hoặc nội dung niêm phong.

Nguồn C có hồ sơ `⟦h2v⟧`, lượt `⟦u8m⟧`, chỉ định `⟦o5q⟧` và kết quả logic `⟦l9d⟧`. Nguồn D có hồ sơ `⟦x6b⟧`, lượt `⟦i3k⟧`, chỉ định `⟦a4s⟧` và kết quả logic `⟦n7e⟧`. Mỗi nguồn đã xác nhận chuỗi cha–con đúng theo thứ tự trên. Chỉ cặp hồ sơ và cặp lượt có quyết định tương ứng hợp lệ; cặp chỉ định và cặp kết quả mới ở trạng thái đề nghị. Kết quả tại D có hai phiên bản niêm phong, chỉ một phiên bản hiện hành. Không có dữ kiện lịch hẹn hoặc điểm.

Yêu cầu:

1. Lập bốn hàng đối chiếu, ghi rõ loại, hai nguồn, hai nhãn và trạng thái.
2. Tính độ phủ nếu mẫu số gồm đúng bốn quan hệ tương ứng bắt buộc nêu trong đề.
3. Giải thích vì sao chưa thể công bố toàn chuỗi đã được xác nhận, dù hai chuỗi có hình dạng giống nhau.
4. Nêu sự khác nhau giữa số kết quả logic và số phiên bản tại D.
5. Nếu xuất hiện tranh chấp về quan hệ cha của chỉ định tại D, nêu cạnh nào cần được đưa ra xem xét và thông tin nào chưa được phép suy ra.

<details>
<summary>Đáp án gợi ý Bài 1</summary>

| Loại | Nguồn C | Nguồn D | Trạng thái |
|---|---|---|---|
| Hồ sơ | `⟦h2v⟧` | `⟦x6b⟧` | Đã xác nhận |
| Lượt khám | `⟦u8m⟧` | `⟦i3k⟧` | Đã xác nhận |
| Chỉ định | `⟦o5q⟧` | `⟦a4s⟧` | Đề nghị |
| Kết quả logic | `⟦l9d⟧` | `⟦n7e⟧` | Đề nghị |

Đối chiếu lần lượt năm yêu cầu của Bài 1:

1. Bảng có hai hàng đã xác nhận và hai hàng đề nghị, không có hàng nào đổi loại đối tượng.
2. Độ phủ là 2/4, tức 50%; hai hàng đề nghị không được cộng vào tử số.
3. Việc đối chiếu hồ sơ và lượt không thay thế quyết định về chỉ định và kết quả.
4. Tại D có một kết quả logic với hai phiên bản, không phải hai kết quả logic.
5. Tranh chấp chỉ định–lượt cần được xử lý ở đúng quan hệ đó và các liên kết phụ thuộc liên quan. Không tự chọn lượt khác, không tự gộp chỉ định, không mở nội dung kết quả để đoán.

</details>

### Bài 2. Kiểm tra khóa trùng nhãn, khác phạm vi

Đầu vào độc lập: nguồn E có một hồ sơ và một lượt cùng mang nhãn niêm phong `⟦r4q⟧`; nguồn F có một hồ sơ cũng mang nhãn `⟦r4q⟧`. Một quyết định hợp lệ chỉ xác nhận hai hồ sơ tương ứng. Không có dữ kiện về quan hệ cha của lượt tại E hoặc lượt nào tại F. Một đề xuất muốn dùng lượt tại E đối chiếu tương ứng với hồ sơ tại F vì nhãn giống nhau.

Yêu cầu đầu ra: lập ba hàng danh mục có đủ nguồn, loại và nhãn; chỉ ra cặp được xác nhận; kết luận về đề xuất sai loại và nêu điều còn thiếu để mô tả quan hệ hồ sơ–lượt tại E. Không bổ sung đối tượng hoặc quyết định ngoài đề.

<details>
<summary>Đáp án gợi ý Bài 2</summary>

| Nguồn | Loại | Nhãn |
|---|---|---|
| E | Hồ sơ | `⟦r4q⟧` |
| E | Lượt khám | `⟦r4q⟧` |
| F | Hồ sơ | `⟦r4q⟧` |

Chỉ cặp hồ sơ E–F được xác nhận, vì chỉ cặp này cùng loại và có quyết định hợp lệ. Không chấp nhận đề xuất đối chiếu tương ứng lượt E với hồ sơ F: giống nhãn không khắc phục được sai loại. Quan hệ cha–con giữa hồ sơ E và lượt E cũng chưa được cung cấp; cần bằng chứng hành chính về quan hệ đó trong phạm vi có thẩm quyền, không suy từ nhãn chung.

</details>

### Bài 3. Chọn hiện hành khi thông tin đến không theo thứ tự

Đầu vào độc lập: nguồn G quản trị một kết quả logic `⟦u5b⟧` với hai phiên bản niêm phong `⟦h8c⟧` và `⟦n2f⟧`. Quyết định hành chính `⟦d6w⟧` đã phê duyệt `⟦n2f⟧` thay `⟦h8c⟧` trong phạm vi đang xét và đã được ghi nhận. Sau đó, thông tin cũ về `⟦h8c⟧` được nhận, rồi cùng quyết định `⟦d6w⟧` được nhận lại. Một lần phát hành lịch sử trước điều chỉnh đã ghi rõ phiên bản `⟦h8c⟧`. Không có điểm hoặc nội dung kết quả trong bài này.

Yêu cầu đầu ra: lập bảng hiện tại–lịch sử gồm số đối tượng logic, số phiên bản, bản hiện hành và bản của lần phát hành đã nêu; giải thích hiệu ứng của hai lần nhận thông tin sau. Nêu tối thiểu ba thành phần dấu vết cần giữ, chỉ ở lớp vỏ hành chính.

<details>
<summary>Đáp án gợi ý Bài 3</summary>

| Phạm vi kiểm tra | Số đối tượng logic | Số phiên bản được biết trong đề | Phiên bản dùng để đối chiếu |
|---|---:|---:|---|
| Hiện tại | 1 | 2 | `⟦n2f⟧` theo `⟦d6w⟧` |
| Lần phát hành trước điều chỉnh | Cùng đối tượng logic `⟦u5b⟧` | Hai phiên bản vẫn được lưu trong lịch sử chung | `⟦h8c⟧` như lần phát hành đã ghi nhận |

Thông tin cũ đến sau không thay hiệu lực quyết định, nên không đưa `⟦h8c⟧` trở lại hiện hành. Nhận lại `⟦d6w⟧` không tạo phiên bản thứ ba hoặc quyết định mới vì vẫn cùng sự kiện. Giữ tham chiếu logic, hai tham chiếu phiên bản và quan hệ thay thế, quyết định `⟦d6w⟧`, cùng liên hệ giữa lần phát hành lịch sử với `⟦h8c⟧`; có thể giữ thêm dấu nhận và vai trò ghi nhận trong phạm vi quyền đã cho phép. Không mở nội dung niêm phong để xác định thứ tự.

</details>

### Bài 4. Thiết kế nghiệm thu cho tranh chấp và nhánh đảo điểm

Đầu vào độc lập: nguồn K có chuỗi hồ sơ `⟦s4m⟧` → lượt `⟦e9v⟧` → chỉ định `⟦b7q⟧` → kết quả logic `⟦t3h⟧`; nguồn L có chuỗi hồ sơ `⟦k8d⟧` → lượt `⟦v5n⟧` → chỉ định `⟦c2r⟧` → kết quả logic `⟦j6f⟧`. Bốn cặp cùng tầng từng có quyết định tương ứng hợp lệ. Nay xuất hiện tranh chấp về cạnh `⟦c2r⟧` → lượt tại L; chưa có quyết định giải quyết, không có dữ kiện để chọn cha khác. Quy tắc kiểm tra giả lập yêu cầu tạm dừng sử dụng liên kết tương ứng chỉ định và kết quả phụ thuộc cho đến khi giải quyết tranh chấp. Cặp hồ sơ và cặp lượt chưa bị tranh chấp.

Một nhánh riêng tại K có chỉ định `⟦a9x⟧`, không có kết quả, được ghi nhận 80 điểm kiểm thử không quy đổi: U 20 và V 60. Quyết định `⟦p5z⟧` đã phê duyệt hủy và đảo đúng hai phần này, sau đó được nhận lại một lần. Nhánh này không phụ thuộc cạnh đang tranh chấp. Người đối chiếu điểm chỉ có quyền xem phần của U; người kiểm tra dấu vết được xem trạng thái liên kết nhưng không sửa.

Yêu cầu đầu ra: (a) bảng trạng thái bốn cặp sau tranh chấp và độ phủ với mẫu số 4; (b) bảng điểm trước–đảo–ròng cho từng bên và ảnh hưởng khi nhận lặp; (c) hai tiêu chí Cho trước–Khi–Thì, một về cạnh tranh chấp, một về quyền. Không tạo quyết định mới, đổi cha hoặc mở nội dung kết quả.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

| Cặp tương ứng | Trạng thái được dùng trong đối chiếu hiện tại | Lý do |
|---|---|---|
| Hồ sơ K–L | Đã xác nhận | Chưa có tranh chấp tác động cặp này |
| Lượt K–L | Đã xác nhận | Không tự thu hồi quyết định về lượt vì tranh chấp của một chỉ định |
| Chỉ định K–L | Tạm dừng | Cạnh chỉ định–lượt tại L đang tranh chấp |
| Kết quả K–L | Tạm dừng sử dụng liên kết phụ thuộc | Chưa thể công bố chuỗi cha hợp lệ theo quy tắc kiểm tra của đề |

Độ phủ sử dụng được hiện tại là 2/4 = 50%, không phải 4/4 theo các quyết định từng có. Ghi rõ lý do tạm dừng ở cặp kết quả là phụ thuộc cạnh đang tranh chấp, không khẳng định nội dung kết quả sai. Không đổi quan hệ cha hoặc tự bác bỏ vĩnh viễn hai cặp.

| Bên giả lập | Điểm trước | Điểm đảo | Điểm ròng |
|---|---:|---:|---:|
| U | 20 | 20 | 0 |
| V | 60 | 60 | 0 |
| Tổng | 80 | 80 | 0 |

Bảng trên là đáp án toàn bộ dữ kiện học tập, không phải bảng được phép hiển thị nguyên vẹn cho mọi vai trò. Nhận lại `⟦p5z⟧` không đảo thêm: tổng vẫn 80 và ròng vẫn 0, vì đó là cùng quyết định cho cùng nhánh. Hai tiêu chí nghiệm thu có thể là:

- **Cho trước** cạnh cha của `⟦c2r⟧` chưa được giải quyết và quy tắc phụ thuộc của đề có hiệu lực; **khi** rà soát liên kết kết quả; **thì** ghi tạm dừng do phụ thuộc, giữ lịch sử và chuyển người có thẩm quyền, không chọn cha thay thế.
- **Cho trước** người đối chiếu điểm chỉ được xem phần U; **khi** xem nhánh `⟦a9x⟧`; **thì** chỉ trình bày phần U và tham chiếu hành chính tối thiểu trong quyền, không trình bày phần V hoặc nội dung kết quả. Người kiểm tra dấu vết chỉ xem trạng thái, không được sửa liên kết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có một mã chung cho nhiều nguồn vẫn cần chỉ rõ đơn vị chịu trách nhiệm xác nhận liên kết?
2. Khóa đối tượng tại nguồn giữ nguyên trong khi liên kết tương ứng thay đổi có mâu thuẫn không? Vì sao?
3. Vì sao phiên bản quyết định liên kết và phiên bản kết quả phải được ghi nhận như hai trục riêng?
4. “Tạm dừng” và “bị bác bỏ” khác nhau thế nào khi dùng một hàng đối chiếu?
5. Biết một tham chiếu niêm phong có đủ căn cứ để xem cả chuỗi liên quan không? Giới hạn cần gắn với những yếu tố nào?
6. Vì sao không gộp “chưa đối chiếu được” với “đã đối chiếu và không tương ứng” vào cùng một kết luận?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra</summary>

1. Mã chung chỉ giúp gọi tên; không chứng minh quan hệ đúng hoặc xác định ai xử lý tranh chấp. Cần đơn vị chịu trách nhiệm cấp mã và thẩm quyền xác nhận theo từng loại, phạm vi.
2. Không mâu thuẫn. Khóa nguồn xác định đối tượng tại nguồn, còn liên kết là một quyết định có thể được sửa, tạm dừng hoặc thu hồi; không tái cấp khóa khi quyết định đổi.
3. Sửa liên kết có thể không tạo phiên bản kết quả mới và ngược lại. Ghi hai trục riêng mới truy lại được cả quyết định nối khóa lẫn bản đã dùng trong một lần phát hành.
4. Tạm dừng là chưa cho tiếp tục sử dụng liên kết trong khi giải quyết nghi vấn; bị bác bỏ là đề nghị đã được kết luận không đúng. Cả hai không được tính như liên kết hiện hành đã xác nhận, nhưng cần hướng xử lý và lịch sử khác nhau.
5. Không. Quyền còn phụ thuộc vai trò, loại đối tượng, hành động, phạm vi và quyết định có hiệu lực; khả năng biết nhãn không cấp quyền xem hoặc sửa.
6. Trạng thái thứ nhất còn thiếu căn cứ hoặc phụ thuộc cần xử lý; trạng thái thứ hai đã có kết luận không tương ứng trong phạm vi xét. Gộp chúng làm sai hàng đợi xử lý và có thể khiến báo cáo ngụ ý đã kiểm chứng khi chưa kiểm chứng.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi đầu liên kết có đủ nguồn, loại đối tượng và nhãn niêm phong, không dùng riêng chuỗi ký tự để suy đồng nhất.
- [ ] Hồ sơ, lịch hẹn, lượt khám, chỉ định và kết quả được tách loại; quyết định ở một tầng không tự xác nhận tầng khác.
- [ ] Mỗi cặp được công bố đã xác nhận có quyết định còn hiệu lực, đúng phạm vi và vai trò phê duyệt phù hợp.
- [ ] Quan hệ tương ứng giữa nguồn và quan hệ cha–con được rà soát độc lập; cạnh thiếu cha hoặc tranh chấp được báo riêng.
- [ ] Phiên bản quyết định liên kết được phân biệt với phiên bản kết quả; lần phát hành lịch sử truy lại đúng bản đã dùng.
- [ ] Tham chiếu nguồn và phiên bản cũ không bị xóa, ghi đè hoặc tái cấp sau gộp, hủy, thay thế.
- [ ] Kiểm tra nhận lặp xác nhận số đối tượng và điểm ròng không thay đổi; phần đảo vẫn gắn đúng chỉ định, quyết định và từng bên.
- [ ] Tử số và mẫu số độ phủ được ghi rõ; đề nghị, tạm dừng và tranh chấp không được tính vào số liên kết đang dùng đã xác nhận.
- [ ] Giới hạn xem/sửa được kiểm chứng theo từng vai trò; biết nhãn không cấp thêm quyền và người đề nghị không tự phê duyệt.
- [ ] Dữ kiện chỉ gồm lớp vỏ hành chính giả lập niêm phong và điểm không quy đổi; không có bản ghi thật, thông điệp thật hoặc nội dung y khoa.

## Tổng kết

Một chuỗi liên thông đáng tin cần đồng thời có khóa có phạm vi, quan hệ đúng tầng, quyết định có thẩm quyền và phiên bản truy lại được. Quyết định gộp hồ sơ, xử lý lịch hẹn trùng, xác nhận lượt, nối chỉ định, nối kết quả, thay phiên bản và hủy một nhánh là các quyết định khác nhau. Chúng có thể liên quan nhưng không thay thế cho nhau.

## Tài liệu tham khảo

Để hiểu thêm về việc tách đối tượng, hoạt động tạo/thay đổi đối tượng, trách nhiệm và quan hệ phiên bản, có thể đọc [W3C PROV Model Primer, mục 2.1–2.6](https://www.w3.org/TR/prov-primer/). Tài liệu trình bày nguồn gốc dữ liệu ở mức khái niệm và phân biệt một đối tượng với các phiên bản của nó. Bài học chỉ vận dụng ý tưởng truy vết đó cho lớp vỏ hành chính giả lập, không tuyên bố tuân thủ một định dạng tích hợp PROV hay quy định liên thông y tế cụ thể.

- [W3C PROV-DM: The PROV Data Model](https://www.w3.org/TR/prov-dm/): Tra cứu mục 5.2.2 về quan hệ bản sửa đổi với bản trước và mục 5.5 về các thực thể cùng chỉ tới một đối tượng; dùng để phân biệt đối tượng, quan hệ và phiên bản ở mức khái niệm.
- [W3C Data on the Web Best Practices](https://www.w3.org/TR/dwbp/): Tra cứu mục 8.4–8.7 về nguồn gốc, chất lượng, lịch sử phiên bản và định danh; hỗ trợ kiểm tra rằng bảng đối chiếu có nguồn và phiên bản rõ ràng.

Hai tài liệu bổ sung cũng chỉ là nguồn khái niệm chung. Các bất biến, ngưỡng đo, phân quyền và điểm giả lập của bài là quy ước học tập, không phải quy tắc triển khai, chia sẻ dữ liệu công khai hoặc chính sách tài chính cho cơ sở thật.
