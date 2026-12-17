# Kiểm kê, chênh lệch và điều chỉnh tồn theo thẩm quyền

> **Trọng tâm bài học:** Đối chiếu hai ảnh chụp sổ giả lập đã có sẵn, giữ riêng chênh lệch phát hiện, đề xuất, kết quả thẩm quyền và sự kiện đã ghi. **Nguyên tắc cốt lõi:** Chỉ cộng đúng hiệu lực được đầu vào đóng kín cho phép vào sổ, đúng phiên bản và đúng một lần; không ghi đè số dư hiện tại hay dùng tổng cộng để che dòng còn chờ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định khóa phạm vi, mốc chốt và phiên bản cần thống nhất trước khi tính chênh lệch.
- Phân biệt chênh lệch phát hiện, lượng đề xuất, lượng được phép ghi sổ và sự kiện đã ghi sổ.
- Tính số dư sau điều chỉnh mà không làm mất các biến động phát sinh sau mốc chốt.
- Mô tả kiểm soát quyền truy cập, chống ghi trùng và sửa sai có lưu vết trên dữ liệu giả lập.
- Viết điều kiện nghiệm thu cho một hồ sơ đối chiếu kết thúc hoặc còn ngoại lệ.

## 1. Phạm vi phân tích: đối chiếu dữ liệu giả lập

Trong vận hành cơ sở y tế, một số dư tồn trên phần mềm có thể khác số liệu tham chiếu được cung cấp cho đợt đối chiếu. BA cần mô tả được số liệu nào đang được so sánh, chênh lệch thuộc phiên bản nào, quyết định nào cho phép ghi nhận và sự kiện điều chỉnh nào thực sự đã vào sổ.

Bài học này dùng từ **kiểm kê** để chỉ một hồ sơ đối chiếu thông tin trong bài tập. Toàn bộ đầu vào là **ảnh chụp sổ dữ liệu giả lập**, đã có sẵn. Người học không thu thập số đếm ngoài thực địa, không thực hiện kiểm kê vật chất và không thao tác với thuốc. Kết quả phê duyệt là **đầu vào đóng kín từ hệ thống có thẩm quyền trong mô hình**, không phải lời hướng dẫn cách ra quyết định hay cách cấp quyền ngoài thực tế.

Các mã `VT-A`, `VT-B`, `VT-C` chỉ là đối tượng số giả. Đơn vị `U-SIM` chỉ dùng cho phép tính trong bài, không tương ứng thuốc, liều, bao gói hoặc hướng dẫn sử dụng nào. Các quy tắc dưới đây là yêu cầu thiết kế cho tình huống học tập, không phải quy định pháp lý, kế toán hay quy trình chuyên môn dược.

## 2. Tách các đối tượng nghiệp vụ trước khi tính toán

### 2.1. Những đối tượng có vòng đời khác nhau

| Đối tượng | Ý nghĩa trong bài tập | Điều không được suy ra |
|---|---|---|
| Hồ sơ đối chiếu | Phạm vi, mốc chốt, các nguồn và các dòng cần giải thích | Có hồ sơ không đồng nghĩa được phép điều chỉnh |
| Ảnh chụp số dư sổ | Số dư của sổ giả lập tại một mốc và một phiên bản | Không thay thế số dư hiện tại |
| Ảnh chụp tham chiếu | Bộ số liệu giả lập thứ hai để so sánh | Không chứng minh tình trạng vật chất hoặc nguyên nhân chênh lệch |
| Dòng chênh lệch | Kết quả tính giữa hai đầu vào tương thích | Không tự tạo một biến động vào sổ |
| Đề xuất điều chỉnh | Ý kiến xử lý cho một dòng, có phiên bản và lý do | Không phải quyết định đã được chấp thuận |
| Kết quả xác thực thẩm quyền | Đầu vào đóng kín xác nhận đề xuất cụ thể được phép ghi nhận hay không | Không được tái sử dụng cho phạm vi, lượng hoặc phiên bản khác |
| Sự kiện điều chỉnh | Biến động tăng hoặc giảm đã được ghi vào sổ giả lập | Không được xóa để che lịch sử khi phát hiện sai |
| Hồ sơ ngoại lệ | Điểm chưa giải thích, dữ liệu không tương thích hoặc kết quả xử lý còn thiếu | Không được coi là đã khép kín chỉ vì tổng số dư khớp |

Một hồ sơ có thể có ba dòng chênh lệch nhưng chỉ một dòng đủ điều kiện ghi nhận. Trạng thái của hồ sơ tổng không thay thế trạng thái từng dòng.

### 2.2. Không lẫn với hồ sơ người bệnh và chứng từ dịch vụ

Kho dữ liệu không thay thế các đối tượng đã tồn tại trong vận hành cơ sở y tế:

- **Hồ sơ người bệnh** định danh người bệnh trong phạm vi được phép truy cập.
- **Lịch hẹn** mô tả một dự kiến tiếp nhận; lịch bị hủy không tự xác lập biến động tồn.
- **Lượt khám** là lần tiếp nhận thực tế được quản lý riêng.
- **Chỉ định dịch vụ** mô tả yêu cầu nghiệp vụ cần thực hiện.
- **Kết quả** là thông tin đầu ra có phiên bản, không phải chứng từ tăng hoặc giảm tồn.

Nếu một dòng đối chiếu cần lần về giao dịch nguồn, thiết kế dùng mã tham chiếu tối thiểu và kiểm tra quyền riêng. Không đưa tên, nội dung kết quả hoặc dữ liệu người bệnh vào báo cáo chênh lệch chỉ để tiện tra cứu. Sửa một kết quả không tự sửa sổ tồn; hủy dịch vụ đã thu tiền không tự tạo hoàn tiền hoặc điều chỉnh tồn nếu chưa có sự kiện tương ứng ở từng miền nghiệp vụ.

## 3. Khóa phạm vi và mốc chốt

### 3.1. Hai con số chỉ so sánh được khi cùng nghĩa

Trong mô hình học tập, một dòng đối chiếu có khóa:

```text
phạm_vi + mã_đối_tượng_giả + đơn_vị_sổ + mốc_chốt
```

Phiên bản của hai ảnh chụp được lưu kèm khóa này. Nếu hệ thống nguồn có thêm chiều dữ liệu, hợp đồng dữ liệu phải định nghĩa rõ trước khi đối chiếu; không được tự gộp các dòng chỉ vì chúng có tên giống nhau.

