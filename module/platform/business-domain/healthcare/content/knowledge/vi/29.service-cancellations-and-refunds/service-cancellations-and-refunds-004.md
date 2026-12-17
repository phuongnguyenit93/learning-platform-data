# Tính số tiền cần giảm phải thu từ số lượng thực tế bị hủy

> **Trọng tâm:** Lấy số lượng hủy đã được một nguồn hành chính độc lập xác nhận, đối chiếu với số lượng còn hiệu lực trên dòng phí rồi tính chênh lệch theo **ảnh chụp giá và phân bổ bên trả đã lưu**. Không lấy bảng giá hiện tại nhân số lượng hủy. Không coi toàn bộ phần giảm nghĩa vụ là tiền phải hoàn ngay.

## Mục tiêu học tập

1. Phân biệt số lượng ban đầu, số lượng hủy đã ghi nhận và số lượng hủy của yêu cầu mới.
2. Tính phần giảm nghĩa vụ của từng bên trả theo ảnh chụp giá, chiết khấu và quy tắc phân bổ gốc.
3. Tách phần giảm công nợ còn mở khỏi phần phát sinh có lợi cho bên đã nộp tiền.
4. Chứng minh các tổng trước/sau khớp nhau, kể cả hủy nhiều lần và làm tròn tiền.
5. Viết điều kiện chấp nhận cho dữ liệu thiếu, yêu cầu trùng, thay đổi đồng thời và số lượng vượt phần còn hiệu lực.

## 1. Bối cảnh và phạm vi

Bài học nằm trong nghiệp vụ hủy và hoàn tiền của cơ sở y tế, nhưng chỉ sử dụng **bản sao bộ chứng từ hành chính giả lập** làm đơn vị tính. Không sử dụng số lượng thuốc, liều, mẫu bệnh phẩm, thủ thuật hoặc bất kỳ đơn vị chuyên môn nào. Mọi số lượng, giá và khoản thu trong bài là dữ liệu mô phỏng, không phải giao dịch thật hoặc hướng dẫn chẩn đoán, điều trị, pháp lý hay tài chính.

Trong bài này, “số lượng thực tế bị hủy” là số bản sao mà **phiếu hủy hành chính đã phê duyệt** xác nhận. Phiếu được đối chiếu với sổ giao nhận bản sao độc lập trước khi chuyển đến bộ phận tính phí. Bộ phận tính phí không tự xác định số lượng đó từ trạng thái chỉ định, kết quả hoặc mức độ hoàn thành chuyên môn. Nếu đầu vào chưa được xác nhận, hệ thống chưa có căn cứ tính điều chỉnh.

Không trình bày lại kỹ thuật BA nền tảng. Nội dung tập trung vào ranh giới chứng từ, trạng thái và phép tính trong vận hành y tế.

## 2. Chọn đúng đối tượng trước khi tính

Một người bệnh có thể có nhiều hồ sơ liên kết, nhiều lịch hẹn, nhiều lượt khám và nhiều dòng phí. Các đối tượng đó không thể thay thế cho nhau.

| Đối tượng | Vai trò trong bài toán | Không được suy diễn |
|---|---|---|
| Hồ sơ người bệnh | Liên kết định danh giả lập của người sử dụng dịch vụ | Một hồ sơ tương ứng đúng một khoản phải thu |
| Lịch hẹn | Ghi nhận một lịch dự kiến | Hủy lịch tự động làm giảm mọi dòng phí |
| Lượt khám | Ngữ cảnh vận hành để tập hợp các nghiệp vụ liên quan | Kết thúc lượt khám chứng minh số lượng được phép hủy |
| Chỉ định dịch vụ | Một đối tượng yêu cầu dịch vụ riêng nếu có | Trạng thái chỉ định là số lượng hủy đã được phê duyệt |
| Kết quả và phiên bản kết quả | Có dòng đời và dấu vết riêng | Sửa kết quả tự động đảo số tiền đã ghi nhận |
| Dòng phí bản sao hành chính | Nơi lưu số lượng tính phí, giá và phân bổ trách nhiệm trả | Mã dịch vụ giống nhau nghĩa là cùng một dòng phí |
| Phiếu hủy hành chính | Nguồn số lượng hủy mới, có phiên bản và phê duyệt | Một phiếu được ghi giảm nhiều lần nếu nhận lại thông điệp |
| Sổ thu và phân bổ khoản thu | Cho biết khoản tiền đã ghi nhận cho từng bên trên dòng phí | Tiền đã thu của bên này có thể bù nghĩa vụ bên kia |

Đơn vị xử lý tối thiểu của bài là **một dòng phí + một phiên bản ảnh chụp giá/phân bổ + một sự kiện hủy**. Một phiếu hủy có thể tham chiếu nhiều dòng, nhưng phải tính và kiểm tra từng dòng trước khi tổng hợp. Không cộng số lượng của những dòng có giá, đơn vị tính hoặc bên trả khác nhau rồi dùng một đơn giá chung.

## 3. Dữ liệu đầu vào và nguồn kiểm chứng

### 3.1. Những trường cần có

