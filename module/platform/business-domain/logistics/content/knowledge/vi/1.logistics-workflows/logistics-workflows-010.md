# Thực hành lần theo một kiện hàng qua toàn bộ mạng vận hành

> **Trọng tâm bài học:** Tái dựng hành trình của đúng một kiện bằng chuỗi bàn giao, kết quả từng lần giao và chứng từ thu/nộp COD tại một thời điểm chốt xác định. **Nguyên tắc cốt lõi:** Mỗi kết luận phải có bằng chứng đúng phạm vi; bản tin trùng, sự kiện đến muộn và tiền chưa thu không được làm phát sinh kết quả giao hoặc khoản thiếu nộp giả.

## Mục tiêu học tập

- Lập quan hệ định danh giữa đơn hàng, vận đơn, kiện, lần giao và khoản thu mà không dùng các mã thay thế cho nhau.
- Tái dựng bên nhận giữ được xác nhận ở từng điểm và chỉ ra khoảng bàn giao chưa đủ bằng chứng.
- Xử lý bản tin gửi lại và dữ liệu đến sai thứ tự mà không nhân đôi giao hàng, tiền thu hoặc làm lùi trạng thái đã có căn cứ.
- Tính riêng kết quả giao, thực thu, thực nộp và chênh lệch COD theo đúng phạm vi và thời điểm chốt.
- Tạo phiếu truy vết, hồ sơ ngoại lệ và tiêu chí nghiệm thu có kết quả quan sát được cho một ca logistics đầu-cuối.

Lần theo một kiện hàng không chỉ là nối các dòng “đã nhận”, “đã xuất” và “đã giao” trên màn hình tracking. Người phân tích nghiệp vụ phải tái dựng được hành trình vật lý, bên đang giữ hàng, bằng chứng chuyển giao và những phần việc còn mở. Khi bản quét bị gửi lại hoặc đến muộn, lịch sử vẫn phải giải thích được vì sao kết quả hiện tại được chấp nhận.

Bài thực hành sử dụng một mạng giao nhận nội địa giả định. Toàn bộ mã, số tiền, mốc ngày và quy tắc dịch vụ dưới đây là dữ liệu học tập; không phải chính sách chung của các doanh nghiệp. Các điều kiện về quyền nhận hàng, thu hộ và bàn giao được coi là đã được các bên thống nhất trong phạm vi tình huống.

## 1. Đầu ra cần tạo khi lần theo một kiện

Sau khi phân tích hồ sơ, người học cần lập được bốn sản phẩm cụ thể:

1. **Hồ sơ định danh:** kiện thuộc đơn nào, vận đơn nào, đang xét lần giao nào và khoản COD nào.
2. **Bảng hành trình có căn cứ:** từng điểm đi qua, bên giao/nhận, thời điểm phát sinh và bằng chứng chấp nhận.
3. **Bảng trạng thái tại một thời điểm chốt:** hàng, lần giao, chứng từ, tiền thu/nộp và những điều chưa thể kết luận.
4. **Danh sách ngoại lệ có người xử lý:** xác định sai lệch, căn cứ còn thiếu, bên phải hành động và điều kiện đóng ngoại lệ.

Một hành trình được giải thích đầy đủ phải trả lời được câu hỏi phản chứng: nếu bỏ một dòng quét ra khỏi hồ sơ, bằng chứng nào còn đủ để kết luận kiện đã được nhận hoặc đã giao? Ngược lại, nếu chỉ có dòng quét đó, có đang kết luận vượt quá điều mà nó chứng minh hay không?

Không cần dựng kiến trúc phần mềm để làm bài này. Công nghệ chỉ được xét ở tác động nghiệp vụ: gửi lại dữ liệu khi mất mạng, nhận sự kiện không đúng thứ tự, giữ lịch sử và ngăn kết quả hoặc tiền thu bị nhân đôi.

## 2. Bộ hồ sơ đầu vào

### 2.1. Đối tượng và các bên

Đơn `DH-017` của cửa hàng `CH-S` gồm hai kiện, cùng được quản lý bằng vận đơn `VD-017` trong dịch vụ giả định này. Bài theo dõi chi tiết **kiện `K-017-A`**. Kiện đồng hành `K-017-B` chỉ được dùng để kiểm tra việc tổng hợp lên vận đơn và đơn hàng.

| Đối tượng | Mã hoặc giá trị | Ý nghĩa trong bài |
|---|---|---|
| Đơn hàng | `DH-017` | Yêu cầu thương mại chứa hai phần hàng |
| Vận đơn | `VD-017` | Hồ sơ dịch vụ vận chuyển liên kết hai kiện |
| Kiện trọng tâm | `K-017-A` | Một kiện niêm phong, chứa phần hàng có COD 360.000 đồng |
| Kiện đồng hành | `K-017-B` | Một kiện khác, COD 240.000 đồng; chưa giao ở thời điểm chốt |
| Lần giao thứ nhất của A | `LG-A-01` | Thực hiện ngày D+1, không thành công do người nhận vắng |
| Lần giao thứ hai của A | `LG-A-02` | Thực hiện ngày D+2, giao thành công |
| Khoản thu cho A | `THU-A-02` | Một khoản thực thu 360.000 đồng gắn lần giao thứ hai |
| Người nhận | `NN-R` | Người được chỉ định nhận kiện trong ví dụ |
| Nhà vận chuyển | `VC-X` | Đầu mối dịch vụ và vận hành các cơ sở trong mạng |
| Nhà thầu tuyến trục | `NT-T` | Thực hiện chặng từ trung tâm xuất đến trung tâm đích |

Các bên đã thống nhất cho phép giao riêng từng kiện và thu theo phân bổ do chủ hàng phê duyệt: A là 360.000 đồng, B là 240.000 đồng. Tổng COD dự kiến của vận đơn là **600.000 đồng**. Phí vận chuyển do người gửi thanh toán riêng, không nằm trong hai khoản COD này. Không được tự chia lại tiền tại điểm giao để làm khớp số đã nộp.

Một vận đơn chứa nhiều kiện là cấu hình của tình huống, không phải quy tắc áp dụng cho mọi mạng. Điểm cần giữ là quan hệ được xác định rõ và kết quả giao được ghi đúng phạm vi kiện.

### 2.2. Mạng vận hành

