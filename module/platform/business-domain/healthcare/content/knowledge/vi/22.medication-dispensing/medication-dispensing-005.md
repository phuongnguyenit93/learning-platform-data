# Cấp một đơn qua nhiều lần giao và nhiều phiếu xuất

> **Trọng tâm bài học:** Đối soát lịch sử một dòng tham chiếu với nhiều phiếu xuất và bản ghi giao nhận bằng khóa sự kiện, liên kết có bằng chứng và mốc dữ liệu rõ ràng. **Nguyên tắc cốt lõi:** Tổng hợp riêng từng sổ trước khi so sánh; khớp số lượng giữa các sổ không đồng nghĩa với bằng số tham chiếu, đã thu đủ tiền hay được phép thực hiện nghiệp vụ tiếp theo.

## Mục tiêu học tập

- Phân biệt đơn tham chiếu, dòng đơn, phiếu xuất, bản ghi giao nhận và liên kết đối soát giữa chúng.
- Giải thích được vì sao đếm phiếu hoặc cộng số lượng sau một phép nối bảng có thể cho kết quả sai.
- Tính riêng số xuất ròng, số giao nhận ròng và chênh lệch với số tham chiếu tại một mốc dữ liệu.
- Truy ngược một điều chỉnh về đúng chứng từ gốc mà không xóa lịch sử.
- Tách giá trị phải thu, trách nhiệm chi trả, tiền thực nhận và hoàn tiền đã thực hiện.

## 1. Phạm vi: đọc lại lịch sử để đối soát, không tổ chức cấp phát

Trong chương **Cấp phát thuốc** của BUSINESS_DOMAIN_HEALTHCARE, bài này xem xét một vấn đề dữ liệu: một tham chiếu đơn đã có nhiều bản ghi giao nhận và nhiều phiếu xuất trong các sổ nguồn thì báo cáo phải nối chúng thế nào để không đếm trùng, mất dấu hoặc tính sai phần tiền từng bên chịu?

Toàn bộ chứng từ, số lượng, giao nhận, điều chỉnh và thanh toán dưới đây **đã được ghi nhận trong bộ dữ liệu giả lập**. Người học chỉ phân tích bản sao chỉ đọc. Các mã `ITEM-X`, đơn vị `U` và số lượng là ký hiệu đối soát, không đại diện cho thuốc thật, hàm lượng, liều dùng, thời gian sử dụng hoặc hướng dẫn chuyên môn. Không dùng số chênh lệch tính được để quyết định cấp thêm, chia đơn, thay đổi đơn, thay thế sản phẩm, giao hàng hay xử lý thuốc trả lại.

Bài không hướng dẫn kê đơn, thực hiện cấp phát, chẩn đoán, điều trị hay diễn giải quy định pháp luật. Mọi trạng thái và công thức là quy ước của mô hình học tập được nêu rõ trong bài, không phải quy trình áp dụng sẵn cho một cơ sở thực tế.

Kiến thức BA nền tảng đã có ở BUSINESS_ANALYSIS. Trọng tâm ở đây là quan hệ dữ liệu, bằng chứng nghiệp vụ và ngoại lệ riêng của bối cảnh vận hành cơ sở y tế.

## 2. Không dùng một mã để thay thế toàn bộ hành trình người bệnh

Một hồ sơ người bệnh có thể gắn với nhiều lịch hẹn và nhiều lượt khám. Một lịch hẹn không phải bằng chứng một lượt khám đã diễn ra. Một lượt khám có thể liên kết nhiều chỉ định hoặc đơn tham chiếu; kết quả lại là một đối tượng riêng, có phiên bản riêng.

| Đối tượng | Ý nghĩa khi đối soát | Không được suy ra chỉ từ đối tượng đó |
|---|---|---|
| Hồ sơ người bệnh `HS-2205` | Mốc định danh và phạm vi truy cập của dữ liệu liên quan | Tất cả chứng từ cùng tên người đều thuộc hồ sơ này |
| Lịch hẹn `LH-2205` | Dấu vết kế hoạch tiếp nhận | Đã có giao nhận hoặc đã thanh toán |
| Lượt khám `LK-2205` | Ngữ cảnh vận hành đã ghi nhận của lượt làm việc | Mọi đơn hoặc kết quả của người bệnh đều thuộc lượt này |
| Đơn tham chiếu `DT-2205`, phiên bản `v1` | Đối tượng nguồn đã tồn tại, gồm các dòng tham chiếu dùng để so sánh số liệu | Quyền thực hiện cấp phát, điều kiện chuyên môn hoặc việc người bệnh đã nhận |
| Kết quả `KQ-2205`, phiên bản `v2` | Đối tượng kết quả riêng, có lịch sử thay thế và quyền truy cập riêng nếu thuộc ngữ cảnh | Tự động sửa đơn, phiếu xuất, giao nhận hay hóa đơn |
| Phiếu xuất `PX-*` | Chứng từ nguồn của một biến động xuất đã ghi sổ | Đã giao cho người nhận hoặc đã thu đủ tiền |
| Bản ghi giao nhận `GN-*` | Bằng chứng giao nhận được cung cấp trong sổ nguồn | Có đúng một phiếu xuất tương ứng |

Bản sao phục vụ bài học chỉ cần mã tham chiếu và trường đối soát. Không cần sao chép nội dung kết quả hoặc thông tin chuyên môn của đơn. Nếu một hồ sơ được gộp định danh qua một quy trình khác, bản sao đối soát giữ mã nguồn và liên kết định danh đã được phê duyệt; không tự gộp hồ sơ do thấy trùng tên.

## 3. Ba cấp dữ liệu cần tách

### 3.1. Đơn tham chiếu và dòng tham chiếu

`DT-2205/v1` là đầu đơn. `DT-2205/v1/L1` là một dòng có mã `ITEM-X`, đơn vị `U` và số tham chiếu 12 U do bộ dữ liệu cung cấp. Số 12 U là mốc so sánh kế toán dữ liệu, không phải khuyến nghị số lượng thuốc.

Báo cáo cần khóa tới **dòng và phiên bản**, thay vì chỉ tới đầu đơn. Nếu chỉ nhóm theo đầu đơn, hai dòng có mã hoặc đơn vị khác nhau có thể bị cộng thành một số vô nghĩa. Nếu nguồn có phiên bản mới, báo cáo phải cho biết đang so sánh với phiên bản nào, chứ không thay số tham chiếu cũ trong các báo cáo lịch sử.

### 3.2. Phiếu xuất và dòng phiếu xuất

Một phiếu có mã đầu phiếu, các dòng, trạng thái ghi sổ và phiên bản nguồn. Báo cáo số lượng dựa trên dòng đủ bằng chứng đã được nguồn ghi nhận, không dựa vào số lần nhìn thấy đầu phiếu trong kết quả nối bảng.

Các thông tin tối thiểu trong bản sao học tập:

- Hệ thống nguồn, mã phiếu, số dòng và phiên bản.
- Mã dòng đơn tham chiếu, mã đối tượng và đơn vị đối soát.
- Số lượng có dấu theo loại bút toán nguồn.
- Mã sự kiện nguồn duy nhất, thời điểm hiệu lực và thời điểm ghi nhận.
- Tham chiếu sự kiện gốc nếu là bút toán điều chỉnh.

