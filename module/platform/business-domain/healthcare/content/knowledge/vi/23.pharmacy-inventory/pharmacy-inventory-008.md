# Khóa lô không được cấp và đối chiếu các phiếu đã giao liên quan

> **Trọng tâm bài học:** Đặc tả việc chặn ghi cấp mới theo đúng lô, cơ sở và ranh giới ghi sổ, đồng thời tái lập đầy đủ các dòng lịch sử liên quan. **Nguyên tắc cốt lõi:** Khóa chỉ thay đổi quyền ghi giao dịch mới; mọi kết luận đối chiếu phải giữ bằng chứng gốc, các bút toán đảo và ngoại lệ còn mở, không tự đổi số dư, hoàn tiền hoặc mở khóa.

> **Phạm vi bài học:** Phân tích luồng dữ liệu khi hệ thống Kho thuốc nhận một quyết định khóa lô đã được phê duyệt trong mô hình giả lập. Bài học không xác định lô có đạt chất lượng hay không, không nêu tiêu chí kiểm tra hoặc xử lý sản phẩm, không mô tả thu hồi, vận chuyển, thay thế, tìm nguồn cung hoặc xử trí lâm sàng. Quyết định chất lượng là đầu vào bất khả tri: hệ thống chỉ biết mã quyết định, phạm vi, hiệu lực và người có thẩm quyền đã xác nhận. Mọi mã, số lượng, thời điểm và số tiền dưới đây đều là dữ liệu học tập, không gắn với thuốc hoặc người bệnh thật.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt trạng thái lô, dòng phiếu và kết quả đối chiếu bằng bảng quy tắc không suy diễn chéo giữa ba nhóm.
2. Xác định đúng tập dòng theo `co_so_id + lo_id_noi_bo` và mốc ghi sổ, kể cả dòng đã đảo toàn bộ.
3. Tính và kiểm chứng riêng số dòng lịch sử, số dòng còn ròng, tổng gốc, tổng đảo, tổng ròng và số dư sổ từ dữ liệu giả lập.
4. Viết tiêu chí chấp nhận cho nháp mở trước khóa, yêu cầu dùng phiên bản cũ và sự kiện gửi lặp mà không tạo giao dịch ngoài ý muốn.
5. Thiết kế hồ sơ đối chiếu có phiên bản, phân quyền và ngoại lệ định danh; liên kết điều chỉnh tài chính độc lập mà không sửa lịch sử kho hoặc nội dung kết quả.

## 1. Hai việc cần tách biệt: chặn giao dịch mới và đọc lại lịch sử

Một quyết định khóa đặt ra hai câu hỏi khác nhau cho phân hệ Kho thuốc:

1. Kể từ mốc hiệu lực nào, hệ thống không được ghi nhận thêm dòng cấp mới sử dụng lô đã khóa?
2. Những dòng phiếu nào từng được ghi nhận với lô đó, trạng thái và liên kết nghiệp vụ hiện tại của chúng là gì?

Câu hỏi thứ nhất là kiểm soát giao dịch. Câu hỏi thứ hai là truy vết và đối chiếu. Không thể trả lời câu hỏi thứ hai bằng cách xóa hoặc đổi tất cả phiếu cũ thành “hủy”. Cũng không thể chờ rà soát đủ phiếu cũ rồi mới áp dụng khóa.

Trong thiết kế giả lập của bài này, thao tác khóa có hiệu lực tại một điểm ghi sổ rõ ràng; tác vụ đối chiếu lịch sử chạy sau đó và có thể còn các dòng chưa đủ dữ liệu. **Lô đã khóa không đồng nghĩa đối chiếu đã hoàn tất; đối chiếu đã hoàn tất cũng không đồng nghĩa được phép mở khóa.**

Đầu ra mong đợi là một bộ hồ sơ dữ liệu có thể giải trình:

- Sự kiện khóa và phiên bản trạng thái lô.
- Bằng chứng các yêu cầu ghi cấp mới sau mốc khóa bị từ chối.
- Danh sách dòng phiếu liên quan, bao gồm cả lịch sử đã đảo bút toán.
- Phân loại những dòng đã khớp và những dòng còn thiếu bằng chứng.
- Các bản ghi xử lý độc lập được liên kết, nếu có phê duyệt riêng.
- Nhật ký ai xem, ai thay đổi kết quả đối chiếu, dựa trên phiên bản nào.

Bộ hồ sơ này không phải kết luận về tình trạng người bệnh, mức độ ảnh hưởng, cách sử dụng sản phẩm hoặc hành động chuyên môn cần thực hiện.

## 2. Xác định đúng đối tượng nghiệp vụ

### 2.1. Các đối tượng không được nhập làm một

| Đối tượng | Vai trò trong tình huống khóa lô | Không được suy diễn |
|---|---|---|
| Quyết định giả lập | Cho biết lô nào phải chuyển sang khóa, phiên bản và thẩm quyền | Không dùng mã lý do để tự suy ra tiêu chí chất lượng |
| Lô trên sổ | Khóa định danh để kiểm soát ghi cấp mới và liên kết lịch sử | Cùng mã mặt hàng không có nghĩa cùng lô |
| Dòng phiếu cấp | Đơn vị đối chiếu gắn với đúng lô và số lượng đã ghi | Một phiếu có nhiều dòng không có nghĩa mọi dòng cùng liên quan |
| Hồ sơ người bệnh | Liên kết định danh phục vụ truy vết được phân quyền | Không phải lịch hẹn, lượt khám hay bằng chứng đã nhận một dịch vụ |
| Lịch hẹn | Bản ghi dự kiến tiếp nhận | Hẹn trùng không chứng minh có hai lần ghi cấp |
| Lượt khám | Ngữ cảnh thực hiện nghiệp vụ | Không tự chứa đầy đủ lịch sử phiếu cấp hoặc thanh toán |
| Chỉ định | Nhu cầu dịch vụ đã được ghi nhận trong mô hình | Không phải bằng chứng giao dịch kho đã ghi sổ |
| Kết quả | Bản ghi kết quả của dịch vụ, có phiên bản | Không sửa nội dung hoặc phiên bản kết quả chỉ vì lô bị khóa |
| Hóa đơn, khoản phải thu, khoản thu | Thể hiện trách nhiệm và dòng tiền riêng | Khóa lô không tự tạo nghĩa vụ hoàn tiền |

Một dòng phiếu có thể liên kết đến một chỉ định trong một lượt khám, rồi đến một hồ sơ người bệnh. Chuỗi liên kết này phải được giữ, nhưng không nhất thiết phải lộ toàn bộ cho mọi vai trò. Màn hình đối chiếu số lượng không cần hiển thị nội dung kết quả dịch vụ.

### 2.2. Khóa ở cấp lô, đối chiếu ở cấp dòng

Giả sử phiếu `PX-MP-03` có hai dòng:

- Dòng `01`: lô `LO-MP-17`, số lượng 10 đơn vị sổ.
- Dòng `02`: lô `LO-MP-18`, số lượng 3 đơn vị sổ.

