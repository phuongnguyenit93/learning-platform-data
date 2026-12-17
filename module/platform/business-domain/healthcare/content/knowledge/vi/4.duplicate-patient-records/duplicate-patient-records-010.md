# Thực hành gộp hai hồ sơ giả lập có kết quả và viện phí ở cả hai mã

> **Trọng tâm bài học:** Gộp hai mã người bệnh đã có phát sinh mà vẫn truy được từng lượt khám, chỉ định, phiên bản kết quả và chứng từ về nguồn ban đầu. **Nguyên tắc cốt lõi:** Hợp nhất định danh không hợp nhất lượt khám, không ghi đè kết quả đã ký, không cấp thêm quyền đọc và không tự tạo hay đảo giao dịch tài chính.

## Mục tiêu học tập

- Phân biệt hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định, kết quả và chứng từ trong ca có hai mã nguồn.
- Lập bảng ánh xạ giữ mã chính, mã nguồn và các quan hệ nghiệp vụ mà không sao chép phát sinh.
- Thiết kế luồng sửa hành chính kết quả đã ký có phiên bản thay thế, phê duyệt và giới hạn quyền truy cập.
- Tính phần NB/BH chịu, tiền đã nhận, khoản phải thu và khoản phải hoàn tại ba mốc xử lý.
- Kiểm chứng gửi lặp, thay đổi đồng thời, phân hệ chưa đồng bộ và quy trình xử lý gộp nhầm.

## Bối cảnh và ranh giới bài thực hành

Gộp hồ sơ trùng trong cơ sở y tế không phải là chọn một dòng để giữ rồi xóa dòng còn lại. Hai mã có thể cùng chỉ một người nhưng đang sở hữu các lượt khám khác nhau, phiếu kết quả đã ký, chứng từ đã thu tiền và yêu cầu thanh toán bảo hiểm đang xử lý. Sai sót khi gộp có thể khiến kết quả mất nguồn gốc, xuất hiện khoản thu lần hai hoặc làm người khác đọc được dữ liệu không thuộc quyền của họ.

Trong bài này, người học lập phương án gộp cho một ca giả lập, mô tả trạng thái trước và sau, kiểm tra chuỗi nguồn gốc của kết quả, rồi đối chiếu chính xác phần viện phí người bệnh và bên bảo hiểm chịu. Tình huống cũng có lịch hẹn trùng, dịch vụ đã thu tiền nhưng chưa thực hiện và một yêu cầu sửa thông tin hành chính trên kết quả đã phát hành.

Ký hiệu **NB** là người bệnh, **BH** là bên bảo hiểm chi trả trong ca giả lập.

Toàn bộ tên, mã, thời gian, giá và quyền lợi dưới đây là **dữ liệu học tập hư cấu**. Quy tắc bảo hiểm, phê duyệt, hủy dịch vụ và lưu trữ là quy ước của cơ sở giả lập, không đại diện cho chính sách thanh toán hay yêu cầu pháp lý thực tế. Bài chỉ phân tích quy trình, dữ liệu và kiểm soát nghiệp vụ; không hướng dẫn chẩn đoán, chỉ định chuyên môn hoặc điều trị.

## 1. Hồ sơ ca thực hành: một người, hai mã, hai lượt khám

### 1.1. Dữ liệu định danh đã được xác minh

Cơ sở giả lập An Hòa phát hiện hai hồ sơ vào ngày 05/06/2027. Trước thời điểm phát hiện, hệ thống chỉ tìm hồ sơ theo số điện thoại nên đã cho tạo thêm mã khi người bệnh đổi số.

| Thuộc tính | Hồ sơ `HS-010` | Hồ sơ `HS-278` |
|---|---|---|
| Họ tên nhập ban đầu | Nguyễn Mai An | Nguyễn Mai Ân |
| Ngày sinh | 16/08/1992 | 16/08/1992 |
| Mã giấy tờ kiểm thử | `TEST-ID-0092` | Bỏ trống khi đăng ký |
| Điện thoại | `TEST-PHONE-OLD` | `TEST-PHONE-NEW` |
| Mã quyền lợi bảo hiểm | `TEST-BH-092` | `TEST-BH-092` |
| Ngày tạo hồ sơ | 20/05/2027 | 04/06/2027 |
| Lượt khám đã phát sinh | `LK-401` | `LK-552` |
| Lịch hẹn tương lai | `LH-701` | `LH-884` |

Các chuỗi bắt đầu bằng `TEST` không phải số giấy tờ, điện thoại hoặc thẻ có thật.

Biên bản xác minh `XM-017` đã được nhân viên quản trị định danh lập và người phê duyệt độc lập xác nhận. Dữ kiện được cung cấp cho bài tập gồm:

- Người bệnh xác nhận trực tiếp cả hai lần đến cơ sở và cả hai số điện thoại đều thuộc mình; số mới được dùng cho liên hệ hiện tại.
- Giấy tờ kiểm thử được đối chiếu với thông tin nguồn của `HS-010`; chứng từ tiếp nhận của `LK-552` được đối chiếu với cùng người đó.
- Tên đúng được xác minh là Nguyễn Mai An. Chữ “Ân” trên `HS-278` là lỗi nhập liệu, không phải một người khác có cùng ngày sinh.
- Quyền lợi `TEST-BH-092` được xác minh thuộc người này, áp dụng cho cả ngày 02/06 và 04/06/2027. Không có bên chi trả thứ ba khác trong ca.
- Không có tranh chấp định danh hoặc cờ “không gộp”. Các hồ sơ đã tạm khóa thay đổi thông tin định danh trong lúc xử lý.

**Quyết định được phép thực hiện:** giữ `HS-010` làm mã chính; chuyển `HS-278` sang trạng thái đã gộp, tra cứu được dưới dạng bí danh dẫn về `HS-010`. Hồ sơ gốc và bằng chứng xác minh vẫn được giữ. Quyết định này dựa vào biên bản, không chỉ vào việc hai hồ sơ giống tên, ngày sinh hay dùng chung số thẻ.

Nếu chỉ có bảng so khớp mà chưa có `XM-017`, bước đúng là đưa vào hàng đợi xác minh. Không được mặc định “trùng thẻ thì chắc chắn trùng người”.

### 1.2. Tách đúng các đối tượng nghiệp vụ

| Đối tượng | Ý nghĩa trong tình huống | Điều không được suy diễn khi gộp |
|---|---|---|
| Hồ sơ người bệnh | Mã định danh nội bộ và thuộc tính nhận dạng | Hai mã cùng người không có nghĩa hai lượt khám là một |
| Lịch hẹn | Cam kết một khung giờ tương lai, chưa phải lần khám đã xảy ra | Gộp hồ sơ không tự hủy lịch hoặc tự sinh lượt khám |
| Lượt khám | Lần tiếp nhận thực tế gắn với ngày, bộ phận và diễn biến trạng thái | Không gộp `LK-401` với `LK-552` chỉ vì cùng người |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong một lượt khám | Hai dịch vụ cùng loại có thể đều hợp lệ, không tự xóa vì “trùng” |
| Kết quả | Sản phẩm của một chỉ định, có phiên bản và người phát hành | Không chuyển kết quả sang chỉ định khác, không ghi đè bản đã ký |
| Viện phí và thanh toán | Nghĩa vụ từng bên, khoản đã thu, điều chỉnh và hoàn tiền | Không cộng số dư bằng cách bỏ qua từng chứng từ, không thu lại vì đổi mã |

Hai lượt khám có dữ liệu như sau:

| Lượt khám | Hồ sơ nguồn | Thời điểm tiếp nhận | Trạng thái trước gộp |
|---|---|---|---|
| `LK-401` | `HS-010` | 02/06/2027, 08:00 | Đã hoàn tất dịch vụ và phát hành kết quả |
| `LK-552` | `HS-278` | 04/06/2027, 09:00 | Các dịch vụ `5521–5523` hoàn tất; `5524` chưa thực hiện |

Sau gộp vẫn có **hai lượt khám**, không phải một lượt khám tổng hợp. Danh sách dưới `HS-010` phải hiển thị được cả hai, cùng nhãn hồ sơ nguồn.

### 1.3. Lịch hẹn tương lai cần giải quyết riêng

