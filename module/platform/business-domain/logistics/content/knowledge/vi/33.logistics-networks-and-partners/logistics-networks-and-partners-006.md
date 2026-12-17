# Xử lý đơn do nhà cung cấp xuất thẳng thay cho kho của người bán

> **Trọng tâm bài học:** Phân tích luồng nhà cung cấp xuất hàng trực tiếp cho khách để người bán vẫn kiểm soát được lượng hàng, trách nhiệm bàn giao và COD của từng phần đơn. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái theo bằng chứng đúng đối tượng và đúng thẩm quyền; không coi tạo vận đơn là đã xuất hàng, giao một kiện là giao đủ đơn hay đã thu hộ là đã nhận tiền.

## Mục tiêu học tập

- Phân biệt đơn hàng, yêu cầu thực hiện, kiện hàng, vận đơn và lần giao trong đơn xuất thẳng từ nhiều nhà cung cấp.
- Thiết kế quy tắc xác nhận lượng giữ, đóng gói, bàn giao và nhận hoàn với trách nhiệm, thời hạn và bằng chứng cụ thể.
- Xác định trạng thái từng phần đơn từ nhật ký quét mã, kể cả quét trùng, sự kiện đến sai thứ tự và cập nhật ngoại tuyến.
- Tính COD dự kiến, thực thu và chênh lệch đối soát theo đúng bên có nghĩa vụ chuyển tiền.
- Viết tiêu chí nghiệm thu kiểm chứng được cho giao một phần, hủy khi đang xử lý và nhận hoàn chưa kiểm tra chất lượng.

## 1. Bản chất của luồng xuất thẳng

Trong mô hình này, người bán tiếp nhận đơn của khách nhưng hàng không đi qua kho của người bán. Nhà cung cấp giữ hàng, chuẩn bị hàng và bàn giao trực tiếp cho đơn vị vận chuyển để giao đến khách. Người bán vẫn cần biết phần nào của đơn đã được nhà cung cấp nhận xử lý, đã xuất, đã giao, bị hoàn và đã đối soát tiền. Việc không chạm tay vào hàng không làm mất trách nhiệm theo dõi cam kết với khách.

Luồng hàng và các mốc kiểm soát thường gặp:

```mermaid
flowchart TD
    A["Người bán phân công dòng đơn và lượng"] --> B["Nhà cung cấp xác nhận giữ hàng và hạn"]
    B --> C["Đóng kiện và lập danh sách nội dung"]
    C --> D["Bàn giao thực nhận cho đơn vị vận chuyển"]
    D --> E["Trung chuyển và ra giao"]
    E --> F{"Kết quả lần giao"}
    F -->|"Thành công có bằng chứng"| G["Ghi lượng khách giữ và COD thực thu"]
    F -->|"Không thành công"| H{"Phương án được duyệt"}
    H -->|"Giao lại"| E
    H -->|"Hoàn"| I["Điểm nhận hoàn đã thỏa thuận kiểm đếm"]
    I --> J["Kiểm tra chất lượng trước khi bán lại"]
    G --> K["Đối soát đúng bên phải chuyển COD"]
    J --> L["Tổng hợp kết quả hàng và ngoại lệ"]
    K --> L
```

Sơ đồ không có bước nhập kho người bán. Nhánh nhận hoàn và nhánh đối soát tiền có điều kiện đóng riêng; hoàn tất một nhánh không tự đóng nhánh còn lại.

Luồng thông tin chạy song song:

```text
Đơn khách của người bán
  → yêu cầu nhà cung cấp thực hiện
  → xác nhận hàng và thời hạn sẵn sàng
  → thông tin kiện, vận đơn và lần bàn giao
  → sự kiện vận chuyển, lần giao và bằng chứng giao
  → kết quả từng phần của đơn
  → thu hộ, chuyển tiền, xử lý chênh lệch
```

Không phải mọi luồng xuất thẳng đều có cùng cách tổ chức. Có trường hợp người bán đặt vận chuyển, có trường hợp nhà cung cấp đặt vận chuyển theo hợp đồng riêng. Có trường hợp nhiều nhà cung cấp cùng thực hiện một đơn. Bài học tập trung vào cách phân tích những khác biệt này thành quy tắc vận hành và tiêu chí nghiệm thu, không giả định rằng chỉ cần gửi địa chỉ khách cho nhà cung cấp là hoàn tất việc xử lý đơn.

**Ranh giới:** các ví dụ dùng hàng tiêu dùng thông thường, không nguy hại. Việc chia sẻ địa chỉ, số liên hệ và theo dõi giao hàng phải phục vụ đơn được phép xử lý, minh bạch với các bên liên quan và giới hạn theo vai trò. Các mốc thời gian, phí và điều kiện dưới đây là giả định học tập, không phải quy định chung của thị trường.

## 2. Phân biệt bốn đối tượng dễ bị gộp nhầm

| Đối tượng | Ý nghĩa trong luồng xuất thẳng | Không được suy diễn |
|---|---|---|
| Đơn hàng | Cam kết mua bán với khách, gồm các dòng hàng, số lượng, giá trị và điều kiện giao nhận | Một dòng được giao không có nghĩa cả đơn đã giao |
| Kiện hàng | Đơn vị vật lý được đóng gói, có mã nhận diện và nội dung xác định | Một kiện không nhất thiết chứa toàn bộ đơn; đóng gói xong chưa có nghĩa đã bàn giao |
| Vận đơn | Hồ sơ dịch vụ vận chuyển của một chặng theo quy ước với đơn vị vận chuyển | Một vận đơn không luôn tương ứng đúng một kiện; vận đơn tạo trước không chứng minh đã lấy hàng |
| Lần giao | Một lần thực hiện giao đến người nhận theo vận đơn/kiện, có thời điểm và kết quả riêng | Lần đầu thất bại không đồng nghĩa hủy đơn; quét lại dữ liệu không tạo thêm lần giao |

Ngoài bốn đối tượng trên, cần có **yêu cầu thực hiện cho nhà cung cấp** để biết ai chịu trách nhiệm với dòng hàng và số lượng nào. Đây không phải bản sao độc lập của đơn khách có thể tự thay đổi tùy ý. Mọi thay đổi phải quay về quan hệ với dòng đơn gốc.

Ví dụ: đơn `DH-108` gồm hàng từ hai nhà cung cấp. Nhà cung cấp A đóng hai kiện, nhà cung cấp B đóng một kiện. Nếu mỗi kiện dùng một vận đơn thì đơn có ba kiện, ba vận đơn; một kiện giao lại hai lần làm tổng số lần giao lớn hơn ba. Với đối tác cho phép nhiều kiện trên một vận đơn, vẫn phải giữ mã từng kiện và kết quả từng kiện, không chỉ giữ kết quả ở đầu vận đơn.

### Quan hệ cần truy ngược được

```text
Dòng đơn + số lượng
  ↔ phần phân công cho nhà cung cấp
  ↔ dòng đóng gói trong kiện
  ↔ vận đơn/chặng vận chuyển
  ↔ lần giao và bằng chứng
  ↔ khoản phải thu hộ, đã thu và đã chuyển
```

Nếu vận đơn được thay thế, phải lưu quan hệ vận đơn cũ và mới cùng lý do. Nếu một kiện bị tách, phải ghi quan hệ kiện cha và các kiện con, thời điểm đóng quan hệ cũ và nơi đang giữ hàng. Không tạo vận đơn mới rồi để cả hai vận đơn cùng được hiểu là đang giao cùng một lượng hàng và cùng một khoản COD.

## 3. Chốt thiết kế mạng lưới trước khi viết luồng xử lý

### 3.1. Ai quyết định điều gì?

Câu hỏi quan trọng không chỉ là “nhà cung cấp có giao thẳng được không”, mà là “bên nào có quyền chấp nhận, thay đổi và xác nhận từng sự kiện”. Một bảng phân công tối thiểu nên làm rõ:

| Quyết định hoặc sự kiện | Bên có quyền quyết định/xác nhận theo ví dụ | Bằng chứng cần giữ |
|---|---|---|
| Hứa ngày giao với khách | Người bán, dựa trên năng lực nhà cung cấp và tuyến vận chuyển | Phiên bản cam kết, điều kiện, thời điểm thông báo |
| Giữ hàng để thực hiện | Nhà cung cấp | Mã xác nhận, lượng giữ, hạn giữ, thời điểm hết hiệu lực |
| Đổi mẫu, đổi nhà cung cấp hoặc tách thêm chuyến | Người bán theo phạm vi được khách chấp thuận | Nội dung thay đổi, người duyệt, phần đơn bị ảnh hưởng |
| Đóng gói và khai báo nội dung kiện | Nhà cung cấp | Danh sách hàng theo kiện, người đóng, thời điểm sẵn sàng |
| Xác nhận nhận hàng vật lý | Bên giao và bên vận chuyển | Bảng kê bàn giao, mã kiện, số lượng thực nhận, ngoại lệ |
| Xác nhận giao và tiền thực thu | Đơn vị vận chuyển, qua bằng chứng được thỏa thuận | Kết quả từng kiện, lần giao, bằng chứng giao, ghi nhận thu tiền |
| Chấp nhận hoàn và quyết định hàng có thể bán lại | Điểm nhận hoàn và bên có thẩm quyền xử lý hàng | Biên bản nhận, kiểm đếm, tình trạng, quyết định xử lý |
| Đóng chênh lệch COD | Người bán và đối tác có nghĩa vụ thanh toán | Đối soát, chứng từ chuyển tiền, khoản điều chỉnh được duyệt |