Quyết định chỉ có phạm vi `LO-MP-17`. Dòng `01` thuộc tập cần rà soát, dòng `02` không thuộc tập đó. Có thể hiển thị đầu phiếu để nhận diện chứng từ, nhưng không được cộng 13 vào số lượng liên quan hoặc tự mở rộng khóa sang `LO-MP-18`.

Khóa định danh trong bài gồm `co_so_id + lo_id_noi_bo`. Mã in trên nhãn giả lập, tên mặt hàng hoặc cách viết gần giống không thay thế khóa này. Phạm vi cơ sở phải đến từ quyết định đầu vào, không suy từ tài khoản đang mở màn hình.

## 3. Hợp đồng đầu vào cho quyết định khóa

Hệ thống trong bài không thực hiện đánh giá chất lượng. Nó nhận một thông điệp nội bộ giả lập có cấu trúc:

```text
quyet_dinh_id       = QD-MP-0042
phien_ban          = 1
co_so_id           = CS-MP-01
lo_id_noi_bo       = LO-MP-17
hanh_dong          = KHOA_GHI_CAP_MOI
ma_ly_do           = LY_DO_DA_PHE_DUYET_07
trang_thai_duyet   = DA_DUYET
tham_chieu_duyet   = DUYET-MP-108
khoa_chong_lap     = QD-MP-0042:1:LO-MP-17
```

`ma_ly_do` là giá trị bất khả tri trong bài. Người học không cần và không được xây thêm quy tắc xác định chất lượng từ nó. Tham chiếu duyệt chỉ chứng minh đã có quyết định trong tình huống, không biến người dùng nhập liệu thành người có quyền phê duyệt.

Các kiểm tra đầu vào đều là kiểm tra dữ liệu và thẩm quyền trong mô hình:

- Có đủ cơ sở, lô nội bộ, hành động và tham chiếu phê duyệt không?
- Chủ thể gửi có quyền ghi nhận loại quyết định này trong phạm vi cơ sở không?
- Phiên bản này đã được ghi nhận chưa?
- Lô đích có tồn tại trong phạm vi quyết định không?
- Nếu một bản tin đến muộn, có đang cố ghi đè quyết định có phiên bản mới hơn không?

Đầu vào sai hoặc không đủ thì ghi nhận lỗi xác thực; không tự tìm một lô “gần đúng” để khóa. Nếu cùng khóa chống lặp được gửi lại với nội dung khác, đó là xung đột dữ liệu cần đối chiếu, không phải một lần khóa mới.

## 4. Trạng thái khóa và ranh giới hiệu lực

### 4.1. Tách ba nhóm trạng thái

| Nhóm | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Trạng thái kiểm soát lô | `CHO_GHI_CAP`, `KHOA_GHI_CAP_MOI` | Giao dịch mới có được phép ghi với lô này không |
| Trạng thái dòng phiếu | `NHAP`, `DA_GHI_SO`, `DA_DAO_TOAN_BO` | Lịch sử ghi nhận của dòng phiếu |
| Trạng thái đối chiếu | `CHUA_DOI_CHIEU`, `DA_KHOP`, `THIEU_LIEN_KET`, `XUNG_DOT_DU_LIEU` | Chất lượng bằng chứng đối chiếu dữ liệu, không phải chất lượng sản phẩm |

Một dòng đã ghi sổ trước mốc khóa có thể vẫn là `DA_GHI_SO`, trong khi lô hiện là `KHOA_GHI_CAP_MOI`. Đây là hai sự thật không mâu thuẫn: một sự thật thuộc lịch sử, sự thật còn lại là quyền ghi giao dịch từ mốc hiện tại.

Trạng thái `DA_KHOP` chỉ nói bằng chứng dữ liệu nhất quán theo tiêu chí đã khai báo. Không gắn nhãn này thành “đã an toàn”, “đã giải quyết cho người bệnh” hoặc “được cấp lại”.

### 4.2. Chọn điểm quyết định bằng thứ tự ghi sổ

Tình huống dùng một thứ tự ghi sổ tăng dần để xác định trước và sau. Khi sự kiện khóa được chấp nhận ở số `501`, phiên bản lô tăng từ `5` lên `6`. Ranh giới xử lý được thiết kế như sau:

| Trường hợp | Hành vi mong đợi |
|---|---|
| Dòng phiếu đã ghi sổ ở số không lớn hơn `500` | Giữ lịch sử; đưa vào tập đối chiếu nếu có đúng lô |
| Yêu cầu mở nháp trước `501`, chưa ghi sổ | Không có quyền vượt khóa; kiểm tra lại khi ghi sổ |
| Yêu cầu ghi cấp mới đến sau sự kiện `501` | Từ chối ghi cấp với lô đã khóa |
| Yêu cầu dùng phiên bản lô `5` sau khi đã có phiên bản `6` | Từ chối vì phiên bản cũ; không ghi thêm dòng cấp |
| Gửi lại cùng quyết định khóa | Trả lại kết quả đã ghi nhận, không tạo sự kiện khóa mới |

Không dùng giờ trên máy người nhập hoặc thời điểm mở biểu mẫu làm căn cứ duy nhất. Trong mô hình, kết quả cuối cùng phải được xác định tại cùng ranh giới kiểm soát giữa ghi cấp và thay đổi trạng thái lô. Thiết kế triển khai có thể khác nhau, nhưng phải chứng minh được rằng không tồn tại khoảng trống cho một giao dịch dùng trạng thái cũ ghi sau khóa.

Phiếu nháp không phải là phiếu đã giao. Không cộng số lượng trên nháp vào số lượng lịch sử đã ghi sổ; cũng không bỏ qua việc kiểm tra lại trạng thái khi nháp chuyển sang ghi sổ.

### 4.3. Luồng tổng quát trong môi trường mô phỏng

```mermaid
flowchart TD
    A["Nhận quyết định khóa giả lập đã duyệt"] --> B{"Đúng phạm vi, phiên bản và thẩm quyền?"}
    B -- Không --> C["Ghi lỗi đầu vào, không tự đoán lô"]
    B -- Có --> D{"Khóa chống lặp đã có?"}
    D -- Có, cùng nội dung --> E["Trả tham chiếu kết quả cũ"]
    D -- Có, khác nội dung --> F["Ghi xung đột dữ liệu"]
    D -- Chưa --> G["Ghi khóa, phiên bản và chặn mới tại cùng ranh giới"]
    G --> H["Trả kết quả khóa đã ghi nhận"]
    G --> I["Tạo ảnh chụp lịch sử trước mốc khóa"]
    I --> J["Đối chiếu từng dòng phiếu và bút toán đảo"]
    J --> K{"Đủ bằng chứng liên kết?"}
    K -- Có --> L["Ghi kết quả đối chiếu có phiên bản"]
    K -- Không --> M["Ghi ngoại lệ còn mở"]
    L --> N["Hoàn tất phiên đối chiếu theo phạm vi đã khai báo"]
    M --> O["Bổ sung bằng chứng, tạo phiên đối chiếu tiếp theo"]
```

