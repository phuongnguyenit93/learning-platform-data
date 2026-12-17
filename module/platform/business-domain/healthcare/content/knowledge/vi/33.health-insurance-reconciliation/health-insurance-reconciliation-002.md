# Đối chiếu số đề nghị, số được duyệt và số tiền thực nhận

> **Trọng tâm bài học:** Đối chiếu riêng điểm đề nghị, điểm được duyệt và điểm xác nhận đã nhận trên cùng dòng, phiên bản và ảnh chụp lớp học.
> **Nguyên tắc cốt lõi:** Phép trừ chỉ được diễn giải sau khi xác minh liên kết nguồn; giá trị thiếu và phiếu chưa ghép phải được giữ riêng, không thay bằng số không để làm khớp bảng.

## Mục tiêu học tập

Sau khi học, người học có thể:

- Tách ba mốc số liệu và giải thích vì sao không được dùng thay cho nhau.
- Tạo bảng đối chiếu theo từng dòng dịch vụ giả lập, có chỉ rõ nguồn và phiên bản.
- Tính riêng khoảng cách đề nghị so với duyệt và khoảng cách duyệt so với điểm xác nhận đã nhận.
- Tách dòng chưa đủ dữ kiện hoặc chưa ghép được thay vì biến giá trị thiếu thành số không.
- Theo dõi ảnh hưởng của hồ sơ trùng, hủy dịch vụ và thay đổi phiên bản kết quả mà không tự đặt ra kết luận tài chính hay lâm sàng.

## 1. Phạm vi: đối chiếu dữ liệu, không quyết định quyền lợi

Trong chương **Đối soát bảo hiểm**, ba con số cùng xuất hiện trên một bảng rất dễ bị hiểu là ba cách gọi của cùng một giá trị. Thực ra, chúng mô tả ba mốc ghi nhận khác nhau: một bên đã đề nghị bao nhiêu, phiếu phản hồi đã ghi nhận bao nhiêu là được duyệt, và tập phiếu xác nhận đã nhận cho biết bao nhiêu đã xuất hiện ở mốc cuối. Công việc phân tích là nối đúng đối tượng, đúng phiên bản và đúng phạm vi trước khi so sánh.

**Toàn bộ dữ liệu trong bài là mô phỏng trong lớp học.** Đơn vị duy nhất là **điểm đối chiếu**, không có giá trị quy đổi thành tiền, dịch vụ hoặc quyền lợi. Các “phiếu đề nghị”, “phiếu duyệt” và “phiếu xác nhận đã nhận” đều là thẻ dữ liệu hư cấu do giảng viên cung cấp. Cụm **“số tiền thực nhận”** trong tiêu đề được dùng như nhãn nghiệp vụ để nhận diện vấn đề; mọi con số minh họa bên dưới chỉ là điểm đã ghi trên phiếu xác nhận giả lập, không phải tiền đã chuyển hoặc được thu.

Bài không mô tả thao tác thanh toán, thu tiền, hoàn tiền, mức giá thực tế, hệ thống gửi hồ sơ bảo hiểm hay giao thức kết nối bên ngoài. “Được duyệt” chỉ có nghĩa là phiếu chấm giả lập ghi như vậy, không xác lập điều kiện hưởng bảo hiểm. Chênh lệch điểm không xác lập nghĩa vụ của người bệnh, cơ sở y tế hoặc bên bảo hiểm ngoài đời. Mọi chi tiết y khoa, nếu được nhắc qua mã chỉ định hoặc mã kết quả, được coi là tham chiếu đầu vào không diễn giải.

## 2. Nhận diện đối tượng trước khi cộng số

### 2.1. Các đối tượng không được dùng thay cho nhau

| Đối tượng | Ý nghĩa trong tình huống lớp học | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Tham chiếu nhận diện một người giả lập, ví dụ `NB-M01` | Hai hồ sơ cùng tên chưa chắc thuộc một người; hai hồ sơ được gộp không làm các dịch vụ trở thành một dòng |
| Lịch hẹn | Dự kiến một thời điểm tiếp nhận, ví dụ `LH-M01` | Lịch hẹn tồn tại không chứng minh đã có lượt khám hoặc dịch vụ hoàn tất |
| Lượt khám | Một lần tiếp nhận được gắn mã riêng, ví dụ `LK-M01` | Hai lịch hẹn trùng nhau không đương nhiên là hai lượt khám hợp lệ |
| Chỉ định | Tham chiếu yêu cầu dịch vụ, ví dụ `CD-M01` | Có chỉ định chưa chứng minh có kết quả, có phiếu duyệt hoặc có điểm được xác nhận đã nhận |
| Kết quả | Một đối tượng có phiên bản, ví dụ `KQ-M01/v1` | Có phiên bản mới không tự tạo thêm dòng đề nghị hoặc thêm điểm |
| Dòng đối chiếu | Đơn vị nhỏ nhất đã chọn để so sánh ba mốc | Một dòng không được đồng nhất với cả người bệnh hoặc cả lượt khám |

Ở bài này, một dòng đối chiếu gắn với một dòng dịch vụ giả lập của một lượt khám. Tất cả dữ liệu lâm sàng bên trong chỉ định và kết quả được bỏ qua. Người học chỉ sử dụng mã, trạng thái đầu vào và quan hệ phiên bản do đề bài cấp.

### 2.2. Khóa đối chiếu phải ổn định

Khóa của ví dụ gồm:

`bộ dữ liệu + kỳ mô phỏng + mã dòng đối chiếu + phiên bản đề nghị`

Mã hồ sơ người bệnh, mã lượt khám và mã chỉ định là các tham chiếu để kiểm tra ngữ cảnh. Không ghép chỉ bằng họ tên, thứ tự dòng trên màn hình hoặc tổng điểm gần giống nhau. Nếu một phiếu phản hồi không chỉ rõ dòng và phiên bản cần ghép, đưa phiếu vào nhóm **chưa ghép được**; không chọn dòng “có vẻ đúng”.

Khi hồ sơ trùng được xử lý bằng một quyết định giả lập có người phê chuẩn, lưu quan hệ mã cũ với mã dùng hiện tại. Không sửa mã dòng dịch vụ chỉ vì mã hồ sơ thay đổi. Lịch sử đối chiếu vẫn phải chỉ ra ban đầu dòng thuộc tham chiếu nào và quyết định nào cho phép liên kết lại.

## 3. Ba mốc số liệu và hai khoảng cách

### 3.1. Quy ước của bộ dữ liệu