Bài không thiết kế màn hình lập phiếu xuất hay cách phân chia một đơn thành phiếu. Phiếu đã tồn tại trước khi bài toán đối soát bắt đầu.

### 3.3. Bản ghi giao nhận và liên kết đối soát

Một bản ghi giao nhận có thể tham chiếu nhiều dòng phiếu xuất. Ngược lại, dữ liệu lịch sử có thể cho thấy một dòng phiếu xuất liên hệ với nhiều bản ghi giao nhận. Quan hệ nhiều-nhiều này cần các dòng liên kết có lượng riêng để biết phần nào của mỗi chứng từ đang được đối chiếu.

Ở đây, **liên kết đối soát** chỉ ghi lại mối liên hệ đã có bằng chứng trong sổ nguồn. Nó không phải lệnh phân bổ hàng, lệnh tách đơn hoặc kế hoạch giao tiếp theo. Khi nguồn không đủ bằng chứng, báo cáo phải nêu chưa xác định được quan hệ, thay vì tự chia số lượng cho khớp tổng.

```mermaid
flowchart LR
    O["Đơn tham chiếu và phiên bản"] --> OL["Dòng tham chiếu"]
    OL --> X["Các dòng phiếu xuất đã ghi sổ"]
    X --> A["Liên kết đối soát có bằng chứng"]
    H["Các bản ghi giao nhận đã có"] --> A
    X --> R["Tham chiếu điều chỉnh nguồn"]
    H --> R
    A --> V["Báo cáo số lượng tại mốc dữ liệu"]
    F["Sổ viện phí và thanh toán riêng"] --> M["Đối chiếu trách nhiệm và tiền"]
    V -. Mã liên kết nghiệp vụ .-> M
```

Sơ đồ mô tả quan hệ dữ liệu lịch sử. Không mũi tên nào biểu thị thao tác cấp phát thực tế.

## 4. Khóa định danh, mốc dữ liệu và tính toàn vẹn

### 4.1. Khóa nguồn khác khóa lần truyền

Một phiếu được gửi lại qua tích hợp không trở thành một phiếu mới. Khóa chống trùng của bản sao đối soát có thể gồm:

`(hệ thống nguồn, mã sự kiện nguồn, phiên bản nguồn)`.

Đây là quy ước dữ liệu của bài. Mã thông điệp vận chuyển được giữ riêng để truy lỗi. Hai thông điệp khác mã nhưng cùng một sự kiện và nội dung nguồn chỉ đóng góp một lần vào tổng.

Nếu cùng khóa sự kiện và phiên bản nhưng nội dung khác nhau, đó là xung đột dữ liệu. Báo cáo ghi nhận xung đột và không công bố tổng đã khớp cho phạm vi ảnh hưởng. Không coi bản đến sau là đúng chỉ vì nó mới đến.

### 4.2. Thời điểm hiệu lực khác thời điểm nhận dữ liệu

Cần ghi rõ:

- **Thời điểm hiệu lực:** thời điểm sự kiện được nguồn xác định có hiệu lực nghiệp vụ.
- **Thời điểm ghi nhận:** thời điểm bản sao đối soát biết tới sự kiện.
- **Mốc chốt dữ liệu:** giới hạn dữ liệu dùng để tạo một phiên bản báo cáo.

Một điều chỉnh có hiệu lực trước mốc chốt nhưng đến muộn có thể làm phiên bản báo cáo mới khác phiên bản cũ. Không sửa âm thầm bản báo cáo đã phát hành. Báo cáo mới phải chỉ được sự kiện đến muộn, phạm vi thay đổi và báo cáo bị thay thế.

### 4.3. Các phép kiểm tra của mô hình

| Phép kiểm tra | Điều kiện để số tổng có ý nghĩa | Nếu không đạt |
|---|---|---|
| Đúng định danh | Cùng dòng tham chiếu, phiên bản, đối tượng và đơn vị | Ghi sai khác định danh, không tự nối theo tên gần giống |
| Không đếm trùng | Mỗi sự kiện nguồn hợp lệ đóng góp đúng một lần | Hiển thị trùng truyền hoặc xung đột khóa |
| Đủ liên kết | Tổng liên kết tới một dòng bằng lượng nguồn tương ứng trong phạm vi được đối chiếu | Nêu lượng chưa có liên kết; không tự chia bù |
| Điều chỉnh có gốc | Bút toán điều chỉnh có đối tượng gốc và bằng chứng nguồn | Tách ngoại lệ, không dùng để bù số không liên quan |
| Thống nhất đơn vị | Chỉ cộng các lượng có cùng đơn vị đối soát | Tách nhóm; không tự đổi đơn vị |
| Cùng mốc dữ liệu | Các sổ được đọc trong phạm vi thời gian và phiên bản đã công bố | Đánh dấu chưa đủ dữ liệu, không kết luận đã khớp |

Chênh lệch âm so với số tham chiếu là một cảnh báo dữ liệu cần giải thích. Chênh lệch bằng 0 cũng chưa chứng minh nghiệp vụ hợp lệ nếu thiếu định danh, bằng chứng giao nhận hoặc điều chỉnh gốc.

## 5. Sản phẩm mẫu: một dòng tham chiếu, ba bản ghi giao nhận, hai phiếu xuất

### 5.1. Dữ kiện đã có trong bản sao chỉ đọc

Bộ dữ liệu học tập gắn với `HS-2205`, lượt `LK-2205`, đơn tham chiếu `DT-2205/v1`, dòng `L1`. Mọi mã trong ca đều hư cấu. Chỉ dòng `ITEM-X`, đơn vị đối soát `U`, được xét; số tham chiếu là **12 U**.

Tại mốc dữ liệu **A**, sổ xuất và giao nhận đã có các bản ghi sau:

| Dòng nguồn | Loại sổ | Số lượng đã ghi nhận | Tham chiếu |
|---|---|---:|---|
| `PX-01/L1` | Xuất đã ghi sổ | 7 U | `DT-2205/v1/L1` |
| `PX-02/L1` | Xuất đã ghi sổ | 5 U | `DT-2205/v1/L1` |
| `GN-01/L1` | Giao nhận đã ghi nhận | 4 U | `DT-2205/v1/L1` |
| `GN-02/L1` | Giao nhận đã ghi nhận | 6 U | `DT-2205/v1/L1` |
| `GN-03/L1` | Giao nhận đã ghi nhận | 2 U | `DT-2205/v1/L1` |

Nguồn còn cung cấp bốn liên kết đối soát đã xác nhận:

| Liên kết | Dòng phiếu xuất | Dòng giao nhận | Lượng liên kết |
|---|---|---|---:|
| `LKDS-01` | `PX-01/L1` | `GN-01/L1` | 4 U |
| `LKDS-02` | `PX-01/L1` | `GN-02/L1` | 3 U |
| `LKDS-03` | `PX-02/L1` | `GN-02/L1` | 3 U |
| `LKDS-04` | `PX-02/L1` | `GN-03/L1` | 2 U |

Đọc theo hàng phiếu xuất:

- `PX-01/L1`: 4 + 3 = 7 U.
- `PX-02/L1`: 3 + 2 = 5 U.

Đọc theo bản ghi giao nhận:

- `GN-01/L1`: 4 U từ một dòng phiếu.
- `GN-02/L1`: 3 + 3 = 6 U từ hai dòng phiếu.
- `GN-03/L1`: 2 U từ một dòng phiếu.

Tổng xuất = 7 + 5 = **12 U**. Tổng giao nhận = 4 + 6 + 2 = **12 U**. Tổng lượng liên kết = 4 + 3 + 3 + 2 = **12 U**. Ba tổng cùng bằng số tham chiếu 12 U tại mốc A và mọi liên kết đều có bằng chứng trong dữ liệu ca.

### 5.2. Sai số do nối bảng

Nếu nối dòng phiếu xuất với bảng liên kết rồi cộng lại cột lượng đầu dòng phiếu, `PX-01/L1` xuất hiện hai lần và `PX-02/L1` cũng xuất hiện hai lần. Tổng sai sẽ là:

`7 + 7 + 5 + 5 = 24 U`.

Tương tự, tổng lượng giao nhận sau phép nối bị nhân thành:

`4 + 6 + 6 + 2 = 18 U`.

Báo cáo đúng tổng hợp từng sổ tại cấp dòng nguồn duy nhất, rồi đối chiếu với tổng lượng liên kết. Không dùng `SUM(DISTINCT số_lượng)` để chữa lỗi: hai dòng nguồn khác nhau có thể cùng số lượng và vẫn phải được tính đủ. Khử trùng theo khóa sự kiện, không khử theo giá trị số.

### 5.3. Bản tin gửi lặp

Sự kiện nguồn `EV-PX02-v1` của `PX-02/L1` xuất hiện trong hai thông điệp tích hợp khác nhau, nội dung giống hệt. Bản sao nhận hai thông điệp nhưng chỉ có một sự kiện xuất 5 U. Vì thế kết quả vẫn là 12 U, không thành 17 U.

Một báo cáo giải thích được phải cho thấy số thông điệp đã nhận, số sự kiện duy nhất được tính và lý do thông điệp lặp không đóng góp thêm. Không xóa hết dấu vết thông điệp lặp, vì dấu vết đó hữu ích khi kiểm tra tích hợp.

## 6. Điều chỉnh có lưu vết: phân biệt ba loại số ròng

Tại mốc **B**, sau mốc A, bản sao đã nhận một nhóm sự kiện điều chỉnh từ nguồn. Nhóm `DC-01` có tham chiếu rõ tới `LKDS-03`, `PX-02/L1` và `GN-02/L1`:

| Bút toán nguồn đã có | Sổ chịu tác động | Lượng có dấu | Ý nghĩa trong bài |
|---|---|---:|---|
| `DC-01-X` | Xuất | -1 U | Bút toán nguồn làm giảm lượng xuất ròng của `PX-02/L1` |
| `DC-01-G` | Giao nhận | -1 U | Bút toán nguồn làm giảm lượng giao nhận ròng của `GN-02/L1` |
| `DC-01-LK` | Liên kết đối soát | -1 U | Điều chỉnh đúng quan hệ `PX-02/L1` ↔ `GN-02/L1` |

Dữ kiện chỉ xác nhận các bút toán lịch sử đã tồn tại và được liên kết; bài không mô tả cách nhận lại, xử lý, tái sử dụng hay cấp lại thuốc. Các dòng gốc vẫn giữ nguyên. Mỗi bút toán âm có khóa riêng, lý do nguồn, người ghi nhận tại nguồn và tham chiếu gốc.

Theo quy ước của ca:

- **Xuất ròng** = tổng bút toán xuất có dấu thuộc phạm vi.
- **Giao nhận ròng** = tổng bút toán giao nhận có dấu thuộc phạm vi.
- **Liên kết ròng** = tổng lượng liên kết có dấu thuộc phạm vi.
- **Chênh lệch với tham chiếu** = số tham chiếu của phiên bản đang xét − giao nhận ròng.

Tại mốc B:

| Chỉ tiêu | Phép tính | Kết quả |
|---|---|---:|
| Xuất ròng | 7 + 5 − 1 | 11 U |
| Giao nhận ròng | 4 + 6 + 2 − 1 | 11 U |
| Liên kết ròng | 4 + 3 + 3 + 2 − 1 | 11 U |
| Chênh lệch giữa xuất ròng và giao nhận ròng | 11 − 11 | 0 U |
| Chênh lệch với số tham chiếu | 12 − 11 | 1 U |

Vì vậy, kết luận là: **các sổ đã khớp nội bộ ở 11 U ròng, nhưng còn chênh 1 U so với số tham chiếu 12 U của phiên bản v1**. Không đặt nhãn “còn được cấp 1 U”, không tự lập giao nhận mới và không đổi số tham chiếu thành 11 U cho đẹp báo cáo.

Hai kết luận “khớp giữa các sổ” và “bằng số tham chiếu” phải là hai cột riêng. Một nhãn chung “hoàn tất” sẽ che mất khác biệt này.

### Khi các sự kiện điều chỉnh đến không đồng thời

Giả sử bản sao đã biết `DC-01-G` nhưng chưa nhận `DC-01-X`. Tạm thời xuất ròng là 12 U, giao nhận ròng là 11 U. Báo cáo ghi chênh giữa các sổ 1 U và tình trạng thiếu thành phần nhóm điều chỉnh theo dữ liệu đang có. Không tự tạo bút toán âm cho sổ xuất để cân số.

Khi sự kiện còn thiếu đến, một phiên bản báo cáo mới được tính lại và liên kết với phiên bản trước. Báo cáo cũ vẫn phản ánh đúng điều đã biết ở mốc cũ.

## 7. Tách trạng thái đối soát khỏi trạng thái nguồn

Trạng thái đối soát do báo cáo suy ra không được ghi ngược thành trạng thái đơn hoặc trạng thái cấp phát. Có thể dùng các chiều độc lập sau trong bài:

| Chiều trạng thái báo cáo | Ví dụ giá trị | Trả lời câu hỏi |
|---|---|---|
| Độ đầy đủ dữ liệu | Đủ phạm vi / Thiếu liên kết / Xung đột nguồn | Có đủ cơ sở tính tổng đáng tin cậy không? |
| Khớp giữa các sổ | Khớp / Lệch / Chưa kết luận | Xuất, giao nhận và liên kết ròng có phù hợp nhau không? |
| So với tham chiếu | Bằng / Thấp hơn / Cao hơn / Chưa so được | Giao nhận ròng lệch bao nhiêu so với dòng tham chiếu? |
| Đối soát viện phí | Khớp / Lệch / Chờ chứng từ nguồn | Giá trị và phần chịu có đúng bộ dữ kiện không? |
| Thanh toán | Đã thu đủ / Còn phải thu / Có khoản hoàn chưa hoàn tất | Tiền thực tế đang ở trạng thái nào? |

Tại mốc B của ca: đủ dữ liệu đối soát số lượng; các sổ số lượng khớp; thấp hơn tham chiếu 1 U. Các trạng thái viện phí, thanh toán và mức đầy đủ mã chứng từ tiền chỉ kết luận được theo sổ tài chính tương ứng ở các mục sau.