Sơ đồ chỉ mô tả xử lý bản ghi trong bài học. Nó không chỉ dẫn hành động với sản phẩm thật hoặc liên hệ bất kỳ cá nhân, tổ chức nào.

## 5. Chọn đầy đủ tập phiếu cần đối chiếu

### 5.1. Không chỉ truy vấn các phiếu còn hiệu lực

Để giải thích lịch sử của `LO-MP-17`, cần lấy các dòng đã từng ghi sổ với đúng khóa lô trong phạm vi cơ sở đến mốc chụp dữ liệu. Với mỗi dòng, đính kèm các bút toán đảo hoặc điều chỉnh đã ghi nhận đến cùng mốc.

Tập bằng chứng vì thế bao gồm:

- Dòng đã ghi sổ và chưa bị đảo.
- Dòng đã ghi sổ rồi bị đảo một phần hoặc toàn bộ.
- Dòng có liên kết chứng từ nhưng thiếu định danh cần thiết cho đối chiếu.
- Các phiên bản sửa liên kết, có nguồn và người phê duyệt rõ ràng.

Trong ví dụ chính chỉ có một dòng đảo toàn bộ, chưa có đảo một phần. Nếu mô hình có đảo một phần, phải dùng số lượng từng bút toán, không suy toàn bộ từ một nhãn “đã hủy”.

Các dòng nháp hoặc yêu cầu bị từ chối sau khóa không thuộc tổng đã ghi sổ. Chúng được lưu ở bảng yêu cầu hoặc nhật ký kiểm soát riêng để chứng minh hành vi chặn, không được trộn vào sổ số lượng.

### 5.2. Ba số đếm cần công bố riêng

1. **Số dòng gốc từng ghi sổ:** mỗi khóa dòng gốc được đếm một lần.
2. **Số dòng còn số lượng ròng khác không:** sau khi tính bút toán đảo đến mốc đối chiếu.
3. **Số dòng đã khớp liên kết:** thỏa điều kiện kiểm chứng dữ liệu của phiên đối chiếu.

Một dòng đảo toàn bộ vẫn làm tăng số dòng lịch sử ở mục 1 nhưng không làm tăng số dòng còn ròng ở mục 2. Một dòng có số lượng ròng khác không vẫn có thể chưa khớp định danh ở mục 3.

Không được dùng “đã rà soát 100% dòng có đủ liên kết” như thể đã xử lý 100% mọi dòng liên quan. Mẫu số và các ngoại lệ phải hiển thị cùng kết quả.

### 5.3. Chống nhân bản khi ghép dữ liệu

Một dòng phiếu có thể liên kết đến nhiều bút toán thanh toán hoặc nhiều phiên bản kết quả dịch vụ. Nếu ghép tất cả thành một bảng rồi cộng cột số lượng, một dòng 10 đơn vị có thể bị cộng hai hoặc ba lần.

Thiết kế báo cáo nên giữ hai cấp:

- Bảng dòng gốc theo khóa `phieu_id + dong_id`, tổng hợp số lượng và bút toán đảo.
- Các bảng bằng chứng con về định danh, chỉ định, tài chính và phiên bản, liên kết bằng khóa tham chiếu.

Chỉ cộng số lượng ở cấp dòng gốc đã chuẩn hóa. Việc có ba bằng chứng con không tạo thêm ba lần ghi cấp.

## 6. Sản phẩm mẫu: ca đầu-cuối với lô giả lập `LO-MP-17`

### 6.1. Dữ liệu tại mốc ngay trước khóa

Cơ sở `CS-MP-01` có 120 đơn vị sổ ban đầu của `LO-MP-17`. Trong khoảng dữ liệu bài học, chỉ có các giao dịch liệt kê dưới đây; không có bút toán nào khác ảnh hưởng số lượng. Một đơn vị sổ là đơn vị quy ước, không đại diện quy cách thuốc thật.

| Phiếu, dòng | Lô | Đã ghi cấp | Đã đảo trước mốc `501` | Ròng | Liên kết chính |
|---|---|---:|---:|---:|---|
| `PX-MP-01/01` | `LO-MP-17` | 12 | 0 | 12 | `LK-MP-01`, hồ sơ `HS-MP-01` |
| `PX-MP-02/01` | `LO-MP-17` | 8 | 0 | 8 | `LK-MP-02`, hồ sơ `HS-MP-02` |
| `PX-MP-03/01` | `LO-MP-17` | 10 | 0 | 10 | `LK-MP-03`, hồ sơ `HS-MP-03` |
| `PX-MP-04/01` | `LO-MP-17` | 5 | 0 | 5 | `LK-MP-04`, chưa khớp phiên bản liên kết hồ sơ |
| `PX-MP-05/01` | `LO-MP-17` | 4 | 4 | 0 | Có bút toán đảo `DAO-MP-05`, lịch sử được giữ |
| `PX-MP-03/02` | `LO-MP-18` | 3 | 0 | 3 | Cùng đầu phiếu nhưng ngoài phạm vi khóa |

Các dòng `LO-MP-17` đều đã ghi sổ trước hoặc tại số `500`. Cột “đã đảo” là số lượng giảm trừ dương để dễ đọc, không phải một dòng cấp mới.

Đối chiếu đúng cho `LO-MP-17`:

```text
Tổng ghi cấp gốc trong phạm vi = 12 + 8 + 10 + 5 + 4 = 39
Tổng đảo trong phạm vi         = 4
Tổng ghi cấp ròng              = 39 - 4 = 35
Số lượng còn trên sổ           = 120 - 35 = 85
Số dòng gốc lịch sử            = 5
Số dòng có ròng khác 0         = 4
```

Số 85 là số dư sổ trong mô hình, không phải số được phép ghi cấp mới sau khóa. Khóa không đặt số dư thành 0 và không biến số dư thành một giao dịch xuất mới. Dòng 3 đơn vị của lô khác không tham gia bất kỳ tổng nào ở trên.

### 6.2. Sự kiện khóa và hai yêu cầu đến sau

Quyết định `QD-MP-0042` được ghi nhận ở số `501`, làm lô chuyển sang `KHOA_GHI_CAP_MOI`, phiên bản `6`.

- Yêu cầu `YC-MP-06` xin ghi 6 đơn vị ở số thứ tự tiếp nhận sau sự kiện khóa: bị từ chối; không có dòng ghi sổ cấp, số dư vẫn 85.
- Phiếu nháp `NHAP-MP-07` được mở khi lô còn phiên bản `5`, sau khóa mới yêu cầu ghi 2 đơn vị: bị từ chối do trạng thái khóa và phiên bản không còn phù hợp; số dư vẫn 85.

Hai yêu cầu này có nhật ký riêng nhưng không làm tổng 39 thành 47. Cộng cả yêu cầu bị từ chối vào lượng đã ghi là một lỗi đối chiếu nghiêm trọng trong chính mô hình dữ liệu.

### 6.3. Dòng thiếu liên kết hồ sơ không được tự gộp