`LH-701` thuộc `HS-010` và `LH-884` thuộc `HS-278` cùng đặt ngày 10/06/2027, 09:00–09:20, cùng bàn tiếp nhận ngoại trú `TN-02`, cùng mục đích tái tiếp nhận hành chính. Cả hai đang ở trạng thái xác nhận; chưa có lượt khám hoặc tiền đặt cọc phát sinh.

Đây là hai bản ghi lịch hẹn cùng chiếm một nhu cầu và khung giờ trong dữ kiện giả lập. Sau khi xác nhận với người bệnh qua quy trình đã được cơ sở phê duyệt, người phụ trách lịch được phép giữ `LH-701`, hủy `LH-884` với lý do “lịch trùng phát hiện sau gộp hồ sơ”. Không xóa lịch cũ. Nếu cùng giờ nhưng khác mục đích hoặc chưa xác minh được nhu cầu, chỉ đánh dấu xung đột để xử lý, không tự hủy.

## 2. Dữ liệu kết quả và chuỗi nguồn gốc cần bảo toàn

### 2.1. Danh mục chỉ định và kết quả trước gộp

| Lượt khám | Chỉ định | Dịch vụ giả lập | Trạng thái thực hiện | Kết quả hiện có |
|---|---|---|---|---|
| `LK-401` | `CD-4011` | Khám ngoại trú | Hoàn tất | Bản ghi khám `PK-4011` |
| `LK-401` | `CD-4012` | Xét nghiệm A | Hoàn tất | `KQ-4012`, phiên bản 1 đã ký |
| `LK-401` | `CD-4013` | Chẩn đoán hình ảnh B | Hoàn tất | `KQ-4013`, phiên bản 1 đã ký |
| `LK-552` | `CD-5521` | Khám ngoại trú | Hoàn tất | Bản ghi khám `PK-5521` |
| `LK-552` | `CD-5522` | Xét nghiệm C | Hoàn tất | `KQ-5522`, phiên bản 1 đã ký |
| `LK-552` | `CD-5523` | Chẩn đoán hình ảnh D | Hoàn tất | `KQ-5523`, phiên bản 1 đã ký |
| `LK-552` | `CD-5524` | Dịch vụ E tự chi trả | Chưa thực hiện, chưa lấy mẫu, chưa cấp vật tư | Không có kết quả |

Tệp kết quả trong bài chỉ chứa nội dung kiểm thử, không có kết luận y khoa. Có bốn đối tượng kết quả cận lâm sàng; các bản ghi khám là đối tượng khác, không được đếm thêm thành kết quả xét nghiệm. Việc gộp không sinh kết quả cho `CD-5524` và không dùng trạng thái “đã thu tiền” để suy ra “đã thực hiện”.

Một đường đi hợp lệ sau gộp phải trả lời được đồng thời:

```mermaid
flowchart LR
    S["HS-278: hồ sơ nguồn, đã gộp"] -->|"GH-017: giải quyết định danh"| P["HS-010: mã chính hiện tại"]
    S -->|"nguồn phát sinh"| L["LK-552: lượt khám gốc"]
    L --> O["CD-5522: chỉ định gốc"]
    O --> R["KQ-5522: đối tượng kết quả"]
    R --> V1["v1: bản phát hành ban đầu"]
    R --> V2["v2: bản sửa hành chính đã ký"]
    V2 -->|"SC-033: thay thế, không xóa"| V1
```

Mũi tên tới mã chính chỉ biểu diễn cách giải quyết định danh khi tra cứu; không chuyển nguồn của `LK-552` thành `HS-010`. Mỗi phiên bản kết quả vẫn nối về cùng chỉ định và lượt khám gốc.

### 2.2. Yêu cầu sửa kết quả không nằm trong quyền gộp

`KQ-5522/v1` phát hành ngày 04/06/2027 lúc 11:10, người ký kiểm thử `KY-08`. Phần hành chính của phiếu in tên “Nguyễn Mai Ân”, đúng theo dữ liệu sai tại thời điểm đăng ký. Sau khi gộp, bộ phận kết quả nhận yêu cầu `SC-033` sửa tên hiển thị trên phiếu thành “Nguyễn Mai An”. Nội dung chuyên môn kiểm thử không thay đổi.

Dữ kiện phê duyệt của ca: người có quyền hiệu chỉnh kết quả kiểm tra `XM-017`, xác nhận `SC-033`, tạo bản thay thế và người ký có thẩm quyền ký bản mới ngày 05/06/2027 lúc 10:20. Việc này là luồng hiệu chỉnh kết quả riêng, không phải chức năng tự động chạy mỗi lần gộp.

| Thuộc tính | `KQ-5522/v1` | `KQ-5522/v2` |
|---|---|---|
| Hồ sơ nguồn khi chỉ định được lập | `HS-278` | `HS-278`, giữ nguyên nguồn |
| Mã chính khi tra cứu sau gộp | Giải quyết qua bí danh thành `HS-010` | Giải quyết qua bí danh thành `HS-010` |
| Lượt khám/chỉ định | `LK-552` / `CD-5522` | `LK-552` / `CD-5522`, không đổi |
| Tên trên bản phát hành | Nguyễn Mai Ân | Nguyễn Mai An |
| Tham chiếu thay thế | Chưa có lúc phát hành | Thay thế `v1`, lý do `SC-033` |
| Trạng thái sau sửa | Đã được thay thế; còn đọc được trong lịch sử | Bản hiện hành đã ký |
| Dấu kiểm toàn vẹn tệp giả lập | `HASH-5522-V1` | `HASH-5522-V2` |

Các nhãn `HASH` chỉ minh họa một trường kiểm toàn vẹn, không phải giá trị băm thật. Trong hệ thống thật, cơ chế kiểm toàn vẹn phải được thiết kế và xác minh riêng.

Không sửa trực tiếp tệp `v1`, chữ ký, thời điểm ký hoặc tên tác giả của nó. Nội dung hành chính khác nhau làm tệp toàn phần khác nhau; không được khẳng định hai bản có cùng dấu kiểm tệp. Có thể kiểm chứng phần nội dung chuyên môn không đổi bằng cơ chế so sánh phù hợp, tách biệt với dấu kiểm toàn tệp. Các kết quả khác vẫn giữ phiên bản 1. Tổng số đối tượng kết quả cận lâm sàng vẫn là **4**, tổng số phiên bản đã lưu trở thành **5**.

Màn hình mặc định hiện bản hiện hành và cảnh báo có lịch sử sửa. Người có quyền xem lịch sử mở được `v1`, lý do sửa, người yêu cầu, người duyệt và người ký `v2`. Kết quả tải về trước đó không thể được coi là đã tự thay đổi trên thiết bị người nhận; quy trình phát hành bản thay thế phải xử lý việc thông báo theo quyền và kênh đã được chấp thuận.

## 3. Dữ liệu viện phí và quy tắc chia phần chi trả

### 3.1. Quy tắc tính chỉ dùng cho bài tập

Đơn vị toàn bộ bảng là **đồng Việt Nam (VND)**. Không có thuế, giảm giá, phụ thu hay làm tròn trong tình huống. Với mỗi dịch vụ:

- `G`: giá dịch vụ được ghi nhận.
- `B`: phần giá nằm trong cơ sở tính quyền lợi, đã xác minh cho đúng dịch vụ và ngày thực hiện; `0 ≤ B ≤ G`.
- Bảo hiểm chịu `80% × B`.
- Người bệnh cùng chi trả `20% × B`, cộng phần ngoài cơ sở quyền lợi `G − B`.
- Tổng nghĩa vụ người bệnh: `20% × B + (G − B) = G − 80% × B`.

Mức 80% và các giá trị `B` không phải quy tắc bảo hiểm phổ quát. Bài giả định quyền lợi đã được kiểm tra hợp lệ ở cả hai lượt khám và không thay đổi chỉ vì gộp mã. Không lấy 80% của toàn bộ giá `G` khi `B` nhỏ hơn `G`.

### 3.2. Chi tiết trước gộp và trước hủy dịch vụ

