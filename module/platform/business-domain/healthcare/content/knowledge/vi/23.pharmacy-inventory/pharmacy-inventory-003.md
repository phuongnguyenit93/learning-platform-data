# Theo dõi lô, hạn dùng và vị trí tồn phục vụ cấp phát

> **Trọng tâm bài học:** Theo dõi dữ liệu tồn bằng khóa cơ sở–mặt hàng–lô–vị trí–nhóm quản lý–đơn vị sổ, để tái hiện được từng biến động và cam kết số lượng. **Nguyên tắc cốt lõi:** Số lượng chưa giữ trên sổ không phải quyền sử dụng; metadata hạn dùng và quyết định có thẩm quyền phải có nguồn, phiên bản và phạm vi riêng, không được suy diễn từ nhau.

## Mục tiêu học tập

- Phân biệt vai trò của mặt hàng giả lập, lô, cơ sở, vị trí sổ sách và khóa số dư đầy đủ trong một báo cáo tồn.
- Tính và đối chiếu đúng ba số đo ghi sổ, đã giữ và chưa giữ qua chuyển vị trí, đổi nhóm và giải phóng cam kết.
- Thiết kế cách lưu nguồn và phiên bản metadata, tiếp nhận quyết định độc lập mà không suy ra phê duyệt từ ngày hiển thị.
- Viết tiêu chí nghiệm thu cho sự kiện trùng, xung đột nội dung và hai yêu cầu cập nhật cùng một phiên bản số dư.
- Kiểm chứng quyền đọc theo cơ sở, dấu vết điều chỉnh và ranh giới giữa cam kết tồn, hồ sơ người bệnh và viện phí.

## 1. Phạm vi bài học

Trong vận hành cơ sở y tế, một con số “còn 100” chưa trả lời được số tồn thuộc cơ sở nào, lô nào, đang được ghi nhận ở vị trí nào và có đang bị giữ cho một yêu cầu khác hay không. Bài này phân tích cách hệ thống quản lý **dữ liệu tồn theo lô, thông tin hạn dùng và vị trí sổ sách**, để bộ phận có thẩm quyền nhìn thấy đúng bối cảnh khi xử lý yêu cầu nghiệp vụ ở bước tiếp theo.

> **Ranh giới an toàn:** Toàn bộ mã hàng, lô, vị trí, số lượng và ngày tháng trong bài đều giả lập. Thông tin hạn dùng chỉ là metadata được nguồn có thẩm quyền cung cấp; bài không xác lập thời hạn sử dụng, điều kiện bảo quản hay quy tắc đánh giá chất lượng. Kết luận “được phép dùng cho yêu cầu này” là **đầu vào phê duyệt độc lập, không được suy ra trong bài**. Không có hướng dẫn chọn sản phẩm, liều dùng, thành phần, tìm nguồn hàng hay thực hiện cấp phát thuốc.

Các khái niệm BA cơ bản không được giảng lại. Trọng tâm là ranh giới dữ liệu, trạng thái tồn, sự thay đổi số lượng, quyền thao tác và bằng chứng đối chiếu trong miền nghiệp vụ y tế.

## 2. Mỗi lớp dữ liệu trả lời một câu hỏi khác nhau

### 2.1. Mặt hàng, lô, vị trí và số dư không phải một thực thể

| Đối tượng | Câu hỏi nghiệp vụ | Ví dụ giả lập | Điểm cần phân biệt |
|---|---|---|---|
| Mã mặt hàng | Dòng dữ liệu tồn này thuộc danh mục nào? | `ITEM-SIM-01` | Không phải hồ sơ người bệnh hoặc chỉ định |
| Lô | Các bản ghi nào cùng một định danh lô đã được tiếp nhận? | `LOT-SIM-A` | Cùng mặt hàng có thể có nhiều lô |
| Metadata hạn dùng | Nguồn có thẩm quyền đã cung cấp thông tin gì cho lô? | `2030-06-30`, nguồn `META-07` | Không phải kết luận lô hiện được phép sử dụng |
| Cơ sở | Đơn vị vận hành nào chịu trách nhiệm số dư? | `SITE-SIM-A` | Mã vị trí có thể trùng tên hiển thị giữa các cơ sở |
| Vị trí sổ sách | Số dư đang được hệ thống gán cho vị trí nào? | `LOC-101` | Không mô tả điều kiện bảo quản hoặc bố trí vật lý |
| Nhóm trạng thái quản lý | Số dư nằm trong nhóm quản lý nào? | `NORMAL`, `REVIEW` | Nhãn quản lý không thay thế phê duyệt cho yêu cầu cụ thể |
| Lượt giữ chỗ | Bao nhiêu đơn vị sổ đã được ràng buộc với yêu cầu vận hành? | `RSV-SIM-01` | Không phải bằng chứng đã cấp phát, đã sử dụng hoặc đã thu tiền |
| Quyết định phê duyệt | Một nguồn được ủy quyền đã cho phép hoặc từ chối phạm vi nào? | `DEC-SIM-17`, bản `v2` | Hệ thống bài học chỉ kiểm tra khớp phạm vi và phiên bản |

Một lô có thể xuất hiện ở nhiều vị trí; một vị trí có thể chứa nhiều dòng lô trên sổ. Vì vậy, không dùng mỗi `lot_id` làm khóa của số dư.

Khóa nghiệp vụ trong mô hình giả lập này là:

```text
(site_id, item_id, lot_id, location_id, management_bucket, ledger_unit)
```

`ledger_unit` là đơn vị sổ thống nhất do danh mục giả lập quy định. Bài không thiết kế quy đổi quy cách thực tế. Nếu sự kiện đến mang đơn vị khác, hệ thống đặt sự kiện vào hàng chờ xác minh thay vì tự quy đổi.

### 2.2. Hạn dùng là thuộc tính có nguồn gốc và phiên bản

Một trường ngày hiển thị chưa đủ để giải thích người nào đã nhập, dựa vào tài liệu nào và lần thay đổi nào đang có hiệu lực. Bản ghi metadata cần có:

- Định danh lô và mặt hàng liên quan.
- Giá trị được nguồn cung cấp, định dạng đã được thống nhất trong hợp đồng dữ liệu.
- Mã nguồn, người hoặc hệ thống gửi và thời điểm tiếp nhận.
- Mã phiên bản cùng liên kết đến phiên bản trước nếu có sửa đổi.
- Trạng thái xác nhận metadata và tham chiếu phê duyệt thay đổi, nếu quy trình yêu cầu.

Trong bài này, trường ngày dùng dạng `YYYY-MM-DD` và không chứa giờ. Đây là quy ước lưu dữ liệu của ví dụ, **không phải quy tắc xác định hiệu lực sử dụng trong thực tế**. Nếu nguồn chỉ cung cấp tháng hoặc gửi chuỗi không rõ nghĩa, hệ thống giữ nguyên dữ liệu nguồn trong vùng tiếp nhận và yêu cầu chuẩn hóa có thẩm quyền; không tự thêm ngày cuối tháng.

Không lấy ngày này để tự kết luận “đủ điều kiện”, “còn dùng được” hay để tự chọn lô. Khi cần trình bày một hàng đợi rà soát metadata, BA phải làm rõ tiêu chí do đơn vị phụ trách phê duyệt. Bài không đặt các ngưỡng ngày hoặc quy tắc sắp xếp để thực hiện cấp phát.

## 3. Mô hình số lượng: nhìn thấy tồn chưa có nghĩa là có quyền sử dụng

### 3.1. Ba số đo cơ bản

Với mỗi khóa số dư, mô hình giả lập sử dụng:

```text
on_book_qty    = số lượng đã ghi sổ tại khóa số dư
reserved_qty   = tổng lượng giữ chỗ còn hiệu lực tại khóa số dư
unreserved_qty = on_book_qty - reserved_qty
```

Các bất biến của mô hình:

```text
on_book_qty >= 0
reserved_qty >= 0
reserved_qty <= on_book_qty
unreserved_qty >= 0
```

Đây là các quy tắc toàn vẹn sổ trong bài, không phải quy tắc đánh giá thuốc. `unreserved_qty` nên được đặt tên trên giao diện là **“chưa giữ trên sổ”**, không gọi tắt là “được cấp”. Một số dư lớn hơn 0 vẫn có thể không được phê duyệt cho một yêu cầu cụ thể.

Không lưu `unreserved_qty` như một trường được sửa tay độc lập. Nếu hệ thống có lưu để tăng tốc đọc, nó phải được tính từ cùng phiên bản số dư và có cơ chế đối chiếu lại.

### 3.2. Phê duyệt là đầu vào bất khả diễn giải trong phạm vi bài

Một quyết định giả lập có thể được trao đổi như sau. Đây là mẫu cấu trúc độc lập với tình huống ở mục 6:

```json
{
  "decision_id": "DEC-SIM-17",
  "decision_version": 2,
  "request_id": "REQ-SIM-01",
  "site_id": "SITE-SIM-A",
  "item_id": "ITEM-SIM-01",
  "lot_id": "LOT-SIM-A",
  "location_id": "LOC-101",
  "management_bucket": "NORMAL",
  "lot_metadata_version": "META-07-v2",
  "outcome": "APPROVED",
  "authority_ref": "AUTH-SIM-03"
}
```

`outcome` là kết luận đã được nguồn có thẩm quyền cung cấp. Hệ thống không tính lại nó từ ngày hạn dùng, trạng thái vị trí hay số lượng. Ở ranh giới tích hợp, hệ thống chỉ kiểm tra được nguồn gửi có được ủy quyền không, chữ ký hoặc cơ chế xác thực theo hợp đồng có hợp lệ không, các định danh có khớp không và phiên bản có còn được nguồn xác nhận hay không.

Nếu quyết định vắng mặt, không khớp vị trí hoặc đã bị thay thế, yêu cầu chuyển sang `AWAITING_AUTHORITY_INPUT`. Không biến “chưa có dữ liệu” thành “đã từ chối về chuyên môn”, cũng không tự phê duyệt để hoàn tất luồng.

Khi metadata lô hoặc vị trí thay đổi, các yêu cầu đang dựa trên phiên bản cũ cần được đánh dấu chờ xác nhận lại. Cơ chế đó xử lý tính nhất quán của dữ liệu; nó không tự tạo kết luận mới về khả năng sử dụng thực tế.

## 4. Luồng dữ liệu từ yêu cầu đến giữ chỗ trên sổ

Mục tiêu của luồng là ghi nhận cam kết số lượng chính xác. Luồng **dừng trước mọi thao tác cấp phát thực tế**.

```mermaid
flowchart TD
    A[Nhận yêu cầu vận hành giả lập] --> B[Kiểm tra định danh và khóa yêu cầu]
    B --> C{Yêu cầu đã ghi nhận?}
    C -- Có --> M{Nội dung trùng khớp?}
    M -- Có --> D[Trả lại kết quả đã lưu]
    M -- Không --> N[Báo xung đột dữ liệu]
    C -- Chưa --> E[Đọc số dư và phiên bản metadata]
    E --> F{Có đầu vào phê duyệt khớp phạm vi?}
    F -- Không --> G[Chờ nguồn có thẩm quyền]
    F -- Có --> H{Đủ lượng chưa giữ trên sổ?}
    H -- Không --> I[Ghi nhận thiếu lượng trên sổ]
    H -- Có --> J[Ghi giữ chỗ và nhật ký trong cùng giao dịch]
    J --> K[Trả mã giữ chỗ và phiên bản số dư]
    K --> L[Dừng tại ranh giới dữ liệu tồn]
```

### 4.1. Ranh giới giữa yêu cầu, lịch hẹn, lượt khám và chỉ định

Một yêu cầu tồn có thể mang tham chiếu đến một yêu cầu dịch vụ hoặc chỉ định giả lập, nhưng không được thay thế chúng:

- **Hồ sơ người bệnh** định danh chủ thể trong miền quản lý người bệnh.
- **Lịch hẹn** mô tả việc sắp lịch; hủy lịch không tự chứng minh một cam kết tồn đã được giải phóng.
- **Lượt khám** là phiên vận hành tiếp nhận và xử lý; không dùng số lượt khám làm mã lô.
- **Chỉ định/yêu cầu dịch vụ** là đối tượng nguồn được quản lý riêng; trạng thái của nó không đồng nhất với trạng thái giữ chỗ.
- **Kết quả** là đầu ra được quản lý theo phiên bản; sửa kết quả không được âm thầm sửa lịch sử tồn.