| Ký hiệu | Tên trên bảng lớp học | Nguồn duy nhất để lấy giá trị | Câu hỏi trả lời |
|---|---|---|---|
| `D` | Điểm đề nghị | Phiếu đề nghị đang có hiệu lực trong ảnh chụp dữ liệu | Bộ dữ liệu đã đưa ra đề nghị bao nhiêu điểm? |
| `A` | Điểm được duyệt | Phiếu duyệt giả lập đã ghép đúng dòng, đúng phiên bản | Phiếu phản hồi ghi nhận bao nhiêu điểm được duyệt? |
| `R` | Điểm xác nhận đã nhận | Các phiếu xác nhận giả lập hợp lệ, không trùng, đã ghép được | Có bao nhiêu điểm đã được xác nhận trong phạm vi đang xem? |

Một dòng có thể đã có `D` nhưng chưa có `A`. Một dòng khác có `A` nhưng chưa có phiếu xác nhận. Vì vậy, trạng thái xử lý và số điểm là hai loại dữ liệu khác nhau.

- `A = 0` có thể là một giá trị đã biết nếu phiếu duyệt giả lập ghi rõ bằng không.
- `A = chưa có dữ liệu` nghĩa là chưa thể tính khoảng cách cần tới `A`.
- `R = 0 đã xác định` chỉ được ghi khi bộ dữ liệu đầu vào xác nhận không có điểm nhận nào trong phạm vi ảnh chụp.
- Không thấy phiếu trong một tập dữ liệu chưa xác nhận đủ không đủ cơ sở để ghi `R = 0`.

Không tự tính `A` bằng tỷ lệ nhân với `D`. Không tự tạo `R` từ việc đã có phiếu duyệt. Bài chỉ đối chiếu các giá trị được cấp, không quyết định chúng.

### 3.2. Hai khoảng cách có ý nghĩa khác nhau

Khi cả ba giá trị đã xác định trên cùng một dòng và cùng phạm vi:

- **Khoảng cách đề nghị so với duyệt:** `G_DA = D - A`.
- **Khoảng cách duyệt so với điểm xác nhận đã nhận:** `G_AR = A - R`.
- **Khoảng cách đề nghị so với điểm xác nhận đã nhận:** `G_DR = D - R`.

Kiểm tra số học:

`G_DR = G_DA + G_AR`

Đẳng thức này kiểm tra phép cộng, không chứng minh các nguồn đã được ghép đúng. Hai dòng bị ghép nhầm vẫn có thể cho tổng khớp.

`G_DA` không tự có nghĩa là “người bệnh phải chịu”. `G_AR` không tự có nghĩa là “bên bảo hiểm còn nợ”. Tên trung tính phù hợp trong báo cáo học tập là **khoảng cách cần giải thích theo nguồn**, kèm trạng thái dữ liệu. Muốn gắn một lý do giả lập, phải trỏ tới lý do đã có trên phiếu; không suy luận từ giá trị chênh lệch.

### 3.3. Quy tắc chỉ có hiệu lực trong ví dụ

Giảng viên quy định bộ dữ liệu gốc của bài có các điểm nguyên không âm và các dòng hoàn chỉnh thỏa `R ≤ A ≤ D`. Đây là quy tắc kiểm tra của bài tập, không phải quy luật áp dụng cho hoạt động bảo hiểm thực tế.

Nếu thấy `A > D`, `R > A` hoặc điểm âm trong một bản nhập lại, đánh dấu **khác quy tắc bộ đề** và yêu cầu nguồn đầu vào được làm rõ. Không tự cắt điểm về giới hạn, tự lấy trị tuyệt đối hoặc chuyển phần chênh sang dòng khác để ép bảng cân bằng.

## 4. Dữ liệu tối thiểu để tái lập một bảng đối chiếu

### 4.1. Bốn nhóm dữ liệu

| Nhóm | Trường cần có | Vì sao cần |
|---|---|---|
| Dòng gốc | Mã dòng, kỳ mô phỏng, mã lượt khám, mã chỉ định, tham chiếu hồ sơ | Xác định đơn vị đang đối chiếu; kiểm tra nhầm người hoặc nhầm lượt |
| Phiếu đề nghị | Mã phiếu, phiên bản, mã dòng, `D`, trạng thái hiệu lực | Không cộng cả phiên bản cũ và mới |
| Phiếu duyệt | Mã phiếu, phiên bản, mã dòng và phiên bản đề nghị được phản hồi, `A`, nhãn lý do được cấp | Không áp phản hồi của bản trước cho bản sau |
| Phiếu xác nhận đã nhận | Mã phiếu giả lập duy nhất, mã dòng, tham chiếu phiếu duyệt, điểm, mốc ghi nhận | Loại trùng phiếu và xác định đúng phạm vi điểm được cộng |

Ngoài các giá trị trên, mỗi bản tổng hợp lưu mã ảnh chụp dữ liệu và mốc chốt mô phỏng. Mốc `T0`, `T1` trong bài là thứ tự sự kiện lớp học, không phải thời hạn thanh toán hoặc thời hạn pháp lý.

### 4.2. Đừng để phép nối làm nhân số liệu

Nếu một dòng được duyệt `450` điểm có hai phiếu xác nhận lần lượt `180` và `120` điểm, `R` của dòng là `300`, còn `A` vẫn là `450`. Một bảng chi tiết có thể lặp `A = 450` trên cả hai hàng để người đọc nhìn được tham chiếu. Cộng trực tiếp hai hàng này sẽ thành `900` và làm sai tổng duyệt.

Cách mô tả yêu cầu phù hợp là: tổng hợp các phiếu xác nhận không trùng về một giá trị `R` cho từng khóa dòng trước, sau đó mới đặt cạnh một giá trị `D` và một giá trị `A` đang có hiệu lực. Giữ danh sách mã phiếu đóng góp vào `R` để người học truy ngược được tổng.

Đây là quy tắc tổng hợp dữ liệu lớp học, không phải quy trình chia hoặc chuyển tiền.

## 5. Sản phẩm mẫu: một ảnh chụp dữ liệu có phiếu chưa ghép

### 5.1. Đầu vào đã chốt

Bộ đề `BT-DS02`, kỳ giả lập `K-M01`, được giảng viên chốt tại `T0`. Có bốn dòng đối chiếu `DC01` đến `DC04`. Mỗi dòng có một phiếu đề nghị phiên bản `v1` và một phiếu duyệt phản hồi đúng `v1`. Các tham chiếu hồ sơ, lượt khám, chỉ định và kết quả đều hư cấu. Không cần đọc nội dung chuyên môn của dịch vụ để làm bài.

