# Xử lý mất một kiện trong vận đơn nhiều kiện đang tiếp tục giao

> **Trọng tâm bài học:** Cho các kiện đủ điều kiện tiếp tục giao trong khi kiện thiếu được tìm kiếm, xác minh và xử lý bằng hồ sơ riêng. **Nguyên tắc cốt lõi:** Kết quả vận đơn phải tổng hợp từ từng kiện và từng lần giao; bằng chứng giao một phần không xác nhận giao đủ, còn COD chưa phát sinh vì chưa giao không phải tiền mặt bị thiếu.

## Mục tiêu học tập

- Phân biệt phạm vi của đơn hàng, vận đơn, kiện hàng, lần giao, hồ sơ sự cố và hồ sơ tài chính trong một ca thiếu kiện.
- Thiết kế điều kiện cho phép giao tiếp và quy tắc tổng hợp trạng thái khi một kiện chưa rõ vị trí.
- Xác định tập kiện được mỗi POD xác nhận và chuỗi bằng chứng bàn giao cần giữ khi điều tra.
- Tính số phải thu theo phần hàng thực nhận, đồng thời phân loại lệch thu và lệch bàn giao tiền.
- Kiểm chứng kết quả nghiệp vụ khi quét trùng, dữ liệu đến sai thứ tự hoặc thiết bị mất kết nối.
- Viết quy tắc và tiêu chí nghiệm thu cho ca xác nhận mất hoặc tìm thấy kiện sau khi đã xử lý tổn thất.

Một vận đơn có bốn kiện không có nghĩa là bốn kiện luôn ở cùng một chỗ, cùng được giao trong một lần hoặc cùng đi đến một kết quả. Khi thiếu một kiện, hai việc phải diễn ra song song: bảo toàn cơ hội giao các kiện còn lại và điều tra đúng phạm vi kiện bị thiếu. Đánh dấu cả vận đơn là “thất lạc” sẽ che mất hàng đang tiếp tục giao; đánh dấu “đã giao” sau bằng chứng giao một phần lại che mất tổn thất.

Bài này xét hàng hóa thông thường, được phép vận chuyển, không nguy hiểm và không có yếu tố sinh học. Tên trạng thái, ngưỡng thời gian và thẩm quyền dưới đây là mô hình nghiệp vụ minh họa, cần được chốt theo hợp đồng dịch vụ và quy trình của đơn vị vận chuyển; không phải chính sách bồi thường mặc định.

## 1. Chốt đúng đối tượng trước khi xử lý sự cố

| Đối tượng | Ý nghĩa trong bài | Không được đồng nhất với |
|---|---|---|
| Đơn hàng | Cam kết mua bán giữa bên bán và bên mua; có các dòng hàng và giá trị thanh toán | Một vận đơn hoặc một kiện |
| Vận đơn | Đối tượng quản lý dịch vụ vận chuyển; trong tình huống này liên kết một tập kiện đã xác định | Một lần giao hoặc một lần quét mã |
| Kiện hàng | Đơn vị vật lý có mã định danh riêng, được kiểm đếm và bàn giao | Một dòng hàng; một kiện có thể chứa nhiều dòng hàng |
| Lần giao | Một lượt thực hiện giao tại địa chỉ với danh sách kiện thực tế mang đi và kết quả cụ thể | Toàn bộ vòng đời vận đơn |
| Hồ sơ sự cố | Hồ sơ tìm kiếm, xác minh mất và xử lý trách nhiệm đối với kiện liên quan | Trạng thái giao của tất cả kiện khác |
| Hồ sơ tài chính | Nghĩa vụ thu, số đã thu, tiền đã bàn giao và đối soát | Kết quả giao hoặc giá trị bồi thường |

Phải có quan hệ truy vết từ vận đơn đến từng kiện và từ kiện đến nội dung hàng tương ứng. Nếu chỉ biết “4 kiện, COD 1.500.000 đồng” mà không biết kiện nào chứa hàng gì, hệ thống chưa có cơ sở để tự chia COD theo kiện.

Không sửa số kiện kỳ vọng từ bốn thành ba để làm cho số đã giao khớp với tổng. Nếu có nghiệp vụ tách vận đơn hoặc lập vận đơn thay thế, phải lưu quan hệ với vận đơn gốc, giữ lịch sử bốn kiện và ngăn cùng một nghĩa vụ thu bị tính hai lần.

## 2. Tình huống xuyên suốt: ba kiện tiếp tục đi, một kiện phải điều tra

Các dữ kiện sau là ví dụ học tập được giả định riêng cho bài này:

- Đơn hàng `DH-270` được giao bằng vận đơn `VD-270`, có bốn kiện `K1`, `K2`, `K3`, `K4`.
- Bên bán đã cung cấp bảng kê nội dung và phê duyệt giao một phần. Mỗi phần hàng trong từng kiện có thể được người nhận chấp nhận độc lập.
- Cả bốn kiện có sự kiện tiếp nhận tại kho giao cuối. Khi chuẩn bị bàn giao cho nhân viên giao nhận, kiểm đếm thực tế chỉ tìm thấy `K1`, `K2`, `K4`; chưa có bằng chứng `K3` đã được bàn giao ra khỏi kho.
- Người nhận xác nhận chấp nhận giao một phần. Việc này được ghi nhận theo kênh cho phép và gắn với vận đơn, danh sách kiện, số tiền phải trả.
- Phí vận chuyển đã được bên bán trả riêng. COD trong ví dụ chỉ là khoản tiền hàng phải thu, không gồm phí vận chuyển hay phụ phí.

| Kiện | Nội dung minh họa | COD được bên bán phân bổ, phê duyệt |
|---|---|---:|
| K1 | Bộ sổ ghi chép | 300.000 đồng |
| K2 | Hộp dụng cụ văn phòng | 450.000 đồng |
| K3 | Tập bìa hồ sơ | 250.000 đồng |
| K4 | Bộ khay đựng giấy | 500.000 đồng |
| **Tổng** | | **1.500.000 đồng** |

Mục tiêu vận hành là cho `K1`, `K2`, `K4` tiếp tục giao theo điều kiện đã duyệt, đồng thời mở hồ sơ tìm `K3`. Chưa được gọi `K3` là “mất đã xác nhận” chỉ vì lần kiểm đếm đầu tiên không tìm thấy nó.

Kết quả về sau trong tình huống này:

1. Lần giao `LG-01` mang theo `K1`, `K2`, `K4`. Người nhận nhận `K1`, `K2`; `K4` chưa bàn giao thành công và được mang về điểm lưu giữ được chỉ định. COD thu hợp lệ là 750.000 đồng.
2. Lần giao `LG-02` giao thành công `K4`, thu 500.000 đồng.
3. `K3` không được gán kết quả của `LG-01` hoặc `LG-02` vì không có mặt trong danh sách kiện thực tế mang đi. Hồ sơ riêng sau đó mới đủ căn cứ để xác nhận mất.
4. Tổng COD thu theo hàng thực nhận là 1.250.000 đồng. Phần 250.000 đồng gắn với `K3` không tự biến thành tiền nhân viên giao nhận phải nộp thiếu.

## 3. Tách ba trục trạng thái để vận đơn không “nuốt mất” ngoại lệ

### 3.1. Trạng thái kiện

Các trạng thái giao nhận phải phản ánh vị trí, quyền quản lý và kết quả vật lý của từng kiện. Có thể mô hình hóa đường đi bình thường và nhánh sự cố như sau:

```mermaid
flowchart TD
    A["Tại kho"] --> B["Đã bàn giao cho người giao"]
    B --> C["Đang giao"]
    C --> D["Đã giao"]
    C --> E["Chưa giao được"]
    E --> F["Giữ để giao lại hoặc hoàn"]
    A -. "Kiểm đếm thiếu" .-> G["Phát hiện thiếu"]
    B -. "Phát hiện thiếu sau nhận tuyến" .-> G
    G --> H["Nghi thất lạc"]
    H --> I["Đang tìm kiếm"]
    I --> J["Xác nhận mất theo thẩm quyền"]
    I --> K["Tìm thấy với bằng chứng hiện tại"]
    K --> L["Kiểm tra và lập phương án tiếp"]
    L -. "Được duyệt giao tiếp" .-> A
```

“Nghi thất lạc” có thể là cờ ngoại lệ tách khỏi trạng thái luân chuyển, thay vì thay toàn bộ trạng thái kiện. Khi đó vẫn giữ được thông tin “lần xác nhận có mặt cuối: kho giao cuối” trong lúc tình trạng hiện tại là chưa rõ vị trí. Chỉ chọn một cách biểu diễn thống nhất; không để một hệ thống gọi là mất, hệ thống khác vẫn phát sinh lệnh giao tự động cho cùng kiện.

Những điều cần chốt:

- Ai được ghi nhận thiếu, ai được kết luận mất và cần những bằng chứng nào?
- Kiện đang nghi thất lạc có bị chặn xuất tuyến, chặn quét “đã giao” thông thường và chặn phát sinh khoản thu mới hay không?
- Trạng thái “tìm thấy” có bắt buộc kiểm tra lại mã, số lượng, niêm phong và quyết định xử lý trước khi quay lại luồng giao không?
- Một xác nhận mất có thể được hiệu chỉnh bằng sự kiện phục hồi như thế nào mà vẫn giữ nguyên lịch sử?

Không dùng thao tác sửa trực tiếp bản ghi cuối để xóa dấu vết sự cố.

### 3.2. Trạng thái tổng hợp vận đơn

Vận đơn được tổng hợp từ kết quả các kiện, không từ bản quét gần nhất của bất kỳ kiện nào.

| Tình trạng các kiện | Thể hiện hợp lý ở cấp vận đơn |
|---|---|
| K1, K2, K4 đang đi giao; K3 đang tìm | Đang giao, có một kiện sự cố |
| K1, K2 đã giao; K4 chờ giao lại; K3 đang tìm | Giao một phần, còn kiện đang xử lý |
| K1, K2, K4 đã giao; K3 đã xác nhận mất | Đã giao ba trong bốn kiện, có một kiện mất; chờ hoặc đã kết thúc xử lý vận chuyển theo quy định |
| Cả bốn kiện đã giao hợp lệ, không còn xung đột bằng chứng | Đã giao đủ |

Có thể dùng nhãn khác, nhưng phải nhìn ra được ít nhất bốn con số: tổng kiện kỳ vọng, đã giao, còn trong luồng vận chuyển và đang có sự cố. Khi các nhóm này được dùng để kiểm đếm, chúng phải loại trừ nhau; không cộng thêm cờ ngoại lệ vào tổng như một kiện mới.

Một vận đơn có thể kết thúc vận chuyển với kết quả “giao một phần có tổn thất”, trong khi hồ sơ bồi thường vẫn đang mở. Ngược lại, chi tiền bồi thường xong không có nghĩa là đã bàn giao đủ hàng. Cần tách điều kiện đóng vận chuyển, đóng hồ sơ sự cố và đóng tài chính.

### 3.3. Trạng thái COD

Theo dõi riêng:

- Khoản COD theo bảng kê gốc của đơn hàng/vận đơn.
- Phiên bản phân bổ và phương án thu một phần đã được phê duyệt.
- Số phải thu của những kiện được chấp nhận trong từng lần giao.
- Số thực thu, người giữ tiền, khoản đã bàn giao và khoản đã đối soát.
- Phần nghĩa vụ chưa được thực hiện hoặc đã được điều chỉnh theo quyết định hợp lệ.

Không thay số COD gốc thành 1.250.000 đồng rồi làm mất lịch sử 250.000 đồng liên quan đến kiện mất. Nếu bên bán điều chỉnh nghĩa vụ thanh toán, lưu quyết định điều chỉnh và phiên bản hiệu lực; số gốc vẫn có thể được truy vết.

## 4. Phát hiện thiếu: khoanh phạm vi trước, chưa vội quy trách nhiệm

Khi kiểm đếm thiếu một kiện, nhân viên kho cần tạo sự kiện có đối tượng là `K3`, liên kết `VD-270` và bảng kê bàn giao đang xử lý. Sự kiện nên có số lượng kỳ vọng, số lượng thực có, địa điểm, người kiểm đếm và thời điểm phát hiện.

### 4.1. Những kiểm tra đầu tiên

1. **Xác nhận danh tính.** Mã quét có đúng mã kiện hay chỉ là mã vận đơn? Một mã vận đơn được quét ba lần không chứng minh có ba kiện khác nhau.
2. **Đối chiếu bảng kê nhận vào.** Có bằng chứng nhận thực tế từng kiện hay chỉ có bảng kê dự kiến? Bản quét lô không đủ để mặc nhiên kết luận mọi kiện trong lô đều đã có mặt.
3. **Kiểm tra phạm vi được phép.** Khu chờ chia tuyến, vị trí lưu tạm, kiện lệch tuyến, khu ngoại lệ và những lần bàn giao liên quan. Không mở rộng sang dữ liệu không liên quan tới hồ sơ.
4. **Bảo toàn bằng chứng.** Giữ nhật ký quét gốc, phiên bản bảng kê, xác nhận chênh lệch và chứng từ bàn giao. Không tạo bản quét lùi ngày để làm khớp hồ sơ.
5. **Đưa kiện thực có vào danh sách xuất thực tế.** Bàn giao `K1`, `K2`, `K4` phải được kiểm đếm và ký nhận theo đúng ba mã; `K3` xuất hiện trong danh sách chênh lệch chứ không trong xác nhận đã nhận hàng của người giao.

Nếu phát hiện thiếu sau khi đã nhận tuyến, cũng phải ghi nhận tại thời điểm phát hiện, bảo đảm an toàn hàng còn lại và đối chiếu mốc nhận tuyến. Không hồi tố việc thiếu về kho chỉ để thay đổi bên chịu trách nhiệm.

### 4.2. Phân biệt dấu vết với kết luận

| Dấu vết | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| Máy quét ghi K3 tại kho | Có bản ghi mã K3 theo thiết bị, thời điểm và ngữ cảnh đó | K3 chắc chắn còn tại kho lúc hiện tại |
| Bảng kê dự kiến có K3 | K3 thuộc tập hàng dự kiến bàn giao | Bên nhận đã nhận thực tế K3 |
| Biên bản bàn giao có danh sách mã được hai bên xác nhận | Có bằng chứng về phạm vi trách nhiệm theo lần bàn giao đó | Nguyên nhân mất hoặc nghĩa vụ bồi thường cuối cùng |
| Ba kiện khác có POD | Các kiện được ghi rõ trên POD đã có bằng chứng giao | K3 cũng đã được giao |
| Không có bản quét rời kho | Chưa thấy sự kiện đó trong dữ liệu đang có | Chắc chắn kiện chưa từng rời kho; có thể còn dữ liệu ngoại tuyến |

Điểm nhận trách nhiệm cuối cùng phải dựa trên chuỗi bằng chứng được công nhận, có cả chênh lệch và thời điểm hiệu lực. “Người quét cuối” không đương nhiên là “người làm mất”. Hồ sơ điều tra cần phân biệt mốc lưu giữ cuối được xác nhận, khoảng trống trách nhiệm và kết luận đã được phê duyệt.