Nhà cung cấp thông báo “đã giao cho khách” không đủ để người bán tự động kết thúc đơn nếu thỏa thuận yêu cầu bằng chứng từ đơn vị vận chuyển. Ngược lại, một sự kiện từ đơn vị vận chuyển không được tự ý thay đổi chủng loại hàng của đơn khách.

### 3.2. Hợp đồng vận chuyển và đường đi của COD

Có hai cấu hình cần phân biệt rõ:

- **Người bán là bên thuê vận chuyển:** nhà cung cấp là điểm lấy hàng; đơn vị vận chuyển đối soát COD với người bán theo quan hệ đã lập.
- **Nhà cung cấp là bên thuê vận chuyển:** đơn vị vận chuyển có thể chuyển COD cho nhà cung cấp. Khi đó người bán cần theo dõi nghĩa vụ nhà cung cấp chuyển lại tiền, không được ghi nhận “đã nhận tiền” chỉ vì đơn vị vận chuyển đã trả cho nhà cung cấp.

Bài toán phân tích phải ghi rõ bên thu từ khách, bên nhận chuyển tiền đầu tiên, bên cuối cùng được hưởng tiền, lịch chuyển và cách bù trừ. Không gộp tiền hàng người bán phải trả cho nhà cung cấp, phí vận chuyển và COD vào một số dư mơ hồ. Có thể bù trừ khi được thỏa thuận, nhưng sổ theo dõi vẫn cần thể hiện từng thành phần.

### 3.3. Điểm hoàn phải được xác định trước

Địa chỉ xuất hàng không mặc nhiên là địa chỉ nhận hoàn. Một số nhà cung cấp chỉ nhận hoàn tại một kho khác hoặc cần mã chấp thuận trước. Trước khi cho phép xuất thẳng, cần xác định:

- Điểm nhận hoàn theo nhà cung cấp, nhóm hàng và tuyến.
- Người nhận, khung giờ nhận và cách xác nhận số kiện, nội dung kiện.
- Bên chịu chi phí và xử lý tranh chấp khi hàng sai, thiếu, hư hỏng hoặc khách không nhận.
- Cách xử lý nếu nhà cung cấp ngừng hợp tác trong khi hàng đang giao.
- Điều kiện nhận lại hàng vào tồn khả dụng sau kiểm tra.

Không để nhân viên giao hàng tự chọn điểm trả hàng trong lúc kiện đang nằm ở tuyến cuối.

## 4. Đi từ đơn khách đến kế hoạch thực hiện khả thi

### 4.1. Không dùng số tồn hiển thị làm cam kết giữ hàng

Số lượng nhà cung cấp báo có thể đã cũ hoặc cùng lúc được bán ở kênh khác. Phải phân biệt:

1. **Tồn được thông báo:** số lượng tham khảo tại một thời điểm.
2. **Lượng có thể nhận thực hiện:** lượng nhà cung cấp xác nhận cho yêu cầu cụ thể.
3. **Lượng đã giữ:** lượng được gắn với đơn và hạn hiệu lực.
4. **Lượng đã xuất thực tế:** lượng đã qua bàn giao vật lý có bằng chứng.

Nếu nhà cung cấp chỉ nhận được một phần, người bán phải chọn trong các phương án được phép: tách thực hiện, chuyển phần thiếu sang nhà cung cấp khác, chờ bổ sung hoặc hủy phần thiếu. Không tự tăng giá, đổi hàng hay làm phát sinh thêm phí giao cho khách mà không theo thỏa thuận.

### 4.2. Nội dung yêu cầu thực hiện

Một yêu cầu hữu ích cần có mã riêng và phiên bản, kèm:

- Mã đơn, mã dòng đơn, mã hàng của người bán và mã hàng tương ứng của nhà cung cấp.
- Quy cách, đơn vị tính và số lượng; ví dụ “ba chiếc” khác “ba bộ, mỗi bộ hai chiếc”.
- Điểm xuất, hạn phản hồi, hạn sẵn sàng và hạn bàn giao dự kiến.
- Có được tách kiện, giao từng phần, đổi điểm lấy, đổi hàng hay không.
- Thông tin người nhận cần thiết cho giao hàng; không chia sẻ toàn bộ lịch sử mua hàng.
- Bên tạo vận đơn, cách lấy nhãn và cách xử lý nhãn bị hủy.
- Điều kiện thanh toán, khoản COD dự kiến và quy tắc phân bổ khi tách kiện.
- Điểm nhận hoàn, liên hệ xử lý ngoại lệ và yêu cầu chứng từ.

Một lần gửi lại cùng phiên bản do lỗi kết nối phải trả về kết quả xử lý đã có, không tạo thêm yêu cầu khiến nhà cung cấp xuất hàng hai lần. Phiên bản thay đổi phải nêu rõ phần tăng, giảm hoặc thay thế. Quy tắc này phục vụ việc tránh xuất trùng hàng, không chỉ phục vụ trao đổi dữ liệu.

### 4.3. Các mốc thời gian cần tách

| Mốc | Ý nghĩa vận hành | Hậu quả khi trễ |
|---|---|---|
| Hạn phản hồi | Nhà cung cấp phải nhận hoặc từ chối yêu cầu | Cần nhắc, chuyển xử lý hoặc xét phân công lại |
| Hạn giữ hàng | Cam kết giữ lượng hàng còn hiệu lực đến khi nào | Không được tiếp tục hứa xuất nếu chưa gia hạn |
| Hạn sẵn sàng | Kiện đã có thể được đến lấy | Trễ có thể lỡ lượt lấy hàng dù vẫn còn trước hạn giao |
| Hạn bàn giao | Đơn vị vận chuyển phải thực nhận hàng trước mốc này | Cần xác định lỗi do chưa sẵn sàng hay do chưa đến lấy |
| Cam kết giao khách | Khoảng giao được thông báo cho khách | Đánh giá lại khi tách chuyến, đổi tuyến hoặc lỡ chuyến |

Ví dụ, nhà cung cấp xác nhận lúc 09:00 rằng hàng sẵn sàng trước 14:00, còn chuyến lấy cuối là 14:30. Nếu đến 14:20 mới đóng xong, không nên chỉ ghi “đúng ngày xuất”. Khoảng đệm để kiểm đếm và bàn giao đã bị thu hẹp, có nguy cơ không kịp chuyến. Các mốc phải thống nhất ngày làm việc, múi giờ và cách xử lý ngày nghỉ với đối tác.

## 5. Đóng gói và bàn giao: nơi bắt đầu trách nhiệm vận chuyển

### 5.1. Kiểm soát trước khi bàn giao

Với mỗi kiện, cần có nội dung thực tế chốt được theo dòng hàng và số lượng. Nhãn phải thể hiện đúng mã kiện, mã vận đơn liên quan và thông tin giao cần thiết. Chứng từ gửi kèm phải đúng vai trò từng bên theo thỏa thuận; không để người vận hành tự chọn chứng từ hoặc tự đổi người bán trên giấy tờ.

Các kiểm tra nên thực hiện trước khi khóa kiện:

- Hàng trong kiện đúng mã, quy cách, số lượng của phần được phân công.
- Số kiện khai báo khớp số kiện đã sẵn sàng; mã kiện không bị tái sử dụng.
- Mỗi nhãn đang hiệu lực chỉ gắn đúng đơn vị vật lý; nhãn cũ đã bị hủy phải được loại khỏi luồng thao tác.
- COD trên kiện/vận đơn khớp phiên bản được duyệt sau cùng.
- Các kiện cùng đơn có cách nhận biết cần thiết nhưng không mặc định phải giao cùng lúc.
- Nếu có niêm phong, phải thống nhất thế nào là niêm phong hợp lệ và ghi nhận khác biệt ra sao.

Không yêu cầu chụp toàn bộ thông tin nhạy cảm khi chỉ cần ảnh mã kiện và tình trạng đóng gói để chứng minh bàn giao.

### 5.2. Tạo nhãn, đóng gói, bàn giao là ba mốc khác nhau

```text
Đã tạo vận đơn
  ≠ đã có kiện sẵn sàng
  ≠ đơn vị vận chuyển đã nhận kiện
```

Một bảng kê in ra trước giờ lấy hàng mới là kế hoạch. Bằng chứng bàn giao cần phản ánh số thực nhận và ngoại lệ. Nếu bảng kê có ba kiện nhưng tài xế chỉ nhận hai, kiện còn lại vẫn thuộc điểm xuất. Không chuyển cả ba sang “đang vận chuyển” chỉ vì bảng kê đã được ký ở đầu trang mà thiếu chi tiết chênh lệch.

Nếu hàng đã được lấy nhưng thiếu quét tại cửa kho, không buộc nghiệp vụ giả định hàng vẫn nằm tại nhà cung cấp mãi mãi. Cần mở ngoại lệ xác minh bằng bảng kê được hai bên chấp nhận, danh sách nhận tại điểm tiếp theo và thông tin liên quan. Người có thẩm quyền có thể bổ sung sự kiện xác nhận có dấu vết nguồn chứng cứ; không tạo một bản quét giả hoặc sửa thời điểm gốc để làm đẹp thời gian xử lý.

### 5.3. Ghi nhận trách nhiệm theo lần bàn giao

Mỗi lần giao nhận vật lý nên truy được: bên giao, bên nhận, địa điểm, thời điểm thực tế, thời điểm ghi nhận, danh sách kiện, tình trạng, chênh lệch và bằng chứng. Nhà cung cấp chịu trách nhiệm chuẩn bị đúng hàng; đơn vị vận chuyển chịu trách nhiệm từ mốc nhận theo thỏa thuận. Tuy nhiên, quét nhận kiện không tự chứng minh nội dung bên trong đúng. Khi phát sinh thiếu hàng, phải phân biệt thiếu kiện với thiếu đơn vị hàng bên trong kiện để truy đúng bằng chứng và trách nhiệm.