| Nhóm | Trường dữ liệu minh họa | Mục đích |
|---|---|---|
| Liên kết dòng phí | `charge_line_id`, `encounter_id`, `patient_record_ref` | Xác định đúng khoản cần điều chỉnh, không chỉ tìm theo tên người bệnh |
| Số lượng gốc | `original_quantity`, `unit_code` | Cơ sở tính phần còn hiệu lực; đơn vị trong bài là bản sao hành chính |
| Hủy đã ghi nhận | Các sự kiện hủy hợp lệ và số lượng của chúng | Tính lũy kế, không đếm lại yêu cầu đang chờ hoặc yêu cầu bị từ chối |
| Hủy mới | `cancel_event_id`, `approved_cancel_quantity`, `approval_ref` | Đầu vào độc lập, duy nhất cho lần xử lý hiện tại |
| Nguồn hành chính | `admin_ledger_ref`, `admin_ledger_version` | Truy ngược sổ giao nhận/phiếu hủy mà không xem nội dung hồ sơ chuyên môn |
| Ảnh chụp giá | `price_snapshot_id`, đơn giá, giảm giá, tiền tệ, độ chính xác | Giữ đúng cơ sở đã dùng khi ghi phí, không tra lại giá hôm nay |
| Ảnh chụp phân bổ | `payer_split_snapshot_id`, các bên, tỷ lệ hoặc hàm phân bổ | Tính trách nhiệm trước/sau theo cùng một bộ quy tắc |
| Thu đã phân bổ | Tiền thu ròng được ghi cho từng bên trên dòng | Phân biệt giảm công nợ còn mở và khoản có lợi sau điều chỉnh |
| Kiểm soát phiên bản | `charge_revision`, phiên bản sổ thu | Không ghi kết quả tính từ dữ liệu đã lỗi thời |

Ở đây, “thu ròng” chỉ là số liệu sổ mô phỏng: các khoản thu đã ghi nhận trừ các khoản hoàn đã được ghi nhận, nếu có. Không tính một lệnh hoàn đang chờ là tiền đã hoàn. Khoản có lợi đã có trước đó cũng không được tạo lại thành một yêu cầu mới.

### 3.2. Hợp đồng bàn giao số lượng

Bộ phận nguồn bàn giao: mã dòng phí, đơn vị, số lượng đề nghị hủy đã phê duyệt, mã chứng từ, phiên bản và người phê duyệt. Bộ phận tính phí kiểm tra:

- Nguồn và người phê duyệt có đúng vai trò được cấu hình cho nghiệp vụ hành chính hay không.
- Đơn vị là cùng loại bản sao hành chính với dòng phí.
- Số lượng là số nguyên dương và không vượt phần còn hiệu lực.
- Chứng từ chưa bị thay thế/thu hồi trước thời điểm ghi nhận sự kiện.
- Sự kiện chưa được áp dụng; mã dòng và ảnh chụp vẫn đúng phiên bản.

Đây là kiểm tra **tính hợp lệ của đầu vào hành chính**, không phải xác minh số lượng hay hoàn thành dịch vụ chuyên môn. Nếu sổ độc lập và phiếu hủy không khớp, trả hồ sơ cho vai trò hành chính có thẩm quyền làm rõ; không tự chọn một con số thuận tiện.

## 4. Từ số lượng hủy đến số tiền giảm nghĩa vụ

### 4.1. Tính phần số lượng còn hiệu lực

Ký hiệu cho một dòng phí:

- `Q0`: số lượng gốc đã ghi phí.
- `Qc`: tổng số lượng của các sự kiện hủy đã được ghi nhận trước lần này.
- `Qtrước = Q0 - Qc`: số lượng còn hiệu lực trước sự kiện mới.
- `q`: số lượng hủy mới được bàn giao từ nguồn độc lập.
- `Qsau = Qtrước - q`: số lượng còn hiệu lực sau sự kiện.

Điều kiện của ví dụ: `Q0`, `Qc`, `q` là số nguyên theo đơn vị bản sao; `Q0 ≥ Qc ≥ 0` và `0 < q ≤ Qtrước`.

Không dùng `min(q, Qtrước)` để âm thầm cắt một yêu cầu vượt số lượng. Nếu yêu cầu hủy 9 bản nhưng còn hiệu lực 8 bản, đó là ngoại lệ dữ liệu cần làm rõ, không phải chỉ dẫn tự hủy 8 bản. `q = 0` không tạo bút toán giảm; `q < 0` không được biến thành một cách ghi tăng phí trá hình.

### 4.2. Công thức tổng quát

Gọi `F(Q, S)` là số tiền phải chịu cho `Q` bản còn hiệu lực theo ảnh chụp `S` đã lưu. Khi đó:

```text
N_trước = F(Qtrước, S)
N_sau   = F(Qsau,   S)
D       = N_trước - N_sau
```

`D` là **phần giảm nghĩa vụ tính phí**, không nhất thiết bằng phần giảm công nợ còn mở và cũng không nhất thiết bằng khoản tiền được hoàn.

Nếu ảnh chụp có quy tắc đơn giản, tuyến tính:

```text
P = đơn giá gốc của một bản
U = giảm giá cố định trên một bản
V = P - U                    # giá tính thu một bản trong mô hình
D = q × V
```

Chỉ dùng công thức rút gọn khi chính ảnh chụp quy định như vậy. Không lấy tổng tiền đã thu chia số lượng để suy ra `V`, vì khoản thu có thể mới là thanh toán một phần hoặc thuộc nhiều bên.

Nếu có giảm giá cấp dòng, điều kiện theo tổng số lượng hoặc cơ chế phân bổ không tuyến tính, cần dùng chênh lệch `F` trước/sau theo quy tắc đã lưu. Nếu ảnh chụp không nói rõ cách xử lý hủy một phần, giữ yêu cầu ở trạng thái chờ làm rõ. Không tự quyết định thu hồi ưu đãi, đổi phạm vi được chi trả hoặc chuyển khoản của bên thứ ba sang người bệnh.

Bài này giả định không có thuế, phí hủy hoặc thành phần phụ thu khác. Không hiểu số liệu ví dụ là quy tắc áp dụng thật cho các khoản đó.

### 4.3. Phân bổ phần giảm cho từng bên

Gọi `Np_trước`, `Np_sau` là nghĩa vụ của bên `p` theo cùng một ảnh chụp phân bổ. Tính:

```text
Dp = Np_trước - Np_sau
Tổng Np_trước = N_trước
Tổng Np_sau   = N_sau
Tổng Dp      = D
```

Với cơ chế tuyến tính, một bản có thể được phân bổ cố định 54.000 cho người bệnh và 36.000 cho tổ chức thanh toán. Nhưng nếu có trần chi trả hoặc điều kiện riêng, không được suy ra `Dp` bằng một tỷ lệ phẳng không có trong ảnh chụp. Nếu một nhánh quy tắc làm nghĩa vụ của bên nào đó tăng khi hủy, dừng luồng giảm đơn giản và chuyển quy trình điều chỉnh/phê duyệt riêng; không giấu phần tăng trong số giảm của bên khác.

