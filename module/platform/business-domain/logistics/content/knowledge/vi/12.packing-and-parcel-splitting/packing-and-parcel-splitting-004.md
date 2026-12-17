# Chia một đơn thành nhiều kiện theo tải trọng và kích thước

> **Trọng tâm bài học:** Thiết kế phương án chia một đơn thành nhiều kiện, trong đó từng kiện đều đạt giới hạn khối lượng, kích thước và quy cách bảo vệ đã được phê duyệt. **Nguyên tắc cốt lõi:** Bảo toàn phân bổ hàng và COD qua mọi phiên bản, đồng thời chỉ chuyển trạng thái và trách nhiệm theo bằng chứng của đúng mã kiện; tổng đơn đạt không thay thế việc kiểm tra từng kiện.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Tách ràng buộc của từng kiện khỏi khối lượng tổng của đơn và sức chở của chuyến.
- Lập bảng phân bổ hàng vào kiện, kiểm tra bảo toàn số lượng và tính khả thi đóng gói.
- Xác định dữ liệu, điểm kiểm soát và bằng chứng cần có trước khi cho phép bàn giao.
- Mô tả quy tắc thay đổi phương án khi cân đo thực tế không khớp dự kiến.
- Xây dựng tiêu chí nghiệm thu cho giao một phần, quét trùng, sự kiện đến muộn, mất kết nối và chênh lệch COD.

## 1. Bài toán cần giải quyết

Một đơn hàng có thể đã được lấy đủ hàng nhưng không thể đóng vào một kiện duy nhất: kiện vượt khối lượng cho phép, một cạnh quá dài, hàng không xếp vừa hoặc quy cách bảo vệ không cho phép ghép chung. Khi đó, kho cần một **phương án chia kiện hợp lệ**, không chỉ một con số “chia thành ba kiện”.

Phương án phải trả lời được: hàng nào nằm trong kiện nào; mỗi kiện có khối lượng, kích thước ngoài và mã nhận diện gì; kiện thuộc vận đơn nào; ai chịu trách nhiệm từ lúc đóng đến lúc bàn giao; giao thiếu một kiện thì đơn và tiền thu hộ được đối soát ra sao.

Trong phạm vi phân tích nghiệp vụ logistics, chia kiện là sự chuyển đổi cách tổ chức **đơn vị vận chuyển vật lý**, không tự tạo thêm nhu cầu mua hàng. Một đơn chia thành ba kiện vẫn là một đơn, nhưng có ba đối tượng vật lý cần cân, đo, dán nhãn và theo dõi độc lập.

Bài học chỉ xét hàng thông thường, không nguy hiểm. Chia kiện nhằm đáp ứng quy cách đóng gói và năng lực dịch vụ đã được phê duyệt; không nhằm che giấu hàng hóa, khai sai nội dung hoặc né kiểm tra. Hàng không đáp ứng điều kiện tiếp nhận phải được giữ lại để xử lý theo quy trình phù hợp, không được hợp thức hóa bằng cách đổi nhãn.

## 2. Phân biệt các đối tượng trước khi đặt quy tắc

| Đối tượng | Ý nghĩa trong bài toán | Không nên suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu mua, số lượng và giá trị khách phải thanh toán theo thỏa thuận | Một mã đơn không có nghĩa chỉ được có một kiện |
| Dòng hàng | Một SKU cùng các thuộc tính cần quản lý, như lô hoặc số sê-ri | Hai đơn vị cùng SKU không luôn thay thế được nếu khác lô hoặc sê-ri bắt buộc |
| Kiện hàng | Đơn vị vật lý đã đóng, có hàng bên trong, bao bì và mã kiện riêng | “Kiện số 2” không phải hai đơn hàng hoặc hai lần giao |
| Vận đơn | Đối tượng của dịch vụ vận chuyển; liên kết bên gửi, bên nhận, dịch vụ và kiện theo quy định | Không mặc định mọi đơn vị vận chuyển đều hỗ trợ một vận đơn nhiều kiện |
| Lần bàn giao | Một mốc chuyển trách nhiệm giữa các bên với danh sách kiện thực giao, thực nhận | Quét tổng mã đơn không thay thế kiểm nhận từng kiện |
| Lần giao | Một lượt thực hiện giao đến người nhận, có kết quả và bằng chứng | Thêm lần giao không được tạo thêm hàng hoặc nhân đôi tiền thu |
| Phương án chia kiện | Bản phân bổ hàng vào các kiện, có phiên bản và trạng thái phê duyệt | Không phải một bảng có thể sửa âm thầm sau khi hàng đã rời kho |

Một đơn có thể liên kết với nhiều vận đơn nếu dịch vụ bắt buộc mỗi kiện một vận đơn, nhưng quan hệ về đơn gốc và số lượng phân bổ phải được giữ. Ngược lại, nếu dịch vụ hỗ trợ một vận đơn nhiều kiện, vẫn phải có mã riêng để phân biệt từng kiện. Không dùng duy nhất mã vận đơn chung làm bằng chứng rằng tất cả kiện đều đã hiện diện.

## 3. Tải trọng và kích thước: hai nhóm điều kiện độc lập

### 3.1. Khối lượng tịnh, bao bì và khối lượng cả bì

Với kiện \(p\), khối lượng dự kiến là:

\[
W_{p,dự\ kiến}=\sum_i q_{i,p}\times w_i + W_{bao\ bì,p}
\]

Trong đó:

- \(q_{i,p}\): số đơn vị dòng hàng \(i\) phân bổ vào kiện \(p\).
- \(w_i\): khối lượng một đơn vị hàng tại trạng thái đóng gói bán lẻ đã quy định.
- \(W_{bao\ bì,p}\): thùng vận chuyển, vật liệu chèn, băng dán và phụ kiện được tính thêm, không tính trùng bao bì đã nằm trong \(w_i\).

Khối lượng cả bì thực đo sau khi đóng là căn cứ kiểm tra kiện có đủ điều kiện xuất kho hay không. Dữ liệu danh mục chỉ giúp lên phương án. Nếu cân thực tế khác dự kiến đáng kể, cần kiểm tra hàng và bao bì, không sửa số cân để khớp kế hoạch.

Chia một kiện nặng thành nhiều kiện có thể làm tăng tổng khối lượng cả bì do dùng thêm thùng và vật liệu chèn. Vì vậy, “mỗi kiện đã nhẹ hơn” không chứng minh chuyến xe còn đủ tải hoặc tổng chi phí không đổi.

### 3.2. Kích thước ngoài, hướng đặt và khả năng xếp vừa

Kích thước vận chuyển phải được đo theo quy định dịch vụ đối với **kiện đã đóng**, kể cả phần phồng, nhô ra hoặc phụ kiện bên ngoài. Kích thước hàng bán lẻ không thay thế kích thước kiện vận chuyển.

Ba phép kiểm tra không tương đương:

1. **Thể tích hàng nhỏ hơn thể tích trong thùng:** là điều kiện sơ bộ, chưa chứng minh xếp vừa.
2. **Có cách bố trí hình học phù hợp:** từng món đặt vừa, không xuyên lấn, không dùng hướng xoay bị cấm.
3. **Đóng gói bảo vệ được hàng:** có khoảng chèn, giới hạn chồng lớp và khả năng chịu lực theo quy cách đã duyệt.

Một vật dài 65 cm không đặt vào hộp có cạnh trong dài nhất 55 cm chỉ vì tổng thể tích hộp lớn. Nếu cho phép đặt chéo thì phải có phương án bao gói được kiểm chứng; không tự giả định đường chéo là giải pháp cho mọi hàng.

Khi dùng công thức giới hạn kích thước, phải lưu công thức của chính dịch vụ đang chọn. Không có một công thức duy nhất áp dụng cho mọi mạng lưới. Công thức giả định trong ví dụ ở phần sau chỉ phục vụ bài tập, không phải thông số của một hãng vận chuyển thực tế.

### 3.3. Phân loại ràng buộc

| Nhóm | Ví dụ | Xử lý khi không đạt |
|---|---|---|
| Giới hạn tiếp nhận từng kiện | Khối lượng cả bì tối đa; cạnh dài nhất; chu vi quy đổi theo dịch vụ | Chặn bàn giao; đóng lại hoặc chọn dịch vụ khác đã được phép |
| Quy cách bảo vệ hàng | Không ghép SKU khác; không đặt tải lên mặt hộp; hướng đứng bắt buộc | Giữ đúng quy cách; không bỏ vật liệu bảo vệ để đạt cân nặng |
| Khả năng xử lý tại điểm nhận | Thiết bị cân, băng tải, khu nhận kiện cồng kềnh | Chọn luồng xử lý được phê duyệt, không đẩy sang luồng không đủ năng lực |
| Quy tắc giao nhận | Có hỗ trợ nhiều kiện; cho phép giao một phần; yêu cầu bằng chứng mỗi kiện | Chọn cấu trúc vận đơn và chính sách giao phù hợp trước xuất kho |
| Sức chở chuyến và tải điểm gom | Khối lượng tổng, thể tích chiếm chỗ, điều kiện xếp dỡ | Điều phối lại chuyến; chia kiện không tự giải quyết sức chở tổng |
| Chỉ tiêu tối ưu | Ít kiện, ít khoảng trống, ít lần thao tác, chi phí hợp lý | Chỉ tối ưu trong tập phương án đã thỏa các điều kiện bắt buộc |

