# Thực hành hoàn tất một lần giao có người nhận thay và thu hộ

> **Trọng tâm bài học:** Hoàn tất một lần giao có người nhận thay bằng bộ bằng chứng liên kết đúng người, đúng tập kiện và đúng khoản COD ròng. **Nguyên tắc cốt lõi:** Chỉ chấp nhận kết quả sau khi kiểm chứng đủ điều kiện; quét trùng, đồng bộ muộn hoặc lệch tiền nộp không được làm sai sự thật hàng đã giao và người đang giữ tiền.

## Mục tiêu học tập

- Phân biệt đơn hàng, vận đơn, từng kiện và lần giao khi lập hồ sơ hoàn tất.
- Kiểm chứng phạm vi, hiệu lực và nguồn xác thực của chấp thuận nhận thay trước khi bàn giao.
- Tính COD ròng, số còn thiếu và trách nhiệm giữ tiền từ phiếu thu và bảng kê nộp tiền.
- Xử lý riêng quét trùng, gửi lại yêu cầu và sự kiện đến sai thứ tự mà không ghi trùng hàng hoặc tiền.
- Thiết kế tiêu chí nghiệm thu cho giao đủ, giao một phần ngoài quy tắc và hoàn tất ngoại tuyến có bằng chứng.

Một lần giao không hoàn tất chỉ vì nhân viên đã quét đủ mã kiện hoặc bấm “Đã giao”. Với giao có người nhận thay và thu hộ, cần nối được ba việc: **đúng người được phép nhận, đúng hàng đã bàn giao và đúng khoản tiền thực thu**. Ba việc này phải cùng thuộc một lần giao, kể cả khi thiết bị mất kết nối hoặc máy chủ nhận nhật ký sai thứ tự.

Bài thực hành dưới đây đặt người học vào việc phân tích điều kiện hoàn tất, đọc nhật ký giao nhận, sửa bản ghi đề xuất và viết tiêu chí nghiệm thu. Toàn bộ mã, thời điểm, số tiền và vai trò đều là dữ liệu giả lập. Quy tắc nhận thay, thu tiền và làm việc ngoại tuyến là quy ước của tình huống, không phải quy định áp dụng chung cho mọi hãng vận chuyển.

## 1. Hồ sơ tình huống và các quy tắc đã chốt

### 1.1. Phân biệt các đối tượng phải theo dõi

Ngày thực hành là **18/06/2026**, tất cả thời điểm dùng múi giờ **UTC+07:00**. Nhân viên giao hàng `NV-17` đang thực hiện lần giao đầu tiên cho một vận đơn hàng thông thường, không thuộc nhóm hàng hạn chế.

| Đối tượng | Mã giả lập | Ý nghĩa trong tình huống |
|---|---|---|
| Đơn hàng | `DH-042` | Yêu cầu mua hàng, gồm hai dòng hàng; tổng tiền hàng 1.200.000 đồng |
| Vận đơn | `VD-042` | Hồ sơ vận chuyển của đơn, gồm hai kiện và một khoản COD phải thu |
| Kiện hàng | `K-042-01`, `K-042-02` | Hai đơn vị vật lý có mã riêng, phải bàn giao cùng nhau |
| Lần giao | `LG-042-01` | Một lượt giao do `NV-17` thực hiện, có thời điểm, kết quả và bằng chứng riêng |
| Khoản phải thu | `COD-042-v1` | Khoản COD đã chốt cho vận đơn trong lần giao này |
| Chấp thuận nhận thay | `UQ-042` | Bằng chứng cho phép người khác nhận đủ hai kiện trong `LG-042-01` |

Không đồng nhất một lượt quét với một kiện mới; không đồng nhất một vận đơn với một lần giao. Nếu phải giao lại vào ngày khác thì đó là lần giao mới, không sửa kết quả lần này để che mất lịch sử. Trong ca gốc `VD-042`, chỉ có một vận đơn và một lần giao; không cộng thêm dữ liệu của ca mẫu hoặc các biến thể độc lập.

Lúc 09:15, hai kiện đã được giao cho `NV-17`, đều có trạng thái **Đang giao**. Vận đơn cũng đang giao. Chưa có kiện nào được bàn giao cho người nhận và khoản COD chưa được thu.

### 1.2. Khoản COD và cách tính tiền

| Thành phần | Số tiền |
|---|---:|
| Tiền hàng chưa thanh toán | 1.200.000 đồng |
| Phí giao hàng thu từ người nhận | 30.000 đồng |
| **COD phải thu theo `COD-042-v1`** | **1.230.000 đồng** |

Không có khoản trả trước, giảm trừ, phụ phí khác hoặc lần thu trước. Nhân viên không được tự sửa số phải thu vì người nhận thay đề nghị giảm giá. Mọi thay đổi được phê duyệt phải tạo phiên bản nghĩa vụ thu mới và có dấu vết, không ghi đè phiên bản đang dùng.

Quy tắc tiền mặt của ca này:

- Thu đủ **1.230.000 đồng** trước khi giao hàng ra khỏi quyền kiểm soát của nhân viên.
- Người nhận thay đưa **1.500.000 đồng**; nhân viên trả lại **270.000 đồng**.
- Khoản thu hộ ròng phát sinh là `1.500.000 - 270.000 = 1.230.000 đồng`.
- Đây là số tăng trách nhiệm giữ tiền COD của nhân viên. Không dùng nó để suy ra tổng tiền mặt trong ví, vì bài không cung cấp tiền lẻ đầu ca hay tiền riêng.
- “Đã thu từ người nhận” khác “Đã nộp tiền” và khác “Đã đối soát”. Hoàn tất giao không tự động hoàn tất vòng đời tiền COD.

### 1.3. Điều kiện cho người nhận thay

Chủ hàng cho phép nhận thay đối với vận đơn này, nhưng phải có chấp thuận được xác thực từ người nhận chính qua kênh đã đăng ký. Lời nói của người đứng ở địa chỉ giao hoặc ảnh chụp một đoạn chat rời rạc không đủ để thay thế xác nhận đó.

Trong tình huống, lúc 10:08 hệ thống đã ghi nhận `UQ-042` với các thuộc tính sau:

| Thuộc tính | Giá trị cần dùng |
|---|---|
| Nguồn xác nhận | Kênh đã đăng ký của người nhận chính, đã được hệ thống xác thực |
| Người được nhận thay | Mã vai trò `NT-042`, tên hiển thị đã che bớt `C. N.` |
| Phạm vi hàng | Cả `K-042-01` và `K-042-02` của `VD-042` |
| Phạm vi lần giao | Chỉ `LG-042-01` |
| Thời hạn hiệu lực | Từ 10:08 đến 10:30 cùng ngày |
| Điều kiện | Nhận đủ hai kiện và thanh toán đủ COD; không được nhận một phần |
| Tình trạng | Đã xác nhận, không bị thu hồi tại thời điểm kiểm tra trước bàn giao |

Nhân viên đã đối chiếu người có mặt với thông tin nhận thay theo quy trình được cho phép. Bài không yêu cầu chụp giấy tờ tùy thân, sao chép số giấy tờ hay lưu mã xác thực bí mật. Hồ sơ chỉ lưu phương thức kiểm tra, kết quả, thời điểm và tham chiếu bằng chứng có quyền truy cập phù hợp.

