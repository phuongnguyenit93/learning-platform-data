# Đối chiếu mã dịch vụ giữa tiếp đón, cận lâm sàng, viện phí và bảo hiểm

> **Trọng tâm bài học:** thiết kế liên kết có điều kiện giữa các mã dịch vụ ở từng phân hệ và truy vết được từng lần sử dụng đến viện phí, kết quả và hồ sơ chi trả. **Nguyên tắc cốt lõi:** đúng mã chưa có nghĩa là đúng quyền lợi hoặc đã thu tiền; luôn giữ riêng định danh dòng phát sinh, phiên bản áp dụng và trạng thái của mỗi nghiệp vụ.

## Mục tiêu học tập

- Phân biệt mã danh mục với định danh hồ sơ người bệnh, lịch hẹn, lượt khám, dòng chỉ định, kết quả và dòng viện phí.
- Thiết kế bảng ánh xạ có hệ mã, phạm vi, đơn vị, hiệu lực và thẩm quyền phê duyệt; phát hiện thiếu hoặc xung đột ánh xạ.
- Kiểm chứng liên kết xuyên phân hệ khi thông điệp đến muộn, được gửi lại hoặc sử dụng bí danh.
- Tính và đối chiếu riêng phần người bệnh chịu, phần đề nghị bên chi trả và dòng tiền trong bộ dữ liệu giả lập.
- Đặc tả kiểm soát hủy sau thu, gộp hồ sơ và điều chỉnh kết quả có lưu vết, không làm mất lượt sử dụng hoặc tạo khoản thu kép.

## 1. Bài toán nghiệp vụ: cùng một dịch vụ, nhiều cách định danh

Trong một cơ sở y tế, tiếp đón có thể dùng mã thuận tiện cho đặt lịch; bộ phận cận lâm sàng dùng mã để nhận và theo dõi yêu cầu thực hiện; viện phí dùng mã để lập khoản thu; phân hệ bảo hiểm dùng mã để lập dòng đề nghị thanh toán. Bốn mã khác nhau không nhất thiết là bốn dịch vụ khác nhau. Ngược lại, hai mã có cùng tên hiển thị cũng chưa chắc đại diện cho cùng một dịch vụ, đơn vị tính hoặc phạm vi quyền lợi.

**Đối chiếu mã dịch vụ là xác định quan hệ có điều kiện giữa các định danh, đồng thời giữ được dấu vết của từng lần sử dụng.** Kết quả cần trả lời được:

- Dịch vụ nào được người bệnh lựa chọn hoặc được ghi nhận trong lượt khám?
- Bộ phận thực hiện đã nhận đúng yêu cầu nào, với số lượng và đơn vị nào?
- Dòng viện phí nào phát sinh từ yêu cầu đó, được tính theo phiên bản giá nào?
- Dòng đề nghị bảo hiểm nào tương ứng, phần nào từng bên chịu và phần nào còn chờ xác nhận?
- Khi đổi mã, hủy dịch vụ hoặc sửa kết quả, các dòng liên quan có còn đối chiếu được không?

Bài học thuộc phân tích vận hành cơ sở y tế, từ đặt lịch và tiếp nhận đến chỉ định dịch vụ, trả kết quả và xử lý viện phí. Bài không lặp lại kỹ thuật BA cơ bản và không hướng dẫn chẩn đoán, lựa chọn điều trị hay thao tác chuyên môn cận lâm sàng.

**Quy ước dữ liệu:** mọi cơ sở, mã, ngày, quyền lợi và số tiền dưới đây đều giả lập. Đơn vị tiền là đồng. Các tỷ lệ bảo hiểm chỉ là quy tắc của tình huống học tập, không đại diện cho quy định pháp luật, hợp đồng hoặc chính sách thực tế.

## 2. Tách đúng các đối tượng trước khi ghép mã

Một sai lầm phổ biến là dùng một mã dịch vụ để thay cho cả lịch hẹn, lượt khám và dòng thu. Mã dịch vụ xác định một loại dịch vụ trong danh mục, không xác định một lần sử dụng cụ thể.

| Đối tượng | Ý nghĩa nghiệp vụ | Ví dụ giả lập | Không được đồng nhất với |
|---|---|---|---|
| Hồ sơ người bệnh | Định danh người bệnh và liên kết các lần sử dụng dịch vụ | `NB-0101` | Một lần đến cơ sở |
| Lịch hẹn | Kế hoạch đến vào một khoảng thời gian, có nguồn lực hoặc loại dịch vụ dự kiến | `LH-2101` | Dịch vụ chắc chắn đã thực hiện hoặc đã thu tiền |
| Lượt khám | Một lần tiếp nhận phục vụ theo phạm vi được cơ sở quy định | `LK-3101` | Toàn bộ lịch sử người bệnh |
| Chỉ định | Yêu cầu nghiệp vụ đã được người có thẩm quyền ghi nhận | `CD-4101` | Kết quả hoặc khoản thanh toán |
| Dòng dịch vụ được chỉ định | Một thành phần cụ thể của chỉ định, có mã, số lượng, trạng thái | `DCD-4101-01` | Mã danh mục dùng chung |
| Kết quả | Nội dung trả về cho một yêu cầu thực hiện, có thể có các phiên bản điều chỉnh | `KQ-5101`, phiên bản 1 | Một dịch vụ mới hoặc bằng chứng đã thanh toán |
| Dòng viện phí | Khoản phải thu hoặc điều chỉnh gắn với nguồn phát sinh | `VP-D6101` | Biên nhận tiền đã thu |
| Dòng đề nghị bảo hiểm | Khoản gửi bên chi trả theo bộ quy tắc và hồ sơ tương ứng | `BH-D7101` | Số tiền chắc chắn đã được chấp nhận hoặc đã nhận |

Nếu một chỉ định có ba dòng dịch vụ, việc đối chiếu nên xuống đến từng dòng. Ghép chỉ bằng `CD-4101` có thể khiến ba dòng viện phí bị nối với cả ba dòng kết quả, tạo ra chín cặp giả.

Mã người bệnh giúp truy vết chủ thể nhưng không phải khóa đủ để ghép dịch vụ: một người có thể có nhiều lượt khám và nhiều lần sử dụng cùng một dịch vụ. Tên dịch vụ và ngày cũng không phải khóa duy nhất. Cần duy trì chuỗi liên kết đến đúng lần phát sinh:

```mermaid
flowchart LR
    NB["Hồ sơ NB-0101"] --> LH["Lịch hẹn LH-2101 nếu có"]
    NB --> LK["Lượt khám LK-3101"]
    LH -->|Tham chiếu khi tiếp nhận| LK
    LK --> CD["Chỉ định CD-4101"]
    CD --> DCD["Dòng DCD-4101-01"]
    DM["Danh mục và ánh xạ có phiên bản"] -->|Phân giải mã cho dòng| DCD
    DCD --> TH["Yêu cầu thực hiện TH-8101"]
    TH --> KQ["Kết quả KQ-5101 và lịch sử phiên bản"]
    DCD --> VP["Dòng viện phí VP-D6101"]
    VP --> TT["Giao dịch thu, hoàn và bù trừ có tham chiếu"]
    DCD --> BH["Dòng đề nghị bảo hiểm BH-D7101"]
    BH --> XL["Kết quả xét và tiền nhận được theo dõi riêng"]
```

Lịch hẹn có thể bị hủy trước khi hình thành lượt khám. Một lượt khám cũng có thể phát sinh không qua lịch hẹn. Vì vậy, hệ thống phải cho phép liên kết lịch hẹn khi có, không bắt buộc tạo một lịch hẹn giả để đối chiếu mã.

## 3. Xây dựng trục danh mục và bảng ánh xạ

### 3.1. Mã chuẩn nội bộ không thay thế mã của từng hệ thống

Cơ sở có thể chọn một mã chuẩn nội bộ làm trục đối chiếu. Đây là định danh ổn định của khái niệm dịch vụ đã được quản trị, không phải một mã bảo hiểm tự tạo và không buộc mọi phân hệ đổi mã đang dùng.

Ví dụ tại cơ sở giả lập `CS-01`:

| Mã chuẩn nội bộ | Tên quy ước | Đơn vị | Tiếp đón | Cận lâm sàng | Viện phí | Bảo hiểm |
|---|---|---|---|---|---|---|
| `DV-A-001` | Dịch vụ A | Lượt | `TD-A-01` | `CLS-A-17` | `VP-A-110` | `BH-A-09` |
| `DV-B-002` | Dịch vụ B | Lượt | `TD-B-02` | `CLS-B-22` | `VP-B-210` | Không áp dụng trong phạm vi tình huống |