Nếu một đơn vị hàng nguyên chiếc đã vượt giới hạn, hệ thống phải chỉ rõ dòng hàng đó. Không chia số lượng “0,5 chiếc” hoặc cắt hàng không được phép để làm cho phép tính đạt yêu cầu. Hướng xử lý là dịch vụ tiếp nhận phù hợp, quy cách chuyên biệt được duyệt hoặc thông báo không đủ điều kiện xử lý theo luồng hiện tại.

## 4. Đầu vào để lập phương án chia kiện

Trước khi đóng, cần có một ảnh chụp dữ liệu nghiệp vụ đủ ổn định. Bảng dưới đây là dữ liệu tối thiểu, không phải thiết kế cơ sở dữ liệu bắt buộc.

| Nhóm dữ liệu | Trường cần biết | Vì sao quan trọng |
|---|---|---|
| Nhu cầu xuất thực tế | Mã đơn, phiên bản đơn, dòng hàng, SKU, số lượng được phép xuất | Không đóng theo số lượng đã bị hủy hoặc chưa được giải phóng |
| Nhận diện hàng | Lô, hạn dùng hoặc sê-ri khi có yêu cầu | Truy ngược đúng đơn vị hàng khi kiện mất hoặc bị trả |
| Thuộc tính vật lý | Khối lượng, kích thước, đơn vị đo, trạng thái bao bì bán lẻ | Tránh trộn gram với kilogram, milimét với centimét |
| Quy cách đóng | Mã thùng, kích thước trong/ngoài, khối lượng bao bì, vật liệu chèn, cách xếp | Kiểm tra vừa thùng và kiểm tra giới hạn ngoài là hai việc khác nhau |
| Khả năng ghép | SKU được ghép, hướng đặt, số lớp tối đa, kiện riêng bắt buộc | Không chỉ giải bài toán thể tích |
| Dịch vụ | Phiên bản điều kiện, giới hạn từng kiện, hỗ trợ nhiều kiện, quy tắc đo | Phương án phải được đánh giá theo đúng bộ điều kiện đã chọn |
| Giao và thu hộ | Cho phép giao một phần hay không, cách phân bổ COD, phí ai trả | Không để tài xế tự quyết số tiền thu khi thiếu kiện |
| Trạng thái vận hành | Hàng đang ở bàn đóng, đã niêm phong hay đã bàn giao | Quyền sửa kế hoạch thay đổi theo vị trí và trách nhiệm hiện tại |

Dữ liệu khối lượng/kích thước thiếu không được coi là bằng không. Có thể cho lập bản nháp kèm cảnh báo, nhưng không giải phóng kiện dựa trên bản nháp chưa được xác minh.

Khi dùng dữ liệu cân đo, cần lưu người hoặc thiết bị ghi nhận, thời điểm, đơn vị đo và đối tượng được đo. Số cân của cả xe đẩy ba kiện không thể tự phân bổ đều thành khối lượng của từng kiện.

## 5. Đầu ra của một phương án có thể vận hành

Một phương án chia kiện phải cho phép nhân viên kho thực hiện và người kiểm nhận đối chiếu. Tối thiểu cần có:

- Mã phương án, phiên bản, đơn gốc và phiên bản đơn dùng làm đầu vào.
- Danh sách mã kiện dự kiến; phân bổ số lượng từng dòng hàng vào từng kiện.
- Quy cách thùng, cách xếp và yêu cầu bảo vệ của từng kiện.
- Khối lượng, kích thước dự kiến; các số đo thực tế khi đã đóng xong.
- Bộ điều kiện dịch vụ áp dụng và kết quả kiểm tra từng giới hạn.
- Liên kết vận đơn, tổng số kiện dự kiến của đợt bàn giao.
- Giá trị hàng, phân bổ COD nếu có, và nguyên tắc làm tròn được phê duyệt.
- Trạng thái phê duyệt, lý do thay đổi, người chịu trách nhiệm và bằng chứng liên quan.

Không dùng một trường ghi chú tự do như “3 kiện, đủ hàng” để thay cho bảng phân bổ. Khi thiếu một kiện, người vận hành cần biết chính xác hàng và tiền nào đang gắn với kiện thiếu.

### Bất biến số lượng

Với mỗi dòng hàng \(i\), tại thời điểm chốt phương án:

\[
\sum_{p\ thuộc\ phương\ án\ hiện\ hành}q_{i,p}=q_{i,được\ phép\ xuất}
\]

Mọi \(q_{i,p}\) phải phù hợp đơn vị quản lý; với hàng tính theo chiếc nguyên thì không được là số lẻ. Đồng thời, không được tồn tại hai phân bổ đang có hiệu lực cho cùng một số sê-ri.

Nếu chỉ xuất một phần đơn theo thỏa thuận, vế phải là số lượng được phép xuất **của đợt đó**, không tự thay bằng toàn bộ nhu cầu ban đầu. Phần chưa xuất phải có trạng thái riêng, không biến mất khỏi đơn.

## 6. Luồng nghiệp vụ từ đề xuất đến bàn giao

```mermaid
flowchart TD
    A["Chốt số lượng được phép xuất"] --> B["Lập bản nháp chia kiện"]
    B --> C["Kiểm tra số lượng và quy cách"]
    C --> D{"Phương án dự kiến hợp lệ?"}
    D -- Không --> B
    D -- Có --> E["Đóng hàng theo từng mã kiện"]
    E --> F["Cân đo thực tế và xác nhận hàng trong kiện"]
    F --> G{"Thực tế đạt điều kiện?"}
    G -- Không --> H["Giữ kiện và lập thay đổi có kiểm soát"]
    H --> B
    G -- Có --> I["Chốt phiên bản và phát hành nhãn có hiệu lực"]
    I --> J["Quét kiểm nhận từng kiện khi bàn giao"]
    J --> K["Đối chiếu dự kiến với thực nhận"]
```

Trong thực tế, hệ thống có thể cấp mã nội bộ và nhãn làm việc trước khi cân đo để tránh lẫn hàng. Điểm bắt buộc là phân biệt **nhãn làm việc/bản nháp** với **nhãn đủ điều kiện vận chuyển**. Có mã vạch không đồng nghĩa kiện đã được phép xuất kho.

| Mốc | Người/bộ phận chịu trách nhiệm chính | Điều kiện để đi tiếp | Bằng chứng nên giữ |
|---|---|---|---|
| Chốt nhu cầu | Điều phối đơn/kho | Số lượng xuất, dịch vụ và địa chỉ đã xác nhận | Phiên bản đơn và lệnh xuất |
| Lập phương án | Nhân viên đóng gói hoặc vai trò được phân quyền | Đủ dữ liệu vật lý và quy cách | Bảng phân bổ, bộ điều kiện áp dụng |
| Đóng thực tế | Nhân viên đóng gói | Đúng hàng, đúng kiện, đúng vật liệu | Nhật ký lấy/đưa hàng vào kiện; ảnh nếu quy trình yêu cầu |
| Cân đo và chốt | Vai trò xác nhận theo phân quyền kho | Mỗi kiện đạt mọi điều kiện bắt buộc | Số cân đo, người xác nhận, thời điểm |
| Bàn giao | Bên giao và bên nhận | Quét đúng các mã còn hiệu lực, xử lý chênh lệch rõ ràng | Danh sách kiện thực giao/nhận và xác nhận hai bên |
| Giao người nhận | Nhân viên giao | Chính sách giao một phần và thu tiền được hệ thống chỉ rõ | Bằng chứng giao từng kiện và ghi nhận tiền thu |

Không nên để trạng thái “đã chốt phương án” tự chuyển toàn bộ kiện sang “đã nhận tại điểm trung chuyển”. Hai trạng thái cần hai loại bằng chứng khác nhau.

## 7. Sản phẩm mẫu: từ một đơn đến ba kiện và kết quả giao

### 7.1. Dữ kiện và giả định

Tất cả mã, số tiền, kích thước và giới hạn dưới đây là **giả định phục vụ học tập**, không phải bảng điều kiện của một nhà vận chuyển thực tế. Các số đo dùng cm và kg; giá trị hàng dùng đồng Việt Nam.

Đơn **DH-248**, đợt xuất **DX-01**, đã được phép xuất đủ các mặt hàng thông thường sau:

| Dòng | Hàng | Số lượng | Khối lượng một đơn vị | Kích thước hộp bán lẻ | Giá trị một đơn vị | Thành tiền |
|---|---|---:|---:|---|---:|---:|
| A | Bộ khăn vải | 4 | 1,8 kg | 30 × 20 × 8 cm | 200.000 | 800.000 |
| B | Bộ khay cứng có hộp bán lẻ | 2 | 4,6 kg | 52 × 36 × 28 cm | 450.000 | 900.000 |
| C | Tập sổ giấy | 6 | 0,5 kg | 20 × 15 × 4 cm | 50.000 | 300.000 |
| **Tổng** | | **12 đơn vị** | **19,4 kg tịnh** | | | **2.000.000** |

Khối lượng đơn vị đã bao gồm hộp bán lẻ. Khối lượng thùng vận chuyển và vật liệu chèn được cộng thêm ở cấp kiện.

Dịch vụ giả định **DV-N**, phiên bản điều kiện **DV-N-v3**, áp dụng:

1. Mỗi kiện có khối lượng cả bì không quá **12 kg**.
2. Cạnh ngoài dài nhất \(L\) không quá **60 cm**.
3. Sắp các cạnh ngoài sao cho \(L\geq W\geq H\), yêu cầu \(G=L+2(W+H)\leq220\) cm.
4. Hỗ trợ một vận đơn nhiều kiện và giao một phần nếu người nhận chấp thuận; phải ghi nhận kết quả, COD theo từng kiện.
5. SKU B dùng **thùng riêng đã được duyệt**, mỗi thùng đúng một bộ B và không ghép SKU khác. Đây là quy cách bảo vệ hàng của tình huống.
6. Cước vận chuyển đã được người gửi trả trước; COD chỉ gồm giá trị hàng. Tổng COD là **2.000.000 đồng**.
7. Mỗi kiện phải đạt các điều kiện trên bằng số đo thực tế sau khi đóng, không chỉ bằng phép tính dự kiến.

### 7.2. Vì sao phương án hai kiện ban đầu không được dùng?

Đề xuất ban đầu là ghép hai bộ B vào một thùng, còn toàn bộ A và C vào thùng thứ hai. Nếu chỉ nhìn khối lượng hàng, hai bộ B nặng 9,2 kg nên có vẻ chưa đến 12 kg.

Giả sử thùng ghép B có kích thước ngoài **60 × 56 × 40 cm**, cả bì **10,3 kg**. Khi đó:

\[
G=60+2(56+40)=252\ cm>220\ cm
\]

Kiện này đạt giới hạn khối lượng và cạnh dài nhất nhưng không đạt giới hạn \(G\). Nó còn vi phạm quy cách “mỗi bộ B một thùng riêng”. Hai lý do độc lập đều phải được ghi nhận; đạt một điều kiện không bù được điều kiện còn lại.

Không xử lý bằng cách khai kích thước nhỏ hơn, bỏ vật liệu chèn hoặc in hai nhãn cho một thùng. Cần thay phương án vật lý thực sự.

### 7.3. Phương án ba kiện được đề xuất

| Kiện | Phân bổ hàng | Khối lượng hàng | Bao bì thêm | Cả bì dự kiến | Kích thước ngoài dự kiến |
|---|---|---:|---:|---:|---|
| KH-248-01 | B: 1 bộ | 4,6 kg | 0,8 kg | 5,4 kg | 56 × 40 × 32 cm |
| KH-248-02 | B: 1 bộ | 4,6 kg | 0,8 kg | 5,4 kg | 56 × 40 × 32 cm |
| KH-248-03 | A: 4 bộ; C: 6 tập | 10,2 kg | 0,8 kg | 11,0 kg | 56 × 40 × 36 cm |
| **Tổng** | **A: 4; B: 2; C: 6** | **19,4 kg** | **2,4 kg** | **21,8 kg** | Không cộng các cạnh để tạo “kích thước đơn” |

Kiện 01 và 02 dùng thùng riêng đúng quy cách SKU B. Với kiện 03, giả sử thùng có kích thước trong **52 × 37 × 33 cm** và quy cách xếp sau đã được bộ phận có trách nhiệm xác nhận là bảo vệ được hàng:

- Bốn bộ A xếp thành hai bộ trên một lớp, hai lớp, tạo khối bao **40 × 30 × 16 cm**.
- Sáu tập C xếp hai tập trên một lớp, ba lớp, tạo khối bao **30 × 20 × 12 cm**.
- Khối C được đặt lên khối A theo hướng cho phép, tạo bao chung **40 × 30 × 28 cm**, phần còn lại dùng cho chèn và thao tác theo quy cách.

Phép mô tả này chỉ chứng minh bố trí giả định có thể nằm trong kích thước trong đã cho. Việc chấp nhận bảo vệ, lực nén và vật liệu chèn dựa trên quy cách đã duyệt; BA không tự thay thế thử nghiệm bao gói bằng một phép nhân thể tích.

Kiểm tra giới hạn ngoài:

| Kiện | Cả bì ≤ 12 kg | Cạnh dài nhất ≤ 60 cm | Phép tính G | G ≤ 220 cm | Quy cách ghép |
|---|---|---|---|---|---|
| 01 | 5,4: đạt | 56: đạt | 56 + 2 × (40 + 32) = 200 | Đạt | Một bộ B riêng: đạt |
| 02 | 5,4: đạt | 56: đạt | 56 + 2 × (40 + 32) = 200 | Đạt | Một bộ B riêng: đạt |
| 03 | 11,0: đạt | 56: đạt | 56 + 2 × (40 + 36) = 208 | Đạt | A và C được phép ghép: đạt |

Phương án ba kiện là phương án hợp lệ của ví dụ. Với quy tắc mỗi B bắt buộc một thùng riêng và không ghép hàng khác, hai bộ B đã chiếm hai kiện; A và C còn lại cần ít nhất một kiện nữa. Vì A và C xếp được trong một kiện hợp lệ, ba kiện cũng là số kiện ít nhất **trong các giả định này**. Không mang kết luận tối ưu đó sang đơn khác hoặc quy cách khác.

### 7.4. Chốt thực tế trước xuất kho

Giả sử cân đo thực tế xác nhận đúng các thông số trong bảng và kiểm hàng không có chênh lệch. Phương án **PA-DH248-v1** được chốt, vận đơn **VD-248** liên kết ba mã kiện. Danh sách bàn giao ghi đủ cả ba, không chỉ “VD-248, số lượng 1”.

Các kiểm tra tổng hợp:

- Số lượng phân bổ: A = 4; B = 2; C = 6, bằng số lượng được phép xuất.
- Giá trị hàng: 800.000 + 900.000 + 300.000 = 2.000.000 đồng.
- Tổng khối lượng cả bì: 5,4 + 5,4 + 11,0 = 21,8 kg; đây là dữ liệu đầu vào điều phối chuyến, không phải “một kiện 21,8 kg”.
- Số kiện được kỳ vọng tại mỗi lần bàn giao: ba mã cụ thể còn hiệu lực.

Nếu mới cân xong hai kiện, trạng thái của kiện thứ ba vẫn chưa đủ điều kiện. Không lấy trung bình \(21,8/3\) rồi kết luận từng kiện đều dưới 12 kg.

### 7.5. Bộ quy tắc đầu-cuối của hồ sơ PA-DH248-v1

Bảng sau nối phương án vật lý ở trên với kết quả bàn giao và giao nhận. Đây là sản phẩm nghiệp vụ mẫu có thể dùng để đối chiếu yêu cầu và thiết kế ca kiểm thử; không phải thông số mặc định của nhà vận chuyển.

| Mã quy tắc | Dữ kiện hoặc điều kiện | Kết quả cần ghi nhận và điều kiện đi tiếp |
|---|---|---|
| Q01 — Khóa đầu vào | DH-248, DX-01, A: 4; B: 2; C: 6; DV-N-v3 | PA-DH248-v1 chỉ được chốt khi phân bổ đúng các lượng này và không có sê-ri đang phân bổ trùng |
| Q02 — Kiểm từng kiện | 01 và 02: mỗi kiện B: 1, 5,4 kg, 56 × 40 × 32 cm; 03: A: 4 và C: 6, 11,0 kg, 56 × 40 × 36 cm | Lưu số đo thực tế; G lần lượt 200, 200, 208 cm; chỉ phát hành nhãn vận chuyển khi từng kiện đồng thời đạt cân, cạnh dài, G và quy cách |
| Q03 — Bàn giao đủ | Ba mã KH-248-01, KH-248-02, KH-248-03 còn hiệu lực, từng mã có xác nhận nhận của bên nhận | VD-248 thực nhận 3/3; chuyển trách nhiệm từng kiện theo xác nhận, không theo số bản tin |
| Q04 — Bàn giao thiếu | Chỉ 01 và 03 có xác nhận nhận | Thực nhận 2/3, thiếu 02; giữ ngoại lệ về vị trí và trách nhiệm của 02, không chuyển cả vận đơn sang nhận đủ |
| Q05 — Kết quả giao | Người nhận chấp thuận nhận 01 và 03, từ chối 02; có bằng chứng xác định từng mã | 01 và 03 đã giao, đơn giao một phần; 02 giao không thành công, chưa phải đã hoàn; phải thu 1.550.000 đồng |
| Q06 — Quyết toán lượt giao | Thực thu được xác minh 1.550.000 đồng; thực nộp 1.540.000 đồng | Mở thiếu nộp 10.000 đồng; giữ 450.000 đồng của 02 ở phần chưa giao, không bù trừ để cân sổ |
| Q07 — Thay đổi hoặc sự kiện cũ | Kiện 03 vượt cạnh dài, hoặc mã cũ bị quét sau khi đã đóng lại | Giữ kiện vượt giới hạn; thay đổi có phê duyệt và quan hệ mã thay thế. Sự kiện tham chiếu mã cũ không khôi phục lượng hàng/COD; xác minh vật lý trước khi kết luận |

Diễn biến hợp lệ của nhánh chính là: chốt đầu vào → ba kiện được cân đo đạt → bàn giao thực nhận 3/3 → giao thành công 01 và 03 → đối soát khoản thu của hai kiện. Hồ sơ vẫn còn hai việc mở: xử lý kiện 02 trong luồng hoàn và xác minh khoản thiếu nộp 10.000 đồng. Không được coi “đã kết thúc lượt giao” đồng nghĩa đã đóng mọi nghĩa vụ hàng và tiền.