Ví dụ, `VT-A / U-SIM / KHO-SIM-01` khác `VT-A / U-SIM / KHO-SIM-02`. Không dùng phần dư của phạm vi thứ hai để bù phần thiếu của phạm vi thứ nhất. Tương tự, hai đơn vị sổ khác nhau không được trừ trực tiếp nếu bài toán chưa cung cấp quy tắc ánh xạ được chấp nhận.

### 3.2. Phân biệt ba thời điểm

| Thời điểm | Trả lời câu hỏi | Ví dụ giả lập |
|---|---|---|
| Mốc chốt | Hai ảnh chụp cùng mô tả trạng thái đến đâu? | `T0` |
| Thời điểm nhận đầu vào | Khi nào hệ thống nhận được ảnh chụp? | Sau `T0` |
| Thời điểm ghi nhận điều chỉnh | Khi nào biến động điều chỉnh được ghi vào sổ? | `T1`, sau `T0` |

Nhận một ảnh chụp muộn không làm cho nó trở thành số dư tại thời điểm nhận. Thời điểm dữ liệu được ghi vào hệ thống cũng có thể khác thời điểm hiệu lực do nguồn khai báo. Vì vậy, báo cáo phải nêu cách xác định mốc chốt và dấu vết phiên bản, thay vì chỉ sắp xếp theo ngày nhập.

### 3.3. Một bộ đầu vào có thể tái lập

Một hồ sơ đủ dữ kiện để tính lại cần giữ ít nhất:

- Mã hồ sơ và phạm vi dữ liệu giả lập.
- Mốc chốt `T0` và quy ước thời gian của bộ dữ liệu.
- Mã, phiên bản và dấu kiểm tra toàn vẹn của hai ảnh chụp.
- Đơn vị sổ và tập khóa dòng đã được chấp nhận.
- Quy tắc bao gồm hoặc loại trừ bản ghi trong ảnh chụp.
- Phiên bản quy tắc tính chênh lệch.
- Liên kết các ngoại lệ khiến dòng chưa thể so sánh.

Trong bài tập, các lượng đều là số nguyên `U-SIM`, không có chuyển đổi đơn vị hoặc làm tròn. Đây là giả định dữ liệu, không phải quy tắc cho hàng hóa thực tế. Nếu đầu vào chứa số thập phân hoặc đơn vị khác, hồ sơ chuyển sang ngoại lệ dữ liệu; hệ thống không tự làm tròn để tạo ra một chênh lệch thuận tiện.

## 4. Mô hình tính và các bất biến cần giữ

Ký hiệu cho một dòng có đủ dữ liệu cùng phạm vi, đơn vị và mốc chốt:

- `S0`: số dư sổ giả lập trong ảnh chụp tại `T0`.
- `R0`: số liệu tham chiếu giả lập tại cùng `T0`.
- `D = R0 - S0`: chênh lệch phát hiện.
- `Q`: lượng đề xuất điều chỉnh, có dấu.
- `A`: lượng được đầu vào thẩm quyền cho phép ghi nhận.
- `P`: tổng biến động sổ phát sinh sau `T0`, trước sự kiện điều chỉnh đang xét.

| Giá trị `D` | Cách đọc trong mô hình |
|---|---|
| Nhỏ hơn 0 | Tham chiếu thấp hơn sổ tại mốc chốt |
| Lớn hơn 0 | Tham chiếu cao hơn sổ tại mốc chốt |
| Bằng 0 | Hai đầu vào khớp về lượng tại mốc chốt |

Chênh lệch chỉ thể hiện kết quả so sánh. Nó không chứng minh giao dịch nào sai, ai chịu trách nhiệm hoặc có nghĩa vụ thanh toán nào phát sinh.

### 4.1. Khi nào được dùng phép cộng điều chỉnh?

Nếu dòng đã có kết quả thẩm quyền hợp lệ, không thay đổi phiên bản và chưa từng ghi nhận cùng hiệu lực:

```text
Số dư trước điều chỉnh = S0 + P
Số dư sau điều chỉnh   = S0 + P + A
```

Trong nhánh chuẩn của bài, đề xuất được chấp nhận toàn bộ nên `Q = A = D`. Khi đó:

```text
Số dư sau điều chỉnh = R0 + P
```

Không lấy `R0` ghi đè lên số dư hiện tại, vì thao tác ấy làm mất `P`. Nếu chỉ một phần đề xuất được cho phép theo đầu vào giả lập, không tuyên bố toàn bộ chênh lệch đã được xử lý. Phần chưa giải quyết phải còn dấu vết riêng; không sửa `R0` để ép khớp.

### 4.2. Các bất biến của bài toán

1. Cùng đầu vào và cùng phiên bản quy tắc phải cho cùng `D`.
2. Dòng thiếu một phía dữ liệu không mặc định bằng 0.
3. Đề xuất đang chờ hoặc không được chấp thuận không làm thay đổi sổ.
4. Sự kiện điều chỉnh phải trỏ đến đúng đề xuất, phiên bản và kết quả thẩm quyền.
5. Một hiệu lực điều chỉnh chỉ được ghi sổ một lần, kể cả khi yêu cầu được gửi lại.
6. Biến động hợp lệ sau mốc chốt không bị xóa hoặc ghi đè bởi kết quả đối chiếu cũ.
7. Sửa đầu vào không được làm mất lịch sử các quyết định và sự kiện đã tồn tại.
8. Khép kín hồ sơ phải giải thích được mọi dòng, không chỉ làm cho tổng cộng bằng nhau.

## 5. Quy trình thông tin và trạng thái

Sơ đồ chỉ mô tả luồng dữ liệu giả lập. Nó bắt đầu khi hai ảnh chụp đã có sẵn và không bao gồm hoạt động kiểm đếm hoặc thao tác thuốc.