Bảng này chỉ đúng trong phạm vi cơ sở, thời gian và điều kiện được nêu. Nó chưa đủ để vận hành nếu thiếu phiên bản, trạng thái phê duyệt hoặc điều kiện áp dụng.

Mã `DV-A-001` xuất hiện trên nhiều lượt khám. Định danh một lần dùng phải có thêm `DCD-4101-01` hoặc khóa dòng phát sinh tương đương. Việc ánh xạ thành công không chứng minh dịch vụ đã thực hiện, không tự tạo khoản thu và không chứng minh người bệnh có quyền lợi bảo hiểm.

### 3.2. Một bản ghi ánh xạ cần chứa gì?

| Nhóm dữ liệu | Trường cần làm rõ | Lý do nghiệp vụ |
|---|---|---|
| Định danh nguồn | Hệ mã nguồn, mã nguồn, phiên bản hệ mã nếu có | Cùng chuỗi ký tự ở hai hệ mã không mặc nhiên cùng nghĩa |
| Đích đối chiếu | Mã chuẩn nội bộ; hệ mã đích và mã đích khi cần | Biết dịch vụ nào đang được nối và nối sang phân hệ nào |
| Phạm vi | Cơ sở, đơn vị thực hiện, kênh tiếp nhận, nhóm hợp đồng hoặc bên chi trả nếu ảnh hưởng | Ngăn áp quy tắc của cơ sở này cho cơ sở khác |
| Ngữ nghĩa | Tên, đơn vị, phạm vi dịch vụ, thành phần gói, quy tắc số lượng | Ngăn khớp tên nhưng sai dịch vụ hoặc sai đơn vị |
| Hiệu lực | Thời điểm bắt đầu, thời điểm kết thúc, mốc nghiệp vụ dùng để chọn hiệu lực | Chọn đúng bản ghi khi hồi tố hoặc chuyển kỳ |
| Quan hệ | Một-một, bí danh, tách gói hoặc quan hệ có điều kiện | Không coi mọi quan hệ là phép thay chuỗi mã |
| Quản trị | Mã bản sửa đổi, trạng thái, người phê duyệt, lý do thay đổi | Chỉ dùng bản được phép và truy lại quyết định cũ |
| Xử lý ngoại lệ | Cách chặn, đưa hàng chờ, người chịu trách nhiệm | Không âm thầm đoán mã khi dữ liệu thiếu |

Không cần đưa toàn bộ điều kiện quyền lợi và bảng giá vào cùng một bảng ánh xạ. Cần tách **định danh dịch vụ**, **giá** và **quy tắc bên chi trả**, rồi nối chúng bằng định danh và phiên bản rõ ràng. Một thay đổi giá không nhất thiết làm đổi mã chuẩn; một đổi mã kỹ thuật không nhất thiết làm đổi giá.

### 3.3. Phân biệt các trạng thái không tìm được mã bảo hiểm

Các trường hợp sau không nên cùng lưu bằng một ô trống:

- `CHUA_ANH_XA`: chưa cấu hình hoặc chưa phê duyệt liên kết; cần xử lý danh mục.
- `KHONG_AP_DUNG`: đã xác định không có đích bảo hiểm trong phạm vi đã xét; đây là quyết định có lý do và hiệu lực.
- `THIEU_DIEU_KIEN`: chưa biết bên chi trả, hợp đồng hoặc thông tin cần thiết để chọn quy tắc.
- `XUNG_DOT_ANH_XA`: có nhiều ứng viên cùng phù hợp mà chưa có quy tắc phân giải hợp lệ.
- `HET_HIEU_LUC`: có bản ghi lịch sử nhưng không dùng được cho mốc nghiệp vụ đang xét.

`KHONG_AP_DUNG` không tự quyết định rằng người bệnh phải trả mọi khoản. Phần phải trả còn phụ thuộc thỏa thuận giá, bên tài trợ khác, miễn giảm hoặc chính sách đã được phê duyệt. Trong ví dụ, Dịch vụ B được người bệnh chịu toàn bộ vì tình huống đã quy định như vậy, không phải chỉ vì ô mã bảo hiểm không có giá trị.

## 4. Các kiểu quan hệ cần phân tích riêng

### 4.1. Một-một: trường hợp dễ nhất nhưng vẫn có điều kiện

Tại `CS-01`, một lượt `TD-A-01` được ánh xạ sang `DV-A-001`, nhận thực hiện bằng `CLS-A-17`, lập viện phí bằng `VP-A-110` và lập dòng đề nghị bảo hiểm bằng `BH-A-09` theo phạm vi đã xác nhận.

Cần kiểm tra đơn vị đều là lượt, số lượng được chuyển đúng, bản ghi còn hiệu lực và không có một ánh xạ khác cùng mức ưu tiên. Không sử dụng tên gần giống như một phương án dự phòng tự động.

### 4.2. Nhiều-một: bí danh và chuyển đổi mã cũ

Hai mã tiếp đón `TD-A-OLD` và `TD-A-01` có thể cùng trỏ đến `DV-A-001` nếu là mã cũ và mã mới của cùng dịch vụ. Khi đó:

- Chặn tạo mới bằng mã cũ sau ngày ngừng dùng theo quyết định của cơ sở.
- Vẫn đọc và đối chiếu được giao dịch lịch sử có mã cũ.
- Giữ lại mã nguồn gốc của giao dịch; không sửa hàng loạt lịch sử sang mã mới rồi mất bằng chứng.
- Không cộng hai lần một dịch vụ chỉ vì nhận được hai thông điệp có hai bí danh khác nhau. Phải kiểm tra khóa sự kiện và khóa dòng nghiệp vụ.

Nhiều mã trỏ về một mã chuẩn không có nghĩa là nhiều dòng phát sinh có thể bị gộp mất. Hai lần sử dụng thật vẫn là hai lần sử dụng, ngay cả khi cùng mã chuẩn.

### 4.3. Một-nhiều: gói dịch vụ và phân rã

Mã tiếp đón giả lập `TD-G-03` có thể biểu thị gói `GOI-AB-01`, bao gồm một lượt Dịch vụ A và một lượt Dịch vụ B. Quy tắc phân rã phải chỉ rõ:

1. Hai dòng con được tạo ở đâu và vào thời điểm nào.
2. Mỗi dòng con có mã chuẩn, đơn vị, số lượng, bộ phận nhận và trạng thái riêng.
3. Viện phí ghi một dòng gói hay hai dòng thành phần; nếu có phân bổ giá, tổng giá phân bổ phải bằng giá gói sau điều chỉnh đã được phê duyệt.
4. Phần quyền lợi được xét trên gói hay từng thành phần; không suy ra bên chi trả sẽ chấp nhận cách phân rã nội bộ.
5. Hủy một thành phần có được phép không, cách tính lại giá gói thế nào và ai duyệt.

Không vừa tính tiền gói vừa cộng đủ tiền thành phần nếu thành phần đã nằm trong giá gói. Không tự chia đều giá gói để lập dòng bảo hiểm khi chưa có quy tắc được chấp nhận.

### 4.4. Nhiều-nhiều: phải có bảng thành phần hoặc điều kiện phân giải

Nếu nhiều gói cùng chứa Dịch vụ A, và mỗi gói chứa nhiều dịch vụ, không nối trực tiếp mọi mã tiếp đón với mọi mã viện phí theo tên. Cần thực thể thành phần gói hoặc quan hệ nguồn-đích có định lượng và phiên bản.

Ví dụ, một dòng gói nguồn có hai dòng con A và B thì tổng hợp tài chính phải đi từ đúng các dòng con đó. Khi một dòng con có nhiều phiên bản kết quả, chỉ tổng hợp theo dòng viện phí hiện hành, không nhân giá dịch vụ với số phiên bản kết quả.

## 5. Hiệu lực, phiên bản và cách giữ lịch sử

### 5.1. Chọn rõ mốc thời gian nghiệp vụ

Một giao dịch có thể có ngày đặt lịch, ngày tiếp nhận, ngày tạo chỉ định, ngày xác nhận thực hiện, ngày lập viện phí, ngày gửi bảo hiểm và ngày nhận thông điệp tích hợp. Những mốc này có thể khác nhau.

Không có một mốc mặc định đúng cho mọi cơ sở. BA cần chốt từng loại quy tắc sử dụng mốc nào. Trong ví dụ này:

- Ánh xạ vận hành từ tiếp đón đến bộ phận thực hiện được chọn tại thời điểm dòng chỉ định được chấp nhận thực hiện.
- Giá và quyền lợi được chọn theo các mốc riêng trong chính sách giả lập đã phê duyệt, rồi ghi lại phiên bản áp dụng.
- Ngày hệ thống nhận lại thông điệp không thay thế mốc nghiệp vụ của giao dịch gốc.

Nếu lịch hẹn tạo trước khi đổi danh mục nhưng dịch vụ phát sinh sau khi đổi, phải đánh giá lại mã được phép dùng trước khi tạo dòng chỉ định. Nếu mã mới làm thay đổi nội dung lựa chọn hoặc giá đã thông báo, cần quy trình xác nhận thay đổi, không âm thầm thay thế.

### 5.2. Ví dụ chuyển phiên bản

| Bản sửa đổi ánh xạ | Hiệu lực tại `CS-01` | Mã chuẩn | Mã viện phí | Mã bảo hiểm |
|---|---|---|---|---|
| `MAP-04` | Từ `2030-04-01 00:00` đến trước `2030-05-01 00:00` | `DV-A-001` | `VP-A-110` | `BH-A-09` |
| `MAP-05` | Từ `2030-05-01 00:00`, chưa có ngày kết thúc | `DV-A-001` | `VP-A-111` | `BH-A-10` |

Thời gian giả lập sử dụng múi giờ `Asia/Ho_Chi_Minh`; khoảng hiệu lực lấy đầu, không lấy cuối. Nếu một dòng được chấp nhận thực hiện vào `2030-04-30 16:00` nhưng thông điệp viện phí đến vào `2030-05-02`, bản ánh xạ gốc vẫn là `MAP-04` theo quy tắc của ví dụ.

Việc bên chi trả chỉ nhận mã mới khi gửi hồ sơ muộn là một vấn đề chuyển đổi khác: phải có hướng dẫn đối chiếu phiên bản gửi và lưu cả mã gốc, mã được phép gửi, lý do chuyển đổi. Không sửa dữ liệu nguồn chỉ để vượt kiểm tra của nơi nhận.

### 5.3. Không dùng “cập nhật đè” cho giao dịch đã phát sinh

Khi tạo dòng dịch vụ, nên lưu định danh và bản sửa đổi ánh xạ đã dùng, mã nguồn, mã đích, đơn vị và phiên bản giá/quyền lợi có liên quan. Có thể lưu ảnh chụp dữ liệu áp dụng hoặc tham chiếu đến bản bất biến; điều quan trọng là tái hiện được quyết định cũ.

Một thay đổi danh mục chỉ có hiệu lực cho phạm vi đã phê duyệt. Nếu phát hiện ánh xạ sai trong quá khứ, cần danh sách giao dịch bị ảnh hưởng, đánh giá trạng thái thực hiện và thanh toán, phê duyệt điều chỉnh, rồi ghi bút toán hoặc chứng từ tương ứng. Không chạy lại ánh xạ mới cho toàn bộ lịch sử và tự sinh chênh lệch tiền.

## 6. Luồng đối chiếu từ tiếp đón đến bảo hiểm

### 6.1. Điểm kiểm soát theo từng chặng

| Chặng | Đối chiếu cần thực hiện | Kết quả nghiệp vụ khi có lỗi |
|---|---|---|
| Đặt lịch | Loại dịch vụ được phép đặt, cơ sở, nguồn lực, thời gian, mã còn dùng cho kênh đặt lịch | Không xác nhận một lựa chọn không còn hợp lệ; đưa ra phương án hợp lệ để xác nhận |
| Tiếp nhận | Đúng người bệnh, đúng lịch nếu có, đúng lượt khám; mã dự kiến còn áp dụng | Không dùng hồ sơ hoặc lịch hẹn khác chỉ vì cùng dịch vụ |
| Ghi nhận chỉ định | Mã chuẩn, đơn vị, số lượng, cơ sở thực hiện, điều kiện cần cho phân giải | Chặn chuyển dòng không phân giải được hoặc đưa hàng chờ có người xử lý |
| Tiếp nhận tại cận lâm sàng | Mã bộ phận nhận tương ứng dòng chỉ định, trạng thái cho phép tiếp nhận | Ghi nhận từ chối với lý do; không báo đã nhận nếu chưa tiếp nhận đúng dịch vụ |
| Lập viện phí | Đúng dòng nguồn, giá, số lượng, thành phần gói, thuế hoặc điều chỉnh nếu có trong chính sách | Không tự dùng một giá “gần đúng”; tách lỗi danh mục khỏi lỗi giá |
| Xác định quyền lợi | Mã đề nghị hợp lệ, điều kiện hồ sơ, mức làm căn cứ và phần mỗi bên chịu | Phân biệt thiếu dữ kiện, không đủ điều kiện và chưa có ánh xạ |
| Trả kết quả | Kết quả liên kết đúng yêu cầu, mã dịch vụ và phiên bản | Không ghép theo người bệnh và tên dịch vụ đơn thuần |
| Đối chiếu cuối kỳ | Dịch vụ thực hiện, khoản phải thu, thu/hoàn, đề nghị bảo hiểm, chấp nhận và tiền nhận | Lập danh sách chênh lệch theo nguyên nhân và chủ sở hữu |

Các điểm chặn phải được xác định theo rủi ro và phạm vi nghiệp vụ. Khi phân hệ bảo hiểm tạm thời chưa kết nối, cơ sở có thể có quy trình tiếp tục phục vụ với trạng thái chờ xác minh đã được phê duyệt. Không lấy lỗi kỹ thuật làm lý do tự động kết luận người bệnh mất quyền lợi hoặc yêu cầu thu toàn bộ khi chưa có chính sách cho phép.

### 6.2. Không để việc gửi lại tạo phát sinh kép

Hệ thống nhận thông điệp cần phân biệt hai tình huống:

- **Gửi lại cùng sự kiện:** cùng mã sự kiện và cùng nội dung nghiệp vụ. Trả lại kết quả đã xử lý, không thêm dòng thực hiện hoặc dòng thu.
- **Điều chỉnh thật:** có sự kiện điều chỉnh mới, tham chiếu dòng gốc, lý do, phiên bản và thẩm quyền. Cập nhật qua luồng điều chỉnh, không bỏ qua như bản trùng.

Một khóa tham chiếu có thể gồm hệ thống phát, mã sự kiện và định danh dòng nguồn. Nếu cùng khóa nhưng nội dung khác, phải báo xung đột để xử lý, không tự chọn thông điệp đến sau. Mã danh mục hoặc mã người bệnh không đủ để nhận biết gửi lại.

## 7. Sản phẩm mẫu: đối chiếu hoàn chỉnh và phần từng bên chịu

### 7.1. Dữ kiện gốc

Ngày `2030-04-12`, hồ sơ `NB-0101` có lịch hẹn `LH-2101`, được tiếp nhận thành lượt `LK-3101` tại `CS-01`. Chỉ định `CD-4101` có hai dòng độc lập, không phải gói:

| Dòng chỉ định | Mã chuẩn | Mã tiếp đón | Mã thực hiện | Mã viện phí | Mã đề nghị bảo hiểm | Số lượng |
|---|---|---|---|---|---|---:|
| `DCD-4101-01` | `DV-A-001` | `TD-A-01` | `CLS-A-17` | `VP-A-110` | `BH-A-09` | 1 lượt |
| `DCD-4101-02` | `DV-B-002` | `TD-B-02` | `CLS-B-22` | `VP-B-210` | Không áp dụng | 1 lượt |

Bản ánh xạ A là `MAP-04`. Bản giá `GIA-04` quy định A là 180.000 đồng/lượt, B là 120.000 đồng/lượt. Quyền lợi giả lập `QL-04` đã có đủ dữ kiện để tính tạm như sau:

- A có mức làm căn cứ quyền lợi 150.000 đồng, bên bảo hiểm được đề nghị chịu 80% của mức đó.
- Phần A ngoài mức làm căn cứ là 30.000 đồng, do người bệnh chịu theo thỏa thuận giả lập.
- B do người bệnh chịu 120.000 đồng; không có bên chi trả khác, không có miễn giảm.
- Không có thuế, phụ phí hay điều chỉnh khác trong ví dụ.

### 7.2. Phép tính phải kiểm tra được

Với A:

```text
Bảo hiểm được đề nghị chịu = 150.000 × 80% = 120.000
Người bệnh cùng chịu trong mức làm căn cứ = 150.000 − 120.000 = 30.000
Người bệnh chịu ngoài mức làm căn cứ = 180.000 − 150.000 = 30.000
Tổng người bệnh chịu A = 30.000 + 30.000 = 60.000
Đối chiếu A: 180.000 = 120.000 + 60.000
```

Tổng hai dòng:

| Khoản | A | B | Tổng |
|---|---:|---:|---:|
| Giá dịch vụ | 180.000 | 120.000 | 300.000 |
| Phần đề nghị bảo hiểm chịu | 120.000 | 0 | 120.000 |
| Phần người bệnh chịu | 60.000 | 120.000 | 180.000 |

Không lấy 80% của giá 180.000 đồng để ra 144.000 đồng, vì tình huống quy định tỷ lệ áp dụng trên mức làm căn cứ 150.000 đồng. Đồng thời không dùng số tiền người bệnh chịu để suy ngược rằng bảo hiểm đã thanh toán phần còn lại.

### 7.3. Ba lớp số liệu không được trộn

1. **Phân bổ nghĩa vụ dự kiến:** 120.000 đồng đề nghị bảo hiểm chịu và 180.000 đồng người bệnh chịu.
2. **Kết quả xét đề nghị:** số được chấp nhận, từ chối hoặc còn chờ của bên bảo hiểm. Có thể khác số đề nghị.
3. **Dòng tiền:** tiền người bệnh đã nộp, tiền đã hoàn, tiền thực nhận từ bảo hiểm và khoản còn phải thu hoặc chờ quyết toán.

Trong ví dụ, người bệnh đã nộp 180.000 đồng, chưa có tiền thực nhận từ bảo hiểm. Khi đó không thể ghi “đã thu đủ 300.000 đồng”. Còn 120.000 đồng theo dõi ở phần đề nghị bảo hiểm/chờ xử lý. Việc gọi khoản đó là công nợ đã xác lập hay khoản chờ xác nhận phải theo trạng thái và quy tắc kế toán của hệ thống, không chỉ theo phép tính tạm.

Nếu số chấp nhận sau này khác 120.000 đồng, phải phân loại nguyên nhân và phê duyệt cách xử lý. Không tự chuyển toàn bộ khoản từ chối sang người bệnh mà bỏ qua thỏa thuận, trách nhiệm sai mã hoặc quy trình điều chỉnh.

### 7.4. Bộ tiêu chí nghiệm thu đầu-cuối

Đầu ra BA của tình huống là bộ tiêu chí sau, dùng cùng bảng ánh xạ và bảng phân bổ tại mục 7.1–7.2. Quy ước bổ sung: `EV-1001` là sự kiện chấp nhận thực hiện dòng A; B mới được ghi nhận, chưa bắt đầu thực hiện; hệ thống giả lập cho phép lập khoản thu trước thực hiện theo trạng thái đã phê duyệt. Các tiêu chí kiểm soát nghiệp vụ, không quyết định nội dung chuyên môn của dịch vụ.

| Mã | Given — Dữ kiện đã có | When — Sự kiện | Then — Đầu ra phải kiểm chứng được |
|---|---|---|---|
| AC-01 | Hồ sơ `NB-0101` đã xác minh, lịch `LH-2101` còn hợp lệ | Tiếp nhận tại `CS-01` | Tạo `LK-3101`, tham chiếu lịch và đúng hồ sơ; không coi lịch hẹn là bằng chứng đã thực hiện |
| AC-02 | Hai dòng trong `CD-4101`, đơn vị lượt, số lượng 1; A được chấp nhận ngày `2030-04-12` | Phân giải danh mục | A chọn `MAP-04` và bộ mã tại mục 7.1; B chọn đúng cấu hình đã phê duyệt của B. Lưu mã gốc và phiên bản áp dụng, giữ hai dòng nguồn độc lập |
| AC-03 | A đã có `EV-1001`; B chưa bắt đầu | Ghi nhận tiếp nhận thực hiện và phát hành kết quả A theo quyền | `TH-8101` và `KQ-5101` liên kết `DCD-4101-01`; không có kết quả B do suy đoán từ lịch hẹn; chỉ người được cấp quyền phát hành |
| AC-04 | `GIA-04`, `QL-04` và điều kiện lập khoản thu hợp lệ | Lập viện phí và phân bổ dự kiến | Dòng A `VP-D6101` là 180.000, dòng B `VP-D6102` là 120.000 đồng; người bệnh chịu 180.000, đề nghị bảo hiểm A `BH-D7101` là 120.000; không lập đề nghị B trong tình huống này |
| AC-05 | Phần người bệnh 180.000 và giao dịch thu `THU-9101` thành công | Chốt báo cáo sau thu | Tiền đã nhận từ người bệnh là 180.000, tiền đã nhận từ bảo hiểm là 0; 120.000 còn ở trạng thái đề nghị/chờ xử lý, không ghi đã thu đủ 300.000 |
| AC-06 | `EV-1001` đã xử lý, cùng khóa nguồn và cùng nội dung | Nhận bản gửi lại | Trả tham chiếu xử lý cũ; không thêm yêu cầu thực hiện, dòng viện phí hoặc dòng đề nghị; số tiền không tăng |
| AC-07 | B đủ điều kiện hủy, có phê duyệt và xác nhận chưa bắt đầu | Hủy B rồi hoàn tiền thành công | Giữ dòng B đã hủy; điều chỉnh giảm `VP-D6102` 120.000 và hoàn tham chiếu `THU-9101` 120.000. Giá trị còn lại 180.000 = người bệnh 60.000 + đề nghị bảo hiểm 120.000; người bệnh nộp ròng 60.000 |
| AC-08 | Kết quả A phiên bản 1 đã phát hành; dịch vụ và số lượng không đổi | Người có quyền phát hành phiên bản 2 | Giữ lịch sử, lý do, người sửa và quan hệ thay thế; cả hai bản vẫn trỏ `TH-8101` và `DCD-4101-01`. Thông báo nơi nhận bản cũ theo quy trình, không cộng thêm phí |
| AC-09 | Ở mốc tiếp theo, sau khi hoàn B thành công, bên chi trả xác nhận chấp nhận đủ 120.000 của `BH-D7101` | Nhận giao dịch thanh toán `TTBH-9201` thành công, số tiền 120.000 | Ghi riêng bằng chứng chấp nhận và giao dịch nhận tiền có tham chiếu hồ sơ; tổng tiền ròng = 60.000 từ người bệnh + 120.000 từ bảo hiểm = 180.000, không còn khoản phải thu trong phạm vi hai dòng này |

AC-09 là mốc tiếp theo có dữ kiện bổ sung, không sửa báo cáo tại AC-05. Các bài tập chỉ dùng trạng thái chưa có tiền bảo hiểm của mục 7.3, trừ khi đề nêu khác; không cộng dồn các mốc hay nhánh độc lập.

**Ba lựa chọn thiết kế và lý do:**

1. Dùng định danh dòng nguồn thay vì tên dịch vụ để nối kết: một người có thể dùng A nhiều lần, nên nối theo tên hoặc người bệnh sẽ nhân sai dòng hoặc làm mất lượt thật.
2. Giữ riêng phiên bản ánh xạ, giá và quyền lợi: mỗi loại có thể đổi độc lập; lưu phiên bản giúp giải thích được số tiền quá khứ mà không cập nhật đè giao dịch.
3. Tách trạng thái thực hiện, nghĩa vụ dự kiến và thu/hoàn: việc hủy hay kết quả xét không chứng minh tiền đã di chuyển; mỗi hành động cần thẩm quyền và bằng chứng riêng.

**Nhánh ngoại lệ:** nếu lệnh hoàn của AC-07 thất bại, vẫn giữ B đã hủy và khoản giảm đã duyệt, nhưng ghi chờ hoàn 120.000; tiền người bệnh nộp ròng vẫn là 180.000 cho đến khi hoàn thành công. Khi gửi lại lệnh hoàn, dùng khóa giao dịch cũ để tránh hoàn hai lần. Nếu bộ phận thực hiện báo B đã bắt đầu trước khi xác nhận hủy, dừng áp dụng AC-07, đưa vụ việc đến người có thẩm quyền và không tự hoàn theo giả định “chưa thực hiện”.

## 8. Bốn tình huống dễ làm sai liên kết

### 8.1. Đặt trùng lịch không được biến thành “trùng dịch vụ”

Giả sử cùng hồ sơ `NB-0101` gửi hai yêu cầu đặt `TD-A-01` cho cùng khoảng thời gian tại `CS-01`. Một yêu cầu là gửi lại do mất phản hồi, yêu cầu còn lại có thể là một lần đặt mới thật.