| Hồ sơ / chỉ định | Giá `G` | Cơ sở `B` | BH chịu `80% B` | NB cùng trả `20% B` | NB trả ngoài `G−B` | Tổng NB chịu |
|---|---:|---:|---:|---:|---:|---:|
| `HS-010` / `CD-4011` | 200.000 | 150.000 | 120.000 | 30.000 | 50.000 | 80.000 |
| `HS-010` / `CD-4012` | 300.000 | 250.000 | 200.000 | 50.000 | 50.000 | 100.000 |
| `HS-010` / `CD-4013` | 500.000 | 400.000 | 320.000 | 80.000 | 100.000 | 180.000 |
| **Cộng `HS-010`** | **1.000.000** | **800.000** | **640.000** | **160.000** | **200.000** | **360.000** |
| `HS-278` / `CD-5521` | 200.000 | 150.000 | 120.000 | 30.000 | 50.000 | 80.000 |
| `HS-278` / `CD-5522` | 400.000 | 300.000 | 240.000 | 60.000 | 100.000 | 160.000 |
| `HS-278` / `CD-5523` | 600.000 | 500.000 | 400.000 | 100.000 | 100.000 | 200.000 |
| `HS-278` / `CD-5524` | 300.000 | 0 | 0 | 0 | 300.000 | 300.000 |
| **Cộng `HS-278`** | **1.500.000** | **950.000** | **760.000** | **190.000** | **550.000** | **740.000** |
| **Tổng cả hai mã** | **2.500.000** | **1.750.000** | **1.400.000** | **350.000** | **750.000** | **1.100.000** |

Kiểm tra từng dòng: phần BH chịu cộng tổng NB chịu phải bằng `G`. Ví dụ `CD-5522`: `240.000 + 160.000 = 400.000`; phần NB là `60.000 + 100.000`, không phải chỉ `60.000`.

### 3.3. Các chứng từ và số tiền đã nhận

| Mã | Hồ sơ nguồn | Nội dung và trạng thái trước gộp |
|---|---|---|
| `VP-401` | `HS-010` | Bảng viện phí gốc 1.000.000; phân bổ BH 640.000, NB 360.000 |
| `THU-401` | `HS-010` | Đã thu NB 360.000, phân bổ đủ cho phần NB của `VP-401` |
| `BH-401` | `HS-010` | Yêu cầu BH 640.000, đã được đối soát và bên BH đã trả đủ |
| `NHAN-BH-401` | `HS-010` | Ghi nhận đã nhận BH 640.000 cho `BH-401` |
| `VP-552` | `HS-278` | Bảng viện phí gốc 1.500.000; phân bổ BH 760.000, NB 740.000 |
| `THU-552` | `HS-278` | Đã thu NB 740.000, gồm 300.000 của `CD-5524` |
| `BH-552` | `HS-278` | Đã gửi yêu cầu BH 760.000, đang chờ đối soát; chưa nhận tiền |

Hai bảng viện phí đã chốt, không được sửa âm thầm hoặc xóa. Khoản BH chịu 760.000 chưa nhận là công nợ bên BH, **không phải nợ người bệnh**. “Đã thanh toán phần NB” không đồng nghĩa toàn bộ lượt khám đã được tất toán tiền từ mọi bên.

### 3.4. Yêu cầu hủy dịch vụ đã thu tiền

Người bệnh yêu cầu hủy `CD-5524`. Bộ phận dịch vụ xác nhận chưa thực hiện, chưa lấy mẫu, chưa cấp vật tư, không có kết quả. Theo quy tắc hư cấu của cơ sở, dịch vụ này được hủy toàn bộ và hoàn đủ tiền NB. Không có phí hủy. Người có quyền duyệt hủy và người có quyền duyệt hoàn đã chấp thuận theo hai bước riêng.

Chỉ định chuyển sang “đã hủy” sau xác nhận nghiệp vụ. Bảng viện phí gốc vẫn tồn tại; tạo chứng từ điều chỉnh `DC-552` giảm đúng 300.000 của `CD-5524`, tham chiếu `VP-552`. Tạo khoản phải hoàn cho NB và chứng từ `HOAN-552` hoàn 300.000, liên kết với `THU-552` và `DC-552`. Trong bài, việc hoàn đã được xác nhận thành công. Không phát sinh lại dòng thu hoặc hoàn mới khi gửi lại cùng yêu cầu.

Dịch vụ hủy có `B = 0`, BH chịu bằng 0 nên không làm giảm yêu cầu `BH-552` 760.000. Điều này chỉ đúng với dữ liệu này; nếu dịch vụ hủy có phần BH chịu, phải điều chỉnh quyền lợi và trạng thái yêu cầu thanh toán tương ứng, không áp dụng máy móc kết luận “BH không đổi”.

## 4. Yêu cầu đầu ra của ca mẫu

Trước khi đọc phần tự đối chiếu, hãy lập một phương án xử lý dùng được trong buổi diễn tập giữa tiếp nhận, quản trị định danh, bộ phận kết quả và thu ngân. Chỉ dùng dữ liệu trong bài, không tự bổ sung một lần khám hay khoản thu khác.

1. Xác định điều kiện cho phép gộp, mã được giữ, thuộc tính được chọn và dữ liệu nào phải giữ nguyên nguồn. Nêu ít nhất ba tình huống phải dừng gộp.
2. Vẽ hoặc lập bảng ánh xạ từ hai hồ sơ đến từng lịch hẹn, lượt khám, chỉ định, kết quả, bảng viện phí, khoản thu và yêu cầu BH. Tách quan hệ “thuộc người bệnh hiện tại” khỏi “phát sinh từ hồ sơ nguồn”.
3. Mô tả việc giữ/hủy lịch hẹn và chứng minh không sinh lượt khám mới chỉ vì gộp.
4. Xây dựng các bước xử lý `KQ-5522` để bản đã ký không bị ghi đè. Nêu rõ ai được sửa và ai không được sửa.
5. Tính nghĩa vụ NB/BH sau gộp nhưng trước hủy; sau hủy nhưng trước hoàn; sau hoàn. Chỉ rõ tiền cơ sở đang giữ và công nợ từng bên ở mỗi mốc.
6. Đề xuất kiểm tra khi bấm gộp hai lần, khi mất phản hồi giữa chừng, khi có phát sinh dịch vụ đồng thời và khi phát hiện gộp nhầm sau đó.

Không viết câu trả lời chỉ dưới dạng “đã gộp thành công”. Kết quả cần có bằng chứng cho tính toàn vẹn dữ liệu, quyền truy cập, nguồn gốc kết quả và số tiền.

## 5. Sản phẩm mẫu: phương án gộp và các luồng liên quan

Sản phẩm hoàn chỉnh của ca là bộ phương án ở mục 5–8: ma trận quyền, trình tự xử lý, bảng ánh xạ, đối chiếu tiền theo ba mốc, tiêu chí kiểm thử và cách xử lý sai lệch. Bộ yêu cầu ở mục 4 thuộc cùng một ca mẫu; các bài thực hành độc lập nằm ở cuối bài.

### 5.1. Chốt phạm vi và trách nhiệm

| Vai trò giả lập | Được thực hiện | Không được thực hiện chỉ nhờ quyền này |
|---|---|---|
| Tiếp nhận | Phát hiện nghi trùng, lập yêu cầu, tra cứu phần định danh theo nhiệm vụ | Tự duyệt gộp; xem toàn bộ kết quả chuyên môn chỉ vì tìm thấy mã |
| Quản trị định danh | Kiểm tra bằng chứng, lập bảng ánh xạ, thực hiện gộp đã được duyệt | Tự sửa/đổi chữ ký kết quả; duyệt hoàn tiền |
| Người phê duyệt gộp độc lập | Duyệt đúng cặp mã và bằng chứng `XM-017` | Duyệt chung cho mọi lần gộp có cùng tên |
| Bộ phận kết quả và người ký có thẩm quyền | Hiệu chỉnh hành chính theo `SC-033`, ký bản thay thế trong phạm vi quyền | Sửa viện phí hoặc gán kết quả sang lượt khám khác để “cho gọn” |
| Thu ngân | Tra cứu nghĩa vụ và chứng từ, thực hiện hoàn đã duyệt | Tự duyệt hủy dịch vụ chuyên môn; tự đổi quyền lợi BH |
| Đối soát BH | Kiểm tra quyền lợi, yêu cầu chi trả và khoản nhận từ BH | Tạo lại yêu cầu BH chỉ vì mã người bệnh đổi |
| Người phụ trách lịch | Xử lý lịch trùng sau xác nhận | Xóa lịch cũ hoặc kết thúc lượt khám đã xảy ra |
| Kiểm soát nội bộ | Xem nhật ký và chứng từ trong phạm vi được cấp | Mặc nhiên có quyền sửa dữ liệu nguồn |

