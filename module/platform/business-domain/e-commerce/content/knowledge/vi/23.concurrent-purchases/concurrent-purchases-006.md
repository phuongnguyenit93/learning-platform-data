# Xử lý xác nhận đơn và hủy đơn xảy ra gần như đồng thời

> **Trọng tâm bài học:** Phân xử chấp nhận và hủy trên đúng lần mua, phiên cam kết và phần số lượng để mỗi kết quả đều truy được căn cứ. **Nguyên tắc cốt lõi:** Tiếp nhận yêu cầu không phải quyết định hiệu lực; hủy đã chốt không bị phản hồi cũ làm sống lại, còn hàng, lượt mã và tiền phải được đối chiếu riêng.

## Mục tiêu học tập

- Phân biệt ý định mua, tiếp nhận, quyết định chấp nhận, quyết định hủy và công việc hậu hủy.
- Thiết kế ma trận kết quả theo thứ tự có thẩm quyền, phạm vi và phiên bản thay vì giờ trên thiết bị.
- Đối chiếu số lượng hủy, quyền nguồn, lượt mã và nghĩa vụ hoàn của từng nhánh cạnh tranh.
- Đặc tả gửi lại, phản hồi cũ, khoản thu muộn và kết quả chưa rõ mà không tạo tác động trùng.
- Viết tiêu chí nghiệm thu và thông điệp cho khách có giới hạn đúng với bằng chứng đã xác minh.

## 1. Hai thao tác gần nhau không thể được giải quyết chỉ bằng nhãn cuối cùng

Khách bấm “Đặt hàng”, màn hình chờ vài giây rồi khách đổi ý và bấm “Hủy”. Trong lúc đó, cửa hàng đang kiểm tra hàng, giữ lượt mã và nhận kết quả thanh toán. Nhân viên có thể đã nhìn thấy một mã đơn, còn khách chỉ thấy vòng quay tải. Nếu hệ thống luôn áp dụng bản tin tới sau cùng, đơn có thể lần lượt hiện “Đã hủy”, “Đã xác nhận” rồi lại được đẩy xuống kho.

Bài toán nghiệp vụ không phải chọn một nút có ưu tiên cao hơn trong mọi trường hợp. Cần xác định **lần mua nào đang được xử lý, cam kết nào đã có hiệu lực, yêu cầu hủy đã được quyết định hay mới được tiếp nhận, và những tác động nào còn phải hoàn tất**. Mỗi lựa chọn phải giải thích được cho khách và kiểm chứng được bằng lượng hàng, quyền ưu đãi và tiền.

Trong bài này, “xác nhận đơn” là quyết định **cửa hàng chấp nhận một lần xác nhận mua** theo phiên bản hàng, giá, phí và điều kiện đã chốt. Nó không phải việc khách đánh dấu đồng ý, không phải thông báo thanh toán thành công, cũng không phải thư xác nhận đã gửi. “Hủy” là quyết định chấm dứt toàn bộ hoặc một phần nghĩa vụ bán theo chính sách của ca. Bấm nút hủy hay tiếp nhận yêu cầu hủy chưa đồng nghĩa quyết định đã có hiệu lực.

Phạm vi chính là cạnh tranh ở ranh giới tạo và chấp nhận đơn. Những tình huống kho đã xuất, khách đã nhận hoặc đã mở hồ sơ trả cần luồng riêng; không được giải quyết bằng cách đổi tên trạng thái để né tác động thực tế.

## 2. Phân biệt ý định, yêu cầu, quyết định và kết quả thực hiện

### 2.1. Sáu sự thật cần tách

| Đối tượng | Câu hỏi nghiệp vụ | Ví dụ bằng chứng | Không được suy ra |
| :--- | :--- | :--- | :--- |
| Lần xác nhận mua | Khách đang xác nhận giỏ và điều kiện nào? | `PI-236`, phiên bản mua `v7` | Một lần bấm mạng mới luôn là một lần mua mới |
| Yêu cầu chấp nhận | Cửa hàng đang xử lý lần mua nào? | `CREATE-236`, cùng danh tính `PI-236` | Có mã theo dõi là đã nhận bán |
| Quyết định chấp nhận | Cam kết bán đã hình thành chưa? | `AC-236`, đơn `O-236`, phiên bản cam kết `c1` | Đã thu tiền hoặc đã gửi thư |
| Yêu cầu hủy | Ai đề nghị chấm dứt phần nào? | `CANCEL-236`, toàn bộ lần mua `PI-236` | Đã được phép hủy |
| Quyết định hủy | Phần nghĩa vụ nào thực sự bị chấm dứt? | `CD-236`, toàn đơn, hiệu lực sau `c1` | Hàng đã được trả về kho, tiền đã về tài khoản |
| Công việc hậu hủy | Còn phải dừng, giải phóng, đối chiếu hoặc hoàn gì? | Lệnh dừng kho, giải phóng quyền, nghĩa vụ hoàn | Đơn phải được mở lại chỉ vì một công việc chưa xong |

Một yêu cầu hủy có thể có kết quả “đã tiếp nhận”, “đang xác minh”, “đã chấp thuận”, “bị từ chối”, hoặc “xung đột nội dung”. Đơn có vòng đời khác. Gộp chúng vào cùng một trường sẽ khiến màn hình không phân biệt được “khách muốn hủy” với “cửa hàng đã đồng ý hủy”.

### 2.2. Khách, nhân viên và bộ phận tự động cùng dùng một hợp đồng

Khách hủy qua ứng dụng, nhân viên hủy hộ qua điện thoại và cơ chế tự hết hạn có thể đều tác động lên cùng nghĩa vụ. Cần phân biệt chủ thể, quyền thao tác và căn cứ, nhưng không cho mỗi kênh tự tạo một sự thật cuối riêng.

Một nhân viên nhìn thấy màn hình cũ không có quyền ghi đè quyết định mới chỉ vì họ nhập trước trên máy mình. Ngược lại, bản tin tự động không được mặc nhiên thắng ý định hủy đã chốt. Điểm quyết định có thẩm quyền phải kiểm tra **trạng thái có hiệu lực hiện tại và phạm vi lượng**.

### 2.3. Bốn trục trạng thái vẫn tồn tại sau hủy

- **Thương mại:** chưa chấp nhận, đã chấp nhận, hủy toàn bộ hoặc còn cam kết một phần.
- **Tiền:** chưa thu, đang xác định, đã thu, có nghĩa vụ hoàn, hoàn đang xử lý hoặc hoàn thành công.
- **Thực hiện:** chưa giao việc, đã giao việc, đã dừng, đã bàn giao hoặc có sai lệch cần đối chiếu.
- **Yêu cầu thay đổi/hậu mãi:** hủy đang chờ quyết định, hủy đã quyết định, hồ sơ trả hoặc xử lý ngoại lệ.

Một đơn “đã hủy, chờ hoàn” là kết hợp có nghĩa nếu quyết định hủy đã có hiệu lực còn tiền chưa hoàn xong. Một đơn “đã hủy, được kho tiếp tục giao như bình thường” lại cần xem xét: đó có thể là bản chiếu cũ, công việc không nhận được lệnh dừng hoặc bàn giao thật trái quyết định. Không được coi cả ba là cùng một lỗi hiển thị.

## 3. Chốt danh tính và phạm vi trước khi phân xử

### 3.1. Nối yêu cầu hủy với lần mua ngay cả khi chưa có mã đơn

Ở thời điểm khách muốn hủy, đơn có thể chưa được tạo hoặc chưa trả mã về thiết bị. Chỉ cho hủy bằng mã đơn sẽ bỏ lọt nhu cầu “đừng hoàn thành lần mua tôi vừa xác nhận”. Cần một tham chiếu ổn định tới **lần xác nhận mua** và cơ chế ánh xạ tới đơn nếu sau đó đơn hình thành.

Ví dụ, `PI-236` nhận diện một lần khách xác nhận bản mua `v7`; `CREATE-236` là yêu cầu tạo cho lần đó. `CANCEL-236` nhắm vào chính `PI-236`, không phải “mọi đơn của khách trong phút vừa qua”. Khi `O-236` xuất hiện, quan hệ này vẫn chỉ về đúng một lần mua.

Không được lấy mã giỏ đang dùng cho nhiều lần mua làm danh tính duy nhất. Sau khi đã hủy lần đầu, khách có thể chủ động mua lại giỏ giống hệt. Đó là lần mua mới, phải có danh tính mới và kiểm tra lại hàng, giá, mã; dấu hủy cũ không tự hủy lần mua mới.