## 6. Mô hình trạng thái không che mất các phần chưa hoàn tất

### 6.1. Theo dõi riêng bốn lớp

| Lớp | Trạng thái minh họa | Ý nghĩa cần bảo toàn |
|---|---|---|
| Yêu cầu nhà cung cấp | Chờ phản hồi, nhận toàn bộ, nhận một phần, từ chối, đang chuẩn bị, đã bàn giao, đã hủy phần chưa xuất | Biết lượng nào đã được cam kết và còn quyền hủy ở đâu |
| Kiện/chặng vận chuyển | Chờ lấy, đã nhận, đang vận chuyển, đang giao, giao thành công, giao không thành công, đang hoàn, đã nhận hoàn, ngoại lệ | Biết vị trí trách nhiệm và kết quả vật lý |
| Kết quả dòng đơn | Chưa giao, giao một phần, giao đủ, phần còn lại chờ xử lý, kết thúc có phần không giao | Không đánh dấu đủ khi vẫn thiếu lượng khách cần nhận |
| Thu hộ/đối soát | Chưa đến hạn thu, cần thu, đã thu, chờ chuyển, đã chuyển đủ, có chênh lệch | Không biến “đã giao” thành “đã nhận tiền vào tài khoản” |

Tên trạng thái có thể khác trong từng hệ thống, nhưng ý nghĩa không được gộp. “Đã hoàn” có thể chỉ mới là hàng về điểm tập kết của đơn vị vận chuyển; nếu người bán cần biết nhà cung cấp đã nhận lại, phải có mốc riêng.

### 6.2. Giao một phần có hai cấp độ

- **Một phần của đơn:** một số kiện đã giao, một số kiện chưa giao hoặc phải hoàn. Đây là tình huống tự nhiên của đơn do nhiều điểm xuất thực hiện.
- **Một phần bên trong một kiện:** khách chỉ nhận một số đơn vị hàng sau khi mở kiện. Chỉ hỗ trợ nếu mô hình dịch vụ cho phép và có cách ghi nội dung nhận, nội dung trả, COD điều chỉnh và bằng chứng phù hợp.

Không dùng cùng một cờ “cho phép giao một phần” cho cả hai nếu thỏa thuận vận hành khác nhau. Khi không hỗ trợ nhận một phần trong kiện, nhân viên giao không được tự thu tiền cho vài món rồi đánh dấu cả kiện giao thành công.

Nếu có hỗ trợ, tổng lượng hàng khách giữ, lượng đang tiếp tục giao/hoàn và lượng xác nhận mất/hỏng phải giải thích được lượng đã bàn giao. Phần trả lại cần mã theo dõi và chứng cứ kiểm đếm, không chỉ một ghi chú “khách nhận thiếu”. Tiền cần thu sau điều chỉnh phải được duyệt theo quy tắc trước khi đóng kết quả giao; ảnh chụp không thay thế việc xác nhận lượng và khoản tiền có cấu trúc.

### 6.3. Quy tắc tổng hợp trạng thái đơn

Một quy tắc minh họa, áp dụng theo lượng chứ không chỉ số vận đơn:

- Chưa có lượng nào giao: đơn chưa giao, dù tất cả vận đơn đã được tạo.
- Có lượng đã giao và vẫn còn lượng chờ thực hiện/giao: đơn đang thực hiện một phần.
- Toàn bộ lượng cần giao đã được giao theo thay đổi được chấp thuận: hoàn tất giao hàng.
- Có phần đã giao, phần còn lại đã có kết quả không giao và được xử lý dứt điểm: kết thúc thực hiện có phần không giao. Phải giữ lý do và kết quả từng dòng.
- Đối soát tiền chưa xong: giữ tình trạng tài chính chưa hoàn tất, ngay cả khi luồng hàng đã đóng.

Không giảm số lượng đặt gốc để làm tỷ lệ giao đủ thành 100% sau khi khách từ chối một phần. Giữ cả số lượng gốc và thay đổi được chấp thuận để báo cáo phân biệt “giao đủ cam kết mới” với “đáp ứng toàn bộ đơn ban đầu”.

## 7. Nhật ký quét mã, cập nhật trễ và mất kết nối

### 7.1. Dữ liệu sự kiện tối thiểu

| Trường | Mục đích |
|---|---|
| Mã sự kiện ở nguồn và tên nguồn | Nhận diện một sự kiện, kiểm soát việc gửi lại |
| Mã kiện, vận đơn và chặng | Gắn với đúng hàng; tránh cập nhật vận đơn đã bị thay thế |
| Loại sự kiện và kết quả | Phân biệt nhận hàng, trung chuyển, lần giao, thu tiền, nhận hoàn |
| Thời điểm xảy ra | Xác định diễn biến nghiệp vụ thực tế |
| Thời điểm hệ thống nhận | Biết độ trễ, thời điểm có thể phản ứng và đối chiếu mất kết nối |
| Điểm thao tác, vai trò ghi nhận | Xác định bên đang nắm hàng hoặc thực hiện lần giao |
| Mã lần giao, nếu liên quan | Không nhân số lần giao do gửi lại sự kiện |
| Số lượng và khoản tiền, nếu liên quan | Tính kết quả từng phần, không mặc định bằng toàn bộ vận đơn |
| Tham chiếu bằng chứng, lý do điều chỉnh | Kiểm tra giao nhận và giải thích sửa kết quả |

Bằng chứng giao hàng cần đáp ứng chuẩn đã thỏa thuận, chẳng hạn xác nhận người nhận hoặc ảnh/bản ghi xác nhận phù hợp. Không quy định phải luôn thu một loại dữ liệu cá nhân duy nhất cho mọi tuyến. Quyền xem bằng chứng phải theo vai trò, có thời hạn lưu và mục đích sử dụng.

### 7.2. Quét trùng

Cùng một sự kiện có thể được gửi lại do thiết bị chưa nhận được phản hồi. Hệ thống phải lưu được dấu vết gửi lại nhưng chỉ tính một lần tác động nghiệp vụ.

- Cùng nguồn, cùng mã sự kiện, cùng nội dung: không tạo thêm lần giao, không cộng thêm COD.
- Cùng mã nhưng nội dung tiền hoặc kết quả khác: đưa vào ngoại lệ mâu thuẫn; không lấy bản đến sau thay im lặng bản trước.
- Hai mã khác nhau nhưng dấu hiệu trùng về lần giao: cần quy tắc đối chiếu hoặc xác minh. Không tự kết luận mọi sự kiện cùng phút đều là trùng, vì có thể là hai kiện giao thật.

### 7.3. Cập nhật sai thứ tự

Sự kiện “rời điểm trung chuyển” đến muộn sau bằng chứng giao thành công không được kéo trạng thái kiện về “đang vận chuyển”. Vẫn giữ sự kiện trong lịch sử, đánh dấu nó là sự kiện quá khứ và tính lại diễn biến theo quan hệ nghiệp vụ đã được chấp nhận.

Không giải quyết mọi mâu thuẫn chỉ bằng cách sắp xếp dấu thời gian. Đồng hồ thiết bị có thể sai và một số sự kiện chỉnh sửa có quyền thay đổi kết quả cũ. Nếu có “đã giao” rồi “đang hoàn” cùng mã kiện, phải kiểm tra đó là hoàn sau giao, ghi nhầm hay vận đơn bị dùng sai. Chưa đủ căn cứ thì giữ ngoại lệ, không tự suy diễn một hành trình hợp lệ.

### 7.4. Mất kết nối tại lần giao

Khi có khả năng ghi nhận ngoại tuyến, cần phân biệt kết quả chưa đồng bộ với kết quả đã được người bán biết:

1. Thiết bị ghi mã kiện, lần giao, thời điểm xảy ra, lượng nhận và tiền thực thu theo phạm vi được phép.
2. Khi có kết nối, dữ liệu được gửi cùng danh tính sự kiện gốc, không tạo sự kiện mới mỗi lần thử gửi.
3. Kiểm tra bằng chứng, phiên bản COD và các thay đổi đã có trong thời gian mất kết nối.
4. Nếu hợp lệ, cập nhật kết quả với cả thời điểm xảy ra và thời điểm nhận; nếu mâu thuẫn, đưa vào xử lý ngoại lệ.

Trong khoảng chưa đồng bộ, người bán không nên khẳng định chắc chắn “chưa giao” chỉ vì chưa nhận được cập nhật. Cần hiển thị cập nhật gần nhất và dấu hiệu dữ liệu trễ. Với việc hủy hoặc đổi địa chỉ khi kiện đã ra giao, yêu cầu thay đổi không có nghĩa nhân viên ngoài tuyến đã nhận và chấp thuận thay đổi. Phải có kết quả xác nhận thực thi.

## 8. COD trong đơn nhiều nhà cung cấp

### 8.1. Ba con số không được gộp

- **COD dự kiến:** số phải thu cho một phần giao theo phiên bản đã duyệt.
- **COD thực thu:** số được ghi nhận đã thu từ khách, gắn với kết quả giao và bằng chứng tương ứng.
- **COD đã chuyển/được đối soát:** số đơn vị chịu nghĩa vụ đã chuyển cho bên nhận, có xét các khoản khấu trừ được chấp thuận.

Việc tạo vận đơn chỉ tạo nghĩa vụ dự kiến, chưa tạo tiền đã thu. Việc đã thu chưa có nghĩa người bán đã nhận được tiền. Phí nhà cung cấp và công nợ mua hàng cũng không làm biến mất nghĩa vụ giải thích COD.