| Dòng | Hồ sơ / lượt khám | Chỉ định / tham chiếu kết quả | `D` | `A` | Nhãn từ phiếu duyệt giả lập |
|---|---|---|---:|---:|---|
| `DC01` | `NB-M01` / `LK-M01` | `CD-M01` / `KQ-M01/v1` | 500 | 450 | Phiếu ghi duyệt 450 điểm |
| `DC02` | `NB-M01` / `LK-M01` | `CD-M02` / `KQ-M02/v1` | 350 | 350 | Phiếu ghi duyệt 350 điểm |
| `DC03` | `NB-M02` / `LK-M02` | `CD-M03` / `KQ-M03/v1` | 250 | 200 | Phiếu ghi duyệt 200 điểm |
| `DC04` | `NB-M02` / `LK-M02` | `CD-M04` / Không có tham chiếu kết quả trong đề | 100 | 0 | Phiếu ghi không duyệt trong bộ đề |

Các giá trị `A` là dữ kiện đã cho, không yêu cầu giải thích vì sao từng dịch vụ được duyệt. Trường kết quả không được dùng để tự kết luận điều kiện hưởng hay lý do duyệt.

Tập phiếu xác nhận giả lập gồm:

| Mã phiếu | Tham chiếu đích | Điểm | Trạng thái dữ liệu ở `T0` |
|---|---|---:|---|
| `XN01` | `DC01`, phiếu duyệt của `DC01/v1` | 300 | Ghép được |
| `XN02` | `DC02`, phiếu duyệt của `DC02/v1` | 250 | Ghép được |
| `XN03` | `DC03`, phiếu duyệt của `DC03/v1` | 100 | Ghép được |
| `XN04` | Thiếu mã dòng đối chiếu | 80 | Chưa ghép được |

Giảng viên xác nhận tập phiếu của ảnh chụp `T0` là đầy đủ trong phạm vi bộ đề, `XN04` chưa có căn cứ liên kết với dòng nào và `DC04` không có điểm xác nhận đã nhận. Nhờ dữ kiện cuối cùng này, `R` của `DC04` được xác định là `0`, không phải giá trị bị điền thay cho ô trống.

### 5.2. Bảng đối chiếu có thể kiểm tra lại

| Dòng | `D` | `A` | `R` đã ghép | `G_DA` | `G_AR` | `G_DR` |
|---|---:|---:|---:|---:|---:|---:|
| `DC01` | 500 | 450 | 300 | 50 | 150 | 200 |
| `DC02` | 350 | 350 | 250 | 0 | 100 | 100 |
| `DC03` | 250 | 200 | 100 | 50 | 100 | 150 |
| `DC04` | 100 | 0 | 0 | 100 | 0 | 100 |
| **Tổng các dòng đã ghép** | **1.200** | **1.000** | **650** | **200** | **350** | **550** |

Tự kiểm tra các tổng:

- Tổng đề nghị: `500 + 350 + 250 + 100 = 1.200` điểm.
- Tổng duyệt: `450 + 350 + 200 + 0 = 1.000` điểm.
- Tổng xác nhận đã nhận đã ghép: `300 + 250 + 100 + 0 = 650` điểm.
- Khoảng cách đề nghị so với duyệt: `1.200 - 1.000 = 200` điểm.
- Khoảng cách duyệt so với điểm xác nhận đã nhận: `1.000 - 650 = 350` điểm.
- Khoảng cách đề nghị so với điểm xác nhận đã nhận: `1.200 - 650 = 550 = 200 + 350` điểm.

Riêng tập phiếu xác nhận có `730` điểm, gồm `650` điểm đã ghép và `80` điểm chưa ghép. Không lấy `730` trừ trực tiếp khỏi tổng duyệt `1.000` rồi báo `270` là khoảng cách của bốn dòng. Hai phía phép trừ đó không cùng phạm vi liên kết.

### 5.3. Cách kết luận đúng phạm vi

Một ghi chú có thể viết:

> Ảnh chụp `BT-DS02/K-M01/T0` có bốn dòng hoàn chỉnh về đề nghị và duyệt. Tổng điểm đề nghị là 1.200, tổng điểm duyệt là 1.000. Tổng điểm xác nhận đã nhận ghép được là 650; khoảng cách từ duyệt đến điểm đã ghép là 350. Có một phiếu 80 điểm chưa xác định được dòng đích, được trình bày riêng và chưa tham gia tổng theo dòng.

Ghi chú trên nói rõ nguồn, phạm vi và giới hạn kết luận. Nó không tuyên bố bộ dữ liệu đã hết ngoại lệ, không xác nhận bên nào phải trả phần chênh và không hướng dẫn hành động với tiền thật.

### 5.4. Bộ tiêu chí nghiệm thu cho sản phẩm mẫu

Đầu vào là các phiếu của mục 5.1; đầu ra gồm bảng ở mục 5.2, ghi chú ở mục 5.3 và danh sách ngoại lệ dưới đây. Đây là tiêu chí kiểm tra mô hình lớp học, không phải chỉ dẫn gửi hồ sơ hoặc thực hiện giao dịch.

| Mã kiểm tra | Cho trước | Khi kiểm tra | Kết quả phải quan sát được |
|---|---|---|---|
| `KT01` | Ảnh chụp `BT-DS02/K-M01/T0` có bốn dòng `v1` đã cấp | Tái lập bảng theo từng dòng | Có đúng bốn dòng; `D = 1.200`, `A = 1.000`, `R đã ghép = 650`; không nhân dòng chỉ vì cùng tham chiếu hồ sơ |
| `KT02` | `XN04` có 80 điểm nhưng thiếu dòng đích | Kiểm tra tổng và danh sách ngoại lệ | Tổng phiếu 730 được giải thích bằng 650 đã ghép cộng 80 chưa ghép; `G_AR = 350` theo tập bốn dòng, không phải 270 |
| `KT03` | `DC04` có phiếu duyệt ghi 0 và căn cứ không có điểm nhận ở `T0` | Xem giá trị và căn cứ | `A = 0`, `R = 0` là hai giá trị đã biết; `G_DA = 100`, `G_AR = 0`, không có nhãn thiếu dữ kiện |
| `KT04` | Người kiểm tra chọn `R = 300` của `DC01` | Lần theo nguồn đã cấp | Thấy `XN01` và tham chiếu phiếu duyệt của `DC01/v1`; không cần đọc nội dung kết quả y khoa |
| `KT05` | Sau `T0` có thay đổi chỉ định hoặc kết quả nhưng chưa cấp phiếu thay thế | Xem ảnh chụp cũ và danh sách cần rà soát | `T0` không bị sửa; ghi riêng sự kiện và phần dữ liệu chưa được xác định cho ảnh chụp mới |