### 3.2. Phạm vi cần biểu đạt được

| Yêu cầu | Phạm vi cần ghi | Điểm phải làm rõ |
| :--- | :--- | :--- |
| Dừng toàn lần mua chưa chấp nhận | Lần xác nhận và phiên bản mua | Có ngăn chấp nhận nếu yêu cầu tạo tới muộn không? |
| Hủy toàn đơn đã chấp nhận | Đơn và phiên bản cam kết nền | Tất cả phần còn có thể hủy hay cả phần đã xuất? |
| Hủy một dòng | Mã dòng, lượng đích hoặc lượng hủy, đơn vị tính | Không chỉ gửi mã sản phẩm |
| Hủy phần chưa xử lý | Đơn/dòng và quy tắc xác định phần | Kết quả có thay đổi khi một phần vừa bàn giao không? |
| Nhân viên hủy hộ | Phạm vi trên, người thao tác và người yêu cầu | Quyền và bằng chứng đồng ý của khách theo chính sách |

Bài này dùng yêu cầu hủy toàn bộ lần mua. Không mặc nhiên chuyển nó thành “hủy phần nào hủy được”. Nếu chỉ còn hủy được một phần, kết quả phải theo chính sách đã công bố hoặc hỏi lại khách; không tự hoàn một phần rồi báo hủy toàn bộ.

### 3.3. Cùng mã nhưng đổi nội dung không phải gửi lại

`CANCEL-236` ban đầu yêu cầu hủy toàn bộ, sau đó được gửi lại với nội dung chỉ hủy một chiếc đèn. Đây là xung đột, không phải cập nhật tự nhiên. Phải trả kết quả nhận diện xung đột, giữ quyết định cũ và hướng khách tới yêu cầu thay đổi riêng nếu còn hợp lệ.

Chống lặp cần bảo vệ cả yêu cầu và **tác động theo căn cứ**. Hai mã yêu cầu khác nhau cùng đề nghị hủy toàn bộ một cam kết đã hủy không được giải phóng quyền hai lần hoặc phát sinh hai nghĩa vụ hoàn độc lập.

## 4. Xác định điểm quyết định có thẩm quyền, không tranh luận bằng đồng hồ màn hình

### 4.1. Các thời điểm mô tả những việc khác nhau

| Thời điểm | Dùng để làm gì | Hạn chế |
| :--- | :--- | :--- |
| Khách bấm trên thiết bị | Giải thích trải nghiệm và độ trễ | Đồng hồ có thể sai, không chứng minh cửa hàng đã nhận |
| Kênh tiếp nhận yêu cầu | Theo dõi đã nhận và khả năng phục hồi | Có thể chưa tới nơi quyết định |
| Quyết định chấp nhận có hiệu lực | Xác định cam kết bắt đầu | Không chứng minh đã thực hiện kho hay tiền |
| Quyết định hủy có hiệu lực | Xác định cam kết bị chấm dứt | Không chứng minh hoàn thành các công việc hậu hủy |
| Đối tác ghi nhận thu/bàn giao | Xác định sự thật bên ngoài | Bằng chứng có thể tới muộn và cần liên kết đúng đối tượng |
| Màn hình nhận bản cập nhật | Hiển thị cho người dùng | Không được dùng làm thứ tự nghiệp vụ |

BA phải yêu cầu một **thứ tự quyết định thống nhất** cho cùng phạm vi. Không nhất thiết phải ấn định công nghệ khóa hay hàng đợi; đầu ra nghiệp vụ cần nói được “tại điểm chốt này, trạng thái nền nào được kiểm tra, quyết định nào thắng và kết quả nào bị từ chối”.

### 4.2. Hai hướng đều cần kết quả xác định

```mermaid
flowchart TD
    A["Lần mua và bản xác nhận"] --> B["Xác minh chủ thể và phạm vi"]
    B --> C{"Quyết định hiệu lực tại nguồn?"}
    C -->|"Đã dừng trước chấp nhận"| D["Trả kết luận dừng, không nhận bán lại"]
    C -->|"Chưa quyết định"| E["Phân xử chấp nhận và dừng tại cửa chung"]
    C -->|"Đã chấp nhận"| F{"Toàn phạm vi còn được hủy?"}
    C -->|"Đã hủy"| G["Trả quyết định cũ và tiến độ hiện tại"]
    C -->|"Mâu thuẫn hoặc chưa rõ"| H["Giữ kiểm soát và đối chiếu bằng chứng"]
    E --> I["Ghi một quyết định có hiệu lực và phiên bản"]
    F -->|"Có"| I
    F -->|"Không"| J["Từ chối tự hủy hoặc chuyển luồng phù hợp"]
    D --> K["Theo dõi đúng tác động còn thiếu"]
    G --> K
    I --> K
    K --> L["Đối chiếu hàng, lượt mã và nghĩa vụ tiền riêng"]
    H --> L
    J --> M["Hiển thị kết luận có căn cứ cho khách"]
    L --> M
```

Sơ đồ mô tả hợp đồng nghiệp vụ, không yêu cầu mọi công việc với kho hay ngân hàng phải hoàn thành trong một bước kỹ thuật. Điều không được tách rời là **một quyết định hiệu lực và danh sách tác động có trách nhiệm theo dõi**.

### 4.3. Có cần ưu tiên hủy không?

Có thể chọn chính sách: nếu cửa quyết định đã ghi nhận yêu cầu dừng hợp lệ trước khi chấp nhận, lần mua không được chuyển sang được chấp nhận. Đây là chính sách tham chiếu của bài. Nó giúp khách không bị tạo cam kết mới sau khi việc dừng đã được công nhận.

Tuy nhiên, “khách bấm hủy sớm hơn trên thiết bị” không đủ để khẳng định điều kiện đó đã xảy ra. Nếu chấp nhận đã chốt trước, cần xử lý hủy **sau chấp nhận**, không sửa lịch sử thành chưa từng nhận đơn. Cả hai nhánh có thể cuối cùng không giao hàng, nhưng bằng chứng, khoản tiền và thông điệp không giống nhau.

## 5. Ma trận kết quả cho xác nhận và hủy cạnh tranh

### 5.1. Ma trận quyết định cốt lõi

| Căn cứ tại điểm quyết định | Xử lý yêu cầu chấp nhận | Xử lý yêu cầu hủy | Kết quả cần hiển thị |
| :--- | :--- | :--- | :--- |
| Chưa có cam kết; dừng hợp lệ chốt trước | Không chấp nhận; bản gửi lại trả cùng kết luận | Chấp thuận dừng trước chấp nhận | “Lần đặt đã được dừng, không phát sinh đơn được chấp nhận” |
| Chấp nhận chốt trước; toàn bộ còn hủy được | Giữ bằng chứng đã chấp nhận | Chấp thuận hủy cam kết đó | “Đơn đã hủy”; bổ sung tiền đang đối chiếu/chờ hoàn khi có |
| Chấp nhận chốt trước; đã qua cửa tự hủy | Trả cam kết đã có | Từ chối tự hủy hoặc chuyển luồng xử lý được quy định | Không báo đã hủy chỉ vì đã nhận yêu cầu |
| Đã hủy cùng phạm vi | Không nhận lại do phát lại yêu cầu tạo | Trả lại quyết định hủy có trước | Lịch sử không đổi; nghĩa vụ hậu hủy tiếp tục |
| Không xác định được kết quả tạo | Không tạo lần mua mới để thử | Ghi nhận ý định dừng và đối chiếu theo phạm vi | “Đã nhận yêu cầu, đang xác minh”; không hứa đã hủy |
| Mã hủy giống nhưng nội dung khác | Không tác động theo nội dung thay thế | Trả xung đột | Nêu phạm vi đã ghi nhận và cách tạo yêu cầu mới |
| Hủy nhầm chủ thể hoặc không có quyền | Không tiết lộ đơn ngoài quyền | Từ chối đúng quyền truy cập | Không dùng phản hồi để dò đơn người khác |

### 5.2. Không thấy đơn không có nghĩa chắc chắn chưa tạo

Tại màn hình hỗ trợ, tìm `PI-236` chưa thấy `O-236` có thể vì bản tra cứu chậm hoặc vì quyết định chưa được phản ánh. Kết quả “không tìm thấy” chỉ đủ để chốt không phát sinh cam kết khi nguồn tra cứu có thẩm quyền bảo đảm điều đó trong hợp đồng đã chọn.