Gộp định danh không phải là cấp quyền mới. Quyền đọc kết quả vẫn kiểm tra theo vai trò, quan hệ chăm sóc/công việc và hạn chế truy cập của cơ sở. Nếu có vùng dữ liệu hạn chế hoặc khác đơn vị, chỉ được mở theo quyết định kiểm soát truy cập phù hợp; màn hình tổng hợp không được vô tình bỏ qua hạn chế cũ. Thu ngân cần thấy khoản phải trả, không mặc nhiên cần thấy nội dung kết quả.

### 5.2. Các bước thực hiện trong ca

**Bước 1: Chụp trạng thái trước gộp.** Ghi mã yêu cầu `GH-017`, cặp mã, người yêu cầu, người duyệt, `XM-017`, thời điểm và phiên bản dữ liệu được kiểm tra. Chụp danh sách liên kết và số dư, không sao chép dữ liệu nhạy cảm vào nhật ký không cần thiết. Kiểm tra không có một yêu cầu gộp khác đang xử lý cùng cặp mã.

**Bước 2: Kiểm tra thay đổi đồng thời.** Tạm ngăn tạo hồ sơ/lượt khám/chỉ định mới dưới mã sắp ngừng dùng trong cửa sổ chuyển đổi, hoặc áp dụng cơ chế kiểm tra phiên bản có hiệu lực tương đương. Nếu dữ liệu thay đổi sau lần kiểm tra, dừng chốt, lấy lại trạng thái và đánh giá lại; không bỏ sót phát sinh mới. Không được làm gián đoạn việc ghi nhận chăm sóc khẩn cấp chỉ để hoàn thành gộp; trường hợp ngoài cửa sổ kiểm soát phải chuyển quy trình ngoại lệ của cơ sở.

**Bước 3: Gộp định danh với phạm vi giới hạn.** `HS-010` là mã chính đang hoạt động. `HS-278` được đánh dấu “đã gộp vào HS-010” và trở thành bí danh không dùng cho phát sinh mới. Họ tên hiện hành là Nguyễn Mai An, điện thoại liên hệ hiện hành là `TEST-PHONE-NEW`; lưu nguồn, thời điểm xác minh và giá trị trước đổi. Không tự điền lại một giá trị chưa xác minh cho mọi trường khác.

Trong thiết kế thực hành này, giữ khóa nguồn của bản ghi đã phát sinh và thêm lớp ánh xạ định danh. Có thể triển khai kỹ thuật khác, nhưng vẫn phải bảo toàn được nguồn ban đầu và giải thích được mọi liên kết. Không tạo bản sao lượt khám hoặc kết quả dưới mã chính.

**Bước 4: Xác nhận trạng thái gộp đã cam kết.** Tra cứu mã cũ phải dẫn tới mã chính cùng cảnh báo đã gộp. Mã chính hiển thị đầy đủ dữ liệu ở hai lượt, không nhân đôi. Nếu một phân hệ như cổng trả kết quả chưa nhận ánh xạ, ghi trạng thái “chờ đồng bộ/đối soát”, ngăn thao tác có nguy cơ ghi sai dưới mã cũ và xử lý tiếp. Không báo toàn bộ ca hoàn tất khi còn phân hệ chưa đối chiếu.

**Bước 5: Xử lý các việc liên quan bằng luồng riêng.** Giữ `LH-701`, hủy `LH-884` có lưu lý do; tạo `KQ-5522/v2` theo `SC-033`; hủy `CD-5524`, lập `DC-552`, hoàn qua `HOAN-552`. Mỗi việc có người có quyền và chứng từ/trạng thái riêng. Gộp thành công không có nghĩa các việc này đã tự thành công.

**Bước 6: Đối soát cuối và đóng yêu cầu.** So sánh số lượng, định danh nguồn, phiên bản, công nợ và tiền thực nhận. Gắn các mã xử lý riêng vào `GH-017`; ghi rõ kết quả từng việc. Nếu hoàn tiền thất bại, giữ nghĩa vụ hoàn ở trạng thái chờ thực hiện, không ghi “đã hoàn” và không hoàn thêm lần nữa mà chưa kiểm tra giao dịch ban đầu.

### 5.3. Bảng ánh xạ sau xử lý

| Nhóm dữ liệu | Chủ thể hiện hành khi tra cứu | Nguồn và quan hệ phải giữ | Trạng thái cuối ca |
|---|---|---|---|
| `LK-401`, `CD-4011–4013` | `HS-010` | Nguồn `HS-010`, cùng quan hệ chỉ định–lượt khám ban đầu | Không đổi |
| `LK-552`, `CD-5521–5523` | `HS-010` qua ánh xạ | Nguồn `HS-278`, giữ `LK-552` | Không đổi vì gộp |
| `CD-5524` | `HS-010` qua ánh xạ | Nguồn `HS-278`, thuộc `LK-552` | Hủy theo luồng riêng; không có kết quả |
| Bốn đối tượng kết quả | `HS-010` khi đủ quyền xem | Giữ từng chỉ định, lượt khám, nguồn và người phát hành | Riêng `KQ-5522` có thêm `v2` |
| `VP-401`, `THU-401`, `BH-401`, khoản nhận BH | `HS-010` | Chứng từ nguồn `HS-010`, mã và lịch sử không đổi | Không thu hay gửi BH lại |
| `VP-552`, `THU-552`, `BH-552` | `HS-010` qua ánh xạ | Chứng từ nguồn `HS-278`, không đổi thành chứng từ mới | Giữ gốc; liên kết thêm điều chỉnh và hoàn |
| `DC-552`, `HOAN-552` | `HS-010` qua ánh xạ | Tham chiếu chứng từ gốc `VP-552`, `THU-552`, dòng `CD-5524` | Giảm phí và hoàn đúng 300.000 |
| `LH-701`, `LH-884` | Cùng giải quyết tới `HS-010` | Giữ lịch sử mã tạo lịch | Một lịch xác nhận, một lịch hủy |

Lịch sử chứng từ giữ thông tin đã phát hành tại thời điểm gốc. Màn hình có thể thêm tên/mã hiện hành bên cạnh thông tin nguồn; không sửa hồi tố bản chứng từ đã chốt chỉ để hai màn hình nhìn giống nhau.

### 5.4. Vì sao chọn thiết kế này?

1. **Tách mã hiện hành khỏi nguồn phát sinh:** ánh xạ `HS-278 → HS-010` cho phép tra cứu thống nhất nhưng vẫn giải thích được `LK-552`, kết quả và chứng từ từng thuộc mã nào. Sao chép toàn bộ sang mã chính sẽ có nguy cơ đếm đôi và mất liên kết với phản hồi BH theo mã cũ.
2. **Tách quyền gộp khỏi quyền sửa kết quả và hoàn tiền:** bằng chứng cùng người không phải giấy phép sửa bản đã ký hoặc chi tiền. Các yêu cầu `GH-017`, `SC-033`, `DC-552` và `HOAN-552` phải có bằng chứng, người có quyền và trạng thái riêng.
3. **Giữ sổ gốc, ghi điều chỉnh có tham chiếu:** `VP-552` và `THU-552` giải thích được khoản đã phát hành/đã thu; `DC-552` giải thích giảm nghĩa vụ, còn `HOAN-552` chứng minh đã trả tiền. Một dòng âm không thể thay thế cả hai sự kiện.
4. **Đối soát từng phân hệ trước khi đóng:** gộp định danh có thể đã cam kết nhưng cổng kết quả hoặc luồng hoàn vẫn chưa xong. Trạng thái từng việc giúp chặn thao tác sai mà không tuyên bố hoàn tất quá sớm.

### 5.5. Tiêu chí chấp nhận của sản phẩm mẫu