| Điểm hoặc vai trò | Mã | Công việc liên quan đến kiện A |
|---|---|---|
| Kho của chủ hàng | `WH-S` | Đóng gói, xác nhận kiện sẵn sàng và bàn giao lấy hàng |
| Nhân viên lấy hàng | `NV-L` | Tiếp nhận kiện tại người gửi rồi bàn giao về điểm nhận |
| Bưu cục nhận gửi | `BC-N` | Chấp nhận kiện vào mạng và xuất đến trung tâm xuất |
| Trung tâm chia chọn xuất | `HUB-X` | Nhận kiện, phân hướng, lập chuyến trục |
| Nhà thầu tuyến trục | `NT-T` | Nhận giữ kiện trong chặng tuyến trục |
| Trung tâm đích | `HUB-D` | Nhận từ tuyến trục, phân về bưu cục phát |
| Bưu cục phát | `BC-P` | Nhận kiện, cấp phát giao, nhận lại sau lần giao thất bại |
| Nhân viên giao | `NV-G` | Nhận kiện để thực hiện từng lần giao và thu COD |
| Người nhận | `NN-R` | Chấp nhận kiện A và trả tiền theo điều kiện dịch vụ |
| Bộ phận thu quỹ | `QUY-P` | Xác nhận tiền thực nhận từ nhân viên giao |

Sơ đồ dưới đây mô tả các điểm bàn giao của kiện A, không phải danh sách trạng thái bắt buộc của mọi hệ thống:

```mermaid
flowchart LR
    A["WH-S: chủ hàng đóng kiện"] --> B["NV-L: nhận lấy hàng"]
    B --> C["BC-N: nhận vào mạng"]
    C --> D["HUB-X: nhận và chia chọn"]
    D --> E["NT-T: nhận chặng trục"]
    E --> F["HUB-D: nhận và phân hướng đích"]
    F --> G["BC-P: nhận để tổ chức phát"]
    G --> H["NV-G: thực hiện LG-A-01"]
    H --> I["Người nhận vắng: chưa giao"]
    I --> G
    G --> J["NV-G: thực hiện LG-A-02"]
    J --> K["NN-R: nhận kiện và trả COD"]
    K --> L["QUY-P: nhận nộp, xử lý chênh lệch"]
```

Sau lần giao thất bại, kiện thực sự được bàn giao lại cho `BC-P` trước khi cấp phát lần hai. Không vẽ vòng quay về bưu cục chỉ để sơ đồ đẹp nếu hồ sơ thực tế chưa có bằng chứng nhận lại.

### 2.3. Quy tắc xác nhận của tình huống

- Chuyển nhận giữ được chấp nhận khi có xác nhận bên nhận cho **đúng mã kiện**, kèm tình trạng và phạm vi tiếp nhận. Lệnh phân công, bảng kê dự kiến hoặc một lần đọc mã đơn độc chưa đủ.
- Bảng kê có thể chứa nhiều kiện nhưng việc tiếp nhận phải chỉ rõ kiện nào được chấp nhận, kiện nào thiếu hoặc bị từ chối. Không lấy số dòng dự kiến làm số kiện thực nhận.
- Kết quả giao thành công cần đúng kiện, đúng lần giao và POD được chấp nhận theo dịch vụ. Trong bài, POD gồm định danh lần giao, mã kiện, người nhận, thời điểm và xác nhận nhận kiện.
- Một lần giao thất bại không tự tạo khoản thu và không được đổi tên thành lần giao thành công sau này. Lần giao thứ hai có mã riêng.
- Sự kiện gửi lại với cùng định danh và cùng nội dung không tạo thêm hiệu lực nghiệp vụ. Nội dung khác nhưng dùng lại cùng mã là xung đột phải xác minh, không được coi là bản gửi lại bình thường.
- Thời điểm máy chủ nhận dữ liệu không thay thế thời điểm phát sinh. Tuy nhiên, chỉ sắp xếp theo giờ do thiết bị khai báo cũng chưa đủ; phải kiểm tra quan hệ bàn giao, đúng lần giao và chứng từ liên kết.
- Tiền khách đã trả, tiền nhân viên đã nộp và tiền đã chuyển cho chủ hàng là các mốc khác nhau. Hồ sơ này chỉ chứng minh đến mốc thu/nộp quỹ, không có dữ liệu chuyển tiền cho chủ hàng.

## 3. Nhật ký kiện A qua toàn mạng

### 3.1. Cách đọc dữ liệu

D, D+1 và D+2 là ba ngày liên tiếp giả định, dùng cùng múi giờ. Cột “Phát sinh” ghi thời điểm sự việc được ghi nhận tại nơi làm việc; cột “Máy chủ nhận” ghi thời điểm dữ liệu đến hệ thống. Khi hai thời điểm khác nhau, không được bỏ cột nào.

Các dòng mang mã `EV-A-*` là sự kiện. `BG-*` là bằng chứng bàn giao; `POD-*` là bằng chứng giao người nhận. Chúng không phải các tên khác nhau của vận đơn. Cùng một sự kiện có thể tham chiếu một chứng từ mà không trở thành chính chứng từ đó.

### 3.2. Dữ liệu sự kiện

