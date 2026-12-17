# Gom đợt lấy hàng theo giờ chốt và năng lực đóng gói

> **Trọng tâm:** Chọn phạm vi đợt lấy hàng bằng lịch ngược từ giờ bàn giao, đồng thời kiểm tải lấy, năng lực từng bàn đóng gói và chỗ chờ. **Nguyên tắc cốt lõi:** Chỉ phát hành khối lượng có lịch thực hiện khả thi; một đợt được duyệt không thay thế bằng chứng hàng đã lấy, kiện đã đóng hoặc bên vận chuyển đã thực nhận.

## Mục tiêu học tập

- Phân biệt các mốc chốt đủ điều kiện, phát hành lấy, hoàn tất đóng gói và bàn giao vận chuyển.
- Tính tải lấy, tải đóng gói và số ô chờ từ cơ cấu đơn, kiện và định mức được duyệt.
- Lập lịch khả thi theo từng người, từng bàn và thời điểm hàng sẵn sàng; chỉ ra ràng buộc khiến một ứng viên bị loại.
- Đặc tả quyết định cho đơn đến muộn, giao một phần, quét trùng, sự kiện sai thứ tự và mất kết nối.
- Viết tiêu chí nghiệm thu đối chiếu kế hoạch, nhật ký, kiện thực nhận và nghĩa vụ COD thay vì suy từ trạng thái tổng của đơn.

## 1. Vấn đề nghiệp vụ: lấy được hàng chưa có nghĩa là kịp chuyến

Một kho có thể hoàn tất rất nhiều lượt lấy hàng nhưng vẫn trễ chuyến nếu hàng dồn trước bàn đóng gói, thiếu vật tư hoặc chưa đủ chứng từ bàn giao. Ngược lại, một đợt quá nhỏ làm người lấy hàng đi lại nhiều, trong khi bàn đóng gói chờ việc. Bài toán không phải chỉ là gom càng nhiều đơn càng tốt, mà là quyết định **hàng nào được phát hành lấy, vào lúc nào, với cam kết đầu ra nào và trong giới hạn năng lực nào**.

Trong chương này, “lấy hàng theo đơn” là hoạt động lấy hàng từ vị trí lưu trữ trong kho để thực hiện nhu cầu xuất hàng, không phải việc nhân viên giao nhận đến nhà người gửi nhận kiện. Đợt lấy hàng, thường gọi là *wave*, là một nhóm công việc được tổ chức để vận hành kho. Đợt không tự tạo ra bằng chứng đóng gói, không xác nhận đã giao hãng vận chuyển và không làm thay đổi nghĩa vụ thu hộ.

Các định mức, giờ chốt và mã trong ví dụ dưới đây là **giả định học tập của một kho**, không phải quy định chung cho mọi nhà vận chuyển hay cấu hình bắt buộc của một hệ thống quản lý kho.

## 2. Chốt đúng đối tượng trước khi bàn chuyện gom đợt

| Đối tượng | Ý nghĩa trong bài toán | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Đơn hàng | Yêu cầu của khách về mặt hàng, số lượng và điều kiện thực hiện | Một đơn luôn bằng một kiện hoặc luôn đi cùng một chuyến |
| Dòng xuất kho | Phần nhu cầu của đơn đã được xác định để kho xử lý | Có dòng xuất là hàng thực tế đã được lấy đủ |
| Đợt lấy hàng | Nhóm công việc có phạm vi và phiên bản kế hoạch được duyệt | Hoàn tất đợt là mọi đơn trong đợt đã được giao khách |
| Công việc lấy hàng | Chỉ dẫn lấy lượng hàng tại vị trí nguồn, đưa tới nơi nhận | Một công việc bắt buộc tương ứng một đơn hoặc một kiện |
| Kiện hàng | Đơn vị vật lý có định danh, thành phần và kết quả kiểm đóng gói | In nhãn kiện là kiện đã được bàn giao |
| Vận đơn | Hồ sơ vận chuyển, liên kết với kiện theo quy ước của dịch vụ | Một vận đơn luôn chỉ chứa một kiện trong mọi dịch vụ |
| Lần giao | Một lần thử giao của vận đơn hoặc kiện theo mô hình đã thống nhất | Hoàn thành lấy hàng tại kho là đã có lần giao thành công |
| Chuyến/bảng kê bàn giao | Phạm vi hàng dự kiến hoặc thực tế giao cho đơn vị nhận ở cửa kho | Nằm trên bảng kê dự kiến là phía nhận đã chấp nhận trách nhiệm |

BA cần làm rõ quan hệ một-nhiều thực tế của doanh nghiệp. Trong bài này, mỗi kiện có một mã riêng; một đơn có thể có nhiều kiện; một công việc có thể phục vụ một phần nhu cầu của đơn. Quan hệ giữa vận đơn và kiện phải được lưu rõ, không nối bằng việc so sánh tên khách hoặc tổng tiền.

Một nguyên tắc quan trọng là **đổi kế hoạch không được làm mất dấu thực hiện**. Nếu đơn được chuyển sang đợt sau, lịch sử đợt cũ vẫn giữ lý do, người duyệt, số lượng đã lấy, lượng chưa lấy và các kiện đã hình thành. Không xóa công việc đã có quét thực hiện để tạo cảm giác rằng đơn chưa từng được xử lý.

## 3. Phân biệt giờ chốt và lập lịch ngược

### 3.1. Những mốc cần được gọi tên riêng

| Mốc | Câu hỏi nghiệp vụ | Ví dụ giả định |
|---|---|---|
| Chốt đủ điều kiện vào đợt | Đến thời điểm nào các điều kiện bắt buộc phải hoàn thành? | 13:55 |
| Phát hành công việc | Khi nào người lấy hàng được bắt đầu thực hiện bản kế hoạch đã khóa? | 14:00 |
| Hàng đến đóng gói | Chậm nhất khi nào lượng hàng tương ứng phải được xác nhận ở bàn nhận? | Theo từng công việc, không phải một giờ chung cho mọi đơn |
| Hoàn tất đóng gói kế hoạch | Khi nào phải xong kiểm đếm, đóng kiện, nhãn và kiểm tra bắt buộc? | 15:20 |
| Hoàn tất gom hàng tại cửa xuất | Khi nào kiện phải ở đúng khu chuyến, đủ hồ sơ? | 15:40 |
| Hãng vận chuyển chốt tiếp nhận | Muộn nhất khi nào bên nhận chấp nhận kiện và ghi bằng chứng bàn giao? | 16:00 |

“Đơn trước 13:55” phải được định nghĩa: thời điểm tạo đơn, xác nhận thanh toán, duyệt xuất hay hoàn tất giữ tồn? Trong tình huống này, đó là **thời điểm đơn đạt tất cả điều kiện đưa vào đợt**, tính theo giờ kho UTC+07:00. Đơn tạo lúc 13:50 nhưng đến 14:05 mới được duyệt xuất không tự có quyền chen vào đợt đã phát hành.

Quy tắc biên cũng cần rõ: ví dụ điều kiện đủ được ghi nhận không muộn hơn 13:55:00 thì thuộc tập ứng viên; 13:55:01 không thuộc tập đó. Trường hợp nhật ký đến muộn phải xét thời điểm nghiệp vụ có đủ bằng chứng và chính sách khóa đợt, không tự sửa ngược kế hoạch đã thi hành.

### 3.2. Từ giờ bàn giao tính về hoạt động trước đó

Ví dụ kho dành 20 phút đưa hàng từ khu đóng gói đến cửa xuất và đối chiếu vị trí, tiếp theo 20 phút cho kiểm bảng kê và bên nhận xác nhận. Khi hãng vận chuyển chốt lúc 16:00:

```text
Hoàn tất đóng gói kế hoạch = 16:00 - 20 phút gom tại cửa xuất - 20 phút bàn giao
                           = 15:20
```

Đây mới là giới hạn đầu ra của đóng gói, chưa phải giờ bắt đầu lấy hàng. Muốn biết giờ phát hành, phải xếp công việc đóng gói theo bàn đủ điều kiện, xác định thời điểm hàng cần đến mỗi bàn, rồi lùi tiếp theo thời gian lấy và chuyển hàng tương ứng.