Màn hình tồn tổng hợp chỉ cần `source_request_ref` và các mã giao dịch cần thiết. Không cần sao chép tên, thông tin liên hệ hay nội dung kết quả của người bệnh vào từng dòng số dư.

### 4.2. Cập nhật đồng thời

Hai người cùng nhìn thấy “chưa giữ 50” không có nghĩa mỗi người đều được giữ 40. Hệ thống phải kiểm tra và cập nhật số dư trong cùng giao dịch, theo phiên bản hoặc cơ chế khóa đã chọn.

Ví dụ, cả hai yêu cầu cùng đọc `balance_version = 12`. Yêu cầu thứ nhất giữ thành công và tạo phiên bản 13. Yêu cầu thứ hai không được ghi tiếp dựa vào phiên bản 12; nó phải đọc lại và kiểm tra lượng chưa giữ còn lại. Không dùng bản chụp giao diện cũ làm căn cứ ghi sổ.

`idempotency_key` giúp một lệnh gửi lại do mất kết nối không tạo hai lượt giữ. Cùng khóa và cùng nội dung phải trả lại cùng kết quả. Cùng khóa nhưng nội dung khác phải báo xung đột, không âm thầm cập nhật yêu cầu cũ.

## 5. Chuyển vị trí và đổi nhóm quản lý là hai loại biến động khác nhau

### 5.1. Chuyển vị trí sổ sách

Một giao dịch chuyển vị trí phải liên kết được hai phía giảm và tăng bằng `movement_id`. Đối với bài này, chỉ cho phép chuyển lượng **chưa giữ**; lượng đã giữ cần một quy trình xử lý riêng được phê duyệt trước, không tự kéo lượt giữ sang vị trí mới.

Nếu giao dịch được ghi nhận trong cùng một hệ thống sổ, hai phía phải hoàn tất nguyên tử: hoặc cùng có hiệu lực, hoặc cùng không có hiệu lực. Không để báo cáo tổng cơ sở tăng hoặc giảm tạm thời chỉ do một nửa giao dịch đã chạy.

Nếu hai hệ thống không thể ghi nguyên tử, thiết kế phải có một nhóm sổ trung gian `IN_TRANSIT_LEDGER`, liên kết nguồn/đích và trạng thái chờ đối chiếu. Nhóm này chỉ biểu diễn trạng thái xử lý dữ liệu; nó không mô tả hành trình hoặc thao tác vận chuyển vật lý. Tổng đối chiếu phải bao gồm cả nhóm trung gian và chỉ ghi nhận một lần mỗi sự kiện.

### 5.2. Đổi nhóm trạng thái quản lý

Chuyển 5 đơn vị sổ từ `NORMAL` sang `REVIEW` làm giảm nhóm thứ nhất và tăng nhóm thứ hai ở cùng vị trí. Tổng số ghi sổ không đổi. Nhãn `REVIEW` chỉ nói rằng quy trình dữ liệu đang chờ rà soát; bài không đưa ra nguyên nhân chất lượng hoặc cách xử lý thực tế.

Nếu phạm vi thay đổi đụng tới lượng đang giữ, hệ thống không được giảm `on_book_qty` xuống thấp hơn `reserved_qty`. Cần dừng tự động hoàn tất, đánh dấu các cam kết liên quan chờ xử lý và chuyển đến người có thẩm quyền. Mọi giải phóng hoặc phân bổ lại cam kết phải có giao dịch, lý do và tham chiếu phê duyệt riêng.

### 5.3. Điều chỉnh và sửa sai

Một số lượng nhập sai không nên được “sửa cho đúng” bằng cách thay trực tiếp giá trị lịch sử. Cần ghi giao dịch điều chỉnh hoặc bút toán đảo có tham chiếu bản ghi gốc, lý do, người đề nghị, người duyệt và giá trị trước/sau.

Sửa metadata hạn dùng cũng không phải điều chỉnh số lượng. Nó tạo phiên bản metadata mới, giữ lại lịch sử cũ và đánh dấu các luồng phụ thuộc cần xác nhận lại theo hợp đồng. Không xóa phiên bản cũ để làm báo cáo quá khứ trông như chưa từng có sai sót.

## 6. Sản phẩm mẫu — một lô, hai vị trí, nhiều thay đổi sổ

### 6.1. Dữ kiện độc lập

Cơ sở giả lập `SITE-SIM-A` quản lý `ITEM-SIM-01`, lô `LOT-SIM-A`. Metadata nguồn `META-07-v1` hiển thị ngày `2030-06-30`. Ngày này chỉ để kiểm thử lưu và hiển thị metadata; không được dùng để suy luận phê duyệt. Đơn vị là **đơn vị sổ giả lập**, không đại diện liều hoặc quy cách sản phẩm.

Nguồn có thẩm quyền đã cung cấp các đầu vào phê duyệt giả lập khớp phạm vi cho những cam kết đã có và lượt giữ thêm trong tình huống. Tình huống không yêu cầu người học đánh giá căn cứ của các quyết định đó.

| Vị trí | Nhóm quản lý | Ghi sổ ban đầu | Đã giữ ban đầu | Chưa giữ ban đầu |
|---|---|---:|---:|---:|
| `LOC-101` | `NORMAL` | 80 | 20 | 60 |
| `LOC-102` | `NORMAL` | 30 | 5 | 25 |
| `LOC-102` | `REVIEW` | 0 | 0 | 0 |
| **Tổng** | | **110** | **25** | **85** |

Lần lượt nhận các sự kiện dữ liệu sau:

1. `EVT-SIM-01`: giữ thêm 15 tại `LOC-101`, nhóm `NORMAL`, theo yêu cầu `REQ-SIM-01` và đầu vào phê duyệt tương ứng.
2. `EVT-SIM-02`: chuyển 10 đơn vị chưa giữ từ `LOC-101` sang `LOC-102`, cùng lô và nhóm `NORMAL`.
3. `EVT-SIM-03`: chuyển 8 đơn vị chưa giữ tại `LOC-102` từ `NORMAL` sang `REVIEW`, theo quyết định quản lý đã cung cấp.
4. `EVT-SIM-04`: giải phóng 6 trong lượt giữ của `REQ-SIM-01`, theo sự kiện hủy một phần hợp lệ từ hệ thống nguồn.
5. Hệ thống nhận lại `EVT-SIM-02` với cùng khóa chống trùng và cùng nội dung.