| Given — điều kiện đã có | When — hành động | Then — bằng chứng phải thấy |
|---|---|---|
| `XM-017` hợp lệ, `GH-017` được duyệt, kiểm kê chưa đổi | Cam kết gộp đúng cặp | `HS-278` dẫn tới `HS-010`, không tạo phát sinh mới; vẫn giữ 2 lượt khám và 7 chỉ định |
| `KQ-5522/v1` đã ký; `SC-033` được duyệt riêng | Người có quyền phát hành bản sửa | Có `v2` thay thế `v1`, cùng `CD-5522/LK-552/HS-278`; đọc được lịch sử theo quyền; 4 đối tượng kết quả có 5 phiên bản |
| `CD-5524` chưa thực hiện, `B = 0`, đã duyệt hủy và hoàn | Ghi điều chỉnh rồi hoàn thành công | Chỉ giảm nghĩa vụ NB 300.000, không giảm BH 760.000; giữ chứng từ gốc và liên kết hoàn |
| `GH-017` đã cam kết nhưng cổng kết quả chưa nhận ánh xạ | Người thao tác yêu cầu đóng toàn ca | Không đóng hoàn tất; ghi phân hệ chờ đối soát, kiểm tra quyền và ngăn ghi mới sai mã cũ |

**Nhánh ngoại lệ:** nếu thiếu `XM-017` hoặc phát hiện xung đột định danh, dừng trước cam kết và giữ nguyên dữ liệu nguồn để xác minh. Nếu đã cam kết mà phân hệ chưa đồng bộ, không gửi một lệnh gộp mới để “thử lại”; tra trạng thái `GH-017` rồi hoàn tất đồng bộ có kiểm soát. Các nhánh này không tự sinh thêm khoản thu, hoàn, lượt khám hay phiên bản kết quả.

## 6. Đối chiếu số tiền theo từng mốc

### 6.1. Gộp định danh xong, chưa hủy dịch vụ

Gộp không phải giao dịch tài chính, nên nghĩa vụ vẫn là:

```text
Tổng viện phí                    = 1.000.000 + 1.500.000 = 2.500.000
BH chịu                          =   640.000 +   760.000 = 1.400.000
NB chịu                          =   360.000 +   740.000 = 1.100.000
NB đã nộp                        = 1.100.000
BH đã trả                        =   640.000
Tiền đã nhận, chưa có hoàn        = 1.740.000
NB còn phải nộp                   =         0
BH còn phải trả                   =   760.000
Kiểm tra                         = 1.740.000 + 760.000 = 2.500.000
```

Không tạo một khoản phải thu NB 740.000 mới khi `LK-552` xuất hiện dưới `HS-010`; phần này đã có `THU-552`.

### 6.2. Đã hủy và ghi điều chỉnh, chưa chuyển tiền hoàn

`DC-552` có giá trị điều chỉnh phí `−300.000`, phân bổ BH `0`, phân bổ NB `−300.000`. Bảng viện phí nguồn không bị xóa; giá trị ròng của lượt `LK-552` là `1.500.000 − 300.000 = 1.200.000`, trong đó BH chịu 760.000, NB chịu 440.000.

```text
Tổng phí ròng                    = 2.500.000 − 300.000 = 2.200.000
Nghĩa vụ BH                      = 1.400.000
Nghĩa vụ NB                      = 1.100.000 − 300.000 =   800.000
NB đã nộp, chưa hoàn             = 1.100.000
Số cơ sở phải hoàn NB            =   300.000
BH còn phải trả                  =   760.000
Tiền cơ sở đang giữ              = 1.740.000
Đối chiếu                        = 1.740.000 + 760.000 − 300.000 = 2.200.000
```

Khoản 300.000 ở đây là cơ sở nợ NB, không phải NB nợ cơ sở. Không được báo “NB còn phải trả −300.000” mà không giải thích đó là khoản có thể hoàn. Không tự bù khoản này sang một lượt khám tương lai hoặc sang nghĩa vụ của bên BH.

### 6.3. Đã hoàn thành công

| Chỉ tiêu | `LK-401` | `LK-552` sau hủy/hoàn | Tổng dưới mã chính |
|---|---:|---:|---:|
| Giá trị dịch vụ ròng | 1.000.000 | 1.200.000 | **2.200.000** |
| BH chịu | 640.000 | 760.000 | **1.400.000** |
| NB chịu | 360.000 | 440.000 | **800.000** |
| Thu NB ban đầu | 360.000 | 740.000 | **1.100.000** |
| Hoàn NB | 0 | 300.000 | **300.000** |
| Thực thu NB sau hoàn | 360.000 | 440.000 | **800.000** |
| Đã nhận từ BH | 640.000 | 0 | **640.000** |
| NB còn phải nộp | 0 | 0 | **0** |
| Cơ sở còn phải hoàn NB | 0 | 0 | **0** |
| BH còn phải trả | 0 | 760.000 | **760.000** |

Hai phép kiểm cuối:

- Theo trách nhiệm chi trả: `800.000 NB + 1.400.000 BH = 2.200.000`.
- Theo dòng tiền và phải thu: `1.100.000 thu NB + 640.000 nhận BH − 300.000 hoàn NB + 760.000 BH còn nợ = 2.200.000`.

Tiền ròng cơ sở đã nhận là `1.440.000`, không phải 2.200.000. Còn 760.000 phải thu BH. Không đổi trạng thái `BH-552` thành “đã thanh toán” khi mới chỉ gộp hồ sơ, và không gửi lại 760.000 như một yêu cầu mới dưới `HS-010`.

Khi đối soát nhận phản hồi của `BH-552` theo mã `HS-278`, hệ thống phải tìm được yêu cầu gốc qua định danh yêu cầu và ánh xạ, không mở thêm một khoản phải thu trùng. Nếu đối tác yêu cầu sửa thông tin định danh, dùng luồng sửa/thay thế yêu cầu có liên kết nguồn và xác nhận không thanh toán hai lần.

## 7. Kiểm thử nghiệp vụ cho ca gộp

Bảng dưới là các tiêu chí để người học kiểm chứng phương án, không thay thế việc kiểm định hệ thống thật hoặc kiểm tra bảo mật.

| Ca kiểm thử | Thao tác/điều kiện | Kết quả phải quan sát |
|---|---|---|
| Xác minh chưa đủ | Bỏ dữ kiện `XM-017`, chỉ còn tên và ngày sinh gần giống | Không cho chốt gộp; chuyển xác minh, không mất dữ liệu |
| Gộp đúng cặp | Thực hiện `GH-017` đã duyệt | Một mã hoạt động, một bí danh; hai lượt khám; bảy chỉ định còn truy vết |
| Gửi lặp | Gửi lại `GH-017` hoặc bấm gộp lần hai | Trả lại kết quả xử lý trước hoặc báo đã gộp; không tạo chuỗi ánh xạ vòng, bản sao hay giao dịch tiền |
| Mất phản hồi | Giao diện hết thời gian chờ sau khi yêu cầu được gửi | Tra trạng thái bằng `GH-017` trước khi thử lại; không đoán rằng thao tác chưa xảy ra |
| Phát sinh đồng thời | Một chỉ định mới được ghi khi bản kiểm kê đã cũ | Phát hiện thay đổi, dừng chốt/lấy lại kiểm kê; không bỏ sót hoặc gán sai chủ thể |
| Tra cứu bằng mã cũ | Tìm `HS-278` hoặc mở liên kết kết quả đã lưu | Dẫn tới đúng người qua bí danh khi đủ quyền; không cho đăng ký mới dưới mã ngừng dùng |
| Lịch trùng | Mở danh sách ngày 10/06 sau xử lý | `LH-701` còn xác nhận, `LH-884` hủy có lý do; không có lượt khám tự sinh |
| Nguồn gốc kết quả | Mở `KQ-5522/v2`, rồi lịch sử | Thấy `CD-5522 → LK-552 → HS-278 → HS-010`, cả `v1` và `v2`, `SC-033`, người ký và thời điểm |
| Quyền bị giới hạn | Tài khoản thu ngân thử mở nội dung kết quả | Không được đọc chỉ nhờ gộp; vẫn xem được chứng từ cần cho công việc |
| Hủy dịch vụ chưa thực hiện | Hủy đúng `CD-5524` đã thu tiền | Một điều chỉnh −300.000 cho NB; BH không đổi; không xóa phiếu thu hoặc tạo kết quả |
| Hủy sai điều kiện | Giả sử dịch vụ đã có kết quả hoặc vật tư đã dùng | Không áp dụng luồng hủy toàn bộ của ca; chuyển người có thẩm quyền xử lý ngoại lệ |
| Hoàn bị lặp | Gửi lại yêu cầu `HOAN-552` đã thành công | Chỉ hoàn tổng cộng 300.000; định danh giao dịch và phân bổ gốc chặn hoàn lần hai |
| Đối soát BH | Nhận thông tin cho `BH-552` với mã hồ sơ cũ | Tìm đúng công nợ 760.000, không tạo yêu cầu mới hoặc chuyển nợ sang NB |
| Phân hệ chưa đồng bộ | Cổng kết quả còn nhận `HS-278` độc lập | Hiện việc chưa hoàn tất và xử lý đồng bộ có kiểm soát; không báo hoàn tất toàn ca |