## 5. Giảm nghĩa vụ khác với giảm công nợ còn mở

Với từng bên `p`, gọi `Cp` là số thu ròng đã được phân bổ trên dòng và **chưa đổi** trong lúc lập mô phỏng:

```text
Bp_trước = Np_trước - Cp
Bp_sau   = Np_sau   - Cp

ARp_trước = max(Bp_trước, 0)
ARp_sau   = max(Bp_sau,   0)

Kp_trước = max(-Bp_trước, 0)
Kp_sau   = max(-Bp_sau,   0)

Rp = ARp_trước - ARp_sau
Ep = Kp_sau - Kp_trước
```

- `ARp` là phần công nợ còn mở của bên đó trong mô hình.
- `Kp` là khoản có lợi của bên đó sau khi đối chiếu tiền thu ròng và nghĩa vụ, chưa nói lên đã được phê duyệt hoàn hay chưa.
- `Rp` là phần **thực sự làm giảm công nợ còn mở** ở lần hủy này.
- `Ep` là phần **tăng thêm** của khoản có lợi; không phải toàn bộ `Kp_sau` nếu trước đó đã có khoản có lợi.

Trong luồng đơn giản đang xét, `Dp ≥ 0`, tiền thu ròng giữ nguyên và không có điều chỉnh khác:

```text
Dp = Rp + Ep
```

Khi trước đó không có khoản có lợi, có thể dùng:

```text
Rp = min(Dp, ARp_trước)
Ep = Dp - Rp
```

Không làm giảm công nợ còn mở xuống số âm rồi gọi phần âm là “công nợ đã giảm”. Cần hiển thị tách hai phía. Cũng không gộp công nợ của bên thứ ba với khoản có lợi của người bệnh để kết luận không còn công nợ: đó là hai chủ thể khác nhau.

Các công thức là mô hình đối chiếu học tập, không quy định cách định khoản hay chính sách hoàn tiền của một cơ sở thật. Một đề nghị hoàn, một phê duyệt hoàn và một khoản hoàn đã ghi nhận là ba đối tượng/trạng thái khác nhau. Bài học dừng ở việc lập số liệu đề xuất và dấu vết, không thực hiện khoản chuyển tiền nào.

## 6. Ví dụ hoàn chỉnh: hủy một phần bản sao hành chính

### 6.1. Dữ kiện đầy đủ

Tất cả mã và số liệu dưới đây là giả lập:

| Trường | Giá trị |
|---|---|
| Hồ sơ người bệnh / lịch hẹn / lượt khám | `MR-TEST-004` / `AP-TEST-004` / `ENC-TEST-004` |
| Dòng phí | `CHG-ADMIN-004` |
| Loại hàng tính phí | Bản sao bộ chứng từ hành chính giả lập, đơn vị `BAN_HANH_CHINH` |
| Số lượng gốc `Q0` | 10 bản |
| Hủy đã ghi nhận `Qc` | 2 bản theo sự kiện `CAN-004-01` |
| Ảnh chụp giá | `PS-004-v1`: 100.000 đồng/bản, giảm 10.000 đồng/bản |
| Giá tính thu `V` | 90.000 đồng/bản; không có thành phần khác trong mô hình |
| Ảnh chụp phân bổ | `SP-004-v1`: người bệnh 60%, tổ chức thanh toán giả lập 40% |
| Nguồn số lượng mới | Sổ hành chính `ADM-004-v7`, phiếu phê duyệt `APP-004-02` |
| Số lượng hủy mới `q` | 3 bản, mã sự kiện `CAN-004-02` |
| Thu ròng đã phân bổ trước yêu cầu mới | Người bệnh 390.000 đồng; tổ chức 100.000 đồng |
| Khoản có lợi trước yêu cầu mới | Không có |
| Bảng giá đang hiển thị hôm nay | 120.000 đồng/bản, **không dùng cho lần điều chỉnh này** |

Sổ hành chính đã cung cấp số lượng 3 bản của sự kiện mới. Không kiểm tra hoặc suy ra số này từ chỉ định/kết quả. Sự kiện hủy 2 bản trước đây đã có trong sổ, do đó trạng thái đầu kỳ của bài toán đã phản ánh lần hủy đó.

### 6.2. Tính trước/sau

```text
Qtrước = 10 - 2 = 8 bản
Qsau   = 8 - 3  = 5 bản
D      = 3 × 90.000 = 270.000 đồng
```

| Chỉ tiêu | Trước hủy mới | Sau hủy mới | Giảm nghĩa vụ |
|---|---:|---:|---:|
| Số lượng còn hiệu lực | 8 bản | 5 bản | 3 bản |
| Nghĩa vụ người bệnh | 432.000 | 270.000 | 162.000 |
| Nghĩa vụ tổ chức thanh toán | 288.000 | 180.000 | 108.000 |
| Tổng nghĩa vụ | 720.000 | 450.000 | 270.000 |

Lần hủy trước đã giảm `2 × 90.000 = 180.000` đồng. Tổng giảm từ ban đầu sau hai lần là 450.000 đồng, nhưng **sự kiện mới chỉ ghi giảm 270.000 đồng**. Nếu lấy 450.000 làm số tiền của `CAN-004-02`, hệ thống ghi giảm trùng 180.000 đồng.

### 6.3. Đối chiếu theo bên trả

| Bên trả | Thu ròng giữ nguyên | Công nợ mở trước | Công nợ mở sau | Giảm công nợ mở `Rp` | Tăng khoản có lợi `Ep` |
|---|---:|---:|---:|---:|---:|
| Người bệnh | 390.000 | 42.000 | 0 | 42.000 | 120.000 |
| Tổ chức thanh toán | 100.000 | 188.000 | 80.000 | 108.000 | 0 |
| **Tổng theo cột** | **490.000** | **230.000** | **80.000** | **150.000** | **120.000** |