**Danh sách ngoại lệ hoàn chỉnh tại T0:** `XN04`; dấu hiệu: thiếu mã dòng đích; giá trị: 80 điểm; căn cứ: hàng `XN04` trong tập phiếu mục 5.1; phân công: người chuẩn bị bộ đề làm rõ tham chiếu, người đối chiếu chỉ ghi chú; trạng thái: chưa ghép. Hai trạng thái cuối của sản phẩm là **đã tổng hợp ảnh chụp = có** và **đã làm rõ toàn bộ liên kết = chưa**. Không có hành động thu, chi hoặc chuyển điểm sang một bên chịu trách nhiệm.

**Bốn điểm phân tích thiết kế:**

1. **Khóa dòng kèm phiên bản thay vì khóa hồ sơ:** hai dòng có thể thuộc cùng hồ sơ nhưng có đề nghị khác nhau; giữ khóa này tránh gộp nhầm dịch vụ khi liên kết hồ sơ trùng thay đổi.
2. **Tách tổng theo dòng và tổng phiếu:** bảng bốn dòng cần 650 điểm đã ghép, trong khi tập phiếu có 730 điểm. Giữ hai tổng cùng nhãn phạm vi giúp người đọc thấy ngoại lệ thay vì hiểu nhầm đã nhận đủ căn cứ theo dòng.
3. **Giữ căn cứ của số không:** giá trị 0 của `DC04` được đề xác nhận; nếu không có căn cứ đó, giao diện phải thể hiện thiếu dữ kiện. Thiết kế này ngăn một ô rỗng tạo ra kết luận không duyệt hoặc không có điểm nhận.
4. **Truy vết theo vai trò và ảnh chụp:** người đọc tổng không cần xem chi tiết kết quả; người kiểm tra được dùng mã phiếu trong phạm vi được cấp. Ảnh chụp mới lưu quan hệ thay thế để không biến lịch sử đã báo cáo thành dữ liệu khác.

**Nhánh ngoại lệ đầu-cuối:** `XN04` thiếu đích → ghi ngoại lệ 80 điểm → vẫn xuất bảng `T0` với cảnh báo → chỉ khi bộ đề bổ sung căn cứ hợp lệ mới tạo ảnh chụp mới và kiểm tra lại liên kết. Không tự gán `XN04` cho `DC03` vì 80 nhỏ hơn khoảng cách 100; sự phù hợp số học không thay được căn cứ nguồn.

## 6. Luồng đối chiếu đề xuất cho bài tập

Sơ đồ sau kiểm tra từng dòng trong cùng ảnh chụp; một ngoại lệ không làm các dòng đủ dữ kiện mất khả năng tổng hợp, nhưng phải xuất hiện riêng trong kết quả.

```mermaid
flowchart TD
    A["Chốt ảnh chụp và phạm vi lớp học"] --> B["Xét từng dòng và phiên bản hiệu lực"]
    B --> C{"Đủ khóa và liên kết phiên bản?"}
    C -->|Không| X["Ghi phiếu chưa ghép hoặc thiếu phiên bản"]
    C -->|Có| D["Kiểm tra mã phiếu lặp và xung đột"]
    D --> E{"Dòng đủ dữ kiện và nguồn thống nhất?"}
    E -->|Không| Y["Giữ ô chưa đủ dữ kiện và căn cứ ngoại lệ"]
    E -->|Có| F["Gom phiếu xác nhận không trùng theo dòng"]
    F --> G["Tính khoảng cách trên cùng tập dòng"]
    G --> H["Kiểm tra phép cộng và truy nguồn"]
    H --> I["Lưu bảng cùng danh sách ngoại lệ tách biệt"]
    X --> I
    Y --> I
    I --> J["Có căn cứ bổ sung thì tạo ảnh chụp mới"]
    J --> A
```


### Bước 1. Chốt phạm vi ảnh chụp

Ghi bộ đề, kỳ mô phỏng, mốc chốt và trạng thái đầy đủ của từng nguồn. Không trộn phiếu đề nghị tại `T0` với phiếu xác nhận cập nhật tới `T2` mà vẫn đặt tên báo cáo là `T0`.

### Bước 2. Chọn dòng và phiên bản hiệu lực

Từ danh sách phiên bản được giảng viên cấp, chọn đúng bản đề nghị và phản hồi đang được chỉ định dùng. Một bản phản hồi cho `v1` không được tự coi là phản hồi cho `v2`. Nếu đề không nói bản nào hiệu lực, ghi rõ chưa xác định phiên bản và dừng tính các cột phụ thuộc.

### Bước 3. Kiểm tra liên kết và trùng phiếu

Kiểm tra mã dòng, mã phiên bản và tham chiếu phiếu. Phiếu `XN02` xuất hiện hai lần với cùng mã và cùng nội dung chỉ được tính một lần. Hai phiếu khác mã không bị xóa chỉ vì cùng có `100` điểm. Cùng mã nhưng khác nội dung là xung đột nguồn cần làm rõ, không được chọn tùy ý bản đến sau.

### Bước 4. Tính riêng từng nhóm tổng

Tạo tổng theo dòng cho dữ liệu đã ghép; giữ riêng danh sách chưa ghép, thiếu phiên bản, thiếu điểm và xung đột. Khi có dòng chưa đủ `A` hoặc `R`, không gộp nó vào một tổng mang nhãn “đầy đủ ba mốc”. Có thể trình bày tổng từng cột nhưng phải kèm số dòng hợp lệ và cảnh báo các tổng không cùng tập dòng.

### Bước 5. Gắn ngoại lệ với căn cứ cụ thể

Một ngoại lệ cần nêu ít nhất: mã dòng hoặc mã phiếu, điều kiện không đạt, giá trị quan sát, tham chiếu nguồn, người/nhóm lớp học được phân công kiểm tra và trạng thái xử lý. Lý do “số không khớp” quá rộng; “`XN04` thiếu mã dòng, 80 điểm chưa ghép” có thể kiểm tra được.

### Bước 6. Lưu kết quả và lịch sử thay đổi

Lưu ảnh chụp bảng, công thức tổng hợp và mã nguồn góp vào từng dòng. Khi có dữ kiện bổ sung, tạo ảnh chụp mới thay vì sửa âm thầm kết luận cũ. Đánh dấu phiên bản báo cáo nào thay thế phiên bản nào và phần thay đổi do dữ kiện nào.