### 6.2. Sổ diễn biến cần đối chiếu

| Sau sự kiện | `LOC-101 / NORMAL`: ghi sổ, giữ, chưa giữ | `LOC-102 / NORMAL`: ghi sổ, giữ, chưa giữ | `LOC-102 / REVIEW`: ghi sổ, giữ, chưa giữ |
|---|---|---|---|
| Ban đầu | 80, 20, 60 | 30, 5, 25 | 0, 0, 0 |
| Giữ thêm 15 | 80, 35, 45 | 30, 5, 25 | 0, 0, 0 |
| Chuyển vị trí 10 | 70, 35, 35 | 40, 5, 35 | 0, 0, 0 |
| Đổi nhóm 8 | 70, 35, 35 | 32, 5, 27 | 8, 0, 8 |
| Giải phóng giữ 6 | 70, 29, 41 | 32, 5, 27 | 8, 0, 8 |
| Nhận lại sự kiện chuyển | 70, 29, 41 | 32, 5, 27 | 8, 0, 8 |

Kết quả cuối:

```text
Tổng ghi sổ  = 70 + 32 + 8 = 110
Tổng đã giữ  = 29 + 5 + 0 = 34
Tổng chưa giữ = 41 + 27 + 8 = 76
Kiểm tra     = 110 - 34 = 76
```

Tổng ghi sổ không đổi vì tình huống chỉ gồm giữ chỗ, giải phóng, chuyển vị trí và đổi nhóm. Số 76 không phải “76 được phép cấp”: nó bao gồm 8 đang ở nhóm `REVIEW`, còn đầu vào phê duyệt vẫn gắn với từng phạm vi yêu cầu. Sự kiện bị gửi lại không làm tổng tăng hoặc giảm lần thứ hai.

Sau đó, nguồn cung cấp `META-07-v2` để đính chính giá trị metadata thành `2030-07-31`. Hệ thống phải giữ được cả hai phiên bản, hiển thị bản hiện hành với nguồn sửa và đưa các yêu cầu phụ thuộc phiên bản cũ vào trạng thái cần xác nhận lại. Không thay số lượng 110 hoặc tự phát sinh phê duyệt chỉ vì giá trị hiển thị thay đổi.

### 6.3. Các nhánh ngoại lệ cần ghi nhận

- **Mất phản hồi sau khi giữ thành công:** gửi lại cùng khóa, trả mã giữ đã có; không giữ thêm lần nữa.
- **Đầu vào phê duyệt ghi `LOC-101` nhưng yêu cầu ghi `LOC-102`:** chờ đầu vào khớp phạm vi, không suy ra rằng cùng lô thì tương đương.
- **Yêu cầu chuyển nhiều hơn lượng chưa giữ:** không ghi một phần ngầm; trả kết quả không hoàn tất theo hợp đồng, kèm số dư và phiên bản để người có quyền rà soát.
- **Đơn vị sổ không thống nhất:** giữ sự kiện ở trạng thái chưa ghi sổ; không quy đổi theo suy đoán.
- **Hai nguồn gửi hạn dùng khác nhau:** lưu bằng chứng xung đột và yêu cầu nguồn có thẩm quyền giải quyết; không ưu tiên ngày xa hơn hoặc gần hơn bằng quy tắc tự đặt.
- **Cùng khóa sự kiện nhưng số lượng thay đổi:** báo xung đột dữ liệu; không coi là bản cập nhật hợp lệ.

### 6.4. Gói đầu ra và các quyết định thiết kế

Sản phẩm bàn giao gồm bảng số dư cuối ở mục 6.2, chuỗi sự kiện có kết quả xử lý, hai phiên bản metadata có liên kết và bộ tiêu chí dưới đây. Sự kiện trùng vẫn có bằng chứng tiếp nhận nhưng tham chiếu kết quả giao dịch gốc; không có thêm biến động số lượng. Khi `META-07-v2` đến, báo cáo hiện hành hiển thị metadata mới, còn các giao dịch cũ vẫn truy được phiên bản đã tham chiếu lúc ghi nhận.

Ba điểm phân tích thiết kế:

1. **Khóa đầy đủ thay cho chỉ mã lô:** cùng `LOT-SIM-A` có ba dòng cuối khác nhau. Nếu ghi đè theo lô, hệ thống không còn giải thích được 8 đơn vị ở nhóm `REVIEW` hoặc vị trí của các cam kết.
2. **Sự kiện hai vế, còn giữ chỗ là cam kết:** chuyển 10 và đổi nhóm 8 phải bảo toàn tổng ghi sổ 110; giữ thêm 15 rồi giải phóng 6 chỉ làm thay đổi tổng đã giữ. Tách hai loại giúp không tạo biến động tồn hoặc doanh thu giả.
3. **Phiên bản và đầu vào có thẩm quyền độc lập:** metadata v2 không tự thay quyết định vốn tham chiếu v1. Giữ lịch sử và đưa yêu cầu phụ thuộc đi xác nhận lại giúp người đối chiếu biết vì sao luồng đang chờ, thay vì nhầm thành thiếu số lượng hoặc đã được phê duyệt.