Không suy “đơn đã hoàn tất” từ việc có một phiếu xuất mang trạng thái hoàn tất. Cũng không suy “đã giao đủ” từ việc đã thu đủ tiền. Mỗi trạng thái phải nói rõ đối tượng, phạm vi và thời điểm của nó.

## 8. Viện phí và phần từng bên chịu

### 8.1. Quy ước tài chính riêng của ca

Sổ tài chính giả lập ở mốc B đã có các dữ kiện:

- Giá trị ghi nhận ban đầu: 12 U × 20.000 đồng/U = **240.000 đồng**.
- Bút toán giảm giá trị liên kết `DC-01`: 1 U × 20.000 đồng/U = **20.000 đồng**.
- Thỏa thuận giả lập trong dữ liệu: người bệnh chịu 40%, bên chi trả giả lập `BH-GIA-LAP` chịu 60% trên cả giá trị ban đầu và điều chỉnh.
- Người bệnh đã nộp 96.000 đồng; bên chi trả đã chuyển 100.000 đồng.
- Sau bút toán giảm giá trị, sổ tiền đã xác nhận hoàn 8.000 đồng cho người bệnh.
- Phần giảm 12.000 đồng của bên chi trả được ghi giảm phải thu; trong ca này không có khoản hoàn tiền mặt cho bên đó.

Tỷ lệ 40%/60% và giá trị đơn vị chỉ là dữ kiện bài tập, không phải chính sách bảo hiểm, giá thuốc hay quy tắc pháp lý thực tế. Không suy điều kiện hưởng từ việc một người có mã bảo hiểm.

### 8.2. Trách nhiệm chi trả không bằng tiền đã nhận

| Bên chịu | Ban đầu | Giảm theo điều chỉnh | Trách nhiệm ròng |
|---|---:|---:|---:|
| Người bệnh | 96.000 | 8.000 | 88.000 |
| `BH-GIA-LAP` | 144.000 | 12.000 | 132.000 |
| **Tổng** | **240.000** | **20.000** | **220.000** |

Đối chiếu sổ tiền và công nợ:

| Chỉ tiêu | Phép tính | Giá trị đồng |
|---|---|---:|
| Tiền ròng người bệnh | 96.000 − 8.000 | 88.000 |
| Tiền bên chi trả đã chuyển | Theo chứng từ nhận tiền | 100.000 |
| Phải thu bên chi trả còn lại | 132.000 − 100.000 | 32.000 |
| Tổng tiền đã nhận trước hoàn | 96.000 + 100.000 | 196.000 |
| Tổng tiền ròng sau hoàn | 196.000 − 8.000 | 188.000 |
| Giá trị ròng phải thu | 240.000 − 20.000 | 220.000 |

Kiểm chứng: **188.000 đồng tiền ròng + 32.000 đồng công nợ = 220.000 đồng giá trị ròng**. Các số đều cùng một phạm vi chứng từ, không có khoản tạm ứng hoặc điều chỉnh ngoài ca.

Bút toán giảm giá trị 20.000 đồng không có nghĩa là đã hoàn ra 20.000 đồng tiền mặt. Trong ca, chỉ 8.000 đồng đã thực hoàn; 12.000 đồng còn lại làm giảm khoản bên chi trả chưa thanh toán. Nếu chỉ có quyết định hoàn mà chưa có chứng từ tiền hoàn, báo cáo phải thể hiện khoản phải hoàn còn mở, không ghi như tiền đã ra.

### 8.3. Liên kết tài chính tránh thu trùng qua nhiều lần giao

Một bản ghi giao nhận không mặc nhiên tạo một khoản thu mới. Báo cáo tài chính dùng mã dòng giá trị và mã sự kiện tiền riêng. Quan hệ từ nhiều giao nhận tới cùng một dòng giá trị là đường truy vết, không phải lý do nhân giá trị lên theo số lần giao.

Trong ca này, 240.000 đồng là giá trị ban đầu của toàn dòng tham chiếu, không phải 240.000 đồng cho từng `GN-01`, `GN-02`, `GN-03`. Khi xem riêng một lần giao, màn hình có thể hiển thị phần giá trị đã được nguồn liên kết, nhưng tổng theo đầu đơn phải trở lại đúng sổ giá trị duy nhất.

Việc hủy dịch vụ đã thu tiền trong một quy trình khác cũng cần đối chiếu riêng quyết định hủy, bút toán giảm giá trị và chứng từ hoàn. Không dùng trạng thái hủy lịch hẹn hoặc hủy một giao nhận để tự suy rằng tiền đã được hoàn.

## 9. Ngoại lệ cần được trình bày như sai khác dữ liệu

| Tình huống trong bản sao chỉ đọc | Kết luận được phép đưa ra | Điều không được tự suy hoặc tự thực hiện |
|---|---|---|
| Có phiếu xuất nhưng chưa có giao nhận liên quan tại mốc chốt | Có lượng xuất chưa đối chiếu được với giao nhận | Đã giao hoặc cần giao ngay |
| Có giao nhận nhưng không thấy phiếu nguồn | Thiếu chứng từ nguồn hoặc thiếu tích hợp cần xác minh | Tạo phiếu bù hoặc gắn vào phiếu gần nhất |
| Tổng lượng bằng nhau nhưng thiếu bảng liên kết | Tổng số học trùng nhau, chưa chứng minh quan hệ từng dòng | Tự chia lượng theo tỷ lệ để làm khớp |
| Sự kiện âm không chỉ được sự kiện gốc | Điều chỉnh chưa đủ dấu vết trong phạm vi báo cáo | Trừ vào bất kỳ dòng cùng mã nào còn số lượng |
| Cùng số phiếu nhưng khác hệ thống nguồn | Chưa đủ căn cứ coi là một phiếu | Khử trùng chỉ theo chuỗi số phiếu |
| Cùng khóa nguồn, cùng phiên bản, khác lượng | Xung đột nội dung nguồn | Chọn bản có lượng nhỏ hơn để tránh cảnh báo |
| Một nguồn dùng `U`, nguồn khác dùng đơn vị chưa xác minh | Chưa thể cộng hoặc so trực tiếp | Quy đổi ngầm dựa vào tên hoặc hình thức đóng gói |
| Hai tiến trình đối soát cùng xử lý một thông điệp | Kết quả tổng cần bảo đảm chỉ một đóng góp cho cùng khóa sự kiện | Cộng cả hai kết quả vì có hai lần xử lý |
| Phiên bản báo cáo cũ được tải lại sau khi đã có điều chỉnh | Đó là ảnh chụp dữ liệu cũ, cần hiện mốc và trạng thái thay thế | Coi số cũ là số hiện tại |
| Người bệnh có hai lịch hẹn trùng nhưng chỉ một lượt liên quan đến đơn | Ngoại lệ lịch hẹn thuộc luồng riêng, giữ đúng lượt đã có bằng chứng | Nhân đôi đơn, giao nhận hoặc viện phí theo số lịch hẹn |

Nếu cần người có thẩm quyền xác minh dữ liệu nguồn, đối soát tạo danh sách ngoại lệ với mã và bằng chứng tối thiểu. Bài này không gửi yêu cầu ra ngoài và không can thiệp sổ nguồn.

## 10. Quyền truy cập và dấu vết giải trình

