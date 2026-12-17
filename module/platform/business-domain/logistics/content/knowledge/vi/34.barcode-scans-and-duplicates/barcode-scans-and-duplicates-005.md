# Phân biệt sự kiện trùng với hai lần bàn giao thực tế khác nhau

> **Trọng tâm bài học:** Phân loại bản ghi gửi lại, thao tác quét lặp, xác nhận bổ sung và lần bàn giao có thật bằng phạm vi kiện, vai trò và chuỗi trách nhiệm. **Nguyên tắc cốt lõi:** Giữ đủ bằng chứng nhưng chỉ công nhận mỗi tác động nghiệp vụ một lần; không gộp hoặc tạo bàn giao chỉ dựa vào mã kiện, mã hồ sơ hay khoảng cách thời gian.

## Mục tiêu học tập

- Phân biệt bản ghi tiếp nhận, thao tác nguồn, xác nhận của từng bên và bàn giao được công nhận.
- Phân loại hai bản ghi cùng mã kiện dựa trên phạm vi nhận, vai trò, bằng chứng và bên giữ hàng.
- Tính riêng số lượt tiếp nhận, số xác nhận có ý nghĩa, hồ sơ bàn giao và chuyển giao ở cấp kiện.
- Thiết kế quy tắc xử lý quét lặp, mất mạng, cập nhật sai thứ tự và bàn giao một phần mà không làm sai trạng thái hiện tại.
- Kiểm chứng tiêu chí nghiệm thu liên quan đến bằng chứng giao hàng, thu COD và nộp tiền mà không nhân đôi tác động.

Trong vận hành logistics, cùng một mã kiện xuất hiện hai lần trên nhật ký có thể mang nhiều ý nghĩa: thiết bị gửi lại bản ghi khi có mạng, nhân viên vô tình quét lại kiện, bên giao và bên nhận cùng xác nhận một cuộc bàn giao, hoặc kiện thực sự được chuyển sang một bên giữ hàng khác. Nếu gộp tất cả thành “quét trùng”, hệ thống có thể làm mất một chặng vận chuyển có thật. Nếu coi tất cả là bàn giao mới, hệ thống có thể tăng khống sản lượng, chuyển sai trách nhiệm và tạo yêu cầu thu tiền không đúng.

Bài học tập trung vào cách phân tích bằng chứng và quy tắc nghiệp vụ để nhận diện các trường hợp này. Các mã, thời điểm và quy ước dưới đây là dữ liệu giả định phục vụ học tập, không phải quy trình bắt buộc cho mọi doanh nghiệp. Hàng hóa trong ví dụ là sách và quần áo thông thường.

## Điểm xuất phát: đang đếm bản ghi hay đếm hàng được chuyển giao?

Một lần quét chỉ cho biết một thao tác hoặc thông báo đã được ghi nhận. Muốn kết luận có bàn giao, cần xác định đối tượng, bên giao, bên nhận, phạm vi hàng được chấp nhận và bằng chứng tương ứng.

| Khái niệm | Đối tượng được nhận diện | Ví dụ | Sai lầm thường gặp |
|---|---|---|---|
| Đơn hàng | Yêu cầu mua hoặc xử lý của khách hàng | ĐH-580 gồm hai kiện sách | Một kiện đã qua kho thì coi toàn bộ đơn đã bàn giao |
| Kiện hàng | Đơn vị vật lý cần theo dõi riêng | K580-A, K580-B | Dùng mã đơn thay cho mã kiện, khiến hai kiện bị gộp |
| Vận đơn | Hồ sơ vận chuyển liên kết hàng và hành trình theo mô hình doanh nghiệp | VĐ-580 liên kết hai kiện trong ví dụ này | Mặc định mọi doanh nghiệp đều có quan hệ một vận đơn với một kiện |
| Lần giao | Một lần thực hiện giao đến người nhận, có kết quả riêng | LG-01 không gặp khách, LG-02 giao thành công | Quét lại ở LG-01 thì tạo LG-02 hoặc đánh dấu đã giao |
| Lần bàn giao | Một đợt chuyển trách nhiệm giữ hàng giữa hai bên, có danh sách chi tiết | BG-101: kho A giao cho tài xế L | Mỗi dòng quét đều tạo thêm một lần bàn giao |
| Bản ghi quét | Thông tin quan sát hoặc xác nhận từ người, thiết bị hay điểm tác nghiệp | SC-101: kho xác nhận giao K580-A | Coi có mã quét là đủ chứng minh người nhận đã nhận hàng |

Trong bài này, một **lần bàn giao** có thể chứa nhiều kiện. Cần phân biệt số hồ sơ bàn giao ở cấp đầu mục với số dòng kiện thực sự chuyển trách nhiệm. Một hồ sơ gồm hai kiện có thể tương ứng hai chuyển giao ở cấp kiện, nhưng vẫn chỉ có một đợt bàn giao.

Mô hình trạng thái của doanh nghiệp có thể khác nhau. Quy tắc phân biệt sự kiện phải làm rõ trạng thái nào theo kiện, trạng thái nào tổng hợp theo vận đơn hoặc đơn hàng, và bên nào đang chịu trách nhiệm giữ từng kiện.

## Ba lớp thông tin cần tách riêng

### Lớp bản ghi được tiếp nhận

Đây là dấu vết hệ thống nhận được: mã nguồn quét, nguồn gửi, người thao tác, thời điểm quét và thời điểm máy chủ tiếp nhận. Khi thiết bị mất kết nối, một thao tác có thể xuất hiện trong nhiều lượt gửi. Các lượt gửi cần được giữ để giải thích độ trễ, nhưng không được làm tăng số lần bàn giao.

Ví dụ: SC-101 được tạo lúc 08:00, đến máy chủ lúc 08:40 và được gửi lại lúc 08:41. Hai bản ghi nhận có thể cùng trỏ về một thao tác nguồn.

### Lớp xác nhận của các bên

Kho đánh dấu “đã giao ra” và tài xế đánh dấu “đã nhận vào” là hai xác nhận khác vai trò. Chúng có thể cùng phục vụ một lần bàn giao, không phải hai cuộc bàn giao. Không được xóa xác nhận của bên nhận chỉ vì mã kiện và mã bàn giao đã xuất hiện ở xác nhận của bên giao.

Một nhân viên quét nhầm hai lần ở cùng vai trò lại là trường hợp khác. Hai mã quét nguồn khác nhau vẫn có thể cùng xác nhận một nghĩa vụ nghiệp vụ đã được thực hiện trước đó.

### Lớp bàn giao đã được công nhận

Đây là kết quả đối soát theo chính sách của doanh nghiệp. Trong các ví dụ của bài, trách nhiệm giữ hàng chỉ được chuyển khi bên nhận đã chấp nhận phạm vi hàng và bằng chứng bàn giao đáp ứng điều kiện quy định. Xác nhận bên giao đơn lẻ mới là trạng thái chờ đối soát.

Doanh nghiệp có thể cho phép hình thức xác nhận khác như biên bản ký nhận được kiểm tra thủ công. BA phải nêu rõ loại bằng chứng nào đủ để công nhận, ai có quyền xác nhận và thời điểm trách nhiệm có hiệu lực. Không tự suy ra điều đó từ việc ứng dụng đã hiển thị “quét thành công”.