```mermaid
flowchart TD
    A["Nhận hai ảnh chụp sổ giả lập"] --> B{"Cùng phạm vi, mốc chốt và đơn vị?"}
    B -- Không --> X["Ghi ngoại lệ dữ liệu"]
    B -- Có --> C["Tính chênh lệch và lưu phiên bản"]
    C --> D{"Chênh lệch bằng 0?"}
    D -- Có --> E["Ghi nhận khớp dữ liệu"]
    D -- Không --> F["Lập đề xuất có tham chiếu đầu vào"]
    F --> G["Nhận kết quả thẩm quyền từ hệ thống nguồn"]
    G --> H{"Kết quả phù hợp và còn hiệu lực?"}
    H -- Chưa hoặc không --> I["Giữ nguyên sổ, giữ trạng thái rõ ràng"]
    H -- Có --> J{"Đã ghi cùng hiệu lực?"}
    J -- Rồi --> K["Trả lại mã sự kiện đã ghi"]
    J -- Chưa --> L["Ghi sự kiện và dấu vết liên kết"]
    L --> M["Đối chiếu số dư và trạng thái kết thúc"]
    K --> M
    E --> M
```

### 5.1. Trạng thái của dòng

| Trạng thái | Dữ kiện phải quan sát được | Ảnh hưởng số dư |
|---|---|---|
| `DATA_EXCEPTION` | Lý do chưa thể so sánh | Không |
| `MATCHED` | Hai ảnh chụp hợp lệ và `D = 0` | Không |
| `DIFFERENCE_FOUND` | Giá trị `D`, phiên bản và phạm vi | Không |
| `PROPOSED` | `Q`, lý do khai báo và phiên bản đề xuất | Không |
| `AWAITING_DECISION` | Đã có yêu cầu xử lý, chưa có kết quả thẩm quyền sử dụng được | Không |
| `NOT_ACCEPTED` | Kết quả nguồn không cho phép ghi nhận | Không |
| `AUTHORIZED` | Kết quả nguồn cho đúng đề xuất còn hiệu lực | Chưa thay đổi |
| `APPLIED` | Mã sự kiện ghi sổ, lượng thực ghi và trạng thái hoàn tất | Có, đúng một lần |
| `SUPERSEDED` | Đầu vào hoặc đề xuất đã bị thay bằng phiên bản mới | Không cho phép ghi thêm từ phiên bản cũ |

`AUTHORIZED` và `APPLIED` là hai trạng thái khác nhau. Một sự cố kết nối có thể khiến người dùng chưa thấy kết quả cuối, dù sự kiện đã được ghi. Khi đó cần tra theo định danh nghiệp vụ để trả kết quả đã có, không suy ra rằng phải ghi lại.

### 5.2. Trạng thái hồ sơ tổng

Hồ sơ tổng có thể ở trạng thái “đã đối chiếu, còn chờ xử lý” nếu vẫn có dòng chờ hoặc ngoại lệ. Nhãn “hoàn tất” phải đi cùng điều kiện được định nghĩa trong yêu cầu. Với tình huống này, hồ sơ chỉ được khép kín khi mọi dòng đã khớp hoặc đã có kết cục được giải thích, mọi sự kiện đã ghi được đối chiếu và không còn kết quả ghi nhận chưa xác định.

Một dòng không được chấp thuận có thể được ghi nhận kết cục mà không đổi số dư. Tuy nhiên, nếu nguyên nhân hoặc phần chênh lệch chưa xử lý vẫn còn mở thì báo cáo phải thể hiện đúng, không gọi đó là “sổ đã khớp hoàn toàn”.

## 6. Thẩm quyền là đầu vào đóng kín, quyền truy cập vẫn phải rõ

### 6.1. Hợp đồng dữ liệu của kết quả thẩm quyền

BA không thiết kế ai được tự cho phép điều chỉnh chỉ dựa vào lượng lớn hay nhỏ trong ví dụ. Giả sử hệ thống có thẩm quyền đã cung cấp một kết quả đã được xác thực, ứng dụng chỉ sử dụng nó trong ranh giới được khai báo.

Kết quả giả lập cần liên kết tới:

- Mã quyết định từ nguồn và dấu xác thực do nền tảng quản lý.
- Mã hồ sơ, phạm vi, mốc chốt và các phiên bản ảnh chụp liên quan.
- Mã dòng, phiên bản đề xuất và lượng có dấu được cho phép.
- Trạng thái có thể sử dụng, thời hạn hoặc điều kiện hiệu lực nếu nguồn có quy định trong hợp đồng dữ liệu.
- Liên kết thay thế hoặc thu hồi do chính nguồn cung cấp, nếu có.

Đây là các thuộc tính kiểm chứng liên kết, không phải các bước tạo, sửa hoặc vượt qua cơ chế phê duyệt. Người dùng không được biến một trường văn bản “đã duyệt” thành bằng chứng thẩm quyền. Khi không xác thực được kết quả nguồn, sổ giữ nguyên và dòng ở trạng thái chờ hoặc ngoại lệ phù hợp.

### 6.2. Quyền theo vai trò trong mô hình ứng dụng

| Vai trò mô phỏng | Được truy cập trong bài toán | Ranh giới |
|---|---|---|
| Người xem đối chiếu | Ảnh chụp và kết quả thuộc phạm vi được cấp | Không sửa ảnh chụp đã chốt hoặc lượng đã ghi |
| Người lập đề xuất | Tạo phiên bản đề xuất từ dòng hợp lệ | Không tự biến đề xuất thành kết quả thẩm quyền |
| Bộ tiếp nhận kết quả nguồn | Tiếp nhận và xác thực liên kết của đầu vào đóng kín | Không tự suy ra quyết định khi nguồn không trả kết quả |
| Bộ ghi sổ | Áp dụng đúng hiệu lực đã được cho phép | Không tự đổi lượng, phạm vi hoặc phiên bản |
| Người đối chiếu lịch sử | Xem chuỗi bằng chứng trong phạm vi được cấp | Không thay đổi sự kiện cũ |

Quyền không chỉ được kiểm tra ở giao diện. Cùng ranh giới phải áp dụng khi truy cập trực tiếp qua dịch vụ, xuất báo cáo và tải bằng chứng. Không để người có quyền xem một hồ sơ suy ra toàn bộ dữ liệu của phạm vi khác qua bộ lọc, tổng cộng hoặc thông báo lỗi.

### 6.3. Bằng chứng cần đủ nhưng không dư

Dấu vết tối thiểu nên trả lời được: ai hoặc dịch vụ nào đã thực hiện hành động; hành động diễn ra khi nào; phạm vi nào bị tác động; phiên bản đầu vào nào được dùng; kết quả thẩm quyền nào được viện dẫn; sự kiện ghi sổ nào phát sinh; kết quả trước và sau là gì.