| Mã sự kiện | Phát sinh | Máy chủ nhận | Diễn biến | Căn cứ và phạm vi xác nhận |
|---|---|---|---|---|
| `EV-A-01` | D 08:00 | D 08:00 | WH-S tạo nhãn và khai báo A sẵn sàng | Nhãn liên kết A với VD-017; chưa chứng minh VC-X đã nhận |
| `EV-A-02` | D 09:00 | D 09:01 | NV-L nhận A tại WH-S | BG-01: bên giao/nhận xác nhận A nguyên niêm phong |
| `EV-A-03` | D 10:00 | D 10:01 | BC-N nhận A từ NV-L | BG-02: BC-N chấp nhận đúng A, không ghi chênh lệch |
| `EV-A-04` | D 11:00 | D 11:00 | BC-N lập kế hoạch xuất A đến HUB-X | Danh sách dự kiến CX-01; chưa phải xác nhận bên nhận |
| `EV-A-05` | D 12:30 | D 12:31 | HUB-X nhận A theo chuyến gom nội bộ | BG-03: HUB-X chấp nhận A; tuyến gom là bên giữ trong chặng đã được hồ sơ bàn giao xác nhận |
| `EV-A-06` | D 13:00 | D 13:00 | HUB-X phân A về hướng HUB-D | Kết quả chia chọn; A vẫn do HUB-X giữ |
| `EV-A-07` | D 15:00 | D 15:02 | NT-T nhận A cho chặng trục | BG-04: NT-T xác nhận A và tình trạng khi nhận |
| `EV-A-08` | D+1 05:30 | D+1 05:32 | HUB-D nhận A từ NT-T | BG-05: HUB-D chấp nhận A; kết thúc nhận giữ chặng trục |
| `EV-A-09` | D+1 07:30 | D+1 07:31 | BC-P nhận A sau chặng chuyển nội bộ đích | BG-06: BC-P xác nhận A; chứng từ chặng nội bộ liên kết ở hồ sơ này |
| `EV-A-10` | D+1 09:00 | D+1 09:01 | NV-G nhận A để giao trong LG-A-01 | BG-07: cấp phát và xác nhận nhận kiện theo lần giao thứ nhất |
| `EV-A-11` | D+1 10:00 | D+1 10:02 | NN-R vắng mặt, LG-A-01 không thành công | Kết quả thất bại có lý do; NV-G còn giữ A; chưa có tiền thu |
| `EV-A-12` | D+1 17:00 | D+1 17:02 | BC-P nhận lại A từ NV-G | BG-08: xác nhận nhận lại A nguyên niêm phong, chờ giao lại |
| `EV-A-13` | D+2 09:00 | D+2 16:10 | NV-G nhận A cho LG-A-02 khi thiết bị mất mạng | BG-09: xác nhận nhận A, liên kết lần giao thứ hai; đồng bộ muộn |
| `EV-A-14` | D+2 10:00 | D+2 16:00 | NN-R nhận A trong LG-A-02 | POD-A-02 hợp lệ và liên kết BG-09; hệ thống có thể đối chiếu bản bằng chứng cấp phát được đính kèm hồ sơ |
| `EV-A-15` | D+2 10:01 | D+2 16:01 | NV-G ghi khoản thu THU-A-02, 360.000 đồng | Biên nhận THU-A-02 gắn A, LG-A-02 và người thu; chỉ một khoản |
| Gửi lại `EV-A-14` | D+2 10:00 | D+2 16:05 | Thiết bị gửi lại bản giao thành công | Cùng mã và nội dung như EV-A-14, không có giao mới |
| Gửi lại `EV-A-15` | D+2 10:01 | D+2 16:06 | Thiết bị gửi lại khoản thu | Cùng mã và nội dung như EV-A-15, không có khoản thu mới |
| `EV-A-16` | D+2 17:00 | D+2 17:00 | QUY-P nhận 350.000 đồng của phần nộp gắn THU-A-02 | Phiếu quỹ NOP-A-01 xác nhận thực nhận 350.000; thiếu 10.000 so với thực thu |
| `EV-A-17` | D+2 18:00 | D+2 18:01 | QUY-P nhận bổ sung 10.000 đồng | NOP-A-02 liên kết THU-A-02 và hồ sơ chênh lệch; không sửa phiếu 350.000 cũ |

Nhật ký là bản rút gọn để thực hành, không giả vờ rằng mọi chặng đã có đủ dữ liệu chỉ nhờ một dòng tổng hợp. Với hai chặng chuyển nội bộ D 11:00–12:30 và D+1 05:30–07:30, hồ sơ tình huống giả định có bằng chứng giao/nhận chặng liên kết BG-03 và BG-06. Khi làm với dữ liệu thật, cần mở đúng chứng từ và ghi riêng người giữ trong chặng; không tự điền khoảng trống bằng tên kho xuất hoặc kho đích.

Ở D+2 16:00, nếu chỉ nhận được thông điệp POD nhưng chưa truy cập được bằng chứng cấp phát liên kết, kết quả phải chờ xác minh theo quy tắc dịch vụ. Trong bộ hồ sơ bài này, POD đã liên kết bản BG-09 được xác thực nên có căn cứ chấp nhận; sự kiện cấp phát riêng đến 16:10 vẫn phải được lưu đúng lịch sử, không được dùng để hạ kiện về “đang giao”.

## 4. Quy trình tự phân tích trước khi xem kết quả

### 4.1. Bước một: khóa phạm vi và thời điểm chốt

Ghi rõ: “Tái dựng hành trình **K-017-A**, chốt lúc **D+2 17:05**, theo dữ liệu máy chủ đã nhận đến mốc này”. Không chọn “VD-017” rồi âm thầm coi mọi dòng là của A; cũng không dùng khoản nộp bổ sung lúc 18:00 để giải thích tình trạng tiền ở 17:05.

Tại cùng thời điểm, kiện B vẫn đang được `BC-P` giữ chờ giao, chưa có POD và chưa có khoản thực thu. Đây là dữ kiện tổng hợp được cung cấp để đối chiếu vận đơn; không cần bịa một hành trình riêng cho B.

Nếu cần báo cáo hồi cứu sau 18:01, phải đổi thời điểm chốt và cho biết đang dùng hồ sơ đã bổ sung. “Tình trạng lúc 17:05” và “tình trạng cập nhật cuối ngày” là hai câu hỏi khác nhau.

### 4.2. Bước hai: làm bảng định danh liên kết

Đặt bốn thực thể chính cạnh nhau trước khi tính trạng thái:

```text
DH-017
  VD-017
    K-017-A
      LG-A-01 -> thất bại, không thu
      LG-A-02 -> POD-A-02, THU-A-02 = 360.000
    K-017-B
      chưa có POD, chưa có khoản thu

THU-A-02
  NOP-A-01 = 350.000
  NOP-A-02 = 10.000, chỉ có hiệu lực tại mốc sau 18:01
```

Không dùng `EV-A-14` làm mã lần giao. Khi bản tin này bị gửi lại, lần giao vẫn là `LG-A-02`. Nếu dùng số lần nhận bản tin để đếm lần giao, sẽ ghi sai thành ba lần giao dù thực tế chỉ có hai.

### 4.3. Bước ba: phân loại sự kiện theo điều nó chứng minh

