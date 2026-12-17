# Thực hành xử lý một người nhận có nhiều đơn từ các tài khoản khác nhau

> Trọng tâm là xử lý đúng từng cam kết mua khi nhiều người đặt hàng cho cùng một người nhận, không biến địa chỉ hoặc số điện thoại nhận hàng thành quyền sở hữu mọi đơn. Nguyên tắc cốt lõi: đối chiếu theo đơn, dòng hàng, phần lượng, kiện và giao dịch tiền; cùng người nhận không tự làm các đơn thành một giao dịch, cũng không cho phép bù tiền hoặc chuyển quyền giữa các tài khoản.

## Mục tiêu học tập

- Phân biệt một người nhận xuất hiện ở nhiều đơn với một người mua có nhiều tài khoản, một đơn bị gửi lại hoặc nhiều đơn cần gộp vận chuyển.
- Lập bảng liên kết người đặt, tài khoản, người thanh toán, người nhận, dòng đơn và kiện để không xử lý nhầm phần hàng.
- Tính tiền thực trả và số tiền được hoàn của một đơn vị hàng theo ưu đãi đã chốt trong đúng đơn gốc.
- Viết kết quả xử lý cho yêu cầu từ người nhận, yêu cầu chuyển tài khoản, hai người tranh sản phẩm cuối và thông báo gửi lại.
- Bàn giao bộ tiêu chí nghiệm thu chứng minh rằng giao nhận chung một nơi không gây lộ lịch sử mua, hoàn trùng hoặc sửa nhầm đơn của người khác.

## 1. Nhiệm vụ thực hành và ranh giới cần giữ

Cửa hàng Mây nhận được ba đơn hợp lệ từ hai tài khoản khác nhau, đều gửi cho Mai tại cùng một địa chỉ văn phòng. Trong ba đơn có hai đơn chứa cùng biến thể cốc. Mai nhận các kiện trong cùng một buổi rồi báo một chiếc cốc bị xước. Nhân viên chăm sóc khách hàng cần xác định: chiếc cốc thuộc đơn nào, ai được yêu cầu xử lý, số tiền nào có thể hoàn và những đơn nào phải giữ nguyên.

Sản phẩm bàn giao của bài gồm:

1. Bảng liên kết vai trò và đối tượng giao dịch của ba đơn.
2. Bản tính tiền ở cấp dòng, có phân bổ ưu đãi và phí riêng.
3. Nhật ký từ đặt hàng đến giao nhận, báo lỗi, chấp nhận trả và hoàn tiền.
4. Quy tắc quyết định khi không đủ bằng chứng về kiện, quyền hoặc kết quả tiền.
5. Tiêu chí nghiệm thu cho các nhánh có khả năng bị xử lý nhầm.

Đây là bài phân tích nghiệp vụ thương mại điện tử, không phải hướng dẫn hợp nhất hồ sơ khách hàng toàn doanh nghiệp hay thiết kế hệ thống xác thực. Tên, mã và số liệu đều là dữ liệu giả định. Các chính sách được nêu dưới đây chỉ có hiệu lực trong tình huống học tập, không phải quy định áp dụng cho mọi cửa hàng.

**Không được suy ra ngay từ câu “cùng người nhận”:** hai tài khoản thuộc cùng một người; người nhận biết giá quà tặng; người nhận được xem lịch sử mua của cả hai bên; các mã giảm giá đã bị lạm dụng; hay ba đơn nên được gộp rồi tính lại tiền. Mỗi kết luận đó cần một căn cứ và một quyết định nghiệp vụ riêng.

## 2. Bộ dữ kiện và chính sách đã chốt

### 2.1. Các chủ thể tham gia

| Chủ thể | Tài khoản và vai trò trong ca | Phạm vi có thể sử dụng trong bài |
|---|---|---|
| An | `AC-AN`, đặt và trả tiền cho `O-A101`, `O-A102` | Quản lý các đơn của An theo trạng thái cho phép |
| Bình | `AC-BINH`, đặt và trả tiền cho `O-B201` | Quản lý đơn của Bình; không được quản lý đơn An |
| Mai | Người nhận cả ba đơn theo lựa chọn của người đặt | Nhận đúng kiện, xác nhận tình trạng hàng và gửi báo cáo liên quan tới kiện đã được trao quyền |
| Vận hành Mây | Nhân viên được phân công theo công việc | Đối chiếu mã đơn, kiện và bằng chứng; không dùng việc xem được nội bộ làm lý do mở toàn bộ thông tin cho người hỏi |
| Dịch vụ thanh toán | Xử lý các giao dịch thu và hoàn được chỉ định | Cung cấp kết quả tiền của từng giao dịch; không quyết định thay cửa hàng đơn nào thuộc về ai |

Trong dữ liệu gốc, An và Bình đều chủ động chỉ định Mai làm người nhận tại cùng văn phòng. Cửa hàng có bằng chứng về lựa chọn đó trên từng đơn. Bài không cần công khai địa chỉ thật hoặc số điện thoại đầy đủ; dùng bí danh `REC-MAI` và `ADDR-VP` để theo dõi.

Bí danh này chỉ giúp đọc hồ sơ. Nó không thay thế bằng chứng quyền và không làm ba bản thông tin người nhận đã chốt trở thành một bản ghi được sửa đồng loạt. Nếu Mai thay địa chỉ trong một hồ sơ liên hệ, ba đơn không tự thay nơi giao.

### 2.2. Danh sách đơn và mã yêu cầu mua

| Đơn | Người đặt | Mã yêu cầu đặt | Người nhận | Tình trạng mở đầu của ca |
|---|---|---|---|---|
| `O-A101` | An, `AC-AN` | `REQ-A1` | `REC-MAI`, `ADDR-VP` | Được chấp nhận sau khi giữ đủ hàng |
| `O-B201` | Bình, `AC-BINH` | `REQ-B1` | `REC-MAI`, `ADDR-VP` | Được chấp nhận sau khi giữ đủ hàng |
| `O-A102` | An, `AC-AN` | `REQ-A2` | `REC-MAI`, `ADDR-VP` | Được chấp nhận khi An giữ được hũ trà cuối |

`REQ-A2` là một ý định mua mới của An, không phải bản gửi lại `REQ-A1`. Hai yêu cầu có mã riêng, nội dung riêng và kết quả chấp nhận riêng. Việc An có hai đơn cùng người nhận là hợp lệ trong ca này.

Bình có một yêu cầu độc lập `REQ-B2` cũng muốn mua hũ trà cuối. Nhánh này được mô tả ở mục 4: yêu cầu không giữ được hàng thì bị từ chối trước khi khởi tạo thu; nó không trở thành một đơn mua thành công thứ tư.

### 2.3. Giá, ưu đãi và thanh toán của từng đơn

Đơn giá đã là số tiền dùng để tính cho ví dụ; không có khoản thuế hoặc phụ phí khác cần cộng thêm. Mỗi đơn thu một lần toàn bộ số tiền phải trả. Phí giao ban đầu không được hoàn trong các nhánh trả một sản phẩm sau khi đã giao thành công của bài.

**Đơn `O-A101` của An:** mã `AN70` giảm cố định 70.000 đồng cho tiền hàng 700.000 đồng, được phân bổ theo tỷ lệ tiền hàng trước giảm. Điều kiện ưu đãi đã được xác nhận cho tài khoản An và nội dung đơn này.

| Dòng | SKU và lượng | Trước giảm | Giảm được phân bổ | Tiền hàng thực trả | Tiền hàng thực trả mỗi đơn vị |
|---|---|---:|---:|---:|---:|
| `A1` | 2 cốc xanh `COC-X` × 200.000 | 400.000 | 40.000 | 360.000 | 180.000 |
| `A2` | 1 khăn `KHAN-N` × 300.000 | 300.000 | 30.000 | 270.000 | 270.000 |
| **Tổng hàng** | | **700.000** | **70.000** | **630.000** | |