Kiểm chứng:

```text
Người bệnh: 162.000 = 42.000 + 120.000
Tổ chức:    108.000 = 108.000 + 0
Toàn dòng:  270.000 = 150.000 + 120.000
```

Sau hủy, dòng phí có 80.000 đồng công nợ còn mở của tổ chức và 120.000 đồng có lợi của người bệnh. Không được lấy `450.000 - 490.000 = -40.000` rồi báo “không còn công nợ và hoàn 40.000”. Số âm tổng hợp đã che khuất trách nhiệm của hai chủ thể khác nhau.

**Kết quả cần hiển thị:** Giảm nghĩa vụ 270.000 đồng; trong đó giảm công nợ mở 150.000 đồng và tăng khoản có lợi người bệnh 120.000 đồng. Khoản có lợi được chuyển sang luồng xem xét xử lý riêng với mã tham chiếu sự kiện, không mặc định đã hoàn tiền.

### 6.4. Luồng dữ liệu của ca

```mermaid
flowchart TD
    A["Phiếu hủy hành chính đã phê duyệt: 3 bản"] --> B["Đối chiếu đúng dòng phí và sổ hành chính"]
    B --> C{"Đầu vào và phiên bản hợp lệ?"}
    C -- Không --> X["Giữ yêu cầu chờ làm rõ; không ghi điều chỉnh"]
    C -- Có --> D["Đọc 8 bản còn hiệu lực cùng ảnh chụp giá và phân bổ"]
    D --> E["Tính nghĩa vụ trước và sau: 720000 thành 450000"]
    E --> F["Tách theo bên trả và đối chiếu thu ròng"]
    F --> G["Đề xuất: giảm công nợ mở 150000; tăng khoản có lợi 120000"]
    G --> H{"Phiên bản nguồn vẫn khớp?"}
    H -- Không --> I["Đọc lại dữ liệu và tính lại; không ghi số cũ"]
    H -- Có --> J["Ghi sự kiện điều chỉnh mô phỏng một lần và lưu vết"]
    J --> K["Chuyển khoản có lợi sang luồng xem xét riêng"]
```

Các bước “ghi” trong tình huống chỉ mô tả hành vi của hệ thống giả lập. Sơ đồ không yêu cầu thực hiện giao dịch trên bất kỳ hệ thống thật nào.

### 6.5. Lý do chọn thiết kế

1. **Khóa căn cứ theo ảnh chụp:** giữ `PS-004-v1` và `SP-004-v1` để chênh lệch chỉ phản ánh 3 bản hủy mới, không lẫn thay đổi bảng giá hôm nay. Nếu thiếu một ảnh chụp, không xuất số tiền thay thế tạm thời.
2. **Đối chiếu riêng từng bên:** người bệnh có khoản có lợi 120.000 đồng trong khi tổ chức vẫn còn nợ 80.000 đồng. Hai dòng kết quả cần được giữ nguyên để vai trò xử lý sau không chọn nhầm bên nhận hoặc xóa mất nghĩa vụ.
3. **Sự kiện bất biến, không sửa mất gốc:** giữ lần hủy `CAN-004-01`, thêm `CAN-004-02` và liên kết chứng từ. Nhận lại cùng thông điệp chỉ đọc kết quả cũ, không cộng thêm 3 bản vào tổng đã hủy.
4. **Tách tính nháp và ghi nhận:** phiên bản dòng phí/sổ thu được kiểm tra lại trước khi ghi. Cách này ngăn hai yêu cầu cùng tiêu dùng phần số lượng còn hiệu lực hoặc giữ số dư từ bản nháp lỗi thời.

### 6.6. Bộ điều kiện chấp nhận đầu-cuối

Đầu ra của ca gồm bảng đối chiếu ở mục 6.2–6.3, bản ghi minh họa ở mục 8 và các điều kiện sau. Tên trạng thái dưới đây là nhãn của mô hình học tập, không phải mã trạng thái FHIR.

| Mã | Given (đầu vào) | When (sự kiện) | Then (kết quả kiểm chứng) |
|---|---|---|---|
| AC-01 | Đủ dữ kiện mục 6.1, chứng từ hủy còn hiệu lực và phiên bản không đổi | Áp dụng `CAN-004-02` lần đầu | Còn 5 bản; giảm nghĩa vụ 270.000; giảm công nợ mở 150.000; tăng khoản có lợi 120.000; ghi đúng một sự kiện mô phỏng; `refund_execution = NOT_PERFORMED` |
| AC-02 | AC-01 đã được ghi nhận | Nhận lại `CAN-004-02` với cùng nội dung | Trả bản kết quả đã lưu; số lượng vẫn là 5, số sự kiện và tổng giảm không tăng |
| AC-03 | Còn 8 bản nhưng yêu cầu mới ghi 9 bản | Kiểm tra giới hạn trước tính | Chuyển `CHO_LAM_RO`, nêu phần vượt; không tự cắt còn 8 và không lập điều chỉnh |
| AC-04 | Bản nháp dùng phiên bản sổ thu cũ | Phát hiện có phiên bản mới khi chuẩn bị ghi | Đánh dấu bản nháp hết hiệu lực, đọc lại và tính lại theo từng bên; không ghi kết quả nháp cũ |
| AC-05 | Phiếu hủy ghi 3 bản nhưng thiếu xác nhận nguồn độc lập | Tiếp nhận để lập đề xuất | Nêu thiếu căn cứ nào, giữ chờ; không suy số lượng từ lịch hẹn/chỉ định/kết quả |

## 7. Làm tròn và hủy nhiều lần

Tỷ lệ phân bổ có thể sinh phần lẻ dù số tiền tổng là số nguyên đồng. Cần lưu quy tắc làm tròn trong ảnh chụp và bảo đảm tổng hai bên luôn bằng tổng dòng. Không làm tròn độc lập cả hai bên rồi chấp nhận lệch.