Người nhận thay xác nhận bằng **tên/vai trò của chính mình**, không ký hoặc ghi nhận như thể người nhận chính trực tiếp nhận hàng. Bằng chứng giao hàng phải thể hiện rõ quan hệ nhận thay.

### 1.4. Quy tắc ngoại tuyến của ca giao

Từ 10:09 đến 11:00, thiết bị không có kết nối. Hệ thống của tình huống cho phép giao ngoại tuyến khi:

1. Chấp thuận nhận thay đã được xác thực trực tuyến, còn hiệu lực và có bản tham chiếu dùng được trên thiết bị.
2. Nhân viên đối chiếu đủ hai kiện, đủ tiền và đúng người trước bàn giao.
3. Thiết bị lưu được nhật ký, chứng từ thu tiền và bằng chứng giao hàng có mã định danh để đồng bộ lại.
4. Giao diện phân biệt rõ **“Đã bàn giao, chờ đồng bộ”** với kết quả đã được máy chủ tiếp nhận.

Không suy ra rằng bất kỳ mất mạng nào cũng được phép giao. Nếu chưa xác thực được quyền nhận thay hoặc không lưu được bằng chứng cần thiết, không dùng nút hoàn tất ngoại tuyến để bỏ qua điều kiện.

## 2. Dữ liệu đầu vào để làm bài

### 2.1. Nhật ký tại điểm giao và thứ tự máy chủ tiếp nhận

`occurred_at` là thời điểm nghiệp vụ được ghi nhận trên thiết bị; `received_at` là lúc máy chủ nhận được sự kiện. Cột “Nội dung” mô tả dữ kiện của bài, chưa có nghĩa mọi bản ghi đã được hệ thống chấp nhận là kết quả cuối cùng.

| Mã sự kiện | `occurred_at` | Nội dung | `received_at` |
|---|---|---|---|
| `EV-01` | 09:15:00 | Bàn giao hai kiện cho `NV-17` để thực hiện `LG-042-01` | 09:15:01 |
| `EV-02` | 10:06:00 | Nhân viên đến điểm giao | 10:06:02 |
| `EV-03` | 10:08:00 | Xác thực chấp thuận nhận thay `UQ-042` | 10:08:03 |
| `EV-04` | 10:10:00 | Quét `K-042-01`, kiểm tra đúng kiện, chưa bàn giao | 11:00:04 |
| `EV-05` | 10:10:04 | Quét lại `K-042-01` vì thiết bị phản hồi chậm | 11:00:05 |
| `EV-06` | 10:11:00 | Quét `K-042-02`, kiểm tra đúng kiện, chưa bàn giao | 11:00:02 |
| `EV-07` | 10:12:00 | Thu tiền mặt: nhận 1.500.000, trả lại 270.000; chứng từ `PT-042` | 11:00:03 |
| `EV-08` | 10:13:00 | Bàn giao thực tế cả hai kiện cho `NT-042`; hồ sơ `POD-042` được lưu trên thiết bị | 11:00:06 |
| `EV-09` | 10:14:00 | Gửi yêu cầu hoàn tất `LG-042-01`, tham chiếu `POD-042`, `PT-042`, `UQ-042` | 11:00:01 |
| `EV-09` gửi lại | 10:14:00 | Thiết bị thử gửi lại nguyên yêu cầu do chưa thấy phản hồi | 11:01:00 |

Đồng hồ thiết bị đã được đối chiếu trong phạm vi chấp nhận của tình huống. Máy chủ vẫn phải kiểm tra quan hệ giữa các sự kiện và tham chiếu chứng từ, không chỉ sắp xếp theo đồng hồ thiết bị rồi tin mọi bản ghi.

Tại 10:13, hai kiện nguyên niêm phong theo kiểm tra của ca này, người nhận thay nhận đủ và xác nhận đã nhận. Không có yêu cầu mở kiện, đổi hàng, từ chối hàng hay giảm tiền. `POD-042` có danh sách hai mã kiện, vai trò người nhận thay, tham chiếu chấp thuận, xác nhận nhận hàng và thời điểm bàn giao. Minh họa này không chứa ảnh chữ ký, khuôn mặt, số điện thoại hoặc địa chỉ thật.

### 2.2. Bản ghi đề xuất có lỗi

Một thiết kế ứng dụng đang tạo bản tổng hợp sau. Đây là **bản nháp cần thẩm định**, chưa được coi là dữ liệu đã ghi sổ:

```json
{
  "attempt_id": "LG-042-01",
  "waybill_id": "VD-042",
  "parcel_count_delivered": 3,
  "receiver_role": "ORIGINAL_RECIPIENT",
  "authorization_ref": null,
  "cod_due_vnd": 1230000,
  "cod_collected_vnd": 1500000,
  "cod_status": "SETTLED",
  "delivery_status": "DELIVERED",
  "delivered_at": "2026-06-18T11:00:01+07:00"
}
```

Bản nháp này đếm số lượt quét thay vì số kiện, bỏ mất tiền thối và người nhận thay, dùng thời gian nhận yêu cầu làm thời gian giao thực tế, đồng thời bỏ qua trạng thái bàn giao/đối soát tiền. Không “sửa cho đẹp” bằng cách xóa nhật ký gốc; cần chỉ ra quy tắc tổng hợp đúng.

## 3. Khung quyết định nghiệp vụ để tự kiểm tra lập luận

### 3.1. Điều kiện chấp nhận hoàn tất

Với **riêng chính sách đã nêu trong bài**, máy chủ chỉ chấp nhận kết quả “Giao đủ cho người nhận thay” khi đồng thời có các điều kiện sau:

| Nhóm điều kiện | Điều cần chứng minh |
|---|---|
| Đúng phạm vi | Lần giao thuộc đúng vận đơn, nhân viên có trách nhiệm thực hiện; không dùng bằng chứng của lần giao khác |
| Đủ kiện | Tập kiện phải giao là `{K-042-01, K-042-02}` và tập kiện thực giao bằng đúng tập đó |
| Đúng người | Người nhận thực tế là `NT-042`, được xác nhận qua `UQ-042` cho đúng lần giao và hai kiện |
| Đúng thời điểm chấp thuận | Chấp thuận còn hiệu lực tại thời điểm bàn giao thực tế, không bị thu hồi theo quy tắc kiểm tra của ca |
| Đủ tiền | Phiếu thu hợp lệ cho đúng nghĩa vụ `COD-042-v1`, số ròng bằng 1.230.000 đồng |
| Đủ bằng chứng | POD ghi người nhận thay, đủ mã kiện, xác nhận nhận hàng và thời điểm; các tham chiếu mở được theo quyền |
| Không ghi hai lần | Yêu cầu chưa được áp dụng trước đó; không phát sinh lần thu hoặc chuyển trách nhiệm kiện trùng |
| Không xung đột | Không có kết quả cuối hợp lệ khác hoặc sự cố chưa giải quyết làm mâu thuẫn quyền giữ kiện |