### 7.6. Vì sao thiết kế hồ sơ như vậy?

1. **Tách quyết định vật lý khỏi quyết định thương mại:** phân bổ A/B/C bảo toàn nhu cầu DH-248; mã kiện giúp truy trách nhiệm với từng phần hàng mà không tạo ba đơn mua mới.
2. **Khóa phiên bản điều kiện và dùng phép kiểm đồng thời:** DV-N-v3 giải thích được cả việc loại hai kiện ban đầu lẫn việc giữ một kiện 62 cm dù G đạt; không cho điều kiện này bù điều kiện kia.
3. **Dùng mã kiện và bằng chứng thay cho tổng số:** danh sách ba mã phát hiện thiếu đúng kiện 02, còn đếm ba lượt quét có thể bị đánh lừa bởi bản tin gửi lại.
4. **Gắn COD với nội dung và kết quả giao:** 450.000 / 450.000 / 1.100.000 bảo toàn tổng 2.000.000 đồng và xác định được 1.550.000 phải thu khi giao một phần; không phải đoán lại ở hiện trường.
5. **Giữ lịch sử thay thế và nghĩa vụ còn mở:** nhánh vượt kích thước, nhãn cũ ngoại tuyến và thiếu nộp đều có kết quả xử lý riêng. Nhờ vậy, đóng lại hàng hoặc nhận bản tin muộn không âm thầm làm tăng hàng, tiền hay thay đổi trách nhiệm.

## 8. Quy tắc lựa chọn phương án và giải thích kết quả

Không nhất thiết phải xây một thuật toán tối ưu phức tạp để bắt đầu. Điều quan trọng là cách lựa chọn có thể được kiểm chứng và không vi phạm quy tắc vận hành.

Một trình tự quyết định thực dụng:

1. Loại các dịch vụ không nhận được hàng nguyên chiếc hoặc không đáp ứng yêu cầu giao.
2. Tách trước các dòng bắt buộc kiện riêng hoặc có quy cách không ghép chung.
3. Tạo các nhóm hàng còn lại theo khả năng ghép và bố trí được phê duyệt.
4. Chọn thùng dự kiến, tính khối lượng cả bì, kiểm tra kích thước ngoài.
5. So sánh các phương án hợp lệ theo tiêu chí được giao: số kiện, chi phí, thao tác, bảo vệ và khả năng giao nhận.
6. Đóng thử/đóng thực tế, cân đo và chốt kết quả; nếu sai thì quay lại phương án.

Trong hồ sơ quyết định, nên lưu lý do loại phương án, không chỉ lưu phương án thắng. Ví dụ: “PA-02 bị loại vì G = 252 > 220 cm và vi phạm thùng riêng SKU B” giúp giải thích tại sao hệ thống không chọn ít kiện hơn.

### Không đánh đồng số kiện ít nhất với phương án tốt nhất

Giảm một kiện có thể làm kiện còn lại sát giới hạn, khó xếp dỡ, dễ hư hại hoặc tăng khả năng phải đóng lại. Nếu doanh nghiệp chọn phương án có khoảng dự phòng, phải mô tả đó là chính sách vận hành nào, không giả mạo nó thành giới hạn của nhà vận chuyển.

Tương tự, nếu tính cước dựa trên khối lượng quy đổi thể tích, cần dùng đúng quy tắc và hệ số của dịch vụ đang chọn. Khối lượng tính cước không thay thế khối lượng thực để kiểm tra tải kiện. Bài này không giả định một hệ số quy đổi chung và không dùng chi phí để bỏ qua điều kiện tiếp nhận bắt buộc.

## 9. Thay đổi sau cân đo hoặc sau khi chốt

### 9.1. Cân đo thực tế vượt dự kiến

Giả sử kiện 03 có khối lượng đúng nhưng kích thước thực đo thành **62 × 40 × 36 cm** do dùng nhầm thùng. Ta có:

- Cạnh dài nhất 62 > 60 cm: không đạt.
- G = 62 + 2 × (40 + 36) = 214 cm: đạt.

Kết luận vẫn là **không đủ điều kiện bàn giao**. Không được cho qua vì G đạt hoặc vì kiện dưới 12 kg.

Hướng xử lý được phép có thể là đóng lại bằng thùng đúng quy cách hoặc chọn một dịch vụ khác đủ điều kiện và đã được chấp thuận về chi phí, giao nhận. Nếu đổi dịch vụ làm thay đổi quyền lợi, giá hoặc thời gian cam kết, cần áp dụng đúng quy trình phê duyệt trước khi xuất.

### 9.2. Sửa số đo khác với chia lại hàng

Nếu chỉ nhập nhầm số đo, sửa theo bằng chứng cân đo và lưu lịch sử chỉnh sửa. Nếu mở kiện, chuyển hàng hoặc đổi số kiện, đó là thay đổi phương án vật lý, phải có kiểm đếm và xử lý nhãn tương ứng.

Ví dụ, do kiểm tra phát hiện quy cách mới không cho đặt C lên A, kho cần chia kiện 03 thành hai kiện mới. Phải thực hiện một thay đổi có kiểm soát:

1. Giữ kiện 03 tại khu vực được phép, xác nhận ai đang giữ trách nhiệm.
2. Mở kiểm, ghi nhận đầy đủ A: 4 và C: 6 cùng tình trạng hàng.
3. Lập phiên bản phương án mới, chuyển phân bổ từ kiện cũ sang các kiện thay thế.
4. Cân đo và chốt từng kiện mới; tổng phân bổ toàn đợt vẫn không đổi.
5. Vô hiệu nhãn vận chuyển của kiện 03, liên kết rõ “được thay bằng” các mã kiện mới.
6. Cập nhật số kiện kỳ vọng và phân bổ COD trước lần bàn giao kế tiếp.

Mã kiện cũ không được tái sử dụng cho một nội dung khác mà không có quy tắc nhận diện rõ ràng. Cách an toàn về truy vết là cấp mã thay thế và giữ quan hệ nguồn–đích. Không xóa lịch sử kiện cũ hoặc để cả kiện cũ và kiện mới cùng mang lượng hàng/COD đang có hiệu lực.

Nếu hàng đã bàn giao sang đối tác, nhân viên kho không còn quyền âm thầm sửa nội dung kiện trên hệ thống. Phải xác nhận vị trí, bên đang chịu trách nhiệm và tổ chức thay đổi tại điểm được phép với bằng chứng bàn giao lại hoặc kiểm nhận phù hợp.

## 10. Nhật ký quét mã và chuyển trạng thái

Một mô hình trạng thái tối thiểu có thể là:

**Dự kiến → Đang đóng → Chờ xác minh → Sẵn sàng bàn giao → Đã bàn giao → Đang giao → Đã giao / Giao không thành công / Đang hoàn.**

Đây là mô hình học tập; triển khai thực tế có thể chi tiết hơn. Điểm cốt lõi là mỗi chuyển trạng thái phải gắn với đúng đối tượng và bằng chứng.

| Sự kiện | Điều kiện có ý nghĩa nghiệp vụ | Tác động được phép |
|---|---|---|
| Xác nhận đóng xong | Đúng phân bổ hiện hành, đủ hàng, bao bì đạt | Đưa kiện sang chờ xác minh; chưa tự giao cho bên nhận |
| Xác nhận cân đo | Có số đo thực tế hợp lệ theo bộ điều kiện | Cho phép sẵn sàng bàn giao nếu mọi kiểm tra khác đạt |
| Quét nhận tại bàn giao | Mã kiện còn hiệu lực, đúng bên/điểm nhận, đúng danh sách | Ghi nhận đã nhận chính kiện đó và chuyển trách nhiệm tương ứng |
| Quét giao thành công | Có kết quả và bằng chứng giao phù hợp từng kiện | Cập nhật kiện đã giao; chỉ tổng hợp đơn khi đủ điều kiện |
| Vô hiệu kiện do đóng lại | Có thay đổi được duyệt và kiểm soát hàng | Ngừng sử dụng mã cũ, giữ lịch sử và liên kết mã thay thế |

### 10.1. Quét trùng

Nếu thiết bị gửi lại cùng một sự kiện do chưa nhận phản hồi, hệ thống cần nhận diện đó là bản gửi lại, không thêm một kiện vào tổng nhận. Mã sự kiện, mã kiện, loại thao tác và điểm nghiệp vụ giúp xác định sự kiện duy nhất theo thiết kế đã thống nhất.

Không nên chỉ coi “cùng mã kiện trong cùng một phút” là trùng. Một kiện có thể được quét hợp lệ ở hai công đoạn khác nhau trong khoảng đó. Quy tắc loại trùng phải phân biệt gửi lại cùng một thao tác với một thao tác mới thực sự.

### 10.2. Sự kiện đến sai thứ tự

Kết quả “đã nhận tại điểm trung chuyển” có thể tới hệ thống trước bản tin “đã bàn giao từ kho” do đường truyền chậm. Không được chỉ lấy bản tin đến cuối cùng để ghi đè trạng thái hiện tại.