```mermaid
flowchart TD
    A["Bản ghi tiếp nhận"] --> B{"Đối chiếu nguồn và nội dung"}
    B -->|Gửi lại đúng nội dung| C["Liên kết thao tác cũ, giữ dấu vết tiếp nhận"]
    B -->|Nội dung mâu thuẫn| D["Chờ đối soát, không ghi đè căn cứ cũ"]
    B -->|Thao tác nguồn mới| E["Xác định loại hành động và vai trò xác nhận"]
    E -->|Không phải bàn giao| L["Lưu quan sát, không chuyển trách nhiệm"]
    E -->|Xác nhận bàn giao| F{"Có thêm xác nhận hoặc phạm vi hợp lệ?"}
    F -->|Không, đã xác minh lặp| G["Giữ dấu vết lặp, không tăng tác động"]
    F -->|Chưa xác minh| D
    F -->|Có| H["Ghép theo bàn giao, kiện và phạm vi nhận"]
    H --> I{"Đủ bằng chứng và liên tục trách nhiệm?"}
    I -->|Chưa đủ| D
    I -->|Đủ| J["Công nhận chuyển giao một lần trên dòng kiện"]
    J --> K["Cập nhật bên giữ hàng, trạng thái và số liệu đối soát"]
```

## Những dấu hiệu giúp phân loại đúng

Không có một dấu hiệu riêng lẻ như “cùng mã trong 30 giây” đủ để xác định mọi trường hợp. Cần kết hợp các nhóm thông tin sau.

| Nhóm | Dữ liệu cần làm rõ | Mục đích vận hành |
|---|---|---|
| Đối tượng | Mã kiện thực, vận đơn liên kết, đơn hàng, phiên bản nhãn khi có đổi nhãn | Biết hai lần quét có thực sự nói về cùng vật thể hay không |
| Phạm vi bàn giao | Mã bàn giao, dòng kiện, số lượng chấp nhận, tình trạng hàng | Tránh gộp hai kiện hoặc bỏ mất phần giao bổ sung |
| Hướng trách nhiệm | Bên giao, bên nhận, vai trò người xác nhận | Phân biệt xác nhận bổ sung với một chặng chuyển giao mới |
| Ngữ cảnh tác nghiệp | Chặng, chuyến, lượt xử lý, lần giao đến khách nếu liên quan | Nhận diện việc cùng một kiện quay lại điểm cũ rồi xuất đi lần nữa |
| Dấu vết nguồn | Nguồn tạo mã, mã thao tác nguồn, người và thiết bị thực hiện | Nhận diện gửi lại do mạng, không chỉ so giờ tiếp nhận |
| Thời gian | Thời điểm thao tác, thời điểm nhận bản ghi, thời điểm công nhận | Giải thích cập nhật đến muộn và thứ tự trạng thái |
| Bằng chứng | Bảng kê đã xác nhận, biên bản, bằng chứng nhận hàng, lý do ngoại lệ | Chứng minh thực tế giao nhận và phạm vi chấp nhận |

**Mã thao tác nguồn phải được hiểu trong phạm vi nguồn cấp mã.** Hai thiết bị hoặc hai hệ thống có thể dùng cách đánh số khác nhau. BA cần yêu cầu nhóm triển khai làm rõ phạm vi duy nhất trước khi dùng mã đó để đối chiếu. Không mặc định chuỗi “101” từ hai nguồn là một thao tác.

Đối với một dòng kiện, căn cứ công nhận thường xoay quanh **lần bàn giao đã được đối soát + mã kiện + phạm vi chấp nhận**. Khi phân biệt các xác nhận trong dòng đó, còn phải xét loại xác nhận và vai trò bên thực hiện. Đây là các khái niệm nghiệp vụ cần định nghĩa, không phải lời khẳng định rằng một khóa dữ liệu đơn lẻ sẽ xử lý được mọi ngoại lệ.

### Bảng phân biệt các tình huống dễ nhầm

| Hiện tượng quan sát | Phân loại phù hợp khi có đủ bằng chứng | Cách xử lý nghiệp vụ |
|---|---|---|
| Cùng thao tác nguồn, cùng nội dung, được nhận lại sau khi có mạng | Bản ghi gửi lại | Liên kết về thao tác đã có, không tạo xác nhận hay bàn giao mới |
| Hai thao tác nguồn khác nhau, cùng người xác nhận giao cùng kiện trong cùng BG, không có phần hàng mới | Quét lặp thao tác | Giữ dấu vết, đánh dấu lặp trong cùng vai trò, không tăng số dòng đã giao |
| Kho xác nhận giao và tài xế xác nhận nhận cùng kiện trong cùng BG | Hai xác nhận bổ sung cho một bàn giao | Giữ cả hai, chỉ chuyển trách nhiệm một lần khi đủ điều kiện |
| Cùng mã kiện, kho A → tài xế L rồi tài xế L → kho B | Hai bàn giao thực tế khác nhau | Công nhận từng chặng theo bằng chứng, duy trì chuỗi bên giữ hàng |
| Cùng mã kiện, kho A → tài xế L hai lần trong ngày, giữa hai lần có bàn giao trả lại đã xác minh | Hai bàn giao thực tế khác nhau | Gắn mã bàn giao và lượt xử lý riêng, không gộp chỉ vì cùng cặp bên |
| Cùng vận đơn nhưng hai mã kiện khác nhau | Hai đối tượng vật lý trong cùng hồ sơ | Xử lý từng kiện, tổng hợp đúng phạm vi |
| Cùng mã thao tác nguồn nhưng khác bên nhận, mã kiện hoặc số lượng | Bản ghi mâu thuẫn | Đưa phần thay đổi vào đối soát, không tự nhận là gửi lại an toàn |
| Hai mã bàn giao khác nhau nhưng cùng kiện, cùng hướng, không chứng minh được có lần chuyển mới | Có thể là tạo hồ sơ lặp | Chưa công nhận bàn giao thứ hai, kiểm tra bảng kê và bên đang giữ hàng |
| Lần giao LG-02 xuất hiện sau LG-01 nhưng chỉ có thao tác quét tại điểm hẹn | Một lần giao mới chưa chứng minh giao thành công | Theo dõi kết quả LG-02, chưa chuyển trách nhiệm sang khách |

Hai mã bàn giao khác nhau là dấu hiệu về hồ sơ, chưa phải bằng chứng chắc chắn về hai sự kiện vật lý. Ngược lại, hai bản ghi dùng chung mã bàn giao cũng chưa đủ để gộp nếu hồ sơ đang bị dùng sai hoặc thiếu phân tách chặng. Mâu thuẫn định danh cần được sửa bằng quy trình đối soát có lịch sử, không bằng cách tùy ý xóa dòng khó hiểu.

## Trình tự ra quyết định cho BA và vận hành

### Bước 1: Xác định đúng đơn vị vật lý

Hỏi “hai dòng đang nhắc đến cùng kiện hay chỉ cùng vận đơn?”. Nếu nhãn vận đơn được dán trên nhiều kiện nhưng không có mã kiện con, kết quả quét không đủ để phân biệt số kiện. Đây là thiếu hụt nhận diện cần đưa vào yêu cầu quy trình, thay vì đoán rằng lần thứ hai là trùng.

Khi đổi nhãn, cần quan hệ nhãn cũ với nhãn mới và thời điểm hiệu lực. Không được coi hai nhãn của một kiện là hai kiện mới; cũng không được gộp hai kiện khác nhau chỉ vì cùng nội dung đơn hàng.

### Bước 2: Xác định mỗi dòng là xác nhận gì

Làm rõ quét để tìm hàng, kiểm đếm, xếp lên xe, bàn giao, nhận hàng hay xác nhận giao đến khách. Một lượt kiểm kê không chuyển trách nhiệm. Một xác nhận xếp xe có thể chỉ là bước chuẩn bị, tùy quy trình đã thống nhất.

So sánh đúng loại hành động và đúng vai trò. “Giao ra” và “nhận vào” không loại trừ nhau dù xảy ra sát nhau và cùng một mã kiện.

### Bước 3: Kiểm tra liệu trách nhiệm có thực sự chuyển thêm lần nữa

Xem bên giữ hàng ngay trước sự kiện, bên nhận sau sự kiện, phạm vi hàng và bằng chứng. Muốn công nhận lần bàn giao thứ hai, cần giải thích được vì sao bên giao lại đang có quyền và khả năng giao kiện đó.