| Mã | Given — dữ kiện đã có | When — sự kiện kiểm thử | Then — đầu ra và bằng chứng bắt buộc |
|---|---|---|---|
| AC-01 | Ba dòng ban đầu ở mục 6.1; đủ đầu vào có thẩm quyền theo tình huống | Xử lý bốn sự kiện đầu theo thứ tự | Trả ba dòng cuối `70/29/41`, `32/5/27`, `8/0/8`; tổng `110/34/76`; tra được từng sự kiện và hai vế chuyển |
| AC-02 | `EVT-SIM-02` đã được ghi nhận thành công | Nhận lại cùng khóa và nội dung | Trả tham chiếu kết quả gốc; số dư giữ nguyên; chỉ thêm dấu vết tiếp nhận lại, không thêm biến động |
| AC-03 | Khóa của `EVT-SIM-02` đã gắn với lượng 10 | Nhận cùng khóa nhưng nội dung lượng khác | Báo xung đột; không sửa sự kiện gốc hoặc số dư; lưu tham chiếu phục vụ rà soát |
| AC-04 | Yêu cầu ghi `LOC-102`, đầu vào phê duyệt chỉ ghi `LOC-101` | Kiểm tra phạm vi đầu vào | Chuyển `AWAITING_AUTHORITY_INPUT`; không phát sinh lượt giữ mới; không ghi thành kết luận từ chối chuyên môn |
| AC-05 | Có v1 và các yêu cầu phụ thuộc v1 | Tiếp nhận đính chính v2 từ nguồn được ủy quyền | Lưu cả hai bản và nguồn sửa; yêu cầu phụ thuộc chờ xác nhận lại; tổng ghi sổ vẫn 110, không tự sinh quyết định |
| AC-06 | Số dư và lượng giữ hiện hành đã xác định | Một giao dịch sẽ làm lượng giữ vượt ghi sổ | Không ghi biến động; trả kết quả không hoàn tất cùng phiên bản tham chiếu cho người có quyền; nhật ký không chứa dữ liệu người bệnh ngoài nhu cầu |

Nếu một nhánh ngoại lệ ở mục 6.3 xuất hiện, gói đầu ra phải chỉ rõ sự kiện nào **chưa ghi sổ**, lý do chờ hoặc xung đột và mã liên kết để đối chiếu. Không sửa bảng số dư để làm luồng có vẻ đã hoàn tất.

## 7. Quyền truy cập, bằng chứng và ranh giới viện phí

### 7.1. Tách quyền nhìn thấy và quyền làm thay đổi sổ

| Vai trò giả lập | Được làm | Không được tự làm |
|---|---|---|
| Người xem tồn | Xem số dư trong cơ sở được phân quyền, xem nguồn metadata cần thiết | Sửa số dư, xem thông tin người bệnh không cần thiết |
| Nhân viên nhập liệu tồn | Đề nghị chuyển vị trí, ghi nhận sự kiện theo quyền | Tự phê duyệt đề nghị điều chỉnh do chính mình lập |
| Người duyệt nghiệp vụ | Phê duyệt giao dịch thuộc phạm vi được giao | Tạo kết luận ngoài thẩm quyền hoặc sửa lịch sử đã chốt |
| Hệ thống nguồn phê duyệt | Gửi quyết định có định danh và phiên bản | Ghi đè trực tiếp mọi số dư hoặc quyền truy cập |
| Kiểm soát/đối chiếu | Đọc nhật ký, phiên bản và liên kết biến động trong phạm vi | Thay nội dung nhật ký để làm khớp báo cáo |

Đây là ma trận minh họa, không phải mô tả pháp lý hoặc cơ cấu nhân sự bắt buộc. Quyền cần bị giới hạn theo cơ sở, loại thao tác và phạm vi dữ liệu. Người dùng được xem tổng tồn không mặc nhiên được xem danh tính phía sau từng yêu cầu.

Nhật ký tối thiểu gồm mã sự kiện, mã giao dịch, khóa số dư nguồn/đích, số lượng và đơn vị sổ, số dư trước/sau, phiên bản metadata, quyết định liên quan, người/hệ thống thực hiện, người duyệt nếu có, thời điểm nghiệp vụ, thời điểm hệ thống nhận và mã liên kết chuỗi xử lý. Nhật ký bảo vệ khỏi sửa trực tiếp; lỗi được sửa bằng bản ghi mới có liên kết.

### 7.2. Tồn kho và viện phí là hai sổ khác nhau

Giữ chỗ hoặc giải phóng 6 đơn vị sổ không chứng minh đã thu hoặc hoàn bất kỳ khoản tiền nào. Hệ thống viện phí quản lý riêng nghĩa vụ người bệnh, bên bảo hiểm và bên tài trợ; sổ tồn chỉ cung cấp các tham chiếu nghiệp vụ đã được phép chia sẻ.

Nếu dịch vụ giả lập bị hủy sau khi đã thu tiền, cần theo dõi ít nhất hai nhánh độc lập:

- Nhánh tồn: giải phóng hoặc xử lý cam kết theo sự kiện được phê duyệt, lưu kết quả và phiên bản.
- Nhánh tài chính: xác định khoản điều chỉnh, bên chịu và trạng thái hoàn/đối trừ bằng quy trình viện phí riêng.

Một nhánh hoàn tất không tự làm nhánh còn lại hoàn tất. Không lấy số lượng giải phóng nhân với một mức giá suy đoán để tự hoàn tiền. Tương tự, gộp hồ sơ người bệnh trùng hoặc đính chính kết quả chỉ thay đổi tham chiếu theo quy trình có duyệt và lưu vết, không tự xóa hoặc tái ghi các giao dịch tồn đã xảy ra.

## 8. Báo cáo và tiêu chí kiểm chứng dữ liệu

Báo cáo tồn nên cho phép truy từ tổng cơ sở xuống mặt hàng, lô, vị trí và nhóm quản lý. Mỗi báo cáo phải nêu thời điểm chốt, phiên bản hoặc mốc sự kiện đã xử lý, đơn vị sổ và phạm vi quyền của người xem.

Các chỉ số hữu ích trong bài:

- Tổng ghi sổ, đã giữ và chưa giữ, phân theo khóa đầy đủ.
- Số yêu cầu chờ đầu vào phê duyệt, không gộp với số bị nguồn từ chối.
- Số lô có metadata thiếu hoặc xung đột, kèm nguồn và trạng thái xử lý.
- Số giao dịch chuyển vị trí chưa đối chiếu xong, nếu dùng sổ trung gian.
- Số sự kiện trùng đã được nhận diện và số xung đột khóa cần xử lý.
- Số cam kết đang tham chiếu phiên bản metadata đã bị thay thế.

Không cộng số lượng của các mặt hàng hoặc đơn vị không đồng nhất thành một “tổng thuốc” có vẻ so sánh được. Nếu cần tổng hoạt động, dùng số giao dịch hoặc số dòng dữ liệu có nhãn rõ ràng.

Tiêu chí nghiệm thu cho tình huống:

1. Truy vấn cuối tái hiện đúng ba dòng số dư và các phép tính ở mục 6.
2. Mỗi lần chuyển vị trí/đổi nhóm có hai vế liên kết; tổng 110 không đổi.
3. Nhận lại `EVT-SIM-02` không phát sinh biến động thứ hai.
4. Không thể ghi thành công một giao dịch làm lượng đã giữ vượt lượng ghi sổ.
5. Quyết định sai vị trí, sai phiên bản hoặc thiếu nguồn không được âm thầm chấp nhận.
6. Đính chính metadata giữ được lịch sử và không tự tạo biến động số lượng.
7. Người chỉ có quyền một cơ sở không đọc được các dòng cơ sở khác bằng cách sửa bộ lọc.
8. Báo cáo giữ chỗ không khẳng định đã cấp phát, đã sử dụng hoặc đã thanh toán.

## Lỗi thường gặp và cách sửa

| Sai sót | Hậu quả nghiệp vụ | Hướng thiết kế |
|---|---|---|
| Chỉ lưu tổng theo mặt hàng | Không truy được phần tồn thuộc lô/vị trí nào | Số dư theo khóa đầy đủ, tổng là kết quả tổng hợp |
| Gắn một vị trí duy nhất vào lô | Mất dấu khi lô có nhiều dòng tồn | Tách metadata lô khỏi số dư theo vị trí |
| Xem ngày hạn dùng là đủ để phê duyệt | Hệ thống vượt ranh giới trách nhiệm | Tiếp nhận quyết định có thẩm quyền như đầu vào độc lập |
| Đặt tên lượng chưa giữ là “được cấp” | Người xem hiểu sai ý nghĩa con số | Nhãn rõ “chưa giữ trên sổ”, hiển thị trạng thái đầu vào phê duyệt riêng |
| Chỉ ghi một phía chuyển vị trí | Tổng tồn lệch hoặc bị tính hai lần | Giao dịch hai vế liên kết hoặc sổ trung gian có đối chiếu |
| Cho phép sửa thẳng số dư | Không giải thích được nguồn biến động | Sự kiện điều chỉnh/đảo có phê duyệt và tham chiếu |
| Hủy lịch hẹn là tự giải phóng mọi cam kết | Sai trạng thái nếu yêu cầu nguồn chưa được hủy | Xác thực sự kiện và phạm vi liên kết ở hệ thống nguồn |
| Chép thông tin người bệnh vào mọi dòng tồn | Mở rộng dữ liệu nhạy cảm không cần thiết | Chỉ giữ mã tham chiếu, phân quyền truy cập chi tiết |
| Giải phóng giữ đồng nghĩa hoàn tiền | Tồn và tài chính bị đóng sai | Đối chiếu hai nhánh độc lập qua mã liên kết |

## Bài thực hành

Mỗi bài dưới đây là một tình huống độc lập; không cộng số liệu giữa các bài hoặc với sản phẩm mẫu. Các số lượng đều là đơn vị sổ giả lập, không đại diện sản phẩm thực tế.

### Bài 1. Đối chiếu hai vị trí

Dùng bộ dữ kiện **độc lập** với mục 6: cùng một mặt hàng và lô giả lập có 50 đơn vị ghi sổ, 10 đã giữ tại `LOC-A`; 20 ghi sổ, 4 đã giữ tại `LOC-B`; tất cả ban đầu thuộc `NORMAL`. Có đầy đủ đầu vào phê duyệt tương ứng cho các sự kiện dưới đây.

1. Chuyển 12 đơn vị chưa giữ từ `LOC-A` sang `LOC-B`.
2. Giữ thêm 8 tại `LOC-B`.
3. Đổi nhóm 5 đơn vị chưa giữ tại `LOC-B` từ `NORMAL` sang `REVIEW`.
4. Giải phóng 3 trong lượt giữ thêm ở bước 2.
5. Nhận lại sự kiện bước 1, cùng khóa và nội dung.

Hãy lập bảng số dư cuối, tính tổng ghi sổ/đã giữ/chưa giữ và nêu vì sao kết quả không mô tả số lượng được phép sử dụng thực tế.

### Bài 2. Sửa metadata và phân quyền

Nguồn được ủy quyền gửi `META-B-v2` thay `META-B-v1` cho `LOT-B`; yêu cầu `REQ-B` đang giữ chỗ vẫn tham chiếu v1. Không có đầu vào xác nhận lại cho `REQ-B`. Người dùng `USER-A` chỉ được xem `SITE-A` nhưng thử mở đường dẫn chi tiết số dư `SITE-B`.

Hãy lập hai dòng Given–When–Then cho cập nhật metadata và truy cập chéo cơ sở; liệt kê bằng chứng cần lưu cùng ít nhất ba dữ liệu không được tự thay đổi. Không tự đặt tiêu chí chất lượng hoặc căn cứ xác lập hạn dùng.

### Bài 3. Hai yêu cầu cùng phiên bản và một lần gửi lại

Một khóa số dư độc lập có ghi sổ 18, đã giữ 4, phiên bản 5. Hai yêu cầu `REQ-C1`, `REQ-C2` cùng đọc phiên bản 5 và mỗi yêu cầu đề nghị giữ 9. Đầu vào có thẩm quyền của từng yêu cầu đã khớp phạm vi và phiên bản metadata; số lượng là vấn đề duy nhất còn kiểm tra. `REQ-C1` ghi thành công trước và tạo phiên bản 6. Sau đó `REQ-C2` tới bước ghi, rồi `REQ-C1` được gửi lại cùng khóa chống trùng và cùng nội dung.

Hãy lập bảng kết quả ba lần xử lý, số dư cuối và lý do không được hoàn tất cả hai lượt giữ. Thêm kết quả nếu lần gửi lại `REQ-C1` dùng cùng khóa nhưng đổi lượng thành 8.

### Bài 4. Đối chiếu chuyển vị trí qua sổ trung gian

Hai hệ thống sổ của cùng cơ sở giả lập không thể ghi cùng một giao dịch nguyên tử. Cùng một mặt hàng/lô/đơn vị, vị trí nguồn có ghi sổ 42, giữ 7; vị trí đích có ghi sổ 10, giữ 2; `IN_TRANSIT_LEDGER` ban đầu bằng 0 và không có giữ chỗ. Giao dịch dữ liệu `MOVE-D` chuyển 8 đơn vị chưa giữ; mọi tham chiếu quản lý cần thiết đã được cung cấp. Chặng nguồn đã ghi thành công: nguồn giảm 8, sổ trung gian tăng 8. Chặng đích chưa được xác nhận; sau đó có thể nhận xác nhận thành công hoặc nhận lại thông điệp đã xử lý.