Nếu chưa có căn cứ, giữ yêu cầu dừng ở trạng thái đang xác minh; nhận diện và chặn việc vô tình khởi tạo lại cùng lần mua. Không trả “hủy thành công” rồi để yêu cầu tạo đến muộn tiếp tục như chưa có gì.

### 5.3. Khi chấp nhận và hủy cùng được báo thành công

Cần phân loại trước khi sửa:

1. **Hai quyết định tuần tự hợp lệ:** chấp nhận `c1`, sau đó hủy `c2`. Hai thông báo thành công có nghĩa nếu chỉ rõ quyết định và phiên bản; trạng thái hiện tại là đã hủy.
2. **Hai quyết định cuối loại trừ nhau trên cùng phiên bản:** một nơi nói dừng trước chấp nhận, nơi khác nói chấp nhận sau cùng trên chính lần mua đó. Đây là sai lệch cần điều tra, không chọn bản tin có thời gian lớn hơn rồi xóa bản kia.
3. **Bản chiếu chậm:** nguồn chuẩn đã có `c2` nhưng màn hình hoặc kho còn `c1`. Phải cập nhật và kiểm soát tác động, không nhất thiết tạo quyết định thương mại mới.

## 6. Lượng hàng, quyền mã và tiền phải theo đúng quyết định

### 6.1. Theo dõi phần số lượng còn nghĩa vụ

Trong ca không có sửa tăng số lượng, mỗi đơn vị đã chấp nhận thuộc một trong hai nhóm thương mại: còn hiệu lực hoặc hủy hợp lệ. Bàn giao là tiến độ thực hiện của phần còn hiệu lực, không phải một nhóm để cộng thêm vào cam kết.

```text
Lượng chấp nhận ban đầu = lượng còn hiệu lực + lượng hủy hợp lệ
Lượng bàn giao hợp lệ không vượt lượng còn hiệu lực theo phạm vi đã chốt
Lượng giữ còn hiệu lực không được bảo vệ đồng thời cho hai khách trên cùng đơn vị nguồn
```

Nếu hủy chốt trước khi có cam kết, không tự ghi lượng “đã chấp nhận rồi hủy” để làm đẹp báo cáo. Có thể vẫn có quyền giữ tạm phải giải phóng, nhưng đó là vòng đời chuẩn bị của lần mua không được chấp nhận.

Nếu đã bàn giao thật trái quyết định hủy, bất biến bị vi phạm cần hiện thành ngoại lệ. Không sửa lượng hủy về 0 để che lỗi; giữ lời hứa với khách và xử lý thu hồi/chứng từ qua quy trình có trách nhiệm.

### 6.2. Quyền giữ không phải hàng vật lý

Chấp thuận hủy trước xuất có thể cho phép giải phóng lượng còn giữ; nó không tạo thêm hàng vật lý. Quyền giữ đã chuyển sang phân bổ thực hiện phải được dừng hoặc trả đúng phần trước khi bán lại. Với quyền cha/con, không giải phóng cả cha lẫn các phân bổ con như các khoản độc lập.

Một lệnh giải phóng gửi lại trả kết quả của cùng tác động. Nếu phản hồi mất, cần đối chiếu quyền nguồn thay vì cộng lại khả dụng. Khách khác đã được giữ sau khi quyền cũ thực sự giải phóng phải được bảo vệ trước bản tin chấp nhận cũ đến muộn.

### 6.3. Lượt mã cần chính sách riêng

Hủy có được trả lượt mã cho khách và hạn mức chung hay không phải được khai báo. Ca tham chiếu cho hoàn lượt mã khi hủy toàn bộ trước xuất; không mặc nhiên áp dụng cho mọi cửa hàng.

Phải tách:

- Giữ một lượt mã trong lúc chuẩn bị.
- Ghi nhận lượt đã dùng khi chấp nhận.
- Quyền hoàn lượt khi hủy theo chính sách.
- Tác động thực tế đã hoàn lượt hay chưa.

Yêu cầu hủy được gửi lại không tạo thêm một lượt mới. Một đơn từng được chấp nhận rồi hủy giữ lịch sử dùng và hoàn mã; không xóa lịch sử để giả vờ mã chưa từng được chạm tới.

### 6.4. Hủy cam kết không phải hoàn tiền

| Sự thật tiền | Công việc sau khi hủy đã có hiệu lực | Không được làm |
| :--- | :--- | :--- |
| Chưa có khoản thu, chưa khởi tạo trả tiền | Không tạo nghĩa vụ hoàn tiền giả | Báo đã hoàn một số tiền khách chưa bị thu |
| Chỉ có quyền cho phép thu chưa dùng | Dừng/hủy quyền thu theo khả năng và đối chiếu | Gọi khoản được giữ trên thẻ là hoàn một khoản đã thu |
| Đã thu thành công | Xác lập nghĩa vụ hoàn theo phạm vi và chính sách | Đổi đơn thành đã hủy rồi bỏ quên tiền |
| Kết quả chưa rõ | Dừng tác động mới có thể gây thu thêm; đối chiếu | Coi thời gian chờ là bằng chứng chưa thu |
| Thu thành công được xác minh sau hủy | Liên kết khoản thu vào nghĩa vụ xử lý sau hủy | Tự mở lại đơn hoặc giành quyền hàng của khách khác |
| Hoàn đang chờ/chưa rõ | Giữ hạn mức cho cùng nghĩa vụ và kiểm tra kết quả | Tạo thêm khoản hoàn độc lập vì khách bấm lại |

Chấp thuận hủy có thể được hiển thị trong khi đang chờ xác minh tiền, nếu chính sách cho phép. Câu hiển thị phải giữ đúng giới hạn: “Đơn đã hủy; đang kiểm tra giao dịch thanh toán”, không phải “Bạn chắc chắn chưa bị trừ tiền”.

## 7. Hợp đồng dữ liệu và phản hồi cần bàn giao

### 7.1. Bộ thông tin tối thiểu

| Nhóm | Thông tin cần có | Lý do nghiệp vụ |
| :--- | :--- | :--- |
| Nhận diện | Lần xác nhận, yêu cầu tạo, yêu cầu hủy, đơn nếu có | Nối được trước và sau khi có mã đơn |
| Nội dung nền | Phiên bản mua, dòng/lượng, giá và điều kiện khách chấp nhận | Không dùng giỏ hiện tại để xét lại yêu cầu cũ |
| Phạm vi hủy | Toàn bộ hay phần nào, lượng, đơn vị, người có quyền | Không giải phóng hoặc hoàn sai phần |
| Quyết định | Mã quyết định, loại, nền và phiên bản hiệu lực, lý do | Giải thích chấp nhận trước hay dừng trước |
| Tác động | Quyền hàng, công việc kho, lượt mã, nguồn tiền, nghĩa vụ hoàn | Không chỉ có một nhãn cuối |
| Tiến độ | Đang chờ, đã thành công, lỗi cuối hoặc chưa rõ cho từng công việc | Phân biệt chưa xong với cần làm lại |
| Truy vết | Chủ thể, thời điểm có thẩm quyền, tham chiếu quyết định thay thế | Giải quyết khiếu nại và bản tin đến muộn |

Không lưu thông tin thẻ đầy đủ hoặc bí mật xác thực vào nhật ký nghiệp vụ. Nhân viên chỉ cần tham chiếu và trạng thái đủ xử lý; quyền xem chi tiết phải theo nhiệm vụ.

### 7.2. Phản hồi gốc và trạng thái hiện tại

Lần gửi lại `CREATE-236` sau khi đơn đã hủy có thể trả bằng chứng “lần mua từng được chấp nhận thành `O-236`” cùng trạng thái hiện tại “đã hủy theo `CD-236`”. Không nên sửa kết quả tạo thành “chưa từng thành công”, cũng không hiển thị “đã xác nhận, chuẩn bị giao” mà bỏ qua quyết định hủy.

Tương tự, phát lại yêu cầu hủy trả quyết định hủy cũ; tiến độ hoàn có thể mới hơn. Đây là hai lớp thông tin: **quyết định của yêu cầu** và **tình hình hiện tại của hồ sơ**.

### 7.3. Phân biệt kết quả cuối và kết quả chưa xác định

Với một yêu cầu, các kết luận phải có ý nghĩa rõ:

- **Đã chấp thuận dừng trước chấp nhận:** không có cam kết bán cho lần mua đó; còn tác động chuẩn bị thì xử lý và theo dõi riêng.
- **Đã hủy sau chấp nhận:** có bằng chứng chấp nhận trước đó, cam kết hiện tại đã bị hủy đúng phạm vi.
- **Không thể tự hủy:** cam kết vẫn có hiệu lực trừ khi có quyết định khác; trả lý do và luồng tiếp theo.
- **Đang xác minh:** chưa hứa kết luận; cung cấp mã theo dõi và không yêu cầu khách tự tạo lần mua mới để tìm câu trả lời.
- **Xung đột dữ kiện:** nội dung không tương đương với yêu cầu đã ghi nhận; không áp dụng nội dung mới âm thầm.

## 8. Ví dụ hoàn chỉnh: phản hồi chấp nhận và hủy đi chéo nhau

### 8.1. Dữ kiện và chính sách của ca

Các mã và số tiền dưới đây là dữ liệu giả định phục vụ học tập, không phải quy định chung của một nền tảng.

Khách xác nhận lần mua `PI-236`, bản mua `v7`, gồm:

| Dòng | Hàng | Lượng | Đơn giá trước giảm | Giảm phân bổ cả dòng | Giá trị hàng sau giảm |
| :--- | :--- | ---: | ---: | ---: | ---: |
| L1 | Đèn bàn D | 2 | 240.000 | 48.000 | 432.000 |
| L2 | Giá đỡ G | 1 | 160.000 | 16.000 | 144.000 |
| Tổng | Ba đơn vị | 3 | 640.000 tiền hàng | 64.000 | 576.000 |

Phí giao một lần cho toàn đơn là 20.000 đồng. Tổng khách xác nhận là **596.000 đồng**. Mỗi đèn có giá trị sau phân bổ 216.000 đồng; giá đỡ là 144.000 đồng. Không có thuế hoặc phụ phí tách thêm trong ca.

Chính sách giả định:

- Ca chọn mô hình chấp nhận đơn khi hàng, giá và quyền ưu đãi đã được bảo vệ, còn kết quả tiền có thể đang chờ xác minh; chỉ được bàn giao sau khi thu tiền đã được xác minh và cam kết vẫn hiệu lực. Không áp dụng ngầm mô hình này cho cửa hàng chỉ chấp nhận sau khi thu thành công.
- Quyền hàng `H-D` giữ 2 đèn và `H-G` giữ 1 giá đỡ cho đúng `PI-236`.
- Một lượt `V-236` giữ quyền dùng mã giảm 64.000; khi chấp nhận chuyển thành lượt đã dùng, không trừ thêm một lượt.
- Nếu dừng hợp lệ chốt trước chấp nhận, không chấp nhận lần mua này nữa.
- Nếu đã chấp nhận mà chưa chốt bàn giao bất kỳ phần nào, khách được hủy toàn bộ. Hủy toàn bộ trước xuất được hoàn cả phí giao 20.000 và một lượt mã.
- Quyết định hủy không phải đợi tiền hoàn xong; tiền có luồng nghĩa vụ riêng.
- Nếu đã bàn giao, không tự hủy toàn bộ qua nút này; chuyển yêu cầu sang xử lý phù hợp và thông báo rõ, không tự gọi đó là trả hàng đã thành công.
- Trong phép đối chiếu nguồn của ca chính, hàng đều còn đạt chất lượng, không có nhập, xuất, cách ly hay thay đổi mức dự phòng ngoài những sự kiện đã nêu; vì vậy giải phóng quyền còn hiệu lực làm khả dụng tăng đúng lượng tương ứng.

### 8.2. Diễn tiến chính: chấp nhận chốt trước, rồi hủy hợp lệ

Các mốc T0–T8 là thứ tự bằng chứng nghiệp vụ của ca, không phải đồng hồ thiết bị.

| Mốc | Bằng chứng | Quyết định hoặc tác động | Kết quả đúng |
| :--- | :--- | :--- | :--- |
| T0 | Khách xác nhận `PI-236/v7` | Tiếp nhận `CREATE-236` | Chưa gọi là cửa hàng đã nhận bán |
| T1 | `H-D=2`, `H-G=1`, lượt mã giữ thành công | Đủ điều kiện chuẩn bị; có một lần thử trả tiền `PAY-236` | Không có hai bộ giữ do mạng gửi lại |
| T2 | Cửa quyết định chấp nhận chưa thấy yêu cầu dừng có hiệu lực | Chốt `AC-236`, tạo cam kết `O-236/c1` | Đơn đã được chấp nhận; phản hồi về khách bị mất |
| T3 | `CANCEL-236` tới cửa quyết định, nhắm đúng lần mua, khách có quyền | Đọc `c1`, xác minh chưa chốt bàn giao | Không từ chối chỉ vì mã đơn chưa tới thiết bị khách |
| T4 | Toàn đơn còn hủy được | Chốt `CD-236`, cam kết `c2` hủy L1×2 và L2×1 | Không còn nghĩa vụ giao cho khách theo đơn này |
| T5 | Dừng công việc kho đã xác nhận, không có chứng từ xuất | Giải phóng đúng H-D×2, H-G×1; hoàn lượt mã một lần | Khả dụng tăng 2 đèn và 1 giá đỡ; vật lý không tăng |
| T6 | Kết quả `PAY-236` trước đó chưa rõ, nay xác minh khoản `CH-236` thu 596.000 thành công | Ghi một khoản thu; tạo nghĩa vụ hoàn `RO-236` 596.000 theo CD-236 | Đơn vẫn hủy; không khôi phục giữ hàng |
| T7 | Lệnh hoàn `RF-236` được gửi, kết quả đang chờ | Giữ hạn mức hoàn 596.000 cho RO-236 | Không tạo thêm RF khác khi khách gửi lại hủy |
| T8 | `RF-236` thành công; thông báo lặp tới sau | Ghi hoàn thành công đúng một lần | Thu 596.000, hoàn 596.000, thu ròng 0 |

Trong trải nghiệm khách, thời điểm bấm hủy có thể trước lúc họ nhìn thấy thông báo xác nhận. Điều đó không chứng minh việc hủy có hiệu lực trước `AC-236`. Hồ sơ phải giải thích được thứ tự T2 → T4 mà không buộc khách nhớ mã đơn chưa từng nhận.

### 8.3. Bản bàn giao cuối của ca chính

| Phạm vi | Kết quả cuối | Bằng chứng phải truy được |
| :--- | :--- | :--- |
| Lần mua | Một PI-236/v7; không có lần mua mới do gửi lại | CREATE-236, dấu vân tay nội dung |
| Cam kết | O-236 từng chấp nhận c1; hiện hủy toàn bộ ở c2 | AC-236, CD-236 |
| Lượng | Chấp nhận 3, hủy 3, bàn giao 0 | L1×2, L2×1, xác minh dừng kho |
| Giữ nguồn | Hai quyền được giải phóng đúng lượng, không nhân đôi | H-D, H-G, tác động nhả theo CD-236 |
| Ưu đãi | Một lượt dùng, một lượt hoàn theo chính sách | V-236, căn cứ hủy |
| Tiền | Một khoản thu 596.000, một khoản hoàn 596.000, thu ròng 0 | CH-236, RO-236, RF-236 |
| Thông tin | Khách thấy đã hủy, sau đó đã hoàn; không thấy chuẩn bị giao từ phản hồi cũ | Phiên bản c2 và trạng thái tiền mới nhất |

Bản JSON nghiệp vụ minh họa không chứa bí mật thanh toán:

```json
{
  "purchase_intent_id": "PI-236",
  "confirmed_purchase_version": "v7",
  "order_id": "O-236",
  "acceptance_decision_id": "AC-236",
  "cancellation_request_id": "CANCEL-236",
  "cancellation_decision_id": "CD-236",
  "effective_commitment_version": "c2",
  "commercial_state": "CANCELLED_ALL",
  "accepted_quantity": 3,
  "cancelled_quantity": 3,
  "handed_over_quantity": 0,
  "stock_release_state": "COMPLETED",
  "promotion_restore_state": "COMPLETED",
  "captured_amount_vnd": 596000,
  "refund_obligation_id": "RO-236",
  "refunded_amount_vnd": 596000,
  "refund_pending_amount_vnd": 0,
  "net_collected_amount_vnd": 0
}
```

Không thể dùng bản tóm tắt này thay sổ chứng từ. Nó phải nối được tới dòng lượng, quyền nguồn và từng giao dịch. Nếu chỉ giữ các số cuối, hai lần giải phóng sai có thể bị che bởi một điều chỉnh bù sau đó.