## 5. Quyết định cho các kiện còn lại tiếp tục giao

Một kiện thiếu không nhất thiết chặn mọi kiện cùng vận đơn. Tuy nhiên, tiếp tục giao cần có căn cứ, không phải lựa chọn mặc định của nhân viên giao nhận.

| Điều kiện | Đạt | Chưa đạt |
|---|---|---|
| Phần hàng tách được về nghiệp vụ, hợp đồng cho phép | Xét bước tiếp theo | Giữ các kiện liên quan tại điểm an toàn theo quy trình; không tự giao một phần |
| Có chấp thuận cần thiết của bên bán và người nhận | Lưu phạm vi chấp thuận | Xin quyết định theo kênh được ủy quyền |
| Có danh sách mã kiện thực có và bàn giao rõ ràng | Xuất đúng danh sách | Kiểm đếm lại, không ký nhận đại diện cả bốn kiện |
| COD, phí và quy tắc thanh toán một phần đã xác định | Hiển thị tiền theo phần được nhận | Không tự chia đều tiền hoặc tự giảm COD |
| Có thể ghi POD và kết quả theo từng kiện | Cho tiếp tục luồng giao | Dùng quy trình ngoại lệ có kiểm soát hoặc giữ chờ quyết định; không ghi “giao đủ” để vượt hạn chế hệ thống |

Nếu `K1` và `K3` là hai phần bắt buộc của cùng một bộ hàng không thể sử dụng riêng, bảng phân bổ tiền thôi chưa đủ để cho giao `K1`. Cần quyết định cụ thể về phần hàng đó. Những kiện độc lập khác có thể tiếp tục nếu đáp ứng các điều kiện tương ứng.

Khi người nhận đã đồng ý nhận ba kiện nhưng đến cửa chỉ nhận hai, phải tính lại phạm vi thực nhận và tiền thu theo quy tắc đã duyệt. Đồng ý giao một phần không phải cam kết sẽ nhận mọi kiện còn lại.

Nhân viên giao nhận cần thấy rõ trên tác vụ:

- Mang đi: `K1`, `K2`, `K4`.
- Không có trong chuyến: `K3`, đang xử lý thiếu tại kho; không yêu cầu người nhận xác nhận đã nhận kiện này.
- Số tiền theo danh sách được nhận; cảnh báo nếu tác vụ thu tiền vẫn đang dùng COD toàn vận đơn.
- Cách ghi nhận kiện không giao được, điểm trả về và quy tắc giao lại.

## 6. Ghi nhận từng lần giao, không dùng một POD cho toàn bộ vận đơn

Bằng chứng giao hàng (POD) của lần giao một phần phải trả lời được: ai nhận, nhận những mã kiện nào, vào thời điểm nào, theo cách xác thực nào và đã trả bao nhiêu. Dữ liệu người nhận chỉ thu thập trong phạm vi cần thiết và được phép theo chính sách áp dụng.

### 6.1. Lần giao LG-01

| Kiện | Có mang theo? | Kết quả | COD hợp lệ của lần này |
|---|---|---|---:|
| K1 | Có | Người nhận đã nhận | 300.000 đồng |
| K2 | Có | Người nhận đã nhận | 450.000 đồng |
| K3 | Không | Không thuộc danh sách mang đi; hồ sơ tìm kiếm riêng | 0 đồng |
| K4 | Có | Chưa bàn giao thành công, có mã lý do và bàn giao trả về | 0 đồng |
| **Tổng phải thu** | | | **750.000 đồng** |

POD tham chiếu `LG-01`, `K1`, `K2` và khoản thực thu. Kết quả `K4` có bằng chứng xử lý tương ứng nhưng không được đưa vào tập kiện đã nhận. `K3` không bị ghi “người nhận từ chối” hoặc “giao thất bại” chỉ vì nó cùng vận đơn.

Nếu dùng mã xác thực cấp vận đơn, nội dung được người nhận xác nhận vẫn phải gắn với tập kiện cụ thể. Một mã xác thực hợp lệ không được khiến hệ thống tự điền “đã giao” cho những kiện chưa có mặt.

### 6.2. Lần giao LG-02

`LG-02` chỉ mang `K4`. Khi giao thành công, POD mới tham chiếu `K4` và thu 500.000 đồng. `K1`, `K2` vẫn là kết quả của `LG-01`; không tạo lại khoản phải thu cho chúng.

Nếu người giao mới nhận lại `K4` từ kho, phải có một bàn giao mới. Lịch sử của `K3` không thay đổi chỉ vì một kiện khác đã được giao thêm.

### 6.3. Khi cần sửa kết quả giao

Một bản ghi “giao K1, K2, K3” sai không được sửa thành “giao K1, K2” một cách âm thầm. Cần lưu bản ghi gốc, lý do hiệu chỉnh, người phê duyệt, bản ghi thay thế và tác động đến COD. Nếu tiền đã được đối soát hoặc bằng chứng đang được dùng trong hồ sơ tranh chấp, việc hiệu chỉnh phải đi qua luồng thẩm quyền tương ứng.

## 7. COD một phần: tách không thu vì chưa giao khỏi thu thiếu

Trong tình huống ví dụ:

```text
COD gốc = 300.000 + 450.000 + 250.000 + 500.000
        = 1.500.000 đồng

LG-01: K1 + K2 được nhận → phải thu 750.000 đồng
LG-02: K4 được nhận      → phải thu 500.000 đồng
Tổng thực thu hợp lệ      = 1.250.000 đồng
Phần gắn với K3 chưa giao =   250.000 đồng
```

Điều kiện phân bổ đã được cho trước và phê duyệt. Không áp dụng phép chia `1.500.000 / 4` vì giá trị bốn kiện khác nhau. Với đơn có khuyến mại, trả trước, chiết khấu hoặc phí tính theo vận đơn, cần bảng phân bổ và quy tắc làm tròn riêng; không suy ra từ khối lượng hoặc số kiện.

### 7.1. Hai chênh lệch khác bản chất

- **Không thu do hàng chưa giao:** 250.000 đồng của `K3`, nếu chưa có quyết định khác. Đây không phải khoản tiền mặt đã thu mà chưa nộp.
- **Lệch giữa phải thu và thực thu:** Ví dụ `LG-01` phải thu 750.000 đồng nhưng người giao chỉ ghi nhận nhận 700.000 đồng. Chênh lệch cần kiểm tra là 50.000 đồng, không phải 800.000 đồng so với toàn bộ COD gốc.

Nếu người giao đã thu 750.000 đồng nhưng bảng kê bàn giao tiền chỉ có 700.000 đồng, đây lại là chênh lệch ở khâu bàn giao tiền. Không ghi đè số người nhận đã trả thành 700.000 đồng để bảng kê cân.

Một bảng đối soát cần giữ ba lớp riêng:

| Lớp kiểm tra | Cơ sở đối chiếu | Ví dụ bất thường |
|---|---|---|
| Nghĩa vụ thu ↔ thực thu | Tập kiện người nhận chấp nhận, phiên bản giá/thu được duyệt, biên nhận | Nhận K1, K2 nhưng chỉ thu 700.000 đồng |
| Thực thu ↔ tiền bàn giao | Biên nhận theo lần thu và bảng kê tiền của người giữ tiền | Thu 750.000 nhưng bàn giao 700.000 đồng |
| Tiền bàn giao ↔ chuyển trả bên bán | Giao dịch nộp tiền, kỳ đối soát, điều chỉnh và khoản phí hợp lệ | Tiền đã vào quỹ nhưng bị bỏ khỏi kỳ chuyển trả |

Khoản chuyển trả bên bán có thể khác số COD thu nếu có bù trừ phí được thỏa thuận. Bài này không giả định quyền tự bù trừ và không dùng khoản bồi thường `K3` để tự làm cân bảng kê COD.