Ví dụ độc lập với ca trên:

- 3 bản sao hành chính, giá tính thu mỗi bản 100.001 đồng.
- Người bệnh chịu 33% **trên tổng nghĩa vụ còn hiệu lực**, làm tròn đến đồng gần nhất; từ 0,5 đồng làm tròn lên.
- Tổ chức chịu phần còn lại: tổng nghĩa vụ trừ phần người bệnh đã làm tròn.
- Mỗi sự kiện hủy 1 bản, không có quy tắc giá khác.

Cách tính nghĩa vụ còn hiệu lực:

```text
N(Q)       = Q × 100.001
N_NB(Q)    = round_half_up(N(Q) × 33 / 100)
N_TC(Q)    = N(Q) - N_NB(Q)
D_bên      = N_bên(Qtrước) - N_bên(Qsau)
```

| Lần hủy | Số lượng trước → sau | Nghĩa vụ NB trước → sau | Giảm NB | Giảm tổ chức | Tổng giảm |
|---|---|---|---:|---:|---:|
| 1 | 3 → 2 | 99.001 → 66.001 | 33.000 | 67.001 | 100.001 |
| 2 | 2 → 1 | 66.001 → 33.000 | 33.001 | 67.000 | 100.001 |
| 3 | 1 → 0 | 33.000 → 0 | 33.000 | 67.001 | 100.001 |
| **Lũy kế** | **3 → 0** | **99.001 → 0** | **99.001** | **201.002** | **300.003** |

Nếu mỗi lần đều làm tròn riêng `100.001 × 33%` thành 33.000 đồng, ba lần chỉ giảm 99.000 đồng cho người bệnh, thiếu 1 đồng so với nghĩa vụ gốc. Tính chênh lệch nghĩa vụ trước/sau theo cùng ảnh chụp giúp dồn phần lẻ nhất quán.

Đây là **một quy tắc mô phỏng được nêu rõ**, không phải quy tắc làm tròn mặc định cho mọi cơ sở. Nếu ảnh chụp quy định phân bổ từng đơn vị thay vì trên tổng dòng, phải dùng đúng quy tắc đó và giữ đủ thông tin phần lẻ đã phân bổ.

## 8. Đặc tả đầu ra và dấu vết

Một bản ghi đề xuất nên giữ được cả căn cứ và kết quả, thay vì chỉ có trường “tiền hoàn”. Ví dụ rút gọn cho ca chính:

```json
{
  "simulation_only": true,
  "cancel_event_id": "CAN-004-02",
  "charge_line_id": "CHG-ADMIN-004",
  "quantity_before": 8,
  "approved_cancel_quantity": 3,
  "quantity_after": 5,
  "unit_code": "BAN_HANH_CHINH",
  "admin_ledger_ref": "ADM-004-v7",
  "approval_ref": "APP-004-02",
  "price_snapshot_id": "PS-004-v1",
  "payer_split_snapshot_id": "SP-004-v1",
  "currency": "VND",
  "obligation_reduction": 270000,
  "open_receivable_reduction": 150000,
  "incremental_payer_credit": 120000,
  "payer_breakdown": [
    {
      "payer_ref": "NB-TEST-004",
      "obligation_reduction": 162000,
      "open_receivable_reduction": 42000,
      "incremental_payer_credit": 120000,
      "open_receivable_after": 0
    },
    {
      "payer_ref": "TC-TEST-004",
      "obligation_reduction": 108000,
      "open_receivable_reduction": 108000,
      "incremental_payer_credit": 0,
      "open_receivable_after": 80000
    }
  ],
  "refund_execution": "NOT_PERFORMED"
}
```

Đặc tả triển khai còn cần phiên bản dòng phí/sổ thu đầu vào, người đề nghị, người phê duyệt, người thực hiện ghi nhận, mốc thời gian, lý do và trạng thái xử lý. `incremental_payer_credit` mô tả biến động số dư có lợi, không phải một lệnh hoàn tiền.

Các bất biến cần dùng làm tiêu chí chấp nhận:

- `quantity_before - approved_cancel_quantity = quantity_after ≥ 0`.
- Tổng số lượng đã hủy sau sự kiện không vượt số lượng gốc.
- Tổng giảm nghĩa vụ các bên bằng tổng giảm nghĩa vụ dòng.
- Tổng giảm công nợ mở cộng tăng khoản có lợi bằng giảm nghĩa vụ trong mô hình không có thay đổi thu đồng thời.
- Các số giảm của sự kiện mới không bao gồm lại số đã ghi ở sự kiện cũ.
- Bản ghi điều chỉnh tham chiếu bản gốc, không ghi đè mất giá/phân bổ trước đó.
- Hệ thống chỉ ghi nhận sự kiện khi các phiên bản dùng để tính còn hợp lệ tại thời điểm ghi.

## 9. Ngoại lệ vận hành cần mô tả rõ