Đối chiếu cần dựa trên mã yêu cầu đặt lịch, người bệnh đã xác minh, khoảng thời gian, nguồn lực và quy tắc xung đột. Hai mã bí danh cùng trỏ về `DV-A-001` phải được xét như cùng loại dịch vụ khi kiểm tra xung đột, nhưng không vì vậy mà mọi lần dùng A trong một ngày đều bị xóa.

Kết quả mong đợi cho bản gửi lại là một lịch hẹn và một phản hồi xác nhận đã có, không tạo lịch thứ hai. Một yêu cầu mới xung đột thì theo quy tắc đặt lịch để từ chối hoặc yêu cầu điều phối xác nhận. Chưa tạo thêm chỉ định, kết quả hoặc viện phí chỉ vì có thông điệp đặt lịch lặp.

### 8.2. Gộp hồ sơ trùng không được gộp mất các lượt sử dụng

Hồ sơ `NB-0101` và `NB-0199` được bộ phận có thẩm quyền xác minh là cùng một người. Gộp về `NB-0101` cần giữ bảng liên kết định danh cũ, người duyệt, thời điểm và căn cứ theo phạm vi dữ liệu được phép.

Các lịch hẹn, lượt khám, dòng chỉ định, kết quả, thu/hoàn và hồ sơ đề nghị bảo hiểm vẫn giữ định danh riêng. Không xóa một dòng chỉ vì sau gộp hai dòng có cùng mã chuẩn và ngày. Chúng có thể là hai lần sử dụng thật.

Nếu có hai dòng phát sinh do lỗi gửi lặp, xử lý lỗi trùng bằng bằng chứng sự kiện nguồn, không coi quyết định gộp hồ sơ là quyết định hủy dịch vụ. Các quyền lợi gắn với thông tin hợp đồng tại thời điểm sử dụng cũng không được tự tính lại chỉ vì mã người bệnh thay đổi.

### 8.3. Hủy dịch vụ đã thu tiền: hủy nghiệp vụ khác hoàn tiền

Tiếp tục ví dụ mục 7: A được giữ nguyên, B chưa bắt đầu thực hiện và được phép hủy theo quy tắc giả lập. Người bệnh đã nộp đủ phần của mình là 180.000 đồng.

Luồng xử lý phải xác minh đúng `DCD-4101-02`, trạng thái thực hiện thực tế, khoản đã thu và điều kiện được hủy. Sau phê duyệt:

1. Ghi trạng thái hủy B và lý do, không xóa dòng gốc.
2. Gửi yêu cầu ngừng xử lý đến bộ phận liên quan và ghi nhận phản hồi; xử lý xung đột nếu bộ phận đã bắt đầu hoặc vừa hoàn thành.
3. Lập điều chỉnh giảm 120.000 đồng cho B, tham chiếu đúng dòng viện phí gốc.
4. Lập giao dịch hoàn 120.000 đồng cho người bệnh theo khoản đã thu liên quan; theo dõi “chờ hoàn” đến khi có bằng chứng hoàn thành.
5. Kiểm tra hồ sơ bảo hiểm không còn chứa yêu cầu cho B; nếu đã gửi dữ liệu có ảnh hưởng, xử lý điều chỉnh theo trạng thái hồ sơ, không chỉ sửa màn hình nội bộ.

Sau khi hoàn thành hoàn tiền:

```text
Giá dịch vụ còn hiệu lực = 300.000 − 120.000 = 180.000
Phần người bệnh phải chịu còn lại = 180.000 − 120.000 = 60.000
Tiền người bệnh nộp ròng = 180.000 − 120.000 = 60.000
Phần đề nghị bảo hiểm cho A giữ nguyên = 120.000
Kiểm tra phân bổ: 180.000 = 60.000 + 120.000
Tiền thực nhận từ bảo hiểm vẫn = 0 nếu chưa có giao dịch nhận tiền
```

Nếu lệnh hoàn được gửi lại, không được hoàn thêm lần nữa. Nếu hoàn thất bại, trạng thái dịch vụ vẫn có thể là đã hủy và viện phí đã điều chỉnh, nhưng khoản hoàn còn chờ xử lý. Không báo “đã hoàn tiền” chỉ dựa trên trạng thái hủy.

### 8.4. Điều chỉnh kết quả không mặc nhiên tạo lại viện phí

Kết quả `KQ-5101` của dòng A có phiên bản 1 đã phát hành. Người có quyền thực hiện điều chỉnh nghiệp vụ để phát hành phiên bản 2 với lý do được lưu vết. Bài học không xét nội dung chuyên môn của kết quả.

Yêu cầu đối chiếu:

- Cả hai phiên bản vẫn liên kết đến `TH-8101` và `DCD-4101-01`; không tạo một dòng chỉ định mới chỉ để chứa phiên bản 2.
- Phiên bản 1 được giữ trong lịch sử; phiên bản 2 được nhận diện là bản hiện hành theo quy tắc phát hành.
- Ghi người thực hiện, người phê duyệt nếu cần, thời điểm, lý do và quan hệ thay thế.
- Xác định những nơi đã nhận phiên bản 1 và ghi nhận việc chuyển thông báo điều chỉnh; quyền xem lịch sử phải được kiểm soát.
- Không cộng thêm 180.000 đồng hoặc thêm dòng bảo hiểm chỉ vì số phiên bản tăng.

Nếu điều chỉnh cho thấy mã dịch vụ ban đầu bị chọn sai, đó là một luồng sửa sai dịch vụ riêng, cần đánh giá tác động đến thực hiện, giá và hồ sơ chi trả. Quyền sửa kết quả không mặc nhiên bao gồm quyền đổi mã viện phí hoặc duyệt hoàn tiền.

## 9. Quyền truy cập và trách nhiệm xử lý chênh lệch

Đối chiếu liên phân hệ cần đủ thông tin để giải quyết sai lệch nhưng không có nghĩa là mọi bộ phận xem được toàn bộ hồ sơ. Quyền phải kiểm soát cả hành động, phạm vi cơ sở và tập dữ liệu.

| Vai trò giả lập | Được thực hiện theo phạm vi được giao | Không mặc nhiên được phép |
|---|---|---|
| Tiếp đón | Xem danh mục đặt lịch, mã hợp lệ, thông tin tiếp nhận cần thiết; báo lỗi liên kết | Sửa nội dung kết quả hoặc tự phê duyệt quyền lợi |
| Bộ phận cận lâm sàng | Nhận đúng dòng yêu cầu, cập nhật trạng thái thực hiện, xử lý kết quả theo phân quyền | Đổi giá hoặc tự hoàn tiền |
| Viện phí | Xem dòng dịch vụ và trạng thái cần cho khoản thu; thu, điều chỉnh, hoàn theo thẩm quyền | Xem toàn bộ nội dung kết quả nếu không cần cho công việc |
| Bộ phận bảo hiểm | Xem dữ liệu cần cho xét và lập đề nghị; đối chiếu mã, số lượng, quyền lợi | Sửa chỉ định hoặc kết quả gốc để hợp thức hóa hồ sơ |
| Quản trị danh mục | Soạn ánh xạ, quản lý hiệu lực, đề nghị công bố | Tự ý sửa giao dịch lịch sử hoặc tự duyệt thay đổi do mình tạo khi có yêu cầu tách nhiệm vụ |
| Người phê duyệt/kiểm soát | Duyệt ánh xạ, điều chỉnh hoặc gộp hồ sơ đúng thẩm quyền; xem dấu vết cần thiết | Sử dụng quyền rộng để bỏ qua lý do và bằng chứng |

Thông điệp lỗi tích hợp chỉ nên chứa mã tham chiếu và dữ liệu cần thiết, tránh đưa thông tin nhận dạng hoặc toàn văn kết quả vào nhật ký mở rộng không kiểm soát. Báo cáo tổng hợp có thể không cần tên người bệnh. Khi cần truy nguyên, người dùng được phép mới mở dòng chi tiết.

Một hàng chờ xử lý chênh lệch nên có: mã vụ việc, dòng nguồn, loại lỗi, ảnh hưởng vận hành/tài chính, trạng thái tạm, người phụ trách, hạn xử lý theo cam kết nội bộ và quyết định cuối. Mã sai ở bộ phận nào không phải lúc nào cũng là lỗi của bộ phận đó; phải truy ngược phiên bản và dữ liệu đầu vào.

## 10. Đối chiếu chênh lệch theo ba lớp