Thiết kế bảng báo cáo ở trạng thái chờ và sau xác nhận thành công; chỉ rõ tổng ghi sổ, tổng giữ và tổng chưa giữ ở mỗi trạng thái. Viết ba quy tắc nghiệm thu cho nhận lại thông điệp nguồn, chặng đích chưa xác nhận và xác nhận đích thành công. Không mô tả thao tác vận chuyển hoặc bảo quản thực tế.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1.**

| Dòng số dư cuối | Ghi sổ | Đã giữ | Chưa giữ |
|---|---:|---:|---:|
| `LOC-A / NORMAL` | 38 | 10 | 28 |
| `LOC-B / NORMAL` | 27 | 9 | 18 |
| `LOC-B / REVIEW` | 5 | 0 | 5 |
| **Tổng** | **70** | **19** | **51** |

Tổng ghi sổ giữ nguyên 70; lượng đã giữ là `10 + 4 + 8 - 3 = 19`. Nhận lại sự kiện chuyển không đổi số dư. Con số 51 chỉ biểu diễn phần chưa giữ trên sổ và bao gồm nhóm `REVIEW`; mọi kết luận phê duyệt nằm ngoài phép tính này.

**Bài 2.**

| Given | When | Then |
|---|---|---|
| `REQ-B` đang phụ thuộc `META-B-v1`, chưa có xác nhận lại | Nguồn được ủy quyền gửi `META-B-v2` | Lưu v2 cùng nguồn và liên kết v1; đánh dấu `REQ-B` chờ xác nhận lại; vẫn truy được v1 |
| `USER-A` chỉ có quyền đọc `SITE-A` | Gọi đường dẫn chi tiết số dư `SITE-B` | Dịch vụ từ chối, không trả nội dung số dư hoặc người bệnh của `SITE-B`; ghi dấu vết truy cập bị từ chối |

Không tự đổi số dư, không xóa metadata v1, không tự phát sinh quyết định phê duyệt, không mở rộng quyền của `USER-A`. Bằng chứng gồm mã nguồn gửi, hai phiên bản metadata, tham chiếu `REQ-B`, người dùng, phạm vi yêu cầu, thời điểm và kết quả xử lý. Cách này giữ được lý do luồng chờ mà không làm lộ dữ liệu cơ sở khác.

**Bài 3.**

| Lần xử lý | Kết quả | Ghi sổ / giữ / chưa giữ | Phiên bản số dư |
|---|---|---|---:|
| `REQ-C1` lần đầu | Ghi thêm một lượt giữ 9 | 18 / 13 / 5 | 6 |
| `REQ-C2` sau đó | Bản đọc 5 đã cũ; đọc lại thấy chỉ còn 5, không ghi thêm giữ 9 | 18 / 13 / 5 | 6 |
| `REQ-C1` gửi lại, cùng khóa và nội dung | Trả kết quả lượt giữ đã có, không tạo giữ mới | 18 / 13 / 5 | 6 |

Nếu lần gửi lại đổi lượng thành 8 thì báo xung đột khóa và giữ nguyên kết quả gốc. Phê duyệt khớp phạm vi không làm tăng lượng chưa giữ: chấp nhận cả hai yêu cầu sẽ tạo `4 + 9 + 9 = 22` lớn hơn ghi sổ 18. Chỉ dấu vết nhận lại hoặc từ chối được ghi thêm; chúng không làm tăng phiên bản **số dư** khi số dư không đổi.

**Bài 4.** Các bộ ba dưới đây theo thứ tự ghi sổ / giữ / chưa giữ.

| Trạng thái | Nguồn | Trung gian | Đích | Tổng |
|---|---|---|---|---|
| Chờ xác nhận đích | 34 / 7 / 27 | 8 / 0 / 8 | 10 / 2 / 8 | 52 / 9 / 43 |
| Đích đã ghi thành công | 34 / 7 / 27 | 0 / 0 / 0 | 18 / 2 / 16 | 52 / 9 / 43 |

Ba quy tắc: (1) Given chặng nguồn đã ghi, When cùng thông điệp nguồn được gửi lại, Then trả kết quả gốc, không giảm thêm 8 hoặc tăng trung gian thêm 8. (2) Given chặng đích chưa xác nhận, When lập báo cáo, Then giữ `MOVE-D` ở trạng thái chờ và tính cả 8 ở trung gian; không tự coi là hoàn tất hoặc hoàn tác chỉ do chưa có phản hồi. (3) Given 8 đang ở trung gian, When xác nhận đích hợp lệ được ghi nhận, Then giảm trung gian và tăng đích đúng một lần bằng hai vế liên kết; nhận lại xác nhận không ghi thêm biến động. Nhờ vậy tổng 52 được giữ nguyên ở mọi mốc đối chiếu, còn cam kết giữ 9 không bị tự di chuyển.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã lô không đủ làm khóa số dư dù tên lô là duy nhất trong màn hình đang xem?
2. “Chưa giữ trên sổ” khác gì với kết luận được nguồn có thẩm quyền cho phép cho một yêu cầu?
3. Metadata nguồn chỉ có tháng thì hệ thống có được tự thêm ngày cuối tháng để hoàn tất trường dữ liệu không? Vì sao?
4. Dấu vết nguồn gốc của bản metadata và nhật ký một lần đọc bị từ chối trả lời hai câu hỏi khác nhau nào?
5. Một thay đổi nhóm quản lý chạm tới cam kết đang giữ cần làm gì để không vi phạm bất biến số dư?
6. Tại sao nhận sự kiện hủy lịch hẹn chưa đủ để kết luận đã giải phóng tồn và hoàn tiền?
7. Báo cáo tổng hợp có thể cộng mọi mặt hàng, mọi đơn vị thành một tổng số lượng chung không? Điều gì xảy ra nếu vẫn cộng?

<details>
<summary>Mở đáp án Câu hỏi 1–7</summary>