Quét mã chỉ chứng minh đã đọc đúng mã trong một ngữ cảnh. Ở 10:10, nhân viên quét kiện để đối chiếu trước khi bàn giao, nên không được suy ra người nhận đã nhận kiện ngay lúc đó. Tương tự, tạo phiếu thu không thay thế bằng chứng bàn giao hàng.

### 3.2. Tách trạng thái nghiệp vụ và trạng thái truyền dữ liệu

Có thể dùng bộ trạng thái minh họa sau; tên cụ thể tùy hệ thống nhưng ý nghĩa không được nhập nhằng:

```mermaid
flowchart TD
  A["Đang giao: nhân viên giữ hai kiện"] --> B{"Đúng người được phép nhận thay và đủ kiện?"}
  B -->|Không| X["Chưa bàn giao: giữ kiện và xử lý ngoại lệ"]
  B -->|Có| C["Thu đủ COD ròng, nhân viên giữ tiền và lưu phiếu thu"]
  C --> D["Bàn giao đủ hai kiện, lưu POD"]
  D --> E["Thiết bị: đã bàn giao, chờ đồng bộ"]
  E --> F{"Máy chủ đủ bằng chứng hợp lệ?"}
  F -->|Chưa đủ| G["Chờ dữ kiện, không giao lại hoặc thu lại"]
  G -->|Dữ kiện bổ sung| F
  F -->|Xung đột| H["Chờ xử lý ngoại lệ, giữ sự thật hàng và tiền"]
  F -->|Đủ và khớp| I["Giao đủ được tiếp nhận một lần"]
  I -->|Sau đó có xác nhận nộp tiền| J["Đã bàn giao tiền, chờ đối soát"]
  J -->|Khớp phiếu thu và số tiền| K["Đã đối soát khớp"]
```

Trên máy chủ, trong lúc chưa nhận đủ dữ liệu, có thể giữ kết quả hoàn tất ở **chờ xác minh** mà chưa phát sự kiện giao thành công cho các hệ thống sau. Trên thiết bị, phải giữ sự thật “đã bàn giao, chờ đồng bộ”, không hướng dẫn nhân viên giao lại hay thu lại tiền vì máy chủ chưa xác nhận.

Nếu dữ kiện đồng bộ về có mâu thuẫn, việc tạm dừng chấp nhận tự động không có nghĩa hàng tự quay lại tay nhân viên. Phải tạo ngoại lệ truy vết hàng và tiền thực tế, thay vì đơn giản đặt lại mọi trạng thái rồi cho thực hiện lại.

### 3.3. Hai kiểu trùng khác nhau

- **Gửi lại cùng sự kiện:** Hai lần máy chủ nhận `EV-09` có cùng định danh yêu cầu và cùng nội dung. Lần nhận sau phải trả lại kết quả đã có, không ghi thêm một lần giao hoặc một khoản thu.
- **Hai sự kiện nhưng cùng thao tác nghiệp vụ:** `EV-04` và `EV-05` có mã sự kiện khác nhau nhưng cùng quét `K-042-01` trong cùng bước đối chiếu của `LG-042-01`. Có thể lưu cả hai để phân tích thiết bị, nhưng tập kiện hợp lệ chỉ chứa mã kiện đó một lần.

Không loại bỏ mọi lần quét sau của một kiện trong toàn hệ thống: kiện có thể được quét hợp lệ ở kho, khi xuất tuyến, khi giao lại hoặc khi hoàn. Việc phát hiện trùng phải xét mã kiện, lần giao, loại thao tác và ngữ cảnh nghiệp vụ. Nếu cùng mã sự kiện mà nội dung khác nhau, đó là xung đột dữ liệu cần kiểm tra, không âm thầm chọn bản đến sau.

## 4. Sản phẩm mẫu — Ví dụ hoàn chỉnh

Đây là **ca mẫu độc lập**, không cộng vào ca gốc `VD-042`. Hàng hóa thông thường; chính sách nhận thay, cấm giao một phần và điều kiện ngoại tuyến giống mục 1. Mọi dữ kiện dưới đây là giả lập, cùng ngày 18/06/2026 và múi giờ UTC+07:00.

**Đầu vào:** `DH-051` có tiền hàng chưa thanh toán 480.000 đồng, phí thu người nhận 20.000 đồng; `VD-051` gồm `K-051-01` và `K-051-02`. `NV-51` thực hiện `LG-051-01`; nghĩa vụ `COD-051-v1` là 500.000 đồng, chưa có lần thu trước. `UQ-051` đã được xác thực trực tuyến lúc 10:00, cho phép `NT-051` nhận đủ hai kiện của đúng lần giao, có hiệu lực đến 10:30; kiểm tra người nhận đạt. Giả định không có thu hồi hoặc xung đột. Mạng gián đoạn 10:10–10:13 nhưng thiết bị lưu được chứng từ.

### 4.1. Sản phẩm đầu ra đầu-cuối

| Bước và dữ kiện đã kiểm chứng | Quyết định / bản ghi phải tạo |
|---|---|
| 10:09: đối chiếu đủ hai mã kiện, quyền nhận thay đúng phạm vi và còn hiệu lực | Cho phép tiếp tục; vẫn ghi hai kiện do `NV-51` giữ, chưa coi quét là đã giao |
| 10:11: `NT-051` đưa 600.000, nhận lại 100.000 đồng | Lưu `PT-051`: tiền đưa 600.000, tiền trả 100.000, ròng 500.000, liên kết `COD-051-v1` và `LG-051-01`; trách nhiệm COD tăng 500.000 một lần |
| 10:12: thực bàn giao cả hai kiện và người nhận thay xác nhận | Lưu `POD-051` gồm hai mã kiện, `NT-051`, vai trò nhận thay, `UQ-051` và thời điểm 10:12; thiết bị hiển thị đã bàn giao, chờ đồng bộ |
| 10:13: máy chủ nhận đủ nhật ký, phiếu thu, POD và yêu cầu hoàn tất `EV-051-DONE` | Kiểm tra đủ điều kiện, chấp nhận một lần; hai kiện đã giao, lần giao thành công nhận thay, vận đơn giao đủ; `delivered_at=10:12`, `accepted_at=10:13`; COD đã thu nhưng chưa nộp/chưa đối soát |
| 10:14: nhận lại nguyên yêu cầu `EV-051-DONE` | Trả lại kết quả đã có, không tăng số kiện hoặc trách nhiệm tiền lần hai |
| 16:00: có bảng kê `BK-051` và xác nhận bên nhận tiền thực nhận 500.000, phân bổ đúng `PT-051` | Chuyển trách nhiệm giữ 500.000 từ `NV-51` sang bên nhận tiền theo chứng từ; ghi đã nộp, chờ đối soát |
| 16:10: kiểm tra nghĩa vụ 500.000, thu ròng 500.000 và khoản nộp phân bổ 500.000 đều khớp, không trùng | Chuyển đối soát sang khớp; giữ tham chiếu nghĩa vụ, phiếu thu, bảng kê và xác nhận người nhận tiền để truy vết |

**Bộ tiêu chí chấp nhận của mẫu:**