Cộng phí giao 20.000 đồng, An phải trả và đã được xác nhận thu **650.000 đồng** qua `PAY-A1`. Phần giảm 40.000 đồng của dòng `A1` chia đều cho hai chiếc cốc: mỗi chiếc giảm 20.000 đồng. Không lấy mã của đơn Bình để tính lại đơn An.

**Đơn `O-B201` của Bình:** mã `BINH30` giảm cố định 30.000 đồng cho tiền hàng 300.000 đồng, cũng phân bổ theo tỷ lệ trước giảm.

| Dòng | SKU và lượng | Trước giảm | Giảm được phân bổ | Tiền hàng thực trả |
|---|---|---:|---:|---:|
| `B1` | 1 cốc xanh `COC-X` × 200.000 | 200.000 | 20.000 | 180.000 |
| `B2` | 1 hộp quà `HOP-Q` × 100.000 | 100.000 | 10.000 | 90.000 |
| **Tổng hàng** | | **300.000** | **30.000** | **270.000** |

Cộng phí giao 20.000 đồng, Bình phải trả và đã được xác nhận thu **290.000 đồng** qua `PAY-B1`.

**Đơn `O-A102` của An:** một hũ trà `TRA-X` giá 150.000 đồng, không dùng ưu đãi, phí giao 20.000 đồng. Tổng đã thu là **170.000 đồng** qua `PAY-A2`.

Tổng ba khoản thu thành công là `650.000 + 290.000 + 170.000 = 1.110.000 đồng`. Đây là phép đối soát nội bộ cho bộ dữ kiện, không phải số tiền được phép hiển thị trên tài khoản của bất kỳ người nhận hoặc người mua nào không có quyền với cả ba đơn.

### 2.4. Các chính sách phục vụ việc xử lý sau mua

- Giá và phân bổ ưu đãi đã chốt được giữ làm căn cứ cho hậu mãi. Một sản phẩm được chấp nhận trả không làm thu hồi ưu đãi của phần giữ lại trong các nhánh của bài.
- Quyền dùng `AN70` và `BINH30` gắn với điều kiện đã nêu theo tài khoản và đơn tương ứng. Bộ dữ kiện không có giới hạn theo người nhận. Không tự bổ sung giới hạn theo người nhận chỉ vì Mai xuất hiện nhiều lần.
- Người đặt có quyền gửi yêu cầu trả thuộc đơn của mình. Mai được báo tình trạng kiện hoặc hàng trong phạm vi được trao, nhưng không tự có quyền sửa đơn, chọn tài khoản nhận hoàn hoặc xem lịch sử mua của An và Bình.
- Một yêu cầu trả phải chỉ rõ dòng và đơn vị hoặc phần lượng được xét. Lượng đã được dành cho yêu cầu đang xử lý cũng phải được tính, không đợi hoàn xong mới trừ quyền yêu cầu tiếp.
- Khoản hoàn được chấp nhận phải gắn với giao dịch thu gốc. Trong bài, hoàn theo phương thức gốc; người nhận không được thay bằng một số tài khoản gửi trong tin nhắn.
- Thông báo đã hoàn chỉ xuất hiện khi có bằng chứng hoàn thành. Phê duyệt hoàn, gửi yêu cầu hoàn và hoàn thành là các kết quả khác nhau.
- Mỗi đơn có kiện riêng; không gộp ba đơn thành một kiện trong luồng chính. Giao cùng địa điểm hoặc cùng chuyến không làm mất mã kiện và phạm vi hàng của từng đơn.

## 3. Lập bảng liên kết trước khi quyết định hành động

### 3.1. Bảng truy vết tối thiểu

| Đơn | Tài khoản có quyền quản lý | Dòng cần nhận diện | Kiện | Giao dịch thu | Phạm vi xác nhận của Mai |
|---|---|---|---|---|---|
| `O-A101` | `AC-AN` | `A1`: 2 `COC-X`; `A2`: 1 `KHAN-N` | `K-A101` | `PAY-A1`, 650.000 | Tình trạng nhận của 2 cốc và 1 khăn trong kiện này |
| `O-B201` | `AC-BINH` | `B1`: 1 `COC-X`; `B2`: 1 `HOP-Q` | `K-B201` | `PAY-B1`, 290.000 | Tình trạng nhận của 1 cốc và 1 hộp trong kiện này |
| `O-A102` | `AC-AN` | `A3`: 1 `TRA-X` | `K-A102` | `PAY-A2`, 170.000 | Tình trạng nhận của hũ trà trong kiện này |

Một chiếc cốc có cùng SKU có thể nằm ở `A1` hoặc `B1`. Bằng chứng “Mai có một cốc xanh bị xước” chưa đủ để chọn đơn hoàn tiền. Cần đối chiếu kiện, dòng và phần lượng; nếu hàng đã bị trộn và chưa xác định được nguồn, ghi báo cáo đang xác minh thay vì chọn ngẫu nhiên đơn có giá cao hơn hoặc đơn mới nhất.

Việc dùng mã kiện trong bài không có nghĩa mã kiện trần là bí mật đủ mạnh để cấp quyền. Mã giúp định vị đối tượng; bằng chứng người hỏi được phép thao tác với đối tượng đó phải được kiểm tra riêng theo cơ chế của cửa hàng.

### 3.2. Các quan hệ không được đồng nhất

| Quan hệ được quan sát | Có thể kết luận gì? | Chưa thể kết luận gì? |
|---|---|---|
| Hai đơn cùng tên, điện thoại và địa chỉ nhận | Có ứng viên liên quan cho việc tổ chức giao nhận hoặc xác minh | Hai tài khoản cùng chủ, một đơn bị trùng hoặc có quyền xem chéo |
| Hai yêu cầu thuộc cùng người đặt nhưng mã khác | Có hai hồ sơ yêu cầu cần đối chiếu | Luôn là hai lần mua mới hoặc luôn là gửi lại; phải đối chiếu hợp đồng chốt và nội dung |
| Hai bản tin có cùng mã yêu cầu, cùng chủ thể và cùng nội dung | Có căn cứ xử lý như lần gửi lại trong phạm vi đã định | Được bỏ kiểm tra quyền hoặc gộp yêu cầu của tài khoản khác |
| Hai đơn chứa cùng SKU | Có hàng cùng biến thể trong nhiều phạm vi giao dịch | Được dùng lượng hoặc quyền hoàn của đơn này cho đơn kia |
| Người nhận đã xác nhận một kiện | Có bằng chứng nhận trong đúng phạm vi kiện | Mọi kiện gửi cùng nơi đều đã nhận đủ và không còn quyền báo thiếu |
| Có một địa chỉ hoàn được nhập khi gửi yêu cầu | Có thông tin để kiểm tra theo luồng hoàn | Được thay nơi nhận tiền hoặc đổi người được quyền yêu cầu hoàn |

Khóa nghiệp vụ của việc nhận đơn, giữ hàng, xử lý gửi lại và hoàn tiền phải theo phạm vi của hành động. Không dùng một khóa chung “điện thoại người nhận” để giải mọi bài toán.

### 3.3. Ma trận hành động theo vai trò

