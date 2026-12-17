# Giao tới kho doanh nghiệp với lịch hẹn và quy định tiếp nhận riêng

> **Trọng tâm bài học:** Biến lịch hẹn và quy định riêng của kho doanh nghiệp thành điều kiện tiếp nhận có phiên bản, có người quyết định và có bằng chứng cho từng phần hàng. **Nguyên tắc cốt lõi:** Lịch được xác nhận, xe qua cổng và kiện được quét là ba loại sự kiện khác với chấp nhận hàng; chỉ tổng hợp kết quả giao từ phạm vi ký nhận hợp lệ, không suy ra từ vị trí xe hay số lần quét.

## Mục tiêu học tập

- Phân biệt lịch hẹn, đơn hàng, kiện hàng, vận đơn và lần giao khi một chuyến ghé kho chỉ được nhận một phần.
- Lập hồ sơ quy định tiếp nhận có phiên bản, mốc đo đúng hẹn và điều kiện giữ hoặc giải phóng năng lực.
- Thiết kế quy tắc chuyển trạng thái dựa trên quyền người nhận, nhật ký quét và bằng chứng tiếp nhận theo từng kiện/mặt hàng.
- Kiểm chứng kết quả nhận hàng khi bản tin bị gửi trùng, tới sai thứ tự hoặc được đồng bộ sau mất kết nối.
- Tính lượng còn lại, thời gian chờ và chênh lệch COD theo đúng đơn vị, phạm vi và nghĩa vụ đã duyệt.
- Viết tiêu chí nghiệm thu để lịch đã dùng hoặc lần giao đã kết thúc không che mất hàng và tiền còn phải xử lý.

## 1. Bản chất của bài toán giao tới kho doanh nghiệp

Giao tới kho doanh nghiệp không kết thúc ở việc xe tìm được đúng địa chỉ. Một kho có thể chỉ cho xe vào khi có lịch hẹn đã xác nhận, hồ sơ giao hàng đúng mẫu, loại xe phù hợp và người nhận có thẩm quyền. Hàng đã qua cổng, đã xuống xe hoặc đã được quét ở cửa nhận vẫn chưa đồng nghĩa với việc doanh nghiệp đã chấp nhận hàng.

Đối với phân tích nghiệp vụ logistics, mục tiêu là nối được ba chuỗi thông tin:

- **Cam kết tiếp nhận:** kho nào nhận, nhận gì, trong khung giờ nào, với điều kiện nào.
- **Diễn biến giao nhận:** xe đến, chờ, vào cửa dỡ hàng, kiểm đếm, nhận hoặc từ chối từng phần.
- **Kết quả bàn giao:** lượng hàng được chấp nhận, chứng từ xác nhận, trách nhiệm giữ hàng còn lại và nghĩa vụ thu hộ nếu có.

Bài học tập trung vào hàng hóa thông thường, không nguy hiểm. Việc theo dõi xe, kiện và người giao phải có phạm vi được phép, minh bạch với các bên liên quan và chỉ phục vụ điều phối, bàn giao, đối soát. Không coi quyền đặt lịch là quyền xem toàn bộ hoạt động của kho hoặc vị trí của đối tác ngoài chuyến giao được giao quyền.

### Ví dụ mở đầu

Một xe chở bốn kiện tới trung tâm phân phối. Cổng bảo vệ xác nhận xe đến đúng giờ. Nhân viên cửa nhận quét đủ bốn mã kiện, nhưng khi kiểm đếm chỉ ký nhận ba kiện; kiện còn lại có bao bì hư hỏng và vẫn nằm trên xe. Nếu hệ thống đổi cả vận đơn sang “đã giao” ngay sau lần quét thứ tư, hệ thống sẽ che mất hàng còn thuộc trách nhiệm của đơn vị vận chuyển.

Điểm cần phân tích không phải “có tích hợp quét mã hay không”, mà là **mỗi sự kiện quét chứng minh được điều gì, ai được xác nhận và điều kiện nào mới cho phép chuyển trạng thái**.

## 2. Phân biệt các đối tượng và đơn vị bàn giao

| Đối tượng | Ý nghĩa trong giao tới kho | Không được suy ra tự động |
|---|---|---|
| Đơn hàng | Yêu cầu thương mại với mặt hàng, số lượng và bên mua | Một đơn luôn đi trong một kiện hoặc một xe |
| Kiện hàng | Đơn vị đóng gói có mã nhận diện, dùng để theo dõi bàn giao vật lý | Quét kiện đồng nghĩa mọi mặt hàng bên trong đã được nhận đủ |
| Vận đơn | Hồ sơ vận chuyển của một tập hàng theo phạm vi dịch vụ đã thỏa thuận | Cả vận đơn hoàn thành vì một kiện đã được nhận |
| Lần giao | Một lần thực hiện giao tại điểm nhận, có kết quả và bằng chứng riêng | Giao lại được phép ghi đè kết quả lần giao trước |
| Lịch hẹn | Cam kết dành năng lực tiếp nhận theo điểm nhận, thời gian và phạm vi hàng | Đã có lịch là xe chắc chắn được nhận bất kể hồ sơ và tình trạng hàng |
| Thông báo hàng đến, thường gọi là ASN | Dữ liệu dự kiến về hàng sẽ đến để kho chuẩn bị tiếp nhận | Hàng dự kiến đã thực sự đến hoặc đã được nhập tồn |
| Phiếu/bằng chứng tiếp nhận | Xác nhận của bên có thẩm quyền về hàng thực nhận và sai lệch | Mọi dấu đóng cổng hoặc chữ ký người không có quyền đều đủ giá trị nghiệm thu |

Một lịch có thể gắn với nhiều vận đơn trên cùng xe; một vận đơn có thể giao nhiều lần hoặc tách qua nhiều lịch. Phải lưu quan hệ cụ thể thay vì dùng mã lịch thay mã vận đơn. Nếu kho quản lý theo pallet, cần thêm mã pallet và danh sách kiện nằm trên pallet; pallet chỉ là tầng gom hàng, không thay thế lịch sử từng kiện.

Khi kho chấp nhận một phần bên trong kiện, kết quả cần có cả số lượng theo mặt hàng, đơn vị tính và tình trạng bao bì. Nếu tái đóng gói phần bị từ chối, phải nối mã kiện mới với kiện gốc, lượng hàng và biên bản đóng lại. Không sửa số lượng lịch sử của kiện gốc để làm cho kết quả “khớp”.

### Hai ranh giới cần tách

1. **Bàn giao giữa đơn vị vận chuyển và kho:** ai đang giữ từng phần hàng, bằng chứng nào xác nhận chuyển trách nhiệm.
2. **Xử lý nội bộ sau tiếp nhận:** kiểm chất lượng sâu, đưa vào vị trí, ghi nhận tồn khả dụng của kho.

Tùy hợp đồng, kho có thể nhận có điều kiện để kiểm tra sau hoặc chỉ nhận sau kiểm tra tại cửa. BA phải làm rõ điểm chuyển trách nhiệm và thời hạn khiếu nại. Không mặc định “đã nhập tồn” là điều kiện bắt buộc của mọi lần giao, cũng không mặc định chữ ký nhận tạm là chấp nhận cuối cùng.

## 3. Hồ sơ quy định tiếp nhận phải có phiên bản

Mỗi kho có thể có nhiều cổng và nhiều cửa dỡ hàng với quy định khác nhau. Một doanh nghiệp cũng có thể thay quy định theo thời kỳ, nhóm hàng hoặc nhà cung cấp. Vì vậy, quy định nên được gắn với **điểm nhận cụ thể và thời gian có hiệu lực**, không chỉ với tên khách hàng.