Đối soát nhiều chứng từ có thể làm lộ toàn bộ hành trình của một người nếu các vai trò đều được xem mọi thứ. Mô hình học tập phân quyền theo mục đích:

| Vai trò giả lập | Dữ liệu cần xem | Giới hạn trong bài |
|---|---|---|
| Người đối soát số lượng | Mã tham chiếu, mã dòng, đơn vị trừu tượng, số lượng, liên kết, mốc dữ liệu | Không xem nội dung kết quả hoặc thông tin lâm sàng không cần thiết |
| Người đối soát viện phí | Mã dòng giá trị, phần mỗi bên chịu, nhận tiền, công nợ, hoàn tiền | Không sửa đơn hoặc biến động xuất qua công cụ báo cáo |
| Người kiểm tra độc lập | Chuỗi phiên bản, bằng chứng nguồn, lịch sử thay đổi báo cáo theo phạm vi được cấp | Quyền đọc có phạm vi, không mặc nhiên là quyền sửa dữ liệu nguồn |
| Người xem phần cá nhân | Phần giao nhận và tài chính được phép công bố cho đúng chủ thể | Không xem chứng từ của người khác hoặc toàn bộ dữ liệu nội bộ |

Khi xuất báo cáo, nhật ký tối thiểu của mô hình ghi người hoặc tiến trình tạo, vai trò, phạm vi, mốc dữ liệu, phiên bản quy tắc, phiên bản báo cáo và lý do tạo lại. Dấu vết xem và xuất dữ liệu cũng cần gắn đúng người sử dụng theo thiết kế được phê duyệt của bài toán.

Điều chỉnh một liên kết đối soát sai phải có phiên bản mới, lý do, bằng chứng nguồn và người xác nhận theo phân quyền giả lập. Bản liên kết cũ không bị xóa khỏi lịch sử. Quyền xác nhận dữ liệu báo cáo không mở rộng thành quyền cấp phát, sửa đơn hay quyết định chuyên môn.

## 11. Đầu ra báo cáo đủ để kiểm tra lại

Một báo cáo chỉ hiện “đã giao 11 U” chưa đủ. Đầu ra cho ca ở mốc B cần tối thiểu:

1. `HS-2205`, `LK-2205`, `DT-2205/v1/L1`, `ITEM-X`, đơn vị `U`, số tham chiếu 12 U.
2. Hai dòng phiếu xuất, ba dòng giao nhận, bốn liên kết gốc và nhóm điều chỉnh `DC-01` với tham chiếu gốc.
3. Số gộp trước điều chỉnh và số ròng sau điều chỉnh; không chỉ hiện số ròng.
4. Xuất ròng 11 U, giao nhận ròng 11 U, liên kết ròng 11 U; chênh giữa các sổ 0 U; chênh với tham chiếu 1 U.
5. Giá trị ròng 220.000 đồng; người bệnh chịu ròng 88.000 đồng; bên chi trả chịu ròng 132.000 đồng.
6. Tiền ròng đã nhận 188.000 đồng và phải thu còn lại 32.000 đồng, kèm bằng chứng hoàn 8.000 đồng được sổ tiền xác nhận. Khi nghiệm thu truy vết từng chứng từ, phải có mã nguồn thực tế; phần dữ liệu trình bày trong bài chưa cung cấp mã này nên không tự đặt mã thay thế.
7. Các thông điệp trùng không đóng góp thêm; mọi ngoại lệ chưa giải quyết được nêu rõ, không bị che bằng tổng bù trừ.
8. Mốc dữ liệu, phiên bản báo cáo và giới hạn kết luận: đây là báo cáo đối soát lịch sử, không xác nhận điều kiện chuyên môn hay cho phép thực hiện một lần cấp tiếp theo.

Nếu một điều kiện định danh hoặc đầy đủ dữ liệu chưa đạt, báo cáo vẫn có thể hiện số tạm tính cho phần đã xác minh, nhưng phải ghi rõ phạm vi bị loại và không dùng nhãn “toàn bộ đã khớp”.

### 11.1. Bản kết quả hoàn chỉnh trong phạm vi dữ kiện ca

Luồng phân tích đầu-cuối là: chốt bản sao A → nhận diện sự kiện duy nhất → kiểm tra bốn liên kết nguồn → giữ bản kết quả A → đọc nhóm điều chỉnh và sổ tiền tại B → tạo bản kết quả B có liên hệ với bản A. Không bước nào ghi ngược vào đơn, phiếu xuất hoặc giao nhận.

| Trường của bản kết quả B | Giá trị được phép công bố theo ca | Bằng chứng hoặc giới hạn |
|---|---|---|
| Phạm vi | `HS-2205` / `LK-2205` / `DT-2205/v1/L1` / `ITEM-X` / `U` | Chỉ dòng và phiên bản đã nêu; không mở rộng sang lịch hẹn hay kết quả |
| Dữ liệu nền mốc A | Xuất 12 U; giao nhận 12 U; liên kết 12 U | Hai dòng xuất, ba dòng giao nhận, bốn liên kết trong mục 5 |
| Thay đổi tới mốc B | `DC-01-X`, `DC-01-G`, `DC-01-LK`, mỗi sự kiện -1 U | Cùng nhóm `DC-01`, đúng liên kết `LKDS-03` và các dòng gốc |
| Ba số ròng tại B | Xuất 11 U; giao nhận 11 U; liên kết 11 U | Dòng gốc giữ nguyên, chỉ cộng thêm sự kiện điều chỉnh có dấu |
| Khớp giữa các sổ | Khớp; chênh xuất − giao nhận = 0 U | Các dòng liên kết ròng cũng khớp: xuất 7 và 4 U; giao nhận 4, 5 và 2 U |
| So với tham chiếu | Thấp hơn 1 U; số tham chiếu vẫn là 12 U | Không diễn dịch thành quyền hoặc kế hoạch cấp thêm |
| Giá trị và phần chịu | Ròng 220.000 đồng; người bệnh 88.000; bên chi trả 132.000 | Chỉ tỷ lệ giả lập 40%/60% trong ca |
| Tiền và công nợ | Tiền ròng 188.000 đồng; phải thu bên chi trả 32.000 đồng | 188.000 + 32.000 = 220.000; khoản hoàn thực tế 8.000 đã được sổ tiền xác nhận |
| Truy vết tiền hoàn | Có xác nhận giá trị hoàn; chưa nêu mã chứng từ trong đề | Chưa kiểm chứng liên kết tới một mã chứng từ tiền cụ thể; không gắn nhãn đủ truy vết chứng từ tiền |
| Phiên bản và quyền | Mốc B, kế tiếp bản kết quả A; phạm vi đọc theo vai trò | Phiên bản quy tắc và người tạo do hệ thống báo cáo ghi khi tạo, không bịa thành dữ kiện lịch sử |

Các cột tiền và công nợ đã kiểm chứng được về số học theo ca; mức đầy đủ mã chứng từ tiền là một đánh giá riêng. Không để thiếu mã tiền làm mất các kết quả số lượng đã có bằng chứng, cũng không lấy số lượng đã khớp để che thiếu sót truy vết tiền.

### 11.2. Các quyết định thiết kế và lý do