### 8.2. Phân bổ khi tách kiện

Người bán cần chốt quy tắc phân bổ tiền hàng, giảm giá, phí giao và khoản trả trước trước khi phát hành chỉ dẫn thu hộ. Không gán toàn bộ COD đơn cho từng kiện. Nếu có số lẻ, phải quy định làm tròn và phần chênh được dồn vào đâu.

Ví dụ quy tắc có thể chọn:

- Tiền hàng theo đúng lượng trong kiện.
- Giảm giá phân bổ theo quy tắc đã định; tổng phần phân bổ không vượt giảm giá đơn.
- Phí giao thu ở kiện đầu hoặc chia cho từng kiện theo thỏa thuận đã thông báo.
- Khoản đã trả trước được phân bổ để không thu lại lần nữa.
- Khi hủy một kiện, tính lại phần còn lại theo quy tắc, không tự nâng COD ở cửa nhà khách.

Mỗi lần đổi COD phải có phiên bản, lý do, bên duyệt và xác nhận bên thực hiện đã nhận thay đổi. Nếu chỉ sửa trên hệ thống người bán mà nhãn hoặc thiết bị giao vẫn giữ số cũ, rủi ro thu sai vẫn tồn tại.

### 8.3. Đối soát theo mắt xích chịu nghĩa vụ

Với từng đối tác và kỳ đối soát:

```text
Chênh lệch cần giải thích
  = COD thực thu thuộc kỳ
    - tiền đã chuyển được phân bổ đúng
    - khoản khấu trừ được chấp thuận
    - khoản chưa đến hạn chuyển có chứng cứ
```

Trong bài tập, tất cả khoản đã đến hạn nên không có thành phần chưa đến hạn. Thực tế phải tách chậm chuyển tiền, thiếu chứng từ và tranh chấp khoản thu; chúng không phải cùng một loại lỗi. Phí chỉ được khấu trừ nếu đúng cơ chế đã chấp thuận. Khoản hoàn tiền cho khách cần theo dõi riêng và chỉ đưa vào bù trừ khi có căn cứ, tránh trừ một lần ở COD và một lần nữa ở hoàn tiền.

Bảng kê cần đối chiếu được đến vận đơn/kiện hoặc một cơ chế phân bổ rõ ràng. Một khoản chuyển ngân hàng bằng đúng tổng bảng kê chưa chứng minh từng đơn đã đúng; có thể một đơn bị thiếu, một đơn khác bị cộng nhầm.

## 9. Sản phẩm mẫu: một đơn, hai điểm xuất, ba kiện

### 9.1. Dữ kiện và quy tắc đã chốt

Người bán tiếp nhận đơn giả định `DH-108`, giao hàng thông thường đến một khách. Khách đồng ý nhận các kiện vào các thời điểm khác nhau, nhưng **không nhận một phần bên trong kiện**. Chưa thu tiền trước.

| Dòng đơn | Hàng | Số lượng | Đơn giá | Tiền hàng | Nhà cung cấp |
|---|---|---:|---:|---:|---|
| D1 | Bình giữ nhiệt | 2 chiếc | 180.000 đ | 360.000 đ | NCC-A |
| D2 | Hộp cơm | 1 chiếc | 140.000 đ | 140.000 đ | NCC-B |
| D3 | Khăn | 3 chiếc | 40.000 đ | 120.000 đ | NCC-A |
| **Tổng** | | **6 chiếc** | | **620.000 đ** | |

Phí giao khách chịu là 30.000 đ, phân bổ 10.000 đ cho mỗi kiện và chỉ thu nếu kiện đó giao thành công. Nếu một kiện kết thúc bằng hoàn, phần phí 10.000 đ của kiện ấy không thu khách. Đây là quy tắc riêng của ví dụ, không phải mặc định cho các đối tác khác. Không có giảm giá và không có nghĩa vụ thu thêm từ khách cho kiện hoàn.

| Kiện | Nội dung | Vận đơn | Đơn vị vận chuyển | COD dự kiến |
|---|---|---|---|---:|
| K-A1 | 2 bình giữ nhiệt | VD-A1 | VC-A | 370.000 đ |
| K-A2 | 3 khăn | VD-A2 | VC-A | 130.000 đ |
| K-B1 | 1 hộp cơm | VD-B1 | VC-B | 150.000 đ |
| **Tổng** | | | | **650.000 đ** |

Người bán là bên nhận chuyển COD từ cả VC-A và VC-B. Hai nhà cung cấp chỉ chuẩn bị hàng. Tất cả ba kiện đã được hai bên xác nhận bàn giao đầy đủ. Mỗi kiện trong ví dụ dùng một vận đơn riêng.

Ở đầu luồng, người bán lập yêu cầu `YC-A` gắn D1 và D3 cho NCC-A, `YC-B` gắn D2 cho NCC-B; mỗi yêu cầu có mã phiên bản và lượng đã được xác nhận giữ. Danh sách đóng gói của YC-A tách K-A1/K-A2, còn YC-B gắn K-B1. Chỉ sau bảng kê thực nhận từng kiện, trách nhiệm vận chuyển mới chuyển sang VC-A/VC-B theo thỏa thuận; các nhãn tạo trước không thay thế mốc này.

### 9.2. Sự kiện giao nhận

Các sự kiện S1 đến S5 cùng xảy ra trong ngày D; giờ là giờ địa phương thống nhất của tình huống.

| Mã | Kiện | Thời điểm xảy ra | Thời điểm người bán nhận dữ liệu | Nội dung |
|---|---|---|---|---|
| S1 | K-A1 | D 10:10 | D 10:11 | Lần giao A1-L1 thành công; bằng chứng hợp lệ; thu 370.000 đ |
| S1 gửi lại | K-A1 | D 10:10 | D 10:12 | Cùng mã nguồn và nội dung S1 |
| S2 | K-B1 | D 09:50 | D 11:20 | Lần giao B1-L1 thành công; ghi ngoại tuyến; bằng chứng hợp lệ; thu 150.000 đ |
| S3 | K-B1 | D 09:20 | D 11:25 | Rời điểm trung chuyển; dữ liệu đến muộn |
| S4 | K-A2 | D 11:00 | D 11:02 | Lần giao A2-L1 không thành công vì khách vắng; không thu tiền |
| S5 | K-A2 | D 16:00 | D 16:03 | Lần giao A2-L2 không thành công vì khách từ chối cả kiện; không thu tiền |
| S6 | K-A2 | D+1 08:00 | D+1 08:05 | Người bán chấp thuận hoàn phần D3 sau khi xác nhận kết quả với khách |
| S7 | K-A2 | D+3 14:00 | D+3 14:10 | NCC-A nhận hoàn đủ 3 khăn; có biên bản nhận và chờ kiểm tra chất lượng |

Tại ngày D+4, cả hai khoản COD đã đến hạn chuyển. Bảng kê và tiền thực nhận:

| Đối tác | COD thực thu hợp lệ | Khấu trừ được duyệt | Tiền thực nhận từ đối tác |
|---|---:|---:|---:|
| VC-A | 370.000 đ | 12.000 đ | 358.000 đ |
| VC-B | 150.000 đ | 8.000 đ | 138.000 đ |

Các khoản khấu trừ là phí dịch vụ đã thống nhất trong ví dụ, tách biệt với phí giao thu từ khách. Không có khoản khấu trừ hay khoản chờ chuyển nào khác được chấp thuận.

### 9.3. Tự giải trước khi xem kết quả

1. Đến D 11:30, trạng thái từng kiện và toàn đơn là gì? Đã thu bao nhiêu?
2. S1 gửi lại có làm tăng số lần giao hoặc tiền thu không? S3 có đổi K-B1 về đang vận chuyển không?
3. Sau S5, có thể ghi K-A2 đã hoàn về nhà cung cấp chưa? Đến S7 có được cộng ngay 3 khăn vào tồn khả dụng không?
4. Khi đóng phần giao hàng sau S7, bao nhiêu tiền hàng và phí giao đã thu? Phần 130.000 đ chưa thu có phải thất thoát COD không?
5. Đến D+4, đối tác nào còn phải giải thích tiền? Có thể đánh dấu toàn bộ đơn hoàn tất tài chính chưa?

### 9.4. Kết quả đối chiếu

<details>
<summary>Mở kết quả cho năm điểm kiểm chứng ở mục 9.3</summary>

Các kết quả dưới được đánh số tương ứng câu 1 đến câu 5 ở mục 9.3.

**1. Đến D 11:30:** K-A1 và K-B1 giao thành công; K-A2 đang chờ xử lý sau một lần giao không thành công, hàng vẫn thuộc luồng vận chuyển. Đơn đang thực hiện một phần. Tổng thực thu hợp lệ là 370.000 + 150.000 = **520.000 đ**. Hệ thống biết kết quả K-B1 từ 11:20, nhưng vẫn giữ thời điểm giao thực tế là 09:50.

**2. Sự kiện gửi lại và đến muộn:** S1 chỉ tác động một lần nên K-A1 có một lần giao, không phải hai; COD của kiện vẫn là 370.000 đ. S3 được giữ trong lịch sử trước lần giao B1-L1, không làm lùi kết quả K-B1. Không cộng tiền chỉ dựa vào số bản tin nhận được.

**3. Luồng hoàn:** S5 là kết quả giao thất bại, chưa phải bằng chứng nhận hoàn. S6 cho phép bắt đầu hoàn, cũng chưa chứng minh hàng đã về. S7 mới xác nhận NCC-A nhận đủ 3 khăn. Hàng chờ kiểm tra chất lượng nên chưa tự động thành tồn có thể bán. Lần giao A2-L1 và A2-L2 là hai lần thật, khác với việc S1 được gửi lại.