| Nhóm dữ kiện | Ví dụ | Có thể kết luận | Chưa được kết luận |
|---|---|---|---|
| Kế hoạch/khai báo | EV-A-01, EV-A-04 | Kiện được khai báo hoặc dự kiến đi chuyến | Bên nhận đã giữ kiện |
| Xác nhận tiếp nhận | EV-A-02, 03, 05, 07, 08, 09, 10, 12, 13 | Bên nhận được xác nhận giữ đúng phạm vi hàng | Người nhận cuối đã nhận kiện |
| Xử lý bên trong cơ sở | EV-A-06 | Hướng chia chọn đã được ghi nhận | Kiện đã rời cơ sở hoặc đối tác đã nhận |
| Kết quả lần giao | EV-A-11, EV-A-14 | Thất bại hoặc thành công của lần giao xác định | Toàn bộ vận đơn đã giao đủ |
| Tiền thu | EV-A-15 | Một khoản thực thu 360.000 đồng | Quỹ đã nhận tiền hoặc chủ hàng đã được chuyển tiền |
| Tiền nộp | EV-A-16, EV-A-17 | Quỹ xác nhận số tiền thực nhận ở từng lần nộp | Đã chuyển trả cho chủ hàng |
| Bản gửi lại | EV-A-14, 15 được nhận lần hai | Có thêm lượt truyền dữ liệu | Có thêm giao hàng hoặc tiền thu |

### 4.4. Bước bốn: xử lý trùng và thứ tự đến

Giữ bản ghi truyền nhận để tra soát nhưng chỉ áp dụng một hiệu lực cho `EV-A-14` và một hiệu lực cho `EV-A-15`. Bản gửi lại không được làm tăng số POD, số lần giao thành công hoặc tổng tiền thực thu.

Khi `EV-A-13` đến lúc 16:10, nó mô tả việc nhận cấp phát lúc 09:00 của cùng lần `LG-A-02`. Đối chiếu với BG-09 và POD-A-02, đây là sự kiện đi trước về nghiệp vụ, không phải một lệnh cấp phát mới sau khi giao. Bổ sung lịch sử thiếu, giữ kết quả đã giao có căn cứ. Nếu dữ liệu đến muộn lại ghi một mã kiện khác hoặc người giữ khác, phải mở xung đột để xác minh; không ép vào chuỗi chỉ vì giờ trông hợp lý.

### 4.5. Bước năm: tính trạng thái hàng và tiền riêng

Ở mốc 17:05:

- Hàng A đã giao trong `LG-A-02`, bằng chứng POD-A-02 hợp lệ.
- Lần `LG-A-01` vẫn giữ kết quả thất bại. Không xóa lịch sử để màn hình chỉ còn lần thành công.
- Thực thu cho A là 360.000 đồng. Hai lượt nhận EV-A-15 không biến thành 720.000 đồng.
- Quỹ mới xác nhận 350.000 đồng. Chênh lệch nộp là **360.000 − 350.000 = 10.000 đồng**.
- COD 240.000 đồng của B chưa thu không phải tiền thiếu nộp của nhân viên giao A.

Kết quả vận đơn là **giao một phần theo kiện**: A đã giao, B chưa giao. Không thể đóng `VD-017` hoặc `DH-017` chỉ vì hành trình trọng tâm của A đã hoàn tất giao nhận.

## 5. Sản phẩm mẫu: phiếu truy vết và hồ sơ ngoại lệ đầu-cuối

### 5.1. Bảng chuyển nhận giữ rút gọn

| Sau điểm xác nhận | Bên được xác nhận giữ A | Bằng chứng chính | Điều cần lưu ý |
|---|---|---|---|
| Lấy tại WH-S | NV-L thuộc VC-X | BG-01 | Nhãn tạo trước đó chưa chuyển nhận giữ |
| Nhập BC-N | BC-N | BG-02 | Phải đúng A, không chỉ khớp vận đơn |
| Chặng gom và nhập HUB-X | Tuyến gom trong chặng, sau đó HUB-X | Bộ chứng từ chặng và BG-03 | Không để khoảng di chuyển tự biến thành thời gian lưu tại kho |
| Nhận tuyến trục | NT-T | BG-04 | Giao nhà thầu chặng không tự kết thúc cam kết dịch vụ của VC-X |
| Nhập HUB-D | HUB-D | BG-05 | Kiểm tra chấp nhận thực tế, không chỉ danh sách chuyến |
| Chặng nội bộ và nhập BC-P | Bên giữ chặng, sau đó BC-P | Bộ chứng từ chặng và BG-06 | Phân biệt chuyến dự kiến và nhận thực tế |
| Giao lần một | NV-G | BG-07 | LG-A-01 mở; chưa có bằng chứng giao người nhận |
| Trả về bưu cục sau thất bại | BC-P | BG-08 | Không coi “báo giao thất bại” là “kho đã nhận lại” |
| Cấp phát lần hai | NV-G | BG-09 | Lần mới LG-A-02; không sửa lại LG-A-01 |
| Người nhận chấp nhận | NN-R | POD-A-02 | Kết thúc giao A; luồng tiền còn theo dõi riêng |

Đây là **nhận giữ được xác nhận theo quy tắc vận hành của bài**, không phải bảng kết luận quyền sở hữu hoặc trách nhiệm bồi thường pháp lý. Nếu cần xác định ai gây hỏng/mất, phải có hồ sơ tình trạng và căn cứ liên quan, không chỉ nhìn vào người giữ cuối cùng.

### 5.2. Phiếu trạng thái tại D+2 17:05

| Phạm vi | Kết quả được chấp nhận | Căn cứ | Việc còn mở |
|---|---|---|---|
| Kiện A | Đã giao người nhận trong LG-A-02 | POD-A-02, liên kết BG-09 | Chênh lệch tiền nộp chưa giải quyết |
| LG-A-01 | Giao không thành công | EV-A-11 | Không tự tạo khoản thu hoặc xóa lần giao |
| LG-A-02 | Giao thành công | EV-A-14 hợp lệ, bản gửi lại không tăng hiệu lực | Không mở lại do EV-A-13 đến muộn |
| COD của A | Thu 360.000; quỹ nhận 350.000 | THU-A-02 và NOP-A-01 | Theo dõi thiếu nộp 10.000 với NV-G; chưa suy nguyên nhân |
| Kiện B | Chờ giao tại BC-P | Dữ kiện trạng thái B đã cho | COD 240.000 chưa thu, không đưa vào thiếu nộp của A |
| VD-017 | Giao một phần, không đóng giao đủ | Trạng thái hai kiện | Tiếp tục giao hoặc xử lý ngoại lệ của B |
| DH-017 | Chưa hoàn tất toàn phần hàng | Quan hệ đơn–kiện | Các kết quả thương mại tiếp theo theo dịch vụ |
| Chuyển tiền cho CH-S | Chưa xác định | Không có dữ liệu chuyển trả | Không báo “chủ hàng đã nhận đủ tiền” |