| Tình huống | Hành vi mong đợi | Điều không được làm |
|---|---|---|
| Gửi lại cùng mã sự kiện và cùng nội dung | Trả kết quả đã lưu, không tạo giảm mới | Nhân lại số lượng hủy và tiền giảm |
| Cùng mã sự kiện nhưng khác số lượng/dòng phí | Báo xung đột, cần làm rõ chứng từ | Ghi đè sự kiện cũ |
| Đã hủy hết số lượng | Không ghi thêm; thông báo phần còn hiệu lực bằng 0 | Cho công nợ âm để “cân” yêu cầu |
| Thiếu ảnh chụp giá hoặc phân bổ | Chặn đề xuất số tiền, bổ sung căn cứ qua vai trò có quyền | Dùng giá mới hoặc tỷ lệ do người thao tác tự nhập |
| Chứng từ yêu cầu 3 bản nhưng sổ nguồn chưa xác nhận | Giữ chờ làm rõ, nêu thiếu phiên bản/xác nhận nào | Dùng trạng thái kết quả để suy ra số lượng |
| Hai yêu cầu khác nhau cùng dùng số lượng còn lại | Kiểm tra phiên bản và phần còn hiệu lực khi ghi; yêu cầu sau tính lại | Cho cả hai cùng ghi dựa trên một ảnh chụp cũ |
| Có khoản thu mới sau khi tính bản nháp | Đọc lại thu theo bên rồi tính lại công nợ/khoản có lợi | Giữ nguyên số tiền đề xuất hoàn từ bản nháp |
| Có xử lý khoản có lợi đang chờ từ lần hủy trước | Tham chiếu biến động mới; nhận diện phần đã được giữ/đề nghị để tránh cấp hai lần | Tạo lại toàn bộ số dư có lợi thành một đề nghị mới |
| Đổi bên thanh toán sau khi ghi phí | Chuyển quy trình điều chỉnh phân bổ riêng có lưu vết | Âm thầm sửa tỷ lệ của sự kiện hủy |
| Nhầm phiếu hủy đã ghi nhận | Dùng quy trình đảo/điều chỉnh có phê duyệt và liên kết bản cũ | Xóa sự kiện cũ hoặc nhập số lượng hủy âm |

Tính chống ghi trùng cần dựa vào mã sự kiện duy nhất trong phạm vi đã xác định và ràng buộc ghi nhận một lần, không chỉ dựa vào nút bấm bị vô hiệu hóa trên màn hình.

### Liên hệ những biến cố khác trong cơ sở y tế

- **Đặt trùng lịch:** hai lịch có thể cần rà soát, nhưng chỉ được giảm dòng phí có chứng từ hủy tương ứng; không hủy toàn bộ các dòng cùng người bệnh.
- **Gộp hồ sơ trùng:** việc gộp có phê duyệt và lưu vết giúp truy ngược hồ sơ cũ; không nhân đôi hoặc làm mất mã dòng phí/sự kiện hủy. Việc đã gộp không phải căn cứ để tính lại số lượng.
- **Điều chỉnh kết quả:** giữ phiên bản và liên kết kết quả độc lập. Chỉ phát sinh điều chỉnh tiền khi có căn cứ nghiệp vụ hành chính riêng được phê duyệt, không chỉ vì xuất hiện phiên bản kết quả mới.

## 10. Quyền truy cập và phân tách trách nhiệm

| Vai trò giả lập | Phần cần xem/làm | Giới hạn trong luồng |
|---|---|---|
| Nhân viên hành chính phụ trách bản sao | Đề nghị hủy, gắn sổ nguồn, xem trạng thái xử lý | Không tự thay giá/phân bổ; không tự xác minh hoàn thành chuyên môn |
| Người duyệt hủy hành chính | Duyệt số lượng và căn cứ hành chính trong phạm vi được giao | Không coi phê duyệt số lượng là phê duyệt chuyển tiền |
| Bộ phận tính phí/công nợ | Xem mã dòng, đơn vị, ảnh chụp, phần thu theo bên và bản đề xuất | Không cần đọc nội dung hồ sơ/kết quả chuyên môn để làm phép tính |
| Người duyệt xử lý khoản có lợi | Xem chứng từ nguồn, nguồn tiền, phần đã xử lý và giới hạn được duyệt | Không cấp lại phần đã xử lý; không lấy tiền bên này bù bên kia ngoài luồng được phép |
| Kiểm soát viên | Đọc dấu vết và phép đối chiếu cần thiết | Không sửa lịch sử gốc để làm báo cáo khớp |

Phân quyền thực tế do cơ sở cấu hình và phê duyệt. Trong mô hình này, người nhập số lượng không đồng thời tự duyệt điều chỉnh và tự thực hiện hoàn. Chỉ đưa mã giả lập và số liệu tối thiểu vào bài tập/xuất báo cáo; không sao chép nội dung bệnh án vào nhật ký tính tiền.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả trong ca chính | Cách sửa |
|---|---|---|
| Dùng bảng giá hôm nay | Lấy 120.000 × 3, sai so với cơ sở giá đã ghi | Dùng `PS-004-v1`, còn 90.000 đồng/bản sau giảm giá |
| Tính cả 5 bản đã hủy lũy kế vào sự kiện mới | Ghi trùng 180.000 đồng của lần trước | Chỉ tính chênh lệch 8 → 5 bản của sự kiện mới |
| Gọi toàn bộ 270.000 đồng là giảm công nợ mở | Công nợ trước chỉ 230.000 đồng và phân bổ hai bên khác nhau | Tách giảm công nợ 150.000 và tăng khoản có lợi 120.000 |
| Gọi toàn bộ phần giảm là tiền hoàn | Đề xuất hoàn cả khoản tổ chức chưa nộp | Đối chiếu thu ròng của từng bên và quy trình xem xét riêng |
| Bù chéo khoản có lợi người bệnh với nợ tổ chức | Che mất 80.000 đồng còn phải theo dõi | Duy trì sổ theo bên trả, không chỉ xem số dư tổng |
| Làm tròn từng lần không theo ảnh chụp | Lệch phần lẻ sau nhiều lần hủy | Tính chênh lệch số trước/sau theo cùng quy tắc phân bổ |
| Ghi đè dòng gốc thành 5 bản và xóa lịch sử | Không truy được 10 bản gốc và hai lần hủy | Giữ gốc, thêm sự kiện điều chỉnh có liên kết |

## Bài thực hành

Các bài dưới đây độc lập, không cộng dồn với ca chính hoặc với nhau. Chỉ tính trên giấy/bảng mô phỏng, không thao tác hệ thống giao dịch thật.

### Bài 1 — Chưa thu đủ ở cả hai bên

Một dòng 6 bản sao hành chính, 80.000 đồng/bản, không giảm giá; người bệnh chịu 25%, tổ chức chịu 75%. Chưa có hủy trước đó. Thu ròng đã phân bổ: người bệnh 40.000 đồng, tổ chức 100.000 đồng. Phiếu nguồn độc lập phê duyệt hủy 2 bản.