Ví dụ, sau khi kho A giao K580-A cho tài xế L, một dòng tiếp theo vẫn ghi kho A giao K580-A cho L không tự tạo thêm chuyển giao. Phải có bằng chứng đây là phần hàng chưa bàn giao, một cuộc bàn giao mới sau khi kiện quay lại, hoặc phát hiện hồ sơ trước chưa được công nhận.

### Bước 4: Kiểm tra tính liên tục theo nghiệp vụ, không theo thứ tự gói tin đến

Nếu bản ghi kho B nhận kiện đến trước bản ghi kho A xuất kiện do thiết bị kho A mất mạng, không được kết luận ngay rằng kho B nhận một lần “dư thừa”. Tạm chờ đối soát chuỗi, kiểm tra bằng chứng và thời điểm thực tế.

Khi xác nhận muộn hợp lệ được bổ sung, lịch sử phải phản ánh đúng chặng cũ nhưng trạng thái hiện tại vẫn thuộc bên giữ hàng mới nhất đã được công nhận. Một bản ghi cũ đến muộn không được kéo kiện từ kho B quay về tài xế L.

### Bước 5: Chọn kết quả xử lý rõ ràng

Có thể dùng các nhãn nghiệp vụ sau trong yêu cầu và màn hình đối soát:

- **Bản ghi gửi lại:** cùng thao tác nguồn, nội dung tương thích, đã liên kết được.
- **Thao tác lặp:** thao tác nguồn mới nhưng không thêm xác nhận có ý nghĩa trong cùng vai trò và phạm vi.
- **Xác nhận bổ sung:** thêm bằng chứng hợp lệ cho cùng cuộc bàn giao.
- **Bàn giao khác:** có phạm vi hoặc chặng chuyển trách nhiệm riêng, đã đủ bằng chứng.
- **Chờ đối soát:** chưa đủ dữ liệu để công nhận hoặc gộp.
- **Mâu thuẫn:** dữ liệu không tương thích, cần xác minh và xử lý theo thẩm quyền.

“Chờ đối soát” không đồng nghĩa đã bàn giao và cũng không đồng nghĩa chắc chắn là trùng. Phiếu cần nêu kiện nào bị ảnh hưởng, bên đang giữ hàng đã được công nhận gần nhất, thông tin còn thiếu và người chịu trách nhiệm làm rõ.

## Sản phẩm mẫu: hai kiện sách qua kho và tài xế

### Dữ kiện và chính sách giả định

ĐH-580 có hai kiện K580-A và K580-B, cùng thuộc VĐ-580. Kho A bàn giao cả hai cho tài xế L theo BG-101. Sau đó, L bàn giao riêng K580-A cho kho B theo BG-102; K580-B vẫn do L giữ.

Trong ví dụ này:

- Mỗi kiện được nhận nguyên kiện; không tách một kiện thành nhiều phần tại điểm bàn giao.
- Một dòng kiện được công nhận khi bên giao và bên nhận đã xác nhận phù hợp trên bảng kê, không còn mâu thuẫn về phạm vi.
- Thời điểm nhận hàng thực tế được ghi trong bằng chứng đã đối soát; thời điểm hệ thống nhận bản ghi chỉ phục vụ theo dõi cập nhật.
- Thiết bị kho A và thiết bị của L có lúc mất mạng. Các mốc giờ trong bảng là cùng một ngày, cùng múi giờ và đã đối chiếu được đồng hồ.

| Dòng nhận | Mã quét nguồn | Giờ thao tác | Giờ hệ thống nhận | BG / kiện | Hành động và hướng bàn giao |
|---|---|---|---|---|---|
| R1 | SC-101 | 08:00:00 | 08:40:00 | BG-101 / K580-A | Kho A xác nhận giao cho L |
| R2 | SC-101 | 08:00:00 | 08:41:00 | BG-101 / K580-A | Gửi lại đúng nội dung R1 |
| R3 | SC-102 | 08:00:05 | 08:40:04 | BG-101 / K580-A | Kho A quét lại xác nhận giao cho L |
| R4 | SC-103 | 08:00:09 | 08:40:07 | BG-101 / K580-A | L xác nhận đã nhận từ kho A |
| R5 | SC-104 | 08:01:00 | 08:01:01 | BG-101 / K580-B | Kho A xác nhận giao cho L |
| R6 | SC-105 | 08:01:08 | 08:01:09 | BG-101 / K580-B | L xác nhận đã nhận từ kho A |
| R7 | SC-106 | 08:25:00 | 08:25:01 | BG-102 / K580-A | L xác nhận giao cho kho B |
| R8 | SC-107 | 08:25:08 | 08:25:09 | BG-102 / K580-A | Kho B xác nhận đã nhận từ L |

Bảng kê xác nhận rằng R3 là lần quét nhầm của cùng vai trò, không có phần hàng bổ sung. Các mã SC trong bảng thuộc cùng phạm vi quản lý nên so sánh trực tiếp được. Ngoài tám dòng trên, không có lần bàn giao nào khác trong tình huống này.

### Kết quả cần đạt

**R1 và R2:** hai lượt hệ thống tiếp nhận, một thao tác nguồn. R2 được liên kết về R1, không tạo thêm xác nhận giao ra.

**R1 và R3:** hai thao tác nguồn nhưng cùng xác nhận giao K580-A trong BG-101. Bằng chứng đã nêu R3 là quét nhầm. R3 không thêm một lần chuyển trách nhiệm.

**R1 và R4:** hai xác nhận ở hai vai trò cho cùng dòng kiện trong BG-101. R4 phải được giữ vì cung cấp xác nhận bên nhận; không được loại R4 như bản ghi gửi lại.

**R5 và R6:** cùng BG-101 nhưng khác kiện với R1. Đây là dòng bàn giao K580-B, không phải trùng với dòng K580-A.

**R7 và R8:** xác nhận cho BG-102, đưa K580-A từ L sang kho B. Đây là cuộc bàn giao tiếp theo, không trùng BG-101. Khi R7, R8 đến lúc 08:25, hệ thống còn thiếu xác nhận điện tử của chặng trước cho K580-A. Theo chính sách ví dụ, chặng này chờ đối soát chuỗi cho đến khi bằng chứng BG-101 được nhận và đối chiếu đầy đủ.

Sau khi đối soát toàn bộ dữ liệu đến 08:41:

| Chỉ tiêu | Kết quả | Cách hiểu |
|---|---:|---|
| Dòng tiếp nhận trong nhật ký | 8 | Bao gồm cả lượt gửi lại |
| Thao tác nguồn khác nhau | 7 | SC-101 chỉ được tính một lần |
| Xác nhận có ý nghĩa nghiệp vụ | 6 | Loại tác động lặp của SC-102, giữ cặp giao và nhận cho mỗi dòng kiện |
| Hồ sơ bàn giao được công nhận | 2 | BG-101 và BG-102 |
| Dòng kiện đã chuyển trách nhiệm | 3 | K580-A tại BG-101, K580-B tại BG-101, K580-A tại BG-102 |
| Số kiện vật lý khác nhau | 2 | K580-A và K580-B |

Bên giữ hàng cuối cùng: kho B giữ K580-A; L giữ K580-B. VĐ-580 đang ở nhiều bên giữ hàng, không được gán toàn bộ vận đơn là “đã vào kho B”. Đơn hàng chưa có bằng chứng giao thành công cho người nhận cuối.

Sự khác nhau giữa các chỉ tiêu là có chủ đích. Nếu báo cáo chỉ ghi “số sự kiện: 3” mà không nêu đơn vị, kho có thể hiểu là ba đợt bàn giao, còn bộ phận đối soát lại hiểu là ba kiện khác nhau.

### Hồ sơ kết luận và lý do thiết kế

Bộ đầu ra sau đối soát phải có đủ các dòng sau để vận hành kiểm tra lại được, không chỉ có tổng số:

| Dòng / thao tác | Kết luận cuối | Liên kết và tác động được giữ |
|---|---|---|
| R1 / SC-101 | Xác nhận giao hợp lệ | BG-101 / K580-A, ghép với xác nhận nhận R4 |
| R2 / SC-101 | Bản ghi gửi lại | Trỏ về thao tác của R1; không thêm xác nhận hoặc chuyển giao |
| R3 / SC-102 | Thao tác lặp đã xác minh | Liên kết cùng vai trò với R1; lưu căn cứ bảng kê xác nhận quét nhầm |
| R4 / SC-103 | Xác nhận nhận bổ sung | Hoàn thiện BG-101 / K580-A, công nhận A → L một lần |
| R5 / SC-104 và R6 / SC-105 | Cặp xác nhận giao và nhận hợp lệ | Hoàn thiện BG-101 / K580-B, công nhận A → L một lần |
| R7 / SC-106 và R8 / SC-107 | Cặp xác nhận của bàn giao khác | Hoàn thiện BG-102 / K580-A, công nhận L → B một lần sau khi đủ chuỗi |

Ba lựa chọn thiết kế quan trọng:

1. **Tách lượt tiếp nhận khỏi xác nhận:** R2 vẫn xuất hiện trong nhật ký để giải thích mất mạng, nhưng không làm tăng sáu xác nhận có ý nghĩa. Nhờ vậy, số liệu đồng bộ và số liệu bàn giao không bị đánh đồng.
2. **Ghép theo vai trò và từng kiện:** R4 được giữ thay vì bị loại theo mã kiện; K580-B có dòng kết quả riêng. Nhờ vậy, cả bằng chứng bên nhận và phần hàng chưa đến kho B đều không bị mất.
3. **Công nhận theo chuỗi thay vì giờ máy chủ nhận:** BG-102 được chờ rồi giải quyết khi đủ BG-101. Nhờ vậy, cập nhật muộn hoàn thiện lịch sử chứ không kéo trạng thái cuối lùi về tài xế L.

**Tiêu chí đầu-cuối:** Với chính sách và tám dòng đã nêu, khi hoàn tất đối soát đến 08:41 thì nhận được đúng bảng phân loại trên, hai hồ sơ bàn giao có dòng được công nhận, ba chuyển giao ở cấp kiện, kho B giữ K580-A và L giữ K580-B. Khi nhận lại nguyên nội dung R1 lần nữa, các kết quả nghiệp vụ này không đổi; chỉ nhật ký tiếp nhận tăng một dòng. Không có kết quả giao thành công cho khách hay khoản COD nào được tạo từ hai bàn giao nội bộ.

**Nhánh ngoại lệ:** Ở thời điểm 08:25:09, BG-102 còn chờ chuỗi cho K580-A; không tự gộp nó vào BG-101 và không công nhận nó dựa riêng vào giờ nhận bản ghi. Nếu bằng chứng BG-101 sau đó mâu thuẫn về bên nhận hoặc mã kiện, giữ BG-102 ở chờ đối soát, chỉ rõ K580-A và người phụ trách xác minh; không làm ảnh hưởng kết quả đã đủ bằng chứng của K580-B.

## Khi cùng cặp bên xuất hiện lần thứ hai

Giả sử một kiện quần áo có lịch sử đã được xác minh:

| Lần bàn giao | Hướng | Lý do |
|---|---|---|
| BG-201 | Kho A → tài xế M | Xuất đi giao |
| BG-202 | Tài xế M → kho A | Trả nội bộ để sửa nhãn địa chỉ chưa đúng |
| BG-203 | Kho A → tài xế M | Xuất lại sau khi hoàn tất sửa nhãn |

BG-201 và BG-203 có cùng kiện và cùng cặp bên giao nhận, nhưng là hai lần có thật vì có BG-202 chứng minh kiện đã quay về kho. Việc quay về kho trong ví dụ này là luồng xử lý nội bộ; chưa đủ để kết luận khách đã trả hàng hay đơn hàng đã bị hủy.

Nếu không có BG-202 hoặc bằng chứng tương đương, BG-203 phải được kiểm tra. Có thể thiếu một chặng, có thể nhân viên tạo nhầm bảng kê mới, hoặc hồ sơ trước chưa phản ánh đúng thực tế. Không lấy việc “mã BG khác” thay cho việc xác minh chuỗi trách nhiệm.

Khoảng cách thời gian chỉ giúp khoanh vùng kiểm tra. Hai chặng hợp lệ có thể sát nhau tại điểm trung chuyển; một thao tác gửi lại có thể đến sau nhiều giờ. Ngưỡng thời gian dùng để cảnh báo cần được mô tả là điều kiện gợi ý, không phải kết luận tự động cho mọi trường hợp.

## Giao một phần, lần giao đến khách và thu hộ

### Bàn giao thiếu một phần danh sách

Một bảng kê dự kiến có ba kiện nhưng bên nhận chỉ xác nhận hai kiện. Lần quét thứ hai của kiện thứ nhất không được bù cho kiện thứ ba còn thiếu. Đối soát phải dựa trên tập mã kiện được chấp nhận, không dựa trên số lượt quét.

Nếu kiện còn thiếu được bàn giao sau, đó là phần bổ sung có phạm vi mới. Doanh nghiệp cần quyết định rõ dùng dòng bổ sung trong cùng đợt hay mở một đợt khác. Dù dùng cách nào, phải giữ được:

- Kiện nào đã chuyển trách nhiệm và thời điểm được chấp nhận.
- Kiện nào chưa chuyển, hiện ai giữ và vì sao thiếu.
- Phạm vi mới ở lần bổ sung, không ghi đè kết quả bàn giao ban đầu.
- Số lượng tổng hợp không tăng khi các xác nhận cũ được gửi lại.

Nếu hàng được quản lý nguyên kiện, yêu cầu “nhận nửa kiện” là một thay đổi phạm vi: cần quy trình mở kiện, kiểm đếm hoặc chia kiện mới, không tự biến thành hai lần bàn giao của cùng kiện nguyên vẹn. Nếu doanh nghiệp thực sự quản lý nội dung theo số lượng, phải định nghĩa đơn vị và số lượng còn lại trước khi kết luận hai lần quét là lặp.

### Một kiện có nhiều lần giao đến khách

LG-01 không gặp khách và LG-02 giao thành công là hai lần giao khác nhau. LG-01 không làm chuyển trách nhiệm sang khách chỉ vì nhân viên đã quét tại địa chỉ giao. LG-02 cần bằng chứng giao hàng đáp ứng chính sách của doanh nghiệp.

Bằng chứng giao hàng có thể bao gồm người nhận, phạm vi hàng chấp nhận, kết quả giao và thời điểm thực tế. Một ảnh gửi lại hoặc một xác nhận được tải lên lại sau mất mạng vẫn gắn với lần giao đã có. Không tạo thêm lần giao thành công để khớp số lượng tệp nhận được.

Trường hợp một phần đơn hàng đã giao, phần còn lại giao trong lần khác phải xử lý ở cấp kiện hoặc cấp dòng hàng mà doanh nghiệp đã quy định. Không loại lần giao thứ hai chỉ vì cùng khách, cùng vận đơn hoặc cùng ngày.

### Tiền COD có đơn vị đối soát riêng

Chuyển hàng từ kho sang tài xế và từ tài xế sang kho trung chuyển không tự phát sinh thêm nghĩa vụ thu COD từ khách. Thu tiền của khách và tài xế nộp tiền về doanh nghiệp cũng là hai nghiệp vụ khác nhau, dù đều có số tiền liên quan đến cùng vận đơn.

Ví dụ độc lập: một đơn quần áo có K-C1 trị giá thu hộ 360.000 đồng và K-C2 trị giá thu hộ 240.000 đồng; phí khác bằng 0. Chính sách ví dụ cho phép giao một phần và phân bổ COD đúng theo hai số tiền này. Khách nhận K-C1, chưa nhận K-C2. Bằng chứng giao hàng và biên nhận xác nhận đã thu 360.000 đồng cho K-C1.