Không cộng toàn bộ thời gian lấy của cả đợt với toàn bộ thời gian đóng gói nếu hai khâu có thể chạy gối đầu. Cũng không giả định chúng chạy song song hoàn toàn: một kiện chưa đủ hàng hoặc chưa qua kiểm nhận thì chưa được coi là đầu vào sẵn sàng cho đóng gói. Lịch khả thi phải thể hiện quan hệ trước-sau cho các nhóm hàng thực sự.

Thời gian dự phòng cần có chủ sở hữu và mục đích. Nếu đã trừ 10 phút dự phòng khỏi năng lực của mỗi bàn thì không được tiếp tục dùng lại 10 phút ấy để nhận thêm đơn mà không ghi nhận quyết định bỏ dự phòng và rủi ro mới.

## 4. Tập ứng viên và các điều kiện không được bỏ qua

### 4.1. Điều kiện đủ trước khi xếp ưu tiên

Ưu tiên thương mại chỉ có ý nghĩa sau khi công việc qua các cổng bắt buộc. Một quy tắc cho đợt cụ thể có thể gồm:

1. Đơn còn hiệu lực, chưa bị khóa xuất và đã được bộ phận có quyền duyệt.
2. Số lượng xuất có nguồn tồn phù hợp, đã được giữ hoặc phân bổ theo cơ chế của kho; không đồng thời cam kết cùng lượng tồn cho một đợt khác.
3. Hàng đáp ứng yêu cầu lô, hạn dùng, chất lượng và điều kiện lưu giữ; vị trí lấy có thể tiếp cận.
4. Tuyến, dịch vụ, địa chỉ và thông tin chứng từ bắt buộc đã đủ để hàng có thể rời kho.
5. Quy tắc tách giao, số kiện dự kiến và phân bổ COD nếu có đã rõ; không lấy thiếu rồi mới tự quyết định giao một phần.
6. Có người lấy, bàn đóng gói phù hợp, vật tư, thiết bị và chỗ chờ; không chỉ có tổng số nhân sự trên danh sách.
7. Chưa có công việc đang thực hiện cho cùng phạm vi nhu cầu, trừ phần bổ sung đã được đối chiếu và duyệt riêng.

Khi một điều kiện chưa đạt, lưu mã lý do và người xử lý. Ví dụ “chờ duyệt tách đơn” khác “không đủ năng lực đóng gói”: hai lý do dẫn đến hai hành động khắc phục khác nhau.

### 4.2. Tiêu chí gom và tiêu chí tách

| Tiêu chí | Lợi ích khi gom | Ranh giới cần bảo vệ |
|---|---|---|
| Cùng chuyến hoặc giờ chốt | Dễ lập kế hoạch cửa xuất và bảng kê | Không gom làm đơn có giờ chốt sớm phải chờ đơn muộn |
| Cùng khu lấy hàng | Giảm quãng đường và số lần đi | Vẫn phải phân loại lại đúng đơn và đúng kiện |
| Cùng loại đóng gói | Giảm đổi vật tư, thao tác | Không trộn hàng không tương thích hoặc bỏ yêu cầu bảo quản |
| Cùng mức ưu tiên | Dễ điều hành hàng cần đi sớm | Ưu tiên không thay thế điều kiện tồn và khả năng hoàn thành |
| Cùng phạm vi chứng từ | Dễ đối chiếu khi bàn giao | Không gộp nghĩa vụ COD hoặc trách nhiệm của các khách khác nhau |

Nếu một đợt có cả hàng thường và hàng cần kỹ năng riêng, tải của hai nhóm không thể được chia đều cho mọi bàn. Giới hạn tương thích phải được kiểm tra trước khi phát hành, không đợi hàng chất đống ở một bàn chuyên dụng mới điều chỉnh.

## 5. Tính năng lực theo tải công việc, không theo số đơn

### 5.1. Đơn vị phải nhất quán

Một đơn một sản phẩm và một đơn mười sản phẩm dễ vỡ không tiêu thụ cùng năng lực. Có thể dùng phút-người cho lấy hàng, phút-bàn cho đóng gói, ô chứa hoặc mét vuông cho khu chờ. Nếu cần thùng giữ lạnh hoặc máy cân riêng, đó là giới hạn bổ sung, không đổi tùy tiện sang số đơn.

```text
Năng lực đóng gói còn nhận mới của một nhóm bàn
= thời gian bố trí thực sự trong cửa sổ
- công việc cũ đã chiếm chỗ
- thời gian không làm việc chưa được loại khỏi cửa sổ
- dự phòng đã được duyệt

Tải đóng gói ước tính
= tổng thời gian của các thao tác phải làm cho các kiện được chọn
  + thời gian đổi loại/chuẩn bị nếu chưa nằm trong định mức
```

Không trừ hai lần một giờ nghỉ đã loại khỏi thời gian bố trí. Không cộng một người thành hai nguồn lực chỉ vì người đó xuất hiện ở cả danh sách lấy hàng và đóng gói. Nếu một người luân chuyển giữa hai khâu, lịch phải khóa khoảng thời gian của người ấy cho từng việc.

Định mức cần có phạm vi: đã gồm kiểm số lượng, chèn lót, in nhãn, cân và đóng nắp hay chưa? Được đo ở ca nào, với loại hàng nào? BA ghi nhận cách tính và ngày hiệu lực, còn quản lý vận hành chịu trách nhiệm xác nhận định mức áp dụng. Sai định mức phải được theo dõi như một nguyên nhân sai kế hoạch, không đổ mặc định cho người thực hiện.

### 5.2. Tổng tải thấp hơn tổng năng lực vẫn có thể trễ

Điều kiện tổng tải không vượt tổng năng lực là cần nhưng chưa đủ. Còn phải kiểm tra:

- Tải theo từng loại bàn hoặc kỹ năng: hàng dễ vỡ không tự chạy được ở bàn thường.
- Thời điểm đầu vào sẵn sàng: bàn rảnh lúc 14:00 không giúp được kiện đến lúc 15:15 nhưng cần 20 phút làm.
- Tính không chia nhỏ của công việc: một kiện cần làm liên tục 10 phút không thể dùng hai khe rời nhau mỗi khe 5 phút nếu quy trình không cho phép tạm dừng.
- Năng lực chuyển tiếp và khu chờ: lấy nhanh hơn khả năng nhận sẽ làm tắc luồng dù chưa vượt tải đóng gói cả ca.
- Những ràng buộc đồng thời: một máy in dùng chung, một người kiểm hàng đặc biệt hoặc một cửa xuất có thể trở thành điểm nghẽn mới.

Mỗi quyết định phát hành nên trả lời được hai câu: “Tải này dùng phần năng lực nào?” và “Hàng sẽ ở đâu trong lúc chờ khâu tiếp theo?”.

## 6. Sản phẩm mẫu: đợt W-1400 cho chuyến 16:00

### 6.1. Dữ kiện đủ để tự tính

Tại 13:55, kho đã chốt tập ứng viên cho chuyến có giờ tiếp nhận cuối 16:00. Hoàn tất đóng gói kế hoạch là 15:20. Cửa sổ đóng gói từ 14:00 đến 15:20 dài 80 phút cho mỗi bàn.

- Bàn P1 chỉ xử lý hàng thường; công việc cũ chiếm 14:00–14:20.
- Bàn P2 xử lý được hàng thường và dễ vỡ; công việc cũ chiếm 14:00–14:10.
- Mỗi bàn giữ riêng 15:10–15:20 làm dự phòng, không nhận thêm tải kế hoạch vào khoảng này.
- Một kiện thường cần 5 phút-bàn; một kiện dễ vỡ cần 10 phút-bàn. Định mức đã gồm kiểm đếm, đóng gói, cân và nhãn; không có thời gian đổi loại phát sinh trong ví dụ.
- Hai người lấy H1, H2 làm từ 14:00 đến 14:20; mỗi đơn dưới đây cần đúng 10 phút-người, gồm cả đưa đủ hàng tới bàn nhận. Không chia một công việc giữa hai người.
- Tất cả ứng viên đã đủ điều kiện tồn, chứng từ và tương thích tuyến. Số kiện dự kiến đã được xác nhận cho kế hoạch này. Mỗi đơn phải đi đủ, chưa được phép tách giao.
- Kho đã duyệt 4 ô chờ đầu vào, mỗi ô chứa trọn hàng của một đơn và được giải phóng khi đơn đóng gói xong; công việc cũ không chiếm các ô này. Các đơn A–E trong sản phẩm mẫu không thu COD.
- Ưu tiên số nhỏ đi trước; nếu cùng ưu tiên thì dùng thời điểm đủ điều kiện sớm hơn, cuối cùng dùng mã đơn để có kết quả xác định.