### 7.2. Nếu đã thu nhầm toàn bộ COD

Giả sử `LG-01` chỉ giao `K1`, `K2` nhưng thu 1.500.000 đồng. Số thu vượt nghĩa vụ của lần đó là 750.000 đồng. Chưa được mặc nhiên coi tiền ấy là đã thanh toán trước cho `K4` và `K3`.

Cần lập ngoại lệ tài chính, xác minh biên nhận và xử lý hoàn trả hoặc chuyển thành khoản trả trước chỉ khi có phê duyệt thích hợp. Lần giao tiếp theo phải biết khoản nào đã được phân bổ hợp lệ để không thu hai lần. Hồ sơ mất vẫn mở riêng; không đợi kết luận trách nhiệm làm mất rồi mới nhìn nhận việc thu thừa.

## 8. Nhật ký quét mã và bằng chứng đến trễ không được làm đảo lộn hàng đã giao

Hệ thống tác nghiệp có thể mất kết nối, gửi lại dữ liệu hoặc đồng bộ sai thứ tự. BA cần mô tả kết quả nghiệp vụ mong muốn thay vì coi “bản tin đến cuối là đúng”.

### 8.1. Quét trùng và gửi lại

Một hành động giao `K1` được gửi lại ba lần do mạng chập chờn vẫn chỉ tạo một kết quả giao và một nghĩa vụ thu. Khóa nhận diện hành động phải ổn định qua các lần gửi lại, ví dụ một mã sự kiện được tạo tại thiết bị. Không tạo mã mới sau mỗi lần thử gửi.

Tuy nhiên, hai sự kiện cùng mã kiện không luôn là bản trùng. `K4` được quét nhận tuyến ở `LG-01` rồi nhận tuyến lại ở `LG-02` là hai bàn giao hợp lệ khác nhau. Cần phân biệt theo loại sự kiện, lần giao, chứng từ và ngữ cảnh thực tế; không loại mọi bản quét thứ hai của một kiện.

Hai POD mâu thuẫn cho cùng một kiện cũng không được coi là bản trùng vô hại. Chúng cần được giữ nguyên và đưa vào luồng kiểm tra xung đột, nhất là khi khác người nhận hoặc khác số tiền.

### 8.2. Sự kiện đến sai thứ tự

Ví dụ sau khi `K1` có POD hợp lệ, hệ thống mới nhận bản quét “K1 vào kho” có thời điểm nghiệp vụ trước lần bàn giao đi giao. Bản quét này bổ sung lịch sử, không làm `K1` quay về trạng thái tại kho và không mở lại khoản COD.

Mỗi sự kiện cần phân biệt thời điểm xảy ra và thời điểm hệ thống nhận được. Khi dữ liệu thiết bị không đáng tin cậy hoặc sự kiện có vẻ xảy ra sau POD nhưng lại thể hiện quay về kho, cần kiểm tra xem đây có phải nghiệp vụ hoàn/thu hồi thật hay lỗi mã, lỗi giờ. Không tự chọn một trạng thái chỉ theo thứ tự nhận bản tin.

Tương tự, một bản quét cũ của `K3` vừa đồng bộ không đủ để kết luận “tìm thấy K3”. “Tìm thấy” đòi hỏi xác nhận có mặt hiện tại và quy trình kiểm tra tương ứng.

### 8.3. Mất kết nối trong lần giao

Nếu quy trình cho phép giao ngoại tuyến, thiết bị cần có danh sách kiện và phiên bản số tiền đã duyệt trước đó. Nó phải lưu được kết quả theo mã kiện, POD, khoản thực thu và mã sự kiện để đồng bộ lại mà không nhân đôi giao dịch.

Nếu thiết bị chưa có phương án COD một phần được duyệt, không lấy số COD cả vận đơn làm thay thế. Cần dùng luồng ngoại lệ được ủy quyền hoặc giữ chờ quyết định, theo quy trình đã định. Không tạo xác nhận giao đủ tạm thời rồi “sửa sau”.

Khi đồng bộ, nếu trung tâm đã nhận quyết định hủy giao hoặc điều chỉnh phương án thu, hệ thống phải đưa xung đột ra xử lý. Bằng chứng đã giao và tiền đã thu thực tế vẫn phải được giữ; không từ chối dữ liệu rồi coi như hành vi vật lý chưa từng xảy ra.

## 9. Điều tra K3 song song với giao K1, K2, K4

Hồ sơ `SC-K3` nên có một người chịu trách nhiệm điều phối, mốc phản hồi và tuyến chuyển cấp theo quy định nội bộ. Thời gian tìm kiếm được xác định theo chính sách dịch vụ; không tự mặc định một số giờ dùng cho mọi loại tuyến.

Các công việc chính:

1. Khóa tập bằng chứng ban đầu và phạm vi kiện `K3`.
2. Đối chiếu từng lần bàn giao liên quan: dự kiến giao gì, thực nhận gì, ai xác nhận chênh lệch và vào lúc nào.
3. Tìm kiếm tại vị trí liên quan, kiểm tra kiện sai tuyến hoặc sai mã theo quyền được cấp.
4. Ghi nhận tiến triển, bằng chứng mới và tác động tới kế hoạch của riêng `K3`.
5. Khi đủ điều kiện, người có thẩm quyền xác nhận mất hoặc ghi nhận tìm thấy; không tự kết luận chỉ vì hết một bộ đếm hệ thống.
6. Mở hoặc cập nhật quy trình khiếu nại, bồi thường nếu thuộc phạm vi hợp đồng, giữ liên kết với hồ sơ giao nhận.

Khi cập nhật khách hàng hoặc bên bán, nội dung nghiệp vụ cần nhất quán: bao nhiêu kiện đã giao, bao nhiêu kiện còn tiếp tục giao, kiện nào đang xác minh và phần COD nào đã thu. Không thông báo “mất cả đơn” khi chỉ một kiện đang được tìm; cũng không nói “đã hoàn tất” chỉ vì ba kiện đã đến nơi. Việc thông báo thực tế phải theo kênh và thẩm quyền của đơn vị vận hành.

### Khi tìm thấy K3

- Kiểm tra đúng mã và tình trạng vật lý; ghi nhận nơi tìm thấy, người xác nhận, thời điểm và bằng chứng.
- Kiểm tra người nhận còn nhu cầu hay không, bên bán đã gửi bù hoặc đã hoàn tiền chưa, hồ sơ bồi thường đã tiến đến đâu.
- Nếu được tiếp tục giao, lập phương án và lần giao mới cho `K3`, cùng nghĩa vụ thu còn hiệu lực. Không đưa ngầm vào lần giao đã kết thúc.
- Nếu không được giao tiếp, chuyển xử lý hoàn, lưu giữ hoặc phương án hợp lệ khác theo quyết định có thẩm quyền.
- Nếu đã xác nhận mất hoặc đã bồi thường, xử lý phục hồi hồ sơ và tài chính theo quy trình riêng. Tìm thấy hàng không tự đảo ngược mọi khoản đã chi hoặc cho phép thu lại COD.

Giá trị COD 250.000 đồng của `K3` không phải mặc định mức bồi thường. Giá trị khai báo, chứng từ giá trị hàng, điều kiện dịch vụ và kết luận được phê duyệt là những đầu vào khác. Không dùng trạng thái mất để tự khấu trừ vào lương hoặc tiền COD do nhân viên đang giữ.

## 10. Dữ liệu tối thiểu và các quy tắc cần chốt

Không cần nhân bản toàn bộ dữ liệu đơn hàng vào hồ sơ mất. Cần đủ khóa liên kết để kiểm tra chuỗi hàng, bằng chứng và tiền:

| Nhóm dữ liệu | Trường nghiệp vụ quan trọng |
|---|---|
| Vận đơn và tập kiện | Mã vận đơn, danh sách kiện kỳ vọng, phiên bản thay đổi tập kiện nếu có |
| Nội dung và tiền | Ánh xạ dòng hàng với kiện, COD gốc, phân bổ đã duyệt, hiệu lực và người phê duyệt |
| Bàn giao | Mã bàn giao, bên giao/nhận, danh sách mã thực nhận, chênh lệch, điểm giao nhận |
| Lần giao | Mã lần giao, kiện mang theo, kết quả từng kiện, lý do chưa giao, nơi nhận lại kiện |
| Bằng chứng | Mã POD, tập kiện được xác nhận, hình thức xác thực, thời điểm, khoản thực thu liên quan |
| Nhật ký sự kiện | Mã sự kiện, loại, đối tượng, nguồn, thời điểm xảy ra/tiếp nhận, liên kết hiệu chỉnh |
| Sự cố | Kiện bị ảnh hưởng, thời điểm phát hiện, mốc lưu giữ cuối được xác nhận, người xử lý, căn cứ kết luận |
| Đối soát | Khoản thu, người giữ tiền, bảng kê bàn giao, khoản điều chỉnh, trạng thái xử lý lệch |

Các quy tắc bất biến nên được thống nhất trước khi nghiệm thu:

1. `K3` vẫn thuộc tập bốn kiện của `VD-270` dù chưa tìm thấy.
2. Không có POD của `K3` thì không được suy ra đã giao `K3` từ POD của kiện khác.
3. Kết quả một lần giao chỉ bao phủ các kiện có trong phạm vi thực hiện được xác nhận của lần đó.
4. Mỗi hành động thu có mã nhận diện duy nhất, có thể truy về lần giao và tập hàng làm phát sinh nghĩa vụ thu.
5. Tiền phải thu theo lần giao dựa trên tập kiện thực nhận và quy tắc đã được duyệt, không dựa đơn thuần vào tổng vận đơn.
6. Mất hàng, thiếu tiền thu và thiếu tiền bàn giao là ba loại ngoại lệ khác nhau.
7. Sự kiện cũ đến trễ không tự làm lùi kết quả đã được xác minh; xung đột phải được giữ lại để xử lý.
8. Đóng luồng giao hàng không tự đóng hồ sơ bồi thường hoặc hồ sơ tài chính.

## 11. Tiêu chí nghiệm thu theo tình huống vận hành

Các tiêu chí sau dùng dữ kiện `VD-270`, không thay cho quy định riêng về thời gian tìm kiếm hoặc mức bồi thường.

| Tình huống kiểm tra | Kết quả cần quan sát |
|---|---|
| Kho phát hiện thiếu K3 trước bàn giao tuyến | Mở sự cố cho K3; bảng kê thực bàn giao chỉ có K1, K2, K4; giữ tổng bốn kiện kỳ vọng |
| Phương án giao một phần đã được duyệt | K1, K2, K4 tiếp tục được lập tác vụ giao; K3 không có lệnh giao giả |
| Chưa có phân bổ COD hoặc chưa được phép giao một phần | Chặn hoàn tất tác vụ không đủ căn cứ; chỉ rõ việc cần phê duyệt, không tự chia tiền |
| LG-01 giao K1, K2; K4 chưa giao được | Hai kiện có POD, K4 có kết quả riêng và vết bàn giao trả về; phải thu 750.000 đồng |
| Người nhận xác nhận bằng mã dùng chung vận đơn | Chỉ K1, K2 thuộc tập xác nhận của LG-01; K3, K4 không tự chuyển đã giao |
| LG-02 giao K4 | Phải thu 500.000 đồng; không phát sinh lại khoản thu 750.000 đồng của LG-01 |
| Gửi lại cùng sự kiện LG-01 ba lần | Không nhân số kiện đã giao, POD hoặc khoản COD phải thu/thực thu |
| K4 xuất tuyến lần hai có sự kiện mới hợp lệ | Ghi nhận bàn giao mới, không loại nhầm là quét trùng |
| Bản quét K1 vào kho từ trước LG-01 đến sau POD | Bổ sung lịch sử nhưng không chuyển K1 về tại kho hoặc mở lại COD |
| Bản quét cũ K3 đến trễ trong khi đang tìm | Không tự đóng hồ sơ tìm kiếm; yêu cầu bằng chứng có mặt hiện tại |
| Thiết bị ngoại tuyến lưu LG-01 rồi gửi lại khi có mạng | Giữ đúng phạm vi hai kiện đã nhận và 750.000 đồng; xử lý đúng một lần, giữ thời điểm xảy ra |
| LG-01 chỉ thu 700.000 đồng | Mở lệch thu 50.000 đồng; không ghi K3 là đã giao hoặc coi cả 800.000 đồng là tiền mặt thiếu |
| LG-01 thu 750.000 nhưng chỉ bàn giao 700.000 đồng | Giữ số thực thu 750.000 đồng và tạo lệch bàn giao tiền 50.000 đồng |
| K3 được xác nhận mất | Cấp vận đơn thể hiện ba kiện đã giao, một kiện mất; hồ sơ trách nhiệm và bồi thường tách khỏi COD |
| K3 tìm thấy sau khi bên bán đã gửi bù | Không tự giao hoặc tự thu 250.000 đồng; yêu cầu phương án xử lý đã được xác nhận |
| Yêu cầu kết thúc vận chuyển có tổn thất | Kiểm tra điều kiện kết thúc riêng; lịch sử kiện mất và các hồ sơ còn mở vẫn hiển thị, không đổi thành giao đủ |

Điểm nghiệm thu quan trọng không chỉ là ứng dụng hiển thị một nhãn đúng. Bảng kê kho, danh sách tuyến, POD, số phải thu của người giao, báo cáo chăm sóc khách hàng và bảng đối soát phải cùng nhìn thấy một sự thật nghiệp vụ.

## 12. Sản phẩm mẫu: hồ sơ xử lý đầu-cuối cho VD-270

Bộ quy tắc dưới đây là đầu ra mẫu để BA cùng kho, điều phối giao nhận và đối soát kiểm tra thống nhất. Đầu vào là đủ bốn mã kiện, bảng phân bổ COD và các chấp thuận ở mục 2; không bổ sung giả định về thời hạn tìm kiếm hoặc mức bồi thường. Hồ sơ gồm bảng kết quả, quy tắc chuyển trạng thái và các tiêu chí nghiệm thu liên kết cùng mã vận đơn.

### 12.1. Bảng kết quả hoàn chỉnh

| Mốc | Phạm vi hàng và chứng từ | Kết quả vận đơn và sự cố | Nghĩa vụ thu, thực thu và bàn giao tiền |
|---|---|---|---|
| Phát hiện thiếu tại kho | Bảng kê kỳ vọng K1–K4; kiểm đếm có K1, K2, K4; mở SC-K3 | Kỳ vọng vẫn là 4; K3 đang tìm, không tự xác nhận mất | Giữ COD gốc 1.500.000 đồng và phiên bản phân bổ đã duyệt; chưa tạo khoản thực thu |
| Xuất LG-01 | Bàn giao thực nhận K1, K2, K4; lưu chấp thuận giao một phần | Ba kiện tiếp tục giao; K3 không thuộc tuyến | Tác vụ chỉ tính tiền theo tập được người nhận thực nhận, không mặc định thu cả vận đơn |
| Kết thúc LG-01 | POD xác nhận K1, K2; K4 chưa giao và có bàn giao trả về | Đã giao 2/4; K4 chờ giao lại; K3 đang tìm | Phải thu 750.000 đồng; thực thu 750.000 đồng theo dữ kiện; tiền bàn giao kiểm tra bằng bảng kê riêng |
| Kết thúc LG-02 | Bàn giao mới và POD cho riêng K4 | Đã giao 3/4; K3 còn hồ sơ tìm kiếm | Phải thu và thực thu thêm 500.000 đồng; không thu lại K1, K2 |
| Đủ căn cứ xác nhận mất | Quyết định được duyệt cho K3, liên kết SC-K3 và chuỗi bàn giao | Kết quả 3 kiện đã giao, 1 kiện mất; đóng vận chuyển chỉ khi đủ điều kiện riêng | Tổng thực thu 1.250.000 đồng; 250.000 đồng của K3 chưa thu do chưa giao, không tự thành thiếu quỹ; chưa thể kết luận tiền đã nộp nếu thiếu bảng kê |