| Nhóm quy định | Nội dung cần làm rõ | Tác động vận hành |
|---|---|---|
| Địa điểm | Địa chỉ, cổng xe hàng, cửa nhận, đầu mối điều phối | Tránh xe tới đúng khu nhưng sai cổng |
| Lịch làm việc | Ngày nhận, giờ nghỉ, ngày đóng cửa, múi giờ | Không tạo lịch vào khoảng kho không tiếp nhận |
| Năng lực | Số xe, cửa dỡ, pallet, khối lượng hoặc thời gian xử lý | Biết đơn vị nào bị giữ khi xác nhận lịch |
| Xe và thiết bị | Kích thước xe, nhu cầu cầu dẫn, xe nâng, cách dỡ hàng | Tránh có lịch nhưng không thể dỡ thực tế |
| Thời gian | Hạn đặt, hạn sửa/hủy, cửa sổ đến, thời gian ân hạn nếu có | Phân biệt đến sớm, đúng hẹn, trễ và không đến |
| Chứng từ | Mã đặt lịch, tham chiếu đơn mua, phiếu giao, ASN, nhãn kiện | Xác định lỗi nào chặn vào cổng hoặc chặn nhận hàng |
| Kiểm nhận | Cấp kiểm đếm, quyền mở kiện, quy tắc hàng hư hỏng hoặc thiếu | Xác định phạm vi chấp nhận và bằng chứng sai lệch |
| Thu hộ | Có cho phép COD không, ai được thanh toán, nhận một phần xử lý thế nào | Không để tài xế tự chia tiền theo số kiện |
| Xử lý ngoại lệ | Ai duyệt nhận ngoài giờ, đổi cửa, giao một phần, lưu chờ, giao lại | Không biến trao đổi miệng thành quy tắc mặc định |

Mỗi bản quy định cần có mã phiên bản, thời gian hiệu lực, bên ban hành và bằng chứng xác nhận áp dụng. Lịch hẹn đã xác nhận cần lưu phiên bản quy định dùng khi xác nhận. Nếu kho thay đổi quy định sau đó, phải có quy tắc xử lý lịch đang hiệu lực: giữ cam kết cũ, yêu cầu xác nhận lại hay hủy và cấp lịch thay thế. Không âm thầm áp dụng quy định mới rồi quy lỗi cho người giao.

Các mốc thời gian phải có nghĩa rõ ràng. “Đến trước 09:00” có thể là xe tới hàng chờ ngoài cổng, qua cổng, hoàn tất đăng ký hay bắt đầu dỡ hàng. Mỗi cách hiểu tạo ra kết quả đúng hẹn khác nhau. Cần thống nhất mốc đo và nguồn bằng chứng trước khi dùng dữ liệu để đánh giá đối tác.

## 4. Vai trò, quyền quyết định và trách nhiệm

| Vai trò | Trách nhiệm chính | Ranh giới quyền hạn cần xác định |
|---|---|---|
| Chủ hàng/nhà cung cấp | Khai thông tin hàng, chuẩn bị chứng từ, quyết định phương án hàng bị từ chối theo thỏa thuận | Không tự đổi kết quả ký nhận của kho |
| Điều phối đơn vị vận chuyển | Gom chuyến, đặt hoặc xin đổi lịch, phân công giao, xử lý hàng còn lại | Không tự cấp thêm năng lực của kho |
| Điều phối kho nhận | Xác nhận lịch, phân cửa, xử lý yêu cầu ngoại lệ được giao quyền | Không được sửa lịch sử quét để hợp thức hóa việc đến trễ |
| Bảo vệ/đăng ký cổng | Xác nhận phương tiện và thời điểm đến/ra, kiểm tra điều kiện vào | Dấu vào cổng không thay chữ ký nhận hàng |
| Nhân viên tiếp nhận | Quét, kiểm đếm, ghi tình trạng, xác nhận theo phạm vi được giao | Không mặc định có quyền duyệt miễn thu hộ hoặc chấp nhận mọi sai lệch |
| Tài xế/người giao | Xuất trình hồ sơ, bàn giao, lưu bằng chứng, giữ phần chưa được nhận | Không tự kết luận kiện bị từ chối đã được chuyển sang quy trình hoàn |
| Đối soát/chăm sóc vận hành | Xử lý lệch chứng từ, tiền và khiếu nại; theo dõi đầu việc chưa đóng | Không xóa sự kiện gốc khi điều chỉnh kết quả |

Với mỗi điểm ngoại lệ, nên có một bên ra quyết định, một bên thực hiện và thời hạn phản hồi. Ví dụ, nhân viên cửa nhận ghi nhận “thiếu tham chiếu đơn mua”; điều phối kho quyết định có cho chờ bổ sung hay không; nhà cung cấp bổ sung tham chiếu; đơn vị vận chuyển giữ hàng cho tới khi có quyết định tiếp theo. Thông báo được gửi đi chưa phải là việc đã được xử lý.

## 5. Luồng nghiệp vụ từ chuẩn bị tới đối soát

Sơ đồ dưới đây tách điều kiện vào kho với quyết định nhận hàng. Nhánh quay lại là yêu cầu xác nhận mới, không phải quyền giữ vô hạn chỗ cũ; khi kết thúc phải lưu bên đang giữ phần chưa nhận.

```mermaid
flowchart TD
    A["Đọc quy định tiếp nhận có phiên bản"] --> B["Gửi phạm vi hàng và yêu cầu lịch"]
    B --> C{"Kho xác nhận lịch và năng lực?"}
    C -->|Chưa| D["Chờ hoặc chọn khung giờ khác"]
    D --> B
    C -->|Có| E["Chuẩn bị hồ sơ và điều xe"]
    E --> F["Ghi nhận đến cổng theo mốc đã thống nhất"]
    F --> G{"Đủ điều kiện vào cửa nhận?"}
    G -->|Không| H["Chờ bổ sung hoặc xin ngoại lệ có thẩm quyền"]
    H --> G
    G -->|Có| I["Quét xuất hiện và kiểm đếm từng phần hàng"]
    I --> J["Người có quyền ký phạm vi nhận và sai lệch"]
    J --> K{"Còn hàng chưa được nhận?"}
    K -->|Có| L["Ghi bên giữ hàng và quyết định giao lại hoặc hoàn"]
    K -->|Không| M["Chốt kết quả lần giao"]
    L --> M
    M --> N["Đối chiếu POD và nghĩa vụ COD nếu áp dụng"]
```

### 5.1. Xác nhận điều kiện trước khi đặt lịch

Trước khi xe được điều tới kho, cần kiểm tra:

- Điểm nhận đúng với yêu cầu giao và còn nhận loại hàng đó.
- Danh sách vận đơn, kiện, đơn hàng liên quan đã xác định được; thay đổi còn cho phép phải được nêu rõ.
- Dữ liệu hàng dự kiến đủ để ước lượng năng lực: số kiện/pallet, trọng lượng hoặc số lượng tùy cách kho phân bổ.
- Chứng từ bắt buộc đã có hoặc có hạn bổ sung cụ thể.
- Có quyền đặt lịch thay mặt đúng bên và có đầu mối nhận phản hồi.

Không buộc mọi thông tin phải hoàn chỉnh sớm hơn thực tế vận hành. Có kho cho giữ lịch trước và bổ sung biển số xe sau. Khi đó trạng thái “giữ chỗ” phải khác “đủ điều kiện giao”, kèm hạn bổ sung và điều kiện tự hết hiệu lực nếu đã được thỏa thuận.

### 5.2. Đặt và xác nhận lịch

Một yêu cầu đặt lịch cần trả về kết quả rõ ràng: đang chờ, đã xác nhận, từ chối hoặc danh sách thời gian thay thế. Đã gửi yêu cầu không có nghĩa đã có lịch.

Việc xác nhận phải kiểm tra tổng năng lực còn lại trong cùng phạm vi tài nguyên. Nếu chỉ còn một chỗ cho một xe và hai bên cùng đặt, chỉ một lịch được xác nhận; yêu cầu còn lại nhận kết quả chờ hoặc hết chỗ. Đây là quy tắc chống vượt năng lực, không phải chỉ là kiểm tra trên màn hình.

Khi đổi lịch đã xác nhận, cần quy định có giữ lịch cũ trong lúc chờ duyệt lịch mới hay không. Chỉ giải phóng chỗ cũ tại mốc đã thống nhất. Phải tránh cả hai lỗi: mất cả lịch cũ lẫn lịch mới, hoặc chiếm hai chỗ quá hạn. Một lịch thay thế cần tham chiếu lịch bị thay và lý do đổi.

### 5.3. Chuẩn bị chuyến và thông báo thay đổi

Điều phối gửi thông tin được phép cho người giao: địa điểm, mã hẹn, khung giờ, cổng, hồ sơ phải mang và đầu mối xử lý. Không gửi toàn bộ dữ liệu các chuyến khác của kho.