### 8.4. Bốn lựa chọn thiết kế và lý do

1. **Hủy theo lần mua trước khi biết mã đơn:** phục vụ đúng ý định “dừng việc vừa xác nhận”, không ép khách tạo thêm đơn để tìm đơn cũ; phạm vi xác thực ngăn hủy nhầm lần mua khác.
2. **Giữ cả c1 và c2:** chấp nhận rồi hủy là lịch sử có thật. Xóa c1 làm mất căn cứ chuyển lượt mã, tạo việc kho và nghĩa vụ tiền.
3. **Tách hủy khỏi thu/hoàn:** kết quả thanh toán tới muộn không làm đổi lại quyền bán; tiền vẫn được xử lý đầy đủ qua một nghĩa vụ có tham chiếu.
4. **Dừng phần thực hiện trước khi mở lại nguồn bán:** nếu kho vẫn có thể xuất theo công việc cũ, giải phóng ngay chỉ bằng nhãn hủy có thể bán cùng hàng cho khách khác.

### 8.5. Nhánh độc lập A: dừng chốt trước chấp nhận

Quay lại cùng dữ kiện đầu, nhưng cửa quyết định ghi nhận `CANCEL-236` hợp lệ trước `AC-236`. Đây là nhánh thay thế, không cộng vào ca chính.

Kết quả phải là dừng lần mua trước chấp nhận. Yêu cầu tạo gửi lại không tạo cam kết `c1`. Nếu đã có mã hồ sơ nháp, có thể giữ nó để theo dõi, nhưng không đưa vào số đơn được chấp nhận rồi hủy. H-D và H-G đã giữ thì giải phóng theo căn cứ dừng đúng một lần; lượt mã đang giữ thì trả giữ theo chính sách. Nếu chưa có khoản thu thì không tạo hoàn giả.

Nếu khoản thu thật 596.000 vẫn được xác minh sau đó, lần mua vẫn không được chấp nhận. Phát sinh nghĩa vụ hoàn khoản thu không còn cam kết phục vụ, không phục hồi quyền hàng cũ. Phải giải thích “lần đặt được dừng, khoản thu phát sinh đang được hoàn” thay vì phủ nhận bằng chứng tiền.

### 8.6. Nhánh độc lập B: có bằng chứng bàn giao trước điểm quyết định hủy

Giả sử chấp nhận đã chốt, rồi toàn bộ hàng thực sự đã bàn giao hợp lệ trước khi cửa hủy đánh giá. Chính sách ca không cho tự hủy toàn bộ ở mốc đó. Kết quả yêu cầu hủy là không thể tự hủy; đơn và lượng giữ/xuất không bị trả về vì một nút bấm.

Khách phải được biết phần nào đã bàn giao và được hướng tới quy trình chặn giao hoặc trả phù hợp nếu có. Không gọi quy trình đó là đã hoàn tất. Nếu màn hình trước đó hứa đã hủy trong khi bằng chứng bàn giao có trước và bị bỏ sót, đó là ngoại lệ cần người chịu trách nhiệm xử lý, không được âm thầm đảo lời hứa với khách.

## 9. Phục hồi khi mất phản hồi, lệch phiên bản hoặc có tác động đi trước

### 9.1. Mất phản hồi hủy

Sau khi gửi `CANCEL-236`, khách mất kết nối. Khi họ mở lại, không nên yêu cầu gửi một mã hủy mới với phạm vi tự suy lại từ giỏ. Tra theo cùng lần mua và yêu cầu để biết quyết định đã có hay chưa.

- Đã chốt CD-236: trả quyết định cũ cùng tiến độ hiện tại; không chạy lại giải phóng/hoàn.
- Mới tiếp nhận: hiển thị đang xử lý; không báo “chưa gửi, thử đặt lại”.
- Chưa có bằng chứng tiếp nhận có thẩm quyền: cho gửi lại cùng định danh và nội dung; không bảo đảm đã hủy trước khi có kết luận.
- Có hai mã hủy cùng một phạm vi: nhận diện cam kết đã chấm dứt, không tạo hai bộ tác động.

### 9.2. Phản hồi chấp nhận cũ tới sau hủy

`AC-236/c1` tới thiết bị sau `CD-236/c2`. Thiết bị và các bên xử lý không được coi bản tin mới nhận là phiên bản thương mại mới hơn. Khách cần xem trạng thái hiện tại theo c2; lịch sử c1 vẫn có thể hiện dưới dạng sự kiện quá khứ.

Kho nhận lại công việc gắn c1 phải kiểm tra hiệu lực trước tác động không thể đảo dễ dàng. Nếu công việc đã xảy ra thật, ghi bằng chứng và mở ngoại lệ, không xóa bản tin để làm lịch sử “đẹp”.

### 9.3. Yêu cầu hủy đến trước thông tin tạo ở một kênh

Một điểm tiếp nhận có thể thấy hủy trước khi thấy thông tin tạo. Cần giữ một dấu dừng gắn đúng lần mua hoặc chuyển xác minh tới nơi có thẩm quyền theo chính sách. Không dùng sự vắng mặt tại bản sao để kết luận lần mua không tồn tại vĩnh viễn.

Dấu dừng cũng không được là lệnh vô hạn nhắm mọi lần mua sau. Phải có chủ thể, phạm vi, căn cứ, quy tắc lưu và cách nhận diện lại các bản gửi cũ khi phản hồi chi tiết không còn. Hết thời hạn giữ phản hồi không tự biến yêu cầu tạo cũ thành mua mới.

### 9.4. Một phần việc kho đã phát sinh nhưng chưa rõ kết quả

Nếu yêu cầu dừng kho mất phản hồi, chưa đủ căn cứ bán lại lượng đó. Cần trạng thái đang đối chiếu theo lượng và nguồn, cùng người chịu trách nhiệm và điều kiện đóng. Các phần đã xác minh an toàn có thể xử lý theo chính sách; không lấy thiếu thông tin một kiện làm lý do giả định toàn đơn an toàn.

Khách không phải tự đi kiểm tra kho. Thông điệp cần cho biết quyết định hủy đã có hay chưa, phần nào đang được xác minh và cửa hàng sẽ tiếp tục xử lý bằng mã theo dõi nào.

## 10. Giao diện khách, thao tác nhân viên và thông báo

### 10.1. Màn hình cần thể hiện điều khách có thể dựa vào

| Tình trạng | Cách diễn đạt phù hợp | Cách diễn đạt gây hiểu sai |
| :--- | :--- | :--- |
| Đã nhận yêu cầu, chưa có quyết định | “Đã nhận yêu cầu dừng lần đặt; đang kiểm tra kết quả” | “Đã hủy thành công” |
| Dừng trước chấp nhận | “Lần đặt đã được dừng, không có cam kết giao cho lần này” | “Đơn bị xóa, mọi giao dịch đều chưa xảy ra” |
| Hủy sau chấp nhận, tiền chưa rõ | “Đơn đã hủy; đang kiểm tra thanh toán” | “Chắc chắn bạn chưa bị trừ tiền” |
| Hủy và đã xác lập hoàn | “Đơn đã hủy; khoản hoàn 596.000 đang xử lý” | “Đã hoàn” khi mới gửi lệnh |
| Hủy bị từ chối theo mốc thực hiện | “Không thể tự hủy vì phần hàng đã bàn giao; xem hướng xử lý” | Để nút quay vô hạn hoặc tự chuyển thành hoàn một phần |
| Bản tin xác nhận cũ tới muộn | Hiện trạng thái hiện tại đã hủy, lịch sử từng chấp nhận | Bật lại nút theo dõi giao như đơn còn hiệu lực |

Chặn nút trên giao diện chỉ cải thiện trải nghiệm, không thay kiểm soát ở điểm quyết định. Khách có hai tab, nhân viên có phiên làm việc cũ, và mạng có thể gửi lại dù nút đã bị vô hiệu hóa.

### 10.2. Nhân viên cần thấy căn cứ chứ không chỉ kết luận

Màn hình hỗ trợ nên trả lời được:

- Đây là yêu cầu dừng trước chấp nhận hay hủy sau chấp nhận?
- Phạm vi khách yêu cầu có đúng toàn bộ lần mua này không?
- Quyết định chấp nhận/hủy dựa trên phiên bản và bằng chứng nào?
- Có công việc kho chưa rõ, quyền nguồn chưa nhả hoặc khoản thu muộn không?
- Nghĩa vụ hoàn bao nhiêu, phần đang xử lý bao nhiêu, phần thành công bao nhiêu?
- Thao tác được phép tiếp theo là tra kết quả, tiếp tục cùng nghĩa vụ hay cần phê duyệt mới?