1. **Cho trước** đúng hai kiện, `UQ-051` hợp lệ lúc 10:12 và `PT-051` ròng 500.000; **khi** máy chủ nhận đủ `POD-051` và yêu cầu đúng lần giao; **thì** ghi giao đủ cho người nhận thay một lần, giữ riêng thời điểm giao và thời điểm chấp nhận.
2. **Cho trước** yêu cầu đã được áp dụng; **khi** gửi lại nguyên mã và nội dung; **thì** trả kết quả cũ, số tiền đang giữ không tăng thêm.
3. **Cho trước** `BK-051` có xác nhận thực nhận và phân bổ đủ `PT-051`; **khi** đối chiếu khớp; **thì** ghi nộp/đối soát theo từng bước có bằng chứng, không suy ra từ nút hoàn tất giao.

### 4.2. Lý do thiết kế và nhánh ngoại lệ

- **Dùng tập mã kiện thay cho số lượt quét:** biết chính xác kiện nào đã đổi người giữ; hai lượt quét cùng kiện không thể thay thế kiện còn thiếu.
- **Khóa liên kết theo lần giao và phiên bản COD:** tránh dùng lại POD/phiếu thu của một lần khác hoặc tính theo nghĩa vụ đã thay đổi mà không có phê duyệt.
- **Tách giao hàng, đồng bộ và đối soát:** lúc 10:12 hàng đã giao nhưng máy chủ chưa chấp nhận; lúc 10:13 nhân viên vẫn giữ tiền; chỉ chứng từ nộp tiền mới chuyển trách nhiệm tiền.
- **Giữ hai mốc thời gian và định danh yêu cầu:** báo cáo đúng thời điểm bàn giao, đồng thời nhận biết thử lại để không ghi tiền hai lần.

**Nhánh ngoại lệ độc lập:** nếu trước bàn giao chỉ tìm thấy `K-051-01`, không giao riêng kiện đó và không thu một nửa COD. Ghi kiện đã tìm thấy vẫn thuộc trách nhiệm `NV-51`, mở tra soát `K-051-02` với bên giữ cuối cùng theo nhật ký, và không công bố giao đủ. Nếu thực tế đã trao một kiện trái quy tắc, phải lưu kiện đã trao, người nhận và số tiền thực tế, mở ngoại lệ thay vì ghi cả hai chưa giao hoặc hợp thức hóa thành giao đủ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Đếm `EV-04`, `EV-05`, `EV-06` thành ba kiện | Đếm nhật ký thay vì định danh vật lý, làm báo giao vượt số kiện cần giao | Sai: `parcel_count_delivered=3` → Đúng: đối chiếu tập `{K-042-01, K-042-02}` với POD; vẫn giữ lượt quét lặp để tra cứu |
| Cho người tại địa chỉ ký tên người nhận chính | Nhầm địa điểm với quyền nhận thay, mất dấu người thực giữ hàng | Kiểm chứng `UQ-042` theo kênh được phép; ghi `NT-042` và vai trò nhận thay của chính họ, không giả chữ ký hoặc lưu bí mật xác thực |
| Ghi đã thu 1.500.000 và đã đối soát ngay khi giao | Bỏ qua 270.000 tiền thối và việc nhân viên chưa nộp tiền, làm tăng sai công nợ | Lưu tiền đưa/trả/ròng riêng; `net_collected=1230000`, đã thu và nhân viên đang giữ; nộp/đối soát phải có chứng từ riêng |
| Yêu cầu hoàn tất đến đầu tiên là lập tức báo thành công | Tin tham chiếu chưa kiểm chứng, có thể xác nhận thiếu POD hoặc thiếu kiện | Đưa yêu cầu vào chờ dữ kiện, kiểm tra đủ liên kết và điều kiện trước khi chấp nhận; không hướng dẫn giao hay thu lại |
| Lấy sự kiện nhận cuối làm trạng thái mới nhất | Nhầm thứ tự truyền với thứ tự nghiệp vụ, làm kiện đã giao quay về đang giao | Đánh giá loại sự kiện, lần giao và bằng chứng; quét cũ chỉ bổ sung lịch sử, không đảo kết quả cuối hợp lệ |
| Gửi lại cùng `EV-09` tạo phiếu thu hoặc lần giao mới | Không nhận diện yêu cầu đã áp dụng, tăng trùng trách nhiệm tiền | Cùng mã và cùng nội dung trả kết quả cũ; cùng mã khác nội dung phải báo xung đột thay vì ghi đè |
| Chia đôi COD khi chỉ có một trong hai kiện | Giả định tiền tỷ lệ với số kiện, trái quy tắc cấm giao một phần và sai nghĩa vụ thu | Chưa bàn giao thì dừng luồng thường, tra soát kiện; đã lỡ trao một kiện thì ghi sự thật và mở ngoại lệ, không tạo nghĩa vụ giảm tùy ý |
| Sửa phiếu thu xuống 1.200.000 để khớp bảng kê nộp | Xóa chênh lệch bằng cách viết lại khoản đã thu, làm mất trách nhiệm thiếu 30.000 | Giữ phiếu thu ròng 1.230.000, ghi thực nộp 1.200.000 và thiếu 30.000; lập hồ sơ xử lý có người chịu trách nhiệm |

## Bài thực hành

Năm bài dưới đây dùng bộ đầu vào giả lập ở mục 1–2 và có thể giải độc lập: không cần lấy kết quả bài trước để làm bài sau. Mỗi biến thể ở Bài 4 là một ca riêng. Làm trước khi mở đáp án; không cần dựng giao diện hoặc tích hợp thiết bị thật.

### Bài 1 — Lập hồ sơ hoàn tất

**Đầu vào:** ca gốc có hai kiện của `VD-042`, người nhận `NT-042`, `UQ-042`, phiếu `PT-042` và POD như mục 1–2. **Đầu ra:** một bảng hồ sơ cuối sau khi máy chủ nhận đủ và chấp nhận dữ kiện.

Lập một bảng kết quả có tối thiểu:

- Mã đơn, vận đơn, lần giao, nhân viên và **tập mã kiện thực giao**.
- Người nhận thực tế, vai trò nhận thay và tham chiếu chấp thuận.
- COD phải thu, tiền khách đưa, tiền trả lại, COD ròng và tham chiếu phiếu thu.
- Thời điểm bàn giao thực tế, thời điểm máy chủ tiếp nhận kết quả và trạng thái đồng bộ.
- Trạng thái lần giao, từng kiện, vận đơn và tiền COD ngay sau khi đồng bộ thành công.

Tách nghĩa vụ tài chính ra khỏi kết quả giao hàng. Không dùng một trường “Hoàn tất” để biểu diễn cả hai.

### Bài 2 — Xử lý nhật ký

**Đầu vào:** toàn bộ bảng `EV-01` đến `EV-09` và lần gửi lại ở mục 2.1. **Đầu ra:** trả lời năm ý sau, kèm mốc chờ/chấp nhận và số lần phát sinh trách nhiệm hàng/tiền.