### 12.2. Bộ quy tắc để triển khai và nghiệm thu

| Mã | Điều kiện | Xử lý bắt buộc | Bằng chứng đầu ra |
|---|---|---|---|
| QT-01 | Thiếu K3 khi chốt bàn giao kho | Giữ tập kỳ vọng, tạo SC-K3 và chỉ bàn giao ba mã thực có | Chênh lệch kiểm đếm, bảng kê nhận thực tế, người xác nhận |
| QT-02 | Đã đủ điều kiện giao một phần | Cho K1, K2, K4 đi tiếp; loại K3 khỏi phạm vi mang đi của LG-01 | Chấp thuận có phạm vi, phiên bản COD và danh sách tuyến |
| QT-03 | Người nhận chỉ nhận K1, K2 | POD chỉ bao phủ hai kiện; K4 có kết quả chưa giao và vết trả về | POD LG-01, khoản thu 750.000 đồng, bàn giao trả K4 |
| QT-04 | Cùng hành động LG-01 được gửi lại | Nhận diện cùng mã sự kiện; không nhân POD, kết quả hay khoản thu | Nhật ký tiếp nhận và liên kết cùng hành động gốc |
| QT-05 | Bản quét cũ đến sau POD | Bổ sung lịch sử theo thời điểm xảy ra, không hạ trạng thái đã giao | Hai thời điểm xảy ra/tiếp nhận và kết quả xử lý bản tin |
| QT-06 | Có lệch thu hoặc lệch nộp tiền | Đối chiếu riêng từng lớp, không dùng K3 để bù hoặc gán thiếu tiền | Hồ sơ lệch gắn khoản thu và bảng kê tương ứng |
| QT-07 | Tìm thấy K3 sau kết luận mất | Xác nhận có mặt hiện tại; giữ chặn giao/thu tự động đến khi có phương án được duyệt | Bằng chứng tìm thấy, quyết định phục hồi và phương án giao/hoàn |

**Ba quyết định thiết kế và lý do:**

1. **Tách tập kiện kỳ vọng khỏi tập mang đi và tập thực nhận.** Ba tập cùng tồn tại để giải thích chênh lệch; nếu sửa tổng xuống ba, hệ thống sẽ mất khả năng chứng minh K3 từng thuộc trách nhiệm vận chuyển.
2. **Tách vận chuyển, sự cố và tiền.** Việc giao K4 không tự đóng SC-K3; kết luận mất cũng không tự tạo khoản thiếu tiền của người giao. Cách tách này giữ đúng người xử lý và điều kiện đóng của từng hồ sơ.
3. **Giữ sự kiện và phiên bản thay vì ghi đè nhãn cuối.** Mã hành động ổn định giúp chống thu trùng khi mất mạng, còn hai thời điểm và quan hệ hiệu chỉnh giải thích được bản tin cũ hoặc POD sai mà không xóa chứng cứ.

**Tiêu chí nghiệm thu mẫu theo Given–When–Then:**

- **AC-01:** Cho trước LG-01 chỉ có K1, K2, K4 và phương án thu đã duyệt, khi người nhận nhận K1, K2, thì chỉ hai kiện có POD giao thành công và số phải thu là 750.000 đồng; K3 không bị gán kết quả giao thất bại.
- **AC-02:** Cho trước LG-01 đã ghi nhận hợp lệ, khi cùng mã hành động được đồng bộ lại, thì kết quả vẫn là hai kiện đã giao và một khoản thực thu 750.000 đồng, đồng thời giữ được dấu vết gửi lại để kiểm tra.
- **AC-03:** Cho trước K3 đã xác nhận mất và bên bán đã gửi bù, khi kho xác nhận tìm thấy K3 hiện tại, thì hệ thống lưu bằng chứng mới nhưng không tự giao hoặc thu 250.000 đồng; hồ sơ chờ quyết định xử lý liên kết với sự cố cũ.

**Nhánh ngoại lệ:** Nếu trước lúc xuất LG-01 chưa có phân bổ COD được phê duyệt, QT-02 chưa đủ điều kiện. Kho vẫn giữ đúng danh sách thực có và SC-K3, nhưng tác vụ giao/thu một phần phải chờ phương án hợp lệ hoặc đi qua quy trình ngoại lệ được ủy quyền; không lấy ba phần tư COD làm số thay thế. Nếu tìm thấy K3 sau khi đã gửi bù, áp dụng QT-07 và AC-03 thay vì mở lại một lần giao cũ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Gán cả VD-270 là mất khi thiếu K3 | Dùng trạng thái cấp vận đơn thay trạng thái kiện; che mất ba kiện đang tiếp tục giao | Gắn SC-K3 với K3; hiển thị vận đơn đang giao hoặc giao một phần kèm số kiện sự cố |
| Giảm tổng kỳ vọng từ 4 xuống 3 | Ép báo cáo khớp số đã giao; xóa dấu vết trách nhiệm với K3 | Giữ tập gốc bốn mã; lưu quyết định tách/thay thế có liên kết nếu phát sinh nghiệp vụ đó |
| Thu ba phần tư COD vì giao ba kiện | Đồng nhất số kiện với giá trị; thu sai khi mỗi kiện có giá trị khác nhau | Dùng phân bổ được duyệt: K1 + K2 + K4 = 1.250.000 đồng, không phải 1.125.000 đồng |
| Một mã xác thực vận đơn làm cả bốn kiện đã giao | POD không có phạm vi mã kiện; người nhận vô tình xác nhận hàng chưa nhận | Gắn nội dung xác nhận của LG-01 với K1, K2; giữ K4 chưa giao và K3 đang tìm |
| Ghi người giao thiếu tiền 250.000 đồng của K3 | Trộn hàng chưa giao với tiền đã thu; quy trách nhiệm tài chính sai | Tách phải thu theo lần giao, thực thu và tiền bàn giao; chỉ lập lệch khi đối chiếu cùng lớp có chênh lệch |
| Bỏ mọi bản quét thứ hai của K4 | Chống trùng chỉ theo mã kiện; làm mất bàn giao hợp lệ của LG-02 | So theo mã hành động và ngữ cảnh; gửi lại cùng hành động không nhân kết quả, nhận tuyến mới vẫn được ghi |
| Bản quét vào kho đến cuối làm K1 quay về kho | Xếp trạng thái theo lúc nhận bản tin; có thể tạo lệnh giao và thu lại hàng đã giao | So thời điểm xảy ra, quan hệ bàn giao và POD; bổ sung lịch sử hoặc đưa xung đột đi kiểm tra, không tự lùi trạng thái |
| Quy người quét K3 cuối cùng phải bồi thường | Coi một dấu vết là kết luận trách nhiệm; bỏ qua bàn giao, dữ liệu ngoại tuyến và thẩm quyền | Dựng chuỗi lưu giữ được xác nhận, ghi khoảng trống và chờ kết luận đúng thẩm quyền; không tự khấu trừ COD |