| Hành động | An | Bình | Mai trong phạm vi được trao | Nhân viên theo phân công |
|---|---|---|---|---|
| Xem chi tiết và giá `O-A101` | Có | Không | Không mặc nhiên; chỉ thông tin cần thiết cho việc nhận | Theo quyền công việc |
| Xem chi tiết và giá `O-B201` | Không | Có | Không mặc nhiên | Theo quyền công việc |
| Xác nhận đã nhận `K-A101` | Theo khả năng và chính sách xác nhận | Không thay Mai xác nhận chỉ vì có đơn cùng nơi | Có khi được trao phạm vi này | Ghi nhận bằng chứng, không tự giả làm khách |
| Báo một cốc trong `K-A101` bị xước | Có thể gửi yêu cầu từ đơn | Không sửa `O-A101` | Có thể báo tình trạng, chưa tự quyết khoản hoàn | Định vị và chuyển đúng hồ sơ xử lý |
| Yêu cầu trả một cốc thuộc `A1` | Có trong điều kiện bài | Không | Cần quyền bổ sung nếu muốn thay người đặt gửi yêu cầu chính thức | Xét bằng chứng và chính sách đã chốt |
| Yêu cầu hoàn cốc `A1` sang tài khoản của Mai | Không theo chính sách ví dụ | Không | Không | Không đổi phương thức hoàn chỉ vì cùng người nhận |
| Sửa địa chỉ nhận cho cả ba đơn | Không có quyền với đơn Bình | Không có quyền với đơn An | Không có quyền chung chỉ từ tư cách người nhận | Phải xét từng đơn, trạng thái và thẩm quyền |

“Không” trong bảng là kết quả của chính sách ca này, không phải tuyên bố rằng cửa hàng không bao giờ được xây dựng cơ chế ủy quyền. Nếu có ủy quyền, cần xác định chính xác hành động, đơn, thời hạn và điều kiện; không chuyển thành quyền toàn tài khoản.

## 4. Chấp nhận nhiều lần mua nhưng không bán vượt hàng

Trước khi ba đơn được chấp nhận, lượng khả dụng của bộ dữ kiện là: 3 `COC-X`, 1 `KHAN-N`, 1 `HOP-Q` và 1 `TRA-X`. Tất cả là lượng sẵn sàng phân bổ cho ca, chưa bị giữ ở nơi khác. Không có nguồn bổ sung và không bán vượt lượng.

| Kết quả giữ | `COC-X` | `KHAN-N` | `HOP-Q` | `TRA-X` |
|---|---:|---:|---:|---:|
| `O-A101` | 2 | 1 | 0 | 0 |
| `O-B201` | 1 | 0 | 1 | 0 |
| `O-A102` | 0 | 0 | 0 | 1 |
| **Tổng phân bổ hợp lệ** | **3** | **1** | **1** | **1** |

An và Bình cùng gửi yêu cầu độc lập để mua hũ trà cuối: `REQ-A2` và `REQ-B2`. Trong luồng chính, `REQ-A2` giữ được hũ trà trước theo cơ chế kiểm soát của hệ thống. `REQ-B2` nhận kết quả không đáp ứng, không giữ thêm hũ trà và không khởi tạo thu tiền. Bài không dùng cùng người nhận làm căn cứ chọn An thắng; kết quả phải do quyền giữ tài nguyên thực tế quyết định.

Hai loại chống lặp cần tách riêng:

- An gửi lại `REQ-A1` với cùng nội dung do mất phản hồi: trả kết quả `O-A101`, không tạo đơn thứ hai hoặc giữ thêm hai chiếc cốc.
- An chủ động gửi `REQ-A2` cho sản phẩm khác: xử lý như ý định mua riêng; không từ chối chỉ vì đã tồn tại một đơn của An gửi cho Mai.

Nếu Bình dùng lại cùng một chuỗi mã như An, không được trả chi tiết đơn của An. Phạm vi nhận diện phải bao gồm chủ thể hoặc ngữ cảnh được kiểm soát. Nếu một chủ thể dùng lại cùng mã nhưng đổi nội dung, kết quả là xung đột cần xử lý, không âm thầm sửa đơn cũ hoặc tạo thêm một đơn mới.

Sau giao, “đã giao” là chuyển giai đoạn của phần lượng từng được phân bổ, không phải một lệnh giữ hàng mới. Khi nhận lại hàng trả, hàng xước cần được kiểm tra trước khi quyết định có trở về khả dụng; một khoản hoàn thành công không tự làm tăng tồn bán được.

## 5. Luồng xử lý từ người nhận tới đúng hồ sơ

```mermaid
flowchart TD
    A["Tiếp nhận báo cáo của Mai"] --> B["Xác minh phạm vi được phép trao đổi"]
    B --> C["Đối chiếu mã kiện và phần hàng được báo"]
    C --> D{"Đã xác định đúng đơn và dòng?"}
    D -->|Chưa| E["Giữ báo cáo chờ xác minh, không chọn đơn để hoàn"]
    D -->|Rồi| F["Tra điều kiện đã chốt của đúng đơn"]
    F --> G["Kiểm tra quyền yêu cầu và lượng đang được xử lý"]
    G --> H{"Yêu cầu trả đủ điều kiện?"}
    H -->|Không| I["Phản hồi lý do trong đúng phạm vi"]
    H -->|Có| J["Chốt lượng trả và tiền hoàn theo dòng"]
    J --> K["Thực hiện hoàn qua giao dịch thu gốc"]
    K --> L["Theo dõi kết quả bằng mã hoàn duy nhất"]
    L --> M["Cập nhật đúng đơn và thông báo có giới hạn"]
```

Sơ đồ có nhánh dừng xác minh vì thiếu định vị và nhánh từ chối vì quyền hoặc điều kiện. Không nhảy thẳng từ “nhận được số điện thoại Mai” đến “hiển thị tất cả đơn rồi cho chọn hoàn”.

### 5.1. Khi người nhận chỉ biết một phần thông tin

Mai có thể gửi ảnh chiếc cốc và nói đã nhận nhiều kiện. Nhân viên nên tìm bằng chứng tối thiểu cần thiết: nhãn kiện đã dùng để nhận, phần hàng bên trong, thời điểm nhận theo hồ sơ và nội dung báo lỗi. Tránh yêu cầu Mai cung cấp mật khẩu hoặc đăng nhập hộ người đặt.

Nếu Mai không có bằng chứng giúp phân biệt cốc ở `K-A101` hay `K-B201`, kết quả đúng là một báo cáo cần xác minh, chưa có quyết định giảm quyền trả của `A1` hoặc `B1`. Việc tiếp nhận báo cáo không được tự tạo hai yêu cầu hoàn ở cả hai đơn để “chắc chắn khách được xử lý”.

Khi cần người đặt tham gia, liên hệ qua kênh đã có căn cứ của đúng đơn. Nội dung thông báo cho An chỉ nói về đơn An; không đính kèm danh sách đơn Bình để An giúp đoán. Việc Mai nhận quà không cho phép cửa hàng tiết lộ các tài khoản hoặc giá quà tặng ngoài phạm vi cần thiết.

### 5.2. Khi khách đổi tài khoản giữa chừng

Một liên kết hậu mãi mở trên trình duyệt của An không trở thành quyền của Bình sau khi đăng xuất An và đăng nhập Bình. Tác vụ chưa gửi phải kiểm tra lại quyền trước khi chấp nhận. Một yêu cầu hợp lệ đã gửi từ An tiếp tục thuộc giao dịch của An; kết quả đến muộn không chuyển sang tài khoản đang đăng nhập trên trình duyệt.

Tương tự, thay đổi liên hệ của Mai trên một tài khoản không được cập nhật hàng loạt bản chốt người nhận, trạng thái kiện hoặc nơi hoàn tiền của tài khoản khác.

## 6. Ví dụ hoàn chỉnh: nhận ba kiện và trả một cốc của An

### 6.1. Nhật ký đầu-cuối