1. Chỉ ra sự kiện nào là quét trùng về nghiệp vụ, sự kiện nào là gửi lại cùng yêu cầu.
2. Xác định số kiện duy nhất đã quét và số kiện thực sự bàn giao.
3. Giải thích phản ứng cần có khi `EV-09` đến máy chủ lúc 11:00:01 nhưng máy chủ chưa nhận quét kiện, phiếu thu và POD ngoại tuyến.
4. Chỉ ra mốc nào đủ điều kiện chấp nhận kết quả, với giả định mọi kiểm tra đều đạt ngay khi dữ kiện đến đủ.
5. Giải thích vì sao một lượt quét cũ đến muộn không được đổi kiện đã giao trở lại “Đang giao”.

### Bài 3 — Sửa bản ghi đề xuất

**Đầu vào:** JSON nháp mục 2.2 và chứng từ ca gốc mục 1–2. **Đầu ra:** một JSON hoặc bảng trường đã sửa, kèm lý do các nhóm trường bị đổi; không cần dùng đáp án Bài 1–2.

Đề xuất bản ghi hợp lý thay cho JSON ở mục 2.2. Không nhất thiết giữ nguyên cấu trúc. Bổ sung các tham chiếu cần cho truy vết, nhưng không chép dữ liệu xác thực bí mật hoặc ảnh bằng chứng vào log tổng hợp.

### Bài 4 — Kiểm tra biến thể độc lập

**Đầu vào:** chính sách mục 1 và từng dòng biến thể dưới đây. **Đầu ra:** bảng bảy dòng, mỗi dòng nêu điều kiện đạt/chưa đạt, số tiền nếu có, tình trạng hàng/tiền liên quan và hành động xử lý; không tự thêm giao dịch chưa được cho.

Mỗi dòng dưới đây là một tình huống riêng, **không cộng dồn** vào ca gốc:

| Mã ca | Thay đổi so với ca gốc | Câu hỏi cần trả lời |
|---|---|---|
| `BT-01` | Người có mặt không khớp thông tin được xác nhận trong `UQ-042` | Có được giao và thu tiền để hoàn tất không? |
| `BT-02` | Chỉ tìm thấy `K-042-01`, còn kiện thứ hai chưa xác định được vị trí trước bàn giao | Có được thu một nửa COD hoặc đánh dấu giao đủ không? |
| `BT-03` | Khách đưa 1.500.000 nhưng nhân viên trả nhầm 300.000, phát hiện trước bàn giao | Số thu ròng và số còn thiếu là bao nhiêu? |
| `BT-04` | Đã giao đủ và có phiếu thu ròng đúng 1.230.000; cuối ca bảng kê nộp chỉ có 1.200.000 | Lệch ở khâu nào? Có đổi kết quả giao thành thất bại không? |
| `BT-05` | Mất kết nối trước khi chấp thuận nhận thay được xác thực; chỉ có lời xác nhận của người đứng nhận | Có áp dụng cơ chế ngoại tuyến của bài không? |
| `BT-06` | Một yêu cầu cũ của lần giao trước hoặc của vận đơn khác tham chiếu nhầm `POD-042` | Kiểm tra nào phải chặn việc dùng chéo bằng chứng? |
| `BT-07` | Thực tế nhân viên đã trao một kiện cho người nhận thay dù quy tắc cấm giao một phần | Ghi nhận sự thật và xử lý ngoại lệ thế nào để không làm mất dấu kiện? |

### Bài 5 — Viết tiêu chí nghiệm thu

**Đầu vào:** quy tắc mục 1 và nhật ký mục 2, không phụ thuộc bản ghi người học đã làm ở Bài 3. **Đầu ra:** bảng ít nhất chín tiêu chí có mã, điều kiện–sự kiện–kết quả, bao phủ các nhóm dưới đây.

Viết tiêu chí có điều kiện đầu vào, thao tác/sự kiện và kết quả quan sát được cho ít nhất các nhóm: nhận thay hợp lệ, nhận thay không hợp lệ, thu đủ COD, thiếu COD, quét trùng, gửi lại yêu cầu, đồng bộ sai thứ tự, giao một phần ngoài quy tắc và nộp tiền lệch.

Kết quả quan sát không chỉ là thông báo trên màn hình. Cần kiểm được bản ghi kiện, kết quả lần giao, phiếu thu, bằng chứng và trách nhiệm giữ tiền có thay đổi đúng hay không.

## Đáp án gợi ý

<details>
<summary>Mở đáp án Bài 1–5 và đối chiếu lý do</summary>

### Đáp án Bài 1 — Hồ sơ đúng sau khi đồng bộ

Số kiện duy nhất được đối chiếu là **2**, số kiện thực giao là **2**. `EV-05` không tạo kiện thứ ba. Khoản COD ròng là **1.230.000 đồng**, không phải 1.500.000 đồng.

| Nội dung | Kết quả đúng |
|---|---|
| Đơn / vận đơn / lần giao | `DH-042` / `VD-042` / `LG-042-01` |
| Nhân viên thực hiện | `NV-17` |
| Tập kiện đã bàn giao | `K-042-01`, `K-042-02` |
| Người nhận thực tế | `NT-042`, vai trò người nhận thay, hiển thị `C. N.` |
| Căn cứ nhận thay | `UQ-042`, đúng phạm vi và có hiệu lực tại 10:13 |
| COD phải thu | 1.230.000 đồng, phiên bản `COD-042-v1` |
| Khách đưa / trả lại | 1.500.000 / 270.000 đồng |
| COD ròng / phiếu thu | 1.230.000 đồng / `PT-042` |
| Bàn giao thực tế | 10:13:00 ngày 18/06/2026, UTC+07:00 |
| Máy chủ chấp nhận kết quả | 11:00:06 cùng ngày, theo giả định kiểm tra đạt ngay khi nhận đủ dữ liệu |
| Trạng thái đồng bộ | Đã đồng bộ, kết quả được tiếp nhận (`ACCEPTED`) |
| Trạng thái hai kiện | Đã giao, liên kết `LG-042-01` và `POD-042` |
| Kết quả lần giao | Thành công, giao đủ cho người nhận thay |
| Kết quả vận chuyển vận đơn | Đã giao đủ |
| Trạng thái tiền | Đã thu đủ từ người nhận, `NV-17` còn trách nhiệm giữ/nộp 1.230.000 đồng; chưa có dữ kiện đối soát |

Trong phạm vi bài có thể phát sự kiện “giao đủ vận đơn” cho hệ thống đơn hàng. Không tự kết luận đơn hàng đã đóng toàn bộ về thương mại hoặc kế toán: quy tắc đóng đơn có thể còn phụ thuộc đổi trả, đối soát và chính sách ngoài ca giao này.

### Đáp án Bài 2 — Xử lý thứ tự đồng bộ