Bất biến về số lượng cuối ca: **2 bản ghi hồ sơ còn lưu, trong đó 1 mã hoạt động; 2 lịch hẹn, trong đó 1 xác nhận và 1 hủy; 2 lượt khám; 7 chỉ định, trong đó 6 hoàn tất và 1 hủy; 4 đối tượng kết quả cận lâm sàng với 5 phiên bản đã lưu; 2 bảng viện phí gốc, 1 chứng từ điều chỉnh và 1 chứng từ hoàn**. Hai bản ghi khám vẫn tồn tại và không bị tính vào bốn kết quả cận lâm sàng.

## 8. Nhật ký và cách xử lý khi phát hiện gộp nhầm

Nhật ký cần đủ để trả lời: ai yêu cầu, ai duyệt, đã dùng bằng chứng nào, thay đổi gì, ở thời điểm nào và trạng thái thực thi của từng phân hệ. Tối thiểu ghi `GH-017`, cặp mã nguồn/đích, tham chiếu `XM-017`, giá trị định danh trước/sau có kiểm soát quyền đọc, người thao tác, người duyệt, thời gian, đối tượng liên quan và kết quả thành công/thất bại. Các sự kiện hủy lịch, điều chỉnh kết quả, hủy phí và hoàn tiền giữ mã riêng, cùng tham chiếu tới ca gộp; không gộp tất cả thành một dòng “sửa người bệnh”.

Trong diễn tập, phải dừng chốt khi có xung đột định danh chưa giải thích, chưa có phê duyệt, có một yêu cầu gộp khác đang giữ quyền xử lý, thay đổi dữ liệu chưa được kiểm kê lại, hoặc không kiểm tra được liên kết kết quả/chứng từ tại thời điểm cam kết. Chỉ chia sẻ nhật ký theo quyền cần thiết; không đưa toàn bộ kết quả hoặc giấy tờ định danh vào báo cáo phổ biến rộng.

Nếu sau này phát hiện hai hồ sơ thực ra của hai người, không “hoàn tác” bằng cách sao chép toàn bộ dữ liệu mới về `HS-278` hoặc xóa `GH-017`. Cần mở sự cố định danh, hạn chế các thao tác có nguy cơ tiếp tục gán sai, bảo toàn nhật ký và đánh giá từng đối tượng đã phát sinh từ sau gộp. Người có thẩm quyền xác minh lại chủ thể của mỗi lượt khám, chỉ định, kết quả và chứng từ trước khi tách theo quy trình được phê duyệt.

Việc tách hồ sơ không tự thu hồi tiền đã hoàn, đảo tiền BH đã nhận hay làm mất hiệu lực bản kết quả đã ký. Mọi điều chỉnh kết quả/tài chính cần chứng từ, phê duyệt và liên kết riêng. Phương án khôi phục phải tính đến các hệ thống đã nhận dữ liệu, thay vì giả định chỉ sửa một mã là đủ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Tự gộp chỉ vì trùng ngày sinh hoặc mã quyền lợi | Lấy tín hiệu nghi trùng làm bằng chứng xác minh, có thể trộn dữ liệu hai người | Sai: “trùng thẻ → gộp”. Đúng: yêu cầu bằng chứng như `XM-017`, kiểm tra xung đột và phê duyệt đúng cặp trước cam kết |
| Xóa `HS-278` rồi chép lại mọi phát sinh dưới mã chính | Nhầm hợp nhất định danh với chuyển/xóa lịch sử; liên kết cũ và phản hồi `BH-552` không còn truy được | Giữ hồ sơ nguồn đã gộp và ánh xạ; kiểm kê từng đối tượng trước/sau, không tạo bản sao `LK-552` |
| Gộp hai lượt khám hoặc xóa một chỉ định vì cùng người | Nhầm chủ thể với sự kiện; làm mất lần tiếp nhận, nguồn kết quả hoặc dòng viện phí hợp lệ | Giữ `LK-401` và `LK-552` riêng; chỉ hủy `CD-5524` theo phê duyệt, không dùng thao tác gộp để sửa dịch vụ |
| Sửa tên trực tiếp trong `KQ-5522/v1`, giữ nguyên dấu kiểm | Coi sửa hành chính là không đổi tệp; phá vỡ chứng cứ bản đã ký | Tạo `v2` theo `SC-033`, giữ `v1`, ghi người ký và lý do thay thế; dấu kiểm toàn tệp khác nhau, nguồn/chỉ định không đổi |
| Thu lại 740.000 hoặc chuyển 760.000 BH chưa trả sang NB | Bỏ qua phân bổ chứng từ hoặc nhầm bên nợ; NB bị thu trùng | Đối chiếu `THU-552` đã thu đủ NB và `BH-552` còn phải thu BH; thay mã hiển thị không mở nghĩa vụ mới |
| Xóa dòng phí 300.000 rồi báo “đã hoàn” | Nhầm giảm phí với chuyển tiền, không có bằng chứng hoàn hoặc mất sổ gốc | Giữ `VP-552/THU-552`, lập `DC-552`, theo dõi phải hoàn; chỉ đóng hoàn khi `HOAN-552` thành công; gửi lại không hoàn lần hai |
| Cho thu ngân đọc nội dung kết quả sau gộp | Nhầm màn hình tổng hợp với cấp quyền, làm lộ dữ liệu ngoài nhiệm vụ viện phí | Kiểm tra quyền ở từng phân hệ; thử ca thu ngân bị từ chối nội dung phiếu nhưng vẫn xem được chứng từ cần thiết |
| Đóng toàn ca khi cổng kết quả chưa đồng bộ | Nhầm thành công một bước với toàn quy trình, để liên kết cũ giải quyết sai chủ thể | Ghi phân hệ chờ đối soát, ngăn ghi mới dưới mã cũ và kiểm tra đủ liên kết trước khi đóng |

## Bài thực hành

Bốn bài dưới đây dùng các lát cắt độc lập của dữ liệu giả lập. Mỗi bài có thể giải từ đầu vào được nêu; không cộng thêm sự kiện giữa các bài và không suy diễn đây là chính sách thực tế.

### Bài 1 — Phân loại và kiểm kê định danh

**Đầu vào:** `XM-017` đã xác minh hai mã cùng người; giữ `HS-010`. Có `LK-401` nguồn `HS-010`, `LK-552` nguồn `HS-278`. Hai lịch `LH-701/LH-884` cùng nhu cầu, cùng khung giờ 10/06/2027 09:00–09:20 tại `TN-02`, đã xác nhận giữ lịch thứ nhất; cả hai lịch chưa sinh lượt khám hay đặt cọc.

**Đầu ra:** lập bảng bốn dòng cho hai lượt khám và hai lịch, có cột mã hiện hành, nguồn tạo, trạng thái sau xử lý và tác động lên số lượng lượt khám. Nêu số hồ sơ còn lưu, mã hoạt động, lịch còn hiệu lực và lượt khám sau xử lý. Cuối cùng nêu quyết định nếu **chỉ ở nhánh giả định riêng** bỏ bằng chứng `XM-017` và chỉ còn thông tin giống nhau.

### Bài 2 — Rà soát phương án sửa kết quả và quyền đọc