`PX-MP-04/01` có bằng chứng số lượng 5 đơn vị, nhưng liên kết hồ sơ ở hai nguồn đang dùng hai mã khác nhau. Việc kiểm soát ghi cấp đã có hiệu lực, không phải đợi xử lý sai khác này.

Kết quả phiên đối chiếu đầu tiên phải ghi rõ:

- Số lượng: đã khớp 5 đơn vị với sổ.
- Liên kết định danh: `THIEU_LIEN_KET`, còn mở.
- Hồ sơ gốc tại thời điểm ghi nhận: giữ nguyên.
- Hồ sơ chuẩn hiện tại: chưa kết luận cho đến khi có bằng chứng ánh xạ được phê duyệt.

Nếu sau đó có sự kiện gộp hồ sơ đã được người có thẩm quyền phê duyệt, phiên đối chiếu tiếp theo có thể dùng ánh xạ đó. Phải giữ cả mã hồ sơ gốc, mã chuẩn hiện tại và mã sự kiện gộp. Không gộp hồ sơ chỉ vì trùng tên, trùng lịch hẹn hoặc vì muốn báo cáo hết ngoại lệ.

Tương tự, hai lịch hẹn trùng nhau không đủ chứng minh hai dòng phiếu là trùng. Cần xét khóa dòng, sự kiện ghi sổ và bằng chứng nghiệp vụ được phép xem. Hai yêu cầu dùng cùng khóa chống lặp chỉ được ghi một giao dịch; hai dòng khác khóa nhưng giống nội dung là ngoại lệ cần rà soát, không tự động xóa một dòng.

### 6.4. Điều kiện chấp nhận ca chính

- Quyết định khóa được ghi đúng một lần, có tham chiếu duyệt và mốc `501`.
- Mọi lần thử ghi cấp mới đối với lô sau mốc khóa đều không tạo dòng ghi sổ cấp.
- Báo cáo lịch sử có 5 dòng gốc, trong đó 4 dòng còn số lượng ròng khác 0.
- Tổng lượng ghi cấp gốc 39, đảo 4, ròng 35 và số dư 85 cùng giải thích được từ dữ kiện.
- `PX-MP-03/02` không bị gắn vào lô khóa dù cùng đầu phiếu.
- `PX-MP-04/01` vẫn hiện trong báo cáo với ngoại lệ liên kết, không bị lọc mất.
- Kết quả đối chiếu công bố phạm vi số lượng đã khớp và phần định danh chưa đủ bằng chứng, không chỉ đưa một nhãn “xong”.

### 6.5. Hồ sơ đầu ra và tiêu chí kiểm chứng

Trong sản phẩm mẫu, đặt mã ảnh chụp sổ là `SNAP-MP-500`, mã phiên đối chiếu là `DC-MP-01`. Giả định bổ sung cho lần xuất này: nguồn sổ đã xác nhận đủ dữ liệu đến số `500`; giả định đó không xác nhận mọi liên kết hồ sơ đều đúng. Người kiểm tra chỉ có quyền đọc mã dòng, lượng và tham chiếu được phép.

Hồ sơ đầu ra sau khi ghi khóa ở `501` và chạy đối chiếu lịch sử gồm các phần sau:

```text
phien_doi_chieu         = DC-MP-01
anh_chup_so             = SNAP-MP-500
pham_vi                = CS-MP-01 / LO-MP-17
du_lieu_so_den          = 500
nguon_so_day_du_den     = 500
quyet_dinh_khoa         = QD-MP-0042 / phien_ban 1 / DUYET-MP-108
su_kien_khoa            = 501
trang_thai_lo_hien_tai  = KHOA_GHI_CAP_MOI / phien_ban 6
dong_goc_lich_su        = 5
dong_con_rong_khac_0    = 4
tong_goc_dao_rong_du    = 39 / 4 / 35 / 85
ket_qua_so_luong        = DA_KHOP_TRONG_PHAM_VI_ANH_CHUP
ngoai_le_dinh_danh      = PX-MP-04/01 / THIEU_LIEN_KET / CON_MO
yeu_cau_bi_tu_choi      = YC-MP-06 / NHAP-MP-07
dong_ghi_cap_moi_tu_2_yeu_cau = 0
dieu_chinh_tai_chinh_do_khoa  = KHONG_TU_PHAT_SINH
```

Đi kèm bản tóm tắt là năm dòng chi tiết `PX-MP-01/01`, `PX-MP-02/01`, `PX-MP-03/01`, `PX-MP-04/01`, `PX-MP-05/01` với lượng gốc/đảo/ròng như mục 6.1, bằng chứng `DAO-MP-05`, tham chiếu duyệt và nhật ký hai yêu cầu bị từ chối. Không công bố tỷ lệ định danh đã khớp khi chưa có kết quả kiểm chứng riêng cho từng dòng. Nhãn `DA_KHOP_TRONG_PHAM_VI_ANH_CHUP` là kết quả về lượng, không đóng ngoại lệ định danh hoặc xác nhận chất lượng sản phẩm.

| Mã | Given: điều kiện đã có | When: sự kiện trong mô hình | Then: kết quả cần kiểm chứng |
|---|---|---|---|
| AC-01 | Lô phiên bản `5`, quyết định có duyệt và đúng cơ sở/lô | Chấp nhận `QD-MP-0042` ở `501` | Ghi đúng một sự kiện; phiên bản `6` và chặn mới có hiệu lực tại cùng ranh giới; không sửa năm dòng lịch sử |
| AC-02 | Lô đã khóa phiên bản `6`, số dư sổ 85 | `YC-MP-06` yêu cầu 6 hoặc `NHAP-MP-07` yêu cầu 2 | Mỗi yêu cầu bị từ chối có lý do; tổng lượng ghi cấp và số dòng ghi sổ không tăng; không tự sinh khoản thu |
| AC-03 | Ảnh chụp đủ nguồn đến `500`, có sáu dòng ở mục 6.1 | Lọc đúng `CS-MP-01 / LO-MP-17` và tổng hợp theo khóa dòng | Giữ năm dòng gốc; bốn dòng còn ròng; tổng `39/4/35/85`; loại `PX-MP-03/02` khỏi các tổng |
| AC-04 | `PX-MP-04/01` khớp lượng 5 nhưng liên kết hồ sơ còn mâu thuẫn | Xuất `DC-MP-01` | Giữ dòng, mã hồ sơ gốc và ngoại lệ mở; chưa chọn hồ sơ chuẩn, chưa gộp; phiên đã xuất không bị ghi đè về sau |
| AC-05 | Đã ghi quyết định khóa và `DAO-MP-05` một lần | Nhận lại cùng khóa và cùng nội dung | Trả tham chiếu cũ; tổng đảo vẫn 4 và số dư vẫn 85; không thêm bản ghi nghiệp vụ hoặc khoản hoàn |

Nếu một nguồn chưa xác nhận đủ đến `500`, thay kết quả số lượng bằng trạng thái chưa đủ dữ liệu nguồn, giữ các tổng tạm tính kèm phạm vi và không công bố hoàn tất. Nếu cùng khóa chống lặp nhưng khác nội dung, ghi xung đột thay vì áp dụng AC-05 như một bản gửi lại hợp lệ.