| Quyết định | Vì sao chọn | Bằng chứng kiểm thử |
|---|---|---|
| Giữ ba sổ và bảng liên kết ở đúng cấp dòng | Quan hệ nhiều-nhiều làm lặp đầu dòng khi nối bảng | Mốc A phải ra 12 U, không phải 24 U hoặc 18 U |
| Tách khóa sự kiện khỏi mã thông điệp | Gửi lại cùng nội dung không làm tăng sự kiện nghiệp vụ | Hai thông điệp của `EV-PX02-v1` chỉ đóng góp một lần 5 U |
| Giữ điều chỉnh có gốc và kết quả theo mốc | Cần giải thích được vì sao A khác B mà không sửa lịch sử | Bốn liên kết gốc vẫn còn; `DC-01-LK` chỉ giảm đúng `LKDS-03` |
| Tách trạng thái số lượng, tài chính và truy vết | Một chiều khớp không đủ để kết luận các chiều khác hoặc trạng thái đơn | B có ba số ròng 11 U nhưng tham chiếu 12 U; tiền ròng 188.000 vẫn còn công nợ 32.000 |

### 11.3. Tiêu chí chấp nhận và nhánh ngoại lệ

| Mã | Given: dữ kiện đã có | When: thao tác phân tích báo cáo | Then: kết quả cần đạt |
|---|---|---|---|
| AC-01 | Bản sao A có đủ chứng từ và bốn liên kết đúng mục 5 | Tổng hợp riêng từng sổ tại cấp dòng duy nhất | Ba tổng là 12 U và mỗi dòng được đối chiếu đủ; không cộng đầu dòng sau phép nối |
| AC-02 | Hai thông điệp có cùng khóa `EV-PX02-v1` và nội dung giống nhau | Nhận diện các sự kiện duy nhất | Tổng xuất vẫn 12 U; giữ dấu vết hai lần truyền và một đóng góp 5 U |
| AC-03 | Đủ ba điều chỉnh của `DC-01` tại B | Tính số ròng và so với v1 | Ba sổ đều 11 U; chênh nội bộ 0 U; chênh với tham chiếu 1 U, không đổi v1 |
| AC-04 | Ảnh chụp ngoại lệ mới chỉ có `DC-01-G`, chưa có `DC-01-X` và `DC-01-LK` | Tạo báo cáo theo dữ liệu đã nhận | Xuất 12 U, giao nhận 11 U, liên kết 12 U; nêu nhóm thiếu thành phần và không xác nhận khớp nội bộ |
| AC-05 | Có các giá trị và xác nhận tiền hoàn tại mục 8, chưa cung cấp mã chứng từ tiền | Đối chiếu giá trị, tiền và khả năng truy vết | Số học 188.000 + 32.000 = 220.000 khớp; thiếu mã vẫn hiển thị, không tự tạo chứng từ hoàn hoặc mã nguồn |
| AC-06 | Vai trò đối soát số lượng chỉ được đọc trường cần thiết | Tạo hoặc xuất báo cáo theo phạm vi vai trò | Không xuất nội dung kết quả hay thông tin chuyên môn; không phát sinh thao tác sửa đơn, cấp phát hoặc sửa sổ nguồn |

Nhánh AC-04 độc lập với mốc B đầy đủ. Sau khi các thành phần còn thiếu xuất hiện trong bản sao, tạo bản kết quả mới và ghi lý do thay thế; không sửa số của ảnh chụp ngoại lệ cũ. Nếu cùng khóa và phiên bản nhưng nội dung khác nhau, tách xung đột ra khỏi phần có thể xác minh và không công bố tổng “đã khớp” cho phạm vi bị ảnh hưởng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Cộng cột lượng phiếu sau phép nối với liên kết, ra 24 U tại A | Một dòng phiếu có nhiều liên kết nên bị nhân bản; báo cáo thổi phồng lượng | Tổng hợp tại khóa dòng nguồn duy nhất trước; đối chiếu 7 + 5 = 12 U với tổng liên kết 12 U |
| Dùng `SUM(DISTINCT số_lượng)` để chữa trùng | Hai sự kiện thật có cùng giá trị sẽ bị gộp mất; báo cáo thiếu lượng | Khử trùng bằng hệ thống nguồn + sự kiện + phiên bản, không theo trị số |
| Coi hai mã thông điệp là hai lần xuất, hoặc coi cùng khóa khác nội dung là gửi lặp vô hại | Nhầm lớp vận chuyển với lớp sự kiện; có thể tăng tổng hoặc che xung đột | So cả khóa lẫn nội dung: cùng nội dung chỉ tính một lần; khác nội dung giữ hai bằng chứng và nêu xung đột |
| Ghi đè lượng gốc của `PX-02/L1` thành 4 U sau điều chỉnh | Mất dấu 5 U gốc và lý do thay đổi; không tái hiện được mốc A | Giữ 5 U gốc cùng bút toán -1 U có tham chiếu; hiển thị 4 U là số ròng tại B |
| Gắn “hoàn tất” cho đơn khi ba sổ đều 11 U | Trộn trạng thái báo cáo với trạng thái nguồn và bỏ qua tham chiếu 12 U | Tách “khớp giữa các sổ” và “thấp hơn tham chiếu 1 U”; báo cáo không xác nhận quyền thực hiện bước tiếp theo |
| Ghi hoàn tiền mặt 20.000 đồng vì giá trị giảm 20.000 đồng | Nhầm giảm nghĩa vụ với tiền thực ra; tiền và công nợ bị sai | Theo chứng từ tiền: hoàn người bệnh 8.000; giảm phải thu bên chi trả 12.000; giữ phương trình 188.000 + 32.000 = 220.000 |
| Tự tạo điều chỉnh sổ xuất khi mới nhận điều chỉnh giao nhận | Muốn ép tổng khớp làm mất tính chỉ đọc và che dữ liệu đến muộn | Ghi rõ xuất 12 U, giao nhận 11 U và nhóm chưa đủ; chỉ lập phiên bản báo cáo mới khi bằng chứng nguồn đến |
| Cho người đối soát số lượng tải cả kết quả và toàn bộ hồ sơ | Lấy tiện ích truy vết làm lý do mở rộng truy cập; lộ dữ liệu không cần thiết | Chỉ xuất mã, lượng, liên kết và mốc được cấp quyền; ghi nhật ký xuất theo người dùng và phạm vi |

## Bài thực hành

Năm bài độc lập dưới đây là bài đọc dữ liệu giả lập chỉ đọc, không cộng gộp thành một ca mới và không tạo lệnh nghiệp vụ. Mỗi bài nêu đủ dữ kiện để giải riêng; `U` vẫn là đơn vị đối soát trừu tượng.

### Bài 1. Tổng hợp tại đúng cấp dữ liệu

**Đầu vào:** Trong ảnh chụp A, cùng một dòng tham chiếu 12 U có `PX-01/L1 = 7 U` và `PX-02/L1 = 5 U`. Bốn liên kết tới các bản ghi giao nhận lần lượt mang lượng 4, 3, 3, 2 U; hai liên kết đầu thuộc `PX-01/L1`, hai liên kết sau thuộc `PX-02/L1`. Các dòng xuất có sự kiện riêng trong cùng hệ thống nguồn và cùng phiên bản v1, không có điều chỉnh.