Khi đổi xe, đổi người giao, thêm kiện hoặc tăng số pallet, hệ thống phải đánh giá tác động tới lịch. Đổi số điện thoại liên hệ có thể không cần duyệt lại; đổi sang xe không vào được cửa dỡ hoặc tăng lượng hàng vượt năng lực phải được duyệt lại. Quy tắc này cần dựa trên thỏa thuận của kho, không dựa đơn thuần vào việc trường dữ liệu có cho sửa hay không.

### 5.4. Đến cổng và kiểm tra điều kiện vào

Ghi thời điểm xe đến theo mốc đã thống nhất, mã lịch, phương tiện thực tế và người giao. Kết quả kiểm tra cổng có thể là:

- Đủ điều kiện vào/chờ phân cửa.
- Đến sớm, chờ tới cửa sổ được tiếp nhận.
- Đến trễ, chờ xin ngoại lệ hoặc chờ lịch mới.
- Thiếu hồ sơ, chờ bổ sung.
- Sai điểm nhận hoặc không có lịch hợp lệ, bị từ chối vào.

Xe chờ ngoài cổng chưa chắc được kho nhận trách nhiệm giữ hàng. Cần ghi rõ vị trí chờ được phép và bên giữ hàng. Nếu có theo dõi thời gian chờ để tính phụ phí, mốc bắt đầu, mốc kết thúc và bằng chứng phải được thống nhất; không tự động tính phí chỉ vì có hai dấu thời gian.

### 5.5. Dỡ hàng, kiểm đếm và ghi sai lệch

Tại cửa nhận, đối chiếu tập kiện thực tế với danh sách dự kiến. Với mỗi kiện cần biết ít nhất: có xuất hiện không, ai quét, quét để làm gì, tình trạng bao bì và kết quả tiếp nhận. Một mã không thuộc lịch không được tự thêm vào hàng đã nhận; phải vào luồng xác minh hàng ngoài danh sách.

Phân biệt các thao tác:

- **Quét đến cửa nhận:** xác nhận kiện xuất hiện tại một vị trí.
- **Dỡ khỏi xe:** xác nhận thay đổi vị trí vật lý, chưa chắc đã được chấp nhận.
- **Kiểm đếm:** ghi lượng thực tế và sai lệch so với chứng từ.
- **Chấp nhận:** bên nhận có thẩm quyền xác nhận phạm vi nhận theo điều kiện đã thỏa thuận.
- **Từ chối:** ghi rõ đối tượng, lượng, lý do, bằng chứng và bên đang giữ hàng.

Nếu kho đã dỡ một kiện xuống khu chờ nhưng chưa nhận, trách nhiệm bảo quản phải theo thỏa thuận riêng. Không suy ra chỉ từ tọa độ kiện đang nằm trong khuôn viên kho.

### 5.6. Chốt lần giao và bàn giao hàng còn lại

Khi kết thúc lần giao, lập kết quả ở ba cấp: từng kiện/mặt hàng, vận đơn và lần giao. Kết quả vận đơn được tổng hợp từ kết quả chi tiết, không do người giao đánh dấu tùy ý.

Phần chưa được nhận cần một phương án có chủ sở hữu: giữ trên xe chờ hướng dẫn, lưu tại khu được phép theo biên bản, giao lại hoặc bắt đầu quy trình hoàn đã được phê duyệt. “Từ chối nhận tại kho” là kết quả của lần giao; “đã hoàn về chủ hàng” là một kết quả bàn giao khác, không được gộp làm một.

Đóng lần giao không bắt buộc đóng mọi nghĩa vụ của vận đơn. Có thể đã kết thúc chuyến ghé kho nhưng vẫn chờ giao lại một kiện, bổ sung chứng từ hoặc đối soát COD.

## 6. Mô hình trạng thái: tách lịch, lần giao, hàng và tiền

Một trường trạng thái duy nhất không thể biểu diễn đầy đủ bài toán. Có thể dùng các nhóm trạng thái minh họa dưới đây, rồi điều chỉnh tên theo hệ thống thực tế.

| Nhóm | Trạng thái minh họa | Ý nghĩa |
|---|---|---|
| Lịch hẹn | Nháp → Chờ xác nhận → Đã xác nhận → Đã sử dụng | Tiến trình cam kết năng lực, không phải tiến trình nhận hàng |
| Lịch ngoại lệ | Bị từ chối, Đã hủy, Hết hiệu lực, Không đến | Các kết thúc có lý do và quy tắc giải phóng năng lực riêng |
| Lần giao | Đã phân công → Đã đến → Chờ điều kiện → Đang giao nhận → Kết thúc | Tiến trình một lần thực hiện giao |
| Kết quả lần giao | Nhận đủ, Nhận một phần, Không nhận được hàng nào | Tách khỏi lý do như thiếu hồ sơ, bao bì hỏng hoặc trễ hẹn |
| Kết quả từng phần hàng | Chưa xuất trình, Đang kiểm, Đã nhận, Bị từ chối, Nhận có điều kiện | Phạm vi vật lý và thương mại được xác nhận |
| Thu hộ | Không áp dụng, Chờ thu, Thu một phần được phép, Đã thu, Chờ đối soát, Có chênh lệch | Không phụ thuộc hoàn toàn vào trạng thái lịch hay vị trí xe |

Trạng thái “Không đến” chỉ được xác lập sau thời hạn quy định và khi không có bằng chứng đến hợp lệ. Nếu dữ liệu cổng tới muộn cho thấy xe đã đến trong cửa sổ cho phép, cần quy trình điều chỉnh có lịch sử; không để sự kiện đến muộn âm thầm viết lại kết quả đã dùng trong báo cáo.

### Một số quy tắc chuyển trạng thái cần chốt

| Sự kiện | Điều kiện nghiệp vụ | Tác động được phép | Tác động không được phép |
|---|---|---|---|
| Kho xác nhận lịch | Đủ năng lực và điều kiện đặt | Giữ năng lực; phát hành mã xác nhận | Đánh dấu vận đơn đang giao thành công |
| Cổng ghi nhận xe đến | Khớp lịch hoặc có ngoại lệ được duyệt | Đổi lần giao sang đã đến/chờ điều kiện | Nhận toàn bộ kiện |
| Quét kiện tại cửa | Mã hợp lệ, sự kiện không trùng | Ghi kiện xuất hiện và bắt đầu kiểm theo quy trình | Mặc định chấp nhận hàng bên trong |
| Người nhận ký phạm vi nhận | Có quyền ký, xác định lượng và sai lệch | Chốt kết quả các phần hàng trong phạm vi ký | Nhận cả phần bị loại khỏi biên bản |
| Kết thúc lần giao | Có kết quả và phương án hàng còn lại | Khóa kết quả lần giao, tổng hợp vận đơn theo quy tắc | Xóa nghĩa vụ thu hộ còn chờ |
| Thu hộ ghi nhận tiền | Có căn cứ số phải thu và bằng chứng thu | Cập nhật sổ tiền, đưa vào đối soát | Ghi “đã đối soát” chỉ từ lời báo đã thu |

## 7. Dữ liệu và bằng chứng cho quyết định nghiệp vụ

### 7.1. Dữ liệu tối thiểu

**Hồ sơ lịch:** mã lịch, điểm nhận/cổng/cửa nếu đã phân, thời gian và múi giờ, đơn vị năng lực, bên yêu cầu, bên xác nhận, phiên bản quy định, phạm vi vận đơn/kiện, lịch sử thay đổi, điều kiện bổ sung còn thiếu.

**Hồ sơ lần giao:** mã lần giao, mã lịch liên quan, mã vận đơn, phương tiện và người giao trong phạm vi cần thiết, các mốc đến/vào cửa/dỡ/kết thúc/ra cổng, kết quả, nguyên nhân, người quyết định ngoại lệ và đầu việc tiếp theo.

**Sự kiện kiện hàng:** mã sự kiện, mã kiện, mã lần giao, loại sự kiện, vị trí nghiệp vụ, thời điểm thực tế, thời điểm hệ thống nhận, nguồn gửi, người/thiết bị thực hiện, số thứ tự cục bộ nếu có, tham chiếu bằng chứng và sự kiện bị điều chỉnh nếu có.