Không cần đưa dữ liệu người bệnh vào dấu vết đối chiếu nếu mã giao dịch nguồn đã đủ. Khi người kiểm tra cần mở giao dịch nguồn, hệ thống kiểm tra quyền của đối tượng đó riêng. Quyền xem sổ giả lập không mặc nhiên cấp quyền xem nội dung lượt khám hoặc kết quả.

## 7. Sản phẩm mẫu: một dòng đã ghi, một dòng còn chờ

### 7.1. Bộ dữ kiện giả lập

Hồ sơ `DC-SIM-009` có phạm vi `KHO-SIM-01`, đơn vị `U-SIM`, mốc chốt `T0`. Hai ảnh chụp `SO-v1` và `TC-v1` có cùng tập khóa, cùng mốc và đã qua kiểm tra tương thích trong bài tập.

| Dòng | `S0` từ `SO-v1` | `R0` từ `TC-v1` | `D = R0 - S0` | Đề xuất `Q` | Kết quả nguồn |
|---|---:|---:|---:|---:|---|
| `VT-A` | 120 | 117 | -3 | -3 | `QD-SIM-A1`: cho phép đúng đề xuất v1 |
| `VT-B` | 70 | 72 | +2 | +2 | Chưa có kết quả sử dụng được |
| `VT-C` | 40 | 40 | 0 | Không lập | Không cần điều chỉnh |

Sau `T0` nhưng trước khi ghi nhận `VT-A`, sổ giả lập có hai biến động đã hợp lệ và chưa từng bị tính trong ảnh chụp: `+8` và `-5`. Vì vậy `P` của `VT-A` bằng `+3`. Hai dòng còn lại không có biến động sau mốc chốt trong tình huống này.

Các con số chỉ là dữ liệu sổ ảo. Bài tập không giả định vật tư đã được di chuyển, sử dụng hay xử lý trong thế giới thực.

### 7.2. Diễn giải từng dòng

**Dòng `VT-A`:** số dư ngay trước điều chỉnh là `120 + 8 - 5 = 123`. Kết quả `QD-SIM-A1` gắn đúng `SO-v1`, `TC-v1`, đề xuất v1 và lượng `-3`. Sự kiện `DC-SIM-A1` ghi nhận `-3` nên số dư sau ghi là:

```text
123 + (-3) = 120 U-SIM
```

Kết quả này cũng bằng `117 + 3 = 120`. Số dư hiện tại không phải 117, vì còn `+3` biến động sau mốc chốt. Nếu lấy 117 ghi đè lên 123, hệ thống đã tạo tác động `-6`, gấp đôi lượng được cho phép và làm mất phần biến động sau mốc chốt.

**Dòng `VT-B`:** có chênh lệch `+2` nhưng chưa có kết quả thẩm quyền sử dụng được. Số dư vẫn là 70. Giao diện có thể hiển thị số dự kiến 72 trong vùng mô phỏng được gắn nhãn rõ, nhưng không được xuất 72 như số dư đã ghi sổ.

**Dòng `VT-C`:** chênh lệch bằng 0. Lưu kết quả khớp với phiên bản đầu vào; không tạo một sự kiện điều chỉnh bằng 0 chỉ để có mã chứng từ giống các dòng khác.

### 7.3. Kiểm tra tổng có ý nghĩa

Tại `T0`, tổng sổ là `230`, tổng tham chiếu là `229`, chênh lệch tổng `-1`. Tuy nhiên, không được chỉ ghi một điều chỉnh tổng `-1`, vì `VT-A` cần `-3` còn `VT-B` cần `+2`, với tình trạng thẩm quyền khác nhau.

Ngay trước điều chỉnh, tổng số dư hiện tại là `233`, do riêng `VT-A` có biến động sau mốc `+3`. Sau khi chỉ ghi `VT-A`, tổng là:

```text
VT-A: 120
VT-B:  70
VT-C:  40
Tổng: 230 U-SIM
```

Tổng tham chiếu cộng biến động sau mốc là `229 + 3 = 232`. Khoảng chưa xử lý là `+2` của `VT-B`. Tổng 230 là đúng với các sự kiện đã thực sự ghi, nhưng hồ sơ chưa thể được mô tả là đã giải quyết toàn bộ chênh lệch.

### 7.4. Điều kiện nghiệm thu cho nhánh chính

- Người đọc báo cáo tìm lại được `SO-v1`, `TC-v1`, `T0` và các lượng của từng dòng.
- `VT-A` có đúng một sự kiện `-3`, liên kết tới `QD-SIM-A1`, số dư trước 123 và sau 120.
- Gửi lại cùng yêu cầu `VT-A` chỉ trả lại `DC-SIM-A1`, không tạo thêm `-3`.
- `VT-B` chưa có sự kiện; số dư chính thức vẫn là 70 và phần chờ xử lý được hiển thị.
- `VT-C` là dòng khớp, không có sự kiện điều chỉnh.
- Hồ sơ tổng còn mở vì `VT-B`; báo cáo không dùng tổng cộng để che trạng thái dòng.

### 7.5. Bộ đầu ra hoàn chỉnh và lý do thiết kế

Bộ đầu ra sau một lượt xử lý hợp lệ gồm bảng đối chiếu gắn `SO-v1`, `TC-v1`, `T0`; đúng một sự kiện `DC-SIM-A1`; kết quả chờ của `VT-B`; kết quả khớp của `VT-C`; và trạng thái tổng “đã đối chiếu, còn chờ xử lý”. Các cột số dưới đây cùng đơn vị `U-SIM`.

| Dòng | Trạng thái sau xử lý | Lượng được phép `A` | Sự kiện | Trước xử lý | Sau xử lý | Chênh lệch còn chờ |
|---|---|---:|---|---:|---:|---:|
| `VT-A` | `APPLIED` | -3 | `DC-SIM-A1`, lượng -3 | 123 | 120 | 0 |
| `VT-B` | `AWAITING_DECISION` | Chưa có | Không có | 70 | 70 | +2 |
| `VT-C` | `MATCHED` | Không cần | Không có | 40 | 40 | 0 |

Bản ghi sự kiện `DC-SIM-A1` liên kết hồ sơ `DC-SIM-009`, phạm vi `KHO-SIM-01`, dòng `VT-A`, đơn vị `U-SIM`, mốc `T0`, hai ảnh chụp v1, đề xuất v1 và kết quả đóng kín `QD-SIM-A1`. Bản ghi giữ lượng `-3`, số dư trước `123`, số dư sau `120`, định danh hiệu lực ổn định, chủ thể dịch vụ và thời điểm ghi nhận. Hai thông tin cuối do hệ thống ghi sổ cung cấp khi phát sinh sự kiện, không lấy từ ô văn bản người dùng tự khai. Đây là mẫu nội dung kiểm chứng sổ ảo, không phải mẫu quyết định hoặc quy trình kiểm kê vật chất.