## Bài thực hành

Bốn ca dưới đây độc lập với nhau và với VD-270; mọi số tiền, mã và điều kiện chỉ là dữ liệu giả định của từng bài. Không cộng dồn kết quả giữa các bài.

### Bài 1. Lập kết quả giao một phần

**Đầu vào:** VD-410 gồm A1, A2, A3; COD lần lượt 120.000, 180.000 và 200.000 đồng, tổng 500.000 đồng. Phần hàng độc lập, bên bán và người nhận đã duyệt giao/thu theo kiện thực nhận. Kho phát hiện thiếu A2, mở hồ sơ tìm kiếm; LG-A chỉ mang A1, A3. Người nhận nhận A1 và trả 120.000 đồng; A3 chưa giao được, có bàn giao trả về kho để giao lại. Không có quyết định điều chỉnh COD hoặc xác nhận mất.

**Đầu ra:** Lập bảng trạng thái ba kiện, tổng hợp vận đơn và số phải thu/thực thu của LG-A. Nêu vì sao phần COD chưa thu không tự là thiếu tiền của người giao.

### Bài 2. Xử lý gửi lại và sự kiện cũ

**Đầu vào:** VD-520 có B1, B2, cho phép giao một phần; COD đã phân bổ B1 là 200.000 đồng, B2 là 300.000 đồng. B1 có POD hợp lệ và thực thu 200.000 đồng bằng hành động EV-P1 xảy ra lúc 10:00, đã được trung tâm ghi nhận. B2 được mở hồ sơ tìm kiếm lúc 09:30. Sau đó trung tâm nhận hai lần gửi lại EV-P1 vào 10:10 và 10:12, cùng một sự kiện EV-K2 ghi B2 vào kho lúc 08:00 nhưng đến 10:15. Không có bằng chứng B2 hiện diện sau 09:30.

**Đầu ra:** Chỉ rõ cách xử lý ba bản tin mới, số POD/khoản thu hợp lệ của B1 sau xử lý, trạng thái B2 và dữ liệu thời gian cần giữ. Không suy ra đã tìm thấy B2 từ bản quét cũ.

### Bài 3. Tách hai lớp lệch COD

**Đầu vào:** VD-630 có C1, C2, C3 với phân bổ COD lần lượt 240.000, 360.000 và 400.000 đồng. Phương án giao một phần đã duyệt. LG-C giao C1, C2, POD hợp lệ; C3 thiếu tại kho và chưa giao. Biên nhận chứng minh người giao thực thu 550.000 đồng; bảng kê xác nhận bàn giao tiền từ người giao cho quỹ là 500.000 đồng. Không có trả trước, miễn giảm, phí bù trừ hoặc điều chỉnh khác.

**Đầu ra:** Tính số phải thu LG-C, lệch phải thu–thực thu và lệch thực thu–bàn giao; phân loại 400.000 đồng của C3. Nêu chứng từ cần gắn với từng hồ sơ lệch và lý do không sửa biên nhận để cân quỹ.

### Bài 4. Thiết kế luồng tìm thấy sau xác nhận mất

**Đầu vào:** VD-740 có D1, D2, D3 với COD 100.000, 200.000, 300.000 đồng. LG-D đã giao D1, D2, thu và bàn giao đủ 300.000 đồng theo phương án một phần đã duyệt. D3 được xác nhận mất, hồ sơ bồi thường đã có quyết định phê duyệt nhưng dữ kiện không cho biết đã chi hay chưa; bên bán đã gửi bù. Kho nay xác nhận có mặt D3 bằng kiểm đếm hiện tại. Thiết bị ngoại tuyến còn giữ phương án cũ v1 cho phép thu 300.000 đồng khi giao D3; trung tâm chưa phê duyệt phương án xử lý sau tìm thấy.

**Đầu ra:** Viết bảng quyết định tối thiểu ba tình huống: vừa tìm thấy, yêu cầu giao/thu bằng v1 khi đồng bộ, và được duyệt phương án mới. Tách tác động lên vận chuyển, sự cố, tài chính. Viết ba tiêu chí Given–When–Then cho các tình huống đó; không tự giả định đã chi bồi thường hoặc được thu thêm.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

**Bài 1.** A1 đã giao, liên kết POD và khoản thu LG-A; A2 đang tìm, mốc thiếu tại kho; A3 chưa giao được, đã bàn giao trả kho và chờ giao lại. Vận đơn giữ ba kiện kỳ vọng, một đã giao, một còn xử lý giao và một sự cố. LG-A phải thu và thực thu 120.000 đồng. Còn 380.000 đồng gắn với A2, A3 chưa giao, không phải tiền mặt đã thu nhưng chưa nộp; muốn kết luận lệch nộp phải có bảng kê bàn giao tiền.

**Bài 2.** Hai bản EV-P1 gửi lại liên kết hành động gốc, không tạo POD hoặc khoản thu mới; B1 vẫn một kết quả giao, một POD và một khoản thu 200.000 đồng. EV-K2 bổ sung dấu vết lịch sử lúc 08:00; B2 vẫn đang tìm vì thiếu bằng chứng hiện tại. Giữ thời điểm xảy ra và tiếp nhận của từng bản tin cùng mã sự kiện, nguồn và kết quả xử lý. Nếu bỏ thời điểm xảy ra, bản tin đến lúc 10:15 có thể bị hiểu sai thành xác nhận vừa tìm thấy hàng.

**Bài 3.** Phải thu LG-C = 240.000 + 360.000 = 600.000 đồng. Lệch thu = 600.000 − 550.000 = 50.000 đồng, đối chiếu POD C1/C2, phân bổ đã duyệt và biên nhận. Lệch bàn giao = 550.000 − 500.000 = 50.000 đồng, đối chiếu biên nhận và bảng kê nộp quỹ. Hai khoản lệch thuộc hai lớp khác nhau, không được coi là cùng một khoản rồi bỏ một lớp. 400.000 đồng của C3 là phần chưa thu do chưa giao. Không sửa thực thu xuống 500.000 đồng: làm vậy xóa bằng chứng 50.000 đồng người giao đã giữ nhưng chưa bàn giao, đồng thời làm sai số người nhận thực trả.

**Bài 4.** Một bảng quyết định đạt yêu cầu có thể như sau:

| Tình huống | Vận chuyển | Hồ sơ sự cố | Tài chính |
|---|---|---|---|
| Xác nhận hiện có D3 | Ghi vị trí và tình trạng hiện tại; chặn tự giao tiếp | Lưu sự kiện tìm thấy và đề nghị phục hồi, không xóa quyết định mất cũ | Xác minh đã chi bồi thường hay chưa và tình trạng gửi bù; không tự hoàn hoặc thu 300.000 đồng |
| Yêu cầu dùng v1 khi đồng bộ | Không duyệt tự động tác vụ mới chỉ dựa v1 đã lỗi ngữ cảnh | Gắn xung đột với hồ sơ tìm thấy | Không tạo nghĩa vụ thu mới; nếu dữ liệu cho thấy đã giao/thu thực tế thì giữ bằng chứng và mở ngoại lệ, không xóa dữ liệu |
| Phương án mới được người có thẩm quyền duyệt | Thực hiện giao mới, hoàn hoặc lưu giữ đúng phương án; không đưa D3 vào LG-D cũ | Cập nhật phục hồi và điều kiện đóng tương ứng | Chỉ áp dụng nghĩa vụ thu hoặc điều chỉnh có hiệu lực; LG-D vẫn ghi nhận đủ 300.000 đồng đã thu/bàn giao |