| Đơn | Ưu tiên | Loại kiện | Số kiện | Tải đóng gói | Tải lấy | Thứ tự xét trong nhóm |
|---|---:|---|---:|---:|---:|---:|
| A | 1 | Thường | 6 | 30 phút-bàn | 10 phút-người | 1 |
| B | 1 | Dễ vỡ | 4 | 40 phút-bàn | 10 phút-người | 2 |
| C | 2 | Thường | 4 | 20 phút-bàn | 10 phút-người | 1 |
| D | 2 | Dễ vỡ | 2 | 20 phút-bàn | 10 phút-người | 2 |
| E | 3 | Dễ vỡ | 1 | 10 phút-bàn | 10 phút-người | 1 |

### 6.2. Tính phần còn nhận mới

| Nguồn lực | Tổng cửa sổ | Công việc cũ | Dự phòng | Còn nhận mới |
|---|---:|---:|---:|---:|
| P1 | 80 phút-bàn | 20 | 10 | 50 phút-bàn thường |
| P2 | 80 phút-bàn | 10 | 10 | 60 phút-bàn phù hợp với hàng dễ vỡ hoặc thường |
| H1 và H2 | 40 phút-người | 0 | 0 trong cửa sổ lấy đã nêu | 40 phút-người |

A, B, C, D có tổng 16 kiện, tải đóng gói 110 phút-bàn và tải lấy 40 phút-người. Phân bổ A+C vào P1 dùng 50 phút-bàn; B+D vào P2 dùng 60 phút-bàn. Cả năng lực tổng và giới hạn bàn dễ vỡ đều được đáp ứng.

Nếu thêm E, tải lấy thành 50 phút-người, vượt 40; tải dễ vỡ thành 70 phút-bàn, vượt phần nhận mới 60 của P2. Không thể nói “chỉ thêm một đơn nên chắc vẫn được”. Bỏ qua một trong hai điểm nghẽn vẫn cho ra quyết định sai. E ở lại hàng đợi ngoại lệ/chuyến sau với lý do và người theo dõi, không được tự cam kết đã kịp chuyến 16:00.

### 6.3. Chứng minh bằng một lịch khả thi

| Người lấy | 14:00–14:10 | 14:10–14:20 |
|---|---|---|
| H1 | Lấy A, đưa đủ hàng đến P1 lúc 14:10 | Lấy C, đưa đủ hàng đến P1 lúc 14:20 |
| H2 | Lấy B, đưa đủ hàng đến P2 lúc 14:10 | Lấy D, đưa đủ hàng đến P2 lúc 14:20 |

| Bàn | Khoảng thời gian | Công việc | Kiểm tra đầu vào |
|---|---|---|---|
| P1 | 14:00–14:20 | Hoàn thành công việc cũ | Đã khóa trong kế hoạch ban đầu |
| P1 | 14:20–14:50 | 6 kiện A | A đã đến lúc 14:10 |
| P1 | 14:50–15:10 | 4 kiện C | C đã đến lúc 14:20 |
| P1 | 15:10–15:20 | Dự phòng | Không tính là tải mới |
| P2 | 14:00–14:10 | Hoàn thành công việc cũ | Đã khóa trong kế hoạch ban đầu |
| P2 | 14:10–14:50 | 4 kiện B | B đến đúng lúc bắt đầu |
| P2 | 14:50–15:10 | 2 kiện D | D đã đến lúc 14:20 |
| P2 | 15:10–15:20 | Dự phòng | Không tính là tải mới |

Lịch không yêu cầu bắt đầu đóng gói trước khi có hàng và không dùng một bàn cho hai việc cùng lúc. Toàn bộ tải mới kết thúc lúc 15:10, còn 10 phút dự phòng mỗi bàn trước giới hạn 15:20.

Khu chờ đầu vào cũng phải đủ chỗ. Trong tình huống đơn giản này, kho dùng một ô cho toàn bộ hàng của một đơn và chỉ giải phóng ô khi hoàn tất đơn đó; các công việc cũ không dùng khu chờ này. A chiếm ô từ 14:10 đến 14:50, B từ 14:10 đến 14:50, C từ 14:20 đến 15:10, D từ 14:20 đến 15:10. Như vậy cần ít nhất **4 ô** trong khoảng 14:20–14:50. Nếu thực tế chỉ có 3 ô, lịch này chưa khả thi dù cả hai bảng tải đều đạt. Phải dời thời điểm lấy, đổi cách cấp hàng hoặc bổ sung vị trí được duyệt; không chất hàng ngoài lối đi rồi coi như không có giới hạn.

### 6.4. Sản phẩm phân tích BA phải bàn giao

Hồ sơ đợt W-1400 cần có: phiên bản kế hoạch, thời điểm chốt, danh sách A–D với phạm vi số lượng, E bị loại cùng lý do, phân bổ người/bàn, định mức đang dùng, cửa sổ dự phòng, nhu cầu ô chờ và các mốc cảnh báo. Khi thay đổi một đầu vào, lưu phiên bản điều chỉnh thay vì ghi đè kết quả gốc.

Nếu 14:05 có yêu cầu đưa E vào, điều phối không chỉ sửa danh sách. Họ phải chứng minh lại cả tải lấy lẫn bàn chuyên dụng, xin quyền thay đổi phạm vi hoặc nguồn lực và thông báo những đơn chịu ảnh hưởng. Chính sách không cho vượt dự phòng thì E không được nhập đợt này.

### 6.5. Bản quyết định phát hành và kết quả đầu-cuối

Bộ sản phẩm chốt gồm **W-1400, phiên bản 1**, người duyệt là trưởng ca theo phân quyền giả định của kho. Phạm vi là A: 6 kiện thường, B: 4 kiện dễ vỡ, C: 4 kiện thường, D: 2 kiện dễ vỡ; E chưa được phát hành. Đính kèm hai lịch ở mục 6.3, định mức của mục 6.1, tối đa 4 ô chờ, dự phòng riêng mỗi bàn và hạn đóng gói 15:20. Bảng quyết định dưới đây là quy tắc của tình huống, không phải thiết lập mặc định của một phần mềm.

| Mã | Điều kiện cần đánh giá | Kết quả và dấu vết phải lưu |
|---|---|---|
| W-R1 | Ứng viên qua cổng nghiệp vụ, có lịch lấy và đóng gói hợp lệ, không vượt 4 ô chờ | Cho chọn vào phiên bản đề nghị; chỉ phát hành sau khi trưởng ca duyệt |
| W-R2 | Một giới hạn không đạt, dù tổng phút-bàn còn đủ | Không phát hành phạm vi vi phạm; lưu giới hạn cụ thể và phương án cần duyệt |
| W-R3 | E xin nhập lúc 14:05, không được bổ sung nguồn lực hoặc dùng dự phòng | Từ chối nhập phiên bản 1 vì vượt 10 phút-người lấy và 10 phút-bàn dễ vỡ; điều phối theo dõi chuyến sau, không xóa E khỏi nhu cầu chưa đáp ứng |
| W-R4 | B thiếu hàng cho một kiện và chưa được duyệt tách | Giữ cả phạm vi B chưa bàn giao; trưởng ca xử lý thiếu và đánh giá lịch mới, không tự cho ba kiện đi để ghi hoàn tất B |
| W-R5 | Kiện đạt kiểm đóng gói và có trên bảng kê chốt nhưng bên nhận chưa xác nhận | Chỉ ghi sẵn sàng xuất; chưa chuyển trách nhiệm và chưa suy ra giao thành công |