**Bốn lựa chọn thiết kế:**

1. **Giữ hai ảnh chụp cùng mốc:** cho phép tính lại `D` độc lập với số dư hiện tại. Tách `P = +3` giúp giải thích vì sao số dư sau ghi của A là 120, không phải 117.
2. **Lưu theo dòng rồi mới tổng hợp:** A đã ghi, B còn chờ, C khớp. Tổng 230 mô tả sổ đã ghi; tổng mục tiêu 232 không được thay thế nó khi B chưa đủ điều kiện.
3. **Liên kết kết quả đóng kín với đúng phiên bản:** thay `TC-v1` bằng `TC-v2` trước khi ghi phải dừng nhánh cũ, không tự chuyển quyết định `-3` thành `-2`. Phần tạo và xác thực quyết định thuộc nguồn có thẩm quyền, nằm ngoài bài học.
4. **Tách cho phép, ghi sổ và đọc báo cáo:** gửi lại yêu cầu phải truy ra sự kiện cũ; quyền xem dòng không mở rộng sang hồ sơ người bệnh hoặc phạm vi khác. Nhờ vậy báo cáo vừa kiểm chứng được vừa không lộ dữ liệu thừa.

Bảng nghiệm thu dưới đây kết hợp đầu vào, hành vi và kết quả để kiểm tra trọn luồng của hồ sơ, kể cả kết thúc còn chờ:

| Mã | Given: dữ kiện sẵn có | When: hành vi kiểm thử trên sổ giả | Then: kết quả bắt buộc |
|---|---|---|---|
| AC-01 | Hai ảnh chụp v1 tương thích, A có kết quả đóng kín dùng được, chưa có hiệu lực điều chỉnh | Ghi nhận lượng -3 của A | Chỉ sinh `DC-SIM-A1`, số dư 123 → 120, trạng thái `APPLIED` |
| AC-02 | `DC-SIM-A1` đã có, phản hồi trước bị mất | Gửi lại cùng định danh hiệu lực | Trả mã cũ, số dư vẫn 120, không sinh thêm sự kiện |
| AC-03 | B chênh +2 nhưng chưa có kết quả nguồn dùng được | Xuất bảng kết quả xử lý | B vẫn 70 và còn chờ; tổng chính thức 230, hồ sơ tổng chưa khép kín |
| AC-04 | C có hai giá trị 40 cùng khóa | Đối chiếu C | Lưu `MATCHED` kèm nguồn v1; không tạo sự kiện lượng 0 |
| AC-05 | Trước khi ghi A, nguồn thay TC-v1 bằng TC-v2 có R0 = 118 | Thử dùng kết quả cũ với đề xuất mới -2 | Không thay đổi sổ; giữ lịch sử v1 và chờ kết quả nguồn gắn v2, theo nhánh độc lập ở mục 8.2 |

## 8. Các nhánh ngoại lệ phải đặc tả riêng

### 8.1. Thiếu dòng không tương đương số 0

Nếu `VT-B` không xuất hiện trong ảnh chụp tham chiếu, có thể đó là dòng bị thiếu, bị lọc hoặc khác phạm vi. Không thay thế bằng 0 rồi tính `0 - 70 = -70`. Dòng ở `DATA_EXCEPTION` cho đến khi hợp đồng dữ liệu hoặc phiên bản đầu vào mới xác định được ý nghĩa. Giá trị 0 chỉ hợp lệ khi nguồn cung cấp một bản ghi có lượng bằng 0 với đúng khóa.

### 8.2. Ảnh chụp bị thay phiên bản trước khi ghi sổ

Giả sử `TC-v2` thay `TC-v1`, làm `VT-A` có `R0 = 118`, trước khi `DC-SIM-A1` được ghi. Chênh lệch mới là `-2`, không còn `-3`. Đề xuất v1 không còn dùng để ghi từ đầu vào mới; kết quả `QD-SIM-A1` cũng không được áp sang đề xuất v2. Hệ thống giữ nguyên sổ và chờ kết quả nguồn gắn đúng phiên bản mới.

Không sửa ngầm lượng trên đề xuất đã có kết quả thẩm quyền. Nếu không, người kiểm tra sẽ thấy quyết định cho `-3` nhưng sự kiện chỉ ghi `-2`, hoặc ngược lại.

### 8.3. Phát hiện phiên bản mới sau khi đã ghi sổ

Đây là nhánh độc lập với mục 8.2. Giả sử `DC-SIM-A1 = -3` đã ghi, sau đó nguồn cung cấp phiên bản tham chiếu thay thế có `R0 = 118`. Lượng điều chỉnh lũy kế theo dữ kiện mới là `-2`, trong khi đã ghi `-3`.

```text
Hiệu lực lũy kế mới cần giải thích: -2
Hiệu lực cũ đã ghi:                -3
Chênh lệch hiệu lực cần xử lý:     +1
```

Mô hình tạo hồ sơ sửa sai liên kết bản cũ và bản mới; lượng `+1` chỉ có thể được ghi khi có đầu vào thẩm quyền riêng phù hợp. Sự kiện `-3` cũ vẫn được giữ. Nếu sau đó có sự kiện sửa sai `+1`, tổng hiệu lực hai sự kiện là `-2`; với cùng `P = +3`, số dư sẽ là `120 + 3 - 3 + 1 = 121`.

Không ghi tiếp toàn bộ `-2` lên số dư đã chứa `-3`, vì tổng tác động sẽ thành `-5`. Không đổi nội dung sự kiện cũ từ `-3` thành `-2` vì sẽ mất dấu vết diễn biến.

### 8.4. Có sự kiện nguồn đến muộn

Nếu một sự kiện có hiệu lực trước `T0` nhưng chỉ được nguồn bổ sung sau khi ảnh chụp được tạo, hai ảnh chụp có thể không còn cùng nền tảng để giải thích. Thiết kế phải nêu rõ ảnh chụp cũ có được nguồn giữ nguyên, thay thế hay có ngoại lệ cần xử lý. Không tự xếp sự kiện ấy vào `P` chỉ vì nó được nhận sau `T0`.