Cần giữ cả thời điểm xảy ra và thời điểm nhận sự kiện, đối tượng, nơi quét và bằng chứng. Sự kiện muộn có thể bổ sung lịch sử hoặc đi vào hàng đợi kiểm tra; nó không tự lùi một kiện đã giao về “đang đóng”. Nếu các sự kiện mâu thuẫn về trách nhiệm hoặc vị trí, phải tạo ngoại lệ để xác minh thay vì suy đoán rằng thứ tự đến chính là thứ tự vận hành.

### 10.3. Mất kết nối

Trước khi hỗ trợ quét ngoại tuyến, doanh nghiệp cần quyết định rõ thao tác nào được làm khi không kiểm tra được phiên bản mới nhất. Ví dụ trong bài này, thiết bị có thể ghi nhận quét vào danh sách tạm, nhưng chưa được tự coi một mã kiện đã vô hiệu là hợp lệ.

Khi kết nối lại:

- Giữ nguyên mã sự kiện và thời điểm thao tác ban đầu để xử lý gửi lại.
- Đối chiếu mã kiện với phương án hiện hành và trạng thái nhãn.
- Không tự khôi phục phân bổ của phương án cũ hoặc cộng lại COD đã chuyển sang kiện mới.
- Hiển thị kết quả được chấp nhận hoặc cần xác minh cho người vận hành.
- Nếu nghi ngờ kiện vật lý đã rời kho bằng nhãn cũ, cần xử lý ngoại lệ thực tế; bỏ bản tin lỗi không làm cho kiện tự quay về.

## 11. Giao một phần và đối soát COD theo kiện

### 11.1. Phân bổ tiền trước khi giao

Với các giả định của DH-248, COD phân bổ theo giá trị hàng trong kiện, cước đã trả trước:

| Kiện | Giá trị hàng/COD phải thu khi giao kiện | Thành phần |
|---|---:|---|
| KH-248-01 | 450.000 | B: 1 bộ |
| KH-248-02 | 450.000 | B: 1 bộ |
| KH-248-03 | 1.100.000 | A: 800.000; C: 300.000 |
| **Tổng** | **2.000.000** | Bằng COD của đợt xuất |

Không chia đều 2.000.000 cho ba kiện chỉ vì có ba mã kiện. Với đơn có giảm giá, phí hoặc khoản đã trả trước, phải có quy tắc phân bổ đã được phê duyệt và xử lý phần dư làm tròn sao cho tổng vẫn đúng. Không áp dụng bảng trên ngoài những giả định đã nêu.

Nếu chính sách là giao đủ bộ, không cho giao một phần, tài xế không được tự áp dụng phép thu theo từng kiện. Hệ thống phải thể hiện chính sách đó trước lúc giao và ngăn kết quả trái chính sách.

### 11.2. Diễn biến giao một phần

Giả sử người nhận chấp thuận nhận kiện 01 và 03, từ chối kiện 02. Có bằng chứng riêng cho hai kiện giao thành công; kiện 02 được ghi nhận từ chối và đưa vào luồng hoàn theo quy định.

Kết quả phải là:

- Kiện 01: đã giao, COD phải thu 450.000 đồng.
- Kiện 03: đã giao, COD phải thu 1.100.000 đồng.
- Kiện 02: giao không thành công, chưa thu 450.000 đồng, chưa được coi là đã hoàn về kho.
- Đơn: giao một phần theo quy tắc của tình huống, không phải đã giao đủ.
- COD phải thu của phần đã giao: **1.550.000 đồng**, không phải toàn bộ 2.000.000 đồng.

Một ảnh ký nhận chung chỉ đủ nếu quy trình chấp nhận ảnh đó và nội dung nhận diện rõ **hai mã kiện đã nhận**. Nếu chỉ thấy mã đơn, không xác định được người nhận đã nhận kiện 02 hay chưa; cần bổ sung bằng chứng theo quy trình.

### 11.3. Chênh lệch thu và nộp

Nếu bằng chứng thu tiền hợp lệ cho thấy đã thu đủ 1.550.000 đồng nhưng bảng kê nộp chỉ có **1.540.000 đồng**, có chênh lệch thiếu nộp **10.000 đồng**. Phải phân biệt:

| Chỉ tiêu | Số tiền | Ý nghĩa |
|---|---:|---|
| COD toàn đợt xuất | 2.000.000 | Tổng nghĩa vụ theo đơn trước kết quả giao |
| COD phần giao thành công | 1.550.000 | Số phải thu theo hai kiện đã giao |
| Tiền thực thu có bằng chứng | 1.550.000 | Số thu được xác nhận trong tình huống |
| Tiền thực nộp theo bảng kê | 1.540.000 | Số đối tác/nhân viên đã nộp được ghi nhận |
| Chênh lệch thu–nộp | 10.000 | Khoản cần đối soát, không tự trừ vào kiện bị từ chối |
| COD gắn với kiện chưa giao | 450.000 | Không phải tiền thiếu nộp của lượt giao này |

Nếu chỉ có bản ghi “thu 1.550.000” nhưng chưa đủ bằng chứng, không được khẳng định tiền đã thực thu. Khi đó cần mở ngoại lệ xác minh khoản thu, khác với kết luận thiếu nộp đã có bằng chứng ở trên.

Một sự kiện thu tiền gửi lại không tạo thêm tiền thực thu. Bảng kê cần liên kết giao dịch thu duy nhất, mã kiện/phần nghĩa vụ và lượt đối soát; không cộng tiền bằng cách đếm số lần xuất hiện của trạng thái “đã thu”.

## 12. Các ngoại lệ cần có cách xử lý rõ ràng

| Ngoại lệ | Chặn hoặc cảnh báo ở đâu? | Hành động nghiệp vụ | Không được làm |
|---|---|---|---|
| Thiếu khối lượng một SKU | Khi lập nháp, bắt buộc xác minh trước chốt | Cân mẫu/đơn vị theo quy trình hoặc xác nhận dữ liệu hợp lệ | Coi khối lượng bằng 0 |
| Kiện đạt cân nặng nhưng quá cạnh dài | Cân đo hoàn tất | Đóng lại hoặc chọn dịch vụ đủ điều kiện | Cho qua vì tổng G vẫn đạt |
| Cả đơn đủ hàng nhưng một kiện sai phân bổ | Kiểm hàng trước niêm phong | Kiểm đếm, sửa phương án được phép và cập nhật nhãn | Giữ bảng phân bổ sai vì tổng đơn không đổi |
| Mất nhãn một kiện | Trước bàn giao | Nhận diện vật lý, xác minh nội dung và in lại có kiểm soát | Tự lấy nhãn của kiện khác dán vào |
| Đã quét hai trên ba kiện tại bàn giao | Đối chiếu bàn giao | Ghi hai kiện thực nhận; giữ phần thiếu để xác minh theo quy trình | Đánh dấu vận đơn đã nhận đủ |
| Quét mã kiện cũ sau đóng lại | Mọi điểm nhận có kiểm tra hiệu lực | Giữ/đánh dấu ngoại lệ, xác minh hàng thực tế và phiên bản | Khôi phục mã cũ để làm cho lượt quét thành công |
| Đổi đơn sau khi đóng | Trước phát hành lại phương án | So sánh phiên bản, kiểm hàng và thu hồi nhãn cũ nếu cần | Tự giữ nguyên nội dung đã đóng khi khách đã hủy hàng |
| Hàng hư khi mở đóng lại | Tại điểm kiểm lại | Ghi tình trạng và trách nhiệm, xử lý số lượng được phép xuất | Giấu chênh lệch bằng cách giảm số lượng trong đơn gốc |
| Giao một phần trái chính sách | Khi nhập kết quả giao | Chặn kết thúc thông thường, mở ngoại lệ và hướng dẫn xử lý | Tự chia tiền thu theo cảm tính |
| Thu đủ nhưng nộp thiếu | Đối soát tiền | Xác minh bảng kê và giao dịch, xử lý khoản chênh lệch | Trừ vào giá trị kiện đang hoàn để cân sổ |

## 13. Tiêu chí nghiệm thu theo hành vi vận hành

Các tiêu chí dưới đây dùng dữ kiện DH-248; triển khai thực tế cần gắn đúng bộ điều kiện và phân quyền của doanh nghiệp.

### AC01 — Bảo toàn phân bổ

**Cho trước** đợt xuất A: 4, B: 2, C: 6. **Khi** người dùng chốt phương án chỉ phân bổ C: 5, hoặc phân bổ trùng một bộ B vào hai kiện. **Thì** hệ thống không cho chốt, chỉ rõ dòng hàng và chênh lệch; không tự tăng/giảm nhu cầu để hợp lệ hóa phương án.

### AC02 — Mọi điều kiện phải đồng thời đạt

**Cho trước** kiện có cả bì 10,3 kg, kích thước 60 × 56 × 40 cm theo DV-N-v3. **Khi** xác minh điều kiện xuất. **Thì** kết quả không đạt do G = 252 cm, dù cân nặng và cạnh dài nhất đạt. Lý do vi phạm thùng riêng của B cũng được thể hiện nếu có hai bộ B trong kiện.

### AC03 — Không chốt bằng dữ liệu dự kiến

**Cho trước** ba kiện đã có kích thước dự kiến, nhưng kiện 03 chưa có số đo thực tế. **Khi** yêu cầu giải phóng cả ba kiện. **Thì** kiện 03 không được đưa vào danh sách đủ điều kiện bàn giao; giao diện chỉ rõ thiếu bằng chứng nào.