**Kết quả tiếp nhận:** lượng dự kiến, lượng xuất trình, lượng thực nhận, lượng bị từ chối, đơn vị tính, lý do, tình trạng, bên giữ phần còn lại, người nhận có thẩm quyền, thời điểm xác nhận và phiên bản chứng từ.

**Thu hộ nếu áp dụng:** mã nghĩa vụ tiền, số phải thu đã được duyệt, loại tiền, số thực thu, phương thức, tham chiếu giao dịch/biên nhận, người thu, bảng kê, trạng thái đối soát và chênh lệch.

### 7.2. Bằng chứng phải đúng mục đích

- Nhật ký cổng chứng minh mốc đến/ra, không tự chứng minh số lượng thực nhận.
- Nhật ký quét mã chứng minh thao tác đối với mã hàng tại một công đoạn, không tự chứng minh quyền chấp nhận của người thao tác.
- Bằng chứng giao hàng, thường gọi là POD, cần gắn với lần giao và phạm vi nhận. Có thể gồm phiếu ký nhận, xác nhận điện tử và ảnh sai lệch nếu được phép.
- Biên bản từ chối cần xác định hàng nào bị từ chối, vì sao, ai giữ hàng và phương án tiếp theo.
- Bảng kê COD nối nghĩa vụ phải thu với biên nhận/giao dịch thực tế, không thay thế bằng chứng hàng được nhận.

Ảnh chụp không nên chứa dữ liệu cá nhân hoặc hàng của bên khác ngoài nhu cầu xử lý. Quyền xem và thời gian giữ bằng chứng phải theo thỏa thuận, quy định áp dụng và mục đích xử lý. Bằng chứng bị thay thế phải giữ liên kết tới bản cũ và lý do điều chỉnh; tránh một đường dẫn luôn trỏ tới bản mới khiến không thể biết lúc chốt đã dựa trên nội dung nào.

## 8. Các ngoại lệ dễ gây sai trạng thái

### 8.1. Quét trùng không phải nhận thêm hàng

Một thiết bị có thể gửi lại cùng sự kiện khi chưa nhận được phản hồi. Hệ thống cần nhận diện được cùng một sự kiện gửi lại bằng mã sự kiện và nguồn phát, không cộng thêm số lượng hay tạo lần ký nhận mới. Hai sự kiện khác mã nhưng cùng kiện cũng chưa chắc là hai kiện: chúng có thể là hai bước hợp lệ, như quét xuống xe và quét kiểm nhận.

Nếu dữ liệu gửi lại cùng mã nhưng khác nội dung, phải tách thành xung đột cần xác minh, không chọn tùy tiện bản đến sau. Quy tắc nghiệp vụ phải giữ được cả tính không đếm trùng lẫn khả năng kiểm tra thao tác thực sự đã xảy ra.

### 8.2. Cập nhật sai thứ tự

Kho gửi kết quả ký nhận trước, nhật ký quét đến cửa gửi sau do đường truyền chậm. Không được đổi kiện từ “đã nhận” về “đang kiểm” chỉ vì bản tin quét tới sau. Cần xét loại sự kiện, thời điểm nghiệp vụ, quan hệ với lần giao và điều kiện chuyển trạng thái.

Tuy vậy, không được lấy thời điểm thiết bị làm chân lý tuyệt đối: đồng hồ có thể sai. Sự kiện mâu thuẫn lớn về thời gian hoặc phạm vi nhận cần được giữ lại để xác minh. Một kết quả đã ký chỉ được điều chỉnh qua luồng có thẩm quyền, với dấu vết trước/sau và lý do, không qua quy tắc “bản tin mới nhất thắng”.

### 8.3. Mất kết nối tại cửa nhận

Thiết bị được phép làm việc ngoại tuyến phải hiển thị rõ dữ liệu chưa đồng bộ. Sự kiện cần giữ mã ổn định, thời điểm ghi nhận tại chỗ, người thực hiện và bằng chứng liên quan để gửi lại mà không nhân đôi.

Cần thống nhất điều gì có hiệu lực khi mất kết nối. Ví dụ, phiếu giấy hợp lệ có thể là căn cứ bàn giao nếu quy trình cho phép, nhưng bản ghi trên hệ thống vẫn là “chờ đối chiếu” cho tới khi cập nhật và kiểm tra xung đột. Không được hiển thị “chưa giao” như thể chắc chắn hàng còn trên xe, cũng không hiển thị “đã đồng bộ thành công” khi chưa có xác nhận nhận dữ liệu.

Khi nối mạng trở lại, đối chiếu mã lịch, lần giao, phiên bản quy định, phạm vi ký nhận và các cập nhật phát sinh từ nguồn khác. Mất kết nối không tạo quyền tự nhận thêm hàng, sửa lịch hoặc bỏ qua việc thu hộ.

### 8.4. Giao một phần và từ chối nhận

Nếu một vận đơn có nhiều kiện, kết quả từng kiện là nguồn để tổng hợp. Nếu một kiện có nhiều mặt hàng và kho chỉ nhận một phần, phải tổng hợp theo lượng và đơn vị tính đã xác nhận. Không lấy tỷ lệ số kiện để suy ra tỷ lệ hàng hóa, giá trị hoặc COD.

Trước khi người giao rời điểm nhận, cần trả lời được: phần nào đã nhận, phần nào chưa nhận, ai đang giữ phần chưa nhận, ai quyết định giao lại/hoàn và lịch tiếp theo đã xác nhận hay chưa. Không mặc định lịch đầu tự động còn hiệu lực cho lần giao lại.

### 8.5. Lệch tiền thu hộ

Chỉ áp dụng COD khi dịch vụ và điểm nhận cho phép. Nếu kho chỉ nhận một phần, số phải thu phải được xác định theo thỏa thuận và có căn cứ được duyệt: có thể thu đủ, thu một phần theo phân bổ cụ thể hoặc không được giao một phần. Không tự giảm COD theo phần trăm kiện được nhận.

Ví dụ độc lập: số phải thu cho phạm vi đã được duyệt là 2.400.000 đồng, biên nhận hợp lệ thể hiện 2.300.000 đồng. Chênh lệch là thiếu 100.000 đồng. Hệ thống giữ kết quả hàng đã được xác nhận nhưng ghi nghĩa vụ tiền “có chênh lệch”, giao đầu việc xử lý cho bên đối soát. Không sửa lượng hàng nhận để làm khớp tiền, không xóa khoản thiếu và không tự coi phần thiếu là giảm giá. Nếu cần dừng bàn giao vì chưa thu đủ, đó phải là điều kiện được thống nhất và kiểm soát trước điểm chuyển trách nhiệm.

## 9. Sản phẩm mẫu: ba kiện được nhận, một kiện bị từ chối

### 9.1. Dữ kiện giả định cho bài học

Các dữ kiện sau chỉ minh họa một thỏa thuận cụ thể, không phải quy định chung của mọi kho.

- Kho DN-A xác nhận lịch H-17, cửa sổ phục vụ 09:00–09:30 theo giờ địa phương của kho; năng lực đặt lịch tính theo một xe.
- Thỏa thuận cho xe đăng ký mốc đến cổng từ 08:50 đến hết 09:10; đánh giá đúng hẹn dựa trên thời điểm đến cổng được xác nhận, không dựa trên lúc nhập dữ liệu.
- Tham chiếu đơn mua và danh sách kiện phải được duyệt trước khi xe vào. Lịch gắn với quy định phiên bản R3.
- Vận đơn V-81 gồm đơn O-11 với ba kiện K01, K02, K03, mỗi kiện 40 sản phẩm; đơn O-12 có kiện K04 gồm 30 sản phẩm. Tất cả cùng một loại đơn vị tính “sản phẩm”. Tổng cộng 4 kiện, 150 sản phẩm.
- Lần giao G-1 dùng lịch H-17. Kho cho phép nhận một phần và từ chối nguyên kiện hư bao bì. Không áp dụng COD trong tình huống này.
- Bàn giao được xác nhận khi nhân viên tiếp nhận có thẩm quyền ký phiếu ghi rõ từng kiện. Quét mã tại cửa chỉ ghi nhận xuất hiện.

### 9.2. Diễn biến