**4. Kết quả đơn sau S7:** khách giữ 2 bình và 1 hộp cơm, tương ứng tiền hàng 500.000 đ; phí giao thực thu 20.000 đ; tổng thu 520.000 đ. Ba khăn trị giá 120.000 đ không giao và phí 10.000 đ của K-A2 không thu theo quy tắc. COD dự kiến 130.000 đ của kiện hoàn được kết thúc bằng kết quả không thu có căn cứ, **không ghi thành tiền đã thu rồi bị thiếu**. Phần giao hàng kết thúc có phần không giao; không phải “giao đủ đơn gốc”.

**5. Đối soát D+4:**

- VC-A: 370.000 − 12.000 − 358.000 = **0 đ chênh lệch**.
- VC-B: 150.000 − 8.000 − 138.000 = **4.000 đ chưa giải thích/chưa chuyển đủ**.
- Tổng: 520.000 − 20.000 − 496.000 = **4.000 đ**.

Không gộp 4.000 đ này với 130.000 đ không thu của kiện hoàn. Luồng tài chính chưa hoàn tất cho đến khi VC-B chuyển bổ sung hoặc có điều chỉnh hợp lệ được chấp thuận. Việc nhà cung cấp đã nhận lại khăn không tự giải quyết chênh lệch tiền của VC-B.

</details>

### 9.5. Bộ quy tắc đầu-cuối có thể nghiệm thu

Đây là đầu ra phân tích áp dụng riêng cho DH-108, đi cùng bảng phân công, bảng nội dung kiện và bảng đối soát ở trên. Mỗi hàng là một tiêu chí Given–When–Then, không phải chỉ dẫn vận hành mặc định cho mọi nhà cung cấp.

| Mã | Given — Điều kiện đã có | When — Sự kiện cần kiểm tra | Then — Kết quả bắt buộc |
|---|---|---|---|
| QT1 | YC-A/YC-B có phiên bản và lượng giữ được xác nhận | Gửi lại đúng yêu cầu cùng phiên bản | Trả kết quả cũ; không thêm lượng giữ, kiện hay nghĩa vụ COD |
| QT2 | Ba kiện có danh sách nội dung, nhãn và COD đã chốt | Hai bên xác nhận bảng kê thực nhận đủ ba kiện | Ghi trách nhiệm VC-A cho K-A1/K-A2, VC-B cho K-B1; truy được về từng dòng đơn |
| QT3 | K-A1 đang giao, A1-L1 chưa có kết quả | Nhận S1 kèm bằng chứng hợp lệ và ghi thu 370.000 đ | Chốt D1 giao đủ; ghi một lần giao và thực thu 370.000 đ; D2/D3 không tự chuyển theo |
| QT4 | S1 đã áp dụng; S2 đồng bộ muộn nhưng hợp lệ | Nhận lại S1 và nhận S3 sau S2 | Không thêm tiền/lần giao từ S1; K-B1 vẫn giao thành công, giữ cả hai loại thời điểm |
| QT5 | Dịch vụ không nhận một phần trong kiện K-A2 | Khách từ chối cả kiện ở S5, sau đó có S6 | Ghi lần giao thất bại, thu 0 đ, chuyển sang luồng hoàn được duyệt; chưa ghi NCC-A nhận hoàn |
| QT6 | K-A2 đang hoàn, chưa có biên bản NCC-A nhận | Nhận S7 với kiểm đếm đủ ba khăn | Ghi nhận hoàn đủ và chờ kiểm tra; kết thúc phần D3 không giao nhưng không tăng tồn bán được |
| QT7 | Tất cả khoản COD đã đến hạn ở D+4 | Đối chiếu bảng kê với tiền thực nhận | VC-A chênh 0 đ, VC-B chênh 4.000 đ; giữ tài chính chưa hoàn tất, không thu thêm 130.000 đ từ khách |

Sổ kết quả sau S7 phải giữ D1: giao 2/2, D2: giao 1/1, D3: giao 0/3 và nhận hoàn 3; tổng thực thu 520.000 đ. Ở D+4, bên phụ trách đối soát theo dõi riêng khoản VC-B còn thiếu 4.000 đ, tham chiếu bảng kê và chứng từ chuyển tiền. Chỉ đóng khoản này khi tiền bổ sung được phân bổ đúng hoặc có điều chỉnh được duyệt; không sửa bằng chứng gốc để cân số.

### 9.6. Vì sao chọn thiết kế này?

1. **Phân công theo dòng và lượng:** YC-A gom D1/D3 nhưng vẫn giữ liên kết từng dòng, vì một yêu cầu có thể sinh nhiều kiện với kết quả khác nhau. Nhờ đó ba khăn hoàn không phủ nhận kết quả giao hai bình.
2. **Tách kết quả hàng khỏi tiền:** số COD dự kiến 650.000 đ là chỉ dẫn trước giao, còn 520.000 đ là thực thu có căn cứ. Thiết kế này không biến 130.000 đ không phát sinh thu của kiện hoàn thành khoản tiền bị mất.
3. **Giữ danh tính sự kiện và hai loại thời điểm:** S1 gửi lại không tạo tác động mới, còn S2 đến muộn vẫn mô tả lần giao thật. Nếu chỉ lấy bản tin đến cuối, S3 sẽ làm lùi trạng thái đã giao của K-B1.
4. **Đặt mốc nhận hoàn và mốc kiểm tra riêng:** S6 chỉ cho phép chuyển hàng về; S7 chứng minh đã nhận nhưng chưa chứng minh bán lại được. Ngoại lệ thiếu/hỏng khi kiểm tra phải mở xử lý hàng, không tự cấn vào chênh lệch COD của VC-B.

## 10. Ngoại lệ cần thiết kế thành đường xử lý rõ ràng

| Ngoại lệ | Hành động cần phân tích | Điều không được làm |
|---|---|---|
| Nhà cung cấp chưa phản hồi hết hạn | Nhắc/đưa người phụ trách xử lý; xác định còn được phân công lại hay không; chặn hai bên cùng xuất | Mặc định im lặng là chấp nhận |
| Nhà cung cấp chỉ nhận một phần | Giữ lượng xác nhận; xử lý lượng thiếu theo quyền được duyệt; cập nhật cam kết khách | Đánh dấu cả dòng đủ hàng vì đã có một xác nhận |
| Đã tạo nhãn nhưng hết hàng | Chặn lấy, hủy hiệu lực nhãn, xử lý lượng giữ và phân công lại nếu được phép | Chuyển sang đã xuất vì có mã vận đơn |
| Người bán muốn hủy khi nhà cung cấp đang đóng gói | Gửi yêu cầu dừng; đợi kết quả thực hiện; xác nhận lượng chưa bàn giao | Ghi hủy hoàn tất trước khi bên đang giữ hàng xác nhận |
| Nhà cung cấp nói đã giao tài xế, tài xế nói chưa nhận | Giữ ngoại lệ, thu thập bảng kê và dấu vết quét để xác định trách nhiệm | Tạo một mốc nhận hàng giả để vượt kiểm tra |
| Bàn giao thiếu một kiện | Chốt danh sách thực nhận, giữ kiện thiếu tại đúng điểm chịu trách nhiệm, đặt kế hoạch xử lý | Đổi cả bảng kê thành thành công |
| Sai hàng phát hiện ở khách | Ghi loại sai, lượng, bằng chứng, bên xử lý đổi/thu hồi và ảnh hưởng COD | Chỉ đổi trạng thái giao mà không giải quyết hàng sai |
| Đổi vận đơn sau khi đã bàn giao | Kiểm soát vận đơn có hiệu lực, liên kết lịch sử và nghĩa vụ thu tiền | Để cả vận đơn cũ và mới cùng chờ thu COD đầy đủ |
| Bằng chứng giao thiếu hoặc mâu thuẫn | Giữ kết quả khai báo và trạng thái chờ xác minh riêng; yêu cầu chứng cứ theo thỏa thuận | Tự coi có ảnh bất kỳ là giao hợp lệ |
| COD khác chỉ dẫn | Ghi số thực thu, số cần thu, nguồn và lý do; xác minh điều chỉnh hoặc khoản thiếu | Sửa tiền dự kiến cho bằng thực thu để xóa chênh lệch |
| Nhận hoàn thiếu hàng | Lập biên bản nội dung thực nhận; phân định thiếu trước giao hay trong luồng hoàn | Cộng đủ hàng vào tồn vì mã kiện đã được quét về |

Một ngoại lệ cần người chịu trách nhiệm, thời hạn phản hồi và tiêu chí đóng. “Chờ đối tác” không phải trạng thái đủ dùng nếu không biết chờ bằng chứng gì và ai sẽ theo dõi khi quá hạn.

## 11. Những tiêu chí nghiệm thu phải bám vào hàng và tiền

Bảng sau là các tiêu chí minh họa để kiểm chứng giải pháp logistics. Khi áp dụng, thay dữ kiện bằng quy tắc đã thống nhất với từng đối tác.