- Gửi lại bản ghi giao K-C1 không tạo khoản thu thêm 360.000 đồng.
- Bàn giao vật lý K-C2 trở lại kho không xóa khoản đã thu của K-C1.
- Giao K-C2 thành công trong lần sau là nghiệp vụ riêng, với khoản cần thu 240.000 đồng theo chính sách đã nêu.
- Bảng kê tài xế nộp 360.000 đồng là bước nộp tiền đã thu, không phải một lần thu thêm từ khách.

Nếu bảng kê tài xế chỉ ghi nộp 350.000 đồng, chênh lệch với khoản đã thu là **10.000 đồng**. Cần mở đối soát khoản tiền thiếu, không sửa trạng thái kiện thành “chưa giao” và không tạo lại một sự kiện thu để bù. Khi chưa có quy tắc phân bổ COD cho giao một phần, BA phải coi đó là thông tin còn thiếu, không tự chia đều theo số kiện.

## Quy tắc nghiệp vụ cần chốt thành yêu cầu

Các quy tắc dưới đây là mẫu để cụ thể hóa với đơn vị vận hành, không phải các mặc định áp dụng cho mọi doanh nghiệp.

| Mã | Quy tắc đề xuất | Tác động cần giữ ổn định |
|---|---|---|
| BG-Q1 | Cùng thao tác nguồn trong đúng phạm vi cấp mã, nội dung tương thích và đã xử lý thì chỉ liên kết lượt nhận mới | Không tăng bàn giao, sản lượng hoặc khoản thu |
| BG-Q2 | Cùng thao tác nguồn nhưng nội dung thay đổi trọng yếu thì ghi nhận mâu thuẫn, không tự ghi đè | Giữ căn cứ đã công nhận và đưa thay đổi vào đối soát |
| BG-Q3 | Quét lặp cùng vai trò trong một dòng bàn giao không tạo thêm dòng kiện đã nhận | Không tăng số kiện nhận; vẫn tìm lại được thao tác lặp |
| BG-Q4 | Xác nhận của bên giao và bên nhận được lưu riêng, ghép vào đúng dòng kiện | Không bỏ mất bằng chứng bên nhận |
| BG-Q5 | Chỉ công nhận một chuyển giao khi đủ bằng chứng theo chính sách và phạm vi được chấp nhận rõ ràng | Không chuyển trách nhiệm chỉ từ một thao tác chuẩn bị |
| BG-Q6 | Hai chặng thực tế khác nhau của cùng kiện được giữ riêng, kể cả cùng ngày hay cùng cặp bên | Không mất lịch sử trung chuyển, trả nội bộ hoặc xuất lại |
| BG-Q7 | Bản ghi đến muộn được đối soát theo trình tự nghiệp vụ, không lấy giờ tiếp nhận làm giờ chuyển trách nhiệm | Không đưa trạng thái hiện tại về chặng cũ |
| BG-Q8 | Hồ sơ mới chưa chứng minh được lần chuyển mới thì chưa làm tăng sản lượng đã công nhận | Không coi mọi mã bàn giao mới là một thành tích mới |
| BG-Q9 | Tập kiện đã chấp nhận là căn cứ tổng hợp bàn giao một phần | Không dùng số lượt quét để lấp kiện thiếu |
| BG-Q10 | Tác động giao hàng, thu tiền và nộp tiền được đối soát riêng nhưng liên kết được | Không nhân đôi COD hoặc xóa khoản thu vì kiện khác chưa giao |

“Một lần xử lý nghiệp vụ” cần được hiểu ở cả tác động sau bàn giao: trạng thái, bên giữ hàng, báo cáo sản lượng, thông báo, khoản thu và bảng kê liên quan. Trên màn hình có một dòng nhưng báo cáo vẫn cộng hai lần thì yêu cầu chống trùng chưa đạt.

## Chứng cứ, ngoại lệ và quyền xử lý

### Không ép mọi tình huống vào hai nhãn “trùng” hoặc “không trùng”

Một kiện được ghi nhận tại hai nơi trong các thời điểm không thể đối chiếu có thể do đồng hồ sai, chọn nhầm mã kiện, ghi nhận muộn hoặc nhầm bảng kê. Nếu chưa đủ bằng chứng, chỉ ra mâu thuẫn và giữ trạng thái chờ; không suy diễn kiện đã đồng thời nằm ở hai nơi.

Nhật ký phục vụ việc truy vết phải cho thấy bản ghi gốc, quan hệ với bản ghi đã có, kết quả phân loại, người xử lý và lý do. Phân loại “lặp” không có nghĩa xóa mất dấu vết thao tác ban đầu.

### Những việc người đối soát cần nhìn thấy

- Kiện và vận đơn đang xét, phạm vi hàng dự kiến và được nhận thực tế.
- Chuỗi bên giữ hàng đã được công nhận, cùng bằng chứng tại mỗi chặng.
- Hai hoặc nhiều bản ghi đang bị so sánh, vai trò người xác nhận, giờ thao tác và giờ nhận.
- Loại thông tin khác nhau: bên nhận, chặng, mã bảng kê, phạm vi nhận hoặc khoản tiền.
- Kết quả hiện tại: đã liên kết là lặp, bổ sung bằng chứng, công nhận chặng mới hay chờ làm rõ.
- Hệ quả nếu xác nhận điều chỉnh: thay đổi trách nhiệm nào, chỉ tiêu nào và khoản tiền nào bị ảnh hưởng.

Bằng chứng giao hàng chỉ nên hiển thị cho vai trò cần dùng để đối soát; không đưa dữ liệu người nhận vượt quá nhu cầu lên báo cáo trùng lặp chung.

### Chốt cách điều chỉnh có kiểm soát

Cần chỉ định ai được phân loại thao tác lặp, ai được công nhận bàn giao khác và ai được duyệt điều chỉnh trách nhiệm hoặc tiền. Với ngoại lệ chưa xác minh, quy trình phải giao người phụ trách và thời hạn xử lý phù hợp vận hành.

Khi kết luận cũ bị thay đổi, lưu liên kết đến kết luận thay thế và lý do. Tránh sửa âm thầm bản ghi gốc làm mất căn cứ giải thích vì sao kiện từng được tính cho tài xế hoặc kho nào. Sau điều chỉnh, trạng thái và các chỉ tiêu liên quan cần được tính lại nhất quán, không tạo thêm một dòng bàn giao để che sai sót cũ.

## Tiêu chí nghiệm thu theo kết quả vận hành

Mỗi ca cần kiểm tra cả nhật ký, số liệu đối soát và trạng thái hiện tại, không chỉ kiểm tra thông báo trên màn hình quét.