| Thời điểm nghiệp vụ | Diễn biến | Cách hiểu đúng |
|---|---|---|
| 09:08 | Bảo vệ xác nhận xe đến, nhập lên hệ thống lúc 09:11 | Đúng cửa sổ đến theo thỏa thuận; lưu cả hai thời điểm |
| 09:16 | Bắt đầu xử lý tại cửa nhận, quét K01–K04 | Bốn kiện đã xuất hiện, chưa được coi là nhận đủ |
| 09:18 | Máy gửi lại cùng sự kiện quét K02 hai lần | Chỉ tính một sự kiện, không thành năm kiện |
| 09:24 | Phát hiện K03 hỏng bao bì; ghi biên bản từ chối nguyên kiện | Ghi lý do và xác nhận K03 vẫn do người giao giữ |
| 09:29 | Nhân viên có quyền ký nhận K01, K02, K04 | Chấp nhận 3 kiện, 110 sản phẩm |
| 09:31 | Bản tin quét lúc 09:16 của K04 mới tới hệ thống | Không hạ K04 từ đã nhận về đang kiểm |
| 09:45 | Xe rời kho, mang theo K03 | G-1 kết thúc nhận một phần; K03 chưa hoàn về chủ hàng |

### 9.3. Kết quả phải nhìn thấy sau lần giao

- O-11 đã được kho nhận 80/120 sản phẩm; 40 sản phẩm trong K03 chưa được nhận.
- O-12 đã được kho nhận đủ 30/30 sản phẩm trong lần giao này.
- V-81 đã giao được 3/4 kiện, 110/150 sản phẩm, còn 1 kiện với 40 sản phẩm cần xử lý. Tỷ lệ theo số kiện là 75%; tỷ lệ theo sản phẩm xấp xỉ 73,33%. Hai tỷ lệ không thay thế nhau.
- G-1 kết thúc với kết quả nhận một phần. H-17 đã được sử dụng dù vận đơn chưa hoàn thành.
- K03 vẫn thuộc phạm vi giữ hàng của đơn vị vận chuyển theo biên bản; có đầu việc xin quyết định giao lại hoặc hoàn. Nếu giao lại thì tạo lần giao mới và xác nhận lịch phù hợp, không sửa G-1 thành lần nhận đủ.
- Phiếu ký nhận và biên bản từ chối cùng liên kết với G-1. Nhật ký quét giữ sự kiện gốc; bản tin trùng không làm tăng số kiện.

Nếu đo từ đến cổng tới ra cổng, thời gian lưu tại điểm là 37 phút. Nếu đo từ đến cổng tới bắt đầu xử lý cửa nhận, thời gian chờ là 8 phút. Không kết luận toàn bộ 37 phút là chậm do kho; muốn phân trách nhiệm cần thêm định nghĩa mốc và nguyên nhân đã thỏa thuận.

### 9.4. Bộ kết quả và quy tắc có thể bàn giao cho đội triển khai

Đầu ra hoàn chỉnh sau khi chốt G-1 phải giữ các lớp dữ liệu sau cùng lúc, không gộp vào một cờ “hoàn thành”:

| Hồ sơ | Kết quả sau khi đóng lần giao | Bằng chứng hoặc liên kết bắt buộc |
|---|---|---|
| Lịch H-17 | Đã sử dụng; quy định R3; xe đến 09:08, được ghi hệ thống lúc 09:11 | Xác nhận lịch và nhật ký cổng; đánh giá đúng hẹn theo mốc đến |
| K01 và K02, thuộc O-11 | Mỗi kiện nhận 40 sản phẩm; tổng 80 sản phẩm | Hai dòng phạm vi nhận trong POD của G-1, người ký có quyền |
| K03, thuộc O-11 | Từ chối 40 sản phẩm do hỏng bao bì; đơn vị vận chuyển giữ trên xe | Biên bản từ chối của G-1 và đầu việc xin phương án xử lý |
| K04, thuộc O-12 | Nhận đủ 30 sản phẩm; bản quét tới muộn không đổi kết quả | Dòng ký nhận K04 và nhật ký quét lưu cả giờ thực tế/giờ nhận dữ liệu |
| Vận đơn V-81 | Nhận một phần: 3/4 kiện, 110/150 sản phẩm; chưa hoàn tất | Tổng hợp từ các dòng nhận, không từ số bản tin quét |
| Lần giao G-1 | Đã kết thúc lúc xe rời kho; kết quả nhận một phần | POD và biên bản từ chối; phần chưa nhận có người xử lý tiếp |
| Nghĩa vụ tiền | Không áp dụng COD cho G-1 | Cấu hình dịch vụ của ca này; không đưa số tiền ở ví dụ độc lập vào đây |

Bộ quy tắc nghiệm thu đầu-cuối cho sản phẩm này:

| Mã | Given — điều kiện đã có | When — sự kiện | Then — kết quả cần nghiệm thu |
|---|---|---|---|
| DN-01 | H-17 được xác nhận theo R3; mốc đến hợp lệ là 08:50–09:10 | Cổng xác nhận đến 09:08 và nhập lúc 09:11 | G-1 được đánh giá đến đúng hẹn; hai mốc giờ và nguồn xác nhận đều còn trong hồ sơ |
| DN-02 | Bốn kiện của V-81 đã quét xuất hiện nhưng chưa có POD | Thiết bị gửi lại cùng sự kiện K02 | Không tăng lượng kiện; V-81 chưa có kết quả nhận đủ và chưa coi quét là ký nhận |
| DN-03 | Người ký có quyền; POD nhận K01, K02, K04; biên bản từ chối K03 | Chốt phạm vi nhận của G-1 | Nhận 110 sản phẩm, còn 40; O-11 nhận một phần, O-12 nhận đủ; K03 có lý do và bên giữ |
| DN-04 | K04 đã có kết quả nhận hợp lệ lúc 09:29 | Bản quét thực hiện 09:16 tới hệ thống lúc 09:31 | Lưu sự kiện đến muộn nhưng không hạ kết quả nhận K04; nếu bản tin mâu thuẫn thì mở xác minh |
| DN-05 | G-1 nhận một phần; K03 vẫn trên xe | Xe ra cổng lúc 09:45 | Đóng G-1 và đánh dấu H-17 đã sử dụng, không đóng V-81 thành nhận đủ hay gán K03 đã hoàn; đầu việc phần còn lại vẫn mở |

**Các quyết định thiết kế và lý do:**

1. **Khóa theo phạm vi ký nhận:** POD liệt kê từng kiện và lượng, vì cùng một vận đơn có cả hàng đã chuyển trách nhiệm và hàng còn trên xe. Cờ nhận ở cấp vận đơn không đủ để đối soát.
2. **Giữ riêng giờ nghiệp vụ và giờ nhận dữ liệu:** 09:08 chứng minh mốc đến đã xác nhận, còn 09:11 phản ánh độ trễ ghi nhận. Gộp hai mốc sẽ quy sai lỗi trễ cho đối tác.
3. **Tách hiệu lực sự kiện khỏi số bản tin:** cùng mã sự kiện/nguồn chỉ được tác động một lần, trong khi bản tin tới muộn vẫn được lưu để truy vết. Không dùng thứ tự đến mạng để làm lùi trạng thái.
4. **Tách kết thúc lần giao khỏi hoàn thành hàng và tiền:** H-17 giải phóng theo quy tắc lịch và G-1 đã kết thúc, nhưng K03 cần quyết định tiếp theo. Điều phối không phải mở lại lịch cũ hoặc sửa POD để che phần tồn đọng.

**Nhánh ngoại lệ sau chốt:** nếu sau 09:45 kho báo chữ ký trên POD không đúng thẩm quyền, mở hồ sơ xác minh gắn với G-1, giữ bản POD đã dùng và các kết quả trước đó. Người có quyền phải xác nhận lại hoặc phê duyệt điều chỉnh phạm vi nhận theo quy trình; lưu lý do, người duyệt và kết quả trước/sau. Không tự coi hàng đã quay về xe, không đổi K03 thành đã hoàn và không âm thầm thay bản POD gốc.

## 10. Tiêu chí nghiệm thu gắn với vận hành