### 6.6. Vì sao chọn thiết kế này?

1. **Ranh giới kiểm soát thống nhất:** Chặn mới và ghi phiên bản khóa cùng có hiệu lực trước khi tác vụ đối chiếu chạy; báo cáo chậm không tạo cửa sổ ghi cấp từ trạng thái cũ.
2. **Tách sổ, yêu cầu và bằng chứng con:** Hai yêu cầu bị từ chối chỉ thuộc nhật ký; nhiều chứng từ tài chính hoặc phiên bản kết quả không nhân số lượng cấp khi tổng hợp.
3. **Giữ tập lịch sử đầy đủ:** Dòng ròng bằng 0 vẫn chứng minh tổng gốc 39 và tổng đảo 4; bỏ dòng này làm mất khả năng tái lập dù tổng ròng có thể còn đúng.
4. **Kết luận theo từng lớp và từng phiên:** Lượng đã khớp không che ngoại lệ định danh; tài chính và phiên bản kết quả có bằng chứng riêng. Đầu ra này không tự mở khóa, gộp hồ sơ hay phán định chất lượng.

## 7. Đối chiếu tài chính mà không đồng nhất khóa với hoàn tiền

### 7.1. Trách nhiệm tài chính là một lớp độc lập

Dòng phiếu liên quan có thể có hóa đơn, phần người bệnh chịu, phần bên chi trả giả lập chịu, khoản đã thu và khoản còn phải thu. Khóa lô không tự sửa các con số này.

Đối chiếu tài chính ở đây nhằm trả lời: dòng phiếu đang nối đến chứng từ nào, phiên bản nào, mỗi bên chịu bao nhiêu và đã ghi nhận điều chỉnh nào? Nó không xác lập một quyền lợi bảo hiểm mới hoặc đưa ra kết luận phải hoàn tiền.

Không suy phần bảo hiểm từ lô hoặc từ nhãn trạng thái. Phải dựa vào bản ghi phân bổ trách nhiệm đã được phê duyệt trong dữ liệu tình huống. Nếu thiếu bản ghi, ghi “chưa đủ dữ liệu”, không mặc định toàn bộ người bệnh hoặc bên chi trả chịu.

### 7.2. Nhánh độc lập: hủy một dòng dịch vụ đã thu tiền

Giả sử `PX-MP-02/01` đang liên kết với dòng dịch vụ `DV-MP-02`. Các giá trị giả lập trước điều chỉnh:

| Khoản | Giá trị |
|---|---:|
| Giá trị dòng dịch vụ | 80.000 đồng |
| Trách nhiệm người bệnh | 30.000 đồng |
| Trách nhiệm bên chi trả giả lập | 50.000 đồng |
| Đã thu từ người bệnh | 30.000 đồng |
| Đã nhận từ bên chi trả | 0 đồng |
| Còn phải thu bên chi trả | 50.000 đồng |

Ở thời điểm khóa, các số trên giữ nguyên. Chỉ trong **một nhánh nghiệp vụ độc lập**, nếu xuất hiện quyết định hủy dòng dịch vụ đã được phê duyệt, hệ thống tài chính mới xử lý hồ sơ điều chỉnh tương ứng theo phạm vi của quyết định đó.

Ví dụ nhánh độc lập đã hoàn thành và có đủ chứng từ:

- Chứng từ điều chỉnh giảm giá trị dòng dịch vụ 80.000 đồng.
- Phân bổ giảm trách nhiệm người bệnh 30.000 đồng và bên chi trả 50.000 đồng.
- Chứng từ hoàn cho người bệnh 30.000 đồng tham chiếu khoản thu gốc.
- Khoản phải thu bên chi trả giảm 50.000 đồng về 0; không tạo hoàn 50.000 đồng vì bên này chưa trả.

Dòng đối chiếu có thể liên kết tới các chứng từ trên để giải thích số liệu. Không ghi đè khoản thu gốc thành 0 và không tạo thêm một khoản hoàn chỉ vì nhận lại cùng sự kiện.

Nhánh tài chính này **không tự chứng minh** đã có một bút toán đảo số lượng đối với `PX-MP-02/01`. Nếu không có bằng chứng điều chỉnh sổ được phê duyệt độc lập, số lượng ròng của dòng vẫn là 8 trong ảnh chụp ca chính. Các tổng 39, 4, 35 và 85 ở mục 6 không được âm thầm thay đổi bởi ví dụ tài chính này.

## 8. Lưu phiên bản đối chiếu và bằng chứng liên quan

Một phiên đối chiếu tối thiểu cần lưu:

| Nhóm dữ liệu | Trường minh họa |
|---|---|
| Phạm vi | Cơ sở, lô nội bộ, quyết định và phiên bản khóa |
| Ranh giới dữ liệu | Mốc ghi sổ, mã ảnh chụp, trạng thái đầy đủ của các nguồn |
| Khóa dòng | Phiếu, dòng, sự kiện ghi sổ gốc, các bút toán đảo |
| Tổng kiểm soát | Số dòng gốc, số dòng còn ròng, lượng gốc, lượng đảo, lượng ròng |
| Liên kết | Lượt khám, chỉ định, hồ sơ gốc và ánh xạ chuẩn được phép dùng |
| Tài chính | Tham chiếu chứng từ và phân bổ trách nhiệm, không sao chép dư thừa |
| Kết quả đối chiếu | Phân loại theo từng lớp: số lượng, định danh, tài chính |
| Ngoại lệ | Mã ngoại lệ, bằng chứng thiếu, vai trò chịu trách nhiệm rà soát |
| Nhật ký | Người thực hiện, thời điểm hệ thống, phiên bản trước và sau, lý do |

Nếu nguồn chứng từ chưa xác nhận dữ liệu đầy đủ đến mốc `500`, báo cáo phải ghi rõ “chưa đủ dữ liệu nguồn đến mốc đối chiếu”. Có thể đã tính được tổng trên dữ liệu hiện có, nhưng chưa thể khẳng định tập đó đầy đủ.

Khi bổ sung bằng chứng, tạo phiên đối chiếu mới và giữ quan hệ với phiên trước. Không thay tệp xuất cũ bằng một tệp có cùng tên rồi mất dấu số liệu đã được dùng trước đó. Bản xuất cần mang mã phiên và phạm vi để người xem không nhầm một ảnh chụp cũ với trạng thái hiện tại.

Nếu một kết quả dịch vụ liên kết được điều chỉnh từ phiên bản `v1` sang `v2`, hồ sơ đối chiếu chỉ ghi nhận quan hệ phiên bản được phép xem. Không sửa nội dung kết quả, không chọn phiên bản theo mong muốn làm sạch báo cáo, không suy luận tác động của thay đổi đó đối với người bệnh. Mốc đối chiếu quyết định phiên bản nào thuộc ảnh chụp; thông tin mới được phản ánh ở phiên tiếp theo.

## 9. Quyền truy cập và phân tách trách nhiệm