**Đầu vào:** `KQ-5522/v1` thuộc `CD-5522/LK-552`, nguồn `HS-278`, đã ký bởi `KY-08` ngày 04/06/2027 11:10; tên sai Nguyễn Mai Ân. `SC-033` đã được duyệt sửa tên thành Nguyễn Mai An; người ký có thẩm quyền ký bản mới ngày 05/06/2027 10:20. Mã hiện hành là `HS-010`. Nội dung chuyên môn kiểm thử không đổi. Thu ngân chỉ có quyền viện phí.

Một bản thiết kế đề xuất ba việc: sửa trực tiếp `v1` và giữ `HASH-5522-V1`; đổi nguồn của kết quả thành `HS-010`; cho thu ngân đọc nội dung phiếu vì “đã cùng một hồ sơ”.

**Đầu ra:** bác bỏ hoặc chấp nhận từng việc kèm lý do; lập bảng trạng thái `v1/v2` tối thiểu gồm tên, nguồn, mã hiện hành, chỉ định/lượt khám, quan hệ thay thế, dấu kiểm và người/thời điểm ký. Nêu quyền của quản trị định danh, bộ phận kết quả/người ký và thu ngân. Không viết hay sửa nội dung chuyên môn.

### Bài 3 — Sửa bảng đối soát trước khi hoàn

**Đầu vào:** ngay sau gộp, phí gốc cả hai lượt 2.500.000; BH chịu 1.400.000, NB chịu 1.100.000; đã thu NB 1.100.000 và nhận BH 640.000; `BH-552` 760.000 chưa được trả. Đã ghi `DC-552` giảm 300.000 cho NB của dịch vụ chưa thực hiện `CD-5524`, `B = 0`. `HOAN-552` chưa chuyển tiền ở mốc này.

Báo cáo nháp ghi: “phí ròng 2.200.000; cơ sở đã nhận ròng 2.200.000; NB nợ −300.000; BH-552 đã tất toán”.

**Đầu ra:** sửa báo cáo thành các chỉ tiêu tách biệt: phí ròng, nghĩa vụ NB/BH, tiền đang giữ, NB còn phải nộp, cơ sở phải hoàn NB và BH còn phải trả. Viết một đẳng thức đối soát. Sau đó tính lại tiền ròng đang giữ và số phải hoàn khi **chỉ khoản hoàn 300.000 này** đã được xác nhận thành công; không giả định BH trả thêm.

### Bài 4 — Thiết kế bảng quyết định cho sự cố

**Đầu vào:** xét riêng bốn nhánh không cộng dồn: (A) giao diện mất phản hồi nhưng tra `GH-017` thấy đã cam kết; (B) phiên bản kiểm kê đã đổi vì có phát sinh chỉ định trước khi cam kết; (C) trung tâm đã gộp nhưng cổng kết quả chưa nhận ánh xạ; (D) sau gộp phát hiện khả năng hai mã thuộc hai người, chưa biết đối tượng nào bị gán sai. Không có chi tiết dịch vụ/giá hay giao dịch bổ sung để tính lại tiền.

**Đầu ra:** lập bảng bốn dòng với quyết định tiếp tục/dừng, thao tác bị chặn, người/bộ phận cần xử lý, bằng chứng cần lấy và điều kiện kết thúc từng nhánh. Viết hai tiêu chí Given–When–Then kiểm tra không nhân đôi phát sinh và không cấp thêm quyền khi đồng bộ lại. Không tự “hoàn tác toàn bộ” hoặc tự tạo chứng từ đảo tiền ở nhánh D.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Bảng kiểm kê tối thiểu:

| Đối tượng | Mã hiện hành khi tra cứu | Nguồn tạo giữ lại | Trạng thái / tác động số lượt khám |
|---|---|---|---|
| `LK-401` | `HS-010` | `HS-010` | Giữ lượt đã phát sinh; không thêm lượt |
| `LK-552` | `HS-010` qua ánh xạ | `HS-278` | Giữ lượt riêng; không gộp vào `LK-401` |
| `LH-701` | `HS-010` | `HS-010` | Còn xác nhận; chưa tạo lượt khám |
| `LH-884` | `HS-010` qua ánh xạ | `HS-278` | Hủy có lý do sau xác nhận; không xóa và không tạo lượt |

Còn 2 bản ghi hồ sơ, 1 mã hoạt động; 2 lịch còn lưu với 1 lịch hiệu lực và 1 hủy; 2 lượt khám. Đây là kiểm kê đối tượng, không phải lấy số mã hoạt động làm số lượt khám. Ở nhánh thiếu `XM-017`, chưa đủ điều kiện chốt gộp; giữ hai mã và đưa xác minh, không áp dụng kết quả sau gộp của nhánh chính.

**Bài 2.** Cả ba đề xuất đều bị bác bỏ: ghi đè phá bản đã ký; đổi nguồn mất truy vết; quyền viện phí không bao gồm đọc nội dung kết quả. Bảng đúng:

| Thuộc tính | `v1` | `v2` |
|---|---|---|
| Tên trên bản phát hành | Nguyễn Mai Ân | Nguyễn Mai An |
| Hồ sơ nguồn / mã hiện hành | `HS-278` / `HS-010` qua ánh xạ | `HS-278` / `HS-010` qua ánh xạ |
| Chỉ định / lượt khám | `CD-5522` / `LK-552` | Giữ nguyên `CD-5522` / `LK-552` |
| Quan hệ và trạng thái | Bản đã ký, sau sửa được thay thế, còn trong lịch sử | Bản hiện hành đã ký, thay thế `v1` theo `SC-033` |
| Dấu kiểm minh họa | `HASH-5522-V1`, không đổi bản gốc | `HASH-5522-V2`, không coi là cùng dấu kiểm toàn tệp |
| Người/thời điểm ký | `KY-08`, 04/06/2027 11:10 | Người ký có thẩm quyền, 05/06/2027 10:20; đầu vào không cho mã người ký mới nên không tự đặt mã |

Quản trị định danh chỉ thực hiện gộp trong quyền được duyệt, không sửa kết quả. Bộ phận kết quả xử lý `SC-033` và người có thẩm quyền ký bản mới; đọc lịch sử theo quyền. Thu ngân chỉ tra nghĩa vụ/chứng từ cần thiết. Việc phần chuyên môn không đổi không làm cho hai tệp có tên khác nhau trở thành cùng một bản đã ký.

**Bài 3.** Trước hoàn: phí ròng 2.200.000; nghĩa vụ NB 800.000 và BH 1.400.000; tiền cơ sở đang giữ 1.740.000; NB còn phải nộp 0; cơ sở phải hoàn NB 300.000; BH còn phải trả 760.000. Đẳng thức: `1.740.000 + 760.000 − 300.000 = 2.200.000`. Không gọi số âm là nợ NB vì chiều nghĩa vụ đang ngược lại. Sau hoàn thành công, tiền ròng đang giữ là `1.740.000 − 300.000 = 1.440.000`, phải hoàn còn 0; BH vẫn nợ 760.000. Phí ròng và nghĩa vụ từng bên không đổi ở bước chuyển tiền hoàn, vì đã được điều chỉnh ở `DC-552`.

**Bài 4.** Một bảng quyết định đạt yêu cầu:

| Nhánh | Quyết định và thao tác bị chặn | Người/bộ phận, bằng chứng và điều kiện kết thúc |
|---|---|---|
| A | Không tạo lệnh gộp mới hoặc sao chép dữ liệu; tiếp tục kiểm tra các việc liên quan từ trạng thái đã cam kết | Quản trị định danh đối chiếu `GH-017`, ánh xạ và nhật ký; kết thúc nhánh mất phản hồi khi xác nhận đúng kết quả đã cam kết và không có phát sinh trùng |
| B | Dừng cam kết theo kiểm kê cũ; không bỏ qua chỉ định đồng thời | Quản trị định danh phối hợp phân hệ phát sinh, lấy lại phiên bản/danh sách liên kết, xác minh và duyệt lại nếu phạm vi thay đổi; chỉ tiếp tục khi phạm vi hiện hành đã đối chiếu |
| C | Không đóng toàn ca; chặn ghi mới dưới mã cũ và không nới quyền đọc | Bộ phận phụ trách cổng kết quả đối chiếu ánh xạ, trạng thái đồng bộ và kiểm tra quyền; kết thúc khi tra mã cũ về đúng người, đủ dữ liệu, không nhân đôi và quyền vẫn đúng |
| D | Mở sự cố, hạn chế gán tiếp sai; không xóa nhật ký, không đảo tiền hay sao chép toàn bộ về mã cũ | Người có thẩm quyền định danh phối hợp bộ phận kết quả/tài chính xác minh từng đối tượng và các nơi đã nhận dữ liệu; kết thúc khi phương án tách được duyệt, thực hiện và đối soát theo từng luồng riêng |