Các tiêu chí dưới đây là đầu vào để xác nhận giải pháp hỗ trợ đúng thỏa thuận của kho. Chúng không thay thế việc thống nhất người có quyền quyết định ngoại lệ.

| Ca kiểm tra | Điều kiện và thao tác | Kết quả mong đợi |
|---|---|---|
| Hai yêu cầu tranh chỗ cuối | Chỉ còn năng lực cho một xe; hai bên cùng xác nhận | Chỉ một lịch được xác nhận; không vượt năng lực; bên còn lại nhận kết quả rõ ràng |
| Đến đúng giờ, nhập muộn | Xe đến 09:08 trong cửa sổ của H-17, nhập lúc 09:11 | Đánh giá đúng hẹn theo mốc đến đã xác nhận; giữ dấu nhập muộn |
| Chỉ có dấu vào cổng | G-1 đã đến nhưng chưa có kết quả nhận | Không kiện nào tự đổi sang đã nhận |
| Giao một phần | K01, K02, K04 được ký nhận; K03 bị từ chối | Hiển thị 3 kiện/110 sản phẩm đã nhận, 1 kiện/40 sản phẩm còn lại, bên giữ và đầu việc tiếp theo |
| Gửi lại bản tin | Cùng mã sự kiện quét K02 được gửi nhiều lần | Một hiệu lực nghiệp vụ; không tăng lượng hoặc tạo POD mới |
| Cùng mã, khác nội dung | Bản gửi lại sửa đối tượng hoặc số lượng | Ghi nhận xung đột để xử lý; không lặng lẽ ghi đè |
| Sai thứ tự | Kết quả nhận K04 đã chốt, bản quét trước đó tới sau | Lưu bản quét, không làm lùi trạng thái đã nhận |
| Ngoại tuyến | Ghi nhận tại cửa theo quy trình dự phòng, sau đó đồng bộ lại nhiều lần | Có chỉ báo chờ đồng bộ, giữ thời điểm và bằng chứng gốc; đối chiếu xung đột; không đếm trùng |
| Thay quy định | Kho ban hành R4 sau khi H-17 đã xác nhận theo R3 | Xử lý theo chính sách chuyển tiếp, có thông báo/xác nhận cần thiết; không âm thầm đổi điều kiện |
| Đổi lịch | Xin lịch mới nhưng chưa được xác nhận | Hệ thống giữ hoặc bỏ lịch cũ đúng quy tắc đã thống nhất; không hiển thị lịch mới là chắc chắn |
| Thu hộ thiếu | Phải thu 2.400.000 đồng, chứng từ thu hợp lệ 2.300.000 đồng | Hiển thị thiếu 100.000 đồng, mở xử lý chênh lệch; không đánh dấu tiền đã đối soát đủ |
| Người ký sai thẩm quyền | Người quét kiện không có quyền chấp nhận | Không dùng chữ ký đó làm căn cứ nhận cuối cùng; có hướng xử lý xác minh |

Một thông báo lỗi tốt phải cho người vận hành biết điều kiện nào thiếu, ai có thể xử lý và có được tiếp tục chờ hay không. Chẳng hạn “Thiếu tham chiếu đơn mua đã duyệt; chờ nhà cung cấp bổ sung, chưa được vào cửa nhận” hữu ích hơn “Dữ liệu không hợp lệ”.

## 11. Chỉ số quản trị mạng lưới và đối tác

Chỉ số cần có định nghĩa, nguồn dữ liệu và phạm vi loại trừ rõ ràng. Không lấy một con số tổng để quy trách nhiệm cho cả hai bên.

| Chỉ số | Cách định nghĩa gợi ý | Điểm cần thận trọng |
|---|---|---|
| Tỷ lệ đến đúng hẹn | Số lần đến trong cửa sổ đã cam kết / số lần thuộc tập đo | Tách lịch hủy hợp lệ, đổi lịch, không đến; nêu mốc đo |
| Thời gian chờ cửa nhận | Từ mốc đến hợp lệ tới mốc bắt đầu xử lý đã định nghĩa | Tách xe đến sớm, thiếu chứng từ, kho hết cửa |
| Tỷ lệ nhận đủ lần đầu | Số lần giao đầu tiên được nhận đủ / số lần giao đầu tiên thuộc tập đo | Không trộn với tỷ lệ hoàn tất sau nhiều lần giao |
| Tỷ lệ hàng bị từ chối | Lượng bị từ chối / lượng xuất trình theo cùng đơn vị | Phân nhóm nguyên nhân; không trộn kiện với sản phẩm |
| Tỷ lệ hồ sơ đạt ngay | Số lượt đủ hồ sơ lần kiểm tra đầu / tổng lượt kiểm tra đầu | Tách sai dữ liệu nguồn với thay đổi quy định của kho |
| Tồn đọng sau giao một phần | Lượng chưa nhận và tuổi đầu việc tính từ mốc đã quy định | Phải có bên giữ hàng và người xử lý, không chỉ đếm trạng thái |
| Chênh lệch COD chưa đóng | Số tiền chênh chưa xử lý và thời gian mở | Tách thiếu chứng từ, thiếu tiền thực thu và sai phân bổ nghĩa vụ |

Khi họp với đối tác, nên xem cả kết quả và khả năng giải quyết ngoại lệ. Một kho có tỷ lệ nhận đủ cao nhưng nhiều lần ký nhận không xác định phạm vi vẫn tạo rủi ro đối soát. Một đơn vị vận chuyển báo đúng hẹn rất cao nhưng dùng giờ gửi bản tin thay giờ đến cũng chưa cung cấp số liệu đáng tin cậy.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đã gửi yêu cầu lịch là điều xe tới ngay | Nhầm yêu cầu với cam kết; xe đến khi chưa được giữ năng lực hoặc chưa đủ hồ sơ | Sai: “Đã gửi = có lịch”. Đúng: chỉ điều xe theo điều kiện dịch vụ sau khi có xác nhận và kiểm tra các điều kiện bổ sung còn mở |
| Dùng quy định mới nhất cho mọi lịch cũ | Không lưu phiên bản lúc xác nhận; đối tác bị đánh trễ hoặc thiếu hồ sơ theo điều kiện chưa được thông báo | Gắn phiên bản và thời gian hiệu lực vào lịch; áp dụng chính sách chuyển tiếp đã thống nhất, lưu xác nhận lại khi cần |
| Lấy dấu qua cổng hoặc bốn lượt quét làm bằng chứng nhận đủ | Nhầm hiện diện vật lý với chấp nhận; hàng bị từ chối vẫn biến mất khỏi trách nhiệm vận chuyển | Chỉ tổng hợp lượng đã nhận từ phạm vi ký hợp lệ; kiểm thử ca quét đủ nhưng chưa ký phải chưa có lượng nhận được xác nhận |
| Nhận 3/4 kiện rồi tự thu 75% COD | Nhầm đơn vị đo kiện với giá trị hàng; dễ thu sai khi kiện có giá trị khác nhau | Tra số phải thu được duyệt cho phạm vi giao; nếu chưa có phân bổ hợp lệ thì chuyển người quyết định, không tự chia tiền |
| Dùng giờ bản tin tới để kết luận đến trễ hoặc hạ trạng thái | Mạng chậm làm đảo thứ tự; báo cáo sai SLA và kiện đã nhận quay về đang kiểm | Giữ hai mốc giờ, nguồn, loại sự kiện và phạm vi lần giao; chỉ điều chỉnh kết quả đã ký qua luồng có thẩm quyền |
| Khi gửi lại ngoại tuyến, tạo mã sự kiện mới mỗi lần | Không giữ định danh lúc ghi tại cửa; cùng thao tác bị đếm nhiều lần và khó đối chiếu POD | Giữ mã/nguồn ổn định khi gửi lại; phân biệt trạng thái đồng bộ với trạng thái nhận hàng; đưa cùng mã khác nội dung vào xung đột |
| Đóng K03 là “đã hoàn” khi xe rời kho | Gộp từ chối tại kho với bàn giao về chủ hàng; không còn người chịu trách nhiệm hàng đang trên xe | Giữ kết quả từ chối của lần giao, lập phương án giao lại/hoàn có chủ sở hữu; chỉ chốt hoàn khi có bằng chứng bàn giao hoàn thực tế |

## Bài thực hành