| Vai trò giả lập | Được làm trong phạm vi được giao | Không được làm chỉ nhờ vai trò này |
|---|---|---|
| Người ghi nhận quyết định đã duyệt | Nhập hoặc tiếp nhận quyết định có tham chiếu thẩm quyền | Tự đánh giá chất lượng, tự tạo quyết định mở khóa |
| Nhân viên đối chiếu sổ | Xem khóa dòng, lô và số lượng để kiểm chứng | Xem toàn bộ nội dung hồ sơ hoặc kết quả không cần thiết |
| Vai trò quản lý định danh | Đối chiếu ánh xạ hồ sơ theo quy trình phê duyệt | Gộp hồ sơ để làm hết ngoại lệ khi chưa có bằng chứng |
| Vai trò tài chính | Xem phân bổ, khoản thu và chứng từ điều chỉnh được phép | Sửa phiếu gốc hoặc tự coi khóa là lệnh hoàn tiền |
| Người kiểm tra độc lập | Xem phạm vi và nhật ký đã phân quyền, xác nhận kết quả dữ liệu | Xóa sự kiện cũ, thay quyết định chất lượng |

Quyền xem báo cáo tổng hợp không đồng nghĩa quyền mở chi tiết người bệnh. Khi chỉ cần đối chiếu số dòng và lượng ròng, dùng mã giả lập hoặc mã tham chiếu được che bớt theo thiết kế phân quyền. Thông tin người bệnh thật không được đưa vào bộ bài tập này.

Tải báo cáo cũng là một hành vi truy cập cần được kiểm soát. Thiết kế không nên cho phép người chỉ được xem một cơ sở xuất toàn bộ cơ sở khác thông qua bộ lọc báo cáo. Tác vụ xuất giữ nguyên phạm vi của quyền người dùng và ghi lại phiên dữ liệu đã xuất.

“Vai trò chịu trách nhiệm rà soát” là thuộc tính của bản ghi công việc trong mô hình, không phải yêu cầu gửi thư, gọi điện hoặc liên hệ thật. Bài học không thực hiện bất kỳ hoạt động liên hệ nào.

## 10. Các nhánh ngoại lệ cần đặc tả rõ

### 10.1. Nhận trùng quyết định khóa

Cùng khóa chống lặp, cùng nội dung: trả lại kết quả đã ghi. Không tăng số lượng lô khóa, không sinh thêm dòng đối chiếu gốc, không tạo tác vụ tài chính. Cùng khóa nhưng khác nội dung: giữ bản đã nhận và ghi xung đột để làm rõ thẩm quyền, không tùy tiện chọn bản đến sau.

### 10.2. Không tìm thấy lô đích

Ghi lỗi liên kết đầu vào và không đánh dấu “khóa thành công”. Không tìm lô dựa trên tên gần giống, không tự mở rộng sang toàn bộ mặt hàng. Đây là lỗi dữ liệu chưa hoàn tất, không phải cơ sở để đưa ra kết luận chuyên môn.

### 10.3. Một bút toán đảo bị gửi lặp

Lưu khóa bút toán và tham chiếu dòng gốc. `DAO-MP-05` dù được tiếp nhận lại vẫn chỉ giảm 4 đơn vị một lần. Nếu trừ hai lần, tổng đảo thành 8 và số dư thành 89; kết quả đó sai với dữ kiện ca chính. Chống lặp cần áp dụng cho cả sự kiện khóa lẫn bút toán, không chỉ nút bấm giao diện.

### 10.4. Giao diện chưa cập nhật trạng thái khóa

Nhãn cũ trên màn hình không trao quyền ghi cấp. Yêu cầu ghi sổ phải dựa trên trạng thái có thẩm quyền ở thời điểm chấp nhận giao dịch. Khi bị từ chối, biểu mẫu giữ dữ liệu nháp để giải thích lỗi, nhưng không báo “đã ghi thành công” hoặc tự đổi sang lô khác.

### 10.5. Báo cáo thiếu nguồn hoặc thiếu liên kết

Giữ các dòng có bằng chứng ghi sổ nhưng thiếu liên kết trong nhóm ngoại lệ. Công bố nguồn nào chưa đủ và mốc nào chưa được xác nhận. Không đóng phiên là “đối chiếu đầy đủ” nếu chưa biết có bỏ sót bản ghi hay không.

### 10.6. Có đề nghị mở khóa sau khi đối chiếu xong

Hoàn tất đối chiếu chỉ là hoàn tất một nhiệm vụ dữ liệu. Mở khóa nằm ngoài quyết định khóa ban đầu và ngoài bài thực hành này. Không thiết kế một đường chuyển tự động từ `DA_KHOP` của dòng phiếu sang `CHO_GHI_CAP` của lô. Nếu mô hình về sau có quyết định khác, phải có đầu vào có thẩm quyền và lịch sử độc lập, không xóa sự kiện khóa trước đó.

## Lỗi thường gặp và cách sửa

| Cách hiểu sai | Hậu quả trong mô hình dữ liệu | Cách đặc tả lại |
|---|---|---|
| “Khóa lô tức là xóa các phiếu liên quan” | Mất lịch sử và không giải trình được số dư | Giữ phiếu gốc; khóa chỉ chặn ghi cấp mới từ mốc hiệu lực |
| “Đã giao” chỉ là một cột ở đầu phiếu | Bỏ sót dòng nhiều lô hoặc dòng đảo một phần | Xác định bằng sự kiện ở cấp dòng và bút toán liên quan |
| “Số dư 85 thì vẫn ghi thêm được” | Trộn số lượng sổ với quyền giao dịch | Hiển thị riêng số dư và trạng thái chặn ghi cấp |
| “Dòng đảo toàn bộ không cần xem nữa” | Không chứng minh được tổng gốc và tổng đảo | Giữ trong tập lịch sử, lượng ròng bằng 0 |
| “Liên kết thiếu thì lọc đi” | Báo cáo trông hoàn tất nhưng mất bản ghi | Giữ ngoại lệ và công bố mẫu số |
| “Khóa tự phát sinh hoàn toàn bộ cho người bệnh” | Sai phần trách nhiệm và khoản đã thu | Cần quyết định tài chính riêng, phân biệt phải thu và đã thu |
| “Đã đối chiếu là được mở khóa” | Dùng kết quả kiểm tra dữ liệu thay thẩm quyền | Tách hoàn toàn trạng thái đối chiếu khỏi quyết định lô |

## Bài thực hành

Các bài tập độc lập, tăng dần từ tái lập số liệu đến xử lý ngoại lệ và thiết kế; không dùng kết quả bài trước làm đầu vào bài sau. Chỉ xử lý bộ dữ liệu giả lập, không đánh giá thuốc hoặc xây phương án xử lý sản phẩm thật.