**Dữ liệu thực hiện giả định để khép kín nhánh bình thường:** người lấy và bàn thực hiện đúng lịch mục 6.3. Lượng hàng của từng công việc được đối chiếu đủ khi nhận; các sự kiện đặt và nhận tại bàn đều hợp lệ trước khi đóng gói. A và B kiểm đóng gói xong lúc 14:50; C và D xong lúc 15:10. Mỗi kiện có mã riêng theo phạm vi dưới đây; bảng kê BK-1600 phiên bản chốt 1 liên kết đúng các mã kiện và hồ sơ vận chuyển tương ứng theo quy ước kho.

| Đơn | Mã kiện trong bảng kê chốt | Số kiện kiểm đạt | Số kiện bên vận chuyển thực nhận |
|---|---|---:|---:|
| A | A-01 đến A-06, gồm đủ 6 mã liên tiếp | 6 | 6 |
| B | B-01 đến B-04, gồm đủ 4 mã liên tiếp | 4 | 4 |
| C | C-01 đến C-04, gồm đủ 4 mã liên tiếp | 4 | 4 |
| D | D-01 và D-02 | 2 | 2 |

Cửa xuất xác nhận đủ 16 kiện tại đúng khu chuyến trước 15:40. Lúc 15:50, nhân viên cửa xuất và đại diện bên vận chuyển ký đối chiếu **16/16 mã kiện thực nhận** trên BK-1600 phiên bản chốt 1; chứng từ lưu người giao, người nhận, thời điểm và danh sách kiện đã xác nhận. Kết quả là A–D đã bàn giao vận chuyển trước 16:00, W-1400 hoàn tất phạm vi được phát hành; **chưa kiện nào được kết luận đã giao khách chỉ từ bộ bằng chứng này**. E vẫn là nhu cầu chưa được đáp ứng của tập ứng viên. Nếu bên nhận chỉ xác nhận 15 kiện, hệ thống chỉ chuyển đúng 15 kiện đó và giữ ngoại lệ cho kiện thiếu, không dùng tổng trên bảng kê dự kiến để bù bằng chứng.

### 6.6. Vì sao chọn thiết kế này?

1. **Tách tải theo tương thích thay vì chỉ cộng tổng:** phân P1 cho A+C và P2 cho B+D bảo vệ giới hạn dễ vỡ; nếu dồn B sang P1 thì tổng thời gian đẹp cũng không tạo ra năng lực hợp lệ.
2. **Kiểm lịch đầu vào và chỗ chờ cùng lúc:** lịch lấy chứng minh hàng tới trước lúc đóng gói, còn tính 4 ô cho thấy cái giá của lấy sớm. Nhờ vậy không tối ưu quãng đường lấy bằng cách đẩy tắc nghẽn xuống khu đóng gói.
3. **Khóa phiên bản trước khi phát hành:** yêu cầu thêm E hoặc thiếu hàng B phải trở thành quyết định có chủ sở hữu, không sửa âm thầm danh sách khiến người lấy và bàn đóng gói dùng hai kế hoạch khác nhau.
4. **Chốt kết quả theo kiện thực nhận:** kế hoạch, đóng gói và bàn giao là ba lớp bằng chứng khác nhau. Quy tắc này vừa ngăn báo đã bàn giao cho kiện còn trong kho, vừa giữ được đường liên kết tới POD/COD khi những khâu sau phát sinh.

## 7. Luồng quyết định từ kế hoạch đến bàn giao

```mermaid
flowchart TD
    A["Tập nhu cầu xuất cho chuyến"] --> B{"Đủ điều kiện nghiệp vụ?"}
    B -- "Không" --> C["Giữ chờ, ghi lý do và người xử lý"]
    B -- "Có" --> D["Ước tính tải lấy, đóng gói và chỗ chờ"]
    D --> E{"Có lịch khả thi trước các mốc chốt?"}
    E -- "Không" --> F["Chọn lại phạm vi hoặc đề nghị điều chỉnh có duyệt"]
    F --> D
    E -- "Có" --> G["Khóa phiên bản và phát hành đợt"]
    G --> H["Ghi nhận lấy hàng và nhận tại đóng gói"]
    H --> I{"Đủ hàng và đủ bằng chứng?"}
    I -- "Không" --> J["Giữ phần thiếu, đối chiếu ngoại lệ"]
    J --> K{"Được duyệt tách giao?"}
    K -- "Không" --> L["Giữ phạm vi đơn, lập kế hoạch lại"]
    K -- "Có" --> M["Tách phạm vi thực hiện và lưu phần còn lại"]
    I -- "Có" --> N["Kiểm đóng gói và xác nhận kiện"]
    M --> N
    N --> O["Gom đúng chuyến, đối chiếu bảng kê"]
    O --> P["Bên nhận xác nhận thực tế bàn giao"]
```

Sơ đồ không ngụ ý cứ được duyệt tách là chắc chắn kịp chuyến. Phần được tách vẫn phải qua kiểm tra năng lực và giờ chốt còn lại. Nếu vòng điều chỉnh không tìm được lịch hợp lệ, người có quyền phải chốt chuyển chuyến hoặc xử lý cam kết; không lặp tính toán vô hạn trong khi giờ chốt tiếp tục trôi.

Tài liệu Microsoft phân biệt tạo, xử lý và phát hành wave để hình thành công việc lấy hàng; do đó BA không nên gộp “đợt đã tồn tại” với “người lấy đã được phép thực hiện”. Tên trạng thái thực tế cần đối chiếu với sản phẩm mà kho sử dụng. [Tham khảo: Wave creation and processing](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/wave-processing).

## 8. Nhật ký thực hiện và quy tắc chuyển trạng thái

### 8.1. Bộ dữ liệu tối thiểu để kiểm chứng

| Nhóm dữ liệu | Ví dụ trường cần có | Mục đích |
|---|---|---|
| Kế hoạch | Mã đợt, phiên bản, chuyến, hạn từng công đoạn, người duyệt | Giải thích vì sao công việc được nhận hoặc loại |
| Phạm vi nhu cầu | Mã đơn, dòng hàng, lượng được phép lấy, phần còn lại | Ngăn phát hành trùng và mất dấu giao một phần |
| Công việc | Mã công việc, người nhận, nguồn, đích, lượng kế hoạch và thực hiện | Đối chiếu hàng dịch chuyển với nhiệm vụ được giao |
| Sự kiện quét | Mã sự kiện, mã công việc/kiện, loại thao tác, lượng, vị trí, người, thiết bị | Chứng minh điều gì đã xảy ra ở đâu |
| Thời gian | Thời điểm xảy ra, múi giờ, thời điểm máy chủ tiếp nhận | Phân biệt thực hiện muộn với gửi dữ liệu muộn |
| Liên kết kiện | Mã kiện, thành phần đơn/dòng hàng, vận đơn liên quan | Đối chiếu vật lý, vận chuyển và trách nhiệm |
| Ngoại lệ | Mã lý do, bằng chứng, quyết định, người có quyền, phạm vi bị ảnh hưởng | Không biến xử lý ngoại lệ thành sửa trạng thái không dấu vết |
| Bàn giao | Bảng kê phiên bản chốt, các kiện thực nhận, người giao/nhận, thời điểm, bằng chứng | Xác định chuyển trách nhiệm thực tế |