1. **Hai kiểu trùng:** `EV-05` là quét lại `K-042-01` ở cùng bước đối chiếu như `EV-04`; lần nhận `EV-09` lúc 11:01:00 là gửi lại nguyên yêu cầu. Giữ dấu vết cả hai kiểu nhưng không tăng số kiện, số lần giao hoặc số tiền thu.
2. **Số lượng:** có hai mã kiện duy nhất đã quét và hai kiện thực bàn giao, được `POD-042` xác nhận lúc 10:13. Quét lại không sinh kiện thứ ba, còn quét trước bàn giao không tự chứng minh đã giao.
3. **Chưa nhận đủ dữ kiện:** lúc 11:00:01, nhận `EV-09` thì ghi yêu cầu chờ dữ kiện, chưa công bố thành công và không thu lại tiền. Từ 11:00:02 đến 11:00:05, lần lượt nhận quét kiện thứ hai, phiếu thu, quét kiện thứ nhất và lượt quét lại; tập kiện là hai mã nhưng chưa có POD nên vẫn chờ.
4. **Mốc chấp nhận:** lúc 11:00:06, `EV-08` cùng POD đã đến; kiểm tra phạm vi lần giao, người nhận thay, chấp thuận còn hiệu lực tại 10:13, tập kiện, phiếu thu, tính toàn vẹn và xung đột. Theo giả định mọi kiểm tra đạt ngay, chấp nhận một lần tại mốc này. Lúc 11:01:00, gửi lại `EV-09` chỉ trả kết quả cũ, không tạo phiếu thu/POD hay tăng trách nhiệm tiền.
5. **Không lùi trạng thái:** không dùng quy tắc “bản tin đến sau thắng”. Quét cũ trước bàn giao nhưng nhận muộn chỉ bổ sung lịch sử, không làm lùi trạng thái của kiện/lần giao đã được chấp nhận. Nếu có ngoại lệ thực sự phát sinh sau giao, cần đúng loại nghiệp vụ và quy trình điều chỉnh riêng, không tái dùng quét cũ để đảo kết quả.

### Đáp án Bài 3 — Bản tổng hợp minh họa

Đây là một cách biểu diễn kết quả đã được chấp nhận, không phải đặc tả API bắt buộc:

```json
{
  "order_id": "DH-042",
  "waybill_id": "VD-042",
  "attempt_id": "LG-042-01",
  "courier_id": "NV-17",
  "delivered_parcel_ids": ["K-042-01", "K-042-02"],
  "receiver": {
    "party_ref": "NT-042",
    "role": "SUBSTITUTE_RECIPIENT",
    "authorization_ref": "UQ-042"
  },
  "delivery_result": "DELIVERED_IN_FULL",
  "delivered_at": "2026-06-18T10:13:00+07:00",
  "accepted_at": "2026-06-18T11:00:06+07:00",
  "sync_status": "ACCEPTED",
  "pod_ref": "POD-042",
  "completion_event_id": "EV-09",
  "cod": {
    "obligation_ref": "COD-042-v1",
    "currency": "VND",
    "due": 1230000,
    "cash_tendered": 1500000,
    "change_returned": 270000,
    "net_collected": 1230000,
    "receipt_ref": "PT-042",
    "collection_status": "COLLECTED",
    "custodian_ref": "NV-17",
    "reconciliation_status": "PENDING"
  }
}
```

Các nhóm trường được sửa theo nguồn bằng chứng: tập kiện lấy từ POD chứ không lấy số lượt quét; người thực nhận và chấp thuận lấy từ `NT-042`/`UQ-042`; tiền lấy số ròng sau trả lại; trạng thái chỉ là đã thu vì chưa có chứng từ nộp/đối soát; thời điểm giao lấy 10:13 thay vì giờ máy chủ nhận yêu cầu. Nhờ vậy bản ghi không gộp sai sự thật hàng, tiền và truyền dữ liệu.

Số tiền được biểu diễn bằng số nguyên đồng trong minh họa, tránh nhập nhằng dấu chấm phân tách hàng nghìn. Bản tổng hợp tham chiếu chứng từ gốc chứ không thay thế chứng từ. Nhật ký vẫn giữ cả `EV-04`, `EV-05` và thông tin gửi lại yêu cầu; báo cáo vận hành không được đếm chúng thành nhiều lần giao.

### Bổ sung cho Bài 1 và Bài 5 — Đường đi của bằng chứng và tiền

```mermaid
flowchart TD
  U["UQ-042: đúng người, phạm vi và hiệu lực"] --> L["LG-042-01: một lần giao"]
  S["Tập hai mã kiện duy nhất được đối chiếu"] --> L
  P["POD-042: thực bàn giao đủ hai kiện"] --> L
  O["COD-042-v1: phải thu 1.230.000 đồng"] --> R["PT-042: thu ròng 1.230.000 đồng"]
  R --> L
  R --> N["NV-17 đang giữ tiền COD"]
  N -->|Có chứng từ bàn giao| B["Bảng kê và xác nhận bên nhận tiền"]
  B --> D["Đối soát theo phiếu thu và phần tiền phân bổ"]
```

Bài gốc dừng ở bước nhân viên đã thu tiền. Muốn chuyển tiếp phải có bảng kê ghi `PT-042`, số phải nộp, số thực nộp, người giao, người nhận, thời điểm và xác nhận tiếp nhận tiền. Không có chứng từ bàn giao tiền thì không tự chuyển trách nhiệm giữ tiền khỏi `NV-17`.

Ngay cả khi tiền đã được bên nhận tiền tiếp nhận, chỉ đánh dấu đối soát khớp sau khi xác định đúng phiếu thu, đúng số tiền và không ghi nhận trùng. Chứng từ nộp có thể gộp nhiều phiếu, nhưng phải truy được phần tiền của `PT-042`; bài này không cung cấp các phiếu khác để cộng vào.

### Đáp án Bài 4 — Các biến thể và cách xử lý ngoại lệ

| Ca | Kết luận và hành động nghiệp vụ |
|---|---|
| `BT-01` | Không đủ điều kiện nhận thay. Chưa giao hàng, không ghi thu COD thành công chỉ để mở khóa bước giao. Giữ kiện trong trách nhiệm nhân viên, xác minh lại theo kênh được phép; ghi lý do chưa giao thay vì gán POD của người nhận chính. |
| `BT-02` | Quy tắc cấm giao một phần nên không hoàn tất và không tự chia COD theo số kiện. Khoản thu không nhất thiết tỷ lệ với số kiện. Tra soát kiện thiếu, ghi rõ kiện nào còn do ai giữ và quyết định xử lý lần giao theo quy trình ngoại lệ. |
| `BT-03` | Thu ròng là `1.500.000 - 300.000 = 1.200.000`, thiếu **30.000 đồng**. Phát hiện trước bàn giao thì sửa giao dịch tiền theo thực tế và thu đủ phần thiếu trước khi giao; có xác nhận khoản bổ sung, tổng thu chỉ 1.230.000. Không ghi trả lại 270.000 nếu thực tế đã trả 300.000 mà chưa có giao dịch điều chỉnh. |
| `BT-04` | Lệch **30.000 đồng** giữa khoản đã thu và tiền thực nộp. Đây là ngoại lệ bàn giao/đối soát COD, không tự kết luận người nhận chưa trả. Giữ kết quả giao đúng với POD, giữ khoản thu đúng với phiếu thu, ghi chênh lệch, người chịu trách nhiệm và chứng từ kiểm tra. Không đánh dấu đối soát khớp. |
| `BT-05` | Không đáp ứng điều kiện ngoại tuyến đã cho. Lời xác nhận của người đứng nhận không thay thế chấp thuận đã xác thực. Chưa giao; chờ kiểm tra được quyền nhận thay hoặc xử lý một kết quả chưa giao có lý do phù hợp. |
| `BT-06` | Chặn bằng kiểm tra liên kết vận đơn, lần giao, tập kiện, người nhận và phiên bản nghĩa vụ thu. Một tham chiếu POD có tồn tại không có nghĩa được phép tái sử dụng cho bất kỳ lần giao nào. Giữ dấu vết yêu cầu sai để tra soát. |
| `BT-07` | Không được xác nhận giao đủ, nhưng cũng không ghi cả hai kiện chưa giao. Ghi thực tế một kiện đã ra khỏi quyền giữ của nhân viên, kiện còn lại ở đâu, ai nhận và tiền đã thu bao nhiêu. Mở ngoại lệ giao một phần ngoài quy tắc; chặn tổng hợp “giao đủ”, chuyển người có thẩm quyền xử lý. Không tạo phiên bản COD chia đôi để hợp thức hóa. |