1. **Tái lập phạm vi và tổng kiểm soát.** Đầu vào: bảng sáu dòng ở mục 6.1, cùng cơ sở `CS-MP-01`, số dư đầu 120, nguồn đủ đến `500`, chỉ khóa `LO-MP-17`. Đầu ra: năm khóa dòng thuộc phạm vi; số dòng lịch sử/còn ròng; tổng gốc/đảo/ròng/số dư. Giải thích bằng khóa lô vì sao không lấy `PX-MP-03/02`, dù chung đầu phiếu.
2. **Tìm sai lệch bị che bởi tổng ròng.** Đầu vào: một bản xuất chỉ còn bốn dòng đầu của `LO-MP-17`, lượng gốc `12, 8, 10, 5`; nó bỏ `PX-MP-05/01` có gốc 4, đảo 4, ròng 0 nhưng vẫn báo tổng ròng 35. Đầu ra: hai tổng bị thiếu và số dòng lịch sử đúng; đề xuất điều kiện kiểm chứng để không bị thuyết phục chỉ bởi tổng ròng bằng nhau.
3. **Kiểm chứng nháp và phiên bản cũ.** Đầu vào: `NHAP-MP-07` mở lúc phiên bản lô `5`, chưa có dòng sổ; khóa đã ghi ở `501`, phiên bản `6`; sau đó nháp yêu cầu ghi 2 đơn vị, số dư trước yêu cầu 85. Đầu ra: một tiêu chí Given–When–Then gồm phản hồi, nhật ký, số dư, lượng/số dòng tăng thêm và khoản thu tự phát sinh. Không coi thời điểm mở nháp là quyền vượt khóa.
4. **Chống đảo lặp.** Đầu vào: đã có lượng gốc 39, `DAO-MP-05` đảo 4 cho `PX-MP-05/01`, ròng 35 và số dư 85; nhận lại bút toán cùng khóa, cùng nội dung. Đầu ra: tiêu chí chấp nhận cho tổng đảo, số dư, số lần áp dụng nghiệp vụ và tham chiếu phản hồi; thêm một quy tắc khi cùng khóa nhưng nội dung đổi thành 5. Không xây giao dịch điều chỉnh mới từ bản tin xung đột.
5. **Thiết kế bằng chứng theo phiên.** Đầu vào: `PX-MP-04/01` có gốc/ròng 5, hai nguồn chưa khớp mã hồ sơ, chưa có ánh xạ duyệt; kết quả dịch vụ liên kết có `v1` trong ảnh chụp, `v2` đến sau. Nhân viên đối chiếu chỉ được xem mã tham chiếu. Đầu ra: bộ trường cho một dòng đối chiếu, một ngoại lệ mở và liên hệ sang phiên sau; nêu điều kiện bổ sung ánh xạ, giới hạn truy cập và lý do không sửa nội dung kết quả hoặc tự chọn hồ sơ chuẩn.
6. **Thiết kế nhánh tài chính tách khỏi số lượng.** Đầu vào độc lập: `DV-MP-02` giá trị 80.000 đồng, người bệnh chịu/đã trả 30.000, bên chi trả chịu 50.000 nhưng chưa trả; có quyết định hủy đã duyệt, điều chỉnh và hoàn như mục 7.2; không có bút toán đảo số lượng mới. Đầu ra: bảng trước/sau của giá trị dịch vụ, trách nhiệm mỗi bên, tiền hoàn và phải thu; hai tiêu chí chống hoàn lặp và chống tự đổi tổng ròng kho 35. Phân biệt tác động của quyết định hủy với tác động của khóa lô.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. Năm khóa là `PX-MP-01/01`, `PX-MP-02/01`, `PX-MP-03/01`, `PX-MP-04/01`, `PX-MP-05/01`. Có 5 dòng lịch sử, 4 dòng còn ròng; tổng gốc `12+8+10+5+4=39`, đảo 4, ròng 35, số dư `120−35=85`. Dòng `PX-MP-03/02` thuộc `LO-MP-18` nên bị loại theo khóa lô, không theo tên đầu phiếu.
2. Bản xuất chỉ giải thích gốc 35 và đảo 0, thiếu 4 ở cả tổng gốc lẫn tổng đảo; số dòng lịch sử phải là 5 thay vì 4. Tổng ròng 35 chưa phát hiện được lỗi vì `4−4=0`. Kiểm chứng phải so sánh tập khóa dòng gốc và cả ba tổng gốc/đảo/ròng với nguồn, không chỉ một tổng cuối.
3. **Given** nháp chưa ghi sổ dùng phiên bản `5`, lô đã khóa phiên bản `6`; **When** yêu cầu ghi 2 sau mốc `501`; **Then** từ chối có lý do trạng thái/phiên bản, lưu nhật ký tham chiếu nháp và phiên bản hiện hành, không thêm dòng ghi cấp, lượng tăng 0, số dư 85, không tự tạo khoản thu. Nháp chỉ lưu dự kiến, chưa phải sự kiện sổ nên không có quyền ưu tiên.
4. Bản gửi lại hợp lệ phải trả tham chiếu `DAO-MP-05` đã ghi, số lần áp dụng nghiệp vụ vẫn 1, tổng đảo 4, ròng 35, số dư 85. Nhật ký lần nhận có thể tăng, nhưng không tạo bút toán thứ hai; nếu trừ lặp sẽ sai thành đảo 8 và dư 89. Cùng khóa nhưng đổi lượng thành 5 phải ghi xung đột và giữ nguyên bản đã nhận, không tự ghi đè hoặc áp dụng phần chênh.
5. Các trường gồm mã phiên, mốc/ảnh chụp, cơ sở/lô, khóa dòng, gốc 5/đảo 0/ròng 5, tham chiếu hai nguồn và phiên bản liên kết, mã hồ sơ gốc, mã hồ sơ chuẩn chưa kết luận, `so_luong=DA_KHOP`, `dinh_danh=THIEU_LIEN_KET`, mã ngoại lệ và vai trò rà soát. Giữ tham chiếu `v1` trong phiên cũ; phiên sau tham chiếu phiên trước và bằng chứng `v2` được phép xem. Chỉ bổ sung hồ sơ chuẩn khi có ánh xạ đã duyệt, lưu mã sự kiện và cả mã gốc; không tự gộp. Mã tham chiếu đủ cho vai trò này nên không mở nội dung kết quả; phiên bản mới không phải lý do sửa dữ liệu cũ.
6. Bảng dưới biểu diễn nhánh tài chính độc lập sau khi các chứng từ được ghi đủ:

   | Chỉ tiêu | Trước | Sau |
   |---|---:|---:|
   | Giá trị dịch vụ ròng | 80.000 | 0 |
   | Trách nhiệm người bệnh | 30.000 | 0 |
   | Trách nhiệm bên chi trả | 50.000 | 0 |
   | Khoản thu gốc người bệnh trong lịch sử | 30.000 | 30.000 |
   | Hoàn người bệnh đã ghi | 0 | 30.000 |
   | Tiền người bệnh ròng còn giữ | 30.000 | 0 |
   | Đã nhận từ bên chi trả | 0 | 0 |
   | Còn phải thu bên chi trả | 50.000 | 0 |

   **Given** chứng từ hoàn 30.000 đã ghi; **When** nhận lại cùng sự kiện hủy; **Then** trả tham chiếu cũ, tổng hoàn vẫn 30.000. **Given** chỉ có chứng từ tài chính mà chưa có bút toán đảo lượng được duyệt; **When** đối chiếu kho; **Then** dòng `PX-MP-02/01` vẫn ròng 8, tổng ròng ca chính vẫn 35 và số dư 85. Bên chi trả chưa trả nên chỉ giảm phải thu 50.000, không hoàn 50.000. Chính quyết định hủy độc lập và chứng từ đi kèm tạo thay đổi tài chính; khóa lô không tạo các thay đổi đó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `KHOA_GHI_CAP_MOI` của lô và `DA_GHI_SO` của một dòng lịch sử có thể cùng đúng?