## 7. Ngoại lệ thường gặp và giới hạn xử lý

| Dấu hiệu | Điều có thể kết luận | Điều phải tránh |
|---|---|---|
| Đề nghị có điểm, chưa có phiếu duyệt | Chưa đủ dữ kiện cho `A`, `G_DA`, `G_AR` | Ghi `A = 0` rồi coi toàn bộ đề nghị là không được duyệt |
| Có duyệt, nguồn xác nhận chưa được chốt đầy đủ | Chưa đủ dữ kiện xác định `R` của ảnh chụp | Tuyên bố chưa nhận gì chỉ vì chưa nhìn thấy phiếu |
| Có phiếu xác nhận nhưng thiếu mã đích | Có điểm chưa ghép cần trình bày riêng | Ghép vào dòng có chênh lệch gần bằng nhất |
| Một phiếu lặp lại khi nhập dữ liệu | Có nguy cơ cộng trùng | Cộng thêm điểm hoặc xóa mọi phiếu cùng giá trị |
| Cùng mã phiếu, khác số điểm | Có xung đột phiên bản hoặc nội dung nguồn | Lấy số nhỏ hơn, số lớn hơn hoặc bản đến sau mà không có căn cứ |
| Tổng cột khớp nhưng mã dòng khác nhau | Chỉ phép cộng đang khớp | Kết luận mọi liên kết đều đúng |
| Khoảng cách lớn hơn ở ảnh chụp sau | Cần so sánh thay đổi nguồn và phạm vi | Quy kết sai sót cho một bên từ tổng chênh lệch |
| Có giá trị ngoài quy tắc `R ≤ A ≤ D` của bộ đề | Bản dữ liệu không thỏa điều kiện bài tập | Tự điều chỉnh điểm để biểu đồ đẹp hoặc bảng cân |

Một kết quả đối chiếu có thể hoàn thành bước tính toán nhưng vẫn còn ngoại lệ mở. Cần tách hai trạng thái này trên màn hình: **đã tổng hợp ảnh chụp** và **đã làm rõ toàn bộ liên kết**. Không dùng một dấu “hoàn tất” chung để che mất phiếu chưa ghép.

## 8. Những thay đổi nghiệp vụ cần giữ dấu vết

### 8.1. Lịch hẹn trùng và hồ sơ trùng

Giả sử `LH-M01` và `LH-M01B` cùng trỏ đến `LK-M01`. Đây là tín hiệu rà soát quan hệ lịch hẹn, không phải căn cứ nhân đôi các điểm của `DC01` và `DC02`. Danh sách dòng dịch vụ là nguồn xác định số dòng được tổng hợp.

Nếu `NB-M01B` được xác nhận là hồ sơ trùng của `NB-M01` trong một quyết định giả lập đã phê chuẩn, lưu mã quyết định, mã trước và sau, phạm vi tác động và người xác nhận. Giữ nguyên lịch sử phiếu gốc. Không gộp hoặc xóa hai dòng đối chiếu chỉ vì hai hồ sơ nay có cùng tham chiếu người bệnh.

### 8.2. Dịch vụ bị hủy sau khi đã có phiếu xác nhận

Nếu ở `T1` giảng viên bổ sung thông báo hủy cho chỉ định gắn với `DC02`, ghi nhận đây là sự kiện mới cần làm rõ ảnh hưởng đến các phiên bản liên quan. Không tự đặt `D`, `A` hoặc `R` về không; không xóa `XN02`; không suy ra cách thu hồi hay hoàn trả.

Muốn tính một bảng mới, bộ đề phải cấp rõ phiên bản đề nghị, phản hồi và phạm vi các phiếu còn được sử dụng. Trong lúc thiếu dữ kiện đó, báo cáo giữ được kết quả `T0` và đánh dấu `DC02` cần rà soát ở `T1`. Bài không đưa ra cơ chế xử lý tiền sau hủy dịch vụ.

### 8.3. Kết quả có phiên bản điều chỉnh

Nếu `KQ-M03/v2` thay thế `KQ-M03/v1`, giữ quan hệ trước/sau và tham chiếu sự kiện điều chỉnh. Người học không đọc nội dung y khoa để quyết định thay đổi điểm. Chỉ khi bộ đề cấp một thay đổi rõ ràng của dữ liệu đối chiếu, ví dụ phiếu đề nghị `v2`, mới mở nhánh kiểm tra phiên bản tương ứng.

Không được cộng cả đề nghị `v1` và `v2` như hai dịch vụ; cũng không được chuyển phiếu duyệt của `v1` sang `v2` mà không có liên kết đầu vào được xác nhận. Phiên bản kết quả, phiên bản đề nghị và phiên bản phản hồi có vòng đời riêng.

## 9. Quyền truy cập và phân vai trong môi trường giả lập

| Vai trò lớp học | Được xem hoặc thực hiện | Giới hạn |
|---|---|---|
| Người chuẩn bị bộ đề | Cấp các phiếu giả lập và danh sách phiên bản hiệu lực | Không ghi đè ảnh chụp đã phát hành mà không tạo phiên bản mới |
| Người đối chiếu | Xem mã dòng cần thiết, ba mốc điểm, tham chiếu nguồn; tạo ghi chú ngoại lệ | Không tự sửa điểm trên phiếu nguồn hoặc tự phê chuẩn liên kết hồ sơ trùng |
| Người kiểm tra độc lập | Kiểm tra lại liên kết, phép cộng và thay đổi giữa các ảnh chụp | Không kết luận quyền lợi, nghĩa vụ hoặc chất lượng lâm sàng từ số điểm |
| Người đọc bản tổng hợp | Xem tổng, độ bao phủ, số ngoại lệ theo phạm vi được cấp | Không mặc nhiên được xem chi tiết hồ sơ hay nội dung kết quả |

Ví dụ này chỉ cần mã giả lập và tham chiếu phiên bản; không đưa thông tin định danh thật hoặc nội dung kết quả vào màn hình đối chiếu. Quyền xem bảng tổng không đồng nghĩa với quyền xem mọi dữ liệu nguồn.

Ba mốc `D`, `A`, `R` cũng chưa tạo được bảng “phần viện phí từng bên chịu”. Trong báo cáo học tập, nếu chưa có dữ kiện riêng về phân vai thì ghi **không xác định từ dữ liệu bài này**. Tuyệt đối không gán `D - A` cho người bệnh hoặc gán `A - R` cho bên bảo hiểm. Việc phân loại điểm theo vai trò giả lập, nếu có ở một bộ đề khác, phải được cấp thành dữ liệu riêng và vẫn không đại diện nghĩa vụ thực tế.