**Đầu ra:** Lập bảng gồm tổng xuất đúng, tổng liên kết, tổng xuất sai khi cộng cột đầu dòng sau nối và nguyên nhân. Nêu khóa tổng hợp/chống trùng cần giữ nếu hai sự kiện khác nhau tình cờ có cùng lượng.

### Bài 2. Thiết kế cột kết luận không vượt bằng chứng

**Đầu vào:** Một ảnh chụp B đầy đủ có dòng `DT-2205/v1/L1`, số tham chiếu 12 U; xuất ròng, giao nhận ròng và liên kết ròng cùng 11 U, các liên kết từng dòng đã được xác minh. Một người đề nghị hiển thị duy nhất “đơn đã hoàn tất” hoặc “còn được cấp 1 U”. Không có dữ liệu trạng thái chuyên môn hay quyền thực hiện nghiệp vụ trong bản sao.

**Đầu ra:** Viết một hàng báo cáo gồm hai cột trạng thái đối soát độc lập và giá trị chênh phù hợp. Giải thích vì sao phải loại cả hai nhãn đề xuất, đồng thời giữ nguyên tham chiếu v1.

### Bài 3. Điều chỉnh đến không đồng thời

**Đầu vào:** Một ảnh chụp độc lập có xuất gốc, giao nhận gốc và liên kết gốc đều 12 U. Nhóm `DC-01` được nguồn mô tả có ba thành phần liên quan X/G/LK; bản sao mới chỉ nhận `DC-01-G = -1 U`, còn X và LK chưa đến. Không có điều chỉnh khác hoặc xung đột định danh.

**Đầu ra:** Tính ba tổng hiện biết, chênh xuất − giao nhận và trạng thái đầy đủ nhóm. Viết hai tiêu chí chấp nhận: một cho ảnh chụp hiện tại, một cho trường hợp sau đó nhận đủ X và LK, mỗi bút toán -1 U có gốc hợp lệ. Không sửa sổ nguồn hoặc ghi đè ảnh chụp cũ.

### Bài 4. Xử lý xung đột khóa nguồn

**Đầu vào:** Hai thông điệp có mã vận chuyển khác nhau nhưng cùng hệ thống nguồn, cùng sự kiện `EV-PX02-v1`, cùng phiên bản v1. Một thông điệp ghi 5 U, thông điệp kia ghi 6 U cho cùng dòng nguồn. Chưa có bằng chứng giải quyết xung đột.

**Đầu ra:** Phân loại tình huống so với gửi lặp giống hệt; liệt kê tối thiểu bốn thông tin trong bản ghi ngoại lệ và kết luận nào bị chặn. Nêu vì sao không cộng 11 U, chọn 5 U hoặc chọn bản đến sau để tự chốt tổng.

### Bài 5. Đối chiếu phần chịu, tiền và công nợ

**Đầu vào:** Trong một bộ sổ độc lập, giá trị ban đầu 240.000 đồng, giảm 20.000 đồng. Người bệnh chịu 40%, bên chi trả giả lập chịu 60% trên cả hai giá trị. Người bệnh đã nộp 96.000 đồng, bên chi trả đã chuyển 100.000 đồng; sổ tiền xác nhận hoàn người bệnh 8.000 đồng, phần giảm của bên chi trả chỉ giảm phải thu. Không có khoản khác. Đề chưa cung cấp mã chứng từ hoàn.

**Đầu ra:** Lập bảng phần chịu ròng từng bên, tiền ròng nhận từ từng bên, công nợ còn lại và phương trình kiểm tra tổng. Giải thích khoản giảm 20.000 đồng so với tiền hoàn 8.000 đồng; ghi rõ giới hạn kiểm chứng mã chứng từ, không tự đặt mã.

<details>
<summary>Đáp án gợi ý bài thực hành</summary>

1. **Bài 1:** Bảng kết quả:

   | Chỉ tiêu | Phép tính | Kết quả |
   |---|---|---:|
   | Tổng xuất đúng | 7 + 5 | 12 U |
   | Tổng liên kết | 4 + 3 + 3 + 2 | 12 U |
   | Tổng xuất sai sau nối | 7 + 7 + 5 + 5 | 24 U |

   Tổng sai vì mỗi dòng xuất bị lặp hai lần. Giữ khóa dòng phiếu và phiên bản để tổng hợp, cùng khóa `(hệ thống nguồn, mã sự kiện nguồn, phiên bản)` để nhận diện sự kiện duy nhất. Hai sự kiện khác nhau cùng lượng vẫn tính đủ, nên không khử theo trị số.
2. **Bài 2:** Cột “Khớp giữa các sổ” = **Khớp**, chênh xuất − giao nhận **0 U**; cột “So với tham chiếu” = **Thấp hơn 1 U**, vì 12 − 11 = 1 U. Có thể ghi thêm đủ dữ liệu theo phạm vi đã xác minh. Cả hai nhãn đề xuất đều vượt chứng cứ: báo cáo không có căn cứ xác nhận trạng thái đơn hoặc quyền thực hiện một lần tiếp theo. Giữ 12 U của v1 để không xóa mất chênh lệch lịch sử.
3. **Bài 3:** Xuất **12 U**, giao nhận **11 U**, liên kết **12 U**; chênh xuất − giao nhận **1 U**. Nhóm đang thiếu X và LK nên không xác nhận khớp nội bộ. Tiêu chí hiện tại: Given chỉ G đã đến, When tạo báo cáo, Then hiện ba tổng trên và thiếu thành phần, không sinh điều chỉnh bù. Tiêu chí sau: Given đã nhận đủ X/LK mỗi bút toán -1 U đúng gốc, When tính lại, Then bản mới có ba tổng **11 U**, giữ nguyên bản cũ và lý do thay thế. Hai bản mô tả hai mốc biết dữ liệu khác nhau.
4. **Bài 4:** Đây là **xung đột nội dung nguồn**, không phải gửi lặp giống hệt. Ngoại lệ cần khóa nguồn và phiên bản; hai mã thông điệp; hai nội dung lượng 5/6 U; dòng tham chiếu và đơn vị; mốc nhận và phạm vi báo cáo ảnh hưởng. Lưu cả hai bằng chứng, ghi đang chờ xác minh và chặn kết luận tổng đã khớp của phạm vi này. Cộng 11 U đếm một sự kiện thành hai; chọn 5 U hoặc bản đến sau đều là quyết định không có bằng chứng.
5. **Bài 5:** Bảng kết quả, đơn vị đồng:

   | Bên chịu | Phần chịu ròng | Tiền ròng đã nhận | Còn phải thu |
   |---|---:|---:|---:|
   | Người bệnh | 88.000 | 96.000 − 8.000 = 88.000 | 0 |
   | Bên chi trả giả lập | 132.000 | 100.000 | 32.000 |
   | Tổng | 220.000 | 188.000 | 32.000 |

   Phương trình kiểm tra: **188.000 + 32.000 = 220.000**. Giảm giá trị gồm 8.000 phần người bệnh và 12.000 giảm phải thu bên chi trả, nên không phải hoàn tiền mặt cả 20.000. Số học khớp theo dữ kiện nhưng chưa kiểm chứng được liên kết mã chứng từ hoàn vì đề không cung cấp mã.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lịch hẹn hoặc một phiếu xuất mang trạng thái hoàn tất không chứng minh toàn bộ đơn đã hoàn tất?