2. Hai lịch hẹn trùng có đủ căn cứ kết luận hai dòng phiếu trùng hay gộp hai hồ sơ không?
3. Một dòng lượng 10 có hai bằng chứng thanh toán và hai phiên bản kết quả sẽ gặp rủi ro gì nếu ghép rồi cộng lượng trên mọi hàng?
4. Nguồn sổ chưa xác nhận đủ đến mốc chụp có cho phép công bố “đối chiếu đầy đủ” dù tổng hiện có khớp không?
5. Khác nhau thế nào giữa nhật ký ai xuất báo cáo và bằng chứng phiên đối chiếu được tạo từ nguồn/phiên bản nào?
6. Vì sao `DA_KHOP` không đủ làm đầu vào tự mở khóa hoặc kết luận về chất lượng sản phẩm?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Khóa là trạng thái kiểm soát giao dịch mới; `DA_GHI_SO` là sự thật đã xảy ra ở cấp dòng trước ranh giới khóa. Giữ cả hai giúp chặn đúng mà không xóa lịch sử.
2. Không. Lịch hẹn là kế hoạch tiếp nhận, khác sự kiện ghi sổ và định danh hồ sơ. Phải đối chiếu khóa dòng, nguồn và bằng chứng được phép dùng; gộp hồ sơ cần ánh xạ được phê duyệt và giữ dấu vết.
3. Phép ghép một-nhiều qua hai bảng con có thể tạo bốn hàng, khiến lượng 10 bị cộng thành 40. Tổng hợp tại khóa dòng gốc trước và giữ bằng chứng con riêng để không nhân bản lượng.
4. Không. Tổng khớp trên một tập chưa đầy đủ không chứng minh không bỏ sót bản ghi. Công bố giới hạn nguồn, mốc chưa xác nhận và tổng tạm tính; không đóng phiên như đầy đủ.
5. Nhật ký truy cập trả lời ai đã làm gì, với đối tượng nào và kết quả ra sao. Bằng chứng nguồn gốc trả lời phiên báo cáo dựa trên ảnh chụp, dữ liệu và hoạt động tạo/sửa nào. Cần cả hai để biết người truy cập lẫn tái lập số liệu, không dùng một danh sách người xem thay lịch sử nguồn.
6. `DA_KHOP` chỉ xác nhận bằng chứng dữ liệu trong phạm vi đã khai báo; không trao thẩm quyền ban hành quyết định mới hoặc đánh giá sản phẩm. Quyết định chất lượng vẫn là đầu vào bất khả tri; mở khóa nằm ngoài bài này.

</details>

## Checklist trước khi xuất bản

- [ ] Quyết định đầu vào có mã, phiên bản, cơ sở, lô nội bộ và tham chiếu duyệt; không suy tiêu chí chất lượng từ mã lý do.
- [ ] Kiểm chứng chặn mới có hiệu lực cùng ranh giới ghi khóa/phiên bản, trước khi đối chiếu lịch sử hoàn tất.
- [ ] Nháp dùng phiên bản cũ và yêu cầu đến sau khóa đều không thêm dòng ghi cấp hoặc tự tạo khoản thu.
- [ ] Tập lịch sử có đủ năm khóa dòng của lô đích, giữ cả dòng đảo toàn bộ và loại dòng lô khác cùng đầu phiếu.
- [ ] Tái lập được số dòng `5/4`, tổng `39/4/35` và số dư 85 tại mốc đã khai báo; không cộng nhật ký yêu cầu bị từ chối.
- [ ] Quyết định và bút toán gửi lặp không tạo nghiệp vụ lần hai; cùng khóa khác nội dung được ghi xung đột.
- [ ] Dòng thiếu liên kết vẫn hiển thị, có mã ngoại lệ và vai trò rà soát; không tự gộp hồ sơ hoặc công bố tỷ lệ khớp thiếu mẫu số.
- [ ] Nhánh tài chính giữ khoản thu gốc, hoàn người bệnh 30.000 và giảm phải thu bên chi trả 50.000 theo chứng từ riêng; không tự đổi lượng kho.
- [ ] Mỗi bản xuất ghi mốc, tình trạng đầy đủ nguồn và mã phiên; bằng chứng đến sau tạo phiên mới, không ghi đè `v1` hoặc nội dung kết quả.
- [ ] Quyền xem/xuất giữ đúng phạm vi cơ sở và dữ liệu cần thiết, có nhật ký; tài liệu chỉ dùng dữ liệu giả lập và không mô tả hành động thực tế với sản phẩm.

## Ghi nhớ

Một hồ sơ phân tích đạt yêu cầu của bài phải giúp người khác tái lập các tổng từ đúng dòng gốc, nhận ra giới hạn dữ liệu, phân biệt quyền ghi cấp với số dư và truy được mọi thay đổi. Nó không được biến một quyết định trạng thái giả lập thành kết luận chất lượng, hướng dẫn lâm sàng hoặc hành động thực tế với sản phẩm và người bệnh.

## Tài liệu tham khảo

Các nguồn dưới đây chỉ được dùng cho mô hình định danh, phiên bản và dấu vết dữ liệu. Các trạng thái khóa, mã ca, ranh giới `500/501` và quy tắc tài chính là thiết kế giả lập của bài, không phải quy định mặc định của FHIR hoặc hướng dẫn chuyên môn.

1. [HL7 FHIR R4 — Medication](https://hl7.org/fhir/R4/medication.html): Tra cứu `identifier` và `batch.lotNumber` để phân biệt định danh mặt hàng và lô; khóa lô nội bộ của cơ sở trong bài vẫn phải được đặc tả riêng.
2. [HL7 FHIR R4 — RESTful API](https://hl7.org/fhir/R4/http.html): Tra cứu mục **Managing Resource Contention**, phiên bản và điều kiện `If-Match` để tham khảo kiểm soát cập nhật từ phiên bản cũ; cơ chế này riêng lẻ không chứng minh toàn bộ giao dịch kho đã được kiểm soát nguyên vẹn.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra cứu chủ thể, đối tượng, hành động và kết quả sự kiện khi thiết kế nhật ký xem, xuất báo cáo và kiểm soát truy cập.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): Tra cứu quan hệ nguồn, hoạt động, chủ thể và phiên bản đích để thiết kế bằng chứng tạo/sửa hồ sơ đối chiếu, tách khỏi nhật ký truy cập.