### 10.1. Lớp định danh và khối lượng

Kiểm tra mỗi dòng được tiếp nhận hoặc thực hiện có nguồn hợp lệ và đích đúng phạm vi. So sánh số lượng theo **đơn vị đã quy đổi hợp lệ**, không chỉ đếm số dòng. Một gói có hai thành phần có thể có một dòng đặt lịch nhưng hai dòng thực hiện mà không phải lỗi.

Phân loại riêng:

- Có chỉ định nhưng chưa có xác nhận tiếp nhận thực hiện.
- Có thực hiện nhưng không tìm được dòng chỉ định nguồn.
- Có kết quả nhưng liên kết sai hoặc thiếu yêu cầu thực hiện.
- Có dòng thu nhưng không có nguồn dịch vụ hợp lệ.
- Có nhiều ứng viên ánh xạ hoặc thiếu phiên bản áp dụng.

### 10.2. Lớp phân bổ nghĩa vụ thanh toán

Với từng dòng sau điều chỉnh, kiểm tra:

```text
Giá trị dịch vụ ròng
= Phần người bệnh chịu
+ Phần các bên chi trả chịu
+ Phần miễn giảm/tài trợ khác đã xác định, nếu có
```

Mỗi phần phải loại trừ trùng lặp và cùng một cơ sở tính. Nếu giảm giá đã làm giảm giá trị dịch vụ ròng thì không cộng lại chính khoản giảm đó như một bên chi trả. Báo cáo phải ghi rõ đang dùng mức dự kiến, mức đề nghị hay mức được chấp nhận, không cộng lẫn các trạng thái.

### 10.3. Lớp dòng tiền và khoản chưa thanh toán

Đối chiếu theo từng bên:

```text
Tiền thu ròng của một bên = Tiền đã nhận − Tiền đã hoàn
Số còn phải thu = Nghĩa vụ đã xác lập − Tiền thu ròng
```

Trong công thức này, nghĩa vụ phải cùng trạng thái và cùng thời điểm chốt; khoản đang chờ xét quyền lợi cần trình bày riêng nếu chưa thể coi là nghĩa vụ đã xác lập. Khoản người bệnh nộp thừa có thể là khoản chờ hoàn, không nên che bằng cách báo công nợ tổng bằng không.

Các giao dịch thu/hoàn, thanh toán của bảo hiểm, bù trừ và điều chỉnh phải có tham chiếu. Không đối chiếu một dòng dịch vụ với tổng tiền cả ngày rồi kết luận khớp chỉ vì tổng cuối cùng bằng nhau.

## 11. Đặc tả quy tắc đủ để triển khai và nghiệm thu

Thay vì yêu cầu chung “đồng bộ mã dịch vụ”, bộ yêu cầu nên nêu được ít nhất các quyết định sau:

1. Hệ thống nào quản trị mã chuẩn; ai chịu trách nhiệm ngữ nghĩa, đơn vị và phạm vi từng dịch vụ.
2. Khóa định danh mã nguồn có bao gồm hệ mã, cơ sở và phiên bản hay không.
3. Mốc chọn hiệu lực cho ánh xạ, giá và quyền lợi; cách xử lý giao dịch đến muộn.
4. Điều kiện chọn một ánh xạ, cách xử lý khi không có hoặc có nhiều bản cùng phù hợp.
5. Cách phân rã gói, quy đổi số lượng, phân bổ giá và chống tính trùng.
6. Chuỗi khóa liên kết từ người bệnh đến dòng thực hiện, kết quả, viện phí và đề nghị bảo hiểm.
7. Trạng thái nào cho phép phát sinh phí, hủy, sửa sai, hoàn hoặc gửi đề nghị chi trả.
8. Cách xử lý gửi lại, thông điệp đến sai thứ tự và xung đột cùng khóa khác nội dung.
9. Quyền tạo/sửa/phê duyệt, dữ liệu được xem và dấu vết bắt buộc.
10. Cách triển khai thay đổi danh mục, giữ lịch sử và lập danh sách giao dịch chịu ảnh hưởng.

Trước khi công bố một phiên bản, cần kiểm tra không có khoảng hiệu lực chồng lấn gây hai ứng viên hợp lệ trong cùng điều kiện. Nếu có quy tắc ưu tiên giữa phạm vi chung và riêng, quy tắc đó phải được phê duyệt và kiểm tra; thứ tự bản ghi trong bảng không được trở thành quy tắc nghiệp vụ ngầm.

Một tiêu chí nghiệm thu cụ thể:

> Với dòng `DCD-4101-01` ở `CS-01`, được chấp nhận thực hiện ngày `2030-04-12`, hệ thống chọn `MAP-04`, liên kết `CLS-A-17`, `VP-A-110` và `BH-A-09`, lưu phiên bản đã áp dụng và giữ một dòng viện phí cho một lượt. Khi nhận lại cùng sự kiện nguồn, số dòng và số tiền không tăng. Nếu thiếu thông tin để phân giải ánh xạ, hệ thống ghi rõ lỗi và không tự chọn mã gần giống.

Tiêu chí này không thay cho các điều kiện xác nhận quyền lợi hoặc trạng thái được phép thu. Mỗi bước còn phải đạt kiểm soát nghiệp vụ tương ứng.

## 12. Lỗi thường gặp và cách sửa

| Lỗi và biểu hiện sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| 1. Chỉ lưu “mã tương đương”, ghép theo tên hoặc chuỗi mã | Thiếu hệ mã, cơ sở, đơn vị và điều kiện nên có thể chọn nhầm dịch vụ hoặc nhân sai số lượng | Sai: `TD-A-01` luôn là A. Đúng: xác định hệ mã và `CS-01`, kiểm tra đơn vị lượt và hiệu lực trước khi chọn; thiếu dữ kiện thì đưa hàng chờ |
| 2. Ô mã bảo hiểm trống được hiểu là người bệnh phải trả hết | Gộp lỗi cấu hình với kết luận quyền lợi; có thể thu sai và không còn người phụ trách xử lý | Sai: trống = không chi trả. Đúng: lưu `CHUA_ANH_XA`, `THIEU_DIEU_KIEN` hoặc `KHONG_AP_DUNG` có căn cứ; xét phần từng bên chịu riêng |
| 3. Áp bản danh mục hiện tại cho giao dịch cũ | Cập nhật đè làm thay mã, tiền và không giải thích được vì sao chọn `MAP-04` thay vì `MAP-05` | Sai: nhận ngày 02/05 thì luôn dùng `MAP-05`. Đúng: giữ mốc chấp nhận thực hiện, mã gốc và phiên bản đã chọn; sửa sai quá khứ bằng luồng phê duyệt có danh sách ảnh hưởng |
| 4. Một phiên bản kết quả mới sinh thêm một khoản thu | Nối viện phí theo số bản kết quả thay vì dòng nguồn, dẫn đến thu và đề nghị bảo hiểm kép | Sai: bản 2 của `KQ-5101` thêm 180.000. Đúng: cả hai bản tham chiếu `DCD-4101-01`, giữ một lượt A và lịch sử điều chỉnh |
| 5. Báo đã hoàn tiền ngay khi hủy dịch vụ | Dùng chung một trạng thái cho hủy nghiệp vụ, điều chỉnh khoản phải thu và giao dịch hoàn; có thể bỏ sót hoàn thất bại | Sai: B đã hủy = hoàn xong. Đúng: giữ ba trạng thái riêng; kiểm tra khoản giảm tham chiếu gốc và bằng chứng hoàn thành công, chống lặp lệnh hoàn |
| 6. Ghi “bảo hiểm thanh toán” cho cả số đề nghị và tiền đã nhận | Trộn phân bổ, xét đề nghị và dòng tiền; tổng cân nhưng vẫn còn khoản chưa thanh toán | Sai: đã thu đủ 300.000 khi chỉ nhận 180.000 từ người bệnh. Đúng: báo riêng đề nghị 120.000, mức chấp nhận và tiền nhận thực tế theo thời điểm chốt |
| 7. Mở toàn bộ kết quả cho viện phí để tìm mã | Không tách dữ liệu phục vụ đối chiếu khỏi nội dung kết quả; tăng truy cập không cần thiết | Sai: viện phí phải đọc toàn văn kết quả. Đúng: chỉ cấp định danh dòng, mã và trạng thái cần dùng; kiểm thử quyền xem chi tiết và nhật ký truy cập theo vai trò |
| 8. Gộp hồ sơ kéo theo xóa các dòng cùng mã | Nhầm định danh người bệnh với định danh lượt phát sinh, làm mất các lần sử dụng thật | Sai: hai hồ sơ cùng người, cùng A thì xóa một dòng. Đúng: giữ bảng định danh cũ và từng dòng; chỉ điều chỉnh trùng phát sinh khi có bằng chứng sự kiện riêng và phê duyệt |