| Mốc | Sự kiện có bằng chứng | Kết quả ở đúng phạm vi | Điều không được suy ra hoặc thực hiện |
|---|---|---|---|
| E1 | An chấp nhận bản tính `REQ-A1`; Bình chấp nhận bản tính `REQ-B1` | Hai ý định mua độc lập, đúng các dòng và giá ở mục 2 | Không gộp vì chung `REC-MAI` |
| E2 | Giữ đủ hàng cho `O-A101`, `O-B201` | Tổng giữ 3 cốc, 1 khăn, 1 hộp, không vượt lượng ca | Không coi hai đơn là trùng giữ chỉ vì cùng người nhận |
| E3 | `REQ-A2` giữ hũ trà cuối; `REQ-B2` không giữ được | `O-A102` hợp lệ; nhánh Bình thất bại trước thu | Không nhận thêm hũ trà hoặc thu 170.000 của Bình |
| E4 | Ba kết quả thu thành công được đối chiếu theo mã | `PAY-A1` 650.000; `PAY-B1` 290.000; `PAY-A2` 170.000 | Không dùng tổng 1.110.000 để đóng nghĩa vụ của một đơn duy nhất |
| E5 | Kho tạo ba kiện với danh sách hàng tương ứng | `K-A101`, `K-B201`, `K-A102` giữ được liên kết từng dòng | Không bỏ nhãn kiện vì xe giao cùng địa điểm |
| E6 | Mai xác nhận nhận đúng nội dung cả ba kiện | Hàng từng kiện đã nhận theo bằng chứng ca | Không xóa quyền báo lỗi sau nhận hoặc coi hết hậu mãi |
| E7 | Mai báo cốc trong `K-A101` bị xước; ảnh và nhãn đối chiếu được | Báo cáo gắn `O-A101`, dòng `A1`, 1 chiếc | Không mở báo lỗi trên `B1` chỉ vì cùng SKU |
| E8 | An gửi yêu cầu `RET-A1` trả 1 cốc `A1`; điều kiện trả được thẩm định đạt | Dành 1 đơn vị cho yêu cầu trả, ghi căn cứ giá và lượng | Không dành cả 2 cốc hoặc sửa lượng đặt gốc từ 2 thành 1 |
| E9 | Cửa hàng chốt quyền hoàn 180.000 và gửi `REF-A1` | Hoàn qua `PAY-A1`; trạng thái tiền đang xử lý | Chưa được báo Mai hoặc An đã nhận tiền |
| E10 | An gửi lại `RET-A1`; dịch vụ gửi lại cùng kết quả `REF-A1` | Trả kết quả/tiến độ cũ; không tạo thêm lượng trả hoặc khoản hoàn | Không dùng mã yêu cầu mới để tự tạo một khoản hoàn “bù” |
| E11 | Có xác nhận hoàn thành `REF-A1` 180.000 | Ghi đã hoàn một lần; phần thực chi `O-A101` còn 470.000 | Không giảm tiền thu của `O-B201` hoặc `O-A102` |

Các dòng E8–E11 theo dõi kết quả trả và kết quả tiền riêng. Nếu cửa hàng yêu cầu nhận hàng trả trước khi hoàn, cần bằng chứng đạt điều kiện đó trước E9. Trong ca này, việc kiểm nhận theo chính sách đã hoàn tất và đủ điều kiện trước lúc chốt hoàn; không ngầm bỏ bước chỉ vì Mai đã báo xước.

### 6.2. Bản tính quyền hoàn và kết quả sau hoàn

Một cốc `A1` có tiền hàng thực trả là:

`(400.000 − 40.000) / 2 = 180.000 đồng`.

Không hoàn theo giá niêm yết 200.000 đồng. Không phân bổ lại mã `AN70` sang chiếc còn giữ hoặc sang khăn. Phí giao 20.000 đồng không hoàn theo chính sách của nhánh này.

| Phạm vi | Đã thu | Đã hoàn thành công | Thu ròng sau hoàn | Kiểm tra độc lập |
|---|---:|---:|---:|---|
| `O-A101` | 650.000 | 180.000 | 470.000 | 180.000 cốc còn giữ + 270.000 khăn + 20.000 phí giao |
| `O-B201` | 290.000 | 0 | 290.000 | 180.000 cốc + 90.000 hộp + 20.000 phí giao |
| `O-A102` | 170.000 | 0 | 170.000 | 150.000 trà + 20.000 phí giao |
| **Tổng nội bộ của ca** | **1.110.000** | **180.000** | **930.000** | **470.000 + 290.000 + 170.000** |

“Thu ròng” ở đây chỉ là tổng thu thành công trừ tổng hoàn thành công trong bộ dữ kiện; không đồng nghĩa doanh thu kế toán hay tiền thực nhận qua ngân hàng sau phí. Không cần mở rộng bài sang công thức quyết toán để chứng minh đúng quyền lợi của từng đơn.

### 6.3. Bảng phần lượng không làm mất lịch sử

| Dòng | Đặt và giao theo lịch sử | Trả được chấp nhận trong ca | Phần khách giữ sau trả | Lưu ý cho yêu cầu tiếp theo |
|---|---:|---:|---:|---|
| `A1`, cốc của An | 2 | 1 | 1 | Một chiếc còn lại có thể được xét riêng nếu đủ điều kiện; không chặn toàn dòng chỉ vì đã có một lần hoàn |
| `A2`, khăn của An | 1 | 0 | 1 | Không bị thay đổi bởi trả cốc |
| `B1`, cốc của Bình | 1 | 0 | 1 | Không dùng quyền hoàn của `A1` cho cốc này hoặc ngược lại |
| `B2`, hộp của Bình | 1 | 0 | 1 | Giữ nguyên cả giá và trạng thái |
| `A3`, trà của An | 1 | 0 | 1 | Không bị nhả tồn hoặc hoàn do báo xước cốc |

Khi `RET-A1` còn đang xử lý, phải tính một chiếc đã dành cho yêu cầu đó. Nếu có yêu cầu khác liên quan cùng chiếc bị xước, không được tạo thêm một nghĩa vụ hoàn chỉ vì mã báo cáo hoặc tài khoản gửi khác. Ngược lại, không suy mọi yêu cầu mới về chiếc cốc còn lại đều là trùng. Cần xác minh phạm vi phần hàng và quyền còn lại, thay vì chỉ kiểm “dòng này từng có hoàn chưa”.

### 6.4. Sản phẩm BA cần bàn giao

| Thành phần | Kết quả cụ thể của ca |
|---|---|
| Bản đồ quyền | An quản lý `O-A101` và `O-A102`; Bình quản lý `O-B201`; Mai chỉ nhận/báo tình trạng trong phạm vi được trao |
| Quy tắc chống trùng | Gửi lại cùng yêu cầu mua hoặc hậu mãi không tạo hiệu lực mới; không gộp theo người nhận |
| Bản đồ hàng | Mỗi kiện có dòng và lượng rõ; cốc báo xước được xác định thuộc `K-A101`/`A1` |
| Bản giá | 180.000 đồng cho chiếc `A1` bị trả, dựa trên ưu đãi của đơn An |
| Bản tiền | `REF-A1` nối `PAY-A1`; đối chiếu 650.000 thu, 180.000 hoàn, 470.000 thu ròng |
| Hồ sơ ngoại lệ | Thiếu định vị, thiếu quyền, xung đột phần lượng hoặc tiền chưa rõ đều có trạng thái chờ và đầu mối xử lý |
| Nội dung phản hồi | An thấy kết quả của đơn An; Bình không nhận thông báo hậu mãi của An; Mai không được mở lịch sử mua chéo tài khoản |

Bốn lựa chọn thiết kế đáng chú ý:

1. **Giữ riêng ý định mua với người nhận:** cùng địa điểm vẫn cho phép nhiều giao dịch độc lập. Điều này tránh từ chối quà tặng hợp lệ và tránh lộ đơn khi đối chiếu gửi lại.
2. **Theo dõi kiện và phần lượng trước khi tính hoàn:** hai chiếc cùng SKU có thể có chính sách, ưu đãi hoặc lịch sử khác nhau. Mã hàng không thay được liên kết với dòng đơn gốc.
3. **Dành lượng và tiền đang xử lý:** nhận báo cáo hoặc phê duyệt xong chưa đồng nghĩa đã hoàn; phần đang xử lý vẫn phải ngăn hiệu lực trùng cho cùng quyền lợi.
4. **Tách hậu mãi khỏi quyền toàn tài khoản:** người nhận có thể giúp xác định hàng mà không cần được xem giá hoặc đơn khác. Luồng xử lý được vấn đề thực tế mà không mở thêm quyền không cần thiết.

## 7. Những nhánh ngoại lệ phải đặc tả riêng

### 7.1. Không xác định được chiếc cốc thuộc kiện nào

Mai đã tháo hết nhãn và trộn ba chiếc cốc. Dữ kiện mới chỉ chứng minh có một chiếc xước, chưa chứng minh đó là `A1` hay `B1`. Cửa hàng tạo báo cáo xác minh và tìm bằng chứng có ích trong phạm vi được phép. Chưa chốt quyền hoàn 180.000 cho đơn nào dù hai dòng tình cờ có cùng giá thực trả trong ca.

Nếu giá hai dòng khác nhau, càng không được chọn đơn giá cao nhất hoặc chia đôi khoản hoàn giữa hai người đặt. Con số giống nhau không làm một liên kết sai trở thành đúng; sai liên kết còn làm giảm nhầm lượng có thể trả ở lần sau.

### 7.2. Mai yêu cầu xem tất cả đơn gửi đến cùng số điện thoại

Chỉ biết hoặc nhận được mã xác minh của một kênh liên hệ không tự chứng minh quyền đối với toàn bộ đơn lịch sử mang kênh đó. Số có thể dùng chung hoặc được thay đổi. Áp dụng phạm vi cho từng đơn/kiện đã được trao, hoặc hướng dẫn người đặt cấp quyền phù hợp theo quy trình cửa hàng.

Phản hồi không nên xác nhận số lượng đơn hay tên người mua khác trước khi đủ căn cứ. Mục tiêu nghiệp vụ là giúp Mai nhận và báo tình trạng phần hàng liên quan, không tạo một trang lịch sử tổng hợp chéo tài khoản theo số điện thoại.

### 7.3. Muốn gộp vận chuyển để tiết kiệm phí

Nếu An, Bình hoặc nhân viên đề xuất gộp, đó là một thay đổi cần xét riêng, chưa được cho phép bởi dữ kiện “cùng người nhận”. Trước khi chấp nhận phải xác định ít nhất:

- Các đơn còn ở trạng thái có thể đổi phương án giao hay đã bàn giao vận chuyển.
- Ai có quyền đồng ý cho từng đơn, và liệu việc giao chung có làm lộ thông tin quà tặng hoặc giá.
- Cách tính lại phí theo chính sách, nếu có, và chủ thể nhận khoản điều chỉnh của từng đơn.
- Mỗi dòng/phần lượng vẫn nối được về đơn gốc khi nằm chung kiện.
- Cách xử lý giao thiếu, từ chối nhận một phần hoặc hoàn một thành phần phí.

Ngay cả khi gộp được một kiện, không tự gộp mã đơn, khoản thu hoặc ưu đãi. Một nhóm vận chuyển là quan hệ tổ chức thực hiện, không phải một đơn bán mới thay thế ba giao dịch cũ. Luồng chính của bài không thực hiện thay đổi này và vẫn giữ ba khoản phí giao đã chốt.

### 7.4. Đã thu tiền nhưng kết quả giữ hũ trà không còn rõ

Đây là nhánh khác với `REQ-B2` thất bại trước thu. Nếu phát hiện có khoản thu thành công của Bình dù không thể đáp ứng trà, phải ghi nhận nghĩa vụ xử lý khoản thu đó theo giao dịch gốc, không che bằng việc chỉ nhìn `O-A102` đang giao cho cùng Mai.

Không chuyển hũ trà đã cam kết cho An sang đơn Bình, không coi Mai đã nhận trà của An là Bình đã được đáp ứng. Cũng không hoàn từ `PAY-A2` của An cho lỗi phát sinh ở giao dịch Bình. Khoản tiền chưa rõ phải được đối soát trước khi gửi một khoản thu hoặc hoàn mới.

### 7.5. Người nhận đổi ý muốn chuyển quà từ đơn này sang đơn kia

Mai không thể yêu cầu sửa lịch sử để cốc của An trở thành cốc mua bởi Bình. Nếu có đổi trả hoặc trao đổi sản phẩm được chính sách hỗ trợ, phải hình thành hồ sơ hợp lệ theo từng giao dịch và quyền tương ứng. Không dùng sửa người nhận hoặc đổi dòng đơn như đường tắt để đổi nguồn tiền hoàn.

## 8. Tiêu chí nghiệm thu cho bộ tình huống

### AC1 — Nhiều đơn hợp lệ cùng người nhận

**Given** `REQ-A1`, `REQ-B1`, `REQ-A2` là ba ý định độc lập và đủ điều kiện, **When** cùng chỉ định Mai tại `ADDR-VP`, **Then** hệ thống giữ ba phạm vi đơn riêng, không gộp hoặc loại một đơn chỉ từ dữ liệu người nhận; quyền xem/quản lý vẫn theo chủ thể đã xác định.

### AC2 — Gửi lại không tạo mua mới

**Given** `REQ-A1` của An đã tạo `O-A101`, **When** An gửi lại cùng mã và nội dung, **Then** trả kết quả/tiến độ của `O-A101`, không tạo thêm đơn, giữ thêm hàng hay thu thêm 650.000 đồng. Nếu nội dung khác, phát hiện xung đột thay vì sửa ngầm cam kết cũ.

### AC3 — Chiếc cuối không nhân lên theo tài khoản

**Given** `TRA-X` chỉ có một đơn vị khả dụng và An đã giữ hợp lệ cho `REQ-A2`, **When** Bình gửi `REQ-B2`, **Then** yêu cầu Bình không giữ được một đơn vị thứ hai và không khởi tạo thu theo chính sách ca; việc cùng người nhận không làm thay kết quả giữ của An.

### AC4 — Định vị lỗi theo kiện và dòng

**Given** Mai báo một cốc xước và bằng chứng xác định cốc thuộc `K-A101`, **When** nhân viên lập hồ sơ xử lý, **Then** hồ sơ gắn `O-A101`/`A1`/1 chiếc; `B1`, `A2` và `A3` không bị giảm lượng, đổi trạng thái trả hoặc mở khoản hoàn.

### AC5 — Quyền của người nhận có giới hạn

**Given** Mai được trao quyền báo tình trạng `K-A101` nhưng không quản lý đơn, **When** Mai yêu cầu xem đơn Bình hoặc đổi nơi nhận tiền của An, **Then** không thực hiện các hành động vượt phạm vi; báo tình trạng hợp lệ vẫn được tiếp nhận mà không bắt Mai đăng nhập hộ An.

### AC6 — Hoàn theo giá của đúng đơn gốc

**Given** An được chấp nhận trả một cốc `A1` với tiền thực trả 180.000 đồng, **When** tạo khoản hoàn, **Then** số tiền là 180.000 qua `PAY-A1`; không dùng giá niêm yết 200.000, không hoàn phí giao 20.000 trong nhánh này, và không chạm `PAY-B1` hoặc `PAY-A2`.

### AC7 — Không hoàn trùng khi báo cáo và kết quả lặp

**Given** một chiếc `A1` đã được dành cho `RET-A1` và khoản hoàn `REF-A1` đang xử lý, **When** có báo cáo khác cho cùng chiếc hoặc cùng kết quả hoàn được gửi lại, **Then** không tạo nghĩa vụ hoàn thứ hai cho cùng quyền lợi. Một yêu cầu mới đối với chiếc còn lại được xét theo lượng còn đủ điều kiện, không bị từ chối chỉ vì dòng từng hoàn.