## 10. Yêu cầu đầu ra có thể kiểm chứng

Khi đặc tả một màn hình đối chiếu cho bộ đề này, cần thể hiện được:

1. Bộ dữ liệu, kỳ mô phỏng, mốc chốt và trạng thái đầy đủ của từng nguồn.
2. Mỗi dòng có khóa, phiên bản đề nghị, phiên bản phản hồi và danh sách mã phiếu đóng góp vào `R`.
3. Ô thiếu dữ kiện khác với ô có giá trị bằng không đã xác định.
4. Ba mốc điểm cùng hai khoảng cách `D - A`, `A - R`; có thể truy về phép tính từng dòng.
5. Tổng theo dòng đã ghép tách riêng tổng phiếu chưa ghép và số ngoại lệ.
6. Số dòng tham gia từng tổng; cảnh báo khi hai tổng không cùng tập dòng.
7. Sự kiện thay đổi hồ sơ, chỉ định hoặc kết quả chỉ tạo yêu cầu kiểm tra, không tự thay số liệu nguồn.
8. Nhật ký ghi ai tạo ghi chú, ai xác nhận căn cứ, lúc nào và từ ảnh chụp nào sang ảnh chụp nào.

Với dữ liệu `T0`, đầu ra phải tái lập được `D = 1.200`, `A = 1.000`, `R đã ghép = 650`, `G_DA = 200`, `G_AR = 350`, cùng một phiếu chưa ghép `80` điểm. Nếu một màn hình chỉ hiện ba tổng mà không cho biết `XN04` bị tách riêng, người đọc không đủ thông tin để hiểu kết quả.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa có thể kiểm tra |
|---|---|---|
| Điền `A = 0` khi chưa có phiếu duyệt | Nhầm trạng thái chưa biết với số đã xác nhận; tạo ra một khoảng cách không có căn cứ | Sai: ô trống → 0. Đúng: ghi chưa đủ dữ kiện và không tính `G_DA`, `G_AR` của dòng cho tới khi có nguồn `A` |
| Có phiếu duyệt 450 thì chép `R = 450` | Đồng nhất mốc phản hồi với mốc xác nhận; che mất khoảng cách giữa hai nguồn | Lấy `A` từ phiếu duyệt, chỉ lấy `R` từ tập phiếu xác nhận đã ghép; `DC01` phải là 450 và 300 tại `T0` |
| Cộng 80 điểm của `XN04` vào dòng có khoảng cách gần nhất | Dùng số học để đoán liên kết; tổng có thể đẹp nhưng truy vết sai | Giữ `XN04` trong nhóm chưa ghép; tổng đã ghép 650 và chưa ghép 80 được ghi riêng, chỉ đổi khi có căn cứ bổ sung |
| Lặp lại `A` trên từng phiếu xác nhận rồi cộng cả cột | Phép nối một-nhiều nhân bản điểm duyệt; một dòng 450 có thể thành 900 | Gom các phiếu xác nhận về đúng một `R` cho mỗi khóa trước; giữ một `A` hiệu lực và danh sách phiếu đóng góp |
| Xóa mọi phiếu có cùng số điểm để loại trùng | Giá trị bằng nhau không phải định danh; hai phiếu khác mã có thể đều hợp lệ | Chỉ coi bản lặp khi mã và nội dung cùng khớp; cùng mã khác điểm là xung đột cần làm rõ, không chọn tùy ý |
| Kết quả có `v2` thì cộng thêm đề nghị hoặc mang duyệt `v1` sang | Nhầm vòng đời kết quả với vòng đời phiếu đề nghị; làm tăng dòng hoặc ghép sai phiên bản | Giữ quan hệ trước/sau của kết quả; chờ bộ đề cấp liên kết và phiên bản phiếu, không tự đổi `D`, `A`, `R` |
| Ghi `D - A` là phần người bệnh chịu | Điểm chênh không chứa quy tắc phân vai; gán nghĩa vụ không có trong bộ đề | Đổi nhãn thành khoảng cách cần giải thích theo nguồn; phần từng bên chịu ghi không xác định từ dữ liệu bài này |

## Bài thực hành

Mỗi biến thể sau bắt đầu lại từ `T0`; không cộng dồn các thay đổi giữa các câu.

### Bài 1 — Biến thể A: nhập lại phiếu đã có

Bản nhập mới chứa thêm một bản sao của `XN02`, giữ nguyên mã, tham chiếu và `250` điểm. Xác định `R` đã ghép sau kiểm tra trùng và giải thích vì sao tổng không tăng. Chỉ ra thông tin cần lưu để người kiểm tra thấy đã phát hiện bản lặp mà không làm mất phiếu gốc.

### Bài 2 — Biến thể B: bổ sung căn cứ cho phiếu chưa ghép

Giảng viên cấp bản bổ sung hợp lệ cho `XN04`: cùng một phiếu `80` điểm, được xác nhận trỏ đến `DC03` và phiếu duyệt `v1` của dòng đó. Phiếu cũ được thay bằng bản bổ sung, không tạo thêm một phiếu điểm mới. Tính lại `R`, `G_AR` của `DC03`, tổng `R` đã ghép, tổng `G_AR` và tổng chưa ghép. Tạo ảnh chụp mới, không sửa kết luận lịch sử tại `T0`.

### Bài 3 — Biến thể C: nguồn phản hồi chưa đầy đủ

Giảng viên thu hồi dữ kiện `A = 200` của `DC03` và ghi rõ dòng đó chưa có phiếu duyệt xác nhận trong bản đề mới. Không có thông tin thay thế. Xác định các cột phải chuyển sang “chưa đủ dữ kiện”, cách trình bày `XN03` khi thiếu tham chiếu duyệt được xác nhận, và vì sao không thể dùng tổng `A = 1.000` của `T0` như tổng của bản đề mới.

### Bài 4 — Biến thể D: thiết kế ảnh chụp mới có nhiều thay đổi

Bắt đầu độc lập từ `T0`. Ở ảnh chụp dự kiến `T1-D`, bộ đề cấp hai thẻ sự kiện: thông báo hủy chỉ định gắn `DC02` sau khi đã có `XN02`, và quan hệ `KQ-M03/v2` thay thế `KQ-M03/v1`. Không có phiếu đề nghị, phiếu duyệt hay xác nhận đã nhận phiên bản mới; đề cũng chưa xác nhận các phiếu cũ còn là cơ sở hiệu lực cho `T1-D`. Một người có vai trò đọc tổng yêu cầu mở toàn bộ chi tiết kết quả.