Mỗi kết quả tính phải gắn với tập đầu vào thực sự đã dùng. Khi chưa xác định được sự kiện thuộc phiên bản nào, dòng dừng ở ngoại lệ dữ liệu thay vì điều chỉnh lần nữa.

### 8.5. Không rõ kết quả ghi nhận do gián đoạn

Nếu yêu cầu đã gửi nhưng phản hồi bị mất, giao diện hiển thị “đang xác minh kết quả”, không khẳng định thất bại khi chưa kiểm tra. Bộ ghi sổ tra theo định danh hiệu lực ổn định. Nếu sự kiện đã có, trả mã sự kiện cũ; nếu chưa có, chỉ tiếp tục khi các điều kiện vẫn hợp lệ.

Bản ghi lượng điều chỉnh, liên kết quyết định và dấu đã áp dụng phải có tính nhất quán. Thiết kế không được để dòng mang trạng thái `APPLIED` nhưng không có sự kiện, hoặc có hai sự kiện cho cùng hiệu lực.

### 8.6. Khác phạm vi hoặc vượt quyền

Một kết quả nguồn cho `KHO-SIM-01` không được dùng cho `KHO-SIM-02`. Một người được xem `VT-A` trong phạm vi thứ nhất không tự có quyền tải ảnh chụp của phạm vi thứ hai. Hệ thống từ chối yêu cầu không phù hợp và ghi nhận dấu vết cần thiết mà không tiết lộ nội dung phạm vi ngoài quyền.

## 9. Không tự suy ra trách nhiệm tài chính

Chênh lệch lượng tồn, chi phí nội bộ, khoản phải thu của cơ sở, phần người bệnh chịu và phần bên bảo hiểm chịu là các đối tượng đối chiếu khác nhau. Từ `D = -3` không thể kết luận một bên phải thanh toán thêm.

Trong bài này không có giá, tỷ lệ bảo hiểm, điều khoản chi trả hoặc nghĩa vụ bồi hoàn. Vì vậy, đầu ra chỉ là kết quả đối chiếu lượng giả lập và dấu vết xử lý. Nếu hệ thống khác cần tác động tài chính, nó phải sử dụng chứng từ và kết quả xử lý phù hợp của miền đó, với quyền và liên kết riêng.

Khi phân tích một dịch vụ đã thu tiền rồi bị hủy, cần tách ít nhất ba câu hỏi dữ liệu:

1. Trạng thái dịch vụ và khoản thu nào đã được cập nhật ở miền dịch vụ, viện phí?
2. Có sự kiện sổ tồn nào thực sự tồn tại và có liên quan hay không?
3. Liên kết chứng từ nào chứng minh từng thay đổi, và người nào được xem liên kết ấy?

Không tự hoàn tiền từ một dòng chênh lệch tồn; không tự giảm phần bảo hiểm chịu hoặc tăng phần người bệnh chịu; không dùng tình trạng lịch hẹn, gộp hồ sơ trùng hay sửa kết quả làm lệnh điều chỉnh tồn. Các luồng này có thể liên quan về truy vết, nhưng không được trộn vòng đời và thẩm quyền.

## 10. Báo cáo và câu hỏi BA cần chốt

### 10.1. Báo cáo đủ phân biệt “phát hiện” và “đã xử lý”

Một báo cáo theo dòng nên thể hiện:

| Nhóm thông tin | Nội dung cần thấy |
|---|---|
| Phạm vi và nguồn | Hồ sơ, khóa dòng, đơn vị, mốc chốt, phiên bản hai ảnh chụp |
| So sánh | `S0`, `R0`, `D`, tình trạng tương thích dữ liệu |
| Đề xuất | Phiên bản, `Q`, lý do khai báo, liên kết bằng chứng giả lập |
| Thẩm quyền | Mã kết quả nguồn, lượng được cho phép, trạng thái hiệu lực |
| Ghi nhận | Mã sự kiện, lượng thực ghi, thời điểm, số dư trước và sau |
| Ngoại lệ | Điểm còn thiếu, phần chưa xử lý và hồ sơ sửa sai liên quan |

Không trình bày cột “đã duyệt” như cột “đã ghi sổ”. Không cộng lượng đề xuất và lượng đã ghi vào cùng một tổng. Khi có dòng đơn vị khác nhau hoặc phạm vi không được phép tổng hợp, báo cáo tách nhóm và nêu rõ thay vì tạo một con số tổng vô nghĩa.

### 10.2. Các câu hỏi cần chốt ở mức yêu cầu

- Mốc chốt được hiểu theo thời điểm hiệu lực nào của nguồn?
- Hai ảnh chụp xác nhận cùng phạm vi, đơn vị và tập khóa bằng dữ kiện nào?
- Dòng vắng mặt có ý nghĩa gì, và khi nào phải coi là thiếu dữ liệu?
- Phiên bản nào làm mất hiệu lực sử dụng của một đề xuất chưa ghi nhận?
- Hợp đồng nào xác định một kết quả thẩm quyền là sử dụng được?
- Định danh nào đảm bảo gửi lại yêu cầu không tạo thêm hiệu lực?
- Sổ giải thích được số dư trước và sau từ những sự kiện nào?
- Báo cáo phân biệt phần đã ghi, phần đang chờ và phần chưa thể so sánh ra sao?
- Khi sửa sai, người kiểm tra tìm lại được toàn bộ chuỗi phiên bản thế nào?
- Khi truy vết sang viện phí hoặc giao dịch nguồn, quyền được kiểm tra ở đâu?

Các câu hỏi này đặc tả hệ thống thông tin. Chúng không xác lập quy trình kiểm kê vật chất, cách xử lý thuốc hoặc thẩm quyền pháp lý cho cơ sở thực tế.

## Lỗi thường gặp và cách sửa