- **AC-1:** Cho trước D3 đã xác nhận mất và đã gửi bù, khi kho kiểm đếm tìm thấy, thì lưu bằng chứng hiện tại, giữ lịch sử mất và chờ phương án, không tự sinh lệnh giao.
- **AC-2:** Cho trước chỉ có v1 trên thiết bị và chưa duyệt phương án sau tìm thấy, khi yêu cầu giao/thu D3 đến trung tâm, thì tạo xung đột cần xử lý thay vì tự phê duyệt thu 300.000 đồng; bằng chứng vật lý đã xảy ra, nếu có, vẫn phải được giữ.
- **AC-3:** Cho trước phương án mới có thẩm quyền, phạm vi và hiệu lực rõ ràng, khi thực hiện phương án, thì chỉ chuyển trạng thái và tiền theo quyết định đó, có liên kết hồ sơ cũ và không thu lại D1, D2. Cần tra chứng từ bồi thường trước mọi điều chỉnh vì đề chưa cho biết đã chi hay chưa.

</details>

## Câu hỏi tự kiểm tra

Dùng riêng các dữ kiện của `VD-270` ở trên:

1. Sau `LG-01`, hãy ghi trạng thái từng kiện và thông tin tối thiểu cần hiển thị ở cấp vận đơn.
2. Sau khi `LG-02` hoàn tất, hệ thống báo “còn thiếu COD 250.000 đồng của nhân viên giao nhận”. Thông báo này sai ở đâu? Cần kiểm tra thêm những gì trước khi kết luận thiếu tiền?
3. Khi mạng phục hồi, máy quét kho gửi lên sự kiện K3 vào kho có thời điểm xảy ra trước lúc phát hiện thiếu. Có thể đóng hồ sơ tìm kiếm không?
4. Nếu chưa có bảng phân bổ COD theo nội dung từng kiện, có thể thu ba phần tư tổng COD khi giao ba kiện không?
5. Nếu K3 được tìm thấy sau khi đã xác nhận mất, cần quyết định những gì trước khi lập lần giao mới?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–5</summary>

1. `K1`, `K2` đã giao với POD của `LG-01`; `K4` chưa giao được và có vết trả về/giữ chờ giao lại; `K3` đang tìm. Vận đơn thể hiện hai trong bốn kiện đã giao, một kiện còn xử lý giao, một kiện sự cố. COD phải thu của `LG-01` là 750.000 đồng.
2. 250.000 đồng là phần COD gắn với hàng chưa được giao, không tự là tiền mặt thiếu. Phải đối chiếu tập kiện thực nhận, phương án thu được duyệt, biên nhận thực thu, các lần bàn giao tiền và điều chỉnh có hiệu lực. Nếu cả hai lần giao thu và bàn giao đủ 1.250.000 đồng, không có căn cứ từ riêng việc mất K3 để ghi thiếu quỹ 250.000 đồng.
3. Không. Sự kiện chứng minh một dấu vết quá khứ; cần xác nhận K3 đang hiện hữu, đúng mã và tình trạng, sau đó xử lý cập nhật hồ sơ theo thẩm quyền.
4. Không. Ba kiện không bảo đảm bằng ba phần tư giá trị hàng hoặc nghĩa vụ thanh toán. Cần phương án phân bổ và chấp thuận trước khi giao/thu một phần.
5. Kiểm tra hàng thực tế, nhu cầu người nhận, tình trạng gửi bù/hoàn tiền/bồi thường, quyền giao tiếp hay hoàn và nghĩa vụ thu còn hiệu lực. Quyết định mới phải liên kết hồ sơ cũ để ngăn giao bù hoặc thu tiền hai lần.

</details>

## Checklist nghiệm thu

- [ ] Giữ nguyên tập bốn kiện kỳ vọng của VD-270 và truy được nội dung hàng, phân bổ COD từng kiện.
- [ ] Chấp thuận giao một phần xác định rõ phạm vi hàng, người phê duyệt và phương án thu có hiệu lực.
- [ ] Bảng kê xuất LG-01 chỉ xác nhận thực nhận K1, K2, K4; K3 có bản ghi chênh lệch riêng.
- [ ] POD LG-01 chỉ ghi K1, K2; mã xác thực chung vận đơn không làm K3 hoặc K4 thành đã giao.
- [ ] K4 có vết trả về và bàn giao mới trước LG-02; không bị loại nhầm là quét trùng.
- [ ] Kết thúc LG-02 hiển thị ba kiện đã giao, K3 còn sự cố; không ghi vận đơn đã giao đủ.
- [ ] Số phải thu/thực thu của hai lần giao là 750.000 và 500.000 đồng; phần 250.000 đồng K3 chưa giao không bị gán thiếu quỹ.
- [ ] Lệch phải thu–thực thu và lệch thực thu–bàn giao được mở riêng, có chứng từ đối chiếu đúng lớp.
- [ ] Gửi lại cùng mã hành động không nhân POD hoặc khoản thu; bản quét cũ không hạ trạng thái đã giao hoặc tự kết luận tìm thấy.
- [ ] Ca ngoại tuyến giữ tập kiện, phiên bản thu, POD, tiền thực thu và hai thời điểm; xung đột đồng bộ được lưu để xử lý.
- [ ] Tìm thấy K3 sau gửi bù hoặc bồi thường không tự mở giao/thu; có quyết định phục hồi và kiểm tra nghĩa vụ còn hiệu lực.
- [ ] Điều kiện đóng vận chuyển, sự cố và tài chính được kiểm tra riêng; nhật ký gốc, hiệu chỉnh và quyền truy cập bằng chứng được giữ theo quy định áp dụng.

## Kết luận

Xử lý mất một kiện trong vận đơn nhiều kiện là quản lý đồng thời phần hàng đang đi tiếp và phần ngoại lệ đang điều tra. Tập kiện kỳ vọng phải được giữ nguyên, từng lần bàn giao phải rõ mã kiện thực có, từng POD chỉ xác nhận hàng thực nhận, và COD chỉ phát sinh theo phương án thu có căn cứ. Khi các trục giao nhận, sự cố và tài chính được tách đúng nhưng vẫn truy vết được với nhau, hoạt động giao hàng có thể tiếp tục mà không che mất trách nhiệm hoặc làm lệch tiền thu hộ.

## Tài liệu tham khảo

Các nguồn sau hỗ trợ thiết kế định danh, sự kiện và truy vết; không thay thế hợp đồng giao một phần, phương án COD hoặc chính sách bồi thường của doanh nghiệp. Với nguồn dẫn về trang tiêu chuẩn hoặc trang chủ chính thức, tra đúng tên tài liệu nêu dưới đây để chọn phiên bản áp dụng.

1. [GS1 — EPCIS and Core Business Vocabulary (CBV)](https://www.gs1.org/standards/epcis). Tra mô hình sự kiện chia sẻ khả năng quan sát hàng hóa để xác định đối tượng, thời điểm, địa điểm và ngữ cảnh của quét nhận, bàn giao, giao hàng; hỗ trợ phân tích bản tin đến trễ.
2. [GS1 — General Specifications](https://www.gs1.org/standards). Tra tài liệu General Specifications, nội dung SSCC và định danh đơn vị logistics để phân biệt mã kiện với mã vận đơn, đồng thời giữ dấu vết từng kiện qua các lần bàn giao.
3. [GS1 — Global Traceability Standard](https://www.gs1.org/). Tra tài liệu Global Traceability Standard về sự kiện theo dõi trọng yếu và dữ liệu truy vết để xây dựng chuỗi lưu giữ, khoanh vùng thiếu kiện và xác định bằng chứng cần đối chiếu trước khi kết luận mất.