Không đặt nút “làm lại toàn bộ” để nhân viên giải quyết mọi lỗi. Mỗi thao tác phải chỉ rõ tác động còn thiếu và không lặp phần đã thành công.

### 10.3. Thông báo không thay quyết định

Thư xác nhận có thể đã được xếp gửi trước khi hủy chốt. Thiết kế cần cho phép nội dung gắn đúng phiên bản hoặc bỏ bản tin đã hết ý nghĩa, theo hợp đồng thông báo. Nếu một thư cũ vẫn được gửi, trang tra cứu hiện tại phải giải thích đơn đã hủy; không dùng việc thư được gửi làm căn cứ mở lại đơn.

Không khẳng định mọi kênh đều có thể thu hồi thư đã phát. Tiêu chí khả thi là không phát sinh thêm cam kết hay tác động hàng/tiền từ thông báo, đồng thời giảm tối đa nội dung mâu thuẫn và cung cấp trạng thái hiện tại đáng tin cậy.

## 11. Tiêu chí nghiệm thu theo kết quả nghiệp vụ

Các ca dưới đây dùng chính sách và dữ kiện của bài. Khi áp dụng thật, thay bằng chính sách đã thống nhất, không chỉ đổi tên trạng thái.

| # | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| 1 | PI-236/v7 chưa được chấp nhận; dừng hợp lệ chốt trước | CREATE-236 tới sau hoặc được gửi lại | Không tạo cam kết bán cho PI-236; trả kết luận dừng có căn cứ |
| 2 | AC-236/c1 đã chốt, chưa bàn giao | CANCEL-236 được quyết định | Hủy đúng toàn bộ L1×2, L2×1 ở c2; giữ lịch sử c1 |
| 3 | Thiết bị chưa nhận mã O-236 nhưng có PI-236 hợp lệ | Khách yêu cầu hủy lần mua đó | Không từ chối chỉ vì khách chưa biết mã đơn |
| 4 | Khách không có quyền với lần mua | Gửi yêu cầu hủy hoặc tra kết quả | Không thay đổi đơn và không tiết lộ thông tin ngoài quyền |
| 5 | CANCEL-236 đã được quyết định | Cùng mã, cùng nội dung được gửi lại | Trả quyết định cũ, không thêm hủy, giải phóng, hoàn mã hoặc nghĩa vụ hoàn |
| 6 | CANCEL-236 đã ghi toàn bộ đơn | Cùng mã đổi thành hủy một đèn | Trả xung đột; không ghi đè phạm vi cũ |
| 7 | Hai mã hủy khác nhau nhắm cùng toàn bộ cam kết đã hủy | Cả hai tới cửa quyết định | Tổng lượng hủy vẫn 3; chỉ một tập tác động theo căn cứ hiệu lực |
| 8 | Quyền giữ đã giải phóng theo CD-236 và khách khác đã giữ | Bản tin chấp nhận c1 tới muộn | Không phục hồi quyền cũ hoặc lấy quyền của khách khác |
| 9 | Có bằng chứng bàn giao hợp lệ trước quyết định hủy | Khách bấm hủy toàn bộ | Trả kết quả không thể tự hủy theo chính sách; không nhả lượng đã xuất |
| 10 | Chấp thuận hủy đã có nhưng công việc dừng kho chưa rõ | Tác vụ tăng khả dụng được đề nghị | Không mở lại nguồn bán khi chưa có căn cứ an toàn theo chính sách |
| 11 | Đơn đã hủy, PAY-236 chưa rõ | Xác minh CH-236 thu thành công 596.000 | Ghi thu một lần và nghĩa vụ hoàn 596.000; không mở lại đơn |
| 12 | Chỉ có quyền cho phép thu chưa dùng | Hủy được chấp thuận | Dừng/đối chiếu quyền thu, không tạo khoản hoàn của một thu chưa có |
| 13 | RF-236 đang xử lý 596.000 | Khách gửi lại hủy và nhân viên thử lại | Không tạo nghĩa vụ hoặc lệnh hoàn độc lập sử dụng lại cùng hạn mức |
| 14 | RF-236 đã thành công | Nhận thông báo thành công trùng cùng giao dịch | Tổng hoàn vẫn 596.000, thu ròng 0 |
| 15 | Thiết bị đã nhận c2 hủy | Nhận phản hồi c1 chấp nhận bị trễ | Trạng thái hiện tại không quay về chuẩn bị giao |
| 16 | PI-236 đã kết thúc hủy | Khách chủ động xác nhận mua lại giỏ giống hệt bằng PI mới | Xử lý lần mua mới theo nguồn/giá/quyền hiện tại, không kế thừa tự động giữ hay mã cũ |

Ngoài kết quả cuối, cần đối chiếu lịch sử tác động. “Tồn cuối trông đúng” chưa đủ nếu từng có một khoảng hai khách cùng được bảo vệ bằng cùng nguồn hoặc từng phát sinh hai khoản hoàn rồi phải thu lại.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Bản tin đến sau luôn thắng | Xác nhận cũ làm sống lại đơn đã hủy | Kiểm tra phiên bản và quyết định có hiệu lực của đúng phạm vi |
| Chỉ hủy bằng mã đơn đã về thiết bị | Khách không dừng được lần mua mất phản hồi | Gắn yêu cầu dừng với danh tính lần xác nhận mua, rồi ánh xạ đơn |
| Không thấy ở trang tra cứu là chưa có đơn | Hủy giả thành công trong khi đơn tiếp tục được tạo | Tra nguồn có thẩm quyền hoặc giữ trạng thái xác minh |
| Đánh dấu hủy ngay khi nhận yêu cầu | Khách tưởng không giao nhưng kho vẫn thực hiện hợp lệ | Tách tiếp nhận, quyết định và công việc hậu hủy |
| Hủy làm xóa lịch sử chấp nhận | Không giải thích được lượt mã, thu tiền và việc kho | Giữ quyết định c1, quyết định hủy c2 và quan hệ thay thế |
| Bấm lại tạo mã yêu cầu mới rồi chạy lại mọi tác động | Nhả tồn và hoàn tiền nhiều lần | Phát lại cùng yêu cầu; kiểm soát thêm tác động theo căn cứ và lượng |
| Cùng mã hủy nhưng sửa phạm vi âm thầm | Một số bên làm toàn đơn, bên khác chỉ một phần | So sánh nội dung tương đương, trả xung đột và dùng luồng thay đổi mới |
| Chỉ cần nhãn hủy là cộng khả dụng | Hàng vẫn ở công việc kho cũ mà đã bán lần nữa | Đối chiếu phần chưa xuất và xác nhận dừng theo chính sách |
| Thu thành công tới muộn thì mở lại đơn | Cướp nguồn đã cấp khách khác, bỏ qua quyết định hủy | Giữ hủy; xử lý khoản thu qua nghĩa vụ hoàn hoặc đối chiếu |
| Hủy và hoàn là cùng một trạng thái | Báo đã hoàn khi mới gửi lệnh hoặc phủ nhận khoản thu | Tách nghĩa vụ hoàn, lần thử và kết quả giao dịch |
| Dấu hủy áp dụng cho mọi đơn sau của khách | Khách không mua lại được hoặc bị hủy nhầm | Phạm vi dấu dừng theo đúng lần mua và chính sách lưu dấu vết |
| Chỉ kiểm tra số cuối | Tác động trùng tạm thời bị che bởi điều chỉnh bù | Nghiệm thu cả quyền hiệu lực, chứng từ và lịch sử theo căn cứ |

## Bài thực hành

Các bài dưới đây không cộng dồn dữ kiện với nhau hoặc với ca PI-236.

### Bài 1. Dừng đã chốt nhưng yêu cầu tạo tới sau

**Dữ kiện:** PI-A xác nhận 1 bình giá 180.000 và phí 20.000. Chưa có cam kết bán. Cửa có thẩm quyền chấp thuận dừng `STOP-A` trước khi nhận bản CREATE-A cuối cùng. Có một quyền giữ H-A×1; chưa có khoản thu và không có quyền mã. Hai bản CREATE-A cùng nội dung tới sau, rồi nhân viên hỏi có nên báo “đơn hủy đã hoàn 200.000” không.