| Tình huống kiểm tra | Kết quả phải quan sát được |
|---|---|
| Một đơn tách cho hai nhà cung cấp | Truy được mỗi dòng, lượng phân công, kiện thực tế, đối tác vận chuyển và bên phải chuyển COD; không nhân bản số phải thu |
| Gửi lại cùng yêu cầu thực hiện | Nhà cung cấp chỉ có một yêu cầu có hiệu lực cho cùng mã và phiên bản; không xuất thêm hàng |
| Xác nhận thiếu lượng | Lượng thiếu vẫn hiển thị chưa được đáp ứng; không cho tổng lượng phân công hiệu lực vượt nhu cầu còn lại |
| Tạo vận đơn khi hàng chưa bàn giao | Không tính đã xuất hoặc bắt đầu trách nhiệm vận chuyển nếu chưa có bằng chứng nhận hợp lệ |
| Bảng kê ba kiện, thực nhận hai | Hai kiện sang mốc đã nhận; kiện thứ ba giữ đúng ngoại lệ và vị trí trách nhiệm |
| Hai kiện giao, một kiện còn chờ | Đơn thể hiện giao một phần; COD chỉ phát sinh thực thu từ các lần giao có ghi nhận thu tiền hợp lệ |
| Khách muốn lấy bớt hàng trong kiện nhưng dịch vụ không hỗ trợ | Không thể đóng kiện giao thành công một phần; đi theo đường xử lý đã duyệt, không tự giảm tiền tại cửa |
| Gửi lại S1 của tình huống | Số lần giao K-A1 và tiền thu không đổi; dấu vết gửi lại có thể truy được |
| S3 đến sau S2 | K-B1 vẫn giao thành công; lịch sử giữ cả thời điểm xảy ra và thời điểm nhận |
| S2 đồng bộ sau mất kết nối | Gắn vào lần giao B1-L1 ban đầu; không tạo lần giao thứ hai; không xóa dấu hiệu dữ liệu đã đến trễ |
| Có hai kết quả trái ngược cùng lần giao | Không tự chốt bằng bản đến sau; mở ngoại lệ có nguồn và bằng chứng cần xác minh |
| Đã có lệnh hoàn nhưng chưa nhận hoàn | Không ghi đã về nhà cung cấp; không nhập tồn khả dụng |
| Nhận hoàn đủ nhưng chưa kiểm tra | Tách lượng đang chờ kiểm tra khỏi lượng bán được |
| VC-B chuyển 138.000 đ trong tình huống | Hiển thị chênh 4.000 đ sau khấu trừ được duyệt; chưa đóng đối soát tài chính |
| Một nhà cung cấp chỉ được xử lý phần của mình | Chỉ xem thông tin cần thiết của các phần được giao; không thấy đơn và bằng chứng của đối tác khác ngoài phạm vi được phép |

Ngoài kết quả hiển thị, cần kiểm tra khả năng giải thích: từ trạng thái đơn phải đi được tới dòng hàng, kiện, lần giao, bằng chứng và dòng tiền làm căn cứ. Một màn hình “hoàn tất” không đủ nếu không biết hoàn tất cái gì.

## 12. Đánh giá đối tác theo đúng điểm họ kiểm soát

Đơn xuất thẳng thường có nhiều bên cùng góp phần làm trễ. Chỉ dùng chỉ số “thời gian giao đơn” sẽ khó biết cần sửa ở đâu. Có thể tách:

| Chỉ số | Cách xác định mẫu đo | Cách đọc tránh quy sai trách nhiệm |
|---|---|---|
| Phản hồi yêu cầu đúng hạn | Số yêu cầu có phản hồi hợp lệ trước hạn / số yêu cầu đến hạn phản hồi | Phản hồi “đã nhận tin” không bằng nhận thực hiện đủ lượng |
| Sẵn sàng đúng hạn | Số phần thực hiện sẵn sàng đúng hạn / số phần đến hạn sẵn sàng | Tách việc nhà cung cấp sẵn sàng khỏi việc đơn vị vận chuyển đã đến lấy |
| Bàn giao đủ, đúng hàng | Số lần bàn giao không thiếu/sai theo chuẩn / số lần đã kiểm tra | Nêu rõ kiểm tra số kiện hay nội dung kiện; không đánh đồng |
| Độ trễ dữ liệu giao | Chênh giữa thời điểm nhận dữ liệu và thời điểm xảy ra của sự kiện hợp lệ | Giao đúng giờ nhưng đồng bộ muộn khác với giao trễ thật |
| Đáp ứng đủ đơn gốc | Lượng/dòng/đơn được đáp ứng đủ theo định nghĩa đã chọn | Công bố đơn vị đo; đơn nhiều điểm xuất dễ có tỷ lệ đủ thấp dù từng kiện khá tốt |
| Đối soát COD đúng hạn | Khoản đến hạn đã được giải thích và thanh toán đúng / khoản đến hạn | Không tính COD của kiện chưa giao như tiền đã đến hạn chuyển |
| Nhận hoàn và xử lý lại tồn | Thời gian từ chấp thuận hoàn đến nhận; từ nhận đến quyết định chất lượng | Hai khoảng có thể thuộc hai bên khác nhau |

Đối tác có thời gian chuẩn bị nhanh nhưng thường gửi dữ liệu thiếu có thể làm người bán tốn nhiều công xác minh. Ngược lại, đối tác giao tốt nhưng cập nhật muộn cần cải thiện cơ chế thông tin, không nhất thiết phải thay tuyến. Chỉ số nên dẫn đến hành động cụ thể: đổi lịch lấy, thay ngưỡng nhận đơn, bổ sung đối soát bàn giao hoặc siết điều kiện cho phép nhận thêm đơn.

## 13. Bộ câu hỏi chốt phương án cho một nhà cung cấp mới

Trước khi mở luồng xuất thẳng, người phân tích cần trả lời bằng quy tắc kiểm tra được:

1. Những mã hàng, đơn vị tính và điểm xuất nào được hỗ trợ? Tồn tham khảo khác giữ hàng ra sao?
2. Ai xác nhận lượng và hạn sẵn sàng? Hết hạn phản hồi hoặc hết hạn giữ hàng thì phần đơn chuyển về ai?
3. Một đơn có thể tách cho nhiều điểm xuất không? Khách được nhận các kiện riêng hay phải gom? Ai chịu phí phát sinh?
4. Ai đặt vận chuyển, in nhãn, ký bàn giao và cung cấp mã kiện? Một vận đơn được phép chứa mấy kiện theo mô hình đối tác?
5. Hủy hoặc sửa khi đã đóng gói, đã lấy hàng, đã ra giao được xác nhận bằng cách nào?
6. Cho phép giao một phần ở cấp đơn, cấp kiện hay cả hai? Những lượng nào phải có bằng chứng riêng?
7. Tiền hàng, phí, giảm giá và trả trước phân bổ vào COD ra sao? Ai nhận tiền từ đơn vị vận chuyển và ai nợ người bán?
8. Mất kết nối, quét trùng và dữ liệu sai thứ tự có giữ nguyên diễn biến hàng, lần giao và tiền không?
9. Điểm hoàn ở đâu? Bên nào nhận, kiểm đếm, kiểm tra và quyết định nhập lại tồn?
10. Khi có tranh chấp, dùng bản ghi và chứng từ nào, ai quyết định điều chỉnh, sau bao lâu phải xử lý xong?
11. Mỗi bên chỉ được xem thông tin nào? Khi kết thúc hợp tác, xử lý phần đơn đang mở, bằng chứng và nghĩa vụ COD thế nào?

Luồng xuất thẳng được kiểm soát tốt khi người bán có thể trả lời ba câu cho mọi phần của đơn: **hàng nào đang do ai chịu trách nhiệm, bằng chứng nào xác nhận kết quả, và khoản tiền nào còn phải được giải thích**. Đó là trọng tâm của phân tích nghiệp vụ logistics trong mạng lưới có nhà cung cấp thực hiện thay kho người bán.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể: Sai → Đúng |
|---|---|---|
| Dùng tồn nhà cung cấp báo buổi sáng để hứa xuất mọi đơn trong ngày | Không có lượng giữ và hạn hiệu lực; cùng hàng có thể được bán ở kênh khác, gây thiếu khi đến lấy | “Tồn 10 nên đã nhận đủ đơn” → yêu cầu xác nhận giữ theo mã yêu cầu, lượng, phiên bản và hạn; phần chưa xác nhận vẫn chờ phân công |
| Có mã vận đơn là chuyển cả đơn sang đã xuất | Nhầm hồ sơ đặt dịch vụ với chuyển giao hàng vật lý; làm mất dấu kiện chưa ra khỏi nhà cung cấp | “Ba nhãn = ba kiện đã xuất” → chỉ chuyển các mã kiện có trong bảng kê thực nhận; kiện còn lại vẫn do điểm xuất chịu trách nhiệm |
| Gán toàn bộ COD đơn cho từng kiện tách | Không có quy tắc phân bổ tiền hàng, phí và trả trước; khách có thể bị thu lặp | “Mỗi kiện DH-108 thu 650.000 đ” → chốt 370.000/130.000/150.000 đ theo nội dung và phí từng kiện; kiểm tổng trước khi phát hành nhãn |
| Lấy bản tin đến sau ghi đè kết quả trước hoặc cộng tiền theo số bản tin | Thiếu nhận diện sự kiện, lần giao và thời điểm xảy ra; quét trùng làm tăng tiền, cập nhật trễ làm lùi hàng | “S1 gửi hai lần = thu hai lần” → áp dụng một lần theo nguồn + mã; “S3 đến cuối = đang vận chuyển” → lưu lịch sử trước S2; bản mâu thuẫn mở xác minh |
| Coi tiền đơn vị vận chuyển trả nhà cung cấp là tiền người bán đã nhận | Không vẽ chuỗi nghĩa vụ khi nhà cung cấp thuê vận chuyển; sổ người bán đóng sớm dù tiền còn ở đối tác | “Nhà vận chuyển trả NCC là xong” → đối soát từng mắt xích, giữ số NCC phải chuyển, ngày đến hạn và chứng từ người bán thực nhận |
| Quét hoàn ở điểm trung chuyển là tăng tồn bán được tại nhà cung cấp | Gộp lệnh hoàn, hàng về mạng lưới và nhận hoàn cuối cùng; có thể bán lại hàng chưa nhận hoặc hỏng | “Có trạng thái đã hoàn = tồn khả dụng” → xác định đúng điểm nhận hoàn, kiểm đếm nội dung, đưa vào chờ kiểm tra và chỉ mở bán sau quyết định chất lượng |