## 13. Bài thực hành

Tám tình huống ngắn dưới đây đi từ phân giải dữ liệu đến xử lý ngoại lệ liên phân hệ. Dùng dữ kiện mục 7 và quy tắc phiên bản mục 5; từng bài là một ca độc lập, không cộng dồn tiền hay trạng thái giữa các bài. Mọi mã, ngày và số tiền đều giả lập.

Với **mỗi bài**, nộp một dòng quyết định gồm: loại sai lệch/điểm kiểm soát, quyết định xử lý, dữ liệu cần giữ, vai trò phụ trách và điều kiện đóng vụ việc; kèm số tiền hoặc số bản ghi nếu đề yêu cầu. Không dùng thông tin người bệnh thật hay nội dung chuyên môn kết quả.

| Bài | Dữ kiện đầu vào | Yêu cầu đầu ra cụ thể |
|---|---|---|
| 1. Mã trùng chuỗi ký tự | `TD-A-01` tại `CS-01` là A; trong hệ mã riêng của `CS-02`, chuỗi này là B. Thông điệp thiếu cơ sở hoặc định danh hệ mã đủ phân biệt | Quyết định có được chọn bản ghi đầu tiên không; liệt kê trường phải bổ sung và trạng thái xử lý khi chưa bổ sung |
| 2. Chuyển kỳ | A được chấp nhận thực hiện `2030-04-30 16:00`, thông điệp đến `2030-05-02`; hai bản ánh xạ theo mục 5.2 | Chọn `MAP-04` hoặc `MAP-05` cho liên kết gốc, nêu mã viện phí và việc có được tự đổi mã nguồn không |
| 3. Gửi lại sự kiện | `EV-1001` đã tạo dòng viện phí cho `DCD-4101-01`; nhận lại cùng khóa và cùng nội dung nghiệp vụ | Nêu số dòng được tạo thêm, phản hồi phải trả và cách xử lý nếu cùng khóa nhưng khác nội dung |
| 4. Đặt lịch bằng bí danh | Hai lần gửi cùng mã yêu cầu đặt, cùng người, thời gian và nguồn lực; lần sau dùng bí danh hợp lệ của A, không thay nội dung nghiệp vụ | Nêu số lịch hẹn, lớp kiểm tra bí danh và bằng chứng để phân biệt gửi lại với yêu cầu mới xung đột |
| 5. Chưa có mã chi trả | A đã ánh xạ đến bộ phận thực hiện và viện phí nhưng chưa cấu hình mã bảo hiểm; quyền lợi chưa xác minh | Viết cặp trạng thái danh mục/quyền lợi và quyết định có được ghi “người bệnh trả hết” không; chỉ rõ người xử lý từng phần |
| 6. Sửa kết quả | A có kết quả phiên bản 1 rồi phiên bản 2; dịch vụ và số lượng không đổi | Nêu số dòng viện phí, liên kết phải giữ và danh sách dấu vết, thông báo cần có trước khi đóng ca điều chỉnh |
| 7. Gộp hồ sơ | Hai hồ sơ đã được xác minh cùng người; mỗi hồ sơ có một lượt A với định danh dòng và sự kiện nguồn khác nhau, chưa có bằng chứng phát sinh trùng | Quyết định giữ hoặc xóa lượt; mô tả cách giữ định danh cũ và phân biệt gộp người bệnh với điều chỉnh trùng phát sinh |
| 8. Hủy sau thu | Hai dòng A, B tổng 300.000; người bệnh đã nộp 180.000; chỉ B đủ điều kiện hủy, chưa bắt đầu; tiền hoàn 120.000 đã thành công | Lập bảng giá trị còn lại, phần người bệnh, đề nghị bảo hiểm, tiền người bệnh nộp ròng. Thêm nhánh độc lập: nếu hoàn thất bại, số tiền ròng và trạng thái nào phải thay đổi? |

<details>
<summary>Đáp án gợi ý cho 8 bài thực hành</summary>

1. **Mã trùng chuỗi ký tự:** không chọn bản đầu tiên vì chuỗi mã chưa xác định được dịch vụ. Yêu cầu bổ sung hệ mã và cơ sở/phạm vi đủ phân biệt, giữ thông điệp gốc và mã tham chiếu trong hàng chờ phân giải. Quản trị danh mục phối hợp nơi phát xử lý; chỉ đóng khi chọn được một dịch vụ có căn cứ và kiểm tra ảnh hưởng đến các dòng đích.
2. **Chuyển kỳ:** chọn `MAP-04`, mã viện phí `VP-A-110`, do mốc hiệu lực là thời điểm chấp nhận thực hiện chứ không phải ngày nhận thông điệp. Giữ mốc nguồn, mã nguồn và phiên bản áp dụng; quản trị danh mục/tích hợp xác minh liên kết đích trước khi đóng. Nếu bên chi trả yêu cầu mã gửi khác, bộ phận bảo hiểm cần quan hệ chuyển đổi hợp lệ riêng, không sửa mã nguồn để qua kiểm tra.
3. **Gửi lại sự kiện:** tạo thêm **0 dòng**, trả kết quả đã xử lý kèm tham chiếu dòng tồn tại; lưu dấu nhận lại theo chính sách. Cùng khóa khác nội dung phải là xung đột, không tự ghi đè hoặc bỏ qua. Nhóm tích hợp cùng chủ sở hữu dòng nguồn kiểm tra khóa/nội dung; đóng khi xác nhận chỉ có một lần phát sinh hợp lệ và không tăng thu/đề nghị bảo hiểm.
4. **Đặt lịch bằng bí danh:** có **1 lịch hẹn** vì cùng yêu cầu và cùng nội dung nghiệp vụ. Phân giải bí danh tại lớp danh mục theo phiên bản phù hợp, giữ mã yêu cầu, mã gốc, bản ánh xạ và lịch hiện hữu để tiếp đón/điều phối xác minh. Khác chuỗi bí danh nhưng cùng nghĩa không tự là sửa yêu cầu; chỉ đóng khi phản hồi đúng lịch cũ và không tạo chỉ định hay phí. Một yêu cầu mới thật có khóa khác thì phải kiểm tra xung đột nguồn lực, không tự xóa lịch vì tên dịch vụ giống nhau.
5. **Chưa có mã chi trả:** ghi `CHUA_ANH_XA` và quyền lợi `CHUA_XAC_MINH` theo bộ trạng thái giả lập, không kết luận người bệnh trả hết từ lỗi cấu hình. Giữ dòng nguồn, tình trạng ánh xạ và dữ liệu điều kiện còn thiếu; quản trị danh mục xử lý mã, bộ phận bảo hiểm xác minh quyền lợi. Đóng khi có quyết định từng phần có căn cứ; tiếp tục phục vụ hoặc thu tạm chỉ theo chính sách đã duyệt, không biến lỗi kỹ thuật thành từ chối quyền lợi.
6. **Sửa kết quả:** vẫn **1 dòng viện phí A**, không tự thêm dòng đề nghị. Hai phiên bản cùng tham chiếu `TH-8101` và `DCD-4101-01`; giữ bản 1, quan hệ thay thế, người sửa/phê duyệt, thời điểm, lý do và danh sách nơi nhận cần thông báo. Bộ phận phụ trách kết quả xử lý theo quyền; đóng khi bản hiện hành rõ ràng, có dấu vết thông báo và kiểm chứng không phát sinh phí kép, vì tăng phiên bản không phải thêm lượt sử dụng.
7. **Gộp hồ sơ:** giữ **2 lượt A** cùng các định danh dòng/sự kiện nguồn, vì cùng người không có nghĩa là cùng lần sử dụng. Bộ phận có quyền gộp giữ liên kết định danh cũ–mới, căn cứ, người duyệt và thời điểm; đối chiếu các dòng đích trước khi đóng. Không tự tính lại quyền lợi lịch sử; nếu phát hiện trùng phát sinh, mở luồng kiểm chứng và điều chỉnh riêng theo thẩm quyền.
8. **Hủy sau thu:** kết quả sau hoàn thành công là bảng dưới đây. Viện phí giữ dòng B đã hủy, khoản giảm và giao dịch hoàn tham chiếu khoản thu gốc; bộ phận thực hiện xác nhận trạng thái, người có thẩm quyền duyệt và viện phí đối chiếu tiền trước khi đóng. Không đóng khoản hoàn chỉ dựa trên trạng thái hủy vì bằng chứng tiền là độc lập.