Các ca dưới đây độc lập với H-17 và độc lập với nhau. Dữ kiện là giả định học tập cho hàng hóa thông thường; không cộng dồn hàng, tiền hoặc thời gian giữa các ca.

### Bài 1 — Kiểm tra điều kiện trước khi điều xe

Kho DN-B có hai khung 10:00–10:30 và 10:30–11:00, mỗi khung có tổng năng lực một xe và không có lịch nào khác ngoài các hồ sơ sau. Lịch HB-1 đã xác nhận khung đầu theo RB2; lịch HB-2 mới gửi yêu cầu khung sau, chưa được kho phản hồi. Cả hai chuyến đã đủ hồ sơ. RB3 có hiệu lực ngày mai, còn hai chuyến giao hôm nay. Quy tắc của DN-B là chỉ điều xe khi lịch được xác nhận; lịch hôm nay giữ quy định lúc xác nhận.

**Đầu ra:** lập bảng hai chuyến với kết luận có được điều xe hay không, phiên bản áp dụng hoặc cần chờ xác định, bằng chứng còn thiếu; nêu số chỗ đã được xác nhận giữ trong mỗi khung. Không tự coi yêu cầu chờ là đã giữ chỗ.

### Bài 2 — Đối chiếu lượng khi nhận một phần

Lần giao GC-1 theo lịch đã xác nhận của kho DN-C mang vận đơn VC-7. Đơn OC-1 có kiện C1 gồm 12 hộp và C2 gồm 8 hộp; đơn OC-2 có C3 gồm 5 hộp. POD hợp lệ ký nhận C1 và C3; C2 bị từ chối nguyên kiện vì thiếu nhãn theo quy định của kho. Biên bản xác định C2 vẫn trên xe, điều phối vận chuyển phải xin quyết định chủ hàng trước 16:00. Không áp dụng COD; xe đã rời kho.

**Đầu ra:** lập kết quả từng đơn, vận đơn, lần giao và lịch; tính tỷ lệ nhận theo kiện và theo hộp, làm tròn hai chữ số thập phân; ghi bên giữ C2, việc cần làm và bằng chứng cần lưu. Không gán C2 đã hoàn.

### Bài 3 — Hòa giải nhật ký sau mất kết nối

Tại DN-D, lần giao GD-2 có kiện D1 gồm 10 sản phẩm. Quy trình dự phòng cho phép người nhận có quyền ký phiếu giấy khi mất mạng. Thiết bị T1 ghi sự kiện SD-01 “quét D1 tại cửa” lúc 13:02; phiếu PD-2 ký nhận đủ D1 lúc 13:08, được đối soát viên có quyền kiểm tra và nhập hợp lệ lên hệ thống lúc 13:10. Lúc 13:12 thiết bị nối mạng gửi SD-01 hai bản giống nhau. Lúc 13:14 lại tới bản cùng nguồn T1, cùng mã SD-01 nhưng ghi 11 sản phẩm. Trước khi nối mạng, thiết bị đã lưu thời điểm tại chỗ và bản phiếu giấy.

**Đầu ra:** lập bảng xử lý ba bản tin sau đồng bộ, hiệu lực đếm lượng và kết quả nhận D1; nêu dữ liệu phải giữ, trạng thái đồng bộ trước/sau và ai cần xử lý xung đột. Không tự chọn bản cuối làm đúng.

### Bài 4 — Thiết kế nghiệm thu lịch, hàng và tiền

DN-E đã xác nhận lịch HE-1 cho lần giao GE-1, vận đơn VE-1 có E1 gồm 6 sản phẩm và E2 gồm 4 sản phẩm. Kho cho nhận một phần; người có quyền ký nhận E1, từ chối E2 vì hỏng bao bì; E2 vẫn do người giao giữ. Nghĩa vụ COD được duyệt riêng cho E1 là 1.800.000 đồng, không theo tỷ lệ kiện. Hợp đồng cho phép chốt nhận E1 và mở xử lý phần thiếu; biên nhận thu hợp lệ là 1.750.000 đồng. Sau khi chốt xuất hiện nhật ký quét E1 tới muộn. Xe chuẩn bị rời kho, chưa có lịch giao lại E2.

**Đầu ra:** viết ít nhất bốn tiêu chí Given–When–Then bao phủ nhận một phần, tiền thiếu, bản tin tới muộn và phần còn lại; tính khoản chênh lệch; nêu điều kiện đóng GE-1 và những việc vẫn mở sau đó. Không tự tạo lịch giao lại hoặc miễn phần thiếu.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** HB-1 được điều xe vì đã xác nhận và đủ hồ sơ; áp dụng RB2. Khung 10:00–10:30 có một chỗ được xác nhận giữ, không còn chỗ trống trong năng lực đã nêu. HB-2 chưa được điều xe vì thiếu xác nhận lịch; khung 10:30–11:00 chưa có chỗ được xác nhận giữ cho HB-2. Phiên bản cho HB-2 cần được kho ghi rõ lúc xác nhận theo chính sách hôm nay, không dùng RB3 chỉ vì bản đó đã được ban hành cho ngày mai. Cần lưu phản hồi xác nhận cùng phiên bản áp dụng. Yêu cầu đang chờ không tự có hiệu lực giữ chỗ theo dữ kiện này.

**Bài 2.** OC-1 nhận 12/20 hộp, còn 8 hộp trong C2; OC-2 nhận đủ 5/5 hộp. VC-7 nhận 2/3 kiện, tức 66,67%, và 17/25 hộp, tức 68,00%; hai tỷ lệ khác nhau vì mỗi kiện chứa lượng khác nhau. GC-1 kết thúc nhận một phần; lịch được ghi đã sử dụng theo quy trình. C2 chưa hoàn, do đơn vị vận chuyển giữ trên xe; điều phối phải xin quyết định chủ hàng trước 16:00. Lưu POD của C1/C3, biên bản từ chối C2, mã lần giao và đầu việc tiếp theo để đối soát không mất 8 hộp còn lại.

**Bài 3.** Hai bản SD-01 giống nhau được lưu dấu tiếp nhận/gửi lại nhưng chỉ có một hiệu lực quét xuất hiện; không cộng nhận hàng từ thao tác quét. Bản tới 13:14 là xung đột cùng mã/nguồn, không thay 10 bằng 11 và không tạo thêm kiện. D1 giữ kết quả nhận đủ 10 sản phẩm theo PD-2 đã được người có quyền kiểm tra, không lùi về đang kiểm. Trước đồng bộ, thiết bị phải báo dữ liệu đang chờ gửi; sau xác nhận hai bản giống nhau, thao tác gốc có thể ghi đã đồng bộ, nhưng hồ sơ xung đột vẫn mở riêng, không báo toàn bộ đã đối chiếu sạch. Giữ mã T1/SD-01, loại thao tác, D1/GD-2, thời điểm thực tế/nhận, hai nội dung mâu thuẫn, PD-2 và người xác nhận. Đối soát vận hành phối hợp người nhận có quyền xác minh nguồn sai, tạo điều chỉnh có dấu vết nếu cần; mạng nối lại không cấp quyền sửa POD.

**Bài 4.** Chênh lệch là 1.800.000 − 1.750.000 = 50.000 đồng còn thiếu. Bốn tiêu chí mẫu:

- Given POD có quyền nhận E1 và từ chối E2, when chốt phạm vi nhận, then VE-1 nhận 1/2 kiện và 6/10 sản phẩm, E2 còn 4 sản phẩm do người giao giữ; không đánh dấu nhận đủ.
- Given nghĩa vụ E1 là 1.800.000 đồng và hợp đồng cho mở xử lý thiếu, when nhập biên nhận 1.750.000 đồng, then ghi thực thu, thiếu 50.000 đồng, trạng thái có chênh lệch và người đối soát; không sửa lượng hàng hoặc miễn nợ.
- Given E1 đã ký nhận, when nhật ký quét trước đó tới muộn, then lưu bản quét với hai mốc giờ nhưng không hạ kết quả nhận E1; dữ liệu mâu thuẫn mới cần xác minh.
- Given E2 chưa được nhận và chưa có lịch giao lại, when chuẩn bị đóng GE-1/cho xe rời theo quy trình, then phải có biên bản từ chối và đầu việc xin quyết định cho E2 với người phụ trách, thời hạn được ghi nhận; không coi HE-1 là lịch giao lại.