## Bài thực hành

Các bài dưới là bốn tình huống **độc lập**, không cộng lượng hàng hay tiền giữa các bài. Mọi hàng hóa đều là hàng tiêu dùng thông thường, không nguy hại; chỉ dùng mã giả định và dữ liệu theo dõi phục vụ đơn được phép xử lý.

### Bài 1 — Lập bản đồ đơn, kiện, vận đơn và lần giao

Đơn `DH-241` có 2 bình do `NCC-X` thực hiện và 1 hộp cơm do `NCC-Y` thực hiện. NCC-X đóng hai bình vào `K-241X`, dùng `VD-241X`; NCC-Y đóng hộp vào `K-241Y`, dùng `VD-241Y`. Hai bên đã bàn giao đủ. K-241X giao thành công ở lần `LX1`. K-241Y có lần `LY1` thất bại rồi lần `LY2` thành công, mọi kết quả đều có bằng chứng hợp lệ. Bản tin LY2 được gửi lại hai lần với cùng nguồn, mã và nội dung. Không có kiện hay vận đơn thay thế.

**Đầu ra:** lập bảng ánh xạ dòng hàng → nhà cung cấp → kiện → vận đơn → lần giao; tính số đơn, kiện, vận đơn và lần giao thật; kết luận trạng thái giao hàng và cho biết có đủ dữ liệu để kết luận đã đối soát COD hay chưa.

### Bài 2 — Xử lý sự kiện ngoại tuyến, đến muộn và mâu thuẫn

Kiện `K-510`, vận đơn `VD-510` có chỉ dẫn COD 220.000 đ đã được xác nhận trên thiết bị trước khi ra giao. Không có thay đổi chỉ dẫn trong lúc mất kết nối. Nhật ký từ cùng đối tác, cùng ngày và múi giờ:

| Sự kiện | Thời điểm xảy ra | Thời điểm nhận | Nội dung |
|---|---|---|---|
| E51 | 14:00 | 16:00 | Lần L51 giao thành công, thu 220.000 đ, bằng chứng hợp lệ; ghi ngoại tuyến |
| E52 | 13:20 | 16:05 | Rời điểm trung chuyển |
| E51 gửi lại | 14:00 | 16:06 | Cùng mã nguồn và toàn bộ nội dung E51 |
| E53 | 14:00 | 16:10 | Cùng lần L51 nhưng báo không giao, thu 0 đ; chưa có bằng chứng hay phê duyệt sửa E51 |

**Đầu ra:** ghi quyết định áp dụng cho từng dòng; nêu số lần giao, số thực thu đã ghi sau 16:06; đề xuất trạng thái xử lý mâu thuẫn lúc 16:10 cùng bằng chứng và người chịu trách nhiệm cần xác minh. Không dùng quy tắc “bản nhận sau thắng”.

### Bài 3 — Đối soát qua nhà cung cấp thuê vận chuyển

Đơn `DH-630` có hai kiện: `P1` COD 400.000 đ đã giao và thu đủ; `P2` COD dự kiến 150.000 đ đã hoàn đủ về đúng điểm nhận, không thu khách. Quy tắc đã chốt: không thu phí khách cho P2 hoàn và không phân bổ lại COD sang P1. Nhà cung cấp là bên thuê vận chuyển và nhận COD trước. Với P1, đơn vị vận chuyển được khấu trừ 12.000 đ phí dịch vụ, đã chuyển 388.000 đ cho nhà cung cấp. Nhà cung cấp phải chuyển toàn bộ 388.000 đ cho người bán, không được khấu trừ thêm, nhưng mới chuyển 378.000 đ. Mọi khoản đều đã đến hạn; không có khoản chờ chuyển hợp lệ khác.

**Đầu ra:** lập hai dòng đối soát cho chặng vận chuyển → nhà cung cấp và nhà cung cấp → người bán; tính chênh lệch mỗi chặng; giải thích riêng 150.000 đ của P2; viết một tiêu chí Given–When–Then để chặn đóng tài chính sớm.

### Bài 4 — Thiết kế hủy và hoàn khi kiện đã rời điểm xuất

Đơn `DH-740` gồm 4 hộp đựng đồ, cùng nhà cung cấp, chia `P-A` và `P-B`, mỗi kiện 2 hộp. Mỗi kiện có một vận đơn riêng, COD đã chốt 200.000 đ/kiện, không có phí khác, không hỗ trợ nhận một phần trong kiện. Cả hai kiện đã bàn giao đủ. P-A giao thành công và thu đủ 200.000 đ. Khi P-B đã ra giao và thiết bị mất kết nối, khách đề nghị hủy P-B; người bán duyệt yêu cầu gọi hàng về nhưng chưa có xác nhận đơn vị vận chuyển đã thực hiện. Sau đó đối tác xác nhận thực hiện hoàn, không giao và không thu tiền. Tiếp theo, hệ thống nhận hai mốc:

- Mốc M1: quét P-B “đã hoàn” tại điểm trung chuyển T, nhưng điểm nhận hoàn đã thỏa thuận là kho nhà cung cấp N; chưa có biên bản N nhận.
- Mốc M2: N nhận đủ 2 hộp, có biên bản đối chiếu nội dung, đang chờ kiểm tra chất lượng; sự kiện nhận này bị gửi lại nguyên nội dung một lần.

**Đầu ra:** xác định trạng thái P-B tại lúc yêu cầu hủy, M1 và M2; lập bảng lượng cuối cùng và COD thực thu. Viết ít nhất bốn tiêu chí Given–When–Then cho xác nhận dừng giao, nhận hoàn đúng điểm, gửi lại mốc nhận và điều kiện đưa hàng về tồn bán được. Nêu điều chưa đủ dữ liệu để đóng tài chính toàn đơn.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

**Bài 1.**

| Dòng hàng | Nhà cung cấp | Kiện | Vận đơn | Lần giao thật |
|---|---|---|---|---|
| 2 bình | NCC-X | K-241X | VD-241X | LX1 thành công |
| 1 hộp cơm | NCC-Y | K-241Y | VD-241Y | LY1 thất bại, LY2 thành công |

Có **1 đơn, 2 kiện, 2 vận đơn và 3 lần giao thật**. Các bản gửi lại LY2 không tạo lần giao mới vì cùng danh tính và nội dung sự kiện. Cả ba đơn vị hàng đã giao nên phần giao hàng hoàn tất; đề không cho số COD thực thu, bên phải chuyển, khoản khấu trừ hay chứng từ tiền về nên không thể kết luận hoàn tất tài chính.

**Bài 2.** E51 hợp lệ được gắn vào L51 với giờ xảy ra 14:00 và giờ nhận 16:00; sau E51 có một lần giao thành công và ghi thu 220.000 đ. E52 được giữ như sự kiện quá khứ lúc 13:20, không làm lùi kết quả giao. E51 gửi lại không tác động lần nữa, nên sau 16:06 vẫn **1 lần giao, thực thu đã ghi 220.000 đ**. E53 là mâu thuẫn cùng lần giao, không phải lần giao thứ hai. Lúc 16:10, giữ nguyên lịch sử và kết quả đã ghi kèm cờ tranh chấp/chờ xác minh, chặn đóng kết quả tranh chấp và đối soát; không tự xóa khoản thu thành 0 đ. Người phụ trách ngoại lệ của người bán phối hợp đầu mối đối tác kiểm tra bằng chứng L51, ghi nhận thu tiền, nguồn E53 và thẩm quyền sửa. Chỉ điều chỉnh bằng bản ghi được duyệt có liên kết E51/E53, vì mã mới không tự tạo quyền phủ nhận bằng chứng trước.

**Bài 3.**

| Mắt xích | Nghĩa vụ cơ sở | Khấu trừ hợp lệ tại mắt xích | Đã chuyển | Còn chênh |
|---|---:|---:|---:|---:|
| Vận chuyển → NCC | 400.000 đ thực thu P1 | 12.000 đ | 388.000 đ | 0 đ |
| NCC → người bán | 388.000 đ phải chuyển theo thỏa thuận | 0 đ | 378.000 đ | 10.000 đ |

Không trừ phí 12.000 đ lần nữa ở mắt xích thứ hai. P2 có **thực thu 0 đ** và kết quả hoàn hợp lệ; 150.000 đ là chỉ dẫn dự kiến không phát sinh thu, không phải khoản nhà cung cấp làm mất. Tiêu chí: **Given** NCC phải chuyển 388.000 đ đã đến hạn và không có khấu trừ bổ sung, **When** người bán chỉ xác nhận nhận 378.000 đ, **Then** hiển thị NCC còn thiếu 10.000 đ, không đóng tài chính dù đơn vị vận chuyển đã trả đủ phần của họ. Cách tách mắt xích xác định đúng bên phải giải thích tiền.

**Bài 4.** Lúc mới duyệt yêu cầu hủy, P-B còn trong trách nhiệm vận chuyển, gắn yêu cầu dừng/chờ xác nhận; không ghi hủy thực thi hoặc tự giả định thiết bị đã nhận lệnh. Sau xác nhận thực hiện hoàn, P-B đi vào luồng hoàn. Tại M1, P-B mới về điểm trung chuyển T, còn đang hoàn tới N. Tại M2, N đã nhận hoàn đủ và hàng chờ kiểm tra, chưa bán lại được.