### AC04 — Cạnh dài vượt giới hạn

**Cho trước** kiện 03 thực đo 62 × 40 × 36 cm, khối lượng 11,0 kg. **Khi** kiểm tra. **Thì** kiện bị giữ vì 62 > 60 cm; G = 214 cm không làm thay đổi kết luận. Số đo thực tế và lý do giữ được lưu.

### AC05 — Bàn giao không đủ kiện

**Cho trước** danh sách kỳ vọng ba mã kiện còn hiệu lực. **Khi** điểm nhận quét chỉ 01 và 03. **Thì** hệ thống thể hiện thực nhận hai trên ba, ghi thiếu 02 và không tự đánh dấu nhận đủ VD-248. Trách nhiệm đối với kiện thiếu không được chuyển chỉ bằng phép tổng hợp mã vận đơn.

### AC06 — Gửi lại cùng sự kiện quét

**Cho trước** sự kiện nhận kiện 01 đã được chấp nhận. **Khi** thiết bị gửi lại đúng mã sự kiện do mất phản hồi. **Thì** hệ thống trả kết quả nhất quán, chỉ có một lần nhận nghiệp vụ; tổng nhận không tăng từ hai lên ba bằng cách đếm bản tin trùng.

### AC07 — Đóng lại và sự kiện ngoại tuyến cũ

**Cho trước** kiện cũ đã vô hiệu, lượng hàng/COD đã chuyển sang mã thay thế ở phiên bản mới. **Khi** đồng bộ một lượt quét ngoại tuyến tham chiếu mã cũ. **Thì** hệ thống không khôi phục phân bổ hoặc tạo nghĩa vụ thu mới; ghi nhận ngoại lệ để đối chiếu kiện vật lý và lịch sử.

### AC08 — Sự kiện muộn không làm lùi trạng thái

**Cho trước** kiện đã giao có bằng chứng hợp lệ. **Khi** bản tin cân đo cũ đến muộn. **Thì** lịch sử có thể được bổ sung sau kiểm tra nhưng trạng thái không tự lùi về chờ xác minh; mâu thuẫn nếu có được chuyển xử lý riêng.

### AC09 — Giao một phần và tiền phải thu

**Cho trước** chính sách cho phép giao một phần, COD 01 = 450.000, 02 = 450.000, 03 = 1.100.000. **Khi** chỉ 01 và 03 được giao có bằng chứng, 02 bị từ chối. **Thì** đơn thể hiện giao một phần, COD phải thu của phần đã giao là 1.550.000; không đánh dấu kiện 02 đã giao hoặc đã hoàn về kho.

### AC10 — Chênh lệch tiền không bị che bằng trạng thái kiện

**Cho trước** thu có bằng chứng 1.550.000 đồng, nộp 1.540.000 đồng. **Khi** đối soát. **Thì** tạo chênh lệch thiếu nộp 10.000 đồng; 450.000 đồng gắn với kiện chưa giao được phân loại riêng. Gửi lại giao dịch thu cũ không làm tổng thu tăng thêm.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Chia tổng khối lượng đơn cho số kiện rồi kết luận tất cả đều đạt | Trung bình che mất một kiện quá tải; thiếu bằng chứng cân riêng | Lưu cả bì thực đo cho từng mã kiện, kiểm mỗi mã với giới hạn dịch vụ và giữ kiện chưa đo |
| 2 | Thấy tổng thể tích hàng nhỏ hơn thùng là cho phép ghép | Hàng có thể không xếp vừa theo hướng cho phép hoặc không còn khoảng chèn | Gắn phân bổ với quy cách bố trí đã duyệt; kiểm kích thước trong để xếp và kích thước ngoài để vận chuyển |
| 3 | Kiện nhẹ hơn giới hạn nên bỏ qua cạnh dài hoặc G | Điều kiện độc lập bị coi là thay thế nhau; kiện có thể bị từ chối ở điểm nhận | Đánh giá đồng thời khối lượng, từng giới hạn kích thước và quy cách ghép, hiển thị từng lý do không đạt |
| 4 | Mở kiện chuyển hàng nhưng chỉ sửa ghi chú “thêm một thùng” | Nhãn và bảng phân bổ lệch thực tế; cả mã cũ và mới có thể mang cùng hàng/COD | Tạo phiên bản có kiểm đếm, chuyển phân bổ, vô hiệu nhãn cũ và cập nhật danh sách bàn giao theo mã thay thế |
| 5 | Đếm ba bản tin quét thành ba kiện nhận | Thiết bị gửi lại khiến hệ thống nhận đủ giả và chuyển trách nhiệm nhầm | Đối chiếu tập mã kiện kỳ vọng với sự kiện nghiệp vụ duy nhất; gửi lại E01 phải trả kết quả cũ, không cộng kiện |
| 6 | Nhận bản tin cũ sau cùng rồi ghi đè trạng thái đã giao | Nhầm thứ tự nhận dữ liệu với thứ tự vận hành, làm lùi trạng thái và sai trách nhiệm | Giữ thời điểm xảy ra/tiếp nhận, kiểm bằng chứng và tính hợp lệ chuyển trạng thái; mâu thuẫn đi vào ngoại lệ |
| 7 | Chia đều COD cho mọi kiện hoặc thu đủ đơn khi giao một phần | Giá trị hàng mỗi kiện khác nhau; người nhận có thể bị thu quá và đối soát không khớp | Chốt COD theo chính sách và nội dung từng kiện trước xuất; chỉ áp dụng giao một phần nếu được phép và có bằng chứng |
| 8 | Lấy tiền kiện từ chối bù vào thiếu nộp | Trộn nghĩa vụ chưa phát sinh thu với tiền đã thu nhưng chưa nộp; che mất khoản phải xử lý | Tách COD phần đã giao, thực thu đã xác minh, thực nộp và COD phần chưa giao thành các chỉ tiêu riêng |

## Bài thực hành

Các bài dưới đây là những nhánh độc lập với dữ kiện giả định riêng; không cộng dồn thay đổi của bài trước vào bài sau. Hàng đều là hàng thông thường, không nguy hiểm.

### Bài thực hành 1 — Tìm lỗi của phương án “nhẹ là đủ”

Đợt xuất DH-248 gồm A: 4 bộ khăn, B: 2 bộ khay, C: 6 tập sổ. Dịch vụ yêu cầu cả bì mỗi kiện ≤ 12 kg, cạnh dài nhất L ≤ 60 cm, G = L + 2(W + H) ≤ 220 cm. Mỗi B bắt buộc đóng một thùng riêng, không ghép SKU khác. Nhân viên đề xuất:

- Kiện X: hai bộ B; cả bì 10,3 kg; kích thước ngoài 60 × 56 × 40 cm.
- Kiện Y: toàn bộ A và C; cả bì 11,0 kg; kích thước ngoài 56 × 40 × 36 cm. Cách xếp A và C đã được duyệt về bảo vệ.
- Quy cách thay thế đã duyệt cho một B: cả bì 5,4 kg; ngoài 56 × 40 × 32 cm.

Nhân viên kết luận: “Cả hai đều dưới 12 kg, vậy phương án đạt”. Hãy lập kết quả đánh giá và phương án sửa:

1. Kiểm tra bảo toàn số lượng và các giới hạn của từng kiện.
2. Nêu các lý do độc lập để chấp nhận hoặc từ chối phương án.
3. Đề xuất cách sửa, giữ nguyên tổng hàng và không nới điều kiện dịch vụ; nêu bằng chứng còn cần trước xuất.

### Bài thực hành 2 — Phát hiện thay đổi vật lý sau chốt

Một đợt xuất đã chốt ba kiện: 01 chứa B: 1, COD 450.000 đồng; 02 chứa B: 1, COD 450.000 đồng; 03 chứa A: 4 và C: 6, COD 1.100.000 đồng. Tổng hàng A: 4, B: 2, C: 6, tổng COD 2.000.000 đồng. Chưa kiện nào bàn giao. Giới hạn dịch vụ là cả bì ≤ 12 kg, L ≤ 60 cm và G = L + 2(W + H) ≤ 220 cm. Tại kiểm tra cuối, kiện 03 thực tế dùng thùng ngoài 62 × 40 × 36 cm, cả bì 11,3 kg; hệ thống vẫn ghi 56 × 40 × 36 cm và 11,0 kg. Số lượng hàng đúng.

1. Lập kết luận đủ/không đủ điều kiện xuất, kèm các phép tính liên quan.
2. Xác định có được sửa số đo thực tế về số đang có trên hệ thống để tiếp tục không và giải thích.
3. Liệt kê hồ sơ cần lưu nếu đổi về thùng đúng quy cách nhưng giữ nguyên phân bổ vào kiện 03; sau đó chỉ ra dữ liệu phải cập nhật thêm nếu tách 03 thành hai mã kiện mới. Không cần tự đặt kích thước mới khi chưa có dữ liệu thùng.

### Bài thực hành 3 — Đối chiếu kiện và tiền khi bản tin bị gửi lại

Một đơn có đúng ba kiện còn hiệu lực 01, 02, 03; COD theo kiện lần lượt 450.000, 450.000, 1.100.000 đồng, cước đã trả trước. Chính sách cho phép giao một phần nếu người nhận đồng ý. Không có thay đổi số kiện hoặc phân bổ. Nhật ký ghi:

- Điểm nhận đã xác nhận đủ 01, 02, 03 bằng ba sự kiện riêng.
- Do mất mạng, sự kiện nhận 01 được gửi lại cùng mã sự kiện sau khi đã có phản hồi thành công.
- Người nhận nhận 01 và 03, từ chối 02; có bằng chứng phù hợp theo từng mã và chưa có bằng chứng hoàn kho đối với 02.
- Nhật ký thu có một giao dịch duy nhất được xác minh 1.550.000 đồng; bản tin của giao dịch này xuất hiện hai lần do gửi lại.
- Bảng kê nộp ghi 1.540.000 đồng.
- Sau đó hệ thống mới nhận một bản tin cân đo cũ của kiện 03.

Lập kết quả đối chiếu, gồm:

1. Số kiện nhận duy nhất tại điểm trung chuyển, trạng thái từng kiện và trạng thái đơn.
2. COD phải thu phần giao thành công, thực thu, thực nộp và khoản chênh lệch; phân loại riêng 450.000 đồng của kiện 02.
3. Quyết định xử lý bản tin cân đo muộn và bằng chứng cần giữ để bảo vệ lịch sử giao.

### Bài thực hành 4 — Thiết kế hồ sơ chia kiện và kiểm soát mã thay thế

Đợt xuất DH-614 có T: 5 bộ khăn, mỗi bộ 1,6 kg và 120.000 đồng; S: 4 tập sổ, mỗi tập 0,8 kg và 50.000 đồng. Không giảm giá, cước trả trước, COD bằng giá trị hàng. Dịch vụ giả định cho phép nhiều kiện và giao một phần có chấp thuận, giới hạn cả bì ≤ 8 kg, L ≤ 55 cm, G = L + 2(W + H) ≤ 190 cm. Mỗi thùng cộng 0,6 kg, ngoài 50 × 35 × 30 cm. Quy cách bảo vệ và sức chứa đã được duyệt cho hai tổ hợp: T: 3 + S: 1, và T: 2 + S: 3. Không được tự giả định tổ hợp khác đã được duyệt.

Sau khi chốt hai kiện K1, K2 theo thứ tự hai tổ hợp trên nhưng trước bàn giao, thùng K2 bị hỏng. Kho kiểm đủ hàng, đóng lại đúng tổ hợp và quy cách vào kiện thay thế K3, cân đo đạt; mã K2 được vô hiệu theo phê duyệt. Một thiết bị đang ngoại tuyến sau đó gửi sự kiện quét nhận mã K2; chưa xác minh được mã nào đã thực sự rời bàn đóng.

Hãy tạo bộ hồ sơ ngắn, gồm:

1. Bảng phân bổ ban đầu, cả bì, G và COD từng kiện; kiểm tổng hàng và tổng COD.
2. Bảng chuyển phân bổ K2 → K3, danh sách mã kỳ vọng còn hiệu lực và quyết định đối với lượt quét K2 khi kết nối lại. Phân biệt xác minh hàng vật lý với thao tác bỏ bản tin cũ.
3. Ba tiêu chí Cho trước–Khi–Thì để nghiệm thu: không nhân đôi lượng hàng/COD sau đóng lại; không nhận đủ bằng mã vô hiệu; không chốt hoàn tất giao toàn đơn nếu mới giao một kiện.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án bài thực hành 1

1. Phân bổ hàng bảo toàn A = 4, B = 2, C = 6, nhưng chưa chứng minh đóng gói hợp lệ. Kiện X đạt cân nặng 10,3 ≤ 12 kg và cạnh dài nhất 60 ≤ 60 cm, nhưng G = 60 + 2 × (56 + 40) = 252 > 220 cm. Kiện Y có G = 56 + 2 × (40 + 36) = 208 cm, cả bì 11,0 kg, cạnh dài nhất 56 cm; nó đạt các giới hạn số học và cách xếp đã được duyệt trong đề.
2. Từ chối phương án vì X có hai vi phạm độc lập: G quá giới hạn và chứa hai B trái quy cách một B một thùng riêng. Dù X nhẹ hoặc tổng phân bổ đúng, hai điều đó không bù cho vi phạm tiếp nhận và bảo vệ hàng.
3. Tách X thành hai kiện riêng, mỗi kiện B: 1, cả bì 5,4 kg, ngoài 56 × 40 × 32 cm, G = 200 cm; giữ Y. Có ba kiện, tổng cả bì 21,8 kg, hàng không đổi. Cần cân đo thực tế và kiểm hàng/quy cách từng mã trước giải phóng, không chỉ chấp nhận bảng dự kiến.

### Đáp án bài thực hành 2

1. Kiện 03 đạt khối lượng 11,3 ≤ 12 kg và G = 62 + 2 × (40 + 36) = 214 ≤ 220 cm. Tuy nhiên cạnh dài nhất 62 > 60 cm nên chưa đủ điều kiện xuất; dữ liệu thực tế cũng không khớp phương án đã chốt.
2. Không sửa nhỏ số đo để đạt giới hạn. Giữ kiện, lưu kết quả thực đo và nguyên nhân dùng sai thùng, vì việc đổi dữ liệu không làm thay đổi kích thước vật lý.
3. Nếu đổi sang thùng đúng và giữ phân bổ 03, lưu kiểm soát mở/đóng lại, phân bổ đã kiểm đếm không đổi, quy cách bảo vệ, số đo mới, người thực hiện/xác nhận và lịch sử nhãn/phiên bản theo quy định; chỉ giải phóng khi mọi kiểm tra đều đạt. Nếu chia 03 thành hai kiện thay thế, cần thêm nhận diện mới, chuyển phân bổ và COD, vô hiệu mã/nhãn cũ, giữ liên kết thay thế, tăng số kiện kỳ vọng, cập nhật vận đơn và danh sách bàn giao. Tổng hàng/COD không tăng và lịch sử kiện cũ không bị xóa, vì đó là thay đổi tổ chức vật lý, không phải nhu cầu mới.

### Đáp án bài thực hành 3

1. Điểm trung chuyển thực nhận **ba kiện duy nhất**, không phải bốn, vì sự kiện 01 gửi lại không tạo thêm kiện. Kiện 01 và 03 đã giao; 02 giao không thành công và chờ luồng xử lý tiếp theo. Chưa có bằng chứng nhận hoàn nên chưa được đánh dấu đã hoàn về kho. Đơn giao một phần, chưa giao đủ.
2. COD phải thu phần giao thành công là 450.000 + 1.100.000 = **1.550.000 đồng**. Thực thu đã xác minh cũng là 1.550.000, không phải 3.100.000 vì bản tin lặp không tạo tiền mới. Thực nộp 1.540.000, thiếu nộp **10.000 đồng**. Khoản 450.000 của 02 là nghĩa vụ gắn với phần chưa giao, không phải thiếu nộp của hai kiện đã giao; trạng thái hoàn/hủy và quyết toán tiếp theo cần chính sách riêng, không tự bù trừ.
3. Bản tin cân đo muộn không làm kiện 03 lùi về chờ xác minh. Giữ mã sự kiện, thời điểm xảy ra và thời điểm nhận, điểm/thiết bị và bằng chứng cân đo, đối chiếu lịch sử giao; nếu có mâu thuẫn thì mở ngoại lệ, không ghi đè kết quả giao chỉ vì bản tin đến sau.

### Đáp án bài thực hành 4

1. Bảng ban đầu dưới đây bảo toàn T: 5 và S: 4. Cả hai kiện đều đạt cả bì, L và G theo dịch vụ giả định; khả năng xếp/bảo vệ dựa vào hai tổ hợp đã được duyệt trong đề, không suy ra từ thể tích.

| Kiện | Phân bổ | Khối lượng hàng | Cả bì | L và G | COD |
|---|---|---:|---:|---|---:|
| K1 | T: 3; S: 1 | 3 × 1,6 + 1 × 0,8 = 5,6 kg | 6,2 kg | L = 50 cm; G = 50 + 2 × (35 + 30) = 180 cm | 410.000 đồng |
| K2 | T: 2; S: 3 | 2 × 1,6 + 3 × 0,8 = 5,6 kg | 6,2 kg | L = 50 cm; G = 180 cm | 390.000 đồng |
| Tổng | T: 5; S: 4 | 11,2 kg | 12,4 kg | Không cộng các cạnh giữa kiện | 800.000 đồng |

2. Chuyển phân bổ theo bảng dưới; danh sách kỳ vọng mới là K1 và K3, vẫn hai kiện và COD 800.000 đồng. K2 chỉ còn trong lịch sử, vì không được đếm cả kiện cũ lẫn kiện thay thế.

| Mã | Phân bổ hiệu lực trước thay đổi | Phân bổ hiệu lực sau thay đổi | COD hiệu lực sau thay đổi | Xử lý mã/nhãn |
|---|---|---|---:|---|
| K1 | T: 3; S: 1 | T: 3; S: 1 | 410.000 đồng | Giữ nguyên |
| K2 | T: 2; S: 3 | Không còn | 0 đồng | Vô hiệu, giữ liên kết thay bằng K3 |
| K3 | Chưa có | T: 2; S: 3 | 390.000 đồng | Chốt cân đo và phát hành nhãn có hiệu lực |