| Ca | Với dữ kiện | Khi | Kết quả cần nghiệm thu |
|---|---|---|---|
| NT-01 | Một thao tác giao K-A đã được ghi nhận hợp lệ | Cùng thao tác và cùng nội dung được nhận lại sau mất mạng | Có dấu vết nhận lại; không thêm xác nhận nghiệp vụ, không đổi số kiện hoặc COD |
| NT-02 | Một bên đã xác nhận giao K-A trong BG-A | Người đó vô tình quét lại cùng kiện, cùng vai trò, không có phạm vi mới | Liên kết thao tác lặp; số dòng kiện bàn giao vẫn là một |
| NT-03 | BG-A có xác nhận bên giao nhưng chưa có bên nhận | Bên nhận xác nhận phù hợp | Giữ cả hai xác nhận; dòng kiện được công nhận theo chính sách, chỉ một lần chuyển trách nhiệm |
| NT-04 | Kho A đã giao K-A cho tài xế; tài xế đang giữ hợp lệ | Tài xế và kho B hoàn tất bằng chứng BG-B | BG-B được giữ là chặng mới; bên giữ hàng thành kho B |
| NT-05 | Có chuỗi A → M, M → A đã xác minh | Xuất hiện bằng chứng đầy đủ cho A → M lần nữa | Ghi nhận chặng xuất lại, không gộp với lần xuất đầu |
| NT-06 | Bản ghi chặng trước bị chậm; chặng sau đã đến nhưng chưa đủ chuỗi | Bằng chứng chặng trước đến và được đối soát | Hoàn thiện lịch sử theo thực tế; trạng thái cuối không quay về chặng trước |
| NT-07 | Cùng mã thao tác nguồn đang có nội dung bên nhận X | Nhận bản ghi cùng mã nhưng bên nhận Y | Phát hiện mâu thuẫn; không tự công nhận Y, không ghi đè bằng chứng X |
| NT-08 | Bảng kê dự kiến K-A, K-B, K-C; chỉ K-A và K-B được nhận | K-A bị quét thêm một lần | Vẫn chỉ hai kiện được nhận; K-C còn thiếu và bên chịu trách nhiệm được chỉ rõ |
| NT-09 | Một lần giao thành công và một khoản thu COD đã công nhận | Bằng chứng giao hàng được tải lại | Vẫn một lần giao thành công, một khoản thu; giữ liên kết tệp bổ sung nếu có |
| NT-10 | LG-01 không gặp khách và chưa có chuyển giao sang khách | LG-02 có bằng chứng nhận hàng hợp lệ | Giữ hai lần giao, chỉ LG-02 thành công; không xem LG-02 là thao tác trùng |
| NT-11 | Hai mã BG khác nhau cùng nói về một kiện, cùng hướng và chưa chứng minh lần chuyển mới | Hồ sơ thứ hai được tiếp nhận | Không cộng thêm sản lượng đã công nhận; tạo việc đối soát hồ sơ có thể lặp |
| NT-12 | Đã thu COD 360.000 đồng, bảng kê nộp ghi 350.000 đồng | Đối soát tiền được thực hiện | Hiện thiếu 10.000 đồng; không tự đảo kết quả giao hàng hoặc tạo thêm khoản thu |

Với ca đến muộn, cần kiểm tra cả trước và sau khi đủ bằng chứng: lúc chưa đủ thì hiển thị chờ đúng phạm vi; sau đối soát thì lịch sử, bên giữ hàng và báo cáo phải thống nhất. Nếu đồng hồ nguồn chưa đáng tin, ca kiểm thử phải phản ánh việc cần thêm căn cứ xác định thứ tự, không giả định giờ thiết bị luôn chính xác.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gộp mọi dòng cùng mã kiện trong một phút | Lấy khoảng cách thời gian thay cho ngữ cảnh, có thể bỏ mất bàn giao nhanh tại điểm trung chuyển | Sai: hai lần quét sát nhau là trùng → Đúng: kiểm tra vai trò, hướng, phạm vi và chuỗi bên giữ hàng; giờ chỉ là dấu hiệu khoanh vùng |
| Loại xác nhận bên nhận vì bên giao đã quét cùng kiện, cùng BG | Nhầm hai vai trò bổ sung với một thao tác gửi lại; làm thiếu bằng chứng chấp nhận hàng | Giữ xác nhận giao và nhận riêng, ghép vào cùng dòng kiện; chỉ tính một chuyển giao sau khi đủ điều kiện |
| Hễ mã BG mới thì cộng một bàn giao mới | Đồng nhất hồ sơ mới với chuyển động vật lý; nhân đôi sản lượng hoặc giao trách nhiệm cho bên không giữ hàng | Yêu cầu giải thích bên giao đang giữ kiện từ chặng nào; hồ sơ chưa có bằng chứng chuyển mới phải chờ đối soát |
| Lấy dòng đến máy chủ cuối cùng làm trạng thái hiện tại | Thiết bị mất mạng khiến bản ghi chặng cũ đến muộn, kéo kiện đang ở kho B về tài xế | Dùng chuỗi đã xác minh và thời điểm có hiệu lực nghiệp vụ; bổ sung chặng lịch sử mà giữ đúng bên giữ hàng cuối |
| Đủ ba lượt quét thì đóng bảng kê ba kiện | Một kiện bị quét lặp có thể che kiện thiếu, làm tranh chấp hàng thất lạc | Đối chiếu tập mã kiện được chấp nhận với tập dự kiến; K-A quét hai lần vẫn không thay cho K-C |
| Tải lại bằng chứng giao thì cộng lại COD, hoặc nộp thiếu tiền thì đảo trạng thái giao | Không tách giao hàng, thu tiền và nộp tiền; làm sai công nợ lẫn kết quả giao | Liên kết bằng chứng tải lại về lần giao và khoản thu đã có; mở đối soát chênh lệch tiền riêng, không tự tạo khoản thu mới |
| Xóa bản ghi đã phân loại lặp để báo cáo “sạch” | Mất căn cứ giải thích sự cố mạng và quyết định đối soát, khó truy trách nhiệm | Giữ bản ghi gốc, liên kết bản ghi chuẩn, lý do, người xử lý và kết luận; báo cáo loại tác động lặp thay vì xóa lịch sử |

## Bài thực hành

Các bài độc lập với nhau và với sản phẩm mẫu. Chỉ dùng chính sách, mã và dữ kiện trong từng bài; không chuyển kết quả hay tiền từ bài này sang bài khác.

### Bài 1 — Đếm đúng đơn vị

BG-T1 dự kiến kho P giao nguyên kiện K-T1 cho tài xế T. Chính sách yêu cầu xác nhận phù hợp của cả hai bên. Tất cả mã thao tác dưới đây cùng phạm vi nguồn cấp mã; cả năm dòng đã đến máy chủ:

| Dòng | Thao tác nguồn | Nội dung |
|---|---|---|
| T-R1 | T1 | Kho P xác nhận giao K-T1 trong BG-T1 |
| T-R2 | T2 | T xác nhận nhận K-T1 trong BG-T1, phù hợp T1 |
| T-R3 | T1 | Gửi lại nguyên nội dung T-R1 |
| T-R4 | T3 | Kho P quét nhầm lại cùng vai trò, đã xác minh không có phạm vi mới |
| T-R5 | T4 | T quét kiểm kê K-T1 trên xe; không phải hành động bàn giao |

Không có bàn giao nào khác, bằng chứng BG-T1 đã đủ. Hãy phân loại năm dòng và lập bảng gồm số lượt tiếp nhận, thao tác nguồn khác nhau, xác nhận giao/nhận có ý nghĩa cho BG-T1, hồ sơ bàn giao, chuyển giao ở cấp kiện và bên giữ hàng cuối. Nêu riêng vì sao T-R5 không tạo bàn giao dù là thao tác hợp lệ.

### Bài 2 — Bản ghi đến muộn và nội dung mâu thuẫn

K-U ban đầu do kho A giữ. BG-U1 là A → tài xế D, đủ cặp xác nhận phù hợp và bằng chứng nhận thực tế lúc 10:00 nhưng toàn bộ bản ghi đến máy chủ lúc 11:00. BG-U2 là D → kho B, nhận thực tế lúc 10:20, đủ cặp xác nhận đến máy chủ lúc 10:21. Đồng hồ và bằng chứng đã được đối chiếu; không có chặng khác. Chính sách yêu cầu đủ bằng chứng và liên tục chuỗi trách nhiệm mới công nhận chặng sau.

Lúc 11:05, máy chủ nhận thêm một dòng dùng đúng nguồn và mã thao tác nhận của BG-U1 nhưng đổi bên nhận từ D sang E; chưa có căn cứ điều chỉnh được duyệt. Các bằng chứng gốc còn nguyên và không có bằng chứng thay thế khác.

Hãy lập bảng ở ba mốc 10:21, 11:00 và 11:05, nêu trạng thái đối soát của hai BG, bên giữ hàng đang được công nhận, cách xử lý dòng thay đổi và tác động lên lịch sử. Đề xuất hai tiêu chí nghiệm thu cho cập nhật đến muộn và mâu thuẫn; phân biệt “bên giữ được công nhận” với khẳng định vị trí vật lý chưa xác minh tại 10:21.