2. Nếu hai sổ cùng bằng 12 U nhưng không có bằng chứng liên kết từng dòng, báo cáo được kết luận đến mức nào?
3. Thời điểm hiệu lực và thời điểm bản sao nhận sự kiện trả lời hai câu hỏi nào khác nhau?
4. Có được cộng một dòng dùng `U` với dòng dùng đơn vị chưa xác minh nếu chúng có cùng mã đối tượng không? Vì sao?
5. Dấu vết nguồn gốc phiên bản báo cáo và nhật ký ai đã xem/xuất báo cáo phục vụ hai mục đích nào khác nhau?
6. Khi một quy trình khác gộp hồ sơ trùng hoặc thay phiên bản kết quả, báo cáo này cần giữ gì và không được tự thay đổi gì?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Lịch hẹn chỉ thể hiện kế hoạch; trạng thái một phiếu chỉ nói về phiếu đó. Đơn còn phụ thuộc dòng, phiên bản, nhiều sự kiện và các trạng thái nguồn riêng, nên không suy trạng thái toàn bộ từ một chứng từ con.
2. Chỉ nói được hai tổng số học bằng nhau theo mốc đã chọn; **chưa chứng minh khớp từng dòng**. Thiếu liên kết có thể che bù trừ sai đối tượng, vì vậy cần hiện thiếu bằng chứng thay vì tự tạo quan hệ.
3. Hiệu lực cho biết sự kiện tác động vào thời điểm nghiệp vụ nào; thời điểm nhận cho biết bản sao đã biết sự kiện từ khi nào. Tách hai mốc giúp giải thích điều chỉnh đến muộn và tái hiện đúng điều đã biết ở mỗi bản báo cáo.
4. Không. Cùng mã đối tượng chưa chứng minh cùng đơn vị; cộng trực tiếp tạo tổng không có nghĩa. Tách nhóm đơn vị và nêu chưa so được, không suy quy đổi từ tên hay hình thức.
5. Nguồn gốc phiên bản giải thích dữ liệu và hoạt động nào tạo nên bản báo cáo; nhật ký truy cập giải thích ai đã xem hoặc xuất dữ liệu, trong phạm vi và kết quả truy cập nào. Chúng bổ trợ nhau, không thay thế nhau và không cần cấp mọi vai trò quyền xem toàn bộ nhật ký.
6. Giữ mã nguồn, phiên bản và liên kết định danh đã được người có thẩm quyền phê duyệt; giữ chuỗi phiên bản kết quả nếu có tham chiếu trong phạm vi được phép. Không tự gộp theo tên, sửa đơn, đổi phiếu/giao nhận, nhân tiền hay ghi đè báo cáo cũ chỉ vì hồ sơ hoặc kết quả đổi ở một luồng khác.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi đúng hồ sơ, lượt, dòng tham chiếu, phiên bản, đối tượng và đơn vị cho từng phạm vi báo cáo.
- [ ] Mỗi tổng nguồn được tính tại cấp dòng/sự kiện duy nhất; phép nối không làm nhân lượng hoặc tiền.
- [ ] Phân biệt mã thông điệp với khóa sự kiện; giữ dấu vết gửi lặp và tách xung đột nội dung.
- [ ] Liên kết từng dòng có bằng chứng; tổng bằng nhau nhưng thiếu liên kết vẫn hiện ngoại lệ.
- [ ] Dòng gốc, bút toán có dấu và tham chiếu gốc đều còn; không tự tạo điều chỉnh cho khớp số.
- [ ] Mốc hiệu lực, mốc nhận dữ liệu và phiên bản báo cáo được phân biệt; bản thay thế không ghi đè lịch sử.
- [ ] Thử nhánh thiếu X/G/LK và nhánh khác đơn vị; không công bố “đã khớp” cho phạm vi chưa đủ căn cứ.
- [ ] Tách khớp nội bộ, so với tham chiếu, viện phí và thanh toán; không suy quyền cấp thêm từ chênh lệch.
- [ ] Kiểm lại giá trị ròng = tiền ròng + phải thu theo phạm vi; tách giảm giá trị, tiền hoàn và giảm công nợ.
- [ ] Chỉ công bố mức truy vết chứng từ tiền có bằng chứng; thiếu mã nguồn thì ghi thiếu, không tự đặt mã.
- [ ] Đầu ra số lượng và viện phí chỉ chứa trường cần cho vai trò; nhật ký xem/xuất có người dùng và phạm vi.
- [ ] Ví dụ và đáp án chỉ dùng dữ liệu giả lập, đơn vị trừu tượng; không có thuốc thật, liều dùng hoặc thao tác thực hiện cấp phát.

## Tổng kết và giới hạn áp dụng

FHIR được dùng để tra cứu cách phân biệt đối tượng dữ liệu và dấu vết, không phải căn cứ cho phép thực hiện nghiệp vụ. Bản mô tả MedicationDispense có tham chiếu tới người bệnh, ngữ cảnh lượt, đơn nguồn và lịch sử sự kiện; các nguồn chính thức được nêu riêng ở cuối bài.

Mô hình phiếu xuất, giao nhận nhiều-nhiều, bảng liên kết đối soát, công thức số ròng, trạng thái báo cáo và tỷ lệ chi trả trong bài là thiết kế giả lập riêng. Chúng không phải ánh xạ FHIR đầy đủ và không thay thế tài liệu triển khai, quyết định chuyên môn hoặc yêu cầu áp dụng tại một cơ sở cụ thể.

Điểm cốt lõi: **nhiều phiếu và nhiều lần giao không được làm tăng số lượng hoặc tiền do đếm lặp; số ròng chỉ đáng tin khi truy được từng sự kiện nguồn, từng điều chỉnh và đúng mốc dữ liệu**.

## Tài liệu tham khảo

1. [HL7 FHIR R4 MedicationDispense](https://hl7.org/fhir/R4/medicationdispense.html): Tra cấu trúc sự kiện, `subject`, `context`, `authorizingPrescription` và `eventHistory` để phân biệt người bệnh, lượt, đơn tham chiếu và dấu vết; không dùng làm hướng dẫn thao tác cấp phát.
2. [HL7 FHIR R4 Provenance](https://hl7.org/fhir/R4/provenance.html): Tra `target`, `entity`, `agent` và tham chiếu phiên bản để phân tích nguồn gốc bản ghi, hoạt động tạo hoặc thay đổi dữ liệu.
3. [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html): Tra nhật ký sự kiện an ninh, tác nhân và đối tượng dữ liệu; dùng để phân biệt kiểm tra quyền xem/xuất với nguồn gốc nội dung báo cáo.
4. [HL7 FHIR R4 Invoice](https://hl7.org/fhir/R4/invoice.html): Tra dòng tính phí, thành phần giá và tổng hóa đơn; không suy hóa đơn là bằng chứng tiền đã nhận hoặc quy định tỷ lệ chi trả 40%/60% của ca.

Các trang trên được đối chiếu ở bản R4 v4.0.1. Quan hệ nhiều-nhiều và sổ đối soát trong bài là mô hình học tập riêng, không phải hồ sơ tuân thủ FHIR hoặc quy tắc pháp lý của cơ sở y tế.