Tạo bảng bốn dòng gồm: mã dòng, có sự kiện ảnh hưởng hay không, cách giữ số lịch sử `T0`, trạng thái căn cứ cho `T1-D`, nguồn cần bổ sung. Viết ba tiêu chí Cho trước–Khi–Thì để kiểm tra: không sửa lịch sử, không tự chuyển phiên bản phiếu, và không mở rộng quyền xem. Không tính một tổng `T1-D` bằng cách mang nguyên tổng `T0` sang khi chưa xác nhận phạm vi mới.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1 — Biến thể A.**

- Biến thể A giữ `R đã ghép = 650`, `G_AR = 350`; bản sao không làm tăng điểm.

`XN02` gốc vẫn đóng góp 250 điểm cho `DC02`; bản nhập lặp không đóng góp thêm. Ghi nhận mã phiếu, mã lần nhập và kết quả nhận diện bản lặp trong ghi chú kiểm tra để giải thích vì sao số hàng nhập tăng nhưng tổng không đổi. Không xóa dấu vết phát hiện lặp và không xóa phiếu gốc.

**Bài 2 — Biến thể B.**

- Biến thể B có `R` của `DC03 = 180`, `G_AR` của `DC03 = 20`; tổng `R đã ghép = 730`, tổng `G_AR = 270`, tổng chưa ghép `= 0`. Tổng đề nghị và tổng duyệt giữ nguyên. Kiểm tra `1.200 - 730 = 470 = 200 + 270`.

Lý do thay đổi là cùng `XN04` nay có căn cứ ghép hợp lệ, không phải xuất hiện thêm 80 điểm trong tập phiếu. Tạo ảnh chụp `T1-B` liên kết với `T0`; danh sách nguồn của `DC03` thành `XN03` và `XN04`. Tổng điểm toàn tập phiếu vẫn 730, còn nhóm chưa ghép giảm từ 80 xuống 0. Giữ kết luận `T0` để người đọc thấy sự thay đổi do bổ sung tham chiếu.

**Bài 3 — Biến thể C.**

- Biến thể C không có một tổng đầy đủ ba mốc cho cả bốn dòng. Cần nêu rõ tập dòng đủ điều kiện tổng hợp và những tham chiếu đang chờ làm rõ, không bù ô thiếu bằng số không.

`DC03` còn `D = 250` nhưng `A`, `G_DA`, `G_AR` chưa xác định. `XN03` vẫn tồn tại với 100 điểm quan sát được nhưng tham chiếu duyệt chưa được xác nhận nên không tham gia `R đã ghép` của dòng; `R` và `G_DR` theo dòng đó cũng chưa đủ dữ kiện. Không xóa phiếu hoặc đổi nó thành số 0.

Có thể xuất một bảng con hoàn chỉnh gồm `DC01`, `DC02`, `DC04`: `D = 950`, `A = 800`, `R đã ghép = 550`, `G_DA = 150`, `G_AR = 250`, `G_DR = 400`. Bảng con ghi rõ độ bao phủ 3/4 dòng. Trình bày riêng `XN03 = 100` đang chờ tham chiếu duyệt và `XN04 = 80` thiếu đích; tổng phiếu chưa đưa vào bảng con là 180, tách hai nguyên nhân. Tổng `D` của cả bốn dòng vẫn biết là 1.200 nhưng không dùng cùng tổng `A = 800` của ba dòng để tính khoảng cách toàn bộ.

**Bài 4 — Biến thể D.**

Trong cột số lịch sử dưới đây, thứ tự luôn là `D / A / R đã ghép`; các giá trị chỉ thuộc ảnh chụp `T0`.

| Dòng | Sự kiện được cấp | Giữ lịch sử `T0` | Căn cứ cho `T1-D` | Cần bổ sung |
|---|---|---|---|---|
| `DC01` | Không có sự kiện riêng | Giữ 500 / 450 / 300 | Chưa xác nhận hiệu lực trong ảnh chụp mới | Xác nhận nguồn và phạm vi `T1-D` |
| `DC02` | Thông báo hủy sau `XN02` | Giữ 350 / 350 / 250 và phiếu gốc | Chờ làm rõ tác động; không tự đặt 0 | Phiên bản được chỉ định dùng sau sự kiện hủy |
| `DC03` | Kết quả `v2` thay `v1` | Giữ 250 / 200 / 100 và quan hệ phiên bản | Chưa có căn cứ đổi hoặc mang điểm sang | Liên kết kết quả và bộ phiếu hiệu lực của ảnh chụp mới |
| `DC04` | Không có sự kiện riêng | Giữ 100 / 0 / 0 cùng căn cứ của số không | Chưa xác nhận hiệu lực trong ảnh chụp mới | Xác nhận nguồn và phạm vi `T1-D` |

Ba tiêu chí chấp nhận:

1. **Cho trước** `T0` đã lưu và thông báo hủy mới; **khi** tạo bản nháp `T1-D`; **thì** truy xuất `T0` vẫn có `XN02` và bốn dòng số cũ, còn ảnh hưởng hủy chỉ xuất hiện dưới dạng sự kiện cần làm rõ. Lịch sử khác với dữ liệu đang chờ hiệu lực.
2. **Cho trước** kết quả `v2` nhưng không có bộ phiếu thay thế; **khi** rà soát `DC03`; **thì** không thêm dòng và không coi duyệt của đề nghị `v1` là duyệt cho một đề nghị `v2` chưa được cấp. Vòng đời các đối tượng là riêng biệt.
3. **Cho trước** người đọc chỉ được xem tổng; **khi** họ yêu cầu mở chi tiết kết quả; **thì** vẫn chỉ hiển thị phần tổng được cấp, không hiện chi tiết kết quả. Yêu cầu mở rộng quyền không phải bằng chứng đã được cấp quyền.