| Chỉ tiêu | Hoàn thành công | Nhánh độc lập: hoàn thất bại |
|---|---:|---:|
| Giá trị dịch vụ còn lại | 180.000 | 180.000 |
| Phần người bệnh chịu còn lại | 60.000 | 60.000 |
| Phần đề nghị bảo hiểm A | 120.000 | 120.000 |
| Tiền người bệnh nộp ròng | 60.000 | 180.000 |
| Khoản chờ hoàn người bệnh | 0 | 120.000 |
| Tiền thực nhận từ bảo hiểm | 0 | 0 |

Trong nhánh thất bại, dịch vụ vẫn đã hủy và khoản phải thu đã giảm; giao dịch hoàn phải ở trạng thái thất bại/chờ xử lý, không báo đã hoàn. Khi thử lại, dùng tham chiếu chống lặp để không hoàn lần hai. Số 120.000 đề nghị bảo hiểm vẫn không phải tiền thực nhận trong cả hai nhánh.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao một mã chuẩn nội bộ không thể dùng làm khóa duy nhất cho mọi lần sử dụng dịch vụ?
2. Từ quan hệ ánh xạ mã X sang Y, có được tự suy ra ánh xạ ngược Y sang X trong mọi bối cảnh không?
3. Tại sao ánh xạ được mã bảo hiểm không đủ để kết luận đã có quyền lợi hoặc đã nhận tiền?
4. Một dòng đặt gói tạo hai dòng thực hiện có nhất thiết là sai lệch khối lượng không? Phải kiểm tra thêm gì?
5. Vì sao chỉ đối chiếu tổng tiền cả ngày bằng nhau vẫn có thể bỏ sót sai mã hoặc sai người chịu phí?
6. Quyền điều chỉnh kết quả có nên tự bao gồm quyền đổi giá và duyệt hoàn tiền không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Không xác định lần phát sinh.** Mã chuẩn nhận diện loại dịch vụ, được dùng lại trên nhiều người và nhiều lượt. Cần khóa dòng dịch vụ cùng chuỗi tham chiếu lượt khám để không gộp mất hoặc nhân bản các lần sử dụng thật.
2. **Không tự suy ngược.** Ánh xạ có hướng và bối cảnh; nhiều mã X có thể cùng trỏ Y hoặc điều kiện mỗi hướng khác nhau. Phải xác định và kiểm chứng quy tắc cho hướng ngược thay vì đảo hai cột rồi dùng ngay; đây cũng là lưu ý trong [HL7 FHIR R4 ConceptMap](https://hl7.org/fhir/R4/conceptmap.html).
3. **Ba quyết định khác nhau.** Ánh xạ chỉ phân giải định danh; quyền lợi còn cần điều kiện và hồ sơ; tiền nhận cần bằng chứng giao dịch. Trộn ba quyết định sẽ khiến khoản dự kiến thành “đã thu” dù bên chi trả chưa xét hoặc chưa thanh toán.
4. **Không nhất thiết sai.** Nếu gói có hai thành phần hợp lệ thì số dòng khác nhau là dự kiến. Cần phiên bản thành phần, định lượng và đơn vị quy đổi, tổng phân bổ giá và quy tắc không tính đồng thời tiền gói với tiền thành phần đã bao gồm.
5. **Sai lệch có thể bù trừ.** Thu thừa một dòng và thiếu dòng khác có thể cho cùng tổng. Phải đối chiếu theo dòng nguồn, phiên bản, phần từng bên chịu và trạng thái thu/hoàn, rồi mới tổng hợp.
6. **Không.** Phạm vi trách nhiệm và rủi ro khác nhau nên từng hành động cần được cấp quyền và phê duyệt phù hợp. Tách quyền cùng lưu vết ngăn một thao tác sửa kết quả làm thay đổi âm thầm viện phí hoặc dòng tiền.

</details>

## 15. Checklist nghiệm thu

- [ ] Mỗi mã nguồn có hệ mã, cơ sở/phạm vi và đơn vị đủ phân biệt; dữ liệu thiếu không tự chọn theo tên gần giống.
- [ ] Kiểm tra khoảng hiệu lực không chồng lấn trong cùng điều kiện, hoặc có quy tắc ưu tiên đã duyệt cho một kết quả xác định.
- [ ] Mốc chọn ánh xạ, giá và quyền lợi được ghi riêng; ca nhận muộn tái hiện đúng phiên bản gốc.
- [ ] Từ mỗi dòng viện phí, đề nghị bảo hiểm và kết quả truy ngược được đúng dòng chỉ định/lượt khám, không ghép chỉ bằng người bệnh và ngày.
- [ ] Kiểm thử gửi lại cùng sự kiện không tăng dòng hay tiền; cùng khóa khác nội dung tạo xung đột có người xử lý.
- [ ] Kiểm thử bí danh trên bản gửi lại tạo một lịch hẹn; yêu cầu mới xung đột được xử lý theo quy tắc nguồn lực.
- [ ] Gói dịch vụ có thành phần, đơn vị, số lượng và phân bổ giá đã duyệt; tổng không cộng trùng gói và thành phần.
- [ ] Trạng thái chưa ánh xạ, thiếu dữ kiện và không áp dụng được phân biệt; lỗi mã không tự chuyển nghĩa vụ sang người bệnh.
- [ ] Báo cáo tách mức đề nghị, mức chấp nhận và tiền nhận thực tế; kiểm tra tổng phần từng bên chịu bằng giá trị dịch vụ ròng tại cùng thời điểm chốt.
- [ ] Ca hủy sau thu có trạng thái hủy, khoản điều chỉnh và hoàn riêng; kiểm thử cả hoàn thất bại và lệnh hoàn gửi lại.
- [ ] Ca gộp hồ sơ giữ định danh cũ và các lượt thật; điều chỉnh kết quả giữ lịch sử, liên kết gốc, thông báo nơi nhận và không tăng phí khi không thêm lượt.
- [ ] Quyền xem/sửa/duyệt được kiểm thử theo vai trò và cơ sở; nhật ký đối chiếu không lộ nội dung kết quả hay thông tin nhận dạng ngoài nhu cầu công việc.

## 16. Tổng kết

Đối chiếu tốt không dừng ở việc bốn nơi hiển thị một tên dịch vụ giống nhau. Mỗi lần sử dụng phải đi qua đúng mã, đúng phạm vi, đúng phiên bản và đúng dòng nguồn; phần người bệnh, bên chi trả và khoản còn chờ phải tách bạch. Khi có hủy, sửa hoặc gộp, hệ thống giữ được lịch sử và không tự tạo thêm dịch vụ, khoản thu hay quyền lợi.

## 17. Tài liệu tham khảo

Các nguồn chính thức dưới đây dùng **HL7 FHIR R4 v4.0.1** làm phiên bản tham chiếu cố định cho mô hình liên kết và trao đổi dữ liệu. Bảng mã, tiêu chí và số tiền trong bài là đặc tả nghiệp vụ giả lập, không phải bản triển khai FHIR hoàn chỉnh; các nguồn này không thay thế quy định viện phí, bảo hiểm hoặc yêu cầu pháp lý tại cơ sở áp dụng.

1. [HL7 FHIR R4 — ConceptMap](https://hl7.org/fhir/R4/conceptmap.html): tra cứu quan hệ giữa hệ mã nguồn–đích, tính có hướng, ngữ cảnh sử dụng, phiên bản và các đích phụ thuộc điều kiện.
2. [HL7 FHIR R4 — ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): tra cứu mã khoản tính phí gắn với lần cung cấp dịch vụ, bối cảnh và số lượng; phần Boundaries and Relationships giúp phân biệt dữ liệu làm căn cứ tính phí với giao dịch dòng tiền.
3. [HL7 FHIR R4 — ClaimResponse](https://hl7.org/fhir/R4/claimresponse.html): tra cứu kết quả xét đề nghị của bên chi trả và ranh giới với việc xác minh hiệu lực/quyền lợi; hỗ trợ tách đề nghị, xét duyệt và thanh toán thực tế.
4. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra cứu thông tin hoạt động tạo/sửa phiên bản, người tham gia và tham chiếu tài nguyên đích; phân biệt dấu vết nguồn gốc với AuditEvent phục vụ kiểm toán sự kiện truy cập/thao tác.