### AC8 — Không ghi xong trước bằng chứng tiền

**Given** `REF-A1` mới được tiếp nhận, **When** hiển thị tiến độ, **Then** ghi đang hoàn/chờ xác minh theo kết quả thực tế; chỉ sau xác nhận thành công mới ghi hoàn 180.000 và thu ròng `O-A101` là 470.000. Đơn Bình và đơn trà giữ nguyên kết quả của chúng.

### AC9 — Chuyển tài khoản không chuyển quyền đơn

**Given** một trình duyệt mở trang của An rồi chuyển sang Bình, **When** gửi thao tác mới đối với `O-A101`, **Then** kiểm tra quyền ở lúc chấp nhận thao tác và không dùng phiên cũ để cho Bình quản lý đơn. Kết quả tiền đến muộn vẫn gắn An/đơn gốc, không hiển thị như giao dịch mới của Bình.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong ca | Cách sửa cụ thể |
|---|---|---|
| Dùng số điện thoại nhận làm khóa chống trùng đơn | Bỏ mất đơn hợp lệ của Bình hoặc đơn mua lần hai của An | Đối chiếu mã ý định, chủ thể, nội dung và hợp đồng chốt; giữ người nhận là một vai trò |
| Tìm cốc xước bằng SKU rồi chọn đơn mới nhất | Trừ nhầm quyền trả của `B1` dù lỗi thuộc `A1` | Định vị bằng kiện, dòng, phần lượng và bằng chứng; thiếu thì chờ xác minh |
| Cho người nhận xem mọi đơn để tự tìm | Lộ người mua, giá và lịch sử chéo tài khoản | Chỉ mở đúng thông tin cần thiết trong phạm vi đã được trao |
| Hoàn vào tài khoản Mai vừa gửi vì Mai đang giữ hàng | Trả tiền sai đích hoặc không còn liên kết khoản thu gốc | Theo phương thức và thẩm quyền hoàn đã chốt cho đúng giao dịch |
| Gộp ba khoản giảm rồi chia lại trên mọi hàng Mai nhận | Làm sai quyền dùng mã và giá từng đơn | Giữ nguyên phân bổ `AN70`, `BINH30` theo bản chốt đơn riêng |
| Đã có báo lỗi thì giảm lượng có thể trả ở cả hai đơn chứa cốc | Khóa nhầm quyền lợi của người mua khác | Một hồ sơ có đúng phạm vi; chưa biết đơn thì chưa chốt hiệu lực hậu mãi |
| Chỉ đếm lượng đã hoàn xong, bỏ lượng đang xử lý | Hai yêu cầu khác mã cùng được duyệt cho một chiếc | Tính cả phần lượng và tiền đã dành cho yêu cầu còn mở, nhận diện cùng phần hàng |
| Xem giao cùng xe là nhận đủ mọi đơn | Một kiện thất lạc bị che bởi trạng thái tổng | Giữ bằng chứng từng kiện và phần lượng; tổng hợp sau khi từng phạm vi rõ |
| Sửa lượng đặt gốc để làm báo cáo sau trả nhìn gọn | Mất dấu đã giao, đã trả và căn cứ hoàn | Giữ lịch sử lượng đặt/giao; ghi sự kiện trả và hoàn riêng |

## Bài thực hành

### Bài 1 — Cùng thông tin nhận có đủ để nhận quyền?

Hai tài khoản `AC-P` và `AC-Q` đặt hai đơn quà cho Hương. Hồ sơ nhận đều dùng cùng tên, điện thoại và văn phòng. Người đang dùng điện thoại của Hương yêu cầu liệt kê toàn bộ giá và tên người mua trong các đơn gửi đến số đó. Người này chỉ có quyền theo dõi kiện `K-P`, không có quyền quản lý đơn của P hoặc Q.

Hãy nêu: kết quả cho yêu cầu liệt kê, phần thông tin vẫn có thể hỗ trợ, hai kết luận không được suy ra từ dữ liệu giống nhau, và một nhánh xử lý nếu cần người đặt tham gia xác minh. Không giả định người hỏi đã là chủ hai tài khoản chỉ vì đang giữ điện thoại.

### Bài 2 — Hoàn một phần trong hai đơn cùng SKU

Hai đơn độc lập, cùng người nhận Tâm:

- `O-P`: 2 đèn cùng loại × 250.000 đồng; mã riêng giảm 50.000 đồng cho cả dòng, chia đều; phí giao 20.000 đồng; đã thu đủ 470.000 đồng qua `PAY-P`.
- `O-Q`: 1 đèn cùng loại giá 250.000 đồng, giảm riêng 10.000 đồng; phí giao 15.000 đồng; đã thu đủ 255.000 đồng qua `PAY-Q`.

Bằng chứng xác định một chiếc đèn trong kiện của `O-P` đủ điều kiện trả. Chính sách nhánh: không thu hồi ưu đãi hàng giữ lại, không hoàn phí giao, hoàn theo phương thức gốc. Người nhận gửi báo cáo, sau đó P gửi yêu cầu trả hợp lệ cho chính chiếc này. Có hai lần nhận bản tin hoàn thành cho cùng mã hoàn.

Hãy tính khoản hoàn, thu ròng từng đơn và tổng thu ròng sau hoàn; chỉ rõ khoản thu gốc được sử dụng, lượng còn có thể xét trả của `O-P`, và cách xử lý hai bản tin kết quả. Không cộng thêm một khoản hoàn cho báo cáo của người nhận.

### Bài 3 — Tranh chiếc cuối nhưng cùng nơi nhận

SKU `Z` còn đúng một chiếc khả dụng, giá 300.000 đồng, không giảm và không phí giao. Người mua P và Q có hai tài khoản, hai mã yêu cầu độc lập và cùng chỉ định Hương nhận. Chính sách: phải giữ được hàng mới khởi tạo thu; không bán vượt tồn; gửi lại cùng mã/cùng nội dung không tạo tác động mới.

Chưa biết yêu cầu nào thắng quyền giữ. Hãy viết hai nhánh kết quả hợp lệ, ba bất biến cần kiểm chứng và kết quả khi bên thua gửi lại yêu cầu cũ. Nêu vì sao không thể dùng cùng người nhận để vừa bỏ qua xung đột tồn, vừa kết luận hai yêu cầu là trùng.

### Bài 4 — Đối soát hai đơn cùng người nhận khi hoàn còn đang xử lý

Hai tài khoản M và N gửi sách cho Hạ tại cùng văn phòng. Đây là hai lần mua độc lập, mỗi đơn một kiện, cả hai đã giao đủ và thu đủ qua giao dịch riêng:

- `O-M`, kiện `K-M`, giao dịch `PAY-M`: 3 quyển sách cùng SKU × 120.000 đồng; giảm 36.000 đồng cho cả dòng, chia đều; phí giao 18.000 đồng. Tổng đã thu **342.000 đồng**.
- `O-N`, kiện `K-N`, giao dịch `PAY-N`: 1 quyển sách cùng SKU giá 120.000 đồng, không giảm; phí giao 15.000 đồng. Tổng đã thu **135.000 đồng**.
- Mỗi quyển có dấu đối chiếu riêng với kiện/dòng gốc. M quản lý `O-M`; N quản lý `O-N`. Hạ chỉ có quyền báo tình trạng hàng trong hai kiện, không được xem giá hoặc quyết định hoàn. Các thao tác mới phải kiểm tra quyền khi tiếp nhận.
- Chính sách: mỗi quyển đủ điều kiện được hoàn đúng tiền hàng thực trả, không hoàn phí giao và không tính lại ưu đãi hàng giữ lại. Phải kiểm nhận đạt điều kiện trước khi dành lượng và lập nghĩa vụ hoàn; hoàn về giao dịch gốc. Không suy việc hoàn tiền là hàng trở lại khả dụng.