**Đầu ra:** Nêu kết quả cho lần mua, lượng được giải phóng, số cam kết bán phát sinh và thông điệp tiền. Viết hai tiêu chí Cho trước–Khi–Thì bảo vệ bản gửi lại và một lần mua mới có chủ đích.

<details>
<summary>Tự đối chiếu bài 1</summary>

PI-A đã dừng trước chấp nhận nên số cam kết bán được chấp nhận là 0. H-A giải phóng một lần đúng 1 bình; tồn vật lý không tăng do giải phóng. Hai bản tạo gửi lại không làm hình thành cam kết mới hoặc tạo lại quyền giữ. Chưa thu thì số đã thu, số hoàn và nghĩa vụ hoàn đều 0; không báo đã hoàn 200.000.

Hai tiêu chí có thể là:

- Cho trước STOP-A đã có hiệu lực trên PI-A, khi CREATE-A cùng nội dung tới lại, thì kết luận vẫn dừng trước chấp nhận, không giữ hàng hoặc phát sinh giao dịch mới.
- Cho trước khách tự xác nhận mua lại bằng PI-A2, khi kiểm tra nguồn và giá hiện tại thành công, thì xử lý đây là lần mua riêng; không để dấu dừng PI-A tự chặn hoặc tự phục hồi quyền cũ.

Thông điệp phù hợp: lần đặt đã được dừng, không có đơn được chấp nhận và chưa ghi nhận khoản thu; mọi phản hồi phải dựa trên bằng chứng đã xác minh chứ không chỉ một màn hình tìm kiếm.

</details>

### Bài 2. Đã chấp nhận, được hủy nhưng khoản thu tới muộn

**Dữ kiện:** O-B đã chấp nhận 2 áo×250.000, giảm phân bổ mỗi áo 25.000 và phí 30.000, tổng 480.000 đồng. Hủy toàn bộ trước xuất được chấp thuận theo chính sách hoàn cả phí. Kho xác nhận chưa xuất, hai áo được giải phóng một lần. PAY-B đang chưa rõ; sau đó CH-B thu 480.000 được xác minh. Khách gửi lại cùng yêu cầu hủy ba lần. Một lệnh hoàn 480.000 đã gửi nhưng chưa rõ kết quả.

**Đầu ra:** Lập bảng cam kết–lượng–thu–nghĩa vụ hoàn–hoàn chờ. Nêu điều gì không được làm khi nhân viên muốn tạo lệnh hoàn mới. Tính thu ròng sau khi có bằng chứng hoàn thành công.

<details>
<summary>Tự đối chiếu bài 2</summary>

| Phạm vi | Kết luận |
| :--- | :--- |
| Cam kết | Từng chấp nhận, hiện hủy toàn bộ; không mở lại do tiền muộn |
| Lượng | Chấp nhận 2, hủy 2, xuất 0; giải phóng tổng 2 đúng một lần |
| Khoản thu | Một CH-B thành công 480.000 |
| Nghĩa vụ hoàn | Một nghĩa vụ 480.000 gồm hàng 450.000 và phí 30.000 |
| Hoàn chờ | 480.000 đang được lần thử chưa rõ sử dụng hạn mức |
| Hoàn thành công đã biết | Chưa xác minh nên không tự ghi 480.000 |

Ba lần gửi lại yêu cầu hủy không tạo ba nghĩa vụ. Không tạo lệnh hoàn độc lập bằng mã mới khi lần trước chưa rõ; cần tra kết quả hoặc phục hồi cùng nghĩa vụ theo hợp đồng. Nếu được xác minh thất bại cuối và không còn lần khác sử dụng quyền, có thể thực hiện lần thử thay thế đúng kiểm soát, không phải tạo quyền hoàn mới.

Sau khi hoàn thành công đúng một lần, thu 480.000 − hoàn 480.000 = thu ròng 0. Thông báo lặp không đổi phương trình. Trước lúc có kết quả hoàn, thu ròng thực tế đã xác minh không được báo 0 chỉ dựa trên nghĩa vụ.

</details>

### Bài 3. Bấm hủy trước trên điện thoại nhưng bàn giao có trước tại nguồn

**Dữ kiện:** Khách thấy đồng hồ máy hiển thị thao tác hủy lúc 10:01. Nguồn quyết định có bằng chứng O-C được chấp nhận ở c1, rồi kho bàn giao hợp lệ toàn bộ hàng, sau đó mới nhận yêu cầu hủy. Chính sách không cho tự hủy sau bàn giao. Ứng dụng có một bản dữ liệu cũ còn ghi chưa giao. Nhân viên đề xuất đổi đơn thành hủy để “đúng ý khách”, rồi cộng hàng về khả dụng.

**Đầu ra:** Phân biệt thứ tự trải nghiệm và thứ tự quyết định, nêu kết quả yêu cầu hủy, hành vi đối với tồn và hướng xử lý dành cho khách. Bổ sung nhánh nếu cửa hàng đã phát lời hứa hủy trước khi phát hiện bằng chứng.

<details>
<summary>Tự đối chiếu bài 3</summary>

Giờ trên điện thoại không đủ xác lập thứ tự có hiệu lực. Trong dữ kiện ca, bàn giao hợp lệ đã có trước điểm quyết định hủy, nên yêu cầu tự hủy bị từ chối theo chính sách hoặc chuyển quy trình xử lý được phép. Không ghi hủy thành công và không cộng lượng đã xuất về khả dụng; chỉ có hàng thực sự nhận lại, kiểm tra đạt và chứng từ phù hợp mới tạo nguồn bán theo chính sách.

Khách cần biết phần hàng đã bàn giao và cách yêu cầu chặn giao hoặc trả nếu cửa hàng hỗ trợ. Đề nghị xử lý không đồng nghĩa đối tác đã chặn hay khách đã trả thành công.

Nếu đã hứa hủy sai, giữ bằng chứng lời hứa, trạng thái và bàn giao; mở ngoại lệ có người chịu trách nhiệm xử lý quyền lợi. Không âm thầm đổi lịch sử thành “khách chưa từng được hứa hủy”, cũng không tạo hàng vật lý giả để làm hai bên số liệu khớp.

</details>

### Bài 4. Bàn giao quy tắc cho phản hồi tạo, hủy và mua lại

**Dữ kiện:** PI-D/v4 được chấp nhận thành O-D/c1 gồm 1 túi 400.000, giảm phân bổ 40.000 và phí 20.000, tổng 380.000. Yêu cầu C-D hủy toàn bộ được chấp thuận thành c2 khi chưa xuất. Phí được hoàn, lượt mã được trả theo chính sách. CH-D đã thu 380.000. Công việc giải phóng và trả lượt mã đều thành công một lần; nghĩa vụ hoàn RO-D đang chờ. Sau đó:

1. Phản hồi c1 tới thiết bị sau c2.
2. C-D cùng mã bị gửi lại với nội dung đổi thành hủy phí giao.
3. Nhân viên tạo C-D2 khác mã nhưng cũng hủy toàn đơn.
4. Khách chủ động xác nhận lần mua mới PI-D2, giá và tồn chưa kiểm tra.
5. Thông báo RF-D hoàn thành công 380.000 tới hai lần cho cùng giao dịch.

**Đầu ra:** Lập năm dòng xử lý, tính số tiền cuối, nêu hai lớp kết quả cần trả khi phát lại yêu cầu tạo và viết ba tiêu chí nghiệm thu bao phủ tồn, mã và tiền. Nội dung của yêu cầu số 2 chỉ có nghĩa “chỉ hủy phí giao”, không phải quyền sửa lại quyết định cũ.

<details>
<summary>Tự đối chiếu bài 4</summary>

| Tình huống | Kết quả cần giữ |
| :--- | :--- |
| c1 tới sau c2 | Không làm hiện tại quay lại đã xác nhận; có thể hiện c1 trong lịch sử |
| C-D đổi thành chỉ hủy phí | Trả xung đột nội dung, không thay phạm vi toàn đơn đã quyết định |
| C-D2 nhắm toàn đơn | Nhận diện cam kết đã hủy, không nhả hàng/hoàn lượt mã hoặc tạo nghĩa vụ mới |
| PI-D2 mua mới | Kiểm tra giá, hàng, quyền ưu đãi hiện tại và sự chấp nhận của khách; không tự kế thừa quyền cũ |
| RF-D lặp thành công | Ghi một giao dịch hoàn 380.000, đóng cùng RO-D khi đủ điều kiện |