Với `BT-04`, nếu chỉ có 1.200.000 đồng thực sự được người nhận tiền tiếp nhận, phải ghi nhận chứng từ đúng số đã nhận và khoản thiếu 30.000 đang chờ xử lý. Không ghi 1.230.000 là đã nộp chỉ vì đó là số phải nộp. Khi truy ra nguyên nhân, dùng chứng từ điều chỉnh hoặc bổ sung có người chịu trách nhiệm, không sửa lùi phiếu thu để ép hai bên bằng nhau.

Nếu phát hiện thiếu tiền sau khi hàng đã bàn giao, nguyên tắc cũng là giữ sự thật vật lý và tài chính tách biệt: hàng đã giao vẫn cần được truy vết là đã giao, còn sai lệch tiền phải có ngoại lệ. Không đổi đồng loạt sang “giao thất bại” rồi yêu cầu một lượt giao/thu mới không phản ánh thực tế.

### Đáp án Bài 5 — Bộ tiêu chí nghiệm thu tham khảo

Các tiêu chí dưới đây dùng chính dữ kiện tình huống, nên có thể kiểm tra được mà không cần tự đoán chính sách.

| Mã | Điều kiện và sự kiện | Kết quả cần quan sát |
|---|---|---|
| `AC-01` | Đúng `LG-042-01`, đủ hai kiện, `UQ-042` hợp lệ tại 10:13, có `PT-042` ròng 1.230.000 và `POD-042` hợp lệ | Chấp nhận giao đủ cho người nhận thay đúng một lần; lưu liên kết cả hai kiện, người thực nhận và ba tham chiếu bằng chứng |
| `AC-02` | Không có chấp thuận hợp lệ, sai người hoặc hết hiệu lực trước bàn giao | Không cho hoàn tất theo luồng nhận thay; chỉ rõ điều kiện thiếu, không tự đổi vai trò thành người nhận chính |
| `AC-03` | Khách đưa 1.500.000, trả lại 270.000 | Phiếu thu ròng là 1.230.000; trách nhiệm COD tăng một lần đúng 1.230.000, không tăng 1.500.000 |
| `AC-04` | Trước bàn giao, thu ròng mới có 1.200.000 trong khi nghĩa vụ là 1.230.000 | Không chấp nhận luồng giao đủ bình thường; hiển thị thiếu 30.000 và không cho sửa nghĩa vụ thu tùy ý |
| `AC-05` | Nhận cả `EV-04` và `EV-05` | Nhật ký có hai lượt quét, nhưng tập kiện đối chiếu chỉ thêm `K-042-01` một lần; tổng kiện không thành ba |
| `AC-06` | Nhận lại `EV-09` với cùng nội dung sau khi đã chấp nhận | Trả cùng kết quả; không phát thêm giao thành công, không tạo thêm phiếu thu hoặc tăng tiền giữ lần nữa |
| `AC-07` | Cùng mã sự kiện nhưng nội dung khác bản đã nhận | Báo xung đột và giữ dấu vết; không âm thầm thay đổi người nhận, số tiền hoặc tập kiện |
| `AC-08` | Yêu cầu hoàn tất đến trước POD và dữ kiện ngoại tuyến | Lưu trạng thái chờ dữ kiện, không công bố kết quả cuối; khi đủ và hợp lệ thì xử lý tiếp mà không buộc nhân viên giao/thu lại |
| `AC-09` | Thiết bị đã bàn giao lúc 10:13 nhưng chưa có mạng | Hiển thị “Đã bàn giao, chờ đồng bộ”; lưu được POD và phiếu thu; đồng bộ giữ `delivered_at` là 10:13, không đổi thành 11:00:01 |
| `AC-10` | Sau khi chấp nhận giao thành công, một bản quét cũ hợp lệ mới đến | Bổ sung lịch sử nếu chưa có, không làm lùi kiện hoặc vận đơn về đang giao |
| `AC-11` | Chỉ một kiện được bàn giao trái quy tắc | Không đánh dấu đủ hai kiện; ghi rõ sự thật từng kiện và mở ngoại lệ, không làm mất dấu kiện đã ra khỏi tay nhân viên |
| `AC-12` | Có phiếu thu 1.230.000 nhưng chứng từ nộp tiền thực nhận chỉ 1.200.000 | Báo thiếu 30.000 ở đối soát; kết quả giao và phiếu thu không bị sửa giả để khớp; không chuyển sang đối soát hoàn tất |
| `AC-13` | POD của đúng vận đơn nhưng thuộc một lần giao khác | Không dùng để hoàn tất lần giao hiện tại; lỗi nêu rõ liên kết không phù hợp |
| `AC-14` | Một bước cập nhật tổng hợp bị lỗi giữa chừng hoặc yêu cầu được thử lại | Không để kết quả được công bố là giao đủ trong khi thiếu liên kết kiện/POD/phiếu thu; cơ chế phục hồi không tạo hai khoản thu. Cách triển khai kỹ thuật có thể khác, nhưng kết quả nghiệp vụ phải nhất quán và truy vết được |

Khi kiểm thử, không chỉ đọc bảng tổng hợp. Cần đối chiếu một đường truy vết hoàn chỉnh: `LG-042-01` → hai mã kiện → `POD-042` → `UQ-042`; đồng thời `LG-042-01` → `PT-042` → `COD-042-v1` → người đang giữ tiền. Quyền mở bằng chứng cũng phải được kiểm tra: người không có nhiệm vụ không được truy cập chữ ký hoặc thông tin nhận hàng chỉ vì biết mã tham chiếu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một vận đơn đã giao đủ không đồng nghĩa đơn hàng đã đóng toàn bộ về thương mại và kế toán?
2. Hai lượt quét có mã sự kiện khác nhau có luôn là hai nghiệp vụ hợp lệ khác nhau không? Cần xét những yếu tố nào?
3. Chấp thuận nhận thay hợp lệ đến 10:30, hàng thực giao lúc 10:13 nhưng đồng bộ lúc 11:00:06. Kiểm tra hiệu lực nhận thay theo mốc nào và vì sao?
4. Tại sao tạo phiếu thu chưa đủ để chứng minh người nhận đã nhận hàng?
5. Nếu hàng đã trao khi mất mạng nhưng dữ kiện máy chủ chưa đủ, vì sao không đặt thiết bị về “chưa giao” và yêu cầu làm lại?
6. Vì sao bảng tổng hợp chỉ nên lưu tham chiếu bằng chứng thay vì chép ảnh chữ ký hoặc dữ liệu xác thực bí mật vào nhật ký?
7. Điều kiện nào phân biệt “đã nộp tiền” với “đã đối soát khớp” trong ca này?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–7</summary>