GE-1 được đóng khi có kết quả, bằng chứng hợp lệ, bên giữ hàng và đầu việc phần còn lại theo thỏa thuận; HE-1 ghi đã sử dụng. VE-1 vẫn nhận một phần; xử lý E2 và đối soát thiếu 50.000 đồng vẫn mở vì kết thúc lần ghé không xóa hai nghĩa vụ này. Thời hạn xử lý E2 chưa có trong đề cần được người có quyền xác nhận trước khi coi đầu việc đủ điều kiện đóng lần giao, không tự bịa một giờ cụ thể.

</details>

## Câu hỏi tự kiểm tra

Dùng tình huống H-17, V-81 và G-1 ở trên để trả lời trước khi mở phần đối chiếu:

1. Sau khi quét đủ K01–K04 nhưng trước khi ký, vận đơn có được coi là đã giao đủ không? Cần bổ sung căn cứ gì?
2. Sau 09:29, hãy nêu riêng trạng thái lịch, kết quả lần giao, lượng nhận của từng đơn và phần hàng còn lại.
3. Nếu thiếu nhật ký cổng nhưng có lời khai tài xế rằng xe đến 09:08, có nên tự xác nhận đúng hẹn không? Cần làm gì tiếp theo?
4. Nếu người giao đề nghị đánh dấu K03 “đã hoàn” ngay lúc xe rời kho, cần từ chối hay chấp nhận? Vì sao?
5. Nêu ba dữ liệu cần giữ khi thiết bị gửi trùng sự kiện K02, và cách tránh đếm thêm kiện.
6. Giả sử kho muốn nhận 20 sản phẩm trong K03 thay vì từ chối nguyên kiện. Cần làm rõ những gì trước khi ghi kết quả mới? Không tự thay đổi dữ kiện của kết quả gốc.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chưa. Quét tại cửa chỉ chứng minh xuất hiện theo thỏa thuận. Cần kết quả của người nhận có quyền, lượng hàng nhận và bằng chứng liên kết với lần giao.
2. H-17 đã sử dụng; G-1 nhận một phần; O-11 nhận 80/120, O-12 nhận 30/30; còn K03 với 40 sản phẩm do đơn vị vận chuyển giữ theo biên bản. Vận đơn chưa hoàn tất phần còn lại.
3. Không tự xác nhận chỉ từ một lời khai nếu quy tắc yêu cầu bằng chứng cổng. Ghi trạng thái cần xác minh, thu thập nguồn được phép, chuyển người có thẩm quyền xử lý và giữ lý do điều chỉnh nếu có.
4. Không chấp nhận. Xe đang mang hàng rời kho chưa chứng minh chủ hàng đã nhận lại. Cần phương án xử lý tiếp và bằng chứng bàn giao hoàn riêng khi thực sự xảy ra.
5. Cần mã sự kiện, nguồn phát và dữ liệu nghiệp vụ gốc gồm kiện/lần giao/thao tác; giữ dấu thời gian thực tế và nhận dữ liệu để truy vết. Cùng sự kiện gửi lại chỉ có một hiệu lực; nội dung khác với cùng mã phải được xác minh.
6. Cần quyền nhận một phần trong kiện, số lượng và đơn vị, cách kiểm đếm, tình trạng 20 sản phẩm còn lại, quy tắc đóng lại/đổi mã nếu có, bên giữ hàng và biên bản chấp thuận. Nếu kết quả gốc đã chốt thì phải dùng điều chỉnh có thẩm quyền, không sửa mất lịch sử. Nếu có COD ở ca khác, phải xác định lại nghĩa vụ được duyệt thay vì chia tiền theo tỷ lệ kiện.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lịch xác nhận có điểm nhận, khung giờ/múi giờ, đơn vị năng lực và phiên bản quy định áp dụng.
- [ ] Mốc đo đúng hẹn được định nghĩa rõ; lưu được giờ thực tế và giờ hệ thống nhận, không đánh trễ chỉ vì nhập muộn.
- [ ] Ca tranh chỗ cuối chỉ có số lịch xác nhận trong giới hạn năng lực, không biến yêu cầu chờ thành lịch chắc chắn.
- [ ] Đổi hoặc hủy lịch giải phóng chỗ đúng mốc đã thỏa thuận; lịch thay thế tham chiếu lịch cũ, không giữ hai chỗ vô hạn.
- [ ] Quan hệ đơn hàng–kiện–vận đơn–lần giao truy được; lượng nhận và lượng còn lại dùng cùng đơn vị và đối chiếu được với lượng xuất trình.
- [ ] Ca chỉ có dấu vào cổng hoặc quét tại cửa không tự sinh kết quả chấp nhận hàng hay POD.
- [ ] POD xác định người ký có quyền, từng phần nhận và lần giao; biên bản từ chối nêu lượng, lý do và bên giữ hàng.
- [ ] Cùng sự kiện gửi lại nhiều lần chỉ có một hiệu lực; cùng mã/nguồn nhưng khác nội dung mở xung đột thay vì ghi đè.
- [ ] Bản tin tới muộn không làm lùi kết quả đã ký; điều chỉnh có lý do, người duyệt và lịch sử trước/sau.
- [ ] Ngoại tuyến hiển thị dữ liệu chờ gửi; khi nối mạng đối chiếu bằng chứng và nguồn khác, không báo đồng bộ/đối chiếu sạch trước xác nhận.
- [ ] Lần giao nhận một phần chỉ đóng khi hàng còn lại có bên giữ và đầu việc có người phụ trách/thời hạn; giao lại cần lần giao và lịch phù hợp, không tự gán đã hoàn.
- [ ] COD dùng nghĩa vụ được duyệt, so với biên nhận và bảng kê; khoản thiếu còn mở dù lần giao đã đóng, quyền xem bằng chứng/vị trí giới hạn trong chuyến được phép.

## Kết luận

Lịch hẹn là cam kết về khả năng tiếp nhận, không phải bằng chứng giao thành công. Phân tích tốt phải nối được phiên bản quy định của kho với lịch, lần giao, kết quả từng phần hàng, bằng chứng và nghĩa vụ tiền. Khi quét trùng, dữ liệu tới muộn, mất kết nối hoặc nhận một phần, hệ thống vẫn phải trả lời rõ: **kho đã nhận gì, còn gì chưa nhận, ai đang giữ, căn cứ nào xác nhận và ai chịu trách nhiệm xử lý tiếp**.

## Tài liệu tham khảo

Các nguồn sau dùng để tra thuật ngữ, cấu trúc chứng từ và sự kiện; chúng không thay thế thỏa thuận lịch hẹn, quyền ký nhận hoặc điều kiện COD của từng kho. Khi áp dụng cần chốt phiên bản tiêu chuẩn và phạm vi đối tác sử dụng; dẫn trang chính thức để tìm đúng tài liệu, không giả định mọi kho triển khai cùng một thông điệp.

1. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis): Tra mô hình sự kiện hiện diện/chuyển động hàng hóa, thời điểm sự kiện và ngữ nghĩa công đoạn; dùng để phân biệt sự kiện quét tại cửa với bằng chứng chấp nhận theo thỏa thuận.
2. [GS1 — GS1 Logistic Label Guideline](https://www.gs1.org): Tra hướng dẫn nhãn logistics và mã SSCC cho đơn vị logistics; dùng để làm rõ định danh pallet/kiện và đối chiếu hàng tới với dữ liệu dự kiến, không coi mã nhãn là xác nhận đã nhận đủ.
3. [UNECE UN/CEFACT — UN/EDIFACT DESADV và RECADV](https://unece.org/trade/uncefact): Tra thông báo gửi hàng và thông báo nhận hàng, phạm vi lượng nhận và sai lệch; dùng khi thiết kế quan hệ ASN–thực nhận–chứng từ trong giao tới kho doanh nghiệp.
4. [X12 — Transaction Sets 163 và 861](https://x12.org): Tra Transportation Appointment Schedule Information và Receiving Advice/Acceptance Certificate; dùng để phân biệt trao đổi lịch tiếp nhận với thông báo/ghi nhận chấp nhận hàng khi đối tác áp dụng X12.