| Biểu hiện sai | Nguyên nhân hoặc hệ quả trong dữ liệu | Cách sửa cụ thể |
|---|---|---|
| Ghi đè số dư hiện tại bằng ảnh chụp tham chiếu | Làm mất biến động sau mốc chốt | Ghi sự kiện chênh lệch hợp lệ và giữ chuỗi biến động |
| Dùng chênh lệch tổng thay cho từng dòng | Bù trừ các đối tượng và trạng thái khác nhau | Đối chiếu, cho phép và ghi nhận theo đúng khóa dòng |
| Coi thiếu bản ghi là 0 | Tạo chênh lệch không có căn cứ | Phân biệt giá trị 0 với dữ liệu vắng mặt |
| Dùng kết quả thẩm quyền cũ cho đề xuất mới | Không chứng minh được lượng thực ghi đã được cho phép | Liên kết bắt buộc với phiên bản, phạm vi và lượng |
| Coi nhận phản hồi chậm là ghi thất bại | Có nguy cơ ghi lặp hiệu lực | Tra cứu theo định danh ổn định và trả lại kết quả cũ |
| Sửa trực tiếp sự kiện đã ghi | Mất dấu vết kiểm tra | Tạo hồ sơ sửa sai và sự kiện liên kết nếu được phép |
| Đóng hồ sơ khi còn dòng chờ | Báo cáo làm người đọc hiểu sai mức hoàn tất | Có điều kiện kết thúc riêng cho từng dòng và hồ sơ tổng |
| Tự suy ra khoản người bệnh phải chịu | Trộn đối chiếu lượng với nghĩa vụ tài chính | Giữ chứng từ, quyền và quyết định của từng miền riêng |

## Bài thực hành

### Đề bài

Các bài nhỏ dưới đây độc lập, không cộng dồn với tình huống `DC-SIM-009` hoặc với nhau. Tất cả đều dùng đối tượng số giả và đơn vị `U-SIM`; không có thao tác ngoài thực địa. Trừ khi đề nêu ngoại lệ, các số đem so sánh đã cùng phạm vi, mốc chốt, đơn vị và phiên bản tương thích.

**Bài 1.** Dòng `VT-X` có số dư sổ tại mốc chốt là 200, tham chiếu là 196. Sau mốc chốt có biến động ròng `+7`. Đầu vào thẩm quyền cho phép đúng đề xuất chênh lệch và chưa có sự kiện điều chỉnh nào được ghi. Tính chênh lệch, số dư trước và sau điều chỉnh. Vì sao ghi đè bằng 196 là sai?

**Bài 2.** Dòng `VT-Y` có số dư sổ 50 nhưng không xuất hiện trong ảnh chụp tham chiếu. Một người đề xuất tự coi tham chiếu bằng 0 để điều chỉnh `-50`. Xác định trạng thái phù hợp và dữ kiện cần làm rõ.

**Bài 3.** Đề xuất v1 của `VT-Z` là `-5`, đã có kết quả nguồn gắn đúng v1 nhưng chưa ghi sổ. Ảnh chụp tham chiếu mới khiến đề xuất v2 là `-2`. Có được dùng kết quả v1 để ghi `-2` không? Cần lưu quan hệ phiên bản thế nào?

**Bài 4.** Một hiệu lực `-4` đã được ghi thành sự kiện `E-SIM-04`, nhưng giao diện không nhận được phản hồi. Người dùng gửi lại cùng yêu cầu. Hệ thống cần trả về điều gì? Nêu hai dữ kiện để chứng minh không có hiệu lực thứ hai.

**Bài 5.** Một báo cáo có hai dòng chênh lệch `-6` và `+6` cùng đơn vị, tổng bằng 0. Dòng thứ nhất chưa có kết quả thẩm quyền, dòng thứ hai đang có ngoại lệ về mốc chốt. Lập bảng đầu ra gồm trạng thái từng dòng, ảnh hưởng số dư và kết luận hồ sơ tổng; viết một điều kiện Given–When–Then ngăn báo cáo “không cần xử lý”.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Chênh lệch là `196 - 200 = -4`. Trước điều chỉnh là `207`, sau điều chỉnh là `203`. Kết quả cũng bằng `196 + 7`. Ghi đè bằng 196 sẽ bỏ mất biến động `+7` sau mốc chốt và tạo tác động thực `-11`, khác lượng được cho phép `-4`.
2. Dòng ở ngoại lệ dữ liệu. Cần biết dòng bị thiếu, bị lọc hay ngoài phạm vi; chỉ khi nguồn cung cấp giá trị 0 đúng nghĩa hoặc hợp đồng dữ liệu xác định rõ mới có thể tính. Không có căn cứ để ghi `-50` từ dữ kiện hiện có.
3. Không được dùng kết quả v1 cho v2. Giữ ảnh chụp, đề xuất và kết quả nguồn của v1; lưu quan hệ bị thay thế trước khi ghi, tạo đề xuất v2 và chờ đầu vào thẩm quyền phù hợp. Không sửa ngầm lượng trên v1.
4. Trả lại `E-SIM-04` cùng kết quả đã ghi. Cần chứng minh chỉ có một định danh hiệu lực được áp dụng và chỉ có một sự kiện ghi sổ tương ứng; số dư không giảm thêm 4 khi gửi lại.
5. Bảng đầu ra cho bài tổng hợp:

| Đối tượng | Trạng thái hoặc kết luận | Ảnh hưởng số dư |
|---|---|---|
| Dòng thứ nhất, -6 | `AWAITING_DECISION` | Không có hiệu lực ghi sổ |
| Dòng thứ hai, +6 tạm tính | `DATA_EXCEPTION` | Không có hiệu lực ghi sổ |
| Hồ sơ tổng | Còn mở; không kết luận “không cần xử lý” | Không tự bù trừ hai dòng |