Giữ sự kiện ngoại tuyến K2 cùng mã sự kiện, thời điểm xảy ra/nhận và thiết bị; đánh dấu cần xác minh, không khôi phục K2 hoặc nhận đủ. Đối chiếu hàng thực tế, nhãn và bên đang giữ trách nhiệm để biết kiện nào đã rời bàn đóng; chỉ bỏ bản tin không giải quyết được nghi vấn kiện vật lý đi bằng nhãn cũ.

3. Bộ tiêu chí nghiệm thu mẫu:
   1. **Cho trước** phiên bản mới đã chuyển T: 2, S: 3 và COD 390.000 sang K3, K2 vô hiệu. **Khi** đọc lại phân bổ hiện hành. **Thì** tổng vẫn T: 5, S: 4, COD 800.000; K2 chỉ có lịch sử, không cộng vào tổng, vì đóng lại không tạo nhu cầu mới.
   2. **Cho trước** danh sách kỳ vọng K1/K3 và lượt quét cũ K2 chưa được xác minh. **Khi** thiết bị đồng bộ K2. **Thì** không ghi nhận K3 đã nhận, không hiển thị đủ 2/2; giữ ngoại lệ và xác minh vật lý, vì quan hệ thay thế không chứng minh mã mới đã qua điểm nhận.
   3. **Cho trước** người nhận đồng ý nhận K1, K3 chưa giao và chưa thu tiền của K3. **Khi** có bằng chứng giao K1. **Thì** K1 đã giao, đơn giao một phần, phải thu 410.000 đồng; không đóng toàn đơn hoặc cộng 390.000 của K3 vào tiền phải thu lượt này, vì nghĩa vụ phụ thuộc phần đã giao theo chính sách.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tăng số kiện có thể làm tổng khối lượng cả bì tăng dù số lượng hàng không đổi?
2. Một kiện đạt giới hạn G nhưng vượt cạnh dài nhất có được xuất không? Nguyên tắc nào quyết định?
3. Một vận đơn nhiều kiện khác gì nhiều lần giao của cùng một đơn? Cần đối tượng nào để chứng minh thiếu đúng một phần hàng?
4. Vì sao khối lượng tính cước không được thay thế khối lượng thực khi kiểm điều kiện tải kiện?
5. Hai lần quét cùng một mã kiện trong một phút có luôn là bản tin trùng không? Cần phân biệt điều gì?
6. Sau khi kiện bị từ chối ở cửa người nhận, vì sao chưa thể ghi “đã hoàn kho” hoặc lấy COD của kiện đó bù vào thiếu nộp?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Mỗi kiện mới thường cần thêm thùng và vật liệu chèn; phần bao bì thêm có thể làm tổng cả bì tăng. Vì vậy phải kiểm lại tải chuyến, không suy ra rằng chia kiện làm nhẹ tổng chuyến.
2. Không được xuất theo dịch vụ đó. Khối lượng, cạnh dài, G và quy cách bảo vệ là các điều kiện đồng thời; một chỉ số đạt không bù được chỉ số bắt buộc đã vượt.
3. Vận đơn mô tả dịch vụ vận chuyển và quan hệ các kiện; lần giao là một lượt thực hiện giao có kết quả riêng. Mã kiện cùng bảng phân bổ chỉ ra phần hàng cụ thể, còn bằng chứng theo mã cho biết phần đó đã được nhận/giao hay chưa.
4. Khối lượng tính cước có thể dùng quy đổi thể tích và làm tròn để định giá dịch vụ. Nó không mô tả trực tiếp khối lượng vật lý của từng kiện; kiểm tải phải dựa số đo thực và quy tắc tiếp nhận tương ứng.
5. Không luôn là trùng: cùng kiện có thể đi qua hai công đoạn hợp lệ gần nhau. Cần phân biệt cùng mã sự kiện được gửi lại với một thao tác nghiệp vụ mới bằng loại thao tác, điểm quét, đối tượng và bằng chứng; không chỉ dùng khoảng thời gian.
6. Từ chối chỉ chứng minh kết quả giao không thành công, chưa có bằng chứng kiện đã về và được kho nhận hoàn. COD của phần chưa giao cũng không phải tiền đã thu nhưng chưa nộp; bù hai khoản làm che chênh lệch tiền và sai trách nhiệm.

</details>

## Checklist nghiệm thu

- [ ] Đối chiếu tổng phân bổ từng dòng hàng với số lượng được phép xuất của đúng đợt và phiên bản đơn; không có sê-ri phân bổ trùng.
- [ ] Ghi riêng cả bì thực đo của từng mã kiện, gồm đúng phần bao bì phải cộng thêm; không dùng số trung bình của đơn.
- [ ] Kiểm đồng thời khối lượng, cạnh dài nhất và công thức kích thước theo đúng phiên bản điều kiện dịch vụ; có ca biên bằng giới hạn và vượt giới hạn.
- [ ] Xác nhận phương án xếp, hướng đặt, khoảng bảo vệ và quy tắc kiện riêng theo quy cách đã duyệt; không suy ra vừa thùng chỉ từ thể tích.
- [ ] Phân biệt nhãn làm việc với nhãn vận chuyển có hiệu lực và chặn giải phóng kiện chưa đủ bằng chứng cân đo.
- [ ] Đối chiếu danh sách mã kiện kỳ vọng với mã thực nhận tại từng bàn giao; kiểm ca thiếu một kiện và gửi lại cùng sự kiện.
- [ ] Giữ lịch sử phiên bản và quan hệ mã thay thế khi đóng lại; mã cũ không còn phân bổ hàng/COD đang có hiệu lực.
- [ ] Kiểm sự kiện đến muộn và ngoại tuyến bằng cả thời điểm xảy ra lẫn thời điểm nhận; không lùi trạng thái hoặc tự nhận đủ từ mã vô hiệu.
- [ ] Chốt chính sách giao một phần, COD từng kiện và quy tắc làm tròn trước giao; tổng phân bổ COD phải bằng nghĩa vụ được duyệt.
- [ ] Gắn bằng chứng giao với đúng các mã kiện đã nhận, tổng hợp trạng thái đơn riêng và không coi từ chối là đã hoàn kho.
- [ ] Tách COD phần đã giao, thực thu có bằng chứng, thực nộp và COD phần chưa giao; khoản chênh lệch có người xử lý, không bù trừ để cân sổ.
- [ ] Kiểm lại tổng cả bì và nhu cầu xếp chở của chuyến sau chia kiện; không dùng việc mỗi kiện đạt để kết luận chuyến đủ tải.

## 14. Điểm cần nhớ khi phân tích nghiệp vụ

Một phương án chia kiện tốt phải bảo toàn hàng, đạt giới hạn từng kiện, có thể đóng thực tế và truy vết được qua từng lần bàn giao. Tổng cân nặng đạt không thay thế kiểm tra từng kiện; thể tích đủ không chứng minh hàng xếp vừa; nhãn đã in không chứng minh kiện đã đủ điều kiện xuất.

Sau khi chia, đơn hàng vẫn là nhu cầu thương mại gốc, còn mỗi kiện trở thành đối tượng kiểm soát vật lý. Vì vậy, trạng thái đơn, vận đơn, kiện, lần giao và tiền thu hộ phải được tổng hợp theo quy tắc có bằng chứng, không đồng nhất với nhau. Khi một kiện thay đổi, bị thiếu hoặc chưa giao, hệ thống phải chỉ rõ hàng nào, tiền nào và trách nhiệm nào đang còn mở.

## Tài liệu tham khảo

1. [UPS Việt Nam — Shipping Dimensions and Weight](https://www.ups.com/vn/en/support/shipping-support/shipping-dimensions-weight): Tra cứu cách xác định cạnh dài nhất, công thức chiều dài cộng chu vi và phân biệt khối lượng thực với khối lượng tính cước. Phải kiểm điều kiện của đúng dịch vụ và thời điểm sử dụng; các giới hạn DV-N trong bài không phải giới hạn UPS.
2. [DHL Express — Packing with Care](https://www.dhl.com/us-en/home/express/shipping-and-tracking/shipping/packing-and-supplies/packing-with-care.html): Tra cứu nguyên tắc đánh giá hàng, chọn thùng/vật liệu, bảo vệ từng món và gắn nhãn. Dùng để đặt câu hỏi kiểm soát quy cách bao gói, không coi mọi khuyến nghị cho một thị trường là quy định chung của kho.
3. [GS1 — What is an SSCC and how is it allocated and structured?](https://support.gs1.org/support/solutions/articles/43000734330-what-is-an-sscc-and-how-is-it-allocated-and-structured-): Tra cứu SSCC là khóa nhận diện đơn vị logistics như thùng, pallet hoặc kiện. Đây là tham chiếu cho nguyên tắc quản lý từng đơn vị vật lý; các mã KH-248 trong bài là mã học tập, không tuyên bố tuân thủ cấu trúc SSCC.

Các nguồn trên hỗ trợ cách đo, bao gói và nhận diện. Quy tắc giao một phần, phân bổ COD, xử lý ngoại tuyến và ngưỡng DV-N trong bài là chính sách giả định cần được doanh nghiệp phê duyệt, không phải các quy tắc được gán cho UPS, DHL hoặc GS1.