1. Một lô có thể có số dư ở nhiều cơ sở, vị trí, nhóm quản lý hoặc đơn vị sổ. Khóa đầy đủ giữ các dòng riêng biệt; tên hiển thị trên một màn hình không bảo đảm định danh của toàn hệ thống.
2. “Chưa giữ” chỉ là phép trừ ghi sổ trừ đã giữ. Quyết định có thẩm quyền là đầu vào độc lập, gắn với yêu cầu, phạm vi và phiên bản; lượng dương không chứng minh quyết định đó đã tồn tại.
3. Không. Tự thêm ngày tạo dữ liệu nguồn chưa cung cấp và làm sai ý nghĩa metadata; cần giữ bằng chứng gốc, đưa vào luồng chuẩn hóa có thẩm quyền mà không tự đánh giá khả năng sử dụng.
4. Dấu vết nguồn gốc giải thích ai hoặc hệ thống nào tạo/sửa bản metadata, từ phiên bản nào. Nhật ký lần đọc ghi ai yêu cầu truy cập, trong phạm vi nào và hệ thống đã xử lý ra sao; nó không thay thế lịch sử tạo dữ liệu.
5. Không tự giảm ghi sổ xuống dưới lượng đã giữ. Dừng hoàn tất tự động, đánh dấu cam kết liên quan chờ xử lý và yêu cầu người có thẩm quyền giải quyết bằng giao dịch có lý do, liên kết và phê duyệt riêng.
6. Lịch hẹn, yêu cầu nguồn, giữ chỗ và tài chính là các đối tượng khác nhau. Phải xác thực sự kiện và phạm vi để xử lý cam kết; nghĩa vụ người bệnh, bảo hiểm hoặc bên tài trợ và hoàn/đối trừ vẫn do nhánh viện phí xác nhận riêng.
7. Không khi đơn vị hoặc mặt hàng không đồng nhất. Tổng đó che mất ý nghĩa và có thể gây so sánh sai; báo cáo nên tách theo khóa/đơn vị hoặc dùng số giao dịch có nhãn rõ ràng.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi số dư có đủ cơ sở, mặt hàng giả lập, lô, vị trí, nhóm quản lý và đơn vị sổ; hai vị trí cùng lô không ghi đè nhau.
- [ ] Tái hiện được ba dòng cuối của sản phẩm mẫu và tổng ghi sổ 110, đã giữ 34, chưa giữ 76.
- [ ] Kiểm tra được bất biến không âm và đã giữ không vượt ghi sổ sau từng sự kiện, không chỉ ở kết quả cuối.
- [ ] Mỗi chuyển vị trí hoặc đổi nhóm có hai vế liên kết; nếu qua hai hệ thống, báo cáo tính cả sổ trung gian để không mất hoặc nhân đôi số dư.
- [ ] Gửi lại cùng khóa/cùng nội dung trả kết quả gốc; cùng khóa/khác nội dung bị báo xung đột mà không sửa lịch sử.
- [ ] Hai yêu cầu cùng đọc một phiên bản không thể ghi giữ vượt lượng chưa giữ bằng bản chụp cũ.
- [ ] Metadata có nguồn, phiên bản, bản trước và dấu vết đính chính; thay đổi metadata không tự đổi số lượng hoặc tạo quyết định.
- [ ] Đầu vào phê duyệt thiếu, lệch phạm vi hoặc chưa được xác nhận lại đưa yêu cầu sang chờ, không bị suy thành phê duyệt hoặc từ chối chuyên môn.
- [ ] Kiểm tra từ dịch vụ rằng người chỉ có quyền một cơ sở không đọc được cơ sở khác; báo cáo tồn không sao chép thông tin người bệnh không cần thiết.
- [ ] Giải phóng cam kết, gộp hồ sơ, sửa kết quả và hoàn tiền có tham chiếu riêng; không tự xóa giao dịch tồn hoặc kết luận bên nào đã thanh toán.
- [ ] Nội dung chỉ dùng dữ liệu giả lập và vị trí sổ sách; không có hướng dẫn lựa chọn, bảo quản, xác lập hạn dùng hay thao tác cấp phát thực tế.

## Kết luận

Theo dõi lô, hạn dùng và vị trí tồn là bài toán về **định danh, nguồn dữ liệu, cam kết số lượng và khả năng truy vết**. Thiết kế tốt cho biết một con số đến từ đâu, thuộc phạm vi nào, đang bị ràng buộc bởi yêu cầu nào và thay đổi qua giao dịch nào. Nó không biến dữ liệu tồn thành kết luận chuyên môn, không nhầm giữ chỗ với cấp phát và không lấy biến động tồn thay cho nghĩa vụ viện phí.

## Tài liệu tham khảo

- [HL7 FHIR R5 — InventoryItem](https://hl7.org/fhir/R5/inventoryitem.html): Tra cứu cách biểu diễn định danh và thuộc tính đối tượng tồn, tách mô tả dữ liệu tồn khỏi ý nghĩa lâm sàng; tài nguyên này ở mức Draft trong R5.
- [HL7 FHIR R5 — InventoryReport](https://hl7.org/fhir/R5/inventoryreport.html): Tra cứu báo cáo ảnh chụp số dư và biến động, danh sách theo vị trí hoặc trạng thái; dùng để đối chiếu ranh giới giữa báo cáo tồn và đối tượng nghiệp vụ khác. Tài nguyên ở mức Trial Use trong R5.
- [HL7 FHIR R5 — Provenance](https://hl7.org/fhir/R5/provenance.html): Tra cứu nguồn gốc tạo/sửa dữ liệu, tác nhân và tham chiếu tới phiên bản cụ thể, phục vụ lưu vết đính chính metadata.
- [HL7 FHIR R5 — AuditEvent](https://hl7.org/fhir/R5/auditevent.html): Tra cứu sự kiện kiểm toán, tác nhân, đối tượng, quyết định truy cập và bảo vệ tính toàn vẹn nhật ký; phân biệt với nguồn gốc của phiên bản dữ liệu.

Các nguồn trên hỗ trợ mô hình dữ liệu và truy vết. Khóa số dư, nhóm quản lý, công thức giữ chỗ và mã trạng thái trong bài là lựa chọn của mô hình giả lập, không phải bộ quy tắc FHIR bắt buộc hoặc căn cứ xác lập điều kiện sử dụng thực tế.