Dữ kiện `+6` của dòng thứ hai chỉ là kết quả tạm, chưa đủ căn cứ sử dụng khi mốc chốt chưa tương thích. Điều kiện mẫu: **Given** hai dòng có trạng thái trên, **When** xuất báo cáo tổng bằng 0, **Then** vẫn hiển thị hai trạng thái và phần cần xử lý, không gắn nhãn hoàn tất. Hai chênh lệch không triệt tiêu nghĩa vụ giải thích từng dòng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `AUTHORIZED` chưa đủ để kết luận số dư đã đổi?
2. Thời điểm nhận ảnh chụp khác mốc chốt như thế nào? Một sự kiện có hiệu lực trước `T0` nhưng nhận muộn có tự thuộc `P` không?
3. Trường văn bản “đã duyệt” do người dùng nhập có thay thế được kết quả nguồn đóng kín không? Giải thích ranh giới trách nhiệm.
4. Quyền xem dòng đối chiếu có tự bao gồm quyền xem nội dung kết quả của người bệnh qua mã liên kết không?
5. Với giả định chỉ nhận số nguyên `U-SIM`, khi nguồn gửi số thập phân, vì sao không tự làm tròn rồi tiếp tục?
6. Từ một chênh lệch âm có thể xác định phần tiền người bệnh hoặc bảo hiểm phải chịu không? Thiếu nhóm bằng chứng nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `AUTHORIZED` chỉ xác nhận đầu vào cho phép sử dụng đúng đề xuất; còn cần sự kiện ghi nhận thực sự. Chỉ `APPLIED` kèm mã sự kiện, lượng và số dư trước/sau mới chứng minh đã ghi, vì việc cho phép và việc áp dụng có thể diễn ra khác lúc.
2. Mốc chốt mô tả trạng thái dữ liệu đến đâu; thời điểm nhận chỉ cho biết hệ thống biết đầu vào khi nào. Sự kiện hiệu lực trước `T0` không tự thành `P`; cần xác định nó thuộc phiên bản ảnh chụp nào để tránh đếm hai lần hoặc so sánh khác nền.
3. Không. Ô văn bản không chứng minh nguồn xác thực, phạm vi, lượng hay phiên bản được phép. Ứng dụng chỉ tiêu thụ kết quả đóng kín hợp lệ từ nguồn; nếu không có, giữ nguyên sổ và hiển thị chờ hoặc ngoại lệ, không tạo thay quyết định.
4. Không. Mỗi đối tượng đích phải được kiểm tra quyền riêng; liên kết chỉ hỗ trợ truy vết. Nếu không tách quyền, báo cáo lượng sẽ trở thành đường tiết lộ dữ liệu người bệnh không cần thiết.
5. Đầu vào đó nằm ngoài hợp đồng dữ liệu của bài, phải vào ngoại lệ để làm rõ với nguồn. Tự làm tròn sẽ tự tạo một quy tắc mới và có thể làm thay đổi chênh lệch so với lượng được đầu vào thẩm quyền xác nhận.
6. Không. Bài không cung cấp giá, chứng từ viện phí, quyền lợi bảo hiểm hay kết quả xử lý tài chính tương ứng. Chênh lệch lượng chỉ giải thích sổ giả lập, không chứng minh trách nhiệm thanh toán của bất kỳ bên nào.

</details>

## Checklist nghiệm thu

- [ ] Xác nhận đầu vào chỉ là hai ảnh chụp số giả có sẵn; không yêu cầu kiểm đếm hoặc thao tác thuốc.
- [ ] Khớp phạm vi, đơn vị `U-SIM`, tập khóa, `T0` và phiên bản trước khi tính `D`.
- [ ] Phân biệt bản ghi lượng 0 với dòng vắng mặt; đưa dòng thiếu vào ngoại lệ.
- [ ] Kiểm tra phép tính A: `D = -3`, `P = +3`, trước 123, sau 120, không ghi đè bằng 117.
- [ ] Xác minh liên kết kết quả đóng kín tới đúng đề xuất và ảnh chụp; không dùng trường tự khai làm bằng chứng.
- [ ] Thử gửi lại cùng hiệu lực: chỉ trả `DC-SIM-A1`, không giảm thêm 3.
- [ ] Thử thay phiên bản trước ghi: nhánh cũ không được ghi thêm và vẫn tra cứu được lịch sử.
- [ ] Thử sửa sai sau ghi: giữ sự kiện cũ; chỉ ghi hiệu lực bổ sung phù hợp khi có đầu vào thẩm quyền riêng.
- [ ] Hiển thị B còn chờ, C khớp, tổng chính thức 230 và khoảng chưa xử lý +2; không khép kín hồ sơ.
- [ ] Kiểm tra quyền khi xem, xuất báo cáo và mở đối tượng liên kết; không lộ phạm vi khác hoặc dữ liệu người bệnh thừa.
- [ ] Đối chiếu mỗi trạng thái `APPLIED` với đúng một sự kiện có lượng, nguồn và số dư trước/sau.
- [ ] Không suy ra hoàn tiền, phần người bệnh hoặc bảo hiểm chịu từ chênh lệch lượng; giữ liên kết chứng từ tài chính riêng.

## Tóm tắt

Một thiết kế đối chiếu tốt cho phép lần từ ảnh chụp giả lập tới chênh lệch, từ đề xuất tới kết quả thẩm quyền đóng kín và từ kết quả đó tới đúng một hiệu lực ghi sổ. Mốc chốt và phiên bản giữ cho phép tính có nghĩa; sự kiện điều chỉnh giữ cho số dư hiện tại không mất lịch sử; trạng thái ngoại lệ giữ cho báo cáo không tuyên bố hoàn tất quá sớm.

Trong phạm vi kho thuốc của module nghiệp vụ y tế, bài này chỉ phân tích các mối liên kết dữ liệu và kiểm soát thông tin. Không suy diễn từ dữ liệu sổ sang quyết định chuyên môn, xử lý vật chất, nghĩa vụ tài chính hoặc thẩm quyền thực tế ngoài những gì đầu vào đã xác nhận.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra cứu mô hình thông tin và kiểm soát hệ thống. Công thức, mã trạng thái và bộ dữ kiện của bài là thiết kế học tập giả lập, không phải quy trình kiểm kê vật chất, quy tắc kế toán pháp định hay thẩm quyền điều chỉnh ngoài thực tế.

1. [HL7 FHIR R5 — InventoryReport](https://hl7.org/fhir/R5/inventoryreport.html). Tra cứu phần Scope and Usage và `countType` để phân biệt báo cáo ảnh chụp `snapshot` với báo cáo biến động `difference`; bài chỉ vận dụng sự phân biệt biểu diễn dữ liệu, không hướng dẫn hoạt động tồn kho thực tế. Tài nguyên R5 này ở mức Trial Use, không được hiểu là quy định bắt buộc.
2. [HL7 FHIR R5 — Provenance](https://hl7.org/fhir/R5/provenance.html). Tra cứu liên kết đối tượng đích, thực thể nguồn, tác nhân và phiên bản để mô tả nguồn gốc dữ liệu khi tạo hoặc sửa; tham khảo cho chuỗi ảnh chụp → đề xuất → sự kiện, không thay thế kết quả thẩm quyền.
3. [NIST SP 800-53 Rev. 5 — Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final). Tra cứu các nhóm Access Control và Audit and Accountability để rà ranh giới truy cập và dấu vết hệ thống; danh mục kiểm soát cần được chọn theo bối cảnh, không xác lập ai có thẩm quyền nghiệp vụ trong cơ sở y tế.