Tại T0, một quyển của `O-M` đã được kiểm nhận và dành cho `RET-M1`, khoản hoàn `REF-M1` **108.000 đồng** đang xử lý, chưa có lần hoàn thành công nào. Sau đó xảy ra bốn sự kiện theo thứ tự:

1. Hạ gửi báo cáo khác mã về **chính quyển đã thuộc `RET-M1`**, có bằng chứng nối về cùng phần hàng.
2. N yêu cầu hoàn một quyển của `O-M` sau khi mở một liên kết do Hạ chuyển tiếp; N không có ủy quyền nào với đơn M.
3. M gửi `RET-M2` cho **quyển thứ hai, khác quyển của `RET-M1`**. Bằng chứng đã định vị đúng `K-M`; cửa hàng kiểm nhận đạt điều kiện và chấp nhận trả, dành thêm 1 quyển, lập `REF-M2` 108.000 đồng qua `PAY-M`, vẫn đang xử lý.
4. Hệ thống nhận hai bản tin thành công cho **cùng `REF-M1`**. Tại T1 chưa có kết quả cuối của `REF-M2`.

Hãy lập: (a) kết quả xử lý từng sự kiện theo quyền và phần lượng; (b) bảng tại T1 cho từng đơn gồm thu gốc, hoàn thành công, hoàn đang xử lý, thu ròng hiện tại và lượng còn có thể xét trả; (c) đối soát khi `REF-M2` sau đó thành công, không cộng nhánh này vào số liệu T1; (d) ba tiêu chí Given–When–Then kiểm chứng báo cáo khác mã, quyền theo liên kết chuyển tiếp và kết quả hoàn lặp. Không coi khoản đang xử lý là khoản đã hoàn.

<details>
<summary>Gợi ý đối chiếu bốn bài thực hành</summary>

**Bài 1:** Không cung cấp danh sách chéo tài khoản, giá và tên mọi người mua chỉ từ quyền theo dõi `K-P`. Vẫn có thể hỗ trợ tiến độ nhận và báo tình trạng của đúng kiện trong phạm vi đã trao, không mở rộng sang giá hay quản lý đơn. Không suy hai tài khoản là cùng chủ; cũng không suy hai đơn là bản sao chỉ vì thông tin nhận trùng. Nếu cần người đặt tham gia, dùng hồ sơ liên quan để chuyển yêu cầu xác minh tới đúng người đặt qua kênh có căn cứ, không gửi đơn Q cho P xem và đoán. Giữ trạng thái chờ khi chưa đủ quyền thay vì từ chối mọi báo cáo nhận hàng.

**Bài 2:** Tiền hàng thực trả mỗi đèn `O-P` là `(500.000 − 50.000) / 2 = 225.000 đồng`. Hoàn **225.000 đồng** qua `PAY-P`. Sau hoàn thành, `O-P` thu ròng `470.000 − 225.000 = 245.000 đồng`, gồm 225.000 cho đèn giữ lại và 20.000 phí giao. `O-Q` giữ nguyên **255.000 đồng**. Tổng thu ròng là **500.000 đồng** = 245.000 + 255.000; đối chiếu từ tổng thu 725.000 trừ hoàn 225.000 cũng ra 500.000. Hai bản tin cùng mã chỉ ghi một khoản hoàn. Báo cáo và yêu cầu chính thức cùng phần hàng không tạo hai quyền lợi. Một chiếc `O-P` còn lại có thể được xét riêng nếu đủ điều kiện; lượng đang xử lý cho chiếc thứ nhất đã phải được tính ngay từ lúc dành cho yêu cầu, không đợi tiền hoàn thành. Không dùng `PAY-Q` và không trừ quyền trả của đèn Q.

**Bài 3:** Nếu P giữ thành công thì Q không được giữ và chưa được khởi tạo thu; hoặc Q giữ thành công thì P không được giữ và chưa được thu. Ba bất biến: tổng lượng giữ hợp lệ không vượt 1; không quá một yêu cầu được chấp nhận cam kết bán chiếc đó; yêu cầu gửi lại không phát sinh thêm đơn, giữ hoặc khoản thu 300.000 độc lập. Bên thua gửi lại nhận kết quả/tiến độ của chính yêu cầu đã bị từ chối, không được hưởng chiếc đã cam kết cho bên thắng. Hai ý định mua có thể độc lập dù cùng nơi nhận, nên không gộp mù; nhưng tính độc lập không làm tài nguyên hữu hạn tăng lên theo số tài khoản.

**Bài 4:** Tiền hàng thực trả mỗi quyển M là `(3 × 120.000 − 36.000) / 3 = 108.000 đồng`. Hai mã báo cáo về cùng quyển không tạo hai phần lượng; ngược lại, quyển thứ hai có bằng chứng riêng không bị chặn chỉ vì dòng từng có một yêu cầu.

- Sự kiện 1 nối báo cáo của Hạ với hồ sơ `RET-M1`, không tạo nghĩa vụ hoàn mới và không mở thêm dữ liệu giá cho Hạ.
- Sự kiện 2 không được chấp nhận thành yêu cầu trả của M: N không có quyền với `O-M`. Sở hữu liên kết chuyển tiếp không thay được kiểm tra quyền, cũng không được lấy `PAY-N` để hoàn thay.
- Sự kiện 3 được xét theo đúng quyền M, phần lượng thứ hai và kết quả kiểm nhận. Dành thêm 1 quyển và 108.000 đồng cho `RET-M2`/`REF-M2`; không sửa lượng đặt/giao gốc từ 3 thành 1.
- Sự kiện 4 ghi đúng một kết quả hoàn 108.000 đồng cho `REF-M1`. Bản tin thứ hai không cộng thêm hoàn hoặc làm `REF-M2` thành công theo.

| Phạm vi tại T1 | Thu gốc | Hoàn thành công | Hoàn đang xử lý | Thu ròng hiện tại | Lượng còn có thể xét trả |
|---|---:|---:|---:|---:|---|
| `O-M` / `PAY-M` | 342.000 | 108.000 | 108.000 | 234.000 | 1/3 quyển; 2 quyển đã được dành và kiểm nhận cho hai yêu cầu riêng |
| `O-N` / `PAY-N` | 135.000 | 0 | 0 | 135.000 | 1/1 quyển nếu sau này đủ điều kiện; chưa có yêu cầu hợp lệ trong ca |
| **Tổng nội bộ** | **477.000** | **108.000** | **108.000** | **369.000** | Không cộng lượng giữa hai đơn để quyết quyền của từng dòng |

Khoản 234.000 đồng tại T1 gồm 108.000 đồng hàng M giữ lại, 18.000 đồng phí giao và 108.000 đồng còn có nghĩa vụ hoàn đang xử lý. Vì vậy chưa được thông báo đã hoàn 216.000 đồng hoặc đã thu ròng 126.000 đồng cho `O-M`.

**Nhánh tiếp diễn sau T1:** nếu `REF-M2` được xác nhận thành công, tổng hoàn của M là 216.000 đồng; M thu ròng `342.000 − 216.000 = 126.000 đồng`, bằng 108.000 cho quyển giữ lại và 18.000 phí giao. N vẫn 135.000 đồng. Tổng nội bộ còn **261.000 đồng**, đối chiếu `477.000 − 216.000`; không lấy kết quả tương lai này thay bảng T1. Lượng còn có thể xét trả của M vẫn 1 quyển vì hai phần lượng đã được dành ngay khi chấp nhận trả, không đợi kết quả tiền mới ngăn yêu cầu chồng.