Khi bổ sung hồ sơ nhận quỹ lúc 18:01, cập nhật riêng tiền nộp của A thành **350.000 + 10.000 = 360.000 đồng**, chênh lệch của khoản thu này bằng 0. Giữ cả hai phiếu nộp và lịch sử ngoại lệ. B vẫn chưa giao nếu không có dữ kiện mới; việc tiền A đã nộp đủ không kéo vận đơn sang giao đủ.

### 5.3. Hồ sơ ngoại lệ cần tồn tại

| Mã hồ sơ minh họa | Vấn đề | Bên xử lý | Điều kiện kết thúc |
|---|---|---|---|
| XL-A-01 | LG-A-01 thất bại do người nhận vắng | Điều phối BC-P | Có quyết định giao lại và lần giao mới; kết quả lần cũ giữ nguyên |
| XL-A-02 | Thiết bị mất mạng, dữ liệu giao/thu gửi lại | Vận hành BC-P và đầu mối dữ liệu | Đối chiếu BG-09/POD/khoản thu, không nhân đôi hiệu lực, không mất lịch sử |
| XL-A-03 | Thiếu nộp 10.000 tại 17:05 | NV-G giải trình/nộp bổ sung; QUY-P xác nhận thực nhận | Có phiếu bổ sung hợp lệ hoặc quyết định xử lý được duyệt; không sửa tiền thực thu để ép cân |

Không gộp ba hồ sơ thành một trạng thái “lỗi”. Một hồ sơ có thể đã đóng trong khi hồ sơ khác vẫn mở. Cũng không coi tiền chênh lệch là phí, tiền tip hoặc gian lận khi chưa có căn cứ.

### 5.4. Vì sao chọn bốn cách tổ chức này?

- **Theo dõi từng đối tượng thay vì một nhãn tổng:** giúp giao một phần không che khuất kiện còn lại, và lần giao thất bại không bị ghi đè bởi thành công sau đó.
- **Dùng bằng chứng đúng phạm vi thay vì lấy lượt quét làm kết luận:** giúp phân biệt dự kiến xuất, nhận vào cơ sở, cấp phát giao và nhận cuối.
- **Chốt theo cả phạm vi và thời điểm:** giúp không đưa khoản nộp tương lai vào báo cáo quá khứ, không trộn COD chưa thu với tiền đã thu nhưng chưa nộp.
- **Giữ lịch sử thay vì sửa để nhìn khớp:** quét gửi lại được nhận diện, sự kiện đến muộn được đối chiếu, bổ sung tiền có phiếu mới. Đây là cơ sở giải thích và truy vết sau này.

## 6. Quy tắc nghiệm thu có thể kiểm chứng

Các tiêu chí sau dùng để đối chiếu sản phẩm phân tích, không thay cho kiểm thử một hệ thống thật:

| Mã | Dữ kiện trước | Khi xảy ra | Kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | A chỉ mới có nhãn, chưa có BG-01 | Tra trạng thái nhận giữ | Không khẳng định VC-X đã nhận hàng vật lý |
| AC-02 | BC-N đã lập CX-01 dự kiến | Chưa có bằng chứng bên nhận chặng | Không tự báo HUB-X đã nhận A |
| AC-03 | LG-A-01 không thành công | BC-P tiếp nhận lại và duyệt giao lần hai | Giữ LG-A-01 thất bại; mở LG-A-02 riêng, có căn cứ cấp phát |
| AC-04 | EV-A-14 đã tạo kết quả giao | Nhận lại cùng mã và nội dung | Chỉ một POD hiệu lực cho kết quả này; không thêm lần giao |
| AC-05 | THU-A-02 đã ghi 360.000 | Nhận lại EV-A-15 | Tổng thực thu vẫn 360.000, không phải 720.000 |
| AC-06 | POD-A-02 hợp lệ đã được chấp nhận | EV-A-13 đến 16:10, xảy ra trước POD và khớp BG-09 | Bổ sung lịch sử; không hạ A về đang giao |
| AC-07 | Quỹ nhận 350.000, khoản thu là 360.000 | Chốt D+2 17:05 | Hiển thị chênh lệch 10.000, không xóa POD hoặc giảm số thu |
| AC-08 | B chưa giao, COD chưa thu 240.000 | Tổng hợp VD-017 | Vận đơn giao một phần; 240.000 chưa thu không cộng vào thiếu nộp của A |
| AC-09 | Khoản nộp bổ sung 10.000 có chứng từ | Chốt sau 18:01 | Tiền nộp A khớp 360.000, giữ hai phiếu và dấu vết xử lý |

## 7. Các nhánh biên cần phân tích mà không phá vỡ hành trình

### 7.1. Chỉ có bản quét “đến HUB-D” nhưng không có xác nhận tiếp nhận

Không tự điền BG-05 hoặc kết luận kiện đã bàn giao đầy đủ. Ghi rõ đã có quan sát về A tại địa điểm nhưng chưa đủ căn cứ chuyển nhận giữ theo quy tắc của bài. Yêu cầu đối chiếu bảng kê, xác nhận bên nhận và tình trạng kiện; chỉ định đầu mối tuyến trục/HUB-D xử lý.

Trong báo cáo, “đang chờ xác minh bàn giao” là kết luận tốt hơn một vị trí chắc chắn được bịa từ lỗ hổng. Nếu sau đó có biên bản hợp lệ, bổ sung căn cứ và thời điểm hiệu lực, không âm thầm xóa dấu vết đã từng thiếu hồ sơ.

### 7.2. Hai bản tin dùng cùng mã sự kiện nhưng số tiền khác

Ví dụ bản thứ nhất của EV-A-15 ghi 360.000, bản sau cùng mã ghi 350.000. Đây không còn là bản gửi lại nguyên nội dung. Giữ dấu vết hai bản, khóa việc tạo khoản thu thứ hai từ xung đột này và giao người có quyền xác minh biên nhận gốc.

Không tự chọn số nhỏ hơn để khớp tiền quỹ. Cũng không mặc định lấy bản tới sau làm chính xác. Nếu xác minh cần điều chỉnh, phải có dấu vết phê duyệt và liên kết bản điều chỉnh với khoản thu gốc.