### Bài 3 — Tổng hợp bàn giao một phần và hồ sơ tạo nhầm

Tình huống sau độc lập với các ví dụ trên. Đơn ĐH-900 có hai kiện quần áo K900-1 và K900-2. Cả hai đang ở kho X. Mỗi kiện được theo dõi nguyên kiện, có mã riêng. Chính sách công nhận bàn giao yêu cầu xác nhận phù hợp của cả hai bên.

Dữ kiện:

1. BG-901 dự kiến kho X giao cả hai kiện cho tài xế N. N thực nhận K900-1; K900-2 còn ở kho X, đã được ghi nhận là chưa giao.
2. Với K900-1, kho có thao tác nguồn A1 xác nhận giao; N có A2 xác nhận nhận. Hai nội dung phù hợp và có bảng kê xác nhận.
3. A1 được máy chủ tiếp nhận thêm một lần với đúng nội dung cũ sau mất mạng.
4. Kho vô tình tạo A3, tiếp tục xác nhận giao K900-1 trong BG-901. Nhân viên kiểm tra xác nhận không có kiện hay phạm vi nhận mới.
5. BG-902 ghi nhận N giao K900-1 cho kho Y. Cả hai bên có xác nhận phù hợp và bằng chứng đầy đủ.
6. Một nhân viên tạo nhầm BG-903, vẫn ghi kho X giao K900-1 cho N. Chưa có bằng chứng K900-1 quay về kho X.
7. Chưa có lần giao đến khách và chưa có khoản COD nào phát sinh trong tình huống này.

Hãy trả lời trước khi xem phần đối chiếu:

- Bản ghi nào là gửi lại? Thao tác nào là quét lặp?
- Vì sao A2 phải được giữ dù cùng mã kiện và BG với A1?
- Có bao nhiêu hồ sơ bàn giao đã được công nhận ít nhất một dòng kiện? Có bao nhiêu chuyển giao ở cấp kiện?
- Ai đang giữ từng kiện? BG-901 đã hoàn thành toàn bộ phạm vi dự kiến chưa?
- Có được loại BG-902 là trùng hoặc tự công nhận BG-903 là bàn giao thứ ba không?
- Cần yêu cầu thêm bằng chứng gì để kết luận BG-903?

### Bài 4 — Giao nhiều lần, tải lại bằng chứng và lệch tiền

Đơn ĐH-P có hai kiện K-P1, K-P2; số COD phân bổ lần lượt là 180.000 và 120.000 đồng, phí khác bằng 0. Chính sách cho phép giao từng kiện, bằng chứng giao hàng và biên nhận tiền được đối soát riêng:

- LG-P1: khách nhận K-P1, bằng chứng hợp lệ; biên nhận C1 xác nhận thu 180.000 đồng. K-P2 chưa được nhận, vẫn do tài xế giữ.
- Sau mất mạng, bằng chứng LG-P1 và biên nhận C1 được gửi lại nguyên nội dung một lần; mã nguồn và liên kết không đổi.
- LG-P2: khách nhận K-P2 với bằng chứng hợp lệ; biên nhận C2 xác nhận thu 120.000 đồng. Đây là lần giao mới có thật, không phải gửi lại LG-P1.
- Tài xế nộp 295.000 đồng theo bảng kê, chỉ để nộp toàn bộ tiền đã thu của ĐH-P; chưa có bù trừ hoặc điều chỉnh được duyệt.

Hãy lập kết quả sau LG-P1 và sau LG-P2 gồm phạm vi đã giao, bên giữ phần còn lại, khoản COD đã thu, khoản còn cần thu từ khách và tiền còn phải đối soát với tài xế. Tính chênh lệch sau khi nộp tiền, phân loại lượt gửi lại và nêu ba điều hệ thống không được tự làm khi xử lý chênh lệch.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án bài thực hành 1–4</summary>

**Bài 1.** T-R1 và T-R2 là hai xác nhận khác vai trò cho một dòng bàn giao; T-R3 gửi lại thao tác T1; T-R4 là thao tác lặp đã xác minh; T-R5 là quan sát kiểm kê hợp lệ nhưng không chuyển trách nhiệm. Kết quả: **5** lượt tiếp nhận, **4** thao tác nguồn khác nhau T1–T4, **2** xác nhận giao/nhận có ý nghĩa cho BG-T1, **1** hồ sơ bàn giao được công nhận, **1** chuyển giao cấp kiện, tài xế T giữ K-T1. Không cộng T-R5 vào số bàn giao vì mục đích kiểm kê không tạo bên nhận mới.

**Bài 2.**

| Mốc | BG-U1 / BG-U2 | Bên giữ được công nhận và cách xử lý |
|---|---|---|
| 10:21 | BG-U1 chưa có trên hệ thống; BG-U2 chờ đủ chuỗi | Kho A là bên giữ được công nhận gần nhất. Hiển thị báo cáo nhận ở B đang chờ đối soát, không khẳng định kiện vật lý còn tại A |
| 11:00 | Cả hai đủ bằng chứng, công nhận theo chuỗi A → D → B | Kho B giữ K-U; lịch sử hiệu lực ghi nhận chặng 10:00 và 10:20, không lấy 11:00 làm thời điểm kiện quay về D |
| 11:05 | Kết quả gốc giữ nguyên, dòng đổi D thành E là mâu thuẫn cần xác minh | Không ghi đè BG-U1, không chuyển sang E; bên giữ cuối vẫn là B trong khi phần thay đổi chờ thẩm quyền xử lý |

Tiêu chí 1: Với BG-U2 đang chờ, khi đủ BG-U1 hợp lệ đến muộn thì hoàn thiện đúng hai chặng, chỉ hai chuyển giao, bên giữ cuối là B. Tiêu chí 2: Với chuỗi đã công nhận, khi cùng mã nguồn có nội dung bên nhận khác đến thì giữ cả dấu vết và căn cứ gốc, tạo việc đối soát có người phụ trách, không tự đổi trách nhiệm. Hai tiêu chí bảo vệ cả tính đầy đủ của lịch sử và tính ổn định của kết quả hiện tại.

**Bài 3.**

- Lượt tiếp nhận thêm của A1 là bản ghi gửi lại cùng thao tác nguồn; A3 là thao tác lặp cùng vai trò sau khi đã xác minh không có phạm vi mới.
- A2 là xác nhận bên nhận, bổ sung cho A1 trong cùng cuộc bàn giao. Loại A2 sẽ làm mất điều kiện công nhận trách nhiệm theo chính sách đề bài.
- Hai hồ sơ BG-901 và BG-902 đã được công nhận ở phần có bằng chứng. Có hai chuyển giao ở cấp kiện: K900-1 từ kho X sang N và từ N sang kho Y. BG-901 chỉ hoàn tất một trong hai dòng dự kiến, chưa hoàn thành toàn bộ.
- Kho Y đang giữ K900-1. Kho X vẫn giữ K900-2. Không suy rộng trạng thái của K900-1 cho cả đơn ĐH-900.
- BG-902 là chặng mới có thật theo dữ kiện. BG-903 chưa được công nhận vì thiếu chuỗi trách nhiệm và bằng chứng chuyển mới; tạo mã hồ sơ mới chưa đủ.
- Cần đối chiếu bên đang giữ thực tế, bảng kê và xác nhận của X, N, Y, cùng mọi chứng cứ cho thấy kiện đã quay về X nếu có. Nếu BG-903 chỉ là hồ sơ tạo nhầm, ghi nhận kết quả đó với liên kết đối soát; không xóa lịch sử để che thao tác nhầm.
- Không được tạo kết quả giao thành công hoặc khoản thu COD từ các bàn giao nội bộ đã nêu.