1. **Vận chuyển và đóng đơn có phạm vi khác nhau.** POD chứng minh giao hàng; đóng thương mại/kế toán còn phụ thuộc chính sách đổi trả, thanh toán hoặc đối soát không được cung cấp trong bài, nên không suy diễn từ trạng thái vận đơn.
2. **Không luôn.** Phải xét mã kiện, lần giao, loại thao tác và ngữ cảnh: `EV-04`/`EV-05` đều đối chiếu một kiện nên không tăng số kiện, trong khi lượt quét kiện ấy ở kho hoặc lần giao khác có thể hợp lệ riêng.
3. **Theo thời điểm bàn giao 10:13**, đồng thời kiểm tra phạm vi và tình trạng chấp thuận theo chính sách ca. Đồng bộ muộn không biến một lần bàn giao trong thời hạn thành hết hạn; nếu bằng chứng cho thấy bị thu hồi hoặc có xung đột thì phải chuyển ngoại lệ, không chỉ nhìn đồng hồ.
4. **Phiếu thu chứng minh giao dịch tiền, không chứng minh chuyển quyền giữ kiện.** Cần POD ghi kiện, người thực nhận và thời điểm; một người có thể đã trả tiền nhưng kiện vẫn ở tay nhân viên.
5. **Vì trạng thái truyền dữ liệu không đảo được sự thật vật lý.** Hàng đã ra khỏi quyền giữ của nhân viên và tiền đã thu; yêu cầu làm lại dễ tạo giao/thu trùng. Giữ “đã bàn giao, chờ đồng bộ” và bổ sung bằng chứng hoặc mở ngoại lệ.
6. **Để hạn chế lộ thông tin và giữ một nguồn chứng từ được kiểm soát.** Tham chiếu cho phép người có nhiệm vụ tra đúng POD/UQ mà không phát tán dữ liệu nhạy cảm qua mọi log; biết mã tham chiếu không tự cấp quyền xem chứng từ.
7. **Đã nộp cần bằng chứng tiền thực được bên nhận tiếp nhận; đối soát khớp cần kiểm đúng phiếu thu, phân bổ và số tiền, không trùng.** Bảng kê ghi số phải nộp không chứng minh đã thực nộp; nộp thiếu phải giữ chênh lệch và trách nhiệm xử lý.

</details>

## Checklist nghiệm thu

- [ ] Hồ sơ phân biệt `DH-042`, `VD-042`, `LG-042-01` và hai mã kiện; không dùng số lượt quét làm số kiện giao.
- [ ] Tập kiện thực bàn giao khớp POD; tình huống một kiện được giao trái quy tắc được ghi riêng và không tổng hợp giao đủ.
- [ ] Người thực nhận được ghi là `NT-042`, vai trò nhận thay; chấp thuận đúng người, đúng phạm vi và hiệu lực tại thời điểm bàn giao.
- [ ] Phiếu thu thể hiện đủ tiền đưa, trả lại, COD ròng và phiên bản nghĩa vụ thu; kiểm tra được chênh thiếu 30.000 ở `BT-03`.
- [ ] Thu từ người nhận, nhân viên giữ tiền, nộp tiền và đối soát là những trạng thái tách biệt có bằng chứng chuyển tiếp.
- [ ] `EV-04` và `EV-05` không tạo kiện thứ ba; gửi lại `EV-09` không tạo khoản thu hoặc kết quả giao thứ hai.
- [ ] Cùng mã sự kiện khác nội dung bị ghi xung đột, không âm thầm dùng bản đến sau để ghi đè.
- [ ] Khi `EV-09` đến trước, máy chủ chờ dữ kiện; thiết bị giữ sự thật đã bàn giao và không yêu cầu giao/thu lại.
- [ ] `delivered_at` giữ 10:13 và `accepted_at` giữ 11:00:06 theo giả định ca gốc; quét cũ đến muộn không làm lùi trạng thái.
- [ ] Mất mạng trước xác thực nhận thay hoặc không lưu được chứng từ đều không được dùng luồng ngoại tuyến của bài để bỏ điều kiện.
- [ ] Bảng kê nộp 1.200.000 so với thu 1.230.000 tạo ngoại lệ thiếu 30.000; không sửa lùi phiếu thu hay kết quả giao để ép khớp.
- [ ] Người có quyền truy được lần giao → kiện → POD → chấp thuận và lần giao → phiếu thu → nghĩa vụ → bên giữ tiền; người không có nhiệm vụ không mở được bằng chứng nhạy cảm.

## 5. Kết luận vận hành

Ca gốc có thể hoàn tất giao đủ cho người nhận thay: chấp thuận đúng phạm vi, hai kiện đã được bàn giao và COD ròng thu đủ 1.230.000 đồng. Thời điểm giao thực tế là 10:13; việc tiếp nhận kết quả trên máy chủ diễn ra sau khi đồng bộ đủ bằng chứng lúc 11:00:06 theo giả định của bài. Tiền vẫn đang trong trách nhiệm của nhân viên, chưa được coi là đã nộp hoặc đã đối soát.

Điểm quyết định khi phân tích một lần giao là **truy được sự thật giao hàng, căn cứ nhận thay và dòng tiền qua cùng bộ mã liên kết**. Quét trùng không làm tăng số kiện, gửi lại không làm tăng số thu, mất mạng không làm mất bằng chứng, và lệch tiền cuối ca không được dùng để viết lại việc hàng đã thực sự đến tay ai.

## Tài liệu tham khảo

1. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis)
   - Tra cứu mô hình sự kiện truy vết, đối tượng và bối cảnh nghiệp vụ; dùng khi thiết kế nhật ký quét/bàn giao và phân biệt thời điểm sự kiện với thời điểm ghi nhận. Chuẩn không tự xác định chính sách nhận thay hoặc mức COD của tình huống.
2. [Universal Postal Union — Công ước Bưu chính Thế giới và các Quy định thi hành](https://www.upu.int/)
   - Tra cứu trong mục văn kiện/Acts các thuật ngữ, điều kiện dịch vụ phát và thu hộ (cash-on-delivery) trong phạm vi bưu chính quốc tế; đối chiếu phạm vi áp dụng trước khi dùng cho một dịch vụ cụ thể, không thay thế quy ước nội bộ của bài.
3. [Cơ sở dữ liệu quốc gia về văn bản pháp luật — Luật Bưu chính số 49/2010/QH12](https://vbpl.vn/)
   - Tra cứu theo số văn bản và kiểm tra hiệu lực, văn bản liên quan khi phân tích quyền, nghĩa vụ trong cung ứng và sử dụng dịch vụ bưu chính tại Việt Nam. Tình huống này không khẳng định một hình thức nhận thay hoặc lưu bằng chứng là yêu cầu pháp lý áp dụng chung.