### 7.3. Đồng hồ thiết bị khai báo giờ không hợp lý

Nếu EV-A-13 khai báo giờ sau POD hoặc thuộc một ngày khác, không dùng quy tắc “giờ nhỏ đi trước” một cách máy móc. Đối chiếu mã lần giao, nhân viên được cấp phát, BG-09 và POD, xác định có lệch đồng hồ hay sai phạm vi. Khi chưa đủ căn cứ, giữ trạng thái cần xác minh và nêu rõ điều chưa biết; không sửa giờ nguồn chỉ để tạo chuỗi đẹp.

### 7.4. Người nhận từ chối ở lần giao thứ hai

Đây là **biến thể độc lập thay cho kết quả thành công**, không phải sự việc cộng dồn sau POD-A-02 trong hành trình chính. Giả sử không có POD thành công, không có THU-A-02 và chủ hàng chấp thuận hoàn A, khi đó phải theo dõi: kết quả thất bại của LG-A-02 → quyết định hoàn → bàn giao vào luồng hoàn → vận chuyển hoàn → chủ hàng xác nhận nhận hoàn.

Lệnh hoàn không đồng nghĩa kiện đã về người gửi. Chỉ đóng nhận giữ của bên hoàn khi có bằng chứng tiếp nhận đúng kiện theo điều kiện dịch vụ. Không cộng khoản COD 360.000 của hành trình giao thành công vào biến thể chưa thu này.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Điều bị che khuất | Cách sửa |
|---|---|---|
| Lần theo VD-017 nhưng gọi mọi dòng là hành trình A | Không biết một sự kiện xác nhận A, B hay cả hai | Ghi đối tượng tác động và phạm vi chứng từ ở từng dòng |
| Tự nối mọi khoảng trống bằng “đang ở kho trước” | Không nhận diện được bên giữ trong chặng chuyển | Đòi bằng chứng chặng; nếu chưa có, đánh dấu khoảng chưa xác minh |
| Lấy bản nhận sau cùng làm trạng thái mới nhất | Sự kiện cấp phát đến muộn làm kiện đã giao quay lại đang giao | Kiểm tra lần giao, quan hệ trước/sau và bằng chứng liên kết |
| Coi thất bại là đã nhận lại kho | Hàng còn ở nhân viên nhưng hệ thống nói kho giữ | Tách kết quả lần giao khỏi giao dịch bàn giao nhận lại |
| Gộp tiền chưa thu của B vào thiếu nộp A | Sai đầu mối giải trình và sai số tiền thiếu | Tính chênh lệch theo khoản thu và phạm vi bảng kê đã xác nhận |
| Sửa phiếu nộp cũ thành tổng mới | Mất căn cứ thời điểm phát sinh thiếu và cách xử lý | Giữ phiếu gốc, thêm chứng từ bổ sung và liên kết ngoại lệ |

## Bài thực hành

Tự làm từng bài với dữ kiện riêng bên dưới, rồi mới mở đáp án. Các bài là nhiệm vụ độc lập; không cộng số tiền giữa các ca. Bài 1–2 dùng lại hồ sơ DH-017 nhưng trả lời hai câu hỏi khác nhau, không yêu cầu viết lại toàn bộ ví dụ.

1. **Chốt giữa hành trình.** Dùng đúng nhật ký chính, chốt tại **D+1 10:05** theo dữ liệu máy chủ đã nhận đến mốc đó. Lập bảng bốn dòng: bên đang giữ A, kết quả lần giao đang xét, trạng thái tiền và bước tiếp theo. Mỗi dòng phải có căn cứ hoặc điều kiện còn thiếu; không dùng BG-08 của 17:00 để kết luận cho 10:05.

2. **Phát hiện tổng hợp sai.** Bảng điều hành chốt **D+2 17:05** ghi: “VD-017 giao thành công; đã thu 720.000; thiếu nộp 370.000”. Lập bảng ba dòng gồm nhận định sai, kết quả sửa và dữ kiện đã bị đếm hoặc suy sai. Nêu riêng cách xử lý COD 240.000 đồng của B.

3. **Thiết kế phiếu truy vết cho ca khác.** Đơn `DH-028` chỉ có kiện `K-028`, vận đơn `VD-028`, COD 450.000 đồng; phí tách riêng. Mạng đi qua kho gửi, điểm nhận, một trung tâm chia chọn và bưu cục phát. Theo hồ sơ khai báo, `LG-028-01` thất bại, `LG-028-02` thành công; khoản `THU-028` là 450.000 đồng, có một bản gửi lại nguyên nội dung. Quỹ xác nhận 430.000 đồng, chưa có chứng từ bổ sung. Đề chưa cung cấp chứng từ bàn giao và POD để người học kiểm tra trực tiếp. Tạo phiếu gồm quan hệ định danh, chứng từ cần thu thập tại các điểm bàn giao, hai kết quả lần giao, số tiền và việc còn mở. Viết một tiêu chí nghiệm thu cho bản gửi lại; ghi rõ kết luận nào mới dựa trên khai báo, chưa được xác minh bằng chứng từ. Không tự bịa thời điểm hoặc người ký.