Cuối ca O-D, thu 380.000, hoàn 380.000, thu ròng 0. Một lượt mã được hoàn và lượng 1 túi được giải phóng một lần. PI-D2 chưa có kết quả và không cộng vào các số của O-D.

Khi phát lại yêu cầu tạo, trả bằng chứng lần mua PI-D/v4 từng được chấp nhận thành O-D/c1 cùng trạng thái thương mại hiện tại c2 đã hủy. Không sửa lịch sử tạo thành thất bại và không giấu quyết định hủy bằng phản hồi cũ.

Ba tiêu chí mẫu:

- Cho trước C-D đã giải phóng 1 túi, khi C-D2 hủy lại cùng cam kết, thì lượng giải phóng cộng dồn vẫn 1, không tạo nguồn thứ hai.
- Cho trước một lượt mã đã được hoàn theo c2, khi phản hồi tạo c1 tới muộn, thì không trừ mã lại hoặc hoàn thêm lượt.
- Cho trước RF-D đã ghi thành công 380.000, khi nhận bản tin lặp cùng giao dịch, thì tổng hoàn vẫn 380.000 và không tạo nghĩa vụ hoàn độc lập.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai thông báo “chấp nhận thành công” và “hủy thành công” chưa đủ kết luận có lỗi cạnh tranh?
2. Khách chưa nhận mã đơn thì căn cứ nào giúp yêu cầu dừng nhắm đúng lần mua mà không hủy nhầm lần mua sau?
3. Tại sao chấp thuận hủy không luôn cho phép cộng ngay toàn bộ số lượng về khả dụng?
4. Một khoản thu được xác minh sau hủy có làm quyết định hủy mất hiệu lực không? Tiền cần được nối với gì?
5. Vì sao chống lặp theo mã yêu cầu vẫn chưa ngăn được mọi trường hợp giải phóng hoặc hoàn trùng?
6. Phát lại kết quả tạo sau hủy phải phân biệt hai lớp thông tin nào, và lớp nào quyết định công việc giao hiện tại?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Chúng có thể là chuỗi hợp lệ chấp nhận ở c1 rồi hủy ở c2. Chỉ khi hai kết luận loại trừ nhau cùng tuyên bố hiệu lực trên cùng phạm vi/phiên nền hoặc gây tác động trái quyết định mới có sai lệch cần phân loại; thời điểm nhận thông báo không đủ phân xử.
2. Dùng danh tính ổn định của lần xác nhận mua, nội dung và chủ thể có quyền, sau đó ánh xạ tới đơn nếu có. Mã giỏ hoặc mọi đơn gần thời điểm đó không đủ vì có thể bao gồm lần mua mới chủ đích với danh tính khác.
3. Nhãn hủy xác định cam kết thương mại, không chứng minh công việc kho đã dừng hoặc hàng chưa xuất. Phải đối chiếu phần lượng, quyền nguồn và bằng chứng an toàn; giải phóng quyền không tăng tồn vật lý, còn hàng đã ra khỏi kho cần quy trình nhận lại phù hợp.
4. Không. Khoản thu thật phải liên kết đúng lần mua, khoản thu nguồn và nghĩa vụ xử lý sau quyết định hủy. Theo chính sách ca, lập một nghĩa vụ hoàn tương ứng, không lấy quyền hàng của khách khác hoặc tự mở lại cam kết đã hủy.
5. Hai mã khác nhau vẫn có thể nhắm cùng một cam kết đã chấm dứt; đối tác cũng có thể phát nhiều thông báo cho cùng giao dịch. Cần bảo vệ thêm căn cứ nghiệp vụ, phạm vi lượng và hạn mức tiền để không dùng cùng quyền hai lần.
6. Kết quả của yêu cầu gốc chứng minh từng chấp nhận thành đơn nào; tình trạng hiện tại nêu phiên cam kết hiệu lực và tiến độ tác động mới nhất. Công việc giao phải kiểm tra hiệu lực hiện tại, không diễn lại việc giao từ phản hồi tạo cũ.

</details>

## Checklist nghiệm thu

- [ ] Yêu cầu hủy nhắm đúng lần xác nhận và chủ thể có quyền ngay cả khi thiết bị chưa có mã đơn.
- [ ] Chỉ rõ cửa có thẩm quyền, phiên nền và thứ tự quyết định cho chấp nhận cạnh tranh với dừng.
- [ ] Phân biệt tiếp nhận, dừng trước chấp nhận, hủy sau chấp nhận, từ chối và đang xác minh trên giao diện.
- [ ] Giữ lịch sử chấp nhận c1 và hủy c2, không sửa ngược thành chưa từng có cam kết.
- [ ] Gửi lại cùng mã/cùng nội dung trả quyết định gốc; cùng mã khác nội dung trả xung đột.
- [ ] Hai mã hủy cùng phạm vi không làm tăng tổng lượng hủy, giải phóng hoặc nghĩa vụ hoàn.
- [ ] Chỉ mở lại nguồn bán theo phần chưa xuất và bằng chứng dừng an toàn; không cộng tồn vật lý do nhả quyền.
- [ ] Lượt mã dùng và hoàn đúng chính sách, có căn cứ riêng và không tăng lượt từ phản hồi lặp.
- [ ] Thu muộn sau hủy không mở lại đơn; khoản thu được ghi một lần và nối nghĩa vụ tiền phải xử lý.
- [ ] Khoản hoàn chờ/chưa rõ giữ hạn mức; chỉ thử thay thế khi có bằng chứng thất bại cuối và quyền còn hợp lệ.
- [ ] Phản hồi c1 tới sau c2 không làm khách hoặc kho quay lại chuẩn bị giao; bằng chứng thực tế trái quyết định vào ngoại lệ.
- [ ] Ca O-236 đối chiếu hủy 3, giao 0, thu 596.000, hoàn 596.000 và thu ròng 0; bản xuất không chứa bí mật thanh toán.

## 12. Bản bàn giao để chốt quy tắc với các bên

Một đặc tả dùng được nên chốt năm câu hỏi trước khi vẽ đầy đủ màn hình:

1. Cửa nào quyết định lần mua đã được chấp nhận, và cái gì chứng minh việc dừng đã chốt trước cửa đó?
2. Sau chấp nhận, phần nào còn hủy được, ai quyết định, và khách có chấp thuận hủy một phần hay không?
3. Mỗi quyết định bảo vệ lượng, công việc kho, lượt mã và tiền như thế nào khi một hệ thống chưa trả lời?
4. Khi gửi lại hoặc nhận phản hồi cũ, kết quả gốc và tình hình hiện tại được trình bày ra sao mà không tạo tác động mới?
5. Hồ sơ được coi là xử lý xong khi những nghĩa vụ nào đã kết thúc; việc kết thúc thương mại khác đóng công việc tiền ở đâu?

Đầu ra cuối cần có ma trận chấp nhận–hủy, dữ liệu nhận diện, cửa quyết định, bản đồ tác động, thông điệp và tiêu chí kiểm thử theo các thứ tự có thể xảy ra. Không cần biến BA thành người chọn thuật toán khóa, nhưng phải đủ rõ để mọi cách triển khai đều không được tạo hai cam kết loại trừ nhau cho cùng phần hàng hoặc bỏ quên tiền sau một lời hứa hủy.

Điểm cốt lõi: **xác nhận và hủy gần như đồng thời phải trở thành một chuỗi quyết định giải thích được, không phải cuộc đua giữa hai nhãn giao diện**. Giữ đúng danh tính lần mua, phạm vi, lịch sử và bằng chứng tác động giúp người mua đổi ý mà hệ thống không tạo thêm đơn, hàng, lượt mã hoặc khoản hoàn ngoài quyền.

## Tài liệu tham khảo

1. [Shopify Help Center — Canceling orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/canceling-orders): Tra sự khác nhau giữa dừng xử lý đơn, hành động tiếp theo với thực hiện và tiền, cùng dấu vết hủy; không coi chính sách sản phẩm là quy tắc hủy bắt buộc cho mọi cửa hàng.
2. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds): Tra phân biệt hủy khoản trả tiền chưa hoàn tất với hoàn khoản thu thành công, các kết quả hoàn và trần tổng hoàn; dùng để tách quyết định hủy đơn khỏi sự thật tiền.
3. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra bảo vệ khi gửi lại và xử lý nội dung không tương đương; phân biệt hợp đồng theo phiên API, không dùng thời hạn khóa của nhà cung cấp thay cho lịch sử quyết định và kiểm soát quyền nghiệp vụ của cửa hàng.