**Bài 4.** Sau LG-P1, khách giữ K-P1, tài xế giữ K-P2; đã thu **180.000 đồng**, còn cần thu **120.000 đồng** từ khách khi K-P2 được giao theo chính sách. Trước khi có bản nộp tiền, 180.000 đồng là tiền tài xế đã thu và cần nộp/đối soát, chưa thể kết luận đó là thiếu hụt. Lượt gửi lại bằng chứng và C1 không tạo thêm lần giao hay khoản thu.

Sau LG-P2, khách đã nhận cả hai kiện qua hai lần giao; không còn kiện chưa giao hoặc COD còn cần thu từ khách trong phạm vi đề. Tổng thu C1 + C2 = **300.000 đồng**. Sau khi tài xế nộp **295.000 đồng**, chênh lệch cần đối soát là **300.000 − 295.000 = 5.000 đồng thiếu nộp**, không phải khoản khách còn nợ. Giữ LG-P1 là lần giao có phần được nhận và LG-P2 là lần giao phần còn lại, không biến lượt tải lại thành lần giao thứ ba.

Ba điều không được tự làm: tạo khoản thu thứ hai cho C1; đảo kết quả giao để khớp tiền; tăng số tiền cần thu từ khách thêm 5.000 đồng. Phải mở đối soát tiền với tài xế và liên kết bảng kê tới C1, C2 vì giao hàng, thu tiền và nộp tiền là ba kết quả khác nhau.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao không so trực tiếp mã thao tác “101” từ hai nguồn cấp mã chưa rõ phạm vi?
2. Cùng một mã kiện và cùng BG, “giao ra” và “nhận vào” khác nhau thế nào so với hai lần “giao ra”?
3. Vì sao hai mã BG khác nhau chưa chứng minh hai lần bàn giao, còn cùng cặp bên giao nhận cũng chưa chứng minh trùng?
4. Nếu đồng hồ thiết bị sai, có thể chỉ sắp xếp theo giờ thao tác để chốt bên giữ hàng không? Cần thêm gì?
5. Một bằng chứng giao hàng hợp lệ có tự chứng minh tài xế đã nộp đủ COD về doanh nghiệp không?
6. Khi kết luận “trùng” bị thay đổi sau đối soát, cần giữ những gì để giải thích được trách nhiệm và báo cáo?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Mã chỉ có ý nghĩa trong phạm vi được cấp; hai nguồn có thể cùng dùng “101” cho hai thao tác khác nhau. Phải xác định nguồn và phạm vi duy nhất trước khi đối chiếu nội dung, nếu không sẽ gộp nhầm bằng chứng.
2. Giao ra và nhận vào là hai vai trò bổ sung, có thể cùng đủ điều kiện cho một chuyển giao. Hai lần giao ra cùng phạm vi chỉ bị kết luận lặp sau khi xác minh không có nghĩa vụ hay phần hàng mới; mã nguồn khác nhau không tự biến thành chặng mới.
3. Mã BG mới có thể chỉ là hồ sơ tạo nhầm. Cùng cặp bên vẫn có thể bàn giao thật lần nữa nếu kiện đã quay về hợp lệ; cần chuỗi trách nhiệm, phạm vi và bằng chứng thay vì suy từ mã hoặc tên bên.
4. Không. Giờ thao tác không đáng tin có thể làm đảo chặng; cần đối chiếu bảng kê, xác nhận hai bên, chuỗi bên giữ hàng và căn cứ hiệu chỉnh thời gian. Nếu vẫn thiếu, giữ chờ đối soát chứ không đoán thứ tự.
5. Không. Bằng chứng giao xác nhận phạm vi nhận hàng theo chính sách; thu từ khách cần biên nhận tương ứng và nộp về doanh nghiệp cần bảng kê/chứng từ nộp tiền. Liên kết ba loại chứng cứ để đối soát nhưng không thay thế chúng cho nhau.
6. Giữ bản ghi gốc, kết luận cũ, kết luận thay thế, bằng chứng, lý do, người có thẩm quyền và thời điểm điều chỉnh. Sau đó kiểm tra lại trạng thái, bên giữ hàng và chỉ tiêu liên quan vì sửa một kết luận có thể thay đổi nhiều đầu ra mà không được nhân đôi tác động.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ mỗi mã đang nhận diện đơn hàng, vận đơn, kiện, lần giao hay lần bàn giao; không dùng chúng thay thế nhau.
- [ ] Phạm vi duy nhất của mã thao tác nguồn đã được xác định; có ca cùng mã nhưng khác nguồn để tránh gộp nhầm.
- [ ] Gửi lại cùng thao tác và nội dung không làm tăng xác nhận, chuyển giao, sản lượng hoặc khoản thu.
- [ ] Quét lặp cùng vai trò và xác nhận bổ sung khác vai trò được phân loại khác nhau, có bằng chứng đối chiếu.
- [ ] Bàn giao mới được kiểm tra bên giao đang giữ hàng, phạm vi nhận và điều kiện công nhận; không chỉ dựa vào mã BG mới.
- [ ] Cập nhật muộn và sai thứ tự có kết quả trước/sau đối soát rõ ràng; trạng thái cuối không lùi về chặng cũ.
- [ ] Bàn giao một phần so theo tập mã kiện được nhận; kiện thiếu có bên chịu trách nhiệm và không được bù bằng lượt quét lặp.
- [ ] Lần giao không thành công, giao một phần và giao thành công liên kết đúng bằng chứng; tải lại tệp không tạo lần giao mới.
- [ ] Thu COD và nộp tiền được đối soát riêng; số tiền thiếu tính được, không tự đảo trạng thái hàng hoặc đòi khách trả thêm.
- [ ] Ngoại lệ thiếu/mâu thuẫn bằng chứng có người xử lý, lý do, phạm vi bị ảnh hưởng và quyền duyệt điều chỉnh rõ ràng.
- [ ] Nhật ký giữ bản gốc, liên kết phân loại và lịch sử quyết định; báo cáo không cộng tác động lặp và chỉ vai trò cần thiết được xem bằng chứng người nhận.

## Ghi nhớ khi chốt yêu cầu

Trước một cặp bản ghi cùng mã, hãy hỏi theo thứ tự: **cùng vật thể nào, cùng phạm vi nào, vai trò xác nhận gì, thuộc cuộc bàn giao nào, trách nhiệm có chuyển thêm không, và bằng chứng nào xác nhận điều đó?**

Bản ghi gửi lại cần được liên kết; quét lặp cần được giữ dấu vết nhưng không nhân đôi tác động; xác nhận hai phía cần được ghép đúng; bàn giao thực tế khác cần được bảo toàn. Khi chưa đủ căn cứ, giữ ngoại lệ chờ đối soát và chỉ rõ việc cần làm, thay vì buộc hệ thống đoán.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/)
   Tra cứu mô hình sự kiện quan sát chuỗi cung ứng, thời điểm sự kiện và thời điểm ghi nhận, đối tượng, địa điểm và ngữ cảnh nghiệp vụ để phân tích nhật ký qua các bên.
2. [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/)
   Tra cứu từ vựng cho bước nghiệp vụ, trạng thái và vai trò nguồn/đích khi mô tả giao ra, nhận vào; dùng để tránh so sánh hai xác nhận khác ý nghĩa như bản sao.
3. [GS1 — General Specifications](https://www.gs1.org/standards/barcodes-epcrfid-id-keys/gs1-general-specifications)
   Tra cứu nguyên tắc định danh và SSCC cho đơn vị logistics, hỗ trợ làm rõ đối tượng vật lý được quét thay vì mặc định mã đơn hàng là mã kiện.

Các nguồn trên hỗ trợ định danh và ngữ nghĩa sự kiện; điều kiện công nhận bàn giao, phân quyền đối soát và phân bổ COD trong bài là chính sách giả định cần chốt riêng với doanh nghiệp, không phải quy định mặc định của GS1.