4. **Thiết kế nghiệm thu cho bản tin xung đột và mốc chốt.** Ca độc lập `DH-039` chỉ có kiện `K-039`, vận đơn `VD-039` và lần giao `LG-039-01`. Phí tách khỏi COD. Trong cùng ngày giả định, người nhận đã nhận kiện lúc 12:00, POD hợp lệ; biên nhận thu gốc `THU-039` ghi **250.000 đồng**, đã được đối chiếu bản gốc và chấp nhận lúc 13:00. Lúc 14:00 máy chủ nhận hai bản: một bản gửi lại nguyên nội dung của sự kiện thu và một bản dùng **cùng mã sự kiện** nhưng ghi **240.000 đồng**, không kèm bằng chứng điều chỉnh. Quỹ xác nhận nộp 240.000 đồng lúc 14:30. Phiếu nộp bổ sung 10.000 đồng phát sinh 16:00, máy chủ nhận 16:02. Chốt báo cáo tại **15:00**, theo quy tắc của bài: giữ khoản đã có bằng chứng, không áp thay đổi xung đột chưa được duyệt. Hãy lập phiếu trạng thái hàng/thu/nộp/chênh lệch tại 15:00, chỉ định đầu mối xác minh và viết ít nhất **sáu tiêu chí nghiệm thu** bao phủ bản trùng, bản xung đột, mốc chốt, bổ sung tiền, lịch sử và điều kiện đóng ngoại lệ. Phân biệt hồ sơ lệch tiền với hồ sơ xung đột bản tin.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Chốt D+1 10:05:**

   | Hạng mục | Kết luận có căn cứ | Lý do hoặc bước còn thiếu |
   |---|---|---|
   | Bên giữ A | NV-G | BG-07 đã xác nhận cấp phát; chưa có bàn giao nhận lại |
   | Lần giao | LG-A-01 không thành công do người nhận vắng | EV-A-11 đã tới máy chủ lúc 10:02; thất bại không chứng minh BC-P nhận lại |
   | Tiền | Chưa có khoản thu từ lần giao này | Không có giao thành công và không có biên nhận thu trong phạm vi đang xét |
   | Bước tiếp theo | Xin quyết định xử lý, rồi nhận lại/cấp phát theo phương án được duyệt | Nếu đưa về bưu cục phải có xác nhận nhận lại; BG-08 lúc 17:00 chưa thuộc mốc chốt |

   Không dùng kết quả của LG-A-02 ở ngày sau. Phiếu phản ánh điều biết được tại 10:05, không phải hành trình đã biết đầy đủ khi xem lại.

2. **Sửa bảng tổng hợp:**

   | Nhận định sai | Kết quả sửa | Vì sao |
   |---|---|---|
   | VD-017 giao thành công toàn bộ | Giao một phần: A đã giao, B chưa giao | POD của A không chứng minh B đã được nhận |
   | Đã thu 720.000 đồng | Thực thu A là 360.000 đồng | EV-A-15 gửi lại là cùng khoản thu, không phải thu lần hai |
   | Thiếu nộp 370.000 đồng | Chênh lệch A là 360.000 − 350.000 = 10.000 đồng | Phải dùng khoản thu duy nhất và phiếu quỹ thuộc cùng phạm vi |

   COD 240.000 đồng của B là tiền **chưa thu**. Không gán khoản này thành thiếu nộp của NV-G; cũng không lấy phiếu nộp 10.000 đồng sau 18:01 để đóng chênh lệch tại 17:05.

3. **Phiếu DH-028 tối thiểu:**

   | Thành phần | Nội dung cần có |
   |---|---|
   | Liên kết | DH-028 → VD-028 → K-028; hai lần LG-028-01/02; THU-028 liên kết K-028 và lần hai |
   | Bàn giao | Danh sách bằng chứng giao/nhận ở kho gửi, điểm nhận, trung tâm và bưu cục; đúng kiện, bên giao/nhận, tình trạng, thời điểm và phạm vi chấp nhận |
   | Lần giao | Giữ lần một thất bại, lần hai thành công **theo khai báo**; cần POD của lần hai và bằng chứng cấp phát để xác minh |
   | Tiền | Theo dữ kiện đề: thực thu 450.000, quỹ nhận 430.000, chênh lệch 20.000 đồng; chưa có khoản bổ sung |
   | Việc mở | Thu thập/kiểm tra POD và chứng từ chặng; đối chiếu biên nhận thu; giao đầu mối thu quỹ và người nộp giải trình khoản 20.000 đồng |

   Tiêu chí mẫu: **Given** khoản THU-028 đã được ghi một lần 450.000 đồng, **When** cùng mã sự kiện và nội dung được gửi lại, **Then** tổng thực thu vẫn 450.000 đồng, không tạo lần giao thứ ba và vẫn lưu dấu vết lần truyền lại. Khi thiếu chứng từ, không đổi chữ “theo khai báo” thành “đã xác minh” chỉ vì các con số khớp nhau. Việc hàng được khai báo đã giao không đóng hồ sơ tiền.

4. **Phiếu DH-039 tại 15:00:** K-039 đã giao theo POD hợp lệ; chỉ có LG-039-01. Khoản thu có hiệu lực vẫn là 250.000 đồng theo biên nhận gốc đã được đối chiếu; quỹ nhận 240.000 đồng; chênh lệch nộp đang mở là **10.000 đồng**. Bản 240.000 đồng cùng mã sự kiện là xung đột chưa được duyệt, không phải khoản thu mới hay căn cứ tự giảm số thu. Phiếu bổ sung 16:00/16:02 nằm ngoài mốc chốt. Đầu mối vận hành/thiết bị đối chiếu bản tin và biên nhận với người thu; bộ phận thu quỹ và người nộp đối chiếu tiền thực bàn giao. Không kết luận gian lận hoặc lỗi cá nhân từ chênh lệch này.

   | Tiêu chí | Kết quả quan sát được |
   |---|---|
   | Bản thu gửi lại nguyên nội dung | Chỉ một khoản 250.000 đồng có hiệu lực; không thêm lần giao hoặc POD |
   | Cùng mã nhưng số tiền khác | Lưu hai nội dung, mở hồ sơ xung đột, không ghi đè khoản đã có căn cứ; mọi điều chỉnh phải có quyết định liên kết |
   | Báo cáo chốt 15:00 | Quỹ nhận 240.000, chênh lệch 10.000; không đưa phiếu sau 16:00 vào kết quả này |
   | Chốt mới sau 16:02 khi phiếu bổ sung đã được chấp nhận | Tiền nộp đạt 250.000, chênh lệch bằng 0; giữ hai phiếu 240.000 và 10.000 đồng |
   | Bảo toàn lịch sử | Báo cáo tại 15:00 vẫn giải thích được bằng dữ liệu thuộc mốc đó; không sửa phiếu cũ thành 250.000 |
   | Đóng hồ sơ đúng điều kiện | Lệch tiền chỉ đóng sau đối chiếu chứng từ nộp hoặc quyết định được duyệt; xung đột bản tin chỉ đóng sau xác minh nội dung và lưu kết luận. Nộp đủ tiền không tự đóng xung đột |

   Hai hồ sơ có thể đóng khác thời điểm. Tách chúng giúp không che mất lỗi dữ liệu sau khi số dư tiền đã khớp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã EV-A-14 không thể thay thế mã LG-A-02 khi đếm số lần giao?