Hai tiêu chí mẫu: **Given** `GH-017` đã cam kết, **When** nhận lại cùng yêu cầu, **Then** trả trạng thái trước và không tạo thêm hồ sơ/lượt khám/chứng từ. **Given** cổng kết quả đang chờ đồng bộ và tài khoản thu ngân không có quyền nội dung kết quả, **When** cổng nhận ánh xạ mới, **Then** vẫn từ chối đọc nội dung phiếu và không mở thêm quyền chỉ vì đổi mã. Bảng không tính lại số tiền nhánh D vì chưa có bằng chứng chủ thể/chứng từ để phân bổ lại.

</details>

## Câu hỏi tự kiểm tra

1. Mã hồ sơ nội bộ, số giấy tờ và mã quyền lợi có thay thế được vai trò của nhau trong quyết định gộp không? Vì sao?
2. Một chỉ định đã thu tiền nhưng chưa thực hiện có tự được tính là một kết quả không?
3. Vì sao tổng số đối tượng kết quả có thể giữ nguyên dù số phiên bản tăng?
4. Nếu thay bằng một dịch vụ hủy có phần BH chịu lớn hơn 0, có còn kết luận BH không đổi như ca này không?
5. Vì sao cần tách trường “phần BH chịu” khỏi “đã nhận tiền BH” trên màn hình viện phí?
6. Nhật ký thao tác và chuỗi nguồn gốc phiên bản trả lời hai câu hỏi khác nhau nào? Có nên đưa toàn bộ nội dung kết quả vào nhật ký dùng rộng rãi không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Mã hồ sơ là định danh nội bộ, giấy tờ hỗ trợ nhận dạng và mã quyền lợi phục vụ quyền chi trả; từng loại có nguồn/cách xác minh riêng. Thông tin trùng chỉ là tín hiệu kiểm tra, không thay bằng chứng cùng người và quyết định gộp được duyệt.
2. Không. Thu tiền là sự kiện tài chính; kết quả cần gắn với chỉ định đã được thực hiện/phát hành theo quy trình. `CD-5524` chưa thực hiện nên không có kết quả dù đã có tiền trong `THU-552`.
3. Phiên bản là các trạng thái phát hành của cùng một đối tượng. `KQ-5522/v2` thay thế bản trước của `KQ-5522`, không phải xét nghiệm mới; vì thế vẫn 4 đối tượng nhưng có 5 phiên bản lưu.
4. Không. Kết luận BH không đổi chỉ dựa trên `B = 0` của `CD-5524`. Nếu có BH chịu, phải xác định phần giảm và xử lý sửa yêu cầu/đối soát theo trạng thái đã gửi, đã duyệt hoặc đã nhận, không lấy quy tắc hư cấu của ca làm quy tắc chung.
5. Nghĩa vụ đã xác định không phải dòng tiền đã nhận. Ở ca này BH chịu 1.400.000 nhưng mới trả 640.000; gộp hồ sơ không làm 760.000 đang chờ trở thành đã thanh toán hay trở thành nợ NB.
6. Nhật ký trả lời ai làm/thử làm gì, khi nào, trên đối tượng nào và thành công hay thất bại; chuỗi nguồn gốc giải thích bản kết quả hình thành/thay thế từ đâu, do ai và theo yêu cầu nào. Chúng bổ sung nhau, không thay nhau. Chỉ ghi thông tin tối thiểu và giới hạn quyền đọc; không chép toàn bộ nội dung kết quả vào nhật ký phổ biến rộng.

</details>

## Checklist trước khi xuất bản

- [ ] Xác minh đúng cặp `HS-010/HS-278` bằng `XM-017`, có người yêu cầu và người duyệt độc lập; thiếu bằng chứng thì dừng gộp.
- [ ] Giữ `HS-010` hoạt động, `HS-278` còn tra được qua ánh xạ; không còn đường đăng ký phát sinh mới dưới mã đã gộp và không tạo vòng ánh xạ.
- [ ] Đối chiếu đủ 2 lượt khám, 7 chỉ định và nguồn của từng đối tượng; không sao chép hoặc hợp nhất lượt khám.
- [ ] Kiểm tra 2 lịch còn lưu, `LH-701` xác nhận và `LH-884` hủy có lý do; hủy lịch không tự sinh hoặc xóa lượt khám.
- [ ] Truy được `KQ-5522/v2 → CD-5522 → LK-552 → HS-278 → HS-010`, đọc lịch sử `v1` theo quyền, có `SC-033`, người ký/thời điểm và dấu kiểm riêng.
- [ ] Đếm đúng 4 đối tượng kết quả cận lâm sàng, 5 phiên bản, 2 bản ghi khám riêng; `CD-5524` không có kết quả.
- [ ] Thử tài khoản thu ngân không đọc được nội dung kết quả, nhưng vẫn xem được chứng từ cần thiết; ánh xạ không bỏ qua hạn chế truy cập cũ.
- [ ] Giữ đủ chứng từ gốc và liên kết `DC-552/HOAN-552`; phân biệt điều chỉnh phí, phải hoàn và hoàn thành công; tổng hoàn không vượt 300.000.
- [ ] Đối soát phí ròng 2.200.000 = NB 800.000 + BH 1.400.000; sau hoàn tiền ròng 1.440.000 + phải thu BH 760.000 = 2.200.000, NB còn nộp 0.
- [ ] Kiểm thử gửi lặp/mất phản hồi không sinh trùng; thay đổi phiên bản buộc lấy lại kiểm kê; chưa đồng bộ thì chưa đóng toàn ca; gộp nhầm chuyển xử lý sự cố có phê duyệt.

## 9. Kết luận của ca thực hành

Ca được xử lý đúng khi một người được tra cứu nhất quán dưới `HS-010`, mã `HS-278` vẫn truy ngược được, hai lượt khám và toàn bộ nguồn gốc kết quả/chứng từ được bảo toàn. Lịch hẹn trùng được giải quyết riêng; kết quả sửa tên có bản mới và lịch sử ký; dịch vụ chưa thực hiện được hủy bằng điều chỉnh chứ không xóa khoản thu.

Con số chốt của bài là **phí ròng 2.200.000; NB chịu và đã nộp ròng 800.000; BH chịu 1.400.000, đã trả 640.000 và còn phải trả 760.000**. Gộp định danh tự nó không thay đổi những quyền lợi hay dòng tiền này. Đó là ranh giới quan trọng nhất giữa hợp nhất hồ sơ người bệnh và xử lý nghiệp vụ phát sinh trên hồ sơ.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của HL7, cố định theo FHIR R4 v4.0.1 để tra mô hình dữ liệu và dấu vết. Chúng không quy định mức BH 80%, quy tắc hủy/hoàn hoặc ma trận phê duyệt hư cấu của bài; không mặc định phần mềm thực tế phải triển khai FHIR hay đúng các nhãn trạng thái trong ca.

1. [HL7 FHIR R4 — Patient, mục Patient ids và Linking Patients](https://hl7.org/fhir/R4/patient.html): tra sự khác nhau giữa mã tài nguyên và định danh người bệnh, liên kết hồ sơ trùng bằng `Patient.link`, đặc biệt quan hệ `replaced-by`.
2. [HL7 FHIR R4 — DiagnosticReport](https://hl7.org/fhir/R4/diagnosticreport.html): tra ranh giới giữa báo cáo kết quả, chỉ định yêu cầu, quan sát thành phần và ngữ cảnh người bệnh/lượt khám; tránh đồng nhất chỉ định với kết quả.
3. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra cách ghi hoạt động tạo/sửa/ký, tác nhân và nguồn liên quan tới một tài nguyên hoặc phiên bản; dùng khi thiết kế dấu vết của `v1/v2`.
4. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra mục đích nhật ký an ninh, tác nhân, đối tượng, thời điểm và kết quả sự kiện; đối chiếu với truy vết nguồn gốc và quyền đọc nhật ký.