Có thể bổ sung trường theo hệ thống, nhưng không lấy số thứ tự bản ghi làm thứ tự nghiệp vụ duy nhất. GS1 EPCIS phân biệt thời điểm sự kiện với thời điểm kho dữ liệu ghi nhận sự kiện; sự khác biệt này hữu ích khi phân tích đồng bộ muộn. Cơ chế xử lý trùng và quy tắc chuyển trạng thái của kho vẫn phải được đặc tả riêng. [Tham khảo: GS1 EPCIS 2.0](https://ref.gs1.org/standards/epcis/2.0.0/).

### 8.2. Những bước chuyển không được gộp

| Từ | Sang | Điều kiện tối thiểu trong tình huống này |
|---|---|---|
| Ứng viên | Đã xếp đợt | Qua cổng điều kiện, có lịch và tài nguyên, chưa có phân công trùng |
| Đã xếp đợt | Được phép lấy | Phiên bản đợt được duyệt/phát hành; công việc đến đúng người hoặc hàng đợi |
| Được phép lấy | Lấy hoàn tất | Đủ lượng xác nhận hợp lệ cho phạm vi công việc; ngoại lệ thiếu đã giải quyết hoặc tách rõ |
| Lấy hoàn tất | Đã nhận tại đóng gói | Có xác nhận giao-nhận tại vị trí đích, không chỉ thao tác rời vị trí nguồn |
| Đã nhận tại đóng gói | Kiện sẵn sàng xuất | Kiểm đủ thành phần, đóng kiện, nhãn và yêu cầu chất lượng đã đạt |
| Kiện sẵn sàng xuất | Đã bàn giao vận chuyển | Kiện có trên bảng kê chốt và được bên nhận xác nhận thực tế |

Trạng thái tổng của đợt là kết quả tổng hợp các phạm vi con. Đợt có một đơn bị giữ chờ có thể được hiển thị “đang xử lý ngoại lệ” theo chính sách, nhưng không được báo tất cả đơn đã hoàn tất lấy. Tương tự, một đơn có hai kiện, mới bàn giao một kiện thì chỉ phần tương ứng được bàn giao; không kéo toàn đơn sang “đã giao hãng vận chuyển”.

### 8.3. Ví dụ quét trùng, sai thứ tự và mất kết nối

Giả sử công việc T-A lấy một phần hàng của A. Nhật ký máy chủ nhận như sau:

| Mã sự kiện | Thời điểm thực hiện | Thời điểm tiếp nhận | Nội dung | Kết quả xử lý mong đợi |
|---|---|---|---|---|
| EV-101 | 14:08 | 14:08 | T-A xác nhận lấy 6 đơn vị | Cộng lượng hợp lệ đúng một lần sau kiểm tra phạm vi |
| EV-101 gửi lại | 14:08 | 14:09 | Thiết bị gửi lại nguyên sự kiện | Không cộng thêm 6; giữ dấu nhận lặp để tra cứu |
| EV-103 | 14:10 | 14:10 | Bàn nhận xác nhận 6 đơn vị | Kiểm tra liên kết và tính đầy đủ của chuỗi chứng cứ |
| EV-102 | 14:09 | 14:16 | Người lấy xác nhận đặt hàng tại vị trí bàn nhận, gửi bù do mất mạng | Bổ sung lịch sử; tính lại điều kiện liên quan mà không tự phát hành việc lấy lần hai |

Trong ví dụ, “6 đơn vị” là lượng hàng của công việc, **không mặc định là 6 kiện** của kế hoạch đóng gói. Cần đối chiếu thành phần để biết những đơn vị ấy hình thành kiện nào.

Kho chọn chính sách yêu cầu cả đặt hàng và nhận hàng: EV-103 đến trước EV-102 thì giao dịch nhận được giữ trạng thái chờ đối chiếu; chưa kích hoạt xác nhận sẵn sàng đóng gói cho phạm vi đó. Sau khi EV-102 đến và chuỗi khớp lượng, vị trí, công việc thì mới hoàn tất điều kiện. Nếu nhật ký mâu thuẫn, chuyển ngoại lệ thay vì tự lấy bản đến sau đè bản trước.

Nếu EV-101 gửi lại với cùng mã nhưng lượng khác, đó không phải bản lặp hợp lệ: giữ bản ghi xung đột, không tự cộng chênh lệch. Nếu hai mã sự kiện khác nhau cùng báo lấy một lượng khiến tổng vượt lượng được phép, phải chặn phần vượt và đối chiếu thực địa. Chỉ chống trùng theo mã sự kiện là chưa đủ để bảo vệ giới hạn nghiệp vụ.

Việc thiết bị chưa gửi kết quả không chứng minh hàng chưa được lấy. Trước khi cấp lại nhiệm vụ, điều phối cần khóa phạm vi có nguy cơ trùng, kiểm tra người/thiết bị gốc và hàng tại nguồn-đích. Nếu cấp công việc thay thế, phải ghi quyết định, liên kết việc cũ và cơ chế xử lý kết quả gửi bù.

## 9. Điều hành ngoại lệ mà không làm sai cam kết

| Sự kiện | Không được làm | Quyết định cần ghi và bằng chứng để tiếp tục |
|---|---|---|
| Đơn khẩn đến sau chốt | Chèn vào đợt đã phát hành chỉ bằng cách sửa ưu tiên | Tạo yêu cầu điều chỉnh; kiểm lại cả nguồn lực lấy, đóng gói, chỗ chờ; duyệt ảnh hưởng tới các đơn khác |
| Bàn P2 dừng hoạt động | Chuyển toàn bộ hàng dễ vỡ qua P1 dù P1 không đủ điều kiện | Ước tính thời gian khôi phục, tìm nguồn lực tương thích hoặc chuyển chuyến; lưu phạm vi và người chịu trách nhiệm |
| Thiếu hàng của B | Tự giảm lượng xuất rồi đóng toàn đơn là hoàn tất | Kiểm tồn và nhật ký; chọn giữ cả đơn hoặc xin duyệt tách; xác định phần đã lấy, chưa lấy và lượng đặt lại kế hoạch |
| Số kiện thực tế tăng | Giữ nguyên tải chỉ vì số đơn không đổi | Ước tính tải bổ sung, kiểm vật tư/nhãn/chỗ chờ và giờ chốt; cập nhật kế hoạch có phiên bản |
| Nhãn đã in nhưng kiện chưa qua kiểm | Đếm vào số kiện sẵn sàng bàn giao | Chỉ ghi nhận đã có nhãn; chờ bằng chứng kiểm đóng gói đạt |
| Không có xác nhận phía nhận ở cửa xuất | Kết luận hãng vận chuyển đã nhận vì bảng kê đã in | Giữ trạng thái chờ bàn giao, kiểm kiện thực tế và bằng chứng giao-nhận |
| Quét nhận muộn sau giờ chốt | Mặc định trễ hoặc mặc định đúng giờ chỉ theo thời điểm đồng bộ | Đối chiếu thời điểm thực hiện có bằng chứng, thiết bị, vị trí và chính sách khóa bảng kê; ghi ngoại lệ nếu cần |
| Một kiện bị loại khỏi bảng kê chốt | Xóa kiện khỏi lịch sử đơn và coi đã đi đủ | Cập nhật đúng phạm vi thực nhận, giữ kiện còn lại và lập kế hoạch xử lý tiếp |

### 9.1. Giao một phần phải được thiết kế trước khi cho phép

Giả sử B dự kiến bốn kiện nhưng chỉ có đủ hàng để hình thành ba kiện trước hạn. Cần xác định hợp đồng có cho đi một phần hay không; nếu có, người nào được duyệt; phần đi được gồm dòng nào và lượng bao nhiêu; vận đơn, chứng từ và thông tin khách bị ảnh hưởng thế nào. Không suy ra “3/4 kiện” đồng nghĩa “75% số tiền” vì giá trị từng phần có thể khác nhau.

Nếu không được tách, giữ phạm vi đơn theo quy tắc đã duyệt và lập lại kế hoạch. Nếu được tách, ba kiện có thể tiếp tục sau khi kiểm đủ điều kiện; phần còn lại có mã theo dõi, chủ sở hữu và hạn xử lý. Việc giải phóng năng lực do phần thiếu chỉ được dùng cho công việc khác khi còn đủ thời gian và đã cập nhật kế hoạch, không biến thành một suất trống tưởng tượng trên báo cáo.

### 9.2. Từ xuất kho đến POD và COD: ranh giới cần giữ

Bằng chứng giao hàng cho người nhận cuối (*POD*) thuộc khâu giao nhận, không thể được thay bằng quét hoàn tất lấy hàng ở kho. COD cũng không được ghi đã thu chỉ vì kiện đã đóng gói. Khi tách đơn để kịp đợt, phải giữ cách phân bổ số tiền thu hộ đã được bên có quyền chấp thuận tới phần thực sự đi giao.

Ví dụ độc lập: đơn Z được duyệt tách thành Z-1 thu 300.000 đồng và Z-2 thu 200.000 đồng. Hai kiện có POD hợp lệ cho hai lần giao tương ứng, nhật ký thu hợp lệ tổng 500.000 đồng. Sự kiện thu Z-2 gửi lặp không làm tổng thành 700.000 đồng. Bảng kê nộp tiền chỉ có 490.000 đồng thì còn chênh 10.000 đồng cần đối soát theo người thu, lần giao và chứng từ; không sửa tiền phải thu thành 490.000 đồng để khớp sổ. Ví dụ giả định không có phí hoặc khoản bù trừ được duyệt; nếu có thì phải thể hiện riêng trong phương trình đối soát.

Ràng buộc này tác động ngược về gom đợt: không tách lấy, tách kiện hoặc chuyển chuyến theo cách làm mất liên kết nghĩa vụ tài chính của phần còn lại.

## 10. Trách nhiệm vận hành và tín hiệu cần theo dõi

| Vai trò | Quyết định hoặc xác nhận chính | Không mặc nhiên có quyền |
|---|---|---|
| Điều phối kho | Chốt tập ứng viên, lập và theo dõi kế hoạch đợt | Tự đổi cam kết khách hoặc chính sách COD |
| Trưởng ca | Xác nhận năng lực, duyệt điều chỉnh trong thẩm quyền, xử lý điểm nghẽn | Xóa lịch sử để hợp thức hóa việc quá tải |
| Nhân viên lấy hàng | Thực hiện đúng phạm vi, ghi nhận thiếu và bàn giao hàng tới đích | Tự quyết định giao thiếu cho khách |
| Bộ phận đóng gói | Xác nhận hàng nhận, kết quả kiểm đóng kiện, tải bổ sung | Xác nhận thay việc hãng vận chuyển đã nhận |
| Cửa xuất và bên nhận | Đối chiếu kiện thực tế, bảng kê và bằng chứng giao-nhận | Coi kiện chưa có mặt là đã nhận vì có tên trên danh sách |
| Chăm sóc khách/kinh doanh theo phân quyền | Phê duyệt hoặc thông báo thay đổi phạm vi, cam kết khi cần | Bỏ qua hạn chế an toàn và tương thích đóng gói |
| Đối soát COD | Đối chiếu tiền phải thu, đã thu và đã nộp theo bằng chứng | Dùng trạng thái đợt kho làm bằng chứng đã thu tiền |

Các tín hiệu nên gắn với một hành động cụ thể:

- **Dự báo hoàn tất theo bàn vượt 15:20:** trưởng ca xác nhận phương án, không chỉ đổi màu cảnh báo.
- **Hàng chờ đóng gói vượt số ô cho phép:** giảm hoặc tạm dừng phát hành phạm vi chưa bắt đầu; không che số hàng đang ở xe đẩy.
- **Lượng lấy xác nhận khác lượng nhận tại bàn:** kiểm giao-nhận trước khi đóng kiện liên quan.
- **Số kiện thực tế khác dự kiến:** cập nhật tải và kiểm ảnh hưởng tới bảng kê, vật tư, COD nếu có.
- **Tỷ lệ dùng dự phòng cao nhiều ca:** xem lại định mức, thời điểm phát hành và biến động; không coi dự phòng là năng lực thường xuyên.

Khi báo cáo tỷ lệ đúng hạn phải ghi rõ mẫu số. Ví dụ “16/16 kiện thuộc A–D đã được bên nhận xác nhận trước 16:00” khác “4/5 đơn ứng viên được chọn vào đợt”. Một chỉ số phản ánh thực hiện, chỉ số kia phản ánh khả năng đáp ứng nhu cầu. Loại E khỏi đợt không được dùng để làm biến mất việc E chưa đạt cam kết ban đầu nếu E vốn có cam kết cho chuyến đó.

## 11. Tiêu chí nghiệm thu mẫu

Các tiêu chí dưới đây dùng dữ kiện W-1400 và chính sách đã nêu; khi áp dụng thực tế phải thay bằng tham số và thẩm quyền đã được doanh nghiệp thống nhất.

| Mã | Cho trước | Khi | Thì |
|---|---|---|---|
| AC-01 | P1 còn 50, P2 còn 60 phút-bàn; hai người lấy còn 40 phút-người | Điều phối chọn A–D | Kế hoạch ghi đủ tải theo bàn, 40 phút-người, 4 ô chờ và lịch đầu vào; được phát hành nếu các cổng khác đạt |
| AC-02 | A–D đã dùng hết phần nhận mới được duyệt | Yêu cầu thêm E mà không thêm nguồn lực | Không cho phát hành E trong phạm vi đó; nêu cả thiếu tải lấy và thiếu bàn dễ vỡ, không chỉ báo “đợt đầy” |
| AC-03 | P1 không đủ điều kiện đóng hàng dễ vỡ | Điều phối chuyển B sang P1 | Không chấp nhận phương án dù tổng phút-bàn của cả kho có vẻ còn đủ |
| AC-04 | Một sự kiện lấy hợp lệ đã được áp dụng | Cùng mã và cùng nội dung được gửi lại | Lượng thực hiện, tải hoàn thành và tồn không tăng lần hai; có dấu vết nhận lặp |
| AC-05 | Sự kiện nhận tới trước sự kiện đặt hàng bắt buộc vì mất kết nối | Dữ liệu nhận được tiếp nhận | Giữ chờ đối chiếu; không cấp lại việc lấy tự động; chỉ chuyển tiếp khi đủ bằng chứng hoặc có xử lý ngoại lệ được duyệt |
| AC-06 | B thiếu hàng cho một kiện, chưa có quyền tách | Ba kiện còn lại hoàn tất kiểm đóng gói | Không đánh dấu toàn đơn đã hoàn tất; phần đi và phần giữ được quyết định đúng thẩm quyền |
| AC-07 | Kiện đã có nhãn và nằm trên bảng kê dự kiến | Chưa có xác nhận thực nhận của hãng vận chuyển | Không chuyển kiện sang đã bàn giao và không ghi đã thu COD |
| AC-08 | Bàn P2 ngừng lúc đang xử lý đợt | Trưởng ca điều chỉnh kế hoạch | Lưu bản trước/sau, phạm vi bị ảnh hưởng, người duyệt và dự báo mới; không xóa sự kiện thực hiện đã có |

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả trong kho | Cách sửa đặc tả |
|---|---|---|
| Dùng số đơn làm năng lực duy nhất | Nhận quá nhiều đơn phức tạp | Quy đổi theo tải và tương thích, giữ số đơn làm chỉ số bổ sung |
| Chỉ kiểm tổng năng lực cả ca | Không thấy dồn hàng trước giờ chốt | Chia cửa sổ thời gian và kiểm lịch đầu vào |
| Cho hàng vào đợt theo giờ tạo đơn | Đơn chưa đủ điều kiện vẫn chiếm suất | Chốt thời điểm đạt điều kiện và lý do giữ chờ |
| Tính một người ở hai khâu cùng lúc | Lịch đẹp nhưng không thực hiện được | Dùng lịch nguồn lực có khoảng thời gian không chồng lấn |
| Coi ngưỡng tự gom là bảo đảm kịp chuyến | Tự động hóa phát hành đợt quá tải | Kiểm thêm tải, lịch, chỗ chờ và giới hạn loại hàng |
| Hủy việc cũ để xử lý thiết bị mất mạng | Kết quả gửi bù gây lấy trùng | Khóa phạm vi, đối chiếu và liên kết công việc thay thế |
| Đóng toàn đơn theo một kiện thành công | Mất dấu phần còn lại và sai COD | Tổng hợp từ kiện và số lượng, giữ ngoại lệ ở đúng phạm vi |
| Đổi giờ chốt sau khi đã trễ | Báo cáo đúng hạn sai bản chất | Giữ mốc cam kết gốc, lưu lần đổi và lý do riêng |

## Bài thực hành

### 1. Tổng tải đạt nhưng bàn chuyên dụng không đạt

**Dữ kiện:** Cửa sổ đóng gói dài 60 phút cho mỗi bàn P1, P2. P1 chỉ làm thường, P2 làm được cả thường và dễ vỡ. Mỗi bàn đã có 10 phút công việc cũ ở đầu cửa sổ và giữ 10 phút dự phòng ở cuối cửa sổ. Ba đơn đều đủ điều kiện, hàng đã có sẵn tại bàn lúc đầu cửa sổ: M gồm 6 kiện thường, mỗi kiện 5 phút; N gồm 4 kiện dễ vỡ, mỗi kiện 10 phút; Q gồm 1 kiện dễ vỡ, 10 phút. Thứ tự ưu tiên M, N, Q. Mỗi đơn phải đi đủ, không có bàn hoặc ca bổ sung.

**Yêu cầu:** Tính năng lực nhận mới, chọn tập khả thi theo ưu tiên và giải thích vì sao không thể chỉ so 80 phút tải với 80 phút năng lực tổng.

### 2. Chỗ chờ làm lịch đợt không khả thi

**Dữ kiện:** Bốn đơn A, B, C, D đã đủ điều kiện, chưa được tách giao; A có 6 kiện thường, B có 4 kiện dễ vỡ, C có 4 kiện thường, D có 2 kiện dễ vỡ. Một công việc lấy trọn một đơn cần 10 phút-người, gồm cả đưa hàng tới bàn nhận, không chia cho hai người. H1 làm 14:00–14:20; H2 làm 14:00–14:50, không có công việc khác. Khu chờ có đúng 3 ô, mỗi đơn chiếm một ô từ lúc nhận đủ hàng đến khi đóng gói xong; công việc cũ không dùng khu chờ này. P1 chỉ làm thường, có việc cũ đến 14:20, đóng A 14:20–14:50 rồi C 14:50–15:10. P2 làm được dễ vỡ, có việc cũ đến 14:10, đóng B 14:10–14:50 rồi D 14:50–15:10. Hai bàn giữ 15:10–15:20 làm dự phòng; không đổi lịch đóng gói. Lịch lấy đề xuất ban đầu cho H1 lấy A rồi C, H2 lấy B rồi D, đều bắt đầu lúc 14:00 và kết thúc lúc 14:20. Có thể dời việc lấy D nhưng hàng phải tới P2 không muộn hơn 14:50.

**Yêu cầu:** Xác định khoảng vượt ô của lịch cũ và đề xuất một lịch lấy mới không vượt 3 ô, không dùng thêm người và không làm muộn đóng gói D.

### 3. Một đơn, hai kiện, ba loại bằng chứng

**Dữ kiện:** Đơn R được phép tách hai kiện R-1 và R-2. R-1 có COD 300.000 đồng; R-2 có COD 200.000 đồng. Cả hai đã hoàn tất đóng gói, nhưng bảng kê chốt chuyến đầu chỉ có R-1 và bên nhận chỉ ký nhận R-1. R-2 vẫn nằm ở khu giữ hàng. Sau đó R-1 được giao thành công, có POD và sự kiện thu 300.000 đồng gửi hai lần cùng mã. Bảng kê nộp tiền cho phạm vi R-1 ghi 290.000 đồng; không có phí hoặc khoản bù trừ được duyệt. R-2 chưa phát sinh lần giao.

**Yêu cầu:** Nêu trạng thái xuất kho và giao nhận của từng kiện; số tiền đã thu hợp lệ, tiền còn phải thu khi giao phần còn lại và chênh lệch cần đối soát. Chỉ ra vì sao hoàn tất đóng gói toàn đơn không đủ để kết luận đã giao hoặc đã thu đủ.

### 4. Thiết kế điều chỉnh đợt sau sự cố bàn chuyên dụng

**Dữ kiện:** Đợt W-1700 đã phát hành lúc 16:00 cho hai đơn U và V, hạn đóng gói 16:50, hãng vận chuyển chốt thực nhận 17:10. Cần đủ 20 phút sau đóng gói để đưa kiện tới cửa xuất, đối chiếu và hoàn tất tiếp nhận; không dùng thời gian này cho đóng gói. U gồm 4 kiện thường, mỗi kiện 5 phút-bàn; V gồm 2 kiện dễ vỡ, mỗi kiện 10 phút-bàn. Tất cả hàng đến bàn lúc 16:10, hai ô chờ đủ dùng. P1 chỉ đóng thường; P2 đóng được dễ vỡ; không có nguồn lực khác, không được tách giao. Kế hoạch phiên bản 1 xếp U trên P1 16:10–16:30 và V trên P2 16:10–16:30. Lúc 16:05, P2 hỏng và được xác nhận chỉ hoạt động lại từ 16:40. Trưởng ca có quyền chuyển chuyến và duyệt phiên bản kế hoạch mới, không có quyền đổi mốc cam kết gốc. Sự kiện lấy V mã EV-V01 báo 2 đơn vị hàng, thực hiện 16:08 nhưng gửi bù 16:18; cùng mã và nội dung được gửi lại 16:19. Hai đơn vị hàng này tạo đủ 2 kiện V sau khi kiểm đóng gói. Đến 17:00, bên vận chuyển chỉ ký nhận đủ bốn kiện U.

**Yêu cầu:** Nộp bản quyết định điều chỉnh có phạm vi và người duyệt; tính thời điểm sớm nhất V đóng gói xong và chỉ ra mốc không đạt; nêu cách xử lý hai bản EV-V01 và việc cấp lại công việc khi chưa nhận đồng bộ. Viết ba tiêu chí Given–When–Then riêng cho khả thi nguồn lực, xử lý trùng và xác nhận bàn giao; kết luận trạng thái đúng của U, V lúc 17:00.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**1.** Mỗi bàn còn 40 phút nhận mới, tổng 80. M tải 30, N tải 40, Q tải 10, tổng 80. Tuy nhiên N+Q cần 50 phút dễ vỡ trong khi P2 chỉ có 40; P1 không thay thế được. Chọn M và N, để Q chờ xử lý. Có thể xếp M trên P1 và N trên P2 trong phần thời gian được phép, giữ nguyên dự phòng.

**2.** Lịch cũ cần 4 ô trong 14:20–14:50. Giữ A và B đến 14:10, C đến 14:20; cho H2 lấy D từ 14:40 đến 14:50. Trước 14:50 chỉ có A, B, C chiếm tối đa 3 ô. Tại 14:50, xác nhận hoàn tất và giải phóng ô A, B trước khi nhận D vào ô; lúc đó chỉ còn C và D. D bắt đầu đóng gói lúc 14:50 như cũ, kết thúc 15:10. H2 có một khoảng chờ, nhưng không tăng số phút-người thực hiện. Quy tắc thứ tự giải phóng/nhận tại ranh giới 14:50 cần được quy định rõ trong vận hành.

**3.** R-1 đã bàn giao rồi giao thành công; R-2 mới sẵn sàng xuất, chưa bàn giao và chưa có lần giao. Tiền thu hợp lệ là 300.000 đồng, không phải 600.000. Phần còn lại dự kiến phải thu khi R-2 được giao là 200.000 đồng. Chênh lệch thu-nộp của R-1 là 10.000 đồng; không cộng nó thành tiền khách còn nợ cho R-2 và không coi toàn đơn đã thu đủ. Cần giữ liên kết POD, sự kiện thu, bảng kê nộp và người chịu trách nhiệm để xử lý chênh lệch.

**4.** Giữ U trên P1 theo lịch; trưởng ca duyệt W-1700 phiên bản 2, giữ bản 1 và lý do P2 hỏng, đánh dấu V chuyển chuyến với người theo dõi. V sớm nhất đóng trên P2 từ 16:40 đến 17:00, vượt hạn đóng gói 16:50. Cộng 20 phút đưa ra cửa xuất và hoàn tất tiếp nhận thì sớm nhất 17:20, vượt cả chốt 17:10. Vì vậy trưởng ca chuyển chuyến V, giữ cam kết gốc để báo cáo ảnh hưởng. Không chuyển V sang P1 vì P1 không đủ điều kiện.

EV-V01 chỉ cộng 2 đơn vị hàng một lần khi hợp lệ; bản nhận 16:19 chỉ ghi dấu lặp. Trước 16:18, thiếu đồng bộ không đủ căn cứ cấp lại việc lấy: khóa phạm vi V, hỏi người thực hiện và đối chiếu hàng nguồn/đích; chỉ cấp thay thế theo quyết định có liên kết việc cũ. Không đổi 2 đơn vị hàng thành 2 kiện sẵn sàng xuất trước bằng chứng kiểm đóng gói.

- **AC về nguồn lực:** Given P2 chỉ chạy lại 16:40 và V cần 20 phút-bàn dễ vỡ, When lập lại lịch, Then báo sớm nhất 17:00, không đạt 16:50, chặn phát hành phương án cũ và lưu quyết định chuyển chuyến có duyệt.
- **AC về quét lặp:** Given EV-V01 hợp lệ đã cộng 2 đơn vị, When cùng mã/nội dung tới lần hai, Then tổng vẫn là 2, không tạo việc hoặc kiện mới và lưu dấu nhận lặp để kiểm tra.
- **AC về bàn giao:** Given bảng kê chốt và xác nhận phía nhận chỉ gồm U-01, U-02, U-03, U-04, When chốt kết quả lúc 17:00, Then U đã bàn giao 4/4 kiện, V chưa bàn giao; không đánh dấu toàn bộ W-1700 hoặc cả hai đơn đã được vận chuyển nhận. Dữ kiện không có POD nên chưa kết luận U giao khách thành công.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giờ chốt đủ điều kiện vào đợt phải khác giờ hãng vận chuyển chốt tiếp nhận?
2. Tổng tải thấp hơn tổng phút-bàn còn lại có đủ để phát hành đợt không? Nêu hai ràng buộc khác cần kiểm tra.
3. Đợt, công việc lấy và kiện có phải luôn quan hệ một-một không? Cần giữ liên kết nào để tránh đánh dấu nhầm toàn đơn?
4. Khi sự kiện nhận tại bàn đến máy chủ trước sự kiện đặt hàng bắt buộc, vì sao không nên tự cấp lại việc lấy hoặc ghi nhận đủ chuỗi bằng chứng?
5. Một kiện có nhãn và tên trên bảng kê dự kiến chứng minh được điều gì, và còn thiếu gì để chuyển trách nhiệm cho bên vận chuyển?
6. Khi một phần đơn được chuyển chuyến, vì sao không được phân bổ COD đơn giản theo tỷ lệ số kiện hoặc sửa tiền phải thu cho bằng tiền đã nộp?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

**1.** Chốt đầu vào xác định phạm vi được phép xếp, còn chốt tiếp nhận là hạn bằng chứng bên vận chuyển thực nhận. Giữa hai mốc còn lấy, nhận, đóng gói và gom cửa xuất; dùng chung một giờ sẽ che mất thời gian cần để hoàn tất các khâu đó.

**2.** Chưa đủ. Phải kiểm tương thích bàn/kỹ năng và thời điểm hàng tới; còn phải kiểm ô chờ, công việc liên tục, thiết bị dùng chung và tải lấy. Một kiện dễ vỡ không dùng được phút rảnh của bàn thường, cũng không thể đóng trước lúc có hàng.

**3.** Không. Một đợt có nhiều việc, một việc có thể phục vụ một phần nhu cầu, một đơn có nhiều kiện. Cần truy từ đơn/dòng và lượng được phép sang công việc, thành phần từng kiện, vận đơn và phạm vi thực nhận; nếu không, hoàn tất một kiện dễ kéo sai trạng thái toàn đơn.

**4.** Thứ tự máy chủ nhận không phải thứ tự thực địa. Theo chính sách bài này, nhận được giữ chờ đối chiếu đến khi sự kiện đặt hợp lệ hoặc ngoại lệ được duyệt; cấp lại việc có thể lấy trùng, còn chuyển tiếp ngay sẽ bỏ mất điều kiện bằng chứng đã quy định.

**5.** Nó chứng minh đã tạo nhãn và có kế hoạch bàn giao, không tự chứng minh kiện đã qua kiểm đóng gói hoặc có mặt ở cửa xuất. Chuyển trách nhiệm cần đối chiếu kiện thực tế với bảng kê chốt và xác nhận phía nhận có người, thời điểm, bằng chứng phù hợp.

**6.** Giá trị các kiện có thể khác nhau nên phải dùng phân bổ được duyệt cho phần thực đi. Chênh thu-nộp thuộc đối soát theo người thu/lần giao/chứng từ, không phải căn cứ giảm nghĩa vụ khách hoặc đẩy tiền thiếu sang kiện chưa giao; giữ riêng phải thu, đã thu và đã nộp mới tìm được trách nhiệm.

</details>

## Checklist nghiệm thu

- [ ] Ghi riêng chốt đủ điều kiện, phát hành lấy, hạn đóng gói, gom cửa xuất và chốt phía nhận, có múi giờ và quy tắc tại ranh giới.
- [ ] Tập ứng viên có phạm vi dòng/lượng, lý do đủ hoặc chưa đủ điều kiện; không phân bổ trùng lượng tồn hay công việc.
- [ ] Tải lấy và đóng gói dùng đúng phút-người/phút-bàn, định mức có phạm vi và không trừ hai lần việc cũ, giờ nghỉ hoặc dự phòng.
- [ ] Mỗi loại hàng được xếp vào người/bàn tương thích; không tính một người hoặc thiết bị cho hai công việc đồng thời.
- [ ] Lịch cho thấy hàng đến trước khi đóng gói, công việc liên tục có khe đủ dài và phần dự phòng không bị dùng âm thầm.
- [ ] Tính số ô chờ theo khoảng chiếm dụng thực tế, gồm quy tắc giải phóng và nhận ở cùng một mốc thời gian.
- [ ] Mọi thêm/bớt phạm vi sau phát hành có phiên bản, người duyệt, lý do và đánh giá lại các mốc bị ảnh hưởng.
- [ ] Đã thử quét trùng, cùng mã khác nội dung, sai thứ tự và gửi bù mất mạng; không nhân lượng hoặc cấp lại việc chỉ vì thiếu đồng bộ.
- [ ] Nhánh thiếu hàng/tách giao giữ rõ phần đi, phần còn lại, người xử lý và phân bổ COD được duyệt nếu có.
- [ ] Kết quả bàn giao dựa trên mã kiện thực nhận của bảng kê chốt; không dùng nhãn, đóng gói hay hoàn tất đợt làm POD hoặc bằng chứng thu COD.

## Tổng kết

**Kết luận:** Một đợt tốt phải khả thi ở cả đầu vào, nguồn lực và thời hạn bàn giao; đồng thời giữ rõ phạm vi của từng đơn, công việc và kiện. Mục tiêu không phải đợt có nhiều đơn nhất, mà là phát hành đúng lượng có thể hoàn tất, phát hiện sớm phần không kịp và để lại đủ bằng chứng cho lần bàn giao tiếp theo.

## Tài liệu tham khảo

- [Microsoft Learn — Wave templates](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/wave-templates): tài liệu sản phẩm mô tả tiêu chí chọn đợt, xử lý thủ công/tự động và các ngưỡng theo trọng lượng, số shipment hoặc số dòng. Đây là ví dụ về cách hệ thống tổ chức wave; các ngưỡng này không thay cho bài toán năng lực theo giờ của kho trong bài học.
- [Microsoft Learn — Packing work](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/packing-work): tham khảo sự tách biệt giữa công việc đóng gói và xử lý xuất, bao gồm khả năng xử lý phần đã đóng khi phần khác chưa đóng trong sản phẩm này. Doanh nghiệp vẫn phải quy định quyền tách giao và phạm vi chứng từ của mình.
- [Microsoft Learn — Control warehouse work by using work templates and location directives](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/control-warehouse-location-directives): tham khảo các tiêu chí chia công việc như thời gian lấy ước tính, thể tích, trọng lượng và số lượng; không mặc định một công việc luôn bằng một đơn.
- [GS1 — EPCIS 2.0](https://ref.gs1.org/standards/epcis/2.0.0/): nền tảng tham khảo cho dữ liệu sự kiện truy vết. Không phải mọi hệ thống kho đều triển khai EPCIS; yêu cầu bằng chứng, thời gian và đối chiếu trong bài cần được ánh xạ vào dữ liệu thực tế sẵn có.