Hãy tính số lượng sau hủy, phần giảm nghĩa vụ mỗi bên, công nợ mở sau hủy, phần giảm công nợ mở và tăng khoản có lợi.

### Bài 2 — Đã có khoản có lợi trước lần hủy

Một dòng hiện còn hiệu lực 4 bản hành chính, giá tính thu 50.000 đồng/bản, chỉ có người bệnh chịu. Thu ròng đã ghi cho dòng là 230.000 đồng. Nguồn hành chính độc lập phê duyệt hủy thêm 1 bản. Không có tiền thu/hoàn mới trong khoảng tính.

Tính khoản có lợi trước/sau, phần tăng mới của nó và số giảm công nợ mở. Giải thích vì sao không tạo một đề nghị mới bằng toàn bộ số dư có lợi sau hủy.

### Bài 3 — Yêu cầu vượt số lượng

Dòng gốc có 10 bản, đã ghi nhận hủy 4 bản. Phiếu mới đề nghị hủy 7 bản; bảng giá mới khác ảnh chụp gốc. Hãy quyết định trạng thái xử lý và dữ kiện cần làm rõ. Có được tự hủy 6 bản bằng giá mới không?

### Bài 4 — Thiết kế kiểm thử hai yêu cầu đồng thời

Một dòng `CHG-EX4` có 5 bản sao hành chính gốc, chưa hủy bản nào, giá tính thu 70.000 đồng/bản. Ảnh chụp phân bổ cố định 40% cho người bệnh và 60% cho tổ chức; không có phụ thu hay thành phần khác. Thu ròng theo dòng: người bệnh 140.000 đồng, tổ chức 42.000 đồng, giữ nguyên suốt ca. Hai phiếu nguồn độc lập đã phê duyệt: `CAN-EX4-A` hủy 2 bản và `CAN-EX4-B` hủy 4 bản. Cả hai bản nháp đọc phiên bản dòng `r8`; A được ghi trước và tạo `r9`.

Lập bảng kết quả A theo từng bên gồm nghĩa vụ trước/sau, giảm nghĩa vụ, công nợ mở trước/sau và phần tăng khoản có lợi. Sau đó viết ba điều kiện Given–When–Then cho: B cố ghi theo `r8`, B kiểm tra lại trên `r9`, và A được gửi lại không đổi nội dung. Nêu thông tin cần lưu để chứng minh không ghi giảm trùng. Chỉ thiết kế ca kiểm thử trên dữ liệu giả lập, không gửi yêu cầu giao dịch thật.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** Trước hủy tổng nghĩa vụ 480.000 đồng: người bệnh 120.000, tổ chức 360.000. Công nợ mở tương ứng 80.000 và 260.000. Sau hủy còn 4 bản, tổng nghĩa vụ 320.000 đồng: người bệnh 80.000, tổ chức 240.000. Giảm nghĩa vụ là 40.000 và 120.000, tổng 160.000. Công nợ mở sau hủy là 40.000 và 140.000, tổng 180.000. Giảm công nợ mở 160.000, không tăng khoản có lợi vì thu ròng mỗi bên vẫn thấp hơn nghĩa vụ sau hủy.

**Bài 2:** Nghĩa vụ trước/sau là 200.000/150.000 đồng. Khoản có lợi trước là 30.000, sau là 80.000, tăng mới 50.000. Công nợ mở trước/sau đều bằng 0 nên giảm công nợ mở bằng 0. Giảm nghĩa vụ 50.000 bằng phần tăng khoản có lợi 50.000. Không tạo lại toàn bộ 80.000 thành đề nghị mới vì 30.000 đã tồn tại, có thể đang được xử lý ở luồng trước; phải liên kết và kiểm tra phần đã đề nghị/đã xử lý.

**Bài 3:** Chỉ còn hiệu lực 6 bản. Yêu cầu hủy 7 bản vượt phần còn lại nên chờ làm rõ, chưa ghi điều chỉnh. Cần đối chiếu đúng mã dòng, đơn vị, hai nguồn số lượng và các sự kiện hủy đã ghi. Không tự cắt còn 6 bản và không dùng bảng giá mới; sau khi nhận được chứng từ hợp lệ mới tính theo ảnh chụp gốc/quy tắc điều chỉnh đã được xác định.

**Bài 4:** A làm số lượng còn hiệu lực từ 5 xuống 3 bản, giảm nghĩa vụ toàn dòng 140.000 đồng.

| Bên | Nghĩa vụ trước | Nghĩa vụ sau | Giảm nghĩa vụ | Công nợ mở trước | Công nợ mở sau | Tăng khoản có lợi |
|---|---:|---:|---:|---:|---:|---:|
| Người bệnh | 140.000 | 84.000 | 56.000 | 0 | 0 | 56.000 |
| Tổ chức | 210.000 | 126.000 | 84.000 | 168.000 | 84.000 | 0 |
| Tổng | 350.000 | 210.000 | 140.000 | 168.000 | 84.000 | 56.000 |

Giảm công nợ mở 84.000 cộng tăng khoản có lợi 56.000 bằng giảm nghĩa vụ 140.000. Tiền thu không đổi nên phép đối chiếu không trộn thêm sự kiện thanh toán.

- **Given** A đã tạo `r9`, **When** B cố ghi dựa vào `r8`, **Then** từ chối ghi trên phiên bản cũ và yêu cầu đọc lại. Nếu không kiểm tra phiên bản, cả hai có thể cùng trừ số lượng trên ảnh chụp 5 bản.
- **Given** B đã đọc `r9` còn 3 bản, **When** kiểm tra đầu vào hủy 4 bản đã được bàn giao, **Then** giữ chờ làm rõ vì vượt phần còn lại; không tự đổi phiếu còn 3 bản.
- **Given** A đã ghi thành công, **When** nhận lại cùng mã A và cùng nội dung, **Then** trả kết quả cũ, vẫn còn 3 bản và không thêm giảm nghĩa vụ.