Không có tổng đầy đủ ba mốc của `T1-D` cho tới khi bộ đề xác định nguồn hiệu lực; đây là giới hạn dữ kiện, không phải kết luận về quyền lợi, tiền hoặc nội dung y khoa.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một phiếu ghi duyệt 450 điểm không chứng minh có 450 điểm xác nhận đã nhận?
2. Điều kiện nào làm ô `R = 0` trở thành giá trị đã biết thay vì ô thiếu dữ kiện?
3. Đẳng thức `D - R = (D - A) + (A - R)` đúng có đủ để chứng minh ghép đúng đối tượng không? Vì sao?
4. Hai phiếu khác mã cùng có 100 điểm có phải luôn là bản trùng không? Trường hợp nào phải ghi xung đột thay vì loại bản lặp?
5. Vì sao sự kiện gộp hồ sơ hoặc có kết quả phiên bản mới không tự tạo thêm dòng đối chiếu?
6. Một bảng đã tổng hợp xong nhưng còn phiếu chưa ghép nên hiển thị những trạng thái nào, và có thể gán phần chênh cho từng bên không?

<details>
<summary>Đáp án gợi ý Câu hỏi 1–6</summary>

1. `A` là giá trị trên phiếu duyệt, còn `R` đến từ các phiếu xác nhận đã ghép và không trùng. Hai mốc là hai nguồn riêng; không được tự tạo nguồn thứ hai từ nguồn thứ nhất.
2. Bộ đề phải chốt đủ nguồn trong phạm vi ảnh chụp và xác nhận dòng không có điểm nhận, như `DC04` ở `T0`. Chỉ không nhìn thấy phiếu trong nguồn chưa đủ thì vẫn chưa biết `R`.
3. Không. Đây là đẳng thức số học khi các giá trị xác định; nó vẫn có thể đúng với các nguồn bị ghép nhầm dòng. Cần kiểm tra khóa, phiên bản và danh sách phiếu ngoài kiểm tra phép cộng.
4. Không; số điểm bằng nhau không thay được mã định danh. Cùng mã và cùng nội dung mới là bản lặp ở bài này; cùng mã nhưng khác nội dung phải ghi xung đột, chưa chọn bản nào làm nguồn cho đến khi có căn cứ.
5. Hồ sơ và kết quả là tham chiếu của dòng, không phải đơn vị tự sinh điểm. Giữ lịch sử liên kết và quan hệ phiên bản; số dòng và điểm chỉ thay khi bộ đề cấp căn cứ tương ứng, không do người học tự suy ra.
6. Hiển thị riêng “đã tổng hợp ảnh chụp” và “đã làm rõ toàn bộ liên kết”; trạng thái thứ nhất có thể có trong khi thứ hai chưa. Các khoảng cách chỉ là điểm cần giải thích theo nguồn, không đủ dữ kiện phân chia nghĩa vụ cho người bệnh, cơ sở hay bên bảo hiểm.

</details>

## Checklist trước khi xuất bản

- [ ] Gắn bộ đề, kỳ, mốc chốt và tình trạng đầy đủ của từng nguồn vào ảnh chụp báo cáo.
- [ ] Kiểm tra khóa dòng và phiên bản đề nghị; không ghép theo họ tên, vị trí hàng hoặc số điểm gần nhau.
- [ ] Lấy `D`, `A`, `R` từ ba nguồn tách biệt; không tự tạo `R` từ phiếu duyệt.
- [ ] Ghi căn cứ cho mỗi số không đã xác định; giữ ô thiếu dữ kiện và các cột phụ thuộc không tính được.
- [ ] Gom các phiếu xác nhận không trùng theo dòng trước khi cộng điểm duyệt; còn danh sách mã phiếu đóng góp vào tổng.
- [ ] Tách phiếu chưa ghép, thiếu phiên bản và xung đột nội dung; phân công kiểm tra cùng căn cứ quan sát được.
- [ ] Chỉ tính khoảng cách từ cùng tập dòng đủ dữ kiện; hiển thị số dòng tham gia mỗi tổng.
- [ ] Đối chiếu tổng tập phiếu với tổng đã ghép và tổng tách riêng; không ép chênh lệch về không.
- [ ] Giữ nguyên ảnh chụp cũ khi có thông báo hủy, liên kết hồ sơ trùng hoặc kết quả điều chỉnh; ghi rõ căn cứ cho ảnh chụp mới.
- [ ] Kiểm tra người đọc tổng không được xem chi tiết kết quả ngoài phạm vi đã cấp.
- [ ] Gắn nhãn điểm lớp học không quy đổi; không ghi kết luận quyền lợi, phần viện phí từng bên chịu hoặc hành động với tiền từ các khoảng cách.

## 11. Kết luận

Đối chiếu ba mốc bắt đầu từ việc xác định đúng dòng, đúng phiên bản và đúng ảnh chụp dữ liệu. Phép trừ chỉ có ý nghĩa sau khi ba nguồn đã được đặt trong cùng phạm vi. Một bảng đáng tin cậy giữ riêng dữ liệu chưa ghép, phân biệt thiếu với không, và cho phép đi từ tổng trở lại từng phiếu giả lập.

Trong phạm vi bài này, kết quả cuối là một bản giải thích có thể kiểm chứng về các điểm học tập và ngoại lệ còn mở. Nó không phải quyết định bảo hiểm, nghĩa vụ viện phí hay hướng dẫn thanh toán, pháp lý hoặc chăm sóc sức khỏe.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để tra khái niệm chất lượng dữ liệu, truy vết phiên bản và giới hạn quyền xem khi phân tích bảng ba mốc. Quy tắc `R ≤ A ≤ D`, mã phiếu và số điểm trong bài chỉ do bộ đề hư cấu quy định; không phải quy tắc bảo hiểm do các tài liệu này ban hành.

1. [W3C — Data on the Web Best Practices: Data Quality Vocabulary](https://www.w3.org/TR/vocab-dqv/). Tra cách mô tả phép đo, chú thích chất lượng và tính đầy đủ theo phạm vi tập dữ liệu; bài vận dụng để công bố số dòng đủ dữ kiện và ngoại lệ thay vì gọi một tổng thiếu nguồn là đầy đủ. Đây là Working Group Note, không phải quy định nghiệp vụ bảo hiểm.
2. [W3C — PROV-O: The PROV Ontology](https://www.w3.org/TR/prov-o/). Tra thông tin nguồn gốc và quan hệ `wasDerivedFrom`, `wasRevisionOf`; bài vận dụng để nối ảnh chụp mới với bản trước và giữ căn cứ thay đổi, không suy ra số điểm từ thay đổi kết quả.
3. [NIST — SP 800-53 Rev. 5: Security and Privacy Controls for Information Systems and Organizations](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final). Tra các nhóm Access Control và Audit and Accountability làm nền cho câu hỏi ai được xem phần nào và ai ghi nhận thay đổi trong bảng đối chiếu; không dùng nguồn này để kết luận quyền lợi hoặc nghĩa vụ thanh toán.