Ba tiêu chí mẫu:

1. **Given** `RET-M1` đã dành đúng một quyển, **When** Hạ gửi báo cáo khác mã được xác định là cùng quyển, **Then** nối bằng chứng về hồ sơ đó, không dành thêm lượng hoặc tạo một khoản hoàn 108.000 đồng mới.
2. **Given** N không được ủy quyền với `O-M`, **When** N mở liên kết chuyển tiếp và yêu cầu hoàn, **Then** không chấp nhận hành động vượt quyền hoặc lộ giá đơn M; việc tiếp nhận báo tình trạng của Hạ vẫn theo phạm vi riêng đã trao.
3. **Given** `REF-M1` thành công và `REF-M2` còn đang xử lý, **When** bản tin thành công của `REF-M1` lặp lại, **Then** tổng hoàn thành công vẫn 108.000 đồng tại T1, `REF-M2` không bị ghi thành công và `O-N` không đổi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai dòng cùng SKU và tình cờ cùng giá thực trả vẫn không thể dùng thay nhau làm căn cứ hoàn?
2. Mã kiện có vai trò gì khi định vị hàng, và vì sao biết mã kiện chưa đủ để được quản lý đơn gốc?
3. Một nhóm giao vận có thể chứa hàng của nhiều đơn nhưng cần giữ riêng những phạm vi nào để không biến thành một giao dịch bán mới?
4. Vì sao phải theo dõi riêng lượng đã dành cho trả và số tiền hoàn thành công, thay vì dùng một cờ “đã hoàn” trên cả dòng?
5. Khi người nhận trùng giữa hai tài khoản, vì sao chưa thể kết luận có lạm dụng ưu đãi hoặc tự áp giới hạn một mã theo người nhận?

<details>
<summary>Đáp án gợi ý cho năm câu hỏi tự kiểm tra</summary>

1. **Căn cứ hoàn còn gồm đơn, phần lượng, điều kiện và lịch sử xử lý.** Chọn sai dòng sẽ trừ nhầm quyền trả hoặc gắn hoàn vào khoản thu của người mua khác dù con số trùng nhau. Phải định vị đúng trước, không dùng việc tính ra cùng tiền để hợp thức hóa liên kết sai.
2. **Mã kiện giúp tìm phạm vi hàng và bằng chứng giao nhận.** Quyền hành động phải được kiểm tra riêng theo chủ thể và quan hệ được trao với đơn/kiện; nhãn có thể bị chuyển tiếp hoặc nhìn thấy. Mã định vị không tự là giấy phép xem giá, đổi đơn hay chọn nơi nhận hoàn.
3. **Giữ đơn, dòng và lượng, quyền của từng bên, bản giá/ưu đãi và giao dịch thu–hoàn riêng.** Nhóm giao vận chỉ tổ chức thực hiện. Nếu có thay đổi phí, phải xét chính sách và chủ thể nhận điều chỉnh theo từng đơn; không chia lại mọi ưu đãi hoặc bù tiền chéo tài khoản chỉ vì chung kiện.
4. **Hai chiều có thể lệch tiến độ một cách hợp lệ.** Hàng đã dành cho yêu cầu đang mở phải ngăn trả chồng, trong khi tiền còn đang xử lý chưa được báo thành công. Một cờ trên cả dòng vừa dễ cho hoàn lặp lúc đang chờ, vừa có thể khóa sai những đơn vị khác còn đủ điều kiện trả.
5. **Quan hệ người nhận không chứng minh quan hệ sở hữu tài khoản hoặc điều kiện ưu đãi.** Nhiều người có thể gửi quà hợp lệ đến một văn phòng. Phải đối chiếu đúng chính sách đã công bố, phạm vi tài khoản/đơn và bằng chứng; không tự thay quy tắc của các giao dịch đã chốt vì nghi ngờ từ một thuộc tính chung.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lần mua được đối chiếu theo chủ thể, mã yêu cầu, nội dung và hợp đồng chốt; không dùng người nhận làm khóa chống trùng.
- [ ] Mỗi báo tình trạng nối được tới kiện, dòng và phần lượng; thiếu liên kết thì có hồ sơ xác minh, chưa chọn một đơn để hoàn.
- [ ] Quyền theo dõi, báo lỗi, yêu cầu trả, duyệt và thực hiện hoàn được kiểm tra riêng theo đúng đối tượng.
- [ ] Liên kết chuyển tiếp hoặc thay tài khoản trên trình duyệt không làm chuyển quyền quản lý đơn của người khác.
- [ ] Giá, nguồn ưu đãi và phân bổ đơn vị giữ nguyên theo bản chốt của đúng đơn; không chia lại theo toàn bộ hàng cùng người nhận.
- [ ] Khoản hoàn nối về đúng giao dịch thu gốc và đúng phương thức của chính sách; không bù chéo các tài khoản.
- [ ] Lượng và tiền đã dành cho các yêu cầu còn mở được kiểm tra trước yêu cầu mới, đồng thời không chặn nhầm phần lượng khác còn đủ điều kiện.
- [ ] Kết quả thu, chấp nhận trả, khởi tạo hoàn và hoàn thành có bằng chứng/trạng thái riêng; bản tin lặp không cộng thêm hiệu lực.
- [ ] Tranh sản phẩm cuối không giữ vượt khả dụng; yêu cầu thua và yêu cầu gửi lại không sinh khoản thu ngoài quy tắc.
- [ ] Đối soát từng đơn và tổng nội bộ khớp; thông tin tổng chéo tài khoản không được tiết lộ cho người chỉ có quyền ở một phạm vi.
- [ ] Giao chung chuyến hoặc gộp kiện nếu được chấp nhận vẫn bảo toàn ánh xạ dòng–phần lượng–đơn và quyền hậu mãi của từng người mua.

## 9. Ghi nhớ khi bàn giao bộ tình huống

Bộ xử lý tốt phải trả lời được ba câu hỏi trước mỗi hành động: đang tác động tới đơn và phần hàng nào, người thực hiện có quyền gì trong phạm vi đó, và bằng chứng hàng/tiền nào cho phép chuyển trạng thái. Người nhận giúp nối hành trình giao nhận nhưng không thay thế các câu trả lời này.

Ở ca Mây, ba đơn có cùng Mai vẫn là ba cam kết riêng. Một chiếc cốc thuộc `A1` được chấp nhận trả tạo đúng một khoản hoàn 180.000 đồng qua giao dịch của An; Bình vẫn giữ nguyên đơn 290.000 đồng và An vẫn giữ nguyên đơn trà 170.000 đồng. Khả năng chứng minh các phần không bị tác động quan trọng không kém khả năng tính đúng số tiền cần hoàn.

## Tài liệu tham khảo

1. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html). Tra cứu nguyên tắc quyền tối thiểu, kiểm tra quyền cho mỗi yêu cầu và quan hệ với đối tượng; dùng để rà vì sao người nhận, mã kiện hoặc liên kết chuyển tiếp không tự cấp quyền trên đơn của tài khoản khác.
2. [Stripe — Refund and cancel payments](https://docs.stripe.com/refunds). Tra cứu hoàn một phần, nhiều khoản hoàn trên một khoản thu và trạng thái còn chờ; dùng để phân biệt nghĩa vụ hoàn, kết quả hoàn và giới hạn tổng tiền theo giao dịch gốc, không dùng làm chính sách quyền trả hàng của cửa hàng.
3. [Shopify Help Center — How order statuses work](https://help.shopify.com/en/manual/fulfillment/managing-orders/order-status). Đối chiếu các chiều trạng thái đơn, thanh toán, thực hiện và trả hàng; hỗ trợ mô tả từng phần việc còn mở thay vì đóng toàn đơn chỉ vì một kiện hoặc một khoản tiền có kết quả.