Dấu vết tối thiểu gồm mã sự kiện và nội dung đã nhận, mã dòng, tham chiếu/phiên bản phê duyệt, ảnh chụp giá/phân bổ, phiên bản dòng và sổ thu đầu vào, phiên bản sau ghi, số lượng trước/sau, số tiền theo bên và vai trò xử lý. Các mã sự kiện và phiên bản cho phép phân biệt gửi lại hợp lệ với một yêu cầu mới hoặc một xung đột.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số lượng trên lịch hẹn hoặc trạng thái kết quả không thay được số lượng hủy hành chính đã được phê duyệt?
2. Với ca chính, 270.000 đồng, 150.000 đồng và 120.000 đồng lần lượt là gì?
3. Vì sao phải tính công nợ và khoản có lợi theo từng bên trả trước khi tổng hợp?
4. Khi cùng mã sự kiện được gửi lại với nội dung khác, hệ thống phải xử lý thế nào?
5. Điều gì cần kiểm tra lại nếu có khoản thu mới giữa lúc lập bản nháp và lúc ghi nhận điều chỉnh?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

**Câu 1:** Chúng thuộc các đối tượng và vòng đời khác nhau; bài này nhận số lượng từ chứng từ/sổ hành chính độc lập, không xác minh hoàn thành chuyên môn.

**Câu 2:** Lần lượt là giảm nghĩa vụ toàn dòng, giảm công nợ còn mở, tăng khoản có lợi của người bệnh; chưa có khoản hoàn nào được thực hiện.

**Câu 3:** Quyền và nghĩa vụ thuộc các bên khác nhau; cộng bù số dư có thể che mất công nợ hoặc tạo khoản xử lý sai người.

**Câu 4:** Báo xung đột dữ liệu, không ghi đè và không tạo giảm mới; cần làm rõ chứng từ.

**Câu 5:** Kiểm tra phiên bản dòng phí, sổ thu, phần thu phân bổ từng bên và tình trạng xử lý khoản có lợi; tính lại phần công nợ/khoản có lợi từ dữ liệu nhất quán trước khi ghi.

</details>

## Checklist nghiệm thu

- [ ] Đúng dòng phí, đúng đơn vị bản sao hành chính và đúng sự kiện hủy.
- [ ] Số lượng hủy đến từ nguồn độc lập có phê duyệt, không suy từ hoàn thành chuyên môn.
- [ ] Biết số lượng gốc, số đã hủy và phần còn hiệu lực; không hủy vượt hoặc hủy trùng.
- [ ] Đã giữ nguyên ảnh chụp giá, giảm giá và quy tắc phân bổ gốc.
- [ ] Đã tính nghĩa vụ trước/sau và đối chiếu tổng phần giảm theo bên trả.
- [ ] Đã tách giảm công nợ mở, khoản có lợi trước đó và phần tăng mới của khoản có lợi.
- [ ] Không bù chéo người bệnh với tổ chức thanh toán và không tự đổi bên chịu.
- [ ] Làm tròn theo quy tắc đã lưu; chuỗi hủy khớp với nghĩa vụ gốc.
- [ ] Kiểm soát ghi trùng và phiên bản trước khi ghi nhận mô phỏng.
- [ ] Có dấu vết gốc/điều chỉnh và giới hạn truy cập; không đưa nội dung chuyên môn không cần thiết vào sổ tiền.
- [ ] Kết quả chỉ là số liệu đề xuất; không tuyên bố đã hoàn tiền hoặc thực hiện giao dịch thật.

## Ghi nhớ

Số lượng hủy mới quyết định phần chênh lệch nghĩa vụ theo ảnh chụp đã lưu. Phần giảm công nợ còn mở chỉ được xác định sau khi đối chiếu khoản thu của **từng bên trả**. Tách hai bước đó giúp không giảm trùng, không làm mất công nợ và không biến một phép tính điều chỉnh thành lệnh hoàn tiền.

## Tài liệu tham khảo

1. [HL7 FHIR R4 – ChargeItem: Scope, Boundaries và quantity](https://hl7.org/fhir/R4/chargeitem.html). Tra cứu đối tượng đầu vào tính phí, trường số lượng và ranh giới với giao dịch tài chính; giúp không coi hủy một đối tượng vận hành là đã hoàn tiền.
2. [HL7 FHIR R4 – Invoice: lineItem và priceComponent](https://hl7.org/fhir/R4/invoice.html). Tra cứu liên kết dòng tính phí, các thành phần giá và tổng tiền trên tài liệu tính phí, phục vụ phân tích nguồn căn cứ thay vì chỉ giữ một số “tiền hoàn”.
3. [HL7 FHIR R4 – Provenance](https://hl7.org/fhir/R4/provenance.html). Tra cứu cách biểu diễn nguồn, tác nhân và liên kết phiên bản của bản ghi được tạo hoặc sửa để thiết kế dấu vết từ đầu vào hủy đến bản điều chỉnh.
4. [HL7 FHIR R4 – RESTful API: Managing Resource Contention](https://hl7.org/fhir/R4/http.html). Tra cứu kiểm soát cập nhật theo phiên bản bằng ETag/If-Match và phản hồi khi phiên bản không khớp; hỗ trợ diễn đạt điều kiện nghiệm thu cho hai yêu cầu đồng thời.

Các nguồn trên là tài liệu cấu trúc dữ liệu và trao đổi thông tin, không đặt ra công thức hủy, chính sách hoàn tiền hay nghĩa vụ thanh toán cho cơ sở cụ thể. Công thức, ảnh chụp, tên trạng thái và tỷ lệ trong bài là mô hình nghiệp vụ giả lập đã nêu rõ; JSON mục 8 là cấu trúc minh họa nội bộ, không phải tài nguyên FHIR chuẩn. Không suy số lượng hủy hành chính của bài từ trường số lượng dịch vụ chuyên môn trong một hệ thống thật.