2. Chỉ có nhãn tạo lúc D 08:00 thì đã được kết luận VC-X nhận giữ A chưa? Cần thêm loại căn cứ nào?
3. EV-A-13 tới sau POD có luôn làm A quay lại trạng thái đang giao không? Nêu điều cần đối chiếu trước khi quyết định.
4. Vì sao COD 240.000 đồng chưa thu của B phải tách khỏi khoản thiếu nộp 10.000 đồng của A?
5. Khi nhận phiếu nộp bổ sung sau mốc chốt, nên sửa báo cáo quá khứ hay tạo kết quả chốt mới? Cần bảo toàn thông tin nào?
6. Một bản tin dùng cùng mã nhưng khác số tiền có được xử lý như bản gửi lại nguyên nội dung không? Ai cần tham gia xác minh?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. EV-A-14 định danh một **sự kiện ghi nhận kết quả**, còn LG-A-02 định danh **một lần thực hiện giao**. Nhiều lượt truyền của EV-A-14 vẫn có thể thuộc cùng LG-A-02; đếm lượt truyền sẽ làm tăng số lần giao giả.
2. Chưa. Nhãn chỉ chứng minh định danh/khai báo; cần bằng chứng bên nhận chấp nhận đúng kiện theo quy tắc dịch vụ, như BG-01 với bên giao/nhận và tình trạng kiện. Không suy việc giữ hàng từ việc tạo dữ liệu.
3. Không. Phải đối chiếu đúng kiện, đúng lần giao, thời điểm phát sinh và BG-09/POD liên kết. Nếu đây là sự kiện đi trước đã có căn cứ, bổ sung lịch sử và giữ kết quả giao; nếu mâu thuẫn thì mở xác minh thay vì tự lấy thứ tự máy chủ nhận làm chân lý.
4. B chưa phát sinh khoản thực thu, còn A đã thu 360.000 nhưng mới nộp 350.000. Hai số thuộc hai nghĩa vụ và đầu mối khác nhau; gộp lại sẽ báo sai tiền mà người giao A phải giải trình.
5. Tạo kết quả theo mốc mới hoặc báo cáo hồi cứu ghi rõ căn cứ bổ sung, không âm thầm xóa kết quả đã chốt. Giữ thời điểm phát sinh/tiếp nhận, từng phiếu nộp, phạm vi khoản thu và lịch sử xử lý để giải thích vì sao hai mốc khác nhau.
6. Không. Khác nội dung là xung đột, cần giữ hai bản và chặn ghi nhận thêm hiệu lực chưa được xác minh. Người thu, đầu mối vận hành/dữ liệu và bộ phận quỹ đối chiếu biên nhận gốc, phạm vi khoản thu và quyết định điều chỉnh; bản đến sau không tự có quyền ghi đè.

</details>

## Checklist nghiệm thu

- [ ] Phiếu ghi đúng mã kiện trọng tâm, quan hệ đơn–vận đơn và các lần giao, không lấy mã sự kiện thay mã lần giao.
- [ ] Mỗi bàn giao chỉ ra bên giao, bên nhận, phạm vi kiện, tình trạng và bằng chứng chấp nhận; khoảng thiếu dữ liệu được nêu rõ.
- [ ] Nhãn, kế hoạch xuất và lần đọc mã không tự được dùng làm xác nhận nhận giữ.
- [ ] Kết quả giao thành công có POD đúng kiện/đúng lần giao; lần giao thất bại và nhận lại bưu cục được theo dõi riêng.
- [ ] Bản gửi lại nguyên nội dung không tăng số POD, lần giao hoặc tổng thực thu.
- [ ] Cùng mã nhưng khác nội dung có hồ sơ xung đột, không tự chọn bản tới sau hoặc sửa tiền cho khớp quỹ.
- [ ] Sự kiện đến muộn được đối chiếu bằng quan hệ nghiệp vụ và chứng từ, không làm lùi trạng thái đã có bằng chứng hợp lệ.
- [ ] Thực thu, thực nộp, chưa thu và đã chuyển chủ hàng được tách; mọi chênh lệch ghi đúng phạm vi khoản thu/bảng kê.
- [ ] Mốc chốt ghi rõ dữ liệu đã nhận đến thời điểm nào; phiếu tương lai không được đưa vào kết quả quá khứ.
- [ ] Giao một phần được tổng hợp từ từng kiện; bằng chứng của A không tự đóng việc giao B hoặc toàn đơn.
- [ ] Phiếu bổ sung/điều chỉnh giữ liên kết với chứng từ gốc; hồ sơ ngoại lệ có đầu mối và điều kiện đóng riêng.
- [ ] Kết luận theo khai báo được phân biệt với kết luận đã kiểm tra chứng từ; phần chưa biết không được điền bằng suy đoán.

## Ghi nhớ

Một bản truy vết dùng được không phải bản có nhiều dòng trạng thái nhất, mà là bản phân biệt được **sự kiện, bằng chứng và kết luận**. Với mỗi kết luận, ghi đúng kiện, lần giao, bên liên quan, thời điểm chốt và căn cứ. Với phần chưa đủ bằng chứng, chỉ ra dữ liệu cần thêm và người có thể cung cấp, thay vì tự lấp chỗ trống.

Nguyên tắc tổ chức dữ liệu theo đối tượng, thời điểm, nơi diễn ra và bối cảnh nghiệp vụ có thể đối chiếu với cách GS1 mô tả thông tin sự kiện trong EPCIS. Bảng bài tập là mô hình nghiệp vụ riêng, không tự nhận là một bản triển khai tuân thủ EPCIS. [GS1: What is EPCIS?](https://support.gs1.org/support/solutions/articles/43000755325-what-is-electronic-product-code-information-services-epcis-)

## Tài liệu tham khảo

- [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tra cứu khung dữ liệu sự kiện và phân biệt thời điểm sự việc với thời điểm ghi nhận; không dùng chuẩn này để suy ra quy tắc COD riêng của doanh nghiệp.
- [GS1 EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): đối chiếu các trường mô tả đối tượng, giao dịch nghiệp vụ liên quan và thời điểm ghi nhận khi thiết kế phiếu truy vết.
- [UNECE: White Paper on Integrated Track and Trace for Multimodal Transportation](https://unece.org/trade/publications/white-paper-integrated-track-and-trace-multimodal-transportation-ecetrade466): tài liệu tham khảo về bài toán truy vết xuyên các mắt xích vận tải; không thay thế chứng từ hay điều kiện dịch vụ của tình huống.