| Kết quả cuối M2 | Lượng hàng | COD thực thu |
|---|---:|---:|
| P-A: khách giữ, giao đủ | 2 hộp | 200.000 đ |
| P-B: N nhận hoàn, chờ kiểm tra | 2 hộp | 0 đ |
| Tổng giải thích lượng đã xuất | 4 hộp = 2 giao + 2 nhận hoàn | 200.000 đ |

Đơn kết thúc thực hiện có phần không giao, giữ nhu cầu gốc 4 hộp, không đổi thành đã giao đủ 2/2 bằng cách xóa P-B. Bốn tiêu chí gợi ý:

1. **Given** P-B đang ra giao ngoại tuyến, **When** người bán duyệt yêu cầu dừng nhưng đối tác chưa xác nhận, **Then** chỉ ghi chờ thực thi, không đóng hủy hay nhận hoàn; vì ý định chưa chứng minh hàng đã dừng.
2. **Given** điểm nhận hoàn được duyệt là N, **When** nhận M1 ở T, **Then** giữ đang hoàn và vị trí T, không ghi N đã nhận; vì tên trạng thái đối tác không thay thế địa điểm thực tế.
3. **Given** M2 đã nhận đủ 2 hộp tại N, **When** nhận lại đúng sự kiện M2, **Then** lượng nhận hoàn vẫn 2 hộp và một mốc nhận hợp lệ; vì gửi lại không phải giao thêm hàng.
4. **Given** hàng ở N đang chờ kiểm tra, **When** chưa có quyết định chất lượng, **Then** tồn bán được tăng 0; chỉ chuyển lượng được kết luận đạt sang khả dụng sau kiểm tra, có người duyệt và dấu vết.

Chưa có kỳ đến hạn, phí được duyệt hay tiền đối tác đã chuyển cho 200.000 đ của P-A, nên chưa đủ dữ liệu đóng tài chính. Kết thúc luồng hàng của P-B không chứng minh tiền P-A đã về.

</details>

## Câu hỏi tự kiểm tra

1. Tồn nhà cung cấp thông báo khác lượng giữ cho một yêu cầu cụ thể ở điểm nào? Điều gì xảy ra nếu dùng hai số này thay nhau?
2. Vì sao một vận đơn được phép chứa nhiều kiện vẫn cần kết quả theo mã từng kiện?
3. Chữ ký nhận đủ số kiện tại cửa kho có chứng minh nội dung bên trong từng kiện đúng không? Cần thêm căn cứ gì khi tranh chấp thiếu hàng?
4. Vì sao “đã giao” và “đã chuyển COD cho người bán” phải là hai kết quả độc lập?
5. Vì sao giữ cả thời điểm xảy ra và thời điểm nhận chưa đủ để tự giải quyết mọi sự kiện mâu thuẫn?
6. Khi khách đồng ý không nhận phần còn lại, vì sao vẫn cần giữ số lượng đặt gốc thay vì chỉ giữ số lượng cam kết sau thay đổi?

<details>
<summary>Đáp án gợi ý cho Câu 1–6</summary>

1. **Tồn thông báo là ảnh chụp tham khảo; lượng giữ là cam kết theo yêu cầu, lượng và hạn hiệu lực.** Dùng tồn tham khảo như lượng giữ có thể nhận nhiều đơn cùng một hàng và hứa lịch xuất không khả thi; phải có xác nhận riêng trước khi chốt cam kết.
2. **Quan hệ vận đơn–kiện không luôn một–một.** Một kiện có thể thiếu khi bàn giao hoặc chưa giao dù các kiện khác thành công, nên kết quả cấp vận đơn không đủ xác định lượng giao và bên đang giữ từng kiện.
3. **Không.** Chữ ký số kiện chỉ chứng minh phạm vi kiểm đếm đã thỏa thuận, không tự chứng minh từng món bên trong. Cần đối chiếu danh sách đóng gói, quy tắc kiểm nội dung, bằng chứng niêm phong nếu có và biên bản phát hiện thiếu để phân định thiếu kiện hay thiếu hàng trong kiện.
4. **Hai mốc có nguồn bằng chứng và bên chịu nghĩa vụ khác nhau.** Bằng chứng giao xác nhận hàng đến người nhận, còn bảng kê và chứng từ thanh toán xác nhận khoản đã thu được chuyển đúng; tiền có thể còn ở đơn vị vận chuyển hoặc nhà cung cấp sau giao thành công.
5. **Dấu thời gian cho biết diễn biến và độ trễ, không tự xác lập thẩm quyền sửa kết quả.** Đồng hồ có thể lệch hoặc bản ghi sau là yêu cầu chỉnh sửa có/không có quyền; cần kiểm nguồn, danh tính lần giao, bằng chứng và phê duyệt trước khi điều chỉnh.
6. **Hai số trả lời hai câu hỏi khác nhau:** đáp ứng đơn gốc đến đâu và đã thực hiện cam kết mới hay chưa. Giữ lịch sử thay đổi giúp không che phần không giao, đồng thời giải thích lại lượng hàng và COD hợp lệ của từng phiên bản.

</details>

## Checklist nghiệm thu

- [ ] Từ mỗi dòng đơn truy được lượng phân công có hiệu lực, nhà cung cấp, kiện, vận đơn và các lần giao; tổng phân công không vượt nhu cầu còn lại.
- [ ] Tồn thông báo, lượng nhận thực hiện và lượng giữ có hạn được phân biệt; ca hết hạn giữ không tiếp tục được coi là đã có hàng chắc chắn.
- [ ] Mỗi bàn giao ghi đúng mã kiện thực nhận, bên giao/nhận, địa điểm, hai loại thời điểm và bằng chứng; ca nhận thiếu không chuyển cả bảng kê thành đủ.
- [ ] Việc tạo nhãn không tự chuyển trách nhiệm hàng; vận đơn thay thế có quan hệ cũ–mới và chỉ dẫn COD hiệu lực duy nhất.
- [ ] Cho phép giao một phần ở cấp đơn và cấp trong kiện được cấu hình riêng; dịch vụ không hỗ trợ không thể đóng một kiện giao một phần.
- [ ] Gửi lại cùng yêu cầu, sự kiện giao hoặc nhận hoàn không tăng lượng, số lần giao hay COD; bản cùng mã nhưng khác nội dung đi vào ngoại lệ.
- [ ] Sự kiện trung chuyển đến sau bằng chứng giao không làm lùi trạng thái; dữ liệu ngoại tuyến giữ mã lần giao và cả thời điểm xảy ra/nhận.
- [ ] Yêu cầu hủy khi đã xuất có trạng thái chờ thực thi; chỉ đóng kết quả theo xác nhận của bên đang giữ hàng, không theo thao tác gửi lệnh.
- [ ] COD được phân bổ theo kiện và phiên bản; phân biệt dự kiến, thực thu, đã chuyển, khấu trừ và khoản không phát sinh thu do hoàn.
- [ ] Đối soát chỉ rõ từng mắt xích phải chuyển tiền, ngày đến hạn và chứng từ; chênh lệch chưa giải thích chặn đóng tài chính dù luồng hàng đã kết thúc.
- [ ] Điểm trung chuyển hoàn khác điểm nhận hoàn được duyệt; chỉ ghi tăng lượng nhận khi kiểm đếm, chỉ mở bán lượng có kết luận chất lượng đạt.
- [ ] Nhà cung cấp chỉ xem phần được giao và dữ liệu người nhận cần thiết; bằng chứng được theo dõi minh bạch theo quyền, thời hạn lưu và mục đích xử lý đơn.

## Tài liệu tham khảo

Các nguồn chuẩn dưới đây dùng để đối chiếu nhận diện kiện, sự kiện và chứng từ bàn giao. Chúng không thay thế thỏa thuận dịch vụ, quy tắc COD hay các con số giả định của bài; khi tra cứu, tìm đúng tên tài liệu trên cổng chính thức được dẫn.

1. [GS1 — EPCIS, kết hợp Core Business Vocabulary (CBV)](https://ref.gs1.org/standards/epcis/)
   - Tra cách mô tả sự kiện quan sát hàng hóa, thời điểm, địa điểm và ngữ cảnh nghiệp vụ khi chia sẻ dấu vết giữa người bán, nhà cung cấp và đơn vị vận chuyển.
2. [GS1 — GS1 Logistic Label Guideline](https://ref.gs1.org/guidelines/logistic-label/)
   - Tra nhận diện đơn vị logistics bằng SSCC và nội dung nhãn; dùng để phân biệt mã kiện vật lý với mã đơn và hồ sơ vận chuyển, không bắt buộc mọi ví dụ trong bài dùng SSCC.
3. [UNECE/UN/CEFACT — UN/EDIFACT DESADV, Despatch advice D.24A](https://service.unece.org/trade/untdid/d24a/trmd/desadv_c.htm)
   - Tra cấu trúc thông báo hàng đã xuất hoặc sẵn sàng xuất, các bên và nội dung hàng để xác định dữ liệu nhà cung cấp cần báo trước khi giao nhận.
4. [UNECE/UN/CEFACT — UN/EDIFACT RECADV, Receiving advice D.01A](https://unece.org/fileadmin/DAM/trade/untdid/d01a/trmd/recadv_c.htm)
   - Tra cách phản hồi nhận hàng, lượng thực nhận và chênh lệch so với thông báo xuất; dùng để phân tích việc chấp nhận bàn giao thiếu hoặc nhận hoàn khác nội dung dự kiến.
